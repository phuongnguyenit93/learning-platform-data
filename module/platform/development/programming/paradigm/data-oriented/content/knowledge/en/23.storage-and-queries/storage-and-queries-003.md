# Projection, Early Filtering, and Reducing Intermediate Materialization

A query might return only the **top 10 highest-spending customers**, yet force the system to read millions of full records, decode unneeded text fields, allocate multiple temporary arrays, and only then compute sums. A small final output does not mean the **volume of data scanned, transformed, and kept alive** was small. In a large pipeline, costs can hide in **bytes read, bytes transferred, intermediate memory, queue lengths, or allocations**, rather than the addition operation itself.

Three foundational techniques of **Data-Oriented Programming (DOP)** help rethink data flow:

1. **Projection:** keep or read only the columns actually needed for processing and output.
2. **Early filtering / predicate pushdown:** eliminate non-matching records before expensive steps, provided the transformation **preserves semantics**.
3. **Reducing intermediate materialization:** fuse steps that can run sequentially per element/batch, avoiding storing whole arrays, object graphs, or one-off temporary tables.

This topic belongs to the **Storage and Queries** chapter of the **DATA_ORIENTED_PROGRAMMING** module. It connects to data-centric thinking, explicit contracts, bounding mutation, and separating processing from models, while examining **memory layout, locality, ECS, batch processing, and SIMD**. We must distinguish **logical query optimizations** from **how a storage engine actually executes**: listing fewer columns in `SELECT` does not automatically read fewer disk bytes in a row store, and writing a `WHERE` clause does not guarantee it executes before every machine-level step.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Interpret **projection**, **selection**, **aggregation**, **join**, **sort**, and **limit** as data transformations with contracts.
2. Identify the exact fields needed for **filter predicates, calculations, grouping keys, and published results**.
3. Explain **predicate pushdown**, **column pruning**, **late materialization**, and **pipeline fusion**, along with when they help.
4. Distinguish **safe operator reorderings** from changes that break `LEFT JOIN`, `LIMIT`, `HAVING`, window functions, `NULL`, or side effects.
5. Build a TypeScript pipeline with both a multi-array materialized version and a single-pass fused version, verifying equivalent results.
6. Analyze costs using **row counts, selectivity, row width, bytes read, group cardinality, and peak memory** instead of merely counting lines of code.
7. Understand how AoS/SoA, row/column stores, indexes, partition pruning, and batch execution change the impact of projection and filtering.
8. Benchmark **I/O, CPU, allocations, peak memory, end-to-end time, and correctness**, without concluding from a single favorable microbenchmark.

## 2. Running Problem: Total Revenue of Paid Orders

Suppose a system has an `orders` table with millions of orders:

| Field | Meaning | Needed for the illustrative query? |
| --- | --- | --- |
| `order_id` | Stable order ID | Needed at validation/dedup boundary; not needed for already-validated SUM. |
| `tenant_id` | Organization scope allowed to view data | **Needed** for authorization and tenant filtering. |
| `customer_id` | Customer ID | **Needed** for grouping and output. |
| `created_at` | Order creation timestamp | **Needed** for the time condition. |
| `status` | `paid / pending / cancelled` | **Needed** to select paid orders. |
| `amount_cents` | Integer money in smallest unit of defined currency | **Needed** to compute the sum. |
| `memo` | Potentially very long text note | **Not needed**. |
| `shipping_address` | Delivery address | **Not needed**. |
| `metadata_json` | Custom metadata | **Not needed**. |
| `document_blob` | Attached file or content | **Not needed**. |

Business requirement of the example:

> Within a specified tenant, fetch the **5 customers with the largest total `amount_cents`** among orders in status `paid`, created on or after a cutoff date; output ID, order count, and total amount, sorted descending by total amount, then ascending by ID to break ties.

To compare algorithms fairly, we make the rules explicit:

- `status` is a closed set of values; only `paid` counts.
- `amount_cents` is a non-negative integer within the allowed domain, not floating-point money.
- Each order belongs to exactly one tenant and has a unique order ID within the validated scope.
- The date column stores an **instant** with timezone rules; the cutoff uses exact comparison.
- Totals/counts must not overflow the chosen numeric type.
- Results have a **deterministic order** even when two customers tie on total amount.

Any optimization that alters one of these rules is **not equivalent**.

## 3. Operator Model: Filter Rows, Pick Columns, Then Aggregate

In relational algebra, you can picture:

- **Selection** `σ`: keep rows matching the predicate.
- **Projection** `π`: keep needed attributes.
- **Grouping/Aggregation** `γ`: group rows by key and compute sums/counts.
- **Sorting/Top-K**: sort and select results by ordering rules.

~~~text
Orders (N rows, many columns)
    |
    |  σ: tenant, status = paid, created_at >= since
    v
Eligible orders (R rows)
    |
    |  π: customer_id, amount_cents
    v
Narrow rows (R rows, few columns)
    |
    |  γ: GROUP BY customer_id, SUM/COUNT
    v
Customer totals (U groups)
    |
    |  ORDER BY total DESC, id ASC + LIMIT 5
    v
Five results
~~~

`N` is input rows, `R` is rows passing the filter, and `U` is distinct customer keys after filtering. Typically `R ≤ N` and `U ≤ R`. **However, intermediate sets do not necessarily materialize as separate arrays/tables in a good query engine**; the diagram describes *logic*, not yet a physical execution plan.

### SQL Syntax Close to Query Intent

~~~sql
-- PostgreSQL-style illustration; $1 and $2 are
-- bound parameters via the driver, never string-concatenated input.
SELECT customer_id,
       COUNT(*) AS paid_order_count,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2
GROUP BY customer_id
ORDER BY total_cents DESC, customer_id ASC
LIMIT 5;
~~~

Notice `SELECT` needs only three output values; `GROUP BY` and `WHERE` need additional fields for processing. "Projection" does not mean dropping `status`/`created_at` **before** they are used to filter.

## 4. Three Layers to Distinguish When Saying "Filter/Project Early"

| Layer | What can happen | Observable impact |
| --- | --- | --- |
| **Storage scan** | Read only needed columns, skip partitions, leverage metadata or indexes. | Can reduce bytes sent from disk/network to engine. |
| **Query execution** | Filter before join/sort, create narrow tuples only, use vectorized batches. | Can reduce rows/bytes flowing through operators. |
| **Application pipeline** | Fuse predicates into loop, avoid `filter().map()` arrays, allocate only accumulators. | Can reduce allocations, peak memory, and GC. |

For example: suppose the application already loaded an array of full objects into RAM. Changing `orders.map(o => o.memo)` to `orders.map(o => o.amountCents)` **does not reclaim memory held by `memo` inside the source objects**. Yet if the storage engine lets you read only needed columns without loading `memo` in the first place, you can avoid that data along the access path.

**Conclusion:** the strongest optimizations usually live **as close to the data source as possible**, provided results do not change and security/validation are preserved.

## 5. Projection: Carry Only Needed Values

A simple but easily wasteful implementation:

~~~sql
SELECT *
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2;
~~~

If the caller subsequently uses only `customer_id` and `amount_cents` to sum totals, this query may needlessly send `memo`, `shipping_address`, and metadata from database to application.

A clearer version:

~~~sql
SELECT customer_id, amount_cents
FROM orders
WHERE tenant_id = $1
  AND status = 'paid'
  AND created_at >= $2;
~~~

**Potential benefits:**

1. Less data crossing the DB → application connection.
2. Fewer objects/fields to decode/serialize at the application layer.
3. Possibility of covering/index-only access under certain conditions.
4. Clearer visibility into which fields the API actually depends on.
5. Lower risk of accidentally passing unneeded sensitive fields to another service.

**Limitations:** on row-oriented storage, the engine may still read pages holding entire rows to extract a few columns; reduced network bytes do not necessarily mean proportional disk byte savings. For rows with out-of-line values like TOAST/LOB, omitting large fields can sometimes avoid reading out-of-row storage. Verify using execution plans and I/O metrics.

### Projecting the Right Fields *at the Right Time*

Predicates need `tenant_id`, `status`, and `created_at`; aggregation needs `customer_id` and `amount_cents`. When a system keeps predicate fields at the scan source and passes `customer_id/amount_cents` onward only for matching rows, that is **late materialization** of value columns/rows.

Projecting earlier is not always right. Stripping `tenant_id` from a value before tenant enforcement finishes could let the application miss an authorization invariant.

## 6. Early Filtering: Avoid Heavy Work on Non-Matching Rows

Suppose only 8% of orders match the condition. If you first decode all `metadata_json`, construct large objects, or run an expensive transform for 100% of orders before filtering, most of the work is thrown away.

~~~text
Poor pipeline:
  N rows → decode all memo/metadata → create full DTOs
         → filter to R rows → project → SUM

Optimizable pipeline:
  N rows → read predicate columns → filter to R rows
         → read/transform needed columns for R rows → SUM
~~~

**Predicate pushdown** moves filtering closer to the data source to shrink the rows passing through subsequent steps while preserving semantics.

### More Conditions Early Is Not Always Faster

A simple predicate like `status = 'paid'` can be cheap, while a predicate parsing JSON or calling heavy math can be expensive. If two predicates are **pure, independent, and error-safe**, the execution engine can weigh an appropriate order. However, there is no rule that "putting the lowest-selectivity predicate first in SQL guarantees it runs first"; the optimizer chooses the plan.

As data distributions shift, **selectivity** of predicates also changes. Real metrics and plans are needed when deciding indexes, partitions, or read strategies.

## 7. Cost Model in Bytes and Row Counts

Suppose:

- `N = 5,000,000` orders.
- `b_p = 16` bytes/row is the payload of predicate columns needed to decide filtering in a simple model.
- `b_e = 300` bytes/row is the additional payload needed only for elements passing the filter.
- `s = 0.08` is the filter pass rate (8%).

If a pipeline materializes both groups of fields eagerly for every row, payload carried through a step is roughly:

\[
B_{\text{eager}} = N(b_p+b_e)
=5{,}000{,}000(16+300)
=1{,}580{,}000{,}000\ \text{bytes}.
\]

If extra fields can be fetched only for rows passing the filter:

\[
B_{\text{late}} \approx Nb_p+(sN)b_e
=80{,}000{,}000+120{,}000{,}000
=200{,}000{,}000\ \text{bytes}.
\]

This illustrative model shows a potential reduction from roughly **1.58 GB to 200 MB of processed payload**. **These are not PostgreSQL I/O or actual CPU measurements:** page reads, index access, decoding, cache lines, compression, object overhead, vector buffers, and actually needed extra columns still apply. On a row store, scanning can still touch pages containing many other fields.

### Four Quantities to Measure Separately

| Metric | Question |
| --- | --- |
| `Rows examined` | How many rows must the predicate inspect? |
| `Rows emitted` | How many rows continue to the next operator? |
| `Bytes read/transferred` | How many bytes are actually read/transferred at each layer? |
| `Peak materialized bytes` | How much intermediate data stays live simultaneously? |

Two algorithms can both be `O(N)` traversal time yet differ hugely in **constant factors, byte traffic, and allocation rates**.

## 8. "Early Filtering" Must Respect Transformation Order

Some operations **commute** under specific conditions; others **cannot be reordered arbitrarily**.

| Proposed change | When can it be safe? | Risk |
| --- | --- | --- |
| Filter rows before projecting unused fields | Predicate still has required columns, no semantic/side-effect change. | Drops columns needed for validation or conditions. |
| Project before grouping | Keeps grouping keys, aggregate columns, and needed conditions. | Loses keys or values needed for calculation. |
| Filter before `INNER JOIN` | Predicate depends on one side only and moving preserves semantics. | Predicates referencing both sides cannot apply to one side alone. |
| Filter before `LEFT JOIN` | Must handle `ON`, `WHERE`, and unmatched rows properly. | Easily turns outer join into inner-like result. |
| Filter before `GROUP BY` | Condition applies to individual input rows. | Conditions on `SUM/COUNT` belong in `HAVING`, cannot move arbitrarily. |
| `LIMIT` before `WHERE` | Almost never equivalent except under specially proven conditions. | Drops valid matching results. |
| `LIMIT` before `ORDER BY` | Not equivalent to global Top-K. | Picks the wrong K elements. |
| Filter before window function | Only if it does not alter rows in the window/partition being computed. | Alters `ROW_NUMBER` or window totals. |
| Filter based on volatile functions | Never arbitrarily reorder or change call count. | Side effects, randomness, errors, and non-deterministic values. |

An optimizer can apply complex transformations with formal proofs. In application code, **do not manually "push predicates down" just for speed** without demonstrating result equivalence.

## 9. SQL: `WHERE` Differs from `HAVING`

**`WHERE`** filters input rows **before grouping**, whereas **`HAVING`** applies conditions to groups after aggregation.

~~~sql
-- Correct: sums only paid orders.
SELECT customer_id, SUM(amount_cents) AS total_cents
FROM orders
WHERE status = 'paid'
GROUP BY customer_id
HAVING SUM(amount_cents) >= 100000;
~~~

Common mistake:

~~~sql
-- NOT equivalent to HAVING SUM(...) >= 100000.
SELECT customer_id, SUM(amount_cents)
FROM orders
WHERE status = 'paid' AND amount_cents >= 100000
GROUP BY customer_id;
~~~

A customer with 20 orders of 6,000 cents each reaches a total of 120,000 cents. Filtering `amount_cents >= 100000` **before aggregation** discards all 20 orders and loses a valid group.

### Safe Pushdown for Conditions on Grouping Keys

If a query only needs `customer_id = 7` and `customer_id` is the grouping key, `WHERE customer_id = 7` can usually apply before `GROUP BY` while yielding the same sum for that group. However, **conditions on `SUM`, `COUNT`, or percentiles are not row-level predicates**.

**Lesson:** does the predicate target **individual rows** or **grouped results**? Apply it at the right boundary.

## 10. `LEFT JOIN`: Do Not Drop Unmatched Rows

Suppose you want to list **every customer**, along with paid orders if any exist. The following two SQL queries are **not equivalent**:

~~~sql
-- A: keeps every customer even with no paid orders.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
 AND o.status = 'paid';
~~~

~~~sql
-- B: WHERE drops rows without o;
-- customers without paid orders disappear.
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN orders AS o
  ON o.customer_id = c.customer_id
WHERE o.status = 'paid';
~~~

For a customer with no matching order:

- Query A returns a row with `o.order_id = NULL`.
- Query B tests `NULL = 'paid'`, yielding **UNKNOWN**, and `WHERE` drops that row.

If you want to filter the right-side table early while preserving A's semantics, an equivalent form is:

~~~sql
SELECT c.customer_id, o.order_id
FROM customers AS c
LEFT JOIN (
  SELECT order_id, customer_id
  FROM orders
  WHERE status = 'paid'
) AS o
  ON o.customer_id = c.customer_id;
~~~

The engine may inline the subquery and pick its own plan; syntax does not force temporary-table materialization. In multi-tenant systems, tenant conditions must be **bound on both protected sources and joins** per access policy, not just illustrated on status as above.

### Many-to-Many Joins Can Inflate Data

Suppose each order has 10 `order_items` rows. Joining `orders` with `order_items` before computing `SUM(orders.amount_cents)` can **count an order's amount 10 times** if cardinality is not handled properly.

Before optimizing:

1. Identify what one output row of the join represents.
2. Check key constraints and 1:1, 1:N, or N:M cardinality.
3. Choose pre-join or post-join aggregation according to proven semantics.
4. Measure actual rows generated after joining.

**Reducing intermediate data cannot be done by blindly deduplicating rows** when duplicates carry business meaning.

## 11. `LIMIT`, `ORDER BY`, and Top-K

Suppose you need the **5 newest paid orders**:

~~~sql
SELECT order_id, created_at
FROM orders
WHERE status = 'paid'
ORDER BY created_at DESC, order_id ASC
LIMIT 5;
~~~

If you take the 5 newest orders regardless of status first, and only then filter out unpaid ones, only 2–3 rows might remain and **other paid orders are missed**. You cannot move `LIMIT` ahead of `WHERE` arbitrarily.

Similarly, to pick the 5 highest-value orders, you cannot apply **`LIMIT 5` before `ORDER BY amount_cents DESC`**.

### Top-K Does Not Necessarily Require a Full Sort

If you only need the best K out of N items and have a total order (with tie-breaking), you can maintain a **bounded heap of size K** instead of building an N-element array and sorting all of it.

- A full sort typically takes `O(N log N)` comparison time.
- Maintaining a K-heap takes `O(N log K)` and `O(K)` candidate memory, excluding input.
- If the entire set must be output in order, Top-K **cannot replace** a full sort.
- If grouping by customer is needed before Top-K, sums for **all groups** must still be computed or handled via a proven specialized strategy.

Some query engines have a **Top-N sort** operator or use an appropriately ordered index; inspect the physical plan to see which algorithm was chosen.

## 12. `NULL` and Three-Valued Logic

In SQL, `WHERE` is not purely TRUE/FALSE. Comparisons with `NULL` usually yield **UNKNOWN**, and only rows where the predicate evaluates to **TRUE** are kept:

~~~sql
-- Correct: intentionally filters NULL.
SELECT order_id
FROM orders
WHERE shipped_at IS NULL;
~~~

~~~sql
-- Wrong for finding NULL.
SELECT order_id
FROM orders
WHERE shipped_at = NULL;
~~~

When pushing filters into JavaScript/TypeScript code, do not assume `undefined`, `null`, empty string, `0`, and SQL `UNKNOWN` share the same meaning. An SQL predicate may not equal a JS check like `if (value)`.

If data distinguishes `missing/null/default` by contract, adapters must preserve that distinction. **Optimizations must never turn an unknown value into FALSE or 0 when business logic requires otherwise.**

## 13. Reducing Intermediate Arrays via Pipeline Fusion

Suppose data is already in an object array:

~~~typescript
const filtered = orders.filter(isEligible);
const projected = filtered.map(toNarrowRow);
const grouped = aggregate(projected);
const ranked = rank(grouped);
~~~

This code expresses logic clearly, yet can allocate:

- `filtered` holding references to every matching row.
- `projected` holding many new narrow objects.
- An aggregation `Map` and a result array for sorting.

A single loop can fuse the first three steps:

~~~text
for each row:
    if predicate fails: continue
    read customerId and amountCents
    update accumulator for customerId
finally:
    sort/Top-K groups
~~~

**Keep the same operations, reduce intermediate structures.** This can reduce allocations and peak memory, though it is not guaranteed to always be faster: engines/JITs can optimize `filter/map` well, while manual loops can be harder to maintain or hinder vectorization.

DOP thinking does not require writing all code as one `for` loop. The goal is **seeing what data is created, why, and how long it lives**, then optimizing measured bottlenecks.

## 14. TypeScript: Building an Input Contract for Fair Comparison

The TypeScript snippets in Sections 14–18 can be combined into **one file** in order. They demonstrate the same query over an array already loaded into RAM. Their results **do not prove** PostgreSQL reads less disk I/O; storage-layer optimization is a separate step.

~~~typescript
type OrderStatus = "paid" | "pending" | "cancelled";

type Order = Readonly<{
  orderId: string;
  customerId: string;
  status: OrderStatus;
  createdAtMs: number;   // Epoch milliseconds; UTC instant.
  amountCents: number;   // Nonnegative safe integer.
  memo: string;          // Cold field, unused by query.
  metadata: Readonly<{ source: string }>;
}>;

type CustomerSummary = Readonly<{
  customerId: string;
  paidOrderCount: number;
  totalCents: number;
}>;

const SINCE = Date.parse("2026-01-01T00:00:00.000Z");
const TOP_K = 5;

// Contract for the example: array data belongs to one tenant
// already authenticated at the source access layer; the query does
// not accept a tenant parameter over a mixed-tenant array.
~~~

### Validating Input Once at the Boundary

~~~typescript
function validateOrders(orders: readonly Order[]): void {
  const ids = new Set<string>();
  for (const o of orders) {
    if (typeof o.orderId !== "string" ||
        o.orderId.length === 0 || ids.has(o.orderId) ||
        typeof o.customerId !== "string" ||
        o.customerId.length === 0 ||
        (o.status !== "paid" &&
         o.status !== "pending" &&
         o.status !== "cancelled") ||
        !Number.isSafeInteger(o.createdAtMs) ||
        !Number.isSafeInteger(o.amountCents) ||
        o.amountCents < 0 ||
        typeof o.memo !== "string" ||
        typeof o.metadata?.source !== "string") {
      throw new Error("Invalid Order or duplicate ID");
    }
    ids.add(o.orderId);
  }
}

function validateQuery(sinceMs: number, topK: number): void {
  if (!Number.isSafeInteger(sinceMs) ||
      !Number.isSafeInteger(topK) || topK < 0) {
    throw new Error("Invalid query parameters");
  }
}
~~~

Checking uniqueness with a `Set` requires **O(N) extra memory** beyond input in the example. On large workloads, uniqueness can be enforced at the database/ingestion layer and proven via invariants/transactions; do not skip validation and then claim the final pipeline uses O(1) memory. Benchmarks can **validate once before timing both kernels** so boundary costs are not mixed with algorithm costs.

**Security note:** the example assumes the `orders` array contains only one authorized tenant's data. At real database/network layers, bind `tenant_id` and enforce access permissions; never rely on a code comment to guarantee isolation.

## 15. TypeScript: Shared Aggregation and Sorting Utilities

To compare two pipelines fairly, both use **the exact same accumulator update** and **the exact same sorting rules**.

~~~typescript
type MutableTotals = {
  customerId: string;
  paidOrderCount: number;
  totalCents: number;
};

function accumulate(
  totals: Map<string, MutableTotals>,
  customerId: string,
  amountCents: number
): void {
  const current = totals.get(customerId);
  if (current === undefined) {
    totals.set(customerId, {
      customerId,
      paidOrderCount: 1,
      totalCents: amountCents
    });
    return;
  }

  const nextCount = current.paidOrderCount + 1;
  const nextTotal = current.totalCents + amountCents;
  if (!Number.isSafeInteger(nextCount) ||
      !Number.isSafeInteger(nextTotal)) {
    throw new Error("Total or count exceeds safe integer range");
  }
  // Mutable accumulator owned exclusively by the query function.
  current.paidOrderCount = nextCount;
  current.totalCents = nextTotal;
}

function compareIds(a: string, b: string): number {
  // Deterministic rule by JS code unit order.
  return a < b ? -1 : a > b ? 1 : 0;
}

function finishTopK(
  totals: ReadonlyMap<string, MutableTotals>,
  topK: number
): readonly CustomerSummary[] {
  const rows: CustomerSummary[] = [...totals.values()]
    .map(v => ({
      customerId: v.customerId,
      paidOrderCount: v.paidOrderCount,
      totalCents: v.totalCents
    }));

  rows.sort((a, b) =>
    a.totalCents > b.totalCents ? -1 :
    a.totalCents < b.totalCents ? 1 :
    compareIds(a.customerId, b.customerId)
  );
  return rows.slice(0, topK);
}
~~~

`MutableTotals` is an **internal single-owner structure**. Output `CustomerSummary` instances are allocated as new objects, preventing callers from mutating accumulators while queries run. This demonstrates **scoped mutation**, rather than forbidding all mutation.

### Money Rules

`amountCents` avoids binary floating-point money math. However, JavaScript `number` is exact only for integers within the safe-integer range, so the example checks after every addition.

In databases, `SUM(bigint)`, numeric/decimal, and overflow rules depend on the engine. For money or huge totals, use numeric types and converters with proper contracts; never cast to `float32` for speed.

## 16. Readable Version That Materializes Multiple Structures

~~~typescript
function queryMaterialized(
  orders: readonly Order[],
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);

  const filtered = orders.filter(o =>
    o.status === "paid" && o.createdAtMs >= sinceMs
  );

  const projected = filtered.map(o => ({
    customerId: o.customerId,
    amountCents: o.amountCents
  }));

  const totals = new Map<string, MutableTotals>();
  for (const p of projected) {
    accumulate(totals, p.customerId, p.amountCents);
  }
  return finishTopK(totals, topK);
}
~~~

This version is **correct and readable**. We should not call it wrong merely because it uses `filter` and `map`. The key point is being able to count its intermediate memory:

- `filtered` holds `R` references to source objects.
- `projected` holds `R` new narrow objects.
- `totals` holds up to `U` accumulators.
- `finishTopK` allocates an array of `U` records to sort and an output array of at most K items.

When data is in an already-loaded array, **input still takes O(N)**. The intermediate memory of this version alone is `O(R+U)`, excluding input and validation.

## 17. Fused Version: Filtering, Projecting, and Aggregating in One Pass

~~~typescript
function queryFused(
  orders: readonly Order[],
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);

  const totals = new Map<string, MutableTotals>();
  for (const o of orders) {
    if (o.status !== "paid") continue;
    if (o.createdAtMs < sinceMs) continue;

    // Avoids creating filtered[] or projected[].
    accumulate(totals, o.customerId, o.amountCents);
  }
  return finishTopK(totals, topK);
}
~~~

This is **filter + projection + aggregation fusion** in a single pass. No arrays are created for all matching orders; it keeps only the **Map by customer ID** and the result array sized by group count.

### Interpreting Complexity Accurately

Let `N` be order count, `R` be filtered order count, and `U` be distinct filtered customers:

| Property | Materialized | Fused |
| --- | --- | --- |
| Input pass | `O(N)` | `O(N)` |
| Group updates | `O(R)` expected with proper Map | `O(R)` expected |
| Group sort | `O(U log U)` | `O(U log U)` |
| Post-input intermediates | `O(R + U)` | `O(U)` |
| Source data already in RAM | Still `O(N)` | Still `O(N)` |
| Separate ID uniqueness check | `O(N)` Set if run here | Same; account separately |

**`O(U)` is not always small:** if every order belongs to a different customer, `U ≈ R`. The aggregation map can grow nearly as large as the matching row count; partitioned aggregation, spill-to-disk, or grouping on a smaller key space **if contractually permitted** may be needed.

This optimization eliminates **intermediate arrays**, not the memory occupied by `memo` inside source objects. To reduce input memory, change **how data is read from storage** or stream in batches.

## 18. Equivalence Testing and Concrete Sample Results

~~~typescript
const d = (date: string) => Date.parse(date + "T00:00:00.000Z");

const sample: readonly Order[] = [
  { orderId: "o1", customerId: "A", status: "paid",
    createdAtMs: d("2026-11-25"), amountCents: 1200,
    memo: "Long note not used by query",
    metadata: { source: "web" } },
  { orderId: "o2", customerId: "B", status: "paid",
    createdAtMs: d("2026-11-26"), amountCents: 600,
    memo: "", metadata: { source: "mobile" } },
  { orderId: "o3", customerId: "A", status: "pending",
    createdAtMs: d("2026-12-01"), amountCents: 5000,
    memo: "", metadata: { source: "web" } },
  { orderId: "o4", customerId: "A", status: "paid",
    createdAtMs: d("2026-12-02"), amountCents: 300,
    memo: "", metadata: { source: "web" } },
  { orderId: "o5", customerId: "C", status: "cancelled",
    createdAtMs: d("2026-12-02"), amountCents: 9000,
    memo: "", metadata: { source: "web" } },
  { orderId: "o6", customerId: "B", status: "paid",
    createdAtMs: d("2025-12-20"), amountCents: 8000,
    memo: "", metadata: { source: "store" } },
  { orderId: "o7", customerId: "C", status: "paid",
    createdAtMs: d("2026-12-03"), amountCents: 2300,
    memo: "", metadata: { source: "web" } }
];

function assert(condition: boolean, message: string): void {
  if (!condition) throw new Error(message);
}

validateOrders(sample); // Validate before running queries.
const a = queryMaterialized(sample, SINCE, TOP_K);
const b = queryFused(sample, SINCE, TOP_K);

assert(JSON.stringify(a) === JSON.stringify(b),
       "Both queries must produce equivalent results");
assert(JSON.stringify(b.map(x => [x.customerId, x.totalCents]))
       === JSON.stringify([["C", 2300], ["A", 1500], ["B", 600]]),
       "Aggregated result mismatch");

console.log(b);
// C: 1 order, 2300; A: 2 orders, 1500; B: 1 order, 600.
~~~

Do not rely on thread completion order or internal `Map` insertion order to rank top customers. Both functions use a **comparator with a customer ID tie-break**, making output order deterministic.

### Important Test Boundaries

- Empty array, all `pending` orders, or all orders before the cutoff.
- Only one customer; very many customers; `topK=0` and `topK > U`.
- Two customers with equal totals; tie-breaking must match ID order.
- Cutoff exactly equal to `createdAtMs` (because of `>=`).
- Sum exceeding `Number.MAX_SAFE_INTEGER`; both must throw.
- Duplicate order IDs, invalid timestamps, negative `amountCents`; validation must reject at the boundary.
- Multi-tenancy: do not use these illustrative functions if the source mixes tenants without a tenant key/access-control filter.

## 19. Next Step: Stream Instead of Holding the Entire Source

`queryFused` removes intermediate arrays yet still requires `orders` in RAM. For inputs from files/DB/network, replace it with a **validated `AsyncIterable`** or a cursor with backpressure.

~~~typescript
async function queryStream(
  source: AsyncIterable<Order>,
  sinceMs: number,
  topK: number
): Promise<readonly CustomerSummary[]> {
  validateQuery(sinceMs, topK);
  const totals = new Map<string, MutableTotals>();

  for await (const o of source) {
    // Precondition: source already verified schema, tenant, and ID.
    if (o.status !== "paid" || o.createdAtMs < sinceMs) {
      continue;
    }
    accumulate(totals, o.customerId, o.amountCents);
  }
  return finishTopK(totals, topK);
}
~~~

Auxiliary memory after the source becomes **O(U + cursor/decoder buffers)**. Streaming does not automatically mean O(1) memory:

- `totals` can still hold millions of customer IDs.
- A DB driver might **buffer all rows before exposing an iterator** unless true streaming cursors are used.
- A loader might still decode `memo/metadata` before yielding each Order.
- Invalid data may be detected partway after partial aggregation; a **commit/rollback** policy is needed rather than publishing partial results.
- Output backpressure is also needed if emitting incremental results to a slow consumer.

**Note on validation:** `queryStream` does not check for duplicate `orderId`s. In real systems, uniqueness must be guaranteed by an authoritative source or a budgeted deduplication step with clear duplicate handling. Remembering every seen ID in an unbounded stream still takes **O(N)** memory or an external index.

## 20. SoA and Columnar: Load Columns Only When Needed

With AoS layout:

~~~text
[
  {customerId, status, createdAt, amountCents, memo, metadata},
  {customerId, status, createdAt, amountCents, memo, metadata},
  ...
]
~~~

With SoA layout:

~~~text
customerId[]     = ["A", "B", "A", ...]
statusCode[]     = [ 1,   0,   1,  ...]
createdAtMs[]    = [...]
amountCents[]    = [...]
memo[]           = [...]
metadata[]       = [...]
~~~

If only status/date filtering and summing by customer are needed, a columnar system can:

1. Read `statusCode[]` and `createdAtMs[]` to select rows.
2. Load `customerId[]` and `amountCents[]` only for passing rows, if the engine supports late materialization.
3. Skip reading `memo[]` or `metadata[]` for this query.

In RAM, contiguous primitive columns also favor numeric/batch loops. However, **SoA does not guarantee SIMD**, and checking rows across two separate columns still has access cost.

### A Columnar TypeScript Example

~~~typescript
type OrderColumns = Readonly<{
  customerIds: readonly string[];
  statusCodes: Uint8Array;      // 1 = paid
  createdAtMs: Float64Array;
  amountCents: Float64Array;    // Safe integers by contract
}>;

function queryColumnar(
  columns: OrderColumns,
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);
  const n = columns.customerIds.length;
  if (columns.statusCodes.length !== n ||
      columns.createdAtMs.length !== n ||
      columns.amountCents.length !== n) {
    throw new Error("Columns do not have the same row count");
  }

  const totals = new Map<string, MutableTotals>();
  for (let i = 0; i < n; i++) {
    if (columns.statusCodes[i] !== 1) continue;
    if (columns.createdAtMs[i] < sinceMs) continue;
    accumulate(
      totals, columns.customerIds[i], columns.amountCents[i]
    );
  }
  return finishTopK(totals, topK);
}
~~~

**Precondition:** the decoder already verified `customerIds`, valid status codes, `createdAtMs`, and `amountCents`; never pass buffers directly from untrusted sources. Status codes are an **internal encoding**, not an immutable public schema unless specified.

If `statusCodes` contains invalid codes, the loop might silently skip them as non-`paid`; thus **validation must reject unknown codes at ingestion** if the contract requires rejection. Fast filtering does not replace contract validation.

## 21. Selection Vectors, Bitmaps, and Batch Processing

Instead of creating a new object per passing row, a query engine can maintain a **list of selected indexes (selection vector)** or a **bitmap**.

~~~text
statusCodes: [1, 0, 1, 2, 1, 0, 1]
predicate:   [T, F, T, F, T, F, T]
indices:     [0, 2, 4, 6]
~~~

Subsequent operators process only the selected rows. For columnar data, this preserves **row identity** without allocating narrow objects.

| Representation | Benefit | Cost |
| --- | --- | --- |
| `uint32` index array | Visits exact passing rows; good when selective. | Up to ~4 bytes/index, plus buffer/capacity. |
| Bitmap | Yes/no in one bit; easy to combine masks. | When selective, still must scan/extract set bits; bitmap alone carries no result data. |
| Range `[begin,end)` | Good when rows are grouped or predicates select contiguous regions. | Cannot express scattered selections with a single range. |
| Vectorized batch | Cuts per-row operator call overhead, can leverage SIMD. | Tail handling, selection masks, and batch construction costs. |

### Beware of a Very Small `subarray`

If you allocate `Uint32Array(N)` and return `selection.subarray(0, count)` when `count` is small, the returned view **still shares the N-element backing buffer**. Holding a small view can keep a huge array alive. Instead, you can:

- Allocate a right-sized selection vector if retained long-term.
- Use a **fixed-size batch buffer** and process immediately when full.
- Or update accumulators in place when retaining selection indexes is unnecessary.

Poor choices about **buffer lifetime** can keep peak memory high even when few elements match.

## 22. A Fixed-Size Selection Buffer

Illustrates processing in batches, running cheap filters first, then reading values needed for aggregation:

~~~typescript
function queryColumnarBatched(
  columns: OrderColumns,
  sinceMs: number,
  topK: number
): readonly CustomerSummary[] {
  validateQuery(sinceMs, topK);
  const n = columns.customerIds.length;
  if (columns.statusCodes.length !== n ||
      columns.createdAtMs.length !== n ||
      columns.amountCents.length !== n) {
    throw new Error("Columns are out of sync");
  }

  const BATCH = 4096;
  const indices = new Uint32Array(BATCH);
  const totals = new Map<string, MutableTotals>();

  for (let base = 0; base < n; base += BATCH) {
    const end = Math.min(n, base + BATCH);
    let selected = 0;

    for (let i = base; i < end; i++) {
      if (columns.statusCodes[i] === 1 &&
          columns.createdAtMs[i] >= sinceMs) {
        indices[selected++] = i;
      }
    }

    // Use only indexes within the current batch.
    for (let j = 0; j < selected; j++) {
      const i = indices[j];
      accumulate(
        totals, columns.customerIds[i], columns.amountCents[i]
      );
    }
  }
  return finishTopK(totals, topK);
}
~~~

Here `indices` holds only 4096 elements (16,384 payload bytes) and is reused. **Inputs are still already-loaded columns**; using this buffer does not magically create I/O pushdown. Splitting filtering and aggregation into two loops can suit vectorized pipelines, yet may also be **slower than the direct `queryColumnar` loop** when selectivity is low or data is small.

**Specifically:** if `n` can exceed the `uint32` index limit, the selection index representation must be reconsidered. With JavaScript TypedArrays, array indexing and allocation limits are also bounded by runtime and system resources.

## 23. Filter Pushdown in Databases and Columnar Files

Storage engines can cut data read via different techniques:

| Technique | Skipped data | Conditions/limitations |
| --- | --- | --- |
| **Index scan** | Avoids scanning every row the same way. | Suitable index, good selectivity, reasonable random I/O cost. |
| **Partition pruning** | Skips partitions guaranteed not to match predicate. | Predicate compatible with partition key and planner inference. |
| **Column pruning** | Avoids reading unused columns in column stores. | Format/engine actually stores and accesses columns separately. |
| **Row group / file statistics** | Skips blocks whose min/max/bloom filter cannot match. | Reliable, discriminative metadata; coarse stats may not help. |
| **Late materialization** | Reads heavy fields only for rows passing filters. | Engine supports late fetching and stable row mappings. |
| **Covering/index-only access** | Satisfies needed columns from index without visiting heap/data pages. | Index contains required fields and engine visibility conditions hold. |

**Writing `WHERE` does not automatically push predicates down.** Wrapping a partition column in a function, complex casts, or non-sargable conditions can block indexes/pruning. Optimization capability depends on the DBMS, data types, and statistics.

### Time-Based Partition Example

If a table is partitioned monthly on `created_at`, the condition:

~~~sql
WHERE created_at >= TIMESTAMPTZ '2026-11-01T00:00:00Z'
  AND created_at <  TIMESTAMPTZ '2026-12-01T00:00:00Z'
~~~

can likely skip other monthly partitions. By contrast, filtering with `EXTRACT(MONTH FROM created_at) = 11` can make it hard for the planner to infer a contiguous range across years/timezones, and changes meaning when multiple years exist.

**Never assume pruning happens for sure**: inspect `EXPLAIN` or the actual execution plan.

## 24. Indexes, Covering Indexes, and Picking the Right Queries

An index is useful only when it reduces **total work**; indexes also consume RAM/disk and slow down part of updates.

Example in PostgreSQL:

~~~sql
-- Idea: filter tenant and status, then range-scan by date.
CREATE INDEX idx_orders_tenant_status_date
ON orders (tenant_id, status, created_at);
~~~

For a workload known to query only paid orders, you might consider:

~~~sql
-- PostgreSQL-specific: partial index and INCLUDE.
CREATE INDEX idx_orders_paid_date_covering
ON orders (tenant_id, created_at)
INCLUDE (customer_id, amount_cents)
WHERE status = 'paid';
~~~

This is a **candidate to benchmark**, not an unconditional recommendation. Things to check:

1. Do query predicates match the partial index condition?
2. What are the distribution and selectivity of `tenant_id` and `created_at`?
3. What are the index size, write amplification, and maintenance costs?
4. Does the planner pick index/bitmap/seq scan, and why?
5. Are visibility conditions satisfied for index-only scans to avoid heap fetches?
6. Do total `customer_id` groups and aggregation/sort costs still dominate?

**Do not create an index for every condition combination** just to filter early. Excessive indexes inflate memory, disk, and update costs.

## 25. SQL Is Not "Run One Function per Row in Textual Order"

SQL expresses **the desired result**, while the optimizer picks the physical plan. Textual predicate ordering:

~~~sql
WHERE status = 'paid'
  AND created_at >= $2
  AND tenant_id = $1
~~~

is not a guarantee of the order the CPU evaluates them. The planner may use indexes, push filters, hash aggregate, parallel scan, or other structures.

This matters for expressions with errors/side effects: do not rely on writing `condition_a AND expensive_function(...)` to force calling the second function **only after** the first succeeds across every DBMS/plan. If a strict evaluation order or error-handling invariant is required, design expressions and data boundaries so the contract holds unconditionally.

### Query Parameters and Security

User-supplied tenant, cutoff date, and filter values should pass through **prepared statements/bound parameters**. Never concatenate raw strings into SQL to build filter conditions "for speed"; that risks SQL injection and prevents plan reuse.

**Projecting fewer fields does not replace row-level authorization.** An application outputting only `customer_id` and `total_cents` can still leak data if it omits the tenant condition or access policy.

## 26. Reading Physical Plans and Execution Statistics

In PostgreSQL, an observation example:

~~~sql
-- Literal values below are for illustrative measurement only.
EXPLAIN (ANALYZE, BUFFERS)
SELECT customer_id,
       COUNT(*) AS paid_order_count,
       SUM(amount_cents) AS total_cents
FROM orders
WHERE tenant_id = 42
  AND status = 'paid'
  AND created_at >= TIMESTAMPTZ '2026-01-01T00:00:00Z'
GROUP BY customer_id
ORDER BY total_cents DESC, customer_id ASC
LIMIT 5;
~~~

**Warning:** `EXPLAIN ANALYZE` actually executes the query; avoid careless use on operations with side effects or massive workloads. Even for read-only `SELECT` queries like the example, control load and permissions in production.

Observe at minimum:

- **Estimated rows vs. actual rows**: are statistics/selectivity off?
- **Scan type**: seq scan, index scan, bitmap scan, or partition scan?
- **Rows removed by filter** and filter placement in the plan.
- **Buffers/shared reads/hits**: are many pages read from storage?
- **Sort/Aggregate**: group count, memory, and disk spills.
- **Parallel workers** and setup/merge time (if any).
- **Planning/execution time**, not just time in a single node.

Other query engines use different tools/metrics, yet the principle holds: **verify where physical operators reduced data**, instead of reading SQL syntax and assuming pushdown occurred.

## 27. When Is Local Processing in the Application Beneficial?

Not every filter/aggregate must run inside the database. Application workers processing data in RAM or from files make sense when:

- Data is already resident and repeatedly reused by multiple systems.
- Specialized algorithms are needed that the DB does not support efficiently.
- Simulation/batch analytics operate over primitive columns in SoA.
- Complex domain filter logic runs after data has been validated.
- Real-time streaming processing needs local state.

However, when using a database capable of filtering/aggregating at the source, pulling millions of rows to the app just to group them requires proof of benefit: **network I/O, serialization, memory peak, and access control** are all real costs.

### Pragmatic Rule

**Move work to where the data lives** when contracts and execution plans allow. If the DB already has partitions, indexes, and a strong aggregation engine, use SQL to cut returned rows. If data lives in contiguous SoA and updates every frame, an internal kernel loop makes more sense than rebuilding objects to query.

Do not force a single query layer to serve **OLTP, columnar analytics, and ECS simulation** when their requirements differ sharply.

## 28. Intermediate Memory, Cardinality, and Spill Scenarios

Eliminating `filtered/projected` arrays does not remove memory issues if **result group count `U` is huge**.

~~~text
One million rows pass filter
  |
  |  Each row has a distinct customerId
  v
Aggregation Map has nearly one million keys
~~~

For exact group-by, each key needs at least enough state to sum/count and identify itself. A `Map<string,...>` also carries hash table overhead, string references, object metadata, and capacity slack. You cannot claim memory is only `U × (8+4)` bytes.

Options when `U` exceeds budget:

1. **Hash partition** rows by key across regions/files; aggregate each partition, then combine.
2. **External sort** by key; merge/aggregate groups in one pass after sorting.
3. **Spill-to-disk** aggregation tables when exceeding thresholds.
4. Use a database/columnar engine built for large aggregations.
5. If business rules allow, use **approximate counting/sketches** with documented error bounds.

**Never replace exact aggregates with approximations** just to save RAM when financial reporting contracts require exact numbers.

### Common Intermediate Operator State Costs

| Operator | State that may need retention | How to reduce if contract allows |
| --- | --- | --- |
| Filter | Selection vector or current batch | Fusion, bitmaps, pushdown. |
| Projection | New objects/tuples | Column pruning, late materialization, buffer reuse. |
| Group by | Map by key | Partial aggregate, partition/spill. |
| Sort | Full buffer, runs, heap | Index order, Top-K, external sort. |
| Join | Hash table, matched rows | Build-side selection, pushdown, safe join reordering. |
| Distinct | Set of seen values | Partition/spill; approximation if permitted. |
| Window | Per-partition/order state | Sort/stream per partition where appropriate. |
| Encode | Output strings/buffers | Incremental encoding and backpressure. |

## 29. Correctness First, Speed Second: Validation, Side Effects, and Snapshots

A fused pipeline may be shorter, yet still must protect the **data contract**:

### Validation Is Not a Field You Can Arbitrarily Strip

If `orderId` must be unique, duplicate checks can happen in the database or an authoritative ingestion step. Do not remove `orderId` from the pipeline **before** uniqueness has been enforced and assume totals will always stay right.

If `amountCents` must be non-negative and a safe integer, validate at the boundary before aggregating. If an invalid record would be filtered out due to status != paid, policy can choose:

- **Validate all input records** before filtering, to catch bad data regardless of status.
- Or **validate only published/read data** if the source guarantees invariants and the contract permits.

These two policies are not automatically equivalent for observed errors or logs. Specify **when data is considered trusted**.

### Side Effects and Ordering

If a `map` writes audit logs, calls APIs, or mutates state, skipping it for non-matching rows **changes side effects**. Fusion preserves semantics only when processing steps are pure/well-defined and reordering is permitted.

### Consistent Snapshots

If the database is updating concurrently or an ECS world is changing structure, a query reading multiple columns across versions can return wrong results. Transaction/snapshot isolation, double-buffering, or ownership is needed depending on the environment. **Column pruning does not automatically guarantee consistency.**

## 30. ECS, SIMD, and Query Loops

In ECS, a system needing only `Position + Velocity` queries chunks containing exactly those components. This is a form of **filtering by component set** and **component projection** at the data-organization level:

~~~text
World with many components:
  Position, Velocity, Health, Sprite, Inventory, ...
         |
         v
MovementSystem query(Position, Velocity)
         |
         v
Chunk reads/writes only columns needed for integration
~~~

Similar to `SELECT x, vx FROM ... WHERE ...`, yet **ECS queries are not SQL**. They involve lifecycles and structural changes:

- Archetypes select entities holding required components.
- An entity changing component sets may have to move chunks/rows.
- If value predicates like `velocity > 0` remain, the system still filters element by element.
- Contiguous columns favor locality and SIMD when kernels are uniform enough.
- Not every query or compiler automatically emits vector instructions.

**Early filtering in ECS also has costs:** maintaining active lists, tag components, or membership indexes to avoid a branch in a loop can trigger structural changes, copying, fragmentation, and lookup updates. When states flip continuously, mask scanning can beat maintaining separate physical groups.

### SIMD and Batching

A conditional columnar loop:

~~~text
for each batch:
    mask = status == PAID AND createdAt >= since
    selected = apply mask
    aggregate selected amounts by customer
~~~

Comparisons can fit vector/predicated execution, yet grouping by string ID hits non-contiguous hash maps and does not automatically vectorize end-to-end. A pipeline might vectorize filtering/scanning while aggregation uses scalar code or partitioned parallel algorithms.

**Distinguish "data has an SIMD-friendly shape" from "SIMD instructions are proven in machine code."**

## 31. Fair Benchmarks: What to Optimize and Where to Measure

Before changing code, locate the bottleneck:

| Metric | If high or abnormal |
| --- | --- |
| Bytes scanned / rows scanned | Inspect indexes/partitions/column pruning at the source. |
| Rows emitted after filter | Is the predicate selective enough? |
| Bytes transferred DB → app | Is `SELECT *` or fetching too many fields happening? |
| Intermediate allocations | Are multiple `filter/map/sort` materializations happening? |
| Peak heap/RSS | Multiple copies, overlapping batches, or high group cardinality? |
| GC time | Do temporary objects cause high allocation pressure? |
| CPU cycles / branch misses | Expensive filter/decode logic, unpredictable branches? |
| Cache misses / memory bandwidth | Layout, locality, or reading cold columns hurting throughput? |
| Spill bytes/time | Do hash aggregates/sorts exceed memory budgets? |
| p50/p95/p99 latency and throughput | Did optimization help the whole system or only one operator? |
| Validation failures / result mismatches | Did optimization break the contract? |

### Designing a Meaningful Small Benchmark

1. Construct one **validated** dataset covering statuses, date distributions, and customers.
2. Run `queryMaterialized`, `queryFused`, `queryColumnar`, and `queryColumnarBatched` with the same predicates and outputs.
3. Vary `N` across small/medium/large and `s` near 0%, 10%, 50%, 100%.
4. Vary `U` from tiny to medium to near `R` to expose Map/aggregation cost.
5. Include large `memo/metadata` to show **an already-loaded object array still keeps them in RAM** even when queries do not read those fields.
6. Measure time and allocations after runtime-appropriate warm-up across multiple iterations, keeping logging out of hot loops.
7. Measure **peak memory and memory timelines**, not just heap at function exit.
8. Compare values by `customerId`, order counts, totals, and top-K ordering; test tie-breaks and overflows.

**There is no fixed speedup factor.** Fused loops can win on large datasets with low selectivity, while simple array pipelines can be fast/good enough on small sets and easier to maintain.

### SQL Requires Its Own Benchmarks

For databases, replacing `SELECT *` with projections and predicates is not proven by an in-memory TypeScript microbenchmark. Measure **physical plans, I/O, network bytes, aggregation memory, and latency** on representative data and index/partition setups.

## 32. Practice Exercises

### Exercise 1 — Identify Mandatory Fields

Calculate total product quantities by `category_id` for paid orders this month, outputting only category and total.

**Question:** Which fields are minimally required when scanning?

**Guidance:** Fields for access control/tenant conditions, status, timestamp; `category_id` and quantity; plus keys/metadata needed by contract for validation, joins, or dedup. Avoid loading `description`, `image_blob`, or cold fields if skippable at the source.

### Exercise 2 — Calculate Payload Saved

Given `N=2,000,000` records, 20 bytes/row for predicates, 200 bytes/row for post-filter fields, and 5% selectivity. Compute payload for eager and late models.

**Answer:**

\[
B_{\text{eager}}=2{,}000{,}000(20+200)
=440{,}000{,}000\text{ bytes}.
\]

\[
B_{\text{late}}=2{,}000{,}000\times20+
100{,}000\times200
=60{,}000{,}000\text{ bytes}.
\]

Modeled processed payload drops; **do not claim disk/RSS will shrink by that exact byte figure**.

### Exercise 3 — `WHERE` or `HAVING`?

A customer places three paid orders of 40k, 50k, and 60k VND. The system displays customers with total paid ≥ 100k VND.

**Question:** Can we filter individual orders `amount >= 100000` before SUM?

**Answer:** No. The total of 150k qualifies even though no individual order qualifies. Aggregate first, then apply HAVING on the total.

### Exercise 4 — `LEFT JOIN`

`customers` has A and B; `orders` has only one paid order for A. Compare putting `o.status='paid'` in `ON` vs. in `WHERE` after `LEFT JOIN`.

**Answer:** Putting it in `ON` keeps both A and B (B has NULL for o columns). Putting it in `WHERE` drops B because `NULL='paid'` is not TRUE.

### Exercise 5 — Can `LIMIT` Move Before `WHERE`?

A newest-first list has `pending, pending, paid, paid, paid`. You need the 3 newest paid orders.

**Answer:** Applying LIMIT 3 before filtering yields only 1 paid order, missing the other two. Filter before selecting Top-K per contract.

### Exercise 6 — Explaining `O(U)`

A fused pipeline processes `N=1,000,000` orders, each belonging to a distinct customer. Is it still accurate to say aggregation memory is `O(1)` because there is only one loop?

**Answer:** No. `U≈N`, so the Map holds nearly a million accumulators. Account for cardinality and consider partitioning/spilling if budgets are exceeded.

### Exercise 7 — Selection Vectors

Statuses encoded as `[1,0,1,2,0,1]`, where `1` is paid. Ignoring timestamps, write the selected index array and compare `Uint32Array` payload bytes against a raw bitmap.

**Answer:** Indexes `[0,2,5]` take 12 payload bytes as three `uint32`s; a raw bitmap needs 6 bits (at least 1 byte in practice plus container overhead). On large row counts, trade-offs depend on selection density.

### Exercise 8 — Why Projection Alone Is Not Enough

A service reads `SELECT customer_id, amount_cents` from the DB yet previously loaded full rows including BLOBs into an application object cache. Editing `.map` to ignore the BLOB reduces retained RAM?

**Guidance:** Does not free already-loaded data. Fix the read boundary, cache/projection, or blob lifecycle. Measure network, retained cache, and actual plans.

### Exercise 9 — Are SQL Indexes Always Fast?

A filter selects 95% of rows in a small cached table; a suitable index exists. Will index scan definitely beat sequential scan?

**Answer:** No. Reading the index and then visiting many heap pages can cost more than a sequential scan. Planners weigh selectivity, I/O, and CPU; verify via plans rather than forcing indexes blindly.

### Exercise 10 — Fused vs. Materialized

Using `sample` from Section 18, write a third function using `reduce` to aggregate and verify against the expected output. When comparing performance, state what `reduce` might optimize or incur.

**Guidance:** Results must match ID/total/count/tie-break; `reduce` can be concise yet closure callbacks and Maps still carry costs. Do not claim it is faster without measuring.

### Exercise 11 — Security When Filtering by Tenant

An API outputs only `customer_id` and `total_cents`, yet forgets the `tenant_id` condition. The query performs good column pruning; is it safe?

**Answer:** No. Narrow projection does not replace data authorization. Authoritative tenant binding, prepared statements, and proper row-level policies are mandatory.

### Exercise 12 — ECS and Structural Changes

An ECS moves all entities with `isActive=true` into a separate archetype every frame just to avoid an `if` branch in a loop, while many entities toggle active status continuously.

**Guidance:** Measure chunk moves, ID→row updates, and fragmentation; scanning a mask/active list or state column may win over structural moves if contract-compatible.

### Exercise 13 — Deterministic Result Ordering

Two customers A and B tie on total paid amount. Using a comparator that checks only total amount and leaves order to traversal—what can happen?

**Guidance:** Top-K output becomes unstable across layouts, partitions, or execution plans. Add a contract-defined ID tie-breaker.

### Exercise 14 — Peak Memory Analysis

A query materializes `filtered` with 5M references, `projected` with 5M small objects, and a Map of 1M groups, then sorts. Using runtime/profiling tables, identify what consumes the most bytes and plan memory reductions.

**Guidance:** Do not merely count objects; measure actual retained heap, array capacities, Map metadata, string/key sharing, and peak while all are live. Fusion drops arrays yet the Map can remain large.

## 33. Checklist for Designing a Data-Oriented Query Pipeline

1. **Is the output defined?** Row set, sums, sort order, tie-breakers, deduplication, and numeric bounds clear?
2. **Is source access authorized?** Tenant, user scope, and row-level policies enforced at the right boundary?
3. **Which columns are truly needed?** Predicates, joins, group keys, aggregates, output, and validation.
4. **Which columns can be skipped at the source?** Are blobs, long text, metadata, or cold fields loaded unnecessarily?
5. **Which filters are safe to push down?** Do they affect `LEFT JOIN`, `HAVING`, windows, or `LIMIT`?
6. **What are selectivity and width?** Measure `N`, `R`, `U`, and bytes/row—not just final counts.
7. **What is the physical plan?** Have indexes, partition pruning, column scans, spills, and row estimates been inspected?
8. **What intermediates materialize?** Are there `filter/map` arrays, projection objects, or buffers fusible into batches?
9. **Is memory bounded?** Group cardinality, sorting, join state, selection vectors, and output queues bounded?
10. **Do steps have side effects?** Are validation, logging, I/O, or error timings preserved?
11. **Are snapshots/ownership clear?** Do results read consistent data when concurrent writers mutate state?
12. **Does layout fit the workload?** Row/AoS for full-record access, column/SoA/chunks for narrow scans?
13. **Are benchmarks fair?** Same data, predicates, outputs; measure I/O, allocations, peaks, throughput, and latency.
14. **Is there a fallback?** Keep baselines, equivalence tests, and avoid tying public APIs to row indexes or physical layouts.

You cannot conclude a query is optimized merely because it has `WHERE` or omits `SELECT *`. You must prove **data actually flowing through each layer shrank** and **results remain right**.

## 34. Summary

- **Projection** carries only columns needed for predicates, calculations, and results. Largest gains happen when projection occurs near the storage source, not after loading an entire object graph.
- **Early filtering** shrinks rows entering joins, decoding, transforms, or aggregates, yet may only cross operators when equivalence is proven. `LEFT JOIN`, `HAVING`, `LIMIT`, windows, and SQL `NULL` require special care.
- **Reducing intermediate data** via fusion, streaming, and batching curbs temporary arrays, allocation rates, and peak memory; however, hash aggregation state still scales with distinct keys.
- **Physical layout drives many costs:** row stores, column stores, indexes, partitions, SoA, selection vectors, and ECS chunks have distinct strengths. Columnar does not guarantee SIMD; query syntax does not guarantee physical pushdown.
- **Correctness and security precede optimization:** ID contracts, money, tenancy, validation, ordering, snapshots, and side effects must never change arbitrarily.
- **Benchmark the whole path:** inspect rows/bytes per operator, intermediate buffers, spilling, cache/bandwidth, I/O, latency, and outputs. Pretty microbenchmark gains may not improve end-to-end performance.

**Closing question:** For a query returning very few rows while processing millions of records, can you pinpoint **which columns truly must be read, which predicates push down safely, which intermediate structures can be eliminated, how byte/group costs change, and which execution plan proves the benefit**?
