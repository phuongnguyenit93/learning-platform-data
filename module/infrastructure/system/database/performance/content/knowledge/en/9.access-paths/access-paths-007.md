# Index-Only Queries: Practical Conditions and Visibility Check Limits

## Lesson Objectives

A query can retrieve its required columns directly from an index without reading the underlying table record again. This access method is commonly called an *index-only scan* in PostgreSQL or *covering index access* in many other DBMSs. It can reduce data page reads, yet having an index that contains enough columns does not guarantee the query will always avoid touching the table.

In the **Access Paths** chapter of the **DATABASE_PERFORMANCE** module, this lesson explains the conditions under which a query can be served from an index, the role of the visibility map in PostgreSQL, and the limits imposed by MVCC visibility checks. The module teaches database performance optimization methodology grounded in workload measurement, execution plans, statistics, and data access mechanics; therefore, the decision to create a covering index must rest on execution plans, actual read counts, data state, and write overhead.

After this lesson, you will be able to:

- Distinguish a regular index scan from an index-only scan.
- Identify the columns and query predicates that must be satisfied by an index.
- Explain why PostgreSQL may still have to read the heap even when the plan shows `Index Only Scan`.
- Interpret `Heap Fetches`, buffer statistics, and metrics in `EXPLAIN (ANALYZE, BUFFERS)`.
- Evaluate the effects of `VACUUM`, data updates, long-running transactions, and index design.
- Verify the benefits of index-only queries on representative read/write workloads.

## 1. What Is an Index-Only Query?

When executing a query, the DBMS needs the values of columns used for filtering, joining, sorting, grouping, and returning results. With a regular index scan, the index helps locate matching rows, after which the engine typically accesses the table record to retrieve missing columns or check required state.

With an index-only query, every value needed by the plan can be obtained from entries in the index. If the DBMS can confirm the record is valid without reading the table's data page, it avoids the corresponding heap or clustered data page accesses.

For example, an application frequently fetches a customer's most recent orders:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

An index with `customer_id` and `created_at` as keys, while also containing `order_id`, `status`, and `total_amount` as included payload columns, can provide all values required by the query. If visibility requirements are also satisfied, PostgreSQL can use an `Index Only Scan`.

### 1.1. Index Scan vs. Index-Only Scan

| Characteristic | Index Scan | Index Only Scan |
|---|---|---|
| Role of the index | Locates matching rows | Locates rows and supplies needed values directly from the index |
| Table/heap reads | Usually accesses the heap to fetch data or check visibility | Can skip the heap when the heap page is confirmed all-visible |
| Column requirements | Output or filter columns can be fetched from the heap | Columns needed by the plan must be retrievable from the index |
| Dependence on data state | Yes | Yes; in PostgreSQL specifically, also depends on the visibility map |
| Expected outcome | Narrows search scope compared to a full table scan | Can further reduce heap accesses and I/O |

The `Index Only Scan` name in a PostgreSQL plan indicates the chosen operator type. It does not guarantee that every row is processed without reading the heap. An index-only operator can still perform heap fetches to check visibility when needed.

### 1.2. A Covering Index Is a Data Condition, Not a Plan Guarantee

The term *covering index* describes an index capable of supplying the columns a query needs. Whether the query uses it depends on the optimizer, index type, query predicates, and the DBMS's consistency mechanism.

A query can be served from an index only if:

1. The index can return all columns needed by operators in the plan, including columns for filtering, joining, sorting, grouping, and output.
2. The index type and operator class support retrieving the original values.
3. The query's predicates are compatible with the index keys, index expressions, or partial index predicate.
4. The DBMS's visibility-checking mechanism allows confirming records without reading the table, or tolerates the remaining table visits.
5. The optimizer estimates this access path has lower cost than alternatives.

Even when technical conditions are met, the optimizer may still pick a sequential scan if the table is small, the query reads most of the data, or index plus heap access costs are unfavorable.

## 2. Columns That Must Be Present in the Index

Before creating a covering index, read the entire query and identify which columns are needed at each stage. Do not look only at the `SELECT` list.

For the query:

```sql
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY created_at DESC
LIMIT 20;
```

The columns play these roles:

| Column | Role |
|---|---|
| `customer_id` | Filters orders by customer |
| `status` | Filters paid orders |
| `created_at` | Orders by newest orders |
| `order_id`, `total_amount` | Returned in output |

One PostgreSQL index option could be:

```sql
CREATE INDEX idx_orders_customer_created_cover
ON orders (customer_id, created_at DESC)
INCLUDE (status, order_id, total_amount);
```

In a PostgreSQL B-tree, columns in the key list such as `customer_id` and `created_at` participate in sorting and searching. `INCLUDE` columns are stored as payload to return data without participating in B-tree navigation or key ordering. Because `status` is a filter column not in the key, the engine may have to check the predicate against the payload after finding entries by `customer_id`; effectiveness depends on how many orders each customer has and how many entries must be read.

If `status` has suitable selectivity and access order, an alternative design places it in the key:

```sql
CREATE INDEX idx_orders_customer_status_created
ON orders (customer_id, status, created_at DESC)
INCLUDE (order_id, total_amount);
```

There is no single key-order formula right for every system. Consider:

- Equality predicates (`=`) and range predicates (`<`, `>`, `BETWEEN`).
- Sort orders and the ability to satisfy `ORDER BY` from the index.
- Rows selected and value distributions for each column.
- Other queries sharing the same index.
- Write cost, index size, and cacheability.

### 2.1. INCLUDE and Payload Limits

In PostgreSQL, `INCLUDE` on a B-tree lets you store additional non-key columns in index entries. This is useful when returning columns that do not need to participate in searching or sorting.

Do not put every table column into `INCLUDE`:

- The index grows larger, consuming more storage and cache memory.
- `INSERT`, `UPDATE`, and `DELETE` must maintain extra index data.
- Updating a payload column can also trigger index writes and prevent HOT updates in PostgreSQL if the updated column belongs to an index.
- Columns with large values increase index tuple size and may hit index entry size limits.
- Wide indexes reduce entries per page, increase pages read, and degrade cache efficiency.

Include only columns with clear value for critical queries. If a query returns only a few rows, reading a few extra heap pages can be cheaper than maintaining a very wide index.

### 2.2. Partial Indexes and Query Predicates

A partial index includes only rows satisfying a predicate. For example, if the application frequently queries pending orders:

```sql
CREATE INDEX idx_orders_pending_customer
ON orders (customer_id, created_at DESC)
INCLUDE (order_id, total_amount)
WHERE status = 'PENDING';
```

The query must have a condition that the optimizer can prove implies the index predicate:

```sql
SELECT order_id, created_at, total_amount
FROM orders
WHERE status = 'PENDING'
  AND customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

If the query cannot prove `status = 'PENDING'`, the partial index may not be used. Provability depends on how expressions are written and the optimizer's inference rules; parameterizing a predicate can prevent the optimizer from proving the predicate at plan time in some cases. Always verify with `EXPLAIN`.

## 3. Why Does PostgreSQL Still Need Visibility Checks?

A key trait of PostgreSQL is that data is managed under MVCC (Multi-Version Concurrency Control). When a row is updated, PostgreSQL can create a new tuple version instead of overwriting the old version in place. Different transactions can see different versions depending on their snapshot and visibility rules.

B-tree entries store keys and tuple locations in the heap. They do not carry complete MVCC metadata to determine on their own whether the heap version is visible to the current transaction's snapshot. Consequently, even when the index holds all output columns, the executor may still need to read the heap to verify whether the tuple is visible.

This is why PostgreSQL can display an `Index Only Scan` operator while still reporting `Heap Fetches` greater than 0.

### 3.1. Visibility Map

PostgreSQL maintains a **visibility map (VM)** for each table. The visibility map tracks status at the heap-page level, not per individual tuple. Two key flags are:

- **All-visible:** every tuple on the page is known to be visible to all transactions that could possibly inspect it under current MVCC rules. When the all-visible bit is set, an index-only scan can skip visiting the heap to check visibility for entries pointing to that page.
- **All-frozen:** tuples on the page have been frozen according to PostgreSQL's transaction ID age rules, reducing future transaction ID checking work. All-frozen is a stronger state; index-only scans require the all-visible bit, not necessarily the all-frozen bit.

The visibility map is far smaller than the heap and typically stays in cache easily. When the executor reads an index entry:

1. Extract the TID (tuple identifier) pointing to the tuple's location in the heap.
2. Check the all-visible bit for the corresponding heap page.
3. If the all-visible bit is set, data from the index can be used without reading the heap to verify visibility.
4. If the bit is not set, the executor must access the heap to check whether the tuple is visible to the current snapshot.

Conceptual diagram:

```text
                 Read index entry
                        |
                        v
                 Get tuple's TID
                        |
                        v
               Check visibility map
                  /           \
        all-visible          not all-visible
             |                         |
             v                         v
      Use index value       Read heap to check MVCC
             |                         |
             +------------+------------+
                          |
                          v
               Return tuple if visible
```

The VM is page-level summary metadata. If a page contains even one tuple not yet confirmed all-visible, the page's all-visible bit is not set, even if most other tuples on the page are stable. Thus, a query reading only old rows can still incur heap fetches if those rows share a page with recent updates.

### 3.2. When Is the All-Visible Bit Cleared or Unset?

Whenever a heap page is modified in a way that could affect visibility, PostgreSQL must clear its all-visible bit to avoid skipping required checks. Common situations include:

- `INSERT`, `UPDATE`, or `DELETE` modifies the page.
- The page holds new tuple versions not yet confirmed visible to all relevant snapshots.
- `VACUUM` has not yet visited the page since the change or could not mark it all-visible.
- Long-running transactions or old snapshots prevent certain tuples from being considered visible to every active transaction.

A table with a high write rate can continuously clear the all-visible bit on hot pages. Therefore, even when an index covers every needed column, queries may still have to visit the heap frequently.

### 3.3. Role of VACUUM and Autovacuum

`VACUUM` cleans up tuple versions no longer needed by any snapshot, updates the visibility map when conditions permit, and helps maintain table health. Autovacuum performs this maintenance automatically based on thresholds and configuration.

Example in a test environment or appropriate maintenance window:

```sql
VACUUM (ANALYZE) orders;
```

- `VACUUM` performs cleanup and updates visibility information where verifiable.
- `ANALYZE` collects statistics so the optimizer can estimate row counts and choose plans.

`VACUUM` cannot mark every page all-visible in every situation. It must respect surviving snapshots and transaction ID safety horizons. Long-running open transactions, prepared transactions, replication slots, or standby feedback holding back old horizons can block cleanup and reduce all-visible marking.

Do not run `VACUUM` continuously just to try to force `Heap Fetches` to 0. Check transaction age, autovacuum status, dead tuples, write rates, `VACUUM` duration, and replication lag. `VACUUM` consumes I/O and CPU; maintain a schedule suited to the workload.

## 4. Reading Execution Plans and Heap Fetches

In PostgreSQL, use `EXPLAIN` to inspect the optimizer's planned execution. Use `EXPLAIN (ANALYZE, BUFFERS)` in an appropriate environment to run the query and observe row counts, timings, and buffer activity.

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, created_at, status, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY created_at DESC
LIMIT 20;
```

An illustrative output might look like:

```text
Index Only Scan using idx_orders_customer_created_cover on orders
  Index Cond: (customer_id = 42)
  Heap Fetches: 0
  Buffers: shared hit=8
```

The lines above illustrate structure only, not real benchmark figures.

### 4.1. Meaning of Heap Fetches

`Heap Fetches` on an `Index Only Scan` node shows how many times the executor had to visit the heap to check tuple visibility during execution. Practical interpretation:

- `Heap Fetches: 0`: during that execution, the executor needed no heap fetches to verify visibility for processed entries. This is a good sign for an index-only scan, though it does not guarantee subsequent runs will also be 0.
- Low `Heap Fetches` relative to rows processed: some heap pages are already all-visible; the remainder still required heap verification.
- High `Heap Fetches`: many entries required heap checks. Possible causes include recently modified pages, an un-updated visibility map, or snapshots blocking all-visible marking.

A heap fetch does not automatically imply a physical disk read. The heap page may already sit in shared buffers, making the access just a buffer hit. Read `Buffers: shared hit/read`, actual rows, execution time, and I/O stats together to assess actual cost.

### 4.2. Example Plan with Heap Fetches

Suppose a query uses the right covering index, yet the table just received many updates. The plan might still be:

```text
Index Only Scan using idx_orders_customer_created_cover on orders
  Index Cond: (customer_id = 42)
  Heap Fetches: 17
  Buffers: shared hit=24 read=2
```

This shows the executor had to check the heap for some entries. You cannot look only at `Index Only Scan` and conclude the query avoided the heap completely. Nor can you assume 17 fetches caused 17 disk reads; the two buffer reads in this example are buffer statistics for the illustrative node/plan and must be interpreted within the full output.

### 4.3. Other Fields to Read Together

| Field in EXPLAIN | How to use during analysis |
|---|---|
| `actual rows` and `loops` | Determine actual rows and how many times the node executed; note rows may be reported per loop depending on format |
| `Heap Fetches` | Evaluate how many heap visits were required to verify visibility in an index-only scan |
| `Buffers: shared hit/read` | Distinguish pages served from shared buffers vs. pages read into buffers during the measurement |
| `Planning Time` | Time PostgreSQL spent planning during the measurement |
| `Execution Time` | Execution duration reported by `EXPLAIN ANALYZE` |
| `Rows Removed by Filter` | Identify when many entries were read and then discarded by a node filter |
| Estimated rows vs. actual rows | Spot statistics skew that may lead to poor access path choices |

To understand heap fetch cost in context, compare multiple runs on representative data, including post-maintenance periods and heavy-write periods. Never flush system caches just to create a cold measurement without a dedicated test plan.

## 5. Other Limitations of Index-Only Scans

The visibility map is a major PostgreSQL-specific constraint, yet it is not the only factor governing effectiveness.

### 5.1. The Index Type Must Support Returning Values

Not every access method can reconstruct original values from the index. PostgreSQL B-trees support index-only scans. Certain GiST and SP-GiST operator classes can also support them. GIN generally cannot reconstruct full original values because an index entry may represent a component of a composite value.

Exact support depends on the access method and operator class. Never infer that because an index can search an expression, it can also supply full data for an index-only scan. Check the execution plan to confirm.

### 5.2. Query Needs a Column Absent from the Index

If a query requires a column not present in the index, the executor must fetch the value from the heap or the optimizer picks another access path. Example:

```sql
SELECT order_id, created_at, status, shipping_address
FROM orders
WHERE customer_id = 42;
```

If `shipping_address` is not in the index, the query cannot retrieve its full result solely from the index. You could add this column to the payload if it is small and the read workload is critical enough, yet addresses tend to be long and change to varying degrees depending on the app; weigh size, write cost, and tuple limits before doing so.

### 5.3. An Index-Only Scan May Not Be the Cheapest Plan

For queries returning most of a table, a sequential scan can be cheaper than reading many index pages and checking many heap tuples. For low-selectivity queries, an index-only scan can still read many index pages and incur heap fetches. For small tables, planning and index traversal overhead may yield no meaningful gain.

The optimizer estimates cost from statistics, settings, and storage models. If statistics are wrong, it may misestimate rows or pages to read. Therefore, check actual rows, buffers, and real execution time rather than forcing an index-only scan merely because the operator name sounds optimal.

### 5.4. Updating Payload Columns Affects Write Cost

A wide covering index speeds up some reads, yet any change touching indexed columns can raise maintenance costs. In PostgreSQL, updating any column belonging to an index (including `INCLUDE` columns) can block a HOT update for that modification. On update-heavy tables, adding payload columns can increase index writes, WAL volume, and storage footprint.

Measure both read benefits and write costs. An index that speeds up a reporting query by 5% while significantly slowing down writes on the transactional path may not be the right choice.

## 6. Differences Between PostgreSQL and Other DBMSs

The covering index concept appears across many DBMSs, yet data verification mechanisms and operator names differ.

| DBMS | Common mechanism / terms | Points to note |
|---|---|---|
| PostgreSQL | `Index Only Scan`, B-tree `INCLUDE`, visibility map | Heap tuple visibility follows MVCC; pages must be all-visible to skip heap fetches |
| SQL Server | Covering nonclustered index, `INCLUDE` columns | Nonclustered indexes can supply needed columns; row versioning and lookup behavior depend on storage engine/isolation |
| MySQL InnoDB | Covering index | Secondary indexes carry the primary key and indexed columns; MVCC/consistent read mechanics may still require accessing the clustered record in certain cases |

Do not apply PostgreSQL's visibility map concept to SQL Server or MySQL. When transferring lessons to another DBMS, check MVCC mechanics, index structures, and operator types in that exact version's documentation.

## 7. Workflow for Designing and Verifying Covering Indexes

Follow this workflow to avoid creating wide indexes that fail to deliver commensurate benefits.

**Step 1 — Select target queries.** Use workload metrics to identify SQL statements with significant frequency, latency, or total resource consumption. Record parameters, rows returned, read/write ratio, and SLAs.

**Step 2 — List required columns.** Inspect `SELECT`, `WHERE`, `JOIN`, `ORDER BY`, `GROUP BY`, and expressions. Separate columns needed as search/sort keys from columns needed only for output.

**Step 3 — Design the smallest useful index.** Choose key order according to filter predicates and access order; consider `INCLUDE` for payload columns. Review existing indexes to avoid redundant structures.

**Step 4 — Check compatibility.** Verify that the access method/operator class supports index-only scans, the query satisfies any partial index predicate, and all needed columns are retrievable from the index.

**Step 5 — Inspect the pre-change plan.** Save `EXPLAIN (ANALYZE, BUFFERS)` output as a baseline. Record access nodes, estimated/actual rows, buffers, heap fetches if already using an index-only scan, planning time, and execution time.

**Step 6 — Create the index in a test environment or via deployment workflow.** Use data with a distribution close to production. For large tables, consider index creation methods that minimize impact on writes per your PostgreSQL version and operational procedures; never modify production ad hoc.

**Step 7 — Verify after index creation and after VACUUM.** Check whether the optimizer chooses an index-only scan, what `Heap Fetches` looks like, and how buffer reads/hits change. Measure both on stable data and during heavy writes.

**Step 8 — Evaluate the whole workload.** Measure p50/p95/p99 latency, read/write throughput, CPU, I/O, WAL, index size, and maintenance time. Verify that other queries did not regress into worse plans.

**Step 9 — Keep or drop the index based on evidence.** Keep structures only when benefits clearly outweigh storage, write, and operational costs. Document the target query, baseline metrics, and post-change results.

## 8. Real-World Example: Frequently Modified Orders Table

Suppose an e-commerce system has an `orders` table with tens of millions of rows. The customer page regularly fetches the 20 newest orders. A covering index on `customer_id`, `created_at`, and output columns helps PostgreSQL avoid visiting the heap when relevant heap pages are already all-visible.

Right after a large batch of order imports, many newly added or updated pages lack the all-visible bit. The plan may still be `Index Only Scan`, yet `Heap Fetches` climbs. Once autovacuum or `VACUUM` processes eligible pages, heap fetches can drop. If long-running transactions hold back old snapshots or the table receives continuous writes, some pages cannot be marked all-visible and heap fetches continue appearing.

An illustrative measurement sequence:

1. Capture `EXPLAIN (ANALYZE, BUFFERS)` before maintenance and save `Heap Fetches`, buffers, actual rows, and execution time.
2. Check autovacuum and old transactions to understand why the visibility map does not yet reflect many all-visible pages.
3. In a test environment or suitable maintenance window, run `VACUUM (ANALYZE) orders`.
4. Re-run the exact same query, parameter set, and load conditions; compare heap fetches and buffer activity.
5. Repeat measurements during active updates to assess how durable the benefit is.

If heap fetches drop after `VACUUM` yet the query gets no faster, the main cost likely lies in reading the index, returning many rows, CPU, network, or other waits. If heap fetches remain high, examine transaction horizons, write rates, and hot pages before expanding payloads or changing the index.

## 9. Common Misconceptions

- **"If an index has all columns, PostgreSQL won't read the heap."** The visibility map still matters; pages not marked all-visible can force the executor to check tuples in the heap.
- **"Seeing an `Index Only Scan` node means Heap Fetches is 0."** These are separate metrics. Read the `Heap Fetches` field in the actual plan.
- **"`Heap Fetches` equals disk reads."** A heap fetch is a heap visit to verify visibility; the page may already reside in shared buffers.
- **"`VACUUM` immediately makes every page all-visible."** Old transactions, continuous data changes, and visibility horizons can prevent pages from being marked.
- **"All-frozen is mandatory for an index-only scan."** The directly relevant flag is all-visible; all-frozen serves transaction ID management.
- **"More `INCLUDE` columns is always better."** Wide indexes inflate storage, cache footprint, WAL, and write maintenance costs.
- **"Index-only scans are always faster than sequential scans."** When a query reads most of the table or suffers many heap fetches, a sequential scan can be cheaper.
- **"The visibility map explanation applies identically to every database."** The visibility map is a PostgreSQL mechanism; other DBMSs use their own mechanisms.

## 10. Checklist for Evaluating Index-Only Queries

- [ ] Identified critical queries from workload metrics and SLAs.
- [ ] Listed columns in `SELECT`, `WHERE`, `JOIN`, `ORDER BY`, `GROUP BY`, and expressions.
- [ ] Distinguished index key columns from `INCLUDE` payload columns.
- [ ] Confirmed the access method/operator class can return required values.
- [ ] Checked partial index predicates and query conditions if applicable.
- [ ] Inspected actual execution nodes rather than relying solely on the `Index Only Scan` name.
- [ ] Checked `Heap Fetches`, buffers, actual rows, loops, and execution time.
- [ ] Checked `VACUUM`/autovacuum, long-running transactions, and heavy-write data state.
- [ ] Measured both read gains and write, WAL, storage, and index maintenance costs.
- [ ] Compared before/after on representative data, parameters, and load levels.

## Conclusion

Index-only queries can reduce heap accesses when an index provides all needed values and the optimizer judges that path favorable. In PostgreSQL, MVCC means index entries do not carry enough information on their own to determine whether a tuple is visible to the current snapshot. The visibility map allows skipping the heap when a page is marked all-visible; if that bit is unset, the executor must read the heap to verify and `Heap Fetches` can rise.

To leverage covering indexes effectively, design keys and payloads around real queries, maintain appropriate `VACUUM` schedules, watch for long-running transactions, and read plans alongside buffer statistics. Measure both read workloads and write costs before and after changes to verify whether the index truly improves overall performance.
