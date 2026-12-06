# Pushing Filters, Column Projections, or Aggregations to the Right Processing Layer

## 1. Design Mindset: Where Should Processing Run to Minimize Data Movement?

In the **DATA_PROCESSING** module, a pipeline can normalize, filter, transform, group, join, and aggregate using Java Collections, the Stream API, databases, batch frameworks, streaming engines, or distributed runtimes. Those operations can express the exact same semantics yet carry **vastly different costs** depending on where they execute.

For example, a Java service needs weekly net revenue by region. There are at least three options:

1. Read the entire orders table into the application, then use Java Streams to filter and group.
2. Have the data source **filter by time and status and return only needed columns**, then group in Java.
3. Ask the database to **filter, select columns, and aggregate right at the source**, returning only a few summary rows.

Option 3 often cuts network transfer and application memory when the output has few groups. However, there is no rule to "always push everything down to the database." The right execution layer depends on **operation semantics, source capabilities, data volume, selectivity, operational cost, access permissions, and latency requirements**.

Three common techniques:

| Technique | Meaning | What It Can Reduce |
| --- | --- | --- |
| **Predicate/filter pushdown** | Execute `WHERE`, limit read ranges, or exclude records close to the source | Rows read or transferred to the next step |
| **Projection/column pruning** | Read/return only columns actually used | Record width, I/O, sensitive data movement |
| **Aggregation pushdown** | Execute `COUNT`, `SUM`, `GROUP BY`, or partial aggregations near where data lives | Rows transferred and state held at the receiving tier |

**Pushdown** is an *execution plan* decision. Writing `filter()` or `map()` in a Java Stream **does not mean** the storage engine will automatically run them. To know where an operation actually executes, inspect the query, connector capabilities, and execution plan.

~~~mermaid
flowchart LR
    S["Data source"] --> F["Filter early"]
    F --> P["Keep only needed columns"]
    P --> A["Aggregate at source / partition if safe"]
    A --> T["Transfer less data"]
    T --> V["Verify and emit results"]

    S -. "Resource-heavy alternative" .-> R["Load everything into app"]
    R --> L["Filter + group locally"]
    L --> V
~~~

The diagram shows a **design goal**, not a mandate that every system execute steps in that exact physical order. A query optimizer may reorder and combine operations differently as long as output semantics stay preserved.

## 2. Start with the Output Contract and Data Grain

Before pushing operations down to the source, know precisely **what is being counted**. Suppose the business requirement is:

> For each region, compute the **count of orders currently in PAID status** and **total net revenue** for orders paid during the week of Nov 16–22, 2026, in Vietnam timezone, evaluated over a confirmed order snapshot at `as_of`.

In this example, the `orders` table is already **normalized and deduplicated**, so each `order_id` appears once in the pinned snapshot. Fields:

- `order_id`: order key, unique within the snapshot.
- `region`: valid region, non-null.
- `status`: current status in snapshot; include only `PAID`.
- `paid_at`: payment timestamp stored in a timezone-aware type; non-null for `PAID`.
- `net_amount_vnd`: order amount in VND after agreed deductions, stored as an exact decimal numeric type; non-null.

The **counting unit (grain)** here is *one order*, not one line item or one status-update event. If raw data contains multiple `PAID` events per order, resolve deduplication/status first; pushing `COUNT(*)` down to raw events will not fix duplicate counting.

Illustrative data, timestamps shown in `Asia/Ho_Chi_Minh`:

| order_id | Region | Status | paid_at | net_amount_vnd | Handling |
| --- | --- | --- | --- | ---: | --- |
| DH101 | Bắc | PAID | 16/11/2026 09:00 | 100.000 | Include |
| DH102 | Bắc | PAID | 17/11/2026 11:00 | 50.000 | Include |
| DH103 | Nam | PAID | 18/11/2026 08:00 | 80.000 | Include |
| DH104 | Nam | PENDING | — | 90.000 | Exclude by status |
| DH105 | Bắc | PAID | 23/11/2026 00:00 | 200.000 | Exclude (exact end bound) |
| DH106 | Nam | PAID | 20/11/2026 17:00 | 20.000 | Include |
| DH107 | Bắc | REFUNDED | 21/11/2026 10:00 | 30.000 | Exclude by status |
| DH108 | Nam | PAID | 15/11/2026 23:00 | 10.000 | Exclude (before week) |

The time interval is **[2026-11-16 00:00, 2026-11-23 00:00)** in Vietnam time. Using an inclusive lower bound and exclusive upper bound handles boundary records consistently.

Expected output:

| Region | paid_orders | net_revenue_vnd |
| --- | ---: | ---: |
| Bắc | 2 | 150.000 |
| Nam | 2 | 100.000 |
| **Total** | **4** | **250.000** |

The "Total" row here is a verification row derived from both region results; it becomes an actual output row only if the contract asks for a grand-total group. Changing execution order is valid only if it produces **the exact same order counts and monetary totals per group**.

## 3. Filter Pushdown

### 3.1. Filter at the Source Instead of Loading All Records

Source query:

~~~sql
SELECT order_id, region, net_amount_vnd
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :from_inclusive
  AND paid_at <  :to_exclusive;
~~~

Placeholders denote query parameters; exact parameter syntax depends on the driver/query engine. The key idea is that the source returns only rows matching the pinned criteria. If the table is partitioned by payment date or has suitable indexes, these predicates can also enable **partition pruning / index access**, reducing data read as well as data transferred.

Compare against reading `SELECT * FROM orders` and calling:

~~~java
orders.stream()
    .filter(o -> o.status().equals("PAID"))
    .filter(o -> !o.paidAt().isBefore(from)
              && o.paidAt().isBefore(until));
~~~

The Java filter can share **the same semantics** if data is already normalized, read from **the same snapshot**, and null, timezone, and value comparison rules match. Yet the application still has to receive every row before filtering. For remote or large tables, transfer, object allocation, and GC costs can be substantial.

### 3.2. Choosing Conditions Safe to Push Down

A predicate should be pushed down only when all of the following hold:

1. The source supports equivalent expressions and data types (e.g., timestamp, numeric, string comparisons).
2. Pre-filter operations (normalization, null handling, version resolution) have been accounted for.
3. The predicate does not drop records needed for **stateful processing**, joins, windows, or adjustment events.
4. Security and data access rules remain fully enforced.

**Common pitfalls:**

- **Timezones:** `DATE(paid_at)` in the database's default timezone can differ from "Vietnam date." Precompute exact boundary instants and compare `paid_at >= from` and `paid_at < until` directly. Wrapping columns in functions can also defeat index/partition pruning depending on the engine.
- **Nulls:** SQL comparisons with `NULL` follow three-valued logic; `WHERE` keeps only TRUE rows. Java filters can throw on null method calls. Define whether nulls are excluded, flagged as errors, or kept for verification.
- **Strings and collations:** `status = 'PAID'` can behave differently from Java `equals` if the database uses case-insensitive, space-padded, or custom collations. Normalize status codes or use explicit comparison rules.
- **Historical event streams:** if an order has multiple revisions/events, filtering "only PAID events" **before** resolving final order status can drop subsequent `REFUNDED` or `CANCELED` events, leading to overcounting. Resolve status first or push an equivalent status-selection predicate down.

**Note:** pushing predicates near the source does not always mean SQL. For Parquet, readers can skip row groups via statistics; in streaming, a stateless filter operator can sit right after the source; in Spark, connectors receive pushed predicates to cut scan volume.

## 4. Projection Pushdown

Even after filtering, a record may carry many unnecessary fields: street addresses, phone numbers, notes, metadata, payment details. If the output needs only `region` and `net_amount_vnd`, other columns should not cross the network unless needed downstream.

**Example:** once the source applies filter predicates, a query fetching raw inputs for Java aggregation needs only:

~~~sql
SELECT region, net_amount_vnd
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :from_inclusive
  AND paid_at <  :to_exclusive;
~~~

`status` and `paid_at` are still **used by the source for filtering**, yet need not be returned to the application. `order_id` is needed for uniqueness/dedup checks unless guaranteed by the snapshot; drop it from intermediate projections **only after** the one-row-per-order condition is verified.

With columnar storage like Parquet or column-stores, pruning unused columns reduces physical I/O. With row-oriented tables, physical I/O savings depend on indexes and engines, though network payload size still shrinks.

Never drop fields needed for:

- Join keys, dedup keys, groupBy keys, or partitioning.
- Time comparisons, downstream filters, authorization, or verification.
- Audit logging, source reconciliation, or contract-mandated computations.

**Projection pushdown** selects the columns needed at each stage. A column needed at the source for filtering may not need to travel downstream. Pruning unneeded personal fields also limits exposure of sensitive data, provided required verification remains intact.

## 5. Aggregation Pushdown

If only order counts and revenue totals by region are needed, push aggregation into the database:

~~~sql
SELECT
    region,
    COUNT(*) AS paid_orders,
    SUM(net_amount_vnd) AS net_revenue_vnd
FROM orders
WHERE status = 'PAID'
  AND paid_at >= :from_inclusive
  AND paid_at <  :to_exclusive
GROUP BY region;
~~~

Under the sample contract, the source returns **two rows** instead of four eligible orders or all eight input rows. In production with millions of orders and few regions, transferred rows can shrink dramatically. Actual gains depend on selectivity, group count, source CPU cost, and engine execution.

Source-side aggregation is safe only when:

- Grain is verified: one row per order; no join-induced row multiplication.
- Monetary values use exact numeric types with consistent units and rounding rules.
- Filter predicates, grouping by `region`, and snapshot boundaries match the contract.
- Aggregate functions share the required semantics—e.g., `COUNT(*)` counts every row, whereas `COUNT(amount)` skips rows where `amount` is SQL NULL.
- Downstream checks or operations do not require detail rows that aggregates discard.

### 5.1. Partial Aggregation and Final Aggregation

In distributed systems, computation does not have to run on a single machine. Partitions can compute **partial aggregates** and then merge results:

~~~mermaid
flowchart TB
    P1["Partition 1"] --> A1["Partial COUNT, SUM"]
    P2["Partition 2"] --> A2["Partial COUNT, SUM"]
    P3["Partition 3"] --> A3["Partial COUNT, SUM"]
    A1 --> F["Merge by region"]
    A2 --> F
    A3 --> F
    F --> R["Total COUNT; total SUM; compute ratios/averages afterward"]
~~~

`COUNT` and `SUM` generally combine by adding partial states, provided partitions/groups do not double-count and arithmetic rules hold.

**Never average averages without carrying counts.** For example, partition A has 1 order worth 100; partition B has 9 orders worth 10 each. The true overall mean is:

\[
\overline{x}=\frac{100+9\times10}{1+9}=19
\]

The naive average of the two partition means is `(100 + 10)/2 = 55`, which is wrong because sample sizes differ. The state needed for an exact mean is **(sum, count)**, dividing only after merging.

Operations like `COUNT(DISTINCT order_id)`, medians, or percentiles do not always merge via a single scalar. Exact distinct counts may require carrying keys or shuffle/dedup strategies; use probabilistic sketches (e.g., HyperLogLog) only if the contract permits **approximate results with error bounds**. `MIN` and `MAX` merge under standard rules; order-dependent functions like "latest event" require a defined ordering key.

### 5.2. Aggregating Across Joins Can Corrupt Results

Suppose `orders` has one row per order, while `order_items` has multiple rows per order. If you run:

~~~sql
SELECT o.region, COUNT(*) AS order_count
FROM orders o
JOIN order_items i ON i.order_id = o.order_id
GROUP BY o.region;
~~~

then `COUNT(*)` counts **post-join line items**, not orders. Pushing `COUNT(*)` down at any point will not fix the wrong grain. To count orders, use a one-row-per-order source, deduplicate/aggregate before joining, or use `COUNT(DISTINCT o.order_id)` if semantics and cost fit.

Be careful with `LEFT JOIN`. Putting a predicate on the right-hand table in `WHERE` can discard unmatched rows and alter results:

~~~sql
-- Keep all customers, even those with no PAID orders.
SELECT c.customer_id, o.order_id
FROM customers c
LEFT JOIN orders o
  ON o.customer_id = c.customer_id
 AND o.status = 'PAID';
~~~

Moving `o.status = 'PAID'` to `WHERE` generally eliminates customers without PAID orders. Therefore, **not every filter can be pushed past a join**; predicate placement is part of query semantics.

Similarly, `HAVING COUNT(*) > 10` filters **groups after aggregation** and cannot be replaced arbitrarily by a row-level `WHERE`. Pushdown must preserve **logical structure**, especially with outer joins, window functions, deduplication, or order-sensitive aggregates.

## 6. Java: Same Goal, Different Execution Layer

### 6.1. Local Aggregation with Java Streams

Suppose data has already been loaded into `List<Order>`, with valid schema and unique `orderId`. Java 17 example:

~~~java
import java.math.BigDecimal;
import java.time.*;
import java.util.*;
import java.util.stream.Collectors;

public final class PaidRevenueInMemory {
    public record Order(
            String orderId,
            String region,
            String status,
            Instant paidAt,
            BigDecimal netAmountVnd) {}

    public record Summary(long paidOrders, BigDecimal revenueVnd) {}

    public static SortedMap<String, Summary> summarize(
            List<Order> orders, LocalDate weekStart) {

        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("Week must start on Monday");
        }
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant from = weekStart.atStartOfDay(zone).toInstant();
        Instant until = weekStart.plusDays(7).atStartOfDay(zone).toInstant();

        Map<String, List<Order>> byRegion = orders.stream()
                .filter(o -> "PAID".equals(o.status()))
                .filter(o -> o.paidAt() != null
                          && !o.paidAt().isBefore(from)
                          && o.paidAt().isBefore(until))
                .collect(Collectors.groupingBy(
                        Order::region, TreeMap::new, Collectors.toList()));

        SortedMap<String, Summary> result = new TreeMap<>();
        byRegion.forEach((region, rows) -> {
            BigDecimal total = rows.stream()
                    .map(Order::netAmountVnd)
                    .reduce(BigDecimal.ZERO, BigDecimal::add);
            result.put(region, new Summary(rows.size(), total));
        });
        return Collections.unmodifiableSortedMap(result);
    }
}
~~~

This code expresses filtering and aggregation cleanly, ideal for small datasets and **semantic verification**. However, if `orders` is populated by pulling the entire source table into RAM, scan, network, heap, and GC costs remain. On large datasets, grouping into `List<Order>` first also consumes memory proportional to record count; a streaming cursor or pre-aggregated source may be needed.

The example relies on preconditions: `region` and `netAmountVnd` are non-null, `orderId` is unique, status codes are normalized, and snapshot/time bounds are explicit. If preconditions fail, validate/quarantine first rather than silently coercing nulls to 0 or dropping rows to make reports look complete.

### 6.2. Asking the Database to Pre-Compute and Returning Only Results

The JDBC snippet below applies the exact same aggregation formula at the source. Assume `orders.paid_at` is stored in a timezone-aware timestamp column or comparable UTC representation, and the driver supports binding `OffsetDateTime` parameters.

~~~java
import java.math.BigDecimal;
import java.sql.*;
import java.time.*;
import java.util.*;

public final class PaidRevenueAtSource {
    public record Summary(long paidOrders, BigDecimal revenueVnd) {}

    public static SortedMap<String, Summary> summarize(
            Connection connection, LocalDate weekStart)
            throws SQLException {

        if (weekStart.getDayOfWeek() != DayOfWeek.MONDAY) {
            throw new IllegalArgumentException("Week must start on Monday");
        }

        ZoneId businessZone = ZoneId.of("Asia/Ho_Chi_Minh");
        Instant start = weekStart.atStartOfDay(businessZone).toInstant();
        Instant end = weekStart.plusDays(7)
                .atStartOfDay(businessZone).toInstant();

        String sql = """
                SELECT region,
                       COUNT(*) AS paid_orders,
                       SUM(net_amount_vnd) AS net_revenue_vnd
                  FROM orders
                 WHERE status = ?
                   AND paid_at >= ?
                   AND paid_at < ?
                 GROUP BY region
                """;

        SortedMap<String, Summary> result = new TreeMap<>();
        try (PreparedStatement statement = connection.prepareStatement(sql)) {
            statement.setString(1, "PAID");
            statement.setObject(2,
                    OffsetDateTime.ofInstant(start, ZoneOffset.UTC));
            statement.setObject(3,
                    OffsetDateTime.ofInstant(end, ZoneOffset.UTC));

            try (ResultSet rows = statement.executeQuery()) {
                while (rows.next()) {
                    String region = Objects.requireNonNull(
                            rows.getString("region"), "region");
                    long count = rows.getLong("paid_orders");
                    BigDecimal amount = Objects.requireNonNull(
                            rows.getBigDecimal("net_revenue_vnd"),
                            "net_revenue_vnd");

                    if (result.put(region, new Summary(count, amount)) != null) {
                        throw new SQLException("Duplicate group: " + region);
                    }
                }
            }
        }
        return Collections.unmodifiableSortedMap(result);
    }
}
~~~

`PreparedStatement` binds parameters rather than concatenating dates or user values into SQL strings. How timestamps with/without timezones are stored and how drivers map `OffsetDateTime` depend on the specific database; test against the real schema to ensure comparisons evaluate at **the exact same absolute instants**. Some databases require different parameter types or conversions. If snapshot consistency across multiple queries is needed, use appropriate transaction/snapshot isolation.

Both versions must be compared against **the same snapshot**, same status rules, and same period. Local Java Streams do not automatically compile into SQL; the JDBC implementation is where the pushdown contract is explicitly realized.

## 7. Choosing Where to Execute: Evaluation Criteria and Decisions

An operation can run at the source, application tier, or distributed engine. Decide based on concrete requirements:

| Criterion | Favor Pushing Near Source When… | Favor Keeping Downstream When… |
| --- | --- | --- |
| **Selectivity** | Drops most records, drastically shrinking returned rows | Most rows are needed or data already sits in the compute tier |
| **Row width** | Many wide columns exist while only a few are used | Rows are small or business logic needs most columns |
| **Group count (cardinality)** | Millions of rows collapse into a few groups | Group count approaches row count, yielding little transfer savings |
| **Source capability** | Source supports exact types, functions, and pushdown | Source lacks support or connectors alter semantics |
| **Resources** | Source has spare CPU/I/O, relieving app and network | Source is a latency-sensitive OLTP DB where heavy `GROUP BY` contends with transactions |
| **Data dependencies** | Filter/projection is valid prior to joins or windows | Full events/keys are needed to resolve state and adjustments |
| **Latency and distribution** | Moving data over network or across regions is expensive | Data already resides in a compute engine near the sink |
| **Privacy** | Source can strip unused sensitive fields early | Sensitive fields are legitimately required by authorized downstream logic |

A simple estimation model strictly for reasoning about **transfer volume**:

\[
B_{\text{raw}} \approx N \times W_{\text{row}}
\qquad
B_{\text{after aggregation}} \approx G \times W_{\text{group}}
\]

Here `N` is records read, `W_row` is transferred row size, `G` is output group count, and `W_group` is summary row size. This is not a runtime formula: compression, indexes, CPU, memory, network latency, spilling, caching, and state overhead also apply.

**Hypothetical sizing example:** 10 million orders averaging 500 bytes per row represent roughly 5 GB of raw data **before compression and protocol overhead**. Returning only 20 small groups can reduce transferred volume by orders of magnitude. Even so, the database may still scan large volumes to build the aggregate. Finalize pushdown choices only after measuring or inspecting execution plans.

Practical placement options:

- **OLTP databases:** push sargable predicates and projections, while avoiding frequent heavy `GROUP BY` queries on primary transaction nodes. Consider read replicas, materialized views, warehouses, or batch extracts.
- **Data warehouses / SQL engines:** generally suited for columnar scans, filters, groups, and optimizer-planned joins; inspect query plans rather than assuming every expression was pushed.
- **Parquet / object storage:** leverage projection, predicate pushdown, and partition pruning in readers if connectors support them; min/max stats skip row groups only when filter conditions allow.
- **Java services:** suited for specialized business rules absent at the source, small datasets, interactive processing, or heavily tested complex normalization; account for data-ingestion costs.
- **Spark/Flink and distributed engines:** push filters/projections to connectors; partially aggregate per partition before shuffles when combiners are valid; manage state, memory, and network.
- **Streaming:** filter **truly unneeded** events early, project out unused fields, and run event-time windowed aggregations when contracts permit; never drop events needed to resolve state.

## 8. Special Considerations for Streaming, Batch, and Distributed Systems

### 8.1. Batch: Optimize While Staying Reproducible

A batch report should pin `source_snapshot`, `contract_version`, time range, timezone, and dimension version before pushing queries down. Database and Java implementations can be expected to match only when operating on **the exact same record set and rules**. When the source mutates concurrently during execution, an aggregation query and a verification query run at slightly different times can see different data snapshots, making reconciliation meaningless.

When writing outputs to a sink, retries must use result keys or appropriate commits to prevent duplication. Pushing aggregation to the source cuts data transfer, yet **does not by itself solve** output idempotency.

### 8.2. Streaming: Early Filtering Must Not Erase State Information

Suppose a source emits `ORDER_CREATED`, `PAID`, `REFUNDED`, and `CANCELED` events. If business requires revenue of orders in their **current state**, keeping only `PAID` events before updating state drops subsequent refund or cancellation events. You must build per-`order_id` state from all relevant events, handle out-of-order arrivals and duplicates, and **only then filter orders currently in `PAID`**—or apply an equivalent increment/decrement design.

For time-windowed aggregations, distinguish event time from processing time, watermarks, late-event policies, and revision publication rules. Pushing `groupBy` close to the source can cut downstream traffic yet introduces **per-key/window state**, consuming memory and requiring checkpoints. If the sink slows down, backpressure must still throttle upstream; fewer output rows do not automatically lower latency.

### 8.3. Distributed: Avoid Huge Shuffles While Preserving Math

Sending only needed columns and pre-aggregating per partition can shrink shuffle traffic. To merge accurately, however, you must preserve:

- **Group keys:** identical `region` normalization across every partition.
- **Deduplication:** the same `order_id` must never be counted twice across retries or partitions.
- **Arithmetic:** monetary totals use exact decimals; floating-point sums can drift by addition order; if tolerance is accepted, state it in the contract.
- **Late data:** define update/retraction policies for already-emitted windows.
- **Failures:** after checkpoint/restore, emit exactly one valid result state; never re-merge already-committed partial aggregates twice.

Pushing partial aggregation before a join is safe only when the join preserves grain or equivalence is proven. For one-to-many or outer joins, verify carefully which side can be pre-aggregated.

## 9. Verifying Pushdown and Real Effectiveness

### 9.1. Confirm Operations Were Actually Pushed

Do not rely solely on how SQL or code looks. Depending on technology, inspect:

- **SQL `EXPLAIN` / execution plans:** which scan receives filter predicates, which index/partition is used, which node runs aggregation, estimated rows and cost. Note that `EXPLAIN ANALYZE` actually executes the query in some DBs; run only where appropriate.
- **Connector or distributed plans:** projected fields, `PushedFilters`/`PushedAggregates` (if reported by the engine), partition pruning, per-operator row counts, and shuffle bytes.
- **Runtime metrics:** rows scanned, rows filtered, bytes read/transferred, peak memory, spill, source/app CPU, end-to-end latency, output freshness lag, and errors/retries.
- **Target resources:** sink row counts, transaction/commit status, duplicate/rejected/late event counts, and result versions.

An optimizer may perform **partial pushdown**: for instance, the source evaluates `paid_at >= ?`, while a complex predicate runs in Java. Evaluate against the actual plan; if filtering splits across layers, preserve logical equivalence and enough metadata for verification.

### 9.2. Verify Equivalence Before Benchmarking Speed

A verification workflow in a test environment:

1. Pin the same snapshot, schema version, time range, and business rules. Confirm one row per `order_id` in the example input.
2. Produce a reference output via local processing or a verified reference query; never use live mutating data.
3. Run the pushdown variant on the same input. Compare by `region` key: group set, `paid_orders`, and `net_revenue_vnd` must match exactly under the chosen data types.
4. Check invariants: sum of regional order counts equals total valid orders; sum of regional revenue equals total valid revenue; empty groups follow contract rules (omitted or zero row).
5. Once equivalence is confirmed, benchmark repeatedly under representative load: transferred bytes, latency, and CPU/memory/I/O on both source and application. Also evaluate when group cardinality is high and filters are weakly selective.
6. Document where each operation runs, when re-measurement is needed, and the solution's limits.

**Boundary test cases to include:**

| Scenario | Expectation |
| --- | --- |
| `paid_at` at exact week start | Included |
| `paid_at` at exact week end (next Monday 00:00) | Excluded from prior week |
| `PENDING`, `REFUNDED` orders even with amounts | Excluded from `PAID` set under sample contract |
| Amount equals `0` on a PAID order | Still increments `paid_orders`; adds 0 to sum |
| Order with two revisions or join producing two rows | Detected and resolved per grain before aggregating |
| Null `net_amount_vnd` despite contract prohibition | Raises quality error rather than treating null as 0 |
| Changing default DB or app timezone | Output still reflects pinned `Asia/Ho_Chi_Minh` range |
| Reordering rows or changing partition counts | Integer counts and exact group totals stay unchanged |
| Source lacks support for one predicate | Remaining logic executes downstream preserving semantics |
| `LEFT JOIN` pushing filter from `ON` to `WHERE` | Test catches unintended drop of unmatched customers |
| Streaming window receives late `REFUNDED` event | Adjusted per state policy and published version |

### 9.3. Signs of Misguided Optimization

- A query returns few rows, yet the database holds excessive state, raising latency for critical transactions.
- Premature aggregation strips dedup keys, verification fields, or details needed by a later join.
- Predicates wrap columns in functions, defeating pruning/indexes or shifting dates across timezones.
- `SELECT *` pulls personal data even when a report needs two columns.
- Aggregating at event/line-item grain instead of order grain inflates `COUNT(*)` after a join.
- Counting, rounding, null semantics, or collations differ between Java and SQL without being documented in the contract.
- Early streaming filters run before state resolution, dropping cancellations/refunds and preventing window corrections.

## 10. Practice Scenarios and Self-Check Questions

**Scenario A — Transferring Only Needed Data.** A table has 5 million orders with many wide columns, while the app outputs only `region` and weekly PAID order counts. The source supports exact filtering and grouping. Consider **`WHERE + GROUP BY` at the source** returning `region, COUNT(*)`, after checking grain, snapshot consistency, and whether source compute impacts production traffic. Never claim a specific speedup factor without measuring.

**Scenario B — Averages from Two Partitions.** Partition A has 2 orders of 100 and 100; partition B has 8 orders of 10 each. The overall average is `(200 + 80) / 10 = 28`, not the average of 100 and 10 (= 55). Pass **sum and count** and divide after merging.

**Scenario C — Streaming Filter.** A pipeline keeps only `PAID` events before building current order state. Minutes later, a `REFUNDED` event arrives for the same `order_id`. If the contract measures revenue of **currently PAID** orders, that early filter is **wrong** because it loses status-change events. Retain and process state-affecting events before filtering final outputs.

**Scenario D — Column Projection.** A query must join on `order_id` before grouping by `region`. Can `order_id` be pruned before the join? **No**, if that key is required to match orders and check duplicates. It can be dropped **after** the join and grain checks succeed if downstream steps no longer need it.

When designing a flow, ask in order: **what semantics must outputs preserve, which operations reduce data early, can the source execute them equivalently, and what do measurements show for actual gains?** Filtering, projection, and aggregation should be pushed to whichever layer minimizes overall cost while preserving correctness, verifiability, and failure behavior.
