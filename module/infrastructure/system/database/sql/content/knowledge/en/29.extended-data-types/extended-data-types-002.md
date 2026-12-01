# Storing and Validating JSON in SQL Databases

System data does not always fit neatly into fixed columns. An order can have multiple line items, a log record can carry metadata that varies by event type, or an application can receive webhooks whose attributes evolve across versions. **JSON (JavaScript Object Notation)** is a widely used data interchange format for such cases.

Example of an order-created event:

```json
{
  "event_type": "ORDER_CREATED",
  "order_id": 1001,
  "tenant_id": 10,
  "items": [
    { "sku": "MOUSE-01", "qty": 2, "unit_price": 350.50 },
    { "sku": "PAD-01", "qty": 1, "unit_price": 80.00 }
  ],
  "metadata": {
    "channel": "web",
    "coupon": null
  }
}
```

You can store that entire document inside **a single JSON column**, but you must distinguish at least three questions:

1. **Is it syntactically valid JSON?** Are brackets, commas, strings, numbers, escapes, and literals valid?
2. **Does it match the expected structure?** Are `event_type`, `order_id`, and `items` present? Is `order_id` truly a number? Is `items` an array?
3. **Does it obey business and security rules?** Does the tenant have permission to create this order? Do the SKUs exist? Are quantities positive? Is personal data being leaked into logs?

A database management system can validate the **syntax** layer well, but that **does not automatically prove** structural or business validity. This lesson belongs to the **Extended Data Types** chapter of the **Database SQL** module, explaining how to store and validate JSON in **PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, and SQLite**, complete with hands-on examples, schema design, indexing, `NULL` handling, limits, and exercises.

> The main demonstrations use **PostgreSQL** and can be run on a test database with permission to create temporary tables. Examples for other DBMSs are marked separately and **do not share a single SQL syntax**. When testing invalid JSON, PostgreSQL may raise an error and abort the current statement; run each test separately or use `SAVEPOINT`/`ROLLBACK` appropriately.

## 1. JSON is a data format, not "any string that looks like an object"

Modern standard JSON allows a **top-level value** of any of the following types:

| JSON Type | JSON Example | Meaning |
|---|---|---|
| Object | `{"id": 7, "ok": true}` | Collection of key–value pairs |
| Array | `[1, "x", false]` | Ordered list |
| String | `"hello"` | Double-quoted string |
| Number | `42`, `-1.5`, `1e3` | Numeric value in JSON syntax |
| Boolean | `true`, `false` | Two literals written in **lowercase** |
| Null | `null` | JSON null literal |

A JSON object has **string keys**, enclosed in double quotes:

```json
{ "name": "An", "age": 22 }
```

This is **not** standard JSON:

```text
{ name: 'An', age: 22 }
```

The snippet above resembles JavaScript object literal syntax: keys are unquoted and string values use single quotes.

### 1.1. Important syntax rules

- Object keys must be **double-quoted strings**.
- JSON strings use double quotes; single quotes are not interchangeable.
- Array elements and object pairs are separated by commas, with **no trailing comma** in standard JSON.
- Booleans and null must be written as `true`, `false`, `null`, not `True`, `False`, `NULL`.
- **No comments** (`// ...` or `/* ... */`) are allowed in standard JSON.
- JSON numbers **do not use `NaN`, `Infinity`**, or `+12` in standard format.
- JSON numbers cannot have leading zeros like `0012`, except `0` and valid decimal/exponent forms.
- Text data must use valid encoding and handle escapes such as `\"`, `\\`, `\n`, `\uXXXX` per the JSON standard.

### 1.2. Valid vs. invalid comparison table

| Data | Standard JSON? | Explanation |
|---|---|---|
| `{"id":1}` | Yes | Valid object |
| `[1,2,3]` | Yes | Valid array |
| `"An"` | Yes | JSON string, distinct from SQL string `'An'` |
| `123` | Yes | Valid top-level number under RFC 8259 |
| `true` | Yes | Valid top-level boolean |
| `null` | Yes | Valid JSON null |
| `{id:1}` | No | Key is not double-quoted |
| `{'id':1}` | No | Single quotes are not JSON quotes |
| `{"id":1,}` | No | Trailing comma present |
| `{"ok":True}` | No | `True` is not a JSON literal |
| `[1,,2]` | No | Missing value between commas |
| `{"n":NaN}` | No | `NaN` is not a standard JSON number |
| `{"n":01}` | No | Number with leading zero is invalid |
| `// note\n{"id":1}` | No | Comments are not part of standard JSON |

**Special note:** Some parsers support **JSON5** or "lax" variants. They may accept comments, single quotes, and trailing commas. **Accepting JSON5 does not mean the string is standard JSON** for interchange with other systems.

## 2. Syntactically valid JSON is not necessarily business-valid

Both of the following documents are **syntactically valid JSON**:

```json
{"event_type":"ORDER_CREATED","order_id":1001,"items":[]}
```

```json
{"event_type":"ORDER_CREATED","order_id":"abc","items":"not an array"}
```

Yet if business rules specify:

- `event_type` must be one of the allowed values.
- `order_id` must be a positive integer.
- `items` must be an array with at least one element.
- Each element of `items` must have `sku` and a positive integer `qty`.

then the second document is structurally invalid; the first may also be invalid because the `items` array is empty.

We must distinguish the layers of validation:

| Layer | Example question | Common mechanisms |
|---|---|---|
| **Syntax** | Are brackets/commas and literals valid? | JSON type, parser, `JSON_VALID`, `ISJSON` |
| **Root type** | Is the root an object rather than an array/scalar? | `jsonb_typeof`, `JSON_TYPE`, `IS JSON OBJECT` |
| **Structure** | Do required fields have the right types? | CHECK with JSON operators, JSON Schema, validation service |
| **Value domain** | Is `status` within allowed values? | CHECK, enum/lookup tables, or schema validation |
| **Relational** | Do `order_id`/`sku` exist in other tables? | Foreign keys on relational columns, service/triggers |
| **Authorization** | Does the caller have permission for `tenant_id`? | Authentication, authorization, RLS, permissions |
| **Scale** | Is the document too large or deeply nested? | API limits, parser limits, DB limits, timeouts/quotas |

**Never treat `JSON_VALID(payload) = 1` as proof that `order_id` exists, has the right type, or belongs to the caller's tenant.**

## 3. When to store JSON vs. split into columns or tables

JSON fits **flexible attributes**, event payloads, metadata, or multi-version content. However, fields acting as keys or relationships should usually be **regular relational columns**.

### 3.1. Storing everything in one JSON

```sql
-- PostgreSQL, illustrative only.
CREATE TABLE raw_events (
    payload jsonb NOT NULL
);
```

Pros: simple outer schema, accommodates diverse payloads. Cons:

- Hard to design primary keys, tenant isolation, statuses, and targeted indexes.
- Hard to enforce FKs based on deep JSON paths.
- Hard to reconcile multiple document versions.
- Encourages filtering via JSON functions everywhere.

### 3.2. Hybrid model: relational columns and JSON

```sql
CREATE TABLE events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload jsonb NOT NULL
);
```

Here:

- `event_id` is the event identity.
- `tenant_id` serves authorization, partitioning, and querying.
- `event_type` is an important filter field that can be constrained and indexed.
- `received_at` records when the system received the event.
- `payload` holds flexible, event-version-specific parts.

A **hybrid** model is usually far easier to maintain than "everything in JSON" when identifier and authorization fields are used frequently.

### 3.3. Order line items: split into tables when FKs/aggregates are needed

An `items` list in JSON may work well for **storing an event snapshot**, but if each line item requires a FK to the `products` table and independent inventory updates, a relational model is typically better:

```text
orders(order_id, tenant_id, ...)
order_items(order_id, line_no, sku, qty, unit_price, ...)
products(sku, ...)
```

Just because JSON supports arrays does not mean it replaces foreign keys, normalization, and multi-table transactions.

## 4. PostgreSQL: json and jsonb types

PostgreSQL has **two distinct data types**:

| Aspect | `json` | `jsonb` |
|---|---|---|
| Storage | Preserves input JSON text after validation | Parsed binary representation |
| Syntax validation on write | Yes | Yes |
| Whitespace, key order | Preserves original input | Does not guarantee preserving original order/formatting |
| Duplicate keys | May preserve duplicate key pairs as provided | Retains only one value, typically the last |
| Reading/querying | Often requires re-parsing during processing | Convenient for queries and advanced operators |
| Indexing | More limited; expressions can be used per case | Supports GIN and specialized indexing strategies |
| Common use case | Need to preserve original JSON formatting | Need searching, filtering, and processing JSON in DB |

Example:

```sql
-- PostgreSQL: both are valid JSON data.
SELECT '{"name":"An","count":1}'::json  AS as_json;
SELECT '{"name":"An","count":1}'::jsonb AS as_jsonb;
```

When a value is invalid:

```sql
-- TEST SEPARATELY: JSON syntax error.
SELECT '{"name":"An",}'::jsonb;
```

PostgreSQL never auto-fixes a trailing comma when casting to `jsonb`.

### 4.1. Need `json` to preserve original text as evidence?

PostgreSQL's `json` preserves many textual details such as whitespace, key order, and duplicate keys. `jsonb` normalizes the representation, so it **does not preserve the input string byte-for-byte**.

If the business requires **storing the exact payload received from a webhook for signature verification or audit**, consider storing a separate **raw payload** column with metadata/signature, timestamp, and security policies. Do not assume a `jsonb` column alone can reconstruct signatures computed over original bytes.

### 4.2. jsonb has additional Unicode/number constraints

PostgreSQL `jsonb` applies stricter checks in some cases than `json`, such as invalid Unicode escapes, `\u0000`, or numbers outside the range supported by its internal representation. With external payloads, "parser A accepted it" does not guarantee PostgreSQL `jsonb` will accept the exact same string.

For extremely large JSON numbers or numeric values requiring **exact original text representation**, establish a policy upfront; different systems parse numbers into internal types with different limits and normalization.

## 5. PostgreSQL sample table: enforcing an object with basic fields

Let's create a temporary table holding `ORDER_CREATED` events. Use `jsonb` so the DB validates JSON syntax immediately on write.

```sql
CREATE TEMP TABLE demo_json_events (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    received_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    payload JSONB NOT NULL,

    -- Reject JSON null, array, or scalar as root.
    CONSTRAINT chk_payload_object
      CHECK ((jsonb_typeof(payload) = 'object') IS TRUE),

    -- event_type must be a valid JSON string value.
    CONSTRAINT chk_event_type
      CHECK ((
          jsonb_typeof(payload -> 'event_type') = 'string'
          AND payload ->> 'event_type' = 'ORDER_CREATED'
      ) IS TRUE),

    -- order_id must be a JSON number formatted as a non-negative integer.
    CONSTRAINT chk_order_id
      CHECK ((
          jsonb_typeof(payload -> 'order_id') = 'number'
          AND (payload ->> 'order_id') ~ '^[0-9]+$'
      ) IS TRUE),

    -- items must be a JSON array.
    CONSTRAINT chk_items_array
      CHECK ((
          jsonb_typeof(payload -> 'items') = 'array'
      ) IS TRUE)
);
```

Why write `(...) IS TRUE` in these CHECK constraints?

- In SQL, conditions can return **TRUE**, **FALSE**, or **UNKNOWN** (`NULL`).
- Standard PostgreSQL CHECK constraints reject **FALSE**, but **accept UNKNOWN**.
- If the `items` key is missing, `payload -> 'items'` returns SQL `NULL`; `jsonb_typeof(...) = 'array'` evaluates to UNKNOWN.
- Appending `IS TRUE` turns the CHECK expression into **FALSE** when the value is missing/UNKNOWN, preventing it from slipping through.

This is a critical pitfall when writing **CHECK constraints on JSON paths**: writing `CHECK (jsonb_typeof(payload->'items') = 'array')` alone may not require the `items` field to exist.

### 5.1. Inserting a valid document

```sql
INSERT INTO demo_json_events (tenant_id, payload)
VALUES (
    10,
    '{
      "event_type": "ORDER_CREATED",
      "order_id": 1001,
      "items": [
        {"sku":"MOUSE-01","qty":2,"unit_price":350.50},
        {"sku":"PAD-01","qty":1,"unit_price":80}
      ],
      "metadata":{"channel":"web","coupon":null}
    }'::jsonb
);
```

This creates one row in the temporary table. `items` and `metadata` live inside JSON, while `tenant_id` is stored in a relational column as a scoping key.

### 5.2. Inserting a root array: blocked

```sql
-- TEST SEPARATELY: valid JSON syntax, but rejected by root object CHECK.
INSERT INTO demo_json_events (tenant_id, payload)
VALUES (10, '[1,2,3]'::jsonb);
```

Key takeaway: **`[1,2,3]` is valid JSON**, yet **invalid against this table's schema**.

### 5.3. Inserting valid JSON missing a key: blocked

```sql
-- TEST SEPARATELY: missing order_id or items.
INSERT INTO demo_json_events (tenant_id, payload)
VALUES (10, '{"event_type":"ORDER_CREATED"}'::jsonb);
```

The `IS TRUE` conditions are designed to reject missing required keys.

### 5.4. order_id as string instead of number: blocked

```sql
-- TEST SEPARATELY:
INSERT INTO demo_json_events (tenant_id, payload)
VALUES (
  10,
  '{"event_type":"ORDER_CREATED","order_id":"1001","items":[]}'::jsonb
);
```

Even though `"1001"` looks numeric, its JSON type is **string**. The constraint requires `jsonb_typeof(...) = 'number'` and rejects it.

### 5.5. Do not mistake these CHECKs for full JSON Schema

The demo table **does not yet check**:

- `items` must have at least one element.
- Each `items` element must be an object.
- `sku` must exist and be a non-empty string.
- `qty` must be a positive integer.
- `unit_price` must be non-negative.
- `order_id` must exist in the `orders` table.
- Total amount from items matches the order.
- Whether `tenant_id` in the payload matches the tenant column and caller's permissions.

Those are deeper structural and business validation layers; they can be handled in the application, a JSON Schema validator, or carefully designed triggers/constraints. **The more complex cross-table/array rules you cram into CHECK constraints, the harder maintenance becomes.**

## 6. Querying PostgreSQL JSON: reading values and types

Common PostgreSQL operators and functions:

| Operator/Function | Meaning | Typical result |
|---|---|---|
| `payload -> 'key'` | Get JSON value at key | `jsonb` |
| `payload ->> 'key'` | Get value as SQL text | `text` or SQL NULL |
| `payload #> '{a,b}'` | Get JSON at nested path | `jsonb` |
| `payload #>> '{a,b}'` | Get text at nested path | `text` |
| `jsonb_typeof(value)` | JSON type of value | `object`, `array`, `string`, `number`, `boolean`, `null` |
| `jsonb_array_length(array)` | Number of array elements | integer; errors if input is not an array |
| `payload ? 'key'` | Check top-level key existence on object | boolean |
| `payload @> '{"k":"v"}'::jsonb` | Check JSON containment | boolean |

Example:

```sql
SELECT
    event_id,
    payload ->> 'event_type' AS event_type,
    payload -> 'order_id' AS order_id_json,
    payload ->> 'order_id' AS order_id_text,
    payload #>> '{metadata,channel}' AS channel,
    jsonb_array_length(payload -> 'items') AS item_count
FROM demo_json_events
ORDER BY event_id;
```

The sample document has two elements in `items`, so `item_count = 2`.

### 6.1. Use -> or ->>?

```sql
SELECT
    '{"n":123}'::jsonb -> 'n'  AS json_number,
    '{"n":123}'::jsonb ->> 'n' AS sql_text;
```

`->` preserves the **JSON number**; `->>` returns the SQL string `'123'`. To perform arithmetic, cast to an appropriate numeric SQL type:

```sql
SELECT
    (payload ->> 'order_id')::bigint AS order_id
FROM demo_json_events;
```

In the demo table, the CHECK restricts `order_id` to digits, but it **does not bound the value to BIGINT range**. An extremely large JSON number can pass the regex yet fail when cast. If a `BIGINT` key is required, check range bounds or **extract `order_id` into a separate bigint column**.

### 6.2. The -> operator on a non-existent path

```sql
SELECT '{"a":1}'::jsonb -> 'missing' AS value;
```

The result is **SQL NULL**, not a special JSON object indicating a missing key. When enforcing required keys, use `?` or type checks that explicitly evaluate to FALSE.

### 6.3. Inspecting array elements

```sql
SELECT
    e.event_id,
    item.value ->> 'sku' AS sku,
    item.value ->> 'qty' AS qty_text
FROM demo_json_events AS e
CROSS JOIN LATERAL jsonb_array_elements(e.payload -> 'items') AS item(value)
ORDER BY e.event_id, sku;
```

This expands the array into multiple rows. The sample data has two line items; the result shows the SKU and quantity for each line.

Do not assume `qty_text` is an integer: `->>` returns text, so validate and cast before numeric usage.

## 7. SQL NULL, JSON null, missing key, and string "null"

This area is a frequent source of bugs in code.

### 7.1. Four distinct situations

| Situation | Example | Meaning |
|---|---|---|
| **SQL NULL** | `NULL::jsonb` | The SQL cell has no value |
| **JSON null** | `'null'::jsonb` | The cell holds a **JSON value** equal to null |
| **Missing key** | `'{}'::jsonb -> 'a'` | Path lookup missing; typically returns SQL NULL |
| **JSON string "null"** | `'"null"'::jsonb` | A string containing the four characters n-u-l-l |

Example:

```sql
SELECT
    jsonb_typeof(NULL::jsonb)      AS sql_null_type,
    jsonb_typeof('null'::jsonb)    AS json_null_type,
    jsonb_typeof('"null"'::jsonb)  AS string_null_type;
```

Logical results:

- `sql_null_type` is **SQL NULL**.
- `json_null_type` is the text `'null'`.
- `string_null_type` is the text `'string'`.

### 7.2. Path access can erase the distinction

```sql
SELECT
    '{"coupon":null}'::jsonb ? 'coupon' AS key_exists,
    '{"coupon":null}'::jsonb -> 'coupon' AS as_json,
    '{"coupon":null}'::jsonb ->> 'coupon' AS as_text;
```

- `key_exists` is TRUE.
- `as_json` is the **JSON null value**.
- `as_text` is **SQL NULL**.

For `'{}'::jsonb`, `? 'coupon'` is FALSE and `-> 'coupon'` is SQL NULL. If the business distinguishes **"client sent coupon:null"** from **"client omitted coupon"**, reading `->>` alone is insufficient.

### 7.3. NOT NULL does not forbid JSON null

In PostgreSQL:

```sql
CREATE TEMP TABLE demo_not_null_json (
    id INTEGER PRIMARY KEY,
    payload jsonb NOT NULL
);

INSERT INTO demo_not_null_json VALUES (1, 'null'::jsonb);
```

The INSERT is valid: the column is **not SQL NULL**; it holds JSON null. If business rules require a root object, add a constraint:

```sql
CHECK ((jsonb_typeof(payload) = 'object') IS TRUE)
```

Similarly, a nullable column can hold either SQL NULL or a JSON document containing JSON null. You must clearly define the semantics of both cases.

## 8. Duplicate keys: syntactically valid JSON can be ambiguous

Example:

```json
{"role":"viewer","role":"admin"}
```

Many JSON parsers **do not treat duplicate keys as a syntax error** by default. Yet semantics can vary:

- PostgreSQL `json` preserves multiple keys in the text.
- PostgreSQL `jsonb` keeps a single value (typically the last) when normalizing duplicate keys.
- MySQL stores JSON in a normalized representation with its own duplicate-key handling policy.
- MariaDB stores text, and some extraction functions pick values differently for duplicate keys.
- SQL Server `ISJSON` **does not check for unique keys** at the same level.
- Some JSON Schema/parser tools offer strict duplicate detection options; enable them when policy requires.

### 8.1. Why is this dangerous?

A gateway reading the first key might interpret `role = viewer`, while a DB writer reading the last key sees `role = admin`. If two layers use JSON for **authorization**, this inconsistency creates a security vulnerability.

**Recommendation:** for externally supplied data—especially containing roles, prices, tenants, statuses, or signatures—**reject duplicate keys** using an explicit parser policy at the ingestion boundary rather than relying on "jsonb will normalize it anyway."

### 8.2. Do not depend on object key order

A JSON object represents a key–value mapping; do not rely on key ordering for business logic. If order matters, use a JSON array or an explicit sequence field.

`jsonb` may output keys in a different order than the input. Never use re-serialized JSON text as proof of an original digital signature unless a canonicalization standard agreed upon by all parties is used.

## 9. Strings, numbers, datetimes, and data types in JSON

JSON has no native datetime, fixed-scale DECIMAL, or UUID type.

```json
{
  "price": 19.95,
  "quantity": 2,
  "sold_at": "2026-11-14T07:30:00Z",
  "external_id": "0000123",
  "active": true
}
```

Key distinctions:

- `price` is a **JSON number**; there is no "DECIMAL(12,2)" metadata inside JSON syntax itself.
- `sold_at` is a **JSON string**; the application must validate ISO 8601 formatting, timezone, parseability, and temporal semantics.
- `external_id` is stored as a **string**, preserving leading zeros and avoiding treating identifiers as numbers.
- `active` is a **JSON boolean**, not the string `"true"`.
- For money, parsing numbers via floating-point types can introduce precision errors; SQL typically uses `DECIMAL/NUMERIC` on relational columns or controlled conversion.

### 9.1. A JSON field can change types across records

For example:

```json
{"quantity": 3}
```

and:

```json
{"quantity": "3"}
```

are both valid JSON. However, queries casting to integer or aggregating may fail or behave inconsistently. Decide whether the API accepts both types or **strictly requires a JSON number**.

### 9.2. Traps with huge numbers and decimals

One system may parse JSON numbers as floats, another as exact decimals or with magnitude limits. Never use JSON numbers exceeding the target SQL type's range without validation; for long identifiers, transmit **string identifiers**.

If financial data requires 2 decimal places and exact arithmetic, consider storing `amount NUMERIC(12,2)` in a relational column or validating string-encoded monetary amounts per contract.

## 10. Filtering JSON data with CHECK and its limitations

CHECK constraints enforce straightforward row-level rules:

```sql
-- PostgreSQL: example on another table, no need to re-run the demo.
CREATE TABLE webhook_messages (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload jsonb NOT NULL,

    CONSTRAINT chk_root_object
      CHECK ((jsonb_typeof(payload) = 'object') IS TRUE),

    CONSTRAINT chk_kind
      CHECK ((
        jsonb_typeof(payload -> 'kind') = 'string'
        AND payload ->> 'kind' IN ('created', 'updated', 'deleted')
      ) IS TRUE)
);
```

### 10.1. CHECK fits conditions that do not look up other tables

For example:

- Root is an object.
- Key `kind` must be a string in an allowed list.
- Key `items` must be an array.
- A flag must be a boolean.
- A code field has clear length/format bounds.

These rules can be checked on **the row being written itself**.

### 10.2. CHECK does not replace FKs

If the payload contains:

```json
{"customer_id": 999999}
```

and `customer_id` must exist in the `customers` table, a CHECK constraint on JSON **does not create a foreign key relationship** to that table. A durable solution is to extract it into a relational column:

```sql
customer_id BIGINT REFERENCES customers(customer_id)
```

while keeping supplemental JSON in another column.

A generated column from JSON can also support indexes/FKs in some engines, though syntax, expression immutability, and using generated columns as FKs **vary by DBMS**. Never assume every engine supports FKs directly over `$.customer_id`.

### 10.3. Checking all array elements is harder than checking the root

To guarantee **every element** in `items` has `qty > 0` and a string SKU, you need a validator that iterates over elements. PostgreSQL has functions like `jsonb_array_elements` for querying, but CHECK constraints are not designed to wrap arbitrary subqueries or set-returning functions directly.

Options:

1. Validate with **JSON Schema** and application code before INSERT.
2. Use a carefully designed, tested, and permission-controlled **trigger** or validation function.
3. Normalize the array into a child table with `CHECK(qty > 0)` and a FK to SKU.
4. Use DBMS/extension-specific JSON schema validation features once version support is verified.

Do not cram unmaintainable structural validation into SQL just to insist "everything must live in the database."

## 11. JSON Schema: validating structure, not just parsing

**JSON Schema** describes allowed JSON documents—such as object types, required keys, value types, numeric ranges, string patterns, and array rules. It is an invaluable layer when APIs accept versioned documents.

Simplified JSON Schema example:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["event_type", "order_id", "items"],
  "properties": {
    "event_type": {
      "type": "string",
      "const": "ORDER_CREATED"
    },
    "order_id": {
      "type": "integer",
      "minimum": 1
    },
    "items": {
      "type": "array",
      "minItems": 1,
      "items": {
        "type": "object",
        "required": ["sku", "qty"],
        "properties": {
          "sku": {"type": "string", "minLength": 1},
          "qty": {"type": "integer", "minimum": 1},
          "unit_price": {"type": "number", "minimum": 0}
        }
      }
    }
  }
}
```

A compliant JSON Schema validator checks many constraints that `JSON_VALID` knows nothing about.

### 11.1. What JSON Schema still does not solve on its own

- Whether the caller is permitted to act on the order's tenant.
- Whether the SKU exists in the products table at write time.
- Whether inventory is sufficient and unchanged by concurrent transactions.
- Whether an event ID is a duplicate replay.
- Whether the product price matches the active contract at transaction time.
- Whether the payload contains policy-violating personal data.

Those are **relational, transactional, and authorization rules**; they require solutions at the appropriate DB/service layer.

### 11.2. The schema_version key

One design pattern:

```json
{
  "schema_version": 2,
  "event_type": "ORDER_CREATED",
  "order_id": 1001,
  "items": []
}
```

When storing documents, record the version explicitly:

- Version 1 requires `event_type` and `order_id`.
- Version 2 adds `items` of type array.
- Consumers choose the validator/transformer based on `schema_version`.
- Never write code assuming all historical rows contain new fields.

You can store `schema_version` as a relational column for easier filtering/migrations while also keeping it in JSON for external interchange. If stored in both places, verify **they match**.

## 12. PostgreSQL: querying and indexing jsonb

A major benefit of `jsonb` is its variety of indexing options. Example query:

```sql
SELECT event_id
FROM demo_json_events
WHERE payload @> '{"event_type":"ORDER_CREATED"}'::jsonb;
```

`@>` checks **containment**. On large tables, a GIN index can accelerate certain jsonb operators:

```sql
CREATE INDEX ix_demo_events_payload_gin
ON demo_json_events
USING GIN (payload);
```

### 12.1. A whole-document GIN index does not replace specialized indexes

If the application frequently filters by tenant and event type, an **expression index** can be a better fit:

```sql
CREATE INDEX ix_demo_event_type
ON demo_json_events (tenant_id, (payload ->> 'event_type'));
```

Query:

```sql
SELECT event_id, received_at
FROM demo_json_events
WHERE tenant_id = 10
  AND payload ->> 'event_type' = 'ORDER_CREATED';
```

A B-tree index on an expression can serve equality, range, and ordering queries matching that expression. A GIN index over the whole JSON generally serves containment/path patterns. Do not create indexes for every key just because it exists in the document.

### 12.2. jsonb_ops and jsonb_path_ops

PostgreSQL offers GIN operator classes such as `jsonb_ops` (default) and `jsonb_path_ops`. They differ in supported operators, index size, and efficiency depending on query patterns.

Example:

```sql
CREATE INDEX ix_demo_events_path_ops
ON demo_json_events
USING GIN (payload jsonb_path_ops);
```

`jsonb_path_ops` suits certain containment/path patterns, but **does not support all operators provided by the default GIN index**. If your workload frequently checks key existence with `?`, verify operator class support before choosing it. Do not keep two overlapping large GIN indexes on a production table without measured justification.

### 12.3. Use EXPLAIN instead of assuming an index is always chosen

```sql
EXPLAIN
SELECT event_id
FROM demo_json_events
WHERE payload @> '{"event_type":"ORDER_CREATED"}'::jsonb;
```

The temporary table only has a few rows, so PostgreSQL may choose **Seq Scan**; that is not proof the index is broken. Evaluate with sufficiently large datasets, realistic statistics, and actual read/write workloads.

### 12.4. Indexes do not enforce schema validity

Indexes accelerate lookups and can enforce uniqueness if created as unique indexes on an appropriate key; **a GIN index on payload does not force `order_id` to exist or have the right type**. Those invariants must be protected via CHECKs, validators, or relational modeling.

## 13. MySQL: native JSON type and JSON_VALID

MySQL has a dedicated **`JSON` type**, stored in an optimized internal format for JSON operations. When inserting into a column of this type, MySQL **validates syntax** and rejects malformed JSON text.

MySQL example:

```sql
CREATE TABLE demo_mysql_json_events (
    event_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    tenant_id INT NOT NULL,
    payload JSON NOT NULL
);

INSERT INTO demo_mysql_json_events (tenant_id, payload)
VALUES (
    10,
    '{"event_type":"ORDER_CREATED","order_id":1001,"items":[]}'
);
```

The following is rejected:

```sql
-- MySQL: TEST SEPARATELY, trailing comma is invalid.
INSERT INTO demo_mysql_json_events (tenant_id, payload)
VALUES (10, '{"event_type":"ORDER_CREATED",}');
```

### 13.1. The JSON_VALID function

```sql
SELECT
    JSON_VALID('{"a":1}') AS valid_object,
    JSON_VALID('{"a":1,}') AS invalid_object,
    JSON_VALID('null') AS valid_json_null;
```

Returns **1, 0, 1** respectively under MySQL JSON syntax validation. `JSON_VALID(NULL)` returns SQL NULL; when using it in CHECK constraints, keep three-valued logic in mind.

### 13.2. MySQL: JSON_TYPE and root object condition

```sql
SELECT JSON_TYPE(CAST('{"id":1}' AS JSON)) AS root_type;
-- OBJECT
```

On MySQL 8.0.16+ (where CHECK constraints are actively enforced), you can write:

```sql
CREATE TABLE demo_mysql_checked_events (
    event_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    payload JSON NOT NULL,
    CONSTRAINT chk_root_object
        CHECK (JSON_TYPE(payload) = 'OBJECT')
);
```

The `JSON` type already validates syntax. This `CHECK` additionally verifies that **the root is an object**. To restrict `event_type` to a specific set of values, add a dedicated condition.

**Version note:** MySQL versions prior to 8.0.16 parsed CHECK syntax without enforcing it. Do not inspect `SHOW CREATE TABLE` and assume CHECK constraints protect data on legacy MySQL versions.

### 13.3. MySQL: JSON_EXTRACT, ->, and ->>

```sql
SELECT
    JSON_EXTRACT(payload, '$.order_id') AS order_id_json,
    JSON_UNQUOTE(JSON_EXTRACT(payload, '$.event_type')) AS event_type
FROM demo_mysql_json_events;
```

With a JSON column, shorthand operators can be used:

```sql
SELECT
    payload -> '$.order_id' AS order_id_json,
    payload ->> '$.event_type' AS event_type_text
FROM demo_mysql_json_events;
```

Do not conflate the return types of `JSON_EXTRACT` and `JSON_UNQUOTE`: one returns a JSON value, the other returns a SQL string. When an integer is needed, cast safely.

### 13.4. MySQL JSON_SCHEMA_VALID by version

MySQL 8.0.17+ provides `JSON_SCHEMA_VALID` to validate documents against JSON Schema within **the draft/feature scope supported by MySQL**.

Conceptual example:

```sql
-- MySQL 8.0.17+, illustrating a simple schema.
SELECT JSON_SCHEMA_VALID(
    '{"type":"object","required":["id"],"properties":{"id":{"type":"integer"}}}',
    '{"id":123}'
) AS conforms_to_schema;
```

Returns **1** when the document conforms to the schema within supported features. Do not assume MySQL supports every keyword of JSON Schema 2020-12 like a modern validator library; verify the documented draft and limitations in MySQL's documentation.

### 13.5. MySQL JSON still has duplicate key considerations

MySQL normalizes how objects are stored, including duplicate keys. Never rely on duplicate-key resolution behavior to enforce authorization. If an application receives payloads from multiple services, enforce **a consistent parser policy and reject duplicate keys** when attributes are sensitive.

## 14. MariaDB: JSON is generally an alias for LONGTEXT

This is an important distinction: **MariaDB does not use the same binary JSON type mechanism as MySQL**. In MariaDB, `JSON` is documented as an alias for **`LONGTEXT COLLATE utf8mb4_bin`** for compatibility.

Example:

```sql
-- MariaDB
CREATE TABLE demo_mariadb_events (
    event_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    payload JSON NOT NULL
);
```

In many modern MariaDB versions, a `JSON` column definition includes a `JSON_VALID(payload)` check constraint; however, version history and schema creation/restoration behave differently. When certainty is required in a real environment, check:

```sql
SHOW CREATE TABLE demo_mariadb_events;
```

If using `LONGTEXT` explicitly, you can add a CHECK constraint:

```sql
CREATE TABLE demo_mariadb_events_text (
    event_id BIGINT PRIMARY KEY AUTO_INCREMENT,
    payload LONGTEXT CHARACTER SET utf8mb4
        COLLATE utf8mb4_bin NOT NULL,
    CONSTRAINT chk_payload_valid
        CHECK (JSON_VALID(payload) = 1)
);
```

### 14.1. Why MySQL JSON and MariaDB JSON should not be treated as identical

| Aspect | MySQL | MariaDB |
|---|---|---|
| `JSON` data type | Native JSON type with MySQL internal representation | Text alias `LONGTEXT` per MariaDB |
| Data validation | JSON type rejects invalid syntax | Typically via `JSON_VALID`/CHECK; verify actual schema |
| Input formatting preservation | Not a raw byte-for-byte copy | Textual data preserved per MariaDB mechanics |
| Duplicate keys | Own normalization/read behavior | Own storage and JSON function behavior |
| Indexing | Generated columns/functional indexes by version | Indexed generated columns by version |

Do not dump a JSON column and assume round-trips between MySQL and MariaDB always preserve representation, object key order, duplicate keys, or performance.

### 14.2. What does JSON_VALID return?

```sql
SELECT
    JSON_VALID('{"x":1}') AS good,
    JSON_VALID('{"x":}') AS bad;
```

MariaDB returns **1** or **0** for these examples. For SQL NULL, the result is typically SQL NULL; if a column allows NULL and only has `CHECK (JSON_VALID(payload) = 1)`, remember three-valued CHECK logic and add `NOT NULL` when NULL must be disallowed.

## 15. SQL Server: ISJSON, NVARCHAR, and native JSON by version

SQL Server introduced JSON functions in **SQL Server 2016 (13.x)**. Across SQL Server 2016–2022, the standard pattern is storing JSON in `NVARCHAR(MAX)` and using **`ISJSON`** to validate syntax.

```sql
-- SQL Server 2016+.
CREATE TABLE dbo.demo_sqlserver_events (
    event_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    tenant_id INT NOT NULL,
    payload NVARCHAR(MAX) NOT NULL,
    CONSTRAINT chk_payload_json CHECK (ISJSON(payload) = 1)
);
```

### 15.1. ISJSON without a type constraint checks object/array by default

```sql
SELECT
    ISJSON(N'{"id":1}') AS object_ok,
    ISJSON(N'[1,2]') AS array_ok,
    ISJSON(N'123') AS scalar_result;
```

Without the type constraint argument, SQL Server checks for a root JSON **object or array**, so `ISJSON(N'123')` returns **0**, even though `123` is a valid top-level JSON value under RFC 8259.

SQL Server 2022 (16.x)+ supports a second parameter:

```sql
-- SQL Server 2022+
SELECT
    ISJSON(N'123', VALUE) AS number_value_ok,
    ISJSON(N'{"id":1}', OBJECT) AS object_ok,
    ISJSON(N'[1,2]', ARRAY) AS array_ok,
    ISJSON(N'"hello"', SCALAR) AS string_scalar_ok;
```

- `VALUE`: accepts any valid top-level JSON value.
- `OBJECT`: object only.
- `ARRAY`: array only.
- `SCALAR`: top-level string or number per SQL Server function definition.
- Not all Microsoft SQL services share identical support; Azure Synapse dedicated pools have limitations on the second parameter.

### 15.2. ISJSON does not check duplicate keys

```sql
SELECT ISJSON(N'{"id":1,"id":2}') AS is_syntactically_valid;
```

SQL Server's `ISJSON` does not guarantee keys within the same object are unique. To reject duplicates, use a parser or separate validation policy.

### 15.3. Reading values with JSON_VALUE and JSON_QUERY

```sql
SELECT
    JSON_VALUE(payload, '$.event_type') AS event_type,
    JSON_VALUE(payload, '$.order_id') AS order_id_text,
    JSON_QUERY(payload, '$.items') AS items_json
FROM dbo.demo_sqlserver_events;
```

- `JSON_VALUE` is for scalars and typically returns **SQL text**.
- `JSON_QUERY` is for objects/arrays.
- For missing paths or mismatched types in default mode, functions may return SQL NULL; consult the documentation for `strict/lax` and `ON ERROR` per function/version.
- For `order_id`, `TRY_CONVERT(bigint, JSON_VALUE(...))` checks convertibility to a number, **but does not prove the JSON input was a number rather than a digit string**.

### 15.4. SQL Server 2025 (17.x): native json type

According to Microsoft documentation for **SQL Server 2025 (17.x)**, SQL Server provides a **native `json` type**, storing a binary representation and supporting newer JSON capabilities depending on product/edition scope.

```sql
-- SQL Server 2025 (17.x) and environments supporting the json type.
CREATE TABLE dbo.demo_json_native (
    event_id BIGINT IDENTITY(1,1) PRIMARY KEY,
    payload JSON NOT NULL
);
```

**Notable difference:** SQL Server 2025's native `json` type currently requires the root JSON value to be an **object or array**; it does not directly accept top-level scalars `123`/`"abc"`/`true`/JSON `null` as documents of this type, even though `ISJSON(text, VALUE)` recognizes them as valid JSON values. SQL `NULL` can still be stored if the column is nullable.

Do not apply the `payload JSON` example to SQL Server 2019/2022, as those versions lack the corresponding native json type.

### 15.5. CHECK on JSON paths is not full JSON Schema

You can combine:

```sql
-- SQL Server 2016+, on NVARCHAR column:
CONSTRAINT chk_payload_json CHECK (ISJSON(payload) = 1)
```

with additional path/return-type CHECKs where supported by the version. However, `ISJSON` does not check that `items` is an array of objects with `qty > 0`.

Whether using native JSON or `NVARCHAR`, consult JSON/computed column indexing guidance for your SQL Server version. Having JSON functions does not automatically provide optimal indexing on every path.

## 16. Oracle Database: IS JSON and native JSON type

Oracle Database supports SQL/JSON on text/binary columns such as `VARCHAR2`/`CLOB`/`BLOB` and can use the **`IS JSON`** condition to enforce validity.

Example for Oracle 19c with text-based JSON storage:

```sql
CREATE TABLE demo_oracle_events (
    event_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload CLOB NOT NULL,
    CONSTRAINT chk_oracle_payload_json CHECK (payload IS JSON)
);
```

Oracle rejects syntactically invalid documents under `IS JSON`, yet **does not automatically require specific keys like `order_id`**.

### 16.1. IS JSON has version-dependent options

Oracle supports JSON check keywords such as **STRICT/LAX**, **WITH UNIQUE KEYS**, and options for root scalars depending on version.

Conceptual example:

```sql
-- Oracle: verify exact syntax against your specific Oracle version.
CHECK (payload IS JSON STRICT WITH UNIQUE KEYS)
```

The goal is **accepting only strictly valid JSON without duplicate keys**. Verify exact syntax and column types against your target Oracle release; do not transfer this syntax directly to PostgreSQL or SQL Server.

### 16.2. Oracle 21c+: native JSON data type

Starting in Oracle Database **21c**, Oracle offers a native `JSON` SQL data type when compatibility settings permit, continuing into newer releases:

```sql
-- Oracle 21c+ in environments supporting the native JSON type.
CREATE TABLE demo_oracle_json_native (
    event_id NUMBER GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    payload JSON NOT NULL
);
```

The native JSON type guarantees document well-formedness in the engine's storage format; there is no need to use CLOB solely to label JSON data. However, choosing the native type, root scalar support, advanced JSON Schema validation, and SQL/JSON features depend on **version and the `COMPATIBLE` parameter**.

### 16.3. JSON_VALUE and JSON_EXISTS

Oracle provides SQL/JSON functions to access fields:

```sql
-- Oracle, assuming payload is valid CLOB/JSON.
SELECT
    JSON_VALUE(payload, '$.event_type') AS event_type,
    JSON_VALUE(payload, '$.order_id' RETURNING NUMBER) AS order_id
FROM demo_oracle_events;
```

To check whether a path exists, use `JSON_EXISTS` according to Oracle syntax/semantics. When types mismatch or keys are missing, understand how functions handle errors (such as `ON ERROR`/`ON EMPTY` clauses); default settings may turn errors into NULL instead of enforcing strict validation.

Newer Oracle releases also provide JSON Schema validation mechanisms; **never assume every Oracle 26 feature is available on 19c**.

## 17. SQLite: TEXT, JSON functions, JSONB, and json_valid

SQLite has no dedicated server-side JSON column type equivalent to PostgreSQL `jsonb`. Under SQLite's type affinity model, JSON is typically stored as **TEXT**; newer versions can also store **JSONB as BLOB** in SQLite's internal format.

SQLite includes JSON functions (commonly referred to as JSON1), such as:

- `json_valid(X)` checks standard JSON text.
- `json_extract(X, path)` extracts a value at a path.
- `json_type(X[, path])` inspects the type at root or path.
- `json_each`/`json_tree` traverse elements.
- `json(X)` produces canonical JSON text from valid input.
- `jsonb(X)` (SQLite 3.45.0+) produces SQLite's internal JSONB.

### 17.1. Syntax constraint when storing in TEXT

```sql
-- SQLite, practice in a test database.
CREATE TABLE demo_sqlite_events (
    event_id INTEGER PRIMARY KEY,
    payload TEXT NOT NULL,
    CONSTRAINT chk_json_valid CHECK (json_valid(payload) = 1)
);
```

Inserting:

```sql
INSERT INTO demo_sqlite_events (event_id, payload)
VALUES (
    1,
    '{"event_type":"ORDER_CREATED","order_id":1001,"items":[]}'
);
```

is valid. The next statement is rejected by CHECK:

```sql
-- TEST SEPARATELY:
INSERT INTO demo_sqlite_events (event_id, payload)
VALUES (2, '{"event_type":}');
```

Because `json_valid` is used explicitly in the CHECK constraint, SQLite validates every insert and update against it.

### 17.2. Checking root object and keys without the UNKNOWN trap

In SQLite, `CHECK` constraints can also accept SQL NULL results. If a path does not exist, `json_type(payload, '$.event_type')` may return SQL NULL. Therefore, turn missing-key cases explicitly into FALSE.

One way to build the constraint using `CASE`:

```sql
CREATE TABLE demo_sqlite_checked (
    event_id INTEGER PRIMARY KEY,
    payload TEXT NOT NULL,

    CONSTRAINT chk_json_object
    CHECK (
        CASE
            WHEN json_valid(payload) = 1
            THEN COALESCE(json_type(payload) = 'object', 0)
            ELSE 0
        END
    ),

    CONSTRAINT chk_event_type
    CHECK (
        CASE
            WHEN json_valid(payload) = 1
            THEN COALESCE(
                json_type(payload, '$.event_type') = 'text',
                0
            )
            ELSE 0
        END
    )
);
```

`CASE` ensures `json_type` is only invoked when `json_valid` confirms the payload is valid. This also helps because many JSON functions raise errors on malformed text.

### 17.3. SQLite JSON5 and json_valid flags

SQLite **3.42.0+** can parse **JSON5** (an extension of standard JSON). However, `json_valid(X)` **without a second argument** still validates standard JSON text and does not treat every JSON5 document as canonical JSON.

SQLite **3.45.0+** supports a **flags** parameter for `json_valid(X, Y)`. Some values:

| Call | Meaning |
|---|---|
| `json_valid(X)` or `json_valid(X, 1)` | Validates standard JSON text |
| `json_valid(X, 2)` | Accepts JSON5 text per SQLite support |
| `json_valid(X, 4)` | Preliminary check that BLOB looks like SQLite JSONB |
| `json_valid(X, 8)` | Stricter check of SQLite JSONB internal structure |
| `json_valid(X, 6)` | Accepts JSON5 text or BLOB that looks like JSONB |

Example:

```sql
-- SQLite 3.45.0+
SELECT
    json_valid('{"a":1}') AS canonical_ok,
    json_valid('{a:1}', 2) AS json5_ok,
    json_valid('{a:1}') AS canonical_rejects_json5;
```

Logical results: **1, 1, 0** in supported environments. If the application needs **standard JSON for interchange with other systems**, keep canonical validation rather than enabling JSON5 flags and passing raw input to stricter DBMSs.

### 17.4. SQLite JSONB is not PostgreSQL jsonb

Starting from **3.45.0**, SQLite supports its own **binary JSONB stored as BLOB**. This is an internal format designed for SQLite and is **not binary-compatible** with PostgreSQL's `jsonb`.

```sql
-- SQLite 3.45.0+.
SELECT jsonb('{"a":1,"b":[2,3]}');
```

Never copy a SQLite JSONB BLOB into PostgreSQL expecting PostgreSQL to understand it, nor send raw bytes from PostgreSQL `jsonb` into SQLite as JSONB. When exchanging data across DBMSs, use standard JSON text or a well-defined protocol.

### 17.5. JSON1 and functions on malformed data

Not all SQLite JSON functions follow a "return NULL on error" policy. Many functions raise errors on invalid JSON input. Therefore, for external TEXT columns:

- Enforce `CHECK(json_valid(payload) = 1)` or validate before saving.
- Disallow SQL NULL if a document is required by using `NOT NULL`.
- If accepting JSONB, validate the BLOB source and appropriate flags.
- Never treat unchecked binary JSONB as an arbitrary storage bin.

## 18. Comparison of JSON storage and validation across DBMSs

| DBMS | Common storage type | Syntax validation | Version/policy notes |
|---|---|---|---|
| **PostgreSQL** | `json`, `jsonb` | Cast/INSERT into JSON type parses automatically; extra CHECKs | `jsonb` differs from `json` in whitespace, duplicate keys, and indexing |
| **MySQL** | Native `JSON` | JSON type rejects invalid syntax; `JSON_VALID` | `CHECK` enforced from MySQL 8.0.16+; `JSON_SCHEMA_VALID` from 8.0.17+ |
| **MariaDB** | `JSON` alias for `LONGTEXT`, or `LONGTEXT` | `JSON_VALID`, CHECK in matching schemas | Check `SHOW CREATE TABLE` due to version differences |
| **SQL Server 2016–2022** | `NVARCHAR(MAX)` | `ISJSON` combined with CHECK | No native `json` type like SQL Server 2025 |
| **SQL Server 2025** | Native `json` or `NVARCHAR` | Native `json` type / `ISJSON` | Native `json` requires root object/array per current docs |
| **Oracle 19c** | `VARCHAR2`/`CLOB`/`BLOB` | `IS JSON` CHECK | STRICT/UNIQUE KEYS per version features |
| **Oracle 21c+** | Adds native `JSON` | JSON type and/or `IS JSON` | Depends on `COMPATIBLE` and release version |
| **SQLite** | `TEXT`, SQLite JSONB BLOB from 3.45+ | `json_valid` + CHECK | JSON5 from 3.42+, `json_valid` flags from 3.45+ |

**You cannot swap SQL from one DBMS to another just because both say JSON.** Accepted root types, NULL behavior, duplicate-key normalization, JSON function return types, and indexing capabilities all differ.

## 19. Missing keys, JSON null, and query differences

Suppose we have:

```json
{
  "coupon": null,
  "note": "null",
  "items": []
}
```

Different engines return JSON path values differently, especially when converting values to SQL scalars.

| Data piece | Distinction to keep in mind |
|---|---|
| `coupon` | Key exists with **JSON null** |
| `note` | Key exists with string `"null"` |
| `missing` | Key **does not exist** |
| `items` | Key exists with empty array |
| Entire payload column SQL NULL | No SQL document |
| Root document `null` | A JSON null value, if allowed by the DBMS/column type |

PostgreSQL example:

```sql
SELECT
    '{"coupon":null}'::jsonb ? 'coupon' AS exists_coupon,
    '{}'::jsonb ? 'coupon' AS exists_missing,
    jsonb_typeof('{"coupon":null}'::jsonb -> 'coupon') AS coupon_type,
    jsonb_typeof('{}'::jsonb -> 'coupon') AS missing_type;
```

Logical results: **TRUE**, **FALSE**, `'null'`, **SQL NULL**.

With SQL Server `JSON_VALUE`, MySQL `JSON_EXTRACT/JSON_UNQUOTE`, Oracle `JSON_VALUE`, or SQLite `json_extract`, JSON null vs. missing key semantics and return types can differ. Whenever you need to distinguish **missing key** from **present key with null**, use the exact existence/type checks documented for your DBMS rather than comparing scalar results against SQL NULL.

## 20. JSON does not replace relational constraints

A JSON row containing:

```json
{"tenant_id":10,"customer_id":9999,"status":"PAID"}
```

can be syntactically and structurally valid even if `customer_id=9999` **does not exist** in the system.

If `customer_id` serves as a true FK, consider storing it as a column:

```sql
-- PostgreSQL: conceptual model, requires corresponding customers table.
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    tenant_id INTEGER NOT NULL,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    status TEXT NOT NULL,
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb
);
```

Benefits:

- Primary keys and FKs are enforced directly by the DBMS.
- Joins, counts, and aggregations over those columns get predictable query plans.
- `tenant_id` is a column usable for policies, partitioning, and indexing.
- Less stable attributes still live in `attributes`.

### 20.1. Duplicated data between columns and JSON

If `tenant_id` exists in both a column and inside JSON:

```json
{"tenant_id":20, "metadata":{"source":"web"}}
```

while the SQL column has `tenant_id = 10`, you must answer: **which source is the truth?**

Design options:

1. **Omit tenant from JSON** when tenant is already determined by the relational column.
2. Add a **CHECK/trigger/validator** ensuring both values match.
3. Treat tenant inside the payload as "partner-reported tenant," clearly separated from the service-authenticated tenant.
4. Never use a client-submitted JSON value as the authority for authorization if it can be tampered with.

Never leave two conflicting sources of data and pick arbitrarily in each API.

## 21. Use JSON builders instead of string concatenation

A dangerous pattern:

```text
json = '{"name":"' + userName + '","note":"' + note + '"}'
```

If `note` contains double quotes, backslashes, or control characters, the resulting string may be **invalid**. Worse, string concatenation inside SQL queries introduces SQL injection risk.

### 21.1. PostgreSQL jsonb_build_object

```sql
SELECT jsonb_build_object(
    'event_type', 'ORDER_CREATED',
    'order_id', 1001,
    'items', jsonb_build_array(
        jsonb_build_object('sku', 'MOUSE-01', 'qty', 2)
    ),
    'metadata', jsonb_build_object('channel', 'web')
) AS payload;
```

The DBMS formats JSON strings, numbers, arrays, objects, and escaping according to each input's type.

### 21.2. MySQL JSON_OBJECT, JSON_ARRAY

```sql
-- MySQL
SELECT JSON_OBJECT(
    'event_type', 'ORDER_CREATED',
    'order_id', 1001,
    'items', JSON_ARRAY(
        JSON_OBJECT('sku','MOUSE-01','qty',2)
    )
) AS payload;
```

Other DBMSs provide JSON builders such as `JSON_OBJECT`/`JSON_ARRAY` or `FOR JSON` depending on dialect and version. Always use JSON builder functions or trusted serializer libraries to avoid escaping bugs.

### 21.3. Distinguish JSON encoding from SQL parameterization

- **JSON encoding** ensures values are validly escaped and represented inside a JSON document.
- **SQL parameterization** ensures JSON/SQL values are sent to the DB as **parameters**, not interpreted as SQL syntax.
- **Authorization** ensures the caller is permitted to act on the target records.

All three are necessary in flows accepting user JSON; substituting one layer for another is a mistake.

## 22. Java/JDBC: sending validated and parameterized JSON

In a Java application, a sound approach is:

1. Parse JSON at the API boundary with strict configuration.
2. Validate structure against schema version and business rules.
3. Pass data to the DB via parameters, never SQL string concatenation.
4. Let the DB further enforce JSON types, constraints, FKs, and privileges.
5. Handle SQL errors properly inside transactions.

JDBC example for PostgreSQL, assuming `jsonPayload` has already passed application validation:

```java
String sql = """
    INSERT INTO events (tenant_id, event_type, payload)
    VALUES (?, ?, CAST(? AS jsonb))
    """;

try (PreparedStatement ps = connection.prepareStatement(sql)) {
    ps.setInt(1, authorizedTenantId);
    ps.setString(2, eventType);
    ps.setString(3, jsonPayload);
    ps.executeUpdate();
}
```

`CAST(? AS jsonb)` instructs PostgreSQL to parse the JSON; if the string is malformed, the statement fails. `authorizedTenantId` must come from **server-side authentication/authorization context**, never solely trusting a `tenant_id` field inside client-submitted JSON.

### 22.1. How should the API return errors?

- Invalid JSON syntax → typically return an appropriate client error response (e.g., HTTP 400).
- Missing key / wrong type → validation error (e.g., 422 depending on API conventions).
- DB FK/UNIQUE violation → appropriate business error message without exposing internal schema/SQL.
- DB timeout/deadlock/serialization error → bounded retry handling, not treated as a syntax error.
- Oversized payload → reject at gateway/parser **before** causing memory/DB pressure.

These HTTP codes are **API design guidelines**, not automatic semantics of SQL engines.

### 22.2. Do not parse and re-serialize while ignoring duplicate-key policy

If the application parser receives:

```json
{"role":"viewer","role":"admin"}
```

and silently picks one key, re-serializing erases the evidence that the input contained duplicate keys. For sensitive data, enable **strict duplicate detection** or inspect the raw payload prior to normalization. Apply this policy at the ingress gateway so downstream services see a single consistent contract.

## 23. Size limits, nesting depth, and JSON bombs

Syntactically valid data can still be resource-unsafe.

For example, an array with millions of elements:

```json
{"items":[1,1,1,1,1,1,1,1,1,1]}
```

The short snippet above only illustrates structure; a real payload can be huge or deeply nested with objects/arrays, exhausting CPU and memory during parsing, indexing, or `JSON_TABLE`.

Limits to establish:

- Maximum **byte size** of requests and documents.
- Maximum **nesting depth**.
- Maximum **array element count** and object key count.
- Maximum string length and number digit count.
- Maximum CPU/memory/time for parsing and validation.
- Maximum number of records generated from a JSON array during import.
- Write rate and number of copies/keys stored in indexes.
- Packet/LOB/protocol limits and DBMS quotas.

### 23.1. Block before the DB has to parse

A `JSON` column can reject invalid syntax, but sending a 500 MB payload to the DB just to trigger an error is an expensive design. Gateways can reject oversized bodies, services can enforce streaming/nesting limits, and the DB keeps constraints as the **final defense layer**.

### 23.2. Do not use JSON to hide secrets

If webhook payloads contain access tokens, session cookies, card numbers, or personal data, storing raw JSON can **leak sensitive information through logs, backups, table read permissions, or analytics replicas**.

Adopt clear policies:

- Store only fields actually needed.
- Redact or tokenize sensitive data.
- Restrict roles reading JSON and enable auditing.
- Encrypt at rest and in transit per environment requirements.
- Enforce retention policies and deletion rights.
- Avoid returning entire payloads when clients only need a few fields.

JSON validity **does not mean** the content is safe to store.

## 24. JSON paths, user keys, and injection risks

JSON data can be queried via paths like `$.items[0].sku`. If an application lets clients pass arbitrary paths and concatenates them into SQL, it can cause:

1. **SQL injection** if paths are interpolated unsafely as SQL literals.
2. **Path injection / data exposure** even when properly quoted, because a caller may request sensitive fields outside their scope.
3. **DoS** if paths or query expressions produce huge results or expensive evaluations.

Unsafe example:

```text
SELECT JSON_VALUE(payload, '$.' + userInput) ...
```

A safer approach is a **business field allowlist**:

```text
field "orderId"   -> path "$.order_id"
field "channel"   -> path "$.metadata.channel"
field "eventType" -> path "$.event_type"
```

Then pass values via bind parameters as supported by the DBMS and verify the role is authorized to view that field. **Proper quoting/binding is not authorization**; a valid path can still point to a secret.

## 25. Partial JSON updates and the lost update problem

An application may update only `metadata.channel`, yet you must still understand how the DBMS handles concurrent writes.

PostgreSQL offers:

```sql
-- PostgreSQL: illustrative on demo table only.
UPDATE demo_json_events
SET payload = jsonb_set(
    payload,
    '{metadata,channel}',
    '"mobile"'::jsonb,
    true
)
WHERE event_id = 1;
```

`jsonb_set` builds an updated jsonb value and reassigns the column. Logically, this is a document update; the engine still manages row versions, locks, and WAL according to its mechanics.

MySQL has `JSON_SET`, SQL Server has `JSON_MODIFY`/native JSON update mechanisms by version, Oracle has `JSON_TRANSFORM`, and SQLite has `json_set`. **Similar function names do not guarantee identical semantics for missing paths, JSON null, and return types.**

### 25.1. Write contention

Two requests read the same old document:

```text
Request A reads payload version 1
Request B reads payload version 1
A sets channel = "web"
B sets status = "PAID" on its version 1 copy
A writes entire payload version 2
B writes B's entire payload version 2
```

If B replaces the entire document based on a stale copy, A's change is overwritten. You need:

- Path-level updates on the row under appropriate transactions/locks.
- Or **optimistic locking** with `version_no`:
  `UPDATE ... WHERE id = ? AND version_no = ?`.
- Check affected row counts and retry on version mismatch.
- Define explicit merge rules instead of blindly combining incompatible JSON documents.

Simply storing JSON does not solve lost updates.

## 26. JSON documents evolving over time: migration and versioning

Storing JSON is convenient at first, but long-lived systems accumulate multiple payload versions:

```json
{"schema_version":1,"order_id":1001}
```

```json
{
  "schema_version": 2,
  "order_id": 1001,
  "items": [],
  "currency": "VND"
}
```

To prevent code reading legacy data from breaking:

1. **Publish contracts per version**.
2. Select the matching validator on ingest or read.
3. Add new fields with compatible defaults/semantics whenever possible.
4. Never change `order_id` from number to object without a migration/adapter.
5. Backfill in batches with transactions, logging, and performance monitoring.
6. If changing storage format from `json` to `jsonb`/native JSON, evaluate effects on duplicate keys, whitespace, Unicode, and large numbers.
7. Retain raw payloads when audit/signature obligations apply.
8. Define deprecation timelines for legacy fields and consumer support windows.

### 26.1. JSON backfills need explicit conditions

PostgreSQL example:

```sql
UPDATE demo_json_events
SET payload = jsonb_set(
    payload,
    '{schema_version}',
    '2'::jsonb,
    true
)
WHERE NOT (payload ? 'schema_version');
```

This example adds version 2 to documents lacking a version, **which does not prove** legacy documents actually conform to schema version 2. If version 2 requires new fields, transform and validate before tagging the version.

### 26.2. Changing CHECKs on tables with existing data

If adding a CHECK requiring a new key:

```sql
-- PostgreSQL: conceptual example.
ALTER TABLE events
ADD CONSTRAINT chk_schema_version
CHECK ((jsonb_typeof(payload -> 'schema_version') = 'number') IS TRUE);
```

the `ALTER TABLE` statement will fail if legacy rows lack the field. Profile existing rows, clean/backfill data, and run controlled migrations. PostgreSQL also supports `NOT VALID` and `VALIDATE CONSTRAINT` for many CHECK constraints to manage rollouts on large tables; however, `NOT VALID` must never be mistaken for proof that historical rows are valid.

### 26.3. Do not infer schema version from timestamps

A row written in 2025 is not automatically schema 1, nor is a row written in 2026 automatically schema 2. Rows can be imported or replayed. Always store an **explicit version**.

## 27. Performance and index selection for JSON

| Query pattern | Optimization options to consider |
|---|---|
| Filter by `tenant_id` | B-tree on tenant column |
| Exact lookup by `event_id` | PRIMARY KEY |
| PostgreSQL containment across multiple JSON keys | `jsonb` GIN index with matching operator class |
| Filter by one frequently used path | Expression / generated / computed column index |
| Daily/monthly aggregation | SQL date column with appropriate indexes/partitioning |
| Fetch top-N latest events | Composite index on tenant and `received_at` |
| Search SKU inside very large JSON arrays | Consider extracting a child table or dedicated search structure |

### 27.1. JSON indexes are not free

Every INSERT/UPDATE must maintain indexes, and indexes over entire large documents consume significant storage. If you only filter by `event_type`, an expression index can be much simpler than a GIN index across all keys.

### 27.2. Do not cast JSON text recklessly in WHERE clauses

For example:

```sql
WHERE (payload ->> 'order_id')::bigint = 1001
```

if the table contains even one document with a wrong type or oversized number, the query can fail with a cast error. Extracting `order_id` into a validated, constrained, and indexed `bigint` column is a better design if it is a primary query key.

### 27.3. Do not benchmark on 5 rows and conclude an index is useless

The optimizer may choose a sequential scan on tiny tables. Test with realistic data volumes, statistics, actual query distributions, `EXPLAIN`/execution plans, and read/write latency measurements.

## 28. Common mistakes

| Mistake | Why it is wrong | How to handle it |
|---|---|---|
| Storing JSON in TEXT without validation | Malformed syntax can enter the DB | Add CHECK with `JSON_VALID`/`ISJSON` or use native JSON |
| Assuming `JSON_VALID=1` means business-valid | Does not check required keys, types, FKs, or tenant | Use JSON Schema, constraints, and service validation |
| Treating `{"id":"1"}` as identical to `{"id":1}` | String and number are different JSON types | Define and enforce JSON types |
| Equating SQL NULL with JSON null | One is a missing SQL value, the other is a JSON literal | Check types/root and null semantics |
| Writing CHECK `jsonb_typeof(path)='array'` alone | Missing keys evaluate to UNKNOWN and pass CHECK | Use `IS TRUE`/`COALESCE` to reject missing keys |
| Assuming duplicate keys are syntax errors in all parsers | Many engines accept and normalize differently | Reject duplicate keys before storage when required |
| Relying on object key order | JSON objects are unordered key–value maps | Use arrays or explicit order fields |
| Assuming PostgreSQL `jsonb` keeps raw payload bytes | Format and keys are normalized | Store raw payload separately if needed for signatures/audit |
| Assuming MySQL JSON = MariaDB JSON | MySQL uses native type; MariaDB aliases LONGTEXT | Verify actual DBMS and schema |
| Assuming SQL Server 2019 has native JSON type | Native type belongs to SQL Server 2025+ | Use NVARCHAR + ISJSON on older versions |
| Assuming `ISJSON(N'123')` returns 1 on SQL Server 2016 | Without type arg, only root object/array passes | SQL Server 2022+ supports `ISJSON(..., VALUE)` |
| Assuming SQLite `json_valid(X)` accepts JSON5 by default | Single argument validates canonical JSON | 3.45+ uses flags if intentionally supporting JSON5 |
| Copying SQLite JSONB BLOBs to PostgreSQL | Two incompatible binary formats | Exchange standard JSON text |
| Treating JSON `timestamp` as a SQL timestamp | JSON only has strings/numbers | Parse and validate timezone and format |
| Using JSON numbers for codes with leading zeros | Leading zeros are lost or precision issues occur | Use string identifiers |
| Using JSON arrays instead of child tables with FKs | No automatic FK per element | Extract a child table or enforce business validation |
| Concatenating raw user strings into JSON/SQL | Escaping bugs and injection | Use serializers + SQL parameters |
| Enabling every GIN/path index | Heavy storage and write cost | Measure workload before choosing indexes |
| Ignoring payload size/nesting depth | Can cause DoS | Enforce limits at gateway/parser/DB |
| Storing tokens and PII in JSON metadata | Easily leaked via logs/backups/queries | Redaction, authorization, retention |
| Overwriting whole JSON from stale reads | Lost updates under concurrency | Use proper versioning/locking/path updates |
| Not versioning documents | Consumers fail across old/new schemas | Explicit `schema_version` and controlled migrations |

## 29. Practice exercises with solutions

PostgreSQL exercises assume the `demo_json_events` temporary table from section 5 has been created and still holds valid initial rows. Intentionally failing commands are **isolated tests**; do not run them sequentially inside an aborted transaction.

### Exercise 1. Identify syntactically valid JSON

Which of the following strings are valid standard JSON?

```text
A. {"a":1}
B. {'a':1}
C. {"a":true}
D. {"a":True}
E. [1,2,]
F. "hello"
G. null
```

**Answer:** **A, C, F, G**. B uses single quotes, D capitalizes the boolean, and E has a trailing comma.

### Exercise 2. Is a scalar valid JSON?

**Question:** Are `42` or `"ok"` valid JSON?

**Answer:** yes under RFC 8259, though **a specific DBMS/column type** may restrict the root to object/array, such as single-argument `ISJSON` in SQL Server or SQL Server 2025's native JSON type.

### Exercise 3. PostgreSQL json and jsonb

**Question:** If you need to preserve exact whitespace and duplicate keys from raw input, is `jsonb` appropriate?

**Answer:** no, if original representation must be preserved. `jsonb` normalizes formatting and discards duplicate keys. Consider `json` or storing raw bytes/text separately under an appropriate audit policy.

### Exercise 4. SQL NULL vs. JSON null

```sql
SELECT jsonb_typeof(NULL::jsonb), jsonb_typeof('null'::jsonb);
```

**Answer:** the first expression returns **SQL NULL**; the second returns the text `'null'`.

### Exercise 5. Enforcing a PostgreSQL root object

**Requirement:** column `payload jsonb NOT NULL` must only accept JSON objects.

**Answer:**

```sql
CHECK ((jsonb_typeof(payload) = 'object') IS TRUE)
```

This rejects arrays, scalars, and JSON null at the root.

### Exercise 6. Missing keys and CHECK UNKNOWN

**Scenario:** `CHECK (jsonb_typeof(payload->'items') = 'array')` with a payload missing the `items` key.

**Answer:** the comparison can evaluate to **UNKNOWN**, which a standard CHECK constraint allows. Use:

```sql
CHECK ((jsonb_typeof(payload -> 'items') = 'array') IS TRUE)
```

to block missing-key cases as well.

### Exercise 7. Checking number vs. string

**Question:** Do `{"order_id":1001}` and `{"order_id":"1001"}` have the same JSON type?

**Answer:** no. The first is a **number**, and the second is a **string**. `->>` returns text `'1001'` for both, so use `jsonb_typeof(payload->'order_id')` when you need to distinguish them.

### Exercise 8. PostgreSQL JSON path

**Requirement:** read `metadata.channel` from `demo_json_events` as SQL text.

**Answer:**

```sql
SELECT payload #>> '{metadata,channel}' AS channel
FROM demo_json_events;
```

### Exercise 9. Counting array elements in PostgreSQL

**Requirement:** count the number of items per event.

**Answer:**

```sql
SELECT event_id,
       jsonb_array_length(payload -> 'items') AS item_count
FROM demo_json_events;
```

This assumes a constraint guarantees `items` is always an array. Without that schema guarantee, the function can error on mistyped input.

### Exercise 10. Does MySQL validate syntax automatically?

**Question:** Does a MySQL `payload JSON NOT NULL` column accept `{"a":1,}`?

**Answer:** no, MySQL's JSON type validates syntax and rejects the malformed trailing comma.

### Exercise 11. MySQL/MariaDB JSON_VALID

**Requirement:** check if `{"x":1}` is valid JSON.

**Answer:**

```sql
SELECT JSON_VALID('{"x":1}');
```

Returns **1** for valid JSON. The function checks syntax, not whether `x` satisfies business rules.

### Exercise 12. SQL Server 2019

**Requirement:** SQL Server 2019 storing JSON text in `NVARCHAR(MAX)` and rejecting invalid syntax.

**Answer:**

```sql
CREATE TABLE dbo.documents (
    id INT PRIMARY KEY,
    payload NVARCHAR(MAX) NOT NULL,
    CONSTRAINT chk_documents_json CHECK (ISJSON(payload) = 1)
);
```

Do not use native `payload JSON` as in SQL Server 2025.

### Exercise 13. SQL Server root scalar

**Question:** why can `ISJSON(N'123')` return 0 even though 123 is a valid JSON value?

**Answer:** `ISJSON` without a second argument checks for a root object/array. SQL Server 2022+ supports `ISJSON(N'123', VALUE)` to accept any valid top-level JSON value.

### Exercise 14. MariaDB JSON alias

**Question:** Is MariaDB `JSON` the same binary type as MySQL `JSON`?

**Answer:** no. MariaDB documents `JSON` as an alias for `LONGTEXT` with an appropriate collation; inspect `SHOW CREATE TABLE` and `JSON_VALID` constraints per version.

### Exercise 15. Oracle 19c IS JSON

**Requirement:** column `payload CLOB` accepts only valid JSON.

**Answer:**

```sql
CREATE TABLE demo_docs (
    id NUMBER PRIMARY KEY,
    payload CLOB NOT NULL,
    CONSTRAINT chk_payload CHECK (payload IS JSON)
);
```

### Exercise 16. SQLite TEXT and JSON_VALID

**Requirement:** required JSON TEXT column with syntax validation.

**Answer:**

```sql
CREATE TABLE docs (
    id INTEGER PRIMARY KEY,
    payload TEXT NOT NULL CHECK (json_valid(payload) = 1)
);
```

### Exercise 17. SQLite JSON5

**Question:** on SQLite 3.45.0+, how do you validate `{x:1}` under a JSON5 policy?

**Answer:**

```sql
SELECT json_valid('{x:1}', 2);
```

Returns **1** per SQLite's JSON5 support, whereas `json_valid('{x:1}')` returns **0** because it is not standard JSON text.

### Exercise 18. SQLite JSONB vs. PostgreSQL jsonb

**Question:** can you send a SQLite 3.45 JSONB BLOB directly to a PostgreSQL `jsonb` column?

**Answer:** no. They are two different binary formats. Exchange via standard JSON text or an appropriate protocol.

### Exercise 19. Duplicate keys

**Scenario:** `{"role":"user","role":"admin"}` passes through three services with different parsers.

**Answer:** although many parsers still accept the syntax, each component may pick a different value for the duplicate key. For permission-related fields, **reject duplicate keys at the ingress gateway** and enforce one consistent policy across the entire pipeline.

### Exercise 20. CHECK or JSON Schema?

**Requirement:** each item must have a non-empty string `sku` and an integer `qty >= 1`.

**Answer:** `JSON_VALID` and root-type CHECKs are insufficient. Use a JSON Schema validator with `items.items.required`/`properties`, a properly validated trigger, or normalize into an `order_items` table. Still enforce SKU existence and tenant authorization at the relational/business layer.

### Exercise 21. Choosing a PostgreSQL JSON index

**Scenario:** frequent filtering by `tenant_id` and `payload->>'event_type'`.

**Answer:**

```sql
CREATE INDEX ix_event_type_tenant
ON demo_json_events (tenant_id, (payload ->> 'event_type'));
```

A B-tree expression index can outperform a full-document GIN index for equality queries on a fixed path, depending on workload.

### Exercise 22. Protecting tenant boundaries

**Scenario:** JSON contains `tenant_id = 20`, while the user is operating in tenant 10.

**Answer:** syntactically valid JSON must never dictate tenant authority. Use the server-authenticated/authorized tenant ID, enforce relational columns/RLS by design, and handle mismatches between column and payload.

### Exercise 23. Preventing JSON lost updates

**Scenario:** two requests read the same old document and replace the entire JSON with modified copies.

**Answer:** the earlier request's changes can be overwritten. Use transactions/locks, path updates where suitable, or `version_no` with optimistic concurrency.

### Exercise 24. Oversized payloads

**Scenario:** a client sends a 100 MB structurally valid JSON with deeply nested arrays.

**Answer:** database syntax checking alone is insufficient. Enforce limits on byte size, key count, depth, element count, and parse/validation time at the gateway/service; keep DB constraints as an additional safeguard.

## 30. Official references

The DBMS documentation below helps verify syntax, limits, and version milestones during implementation:

- **PostgreSQL — JSON Types:** https://www.postgresql.org/docs/current/datatype-json.html
- **PostgreSQL — JSON Functions and Operators:** https://www.postgresql.org/docs/current/functions-json.html
- **PostgreSQL — JSONB Indexing:** https://www.postgresql.org/docs/current/datatype-json.html#JSON-INDEXING
- **MySQL 8.4 — JSON Data Type:** https://dev.mysql.com/doc/refman/8.4/en/json.html
- **MySQL — JSON Schema Validation Functions:** https://dev.mysql.com/doc/refman/8.4/en/json-validation-functions.html
- **MariaDB — JSON Data Type:** https://mariadb.com/docs/server/reference/data-types/string-data-types/json
- **MariaDB — JSON_VALID:** https://mariadb.com/docs/server/reference/sql-functions/special-functions/json-functions/json_valid
- **SQL Server — Work with JSON Data:** https://learn.microsoft.com/en-us/sql/relational-databases/json/json-data-sql-server
- **SQL Server — ISJSON:** https://learn.microsoft.com/en-us/sql/t-sql/functions/isjson-transact-sql
- **SQL Server 2025 — JSON Data Type:** https://learn.microsoft.com/en-us/sql/t-sql/data-types/json-data-type
- **Oracle — IS JSON condition:** https://docs.oracle.com/en/database/oracle/oracle-database/21/adjsn/conditions-is-json-and-is-not-json.html
- **Oracle — JSON Data Types and Storage:** https://docs.oracle.com/en/database/oracle/oracle-database/21/adjsn/json-data-types.html
- **SQLite — JSON Functions and Operators:** https://www.sqlite.org/json1.html
- **JSON Schema:** https://json-schema.org/learn/getting-started-step-by-step

**Note:** MySQL/MariaDB, SQL Server 2016/2022/2025, Oracle 19c/21c+, and SQLite 3.42/3.45 differ in their JSON capabilities. Never copy a newer-version example onto an older server without verifying documentation and configuration.

## Conclusion

**Successfully storing JSON does not mean the data is valid for the application.** A reliable system needs at least three defense layers:

1. **Syntactic validity:** use JSON/JSONB types or `JSON_VALID`, `ISJSON`, `IS JSON`, `json_valid` for your DBMS to reject malformed text.
2. **Structural validity:** enforce root type, keys, JSON types, value domains, and arrays per contract; use CHECKs, JSON Schema validators, triggers, or relational modeling as appropriate.
3. **Business and security validity:** tenant authorization, foreign keys, deduplication, payload limits, transactions, auditing, and sensitive data governance.

PostgreSQL distinguishes `json` and `jsonb`; MySQL has a native JSON type; MariaDB uses a LONGTEXT alias; SQL Server before 2025 typically uses NVARCHAR with ISJSON while SQL Server 2025 introduces native `json`; Oracle provides `IS JSON` and native JSON in newer releases; SQLite provides JSON functions over TEXT and internal JSONB from 3.45. Each engine has **different storage mechanics, SQL NULL returns, duplicate-key handling, and query optimization strategies**.

When designing schemas, keep **identifier keys, tenant IDs, relationships, and critical filter fields** in SQL columns when they require durable constraints and indexes; use JSON for flexible data. Always establish unified policies for **duplicate keys, JSON null, number/Unicode normalization, `schema_version`, and resource limits** to avoid the trap of "valid JSON, wrong data."
