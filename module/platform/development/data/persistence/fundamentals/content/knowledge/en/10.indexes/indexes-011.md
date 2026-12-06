# Reading Execution Plans to Verify Optimization Hypotheses

In a Java application, a slow query can stem from many causes: missing indexes, wrong column order in a composite index, filtering too many records, expensive joins, stale data statistics, or the application executing the same query too many times. Adding indexes on intuition may fail to solve the issue, and may even increase write and maintenance costs.

This lesson walks through how to **formulate a hypothesis, read an execution plan, verify with measured metrics, and decide whether to keep an optimization**. Examples use PostgreSQL syntax; operator names and measurement commands in MySQL, SQL Server, or Oracle may differ, though the verification methodology remains similar.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish an estimated plan from an executed plan and know when to use each.
- Read key information: scan type, index conditions, estimated and actual row counts, loop counts, sort operations, buffer page counts, and execution time.
- Formulate an optimization hypothesis that can be refuted or confirmed by data.
- Compare plans before and after index or query changes, avoiding conclusions based on a single run.
- Connect results to the Java persistence boundary: parameterized queries, pagination, database round-trips, response time, and correctness.

## 2. Starting With One Query and a Measurable Question

Suppose a service fetches order history per customer within a tenant. Minimal table structure:

~~~sql
CREATE TABLE orders (
    id           bigint PRIMARY KEY,
    tenant_id    bigint NOT NULL,
    customer_id  bigint NOT NULL,
    status       text NOT NULL,
    created_at   timestamptz NOT NULL,
    total_amount numeric(12, 2) NOT NULL
);
~~~

A screen displays the 20 most recent paid orders, newest first. Illustrative query with realistic parameters substituted by test values:

~~~sql
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 918
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

The `tenant_id` predicate is part of the multi-tenant data boundary; never remove this predicate merely because doing so seems to make the query faster. Putting `id` at the end of `ORDER BY` gives deterministic ordering when multiple orders share `created_at`.

A useful hypothesis has **symptom → suspected cause → intervention → verification signal**:

> The query fetching the 20 most recent orders is reading many non-matching rows and sorting before returning results. If we create a composite index matching the equality conditions and sort order, the engine can read matching rows directly in order, reducing the amount of data scanned. The hypothesis is accepted only if actual plans and measured timings confirm it.

Define criteria before making changes: for example, fewer pages read, eliminating a large `Sort`, and improving the operation's p95 latency in the application under representative load. One SQL query's duration is not the entire HTTP request duration.

## 3. Three Ways to View Execution Plans in PostgreSQL

### 3.1. Estimated Plan, Without Running the Query

~~~sql
EXPLAIN
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 918
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

Plain `EXPLAIN` shows how the optimizer *intends* to execute: sequential or index scan, joins, sorts, and estimated costs. It is suitable for inspecting a preliminary plan on real data without executing a heavy query.

### 3.2. Executed Plan, With Actual Timings and Row Counts

~~~sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 918
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

- **ANALYZE** actually executes the query to collect timings, row counts, and loop counts. Do not confuse it with the standalone `ANALYZE` command that updates planner statistics.
- **BUFFERS** adds buffer page statistics; it helps verify whether the query touches more pages than expected.
- For write queries, `EXPLAIN ANALYZE` **also executes data modifications**. Do not run it casually on `INSERT`, `UPDATE`, `DELETE`, or statements with side effects. Even inside a transaction followed by `ROLLBACK`, some effects outside the transaction may still persist.
- Prefer a test environment matching production data scale, statistics, and load characteristics. Run `ANALYZE` in production only after assessing load impact and permissions.

During investigation, structured output can also be captured for automated comparison:

~~~sql
EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)
SELECT id, created_at, total_amount
FROM orders
WHERE tenant_id = 42
  AND customer_id = 918
  AND status = 'PAID'
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

`FORMAT JSON` is useful for automated reporting, while text format is easier to read by eye when starting out.

## 4. How to Read a Plan Tree

Each indented line is a node in the execution tree. Child nodes feed data to parent nodes. When explaining **data flow**, read from the leaves upward; when identifying the **query goal**, start from the root node (e.g., `Limit`) and trace down to child nodes generating major cost.

Simulated example of one branch of a plan:

~~~text
Limit  (cost=101.00..101.05 rows=20 width=30)
       (actual time=18.40..18.41 rows=20 loops=1)
  -> Sort  (cost=101.00..102.20 rows=480 width=30)
           (actual time=18.39..18.40 rows=20 loops=1)
       Sort Key: created_at DESC, id DESC
       Sort Method: top-N heapsort  Memory: 28kB
       -> Seq Scan on orders  (cost=0.00..90.00 rows=480 width=30)
                              (actual time=0.07..18.21 rows=530 loops=1)
            Filter: (status = 'PAID'::text)
            Rows Removed by Filter: 125470
Planning Time: 0.40 ms
Execution Time: 18.48 ms
~~~

These numbers are illustrative only, not measurements from your database.

| Field | Meaning | Proper interpretation |
|---|---|---|
| `cost=a..b` | **Estimated** startup cost and total cost, in PostgreSQL internal units | Not milliseconds; used to understand planner choices |
| `rows` (estimated) | Number of rows the planner predicts the node will emit | Large divergence from reality can cause poor strategy choices |
| `width` | Estimated average width of one row in bytes | Influences estimated transfer, join, and sort cost |
| `actual time=a..b` | Actual ms to first row and to node completion; per-iteration average when `loops > 1` | Do not sum times across parent/child nodes because timings overlap |
| `actual rows` | Actual rows returned **on average per node execution** | When `loops` is large, consider both values to understand total work |
| `loops` | Number of times the node was executed | A fast branch repeated thousands of times can still be expensive |
| `Filter` | Condition checked after rows are fetched from the current scan | Different from conditions used to position within an index |
| `Index Cond` | Condition used to narrow the search range in an index | Usually indicates the index aligns with `WHERE` |
| `Rows Removed by Filter` | Rows discarded by `Filter` at that node | Many discarded rows may suggest predicates not pushed down into the access path |
| `Buffers: shared hit/read` | Data pages found in shared buffers / loaded into shared buffers | `hit` is not free; `read` does not always equal physical disk reads |
| `Planning Time` / `Execution Time` | Server-side planning / execution duration | Does not fully reflect network round-trips, object mapping, or Java processing |

**Note on `loops`:** if an `Index Scan` reports `actual rows=3 loops=1000`, this node emitted roughly 3,000 rows across 1,000 invocations. Numbers may be rounded; do not multiply or add mechanically to reconstruct exact timings.

**Note on `Buffers`:** page counts reported on a parent node generally already include child-node activity. Do not add `Buffers` lines across the whole tree as if they were independent totals. A standard PostgreSQL page is 8 KiB, yet physical disk I/O volume should not be inferred directly from `hit/read`.

## 5. Identifying Key Plan Nodes

| Plan node | What does it do? | When to examine closely? |
|---|---|---|
| `Seq Scan` | Scans the table sequentially | When a highly selective predicate scans most of the table; however, often sensible for small tables or queries returning many rows |
| `Index Scan` | Probes an index and may fetch additional data from the heap | When many records must be fetched, random heap access can be expensive |
| `Index Only Scan` | Retrieves needed columns from the index when conditions permit | Check `Heap Fetches`: PostgreSQL may still have to read the heap to verify MVCC visibility |
| `Bitmap Index Scan` / `Bitmap Heap Scan` | Collects row locations from index(es) and reads relevant heap pages | Often useful when many scattered rows are needed; can still incur heap read cost |
| `Sort` / `Incremental Sort` | Sorts all or part of the data | Check `Sort Key`, `Sort Method`, `Memory`; disk spills are especially noteworthy |
| `Nested Loop` | For each outer row, executes the inner branch | Check `loops` of the inner branch; very effective with small sets and efficient index lookups |
| `Hash Join` | Builds a hash table to join two inputs | Check row counts, hash size, `batches`, and memory spills |
| `Merge Join` | Joins two inputs in key order | Check whether `Sort` steps are incurred and cost of preparing sorted inputs |
| `Aggregate` / `HashAggregate` | Groups and computes aggregates | Check group count, memory, and input row volume |
| `Gather` / `Parallel Seq Scan` | Combines outputs from parallel workers | Check actual worker count, skew across workers, and coordination cost |

There is no rule that "`Seq Scan` is always bad" or "`Index Scan` is always good." The planner may intentionally choose a sequential scan because most of the table matches, the table is small, or using an index would cost more.

Questions to answer before blaming missing indexes:

1. How many rows does the query return, versus how many must it read or discard?
2. Are there unusual `Sort`, `Hash`, `Materialize`, or high-loop `Nested Loop` nodes?
3. Do estimated and actual rows diverge by a large factor?
4. Are filter predicates in `Index Cond` or only in `Filter`?
5. Is high total latency caused by reading data, computation, lock waits, or running the same query many times? An execution plan answers only part of the last question.

## 6. Hands-on Scenario: Verifying a Composite Index

### 6.1. Plan Before Optimization

Assume the `orders` table has around 1.2 million rows and lacks an index matching both the filters and sort order. `EXPLAIN (ANALYZE, BUFFERS)` might produce the following *simulated* output:

~~~text
Limit  (cost=30200.00..30200.05 rows=20 width=30)
       (actual time=148.300..148.305 rows=20 loops=1)
  Buffers: shared hit=2400 read=9500
  -> Sort  (cost=30200.00..30200.46 rows=186 width=30)
           (actual time=148.298..148.302 rows=20 loops=1)
       Sort Key: created_at DESC, id DESC
       Sort Method: top-N heapsort  Memory: 28kB
       Buffers: shared hit=2400 read=9500
       -> Seq Scan on orders  (cost=0.00..30195.00 rows=186 width=30)
                              (actual time=0.800..148.000 rows=233 loops=1)
            Filter: ((tenant_id = 42) AND (customer_id = 918)
                     AND (status = 'PAID'::text))
            Rows Removed by Filter: 1199767
            Buffers: shared hit=2400 read=9500
Planning Time: 0.41 ms
Execution Time: 148.36 ms
~~~

Evidence-based analysis:

- `Limit` returns only 20 rows, yet `Seq Scan` examines roughly 1.2 million rows to find 233 matching rows.
- `Sort` picks the top 20 via top-N heapsort; the sort itself is not necessarily the main bottleneck. The table scan is the primary candidate to improve.
- The planner estimated 186 rows, actual was 233 rows: not a huge discrepancy, so this example does not show severely broken statistics.
- High `shared read` indicates the query loaded many pages into buffers. Exact `read` counts will change depending on cache warmth.

**Hypothesis H1:** a composite index beginning with the three equality columns `(tenant_id, customer_id, status)`, followed by the sort columns `(created_at DESC, id DESC)`, will allow reading a small index region in the exact desired order.

### 6.2. Controlled Intervention

~~~sql
CREATE INDEX CONCURRENTLY idx_orders_tenant_customer_status_recent
ON orders (tenant_id, customer_id, status, created_at DESC, id DESC);
~~~

Rationale for this ordering:

- `tenant_id`, `customer_id`, `status` are the equality predicates of the examined query.
- `created_at DESC, id DESC` match `ORDER BY`, allowing the engine to stop after fetching 20 rows if the access path permits.
- `id` makes ordering deterministic when `created_at` values tie.

In PostgreSQL, `CREATE INDEX CONCURRENTLY` reduces write locking during index creation compared to a normal build, yet still consumes I/O, CPU, and time; it **cannot run inside a transaction block**. Migration tools must support non-transactional migration steps when using this option. Create the index only after weighing added storage and write overhead.

### 6.3. Plan After Optimization

Re-run the same SQL, same parameter types, and equivalent load conditions. *Simulated* output might look like:

~~~text
Limit  (cost=0.43..46.20 rows=20 width=30)
       (actual time=0.070..1.180 rows=20 loops=1)
  Buffers: shared hit=16 read=5
  -> Index Scan using idx_orders_tenant_customer_status_recent on orders
       (cost=0.43..456.30 rows=199 width=30)
       (actual time=0.069..1.174 rows=20 loops=1)
       Index Cond: ((tenant_id = 42) AND (customer_id = 918)
                    AND (status = 'PAID'::text))
       Buffers: shared hit=16 read=5
Planning Time: 0.22 ms
Execution Time: 1.21 ms
~~~

Observations:

- The planner selects the new index; main filter predicates appear under `Index Cond`.
- The `Sort` node disappears because index order matches `ORDER BY`.
- The scan stops once 20 rows are returned, instead of examining the full table.
- Buffer page counts and `Execution Time` are lower in this illustrative measurement.

This result is **consistent with H1**, yet insufficient to claim an exact percentage speedup on a real system: the numbers are completely simulated. Repeat measurements on a real database under representative data and load, while confirming returned results remain accurate.

### 6.4. Before–After Comparison Table

| Verification item | Before (illustrative) | After (illustrative) | Meaning |
|---|---|---|---|
| Access path | `Seq Scan` | `Index Scan` | New index selected by planner |
| Rows examined | ~1.2 million | Stops at 20 matching rows | Reduced retrieval work |
| Sorting | Top-N `Sort` | No separate `Sort` | Index satisfies ordering |
| `shared hit/read` | 2,400 / 9,500 | 16 / 5 | Fewer page accesses in sample run |
| `Execution Time` | 148.36 ms | 1.21 ms | Signal of improvement; must measure repeatedly |
| Write data cost | No new index yet | Extra index maintenance on writes | Must trade off read vs. write cost |

Never generalize from one plan that this index optimizes **every** SQL query on `orders`. For example, queries aggregating all orders in a month or filtering only by `status` may need a different strategy.

## 7. When the Plan Does Not Confirm the Hypothesis

### 7.1. An Index Exists, Yet `Seq Scan` Still Appears

Example:

~~~sql
SELECT *
FROM orders
WHERE status = 'PAID';
~~~

If most of the table has `status = 'PAID'`, scanning the table can be cheaper than probing an index and fetching many rows from the heap. The composite index from section 6 also starts with `tenant_id` and `customer_id`, so it is not necessarily helpful for a query filtering only on `status`.

How to check: examine the matching row ratio, returned data volume, selected columns, estimated statistics, and `Buffers`. Do not force index usage without evidence that it is faster.

### 7.2. `Index Scan` Appears, Yet Filtering Remains Expensive

Example:

~~~sql
SELECT id, created_at
FROM orders
WHERE tenant_id = 42
  AND customer_id = 918
  AND status = 'PAID'
  AND total_amount > 1000000
ORDER BY created_at DESC, id DESC
LIMIT 20;
~~~

The index from section 6 can use the three equality predicates to find rows, yet still must evaluate `total_amount` as a `Filter`. If the price predicate discards most orders, the engine may have to scan deeply through the index before collecting 20 rows.

Signals to inspect: `Index Cond`, `Filter`, `Rows Removed by Filter`, and actual scanned/read row counts. Another index may be considered if this access pattern recurs frequently enough and write overhead stays acceptable. Avoid creating a new index purely in reaction to a single plan.

### 7.3. Expressions Defeat Standard Index Usage

Example date filter:

~~~sql
-- May need to evaluate the expression for many rows.
SELECT id
FROM orders
WHERE tenant_id = 42
  AND created_at::date = DATE '2026-11-22';
~~~

If the target is a calendar day in a defined time zone, converting to a half-open interval is usually better:

~~~sql
SELECT id
FROM orders
WHERE tenant_id = 42
  AND created_at >= TIMESTAMPTZ '2026-11-22 00:00:00+07'
  AND created_at <  TIMESTAMPTZ '2026-11-23 00:00:00+07';
~~~

Range predicates usually leverage a B-tree index on `(tenant_id, created_at)` easily. However, time-zone conversion must **preserve business semantics**: casting `timestamptz` depends on the session time zone, whereas range bounds must be calculated per the required time zone and daylight saving rules if applicable.

### 7.4. Large Discrepancies Between Estimated and Actual Rows

A branch estimating `rows=10` when actual is `rows=200000` can cause the planner to pick a `Nested Loop` instead of a more suitable join strategy. Common causes:

- Statistics are stale after major data changes.
- Data distribution is skewed, such as a few massive tenants.
- Columns are correlated in ways single-column statistics fail to capture.
- Query parameter values are unrepresentative of remaining calls.

Check statistics collection timestamps and consider running `ANALYZE orders` per operational procedures. For correlated multi-column queries, PostgreSQL supports extended statistics, though the right statistics type must be chosen and effectiveness verified. **Updating statistics does not guarantee the planner will choose a specific plan.**

### 7.5. Expensive Joins or Loops

A `Nested Loop` with an inner `Index Scan` repeating 50,000 times can cost more than expected, even if each single lookup is fast. Check both outer cardinality and inner `loops`.

Conversely, a `Nested Loop` over 20 customers with a few orders each may be the best choice. The goal is spotting anomalous total work, not eliminating specific operator names.

### 7.6. SQL Query Is Fast, Yet the Java Application Remains Slow

`EXPLAIN` for a single SQL statement does not reflect:

- **N+1 queries:** the ORM loads a list of customers and then issues one extra query per customer.
- Connection pool wait times, network latency, entity mapping, and JSON serialization.
- Lock waits, long-running transactions, isolation levels, or write conflicts.
- A query that runs fast individually yet is invoked thousands of times per request.

In such cases, cross-check traces, query counts, application p95/p99 latency, pool metrics, and database activity monitoring. Reading a single execution plan is only one piece of diagnosis.

## 8. A Repeatable Verification Process

### Step 1. Select the Impactful Query

Extract the exact SQL emitted by the persistence layer, including tenant predicates, `ORDER BY`, `LIMIT`, and parameter types. Confirm symptoms from logs, traces, or aggregated query statistics; record frequency, latency, and realistic data volume.

If Java uses JPA/Hibernate, inspect the generated SQL rather than just reading repository method names. Distinguish between a single query and the full sequence of queries executed for one request.

### Step 2. Record the Baseline

Save the pre-change plan, row counts, access type, `Index Cond`/`Filter`, `Buffers`, `Execution Time`, table size, environment, and representative parameter sets. Measure multiple times since warm/cold cache, concurrent load, and background activity shift numbers.

Example tracking table:

| Item | Values to record |
|---|---|
| SQL / request group | Query identifier, call path from Java |
| Objective | E.g., fetch 20 newest orders for a customer |
| Parameter sets | Common cases and heavy cases |
| Data scale | Total rows, matching ratio, tenant distribution |
| Plan | Before/after plan files or text/JSON output |
| Observations | Scan/join types, `rows`, `loops`, `filter`, `buffers`, `sort` |
| Performance | Median, p95 with sufficient samples; call count, DB resources |
| Correctness | Result set, ordering, tenant authorization |
| Other impacts | Write speed, index size, migration cost |

### Step 3. State Hypothesis and Refutation Criteria Clearly

For example: "With an aligned composite index, the plan will use `Index Scan`, eliminate the separate `Sort`, touch fewer pages, and lower query latency in most runs." If after adding the index the plan still uses `Seq Scan` or latency fails to improve under representative load, revisit the hypothesis.

### Step 4. Change One Variable at a Time

You might try rewriting `WHERE` conditions, omitting unneeded columns, tuning `ORDER BY`/`LIMIT`, adding an index, or refreshing statistics when justified. Changing too many things at once obscures which change drove the improvement.

### Step 5. Re-Measure Under the Same Workload

Compare identical SQL and semantics, comparable data, identical parameter sets, and matching configuration. Report at least typical cases and high-row-count cases—not only the fastest run. When using prepared statements, remember PostgreSQL can switch between generic and custom plans depending on context and bind values.

Distinguish server execution time in `EXPLAIN` from end-to-end request time. Inspect p95 latency, DB load, update costs, and index size as well. A read speedup is not necessarily a net win if it severely degrades a critical write path.

### Step 6. Accept, Adjust, or Roll Back

- **Accept** when the plan confirms the expected mechanism, performance improves consistently, returned data is accurate, and maintenance costs are reasonable.
- **Adjust** when the plan improves only one subset of parameters; re-evaluate the index, column order, or SQL phrasing against real distributions.
- **Roll back** if benefits miss targets or raise total system cost. Record the evidence to avoid repeating ineffective trials.

In production rollouts, creating indexes, collecting statistics, and altering schemas must follow the system's migration, load-monitoring, and rollback procedures.

## 9. Example Integration With Java Persistence

In application code, **production queries must use parameterization**. Running plans should be a deliberate diagnostic action—never run `EXPLAIN ANALYZE` every time a user opens a page.

JDBC example in a test environment:

~~~java
String planSql = """
    EXPLAIN (ANALYZE, BUFFERS)
    SELECT id, created_at, total_amount
    FROM orders
    WHERE tenant_id = ?
      AND customer_id = ?
      AND status = ?
    ORDER BY created_at DESC, id DESC
    LIMIT ?
    """;

try (Connection connection = dataSource.getConnection();
     PreparedStatement statement = connection.prepareStatement(planSql)) {

    statement.setLong(1, 42L);
    statement.setLong(2, 918L);
    statement.setString(3, "PAID");
    statement.setInt(4, 20);

    try (ResultSet result = statement.executeQuery()) {
        while (result.next()) {
            System.out.println(result.getString(1));
        }
    }
}
~~~

This snippet assumes `dataSource` is configured and is used only in an authorized test environment. It executes the `SELECT` once for measurement. In production code, the repository runs only the parameterized `SELECT` and maps results to domain types.

When monitoring plans for parameterized queries, test representative parameter sets: a customer with 5 orders and a customer with 500,000 orders can trigger different behavior. Relying only on plans for low-volume customers misses heavy cases.

**At the persistence boundary**, preserve business guarantees throughout optimization: tenant isolation, monetary accuracy, deterministic pagination ordering, temporal semantics, and transaction boundaries. Never build an `EXPLAIN` statement quickly by concatenating unvalidated input into SQL.

## 10. Common Misconceptions

| Hasty conclusion | More accurate understanding |
|---|---|
| "Seeing `Seq Scan` means an index is missing." | `Seq Scan` can be optimal when reading most of the table or a small table. |
| "`cost=1000` means it runs for 1,000 ms." | Cost is a relative unit estimated by the planner, not wall-clock time. |
| "It uses `Index Scan`, so the query must be fast." | It may still incur heavy heap fetches, filtering, or loops. |
| "Seeing `Sort` means you always need an index." | A small in-memory sort can be very cheap; evaluate total cost and workload. |
| "`Execution Time` dropped in one run, so optimization is done." | Caching, concurrency, parameter distributions, and noise demand repeated runs. |
| "`Index Only Scan` never reads the heap." | MVCC may require heap checks; inspect `Heap Fetches`. |
| "`BUFFERS read` equals physical disk reads." | `read` records loading pages into shared buffers, which may come from the OS page cache. |
| "Optimizing SQL alone makes the Java request fast." | N+1 queries, pools, network, ORM overhead, locks, transactions, and call counts also matter. |
| "Adding an index has no side effects." | Indexes consume storage and must be maintained whenever data changes. |

## 11. Self-Check Exercises

**Exercise A.** A configuration table has around 200 rows. The plan for fetching 30 rows is `Seq Scan`, Execution Time 0.08 ms. Should you immediately add an index to eliminate `Seq Scan`?

**Exercise B.** A two-table join query has this plan fragment:

~~~text
Nested Loop  (actual time=0.2..320.0 rows=12000 loops=1)
  -> Seq Scan on customers  (actual time=0.1..9.0 rows=12000 loops=1)
  -> Index Scan using orders_customer_idx on orders
       (actual time=0.01..0.02 rows=1 loops=12000)
~~~

What details would you inspect on the inner `Index Scan` branch before proposing changes? Can you conclude the `Nested Loop` is wrong?

**Exercise C.** After adding a composite index, a single query run drops from 100 ms to 4 ms. Yet API p95 hardly changes. What should be checked?

### Answer Hints

**A:** No justification yet. With a tiny table and sub-millisecond runtime, `Seq Scan` can beat index traversal overhead. Evaluate call frequency, real impact, and plans under corresponding load.

**B:** The inner branch loops 12,000 times, so the cumulative cost of those lookups must be examined. Check rows per loop, `Buffers`, estimated vs. actual ratios, and alternative join strategies. You cannot judge from the `Nested Loop` name alone; if each loop is very cheap and returns few rows, it may still be a solid choice.

**C:** Check whether the optimized query lies on the API's p95 critical path; queries per request, connection pool wait times, N+1 queries, network, ORM overhead, locks, and heavy parameter sets. Compare repeatedly under the same load and confirm the plan actually used in production.

## 12. Checklist When Reading a New Plan

- [ ] Identify actual SQL, business goal, parameter types, and data scale.
- [ ] Capture a representative baseline before intervening.
- [ ] Read leaf-to-root to trace data flow; examine costly nodes and loop counts.
- [ ] Compare estimated vs. actual `rows`; inspect `Index Cond`, `Filter`, and `Rows Removed by Filter`.
- [ ] Inspect `Sort`, `Join`, `Buffers`, `Heap Fetches`, and whether the query reads far more rows than it returns.
- [ ] Write a hypothesis with clear confirmation/refutation signals.
- [ ] Make controlled changes, re-read the plan, and measure repeatedly across multiple parameter sets.
- [ ] Verify ordering, authorization, returned data, and write-path impact.
- [ ] Reconcile SQL timing with the Java feature's p95; document the decision and evidence.

**Core point:** an execution plan is not a scoreboard for spotting "bad" operator names. It is evidence of how the database accesses, filters, joins, and sorts data. Skilled optimizers use plans to **test hypotheses**, then validate value through accurate results and measured performance on real workloads.
