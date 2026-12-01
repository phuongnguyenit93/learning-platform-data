# Hash Indexes and Their Limitations for Range Search

A hash index is a data access structure that uses a hash function to transform a search key into a representative value, thereby locating the bucket or storage slot to look up. This structure is typically suited for equality comparisons on the entire indexed key. It does not store keys in ascending order like a B-tree, so it does not directly support finding a contiguous range of keys, sorting results, or prefix searches the way a B-tree does.

Understanding the capabilities and limitations of a hash index helps you choose the right structure for a workload. For an exact lookup query such as finding an account by identifier, a hash index may be worth testing if supported by the database engine and table type. For queries retrieving data within a time range, finding minimum/maximum values, sorting, or pagination, a B-tree is usually more appropriate. Decisions must be based on real metrics, execution plans, and operational costs.

This topic belongs to the **Specialized Indexes** chapter of the DATABASE_PERFORMANCE module. The module trains database performance optimization based on workload measurements, execution plans, statistics, and data access mechanisms; therefore, choosing a hash index must be tied to actual query patterns, lookup frequency, key distribution, concurrency levels, memory, and write operation impact.

## 1. How a Hash Index Works

A hash index uses a hash function to map a key value to a hash code. This code is used to find the corresponding bucket. A bucket can contain one or more index entries, depending on the DBMS implementation. Each entry points to the record or storage location to be checked.

General lookup flow:

1. Receive the key value from the query predicate.
2. Compute the hash code using a hash function compatible with the data type and comparison rules.
3. Use the hash code to locate the bucket.
4. Inspect entries in the bucket to find matching candidates.
5. Verify the actual key via exact comparison, if required, then access the record.

For example, an application frequently looks up accounts by customer ID:

~~~sql
SELECT customer_id, customer_name, account_status
FROM customers
WHERE customer_id = ?;
~~~

If a hash index is supported on `customer_id`, the database engine can compute the hash of the parameter value and locate the corresponding bucket instead of traversing keys in sorted order. Hash indexes primarily target exact-match lookups—finding a specific single value.

### Buckets and Hash Collisions

A hash function maps a large key space into a finite space of codes or buckets. Consequently, two different keys can produce the same hash code or land in the same bucket. This phenomenon is called a collision.

Collisions do not produce incorrect results as long as the DBMS verifies the actual key before returning a record. When multiple keys share a bucket, the engine must inspect more candidate entries; buckets with heavy collisions can make queries slower than expected.

A good hash function should distribute keys relatively evenly across buckets for real-world data. However, distribution quality also depends on data types, value patterns, bucket count, and the DBMS implementation. Performance cannot be inferred solely from the fact that an index uses hashing.

### Lookup Complexity

Under good distribution and suitable load, a hash lookup typically has an expected lookup cost near O(1) relative to the number of entries to search. This is an average-case description of a hash structure, not a constant-time guarantee for every case. Heavy collisions, overloaded buckets, unfavorable memory access, high concurrency, or I/O can increase costs significantly.

A B-tree typically traverses a number of tree levels proportional to tree height, with search cost near O(log n), while offering the advantage of maintaining key order and supporting many query types. In practice, B-trees can be very fast thanks to caching, high fan-out, and well-organized pages. Never conclude that a hash index is always faster than a B-tree based solely on complexity notation.

## 2. Which Conditions Suit a Hash Index?

A hash index primarily serves equality comparisons on the indexed key. You must distinguish equality conditions from range conditions and ordering conditions.

| Query Pattern | Hash Index | B-tree |
| --- | --- | --- |
| Key = specific value | Usually suitable | Suitable |
| Key IN (several values) | May require multiple equality lookups, depending on DBMS | Suitable |
| Key >, <, >=, <= | Does not support finding an ordered key range | Suitable |
| BETWEEN two values | Not suitable | Suitable |
| ORDER BY key | Does not provide key order | Can provide key order |
| MIN/MAX on key | Cannot exploit hash order to jump directly to min/max | Can be suitable |
| String prefix search such as LIKE 'ABC%' | Does not support prefix ordering | Can support depending on collation and expression |
| Full-text or spatial search | Requires corresponding specialized index type | B-tree does not replace specialized indexes |

Exact capabilities depend on the product, version, index type, and supported operators. The table above describes common characteristics of hash indexes, not a guaranteed feature list for every DBMS.

### Exact-Match Lookups

Example:

~~~sql
SELECT session_id, expires_at
FROM sessions
WHERE session_token = ?;
~~~

If `session_token` is a key with clear comparison rules and the workload consists mainly of equality lookups, a hash index can be a candidate to test. If queries also need to fetch expired sessions by timestamp, the hash structure does not directly satisfy that part of the query.

### Range Searches

Example:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE created_at >= ?
  AND created_at < ?
ORDER BY created_at;
~~~

A hash index on `created_at` cannot identify a contiguous region from a start value to an end value, because values have been mapped to buckets rather than stored in order. A B-tree on `created_at` is usually much better suited for this query.

### Prefix Searches and Sorting

Query:

~~~sql
SELECT customer_id, customer_name
FROM customers
WHERE customer_name LIKE 'Nguyen%';
~~~

A hash index preserves no ordering relationship between strings, so it cannot jump to a region containing all values starting with `Nguyen` the way a B-tree range scan does. For prefix searches, a B-tree can be used in certain DBMSs and collations; check string comparison rules, expressions, and the execution plan. Substring searches in the middle, fuzzy matching, or full-text search may require other solutions.

## 3. Why Don't Hash Indexes Support Range Searches?

A hash function is designed to scatter key values. Two logically adjacent values do not necessarily have nearby hash codes or fall into adjacent buckets.

Example with date keys:

| Key Value | Illustrative Bucket |
| --- | --- |
| 2026-04-01 | 17 |
| 2026-04-02 | 4 |
| 2026-04-03 | 29 |
| 2026-04-04 | 11 |

Consecutive dates are scattered across different buckets. When a query requests dates from April 1 to April 4, the database engine cannot simply scan buckets from a start position to an end position as with a B-tree. It might have to inspect many or all buckets, losing the benefit of hash lookups.

This is a core structural limitation: a hash index retains the ability to determine a bucket from a single value, but does not preserve comparison order between values.

### Operations That Cannot Leverage Hash Order

- Finding all keys lying within a range.
- Finding keys greater than or less than a threshold.
- Returning results in ascending or descending key order.
- Finding the minimum or maximum key by navigating to the start/end of the index.
- Searching prefixes or lexicographical string ranges.
- Continuing keyset pagination when positioning relative to a previous/next key is needed.

If a workload has both equality and range queries on the same column, consider a B-tree as the primary index. A B-tree can support both equality and range, whereas a hash index serves a narrower set of predicates. An additional hash index is only justified when measurements prove it delivers substantial benefit and acceptable maintenance cost.

## 4. Comparing Hash Indexes and B-tree Indexes

| Criterion | Hash Index | B-tree Index |
| --- | --- | --- |
| Key organization | Maps keys to hash codes/buckets | Maintains keys in sorted order |
| Equality lookups | Primary use case | Supported |
| Range lookups | Not a design goal | Supported |
| ORDER BY | Does not provide key order | Can provide key order |
| Prefix search | Cannot rely on string ordering | Can support depending on conditions |
| Collisions | Multiple keys may share a bucket, requiring verification | No collision concept in the hash sense |
| Performance | Depends on hash distribution, buckets, cache, and implementation | Depends on tree height, page width, cache, and key distribution |
| Query flexibility | Narrower, primarily equality | Broader |
| Availability | Depends on DBMS and storage engine | Ubiquitous in relational DBMSs |

There is no universal rule that hash indexes are always faster or always smaller. A well-cached B-tree can serve equality lookups very efficiently; a hash index with frequent collisions or poor memory access patterns may bring no benefit. Always measure on your actual version, engine, data, and workload.

## 5. DBMS-Specific Differences

Calling something a "hash index" does not mean every DBMS implements the same structure or provides the same features. Be explicit about which kind of hash index you mean.

### PostgreSQL

PostgreSQL provides a hash access method for single-column indexes, serving equality comparisons supported by the corresponding operator class. Example:

~~~sql
CREATE INDEX idx_customers_customer_id_hash
ON customers USING HASH (customer_id);
~~~

PostgreSQL hash indexes do not support unique constraints and do not provide ordering for range predicates or `ORDER BY`. The structure stores hash codes, and during lookup it must recheck actual values to handle collisions. Thus results remain accurate, though collisions can increase the number of candidates checked.

Do not assume you can create a multi-column hash index in PostgreSQL using composite B-tree syntax. This hash access method supports only one column per index. If you need equality predicates on multiple columns, consider a composite B-tree index or another strategy suited to your version and workload.

### SQL Server Memory-Optimized Tables

SQL Server supports hash indexes for memory-optimized tables. Hash indexes are organized by buckets and require configuring the bucket count (`BUCKET_COUNT`). This mechanism is tied to In-Memory OLTP, not a general replacement for standard rowstore tables.

Illustrative syntax example:

~~~sql
CREATE TABLE dbo.CustomerSession
(
    SessionId bigint NOT NULL,
    CustomerId bigint NOT NULL,
    ExpiresAt datetime2 NOT NULL,
    INDEX IX_CustomerSession_SessionId
        HASH (SessionId) WITH (BUCKET_COUNT = 100000)
)
WITH (MEMORY_OPTIMIZED = ON, DURABILITY = SCHEMA_AND_DATA);
~~~

Hash indexes on memory-optimized tables fit equality lookups across the entire set of key columns. A query supplying only part of a multi-column hash index key may fail to use the hash lookup path as desired. They do not support range scans or key ordering; SQL Server also provides range nonclustered indexes for memory-optimized tables when workloads need those operations.

`BUCKET_COUNT` must be chosen based on expected unique key count and growth characteristics. Too few buckets create long collision chains; too many buckets waste memory. Consult the documentation for your SQL Server version to choose settings and understand engine limits.

### MySQL and Hash Index Variants

MySQL provides hash indexes in certain engines or structures, such as `HASH` indexes in the `MEMORY` engine. These `HASH` indexes serve equality lookups and do not support ranges or key ordering like `BTREE`. InnoDB has an Adaptive Hash Index, which is an internal mechanism built automatically based on repeated access patterns; it is not a user-declared `HASH` index via a standard `CREATE INDEX` statement.

Therefore, when discussing hash indexes in MySQL, distinguish the storage engine and specific mechanism. Do not assume an InnoDB table can be switched to a user-designed hash index like the `MEMORY` engine.

### Application Principles

Before writing DDL, confirm:

- Whether the DBMS and version support hash indexes for the target table type.
- Whether the hash index is limited to a single column or supports multiple columns.
- Which equality operators, data types, and comparison rules are supported.
- Whether unique constraints, `NULL`, partitioning, or index-only access are supported.
- Whether the hash index resides on disk or in memory and how it handles collisions.
- How the execution plan tool displays usage of the index.

## 6. Multi-Column Hash Indexes and Full Keys

Some DBMSs support hash indexes with multiple key columns, but lookups typically require supplying equality values for the entire key. For example, with a hash key `(tenant_id, external_id)`, a matching query would be:

~~~sql
SELECT record_id, payload
FROM external_records
WHERE tenant_id = ?
  AND external_id = ?;
~~~

If only `tenant_id` is filtered without `external_id`, the database engine cannot compute a bucket for the full key and cannot use the hash index effectively. Exact behavior depends on the engine; PostgreSQL hash indexes do not support composite keys, whereas some in-memory implementations may support multi-column keys.

With a B-tree `(tenant_id, external_id)`, the leftmost prefix can serve both queries filtering only `tenant_id` and queries filtering both columns. This is a major advantage when a workload queries at multiple key granularities.

Do not confuse a multi-column hash index with an application function that concatenates two values into a string and hashes them into a single column. Building a synthetic composite key yourself requires handling delimiters, encoding, `NULL`, collation, collisions, and format changes; it can also destroy the ability to look up individual components. Only use a synthetic composite key when data modeling and uniqueness are clearly defined.

## 7. Key Distribution, Collisions, and Bucket Sizing

Hash index performance depends heavily on how keys are distributed. When many keys map to the same bucket, a single lookup must inspect more entries. Bucket counts and how full buckets are handled vary by DBMS.

### Too Few Buckets

If the bucket count is much smaller than the number of unique keys, many keys share buckets. Long collision chains can slow down lookups and increase update costs. For hash indexes requiring a configured bucket count, estimate the number of unique keys across the expected lifecycle, not just row counts on deployment day.

### Too Many Buckets

Allocating too many buckets can waste memory or structural space. For in-memory hash indexes, a large bucket array consumes part of the RAM budget needed by the application and data. As the system grows, the initial configuration may no longer fit.

### Skewed Data and Hash Distribution

A column with a skewed value distribution does not necessarily mean the hash function distributes buckets poorly; a good hash function can scatter different common values. However, many records sharing the exact same logical key still represent duplicate-key entries, and a hot key can create concentrated access load. Distinguish collisions caused by hash codes/buckets from hotspots caused by frequently accessing the same key value.

### Monitoring Appropriate Metrics

Depending on the DBMS, you can monitor:

- Bucket count and unique key count.
- Average or maximum entries per bucket.
- Empty bucket ratio and collision distribution.
- Memory footprint of the bucket array.
- Lookup counts, lookup duration, and index usage.
- Locks/latches or contention on hot data regions.

Not every DBMS exposes full bucket metrics. Use whatever statistics the platform provides combined with latency, CPU, memory, and I/O measurements to evaluate.

## 8. Data Types and Comparison Rules

A hash index works correctly only when the hash function and key comparison are compatible. Values considered equal under SQL semantics must be handled consistently in the index structure.

Factors to watch:

- **Data types:** implicit type conversions can prevent queries from using the index or alter comparison behavior.
- **Collation:** strings may be compared case-sensitively or by locale rules; the hash function must align with these semantics.
- **Data normalization:** if the application normalizes codes before writing but fails to normalize parameters when searching, results may not match as expected.
- **NULL:** `= NULL` comparisons never return true in SQL; how a hash index handles `NULL` and whether it works with `IS NULL` depends on the DBMS.
- **Custom types:** operator classes or hash functions must be supported and guaranteed consistent with the equality operator.

For example, if user codes are treated as case-insensitive, standardize normalization or collation between storage and lookup. Do not hash lowercased strings in the application while the database compares under a different rule, unless that normalized key is explicitly part of the data model.

## 9. Hash Index Does Not Mean Hash Join or Hash Partitioning

These techniques all use hashing, yet solve different problems:

| Concept | Purpose | Lifetime |
| --- | --- | --- |
| Hash index | Provides an access path to locate records by equality key | Index structure maintained alongside data |
| Hash join | Joins two datasets by building and probing a hash table during query execution | Usually exists for the duration of the operator execution |
| Hash partitioning | Distributes rows across partitions based on a hash of the key | Long-term data organization/distribution method |
| Hash aggregate | Groups or aggregates data using a hash structure during execution | Usually exists for the duration of the operator execution |

A query can use a hash join even without a hash index. Conversely, a hash index can serve equality lookups without a hash join. Hash partitioning also does not automatically create a hash index for queries on the table.

Do not see the word "hash" in an execution plan and conclude the query is using a hash index. Read the specific operator name and access path reported by the DBMS.

## 10. When Should You Consider a Hash Index?

A hash index is worth considering when the workload has these characteristics:

- Most target queries are equality lookups on the full key.
- The key has a well-supported data type and comparison semantics.
- Range scans or ordering on that key column are not needed.
- Key count and growth are predictable.
- The DBMS supports hash indexes for the right table type and deployment environment.
- Metrics prove that the existing B-tree or access path is a bottleneck.
- Memory, collision, update, and operational costs are acceptable.

Example workloads that may fit include session lookups by token, record lookups by a unique external ID, or accessing a memory-optimized table by full-key equality. Even so, a B-tree may still be the better choice thanks to its flexibility, range support, and maturity in the DBMS.

### When Not to Prioritize a Hash Index

- Queries need to search a range of values.
- Queries need `ORDER BY`, `MIN`, `MAX`, or key-ordered pagination.
- Many queries provide only a subset of a composite key.
- Data grows rapidly without predictable sizing or proper bucket/memory allocation.
- The workload is write-heavy and hash index maintenance outweighs read gains.
- The DBMS or engine does not support the desired hash index type.
- There is no evidence that the B-tree or current access path is a bottleneck.

## 11. Metric-Driven Hash Index Evaluation Workflow

Before creating a hash index, define the query pattern and capture a baseline:

1. **Collect workload data:** identify fingerprint, frequency, equality/range ratio, lookup counts, p50/p95/p99, and total time.
2. **Verify DBMS support:** check version, engine, data types, key limits, and supported operators.
3. **Evaluate keys:** inspect unique key count, duplicates, growth rate, hotspots, and comparison rules.
4. **Read execution plans:** identify current access paths, rows read, lookups, scans, and actual timings.
5. **Design the experiment:** specify the candidate hash index, bucket count or memory limits if applicable; prepare both equality and secondary workloads to measure side effects.
6. **Measure in a representative environment:** keep data volume, cache, client count, and request rate comparable; test both reads and writes.
7. **Evaluate collisions and resources:** monitor buckets, memory, CPU, I/O, contention, and storage if exposed by the platform.
8. **Compare against B-tree:** measure the same queries and conditions; do not compare cost estimates alone—inspect latency, throughput, and whole-workload impact.
9. **Monitor post-deployment:** watch key growth, range queries, errors, and shared operations.

### Metrics to Compare

| Metric | Question |
| --- | --- |
| p50/p95/p99 of equality lookups | Are exact lookups faster and more consistent? |
| QPS/TPS at the same load | Can the system process more requests? |
| CPU and memory | Does hash lookup reduce total cost or consume more resources? |
| Collision count / bucket chain length | Is key distribution appropriate? |
| Lock/latch contention | Are there new hotspots or contention? |
| INSERT/UPDATE/DELETE rate | How does index maintenance affect writes? |
| Range scans and ORDER BY | Do ordered queries degrade or still require another access path? |
| Storage and maintenance | Are long-term costs acceptable? |

If the DBMS does not expose collision metrics, evaluate indirectly via latency, CPU, memory usage, and index statistics. Document observation limitations clearly in your report.

## 12. Practical Example: Session Lookup and Expiration Cleanup

A login session service has a `sessions` table:

~~~sql
CREATE TABLE sessions
(
    session_token varchar(128) NOT NULL,
    customer_id bigint NOT NULL,
    created_at timestamp NOT NULL,
    expires_at timestamp NOT NULL
);
~~~

The application frequently validates tokens:

~~~sql
SELECT customer_id, expires_at
FROM sessions
WHERE session_token = ?;
~~~

This is an equality query on a key that can be designed to be unique. A hash index can be a candidate if the engine supports it and measurements show benefit. However, the service also has a job that deletes expired sessions:

~~~sql
DELETE FROM sessions
WHERE expires_at < CURRENT_TIMESTAMP;
~~~

The delete query needs to search a time range. A hash index on `expires_at` does not directly support range scans. A B-tree on `expires_at` is better suited for this task.

A design may need two access paths:

- An index suited for equality lookups by `session_token`.
- A B-tree on `expires_at` to locate expired sessions.

If the DBMS does not support a suitable hash index, a B-tree on `session_token` can still serve equality queries very well. Do not add a hash index just because the name sounds right for the query. Measure improvement over a B-tree and include the cost of updating both indexes on every session creation or renewal.

## 13. Common Mistakes

- **Using a hash index for ranges:** hashing does not preserve key order, so it cannot scan contiguous regions efficiently.
- **Assuming hash indexes are always faster than B-trees:** real performance depends on implementation, caching, distribution, collisions, and workload.
- **Confusing hash indexes with hash joins:** the two mechanisms have different purposes and lifetimes.
- **Ignoring collisions:** many keys sharing a bucket increase the number of candidates checked.
- **Sizing bucket count by current row count:** failing to account for unique keys and future growth.
- **Using a composite key but filtering only part of it:** some engines require equality on the full key to exploit a hash index.
- **Ignoring data types and collations:** incompatible hashing and comparisons can prevent proper index usage.
- **Assuming hash indexes enforce uniqueness:** unique support depends on the DBMS; PostgreSQL hash indexes do not provide unique constraints.
- **Confusing InnoDB's Adaptive Hash Index with user-created indexes:** it is an internal engine mechanism.
- **Measuring only read queries:** overlooking write cost, memory, contention, and related range queries.

## 14. Principles to Remember

- A hash index maps keys to buckets using a hash function and primarily serves equality lookups.
- Hash collisions are normal; the DBMS must verify the actual key to guarantee accurate results.
- Hash indexes do not maintain key order, so they are not directly suitable for range scans, `ORDER BY`, `MIN`/`MAX`, or prefix searches.
- B-trees support both equality and range and can provide ordering; they are generally more versatile for mixed workloads.
- Multi-column hash indexes, bucket counts, uniqueness, and `NULL` handling depend on the DBMS and storage engine.
- Distinguish hash indexes from hash joins, hash aggregates, and hash partitioning.
- Evaluate key distribution, bucket counts, memory, collisions, hotspots, and concurrency.
- Always inspect execution plans and measure latency, throughput, resources, and write costs before deciding.

A hash index is a specialized tool for exact-match lookups. When a workload genuinely focuses on equality lookups and the DBMS provides appropriate support, it can be worth testing. When queries need range lookups, sorting, or key-ordered pagination, choose an order-preserving structure like a B-tree. Final decisions must be backed by execution plans and measurements on actual data, load, and engine behavior.
