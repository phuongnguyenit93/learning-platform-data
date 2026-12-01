# Impact of SELECT *, DISTINCT, and Unnecessary Sorting

In **Database SQL**, two queries can return the exact same business data while consuming vastly different amounts of resources. One common reason is that a query **reads more columns than needed**, **deduplicates needlessly**, or **requests sorting even when the consumer does not care about order**.

Three common patterns in code:

```sql
SELECT *
FROM orders;

SELECT DISTINCT customer_id, status, ordered_at, total_amount
FROM orders;

SELECT customer_id, total_amount
FROM orders
ORDER BY total_amount;
```

None of these is automatically "invalid SQL". The issue is that each construct asks the DBMS to do distinct work:

- `SELECT *` can increase **the width of read/returned rows**, the number of pages read, and bytes over the network; it can also forfeit index-only scan opportunities.
- `DISTINCT` requires ensuring output rows are unique across **all selected expressions**. The engine may need hashing, sorting, or another deduplication step.
- `ORDER BY` requires results in a specific order. If it cannot leverage existing order from an index or upstream operator, the engine may have to run **`Sort`**, even spilling temporary files to disk.

This lesson belongs to **Indexes and Query Plans**. The goal is not to impose a blanket rule "banning `*`, `DISTINCT`, or `ORDER BY`", but to know **when each construct is genuinely needed**, read execution plans, weigh costs, and rewrite queries **without changing result semantics**.

## 1. First, Clarify the Output Requirements

Before optimizing a query, answer three questions:

1. **Which columns are actually needed?** Does a list screen need long note fields, JSON payloads, and every customer column?
2. **Does the result need deduplication?** "One row per customer" differs from "one row per order", and differs from "all joined rows minus identical duplicates".
3. **Does the data consumer need an ordering?** If it is a "20 newest orders" screen, yes. If it only needs total counts or a set of IDs for further processing, ordering may be unnecessary.

For instance, a screen showing "the 20 newest PAID orders" only needs `order_id`, `ordered_at`, and `total_amount`:

```sql
SELECT
    order_id,
    ordered_at,
    total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

This is a clear requirement: narrow columns, explicit ordering, capped row count. You must not remove `ORDER BY` because that is literally **the definition of "newest"**. Conversely, fetching entire rows with `SELECT *` and using only three columns creates wasted work, especially on tables with large text fields.

## 2. Four Concepts to Distinguish: Selection, Projection, Deduplication, Sorting

A query performs distinct kinds of work:

| Task | Familiar Syntax | Question Answered | Potential Impact |
| --- | --- | --- | --- |
| **Row filtering (selection)** | `WHERE` | Which rows are considered? | Reduces row counts when conditions are selective |
| **Column selection (projection)** | Column list after `SELECT` | Which attributes are needed? | Affects row width and covering-index eligibility |
| **Deduplication** | `DISTINCT` | Which value combinations may appear only once? | Can use sort, hash, index, or be skipped if proven unique |
| **Sorting** | `ORDER BY` | In what order should output rows appear? | May require Sort/Top-N or use index order |

Always distinguish **logical results** from **how the engine executes them**. For example:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

logically requests **unique customer IDs sorted ascending**. The engine may sort once then deduplicate, hash to deduplicate then sort, or walk an ordered index. Never conclude "`DISTINCT` guarantees two sorts".

## 3. What Is SELECT *, and Why Can It Be Expensive?

`SELECT *` requests every column exposed by the `FROM` clause. If a table has 30 columns, the database does not automatically know the application only reads three.

```sql
-- Returns all columns of orders.
SELECT *
FROM orders
WHERE customer_id = 42;
```

Whereas:

```sql
-- Returns only the columns the screen actually needs.
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 42;
```

can let the engine do less work across multiple layers.

### 3.1. Bytes Returned

A result row of three numeric/date columns is far smaller than a row carrying those three plus emails, thousand-character descriptions, or large JSON payloads. Across 10,000 rows, the gap can become megabytes or more over the network.

Beyond network bandwidth, the application must also:

- Receive data through the driver/JDBC or DBMS protocol.
- Hydrate data into objects/maps/DTOs.
- Allocate memory, run GC, or fill caches.
- Forward payload over an API to the frontend if the app tier fails to strip extra columns.

Even when the database executes quickly, total response time can still lag due to transfer and marshaling overhead.

### 3.2. Row Width Affects Intermediate Operators

If a sort has to carry many extra output columns, intermediate data blocks **can** grow substantially. For example:

```sql
SELECT *
FROM orders
WHERE status = 'PAID'
ORDER BY total_amount DESC;
```

compared with:

```sql
SELECT order_id, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY total_amount DESC;
```

When sorting, the engine may carry the columns needed to assemble the final result. Different DBMSs use different optimizations—such as sorting only keys/row locators in one pass. **Do not infer sort cost solely from the length of the SELECT list; inspect the plan and actual byte sizes.**

### 3.3. SELECT * Can Lose Index-Only / Covering Scan Opportunities

Suppose an index contains `customer_id`, `ordered_at`, `order_id`, and `total_amount`. A query needing only those columns can read most data from the index without fetching full base-table rows. Adding `note` and `payload` via `SELECT *` forces the engine back to the base table for the missing columns.

Depending on the DBMS, that extra step has different names and costs: **heap fetch**, **key lookup**, **table access by rowid**, etc.

### 3.4. SELECT * Is Also an Interface Hazard

As schemas evolve, `SELECT *` silently alters the columns received by applications, CSV exports, or APIs. Adding sensitive columns to a table also increases the risk of unintentionally exposing data.

Furthermore, when `JOIN`ing two tables sharing column names, `SELECT *` can produce duplicate column names:

```sql
SELECT *
FROM orders AS o
JOIN customers AS c
  ON c.customer_id = o.customer_id;
```

Applications mapping results by column name may struggle to tell which table's `customer_id` they got. Always declare explicit column lists and aliases.

## 4. SELECT * Is Not Always a Performance Bug

Situations where `SELECT *` can be reasonable:

- Brief exploratory ad-hoc queries during development.
- Admin tools displaying a complete single record by primary key.
- Very narrow tables where every column is genuinely used.
- Single-row lookups with tiny payloads.
- Certain internal constructs like `EXISTS (SELECT 1 ...)`: the inner SELECT projection is normally ignored.

Example:

```sql
SELECT *
FROM orders
WHERE order_id = 123;
```

If the entire order record is genuinely required, `SELECT *` matches the requirement. Still, in long-lived application code, explicit column lists establish cleaner data contracts.

**Never use `SELECT *` as the sole indicator of speed.** Selecting one column across 10 million rows can still be slow; selecting every column for one primary-key row can be instantaneous.

## 5. What Does DISTINCT Actually Compare?

`DISTINCT` removes duplicates across **the entire list of SELECT expressions**, not just one column the author "mentally focused on".

```sql
SELECT DISTINCT customer_id, status
FROM orders;
```

returns one row per distinct **`(customer_id, status)` pair**.

If customer 42 has both PAID and PENDING orders, both rows still appear:

| customer_id | status |
| ---: | --- |
| 42 | PAID |
| 42 | PENDING |

To get a list of distinct customers:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

If you include `order_id`, a unique identifier per order:

```sql
SELECT DISTINCT order_id, customer_id
FROM orders;
```

each order remains a separate row because `order_id` is already unique. Here `DISTINCT` is **logically redundant** unless rows were multiplied by a `JOIN`. An optimizer may recognize UNIQUE/PRIMARY KEY constraints and elide deduplication, though not always; never rely proactively on the DBMS cleaning up redundant clauses.

### DISTINCT with NULL

In `SELECT DISTINCT col` results, `NULL` values are treated as **one indistinguishable group** for deduplication: multiple rows with `NULL` in the same position collapse to one `NULL` entry rather than emitting multiple copies.

This does not mean `NULL = NULL` evaluates to TRUE in `WHERE`; SQL uses three-valued logic for ordinary comparisons.

### DISTINCT and String Comparison Rules

Collation and data types govern when two strings count as equal. Depending on the DBMS, case-insensitive, accent-insensitive, or trailing-space collation rules can change `DISTINCT` group counts. Never assume every system treats `'abc'` and `'ABC'` as distinct.

## 6. Where Can DISTINCT Demand Heavy Memory and CPU?

To guarantee uniqueness, the DBMS must track seen values or group matching rows.

### 6.1. Hash-Based Duplicate Elimination

One plan shape uses **HashAggregate** or a hash distinct operator. The engine builds a hash table to track distinct value combinations.

Fits well when:

- Input row count is large.
- Distinct key combinations are moderate.
- Memory is sufficient for hashing.

Risk: with massive data or huge numbers of distinct combinations, the hash table can consume large memory or spill to batches/temp files depending on the DBMS.

### 6.2. Sort-Based Duplicate Elimination

Another plan shape can:

1. Sort rows by the `DISTINCT` columns.
2. Scan the sorted stream and discard rows matching the preceding row.

In PostgreSQL this appears as **Sort** feeding **Unique**, or an ordered index scan.

Risk: large sorts can exceed allocated memory and spill to **external merge / disk sort**.

### 6.3. Leveraging Indexes or Known Uniqueness

If an index already stores keys in matching order, or the optimizer proves the output is already unique, deduplication becomes cheap or disappears.

**Accurate conclusion:** `DISTINCT` introduces **a semantic constraint** and **a potential cost**. There is no rule that "`DISTINCT` always runs a full sort", nor a rule that "`DISTINCT` is always slow".

## 7. DISTINCT vs. GROUP BY: Similarities and Differences

The two queries:

```sql
SELECT DISTINCT customer_id
FROM orders;
```

and:

```sql
SELECT customer_id
FROM orders
GROUP BY customer_id;
```

normally return the exact same set of customer IDs when no aggregates are involved.

However:

```sql
SELECT
    customer_id,
    COUNT(*) AS order_count,
    SUM(total_amount) AS total_amount
FROM orders
GROUP BY customer_id;
```

both **groups** and computes per-group metrics. Plain `DISTINCT` cannot replace aggregate expressions.

Performance-wise, `DISTINCT` and `GROUP BY` are often compiled to similar plans by the optimizer. Never replace `DISTINCT` with `GROUP BY` believing one is universally faster.

**Ordering note:** `GROUP BY` **does not guarantee** groups are returned in group-key order. If sorted output is needed, add a top-level `ORDER BY`, even if a current plan happens to emit ordered rows.

## 8. DISTINCT Should Not Patch Row-Multiplying JOINs

A very common source of redundant `DISTINCT` is a one-to-many `JOIN`.

Suppose an order has two tags:

```text
orders                  order_tags
order_id | customer_id   order_id | tag
      10 |         42          10 | sale
                                10 | email
```

When joining:

```sql
SELECT o.order_id, o.customer_id
FROM orders AS o
JOIN order_tags AS t
  ON t.order_id = o.order_id;
```

order 10 appears **twice**. Many developers "fix" this with:

```sql
SELECT DISTINCT o.order_id, o.customer_id
FROM orders AS o
JOIN order_tags AS t
  ON t.order_id = o.order_id;
```

This returns the right set of orders, yet forces the engine to produce multiplied rows only to deduplicate them afterward. Worse, it **obscures the data relationship**: the real business requirement may simply be "orders having at least one tag".

When only checking existence, write:

```sql
SELECT o.order_id, o.customer_id
FROM orders AS o
WHERE EXISTS (
    SELECT 1
    FROM order_tags AS t
    WHERE t.order_id = o.order_id
);
```

`EXISTS` does not emit one row per tag. Depending on the DBMS, the optimizer can use a **semi join**, avoiding generating unnecessary duplicates.

Still, **never replace every `JOIN + DISTINCT` mechanically with `EXISTS`**. If you need to output `tag`, count tags, or keep per-tag detail, `EXISTS` is insufficient; define the proper aggregation or result grain instead.

## 9. What Does ORDER BY Require?

`ORDER BY` mandates sorting by specific expressions and directions.

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
ORDER BY ordered_at DESC, order_id DESC;
```

This requires newer orders first; when two orders share `ordered_at`, the larger `order_id` comes first.

**Without `ORDER BY` on the outermost query**, SQL promises no row ordering, even when:

- The table has a primary key.
- The plan uses an index scan.
- Current test runs happen to look sorted.
- `GROUP BY` or `DISTINCT` happened to sort.
- An inner view or subquery had an `ORDER BY`.

Therefore, remove `ORDER BY` only when ordering **is not required**. Never strip `ORDER BY` from paginated APIs, leaderboards, top-N queries, timelines, or reports needing deterministic ordering.

## 10. How Can ORDER BY Be Expensive?

If the engine does not receive data in the requested order from an access path or upstream node, it may need a **`Sort`** operator.

Suppose a table has one million orders. The query:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
ORDER BY total_amount DESC;
```

may have to:

1. Read the rows.
2. Compare `total_amount` keys.
3. Sort the result set.
4. Emit sorted rows.

Without a row limit, this can cost noticeably more than an unordered scan. Complexity for general sorting is roughly `O(N log N)`, though exact algorithms and real costs vary.

If the dataset exceeds sort memory, the DBMS may spill to disk. Watch:

- Memory allocated/used.
- Temporary disk spill volume.
- Sort method in the execution plan.
- Row count and row width.
- Parallelism level.
- Index potential to reduce or eliminate sorting.

**Never assume `ORDER BY` always introduces a `Sort` node.** If an index and filters already yield the exact order, the engine can stream rows directly in index order.

## 11. How Can Indexes Help ORDER BY?

B-tree indexes store keys in sorted order. A fitting index can support both **filtering** and **ordered retrieval**.

Example:

```sql
CREATE INDEX idx_orders_status_time
ON orders (status, ordered_at DESC, order_id DESC);
```

Query:

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

can leverage the index in three steps:

1. Seek to the `status = 'PAID'` slice.
2. Read along `ordered_at DESC, order_id DESC` order.
3. Stop once 20 matching rows are retrieved.

Thus the engine can avoid sorting all `PAID` rows. This is a prime example of an index serving "20 newest orders".

However:

- If `status` has low selectivity and nearly the whole table is needed, a scan plus sort may still be cheaper.
- If non-indexed columns are needed, base-table lookups add random I/O that can shift plan choices.
- If `ORDER BY total_amount DESC` replaces `ordered_at DESC`, this index no longer provides the right order.
- Reversing one sort key's direction or wrapping columns in functions requires verifying index order compatibility per DBMS.
- With a small `LIMIT`, an index is usually attractive, yet final plan selection rests with the optimizer.

**Merely "having the sorted column inside an index" is not enough.** Composite key order, equality/range filters, sort directions, and tie-breaker keys all matter.

## 12. LIMIT Does Not Replace ORDER BY

```sql
SELECT order_id, ordered_at
FROM orders
LIMIT 20;
```

only asks for **any 20 rows the plan happens to emit first**; it does not mean "20 newest orders". An index change, statistics refresh, or plan shift can change which rows come back.

If you want the newest:

```sql
SELECT order_id, ordered_at
FROM orders
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

With `LIMIT` and `ORDER BY`, engines can use a **Top-N sort** (tracking only the top N candidates) instead of a full sort. In PostgreSQL this appears as `top-N heapsort` in `Sort Method`; other DBMSs show `Top` / `Top N Sort`.

Adding `LIMIT` does not always avoid sorting. Without an ordered index path, the engine must still examine every eligible row that could belong to the top N before returning results.

## 13. Where Does Unnecessary ORDER BY Commonly Appear?

### 13.1. Queries Checking Existence

If you only need to know whether a customer has any `PAID` order:

```sql
-- Unnecessary sort if the goal is solely existence.
SELECT order_id
FROM orders
WHERE customer_id = 42
  AND status = 'PAID'
ORDER BY ordered_at DESC;
```

Use:

```sql
SELECT EXISTS (
    SELECT 1
    FROM orders
    WHERE customer_id = 42
      AND status = 'PAID'
) AS has_paid_order;
```

This asks a different question: returning TRUE/FALSE without needing a list or order. The DBMS can stop on the very first match.

### 13.2. Aggregations Where Order Is Unused

```sql
SELECT status, COUNT(*) AS order_count
FROM orders
GROUP BY status
ORDER BY status;
```

If feeding metrics to a system that sorts on its own, you can drop `ORDER BY status`. Yet if a report must display statuses in fixed order, keeping `ORDER BY` makes sense.

### 13.3. ORDER BY Inside a Subquery Unused Outside

```sql
-- Do not rely on inner order to guarantee outer order.
SELECT customer_id
FROM (
    SELECT customer_id
    FROM orders
    ORDER BY ordered_at DESC
) AS x;
```

If nothing consumes that inner order, drop the subquery sort:

```sql
SELECT customer_id
FROM orders;
```

Some optimizers prune useless `ORDER BY`s; others preserve them or enforce syntax constraints. Removing **semantically meaningless** sorts makes intent clearer, while real speedups should be measured rather than assumed.

### 13.4. ORDER BY Only "To Look Tidy" in Internal APIs

If an internal API returns a set of keys consumed as an unordered set and **never displayed or paginated**, sorting millions of keys wastes work.

Conversely, if an API contract promises sorted output to callers, `ORDER BY` is **part of the contract** and must not be removed arbitrarily.

## 14. ORDER BY Clauses That Truly Carry Semantic Meaning

Never strip these merely because you see `ORDER BY`.

### 14.1. Top-N by a Criterion

```sql
SELECT order_id, total_amount
FROM orders
ORDER BY total_amount DESC, order_id DESC
LIMIT 10;
```

Removing the sort destroys the meaning of "10 highest-value orders".

### 14.2. Window Functions

```sql
SELECT
    customer_id,
    order_id,
    ordered_at,
    ROW_NUMBER() OVER (
        PARTITION BY customer_id
        ORDER BY ordered_at DESC, order_id DESC
    ) AS rn
FROM orders;
```

`ORDER BY` inside `OVER (...)` defines numbering order within each customer partition; removing it alters `ROW_NUMBER`. Still, **outer row presentation order** requires a top-level `ORDER BY` if the application relies on it.

### 14.3. Ordered Aggregates

PostgreSQL supports ordering inside aggregates:

```sql
SELECT
    customer_id,
    ARRAY_AGG(order_id ORDER BY ordered_at DESC, order_id DESC)
        AS order_ids_newest_first
FROM orders
GROUP BY customer_id;
```

This order determines element order inside the array; it is not cosmetic. Other DBMSs have different syntax for ordered string/array aggregates.

### 14.4. Picking One Specific Row via Subquery ORDER BY LIMIT

```sql
SELECT order_id, ordered_at, total_amount
FROM orders
WHERE customer_id = 42
ORDER BY ordered_at DESC, order_id DESC
LIMIT 1;
```

Ordering and limiting here pick customer 42's newest order; removing the sort picks an arbitrary order.

**Distinguish ordering "that defines which rows belong in the result" from ordering "solely for presentation".** The former directly governs business correctness.

## 15. Stable Ordering: ORDER BY on Non-Unique Columns Is Not Enough

Suppose multiple orders share the same `ordered_at`. The query:

```sql
SELECT order_id, ordered_at
FROM orders
ORDER BY ordered_at DESC
LIMIT 20;
```

leaves the relative order of tied orders undefined. Across separate pagination calls or plan changes, items at page boundaries can shift unpredictably.

Add a unique tie-breaker key:

```sql
SELECT order_id, ordered_at
FROM orders
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

Here `order_id` is unique, guaranteeing total deterministic ordering among tied timestamps.

This matters for:

- `LIMIT/OFFSET` pagination.
- Keyset / cursor pagination.
- Top-N and latest-per-group selections.
- APIs requiring deterministic ordering.

**Even deterministic ordering does not prevent OFFSET pagination drift when rows are inserted, updated, or deleted between requests.** That is a snapshot/mutation issue; keyset pagination typically mitigates part of that risk when used properly.

## 16. Combining DISTINCT with ORDER BY: Understanding Operation Order

Example:

```sql
SELECT DISTINCT customer_id
FROM orders
ORDER BY customer_id;
```

The engine must return unique customer IDs sorted ascending. Yet if you want:

> "List of customers, sorted by their most recent order"

the query:

```sql
-- PostgreSQL: invalid because ordered_at is absent from SELECT DISTINCT.
SELECT DISTINCT customer_id
FROM orders
ORDER BY ordered_at DESC;
```

does not express the requirement properly. A customer has many `ordered_at` timestamps; it is ambiguous which timestamp ranks the customer.

The right way is defining **one timestamp per customer**:

```sql
SELECT
    customer_id,
    MAX(ordered_at) AS last_ordered_at
FROM orders
GROUP BY customer_id
ORDER BY last_ordered_at DESC, customer_id;
```

Here each customer receives a clear `last_ordered_at`, then sorts by it. This is a **semantic query-design fix**, not merely a speed trick.

Depending on the DBMS, `ORDER BY` rules with `DISTINCT` differ syntactically; in PostgreSQL, `ORDER BY` expressions in `SELECT DISTINCT` must appear in the `SELECT` list.

## 17. PostgreSQL Practice Dataset

The following sections use **PostgreSQL**. Commands run in an isolated test database without touching production tables. The dataset is large enough to observe differences across projection, indexes, `DISTINCT`, and sorting, though **runtimes and plans are environment-dependent**—there is no single hardcoded plan output.

### 17.1. Creating the Schema and Table

```sql
CREATE SCHEMA sql330;

CREATE TABLE sql330.orders (
    order_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    customer_id INTEGER NOT NULL,
    status TEXT NOT NULL
        CHECK (status IN ('PAID', 'PENDING', 'CANCELLED')),
    ordered_at TIMESTAMP NOT NULL,
    total_amount NUMERIC(12,2) NOT NULL,
    note TEXT,
    payload TEXT
);
```

`payload` represents a wide text column that list screens **do not need to display**, while `note` represents optional sparse data.

### 17.2. Generating 50,000 Synthetic Orders

```sql
INSERT INTO sql330.orders
    (customer_id, status, ordered_at, total_amount, note, payload)
SELECT
    1 + (g % 1000) AS customer_id,
    CASE
        WHEN g % 10 < 7 THEN 'PAID'
        WHEN g % 10 < 9 THEN 'PENDING'
        ELSE 'CANCELLED'
    END AS status,
    TIMESTAMP '2026-01-01 00:00:00'
        + g * INTERVAL '1 minute' AS ordered_at,
    (10 + (g % 300))::NUMERIC(12,2) AS total_amount,
    CASE WHEN g % 5 = 0
         THEN 'Test note'
         ELSE NULL
    END AS note,
    REPEAT('payload-', 40) AS payload
FROM GENERATE_SERIES(1, 50000) AS gs(g);
```

Expected counts:

- **50,000** rows, `order_id` primary key.
- **1,000** distinct customers.
- `status` distributed across `PAID`, `PENDING`, and `CANCELLED`.
- `ordered_at` spanning many days from early 2026.
- `payload` holds long strings to make row-width impact visible.

If your practice machine has limited resources, reduce `GENERATE_SERIES(1, 50000)` to `(1, 5000)`; exact counts and whether Sort spills occur will differ.

### 17.3. Creating a Tags Table for One-to-Many JOINs

```sql
CREATE TABLE sql330.order_tags (
    order_id BIGINT NOT NULL
        REFERENCES sql330.orders(order_id),
    tag TEXT NOT NULL,
    PRIMARY KEY (order_id, tag)
);

INSERT INTO sql330.order_tags (order_id, tag)
SELECT o.order_id, x.tag
FROM sql330.orders AS o
CROSS JOIN (
    VALUES ('sale'), ('email')
) AS x(tag)
WHERE o.order_id <= 1000;
```

Each order from 1 to 1,000 gets **two tags**. Thus joining with `order_tags` turns each of those orders into two rows.

### 17.4. Creating Indexes for Filtering and Ordering

```sql
CREATE INDEX sql330_idx_status_time
ON sql330.orders (
    status,
    ordered_at DESC,
    order_id DESC
);

CREATE INDEX sql330_idx_customer_time
ON sql330.orders (
    customer_id,
    ordered_at DESC,
    order_id DESC
);

CREATE INDEX sql330_idx_customer_cover
ON sql330.orders (
    customer_id
)
INCLUDE (ordered_at, total_amount);
```

The third index uses PostgreSQL `INCLUDE` to store extra payload columns returnable without adding them to the index key order. Do not assume this index supports `ORDER BY ordered_at`: `INCLUDE` columns **do not establish search/sort order like key columns**.

### 17.5. Updating Statistics

```sql
ANALYZE sql330.orders;
ANALYZE sql330.order_tags;
```

`ANALYZE` provides statistics to the optimizer. You cannot meaningfully compare plans on newly populated tables if statistics are missing or stale in the test environment.

## 18. Reading EXPLAIN to Spot Unnecessary Overhead

In PostgreSQL, run:

```sql
EXPLAIN
SELECT
    order_id, customer_id, ordered_at
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

`EXPLAIN` displays the estimated plan **without executing the SELECT to return rows**. When actual measurements are needed:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id, customer_id, ordered_at
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

On lab `SELECT`s, `ANALYZE` executes the query to measure timing; `BUFFERS` reports buffer activity. **Never run `EXPLAIN ANALYZE` carelessly on production `UPDATE`/`DELETE`/`INSERT`**, because those statements modify data.

### Common Nodes and Attributes

| Name in PostgreSQL Plan | How to Read |
| --- | --- |
| `Seq Scan` | Reads table in physical order; often optimal when many rows are needed |
| `Index Scan` | Probes index and may visit table for other columns |
| `Index Only Scan` | Can return values from index; may still show `Heap Fetches` for MVCC checks |
| `Bitmap Heap Scan` | Uses a bitmap to collect row locations, then reads table pages |
| `Sort` | Sorts by `Sort Key` |
| `Unique` | Deduplicates suitably ordered input |
| `HashAggregate` | Can use hashing to group or deduplicate |
| `GroupAggregate` | Aggregates grouped input, usually relying on pre-sorted input |
| `Limit` | Caps final output rows |
| `Nested Loop`, `Hash Join`, `Merge Join` | JOIN strategies with distinct cost profiles |

Beyond node names, check:

- **`actual rows`**: how many rows actually passed through?
- **Estimated `rows`**: does it diverge sharply from actual?
- **`width`**: estimated row byte width at the node.
- **`Sort Method`** and `Memory`/`Disk` if present.
- **`Heap Fetches`** on `Index Only Scan`.
- **`Buffers: shared hit/read`**, and temp read/written depending on plan.
- **Execution Time** and `loops` count.

A `Sort` node alone does not prove a query is bad; evaluate **total cost, row count, row width, resources, and result requirements**.

## 19. Experiment 1: SELECT * vs. Explicit Column List

Measure both queries with the identical filter:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT *
FROM sql330.orders
WHERE customer_id = 42;
```

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id, ordered_at, total_amount
FROM sql330.orders
WHERE customer_id = 42;
```

Observe:

1. Does estimated **`width`** differ on plan nodes?
2. Did the plan pick `Index Scan`, `Bitmap Heap Scan`, or `Seq Scan`?
3. Are returned row counts equal? Without an extra limit, both return all orders for customer 42.
4. Do `Heap Fetches` appear if `Index Only Scan` is chosen?
5. Does client receive time (outside EXPLAIN) differ when `payload` travels over the wire?

A wide `payload` column can make `SELECT *` heavier, though the optimizer may pick the same scan path for both queries. In PostgreSQL, index-only scans **do not guarantee zero heap access**: MVCC row visibility checks depend on visibility map state.

To observe further contrast, also try:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, ordered_at, total_amount
FROM sql330.orders
WHERE customer_id = 42;
```

Because all three columns live in `sql330_idx_customer_cover`, the query has an **opportunity** for an index-only scan, depending on cost estimates and MVCC state. Do not expect every run to pick the exact same plan.

**Note:** `EXPLAIN ANALYZE` focuses on DBMS-side work; it does not fully measure transferring all rows to an application like a real API request. For large result sets, benchmark both database and client sides.

## 20. Experiment 2: DISTINCT on Already-Unique Data

Query A:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT DISTINCT customer_id
FROM sql330.orders;
```

Query B:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT DISTINCT order_id
FROM sql330.orders;
```

Query C:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT order_id
FROM sql330.orders;
```

Meaning:

- A returns 1,000 distinct customer IDs from 50,000 orders; the engine must deduplicate.
- B selects only `order_id`, which has a `PRIMARY KEY` constraint, so output is already unique.
- C omits `DISTINCT`; for `order_id`, its logical set equals B.

Compare **plans B and C** to see whether the optimizer leverages uniqueness metadata. Never assume B always runs identically to C: it depends on optimizer inference and chosen plans.

Verify row counts:

```sql
SELECT
    COUNT(*) AS all_orders,
    COUNT(DISTINCT customer_id) AS unique_customers,
    COUNT(DISTINCT order_id) AS unique_orders
FROM sql330.orders;
```

Expected: `all_orders = 50000`, `unique_customers = 1000`, `unique_orders = 50000`.

## 21. Experiment 3: DISTINCT to Patch JOIN vs. EXISTS?

### 21.1. JOIN + DISTINCT

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT DISTINCT
    o.order_id,
    o.customer_id
FROM sql330.orders AS o
JOIN sql330.order_tags AS t
  ON t.order_id = o.order_id
WHERE t.tag IN ('sale', 'email');
```

### 21.2. EXISTS

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    o.order_id,
    o.customer_id
FROM sql330.orders AS o
WHERE EXISTS (
    SELECT 1
    FROM sql330.order_tags AS t
    WHERE t.order_id = o.order_id
      AND t.tag IN ('sale', 'email')
);
```

Both should return **1,000 orders** (IDs 1–1,000), each once.

`EXISTS` directly expresses "has at least one matching tag". Logically, it avoids building a two-rows-per-order intermediate set and deduplicating afterward like `JOIN + DISTINCT`. Still, optimizers transform queries in various ways; measure real runtime performance.

If the requirement is "one row per tag of an order", **do not** replace `JOIN` with `EXISTS`. Optimization must preserve data meaning.

## 22. Experiment 4: Index-Backed ORDER BY vs. Unindexed Sort Keys

**A.** Sort by timestamp when status is filtered:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id, ordered_at, total_amount
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

Index `sql330_idx_status_time` aligns with `status = 'PAID'` and the requested order.

**B.** Sort by amount:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id, ordered_at, total_amount
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY total_amount DESC, order_id DESC
LIMIT 20;
```

Our created indexes **do not** match `total_amount DESC, order_id DESC` for `PAID` orders. The engine will likely need a Sort / Top-N sort. Yet it still has scan and optimization choices; do not hardcode node names.

**C.** Omit ordering when truly unneeded:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    order_id, ordered_at, total_amount
FROM sql330.orders
WHERE status = 'PAID'
LIMIT 20;
```

C may be cheaper, yet **cannot replace A or B** if requirements ask for "20 newest orders" or "20 highest-value orders". C means "any 20 orders".

### Recording Measurement Results

| Trial | Rows Returned | Has Sort? | Scan Type? | Execution Time | Notes |
| --- | ---: | --- | --- | --- | --- |
| A — time + LIMIT | Fill when running | Fill | Fill | Fill | Order matches index |
| B — amount + LIMIT | Fill when running | Fill | Fill | Fill | Order does not match existing indexes |
| C — LIMIT without sort | Fill when running | Fill | Fill | Fill | Different semantics from A/B |

Do not invent synthetic numbers as "expected standard EXPLAIN output". The point of practice is reading **the real plan on your machine**.

## 23. When Sorts Spill to Disk, How Do You Respond?

On large datasets, an unindexed Sort may exceed available sort memory. PostgreSQL may display in `EXPLAIN ANALYZE`:

```text
Sort
  Sort Key: total_amount DESC
  Sort Method: external merge  Disk: ...
```

This is only a **template of node/attribute names**, not measured lab output.

Remediation steps, in order of thinking:

1. **Is this sort truly needed?** If not, remove `ORDER BY`.
2. **Can you filter earlier?** Tighten `WHERE` by date, status, or tenant before sorting.
3. **Can you return Top-N instead of everything?** If the UI needs 20 rows, use `ORDER BY ... LIMIT 20`.
4. **Is there a fitting index?** Check filter keys, sort columns, key order, directions, and tie-breakers.
5. **Can you shrink output/intermediate width?** Select only needed columns.
6. **Can you fix upstream JOINs/aggregations?** Avoid row multiplication inflating sort input.
7. **Are statistics stale?** Run `ANALYZE` when needed and permitted.
8. **Is sort memory genuinely undersized for a valid sort?** Only tune memory config after measuring costs and concurrency.

### About work_mem in PostgreSQL

`work_mem` governs memory budgets for operators like Sort and hashes, yet you should never raise it globally just to silence a single query's spill. Multiple nodes in one query and many concurrent sessions allocate separate memory budgets, risking total RAM exhaustion.

For example, in a test session:

```sql
SHOW work_mem;
```

There is no universal `work_mem` value "right for every system"; measure, understand your workload, and budget for concurrency. Often, cutting unnecessary data or adding the right index is safer and more effective than raising memory.

## 24. Index-Only Scans and Covering Indexes: Limits to Remember

In PostgreSQL, a query has an `Index Only Scan` opportunity when:

- The index type supports returning stored column values.
- All needed filter/output columns reside in the index.
- The optimizer judges that path cheapest.
- MVCC / visibility map state allows avoiding most heap checks for tuple visibility.

Example:

```sql
CREATE INDEX sql330_idx_customer_cover
ON sql330.orders (customer_id)
INCLUDE (ordered_at, total_amount);
```

(Already created in Section 17; do not re-run if the index exists.)

Compatible query:

```sql
SELECT customer_id, ordered_at, total_amount
FROM sql330.orders
WHERE customer_id = 42;
```

Query likely to lose the advantage:

```sql
SELECT *
FROM sql330.orders
WHERE customer_id = 42;
```

because `*` also pulls `status`, `note`, `payload`, `order_id`, and any future columns missing from the index. Do not `INCLUDE` every column just to support `SELECT *`; wide indexes bloat storage, hurt write/vacuum speed, and waste buffer cache—often doing more harm than good.

### How Do DBMSs Name This Mechanism?

- **PostgreSQL:** `Index Only Scan` and `Heap Fetches`, governed by MVCC visibility.
- **SQL Server:** covering nonclustered index with `INCLUDE`, sometimes incurring `Key Lookup` for missing columns.
- **MySQL/InnoDB:** secondary indexes embed index keys and the primary key; `Using index` depends on covered columns, differing from PostgreSQL MVCC/`INCLUDE`.
- **SQLite:** covering indexes avoid table lookups when all requested columns live in the index.
- **Oracle:** uses index-only or index + table access by ROWID when missing columns are needed.

**The principle "narrow queries are easily covered by indexes" holds broadly, while execution paths and node names differ across DBMSs.**

## 25. DISTINCT ON and ROW_NUMBER: "One Row Per Group" Is a Different Problem

A common requirement:

> "For each customer, return only **their newest PAID order**, including that order's `order_id` and `total_amount`."

This cannot be solved accurately with:

```sql
-- Cannot identify "newest order" using plain DISTINCT.
SELECT DISTINCT customer_id, order_id, total_amount
FROM sql330.orders
WHERE status = 'PAID';
```

Because `order_id` differs per order, every order remains a distinct row.

### 25.1. PostgreSQL DISTINCT ON

```sql
SELECT DISTINCT ON (customer_id)
    customer_id,
    order_id,
    ordered_at,
    total_amount
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY
    customer_id,
    ordered_at DESC,
    order_id DESC;
```

`DISTINCT ON` is a PostgreSQL extension. It retains **the first row in each `customer_id` group according to `ORDER BY`**. Thus `ordered_at DESC, order_id DESC` is **essential to pick the right order**.

Note that in PostgreSQL, expressions in `DISTINCT ON (...)` must match the leftmost expressions of `ORDER BY` per syntax rules. Do not treat it as portable multi-DBMS SQL.

### 25.2. More Portable ROW_NUMBER

```sql
WITH ranked AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        total_amount,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM sql330.orders
    WHERE status = 'PAID'
)
SELECT
    customer_id,
    order_id,
    ordered_at,
    total_amount
FROM ranked
WHERE rn = 1;
```

This clearly expresses "rank orders inside each group and keep rank 1". `ORDER BY` inside the window is required to define **newest**; never strip it thinking all sorts are bad.

If the **final output** must also be ordered by customer:

```sql
-- Append to the end of the outer SELECT:
ORDER BY customer_id;
```

Ordering inside a window selects the right record per partition, without guaranteeing final outer row presentation order.

## 26. DISTINCT, ORDER BY, and Pagination

### 26.1. Deep OFFSET Can Be Expensive

```sql
SELECT order_id, ordered_at, total_amount
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20 OFFSET 20000;
```

Even with a matching index, the DBMS may still walk past many rows before emitting 20 rows at a deep offset. Large `OFFSET` does not let the engine "jump" to row 20,001 in O(1) time.

### 26.2. Keyset Pagination

Once the client receives a page, save **the sort key of the last row**: `last_ordered_at` and `last_order_id`.

Next page:

```sql
-- :last_ordered_at and :last_order_id are client parameters
-- taken from the last row of the previous page, not string-concatenated SQL.
SELECT
    order_id,
    ordered_at,
    total_amount
FROM sql330.orders
WHERE status = 'PAID'
  AND (ordered_at, order_id)
      < (:last_ordered_at, :last_order_id)
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20;
```

With descending order on both keys, `(ordered_at, order_id) < (...)` retrieves rows **after the cursor** from newest to oldest, provided neither key is `NULL`. PostgreSQL supports row-constructor comparisons as shown; other DBMSs may require:

```sql
AND (
    ordered_at < :last_ordered_at
    OR (
        ordered_at = :last_ordered_at
        AND order_id < :last_order_id
    )
)
```

`:...` placeholders are client/framework notation, **not pre-declared SQL variables in psql**. When running, substitute driver-native bound parameters.

Keyset pagination avoids skipping huge row counts via `OFFSET`, yet requires deterministic ordering and careful handling of mutations/cursors. It does not apply directly if users must jump to arbitrary page numbers without a cursor.

### 26.3. DISTINCT Complicates Pagination

If a result set is multiplied by a JOIN, applying `DISTINCT` after `LIMIT` incorrectly can yield fewer unique records than a full page. Conversely, `SELECT DISTINCT ... ORDER BY ... LIMIT` may have to deduplicate before picking top N. Better to understand **result grain** and eliminate row multiplication via `EXISTS` or aggregation where appropriate.

## 27. A Query with All Three Issues at Once: How to Rewrite

Suppose a list of `PAID` orders tagged `sale` was written as:

```sql
-- Likely doing much unnecessary work.
SELECT DISTINCT o.*
FROM sql330.orders AS o
JOIN sql330.order_tags AS t
  ON t.order_id = o.order_id
WHERE o.status = 'PAID'
  AND t.tag = 'sale'
ORDER BY o.ordered_at DESC;
```

Example context: the app only needs **the 20 newest orders tagged `sale`**, displaying `order_id`, `ordered_at`, and `total_amount`.

Clearer goal-aligned rewrite:

```sql
SELECT
    o.order_id,
    o.ordered_at,
    o.total_amount
FROM sql330.orders AS o
WHERE o.status = 'PAID'
  AND EXISTS (
      SELECT 1
      FROM sql330.order_tags AS t
      WHERE t.order_id = o.order_id
        AND t.tag = 'sale'
  )
ORDER BY
    o.ordered_at DESC,
    o.order_id DESC
LIMIT 20;
```

Comparison:

| Aspect | Original Query | Rewritten Query |
| --- | --- | --- |
| Output columns | `o.*` including `payload`/`note` | Only the three displayed columns |
| Deduplication | `DISTINCT` guarding against JOIN multiplication | `EXISTS` expressing existence directly |
| Ordering | Only `ordered_at DESC`, unstable on ties | `ordered_at DESC, order_id DESC` |
| Row count | Unbounded | `LIMIT 20` per requirement |
| Goal | Broad, ambiguous list | 20 newest PAID orders tagged `sale` |

**Do not call these two queries strictly semantically equivalent.** They differ in both column count and row count because **business requirements** were clarified. That is vital in tuning: a "fast" query only has value if it returns **what the user actually needs**.

If the true requirement demands every `sale`-tagged order and all columns, you cannot arbitrarily add `LIMIT` or drop columns. Then optimize only what is genuinely redundant.

## 28. Measuring Fairly Instead of Tuning by Gut Feeling

A meaningful experiment requires care:

### 28.1. Compare Semantically Equivalent Queries

If A returns 50,000 rows and B returns 20 rows, B being faster does not prove dropping `SELECT *` alone helped. You changed **volume and semantics**. Isolate variables so you know which change delivered the gain.

### 28.2. Measure Multiple Runs

Sources of variance:

- Cold cache on first run vs. warm cache afterward.
- Competing DBMS background tasks.
- CPU, memory, SSD, and OS load.
- Statistics and table sizes.
- Plan changes due to parameter counts or data skew.
- `work_mem` and parallelism settings.
- Network and driver overhead in end-to-end tests.

Never take one `Execution Time` differing by a couple of milliseconds as proof of a real improvement.

### 28.3. Never Force the Planner Without Evidence

PostgreSQL provides flags like `enable_seqscan` for investigation, yet disabling sequential scans is not a production tuning strategy. Seq scan can beat random I/O when reading large fractions of a table.

Follow a disciplined cycle:

```text
Confirm exact required output
        |
        v
Record SQL + current indexes
        |
        v
EXPLAIN (ANALYZE, BUFFERS)
        |
        v
Check rows / width / Sort / Unique / HashAggregate / Heap Fetches
        |
        v
Change ONE thing with a clear hypothesis
        |
        v
Re-run, verify identical data results and resource metrics
        |
        v
Keep the change only if gains are solid and semantics stay intact
```

This is far more reliable than blindly applying a checklist of "tricks".

## 29. Differences Across DBMSs

Projection, distinct, and sorting concepts apply everywhere, though syntax and plans differ.

| DBMS | Row Limit | Tools / Plans | Key Notes |
| --- | --- | --- | --- |
| PostgreSQL | `LIMIT ... OFFSET ...` | `EXPLAIN (ANALYZE, BUFFERS)`, `Sort`, `Unique`, `HashAggregate`, `Index Only Scan` | `DISTINCT ON` is PostgreSQL-specific; visibility map affects index-only scans |
| MySQL/MariaDB | `LIMIT ... OFFSET ...` | `EXPLAIN`, `EXPLAIN ANALYZE` on supporting versions; `Using filesort`, temporary tables when needed | `Using filesort` is a sort method name, not proof of disk files |
| SQL Server | `TOP (n)`, `OFFSET ... FETCH` by context; `ORDER BY` | Actual/estimated execution plan, `Sort`, `Hash Match (Aggregate)`, `Stream Aggregate`, `Key Lookup` | `TOP` requires `ORDER BY` for meaningful top selection; may show `Top N Sort` |
| Oracle | `FETCH FIRST n ROWS ONLY` or equivalent | `EXPLAIN PLAN`, `DBMS_XPLAN`, sort/index/table access operators | Inspect top-N handling and table access by ROWID |
| SQLite | `LIMIT ... OFFSET ...` | `EXPLAIN QUERY PLAN`, index info and temporary B-trees when used | Covering indexes and temp B-tree sorts appear in plans |

SQL Server example:

```sql
SELECT TOP (20)
    order_id,
    ordered_at,
    total_amount
FROM dbo.orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC;
```

Oracle example:

```sql
SELECT
    order_id,
    ordered_at,
    total_amount
FROM orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
FETCH FIRST 20 ROWS ONLY;
```

In both statements, `ORDER BY` is not redundant: it defines **which 20 rows** are chosen.

Never compare raw "cost" numbers across two different DBMSs; cost units and models are incompatible.

## 30. Common Misconceptions

| Claim | Why It Is Inaccurate | Better Understanding |
| --- | --- | --- |
| "`SELECT *` is always slow" | Fetching one PK row where all columns are needed can be instant | Select columns matching actual needs and measure real data |
| "`SELECT *` never affects index usage" | Non-indexed columns can force base-table lookups | Consider covering / index-only eligibility |
| "`DISTINCT` fixes every duplicate" | It only deduplicates across the full SELECT list, potentially masking JOIN bugs | Fix cardinality and result keys properly |
| "`DISTINCT` always sorts the whole table" | Can use hashing, indexes, or uniqueness proofs | Read the plan instead of guessing from syntax |
| "`GROUP BY` is always faster than DISTINCT" | Same key sets often compile to equivalent plans | Pick syntax matching intent |
| "`GROUP BY` automatically sorts results" | No output ordering guarantee exists | Use top-level `ORDER BY` when order is needed |
| "`ORDER BY` is always redundant" | Top-N, windows, and pagination depend on ordering | Drop sorting only when ordering is unrequired |
| "Without ORDER BY, results follow PK order" | Scans, indexes, and parallel plans can alter order | Never rely on accidental ordering |
| "Indexing the sort column guarantees no Sort" | Composite prefix, filters, directions, and costs may mismatch | Match the full key and verify the plan |
| "`LIMIT 20` means the 20 newest rows" | Without `ORDER BY`, 20 arbitrary rows return | Always use `ORDER BY ... LIMIT 20` |
| "`ORDER BY ordered_at` is stable enough" | Ties remain indeterminate | Add a unique tie-breaker key |
| "Many `Heap Fetches` in Index Only Scan is a bug" | MVCC visibility can still require heap checks | Check visibility map, workload, vacuum, and plan |
| "Raising `work_mem` is the best optimization" | Can exhaust RAM across concurrent sessions | Trim rows, width, and fix indexes first |
| "A subquery `ORDER BY` guarantees outer order" | Final order must be specified on the outermost SELECT | Place `ORDER BY` where order is consumed |

## 31. Practice Exercises

Use `sql330.orders` and `sql330.order_tags` created earlier unless an exercise asks for pure conceptual explanation.

### Exercise 1 — Narrowing Projection

An API returns only `order_id`, `ordered_at`, and `total_amount` for customer 42's `PAID` orders. Write the query without `SELECT *`. Name two cost areas it can reduce compared to fetching all columns.

### Exercise 2 — Understanding DISTINCT

Predict the meaning of both queries:

```sql
SELECT DISTINCT customer_id FROM sql330.orders;
SELECT DISTINCT customer_id, status FROM sql330.orders;
```

Why can their row counts differ?

### Exercise 3 — Logically Redundant DISTINCT

`sql330.orders` has primary key `order_id`. Why is `SELECT DISTINCT order_id FROM sql330.orders` unnecessary for data deduplication? Is the DBMS guaranteed to skip extra work?

### Exercise 4 — One-to-Many JOIN

Write a query returning each order having at least one `'sale'` or `'email'` tag **once** without using `DISTINCT`. Compared to `JOIN + DISTINCT`, what business requirement does this express more clearly?

### Exercise 5 — ORDER BY and LIMIT

Write a query fetching the 10 newest `PAID` orders, ordered deterministically when two orders share `ordered_at`. Why is `LIMIT 10` without `ORDER BY` incorrect?

### Exercise 6 — Suitable Index

Among the created indexes, which can support `WHERE status='PAID' ORDER BY ordered_at DESC, order_id DESC LIMIT 20`? Why does `(customer_id) INCLUDE (ordered_at, total_amount)` lack equivalent sort ordering?

### Exercise 7 — Experimentation

Run `EXPLAIN (ANALYZE, BUFFERS)` on the two queries in Section 19. Record row counts, `width`, scan types, buffers, and execution times. Explain why you cannot draw firm conclusions from a single timing run.

### Exercise 8 — GROUP BY Does Not Guarantee Output Order

Write a query counting orders per status with no ordering requirement. Then modify it to sort by descending order count with a deterministic tie-breaker if two statuses tie.

### Exercise 9 — DISTINCT to Pick the Newest Order?

Why doesn't `SELECT DISTINCT customer_id, order_id, ordered_at FROM sql330.orders` return one row per customer? Write a `ROW_NUMBER` query returning each customer's newest order.

### Exercise 10 — ORDER BY Inside a Subquery

Suppose you need an unordered list of `customer_id`s with no row limit. Should you write a subquery sorting by `ordered_at DESC` and then `SELECT customer_id` outside? Why doesn't that guarantee final output order?

### Exercise 11 — Top-N and Sorting

Compare resource demands between: (A) returning all 50,000 orders sorted by `total_amount DESC`; (B) returning only the 10 orders with highest `total_amount`. Why can B use a Top-N sort and why does it still need `ORDER BY`?

### Exercise 12 — Pagination

A query uses `OFFSET 20000 LIMIT 20` ordered by `ordered_at DESC, order_id DESC`. State its drawbacks and write a keyset predicate for the next page using a cursor from the current page's last row.

### Exercise 13 — Choosing the Right Place to Deduplicate

In a per-customer order count report, you spot:

```sql
SELECT DISTINCT customer_id, COUNT(*)
FROM sql330.orders
GROUP BY customer_id;
```

What does `DISTINCT` do when `GROUP BY customer_id` already emits one row per customer? Should it be removed? Why?

### Exercise 14 — Plan Without Sort

You run `ORDER BY ordered_at DESC`, yet the execution plan has no `Sort` node. Did the DBMS ignore your `ORDER BY`? Give at least two reasons explaining a Sort-free plan.

### Exercise 15 — Distinguishing Optimization from Changing Semantics

A reporting query returns all `PAID` orders, all columns, chronologically. You propose changing it to three columns and `LIMIT 20`. Why must you confirm requirements before calling this an "equivalent optimization"?

## 32. Answer Hints

**Exercise 1.**

```sql
SELECT order_id, ordered_at, total_amount
FROM sql330.orders
WHERE customer_id = 42 AND status = 'PAID';
```

Reduces network bytes transferred, application-side deserialization overhead, and improves index-covering eligibility. Actual gains depend on the plan and data.

**Exercise 2.** The first returns each `customer_id` once (1,000 customers in our sample data). The second returns each `(customer_id, status)` combination once; a customer with multiple statuses appears multiple times.

**Exercise 3.** `order_id` is already unique/PK. `DISTINCT` is semantically redundant. The optimizer may exploit that uniqueness, yet inspect the plan to verify whether extra work occurs.

**Exercise 4.**

```sql
SELECT o.order_id, o.customer_id
FROM sql330.orders AS o
WHERE EXISTS (
    SELECT 1
    FROM sql330.order_tags AS t
    WHERE t.order_id = o.order_id
      AND t.tag IN ('sale','email')
);
```

`EXISTS` directly expresses **at least one matching tag exists**, without emitting one row per tag.

**Exercise 5.**

```sql
SELECT order_id, ordered_at, total_amount
FROM sql330.orders
WHERE status = 'PAID'
ORDER BY ordered_at DESC, order_id DESC
LIMIT 10;
```

Without `ORDER BY`, the engine is free to return any ten rows its plan produces first.

**Exercise 6.** `sql330_idx_status_time` has keys `status, ordered_at DESC, order_id DESC` that fit directly. Index `sql330_idx_customer_cover` keys solely on `customer_id`; `ordered_at` inside `INCLUDE` is payload, **not** a timestamp-ordered key.

**Exercise 7.** Record real measurements from your own machine; there is no single fixed plan/timing. Caching, statistics estimates, system load, data, and transfer overhead all affect runs.

**Exercise 8.**

```sql
SELECT status, COUNT(*) AS order_count
FROM sql330.orders
GROUP BY status;

SELECT status, COUNT(*) AS order_count
FROM sql330.orders
GROUP BY status
ORDER BY order_count DESC, status ASC;
```

**Exercise 9.** Distinct `order_id`s make every order a unique combination, so `DISTINCT` cannot pick the newest order.

```sql
WITH ranked AS (
    SELECT
        customer_id,
        order_id,
        ordered_at,
        ROW_NUMBER() OVER (
            PARTITION BY customer_id
            ORDER BY ordered_at DESC, order_id DESC
        ) AS rn
    FROM sql330.orders
)
SELECT customer_id, order_id, ordered_at
FROM ranked
WHERE rn = 1;
```

**Exercise 10.** Do not sort a subquery if output needs no order and no inner operator requires it. An outermost query lacking `ORDER BY` guarantees no output order.

**Exercise 11.** A returns the entire sorted set, requiring sorting all rows. B needs only the top 10; engines can use a bounded Top-N heap using less memory, while still needing `ORDER BY` to define which ten are largest.

**Exercise 12.** `OFFSET 20000` forces the DBMS to walk/skip many rows, and concurrent writes can shift pages. Using cursor `(:last_time, :last_id)`:

```sql
WHERE status = 'PAID'
  AND (
      ordered_at < :last_time
      OR (ordered_at = :last_time AND order_id < :last_id)
  )
ORDER BY ordered_at DESC, order_id DESC
LIMIT 20
```

Combine inside `SELECT ... FROM sql330.orders`, binding both values from the previous page's final row.

**Exercise 13.** Since `GROUP BY customer_id` already produces one row per customer, adding `DISTINCT` over `customer_id, COUNT(*)` changes nothing. Remove it for clarity, then inspect the plan.

**Exercise 14.** The engine may have read an index already ordered properly, or received ordered input from an upstream operator. Absence of a `Sort` node never means the DBMS ignored `ORDER BY`.

**Exercise 15.** Changing both columns and row count alters semantics; if the real report needs all rows and columns, that rewrite is wrong. Only call it a valid optimization after confirming the app truly needs 20 rows and three columns.

## 33. Cleaning Up Practice Data

After completing measurements and exercises, once sure objects belong **exclusively to this practice**, you can drop the test schema:

```sql
-- Run only inside a practice database you manage.
DROP SCHEMA sql330 CASCADE;
```

`CASCADE` drops all tables, indexes, and dependent objects in the schema; never run it on shared or production schemas without auditing dependencies.

## 34. Conclusion

The three constructs **`SELECT *`, `DISTINCT`, and `ORDER BY`** are not inherently bad. They only create wasted work when **they do not serve real requirements**:

- Use **explicit column lists** when the UI needs only a subset of fields; this cuts transfer volume and enables covering/index-only scans.
- Use **`DISTINCT` when uniqueness across the entire SELECT list is genuinely needed**; never use it to mask a one-to-many JOIN when an existence check was intended.
- Use **`ORDER BY` wherever order matters**: pagination, top-N, window functions, ordered aggregates, or UI display. Remove sorting only when it does not affect output semantics.
- Design **indexes around both filters and ordering**, not just column names; weigh row width, row counts, hash/sort work, and base-table access.
- Verify with **`EXPLAIN` and real measurements**, comparing row counts and output correctness before and after rewriting.

Final principle: **a good query is not the one with the fewest keywords, but the one that expresses exact requirements while avoiding unnecessary work in the actual execution plan.**
