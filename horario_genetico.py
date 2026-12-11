# -*- coding: utf-8 -*-
"""
GenHorario: generador de horarios académicos con algoritmo genético.
Escuela de Ingeniería de Sistemas y Computación (USAT).

Cada gen es un bloque de clase de un curso en una sección: (día, hora, ambiente).
Aptitud: f(x) = -(conflictos duros × 1000 + Σ penalizaciones blandas × peso). Lo ideal es 0.

Uso:
  python horario_genetico.py                 interfaz gráfica
  python horario_genetico.py --consola       menú en consola
  python horario_genetico.py --auto          genera y muestra el horario
  python horario_genetico.py --log           igual, mostrando cada generación
  python horario_genetico.py --experimentos  experimentos de parámetros
"""

import copy
import csv
import json
import math
import os
import random
import sys
import time

# ===== 1. CONFIGURACIÓN GENERAL =====
DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado"]
DC = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb"]
H0 = 7            # primera hora: 7:00
NS = 15           # franjas de 1 hora: 7:00 ... 21:00 (termina 22:00)
SL = 6 * NS       # total de franjas en la semana
PESO_DURA = 1000
ROM = ["", "I", "II", "III", "IV", "V", "VI", "VII", "VIII", "IX", "X"]
CORTE_TURNO = 13  # mañana 7–13, tarde 13–22

PARAMETROS_AG = {
    "poblacion": 80,
    "generaciones": 500,
    "paciencia": 100,         # early stopping: generaciones sin mejora
    "tipo_cruce": "un_punto", # "un_punto", "dos_puntos" o "uniforme"
    "prob_cruce": 0.85,
    "prob_mutacion": 0.05,    # por gen
    "elitismo": 2,
    "torneo": 3,
    "semilla": None,          # un número = resultados repetibles
    "log": False,
}

CARPETA = os.path.dirname(os.path.abspath(__file__))
ARCHIVO_CONDICIONES = os.path.join(CARPETA, "condiciones_extra.json")

os.system("")  # activa los códigos ANSI en Windows 10+
USAR_COLOR = sys.stdout.isatty()


def c(texto, cod):
    return f"\033[{cod}m{texto}\033[0m" if USAR_COLOR else str(texto)


AZUL, MORADO, VERDE, AMARILLO, ROJO, GRIS, NEGRITA = "94", "95", "92", "93", "91", "90", "1"


# ===== 2. DATOS =====
def disponibilidad(rangos):
    """rangos = [(lista_de_dias, hora_inicio, hora_fin), ...] -> lista de 90 valores 0/1"""
    a = [0] * SL
    for dias, x, y in rangos:
        for d in dias:
            for h in range(x, y):
                a[d * NS + h - H0] = 1
    return a


def bloquear(a, dias, x, y):
    """Quita disponibilidad (franja formativa, cargo, día libre...)."""
    for d in dias:
        for h in range(x, y):
            a[d * NS + h - H0] = 0
    return a


TODOS = [0, 1, 2, 3, 4, 5]
LUN_VIE = [0, 1, 2, 3, 4]
LETRAS = "ABCDEFGH"


def disp_tc():
    return bloquear(disponibilidad([(TODOS, 7, 17)]), [3], 10, 12)


# La disponibilidad de los docentes es de ejemplo: reemplázala por la real.
DOCENTES = [
    {"id": "D1", "nombre": "Guzmán Valle, César Augusto", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([(LUN_VIE, 14, 22)])},
    {"id": "D2", "nombre": "Cachay Maco, Junior Eugenio", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([([0, 2, 4], 14, 22), ([5], 8, 13)])},
    {"id": "D3", "nombre": "Pérez Guevara, Luis Enrique", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D4", "nombre": "Villegas Cubas, Juan Elías", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D5", "nombre": "Torres Benavides, Juan Antonio", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D6", "nombre": "Reyes Burgos, Karla Cecilia", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D7", "nombre": "Mg. Rosa Delgado", "tipo": "TC", "max_dia": 8,
     "nota": "Director de escuela: solo mar, jue y vie",
     "disp": bloquear(disponibilidad([([1, 3, 4], 7, 17)]), [3], 10, 12)},
    # docentes creados de ejemplo para los ciclos VII, VIII y IX
    {"id": "D8", "nombre": "Ing. Carlos Mendoza Ruiz", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D9", "nombre": "Mg. Lucía Fernández Díaz", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D10", "nombre": "Dr. Jorge Salazar Paredes", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D11", "nombre": "Mg. Patricia Ramos Vega", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([([0, 2, 4, 5], 7, 13)])},
    {"id": "D12", "nombre": "Dra. Elena Quispe Torres", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D13", "nombre": "Lic. Miguel Rojas Cabrera", "tipo": "TC", "max_dia": 8,
     "nota": "Estudios generales (teología)", "disp": disponibilidad([(TODOS, 7, 17)])},
    {"id": "D14", "nombre": "Ing. Roberto Vásquez León", "tipo": "TC", "max_dia": 8,
     "nota": "Carga especial: no trabaja los lunes", "disp": bloquear(disp_tc(), [0], 7, 17)},
    {"id": "D15", "nombre": "Ing. Diana Ramos Chávez", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([(LUN_VIE, 15, 22)])},
    {"id": "D16", "nombre": "Ing. Andrés Gonzales Pérez", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([(LUN_VIE, 16, 22), ([5], 8, 13)])},
    {"id": "D17", "nombre": "Mg. Sandra Vílchez Montoya", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D18", "nombre": "Mg. Julia Torres Campos", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D19", "nombre": "Ing. Luis Paredes Huamán", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D20", "nombre": "Abog. Carmen Silva Núñez", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([([1, 3], 7, 13)])},
    {"id": "D21", "nombre": "Mg. Óscar Chávez Lozano", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
    {"id": "D22", "nombre": "Ing. Fernando Ruiz Castañeda", "tipo": "TP", "max_dia": 6,
     "nota": "Tiempo parcial", "disp": disponibilidad([(TODOS, 7, 13)])},
    {"id": "D23", "nombre": "Dr. Manuel Ortiz Becerra", "tipo": "TC", "max_dia": 8,
     "nota": "Franja formativa jueves 10–12", "disp": disp_tc()},
]


def seccion(letra, docente="", alumnos=30, fijo=None):
    """Una sección del curso. docente "" -> Docente por confirmar.
    fijo = (día, hora) del primer bloque, p. ej. (5, 8) = sábado 8:00 (horario que no se toca)."""
    return {"sec": letra, "docente": docente, "alumnos": alumnos, "fijo": list(fijo) if fijo else None}


def curso(id, codigo, sigla, nombre, ciclo, ht, hp, ambiente="lab", secciones=None,
          excepcion=False, bloques=""):
    """ht y hp = horas de teoría y práctica de la malla. El curso se dicta COMPLETO (ht + hp horas)
    a cada sección, sin separarlo. bloques = "" (automático) o una división como "2+2+2"."""
    return dict(id=id, codigo=codigo, sigla=sigla, nombre=nombre, ciclo=ciclo, ht=ht, hp=hp,
                ambiente=ambiente, secciones=secciones or [], excepcion=excepcion, bloques=bloques)


CURSOS = [
    curso("C1", "1206702C10IN", "DAE", "Desarrollo de Aplicaciones de Escritorio", 6, 2, 4, "lab",
          [seccion("A", "D1", 34), seccion("B", "D1", 32)]),
    curso("C2", "1206701C10IN", "DAW", "Desarrollo de Aplicaciones Web", 6, 2, 4, "lab",
          [seccion("A", "D2", 34), seccion("B", "D2", 32)]),
    curso("C3", "0006501000TE", "FYC", "Fe y Cultura", 6, 3, 0, "aula",
          [seccion("A", "D3", 35, fijo=(5, 8)), seccion("B", "D3", 33)],
          excepcion=True),
    curso("C4", "1206602000IN", "IA", "Inteligencia Artificial", 6, 3, 2, "lab",
          [seccion("A", "D4", 34), seccion("B", "D4", 32)]),
    curso("C5", "1206601000IN", "IO", "Investigación de Operaciones", 6, 1, 4, "lab",
          [seccion("A", "D5", 34), seccion("B", "D5", 32)]),
    curso("C6", "1206601C20IN", "SO", "Sistemas Operativos", 6, 1, 4, "lab",
          [seccion("A", "D6", 34), seccion("B", "D7", 32)]),

    # VII ciclo (impar: mañana)
    curso("C7", "1207701000IN", "DSI", "Desarrollo de Sistemas Inteligentes", 7, 0, 4, "lab",
          [seccion("A", "D8", 33), seccion("B", "D8", 31)]),
    curso("C8", "1207701C20IN", "FDR", "Fundamentos y Diseño de Redes de Datos", 7, 1, 4, "lab",
          [seccion("A", "D9", 33), seccion("B", "D9", 31)]),
    curso("C9", "1207702C10IN", "ICS", "Ingeniería y Calidad de Software", 7, 2, 4, "lab",
          [seccion("A", "D10", 33), seccion("B", "D10", 31)]),
    curso("C10", "1207701C30IN", "IN", "Inteligencia de Negocios", 7, 1, 4, "lab",
          [seccion("A", "D11", 33), seccion("B", "D11", 31)]),
    curso("C11", "1207601000IN", "IEI", "Investigación en Ingeniería", 7, 1, 4, "aula",
          [seccion("A", "D12", 33), seccion("B", "D12", 31)]),
    curso("C12", "0007501000TE", "MC", "Moral Católica", 7, 3, 0, "aula",
          [seccion("A", "D13", 33), seccion("B", "D13", 31)], excepcion=True),
    curso("C13", "1207701C10IN", "SD", "Sistemas Distribuidos", 7, 1, 4, "lab",
          [seccion("A", "D14", 33), seccion("B", "D14", 31)]),

    # VIII ciclo (par: tarde)
    curso("C14", "1208701C20IN", "CARD", "Configuración y Administración de Redes de Datos", 8, 3, 2, "lab",
          [seccion("A", "D15", 32), seccion("B", "D15", 30)]),
    curso("C15", "1208701C10IN", "DAM", "Desarrollo de Aplicaciones Móviles", 8, 2, 4, "lab",
          [seccion("A", "D16", 32), seccion("B", "D16", 30)]),
    curso("C16", "0008501000TE", "DSIG", "Doctrina Social de la Iglesia", 8, 3, 0, "aula",
          [seccion("A", "D13", 32), seccion("B", "D13", 30)], excepcion=True),
    curso("C17", "1208701C30IN", "GGTI", "Gobierno y Gestión de Tecnologías de Información", 8, 3, 2, "aula",
          [seccion("A", "D7", 32), seccion("B", "D18", 30)]),
    curso("C18", "1208701000IN", "MDBD", "Minería de Datos y Big Data", 8, 1, 4, "lab",
          [seccion("A", "D17", 32), seccion("B", "", 30)]),
    curso("C19", "1208601000IN", "PI", "Proyecto de Investigación", 8, 1, 4, "aula",
          [seccion("A", "D12", 32), seccion("B", "D12", 30)]),

    # IX ciclo (impar: mañana)
    curso("C20", "1209701C20IN", "CAS", "Configuración y Administración de Servidores", 9, 3, 2, "lab",
          [seccion("A", "D19", 30), seccion("B", "D19", 28)]),
    curso("C21", "1209601000IN", "DLLI", "Deontología y Legislación Laboral e Informática", 9, 1, 2, "aula",
          [seccion("A", "D20", 30), seccion("B", "D20", 28)]),
    curso("C22", "1209701C30IN", "GRSI", "Gestión de Riesgos y Seguridad de la Información", 9, 3, 2, "lab",
          [seccion("A", "D21", 30), seccion("B", "D21", 28)]),
    curso("C23", "1209702C30IN", "GSTI", "Gestión de Servicios de Tecnologías de Información", 9, 3, 2, "aula",
          [seccion("A", "D18", 30), seccion("B", "D18", 28)]),
    curso("C24", "1209703C30IN", "NEMD", "Negocios Electrónicos y Marketing Digital", 9, 3, 2, "lab",
          [seccion("A", "D22", 30), seccion("B", "D22", 28)]),
    curso("C25", "1209602000IN", "ST1", "Seminario de Tesis I", 9, 1, 4, "aula",
          [seccion("A", "D23", 30), seccion("B", "D23", 28)]),
]

AMBIENTES = [
    {"id": "L105", "nombre": "Lab. de Cómputo 105 (Ed. Ant.)", "tipo": "lab", "capacidad": 36},
    {"id": "L106", "nombre": "Lab. de Cómputo 106 (Ed. Ant.)", "tipo": "lab", "capacidad": 36},
    {"id": "L419", "nombre": "Lab. de Cómputo 419 (Ed. Ant.)", "tipo": "lab", "capacidad": 36},
    {"id": "LIS1", "nombre": "Lab. de Ingeniería de Software 1", "tipo": "lab", "capacidad": 36},
    {"id": "LIS2", "nombre": "Lab. de Ingeniería de Software 2", "tipo": "lab", "capacidad": 36},
    {"id": "A412", "nombre": "Aula 412 (Ed. Ant.)", "tipo": "aula", "capacidad": 36},
    {"id": "A413", "nombre": "Aula 413 (Ed. Ant.)", "tipo": "aula", "capacidad": 36},
    {"id": "A414", "nombre": "Aula 414 (Ed. Ant.)", "tipo": "aula", "capacidad": 36},
]

# Malla curricular: (ciclo, código, asignatura, créditos, HT, HP, área)
# área: G = Estudios Generales, E = Específicos, S = Especialidad
MALLA = [
    (1, "0001502000HU", "COMPRENSIÓN DE TEXTOS Y REDACCIÓN BÁSICA", 3, 1, 4, "G"),
    (1, "0001502000IN", "DESARROLLO DE COMPETENCIAS DIGITALES", 2, 1, 2, "G"),
    (1, "0001501000HU", "ESTRATEGIAS PARA EL APRENDIZAJE AUTÓNOMO", 3, 1, 4, "G"),
    (1, "1201601C20IN", "INTRODUCCIÓN A LA INGENIERÍA DE SISTEMAS Y COMPUTACIÓN", 3, 1, 4, "E"),
    (1, "0001501000IN", "MATEMÁTICA BÁSICA", 3, 1, 4, "G"),
    (1, "1201602000IN", "MATEMÁTICA DISCRETA", 4, 3, 2, "E"),
    (2, "1202603000IN", "CÁLCULO DE UNA VARIABLE", 4, 2, 4, "E"),
    (2, "0002501000HU", "COMPRENSIÓN Y REDACCIÓN DE TEXTOS ACADÉMICOS", 3, 1, 4, "G"),
    (2, "0002501000SA", "ECOLOGÍA Y DESARROLLO SOSTENIBLE", 3, 2, 2, "G"),
    (2, "1202601000EM", "ECONOMÍA Y REALIDAD NACIONAL", 3, 2, 2, "E"),
    (2, "1202602000IN", "FUNDAMENTOS DE PROGRAMACIÓN", 3, 1, 4, "E"),
    (2, "1202601000IN", "TEORÍA Y PROCESOS ORGANIZACIONALES", 3, 1, 4, "E"),
    (3, "1203701C10IN", "ANÁLISIS Y ESPECIFICACIÓN DE REQUISITOS", 3, 1, 4, "S"),
    (3, "1203603000IN", "CÁLCULO DE VARIAS VARIABLES", 4, 2, 4, "E"),
    (3, "1203601000EM", "CONTABILIDAD Y FINANZAS", 3, 1, 4, "E"),
    (3, "0003501000TE", "FILOSOFÍA", 3, 3, 0, "G"),
    (3, "1203602000IN", "FÍSICA DE LOS CUERPOS RÍGIDOS", 4, 3, 2, "E"),
    (3, "1203601000IN", "METODOLOGÍAS DE PROGRAMACIÓN", 3, 1, 4, "E"),
    (4, "0004501000TE", "ANTROPOLOGÍA FILOSÓFICA", 3, 3, 0, "G"),
    (4, "1204601C10IN", "BASE DE DATOS", 4, 3, 2, "E"),
    (4, "1204701C10IN", "DISEÑO DE SOFTWARE", 3, 1, 4, "S"),
    (4, "1204603000IN", "ECUACIONES DIFERENCIALES Y MÉTODOS NUMÉRICOS", 4, 2, 4, "E"),
    (4, "1204602000IN", "ELECTRICIDAD Y MAGNETISMO", 4, 3, 2, "E"),
    (4, "1204601000IN", "ESTRUCTURA DE DATOS Y ALGORITMOS", 3, 1, 4, "E"),
    (5, "1205701C20IN", "ADMINISTRACIÓN DE BASE DE DATOS", 3, 1, 4, "S"),
    (5, "1205601C20IN", "ARQUITECTURA Y ORGANIZACIÓN DE COMPUTADORAS", 4, 3, 2, "E"),
    (5, "1205701C10IN", "DISEÑO WEB", 3, 1, 4, "S"),
    (5, "1205601000IN", "ESTADÍSTICA Y PROBABILIDADES", 3, 1, 4, "E"),
    (5, "0005501000TE", "ÉTICA", 3, 3, 0, "G"),
    (5, "1205602000IN", "INGENIERÍA DE PROCESOS", 3, 2, 2, "E"),
    (5, "1205603000IN", "TEORÍA GENERAL DE SISTEMAS", 2, 1, 2, "E"),
    (6, "1206702C10IN", "DESARROLLO DE APLICACIONES DE ESCRITORIO", 4, 2, 4, "S"),
    (6, "1206701C10IN", "DESARROLLO DE APLICACIONES WEB", 4, 2, 4, "S"),
    (6, "0006501000TE", "FE Y CULTURA", 3, 3, 0, "G"),
    (6, "1206602000IN", "INTELIGENCIA ARTIFICIAL", 4, 3, 2, "E"),
    (6, "1206601000IN", "INVESTIGACIÓN DE OPERACIONES", 3, 1, 4, "E"),
    (6, "1206601C20IN", "SISTEMAS OPERATIVOS", 3, 1, 4, "E"),
    (7, "1207701000IN", "DESARROLLO DE SISTEMAS INTELIGENTES", 2, 0, 4, "S"),
    (7, "1207701C20IN", "FUNDAMENTOS Y DISEÑO DE REDES DE DATOS", 3, 1, 4, "S"),
    (7, "1207702C10IN", "INGENIERÍA Y CALIDAD DE SOFTWARE", 4, 2, 4, "S"),
    (7, "1207701C30IN", "INTELIGENCIA DE NEGOCIOS", 3, 1, 4, "S"),
    (7, "1207601000IN", "INVESTIGACIÓN EN INGENIERÍA", 3, 1, 4, "E"),
    (7, "0007501000TE", "MORAL CATÓLICA", 3, 3, 0, "G"),
    (7, "1207701C10IN", "SISTEMAS DISTRIBUIDOS", 3, 1, 4, "S"),
    (8, "1208701C20IN", "CONFIGURACIÓN Y ADMINISTRACIÓN DE REDES DE DATOS", 4, 3, 2, "S"),
    (8, "1208701C10IN", "DESARROLLO DE APLICACIONES MÓVILES", 4, 2, 4, "S"),
    (8, "0008501000TE", "DOCTRINA SOCIAL DE LA IGLESIA", 3, 3, 0, "G"),
    (8, "1208701C30IN", "GOBIERNO Y GESTIÓN DE TECNOLOGÍAS DE INFORMACIÓN", 4, 3, 2, "S"),
    (8, "1208701000IN", "MINERÍA DE DATOS Y BIG DATA", 3, 1, 4, "S"),
    (8, "1208601000IN", "PROYECTO DE INVESTIGACIÓN", 3, 1, 4, "E"),
    (9, "1209701C20IN", "CONFIGURACIÓN Y ADMINISTRACIÓN DE SERVIDORES", 4, 3, 2, "S"),
    (9, "1209601000IN", "DEONTOLOGÍA Y LEGISLACIÓN LABORAL E INFORMÁTICA", 2, 1, 2, "E"),
    (9, "1209701C30IN", "GESTIÓN DE RIESGOS Y SEGURIDAD DE LA INFORMACIÓN", 4, 3, 2, "S"),
    (9, "1209702C30IN", "GESTIÓN DE SERVICIOS DE TECNOLOGÍAS DE INFORMACIÓN", 4, 3, 2, "S"),
    (9, "1209703C30IN", "NEGOCIOS ELECTRÓNICOS Y MARKETING DIGITAL", 4, 3, 2, "S"),
    (9, "1209602000IN", "SEMINARIO DE TESIS I", 3, 1, 4, "E"),
    (10, "1210701C30IN", "AUDITORÍA DE SISTEMAS DE INFORMACIÓN", 4, 3, 2, "S"),
    (10, "1210703000IN", "DESARROLLO DE VIDEO JUEGOS (ELECTIVO)", 2, 0, 4, "S"),
    (10, "1210601C30IN", "EMPRENDIMIENTO DE BASE TECNOLÓGICA", 2, 0, 4, "E"),
    (10, "1210701000IN", "GESTIÓN DE PROYECTOS DE SISTEMAS DE INFORMACIÓN", 4, 2, 4, "S"),
    (10, "1210701C20IN", "SEGURIDAD INFORMÁTICA", 3, 1, 4, "S"),
    (10, "1210601000IN", "SEMINARIO DE TESIS II", 3, 1, 4, "E"),
    (10, "1210704000IN", "SISTEMAS ERP (ELECTIVO)", 2, 0, 4, "S"),
    (10, "1210702000IN", "TÓPICOS AVANZADOS EN DESARROLLO DE SOFTWARE", 3, 0, 6, "S"),
]

_MENORES = {"de", "del", "y", "e", "la", "las", "el", "los", "en", "a", "para"}
_TAL_CUAL = {"I", "II", "III", "ERP", "(ELECTIVO)"}


def nombre_malla(txt):
    """'DESARROLLO DE APLICACIONES WEB' -> 'Desarrollo de Aplicaciones Web'"""
    pal = []
    for i, p in enumerate(txt.split()):
        if p in _TAL_CUAL:
            pal.append(p.lower() if p == "(ELECTIVO)" else p)
        elif i > 0 and p.lower() in _MENORES:
            pal.append(p.lower())
        else:
            pal.append(p.capitalize())
    return " ".join(pal)


def sigla_auto(nombre):
    """'Desarrollo de Aplicaciones de Escritorio' -> 'DAE'"""
    pal = [p for p in nombre.replace("(", " ").split() if p.lower() not in _MENORES and p.lower() != "electivo"]
    return "".join(p[0] for p in pal)[:4].upper() or "CUR"


def nombre_docente(id_, corto=False):
    d = next((x for x in DOCENTES if x["id"] == id_), None)
    if not d:
        return "Docente por confirmar"
    return d["nombre"].split(",")[0] if corto else d["nombre"]


def secciones_de(ciclo):
    return sorted({sx["sec"] for cu in CURSOS if cu["ciclo"] == ciclo for sx in cu["secciones"]})


# Los cambios hechos en la interfaz se guardan en datos_escuela.json y reemplazan a los datos de arriba.
ARCHIVO_DATOS = os.path.join(CARPETA, "datos_escuela.json")
VERSION_DATOS = 2
DATOS_EJEMPLO = copy.deepcopy({"docentes": DOCENTES, "cursos": CURSOS, "ambientes": AMBIENTES})


def guardar_datos():
    with open(ARCHIVO_DATOS, "w", encoding="utf-8") as f:
        json.dump({"version": VERSION_DATOS, "docentes": DOCENTES, "cursos": CURSOS, "ambientes": AMBIENTES},
                  f, ensure_ascii=False, indent=1)


def cargar_datos():
    if not os.path.exists(ARCHIVO_DATOS):
        return False
    try:
        with open(ARCHIVO_DATOS, encoding="utf-8") as f:
            d = json.load(f)
        if d.get("version") != VERSION_DATOS:
            return False
        docentes, cursos, ambientes = d["docentes"], d["cursos"], d["ambientes"]
    except (OSError, ValueError, KeyError, AttributeError):
        return False
    DOCENTES[:], CURSOS[:], AMBIENTES[:] = docentes, cursos, ambientes
    return True


def restablecer_datos():
    DOCENTES[:] = copy.deepcopy(DATOS_EJEMPLO["docentes"])
    CURSOS[:] = copy.deepcopy(DATOS_EJEMPLO["cursos"])
    AMBIENTES[:] = copy.deepcopy(DATOS_EJEMPLO["ambientes"])
    if os.path.exists(ARCHIVO_DATOS):
        os.remove(ARCHIVO_DATOS)


def nuevo_id(prefijo, lista):
    usados = {x["id"] for x in lista}
    n = 1
    while f"{prefijo}{n}" in usados:
        n += 1
    return f"{prefijo}{n}"


cargar_datos()


# ===== 3. RESTRICCIONES DE LA ENTREVISTA =====
# dura: cada violación resta 1000 a la aptitud · blanda: resta su peso
RESTRICCIONES = {
    "choque_docente":  {"nombre": "Un docente, una clase a la vez", "dura": True, "peso": 0, "activa": True},
    "disp_docente":    {"nombre": "Respetar disponibilidad del docente (TC/TP, franja, cargo)", "dura": True, "peso": 0, "activa": True},
    "max_horas_dia":   {"nombre": "Máximo de horas por día del docente", "dura": True, "peso": 0, "activa": True},
    "choque_ambiente": {"nombre": "Un ambiente, una clase a la vez", "dura": True, "peso": 0, "activa": True},
    "capacidad":       {"nombre": "Capacidad (máx. 36) y tipo de ambiente (aula / laboratorio)", "dura": True, "peso": 0, "activa": True},
    "choque_seccion":  {"nombre": "Sin cruces dentro de la misma sección (horario del alumno)", "dura": True, "peso": 0, "activa": True},
    "turno_ciclo":     {"nombre": "Ciclos impares mañana, pares tarde", "dura": False, "peso": 40, "activa": True},
    "ciclo_anterior":  {"nombre": "Prioridad a cursos del ciclo anterior", "dura": False, "peso": 25, "activa": True},
    "mismo_dia":       {"nombre": "Repartir los bloques de un curso en días distintos", "dura": False, "peso": 15, "activa": True},
    "horas_muertas":   {"nombre": "Evitar horas muertas", "dura": False, "peso": 8, "activa": True},
}


# ===== 4. CONDICIONES EXTRA =====
# Para crear un tipo nuevo: escribe una función (horario, cond) que devuelva cuántas
# horas o casos rompen la regla y regístrala en TIPOS_CONDICION.
# horario = lista de (sesión, día, hora, ambiente) por cada hora dictada.
def _docente_no_disponible(horario, cond):
    return sum(1 for s, d, h, a in horario
               if s["doc_id"] == cond["docente"] and (cond["dia"] < 0 or d == cond["dia"])
               and cond["desde"] <= h < cond["hasta"])


def _docente_max_dia(horario, cond):
    por_dia = [0] * 6
    for s, d, h, a in horario:
        if s["doc_id"] == cond["docente"]:
            por_dia[d] += 1
    return sum(max(0, x - cond["maximo"]) for x in por_dia)


def _docente_turno(horario, cond):
    manana = cond["turno"] == "m"
    return sum(1 for s, d, h, a in horario
               if s["doc_id"] == cond["docente"] and ((h >= CORTE_TURNO) if manana else (h < CORTE_TURNO)))


def _curso_no_dia(horario, cond):
    return sum(1 for s, d, h, a in horario if s["curso_id"] == cond["curso"] and d == cond["dia"])


def _curso_rango(horario, cond):
    return sum(1 for s, d, h, a in horario
               if s["curso_id"] == cond["curso"] and not (cond["desde"] <= h < cond["hasta"]))


def _no_cruce(horario, cond):
    a = {(d, h) for s, d, h, _ in horario if s["curso_id"] == cond["curso"]}
    b = {(d, h) for s, d, h, _ in horario if s["curso_id"] == cond["curso2"]}
    return len(a & b)


def _ciclo_libre(horario, cond):
    return sum(1 for s, d, h, a in horario if s["ciclo"] == cond["ciclo"] and d == cond["dia"])


def _ciclo_max_dia(horario, cond):
    ocup = {}
    for s, d, h, a in horario:
        if s["ciclo"] == cond["ciclo"]:
            ocup.setdefault((s["seccion"], d), set()).add(h)
    return sum(max(0, len(x) - cond["maximo"]) for x in ocup.values())


def _ambiente_no_disponible(horario, cond):
    return sum(1 for s, d, h, a in horario
               if AMBIENTES[a]["id"] == cond["ambiente"] and (cond["dia"] < 0 or d == cond["dia"])
               and cond["desde"] <= h < cond["hasta"])


TIPOS_CONDICION = {
    "docente_no_disponible": {"nombre": "Docente no disponible en un horario",
                              "campos": ["docente", "dia_o_todos", "desde", "hasta"], "funcion": _docente_no_disponible},
    "docente_max_dia":       {"nombre": "Docente con máximo de horas por día",
                              "campos": ["docente", "maximo"], "funcion": _docente_max_dia},
    "docente_turno":         {"nombre": "Docente prefiere un turno",
                              "campos": ["docente", "turno"], "funcion": _docente_turno},
    "curso_no_dia":          {"nombre": "Curso no se dicta un día",
                              "campos": ["curso", "dia"], "funcion": _curso_no_dia},
    "curso_rango":           {"nombre": "Curso solo dentro de un rango de horas",
                              "campos": ["curso", "desde", "hasta"], "funcion": _curso_rango},
    "no_cruce":              {"nombre": "Dos cursos no deben cruzarse",
                              "campos": ["curso", "curso2"], "funcion": _no_cruce},
    "ciclo_libre":           {"nombre": "Ciclo sin clases un día",
                              "campos": ["ciclo", "dia"], "funcion": _ciclo_libre},
    "ciclo_max_dia":         {"nombre": "Ciclo con máximo de horas por día (en cada sección)",
                              "campos": ["ciclo", "maximo"], "funcion": _ciclo_max_dia},
    "ambiente_no_disponible": {"nombre": "Ambiente no disponible en un horario",
                               "campos": ["ambiente", "dia_o_todos", "desde", "hasta"], "funcion": _ambiente_no_disponible},
}

# Condiciones extra escritas en código
CONDICIONES_EXTRA = [
    {"tipo": "ciclo_max_dia", "ciclo": 6, "maximo": 8, "dura": False, "peso": 20, "activa": True},
]


def texto_condicion(cond):
    """Descripción legible de una condición."""
    dia = lambda x: "todos los días" if x < 0 else DIAS[x].lower()
    doc = lambda i: next((d["nombre"] for d in DOCENTES if d["id"] == i), i)
    cur = lambda i: next((x["nombre"] for x in CURSOS if x["id"] == i), i)
    amb = lambda i: next((x["nombre"] for x in AMBIENTES if x["id"] == i), i)
    t = cond["tipo"]
    if t == "docente_no_disponible":
        return f"{doc(cond['docente'])} no disponible {dia(cond['dia'])} de {cond['desde']}:00 a {cond['hasta']}:00"
    if t == "docente_max_dia":
        return f"{doc(cond['docente'])}: máximo {cond['maximo']} h por día"
    if t == "docente_turno":
        return f"{doc(cond['docente'])} prefiere el turno {'mañana' if cond['turno'] == 'm' else 'tarde/noche'}"
    if t == "curso_no_dia":
        return f"{cur(cond['curso'])} no se dicta el {dia(cond['dia'])}"
    if t == "curso_rango":
        return f"{cur(cond['curso'])} solo entre {cond['desde']}:00 y {cond['hasta']}:00"
    if t == "no_cruce":
        return f"{cur(cond['curso'])} no se cruza con {cur(cond['curso2'])}"
    if t == "ciclo_libre":
        return f"Ciclo {ROM[cond['ciclo']]} sin clases el {dia(cond['dia'])}"
    if t == "ciclo_max_dia":
        return f"Ciclo {ROM[cond['ciclo']]}: máximo {cond['maximo']} h por día en cada sección"
    if t == "ambiente_no_disponible":
        return f"{amb(cond['ambiente'])} no disponible {dia(cond['dia'])} de {cond['desde']}:00 a {cond['hasta']}:00"
    return TIPOS_CONDICION.get(t, {}).get("nombre", t)


def cargar_condiciones_guardadas():
    if os.path.exists(ARCHIVO_CONDICIONES):
        try:
            with open(ARCHIVO_CONDICIONES, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return []


def guardar_condiciones(lista):
    with open(ARCHIVO_CONDICIONES, "w", encoding="utf-8") as f:
        json.dump(lista, f, ensure_ascii=False, indent=2)


CONDICIONES_MENU = cargar_condiciones_guardadas()


def limpiar_condiciones():
    """Quita las condiciones guardadas que apuntan a docentes, cursos o ambientes que ya no existen."""
    ids = {"docente": {d["id"] for d in DOCENTES}, "curso": {x["id"] for x in CURSOS},
           "curso2": {x["id"] for x in CURSOS}, "ambiente": {a["id"] for a in AMBIENTES}}
    validas = [x for x in CONDICIONES_MENU if all(x[k] in v for k, v in ids.items() if k in x)]
    if len(validas) != len(CONDICIONES_MENU):
        CONDICIONES_MENU[:] = validas
        guardar_condiciones(CONDICIONES_MENU)


limpiar_condiciones()


def quitar_condiciones_de(claves, id_):
    """Borra las condiciones del menú que apuntan a un docente/curso/ambiente eliminado."""
    CONDICIONES_MENU[:] = [x for x in CONDICIONES_MENU if not any(x.get(k) == id_ for k in claves)]
    guardar_condiciones(CONDICIONES_MENU)


def todas_las_condiciones():
    return CONDICIONES_EXTRA + CONDICIONES_MENU


# ===== 5. PREPARACIÓN: cursos -> bloques (genes) =====
# Cada curso se dicta completo a cada sección; sus horas (HT + HP) se reparten en bloques.
def bloques(horas):
    """Reparte las horas en bloques: 6 -> 3+3, 5 -> 3+2, 4 -> 2+2, 3 -> 3, 7 -> 3+2+2."""
    b = []
    while horas > 3:
        if horas == 4:
            return b + [2, 2]
        b.append(3)
        horas -= 3
    if horas > 0:
        b.append(horas)
    return b


def horas_curso(cu):
    return cu["ht"] + cu["hp"]


def bloques_curso(cu):
    """Usa la división escrita en el curso (p. ej. "2+2+2") si suma sus horas; si no, la automática."""
    txt = str(cu.get("bloques") or "").replace(" ", "")
    if txt:
        try:
            b = [int(x) for x in txt.split("+")]
            if all(1 <= x <= NS for x in b) and sum(b) == horas_curso(cu):
                return b
        except ValueError:
            pass
    return bloques(horas_curso(cu))


class Problema:
    def __init__(self):
        self.idx_doc = {d["id"]: i for i, d in enumerate(DOCENTES)}
        # cada (ciclo, sección) es un horario de alumnos que no puede tener cruces
        self.grupos = sorted({(cu["ciclo"], sx["sec"]) for cu in CURSOS for sx in cu["secciones"]})
        self.idx_grupo = {g: i for i, g in enumerate(self.grupos)}
        self.prev = [self.idx_grupo.get((cl - 1, sc), -1) for cl, sc in self.grupos]
        self.ciclos = sorted({cl for cl, _ in self.grupos})
        self.disp = [d["disp"] for d in DOCENTES]
        self.max_dia = [d["max_dia"] for d in DOCENTES]
        self.sesiones = []
        corte = CORTE_TURNO - H0

        for ci, cu in enumerate(CURSOS):
            bl = bloques_curso(cu)
            for sx in cu["secciones"]:
                gx = self.idx_grupo[(cu["ciclo"], sx["sec"])]
                doc = self.idx_doc.get(sx.get("docente") or "", -1)
                fijo = None
                if sx.get("fijo") and bl:
                    dia, hora = sx["fijo"]
                    if 0 <= dia < 6 and 0 <= hora - H0 and hora - H0 + bl[0] <= NS:
                        fijo = (dia, hora - H0)
                for b, dur in enumerate(bl):
                    self.sesiones.append({
                        "ci": ci, "curso_id": cu["id"], "codigo": cu.get("codigo", ""),
                        "sigla": cu["sigla"], "curso": cu["nombre"],
                        "seccion": sx["sec"], "gx": gx, "bloque": b + 1, "nbloques": len(bl),
                        "dur": dur, "doc": doc, "doc_id": DOCENTES[doc]["id"] if doc >= 0 else "",
                        "alumnos": sx.get("alumnos", 30), "tipo_amb": cu["ambiente"],
                        "fijo": fijo if b == 0 else None,
                        "ciclo": cu["ciclo"], "impar": cu["ciclo"] % 2 == 1, "excepcion": cu["excepcion"],
                        "etiqueta": f"Sección {sx['sec']}",
                        "corta": f"{cu['sigla']}-{sx['sec']}",
                    })

        # ambientes válidos y posiciones buenas de cada bloque (mejoran la población inicial)
        for s in self.sesiones:
            cand = [i for i, a in enumerate(AMBIENTES) if a["tipo"] == s["tipo_amb"] and a["capacidad"] >= s["alumnos"]]
            cand = cand or [i for i, a in enumerate(AMBIENTES) if a["tipo"] == s["tipo_amb"]] or list(range(len(AMBIENTES)))
            s["candidatos"] = cand
            s["buenas"], s["posibles"] = [], []
            for d in range(6):
                for h in range(NS - s["dur"] + 1):
                    disp = all(s["doc"] < 0 or self.disp[s["doc"]][d * NS + h + k] for k in range(s["dur"]))
                    turno = s["excepcion"] or all(s["impar"] == (h + k < corte) for k in range(s["dur"]))
                    if disp:
                        s["posibles"].append((d, h))
                        if turno:
                            s["buenas"].append((d, h))

        grupos = {}
        for i, s in enumerate(self.sesiones):
            grupos.setdefault((s["ci"], s["seccion"]), []).append(i)
        self.bloques_mismo_curso = [v for v in grupos.values() if len(v) > 1]

    def nombre_grupo(self, gx):
        cl, sc = self.grupos[gx]
        return f"Ciclo {ROM[cl]} · Sección {sc}"


# ===== 6. FUNCIÓN DE APTITUD =====
def evaluar(P, crom, detalle=False):
    """Devuelve (penalizacion, duras, blandas[, conteos, mensajes, extra])."""
    S = P.sesiones
    nD, nA, nG = len(DOCENTES), len(AMBIENTES), len(P.grupos)
    occ_doc = [0] * (nD * SL)
    occ_amb = [0] * (nA * SL)
    occ_grp = [0] * (nG * SL)
    horas_dia = [0] * (nD * 6)
    cnt = dict.fromkeys(RESTRICCIONES, 0)
    msgs = []
    corte = CORTE_TURNO - H0
    horario = []

    for s, (d, h, r) in zip(S, crom):
        amb = AMBIENTES[r]
        if amb["tipo"] != s["tipo_amb"] or amb["capacidad"] < s["alumnos"]:
            cnt["capacidad"] += 1
            if detalle:
                msgs.append(("capacidad", f"{s['curso']} ({s['etiqueta']}): {amb['nombre']} no sirve "
                                          f"({'laboratorio' if s['tipo_amb'] == 'lab' else 'aula'}, {s['alumnos']} alumnos)"))
        base = d * NS + h
        fuera = 0
        for k in range(s["dur"]):
            sl = base + k
            if s["doc"] >= 0:
                occ_doc[s["doc"] * SL + sl] += 1
                if not P.disp[s["doc"]][sl]:
                    cnt["disp_docente"] += 1
                    fuera += 1
            occ_amb[r * SL + sl] += 1
            occ_grp[s["gx"] * SL + sl] += 1
            if not s["excepcion"] and s["impar"] != (h + k < corte):
                cnt["turno_ciclo"] += 1
            horario.append((s, d, H0 + h + k, r))
        if detalle and fuera:
            msgs.append(("disp_docente", f"{s['curso']} ({s['etiqueta']}): {DOCENTES[s['doc']]['nombre']} no disponible el {DC[d]} {H0 + h}:00"))
        if s["doc"] >= 0:
            horas_dia[s["doc"] * 6 + d] += s["dur"]

    for x in range(nD):
        for sl in range(SL):
            v = occ_doc[x * SL + sl]
            if v > 1:
                cnt["choque_docente"] += v - 1
                if detalle:
                    msgs.append(("choque_docente", f"{DOCENTES[x]['nombre']} tiene {v} clases el {DC[sl // NS]} {H0 + sl % NS}:00"))
        for d in range(6):
            ex = horas_dia[x * 6 + d] - P.max_dia[x]
            if ex > 0:
                cnt["max_horas_dia"] += ex
                if detalle:
                    msgs.append(("max_horas_dia", f"{DOCENTES[x]['nombre']}: {horas_dia[x * 6 + d]} h el {DIAS[d].lower()}"))
    for x in range(nA):
        for sl in range(SL):
            v = occ_amb[x * SL + sl]
            if v > 1:
                cnt["choque_ambiente"] += v - 1
                if detalle:
                    msgs.append(("choque_ambiente", f"{AMBIENTES[x]['nombre']} con {v} clases el {DC[sl // NS]} {H0 + sl % NS}:00"))

    for gx in range(nG):
        b0 = gx * SL
        for sl in range(SL):
            v = occ_grp[b0 + sl]
            if v > 1:
                cnt["choque_seccion"] += v - 1
                if detalle:
                    msgs.append(("choque_seccion", f"{P.nombre_grupo(gx)}: cruce el {DC[sl // NS]} {H0 + sl % NS}:00"))
        p = P.prev[gx]
        if p >= 0:
            cnt["ciclo_anterior"] += sum(1 for sl in range(SL) if occ_grp[b0 + sl] and occ_grp[p * SL + sl])
        for d in range(6):
            ocup = [h for h in range(NS) if occ_grp[b0 + d * NS + h]]
            if ocup:
                cnt["horas_muertas"] += (ocup[-1] - ocup[0] + 1) - len(ocup)

    for grupo in P.bloques_mismo_curso:
        for i in range(len(grupo)):
            for j in range(i + 1, len(grupo)):
                if crom[grupo[i]][0] == crom[grupo[j]][0]:
                    cnt["mismo_dia"] += 1

    pen = duras = blandas = 0
    for k, R in RESTRICCIONES.items():
        if not R["activa"]:
            continue
        if R["dura"]:
            duras += cnt[k]
            pen += cnt[k] * PESO_DURA
        else:
            blandas += cnt[k] * R["peso"]
            pen += cnt[k] * R["peso"]

    extra = []
    for cond in todas_las_condiciones():
        if not cond.get("activa", True) or cond["tipo"] not in TIPOS_CONDICION:
            continue
        v = TIPOS_CONDICION[cond["tipo"]]["funcion"](horario, cond)
        if cond["dura"]:
            duras += v
            pen += v * PESO_DURA
        else:
            blandas += v * cond["peso"]
            pen += v * cond["peso"]
        if v:
            extra.append((cond, v))

    if not detalle:
        return pen, duras, blandas
    msgs = [m for m in msgs if RESTRICCIONES[m[0]]["activa"]]
    return pen, duras, blandas, cnt, msgs, extra


# ===== 7. ALGORITMO GENÉTICO =====
def gen_aleatorio(P, s, inteligente=True):
    if s["fijo"]:
        d, h = s["fijo"]
    else:
        pool = (s["buenas"] or s["posibles"]) if inteligente else None
        if pool:
            d, h = random.choice(pool)
        else:
            d, h = random.randrange(6), random.randrange(NS - s["dur"] + 1)
    return (d, h, random.choice(s["candidatos"]))


class Ocupacion:
    """Lleva qué horas están tomadas por cada docente, sección y ambiente en un cromosoma."""

    def __init__(self, P):
        self.P = P
        self.sec, self.doc, self.amb, self.horas, self.dias = {}, {}, {}, {}, {}

    def _sumar(self, dic, clave, v):
        dic[clave] = dic.get(clave, 0) + v

    def cambiar(self, s, gen, v):
        """v = +1 para poner el bloque, -1 para quitarlo."""
        d, h, r = gen
        for k in range(s["dur"]):
            sl = d * NS + h + k
            self._sumar(self.sec, (s["gx"], sl), v)
            self._sumar(self.amb, (r, sl), v)
            if s["doc"] >= 0:
                self._sumar(self.doc, (s["doc"], sl), v)
        if s["doc"] >= 0:
            self._sumar(self.horas, (s["doc"], d), v * s["dur"])
        self._sumar(self.dias, (s["ci"], s["seccion"], d), v)

    def libre(self, s, d, h):
        """Devuelve los ambientes libres si el bloque cabe en (d, h) sin choques; si no, una lista vacía."""
        slots = [d * NS + h + k for k in range(s["dur"])]
        if any(self.sec.get((s["gx"], sl), 0) for sl in slots):
            return []
        if s["doc"] >= 0 and (any(self.doc.get((s["doc"], sl), 0) for sl in slots)
                              or self.horas.get((s["doc"], d), 0) + s["dur"] > self.P.max_dia[s["doc"]]):
            return []
        return [r for r in s["candidatos"] if not any(self.amb.get((r, sl), 0) for sl in slots)]

    def ubicar(self, s):
        """Busca una posición libre, de preferencia en el turno y en un día sin otro bloque del curso."""
        if s["fijo"]:
            opciones = [s["fijo"]]
        else:
            buenas = random.sample(s["buenas"], len(s["buenas"]))
            otras = random.sample(s["posibles"], len(s["posibles"]))
            dia_ok = lambda x: not self.dias.get((s["ci"], s["seccion"], x[0]), 0)
            opciones = [x for x in buenas if dia_ok(x)] + [x for x in buenas if not dia_ok(x)] + otras
        for d, h in opciones:
            libres = self.libre(s, d, h)
            if libres:
                return (d, h, random.choice(libres))
        return None


def individuo(P):
    """Población inicial constructiva (tipo GRASP): coloca los bloques en orden aleatorio, cada uno
    en una posición libre para su docente, su sección y algún ambiente. Si no hay, va al azar."""
    S = P.sesiones
    oc = Ocupacion(P)
    crom = [None] * len(S)
    orden = sorted(range(len(S)), key=lambda i: (S[i]["fijo"] is None, len(S[i]["buenas"]) + 20 * random.random()))
    for i in orden:
        crom[i] = oc.ubicar(S[i]) or gen_aleatorio(P, S[i], False)
        oc.cambiar(S[i], crom[i], +1)
    return crom


def seleccion_torneo(pob, apt, k):
    mejor = random.randrange(len(pob))
    for _ in range(k - 1):
        r = random.randrange(len(pob))
        if apt[r][0] < apt[mejor][0]:
            mejor = r
    return pob[mejor]


def cruce(P, a, b, tipo="un_punto"):
    """Devuelve un hijo a partir de dos padres."""
    n = len(a)
    if n < 3:
        return list(a)
    if tipo == "un_punto":
        k = random.randint(1, n - 1)
        return a[:k] + b[k:]
    if tipo == "dos_puntos":
        i, j = sorted(random.sample(range(1, n), 2))
        return a[:i] + b[i:j] + a[j:]
    # uniforme por curso: todos los bloques de un curso vienen del mismo padre
    mascara = [random.random() < 0.5 for _ in CURSOS]
    return [b[i] if mascara[s["ci"]] else a[i] for i, s in enumerate(P.sesiones)]


def mutacion(P, crom, pm):
    """Mutación por reubicación: cada gen, con probabilidad pm, se mueve a una posición libre
    del horario (si no hay ninguna, a una al azar). En el 25 % de los casos solo cambia el ambiente."""
    S = P.sesiones
    elegidos = [i for i in range(len(S)) if random.random() < pm]
    if not elegidos:
        return
    oc = Ocupacion(P)
    for s, g in zip(S, crom):
        oc.cambiar(s, g, +1)
    for i in elegidos:
        s = S[i]
        oc.cambiar(s, crom[i], -1)
        d, h, _ = crom[i]
        if random.random() < 0.25 or s["fijo"]:
            libres = oc.libre(s, d, h) or s["candidatos"]
            crom[i] = (d, h, random.choice(libres))
        else:
            crom[i] = oc.ubicar(s) or gen_aleatorio(P, s, False)
        oc.cambiar(s, crom[i], +1)


def aptitud(ev):
    """Fitness a MAXIMIZAR = -penalización (0 es el horario perfecto)."""
    return -ev[0]


def barra(gen, total, mejor, ancho=30):
    llen = int(ancho * gen / total)
    b = c("█" * llen, MORADO) + c("░" * (ancho - llen), GRIS)
    pen, duras, blandas = mejor
    est = c(f"duras={duras}", VERDE if duras == 0 else ROJO)
    sys.stdout.write(f"\r  [{b}] gen {gen:>4}/{total}  {est}  blandas={blandas:<5} aptitud={-pen:<8}  ")
    sys.stdout.flush()


def gen_corto(g):
    d, h, r = g
    return f"({DC[d]} {H0 + h}h {AMBIENTES[r]['id']})"


def log_generacion(P, gen, pob, apt, mejor_apt, promedio, sin_mejora, paciencia, nueva_mejor, max_ind=10):
    """Imprime la población de la generación."""
    print(f"\n--- GENERACIÓN {gen} ---")
    print(f"{'Individuo':<13}| {'Cromosoma (primeros 3 genes de ' + str(len(P.sesiones)) + ')':<52}| {'Aptitud':>8} | Duras")
    print("-" * 88)
    for i, (x, a) in enumerate(zip(pob, apt)):
        if i >= max_ind:
            print(f"... ({len(pob) - max_ind} individuos más)")
            break
        crom = "[" + ", ".join(gen_corto(g) for g in x[:3]) + ", ...]"
        print(f"Individuo {i + 1:<3}| {crom:<52}| {aptitud(a):>8} | {a[1]}")
    if nueva_mejor:
        print(c(f"\n¡Nueva mejor solución global encontrada!: {aptitud(mejor_apt)}", VERDE))
    print("\nEstadísticas de la generación:")
    print(f"  > Mejor aptitud de esta gen.: {max(aptitud(a) for a in apt)}")
    print(f"  > Mejor aptitud histórica:    {aptitud(mejor_apt)}")
    print(f"  > Aptitud promedio:           {-promedio:.2f}")
    print(f"  > Generaciones seguidas sin mejora: {sin_mejora}/{paciencia}")
    print("=" * 88)


def evolucionar(P, params=None):
    """Ciclo evolutivo: selección, cruce, mutación y evaluación hasta la condición de parada.
    Es un generador: entrega el estado de cada generación."""
    params = params or PARAMETROS_AG
    if params.get("semilla") is not None:
        random.seed(params["semilla"])
    N = max(2, params["poblacion"])
    G = max(1, params["generaciones"])
    paciencia = params.get("paciencia") or G

    pob = [individuo(P) for _ in range(N)]
    apt = [evaluar(P, x) for x in pob]
    i = min(range(N), key=lambda j: apt[j][0])
    promedio = sum(a[0] for a in apt) / N
    st = {"gen": 0, "G": G, "paciencia": paciencia, "pob": pob, "apt": apt,
          "mejor": list(pob[i]), "mejor_apt": apt[i], "historial": [(apt[i][0], promedio)],
          "promedio": promedio, "sin_mejora": 0, "nueva_mejor": True, "motivo": None}
    yield st

    for gen in range(1, G + 1):
        orden = sorted(range(N), key=lambda j: apt[j][0])
        nueva = [pob[j] for j in orden[:params["elitismo"]]]  # elitismo
        nueva_apt = [apt[j] for j in orden[:params["elitismo"]]]
        while len(nueva) < N:
            p1 = seleccion_torneo(pob, apt, params["torneo"])
            p2 = seleccion_torneo(pob, apt, params["torneo"])
            if random.random() < params["prob_cruce"]:
                hijo = cruce(P, p1, p2, params.get("tipo_cruce", "un_punto"))
            else:
                hijo = list(p1)
            mutacion(P, hijo, params["prob_mutacion"])
            nueva.append(hijo)
            nueva_apt.append(evaluar(P, hijo))
        pob, apt = nueva, nueva_apt

        i = min(range(N), key=lambda j: apt[j][0])
        st["nueva_mejor"] = apt[i][0] < st["mejor_apt"][0]
        if st["nueva_mejor"]:
            st["mejor"], st["mejor_apt"], st["sin_mejora"] = list(pob[i]), apt[i], 0
        else:
            st["sin_mejora"] += 1
        st["promedio"] = sum(a[0] for a in apt) / N
        st["historial"].append((st["mejor_apt"][0], st["promedio"]))
        st.update(gen=gen, pob=pob, apt=apt)
        if st["mejor_apt"][0] == 0:
            st["motivo"] = "se encontró el horario perfecto (aptitud 0)"
        elif st["sin_mejora"] >= paciencia:
            st["motivo"] = f"early stopping: {paciencia} generaciones sin mejora"
        elif gen == G:
            st["motivo"] = "se alcanzó el máximo de generaciones"
        yield st
        if st["motivo"]:
            return


def algoritmo_genetico(P, params=None, mostrar=True):
    """Ejecuta el AG completo. Devuelve (mejor_cromosoma, evaluación, historial, generación_de_parada)."""
    params = params or PARAMETROS_AG
    log = params.get("log") and mostrar
    t0 = time.time()
    for st in evolucionar(P, params):
        if log:
            log_generacion(P, st["gen"], st["pob"], st["apt"], st["mejor_apt"], st["promedio"],
                           st["sin_mejora"], st["paciencia"], st["nueva_mejor"])
        elif mostrar and st["gen"] and (st["gen"] % 5 == 0 or st["motivo"]):
            barra(st["gen"], st["G"], st["mejor_apt"])
    if mostrar:
        print(f"\n\n  Parada en la generación {st['gen']} ({st['motivo']}) · {time.time() - t0:.1f} s")
    return st["mejor"], st["mejor_apt"], st["historial"], st["gen"]


# ===== 8. PRESENTACIÓN EN CONSOLA =====
def limpiar():
    os.system("cls" if os.name == "nt" else "clear")


def inicio():
    limpiar()
    P = Problema()
    act = sum(r["activa"] for r in RESTRICCIONES.values()) + sum(x.get("activa", True) for x in todas_las_condiciones())
    print(c("\n   GenHorario · Generador de horarios académicos con algoritmo genético", MORADO))
    print(c("   Ingeniería de Sistemas y Computación · USAT", GRIS))
    print(f"""
     {c('Docentes', GRIS)} {c(len(DOCENTES), NEGRITA)}   {c('Cursos', GRIS)} {c(len(CURSOS), NEGRITA)}   {c('Ambientes', GRIS)} {c(len(AMBIENTES), NEGRITA)}   {c('Secciones', GRIS)} {c(len(P.grupos), NEGRITA)}   {c('Genes (bloques)', GRIS)} {c(len(P.sesiones), NEGRITA)}   {c('Restricciones activas', GRIS)} {c(act, NEGRITA)}
     {c('Jornada: lunes a sábado, 7:00 – 22:00', GRIS)}
""")


def pausa():
    input(c("\n  Presiona Enter para continuar...", GRIS))


def ver_datos():
    limpiar()
    print(c("\n  DOCENTES\n", NEGRITA))
    for d in DOCENTES:
        horas = sum(1 for x in d["disp"] if x)
        print(f"  {d['id']:<4} {d['nombre']:<32} {d['tipo']:<3} máx {d['max_dia']} h/día · {horas:>2} h disponibles · "
              f"{horas_docente(d['id']):>2} h asignadas · {c(d['nota'], GRIS)}")
    print(c("\n  CURSOS (cada curso se dicta completo a cada sección)\n", NEGRITA))
    for cu in sorted(CURSOS, key=lambda x: x["ciclo"]):
        extra = " · excepción de turno" if cu["excepcion"] else ""
        amb = "laboratorio" if cu["ambiente"] == "lab" else "aula"
        print(f"  {ROM[cu['ciclo']]:<4} {cu['sigla']:<5} {cu['nombre']:<42} HT {cu['ht']} + HP {cu['hp']} = "
              f"{horas_curso(cu)} h · bloques {'+'.join(map(str, bloques_curso(cu)))} · {amb}{c(extra, GRIS)}")
        for sx in cu["secciones"]:
            fijo = f" · FIJO {DC[sx['fijo'][0]]} {sx['fijo'][1]}:00" if sx.get("fijo") else ""
            doc = nombre_docente(sx["docente"])
            print(f"        Sección {sx['sec']}: {c(doc, AMARILLO) if not sx['docente'] else doc} · "
                  f"{sx['alumnos']} alumnos{c(fijo, GRIS)}")
    print(c("\n  AMBIENTES\n", NEGRITA))
    for a in AMBIENTES:
        print(f"  {a['id']:<5} {a['nombre']:<34} {a['tipo']:<5} capacidad {a['capacidad']}")
    pausa()


def ver_restricciones():
    limpiar()
    print(c("\n  RESTRICCIONES DE LA ENTREVISTA\n", NEGRITA))
    for k, r in RESTRICCIONES.items():
        est = c("ON ", VERDE) if r["activa"] else c("OFF", GRIS)
        tipo = c("DURA  ", ROJO) if r["dura"] else c(f"BLANDA peso {r['peso']}", AMARILLO)
        print(f"  [{est}] {r['nombre']:<58} {tipo}")
    print(c("\n  CONDICIONES AGREGADAS\n", NEGRITA))
    conds = todas_las_condiciones()
    if not conds:
        print(c("  (ninguna)", GRIS))
    for i, cond in enumerate(conds, 1):
        origen = "código" if i <= len(CONDICIONES_EXTRA) else "menú"
        tipo = c("DURA", ROJO) if cond["dura"] else c(f"BLANDA peso {cond['peso']}", AMARILLO)
        print(f"  {i:>2}. {texto_condicion(cond):<60} {tipo} {c('(' + origen + ')', GRIS)}")
    print(c("\n  Horarios fijos: el gen queda bloqueado y no se mueve.", GRIS))
    print(c("  Docente por confirmar: el curso igual recibe horario.", GRIS))
    pausa()


def elegir(titulo, opciones):
    """opciones = [(valor, texto)] -> devuelve el valor elegido."""
    print(c(f"\n  {titulo}", NEGRITA))
    for i, (_, t) in enumerate(opciones, 1):
        print(f"   {i:>2}. {t}")
    while True:
        r = input("  > ").strip()
        if r.isdigit() and 1 <= int(r) <= len(opciones):
            return opciones[int(r) - 1][0]
        print(c("  Opción no válida", ROJO))


def pedir_numero(titulo, minimo, maximo):
    while True:
        r = input(f"  {titulo} ({minimo}-{maximo}): ").strip()
        if r.isdigit() and minimo <= int(r) <= maximo:
            return int(r)
        print(c("  Número no válido", ROJO))


def agregar_condicion():
    limpiar()
    print(c("\n  ＋ AGREGAR MÁS CONDICIONES", MORADO))
    tipo = elegir("Tipo de condición", [(k, v["nombre"]) for k, v in TIPOS_CONDICION.items()])
    cond = {"tipo": tipo}
    horas = [(h, f"{h}:00") for h in range(H0, H0 + NS + 1)]
    for campo in TIPOS_CONDICION[tipo]["campos"]:
        if campo == "docente":
            cond["docente"] = elegir("Docente", [(d["id"], d["nombre"]) for d in DOCENTES])
        elif campo in ("curso", "curso2"):
            cond[campo] = elegir("Curso" if campo == "curso" else "Con el curso",
                                 [(x["id"], f"{ROM[x['ciclo']]} · {x['nombre']}") for x in CURSOS])
        elif campo == "ciclo":
            cond["ciclo"] = elegir("Ciclo", [(x, f"Ciclo {ROM[x]}") for x in sorted({x['ciclo'] for x in CURSOS})])
        elif campo == "dia":
            cond["dia"] = elegir("Día", list(enumerate(DIAS)))
        elif campo == "dia_o_todos":
            cond["dia"] = elegir("Día", [(-1, "Todos los días")] + list(enumerate(DIAS)))
        elif campo == "desde":
            cond["desde"] = elegir("Desde", horas[:-1])
        elif campo == "hasta":
            cond["hasta"] = elegir("Hasta", [x for x in horas if x[0] > cond.get("desde", H0)])
        elif campo == "maximo":
            cond["maximo"] = pedir_numero("Máximo de horas por día", 1, NS)
        elif campo == "turno":
            cond["turno"] = elegir("Turno", [("m", "Mañana"), ("t", "Tarde / noche")])
        elif campo == "ambiente":
            cond["ambiente"] = elegir("Ambiente", [(a["id"], a["nombre"]) for a in AMBIENTES])
    if cond.get("curso2") and cond["curso2"] == cond.get("curso"):
        print(c("\n  Debes elegir dos cursos diferentes.", ROJO))
        return pausa()
    cond["dura"] = elegir("¿Qué tan estricta es?", [(False, "Blanda (preferencia)"), (True, "Dura (obligatoria)")])
    cond["peso"] = 0 if cond["dura"] else pedir_numero("Peso de la penalización", 1, 500)
    cond["activa"] = True
    CONDICIONES_MENU.append(cond)
    guardar_condiciones(CONDICIONES_MENU)
    print(c(f"\n  ✔ Condición agregada: {texto_condicion(cond)}", VERDE))
    print(c(f"    Guardada en {os.path.basename(ARCHIVO_CONDICIONES)}", GRIS))
    pausa()


def quitar_condicion():
    limpiar()
    if not CONDICIONES_MENU:
        print(c("\n  No hay condiciones agregadas desde el menú.", GRIS))
        print(c("  (Las de CONDICIONES_EXTRA se quitan editando el código.)", GRIS))
        return pausa()
    i = elegir("¿Cuál quitar?", [(i, texto_condicion(x)) for i, x in enumerate(CONDICIONES_MENU)])
    CONDICIONES_MENU.pop(i)
    guardar_condiciones(CONDICIONES_MENU)
    print(c("\n  ✔ Condición eliminada", VERDE))
    pausa()


def configurar_restricciones():
    limpiar()
    claves = list(RESTRICCIONES)
    k = elegir("Restricción a modificar", [(k, RESTRICCIONES[k]["nombre"]) for k in claves])
    R = RESTRICCIONES[k]
    acc = elegir("Acción", [("act", "Activar / desactivar"), ("tipo", "Cambiar a dura / blanda"), ("peso", "Cambiar peso")])
    if acc == "act":
        R["activa"] = not R["activa"]
    elif acc == "tipo":
        R["dura"] = not R["dura"]
        if not R["dura"] and not R["peso"]:
            R["peso"] = 100
    else:
        R["peso"] = pedir_numero("Nuevo peso", 1, 1000)
        R["dura"] = False
    print(c("\n  ✔ Actualizado (solo para esta ejecución; para dejarlo fijo edita RESTRICCIONES)", VERDE))
    pausa()


def configurar_parametros():
    limpiar()
    print(c("\n  PARÁMETROS DEL ALGORITMO (Enter = mantener)\n", NEGRITA))
    for k, v in PARAMETROS_AG.items():
        r = input(f"  {k:<14} [{v}]: ").strip()
        if not r:
            continue
        try:
            if k == "tipo_cruce":
                if r not in ("un_punto", "dos_puntos", "uniforme"):
                    raise ValueError
                PARAMETROS_AG[k] = r
            elif k == "log":
                PARAMETROS_AG[k] = r.lower() in ("1", "true", "si", "sí", "s")
            else:
                PARAMETROS_AG[k] = None if r.lower() == "none" else (float(r) if "." in r else int(r))
        except ValueError:
            print(c("  valor no válido, se mantiene", ROJO))


def tabla_horario(P, crom, filtro, titulo):
    """Imprime una grilla semanal con las sesiones que cumplen el filtro."""
    ANCHO = 13
    celdas = [[[] for _ in range(6)] for _ in range(NS)]
    for s, (d, h, r) in zip(P.sesiones, crom):
        if filtro(s, r):
            for k in range(s["dur"]):
                txt = s["corta"] if k == 0 else "  ┆"
                if k == 0:
                    txt += " " + AMBIENTES[r]["id"]
                celdas[h + k][d].append(txt)
    print(c(f"\n  {titulo}", NEGRITA))
    linea = "  " + "─" * 7 + ("┼" + "─" * ANCHO) * 6
    print("  " + " " * 7 + "".join("│" + f"{x:^{ANCHO}}" for x in DIAS))
    print(linea)
    for h in range(NS):
        alto = max(1, max(len(celdas[h][d]) for d in range(6)))
        for fila in range(alto):
            et = f"{H0 + h:>2}:00  " if fila == 0 else " " * 7
            partes = []
            for d in range(6):
                v = celdas[h][d][fila] if fila < len(celdas[h][d]) else ""
                partes.append("│" + f" {v:<{ANCHO - 1}}"[:ANCHO])
            print("  " + et + "".join(partes))
    print(linea)


def horas_docente(id_doc):
    """Horas semanales asignadas a un docente (suma de las secciones que dicta)."""
    return sum(horas_curso(cu) for cu in CURSOS for sx in cu["secciones"] if sx.get("docente") == id_doc)


def sesiones_con_conflicto(P, crom):
    """Índices de las sesiones que rompen alguna restricción dura activa (para resaltarlas)."""
    on = lambda k: RESTRICCIONES[k]["activa"] and RESTRICCIONES[k]["dura"]
    doc, amb, grp = {}, {}, {}
    for s, (d, h, r) in zip(P.sesiones, crom):
        for k in range(s["dur"]):
            sl = d * NS + h + k
            if s["doc"] >= 0:
                doc[(s["doc"], sl)] = doc.get((s["doc"], sl), 0) + 1
            amb[(r, sl)] = amb.get((r, sl), 0) + 1
            grp[(s["gx"], sl)] = grp.get((s["gx"], sl), 0) + 1
    malas = set()
    for i, (s, (d, h, r)) in enumerate(zip(P.sesiones, crom)):
        a = AMBIENTES[r]
        if on("capacidad") and (a["tipo"] != s["tipo_amb"] or a["capacidad"] < s["alumnos"]):
            malas.add(i)
        for k in range(s["dur"]):
            sl = d * NS + h + k
            if s["doc"] >= 0 and ((on("choque_docente") and doc[(s["doc"], sl)] > 1)
                                  or (on("disp_docente") and not P.disp[s["doc"]][sl])):
                malas.add(i)
            if on("choque_ambiente") and amb[(r, sl)] > 1:
                malas.add(i)
            if on("choque_seccion") and grp[(s["gx"], sl)] > 1:
                malas.add(i)
    return malas


def linea_base(P, n=2000):
    """Mejor de n horarios aleatorios (sin evolución), para comparar con el AG."""
    return min((evaluar(P, individuo(P)) for _ in range(n)), key=lambda e: e[0])


def mostrar_resultado(P, crom):
    pen, duras, blandas, cnt, msgs, extra = evaluar(P, crom, detalle=True)
    print(c("\n  " + "=" * 70, MORADO))
    print(c("  MEJOR SOLUCIÓN ENCONTRADA", NEGRITA))
    print(c("  " + "=" * 70, MORADO))
    print(f"  Conflictos duros (restricciones obligatorias): {c(duras, VERDE if duras == 0 else ROJO)}"
          f"  {c('✔ CUMPLE', VERDE) if duras == 0 else c('✕ NO CUMPLE', ROJO)}")
    print(f"  Penalización blanda (preferencias):            {blandas}")
    print(f"  Aptitud (fitness = -penalización):             {aptitud((pen,))}")
    base = linea_base(P)
    print(c(f"  Comparación: el mejor de 2000 horarios aleatorios tiene aptitud {aptitud(base)} "
            f"({base[1]} conflictos duros)", GRIS))
    for gx, (cl, sc) in enumerate(P.grupos):
        turno = "mañana" if cl % 2 else "tarde"
        tabla_horario(P, crom, lambda s, r, gx=gx: s["gx"] == gx, f"CICLO {ROM[cl]} · SECCIÓN {sc}  ({turno})")
    print(c("\n  Leyenda: SIGLA-A = curso de la sección A · ┆ = continúa", GRIS))
    for cu in CURSOS:
        docs = " · ".join(f"{sx['sec']}: {nombre_docente(sx['docente'], corto=True)}" for sx in cu["secciones"])
        print(c(f"   {cu['sigla']:<5} {cu['nombre']:<42} {docs}", GRIS))
    duras_m = [m for m in msgs if RESTRICCIONES[m[0]]["dura"]]
    if duras_m:
        print(c("\n  CONFLICTOS DUROS", ROJO))
        for _, t in duras_m[:25]:
            print(c(f"   ✕ {t}", ROJO))
    print(c("\n  PREFERENCIAS NO CUMPLIDAS (blandas)", AMARILLO))
    alguna = False
    for k, v in cnt.items():
        if v and RESTRICCIONES[k]["activa"] and not RESTRICCIONES[k]["dura"]:
            print(c(f"   • {RESTRICCIONES[k]['nombre']}: {v} h/casos", AMARILLO))
            alguna = True
    for cond, v in extra:
        print(c(f"   • {texto_condicion(cond)}: {v} h/casos", ROJO if cond["dura"] else AMARILLO))
        alguna = True
    if not alguna:
        print(c("   Todas se cumplen ✔", VERDE))


def ver_por(P, crom):
    modo = elegir("Ver horario por", [("sec", "Ciclo y sección"), ("doc", "Docente"), ("amb", "Ambiente")])
    if modo == "doc":
        i = elegir("Docente", [(i, d["nombre"]) for i, d in enumerate(DOCENTES)] + [(-1, "Docente por confirmar")])
        nombre = DOCENTES[i]["nombre"] if i >= 0 else "DOCENTE POR CONFIRMAR"
        tabla_horario(P, crom, lambda s, r: s["doc"] == i, nombre.upper())
    elif modo == "amb":
        a = elegir("Ambiente", [(i, x["nombre"]) for i, x in enumerate(AMBIENTES)])
        tabla_horario(P, crom, lambda s, r: r == a, AMBIENTES[a]["nombre"].upper())
    else:
        gx = elegir("Sección", [(i, P.nombre_grupo(i)) for i in range(len(P.grupos))])
        tabla_horario(P, crom, lambda s, r: s["gx"] == gx, P.nombre_grupo(gx).upper())


def exportar_csv(P, crom, nombre="horario_generado.csv"):
    ruta = os.path.join(CARPETA, nombre)
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Ciclo", "Sección", "Código", "Curso", "Docente", "Día", "Inicio", "Fin", "Ambiente", "Alumnos"])
        filas = sorted(zip(P.sesiones, crom), key=lambda x: (x[0]["ciclo"], x[0]["seccion"], x[1][0], x[1][1]))
        for s, (d, h, r) in filas:
            doc = DOCENTES[s["doc"]]["nombre"] if s["doc"] >= 0 else "Docente por confirmar"
            w.writerow([ROM[s["ciclo"]], s["seccion"], s["codigo"], s["curso"], doc, DIAS[d],
                        f"{H0 + h}:00", f"{H0 + h + s['dur']}:00", AMBIENTES[r]["nombre"], s["alumnos"]])
    return ruta


def grafica_convergencia(historial, nombre="convergencia.png"):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        return None
    mejor = [-h[0] for h in historial]
    prom = [-h[1] for h in historial]
    plt.figure(figsize=(8, 4))
    plt.plot(mejor, color="#1f77b4", linewidth=2, label="Mejor aptitud")
    plt.plot(prom, color="#ff7f0e", linestyle="--", label="Aptitud promedio")
    plt.yscale("symlog", linthresh=100)
    plt.xlabel("Generación")
    plt.ylabel("Aptitud (-penalización)")
    plt.title("Convergencia del Algoritmo Genético - Horarios académicos")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    ruta = os.path.join(CARPETA, nombre)
    plt.savefig(ruta, dpi=130)
    plt.close()
    return ruta


def generar(P):
    print(c("\n  🧬 Evolucionando la población...\n", MORADO))
    p = PARAMETROS_AG
    print(c(f"  población={p['poblacion']} · generaciones={p['generaciones']} · paciencia={p['paciencia']} · "
            f"cruce={p['tipo_cruce']} ({p['prob_cruce']}) · mutación={p['prob_mutacion']} · "
            f"elitismo={p['elitismo']} · torneo={p['torneo']}\n", GRIS))
    mejor, apt, hist, _ = algoritmo_genetico(P)
    mostrar_resultado(P, mejor)
    ruta = exportar_csv(P, mejor)
    print(c(f"\n  📄 Horario exportado a {os.path.basename(ruta)} (ábrelo con Excel)", VERDE))
    g = grafica_convergencia(hist)
    if g:
        print(c(f"  📈 Gráfica guardada en {os.path.basename(g)}", VERDE))
    return mejor


# ===== 9. EXPERIMENTOS =====
EXPERIMENTOS = {
    "Tamaño de la población": ("poblacion", [10, 30, 50, 100, 150, 200]),
    "Tamaño del torneo (presión de selección)": ("torneo", [2, 3, 4, 5, 8, 10, 12, 15, 20]),
    "Tasa de mutación": ("prob_mutacion", [0.0, 0.01, 0.05, 0.10, 0.50]),
    "Tipo de cruce": ("tipo_cruce", ["un_punto", "dos_puntos", "uniforme"]),
}


def experimentos(generaciones=200, paciencia=50, semilla=7, escribir=print):
    """Cambia un parámetro a la vez (los demás quedan como en PARAMETROS_AG)."""
    P = Problema()
    filas, curvas = [], []
    escribir(c(f"\n  Cada escenario: máx. {generaciones} generaciones, early stopping con paciencia {paciencia}, "
            f"semilla {semilla}.", GRIS))
    for n, (titulo, (clave, valores)) in enumerate(EXPERIMENTOS.items(), 1):
        escribir(c("\n" + "=" * 92, MORADO))
        escribir(c(f"  EXPERIMENTO {n}: IMPACTO DE {titulo.upper()}", NEGRITA))
        escribir(c("=" * 92, MORADO))
        escribir(f"  {clave:<14}| Gen. parada | Mejor aptitud | Conflictos duros | Penaliz. blanda | Tiempo")
        escribir("  " + "-" * 88)
        for v in valores:
            params = dict(PARAMETROS_AG, generaciones=generaciones, paciencia=paciencia, semilla=semilla, log=False)
            params[clave] = v
            t0 = time.time()
            mejor, ev, hist, gen = algoritmo_genetico(P, params, mostrar=False)
            seg = time.time() - t0
            etiqueta = f"{v:.0%}" if clave == "prob_mutacion" else v
            escribir(f"  {str(etiqueta):<14}| {gen:<12}| {aptitud(ev):<14}| {ev[1]:<17}| {ev[2]:<16}| {seg:.1f} s")
            filas.append([titulo, clave, v, gen, aptitud(ev), ev[1], ev[2], round(seg, 2)])
            curvas.append((f"{titulo.split(' (')[0]}: {etiqueta}", [-h[0] for h in hist]))
    ruta = os.path.join(CARPETA, "experimentos.csv")
    with open(ruta, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(["Experimento", "Parámetro", "Valor", "Gen. parada", "Mejor aptitud",
                    "Conflictos duros", "Penalización blanda", "Tiempo (s)"])
        w.writerows(filas)
    escribir(c(f"\n  📄 Resultados guardados en {os.path.basename(ruta)}", VERDE))
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.figure(figsize=(10, 6))
        for nombre, curva in curvas:
            plt.plot(curva, label=nombre, linewidth=1.2)
        plt.yscale("symlog", linthresh=100)
        plt.xlabel("Generaciones")
        plt.ylabel("Mejor aptitud detectada")
        plt.title("Comparativa global de convergencia por escenario")
        plt.legend(fontsize=7, ncol=2)
        plt.grid(alpha=0.3)
        plt.tight_layout()
        plt.savefig(os.path.join(CARPETA, "experimentos.png"), dpi=130)
        plt.close()
        escribir(c("  📈 Gráfica comparativa guardada en experimentos.png", VERDE))
    except ImportError:
        escribir(c("  (instala matplotlib para obtener la gráfica comparativa)", GRIS))


# ===== 10. MENÚ PRINCIPAL =====
def menu():
    ultimo = None
    while True:
        inicio()
        print(c("  MENÚ", NEGRITA))
        print("   1. Ver datos (docentes, cursos, ambientes)")
        print("   2. Ver restricciones y condiciones")
        print(c("   3. ＋ Agregar más condiciones", MORADO))
        print("   4. Quitar una condición agregada")
        print("   5. Activar / desactivar o cambiar peso de una restricción")
        print("   6. Parámetros del algoritmo genético")
        print(c("   7. ⚡ Generar horario", VERDE))
        print("   8. Ver último horario por docente / ambiente / ciclo")
        print("   9. Experimentos (población, torneo, mutación, cruce)")
        print("   0. Salir")
        op = input("\n  Elige una opción: ").strip()
        if op == "1":
            ver_datos()
        elif op == "2":
            ver_restricciones()
        elif op == "3":
            agregar_condicion()
        elif op == "4":
            quitar_condicion()
        elif op == "5":
            configurar_restricciones()
        elif op == "6":
            configurar_parametros()
        elif op == "7":
            P = Problema()
            ultimo = (P, generar(P))
            pausa()
        elif op == "8":
            if not ultimo:
                print(c("\n  Primero genera un horario (opción 7).", AMARILLO))
            else:
                ver_por(*ultimo)
            pausa()
        elif op == "9":
            experimentos()
            pausa()
        elif op == "0":
            print(c("\n  ¡Hasta luego!\n", MORADO))
            break


# ===== 11. INTERFAZ GRÁFICA =====
def iniciar_interfaz():
    """Abre la ventana. Devuelve False si tkinter no está disponible."""
    try:
        import tkinter as tk
        from tkinter import ttk, messagebox
        from tkinter.scrolledtext import ScrolledText
        import colorsys
        import queue
        import threading
        import webbrowser
    except ImportError:
        return False
    global USAR_COLOR
    USAR_COLOR = False

    BG, CARD, INK, MUT, LINE = "#f5f6fb", "#ffffff", "#0f172a", "#64748b", "#e5e7ef"
    PRI, SIDE, SIDE2, OK, WARN, BAD = "#4f46e5", "#1e1b4b", "#312e81", "#059669", "#b45309", "#dc2626"
    F = "Segoe UI"
    MONO = "Consolas"

    def col(i, claro=False):
        h = ((i * 47 + 220) % 360) / 360
        r, g, b = colorsys.hls_to_rgb(h, 0.93 if claro else 0.45, 0.62)
        return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))

    def mezcla(c1, c2, t):
        a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
        b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
        return "#%02x%02x%02x" % tuple(int(a[k] + (b[k] - a[k]) * t) for k in range(3))

    def card(parent, bg=CARD, borde=LINE, grosor=1, **kw):
        return tk.Frame(parent, bg=bg, highlightbackground=borde, highlightthickness=grosor, **kw)

    def L(parent, texto, tam=10, negrita=False, fg=INK, bg=CARD, **kw):
        return tk.Label(parent, text=texto, font=(F, tam, "bold" if negrita else "normal"),
                        fg=fg, bg=bg, justify="left", anchor="w", **kw)

    def B(parent, texto, cmd, pri=False):
        return tk.Button(parent, text=texto, command=cmd, font=(F, 10, "bold"), cursor="hand2",
                         bg=PRI if pri else "#ffffff", fg="#ffffff" if pri else INK,
                         activebackground="#4338ca" if pri else "#eef2ff",
                         activeforeground="#ffffff" if pri else INK,
                         relief="flat", bd=0, padx=14, pady=7,
                         highlightthickness=1, highlightbackground=PRI if pri else LINE)

    def ajustar(contenedor, etiquetas, margen=34):
        """Hace que el texto se acomode al ancho del contenedor."""
        def f(e):
            for lab in etiquetas:
                try:
                    lab.configure(wraplength=max(60, e.width - margen))
                except tk.TclError:
                    pass
        contenedor.bind("<Configure>", f, add="+")

    def abrir(ruta):
        try:
            if os.name == "nt":
                os.startfile(ruta)
            else:
                webbrowser.open("file://" + ruta)
        except Exception:
            messagebox.showinfo("Archivo", ruta)

    def dibujar_disp(cv, disp):
        """Grilla de disponibilidad (6 días × 15 horas)."""
        cv.delete("all")
        for j, n in enumerate(DC):
            cv.create_text(52 + j * 47 + 23, 12, text=n, font=(F, 9, "bold"), fill=MUT)
        for h in range(NS):
            cv.create_text(44, 30 + h * 22 + 10, text=f"{H0 + h}:00", anchor="e", font=(F, 8), fill=MUT)
            for j in range(6):
                cv.create_rectangle(52 + j * 47 + 2, 30 + h * 22 + 2, 52 + (j + 1) * 47 - 2, 30 + (h + 1) * 22 - 2,
                                    fill="#34d399" if disp[j * NS + h] else "#eef0f5", width=0)

    class Scroll(tk.Frame):
        """Marco con barra de desplazamiento vertical."""
        def __init__(self, master):
            super().__init__(master, bg=BG)
            self.cv = tk.Canvas(self, bg=BG, highlightthickness=0)
            sb = ttk.Scrollbar(self, orient="vertical", command=self.cv.yview)
            self.inner = tk.Frame(self.cv, bg=BG)
            win = self.cv.create_window((0, 0), window=self.inner, anchor="nw")
            self.cv.configure(yscrollcommand=sb.set)
            self.cv.pack(side="left", fill="both", expand=True)
            sb.pack(side="right", fill="y")
            self.inner.bind("<Configure>", lambda e: self.cv.configure(scrollregion=self.cv.bbox("all")))
            self.cv.bind("<Configure>", lambda e: self.cv.itemconfigure(win, width=e.width))
            for sec in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
                self.bind_all(sec, self._rueda)

        def _rueda(self, e):
            try:
                if isinstance(e.widget, (tk.Text, ttk.Treeview, tk.Listbox)):
                    return
                arriba = getattr(e, "num", 0) == 4 or getattr(e, "delta", 0) > 0
                self.cv.yview_scroll(-3 if arriba else 3, "units")
            except (tk.TclError, AttributeError):
                pass

    def dibujar_convergencia(cv, hist):
        """Gráfica de convergencia: mejor aptitud y aptitud promedio por generación."""
        cv.delete("all")
        W, H = cv.winfo_width(), cv.winfo_height()
        if W < 50 or not hist:
            cv.create_text(W / 2, H / 2, text="Aquí verás la convergencia del algoritmo", fill=MUT, font=(F, 10))
            return
        t = lambda pen: -math.log10(1 + pen)  # escala logarítmica
        v_ = lambda y: -(10 ** (-y) - 1)
        l, r, a, b = 70, 16, 14, 30
        w, h = W - l - r, H - a - b
        ymin = min(t(x[1]) for x in hist)
        ymin = min(ymin, -1)
        n = max(1, len(hist) - 1)
        for k in range(5):
            y = a + h * k / 4
            val = 0 + ymin * k / 4
            cv.create_line(l, y, W - r, y, fill="#eef0f6")
            etiqueta = v_(val)
            cv.create_text(l - 6, y, text="0" if abs(etiqueta) < 0.5 else f"{etiqueta:,.0f}",
                           anchor="e", fill=MUT, font=(F, 8))
        cv.create_text(l, H - 10, text="0", anchor="w", fill=MUT, font=(F, 8))
        cv.create_text(W - r, H - 10, text=f"Generación {len(hist) - 1}", anchor="e", fill=MUT, font=(F, 8))
        for k_, color, ancho, guion in ((1, "#f59e0b", 1, (4, 3)), (0, PRI, 2, None)):
            pts = []
            for i, x in enumerate(hist):
                pts += [l + w * i / n, a + h * (t(x[k_]) / ymin)]
            if len(pts) >= 4:
                cv.create_line(*pts, fill=color, width=ancho, dash=guion)
        cv.create_line(W - 200, 12, W - 180, 12, fill=PRI, width=2)
        cv.create_text(W - 176, 12, text="Mejor aptitud", anchor="w", fill=INK, font=(F, 8))
        cv.create_line(W - 100, 12, W - 80, 12, fill="#f59e0b", dash=(4, 3))
        cv.create_text(W - 76, 12, text="Promedio", anchor="w", fill=INK, font=(F, 8))

    class App(tk.Tk):
        def __init__(self):
            super().__init__()
            self.title("GenHorario · Generador de horarios con algoritmo genético")
            self.geometry("1280x800")
            self.minsize(1080, 680)
            self.configure(bg=BG)
            est = ttk.Style(self)
            try:
                est.theme_use("clam")
            except tk.TclError:
                pass
            est.configure("Treeview", rowheight=26, font=(F, 10), background="#fff", fieldbackground="#fff")
            est.configure("Treeview.Heading", font=(F, 10, "bold"), background="#fafbfd")
            est.configure("TNotebook", background=BG, borderwidth=0)
            est.configure("TNotebook.Tab", padding=(16, 7), font=(F, 10))
            est.configure("Horizontal.TProgressbar", troughcolor="#eceef5", background=PRI, thickness=10)

            self.P = None
            self.mejor = None
            self.hist = None
            self.st = None
            self.iter = None
            self.corriendo = False
            self.detener = False
            self.base = None
            self.log_lineas = []
            self.exp_lineas = []
            self.exp_corriendo = False
            self.tab_datos = 0
            self.anim = None
            self.w = {}
            self.vista = {"modo": "Por sección", "sel": 0}

            lado = tk.Frame(self, bg=SIDE, width=220)
            lado.pack(side="left", fill="y")
            lado.pack_propagate(False)
            tk.Label(lado, text="🧬 GenHorario", font=(F, 17, "bold"), fg="#fff", bg=SIDE).pack(anchor="w", padx=20, pady=(26, 2))
            tk.Label(lado, text="Algoritmo genético para\nhorarios académicos", font=(F, 9), fg="#a5b4fc",
                     bg=SIDE, justify="left").pack(anchor="w", padx=20, pady=(0, 22))
            self.nav = {}
            for k, t in [("inicio", "🏠   Inicio"), ("datos", "📋   Datos (editar)"), ("restricciones", "⚖   Restricciones"),
                         ("generar", "⚡   Generar"), ("horario", "📅   Horario"), ("experimentos", "🧪   Experimentos")]:
                b = tk.Button(lado, text=t, anchor="w", font=(F, 11), fg="#c7d2fe", bg=SIDE, bd=0, relief="flat",
                              activebackground=SIDE2, activeforeground="#fff", padx=22, pady=11, cursor="hand2",
                              highlightthickness=0,
                              command=lambda k=k: self.ir(k))
                b.pack(fill="x")
                self.nav[k] = b
            tk.Label(lado, text="Ingeniería de Sistemas\nProyecto · 6.º ciclo", font=(F, 9), fg="#818cf8",
                     bg=SIDE, justify="left").pack(side="bottom", anchor="w", padx=20, pady=22)
            self.main = tk.Frame(self, bg=BG)
            self.main.pack(side="left", fill="both", expand=True)
            self.ir("inicio")

        # navegación
        def ir(self, k):
            if self.anim:
                self.after_cancel(self.anim)
                self.anim = None
            for w in self.main.winfo_children():
                w.destroy()
            self.w = {}
            self.pagina = k
            for n, b in self.nav.items():
                b.configure(bg=SIDE2 if n == k else SIDE, fg="#ffffff" if n == k else "#c7d2fe")
            getattr(self, "p_" + k)()

        def encabezado(self, parent, titulo, sub):
            f = tk.Frame(parent, bg=BG)
            f.pack(fill="x", padx=28, pady=(22, 14))
            izq = tk.Frame(f, bg=BG)
            izq.pack(side="left", fill="x", expand=True)
            L(izq, titulo, 19, True, bg=BG).pack(anchor="w")
            L(izq, sub, 10, fg=MUT, bg=BG).pack(anchor="w")
            return f

        def kpi(self, parent, titulo, valor, color=INK):
            c_ = card(parent)
            L(c_, titulo, 9, True, fg=MUT).pack(anchor="w", padx=14, pady=(10, 0))
            v = L(c_, valor, 18, True, fg=color)
            v.pack(anchor="w", padx=14, pady=(0, 10))
            return c_, v

        # INICIO
        def p_inicio(self):
            sc = Scroll(self.main)
            sc.pack(fill="both", expand=True)
            r = sc.inner
            P = Problema()
            hero = tk.Canvas(r, height=280, highlightthickness=0, bg=SIDE)
            hero.pack(fill="x", padx=28, pady=(24, 0))
            genes = [[random.randrange(13) for _ in range(12)] for _ in range(3)]
            est = {"fit": 0.2}

            def dibujar(e=None):
                hero.delete("all")
                W, H = hero.winfo_width(), 280
                if W < 100:
                    return
                for i in range(60):
                    hero.create_rectangle(W * i / 60, 0, W * (i + 1) / 60 + 1, H,
                                          fill=mezcla("#1e1b4b", "#5b21b6", i / 60), width=0)
                hero.create_text(36, 38, anchor="w", text="🧬  Proyecto · Algoritmo genético · 6.º ciclo",
                                 fill="#c7d2fe", font=(F, 10, "bold"))
                hero.create_text(36, 88, anchor="w", text="Horarios académicos que", fill="#fff", font=(F, 27, "bold"))
                hero.create_text(36, 132, anchor="w", text="evolucionan solos", fill="#d8b4fe", font=(F, 27, "bold"))
                hero.create_text(36, 172, anchor="nw", width=W * 0.5,
                                 text="Cada horario es un cromosoma. En cada generación sobreviven los que rompen "
                                      "menos restricciones: disponibilidad de los docentes, ambientes, ciclos y turnos.",
                                 fill="#c7d2fe", font=(F, 11))
                x0 = W * 0.6
                ancho = W - x0 - 36
                g = ancho / 12
                for fila, et in enumerate(["Padre A", "Padre B", "Hijo (cruce + mutación)"]):
                    y = 52 + fila * 64
                    hero.create_text(x0, y - 13, anchor="w", text=et, fill="#c7d2fe", font=(F, 9, "bold"))
                    for j in range(12):
                        hero.create_rectangle(x0 + j * g + 2, y, x0 + (j + 1) * g - 2, y + 26,
                                              fill=col(genes[fila][j]), width=0, tags=f"g{fila}_{j}")
                hero.create_rectangle(x0, 238, x0 + ancho, 246, fill="#3b3486", width=0)
                hero.create_rectangle(x0, 238, x0 + ancho * est["fit"], 246, fill="#34d399", width=0, tags="fit")
                hero.create_text(x0, 262, anchor="w", text="Lunes – Sábado · 7:00 – 22:00", fill="#c7d2fe", font=(F, 9))
                hero.create_text(x0 + ancho, 262, anchor="e", text=f"{len(P.sesiones)} genes por cromosoma",
                                 fill="#c7d2fe", font=(F, 9))

            def animar():
                try:
                    j = random.randrange(12)
                    genes[2][j] = genes[random.randrange(2)][j] if random.random() < 0.8 else random.randrange(13)
                    hero.itemconfigure(f"g2_{j}", fill=col(genes[2][j]))
                    est["fit"] = 0.15 if est["fit"] >= 0.95 else est["fit"] + 0.04
                    W = hero.winfo_width()
                    x0 = W * 0.6
                    hero.coords("fit", x0, 238, x0 + (W - x0 - 36) * est["fit"], 246)
                    self.anim = self.after(350, animar)
                except tk.TclError:
                    pass

            hero.bind("<Configure>", dibujar)
            self.anim = self.after(600, animar)

            stats = tk.Frame(r, bg=BG)
            stats.pack(fill="x", padx=28, pady=16)
            act = sum(x["activa"] for x in RESTRICCIONES.values()) + sum(x.get("activa", True) for x in todas_las_condiciones())
            for i, (t, v) in enumerate([("Docentes", len(DOCENTES)), ("Cursos", len(CURSOS)),
                                        ("Secciones", len(P.grupos)),
                                        ("Aulas y laboratorios", len(AMBIENTES)),
                                        ("Bloques (genes)", len(P.sesiones)), ("Restricciones activas", act)]):
                stats.columnconfigure(i, weight=1, uniform="s")
                c_, _ = self.kpi(stats, t, v)
                c_.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))

            bot = tk.Frame(r, bg=BG)
            bot.pack(fill="x", padx=28)
            B(bot, "⚡  Generar horario", lambda: self.ir("generar"), pri=True).pack(side="left")
            B(bot, "＋  Agregar condiciones", lambda: self.ir("restricciones")).pack(side="left", padx=10)
            B(bot, "📋  Agregar docentes, cursos y ambientes", lambda: self.ir("datos")).pack(side="left")

            L(r, "Lo que nos dijo la entrevista", 15, True, bg=BG).pack(anchor="w", padx=28, pady=(26, 0))
            L(r, "Las reglas reales con las que la escuela arma su horario.", 10, fg=MUT, bg=BG).pack(anchor="w", padx=28)
            g = tk.Frame(r, bg=BG)
            g.pack(fill="x", padx=28, pady=12)
            tarjetas = [
                ("👩‍🏫  Docente", "#eef2ff", ["TC: 7:00 – 17:00, sin pasar sus horas por día",
                                             "Franja formativa (p. ej. 10:00 los de ingeniería)",
                                             "Cargo (director de escuela): no se le programa cuando cumple en otro lado",
                                             "Carga especial: días libres", "TP: solo en la disponibilidad que entrega"]),
                ("📚  Cursos", "#fef3c7", ["Ciclos impares en la mañana", "Ciclos pares en la tarde",
                                          "Algunos cursos tienen excepción", "Hay horarios fijos que no se tocan"]),
                ("🏫  Ambiente", "#dcfce7", ["Laboratorios para los cursos de carrera",
                                            "Aulas para estudios generales", "Máximo 36 alumnos por sección",
                                            "El curso se dicta completo (HT + HP de la malla)"]),
                ("🎓  Alumno", "#fce7f3", ["El horario se arma por ciclo y sección (A, B, C…)",
                                          "Cada sección tiene su horario fijo, sin cruces",
                                          "Sin docente → “Docente por confirmar”",
                                          "Si reprueba, prioridad a los cursos anteriores"]),
            ]
            for i, (t, fondo, items) in enumerate(tarjetas):
                g.columnconfigure(i, weight=1, uniform="t")
                c_ = card(g)
                c_.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
                L(c_, t, 12, True, bg=fondo).pack(fill="x", ipady=6, ipadx=12)
                labs = []
                for it in items:
                    lab = L(c_, "•  " + it, 9, wraplength=200)
                    lab.pack(anchor="w", padx=14, pady=2)
                    labs.append(lab)
                ajustar(c_, labs)
                tk.Frame(c_, bg=CARD, height=10).pack()

            L(r, "¿Cómo funciona?", 15, True, bg=BG).pack(anchor="w", padx=28, pady=(18, 0))
            g2 = tk.Frame(r, bg=BG)
            g2.pack(fill="x", padx=28, pady=(12, 28))
            pasos = [("1", "Población inicial", "Cada bloque de un curso en una sección es un gen (día, hora, ambiente). Se colocan en orden aleatorio en posiciones libres."),
                     ("2", "Aptitud", "f(x) = −penalización. Cada restricción dura rota resta 1000; las blandas, su peso."),
                     ("3", "Evolución", "Torneo de 3, cruce de un punto (0.85), mutación por reubicación 0.05 por gen y elitismo de 2."),
                     ("4", "Parada", "Máximo de generaciones o early stopping si no mejora en N generaciones.")]
            for i, (n, t, d) in enumerate(pasos):
                g2.columnconfigure(i, weight=1, uniform="p")
                c_ = card(g2)
                c_.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
                tk.Label(c_, text=n, font=(F, 10, "bold"), fg="#fff", bg=PRI, width=3).pack(anchor="w", padx=14, pady=(14, 6))
                L(c_, t, 11, True).pack(anchor="w", padx=14)
                lab = L(c_, d, 9, fg=MUT, wraplength=200)
                lab.pack(anchor="w", padx=14, pady=(2, 14))
                ajustar(c_, [lab])

        # DATOS (agregar, editar, eliminar)
        def p_datos(self):
            h = self.encabezado(self.main, "Datos de la escuela",
                                "Agrega, edita o elimina docentes, cursos y ambientes. "
                                "Los cambios se guardan solos en datos_escuela.json.")
            B(h, "↺  Restablecer datos de ejemplo", self.restablecer).pack(side="right")
            nb = ttk.Notebook(self.main)
            nb.pack(fill="both", expand=True, padx=28, pady=(0, 24))

            def barra(parent, nuevo, editar, eliminar, texto):
                bar = tk.Frame(parent, bg=CARD)
                bar.pack(fill="x", padx=12, pady=(12, 0))
                B(bar, "＋  " + texto, nuevo, pri=True).pack(side="left")
                B(bar, "✎  Editar", editar).pack(side="left", padx=8)
                B(bar, "🗑  Eliminar", eliminar).pack(side="left")
                L(bar, "Doble clic en una fila para editarla", 9, fg=MUT).pack(side="right")

            def seleccion(tv):
                s_ = tv.selection()
                if not s_:
                    messagebox.showinfo("Datos", "Primero selecciona una fila.")
                    return None
                return s_[0]

            # Docentes
            f = tk.Frame(nb, bg=CARD)
            nb.add(f, text=f"Docentes ({len(DOCENTES)})")
            cols = ("nombre", "tipo", "max", "horas", "nota")
            tv = None
            barra(f, lambda: self.form_docente(None),
                  lambda: (lambda i: i and self.form_docente(i))(seleccion(tv)),
                  lambda: (lambda i: i and self.eliminar("docente", i))(seleccion(tv)), "Nuevo docente")
            cont = tk.Frame(f, bg=CARD)
            cont.pack(fill="both", expand=True)
            der = tk.Frame(cont, bg=CARD)
            der.pack(side="right", fill="y", padx=12, pady=12)
            tv = ttk.Treeview(cont, columns=cols, show="headings")
            tv.pack(side="left", fill="both", expand=True, padx=(12, 6), pady=12)
            for c_, t, w in zip(cols, ["Docente", "Tipo", "Máx. h/día", "Horas asignadas", "Carga / nota"],
                                [190, 60, 80, 110, 260]):
                tv.heading(c_, text=t)
                tv.column(c_, width=w, anchor="w")
            for d in DOCENTES:
                tv.insert("", "end", iid=d["id"], values=(d["nombre"], d["tipo"], d["max_dia"],
                                                          f"{horas_docente(d['id'])} h/sem", d["nota"]))
            titulo = L(der, "Disponibilidad", 11, True)
            titulo.pack(anchor="w")
            cvd = tk.Canvas(der, width=340, height=30 + NS * 22, bg=CARD, highlightthickness=0)
            cvd.pack()
            L(der, "■ verde = disponible   ■ gris = no disponible", 9, fg=MUT).pack(anchor="w", pady=(6, 0))

            def ver(e=None):
                s_ = tv.selection()
                if not s_:
                    return
                d = next(x for x in DOCENTES if x["id"] == s_[0])
                titulo.configure(text=f"Disponibilidad\n{d['nombre']}")
                dibujar_disp(cvd, d["disp"])

            tv.bind("<<TreeviewSelect>>", ver)
            tv.bind("<Double-1>", lambda e: tv.selection() and self.form_docente(tv.selection()[0]))
            if DOCENTES:
                tv.selection_set(DOCENTES[0]["id"])
                ver()

            # Cursos
            f2 = tk.Frame(nb, bg=CARD)
            nb.add(f2, text=f"Cursos ({len(CURSOS)})")
            cols = ("ciclo", "codigo", "sigla", "nombre", "horas", "bloques", "amb", "secs", "reglas")
            tv2 = ttk.Treeview(f2, columns=cols, show="headings")
            barra(f2, lambda: self.form_curso(None),
                  lambda: (lambda i: i and self.form_curso(i))(seleccion(tv2)),
                  lambda: (lambda i: i and self.eliminar("curso", i))(seleccion(tv2)), "Nuevo curso")
            for c_, t, w in zip(cols, ["Ciclo", "Código", "Sigla", "Curso", "Horas (HT+HP)", "Bloques", "Ambiente",
                                       "Secciones y docentes", "Reglas"],
                                [95, 105, 50, 250, 105, 65, 90, 380, 160]):
                tv2.heading(c_, text=t)
                tv2.column(c_, width=w, minwidth=40, anchor="w", stretch=False)
            for cu in sorted(CURSOS, key=lambda x: (x["ciclo"], x["nombre"])):
                fijos = [f"{sx['sec']}: {DC[sx['fijo'][0]]} {sx['fijo'][1]}:00" for sx in cu["secciones"] if sx.get("fijo")]
                reglas = ("Excepción de turno  " if cu["excepcion"] else "") + \
                         (f"🔒 Fijo {', '.join(fijos)}" if fijos else "")
                secs = "  ·  ".join(f"{sx['sec']}: {nombre_docente(sx['docente'], corto=True)}" for sx in cu["secciones"])
                tv2.insert("", "end", iid=cu["id"], values=(
                    f"{ROM[cu['ciclo']]} ({'mañana' if cu['ciclo'] % 2 else 'tarde'})", cu.get("codigo", ""),
                    cu["sigla"], cu["nombre"], f"{cu['ht']} + {cu['hp']} = {horas_curso(cu)} h",
                    " + ".join(map(str, bloques_curso(cu))), "Laboratorio" if cu["ambiente"] == "lab" else "Aula",
                    f"{len(cu['secciones'])} → {secs}", reglas))
            xs = ttk.Scrollbar(f2, orient="horizontal", command=tv2.xview)
            tv2.configure(xscrollcommand=xs.set)
            xs.pack(side="bottom", fill="x", padx=12, pady=(0, 10))
            tv2.pack(fill="both", expand=True, padx=12, pady=(12, 0))
            tv2.bind("<Double-1>", lambda e: tv2.selection() and self.form_curso(tv2.selection()[0]))

            # Ambientes
            f3 = tk.Frame(nb, bg=CARD)
            nb.add(f3, text=f"Ambientes ({len(AMBIENTES)})")
            tv3 = ttk.Treeview(f3, columns=("n", "t", "c"), show="headings")
            barra(f3, lambda: self.form_ambiente(None),
                  lambda: (lambda i: i and self.form_ambiente(i))(seleccion(tv3)),
                  lambda: (lambda i: i and self.eliminar("ambiente", i))(seleccion(tv3)), "Nuevo ambiente")
            for c_, t in zip(("n", "t", "c"), ["Ambiente", "Tipo", "Capacidad"]):
                tv3.heading(c_, text=t)
            for a in AMBIENTES:
                tv3.insert("", "end", iid=a["id"], values=(a["nombre"], "Laboratorio" if a["tipo"] == "lab" else "Aula",
                                                           f"{a['capacidad']} alumnos"))
            tv3.pack(fill="both", expand=True, padx=12, pady=12)
            tv3.bind("<Double-1>", lambda e: tv3.selection() and self.form_ambiente(tv3.selection()[0]))

            nb.select(self.tab_datos)
            nb.bind("<<NotebookTabChanged>>", lambda e: setattr(self, "tab_datos", nb.index(nb.select())))

        # utilidades de formularios
        def puede_editar(self):
            if self.corriendo:
                messagebox.showinfo("Datos", "Espera a que termine la generación del horario.")
                return False
            return True

        def dialogo(self, titulo):
            w = tk.Toplevel(self)
            w.title(titulo)
            w.configure(bg=CARD)
            w.transient(self)
            w.resizable(False, False)
            cuerpo = tk.Frame(w, bg=CARD)
            cuerpo.pack(fill="both", expand=True, padx=22, pady=(18, 8))
            L(cuerpo, titulo, 14, True).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 10))
            pie = tk.Frame(w, bg="#fafbfd", highlightbackground=LINE, highlightthickness=1)
            pie.pack(fill="x")
            def centrar():
                w.update_idletasks()
                x = self.winfo_rootx() + (self.winfo_width() - w.winfo_width()) // 2
                y = self.winfo_rooty() + max(20, (self.winfo_height() - w.winfo_height()) // 2)
                w.geometry(f"+{max(0, x)}+{max(0, y)}")
                w.grab_set()

            w.after(30, centrar)
            return w, cuerpo, pie

        def campo(self, cuerpo, fila, col_, texto, widget):
            L(cuerpo, texto, 9, True, fg=MUT).grid(row=fila, column=col_, sticky="w", pady=(6, 0), padx=(0, 12))
            widget.grid(row=fila + 1, column=col_, sticky="we", padx=(0, 12))
            return widget

        def datos_cambiados(self):
            guardar_datos()
            self.mejor = self.P = self.st = self.hist = self.base = None
            self.log_lineas = []
            self.ir("datos")

        def restablecer(self):
            if not self.puede_editar():
                return
            if messagebox.askyesno("Restablecer", "Se reemplazarán todos los docentes, cursos y ambientes "
                                                  "por los datos de ejemplo. ¿Continuar?"):
                restablecer_datos()
                self.datos_cambiados()

        def eliminar(self, tipo, id_):
            if not self.puede_editar():
                return
            if tipo == "docente":
                d = next(x for x in DOCENTES if x["id"] == id_)
                if not messagebox.askyesno("Eliminar docente", f"¿Eliminar a {d['nombre']}?\n\nSus cursos quedarán "
                                                               "como “Docente por confirmar”."):
                    return
                DOCENTES.remove(d)
                for cu in CURSOS:
                    for sx in cu["secciones"]:
                        if sx.get("docente") == id_:
                            sx["docente"] = ""
                quitar_condiciones_de(["docente"], id_)
            elif tipo == "curso":
                cu = next(x for x in CURSOS if x["id"] == id_)
                if not messagebox.askyesno("Eliminar curso", f"¿Eliminar el curso {cu['nombre']}?"):
                    return
                CURSOS.remove(cu)
                quitar_condiciones_de(["curso", "curso2"], id_)
            else:
                if len(AMBIENTES) == 1:
                    return messagebox.showwarning("Eliminar ambiente", "Debe quedar al menos un ambiente.")
                a = next(x for x in AMBIENTES if x["id"] == id_)
                if not messagebox.askyesno("Eliminar ambiente", f"¿Eliminar {a['nombre']}?"):
                    return
                AMBIENTES.remove(a)
                quitar_condiciones_de(["ambiente"], id_)
            self.datos_cambiados()

        # formulario: docente
        def form_docente(self, id_):
            if not self.puede_editar():
                return
            d0 = next(x for x in DOCENTES if x["id"] == id_) if id_ else \
                {"nombre": "", "tipo": "TC", "max_dia": 8, "nota": "", "disp": disponibilidad([(TODOS, 7, 17)])}
            disp = list(d0["disp"])
            w, cu_, pie = self.dialogo("Editar docente" if id_ else "Nuevo docente")
            nombre = self.campo(cu_, 1, 0, "Nombre", ttk.Entry(cu_, width=34))
            nombre.insert(0, d0["nombre"])
            tipo = self.campo(cu_, 1, 1, "Tipo", ttk.Combobox(cu_, values=["TC", "TP"], state="readonly", width=8))
            tipo.set(d0["tipo"])
            mx = self.campo(cu_, 1, 2, "Máx. horas por día", ttk.Spinbox(cu_, from_=1, to=NS, width=8))
            mx.set(d0["max_dia"])
            nota = self.campo(cu_, 3, 0, "Carga / nota (cargo, franja formativa, día libre…)", ttk.Entry(cu_))
            nota.insert(0, d0["nota"])
            nota.grid(columnspan=3, sticky="we")

            L(cu_, "Disponibilidad: haz clic o arrastra sobre la grilla para marcar o desmarcar", 9, True,
              fg=MUT).grid(row=5, column=0, columnspan=3, sticky="w", pady=(14, 4))
            herr = tk.Frame(cu_, bg=CARD)
            herr.grid(row=6, column=0, columnspan=3, sticky="w")
            cv = tk.Canvas(cu_, width=340, height=30 + NS * 22, bg=CARD, highlightthickness=0, cursor="hand2")
            cv.grid(row=8, column=0, columnspan=3, sticky="w", pady=6)

            def pintar():
                dibujar_disp(cv, disp)

            def preset(v):
                disp[:] = disponibilidad([(TODOS, 7, 17)]) if v == "tc" else ([1] * SL if v == "todo" else [0] * SL)
                pintar()

            B(herr, "Horario TC (7–17)", lambda: preset("tc")).pack(side="left")
            B(herr, "Todo", lambda: preset("todo")).pack(side="left", padx=6)
            B(herr, "Limpiar", lambda: preset("nada")).pack(side="left")
            blq = tk.Frame(cu_, bg="#f8fafc")
            blq.grid(row=7, column=0, columnspan=3, sticky="we", pady=(8, 0))
            dia = ttk.Combobox(blq, values=["Todos los días"] + DIAS, state="readonly", width=14)
            dia.current(0)
            dia.pack(side="left", padx=6, pady=6)
            L(blq, "de", 9, bg="#f8fafc").pack(side="left")
            hd = ttk.Combobox(blq, values=[f"{h}:00" for h in range(H0, H0 + NS)], state="readonly", width=6)
            hd.current(3)
            hd.pack(side="left", padx=4)
            L(blq, "a", 9, bg="#f8fafc").pack(side="left")
            hh = ttk.Combobox(blq, values=[f"{h}:00" for h in range(H0 + 1, H0 + NS + 1)], state="readonly", width=6)
            hh.current(4)
            hh.pack(side="left", padx=4)

            def rango(valor):
                x, y = H0 + hd.current(), H0 + 1 + hh.current()
                dias = TODOS if dia.current() == 0 else [dia.current() - 1]
                for dd in dias:
                    for h_ in range(x, y):
                        disp[dd * NS + h_ - H0] = valor
                pintar()

            B(blq, "Bloquear", lambda: rango(0)).pack(side="left", padx=4)
            B(blq, "Habilitar", lambda: rango(1)).pack(side="left", padx=(0, 6))
            estado = {"v": None}

            def celda(e):
                j, h_ = int((e.x - 52) // 47), int((e.y - 30) // 22)
                return j * NS + h_ if 0 <= j < 6 and 0 <= h_ < NS and e.x >= 52 and e.y >= 30 else None

            def clic(e):
                c2 = celda(e)
                if c2 is not None:
                    estado["v"] = 0 if disp[c2] else 1
                    disp[c2] = estado["v"]
                    pintar()

            def arrastre(e):
                c2 = celda(e)
                if c2 is not None and estado["v"] is not None and disp[c2] != estado["v"]:
                    disp[c2] = estado["v"]
                    pintar()

            cv.bind("<Button-1>", clic)
            cv.bind("<B1-Motion>", arrastre)
            pintar()

            def guardar():
                n = nombre.get().strip()
                if not n:
                    return messagebox.showwarning("Docente", "Escribe el nombre del docente.", parent=w)
                try:
                    m = max(1, int(mx.get()))
                except ValueError:
                    return messagebox.showwarning("Docente", "El máximo de horas debe ser un número.", parent=w)
                datos = {"nombre": n, "tipo": tipo.get(), "max_dia": m, "nota": nota.get().strip(), "disp": list(disp)}
                if id_:
                    d0.update(datos)
                else:
                    DOCENTES.append({"id": nuevo_id("D", DOCENTES), **datos})
                w.destroy()
                self.datos_cambiados()

            B(pie, "Guardar", guardar, pri=True).pack(side="right", padx=16, pady=12)
            B(pie, "Cancelar", w.destroy).pack(side="right", pady=12)

        # formulario: curso
        def form_curso(self, id_):
            if not self.puede_editar():
                return
            c0 = next(x for x in CURSOS if x["id"] == id_) if id_ else \
                curso("", "", "", "", 6, 2, 4, "lab", [seccion(l, "", 30) for l in "AB"])
            secs = copy.deepcopy(c0["secciones"]) or [seccion("A")]
            w, cu_, pie = self.dialogo("Editar curso" if id_ else "Nuevo curso")

            MF = "#eef2ff"
            mf = tk.Frame(cu_, bg=MF)
            mf.grid(row=1, column=0, columnspan=4, sticky="we", pady=(0, 6))
            L(mf, "📘 Cargar desde la malla:", 9, True, bg=MF).pack(side="left", padx=8, pady=8)
            malla_cb = ttk.Combobox(mf, values=[f"{ROM[m[0]]} · {nombre_malla(m[2])}  ({m[4]}+{m[5]} h)" for m in MALLA],
                                    state="readonly", width=60)
            malla_cb.pack(side="left", padx=(0, 8), pady=8)

            nombre = self.campo(cu_, 2, 0, "Nombre del curso", ttk.Entry(cu_, width=44))
            nombre.insert(0, c0["nombre"])
            nombre.grid(columnspan=2, sticky="we")
            sigla = self.campo(cu_, 2, 2, "Sigla (para la grilla)", ttk.Entry(cu_, width=10))
            sigla.insert(0, c0["sigla"])
            codigo = self.campo(cu_, 2, 3, "Código", ttk.Entry(cu_, width=16))
            codigo.insert(0, c0.get("codigo", ""))
            ciclos = [f"Ciclo {ROM[i]} ({'impar · mañana' if i % 2 else 'par · tarde'})" for i in range(1, 11)]
            ciclo = self.campo(cu_, 4, 0, "Ciclo", ttk.Combobox(cu_, values=ciclos, state="readonly", width=24))
            ciclo.current(c0["ciclo"] - 1)
            ht = self.campo(cu_, 4, 1, "Horas de teoría (HT)", ttk.Spinbox(cu_, from_=0, to=8, width=8))
            ht.set(c0["ht"])
            hp = self.campo(cu_, 4, 2, "Horas de práctica (HP)", ttk.Spinbox(cu_, from_=0, to=8, width=8))
            hp.set(c0["hp"])
            amb = self.campo(cu_, 4, 3, "Ambiente", ttk.Combobox(cu_, values=["Laboratorio", "Aula"],
                                                               state="readonly", width=14))
            amb.current(0 if c0["ambiente"] == "lab" else 1)
            bloq = self.campo(cu_, 6, 0, "División en bloques (vacío = automática)", ttk.Entry(cu_, width=14))
            bloq.insert(0, c0.get("bloques", ""))
            info = L(cu_, "", 9, fg=MUT)
            info.grid(row=7, column=1, columnspan=3, sticky="w")

            def actualizar_info(e=None):
                try:
                    total = int(ht.get()) + int(hp.get())
                except ValueError:
                    return
                auto = " + ".join(map(str, bloques(total)))
                info.configure(text=f"El curso se dicta completo: {total} h por semana a cada sección. "
                                    f"Automático: {auto}  (o escribe p. ej. 2+2+2)")

            for x in (ht, hp):
                x.configure(command=actualizar_info)
                x.bind("<KeyRelease>", actualizar_info)
            actualizar_info()

            exc = tk.BooleanVar(value=c0["excepcion"])
            tk.Checkbutton(cu_, text="Excepción de turno (puede dictarse fuera del turno de su ciclo)",
                           variable=exc, bg=CARD, activebackground=CARD, font=(F, 9)).grid(
                row=8, column=0, columnspan=4, sticky="w", pady=(10, 0))

            def de_malla(e=None):
                m = MALLA[malla_cb.current()]
                n = nombre_malla(m[2])
                nombre.delete(0, "end")
                nombre.insert(0, n)
                sigla.delete(0, "end")
                sigla.insert(0, sigla_auto(n))
                codigo.delete(0, "end")
                codigo.insert(0, m[1])
                ciclo.current(m[0] - 1)
                ht.set(m[4])
                hp.set(m[5])
                amb.current(1 if m[6] == "G" or m[5] == 0 else 0)
                exc.set(m[6] == "G")
                bloq.delete(0, "end")
                actualizar_info()

            malla_cb.bind("<<ComboboxSelected>>", de_malla)

            SF = "#f8fafc"
            cab = tk.Frame(cu_, bg=CARD)
            cab.grid(row=9, column=0, columnspan=4, sticky="we", pady=(14, 4))
            L(cab, "Secciones", 11, True).pack(side="left")
            L(cab, "   Número de secciones:", 9, fg=MUT).pack(side="left")
            nsec = ttk.Spinbox(cab, from_=1, to=len(LETRAS), width=5)
            nsec.set(len(secs))
            nsec.pack(side="left", padx=6)
            L(cab, "Cada sección recibe el curso completo y tiene su propio horario.", 9, fg=MUT).pack(side="left", padx=8)
            tabla = tk.Frame(cu_, bg=SF, highlightbackground=LINE, highlightthickness=1)
            tabla.grid(row=10, column=0, columnspan=4, sticky="we")
            docs = [("", "Docente por confirmar")] + [(d["id"], d["nombre"]) for d in DOCENTES]
            ids = [x[0] for x in docs]
            filas = []

            def leer():
                for sx, (dcb, al, fd, fh) in zip(secs, filas):
                    sx["docente"] = ids[max(0, dcb.current())]
                    try:
                        sx["alumnos"] = max(1, min(36, int(al.get())))
                    except ValueError:
                        pass
                    sx["fijo"] = [fd.current() - 1, H0 + fh.current()] if fd.current() > 0 else None

            def armar():
                for x in tabla.winfo_children():
                    x.destroy()
                filas.clear()
                for j, t in enumerate(["Sección", "Docente", "Alumnos (máx. 36)", "🔒 Horario fijo (opcional)", ""]):
                    L(tabla, t, 9, True, fg=MUT, bg=SF).grid(row=0, column=j, sticky="w", padx=8, pady=(6, 2))
                for i, sx in enumerate(secs):
                    L(tabla, sx["sec"], 12, True, fg=PRI, bg=SF).grid(row=i + 1, column=0, padx=(18, 8), pady=3)
                    dcb = ttk.Combobox(tabla, values=[x[1] for x in docs], state="readonly", width=32)
                    dcb.current(ids.index(sx["docente"]) if sx["docente"] in ids else 0)
                    dcb.grid(row=i + 1, column=1, padx=8, pady=3)
                    al = ttk.Spinbox(tabla, from_=1, to=36, width=6)
                    al.set(sx["alumnos"])
                    al.grid(row=i + 1, column=2, padx=8, pady=3, sticky="w")
                    fd = ttk.Combobox(tabla, values=["Sin horario fijo"] + DIAS, state="readonly", width=15)
                    fd.current(sx["fijo"][0] + 1 if sx.get("fijo") else 0)
                    fd.grid(row=i + 1, column=3, padx=8, pady=3, sticky="w")
                    fh = ttk.Combobox(tabla, values=[f"{h}:00" for h in range(H0, H0 + NS)], state="readonly", width=7)
                    fh.current(sx["fijo"][1] - H0 if sx.get("fijo") else 1)
                    fh.grid(row=i + 1, column=4, padx=(0, 8), pady=3, sticky="w")
                    filas.append((dcb, al, fd, fh))
                tk.Frame(tabla, bg=SF, height=6).grid(row=len(secs) + 1, column=0)

            def cambiar_n(e=None):
                try:
                    n = max(1, min(len(LETRAS), int(nsec.get())))
                except ValueError:
                    return
                if n == len(secs):
                    return
                leer()
                usadas = {sx["sec"] for sx in secs}
                while len(secs) < n:
                    letra = next(l for l in LETRAS if l not in usadas)
                    usadas.add(letra)
                    secs.append(seccion(letra, "", secs[-1]["alumnos"] if secs else 30))
                del secs[n:]
                armar()

            nsec.configure(command=cambiar_n)
            nsec.bind("<KeyRelease>", cambiar_n)
            armar()

            def guardar():
                leer()
                n = nombre.get().strip()
                if not n:
                    return messagebox.showwarning("Curso", "Escribe el nombre del curso.", parent=w)
                try:
                    t_, p_ = int(ht.get()), int(hp.get())
                except ValueError:
                    return messagebox.showwarning("Curso", "Las horas deben ser números.", parent=w)
                if t_ < 0 or p_ < 0 or t_ + p_ == 0:
                    return messagebox.showwarning("Curso", "El curso debe tener horas (HT + HP mayor que 0).", parent=w)
                b_txt = bloq.get().replace(" ", "")
                if b_txt:
                    try:
                        b_ = [int(x) for x in b_txt.split("+")]
                    except ValueError:
                        b_ = []
                    if not b_ or min(b_) < 1 or max(b_) > NS or sum(b_) != t_ + p_:
                        return messagebox.showwarning("Curso", f"Los bloques deben ser números separados por + "
                                                               f"que sumen {t_ + p_} h (p. ej. 3+3).", parent=w)
                sg = sigla.get().strip().upper() or sigla_auto(n)
                datos = curso(id_ or nuevo_id("C", CURSOS), codigo.get().strip(), sg, n, ciclo.current() + 1, t_, p_,
                              "lab" if amb.current() == 0 else "aula", copy.deepcopy(secs), exc.get(), b_txt)
                primero = bloques_curso(datos)[0]
                for sx in secs:
                    if sx["fijo"] and sx["fijo"][1] - H0 + primero > NS:
                        return messagebox.showwarning("Curso", f"El horario fijo de la sección {sx['sec']} termina "
                                                               f"después de las {H0 + NS}:00.", parent=w)
                if id_:
                    c0.update(datos)
                else:
                    CURSOS.append(datos)
                w.destroy()
                self.datos_cambiados()

            B(pie, "Guardar", guardar, pri=True).pack(side="right", padx=16, pady=12)
            B(pie, "Cancelar", w.destroy).pack(side="right", pady=12)

        # formulario: ambiente
        def form_ambiente(self, id_):
            if not self.puede_editar():
                return
            a0 = next(x for x in AMBIENTES if x["id"] == id_) if id_ else {"nombre": "", "tipo": "aula", "capacidad": 36}
            w, cu_, pie = self.dialogo("Editar ambiente" if id_ else "Nuevo ambiente")
            nombre = self.campo(cu_, 1, 0, "Nombre", ttk.Entry(cu_, width=30))
            nombre.insert(0, a0["nombre"])
            tipo = self.campo(cu_, 1, 1, "Tipo", ttk.Combobox(cu_, values=["Aula", "Laboratorio"], state="readonly", width=12))
            tipo.current(0 if a0["tipo"] == "aula" else 1)
            cap = self.campo(cu_, 1, 2, "Capacidad (máx. 36)", ttk.Spinbox(cu_, from_=1, to=36, width=8))
            cap.set(a0["capacidad"])

            def guardar():
                n = nombre.get().strip()
                if not n:
                    return messagebox.showwarning("Ambiente", "Escribe el nombre del ambiente.", parent=w)
                try:
                    c2 = max(1, min(36, int(cap.get())))
                except ValueError:
                    return messagebox.showwarning("Ambiente", "La capacidad debe ser un número.", parent=w)
                datos = {"nombre": n, "tipo": "aula" if tipo.current() == 0 else "lab", "capacidad": c2}
                if id_:
                    a0.update(datos)
                else:
                    AMBIENTES.append({"id": nuevo_id("A", AMBIENTES), **datos})
                w.destroy()
                self.datos_cambiados()

            B(pie, "Guardar", guardar, pri=True).pack(side="right", padx=16, pady=12)
            B(pie, "Cancelar", w.destroy).pack(side="right", pady=12)

        # RESTRICCIONES
        def p_restricciones(self):
            sc = Scroll(self.main)
            sc.pack(fill="both", expand=True)
            r = sc.inner
            self.encabezado(r, "Restricciones",
                            "Duras: no se pueden romper (cada una resta 1000 a la aptitud). Blandas: se intentan cumplir según su peso.")
            cuerpo = tk.Frame(r, bg=BG)
            cuerpo.pack(fill="both", expand=True, padx=28, pady=(0, 24))
            cuerpo.columnconfigure(0, weight=1, uniform="c")
            cuerpo.columnconfigure(1, weight=1, uniform="c")

            izq = card(cuerpo)
            izq.grid(row=0, column=0, sticky="nsew", padx=(0, 12))
            L(izq, "Restricciones de la entrevista", 12, True).pack(anchor="w", padx=16, pady=(14, 8))
            for k, R in RESTRICCIONES.items():
                fila = card(izq)
                fila.pack(fill="x", padx=14, pady=3)
                v = tk.BooleanVar(value=R["activa"])
                tk.Checkbutton(fila, variable=v, bg=CARD, activebackground=CARD,
                               command=lambda k=k, v=v: RESTRICCIONES[k].update(activa=v.get())).pack(side="left", padx=6)
                peso = ttk.Spinbox(fila, from_=1, to=1000, width=6)
                peso.set(R["peso"] or 100)
                tipo = ttk.Combobox(fila, values=["Dura", "Blanda"], width=7, state="readonly")
                tipo.set("Dura" if R["dura"] else "Blanda")

                def cambio(e=None, k=k, tipo=tipo, peso=peso):
                    R_ = RESTRICCIONES[k]
                    R_["dura"] = tipo.get() == "Dura"
                    try:
                        R_["peso"] = max(1, int(peso.get()))
                    except ValueError:
                        pass
                    peso.configure(state="disabled" if R_["dura"] else "normal")

                tipo.bind("<<ComboboxSelected>>", cambio)
                peso.bind("<KeyRelease>", cambio)
                peso.configure(command=cambio, state="disabled" if R["dura"] else "normal")
                peso.pack(side="right", padx=8)
                tipo.pack(side="right")
                lab = L(fila, R["nombre"], 10, wraplength=200)
                lab.pack(side="left", fill="x", expand=True, pady=9)
                ajustar(fila, [lab], margen=230)

            fila = tk.Frame(izq, bg=CARD)
            fila.pack(fill="x", padx=16, pady=(12, 4))
            L(fila, "Corte mañana / tarde:", 10, True).pack(side="left")
            corte = ttk.Combobox(fila, values=["12", "13", "14"], width=5, state="readonly")
            corte.set(str(CORTE_TURNO))

            def cambiar_corte(e=None):
                global CORTE_TURNO
                CORTE_TURNO = int(corte.get())

            corte.bind("<<ComboboxSelected>>", cambiar_corte)
            corte.pack(side="left", padx=8)
            nota = tk.Frame(izq, bg="#eef2ff")
            nota.pack(fill="x", padx=14, pady=(8, 16))
            L(nota, "🔒 Horarios fijos: el gen queda bloqueado y no se mueve.\n"
                    "🕓 Docente por confirmar: el curso igual recibe horario.", 9, fg="#3730a3",
              bg="#eef2ff").pack(anchor="w", padx=12, pady=10)

            der = tk.Frame(cuerpo, bg=BG)
            der.grid(row=0, column=1, sticky="nsew")
            FB = "#fafaff"
            ad = card(der, bg=FB, borde="#a5b4fc", grosor=2)
            ad.pack(fill="x")
            L(ad, "＋  Agregar más condiciones", 13, True, bg=FB, fg=PRI).pack(anchor="w", padx=16, pady=(14, 0))
            L(ad, "Elige el tipo, completa los datos y decide si es dura o blanda.", 9, fg=MUT, bg=FB).pack(anchor="w", padx=16)
            tipos = list(TIPOS_CONDICION)
            cb = ttk.Combobox(ad, values=[TIPOS_CONDICION[t]["nombre"] for t in tipos], state="readonly")
            cb.current(0)
            cb.pack(fill="x", padx=16, pady=10)
            campos_f = tk.Frame(ad, bg=FB)
            campos_f.pack(fill="x", padx=16)
            sel = {}
            horas = [(h, f"{h}:00") for h in range(H0, H0 + NS + 1)]
            etiquetas = {"docente": "Docente", "curso": "Curso", "curso2": "Con el curso", "ciclo": "Ciclo",
                         "dia": "Día", "dia_o_todos": "Día", "desde": "Desde", "hasta": "Hasta",
                         "maximo": "Máximo de horas", "turno": "Turno", "ambiente": "Ambiente"}

            def opciones(campo):
                if campo == "docente":
                    return [(d["id"], d["nombre"]) for d in DOCENTES]
                if campo in ("curso", "curso2"):
                    return [(x["id"], f"{ROM[x['ciclo']]} · {x['nombre']}") for x in CURSOS]
                if campo == "ciclo":
                    return [(x, f"Ciclo {ROM[x]}") for x in sorted({x['ciclo'] for x in CURSOS})]
                if campo == "dia":
                    return list(enumerate(DIAS))
                if campo == "dia_o_todos":
                    return [(-1, "Todos los días")] + list(enumerate(DIAS))
                if campo == "desde":
                    return horas[:-1]
                if campo == "hasta":
                    return horas[1:]
                if campo == "turno":
                    return [("m", "Mañana"), ("t", "Tarde / noche")]
                if campo == "ambiente":
                    return [(a["id"], a["nombre"]) for a in AMBIENTES]
                return []

            def armar(e=None):
                for w in campos_f.winfo_children():
                    w.destroy()
                sel.clear()
                for i, campo in enumerate(TIPOS_CONDICION[tipos[cb.current()]]["campos"]):
                    L(campos_f, etiquetas[campo], 9, True, fg=MUT, bg=FB).grid(row=i, column=0, sticky="w", pady=3)
                    if campo == "maximo":
                        w = ttk.Spinbox(campos_f, from_=1, to=NS, width=8)
                        w.set(4)
                        sel[campo] = (None, w)
                    else:
                        ops = opciones(campo)
                        w = ttk.Combobox(campos_f, values=[o[1] for o in ops], state="readonly")
                        w.current(len(ops) - 1 if campo == "hasta" else (1 if campo == "curso2" and len(ops) > 1 else 0))
                        sel[campo] = (ops, w)
                    w.grid(row=i, column=1, sticky="we", padx=(10, 0), pady=3)
                campos_f.columnconfigure(1, weight=1)

            cb.bind("<<ComboboxSelected>>", armar)
            armar()
            fila = tk.Frame(ad, bg=FB)
            fila.pack(fill="x", padx=16, pady=12)
            dura = tk.BooleanVar(value=False)
            tk.Radiobutton(fila, text="Blanda", variable=dura, value=False, bg=FB, activebackground=FB).pack(side="left")
            tk.Radiobutton(fila, text="Dura", variable=dura, value=True, bg=FB, activebackground=FB).pack(side="left")
            L(fila, "Peso", 9, bg=FB).pack(side="left", padx=(12, 4))
            pw = ttk.Spinbox(fila, from_=1, to=500, width=6)
            pw.set(30)
            pw.pack(side="left")

            lista_card = card(der)
            lista_card.pack(fill="x", pady=12)
            L(lista_card, "Condiciones agregadas", 12, True).pack(anchor="w", padx=16, pady=(14, 6))
            lb = tk.Listbox(lista_card, height=7, font=(F, 10), bd=0, highlightthickness=1,
                            highlightbackground=LINE, selectbackground="#e0e7ff", selectforeground=INK, activestyle="none")
            lb.pack(fill="x", padx=16)

            def refrescar():
                lb.delete(0, "end")
                for i, cond in enumerate(todas_las_condiciones()):
                    origen = "código" if i < len(CONDICIONES_EXTRA) else "interfaz"
                    tipo_t = "DURA" if cond["dura"] else f"blanda · peso {cond['peso']}"
                    lb.insert("end", f"  {texto_condicion(cond)}   [{tipo_t}] ({origen})")

            def agregar():
                cond = {"tipo": tipos[cb.current()]}
                for campo, (ops, w) in sel.items():
                    if ops is None:
                        try:
                            cond["maximo"] = max(1, int(w.get()))
                        except ValueError:
                            return messagebox.showwarning("Condición", "Escribe un número válido.")
                    else:
                        cond["dia" if campo == "dia_o_todos" else campo] = ops[w.current()][0]
                if "desde" in cond and cond["hasta"] <= cond["desde"]:
                    return messagebox.showwarning("Condición", "“Hasta” debe ser mayor que “Desde”.")
                if cond.get("curso2") and cond["curso2"] == cond.get("curso"):
                    return messagebox.showwarning("Condición", "Elige dos cursos diferentes.")
                cond["dura"] = dura.get()
                try:
                    cond["peso"] = 0 if cond["dura"] else max(1, int(pw.get()))
                except ValueError:
                    cond["peso"] = 30
                cond["activa"] = True
                CONDICIONES_MENU.append(cond)
                guardar_condiciones(CONDICIONES_MENU)
                refrescar()

            def quitar():
                s_ = lb.curselection()
                if not s_:
                    return
                i = s_[0] - len(CONDICIONES_EXTRA)
                if i < 0:
                    return messagebox.showinfo("Condición", "Esta condición está escrita en el código "
                                                            "(CONDICIONES_EXTRA). Quítala desde ahí.")
                CONDICIONES_MENU.pop(i)
                guardar_condiciones(CONDICIONES_MENU)
                refrescar()

            B(fila, "Agregar condición", agregar, pri=True).pack(side="right")
            fb = tk.Frame(lista_card, bg=CARD)
            fb.pack(fill="x", padx=16, pady=12)
            B(fb, "Quitar seleccionada", quitar).pack(side="left")
            L(fb, "Se guardan en condiciones_extra.json", 9, fg=MUT).pack(side="right")
            refrescar()

            ayuda = card(der)
            ayuda.pack(fill="x")
            L(ayuda, "¿Necesitas un tipo de condición nuevo?", 11, True).pack(anchor="w", padx=16, pady=(12, 2))
            L(ayuda, "Agrégalo en la sección 4 del código: escribe una función que cuente las horas que rompen "
                     "la regla y regístrala en TIPOS_CONDICION. Aparecerá sola en esta lista.", 9, fg=MUT,
              wraplength=460).pack(anchor="w", padx=16)
            cod = tk.Text(ayuda, height=9, font=(MONO, 9), bg="#0f172a", fg="#e2e8f0", bd=0, padx=10, pady=8)
            cod.insert("1.0", 'def _lab_solo_tarde(horario, cond):\n'
                              '    return sum(1 for s, d, h, a in horario\n'
                              '               if AMBIENTES[a]["id"] == cond["ambiente"] and h < 13)\n\n'
                              'TIPOS_CONDICION["lab_solo_tarde"] = {\n'
                              '    "nombre": "Laboratorio solo en la tarde",\n'
                              '    "campos": ["ambiente"],\n'
                              '    "funcion": _lab_solo_tarde,\n}')
            cod.configure(state="disabled")
            cod.pack(fill="x", padx=16, pady=(8, 16))

        # GENERAR
        def p_generar(self):
            self.encabezado(self.main, "Generar horario", "Ajusta los parámetros y mira cómo evoluciona la población.")
            cuerpo = tk.Frame(self.main, bg=BG)
            cuerpo.pack(fill="both", expand=True, padx=28, pady=(0, 20))
            izq = card(cuerpo, width=290)
            izq.pack(side="left", fill="y")
            izq.pack_propagate(False)
            L(izq, "Parámetros", 12, True).pack(anchor="w", padx=16, pady=(14, 6))
            self.w["params"] = {}
            for k, t in [("poblacion", "Tamaño de la población"), ("generaciones", "Máximo de generaciones"),
                         ("paciencia", "Paciencia (early stopping)"), ("prob_cruce", "Probabilidad de cruce"),
                         ("prob_mutacion", "Probabilidad de mutación (por gen)"), ("elitismo", "Elitismo"),
                         ("torneo", "Tamaño del torneo"), ("semilla", "Semilla (vacío = aleatoria)")]:
                L(izq, t, 9, True, fg=MUT).pack(anchor="w", padx=16)
                e = ttk.Entry(izq)
                e.insert(0, "" if PARAMETROS_AG[k] is None else str(PARAMETROS_AG[k]))
                e.pack(fill="x", padx=16, pady=(0, 6))
                self.w["params"][k] = e
            L(izq, "Tipo de cruce", 9, True, fg=MUT).pack(anchor="w", padx=16)
            tc = ttk.Combobox(izq, values=["un_punto", "dos_puntos", "uniforme"], state="readonly")
            tc.set(PARAMETROS_AG["tipo_cruce"])
            tc.pack(fill="x", padx=16, pady=(0, 12))
            self.w["tc"] = tc
            self.w["btn"] = B(izq, "■  Detener" if self.corriendo else "⚡  Generar horario",
                              self.parar if self.corriendo else self.correr, pri=True)
            self.w["btn"].pack(fill="x", padx=16, pady=4)

            der = tk.Frame(cuerpo, bg=BG)
            der.pack(side="left", fill="both", expand=True, padx=(16, 0))
            k = tk.Frame(der, bg=BG)
            k.pack(fill="x")
            for i, (clave, t) in enumerate([("kgen", "Generación"), ("kdur", "Conflictos duros"),
                                            ("kbla", "Penalización blanda"), ("kapt", "Mejor aptitud")]):
                k.columnconfigure(i, weight=1, uniform="k")
                c_, v = self.kpi(k, t, "—")
                c_.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))
                self.w[clave] = v
            self.w["prog"] = ttk.Progressbar(der, maximum=100)
            self.w["prog"].pack(fill="x", pady=12)
            gc = card(der)
            gc.pack(fill="x")
            L(gc, "Convergencia del algoritmo genético", 11, True).pack(anchor="w", padx=14, pady=(10, 0))
            cv = tk.Canvas(gc, height=220, bg=CARD, highlightthickness=0)
            cv.pack(fill="x", padx=8, pady=8)
            cv.bind("<Configure>", lambda e: dibujar_convergencia(cv, self.st["historial"] if self.st else None))
            self.w["chart"] = cv
            fila = tk.Frame(der, bg=BG)
            fila.pack(fill="x", pady=(12, 4))
            L(fila, "Registro de la evolución", 11, True, bg=BG).pack(side="left")
            self.w["fin"] = tk.Frame(fila, bg=BG)
            self.w["fin"].pack(side="right")
            log = ScrolledText(der, height=8, font=(MONO, 9), bd=0, highlightthickness=1, highlightbackground=LINE)
            log.pack(fill="both", expand=True)
            log.insert("end", "\n".join(self.log_lineas[-400:]))
            log.see("end")
            self.w["log"] = log
            if self.st:
                self.actualizar_vista()
            if self.mejor is not None and not self.corriendo:
                self.mostrar_fin()

        def escribir_log(self, texto):
            self.log_lineas.append(texto)
            if self.pagina == "generar" and "log" in self.w:
                try:
                    self.w["log"].insert("end", texto + "\n")
                    self.w["log"].see("end")
                except tk.TclError:
                    pass

        def correr(self):
            p = dict(PARAMETROS_AG)
            try:
                for k, e in self.w["params"].items():
                    v = e.get().strip()
                    if k == "semilla":
                        p[k] = int(v) if v else None
                    elif k in ("prob_cruce", "prob_mutacion"):
                        p[k] = float(v)
                        if not 0 <= p[k] <= 1:
                            raise ValueError
                    else:
                        p[k] = int(v)
                        if p[k] < (0 if k == "elitismo" else 1):
                            raise ValueError
            except ValueError:
                return messagebox.showerror("Parámetros", "Revisa los valores: deben ser números válidos "
                                                          "(las probabilidades van de 0 a 1).")
            p["poblacion"] = max(4, p["poblacion"])
            p["torneo"] = max(2, p["torneo"])
            p["elitismo"] = min(p["elitismo"], p["poblacion"] - 1)
            p["tipo_cruce"] = self.w["tc"].get()
            p["log"] = False
            PARAMETROS_AG.update(p)
            self.P = Problema()
            if not self.P.sesiones or not AMBIENTES:
                return messagebox.showwarning("Generar", "Agrega al menos un curso con horas y un ambiente.")
            self.iter = evolucionar(self.P, p)
            self.corriendo, self.detener = True, False
            self.mejor, self.base, self.st = None, None, None
            self.t0 = time.time()
            self.log_lineas = []
            self.w["log"].delete("1.0", "end")
            for w in self.w["fin"].winfo_children():
                w.destroy()
            self.escribir_log(f"Población={p['poblacion']} | generaciones={p['generaciones']} | paciencia={p['paciencia']} | "
                              f"cruce={p['tipo_cruce']} ({p['prob_cruce']}) | mutación={p['prob_mutacion']} | "
                              f"elitismo={p['elitismo']} | torneo={p['torneo']}")
            self.escribir_log("=" * 96)
            self.w["btn"].configure(text="■  Detener", command=self.parar)
            self.after(20, self.paso)

        def parar(self):
            self.detener = True

        def paso(self):
            if not self.corriendo:
                return
            t = time.time()
            try:
                while time.time() - t < 0.08:
                    st = next(self.iter)
                    self.st = st
                    marca = "  ← ¡Nueva mejor solución global!" if st["nueva_mejor"] else ""
                    self.escribir_log(f"Generación {st['gen']:>4} | mejor aptitud {aptitud(st['mejor_apt']):>8} | "
                                      f"promedio {-st['promedio']:>10.1f} | duras {st['mejor_apt'][1]:>3} | "
                                      f"sin mejora {st['sin_mejora']}/{st['paciencia']}{marca}")
                    if st["motivo"]:
                        break
            except StopIteration:
                pass
            self.actualizar_vista()
            if self.detener and not self.st["motivo"]:
                self.st["motivo"] = "detenido por el usuario"
            if self.st["motivo"]:
                return self.terminar()
            self.after(1, self.paso)

        def actualizar_vista(self):
            if self.pagina != "generar" or not self.st:
                return
            try:
                st = self.st
                self.w["kgen"].configure(text=f"{st['gen']} / {st['G']}")
                d = st["mejor_apt"][1]
                self.w["kdur"].configure(text=str(d), fg=OK if d == 0 else BAD)
                self.w["kbla"].configure(text=str(st["mejor_apt"][2]))
                self.w["kapt"].configure(text=str(aptitud(st["mejor_apt"])))
                self.w["prog"]["value"] = 100 if st["motivo"] else st["gen"] / st["G"] * 100
                dibujar_convergencia(self.w["chart"], st["historial"])
            except (tk.TclError, KeyError):
                pass

        def terminar(self):
            self.corriendo = False
            self.mejor, self.hist = self.st["mejor"], self.st["historial"]
            self.escribir_log("=" * 96)
            self.escribir_log(f"Parada en la generación {self.st['gen']}: {self.st['motivo']} "
                              f"· {time.time() - self.t0:.1f} s")
            self.escribir_log(f"MEJOR SOLUCIÓN: aptitud {aptitud(self.st['mejor_apt'])} · "
                              f"conflictos duros {self.st['mejor_apt'][1]} · penalización blanda {self.st['mejor_apt'][2]}")
            if self.pagina == "generar":
                try:
                    self.w["btn"].configure(text="⚡  Generar horario", command=self.correr)
                    self.mostrar_fin()
                except tk.TclError:
                    pass

        def mostrar_fin(self):
            for w in self.w["fin"].winfo_children():
                w.destroy()
            ok = evaluar(self.P, self.mejor)[1] == 0
            L(self.w["fin"], "✔ Horario sin conflictos duros" if ok else "⚠ Quedaron conflictos duros", 10, True,
              fg=OK if ok else BAD, bg=BG).pack(side="left", padx=10)
            B(self.w["fin"], "Ver horario →", lambda: self.ir("horario"), pri=True).pack(side="left")

        # HORARIO
        def p_horario(self):
            if self.mejor is None:
                self.encabezado(self.main, "Horario", "Todavía no hay un horario generado.")
                c_ = card(self.main)
                c_.pack(fill="x", padx=28)
                L(c_, "Ve a Generar y ejecuta el algoritmo genético.", 11).pack(side="left", padx=16, pady=16)
                B(c_, "⚡  Ir a Generar", lambda: self.ir("generar"), pri=True).pack(side="right", padx=16)
                return
            P, crom = self.P, self.mejor
            pen, duras, blandas, cnt, msgs, extra = evaluar(P, crom, detalle=True)
            if self.base is None:
                self.base = linea_base(P, 500)
            malas = sesiones_con_conflicto(P, crom)

            sc = Scroll(self.main)
            sc.pack(fill="both", expand=True)
            r = sc.inner
            h = self.encabezado(r, "Horario generado", f"Mejor cromosoma encontrado · {len(P.grupos)} secciones · {len(P.sesiones)} bloques (genes)")

            def csv_():
                ruta = exportar_csv(P, crom)
                if messagebox.askyesno("Exportado", f"Horario guardado en:\n{ruta}\n\n¿Abrirlo ahora?"):
                    abrir(ruta)

            def png_():
                ruta = grafica_convergencia(self.hist)
                if not ruta:
                    return messagebox.showinfo("Gráfica", "Instala matplotlib para guardar la gráfica:\n\npip install matplotlib")
                if messagebox.askyesno("Gráfica", f"Gráfica guardada en:\n{ruta}\n\n¿Abrirla ahora?"):
                    abrir(ruta)

            B(h, "📈  Guardar gráfica", png_).pack(side="right", padx=(8, 0))
            B(h, "📄  Exportar CSV (Excel)", csv_).pack(side="right")

            k = tk.Frame(r, bg=BG)
            k.pack(fill="x", padx=28)
            for i, (t, v, c2) in enumerate([("Conflictos duros", duras, OK if duras == 0 else BAD),
                                            ("Penalización blanda", blandas, INK),
                                            ("Aptitud (−penalización)", -pen, INK),
                                            ("Mejor de 500 horarios al azar", aptitud(self.base), MUT)]):
                k.columnconfigure(i, weight=1, uniform="k")
                c_, _ = self.kpi(k, t, v, c2)
                c_.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 10, 0))

            ctr = tk.Frame(r, bg=BG)
            ctr.pack(fill="x", padx=28, pady=14)
            MODOS = ["Por sección", "Por docente", "Por ambiente"]
            modo = ttk.Combobox(ctr, values=MODOS, state="readonly", width=14)
            modo.set(self.vista["modo"] if self.vista["modo"] in MODOS else MODOS[0])
            modo.pack(side="left")
            selc = ttk.Combobox(ctr, state="readonly", width=38)
            selc.pack(side="left", padx=10)
            L(ctr, "Cada sección (A, B, C…) es el horario fijo de un grupo de alumnos del ciclo.", 9,
              fg=MUT, bg=BG).pack(side="left", padx=8)

            def opciones():
                m = modo.get()
                if m == "Por sección":
                    return [(gx, P.nombre_grupo(gx)) for gx in range(len(P.grupos))]
                if m == "Por docente":
                    return [(i, d["nombre"]) for i, d in enumerate(DOCENTES)] + [(-1, "Docente por confirmar")]
                return [(i, a["nombre"]) for i, a in enumerate(AMBIENTES)]

            def cambio_modo(e=None):
                ops = opciones()
                selc.configure(values=[o[1] for o in ops])
                if ops:
                    selc.current(min(self.vista["sel"], len(ops) - 1) if e is None else 0)
                dibujar()

            RH, TW, HH = 40, 58, 32
            cv = tk.Canvas(r, height=HH + NS * RH + 2, bg=CARD, highlightthickness=1, highlightbackground=LINE)
            cv.pack(fill="x", padx=28)
            L(r, "Leyenda:  borde rojo = conflicto duro   ·   🔒 = horario fijo   ·   zona sombreada = turno del ciclo "
                 "(impar mañana, par tarde)   ·   naranja = docente por confirmar", 9, fg=MUT, bg=BG).pack(anchor="w", padx=28, pady=(6, 0))

            lc = card(r)
            lc.pack(fill="x", padx=28, pady=(14, 0))
            tit_lista = L(lc, "Cursos", 11, True)
            tit_lista.pack(anchor="w", padx=14, pady=(10, 4))
            tvh = ttk.Treeview(lc, columns=("curso", "sec", "doc", "hor", "h"), show="headings", height=6)
            for c_, t, w_ in zip(("curso", "sec", "doc", "hor", "h"),
                                 ["Curso", "Sección", "Docente", "Horario y ambiente", "Horas"],
                                 [300, 70, 230, 520, 60]):
                tvh.heading(c_, text=t)
                tvh.column(c_, width=w_, anchor="w")
            tvh.pack(fill="x", padx=14, pady=(0, 14))

            def lista(items):
                tvh.delete(*tvh.get_children())
                por = {}
                for o in items:
                    por.setdefault((o["s"]["ci"], o["s"]["seccion"]), []).append(o)
                filas_ = sorted(por.values(), key=lambda v: (v[0]["s"]["ciclo"], v[0]["s"]["curso"], v[0]["s"]["seccion"]))
                for v in filas_:
                    s = v[0]["s"]
                    v.sort(key=lambda o: (o["d"], o["h"]))
                    hor = "   ·   ".join(f"{DC[o['d']].upper()} {H0 + o['h']}:00–{H0 + o['h'] + o['s']['dur']}:00 "
                                         f"({AMBIENTES[o['r']]['nombre']})" for o in v)
                    doc = DOCENTES[s["doc"]]["nombre"] if s["doc"] >= 0 else "Docente por confirmar"
                    tvh.insert("", "end", values=(f"{ROM[s['ciclo']]} · {s['curso']}", s["seccion"], doc, hor,
                                                  sum(o["s"]["dur"] for o in v)))
                tvh.configure(height=max(1, len(filas_)))
                total = sum(o["s"]["dur"] for o in items)
                tit_lista.configure(text=f"Cursos de {selc.get()}  ·  {len(filas_)} cursos  ·  {total} h por semana")

            def dibujar(e=None):
                self.vista.update(modo=modo.get(), sel=max(0, selc.current()))
                ops = opciones()
                if not ops or selc.current() < 0:
                    return
                val = ops[selc.current()][0]
                m = modo.get()
                items = []
                for i, (s, (d, hh, rr)) in enumerate(zip(P.sesiones, crom)):
                    if m == "Por sección":
                        ok_ = s["gx"] == val
                    elif m == "Por docente":
                        ok_ = s["doc"] == val
                    else:
                        ok_ = rr == val
                    if ok_:
                        items.append({"i": i, "s": s, "d": d, "h": hh, "r": rr})
                lista(items)
                cv.delete("all")
                W = cv.winfo_width()
                if W < 100:
                    return
                cw = (W - TW) / 6
                if m == "Por sección":
                    a, b = (0, CORTE_TURNO - H0) if P.grupos[val][0] % 2 else (CORTE_TURNO - H0, NS)
                    cv.create_rectangle(TW, HH + a * RH, W, HH + b * RH, fill="#f5f3ff", width=0)
                for j, d in enumerate(DIAS):
                    cv.create_rectangle(TW + j * cw, 0, TW + (j + 1) * cw, HH, fill="#fafbfd", outline=LINE)
                    cv.create_text(TW + j * cw + cw / 2, HH / 2, text=d, font=(F, 10, "bold"), fill=INK)
                for hh in range(NS + 1):
                    y = HH + hh * RH
                    cv.create_line(TW, y, W, y, fill="#eef0f6")
                    if hh < NS:
                        cv.create_text(TW - 8, y + 10, text=f"{H0 + hh}:00", anchor="e", font=(F, 8), fill=MUT)
                for j in range(7):
                    cv.create_line(TW + j * cw, 0, TW + j * cw, HH + NS * RH, fill=LINE)
                for d in range(6):
                    dia = sorted([o for o in items if o["d"] == d], key=lambda o: (o["h"], -o["s"]["dur"]))
                    grupo_, fin = [], -1

                    def cerrar(gr):
                        n = max(o["lane"] for o in gr) + 1
                        for o in gr:
                            o["L"] = n

                    for o in dia:
                        if o["h"] >= fin and grupo_:
                            cerrar(grupo_)
                            grupo_, fin = [], -1
                        usados = {g_["lane"] for g_ in grupo_ if g_["h"] + g_["s"]["dur"] > o["h"]}
                        ln = 0
                        while ln in usados:
                            ln += 1
                        o["lane"] = ln
                        grupo_.append(o)
                        fin = max(fin, o["h"] + o["s"]["dur"])
                    if grupo_:
                        cerrar(grupo_)
                    for o in dia:
                        s = o["s"]
                        x0 = TW + d * cw + o["lane"] * cw / o["L"] + 2
                        x1 = TW + d * cw + (o["lane"] + 1) * cw / o["L"] - 2
                        y0, y1 = HH + o["h"] * RH + 2, HH + (o["h"] + s["dur"]) * RH - 2
                        mala = o["i"] in malas
                        cv.create_rectangle(x0, y0, x1, y1, fill=col(s["ci"], True),
                                            outline=BAD if mala else col(s["ci"]), width=2 if mala else 1)
                        cv.create_rectangle(x0, y0, x0 + 4, y1, fill=col(s["ci"]), width=0)
                        doc = DOCENTES[s["doc"]]["nombre"] if s["doc"] >= 0 else "Docente por confirmar"
                        txt = f"{s['sigla']} · Secc. {s['seccion']}{' 🔒' if s['fijo'] else ''}"
                        if m != "Por sección":
                            txt = f"{s['sigla']} · {ROM[s['ciclo']]}-{s['seccion']}{' 🔒' if s['fijo'] else ''}"
                        cv.create_text(x0 + 8, y0 + 4, anchor="nw", text=txt, font=(F, 8, "bold"),
                                       fill=col(s["ci"]), width=max(10, x1 - x0 - 10))
                        cv.create_text(x0 + 8, y0 + 20, anchor="nw", width=max(10, x1 - x0 - 10), font=(F, 8),
                                       fill=WARN if s["doc"] < 0 else "#334155",
                                       text=f"{s['curso'] + chr(10) if s['dur'] >= 3 else ''}{doc}\n{AMBIENTES[o['r']]['nombre']} · "
                                            f"{H0 + o['h']}:00–{H0 + o['h'] + s['dur']}:00")

            modo.bind("<<ComboboxSelected>>", cambio_modo)
            selc.bind("<<ComboboxSelected>>", dibujar)
            cv.bind("<Configure>", dibujar)
            cambio_modo(None)

            rep = tk.Frame(r, bg=BG)
            rep.pack(fill="x", padx=28, pady=16)
            rep.columnconfigure(0, weight=1, uniform="r")
            rep.columnconfigure(1, weight=1, uniform="r")
            c1 = card(rep)
            c1.grid(row=0, column=0, sticky="nsew", padx=(0, 10))
            L(c1, "Restricciones duras", 11, True).pack(anchor="w", padx=14, pady=(12, 6))
            duras_m = [m_ for m_ in msgs if RESTRICCIONES[m_[0]]["dura"]] + \
                      [(None, f"{texto_condicion(cd)}: {v}") for cd, v in extra if cd["dura"]]
            if not duras_m:
                L(c1, "✔ No hay conflictos duros.", 10, fg=OK).pack(anchor="w", padx=14, pady=(0, 14))
            for _, t in duras_m[:20]:
                L(c1, "✕ " + t, 9, fg=BAD, wraplength=480).pack(anchor="w", padx=14)
            c2_ = card(rep)
            c2_.grid(row=0, column=1, sticky="nsew")
            L(c2_, "Preferencias no cumplidas (blandas)", 11, True).pack(anchor="w", padx=14, pady=(12, 6))
            blandas_m = [f"{RESTRICCIONES[k_]['nombre']}: {v} h/casos" for k_, v in cnt.items()
                         if v and RESTRICCIONES[k_]["activa"] and not RESTRICCIONES[k_]["dura"]] + \
                        [f"{texto_condicion(cd)}: {v} h/casos" for cd, v in extra if not cd["dura"]]
            if not blandas_m:
                L(c2_, "✔ Todas las preferencias se cumplen.", 10, fg=OK).pack(anchor="w", padx=14, pady=(0, 14))
            for t in blandas_m:
                L(c2_, "• " + t, 9, fg=WARN, wraplength=480).pack(anchor="w", padx=14)
            tk.Frame(c1, bg=CARD, height=12).pack()
            tk.Frame(c2_, bg=CARD, height=12).pack()
            tk.Frame(r, bg=BG, height=12).pack()

        # EXPERIMENTOS
        def p_experimentos(self):
            self.encabezado(self.main, "Experimentos",
                                "Impacto de la población, el torneo, la mutación y el tipo de cruce (un parámetro a la vez).")
            ctr = tk.Frame(self.main, bg=BG)
            ctr.pack(fill="x", padx=28)
            ent = {}
            for k, t, v in [("gen", "Máx. generaciones", 200), ("pac", "Paciencia", 50), ("sem", "Semilla", 7)]:
                L(ctr, t, 9, True, fg=MUT, bg=BG).pack(side="left")
                e = ttk.Entry(ctr, width=7)
                e.insert(0, str(v))
                e.pack(side="left", padx=(6, 16))
                ent[k] = e
            q = queue.Queue()
            out = ScrolledText(self.main, font=(MONO, 9), bd=0, highlightthickness=1, highlightbackground=LINE)
            out.pack(fill="both", expand=True, padx=28, pady=14)
            out.insert("end", "\n".join(self.exp_lineas) if self.exp_lineas else
                       "Presiona “Ejecutar experimentos”. Tarda alrededor de 1 a 2 minutos.\n"
                       "Se guardan experimentos.csv y experimentos.png en la carpeta del programa.")
            self.w["out"] = out
            img = os.path.join(CARPETA, "experimentos.png")

            def poll():
                fin = False
                try:
                    while True:
                        m = q.get_nowait()
                        if m is None:
                            fin = True
                            break
                        self.exp_lineas.append(m)
                        if self.pagina == "experimentos":
                            try:
                                out.insert("end", m + "\n")
                                out.see("end")
                            except tk.TclError:
                                pass
                except queue.Empty:
                    pass
                if fin:
                    self.exp_corriendo = False
                    if self.pagina == "experimentos":
                        try:
                            btn.configure(text="🧪  Ejecutar experimentos", state="normal")
                            if os.path.exists(img):
                                ver_img.pack(side="left", padx=10)
                        except tk.TclError:
                            pass
                else:
                    self.after(150, poll)

            def correr():
                if self.exp_corriendo:
                    return
                try:
                    g, p_, s_ = int(ent["gen"].get()), int(ent["pac"].get()), int(ent["sem"].get())
                except ValueError:
                    return messagebox.showerror("Experimentos", "Escribe números válidos.")
                self.exp_corriendo = True
                self.exp_lineas = []
                out.delete("1.0", "end")
                btn.configure(text="⏳  Ejecutando…", state="disabled")

                def trabajo():
                    try:
                        experimentos(g, p_, s_, escribir=q.put)
                    except Exception as ex:
                        q.put(f"Error: {ex}")
                    q.put(None)

                threading.Thread(target=trabajo, daemon=True).start()
                self.after(150, poll)

            btn = B(ctr, "⏳  Ejecutando…" if self.exp_corriendo else "🧪  Ejecutar experimentos", correr, pri=True)
            btn.pack(side="left")
            ver_img = B(ctr, "📈  Ver gráfica comparativa", lambda: abrir(img))
            if self.exp_corriendo:
                btn.configure(state="disabled")
                self.after(150, poll)
            elif os.path.exists(img) and self.exp_lineas:
                ver_img.pack(side="left", padx=10)

    try:
        app = App()
    except tk.TclError:
        return False
    app.mainloop()
    return True


if __name__ == "__main__":
    if "--experimentos" in sys.argv:
        experimentos()
    elif "--auto" in sys.argv or "--log" in sys.argv:
        PARAMETROS_AG["log"] = "--log" in sys.argv
        inicio()
        generar(Problema())
    elif "--consola" in sys.argv or not iniciar_interfaz():
        try:
            menu()
        except (KeyboardInterrupt, EOFError):
            print(c("\n\n  ¡Hasta luego!\n", MORADO))
