# Relational, JSON, and Flexible Attribute Models: Query Cost

When designing data, three common representations exist: placing attributes in strongly typed relational columns, storing part of the data inside JSON documents, or using a flexible attribute model such as Entity-Attribute-Value (EAV). Each solves a different problem. Relational columns favor filtering, joining, constraints, and statistics; JSON helps store structures that vary by object type; EAV represents sparse or user-defined attribute sets. However, flexibility at the storage layer can translate into cost at the query layer.

In the **Data Modeling** chapter, this lesson analyzes relational, JSON, and flexible attribute models from a query-cost perspective. Its content aligns with the goal of the **DATABASE_PERFORMANCE** module: optimizing database performance based on workload measurement, execution plans, statistics, and data access paths. We will examine how where an attribute is stored affects predicates, indexes, JOINs, aggregations, updates, data size, and the optimizer's ability to estimate row counts.

No single model is best for all data. Sound decisions start with the workload: which attributes are frequently filtered and joined, which are display-only, how the data evolves, and what level of validation the system requires. A good design often combines models deliberately—keeping critical queried attributes in easily indexable forms and using flexible structures for what genuinely needs flexibility.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish relational, JSON/document, and EAV models by storage and query behavior.
- Explain how data types, NULLs, missing attributes, cardinality, and statistics affect the optimizer.
- Evaluate the costs of filtering, JOINs, sorting, grouping, and updating attributes stored in columns, JSON, or EAV.
- Choose appropriate indexes for relational columns, JSON paths, and attribute/value pairs.
- Identify when to extract a JSON path into a relational column or generated column.
- Understand why EAV queries often require multiple JOINs or GROUP BYs and how to design indexes for them.
- Design a hybrid model suited to both stable and dynamic attributes.
- Validate modeling choices using execution plans and representative read/write workload benchmarks.

## 1. Three Ways to Represent Data

### 1.1. Relational Model: Attributes as Typed Columns

In the relational model, each entity type is typically represented by a table; attributes have defined names and data types.

~~~sql
CREATE TABLE products (
    product_id   BIGINT PRIMARY KEY,
    name         VARCHAR(200) NOT NULL,
    category_id  BIGINT NOT NULL,
    price        DECIMAL(12, 2) NOT NULL,
    is_active    BOOLEAN NOT NULL,
    created_at   TIMESTAMP NOT NULL
);
~~~

Attributes such as `category_id`, `price`, and `is_active` have explicit types. The DBMS can type-check, enforce NOT NULL, CHECK, UNIQUE, and FOREIGN KEY constraints, collect per-column statistics, and use indexes directly.

Query example:

~~~sql
SELECT product_id, name, price
FROM products
WHERE category_id = 12
  AND is_active = TRUE
  AND price BETWEEN 100 AND 500
ORDER BY price;
~~~

Predicates map directly to columns. The optimizer can estimate row counts from statistics and consider composite indexes, single-column indexes, partition pruning, or scans.

The relational model generally fits data with stable structure, attributes frequently filtered/joined/sorted, and explicit integrity constraints.

### 1.2. JSON: Storing Part of the Attributes in Documents

JSON represents objects, arrays, scalars, and nested structures. For example, a product whose specifications vary by type:

~~~json
{
  "material": "aluminum",
  "dimensions": {
    "width_mm": 120,
    "height_mm": 80
  },
  "wireless": true,
  "supported_protocols": ["wifi", "bluetooth"]
}
~~~

This document can be stored in a JSON/JSONB column depending on the DBMS:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    name       VARCHAR(200) NOT NULL,
    category_id BIGINT NOT NULL,
    attributes JSON
);
~~~

The column type in this example is illustrative: MySQL uses `JSON`; PostgreSQL has both `JSON` and `JSONB`. The GIN examples below require the PostgreSQL column to be `JSONB`, so in PostgreSQL declare `attributes JSONB` if those indexes/operators are needed.

JSON fits when a set of attributes varies by product category or comes from external data sources. It avoids adding many sparsely used columns or altering schemas for every new attribute.

However, reading a JSON attribute typically requires path-extraction operators or functions. If that attribute is filtered frequently, an expression index, generated column, or appropriate JSON index mechanism is needed. Otherwise, the DBMS may have to read the document, extract the value, and then filter.

### 1.3. EAV: Storing Attributes as Rows

The Entity-Attribute-Value model stores each attribute as a row rather than a fixed column. For example:

| entity_id | attribute_name | value |
|---:|---|---|
| 101 | material | aluminum |
| 101 | width_mm | 120 |
| 101 | wireless | true |
| 102 | material | steel |
| 102 | capacity_l | 30 |

The EAV model can represent many entity types with varying attributes without changing the schema whenever a new attribute is introduced. It is useful in certain dynamic configuration systems, user-defined forms, or metadata with very sparse attribute sets.

In return, attributes become data inside rows. A query needing multiple attributes of the same entity may have to self-join the EAV table multiple times, use GROUP BY/HAVING, or pivot. Data types and constraints also become more complex if all values share a single text column.

### 1.4. High-Level Comparison

| Criterion | Relational Columns | JSON | EAV |
|---|---|---|---|
| Schema | Explicit, strongly typed | Document column, flexible internal structure | Attribute schema represented as data |
| Adding attributes | May require migration | Usually no column addition needed | Add attribute metadata, then insert rows |
| Filtering stable attributes | Directly on columns | Requires JSON path and appropriate index | Filter by attribute and value |
| JOINs | Natural via keys | Harder if keys sit inside documents | May require multiple self-joins |
| Types and constraints | Strong, explicit | DBMS-dependent, often requires extra checks | Must manage types/metadata separately |
| Indexes | B-tree and column-specific indexes | JSON index, expression, or generated column | Indexes on entity/attribute/value |
| Statistics | Usually thorough per column | Often limited on nested paths | Value distributions per attribute are harder |
| Reading one entity | Usually a clean set of columns | May fetch the entire document | May require reading many rows |
| Reading multiple attributes to filter | Standard predicates and JOINs | Multiple path extractions | Multiple JOINs or aggregations |
| Structural changes | Controlled migrations | Flexible at the document level | Flexible, but query logic grows complex |

This table describes general tendencies. Modern DBMSs may support JSON indexes, expression statistics, generated columns, or certain EAV optimizations. Check your version's capabilities and actual execution plans.

## 2. Workload Dictates Where Attributes Should Live

### 2.1. Classifying Attributes by Usage

Before choosing a model, list the attributes and classify them by workload:

- **Identifier attributes:** primary keys, business codes, tenant IDs, foreign references.
- **Frequently filtered attributes:** status, type, region, timestamps, numeric values in WHERE predicates.
- **Join attributes:** foreign keys or keys used to link tables.
- **Sorting/pagination attributes:** `created_at`, sequence, priority.
- **Aggregation attributes:** price, quantity, score, reporting dimensions.
- **Display attributes:** fetched solely for rendering, rarely filtered or joined.
- **Sparse/dynamic attributes:** category-specific specs, external metadata, or extension settings.

Attributes used in predicates, JOINs, ORDER BY, or GROUP BY typically need a representation that the DBMS can index and collect statistics on effectively. Display-only attributes may fit JSON better if the document is read alongside the entity and does not require frequent deep querying.

### 2.2. Query Frequency and Criticality

Do not base decisions on a single query. Collect:

- Query fingerprints and execution counts.
- Total time, p95/p99 latency, and CPU.
- Rows read/returned.
- Buffer reads, physical I/O, and temp spill.
- Number of JOINs or JSON path extractions.
- Attribute update frequency.
- Business criticality and accuracy requirements.

A JSON path filtered a few times a month may not need to be extracted into a column. But if a search API filters on that path thousands of times per second, extraction overhead and missing statistics can become a bottleneck.

### 2.3. Selectivity and Data Distribution

An attribute can be stored in any model, yet optimization potential still depends on selectivity and skew.

For example, a `status` attribute has three values, but 95% of records are `ACTIVE`. An index solely on `status` may have low selectivity. Combining `tenant_id` and `status` can help more if tenant is a mandatory predicate. With JSON, an expression index on the status path can help lookups, though the optimizer still needs adequate statistics.

If one value is very common while others are rare, test multiple representative parameter values. A plan that works well for a rare value may perform poorly for a common one.

## 3. Query Cost with Relational Columns

### 3.1. Filtering and Index Access

Predicates on strongly typed columns are straightforward to index:

~~~sql
SELECT product_id, price
FROM products
WHERE category_id = 12
  AND is_active = TRUE
  AND price >= 100;
~~~

A composite index can be evaluated:

~~~sql
CREATE INDEX idx_products_category_active_price
ON products (category_id, is_active, price);
~~~

The two equality conditions form the prefix; the range condition on `price` bounds the subsequent scan range. Final column order must account for other queries, cardinality, and `ORDER BY`.

Relational columns also enable the optimizer to use statistics to estimate row counts. When histograms and correlation statistics are up to date, the DBMS can choose more appropriately between an index scan and a sequential scan.

### 3.2. JOINs and Constraints

Relationships between tables are expressed with foreign keys:

~~~sql
CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL REFERENCES customers(customer_id),
    created_at TIMESTAMP NOT NULL,
    status VARCHAR(20) NOT NULL
);
~~~

JOINs use compatible key types and clear indexes:

~~~sql
SELECT o.order_id, c.customer_name
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id
WHERE o.status = 'PAID';
~~~

The optimizer can pick a nested loop with index lookup, hash join, or merge join depending on cardinality and access paths. UNIQUE/PRIMARY KEY constraints also supply uniqueness metadata to improve row estimates.

### 3.3. Aggregation and Statistics

Relational columns can be grouped or aggregated directly:

~~~sql
SELECT category_id, AVG(price)
FROM products
WHERE is_active = TRUE
GROUP BY category_id;
~~~

The DBMS can use a hash aggregate or sort/group aggregate. Statistics on `category_id` and `is_active` help estimate group counts and input row counts. If columns live deep inside JSON or EAV, extracting/assembling data prior to aggregation increases work.

## 4. Query Cost with JSON

### 4.1. Path Extraction

How an attribute is extracted depends on the DBMS. PostgreSQL JSONB example:

~~~sql
SELECT product_id
FROM products
WHERE attributes ->> 'material' = 'aluminum';
~~~

MySQL JSON example:

~~~sql
SELECT product_id
FROM products
WHERE JSON_UNQUOTE(JSON_EXTRACT(attributes, '$.material')) = 'aluminum';
~~~

Without an appropriate index, the DBMS may have to read many rows or documents, perform path extraction, and compare values. As documents grow larger, CPU and memory costs rise. A predicate on a JSON path does not automatically get the same access path as a regular B-tree column.

### 4.2. Data Types and Casting

JSON supports strings, numbers, booleans, null, arrays, and objects. When querying, pay attention to the return type of JSON operators or functions. A number stored as a string may need casting; lexicographical comparison differs from numeric comparison.

For example, `"100"` and `"20"` sort differently as strings than as numbers. When filtering by numeric ranges, ensure data types are consistent and the query expression yields the proper numeric type.

Distinguish among:
- Path does not exist.
- Path exists with JSON `null`.
- SQL `NULL` for the entire `attributes` column.
- Value has the wrong type or cannot be cast.

These cases have different semantics in JSON operators and can affect filter results.

### 4.3. JSON Indexes in PostgreSQL

PostgreSQL provides `JSONB` and operator classes for GIN. For example:

~~~sql
CREATE INDEX idx_products_attributes_gin
ON products USING GIN (attributes);
~~~

GIN with the default `jsonb_ops` operator class for JSONB supports a wider variety of operators than `jsonb_path_ops`. For containment queries:

~~~sql
SELECT product_id
FROM products
WHERE attributes @> '{"material":"aluminum"}';
~~~

You can consider:

~~~sql
CREATE INDEX idx_products_attributes_path
ON products USING GIN (attributes jsonb_path_ops);
~~~

`jsonb_path_ops` is typically smaller and well suited to certain containment queries, but does not support every JSONB operator offered by the default operator class, such as question-mark key-existence checks. Choose the operator class matching the exact operators used by your workload.

GIN does not always replace B-tree. If queries filter a single scalar path by equality or range and need `ORDER BY`, an expression B-tree index may be more suitable.

Expression index example:

~~~sql
CREATE INDEX idx_products_material
ON products ((attributes ->> 'material'));
~~~

The query must use a matching expression:

~~~sql
SELECT product_id
FROM products
WHERE attributes ->> 'material' = 'aluminum';
~~~

For numeric values, use a safe and consistent cast expression. If any document contains an invalid type, casting can fail; enforce document schema validation before relying on numeric expression indexes.

### 4.4. JSON Indexes in MySQL

MySQL can use generated columns to extract a JSON path into a typed column and index that column:

~~~sql
ALTER TABLE products
ADD COLUMN material VARCHAR(40)
    GENERATED ALWAYS AS (
        JSON_UNQUOTE(JSON_EXTRACT(attributes, '$.material'))
    ) STORED,
ADD INDEX idx_products_material (material);
~~~

Queries can filter on the generated column:

~~~sql
SELECT product_id
FROM products
WHERE material = 'aluminum';
~~~

Some MySQL versions support functional indexes on expressions, though supported types, expression limits, and optimizer matching depend on version. Generated columns make typing and indexing explicit, though `STORED` columns consume storage and are computed when data changes.

For frequently queried attributes, a generated column can serve as a stepping stone between flexible JSON and a relational model. Measure write overhead and index size.

### 4.5. JSON Paths, Statistics, and the Optimizer

The optimizer may lack detailed histograms for arbitrary nested paths. Without adequate statistics, row count estimates can be inaccurate. An expression index or generated column often surfaces the path as an expression/column on which the DBMS can collect clearer statistics.

When a plan chooses an unexpected scan, compare estimated rows against actual rows. Do not conclude JSON is slow just because one query lacks an index; nor should you assume GIN is always faster than B-tree. Evaluate operators, selectivity, query patterns, and observed results.

### 4.6. Document Size and Update Cost

A large JSON document may contain many attributes unneeded by a given query. Reading or transferring the entire document increases byte volume, memory usage, and network cost. Some DBMSs store large values out-of-page or use separate storage mechanisms; updating a document can generate additional writes, log volume, and row versions.

If a small attribute inside a large document changes frequently, measure update cost and lock contention on the row holding the document. JSON does not automatically provide independent per-key locking; locking and update mechanics depend on the DBMS and storage format.

## 5. Query Cost with EAV and Flexible Attributes

### 5.1. Basic EAV Structure

A simple design might consist of:

~~~sql
CREATE TABLE entity_attribute (
    entity_id     BIGINT NOT NULL,
    attribute_id  BIGINT NOT NULL,
    value_text    VARCHAR(500),
    PRIMARY KEY (entity_id, attribute_id)
);
~~~

A metadata table defining attributes:

~~~sql
CREATE TABLE attribute_definition (
    attribute_id BIGINT PRIMARY KEY,
    attribute_name VARCHAR(100) NOT NULL UNIQUE,
    value_type VARCHAR(20) NOT NULL
);
~~~

The primary key `(entity_id, attribute_id)` in this example assumes each entity has at most one value per attribute. If attributes are multivalued, add `value_id`/`ordinal` to the key and clearly define how values are counted, deduplicated, and ordered.

This model allows each entity to have a distinct set of attributes. However, because `value_text` is a string, numeric or date queries require casting or separate typed value columns/tables.

If all values are stored together as text, predicates like `value_text > '100'` compare lexicographically rather than numerically. Casting at query time burns CPU and complicates index usage. A production-grade EAV system must manage data types, validation, and type-appropriate indexes.

### 5.2. Filtering on a Single Attribute

Find products where `material = aluminum`:

~~~sql
SELECT entity_id
FROM entity_attribute
WHERE attribute_id = 10
  AND value_text = 'aluminum';
~~~

An index that can support this:

~~~sql
CREATE INDEX idx_eav_attribute_value_entity
ON entity_attribute (attribute_id, value_text, entity_id);
~~~

This column order helps when queries filter by `attribute_id` and `value_text` and then project `entity_id`. If the workload primarily fetches all attributes of a single entity, an index starting with `(entity_id, attribute_id)` or the existing primary key is more appropriate.

A single index rarely optimizes both access directions. Determine whether the primary access pattern is finding entities by attribute or fetching attributes by entity.

### 5.3. Filtering on Multiple Attributes Requires Self-Joins

Find products that have both `material = aluminum` and `wireless = true`:

~~~sql
SELECT m.entity_id
FROM entity_attribute AS m
JOIN entity_attribute AS w
  ON w.entity_id = m.entity_id
WHERE m.attribute_id = 10
  AND m.value_text = 'aluminum'
  AND w.attribute_id = 25
  AND w.value_text = 'true';
~~~

The EAV table is joined to itself to verify that both attributes belong to the same entity. With five conditions, the query may need multiple aliases/self-joins. The number of joins and intermediate cardinality grow with the number of predicates.

The optimizer must estimate value distributions per `attribute_id`. If an attribute has only a few common values or heavy skew, table-wide statistics on `value_text` may poorly describe the distribution within each `attribute_id`.

### 5.4. Filtering Multiple Attributes with GROUP BY/HAVING

Another approach is filtering matching attribute/value pairs and grouping by entity:

~~~sql
SELECT entity_id
FROM entity_attribute
WHERE (attribute_id = 10 AND value_text = 'aluminum')
   OR (attribute_id = 25 AND value_text = 'true')
GROUP BY entity_id
HAVING COUNT(DISTINCT attribute_id) = 2;
~~~

This requires ensuring each attribute has only one value per entity or that counting semantics are designed properly. If data allows multiple rows with the same `attribute_id`, `COUNT(DISTINCT)` counts distinct attributes but may require sorting/hashing. Check duplicate handling and constraints.

### 5.5. Cost of Fetching Many Attributes for Display

An entity with 20 attributes may require 20 EAV rows. To return a single-row shape, the application can pivot via conditional aggregation:

~~~sql
SELECT
    entity_id,
    MAX(CASE WHEN attribute_id = 10 THEN value_text END) AS material,
    MAX(CASE WHEN attribute_id = 25 THEN value_text END) AS wireless,
    MAX(CASE WHEN attribute_id = 31 THEN value_text END) AS capacity
FROM entity_attribute
WHERE entity_id IN (101, 102, 103)
GROUP BY entity_id;
~~~

This can be effective for small entity sets and a fixed attribute list. However, if the application needs many entities, many attributes, and high call rates, reading many rows, grouping, and pivoting can consume substantial CPU, memory, and I/O.

### 5.6. Indexing EAV for Both Access Directions

Two common patterns:

- Find entities by attribute/value: `(attribute_id, value, entity_id)`.
- Fetch all attributes of an entity: `(entity_id, attribute_id)`.

If multiple value types exist, you can split tables by type or use `value_number`, `value_date`, and `value_text` columns with a rule that only one is populated. This prevents comparing numbers/dates as strings, though schema and validation become more complex.

Do not index every attribute/value combination. Every index increases write cost and storage. Use query statistics to identify frequently queried combinations.

## 6. Hybrid Model: Relational Columns Plus JSON or Extended Attributes

A practical design often places core queried attributes in relational columns and extensible attributes in JSON.

Example:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    category_id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12, 2) NOT NULL,
    is_active BOOLEAN NOT NULL,
    attributes JSON
);
~~~

In this design:

- `product_id`, `tenant_id`, and `category_id` support identification, JOINs, and access partitioning.
- `price` and `is_active` serve frequent filtering/sorting.
- `attributes` holds category-varying specifications.
- Key paths can additionally be surfaced via generated columns or expression indexes.

The hybrid model avoids stuffing every attribute into relational columns while also avoiding pushing everything into JSON. It fits well when there is a stable core of attributes alongside a structurally evolving extension area.

### 6.1. When Should a JSON Path Be Promoted to a Column?

Consider promoting a path to a relational column or generated column when the attribute:

- Is frequently used in `WHERE` or `JOIN`.
- Requires `ORDER BY`, `GROUP BY`, or range queries.
- Has a data type needing strict validation.
- Requires `UNIQUE`, `NOT NULL`, `CHECK`, or `FOREIGN KEY`.
- Has cardinality/skew important to the optimizer.
- Appears across many queries and needs reliable statistics.
- Is part of a partitioning key or access policy.

If the path is display-only or rarely queried, keeping it in JSON may be more sensible. Query frequency and update cost determine the balance point.

### 6.2. Avoid Duplicating Without Synchronization Rules

If the same attribute is stored both in a relational column and in JSON, define which is authoritative. If the application updates one place and forgets the other, query results become inconsistent.

You can use a generated column derived from JSON if the DBMS supports it and semantics fit, or make the relational column authoritative and build the document at the application layer. Avoid two independently updated copies without a transaction or clear synchronization mechanism.

### 6.3. Document Boundaries

JSON fits well when attributes are typically read/updated together with a single entity and do not require repeated independent JOINs. If an array element has its own lifecycle, is referenced by other tables, or needs relational constraints, splitting it into a child table may be better.

For example, a product's image list can stay in JSON if it is strictly display metadata; however, if each image has processing states, ownership, history, and is queried independently, a `product_images` table may be a better fit.

## 7. Normalization, Denormalization, and JOIN Costs

### 7.1. Normalizing to Reduce Redundancy

Normalization splits data into tables by entity and relationship. It reduces duplicate updates and simplifies data constraints. In return, read queries need JOINs to reassemble information.

For example, storing `category_id` in `products` and category names in `categories` avoids repeating category names on every product. Queries needing the category name must JOIN, though key indexes and good statistics generally handle this efficiently.

### 7.2. Intentional Denormalization

If a very frequent query needs data from multiple tables and JOINs become a measurable bottleneck, you can store derived attributes or copies—for instance, storing `category_name_snapshot` on an order to preserve the category name at purchase time.

Denormalization can reduce JOINs, while introducing costs:

- Duplicated data and increased storage.
- Synchronization rules when source data changes.
- Writes potentially touching multiple places.
- Snapshot data having different semantics from current data.
- Caches and indexes on copies also requiring maintenance.

Denormalize only when workload measurements prove the benefit, and explicitly define the consistency model.

### 7.3. JSON Does Not Automatically Eliminate JOINs

Embedding related data inside a JSON document can reduce JOINs when reading an entire aggregate. However, if you need to filter across attributes of multiple entities, enforce relational integrity, or aggregate across relationships, JSON can make queries more complex. A large document may also force reading unneeded data.

Choose aggregate boundaries based on how data is read, written, and kept consistent. Do not embed all related data merely to avoid a JOIN.

## 8. Comparing Query Patterns

Suppose we need products with `material = aluminum` and `price` under 500.

### 8.1. Relational Attributes

~~~sql
SELECT product_id
FROM products
WHERE material = 'aluminum'
  AND price < 500;
~~~

You can create a composite index:

~~~sql
CREATE INDEX idx_products_material_price
ON products (material, price);
~~~

The optimizer can use an equality prefix on `material` and a range scan on `price`.

### 8.2. JSON Attributes

PostgreSQL:

~~~sql
SELECT product_id
FROM products
WHERE attributes ->> 'material' = 'aluminum'
  AND price < 500;
~~~

You can use an expression index on the `material` path, or GIN if queries use matching containment operators. If a range predicate on a JSON number is needed, cast safely and index the corresponding numeric expression.

MySQL can use a generated column `material` and index it. Queries should reference the generated column or an expression that the optimizer can match to a functional index.

### 8.3. EAV Attributes

~~~sql
SELECT p.product_id
FROM products AS p
JOIN entity_attribute AS a
  ON a.entity_id = p.product_id
WHERE a.attribute_id = 10
  AND a.value_text = 'aluminum'
  AND p.price < 500;
~~~

Needs an index on `(attribute_id, value_text, entity_id)` to locate entities first, plus an appropriate index on `products`. Adding a second attribute filter may require an additional self-join.

### 8.4. How to Evaluate

You cannot conclude that the relational model is always faster than JSON or EAV simply from counting JOINs in SQL. Compare:

- Actual rows and pages read.
- Number of JSON path extractions.
- Number of EAV self-joins or aggregations.
- Index usability and covering access.
- Accuracy of estimated rows.
- Intermediate data size.
- CPU, memory, temp I/O, and network bytes.
- Update and synchronization costs.

## 9. Write Cost and Consistency

### 9.1. Relational Columns

INSERT/UPDATE on relational columns can affect related indexes, constraints, and foreign keys. Explicit typing helps validation, though every extra index incurs write amplification. Updating a non-indexed column can be cheaper than updating an index key column, depending on the engine.

### 9.2. JSON Documents

An UPDATE modifying JSON may cause the DBMS to create a new row/document version, write log records, and update related expression or GIN indexes. If a key is indexed, changing it requires index maintenance. Partial document update support and actual write amplification depend on the DBMS; never assume changing one key always writes just a few bytes.

If documents are large and updated frequently, measure:
- WAL/transaction log bytes.
- Row/page writes.
- JSON index sizes.
- CPU spent serializing/parsing.
- Lock waits and transaction duration.
- Bloat or old-version cleanup overhead per engine.

### 9.3. EAV

An entity with 20 attributes may require 20 row INSERTs or UPDATEs. This increases row operations, index entries, log records, and multi-row locking potential. Updating one attribute touches just one EAV row, whereas reading an entire entity touches many rows.

EAV can reduce schema migrations while increasing row-level and index-level read/write amplification. Compare total row operations and transaction costs, not just the number of SQL statements.

### 9.4. Syncing Summaries and Derived Data

If creating derived columns, generated columns, summary tables, or JSON copies, specify what updates them and in which transaction. If updated asynchronously, the application must tolerate lag and include reconciliation mechanisms. If immediate consistency is required, design appropriate transactions and measure write costs.

## 10. Statistics and Optimizer Estimation

### 10.1. Relational Columns

DBMSs typically collect column statistics, histograms, distinct counts, and certain correlations. These metrics help estimate selectivity and cardinality. When data shifts rapidly, stale statistics can lead to poor plans.

### 10.2. JSON Paths

A nested path may not have independent statistics like a regular column. An expression index or generated column can enable the DBMS to gather statistics on the extracted value. This is helpful when the path is a critical predicate.

Check how your DBMS gathers statistics for expressions or generated columns and how frequently they update. An index aids access paths but does not guarantee every estimate is automatically accurate.

### 10.3. EAV and Per-Attribute Distributions

In EAV, the same `value_text` column stores values across many attribute types. A table-wide histogram mixes `material`, `status`, `color`, `region`, and other values together. The distribution of `value_text` is meaningless without conditioning on `attribute_id`.

The optimizer must estimate the combination of `attribute_id` and value. If the DBMS supports extended/multicolumn statistics, some estimates can improve, though correlated attribute/value statistics remain engine-dependent. Compare estimated vs. actual rows and check plans for both common and rare attributes.

### 10.4. Skew and Parameter Sensitivity

A flexible attribute can have a dominant common value. Querying `material = 'aluminum'` might match 70% of products, while `material = 'titanium'` matches 0.1%. The exact same SQL statement has vastly different index vs. scan costs depending on the parameter.

Benchmarks must cover multiple value groups. If the DBMS caches plans, check for parameter-sensitive plan behavior or product-specific recompile/plan-variant features. Never lock into a single plan tested against only one parameter value.

## 11. Choosing a Model by Query Pattern

| Need | Usually Suitable Model | Reason |
|---|---|---|
| Frequent filtering/joining/sorting on stable attributes | Relational columns | Direct indexes and statistics, explicit constraints |
| Storing varying metadata, mostly read with the entity | JSON | Flexible, avoids wide schemas with sparse columns |
| Searching by a few critical JSON paths | JSON + expression/generated index | Preserves flexibility while adding targeted access paths |
| Very sparse user-defined attribute sets | EAV with proper metadata and indexes | Avoids columns for every possible attribute |
| Many queries combining multiple EAV attributes | Consider promoting hot attributes to columns/indexed JSON | Avoids repeated self-joins and aggregations |
| Relationships with foreign keys and integrity rules | Relational model | Natural constraints and JOINs |
| Documents typically read/written as one aggregate | JSON or document model | Co-locates data commonly accessed together |
| Multi-dimensional reporting, continuous filtering/ranges/aggregates | Relational columns or dedicated analytical tables | Clear statistics and access paths |

This is initial guidance. The final model also depends on the DBMS, data characteristics, consistency guarantees, and rate of schema change.

## 12. Design and Verification Process

### Step 1: Collect the Workload

Use query statistics, slow query logs, and traces to identify which attributes are filtered, joined, sorted, grouped, and returned. Record frequencies, latencies, rows read, and write costs.

### Step 2: Map Attributes

For each attribute, record:

- Schema stability.
- Data type and constraints.
- Read/write frequency.
- Participation in WHERE/JOIN/ORDER/GROUP.
- Need for UNIQUE, FK, CHECK, or NOT NULL.
- Whether read with the entity or queried independently.
- Distinct value count and skew.

### Step 3: Choose Initial Representation

Place core attributes in relational columns. Keep rarely queried metadata in JSON where appropriate. Use EAV only when dynamic/sparse attribute requirements are strong enough and multi-attribute query costs are accepted.

### Step 4: Define Access Paths

Choose B-tree, GIN, or expression/generated indexes for JSON paths; choose entity/attribute/value indexes for EAV. For relational columns, evaluate equality, range, join, order, and covering needs. Do not create indexes before knowing the queries they serve.

### Step 5: Write Representative Queries

Test realistic queries: single-attribute filters, multi-attribute combinations, JOINs, aggregations, sorts, and updates. Test missing data, NULLs, invalid types, and duplicates.

### Step 6: Inspect Execution Plans

Compare estimated vs. actual rows, access paths, loop counts, buffer reads, JSON extractions, self-joins, sort/hash aggregates, temp I/O, and intermediate result sizes.

### Step 7: Benchmark Reads and Writes

Use the same data snapshot, parameters, cache state, and concurrency levels. Measure p50/p95/p99 latency, throughput, CPU, memory, I/O, log bytes, and lock waits. Include JSON/EAV updates and related relational column writes.

### Step 8: Evaluate the Full Workload

A model might speed up search queries while slowing down updates, synchronization, or other reports. Compare all critical query fingerprints and business transactions.

### Step 9: Monitor Post-Deployment

Track index usage, document sizes, EAV row counts, query latencies, and plan regressions. If workloads shift, re-evaluate which attributes should be promoted to columns or receive dedicated indexes.

## 13. End-to-End Example: Multi-Category Product Catalog

Suppose a store sells multiple product categories. Every product has `product_id`, `tenant_id`, `category_id`, `name`, `price`, and `status`. Electronics have `warranty_months`, `wireless`, and `protocol`; furniture has `material`, `width`, and `height`; groceries have `expiry_date` and `storage_temperature`.

### 13.1. Relational-Columns-Only Design

A single table can end up with many nullable columns:

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    category_id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    warranty_months INT,
    wireless BOOLEAN,
    protocol VARCHAR(40),
    material VARCHAR(40),
    width_mm INT,
    height_mm INT,
    expiry_date DATE,
    storage_temperature DECIMAL(5,2)
);
~~~

Advantages are clear filtering, constraints, and statistics. Disadvantages are that many columns apply to only a subset of product categories; the schema can become wide and require migrations when adding attributes. Nullable columns do not inherently cause slowness, though numerous sparse attributes can make schemas and application logic harder to manage.

### 13.2. Relational Core Plus JSON Design

~~~sql
CREATE TABLE products (
    product_id BIGINT PRIMARY KEY,
    tenant_id BIGINT NOT NULL,
    category_id BIGINT NOT NULL,
    name VARCHAR(200) NOT NULL,
    price DECIMAL(12,2) NOT NULL,
    status VARCHAR(20) NOT NULL,
    attributes JSON
);
~~~

Stable, frequently queried fields sit in columns; category-specific specs live in `attributes`. If the API frequently filters on `wireless`, you can add a generated column or expression index. If specs are only displayed when opening the detail page, indexing every path is unnecessary.

### 13.3. EAV Design

The `products` table holds core fields; extended attributes live in `entity_attribute`. Metadata can define data types and which categories allow which attributes.

When querying products with `material = aluminum` and `width_mm >= 100`, the system must look up both attributes, safely cast numeric values, and intersect `entity_id`s. If multi-attribute search runs frequently, self-joins and aggregations can multiply. Hot attributes may need promotion to columns or indexed JSON paths.

### 13.4. Workload-Driven Decision

Suppose 80% of product search queries filter by tenant, category, status, and price; 15% filter by `wireless` or `material`; and 5% only display metadata.

A reasonable design might:
- Place `tenant_id`, `category_id`, `status`, and `price` in relational columns.
- Store rare specifications in JSON.
- Create expression/generated indexes for `wireless` or `material` if measurements confirm they are hot predicates.
- Avoid EAV for attributes frequently combined in multi-condition filters if self-join costs outweigh flexibility benefits.

The 80/15/5 split is purely illustrative. Final decisions require actual query statistics and benchmarks, not illustrative ratios.

## 14. Common Mistakes

**Putting every attribute into JSON just to avoid migrations.** Frequently filtered and joined attributes lose clean access paths and statistics.

**Assuming JSON is always slow.** JSON can perform well when documents are read with the entity, structured cleanly, and critical paths are indexed.

**Using GIN for every JSON query.** GIN fits certain containment/key-existence operators; scalar equality, range filters, and `ORDER BY` may need an expression B-tree or generated column.

**Storing all EAV values as text.** Numeric/date comparisons can yield wrong semantics or require expensive casts. Data types must be managed.

**Assuming EAV reduces cost by avoiding column additions.** Multi-attribute queries can require multiple self-joins, GROUP BYs, and sorts/hashes.

**Stuffing all related data into one JSON document to avoid JOINs.** Independent queries, constraints, and partial updates can become much harder.

**Duplicating attributes in both columns and JSON without an authoritative source.** Copies can drift and produce inconsistent results.

**Indexing every JSON path or every EAV pair.** Indexes increase storage, cache pressure, and write costs.

**Benchmarking with only a single parameter value.** Skew can drastically alter execution plans and costs.

**Skipping execution plan inspection.** Identical SQL syntax can take very different access paths across DBMSs and versions.

## 15. Checklist for Choosing a Model and Optimizing Query Cost

- [ ] Have attributes been classified by filtering, JOIN, sorting, grouping, display, and update frequency?
- [ ] Have stable attributes requiring strict constraints been identified?
- [ ] Have query fingerprints, latency, rows read, and workload frequencies been measured?
- [ ] Have selectivity, cardinality, NULLs, missing paths, and skew been evaluated?
- [ ] Have relational columns been considered for hot queried attributes?
- [ ] If using JSON, have operators/paths and appropriate indexes been defined?
- [ ] If using EAV, are data-type metadata and entity/attribute/value indexes in place?
- [ ] Have required self-joins, GROUP BYs, and pivots been evaluated?
- [ ] Is an authoritative source defined if derived/duplicated attributes exist?
- [ ] Have document update costs, index maintenance, and multi-row EAV writes been measured?
- [ ] Have actual execution plans been inspected and estimated vs. actual rows compared?
- [ ] Have mixed read/write workloads been benchmarked with representative data and parameters?
- [ ] Have consistency, transactions, locking, and reconciliation capabilities been verified?
- [ ] Is there a plan to monitor and evolve the model as workloads change?

## Conclusion

Relational, JSON, and EAV models are data representation choices with distinct query characteristics. Relational columns fit stable attributes requiring filtering, JOINs, sorting, aggregation, and constraints. JSON fits structurally varying metadata, especially when usually read with the entity; frequently queried paths may require expression indexes, GIN, or generated columns depending on the DBMS. EAV fits highly dynamic and sparse attribute sets, though multi-attribute queries typically require self-joins, aggregations, and careful data-type management.

Actual cost depends on workload, selectivity, statistics, indexes, data sizes, update frequency, and concurrency. Keep hot queried attributes in a form the DBMS can filter and track statistics on effectively; use flexible structures where flexibility is truly needed; measure both reads and writes and inspect actual execution plans. A sound data model satisfies business semantics with measurable and controllable total workload cost.
