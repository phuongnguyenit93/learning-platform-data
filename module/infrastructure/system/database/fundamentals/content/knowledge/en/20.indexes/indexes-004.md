# Hash Indexes and Suitable Lookup Patterns

> **Chapter:** Indexes  
> **Module:** `DATABASE_FUNDAMENTALS` — building foundations in database management systems, relational and non-relational models, table structures, keys, integrity constraints, normalization, SQL, transactions, concurrency, indexing, connectivity, and data operations.  
> **Illustrative DBMS:** PostgreSQL. Other DBMSs may implement hash indexes and their limitations differently.

When an application frequently looks up a record using an equality comparison—such as looking up a user by identifier or finding an exact lookup key—a **hash index** is one structure that can be considered. It uses a hash function to map key values to a hash code, locating candidate entries without scanning the entire table.

However, a hash index **is not an index suitable for every search type**. In PostgreSQL, it supports equality (`=`), does not support range queries or key-ordered sorting, cannot be created as a unique index, and is restricted to a single column. Thus, it fits only specific, benchmarked equality-only workloads. For most common lookup needs, **B-tree remains the more flexible default choice**.

This lesson uses PostgreSQL to explain principles, limitations, creating hash indexes, reading execution plans, and choosing suitable lookup types.

## 1. Learning Objectives

After this lesson, you can:

1. Explain hash functions, hash codes, and how a hash index supports lookups.
2. Describe why two distinct values can produce the same hash code (**hash collision**).
3. Explain why PostgreSQL must recheck the actual value in the source row after finding candidates via a hash index.
4. State accurately which operations PostgreSQL hash indexes support and do not support.
5. Distinguish hash indexes from B-trees, hash joins, hash aggregates, and hash partitioning.
6. Create a single-column hash index and inspect execution plans using `EXPLAIN`.
7. Evaluate selectivity, lookup frequency, write overhead, and index size.
8. Understand why hash indexes do not enforce uniqueness and cannot replace `UNIQUE` constraints.
9. Choose between B-tree and hash index based on actual workloads rather than names or performance assumptions.
10. Monitor usage, maintenance, and deployment of indexes in operational environments.

## 2. What Are Hash Functions and Hash Indexes?

A **hash function** takes an input value and produces a fixed-size hash code. Simple illustrative example:

```text
hash("C001") -> 0x3A91...
hash("C002") -> 0x7B20...
```

This is purely illustrative notation, not output from PostgreSQL's actual hash function.

A **hash index** stores hashed key information alongside the corresponding row address. When a query searches `customer_code = 'C001'`, the DBMS computes the hash code for the target value, uses that code to locate candidate entries in the index, and then checks row data to confirm the condition.

```mermaid
flowchart TD
    A["Target value: C001"] --> B["Hash function"]
    B --> C["Hash code"]
    C --> D["Locate bucket / candidate entries"]
    D --> E["Read row in table"]
    E --> F{"Actual value equals C001?"}
    F -->|Yes| G["Return matching row"]
    F -->|No| H["Discard candidate due to collision"]
```

Core point: **a hash index locates candidates via hash code; the equality condition must still be verified against actual values**.

### 2.1. A hash function is not a hash index

- **Hash function:** transformation of a value into a hash code.
- **Hash index:** an index structure managed by the DBMS using a hash function and storing references to rows.
- **Hash join:** an algorithm executing a join by building a hash structure during query execution.
- **Hash aggregate:** an algorithm grouping rows using a hash structure.
- **Hash partitioning:** distributing rows across partitions based on hash values.

These concepts all employ hashing techniques yet solve different problems. Creating a hash index does not mean every `JOIN` or `GROUP BY` automatically uses that index.

## 3. Hash Collisions: Two Values Can Share a Hash Code

The input value space is usually vastly larger than the hash code space. Therefore, two distinct values can produce the same code:

```text
hash("C001") = H
hash("X999") = H
```

This is a **hash collision**. It does not mean data is ambiguous or query results are wrong. The DBMS must recheck the actual value:

- If the value in the row equals the target value, the row is returned.
- If only the hash code matches while the actual value differs, the row is discarded.

### 3.1. What does PostgreSQL store in a hash index?

A PostgreSQL hash index stores the 32-bit hash code of the key alongside the row-locating info (tuple identifier/TID). It does not store the full original value like a standard B-tree key.

Because the hash code is only a candidate-finding hint, queries must read rows from the heap to verify equality conditions. A hash index is a **lossy index**: multiple values can share a hash code, so actual data must be rechecked.

### 3.2. What do collisions affect?

Collisions do not cause incorrect equality results, but they can force the DBMS to inspect extra candidate rows. When many values share the same hash code or a bucket contains many entries, reads and rechecks can increase.

Do not evaluate hash indexes simply with "hashing looks up fast." Actual performance depends on data, selectivity, row counts, cache, heap fetch cost, key distribution, and write workload.

### 3.3. Do not use hash codes as unique identifiers

A hash code can collide across different values. Thus, never rely on a 32-bit hash value as unique proof that two business keys are identical. When identifiers are needed, use keys with proper uniqueness constraints; when detecting duplicates, compare actual values and use a `UNIQUE` constraint.

## 4. Which Lookup Patterns Does a PostgreSQL Hash Index Support?

PostgreSQL hash indexes support **equality comparisons** on the indexed column. Example:

```sql
SELECT customer_id, full_name
FROM customers
WHERE customer_code = 'C001';
```

If `customer_code` has a suitable hash index, the planner can consider using it for `=`.

The following queries are not supported by hash indexes the way B-tree supports them:

```sql
-- Greater/less-than comparisons
SELECT * FROM customers
WHERE customer_code > 'C100';

-- Range queries
SELECT * FROM customers
WHERE customer_code BETWEEN 'C100' AND 'C200';

-- Sorting by key
SELECT * FROM customers
ORDER BY customer_code;

-- Prefix matching
SELECT * FROM customers
WHERE customer_code LIKE 'CUS-%';
```

Hash indexes do not store ascending/descending order of key values, so they cannot locate contiguous ranges or return rows in key order.

### 4.1. Equality is the essential condition

Examples matching the operator type:

- `customer_id = 1001`
- `external_code = 'CUS-00042'`
- `device_key = 'device-abc'`
- `tenant_token = 'token-value'`

These are examples of equality comparisons; they **do not automatically prove** a hash index is a good choice. Selectivity, frequency, update overhead, and comparison against B-tree must still be evaluated.

### 4.2. Do not confuse equality with every query having WHERE

A query containing `WHERE` is not guaranteed to use a hash index. Conditions using `<`, `>`, `BETWEEN`, `LIKE`, computed expressions, or functions on the column require matching operators/index structures. Look at the operator the planner must evaluate, not just whether SQL contains `WHERE`.

## 5. Limitations of PostgreSQL Hash Indexes

A PostgreSQL hash index has important limitations:

| Characteristic | PostgreSQL hash index |
|---|---|
| Equality with `=` | Yes |
| Range queries `<`, `>`, `BETWEEN` | No |
| Ordering support `ORDER BY` | No |
| Key-order prefix search | No |
| Unique index | No |
| Multi-column index | No; PostgreSQL hash indexes are single-column |
| Index-only scan | Not supported |
| Rechecking actual value | Required because hash codes can collide |

**Do not create a hash index to replace a UNIQUE constraint.** A hash index cannot guarantee each key value appears only once.

### 5.1. Hash indexes do not replace primary keys

Example:

```sql
CREATE TABLE app_users (
    user_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    external_code TEXT NOT NULL,
    full_name TEXT NOT NULL
);
```

The primary key `user_id` is enforced by PostgreSQL using a unique B-tree index created by the `PRIMARY KEY` constraint. If equality lookups on `external_code` are needed, a hash index can be tested as an additional option; if business rules forbid duplicate codes, add an appropriate `UNIQUE` constraint / unique B-tree index:

```sql
ALTER TABLE app_users
ADD CONSTRAINT uq_app_users_external_code
UNIQUE (external_code);
```

This constraint enforces uniqueness in the database, even under concurrent write transactions. A hash index does not serve that role.

## 6. Hash Index vs. B-Tree: Comparison by Lookup Pattern

B-tree is the most common access method and usually the first choice. It supports equality, order comparisons, range queries, and sorting. Hash index supports only equality.

| Need | Hash | B-tree |
|---|---:|---:|
| `column = value` | Yes | Yes |
| `column < value` / `> value` | No | Yes |
| `BETWEEN` | No | Yes |
| `ORDER BY column` | No | Yes |
| Prefix lookup with suitable pattern/operator class | No | Possible |
| Unique constraint/index | No | Yes |
| Multiple columns in one index | No | Yes |
| Index-only scan in PostgreSQL | No | Possible, if conditions allow |
| Stores key order | No | Yes |

### 6.1. B-tree is usually more flexible

A B-tree on `customer_code` can serve both:

```sql
WHERE customer_code = 'C001'
```

and:

```sql
WHERE customer_code >= 'C100'
  AND customer_code < 'C200'
ORDER BY customer_code;
```

A hash index fits only equality checks. If the workload may grow to include range filtering, sorting, or prefix searches, B-tree helps avoid maintaining a second index type.

### 6.2. Is a hash index always faster than B-tree for equality?

No. There is no rule that hash indexes are always faster or smaller than B-trees for every equality query. Actual cost depends on:

- Row count and key size.
- Selectivity of the condition.
- Value distribution and number of candidates to recheck.
- Read frequency and write/update frequency.
- Cache, memory, storage speed, and execution plan.
- PostgreSQL version, operator class, and data type.

Consider hash indexes only when workloads are predominantly equality-only and benchmarks on representative data prove enough benefit to justify operational cost.

## 7. Creating a Hash Index in PostgreSQL

Syntax:

```sql
CREATE INDEX index_name
ON table_name
USING HASH (column_name);
```

Example:

```sql
CREATE INDEX idx_app_users_external_code_hash
ON app_users
USING HASH (external_code);
```

Rules to remember:

1. The data type must have a matching hash operator class.
2. PostgreSQL hash indexes are created on a **single column**.
3. Do not include the `UNIQUE` keyword for hash indexes.
4. Hash indexes serve equality, not sorting/ranges.
5. Creating an index does not guarantee the planner will pick it for every query.

### 7.1. Verify the index exists

```sql
SELECT
    indexname,
    indexdef
FROM pg_indexes
WHERE schemaname = current_schema()
  AND tablename = 'app_users';
```

The `indexdef` column reports the access method, e.g., `USING hash` or `USING btree`.

### 7.2. Check data types

PostgreSQL requires a hash function compatible with the data type's equality operator. Common built-in types like `integer`, `bigint`, and `text` have appropriate support. For custom data types, the operator class / hash support function must guarantee that **if two values are considered equal, their hash codes must also be equal**.

If equality rules and the hash function are inconsistent, the index may fail to return the correct candidate set. Do not author custom operator classes for custom types without fully understanding PostgreSQL's contract.

## 8. Lab: Generating Enough Data to Inspect Plans

The goal is to compare one table with a hash index and one table with a B-tree index on identical data. Run this in a separate learning database.

### 8.1. Create two tables with identical data

```sql
DROP TABLE IF EXISTS hash_lab_hash;
DROP TABLE IF EXISTS hash_lab_btree;

CREATE TABLE hash_lab_hash (
    id BIGINT NOT NULL,
    lookup_key TEXT NOT NULL,
    payload TEXT NOT NULL
);

INSERT INTO hash_lab_hash(id, lookup_key, payload)
SELECT
    g,
    'USR-' || lpad(g::TEXT, 6, '0'),
    repeat('x', 40)
FROM generate_series(1, 100000) AS g;

CREATE TABLE hash_lab_btree (
    LIKE hash_lab_hash INCLUDING ALL
);

INSERT INTO hash_lab_btree
SELECT * FROM hash_lab_hash;
```

Each table has 100,000 rows. `lookup_key` holds distinct values in this dataset; `payload` simulates data columns needing to be returned.

### 8.2. Create the two index types

```sql
CREATE INDEX idx_hash_lab_hash_lookup
ON hash_lab_hash
USING HASH (lookup_key);

CREATE INDEX idx_hash_lab_btree_lookup
ON hash_lab_btree
USING BTREE (lookup_key);

ANALYZE hash_lab_hash;
ANALYZE hash_lab_btree;
```

Now both tables have identical data yet different access methods.

### 8.3. Equality lookup via hash index

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, payload
FROM hash_lab_hash
WHERE lookup_key = 'USR-042000';
```

The planner may choose an `Index Scan` using `idx_hash_lab_hash_lookup`. The expected result is one row with `id = 42000`. If the planner picks `Seq Scan`, read section 9 before concluding the index is broken.

### 8.4. Equality lookup via B-tree

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, payload
FROM hash_lab_btree
WHERE lookup_key = 'USR-042000';
```

The planner may pick `Index Scan` using `idx_hash_lab_btree_lookup`. Both queries look up an equal value; the difference lies in index structure and planner-estimated costs.

### 8.5. Reading execution plans

Fields to inspect:

- **Scan type:** `Index Scan`, `Bitmap Index Scan`, `Bitmap Heap Scan`, or `Seq Scan`.
- **Index Cond:** condition pushed into index access.
- **Recheck Cond:** condition needing re-verification at the heap in certain lossy scans, especially visible in bitmap scans.
- **Rows:** estimated and actual row counts.
- **Buffers:** number of blocks hit/read.
- **Execution Time:** elapsed time of the measured run.

A hash index must recheck actual values due to collisions. Exact plan output may display the recheck step differently depending on scan type; do not expect a fixed `EXPLAIN` line across every version or dataset.

### 8.6. There is no single fixed plan for every machine

The planner decides based on statistics, costs, and configuration. With small tables, hot caches, or conditions returning many rows, `Seq Scan` can be cheaper than an index scan. That is not a bug.

You may experiment with discouraging `Seq Scan` in a lab session to observe the index, but do not use `enable_seqscan = off` as a production tuning technique. Keep default planner choices to evaluate real planner decisions.

## 9. Why Might the Planner Not Choose a Hash Index?

The existence of an index does not mean every equality query uses it.

The planner may choose `Seq Scan` when:

- The table is small and sequential reads are cheaper.
- The condition has low selectivity and returns many rows.
- Statistics are stale or do not reflect data distribution.
- Parameter/operator types do not match the index's operator class.
- Functions or casts on the column prevent the expression from matching the index.
- Heap fetch and recheck costs outweigh the benefit of index access.

### 9.1. Update statistics

After loading large amounts of data or changing distributions significantly, run:

```sql
ANALYZE hash_lab_hash;
ANALYZE hash_lab_btree;
```

In operations, autovacuum/analyze usually manages statistics; DBAs should check when the planner severely misestimates row counts.

### 9.2. Conditions must match data types

If `lookup_key` is `TEXT` yet the application wraps the column in another expression, e.g.:

```sql
WHERE lower(lookup_key) = 'usr-042000'
```

an index on `lookup_key` will not necessarily work for the expression `lower(lookup_key)`. A different expression/index design may be required. Do not arbitrarily cast columns and expect the original hash index to always be used.

### 9.3. Selectivity matters

If a column has only a few values repeated across most of the table, an equality query may return a huge number of rows. An index does not make the volume of data to read disappear. Check actual row counts and selectivity before deciding on an index.

## 10. Testing Limits: Ranges and ORDER BY

Hash indexes support only equality. Use the B-tree table to observe a range query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, lookup_key
FROM hash_lab_btree
WHERE lookup_key >= 'USR-042000'
  AND lookup_key < 'USR-042100'
ORDER BY lookup_key;
```

B-tree can use key order to locate the range and return data in appropriate order.

Try the same condition on the hash table:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, lookup_key
FROM hash_lab_hash
WHERE lookup_key >= 'USR-042000'
  AND lookup_key < 'USR-042100'
ORDER BY lookup_key;
```

The hash index has no range operator or ordering to serve this condition; the planner must pick another access path, typically `Seq Scan` followed by a sort if needed.

### 10.1. Prefix search

```sql
SELECT id, lookup_key
FROM hash_lab_btree
WHERE lookup_key LIKE 'USR-042%';
```

B-tree's ability to support prefix patterns depends on collation/operator class and query phrasing. Hash indexes do not support prefix searches because they do not store key value order. If an application needs substring or full-text search, look at other appropriate tools/indexes rather than trying to use a hash index.

## 11. Hash Indexes Do Not Enforce Uniqueness

A hash function can produce the same code for two distinct values. By itself, a hash index cannot replace uniqueness checks on actual values.

Conceptually invalid:

```sql
-- Hash indexes cannot be unique indexes.
CREATE UNIQUE INDEX idx_unique_hash
ON app_users USING HASH (external_code);
```

PostgreSQL does not support unique hash indexes. If business rules require `external_code` to have no duplicates:

```sql
ALTER TABLE app_users
ADD CONSTRAINT uq_app_users_external_code
UNIQUE (external_code);
```

A `UNIQUE` constraint creates an appropriate index mechanism (B-tree in PostgreSQL) and protects concurrent write operations as well. If you only need fast lookup without uniqueness, a hash index can be tested, though you should still measure performance and consider B-tree.

### 11.1. Pre-checking duplicates with SELECT is not enough

Two transactions can both run a `SELECT` checking that a code does not yet exist, both receive "not found," and then both `INSERT`. Only a database-level `UNIQUE` constraint provides reliable concurrency-safe protection for uniqueness rules.

## 12. Single-Column Hash Indexes and Multi-Condition Queries

PostgreSQL hash indexes are **single-column**. Example:

```sql
SELECT *
FROM app_users
WHERE tenant_id = 10
  AND external_code = 'CUS-00042';
```

If queries frequently filter simultaneously by tenant and code, a standalone hash index on `external_code` is not a composite index for both conditions. You can consider a multi-column B-tree:

```sql
CREATE INDEX idx_app_users_tenant_external
ON app_users USING BTREE (tenant_id, external_code);
```

A composite B-tree can support equality queries on both columns as well as some queries on the leading column. Column order must be based on workload, filter predicates, and other queries.

Do not create a separate hash index for each column and assume the planner will always combine them better than a composite index. Compare plans and actual page reads.

## 13. Choosing Hash Indexes for Equality-Only Workloads

A hash index may be worth testing when most queries:

- Compare a single column against a value with `=`.
- Use a data type with an appropriate hash operator class.
- Do not require ranges, sorting, prefix searches, or unique enforcement on that index.
- Have good enough selectivity to avoid reading most of the table.
- Have high equality-read frequency and the extra index overhead is acceptable.
- Have been measured on data and load close to the real environment.

Candidate workloads to investigate:

| Field | Query | Question to answer |
|---|---|---|
| Device code | `device_code = $1` | Are most queries equality lookups? |
| External reference | `external_ref = $1` | Is `UNIQUE` needed? |
| Lookup token | `lookup_token = $1` | Are sorting/ranges needed? |
| Session key | `session_key = $1` | How high is the insert/delete rate? |

These are candidates to **benchmark**, not a "use hash by default" list. If the key must be unique or queries have extra conditions/ranges, B-tree may be a better fit.

## 14. When to Choose B-Tree or Other Index Types

### 14.1. Choose B-tree when multiple comparison types are needed

Use B-tree when queries need equality alongside:

- `<`, `<=`, `>`, `>=`.
- `BETWEEN` and range queries.
- `ORDER BY`.
- Unique constraints/indexes.
- Multiple columns in the same index.
- Certain prefix searches with matching collation/operator class.

### 14.2. Choose index type by data structure and operators

| Need | Index types to investigate |
|---|---|
| Equality, range, sort, unique | B-tree |
| Equality-only on a single column | Hash or B-tree; measure before choosing |
| Text search by words/tokens | GIN with full-text search |
| Querying elements inside JSONB/arrays | GIN depending on operator class |
| Spatial data and geometric relations | GiST or SP-GiST depending on query type |
| Large data with correlated physical order | BRIN may fit |

Do not choose an index based solely on data type. Choose based on actual **operators and query patterns**.

## 15. Hash Indexes and Hash Partitioning Are Different

Two easily confused concepts:

A **hash index** is an index structure on one column supporting equality lookups. It does not split a table into sub-tables.

**Hash partitioning** distributes rows across partitions based on a hash of the partition key. It is a table-level data organization strategy and does not automatically create hash indexes on each partition.

PostgreSQL hash partitioning syntax example:

```sql
CREATE TABLE events (
    event_id BIGINT NOT NULL,
    tenant_id BIGINT NOT NULL,
    payload JSONB NOT NULL
) PARTITION BY HASH (tenant_id);

CREATE TABLE events_p0
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 0);

CREATE TABLE events_p1
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 1);

CREATE TABLE events_p2
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 2);

CREATE TABLE events_p3
PARTITION OF events
FOR VALUES WITH (MODULUS 4, REMAINDER 3);
```

Partitioning splits data and can support partition pruning when queries have matching conditions on the partition key. It does not replace indexes for queries inside individual partitions.

## 16. Hash Indexes vs. Hash Join / Hash Aggregate

When reading `EXPLAIN`, you may encounter `Hash Join` or `HashAggregate` nodes. They do not prove the query used a hash index.

- **Hash Join:** the DBMS builds a hash table from one join input and probes it with rows from the other input.
- **HashAggregate:** the DBMS uses a hash structure to group rows.
- **Hash Index Scan:** table access through a hash index created on a column.

A query can use `Hash Join` without having any hash index. Conversely, a query can use a hash index for equality without any hash join.

Read node names accurately in plans and inspect index names/conditions.

## 17. Size, Write Cost, and Operational Impact

Every index carries costs:

- Consumes additional storage space.
- Increases work on `INSERT`/`DELETE` and when updating indexed columns.
- Generates extra WAL and I/O corresponding to index activity.
- Requires vacuuming/maintenance per table lifecycle and PostgreSQL version.
- Gives the planner another option while increasing schema maintenance overhead.

A hash index is not free just because it stores short hash codes. Hash indexes still must manage buckets, overflow pages, splits, and heap accesses for rechecks.

### 17.1. Measuring index size

```sql
SELECT
    'hash' AS index_type,
    pg_size_pretty(
        pg_relation_size('idx_hash_lab_hash_lookup')
    ) AS index_size
UNION ALL
SELECT
    'btree',
    pg_size_pretty(
        pg_relation_size('idx_hash_lab_btree_lookup')
    );
```

Results depend on data, version, page size, and index state. Do not conclude hash is always smaller or B-tree is always larger solely from the access method name.

### 17.2. Viewing index usage counts

```sql
SELECT
    indexrelname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE indexrelname IN (
    'idx_hash_lab_hash_lookup',
    'idx_hash_lab_btree_lookup'
)
ORDER BY indexrelname;
```

- `idx_scan`: number of index scans recorded.
- `idx_tup_read`: number of index entries read.
- `idx_tup_fetch`: number of heap rows fetched via index scans.

Counters depend on when statistics were last reset and how queries execute. A rarely used index is not automatically redundant; consider observation duration, rare yet critical queries, and write workloads.

### 17.3. Updating key columns

If `lookup_key` changes, PostgreSQL must maintain the corresponding index. If a table is write-heavy, index maintenance cost may outweigh read benefits. Measure write throughput, WAL, latency, and storage rather than `SELECT` duration alone.

## 18. Deploying and Maintaining Hash Indexes

### 18.1. Creating indexes on active tables

On large tables, creating an index can affect read/write load and consume I/O. PostgreSQL supports `CREATE INDEX CONCURRENTLY` to reduce write blocking across most build phases:

```sql
CREATE INDEX CONCURRENTLY idx_app_users_external_code_hash
ON app_users USING HASH (external_code);
```

`CREATE INDEX CONCURRENTLY` cannot be executed inside a normal transaction block. It has different behavior and build duration from `CREATE INDEX`; monitor status, errors, and invalid indexes if the operation fails. Do not run multiple large index builds simultaneously without assessing load.

### 18.2. Hash indexes and WAL

In PostgreSQL, hash indexes have been WAL-logged and crash-recovery safe since PostgreSQL 10. If operating an older version, consult documentation for that exact version before using them; do not apply newer-version assumptions to every server.

### 18.3. Reindex and maintenance

PostgreSQL provides `REINDEX INDEX` to rebuild an index when there is a clear operational reason:

```sql
REINDEX INDEX idx_hash_lab_hash_lookup;
```

Do not schedule periodic reindexing by guesswork. First inspect size, statistics, index corruption, query plans, and version-specific guidance. `REINDEX CONCURRENTLY` strategies have specific operational requirements; read the documentation for your running version.

### 18.4. Cleaning up lab data

After completing experiments:

```sql
DROP TABLE IF EXISTS hash_lab_hash;
DROP TABLE IF EXISTS hash_lab_btree;
```

Run only in the practice database. Do not name lab tables the same as real application data.

## 19. Hash Functions, Data Types, and Equality Consistency

A hash index is trustworthy only if the hash function is compatible with the data type's comparison rules. The crucial invariant:

\[
a = b \Rightarrow hash(a) = hash(b)
\]

The converse is **not required**: two values with the same hash may still differ. That is precisely why rechecking is needed.

For application-defined or extension-provided data types:

- Identify the equality operator used by queries.
- Inspect the operator class and hash support function.
- Ensure any two values considered equal always produce compatible hashes.
- Test boundary cases and relevant normalization/collation rules.
- Do not store internal hash codes as durable business keys without an explicit versioned contract and collision handling.

### 19.1. Do not use internal hash functions as external identifiers

PostgreSQL internal hash functions for data types should not be treated as stable ID-generation APIs for external systems. Hash values can collide and carry no guarantee of unique identification or format stability across versions.

When public IDs are needed, use UUIDs or appropriate identifier mechanisms. When checksums/fingerprints are needed, select an explicit algorithm and contract while still accounting for collision probability.

## 20. Common Mistakes

| Mistake | Why it is wrong | Proper approach |
|---|---|---|
| Assuming hash indexes work for all `WHERE` conditions | PostgreSQL hash indexes only support equality | Choose index by operator |
| Using hash index for `BETWEEN` or `ORDER BY` | Does not store key order | Use B-tree |
| Creating hash index to enforce `UNIQUE` | Hash collisions and access method do not support unique | `PRIMARY KEY`/`UNIQUE` B-tree |
| Thinking hash index is always faster than B-tree | Performance depends on workload, heap rechecks, and planner | Measure on representative data |
| Thinking hash code uniquely identifies a value | Multiple values can collide | Recheck actual values |
| Using hash index across multiple columns | PostgreSQL hash indexes are single-column | Composite B-tree when needed |
| Expecting index-only scan from a hash index | Hash index does not return original keys as index-only access needs | B-tree or different query/design |
| Seeing `Seq Scan` and concluding index is broken | Planner may find `Seq Scan` cheaper | `ANALYZE`, read cost/rows/buffers |
| Using `hashtext()` to generate business IDs | Collisions and no stable ID contract | UUID/business key and `UNIQUE` |
| Creating indexes without measuring write workload | Indexes add `INSERT`/`UPDATE`/`DELETE` cost | Measure both reads and writes |
| Confusing `Hash Join` with `Hash Index Scan` | Two different mechanisms | Read exact node names in `EXPLAIN` |
| Confusing hash partitioning with hash index | One splits partitions, the other is an access method | Design partitioning and indexes separately |

## 21. Self-Practice Exercises with Answers

### Exercise 1 — Hash function vs. hash index

How do a hash function and a hash index differ?

**Answer:** A hash function transforms a value into a hash code. A hash index is a database structure that uses hash codes to locate candidate rows and serve queries.

### Exercise 2 — Hash collision

If two different strings produce the same hash code, does that mean they are the same key?

**Answer:** No. A hash collision only means the hash codes match. The DBMS must check the actual values before returning equality results.

### Exercise 3 — Supported operators

In PostgreSQL, which comparison operator does a hash index directly suit?

**Answer:** The equality operator `=` on the indexed column, with a matching operator class.

### Exercise 4 — Range queries

An application needs `created_at BETWEEN start AND end`. Should you create a hash index on `created_at`?

**Answer:** No. Hash indexes do not support ranges. B-tree is generally more suitable for range queries.

### Exercise 5 — Sorting

An API needs `ORDER BY customer_code ASC`. Can a hash index provide that order?

**Answer:** No. Hash indexes do not store key order; B-tree can support sorting on matching keys.

### Exercise 6 — Uniqueness

Can you create a `UNIQUE` hash index to ensure `external_code` has no duplicates?

**Answer:** No. PostgreSQL does not support unique hash indexes. Use a `UNIQUE` constraint / unique B-tree index.

### Exercise 7 — Single vs. multi-column

Queries frequently filter `tenant_id = ? AND external_code = ?`. Is a single-column hash index on `external_code` a composite index?

**Answer:** No. PostgreSQL hash indexes are single-column. Consider evaluating a composite B-tree `(tenant_id, external_code)` based on workload.

### Exercise 8 — Why recheck?

A hash index stores 32-bit hash codes. Why must the database read the actual row?

**Answer:** Hash codes can collide between distinct values. Rechecking confirms the actual value satisfies equality.

### Exercise 9 — Planner picks Seq Scan

A table has only 30 rows and a query returns 20 rows. The planner picks `Seq Scan` despite a hash index. Is this a bug?

**Answer:** No. Scanning a small table can be cheaper than going through the index and reading the heap. The planner chooses based on estimated costs.

### Exercise 10 — B-tree vs. hash equality

Both B-tree and hash can serve equality. Why do people still usually start with B-tree?

**Answer:** B-tree is more versatile: equality, ranges, sorting, uniqueness, and multi-column keys. Choose hash only if workloads are equality-only and benchmarks show clear benefit.

### Exercise 11 — Hash Join

`EXPLAIN` shows `Hash Join`. Does that mean the query used a hash index?

**Answer:** No. `Hash Join` is a join algorithm using a temporary hash structure; `Hash Index Scan` is access through a hash index.

### Exercise 12 — Hash partitioning

A table uses `PARTITION BY HASH`. Does that mean each partition automatically gets a hash index?

**Answer:** No. Hash partitioning distributes rows by partition key. Indexes are separate structures that must be created per design.

### Exercise 13 — Selectivity

A status column has only two values `active`/`inactive`, and 90% of rows are `active`. Is a hash index on `status` guaranteed to speed up queries for `active`?

**Answer:** No. Conditions returning most of the table have low selectivity; `Seq Scan` may be cheaper.

### Exercise 14 — Write overhead

A table receives continuous inserts and very few equality lookups by key. Should you add a hash index just because lookups use `=`?

**Answer:** Not yet. Indexes consume storage and incur write maintenance overhead. Add them only when read workloads demonstrate sufficient benefit.

### Exercise 15 — Custom type

For a custom data type, what is the critical requirement between the equality operator and the hash support function?

**Answer:** If two values are considered equal, they must produce the same hash code. The reverse is not required due to collisions.

### Exercise 16 — Statistics

After loading a large dataset, the planner skips the index and misestimates row counts. What basic check should be performed?

**Answer:** Run `ANALYZE` appropriately and re-check the plan, row estimates, and buffers; also check condition types/operators.

### Exercise 17 — Hash codes as IDs

Why shouldn't `hashtext(customer_code)` values be used as unique IDs for an API?

**Answer:** Hashes can collide, and internal hash functions do not provide a stable ID contract. Use UUIDs / proper identifier keys and `UNIQUE` constraints.

### Exercise 18 — Final decision

A table needs equality, ranges, `ORDER BY`, and `UNIQUE` on the same column. Choose hash or B-tree?

**Answer:** B-tree. It supports all of those requirements, whereas a hash index supports only equality and cannot enforce uniqueness.

## 22. Checklist for Choosing and Operating Hash Indexes

1. Do actual queries predominantly use `=` on a single column?
2. Does the data type have a compatible hash operator class?
3. Are ranges, sorting, prefix searches, or unique constraints needed?
4. Is a multi-column composite index needed?
5. Is equality selectivity strong enough?
6. Do hash collisions and heap rechecks impact read counts?
7. Does the planner actually select the hash index on representative workloads?
8. What do `EXPLAIN (ANALYZE, BUFFERS)` rows/buffers/timings show?
9. Are results stable under hot/cold caches and growing data volumes?
10. Does the hash index reduce costs enough to justify write overhead and storage?
11. Has a fair comparison against B-tree been run on identical data?
12. Have query latencies been measured alongside `INSERT`/`UPDATE`/`DELETE` throughput?
13. Are statistics updated after major data changes?
14. Are `pg_stat_user_indexes` and index sizes monitored?
15. Is there a plan for online index builds, handling build failures, and version-appropriate maintenance?
16. Have you avoided using hash codes as business IDs or replacements for `UNIQUE` constraints?

## 23. Core Takeaways

**A PostgreSQL hash index is an equality-specialized index, not a general-purpose index.** It uses 32-bit hash codes to locate candidate rows; because hash codes can collide, the DBMS must recheck actual values. Hash indexes do not support ranges, sorting, unique enforcement, multiple columns, or index-only scans.

B-tree is usually the sensible starting point because it serves equality, ranges, ordering, uniqueness, and composite keys. Hash indexes should only be considered when workloads are predominantly single-column equality without those needs, and real benchmarks demonstrate clear benefits.

When deciding, follow **query operators → data type/operator class → selectivity → EXPLAIN/BUFFERS → write and operational overhead**. Distinguish hash indexes from hash joins, hash aggregates, and hash partitioning to avoid picking the wrong tool. A good index serves the real workload, preserves semantics, and maintains a reasonable total cost.
