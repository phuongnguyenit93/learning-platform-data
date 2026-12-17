# JSON and Semi-Structured Data in Relational DBMSs

In real applications, not every record shares the exact same set of attributes. A book needs an author, page count, and language; a smartphone needs RAM, storage capacity, and warranty period. Putting every possible attribute into one table with dozens of columns leaves most cells empty. Creating a separate table per product type forces the app to manage many schemas. **JSON** offers an option for storing flexible-structure attributes inside a **relational database management system (RDBMS)** alongside standard relational columns.

This lesson belongs to the **Data Types** chapter of **DATABASE_FUNDAMENTALS**. It focuses on understanding JSON and semi-structured data; deciding when to use a JSON column vs. typed relational columns/tables; and how to query, validate, update, index, and operate on them. These choices connect directly to keys, integrity constraints, normalization, SQL, transactions, concurrency, and preparing data for analytical warehouses.

**Example scope:** SQL examples use **PostgreSQL**, primarily the `jsonb` type. Operators and features like `->`, `->>`, `@>`, `jsonb_set`, and GIN indexes **are not universal SQL syntax across all RDBMSs**. Check version-specific capabilities when using MySQL, SQL Server, SQLite, or other systems.

## 1. What Are Structured and Semi-Structured Data?

**Structured data** has explicitly declared fields and types in a schema, such as `customers(customer_id, email, created_at)`. The RDBMS enforces `NOT NULL`, `UNIQUE`, `CHECK`, and `FOREIGN KEY` constraints to guard values and relationships.

**Semi-structured data** still has machine-readable organization—nested objects, key–value pairs, and arrays—without requiring every record to hold the exact same set of fields. JSON, XML, and many event payloads are common examples. "Semi-structured" **does not mean "no rules"**: applications still need to define critical fields, expected types, and handling for missing keys.

A book and an electronic device can be represented in JSON as:

```json
{
  "author": "Nguyễn Hà",
  "pages": 320,
  "languages": ["vi", "en"],
  "dimensions": {
    "width_cm": 14,
    "height_cm": 21
  },
  "available": true,
  "isbn": null
}
```

```json
{
  "brand": "MinhTech",
  "warranty_months": 24,
  "colors": ["black", "silver"],
  "specs": {
    "ram_gb": 8,
    "storage_gb": 256
  },
  "available": true
}
```

Both share keys like `available` while differing in category-specific properties. JSON fits these attribute groups **when they are not the backbone of business identity and relational links**.

### 1.1. What Value Types Does JSON Have?

| JSON Type | Example | Notes When Stored in an RDBMS |
| --- | --- | --- |
| Object | `{"author":"Nguyễn Hà"}` | Key–value collection; keys are strings |
| Array | `["vi","en"]` | Ordered elements; elements may differ in type |
| String | `"24"` | Distinct from number `24`, even if displayed similarly |
| Number | `24`, `12.5` | Carries no measurement or currency unit |
| Boolean | `true`, `false` | Distinct from `"true"` or `1` |
| Null | `null` | A JSON value inside a key, distinct from SQL `NULL` |

JSON has no native SQL types such as `DATE`, `TIMESTAMP WITH TIME ZONE`, `DECIMAL(12,2)`, or `UUID`. These are encoded as strings or numbers under **application conventions** and must be validated on read or cast to typed columns.

Example:

```json
{
  "sold_at": "2026-12-15T09:30:00Z",
  "price_vnd": 150000,
  "discount_rate": 0.15
}
```

`sold_at` looks like an ISO 8601 timestamp, yet a generic JSON parser sees a **string**. The RDBMS validates temporal correctness only if the app casts or validates it explicitly.

## 2. Combining Relational Tables with JSON Columns

An RDBMS does not force an all-or-nothing choice between rigid tables **or** JSON documents. Hybrid designs often work best:

- **Relational columns** for identifiers, foreign keys, frequently filtered attributes, classifications, and values needing strong typing/constraints.
- **JSON columns** for category-specific specs, nested payloads, and fast-evolving attributes rarely used as relational keys.
- **Separate tables** for entities with independent lifecycles, many related records, foreign keys, transactions, aggregations, or complex constraints.

Conceptual diagram:

```mermaid
flowchart TD
    A["products: base relational table"] --> K["product_id, sku<br/>keys and identifiers"]
    A --> C["category, price_vnd<br/>typed & constrained columns"]
    A --> J["attributes JSONB<br/>category-specific properties"]
    J --> B["Books: author, pages, languages"]
    J --> D["Devices: brand, specs, warranty_months"]
    A --> O["order_items (separate table)<br/>FK to product_id"]
```

**Never stuff `order_items` into a JSON array inside each product** if the app needs order counts, revenue sums, product references, concurrency, and foreign-key integrity. Conversely, `dimensions.width_cm` or `colors` work fine in JSON when querying and typing needs are modest.

### 2.1. Sample Relational Schema with JSONB

In PostgreSQL:

```sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    sku        TEXT NOT NULL UNIQUE,
    category   TEXT NOT NULL
               CHECK (category IN ('book', 'device')),
    price_vnd  NUMERIC(12, 0) NOT NULL
               CHECK (price_vnd >= 0),
    attributes JSONB NOT NULL DEFAULT '{}'::jsonb,

    -- JSON column must hold an object at top level.
    CONSTRAINT chk_attributes_object
        CHECK (jsonb_typeof(attributes) = 'object'),

    -- Books must have a string author.
    CONSTRAINT chk_book_author
        CHECK (
            category <> 'book'
            OR (
                attributes ? 'author'
                AND jsonb_typeof(attributes -> 'author') = 'string'
            )
        )
);
```

This table keeps a **primary key** and a **unique key** independent of JSON content. `price_vnd` uses `NUMERIC` for reliable formatting, validation, and math. `category` lives in a relational column because queries filter, group, and branch rules on it frequently.

`jsonb_typeof(attributes) = 'object'` prevents storing `[]`, `"abc"`, or `null` at the root. PostgreSQL allows any valid JSON root value (arrays, strings, numbers, booleans, null); here the application deliberately requires an **object**. The author check illustrates **partial schema enforcement**; keys like `pages` or `warranty_months` still need their own rules if business-critical.

### 2.2. Runnable Sample Data

```sql
INSERT INTO products (
    product_id, sku, category, price_vnd, attributes
) VALUES
(
    101, 'BOOK-101', 'book', 150000,
    '{
       "author": "Nguyễn Hà",
       "pages": 320,
       "languages": ["vi", "en"],
       "dimensions": {"width_cm": 14, "height_cm": 21},
       "available": true,
       "isbn": null
     }'::jsonb
),
(
    102, 'BOOK-102', 'book', 90000,
    '{
       "author": "Trần Minh",
       "pages": 180,
       "languages": ["vi"],
       "available": false
     }'::jsonb
),
(
    201, 'DEVICE-201', 'device', 2900000,
    '{
       "brand": "MinhTech",
       "warranty_months": 24,
       "colors": ["black", "silver"],
       "specs": {"ram_gb": 8, "storage_gb": 256},
       "available": true
     }'::jsonb
);
```

Three rows live **in the same base table**, avoiding `author`, `ram_gb`, or `colors` columns across all products while keeping shared relational invariants intact.

In real apps, use **parameterized queries** and your driver's JSON serializer. Literal JSON strings here keep the tutorial runnable standalone.

## 3. How Do `json` and `jsonb` Differ in PostgreSQL?

PostgreSQL offers both types. Both validate incoming JSON syntax, yet store and process it differently.

| Characteristic | `json` | `jsonb` |
| --- | --- | --- |
| Storage form | Validated raw JSON input text | Decomposed binary JSON representation |
| Preserves whitespace / original key order | Generally preserves input text verbatim | Does not preserve key order or original whitespace |
| Duplicate keys in an object | Retains duplicate keys from input text | Keeps only the last value for duplicate keys |
| Querying & indexing | Provides read/processing functions, but different operators/indexing | Supports rich JSONB operators and indexing, usually better for searching |
| When to consider | When exact original JSON text formatting must be preserved | Standard choice when querying, filtering, and indexing JSON contents |

Example:

```sql
SELECT
    '{"x": 1, "x": 2}'::json  AS json_text,
    '{"x": 1, "x": 2}'::jsonb AS jsonb_value;
```

In `jsonb`, key `x` retains only its last value, `2`. Object key order **should never carry business meaning**, even if tools render keys deterministically. If verifying cryptographic signatures over raw JSON text or preserving input bytes is required, store the raw payload separately; `jsonb` does not retain exact original text formatting.

**Note:** this distinction is PostgreSQL-specific. MySQL's `JSON` type has its own storage and functions; SQLite offers JSON functions whose storage depends on version/usage; SQL Server offers JSON functions varying by release. Cross-product JSON support **is not uniform in syntax, indexing, or partial-update behavior**.

## 4. Reading JSON Attributes with SQL

Key PostgreSQL operators and functions:

| Operator / Function | Purpose | Example |
| --- | --- | --- |
| `->` | Extract field/element as JSON/JSONB | `attributes -> 'author'` |
| `->>` | Extract field/element as **SQL text** | `attributes ->> 'author'` |
| `#>` | Extract nested path as JSONB | `attributes #> '{specs,ram_gb}'` |
| `#>>` | Extract nested path as SQL text | `attributes #>> '{specs,ram_gb}'` |
| `?` | Check existence of a **top-level object key** | `attributes ? 'author'` |
| `@>` | Check whether left JSONB contains right structure/values | `attributes @> '{"available":true}'::jsonb` |
| `jsonb_array_elements_text` | Expand a JSONB array into text rows | See `LATERAL` example below |

### 4.1. Selecting Dynamic Fields as Columns

```sql
SELECT
    sku,
    attributes ->> 'author' AS author,
    attributes ->> 'pages' AS pages_text
FROM products
WHERE category = 'book'
ORDER BY sku;
```

Results on sample data:

| sku | author | pages_text |
| --- | --- | --- |
| BOOK-101 | Nguyễn Hà | 320 |
| BOOK-102 | Trần Minh | 180 |

Even though `pages` is a JSON **number**, `->>` returns **text**. For numeric comparisons, cast safely according to your data schema:

```sql
SELECT sku, (attributes ->> 'pages')::INTEGER AS pages
FROM products
WHERE category = 'book'
  AND (attributes ->> 'pages')::INTEGER >= 300;
```

Result: `BOOK-101` with 320 pages. **Critical assumption:** book records here already have valid integer `pages`. If a row held `{"pages":"three hundred"}` or an out-of-range number, the cast fails. Never assume a `JSONB` column validates internal field types on its own.

### 4.2. Filtering by JSONB Structure

```sql
SELECT sku
FROM products
WHERE attributes @> '{"available": true}'::jsonb
ORDER BY sku;
```

Result: `BOOK-101` and `DEVICE-201`. `@>` checks whether the JSONB object contains the matching key–value pair `available: true`. This **differs** from merely checking key existence: `BOOK-102` has the `available` key, yet its value is `false`.

Filtering array attributes on books:

```sql
SELECT sku
FROM products
WHERE category = 'book'
  AND attributes @> '{"languages": ["en"]}'::jsonb;
```

Result: `BOOK-101`. JSONB array containment with `@>` follows specific containment rules; do not assume order or exact full-array equality is required. Match the operator to your query semantics.

### 4.3. Reading Nested Paths

```sql
SELECT
    sku,
    attributes #>> '{specs,ram_gb}' AS ram_gb_text
FROM products
WHERE category = 'device';
```

Result: `DEVICE-201` with `ram_gb_text = '8'`. Because `#>>` returns text, cast before numeric use according to validated rules.

Alternative nested syntax:

```sql
SELECT
    sku,
    attributes -> 'specs' ->> 'storage_gb' AS storage_gb_text
FROM products
WHERE category = 'device';
```

Returns `256` as text.

### 4.4. Expanding Arrays into Rows

To search or aggregate supported languages across books, unnest the array into rows:

```sql
SELECT p.sku, lang.language
FROM products AS p
CROSS JOIN LATERAL
     jsonb_array_elements_text(p.attributes -> 'languages')
     AS lang(language)
WHERE p.category = 'book'
ORDER BY p.sku, lang.language;
```

Result:

| sku | language |
| --- | --- |
| BOOK-101 | en |
| BOOK-101 | vi |
| BOOK-102 | vi |

`LATERAL` lets the right-hand function reference row `p` from the left. `jsonb_array_elements_text` requires an actual JSON array; if an attribute has another JSON type, the query fails. For untrusted structures, guard type/shape first. When arrays grow large or elements need complex relationships, a **child table with separate rows** usually fits better.

## 5. Missing Keys, JSON `null`, and SQL `NULL`

This is the single most important distinction when querying semi-structured data in SQL.

Compare two objects:

```json
{"isbn": null}
```

```json
{}
```

In the first, key `isbn` **exists** with value **JSON null**. In the second, key `isbn` **is missing**. When querying, SQL also has SQL `NULL` for absent/unknown values, yielding three distinct states.

### 5.1. Demonstrating with PostgreSQL Operators

```sql
WITH examples(label, doc) AS (
    VALUES
        ('json_null', '{"isbn": null}'::jsonb),
        ('missing',   '{}'::jsonb),
        ('string',    '{"isbn": "9780000000001"}'::jsonb)
)
SELECT
    label,
    doc ? 'isbn' AS has_isbn,
    jsonb_typeof(doc -> 'isbn') AS json_value_type,
    doc ->> 'isbn' AS isbn_as_text
FROM examples
ORDER BY label;
```

Interpreting results:

| label | has_isbn | json_value_type | isbn_as_text |
| --- | --- | --- | --- |
| json_null | true | `null` (JSON type name text) | SQL `NULL` |
| missing | false | SQL `NULL` | SQL `NULL` |
| string | true | `string` | `9780000000001` |

`doc -> 'isbn'` returns **JSONB null** when the key is present with JSON `null`, whereas a missing key returns **SQL NULL**. Both may look like "null" in UI tools, yet key-presence and type functions treat them differently.

Verify directly:

```sql
SELECT
    ('{"isbn":null}'::jsonb -> 'isbn') IS NULL AS json_null_is_sql_null,
    ('{}'::jsonb -> 'isbn') IS NULL AS missing_is_sql_null;
```

Results: `false` then `true`. With `->>`, both JSON null and missing keys collapse into SQL `NULL`, so distinguishing them requires `?` or checking `jsonb_typeof` first.

### 5.2. `NULL` Alters Conditional Expressions

In SQL, `NULL = 'x'` and `NULL <> 'x'` evaluate to `UNKNOWN`, not `TRUE`. Extracting JSON fields with `->>` and comparing directly can silently drop rows with missing fields—either intended or a subtle bug depending on business rules.

If you need three buckets—"has real ISBN", "key present with null", "key missing"—check key existence and JSON type rather than collapsing states with `COALESCE` into an empty string.

### 5.3. Type Normalization and Defaults

`{"pages":320}` and `{"pages":"320"}` have different JSON types. When external sources send mixed types, SQL numeric comparisons require cleaning and casting. A far better strategy for critical data is **validating on write**:

- Accept `pages` only as a positive integer in APIs/apps or constraints.
- Write consistent booleans `true/false` instead of mixing `"true"`/`"false"` and `1/0`.
- Enforce unambiguous timestamp/timezone conventions inside JSON.
- Distinguish **omitted field**, **explicit `null` to clear a value**, and **default value** in update APIs.

There is no universal rule that every missing key must become JSON null. That is a business contract decision and should be documented.

## 6. Partially Updating JSONB Data

Storing JSON does not forfeit SQL transactions. PostgreSQL updates `jsonb` via `UPDATE` atomically within the same transaction as relational columns.

### 6.1. Updating a Path with `jsonb_set`

Temporarily mark `BOOK-101` unavailable:

```sql
BEGIN;

UPDATE products
SET attributes = jsonb_set(
    attributes,
    '{available}',
    'false'::jsonb,
    true
)
WHERE sku = 'BOOK-101';

SELECT sku, attributes -> 'available' AS available_json
FROM products
WHERE sku = 'BOOK-101';

ROLLBACK;
```

Inside the transaction, the read sees JSON boolean `false`. `ROLLBACK` reverts the update, keeping sample data clean for remaining exercises. The fourth argument `true` requests creating the target key if possible; if an intermediate object along the path is missing, check function behavior rather than assuming entire nested trees are auto-created.

Updating an existing nested attribute:

```sql
BEGIN;

UPDATE products
SET attributes = jsonb_set(
    attributes,
    '{specs,ram_gb}',
    '16'::jsonb,
    false
)
WHERE sku = 'DEVICE-201';

SELECT sku, attributes #>> '{specs,ram_gb}' AS ram_gb_text
FROM products
WHERE sku = 'DEVICE-201';

ROLLBACK;
```

Here `false` as the last argument disables creating new target keys. Because `specs.ram_gb` exists in sample data, its logical value updates from 8 to 16 inside the transaction.

### 6.2. Adding and Removing Top-Level Attributes

```sql
BEGIN;

-- Add a top-level attribute.
UPDATE products
SET attributes = attributes || '{"edition": 2}'::jsonb
WHERE sku = 'BOOK-101';

-- Remove a top-level attribute by key name.
UPDATE products
SET attributes = attributes - 'edition'
WHERE sku = 'BOOK-101';

ROLLBACK;
```

The `||` operator on two objects performs **shallow top-level merging**, not recursive deep merging of nested objects. On key collisions, the right-hand value overwrites the left. Never treat `||` as a deep merge without checking structure.

### 6.3. Effects of Concurrent Transactions

Suppose two users simultaneously edit two attributes on the same product. If both clients **fetch the full JSON, modify it in memory, and write back the entire JSON blob**, the second writer overwrites the first's change (*application-level lost update*).

Executing `UPDATE ... SET attributes = jsonb_set(attributes, ...)` inside the DBMS updates against the current row version under DBMS locking/concurrency rules, avoiding full-blob overwrites from stale client reads. Still, **never assume multi-step business invariants are automatically safe**: choose appropriate transaction isolation, locking, version checks, or retry logic.

For **inventory, balances, payment statuses**, or strict concurrency invariants, move those fields into typed columns and conditional updates:

```sql
-- Illustrates a separate relational inventory table.
-- Decrements only when enough stock remains and checks RETURNING rows.
UPDATE inventory
SET stock_qty = stock_qty - 1
WHERE product_id = 101 AND stock_qty >= 1
RETURNING product_id, stock_qty;
```

This snippet assumes an `inventory` table exists in your business schema; it **cannot run standalone on the example `products` table**. The lesson is to express critical invariants with explicit types, constraints, and transactions rather than hiding everything in JSON for "flexibility."

## 7. Constraints and Data Integrity with JSON

Putting JSON in a relational column **does not disable DBMS type checks or constraints**, yet out-of-the-box validation usually only ensures valid JSON syntax. Internal structure rules still need explicit design.

### 7.1. Validating Root Shape

We used:

```sql
CHECK (jsonb_typeof(attributes) = 'object')
```

This blocks top-level arrays or scalars. Still, `{"pages": "unknown"}` remains a valid JSON object. Add business-specific checks as needed.

### 7.2. Constraints by Product Category

Example requiring books to have a string author (included in `products` above):

```sql
CONSTRAINT chk_book_author
CHECK (
    category <> 'book'
    OR (
        attributes ? 'author'
        AND jsonb_typeof(attributes -> 'author') = 'string'
    )
)
```

In PostgreSQL, a `CHECK` evaluating to `TRUE` or `NULL` passes; pairing `attributes ? 'author'` ensures missing keys do not slip through. Validating positive integers or ISBN patterns purely inside JSON constraints gets harder; define explicit rule boundaries.

### 7.3. When Should an Attribute Be Extracted from JSON?

If `sku` must be unique, make it a `UNIQUE` column. If `supplier_id` references a suppliers table, make it a `supplier_id` column with a **FOREIGN KEY**. If `price_vnd` needs comparisons, rounding, sums, and non-negativity checks, a typed `NUMERIC` column is clear.

Expression indexes or *generated columns* can surface a JSON field relationally, yet **do not automatically replicate every foreign key or schema guarantee**. For strict referential integrity and tight schemas, evaluate real relational columns or tables.

| Question | Favors Relational Columns/Tables | Favors JSON |
| --- | --- | --- |
| Appears on almost every row? | Yes, and is a core attribute | Possible if structure still varies heavily |
| Needs `NOT NULL`, `UNIQUE`, FK, arithmetic checks? | Usually much easier | Requires custom constraints/validation |
| Needs frequent JOINs and aggregations? | Usually better suited | Path extraction and casting add complexity |
| Applies only to a few record subtypes? | Can use subtype tables | Reduces initial schema sprawl |
| Small nested object or array read with parent? | Can split tables if queried element-by-element | Often convenient |
| Elements have independent lifecycles/transactions? | Consider child tables | Avoid embedding large mutable lists |

**Normalization** in the relational model prevents update anomalies. JSON can invite **intentional denormalization**; remember that duplicated info inside JSON still needs synchronization policies. Avoid copying customer contact details into thousands of order JSON blobs if the app expects live, consistent customer data.

## 8. Indexing and Query Performance on JSONB

A JSON column can hold rich data, yet searching inside it does not automatically perform like primary-key lookups. In PostgreSQL, two main indexing tools apply: **GIN indexes on JSONB** and **expression indexes on specific paths**.

### 8.1. GIN Indexes for Containment Queries

```sql
CREATE INDEX idx_products_attributes_gin
ON products USING GIN (attributes);

EXPLAIN
SELECT sku
FROM products
WHERE attributes @> '{"available": true}'::jsonb;
```

GIN accelerates supported JSONB operators, including `@>` depending on the operator class. PostgreSQL's default JSONB GIN operator class and `jsonb_path_ops` trade off index size against supported operators—for instance, key-existence `?` queries are not supported identically by every operator class.

**Never assume a query will always use GIN**: on our three-row sample, the planner rightly picks a sequential scan as cheaper. `EXPLAIN` shows the planned strategy; `EXPLAIN (ANALYZE, BUFFERS)` shows actual execution in test environments.

### 8.2. Expression Indexes for Hot Fields

If the system continually filters books by page count, index the typed **expression**:

```sql
CREATE INDEX idx_products_book_pages
ON products (((attributes ->> 'pages')::INTEGER))
WHERE category = 'book';

EXPLAIN
SELECT sku
FROM products
WHERE category = 'book'
  AND (attributes ->> 'pages')::INTEGER >= 300;
```

This assumes **every `category='book'` row has `pages` castable to `INTEGER`**. If any row contains non-numeric text or overflows `INTEGER`, index creation, updates, or queries can fail. Consequently, if a field is queried heavily enough to warrant an expression index, also consider **promoting it to a constrained `INTEGER` column**.

### 8.3. Costs of Indexing and Large JSON Payloads

| Issue | Impact | Mitigation |
| --- | --- | --- |
| JSONB holds many attributes | Reading/sending whole large objects costs I/O, RAM, network | Project needed columns/paths; paginate/limit results |
| GIN on large documents | Extra storage and write/update overhead | Pick operators and operator classes matching real queries |
| Frequent updates on wide rows | MVCC creates new row versions; increases contention | Benchmark writes; split hot mutable attributes |
| Casting in filter predicates | Fails on inconsistent types; burns CPU without index | Enforce schema; use expression indexes or typed columns |
| Filtering arbitrary nested arrays | May expand and scan many elements | Redesign access structure, child tables, or search engine |
| JSON queries on tiny datasets | Fast even without indexes | Benchmark at scale using statistics and real plans |

Applications with millions of JSON rows should analyze **access patterns and selectivity** before adding indexes. Indexes cannot rescue a poor data layout.

## 9. JSON Does Not Turn an RDBMS into a Document Database

An RDBMS with JSON columns retains core relational capabilities: **tables, keys, JOINs, transactions, SQL, access control, and engine backup/restore**. Having a JSON column does not turn the entire system into a document database.

Principled comparison:

| Aspect | RDBMS + JSON | Document Database |
| --- | --- | --- |
| Primary model | Relational tables; JSON is one column type | Documents are the primary storage unit |
| Data relationships | JOINs, FKs on relational columns, DBMS transactions | Embedding/referencing and transactions vary by product |
| Attribute flexibility | Inside JSON columns; core fields can stay strictly typed | Documents vary freely; optional schema validation available |
| Querying | SQL plus engine JSON operators/functions | Engine-specific query language/API |
| Indexing | B-tree/GIN/expression and engine-supported indexes | Field/document indexes per product capabilities |
| Trade-off | Strong relational integrity plus flexible tail attributes | Document layout aligns naturally with whole-document reads/writes |

Neither "JSON is always faster than JOINs" nor "document DBs lack transactions" is universally true. Choose technology from **data shapes, access patterns, consistency guarantees, and operational costs**.

## 10. Choosing JSON vs. Normalization: Three Practical Scenarios

### 10.1. Category-Dependent Product Specs

`products.attributes` fits `dimensions`, `colors`, and `languages` well when the UI loads the whole spec block and items do not need independent transactions.

If `warranty_months` becomes a universal filter across devices requiring strict checks across workflows, promote it to a **typed column** on a device table or a dedicated `device_details` table referencing `products`. Base the move on row counts, query plans, update frequency, constraints, and complexity budget.

### 10.2. Version-Evolving Event Payloads

An event log table might look like:

```sql
CREATE TABLE business_events (
    event_id     BIGINT PRIMARY KEY,
    event_type   TEXT NOT NULL,
    occurred_at  TIMESTAMPTZ NOT NULL,
    schema_ver   INTEGER NOT NULL CHECK (schema_ver > 0),
    payload      JSONB NOT NULL
                 CHECK (jsonb_typeof(payload) = 'object')
);
```

`event_id`, `event_type`, `occurred_at`, and `schema_ver` sit in relational columns for identity, routing, filtering, and lifecycle management. `payload` differs between `order_created` and `product_updated`. `schema_ver` tells consumers or pipelines which **schema version** decodes `payload`; the column itself does not validate JSON contents.

When loading events into a data warehouse, pipelines must define rules per version, standardize types, handle missing keys, deduplicate, and manage late arrivals. JSON simplifies ingestion yet **does not eliminate schema management for analytics**.

### 10.3. Order Lines and Inventory

Multi-item orders must track quantities, purchase-time unit prices, product foreign keys, and line totals. Storing all line items inside one JSON array makes referential integrity and row-level updates awkward.

For transactional retail systems, `orders` and `order_items` tables with `FOREIGN KEY`, `CHECK (quantity > 0)`, and transactions remain clear and reliable. Meanwhile, a **delivery address snapshot** or **rarely changing metadata** in `orders.metadata` works well in JSON with proper versioning and PII protection.

This exemplifies **hybrid modeling**: relational tables for core business facts, JSON for variable entity context.

## 11. Schema Evolution and JSON Data Quality

JSON makes adding new fields easier by avoiding immediate `ALTER TABLE` statements. In exchange, the JSON schema lives across API contracts, application code, validators, and historical records.

Suppose v1 saved `{"warranty_months":24}` while v2 changed to `{"warranty":{"months":24,"provider":"A"}}`. Without a migration plan, queries reading the old key silently return SQL `NULL` without raising errors.

### 11.1. Safe Evolution Workflow

1. **Define schema & versioning rules:** required keys, allowed types and units, meaning of missing/null keys.
2. **Add backward-compatible readers:** during transition, code reads both old and new shapes if needed.
3. **Controlled backfill:** update legacy rows in batches, tracking row counts and errors with pause/resume controls.
4. **Switch write paths:** apps write the new structure; keep any dual-shape period brief to avoid conflicting truths.
5. **Monitor and retire legacy shapes:** track missing keys, wrong types, query errors; drop legacy support only once data and clients migrate.
6. **Verify results:** compare counts, totals, and sample records before/after to catch drift.

### 11.2. Sources of Schema Validation

- **API/application layer:** JSON Schema or validators checking keys, types, ranges, required fields, and array shapes. This is an architectural choice, not automatic in every RDBMS.
- **DBMS:** `jsonb` validates JSON syntax, `CHECK` enforces targeted rules, relational columns guard core keys and constraints.
- **Data/ETL layer:** checks types, flags unknown keys, handles schema versions, and reconciles warehouse loads.

**Schema validation needs a clear owner**: if Service A validates one rule and Service B writes directly to the DB under another, data drifts. Protect critical invariants at write boundaries and via DBMS constraints where feasible.

## 12. Security, Transactions, and Operating JSON Columns

### 12.1. Parameterized Queries

Never build SQL by concatenating user-supplied JSON strings:

```text
AVOID:
sql = "INSERT ... VALUES ('" + user_json + "')"
```

Use prepared statements and driver parameter binding. Conceptual PostgreSQL placeholder form:

```sql
INSERT INTO business_events (
    event_id, event_type, occurred_at, schema_ver, payload
)
VALUES ($1, $2, $3, $4, $5::jsonb);
```

`$1` through `$5` are driver-bound parameters, never manual string concatenation. Use proper JSON encoders and handle parse/validation errors. Parameterized queries prevent SQL injection, yet **do not ensure JSON payloads are business-valid**.

### 12.2. Authorization and Sensitive Data

If a single JSON blob packs addresses, emails, secret tokens, and user PII, a routine `SELECT attributes` or payload log can accidentally leak sensitive fields. Enforce access control, scrub sensitive fields from logs, encrypt where needed, apply retention limits, and whitelist fields returned by APIs.

Large JSON blobs also complicate **field-level access control** depending on DBMS and architecture. For sensitive attributes with differing access policies, split columns/tables, use views, or enforce strict data-access layers.

### 12.3. Backups, Replication, and Monitoring

JSON lives inside the DBMS and impacts backups, replication, transaction logs, vacuum/compaction, and recovery. Updating large `jsonb` values can amplify write I/O, WAL/logs, and index churn. Benchmark real workloads—never assume updating one JSON key only writes a few bytes to disk.

Monitor JSON payload sizes, query latencies, rows scanned, GIN size and write overhead, log/backup growth, cast errors, and schema-validation failure rates. Inspect `EXPLAIN` plans and DBMS telemetry rather than guessing.

## 13. Common Misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Having a JSON column means the DBMS is schemaless." | Tables still have schemas and constraints; JSON shapes still need contracts/validation across layers. |
| "JSON numbers and numeric strings are interchangeable." | `320` differs from `"320"`; `->>` returns text, requiring validation/casting for math. |
| "Missing keys and JSON null behave identically in every query." | `->` and `?` distinguish them; `->>` collapses both to SQL `NULL`. |
| "Valid JSON means valid business data." | Valid JSON only checks syntax; it does not check prices, units, foreign refs, or required keys. |
| "`jsonb` preserves key order and input formatting." | PostgreSQL `jsonb` stores decomposed binary; key order, whitespace, and duplicate keys are not preserved. |
| "`->>` returns the original JSON type." | `->>` returns SQL text; cast explicitly after validating before math. |
| "GIN indexes on JSONB make schema design unnecessary." | GIN has write/space costs and limits; typed columns remain better for core keys and constraints. |
| "`UPDATE jsonb_set` only touches a few bytes so it's always cheap." | Physical cost depends on MVCC, row storage, indexes, and document size. |
| "Packing everything into one JSON avoids JOINs and is always faster." | Can worsen update contention, lose constraints, and inflate query I/O. |
| "RDBMS + JSON is identical to a document DB." | RDBMSs organize around tables, keys, and transactions; document DBs have distinct models and tradeoffs. |
| "Changing JSON structure requires no migration." | You may skip `ALTER TABLE`, yet readers, writers, legacy records, validators, and analytics still must adapt. |
| "Views/reports over JSON always reflect real-time state cleanly." | Depends on source data, snapshots, transaction isolation, replication, and refresh lag. |

## 14. Hands-On Practice: Designing and Querying a Product Catalog

Run Section 2 to create the three sample rows in PostgreSQL, then try these exercises.

### Exercise 1 — Identify Data Types

Given this object:

```json
{
  "weight_kg": 1.25,
  "weight_text": "1.25",
  "tags": ["fragile", "new"],
  "on_sale": false,
  "discount": null
}
```

Classify each value by JSON type and explain: why should `weight_text * 2` not run without validation/casting? Does `discount` differ from a missing key?

### Exercise 2 — Query Both Books

Write SQL returning `sku`, author, and page count as an integer for all books, ordered by `sku`.

Hint:

```sql
SELECT
    sku,
    attributes ->> 'author' AS author,
    (attributes ->> 'pages')::INTEGER AS pages
FROM products
WHERE category = 'book'
ORDER BY sku;
```

Expected output:

| sku | author | pages |
| --- | --- | ---: |
| BOOK-101 | Nguyễn Hà | 320 |
| BOOK-102 | Trần Minh | 180 |

### Exercise 3 — Filter JSONB by Condition

Write a query finding all products where `available` is JSON boolean `true`, then a query finding books whose `languages` contains `"en"`. Predict results before running.

Hint: use `@>` with matching JSONB objects. Expected results are `BOOK-101`, `DEVICE-201` and `BOOK-101`, respectively.

### Exercise 4 — Distinguish Missing vs. Null

Try:

```sql
SELECT
    sku,
    attributes ? 'isbn' AS has_isbn,
    jsonb_typeof(attributes -> 'isbn') AS isbn_type
FROM products
WHERE category = 'book'
ORDER BY sku;
```

Prediction: `BOOK-101` has key `isbn` with JSON type `null`; `BOOK-102` lacks the key so `isbn_type` is SQL `NULL`.

### Exercise 5 — Transactional Update

Change `warranty_months` on `DEVICE-201` from 24 to 36 using `jsonb_set`. Query to verify, then `ROLLBACK`, and query again to confirm it returned to 24. Explain why this differs from having the app resend the entire previously read JSON blob.

### Exercise 6 — Index a Real Query

Create a GIN index on `attributes` and run `EXPLAIN` for an `@>` predicate. Compare against without GIN. If PostgreSQL still chooses a sequential scan, explain why a three-row table is too small to judge index benefit.

Next, assume 2 million books and constant filtering on `pages >= 300`. Propose **two approaches**: a JSONB expression index vs. promoting `pages` to a constrained `INTEGER` column; compare schema-validation costs of each.

### Exercise 7 — Hybrid Model Design

A system must store orders, order lines, inventory, and category-specific product metadata. Propose:

1. Which attributes become typed relational columns? Which stay in JSON?
2. Which tables need primary keys and foreign keys?
3. Where are transactions mandatory to prevent overselling inventory?
4. Which JSON attributes might be promoted to dedicated columns/tables once query patterns stabilize?
5. When adding a new product category with a new JSON shape, where must validators and docs be updated?

### Evaluation Rubric

A solid design **explicitly identifies business invariants**, **keeps core keys and links under DBMS enforcement**, **uses JSON for genuinely varying attributes**, **documents missing/null/type rules**, and **indexes measurable queries**. Every choice requires rationale and verification—neither "JSON is better" nor "relational tables are better" holds unconditionally.

## 15. Summary

JSON is a **semi-structured data** format with clear objects, arrays, and primitive value types, without forcing every record into identical fields. Inside an RDBMS, a `jsonb` column stores flexible attributes **within a relational table**, preserving primary keys, typed columns, transactions, and core constraints.

Remember five principles:

1. **Separate JSON types from SQL types**, especially JSON null, SQL `NULL`, and missing keys.
2. **Use typed columns for core business facts** requiring constraints, JOINs, `UNIQUE`/FKs, math, and frequent filtering.
3. **Query JSON intentionally** using DBMS-specific operators/functions, knowing `->>` returns text and casts require valid inputs.
4. **Index based on access patterns and measurements**, accounting for write, update, schema, and scale costs.
5. **Govern versioning, validation, transactions, and security** even when JSON structure is flexible.

The core design question is: **how much flexibility does this attribute need, what correctness must be guaranteed, and how will the application access it?** Answering clearly lets you combine relational rigor with JSON pragmatically, without trading away data integrity for short-term convenience.
