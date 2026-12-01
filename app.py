#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Consultorio Integral SaludVida Chone - Página Web Oficial Propia
Desarrollado en Python por: Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor
"""

from http.server import HTTPServer, BaseHTTPRequestHandler
import hashlib
import json
import os
import random
import re
import secrets
import shutil
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime


def _cargar_dotenv(ruta=".env"):
    if not os.path.isfile(ruta):
        return
    try:
        with open(ruta, "r", encoding="utf-8") as f:
            for linea in f:
                s = linea.strip()
                if not s or s.startswith("#") or "=" not in s:
                    continue
                clave, valor = s.split("=", 1)
                clave = clave.strip()
                valor = valor.strip().strip('"').strip("'")
                if clave and clave not in os.environ:
                    os.environ[clave] = valor
    except OSError:
        pass


_cargar_dotenv()

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DB_PATH", os.path.join(BASE_DIR, "consultorio.db"))
BACKUP_DIR = os.environ.get("BACKUP_DIR", os.path.join(BASE_DIR, "respaldos"))

# Configuración opcional para envío automático real por API / Webhook de WhatsApp
WHATSAPP_WEBHOOK_URL = os.environ.get("WHATSAPP_WEBHOOK_URL", "").strip()
WHATSAPP_API_TOKEN = os.environ.get("WHATSAPP_API_TOKEN", "").strip()
PUBLIC_BASE_URL = (
    os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    or os.environ.get("RENDER_EXTERNAL_URL", "").strip().rstrip("/")
)
HORAS_RECORDATORIO_ANTES = max(1, int(os.environ.get("HORAS_RECORDATORIO_ANTES", "24")))
SESSION_TTL_SEGUNDOS = max(300, int(os.environ.get("SESSION_TTL_SEGUNDOS", str(12 * 3600))))
MAX_BODY_BYTES = max(16384, int(os.environ.get("MAX_BODY_BYTES", str(1024 * 1024))))

MI_CONSULTORIO = {
    "nombre": os.environ.get("CONSULTORIO_NOMBRE", "Consultorio Integral SaludVida Chone"),
    "titular": os.environ.get(
        "CONSULTORIO_TITULAR",
        "Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor",
    ),
    "slogan": os.environ.get(
        "CONSULTORIO_SLOGAN",
        "Atención médica cercana, preventiva y digital en Chone, Manabí",
    ),
    "direccion": os.environ.get(
        "CONSULTORIO_DIRECCION",
        "Av. Carlos Alberto Aray y Pichincha, Chone - Manabí, Ecuador",
    ),
    "telefono_whatsapp": os.environ.get("CONSULTORIO_WHATSAPP", "0991563814"),
    "correo": os.environ.get("CONSULTORIO_CORREO", "citas@saludvidachone.ec"),
    "horario_atencion": os.environ.get("CONSULTORIO_HORARIO", "Lunes a Sábado: 08:00 - 18:00"),
}

DATOS_PAGO = {
    "titular": os.environ.get(
        "PAGO_TITULAR",
        "Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor",
    ),
    "deuna_numero": os.environ.get("PAGO_DEUNA_NUMERO", "0991563814"),
    "deuna_alias": os.environ.get("PAGO_DEUNA_ALIAS", "@saludvidachone"),
    "banco": os.environ.get("PAGO_BANCO", "Banco Pichincha / Produbanco (Configura tu banco)"),
    "tipo_cuenta": os.environ.get("PAGO_TIPO_CUENTA", "Cuenta de Ahorros"),
    "numero_cuenta": os.environ.get("PAGO_NUMERO_CUENTA", "2200000000"),
    "identificacion": os.environ.get("PAGO_IDENTIFICACION", "13XXXXXXXX"),
}

SERVICIOS_INICIALES = [
    {
        "id": 1,
        "titulo": "Consulta Médica General Presencial",
        "duracion": "30 min",
        "modalidad": "Presencial",
        "precio": 20.00,
        "descripcion": "Evaluación clínica integral, diagnóstico, toma de signos vitales y plan de tratamiento personalizado en nuestro consultorio en Chone.",
        "incluye": ["Examen físico completo", "Receta digital en PDF", "Control preventivo"],
        "activo": 1,
    },
    {
        "id": 2,
        "titulo": "Teleorientación Médica Virtual",
        "duracion": "25 min",
        "modalidad": "Teleorientación",
        "precio": 15.00,
        "descripcion": "Atención por videollamada cifrada desde la comodidad de tu hogar para seguimiento clínico, lectura de exámenes y orientación médica.",
        "incluye": ["Videollamada segura TLS", "Revisión de exámenes", "Receta digital inmediata"],
        "activo": 1,
    },
    {
        "id": 3,
        "titulo": "Paquete Chequeo Preventivo Integral",
        "duracion": "45 min",
        "modalidad": "Presencial",
        "precio": 35.00,
        "descripcion": "Control completo de presión arterial, glucosa capilar, índice de masa corporal, valoración nutricional y plan de hábitos saludables.",
        "incluye": ["Control presión y glucosa", "Plan nutricional básico", "Informe digital completo"],
        "activo": 1,
    },
    {
        "id": 4,
        "titulo": "Control Subsecuente y Seguimiento",
        "duracion": "20 min",
        "modalidad": "Presencial / Virtual",
        "precio": 12.00,
        "descripcion": "Consulta de revisión tras tratamiento previo para ajustar medicación y verificar tu recuperación.",
        "incluye": ["Revisión de evolución", "Actualización de receta", "Seguimiento por WhatsApp"],
        "activo": 1,
    },
]

HORARIOS_DISPONIBLES = [
    "08:00", "08:30", "09:00", "09:30", "10:00", "10:30", "11:00", "11:30",
    "12:00", "12:30", "13:00", "13:30", "14:00", "14:30", "15:00", "15:30",
    "16:00", "16:30", "17:00", "17:30", "18:00",
]

# 0=Lunes ... 6=Domingo
DIAS_SEMANA_NOMBRES = {
    0: "Lunes",
    1: "Martes",
    2: "Miércoles",
    3: "Jueves",
    4: "Viernes",
    5: "Sábado",
    6: "Domingo",
}

REGLAS_SEMANA_INICIALES = [
    {"dia_semana": 0, "modo": "rango", "hora_inicio": "08:30", "hora_fin": "17:30", "intervalo_minutos": 30, "motivo": "Jornada regular"},
    {"dia_semana": 1, "modo": "rango", "hora_inicio": "08:30", "hora_fin": "17:30", "intervalo_minutos": 30, "motivo": "Jornada regular"},
    {"dia_semana": 2, "modo": "rango", "hora_inicio": "08:30", "hora_fin": "17:30", "intervalo_minutos": 30, "motivo": "Jornada regular"},
    {"dia_semana": 3, "modo": "rango", "hora_inicio": "08:30", "hora_fin": "17:30", "intervalo_minutos": 30, "motivo": "Jornada regular"},
    {"dia_semana": 4, "modo": "rango", "hora_inicio": "08:30", "hora_fin": "17:30", "intervalo_minutos": 30, "motivo": "Jornada regular"},
    {"dia_semana": 5, "modo": "manana", "hora_inicio": "08:30", "hora_fin": "12:00", "intervalo_minutos": 30, "motivo": "Solo atención por la mañana"},
    {"dia_semana": 6, "modo": "cerrado", "hora_inicio": "08:00", "hora_fin": "18:00", "intervalo_minutos": 30, "motivo": "Domingo sin atención"},
]

HORAS_MINIMAS_CANCELACION = 12
MODOS_HORARIO_VALIDOS = {"rango", "jornada_regular", "manana", "tarde", "cerrado"}
ESTADOS_VALIDOS = {"Confirmada", "Atendida", "No asistió", "Cancelada"}

_ENV_ADMIN_USER = os.environ.get("ADMIN_USER", "").strip()
_ENV_ADMIN_PASS = os.environ.get("ADMIN_PASS", "")
ADMIN_USER = _ENV_ADMIN_USER or "anthonyloor761@gmail.com"
_ADMIN_RAW_PASS = _ENV_ADMIN_PASS if _ENV_ADMIN_PASS else "Antho758"
ADMIN_PASS_HASH = hashlib.sha256(_ADMIN_RAW_PASS.encode("utf-8")).hexdigest()

# Almacena {token: {"usuario": str, "expira_en": float}}
SESIONES_ACTIVAS = {}
_LOCK_SESIONES = threading.Lock()
_LOCK_AUTOMATIZACION = threading.Lock()
_WORKER_INICIADO = False


def _get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=15.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA busy_timeout = 10000")
    return conn


def _es_hora_hhmm(valor: str) -> bool:
    if not re.fullmatch(r"\d{2}:\d{2}", (valor or "").strip()):
        return False
    hh, mm = map(int, valor.strip().split(":"))
    return 0 <= hh <= 23 and 0 <= mm <= 59


def _hora_a_minutos(hhmm: str) -> int:
    hh, mm = map(int, hhmm.split(":"))
    return hh * 60 + mm


def _minutos_a_hora(minutos: int) -> str:
    hh = minutos // 60
    mm = minutos % 60
    return f"{hh:02d}:{mm:02d}"


def _normalizar_intervalo(valor) -> int:
    try:
        mins = int(valor)
    except (TypeError, ValueError):
        return 30
    return max(5, min(240, mins))


def _normalizar_regla(
    modo: str,
    hora_inicio: str,
    hora_fin: str,
    motivo: str = "",
    intervalo_minutos=30,
) -> tuple[str, str, str, str, int]:
    modo_limpio = (modo or "rango").strip().lower()
    if modo_limpio == "jornada_regular":
        modo_limpio = "rango"
    if modo_limpio not in MODOS_HORARIO_VALIDOS:
        modo_limpio = "rango"

    intervalo_limpio = _normalizar_intervalo(intervalo_minutos)
    ini = hora_inicio.strip() if _es_hora_hhmm(hora_inicio) else "08:30"
    fin = hora_fin.strip() if _es_hora_hhmm(hora_fin) else "17:30"

    if modo_limpio == "manana":
        ini = ini if _hora_a_minutos(ini) < _hora_a_minutos("12:00") else "08:00"
        if not _es_hora_hhmm(hora_fin) or _hora_a_minutos(fin) > _hora_a_minutos("12:00"):
            fin = "12:00"
    elif modo_limpio == "tarde":
        if not _es_hora_hhmm(hora_inicio) or _hora_a_minutos(ini) < _hora_a_minutos("12:00"):
            ini = "12:00"
        if _hora_a_minutos(fin) <= _hora_a_minutos(ini):
            fin = "18:00"

    if modo_limpio == "rango" and _hora_a_minutos(fin) < _hora_a_minutos(ini):
        fin = ini

    motivo_limpio = " ".join((motivo or "").split())[:120]
    return modo_limpio, ini, fin, motivo_limpio, intervalo_limpio


def _describir_regla(
    modo: str,
    hora_inicio: str,
    hora_fin: str,
    motivo: str = "",
    intervalo_minutos: int = 30,
) -> str:
    extra = f" ({motivo})" if motivo else ""
    if modo == "cerrado":
        return f"Cerrado / Feriado — No hay atención{extra}"
    cadencia = f" • Cada {intervalo_minutos} min"
    if modo == "manana":
        return f"Solo mañana: {hora_inicio} hasta las {hora_fin}{cadencia}{extra}"
    if modo == "tarde":
        return f"Solo tarde (después del mediodía): {hora_inicio} hasta las {hora_fin}{cadencia}{extra}"
    return f"Atención de {hora_inicio} hasta las {hora_fin}{cadencia}{extra}"


def _generar_slots_regla(
    modo: str,
    hora_inicio: str,
    hora_fin: str,
    intervalo_minutos: int = 30,
) -> list[str]:
    if modo == "cerrado":
        return []
    if not (_es_hora_hhmm(hora_inicio) and _es_hora_hhmm(hora_fin)):
        return list(HORARIOS_DISPONIBLES)

    paso = _normalizar_intervalo(intervalo_minutos)
    m_ini = _hora_a_minutos(hora_inicio)
    m_fin = _hora_a_minutos(hora_fin)

    if modo == "manana":
        m_fin = min(m_fin, _hora_a_minutos("12:00"))
    elif modo == "tarde":
        m_ini = max(m_ini, _hora_a_minutos("12:00"))

    if m_fin < m_ini or m_ini < 0 or m_fin >= 24 * 60:
        return []

    # Bloqueo de almuerzo: excluye 12:00 y 12:30 (de 12:00 hasta antes de las 13:00)
    m_alm_ini = _hora_a_minutos("12:00")
    m_alm_fin = _hora_a_minutos("13:00")

    slots = []
    actual = m_ini
    while actual <= m_fin:
        en_almuerzo = (modo == "rango") and (m_alm_ini <= actual < m_alm_fin)
        if not en_almuerzo:
            slots.append(_minutos_a_hora(actual))
        actual += paso
    return slots


def _hora_permitida_por_regla(
    hora: str,
    modo: str,
    hora_inicio: str,
    hora_fin: str,
    intervalo_minutos: int = 30,
) -> bool:
    if not _es_hora_hhmm(hora) or modo == "cerrado":
        return False
    slots = _generar_slots_regla(modo, hora_inicio, hora_fin, intervalo_minutos)
    return hora.strip() in slots


def _obtener_regla_para_fecha(fecha: str) -> dict:
    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", (fecha or "").strip()):
        return {
            "origen": "defecto",
            "modo": "rango",
            "hora_inicio": "08:30",
            "hora_fin": "17:30",
            "intervalo_minutos": 30,
            "motivo": "",
            "descripcion": _describir_regla("rango", "08:30", "17:30", "", 30),
        }

    with _get_conn() as conn:
        row_fecha = conn.execute(
            """
            SELECT fecha, modo, hora_inicio, hora_fin, intervalo_minutos, motivo
            FROM reglas_fecha
            WHERE fecha = ?
            """,
            (fecha,),
        ).fetchone()
        if row_fecha:
            modo, ini, fin, motivo, intervalo = _normalizar_regla(
                row_fecha["modo"],
                row_fecha["hora_inicio"],
                row_fecha["hora_fin"],
                row_fecha["motivo"],
                row_fecha["intervalo_minutos"],
            )
            return {
                "origen": "fecha",
                "fecha": row_fecha["fecha"],
                "modo": modo,
                "hora_inicio": ini,
                "hora_fin": fin,
                "intervalo_minutos": intervalo,
                "motivo": motivo,
                "descripcion": _describir_regla(modo, ini, fin, motivo, intervalo),
            }

        dt = datetime.strptime(fecha, "%Y-%m-%d")
        dia_idx = dt.weekday()
        row_sem = conn.execute(
            """
            SELECT dia_semana, modo, hora_inicio, hora_fin, intervalo_minutos, motivo
            FROM reglas_semana
            WHERE dia_semana = ?
            """,
            (dia_idx,),
        ).fetchone()

    if row_sem:
        modo, ini, fin, motivo, intervalo = _normalizar_regla(
            row_sem["modo"],
            row_sem["hora_inicio"],
            row_sem["hora_fin"],
            row_sem["motivo"],
            row_sem["intervalo_minutos"],
        )
        return {
            "origen": "semana",
            "dia_semana": dia_idx,
            "dia_nombre": DIAS_SEMANA_NOMBRES.get(dia_idx, ""),
            "modo": modo,
            "hora_inicio": ini,
            "hora_fin": fin,
            "intervalo_minutos": intervalo,
            "motivo": motivo,
            "descripcion": _describir_regla(modo, ini, fin, motivo, intervalo),
        }

    return {
        "origen": "defecto",
        "modo": "rango",
        "hora_inicio": "08:30",
        "hora_fin": "17:30",
        "intervalo_minutos": 30,
        "motivo": "",
        "descripcion": _describir_regla("rango", "08:30", "17:30", "", 30),
    }


def _obtener_todas_reglas() -> dict:
    with _get_conn() as conn:
        rows_sem = conn.execute(
            """
            SELECT dia_semana, modo, hora_inicio, hora_fin, intervalo_minutos, motivo
            FROM reglas_semana
            ORDER BY dia_semana ASC
            """
        ).fetchall()
        rows_fec = conn.execute(
            """
            SELECT fecha, modo, hora_inicio, hora_fin, intervalo_minutos, motivo
            FROM reglas_fecha
            ORDER BY fecha ASC
            """
        ).fetchall()

    semana = []
    for r in rows_sem:
        idx = int(r["dia_semana"])
        modo, ini, fin, motivo, intervalo = _normalizar_regla(
            r["modo"], r["hora_inicio"], r["hora_fin"], r["motivo"], r["intervalo_minutos"]
        )
        semana.append({
            "dia_semana": idx,
            "dia_nombre": DIAS_SEMANA_NOMBRES.get(idx, str(idx)),
            "modo": modo,
            "hora_inicio": ini,
            "hora_fin": fin,
            "intervalo_minutos": intervalo,
            "motivo": motivo,
            "descripcion": _describir_regla(modo, ini, fin, motivo, intervalo),
        })

    fechas = []
    for r in rows_fec:
        modo, ini, fin, motivo, intervalo = _normalizar_regla(
            r["modo"], r["hora_inicio"], r["hora_fin"], r["motivo"], r["intervalo_minutos"]
        )
        fechas.append({
            "fecha": r["fecha"],
            "modo": modo,
            "hora_inicio": ini,
            "hora_fin": fin,
            "intervalo_minutos": intervalo,
            "motivo": motivo,
            "descripcion": _describir_regla(modo, ini, fin, motivo, intervalo),
        })

    return {"semana": semana, "fechas": fechas}


def _fila_a_servicio(row) -> dict:
    try:
        incluye = json.loads(row["incluye_json"] or "[]")
        if not isinstance(incluye, list):
            incluye = []
    except json.JSONDecodeError:
        incluye = []
    return {
        "id": int(row["id"]),
        "titulo": row["titulo"],
        "duracion": row["duracion"],
        "modalidad": row["modalidad"],
        "precio": round(float(row["precio"]), 2),
        "descripcion": row["descripcion"],
        "incluye": [str(x).strip() for x in incluye if str(x).strip()],
        "activo": int(row["activo"]),
    }


def _obtener_servicios(solo_activos: bool = False) -> list:
    sql = """
        SELECT id, titulo, duracion, modalidad, precio, descripcion, incluye_json, activo
        FROM servicios
    """
    if solo_activos:
        sql += " WHERE activo = 1"
    sql += " ORDER BY id ASC"
    with _get_conn() as conn:
        rows = conn.execute(sql).fetchall()
    return [_fila_a_servicio(r) for r in rows]


def _obtener_servicio_por_id(servicio_id: int) -> dict | None:
    with _get_conn() as conn:
        row = conn.execute(
            """
            SELECT id, titulo, duracion, modalidad, precio, descripcion, incluye_json, activo
            FROM servicios
            WHERE id = ?
            """,
            (servicio_id,),
        ).fetchone()
    return _fila_a_servicio(row) if row else None


def _fecha_turno_valida(fecha_str: str) -> str:
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", (fecha_str or "").strip()):
        return fecha_str.strip()
    return datetime.now().strftime("%Y-%m-%d")


def _siguiente_turno_diario(conn, fecha_str: str) -> int:
    row = conn.execute(
        """
        SELECT COALESCE(MAX(numero_turno), 0) AS max_turno
        FROM citas
        WHERE fecha = ?
        """,
        (fecha_str,),
    ).fetchone()
    return int(row["max_turno"] or 0) + 1


def _recalcular_turnos_diarios(conn):
    rows = conn.execute(
        """
        SELECT id, fecha, numero_turno
        FROM citas
        ORDER BY fecha ASC, hora ASC, id ASC
        """
    ).fetchall()
    contadores_dia = {}
    for r in rows:
        fecha_key = _fecha_turno_valida(r["fecha"] or "")
        contadores_dia[fecha_key] = contadores_dia.get(fecha_key, 0) + 1
        turno_correlativo = contadores_dia[fecha_key]
        if int(r["numero_turno"] or 0) != turno_correlativo:
            conn.execute(
                "UPDATE citas SET numero_turno = ? WHERE id = ?",
                (turno_correlativo, r["id"]),
            )


def init_db():
    db_parent = os.path.dirname(os.path.abspath(DB_PATH))
    if db_parent:
        os.makedirs(db_parent, exist_ok=True)
    with _get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS servicios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                duracion TEXT NOT NULL,
                modalidad TEXT NOT NULL,
                precio REAL NOT NULL,
                descripcion TEXT NOT NULL,
                incluye_json TEXT NOT NULL DEFAULT '[]',
                activo INTEGER NOT NULL DEFAULT 1
            )
            """
        )

        cur_srv = conn.execute("SELECT COUNT(*) AS total FROM servicios")
        if cur_srv.fetchone()["total"] == 0:
            for srv in SERVICIOS_INICIALES:
                conn.execute(
                    """
                    INSERT INTO servicios (id, titulo, duracion, modalidad, precio, descripcion, incluye_json, activo)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        srv["id"],
                        srv["titulo"],
                        srv["duracion"],
                        srv["modalidad"],
                        srv["precio"],
                        srv["descripcion"],
                        json.dumps(srv["incluye"], ensure_ascii=False),
                        srv["activo"],
                    ),
                )
        else:
            for srv in SERVICIOS_INICIALES:
                conn.execute(
                    """
                    UPDATE servicios
                    SET titulo = ?, modalidad = ?, descripcion = ?, incluye_json = ?
                    WHERE id = ? AND titulo IN (
                        'Consulta Medica General Presencial',
                        'Teleorientacion Medica Virtual',
                        'Paquete Chequeo Preventivo Integral',
                        'Control Subsecuente y Seguimiento'
                    )
                    """,
                    (
                        srv["titulo"],
                        srv["modalidad"],
                        srv["descripcion"],
                        json.dumps(srv["incluye"], ensure_ascii=False),
                        srv["id"],
                    ),
                )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reglas_semana (
                dia_semana INTEGER PRIMARY KEY,
                modo TEXT NOT NULL DEFAULT 'rango',
                hora_inicio TEXT NOT NULL DEFAULT '08:30',
                hora_fin TEXT NOT NULL DEFAULT '17:30',
                intervalo_minutos INTEGER NOT NULL DEFAULT 30,
                motivo TEXT NOT NULL DEFAULT ''
            )
            """
        )
        cols_sem = {row["name"] for row in conn.execute("PRAGMA table_info(reglas_semana)").fetchall()}
        if "intervalo_minutos" not in cols_sem:
            conn.execute("ALTER TABLE reglas_semana ADD COLUMN intervalo_minutos INTEGER NOT NULL DEFAULT 30")

        cur_sem = conn.execute("SELECT COUNT(*) AS total FROM reglas_semana")
        if cur_sem.fetchone()["total"] == 0:
            for r in REGLAS_SEMANA_INICIALES:
                conn.execute(
                    """
                    INSERT INTO reglas_semana (dia_semana, modo, hora_inicio, hora_fin, intervalo_minutos, motivo)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        r["dia_semana"],
                        r["modo"],
                        r["hora_inicio"],
                        r["hora_fin"],
                        r["intervalo_minutos"],
                        r["motivo"],
                    ),
                )
        else:
            conn.execute(
                """
                UPDATE reglas_semana
                SET motivo = 'Solo atención por la mañana'
                WHERE dia_semana = 5 AND motivo = 'Solo atencion por la manana'
                """
            )
            conn.execute(
                """
                UPDATE reglas_semana
                SET motivo = 'Domingo sin atención'
                WHERE dia_semana = 6 AND motivo = 'Domingo sin atencion'
                """
            )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS reglas_fecha (
                fecha TEXT PRIMARY KEY,
                modo TEXT NOT NULL DEFAULT 'cerrado',
                hora_inicio TEXT NOT NULL DEFAULT '08:30',
                hora_fin TEXT NOT NULL DEFAULT '17:30',
                intervalo_minutos INTEGER NOT NULL DEFAULT 30,
                motivo TEXT NOT NULL DEFAULT ''
            )
            """
        )
        cols_fec = {row["name"] for row in conn.execute("PRAGMA table_info(reglas_fecha)").fetchall()}
        if "intervalo_minutos" not in cols_fec:
            conn.execute("ALTER TABLE reglas_fecha ADD COLUMN intervalo_minutos INTEGER NOT NULL DEFAULT 30")

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS citas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero_turno INTEGER NOT NULL DEFAULT 1,
                codigo TEXT UNIQUE NOT NULL,
                paciente TEXT NOT NULL,
                cedula TEXT NOT NULL,
                whatsapp TEXT NOT NULL,
                servicio_id INTEGER NOT NULL,
                servicio_nombre TEXT NOT NULL,
                modalidad TEXT NOT NULL,
                fecha TEXT NOT NULL,
                hora TEXT NOT NULL,
                metodo_pago TEXT NOT NULL,
                referencia_pago TEXT NOT NULL DEFAULT '',
                precio REAL NOT NULL,
                estado TEXT NOT NULL DEFAULT 'Confirmada',
                indicaciones TEXT NOT NULL,
                creado_en TEXT NOT NULL,
                confirmacion_enviada INTEGER NOT NULL DEFAULT 0,
                recordatorio_24h_enviado INTEGER NOT NULL DEFAULT 0,
                receta_vista INTEGER NOT NULL DEFAULT 0,
                receta_vista_en TEXT NOT NULL DEFAULT ''
            )
            """
        )
        cols = {row["name"] for row in conn.execute("PRAGMA table_info(citas)").fetchall()}
        if "numero_turno" not in cols:
            conn.execute("ALTER TABLE citas ADD COLUMN numero_turno INTEGER NOT NULL DEFAULT 1")
        if "referencia_pago" not in cols:
            conn.execute("ALTER TABLE citas ADD COLUMN referencia_pago TEXT NOT NULL DEFAULT ''")
        if "confirmacion_enviada" not in cols:
            conn.execute("ALTER TABLE citas ADD COLUMN confirmacion_enviada INTEGER NOT NULL DEFAULT 0")
        if "recordatorio_24h_enviado" not in cols:
            conn.execute("ALTER TABLE citas ADD COLUMN recordatorio_24h_enviado INTEGER NOT NULL DEFAULT 0")
        if "receta_vista" not in cols:
            conn.execute("ALTER TABLE citas ADD COLUMN receta_vista INTEGER NOT NULL DEFAULT 0")
        if "receta_vista_en" not in cols:
            conn.execute("ALTER TABLE citas ADD COLUMN receta_vista_en TEXT NOT NULL DEFAULT ''")

        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_citas_horario_activo
            ON citas (fecha, hora)
            WHERE estado != 'Cancelada'
            """
        )
        conn.execute(
            """
            CREATE UNIQUE INDEX IF NOT EXISTS idx_citas_paciente_horario_activo
            ON citas (cedula, fecha, hora)
            WHERE estado != 'Cancelada'
            """
        )

        cur = conn.execute("SELECT COUNT(*) AS total FROM citas")
        if cur.fetchone()["total"] == 0:
            conn.execute(
                """
                INSERT INTO citas (
                    numero_turno, codigo, paciente, cedula, whatsapp, servicio_id, servicio_nombre,
                    modalidad, fecha, hora, metodo_pago, referencia_pago, precio,
                    estado, indicaciones, creado_en, confirmacion_enviada, recordatorio_24h_enviado,
                    receta_vista, receta_vista_en
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    1,
                    "SV-2026-101",
                    "Carlos Alberto Zambrano",
                    "1312457890",
                    "0991563814",
                    1,
                    "Consulta Médica General Presencial",
                    "Presencial",
                    "2026-11-30",
                    "09:30",
                    "Deuna! / Billetera Móvil",
                    "REF-98412",
                    20.00,
                    "Confirmada",
                    "Mantener hidratación adecuada (2 litros de agua al día), dieta baja en sodio y control de presión arterial en 7 días.",
                    datetime.now().isoformat(),
                    1,
                    0,
                    0,
                    "",
                ),
            )
        _recalcular_turnos_diarios(conn)
        conn.commit()


def _telefono_e164_ec(celular: str) -> str:
    digitos = re.sub(r"[^0-9]", "", celular or "")
    if digitos.startswith("0") and len(digitos) == 10:
        return f"593{digitos[1:]}"
    return digitos


def _construir_url_receta_paciente(
    codigo: str,
    cedula: str = "",
    host_header: str = "",
    proto_header: str = "",
) -> str:
    cod_limpio = urllib.parse.quote((codigo or "").strip().upper())
    ced_limpia = urllib.parse.quote((cedula or "").strip())
    if PUBLIC_BASE_URL:
        base = PUBLIC_BASE_URL
    elif host_header:
        proto_limpio = (proto_header or "").split(",")[0].strip().lower()
        if proto_limpio in ("http", "https"):
            esquema = proto_limpio
        else:
            es_local = host_header.startswith("localhost") or host_header.startswith("127.0.0.1")
            esquema = "http" if es_local else "https"
        base = f"{esquema}://{host_header}"
    else:
        port = int(os.environ.get("PORT", 8080))
        base = f"http://localhost:{port}"
    query = f"?cedula={ced_limpia}&codigo={cod_limpio}" if ced_limpia else f"?codigo={cod_limpio}"
    return f"{base}/{query}#consultar"


def _es_modalidad_virtual(modalidad: str) -> bool:
    return bool(re.search(r"virtual|teleorientaci", modalidad or "", re.IGNORECASE))


def _construir_mensaje_automatico(tipo: str, cita: dict, url_receta: str = "") -> str:
    codigo = cita.get("codigo", "")
    turno = int(cita.get("numero_turno") or 1)
    paciente = cita.get("paciente", "")
    servicio = cita.get("servicio_nombre", "")
    modalidad = cita.get("modalidad", "")
    fecha = cita.get("fecha", "")
    hora = cita.get("hora", "")
    precio = float(cita.get("precio", 0) or 0)
    es_virtual = _es_modalidad_virtual(modalidad)

    if tipo == "confirmacion":
        cabecera = (
            f"SaludVida Chone: Cita virtual confirmada (Turno #{turno} • Código: {codigo})."
            if es_virtual
            else f"SaludVida Chone: Cita presencial confirmada (Turno #{turno})."
        )
        return (
            f"{cabecera}\n"
            f"Paciente: {paciente}\n"
            f"Servicio: {servicio} ({modalidad})\n"
            f"Fecha: {fecha} | Hora: {hora}\n"
            f"Total: ${precio:.2f} USD"
        )

    if tipo == "receta_emitida":
        indicaciones = (cita.get("indicaciones") or "").strip()
        link_linea = f"\nVer / Descargar receta: {url_receta}" if url_receta else ""
        receta_linea = f"\nIndicaciones:\n{indicaciones}" if indicaciones else ""
        return (
            f"SaludVida Chone: Tu receta digital (Turno #{turno}) está lista.\n"
            f"Paciente: {paciente}\n"
            f"Servicio: {servicio} ({modalidad})\n"
            f"Fecha: {fecha} | Hora: {hora}"
            f"{receta_linea}{link_linea}"
        )

    return (
        f"SaludVida Chone: Recordatorio de tu cita en menos de 24h (Turno #{turno}).\n"
        f"Paciente: {paciente}\n"
        f"Servicio: {servicio} ({modalidad})\n"
        f"Fecha: {fecha} | Hora: {hora}"
    )


def _disparar_envio_whatsapp_automatico(tipo: str, cita: dict, url_receta: str = "") -> bool:
    telefono = _telefono_e164_ec(cita.get("whatsapp", ""))
    link_receta = url_receta or _construir_url_receta_paciente(
        cita.get("codigo", ""), cita.get("cedula", "")
    )
    texto = _construir_mensaje_automatico(tipo, cita, url_receta=link_receta)
    payload = {
        "evento": tipo,
        "telefono": telefono,
        "numero_turno": int(cita.get("numero_turno") or 1),
        "codigo": cita.get("codigo", ""),
        "cedula": cita.get("cedula", ""),
        "paciente": cita.get("paciente", ""),
        "fecha": cita.get("fecha", ""),
        "hora": cita.get("hora", ""),
        "servicio": cita.get("servicio_nombre", ""),
        "indicaciones": cita.get("indicaciones", ""),
        "url_receta": link_receta,
        "documento_url": link_receta,
        "mensaje": texto,
    }

    if WHATSAPP_WEBHOOK_URL:
        req = urllib.request.Request(
            WHATSAPP_WEBHOOK_URL,
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={"Content-Type": "application/json; charset=utf-8"},
            method="POST",
        )
        if WHATSAPP_API_TOKEN:
            req.add_header("Authorization", f"Bearer {WHATSAPP_API_TOKEN}")
        try:
            with urllib.request.urlopen(req, timeout=8) as resp:
                return 200 <= resp.status < 300
        except (urllib.error.URLError, TimeoutError, OSError):
            return False

    print(f"[AUTO-WHATSAPP:{tipo}][SIMULADO] -> {telefono} | Turno #{cita.get('numero_turno', 1)} | {cita.get('codigo')}")
    return False


def _procesar_confirmacion_automatica(codigo: str):
    with _LOCK_AUTOMATIZACION:
        with _get_conn() as conn:
            row = conn.execute(
                """
                SELECT numero_turno, codigo, paciente, cedula, whatsapp,
                       servicio_nombre, modalidad, fecha, hora, precio, estado, confirmacion_enviada
                FROM citas
                WHERE codigo = ?
                """,
                (codigo,),
            ).fetchone()
            if not row or row["estado"] == "Cancelada" or int(row["confirmacion_enviada"] or 0) == 1:
                return
            cita_dict = dict(row)

        if _disparar_envio_whatsapp_automatico("confirmacion", cita_dict):
            with _get_conn() as conn:
                conn.execute(
                    "UPDATE citas SET confirmacion_enviada = 1 WHERE codigo = ?",
                    (codigo,),
                )
                conn.commit()


def _procesar_receta_emitida_whatsapp(codigo: str, url_receta: str = "") -> bool:
    with _LOCK_AUTOMATIZACION:
        with _get_conn() as conn:
            row = conn.execute(
                """
                SELECT numero_turno, codigo, paciente, cedula, whatsapp,
                       servicio_nombre, modalidad, fecha, hora, precio, estado, indicaciones
                FROM citas
                WHERE UPPER(codigo) = UPPER(?)
                """,
                (codigo,),
            ).fetchone()
            if not row:
                return False
            cita_dict = dict(row)

    return _disparar_envio_whatsapp_automatico("receta_emitida", cita_dict, url_receta=url_receta)


def _procesar_recordatorios_24h():
    ahora = datetime.now()
    with _LOCK_AUTOMATIZACION:
        with _get_conn() as conn:
            rows = conn.execute(
                """
                SELECT numero_turno, codigo, paciente, cedula, whatsapp,
                       servicio_nombre, modalidad, fecha, hora, precio, estado, recordatorio_24h_enviado
                FROM citas
                WHERE estado = 'Confirmada' AND COALESCE(recordatorio_24h_enviado, 0) = 0
                """
            ).fetchall()

        for r in rows:
            fecha_str = r["fecha"] or ""
            hora_str = r["hora"] if _es_hora_hhmm(r["hora"] or "") else "00:00"
            try:
                dt_cita = datetime.strptime(f"{fecha_str} {hora_str}", "%Y-%m-%d %H:%M")
            except ValueError:
                continue

            horas_restantes = (dt_cita - ahora).total_seconds() / 3600.0
            if 0 < horas_restantes <= HORAS_RECORDATORIO_ANTES:
                cita_dict = dict(r)
                if _disparar_envio_whatsapp_automatico("recordatorio_24h", cita_dict):
                    with _get_conn() as conn:
                        conn.execute(
                            "UPDATE citas SET recordatorio_24h_enviado = 1 WHERE codigo = ?",
                            (r["codigo"],),
                        )
                        conn.commit()


def _loop_automatizacion_mensajes():
    while True:
        try:
            _procesar_recordatorios_24h()
        except Exception:
            pass
        time.sleep(60)


def iniciar_automatizacion_mensajes():
    global _WORKER_INICIADO
    with _LOCK_AUTOMATIZACION:
        if _WORKER_INICIADO:
            return
        _WORKER_INICIADO = True
    try:
        _procesar_recordatorios_24h()
    except Exception:
        pass
    hilo = threading.Thread(target=_loop_automatizacion_mensajes, daemon=True)
    hilo.start()


def crear_respaldo_db() -> str:
    os.makedirs(BACKUP_DIR, exist_ok=True)
    sello = datetime.now().strftime("%Y%m%d_%H%M%S")
    nombre_archivo = f"consultorio_respaldo_{sello}.db"
    destino = os.path.join(BACKUP_DIR, nombre_archivo)
    with _get_conn() as origen, sqlite3.connect(destino) as copia:
        origen.backup(copia)
    if not os.path.isfile(destino) and os.path.isfile(DB_PATH):
        shutil.copy2(DB_PATH, destino)
    return nombre_archivo


def _hash_pass(password: str) -> str:
    return hashlib.sha256((password or "").encode("utf-8")).hexdigest()


def _crear_sesion_admin(usuario: str) -> str:
    token = secrets.token_hex(24)
    expira = time.time() + SESSION_TTL_SEGUNDOS
    with _LOCK_SESIONES:
        ahora = time.time()
        expirados = [k for k, v in SESIONES_ACTIVAS.items() if v.get("expira_en", 0) <= ahora]
        for k in expirados:
            del SESIONES_ACTIVAS[k]
        SESIONES_ACTIVAS[token] = {"usuario": usuario, "expira_en": expira}
    return token


def _verificar_token(headers) -> bool:
    auth = headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return False
    token = auth.removeprefix("Bearer ").strip()
    if not token:
        return False
    with _LOCK_SESIONES:
        sesion = SESIONES_ACTIVAS.get(token)
        if not sesion:
            return False
        if sesion.get("expira_en", 0) <= time.time():
            del SESIONES_ACTIVAS[token]
            return False
        # Renovación deslizante de sesión
        sesion["expira_en"] = time.time() + SESSION_TTL_SEGUNDOS
        return True


def _horarios_ocupados_en_fecha(fecha: str, excluir_codigo: str = "") -> set:
    with _get_conn() as conn:
        if excluir_codigo:
            rows = conn.execute(
                "SELECT hora FROM citas WHERE fecha = ? AND estado != 'Cancelada' AND UPPER(codigo) != UPPER(?)",
                (fecha, excluir_codigo),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT hora FROM citas WHERE fecha = ? AND estado != 'Cancelada'",
                (fecha,),
            ).fetchall()
    return {r["hora"] for r in rows}


def _sanitizar_slug(codigo: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]", "", (codigo or "").strip().upper())


def _es_cedula_valida(valor: str) -> bool:
    return bool(re.fullmatch(r"\d{10}", (valor or "").strip()))


def _es_celular_valido(valor: str) -> bool:
    return bool(re.fullmatch(r"09\d{8}", (valor or "").strip()))


def _es_fecha_hora_pasada(fecha_str: str, hora_str: str = "23:59") -> bool:
    try:
        parte_hora = hora_str if re.fullmatch(r"\d{2}:\d{2}", hora_str or "") else "23:59"
        dt_cita = datetime.strptime(f"{fecha_str} {parte_hora}", "%Y-%m-%d %H:%M")
        return dt_cita < datetime.now()
    except ValueError:
        return False


def _horas_restantes_cita(fecha_str: str, hora_str: str) -> float | None:
    try:
        parte_hora = hora_str if re.fullmatch(r"\d{2}:\d{2}", hora_str or "") else "00:00"
        dt_cita = datetime.strptime(f"{fecha_str} {parte_hora}", "%Y-%m-%d %H:%M")
        return (dt_cita - datetime.now()).total_seconds() / 3600.0
    except ValueError:
        return None


def _puede_cancelar_paciente(fecha_str: str, hora_str: str) -> tuple[bool, str]:
    horas_restantes = _horas_restantes_cita(fecha_str, hora_str)
    if horas_restantes is None:
        return False, "Fecha u hora de la cita no válida."
    if horas_restantes < HORAS_MINIMAS_CANCELACION:
        return (
            False,
            f"No es posible cancelar ni reprogramar con menos de {HORAS_MINIMAS_CANCELACION} horas de anticipación. Si tienes un inconveniente, escríbenos por WhatsApp.",
        )
    return True, ""


def _enriquecer_cita(row_dict: dict) -> dict:
    cita = dict(row_dict)
    estado_actual = cita.get("estado", "Confirmada")
    ya_paso = _es_fecha_hora_pasada(cita.get("fecha", ""), cita.get("hora", ""))
    puede_gestionar, motivo_bloqueo = _puede_cancelar_paciente(
        cita.get("fecha", ""), cita.get("hora", "")
    )
    permitido_cli = (estado_actual == "Confirmada") and puede_gestionar
    horas_rest = _horas_restantes_cita(cita.get("fecha", ""), cita.get("hora", ""))
    rec_enviado = int(cita.get("recordatorio_24h_enviado") or 0) == 1
    conf_enviada = int(cita.get("confirmacion_enviada") or 0) == 1
    recordatorio_24h_activo = (
        estado_actual == "Confirmada"
        and not rec_enviado
        and horas_rest is not None
        and 0 < horas_rest <= HORAS_RECORDATORIO_ANTES
    )
    fecha_dia = _fecha_turno_valida(cita.get("fecha", ""))
    turno_num = int(cita.get("numero_turno") or 1)

    cita["numero_turno"] = turno_num
    cita["fecha_turno"] = fecha_dia
    cita["turno_etiqueta"] = f"Turno #{turno_num}"
    cita["ya_paso"] = ya_paso
    cita["confirmacion_enviada"] = 1 if conf_enviada else 0
    cita["recordatorio_24h_enviado"] = 1 if rec_enviado else 0
    cita["recordatorio_24h_activo"] = recordatorio_24h_activo
    cita["puede_cancelar_paciente"] = permitido_cli
    cita["puede_reprogramar_paciente"] = permitido_cli
    cita["motivo_bloqueo_cancelacion"] = (
        "" if estado_actual != "Confirmada" else motivo_bloqueo
    )
    cita["receta_vista"] = int(cita.get("receta_vista") or 0)
    cita["receta_vista_en"] = str(cita.get("receta_vista_en") or "")
    if estado_actual == "Confirmada" and ya_paso:
        cita["estado_visual"] = "Vencida / Pasada"
    else:
        cita["estado_visual"] = estado_actual
    return cita


HTML_PAGE = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Consultorio Integral SaludVida Chone | Sitio Web Oficial</title>
  <style>
    :root {
      --primary: #0f4c81;
      --secondary: #0d9488;
      --light-bg: #f8fafc;
      --surface: #ffffff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
      --danger: #b91c1c;
      --danger-bg: #fef2f2;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
    body { background: var(--light-bg); color: var(--text); line-height: 1.6; }

    .topbar {
      background: #093256; color: #e2e8f0; font-size: 0.82rem; padding: 0.45rem 2rem;
      display: flex; justify-content: space-between; flex-wrap: wrap; gap: 0.5rem;
    }
    header {
      background: var(--surface); border-bottom: 1px solid var(--border); padding: 1rem 2rem;
      position: sticky; top: 0; z-index: 100; box-shadow: 0 2px 10px rgba(0,0,0,0.04);
    }
    .nav-container { max-width: 1180px; margin: 0 auto; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
    .logo-area { display: flex; align-items: center; gap: 0.8rem; text-decoration: none; }
    .logo-icon {
      width: 44px; height: 44px; border-radius: 12px; background: linear-gradient(135deg, var(--primary), var(--secondary));
      color: white; display: grid; place-items: center; font-weight: 800; font-size: 1.2rem;
    }
    .logo-text h1 { font-size: 1.25rem; color: var(--primary); font-weight: 800; line-height: 1.1; }
    .logo-text span { font-size: 0.8rem; color: var(--muted); }

    nav { display: flex; gap: 0.4rem; flex-wrap: wrap; align-items: center; }
    .nav-link {
      background: transparent; border: none; color: var(--text); padding: 0.55rem 0.95rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.92rem; transition: 0.2s;
      text-decoration: none; display: inline-block;
    }
    .nav-link:hover { background: #f1f5f9; color: var(--primary); }
    .nav-link.active { background: var(--primary); color: white; }

    .hero {
      background: linear-gradient(135deg, #0f4c81 0%, #0d9488 100%);
      color: white; padding: 3rem 2rem;
    }
    .hero-grid { max-width: 1180px; margin: 0 auto; display: grid; grid-template-columns: 1.35fr 1fr; gap: 2.5rem; align-items: center; }
    .hero-tag {
      display: inline-block; background: rgba(255,255,255,0.18); padding: 0.35rem 0.85rem;
      border-radius: 999px; font-size: 0.82rem; font-weight: 600; margin-bottom: 0.9rem;
    }
    .hero h2 { font-size: 2.1rem; line-height: 1.2; margin-bottom: 0.9rem; }
    .hero p { font-size: 1.02rem; opacity: 0.92; margin-bottom: 1.4rem; }
    .hero-actions { display: flex; gap: 0.8rem; flex-wrap: wrap; }
    .btn-white {
      background: white; color: var(--primary); border: none; padding: 0.75rem 1.35rem;
      border-radius: 10px; font-weight: 700; cursor: pointer; font-size: 0.95rem;
    }
    .btn-glass {
      background: rgba(255,255,255,0.15); color: white; border: 1px solid rgba(255,255,255,0.4);
      padding: 0.75rem 1.25rem; border-radius: 10px; font-weight: 600; cursor: pointer; font-size: 0.95rem;
    }

    .profile-card {
      background: rgba(255,255,255,0.12); backdrop-filter: blur(8px); border: 1px solid rgba(255,255,255,0.25);
      border-radius: 16px; padding: 1.5rem;
    }
    .profile-card ul { list-style: none; margin-top: 0.8rem; font-size: 0.9rem; display: flex; flex-direction: column; gap: 0.4rem; }

    main { max-width: 1180px; margin: 2rem auto; padding: 0 1.5rem; }
    .tab-section { display: none; }
    .tab-section.active { display: block; }

    .section-title { margin-bottom: 1.4rem; }
    .section-title h2 { font-size: 1.6rem; color: var(--primary); }
    .section-title p { color: var(--muted); }

    .services-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(265px, 1fr)); gap: 1.3rem; margin-bottom: 2rem; }
    .srv-card {
      background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.4rem;
      display: flex; flex-direction: column; justify-content: space-between;
    }
    .srv-badge {
      align-self: flex-start; background: #e0f2fe; color: #0369a1; font-size: 0.78rem; font-weight: 700;
      padding: 0.25rem 0.65rem; border-radius: 6px; margin-bottom: 0.7rem;
    }
    .srv-card h3 { font-size: 1.12rem; color: var(--primary); margin-bottom: 0.45rem; }
    .srv-card p { font-size: 0.9rem; color: var(--muted); margin-bottom: 0.9rem; }
    .srv-list { list-style: none; font-size: 0.85rem; margin-bottom: 1rem; display: flex; flex-direction: column; gap: 0.3rem; }
    .srv-list li::before { content: "✓ "; color: var(--secondary); font-weight: 800; }
    .srv-bottom { border-top: 1px solid var(--border); padding-top: 0.9rem; display: flex; justify-content: space-between; align-items: center; }
    .srv-price { font-size: 1.3rem; font-weight: 800; }
    .srv-price small { font-size: 0.78rem; font-weight: 400; color: var(--muted); }

    .btn-primary {
      background: var(--primary); color: white; border: none; padding: 0.65rem 1.15rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.9rem; text-decoration: none; display: inline-block;
    }
    .btn-primary:hover { background: #0a3860; }
    .btn-secondary {
      background: var(--secondary); color: white; border: none; padding: 0.65rem 1.15rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.9rem; text-decoration: none; display: inline-block;
    }
    .btn-whatsapp {
      background: #16a34a; color: white; border: none; padding: 0.6rem 1.05rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.88rem; text-decoration: none; display: inline-block;
    }
    .btn-whatsapp:hover { background: #15803d; }
    .btn-outline {
      background: white; color: var(--primary); border: 1px solid var(--primary);
      padding: 0.55rem 0.95rem; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.88rem; text-decoration: none; display: inline-block;
    }
    .btn-danger {
      background: var(--danger); color: white; border: none;
      padding: 0.6rem 1.05rem; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.88rem;
    }
    .btn-danger:hover { background: #991b1b; }

    .booking-box {
      background: var(--surface); border: 1px solid var(--border); border-radius: 16px; padding: 1.8rem;
      display: grid; grid-template-columns: 1.4fr 1fr; gap: 2rem;
    }
    .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
    .full { grid-column: 1 / -1; }
    .field { display: flex; flex-direction: column; gap: 0.35rem; }
    label { font-size: 0.85rem; font-weight: 600; }
    input, select, textarea {
      padding: 0.65rem 0.85rem; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 0.94rem;
    }
    .field-hint { font-size: 0.78rem; color: var(--muted); }
    .horario-dia-banner {
      background: #f8fafc; border: 1px solid #cbd5e1; border-left: 4px solid var(--secondary);
      border-radius: 10px; padding: 0.7rem 0.95rem; font-size: 0.85rem; color: var(--text); margin-top: 0.85rem;
    }
    .horario-dia-banner.cerrado {
      background: var(--danger-bg); border-color: #fecaca; border-left-color: var(--danger); color: var(--danger);
    }
    .pago-instruccion-box {
      background: #f0f9ff; border: 1px solid #bae6fd; border-radius: 10px;
      padding: 0.85rem 1rem; font-size: 0.85rem; color: #0c4a6e; margin-top: 0.75rem;
    }
    .pago-instruccion-box strong { color: var(--primary); }
    .lopdp-notice {
      background: #f0fdf4; border: 1px solid #bbf7d0; color: #166534; padding: 0.85rem;
      border-radius: 10px; font-size: 0.83rem; margin: 1rem 0;
    }
    .alert-err {
      background: var(--danger-bg); border: 1px solid #fecaca; color: var(--danger);
      padding: 0.75rem 1rem; border-radius: 8px; font-size: 0.88rem; margin-bottom: 1rem; display: none;
    }
    .alert-ok {
      background: #dcfce7; border: 1px solid #bbf7d0; color: #166534;
      padding: 0.8rem 1rem; border-radius: 10px; font-size: 0.88rem; margin-top: 0.9rem; display: none;
    }
    .summary-aside {
      background: #f8fafc; border: 1px solid var(--border); border-radius: 12px; padding: 1.3rem;
    }

    .factura-card {
      background: var(--surface);
      border: 1px solid #cbd5e1;
      border-top: 5px solid var(--secondary);
      border-radius: 16px;
      padding: 2rem;
      max-width: 760px;
      margin: 0 auto;
      box-shadow: 0 10px 28px rgba(15, 76, 129, 0.08);
    }
    .factura-top {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 1rem;
      padding-bottom: 1.2rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 1.3rem;
    }
    .factura-badge-ok {
      display: inline-block;
      background: #dcfce7;
      color: #166534;
      font-size: 0.76rem;
      font-weight: 700;
      padding: 0.22rem 0.65rem;
      border-radius: 999px;
      margin-bottom: 0.35rem;
    }
    .factura-codigo-box {
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      color: var(--primary);
      padding: 0.6rem 1rem;
      border-radius: 10px;
      text-align: right;
    }
    .factura-codigo-box small { display: block; font-size: 0.72rem; color: var(--muted); font-weight: 600; }
    .factura-codigo-box strong { font-size: 1.08rem; font-weight: 800; }

    .factura-subtitulo {
      font-size: 0.78rem;
      font-weight: 700;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--muted);
      margin-bottom: 0.65rem;
    }
    .factura-datos-grid {
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 0.7rem 1.4rem;
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.1rem 1.2rem;
      margin-bottom: 1.2rem;
      font-size: 0.92rem;
    }
    .factura-item span { display: block; font-size: 0.76rem; color: var(--muted); }
    .factura-item strong { color: var(--text); font-weight: 600; }

    .factura-detalle-servicio {
      width: 100%;
      border-collapse: collapse;
      margin-bottom: 1.2rem;
      font-size: 0.9rem;
    }
    .factura-detalle-servicio th {
      background: #f1f5f9;
      color: var(--primary);
      padding: 0.65rem 0.8rem;
      text-align: left;
      border-bottom: 1px solid var(--border);
    }
    .factura-detalle-servicio td {
      padding: 0.75rem 0.8rem;
      border-bottom: 1px solid var(--border);
    }

    .factura-total-box {
      display: flex;
      justify-content: space-between;
      align-items: center;
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      border-radius: 10px;
      padding: 0.9rem 1.1rem;
      margin-bottom: 1.1rem;
    }
    .factura-total-box span { font-size: 0.95rem; font-weight: 700; color: var(--primary); }
    .factura-total-box strong { font-size: 1.28rem; font-weight: 800; color: var(--primary); }

    .factura-nota {
      font-size: 0.83rem;
      color: var(--muted);
      background: #fafafa;
      border-left: 3px solid var(--secondary);
      padding: 0.65rem 0.9rem;
      border-radius: 0 8px 8px 0;
      margin-bottom: 1.3rem;
    }
    .factura-acciones { display: flex; gap: 0.75rem; flex-wrap: wrap; }

    .card-panel { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.5rem; margin-bottom: 1.5rem; }
    .recetas-tabla-wrap {
      margin-top: 1.2rem;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1rem 1.1rem;
      background: #f8fafc;
      overflow-x: auto;
    }
    .recetas-tabla-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-bottom: 0.5rem;
    }
    .fila-receta-activa td {
      background: #f0f9ff;
    }

    .consulta-box {
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-top: 5px solid var(--secondary);
      border-radius: 16px;
      padding: 1.8rem;
      max-width: 760px;
      margin: 1.3rem auto 0;
      box-shadow: 0 10px 28px rgba(15, 76, 129, 0.08);
    }
    .consulta-header {
      display: flex;
      justify-content: space-between;
      align-items: flex-start;
      flex-wrap: wrap;
      gap: 1rem;
      padding-bottom: 1.1rem;
      border-bottom: 1px solid var(--border);
      margin-bottom: 1.2rem;
    }
    .consulta-codigo-box {
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      color: var(--primary);
      padding: 0.55rem 0.95rem;
      border-radius: 10px;
      text-align: right;
    }
    .consulta-codigo-box small { display: block; font-size: 0.7rem; color: var(--muted); font-weight: 700; }
    .consulta-codigo-box strong { font-size: 1.04rem; font-weight: 800; }
    .consulta-meta-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0.75rem 1.3rem;
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.05rem 1.2rem;
      margin-bottom: 1.15rem;
      font-size: 0.9rem;
    }
    .consulta-meta-item span { display: block; font-size: 0.75rem; color: var(--muted); }
    .consulta-meta-item strong { color: var(--text); font-weight: 600; }
    .receta-panel {
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 4px solid var(--primary);
      border-radius: 10px;
      padding: 0.95rem 1.1rem;
      white-space: pre-line;
      font-size: 0.93rem;
      margin-top: 0.45rem;
    }
    .receta-imprimible-header {
      display: block;
      font-size: 0.82rem;
      color: var(--muted);
      margin-bottom: 0.3rem;
    }
    .consulta-footer-acciones {
      display: flex;
      justify-content: flex-start;
      align-items: center;
      gap: 0.75rem;
      flex-wrap: wrap;
      margin-top: 1.25rem;
      padding-top: 1.05rem;
      border-top: 1px solid var(--border);
    }
    .aviso-bloqueo-cancel {
      width: 100%;
      font-size: 0.84rem;
      color: var(--danger);
      background: var(--danger-bg);
      border: 1px solid #fecaca;
      border-radius: 8px;
      padding: 0.6rem 0.9rem;
    }

    .modal-backdrop {
      position: fixed;
      inset: 0;
      background: rgba(15, 23, 42, 0.55);
      backdrop-filter: blur(4px);
      display: none;
      align-items: center;
      justify-content: center;
      padding: 1rem;
      z-index: 999;
    }
    .modal-backdrop.open { display: flex; }
    .modal-card {
      background: var(--surface);
      border: 1px solid var(--border);
      border-radius: 16px;
      max-width: 460px;
      width: 100%;
      padding: 1.6rem;
      box-shadow: 0 20px 45px rgba(15, 23, 42, 0.25);
    }
    .modal-badge {
      display: inline-block;
      background: var(--danger-bg);
      color: var(--danger);
      font-size: 0.75rem;
      font-weight: 700;
      padding: 0.22rem 0.65rem;
      border-radius: 999px;
      margin-bottom: 0.5rem;
    }
    .modal-badge.info {
      background: #e0f2fe;
      color: var(--primary);
    }
    .modal-card h3 { color: var(--primary); font-size: 1.22rem; margin-bottom: 0.4rem; }
    .modal-card p { color: var(--muted); font-size: 0.9rem; margin-bottom: 1rem; }
    .modal-turno-resumen {
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.85rem 1rem;
      font-size: 0.88rem;
      margin-bottom: 1.2rem;
      display: flex;
      flex-direction: column;
      gap: 0.25rem;
    }
    .modal-acciones { display: flex; justify-content: flex-end; gap: 0.65rem; flex-wrap: wrap; }

    table { width: 100%; border-collapse: collapse; margin-top: 0.75rem; font-size: 0.9rem; }
    th, td { padding: 0.75rem; text-align: left; border-bottom: 1px solid var(--border); }
    th { background: #f1f5f9; color: var(--primary); }
    .badge-ok { background: #dcfce7; color: #166534; padding: 0.22rem 0.65rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-wait { background: #f1f5f9; color: #334155; padding: 0.22rem 0.65rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-past { background: #fee2e2; color: #991b1b; padding: 0.22rem 0.65rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-cancel { background: #e2e8f0; color: #475569; padding: 0.22rem 0.65rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-vista { background: #e0f2fe; color: #0369a1; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 700; }
    .badge-nueva { background: #f1f5f9; color: #334155; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.75rem; font-weight: 700; }
    .badge-turno { background: #e0f2fe; color: #0f4c81; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.75rem; font-weight: 800; display: inline-block; }

    .tele-room { background: #0f172a; color: white; border-radius: 14px; padding: 2rem; text-align: center; }
    .cam-circle {
      width: 80px; height: 80px; border-radius: 50%; background: rgba(13,148,136,0.25);
      border: 2px solid #14b8a6; display: grid; place-items: center; font-size: 1.4rem; font-weight: 800; margin: 1rem auto;
    }
    .sala-resultado {
      margin-top: 1.2rem; background: rgba(255,255,255,0.07); border: 1px solid rgba(255,255,255,0.18);
      border-radius: 12px; padding: 1rem; max-width: 560px; margin-left: auto; margin-right: auto; text-align: left;
    }

    footer { background: #0f172a; color: #cbd5e1; padding: 2rem; margin-top: 3rem; font-size: 0.88rem; }
    .footer-grid { max-width: 1180px; margin: 0 auto; display: grid; grid-template-columns: repeat(auto-fit, minmax(240px, 1fr)); gap: 1.5rem; }
    footer h4 { color: white; margin-bottom: 0.5rem; }

    @media (max-width: 800px) {
      .hero-grid, .booking-box, .form-grid, .factura-datos-grid, .consulta-meta-grid { grid-template-columns: 1fr; }
      .factura-codigo-box, .consulta-codigo-box { text-align: left; }
    }
    @media print {
      .topbar, header, .hero, nav, footer, .factura-acciones, .modal-backdrop { display: none !important; }
      body { background: white; }
      .factura-card { border: 1px solid #cbd5e1; box-shadow: none; }
      body.imprimiendo-receta main > :not(#consultar),
      body.imprimiendo-receta #consultar .card-panel > :not(#resultadoPaciente),
      body.imprimiendo-receta .consulta-footer-acciones { display: none !important; }
      body.imprimiendo-receta main { margin: 0; padding: 0; max-width: 100%; }
      body.imprimiendo-receta .card-panel { border: none; padding: 0; margin: 0; }
      body.imprimiendo-receta .consulta-box { border: 1px solid #cbd5e1; box-shadow: none; margin-top: 0; max-width: 100%; }
    }
  </style>
</head>
<body>

<div class="topbar">
  <span>Av. Carlos Alberto Aray y Pichincha, Chone - Manabí, Ecuador</span>
  <span>WhatsApp Directo: 0991563814 | Lunes a Sábado 08:00 - 18:00</span>
</div>

<header>
  <div class="nav-container">
    <a class="logo-area" href="/">
      <div class="logo-icon">SV</div>
      <div class="logo-text">
        <h1>SaludVida Chone</h1>
        <span>Consultorio Integral — Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor</span>
      </div>
    </a>
    <nav>
      <button class="nav-link active" onclick="cambiarTab('inicio', this)">Inicio y Servicios</button>
      <button class="nav-link" onclick="cambiarTab('agendar', this)">Agendar Mi Cita</button>
      <button class="nav-link" onclick="cambiarTab('consultar', this)">Consultar Mi Cita / Receta</button>
      <button class="nav-link" onclick="cambiarTab('teleorientacion', this)">Sala Virtual</button>
    </nav>
  </div>
</header>

<section class="hero">
  <div class="hero-grid">
    <div>
      <span class="hero-tag">Portal Oficial Directo — Privacidad y Atención Segura</span>
      <h2>Cuidamos tu salud y la de tu familia con atención personalizada en Chone</h2>
      <p>Agenda tu consulta presencial o teleorientación directamente en nuestra página web y consulta tus citas o recetas de forma privada solo con tu C.I.</p>
      <div class="hero-actions">
        <button class="btn-white" onclick="cambiarTab('agendar', document.querySelectorAll('.nav-link')[1])">Reservar Turno Ahora</button>
        <button class="btn-glass" onclick="cambiarTab('consultar', document.querySelectorAll('.nav-link')[2])">Buscar Mi Cita</button>
      </div>
    </div>
    <div class="profile-card">
      <h3>Consultorio Integral SaludVida Chone</h3>
      <p style="font-size:0.88rem; opacity:0.9;">Dirección y Gestión: <strong>Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor</strong></p>
      <ul>
        <li>Datos guardados en base de datos local SQLite (sin costo)</li>
        <li>Turnos diarios ilimitados que se reinician cada día</li>
        <li>Protección de datos personales conforme a la LOPDP (Ecuador)</li>
        <li>Comprobante tipo factura al confirmar tu reserva</li>
      </ul>
    </div>
  </div>
</section>

<main>
  <section id="inicio" class="tab-section active">
    <div class="section-title">
      <h2>Nuestros Servicios Médicos</h2>
      <p>Elige el tipo de atención que necesitas y reserva tu horario en línea de forma directa.</p>
    </div>
    <div id="gridServicios" class="services-grid"></div>
  </section>

  <section id="agendar" class="tab-section">
    <div class="section-title">
      <h2>Agenda tu Cita Directamente</h2>
      <p>Completa todos los campos requeridos. No se generará tu turno hasta llenar correctamente los datos.</p>
    </div>

    <div id="contenedorFormularioCita" class="booking-box">
      <form id="formCita" onsubmit="registrarCita(event)" novalidate>
        <div id="errorAgendar" class="alert-err"></div>
        <div class="form-grid">
          <div class="field full">
            <label for="selServicio">Servicio Médico Requerido *</label>
            <select id="selServicio" onchange="actualizarResumen()" required></select>
          </div>
          <div class="field">
            <label for="inpNombres">Nombres *</label>
            <input type="text" id="inpNombres" required minlength="2" placeholder="Ej. Anthony Agustin" oninput="limpiarErrorAgendar()" />
            <span class="field-hint">Primer y segundo nombre.</span>
          </div>
          <div class="field">
            <label for="inpApellidos">Apellidos *</label>
            <input type="text" id="inpApellidos" required minlength="2" placeholder="Ej. Parrales Loor" oninput="limpiarErrorAgendar()" />
            <span class="field-hint">Primer y segundo apellido.</span>
          </div>
          <div class="field">
            <label for="inpCedula">C.I. *</label>
            <input type="text" id="inpCedula" required maxlength="10" inputmode="numeric" placeholder="13XXXXXXXX" oninput="controlarDiezDigitos(this, 'El campo C.I. debe tener exactamente 10 dígitos numéricos.')" />
            <span class="field-hint">10 dígitos numéricos.</span>
          </div>
          <div class="field">
            <label for="inpWhatsapp">Tel. *</label>
            <input type="tel" id="inpWhatsapp" required maxlength="10" inputmode="numeric" placeholder="0991563814" oninput="controlarCelularDiezDigitos(this)" />
            <span class="field-hint">Celular de 10 dígitos (ej. 0991563814).</span>
          </div>
          <div class="field">
            <label for="inpFecha">Fecha Preferida *</label>
            <input type="date" id="inpFecha" required onchange="cargarDisponibilidad()" />
            <span class="field-hint">Solo fechas desde hoy en adelante.</span>
          </div>
          <div class="field">
            <label for="selHora">Horario Disponible *</label>
            <select id="selHora" required onchange="actualizarResumen()"></select>
          </div>
          <div class="field">
            <label for="selPago">Método de Pago Preferido *</label>
            <select id="selPago" required onchange="actualizarResumen()">
              <option value="Deuna! / Billetera Móvil">Deuna! / Billetera Móvil</option>
              <option value="Transferencia Bancaria Directa">Transferencia Bancaria Directa</option>
              <option value="Tarjeta de Crédito/Débito (PayPhone)">Tarjeta de Crédito/Débito (PayPhone)</option>
              <option value="Pago Presencial en Consultorio">Pago Presencial en Consultorio</option>
            </select>
          </div>
          <div class="field">
            <label for="inpRefPago">N.º Comprobante / Referencia (Opcional)</label>
            <input type="text" id="inpRefPago" maxlength="40" placeholder="Ej. 0045128 o PENDIENTE" />
            <span class="field-hint">Si ya realizaste el pago, anota su referencia.</span>
          </div>
        </div>

        <div id="avisoHorarioDia" class="horario-dia-banner"></div>
        <div id="instruccionPagoForm" class="pago-instruccion-box"></div>

        <div class="lopdp-notice">
          <label style="display:flex; gap:0.55rem; align-items:flex-start; cursor:pointer; font-weight:500;">
            <input type="checkbox" id="chkLopdp" required onchange="limpiarErrorAgendar()" style="margin-top:3px;" />
            <span>Otorgo mi consentimiento expreso para el tratamiento confidencial de mis datos personales y de salud por parte de <strong>SaludVida Chone</strong> conforme a la <strong>Ley Orgánica de Protección de Datos Personales (LOPDP) de Ecuador</strong>.</span>
          </label>
        </div>

        <button type="submit" class="btn-primary" style="width:100%; padding:0.85rem; font-size:1rem;">Confirmar Mi Turno y Generar Comprobante</button>
      </form>

      <div class="summary-aside">
        <h3 style="color:var(--primary); margin-bottom:0.8rem;">Resumen de tu Reserva</h3>
        <div id="resumenBox" style="font-size:0.92rem; display:flex; flex-direction:column; gap:0.55rem;"></div>
        <hr style="margin:1rem 0; border:none; border-top:1px solid var(--border);" />
        <p style="font-size:0.84rem; color:var(--muted);">
          Al completar todos los datos y confirmar, se generará tu <strong>comprobante tipo factura</strong> con tu número de turno diario y el botón listo para enviar por WhatsApp.
        </p>
      </div>
    </div>

    <div id="facturaCitaBox" style="display:none;"></div>
  </section>

  <section id="consultar" class="tab-section">
    <div class="card-panel">
      <h2 style="color:var(--primary); margin-bottom:0.3rem;">Consultar Mi Cita y Receta Digital</h2>
      <p style="color:var(--muted); font-size:0.92rem; margin-bottom:1rem;">
        Por privacidad y cumplimiento de la LOPDP, no se publica el listado general de pacientes. Ingresa tu C.I. para ver la tabla de tus citas y recetas, abrir una receta (se marcará como vista), guardar en PDF o reprogramar/cancelar (con al menos 12 horas de anticipación).
      </p>
      <form onsubmit="buscarMiCita(event)" class="form-grid" style="max-width:440px;">
        <div class="field full">
          <label for="busqCedula">C.I. (10 dígitos) *</label>
          <input type="text" id="busqCedula" required maxlength="10" inputmode="numeric" pattern="[0-9]{10}" placeholder="13XXXXXXXX" oninput="this.value = this.value.replace(/[^0-9]/g, '').slice(0, 10)" />
        </div>
        <div class="field full">
          <button type="submit" class="btn-primary" style="max-width:220px;">Buscar Mis Recetas y Citas</button>
        </div>
      </form>
      <div id="errorConsulta" class="alert-err" style="margin-top:1rem;"></div>
      <div id="msgCancelacionPaciente" class="alert-ok"></div>
      <div id="tablaRecetasPacienteBox" class="recetas-tabla-wrap" style="display:none;"></div>
      <div id="resultadoPaciente" class="consulta-box" style="display:none;"></div>
    </div>
  </section>

  <section id="teleorientacion" class="tab-section">
    <div class="card-panel">
      <h2 style="color:var(--primary); margin-bottom:0.4rem;">Sala Virtual de Teleorientación — SaludVida Chone</h2>
      <p style="color:var(--muted); font-size:0.92rem; margin-bottom:1.2rem;">Valida tu código de turno y genera tu sala gratuita en Jitsi Meet a la hora programada.</p>
      <div class="tele-room">
        <span style="background:rgba(255,255,255,0.12); padding:0.3rem 0.8rem; border-radius:999px; font-size:0.8rem;">Sala Gratuita Jitsi Meet</span>
        <div class="cam-circle">SV</div>
        <h3>Consultorio Integral SaludVida Chone</h3>
        <p style="color:#94a3b8; font-size:0.9rem; max-width:520px; margin:0.4rem auto 1.3rem;">Ingresa tu código de turno registrado para validar tu cita y generar el enlace directo.</p>
        <div style="display:flex; justify-content:center; gap:0.6rem; flex-wrap:wrap; max-width:440px; margin:0 auto;">
          <input type="text" id="codigoSala" placeholder="Ej. SV-2026-101" style="flex:1;" />
          <button class="btn-secondary" onclick="prepararSala()">Generar Enlace</button>
        </div>
        <div id="salaEnlaceBox"></div>
      </div>
    </div>
  </section>
</main>

<div id="modalCancelarCita" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="modalTituloCancel">
  <div class="modal-card">
    <span class="modal-badge">Confirmación de Cancelación</span>
    <h3 id="modalTituloCancel">¿Cancelar este turno médico?</h3>
    <p>Al confirmar, el horario quedará disponible nuevamente para que otro paciente pueda reservarlo.</p>
    <div id="modalDetalleTurno" class="modal-turno-resumen"></div>
    <div class="modal-acciones">
      <button type="button" class="btn-outline" onclick="cerrarModalCancelacion()">Mantener Turno</button>
      <button type="button" id="btnConfirmarCancelModal" class="btn-danger" onclick="confirmarCancelacionModal()">Sí, Cancelar Cita</button>
    </div>
  </div>
</div>

<div id="modalReprogramarCita" class="modal-backdrop" role="dialog" aria-modal="true" aria-labelledby="modalTituloReprog">
  <div class="modal-card">
    <span class="modal-badge info">Reprogramación de Turno</span>
    <h3 id="modalTituloReprog">Reprogramar Cita Médica</h3>
    <p>Selecciona una nueva fecha y hora disponible (con al menos 12 horas de anticipación).</p>
    <div id="modalReprogActual" class="modal-turno-resumen"></div>
    <div id="errorReprogramar" class="alert-err"></div>
    <div class="form-grid" style="margin-bottom:1rem;">
      <div class="field">
        <label for="reprogFecha">Nueva Fecha *</label>
        <input type="date" id="reprogFecha" onchange="cargarHorasReprogramacion()" />
      </div>
      <div class="field">
        <label for="reprogHora">Nueva Hora *</label>
        <select id="reprogHora"></select>
      </div>
    </div>
    <div id="avisoReprogDia" class="horario-dia-banner" style="margin-top:0; margin-bottom:1rem;"></div>
    <div class="modal-acciones">
      <button type="button" class="btn-outline" onclick="cerrarModalReprogramacion()">Cerrar</button>
      <button type="button" id="btnConfirmarReprog" class="btn-primary" onclick="confirmarReprogramacion()">Guardar Nuevo Horario</button>
    </div>
  </div>
</div>

<footer>
  <div class="footer-grid">
    <div>
      <h4>Consultorio Integral SaludVida Chone</h4>
      <p>Titulares: Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor<br/>Chone, Manabí, Ecuador.</p>
    </div>
    <div>
      <h4>Contacto Directo</h4>
      <p>Dirección: Av. Carlos Alberto Aray y Pichincha, Chone<br/>WhatsApp: 0991563814<br/>Correo: citas@saludvidachone.ec</p>
    </div>
    <div>
      <h4>Protección de Datos (LOPDP)</h4>
      <p>Acceso restringido a registros médicos y consulta privada mediante C.I.</p>
    </div>
  </div>
</footer>

<script>
  const HORAS_MINIMAS_CANCELACION = 12;
  let WHATSAPP_CONSULTORIO_DIGITOS = '593991563814';
  let servicios = [];
  let horariosBase = [];
  let datosPago = {};
  let reglaDiaActual = null;
  let reglaReprogActual = null;
  let ultimoCodigo = sessionStorage.getItem('sv_ultimo_codigo') || '';
  let citasPacienteCache = [];
  let cedulaConsultadaActual = '';
  let codigoRecetaAbierta = '';
  let citaPendienteCancelar = null;
  let citaPendienteReprogramar = null;

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function esModalidadVirtual(modalidad) {
    return /virtual|teleorientaci/i.test(String(modalidad || ''));
  }

  function formatearEtiquetaTurno(cita) {
    const num = Number(cita && cita.numero_turno ? cita.numero_turno : 1);
    return `Turno #${num}`;
  }

  function armarMensajeCitaWhatsApp(cita) {
    const turnoStr = formatearEtiquetaTurno(cita);
    const virtual = esModalidadVirtual(cita.modalidad);
    const lineas = [
      virtual
        ? `SaludVida Chone — Cita virtual confirmada (${turnoStr} • Código: ${cita.codigo})`
        : `SaludVida Chone — Cita presencial confirmada (${turnoStr})`,
      `Paciente: ${cita.paciente}`,
      `Servicio: ${cita.servicio_nombre} (${cita.modalidad})`,
      `Fecha y hora: ${cita.fecha} a las ${cita.hora}`,
      `Total: $${Number(cita.precio || 0).toFixed(2)} USD`,
    ];
    if (virtual && cita.codigo) {
      const slug = String(cita.codigo).replace(/[^A-Za-z0-9_-]/g, '');
      lineas.push(`Sala virtual: https://meet.jit.si/SaludVidaChone-${encodeURIComponent(slug)}`);
    }
    return lineas.join('\n');
  }

  async function copiarTextoLimpio(texto, btn, etiquetaOriginal) {
    const limpio = String(texto || '').trim();
    if (!limpio) return;
    try {
      await navigator.clipboard.writeText(limpio);
    } catch (_) {
      const temp = document.createElement('textarea');
      temp.value = limpio;
      document.body.appendChild(temp);
      temp.select();
      document.execCommand('copy');
      document.body.removeChild(temp);
    }
    if (btn) {
      const base = etiquetaOriginal || btn.textContent;
      btn.textContent = 'Copiado';
      setTimeout(() => { btn.textContent = base; }, 2000);
    }
  }

  function formatearRecetaParaCopiar(cita, cedula) {
    const lineas = [
      `SaludVida Chone — Receta e Indicaciones`,
      `${formatearEtiquetaTurno(cita)} • Código: ${cita.codigo}`,
      `Paciente: ${cita.paciente}${cedula ? ` (C.I.: ${cedula})` : ''}`,
      `Servicio: ${cita.servicio_nombre} (${cita.modalidad})`,
      `Fecha y Hora: ${cita.fecha} a las ${cita.hora}`,
      ``,
      `Indicaciones:`,
      String(cita.indicaciones || '').trim(),
    ];
    return lineas.join('\n');
  }

  function obtenerFechaHoyLocal() {
    const ahora = new Date();
    const y = ahora.getFullYear();
    const m = String(ahora.getMonth() + 1).padStart(2, '0');
    const d = String(ahora.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  function esHorarioPasadoHoy(fechaStr, horaStr) {
    if (!fechaStr || !horaStr) return false;
    const hoy = obtenerFechaHoyLocal();
    if (fechaStr < hoy) return true;
    if (fechaStr > hoy) return false;
    const ahora = new Date();
    const [hh, mm] = horaStr.split(':').map(Number);
    const citaMin = (hh * 60) + mm;
    const ahoraMin = (ahora.getHours() * 60) + ahora.getMinutes();
    return citaMin <= ahoraMin;
  }

  function puedeGestionarEnCliente(cita) {
    if (!cita || cita.estado !== 'Confirmada') return false;
    if (typeof cita.puede_cancelar_paciente === 'boolean') {
      return cita.puede_cancelar_paciente;
    }
    if (!cita.fecha || !cita.hora) return false;
    const [y, m, d] = cita.fecha.split('-').map(Number);
    const [hh, mm] = cita.hora.split(':').map(Number);
    const dtCita = new Date(y, (m || 1) - 1, d || 1, hh || 0, mm || 0, 0);
    const horasRestantes = (dtCita.getTime() - Date.now()) / (1000 * 60 * 60);
    return horasRestantes >= HORAS_MINIMAS_CANCELACION;
  }

  function normalizarTelefonoWhatsApp(tel) {
    const digitos = String(tel || '').replace(/[^0-9]/g, '');
    if (!digitos) return WHATSAPP_CONSULTORIO_DIGITOS;
    if (digitos.startsWith('0') && digitos.length === 10) {
      return `593${digitos.slice(1)}`;
    }
    return digitos;
  }

  function construirUrlWhatsApp(telefono, mensaje = '') {
    const limpio = normalizarTelefonoWhatsApp(telefono);
    if (!limpio) return '';
    const base = `https://wa.me/${encodeURIComponent(limpio)}`;
    return mensaje ? `${base}?text=${encodeURIComponent(mensaje)}` : base;
  }

  function obtenerDetallePagoHtml(metodo, monto) {
    const totalStr = `$${Number(monto || 0).toFixed(2)} USD`;
    const titular = escapeHtml(datosPago.titular || 'Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor');
    if (metodo === 'Deuna! / Billetera Móvil') {
      return `
        <div><strong>Pago con Deuna! / Billetera Móvil (${totalStr}):</strong></div>
        <div>Enviar a: <strong>${escapeHtml(datosPago.deuna_numero || '0991563814')}</strong> (${escapeHtml(datosPago.deuna_alias || '@saludvidachone')}) • Titulares: <strong>${titular}</strong>.</div>
      `;
    }
    if (metodo === 'Transferencia Bancaria Directa') {
      return `
        <div><strong>Transferencia Bancaria (${totalStr}):</strong></div>
        <div>${escapeHtml(datosPago.banco || 'Banco')} • ${escapeHtml(datosPago.tipo_cuenta || 'Ahorros')} N.º <strong>${escapeHtml(datosPago.numero_cuenta || '2200000000')}</strong> • Titulares: <strong>${titular}</strong> • C.I.: <strong>${escapeHtml(datosPago.identificacion || '13XXXXXXXX')}</strong>.</div>
      `;
    }
    if (metodo === 'Tarjeta de Crédito/Débito (PayPhone)') {
      return `
        <div><strong>Pago con Tarjeta (${totalStr}):</strong></div>
        <div>Se coordina el cobro digital seguro o enlace de pago al confirmar tu turno.</div>
      `;
    }
    return `
      <div><strong>Pago Presencial (${totalStr}):</strong></div>
      <div>Cancela en consultorio (Av. Carlos Alberto Aray y Pichincha, Chone) antes o al momento de tu consulta.</div>
    `;
  }

  function mostrarErrorAgendar(msg) {
    const errBox = document.getElementById('errorAgendar');
    errBox.textContent = msg;
    errBox.style.display = 'block';
  }

  function limpiarErrorAgendar() {
    const errBox = document.getElementById('errorAgendar');
    errBox.textContent = '';
    errBox.style.display = 'none';
  }

  function controlarDiezDigitos(input, mensaje) {
    input.value = input.value.replace(/[^0-9]/g, '').slice(0, 10);
    const errBox = document.getElementById('errorAgendar');
    if (input.value.length > 0 && input.value.length < 10) {
      mostrarErrorAgendar(`${mensaje} (Llevas ${input.value.length}/10).`);
    } else if (errBox.textContent.includes('10 dígitos')) {
      limpiarErrorAgendar();
    }
  }

  function controlarCelularDiezDigitos(input) {
    input.value = input.value.replace(/[^0-9]/g, '').slice(0, 10);
    const val = input.value;
    if (val.length > 0 && !val.startsWith('09')) {
      mostrarErrorAgendar('El campo Tel. debe empezar con 09 y tener 10 dígitos (ej. 0991563814).');
      return;
    }
    if (val.length > 0 && val.length < 10) {
      mostrarErrorAgendar(`El campo Tel. debe tener exactamente 10 dígitos (Llevas ${val.length}/10).`);
      return;
    }
    const errBox = document.getElementById('errorAgendar');
    if (errBox.textContent.includes('Tel.')) {
      limpiarErrorAgendar();
    }
  }

  function configurarLimiteFechaHoy() {
    const inpFecha = document.getElementById('inpFecha');
    const hoy = obtenerFechaHoyLocal();
    inpFecha.min = hoy;
    if (!inpFecha.value || inpFecha.value < hoy) {
      inpFecha.value = hoy;
    }
  }

  async function cargarPublico() {
    configurarLimiteFechaHoy();
    if (ultimoCodigo) {
      const inpSala = document.getElementById('codigoSala');
      if (inpSala && !inpSala.value) inpSala.value = ultimoCodigo;
    }
    const res = await fetch('/api/datos');
    const data = await res.json();
    servicios = data.servicios || [];
    horariosBase = data.horarios || [];
    datosPago = data.datos_pago || {};
    if (data.consultorio && data.consultorio.telefono_whatsapp) {
      const digitosTel = normalizarTelefonoWhatsApp(data.consultorio.telefono_whatsapp);
      if (digitosTel) WHATSAPP_CONSULTORIO_DIGITOS = digitosTel;
    }
    renderServicios();
    poblarServiciosForm();
    await cargarDisponibilidad();
    await aplicarParametrosConsultaUrl();
  }

  function cambiarTab(id, btn) {
    document.querySelectorAll('.tab-section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('nav .nav-link').forEach(b => b.classList.remove('active'));
    document.getElementById(id).classList.add('active');
    if (btn) {
      btn.classList.add('active');
    } else {
      const idxMap = { inicio: 0, agendar: 1, consultar: 2, teleorientacion: 3 };
      const navBtns = document.querySelectorAll('nav .nav-link');
      if (id in idxMap && navBtns[idxMap[id]]) navBtns[idxMap[id]].classList.add('active');
    }

    if (id === 'inicio') {
      cargarPublico();
    }
    if (id === 'agendar') {
      configurarLimiteFechaHoy();
      mostrarFormularioCita();
      cargarDisponibilidad();
    }
    if (id === 'teleorientacion' && ultimoCodigo) {
      const inpSala = document.getElementById('codigoSala');
      if (!inpSala.value) inpSala.value = ultimoCodigo;
    }
  }

  async function aplicarParametrosConsultaUrl() {
    const params = new URLSearchParams(window.location.search || '');
    const cedParam = (params.get('cedula') || '').replace(/[^0-9]/g, '').slice(0, 10);
    const codParam = (params.get('codigo') || '').trim().toUpperCase();
    if (!cedParam || !/^[0-9]{10}$/.test(cedParam)) return;

    document.getElementById('busqCedula').value = cedParam;
    cambiarTab('consultar', null);
    await ejecutarBusquedaCedula(cedParam, codParam);
  }

  function mostrarFormularioCita() {
    document.getElementById('facturaCitaBox').style.display = 'none';
    document.getElementById('contenedorFormularioCita').style.display = 'grid';
    limpiarErrorAgendar();
    actualizarResumen();
  }

  function renderServicios() {
    const cont = document.getElementById('gridServicios');
    if (!servicios.length) {
      cont.innerHTML = '<div class="card-panel"><p style="color:var(--muted);">No hay servicios activos en este momento.</p></div>';
      return;
    }
    cont.innerHTML = servicios.map(s => `
      <div class="srv-card">
        <div>
          <span class="srv-badge">${escapeHtml(s.modalidad)} • ${escapeHtml(s.duracion)}</span>
          <h3>${escapeHtml(s.titulo)}</h3>
          <p>${escapeHtml(s.descripcion)}</p>
          <ul class="srv-list">
            ${(s.incluye || []).map(i => `<li>${escapeHtml(i)}</li>`).join('')}
          </ul>
        </div>
        <div class="srv-bottom">
          <div class="srv-price">$${Number(s.precio).toFixed(2)} <small>USD</small></div>
          <button class="btn-primary" onclick="seleccionarYAgendar(${Number(s.id)})">Agendar</button>
        </div>
      </div>
    `).join('');
  }

  function poblarServiciosForm() {
    const selS = document.getElementById('selServicio');
    const prevVal = selS.value;
    selS.innerHTML = servicios.map(s =>
      `<option value="${Number(s.id)}">${escapeHtml(s.titulo)} — $${Number(s.precio).toFixed(2)}</option>`
    ).join('');
    if (prevVal && servicios.some(s => String(s.id) === String(prevVal))) {
      selS.value = prevVal;
    }
  }

  function renderBannerHorarioDia() {
    const banner = document.getElementById('avisoHorarioDia');
    if (!banner) return;
    if (!reglaDiaActual) {
      banner.className = 'horario-dia-banner';
      banner.textContent = 'Horario de atención sujeto a disponibilidad diaria.';
      return;
    }
    const esCerrado = reglaDiaActual.modo === 'cerrado';
    banner.className = esCerrado ? 'horario-dia-banner cerrado' : 'horario-dia-banner';
    const prefijo = reglaDiaActual.origen === 'fecha' ? 'Regla especial de fecha: ' : 'Horario programado: ';
    banner.innerHTML = `<strong>${prefijo}</strong>${escapeHtml(reglaDiaActual.descripcion || '')}`;
  }

  async function cargarDisponibilidad() {
    configurarLimiteFechaHoy();
    const fecha = document.getElementById('inpFecha').value;
    const res = await fetch(`/api/disponibilidad?fecha=${encodeURIComponent(fecha)}`);
    const data = await res.json();
    const ocupados = new Set(data.ocupados || []);
    reglaDiaActual = data.regla || null;
    renderBannerHorarioDia();

    const selH = document.getElementById('selHora');
    const horaPrevia = selH.value;
    const libres = Array.isArray(data.disponibles)
      ? data.disponibles.filter(h => !ocupados.has(h) && !esHorarioPasadoHoy(fecha, h))
      : horariosBase.filter(h => !ocupados.has(h) && !esHorarioPasadoHoy(fecha, h));

    if (reglaDiaActual && reglaDiaActual.modo === 'cerrado') {
      selH.innerHTML = '<option value="">Sin atención en esta fecha</option>';
    } else if (libres.length === 0) {
      selH.innerHTML = '<option value="">Sin horarios disponibles en esta fecha</option>';
    } else {
      selH.innerHTML = libres.map(h => `<option value="${escapeHtml(h)}">${escapeHtml(h)}</option>`).join('');
      if (horaPrevia && libres.includes(horaPrevia)) {
        selH.value = horaPrevia;
      }
    }
    actualizarResumen();
  }

  function seleccionarYAgendar(srvId) {
    configurarLimiteFechaHoy();
    mostrarFormularioCita();
    document.getElementById('selServicio').value = srvId;
    cargarDisponibilidad();
    cambiarTab('agendar', document.querySelectorAll('nav .nav-link')[1]);
  }

  function actualizarResumen() {
    const srvId = parseInt(document.getElementById('selServicio').value);
    const s = servicios.find(x => x.id === srvId) || servicios[0];
    if (!s) return;
    const fecha = document.getElementById('inpFecha').value;
    const hora = document.getElementById('selHora').value || 'No disponible';
    const pago = document.getElementById('selPago').value;

    const instForm = document.getElementById('instruccionPagoForm');
    if (instForm) {
      instForm.innerHTML = obtenerDetallePagoHtml(pago, s.precio);
    }

    const textoHorario = reglaDiaActual && reglaDiaActual.modo === 'cerrado'
      ? `${escapeHtml(fecha)} — Cerrado / Sin atención`
      : `${escapeHtml(fecha)} a las ${escapeHtml(hora)}`;

    document.getElementById('resumenBox').innerHTML = `
      <div><strong>Consultorio:</strong> SaludVida Chone</div>
      <div><strong>Servicio:</strong> ${escapeHtml(s.titulo)}</div>
      <div><strong>Modalidad:</strong> ${escapeHtml(s.modalidad)}</div>
      <div><strong>Fecha y Hora:</strong> ${textoHorario}</div>
      <div><strong>Forma de Pago:</strong> ${escapeHtml(pago)}</div>
      <div style="font-size:1.12rem; color:var(--primary); margin-top:0.4rem;"><strong>Total: $${Number(s.precio).toFixed(2)} USD</strong></div>
    `;
  }

  function validarFormularioCita() {
    const nombres = document.getElementById('inpNombres').value.trim().replace(/\s+/g, ' ');
    const apellidos = document.getElementById('inpApellidos').value.trim().replace(/\s+/g, ' ');
    const cedula = document.getElementById('inpCedula').value.trim();
    const whatsapp = document.getElementById('inpWhatsapp').value.trim();
    const fecha = document.getElementById('inpFecha').value.trim();
    const hora = document.getElementById('selHora').value.trim();
    const pago = document.getElementById('selPago').value.trim();
    const aceptoLopdp = document.getElementById('chkLopdp').checked;
    const hoy = obtenerFechaHoyLocal();

    if (!nombres || nombres.length < 2) {
      return 'Por favor ingresa los nombres del paciente.';
    }
    if (!apellidos || apellidos.length < 2) {
      return 'Por favor ingresa los apellidos del paciente.';
    }
    if (!/^[0-9]{10}$/.test(cedula)) {
      return 'El campo C.I. debe tener exactamente 10 dígitos numéricos.';
    }
    if (!/^09[0-9]{8}$/.test(whatsapp)) {
      return 'El campo Tel. debe empezar con 09 y tener 10 dígitos numéricos.';
    }
    if (!fecha) {
      return 'Por favor selecciona una fecha para la cita.';
    }
    if (fecha < hoy) {
      return 'No puedes agendar una cita en una fecha que ya pasó.';
    }
    if (reglaDiaActual && reglaDiaActual.modo === 'cerrado') {
      return reglaDiaActual.motivo
        ? `No hay atención el ${fecha} (${reglaDiaActual.motivo}).`
        : `No hay atención en la fecha ${fecha}.`;
    }
    if (!hora) {
      return 'No hay horarios disponibles en la fecha seleccionada.';
    }
    if (esHorarioPasadoHoy(fecha, hora)) {
      return 'Ese horario ya pasó el día de hoy. Elige una hora posterior.';
    }
    if (!pago) {
      return 'Por favor selecciona un método de pago.';
    }
    if (!aceptoLopdp) {
      return 'Debes aceptar el tratamiento de datos bajo la LOPDP para continuar.';
    }
    return null;
  }

  async function registrarCita(e) {
    e.preventDefault();
    limpiarErrorAgendar();

    const errorValidacion = validarFormularioCita();
    if (errorValidacion) {
      mostrarErrorAgendar(errorValidacion);
      return;
    }

    const nombres = document.getElementById('inpNombres').value.trim().replace(/\s+/g, ' ');
    const apellidos = document.getElementById('inpApellidos').value.trim().replace(/\s+/g, ' ');
    const refPago = document.getElementById('inpRefPago').value.trim();
    const payload = {
      servicio_id: parseInt(document.getElementById('selServicio').value),
      nombres: nombres,
      apellidos: apellidos,
      paciente: `${nombres} ${apellidos}`,
      cedula: document.getElementById('inpCedula').value.trim(),
      whatsapp: document.getElementById('inpWhatsapp').value.trim(),
      fecha: document.getElementById('inpFecha').value,
      hora: document.getElementById('selHora').value,
      metodo_pago: document.getElementById('selPago').value,
      referencia_pago: refPago
    };

    const res = await fetch('/api/agendar', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload)
    });
    const out = await res.json();

    if (!res.ok || !out.ok || !out.cita) {
      mostrarErrorAgendar(out.error || 'No se pudo agendar el turno.');
      await cargarDisponibilidad();
      return;
    }

    ultimoCodigo = out.cita.codigo;
    sessionStorage.setItem('sv_ultimo_codigo', ultimoCodigo);
    document.getElementById('codigoSala').value = ultimoCodigo;
    document.getElementById('busqCedula').value = payload.cedula;

    document.getElementById('formCita').reset();
    configurarLimiteFechaHoy();
    await cargarDisponibilidad();

    renderFacturaCita(out.cita);
  }

  function renderFacturaCita(cita) {
    const box = document.getElementById('facturaCitaBox');
    document.getElementById('contenedorFormularioCita').style.display = 'none';
    const refTexto = cita.referencia_pago && cita.referencia_pago.trim()
      ? escapeHtml(cita.referencia_pago)
      : 'Por registrar al pagar';
    const turnoTexto = formatearEtiquetaTurno(cita);
    const virtual = esModalidadVirtual(cita.modalidad);
    const mensajeWa = armarMensajeCitaWhatsApp(cita);
    const waPacienteUrl = construirUrlWhatsApp(cita.whatsapp, mensajeWa);
    const waConsultorioUrl = construirUrlWhatsApp(WHATSAPP_CONSULTORIO_DIGITOS);

    box.innerHTML = `
      <div class="factura-card">
        <div class="factura-top">
          <div>
            <span class="factura-badge-ok">Turno Confirmado • ${escapeHtml(turnoTexto)}</span>
            <h3 style="color:var(--primary); font-size:1.35rem; line-height:1.2;">Comprobante de Reserva Médica</h3>
            <p style="font-size:0.85rem; color:var(--muted); margin-top:0.2rem;">
              Consultorio Integral SaludVida Chone • Titulares: Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor<br/>
              Av. Carlos Alberto Aray y Pichincha, Chone - Manabí, Ecuador
            </p>
          </div>
          <div class="factura-codigo-box">
            <small>${virtual ? 'TURNO DIARIO Y CÓDIGO' : 'TURNO DIARIO'}</small>
            <strong>${virtual ? `${escapeHtml(turnoTexto)} • ${escapeHtml(cita.codigo)}` : escapeHtml(turnoTexto)}</strong>
          </div>
        </div>

        <div class="factura-subtitulo">Datos del Paciente</div>
        <div class="factura-datos-grid">
          <div class="factura-item">
            <span>Nombres</span>
            <strong>${escapeHtml(cita.nombres || '')}</strong>
          </div>
          <div class="factura-item">
            <span>Apellidos</span>
            <strong>${escapeHtml(cita.apellidos || '')}</strong>
          </div>
          <div class="factura-item">
            <span>C.I.</span>
            <strong>${escapeHtml(cita.cedula)}</strong>
          </div>
          <div class="factura-item">
            <span>Tel.</span>
            <strong>${escapeHtml(cita.whatsapp)}</strong>
          </div>
          <div class="factura-item">
            <span>Método de Pago</span>
            <strong>${escapeHtml(cita.metodo_pago)}</strong>
          </div>
          <div class="factura-item">
            <span>N.º Comprobante / Referencia</span>
            <strong>${refTexto}</strong>
          </div>
        </div>

        <div class="factura-subtitulo">Detalle de la Cita</div>
        <table class="factura-detalle-servicio">
          <thead>
            <tr>
              <th>Turno</th>
              <th>Servicio</th>
              <th>Modalidad</th>
              <th>Fecha</th>
              <th>Hora</th>
              <th style="text-align:right;">Valor</th>
            </tr>
          </thead>
          <tbody>
            <tr>
              <td><span class="badge-turno">${escapeHtml(turnoTexto)}</span></td>
              <td><strong>${escapeHtml(cita.servicio_nombre)}</strong></td>
              <td>${escapeHtml(cita.modalidad)}</td>
              <td>${escapeHtml(cita.fecha)}</td>
              <td><strong>${escapeHtml(cita.hora)}</strong></td>
              <td style="text-align:right;"><strong>$${Number(cita.precio).toFixed(2)}</strong></td>
            </tr>
          </tbody>
        </table>

        <div class="factura-total-box">
          <span>Total a Pagar (USD)</span>
          <strong>$${Number(cita.precio).toFixed(2)} USD</strong>
        </div>

        <div class="pago-instruccion-box" style="margin-bottom:1.1rem;">
          ${obtenerDetallePagoHtml(cita.metodo_pago, cita.precio)}
        </div>

        <div class="factura-nota">
          Conserva tu <strong>${escapeHtml(turnoTexto)}</strong>${virtual ? ` y código <strong>${escapeHtml(cita.codigo)}</strong>` : ''} junto con tu C.I. <strong>${escapeHtml(cita.cedula)}</strong> para consultar tus recetas digitales en <em>Consultar Mi Cita / Receta</em>${virtual ? ' o ingresar a la <em>Sala Virtual</em>' : ''}. La numeración de turnos es ilimitada por día y se reinicia cada día.
        </div>

        <div class="factura-acciones">
          ${waPacienteUrl ? `<a class="btn-whatsapp" href="${waPacienteUrl}" target="_blank" rel="noopener noreferrer">Enviar al WhatsApp</a>` : ''}
          <a class="btn-outline" href="${waConsultorioUrl}" target="_blank" rel="noopener noreferrer">WhatsApp Consultorio</a>
          <button type="button" class="btn-primary" onclick="window.print()">Imprimir / Guardar PDF</button>
          ${virtual ? `<button type="button" class="btn-secondary" onclick="cambiarTab('teleorientacion', document.querySelectorAll('nav .nav-link')[3])">Ir a Sala Virtual</button>` : ''}
          <button type="button" class="btn-outline" onclick="mostrarFormularioCita()">Agendar Otra Cita</button>
        </div>
      </div>
    `;
    box.style.display = 'block';
    box.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }

  function imprimirRecetaLimpia() {
    document.body.classList.add('imprimiendo-receta');
    const limpiar = () => {
      document.body.classList.remove('imprimiendo-receta');
      window.removeEventListener('afterprint', limpiar);
    };
    window.addEventListener('afterprint', limpiar);
    window.print();
    setTimeout(limpiar, 1500);
  }

  function obtenerBadgeEstadoCita(c) {
    const estadoMostrado = c.estado_visual || c.estado;
    let badgeClass = 'badge-wait';
    if (c.estado === 'Cancelada') badgeClass = 'badge-cancel';
    else if (c.estado === 'Atendida') badgeClass = 'badge-ok';
    else if (c.ya_paso) badgeClass = 'badge-past';
    return { texto: estadoMostrado, clase: badgeClass };
  }

  function obtenerBadgeVistaReceta(c) {
    if (Number(c.receta_vista) === 1) {
      return { texto: 'Vista', clase: 'badge-vista' };
    }
    return { texto: 'Sin ver', clase: 'badge-nueva' };
  }

  function renderTablaRecetasPaciente(citas, cedula, codigoSeleccionado = '') {
    const box = document.getElementById('tablaRecetasPacienteBox');
    if (!citas || !citas.length) {
      box.style.display = 'none';
      box.innerHTML = '';
      return;
    }

    const pacienteNombre = citas[0].paciente || 'Paciente';
    box.innerHTML = `
      <div class="recetas-tabla-top">
        <div>
          <strong style="color:var(--primary); font-size:1rem;">Recetas y Citas de ${escapeHtml(pacienteNombre)}</strong>
          <div style="font-size:0.8rem; color:var(--muted);">C.I.: ${escapeHtml(cedula)} • ${citas.length} registro(s) encontrado(s). Haz clic en <strong>Ver Comprobante</strong> o en la fila para ver la receta completa con todos los datos.</div>
        </div>
      </div>
      <table>
        <thead>
          <tr>
            <th>Turno</th>
            <th>Código</th>
            <th>Servicio</th>
            <th>Fecha y Hora</th>
            <th>Estado</th>
            <th>Receta</th>
            <th>Acción</th>
          </tr>
        </thead>
        <tbody>
          ${citas.map(c => {
            const st = obtenerBadgeEstadoCita(c);
            const vis = obtenerBadgeVistaReceta(c);
            const activaClass = codigoSeleccionado && codigoSeleccionado === c.codigo ? 'fila-receta-activa' : '';
            const etiquetaBtn = codigoSeleccionado && codigoSeleccionado === c.codigo ? 'Comprobante Abierto' : 'Ver Comprobante';
            return `
              <tr class="${activaClass}" style="cursor:pointer;" onclick="abrirRecetaPaciente('${escapeHtml(c.codigo)}')">
                <td><span class="badge-turno">${escapeHtml(formatearEtiquetaTurno(c))}</span></td>
                <td><strong>${escapeHtml(c.codigo)}</strong></td>
                <td>${escapeHtml(c.servicio_nombre)} <small style="color:var(--muted);">(${escapeHtml(c.modalidad)})</small></td>
                <td>${escapeHtml(c.fecha)} ${escapeHtml(c.hora)}</td>
                <td><span class="${st.clase}">${escapeHtml(st.texto)}</span></td>
                <td><span class="${vis.clase}">${escapeHtml(vis.texto)}</span></td>
                <td style="white-space:nowrap;" onclick="event.stopPropagation();">
                  <button type="button" class="btn-primary" style="padding:0.42rem 0.8rem; font-size:0.82rem;" onclick="abrirRecetaPaciente('${escapeHtml(c.codigo)}')">${etiquetaBtn}</button>
                </td>
              </tr>
            `;
          }).join('')}
        </tbody>
      </table>
    `;
    box.style.display = 'block';
  }

  function renderTarjetaPaciente(c, cedulaConsultada) {
    const outBox = document.getElementById('resultadoPaciente');
    const st = obtenerBadgeEstadoCita(c);
    const vis = obtenerBadgeVistaReceta(c);
    const turnoTexto = formatearEtiquetaTurno(c);

    const refTexto = c.referencia_pago && c.referencia_pago.trim()
      ? escapeHtml(c.referencia_pago)
      : 'Por registrar';

    const waUrl = construirUrlWhatsApp(WHATSAPP_CONSULTORIO_DIGITOS);
    const btnRecetaHtml = `<button type="button" class="btn-primary" onclick="imprimirRecetaLimpia()">Imprimir / Guardar PDF</button>`;
    const textoRecetaPlano = formatearRecetaParaCopiar(c, cedulaConsultada);
    const btnCopiarRecetaHtml = `<button type="button" class="btn-outline" data-receta="${encodeURIComponent(textoRecetaPlano)}" onclick="copiarTextoLimpio(decodeURIComponent(this.dataset.receta), this, 'Copiar Receta')">Copiar Receta</button>`;
    const btnWaHtml = `<a class="btn-whatsapp" href="${waUrl}" target="_blank" rel="noopener noreferrer">WhatsApp</a>`;

    let bloqueAccionesHtml = '';
    if (c.estado === 'Confirmada') {
      if (puedeGestionarEnCliente(c)) {
        bloqueAccionesHtml = `
          <div class="consulta-footer-acciones">
            ${btnRecetaHtml}
            ${btnCopiarRecetaHtml}
            ${btnWaHtml}
            <button type="button" class="btn-danger" onclick="abrirModalCancelacion('${escapeHtml(c.codigo)}', '${escapeHtml(cedulaConsultada)}', '${escapeHtml(c.paciente)}', '${escapeHtml(c.fecha)}', '${escapeHtml(c.hora)}')">Cancelar Cita</button>
          </div>
        `;
      } else {
        const avisoTexto = c.motivo_bloqueo_cancelacion
          || `No es posible cancelar con menos de ${HORAS_MINIMAS_CANCELACION} horas de anticipación. Si tienes un inconveniente, escríbenos por WhatsApp.`;
        bloqueAccionesHtml = `
          <div class="consulta-footer-acciones">
            <div class="aviso-bloqueo-cancel">${escapeHtml(avisoTexto)}</div>
            ${btnRecetaHtml}
            ${btnCopiarRecetaHtml}
            ${btnWaHtml}
          </div>
        `;
      }
    } else {
      bloqueAccionesHtml = `
        <div class="consulta-footer-acciones">
          ${btnRecetaHtml}
          ${btnCopiarRecetaHtml}
          ${btnWaHtml}
        </div>
      `;
    }

    const vistaInfoTexto = c.receta_vista_en
      ? `Comprobante de receta marcado como visto (${escapeHtml(c.receta_vista_en)})`
      : 'Comprobante de receta marcado como visto';

    outBox.innerHTML = `
      <div class="consulta-header">
        <div>
          <span class="factura-badge-ok">Comprobante de Receta Médica • ${escapeHtml(turnoTexto)}</span>
          <div class="receta-imprimible-header">
            Consultorio Integral SaludVida Chone • Titulares: Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor<br/>
            Av. Carlos Alberto Aray y Pichincha, Chone - Manabí, Ecuador
          </div>
          <h3 style="color:var(--primary); font-size:1.25rem; line-height:1.25;">${escapeHtml(c.paciente)}</h3>
        </div>
        <div style="display:flex; align-items:center; gap:0.55rem; flex-wrap:wrap;">
          <span class="${st.clase}">${escapeHtml(st.texto)}</span>
          <span class="${vis.clase}">${escapeHtml(vis.texto)}</span>
          <div class="consulta-codigo-box">
            <small>${escapeHtml(turnoTexto.toUpperCase())}</small>
            <strong>${escapeHtml(c.codigo)}</strong>
          </div>
        </div>
      </div>

      <div class="consulta-meta-grid">
        <div class="consulta-meta-item">
          <span>Paciente / C.I.</span>
          <strong>${escapeHtml(c.paciente)} • C.I.: ${escapeHtml(cedulaConsultada)}</strong>
        </div>
        <div class="consulta-meta-item">
          <span>Servicio Médico</span>
          <strong>${escapeHtml(c.servicio_nombre)} (${escapeHtml(c.modalidad)})</strong>
        </div>
        <div class="consulta-meta-item">
          <span>Fecha, Hora y Turno</span>
          <strong>${escapeHtml(c.fecha)} a las ${escapeHtml(c.hora)} • ${escapeHtml(turnoTexto)}</strong>
        </div>
        <div class="consulta-meta-item">
          <span>Total y Método de Pago</span>
          <strong>$${Number(c.precio).toFixed(2)} USD • ${escapeHtml(c.metodo_pago)} (Ref.: ${refTexto})</strong>
        </div>
      </div>

      <div>
        <div class="factura-subtitulo" style="margin-bottom:0.35rem;">Prescripción Médica / Indicaciones</div>
        <div class="receta-panel">${escapeHtml(c.indicaciones || 'Sin indicaciones registradas.')}</div>
      </div>

      <div class="factura-nota" style="margin-top:1rem; margin-bottom:0;">
        <strong>${vistaInfoTexto}</strong> • ${escapeHtml(turnoTexto)} (<strong>${escapeHtml(c.codigo)}</strong>) • SaludVida Chone.
      </div>

      ${bloqueAccionesHtml}
    `;
    outBox.style.display = 'block';
  }

  async function abrirRecetaPaciente(codigo, desplazar = true) {
    const cedula = cedulaConsultadaActual || document.getElementById('busqCedula').value.trim();
    if (!codigo || !cedula) return;

    const res = await fetch('/api/mi-cita/marcar-vista', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ codigo, cedula })
    });
    const out = await res.json();

    let citaActualizada = citasPacienteCache.find(x => x.codigo === codigo) || null;
    if (res.ok && out.ok && out.cita) {
      citaActualizada = out.cita;
      citasPacienteCache = citasPacienteCache.map(x => x.codigo === out.cita.codigo ? out.cita : x);
    }

    if (!citaActualizada) return;
    codigoRecetaAbierta = citaActualizada.codigo;
    renderTablaRecetasPaciente(citasPacienteCache, cedula, codigoRecetaAbierta);
    renderTarjetaPaciente(citaActualizada, cedula);
    if (desplazar) {
      document.getElementById('resultadoPaciente').scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  function abrirModalCancelacion(codigo, cedula, paciente, fecha, hora) {
    citaPendienteCancelar = { codigo, cedula };
    document.getElementById('modalDetalleTurno').innerHTML = `
      <div><strong>Turno:</strong> ${escapeHtml(codigo)}</div>
      <div><strong>Paciente:</strong> ${escapeHtml(paciente)}</div>
      <div><strong>Fecha y Hora:</strong> ${escapeHtml(fecha)} a las ${escapeHtml(hora)}</div>
    `;
    const btnConfirm = document.getElementById('btnConfirmarCancelModal');
    btnConfirm.disabled = false;
    btnConfirm.textContent = 'Sí, Cancelar Cita';
    document.getElementById('modalCancelarCita').classList.add('open');
  }

  function cerrarModalCancelacion() {
    citaPendienteCancelar = null;
    document.getElementById('modalCancelarCita').classList.remove('open');
  }

  async function confirmarCancelacionModal() {
    if (!citaPendienteCancelar) return;
    const { codigo, cedula } = citaPendienteCancelar;
    const errBox = document.getElementById('errorConsulta');
    const okBox = document.getElementById('msgCancelacionPaciente');
    const btnConfirm = document.getElementById('btnConfirmarCancelModal');

    errBox.style.display = 'none';
    okBox.style.display = 'none';
    btnConfirm.disabled = true;
    btnConfirm.textContent = 'Cancelando...';

    try {
      const res = await fetch('/api/mi-cita/cancelar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ codigo, cedula })
      });
      const out = await res.json();

      if (!res.ok || !out.ok || !out.cita) {
        errBox.textContent = out.error || 'No se pudo cancelar la cita.';
        errBox.style.display = 'block';
        cerrarModalCancelacion();
        return;
      }

      cerrarModalCancelacion();
      okBox.textContent = `Tu cita ${out.cita.codigo} (${formatearEtiquetaTurno(out.cita)}) fue cancelada y el horario quedó disponible.`;
      okBox.style.display = 'block';
      citasPacienteCache = citasPacienteCache.map(x => x.codigo === out.cita.codigo ? out.cita : x);
      renderTablaRecetasPaciente(citasPacienteCache, cedula, out.cita.codigo);
      renderTarjetaPaciente(out.cita, cedula);
      await cargarDisponibilidad();
    } catch (_) {
      errBox.textContent = 'Error de conexión al cancelar el turno.';
      errBox.style.display = 'block';
      cerrarModalCancelacion();
    }
  }

  function abrirModalReprogramacion(codigo, cedula, paciente, fechaActual, horaActual) {
    citaPendienteReprogramar = { codigo, cedula };
    document.getElementById('modalReprogActual').innerHTML = `
      <div><strong>Turno:</strong> ${escapeHtml(codigo)} • <strong>Paciente:</strong> ${escapeHtml(paciente)}</div>
      <div><strong>Turno actual:</strong> ${escapeHtml(fechaActual)} a las ${escapeHtml(horaActual)}</div>
    `;
    const errReprog = document.getElementById('errorReprogramar');
    errReprog.textContent = '';
    errReprog.style.display = 'none';

    const hoy = obtenerFechaHoyLocal();
    const inpF = document.getElementById('reprogFecha');
    inpF.min = hoy;
    inpF.value = fechaActual && fechaActual >= hoy ? fechaActual : hoy;

    const btnSave = document.getElementById('btnConfirmarReprog');
    btnSave.disabled = false;
    btnSave.textContent = 'Guardar Nuevo Horario';

    document.getElementById('modalReprogramarCita').classList.add('open');
    cargarHorasReprogramacion();
  }

  function cerrarModalReprogramacion() {
    citaPendienteReprogramar = null;
    document.getElementById('modalReprogramarCita').classList.remove('open');
  }

  async function cargarHorasReprogramacion() {
    const fecha = document.getElementById('reprogFecha').value;
    const codigoExcluir = citaPendienteReprogramar ? citaPendienteReprogramar.codigo : '';
    const qs = `fecha=${encodeURIComponent(fecha)}&excluir=${encodeURIComponent(codigoExcluir)}`;
    const res = await fetch(`/api/disponibilidad?${qs}`);
    const data = await res.json();
    const ocupados = new Set(data.ocupados || []);
    reglaReprogActual = data.regla || null;

    const banner = document.getElementById('avisoReprogDia');
    if (reglaReprogActual) {
      banner.className = reglaReprogActual.modo === 'cerrado' ? 'horario-dia-banner cerrado' : 'horario-dia-banner';
      banner.innerHTML = `<strong>Horario del día:</strong> ${escapeHtml(reglaReprogActual.descripcion || '')}`;
    }

    const selH = document.getElementById('reprogHora');
    const libres = Array.isArray(data.disponibles)
      ? data.disponibles.filter(h => !ocupados.has(h) && !esHorarioPasadoHoy(fecha, h))
      : horariosBase.filter(h => !ocupados.has(h) && !esHorarioPasadoHoy(fecha, h));

    if (reglaReprogActual && reglaReprogActual.modo === 'cerrado') {
      selH.innerHTML = '<option value="">Sin atención en esta fecha</option>';
    } else if (libres.length === 0) {
      selH.innerHTML = '<option value="">Sin horarios libres en esta fecha</option>';
    } else {
      selH.innerHTML = libres.map(h => `<option value="${escapeHtml(h)}">${escapeHtml(h)}</option>`).join('');
    }
  }

  async function confirmarReprogramacion() {
    if (!citaPendienteReprogramar) return;
    const { codigo, cedula } = citaPendienteReprogramar;
    const nuevaFecha = document.getElementById('reprogFecha').value.trim();
    const nuevaHora = document.getElementById('reprogHora').value.trim();
    const errReprog = document.getElementById('errorReprogramar');
    const errConsulta = document.getElementById('errorConsulta');
    const okBox = document.getElementById('msgCancelacionPaciente');
    const btnSave = document.getElementById('btnConfirmarReprog');

    errReprog.style.display = 'none';
    errConsulta.style.display = 'none';
    okBox.style.display = 'none';

    if (!nuevaFecha || !nuevaHora) {
      errReprog.textContent = 'Selecciona una fecha y un horario disponible.';
      errReprog.style.display = 'block';
      return;
    }

    btnSave.disabled = true;
    btnSave.textContent = 'Guardando...';

    try {
      const res = await fetch('/api/mi-cita/reprogramar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ codigo, cedula, fecha: nuevaFecha, hora: nuevaHora })
      });
      const out = await res.json();

      if (!res.ok || !out.ok || !out.cita) {
        errReprog.textContent = out.error || 'No se pudo reprogramar la cita.';
        errReprog.style.display = 'block';
        btnSave.disabled = false;
        btnSave.textContent = 'Guardar Nuevo Horario';
        await cargarHorasReprogramacion();
        return;
      }

      cerrarModalReprogramacion();
      okBox.textContent = `Tu cita ${out.cita.codigo} (${formatearEtiquetaTurno(out.cita)}) fue reprogramada para el ${out.cita.fecha} a las ${out.cita.hora}.`;
      okBox.style.display = 'block';
      citasPacienteCache = citasPacienteCache.map(x => x.codigo === out.cita.codigo ? out.cita : x);
      renderTablaRecetasPaciente(citasPacienteCache, cedula, out.cita.codigo);
      renderTarjetaPaciente(out.cita, cedula);
      await cargarDisponibilidad();
    } catch (_) {
      errReprog.textContent = 'Error de conexión al reprogramar la cita.';
      errReprog.style.display = 'block';
      btnSave.disabled = false;
      btnSave.textContent = 'Guardar Nuevo Horario';
    }
  }

  async function ejecutarBusquedaCedula(cedula, codigoAutoAbrir = '') {
    const errBox = document.getElementById('errorConsulta');
    const okBox = document.getElementById('msgCancelacionPaciente');
    const tablaBox = document.getElementById('tablaRecetasPacienteBox');
    const outBox = document.getElementById('resultadoPaciente');
    errBox.style.display = 'none';
    okBox.style.display = 'none';
    tablaBox.style.display = 'none';
    outBox.style.display = 'none';
    citasPacienteCache = [];
    codigoRecetaAbierta = '';

    if (!/^[0-9]{10}$/.test(cedula)) {
      errBox.textContent = 'El campo C.I. debe tener exactamente 10 dígitos numéricos.';
      errBox.style.display = 'block';
      return;
    }

    const url = `/api/mi-cita?cedula=${encodeURIComponent(cedula)}`;
    const res = await fetch(url);
    const data = await res.json();
    const lista = Array.isArray(data.citas) ? data.citas : (data.cita ? [data.cita] : []);

    if (!res.ok || !lista.length) {
      errBox.textContent = data.error || 'No se encontraron citas ni recetas registradas con esa C.I.';
      errBox.style.display = 'block';
      return;
    }

    cedulaConsultadaActual = cedula;
    citasPacienteCache = lista;
    renderTablaRecetasPaciente(citasPacienteCache, cedula, '');

    if (codigoAutoAbrir && lista.some(x => x.codigo === codigoAutoAbrir)) {
      await abrirRecetaPaciente(codigoAutoAbrir, false);
    } else {
      await abrirRecetaPaciente(lista[0].codigo, false);
    }
  }

  async function buscarMiCita(e) {
    e.preventDefault();
    const cedula = document.getElementById('busqCedula').value.trim();
    await ejecutarBusquedaCedula(cedula, '');
  }

  async function prepararSala() {
    const cod = document.getElementById('codigoSala').value.trim().toUpperCase();
    const box = document.getElementById('salaEnlaceBox');
    if (!cod) {
      box.innerHTML = '<div class="sala-resultado" style="color:#fca5a5;">Ingresa un código de turno válido (ej. SV-2026-101).</div>';
      return;
    }

    const res = await fetch(`/api/validar-sala?codigo=${encodeURIComponent(cod)}`);
    const data = await res.json();
    if (!res.ok || !data.valida) {
      box.innerHTML = `<div class="sala-resultado" style="color:#fca5a5;">${escapeHtml(data.error || 'Código no válido o inexistente.')}</div>`;
      return;
    }

    const slug = cod.replace(/[^A-Za-z0-9_-]/g, '');
    const url = `https://meet.jit.si/SaludVidaChone-${encodeURIComponent(slug)}`;
    box.innerHTML = `
      <div class="sala-resultado">
        <p style="color:#5eead4; font-weight:700; margin-bottom:0.35rem;">${escapeHtml(formatearEtiquetaTurno(data.cita))} validado • ${escapeHtml(data.cita.codigo)}</p>
        <p style="font-size:0.88rem; color:#cbd5e1; margin-bottom:0.6rem;">
          Servicio: <strong>${escapeHtml(data.cita.servicio_nombre)}</strong> • Fecha: <strong>${escapeHtml(data.cita.fecha)}</strong> a las <strong>${escapeHtml(data.cita.hora)}</strong>
        </p>
        <p style="font-size:0.82rem; color:#94a3b8; word-break:break-all; margin-bottom:0.85rem;">${escapeHtml(url)}</p>
        <div style="display:flex; gap:0.6rem; flex-wrap:wrap;">
          <a class="btn-secondary" href="${url}" target="_blank" rel="noopener noreferrer">Abrir Videollamada</a>
          <button type="button" class="btn-outline" data-enlace="${encodeURIComponent(url)}" onclick="copiarTextoLimpio(decodeURIComponent(this.dataset.enlace), this, 'Copiar Enlace')">Copiar Enlace</button>
        </div>
      </div>
    `;
  }

  document.getElementById('modalCancelarCita').addEventListener('click', function (e) {
    if (e.target === this) cerrarModalCancelacion();
  });

  document.getElementById('modalReprogramarCita').addEventListener('click', function (e) {
    if (e.target === this) cerrarModalReprogramacion();
  });

  document.addEventListener('visibilitychange', () => {
    if (!document.hidden) {
      cargarDisponibilidad();
    }
  });

  window.addEventListener('focus', () => {
    cargarDisponibilidad();
  });

  setInterval(() => {
    const tabAgendar = document.getElementById('agendar');
    if (!document.hidden && tabAgendar && tabAgendar.classList.contains('active')) {
      cargarDisponibilidad();
    }
  }, 10000);

  cargarPublico();
</script>
</body>
</html>
"""


DUENO_HTML_PAGE = r"""<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Portal Privado | SaludVida Chone</title>
  <style>
    :root {
      --primary: #0f4c81;
      --secondary: #0d9488;
      --light-bg: #f8fafc;
      --surface: #ffffff;
      --text: #1e293b;
      --muted: #64748b;
      --border: #e2e8f0;
      --danger: #b91c1c;
      --danger-bg: #fef2f2;
    }
    * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', system-ui, -apple-system, sans-serif; }
    body { background: var(--light-bg); color: var(--text); line-height: 1.6; }

    .topbar {
      background: #093256; color: #e2e8f0; font-size: 0.82rem; padding: 0.45rem 2rem;
      display: flex; justify-content: space-between; flex-wrap: wrap; gap: 0.5rem;
    }
    header {
      background: var(--surface); border-bottom: 1px solid var(--border); padding: 1rem 2rem;
      position: sticky; top: 0; z-index: 100; box-shadow: 0 2px 10px rgba(0,0,0,0.04);
    }
    .nav-container { max-width: 1180px; margin: 0 auto; display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 1rem; }
    .logo-area { display: flex; align-items: center; gap: 0.8rem; text-decoration: none; }
    .logo-icon {
      width: 44px; height: 44px; border-radius: 12px; background: linear-gradient(135deg, var(--primary), var(--secondary));
      color: white; display: grid; place-items: center; font-weight: 800; font-size: 1.2rem;
    }
    .logo-text h1 { font-size: 1.25rem; color: var(--primary); font-weight: 800; line-height: 1.1; }
    .logo-text span { font-size: 0.8rem; color: var(--muted); }

    nav { display: flex; gap: 0.4rem; flex-wrap: wrap; align-items: center; }
    .nav-link {
      background: transparent; border: none; color: var(--text); padding: 0.55rem 0.9rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.9rem; transition: 0.2s;
      text-decoration: none; display: inline-flex; align-items: center; gap: 0.35rem;
    }
    .nav-link:hover { background: #f1f5f9; color: var(--primary); }
    .nav-link.active { background: var(--primary); color: white; }
    .notif-contador {
      background: #fef08a; color: #854d0e; border: 1px solid #fde047; font-size: 0.72rem; font-weight: 800;
      padding: 0.08rem 0.48rem; border-radius: 999px;
    }
    .nav-link.active .notif-contador {
      background: #fef08a; color: #854d0e; border-color: #fde047;
    }

    .tab-section { display: none; }
    .tab-section.active { display: block; }

    .btn-primary {
      background: var(--primary); color: white; border: none; padding: 0.65rem 1.15rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.9rem; text-decoration: none; display: inline-block;
    }
    .btn-primary:hover { background: #0a3860; }
    .btn-secondary {
      background: var(--secondary); color: white; border: none; padding: 0.48rem 0.85rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.82rem; text-decoration: none; display: inline-block;
    }
    .btn-whatsapp {
      background: #16a34a; color: white; border: none; padding: 0.6rem 1.05rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.88rem; text-decoration: none; display: inline-block;
    }
    .btn-whatsapp:hover { background: #15803d; }
    .btn-whatsapp-sm {
      background: #16a34a; color: white; border: none; padding: 0.4rem 0.7rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.76rem; text-decoration: none; display: inline-block;
    }
    .btn-recordatorio-sm {
      background: #f1f5f9; color: #334155; border: 1px solid #cbd5e1; padding: 0.4rem 0.7rem;
      border-radius: 8px; font-weight: 700; cursor: pointer; font-size: 0.76rem; text-decoration: none; display: inline-block;
    }
    .btn-recordatorio-sm.pendiente-envio {
      background: #fef9c3; color: #854d0e; border-color: #fde047;
    }
    .btn-receta-sm {
      background: #0f4c81; color: white; border: none; padding: 0.4rem 0.7rem;
      border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.76rem; text-decoration: none; display: inline-block;
    }
    .btn-ver-receta-sm {
      background: #f0f9ff; color: #0f4c81; border: 1px solid #7dd3fc; padding: 0.38rem 0.68rem;
      border-radius: 8px; font-weight: 700; cursor: pointer; font-size: 0.76rem; text-decoration: none; display: inline-block;
    }
    .btn-ver-receta-sm:hover { background: #e0f2fe; }
    .marca-visto {
      display: inline-flex; align-items: center; gap: 0.2rem;
      background: #dcfce7; color: #166534; border: 1px solid #bbf7d0;
      padding: 0.14rem 0.5rem; border-radius: 999px; font-size: 0.72rem; font-weight: 700;
    }
    .accion-grupo {
      display: inline-flex; align-items: center; gap: 0.3rem; flex-wrap: nowrap;
    }
    .botones-turno-stack {
      display: flex; flex-direction: column; gap: 0.45rem; align-items: flex-start;
    }
    .botones-turno-fila {
      display: flex; align-items: center; gap: 0.45rem; flex-wrap: nowrap;
    }
    .btn-outline {
      background: white; color: var(--primary); border: 1px solid var(--primary);
      padding: 0.55rem 0.95rem; border-radius: 8px; font-weight: 600; cursor: pointer; font-size: 0.88rem; text-decoration: none; display: inline-block;
    }
    .btn-danger-sm {
      background: var(--danger); color: white; border: none; padding: 0.35rem 0.65rem;
      border-radius: 6px; font-weight: 600; cursor: pointer; font-size: 0.78rem;
    }

    main { max-width: 1180px; margin: 2rem auto; padding: 0 1.5rem; }
    .card-panel { background: var(--surface); border: 1px solid var(--border); border-radius: 14px; padding: 1.5rem; margin-bottom: 1.5rem; }
    .form-grid { display: grid; grid-template-columns: 1fr 1fr; gap: 1rem; }
    .full { grid-column: 1 / -1; }
    .field { display: flex; flex-direction: column; gap: 0.35rem; }
    label { font-size: 0.85rem; font-weight: 600; }
    input, select, textarea {
      padding: 0.65rem 0.85rem; border: 1px solid #cbd5e1; border-radius: 8px; font-size: 0.94rem;
    }
    .field-hint { font-size: 0.78rem; color: var(--muted); }
    .alert-err {
      background: var(--danger-bg); border: 1px solid #fecaca; color: var(--danger);
      padding: 0.75rem 1rem; border-radius: 8px; font-size: 0.88rem; margin-bottom: 1rem; display: none;
    }
    .alert-ok {
      background: #dcfce7; border: 1px solid #bbf7d0; color: #166534;
      padding: 0.75rem 1rem; border-radius: 8px; font-size: 0.88rem; margin-bottom: 1rem; display: none;
    }
    .envio-receta-box {
      background: #f0fdf4;
      border: 1px solid #bbf7d0;
      border-radius: 10px;
      padding: 0.85rem 1rem;
      margin-top: 0.9rem;
      font-size: 0.86rem;
      color: #166534;
    }

    .filtros-bar { display: flex; gap: 0.5rem; flex-wrap: wrap; align-items: center; margin-bottom: 1rem; }
    .filtro-btn {
      background: #f1f5f9; color: var(--text); border: 1px solid var(--border);
      padding: 0.42rem 0.85rem; border-radius: 8px; font-size: 0.84rem; font-weight: 600; cursor: pointer;
    }
    .filtro-btn.active { background: var(--primary); color: white; border-color: var(--primary); }
    .filtro-controles { display: flex; gap: 0.6rem; flex-wrap: wrap; align-items: center; margin-bottom: 1rem; }
    .filtro-controles input[type="date"], .filtro-controles select { padding: 0.42rem 0.7rem; font-size: 0.85rem; }

    .caja-secreta-box {
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 4px solid var(--primary);
      border-radius: 12px;
      padding: 1.15rem 1.25rem;
      margin-bottom: 1.2rem;
    }
    .pagos-desglose {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(185px, 1fr));
      gap: 0.75rem;
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 0.85rem 1rem;
      margin-bottom: 1rem;
      font-size: 0.85rem;
    }
    .pagos-desglose span { display: block; color: var(--muted); font-size: 0.76rem; }
    .pagos-desglose strong { color: var(--text); font-size: 1rem; }
    .total-efectivo-barra {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.6rem;
      background: #f0f9ff;
      border: 1px solid #bae6fd;
      border-radius: 10px;
      padding: 0.8rem 1rem;
      margin-top: 0.85rem;
      color: var(--primary);
    }

    table { width: 100%; border-collapse: collapse; margin-top: 0.5rem; font-size: 0.9rem; }
    th, td { padding: 0.75rem; text-align: left; border-bottom: 1px solid var(--border); vertical-align: top; }
    th { background: #f1f5f9; color: var(--primary); }
    .badge-ok { background: #dcfce7; color: #166534; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-wait { background: #f1f5f9; color: #334155; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-past { background: #fee2e2; color: #991b1b; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-cancel { background: #e2e8f0; color: #475569; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.78rem; font-weight: 700; }
    .badge-turno { background: #e0f2fe; color: #0f4c81; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.75rem; font-weight: 800; display: inline-block; }
    .badge-aviso-24h { background: #fef9c3; color: #854d0e; border: 1px solid #fde047; padding: 0.2rem 0.55rem; border-radius: 999px; font-size: 0.74rem; font-weight: 800; }

    .jitsi-card {
      background: #0f172a; color: white; border-radius: 14px; padding: 1.5rem; margin-bottom: 1.5rem;
    }

    .historial-paciente-box {
      background: #f8fafc;
      border: 1px solid #cbd5e1;
      border-left: 4px solid var(--secondary);
      border-radius: 12px;
      padding: 1rem 1.15rem;
      margin-top: 1.15rem;
    }
    .historial-item {
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 10px;
      padding: 0.75rem 0.9rem;
      margin-top: 0.6rem;
      font-size: 0.85rem;
    }
    .historial-item-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.4rem;
      margin-bottom: 0.25rem;
    }
    .historial-meta-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 0.55rem 1rem;
      background: #ffffff;
      border: 1px solid var(--border);
      border-radius: 8px;
      padding: 0.65rem 0.8rem;
      margin-bottom: 0.6rem;
      font-size: 0.83rem;
    }
    .historial-meta-grid span { display: block; font-size: 0.72rem; color: var(--muted); }
    .historial-meta-grid strong { color: var(--text); font-weight: 600; }
    .historial-receta-texto {
      white-space: pre-line;
      color: var(--text);
      font-size: 0.84rem;
      background: #f8fafc;
      padding: 0.55rem 0.75rem;
      border: 1px solid #e2e8f0;
      border-radius: 8px;
      margin-top: 0.3rem;
    }

    .servicios-admin-layout {
      display: grid;
      grid-template-columns: 1.1fr 1.3fr;
      gap: 1.5rem;
      align-items: start;
    }
    .subpanel-box {
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.15rem;
    }

    .semana-header-mes {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 0.5rem;
      background: #eef2f6;
      border: 1px solid #cbd5e1;
      border-radius: 8px;
      padding: 0.35rem 0.6rem;
      margin-bottom: 0.45rem;
    }
    .semana-mes-label {
      font-size: 0.92rem;
      font-weight: 800;
      color: var(--primary);
      text-transform: capitalize;
      text-align: center;
      flex: 1;
    }
    .btn-flecha-sem {
      background: #ffffff;
      color: var(--primary);
      border: 1px solid #cbd5e1;
      border-radius: 6px;
      padding: 0.22rem 0.6rem;
      font-size: 0.85rem;
      font-weight: 800;
      cursor: pointer;
      line-height: 1.2;
    }
    .btn-flecha-sem:hover { background: var(--primary); color: #ffffff; border-color: var(--primary); }

    .dias-multi-grid {
      display: grid;
      grid-template-columns: repeat(7, 1fr);
      gap: 0.38rem;
      margin-top: 0.2rem;
    }
    .dia-chip-btn {
      border: 1px solid #cbd5e1;
      background: #ffffff;
      color: var(--text);
      border-radius: 8px;
      padding: 0.38rem 0.12rem;
      font-size: 0.76rem;
      font-weight: 700;
      cursor: pointer;
      text-align: center;
      transition: 0.15s;
      display: flex;
      flex-direction: column;
      align-items: center;
      gap: 0.05rem;
    }
    .dia-chip-num {
      font-size: 0.82rem;
      font-weight: 800;
    }
    .dia-chip-btn.activo {
      background: var(--primary);
      color: #ffffff;
      border-color: var(--primary);
    }
    .mini-acciones-dias {
      display: flex;
      gap: 0.4rem;
      flex-wrap: wrap;
      margin-top: 0.45rem;
    }
    .btn-mini-tag {
      background: #e2e8f0;
      color: #1e293b;
      border: none;
      border-radius: 6px;
      padding: 0.25rem 0.55rem;
      font-size: 0.75rem;
      font-weight: 600;
      cursor: pointer;
    }
    .btn-mini-tag:hover { background: #cbd5e1; }

    .calendario-dueno-box {
      background: #f8fafc;
      border: 1px solid var(--border);
      border-radius: 12px;
      padding: 1.15rem;
      margin-top: 1.25rem;
    }
    .calendario-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 0.6rem;
      margin-bottom: 0.85rem;
    }
    .calendario-mes-titulo {
      font-size: 1.05rem;
      font-weight: 800;
      color: var(--primary);
      text-transform: capitalize;
    }
    .calendario-leyenda {
      display: flex;
      gap: 0.75rem;
      flex-wrap: wrap;
      font-size: 0.76rem;
      color: var(--muted);
      margin-bottom: 0.75rem;
    }
    .leyenda-item { display: inline-flex; align-items: center; gap: 0.35rem; }
    .leyenda-dot { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
    .calendario-grid-7 {
      display: grid;
      grid-template-columns: repeat(7, minmax(0, 1fr));
      gap: 0.45rem;
    }
    .cal-dia-cabecera {
      text-align: center;
      font-size: 0.76rem;
      font-weight: 700;
      color: var(--muted);
      padding: 0.25rem 0;
    }
    .cal-celda {
      background: #ffffff;
      border: 1px solid #cbd5e1;
      border-radius: 10px;
      min-height: 76px;
      padding: 0.45rem 0.5rem;
      text-align: left;
      cursor: pointer;
      display: flex;
      flex-direction: column;
      justify-content: space-between;
      gap: 0.25rem;
      transition: 0.15s;
    }
    .cal-celda:hover { border-color: var(--primary); transform: translateY(-1px); }
    .cal-celda.vacia { background: transparent; border-color: transparent; cursor: default; min-height: 76px; }
    .cal-celda.vacia:hover { transform: none; }
    .cal-celda.cerrado { background: #fef2f2; border-color: #fecaca; }
    .cal-celda.parcial { background: #f0fdfa; border-color: #99f6e4; }
    .cal-celda.fecha-marcada {
      background: #eff6ff;
      border-color: var(--primary);
      box-shadow: inset 0 0 0 2px var(--primary);
    }
    .cal-celda.cerrado.fecha-marcada {
      background: #fee2e2;
      border-color: var(--danger);
      box-shadow: inset 0 0 0 2px var(--danger);
    }
    .cal-celda.seleccionada { outline: 2px solid #0d9488; }
    .cal-num-fila { display: flex; justify-content: space-between; align-items: center; font-size: 0.82rem; font-weight: 800; }
    .cal-tag-hoy { background: var(--primary); color: #fff; font-size: 0.65rem; padding: 0.05rem 0.35rem; border-radius: 999px; }
    .cal-tag-sel { background: #0f4c81; color: #fff; font-size: 0.62rem; padding: 0.04rem 0.35rem; border-radius: 999px; }
    .cal-info-modo { font-size: 0.7rem; font-weight: 700; color: var(--primary); line-height: 1.15; }
    .cal-celda.cerrado .cal-info-modo { color: var(--danger); }
    .cal-info-sub { font-size: 0.68rem; color: var(--muted); line-height: 1.15; }

    @media (max-width: 850px) {
      .servicios-admin-layout { grid-template-columns: 1fr; }
    }
    @media (max-width: 800px) {
      .form-grid, .historial-meta-grid { grid-template-columns: 1fr; }
    }
  </style>
</head>
<body>

<div class="topbar">
  <span>Portal Privado — Consultorio Integral SaludVida Chone</span>
  <span>Titulares: Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor • Tel.: 0991563814</span>
</div>

<header>
  <div class="nav-container">
    <a class="logo-area" href="/">
      <div class="logo-icon">SV</div>
      <div class="logo-text">
        <h1>SaludVida Chone — Portal Privado</h1>
        <span>Agenda, Recordatorio, Turnos Diarios, Servicios, Recetas y Sala Virtual</span>
      </div>
    </a>
    <nav id="navDuenoTabs" style="display:none;">
      <button type="button" class="nav-link active" data-tab="tab-agenda" onclick="cambiarTabDueno('tab-agenda', this)">Agenda y Citas</button>
      <button type="button" class="nav-link" data-tab="tab-notificacion" onclick="cambiarTabDueno('tab-notificacion', this)">
        <span>Recordatorio</span>
        <span id="badgeNotifNav" class="notif-contador">0</span>
      </button>
      <button type="button" class="nav-link" data-tab="tab-horarios" onclick="cambiarTabDueno('tab-horarios', this)">Horarios y Calendario</button>
      <button type="button" class="nav-link" data-tab="tab-servicios" onclick="cambiarTabDueno('tab-servicios', this)">Servicios y Precios</button>
      <button type="button" class="nav-link" data-tab="tab-recetas" onclick="cambiarTabDueno('tab-recetas', this)">Recetas y Sala Virtual</button>
    </nav>
    <div style="display:flex; gap:0.6rem; flex-wrap:wrap; align-items:center;">
      <a class="btn-outline" href="/">Ver Sitio de Pacientes</a>
      <button type="button" id="btnLogoutHeader" class="btn-outline" style="display:none;" onclick="cerrarSesionDueno()">Cerrar Sesión</button>
    </div>
  </div>
</header>

<main>
  <div id="panelLogin" class="card-panel" style="max-width:460px; margin:1.5rem auto;">
    <h2 style="color:var(--primary); margin-bottom:0.3rem;">Acceso Privado</h2>
    <p style="color:var(--muted); font-size:0.88rem; margin-bottom:1rem;">Inicia sesión en esta página para revisar citas, usar recordatorios/recetas, gestionar turnos diarios y emitir recetas.</p>
    <div id="errorLogin" class="alert-err"></div>
    <form onsubmit="iniciarSesionDueno(event)" style="display:flex; flex-direction:column; gap:0.9rem;">
      <div class="field">
        <label for="loginUser">Correo / Usuario</label>
        <input type="text" id="loginUser" required placeholder="dueno@saludvidachone.ec" />
      </div>
      <div class="field">
        <label for="loginPass">Contraseña</label>
        <input type="password" id="loginPass" required placeholder="Ingresa tu contraseña" />
      </div>
      <button type="submit" class="btn-primary">Iniciar Sesión</button>
    </form>
  </div>

  <div id="panelDuenoAutenticado" style="display:none;">
    <section id="tab-agenda" class="tab-section active">
      <div class="card-panel">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:1rem; margin-bottom:1rem;">
          <div>
            <h2 style="color:var(--primary); margin-bottom:0.2rem;">Agenda y Citas — Víctor Rodolfo Loor Cevallos y Anthony Agustin Parrales Loor</h2>
            <p style="color:var(--muted); font-size:0.88rem;">Los turnos son ilimitados por día y se reinician cada día en Turno #1. En <strong>Recordatorio</strong> tenés los botones de WhatsApp, recordatorio 24h y receta.</p>
          </div>
          <div style="display:flex; gap:0.5rem; flex-wrap:wrap;">
            <button type="button" class="btn-outline" id="btnToggleCajaSecreta" onclick="alternarPestanaCaja()">Ingresos y Pagos</button>
            <button type="button" class="btn-secondary" onclick="respaldarBaseDatos()">Respaldar Base de Datos</button>
            <button type="button" class="btn-outline" onclick="cargarPanelDueno()">Actualizar Citas</button>
          </div>
        </div>

        <div id="msgRespaldo" class="alert-ok"></div>

        <div id="pestanaIngresosSecreta" class="caja-secreta-box" style="display:none;">
          <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.6rem; margin-bottom:0.8rem;">
            <div>
              <h3 style="color:var(--primary); font-size:1.05rem;">Control de Pagos e Ingresos</h3>
              <p style="color:var(--muted); font-size:0.82rem;">Solo se contabiliza como pagado/cobrado cuando la cita está <strong>Atendida</strong> (receta emitida). Si <strong>No asistió</strong> o está <strong>Cancelada</strong>, su valor es <strong>$0.00</strong>.</p>
            </div>
            <button type="button" id="btnSalirCajaHeader" class="btn-outline" style="padding:0.38rem 0.85rem; font-size:0.82rem;" onclick="bloquearPestanaCaja()">Salir</button>
          </div>

          <div id="bloqueClaveCaja">
            <div id="errorClaveCaja" class="alert-err"></div>
            <form onsubmit="desbloquearPestanaCaja(event)" style="display:flex; gap:0.6rem; flex-wrap:wrap; align-items:flex-end; max-width:520px;">
              <div class="field" style="flex:1; min-width:200px;">
                <label for="inpClaveCaja">Contraseña</label>
                <input type="password" id="inpClaveCaja" required placeholder="Ingresa tu contraseña" />
              </div>
              <button type="submit" class="btn-primary">Abrir</button>
              <button type="button" class="btn-outline" onclick="bloquearPestanaCaja()">Salir</button>
            </form>
          </div>

          <div id="contenidoCajaDesbloqueada" style="display:none;">
            <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:0.85rem; margin-bottom:0.9rem;">
              <div style="background:#ffffff; border:1px solid var(--border); padding:0.85rem 1rem; border-radius:10px;">
                <small style="color:var(--muted);">Atendidas y Pagadas</small>
                <div id="kpiAtendidasPagadas" style="font-size:1.45rem; font-weight:800; color:var(--secondary);">0</div>
              </div>
              <div style="background:#ffffff; border:1px solid var(--border); padding:0.85rem 1rem; border-radius:10px;">
                <small style="color:var(--muted);">Sin Valor ($0.00 — No Asistió / Cancelada)</small>
                <div id="kpiSinValor" style="font-size:1.45rem; font-weight:800; color:#991b1b;">0</div>
              </div>
              <div style="background:#ffffff; border:1px solid var(--border); padding:0.85rem 1rem; border-radius:10px;">
                <small style="color:var(--muted);">Ingresos Efectivos (Atendidas)</small>
                <div id="kpiIngresos" style="font-size:1.45rem; font-weight:800; color:var(--primary);">$0.00</div>
              </div>
            </div>

            <div id="desglosePagosBox" class="pagos-desglose"></div>

            <div style="overflow-x:auto; background:#ffffff; border:1px solid var(--border); border-radius:10px; padding:0.5rem;">
              <table style="margin-top:0;">
                <thead>
                  <tr>
                    <th>Turno / Código</th>
                    <th>Paciente</th>
                    <th>Servicio / Método</th>
                    <th>Estado Cita</th>
                    <th>Pago</th>
                    <th style="text-align:right;">Valor Efectivo</th>
                  </tr>
                </thead>
                <tbody id="tbodyPagosPacientes"></tbody>
              </table>
            </div>

            <div class="total-efectivo-barra">
              <strong>Valor Total Efectivo (Recetas Emitidas / Atendidas):</strong>
              <div style="display:flex; align-items:center; gap:0.85rem; flex-wrap:wrap;">
                <strong id="valorTotalEfectivoCaja" style="font-size:1.25rem;">$0.00 USD</strong>
                <button type="button" class="btn-outline" style="padding:0.4rem 0.9rem; font-size:0.82rem;" onclick="bloquearPestanaCaja()">Salir</button>
              </div>
            </div>
          </div>
        </div>

        <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:1rem; margin-bottom:1.2rem;">
          <div style="background:#f8fafc; border:1px solid var(--border); padding:1rem; border-radius:12px;">
            <small style="color:var(--muted);">Citas en Vista Actual</small>
            <div id="kpiCitas" style="font-size:1.6rem; font-weight:800; color:var(--primary);">0</div>
          </div>
          <div style="background:#f8fafc; border:1px solid var(--border); padding:1rem; border-radius:12px;">
            <small style="color:var(--muted);">Citas Pasadas / Vencidas</small>
            <div id="kpiPasadas" style="font-size:1.6rem; font-weight:800; color:#991b1b;">0</div>
          </div>
        </div>

        <div class="filtros-bar">
          <button type="button" class="filtro-btn active" id="btnFiltroTodas" onclick="cambiarFiltroCitas('todas')">Todas</button>
          <button type="button" class="filtro-btn" id="btnFiltroProximas" onclick="cambiarFiltroCitas('proximas')">Próximas</button>
          <button type="button" class="filtro-btn" id="btnFiltroPasadas" onclick="cambiarFiltroCitas('pasadas')">Pasadas / Vencidas</button>
          <button type="button" class="filtro-btn" onclick="filtrarPorHoy()">Hoy</button>
        </div>

        <div class="filtro-controles">
          <label for="filtroFechaAdmin" style="font-size:0.84rem;">Fecha:</label>
          <input type="date" id="filtroFechaAdmin" onchange="renderTablaCitas()" />
          <label for="filtroEstadoAdmin" style="font-size:0.84rem;">Estado:</label>
          <select id="filtroEstadoAdmin" onchange="renderTablaCitas()">
            <option value="">Todos los estados</option>
            <option value="Confirmada">Confirmada</option>
            <option value="Atendida">Atendida</option>
            <option value="No asistió">No asistió</option>
            <option value="Cancelada">Cancelada</option>
          </select>
          <button type="button" class="filtro-btn" onclick="limpiarFiltrosExtra()">Limpiar Fecha / Estado</button>
        </div>

        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Turno / Código</th>
                <th>Paciente</th>
                <th>Servicio y Pago</th>
                <th>Fecha y Hora</th>
                <th>Estado</th>
                <th>Acciones</th>
              </tr>
            </thead>
            <tbody id="tbodyAdminCitas"></tbody>
          </table>
        </div>
      </div>
    </section>

    <section id="tab-notificacion" class="tab-section">
      <div class="card-panel">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:1rem; margin-bottom:1rem;">
          <div>
            <h2 style="color:var(--primary); margin-bottom:0.2rem;">Recordatorio, Recordatorios 24h e Historial de Turnos</h2>
            <p style="color:var(--muted); font-size:0.88rem;">
              Envía citas, recordatorios o recetas con marca visual de visto/enviado sin bloquear los botones; al emitir una receta aparece el botón <strong>Ver</strong> junto a <strong>Emitir Receta</strong>.
            </p>
          </div>
          <div style="display:flex; gap:0.5rem; align-items:center; flex-wrap:wrap;">
            <label for="filtroDiaTurnos" style="font-size:0.84rem;">Día de turnos:</label>
            <select id="filtroDiaTurnos" onchange="renderNotificacionYHistorial()">
              <option value="">Todos los días</option>
            </select>
            <button type="button" class="btn-outline" onclick="cargarPanelDueno()">Actualizar</button>
          </div>
        </div>

        <div style="display:grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap:0.85rem; margin-bottom:1.1rem;">
          <div style="background:#f8fafc; border:1px solid var(--border); padding:0.85rem 1rem; border-radius:10px;">
            <small style="color:var(--muted); font-weight:700;">Recordatorios 24h Pendientes</small>
            <div id="kpiNotif24h" style="font-size:1.45rem; font-weight:800; color:var(--primary);">0</div>
          </div>
          <div style="background:#f8fafc; border:1px solid var(--border); padding:0.85rem 1rem; border-radius:10px;">
            <small style="color:var(--muted);">Turnos en Día Seleccionado</small>
            <div id="kpiTurnosDia" style="font-size:1.45rem; font-weight:800; color:var(--primary);">0</div>
          </div>
          <div style="background:#f8fafc; border:1px solid var(--border); padding:0.85rem 1rem; border-radius:10px;">
            <small style="color:var(--muted);">Recetas Emitidas</small>
            <div id="kpiRecetasEmitidasNotif" style="font-size:1.45rem; font-weight:800; color:var(--secondary);">0</div>
          </div>
        </div>

        <div style="overflow-x:auto;">
          <table>
            <thead>
              <tr>
                <th>Turno</th>
                <th>Paciente</th>
                <th>Cita y Modalidad</th>
                <th>Botones WhatsApp (Cita • 24h • Receta)</th>
              </tr>
            </thead>
            <tbody id="tbodyNotificacionCitas"></tbody>
          </table>
        </div>

        <div class="historial-paciente-box" style="margin-top:1.5rem;">
          <h3 style="color:var(--primary); font-size:1.05rem; margin-bottom:0.25rem;">Historial de Turnos</h3>
          <p style="color:var(--muted); font-size:0.82rem; margin-bottom:0.6rem;">
            Los turnos son ilimitados por día y se reinician cada día en <strong>Turno #1</strong>. Consulta aquí el historial completo de turnos y recetas.
          </p>
          <div style="overflow-x:auto; background:#ffffff; border:1px solid var(--border); border-radius:10px; padding:0.4rem;">
            <table style="margin-top:0;">
              <thead>
                <tr>
                  <th>Día</th>
                  <th>Turno</th>
                  <th>Código</th>
                  <th>Paciente (C.I.)</th>
                  <th>Servicio</th>
                  <th>Hora</th>
                  <th>Estado</th>
                </tr>
              </thead>
              <tbody id="tbodyHistorialTurnosDia"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section id="tab-horarios" class="tab-section">
      <div class="card-panel">
        <div style="margin-bottom:1rem;">
          <h2 style="color:var(--primary); margin-bottom:0.2rem;">Horarios de Atención, Días Seleccionables y Calendario</h2>
          <p style="color:var(--muted); font-size:0.88rem;">Usa las flechas para navegar entre semanas y meses; al marcar un día (por ejemplo Lun 12) solo se marca esa fecha exacta.</p>
        </div>

        <div id="msgHorarios" class="alert-ok"></div>

        <div class="servicios-admin-layout">
          <div class="subpanel-box">
            <form onsubmit="guardarReglaSemana(event)" style="margin-bottom:1.2rem;">
              <h3 style="color:var(--primary); font-size:1.05rem; margin-bottom:0.65rem;">Horario Base por Días de la Semana</h3>

              <div class="field" style="margin-bottom:0.85rem;">
                <label>Días a Configurar (puedes elegir varios)</label>
                <div class="semana-header-mes">
                  <button type="button" class="btn-flecha-sem" title="Semana anterior" onclick="cambiarSemanaSelector(-1)">←</button>
                  <span id="textoMesSelector" class="semana-mes-label">Diciembre</span>
                  <button type="button" class="btn-flecha-sem" title="Siguiente semana" onclick="cambiarSemanaSelector(1)">→</button>
                </div>
                <div id="selectorDiasMulti" class="dias-multi-grid">
                  <button type="button" class="dia-chip-btn" data-idx="0" onclick="toggleDiaFechaSeleccionada(0)">
                    <span>Lun</span>
                    <span class="dia-chip-num" id="numDia0"></span>
                  </button>
                  <button type="button" class="dia-chip-btn" data-idx="1" onclick="toggleDiaFechaSeleccionada(1)">
                    <span>Mar</span>
                    <span class="dia-chip-num" id="numDia1"></span>
                  </button>
                  <button type="button" class="dia-chip-btn" data-idx="2" onclick="toggleDiaFechaSeleccionada(2)">
                    <span>Mié</span>
                    <span class="dia-chip-num" id="numDia2"></span>
                  </button>
                  <button type="button" class="dia-chip-btn" data-idx="3" onclick="toggleDiaFechaSeleccionada(3)">
                    <span>Jue</span>
                    <span class="dia-chip-num" id="numDia3"></span>
                  </button>
                  <button type="button" class="dia-chip-btn" data-idx="4" onclick="toggleDiaFechaSeleccionada(4)">
                    <span>Vie</span>
                    <span class="dia-chip-num" id="numDia4"></span>
                  </button>
                  <button type="button" class="dia-chip-btn" data-idx="5" onclick="toggleDiaFechaSeleccionada(5)">
                    <span>Sáb</span>
                    <span class="dia-chip-num" id="numDia5"></span>
                  </button>
                  <button type="button" class="dia-chip-btn" data-idx="6" onclick="toggleDiaFechaSeleccionada(6)">
                    <span>Dom</span>
                    <span class="dia-chip-num" id="numDia6"></span>
                  </button>
                </div>
                <div class="mini-acciones-dias">
                  <button type="button" class="btn-mini-tag" onclick="aplicarPresetSemana([0,1,2,3,4])">Lun–Vie</button>
                  <button type="button" class="btn-mini-tag" onclick="aplicarPresetSemana([0,1,2,3,4,5])">Lun–Sáb</button>
                  <button type="button" class="btn-mini-tag" onclick="aplicarPresetSemana([5,6])">Fin de semana</button>
                  <button type="button" class="btn-mini-tag" onclick="aplicarPresetSemana([])">Limpiar</button>
                </div>
              </div>

              <div class="form-grid">
                <div class="field">
                  <label for="regSemModo">Tipo de Jornada</label>
                  <select id="regSemModo" onchange="onCambiarModoSemana()">
                    <option value="rango">Jornada regular / Rango</option>
                    <option value="manana">Solo mañana (hasta 12:00)</option>
                    <option value="tarde">Solo tarde (desde 13:00)</option>
                    <option value="cerrado">No atiende esos días</option>
                  </select>
                </div>
                <div class="field" id="boxIntervaloSem">
                  <label for="regSemIntervalo">Cada cuántos minutos</label>
                  <select id="regSemIntervalo">
                    <option value="10">Cada 10 minutos</option>
                    <option value="15">Cada 15 minutos</option>
                    <option value="20">Cada 20 minutos</option>
                    <option value="30" selected>Cada 30 minutos</option>
                    <option value="45">Cada 45 minutos</option>
                    <option value="60">Cada 60 minutos (1 hora)</option>
                  </select>
                </div>
                <div class="field" id="boxHoraIniSem">
                  <label for="regSemIni">Desde las</label>
                  <input type="time" id="regSemIni" value="08:30" />
                </div>
                <div class="field" id="boxHoraFinSem">
                  <label for="regSemFin">Hasta las (Hora Límite)</label>
                  <input type="time" id="regSemFin" value="17:30" />
                </div>
                <div class="field full">
                  <label for="regSemMotivo">Nota de los Días</label>
                  <input type="text" id="regSemMotivo" placeholder="Ej. Jornada regular" />
                </div>
              </div>
              <button type="submit" class="btn-secondary" style="margin-top:0.85rem; padding:0.62rem 1rem; font-size:0.88rem;">Guardar en Días Seleccionados</button>
            </form>

            <hr style="border:none; border-top:1px solid var(--border); margin:1rem 0;" />

            <form onsubmit="guardarReglaFecha(event)">
              <h3 style="color:var(--primary); font-size:1.05rem; margin-bottom:0.75rem;">Regla por Fecha Puntual (Calendario / Feriado)</h3>
              <div class="form-grid">
                <div class="field">
                  <label for="regFecha">Fecha *</label>
                  <input type="date" id="regFecha" required onchange="seleccionarFechaEnCalendario(this.value)" />
                </div>
                <div class="field">
                  <label for="regFechaModo">Tipo de Atención *</label>
                  <select id="regFechaModo" onchange="toggleCamposHora('regFecha')">
                    <option value="cerrado">No atiende / Feriado (Cerrado)</option>
                    <option value="rango">Atender hasta hora límite / Rango</option>
                    <option value="manana">Solo mañana (hasta 12:00)</option>
                    <option value="tarde">Solo tarde (desde 12:00)</option>
                  </select>
                </div>
                <div class="field" id="boxHoraIniFecha">
                  <label for="regFechaIni">Desde las</label>
                  <input type="time" id="regFechaIni" value="08:30" />
                </div>
                <div class="field" id="boxHoraFinFecha">
                  <label for="regFechaFin">Hasta las (Hora Límite)</label>
                  <input type="time" id="regFechaFin" value="15:00" />
                </div>
                <div class="field" id="boxIntervaloFecha">
                  <label for="regFechaIntervalo">Cada cuántos minutos</label>
                  <select id="regFechaIntervalo">
                    <option value="10">Cada 10 minutos</option>
                    <option value="15">Cada 15 minutos</option>
                    <option value="20">Cada 20 minutos</option>
                    <option value="30" selected>Cada 30 minutos</option>
                    <option value="45">Cada 45 minutos</option>
                    <option value="60">Cada 60 minutos (1 hora)</option>
                  </select>
                </div>
                <div class="field">
                  <label for="regFechaMotivo">Motivo / Observación</label>
                  <input type="text" id="regFechaMotivo" placeholder="Ej. Feriado nacional, Solo atiendo hasta las 15:00" />
                </div>
              </div>
              <button type="submit" class="btn-primary" style="margin-top:0.85rem;">Guardar Regla de Fecha</button>
            </form>
          </div>

          <div class="subpanel-box" style="overflow-x:auto;">
            <h3 style="color:var(--primary); font-size:1.05rem; margin-bottom:0.4rem;">Fechas Especiales / Feriados Configurados</h3>
            <table style="margin-top:0.2rem; margin-bottom:1.3rem;">
              <thead>
                <tr>
                  <th>Fecha</th>
                  <th>Horario / Regla</th>
                  <th>Acción</th>
                </tr>
              </thead>
              <tbody id="tbodyFechasReglas"></tbody>
            </table>

            <h3 style="color:var(--primary); font-size:1.05rem; margin-bottom:0.4rem;">Horario Semanal Base</h3>
            <table style="margin-top:0.2rem;">
              <thead>
                <tr>
                  <th>Día</th>
                  <th>Horario / Regla</th>
                </tr>
              </thead>
              <tbody id="tbodySemanaReglas"></tbody>
            </table>
          </div>
        </div>

        <div class="calendario-dueno-box">
          <div class="calendario-header">
            <div>
              <h3 style="color:var(--primary); font-size:1.08rem;">Calendario de Atención</h3>
              <p id="resumenFechaMarcada" style="font-size:0.82rem; color:var(--muted);">Haz clic en cualquier día para cargarlo en el formulario de regla por fecha y revisar cómo se atiende ese día.</p>
            </div>
            <div style="display:flex; gap:0.4rem; align-items:center; flex-wrap:wrap;">
              <button type="button" class="btn-outline" style="padding:0.35rem 0.7rem; font-size:0.8rem;" onclick="cambiarMesCalendario(-1)">← Mes Anterior</button>
              <span id="calendarioMesTitulo" class="calendario-mes-titulo" style="min-width:155px; text-align:center;"></span>
              <button type="button" class="btn-outline" style="padding:0.35rem 0.7rem; font-size:0.8rem;" onclick="cambiarMesCalendario(1)">Mes Siguiente →</button>
              <button type="button" class="btn-mini-tag" onclick="irHoyCalendario()">Hoy</button>
            </div>
          </div>

          <div class="calendario-leyenda">
            <span class="leyenda-item"><span class="leyenda-dot" style="background:#ffffff; border:1px solid #cbd5e1;"></span> Jornada / Rango</span>
            <span class="leyenda-item"><span class="leyenda-dot" style="background:#f0fdfa; border:1px solid #99f6e4;"></span> Solo mañana / tarde</span>
            <span class="leyenda-item"><span class="leyenda-dot" style="background:#fef2f2; border:1px solid #fecaca;"></span> Cerrado / No atiende</span>
            <span class="leyenda-item"><span class="leyenda-dot" style="background:#eff6ff; border:2px solid #0f4c81;"></span> Fecha exacta seleccionada</span>
          </div>

          <div class="calendario-grid-7" id="calendarioCabeceraDias">
            <div class="cal-dia-cabecera">Lun</div>
            <div class="cal-dia-cabecera">Mar</div>
            <div class="cal-dia-cabecera">Mié</div>
            <div class="cal-dia-cabecera">Jue</div>
            <div class="cal-dia-cabecera">Vie</div>
            <div class="cal-dia-cabecera">Sáb</div>
            <div class="cal-dia-cabecera">Dom</div>
          </div>
          <div class="calendario-grid-7" id="calendarioCeldasMes" style="margin-top:0.25rem;"></div>
        </div>
      </div>
    </section>

    <section id="tab-servicios" class="tab-section">
      <div class="card-panel">
        <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.8rem; margin-bottom:1rem;">
          <div>
            <h2 style="color:var(--primary); margin-bottom:0.2rem;">Servicios Médicos y Precios</h2>
            <p style="color:var(--muted); font-size:0.88rem;">Crea un nuevo tipo de consulta, cambia precios o activa/desactiva servicios para los pacientes.</p>
          </div>
          <button type="button" class="btn-outline" onclick="limpiarFormularioServicio()">+ Nuevo Servicio</button>
        </div>

        <div id="msgServicio" class="alert-ok"></div>

        <div class="servicios-admin-layout">
          <form id="formServicioAdmin" class="subpanel-box" onsubmit="guardarServicioAdmin(event)">
            <input type="hidden" id="srvEditId" value="" />
            <h3 id="tituloFormServicio" style="color:var(--primary); font-size:1.05rem; margin-bottom:0.85rem;">Añadir Nuevo Servicio</h3>

            <div class="form-grid">
              <div class="field full">
                <label for="srvTitulo">Nombre del Servicio *</label>
                <input type="text" id="srvTitulo" required placeholder="Ej. Consulta Pediátrica o Ecografía Básica" />
              </div>
              <div class="field">
                <label for="srvPrecio">Precio (USD) *</label>
                <input type="number" id="srvPrecio" step="0.01" min="0" required placeholder="25.00" />
              </div>
              <div class="field">
                <label for="srvDuracion">Duración *</label>
                <input type="text" id="srvDuracion" required placeholder="30 min" />
              </div>
              <div class="field">
                <label for="srvModalidad">Modalidad *</label>
                <select id="srvModalidad">
                  <option value="Presencial">Presencial</option>
                  <option value="Teleorientación">Teleorientación</option>
                  <option value="Presencial / Virtual">Presencial / Virtual</option>
                </select>
              </div>
              <div class="field">
                <label for="srvActivo">Estado del Servicio</label>
                <select id="srvActivo">
                  <option value="1">Activo (Visible para agendar)</option>
                  <option value="0">Oculto / Inactivo</option>
                </select>
              </div>
              <div class="field full">
                <label for="srvDescripcion">Descripción *</label>
                <textarea id="srvDescripcion" rows="2" required placeholder="Describe en qué consiste la consulta o atención..."></textarea>
              </div>
              <div class="field full">
                <label for="srvIncluye">Qué incluye (uno por línea o separado por coma)</label>
                <textarea id="srvIncluye" rows="2" placeholder="Evaluación médica completa&#10;Receta digital"></textarea>
                <span class="field-hint">Cada línea o coma se mostrará como un punto con ✓ en la tarjeta del servicio.</span>
              </div>
            </div>

            <div style="display:flex; gap:0.6rem; flex-wrap:wrap; margin-top:1rem;">
              <button type="submit" id="btnGuardarServicio" class="btn-primary">Guardar Servicio</button>
              <button type="button" id="btnCancelarEdicionSrv" class="btn-outline" style="display:none;" onclick="limpiarFormularioServicio()">Cancelar Edición</button>
            </div>
          </form>

          <div class="subpanel-box" style="overflow-x:auto;">
            <h3 style="color:var(--primary); font-size:1.05rem; margin-bottom:0.5rem;">Servicios Configurados</h3>
            <table style="margin-top:0.2rem;">
              <thead>
                <tr>
                  <th>Servicio</th>
                  <th>Precio</th>
                  <th>Estado</th>
                  <th>Acciones</th>
                </tr>
              </thead>
              <tbody id="tbodyServiciosAdmin"></tbody>
            </table>
          </div>
        </div>
      </div>
    </section>

    <section id="tab-recetas" class="tab-section">
      <div class="jitsi-card">
        <h3 style="font-size:1.1rem; margin-bottom:0.3rem;">Sala Virtual Jitsi Meet para Atención</h3>
        <p style="color:#94a3b8; font-size:0.88rem; margin-bottom:0.9rem;">
          Selecciona una cita de teleorientación o escribe el código de turno para abrir o copiar su sala en Jitsi Meet.
        </p>
        <div style="display:flex; gap:0.6rem; flex-wrap:wrap; max-width:620px;">
          <input type="text" id="codigoJitsiDueno" placeholder="Ej. SV-2026-101" oninput="actualizarVistaEnlaceJitsi()" style="flex:1; min-width:180px; background:white; color:#0f172a;" />
          <button type="button" class="btn-secondary" style="padding:0.65rem 1rem; font-size:0.9rem;" onclick="abrirSalaJitsiDueno()">Abrir en Jitsi Meet</button>
          <button type="button" class="btn-outline" style="padding:0.65rem 1rem; font-size:0.9rem; background:transparent; color:#e2e8f0; border-color:#64748b;" onclick="copiarEnlaceJitsiDueno(this)">Copiar Enlace</button>
        </div>
        <div id="enlaceJitsiActivo" style="margin-top:0.8rem; font-size:0.85rem; color:#5eead4;"></div>
      </div>

      <div class="card-panel">
        <h3 style="font-size:1.1rem; color:var(--primary); margin-bottom:0.8rem;">Gestionar Estado, Receta Digital e Indicaciones</h3>
        <div id="msgReceta" class="alert-ok"></div>
        <div id="envioRecetaWhatsappBox" class="envio-receta-box" style="display:none;"></div>
        <div class="form-grid">
          <div class="field">
            <label for="adminSelectCita">Seleccionar Turno</label>
            <select id="adminSelectCita" onchange="sincronizarEditorConCita()"></select>
          </div>
          <div class="field">
            <label for="adminEstado">Estado del Turno</label>
            <select id="adminEstado">
              <option value="Confirmada">Confirmada</option>
              <option value="Atendida">Atendida (Receta Emitida — Pagado)</option>
              <option value="No asistió">No asistió (Sin valor $0.00)</option>
              <option value="Cancelada">Cancelada (Libera horario — $0.00)</option>
            </select>
          </div>
          <div class="field full">
            <label for="adminReceta">Prescripción Médica e Indicaciones</label>
            <textarea id="adminReceta" rows="3" placeholder="Escribe aquí el tratamiento, dosis e indicaciones..."></textarea>
          </div>
        </div>
        <div style="display:flex; gap:0.6rem; flex-wrap:wrap; margin-top:0.9rem;">
          <button id="btnGuardarRecetaPropia" class="btn-primary" onclick="guardarRecetaPropia()">Guardar y Enviar Receta</button>
          <button type="button" class="btn-outline" onclick="copiarRecetaEditor(this)">Copiar Receta</button>
        </div>

        <div id="historialPacienteBox" class="historial-paciente-box" style="display:none;"></div>
      </div>
    </section>
  </div>
</main>

<script>
  const NOMBRES_DIA_CORTOS = ['Lun', 'Mar', 'Mié', 'Jue', 'Vie', 'Sáb', 'Dom'];
  let tokenDueno = sessionStorage.getItem('sv_admin_token') || '';
  let tabDuenoActiva = sessionStorage.getItem('sv_dueno_tab') || 'tab-agenda';
  let cajaDesbloqueada = false;
  sessionStorage.removeItem('sv_caja_unlocked');
  let citasCache = [];
  let serviciosCache = [];
  let reglasSemanaCache = [];
  let reglasFechaCache = [];
  let filtroActual = 'todas';
  let fechasMarcadasSemana = [];
  let offsetSemanas = 0;
  let fechaCalendarioSel = obtenerFechaHoyLocal();
  let anioCalendario = new Date().getFullYear();
  let mesCalendario = new Date().getMonth();
  let codigoHistorialExpandido = '';

  function escapeHtml(str) {
    return String(str ?? '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function esModalidadVirtual(modalidad) {
    return /virtual|teleorientaci/i.test(String(modalidad || ''));
  }

  function etiquetaTurno(cita) {
    const num = Number(cita && cita.numero_turno ? cita.numero_turno : 1);
    return `Turno #${num}`;
  }

  function esRecordatorio24hActivo(cita) {
    if (!cita) return false;
    if (Number(cita.recordatorio_24h_enviado) === 1) return true;
    return cita.estado === 'Confirmada';
  }

  function mensajeCitaParaWhatsapp(cita) {
    const tStr = etiquetaTurno(cita);
    const virtual = esModalidadVirtual(cita.modalidad);
    const lineas = [
      virtual
        ? `SaludVida Chone — Cita virtual confirmada (${tStr} • Código: ${cita.codigo})`
        : `SaludVida Chone — Cita presencial confirmada (${tStr})`,
      `Paciente: ${cita.paciente}`,
      `Servicio: ${cita.servicio_nombre} (${cita.modalidad})`,
      `Fecha y hora: ${cita.fecha} a las ${cita.hora}`,
      `Total: $${Number(cita.precio || 0).toFixed(2)} USD`,
    ];
    if (virtual && cita.codigo) {
      lineas.push(`Sala virtual: ${urlJitsiPorCodigo(cita.codigo)}`);
    }
    return lineas.join('\n');
  }

  function mensajeRecordatorio24hParaWhatsapp(cita) {
    const tStr = etiquetaTurno(cita);
    const virtual = esModalidadVirtual(cita.modalidad);
    const lineas = [
      `SaludVida Chone — Recordatorio de cita en menos de 24h (${tStr}${virtual && cita.codigo ? ` • Código: ${cita.codigo}` : ''})`,
      `Paciente: ${cita.paciente}`,
      `Servicio: ${cita.servicio_nombre} (${cita.modalidad})`,
      `Fecha y hora: ${cita.fecha} a las ${cita.hora}`,
    ];
    if (virtual && cita.codigo) {
      lineas.push(`Sala virtual: ${urlJitsiPorCodigo(cita.codigo)}`);
    }
    return lineas.join('\n');
  }

  function mensajeRecetaParaWhatsapp(cita, urlReceta = '') {
    const tStr = etiquetaTurno(cita);
    const lineas = [
      `SaludVida Chone — Tu receta digital (${tStr}) está lista`,
      `Paciente: ${cita.paciente}`,
      `Servicio: ${cita.servicio_nombre} (${cita.modalidad})`,
      `Fecha y hora: ${cita.fecha} a las ${cita.hora}`,
      cita.indicaciones ? `Indicaciones:\n${cita.indicaciones}` : '',
      urlReceta ? `Consultar / Descargar receta: ${urlReceta}` : '',
    ].filter(Boolean);
    return lineas.join('\n');
  }

  function cambiarTabDueno(tabId, btn) {
    const validas = ['tab-agenda', 'tab-notificacion', 'tab-horarios', 'tab-servicios', 'tab-recetas'];
    const targetId = validas.includes(tabId) ? tabId : 'tab-agenda';
    tabDuenoActiva = targetId;
    sessionStorage.setItem('sv_dueno_tab', targetId);

    document.querySelectorAll('#panelDuenoAutenticado .tab-section').forEach(s => s.classList.remove('active'));
    document.querySelectorAll('#navDuenoTabs .nav-link').forEach(b => b.classList.remove('active'));

    const sec = document.getElementById(targetId);
    if (sec) sec.classList.add('active');

    const activeBtn = btn || document.querySelector(`#navDuenoTabs .nav-link[data-tab="${targetId}"]`);
    if (activeBtn) activeBtn.classList.add('active');

    if (targetId === 'tab-notificacion') {
      renderNotificacionYHistorial();
    }
    if (targetId === 'tab-horarios') {
      actualizarChipsSemana();
      renderCalendarioDueno();
    }
  }

  async function copiarTextoLimpio(texto, btn, etiquetaOriginal) {
    const limpio = String(texto || '').trim();
    if (!limpio) return;
    try {
      await navigator.clipboard.writeText(limpio);
    } catch (_) {
      const temp = document.createElement('textarea');
      temp.value = limpio;
      document.body.appendChild(temp);
      temp.select();
      document.execCommand('copy');
      document.body.removeChild(temp);
    }
    if (btn) {
      const base = etiquetaOriginal || btn.textContent;
      btn.textContent = 'Copiado';
      setTimeout(() => { btn.textContent = base; }, 2000);
    }
  }

  function obtenerFechaHoyLocal() {
    const ahora = new Date();
    const y = ahora.getFullYear();
    const m = String(ahora.getMonth() + 1).padStart(2, '0');
    const d = String(ahora.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  function formatearFechaISO(dt) {
    const y = dt.getFullYear();
    const m = String(dt.getMonth() + 1).padStart(2, '0');
    const d = String(dt.getDate()).padStart(2, '0');
    return `${y}-${m}-${d}`;
  }

  function obtenerLunesDeSemanaOffset(offset) {
    const hoy = new Date();
    const baseLunes = new Date(hoy.getFullYear(), hoy.getMonth(), hoy.getDate());
    const diffDesdeLunes = (baseLunes.getDay() + 6) % 7;
    baseLunes.setDate(baseLunes.getDate() - diffDesdeLunes + (offset * 7));
    return baseLunes;
  }

  function obtenerFechasDeSemanaActualOffset() {
    const lunes = obtenerLunesDeSemanaOffset(offsetSemanas);
    const fechas = [];
    for (let i = 0; i < 7; i++) {
      fechas.push(formatearFechaISO(new Date(lunes.getFullYear(), lunes.getMonth(), lunes.getDate() + i)));
    }
    return fechas;
  }

  function actualizarChipsSemana() {
    const lunes = obtenerLunesDeSemanaOffset(offsetSemanas);
    const domingo = new Date(lunes.getFullYear(), lunes.getMonth(), lunes.getDate() + 6);
    const mesPrincipal = domingo.getMonth() !== lunes.getMonth() ? domingo : lunes;
    const nombreMes = mesPrincipal.toLocaleDateString('es-EC', { month: 'long' });
    const txtMes = document.getElementById('textoMesSelector');
    if (txtMes) {
      txtMes.textContent = nombreMes;
    }

    for (let i = 0; i < 7; i++) {
      const d = new Date(lunes.getFullYear(), lunes.getMonth(), lunes.getDate() + i);
      const iso = formatearFechaISO(d);
      const spanNum = document.getElementById(`numDia${i}`);
      if (spanNum) {
        spanNum.textContent = String(d.getDate());
      }
      const btn = document.querySelector(`#selectorDiasMulti .dia-chip-btn[data-idx="${i}"]`);
      if (btn) {
        btn.classList.toggle('activo', fechasMarcadasSemana.includes(iso));
      }
    }
  }

  function cambiarSemanaSelector(delta) {
    offsetSemanas += delta;
    actualizarChipsSemana();
    const lunes = obtenerLunesDeSemanaOffset(offsetSemanas);
    anioCalendario = lunes.getFullYear();
    mesCalendario = lunes.getMonth();
    renderCalendarioDueno();
  }

  function toggleDiaFechaSeleccionada(idxDiaSemana) {
    const fechasSem = obtenerFechasDeSemanaActualOffset();
    const fechaExacta = fechasSem[idxDiaSemana];
    if (!fechaExacta) return;

    const pos = fechasMarcadasSemana.indexOf(fechaExacta);
    if (pos >= 0) {
      fechasMarcadasSemana.splice(pos, 1);
    } else {
      fechasMarcadasSemana.push(fechaExacta);
      fechasMarcadasSemana.sort();
    }

    fechaCalendarioSel = fechaExacta;
    document.getElementById('regFecha').value = fechaExacta;
    const [y, m] = fechaExacta.split('-').map(Number);
    anioCalendario = y;
    mesCalendario = (m || 1) - 1;

    actualizarChipsSemana();
    if (fechasMarcadasSemana.length === 1) {
      cargarValoresFechaEnFormSemana(fechasMarcadasSemana[0]);
    }
    renderCalendarioDueno();
  }

  function aplicarPresetSemana(indicesDias) {
    const fechasSem = obtenerFechasDeSemanaActualOffset();
    const nuevas = indicesDias.map(i => fechasSem[i]).filter(Boolean);
    for (const f of fechasSem) {
      fechasMarcadasSemana = fechasMarcadasSemana.filter(x => x !== f);
    }
    for (const n of nuevas) {
      if (!fechasMarcadasSemana.includes(n)) {
        fechasMarcadasSemana.push(n);
      }
    }
    fechasMarcadasSemana.sort();
    actualizarChipsSemana();
    if (fechasMarcadasSemana.length === 1) {
      cargarValoresFechaEnFormSemana(fechasMarcadasSemana[0]);
    }
    renderCalendarioDueno();
  }

  function cargarValoresFechaEnFormSemana(fechaIso) {
    const regla = obtenerReglaEfectivaFecha(fechaIso);
    if (!regla) return;
    document.getElementById('regSemModo').value = regla.modo || 'rango';
    document.getElementById('regSemIni').value = regla.hora_inicio || '08:30';
    document.getElementById('regSemFin').value = regla.hora_fin || '17:30';
    const selInt = document.getElementById('regSemIntervalo');
    if (selInt) {
      const valInt = String(regla.intervalo_minutos || 30);
      if (!Array.from(selInt.options).some(opt => opt.value === valInt)) {
        const optExtra = document.createElement('option');
        optExtra.value = valInt;
        optExtra.textContent = `Cada ${valInt} minutos`;
        selInt.appendChild(optExtra);
      }
      selInt.value = valInt;
    }
    document.getElementById('regSemMotivo').value = regla.motivo || '';
    toggleCamposHora('regSem');
  }

  function normalizarTelefonoPaciente(tel) {
    const digitosRaw = String(tel || '').replace(/[^0-9]/g, '');
    if (!digitosRaw) return '';
    return digitosRaw.startsWith('0') && digitosRaw.length === 10
      ? `593${digitosRaw.slice(1)}`
      : digitosRaw;
  }

  function urlWhatsAppPaciente(cita, mensajeTexto = '') {
    const digitos = normalizarTelefonoPaciente(cita.whatsapp);
    if (!digitos) return '';
    const base = `https://wa.me/${encodeURIComponent(digitos)}`;
    if (mensajeTexto) {
      return `${base}?text=${encodeURIComponent(mensajeTexto)}`;
    }
    return base;
  }

  function urlJitsiPorCodigo(codigo) {
    const slug = String(codigo || '').trim().toUpperCase().replace(/[^A-Za-z0-9_-]/g, '');
    return slug ? `https://meet.jit.si/SaludVidaChone-${encodeURIComponent(slug)}` : '';
  }

  function actualizarVistaEnlaceJitsi() {
    const cod = document.getElementById('codigoJitsiDueno').value.trim().toUpperCase();
    const box = document.getElementById('enlaceJitsiActivo');
    if (!box) return;
    const url = urlJitsiPorCodigo(cod);
    box.innerHTML = url ? `Enlace de sala: <strong>${escapeHtml(url)}</strong>` : '';
  }

  function abrirSalaJitsi(codigo) {
    const url = urlJitsiPorCodigo(codigo);
    if (!url) return;
    document.getElementById('codigoJitsiDueno').value = String(codigo || '').trim().toUpperCase();
    actualizarVistaEnlaceJitsi();
    cambiarTabDueno('tab-recetas');
    window.open(url, '_blank', 'noopener,noreferrer');
  }

  function abrirSalaJitsiDueno() {
    const cod = document.getElementById('codigoJitsiDueno').value.trim().toUpperCase();
    if (!cod) {
      document.getElementById('enlaceJitsiActivo').innerHTML =
        '<span style="color:#fca5a5;">Ingresa un código de turno válido.</span>';
      return;
    }
    abrirSalaJitsi(cod);
  }

  function copiarEnlaceJitsiDueno(btn) {
    const cod = document.getElementById('codigoJitsiDueno').value.trim().toUpperCase();
    const url = urlJitsiPorCodigo(cod);
    if (!url) {
      document.getElementById('enlaceJitsiActivo').innerHTML =
        '<span style="color:#fca5a5;">Ingresa o selecciona un código de turno para copiar su enlace.</span>';
      return;
    }
    actualizarVistaEnlaceJitsi();
    copiarTextoLimpio(url, btn, 'Copiar Enlace');
  }

  function toggleCamposHora(prefijo) {
    const modo = document.getElementById(`${prefijo}Modo`).value;
    const boxIni = document.getElementById(prefijo === 'regFecha' ? 'boxHoraIniFecha' : 'boxHoraIniSem');
    const boxFin = document.getElementById(prefijo === 'regFecha' ? 'boxHoraFinFecha' : 'boxHoraFinSem');
    const boxInt = document.getElementById(prefijo === 'regFecha' ? 'boxIntervaloFecha' : 'boxIntervaloSem');
    const esCerrado = modo === 'cerrado';
    if (boxIni) boxIni.style.display = esCerrado ? 'none' : 'flex';
    if (boxFin) boxFin.style.display = esCerrado ? 'none' : 'flex';
    if (boxInt) boxInt.style.display = esCerrado ? 'none' : 'flex';
  }

  function onCambiarModoSemana() {
    toggleCamposHora('regSem');
    const modo = document.getElementById('regSemModo').value;
    const inpIni = document.getElementById('regSemIni');
    const inpFin = document.getElementById('regSemFin');
    const inpMot = document.getElementById('regSemMotivo');
    const notasAuto = new Set([
      '',
      'Jornada regular',
      'Solo atención por la mañana',
      'Solo tarde',
      'Domingo sin atención',
      'No atiende ese día',
      'No atiende esos días',
    ]);
    if (modo === 'rango') {
      if (!inpIni.value || inpIni.value >= '12:00') inpIni.value = '08:30';
      if (!inpFin.value || inpFin.value <= '12:00') inpFin.value = '17:30';
      if (notasAuto.has(inpMot.value.trim())) {
        inpMot.value = 'Jornada regular';
      }
    }
  }

  function obtenerReglaEfectivaFecha(fechaStr) {
    const especial = reglasFechaCache.find(x => x.fecha === fechaStr);
    if (especial) {
      return { ...especial, origen: 'fecha' };
    }
    const [y, m, d] = fechaStr.split('-').map(Number);
    const dt = new Date(y, (m || 1) - 1, d || 1);
    const diaIdx = (dt.getDay() + 6) % 7;
    const base = reglasSemanaCache.find(x => Number(x.dia_semana) === diaIdx);
    if (base) {
      return { ...base, origen: 'semana' };
    }
    return {
      origen: 'defecto',
      modo: 'rango',
      hora_inicio: '08:30',
      hora_fin: '17:30',
      intervalo_minutos: 30,
      motivo: '',
    };
  }

  function cambiarMesCalendario(delta) {
    mesCalendario += delta;
    while (mesCalendario < 0) {
      mesCalendario += 12;
      anioCalendario -= 1;
    }
    while (mesCalendario > 11) {
      mesCalendario -= 12;
      anioCalendario += 1;
    }
    renderCalendarioDueno();
  }

  function irHoyCalendario() {
    const hoy = new Date();
    offsetSemanas = 0;
    anioCalendario = hoy.getFullYear();
    mesCalendario = hoy.getMonth();
    fechaCalendarioSel = obtenerFechaHoyLocal();
    document.getElementById('regFecha').value = fechaCalendarioSel;
    actualizarChipsSemana();
    renderCalendarioDueno();
  }

  function seleccionarFechaEnCalendario(fechaStr) {
    if (!fechaStr) return;
    fechaCalendarioSel = fechaStr;
    document.getElementById('regFecha').value = fechaStr;
    const regla = obtenerReglaEfectivaFecha(fechaStr);
    document.getElementById('regFechaModo').value = regla.modo || 'rango';
    document.getElementById('regFechaIni').value = regla.hora_inicio || '08:30';
    document.getElementById('regFechaFin').value = regla.hora_fin || '15:00';
    const selIntF = document.getElementById('regFechaIntervalo');
    if (selIntF) {
      selIntF.value = String(regla.intervalo_minutos || 30);
    }
    document.getElementById('regFechaMotivo').value = regla.motivo || '';
    toggleCamposHora('regFecha');
    renderCalendarioDueno();
  }

  function renderCalendarioDueno() {
    const grid = document.getElementById('calendarioCeldasMes');
    const titulo = document.getElementById('calendarioMesTitulo');
    const resumenMarcada = document.getElementById('resumenFechaMarcada');
    if (!grid || !titulo) return;

    const primerDia = new Date(anioCalendario, mesCalendario, 1);
    const totalDias = new Date(anioCalendario, mesCalendario + 1, 0).getDate();
    const offsetInicio = (primerDia.getDay() + 6) % 7;
    const hoyStr = obtenerFechaHoyLocal();

    titulo.textContent = primerDia.toLocaleDateString('es-EC', {
      month: 'long',
      year: 'numeric'
    });

    const conteoCitasPorFecha = {};
    for (const c of citasCache) {
      if (c.estado !== 'Cancelada') {
        conteoCitasPorFecha[c.fecha] = (conteoCitasPorFecha[c.fecha] || 0) + 1;
      }
    }

    const marcadasEnMes = [];
    let html = '';
    for (let i = 0; i < offsetInicio; i++) {
      html += '<div class="cal-celda vacia"></div>';
    }

    for (let dia = 1; dia <= totalDias; dia++) {
      const mm = String(mesCalendario + 1).padStart(2, '0');
      const dd = String(dia).padStart(2, '0');
      const fechaStr = `${anioCalendario}-${mm}-${dd}`;
      const dtActual = new Date(anioCalendario, mesCalendario, dia);
      const diaSemanaIdx = (dtActual.getDay() + 6) % 7;
      const esFechaMarcada = fechasMarcadasSemana.includes(fechaStr);
      if (esFechaMarcada) {
        marcadasEnMes.push(`${NOMBRES_DIA_CORTOS[diaSemanaIdx]} ${dia}`);
      }

      const regla = obtenerReglaEfectivaFecha(fechaStr);
      const citasDia = conteoCitasPorFecha[fechaStr] || 0;

      let claseExtra = '';
      let etiquetaModo = '';
      let subInfo = '';

      if (regla.modo === 'cerrado') {
        claseExtra = 'cerrado';
        etiquetaModo = regla.origen === 'fecha' ? 'Feriado / Cerrado' : 'No atiende';
        subInfo = regla.motivo ? escapeHtml(regla.motivo) : 'Sin cupos';
      } else if (regla.modo === 'manana') {
        claseExtra = 'parcial';
        etiquetaModo = `Mañana ${regla.hora_inicio}–${regla.hora_fin}`;
        subInfo = `Cada ${regla.intervalo_minutos || 30}m`;
      } else if (regla.modo === 'tarde') {
        claseExtra = 'parcial';
        etiquetaModo = `Tarde ${regla.hora_inicio}–${regla.hora_fin}`;
        subInfo = `Cada ${regla.intervalo_minutos || 30}m`;
      } else {
        etiquetaModo = `${regla.hora_inicio}–${regla.hora_fin}`;
        subInfo = `${regla.origen === 'fecha' ? 'Fecha esp. • ' : ''}Cada ${regla.intervalo_minutos || 30}m`;
      }

      if (citasDia > 0) {
        subInfo += ` • ${citasDia} cita${citasDia > 1 ? 's' : ''}`;
      }

      if (esFechaMarcada) claseExtra += ' fecha-marcada';
      const selClass = fechaStr === fechaCalendarioSel ? ' seleccionada' : '';
      const hoyBadge = fechaStr === hoyStr ? '<span class="cal-tag-hoy">Hoy</span>' : '';
      const selFechaBadge = esFechaMarcada
        ? '<span class="cal-tag-sel">Marcado</span>'
        : '';

      html += `
        <button type="button" class="cal-celda ${claseExtra}${selClass}" onclick="seleccionarFechaEnCalendario('${fechaStr}')">
          <div class="cal-num-fila">
            <span>${dia}</span>
            <span style="display:flex; gap:0.2rem; align-items:center;">${selFechaBadge}${hoyBadge}</span>
          </div>
          <div class="cal-info-modo">${escapeHtml(etiquetaModo)}</div>
          <div class="cal-info-sub">${subInfo}</div>
        </button>
      `;
    }

    grid.innerHTML = html;

    if (resumenMarcada) {
      if (marcadasEnMes.length) {
        resumenMarcada.innerHTML = `Fecha exacta marcada: <strong>${escapeHtml(marcadasEnMes.join(', '))}</strong>. Haz clic en cualquier día para cargarlo en el formulario de regla por fecha y revisar cómo se atiende ese día.`;
      } else {
        resumenMarcada.textContent = 'Haz clic en cualquier día para cargarlo en el formulario de regla por fecha y revisar cómo se atiende ese día.';
      }
    }
  }

  function renderReglasHorarios() {
    const tbodySem = document.getElementById('tbodySemanaReglas');
    tbodySem.innerHTML = reglasSemanaCache.map(r => `
      <tr>
        <td><strong>${escapeHtml(r.dia_nombre)}</strong></td>
        <td>${escapeHtml(r.descripcion)}</td>
      </tr>
    `).join('');

    const tbodyFec = document.getElementById('tbodyFechasReglas');
    if (!reglasFechaCache.length) {
      tbodyFec.innerHTML = '<tr><td colspan="3" style="color:var(--muted);">No hay fechas especiales ni feriados registrados.</td></tr>';
      return;
    }
    tbodyFec.innerHTML = reglasFechaCache.map(r => `
      <tr>
        <td><strong>${escapeHtml(r.fecha)}</strong></td>
        <td>${escapeHtml(r.descripcion)}</td>
        <td>
          <button type="button" class="btn-danger-sm" onclick="eliminarReglaFecha('${escapeHtml(r.fecha)}')">Quitar</button>
        </td>
      </tr>
    `).join('');
  }

  async function cargarHorariosAdmin() {
    const res = await fetch('/api/admin/horarios', {
      headers: { 'Authorization': `Bearer ${tokenDueno}` }
    });
    if (!res.ok) return;
    const data = await res.json();
    reglasSemanaCache = data.semana || [];
    reglasFechaCache = data.fechas || [];
    renderReglasHorarios();
    actualizarChipsSemana();
    renderCalendarioDueno();
  }

  async function guardarReglaFecha(e) {
    e.preventDefault();
    const msgBox = document.getElementById('msgHorarios');
    msgBox.style.display = 'none';

    const payload = {
      tipo: 'fecha',
      fecha: document.getElementById('regFecha').value.trim(),
      modo: document.getElementById('regFechaModo').value,
      hora_inicio: document.getElementById('regFechaIni').value,
      hora_fin: document.getElementById('regFechaFin').value,
      intervalo_minutos: parseInt(document.getElementById('regFechaIntervalo').value, 10),
      motivo: document.getElementById('regFechaMotivo').value.trim()
    };

    const res = await fetch('/api/admin/horarios', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify(payload)
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudo guardar la regla de fecha.';
      msgBox.style.display = 'block';
      return;
    }

    msgBox.className = 'alert-ok';
    msgBox.textContent = `Regla guardada para la fecha ${payload.fecha}.`;
    msgBox.style.display = 'block';
    await cargarHorariosAdmin();
  }

  async function guardarReglaSemana(e) {
    e.preventDefault();
    const msgBox = document.getElementById('msgHorarios');
    msgBox.style.display = 'none';

    const fechasParaGuardar = fechasMarcadasSemana.length
      ? fechasMarcadasSemana
      : Array.from(document.querySelectorAll('#filaSemana [data-fecha], .dia-semana[data-fecha]'))
          .map((el) => el.dataset.fecha)
          .filter(Boolean);

    const modo = document.getElementById('regSemModo').value;
    const hora_inicio = document.getElementById('regSemIni').value;
    const hora_fin = document.getElementById('regSemFin').value;
    const intervalo_minutos = parseInt(document.getElementById('regSemIntervalo').value, 10);
    const motivo = document.getElementById('regSemMotivo').value.trim();

    const res = await fetch('/api/admin/horarios', {
      method: 'POST',
      
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify({
        tipo: 'fechas_lote',
        fechas: fechasParaGuardar.slice(),
        modo,
        hora_inicio,
        hora_fin,
        intervalo_minutos,
        motivo
      })
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudieron guardar las reglas para las fechas seleccionadas.';
      msgBox.style.display = 'block';
      return;
    }

    msgBox.className = 'alert-ok';
    msgBox.textContent = `Horario guardado para la(s) fecha(s): ${fechasMarcadasSemana.join(', ')}.`;
    msgBox.style.display = 'block';
    await cargarHorariosAdmin();
  }

  async function eliminarReglaFecha(fecha) {
    const msgBox = document.getElementById('msgHorarios');
    msgBox.style.display = 'none';

    const res = await fetch('/api/admin/horarios', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify({ accion: 'eliminar_fecha', fecha })
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudo eliminar la regla de fecha.';
      msgBox.style.display = 'block';
      return;
    }

    msgBox.className = 'alert-ok';
    msgBox.textContent = `Se eliminó la regla especial de ${fecha}.`;
    msgBox.style.display = 'block';
    await cargarHorariosAdmin();
  }

  function alternarPestanaCaja() {
    const box = document.getElementById('pestanaIngresosSecreta');
    if (!box) return;
    const estaVisible = box.style.display !== 'none';
    if (estaVisible) {
      bloquearPestanaCaja();
      return;
    }
    cajaDesbloqueada = false;
    sessionStorage.removeItem('sv_caja_unlocked');
    const inp = document.getElementById('inpClaveCaja');
    if (inp) inp.value = '';
    const errBox = document.getElementById('errorClaveCaja');
    if (errBox) {
      errBox.textContent = '';
      errBox.style.display = 'none';
    }
    box.style.display = 'block';
    sincronizarVistaCaja();
  }

  function bloquearPestanaCaja() {
    cajaDesbloqueada = false;
    sessionStorage.removeItem('sv_caja_unlocked');
    const inp = document.getElementById('inpClaveCaja');
    if (inp) inp.value = '';
    const box = document.getElementById('pestanaIngresosSecreta');
    if (box) box.style.display = 'none';
    sincronizarVistaCaja();
  }

  function sincronizarVistaCaja() {
    const bloqueClave = document.getElementById('bloqueClaveCaja');
    const contenido = document.getElementById('contenidoCajaDesbloqueada');
    if (!bloqueClave || !contenido) return;
    if (cajaDesbloqueada) {
      bloqueClave.style.display = 'none';
      contenido.style.display = 'block';
      renderCajaPagos(obtenerCitasFiltradas());
    } else {
      bloqueClave.style.display = 'block';
      contenido.style.display = 'none';
    }
  }

  async function desbloquearPestanaCaja(e) {
    e.preventDefault();
    const errBox = document.getElementById('errorClaveCaja');
    errBox.style.display = 'none';
    const usuario = document.getElementById('loginUser').value.trim() || 'dueno@saludvidachone.ec';
    const password = document.getElementById('inpClaveCaja').value;

    const res = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ usuario, password })
    });
    const out = await res.json();
    if (!res.ok || !out.token) {
      errBox.textContent = 'Contraseña incorrecta.';
      errBox.style.display = 'block';
      return;
    }

    cajaDesbloqueada = true;
    sessionStorage.removeItem('sv_caja_unlocked');
    document.getElementById('inpClaveCaja').value = '';
    sincronizarVistaCaja();
  }

  function obtenerValorEfectivoCita(cita) {
    if (cita.estado === 'Atendida') {
      return Number(cita.precio || 0);
    }
    return 0.0;
  }

  function obtenerEstadoPagoCita(cita) {
    if (cita.estado === 'Atendida') {
      return { texto: 'Pagado (Receta emitida)', clase: 'badge-ok' };
    }
    if (cita.estado === 'No asistió') {
      return { texto: 'No asistió ($0.00)', clase: 'badge-past' };
    }
    if (cita.estado === 'Cancelada') {
      return { texto: 'Cancelada ($0.00)', clase: 'badge-cancel' };
    }
    return { texto: 'Pendiente de atención', clase: 'badge-wait' };
  }

  function renderCajaPagos(filtradas) {
    if (!cajaDesbloqueada) return;
    const atendidas = filtradas.filter(c => c.estado === 'Atendida');
    const sinValor = filtradas.filter(c => c.estado === 'No asistió' || c.estado === 'Cancelada');
    const totalEfectivo = atendidas.reduce((sum, item) => sum + obtenerValorEfectivoCita(item), 0);

    document.getElementById('kpiAtendidasPagadas').textContent = atendidas.length;
    document.getElementById('kpiSinValor').textContent = sinValor.length;
    document.getElementById('kpiIngresos').textContent = `$${totalEfectivo.toFixed(2)}`;
    document.getElementById('valorTotalEfectivoCaja').textContent = `$${totalEfectivo.toFixed(2)} USD`;

    const porMetodo = {
      'Deuna! / Billetera Móvil': 0,
      'Transferencia Bancaria Directa': 0,
      'Tarjeta de Crédito/Débito (PayPhone)': 0,
      'Pago Presencial en Consultorio': 0
    };
    for (const item of atendidas) {
      const m = item.metodo_pago || '';
      const monto = obtenerValorEfectivoCita(item);
      if (m in porMetodo) {
        porMetodo[m] += monto;
      } else {
        porMetodo['Pago Presencial en Consultorio'] += monto;
      }
    }

    document.getElementById('desglosePagosBox').innerHTML = `
      <div><span>Deuna! / Billetera (Atendidas)</span><strong>$${porMetodo['Deuna! / Billetera Móvil'].toFixed(2)}</strong></div>
      <div><span>Transferencia (Atendidas)</span><strong>$${porMetodo['Transferencia Bancaria Directa'].toFixed(2)}</strong></div>
      <div><span>Tarjeta (Atendidas)</span><strong>$${porMetodo['Tarjeta de Crédito/Débito (PayPhone)'].toFixed(2)}</strong></div>
      <div><span>Presencial (Atendidas)</span><strong>$${porMetodo['Pago Presencial en Consultorio'].toFixed(2)}</strong></div>
    `;

    const tbodyPagos = document.getElementById('tbodyPagosPacientes');
    if (!filtradas.length) {
      tbodyPagos.innerHTML = '<tr><td colspan="6" style="color:var(--muted); text-align:center;">No hay registros en este filtro.</td></tr>';
      return;
    }

    tbodyPagos.innerHTML = filtradas.map(c => {
      const estadoPago = obtenerEstadoPagoCita(c);
      const valorEf = obtenerValorEfectivoCita(c);
      return `
        <tr>
          <td><span class="badge-turno">${escapeHtml(etiquetaTurno(c))}</span><br/><small style="color:var(--muted)">${escapeHtml(c.codigo)}</small></td>
          <td>${escapeHtml(c.paciente)} <br/><small style="color:var(--muted)">C.I.: ${escapeHtml(c.cedula)}</small></td>
          <td>${escapeHtml(c.servicio_nombre)}<br/><small style="color:var(--muted)">${escapeHtml(c.metodo_pago)}</small></td>
          <td><span class="${claseBadgeCita(c)}">${escapeHtml(c.estado_visual || c.estado)}</span></td>
          <td><span class="${estadoPago.clase}">${escapeHtml(estadoPago.texto)}</span></td>
          <td style="text-align:right;"><strong>$${valorEf.toFixed(2)}</strong></td>
        </tr>
      `;
    }).join('');
  }

  function poblarFiltroDiaTurnos() {
    const sel = document.getElementById('filtroDiaTurnos');
    if (!sel) return;
    const prev = sel.value;
    const diasSet = new Set();
    for (const c of citasCache) {
      const fDia = (c.fecha || '').trim();
      if (fDia) diasSet.add(fDia);
    }
    const diasOrdenados = Array.from(diasSet).sort().reverse();
    const hoyStr = obtenerFechaHoyLocal();
    sel.innerHTML = '<option value="">Todos los días</option>' + diasOrdenados.map(d =>
      `<option value="${escapeHtml(d)}">${escapeHtml(d)}</option>`
    ).join('');
    if (prev && diasOrdenados.includes(prev)) {
      sel.value = prev;
    } else if (!prev && diasOrdenados.includes(hoyStr)) {
      sel.value = hoyStr;
    }
  }

  function actualizarContadorNotificacion() {
    const total24h = citasCache.filter(c => esRecordatorio24hActivo(c)).length;
    const badge = document.getElementById('badgeNotifNav');
    if (badge) {
      badge.textContent = String(total24h);
    }
    const kpi24h = document.getElementById('kpiNotif24h');
    if (kpi24h) {
      kpi24h.textContent = String(total24h);
    }
  }

  async function marcarConfirmacionEnviadaServidor(codigo) {
    if (!codigo || !tokenDueno) return;
    const target = citasCache.find(x => x.codigo === codigo);
    if (target) target.confirmacion_enviada = 1;
    renderNotificacionYHistorial();
    await fetch('/api/admin/marcar-confirmacion', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify({ codigo })
    });
  }

  async function marcarRecordatorioEnviadoServidor(codigo) {
    if (!codigo || !tokenDueno) return;
    const target = citasCache.find(x => x.codigo === codigo);
    if (target) target.recordatorio_24h_enviado = 1;
    actualizarContadorNotificacion();
    renderNotificacionYHistorial();
    await fetch('/api/admin/marcar-recordatorio', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify({ codigo })
    });
  }

  function renderNotificacionYHistorial() {
    poblarFiltroDiaTurnos();
    actualizarContadorNotificacion();

    const selDia = document.getElementById('filtroDiaTurnos');
    const diaElegido = selDia ? selDia.value.trim() : '';

    const listaDia = diaElegido
      ? citasCache.filter(c => ((c.fecha || '').trim() === diaElegido))
      : citasCache.slice();

    const kpiTurnosDia = document.getElementById('kpiTurnosDia');
    if (kpiTurnosDia) kpiTurnosDia.textContent = String(listaDia.length);

    const kpiRecetas = document.getElementById('kpiRecetasEmitidasNotif');
    if (kpiRecetas) {
      kpiRecetas.textContent = String(listaDia.filter(c => c.estado === 'Atendida').length);
    }

    const tbodyNotif = document.getElementById('tbodyNotificacionCitas');
    if (tbodyNotif) {
      if (!listaDia.length) {
        tbodyNotif.innerHTML = '<tr><td colspan="4" style="color:var(--muted); text-align:center;">No hay citas registradas en este día.</td></tr>';
      } else {
        tbodyNotif.innerHTML = listaDia.map(c => {
          const tStr = etiquetaTurno(c);
          const pendiente24 = esRecordatorio24hActivo(c);
          const recYaEnviado = Number(c.recordatorio_24h_enviado) === 1;
          const citaYaEnviada = Number(c.confirmacion_enviada) === 1;
          const recetaEmitida = c.estado === 'Atendida';

          const msgCita = mensajeCitaParaWhatsapp(c);
          const msg24 = mensajeRecordatorio24hParaWhatsapp(c);
          const urlRec = `${window.location.origin}/?cedula=${encodeURIComponent(c.cedula || '')}&codigo=${encodeURIComponent(c.codigo || '')}#consultar`;
          const msgRec = mensajeRecetaParaWhatsapp(c, urlRec);

          const waCita = urlWhatsAppPaciente(c, msgCita);
          const wa24 = urlWhatsAppPaciente(c, msg24);
          const waRec = urlWhatsAppPaciente(c, msgRec);

          const btnCitaHtml = waCita
            ? `<span class="accion-grupo"><a class="btn-whatsapp-sm" href="${waCita}" target="_blank" rel="noopener noreferrer" onclick="marcarConfirmacionEnviadaServidor('${escapeHtml(c.codigo)}')">WhatsApp Cita</a>${citaYaEnviada ? '<span class="marca-visto">✓ Enviada</span>' : ''}</span>`
            : '';

          const btn24Html = pendiente24 && wa24
            ? `<span class="accion-grupo"><a class="btn-recordatorio-sm ${pendiente24 && !recYaEnviado ? 'pendiente-envio' : ''}" href="${wa24}" target="_blank" rel="noopener noreferrer" onclick="marcarRecordatorioEnviadoServidor('${escapeHtml(c.codigo)}')">Recordatorio 24h</a>${recYaEnviado ? '<span class="marca-visto">✓ Enviado</span>' : ''}</span>`
            : '';

          const btnAvisarRecHtml = waRec
            ? `<span class="accion-grupo"><a class="btn-receta-sm" href="${waRec}" target="_blank" rel="noopener noreferrer">${recetaEmitida ? 'Receta Lista (WA)' : 'Avisar Receta'}</a>${recetaEmitida ? '<span class="marca-visto">✓ Emitida</span>' : ''}</span>`
            : '';

          const btnEmitirRecHtml = `<button type="button" class="btn-outline" style="padding:0.36rem 0.65rem; font-size:0.76rem;" onclick="seleccionarCitaEnRecetas('${escapeHtml(c.codigo)}')">Emitir Receta</button>`;
          const btnVerRecHtml = recetaEmitida
            ? `<button type="button" class="btn-ver-receta-sm" onclick="verRecetaEmitidaEnHistorial('${escapeHtml(c.codigo)}')">Ver</button>`
            : '';

          const filaSuperiorHtml = `
            <div class="botones-turno-fila">
              ${btnCitaHtml}
              ${btn24Html}
            </div>
          `;

          const filaInferiorHtml = `
            <div class="botones-turno-fila">
              ${btnAvisarRecHtml}
              ${btnEmitirRecHtml}
              ${btnVerRecHtml}
            </div>
          `;

          return `
            <tr>
              <td>
                <span class="badge-turno">${escapeHtml(tStr)}</span><br/>
                <small style="color:var(--muted);">${escapeHtml(c.codigo)} • ${escapeHtml(c.fecha || '')}</small>
                ${pendiente24 ? '<br/><span class="badge-aviso-24h">Recordatorio 24h</span>' : ''}
              </td>
              <td>
                <strong>${escapeHtml(c.paciente)}</strong><br/>
                <small style="color:var(--muted);">Tel.: ${escapeHtml(c.whatsapp)} • C.I.: ${escapeHtml(c.cedula)}</small>
              </td>
              <td>
                <strong>${escapeHtml(c.fecha)} ${escapeHtml(c.hora)}</strong><br/>
                <small style="color:var(--muted);">${escapeHtml(c.servicio_nombre)} (${escapeHtml(c.modalidad)})</small>
              </td>
              <td>
                <div class="botones-turno-stack">
                  ${filaSuperiorHtml}
                  ${filaInferiorHtml}
                </div>
              </td>
            </tr>
          `;
        }).join('');
      }
    }

    const tbodyHist = document.getElementById('tbodyHistorialTurnosDia');
    if (tbodyHist) {
      if (!listaDia.length) {
        tbodyHist.innerHTML = '<tr><td colspan="7" style="color:var(--muted); text-align:center;">Sin historial de turnos para este día.</td></tr>';
      } else {
        tbodyHist.innerHTML = listaDia.map(c => `
          <tr>
            <td><strong>${escapeHtml(c.fecha || '')}</strong></td>
            <td><span class="badge-turno">${escapeHtml(etiquetaTurno(c))}</span></td>
            <td>${escapeHtml(c.codigo)}</td>
            <td>${escapeHtml(c.paciente)} <small style="color:var(--muted);">(${escapeHtml(c.cedula)})</small></td>
            <td>${escapeHtml(c.servicio_nombre)} <small style="color:var(--muted);">(${escapeHtml(c.modalidad)})</small></td>
            <td>${escapeHtml(c.hora)}</td>
            <td><span class="${claseBadgeCita(c)}">${escapeHtml(c.estado_visual || c.estado)}</span></td>
          </tr>
        `).join('');
      }
    }
  }

  function seleccionarCitaEnRecetas(codigo) {
    cambiarTabDueno('tab-recetas');
    const sel = document.getElementById('adminSelectCita');
    if (sel && Array.from(sel.options).some(opt => opt.value === codigo)) {
      sel.value = codigo;
      sincronizarEditorConCita();
    } else {
      const citaObj = citasCache.find(x => x.codigo === codigo) || null;
      if (citaObj) {
        document.getElementById('adminEstado').value = citaObj.estado;
        document.getElementById('adminReceta').value = citaObj.indicaciones || '';
        renderHistorialPacienteActual(citaObj);
      }
    }
    const inpJitsi = document.getElementById('codigoJitsiDueno');
    if (inpJitsi) {
      inpJitsi.value = codigo;
      actualizarVistaEnlaceJitsi();
    }
  }

  function verRecetaEmitidaEnHistorial(codigo) {
    codigoHistorialExpandido = codigo;
    seleccionarCitaEnRecetas(codigo);
    const citaObj = citasCache.find(x => x.codigo === codigo) || null;
    if (citaObj) {
      renderHistorialPacienteActual(citaObj);
    }
    const histBox = document.getElementById('historialPacienteBox');
    if (histBox) {
      histBox.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    }
  }

  function cambiarFiltroCitas(filtro) {
    bloquearPestanaCaja();
    filtroActual = filtro;
    document.getElementById('btnFiltroTodas').classList.toggle('active', filtro === 'todas');
    document.getElementById('btnFiltroProximas').classList.toggle('active', filtro === 'proximas');
    document.getElementById('btnFiltroPasadas').classList.toggle('active', filtro === 'pasadas');
    renderTablaCitas();
  }

  function filtrarPorHoy() {
    bloquearPestanaCaja();
    document.getElementById('filtroFechaAdmin').value = obtenerFechaHoyLocal();
    renderTablaCitas();
  }

  function limpiarFiltrosExtra() {
    bloquearPestanaCaja();
    document.getElementById('filtroFechaAdmin').value = '';
    document.getElementById('filtroEstadoAdmin').value = '';
    renderTablaCitas();
  }

  function obtenerCitasFiltradas() {
    const fechaSel = document.getElementById('filtroFechaAdmin').value.trim();
    const estadoSel = document.getElementById('filtroEstadoAdmin').value.trim();
    return citasCache.filter(c => {
      if (c.estado === 'Atendida') return false;
      if (filtroActual === 'pasadas' && !c.ya_paso) return false;
      if (filtroActual === 'proximas' && c.ya_paso) return false;
      if (fechaSel && c.fecha !== fechaSel) return false;
      if (estadoSel && c.estado !== estadoSel) return false;
      return true;
    });
  }

  function actualizarResumenFiltrado(filtradas) {
    const totalPasadas = filtradas.filter(c => c.ya_paso).length;
    document.getElementById('kpiCitas').textContent = filtradas.length;
    document.getElementById('kpiPasadas').textContent = totalPasadas;
    renderCajaPagos(filtradas);
  }

  function claseBadgeCita(c) {
    if (c.estado === 'Cancelada') return 'badge-cancel';
    if (c.estado === 'Atendida') return 'badge-ok';
    if (c.ya_paso) return 'badge-past';
    return 'badge-wait';
  }

  function renderTablaCitas() {
    bloquearPestanaCaja();
    const filtradas = obtenerCitasFiltradas();
    actualizarResumenFiltrado(filtradas);

    if (filtradas.length === 0) {
      document.getElementById('tbodyAdminCitas').innerHTML =
        '<tr><td colspan="6" style="color:var(--muted); text-align:center;">No hay citas en este filtro.</td></tr>';
      return;
    }

    document.getElementById('tbodyAdminCitas').innerHTML = filtradas.map(c => {
      const estadoVisual = c.estado_visual || c.estado;
      const badgeClass = claseBadgeCita(c);
      const refInfo = c.referencia_pago && c.referencia_pago.trim() ? ` | Ref.: ${escapeHtml(c.referencia_pago)}` : '';
      const waLink = urlWhatsAppPaciente(c, mensajeCitaParaWhatsapp(c));
      const waBtn = waLink
        ? `<a class="btn-whatsapp-sm" href="${waLink}" target="_blank" rel="noopener noreferrer">WhatsApp</a>`
        : '';
      const pendiente24 = esRecordatorio24hActivo(c);
      const aviso24Html = pendiente24
        ? '<br/><span class="badge-aviso-24h">Recordatorio 24h</span>'
        : '';
      const vistaTag = Number(c.receta_vista) === 1
        ? '<br/><small style="color:#0369a1; font-weight:600;">Receta vista por paciente</small>'
        : '';
      return `
        <tr>
          <td>
            <span class="badge-turno">${escapeHtml(etiquetaTurno(c))}</span><br/>
            <strong>${escapeHtml(c.codigo)}</strong>
          </td>
          <td>${escapeHtml(c.paciente)} <br/><small style="color:var(--muted)">C.I.: ${escapeHtml(c.cedula)} | Tel.: ${escapeHtml(c.whatsapp)}</small></td>
          <td>${escapeHtml(c.servicio_nombre)} <small style="color:var(--muted)">(${escapeHtml(c.modalidad)})</small><br/><small style="color:var(--muted)">${escapeHtml(c.metodo_pago)}${refInfo}</small></td>
          <td>${escapeHtml(c.fecha)} ${escapeHtml(c.hora)}${aviso24Html}</td>
          <td><span class="${badgeClass}">${escapeHtml(estadoVisual)}</span>${vistaTag}</td>
          <td style="white-space:nowrap; display:flex; gap:0.35rem; flex-wrap:wrap;">
            ${waBtn}
            <button type="button" class="btn-secondary" onclick="abrirSalaJitsi('${escapeHtml(c.codigo)}')">Jitsi</button>
          </td>
        </tr>
      `;
    }).join('');
  }

  function renderServiciosAdmin() {
    const tbody = document.getElementById('tbodyServiciosAdmin');
    if (!serviciosCache.length) {
      tbody.innerHTML = '<tr><td colspan="4" style="color:var(--muted); text-align:center;">No hay servicios registrados.</td></tr>';
      return;
    }
    tbody.innerHTML = serviciosCache.map(s => {
      const estaActivo = Number(s.activo) === 1;
      const badge = estaActivo
        ? '<span class="badge-ok">Activo</span>'
        : '<span class="badge-cancel">Oculto</span>';
      return `
        <tr>
          <td>
            <strong>${escapeHtml(s.titulo)}</strong><br/>
            <small style="color:var(--muted);">${escapeHtml(s.modalidad)} • ${escapeHtml(s.duracion)}</small>
          </td>
          <td><strong>$${Number(s.precio).toFixed(2)}</strong></td>
          <td>${badge}</td>
          <td style="white-space:nowrap;">
            <button type="button" class="btn-outline" style="padding:0.35rem 0.65rem; font-size:0.78rem;" onclick="editarServicioAdmin(${Number(s.id)})">Editar</button>
            <button type="button" class="btn-secondary" style="padding:0.35rem 0.65rem; font-size:0.78rem;" onclick="toggleActivoServicio(${Number(s.id)}, ${estaActivo ? 0 : 1})">${estaActivo ? 'Ocultar' : 'Activar'}</button>
          </td>
        </tr>
      `;
    }).join('');
  }

  function limpiarFormularioServicio() {
    document.getElementById('srvEditId').value = '';
    document.getElementById('tituloFormServicio').textContent = 'Añadir Nuevo Servicio';
    document.getElementById('srvTitulo').value = '';
    document.getElementById('srvPrecio').value = '';
    document.getElementById('srvDuracion').value = '30 min';
    document.getElementById('srvModalidad').value = 'Presencial';
    document.getElementById('srvActivo').value = '1';
    document.getElementById('srvDescripcion').value = '';
    document.getElementById('srvIncluye').value = '';
    document.getElementById('btnGuardarServicio').textContent = 'Guardar Servicio';
    document.getElementById('btnCancelarEdicionSrv').style.display = 'none';
  }

  function editarServicioAdmin(srvId) {
    const s = serviciosCache.find(x => Number(x.id) === Number(srvId));
    if (!s) return;
    document.getElementById('srvEditId').value = s.id;
    document.getElementById('tituloFormServicio').textContent = `Editando Servicio #${s.id}`;
    document.getElementById('srvTitulo').value = s.titulo;
    document.getElementById('srvPrecio').value = Number(s.precio).toFixed(2);
    document.getElementById('srvDuracion').value = s.duracion;
    document.getElementById('srvModalidad').value = s.modalidad;
    document.getElementById('srvActivo').value = String(s.activo);
    document.getElementById('srvDescripcion').value = s.descripcion;
    document.getElementById('srvIncluye').value = (s.incluye || []).join('\n');
    document.getElementById('btnGuardarServicio').textContent = 'Actualizar Servicio';
    document.getElementById('btnCancelarEdicionSrv').style.display = 'inline-block';
  }

  async function guardarServicioAdmin(e) {
    e.preventDefault();
    const msgBox = document.getElementById('msgServicio');
    msgBox.style.display = 'none';

    const editId = document.getElementById('srvEditId').value.trim();
    const incluyeRaw = document.getElementById('srvIncluye').value;
    const incluyeLista = incluyeRaw
      .split(/\r?\n|,/)
      .map(x => x.trim())
      .filter(Boolean);

    const payload = {
      titulo: document.getElementById('srvTitulo').value.trim(),
      precio: parseFloat(document.getElementById('srvPrecio').value),
      duracion: document.getElementById('srvDuracion').value.trim(),
      modalidad: document.getElementById('srvModalidad').value,
      activo: parseInt(document.getElementById('srvActivo').value, 10),
      descripcion: document.getElementById('srvDescripcion').value.trim(),
      incluye: incluyeLista
    };
    if (editId) {
      payload.id = parseInt(editId, 10);
    }

    const res = await fetch('/api/admin/servicios', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify(payload)
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudo guardar el servicio.';
      msgBox.style.display = 'block';
      return;
    }

    msgBox.className = 'alert-ok';
    msgBox.textContent = editId ? 'Servicio actualizado correctamente.' : 'Nuevo servicio añadido correctamente.';
    msgBox.style.display = 'block';
    limpiarFormularioServicio();
    await cargarPanelDueno();
  }

  async function toggleActivoServicio(srvId, nuevoEstado) {
    const s = serviciosCache.find(x => Number(x.id) === Number(srvId));
    if (!s) return;
    const msgBox = document.getElementById('msgServicio');
    const res = await fetch('/api/admin/servicios', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify({
        id: s.id,
        titulo: s.titulo,
        precio: s.precio,
        duracion: s.duracion,
        modalidad: s.modalidad,
        descripcion: s.descripcion,
        incluye: s.incluye || [],
        activo: nuevoEstado
      })
    });
    const out = await res.json();
    if (res.ok && out.ok) {
      await cargarPanelDueno();
    } else if (msgBox) {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudo cambiar el estado del servicio.';
      msgBox.style.display = 'block';
    }
  }

  function renderHistorialPacienteActual(citaSeleccionada) {
    const histBox = document.getElementById('historialPacienteBox');
    if (!histBox) return;

    if (!citaSeleccionada) {
      histBox.style.display = 'none';
      histBox.innerHTML = '';
      return;
    }

    const cedulaTarget = (citaSeleccionada.cedula || '').trim();
    const registros = citasCache.filter(x => (x.cedula || '').trim() === cedulaTarget);

    if (!registros.length) {
      histBox.style.display = 'none';
      histBox.innerHTML = '';
      return;
    }

    const itemsHtml = registros.map(r => {
      const esSeleccionada = r.codigo === citaSeleccionada.codigo;
      const esExpandida = codigoHistorialExpandido === r.codigo || (esSeleccionada && codigoHistorialExpandido === '');
      const textoIndicaciones = (r.indicaciones || '').trim() || 'Sin receta ni indicaciones registradas.';
      const vistaLabel = Number(r.receta_vista) === 1
        ? '<span class="badge-ok">Vista por paciente</span>'
        : '<span class="badge-wait">Sin ver</span>';
      const refTexto = r.referencia_pago && r.referencia_pago.trim() ? r.referencia_pago : 'Por registrar';

      return `
        <div class="historial-item" style="${esSeleccionada ? 'border-color:#0f4c81; background:#f0f9ff;' : ''}">
          <div class="historial-item-head">
            <div>
              <span class="badge-turno">${escapeHtml(etiquetaTurno(r))}</span>
              <strong>${escapeHtml(r.codigo)}</strong> — ${escapeHtml(r.fecha)} ${escapeHtml(r.hora)} • <strong>${escapeHtml(r.servicio_nombre)}</strong>
            </div>
            <div style="display:flex; gap:0.4rem; align-items:center; flex-wrap:wrap;">
              <span class="${claseBadgeCita(r)}">${escapeHtml(r.estado_visual || r.estado)}</span>
              ${vistaLabel}
              <button type="button" class="btn-outline" style="padding:0.25rem 0.55rem; font-size:0.75rem;" onclick="alternarDetalleHistorial('${escapeHtml(r.codigo)}')">${esExpandida ? 'Ocultar' : 'Ver'}</button>
            </div>
          </div>
          ${esExpandida ? `
            <div class="historial-meta-grid">
              <div><span>Paciente</span><strong>${escapeHtml(r.paciente)}</strong></div>
              <div><span>C.I. / Tel.</span><strong>${escapeHtml(r.cedula)} • ${escapeHtml(r.whatsapp)}</strong></div>
              <div><span>Servicio y Modalidad</span><strong>${escapeHtml(r.servicio_nombre)} (${escapeHtml(r.modalidad)})</strong></div>
              <div><span>Fecha, Hora y Turno</span><strong>${escapeHtml(r.fecha)} ${escapeHtml(r.hora)} • ${escapeHtml(etiquetaTurno(r))}</strong></div>
              <div><span>Valor y Pago</span><strong>$${Number(r.precio || 0).toFixed(2)} USD • ${escapeHtml(r.metodo_pago)}</strong></div>
              <div><span>Referencia de Pago</span><strong>${escapeHtml(refTexto)}</strong></div>
            </div>
            <div class="historial-receta-texto">${escapeHtml(textoIndicaciones)}</div>
          ` : ''}
        </div>
      `;
    }).join('');

    histBox.innerHTML = `
      <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:0.5rem;">
        <div>
          <h4 style="color:var(--primary); font-size:0.98rem;">Historial de Citas y Recetas — ${escapeHtml(citaSeleccionada.paciente)}</h4>
          <small style="color:var(--muted);">C.I.: ${escapeHtml(cedulaTarget)} • ${registros.length} consulta(s) registrada(s)</small>
        </div>
      </div>
      ${itemsHtml}
    `;
    histBox.style.display = 'block';
  }

  function alternarDetalleHistorial(codigo) {
    codigoHistorialExpandido = codigoHistorialExpandido === codigo ? '__ninguno__' : codigo;
    const codActual = document.getElementById('adminSelectCita').value;
    const citaActual = citasCache.find(x => x.codigo === codActual) || citasCache[0] || null;
    renderHistorialPacienteActual(citaActual);
  }

  function sincronizarEditorConCita() {
    const cod = document.getElementById('adminSelectCita').value;
    const cita = citasCache.find(x => x.codigo === cod);
    if (cita) {
      document.getElementById('adminEstado').value = cita.estado;
      document.getElementById('adminReceta').value = cita.indicaciones || '';
      const inpJitsi = document.getElementById('codigoJitsiDueno');
      if (inpJitsi && !inpJitsi.value) {
        inpJitsi.value = cita.codigo;
        actualizarVistaEnlaceJitsi();
      }
      renderHistorialPacienteActual(cita);
    } else {
      renderHistorialPacienteActual(null);
    }
  }

  async function copiarRecetaEditor(btn) {
    const cod = document.getElementById('adminSelectCita').value;
    const cita = citasCache.find(x => x.codigo === cod) || {};
    const textoReceta = (document.getElementById('adminReceta').value || '').trim();
    const encabezado = [
      `SaludVida Chone — Receta e Indicaciones`,
      `${etiquetaTurno(cita)} • Código: ${cita.codigo || cod || ''}`,
      cita.paciente ? `Paciente: ${cita.paciente}${cita.cedula ? ` (C.I.: ${cita.cedula})` : ''}` : '',
      cita.servicio_nombre ? `Servicio: ${cita.servicio_nombre} (${cita.modalidad || ''})` : '',
      cita.fecha ? `Fecha y Hora: ${cita.fecha} ${cita.hora || ''}` : '',
      ``,
      `Indicaciones:`,
      textoReceta || 'Sin indicaciones registradas.',
    ].filter(Boolean).join('\n');

    await copiarTextoLimpio(encabezado, btn, 'Copiar Receta');
  }

  async function iniciarSesionDueno(e) {
    e.preventDefault();
    const errBox = document.getElementById('errorLogin');
    errBox.style.display = 'none';

    const res = await fetch('/api/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        usuario: document.getElementById('loginUser').value.trim(),
        password: document.getElementById('loginPass').value
      })
    });
    const out = await res.json();
    if (!res.ok || !out.token) {
      errBox.textContent = out.error || 'Credenciales inválidas.';
      errBox.style.display = 'block';
      return;
    }

    tokenDueno = out.token;
    sessionStorage.setItem('sv_admin_token', tokenDueno);
    mostrarPanelDueno();
    await cargarPanelDueno();
  }

  function cerrarSesionDueno() {
    bloquearPestanaCaja();
    tokenDueno = '';
    sessionStorage.removeItem('sv_admin_token');
    document.getElementById('panelDuenoAutenticado').style.display = 'none';
    document.getElementById('navDuenoTabs').style.display = 'none';
    document.getElementById('btnLogoutHeader').style.display = 'none';
    document.getElementById('panelLogin').style.display = 'block';
  }

  function mostrarPanelDueno() {
    document.getElementById('panelLogin').style.display = 'none';
    document.getElementById('panelDuenoAutenticado').style.display = 'block';
    document.getElementById('navDuenoTabs').style.display = 'flex';
    document.getElementById('btnLogoutHeader').style.display = 'inline-block';
    cambiarTabDueno(tabDuenoActiva);
  }

  async function cargarPanelDueno() {
    const res = await fetch('/api/admin/citas', {
      headers: { 'Authorization': `Bearer ${tokenDueno}` }
    });
    if (res.status === 401) {
      cerrarSesionDueno();
      return;
    }
    const data = await res.json();
    citasCache = data.citas || [];
    serviciosCache = data.servicios || [];

    actualizarContadorNotificacion();
    renderTablaCitas();
    renderNotificacionYHistorial();
    renderServiciosAdmin();

    const sel = document.getElementById('adminSelectCita');
    const prevCod = sel.value;
    const citasPendientesAtencion = citasCache.filter(c => c.estado !== 'Atendida');
    sel.innerHTML = citasPendientesAtencion.map(c =>
      `<option value="${escapeHtml(c.codigo)}">${escapeHtml(etiquetaTurno(c))} • ${escapeHtml(c.codigo)} — ${escapeHtml(c.paciente)} (${escapeHtml(c.fecha)} ${escapeHtml(c.hora)})</option>`
    ).join('');
    if (prevCod && citasCache.some(c => c.codigo === prevCod)) {
      sel.value = prevCod;
    }
    sincronizarEditorConCita();
    await cargarHorariosAdmin();
  }

  async function guardarRecetaPropia() {
    const msgBox = document.getElementById('msgReceta');
    const envioBox = document.getElementById('envioRecetaWhatsappBox');
    msgBox.style.display = 'none';
    envioBox.style.display = 'none';
    envioBox.innerHTML = '';

    const codigo = document.getElementById('adminSelectCita').value;
    const estado = document.getElementById('adminEstado').value;
    const indicaciones = document.getElementById('adminReceta').value;

    const res = await fetch('/api/admin/actualizar-cita', {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        'Authorization': `Bearer ${tokenDueno}`
      },
      body: JSON.stringify({ codigo, estado, indicaciones })
    });
    const out = await res.json();
    if (!res.ok || !out.ok) {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudo actualizar.';
      msgBox.style.display = 'block';
      return;
    }

    const citaGuardada = out.cita || citasCache.find(x => x.codigo === codigo) || {};
    const urlRecetaPaciente = out.url_receta
      || `${window.location.origin}/?cedula=${encodeURIComponent(citaGuardada.cedula || '')}&codigo=${encodeURIComponent(citaGuardada.codigo || codigo || '')}#consultar`;
    const textoRecetaWa = mensajeRecetaParaWhatsapp(citaGuardada, urlRecetaPaciente);
    const waLinkReceta = urlWhatsAppPaciente(citaGuardada, textoRecetaWa);

    msgBox.className = 'alert-ok';
    msgBox.textContent = 'Estado y receta guardados correctamente en SQLite.';
    msgBox.style.display = 'block';

    envioBox.innerHTML = `
      <div style="font-weight:700; margin-bottom:0.35rem;">Enviar receta al paciente por WhatsApp:</div>
      <div style="font-size:0.82rem; color:#14532d; word-break:break-all; margin-bottom:0.65rem;">
        Enlace directo de receta: <strong>${escapeHtml(urlRecetaPaciente)}</strong>
      </div>
      <div style="display:flex; gap:0.55rem; flex-wrap:wrap; align-items:center;">
        ${waLinkReceta
          ? `<a class="btn-whatsapp-sm" href="${waLinkReceta}" target="_blank" rel="noopener noreferrer">Enviar Receta por WhatsApp</a>`
          : `<span style="color:#b91c1c; font-weight:600;">Teléfono del paciente no registrado</span>`
        }
        <button type="button" class="btn-outline" style="padding:0.35rem 0.7rem; font-size:0.78rem;" data-url="${encodeURIComponent(urlRecetaPaciente)}" onclick="copiarTextoLimpio(decodeURIComponent(this.dataset.url), this, 'Copiar Enlace Receta')">Copiar Enlace Receta</button>
      </div>
    `;
    envioBox.style.display = 'block';

    await cargarPanelDueno();
  }

  async function respaldarBaseDatos() {
    const msgBox = document.getElementById('msgRespaldo');
    msgBox.style.display = 'none';
    const res = await fetch('/api/admin/respaldar', {
      method: 'POST',
      headers: { 'Authorization': `Bearer ${tokenDueno}` }
    });
    const out = await res.json();
    if (res.ok && out.ok) {
      msgBox.className = 'alert-ok';
      msgBox.textContent = `Respaldo SQLite creado en servidor: ${out.archivo}`;
      msgBox.style.display = 'block';
    } else {
      msgBox.className = 'alert-err';
      msgBox.textContent = out.error || 'No se pudo generar el respaldo.';
      msgBox.style.display = 'block';
    }
  }

  document.addEventListener('visibilitychange', () => {
    if (document.hidden) {
      bloquearPestanaCaja();
    } else if (tokenDueno) {
      cargarPanelDueno();
    }
  });

  window.addEventListener('blur', () => {
    bloquearPestanaCaja();
  });

  document.getElementById('regFecha').value = obtenerFechaHoyLocal();
  actualizarChipsSemana();
  toggleCamposHora('regSem');
  toggleCamposHora('regFecha');
  renderCalendarioDueno();
  if (tokenDueno) {
    mostrarPanelDueno();
    cargarPanelDueno();
  }
</script>
</body>
</html>
"""


class ConsultorioHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        return

    def _set_common_headers(self, content_type: str, length: int):
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(length))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "SAMEORIGIN")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")

    def _send_json(self, payload: dict, status: int = 200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self._set_common_headers("application/json; charset=utf-8", len(body))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_str: str, status: int = 200):
        body = html_str.encode("utf-8")
        self.send_response(status)
        self._set_common_headers("text/html; charset=utf-8", len(body))
        self.end_headers()
        self.wfile.write(body)

    def _read_json_body(self) -> dict:
        raw_len = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_len)
        except ValueError:
            raise ValueError("Content-Length inválido")
        if length <= 0:
            return {}
        if length > MAX_BODY_BYTES:
            raise ValueError("Cuerpo de petición demasiado grande")
        raw_bytes = self.rfile.read(length)
        data = json.loads(raw_bytes.decode("utf-8"))
        return data if isinstance(data, dict) else {}

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        qs = urllib.parse.parse_qs(parsed.query)

        if path in ("/", "/index.html"):
            self._send_html(HTML_PAGE)
            return

        if path in ("/portal-privado", "/dueno", "/admin"):
            self._send_html(DUENO_HTML_PAGE)
            return

        if path == "/api/datos":
            self._send_json({
                "consultorio": MI_CONSULTORIO,
                "datos_pago": DATOS_PAGO,
                "servicios": _obtener_servicios(solo_activos=True),
                "horarios": HORARIOS_DISPONIBLES,
            })
            return

        if path == "/api/disponibilidad":
            fecha = qs.get("fecha", [""])[0].strip()
            excluir = _sanitizar_slug(qs.get("excluir", [""])[0])
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
                self._send_json({
                    "fecha": fecha,
                    "ocupados": [],
                    "disponibles": [],
                    "regla": None,
                })
                return

            regla = _obtener_regla_para_fecha(fecha)
            if regla["modo"] == "cerrado":
                disponibles = []
            else:
                disponibles = _generar_slots_regla(
                    regla["modo"],
                    regla["hora_inicio"],
                    regla["hora_fin"],
                    regla.get("intervalo_minutos", 30),
                )
            ocupados = sorted(_horarios_ocupados_en_fecha(fecha, excluir_codigo=excluir))
            self._send_json({
                "fecha": fecha,
                "ocupados": ocupados,
                "disponibles": disponibles,
                "regla": regla,
            })
            return

        if path == "/api/mi-cita":
            cedula = qs.get("cedula", [""])[0].strip()
            codigo = qs.get("codigo", [""])[0].strip().upper()
            if not _es_cedula_valida(cedula):
                self._send_json(
                    {"error": "El campo C.I. debe tener exactamente 10 dígitos numéricos."},
                    status=400,
                )
                return

            with _get_conn() as conn:
                if codigo:
                    rows = conn.execute(
                        """
                        SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                               servicio_nombre, modalidad, fecha, hora, metodo_pago,
                               referencia_pago, precio, estado, indicaciones,
                               confirmacion_enviada, recordatorio_24h_enviado,
                               receta_vista, receta_vista_en
                        FROM citas
                        WHERE cedula = ? AND UPPER(codigo) = ?
                        ORDER BY fecha DESC, hora DESC, id DESC
                        """,
                        (cedula, codigo),
                    ).fetchall()
                else:
                    rows = conn.execute(
                        """
                        SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                               servicio_nombre, modalidad, fecha, hora, metodo_pago,
                               referencia_pago, precio, estado, indicaciones,
                               confirmacion_enviada, recordatorio_24h_enviado,
                               receta_vista, receta_vista_en
                        FROM citas
                        WHERE cedula = ?
                        ORDER BY fecha DESC, hora DESC, id DESC
                        """,
                        (cedula,),
                    ).fetchall()

            if not rows:
                self._send_json(
                    {"error": "No se encontraron citas ni recetas registradas con esa C.I."},
                    status=404,
                )
                return

            citas_enriquecidas = [_enriquecer_cita(dict(r)) for r in rows]
            self._send_json({
                "cita": citas_enriquecidas[0],
                "citas": citas_enriquecidas,
            })
            return

        if path == "/api/validar-sala":
            codigo = qs.get("codigo", [""])[0].strip().upper()
            if not codigo:
                self._send_json({"valida": False, "error": "Ingresa un código de turno."}, status=400)
                return
            with _get_conn() as conn:
                row = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, servicio_nombre, modalidad, fecha, hora, estado
                    FROM citas WHERE UPPER(codigo) = ?
                    """,
                    (codigo,),
                ).fetchone()
            if not row:
                self._send_json({"valida": False, "error": "No existe una cita con ese código."}, status=404)
                return
            if row["estado"] == "Cancelada":
                self._send_json({"valida": False, "error": "Ese turno fue cancelado."}, status=400)
                return
            self._send_json({
                "valida": True,
                "cita": {
                    "numero_turno": int(row["numero_turno"] or 1),
                    "codigo": row["codigo"],
                    "servicio_nombre": row["servicio_nombre"],
                    "modalidad": row["modalidad"],
                    "fecha": row["fecha"],
                    "hora": row["hora"],
                    "estado": row["estado"],
                },
            })
            return

        if path == "/api/admin/citas":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return
            _procesar_recordatorios_24h()
            with _get_conn() as conn:
                rows = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas ORDER BY fecha DESC, numero_turno DESC, id DESC
                    """
                ).fetchall()
            self._send_json({
                "citas": [_enriquecer_cita(dict(r)) for r in rows],
                "servicios": _obtener_servicios(solo_activos=False),
            })
            return

        if path == "/api/admin/horarios":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return
            self._send_json(_obtener_todas_reglas())
            return

        self._send_json({"error": "Ruta no encontrada"}, status=404)

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        try:
            data = self._read_json_body()
        except (json.JSONDecodeError, UnicodeDecodeError, ValueError) as exc:
            self._send_json({"error": str(exc) or "JSON inválido"}, status=400)
            return

        if path == "/api/agendar":
            try:
                servicio_id = int(data.get("servicio_id", 1))
            except (TypeError, ValueError):
                self._send_json({"error": "Servicio no válido."}, status=400)
                return

            nombres = " ".join(str(data.get("nombres", "")).split())
            apellidos = " ".join(str(data.get("apellidos", "")).split())
            paciente_raw = " ".join(str(data.get("paciente", "")).split())
            if not nombres and not apellidos and paciente_raw:
                partes = paciente_raw.split(" ", 1)
                nombres = partes[0]
                apellidos = partes[1] if len(partes) > 1 else ""
            paciente = f"{nombres} {apellidos}".strip()

            cedula = str(data.get("cedula", "")).strip()
            whatsapp = str(data.get("whatsapp", "")).strip()
            fecha = str(data.get("fecha", "")).strip()
            hora = str(data.get("hora", "")).strip()
            metodo_pago = str(data.get("metodo_pago", "Deuna! / Billetera Móvil")).strip()
            referencia_pago = " ".join(str(data.get("referencia_pago", "")).split())[:40]
            hoy_str = datetime.now().strftime("%Y-%m-%d")

            if len(nombres) < 2:
                self._send_json({"error": "Por favor ingresa los nombres del paciente."}, status=400)
                return
            if len(apellidos) < 2:
                self._send_json({"error": "Por favor ingresa los apellidos del paciente."}, status=400)
                return
            if not _es_cedula_valida(cedula):
                self._send_json(
                    {"error": "El campo C.I. debe tener exactamente 10 dígitos numéricos."},
                    status=400,
                )
                return
            if not _es_celular_valido(whatsapp):
                self._send_json(
                    {"error": "El campo Tel. debe empezar con 09 y tener 10 dígitos numéricos."},
                    status=400,
                )
                return
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha):
                self._send_json({"error": "Selecciona una fecha válida."}, status=400)
                return
            if fecha < hoy_str:
                self._send_json(
                    {"error": "No puedes agendar una cita en una fecha que ya pasó."},
                    status=400,
                )
                return
            if not _es_hora_hhmm(hora):
                self._send_json({"error": "Selecciona un horario válido."}, status=400)
                return

            regla = _obtener_regla_para_fecha(fecha)
            if regla["modo"] == "cerrado":
                detalle = f" ({regla['motivo']})" if regla.get("motivo") else ""
                self._send_json(
                    {"error": f"No hay atención en la fecha {fecha}{detalle}."},
                    status=400,
                )
                return
            if not _hora_permitida_por_regla(
                hora,
                regla["modo"],
                regla["hora_inicio"],
                regla["hora_fin"],
                regla.get("intervalo_minutos", 30),
            ):
                self._send_json(
                    {"error": f"El horario {hora} no está habilitado para el {fecha} ({regla['descripcion']})."},
                    status=400,
                )
                return

            if _es_fecha_hora_pasada(fecha, hora):
                self._send_json(
                    {"error": "Ese horario ya pasó el día de hoy. Elige una hora posterior."},
                    status=400,
                )
                return

            servicio = _obtener_servicio_por_id(servicio_id)
            if not servicio or int(servicio.get("activo", 0)) != 1:
                self._send_json({"error": "El servicio seleccionado no está disponible."}, status=400)
                return

            codigo = f"SV-{datetime.now().year}-{random.randint(1000, 9999)}"
            creado_en = datetime.now().isoformat()
            indicaciones_iniciales = "Pendiente de evaluación médica en consulta."

            try:
                with _get_conn() as conn:
                    ocupado = conn.execute(
                        "SELECT 1 FROM citas WHERE fecha = ? AND hora = ? AND estado != 'Cancelada'",
                        (fecha, hora),
                    ).fetchone()
                    if ocupado:
                        self._send_json(
                            {"error": "Ese horario ya fue reservado. Elige otra hora."},
                            status=409,
                        )
                        return

                    duplicado_paciente = conn.execute(
                        "SELECT 1 FROM citas WHERE cedula = ? AND fecha = ? AND hora = ? AND estado != 'Cancelada'",
                        (cedula, fecha, hora),
                    ).fetchone()
                    if duplicado_paciente:
                        self._send_json(
                            {"error": "Ya tienes una cita activa registrada en esa fecha y hora."},
                            status=409,
                        )
                        return

                    numero_turno = _siguiente_turno_diario(conn, fecha)

                    conn.execute(
                        """
                        INSERT INTO citas (
                            numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                            servicio_nombre, modalidad, fecha, hora, metodo_pago,
                            referencia_pago, precio, estado, indicaciones, creado_en,
                            confirmacion_enviada, recordatorio_24h_enviado,
                            receta_vista, receta_vista_en
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Confirmada', ?, ?, 0, 0, 0, '')
                        """,
                        (
                            numero_turno,
                            codigo,
                            paciente,
                            cedula,
                            whatsapp,
                            servicio["id"],
                            servicio["titulo"],
                            servicio["modalidad"],
                            fecha,
                            hora,
                            metodo_pago,
                            referencia_pago,
                            servicio["precio"],
                            indicaciones_iniciales,
                            creado_en,
                        ),
                    )
                    conn.commit()
            except sqlite3.IntegrityError:
                self._send_json(
                    {"error": "Ese horario o turno ya fue reservado. Actualiza e intenta con otra hora."},
                    status=409,
                )
                return

            threading.Thread(target=_procesar_confirmacion_automatica, args=(codigo,), daemon=True).start()

            self._send_json({
                "ok": True,
                "cita": {
                    "numero_turno": numero_turno,
                    "turno_etiqueta": f"Turno #{numero_turno}",
                    "codigo": codigo,
                    "nombres": nombres,
                    "apellidos": apellidos,
                    "paciente": paciente,
                    "cedula": cedula,
                    "whatsapp": whatsapp,
                    "servicio_id": servicio["id"],
                    "servicio_nombre": servicio["titulo"],
                    "modalidad": servicio["modalidad"],
                    "fecha": fecha,
                    "hora": hora,
                    "metodo_pago": metodo_pago,
                    "referencia_pago": referencia_pago,
                    "precio": servicio["precio"],
                    "estado": "Confirmada",
                },
            })
            return

        if path == "/api/mi-cita/marcar-vista":
            cedula = str(data.get("cedula", "")).strip()
            codigo = str(data.get("codigo", "")).strip().upper()
            if not _es_cedula_valida(cedula) or not codigo:
                self._send_json({"error": "C.I. o código de cita no válido."}, status=400)
                return

            ahora_legible = datetime.now().strftime("%Y-%m-%d %H:%M")
            with _get_conn() as conn:
                row = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas
                    WHERE cedula = ? AND UPPER(codigo) = ?
                    """,
                    (cedula, codigo),
                ).fetchone()
                if not row:
                    self._send_json({"error": "No se encontró el comprobante de receta."}, status=404)
                    return

                vista_actual = int(row["receta_vista"] or 0)
                vista_en_actual = str(row["receta_vista_en"] or "")
                if vista_actual == 0:
                    conn.execute(
                        "UPDATE citas SET receta_vista = 1, receta_vista_en = ? WHERE UPPER(codigo) = ?",
                        (ahora_legible, codigo),
                    )
                    conn.commit()
                    vista_actual = 1
                    vista_en_actual = ahora_legible

                cita_dict = dict(row)
                cita_dict["receta_vista"] = vista_actual
                cita_dict["receta_vista_en"] = vista_en_actual

            self._send_json({"ok": True, "cita": _enriquecer_cita(cita_dict)})
            return

        if path == "/api/mi-cita/cancelar":
            cedula = str(data.get("cedula", "")).strip()
            codigo = str(data.get("codigo", "")).strip().upper()
            if not _es_cedula_valida(cedula) or not codigo:
                self._send_json({"error": "C.I. o código de turno no válido."}, status=400)
                return

            with _get_conn() as conn:
                row = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas
                    WHERE cedula = ? AND UPPER(codigo) = ?
                    """,
                    (cedula, codigo),
                ).fetchone()
                if not row:
                    self._send_json(
                        {"error": "No se encontró una cita con esa C.I. y código."},
                        status=404,
                    )
                    return
                if row["estado"] != "Confirmada":
                    self._send_json(
                        {"error": f"No se puede cancelar una cita en estado '{row['estado']}'."},
                        status=400,
                    )
                    return

                permitido, motivo_bloqueo = _puede_cancelar_paciente(row["fecha"], row["hora"])
                if not permitido:
                    self._send_json({"error": motivo_bloqueo}, status=400)
                    return

                conn.execute(
                    "UPDATE citas SET estado = 'Cancelada' WHERE UPPER(codigo) = ?",
                    (codigo,),
                )
                conn.commit()

                actualizada = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas WHERE UPPER(codigo) = ?
                    """,
                    (codigo,),
                ).fetchone()

            self._send_json({"ok": True, "cita": _enriquecer_cita(dict(actualizada))})
            return

        if path == "/api/mi-cita/reprogramar":
            cedula = str(data.get("cedula", "")).strip()
            codigo = str(data.get("codigo", "")).strip().upper()
            nueva_fecha = str(data.get("fecha", "")).strip()
            nueva_hora = str(data.get("hora", "")).strip()
            hoy_str = datetime.now().strftime("%Y-%m-%d")

            if not _es_cedula_valida(cedula) or not codigo:
                self._send_json({"error": "C.I. o código de turno no válido."}, status=400)
                return
            if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", nueva_fecha) or not _es_hora_hhmm(nueva_hora):
                self._send_json({"error": "Selecciona una nueva fecha y hora válida."}, status=400)
                return
            if nueva_fecha < hoy_str or _es_fecha_hora_pasada(nueva_fecha, nueva_hora):
                self._send_json({"error": "No puedes reprogramar a una fecha u hora pasada."}, status=400)
                return

            regla = _obtener_regla_para_fecha(nueva_fecha)
            if regla["modo"] == "cerrado":
                self._send_json({"error": f"No hay atención en la fecha {nueva_fecha}."}, status=400)
                return
            if not _hora_permitida_por_regla(
                nueva_hora,
                regla["modo"],
                regla["hora_inicio"],
                regla["hora_fin"],
                regla.get("intervalo_minutos", 30),
            ):
                self._send_json(
                    {"error": f"El horario {nueva_hora} no está disponible para el {nueva_fecha}."},
                    status=400,
                )
                return

            horas_nueva = _horas_restantes_cita(nueva_fecha, nueva_hora)
            if horas_nueva is None or horas_nueva < HORAS_MINIMAS_CANCELACION:
                self._send_json(
                    {"error": f"El nuevo horario debe tener al menos {HORAS_MINIMAS_CANCELACION} horas de anticipación."},
                    status=400,
                )
                return

            with _get_conn() as conn:
                row = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas
                    WHERE cedula = ? AND UPPER(codigo) = ?
                    """,
                    (cedula, codigo),
                ).fetchone()
                if not row:
                    self._send_json({"error": "No se encontró la cita."}, status=404)
                    return
                if row["estado"] != "Confirmada":
                    self._send_json({"error": "Solo se pueden reprogramar citas confirmadas."}, status=400)
                    return

                permitido, motivo_bloqueo = _puede_cancelar_paciente(row["fecha"], row["hora"])
                if not permitido:
                    self._send_json({"error": motivo_bloqueo}, status=400)
                    return

                ocupado = conn.execute(
                    """
                    SELECT 1 FROM citas
                    WHERE fecha = ? AND hora = ? AND estado != 'Cancelada' AND UPPER(codigo) != ?
                    """,
                    (nueva_fecha, nueva_hora, codigo),
                ).fetchone()
                if ocupado:
                    self._send_json({"error": "Ese nuevo horario ya está ocupado."}, status=409)
                    return

                nuevo_turno_dia = _siguiente_turno_diario(conn, nueva_fecha)

                conn.execute(
                    """
                    UPDATE citas
                    SET fecha = ?, hora = ?, numero_turno = ?,
                        confirmacion_enviada = 0, recordatorio_24h_enviado = 0
                    WHERE UPPER(codigo) = ?
                    """,
                    (nueva_fecha, nueva_hora, nuevo_turno_dia, codigo),
                )
                conn.commit()

                actualizada = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas WHERE UPPER(codigo) = ?
                    """,
                    (codigo,),
                ).fetchone()

            threading.Thread(target=_procesar_confirmacion_automatica, args=(codigo,), daemon=True).start()

            self._send_json({"ok": True, "cita": _enriquecer_cita(dict(actualizada))})
            return

        if path == "/api/login":
            usuario = str(data.get("usuario", "")).strip()
            password = str(data.get("password", ""))
            if usuario == ADMIN_USER and _hash_pass(password) == ADMIN_PASS_HASH:
                token = _crear_sesion_admin(usuario)
                self._send_json({"token": token, "usuario": usuario})
                return
            self._send_json({"error": "Credenciales inválidas"}, status=401)
            return

        if path == "/api/admin/actualizar-cita":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return
            codigo = str(data.get("codigo", "")).strip().upper()
            estado = str(data.get("estado", "Confirmada")).strip()
            indicaciones = str(data.get("indicaciones", "")).strip()

            if estado not in ESTADOS_VALIDOS:
                self._send_json({"error": "Estado no válido"}, status=400)
                return

            with _get_conn() as conn:
                prev_row = conn.execute(
                    "SELECT estado, indicaciones FROM citas WHERE UPPER(codigo) = ?",
                    (codigo,),
                ).fetchone()
                if not prev_row:
                    self._send_json({"error": "Cita no encontrada"}, status=404)
                    return

                estado_anterior = prev_row["estado"]
                indicaciones_anteriores = (prev_row["indicaciones"] or "").strip()

                conn.execute(
                    "UPDATE citas SET estado = ?, indicaciones = ? WHERE UPPER(codigo) = ?",
                    (estado, indicaciones, codigo),
                )
                conn.commit()

                actualizada = conn.execute(
                    """
                    SELECT numero_turno, codigo, paciente, cedula, whatsapp, servicio_id,
                           servicio_nombre, modalidad, fecha, hora, metodo_pago,
                           referencia_pago, precio, estado, indicaciones,
                           confirmacion_enviada, recordatorio_24h_enviado,
                           receta_vista, receta_vista_en
                    FROM citas WHERE UPPER(codigo) = ?
                    """,
                    (codigo,),
                ).fetchone()

            cita_dict = dict(actualizada)
            host_header = self.headers.get("Host", "")
            url_receta = _construir_url_receta_paciente(
                cita_dict["codigo"], cita_dict["cedula"], host_header=host_header
            )
            receta_nueva_o_actualizada = (
                estado == "Atendida"
                and (estado_anterior != "Atendida" or indicaciones != indicaciones_anteriores)
            )
            if receta_nueva_o_actualizada:
                threading.Thread(
                    target=_procesar_receta_emitida_whatsapp,
                    args=(cita_dict["codigo"], url_receta),
                    daemon=True,
                ).start()

            self._send_json({
                "ok": True,
                "cita": _enriquecer_cita(cita_dict),
                "url_receta": url_receta,
                "receta_notificada": receta_nueva_o_actualizada,
            })
            return

        if path == "/api/admin/marcar-confirmacion":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return
            codigo = str(data.get("codigo", "")).strip().upper()
            if not codigo:
                self._send_json({"error": "Código no válido"}, status=400)
                return
            with _get_conn() as conn:
                conn.execute(
                    "UPDATE citas SET confirmacion_enviada = 1 WHERE UPPER(codigo) = ?",
                    (codigo,),
                )
                conn.commit()
            self._send_json({"ok": True, "codigo": codigo})
            return

        if path == "/api/admin/marcar-recordatorio":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return
            codigo = str(data.get("codigo", "")).strip().upper()
            if not codigo:
                self._send_json({"error": "Código no válido"}, status=400)
                return
            with _get_conn() as conn:
                conn.execute(
                    "UPDATE citas SET recordatorio_24h_enviado = 1 WHERE UPPER(codigo) = ?",
                    (codigo,),
                )
                conn.commit()
            self._send_json({"ok": True, "codigo": codigo})
            return

        if path == "/api/admin/servicios":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return

            titulo = " ".join(str(data.get("titulo", "")).split())
            duracion = " ".join(str(data.get("duracion", "30 min")).split()) or "30 min"
            modalidad = " ".join(str(data.get("modalidad", "Presencial")).split()) or "Presencial"
            descripcion = " ".join(str(data.get("descripcion", "")).split())
            activo = 1 if int(data.get("activo", 1)) == 1 else 0

            try:
                precio = round(float(data.get("precio", 0)), 2)
            except (TypeError, ValueError):
                self._send_json({"error": "Precio no válido."}, status=400)
                return

            if len(titulo) < 3:
                self._send_json({"error": "El nombre del servicio debe tener al menos 3 caracteres."}, status=400)
                return
            if precio < 0:
                self._send_json({"error": "El precio no puede ser negativo."}, status=400)
                return
            if not descripcion:
                descripcion = "Atención médica personalizada en Consultorio Integral SaludVida Chone."

            incluye_raw = data.get("incluye", [])
            if isinstance(incluye_raw, str):
                incluye = [x.strip() for x in re.split(r"[\r\n,]+", incluye_raw) if x.strip()]
            elif isinstance(incluye_raw, list):
                incluye = [str(x).strip() for x in incluye_raw if str(x).strip()]
            else:
                incluye = []
            if not incluye:
                incluye = ["Evaluación clínica", "Receta digital"]

            srv_id_raw = data.get("id")
            with _get_conn() as conn:
                if srv_id_raw not in (None, ""):
                    try:
                        srv_id = int(srv_id_raw)
                    except (TypeError, ValueError):
                        self._send_json({"error": "ID de servicio no válido."}, status=400)
                        return
                    existe = conn.execute("SELECT 1 FROM servicios WHERE id = ?", (srv_id,)).fetchone()
                    if not existe:
                        self._send_json({"error": "Servicio no encontrado."}, status=404)
                        return
                    conn.execute(
                        """
                        UPDATE servicios
                        SET titulo = ?, duracion = ?, modalidad = ?, precio = ?,
                            descripcion = ?, incluye_json = ?, activo = ?
                        WHERE id = ?
                        """,
                        (
                            titulo,
                            duracion,
                            modalidad,
                            precio,
                            descripcion,
                            json.dumps(incluye, ensure_ascii=False),
                            activo,
                            srv_id,
                        ),
                    )
                else:
                    cur = conn.execute(
                        """
                        INSERT INTO servicios (titulo, duracion, modalidad, precio, descripcion, incluye_json, activo)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            titulo,
                            duracion,
                            modalidad,
                            precio,
                            descripcion,
                            json.dumps(incluye, ensure_ascii=False),
                            activo,
                        ),
                    )
                    srv_id = cur.lastrowid
                conn.commit()

            self._send_json({
                "ok": True,
                "servicio": _obtener_servicio_por_id(int(srv_id)),
                "servicios": _obtener_servicios(solo_activos=False),
            })
            return

        if path == "/api/admin/horarios":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return

            accion = str(data.get("accion", "")).strip().lower()
            tipo = str(data.get("tipo", "")).strip().lower()

            if accion == "eliminar_fecha":
                fecha_del = str(data.get("fecha", "")).strip()
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha_del):
                    self._send_json({"error": "Fecha no válida."}, status=400)
                    return
                with _get_conn() as conn:
                    conn.execute("DELETE FROM reglas_fecha WHERE fecha = ?", (fecha_del,))
                    conn.commit()
                out_reglas = _obtener_todas_reglas()
                out_reglas["ok"] = True
                self._send_json(out_reglas)
                return

            modo, ini, fin, motivo, intervalo = _normalizar_regla(
                str(data.get("modo", "rango")),
                str(data.get("hora_inicio", "08:00")),
                str(data.get("hora_fin", "17:00")),
                str(data.get("motivo", "")),
                data.get("intervalo_minutos", 30),
            )

            if tipo == "fechas_lote":
                fechas_raw = data.get("fechas", [])
                if not isinstance(fechas_raw, list) or not fechas_raw:
                    self._send_json({"error": "Selecciona al menos una fecha."}, status=400)
                    return
                fechas_limpias = []
                for f in fechas_raw:
                    f_str = str(f or "").strip()
                    if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", f_str):
                        self._send_json({"error": f"Fecha no válida: {f_str}"}, status=400)
                        return
                    if f_str not in fechas_limpias:
                        fechas_limpias.append(f_str)

                with _get_conn() as conn:
                    for f_str in fechas_limpias:
                        conn.execute(
                            """
                            INSERT INTO reglas_fecha (fecha, modo, hora_inicio, hora_fin, intervalo_minutos, motivo)
                            VALUES (?, ?, ?, ?, ?, ?)
                            ON CONFLICT(fecha) DO UPDATE SET
                                modo = excluded.modo,
                                hora_inicio = excluded.hora_inicio,
                                hora_fin = excluded.hora_fin,
                                intervalo_minutos = excluded.intervalo_minutos,
                                motivo = excluded.motivo
                            """,
                            (f_str, modo, ini, fin, intervalo, motivo),
                        )
                    conn.commit()
                out_reglas = _obtener_todas_reglas()
                out_reglas["ok"] = True
                self._send_json(out_reglas)
                return

            if tipo == "fecha" or data.get("fecha"):
                fecha_str = str(data.get("fecha", "")).strip()
                if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", fecha_str):
                    self._send_json({"error": "Selecciona una fecha válida (YYYY-MM-DD)."}, status=400)
                    return
                with _get_conn() as conn:
                    conn.execute(
                        """
                        INSERT INTO reglas_fecha (fecha, modo, hora_inicio, hora_fin, intervalo_minutos, motivo)
                        VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(fecha) DO UPDATE SET
                            modo = excluded.modo,
                            hora_inicio = excluded.hora_inicio,
                            hora_fin = excluded.hora_fin,
                            intervalo_minutos = excluded.intervalo_minutos,
                            motivo = excluded.motivo
                        """,
                        (fecha_str, modo, ini, fin, intervalo, motivo),
                    )
                    conn.commit()
                out_reglas = _obtener_todas_reglas()
                out_reglas["ok"] = True
                self._send_json(out_reglas)
                return

            dias_raw = data.get("dias_semana")
            if isinstance(dias_raw, list) and dias_raw:
                dias_validos = []
                for d in dias_raw:
                    try:
                        di = int(d)
                    except (TypeError, ValueError):
                        continue
                    if 0 <= di <= 6 and di not in dias_validos:
                        dias_validos.append(di)
                if not dias_validos:
                    self._send_json({"error": "Selecciona al menos un día válido (0=Lunes .. 6=Domingo)."}, status=400)
                    return
                with _get_conn() as conn:
                    for di in dias_validos:
                        conn.execute(
                            """
                            INSERT INTO reglas_semana (dia_semana, modo, hora_inicio, hora_fin, intervalo_minutos, motivo)
                            VALUES (?, ?, ?, ?, ?, ?)
                            ON CONFLICT(dia_semana) DO UPDATE SET
                                modo = excluded.modo,
                                hora_inicio = excluded.hora_inicio,
                                hora_fin = excluded.hora_fin,
                                intervalo_minutos = excluded.intervalo_minutos,
                                motivo = excluded.motivo
                            """,
                            (di, modo, ini, fin, intervalo, motivo),
                        )
                    conn.commit()
                out_reglas = _obtener_todas_reglas()
                out_reglas["ok"] = True
                self._send_json(out_reglas)
                return

            try:
                dia_idx = int(data.get("dia_semana", 0))
            except (TypeError, ValueError):
                self._send_json({"error": "Día de semana no válido."}, status=400)
                return
            if not (0 <= dia_idx <= 6):
                self._send_json({"error": "El día de semana debe estar entre 0 y 6."}, status=400)
                return

            with _get_conn() as conn:
                conn.execute(
                    """
                    INSERT INTO reglas_semana (dia_semana, modo, hora_inicio, hora_fin, intervalo_minutos, motivo)
                    VALUES (?, ?, ?, ?, ?, ?)
                    ON CONFLICT(dia_semana) DO UPDATE SET
                        modo = excluded.modo,
                        hora_inicio = excluded.hora_inicio,
                        hora_fin = excluded.hora_fin,
                        intervalo_minutos = excluded.intervalo_minutos,
                        motivo = excluded.motivo
                    """,
                    (dia_idx, modo, ini, fin, intervalo, motivo),
                )
                conn.commit()

            out_reglas = _obtener_todas_reglas()
            out_reglas["ok"] = True
            self._send_json(out_reglas)
            return

        if path == "/api/admin/respaldar":
            if not _verificar_token(self.headers):
                self._send_json({"error": "No autorizado"}, status=401)
                return
            archivo = crear_respaldo_db()
            self._send_json({"ok": True, "archivo": archivo, "carpeta": BACKUP_DIR})
            return

        self._send_json({"error": "Ruta no encontrada"}, status=404)


def run(port: int = 8080, host: str = "0.0.0.0"):
    init_db()
    iniciar_automatizacion_mensajes()
    server = HTTPServer((host, port), ConsultorioHandler)
    print(f"Consultorio Integral SaludVida Chone corriendo en http://localhost:{port}")
    print(f"Portal Privado (Dueño): http://localhost:{port}/portal-privado")
    print(f"Base de datos SQLite local: {os.path.abspath(DB_PATH)}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nServidor detenido.")
    finally:
        server.server_close()


if __name__ == "__main__":
    puerto = int(os.environ.get("PORT", 8080))
    host_bind = os.environ.get("HOST", "0.0.0.0")
    run(port=puerto, host=host_bind)
