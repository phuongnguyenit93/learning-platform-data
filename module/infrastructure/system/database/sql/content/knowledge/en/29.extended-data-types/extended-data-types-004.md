# Extracting Typed Values from JSON

A JSON column can store many kinds of information within a single document:

```json
{
  "order_id": 1001,
  "total": 120.50,
  "paid": true,
  "created_at": "2026-08-01",
  "customer": {"id": 27, "name": "An"},
  "items": [{"sku": "A", "qty": 2, "price": 60.25}],
  "note": null
}
```

A reader sees `total` as a number, `paid` as a boolean, `created_at` as a date-like value, and `items` as an array. Yet when using them in SQL, a crucial question arises: **what SQL data type does the extracted result have?**

For example, if `total` is extracted as the string `'120.50'` and compared with `'90'`, string comparison can yield a different answer than numeric comparison. If you cast `'N/A'` to `NUMERIC`, the SQL query errors out. If `note` is JSON `null`, an extraction operation can produce **SQL `NULL`** rather than a distinct JSON value.

The lesson **"Extracting Typed Values from JSON"**, part of the **Extended Data Types** chapter in the **Database SQL** module, explains how to extract JSON data and convert it into **properly typed SQL values**, while handling missing, inconsistent, and invalid data.

The content uses **PostgreSQL**, focusing on `json`/`jsonb`, the operators `->`, `->>`, `#>`, `#>>`, `jsonb_typeof`, SQL casting, array extraction, converting objects to records, and data validation techniques. Some techniques have conceptual equivalents in MySQL, SQL Server, and Oracle, though syntax is not identical.

> **Core principle:** JSON has **types inside the document**, while SQL has **types on query expressions**. You must identify both, validate input data, and cast only when the conversion is meaningful.

## 1. Distinguishing JSON types from SQL types

The JSON standard defines basic value types:

| JSON Type | Example | Meaning |
|---|---|---|
| Object | `{"id": 1}` | Set of key–value pairs |
| Array | `[1, 2, 3]` | Ordered list |
| String | `"120.50"` | Character string, even if contents look numeric |
| Number | `120.50` | JSON number |
| Boolean | `true`, `false` | JSON logical value |
| Null | `null` | JSON null value |

JSON **has no native date/time type**. The value `"2026-08-01"` is a **JSON string**, not a JSON date.

SQL, meanwhile, has types such as:

```text
text / varchar
integer / bigint / numeric
boolean
date / timestamp / timestamptz
json / jsonb
text[] / numeric[]
```

Suppose:

```sql
SELECT
    '{"total":120.50}'::jsonb -> 'total'  AS json_value,
    '{"total":120.50}'::jsonb ->> 'total' AS text_value;
```

Both expressions may display identically in a SQL client, yet their types differ:

```text
json_value → jsonb
text_value → text
```

### 1.1. Two questions to ask when extracting

1. **Is the source value a JSON number/string/boolean/object/array/null, or is the key missing?**
2. **Is the resulting SQL expression `jsonb`, `text`, `numeric`, `boolean`, or another type?**

Just because a value looks like `120.50` on screen **does not prove** it is a SQL number.

### 1.2. Conversion target

```text
JSON number 120.50
    ├─ ->  → jsonb scalar 120.50
    └─ ->> → text '120.50' → ::numeric → numeric 120.50

JSON string "120.50"
    ├─ ->  → jsonb string "120.50"
    └─ ->> → text '120.50' → ::numeric → numeric 120.50

JSON string "N/A"
    └─ ->> → text 'N/A' → ::numeric → CAST ERROR
```

**Being castable** does not mean **the data should be accepted**. An API requiring `total` to be a JSON number may need to reject `"120.50"` even though PostgreSQL can cast that string to a number.

## 2. `json` and `jsonb` in PostgreSQL

PostgreSQL has two types for storing JSON documents:

- **`json`:** stores syntax-checked JSON text. Formatting, key order, and duplicate keys in the text may remain preserved at the storage level.
- **`jsonb`:** stores a parsed binary representation suitable for querying, comparisons, containment (`@>`), and GIN indexes. `jsonb` does not preserve original text formatting or duplicate keys.

Example:

```sql
SELECT
    pg_typeof('{"a":1}'::json) AS json_sql_type,
    pg_typeof('{"a":1}'::jsonb) AS jsonb_sql_type;
```

### 2.1. When to choose `jsonb`?

For application data requiring filtering by keys, nested path access, containment checks, or GIN indexing, `jsonb` is usually the practical choice.

However, if the problem requires preserving **exact textual representation**—such as payloads for signature verification, raw logging, or inspecting original duplicate keys—do not assume `jsonb` preserves every character and key order.

### 2.2. Do not mistake `jsonb` for an enforced schema

A `jsonb` column can store:

```json
{"total": 120.50}
```

and:

```json
{"total": "N/A"}
```

in two different rows without additional constraints. `jsonb` verifies **syntactically valid JSON**, not that internal keys adhere to **the application's data-type contract**.

### 2.3. When to use fixed-type SQL columns?

If `total_amount` is a required field frequently used in monetary arithmetic, range queries, and exact constraints, a `NUMERIC(12,2)` SQL column is usually better suited to **hold the normalized value**.

JSON works well for flexible or extended attributes, without forcing every core field to be queried via JSON forever.

## 3. Extraction operators: `->`, `->>`, `#>`, `#>>`

Four operators are used constantly in PostgreSQL:

| Operator | Purpose | Resulting SQL type with `jsonb` |
|---|---|---|
| `doc -> 'key'` | Get object value at key | `jsonb` |
| `doc -> 0` | Get array element at index 0 | `jsonb` |
| `doc ->> 'key'` | Get key value as text | `text` |
| `doc ->> 0` | Get array element as text | `text` |
| `doc #> '{a,b}'` | Get value at multi-level path | `jsonb` |
| `doc #>> '{a,b}'` | Get value at multi-level path as text | `text` |

`#>` and `#>>` take a **`text[]` path**; `'{a,b}'` is PostgreSQL's array literal syntax.

### 3.1. Basic example

```sql
SELECT
    '{"id":101,"name":"An","vip":true}'::jsonb -> 'id'
        AS id_json,
    '{"id":101,"name":"An","vip":true}'::jsonb ->> 'id'
        AS id_text,
    '{"id":101,"name":"An","vip":true}'::jsonb -> 'vip'
        AS vip_json,
    '{"id":101,"name":"An","vip":true}'::jsonb ->> 'vip'
        AS vip_text;
```

Display forms:

```text
id_json  → 101   (jsonb)
id_text  → '101' (text)
vip_json → true  (jsonb)
vip_text → 'true' (text)
```

### 3.2. Checking types with `pg_typeof`

```sql
SELECT
    pg_typeof(('{"x":12}'::jsonb -> 'x')) AS with_arrow,
    pg_typeof(('{"x":12}'::jsonb ->> 'x')) AS with_double_arrow,
    pg_typeof((('{"x":12}'::jsonb ->> 'x')::integer))
        AS after_cast;
```

Result:

```text
with_arrow       jsonb
with_double_arrow text
after_cast       integer
```

### 3.3. When to use which operator?

**Need to traverse further into an object or array?** Keep JSON type using `->`/`#>`.

**Need to display as a string?** Use `->>`/`#>>`.

**Need numeric comparison, summing money, date filtering, or SQL boolean logic?** Extract and **cast safely**.

Never attempt `SUM(doc ->> 'total')`: `->>` returns `text`, and `SUM(text)` is not a valid numeric addition in PostgreSQL.

## 4. Practice dataset: valid JSON with heterogeneous types

Let's create a temporary table so examples never touch production tables:

```sql
CREATE TEMP TABLE json_lab_events (
    event_id INTEGER PRIMARY KEY,
    payload JSONB NOT NULL
);
```

Load data. It intentionally includes values that are **valid JSON yet violate business contracts** to practice safe casting.

```sql
INSERT INTO json_lab_events (event_id, payload)
VALUES
(1, '{
  "event_type":"checkout",
  "user":{"id":101,"name":"An","vip":true},
  "order":{
    "total":120.50,"currency":"VND",
    "created_at":"2026-08-01","paid":true,
    "items":[
      {"sku":"A","qty":2,"unit_price":30.25},
      {"sku":"B","qty":1,"unit_price":60.00}
    ]
  },
  "tags":["web","promo"]
}'::jsonb),
(2, '{
  "event_type":"checkout",
  "user":{"id":"102","name":"Binh","vip":"false"},
  "order":{
    "total":"80.00","currency":"VND",
    "created_at":"2026-08-02","paid":"true",
    "items":[{"sku":"C","qty":"4","unit_price":"20"}]
  },
  "tags":["app"]
}'::jsonb),
(3, '{
  "event_type":"checkout",
  "user":{"id":103,"vip":null},
  "order":{"total":null,"created_at":null,"paid":false,"items":[]},
  "tags":[]
}'::jsonb),
(4, '{
  "event_type":"checkout",
  "user":{"id":"104a","name":"Chi"},
  "order":{
    "total":"N/A","created_at":"2026-02-30",
    "paid":"unknown",
    "items":[{"sku":"D","qty":"two","unit_price":15.5}]
  }
}'::jsonb),
(5, '{
  "event_type":"checkout",
  "order":{"total":0,"created_at":"2026-08-04","paid":false}
}'::jsonb),
(6, '{
  "event_type":"checkout",
  "order":{
    "total":-10.25,"created_at":"2026-08-05",
    "paid":false,"items":null
  }
}'::jsonb),
(7, '{
  "event_type":"visit",
  "user":{"id":105},
  "context":{"page":"home"}
}'::jsonb),
(8, '{
  "event_type":"checkout",
  "user":{"id":106},
  "order":{
    "total":" 42.75 ","created_at":"2026-08-07",
    "paid":true,
    "items":[{"sku":"E","qty":1,"unit_price":42.75}]
  },
  "tags":"web"
}'::jsonb),
(9, '{
  "event_type":"checkout",
  "user":{"id":107},
  "order":{
    "total":"1e3","created_at":"2026-08-08",
    "paid":true,
    "items":[{"sku":"F","qty":1,"unit_price":1000}]
  },
  "tags":["api",null]
}'::jsonb),
(10, '{
  "event_type":"checkout",
  "user":{"id":108},
  "order":{
    "total":true,"created_at":"2026-08-09",
    "paid":true,"items":{}
  }
}'::jsonb),
(11, '{
  "event_type":"checkout",
  "user":{"id":109},
  "order":{
    "total":"12,50","created_at":"08/10/2026","paid":true
  }
}'::jsonb),
(12, '{
  "event_type":"checkout",
  "user":{"id":110},
  "order":{"total":null,"created_at":"","paid":null,"items":[]}
}'::jsonb),
(13, '{
  "event_type":"checkout",
  "user":null,
  "order":{"total":25,"created_at":"2026-08-12","paid":true}
}'::jsonb),
(14, '{
  "event_type":"checkout",
  "user":{"id":111},
  "order":{
    "total":15.5,"created_at":"2026-08-13",
    "paid":true,
    "items":[{"sku":"G","qty":1,"unit_price":15.5}]
  },
  "metadata":{"channel":"app","priority":2}
}'::jsonb),
(15, '{
  "event_type":"checkout",
  "user":{"id":"999999999999999999999"},
  "order":{
    "total":"99999999999999.99",
    "created_at":"2026-08-14","paid":true,"items":[]
  }
}'::jsonb);
```

### 4.1. Reading the full payload of a row

```sql
SELECT event_id, payload
FROM json_lab_events
WHERE event_id = 1;
```

The `payload` column returns `jsonb` data, not pre-split SQL columns.

### 4.2. Intentionally mixed data types

| `event_id` | `order.total` | JSON Type | Notes |
|---:|---|---|---|
| 1 | `120.50` | number | Valid for numeric calculation |
| 2 | `"80.00"` | string | Numeric string; must decide whether to accept |
| 3 | `null` | null | JSON null |
| 4 | `"N/A"` | string | Not a number |
| 5 | `0` | number | Valid zero |
| 6 | `-10.25` | number | Castable, yet may violate "non-negative amount" rule |
| 7 | Missing `order` | — | Path does not exist |
| 8 | `" 42.75 "` | string | Contains whitespace |
| 9 | `"1e3"` | string | Scientific notation, equals 1000 if allowed |
| 10 | `true` | boolean | Not money |
| 11 | `"12,50"` | string | Comma is not PostgreSQL's default decimal format |
| 12 | `null` | null | JSON null |
| 13 | `25` | number | Valid |
| 14 | `15.5` | number | Valid |
| 15 | `"99999999999999.99"` | string | Castable to `numeric`, but **overflows** `numeric(12,2)` |

The goal is never to write a blind cast applied across all rows.

## 5. Extracting top-level keys

```sql
SELECT
    event_id,
    payload -> 'event_type'  AS event_type_json,
    payload ->> 'event_type' AS event_type_text
FROM json_lab_events
ORDER BY event_id;
```

`payload -> 'event_type'` is `jsonb` holding a JSON string, e.g., `"checkout"`. `payload ->> 'event_type'` is SQL text `checkout`.

Comparing with a SQL literal:

```sql
SELECT event_id
FROM json_lab_events
WHERE payload ->> 'event_type' = 'visit';
-- event_id = 7.
```

### 5.1. Distinguishing SQL literals from JSON literals

```sql
payload ->> 'event_type' = 'checkout'
```

compares **text** with **text**.

```sql
payload -> 'event_type' = '"checkout"'::jsonb
```

compares a **jsonb scalar** with a **jsonb scalar**.

Both can locate the same row, yet they carry different type contracts. When combining logical checks over JSON structure, keep `jsonb`; when only a string is needed, use `->>`.

### 5.2. Extracting a misspelled key

```sql
SELECT
    payload ->> 'event_typo' AS missing_key
FROM json_lab_events
WHERE event_id = 1;
```

The result is **SQL `NULL`**, not a syntax error and not the string `'null'`. This makes key-name typos easy to overlook if queries do not validate data.

## 6. Accessing nested objects with `->` and `#>>`

Given:

```json
{
  "user": {"id": 101, "name": "An"},
  "order": {"total": 120.50}
}
```

you can write:

```sql
SELECT
    event_id,
    payload -> 'user' -> 'id'      AS user_id_json,
    payload -> 'user' ->> 'id'     AS user_id_text,
    payload #> '{user,id}'        AS id_by_path_json,
    payload #>> '{user,id}'       AS id_by_path_text,
    payload #>> '{order,total}'   AS total_text
FROM json_lab_events
WHERE event_id = 1;
```

### 6.1. Two equivalent ways to extract text

```sql
payload -> 'user' ->> 'id'
```

and:

```sql
payload #>> '{user,id}'
```

both extract `user.id` as text when the structure matches.

### 6.2. Why not use `->>` too early?

Type error:

```sql
-- Incorrect illustration, do not use:
payload ->> 'user' ->> 'id'
```

`payload ->> 'user'` returns **text**, so there is no longer a JSONB object on which to apply another `->>` operator.

Correct:

```sql
payload -> 'user' ->> 'id'
```

or:

```sql
payload #>> '{user,id}'
```

**Rule:** Keep `jsonb` through intermediate steps, and convert to text or cast only at the final step.

### 6.3. Paths containing array elements

```sql
SELECT
    payload #>> '{order,items,0,sku}' AS first_sku,
    payload #>> '{order,items,0,qty}' AS first_qty_text
FROM json_lab_events
WHERE event_id = 1;
-- first_sku='A', first_qty_text='2'.
```

The segment `"0"` in the path is interpreted as the first array index when traversing a JSON array. JSON/PostgreSQL array indexing here starts at **0**.

## 7. Identifying JSON value types with `jsonb_typeof`

For `jsonb`, the function:

```sql
jsonb_typeof(jsonb_value)
```

returns **text** naming the JSON type: `object`, `array`, `string`, `number`, `boolean`, `null`.

```sql
SELECT
    event_id,
    jsonb_typeof(payload #> '{order,total}') AS total_json_type,
    payload #>> '{order,total}' AS total_as_text
FROM json_lab_events
ORDER BY event_id;
```

Expected sample results:

| event_id | `total_json_type` | `total_as_text` |
|---:|---|---|
| 1 | `number` | `120.50` |
| 2 | `string` | `80.00` |
| 3 | `null` | SQL `NULL` |
| 4 | `string` | `N/A` |
| 5 | `number` | `0` |
| 7 | SQL `NULL` | SQL `NULL` |
| 10 | `boolean` | `true` |

### 7.1. `jsonb_typeof` is not `pg_typeof`

```sql
SELECT
    jsonb_typeof('120.50'::jsonb) AS json_type,
    pg_typeof('120.50'::jsonb) AS sql_type;
```

`jsonb_typeof` returns `number` — the type of **the value inside JSON**. `pg_typeof` returns `jsonb` — the type of **the SQL expression**.

### 7.2. Non-existent key value

If a path is not found:

```sql
jsonb_typeof(payload -> 'missing_key')
```

returns **SQL `NULL`**, not the text `'null'`.

### 7.3. JSON null

```sql
SELECT jsonb_typeof('null'::jsonb);
-- text 'null'.
```

JSON null is an **actual JSON value**, whereas SQL `NULL` indicates the SQL expression has no value. This distinction governs how missing fields and null fields are checked.

## 8. Four distinct cases: missing, JSON null, empty string, and zero

Compare side by side:

```json
{}
```

```json
{"value": null}
```

```json
{"value": ""}
```

```json
{"value": 0}
```

They are **not synonymous**.

### 8.1. Result table

| Original JSON | `doc ? 'value'` | `jsonb_typeof(doc -> 'value')` | `doc ->> 'value'` |
|---|---|---|---|
| `{}` | `false` | SQL `NULL` | SQL `NULL` |
| `{"value":null}` | `true` | text `'null'` | SQL `NULL` |
| `{"value":""}` | `true` | text `'string'` | empty text `''` |
| `{"value":0}` | `true` | text `'number'` | text `'0'` |

### 8.2. Directly runnable example

```sql
WITH examples(doc) AS (
    VALUES
      ('{}'::jsonb),
      ('{"value":null}'::jsonb),
      ('{"value":""}'::jsonb),
      ('{"value":0}'::jsonb)
)
SELECT
    doc,
    doc ? 'value' AS has_key,
    jsonb_typeof(doc -> 'value') AS json_type,
    doc ->> 'value' AS extracted_text
FROM examples;
```

### 8.3. When to use `?`

On a `jsonb` object:

```sql
payload ? 'order'
```

checks key existence for `order` at the **outermost level**. It does not recursively search for `total` across nested layers.

To check `total` inside `order`, use:

```sql
(payload -> 'order') ? 'total'
```

when `payload -> 'order'` is indeed an object, or combine with a type check. The `?` operator also applies to top-level string elements of a JSON array; do not treat it as a recursive search.

### 8.4. JSON null vs. SQL NULL with `->`

```sql
SELECT
    '{"x":null}'::jsonb -> 'x' AS json_null,
    '{}'::jsonb -> 'x' AS missing_value;
```

The first expression is **JSONB null**; the second is **SQL NULL**. With `->>`, both become SQL NULL. Whenever you need to distinguish them in analysis, check **before converting to text**.

### 8.5. Do not turn missing data into 0 arbitrarily

```sql
COALESCE((payload #>> '{order,total}')::numeric, 0)
```

can:

- Be wrong if `total` was never sent.
- Hide data collection errors.
- Conflate JSON null, missing keys, and other cases with a **real 0**.
- Still **error** on `'N/A'` before `COALESCE` even runs.

Only use `COALESCE(..., 0)` when business rules explicitly define "no value" as 0 and data has been validated.

## 9. Extracting JSON numbers as SQL `NUMERIC`

A common need:

```sql
SELECT
    event_id,
    (payload #>> '{order,total}')::numeric AS total_amount
FROM json_lab_events
WHERE event_id IN (1, 2, 5, 6, 8, 9, 13, 14)
ORDER BY event_id;
```

The selected rows all have values convertible to numbers, including several **numeric strings**.

| event_id | Extracted text | `::numeric` result |
|---:|---|---:|
| 1 | `120.50` | `120.50` |
| 2 | `80.00` | `80.00` |
| 5 | `0` | `0` |
| 6 | `-10.25` | `-10.25` |
| 8 | ` 42.75 ` | `42.75` |
| 9 | `1e3` | `1000` |
| 13 | `25` | `25` |
| 14 | `15.5` | `15.5` |

### 9.1. Parentheses are a good habit

```sql
(payload #>> '{order,total}')::numeric
```

makes it explicit that **the extracted text result** is cast to `numeric`.

### 9.2. Why does `NUMERIC` fit monetary values?

`NUMERIC` supports exact decimal arithmetic within configured precision and scale, avoiding surprises common with floating-point types for money.

However, `NUMERIC` does not decide on its own:

- Are negative totals allowed?
- What is the currency?
- Are exactly two decimal places required?
- Are specific rounding rules needed?

Those belong to **data/business contracts**.

### 9.3. Invalid data will fail the whole query

If run directly:

```sql
-- DO NOT run across the entire sample dataset without handling bad values:
-- SELECT (payload #>> '{order,total}')::numeric
-- FROM json_lab_events;
```

PostgreSQL encounters `'N/A'`, `'true'`, or `'12,50'` and raises **invalid input syntax for type numeric**.

**One bad row can fail the entire query**, even if every other row has valid numbers.

### 9.4. Never compare numbers as text

```sql
SELECT
    '100' > '9' AS text_comparison,
    100::numeric > 9::numeric AS numeric_comparison;
```

In text comparison by character/collation order, `'100'` is not interpreted as 100; the result disagrees with numeric comparison. Never write:

```sql
WHERE payload #>> '{order,total}' > '90'
```

in place of a condition testing **numerically greater than 90**.

## 10. `INTEGER`, `BIGINT`, and value range limits

`user.id` in JSON might be:

```json
{"id":101}
```

or:

```json
{"id":"102"}
```

Both can be extracted as text and cast:

```sql
SELECT
    event_id,
    (payload #>> '{user,id}')::integer AS user_id
FROM json_lab_events
WHERE event_id IN (1, 2, 3, 8, 9, 14)
ORDER BY event_id;
```

### 10.1. Not every numeric string is an integer

Inputs that can fail:

```text
"104a"                  → invalid integer syntax
"12.5"                  → not an integer literal
"999999999999999999999" → exceeds integer/bigint range
```

Validate both **syntax** and **range**.

### 10.2. Do not cast decimals to integer "for convenience"

`total` is money, so:

```sql
(payload #>> '{order,total}')::numeric
```

is different from:

```sql
(payload #>> '{order,total}')::integer
```

Casting a decimal value to integer involves rounding/conversion rules unsuitable for currency; never use integer for money just because SQL permits casting in some cases.

### 10.3. Large numbers and `NUMERIC(p,s)`

A string such as:

```text
99999999999999.99
```

can cast to unbounded `numeric`, yet **does not fit** `numeric(12,2)` because that allows at most ten digits before the decimal point.

```sql
-- May succeed:
SELECT '99999999999999.99'::numeric;

-- May raise numeric field overflow:
-- SELECT '99999999999999.99'::numeric(12,2);
```

Checking "is it numeric?" **is insufficient** to confirm it fits the target type and business constraints.

## 11. Booleans: do not confuse JSON booleans with strings

Data:

```json
{"paid": true}
```

differs in JSON type from:

```json
{"paid": "true"}
```

even though `->>` displays `true` for both:

```sql
SELECT
    event_id,
    jsonb_typeof(payload #> '{order,paid}') AS json_kind,
    payload #>> '{order,paid}' AS paid_text
FROM json_lab_events
WHERE event_id IN (1, 2, 3, 4, 5, 12)
ORDER BY event_id;
```

### 11.1. Casting when source syntax matches

```sql
SELECT
    event_id,
    (payload #>> '{order,paid}')::boolean AS paid
FROM json_lab_events
WHERE event_id IN (1, 2, 3, 5, 8, 9, 14)
ORDER BY event_id;
```

PostgreSQL accepts several boolean string spellings. However, an application may require a **stricter contract**: accept only JSON booleans `true`/`false`, rejecting text `"true"`.

### 11.2. Accepting only JSON booleans

```sql
SELECT
    event_id,
    CASE
        WHEN jsonb_typeof(payload #> '{order,paid}') = 'boolean'
        THEN (payload #>> '{order,paid}')::boolean
        ELSE NULL::boolean
    END AS paid_strict
FROM json_lab_events
ORDER BY event_id;
```

`event_id=1` returns `true`, `event_id=5` returns `false`. `event_id=2` has JSON string `"true"` and returns SQL NULL under the **strict policy**.

### 11.3. If string `true`/`false` must be accepted

```sql
SELECT
    event_id,
    CASE
        WHEN jsonb_typeof(payload #> '{order,paid}') = 'boolean'
        THEN (payload #>> '{order,paid}')::boolean

        WHEN jsonb_typeof(payload #> '{order,paid}') = 'string'
         AND LOWER(BTRIM(payload #>> '{order,paid}'))
             IN ('true', 'false')
        THEN LOWER(BTRIM(payload #>> '{order,paid}'))::boolean

        ELSE NULL::boolean
    END AS paid_normalized
FROM json_lab_events
ORDER BY event_id;
```

Here only two **allowlisted** strings are accepted. Do not implicitly allow every PostgreSQL boolean input (`yes`, `on`, `1`, etc.) if the API defines only `true` and `false`.

### 11.4. Do not use SQL truthiness to infer key existence

```sql
WHERE (payload #>> '{order,paid}')::boolean
```

does not express "whether key `paid` exists." If the value is `false`, `WHERE` filters out the row; if `NULL`, `WHERE` also excludes the row. That is **value** filtering, distinct from key existence checking.

## 12. Dates: JSON only has strings, SQL has `DATE`

In JSON:

```json
{"created_at":"2026-08-01"}
```

`created_at` is a **JSON string**. To compare as SQL dates:

```sql
SELECT
    event_id,
    (payload #>> '{order,created_at}')::date AS created_date
FROM json_lab_events
WHERE event_id IN (1, 2, 5, 6, 8, 9, 10, 13, 14)
ORDER BY event_id;
```

### 12.1. Inputs that can cause errors

- `"2026-02-30"`: February 30 does not exist.
- `""`: an empty string is not a date.
- `"08/10/2026"`: depends on environment date style, easily ambiguous between month/day and day/month.
- JSON `null` or missing key: `#>>` returns SQL NULL, and casting `NULL::date` yields SQL NULL.

### 12.2. Prefer unambiguous ISO 8601 contracts

For simple dates, a contract might specify:

```text
YYYY-MM-DD
```

For example `2026-08-01`. If a source uses another format, normalize at the **ingestion/validation layer** rather than letting each report guess.

### 12.3. `DATE` does not store time or timezone

If the source is actually a timestamp:

```json
{"created_at":"2026-08-01T23:30:00+07:00"}
```

casting directly to `date` can discard time/timezone info, and the UTC date can differ from the Vietnam local date. Define **the exact temporal semantics** before choosing the target SQL type.

## 13. Timestamps and timezones: `TIMESTAMP` vs. `TIMESTAMPTZ`

In PostgreSQL:

- `timestamp without time zone`: represents a date–time **without timezone attachment**.
- `timestamp with time zone` (`timestamptz`): represents an **absolute instant in time**; inputs with offsets are normalized internally, while display depends on session timezone.

### 13.1. When JSON has an offset

```sql
SELECT
    ('2026-08-01T23:30:00+07:00')::timestamptz
        AS event_instant;
```

To get the calendar date in Vietnam:

```sql
SELECT
    (
      ('2026-08-01T23:30:00+07:00')::timestamptz
      AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS local_date;
```

### 13.2. Storing timestamps in JSON and extracting

```sql
SELECT
    (
      '{"occurred_at":"2026-08-01T23:30:00+07:00"}'::jsonb
      ->> 'occurred_at'
    )::timestamptz AS occurred_at;
```

If the source omits an offset (`"2026-08-01T23:30:00"`), the database interprets it using the session timezone when casting to `timestamptz`. That must be governed by the API contract rather than assuming every server runs in UTC.

### 13.3. Unix timestamps in seconds and milliseconds

An API may send:

```json
{"occurred_at_ms": 1785605400000}
```

If the contract specifies **milliseconds since epoch**, use:

```sql
SELECT
    TO_TIMESTAMP(
        ('{"occurred_at_ms":1785605400000}'::jsonb
         ->> 'occurred_at_ms')::double precision / 1000.0
    ) AS occurred_at;
```

`to_timestamp(double precision)` in PostgreSQL expects **seconds** since the Unix epoch. Forgetting to divide by `1000` produces wildly wrong dates or out-of-range errors.

For timestamps needing sub-millisecond precision or extreme ranges, consider the precision limits of `double precision` and actual accuracy requirements.

### 13.4. Do not format dates too early

```sql
TO_CHAR(created_at, 'DD/MM/YYYY')
```

returns **display text**, not `date`. Formatting first and then sorting with `ORDER BY` sorts lexicographically instead of chronologically.

Store and compute using `date`/`timestamptz`, and format only at the presentation layer.

## 14. Failed casts: validate first

APIs often emit heterogeneous data over time. You may not know upfront whether `total` is a number, numeric string, `"N/A"`, or boolean.

Do not run:

```sql
SELECT (payload #>> '{order,total}')::numeric
FROM json_lab_events;
```

across the whole sample table, as a single bad value fails the entire query.

### 14.1. Validating by JSON type

If the API accepts **only JSON numbers**:

```sql
SELECT
    event_id,
    CASE
        WHEN jsonb_typeof(payload #> '{order,total}') = 'number'
        THEN (payload #>> '{order,total}')::numeric
        ELSE NULL::numeric
    END AS total_strict
FROM json_lab_events
ORDER BY event_id;
```

The query never attempts to cast JSON strings or booleans. In the sample dataset, JSON number rows are `1`, `5`, `6`, `13`, `14`.

**Add business rules too:** if `total` must be non-negative, `-10.25` in row 6 is still invalid despite being a JSON number.

### 14.2. Classify instead of returning plain NULL

```sql
SELECT
    event_id,
    CASE
        WHEN payload -> 'order' IS NULL THEN 'MISSING_ORDER'
        WHEN (payload -> 'order') IS NOT NULL
         AND jsonb_typeof(payload -> 'order') <> 'object'
            THEN 'BAD_ORDER_SHAPE'
        WHEN (payload -> 'order') ? 'total' IS NOT TRUE
            THEN 'MISSING_TOTAL'
        WHEN jsonb_typeof(payload #> '{order,total}') = 'null'
            THEN 'NULL_TOTAL'
        WHEN jsonb_typeof(payload #> '{order,total}') = 'number'
            THEN 'NUMBER_TOTAL'
        WHEN jsonb_typeof(payload #> '{order,total}') = 'string'
            THEN 'STRING_TOTAL'
        ELSE 'OTHER_TYPE'
    END AS total_category
FROM json_lab_events
ORDER BY event_id;
```

The goal is preserving **why** no number was produced, rather than collapsing every case into an unexplained SQL NULL.

### 14.3. Missing data is not necessarily an error

`event_id=7` is a `visit` event, not a checkout order, so lacking `order.total` can be **completely valid**. Check `event_type` and each event type's contract before validating `order.total`.

A flexible schema handling multiple event types usually needs **per-`event_type` or per-`schema_version` schemas**.

## 15. `pg_input_is_valid`: checking castability (PostgreSQL 16+)

Starting in PostgreSQL **16**, there is a type validation function:

```sql
pg_input_is_valid(value_text, type_name)
```

It tests whether text is valid input for a SQL type **without raising an immediate cast error where supported**.

### 15.1. Example

```sql
SELECT
    pg_input_is_valid('120.50', 'numeric') AS valid_money,
    pg_input_is_valid('N/A', 'numeric') AS invalid_money,
    pg_input_is_valid('104a', 'integer') AS invalid_id,
    pg_input_is_valid('2026-02-30', 'date') AS invalid_date;
```

### 15.2. Cast only in the validated branch

```sql
WITH extracted AS (
    SELECT
        event_id,
        BTRIM(payload #>> '{order,total}') AS total_text
    FROM json_lab_events
    WHERE payload ->> 'event_type' = 'checkout'
)
SELECT
    event_id,
    total_text,
    CASE
        WHEN pg_input_is_valid(total_text, 'numeric')
        THEN total_text::numeric
        ELSE NULL::numeric
    END AS total_numeric
FROM extracted
ORDER BY event_id;
```

Here `'N/A'`, `'true'`, and `'12,50'` are not cast in the valid branch. `NULL` is not considered numeric and yields NULL.

### 15.3. Understand the limitations

- This function is **not available on all PostgreSQL versions**, especially versions older than 16.
- Some types/input routines have soft-error support limitations per version; do not assume it is a universal "try_cast" for every custom type.
- `pg_input_is_valid(text,'numeric')` only confirms the text parses as `numeric`, not that it fits `numeric(12,2)`, is non-negative, or matches currency rules.
- For `date`, it checks SQL date parser validity; it does not enforce a single strict API format if the parser accepts multiple formats.

For strict contracts, validate **JSON type**, **syntax**, **value domain**, and **business meaning** separately.

## 16. Strategies when `pg_input_is_valid` is unavailable

On older PostgreSQL releases or DBMSs without an equivalent function, you can:

1. Validate at the application/ingestion layer before persisting.
2. Check JSON type and **allowed character format** using regular expressions.
3. Write a custom PL/pgSQL cast helper catching exceptions if flexible ETL is genuinely needed.
4. Route invalid records to a quarantine table rather than forcing reports to absorb errors.

### 16.1. Regex example for non-negative decimals

```sql
WITH extracted AS (
    SELECT
        event_id,
        BTRIM(payload #>> '{order,total}') AS total_text
    FROM json_lab_events
)
SELECT
    event_id,
    CASE
        WHEN total_text ~ '^[0-9]+([.][0-9]+)?$'
        THEN total_text::numeric
        ELSE NULL::numeric
    END AS total_decimal
FROM extracted
ORDER BY event_id;
```

This pattern accepts only a **subset format** of digits with an optional fractional part. It rejects negatives, `+` signs, scientific notation `1e3`, commas, and other forms.

### 16.2. Regex does not guarantee all cast conditions

Even if a string matches numeric regex syntax, it may:

- Overflow `integer`, `bigint`, or `numeric(p,s)`.
- Contain excessive digits causing resource strain.
- Fall outside the business domain.

Never treat regex as a complete, error-proof validation mechanism.

### 16.3. Date validation cannot rely on regex alone

```text
2026-02-30
```

matches a `YYYY-MM-DD` regex, yet **is not a valid calendar date**. You need a real date parser capable of rejecting invalid calendar dates alongside format validation.

## 17. Distinguishing invalid data from normalizable data

A pipeline can choose between two policies:

**Strict policy:** `order.total` must be a non-negative JSON number within magnitude limits, non-NULL. When violated, **reject**.

**Tolerant policy:** accept JSON numbers or syntactically valid numeric JSON strings, trim whitespace, while still rejecting `'N/A'`, booleans, and out-of-range values.

### 17.1. Decision table

| Input | Strict number | Tolerant numeric text | Explanation |
|---|---|---|---|
| `120.50` | Accept | Accept | JSON number |
| `"120.50"` | Reject | May accept | JSON string, yet parseable |
| `" 42.75 "` | Reject | May accept after trim | Explicit normalization rule |
| `"1e3"` | Reject | Depends on contract | Scientific notation |
| `"12,50"` | Reject | Usually reject | Comma without locale contract |
| `"N/A"` | Reject | Reject | Not numeric |
| `true` | Reject | Reject | Boolean |
| `null` | Depends on requiredness | Depends on contract | No number |
| `-10.25` | May reject by domain | May reject | Valid JSON number, negative money |

**There is no single universal policy** for all APIs. What matters is that rules are documented, testable, and applied consistently.

### 17.2. Three-state output model

A well-designed ETL output sometimes carries not just:

```text
total_numeric
```

but also:

```text
raw_total
total_numeric
total_validation_status
```

For example `VALID`, `MISSING`, `JSON_NULL`, `BAD_TYPE`, `BAD_FORMAT`, `OUT_OF_RANGE`. That way invalid values are never **silently turned into 0** or erased without trace.

## 18. Extracting an object into a record with `jsonb_to_record`

When a JSON object has many keys, rather than writing `->>` for every column, PostgreSQL can project it into a typed record:

```sql
SELECT *
FROM jsonb_to_record(
    '{"total":120.50,
      "paid":true,
      "created_at":"2026-08-01"}'::jsonb
) AS x(
    total NUMERIC,
    paid BOOLEAN,
    created_at DATE
);
```

Resulting SQL columns:

| total (`numeric`) | paid (`boolean`) | created_at (`date`) |
|---:|---|---|
| 120.50 | true | 2026-08-01 |

### 18.1. Benefits

- Explicitly declares **SQL types** right at JSON extraction.
- Produces multiple columns in a single object-to-record operation.
- Convenient for relatively stable structures.

### 18.2. Caution

`jsonb_to_record` still has to **cast values** to the declared types. If it encounters:

```json
{"total":"N/A"}
```

with `total NUMERIC`, it **raises a cast error**. It is not a fault-tolerant validator that skips bad values.

### 18.3. Missing JSON fields

```sql
SELECT *
FROM jsonb_to_record(
    '{"total":25}'::jsonb
) AS x(
    total NUMERIC,
    paid BOOLEAN
);
```

`paid` is absent from the object, so its SQL column becomes NULL. This does not automatically distinguish **missing key** from **JSON null**; if needed, retain the source document and check existence first.

### 18.4. Combining with a table

On already-validated clean data, you can use `LATERAL`:

```sql
SELECT
    e.event_id,
    x.total,
    x.paid,
    x.created_at
FROM json_lab_events AS e
CROSS JOIN LATERAL jsonb_to_record(
    e.payload -> 'order'
) AS x(
    total NUMERIC,
    paid BOOLEAN,
    created_at DATE
)
WHERE e.event_id = 1;
```

This example selects only row 1 which has matching types. When applying across dirty tables, **validate first** or isolate bad rows; do not expect an outer `WHERE` to rescue invalid casts if the optimizer reorders evaluation.

## 19. Extracting JSON array elements by position

Given:

```json
{
  "tags": ["web", "promo"],
  "order": {
    "items": [
      {"sku":"A","qty":2,"unit_price":30.25},
      {"sku":"B","qty":1,"unit_price":60.00}
    ]
  }
}
```

elements can be fetched by index:

```sql
SELECT
    payload -> 'tags' ->> 0 AS first_tag,
    payload -> 'tags' ->> 1 AS second_tag,
    payload #>> '{order,items,0,sku}' AS first_sku,
    payload #>> '{order,items,1,sku}' AS second_sku
FROM json_lab_events
WHERE event_id = 1;
```

Result:

```text
first_tag  = web
second_tag = promo
first_sku  = A
second_sku = B
```

### 19.1. Arrays are 0-indexed

The first position is `0`, the second is `1`. This is **JSON array indexing**, differing from 1-based indexing used by many standard PostgreSQL SQL arrays created from SQL literals.

### 19.2. Accessing out-of-bounds elements

```sql
SELECT payload -> 'tags' ->> 99
FROM json_lab_events
WHERE event_id = 1;
```

There is no element at index 99, so the expression returns SQL NULL rather than throwing an out-of-bounds error.

### 19.3. A field might not be an array

In the sample data, `event_id=8` has:

```json
{"tags": "web"}
```

instead of:

```json
{"tags":["web"]}
```

If processing `tags` as an array, verify:

```sql
jsonb_typeof(payload -> 'tags') = 'array'
```

before calling array-only functions.

## 20. Expanding a JSON array into rows: `jsonb_array_elements`

This is essential when computing over individual array items.

```sql
SELECT
    e.event_id,
    i.item ->> 'sku' AS sku,
    (i.item ->> 'qty')::integer AS qty,
    (i.item ->> 'unit_price')::numeric AS unit_price
FROM json_lab_events AS e
CROSS JOIN LATERAL jsonb_array_elements(
    e.payload #> '{order,items}'
) AS i(item)
WHERE e.event_id = 1
ORDER BY sku;
```

For row 1:

| event_id | sku | qty | unit_price |
|---:|---|---:|---:|
| 1 | A | 2 | 30.25 |
| 1 | B | 1 | 60.00 |

### 20.1. What does `CROSS JOIN LATERAL` do?

For each event row `e`, `jsonb_array_elements` takes the array from that row and emits **one SQL row per element**.

```text
event_id=1
items = [item A, item B]
        │
        ▼
SQL row (1, item A)
SQL row (1, item B)
```

**Data granularity has changed:** one event → multiple item rows. If you then run `SUM(order.total)` directly, the order total gets **multiplied by the number of items**.

### 20.2. Empty arrays

```sql
SELECT *
FROM jsonb_array_elements('[]'::jsonb);
```

returns **0 rows**. Consequently, `CROSS JOIN LATERAL` with an empty array drops the outer event row.

### 20.3. `NULL`, objects, and strings

`jsonb_array_elements` requires a JSON array (or SQL NULL depending on context). If given a JSON object, JSON string, or JSON null, it errors with **cannot extract elements from a non-array/scalar**.

Do not run it blindly on `event_id=10`, where `order.items={}`, or `event_id=6`, where `order.items=null`.

## 21. Safely extracting array elements with heterogeneous data

To avoid passing non-arrays into `jsonb_array_elements`, normalize non-array inputs to an empty array:

```sql
SELECT
    e.event_id,
    i.item
FROM json_lab_events AS e
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(e.payload #> '{order,items}') = 'array'
        THEN e.payload #> '{order,items}'
        ELSE '[]'::jsonb
    END
) AS i(item)
ORDER BY e.event_id;
```

### 21.1. This policy intentionally drops non-arrays

For `items={}` or `items=null`, the `CASE` substitutes `[]`, yielding **0 items** for that event. That is **query-safe**, yet it can **mask data errors** if the schema requires `items` to be an array.

Better in critical pipelines:

```text
items_kind = array / missing / json_null / wrong_shape
items_rows = extracted valid items
```

to preserve auditability.

### 21.2. Using `LEFT JOIN LATERAL` to retain events without items

```sql
SELECT
    e.event_id,
    i.item ->> 'sku' AS sku
FROM json_lab_events AS e
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(e.payload #> '{order,items}') = 'array'
        THEN e.payload #> '{order,items}'
        ELSE '[]'::jsonb
    END
) AS i(item) ON TRUE
ORDER BY e.event_id, sku;
```

For events without items, `LEFT JOIN LATERAL` preserves **one event row** with `sku` as NULL.

**Difference:** `CROSS JOIN LATERAL` drops the outer row if the function emits zero rows; `LEFT JOIN LATERAL ... ON TRUE` preserves it. This determines row granularity and aggregate counts.

### 21.3. Using `WITH ORDINALITY`

```sql
SELECT
    e.event_id,
    i.position,
    i.item ->> 'sku' AS sku
FROM json_lab_events AS e
CROSS JOIN LATERAL jsonb_array_elements(
    e.payload #> '{order,items}'
) WITH ORDINALITY AS i(item, position)
WHERE e.event_id = 1
ORDER BY i.position;
```

`WITH ORDINALITY` assigns a SQL position **starting at 1** to rows emitted by the set-returning function, unlike 0-based JSON array indexes.

## 22. Typing each item and computing line totals

When each item has:

```json
{"sku":"A","qty":2,"unit_price":30.25}
```

we can compute:

```text
line_amount = quantity × unit_price
```

On events with valid items:

```sql
WITH item_rows AS (
    SELECT
        e.event_id,
        i.item ->> 'sku' AS sku,
        (i.item ->> 'qty')::integer AS qty,
        (i.item ->> 'unit_price')::numeric AS unit_price
    FROM json_lab_events AS e
    CROSS JOIN LATERAL jsonb_array_elements(
        e.payload #> '{order,items}'
    ) AS i(item)
    WHERE e.event_id IN (1, 2, 14)
)
SELECT
    event_id,
    sku,
    qty,
    unit_price,
    qty * unit_price AS line_amount
FROM item_rows
ORDER BY event_id, sku;
```

Result:

| event_id | sku | qty | unit_price | line_amount |
|---:|---|---:|---:|---:|
| 1 | A | 2 | 30.25 | 60.50 |
| 1 | B | 1 | 60.00 | 60.00 |
| 2 | C | 4 | 20.00 | 80.00 |
| 14 | G | 1 | 15.50 | 15.50 |

### 22.1. Order-level totals

```sql
WITH item_rows AS (
    SELECT
        e.event_id,
        (i.item ->> 'qty')::numeric AS qty,
        (i.item ->> 'unit_price')::numeric AS unit_price
    FROM json_lab_events AS e
    CROSS JOIN LATERAL jsonb_array_elements(
        e.payload #> '{order,items}'
    ) AS i(item)
    WHERE e.event_id IN (1, 2, 14)
)
SELECT event_id, SUM(qty * unit_price) AS items_total
FROM item_rows
GROUP BY event_id
ORDER BY event_id;
```

Expected:

```text
event_id=1  → 120.50
event_id=2  →  80.00
event_id=14 →  15.50
```

### 22.2. Avoid multiplying order totals after exploding arrays

If an order has two items, running:

```sql
SUM((payload #>> '{order,total}')::numeric)
```

after `jsonb_array_elements` adds **the same order total twice**. To compare `order.total` against `SUM(line_amount)`, aggregate items **back to one row per `event_id`** before joining with the event table.

### 22.3. Validating dirty items

`event_id=4` has `qty="two"`. Casting directly to integer fails. At scale, normalize each item, verify `qty` is an integer, `unit_price` is a valid decimal, `qty > 0`, `unit_price >= 0`, and retain per-element error metadata.

## 23. `jsonb_to_recordset`: typing an entire array of objects

If an array consists of uniform objects:

```sql
SELECT *
FROM jsonb_to_recordset(
    '[
      {"sku":"A","qty":2,"unit_price":30.25},
      {"sku":"B","qty":1,"unit_price":60.00}
    ]'::jsonb
) AS x(
    sku TEXT,
    qty INTEGER,
    unit_price NUMERIC
);
```

The output already has typed SQL `text`, `integer`, and `numeric` columns without writing `->>` for every field.

### 23.1. Comparison with `jsonb_array_elements`

| Approach | Best suited when |
|---|---|
| `jsonb_array_elements` | Need to keep items as JSONB for structural checks, element typing, or flexible handling |
| `jsonb_array_elements_text` | Scalar array where only text per element is needed |
| `jsonb_to_recordset` | Object array with a **fairly stable column schema** and clean data |
| `jsonb_to_record` | Single JSON object needing conversion to a typed SQL record |

### 23.2. Warning on heterogeneous records

If one item has `qty="two"`, `jsonb_to_recordset(... qty INTEGER)` fails the whole statement just like a direct cast.

It does not generate an `is_valid` column and skip bad rows. For row-level fault-tolerant ETL, keep items as `jsonb`, validate, and cast per policy.

## 24. Converting a JSON array into a SQL array

A JSON array:

```json
["web", "promo"]
```

is not automatically a SQL `text[]`. Sometimes a SQL array is needed for SQL functions:

```sql
SELECT ARRAY(
    SELECT jsonb_array_elements_text(
        '["web","promo"]'::jsonb
    )
) AS tags_sql_array;
```

The result is a two-element SQL `text[]`. If you only want to check whether a JSON array contains a specific element, keep `jsonb` and use containment operators instead of converting to a SQL array.

### 24.1. Numeric JSON arrays

```sql
SELECT ARRAY(
    SELECT value::integer
    FROM jsonb_array_elements_text('[1,2,3]'::jsonb) AS t(value)
) AS integer_array;
```

The SQL result is integer array `{1,2,3}` (typical display format). If the JSON array contains `"two"` or an object, the `::integer` cast must be guarded.

### 24.2. Do not confuse a JSON array with a string containing JSON

```json
{"tags":"[\"web\",\"promo\"]"}
```

Here `tags` is a **JSON string** containing characters that look like a JSON array. It cannot be treated as a JSON array without an extra parse and validation step. **Double encoding** is an API design bug worth avoiding.

## 25. JSONPath: querying by path and predicates

PostgreSQL supports **SQL/JSON path** for many `jsonb` operations via functions like `jsonb_path_exists`, `jsonb_path_query`, and `jsonb_path_query_first` (version-dependent; PostgreSQL 12+ introduced JSONPath support).

Example checking whether any item costs more than 50:

```sql
SELECT
    event_id,
    jsonb_path_exists(
        payload,
        '$.order.items[*] ? (@.unit_price > 50)'
    ) AS has_expensive_item
FROM json_lab_events
WHERE event_id = 1;
```

In event 1, item B has `unit_price=60.00`, so the expression returns `true`.

### 25.1. JSONPath preserves JSON type semantics

JSON string `"60"` and JSON number `60` should not be assumed equal in all JSONPath comparisons. If data mixes numbers and strings, normalize explicitly rather than relying on implicit comparison.

### 25.2. Extracting a single JSON value via JSONPath

```sql
SELECT jsonb_path_query_first(
    '{"order":{"items":[{"sku":"A"},{"sku":"B"}]}}'::jsonb,
    '$.order.items[0].sku'
) AS first_sku_json;
```

This returns a **`jsonb` value** (e.g., JSON string `"A"`), not plain SQL text. If you want text, use a simple path operator:

```sql
payload #>> '{order,items,0,sku}'
```

or another deliberate conversion.

### 25.3. When is JSONPath useful?

- Searching array elements matching a predicate.
- Navigating paths more complex than fixed keys.
- Expressing conditions across nested elements.
- Combining certain query patterns with supporting index mechanisms.

However, `#>>` and `->>` are usually **more readable** for static paths extracting a scalar. You do not need JSONPath for every key.

## 26. Filtering JSON with containment `@>` and key checks

The `@>` operator on `jsonb` tests whether the left document **contains** the right JSON structure under containment rules.

```sql
SELECT event_id
FROM json_lab_events
WHERE payload @> '{"event_type":"checkout"}'::jsonb
ORDER BY event_id;
```

It can replace:

```sql
WHERE payload ->> 'event_type' = 'checkout'
```

when matching exact structurally typed JSON string values.

### 26.1. Containment distinguishes types

```sql
SELECT
    '{"value":10}'::jsonb @> '{"value":10}'::jsonb
        AS same_number,
    '{"value":"10"}'::jsonb @> '{"value":10}'::jsonb
        AS string_vs_number;
```

JSON string `"10"` differs from JSON number `10`. This is advantageous when you want to **enforce schema types** rather than comparing coerced text.

### 26.2. Checking nested objects

```sql
SELECT event_id
FROM json_lab_events
WHERE payload @> '{"order":{"paid":true}}'::jsonb
ORDER BY event_id;
```

This query requires `order.paid` to be **JSON boolean true**. It does not match JSON string `"true"`.

### 26.3. `?` and `@>` are not interchangeable everywhere

- `payload ? 'order'` asks whether the top-level key exists (for objects).
- `payload @> '{"order":{}}'::jsonb` asks whether the structure contains a matching `order` object.
- `payload ->> 'order' IS NOT NULL` only asks whether the text result is not SQL NULL; it conflates missing with JSON null in other cases.

Pick the check based on **actual intent**.

## 27. Filtering by typed values: avoid string comparisons

Suppose the requirement is:

> Find checkouts with total amount **greater than 100** that have been paid.

With data guaranteed by a strict contract:

```sql
SELECT
    event_id,
    (payload #>> '{order,total}')::numeric AS total_amount
FROM json_lab_events
WHERE jsonb_typeof(payload #> '{order,total}') = 'number'
  AND jsonb_typeof(payload #> '{order,paid}') = 'boolean'
  AND (payload #>> '{order,paid}')::boolean IS TRUE
  AND (payload #>> '{order,total}')::numeric > 100
ORDER BY event_id;
```

**Note on dirty data and the optimizer:** Do not assume placing `jsonb_typeof(...)='number'` in the same `WHERE` clause as a cast always acts as an absolute execution barrier in every query/plan. When robustness against dirty data is critical, use a safely guarded `CASE` expression for casting or normalize data beforehand.

### 27.1. `CASE` pattern for producing typed numbers

```sql
WITH normalized AS (
    SELECT
        event_id,
        payload ->> 'event_type' AS event_type,
        CASE
            WHEN jsonb_typeof(payload #> '{order,total}') = 'number'
            THEN (payload #>> '{order,total}')::numeric
            ELSE NULL::numeric
        END AS total_amount,
        CASE
            WHEN jsonb_typeof(payload #> '{order,paid}') = 'boolean'
            THEN (payload #>> '{order,paid}')::boolean
            ELSE NULL::boolean
        END AS is_paid
    FROM json_lab_events
)
SELECT event_id, total_amount
FROM normalized
WHERE event_type = 'checkout'
  AND is_paid IS TRUE
  AND total_amount > 100
ORDER BY event_id;
```

Only JSON numbers are cast to `numeric` and only JSON booleans are cast to `boolean`. Thus `'N/A'` and `'true'` strings never trigger invalid casts.

In the sample dataset, the strict-mode row with total > 100 and `paid=true` is event **1**. Row 9 has `"1e3"` as a JSON string and is excluded; row 15 is also a string.

### 27.2. `CASE` yields SQL NULL when invalid

This is a way to **ignore non-conforming values** in reporting, not a complete validation pipeline. If you need to track how many rows failed and why, add a `validation_status` column instead of relying on NULL alone.

## 28. Enforcing JSON structure on write

When using JSONB for event payloads, you can add constraints guaranteeing minimum structural invariants.

Example creating another test table:

```sql
CREATE TEMP TABLE json_lab_strict_orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL,

    CONSTRAINT payload_must_be_object
        CHECK (jsonb_typeof(payload) = 'object'),

    CONSTRAINT total_must_be_number
        CHECK (
            jsonb_typeof(payload #> '{order,total}') = 'number'
        ),

    CONSTRAINT paid_must_be_boolean
        CHECK (
            jsonb_typeof(payload #> '{order,paid}') = 'boolean'
        )
);
```

### 28.1. The `CHECK` trap with SQL NULL

In SQL, `CHECK` **allows expressions evaluating to TRUE or UNKNOWN (`NULL`)**; it only rejects FALSE.

Therefore, the constraint:

```sql
CHECK (jsonb_typeof(payload #> '{order,total}') = 'number')
```

**fails to reject a missing `total` key**, because `jsonb_typeof(...)` yields SQL NULL and the comparison evaluates to UNKNOWN.

### 28.2. Constraints that truly require key and type

To reject both missing and JSON null:

```sql
CREATE TEMP TABLE json_lab_strict_orders_v2 (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL,

    CHECK (jsonb_typeof(payload) = 'object'),
    CHECK (
        (
          jsonb_typeof(payload #> '{order,total}') = 'number'
        ) IS TRUE
    ),
    CHECK (
        (
          jsonb_typeof(payload #> '{order,paid}') = 'boolean'
        ) IS TRUE
    )
);
```

`IS TRUE` requires the expression to evaluate strictly to **TRUE**, preventing UNKNOWN from passing. In production, you can add `total >= 0`, bounds, currency codes, and other essential keys.

### 28.3. Testing valid vs. missing data

```sql
INSERT INTO json_lab_strict_orders_v2 (payload)
VALUES ('{"order":{"total":120.50,"paid":true}}'::jsonb);
-- Valid.

-- Illustration of rejected data, no need to run in the same script:
-- INSERT INTO json_lab_strict_orders_v2 (payload)
-- VALUES ('{"order":{"paid":true}}'::jsonb);
-- Missing total → CHECK fails.
```

### 28.4. `CHECK` does not replace full JSON Schema

For complex payloads with multiple event types, nested object arrays, cross-field constraints, and versions, you may need application/ingestion schema validation, JSON Schema, or dedicated validation workflows.

A few `CHECK` constraints only enforce invariants cleanly expressible in SQL.

## 29. Creating typed SQL columns from JSON: generated columns

When frequently filtering or aggregating on `order.total`, consider storing a **SQL column generated from JSON**.

Example on a table **accepting only validated payloads**:

```sql
CREATE TEMP TABLE json_lab_typed_orders (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload JSONB NOT NULL,
    total_amount NUMERIC(12,2)
        GENERATED ALWAYS AS (
            (payload #>> '{order,total}')::numeric(12,2)
        ) STORED,
    paid BOOLEAN
        GENERATED ALWAYS AS (
            (payload #>> '{order,paid}')::boolean
        ) STORED
);
```

### 29.1. Benefits

- Queries see an explicit `NUMERIC(12,2)` `total_amount` column.
- Can create indexes, leverage optimizer statistics, and add typed constraints.
- Less repetition of long extraction expressions across reports.

### 29.2. Risks

During `INSERT`/`UPDATE`, the generated expression must **cast successfully**. Payloads with `"N/A"` or values overflowing `numeric(12,2)` cause the write to **fail**. This can be desirable to block bad data at ingress, provided error messages and pipelines handle it cleanly.

### 29.3. JSON strings may still cast

The generated column above **does not enforce** that `total` is a JSON number; `"80.00"` still casts to `numeric`. For strict schemas, add `CHECK (jsonb_typeof(...)='number') IS TRUE`.

### 29.4. Do not use generated columns for everything

Every computed/stored column adds write, storage, and migration costs. For rarely queried fields, leaving them in JSONB makes more sense. Strongly type only attributes that are **critical and have clear query/constraint needs**.

## 30. Indexing JSONB and extracted expressions

JSONB is commonly indexed in two ways:

1. **GIN on the JSONB document** to support containment queries and certain JSON operators.
2. **B-tree expression index** on extracted keys/columns to support SQL filtering and sorting.

### 30.1. GIN for containment

```sql
CREATE INDEX idx_json_lab_payload_gin
    ON json_lab_events
    USING GIN (payload);
```

Queries that can benefit:

```sql
SELECT event_id
FROM json_lab_events
WHERE payload @> '{"event_type":"checkout"}'::jsonb;
```

Depending on data size and selectivity, the planner may pick GIN or a sequential scan. **Having an index does not guarantee it will be chosen.**

### 30.2. B-tree on extracted text

```sql
CREATE INDEX idx_json_lab_event_type
    ON json_lab_events ((payload ->> 'event_type'));
```

Suitable for the planner to consider with:

```sql
WHERE payload ->> 'event_type' = 'checkout'
```

### 30.3. Typed numeric indexes require clean data

Conceptual example:

```sql
-- Only create on tables guaranteed to cast total cleanly!
-- CREATE INDEX idx_orders_total
-- ON some_validated_table (
--     ((payload #>> '{order,total}')::numeric)
-- );
```

On `json_lab_events` containing `"N/A"` and booleans, the cast expression **fails during index creation**. Use validated normalized columns, generated columns, or partial expression indexes restricted to valid subsets per design.

### 30.4. Beware of indexing numbers as text

```sql
CREATE INDEX idx_json_lab_total_text
    ON json_lab_events ((payload #>> '{order,total}'));
```

This index sorts by **text**, not numeric order. It cannot replace a `NUMERIC` index for:

```sql
WHERE total_amount > 100
ORDER BY total_amount
```

If numeric ranges and sorting are required, use a column/index with the proper **numeric** type.

### 30.5. JSONB GIN operator classes

PostgreSQL supports operator classes like `jsonb_ops` and `jsonb_path_ops` with differing sets of supported operators. For instance, `jsonb_path_ops` helps certain containment/JSONPath queries yet **does not support key-existence `?` checks like `jsonb_ops`**.

Never pick an operator class by name alone; inspect actual queries, operators used, and execution plans.

## 31. Performance: why casting JSON in `WHERE` can be expensive

Example:

```sql
SELECT event_id
FROM json_lab_events
WHERE (payload #>> '{order,total}')::numeric > 100;
```

Even on clean data, this requires:

1. Reading the payload.
2. Extracting `order.total` as text.
3. Parsing text into `numeric`.
4. Comparing with 100.

Running across millions of rows without an appropriate index repeats parsing/casting millions of times. On dirty data, it also risks runtime errors.

### 31.1. Optimizing properly

- Inspect real queries using `EXPLAIN (ANALYZE, BUFFERS)` on representative data.
- Normalize frequently used attributes into typed SQL columns.
- Consider expression indexes **only when data is clean and expressions are guaranteed valid**.
- Filter on indexed predicates first when semantics and plans permit.
- Avoid extracting the same path repeatedly in huge reports when storing/normalizing makes sense.

### 31.2. Views do not materialize cast results automatically

```sql
CREATE VIEW v_orders AS
SELECT (payload #>> '{order,total}')::numeric AS total
FROM json_lab_events;
```

With a standard view, never assume casts are precomputed and stored like a numeric column. A standard view is a query definition; the optimizer evaluates it at read time.

### 31.3. Display text vs. computational values

An API may expose a numeric `total_amount` or a formatted string:

```text
120.50
"120,50 VND"
```

Calculations must use typed numeric values; locale formatting is the presentation layer's job. Never store pre-formatted strings as the source for arithmetic.

## 32. Multiple schema versions in the same JSON column

A system may evolve its payload over time:

**Version 1**

```json
{
  "schema_version": 1,
  "order": {"total": 120.50}
}
```

**Version 2**

```json
{
  "schema_version": 2,
  "order": {
    "total": {"value": 120.50, "currency": "VND"}
  }
}
```

If a query attempts:

```sql
payload #>> '{order,total}'
```

on version 2, the result is no longer a numeric scalar. `->>` on an object returns the JSON serialization as **text**, not `120.50`.

### 32.1. Normalizing by `schema_version`

```sql
WITH examples(doc) AS (
    VALUES
      ('{"schema_version":1,"order":{"total":120.50}}'::jsonb),
      ('{"schema_version":2,"order":{"total":{"value":120.50,"currency":"VND"}}}'::jsonb)
)
SELECT
    CASE (doc ->> 'schema_version')::integer
        WHEN 1 THEN (doc #>> '{order,total}')::numeric
        WHEN 2 THEN (doc #>> '{order,total,value}')::numeric
        ELSE NULL::numeric
    END AS total_amount
FROM examples;
```

### 32.2. When dealing with untrusted data

The example above assumes `schema_version` and numeric values have valid types. On dirty data, validate `schema_version` and both paths before casting.

### 32.3. Never silently change column meaning

If version 2 changes units from "VND" to "thousands of VND," a cast still succeeds yet produces **wrong units**. Extracting the right type is only half the battle; you also have to govern **units, versions, timezones, precision, and calculation rules**.

## 33. Pipeline design: raw → validated → typed

In production data systems, a common architecture is:

```text
API / message / JSON file
           │
           ▼
Raw events (JSONB payload + source metadata)
           │
           ▼
Validation
   ├── schema_version
   ├── JSON type of each key
   ├── allowed text syntax
   ├── numeric/date/time bounds
   └── business rules
           │
       ┌───┴─────────┐
       ▼             ▼
Valid rows       Rejected / quarantine
       │             │
       ▼             └── raw payload + reason
Typed SQL columns
       │
       ▼
JOIN / GROUP BY / indexes / reporting
```

### 33.1. Why separate into three layers?

- **Raw:** retains original payloads for investigation when rules change.
- **Validated:** records which rows conformed to schema and why others failed.
- **Typed:** stores `numeric`, `date`, `boolean`, and `bigint` columns so SQL calculations and query optimization stay predictable.

### 33.2. Suggested metadata columns

| Column | Meaning |
|---|---|
| `source_event_id` | Event identifier from source |
| `received_at` | Timestamp when payload arrived |
| `schema_version` | Source format version |
| `raw_payload` | Original JSON document |
| `validation_status` | `VALID` / `INVALID` / `MISSING`... |
| `validation_error` | Controlled error reason |
| `total_amount` | Normalized SQL number |
| `paid` | SQL boolean |
| `order_date` | SQL date |
| `currency` | Explicit currency code |

Do not push inconsistent casting down to downstream BI tools when formatting rules can be standardized at ingestion.

## 34. Distinguishing extraction, filtering, and post-extraction validation

An expression:

```sql
payload #>> '{order,total}'
```

only performs **text extraction**. It does not automatically:

- Guarantee the field exists.
- Guarantee the source JSON type is right.
- Guarantee the string parses as a number.
- Guarantee the number is non-negative.
- Guarantee the currency is valid.
- Guarantee the order was not refunded or canceled.

A query:

```sql
SELECT
    event_id,
    (payload #>> '{order,total}')::numeric AS amount
FROM json_lab_events
WHERE payload ->> 'event_type' = 'checkout';
```

can fail or yield unintended numbers depending on the data.

### 34.1. A clearer decision chain

```text
Does event_type match?
      │
      ▼
Is order an object?
      │
      ▼
Does total exist?
      │
      ▼
Is total number/string/null?
      │
      ▼
Is syntax acceptable?
      │
      ▼
Is value within domain bounds?
      │
      ▼
Cast to SQL NUMERIC
      │
      ▼
Apply currency, status, and business rules
```

The difference between a query that "seems to run" and a reliable pipeline lies in these explicit decisions.

## 35. Common mistakes and how to spot them

| Mistake | Impact | Correct approach |
|---|---|---|
| Thinking `->>` returns numeric because JSON is a number | Text-based comparison/sorting | Controlled cast to `numeric`/`integer` |
| Casting `->>` across dirty sources | One `'N/A'` row fails the query | Validate types/formats or normalize first |
| Treating JSON string `"120"` as identical to JSON number `120` | Loss of schema control | Define strict vs. tolerant policy |
| Confusing `jsonb_typeof` with `pg_typeof` | Misreading source vs. expression type | Use each in its proper context |
| Using `->>` mid-path followed by `->` | No longer JSONB for deeper traversal | Use `->` mid-path, `->>` at the end |
| Thinking JSON has a native date type | Uncontrolled formats and timezones | Cast to `date`/`timestamptz` per contract |
| Comparing `total` as strings | Wrong numeric ordering/filters | Compare as `numeric` |
| Equating missing with JSON null | Loss of state info | Check key and JSON type before extracting text |
| Equating `NULL`, `''`, and `0` | Wrong metric reports | Define semantics of each state |
| Using `COALESCE(cast,0)` to fix `'N/A'` | Cast fails before `COALESCE` | Validation, `CASE`, quarantine |
| Assuming date regex alone is enough | `"2026-02-30"` still passes regex | Date parser plus format check |
| Assuming `pg_input_is_valid` exists everywhere | Query fails on missing function | Check PostgreSQL >= 16 and limits |
| Checking `numeric` without checking `numeric(12,2)` | Overflow on target cast | Check range and precision |
| Ignoring `NULL` inside `CHECK` | Missing keys bypass constraint | Use `IS TRUE` or explicit checks |
| `jsonb_array_elements` on an object | Non-array error | Guard with `jsonb_typeof='array'` |
| `CROSS JOIN LATERAL` forgetting outer rows drop on empty arrays | Lost events in counts | Pick `LEFT JOIN LATERAL` if retaining rows |
| `SUM` order total after exploding items | Multiplies order totals | Aggregate items to event grain first |
| Confusing 0-based JSON array index with 1-based `WITH ORDINALITY` | Off-by-one position bugs | Document numbering system explicitly |
| Treating `jsonb_to_recordset` as a fault-tolerant validator | Casts still fail | Validate beforehand |
| Indexing text and comparing as numbers | Wrong range/sort semantics | Use numeric expression/typed column |
| Creating numeric cast indexes on dirty data | Index build fails | Normalize data first |
| Using GIN for every JSON query type | Unsuited for range/typed operators | Choose by query and operator class |
| Ignoring schema versions | Misreading an object as a scalar | Normalize per version |
| Treating all timestamp strings as UTC | Offsets/dates shift across timezones | Verify offsets and timezones |
| Putting sensitive data in unchecked payloads | PII exposure risks | Access control, encryption/masking, select needed columns |

## 36. Self-practice exercises

The exercises use `json_lab_events` created in section 4 unless the prompt supplies its own JSON literal. Do not alter the sample rows if you want to verify results. Exercises with mistyped JSON ask you to **explain or write defensive queries**, not necessarily run failing casts.

### Exercise 1 — SQL types after extraction

Given:

```sql
'{"value":120.50}'::jsonb -> 'value'
'{"value":120.50}'::jsonb ->> 'value'
('{"value":120.50}'::jsonb ->> 'value')::numeric
```

State the SQL type of each expression.

### Exercise 2 — JSON type vs. SQL type

Distinguish the meanings of `jsonb_typeof(payload -> 'event_type')` and `pg_typeof(payload ->> 'event_type')`.

### Exercise 3 — Extracting nested objects

Write two ways to retrieve `user.id` as text from event 1: chained `->`/`->>` and the path operator `#>>`.

### Exercise 4 — Extracting numbers

Write a SELECT retrieving `order.total` as SQL `numeric` for events `1, 2, 5, 8, 9`. Why shouldn't you run that direct cast across the entire table?

### Exercise 5 — Numeric vs. text

Why is the condition:

```sql
payload #>> '{order,total}' > '90'
```

not equivalent to:

```sql
(payload #>> '{order,total}')::numeric > 90
```

even on valid data?

### Exercise 6 — Missing and JSON null

Event 3 has `order.total=null`; event 7 has no `order`. Use `jsonb_typeof` and key checks to distinguish them.

### Exercise 7 — Empty strings

How does JSON `{ "x": "" }` differ from `{ "x": null }` and `{}` after `->>`? Why shouldn't you blindly turn all three into 0?

### Exercise 8 — Strict boolean

Write a `CASE` accepting `order.paid` only as a JSON boolean, returning SQL boolean. Should event 2 with `paid="true"` be accepted?

### Exercise 9 — Tolerant boolean

Add a branch checking JSON strings containing only `true` or `false` (case-insensitive), then cast to boolean.

### Exercise 10 — Valid dates

In the sample data, event 4 has `created_at="2026-02-30"`. Why is checking `YYYY-MM-DD` with regex insufficient? Suggest a validation approach in PostgreSQL 16+.

### Exercise 11 — `TIMESTAMPTZ`

A JSON contains `"2026-08-01T23:30:00+07:00"`. Write SQL converting it to `timestamptz`, then extracting the date in `Asia/Ho_Chi_Minh`. Why shouldn't you cast straight to `timestamp without time zone`?

### Exercise 12 — Unix milliseconds

An API sends timestamps in milliseconds. Write SQL converting to `timestamptz` using `to_timestamp` and explain the role of `/ 1000.0`.

### Exercise 13 — Strict JSON number type

Write a `CASE` converting `order.total` to `numeric` only when `jsonb_typeof(...)= 'number'`. Are events 2, 4, and 9 accepted?

### Exercise 14 — `pg_input_is_valid`

PostgreSQL 16+: write a query checking whether `order.total` text is valid `numeric` before casting. Why is this not enough to guarantee it fits `numeric(12,2)`?

### Exercise 15 — Regex

The pattern `^[0-9]+([.][0-9]+)?$` accepts `'120.50'` and rejects `'1e3'`. Is this a bug or a policy choice? What limitations remain?

### Exercise 16 — Reading the first item

Write SQL fetching `sku` and `qty` of the first item in event 1. What index do JSON arrays start at?

### Exercise 17 — Heterogeneous arrays

Event 8 has `"tags":"web"` instead of an array. Why is `jsonb_array_elements(payload->'tags')` unsafe across all rows?

### Exercise 18 — `CROSS JOIN LATERAL`

Write SQL expanding `order.items` of event 1 into `sku, qty, unit_price` rows. How many rows are returned?

### Exercise 19 — Item totals

Compute `qty * unit_price` and item total for event 1. Explain why you must not SUM `order.total` after exploding items without accounting for granularity.

### Exercise 20 — `LEFT JOIN LATERAL`

Write a query returning all events and `sku` if present; events with empty arrays or non-arrays must still produce **one row**. How do you prevent errors when `items` is an object or null?

### Exercise 21 — `WITH ORDINALITY`

Compare the first element position using `-> 0` against the sequence number from `WITH ORDINALITY`. What number does each start from?

### Exercise 22 — `jsonb_to_record`

Write SQL converting `{"total":120.50,"paid":true,"created_at":"2026-08-01"}` into `numeric`, `boolean`, and `date` columns. Does this function skip `"total":"N/A"` automatically?

### Exercise 23 — `jsonb_to_recordset`

Write a query converting a two-item array into a table with `sku text`, `qty integer`, and `unit_price numeric`. State the risk if an item has `qty="two"`.

### Exercise 24 — Containment

Write a query finding events where `order.paid` is **JSON boolean true** using `@>`. Does event 2 with string `"true"` match?

### Exercise 25 — SQL NULL in CHECK

Why does:

```sql
CHECK (jsonb_typeof(payload -> 'total') = 'number')
```

fail to reject JSON missing the `total` key? Rewrite it using `IS TRUE`.

### Exercise 26 — Generated columns

A table has `payload jsonb` and a generated column `total_amount numeric(12,2)` derived from payload. What happens when inserting `"total":"N/A"`? Is the source JSON type strictly enforced?

### Exercise 27 — Indexing JSON

Compare three needs: filtering `event_type` as text, checking `@>` containment, and sorting `total_amount` numerically. Which index would you consider for each?

### Exercise 28 — Schema versions

Version 1 stores `order.total` as a number; version 2 stores `order.total.value`. Write a `CASE` picking the right path by `schema_version`. Why validate version first?

### Exercise 29 — Aggregating valid numbers

Write a `CASE` query extracting only JSON numbers from `order.total`, ignoring NULLs, and computing `COUNT` and `SUM`. Explain why row 6 with a negative number may still need business validation.

### Exercise 30 — Designing ETL output

Propose columns to store normalized data from JSON and rejection reasons. Why is storing only `total_amount NULL` insufficient for investigation?

<details>
<summary>Answer hints and solutions</summary>

**Exercise 1:** `jsonb`, `text`, `numeric` respectively. Can be verified using `pg_typeof(...)`.

**Exercise 2:** `jsonb_typeof` returns the **internal JSON type** name as text, e.g., `'string'`. `pg_typeof(payload->>'event_type')` returns **the SQL type of the expression**, which is `text`.

**Exercise 3:**

```sql
SELECT
    payload -> 'user' ->> 'id' AS way_1,
    payload #>> '{user,id}' AS way_2
FROM json_lab_events
WHERE event_id = 1;
-- '101' and '101', both text.
```

**Exercise 4:**

```sql
SELECT event_id,
       (payload #>> '{order,total}')::numeric AS total
FROM json_lab_events
WHERE event_id IN (1,2,5,8,9)
ORDER BY event_id;
```

The full table includes `'N/A'`, boolean `true`, and `'12,50'` which cannot cast to `numeric` under the example rules.

**Exercise 5:** `#>>` returns text, comparing by character/collation order; `::numeric` compares numerically. For instance, text `'100'` and `'9'` order differently than 100 and 9.

**Exercise 6:**

```sql
SELECT
    event_id,
    jsonb_typeof(payload -> 'order') AS order_kind,
    jsonb_typeof(payload #> '{order,total}') AS total_kind,
    (payload -> 'order') ? 'total' AS has_total
FROM json_lab_events
WHERE event_id IN (3,7);
```

Event 3 has `total_kind='null'` (text) and `has_total=true`; event 7 lacks `order`, so the path and existence check return SQL NULL.

**Exercise 7:** Empty JSON string produces text `''`; JSON null and missing both produce SQL NULL with `->>`. Yet their sources differ, affecting validation, requiredness, and analytics.

**Exercise 8:**

```sql
CASE WHEN jsonb_typeof(payload #> '{order,paid}')='boolean'
     THEN (payload #>> '{order,paid}')::boolean
     ELSE NULL::boolean END
```

Event 2 has a JSON string and is excluded under strict policy.

**Exercise 9:**

```sql
WHEN jsonb_typeof(payload #> '{order,paid}') = 'string'
 AND LOWER(BTRIM(payload #>> '{order,paid}'))
     IN ('true','false')
THEN LOWER(BTRIM(payload #>> '{order,paid}'))::boolean
```

Combine with the strict JSON boolean branch in `CASE`.

**Exercise 10:** February 30 does not exist despite matching the pattern. PostgreSQL 16+ can check `pg_input_is_valid(text, 'date')` combined with desired ISO format checks.

**Exercise 11:**

```sql
SELECT
    ('{"x":"2026-08-01T23:30:00+07:00"}'::jsonb ->> 'x')
        ::timestamptz AS instant,
    (
      ('{"x":"2026-08-01T23:30:00+07:00"}'::jsonb ->> 'x')
        ::timestamptz AT TIME ZONE 'Asia/Ho_Chi_Minh'
    )::date AS local_day;
```

`timestamp without time zone` loses offset-aware instant semantics.

**Exercise 12:**

```sql
SELECT TO_TIMESTAMP(
    ('{"t_ms":1785605400000}'::jsonb ->> 't_ms')
        ::double precision / 1000.0
);
```

The input is milliseconds, whereas `to_timestamp(double precision)` expects seconds since the Unix epoch.

**Exercise 13:**

```sql
CASE
  WHEN jsonb_typeof(payload #> '{order,total}')='number'
  THEN (payload #>> '{order,total}')::numeric
  ELSE NULL::numeric
END
```

Events 2, 4, and 9 hold **strings** and are excluded in strict mode.

**Exercise 14:**

```sql
WITH x AS (
  SELECT event_id,
         BTRIM(payload #>> '{order,total}') AS total_text
  FROM json_lab_events
)
SELECT
  event_id,
  CASE
    WHEN pg_input_is_valid(total_text, 'numeric')
    THEN total_text::numeric
    ELSE NULL::numeric
  END AS total
FROM x;
```

Syntactically valid `numeric` can still overflow `numeric(12,2)` or violate constraints like non-negativity.

**Exercise 15:** It is a **format policy choice**: the regex intentionally permits only non-negative decimals. It rejects scientific notation and signs; moreover, regex cannot replace magnitude, precision, and business domain checks.

**Exercise 16:**

```sql
SELECT
    payload #>> '{order,items,0,sku}' AS sku,
    (payload #>> '{order,items,0,qty}')::integer AS qty
FROM json_lab_events
WHERE event_id=1;
```

JSON arrays are 0-indexed; results are `A`, `2`.

**Exercise 17:** `tags` in event 8 is a JSON string, not an array. `jsonb_array_elements` requires an array; check `jsonb_typeof` and decide whether to reject or normalize.

**Exercise 18:**

```sql
SELECT
  i.item ->> 'sku' AS sku,
  (i.item ->> 'qty')::integer AS qty,
  (i.item ->> 'unit_price')::numeric AS unit_price
FROM json_lab_events AS e
CROSS JOIN LATERAL jsonb_array_elements(
  e.payload #> '{order,items}'
) AS i(item)
WHERE e.event_id=1
ORDER BY sku;
```

Two rows: A and B.

**Exercise 19:** A: `2 * 30.25 = 60.50`; B: `1 * 60 = 60`; item total for event 1 is **120.50**. Summing `order.total` after exploding two items would double-count 120.50.

**Exercise 20:**

```sql
SELECT e.event_id, i.item ->> 'sku' AS sku
FROM json_lab_events AS e
LEFT JOIN LATERAL jsonb_array_elements(
    CASE
      WHEN jsonb_typeof(e.payload #> '{order,items}')='array'
      THEN e.payload #> '{order,items}'
      ELSE '[]'::jsonb
    END
) AS i(item) ON TRUE;
```

The ELSE branch avoids passing non-arrays; LEFT JOIN retains the outer row. Record a separate invalid status if `items` is required to be an array.

**Exercise 21:** JSON array index in `-> 0` starts at **0**; `WITH ORDINALITY` numbers generated rows from **1**.

**Exercise 22:**

```sql
SELECT *
FROM jsonb_to_record(
    '{"total":120.50,"paid":true,"created_at":"2026-08-01"}'::jsonb
) AS x(total numeric, paid boolean, created_at date);
```

No. `total="N/A"` causes the numeric cast to fail.

**Exercise 23:**

```sql
SELECT *
FROM jsonb_to_recordset(
    '[{"sku":"A","qty":2,"unit_price":30.25},
      {"sku":"B","qty":1,"unit_price":60.00}]'::jsonb
) AS x(sku text, qty integer, unit_price numeric);
```

The string `"two"` cannot convert to integer and fails the whole statement.

**Exercise 24:**

```sql
SELECT event_id
FROM json_lab_events
WHERE payload @> '{"order":{"paid":true}}'::jsonb
ORDER BY event_id;
```

Event 2 has JSON string `"true"`, so it does not match containment expecting JSON boolean true.

**Exercise 25:** `CHECK` allows UNKNOWN caused by SQL NULL. Use:

```sql
CHECK (
    (jsonb_typeof(payload -> 'total')='number') IS TRUE
)
```

to reject both missing and non-numbers when `total` is a top-level key.

**Exercise 26:** The generated column must cast cleanly on write; `"N/A"` causes `INSERT`/`UPDATE` to fail. However, a valid numeric string `"80.00"` still casts, so enforce JSON type explicitly if the contract is strict.

**Exercise 27:** For text `event_type`, consider a B-tree expression index `(payload->>'event_type')`. For `@>`, consider a GIN index on `payload`. For numeric ranges/sorts, consider a B-tree on a normalized `numeric` SQL column or safe cast expression index on clean data.

**Exercise 28:**

```sql
CASE (doc->>'schema_version')::integer
  WHEN 1 THEN (doc #>> '{order,total}')::numeric
  WHEN 2 THEN (doc #>> '{order,total,value}')::numeric
  ELSE NULL::numeric
END
```

This assumes valid versions; on real data, validate `schema_version` before casting and reject unsupported versions.

**Exercise 29:**

```sql
WITH normalized AS (
    SELECT
      CASE
        WHEN jsonb_typeof(payload #> '{order,total}')='number'
        THEN (payload #>> '{order,total}')::numeric
        ELSE NULL::numeric
      END AS total_amount
    FROM json_lab_events
)
SELECT
    COUNT(total_amount) AS valid_numeric_count,
    SUM(total_amount) AS numeric_total
FROM normalized;
```

Under strict JSON typing, row 6's `-10.25` is a valid JSON number yet may violate non-negative money rules. Add domain validation if non-negative amounts are required.

**Exercise 30:** Store raw payload, source event ID, schema version, received timestamp, validation status/error, `total_amount numeric`, `paid boolean`, `order_date date`, currency, and source metadata. Storing NULL alone cannot distinguish missing, JSON null, wrong type, bad format, and out-of-range errors.

</details>

## 37. Quick extraction handbook

| Goal | PostgreSQL expression | Result / note |
|---|---|---|
| Get key as JSONB | `doc -> 'key'` | `jsonb` |
| Get key as text | `doc ->> 'key'` | `text` |
| Get nested path as JSONB | `doc #> '{a,b}'` | `jsonb` |
| Get nested path as text | `doc #>> '{a,b}'` | `text` |
| Check internal JSON type | `jsonb_typeof(doc -> 'key')` | text `'number'`, `'string'`, ... |
| Check SQL expression type | `pg_typeof(expr)` | `jsonb`, `text`, `numeric`, ... |
| Extract number | `(doc->>'amount')::numeric` | Only when castable |
| Extract integer | `(doc->>'id')::integer` | Check format and range |
| Extract boolean | `(doc->>'paid')::boolean` | Govern type/policy |
| Extract date | `(doc->>'day')::date` | JSON has no native date |
| Extract offset timestamp | `(doc->>'at')::timestamptz` | Clarify timezone |
| Check top-level key | `doc ? 'key'` | Boolean, non-recursive |
| JSON null | `jsonb_typeof(doc->'key')='null'` | Distinct from SQL NULL |
| Access first item | `doc->'items'->0` | JSON index starts at 0 |
| Expand array | `jsonb_array_elements(doc->'items')` | One row per item |
| Expand array to text | `jsonb_array_elements_text(...)` | Text per element |
| Object to record | `jsonb_to_record(...)` | Declare column types |
| Object array to recordset | `jsonb_to_recordset(...)` | Dirty data still fails |
| Complex JSON path | `jsonb_path_exists(...)` | JSONPath |
| Containment | `doc @> '{"a":1}'::jsonb` | Distinguishes JSON string/number |
| Check text castability | `pg_input_is_valid(text,'numeric')` | PostgreSQL 16+ with limits |
| Safer scalar extraction | `CASE WHEN type_ok THEN text::type END` | Still check domain bounds |

### 37.1. Three essential patterns

**Pattern 1 — Extracting numbers when schema is known clean:**

```sql
SELECT
    event_id,
    (payload #>> '{order,total}')::numeric AS total_amount
FROM json_lab_events
WHERE event_id IN (1, 5, 14);
```

**Pattern 2 — Never casting wrong JSON types:**

```sql
SELECT
    event_id,
    CASE
        WHEN jsonb_typeof(payload #> '{order,total}') = 'number'
        THEN (payload #>> '{order,total}')::numeric
        ELSE NULL::numeric
    END AS total_amount
FROM json_lab_events;
```

**Pattern 3 — Expanding arrays while preserving event trace:**

```sql
SELECT
    e.event_id,
    i.item ->> 'sku' AS sku
FROM json_lab_events AS e
CROSS JOIN LATERAL jsonb_array_elements(
    CASE
        WHEN jsonb_typeof(e.payload #> '{order,items}') = 'array'
        THEN e.payload #> '{order,items}'
        ELSE '[]'::jsonb
    END
) AS i(item);
```

## 38. Conclusion

Extracting typed values from JSON is not just knowing `->>` or `#>>` syntax. What matters most is **connecting three semantic layers accurately**:

```text
Value in JSON
    │
    ├── number / string / boolean / object / array / null / missing
    │
    ▼
PostgreSQL extraction expression
    │
    ├── ->, #>   → JSONB
    └── ->>, #>> → TEXT
    │
    ▼
Properly typed SQL value
    │
    ├── numeric / integer / boolean
    ├── date / timestamptz
    ├── record / array element rows
    └── NULL with well-defined meaning
    │
    ▼
Validation + business logic + reporting
```

Remember four principles:

1. **Know source and target types:** a JSON number is not automatically SQL numeric, nor is a date-shaped JSON string automatically SQL date. `->>` always returns text, whereas `->` preserves JSON values.
2. **Never blindly cast untrusted data:** distinguish missing, JSON null, empty string, wrong type, wrong format, and out-of-range; use schema validation, `CASE`, or `pg_input_is_valid` where supported.
3. **Preserve granularity when handling arrays:** `jsonb_array_elements` turns one event into multiple rows; item aggregations must be grouped back to the proper key before summing order-level values.
4. **Model typed columns for computation:** JSONB suits flexible data, yet critical numeric/date/boolean fields need clear contracts, quality controls, and indexes aligned with real queries.

Once you know whether a JSON field is a **number or string**, when to cast to **SQL `NUMERIC`**, and how to **isolate invalid values into clear error reasons rather than breaking the whole query**, you have the foundation to use extended JSON data accurately, traceably, and reliably.
