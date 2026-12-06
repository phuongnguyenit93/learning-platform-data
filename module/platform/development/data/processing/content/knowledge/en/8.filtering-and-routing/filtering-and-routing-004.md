# Pushing Filters Early When Results Remain Unchanged

> **Chapter:** Filtering and Routing  
> **Module:** `DATA_PROCESSING` — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation using Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while addressing state, time windows, backpressure, errors, and result verification.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain **early filter pushdown** (*predicate pushdown / filter pushdown*) and its benefits for data volume, CPU, I/O, memory, and throughput.
2. Distinguish **filtering correctly** from **placing the filter in the right position**: the exact same condition can change results if moved across stateful or order-dependent transformations.
3. State the equivalence conditions for moving `filter` past `map`, enrichment, `join`, `groupBy`, `distinct`, `limit`, and time windows.
4. Implement a valid optimization using Java Collections and the Stream API, comparing outputs before and after reordering stages.
5. Distinguish business filtering, invalid-data rejection, and routing; preserve reconciliation contracts, error tracking, and sink behavior.
6. Evaluate pushing conditions down to SQL, file scans, message streams, and distributed processing environments while respecting data semantics.

## 2. Why Filter as Early as Possible?

Suppose a pipeline receives one million order events. Only 15% of the events have status `PAID`; each record then requires looking up customer information from an external data source before computing paid revenue.

If processed in this order:

```text
Read 1,000,000 → Enrich 1,000,000 → Filter PAID 150,000 → Aggregate
```

most enrichment calls are unnecessary for the revenue result. If status is already normalized and the condition does not depend on enriched data, it can be reordered to:

```text
Read 1,000,000 → Filter PAID 150,000 → Enrich 150,000 → Aggregate
```

We reduced the number of records passing through the expensive stage while still computing revenue from the exact same `PAID` events as before.

```mermaid
flowchart TB
    subgraph Before["Before optimization"]
      A[(Source)] --> B["Enrich all"]
      B --> C["Filter PAID"]
      C --> D["Aggregate"]
      D --> E[(Sink)]
    end
    subgraph After["After pushing filter early"]
      F[(Source)] --> G["Filter PAID"]
      G --> H["Enrich needed records"]
      H --> I["Aggregate"]
      I --> J[(Sink)]
    end
```

The technique of placing a filter earlier in the execution plan, **provided it preserves results per contract**, is called *filter pushdown*. When the condition is executed directly by the storage engine or source reader, it is often specifically called *predicate pushdown* into the source.

**There is no rule that "every filter must run first".** Before relocating it, check which fields the condition depends on, what the bypassed stages produce, and whether consumers need the filtered-out records for auditing, error reporting, or state updates.

## 3. Defining "Without Changing Results"

Given a pipeline `P` and its optimized version `P'`, we must define what the observable output is. A minimal definition:

> Given the same input dataset, data contract, and execution context, the business results from `P` and `P'` must be equivalent under the defined comparison rules.

When output is a collection of records, you usually need to verify **values, counts, and keys** completely. If output is ordered, ordering is part of the contract; if it is a keyed summary table, row order may not matter, though every total must match.

In real systems, the contract may also cover **error/quarantine records, sink write counts, audit trails, event ordering, and emission timing**. Two plans can yield the same final total revenue while producing different error-record counts; in that case, overall business behavior is not equivalent if operators need to handle all invalid source records.

Specifically, filter pushdown is only safe when the following unintended changes are ruled out or permitted by contract:

- **Side effects:** a stage sends emails, writes audit logs, makes mutating API calls, or updates external state.
- **Exceptions:** a stage might fail on a record that would later be filtered out; pushing the filter earlier makes that error vanish.
- **Non-determinism:** using `now()`, random numbers, mutable state, or reference data that can change between calls.
- **Ordering:** `limit`, picking the first record, sorting, or order-sensitive deduplication can produce different results.
- **Windows and state:** a filtered-out record might have affected watermarks, counters, joins, groups, or the state of other records.

For clarity, initial examples assume transformation functions are **pure, deterministic, and non-throwing across the valid input domain**; counterexamples follow afterwards.

## 4. Basic Law: When Can `filter` and `map` Swap Places?

Let `R` be a record source, `f` a function transforming one record into one record, and `p` a filter predicate. If `f` is pure, deterministic, and well-defined on all records to be processed, then:

\[
\operatorname{filter}_{p}(\operatorname{map}_{f}(R))
=\operatorname{map}_{f}\bigl(\operatorname{filter}_{p\circ f}(R)\bigr)
\]

This means a condition applied **after** `map` can be rewritten as `p(f(x))` and applied **before** `map`. However, moving `p` verbatim onto the input data without accounting for `f` easily breaks logic because fields or meanings have changed.

### Simple Case: Filtering Only on Preserved Attributes

The source has `order.status`, and `enrich(order)` only adds `customerTier` while **preserving status**. When the condition is simply `status == PAID`, these two plans yield equivalent result lists:

```java
// Old plan: enrich then filter.
var oldResult = orders.stream()
    .map(order -> enrich(order, customerTiers))
    .filter(row -> row.status() == Status.PAID)
    .toList();

// New plan: filter directly on the original status field.
var newResult = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> enrich(order, customerTiers))
    .toList();
```

A sufficient condition is easy to spot: `filter` depends only on fields preserved untouched across the transform, and the transform is **one-to-one**, stateless, and free of side effects or errors that must be preserved for excluded records.

### When the Condition Depends on the Output of `map`

Suppose `map` normalizes `" paid "` into `"PAID"`:

```java
String normalizeStatus(String value) {
    return value.strip().toUpperCase(Locale.ROOT);
}
```

The plan `map(normalizeStatus) → filter(status == "PAID")` is **not** equivalent to moving `filter(rawStatus == "PAID")` verbatim earlier. The string `" paid "` would be wrongly excluded. To push early, you must **rewrite the predicate** as `normalizeStatus(rawStatus).equals("PAID")` or keep normalization before filtering.

If `map` derives a new value from multiple fields, such as `total = unitPrice * quantity`, the condition `total > 100` must also be expressed accurately over the source fields; you cannot arbitrarily replace it with `unitPrice > 100`.

### If `map` Can Throw Errors

Suppose previously every row had to be parsed and checked for errors:

```text
source → parse & validate → filter(PAID) → sink
```

If you move a filter operating directly on raw status strings ahead of parsing, a `PENDING` record with a malformed amount could vanish from the error report. Total `PAID` revenue might stay identical, yet the source quality-monitoring contract has changed. Usually you should **keep validation upfront**, or clearly separate minimal structural checks from checks applied only to in-scope business records.

## 5. Complete Java 17 Example: Pushing Filter Before Enrichment

The following example illustrates a safe case. `Order` has already been validated and normalized on entry; `status` is an enum, so it does not depend on source casing. `enrich` is deterministic, one-to-one, looks up from a logically immutable `Map`, and always returns a result. Results must preserve source encounter order.

```java
import java.math.BigDecimal;
import java.util.List;
import java.util.Map;

public class EarlyFilterExample {
    enum Status { PAID, PENDING, FAILED }

    record Order(
        String orderId,
        String customerId,
        Status status,
        BigDecimal amountVnd
    ) {}

    record EnrichedOrder(
        String orderId,
        String customerId,
        Status status,
        BigDecimal amountVnd,
        String tier
    ) {}

    static EnrichedOrder enrich(
            Order order, Map<String, String> customerTiers) {
        // No external writes, does not alter order.status().
        return new EnrichedOrder(
            order.orderId(),
            order.customerId(),
            order.status(),
            order.amountVnd(),
            customerTiers.getOrDefault(order.customerId(), "UNKNOWN")
        );
    }

    static BigDecimal paidTotal(List<EnrichedOrder> rows) {
        return rows.stream()
            .map(EnrichedOrder::amountVnd)
            .reduce(BigDecimal.ZERO, BigDecimal::add);
    }

    public static void main(String[] args) {
        List<Order> orders = List.of(
            new Order("o-01", "c-01", Status.PAID,
                new BigDecimal("120000")),
            new Order("o-02", "c-02", Status.PENDING,
                new BigDecimal("50000")),
            new Order("o-03", "c-01", Status.PAID,
                new BigDecimal("30000"))
        );
        Map<String, String> tiers = Map.of(
            "c-01", "GOLD", "c-02", "SILVER"
        );

        List<EnrichedOrder> before = orders.stream()
            .map(order -> enrich(order, tiers))
            .filter(row -> row.status() == Status.PAID)
            .toList();

        List<EnrichedOrder> after = orders.stream()
            .filter(order -> order.status() == Status.PAID)
            .map(order -> enrich(order, tiers))
            .toList();

        if (!before.equals(after)) {
            throw new AssertionError("PUSHDOWN_CHANGED_RESULT");
        }
        System.out.println("Equal results: " + before.equals(after));
        System.out.println("Accepted rows: " + after.size());
        System.out.println("Paid total VND: " + paidTotal(after));
    }
}
```

Output:

```text
Equal results: true
Accepted rows: 2
Paid total VND: 150000
```

In this example, the old plan invokes `enrich` three times whereas the new plan invokes it only twice. If `enrich` is an expensive calculation or external lookup, savings can be substantial. However, this example **does not** prove every real-world enrichment is safe to move past: an HTTP call can fail, vary over time, or cause side effects, so its contract must be verified separately.

### Splitting Pushable Predicates from Post-Transform Predicates

A condition can have two parts:

```text
status == PAID && customerTier == GOLD
```

If `status` exists at the source while `customerTier` only appears after enrichment, you can write:

```java
var goldPaid = orders.stream()
    .filter(order -> order.status() == Status.PAID)
    .map(order -> enrich(order, tiers))
    .filter(row -> row.tier().equals("GOLD"))
    .toList();
```

With standard boolean logic and pure functions, this pushes **part of the condition** earlier. Do not push `tier == GOLD` into the source when the source lacks `tier` or when tier depends on join timing.

## 6. Which Transformations Allow Filter Pushdown?

| Stage to Bypass | When Can a Condition Be Pushed? | Cases Requiring Caution |
|---|---|---|
| One-to-one `map` | Predicate uses only preserved fields or is accurately rewritten through `map`; function is pure | Type conversion, unit conversion, rounding, status normalization; exceptions and side effects |
| `flatMap` | An input-record condition is **equivalent** to keeping/dropping all outputs generated from that record | Post-`flatMap` predicate selects individual output items; one input has both kept and dropped outputs |
| Another `filter` | Two pure, independent conditions can be reordered to reduce cost | Conditions with exceptions, mutation, clock, random, or order-sensitive observation |
| `sorted` | Element filtering is position-independent; preserves same comparator and encounter order when meaningful | Rank-based sorting over the whole set; accompanied by `limit` or top-N |
| Whole-value `distinct` | Pure predicate on record value, consistent equality semantics | "Keep first event per key", time-based dedup, or when multiplicity matters |
| `inner join` | Predicate depends only on one side's fields and is pushed to that side | Join depends on state/filter validity, null logic, join with side effects |
| `left/right/full outer join` | Specific rules depending on preserved side and `ON`/`WHERE` placement | Filtering the non-preserved side can alter `NULL`-padded rows |
| `groupBy` and aggregates | Predicate depends only on preserved **grouping keys** with no cross-group side effects | Filtering on `SUM`, `COUNT`, `AVG`, `HAVING`, or per-record details |
| `limit`, `skip`, top-N | Only with extra conditions proving the selected set is unaffected | Almost all filtering before/after row limits yields different results |
| Window/stateful stage | Only when dropping inputs does not affect state, watermarks, or calculations for kept records | `COUNT`, `ROW_NUMBER`, rolling averages, event-time windows, and late data |

This table states practical rules; it does not replace proving equivalence for a specific contract. In particular, "`distinct` is permitted" applies to deduplication **by whole-element equality**, not automatically to stateful deduplication picking one representative per business key.

## 7. Pushing Filters Through Joins: Inner Join vs. Outer Join

For an **inner join**, if predicate `p(R)` depends only on left-side columns, a fundamental law is:

\[
\sigma_{p(R)}(R \bowtie S)
= (\sigma_{p(R)}R) \bowtie S
\]

Similarly, conditions depending only on the right side can be pushed into the right side. This is one of the most common optimizations because it reduces the rows entering the join and data shuffled in distributed systems.

Example:

```sql
-- Old logic: join first, then keep only PAID orders.
SELECT o.order_id, c.segment
FROM orders AS o
INNER JOIN customers AS c ON c.id = o.customer_id
WHERE o.status = 'PAID';

-- Push condition using only orders columns into orders before joining.
SELECT o.order_id, c.segment
FROM (
    SELECT order_id, customer_id
    FROM orders
    WHERE status = 'PAID'
) AS o
INNER JOIN customers AS c ON c.id = o.customer_id;
```

Both queries return equivalent rows under the same snapshot and condition semantics; a SQL optimizer may perform this pushdown automatically without writing a subquery. To see the actual plan, inspect the database's `EXPLAIN`/query plan.

### The `LEFT JOIN` Trap: `WHERE` and `ON` Differ

Suppose `orders` has order `o-1` with `customer_id = c-404`, missing from `customers`.

```sql
-- A: filter in WHERE; drops unmatched rows because region is NULL.
SELECT o.order_id, c.region
FROM orders AS o
LEFT JOIN customers AS c ON c.id = o.customer_id
WHERE c.region = 'HN';

-- B: filter customers before/in ON;
-- still retains o-1 with c.region = NULL.
SELECT o.order_id, c.region
FROM orders AS o
LEFT JOIN customers AS c
  ON c.id = o.customer_id AND c.region = 'HN';
```

For orders without a matching customer, **A omits `o-1`**, whereas **B outputs `o-1` with `NULL`**. Moving `c.region = 'HN'` from `WHERE` down to the right side of `LEFT JOIN` and dropping the `WHERE` clause **changes the result**.

Conversely, when `p` depends only on columns of the **preserved left side** and nothing else is affected, those orders can be filtered before `LEFT JOIN`. For `RIGHT JOIN`, the two sides swap roles; `FULL OUTER JOIN` requires analyzing both sides separately.

### `NULL` and Comparisons

In SQL, `NULL` participates in three-valued logic; `NULL = 'HN'` is `UNKNOWN`, and the row does not pass `WHERE`. In Java, `row.region().equals("HN")` throws an exception if region is `null`; use `"HN".equals(row.region())` when the rule is to keep exact matches. Do not equate Java and SQL null semantics without stating them explicitly.

## 8. Do Not Arbitrarily Push Aggregate Conditions Down to Individual Rows

Suppose two events share the same customer:

| customerId | amount |
|---|---:|
| c-01 | 120 |
| c-01 | 90 |

The requirement is **keep customers whose total revenue is at least 200**. Grouping first and filtering on the sum keeps `c-01` because `120 + 90 = 210`.

```text
groupBy(customer) → sum(amount) → filter(total >= 200)
```

Pushing `amount >= 200` before `groupBy` drops both rows, and customer `c-01` disappears. That is **a different condition**, not equivalent to `total >= 200`.

In SQL, `WHERE` filters rows before aggregation; `HAVING` filters groups after aggregation:

```sql
-- Keep customers with total >= 200.
SELECT customer_id, SUM(amount) AS total
FROM payments
GROUP BY customer_id
HAVING SUM(amount) >= 200;

-- NOT equivalent: sums only transactions >= 200.
SELECT customer_id, SUM(amount) AS total
FROM payments
WHERE amount >= 200
GROUP BY customer_id;
```

**Rule-bound safe exception:** if after `groupBy(customerId)` you only keep the group `customerId = 'c-01'`, you can filter on that grouping key **before** `groupBy`, because other customers' records do not contribute to `c-01`'s total. The condition must depend only on **preserved grouping keys**; verify carefully that no aggregate relies on external groups or other effects.

In Java:

```java
// Filter on grouping key before aggregating.
Map<String, BigDecimal> totals = payments.stream()
    .filter(p -> p.customerId().equals("c-01"))
    .collect(Collectors.groupingBy(
        Payment::customerId,
        Collectors.reducing(
            BigDecimal.ZERO, Payment::amount, BigDecimal::add
        )
    ));
```

This snippet assumes `record Payment(String customerId, BigDecimal amount)` along with `import java.util.stream.Collectors;` and `import java.util.Map;`. It demonstrates **selecting groups by key**, not filtering by total.

## 9. `limit`, First-Element Selection, and Keyed Deduplication

### `limit` Makes Filter Pushdown Non-Obvious

Given an event list in order `[PENDING, PAID]`:

```java
List<Status> input = List.of(Status.PENDING, Status.PAID);

var a = input.stream()
    .limit(1)
    .filter(s -> s == Status.PAID)
    .toList(); // []

var b = input.stream()
    .filter(s -> s == Status.PAID)
    .limit(1)
    .toList(); // [PAID]
```

`limit(1)` takes the **first source record**, whereas `filter(PAID).limit(1)` takes the **first PAID record**. Their meanings differ. `skip`, finding the first element, top-N, and pagination operations are similarly order-sensitive.

### `distinct` Differs from "Keep First Event per Key"

`Stream.distinct()` uses equality over the **entire element**. If merely dropping completely identical records, value-based filters can swap before/after `distinct` under purity assumptions. However, business rules often ask to "keep only the first event for each `orderId`":

```text
Source in order:
orderId=o-1, status=PENDING
orderId=o-1, status=PAID
```

If you **dedup by `orderId` first**, the system keeps `PENDING` and `filter(PAID)` drops it; zero records remain. If you **`filter(PAID)` first**, the `PENDING` record is dropped and dedup keeps the `PAID` record. The result changes completely.

In streaming, "first record" also depends on per-partition ordering, event time, ingestion time, and TTL policies. When order statuses update, keeping the latest version by version/event-time is yet another problem. Never push filters past stateful deduplication without clearly specifying how the **key's representative** is chosen.

## 10. Time Windows and State in Streaming

For continuous event streams, early filtering can cut state size, network traffic, join cost, or aggregation load; however, it can alter computations that depend on the dropped records.

Example: alert when the **error event rate in a 5-minute window** exceeds 10%. Filtering out non-error events before computing the rate corrupts the denominator. Likewise, computing a rolling average, window rank, or `ROW_NUMBER()` and then filtering differs from filtering before windowing.

```mermaid
flowchart LR
    S[(Event stream)] --> V[Validate]
    V --> W["5-min window: count total & errors"]
    W --> T["Compute errorRate"]
    T --> A{"errorRate > 10%?"}
    A -->|Yes| O[(Alert sink)]
    A -->|No| N[No alert emitted]
    V -->|Invalid| E[(Data error sink)]
```

Never replace this diagram with `filter(event.isError) → window → errorRate` if `window` would no longer know total event count.

### When Can Filters Push Past Windows?

If windows are computed **independently per `customerId`** and you only care about a subset of customers whose keys are known at the source, filtering out unneeded partition keys **can** be safe: events for dropped customers do not affect aggregations for kept customers. Prerequisites are no global computations, cross-key joins, skew-detection thresholds, or impacted watermarks/state distribution.

### Event Time, Watermarks, and Late Events

In streaming engines, some **watermark** or time-progress mechanisms derive from the active input stream. Moving a filter ahead of time-progress tracking drops records that would otherwise advance time information, shifting when windows close, late-event counts, or emission timing. Exact mechanics depend on the engine.

Beyond final output, verify:

- Are windows assigned by **event time** or processing time; what timezone defines dates?
- Late-data acceptance policy and how previously emitted window results are corrected.
- State TTL/checkpointing and replay behavior after failures.
- Whether filtering drops events meant to adjust, delete, or retract prior computed results.

In streaming, verifying `p(event)` is "correct" is not enough; examine impacts on state and time.

## 11. Pushing Filters All the Way to the Source (Source Pushdown)

Once you have proven filtering on source fields is valid, check whether the storage system can execute it for you.

| Source | How Conditions Are Pushed | What Must Be Verified |
|---|---|---|
| Relational database | SQL `WHERE`, index/partition pruning | Collation, `NULL`, data types, snapshot, query plan |
| Parquet/ORC files | Predicate pushdown and row-group/column statistics | Statistics, column types, partition layout, actual reader filtering support |
| Date-partitioned folders | List/read only needed partitions | Timezone rules, late partitions, missing metadata |
| Query-capable APIs | Query params/remote filters | Comparisons, pagination, snapshot consistency, actual API-enforced conditions |
| Message brokers | Some support server-side filtering; often must filter after polling | Message/offset semantics, ordering, and checkpointing |

JDBC example:

```java
String sql = """
    SELECT order_id, customer_id, amount_vnd
    FROM orders
    WHERE status = ?
    """;
try (var stmt = connection.prepareStatement(sql)) {
    stmt.setString(1, "PAID");
    try (var rs = stmt.executeQuery()) {
        while (rs.next()) {
            // Process only rows returned by the query.
        }
    }
}
```

SQL gives the database **an opportunity** to reduce rows sent over the network. Whether the database actually scans less data depends on indexes, partitions, and execution plans; check `EXPLAIN`/execution plans instead of assuming every `WHERE` is fast.

### Source Condition Must Match Pipeline Condition Meaning

Suppose in the legacy Java pipeline:

```java
rawStatus.strip().toUpperCase(Locale.ROOT).equals("PAID")
```

then `WHERE status = 'PAID'` might **not** match `" paid "` or `"Paid"`, depending on database storage and collation. If normalizing at the source via equivalent SQL functions, check Unicode handling, locale, `NULL`, and index impact. Storing an already-normalized status column upfront is preferable when the system contract permits.

For time, `occurred_at >= '2026-11-28'` requires verifying column type, timezone, and exact open/closed bounds. Pruning partitions by **UTC** date can miss events belonging to a **Vietnam** date unless the read range is widened appropriately.

## 12. Benefits and Costs: Measure by Selectivity, Not Intuition

Let:

- `N`: number of source records.
- `s`: fraction of records passing the filter, with `0 ≤ s ≤ 1`.
- `C`: average processing cost of the heavy stage bypassed by the filter.
- `F`: average cost of evaluating the predicate per record.

In a simple model, the heavy stage's cost changes from roughly `N × C` to `s × N × C`; potential savings are roughly:

\[
\Delta \approx (1-s)\,N\,C
\]

while factoring in predicate evaluation cost, memory access, index changes, and other overhead. If `s` is near 1 or `C` is tiny, moving the filter may yield negligible gain; if `s` is low and `C` is high, benefits are usually clearer.

**Example:** with `N = 1,000,000`, `s = 0.15`, and an enrichment step costing 2 ms *executed sequentially* per record, enrichment time alone drops from roughly 2,000 seconds to 300 seconds — saving approximately 1,700 seconds in an idealized model. This merely illustrates multiplying average costs, not real-world runtime prediction: real systems have caches, parallelism, network throttling, and multiple bottlenecks.

In real runs, measure:

| Metric | What You Want to Know |
|---|---|
| `records_in` and `records_out` of filter | Actual selectivity and variation over time |
| Number of enrich/join/lookup calls | Did the expensive stage actually receive fewer records? |
| Bytes scanned/read/networked | Did source predicate pushdown truly cut I/O? |
| CPU time, allocations, GC | Reduction in transformations and intermediate objects |
| Stage latency, throughput, queue lag | Did flow speed up or just shift the bottleneck? |
| Error, retry, DLQ counts | Did data quality or operations accidentally change? |
| Output counts, checksums/totals | Do business results match the baseline? |

In distributed processing, filtering before a large `shuffle` or join can significantly cut network traffic. Even so, uneven key distribution can still cause `skew`, and filtering can shift load balance across workers; measure per partition.

## 13. Business Filtering, Validation, and Routing Must Have Clear Boundaries

A pipeline often routes records to multiple destinations:

```mermaid
flowchart TD
    S[(Source)] --> V{"Valid schema and contract?"}
    V -->|No| Q[(Quarantine / error sink)]
    V -->|Yes| N[Normalize]
    N --> B{"Business classification"}
    B -->|PAID| P["Aggregate revenue"]
    B -->|PENDING| W[(Pending monitor sink)]
    B -->|FAILED| F[(Failed tx sink)]
    P --> R[(Report sink)]
```

In this case, pushing `filter(PAID)` right before validation prevents malformed `PENDING` or `FAILED` records from ever being detected, while also dropping the other business sinks. Optimizing **only the revenue branch** after source validation and routing lets you filter early inside that branch without affecting other branches.

Distinguish:

- **Validation:** does the record meet the source contract? Invalid records go to the error/investigation path.
- **Filtering:** does a valid record belong to the subset needed for a specific output?
- **Routing:** which branch(es), single or multiple sinks, should receive a valid record, and by what rules?

If an event must go to both an audit sink and revenue aggregation, preserve delivery to the audit sink; optimizing within the revenue branch must not cut off the audit branch. When a pipeline fans out to multiple targets, equivalence must be verified across **all contract-required outputs**.

## 14. Batch, Streaming, Distributed Processing, and Replay Consistency

| Environment | Common Benefits | Conditions to Preserve |
|---|---|---|
| **Batch** | Fewer rows through heavy parsing/enrichment/joins; read fewer partitions | Snapshots, error records, re-run scope, reconciliation capability |
| **Streaming** | Less traffic through stateful operators and sinks | Ordering, windows, watermarks, replays, adjustment records, checkpoints |
| **Distributed** | Less shuffle and fewer rows sent to tasks | Key semantics, skew, per-partition data, and merged totals |

In batch, compare outputs from old and new plans on the same data snapshot before switching over. In streaming, add scenarios for late events, out-of-order arrivals, re-consuming from the same offset, and checkpointed state. An optimization working on a finite dataset does not automatically prove safe on an unbounded stream.

**Idempotency:** filter pushdown does not replace deduplication keys or transactional strategies. If a sink already wrote data before checkpointing and the job re-reads, results can still be double-counted. Evaluate "append", "upsert", and "incremental update" semantics alongside progress commit timing under the source–sink contract.

**Backpressure:** if a filter sits ahead of a heavy stage and has low selectivity, effective throughput can rise. Yet if the filter sits after an unbounded buffer or the error sink is stalled, data can still accumulate. Bound queues, batches, and task concurrency, and monitor input/output rates at each boundary.

## 15. Procedure for Proving a Filter Pushdown Is Safe

When reordering stages, use a short, evidence-backed checklist:

1. **Write down the current predicate.** Which fields does it read? Are they raw or normalized? Does it use clocks, state, or reference data?
2. **Identify the stage to bypass.** Is it a one-to-one `map`, inner join, aggregate, window, dedup, or top-N? Does it have errors, side effects, or ordering changes?
3. **Prove equivalence or rewrite the predicate.** If depending only on preserved fields, moving directly may be valid. If fields were transformed, rewrite accurately to match old semantics. If you cannot prove equivalence, leave the filter in place.
4. **Define observation boundaries.** Compare business outputs, error rows, routing branches, and required sinks.
5. **Verify boundary cases.** Include `NULL`, unnormalized strings, unmatched join keys, duplicate events, late events, `limit`/top-N, windows, and invalid records.
6. **Measure before and after.** Selectivity, lookup counts, bytes scanned/shuffled, latency, heap, errors, and total outputs. Without meaningful gains, avoid adding complexity.
7. **Document assumptions.** E.g., `enrich` is pure, preserves `status`, reference snapshot is immutable, and results retain encounter order.

Assumptions belong in design docs or tests so future maintainers know why the optimization holds or when changes make it unsafe.

## 16. Verification Scenarios and Counterexamples

| Case | How Was Order Changed? | Expected Result |
|---|---|---|
| `filter(PAID)` past pure `enrich` preserving `status` | Enrich → filter becomes filter → enrich | **Equivalent** on business data |
| Filter `PAID` past normalization `" paid "` → `PAID` | Keep raw `"PAID"` comparison unchanged | **Not equivalent** |
| Filter by `customerId` past `groupBy(customerId)` | Select group before aggregating | **Equivalent** when groups are independent |
| `HAVING SUM(amount) >= 200` to `WHERE amount >= 200` | Turn group filter into row filter | **Not equivalent** |
| `LEFT JOIN` then `WHERE right.region='HN'` moved to `ON` | Retains unmatched left rows | **Not equivalent** |
| `limit(1) → filter(PAID)` to `filter(PAID) → limit(1)` | Changes element selection | **Not equivalent** |
| Dedup "keep first event per orderId" | Filter before/after dedup | **May differ** if status changes across events |
| Window error-rate calculation then alert filter | Filter only error events before computing rate | **Not equivalent** because denominator shrinks |
| Filter entire independent partition key | Process only needed keys | **May be equivalent** without cross-key/time dependencies |
| Filter early before validation | Drop error records outside report scope | **Changes error behavior** if contract requires checking every record |

To verify systematically, build two pipeline versions over the same fixed dataset; compare **values and counts** (and order if required), then compare error/routing sinks too. For aggregated outputs, compare by keys and exact numeric types like `BigDecimal`, not merely a few console lines. Use small counterexamples like those above to demonstrate disallowed pushdowns.

## 17. Practice Exercises

**Exercise 1 — Analyze `map`.** Source has `rawStatus = " paid "`, `amountText = "1.234,50"`. Design two stages for normalizing `status`, parsing `amount`, and a filter accepting only `PAID`. Under what conditions can you move the filter before parsing `amount`? If every record must have its amount validated, would doing so change the error report?

**Exercise 2 — Choose join pushdown side.** Consider `orders INNER JOIN customers` on `customerId`, keeping `PAID` orders and `GOLD` customers. Identify which condition can be filtered on `orders` and which on `customers`. Then replace `INNER JOIN` with `LEFT JOIN` and explain why moving `WHERE customers.tier='GOLD'` into `ON` can produce extra rows.

**Exercise 3 — Daily aggregation.** Each day a customer has payments of 120 and 90. The old plan keeps groups whose total amount is at least 200. Prove with concrete numbers why you cannot filter records with amount ≥ 200 before aggregating. Can you filter by normalized date before aggregating, and what timezone assumptions are needed?

**Exercise 4 — Streaming.** A stream contains payment, refund, and status-update events. A job maintains 1-hour windowed revenue with watermarks and error-record counts. Analyze keeping only successful payment events ahead of the stateful operator: which metrics could change, what data is needed for adjustments, and which late-arrival/replay cases must be tested?

**Exercise 5 — Measure impact.** Take Java `EarlyFilterExample`, expand the source to 10,000 records with 10% `PAID`. Count `enrich` invocations in both plans (keep counting as measurement code, do not put side effects in production functions), verify both result lists are equal, and record counts across every stage. Explain why correctness verification must precede claiming a faster optimization.

### Key Takeaways

Pushing filters early can save CPU, I/O, memory, network, and state by reducing record counts before expensive stages. **Push only when the predicate can run earlier without changing committed semantics**: check data dependencies, transformations, ordering, joins, aggregates, windows, errors, and routing branches. Without proof of result preservation, keep the existing plan and add tests before optimizing.
