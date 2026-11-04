#!/usr/bin/env python3
"""MiniSQLite - SQLite-ի փոքր ուսումնական տարբերակ։

Գործարկում՝  python3 minisqlite.py [ֆայլի_անուն.json]
Տվյալները պահվում են JSON ֆայլում (լռելյայն՝ database.json)։

Ֆայլի կառուցվածքը՝
{
  "tables": {
    "students": {
      "columns": [{"name": "id", "type": "INTEGER"}, {"name": "name", "type": "TEXT"}],
      "rows": [[1, "Ani"], [2, "Aram"]]
    }
  }
}
"""

import json
import os
import re
import sys

DEFAULT_DB_FILE = "database.json"
TYPES = ("INTEGER", "TEXT")
NAME_RE = r"[A-Za-z0-9_]+"

HELP_TEXT = """Աջակցվող հրամաններ (յուրաքանչյուրը մեկ տողով և ավարտվում է ';'-ով).

  CREATE TABLE students (id INTEGER, name TEXT, age INTEGER);
  INSERT INTO students VALUES (1, 'Ani', 20);
  SELECT * FROM students;
  SELECT * FROM students WHERE id = 1;
  UPDATE students SET age = 21 WHERE id = 1;
  DELETE FROM students WHERE id = 2;

Ծառայողական հրամաններ.
  .help     ցուցադրել այս ցանկը
  .tables   ցուցադրել աղյուսակների անունները
  .schema   ցուցադրել աղյուսակների կառուցվածքը
  .exit     ավարտել աշխատանքը

Տվյալների տեսակներ՝ INTEGER (ամբողջ թիվ), TEXT (տեքստ՝ մեկ չակերտների մեջ)։
WHERE-ում աջակցվում է միայն մեկ սյունակի հավասարություն՝ id = 1 կամ name = 'Ani'։"""


class DBError(Exception):
    """Օգտատիրոջը ցուցադրվող սխալ։ Այն չի փակում ծրագիրը։"""


# ---------------------------------------------------------------------------
# Ֆայլից բեռնում և պահպանում
# ---------------------------------------------------------------------------

def load_db(path):
    """Բեռնում է բազան ֆայլից։ Եթե ֆայլը չկա, ստեղծում է դատարկ բազա։"""
    if not os.path.exists(path):
        db = {"tables": {}}
        save_db(path, db)
        return db
    try:
        with open(path, "r", encoding="utf-8") as f:
            db = json.load(f)
        if not isinstance(db, dict) or "tables" not in db:
            raise ValueError("սխալ կառուցվածք")
        return db
    except (ValueError, OSError) as e:
        print(f"Սխալ՝ '{path}' ֆայլը չհաջողվեց կարդալ ({e}).")
        print("Ֆայլը չի փոփոխվել։ Ուղղեք այն կամ ջնջեք և նորից գործարկեք։")
        sys.exit(1)


def save_db(path, db):
    """Պահպանում է բազան։ Սկզբում գրում է ժամանակավոր ֆայլի մեջ, հետո
    փոխարինում է հիմնականը, որպեսզի ընդհատման դեպքում ֆայլը չվնասվի։"""
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


# ---------------------------------------------------------------------------
# Օգնող ֆունկցիաներ
# ---------------------------------------------------------------------------

def find_table_name(db, name):
    """Գտնում է աղյուսակը առանց մեծատառ/փոքրատառ տարբերության։"""
    for existing in db["tables"]:
        if existing.lower() == name.lower():
            return existing
    return None


def get_table(db, name):
    real = find_table_name(db, name)
    if real is None:
        raise DBError(f"'{name}' աղյուսակը գոյություն չունի։")
    return real, db["tables"][real]


def col_index(table, table_name, col_name):
    """Վերադարձնում է սյունակի համարը (0-ից սկսած)։"""
    for i, col in enumerate(table["columns"]):
        if col["name"].lower() == col_name.lower():
            return i
    raise DBError(f"'{col_name}' սյունակը '{table_name}' աղյուսակում գոյություն չունի։")


def split_values(text):
    """Բաժանում է 'a', 2, 'b, c' տողը ստորակետերով՝ հաշվի առնելով, որ
    ստորակետը մեկ չակերտների ներսում բաժանարար չէ։"""
    parts, current, in_quote = [], "", False
    for ch in text:
        if ch == "'":
            in_quote = not in_quote
            current += ch
        elif ch == "," and not in_quote:
            parts.append(current.strip())
            current = ""
        else:
            current += ch
    if in_quote:
        raise DBError("Չփակված չակերտ. տեքստը պետք է լինի մեկ չակերտների մեջ՝ 'օրինակ'։")
    parts.append(current.strip())
    return parts


def parse_literal(token):
    """'Ani' -> "Ani" (str), 20 -> 20 (int)։"""
    if len(token) >= 2 and token.startswith("'") and token.endswith("'"):
        return token[1:-1]
    if re.fullmatch(r"-?\d+", token):
        return int(token)
    raise DBError(f"Անհասկանալի արժեք՝ {token}։ Տեքստը գրեք մեկ չակերտներով, թվերը՝ առանց։")


def check_type(value, col, context=""):
    """Ստուգում է՝ արժեքի տեսակը համապատասխանում է սյունակի տեսակին։"""
    ok = isinstance(value, int) if col["type"] == "INTEGER" else isinstance(value, str)
    if not ok:
        got = "տեքստ" if isinstance(value, str) else "ամբողջ թիվ"
        raise DBError(
            f"Տեսակի սխալ{context}. '{col['name']}' սյունակը {col['type']} է, "
            f"իսկ տրվել է {got}՝ {format_value(value)}։"
        )


def format_value(v):
    return f"'{v}'" if isinstance(v, str) else str(v)


def parse_where(where_text, table, table_name):
    """Վերլուծում է 'id = 1' պայմանը և վերադարձնում (սյունակի_համար, արժեք)։"""
    m = re.fullmatch(rf"\s*({NAME_RE})\s*=\s*(.+?)\s*", where_text)
    if not m:
        raise DBError("WHERE-ի սխալ կառուցվածք. աջակցվում է միայն՝ սյունակ = արժեք։")
    idx = col_index(table, table_name, m.group(1))
    value = parse_literal(m.group(2))
    check_type(value, table["columns"][idx], " WHERE պայմանում")
    return idx, value


def matching_row_numbers(table, table_name, where_text):
    """Վերադարձնում է պայմանին համապատասխանող տողերի համարները։
    Առանց WHERE՝ բոլոր տողերը։"""
    if where_text is None:
        return list(range(len(table["rows"])))
    idx, value = parse_where(where_text, table, table_name)
    return [i for i, row in enumerate(table["rows"]) if row[idx] == value]


def print_table(columns, rows):
    """Տպում է արդյունքը՝ հավասարեցված սյունակներով։"""
    headers = [c["name"] for c in columns]
    cells = [[str(v) for v in row] for row in rows]
    widths = [len(h) for h in headers]
    for row in cells:
        for i, cell in enumerate(row):
            widths[i] = max(widths[i], len(cell))

    def line(items):
        return " | ".join(item.ljust(widths[i]) for i, item in enumerate(items))

    print(line(headers))
    print("-+-".join("-" * w for w in widths))
    for row in cells:
        print(line(row))
    print(f"({len(rows)} գրառում)")


# ---------------------------------------------------------------------------
# SQL հրամանների կատարում
# ---------------------------------------------------------------------------

def do_create(db, m):
    name, cols_text = m.group(1), m.group(2)
    if find_table_name(db, name) is not None:
        raise DBError(f"'{name}' աղյուսակն արդեն գոյություն ունի։")
    columns, seen = [], set()
    for part in split_values(cols_text):
        cm = re.fullmatch(rf"({NAME_RE})\s+({NAME_RE})", part.strip())
        if not cm:
            raise DBError(f"Սյունակի սխալ նկարագրություն՝ '{part.strip()}'. օրինակ՝ name TEXT։")
        cname, ctype = cm.group(1), cm.group(2).upper()
        if ctype not in TYPES:
            raise DBError(f"Անհայտ տեսակ՝ {cm.group(2)}. աջակցվում են՝ INTEGER, TEXT։")
        if cname.lower() in seen:
            raise DBError(f"'{cname}' սյունակն կրկնվում է։")
        seen.add(cname.lower())
        columns.append({"name": cname, "type": ctype})
    db["tables"][name] = {"columns": columns, "rows": []}
    print(f"'{name}' աղյուսակը ստեղծվեց։")
    return True


def do_insert(db, m):
    tname, table = get_table(db, m.group(1))
    tokens = split_values(m.group(2))
    columns = table["columns"]
    if len(tokens) != len(columns):
        raise DBError(
            f"Արժեքների քանակը չի համապատասխանում. '{tname}' աղյուսակն ունի "
            f"{len(columns)} սյունակ, տրվել է {len(tokens)} արժեք։"
        )
    row = []
    for token, col in zip(tokens, columns):
        value = parse_literal(token)
        check_type(value, col)
        row.append(value)
    table["rows"].append(row)
    print("1 գրառում ավելացվեց։")
    return True


def do_select(db, m):
    tname, table = get_table(db, m.group(1))
    numbers = matching_row_numbers(table, tname, m.group(2))
    print_table(table["columns"], [table["rows"][i] for i in numbers])
    return False  # բազան չի փոխվել, պահպանել պետք չէ


def do_update(db, m):
    tname, table = get_table(db, m.group(1))
    set_idx = col_index(table, tname, m.group(2))
    new_value = parse_literal(m.group(3).strip())
    check_type(new_value, table["columns"][set_idx], " SET մասում")
    numbers = matching_row_numbers(table, tname, m.group(4))  # բոլոր ստուգումները՝ մինչև փոփոխելը
    for i in numbers:
        table["rows"][i][set_idx] = new_value
    print(f"{len(numbers)} գրառում փոփոխվեց։")
    return len(numbers) > 0


def do_delete(db, m):
    tname, table = get_table(db, m.group(1))
    numbers = set(matching_row_numbers(table, tname, m.group(2)))
    table["rows"] = [row for i, row in enumerate(table["rows"]) if i not in numbers]
    print(f"{len(numbers)} գրառում հեռացվեց։")
    return len(numbers) > 0


COMMANDS = [
    (re.compile(rf"CREATE\s+TABLE\s+({NAME_RE})\s*\((.*)\)\s*;", re.I | re.S), do_create),
    (re.compile(rf"INSERT\s+INTO\s+({NAME_RE})\s+VALUES\s*\((.*)\)\s*;", re.I | re.S), do_insert),
    (re.compile(rf"SELECT\s+\*\s+FROM\s+({NAME_RE})(?:\s+WHERE\s+(.+?))?\s*;", re.I), do_select),
    (re.compile(rf"UPDATE\s+({NAME_RE})\s+SET\s+({NAME_RE})\s*=\s*(.+?)(?:\s+WHERE\s+(.+?))?\s*;", re.I),
     do_update),
    (re.compile(rf"DELETE\s+FROM\s+({NAME_RE})(?:\s+WHERE\s+(.+?))?\s*;", re.I), do_delete),
]


def execute_sql(db, path, line):
    """Վերլուծում է հրամանը, կատարում է և (եթե անհրաժեշտ է) պահպանում։"""
    if not line.endswith(";"):
        raise DBError("Հրամանը պետք է ավարտվի ';' նշանով։")
    for pattern, handler in COMMANDS:
        m = pattern.fullmatch(line)
        if m:
            changed = handler(db, m)
            if changed:
                save_db(path, db)
            return
    first = line.split(None, 1)[0].upper() if line.split() else ""
    if first in ("CREATE", "INSERT", "SELECT", "UPDATE", "DELETE"):
        raise DBError(f"{first} հրամանի կառուցվածքը սխալ է։ Տես՝ .help")
    raise DBError("Անհայտ հրաման։ Գրեք .help")


def execute_dot(db, line):
    """Ծառայողական հրամաններ։ Վերադարձնում է False, եթե պետք է դուրս գալ։"""
    cmd = line.lower()
    if cmd == ".exit":
        return False
    if cmd == ".help":
        print(HELP_TEXT)
    elif cmd == ".tables":
        if db["tables"]:
            print("\n".join(db["tables"]))
        else:
            print("(աղյուսակներ չկան)")
    elif cmd == ".schema":
        for name, t in db["tables"].items():
            cols = ", ".join(f"{c['name']} {c['type']}" for c in t["columns"])
            print(f"{name} ({cols})")
        if not db["tables"]:
            print("(աղյուսակներ չկան)")
    else:
        raise DBError(f"Անհայտ ծառայողական հրաման՝ {line}. Գրեք .help")
    return True


def main():
    path = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_DB_FILE
    db = load_db(path)

    print("MiniSQLite")
    print("Type .help for help.\n")

    buffer = []

    while True:
        try:
            prompt = "minidb> " if not buffer else "    ... "
            line = input(prompt).strip()

        except EOFError:
            print()
            break

        except KeyboardInterrupt:
            print("\n(դուրս գալու համար գրեք .exit)")
            buffer.clear()
            continue

        if not line:
            continue

        if not buffer and line.startswith("."):
            try:
                if not execute_dot(db, line):
                    break
            except DBError as e:
                print(f"Սխալ՝ {e}")
            continue

        buffer.append(line)

        if not line.endswith(";"):
            continue

        command = " ".join(buffer)
        buffer.clear()

        try:
            execute_sql(db, path, command)

        except DBError as e:
            print(f"Սխալ՝ {e}")
            db = load_db(path)

        except OSError as e:
            print(f"Սխալ՝ ֆայլը չհաջողվեց պահպանել ({e}).")
            db = load_db(path)


if __name__ == "__main__":
    main()
