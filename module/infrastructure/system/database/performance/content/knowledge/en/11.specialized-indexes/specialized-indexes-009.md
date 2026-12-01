# Criteria for Selecting Index Types Based on DBMS Capabilities

No single index type fits every query. B-tree is usually a strong default choice for equality lookups, range searches, and sorting; however, queries searching text, spatial data, arrays, time-ordered data, or large-scale analytics may require specialized structures. Each DBMS supports a different set of index types, operators, and options, so the selection must depend on the workload, data types, query predicates, storage characteristics, and operational costs of the specific product in use.

This lesson belongs to the **Specialized Indexes** chapter of the **DATABASE_PERFORMANCE** module. The **DATABASE_PERFORMANCE** module teaches database performance optimization based on workload measurements, execution plans, statistics, and data access mechanisms. The module covers index design, SQL tuning, diagnosing transaction contention, I/O bottlenecks, memory, and verifying results after tuning. Therefore, choosing a specialized index must start from real queries and be verified with execution plans, load metrics, latency, throughput, and write/maintenance costs.

## 1. Choosing an Index from Data Access Needs

An index is an auxiliary structure maintained to locate or order data more efficiently. When a query matches an index structure, the database engine can read fewer pages, reduce the amount of data processed, or avoid a sort step. In return, an index consumes storage, must be updated when data changes, and can increase write, backup, recovery, and maintenance costs.

Before choosing an index type, characterize the workload with these questions:

1. **What does the query search for?** An exact value, a numeric/time range, keywords, substrings, geographic regions, elements inside JSON/arrays, or aggregations across many rows?
2. **How selective is the predicate?** Does it typically return a few rows, a small percentage, or most of the table?
3. **Is ordering required?** Does the query have `ORDER BY`, pagination, `GROUP BY`, or require chronological reading?
4. **How does the data change?** What are the read/write ratio, insertion rate, key updates, deletes, and concurrency level?
5. **What are the data's characteristics?** Small or huge table, chronologically ordered data, skewed distribution, many repeated values, or large payloads?
6. **What does the DBMS support?** Do the index type, operator class, data types, options, and version meet the query requirements?
7. **Can the outcome be measured?** Do you have a baseline, representative queries, execution plans, and metrics to confirm the benefit?

Never start by asking "which index type is fastest?" Start with "what operation does the query need on the data?" and then choose the structure capable of supporting that operation.

## 2. Key Technical Criteria

### 2.1. Operation Type and Query Operators

Each index structure is optimized for specific operations:

| Query Need | Structure Worth Considering | Example |
|---|---|---|
| Equality, range, prefix, and ordering | B-tree | `id = ?`, `created_at >= ?`, `ORDER BY name` |
| Equality on a hashed key | Hash | `session_token = ?` |
| Combining multiple low-cardinality categorical filters in read workloads | Bitmap | `status = 'ACTIVE'` in analytical queries |
| Searching words, phrases, prefixes, or relevance in text | Full-text / inverted index | Finding documents containing keywords |
| Spatial intersection, containment, or proximity | Spatial index, R-tree, or equivalent | Finding points in a region or intersecting geometries |
| Finding elements in arrays, JSON, or value sets | Inverted index such as GIN or multi-valued structure | `tags @> ...`, key/value checks |
| Filtering very large tables physically correlated with a column | BRIN or min-max index | Scanning chronologically written time-series data |
| Batch analytics across many rows and columns | Columnstore / columnar index | Monthly revenue totals by product group |

This table only gives initial direction. The same operation can be supported by multiple index types, and the DBMS may still choose a scan if the result set is wide or index access cost is high.

### 2.2. Selectivity and Distinct Value Count

Selectivity indicates how narrowly a filter condition shrinks the dataset. An index is generally useful when it eliminates most data before further processing. A column with many distinct values usually suits point lookups; a column with only a few values such as `is_active` may be less useful for a B-tree if each value matches a large portion of the table.

However, distinct value count alone is not decisive. A bitmap index can efficiently combine multiple categorical predicates in read-heavy workloads; a partial/filtered index can store only a rare subset of rows; a B-tree on a low-cardinality column still helps when one value is very rare or when it serves as a prefix of an appropriate composite index.

Measure actual distribution rather than looking only at distinct counts. A column with 100 values might be uniformly distributed or have one value covering 95% of rows. Histograms and DBMS statistics help the optimizer estimate selectivity; skewed data or stale statistics can lead to poor plan choices.

### 2.3. Read/Write Ratio and Maintenance Cost

Every index adds work to write operations. When inserting rows, deleting rows, or updating relevant columns, the database engine must maintain the index structures. In write-heavy workloads, too many indexes or wide index keys can reduce write throughput, increase I/O, and cause internal contention.

Therefore:

- Read-heavy workloads with stable queries and compact indexes have the best chance of benefiting.
- Write-heavy workloads must limit redundant indexes, wide key columns, and structures with high update costs.
- Specialized indexes can differ significantly from B-trees in build time, storage footprint, and update overhead.
- Benefits to target queries must be balanced against side effects on other queries and write operations.

### 2.4. Physical Order, Data Correlation, and Table Size

Some indexes leverage correlation between physical storage order and column values. BRIN in PostgreSQL is one example: it stores value summaries across block ranges, making it tiny and effective when data correlates strongly with the key, such as events written roughly chronologically. If data is shuffled randomly, each block range can span a wide value interval and BRIN prunes few blocks.

Columnstore fits analytical queries scanning many rows while needing only a subset of columns, because columnar storage enables compression and selective column reads. For transactional queries fetching a single row by key, B-tree or row-oriented indexes usually fit better.

## 3. B-tree: Default Choice for Many Transactional Queries

B-tree supports equality comparisons, range comparisons, range-convertible prefixes, and queries requiring key order. It is typically the first choice for primary keys, frequently looked-up foreign keys, selective filter predicates, and `ORDER BY`.

Example:

```sql
CREATE INDEX idx_orders_customer_created
ON orders (customer_id, created_at);
```

This index can support a query filtering by equality on `customer_id`, then scanning a range on `created_at`:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE customer_id = :customer_id
  AND created_at >= :from_time
  AND created_at < :to_time
ORDER BY created_at DESC;
```

B-tree is not the best choice for every search query. Leading-wildcard substring matching, relevance-ranked text search, or complex spatial queries may require other structures. If the filter range is large, a scan can still be faster.

## 4. Hash Indexes: Equality Key Lookups

A hash index maps key values through a hash function to locate the bucket containing entries with that value. This structure targets equality comparisons (`=`) and does not preserve key order like a B-tree.

Example of a matching query shape:

```sql
SELECT session_id, expires_at
FROM sessions
WHERE session_token = :token;
```

A hash index may fit if the DBMS supports it for the target data type and operator. It does not support range scans or `ORDER BY` in key order like a B-tree. Hash collision handling, structural growth, WAL logging, crash recovery, and data type limits depend on the product.

Never assume a hash index is always faster than a B-tree for equality. B-trees also support equality lookups, can additionally serve ranges and ordering, and often have more familiar operational behavior. Compare via execution plans and measurements on your exact version. In PostgreSQL, modern hash indexes are WAL-logged and crash-safe, though exact capabilities and characteristics should still be checked in version documentation; in other DBMSs, characteristics may differ.

## 5. Bitmap Indexes: Multiple Categorical Predicates in Read Workloads

A bitmap index represents value presence using bitmaps, where bits correspond to rows or storage positions. When a query combines multiple conditions on low-cardinality columns, the engine can combine bitmaps via bitwise AND/OR operations to identify matching rows.

For example, a data warehouse has `region`, `channel`, and `status` columns with finite value sets, and analytical queries routinely filter on combinations of these columns. Bitmaps can save space and combine predicates efficiently in read-heavy workloads.

However, bitmap indexes are not a safe default for tables with high concurrent writes. A single update can affect bitmaps and lock broader data ranges, depending on the implementation. In Oracle, bitmap indexes are commonly used in data warehouse and read-heavy workloads; exercise caution in OLTP systems with many concurrent update sessions. Do not generalize this behavior as a universal rule across all products.

Criteria to consider:

- Many analytical queries combining predicates on categorical columns.
- Low or moderate distinct value counts with recurring filter patterns.
- Low update rates or mostly read-only data.
- The DBMS supports bitmap indexes for that data type and workload.

## 6. Full-Text and Inverted Indexes: Content Search

Text search is usually more than exact string equality. Users may search by words, phrases, prefixes, word variants, language rules, relevance ranking, and logical operators. Full-text indexes typically tokenize text and build an inverted index mapping tokens to documents or rows containing them.

Example need:

```sql
SELECT document_id, title
FROM documents
WHERE full_text_matches(content, :search_terms);
```

The function name above merely illustrates the idea; real syntax depends on the DBMS. Full-text indexes can support word searches and relevance ranking, whereas a B-tree on the entire string typically cannot handle searching words at arbitrary positions well.

### 6.1. Tokenization, Stemming, and Language

Before indexing, the system may split text into tokens, normalize casing, strip stop words, and stem words by language. These choices directly affect search results. Vietnamese diacritics, word segmentation, proper names, product codes, and mixed strings must be tested on the actual parser configuration.

A full-text index is not automatically equivalent to arbitrary substring search. If matching a substring inside a word is required, trigram, n-gram, or a dedicated mechanism may be needed. Define search requirements and evaluate result quality, not just query speed.

### 6.2. Examples of DBMS Support

- PostgreSQL provides `tsvector`/`tsquery` types and GIN or GiST for full-text indexing.
- SQL Server provides Full-Text Search with full-text catalogs/indexes and corresponding search functions.
- MySQL provides `FULLTEXT` indexes for supported engines and column types, with version-dependent parsers and limits.
- Oracle Text provides text indexing and querying capabilities with configurable lexers/filters.

Search features, parsers, languages, syntax, and index update mechanics differ. Verify the version, storage engine, collation, and language configuration in your target environment.

## 7. GIN and GiST in PostgreSQL: Indexes for Specialized Types and Operators

PostgreSQL supports multiple access methods. Two common ones beyond B-tree are GIN and GiST; the choice depends on the operator class and the operators used by queries.

### 7.1. GIN (Generalized Inverted Index)

GIN suits multi-element values where queries search by individual components, such as arrays, `jsonb`, or `tsvector`. It stores keys for elements and lists of matching row locations/documents, resembling an inverted index model.

Example full-text search index:

```sql
CREATE INDEX idx_documents_search
ON documents USING GIN (to_tsvector('simple', content));
```

Corresponding queries must use an expression matching the index:

```sql
SELECT document_id, title
FROM documents
WHERE to_tsvector('simple', content)
      @@ plainto_tsquery('simple', 'database performance');
```

GIN is also widely used with `jsonb` and arrays when the operator class supports operators like containment or element checks. GIN can carry substantial update and storage costs because a single row can generate many index entries. Mechanisms like `fastupdate` and the pending list in PostgreSQL affect write characteristics and must be monitored according to workload.

### 7.2. GiST (Generalized Search Tree)

GiST is a generalized search tree framework allowing operator classes to define how data is partitioned and searched. It is used across domains such as spatial data, ranges, and similarity search. GiST is not a single algorithm; effectiveness depends on how the operator class represents data and operators.

Conceptual example using the PostGIS extension:

```sql
CREATE INDEX idx_places_geom
ON places USING GIST (geom);
```

This index can support spatial queries using compatible operators, such as bounding-box checks or finding intersecting objects. With PostGIS, exact spatial predicate functions commonly pair a bounding-box candidate filter from the index with exact geometric verification. Inspect the execution plan to confirm the index condition and recheck step.

### 7.3. GIN or GiST?

| Criterion | GIN | GiST |
|---|---|---|
| Fitting model | Sets of elements, tokens, key/value pairs, and inverted lookups | Generalized search tree with hierarchical bounding regions or signatures |
| Examples | Full-text, arrays, JSONB containment | Spatial, ranges, and certain similarity searches |
| Query profile | Element lookup or membership | Relationships defined by the operator class |
| Write cost | Can be high when one row generates many entries | Depends on tree splits, overlap, and operator class |
| What to check | Pending list, index size, recheck, and entry count | Selectivity, overlap, recheck, and operator class quality |

Do not pick GIN/GiST based solely on structure name. Confirm the query operator is supported by the operator class and compare on real workloads.

## 8. BRIN: Summary Indexes for Huge Physically Correlated Tables

BRIN (Block Range INdex) in PostgreSQL stores value summaries per block range rather than one entry per row. For columns whose values correlate with physical table order—such as event data typically appended chronologically—BRIN can skip many block groups that do not contain values in the queried range.

Example:

```sql
CREATE INDEX idx_events_created_brin
ON events USING BRIN (created_at);
```

Query:

```sql
SELECT event_id, created_at, event_type
FROM events
WHERE created_at >= TIMESTAMP '2026-10-01 00:00:00'
  AND created_at <  TIMESTAMP '2026-10-02 00:00:00';
```

BRIN is typically far smaller than a B-tree because it stores summaries per block range. It suits large tables with physically ordered or well-correlated data and range-filtered queries. It can perform poorly when data is written or shuffled randomly, because many block ranges will have min/max bounds overlapping the query range.

Factors to measure include `pages_per_range`, selectivity, blocks pruned, blocks re-read, recheck cost, and physical correlation. BRIN does not replace B-tree for point lookups needing fast single-row location; it is a coarse block-filtering tool for large datasets.

## 9. Spatial Indexes: Location and Geometry Queries

Spatial data such as points, lines, and polygons have complex relationships: containment, intersection, within radius, or nearest neighbor. B-trees can sort individual scalar coordinates, but cannot model multi-dimensional spatial relationships well.

Spatial indexes usually use structures like R-tree or variants, or spatial operator classes on GiST. They organize bounding boxes to quickly prune objects that cannot satisfy the query predicate. Afterward, the engine may perform exact geometric checks on the candidate set.

Conceptual example:

```sql
-- PostgreSQL/PostGIS example
CREATE INDEX idx_places_location
ON places USING GIST (location);

SELECT place_id, name
FROM places
WHERE ST_DWithin(
    location,
    ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326)::geography,
    :radius_meters
);
```

When working with spatial data, check coordinate systems (SRID), measurement units, geometry vs. geography types, geometry validity, and index-supported operators. A query can use the spatial index to retrieve candidates and then recheck exact distances. If the SRID or units are wrong, results can be inaccurate even when the query runs fast.

## 10. Columnstore: Column-Oriented Analytical Queries

Rowstore keeps all columns of a row together; columnstore organizes data by column or column groups for efficient reads when queries need only a subset of columns across vast row counts. Columnstores typically offer strong compression, batch/vectorized execution, and reduced I/O for analytical workloads.

Aggregation query example:

```sql
SELECT product_category, SUM(net_amount) AS revenue
FROM sales
WHERE sale_date >= :start_date
  AND sale_date < :end_date
GROUP BY product_category;
```

If the `sales` table is huge and most of the workload is analytical, columnstore can reduce data read and accelerate aggregations. SQL Server provides clustered/nonclustered columnstore indexes; Oracle provides column-organized table/index options depending on version and features; dedicated analytical systems have their own columnar architectures.

Columnstore is not the default choice for every transactional table. Point updates, deletes, and queries fetching a few rows often fit rowstore/B-tree better. Some products support combining rowstore and columnstore, delta stores, or maintenance mechanisms to balance writes and analytics. Evaluate write latency, batch size, compression, segment elimination, and data update patterns.

## 11. Partial/Filtered Indexes and Expression/Function-Based Indexes

Some DBMSs allow indexing only a subset of rows or an expression, reducing index size and focusing on specific query patterns.

### 11.1. Partial or Filtered Indexes

A partial index (PostgreSQL) or filtered index (SQL Server) stores only rows satisfying a predicate. Example index for open orders:

```sql
-- PostgreSQL
CREATE INDEX idx_orders_open_created
ON orders (created_at)
WHERE status = 'OPEN';
```

Queries with a compatible predicate can use this compact index:

```sql
SELECT order_id, created_at
FROM orders
WHERE status = 'OPEN'
ORDER BY created_at;
```

Partial/filtered indexes are effective when the target row set is small and the predicate is stable. The optimizer must prove the query condition implies the index predicate; if written in a form that cannot be proven equivalent, the index may go unused. DBMS support rules vary.

### 11.2. Expression or Function-Based Indexes

If a workload frequently searches by an expression, some DBMSs allow indexing on an expression or computed column. PostgreSQL example:

```sql
CREATE INDEX idx_users_lower_email
ON users (lower(email));
```

Queries must use a compatible expression:

```sql
SELECT user_id, email
FROM users
WHERE lower(email) = lower(:email);
```

Oracle supports function-based indexes; SQL Server can use indexed computed columns when requirements are met; MySQL supports functional key parts in eligible versions. Confirm determinism, collation, data types, null semantics, and product-specific configuration requirements.

## 12. Index Support Map by DBMS

The table below is a high-level guide, not an exhaustive compatibility matrix. Names, engines, versions, data types, and supported operators vary; check documentation for your exact version before designing.

| DBMS | Common Types / Mechanisms | Typical Workloads |
|---|---|---|
| PostgreSQL | B-tree, Hash, GiST, SP-GiST, GIN, BRIN; partial, expression, and covering via `INCLUDE` | OLTP, JSONB/array, full-text, spatial, large time-series tables |
| MySQL (InnoDB) | B-tree/secondary index, FULLTEXT, SPATIAL; functional key parts and multi-valued indexes depending on version | OLTP, full-text search, spatial data, JSON/value arrays |
| SQL Server | Rowstore clustered/nonclustered, filtered, columnstore, full-text, spatial; indexed computed columns | OLTP, analytical reporting, full-text, and spatial data |
| Oracle Database | B-tree, bitmap, function-based, domain, spatial, text, and version-specific specialized options | OLTP, data warehouse, text, spatial, and mixed workloads |

A few notes:

- "Clustered" does not share the exact same physical meaning across all DBMSs. In SQL Server, a clustered index defines how table rows are organized by key; in InnoDB, table data is organized by the clustered primary key; PostgreSQL has a `CLUSTER` command to physically reorder a table by an index once, without automatically maintaining that order on subsequent writes.
- MySQL InnoDB uses B-trees for many secondary indexes; do not confuse tree-based storage with supporting all PostgreSQL access methods.
- PostgreSQL GIN, GiST, SP-GiST, and BRIN are distinct access methods; usability depends on operator classes.
- Full-text and spatial often require separate configurations/parsers/extensions. Creating an index successfully does not guarantee every query operator can use it.
- Features vary by version and edition; verify in the target environment.

## 13. Selection and Verification Workflow

A workflow applicable to individual queries or workload groups:

1. **Collect real queries.** Gather SQL, parameters, frequency, read/write ratio, latency, and business requirements.
2. **Classify operations.** Identify point lookup, range, sort, full-text, spatial, membership, columnar analytics, or subset filtering.
3. **Verify DBMS capabilities.** Confirm version, access methods, data types, operator classes, engine, and relevant limits.
4. **Inspect statistics and execution plans.** Review estimated/actual rows, scan/seek, filter/recheck, sort, lookup, pages read, and spills.
5. **Propose the smallest index meeting the workload.** Consider key columns, order, predicate, covering columns, and reuse across other queries.
6. **Establish a baseline.** Measure p50/p95/p99, throughput, CPU, memory, I/O, write time, and storage before changes.
7. **Run controlled tests.** Use representative data and workloads; change one primary variable at a time; verify results and correctness.
8. **Measure both benefits and costs.** Evaluate target queries, related workloads, write costs, cache impact, storage, maintenance, and backups.
9. **Decide whether to keep or drop.** Document rationale, scope, version, rollback plan, and review schedule.

Never create multiple index types simultaneously and compare only final query times. Creating B-tree, GIN, and BRIN together makes it hard to tell which structure delivered the improvement and what cost each index added. Isolate tests or use controlled experiments to attribute impact.

## 14. Scenario-Based Selection Examples

| Scenario | Initial Selection Direction | What to Verify |
|---|---|---|
| Exact account lookup by email | B-tree or unique B-tree | Uniqueness, collation, email normalization, and write frequency |
| Filtering logs by time range on a huge nearly sequential append table | BRIN or B-tree depending on selectivity and point-lookup needs | Physical correlation, block range, pruned blocks, and latency |
| Searching documents containing multiple keywords with relevance ranking | Full-text/inverted index | Parser/language, stemming, result quality, and index updates |
| Finding places within radius or intersecting geometries | Spatial index such as R-tree/GiST per product | SRID, units, bounding box, recheck, and accuracy |
| Revenue analytics by group over hundreds of millions of rows | Columnstore or columnar platform | Update rate, segment elimination, compression, batch execution |
| Filtering active records representing a small fraction | Partial/filtered index | Predicate compatibility with queries and distribution stability |
| Searching JSON by key/value or containment | GIN or multi-valued/JSON index per DBMS | Supported operators, document size, update overhead |
| Combining multiple categorical columns in a read-heavy data warehouse | Bitmap index on supporting DBMSs | Write ratio, concurrent updates, and predicate combination |

These directions are only initial hypotheses. If a query returns most of the data, a table scan may win; if data lacks the assumed properties, a specialized structure may deliver no benefit.

## 15. Common Mistakes

- **Choosing by name rather than operator:** creating GIN, GiST, or FULLTEXT without confirming the query operators are supported.
- **Assuming specialized indexes are always faster than B-tree:** specialized structures carry distinct costs and narrow applicability.
- **Ignoring versions:** syntax or features may exist only in certain versions/editions.
- **Skipping selectivity checks:** an index might read nearly the entire table and still recheck many rows.
- **Ignoring write costs:** indexes speed up reads while slowing down inserts/updates.
- **Creating duplicate/overlapping indexes:** multiple indexes serving similar query patterns waste storage and maintenance.
- **Not reading execution plans:** an index exists, yet the optimizer skips it due to cost or incompatible predicates.
- **Testing with a single parameter:** skewed data distributions can cause vastly different efficiency across query groups.
- **Ignoring correctness:** spatial indexes, full-text parsers, collations, and expression indexes can alter result semantics if misconfigured.
- **Having no maintenance plan:** overlooking statistics updates, vacuum/rebuild/reorganize, or pending list/segment cleanup depending on the product.

## 16. Self-Check Exercises

### Exercise 1: Choosing an Index for Time-Ordered Logs

An `events` table has several billion rows. The application mainly appends events chronologically; reporting queries read date ranges, while a few queries look up exact `event_id` values.

**Task:** propose index types to test and list the metrics to collect.

**Suggested answer:** you can test BRIN on `created_at` if data has strong physical correlation with time, alongside a B-tree on `event_id` for point lookups. Measure index size, pruned block ranges, blocks read, p95 latency of range queries, write latency, and maintenance costs. Do not assume BRIN replaces B-tree for point lookups.

### Exercise 2: Choosing an Index for Content Search

An `articles` table has a `body` column. Users need to find articles containing the words "database" and "performance", ranked by relevance.

**Question:** is a B-tree on `body` the first choice? Which factors must be examined?

**Suggested answer:** a full-text/inverted index is usually more suitable because the query searches for tokens and relevance. You need to select parser/language, tokenization rules, stemming, stop words, Vietnamese support if applicable, and index update behavior; verify result quality and performance on realistic query suites.

### Exercise 3: Bitmap or B-tree for a Status Column?

A data warehouse has a `status` column with four values. Analytical queries combine `status`, `region`, and `channel`; data is mostly batch-loaded and read-only. Another OLTP application updates `status` continuously.

**Question:** which index type is worth testing for the data warehouse, and why must you be cautious with OLTP?

**Suggested answer:** a bitmap index may fit read-heavy analytical workloads with low cardinality and multiple combined predicates on a supporting DBMS. For concurrent OLTP updates, maintenance cost and locking/synchronization can degrade write throughput; verify implementation behavior and measure on real workloads.

### Pre-Selection Checklist for Specialized Indexes

- [ ] Described queries, parameters, frequency, and read/write workload.
- [ ] Identified the operation: equality, range, full-text, spatial, membership, or analytics.
- [ ] Checked actual selectivity and data distribution.
- [ ] Confirmed DBMS, engine, and version support the target index type and operators.
- [ ] Checked execution plans and index/recheck/filter conditions.
- [ ] Measured baseline and defined success metrics before testing.
- [ ] Evaluated storage, write cost, cache impact, concurrency, and maintenance.
- [ ] Tested across multiple parameters and representative workloads.
- [ ] Confirmed result data and search semantics remain accurate.
- [ ] Documented rollback steps and when to re-evaluate the index.

Choosing a specialized index is a decision tied to query operations, data distribution, read/write ratios, and specific DBMS capabilities. B-tree serves as a solid foundation for many transactional queries, while hash, bitmap, full-text, GIN/GiST, BRIN, spatial, columnstore, and partial/expression indexes serve distinct access patterns. An appropriate index must be proven via execution plans and workload measurements while keeping write, memory, I/O, and maintenance costs within acceptable bounds.
