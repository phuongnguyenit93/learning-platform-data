# Portability Limits of Extended Data Types and Functions in SQL

> **Module:** Database SQL  
> **Chapter:** Extended Data Types  
> **Lesson:** Portability Limits of Extended Data Types and Functions

Core SQL shares relatively common capabilities such as `SELECT`, `JOIN`, `WHERE`, `GROUP BY`, numbers, and strings. Once an application begins storing **JSON, arrays, UUIDs, geographic coordinates, searchable text, timezone-aware timestamps, hierarchical structures, or custom types**, however, similarity across DBMS engines drops sharply.

A valid PostgreSQL query may fail to parse in MySQL; a JSON expression that runs in both MySQL and SQLite can still **return different data types**; two functions both named `ST_Distance` can compute distances in **different units**; and two full-text engines both using `MATCH`/`CONTAINS` can differ in tokenization, ranking, indexing, and Vietnamese text handling.

Therefore, **portability is not merely whether a statement parses on another engine**. A truly portable solution must preserve **data semantics, result types, NULL rules, numeric/temporal precision, error behavior, access control, performance, and constraints** on the target engine.

This lesson examines common portability limits for extended types and functions across **PostgreSQL, MySQL, SQL Server, Oracle Database, and SQLite**, and shows how to design schemas, queries, and tested migration workflows without silently losing data or altering business behavior.

---

## 1. Learning Objectives

After completing this lesson, you will be able to:

1. Distinguish standard SQL from DBMS-specific **dialects and extensions**.
2. Identify five levels of compatibility: syntax, storage types, semantics, application integration, and performance.
3. Explain why shared type names like **JSON**, **UUID**, **BOOLEAN**, **TIMESTAMP**, **ARRAY**, or **GEOMETRY** do not guarantee identical storage, querying, or indexing capabilities.
4. Compare JSON storage and querying across PostgreSQL, MySQL, SQL Server, Oracle, and SQLite.
5. Distinguish **SQL NULL**, **JSON null**, **missing JSON keys**, and the string `"null"`.
6. Recognize differences when extracting JSON scalars, filtering arrays, unnesting JSON into rows, and updating JSON documents.
7. Know when to choose normalized relational junction tables instead of arrays or JSON.
8. Compare UUID, ENUM, BOOLEAN, strings, binary data, and date/time types across engines.
9. Distinguish timezone, offset, local timestamp, and **instant**, especially across DST transitions.
10. Understand portability boundaries in **regular expressions**, Unicode/collation, and full-text search.
11. Recognize major differences in spatial types, **SRID**, coordinate units, and distance functions.
12. Distinguish standard B-tree indexes from GIN, spatial, full-text, and expression/generated indexes.
13. Spot risks when JDBC/ORMs map extended types to Java types.
14. Build a capability matrix keyed by **DBMS and exact version**, not generic feature names.
15. Design abstraction layers or isolate dialect-specific queries behind adapters.
16. Build edge-case, round-trip, and cross-engine equivalence test suites.

## 2. What Does Portability Actually Mean?

A solution is portable when it can be deployed on another DBMS at **acceptable adaptation cost** while still honoring the defined data and business contract.

Separate these five compatibility layers:

| Layer | Question to Answer | Example |
|---|---|---|
| Syntax | Can the DBMS parse and execute the SQL? | PostgreSQL `@>` is not a universal JSON operator |
| Storage Type | Does the DBMS store the same domain and structure? | Native `JSONB` vs. `TEXT` holding JSON |
| Semantics | Does identical data yield equivalent results? | JSON `null`, missing paths, timezones |
| Application Interface | Do drivers/ORMs map values the same way? | `UUID` object vs. `String`/`byte[]` |
| Performance & Operations | Do matching indexes, optimizer support, and maintenance tools exist? | GIN, FTS5, FULLTEXT, spatial indexes |

**Parsable syntax is the weakest form of compatibility.**

### 2.1. Three Examples of "Same Name, Different Meaning"

- `JSON_EXTRACT` in MySQL returns a value under MySQL's JSON type semantics; `json_extract` in SQLite can return a native SQL `INTEGER`/`TEXT`/`NULL` directly for a single scalar path.
- `TIMESTAMP` across PostgreSQL, MySQL, Oracle, and SQL Server does not carry identical timezone semantics, fractional precision, or parameter-binding behavior.
- Geometry functions can operate in planar coordinate degrees or spherical/spheroidal Earth models; matching function names and coordinates alone do not tell you whether the output is in meters.

### 2.2. Portability Does Not Mean Avoiding Every Extension

If an application runs strictly on PostgreSQL and relies heavily on JSONB containment queries, choosing `JSONB + GIN` can be the right engineering decision. The key is to **treat it as a deliberate dependency**, document it, test it, and maintain a clean export/migration path should DBMS plans change.

## 3. SQL Standards and Vendor Extensions

The SQL standard has evolved across editions with many optional features. DBMS vendors implement different subsets at different times using varying syntax.

For example:
- SQL/JSON standardizes parts of JSON querying, yet engines add distinct operators, path extensions, `JSON_TABLE`, `JSON_VALUE`, and storage formats.
- Spatial SQL has standards and frameworks, yet engines implement `geometry`, `geography`, and spatial functions differently.
- `MERGE`, UPSERT, regex, and generated columns exhibit product- and version-specific variants.
- Even standard-named functions can differ in allowed argument types and return types.

**The right question is not "Does standard SQL support JSON?" but rather "Which JSON operations, with what exact semantics, do DBMS A version X and DBMS B version Y support?"**

### 3.1. Capabilities Often Depend on Exact Version

Examples:
- PostgreSQL offers both `JSON` and `JSONB` with distinct trade-offs; SQL/JSON path and related functions expanded across releases.
- MySQL offers native `JSON` and JSON functions; never conflate MySQL with MariaDB, as `JSON` column aliases and execution differ.
- SQL Server traditionally runs JSON functions on `NVARCHAR`; newer releases/platforms introduce native `json` capabilities under specific deployment conditions.
- Oracle supports JSON across traditional column types and native `JSON` in supporting releases, with SQL/JSON functions.
- SQLite JSON support depends on compile-time/built-in inclusion, and SQLite's binary `JSONB` format is completely incompatible on the wire with PostgreSQL `JSONB`.

Never build a "Yes/No" matrix that omits **minimum server version, edition, and build/extension conditions**.

## 4. Setting Up an Extended Data Model Example

Suppose an e-commerce system stores an order payload:

~~~json
{
  "orderId": "O1001",
  "customer": {
    "id": "C001",
    "displayName": "Hòa"
  },
  "items": [
    {"sku": "P01", "qty": 2, "price": 100000},
    {"sku": "P02", "qty": 1, "price": 50000}
  ],
  "tags": ["mobile", "promotion"],
  "shipping": {
    "lat": 10.776,
    "lon": 106.701
  },
  "coupon": null,
  "createdAt": "2026-10-03T09:15:00+07:00"
}
~~~

Requirements:
- Persist the original payload and read fields cleanly.
- Find orders containing SKU `P01`.
- Filter by tags.
- Query shipping coordinates.
- Determine order calendar date in Vietnam local time.
- Search orders by text description.
- Index queries so the engine does not re-parse full JSON every time.

Core relational structure can live in normalized tables:

~~~sql
CREATE TABLE don_hang (
    order_id VARCHAR(40) PRIMARY KEY,
    customer_id VARCHAR(40) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    total_amount DECIMAL(14,2) NOT NULL
);
~~~

and line details:

~~~sql
CREATE TABLE chi_tiet_don (
    order_id VARCHAR(40) NOT NULL,
    sku VARCHAR(40) NOT NULL,
    qty INTEGER NOT NULL,
    price DECIMAL(14,2) NOT NULL,
    PRIMARY KEY (order_id, sku),
    FOREIGN KEY (order_id) REFERENCES don_hang(order_id)
);
~~~

A JSON payload column can retain flexible attributes. **Do not shove every relationship, key, and constraint into JSON just because your DBMS supports a JSON type.**

## 5. JSON: Same Name, Different Storage Models

| Engine | Typical Approach |
|---|---|
| PostgreSQL | `JSON` (stores text representation) and `JSONB` (decomposed binary format with different processing/indexing) |
| MySQL | Native `JSON` with MySQL's binary storage and validation |
| SQL Server | JSON functions over `NVARCHAR` across versions; native `json` type in newer supporting versions/editions |
| Oracle | JSON in supported storage columns and native `JSON` in modern releases with SQL/JSON functions |
| SQLite | JSON functions typically over `TEXT`, or SQLite's own `JSONB` blob representation depending on usage |

The term **JSONB** is particularly deceptive: PostgreSQL `JSONB` and SQLite `JSONB` **do not share a binary format**—you cannot copy raw bytes from one engine to the other and read them.

### 5.1. Does JSON Always Preserve Exact Input Text?

Engines may:
- Normalize whitespace.
- Normalize numeric formatting.
- Reorder object keys.
- Deduplicate or handle duplicate object keys using engine-specific rules.
- Alter or normalize string escape sequences.
- Store an internal parsed tree rather than the original source text.

If you **need an exact verbatim artifact** for cryptographic signatures, reconciliation, or legal audit, keep the raw payload separately from query-optimized JSON. Never assume `serialize(parse(payload))` preserves payloads byte-for-byte.

### 5.2. Valid JSON Syntax Does Not Guarantee Schema Validity

A syntactically valid JSON object can omit `customer.id`, supply a negative `qty`, store price as a string, or carry a malformed timestamp. Enforce validation via:
- JSON Schema at ingestion or DBMS check mechanisms.
- `NOT NULL`, `CHECK`, and `UNIQUE` constraints on relational columns.
- Versioned API contracts.
- Quarantine tables/queues for non-conforming payloads.

Never mistake `JSON_VALID` or `IS JSON` for complete business validation.

## 6. Extracting a JSON Scalar: Five Different Dialects

Assume table `don_hang_payload` has key `order_id` and a `payload` column holding JSON using each engine's appropriate type, and we want `customer.id`.

**PostgreSQL** (`payload` as `jsonb`):

~~~sql
SELECT payload -> 'customer' ->> 'id' AS customer_id
FROM don_hang_payload;
~~~

Operator **`->`** extracts a JSON value, while **`->>`** extracts text per PostgreSQL rules.

**MySQL:**

~~~sql
SELECT JSON_UNQUOTE(
    JSON_EXTRACT(payload, '$.customer.id')
) AS customer_id
FROM don_hang_payload;
~~~

Shorthand `->` / `->>` operators exist in supported MySQL contexts; still verify exact return types and server version.

**SQL Server** with JSON stored in an appropriate column:

~~~sql
SELECT JSON_VALUE(payload, '$.customer.id') AS customer_id
FROM dbo.don_hang_payload;
~~~

**Oracle:**

~~~sql
SELECT JSON_VALUE(
    payload, '$.customer.id'
    RETURNING VARCHAR2(40)
) AS customer_id
FROM don_hang_payload;
~~~

**SQLite:**

~~~sql
SELECT json_extract(payload, '$.customer.id') AS customer_id
FROM don_hang_payload;
~~~

### 6.1. You Cannot Swap Function Names Mechanically

These functions differ across:
- Return data types.
- Maximum scalar return length.
- Strict vs. lax error handling when paths are missing.
- Handling of JSON `null` vs. SQL `NULL`.
- Escaping paths with dots, spaces, quotes, or Unicode.
- Behavior when a path targets an array/object instead of a scalar.
- Query execution cost and index usability.

API code consuming query outputs must know explicitly **whether it expects a string, number, or JSON fragment**, rather than guessing from column aliases.

## 7. SQL NULL, JSON null, and Missing Properties

This is one of the sneakiest migration bugs.

These three JSON objects:

~~~json
{"coupon": null}
~~~

~~~json
{}
~~~

~~~json
{"coupon": "null"}
~~~

mean three distinct things:

1. **JSON `null`**: the `coupon` key exists with JSON value `null`.
2. **Missing key**: `coupon` is absent from the object.
3. **String `"null"`**: `coupon` exists and holds the four-character string `n-u-l-l`.

In addition, the SQL `payload` column itself may be **SQL `NULL`**, meaning no JSON document is present at all.

### 7.1. Two Separate Questions

- Does this path **exist**?
- If it exists, what is its **value and JSON type**?

A scalar extraction function often returns SQL `NULL` for both a missing path and JSON `null` under default lax mode, making the two states indistinguishable if you rely on that expression alone.

### 7.2. PostgreSQL

With `jsonb`:
- Path operators return SQL `NULL` when structure does not match.
- JSON `null` retains distinct JSON semantics.
- Key-existence operators such as **`?`** and `jsonb_typeof` inspect structure directly.
- `->>` converts JSON values to text, yielding SQL `NULL` for both JSON `null` and missing keys.

Example:

~~~sql
SELECT
    payload ? 'coupon' AS has_coupon,
    jsonb_typeof(payload -> 'coupon') AS coupon_json_type
FROM don_hang_payload;
~~~

### 7.3. MySQL

Use `JSON_CONTAINS_PATH`, `JSON_TYPE`, and `JSON_EXTRACT` to distinguish existence, path, and type per MySQL rules:

~~~sql
SELECT
    JSON_CONTAINS_PATH(payload, 'one', '$.coupon') AS has_coupon,
    JSON_TYPE(JSON_EXTRACT(payload, '$.coupon')) AS coupon_json_type
FROM don_hang_payload;
~~~

### 7.4. SQL Server

`JSON_VALUE` alone does not distinguish missing keys from JSON `null`; use `OPENJSON`, `JSON_QUERY`, or `JSON_PATH_EXISTS` (in supporting versions) or explicit strict-mode/path checks.

### 7.5. Oracle

SQL/JSON functions provide **`ON EMPTY` / `ON ERROR`** clauses, path existence checks (`JSON_EXISTS`), and explicit `RETURNING` types—specify them deliberately so "absent" is never conflated with "wrong type" or "JSON `null`."

### 7.6. SQLite

`json_type` and `json_extract` distinguish them cleanly:

~~~sql
SELECT
    json_type(payload, '$.coupon') AS coupon_type,
    json_extract(payload, '$.coupon') AS coupon_value
FROM don_hang_payload;
~~~

`json_type` returns `'null'` for an existing key whose value is JSON `null`, whereas a missing path yields SQL `NULL` per SQLite semantics.

### 7.7. Migration Lesson

Never write business logic assuming:

~~~text
If JSON_VALUE(...) IS NULL, coupon was omitted.
~~~

if your API contract distinguishes **"omitted coupon (keep unchanged)"** from **"sent `coupon: null` (clear coupon)"**. In a `PATCH` endpoint, those are two completely different operations.

## 8. Return Type of json_extract: MySQL vs. SQLite

Look at this subtle mismatch:

~~~sql
-- MySQL
SELECT JSON_EXTRACT('{"x": 7}', '$.x');
~~~

and:

~~~sql
-- SQLite
SELECT json_extract('{"x": 7}', '$.x');
~~~

Nearly identical function names, different result representations:
- MySQL `JSON_EXTRACT` returns a JSON-typed value under MySQL JSON semantics (representing JSON number/string/null).
- SQLite `json_extract` with a **single path** pointing to a scalar typically returns a native **SQL `INTEGER`/`REAL`/`TEXT`/`NULL`**, not necessarily raw JSON text.

This impacts:
- JDBC `ResultSet.getObject` / `getString`.
- Comparing JSON numbers against the string `"7"`.
- String concatenation and API serialization.
- JSON `null` handling.
- Behavior when paths point to arrays/objects or take multiple path arguments.

**Never see a MySQL test returning `7` from `JSON_EXTRACT` and assume SQLite returns the exact same driver type.**

## 9. JSON Paths Have Dialects Too

Simple paths like **`$.customer.id`** look universal, yet portability breaks down quickly with:

- Keys containing dots such as `"a.b"`.
- Keys with spaces, quotes, or Unicode characters.
- Array slices and negative indexes from the end.
- Wildcards over objects and arrays.
- Path filter predicates.
- Recursive descent (`..`).
- Parameterized path variables.
- Strict vs. lax path modes.
- Accessing object keys when the document is actually an array or scalar.

Consider:

~~~json
{
  "customer.name": "An",
  "customer": {"name": "Bình"}
}
~~~

Those two paths are **not equivalent**. When converting from PostgreSQL path arrays to SQL/JSON path strings, escape keys accurately for the target DBMS—and never concatenate untrusted input into path strings without strict allowlists or escaping.

### 9.1. Missing Path: NULL or Error?

Some functions/modes return `NULL` on missing paths, while strict modes raise errors. Any pipeline validating incoming payloads must decide explicitly:
- Is a missing key allowed or invalid?
- How are type mismatches (object vs. array) handled?
- Is malformed JSON text rejected or quarantined?
- Must missing keys be distinguished from JSON `null`?

Never rely on undocumented engine defaults as an implicit data contract.

## 10. JSON Arrays: Unnesting Elements into Rows

Given `items`:

~~~json
[
  {"sku": "P01", "qty": 2},
  {"sku": "P02", "qty": 1}
]
~~~

The task is to turn each element into a relational row.

### 10.1. PostgreSQL

~~~sql
SELECT
    p.order_id,
    item ->> 'sku' AS sku,
    (item ->> 'qty')::integer AS qty
FROM don_hang_payload AS p
CROSS JOIN LATERAL
    jsonb_array_elements(p.payload -> 'items') AS item;
~~~

This assumes `payload` is `jsonb`, `items` is an array, and `qty` casts cleanly to `integer`. Casting fails on malformed types, so validate beforehand or handle exceptions.

### 10.2. MySQL

On versions supporting **`JSON_TABLE`**:

~~~sql
SELECT
    p.order_id,
    j.sku,
    j.qty
FROM don_hang_payload AS p
JOIN JSON_TABLE(
    p.payload,
    '$.items[*]'
    COLUMNS (
        sku VARCHAR(40) PATH '$.sku',
        qty INT PATH '$.qty'
    )
) AS j;
~~~

`DEFAULT`, `ON EMPTY`, `ON ERROR`, and `JSON_TABLE` availability depend on exact MySQL version.

### 10.3. SQL Server

~~~sql
SELECT
    p.order_id,
    j.sku,
    j.qty
FROM dbo.don_hang_payload AS p
CROSS APPLY OPENJSON(p.payload, '$.items')
WITH (
    sku NVARCHAR(40) '$.sku',
    qty INT '$.qty'
) AS j;
~~~

### 10.4. Oracle

~~~sql
SELECT
    p.order_id,
    j.sku,
    j.qty
FROM don_hang_payload p,
     JSON_TABLE(
         p.payload,
         '$.items[*]'
         COLUMNS (
             sku VARCHAR2(40) PATH '$.sku',
             qty NUMBER PATH '$.qty'
         )
     ) j;
~~~

### 10.5. SQLite

~~~sql
SELECT
    p.order_id,
    json_extract(j.value, '$.sku') AS sku,
    json_extract(j.value, '$.qty') AS qty
FROM don_hang_payload AS p
JOIN json_each(p.payload, '$.items') AS j;
~~~

### 10.6. Same Concept, Different Syntax and Types

All five produce one row per array element, yet:
- `qty` output types and cast error behavior differ.
- Missing, `NULL`, or non-array `items` behave differently.
- Lateral syntax (`LATERAL`, `APPLY`, `JSON_TABLE`, `json_each`) differs.
- Unnesting multiplies rows; downstream joins must guard cardinality.
- Array element order is **not guaranteed SQL output order** without `ORDER BY`. To preserve order, extract element ordinality/index explicitly using engine-specific syntax and sort on it.

## 11. JSON Updates: Syntax Is Easy, Merge Semantics Are Hard

Updating an item's `qty` or a `coupon` field uses completely different mechanisms:

- PostgreSQL: `jsonb_set`, JSONB concatenation/deletion operators, and JSONB functions.
- MySQL: `JSON_SET`, `JSON_REPLACE`, `JSON_REMOVE`, and related functions.
- SQL Server: `JSON_MODIFY` and newer JSON update features depending on version.
- Oracle: `JSON_TRANSFORM` (in supporting versions) and SQL/JSON update utilities.
- SQLite: `json_set`, `json_replace`, `json_remove`, or SQLite JSONB variants.

Simple status update examples:

**PostgreSQL `jsonb`:**

~~~sql
UPDATE don_hang_payload
SET payload = jsonb_set(
    payload,
    '{status}',
    '"PAID"'::jsonb
)
WHERE order_id = 'O1001';
~~~

**MySQL:**

~~~sql
UPDATE don_hang_payload
SET payload = JSON_SET(payload, '$.status', 'PAID')
WHERE order_id = 'O1001';
~~~

**SQL Server:**

~~~sql
UPDATE dbo.don_hang_payload
SET payload = JSON_MODIFY(payload, '$.status', 'PAID')
WHERE order_id = 'O1001';
~~~

**SQLite:**

~~~sql
UPDATE don_hang_payload
SET payload = json_set(payload, '$.status', 'PAID')
WHERE order_id = 'O1001';
~~~

These illustrate adding/updating a property per dialect; **none serves as a universal cross-DBMS script**.

### 11.1. JSON Merge Is Not SQL MERGE

- JSON Merge Patch (RFC 7396) defines specific rules for `null` deletion and nested objects.
- `JSON_SET` mutates targeted paths under engine rules.
- SQL `MERGE` is a relational DML statement matching source and target keys.
- PostgreSQL `||` JSONB concatenation merges top-level keys only, not arbitrary deep trees.

Never assume the word "merge" implies matching semantics across operations.

### 11.2. PATCH with JSON null

Suppose an API sends:

~~~json
{"coupon": null}
~~~

Should that set `coupon` to JSON `null` or remove the `coupon` key entirely? Different functions (`JSON_SET` vs. `JSON_MODIFY` delete behavior) treat `null` arguments differently! When porting JSON updates, document explicit **set-null**, **remove-key**, and **skip-field** rules and test missing vs. `null` thoroughly.

## 12. JSON Indexes Are Not Verbatim Portable

Storing JSON is half the battle; querying nested fields fast requires engine-specific indexing.

### 12.1. PostgreSQL JSONB

Uses **GIN indexes** over `JSONB` with operators like containment:

~~~sql
CREATE INDEX idx_payload_gin
ON don_hang_payload
USING GIN (payload);
~~~

Containment filter:

~~~sql
SELECT order_id
FROM don_hang_payload
WHERE payload @> '{"customer":{"id":"C001"}}'::jsonb;
~~~

GIN and `@>` are PostgreSQL features; **never copy-paste them to MySQL or SQL Server**.

### 12.2. MySQL

Uses generated columns with indexes, functional indexes (version-dependent), or multi-valued JSON array indexes where supported. Verify expression length limits, collations, optimizer matching rules, and exact MySQL version.

### 12.3. SQL Server

Typically relies on persisted computed columns extracting `JSON_VALUE` paired with B-tree indexes, or newer native JSON indexing in supporting versions/editions. Note `JSON_VALUE` length/type limits (e.g., 4000-char return cap), so arbitrary JSON strings cannot always be indexed identically.

### 12.4. Oracle

Supports JSON search indexes, function-based indexes, and SQL/JSON indexing strategies depending on release and query workload.

### 12.5. SQLite

Supports expression indexes or generated columns over `json_extract` where deterministic rules allow:

~~~sql
CREATE INDEX idx_customer_json_sqlite
ON don_hang_payload (
    json_extract(payload, '$.customer.id')
);
~~~

### 12.6. "Having an Index" Is Not Enough

When migrating to a new DBMS, verify:
- Does the query actually use the index or fall back to a full scan?
- Which predicates and path shapes are indexable?
- Are `NULL`/missing paths indexed?
- Did string comparison or collation change?
- How much write amplification did `INSERT`/`UPDATE` incur?
- Does the optimizer match expression indexes cleanly?

**A functionally identical query that runs 100x slower at production scale is still a failed migration.**

## 13. JSON and Data Integrity Constraints

A JSON document can silently hold duplicate items, negative quantities, malformed nested shapes, or missing fields. Core business invariants belong in relational constraints rather than buried in JSON:

~~~sql
CREATE TABLE chi_tiet_don (
    order_id VARCHAR(40) NOT NULL,
    sku VARCHAR(40) NOT NULL,
    qty INTEGER NOT NULL,
    price DECIMAL(14,2) NOT NULL,
    PRIMARY KEY (order_id, sku),
    CHECK (qty > 0),
    CHECK (price >= 0)
);
~~~

A JSON array containing two items with the same `sku` will not trigger a table `PRIMARY KEY` violation on a single JSON column. Enforcing uniqueness inside arrays or foreign keys from JSON scalars to master tables requires application validation, triggers, or relational normalization.

### 13.1. When to Choose Relational Columns

Use relational columns/tables for:
- Business keys and frequent joins.
- Fields needing strong `UNIQUE`, `FK`, `NOT NULL`, or `CHECK` enforcement.
- Attributes frequently filtered, sorted, or aggregated.
- Financial figures requiring exact `DECIMAL` arithmetic.
- Sub-elements updated independently under concurrent transactions.

Use JSON for:
- Truly variable semi-structured payloads.
- Sparse optional metadata outside core query paths.
- Raw event ingestion / audit payloads.
- Data with minimal cross-table referential constraints.

Hybrid models work well—just avoid maintaining **two unsynchronized sources of truth**.

## 14. ARRAY: Native Arrays Do Not Exist Everywhere

PostgreSQL supports native typed arrays:

~~~sql
CREATE TABLE bai_viet_pg (
    id BIGINT PRIMARY KEY,
    tags TEXT[] NOT NULL
);
~~~

Filtering a tag:

~~~sql
SELECT id
FROM bai_viet_pg
WHERE 'sql' = ANY(tags);
~~~

Array containment and overlap queries can leverage PostgreSQL **`@>`** and **`&&`** operators with GIN indexes.

You cannot take:

~~~sql
tags TEXT[]
~~~

and expect MySQL, SQL Server, Oracle, or SQLite to provide native `ARRAY` columns with matching semantics, indexes, and operators.

### 14.1. Common Portable Alternatives

- JSON arrays.
- Many-to-many junction table **`bai_viet_tag(post_id, tag)`**.
- Oracle `VARRAY`/nested table collections when staying strictly within Oracle models.
- Engine-specific types or extensions.

### 14.2. Junction Tables Are Usually More Portable

~~~sql
CREATE TABLE bai_viet_tag (
    post_id BIGINT NOT NULL,
    tag VARCHAR(60) NOT NULL,
    PRIMARY KEY (post_id, tag)
);
~~~

Finding posts with a tag:

~~~sql
SELECT post_id
FROM bai_viet_tag
WHERE tag = 'sql';
~~~

Pros:
- Standard `PRIMARY KEY`, `FOREIGN KEY`, and B-tree indexes everywhere.
- No reliance on array operators.
- Explicit duplicate tag control.
- Predictable joins and pagination.

Cons:
- Extra table and join.
- Requires an explicit **`position`** column if order matters.
- Reconstructing source JSON array payloads requires round-trip aggregation.

### 14.3. Ordered List with Duplicates vs. Unique Set?

JSON and native SQL arrays are **ordered** and permit duplicates. A junction table with `PRIMARY KEY(post_id, tag)` enforces **unique-set** semantics. When converting an array into a table, decide:
- Are duplicate tags allowed?
- Does element order carry meaning?
- Are `NULL` elements allowed?
- Do elements carry nested object attributes?

Never silently deduplicate elements assuming "they're just tags" unless the contract permits it.

## 15. UUID/GUID: Shared Concept, Divergent Storage

A UUID is a 128-bit identifier commonly formatted as a string like:

~~~text
550e8400-e29b-41d4-a716-446655440000
~~~

Storage and generation vary across engines:

| DBMS | Common Type / Representation |
|---|---|
| PostgreSQL | Native `uuid` |
| MySQL | `CHAR(36)`, `BINARY(16)`, or application-managed format |
| SQL Server | `uniqueidentifier` |
| Oracle | `RAW(16)` or `VARCHAR2`, with GUID `RAW` generator |
| SQLite | `TEXT` or `BLOB` |

Generating a new UUID:

**PostgreSQL:**

~~~sql
SELECT gen_random_uuid();
~~~

Availability depends on version, extensions, and configuration.

**MySQL:**

~~~sql
SELECT UUID();
~~~

**SQL Server:**

~~~sql
SELECT NEWID();
~~~

**Oracle:**

~~~sql
SELECT SYS_GUID() FROM dual;
~~~

**SQLite:** applications typically generate UUIDs and bind as `TEXT`/`BLOB`, or register an extension/custom function; SQLite has no built-in generator like the others.

### 15.1. SYS_GUID Does Not Return a Hyphenated RFC String

Oracle `SYS_GUID()` returns `RAW` bytes formatted differently from PostgreSQL/SQL Server hyphenated strings. Normalize **16-byte representation and canonical formatting**; blindly calling `TO_CHAR` on `RAW` yields unhyphenated uppercase hex rather than standard hyphenated UUID text.

### 15.2. Byte Order and Binary Storage

APIs and DBMSs sometimes use mixed-endian vs. big-endian byte layouts when converting GUIDs/UUIDs to `byte[]`. When migrating to `BINARY(16)`, never swap byte segments without an explicit standard and round-trip verification tests.

### 15.3. UUID Versions and Index Locality

Random UUID v4 vs. time-ordered UUID variants (such as v7) behave very differently for B-tree page locality and insert throughput. A database's `UUID()` function does not guarantee the same UUID version as another engine's `NEWID()` or `gen_random_uuid()`. Generate UUIDs in application code with an explicit version whenever consistency matters.

## 16. BOOLEAN: More Than Just TRUE/FALSE

| DBMS | Typical Representation |
|---|---|
| PostgreSQL | Native `BOOLEAN` |
| MySQL | `BOOLEAN`/`BOOL` aliases `TINYINT(1)` |
| SQL Server | `BIT` |
| Oracle | Conditional SQL `BOOLEAN` in newer versions; older versions commonly use `NUMBER`/`CHAR` in tables |
| SQLite | No dedicated static `BOOLEAN` storage class; typically `0`/`1` integers with numeric affinity |

PostgreSQL example:

~~~sql
SELECT *
FROM don_hang
WHERE is_paid IS TRUE;
~~~

Another engine may write:

~~~sql
WHERE is_paid = 1
~~~

yet you must not assume **every non-zero integer represents business `TRUE`**, especially in MySQL when columns lack constraints.

### 16.1. Three-Valued Logic

Nullable boolean columns hold `TRUE`, `FALSE`, and SQL `NULL`. Mapping them carelessly into primitive non-nullable application booleans erases the **"unknown/unconfirmed"** state.

### 16.2. Adding CHECK Constraints on Numeric Emulations

When using `NUMBER`/`INTEGER` instead of native boolean:

~~~sql
CHECK (is_paid IN (0, 1))
~~~

blocks rogue values like `2`, `7`, or `99` on engines enforcing `CHECK` constraints. Combine with `NOT NULL` if unknown states are forbidden.

## 17. ENUM and Custom Types

PostgreSQL supports custom `ENUM` types:

~~~sql
CREATE TYPE order_status AS ENUM (
    'NEW', 'PAID', 'SHIPPED', 'CANCELLED'
);
~~~

MySQL provides column-level `ENUM` with its own storage, sorting, and casting rules. SQL Server, Oracle, and SQLite commonly rely on `VARCHAR`/`CHAR` with `CHECK` constraints or lookup tables rather than unified `ENUM` syntax.

### 17.1. Evolving ENUMs When Adding Values

Adding `'REFUNDED'` differs across engines: `ALTER TYPE ... ADD VALUE` vs. rebuilding table `CHECK` constraints vs. inserting a row into a lookup table.

### 17.2. ENUM Sort Order Is Not Alphabetical Order

MySQL `ENUM` sorts by declaration index; PostgreSQL `ENUM` likewise sorts by enum declaration order rather than ASCII lexical order. Converting an `ENUM` column to `VARCHAR` while leaving `ORDER BY status` untouched silently changes query sort order.

### 17.3. The Portable Alternative: Lookup Tables

A lookup table:

~~~sql
CREATE TABLE trang_thai_don (
    ma_trang_thai VARCHAR(20) PRIMARY KEY,
    thu_tu_hien_thi INTEGER NOT NULL
);
~~~

paired with a foreign key on the orders table ports cleanly across engines, updates dynamically via DML, and controls display order explicitly—at the minor cost of a join and seed data migration.

## 18. TIMESTAMP, Timezones, Offsets, and Instants

Temporal types are a major source of subtle discrepancies:

- **Date:** calendar date without time of day or timezone.
- **Local timestamp:** wall-clock date + time; does not uniquely identify a global instant.
- **Instant / UTC:** an unambiguous point on the global timeline.
- **Offset datetime:** date/time plus a fixed UTC offset; an offset **is not a timezone name**.
- **Zoned datetime:** requires full IANA timezone rules and historical/future DST transitions.

### 18.1. Dialect Comparison

**PostgreSQL:** `TIMESTAMP WITHOUT TIME ZONE` vs. `TIMESTAMP WITH TIME ZONE` (`timestamptz`) differ fundamentally; `timestamptz` stores a UTC instant and formats output using the session timezone without saving the original source timezone name.

**MySQL:** `TIMESTAMP` and `DATETIME` differ in session-timezone conversion, supported year ranges, and storage; never treat `DATETIME` as automatically UTC.

**SQL Server:** `DATETIME`, `DATETIME2`, and `DATETIMEOFFSET` differ in fractional precision, storage size, and offset retention.

**Oracle:** `DATE` includes hours/minutes/seconds; `TIMESTAMP`, `TIMESTAMP WITH TIME ZONE`, and `TIMESTAMP WITH LOCAL TIME ZONE` have distinct behaviors.

**SQLite:** stores timestamps as `TEXT`, `REAL`, or `INTEGER` evaluated by SQLite date/time functions—there is no native `TIMESTAMPTZ` equivalent to PostgreSQL.

### 18.2. The Timezone Calendar-Day Trap

Consider an event timestamp:

~~~text
2026-10-03T00:30:00+07:00
~~~

Its equivalent UTC instant is:

~~~text
2026-10-02T17:30:00Z
~~~

If a query asks for `"orders on October 3rd Vietnam time"` against a UTC column, writing `WHERE DATE(utc_time) = '2026-10-03'` drops this event! Always compute **midnight of the local target day and midnight of the next local day in the business timezone**, convert both boundaries to UTC instants, and filter with a half-open range.

### 18.3. DST Days Are Not Always 24 Hours

In regions observing Daylight Saving Time, a local calendar day lasts 23 or 25 hours on transition days. Compute start/end instants using timezone calendar rules rather than blindly adding 24 UTC hours.

### 18.4. Precision, Rounding, and Half-Open Intervals

Engines support differing sub-second precisions (seconds, milliseconds, microseconds, nanoseconds). Moving from nanoseconds to milliseconds truncates or rounds values; filtering with:

~~~sql
WHERE created_at >= :start_instant
  AND created_at < :next_day_start_instant
~~~

is far safer than `BETWEEN ... AND '23:59:59.999'`, whose rounding behaves inconsistently across precisions.

### 18.5. CURRENT_TIMESTAMP Does Not Always Mean the Same Thing

`NOW()`, `CURRENT_TIMESTAMP`, `GETDATE()`, `SYSDATE`, `SYSTIMESTAMP`, and `datetime('now')` vary in:
- Return data type.
- Sub-second precision.
- Timezone reference (session vs. host OS vs. UTC).
- Evaluation time (transaction start vs. statement start vs. function call).

Never replace business event timestamps from the source system with database ingestion timestamps carelessly.

## 19. INTERVAL and Date/Time Arithmetic

PostgreSQL supports rich `INTERVAL` arithmetic:

~~~sql
SELECT CURRENT_TIMESTAMP + INTERVAL '7 days';
~~~

MySQL uses `DATE_ADD` and engine-specific `INTERVAL` keywords:

~~~sql
SELECT DATE_ADD(CURRENT_TIMESTAMP, INTERVAL 7 DAY);
~~~

SQL Server uses `DATEADD`:

~~~sql
SELECT DATEADD(day, 7, SYSDATETIME());
~~~

Oracle:

~~~sql
SELECT SYSTIMESTAMP + INTERVAL '7' DAY FROM dual;
~~~

SQLite uses modifier strings:

~~~sql
SELECT datetime('now', '+7 days');
~~~

**All aim to add seven days**, yet return types, timezones, and edge-case rules differ. Adding one month is trickier still because months vary in length—handling day 31 at month boundaries requires an explicit rule.

### 19.1. Date Differences Differ Too

SQL Server `DATEDIFF` counts boundary crossings for the specified datepart rather than elapsed 24-hour durations. PostgreSQL timestamp subtraction yields an `interval`, Oracle yields `NUMBER` or `INTERVAL` depending on types, MySQL uses `TIMESTAMPDIFF`, and SQLite computes with `julianday` or `unixepoch`.

Never equate `"1 day"` across two engines without agreeing on **elapsed duration** vs. **calendar boundary count**.

## 20. Binary/BLOB, Text Encoding, and Length Semantics

Binary storage across DBMSs:
- PostgreSQL: `BYTEA`.
- MySQL: `BINARY`, `VARBINARY`, `BLOB`.
- SQL Server: `VARBINARY`.
- Oracle: `RAW`, `BLOB`.
- SQLite: `BLOB` storage class.

Portability pitfalls include:
- Maximum length limits.
- Driver LOB streaming APIs.
- Hex/Base64 encoding/decoding functions.
- Byte order when mapping UUID/GUID.
- Empty binary/string vs. `NULL` rules in certain engines.
- Hashing, encryption, and crypto extensions.

### 20.1. Never Cast Arbitrary Binary to Unencoded Text

Random byte arrays are rarely valid UTF-8. Encode binary data using **Base64** or **hex** under an explicit contract when moving through JSON or text APIs—never cast raw bytes to `VARCHAR` hoping they round-trip intact.

### 20.2. CHAR, VARCHAR, NVARCHAR, TEXT, and Unicode

Character counts, byte counts, collations, case sensitivity, and trailing-space trimming differ across DBMSs. SQL Server `NVARCHAR` vs. `VARCHAR` use different encodings/collations; MySQL charsets/collations drive comparison rules; Oracle `CHAR`/`VARCHAR2`/`NVARCHAR2` distinguish `BYTE` vs. `CHAR` length semantics; PostgreSQL and SQLite apply their own rules.

Watch out specifically for:
- Multi-byte UTF-8 characters in Vietnamese.
- Visually single glyphs composed of multiple Unicode code points.
- `LOWER`/`UPPER` not performing full Unicode normalization.
- Accent-insensitive collations collapsing distinct Vietnamese names as equal.

Migrations involving extended text must run **Unicode round-trip tests**, not just match `VARCHAR` lengths.

## 21. REGEXP Functions Are Not Verbatim Portable

Regular expressions validate string patterns, yet operators, syntax, and regex engines differ widely.

**PostgreSQL** supports regex operators such as:

~~~sql
SELECT *
FROM khach_hang
WHERE email ~ '^[^@]+@[^@]+$';
~~~

**MySQL** provides `REGEXP_LIKE` in supporting versions:

~~~sql
SELECT *
FROM khach_hang
WHERE REGEXP_LIKE(email, '^[^@]+@[^@]+$');
~~~

**Oracle:**

~~~sql
SELECT *
FROM khach_hang
WHERE REGEXP_LIKE(email, '^[^@]+@[^@]+$');
~~~

**SQL Server** traditionally relies on `LIKE`/`PATINDEX` or CLR/external validation; newer regex features depend on specific server version/compatibility levels and must not be assumed universally available.

**SQLite** parses the `REGEXP` operator syntax, yet requires an application-registered callback or extension to execute—vanilla embedded environments may lack regex support altogether.

### 21.1. Identical Patterns Do Not Guarantee Identical Matches

Regex engines diverge on:
- Shorthand classes `\w`, `\d`, and Unicode property escapes (`\p{L}`).
- Word boundaries (`\b`).
- Case folding.
- Capturing vs. non-capturing groups.
- Lookbehinds and backreferences.
- Collation and Unicode normalization interaction.
- Newline matching rules (`^`/`$`/`.` behavior).
- Performance and susceptibility to catastrophic backtracking.

Never test one trivial regex and assume full regex parity across two engines.

### 21.2. A Simple Regex Does Not Replace Proper Email Validation

The sample pattern above **is not RFC-compliant email validation**. Production validation should follow business requirements and current standards, accounting for length limits, internationalized domains, and normalization.

## 22. Text and NULL Functions: Shared Ideas, Different Syntax

Examples:

| Purpose | Common Variants |
|---|---|
| String concatenation | `CONCAT`, `\|\|` operator, `+` operator per engine |
| Substring extraction | `SUBSTRING`, `SUBSTR` |
| NULL handling | `COALESCE`, `IFNULL`, `ISNULL`, `NVL` |
| Type casting | `CAST`, `CONVERT`, `TO_CHAR`, `TO_NUMBER` |
| String length | `LENGTH`, `CHAR_LENGTH`, `LEN`, `DATALENGTH` |
| Rounding | `ROUND`/`TRUNC`/`TRUNCATE` with type rules |
| Current timestamp | `NOW`, `CURRENT_TIMESTAMP`, `GETDATE`, `SYSDATE` |

### 22.1. CONCAT and NULL Propagation

Concatenation operators and functions treat `NULL` differently across engines and SQL modes. If missing middle names must yield a single space instead of collapsing the entire string to `NULL`, wrap arguments with explicit `COALESCE` rather than swapping `CONCAT` for `||` or `+` blindly.

### 22.2. Character Length vs. Byte Length

`LENGTH` counts bytes in some engines/contexts and characters in others. For Vietnamese UTF-8 text, those numbers diverge immediately. Enforce byte caps via byte-length functions and character caps consistently by clarifying code points vs. grapheme clusters.

### 22.3. Invalid CAST Errors vs. Silent Coercion

Casting `'12x'` to an integer raises an error in strict engines, while non-strict modes or helper functions in others return warnings, `0`, or `NULL`. Migrations must validate and quarantine dirty inputs before casting rather than relying on silent coercion.

## 23. Full-Text Search: Similar Names, Different Engines

Full-text search differs fundamentally from `LIKE '%term%'`. Typical FTS pipelines include:
- Tokenization.
- Case folding, diacritic handling, and stopword removal.
- Stemming or morphological analysis.
- Inverted indexes or specialized full-text structures.
- Engine-specific search query parsing.
- Relevance scoring/ranking.

None of these behaviors are uniform across DBMSs.

### 23.1. PostgreSQL

PostgreSQL uses **`tsvector`** and **`tsquery`**:

~~~sql
SELECT id, noi_dung
FROM tai_lieu
WHERE to_tsvector('simple', noi_dung)
      @@ plainto_tsquery('simple', 'SQL database');
~~~

Indexed via expression GIN:

~~~sql
CREATE INDEX idx_tai_lieu_fts_pg
ON tai_lieu
USING GIN (to_tsvector('simple', noi_dung));
~~~

Config `'simple'` is illustrative and does not segment Vietnamese compound words properly. Real deployments pick appropriate text search dictionaries/tokenizers and ranking functions.

### 23.2. MySQL

With a `FULLTEXT` index:

~~~sql
CREATE FULLTEXT INDEX idx_tai_lieu_fts_mysql
ON tai_lieu (noi_dung);
~~~

Query:

~~~sql
SELECT id, noi_dung
FROM tai_lieu
WHERE MATCH(noi_dung)
      AGAINST ('database SQL' IN BOOLEAN MODE);
~~~

Token minimum length, stopword tables, ngram/parser selection, storage engine, and natural-language vs. boolean modes shape matches. Operators like `+`, `-`, `*`, and quotes carry MySQL Boolean semantics unrelated to PostgreSQL `tsquery`.

### 23.3. SQL Server

SQL Server uses full-text catalogs/indexes with predicates **`CONTAINS`**, **`FREETEXT`**, and ranking TVFs (`CONTAINSTABLE`).

Conceptual query once full-text indexing is configured:

~~~sql
SELECT id, noi_dung
FROM dbo.tai_lieu
WHERE CONTAINS(noi_dung, '"database" AND "SQL"');
~~~

Query grammar, word breakers, language LCIDs, and stoplists must be managed explicitly—a plain B-tree index on `noi_dung` will not enable `CONTAINS`.

### 23.4. Oracle

Oracle Text uses `CTXSYS.CONTEXT` indexes and its own `CONTAINS` operator, lexer, and section groups:

~~~sql
SELECT id, noi_dung
FROM tai_lieu
WHERE CONTAINS(noi_dung, 'database AND SQL', 1) > 0;
~~~

Despite sharing the name `CONTAINS`, Oracle Text syntax is not directly interchangeable with SQL Server `CONTAINS`.

### 23.5. SQLite

In builds compiled with **FTS5**:

~~~sql
CREATE VIRTUAL TABLE tai_lieu_fts
USING fts5(noi_dung);
~~~

~~~sql
SELECT rowid, noi_dung
FROM tai_lieu_fts
WHERE tai_lieu_fts MATCH 'database SQL';
~~~

FTS5 uses virtual tables with its own tokenizers, query grammar, `bm25` ranking direction (ascending), and synchronization lifecycle.

### 23.6. Never Expect Identical Match Counts or Scores Across Engines

Given `"học SQL ở Việt Nam"`:
- Engine A splits `"Việt Nam"` into two tokens.
- Engine B uses a Vietnamese segmenter treating it as one compound word.
- Stopwords and stemming alter matching sets.
- Accent folding treats `"Hoa"` and `"Hòa"` differently depending on pipeline.
- Relevance scales (BM25 vs. cover density vs. TF-IDF) are incompatible.
- Asynchronous indexes introduce refresh lag before new writes become searchable.

**A portable search API defines functional relevance expectations, not identical raw numerical scores across engines.**

## 24. Spatial Data: geometry, geography, and SRID

Location data can be stored as:
- **GEOMETRY:** shapes in a defined coordinate system (planar or geographic depending on SRID/DBMS).
- **GEOGRAPHY:** specialized round-earth types in supporting engines.
- Plain numeric **Latitude/Longitude** columns.
- GeoJSON / WKT / WKB text or binary strings.
- Proprietary structures like Oracle `SDO_GEOMETRY`.

Function names like **`ST_Distance`**, **`ST_Within`**, and **`ST_Contains`** appear across engines, yet you must verify:
- Parameter data types.
- SRID and measurement units.
- Coordinate axis order.
- Topological validity rules.
- Planar vs. spherical/spheroidal algorithms.
- Reprojection/transform capabilities.
- Supported spatial index structures.

### 24.1. What Is SRID?

**Spatial Reference System Identifier (SRID)** specifies how coordinate numbers map to positions.

SRID 4326 typically refers to WGS84 longitude/latitude. Merely tagging numbers with `SRID=4326` **never transforms projected meter coordinates into degrees**, nor does it run any coordinate conversion.

Example location:

~~~text
latitude  = 10.776
longitude = 106.701
~~~

In standard X/Y geometry constructors, **X is longitude** and **Y is latitude**. Calling `ST_MakePoint(10.776,106.701)` instead of `ST_MakePoint(106.701,10.776)` swaps the axes and lands in an entirely different part of the world.

Some constructors, WKT parsers, and SRS definitions follow latitude-first axis rules—never assume parameter order from another DBMS.

### 24.2. PostgreSQL with PostGIS

PostGIS is an extension for PostgreSQL, **not automatically enabled in every plain PostgreSQL database**.

Representing a `geography` point:

~~~sql
SELECT ST_SetSRID(
    ST_MakePoint(106.701, 10.776),
    4326
)::geography;
~~~

With `geography`, PostGIS distance functions like **`ST_DWithin(geography, geography, radius_meters)`** work in meters and leverage GiST indexes appropriately.

Evaluating `ST_Distance` directly on `geometry(..., 4326)` returns coordinate **degrees**, not meters.

### 24.3. MySQL Spatial

MySQL supports spatial types and `ST_*` functions varying by version and SRS. While `ST_Distance`, `ST_Distance_Sphere`, and spatial indexes exist:
- Behavior varies by declared SRID.
- Plain `geometry` does not match PostGIS `geography` casting.
- WKT/constructor axis order depends on SRS definitions and `axis-order` options.
- Supported geometry types and index eligibility differ.

### 24.4. SQL Server geometry and geography

SQL Server ships native **`geometry`** and **`geography`** UDTs with object methods like **`STDistance()`**:

~~~sql
-- Illustrative T-SQL syntax:
SELECT geography::Point(10.776, 106.701, 4326);
~~~

Notice `geography::Point` takes **latitude first, then longitude**, opposite X/Y constructors like `ST_MakePoint`—a classic source of coordinate-swap bugs when porting code.

### 24.5. Oracle Spatial

Oracle relies on `SDO_GEOMETRY`, `SDO_*` operators, spatial metadata tables, and spatial indexes—for instance **`SDO_GEOM.SDO_DISTANCE`** with tolerance and unit parameters.

Never swap `SDO_DISTANCE` for `ST_Distance` without checking SRID metadata, tolerance, units, and argument types.

### 24.6. SQLite and SpatiaLite

Vanilla SQLite lacks PostGIS-equivalent geospatial capabilities. **SpatiaLite** or custom extensions add geometry types, spatial indexes, and `ST_*` functions—always verify extension availability in the target runtime environment.

## 25. GeoJSON, WKT, and WKB: Common Formats Are Still Not Enough

Three widely used interchange formats:

- **GeoJSON:** JSON representation of geometries and features.
- **WKT:** text geometry serialization.
- **WKB:** compact binary geometry serialization.

WKT example:

~~~text
POINT (106.701 10.776)
~~~

GeoJSON example:

~~~json
{"type":"Point","coordinates":[106.701,10.776]}
~~~

When exchanging spatial payloads across systems, verify:
- How is SRID carried (inline EWKT/EWKB vs. external metadata)?
- Are Z/M dimensions preserved?
- Are polygon ring orientation and topological validity checked?
- Is coordinate decimal precision preserved?
- How are empty geometries, invalid polygons, and multipolygons handled?
- Does the target accept PostGIS EWKB/EWKT extensions?
- Is `ST_Transform` reprojection needed?

### 25.1. ST_SetSRID vs. ST_Transform

In PostGIS:
- `ST_SetSRID` only **labels existing coordinates** with an SRID.
- `ST_Transform` mathematically **reprojects coordinates** to another SRS.

If coordinates are stored in meters under a local projection, calling `ST_SetSRID(...,4326)` will never turn them into valid WGS84 degrees.

### 25.2. How Wrong Can Units Get?

A degree of longitude shrinks toward the poles and never equals a constant ground distance. Comparing `ST_Distance` on `geometry` 4326 (degrees) against `5000` thinking it means `5 km` breaks completely. Use `geography`, project into a suitable local metric CRS, or invoke geodesic distance functions.

## 26. Spatial Indexes and Topological Predicates

Spatial indexes differ fundamentally from plain B-trees over `latitude`/`longitude`:
- Engines use R-tree, GiST, SP-GiST, or grid/tessellation indexes.
- Bounding boxes provide fast coarse filtering.
- Exact predicates require a geometry **recheck** pass.
- Not every spatial function triggers spatial index usage.
- Invalid geometries can raise errors or yield wrong results.

Proper radius query pattern:
1. Prune candidates using bounding-box/spatial index.
2. Evaluate exact geodesic/projected distance against the radius.
3. Verify consistent SRIDs and units.
4. Sort by exact distance per business policy.

Never replace proper spatial radius queries with:

~~~sql
WHERE latitude BETWEEN ...
  AND longitude BETWEEN ...
~~~

and pretend it means "within radius." A bounding box returns square corners lying outside the circle.

## 27. Vector Embeddings and Approximate Search

Several engines/extensions add **`VECTOR`** types and similarity search for embeddings:
- PostgreSQL via the **pgvector** extension.
- Oracle **AI Vector Search** in supporting releases.
- SQL Server / cloud variants adding vector types in newer releases/previews.
- MySQL / HeatWave or derivative products with distinct vector features.
- SQLite via vector extensions, with no built-in universal API.

**There is no portable SQL `VECTOR` DDL or ANN index syntax that runs verbatim across all DBMSs.**

### 27.1. Contract Details You Must Lock Down

- Embedding dimensionality (384, 768, 1536, ...).
- Element precision (`float32`, `float16`, `int8`/quantized).
- Distance metric (cosine similarity vs. cosine distance, L2/Euclidean, inner product).
- Vector normalization rules.
- Top-k selection and tie-breaking.
- Approximate nearest neighbor (ANN) index type (HNSW, IVF, etc.).
- Recall vs. exact brute-force baseline.
- `NULL`, empty, zero-norm vectors, and mismatched dimensions.
- Embedding model version tracking.

### 27.2. Cosine Similarity vs. Cosine Distance

One engine returns **cosine similarity** (higher = closer), while another returns **cosine distance** (lower = closer). Keeping `ORDER BY DESC` unchanged across both completely inverts search results!

Never compare raw similarity/distance scores across engines using different metrics, normalizations, or quantization.

### 27.3. ANN Indexes Do Not Guarantee Exact Top-K

Approximate indexes trade small recall loss for latency and may return slightly different top-k neighbors depending on build parameters, graph structure, concurrency, and filters. Verify recall targets against exact search baselines when accuracy matters.

### 27.4. Portability Belongs in the Search Contract, Not Raw SQL

An application search interface can specify:

~~~text
search_similar(model_version, embedding, metric, top_k, filters)
-> ranked list of entity_id + score + index_version
~~~

Each dialect adapter encapsulates engine-specific vector operators and index hints, while tests verify end-to-end recall, ranking direction, and latency.

## 28. XML, hstore, Range, inet, and Hierarchy Types

Other extended types exhibit similar portability limits:

| Requirement | Engine-Specific Mechanism |
|---|---|
| XML querying | `XMLTABLE`, XQuery/XML methods, `XMLTYPE` per DBMS |
| Key/value maps | PostgreSQL `hstore`, JSON objects, EAV/relational tables |
| IP addresses | PostgreSQL `inet`/`cidr` with network operators |
| Date/time ranges | PostgreSQL `range`/`multirange` types and exclusion constraints |
| Hierarchy paths | SQL Server `hierarchyid`, Oracle `CONNECT BY`, recursive CTEs |
| Currency | Proprietary `MONEY` types vs. `DECIMAL` + currency code |
| Enum / Domain | PostgreSQL enum/domain, MySQL `ENUM`, `CHECK`/lookup tables |
| Cryptography | `pgcrypto`, `DBMS_CRYPTO`, AES functions, extensions |
| Graph queries | SQL/PGQ, graph extensions, or dedicated graph query languages |

### 28.1. PostgreSQL Range Types

PostgreSQL supports native ranges like:

~~~text
[2026-10-01,2026-11-01)
~~~

with containment/overlap operators, `EXCLUDE USING gist`, and GiST/SP-GiST indexes.

Porting to an engine without native range types requires:
- Explicit **`start_at`, `end_at`** columns.
- `CHECK (start_at < end_at)`.
- Consistent half-open `[start, end)` boundary convention.
- Transaction/locking or trigger/constraint checks to prevent overlaps.
- Explicit overlap/containment query predicates.

Never split a range into two columns and silently drop non-overlap invariants required by the domain.

### 28.2. inet / cidr

PostgreSQL `inet`/`cidr` natively normalizes IPv4/IPv6 addresses and supports subnet containment. Downgrading to `VARCHAR` loses:
- Canonical equality across equivalent IPv6 shorthand strings.
- Numeric subnet ordering (lexical sort differs from network order).
- Efficient CIDR containment indexing.

You must parse, canonicalize, and store fixed-width network representations or application-level logic explicitly.

### 28.3. XML

`XMLTABLE` exists across multiple DBMSs, yet XPath/XQuery coverage, namespace handling, strict schema typing, empty sequences, and XML indexing diverge sharply. If XML is core to your contract, build test fixtures covering namespaces, attributes, CDATA, empty elements, and large documents.

### 28.4. Hierarchy Types

SQL Server `hierarchyid` is not a plain string path. Porting to adjacency lists or materialized paths via recursive CTEs requires preserving:
- Parent-child foreign-key integrity.
- Cycle prevention.
- Sibling ordering.
- Subtree reparenting.
- Depth and path-encoding limits.
- Efficient descendant queries.

## 29. Other Extended Functions: Verify Before Relying on Them

Familiar-looking function names frequently diverge:

- **`JSON_OBJECT`, `JSON_ARRAYAGG`, `JSON_TABLE`, `JSON_TRANSFORM`**: capabilities, syntax, and `NULL` handling differ.
- **`STRING_AGG`, `GROUP_CONCAT`, `LISTAGG`**: syntax, ordering clauses, and string length limits differ.
- **`REGEXP_REPLACE`**: regex dialect, flags, and capture-group replacement syntax differ.
- **`DATE_TRUNC`, `TRUNC`, `DATETRUNC`**: argument order and return types differ.
- **`GENERATE_SERIES`**: native in PostgreSQL; newer/different functions or recursive CTEs elsewhere.
- **`UNNEST`**: native arrays vs. JSON arrays vs. lateral syntax vary.
- **`PERCENTILE_CONT` / `PERCENTILE_DISC`**: ordered-set vs. window syntax and precision rules differ.
- **Hash/crypto functions**: supported algorithms, binary vs. hex outputs, and key management differ.
- **UUID/GUID generators**: UUID version, randomness, and sort order differ.
- **Vector distance functions**: metric definitions and score direction differ.

### 29.1. LISTAGG vs. STRING_AGG

Concatenating SKU codes into one string:
- PostgreSQL uses `string_agg`.
- MySQL uses `group_concat`.
- SQL Server uses `string_agg` (in supporting versions).
- Oracle uses `listagg`.
- SQLite uses `group_concat`/`string_agg` depending on version and semantics.

Verify:
- Is `ORDER BY` included inside the aggregate for deterministic ordering?
- Are `NULL` values skipped or rendered?
- Can separators inside values corrupt downstream splitting?
- What happens on max length overflow—truncation or error?
- Does `DISTINCT` work consistently?

For structured data transfer, returning a **structured JSON/relational array** is far safer than joining strings with commas and splitting later when values themselves might contain commas.

## 30. Identical Function Names Can Return Different Types

| Domain | Variance to Test |
|---|---|
| JSON scalar | JSON value vs. native SQL scalar; `NULL`/missing behavior |
| Date arithmetic | `DATE`, `DATETIME`, `TIMESTAMP`, `STRING`, numeric, `INTERVAL` |
| `EXTRACT` epoch | Seconds vs. fractional seconds, precision/return type |
| `CAST` to `INT` | Overflow errors, truncation vs. rounding |
| Monetary `ROUND` | Half-up vs. half-to-even rounding, scale limits |
| String length | Byte count vs. code points vs. UTF-16 code units |
| String comparison | Case/accent sensitivity, trailing-space padding |
| Boolean checks | Native boolean vs. `BIT` vs. `TINYINT` |
| UUID formatting | Hyphens, uppercase/lowercase, byte order |
| Spatial distance | Coordinate degrees, projected meters, spheroid meters |
| Full-text rank | Arbitrary positive scores vs. negative BM25 ascending |
| Vector metric | Distance (ASC) vs. similarity (DESC), exact vs. ANN |

**Type equivalence must be proven via round-trip tests**, not assumed from matching DDL column names.

## 31. Unicode, Collation, and Vietnamese Edge Cases

Consider:

~~~text
Hoa
Hòa
Hoà
HOA
Hòa<space>
~~~

Visually identical characters can have distinct Unicode composed/decomposed (NFC/NFD) representations. Collations also vary in:
- Case sensitivity.
- Accent sensitivity.
- Trailing-space comparison rules.
- Language/locale sort rules.
- Sort ordering (`ORDER BY`).

### 31.1. Impact on UNIQUE Constraints

In Engine A, `UNIQUE(email)` may reject case variants as duplicates, while Engine B permits both rows. Migrating data valid on a case-sensitive source into a case-insensitive target **triggers `UNIQUE` collisions**, or vice versa.

### 31.2. Impact on JSON Keys

JSON object key matching is typically exact byte/code-point matching regardless of column collation—looking up `"Name"` misses `"name"` in many contexts. Keep JSON key canonicalization consistent across application and database layers.

### 31.3. Impact on Full-Text Search and Regex

Regex `\w`, case-insensitive matching, and full-text tokenizers handle Vietnamese text unevenly. Always include fixtures with:
- Vietnamese tone marks.
- Combining diacritics (NFD vs. NFC).
- `Đ` / `đ`.
- Multi-syllable words.
- Emoji and non-breaking/irregular whitespace.

## 32. Portability of NULL and Special Empty Values

Key traps to check:

**Oracle empty strings:** Oracle traditionally treats `''` as `NULL` in `VARCHAR2` columns. Migrating from PostgreSQL, SQL Server, MySQL, or SQLite—where `''` and `NULL` are distinct—silently collapses empty strings into `NULL`.

**JSON `null` vs. SQL `NULL`:** scalar extractors under lax mode frequently return SQL `NULL` for both missing keys and JSON `null`.

**Array `NULL` vs. empty array:** PostgreSQL native arrays and JSON arrays distinguish `NULL` from `[]`—never treat them as equal automatically.

**`EMPTY` geometry vs. `NULL`:** `POINT EMPTY` / `POLYGON EMPTY` is a valid geometry distinct from SQL `NULL` in many spatial engines, affecting distance and index behavior.

**Zero vector vs. `NULL` vector:** cosine similarity against a zero-magnitude vector can yield `NaN`, `NULL`, or errors depending on engine—test explicitly.

**Naive timestamps without offset:** `2026-10-03 10:00` is local wall-clock time, ambiguous without a timezone context.

**Never collapse distinct domain states into one default value** just to make a migration pass without business approval.

## 33. How Extended Functions and Types Affect Execution Plans

Logically equivalent queries can run fast on the source engine and crawl on the target because:
- PostgreSQL GIN indexes have no direct 1-to-1 drop-in on other engines.
- SQL Server indexes `JSON_VALUE` via persisted computed columns.
- MySQL uses generated columns or functional indexes for JSON paths.
- Oracle uses JSON search indexes and Oracle Spatial indexes.
- SQLite relies on expression indexes or FTS5 virtual tables.
- Wrapping indexed columns in functions blocks ordinary B-tree index seeks.
- Optimizer statistics quality for JSON paths varies across DBMSs.
- ANN vector indexes expose different recall/latency trade-offs.
- Spatial predicates rely on bounding-box index pre-filters plus rechecks.

### 33.1. Make EXPLAIN Part of Every Migration

Never validate a migration solely by comparing row counts. Always:
1. Run queries on both sample fixtures and production-scale datasets.
2. Inspect target engine execution plans.
3. Measure rows scanned vs. returned, logical reads, CPU, and latency.
4. Benchmark against real query mixes, not 10-row dev tables.
5. Account for index write overhead, storage size, and maintenance jobs.

### 33.2. Do Not Create Indexes Blindly

JSON path, spatial, FTS, and vector indexes carry substantial write and storage costs. Add indexes based on measured query frequency and real SLAs.

## 34. JDBC and ORMs: Bugs at the Type Boundary

Even when SQL succeeds, application mapping often breaks:
- PostgreSQL `uuid` returns `java.util.UUID` via `getObject()`.
- MySQL `CHAR(36)` returns `String`, while `BINARY(16)` returns `byte[]`.
- PostgreSQL `JSONB` maps to vendor `PGobject` or `String` depending on driver/ORM configuration.
- SQL Server JSON in `NVARCHAR` returns `String`.
- Oracle `JSON`, `XMLTYPE`, and `SDO_GEOMETRY` use Oracle-specific driver classes.
- SQLite dynamic typing causes `getObject()` to return runtime types based on cell affinity/value rather than strict DDL types.

### 34.1. Enforce Clean Domain Contracts in Application Code

Example domain model:

~~~java
public record OrderMetadata(
    String orderId,
    String customerId,
    java.time.Instant createdAt,
    java.math.BigDecimal amount,
    java.util.List<String> tags
) {}
~~~

The persistence adapter layer is responsible for:
- Reading and writing JSON per dialect.
- Parsing UUIDs consistently into `java.util.UUID` when required by contract.
- Converting timestamps into `Instant` in the right timezone.
- Mapping `DECIMAL` to `BigDecimal`, never lossy `double`.
- Preserving tag list non-nullability, order, and duplicate rules.
- Rejecting malformed JSON or unexpected types.

### 34.2. PreparedStatement and Extended Types

Never interpolate JSON paths or WKT strings via unescaped string concatenation. Bind typed parameters where drivers support them; for native/UDT types, use driver-specific wrappers (`PGobject`, `SQLData`, structs) strictly inside the persistence adapter.

### 34.3. Limits of ORM Abstractions

JPA/Hibernate and generic query builders do not transparently translate PostgreSQL JSONB operators, PostGIS spatial predicates, full-text ranking, or vector distances across five DBMSs. Most require custom dialect registrations or native SQL queries.

Keep architecture clean by **isolating dialect-specific SQL inside repository adapters**, never leaking vendor operators into business services.

## 35. Designing a Multi-DBMS Strategy

Three common architectural approaches:

### 35.1. Lowest Common Denominator

Stick to:
- Widely supported `VARCHAR`, `NUMERIC`, `DATE` with explicit constraints.
- Junction tables instead of native arrays.
- Lookup tables instead of proprietary `ENUM`s.
- Relational columns for keys and invariants.
- Core standard SQL across queries.

Pros: straightforward portability.  
Cons: forfeits specialized index/search acceleration and pushes extra work to application code.

### 35.2. Dialect-Specific Adapters

Define a clean domain repository interface:

~~~java
interface OrderSearchRepository {
    java.util.List<String> findOrderIdsBySku(String sku);
    java.util.List<String> findNearby(double latitude, double longitude,
                                      double radiusMeters);
}
~~~

Implement per engine:
- PostgreSQL adapter using `JSONB`/PostGIS.
- MySQL adapter using `JSON_TABLE`/MySQL Spatial.
- SQL Server adapter using `OPENJSON`/`geography`.
- Oracle adapter using `JSON_TABLE`/`SDO_*`.
- SQLite adapter using `json_each`/SpatiaLite if installed.

**Share the result contract, not identical SQL text.**

### 35.3. Controlled Vendor Commitment

If your product commits strictly to PostgreSQL:
- Leverage `JSONB`, GIN, PostGIS, and `pgvector` where genuinely valuable.
- Pin required extensions and minimum server versions explicitly.
- Write thorough integration tests against real PostgreSQL instances.
- Maintain clean canonical export formats (JSON text, WKT/GeoJSON, canonical UUID strings).
- Avoid falsely claiming database independence.

A well-tested single-DBMS architecture is often easier to maintain than a leaky lowest-common-denominator abstraction pretending to support five engines while only ever running on one.

## 36. Capability Matrix by DBMS and Version

Before starting implementation, verify every cell directly on your target server environment:

| Capability | PostgreSQL | MySQL | SQL Server | Oracle | SQLite |
|---|---|---|---|---|---|
| JSON extraction | `->`/`->>`, SQL/JSON funcs | `JSON_EXTRACT`/`->` | `JSON_VALUE`/`OPENJSON` | `JSON_VALUE`/`JSON_TABLE` | `json_extract`/`json_each` |
| JSON indexing | GIN / expression | Generated / functional / MV indexes | Computed columns / version-dependent JSON index | JSON search / function-based index | Expression / generated |
| Native arrays | Yes | Not equivalent | Not equivalent | Proprietary collections | JSON/text/BLOB/extension |
| UUID type | `uuid` | `CHAR`/`BINARY` common | `uniqueidentifier` | `RAW` common | `TEXT`/`BLOB` |
| Boolean | `boolean` | `BOOL`/`TINYINT` | `BIT` | Version-dependent | Affinity `0`/`1` |
| Regex | `~`, regex funcs | `REGEXP_LIKE` | Version/feature-dependent | `REGEXP_LIKE` | `REGEXP` needs custom func |
| Full-text | `tsvector`/`tsquery` | `FULLTEXT`/`MATCH` | FTS / `CONTAINS` | Oracle Text | FTS5 extension/build |
| Spatial | PostGIS extension | Spatial functions | `geometry`/`geography` | `SDO_GEOMETRY` | SpatiaLite extension |
| Vector | `pgvector` extension | Product/version-dependent | Version/product-dependent | AI Vector Search | Extensions |
| Timezone type | `timestamptz` | `TIMESTAMP`/`DATETIME` semantics | `datetimeoffset` | `TIMESTAMP WITH TIME ZONE` | `TEXT`/`REAL`/`INTEGER` |
| Generated/computed | Version-supported | Yes | Computed columns | Virtual/generated features | Version-supported |

This table is only an **orientation map**. Production matrices must add:
- Exact server version.
- Edition and licensing.
- Installed and enabled extensions.
- Storage engine and compile/build flags.
- Exact column data types.
- Required paths, functions, and operators.
- Verified test results.
- Fallback options.
- Indexing and runtime cost.

## 37. Classifying Code by Portability Dependency Level

Prioritize migration effort by dependency tier:

| Tier | Examples | Strategy |
|---|---|---|
| Low | Core `SELECT`, `JOIN`, `NUMERIC`, `VARCHAR` | Keep close to standard SQL |
| Medium | Date math, string aggregation, generated columns | Thin adapter + tests |
| High | JSON paths, native arrays, full-text search | Dialect adapters + DB-specific indexes |
| Very High | Spatial SRID/units, range exclusions, ANN vector search | Strict domain contract + dedicated test suites |
| Proprietary | Vendor binary formats, custom UDTs, extension internals | Canonical export formats, custom migration |

Dependency depth varies by usage: storing JSON purely as an opaque blob is far easier to migrate than querying deeply nested `JSONB` with custom operators and GIN indexes.

## 38. Architecture to Contain Extension Leakage

Recommended layering:

~~~text
API / Business service
         |
         v
Domain contract
- OrderId, CustomerId
- Instant, BigDecimal
- SearchFilter, Location
         |
         v
Repository interface
         |
         +-- PostgreSQL adapter
         |      JSONB, GIN, PostGIS
         |
         +-- MySQL adapter
         |      JSON_TABLE, generated index
         |
         +-- SQL Server adapter
         |      OPENJSON, geography
         |
         +-- Oracle adapter
         |      JSON_TABLE, SDO_*
         |
         +-- SQLite adapter
                json_each, FTS5/SpatiaLite if installed
~~~

Every adapter returns the **exact same domain types**. Never let business logic depend on PostgreSQL `jsonb` operators or vendor JDBC classes when true multi-DBMS support is required.

### 38.1. Feature Flags and Capability Detection

At application startup or migration preflight:
- Detect exact DBMS engine and version.
- Probe required extensions and features.
- Fail fast if a mandatory capability is absent.
- Or activate an explicitly tested fallback.
- Log the detected capability profile for observability.

Never rely solely on the product name string—capabilities differ dramatically across versions, editions, and compile flags.

### 38.2. Never Silently Degrade Functionality

If PostGIS is unavailable, falling back to bounding-box filtering returns points outside the true radius. If full-text search is unavailable, falling back to `LIKE '%term%'` alters matching semantics and hurts performance. Always surface **degraded behavior explicitly** rather than pretending fallbacks are equivalent.

## 39. Schema and Data Migration: A Verified Workflow

### Step 1 — Inventory

Catalog all:
- Extended column data types.
- Extension functions/operators inside views, procedures, triggers, indexes, and queries.
- `CHECK` constraints, generated columns, and partial/expression indexes.
- Extensions and UDTs.
- Custom JDBC/ORM type mappings.
- Downstream search, sync, audit, and reporting jobs.

### Step 2 — Lock Down the Business Contract

Define invariants explicitly:
- JSON missing `coupon` differs from JSON `null`.
- `OrderId` is a string preserving leading zeros.
- `createdAt` is a UTC instant.
- `Amount` uses exact `DECIMAL`.
- Locations use WGS84 lon/lat with distances in meters.
- Vietnamese full-text search follows an explicit accent policy.
- `tags` list order and duplicate rules are explicitly specified.
- Vector search specifies cosine distance and pinned `model_version`.

### Step 3 — Schema Mapping

Build explicit mappings:

~~~text
source_type -> domain_type -> target_type
source_null_semantics -> target_null_semantics
source_function -> target_function/query
source_index -> target_index
source_constraint -> target_constraint/validation
~~~

Never map columns one-by-one mechanically while ignoring the domain model.

### Step 4 — Canonical Export Formats

Prefer standardized, unambiguous interchange formats:
- UTF-8 JSON text with explicit schema version.
- Canonical hyphenated UUID strings, validating any binary byte-order conversion.
- ISO 8601 instants with explicit offset or `Z`.
- WKT / GeoJSON / WKB paired with explicit SRID metadata.
- Arbitrary-precision decimals serialized as strings if JSON number parsers risk precision loss.
- Relational export tables for normalized multi-valued attributes where appropriate.

### Step 5 — Transform and Validate

Check for:
- Malformed JSON.
- Duplicate JSON keys.
- String lengths in both bytes and characters.
- Decimal or sub-second timestamp truncation.
- Collation-induced `UNIQUE` collisions.
- Array element order and duplicates.
- Geometry validity and SRID alignment.
- Regex and FTS fixture equivalence.
- Quarantining records that cannot migrate safely.

### Step 6 — Load Target Inside Appropriate Batches/Transactions

Stage, validate, and import with idempotency. Never lump a multi-hour migration into one giant uncheckpointed transaction if operations require chunked recovery.

### Step 7 — Round-Trip Reconciliation

Verify parity across:
- Total row counts.
- Distinct business key counts.
- Canonical data hashes/comparisons.
- `NULL` and missing-value counts.
- `DECIMAL` sums.
- UTC timestamp instants.
- JSON field/path values.
- Array elements and order.
- Spatial coordinates and reference distances.
- Full-text fixture query results.
- Index utilization and latency.

### Step 8 — Cutover and Rollback Plan

Account for:
- Writes arriving between initial snapshot and cutover.
- CDC/delta replay idempotency.
- Two-way compatibility during rollback.
- How target-only features would degrade or export if rolling back to source.
- Freeze windows, monitoring alerts, and drift detection.

## 40. Differential Testing: Running Identical Fixtures on Two Engines

Run the exact same **logical fixtures** through adapters on Engine A and Engine B and compare **canonicalized outputs**.

Sample JSON fixtures:

~~~json
{"x": 7}
{"x": "7"}
{"x": null}
{}
{"x": [7]}
{"x": {"y": 7}}
{"x": true}
{"x": ""}
~~~

Each case exercises subtle type, null, missing, and container differences against the domain contract.

### 40.1. Do Not Compare Raw JSON Strings Blindly

These two objects:

~~~json
{"a":1,"b":2}
~~~

and:

~~~json
{"b":2,"a":1}
~~~

are semantically equivalent JSON objects yet differ byte-for-byte. If canonical serialization is required for signatures, apply standardized JSON canonicalization rather than comparing raw DBMS text outputs.

### 40.2. Numeric Precision

JSON numbers parsed through JavaScript/double precision can silently lose precision on large integers or high-scale decimals. Test:
- Integers beyond 53-bit exact IEEE-754 double range.
- Monetary decimals.
- Negative values, `0`, very small, and very large numbers.
- Formatting variations (`1`, `1.0`, `1e0`) if significant.

### 40.3. Timestamps

Test:
- Start and end of UTC calendar day.
- Start and end of local calendar day.
- DST spring-forward gaps and fall-back folds.
- Microsecond and nanosecond precision.
- `+07:00` vs. `Z` representing the same instant.
- Historical and far-future dates across supported ranges.

### 40.4. Spatial

Test:
- Swapped lat/lon coordinates.
- Coincident points (distance 0).
- Points roughly 5 km apart.
- Antimeridian (`±180°` longitude) crossings.
- Empty and self-intersecting invalid polygons.
- Mismatched SRIDs.
- Points sitting right on the radius boundary.

### 40.5. Full-Text and Vectors

Do not compare only the single top hit; compare expected relevant sets, precision/recall, and contract tolerances. For ANN vector search, record index type, version, embedding model version, and minimum acceptable recall.

## 41. Portability Fails If Collations Change Quietly

This query:

~~~sql
SELECT customer_id
FROM khach_hang
ORDER BY display_name;
~~~

is not guaranteed to return identical row order across two DBMSs with different collations. Reliable ordering requires:
- Explicit collation, case, and accent policies.
- Deterministic tie-breaking on a unique ID.
- Canonical sort keys where needed.
- Never relying on physical storage order without `ORDER BY`.

### 41.1. Unique Collisions During Import

If the source permits both `'Hoa'` and `'hoa'` as usernames while the target enforces a case-insensitive `UNIQUE` collation, import fails or merges accounts. **Surface conflicts for business resolution**—never silently drop or overwrite rows.

### 41.2. LIKE Prefixes and Regex

Changing collations alters `LIKE 'ha%'` matches. Regex engines follow different matching rules from SQL collations, and full-text tokenizers follow another layer entirely. Never treat a `LIKE` test as proof of regex or FTS equivalence.

## 42. High-Risk Type Conversions

| Source Type | Target Type | Risk |
|---|---|---|
| `JSONB` | Plain JSON text | Loss of binary representation; key order/duplicate differences |
| `VARCHAR` codes | `INTEGER` | Loss of leading zeros; non-numeric codes fail |
| Binary `UUID` | GUID string | Byte-order reversal, formatting, case |
| Native `Array` | Junction table | Loss of element order and duplicates |
| `TIMESTAMPTZ` | Local `datetime` | Loss of global instant and timezone context |
| `DECIMAL` | `FLOAT`/`DOUBLE` | Loss of exact decimal precision |
| Geometry 4326 | Un-tagged X/Y | Loss of CRS and degree/meter meaning |
| Geography distance | Geometry distance | Meters silently turn into degrees |
| FTS rank | `LIKE` match | Loss of word semantics and ranking |
| Vector distance | Vector similarity | Reversed top-k ranking |
| `ENUM` | Unconstrained `VARCHAR` | Invalid values allowed; altered sort order |
| Oracle `VARCHAR2` `''` | Non-Oracle text | Empty string vs. `NULL` conflation |
| `XMLTYPE` | Plain `TEXT` | Loss of XML validation and XML indexes |
| `inet`/`cidr` | `VARCHAR` | Loss of IPv6 normalization and subnet semantics |
| `range` type | Start/end timestamps | Loss of boundary inclusivity and non-overlap constraints |

Each conversion row needs **an explicit transformation rule and an automated test**, never ad-hoc fixes after cutover.

## 43. Case Study: Migrating an Order Events System with JSON and Locations

Suppose a company runs PostgreSQL and is migrating a module to SQL Server. The source table is:

~~~sql
-- PostgreSQL with the PostGIS extension:
CREATE TABLE order_event_pg (
    event_id UUID PRIMARY KEY,
    order_id VARCHAR(40) NOT NULL,
    payload JSONB NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL,
    location GEOGRAPHY(Point, 4326)
);
~~~

`GEOGRAPHY(Point,4326)` belongs to **PostGIS**, not core PostgreSQL.

Current queries:
1. Extract `customer.id` via `payload -> 'customer' ->> 'id'`.
2. Match events via `payload @> '{"status":"PAID"}'`.
3. Filter events by calendar date in `Asia/Ho_Chi_Minh`.
4. Find points within 5 km of a warehouse.
5. Expose events via Java JDBC and JSON APIs.

### 43.1. Do Not Start by Swapping Type Names

A superficial type table:

~~~text
UUID        -> UNIQUEIDENTIFIER
JSONB       -> NVARCHAR(MAX)
TIMESTAMPTZ -> DATETIMEOFFSET
GEOGRAPHY   -> GEOGRAPHY
~~~

leaves critical gaps unresolved:
- Do UUID bytes and string formatting match round-trip?
- Does `JSONB` differ in formatting from `NVARCHAR(MAX)`?
- How do `->`, `->>`, and `@>` translate?
- Is `CHECK (ISJSON(payload) = 1)` or native JSON enforced?
- Does `JSON_VALUE` conflate JSON `null` with missing keys?
- Does `DATETIMEOFFSET` store IANA zone names or fixed offsets?
- In what order does SQL Server `geography::Point` accept latitude/longitude?
- Does `STDistance` return meters for SRID 4326?
- What indexes replace PostgreSQL `JSONB` GIN and PostGIS GiST?
- What Java types do JDBC `getObject()` / `getString()` return?

### 43.2. Define a DB-Independent Data Contract

~~~text
event_id: canonical UUID, unique, stable
order_id: opaque string
payload: JSON document, schema_version=3
customerId: required nonblank string
status: one of NEW, PAID, CANCELLED
recordedAt: UTC instant, microsecond precision target
location: WGS84 [longitude,latitude], SRID 4326
nearbyRadius: meters
~~~

Microsecond precision is an illustrative contract target—verify that source, target, and JDBC driver actually preserve it, or define an explicit rounding/truncation rule.

### 43.3. JSON Query Adapter

PostgreSQL source:

~~~sql
SELECT event_id
FROM order_event_pg
WHERE payload @> '{"status":"PAID"}'::jsonb;
~~~

SQL Server target (storing JSON for `JSON_VALUE`):

~~~sql
SELECT event_id
FROM dbo.order_event
WHERE JSON_VALUE(payload, '$.status') = 'PAID';
~~~

These two are equivalent **only when `status` is a valid scalar string**; `JSONB` containment and `JSON_VALUE` are not equivalent in general. Test cases where `status` is an array/object, `null`, missing, or malformed, and build appropriate computed-column indexes.

### 43.4. Spatial Query Adapter

PostGIS source:

~~~sql
SELECT event_id
FROM order_event_pg
WHERE ST_DWithin(
    location,
    ST_SetSRID(ST_MakePoint(106.701, 10.776), 4326)::geography,
    5000
);
~~~

On SQL Server, use `geography` and `STDistance` with points built in **`latitude, longitude`** order, checking `<= 5000` in SRID meters, and verify spatial index creation and execution plans on target data.

### 43.5. Pre-Cutover Reconciliation

Verify:
- Event count and distinct `event_id` count.
- JSON schema, required keys, `null` vs. missing behavior.
- Canonical UUID round-trip.
- UTC instants before and after conversion.
- Events grouped onto `2026-10-03` in Vietnam time.
- Inclusion/exclusion at the 5 km boundary.
- JDBC driver types and JSON API responses.
- Execution plans and latencies on realistic scale.

**A migration can execute with zero errors and still misreport daily revenue or dispatch zones** if timezone and distance-unit semantics drift.

## 44. Case Study: Migrating Native Arrays to Relational Tables

Suppose PostgreSQL defines:

~~~sql
CREATE TABLE bai_viet (
    id BIGINT PRIMARY KEY,
    tags TEXT[] NOT NULL
);
~~~

Sample rows:

~~~text
id=1, tags=['sql','json','sql']
id=2, tags=[]
id=3, tags=['database',NULL]
~~~

Migrating straight into `PRIMARY KEY(post_id, tag)` cannot store **both `'sql'` elements** for post 1, nor can it store the `NULL` element if `tag` is part of the `PRIMARY KEY`.

### 44.1. Preserving Order and Duplicates via Position

~~~sql
CREATE TABLE bai_viet_tag_item (
    post_id BIGINT NOT NULL,
    vi_tri INTEGER NOT NULL,
    tag VARCHAR(60),
    PRIMARY KEY (post_id, vi_tri)
);
~~~

Rows become:
- `(1,0,'sql')`, `(1,1,'json')`, `(1,2,'sql')`.
- Post 2 has zero tag rows while still existing in `bai_viet`.
- Post 3 stores `(3,0,'database')`, `(3,1,NULL)` if contract permits `NULL` elements.

Reading back in order:

~~~sql
SELECT vi_tri, tag
FROM bai_viet_tag_item
WHERE post_id = :post_id
ORDER BY vi_tri;
~~~

The application reconstructs the array in exact order. If the source column also permitted `NULL` arrays (distinct from `[]`), track that distinction explicitly with a flag or metadata.

### 44.2. When Only a Unique Set of Tags Is Needed

If `tags` truly represents an unordered deduplicated set, `PRIMARY KEY(post_id, tag)` is clean and highly portable. Let **data semantics**, not source DDL syntax, guide the schema.

## 45. Case Study: Vietnamese Full-Text Search Across Two Engines

Requirement: search `"học cơ sở dữ liệu"` and return relevant articles. Source runs PostgreSQL text search; target runs MySQL `FULLTEXT` or SQLite `FTS5`.

### 45.1. Why You Cannot Just Swap @@ for MATCH

- Tokenizers segment Vietnamese syllables/compounds differently.
- Case and diacritic normalization rules differ.
- Stopword lists prune different words.
- Ranking algorithms and scales are incompatible.
- Quoted phrase syntax behaves differently.
- Minimum token length filters drop short tokens differently.
- Index visibility timing after writes differs.

### 45.2. Search API Contract

Specify:
- Keyword, phrase, or boolean query mode?
- Accent-sensitive or accent-folded?
- Case-sensitive or case-insensitive?
- `AND` across all tokens or `OR`?
- Ranking tie-breaker (ID or recency)?
- Expected precision/recall quality bar?
- Maximum latency SLA?
- Which fields are indexed and weighted?

### 45.3. Sample Fixtures

~~~text
A: Học SQL cơ bản và cơ sở dữ liệu
B: Cơ sở dữ liệu quan hệ và chỉ mục
C: Học tiếng Việt cho người mới
D: Hướng dẫn SQL nâng cao
E: hoc co so du lieu khong dau
~~~

Validate expected matching sets and ranking criteria against domain fixtures instead of asserting raw numeric scores match across engines.

### 45.4. LIKE Fallback Is Not Equivalent

`WHERE noi_dung LIKE '%cơ sở dữ liệu%'` requires contiguous substrings, misses out-of-order word matches, offers no relevance ranking, and cannot leverage standard B-trees with a leading wildcard. Always document both semantic and latency degradation if falling back to `LIKE`.

## 46. Common Mistakes and Fixes Table

| Mistake | Consequence | Fix |
|---|---|---|
| Assuming identical JSON type names mean identical semantics | Different storage/return types | Map explicitly & round-trip test |
| Copying PostgreSQL JSONB bytes to SQLite JSONB | Incompatible binary format | Export canonical JSON text |
| Conflating missing key with JSON `null` | Broken `PATCH` logic | Check path existence + JSON type |
| Assuming MySQL & SQLite `json_extract` return identical types | Driver mapping bugs | Test scalars, `null`, and objects |
| Copying PostgreSQL `@>` into MySQL | Syntax/semantic errors | Write dialect adapters |
| Unnesting arrays without tracking order | Lost list sequence | Extract ordinality/position |
| Converting arrays with duplicates into unique `(id, tag)` PK | Lost duplicate elements | Match true data contract |
| Blindly mapping UUID `RAW`/`BINARY`/strings | Swapped byte order / broken IDs | Validate canonical UUID round-trips |
| Assuming DBMS UUID generators share one version | Changed B-tree locality/order | Generate intended UUID version explicitly |
| Emulating `BOOLEAN` with `TINYINT` without `CHECK` | `2`/`7`/`99` accepted as truthy | Add `CHECK` or use native bool |
| Turning `ENUM` into unconstrained `VARCHAR` | Invalid states sneak in | Enforce via `CHECK` or lookup FK |
| Ordering `ENUM`-turned-`VARCHAR` alphabetically | Altered sort order | Store explicit sort rank column |
| Treating every `TIMESTAMP` as UTC | Off-by-timezone daily reports | Normalize instants & timezone rules |
| Treating `+07:00` offset as a full timezone | Missed DST rules | Store IANA zone ID when needed |
| Adding 24h for DST local days | Wrong 23h/25h day boundaries | Compute calendar boundaries in zone |
| Assuming Oracle `DATE` holds only a calendar date | Lost time-of-day component | Map date-time explicitly |
| Assuming matching regex function names share engines | Mismatched Unicode/classes | Test Unicode & edge-case fixtures |
| Assuming SQLite `REGEXP` works out of the box | Runtime errors | Register regex function/extension |
| Substituting `LIKE` for full-text search | Poor relevance & slow scans | Use FTS adapter per engine |
| Comparing raw FTS scores across engines | False mismatches | Validate acceptance result sets |
| Assuming `ST_Distance` always returns meters | Confusing degrees with meters | Check SRID & `geometry`/`geography` |
| Swapping lat/lon coordinates | Points land across the globe | Enforce named `Location` contract |
| Using `ST_SetSRID` instead of `ST_Transform` | Corrupted unprojected coords | Reproject properly with `ST_Transform` |
| Treating bounding-box filters as circular radius | False positives in corners | Follow up with exact distance check |
| Ignoring `ASC` vs. `DESC` for vector distance/similarity | Completely inverted top-k | Lock metric & sort direction in contract |
| Treating ANN vector search as exact top-k | Non-deterministic misses | Measure recall against exact baseline |
| Porting JSON index DDL verbatim | Full table scans at runtime | Design native DB-specific indexes |
| Testing only 10 sample rows | Hidden production slowdowns | Benchmark with `EXPLAIN` on large sets |
| Expecting ORMs to translate all extensions automatically | Runtime failures / wrong SQL | Isolate behind repository adapters |
| Validating migration only by row counts | Corrupted values/collations | Reconcile canonical hashes/values |
| Assuming identical-looking Unicode strings are byte-equal | `UNIQUE` import collisions | Test NFC/NFD normalization & collation |
| Using `CAST` to scrub dirty data | Silent coercion bugs | Validate and quarantine beforehand |
| Maintaining dual JSON + column sources of truth | Drifting inconsistent state | Define clear ownership / sync |
| Using silent fallbacks without alerts | Unnoticed quality degradation | Gate features and log capability |
| Failing to pin extension versions | Deployment surprises | Maintain explicit capability matrix |
| Migrating without a rollback path | Unrecoverable cutover failures | Plan CDC/export & rollback runbook |

## 47. Minimum Portability Test Suite

| Area | Cases to Test |
|---|---|
| JSON | Objects, arrays, scalars; valid vs. malformed syntax |
| JSON | Missing keys, JSON `null`, SQL `NULL` |
| JSON | Dotted/quoted keys, escaped strings, Unicode |
| JSON | Duplicate keys, huge integers, exact decimals |
| JSON | Set `null` vs. remove key |
| Array | Empty `[]`, `NULL` array, `NULL` elements |
| Array | Duplicate elements and preserved ordering |
| UUID | Canonical string/binary round-trip |
| UUID | Hyphens, letter case, endianness/byte order |
| Boolean | `TRUE`/`FALSE`/`NULL`, invalid integer rejection |
| Enum | Unknown values, adding new states |
| Time | UTC/offset/local conversions, DST transitions, sub-second precision |
| Time | Leap days, month-end boundary arithmetic |
| String | Vietnamese Unicode normalization (NFC vs. NFD) |
| String | Collation `UNIQUE` collisions, case/accent sensitivity |
| Regex | Flags, anchors, Unicode classes |
| Full-text | Tokenizers, stopwords, phrase matching |
| Full-text | Relevance ranking and tie-breaking |
| Spatial | SRID mismatches, `[lon, lat]` vs. `[lat, lon]` order |
| Spatial | 5 km boundary points, meter vs. degree units |
| Spatial | `EMPTY` and self-intersecting invalid geometries |
| Vector | Dimensions, distance metric, normalization |
| Vector | ANN recall vs. exact baseline, zero vectors |
| XML | Namespaces, attributes, empty elements |
| Range | Inclusive/exclusive bounds, non-overlap invariants |
| JDBC | `getObject()` runtime types and parameter binding |
| Performance | `EXPLAIN` plans, index usage, large fixtures |
| Operations | Exact extension/version/edition checks |
| Migration | Row counts, distinct business keys |
| Migration | Canonical value equality, quarantined invalid rows |
| Migration | Idempotent retries, rollback, CDC lag |
| Security | Least-privilege access, untrusted path/query injection |

## 48. Practice Exercises with Suggested Answers

These self-contained questions build on the concepts and examples in this lesson. Focus on reasoning about **semantics and dependency depth**, rather than memorizing function lists mechanically.

### Exercise 1 — Portability Basics

A `SELECT` using `JSON_VALUE` executes without error on two DBMSs. Is that enough to conclude they behave equivalently?

<details>
<summary>Answer</summary>

**No.** You must compare return data types, missing/`null` behavior, path modes, error handling, string length limits, collations, index usage, and exact versions.

</details>

### Exercise 2 — Five Compatibility Layers

Name the five layers that must be checked when porting extended types and functions.

<details>
<summary>Answer</summary>

**Syntax, storage types, semantics, application integration, and performance/operations.**

</details>

### Exercise 3 — JSONB Formats

Can PostgreSQL `JSONB` and SQLite `JSONB` exchange raw binary bytes directly?

<details>
<summary>Answer</summary>

**No.** They use completely different internal binary formats. Export canonical JSON text under an agreed contract and re-parse on the target.

</details>

### Exercise 4 — SQL NULL vs. JSON null

How does a SQL `NULL` payload differ from a JSON object containing `coupon: null`?

<details>
<summary>Answer</summary>

SQL `NULL` means the column holds no JSON document at all; a JSON object with `"coupon": null` is an existing document containing key `coupon` explicitly set to JSON `null`.

</details>

### Exercise 5 — Missing Key Semantics

Do JSON `{"coupon": null}` and `{}` always mean the same thing in a `PATCH` request?

<details>
<summary>Answer</summary>

**Not by default.** Contracts often treat `null` as "clear/delete field" and missing as "leave unchanged." Distinguishing them requires explicit path-existence checks.

</details>

### Exercise 6 — The String "null"

Is JSON `"coupon": "null"` equivalent to JSON `null`?

<details>
<summary>Answer</summary>

**No.** It is a JSON string holding the four characters `n-u-l-l`, not the JSON `null` literal.

</details>

### Exercise 7 — PostgreSQL JSON Scalar

What syntax extracts `customer.id` as text from a PostgreSQL `jsonb` `payload` column?

<details>
<summary>Answer</summary>

~~~sql
SELECT payload -> 'customer' ->> 'id'
FROM don_hang_payload;
~~~

</details>

### Exercise 8 — MySQL JSON Scalar

Write a MySQL query extracting `customer.id` as an unquoted string.

<details>
<summary>Answer</summary>

~~~sql
SELECT JSON_UNQUOTE(
    JSON_EXTRACT(payload, '$.customer.id')
)
FROM don_hang_payload;
~~~

</details>

### Exercise 9 — SQL Server JSON Scalar

Which function typically extracts a scalar value from JSON in SQL Server?

<details>
<summary>Answer</summary>

**`JSON_VALUE(payload, '$.customer.id')`** under appropriate column types and length/mode rules.

</details>

### Exercise 10 — SQLite json_extract Return Types

Why can you not assume SQLite `json_extract` returns the same type as MySQL `JSON_EXTRACT`?

<details>
<summary>Answer</summary>

SQLite returns native SQL `INTEGER`/`TEXT`/`REAL`/`NULL` for a single scalar path, whereas MySQL returns values under MySQL's JSON type semantics, affecting JDBC driver types and comparisons.

</details>

### Exercise 11 — JSON Array Unnesting

A JSON array `items` contains three elements. How many rows do `jsonb_array_elements` or `json_each` yield?

<details>
<summary>Answer</summary>

**Three rows** for that document if the path resolves to a valid array and no extra filters apply. Subsequent joins can multiply cardinality further.

</details>

### Exercise 12 — Dotted JSON Keys

Does `$.customer.name` always access a key literally named `"customer.name"`?

<details>
<summary>Answer</summary>

**No.** That path normally traverses nested object `customer` then key `name`. Accessing a literal dotted key requires DBMS-specific quoted/escaped key syntax.

</details>

### Exercise 13 — JSON Updates

`JSON_SET`, `JSON_MODIFY`, and `jsonb_set` all update JSON. Do they accept identical syntax and parameters?

<details>
<summary>Answer</summary>

**No.** Path syntax, value encoding, `null`/deletion semantics, return types, and behavior differ across engines.

</details>

### Exercise 14 — JSON Indexes

Can a PostgreSQL `GIN` index definition on `JSONB` be executed verbatim on SQL Server?

<details>
<summary>Answer</summary>

**No.** SQL Server uses different indexing mechanisms such as persisted computed-column indexes over `JSON_VALUE` or version-specific native JSON indexes.

</details>

### Exercise 15 — Native Arrays

Can a PostgreSQL `TEXT[]` column port directly to an identical native column type in MySQL?

<details>
<summary>Answer</summary>

**No shared native SQL `ARRAY` type exists with matching semantics.** Use a JSON array or normalized junction table after confirming ordering, duplicate, and `NULL` requirements.

</details>

### Exercise 16 — Array Duplicates

Does migrating array `['sql','sql']` into a table with `PRIMARY KEY(post_id, tag)` preserve all elements?

<details>
<summary>Answer</summary>

**No.** `PRIMARY KEY(post_id, tag)` rejects duplicate `'sql'` entries. To preserve duplicates and order, add a `position` column with `PRIMARY KEY(post_id, position)`.

</details>

### Exercise 17 — Empty vs. NULL Arrays

Should `[]` and `NULL` always be normalized into one value?

<details>
<summary>Answer</summary>

**No.** `[]` is a known empty list of zero items, whereas `NULL` can mean unknown or omitted. Let the data contract decide explicitly.

</details>

### Exercise 18 — Native UUID Types

Name the standard UUID storage approach in PostgreSQL, SQL Server, and SQLite.

<details>
<summary>Answer</summary>

PostgreSQL **`uuid`**, SQL Server **`uniqueidentifier`**, and SQLite typically **`TEXT` or `BLOB`** managed by the application or extensions.

</details>

### Exercise 19 — Oracle SYS_GUID

Does `SYS_GUID()` return a hyphenated UUID string matching PostgreSQL format?

<details>
<summary>Answer</summary>

**Not by default.** `SYS_GUID()` returns `RAW`; format/parse explicitly per canonical hyphenated UUID contract and test byte order.

</details>

### Exercise 20 — Binary UUID Conversions

Why should you not convert UUIDs into `BINARY(16)` by copying raw bytes blindly across APIs?

<details>
<summary>Answer</summary>

Endianness and binary field byte order can differ between APIs and DBMSs, producing different byte sequences for the same logical UUID. Always verify with round-trip fixtures.

</details>

### Exercise 21 — Boolean Emulation

Is MySQL `BOOLEAN` identical to PostgreSQL native `BOOLEAN`?

<details>
<summary>Answer</summary>

**No.** MySQL `BOOLEAN`/`BOOL` aliases `TINYINT(1)`; add `CHECK` constraints or validation to restrict values to `0`/`1`/`NULL` if required.

</details>

### Exercise 22 — ENUM Migration

What can silently break when converting a PostgreSQL `ENUM` column to plain `VARCHAR`?

<details>
<summary>Answer</summary>

You can lose **allowed-value validation**, declaration-order sorting, and type safety. Enforce domain values via `CHECK` or lookup FK and use explicit sort ranks.

</details>

### Exercise 23 — Timezone Calendar Dates

What UTC date and time corresponds to `2026-10-03T00:30:00+07:00`?

<details>
<summary>Answer</summary>

**`2026-10-02 17:30:00 UTC`**. The local calendar date can differ from the UTC calendar date.

</details>

### Exercise 24 — Offsets vs. IANA Zones

Is storing `+07:00` enough to know a location's full IANA timezone across every season?

<details>
<summary>Answer</summary>

**No.** An offset only captures the displacement at one moment; zone names, DST rules, and historical changes require storing an explicit IANA zone ID when needed.

</details>

### Exercise 25 — DST Boundaries

Why can filtering a local day by adding `24 hours` to UTC midnight fail?

<details>
<summary>Answer</summary>

Days with DST transitions can be 23 or 25 hours long. Compute midnight of the target day and midnight of the next day in the local timezone first, then convert both to UTC instants.

</details>

### Exercise 26 — Oracle DATE

Does Oracle's `DATE` type store only calendar dates without time?

<details>
<summary>Answer</summary>

**No.** Oracle `DATE` includes hours, minutes, and seconds, unlike `DATE` in engines such as PostgreSQL and SQL Server.

</details>

### Exercise 27 — INTERVAL Arithmetic

Does SQL Server's `DATEADD(day,7,...)` run verbatim on SQLite?

<details>
<summary>Answer</summary>

**No.** SQLite uses functions and modifiers such as `datetime('now','+7 days')`; verify return formatting and timezone behavior explicitly.

</details>

### Exercise 28 — SQLite REGEXP

Does SQLite `REGEXP` always work out of the box across every build?

<details>
<summary>Answer</summary>

**No.** It requires an application-registered `regexp()` function or loadable extension.

</details>

### Exercise 29 — Regex Class Parity

If two engines both provide `REGEXP_LIKE`, do `\w` and Unicode character classes behave identically?

<details>
<summary>Answer</summary>

**No.** Always test shorthand classes, Unicode escapes, flags, anchors, case/diacritic folding, and engine capabilities on real fixtures.

</details>

### Exercise 30 — Cross-Engine Full-Text

Can you replace PostgreSQL `@@ tsquery` with MySQL `MATCH ... AGAINST` and preserve identical rankings?

<details>
<summary>Answer</summary>

**Never guaranteed.** Tokenization, stemming, stopwords, query syntax, scoring scales, and indexing differ completely.

</details>

### Exercise 31 — Vietnamese FTS Fixtures

Why does full-text search for `"cơ sở dữ liệu"` require dedicated test fixtures?

<details>
<summary>Answer</summary>

Vietnamese compound-word segmentation, tone marks, Unicode normalization, and stopwords differ across engines, changing both match sets and relevance order.

</details>

### Exercise 32 — SRID Reprojection

Does `ST_SetSRID(geometry,4326)` convert projected meter coordinates into WGS84 degrees?

<details>
<summary>Answer</summary>

**No.** It only sets the SRID label; true coordinate conversion requires `ST_Transform` given an accurate source SRID.

</details>

### Exercise 33 — Geometry Distance Units

Does `ST_Distance` between two SRID `4326` `geometry` values always return meters?

<details>
<summary>Answer</summary>

**No.** Plain `geometry` distance uses the coordinate system's units (degrees for 4326). Use `geography` or a suitable metric projection for meters.

</details>

### Exercise 34 — Lat/Lon Parameter Order

Do PostGIS `ST_MakePoint` and SQL Server `geography::Point` accept coordinates in the same order?

<details>
<summary>Answer</summary>

**No.** `ST_MakePoint` expects `(longitude, latitude)` (X, Y), whereas SQL Server `geography::Point` expects `(latitude, longitude, srid)`.

</details>

### Exercise 35 — Spatial Bounding Boxes

Is a bounding-box filter equivalent to `"within a 5 km radius"`?

<details>
<summary>Answer</summary>

**No.** A bounding box merely retrieves rectangular candidates; you must follow up with an exact radius check to exclude corner points beyond 5 km.

</details>

### Exercise 36 — PostGIS Availability

Is PostGIS automatically active inside every PostgreSQL database?

<details>
<summary>Answer</summary>

**No.** It is an extension that must be installed on the server and enabled per database subject to permissions and versions.

</details>

### Exercise 37 — SQLite Spatial Support

Does vanilla SQLite include SpatiaLite spatial functions by default?

<details>
<summary>Answer</summary>

**No.** You need SpatiaLite or an equivalent enabled extension; verify the runtime environment.

</details>

### Exercise 38 — Vector Metric Direction

Database A returns cosine similarity (higher = closer), while Database B returns cosine distance (lower = closer). What happens if both keep `ORDER BY DESC`?

<details>
<summary>Answer</summary>

Results **completely invert**, placing the least similar vectors first! Always bind metric direction and sort order explicitly in the contract.

</details>

### Exercise 39 — Approximate Nearest Neighbor (ANN)

Does an ANN vector index guarantee exact top-k matches?

<details>
<summary>Answer</summary>

**Not by default.** Measure recall and latency tolerance against an exact baseline, and decide whether exact fallback or re-ranking is needed.

</details>

### Exercise 40 — Changing Embedding Dimensions

An app upgrades its embedding model from 768 to 1536 dimensions. Can it keep the existing vector column and index untouched?

<details>
<summary>Answer</summary>

Generally no—vector columns and indexes enforce fixed dimensionality. Version the model, provision compatible columns/indexes, re-embed, and re-verify metrics.

</details>

### Exercise 41 — Porting Range Types

Is splitting a PostgreSQL range into `(start_at, end_at)` sufficient to preserve non-overlap constraints?

<details>
<summary>Answer</summary>

**No.** You must explicitly enforce interval boundary rules (`start_at < end_at`, half-open `[start, end)`) plus locking/constraints or validation to preserve overlap invariants.

</details>

### Exercise 42 — IP Addresses as Strings

Does storing `inet`/`cidr` in `VARCHAR` preserve IPv6 equality and subnet containment queries?

<details>
<summary>Answer</summary>

**No.** Lexical string comparison fails on IPv6 shorthand variants and subnet CIDR ranges; parse, canonicalize, and apply explicit network logic.

</details>

### Exercise 43 — JSON Key Ordering Equality

Are two JSON objects with identical keys/values in different key order semantically different?

<details>
<summary>Answer</summary>

Usually not semantically—JSON objects are unordered maps—yet they differ byte-for-byte if exact signatures or raw audit hashes are required. Distinguish semantic equality from byte equality.

</details>

### Exercise 44 — Unicode UNIQUE Collisions

Source allows `'Hoa'` and `'hoa'`, while the target enforces case-insensitive `UNIQUE`. What happens during migration?

<details>
<summary>Answer</summary>

A **`UNIQUE` collision**. Flag and resolve conflicting business accounts explicitly rather than silently discarding rows.

</details>

### Exercise 45 — JDBC Driver Type Leakage

PostgreSQL returns `UUID` from `getObject()`, while MySQL `CHAR(36)` returns `String`. Should domain code call `getObject()` and branch on vendor types?

<details>
<summary>Answer</summary>

No if portability matters. Let the persistence adapter normalize both into the domain contract's `java.util.UUID`.

</details>

### Exercise 46 — Currency Precision

What risk arises when migrating `DECIMAL(14,2)` to `DOUBLE`?

<details>
<summary>Answer</summary>

Binary floating-point rounding corrupts decimal fractions, comparisons, and totals. Use `NUMERIC`/`DECIMAL` in SQL and `BigDecimal` in Java.

</details>

### Exercise 47 — Index Migration

Queries ran fast with a PostgreSQL `GIN` index on `JSONB`, but run slowly after migrating to MySQL. What are the steps to fix it?

<details>
<summary>Answer</summary>

Identify the hot JSON paths and predicates, inspect MySQL `EXPLAIN`, design generated columns + B-tree or functional/multi-valued indexes suited to MySQL, and benchmark write overhead vs. read latency.

</details>

### Exercise 48 — Runtime Capability Detection

An application supports multiple SQL Server versions. Should it assume native JSON or vector features exist everywhere?

<details>
<summary>Answer</summary>

**No.** Probe version, edition, compatibility level, and feature availability at startup; route through tested adapters/fallbacks or fail fast if mandatory features are absent.

</details>

### Exercise 49 — Schema Migration Scope

Why isn't migrating `JSONB` to `NVARCHAR(MAX)` just a column type rename?

<details>
<summary>Answer</summary>

You also have to migrate validation constraints, path syntax, `null`/missing rules, indexes, driver mappings, constraints, performance behavior, and canonicalized JSON semantics.

</details>

### Exercise 50 — Round-Trip Boundary Fixtures

Name three minimum edge-case groups to include when porting JSON + timestamps + UUIDs.

<details>
<summary>Answer</summary>

JSON missing/`null`/numeric precision; timestamp UTC offsets and sub-second precision; and UUID binary/string byte order—plus Unicode and invalid-input cases in practice.

</details>

### Exercise 51 — Portable Tag Modeling

An app needs deduplicated, unordered tags across five DBMSs. Which schema design fits best?

<details>
<summary>Answer</summary>

A relational junction table **`(post_id, tag)`** with `PRIMARY KEY` and `FOREIGN KEY` constraints rather than relying on native arrays—while still verifying charset/collation rules on `tag`.

</details>

### Exercise 52 — Intentional Vendor Lock-In

A team commits permanently to PostgreSQL and relies heavily on JSON containment queries. Must they avoid `JSONB` and `GIN` anyway?

<details>
<summary>Answer</summary>

**No.** Using `JSONB + GIN` as an intentional dependency is sensible when documented, version-pinned, integration-tested, and paired with clean canonical JSON export tooling if plans ever change.

</details>

### Exercise 53 — Non-Equivalent Fallbacks

When PostGIS is unavailable, an app substitutes a bounding box for a 5 km radius check and returns every match verbatim. What bug is this?

<details>
<summary>Answer</summary>

It returns **false positives** in the square corners outside the 5 km circle. Any fallback must recheck exact distance in application code or visibly report the degraded contract.

</details>

### Exercise 54 — End-to-End Migration Design

Outline a workflow to migrate PostgreSQL `JSONB`, `UUID`, `TIMESTAMPTZ`, `TEXT[]`, and PostGIS data to embedded SQLite.

<details>
<summary>Answer</summary>

1. Verify SQLite version/build, JSON functions, FTS5, and SpatiaLite availability.
2. Lock down contracts for JSON `null`/missing, UUID format, UTC instants, array ordering/duplicates, and SRID.
3. Export canonical JSON text, hyphenated UUIDs, UTC ISO-8601 instants, GeoJSON/WKT with SRID, and structured tags.
4. Map SQLite schema (`TEXT`/`BLOB`/`INTEGER`), junction tables or JSON arrays, expression indexes, and SpatiaLite geometries if available.
5. Build SQLite query adapters without copying PostgreSQL `JSONB`/PostGIS operators.
6. Run round-trip tests covering `null`, Unicode, precision, lat/lon order, 5 km boundary, and arrays.
7. Reconcile keys, row counts, canonical values, `EXPLAIN` plans, and latencies.
8. Prepare cutover, idempotent retries, and rollback procedures.

</details>

## 49. Extended Scenario Exercises

### Scenario A — Semi-Structured PATCH API

The API receives two payloads:

~~~json
{"customer":{"phone":null}}
~~~

and:

~~~json
{"customer":{}}
~~~

Requirement: the first payload must clear the phone number, while the second leaves it untouched.

**Challenge:** if an adapter only checks `JSON_VALUE(phone) IS NULL`, both states merge into one. You need explicit **path existence** checks and clear JSON `null` rules.

<details>
<summary>Solution Outline</summary>

- Check whether the `phone` key exists in `customer`.
- Absent → do not modify.
- Present with JSON `null` → clear / set `NULL` per contract.
- Present with string → validate and update.
- Keep `PATCH` semantics separate from dialect SQL in the adapter layer.
- Test missing, `null`, empty string `""`, literal string `"null"`, wrong types, and concurrent updates.

</details>

### Scenario B — Coordinate Order

An app searches places within 5 km of a warehouse using WGS84. PostGIS `ST_MakePoint` takes X/Y, while SQL Server `geography::Point` takes latitude/longitude.

<details>
<summary>Solution Outline</summary>

- Define an explicit domain record `Location(latitude, longitude)`.
- PostGIS adapter calls `ST_MakePoint(longitude, latitude)`.
- SQL Server adapter calls `geography::Point(latitude, longitude, 4326)`.
- Verify SRID and meter units.
- Test fixtures including points just inside and outside the 5 km boundary.
- Compare returned ID sets, execution plans, and latencies.

</details>

### Scenario C — Local Calendar Dates

Source uses PostgreSQL `timestamptz`; target uses MySQL `DATETIME`. Reports group orders by calendar day in `Asia/Ho_Chi_Minh`.

<details>
<summary>Solution Outline</summary>

- Represent timestamps as domain `Instant` values.
- Store UTC consistently inside MySQL `DATETIME`.
- Compute local day start and next-day start in `Asia/Ho_Chi_Minh`.
- Convert both boundaries to UTC instants and query with a half-open `[start, next_start)` predicate.
- Test local midnight edges, fractional seconds, and UTC-vs-local date boundary shifts.
- Verify sub-second precision and JDBC driver mapping.

</details>

### Scenario D — Vietnamese Search

An application exposes:

~~~text
searchArticles(query, language, limit) -> ranked article IDs
~~~

Source uses PostgreSQL text search; target uses SQLite `FTS5`.

<details>
<summary>Solution Outline</summary>

- Specify tokenizer/language rules explicitly, or document exact behavioral differences.
- Build fixtures covering Vietnamese diacritics, unaccented queries, case, phrases, and short tokens.
- Implement separate PostgreSQL and SQLite adapters.
- Align ranking direction (`DESC` vs. `bm25` `ASC`) and deterministic tie-breaking.
- Validate relevance against expected sets and latency SLAs rather than matching raw numeric scores.
- Ensure SQLite FTS5 virtual tables stay synchronized on article writes.

</details>

### Scenario E — Vector Ranking

The API currently exposes cosine similarity. The target engine returns cosine distance backed by an HNSW approximate index.

<details>
<summary>Solution Outline</summary>

- Normalize metric name and direction in the domain contract.
- Query distance with `ORDER BY distance ASC`.
- Verify vector dimension, model version, normalization, `NULL`s, and zero vectors.
- Measure ANN recall against an exact baseline, plus latency and tie-breaking.
- Track index version to detect drift after rebuilds.
- Never assert bit-identical ordering between approximate and exact search.

</details>

## 50. Pre-Commitment Multi-DBMS Checklist

- [ ] Documented exact DBMS, edition, version, build flags, and extensions.
- [ ] Written explicit contracts for `null`/missing, precision, collation, and types.
- [ ] Inventoried all extended types and functions across schemas and queries.
- [ ] Built fixtures for normal, boundary, and malformed inputs.
- [ ] Mapped every column through `source -> domain -> target`.
- [ ] Isolated JSON, spatial, FTS, and vector logic inside dialect adapters.
- [ ] Preserved equivalent `UNIQUE`, `FK`, and `CHECK` invariants.
- [ ] Designed DB-specific indexes and verified plans via `EXPLAIN`.
- [ ] Verified JDBC/ORM round-trip type mapping.
- [ ] Tested Unicode normalization, timezones/DST, and UUID byte order.
- [ ] Benchmarked performance on production-scale datasets.
- [ ] Verified transactions, concurrency, and idempotency.
- [ ] Prepared canonical export, cutover, and rollback runbooks.
- [ ] Added monitoring for query latency, errors, and data drift.
- [ ] Documented every fallback and any resulting feature degradation.

## 51. Summary Takeaways

1. **Standard SQL does not make extended data types or functions portable automatically.**
2. Shared type names can mask differences in **storage format, semantics, return types, `NULL` behavior, indexes, and driver mappings**.
3. **PostgreSQL `JSONB` and SQLite `JSONB` are binary-incompatible**; use standardized text interchange formats when migrating.
4. **SQL `NULL`, JSON `null`, missing keys, and `"null"` strings are four distinct states**; check path existence and types explicitly.
5. `JSON_EXTRACT`, `JSON_VALUE`, `JSON_TABLE`, `OPENJSON`, and `json_each` differ in syntax and output types.
6. Native `ARRAY`, `ENUM`, `range`, `inet`, `hstore`, `hierarchyid`, and custom types lack universal 1-to-1 equivalents.
7. **UUID/GUID** portability requires verifying bytes, canonical string format, version, byte order, and index locality.
8. **BOOLEAN and ENUM** emulations often require `CHECK` constraints or lookup tables to preserve validity.
9. **Timezone-aware timestamps** require separating instants, fixed offsets, IANA zone IDs, precision, and DST boundaries.
10. **Regex, collations, and full-text search** frequently diverge—especially with Vietnamese text and Unicode normalization.
11. **Spatial queries** depend critically on SRID, `[lon, lat]` vs. `[lat, lon]` order, units, and `geometry` vs. `geography`; degree distances are not meters.
12. **Vector search** requires locking down dimensionality, metric direction, normalization, and ANN recall targets.
13. **Supporting a syntax feature does not mean matching index acceleration exists**: inspect execution plans on realistic scale.
14. **JDBC/ORMs do not hide all dialect gaps**: use explicit domain types and repository adapters.
15. Real portability starts with a **clear data contract and semantic tests**, not renaming DDL types.
16. **Intentional vendor-specific extensions** are completely reasonable when version-pinned, tested, and paired with clean export paths.
17. Every migration demands round-trip fixtures, reconciliation checks, performance validation, and a rollback plan.
18. Before adopting any extended type or function, ask: **"What exact meaning does it capture, does the target engine share that meaning, and what happens on `NULL`, edge cases, indexes, and client drivers?"**

### Official Documentation to Consult

When implementing, always consult documentation for your **exact engine and version**:

- **PostgreSQL Documentation:** JSON Types and Functions; Arrays; UUID; Date/Time Types; Text Search; Expression Indexes; Range Types; Type Conversion.
- **PostGIS Documentation:** Geometry/Geography; SRID; `ST_Distance`; `ST_DWithin`; `ST_SetSRID`; `ST_Transform`.
- **MySQL Reference Manual:** JSON Data Type and Functions; `JSON_TABLE`; Spatial Types and Functions; Collations; `FULLTEXT`; Date/Time Types.
- **Microsoft Learn — SQL Server:** JSON Data; `JSON_VALUE`/`OPENJSON`/`JSON_MODIFY`; `uniqueidentifier`; `geometry`/`geography`; Full-Text Search; `datetimeoffset`; Collation.
- **Oracle SQL Language Reference:** SQL/JSON; JSON Data Type; Datetime; `XMLTABLE`; Collection Types; Regular Expressions; Conversion.
- **Oracle Spatial and Oracle Text Documentation:** `SDO_*`; Spatial Indexes; `CONTAINS`.
- **SQLite Documentation:** JSON Functions; JSONB; Datatypes; FTS5; Expression Indexes; Date/Time Functions; Application-Defined SQL Functions.
- **Java/JDBC Documentation:** `PreparedStatement`; `ResultSet`; `java.time`; `UUID`; `BigDecimal`; Vendor-specific mappings.

**Final message:** To achieve portable SQL, **preserve data semantics first, adapt syntax second, and benchmark performance last**. Seeing a query execute without syntax errors on a new database is only step one; a migration is trustworthy only once `NULL` semantics, timezones, Unicode, return types, indexes, and application mappings have all been verified end-to-end.
