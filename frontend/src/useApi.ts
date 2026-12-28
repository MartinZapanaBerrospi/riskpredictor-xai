import { useEffect, useState } from 'react';

export const API_URL = import.meta.env.VITE_API_URL || 'http://127.0.0.1:8000';

export type EstadoApi = 'conectando' | 'iniciando' | 'lista' | 'sin-respuesta';

const AVISO_MS = 2500;
const REINTENTO_MS = 5000;
const LIMITE_MS = 120000;

/**
 * Despierta la API al abrir la página: su servidor gratuito se duerme sin visitas
 * y puede tardar cerca de un minuto en responder.
 */
export function useApi() {
  const [estado, setEstado] = useState<EstadoApi>('conectando');
  const [gestion, setGestion] = useState(false);

  useEffect(() => {
    let activo = true;
    let reintento: ReturnType<typeof setTimeout>;
    const inicio = Date.now();
    const aviso = setTimeout(() => {
      setEstado(e => (e === 'conectando' ? 'iniciando' : e));
    }, AVISO_MS);

    const consultar = async () => {
      try {
        const res = await fetch(`${API_URL}/health`);
        if (!res.ok) throw new Error(String(res.status));
        const data = await res.json();
        if (!activo) return;
        setGestion(data.gestion_habilitada === true);
        setEstado('lista');
      } catch {
        if (!activo) return;
        if (Date.now() - inicio > LIMITE_MS) setEstado('sin-respuesta');
        else reintento = setTimeout(consultar, REINTENTO_MS);
      }
    };
    consultar();

    return () => {
      activo = false;
      clearTimeout(aviso);
      clearTimeout(reintento);
    };
  }, []);

  return { estado, gestion };
}
