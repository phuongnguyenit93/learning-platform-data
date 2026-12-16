# Boundaries Between Database and Application Computation

> **Chapter:** Storage and Queries  
> **Module:** DATA_ORIENTED_PROGRAMMING  
> **Topic:** Deciding which computations belong in the database, which should run in the application, and when a hybrid pipeline is needed—optimizing on the basis of data contracts, correctness, ownership, bandwidth, system load, and real measurements.

A reporting API needs the total revenue of paid orders within a time range. There are two very different ways to compute it:

- **Approach A:** query millions of transaction rows, ship every row over the network, construct objects in the application, and loop to filter and sum.
- **Approach B:** let the database management system (DBMS) filter, join tables, and aggregate, returning only a few result rows.

Approach B seems obviously faster. Yet if business rules require a promotion evaluation engine, an ML model, or data from two sources outside the DBMS's control, pushing all logic into SQL can produce an architecture that is hard to test, hard to scale, or heavy on shared database resources.

**The key question is not "is SQL or application code better?" but "where should each operation run to preserve data meaning, minimize data movement, use the right resources, and keep a testable contract?"**

This is a **Data-Oriented Programming (DOP)** problem: examine data shape, data volume, invariants, transformation flows, ownership, and access patterns before choosing object graphs, SQL operators, SoA, batching, or SIMD.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **query execution**, **pushdown** (moving operations to the storage source), **application processing**, and **hybrid pipelines**.
2. Classify filters, projections, joins, grouping, aggregations, sorts, and window functions by suitability for DB vs. application execution.
3. Estimate costs using record counts, row sizes, network round-trips, CPU, memory, indexes, and contention.
4. Explain why **reducing rows over the network** usually helps, yet does not mean every computation belongs in the DB.
5. Avoid N+1 queries and joins that multiply row counts.
6. Preserve semantics of `NULL`, SQL three-valued logic, numeric precision, timestamps, collations, and result ordering when moving computation boundaries.
7. Write parameterized **PostgreSQL SQL and TypeScript** examples with validation and exact integer arithmetic.
8. Design index-friendly queries and read `EXPLAIN` plans cautiously.
9. Identify transaction, isolation, and snapshot requirements when multiple queries build one logical result.
10. Design batch/streaming and SoA representations at the application layer without losing IDs, state versions, or ownership.
11. Weigh materialized views, incremental aggregation, caching, and precomputation against staleness risks.
12. Test two implementations for equivalence before running end-to-end benchmarks.

## 2. Two Computation Domains and the Data Boundary

The database and the application typically own **two distinct sets of responsibilities**.

### 2.1. What Advantages Does the Database Have?

A DBMS can:

- Maintain storage structures, indexes, and statistics.
- Filter data close to storage, avoiding transferring unneeded rows.
- Combine tables and compute aggregations with optimized execution engines.
- Enforce certain integrity constraints, transactions, and isolation.
- Schedule query resources using engine mechanisms.
- Leverage parallel queries, partition pruning, or columnar scans where supported by the engine/version.

These are **capabilities**, not guarantees that every SQL query is optimal or every database supports the same level.

### 2.2. What Advantages Does the Application Have?

An application can:

- Run complex domain logic in code that is easy to modularize, unit-test, and version.
- Combine data from multiple sources or invoke algorithms outside SQL.
- Control in-RAM data structures, batch sizes, buffer ownership, and local caches.
- Execute specialized CPU transforms such as scheduling, graph algorithms, ECS, or model inference.
- Use domain types, state machines, and bespoke validation.
- Confine side effects to controlled boundaries.

However, pulling millions of records into the application can create **network, object allocation, GC, and memory pressure costs**.

### 2.3. The Boundary Does Not Have to Cross Only Once

A single request can follow a pipeline:

```mermaid
flowchart LR
    A["Client request"] --> B["Validate/authorize"]
    B --> C["DB: filter + join + aggregate"]
    C --> D["App: domain rules on small set"]
    D --> E["DB: conditional commit if needed"]
    E --> F["Project DTO / serialize"]
```

Placing SQL in multiple steps and application code in multiple steps is **not a contradiction**. What matters is that every handoff defines its data, semantics, versions, and constraints explicitly.

## 3. Deciding Based on Full-Path Cost

A preliminary cost model:

\[
T_{\mathrm{total}}
\approx
T_{\mathrm{roundtrip}}
+
T_{\mathrm{DB\ work}}
+
T_{\mathrm{transfer}}
+
T_{\mathrm{decode}}
+
T_{\mathrm{app\ work}}
+
T_{\mathrm{publish}}.
\]

Where:

- \(T_{\mathrm{roundtrip}}\): network/driver latency for DB calls.
- \(T_{\mathrm{DB\ work}}\): scans, joins, aggregates, sorts, I/O, locking, and other DB steps.
- \(T_{\mathrm{transfer}}\): sending results from DB to application.
- \(T_{\mathrm{decode}}\): driver parsing values and constructing RAM structures.
- \(T_{\mathrm{app\ work}}\): transformations, validation, computation, memory allocation/GC.
- \(T_{\mathrm{publish}}\): building responses or updating other state.

This is a **reasoning model**, not a rigid timing formula. Stages can overlap via streaming/pipelining; DB caches and contention make total time non-linear.

### 3.1. Bytes Transferred Over the Network

Suppose one million rows each encode to roughly 200 bytes:

\[
B_{\mathrm{raw}}=1{,}000{,}000\times200
=200{,}000{,}000\text{ bytes}.
\]

If filtering + aggregating in the DB returns only 10 groups at roughly 100 bytes each, payload is about 1,000 bytes under those assumptions.

Cutting transferred data from ~**200 MB down to 1 KB** is a huge payload reduction. Still, **do not infer runtime will shrink by 200,000×**: the database may still scan many rows, and the other latency terms remain.

### 3.2. An Expensive DB Aggregation Also Has Opportunity Cost

If the database is a shared bottleneck across hundreds of requests, heavy scan queries can degrade overall service throughput even when an individual API returns very few bytes.

Check:

- DB query CPU and I/O.
- Lock/transaction contention.
- Buffer cache pressure and temp sort/hash spills.
- Whether read replicas or analytical engines can be used.
- Repetition frequency and cacheability of results.
- Whether moving computation to app workers truly lowers total cost or merely balloons data transfer.

**Optimizing one request while slowing down all other requests is not system optimization.**

## 4. Operation Map: DB, Application, or Hybrid?

| Operation | DB usually fits when | App usually fits when | Checkpoints |
| --- | --- | --- | --- |
| **Filter** | Conditions use columns/indexes with good selectivity | Conditions depend on external services/models | SQL NULL/collation and security |
| **Projection** | Only a few columns needed | Building domain DTOs after reduction | Avoid arbitrary `SELECT *` |
| **Join** | Relations live in same DB with keys/indexes | Sources span systems or need specialized join algorithms | Cardinality and duplicates |
| **GROUP BY** | Many rows → few groups | Very high group count or custom reduction logic | NULL, numeric types, snapshots |
| **Aggregate** | Clear-typed/unit SUM/COUNT/MIN/MAX | Complex state reduction or specialized libraries | Numeric precision, overflow |
| **Sort/Top-K** | Suitable ORDER BY/index/limit | Sorting by domain rules inexpressible in SQL | Tie-breakers, stability |
| **Window** | Ranking/running totals near storage | Cross-system windows, non-SQL semantics | Partition/order/ties |
| **Validation** | Storage checks/unique/foreign keys | Domain validation and contextual errors | Both layers needed |
| **Authorization** | Row-level policies/tenant filter at source | Session/caller business policies | Never let app filter after leaking rows |
| **Graph/ML** | Supported by DB engine and worth measuring | Specialized algorithms, vectorization/SoA | Dataset transfer cost |
| **Format/DTO** | DB JSON construction when suitable | Multi-version API contracts, validation | Schema coupling |
| **Incremental state** | Materialized views/indexes | Caches/domain projections | Staleness/invalidation |

Do not treat the table as rigid rules. For a concrete workload, **measure both the query plan and the end-to-end pipeline**.

## 5. Understand SQL Relational Semantics Before Optimizing

SQL queries are not just "a `for` loop running inside the database." SQL follows specific rules on bags, `NULL`, joins, and aggregation.

Example:

```sql
SELECT customer_id, COUNT(*) AS order_count
FROM orders
WHERE status = 'PAID'
GROUP BY customer_id
HAVING COUNT(*) >= 2
ORDER BY order_count DESC, customer_id ASC;
```

Logical evaluation concepts:

1. `FROM` establishes sources and join relations.
2. `WHERE` filters rows before grouping.
3. `GROUP BY` groups rows by key.
4. Aggregation computes per-group values.
5. `HAVING` filters groups after aggregation.
6. `SELECT` projects outputs.
7. `ORDER BY` establishes return ordering.
8. `LIMIT/OFFSET` (if present) bounds returned rows.

This is a **logical processing model for explaining semantics**, not a claim that the DB physically executes operators in that exact sequence. The query optimizer can reorder joins, push predicates, and pick equivalent physical operators per SQL rules.

### 5.1. SQL Uses Bag Semantics in Most Contexts

A table or query result can hold duplicate rows. `SELECT` does not strip duplicates automatically; `SELECT DISTINCT` deduplicates projected columns.

Therefore, rewriting application code to use a `Set` instead of a list of rows can silently alter semantics. For counts and sums, losing duplicates causes **business math errors**.

### 5.2. ORDER BY Cannot Be Omitted When Order Matters

Without `ORDER BY`, callers must never rely on result order being stable. An index, `GROUP BY`, or query plan that happened to return rows in a certain order **does not make that order a contract**.

## 6. Running Example: Paid Revenue Report

Assume PostgreSQL as the illustrative dialect, with schema:

```sql
CREATE TABLE orders (
    order_id         text PRIMARY KEY,
    customer_id      text NOT NULL,
    tenant_id        text NOT NULL,
    status           text NOT NULL
                     CHECK (status IN ('PENDING', 'PAID', 'CANCELLED')),
    paid_at          timestamptz,
    revision         bigint NOT NULL DEFAULT 0
                     CHECK (revision >= 0)
);

CREATE TABLE order_lines (
    order_id         text NOT NULL REFERENCES orders(order_id),
    line_no          integer NOT NULL CHECK (line_no >= 1),
    sku              text NOT NULL,
    quantity         integer NOT NULL CHECK (quantity > 0),
    unit_price_minor numeric(20,0) NOT NULL
                     CHECK (unit_price_minor >= 0),
    PRIMARY KEY (order_id, line_no)
);
```

**Critical business assumptions:**

- All `unit_price_minor` values are integers in **one contractually defined currency unit** for the report scope. If multi-currency data exists, adding `currency` and grouping/converting under explicit rules is **mandatory**.
- `paid_at` applies to `PAID` orders; another constraint can enforce `status/paid_at` consistency depending on the model.
- Here total revenue is \( \sum_{\text{lines}} quantity\times unit\_price\_minor \), omitting tax/shipping/discounts/refunds because those fields **are not in the schema yet**.
- Exact integer `numeric(20,0)` avoids `float` limitations; also verify upper bounds on **the product quantity × price** and sums.

### 6.1. Why Define Business Meaning Before Writing Queries?

If a system processes refunds yet filters only `orders.status='PAID'`, the report may not reflect **net revenue**. A query running in 10 ms is still wrong if it omits refunds or mixes currency units.

**Performance is optimizing a correct calculation, never a substitute for defining it.**

### 6.2. Application Data Structures Can Differ

A service may represent intermediates as:

```typescript
type ReportLine = Readonly<{
  orderId: string;
  quantity: number;
  unitPriceMinor: bigint;
}>;

type ReportSummary = Readonly<{
  customerId: string;
  totalMinor: bigint;
  lineCount: number;
}>;
```

These are domain values for algorithms, not tied to SQL layout or JSON responses. Monetary digits may arrive from the driver as strings and parse into `bigint`.

## 7. Predicate Pushdown: Filter Where Data Lives

If a report needs only paid orders within a month for an authorized tenant, filter directly in the DB:

```sql
SELECT order_id, customer_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at >= $2
  AND paid_at < $3;
```

Here `$1, $2, $3` are PostgreSQL placeholders; the driver sends **bound parameters** separately from SQL text.

### 7.1. Why Use Half-Open Intervals?

The interval:

\[
[start, end)
\]

with `paid_at >= start` and `paid_at < end` avoids guessing "23:59:59.999..." and works across timestamp precisions. `start/end` must follow defined reporting timezone semantics, never arbitrary server local time.

### 7.2. Filters Should Not Be Moved to the App Without Cause

Poor example:

```typescript
// Pseudocode intentionally illustrating an anti-pattern.
const everyOrder = await db.query("SELECT * FROM orders");

const paidForTenant = everyOrder.rows.filter(
  row =>
    row.tenant_id === tenantId &&
    row.status === "PAID"
);
```

Problems:

- Transfers massive numbers of unneeded rows.
- Allocates objects/parses rows only to discard them.
- Risks **exposing other tenants' data** to an application layer that should not receive it.
- Places pointless load on the DB and network.
- Risks timeouts/GC pauses as data grows.

**Do not swing to the opposite extreme and claim every filter belongs in the DB.** Conditions relying on ML models, external service rules, or data absent from the DB call for another boundary—typically **safe coarse filtering in the DB → app processing on the reduced set**.

## 8. Projection Pushdown: Do Not Fetch Unused Columns

If only `order_id`, `status`, and `paid_at` are needed:

```sql
SELECT order_id, status, paid_at
FROM orders
WHERE tenant_id = $1;
```

differs from:

```sql
SELECT *
FROM orders
WHERE tenant_id = $1;
```

Differences can include:

- Bytes sent over driver and network.
- Fields decoded into objects.
- Unneeded reads of large JSON/text/blob columns.
- Eligibility for covering/index-only scans depending on indexes, visibility, and engine.
- Skipping cold columns in columnar engines.

There is no guarantee every storage engine/plan reads strictly the `SELECT`ed columns off disk, yet **projection remains an explicit contract that typically trims returned payloads**.

### 8.1. Do Not Drop Columns Required for Checks

Narrowing projections must never omit fields needed for:

- Authorization/tenant scope.
- Source revision reconciliation.
- Business invariants.
- Mapping outputs back to stable IDs.
- Deterministic sorting/pagination.

For example, if application stages join results by `orderId`, projections must keep that key even if a kernel sums only amounts.

## 9. Avoiding N+1: Turning Many Round-Trips into Planned Queries

A common ORM anti-pattern:

```text
1 query:    SELECT 1000 orders
1000 queries: SELECT lines WHERE order_id = ?
---------------------------------------------
1001 round trips / query executions
```

When every round-trip adds overhead, total latency balloons even if each sub-query looks fast individually.

### 9.1. Batch Lookup or Join

```sql
SELECT
    o.order_id,
    o.customer_id,
    l.line_no,
    l.quantity,
    l.unit_price_minor
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.tenant_id = $1
  AND o.order_id = ANY($2::text[])
ORDER BY o.order_id, l.line_no;
```

This uses PostgreSQL syntax; `$2` is an array parameter whose batch size must be bounded.

An alternative is issuing a separate batch query for all `order_lines` of the selected order IDs. Choosing a join vs. two batch queries depends on:

- Row counts and cardinality.
- Order vs. line row widths.
- Whether orders with zero lines must be retained.
- Consistency guarantees between queries.
- Pagination needs and network driver behavior.

### 9.2. Eliminating N+1 Does Not Mean Joining Every Relation

If an order has 1,000 lines and 1,000 events, joining both independent 1:N tables yields:

```text
1 order × 1000 lines × 1000 events
= 1,000,000 output rows for one order
```

Data **multiplies across joins**, not just "returns lots of rows." Options include:

- Pre-aggregating each relation in subqueries.
- Fetching the two child sets in two batch queries.
- Using JSON aggregation where schemas and memory budgets allow.
- Building a dedicated view/projection for the use case.

## 10. JOINs Alter Multiplicity: Check Before Summing

Consider one order having:

```text
Lines:
  L1: 2 × 100 = 200
  L2: 1 × 300 = 300

Payments:
  P1: 250
  P2: 250
```

Correct line total is 500; correct payment total is 500.

Wrong query:

```sql
SELECT
    o.order_id,
    SUM(l.quantity * l.unit_price_minor) AS gross_minor
FROM orders AS o
JOIN order_lines AS l ON l.order_id = o.order_id
JOIN payments AS p ON p.order_id = o.order_id
WHERE o.order_id = $1
GROUP BY o.order_id;
```

Because **2 lines × 2 payments** repeats every line twice, `gross_minor` becomes 1,000. Here `payments` is an illustrative table whose DDL is omitted from Section 6.

### 10.1. Better: Aggregate Each Side Separately

```sql
WITH line_totals AS (
    SELECT order_id,
           SUM(quantity * unit_price_minor) AS gross_minor
    FROM order_lines
    GROUP BY order_id
),
payment_totals AS (
    SELECT order_id,
           SUM(amount_minor) AS paid_minor
    FROM payments
    GROUP BY order_id
)
SELECT o.order_id, lt.gross_minor, pt.paid_minor
FROM orders AS o
LEFT JOIN line_totals AS lt ON lt.order_id = o.order_id
LEFT JOIN payment_totals AS pt ON pt.order_id = o.order_id
WHERE o.order_id = $1;
```

This is a **cardinality-correct logical sketch** for the described keys; the query optimizer may materialize or inline CTEs depending on DB/version/plan. On large tables, **push order-ID filters inside the aggregates** or use derived tables/subqueries to avoid aggregating the entire table for one order.

### 10.2. Do Not "Fix" with SUM(DISTINCT amount)

`SUM(DISTINCT l.quantity * l.unit_price_minor)` fails in principle: two distinct lines with the same line total collapse into one value. `DISTINCT` removes **duplicate values**, rather than preserving **distinct business rows by ID**.

Understand relations and group by the right keys—never paper over cardinality bugs with `DISTINCT`.

## 11. Aggregation Pushdown: Shrinking Many Rows to Few Results

Total amount for paid orders in a range:

```sql
SELECT
    o.customer_id,
    SUM(l.quantity * l.unit_price_minor) AS total_minor,
    COUNT(*) AS line_count
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.tenant_id = $1
  AND o.status = 'PAID'
  AND o.paid_at >= $2
  AND o.paid_at < $3
GROUP BY o.customer_id
ORDER BY o.customer_id;
```

This **groups by customer**, not by order. If a customer has multiple orders, it combines all lines across those filtered orders.

### 11.1. SQL Aggregates Follow NULL Rules

In SQL:

- `COUNT(*)` counts rows.
- `COUNT(column)` counts **non-NULL values** in `column`.
- `SUM(column)` skips NULL inputs and can return **NULL when there are no values to sum**.
- `COALESCE(SUM(column), 0)` produces zero under an explicit contract when no values exist.

In our illustrative schema, `quantity` and `unit_price_minor` are `NOT NULL`, so `SUM(l.quantity * l.unit_price_minor)` will not turn NULL due to those columns; still watch left joins and empty inputs.

### 11.2. What Does COUNT(*) Count After a Join?

`COUNT(*)` above counts **joined line rows**, not orders. To count orders that have lines:

```sql
COUNT(DISTINCT o.order_id)
```

may fit; however, if orders with zero lines must count too, an inner join already dropped them. Design queries around the exact **counting unit**: orders, lines, or customers.

### 11.3. Numeric Result Types

In PostgreSQL, `numeric(20,0)` stores exact integers at the declared scale; multiplication and summation use exact numeric arithmetic rather than `float`. Node.js drivers often return `numeric` as a **string** to avoid precision loss; check actual driver settings instead of assuming JSON numbers are always safe.

## 12. Two Ways to Compute in the App: One Faithful to Contracts, One Error-Prone

Suppose the DB returns filtered/joined line rows and the app aggregates by customer.

### 12.1. Error-Prone Way: Coercing Decimal to JavaScript Number

```typescript
// Do not use for large integer money:
const amount = Number(row.unit_price_minor);
total += row.quantity * amount;
```

If a value exceeds `Number.MAX_SAFE_INTEGER` or the running total crosses exact integer bounds, `Number` silently rounds without throwing.

### 12.2. Preserving Exact Amounts via Strings and `bigint`

```typescript
type LineRow = Readonly<{
  customer_id: string;
  quantity: number;
  unit_price_minor: string;
}>;

type Total = Readonly<{
  customerId: string;
  totalMinor: bigint;
  lineCount: number;
}>;

const NON_NEGATIVE_DECIMAL = /^(0|[1-9][0-9]*)$/;

function parseMinor(
  text: string,
  path: string
): bigint {
  if (
    typeof text !== "string" ||
    text.length > 40 ||
    !NON_NEGATIVE_DECIMAL.test(text)
  ) {
    throw new Error(path + ": expected valid integer string");
  }
  return BigInt(text);
}

function aggregateRows(
  rows: readonly LineRow[]
): readonly Total[] {
  const groups = new Map<string, {
    totalMinor: bigint;
    lineCount: number;
  }>();

  for (const [index, row] of rows.entries()) {
    if (
      !Number.isSafeInteger(row.quantity) ||
      row.quantity <= 0 ||
      !row.customer_id
    ) {
      throw new Error("Invalid row at index " + index);
    }

    const lineAmount =
      BigInt(row.quantity) *
      parseMinor(
        row.unit_price_minor,
        "rows[" + index + "].unit_price_minor"
      );

    const state = groups.get(row.customer_id)
      ?? { totalMinor: 0n, lineCount: 0 };

    state.totalMinor += lineAmount;
    state.lineCount += 1;
    groups.set(row.customer_id, state);
  }

  return [...groups]
    .map(([customerId, value]) => ({
      customerId,
      totalMinor: value.totalMinor,
      lineCount: value.lineCount,
    }))
    .sort((a, b) =>
      a.customerId < b.customerId ? -1 :
      a.customerId > b.customerId ? 1 : 0
    );
}
```

`aggregateRows` is an in-RAM processing function; it makes sense once rows are narrowed and there is a reason to compute in the application. Yet fetching 50 million rows just to run this function and return 100 totals requires **measured justification**, not guesswork.

### 12.3. BigInt Solves Only Part of the Contract

- `bigint` holds exact integers, yet **carries no currency unit**.
- Never sum differing currencies without defined conversions.
- `JSON.stringify` does not serialize `bigint` as a JSON number; DTOs should use decimal strings or an agreed encoding.
- Validate digit counts and resource bounds before parsing.
- If taxes/discounts use percentages, specify rounding rules, scale, and application timing.

## 13. Which Parts Belong in the Application?

An operation is not automatically suited to SQL just because source data lives in a DB.

For example, discount rules requiring:

- A separately versioned policy artifact.
- A unit-tested rule evaluation engine.
- An external predictive model.
- A currency exchange service with explicit snapshot/version and rounding rules.
- A graph algorithm with large intermediate state and custom optimization.

Can work by:

1. Filtering in the DB by tenant, status, and time window, projecting only needed columns.
2. Batching/streaming a **bounded** set to the application.
3. Normalizing into domain values or kernel-friendly SoA.
4. Running pure domain rules under a known policy version.
5. Returning only output DTOs or writing conditional results.

### 13.1. Do Not Put Uncontrolled Side Effects Inside UDFs

An SQL UDF or stored procedure can compute close to data, yet if it calls external services or sends emails inside a transaction, retries/rollbacks can trigger irreversible side effects. Separate computation from external side-effect dispatch, using patterns like a transactional outbox where appropriate.

### 13.2. Domain Rules Should Stay Independent of Storage Layout

A pure pricing function should not depend on row offsets, pointers, unstable surrogate DB keys, or incidental query ordering. Accepting **validated values** and returning **contracted results** keeps unit testing, DB migrations, and memory layout changes clean.

## 14. Hybrid Pipeline: Push Beneficial Operations First, Keep Domain in the App

A hybrid pipeline can do:

```text
DB storage (10,000,000 order lines)
  |
  | tenant + status + time predicates
  v
DB join/filter (400,000 matching lines)
  |
  | GROUP BY customer (2,000 customers)
  v
2,000 aggregate rows over network
  |
  | App: business ranking/rules needing policy version
  v
100 results to publish
```

Numbers are **illustrative**, not a real profile.

Benefits:

- DB handles filtering/joining/grouping optimizable via indexes and the query planner.
- Network transfers only aggregate results.
- Application retains complex domain logic difficult to express in SQL.
- Intermediates carry clear contracts: `customerId`, `totalMinor`, `lineCount`, and source snapshot/version.

### 14.1. When Does Pre-Aggregation Lose Needed Information?

If application rules need **per-transaction ordering** or per-SKU breakdown, a single per-customer sum loses required detail. Once aggregation discards detail, the app cannot recover it.

So before pushing aggregation down, ask:

> **Can all downstream operations be computed solely from the aggregated data?**

If not, choose finer grouping keys, carry additional aggregate fields, or retain the needed filtered rows.

### 14.2. Aggregation Can Change Semantics for Non-Associative Operations

For exact integers and overflow-free addition within domain bounds, partitioned sums preserve exact values. For floats, order-dependent reductions can differ bitwise. For medians, distinct counts, top-K, or certain business rules, **partials cannot simply be summed together**.

Safe pre-aggregation requires a defined **merge contract** per summary type.

## 15. Indexes and Predicates: Speed Is Not Only About Returning Fewer Bytes

Consider the filter:

```sql
SELECT order_id
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at >= $2
  AND paid_at < $3;
```

An index worth testing, depending on distribution and workload:

```sql
CREATE INDEX idx_orders_tenant_status_paidat
ON orders (tenant_id, status, paid_at);
```

**This is a hypothesis to test, not an unconditional production mandate.** Indexes add storage, insert/update overhead, and can affect locking/replication. The query planner may pick a different scan when selectivity is low.

### 15.1. Can the Predicate Exploit the Index?

Compare:

```sql
-- Typically favorable for range access:
WHERE paid_at >= $1
  AND paid_at < $2
```

against:

```sql
-- Needs functional index / expression strategy:
WHERE DATE(paid_at) = $1
```

Wrapping a column in a function can hinder using a **plain index on that column**, depending on the DB and expression-index support. Furthermore, `DATE(timestamptz)` can depend on session timezone semantics. For local-day reporting, convert **day boundaries** into exact instants in the target timezone and range-filter; handle DST transitions and calendar edge cases when DST applies.

### 15.2. Statistics Decide Plans, Not Index Names

For the exact same SQL, the planner might pick:

- Index scan.
- Bitmap index/heap scan.
- Sequential/table scan.
- Partition pruning.
- Parallel scan/aggregate.

Choices depend on statistics, distributions, table sizes, index correlation, cache, and cost settings. Never conclude "adding an index guarantees the query uses it."

## 16. Reading EXPLAIN as a Hypothesis to Verify

In PostgreSQL, start with:

```sql
EXPLAIN
SELECT customer_id, COUNT(*)
FROM orders
WHERE tenant_id = 'TENANT-01'
  AND status = 'PAID'
GROUP BY customer_id;
```

To measure actual execution in a permitted test environment:

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id, COUNT(*)
FROM orders
WHERE tenant_id = 'TENANT-01'
  AND status = 'PAID'
GROUP BY customer_id;
```

### 16.1. Reading Indicators

| Signal | Question |
| --- | --- |
| Estimated rows vs. actual rows | Are cardinality estimates way off? |
| Seq Scan / Index Scan | Do data volume and selectivity match the scan method? |
| Hash Join / Merge Join / Nested Loop | Do join strategy and input sizes make sense? |
| Sort/HashAggregate | Any disk spills or high memory usage? |
| Buffers/hit/read | Where are storage/cache accesses concentrated? |
| Execution time | Which operator consumes the most time? |
| Loops | Is an operator repeating too many times? |
| Parallel workers | Is a parallel plan actually helping? |

**`EXPLAIN ANALYZE` can actually execute the query.** Never run it carelessly on `UPDATE/DELETE/INSERT` in production "just to see." Use a read-only/test environment, proper transaction rollbacks, and verify side effects. Even `SELECT` can consume substantial I/O/CPU, fire side-effecting UDFs, or hold locks depending on the system.

### 16.2. Do Not Guess Cost from a Single Plan

Plans with warm caches differ from cold caches. Prepared statements can switch between generic and custom plans depending on database, driver, and parameters. A small tenant with 100 rows behaves very differently from a giant tenant with 50 million rows. Benchmarks must reflect **real distributions**, not a single random ID.

## 17. Correctness Under Transactions and Concurrency

Running computation inside the DB benefits from transactional snapshots, yet **sequential SQL statements do not automatically share one snapshot**.

Suppose the app executes:

```text
Query A: SELECT orders WHERE status='PAID'
...another request updates an order...
Query B: SELECT order_lines WHERE order_id IN (...)
App: compute total
```

If the two queries read at different points in time, the result can mix **old/new order status with a different line version**.

### 17.1. One Query vs. Two Queries Can Have Different Consistency

A single SQL join+aggregate typically evaluates under statement/snapshot semantics per active isolation level. Two statements in separate transactions do not share a snapshot. Even within one transaction, the **isolation level** governs visibility.

In PostgreSQL, `READ COMMITTED` and `REPEATABLE READ` behave differently regarding snapshots; do not generalize blindly across all DBMSs. Check actual transaction policies when output must stay consistent across multiple tables.

### 17.2. Read Boundaries and Write Boundaries Are Two Different Problems

If an API only reads a report, you need snapshot/query consistency. If an API **reads a balance and then updates it**, you must enforce **check-then-act** invariants via transactions/conditional updates—not merely a clean read snapshot.

```sql
-- Illustrates a conditional update for an account;
-- exact concurrency semantics depend on DB/schema.
UPDATE accounts
SET balance_minor = balance_minor - $1
WHERE account_id = $2
  AND balance_minor >= $1;
```

Check the updated row count. If transaction history is also written, coordinate inside a proper transaction. `accounts` is a separate illustrative table not in Section 6's `orders` DDL.

### 17.3. Overly Long Snapshots Have Costs Too

A read transaction held open for hours can block version cleanup/vacuuming, tie up connection pools, and hurt latency for other tasks depending on the database. For massive reports, consider snapshots/exports, read replicas, warehouses, or watermark/CDC batches rather than holding an indefinite transaction open.

## 18. SQL and TypeScript Can Produce Different Results for the "Same Expression"

Moving computation between DB and application **does not merely change where it runs**—it can change semantics.

### 18.1. NULL and Three-Valued Logic

SQL typically distinguishes `TRUE`, `FALSE`, and `UNKNOWN`. For instance, `col = NULL` is not the right null check; use `IS NULL`.

```sql
SELECT *
FROM orders
WHERE paid_at IS NULL;
```

In TypeScript:

```typescript
if (row.paid_at === null) {
  // Null value after driver decoding.
}
```

Do not mechanically port SQL expressions involving `NULL` to JavaScript `undefined`/`null` assuming identical truth tables. `WHERE` keeps only rows where the condition evaluates to TRUE; UNKNOWN rows are dropped.

### 18.2. Collation, Casing, and String Equality

SQL `ORDER BY name` or `name = $1` can depend on collations, case sensitivity, and DB settings. JavaScript `<` and `===` have different semantics from locale-aware comparisons. Grouping by name can yield different group counts if collation or normalization differs.

**Business IDs usually need explicit character and normalization contracts.** Never assume host, database, and browser locales match.

### 18.3. Numeric Types, Overflow, and Rounding

- PostgreSQL `numeric` holds exact decimals at declared precision/scale; JavaScript `number` is IEEE-754 double-precision float.
- SQL integer overflow and integer division semantics depend on types/dialects.
- `SUM` over different column types yields different return types/bounds.
- JavaScript `bigint` holds exact integers yet cannot represent arbitrary decimals.
- Monetary rounding rules must be specified explicitly, never defaulting to `Math.round` system-wide.

### 18.4. Timestamps and Timezones

PostgreSQL `timestamptz` represents an instant in time with timezone semantics; display formatting can depend on session timezone. JavaScript `Date` has millisecond precision, whereas databases can hold higher precision. When projecting, align instant semantics, precision, timezone, and day boundaries.

### 18.5. Float Aggregation Order and Determinism

Parallel SQL aggregation can combine partial floats in a different order than sequential app code. Floating-point addition is not strictly associative:

\[
(a+b)+c\ne a+(b+c)
\]

at the bit level.

If bit-for-bit reproducibility is required, enforce strict reduction order; if tolerances apply, define domain-meaningful bounds. For money, use exact decimal/integer types by contract rather than arbitrary float aggregates.

### 18.6. Do Not Silently Drop Bad Data When Shifting Boundaries

A query adding `WHERE total IS NOT NULL` may filter out malformed rows that an application validator was supposed to reject. If missing data means "invalid record requiring quarantine," filtering it out is not equivalent to rejecting it.

**Valid optimizations must preserve both the dataset and the error policy**, not just accidentally produce a matching sum.

## 19. Validating DB Aggregate Results at the Application Boundary

When a query runs in the DB, the app receives a **driver-decoded DTO**; never assume every type was preserved automatically.

For example, Section 11's SQL result might arrive from the driver as:

```json
{
  "customer_id": "CUS-017",
  "total_minor": "262500",
  "line_count": "5"
}
```

In certain PostgreSQL driver configurations, `numeric` and `bigint` arrive as strings to avoid JavaScript rounding. **This is a configurable convention**, not a universal standard across all drivers. Choose decoder contracts matching your driver/settings and test boundary numbers.

### 19.1. Separating Query Results from Domain Values

```typescript
type RawAggregateRow = Readonly<{
  customer_id: unknown;
  total_minor: unknown;
  line_count: unknown;
}>;

type CustomerTotal = Readonly<{
  customerId: string;
  totalMinor: bigint;
  lineCount: bigint;
}>;

const WHOLE_NONNEGATIVE = /^(0|[1-9][0-9]*)$/;

function exactNonnegativeInteger(
  input: unknown,
  field: string
): bigint {
  if (
    typeof input !== "string" ||
    input.length > 80 ||
    !WHOLE_NONNEGATIVE.test(input)
  ) {
    throw new Error(field + ": expected nonnegative integer string");
  }
  return BigInt(input);
}

function decodeAggregateRow(
  row: RawAggregateRow
): CustomerTotal {
  if (
    typeof row.customer_id !== "string" ||
    row.customer_id.length < 1 ||
    row.customer_id.length > 128
  ) {
    throw new Error("Invalid customer_id");
  }

  return Object.freeze({
    customerId: row.customer_id,
    totalMinor: exactNonnegativeInteger(
      row.total_minor,
      "total_minor"
    ),
    lineCount: exactNonnegativeInteger(
      row.line_count,
      "line_count"
    ),
  });
}
```

**Decoder assumptions:** SQL guarantees non-negative quantities/amounts and the driver returns numeric/count values as decimal integer strings. If the driver returns native `bigint`, or `SUM` can turn negative from refunds, the decoder needs a **different contract**. Never patch it by casting everything to `Number(...)`.

### 19.2. Parameterized Query Adapter

```typescript
interface QueryClient {
  query<Row>(
    sql: string,
    params: readonly unknown[]
  ): Promise<Readonly<{ rows: readonly Row[] }>>;
}

async function loadCustomerTotals(
  db: QueryClient,
  tenantId: string,
  startUtc: string,
  endUtc: string
): Promise<readonly CustomerTotal[]> {
  if (!tenantId || tenantId.length > 128) {
    throw new Error("Invalid tenantId");
  }

  const start = Date.parse(startUtc);
  const end = Date.parse(endUtc);
  if (
    !Number.isFinite(start) ||
    !Number.isFinite(end) ||
    start >= end
  ) {
    throw new Error("Invalid time range");
  }

  const sql = [
    "SELECT o.customer_id,",
    "       SUM(l.quantity * l.unit_price_minor) AS total_minor,",
    "       COUNT(*) AS line_count",
    "FROM orders AS o",
    "JOIN order_lines AS l ON l.order_id = o.order_id",
    "WHERE o.tenant_id = $1",
    "  AND o.status = 'PAID'",
    "  AND o.paid_at >= $2",
    "  AND o.paid_at < $3",
    "GROUP BY o.customer_id",
    "ORDER BY o.customer_id",
  ].join(" ");

  const response = await db.query<RawAggregateRow>(
    sql,
    [tenantId, new Date(start).toISOString(), new Date(end).toISOString()]
  );

  return response.rows.map(decodeAggregateRow);
}
```

`QueryClient` is an **illustrative interface**, not a live database connection. A real adapter must ensure safe parameter binding, proper query result typing, error/timeout handling, access control, and memory bounds on returned groups.

### 19.3. Watch Out When Using `Date.parse` at API Boundaries

The snippet above verifies `start`/`end` parse as valid timestamps and form a non-empty range. Production APIs should enforce a **strict format** (e.g., ISO 8601 UTC with `Z`), precision, timezone, and maximum range bounds. `Date.parse` accepts diverse runtime-dependent formats and **does not replace a schema validator**.

### 19.4. Mind the Output Array Size of GROUP BY

An aggregate query does not guarantee few rows if `customer_id` has huge cardinality. 100 million orders across 50 million customers can return tens of millions of groups; `response.rows.map(...)` will still cause memory pressure.

Know **output cardinality**, enforce limits/pagination/streaming, or move to a suitable reporting store. Having `GROUP BY` does not automatically imply a small payload.

## 20. Streaming Large Results with Bounded Memory

When a query returns too many rows to hold in RAM at once, use cursors/server-side streaming or an equivalent driver mechanism.

### 20.1. Batch-Read Model

```text
DB cursor / result set
    |
    | fetch batch <= 1000 rows
    v
App validates + transforms
    |
    | write output with backpressure
    v
Network/file/next stage
    |
    | only after batch is processed
    v
Fetch next batch
```

Goals:

- Peak memory scales with **batch size + retained aggregate state**, not total row count.
- Slow consumers throttle producers (backpressure).
- Clean cancellation when clients disconnect.
- Appropriate transaction/snapshot lifetime while streaming.

### 20.2. A TypeScript Loop Over an Abstract Stream Source

```typescript
type Source = AsyncIterable<LineRow>;

async function countValidLines(
  source: Source,
  onProgress: (count: bigint) => Promise<void>
): Promise<bigint> {
  let count = 0n;
  for await (const row of source) {
    if (
      typeof row.customer_id !== "string" ||
      !Number.isSafeInteger(row.quantity) ||
      row.quantity <= 0
    ) {
      throw new Error("Invalid line data");
    }

    parseMinor(
      row.unit_price_minor,
      "row.unit_price_minor"
    );

    count++;

    if (count % 1000n === 0n) {
      await onProgress(count);
    }
  }
  return count;
}
```

This snippet illustrates a streaming read loop. `Source` must be backed by a driver adapter supporting true cursors/streams. **Never assume** calling `db.query("SELECT ...")` and wrapping the already-loaded array in an `AsyncIterable` is real streaming.

### 20.3. Per-Group State May Still Need Storage

Aggregating by customer when rows arrive in arbitrary order requires `Map<customerId,partialSum>` across all customers. Even reading one row at a time from a cursor, state memory can be \(O(G)\), where \(G\) is group count.

Alternatives:

- Group/aggregate in the DB and stream groups.
- `ORDER BY customer_id`, reduce sequentially per group, and flush whenever the key changes.
- Partition to disk by key and process each partition.
- Use bounded external sort/aggregation if needed.

**Streaming source data does not guarantee O(1) memory for every algorithm.** Account for the computation's working set.

### 20.4. Cursors Hold DB Resources

A long-lived cursor holds a transaction/session, ties up connection pool slots, or retains old snapshots. When consumers cancel, cancel/close cursors and release resources immediately. If consumer processing takes many minutes, an export/async job often fits better than an online query.

## 21. Top-K, Sorting, and Window Functions

Asking "top 10 highest-revenue customers this month" usually belongs in the DB:

```sql
SELECT
    o.customer_id,
    SUM(l.quantity * l.unit_price_minor) AS total_minor
FROM orders AS o
JOIN order_lines AS l
  ON l.order_id = o.order_id
WHERE o.tenant_id = $1
  AND o.status = 'PAID'
  AND o.paid_at >= $2
  AND o.paid_at < $3
GROUP BY o.customer_id
ORDER BY total_minor DESC, o.customer_id ASC
LIMIT 10;
```

Notes:

- `ORDER BY total_minor DESC` defines ranking.
- `customer_id ASC` provides a deterministic tie-breaker.
- `LIMIT 10` shrinks output, though the DB may still inspect all qualifying groups.
- If a customer has zero lines, the inner join excludes that customer.
- If totals span mixed currencies, this query is wrong by business rules; group by currency or apply contracted conversions.

### 21.1. Window Functions Do Not Replace Every GROUP BY

Another requirement: "For each customer, fetch their 3 most recent paid orders":

```sql
WITH ranked AS (
  SELECT
      o.order_id,
      o.customer_id,
      o.paid_at,
      ROW_NUMBER() OVER (
        PARTITION BY o.customer_id
        ORDER BY o.paid_at DESC, o.order_id DESC
      ) AS rank_no
  FROM orders AS o
  WHERE o.tenant_id = $1
    AND o.status = 'PAID'
)
SELECT order_id, customer_id, paid_at
FROM ranked
WHERE rank_no <= 3
ORDER BY customer_id, paid_at DESC, order_id DESC;
```

Window functions preserve individual rows to rank them, whereas `GROUP BY` collapses rows into one row per group. Inspect query plans/indexes, as ranking across many partitions can consume significant sort/memory resources.

### 21.2. Do Not Move Millions of Rows to the App Just for Top 10

When ranking depends only on stored data and SQL expresses it cleanly, the DB cuts network traffic and object allocations dramatically. If ranking relies on complex external policies, push down a safe **candidate filter** and rank in the app—provided the filter never eliminates valid Top-K candidates.

## 22. Pagination: OFFSET, Keyset, and Mutating Data

For large results, APIs typically paginate.

### 22.1. OFFSET Has Trade-Offs

```sql
SELECT order_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
ORDER BY paid_at DESC, order_id DESC
LIMIT 50 OFFSET 100000;
```

Large offsets can force the database to scan and discard vast numbers of rows before returning 50 rows, depending on the plan. When rows are inserted/deleted between page requests, offsets can also cause duplicates or skipped rows.

### 22.2. Keyset with Composite Ordering

First page:

```sql
SELECT order_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at IS NOT NULL
ORDER BY paid_at DESC, order_id DESC
LIMIT 50;
```

Suppose the last item has key `(lastPaidAt,lastOrderId)`. Next page:

```sql
SELECT order_id, paid_at
FROM orders
WHERE tenant_id = $1
  AND status = 'PAID'
  AND paid_at IS NOT NULL
  AND (paid_at, order_id) < ($2, $3)
ORDER BY paid_at DESC, order_id DESC
LIMIT 50;
```

Tuple comparison here uses PostgreSQL syntax; semantics work because both keys sort **descending** and compare strictly against the last key. Ensure `order_id` is unique, `paid_at` is non-NULL within scope, and evaluate a matching index.

### 22.3. Keyset Still Does Not Create a Historical Snapshot

If `paid_at` or `status` mutates between requests, rows can shift across key boundaries. For a report at **one consistent version**, use a snapshot/temporal version or an export job. Keyset pagination reduces performance issues and some skip/duplicate anomalies compared to OFFSET, yet **does not turn mutable data immutable**.

### 22.4. Cursors/Tokens Must Be Validated

If an API issues continuation tokens, tokens should carry or derive scope: tenant, filters, sort order, last key, snapshot version, and policy expiration. Never trust a client-supplied token to authorize reading another tenant. Sign or protect integrity/authenticity when tokens expose sensitive state.

## 23. Materialized Views and Precomputation

A report queried thousands of times per hour should usually not re-group all source data on every request.

Options include:

- **Materialized views:** stored query results refreshed per policy.
- **Summary tables:** aggregates maintained by jobs, triggers, or event consumers.
- **Keyed caches:** cached results with invalidation/TTL.
- **Warehouses/read replicas:** isolating analytical workloads from the OLTP primary.

### 23.1. Daily Summary Table Example

```sql
CREATE TABLE daily_customer_totals (
    tenant_id       text NOT NULL,
    report_day      date NOT NULL,
    customer_id     text NOT NULL,
    total_minor     numeric(30,0) NOT NULL
                    CHECK (total_minor >= 0),
    order_count     bigint NOT NULL
                    CHECK (order_count >= 0),
    source_revision bigint NOT NULL,
    PRIMARY KEY (tenant_id, report_day, customer_id)
);
```

**This is an example read-model schema** without update logic. `total_minor` stays accurate only if producers properly account for orders, payments/reversals/refunds per metric definitions and use the right timezone for `report_day`.

### 23.2. Incremental Updates Risk Double Counting

If an `OrderPaid` event arrives twice and the consumer adds it twice, totals double.

Solutions can require:

- Event IDs and deduplication.
- Per-aggregate revision sequences.
- Transactions or outbox/inbox patterns.
- Rebuild-from-source and periodic reconciliation.
- Policies for late events, refunds, and corrections.

**A fast materialized result that is wrong is still a data bug.**

### 23.3. Freshness Is Part of the API Contract

A report can carry:

```text
asOfUtc:      2026-12-13T06:00:00Z
sourceOffset: 000012345
generatedAt:  2026-12-13T06:00:05Z
```

These values illustrate metadata. Consumers must know **which timestamp or offset** the report reflects, not just amounts.

A use case needing real-time balances cannot silently use an hourly cached table without altering the contract.

### 23.4. Materialized Views Differ from Regular Views

A regular SQL view is a logical query definition; a materialized view stores result rows. Refresh mechanisms, consistency, read serving, and concurrent refresh support vary by DB/version. Never assume both have similar costs just because both are called "views."

## 24. Caching Results and Consistency Limits

Caching usually sits **after** DB computation or application transformation.

### 24.1. A Cache Key Must Reflect Semantics

A report can depend on:

```text
tenantId
filterStartUtc
filterEndUtc
currency
reportPolicyVersion
authorizationScope
dataSnapshotVersion
```

If a cache key is simply `"revenue:today"`, it can easily:

- Serve the wrong tenant's data.
- Serve results for the wrong timezone.
- Mix currency units.
- Serve stale results after a reporting-policy change.
- Serve invalidated numbers after corrections.

### 24.2. Cache Invalidation Needs a Strategy

Options:

- TTL with an explicit staleness agreement.
- Invalidation on events/writes.
- Versioned keys tied to source revisions/watermarks.
- Explicit refreshes.
- Batch materialization with published versions.

Each has failure modes. TTL does not guarantee "latest" data; event invalidation can drop or lag; versioned keys require cleanup.

### 24.3. Never Cache Across Authorization Boundaries Without Checking

A service may cache **per-tenant data**, yet before returning it must verify the current caller is authorized for that tenant/scope. Security boundaries must never be optimized away.

## 25. CQRS and Read Models: Instead of Repeating a Giant Join

An application with complex writes yet heavy reporting reads can maintain an optimized **read model**.

```mermaid
flowchart TD
    A["Domain command"] --> B["Transactional write model"]
    B --> C["Outbox / change stream"]
    C --> D["Idempotent projection"]
    D --> E["Read model / summary tables"]
    E --> F["Fast API queries"]
    B --> G["Rebuild/reconciliation path"]
    G --> E
```

In this design:

- **Write model** enforces transactional invariants.
- **Read model** shapes projections for query needs.
- **Projections** consume events/CDC, carry versions, and can rebuild on schema changes.
- **Consumers** are informed of or accept **update lag** between the two sides.

### 25.1. Do Not Adopt CQRS Just for One Slow Query

A suitable index or fixing join fan-out is often far simpler. CQRS adds complexity in event ordering, idempotency, offsets, migrations, dual reads, and reconciliation.

Require real workload evidence—such as expensive aggregates repeated heavily, read-heavy traffic, and tolerant freshness policies.

### 25.2. Event Projection Is Not an Unconditional SUM

If `OrderPaid` and `OrderRefunded` have different semantics, projectors need state transitions and idempotency. If events arrive late or out of order, totals must adjust properly. A naive `total += event.amount` cannot handle every case.

## 26. Security at the DB–Application Boundary

Deciding "filter in DB or app?" is simultaneously a decision about **which data is permitted to leave storage**.

### 26.1. Parameterization Is Mandatory

Never do:

```typescript
// Unsafe: concatenating input into SQL text.
const sql =
  "SELECT * FROM orders WHERE tenant_id = '" +
  tenantId +
  "'";
```

Instead:

```typescript
const sql =
  "SELECT order_id, status FROM orders WHERE tenant_id = $1";

const result = await db.query(sql, [tenantId]);
```

Bound parameters separate data values from SQL syntax. When building **dynamic column names, sort directions, or identifiers**, standard value placeholders do not work for identifiers; use strict allowlists and DB-appropriate identifier quoting rather than arbitrary string concatenation.

### 26.2. Tenant Filtering and Row-Level Security

In multi-tenant applications, filtering `tenant_id` only after fetching rows risks data leaks. Use:

- `tenant_id = $1` predicates in every scoped query.
- Least-privilege DB roles/permissions.
- Row-level security (RLS) when supported and properly configured.
- Multi-tenant security tests.
- Audits to catch queries missing tenant scopes.

**RLS does not replace full authorization**, and SQL predicates alone do not prove the user is authorized for the `tenantId` they sent. Auth policies must bind callers to trusted scopes.

### 26.3. Aggregates Can Still Leak Sensitive Data

Returning total revenue for a group containing a single customer can indirectly expose private details. Reporting should consider privacy/minimum group thresholds, masking, disclosure controls, and rate limits where relevant. Returning only numbers does not automatically make a query safe.

### 26.4. Logs and Query Plans

Do not log raw SQL parameter values containing PII or secrets to unauthorized monitoring systems. `EXPLAIN ANALYZE` outputs and logs can expose table names, column names, parameter literals, or sensitive metadata; restrict environments and permissions accordingly.

## 27. Is Offloading CPU from the DB Always an Optimization?

No. Moving processing to the app may save DB CPU yet force the app to transfer hundreds of MB over the network, allocate objects, and recompute on every request.

### 27.1. DB Resources Are Shared Resources

Databases typically face constraints on:

- Connection/worker counts.
- Memory for hash joins/sorts.
- Storage IOPS and buffer caches.
- WAL/log writes and replication lag.
- Concurrent transaction throughput.
- CPU/NUMA/memory bandwidth.

Pushing heavy analytics onto an OLTP DB can inflate write latency and hurt critical paths. **Offloading** analytics to replicas, warehouses, or batch services can help, though each introduces latency/staleness/cost trade-offs.

### 27.2. Some Operations Are Cheap in the App and Expensive in the DB

If 100 values are already in app memory (received from another API), sending them down to a DB just to compute `AVG` adds an unnecessary round-trip.

Conversely, when data lives only in the DB and reduces to one summary row, shipping everything to the app just to call `reduce` rarely makes sense.

**Put computation close to where the data resides**, provided doing so honors contracts, security, and capacity limits.

### 27.3. Connection Pool Limits

An application firing too many concurrent small queries can exhaust the DB connection pool and create queueing latency. Batching queries and bounding app concurrency cut round-trips without creating giant queries that blow memory/timeouts.

## 28. DOP at the Application Layer: Object Graphs, SoA, and Batch Processing

When a large set still needs application-side processing after sensible pushdown, RAM layout becomes important.

### 28.1. Object Rows

```typescript
type PositionRow = Readonly<{
  entityId: number;
  x: number;
  y: number;
  vx: number;
  vy: number;
}>;

const positions: readonly PositionRow[] = [];
```

Convenient for domain/DTO code and single-record inspection. Yet for kernels continuously updating millions of positions, objects add overhead and touch unneeded fields.

### 28.2. SoA for Scanning Hot Fields

```typescript
type PositionColumns = Readonly<{
  ids: Int32Array;
  x: Float64Array;
  y: Float64Array;
  vx: Float64Array;
  vy: Float64Array;
}>;

function moveColumns(
  data: PositionColumns,
  dt: number
): void {
  const n = data.ids.length;
  if (
    data.x.length !== n ||
    data.y.length !== n ||
    data.vx.length !== n ||
    data.vy.length !== n ||
    !Number.isFinite(dt)
  ) {
    throw new Error("Invalid columns/dt");
  }

  // Internal mutation: caller must retain exclusive ownership.
  for (let i = 0; i < n; i++) {
    data.x[i] += data.vx[i] * dt;
    data.y[i] += data.vy[i] * dt;
  }
}
```

With SoA, hot numeric columns traverse uniformly by index; kernels exploit cache/prefetching and some runtimes may vectorize. **Never claim JavaScript JITs always emit SIMD**. Crucially, maintain exclusive ownership and `ids[i]` ↔ `x[i]`/`vx[i]` alignment.

### 28.3. When Is Representation Conversion Worthwhile?

If data is fetched as objects, packing into SoA adds cost:

\[
T_{\mathrm{total}} =
T_{\mathrm{fetch}} + T_{\mathrm{decode}} +
T_{\mathrm{pack}} + F\cdot T_{\mathrm{kernel}} +
T_{\mathrm{project}}.
\]

SoA is typically worth considering when:

- The same batch is processed across multiple passes (`F` is large).
- Hot kernels read only a few columns.
- Element count is substantial.
- Packed layouts can serve as the working representation for a phase.
- Profiling shows locality/allocations are the bottleneck.

To compute two simple totals once, **let the DB aggregate** instead of fetching + packing + vectorizing in the app.

### 28.4. Do Not Use Floats to Optimize Money Math

`Float64Array` cannot represent all large integers exactly. Monetary columns may need `BigInt64Array` **if** values stay within signed 64-bit bounds and overflow is guarded, or decimal strings/bigint/decimal libraries; never force unbounded money into floats just for SIMD.

### 28.5. ECS and Stable IDs

In simulation/ECS domains, queries place data in archetype chunks. Layout changes/compaction shift dense row indexes; DB/wire outputs need stable entity IDs and versions rather than `rowIndex` as durable keys. If serializing while ECS workers mutate or migrate archetypes, use barriers/snapshots to avoid mixing states.

## 29. Parallel Processing in the Application and Data Ownership

A batched pipeline can fan work out across workers:

```text
DB fetch → validate row/batch
      |
      v
Read-only snapshot
      |
      +→ Worker A processes IDs 0..999
      +→ Worker B processes IDs 1000..1999
      +→ Worker C processes IDs 2000..2999
      |
      v
Join/barrier → merge/projection → publish
```

Prerequisites:

- Inputs are never mutated while workers read.
- Output buffers have **disjoint write ranges**.
- No worker mutates shared indexes/mappings unsafely.
- Partial reductions merge under arithmetic and ordering contracts.
- Never publish partial results if a worker fails.

### 29.1. A Parallel SQL Query Differs from Parallel App Workers

DBMSs have their own parallel query execution engines. When an aggregate can run in parallel inside the DB, moving it to app workers brings no automatic gain. Compare total costs and CPU contention on both sides plus network bandwidth.

### 29.2. Separate Compute from I/O and Side Effects

If each worker calls an external API to compute discounts, workers can hit rate limits or produce unpredictable side-effect ordering. Prefer:

- Fetching versioned/consistent external facts before the compute phase when reasonable.
- Running pure kernels on the snapshot.
- Committing/publishing results at the coordinator.
- Isolating side-effect retries/idempotency from computation.

### 29.3. False Sharing Differs from Data Races

Two workers writing to distinct slots may be logically sound yet share a cache line, generating coherence traffic (false sharing). Writing the same slot without synchronization is a data race. Never use padding as a substitute for proper ownership/synchronization.

## 30. When Data Spans Multiple Databases or Services

Orders may live in one DB, exchange rates in another service, and customer segments in a third system.

A single SQL query in one DB **cannot generally** join three sources with single-transaction consistency. Options include:

- Syncing data into a versioned read model/warehouse.
- Federated query engines where supported and suitable.
- Batched ID lookups to avoid cross-service N+1.
- Application orchestrators pinning snapshots/versions/timings across sources.
- Event-driven materialization with explicit eventual consistency.

### 30.1. Every Source Needs a Timestamp / Version

A report can attach metadata:

```text
ordersSnapshot:   revision 11235
fxRatesVersion:   rate-set-2026-12-13
customerSegment:  segment-model-v7
generatedAtUtc:   2026-12-13T07:30:00Z
```

Values are illustrative. Without recording policy versions and per-source "as of" marks, two runs of the same report can differ with no explanation.

### 30.2. App-Side Joins Still Need Cardinality Checks

An in-app hash join:

```text
customerId → segment
orderId → orders
```

must specify key uniqueness, missing matches, nullability, and output row counts. If an API returns two segment records for one `customerId`, an assumed one-to-one join doubles total revenue just like SQL join fan-out.

### 30.3. Cross-Source Snapshots Do Not Exist Automatically

Two services without a shared transaction do not automatically align at "the same instant." Define an accepted consistency contract, watermarks/coordinated snapshots, or explicit staleness metadata on outputs.

## 31. Equivalence Testing Between SQL and Application Logic

Before claiming "pushing SUM into the DB preserves meaning," build a **correctness oracle** independent of benchmarks.

### 31.1. Small Fixture, Hand-Computed Result

Suppose a tenant has:

```text
Orders:
  O1, C1, PAID
  O2, C1, PAID
  O3, C2, PENDING
  O4, C2, PAID

Lines:
  O1: 2 × 100 = 200
  O1: 1 × 300 = 300
  O2: 1 × 200 = 200
  O3: 9 × 999 = 8991  (PENDING, excluded)
  O4: 3 × 50  = 150
```

Result under the gross paid lines formula:

```text
C1 total = 700; line_count = 3
C2 total = 150; line_count = 1
```

`line_count` counts C1's three **line rows**, not total units sold (2+1+1=4) and not order count (2). Verify SQL and `aggregateRows` match **this exact meaning**.

### 31.2. Edge Cases to Test

- Tenant with no orders → empty output or 0 total? Contract must specify.
- Order with no lines → inner join omits it; is that acceptable?
- Two lines with identical amounts → never collapse with `SUM(DISTINCT ...)`.
- Multiple payments/events → never multiply join rows.
- `NULL` or unsupported status → reject, exclude, or quarantine?
- Exact `[start,end)` interval boundaries.
- Timestamps with different offsets representing the same instant.
- Customer IDs with Unicode/casing differences.
- Monetary totals exceeding JavaScript safe integers.
- One customer across multiple orders and multiple tenants.
- Concurrent updates while the app runs two separate queries.
- Ranking ties and keyset pagination boundaries.
- Cancelled or mid-stream failed result streams.
- Multi-currency data and refunds/corrections if supported by domain.

### 31.3. Test SQL Against a Real Database, Not Just Mocks

Mocking `QueryClient` tests decoders and application policies, yet does not verify SQL joins, NULLs, isolation, or index behavior. For PostgreSQL-specific behavior like `numeric`, `timestamptz`, and tuple comparisons, run integration tests against a compatible PostgreSQL instance.

Never run integration tests that mutate production data.

### 31.4. A TypeScript Test for Application Summation

```typescript
import { strict as assert } from "node:assert";

const lines: readonly LineRow[] = [
  { customer_id: "C1", quantity: 2, unit_price_minor: "100" },
  { customer_id: "C1", quantity: 1, unit_price_minor: "300" },
  { customer_id: "C1", quantity: 1, unit_price_minor: "200" },
  { customer_id: "C2", quantity: 3, unit_price_minor: "50" },
];

const totals = aggregateRows(lines);

assert.deepEqual(totals, [
  { customerId: "C1", totalMinor: 700n, lineCount: 3 },
  { customerId: "C2", totalMinor: 150n, lineCount: 1 },
]);

assert.throws(
  () => aggregateRows([
    { customer_id: "C1", quantity: 1, unit_price_minor: "1.5" },
  ]),
  /unit_price_minor/
);
```

This test uses `LineRow`/`aggregateRows` from Section 12. Placing these snippets in the same TypeScript module yields unit tests for the application reducer, while separate integration tests remain necessary for the DB.

## 32. Controlled Benchmarks Without Hiding Inconvenient Costs

### 32.1. Approaches to Compare

A. **DB aggregate:** SQL filters+joins+groups, returns 10–1,000 rows; app validates/formats.

B. **App aggregate:** SQL returns filtered/joined line rows; app decodes and aggregates with `bigint`.

C. **Hybrid:** DB filters/projects or pre-aggregates by suitable groups; app runs domain rules and result projection.

D. **Precomputed read model:** query materialized summaries with a documented freshness contract.

### 32.2. Enforce Identical Correctness Requirements

Never compare:

- A with tenant filtering against B without it.
- A summing exact numeric against B summing rounding `Number`.
- A querying 10 customers against B querying 1,000 customers.
- A reading one snapshot against B stitching two queries at different times.
- A computing gross revenue against B subtracting refunds.
- A running on warm cache against B running cold unrecorded.

Every approach must produce **the exact same business results** or explicitly state quality/freshness differences.

### 32.3. Metric Suite

| Metric | Helps answer |
| --- | --- |
| End-to-end p50/p95/p99 | How long does the user wait? |
| DB execution time | How much time is spent inside the query? |
| DB CPU/IO/locks | Does it hurt other writers/requests? |
| Rows read / rows returned | Selectivity, fan-out, and aggregation ratio |
| Wire bytes | Actual network payload |
| Network round-trips | N+1 or request overhead |
| App allocations / GC | Does object decoding pressure GC? |
| App CPU / peak heap | How much work does the app carry? |
| DB temp spill/hash memory | Do groups/sorts exceed DB memory? |
| Pool wait / concurrent QPS | Connection bottlenecks and throughput |
| Correctness mismatches | Did optimization alter semantics? |
| Report freshness | How stale is the data? |

### 32.4. Test Multiple Workloads and Distributions

Vary:

- 1,000 / 100,000 / 10,000,000 line rows.
- 1 / 100 / 100,000 customers (varying output cardinality).
- One huge tenant vs. many small tenants.
- Filter selectivity 0.01% / 10% / 90%.
- Data fitting in cache vs. exceeding cache.
- Single-request paths vs. high concurrency.
- Heavily skewed line counts on a few orders.
- Varying memory budgets.
- Short vs. long report time windows.

**Never mistake a microsecond benchmark for production load.** Choose based on representative workloads.

### 32.5. Experimental Protocol

1. Prepare approved fixtures/golden results.
2. Warm up and run across parameter sets with varied cardinality.
3. Log redacted SQL/params and exact JDK/Node/DB versions/configs.
4. Capture database plans in a permitted test environment.
5. Record network bytes, row counts, app allocations, and wall-clock time.
6. Alternate A/B run order across trials to reduce cache-warming bias.
7. Compare percentiles and variance, not just one timing.
8. Check impact on **other workloads sharing the same DB**.
9. Pick the approach meeting correctness, security, SLOs, and resource budgets.

## 33. Break-Even Calculation with an Illustrative Example

Suppose:

- DB aggregation takes **40 ms** in the database, returns little data, and app decode takes **2 ms**.
- App aggregation needs DB read/filter returning rows in **18 ms**, network transfer **40 ms**, and decode+compute **25 ms**.
- Both incur a **5 ms** fixed round-trip in the illustrative environment.

Then:

\[
T_{\mathrm{DB}}=5+40+2=47\text{ ms}.
\]

\[
T_{\mathrm{app}}=5+18+40+25=88\text{ ms}.
\]

In this model, DB pushdown is 41 ms/request faster.

Yet if the DBA reports that the aggregate query burns heavy CPU/temp disk and spikes OLTP queue latency under load, reconsider alternatives: read replicas/warehouses, materialized views, incremental aggregation, or workload offloading.

### 33.1. Byte Calculations to Avoid Gut-Feeling Conclusions

Suppose 100,000 rows remain after filtering, at 80 encoded bytes per row:

\[
100{,}000\times80
=8{,}000{,}000\text{ bytes}\approx8\text{ MB (decimal)}.
\]

Over an ideal 100 MB/s effective link ignoring overhead:

\[
T_{\mathrm{transfer,min}}\approx 8/100
=0.08\text{ s}=80\text{ ms}.
\]

Real time depends on protocol, latency, contention, encoding, compression, and connection behavior. **80 ms is merely an illustrative division**, not a measurement.

If the DB trims output to 100 rows × 80 bytes = 8 KB, payload transfer time drops dramatically—while query execution and round-trips remain.

### 33.2. Factor in Repeated Queries

An expensive query running 10,000 times/hour often warrants a materialized/incremental read model rather than recomputing from scratch every time. If outputs change on every write and must stay real-time, precomputation pays update/invalidation costs; never treat caching as free.

## 34. Choosing Boundaries with an Ordered Process

Before optimizing code, follow this sequence:

1. **Define exact results:** entities, units, timestamps, statuses, refunds, currencies, null behavior?
2. **Identify authoritative sources:** which DB, which version, which transactions update it?
3. **Measure data volumes:** rows read, rows returned, bytes, group counts, join cardinalities.
4. **Enforce security near the source:** tenant predicates/row policies, never fetch unauthorized rows.
5. **Push safe filters and projections:** cut bytes early while keeping invariant columns.
6. **Push joins/aggregations when semantics fit:** never discard details the app still needs.
7. **Keep specialized domain rules in the app:** pass validated, versioned values instead of pulling whole tables unnecessarily.
8. **Handle consistency:** single query, single transaction, watermarks, read models, or export snapshots?
9. **Pick in-RAM representations:** objects for small domain sets; SoA/chunks if hot kernels have evidence.
10. **Bound resources:** max rows, batch sizes, query timeouts, app memory, DB QPS.
11. **Reconcile results and benchmark:** identical fixtures/contracts, end-to-end and system-wide impact.
12. **Monitor post-deployment:** query plans evolve with data growth; re-measure as volumes/tenant skew shift.

This is a **decision process**, not a declaration that SQL must always beat app code.

## 35. Common Misconceptions

**"Databases always compute faster than applications."** False. Specialized logic, data already in the app, DB load, or UDF limits can favor other placements.

**"Applications are always more flexible, so just `SELECT *` and compute."** False. Network traffic, decoding/GC, and data exposure risks can be huge.

**"GROUP BY always returns few rows."** False. When grouping keys are nearly unique, group count approaches row count.

**"Having an index guarantees the query uses it."** False. Optimizers pick plans from stats/cost, and indexes carry maintenance overhead.

**"ORDER BY is unnecessary because there is a primary key."** False. Output order needs explicit `ORDER BY` whenever callers depend on order.

**"JOIN avoids N+1, so join as many tables as possible."** False. Two 1:N relations multiply rows by the product of cardinalities.

**"`SUM(DISTINCT amount)` fixes all double-counting bugs."** False. It drops distinct rows that happen to share the same amount.

**"`COUNT(*)` after a join is the number of orders."** False. It counts joined rows; define the counting unit explicitly.

**"SQL NULL equals JavaScript null."** Not entirely; SQL uses three-valued logic and specific aggregation semantics.

**"JavaScript `Number` accurately sums SQL `NUMERIC` money."** False. Exact decimal/integer strings and suitable numeric types are needed.

**"Moving SQL to the app preserves results because the math looks identical."** False across collations, timezones, nulls, precision, overflows, float ordering, and error policies.

**"One SELECT and two SELECTs return the same snapshot."** Not by default; depends on transactions/isolation and timing.

**"Streaming cursors are always O(1) memory."** False if computation keeps state across millions of groups or the driver buffers everything.

**"Keyset pagination creates an immutable snapshot."** False. It does not prevent rows from mutating and shifting between pages.

**"Materialized views are always real-time."** False. Specify refresh/freshness semantics and update/reconciliation policies.

**"A cache with TTL is automatically safe across tenants."** False. Keys and authorization must enforce exact scopes.

**"Aggregates in the DB cannot leak private data because they return one number."** False. Small-group aggregates can disclose sensitive details indirectly.

**"Putting DB data into SoA automatically vectorizes and speeds things up."** False. Packing/copying and workload shape matter, and JITs do not guarantee SIMD.

**"Adding more app workers fixes every bottleneck."** False. DB, network, DRAM bandwidth, or schedulers may already be saturated.

**"Optimization only needs one `EXPLAIN` check."** False. Benchmark across workloads and verify correctness, variance, and side effects on other loads.

## 36. Practical Checklist

| Question | What to check |
| --- | --- |
| **Semantics** | Which totals, units, currencies, refunds, nulls, timezones? |
| **Scope** | Are tenant/authorization checks enforced before querying? |
| **Source of truth** | DB table, read model, or external service? |
| **Snapshot** | Which query/transaction/version guarantees consistency? |
| **Predicates** | Do filters push down and leverage indexes sensibly? |
| **Projection** | Minimal columns only, preserving IDs/revisions for mapping? |
| **Joins** | Have cardinalities, 1:N, and fan-outs been accounted for? |
| **Aggregates** | Are counting units, SUM/COUNT/NULL, and numeric types right? |
| **Ordering** | Explicit ORDER BY and tie-breakers where needed? |
| **Pagination** | Keyset/offset, snapshot versions, token scopes clear? |
| **Driver** | How do numeric, bigint, and timestamps decode? |
| **App boundary** | DTO validation, exact money, ownership, error policies? |
| **Streaming** | True driver cursor; backpressure/cancel/cleanup implemented? |
| **Security** | Parameterization, least privilege, tenant isolation, privacy? |
| **DB load** | Query CPU/IO/indexes/locks/pool; impact on OLTP? |
| **App memory** | Returned rows, allocations/GC, group cardinality, peak heap? |
| **Cache/read model** | Freshness, invalidation, idempotency, reconciliation? |
| **Testing** | Golden fixtures, duplicates, NULLs, huge numbers, concurrency? |
| **Benchmarks** | Plans, wire bytes, p95/p99, QPS, end-to-end? |
| **Operations** | Timeouts, resource budgets, rollbacks, and observability? |

## 37. Practice Exercises

### Exercise 1: Decide Where to Compute

A table holds 20 million orders; an API needs only the count of `PAID` orders for one tenant on a given day.

**Task:** propose a query/pipeline and explain why 20 million orders should not be transferred to the app just to count.

**Hint:** DB `WHERE tenant_id/status/time` then `COUNT(*)`. Define day timezone, snapshot, and index conditions.

### Exercise 2: Projection

A table has a large `metadata_json` column, yet an API returns only order ID and status.

**Task:** compare `SELECT *` vs. `SELECT order_id,status` on payload and readability; state which field is still needed for tenant authorization.

**Hint:** filter tenant in the DB, project minimal required data.

### Exercise 3: N+1

A list fetches 500 orders, querying lines individually for each order.

**Task:** count queries if 1 query fetches orders plus 1 query per order; propose a batch query.

**Hint:** 501 queries; use a join or `WHERE order_id = ANY($1::text[])` in bounded batches.

### Exercise 4: Join Fan-Out

An order has 2 lines and 3 payments.

**Task:** if both tables are joined directly, how many joined rows arise and how many times is each line multiplied? Write a fix.

**Hint:** 6 joined rows; each line repeats 3 times. Aggregate each relation separately by order ID, then join summaries.

### Exercise 5: COUNT Semantics

A customer has 3 lines across 2 orders; total quantity is 7.

**Task:** distinguish `COUNT(*)`, `COUNT(DISTINCT order_id)`, and `SUM(quantity)` over joined line rows.

**Hint:** 3, 2, and 7 respectively on the given data.

### Exercise 6: NULL

A table holds values `[10, NULL, 20]`.

**Task:** compare `COUNT(*)`, `COUNT(amount)`, `SUM(amount)`, and `COALESCE(SUM(amount),0)`. What about an empty set?

**Hint:** 3, 2, 30, 30; on an empty set, COUNT=0, SUM=NULL, and COALESCE=0.

### Exercise 7: Money and JSON Numbers

A DB stores exact `numeric` exceeding `Number.MAX_SAFE_INTEGER`.

**Task:** design a conversion path from SQL results to JSON DTOs without precision loss. Why not parse with `Number`?

**Hint:** driver string → decimal validation → `bigint` or decimal library → decimal string DTO.

### Exercise 8: Timestamp Boundaries

An API reports revenue by local calendar day in a timezone with DST.

**Task:** why avoid unchecked `paid_at::date = 'YYYY-MM-DD'` filters? Design UTC `[start,end)` bounds.

**Hint:** convert the local date into two exact instants for that timezone; days in DST zones are not always 24 hours long.

### Exercise 9: Top-K

Find the top 10 highest-revenue customers.

**Task:** write the SQL group/order/limit structure with a tie-breaker. When might rows need to stay in the app?

**Hint:** `GROUP BY customer_id ORDER BY SUM(...) DESC, customer_id ASC LIMIT 10`; if ranking depends on external policy, keep required input rows.

### Exercise 10: Materialized Reports

A report receives 1,000 requests/hour yet only needs accuracy up to the end of the previous hour.

**Task:** propose a materialized/summary table, freshness metadata, and how to prevent double-counting events.

**Hint:** source offsets, `asOf` timestamps, idempotent projectors, reconciliation, and late-event policies.

### Exercise 11: Consistency Across Two Queries

Query A reads orders, Query B reads lines; an order mutates in between.

**Task:** describe a mixed-state scenario and ways to ensure a valid snapshot.

**Hint:** use a single query or a transaction/snapshot at the right isolation level; check DB-specific semantics.

### Exercise 12: Keyset

Orders sort by `paid_at DESC, order_id DESC`. The last key on the page is `(T, O42)`.

**Task:** write the predicate for the next page and explain how row updates can violate snapshot consistency.

**Hint:** PostgreSQL tuple `(paid_at,order_id) < ($T,$O42)` with the same ORDER BY; for consistency, pin a version boundary.

### Exercise 13: Streaming and Group Counts

A stream yields 10 million lines across 8 million distinct customers.

**Task:** why doesn't `AsyncIterable` automatically make app aggregation O(1) memory? Propose alternatives.

**Hint:** per-customer partial map grows up to 8 million entries. Push aggregation to the DB or sort/partition to flush groups.

### Exercise 14: Multi-Tenant Security

An endpoint reads `tenantId` from the query string, runs an unfiltered `SELECT *`, and filters rows in JavaScript.

**Task:** point out two major flaws; design a safer query/authorization path.

**Hint:** query needs bound tenant predicates; caller must be authorized for that tenant.

### Exercise 15: SoA After Querying

A worker receives 100,000 position rows and runs 500 position-update frames.

**Task:** when is packing into SoA worthwhile? Which mappings and ownership rules must hold?

**Hint:** reusing layout across many passes, aligning `id[i]` with columns, updating disjoint chunks, publishing snapshots at barriers.

### Exercise 16: Measuring Break-Even

DB aggregate + decode takes 47 ms. App aggregate via query/fetch/compute takes 88 ms.

**Task:** what is the per-request difference? Why must you still check DB utilization under concurrency?

**Hint:** 41 ms/request in the model; the DB may be a shared bottleneck hurting overall throughput/p99.

### Exercise 17: Verifying Exact Sums

Fixture has C1 with lines `2×100`, `1×300`, `1×200`, and C2 with `3×50`.

**Task:** compute per-customer totals and line counts; write unit tests for the reducer and integration tests for SQL.

**Hint:** C1 = 700, 3 lines; C2 = 150, 1 line. Never confuse summed quantity with line count.

### Exercise 18: Versioned Caching

A cache uses `"revenue:today"` for all users.

**Task:** design a better cache key, freshness policy, and minimum access control.

**Hint:** tenant, time range, currency, report policy version, authorization scope, and snapshot/watermark.

### Exercise 19: Multi-Source Queries

Orders live in PostgreSQL, FX rates in another service, and customer segments come from model V3.

**Task:** design a pipeline and source-version metadata; explain why this cannot be called a single DB transaction.

**Hint:** sync into a versioned read model or orchestrate per-source snapshots/watermarks, publishing a consistency contract.

### Exercise 20: Optimizing Against Goals

Two options:
- A returns reports in 50 ms yet raises DB CPU by 70% at high QPS.
- B returns reports in 65 ms while shifting 60% of work to a read replica/warehouse within acceptable freshness.

**Task:** decide how to evaluate rather than looking only at single-request latency. What else must be measured?

**Hint:** DB contention, QPS, p95/p99 of critical workloads, replication lag, operational cost, and freshness SLOs.

## 38. Takeaways

**The computation boundary between DB and application is a decision about data, correctness, and resource allocation**, not a contest over whether SQL or loops are nicer to write.

Core principles to remember:

1. **Define data meaning first:** monetary units, statuses, timestamps, tenancy, NULLs, and identity determine which computation is right.
2. **Filter and project early when safe:** predicate/projection pushdown usually cuts network and allocations while protecting data scope.
3. **Control cardinality:** 1:N joins multiply rows; COUNT/SUM must target the exact business unit.
4. **Let the DB do what it was built to do well:** join/aggregate/sort/rank near storage when plans and workloads confirm gains.
5. **Keep specialized domain logic in the app:** accept bounded/validated sets, apply contracted pure transforms, and unit-test thoroughly.
6. **Preserve precision:** SQL `numeric` and JavaScript `Number` differ; money needs exact decimal/integer types, and time/collation/NULL semantics must align.
7. **Ensure proper snapshots:** single queries, multi-query transactions, streams, and read models carry different guarantees.
8. **Bound resources:** streaming, batching, caching, indexes, and materialization each carry costs and failure modes.
9. **Never forget security:** tenant filtering/authorization and parameter binding are correctness and security requirements, not optional tweaks.
10. **Measure the full path:** DB CPU/IO, wire bytes, app allocations/GC, p95/p99, concurrency, and freshness reveal the better choice.

In **DATA_ORIENTED_PROGRAMMING**, SQL operators, domain objects, SoA, ECS chunks, batching, and SIMD are merely **tools for representation and processing**. The strongest designs place computation **close to needed data**, move **minimal meaningful payloads**, bound mutable state, preserve identities and invariants, and verify via tests and real-workload benchmarks. That lets you change query plans, languages, or memory layouts without ever compromising the accuracy of published data.
