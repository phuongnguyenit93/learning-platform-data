# Tree-Based and Hash-Based Indexes at a Foundational Level

In a Java application with durable persistence, an **index** is a structure that helps the database locate and sort records without sequentially reading the entire table on every query. The two structure families usually introduced first are **tree-based indexes** (typically B-tree/B+ tree) and **hash-based indexes** (hash index). Understanding how they organize keys, their read/write costs, and each type's limitations helps design a persistence layer aligned with real queries.

This lesson focuses on relational database indexes, particularly in Java contexts using JDBC or an ORM. Illustrative SQL uses PostgreSQL when specifying an index type; exact syntax and capabilities vary across DBMSs.

## 1. What Problem Does an Index Solve?

Suppose an **orders** table has one million orders and the application frequently asks: "Fetch the 20 newest orders for customer 42." Without a suitable access structure, the database may have to read many data pages, filter by **customer_id**, and then sort by timestamp. With an index keyed on customer and time, the query engine can locate the relevant data region, scan in order, and stop once 20 rows are found.

An index can be pictured as an auxiliary lookup table:

~~~text
Data table (rows stored across data pages)
  [row A] [row B] [row C] [row D] ...

Index on (customer_id, placed_at)
  (42, 2026-11-21 10:30) -> location/identifier of row D
  (42, 2026-11-20 09:00) -> location/identifier of row A
  (51, 2026-11-19 14:00) -> location/identifier of row C
~~~

This is a conceptual model; the actual value stored in index leaves depends on the DBMS and how the table is stored. For example, an InnoDB secondary index usually stores the primary key to look up the data row, whereas an index on a heap table may store a reference to the row location. Do not assume every index stores a "physical pointer" in the exact same way.

**Benefits:** reduces the number of pages that must be read for matching queries, can return data in indexed order, and supports uniqueness checks when an appropriate index type is used.

**Trade-offs:** an index occupies storage and must be updated on inserts, deletes, or updates to relevant columns. An index helpful for reads can still reduce write speed; the query optimizer can also skip an index if a table scan is cheaper.

### Three Concepts to Distinguish

- **Lookup key:** the indexed value, such as **customer_id** or the pair **(customer_id, placed_at)**.
- **Selectivity:** the ability of a filter predicate to retain only a small fraction of rows. A key with many distinct values often selects better than a field with only a few statuses, yet data distribution and the specific query ultimately determine cost.
- **Ordering:** tree-based indexes normally store keys in comparison order; hash indexes group keys by hash function output, so they do not carry an order useful for less-than/greater-than comparisons.

## 2. Tree-Based Indexes: B-tree and B+ tree

### 2.1. Why Use a Balanced Tree?

An ordinary binary search tree can become skewed and grow very tall. Disk-based indexes require a structure with **low height**, where each node holds many keys and aligns well with page-based reads/writes. B-trees and the B+ tree variant meet this need: they are multi-way search trees that automatically stay balanced as data changes.

In database product terminology, "B-tree index" usually denotes a family of structures; specific implementations may be close to a B+ tree. In a B+ tree, lookup keys and record references reside at the **leaf nodes**; internal nodes primarily guide navigation. Leaves are arranged in sorted order, typically convenient for sequential traversal.

~~~text
                         [30 | 60]            <- root node
                        /    |     \
                       /     |      \
              [10, 20]  [30, 40, 50]  [60, 70, 80]  <- ordered leaves
                  <---------- key-order scan ---------->
~~~

Simplified diagram: the numbers in the root node are **separator keys**, not three unique data records. Real structures can have multiple levels, many keys per node, and leaf linkage depending on the DBMS.

### 2.2. Equality Search, Range Search, and Sorting

For **customer_id = 42**, the engine starts at the root, follows the appropriate branch using separator keys, and locates the key at the leaf. It avoids comparing against every row in the table.

For **placed_at >= timestamp_cutoff**, a time-ordered index can locate the starting point and **scan subsequent keys**. This is a major advantage of trees over hashes: key order is already maintained.

If a tree has an average branching factor of **f** per node and contains **N** keys, its height is roughly proportional to **log base f of N**. Because **f** can be quite large, a tree needs only a few levels even when a table has many rows. This is an intuition about locating steps; actual cost also includes page reads, buffer cache, fetching base rows, matching row count, and whether sorting is needed.

For a query returning **k** contiguous rows in a range, think of the cost as **locating the start + scanning the matching portion**, rather than a separate search for each row. Do not treat complexity formulas as latency guarantees in milliseconds.

### 2.3. Tree Updates and Maintenance Cost

When inserting a key, the database finds the target leaf and inserts it. If the page is full, a **page split** can occur and parent nodes are adjusted; on deletion or maintenance, merges, rebalancing, or space reclamation can occur depending on the DBMS mechanism. That keeps search paths relatively short while making writes costlier.

Workloads continuously inserting monotonically increasing timestamp keys tend to concentrate at the trailing edge of the tree. Databases have concurrency coordination techniques, yet write load and contention still need observation rather than assuming tree indexes are free.

## 3. Hash-Based Indexes: Hash Index

### 3.1. Bucket Organization

A hash index passes a key through a **hash function** to determine which storage group (bucket) to check. A query searching for an exact key value can go directly to the corresponding bucket and compare entries within the bucket to confirm the key.

~~~text
Key                          Hash function            Bucket
"REF-A103" ----\
                +--------> h(k) mod num_buckets ----> [bucket 2] -> entries
"REF-C872" ----/                                      [bucket 3] -> entries
"REF-B011" ------------------------------------------> [bucket 4] -> entries
~~~

Two distinct keys **can map to the same bucket** (hash collision). This does not mean the database confuses two keys: the system still checks the actual key value and applies the query predicate. Collision handling, overflow pages, and bucket expansion vary by implementation; some hash index types use dynamic hashing.

Hash indexes are especially suited for **exact equality** conditions, such as **external_ref = 'REF-A103'**. Under ideal conditions, bucket access has an average cost near constant with respect to key count, but collisions, data page accesses, and key distribution must be accounted for; never assume a hash index is always faster than a B-tree.

### 3.2. Why Are Hash Indexes Poor for Ranges?

A hash function intentionally does not preserve ordering relationships. From **h('REF-A103')** and **h('REF-A104')**, one cannot infer which string comes first, nor can one scan all values in a range by stepping to the next bucket.

Therefore, a standard hash index does not directly satisfy:

- Range conditions: **price > 100**, **created_at BETWEEN ... AND ...**.
- Ordering requirements: **ORDER BY created_at DESC**.
- String prefix comparisons: **LIKE 'ABC%'** as a key-range scan.

It can still be used by the engine alongside other filtering steps in a complex query plan, but the hash structure itself does not provide the needed ordering.

**Terminology note:** a hash index uses a hash function to organize search keys. It does not mean the application stores passwords hashed, nor does it require developers to pre-hash a column before writing to the table.

## 4. Comparing B-tree/B+ tree and Hash Index

| Criterion | B-tree / B+ tree | Hash index |
|---|---|---|
| Principle | Ordered keys navigated via a balanced tree | Maps keys to buckets via a hash function |
| **=** condition | Suitable | Suitable |
| **<, <=, >, >=, BETWEEN** conditions | Suitable if column order and condition support it | Does not support direct key-range scanning |
| **ORDER BY**, **MIN/MAX** | Can leverage key order | Does not provide key order |
| String prefix search | Can suit certain patterns and collation/operator class configs | Not suitable for prefix traversal |
| Composite multi-column keys | Common; column order is crucial | DBMS-dependent; PostgreSQL hash index accepts only one key expression |
| **UNIQUE** constraint | Commonly used to enforce it | PostgreSQL hash index does not enforce **UNIQUE** |
| Write cost | Tree updates and occasional page splits | Bucket updates, handling collisions/overflow/expansion |
| Default choice | Flexible for most relational queries | Consider for equality-only workloads when clearly supported by DB |

This table describes structural capabilities and some PostgreSQL limitations—it is **not** an absolute speed ranking. Each DBMS has its own mechanics: PostgreSQL provides both B-tree and hash indexes; MySQL InnoDB primarily uses B+ trees for regular indexes and has an internal adaptive hash index mechanism in some configurations; do not assume **USING HASH** syntax applies identically across all engines.

## 5. Example: Designing Indexes for an Orders Table

Suppose a Java application manages orders with the following structure. This is illustrative DDL in PostgreSQL.

~~~sql
CREATE TABLE orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id  BIGINT NOT NULL,
    external_ref VARCHAR(64) NOT NULL,
    placed_at    TIMESTAMP NOT NULL,
    status       VARCHAR(20) NOT NULL,
    amount       NUMERIC(12, 2) NOT NULL
);
~~~

The primary key **id** has a **PRIMARY KEY** constraint, so PostgreSQL automatically creates a corresponding B-tree index. There is no need to create a second single-column index for the same purpose.

### 5.1. Customer and Time Range Query: Choosing a Composite Tree

Scenario: the "My Orders" page fetches a customer's 20 most recent orders starting from a timestamp.

~~~sql
SELECT id, placed_at, amount
FROM orders
WHERE customer_id = 42
  AND placed_at >= TIMESTAMP '2026-11-01 00:00:00'
ORDER BY placed_at DESC
LIMIT 20;
~~~

Suitable index:

~~~sql
CREATE INDEX idx_orders_customer_placed
    ON orders (customer_id, placed_at DESC);
~~~

**customer_id** comes first to identify the customer's group via equality. Within that group, **placed_at** is ordered conveniently for range filtering and fetching the latest orders. Depending on row count, cache state, and table access costs, the optimizer may choose an index scan followed by row fetches, or another plan.

**Leftmost prefix rule:** with a tree index on **(customer_id, placed_at)**, a predicate on **placed_at** alone generally cannot leverage the leading part to narrow the search region as effectively as when **customer_id** is present. If the application frequently queries orders across **all** customers by time, evaluate the need for a separate index starting with **placed_at**. Do not create it automatically if the workload does not need it.

Ascending/descending order in an index and backward scanning capability also depend on DBMS mechanics; for some `ORDER BY` shapes, a reverse-ordered tree can still return results efficiently. Separate `ASC` and `DESC` indexes are not always needed.

### 5.2. Lookup by Reference Code: Two Options

Scenario: a service looks up an order by a partner-supplied code.

~~~sql
SELECT id, customer_id, status
FROM orders
WHERE external_ref = 'REF-A103';
~~~

The flexible default choice is B-tree:

~~~sql
CREATE INDEX idx_orders_external_ref
    ON orders (external_ref);
~~~

If each **external_ref** must identify only one row, use **UNIQUE** so the database **enforces** the integrity rule:

~~~sql
-- Use this instead of a regular index when data uniqueness must be guaranteed.
ALTER TABLE orders
    ADD CONSTRAINT uq_orders_external_ref UNIQUE (external_ref);
~~~

With PostgreSQL and a dedicated equality-lookup workload, one can **benchmark** a hash index:

~~~sql
-- PostgreSQL: alternative option for benchmarking; do not create
-- alongside a B-tree on the same column just assuming "hash must be faster".
CREATE INDEX idx_orders_external_ref_hash
    ON orders USING HASH (external_ref);
~~~

PostgreSQL hash indexes serve equality comparisons; they do not enforce `UNIQUE` and do not replace sorting/range needs. If the code must be guaranteed unique, prefer a **UNIQUE** constraint (backed by a B-tree). In real deployment, **choose one option based on requirements and measurement**; the statements above are alternatives to compare, not a sequence of commands to run one after another in production.

### 5.3. A Low-Cardinality Column Is Not Necessarily a Good Index

Suppose status consists only of **PENDING**, **PAID**, and **CANCELLED**, and most of the table has status **PAID**. The query **WHERE status = 'PAID'** may return too many rows; reading through an index and repeatedly jumping back to table pages can cost more than a table scan.

Therefore, **"having an equality condition" is not sufficient to conclude "a hash index must be used."** You must know the matching row fraction, which columns are selected, whether there is an additional time bound or `LIMIT`, and current statistics. For a particularly common predicate, one might evaluate a composite index or a PostgreSQL **partial index**, but that is an optimization step grounded in real queries.

## 6. Reading Query Plans Instead of Guessing

Before creating an index on a live system, take representative queries and inspect the database's plan. Example in PostgreSQL:

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, placed_at, amount
FROM orders
WHERE customer_id = 42
  AND placed_at >= TIMESTAMP '2026-11-01 00:00:00'
ORDER BY placed_at DESC
LIMIT 20;
~~~

In the output, watch for:

1. **Seq Scan / Index Scan / Index Only Scan / Bitmap Index Scan:** which read method the optimizer chose. "Having an index" does not guarantee an "Index Scan."
2. **Index Cond** and **Filter:** which predicate narrows the index read range and which predicate still has to be filtered afterward.
3. Estimated **rows** and **actual rows:** large discrepancies can point to stale statistics, skewed data, or correlations between columns.
4. **Buffers**, pages read or found in cache, plus execution time: helps understand I/O cost rather than looking only at total runtime from one execution.
5. **Sort** and returned row count: an appropriate index can reduce or eliminate a sort step, especially when **LIMIT** is small.

**EXPLAIN ANALYZE actually executes the query.** When inspecting `INSERT`, `UPDATE`, or `DELETE` statements, use an appropriate test environment/transaction so data is not unintentionally modified. With the `SELECT` example above, execution is a read query.

Compare on sufficiently representative data, under the same conditions, and across multiple runs since caching alters results. If a table is small or a condition returns most rows, **Seq Scan** may be the sensible choice. Avoid forcing the optimizer just to see a desired index name.

## 7. Connecting to the Persistence Layer in Java

An ORM such as JPA/Hibernate or JDBC code does not make a SQL query indexed on its own. The database looks at the **actual SQL**, parameters, statistics, and index structures when planning. Therefore, inspect the SQL generated by the ORM if query performance falls short of expectations.

Example JDBC method querying in the exact column order of the composite index in section 5.1:

~~~java
// Assumes a valid Connection and imports for java.sql.*,
// java.time.LocalDateTime, java.util.ArrayList, java.util.List.
public List<Long> findRecentOrderIds(
        Connection connection,
        long customerId,
        LocalDateTime fromTime) throws SQLException {

    String sql = "SELECT id FROM orders "
            + "WHERE customer_id = ? AND placed_at >= ? "
            + "ORDER BY placed_at DESC LIMIT ?";

    try (PreparedStatement statement = connection.prepareStatement(sql)) {
        statement.setLong(1, customerId);
        statement.setObject(2, fromTime); // JDBC 4.2: LocalDateTime -> TIMESTAMP
        statement.setInt(3, 20);

        List<Long> ids = new ArrayList<>();
        try (ResultSet result = statement.executeQuery()) {
            while (result.next()) {
                ids.add(result.getLong("id"));
            }
        }
        return ids;
    }
}
~~~

**PreparedStatement** safely passes parameters and avoids concatenating user input directly into SQL strings. It does not guarantee index usage on its own: the predicate shape and index must still match. If the system stores absolute instants across multiple time zones, consider appropriate data types and time mappings (e.g., **TIMESTAMPTZ** with **OffsetDateTime** in PostgreSQL) rather than arbitrarily using timezone-less **TIMESTAMP**.

At the persistence boundary, three more principles apply:

- **Transactional consistency:** the DBMS is responsible for keeping indexes consistent with data changes on transaction commit/rollback; the application does not update index structures itself.
- **Connection errors and timeouts:** manage JDBC resources with `try-with-resources`, handle transactions explicitly, and do not blindly retry non-idempotent write operations indefinitely. Adding indexes does not fix connection failures.
- **Schema evolution:** create or alter indexes via controlled migrations; consider index build time and locking/I/O load on large tables. Online index creation syntax and transaction restrictions depend on the DBMS.

## 8. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| "Hash is always O(1), so it is always faster than a tree." | O(1) is an average-case intuition for bucket lookup; collisions, cache, row fetches, and query optimization determine real performance. |
| "B-tree is bad for equality lookups." | B-tree supports **=** very well and is usually the default choice. |
| "Having an index makes every query fast." | Predicates may be poorly selective; small tables, queries needing too many rows, or other plans may be faster. |
| "Composite index (A, B) is equivalent to (B, A)." | Column order changes prefix lookups and the ability to return ordered results. |
| "Adding an index does not affect writes." | `INSERT`/`UPDATE`/`DELETE` involving indexed keys incur extra work, storage, WAL/redo, and maintenance. |
| "Hash index checks uniqueness on all systems." | `UNIQUE` support depends on the DBMS and index type; PostgreSQL hash indexes do not enforce `UNIQUE`. |
| "Keys with the same hash value return wrong records." | The lookup engine still checks the actual key to handle collisions. |
| "Indexing a sensitive column makes data safer." | An index is an access structure, not a substitute for authorization, encryption, or data policies. |

Another common issue is applying expressions to columns: **WHERE LOWER(email) = ...** does not necessarily make effective use of a standard B-tree on **email**. Depending on the DBMS, data normalization, an expression index, or an appropriate comparison mechanism may be needed. Likewise, whether a B-tree helps **LIKE 'prefix%'** depends on collation/operator class and DBMS optimization, not every `LIKE` pattern works well.

## 9. Practical Process for Choosing an Index

1. **Collect real queries:** `WHERE`, `JOIN`, `ORDER BY`, `LIMIT`, returned row counts, and frequency.
2. **Identify access patterns:** single-value equality lookup; combined equality + range; sorting; or contiguous range scanning.
3. **Choose an initial structure:** prefer B-tree for flexibility and ordered/range queries; consider hash only for dedicated equality queries when clearly supported by the DBMS.
4. **Determine keys and column order:** weigh selectivity, placing equality columns before range/sort columns according to the query plan, avoiding multiple overlapping indexes.
5. **Measure and inspect trade-offs:** review `EXPLAIN`, read latency, write speed, storage size, index build, and maintenance overhead.
6. **Deploy via migration and monitor:** test on representative data, roll out with controls, monitor workload shifts, and adjust when necessary.

### Self-Check Exercises

**Scenario A.** A table has ten million transactions. An API searches by **transaction_code = ?**, with no sorting, and transaction codes must be unique. Which type do you start with?

**Hint:** a **UNIQUE B-tree** (or appropriate default `UNIQUE` mechanism of the DBMS) handles both equality lookups and constraint enforcement; do not switch to hash merely because the query uses `=`.

**Scenario B.** A report filters **account_id = ?**, **created_at BETWEEN ? AND ?**, and **ORDER BY created_at**. Which type is more convenient?

**Hint:** a composite B-tree starting with **account_id**, followed by **created_at**, because it can locate the account and traverse the time range in order. Re-measure with real data.

**Scenario C.** An API filters **status = 'PAID'** and returns 80% of rows. Should a hash index be added?

**Hint:** unjustified. Low selectivity makes reading through an index potentially unbeneficial; inspect row counts, returned columns, plan, and possible query adjustments.

## 10. Key Takeaways

**B-tree/B+ tree** is a balanced structure that preserves key order and suits equality lookups, range lookups, sorting, and composite keys. **Hash index** locates by bucket, primarily serving exact equality lookups, while not preserving key order. Which structure is faster depends on query patterns, data distribution, I/O costs, write load, and the specific DBMS.

In Java applications, start from **real SQL and data constraints**, design matching indexes, verify with execution plans, and manage changes through migrations. Indexing is part of sustainable persistence design: it must balance read performance, write cost, data integrity, and long-term operability.
