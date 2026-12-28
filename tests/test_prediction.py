import numpy as np
import pytest
import shap
import os
import sys

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from api.main import _predict_risk, registry, _preprocess_features


@pytest.fixture(scope="module")
def sample_project():
    return {
        "tipo_proyecto": "implementación ERP",
        "metodologia": "agile",
        "duracion_estimacion": 18.0,
        "presupuesto_estimado": 850000.0,
        "numero_recursos": 14.0,
        "tecnologias": "cloud,IA,big data",
        "complejidad": "alta",
        "experiencia_equipo": 4.0,
        "hitos_clave": 6.0,
    }


def test_models_loaded():
    assert registry.model is not None, "El modelo multiclase principal debe estar cargado"
    assert registry.sobrecosto_model is not None, "El modelo de sobrecosto debe estar cargado"
    assert registry.retraso_model is not None, "El modelo de retraso debe estar cargado"


def test_preprocess_features(sample_project):
    X = _preprocess_features(sample_project)
    assert len(X) == 1, "Debe generar una fila"
    assert "tipo_proyecto_enc" in X.columns
    assert "duracion_estimacion" in X.columns


def test_predict_risk_structure(sample_project):
    result = _predict_risk(sample_project)

    assert "riesgo_general" in result
    assert result["riesgo_general"] in ["Alto", "Medio", "Bajo"]

    assert "probabilidades_riesgo" in result
    probs = result["probabilidades_riesgo"]
    assert len(probs) == 3
    assert abs(sum(probs.values()) - 1.0) < 0.01

    assert "probabilidad_sobrecosto" in result
    assert 0.0 <= result["probabilidad_sobrecosto"] <= 1.0

    assert "probabilidad_retraso" in result
    assert 0.0 <= result["probabilidad_retraso"] <= 1.0

    assert "factores_explicabilidad" in result
    factores = result["factores_explicabilidad"]
    assert isinstance(factores, list)
    assert len(factores) > 0

    first_factor = factores[0]
    assert "factor" in first_factor
    assert "impacto_shap" in first_factor
    assert "direccion" in first_factor
    assert first_factor["direccion"] in ["incrementa_riesgo", "reduce_riesgo"]


def test_shap_signo_indica_riesgo_en_cualquier_clase(sample_project):
    """Positivo es más riesgo tanto si el resultado es "Bajo" como si es "Alto"."""
    facil = _predict_risk({
        **sample_project, "tipo_proyecto": "desarrollo software", "metodologia": "scrum",
        "duracion_estimacion": 12.0, "presupuesto_estimado": 400000.0, "numero_recursos": 8.0,
        "tecnologias": "web", "complejidad": "baja", "experiencia_equipo": 12.0, "hitos_clave": 4.0,
    })
    dificil = _predict_risk({**sample_project, "experiencia_equipo": 1.0})
    assert (facil["riesgo_general"], dificil["riesgo_general"]) == ("Bajo", "Alto")

    def impacto(resultado, factor):
        return next(f["impacto_shap"] for f in resultado["factores_explicabilidad"] if f["factor"] == factor)

    for factor in ("Complejidad", "Experiencia del Equipo"):
        assert impacto(facil, factor) < 0 < impacto(dificil, factor)


def test_shap_coincide_con_tree_explainer(sample_project):
    """pred_contribs da los mismos valores que shap.TreeExplainer."""
    X = _preprocess_features(sample_project)
    ref = np.array(shap.TreeExplainer(registry.model).shap_values(X))
    clases = list(registry.le_riesgo.classes_)
    alto, bajo = clases.index("Alto"), clases.index("Bajo")
    dif = ref[0, :, alto] - ref[0, :, bajo]
    esperado = np.sort(np.abs(dif))[::-1][:5]
    obtenido = [abs(f["impacto_shap"]) for f in _predict_risk(sample_project)["factores_explicabilidad"]]
    assert np.allclose(obtenido, esperado, atol=1e-3)
