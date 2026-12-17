# How Indexes Solve Data Lookup Problems

An orders table has tens of millions of rows. A user opens their purchase history and only wants to view a customer's 20 most recent orders. If the DBMS had to read the entire table, check every row, and only then return 20 results, the cost could be very high. An **index** is an auxiliary data structure that helps the DBMS find matching rows without always having to scan the entire table.

You can think of a table like a book and an index like a table of contents: instead of reading from the first page to the last to find a topic, you look up the index to know where to go. In a database, an index stores lookup keys along with row-locating information or search-supporting metadata. When a query has matching conditions, the optimizer can choose an index to locate data.

However, **having an index does not mean every query becomes faster**. Indexes consume storage space, need to be updated when data changes, and can make write operations more expensive. For small tables or queries returning most of the rows, a sequential scan is sometimes faster than going through an index. Index design is a balancing problem across **query patterns, data distribution, read cost, write cost, and operational resources**.

This lesson belongs to the **Indexes** chapter of the **DATABASE_FUNDAMENTALS** module. Examples focus on PostgreSQL; general principles apply to relational DBMSs, though index types, syntax, optimizers, and operational details may differ across PostgreSQL, MySQL, SQL Server, Oracle, and other systems.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain the problem of full-table scans and how an index creates an alternative data access path.
2. Distinguish between table data, index keys, row locations, and query execution plans.
3. Recognize access methods such as sequential scan, index scan, bitmap heap scan, and index-only scan.
4. Describe the role and common use cases of B-tree, Hash, GIN, GiST, SP-GiST, and BRIN in PostgreSQL.
5. Design single-column, composite, unique, partial, expression, and `INCLUDE` indexes.
6. Understand selectivity, statistics, cost estimation, and reasons the optimizer may choose not to use an index.
7. Use `EXPLAIN` and `EXPLAIN ANALYZE` to evaluate query plans.
8. Identify write overhead, storage space, maintenance costs, and common index design mistakes.

## 2. The Problem When Looking Up Data Without an Index

Suppose the `orders` table has the following columns:

| order_id | customer_id | ordered_at | status | total_amount |
|---:|---:|---|---|---:|
| 1001 | 15 | 2026-12-01 | PAID | 500000 |
| 1002 | 28 | 2026-12-02 | NEW | 250000 |
| 1003 | 15 | 2026-12-03 | PAID | 125000 |
| 1004 | 41 | 2026-12-04 | CANCELLED | 80000 |
| 1005 | 15 | 2026-12-05 | PAID | 320000 |

A query finding orders for customer 15:

```sql
SELECT order_id, ordered_at, status, total_amount
FROM orders
WHERE customer_id = 15;
```

Without a suitable access path, PostgreSQL may choose a **sequential scan**: reading the table's data pages, checking the condition `customer_id = 15` on the rows, and keeping only matching rows.

### 2.1. Sequential scan

A sequential scan reads the table page by page. This is not an inferior plan or a bug; it is often efficient when:

- The table is small and few pages need to be read.
- The query returns most of the rows.
- Matching rows are scattered, causing index-based access to jump to many heap pages.
- Statistics indicate that a table scan has a lower cost.
- Many table pages are already in cache, or sequential access makes good use of I/O.

For a 100-row table, reading the whole table is sometimes simpler and faster than traversing an index structure and going back to the table for each row.

### 2.2. Why are large tables expensive?

If a table has millions of rows and a query only needs 10 rows, scanning every page can read far more data than the required result set. The cost increases further if:

- The table is wide, containing many columns or large values.
- The query runs frequently.
- Many concurrent sessions read and compete for I/O.
- The filter condition must be applied repeatedly across many requests.
- Results need to be sorted after scanning.

An index creates a separate lookup structure, helping locate a key range or candidate row group without inspecting the entire table in many cases.

## 3. What Is an Index and How Does It Work?

An **index** is an auxiliary data structure built from one or more columns, expressions, or row information. This structure allows the DBMS to look up key values and determine the location of related data.

An index typically contains:

- **Index key:** a value or combination of values used for searching, sorting, or uniqueness checks.
- **Location information:** a reference to the row or the row's storage location according to the DBMS's mechanism.
- **Organizational structure:** for example, a balanced tree, hash table, inverted structure, or data-range summary.

In PostgreSQL, for a regular B-tree index, leaf entries associate keys with a **TID (tuple identifier)** locating the row version in the heap. The TID is not a business identifier of the row; it is internal metadata for finding the tuple in the table.

```mermaid
flowchart TD
    Q["Query: customer_id = 15"] --> P["Optimizer chooses plan"]
    P --> I["Index lookup"]
    I --> K["Matching keys and TIDs"]
    K --> H["Read corresponding rows in heap"]
    H --> R["Filter/check remaining conditions"]
    R --> O["Return results"]
```

This is a simplified model of an **index scan**. Depending on index type, predicates, and plan, the DBMS may not need to read the heap for every row, may batch accesses via a bitmap, or may even choose a sequential scan.

### 3.1. An index is not a full copy of the table

An index does not necessarily store every column of a row. If a query needs `order_id`, `status`, and `total_amount` while the index only contains `customer_id`, the DBMS usually must locate the row and then read the heap to fetch the remaining columns.

Some indexes can store additional columns using mechanisms like `INCLUDE` in PostgreSQL, enabling an **index-only scan** when other conditions are met. However, that does not turn an index into a full, always-current copy of the entire table.

### 3.2. Indexes are maintained alongside data

When rows are inserted, updated, or deleted, the DBMS must maintain the related indexes. Therefore, indexes are not free resources:

- `INSERT` may have to add keys to multiple indexes.
- `UPDATE` on an indexed column may require updating index structures.
- `DELETE` and updates create cleanup work for old row versions under MVCC.
- Indexes occupy disk space and buffer cache.
- Many indexes can increase write time and maintenance overhead.

## 4. How Does the Optimizer Choose an Access Path?

When receiving a query, the DBMS parses syntax, checks types and permissions, and then builds candidate execution plans. The **query planner/optimizer** estimates costs based on statistics and query characteristics, then selects the plan with the lowest estimated cost according to the system's cost model.

For the same SQL statement, PostgreSQL may choose:

- Sequential scan.
- Index scan.
- Index-only scan.
- Bitmap index scan combined with bitmap heap scan.
- Variants combining multiple access paths and joins.

### 4.1. Index scan

An index scan typically traverses the index to find matching keys, then reads corresponding rows from the heap if needed. It is suitable when:

- The condition selects relatively few rows.
- An index matches the filter or join expression.
- The resulting rows do not require too many scattered heap accesses.
- The query can leverage key order to avoid a sort step.

### 4.2. Bitmap index scan and bitmap heap scan

If a condition matches a substantial number of rows, though not large enough to scan the entire table, PostgreSQL may:

1. Use the index to find matching TIDs.
2. Collect row locations into a bitmap.
3. Sort/group reads by heap pages.
4. Read the relevant data pages and check necessary conditions.

This approach can reduce random heap reads compared to a row-by-row index scan. Bitmap scans are often useful when many rows match or multiple indexes need to combine conditions.

### 4.3. Index-only scan

If all columns needed by a query can be obtained from the index, PostgreSQL may use an index-only scan. However, due to MVCC, the index does not hold complete visibility information for every row version across every snapshot.

PostgreSQL uses the **visibility map** to know which heap pages can be considered all-visible. If a page is not yet marked appropriately, the system still must check the heap to verify visibility. Therefore, a plan named `Index Only Scan` can still have `Heap Fetches`.

### 4.4. When is a sequential scan better?

Suppose a query needs 80% of the table's rows. Using an index might require:

- Reading many keys.
- Following many TIDs to many heap pages.
- Performing many random accesses.
- Still reading most of the data afterward.

A sequential scan can read pages contiguously more efficiently. Therefore, **the optimizer not using an index does not mean the index is broken**.

### 4.5. Selectivity

Selectivity describes the fraction of rows that satisfy a filter condition. If `customer_id = 15` matches only 20 out of 1,000,000 rows, the condition is highly selective in the sense that it retrieves only a very small portion. If `status = 'PAID'` matches 900,000 out of 1,000,000 rows, it retrieves most of the data and may not justify a simple index scan.

There is no fixed percentage threshold valid for every system. The decision also depends on row size, data placement, cache, statistics, index type, returned columns, and the rest of the plan.

## 5. Common Index Types in PostgreSQL

PostgreSQL supports multiple access methods. Choose an index type based on the **operations to support** and data shape, not just the column name.

| Type | Idea | Typically suitable queries |
|---|---|---|
| **B-tree** | Balanced tree structure, ordered keys | `=`, `<`, `<=`, `>`, `>=`, ranges, sorting |
| **Hash** | Key hashing for equality lookup | Equality comparisons `=` |
| **GIN** | Inverted index; one row can contribute many keys | Arrays, `jsonb`, full-text search |
| **GiST** | Generalized search tree supporting operators via operator classes | Geometric data, ranges, and spatial queries |
| **SP-GiST** | Space-partitioned tree suitable for branched data structures | Certain geometric data, prefixes, partitioning |
| **BRIN** | Value summaries over physical page ranges | Very large tables with data correlated to storage order |

### 5.1. B-tree: the common default choice

B-tree is the default index type when creating a standard index in PostgreSQL. Keys are organized in order inside a balanced tree structure, enabling searches and range traversal.

Example:

```sql
CREATE INDEX orders_customer_id_idx
ON orders (customer_id);
```

Supports queries:

```sql
-- Equality comparison.
SELECT *
FROM orders
WHERE customer_id = 15;

-- Range condition.
SELECT *
FROM orders
WHERE customer_id >= 100
  AND customer_id < 200;

-- Sorting by key.
SELECT order_id, customer_id
FROM orders
ORDER BY customer_id;
```

B-tree fits many equality filtering, range filtering, and sorting cases. It is also the standard foundation for primary keys and unique constraints in PostgreSQL.

### 5.2. Hash: equality lookup

Hash indexes are designed for equality conditions. Example:

```sql
CREATE INDEX orders_customer_hash_idx
ON orders USING HASH (customer_id);
```

It can be useful for certain workloads that only use `=` comparisons. However, B-tree also handles equality conditions well while supporting ranges and sorting. Therefore, you should not assume Hash is better than B-tree for every equality check; measure with real data and workloads.

Hash indexes do not provide key order for `ORDER BY` or range conditions like B-tree does.

### 5.3. GIN: inverted index for multi-element values

GIN (Generalized Inverted Index) fits when a row contains multiple independently searchable elements, such as arrays, `jsonb` documents, or full-text keyword vectors.

Example of an articles table with a tag list:

```sql
CREATE TABLE articles (
    article_id BIGINT PRIMARY KEY,
    title TEXT NOT NULL,
    tags TEXT[] NOT NULL
);

CREATE INDEX articles_tags_gin_idx
ON articles USING GIN (tags);
```

Query finding articles with the `database` tag:

```sql
SELECT article_id, title
FROM articles
WHERE tags @> ARRAY['database'];
```

GIN stores associations between component keys and the rows containing them. It is very useful for operators supported by the operator class, but update costs can be high when each row contributes many keys. Some GIN updates can use a pending list mechanism; performance depends on configuration and workload.

For `jsonb`, PostgreSQL has different GIN operator classes, such as `jsonb_ops` and `jsonb_path_ops`; they support different sets of operators. Choose based on actual query shapes, not just because a column has a JSON type.

### 5.4. GiST: generalized structure for relational search

GiST (Generalized Search Tree) is an indexing framework that can support various data types and operations through operator classes. It is commonly used for geometric, spatial, and range data.

Example storing time periods:

```sql
CREATE TABLE room_reservations (
    reservation_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    room_id BIGINT NOT NULL,
    occupied_period TSRANGE NOT NULL
);

CREATE INDEX room_reservations_period_gist_idx
ON room_reservations USING GIST (occupied_period);
```

Finding reservations overlapping a time window:

```sql
SELECT reservation_id, room_id, occupied_period
FROM room_reservations
WHERE occupied_period &&
      tsrange(
          TIMESTAMP '2026-12-15 09:00',
          TIMESTAMP '2026-12-15 10:00',
          '[)'
      );
```

The `&&` operator on range types checks whether two ranges overlap. A GiST index can support this condition with an appropriate operator class.

GiST does not automatically speed up every query on every data type. Effectiveness depends on the operator class, data characteristics, and queried operations.

### 5.5. SP-GiST: space partitioning

SP-GiST (Space-Partitioned GiST) supports partitioned structures such as quad-trees, k-d trees, or radix trees depending on the operator class. It can suit geometric data or strings with prefix structures.

This is a more specialized type; designers typically choose it only when the data type and operations have a matching operator class and testing shows benefits over alternatives.

### 5.6. BRIN: block range summaries

BRIN (Block Range Index) stores summary information about values across groups of physical pages, rather than storing a detailed entry per row like a regular B-tree.

BRIN is particularly useful when:

- The table is very large.
- Data is appended in an order correlated with the search column, such as monotonically increasing timestamps.
- Queries commonly filter by ranges on that column.
- A tiny index and re-reading some candidate rows for exact verification are acceptable.

Example of a time-ordered event log table:

```sql
CREATE TABLE event_logs (
    event_id BIGINT GENERATED ALWAYS AS IDENTITY,
    occurred_at TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL,
    payload JSONB
);

CREATE INDEX event_logs_occurred_at_brin_idx
ON event_logs USING BRIN (occurred_at);
```

Query:

```sql
SELECT event_id, occurred_at, event_type
FROM event_logs
WHERE occurred_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
  AND occurred_at <  TIMESTAMPTZ '2026-12-02 00:00:00+07';
```

If event timestamps correlate well with page storage order, BRIN can skip many irrelevant page ranges. If data is inserted in random timestamp order, each range summary may cover a very wide value interval, making the index poorly selective.

BRIN is typically much smaller than B-tree, but it is **lossy**: it identifies ranges that may contain matching rows; PostgreSQL still needs to read and check rows to confirm the condition.

## 6. Single-Column and Multi-Column Indexes

### 6.1. Single-column index

A single-column index on `customer_id`:

```sql
CREATE INDEX orders_customer_id_idx
ON orders (customer_id);
```

Fits queries that frequently filter by `customer_id`:

```sql
SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 15;
```

If the workload mainly filters on one column, a single-column index can be a simple, easy-to-maintain choice.

### 6.2. Composite index

Suppose the application frequently displays a customer's orders by most recent date:

```sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 20;
```

You can create a multi-column B-tree index:

```sql
CREATE INDEX orders_customer_date_idx
ON orders (customer_id, ordered_at DESC);
```

The index organizes keys ordered by `customer_id`, then `ordered_at`. It suits queries with an equality condition on the customer and needing date order within each customer.

### 6.3. Column order matters greatly

For a multi-column B-tree `(a, b, c)`, the practical guidelines are:

- Equality conditions on leading columns typically narrow the search range effectively.
- A range condition on the next column can bound the portion to scan.
- Conditions only on trailing columns usually do not exploit the structure as effectively as when leading columns are constrained.
- Column order also affects the ability to satisfy `ORDER BY`.

For example, index `(customer_id, ordered_at)` generally fits:

```sql
WHERE customer_id = 15
  AND ordered_at >= TIMESTAMPTZ '2026-12-01 00:00:00+07'
```

However, a query filtering only `ordered_at` may not leverage this index as effectively as an index starting with `ordered_at`. Newer PostgreSQL versions may use skip scan under certain data distributions and suitable conditions; that is not a reason to ignore design rules based on actual queries.

### 6.4. Do not create every column permutation

Creating all of `(customer_id, ordered_at)`, `(ordered_at, customer_id)`, `(customer_id)`, and `(ordered_at)` can significantly increase storage size and write costs. A multi-column index can serve some leading-column queries, though it does not automatically replace every single-column index.

Base decisions on the actual workload:

- Which queries appear frequently?
- Which columns have equality conditions?
- Which columns have range conditions?
- Is there an `ORDER BY` or `LIMIT`?
- Which columns are needed to return results?
- Can an existing index serve multiple queries?

## 7. Ordered Indexes and ORDER BY Queries

B-tree stores keys in order, so it can help avoid a sort step if the query order matches the index order.

Example:

```sql
CREATE INDEX orders_customer_date_idx
ON orders (customer_id, ordered_at DESC);

SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 20;
```

When `customer_id` is fixed, keys within that customer's range are already ordered by `ordered_at DESC`. PostgreSQL can read the beginning of that key range and stop once 20 rows are retrieved.

### 7.1. ASC, DESC, and multi-column ordering

PostgreSQL can scan a B-tree in both directions. An index `(a ASC, b ASC)` can support the corresponding reverse order `(a DESC, b DESC)` via a backward scan. However, mixed orders like `(a ASC, b DESC)` may require defining the index in the matching direction or an order satisfiable by a reverse scan.

Example:

```sql
CREATE INDEX orders_customer_date_mixed_idx
ON orders (customer_id ASC, ordered_at DESC);
```

Order design must be based on commonly used `ORDER BY` clauses. With `NULL` values, `NULLS FIRST`/`NULLS LAST` ordering can also affect the ability to use index order.

### 7.2. LIMIT can make an ordered index more useful

A query returning the first 20 rows can benefit from an ordered index because the system does not need to read and sort all matching rows before returning results. However, if the filter condition is unselective or the index does not match the sort order, the benefit may be small.

## 8. Unique Indexes and Integrity Constraints

A **unique index** ensures that indexed key values do not duplicate according to the DBMS's rules. It can both support queries and enforce integrity.

### 8.1. PRIMARY KEY automatically creates a unique index

In PostgreSQL, declaring:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);
```

creates a unique index to enforce the primary key. There is no need to create a duplicate B-tree on `customer_id` just to "speed up ID lookups".

### 8.2. UNIQUE constraint

```sql
CREATE TABLE customer_accounts (
    account_id BIGINT PRIMARY KEY,
    account_code TEXT NOT NULL UNIQUE
);
```

`UNIQUE` creates uniqueness enforcement backed by an appropriate index. Before adding another unique index duplicating a constraint, inspect existing constraints.

In PostgreSQL, unique constraints by default treat `NULL` values as distinct for uniqueness purposes, so multiple rows can have `NULL` in a nullable unique column. If `NULL` values must be treated as duplicates, PostgreSQL supports `NULLS NOT DISTINCT` in modern versions (PostgreSQL 15 and above).

### 8.3. Indexes on foreign key columns

PostgreSQL automatically creates indexes for primary keys and unique constraints, but **does not automatically create an index on the referencing column side of a FOREIGN KEY**.

Example:

```sql
CREATE TABLE customers (
    customer_id BIGINT PRIMARY KEY,
    full_name TEXT NOT NULL
);

CREATE TABLE orders (
    order_id BIGINT PRIMARY KEY,
    customer_id BIGINT NOT NULL
        REFERENCES customers(customer_id)
);
```

The index on `customers.customer_id` is already created via the PK. However, `orders.customer_id` does not automatically get an index just from declaring the FK.

If you frequently join orders with customers, look up orders by customer, or delete/update customer rows requiring child row checks, consider:

```sql
CREATE INDEX orders_customer_id_idx
ON orders (customer_id);
```

Not every FK needs an index: if the table is small or the relationship is rarely queried and parent operations rarely need child checks, the index overhead may not be worthwhile. Evaluate workload and table size.

## 9. Partial Indexes

A partial index stores only rows satisfying a condition. It can be smaller than a full-table index when the application frequently queries a meaningful subset.

For example, the system frequently looks up unfinished orders:

```sql
CREATE INDEX orders_open_customer_date_idx
ON orders (customer_id, ordered_at DESC)
WHERE status IN ('NEW', 'PROCESSING');
```

Matching query:

```sql
SELECT order_id, ordered_at, status
FROM orders
WHERE customer_id = 15
  AND status IN ('NEW', 'PROCESSING')
ORDER BY ordered_at DESC;
```

The index does not include `PAID` or `CANCELLED` orders. If most queries only care about open orders, the index can be smaller and more efficient than an index covering every row.

### 9.1. Query conditions must imply the predicate

The optimizer can only use a partial index when it proves that the query condition matches the index's predicate. If the predicate differs too much or is obscured by a non-equivalent expression, the index may not be chosen.

With parameterized prepared statements, proving the predicate can be harder if parameter values are unknown at planning time. Therefore, test plans in the exact manner the application executes queries, not only with literals in a SQL console.

### 9.2. When is a partial index useful?

- Only a small subset of rows is queried frequently.
- Rows belonging to that subset are defined by a stable predicate.
- There is no need to look up the remaining rows using this index.
- The predicate can be kept simple and consistent with queries.

A partial index is not a way to ignore data or replace integrity constraints. If uniqueness is needed within a subset, a unique partial index can be a useful tool.

## 10. Expression Indexes

Sometimes queries search by an expression rather than raw column values. If an index is only on the base column, the DBMS may not be able to use it for conditions applying a function to the column.

Example of a case-insensitive email lookup:

```sql
SELECT customer_id, email
FROM customers
WHERE LOWER(email) = LOWER('AN@example.com');
```

You can create an expression index:

```sql
CREATE INDEX customers_lower_email_idx
ON customers (LOWER(email));
```

When the query expression matches the expression in the index, PostgreSQL can use that index.

### 10.1. What costs does an expression index have?

- The expression value must be computed during index build.
- When related columns change, the index must be updated.
- The expression must use functions/operators meeting PostgreSQL's stability (immutability) requirements.
- The query must express the condition compatibly enough for the optimizer to recognize.
- If the business requires email normalization, Unicode rules, collation, and uniqueness must also be defined; `LOWER` alone is not a complete normalization policy.

### 10.2. Using a unique expression index

If lowercased emails must be unique:

```sql
CREATE UNIQUE INDEX customers_email_ci_unique_idx
ON customers (LOWER(email));
```

Before creating it, check existing data for two emails differing only in case with the same normalized value. If duplicates exist, unique index creation will fail until the data is cleaned up according to business rules.

## 11. INCLUDE and Covering Indexes

Some queries filter on one column but regularly return several other columns. PostgreSQL supports `INCLUDE` to store extra payload columns in B-tree leaf entries without treating them as sort keys.

Example:

```sql
CREATE INDEX orders_customer_cover_idx
ON orders (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
```

Query:

```sql
SELECT ordered_at, status, total_amount
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 20;
```

All columns to read are present in the index, so the query **has the opportunity** to use an index-only scan.

### 11.1. Having all INCLUDE columns does not guarantee zero heap reads

PostgreSQL needs to determine whether a row is visible under the current snapshot. The visibility map indicates whether a heap page is all-visible. If not, the system may still have to access the heap to verify MVCC visibility.

Therefore, check `Heap Fetches` in `EXPLAIN (ANALYZE, BUFFERS)` when evaluating index-only scans. Update frequency and vacuum affect how effectively index-only scans can be leveraged.

### 11.2. Do not put every column into INCLUDE

`INCLUDE` columns make the index larger, increasing write cost and cache usage. Only add columns truly needed by important queries. Avoid copying nearly the entire table into an index just to chase an index-only scan.

## 12. LIKE, String Search, and Indexes

Not all string conditions use B-tree the same way.

### 12.1. Prefix starting with a string

The condition:

```sql
SELECT customer_id, full_name
FROM customers
WHERE full_name LIKE 'An%';
```

can be supported by a B-tree under certain collations/operator classes and configurations. Under specific locales/collations, PostgreSQL may require an operator class such as `text_pattern_ops` to optimize prefix matching.

### 12.2. Substring match at any position

The condition:

```sql
WHERE full_name LIKE '%An%'
```

usually cannot use a standard B-tree efficiently because there is no fixed prefix. If substring search is needed frequently, consider the `pg_trgm` extension with GIN or GiST:

```sql
-- Requires appropriate privileges to install extensions.
CREATE EXTENSION IF NOT EXISTS pg_trgm;

CREATE INDEX customers_name_trgm_idx
ON customers USING GIN (full_name gin_trgm_ops);
```

Trigram indexes can support certain `LIKE`, `ILIKE`, and similarity searches. Very short strings or patterns lacking enough trigrams may not be very selective; measure with real data.

### 12.3. Full-text search

If you need language-aware word search, tokenization, stemming, or document ranking, full-text search is generally more suitable than `LIKE`. PostgreSQL provides `tsvector`, `tsquery`, and GIN indexes:

```sql
CREATE INDEX articles_search_idx
ON articles USING GIN (
    to_tsvector('simple', title)
);
```

Illustrative query:

```sql
SELECT article_id, title
FROM articles
WHERE to_tsvector('simple', title)
      @@ plainto_tsquery('simple', 'database index');
```

The `simple` configuration does not perform language-specific stemming like other configurations. For Vietnamese content, evaluate tokenizers, dictionaries, accent normalization, and search quality; do not assume English full-text settings fit.

## 13. Designing Indexes Around Real Queries

Indexing should start from queries and workloads, not from seeing a column and immediately indexing it.

### 13.1. Identify query patterns

For example, an order system has queries:

1. Find an order by `order_id`.
2. View a customer's orders by most recent date.
3. Find open orders by customer.
4. Report paid orders by date.
5. Find orders by status and time range.

You can build a table:

| Query | Filter condition | Sort/group | Columns to return |
|---|---|---|---|
| Order by ID | `order_id = ?` | None | `customer_id`, `status`, `total_amount` |
| Customer's latest orders | `customer_id = ?` | `ordered_at DESC` | `order_id`, `status`, `total_amount` |
| Customer's open orders | `customer_id = ?`, open status | `ordered_at DESC` | `order_id`, `status` |
| Paid orders by date | `status = 'PAID'`, date range | `ordered_at` | `order_id`, `total_amount` |

From there, evaluate single-column, composite, partial, or covering indexes.

### 13.2. Do not index by intuition

A column with many duplicate values is not automatically "do not index". An index on `status` can be useful if queries filter for a rare status; however, if one status accounts for 95% of the table, a single-column B-tree index may be ineffective for that query.

Similarly, a column with many distinct values does not automatically need an index if no important query uses it.

### 13.3. Consider write workloads as well

A table with many read queries that also receives thousands of writes per second may not tolerate too many indexes. Consider:

- `INSERT`/`UPDATE`/`DELETE` frequency.
- Which columns change frequently.
- Whether an index is actually used.
- Index storage size and cache impact.
- Build and maintenance time.
- Critical query latency that the index helps reduce.

## 14. PostgreSQL Practice: From Queries to Indexes

This section creates a separate demo table. Run it in an empty practice database or rename the table if an object with the same name already exists.

### 14.1. Create table and data

```sql
CREATE TABLE orders_index_demo (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    ordered_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    total_amount NUMERIC(12, 2) NOT NULL
);

INSERT INTO orders_index_demo
    (customer_id, ordered_at, status, total_amount)
SELECT
    (g % 10000) + 1,
    TIMESTAMPTZ '2026-01-01 00:00:00+00'
        + (g % 300) * INTERVAL '1 day',
    CASE
        WHEN g % 10 < 6 THEN 'PAID'
        WHEN g % 10 < 9 THEN 'NEW'
        ELSE 'CANCELLED'
    END,
    (1000 + (g % 50000))::NUMERIC(12, 2)
FROM generate_series(1, 100000) AS g;

ANALYZE orders_index_demo;
```

The synthetic dataset contains 100,000 orders, 10,000 customer IDs, and three statuses. This is learning data; real-world distributions may differ completely.

### 14.2. Inspect the plan before creating an index

```sql
EXPLAIN
SELECT order_id, ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

You may see a `Seq Scan` or another plan depending on statistics, version, cache, and estimated costs. Do not memorize a specific plan as a mandatory outcome.

### 14.3. Create a composite index

```sql
CREATE INDEX orders_demo_customer_date_idx
ON orders_index_demo (customer_id, ordered_at DESC);

ANALYZE orders_index_demo;
```

Run again:

```sql
EXPLAIN
SELECT order_id, ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

The optimizer now has an additional access path that may fit. It may choose an `Index Scan` or another plan if estimated costs indicate that option is better.

### 14.4. Measure execution and buffers

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

`EXPLAIN ANALYZE` executes the actual query and reports real metrics. `BUFFERS` shows related buffer activity. When reading the output, note:

- Which node is used: `Seq Scan`, `Index Scan`, `Bitmap Heap Scan`, or `Index Only Scan`.
- `cost` is the planner's estimate, not milliseconds.
- `actual time` and `rows` are measurements from execution.
- Large differences between estimated `rows` and `actual rows` may indicate statistics or data distribution need review.
- `loops` indicates how many times the node was executed.
- `Buffers: shared hit/read` helps understand cache hits and page reads.
- `Rows Removed by Filter` can indicate many rows were read and then discarded.
- For `Index Only Scan`, check `Heap Fetches`.

Results depend on environment, cache, and data. A single measurement is not enough to draw conclusions; run multiple times under comparable conditions and check concurrent load as well.

### 14.5. Partial index for paid orders

```sql
CREATE INDEX orders_demo_paid_date_idx
ON orders_index_demo (ordered_at DESC)
WHERE status = 'PAID';
```

Query:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM orders_index_demo
WHERE status = 'PAID'
  AND ordered_at >= TIMESTAMPTZ '2026-03-01 00:00:00+00'
ORDER BY ordered_at DESC
LIMIT 50;
```

This index can fit because it only stores `PAID` rows. The optimizer still decides based on statistics and actual costs.

### 14.6. Covering index with INCLUDE

```sql
CREATE INDEX orders_demo_customer_cover_idx
ON orders_index_demo (customer_id, ordered_at DESC)
INCLUDE (status, total_amount);
```

Query selecting only columns present in the index:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT ordered_at, status, total_amount
FROM orders_index_demo
WHERE customer_id = 42
ORDER BY ordered_at DESC
LIMIT 20;
```

The plan may use `Index Only Scan` when the visibility map and other conditions permit. Only add `INCLUDE` if the read benefit justifies the larger index size and extra write cost.

### 14.7. Clean up practice data

If you want to remove the entire demo table after studying:

```sql
DROP TABLE orders_index_demo;
```

Only run this statement on the lab demo table. Do not run it on real business tables.

## 15. EXPLAIN and Reading Execution Plans

`EXPLAIN` is the fundamental tool for understanding how PostgreSQL intends to execute a query.

### 15.1. EXPLAIN does not run the query

```sql
EXPLAIN
SELECT *
FROM orders_index_demo
WHERE customer_id = 42;
```

The command displays the projected plan and estimated costs; it does not execute the query body the way `EXPLAIN ANALYZE` does.

### 15.2. EXPLAIN ANALYZE executes the query

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM orders_index_demo
WHERE customer_id = 42;
```

This command actually runs the `SELECT` and measures metrics. For write statements (`INSERT`, `UPDATE`, `DELETE`), `EXPLAIN ANALYZE` **executes real changes**. Do not run it in production just to inspect a plan without understanding the impact; a controlled check technique is wrapping in a transaction and rolling back, though triggers, sequences, and external side effects that cannot be undone must still be considered.

### 15.3. Common nodes

| Node | General meaning |
|---|---|
| `Seq Scan` | Sequential table scan |
| `Index Scan` | Traverse index then read required rows |
| `Index Only Scan` | Can return results from index if visibility allows |
| `Bitmap Index Scan` | Find matching TIDs and build a bitmap |
| `Bitmap Heap Scan` | Read heap using bitmap, verify conditions |
| `Sort` | Sort results |
| `Nested Loop` | For each outer row, find matching inner rows |
| `Hash Join` | Use a hash table to perform the join |
| `Merge Join` | Join two inputs already sorted by compatible keys |

A query might use an index scan at one node yet still incur high costs at another node. Do not judge indexing simply by "seeing the word Index" in the plan.

### 15.4. Cost is not wall-clock time

`cost=startup..total` fields are internal relative cost units of the planner, not milliseconds. `actual time` in `EXPLAIN ANALYZE` is the measured execution time for that run, though it is still affected by cache, system load, data state, and environment.

### 15.5. Comparing estimates with actuals

If the planner predicts 100 rows but actually returns 100,000 rows, the index choice may no longer be appropriate. Check:

- Are statistics stale?
- Is the data skewed or correlated across columns?
- Do query parameters cause selectivity to vary widely?
- Is `ANALYZE` or extended statistics needed?
- Does the query contain expressions making estimation hard for the planner?

Do not force the planner to use an index by changing system-wide settings just because a single plan looks unexpected. Understand the root cause first.

## 16. Statistics and ANALYZE

The planner needs to estimate how many rows match conditions. PostgreSQL stores column statistics such as value distributions, most common values, and histograms in system statistics catalogs.

After bulk-loading data or significantly altering distributions, you can run:

```sql
ANALYZE orders_index_demo;
```

`ANALYZE` collects sample statistics for the planner to estimate cardinality. Autovacuum can also trigger `analyze` according to configured thresholds, though after a large bulk load, running `ANALYZE` proactively can be helpful.

### 16.1. Extended statistics

Some columns are correlated or interdependent. For example, `country_code` and `currency_code` may be strongly dependent; if the planner assumes independence, it may misestimate combined conditions.

PostgreSQL supports extended statistics for certain forms of dependencies, multi-column most common values, or distinct counts:

```sql
CREATE STATISTICS orders_customer_status_stats
    (dependencies, mcv)
ON customer_id, status
FROM orders_index_demo;

ANALYZE orders_index_demo;
```

Extended statistics are not indexes and do not directly create a data access path. They help the planner **estimate better** in matching queries.

## 17. The Cost of Indexes

### 17.1. Storage space

Each index requires its own pages. Composite indexes, many `INCLUDE` columns, and large keys can occupy substantial space. Many indexes on the same table can significantly increase total size.

### 17.2. INSERT cost

When adding a row, PostgreSQL must update every relevant index. A table with 10 indexes can incur much more write work than a table with 1 or 2 indexes, especially when indexes contain many columns.

### 17.3. UPDATE cost

If an update modifies a column participating in an index key or `INCLUDE` payload, the corresponding index may need to change. Having an index on a column can also reduce opportunities for HOT updates in PostgreSQL when the updated column belongs to a referenced index.

This does not mean removing all indexes on frequently updated columns; balance query benefit against update cost.

### 17.4. DELETE and VACUUM cost

`DELETE` creates dead row versions under MVCC; indexes must also be cleaned appropriately. `VACUUM` helps reclaim/mark reusable space and maintain visibility information. Large indexes and heavy churn can increase maintenance overhead.

### 17.5. Balancing reads and writes

| Workload | Characteristics | Approach |
|---|---|---|
| Read-heavy | Heavy reads, light writes | Can invest in more indexes for key queries |
| Write-heavy | Continuous writes, few reads | Keep only necessary indexes, avoid redundant ones |
| Mixed | Both reads and writes are substantial | Evaluate each index against overall workload |
| Append-only logs | Sequential appends, time-range queries | Consider BRIN if data has good physical correlation |

## 18. Index Maintenance

### 18.1. Monitoring usage

PostgreSQL provides statistics views such as `pg_stat_user_indexes` and `pg_stat_user_tables` to observe how often indexes are used and table activity.

Example:

```sql
SELECT
    relname AS table_name,
    indexrelname AS index_name,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

Counters can be reset and must be interpreted over the observation window. A low `idx_scan` does not automatically prove an index is useless: workloads might be seasonal, queries might be rare yet critical, or statistics might have been recently reset. Never drop an index based on a single snapshot.

### 18.2. Checking size

```sql
SELECT
    indexrelname AS index_name,
    pg_size_pretty(pg_relation_size(indexrelid)) AS index_size
FROM pg_stat_user_indexes
ORDER BY pg_relation_size(indexrelid) DESC;
```

Large size does not automatically prove an index is wrong; compare against row count, key type, query benefit, and write overhead.

### 18.3. CREATE INDEX CONCURRENTLY

On a table actively receiving writes from the application, a normal `CREATE INDEX` can block certain write operations during the build. PostgreSQL provides:

```sql
CREATE INDEX CONCURRENTLY orders_customer_date_concurrent_idx
ON orders (customer_id, ordered_at DESC);
```

`CONCURRENTLY` reduces blocking on normal write operations during construction, but performs additional scan/validation phases and consumes more time and resources. It **cannot run inside a transaction block**. If it fails, it may leave an `invalid` index that must be inspected and cleaned up before retrying.

This is an operational action requiring planning: evaluate load, free disk space, duration, locks, replication lag, and migration tool behavior. Do not put concurrent index creation into an automatic transactional migration without verifying how the migration runner executes it.

### 18.4. REINDEX

If there is a specific reason such as index corruption or needing a rebuild, PostgreSQL supports `REINDEX`. Do not run it simply because someone claims an index is "old". Identify the cause, PostgreSQL version, free space, and locking behavior. `REINDEX CONCURRENTLY` has its own constraints and does not apply to every object or situation.

## 19. Common Index Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Indexing every column | Increases storage and write costs | Index only for important queries |
| Creating an index duplicating the PK | Redundant structure and writes | Remember PK already creates a unique index |
| Looking only at column names, not queries | Wrong composite index column order | Analyze `WHERE`, `JOIN`, `ORDER BY`, and `LIMIT` |
| Wrong column order in composite index | Queries cannot narrow key ranges well | Lead with equality-filtered columns per workload |
| Expecting B-tree to optimize `LIKE '%text%'` | Queries still scan many rows | Consider trigram GIN/GiST or full-text search |
| Casting/functions on columns without a matching expression index | Base column index may not be used | Rewrite conditions suitably or create an expression index |
| Assuming FK auto-creates a child-side index in PostgreSQL | `JOIN`/child checks may be slow | Consider an index on the referencing column |
| Believing the planner must always use an index | Plans could become slower | Let the planner choose by cost and measure |
| Putting too many columns in `INCLUDE` | Index bloats, writes get expensive | Cover only high-value queries |
| Skipping `ANALYZE` after bulk load | Wrong cardinality estimates | Gather appropriate statistics |
| Using BRIN on random uncorrelated data | Range summaries lack selectivity | Verify correlation and workload |
| Dropping an index due to short-term low `idx_scan` | Can break rare but critical queries | Monitor across full cycles and verify queries |
| Building indexes in production without planning | Spikes load, blocks writes, or runs out of disk | Assess impact and use `CONCURRENTLY` when appropriate |
| Treating indexes as replacements for constraints | Data can still violate business rules | Use `PK`/`UNIQUE`/`FK`/`CHECK` appropriately |

## 20. Process for Selecting Indexes

A practical workflow can follow these steps:

### Step 1. Collect queries

Gather frequently executed queries, slow queries, and business-critical queries. Review reads, joins, sorts, groupings, and updates.

### Step 2. Identify predicate patterns

For each query, note:

- `WHERE` conditions.
- `JOIN` conditions.
- `ORDER BY` ordering.
- `GROUP BY` and `LIMIT`.
- Returned columns.
- Estimated rows to read.
- Execution frequency and criticality.

### Step 3. Choose the index type

- B-tree for common equality, range, and sorting.
- GIN for multi-key structures like arrays/JSONB/full-text per operator class.
- GiST/SP-GiST for specialized data types and operations.
- BRIN for large tables with strong physical correlation.
- Hash only when workloads are equality-only and benchmarks demonstrate benefit.

### Step 4. Choose columns and order

For composite B-trees, put equality predicates first, range predicates next, and check sort ordering. Add `INCLUDE` columns only when queries need them and the benefit is significant.

### Step 5. Measure before and after

Use `EXPLAIN`, `EXPLAIN (ANALYZE, BUFFERS)`, statistics, and representative data. Compare execution time, buffers, actual rows, and plans. Do not compare only estimated costs.

### Step 6. Evaluate write cost

Measure inserts/updates/deletes, storage size, and cache impact. An index that speeds up one `SELECT` while slowing down the whole write workload may not be worth keeping.

### Step 7. Deploy and monitor

Build indexes appropriately for current load, and monitor index state, migration errors, query latency, locks, and replication. Only drop an index after verifying no critical query depends on it.

## 21. Self-Check Exercises

### Exercise 1. Choosing an access path

A table has 100 rows. A query needs to return 90 rows. Should you insist on forcing the planner to use an index by default?

**Answer:** No. A sequential scan may be cheaper because most of the table must be read anyway. The planner should choose based on cost.

### Exercise 2. Index for customer orders

The application frequently runs:

```sql
SELECT order_id, ordered_at
FROM orders
WHERE customer_id = 15
ORDER BY ordered_at DESC
LIMIT 10;
```

**Question:** Which B-tree index is worth testing?

**Answer:** `(customer_id, ordered_at DESC)`. Customer leads for equality filtering, and date follows to support ordering within each customer. Measure against real workloads.

### Exercise 3. B-tree or GIN?

A `tags TEXT[]` column holds multiple tags per row; queries find rows containing the tag `database`.

**Answer:** GIN is usually a suitable candidate for the array containment operator `@>` with an appropriate operator class. A standard B-tree is not a natural fit for searching elements inside arrays.

### Exercise 4. BRIN

A very large log table is written nearly in chronological order, and queries frequently filter by date ranges.

**Question:** Why might BRIN fit?

**Answer:** BRIN stores summaries per page range, stays small, and can skip irrelevant ranges when timestamps correlate well with physical storage order. It still needs to check candidate rows and becomes ineffective if timestamp data is randomly distributed.

### Exercise 5. INCLUDE

A query filters by `customer_id`, sorts by `ordered_at`, and only returns `status`, `total_amount`.

**Question:** Which structure can support an index-only scan?

**Answer:** B-tree `(customer_id, ordered_at DESC) INCLUDE (status, total_amount)`. Index-only scans still depend on the visibility map and runtime conditions; they are not guaranteed solely by including enough columns.

### Exercise 6. Foreign key

In PostgreSQL, does creating `orders.customer_id REFERENCES customers(customer_id)` automatically create an index on `orders.customer_id`?

**Answer:** No. The PK on `customers` has a unique index, but the referencing column `orders.customer_id` does not automatically get an index. Consider creating one if `JOIN`s or child-row checks require it.

### Exercise 7. Partial index

Only 5% of orders are in `PROCESSING` status, and the application frequently queries those orders by creation time.

**Answer:** You can try a partial index on `created_at` with predicate `WHERE status = 'PROCESSING'`. Queries must have compatible conditions so the planner can prove the index predicate applies.

### Exercise 8. Expression index

The application frequently searches emails with `LOWER(email) = LOWER($1)`.

**Answer:** Consider an index on `LOWER(email)`. If uniqueness after normalization is required, a unique expression index can be used after resolving duplicate data.

### Exercise 9. Why did the planner not use the index?

A small table has an index on `status`, and a query fetches 80% of rows.

**Answer:** A sequential scan may be cheaper because an index scan would read many keys and many heap pages. The index is still valid; there is no need to force its use.

### Exercise 10. Reading EXPLAIN

`EXPLAIN ANALYZE` reports `Index Only Scan` but `Heap Fetches` is large.

**Question:** What does that mean?

**Answer:** The plan used the index-only path yet still had to access the heap to verify visibility for many rows. Check the visibility map, update frequency, vacuum, and workload.

### Exercise 11. Index cost

A heavily written table has 15 indexes, most of which are not used by queries.

**Question:** What are the risks?

**Answer:** Wastes storage, increases `INSERT`/`UPDATE`/`DELETE` cost, cache pressure, and maintenance overhead. Inspect statistics across a sufficiently long workload cycle, verify truly redundant indexes, and then remove them safely.

### Exercise 12. Performance measurement

After creating an index, a query runs faster on the first test run. Can you conclude the index definitely improves production?

**Answer:** Not yet. Measure multiple times with representative data and cache states, check buffers, concurrent load, other queries, and write costs. One measurement does not prove net workload benefit.

## 22. Summary

An index is an auxiliary data structure that helps the DBMS find rows or evaluate conditions more efficiently without always scanning the entire table. It provides an additional **access path**, while the optimizer decides which path fits best based on statistics, selectivity, and estimated costs.

Key points to remember:

- **B-tree** is the common choice for equality, ranges, and sorting; **Hash** focuses on equality; **GIN, GiST, SP-GiST, and BRIN** serve specialized data types and queries.
- **Composite indexes** must be designed around column order and `WHERE`, `JOIN`, `ORDER BY`, `LIMIT` patterns, not column names alone.
- **Partial indexes**, **expression indexes**, and **`INCLUDE`** can address specific query patterns, but they are not free and require compatible predicates/expressions.
- **The planner does not always use an index.** Sequential scans can be better when tables are small or queries fetch most rows.
- **`EXPLAIN ANALYZE` and `BUFFERS`** help compare estimates against reality; remember that `EXPLAIN ANALYZE` actually executes the statement.
- **Every index has write, storage, and maintenance costs.** Keep indexes with clear workload value, monitor them, and remove redundant ones after verification.

Start designing from **the actual queries that need to be served**, then choose the index type, key order, and covered columns. Measure results on representative data and evaluate both reads and writes. A good index is one that helps the workload meet requirements at a reasonable total cost—not the table with the most indexes.
