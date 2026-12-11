# GenHorario – Generador de horarios académicos con algoritmo genético

Programa en Python que arma automáticamente los horarios de una escuela universitaria usando un **algoritmo genético**. Asigna a cada curso y sección un día, una hora y un ambiente (aula o laboratorio), respetando la disponibilidad de los docentes y evitando cruces.

Proyecto final del curso **Inteligencia Artificial** – Ingeniería de Sistemas y Computación, USAT (2026).

![Convergencia del algoritmo genético](capturas/convergencia.png)

## Funcionalidades

- Genera el horario de **cuatro ciclos (VI a IX)** con secciones A y B, de lunes a sábado de 7:00 a 22:00.
- **Interfaz gráfica** (Tkinter) y también **menú en consola**.
- Permite ver el horario por **docente, ambiente o ciclo**.
- Permite **agregar o quitar condiciones**, activar o desactivar restricciones y cambiar su peso.
- Permite **editar los datos**: docentes, cursos y ambientes.
- Permite **configurar los parámetros** del algoritmo: población, generaciones, tipo de cruce, mutación, elitismo y torneo.
- **Exporta** el horario a CSV (para abrirlo en Excel) y guarda la gráfica de convergencia.
- Incluye un **modo de experimentos** que compara distintos parámetros del algoritmo.

## Cómo funciona el algoritmo genético

- **Gen:** un bloque de clase de un curso en una sección → (día, hora, ambiente).
- **Cromosoma:** el horario completo.
- **Aptitud:** `f(x) = -(conflictos duros × 1000 + Σ penalizaciones blandas × peso)`. Lo ideal es 0.
- **Operadores:** selección por torneo, cruce (un punto, dos puntos o uniforme), mutación por gen y elitismo.
- **Parada temprana:** se detiene si pasan muchas generaciones sin mejora.

### Restricciones

| Tipo | Restricción |
| --- | --- |
| Dura | Un docente dicta una sola clase a la vez |
| Dura | Respetar la disponibilidad del docente (tiempo completo / tiempo parcial) |
| Dura | Máximo de horas por día del docente |
| Dura | Un ambiente con una sola clase a la vez |
| Dura | Capacidad (máx. 36) y tipo de ambiente (aula / laboratorio) |
| Dura | Sin cruces dentro de la misma sección |
| Blanda | Ciclos impares en la mañana y pares en la tarde |
| Blanda | Prioridad a los cursos del ciclo anterior |
| Blanda | Repartir los bloques de un curso en días distintos |
| Blanda | Evitar horas muertas |

## Requisitos

- Python 3.8 o superior (Tkinter ya viene incluido en Python para Windows)
- Opcional, para las gráficas: `pip install matplotlib`

## Cómo ejecutarlo

```
git clone https://github.com/JeritzaMotta/GenHorario.git
cd GenHorario
python horario_genetico.py
```

| Comando | Qué hace |
| --- | --- |
| `python horario_genetico.py` | Abre la interfaz gráfica |
| `python horario_genetico.py --consola` | Menú en consola |
| `python horario_genetico.py --auto` | Genera y muestra un horario directamente |
| `python horario_genetico.py --log` | Igual que `--auto`, mostrando cada generación |
| `python horario_genetico.py --experimentos` | Compara parámetros del algoritmo |

> Los docentes, cursos y ambientes incluidos son datos de ejemplo.

## Autores

Proyecto en equipo del curso Inteligencia Artificial – USAT.

- Jeritza Motta Nima – [@JeritzaMotta](https://github.com/JeritzaMotta)
- José Chapoñan Silva
