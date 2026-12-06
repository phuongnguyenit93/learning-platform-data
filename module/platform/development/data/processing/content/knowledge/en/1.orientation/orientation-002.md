# Data flow from input through transformations to output

> **Orientation · DATA_PROCESSING** — A data processing pipeline receives raw data, validates and normalizes it, filters and transforms it, combines sources, groups, and aggregates to produce usable and verifiable results. In Java, you can start with **Collections** and the **Stream API**, then extend your thinking to **batch**, **streaming**, and **distributed** processing.

## 1. Learning Outcomes

After this lesson, you can:

- Trace the path of a record from source to result, specifying the inputs, outputs, and data contract of each step.
- Distinguish **normalization**, **validation**, **filtering**, **transformation**, **join**, **grouping**, and **aggregation**; identify which steps can reduce or multiply record counts.
- Build a small pipeline with Java Collections and the Stream API, reconciling results against source data.
- Recognize issues that arise when moving from batch to streaming/distributed processing: state, time windows, late-arriving data, backpressure, errors, and reruns.

## 2. What does a data pipeline actually do?

Suppose a sales system needs to produce **revenue from paid orders by date and customer region**. Orders reside in one source; customer region information resides in another. Data may have extra whitespace, invalid money formats, cancelled orders, and non-existent customer IDs.

The desired output has rows of the form:

| Date | Region | Paid orders | Total revenue |
|---|---|---:|---:|
| 2026-11-01 | Bắc | 1 | 250000 |
| 2026-11-01 | Nam | 1 | 100000 |

To produce this table, you cannot simply sum the entire amount column. You must understand and execute the steps in the proper order:

```mermaid
flowchart LR
    I["Inputs: orders and customers"] --> N["Normalize data types, IDs, dates"]
    N --> V{"Valid data?"}
    V -- "No" --> E["Log error record and reason"]
    V -- "Yes" --> F["Filter paid orders"]
    F --> J["Join region info"]
    J --> G["Group by date, region"]
    G --> A["Count orders, sum revenue"]
    A --> O["Output results and verify"]
```

A **pipeline** is a sequence of processing steps with explicit rules. Each step receives data in one structure and forwards data in another. A good pipeline lets you answer two questions: **"How was this result computed?"** and **"Which records were excluded, and why?"**

### Input and Output Contracts

Before writing code, define the minimum data specification:

| Source / Output | Key fields | Meaning and constraints |
|---|---|---|
| `orders` (raw data) | `orderId`, `customerId`, `amountText`, `status`, `dateText` | Each order has an ID, customer ID, string-formatted amount, status, and date |
| `customers` | `customerId`, `region` | Look up region by customer ID; customer ID must be unique in reference data |
| `cleanOrders` | `orderId`, `customerId`, `amount`, `status`, `day` | Normalized IDs, `amount` as `BigDecimal`, `day` as `LocalDate` |
| `report` | `day`, `region`, `orderCount`, `revenue` | One row per `(day, region)` pair; revenue includes only valid `PAID` orders |

The aggregation rule must be stated precisely: **revenue = sum of amounts of valid, paid orders that can be matched to a customer region**, within the selected input data scope. If the business wants to include orders missing a region, the output contract must specify an `UNKNOWN` group or another handling policy.

## 3. Meaning of Each Step

| Step | Example | Impact on record count | What to control |
|---|---|---|---|
| **Ingest** | Read CSV, API, database, or message | Usually preserves record count; may read duplicates | Starting point, data version, source, and read timestamp |
| **Normalize** | `" c01 "` → `"C01"`, date string → `LocalDate` | Usually 1 → 1 if successful | Case rules, time zone, number and date formats |
| **Validate** | Reject amount `"abc"` or non-positive amounts | May decrease | Do not lose track of invalid records and reasons |
| **Filter** | Keep only `status == PAID` | Decreases or stays the same | Business criteria must be consistent |
| **Transform (map)** | Create clean order object; compute new fields | Usually 1 → 1 | Data types and calculation correctness |
| **Join** | Match order with region by `customerId` | May decrease, stay the same, or increase | Join type, duplicate keys, unmatched keys |
| **Group** | Group by `(day, region)` | Many rows → groups | Grouping key definition, `null` values |
| **Aggregate** | `COUNT`, `SUM` | One result per group | Which records are counted, monetary precision |
| **Sink** | Report table, file, or database | Depends on output type | Duplicate writes, missing writes, reruns, verification |

In practice, steps may be combined for performance optimization. However, during initial design, keep logical boundaries clear so results are easy to test and explain.

### Pay Attention to Joins

With an **inner join**, an order whose `customerId` does not exist in the customers table disappears from the result. With a **left join**, the order can be retained with an undetermined region. If the customers table contains two rows for the same ID, a one-to-many join can **double the amount** when summing revenue. Therefore, decide upfront: is the reference data unique by key, how are missing keys handled, and is the post-join record count reasonable?

## 4. Practice: Java Collections and Stream API

The example below runs on **Java 17+**. Data is placed in `List`/`Map` to focus on the processing flow; when using databases, files, or event systems, the transformations must still preserve the same business semantics.

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Collectors;

public class DataFlowDemo {
    record RawOrder(String orderId, String customerId,
                    String amountText, String status, String dateText) {}

    record Order(String orderId, String customerId,
                 BigDecimal amount, String status, LocalDate day) {}

    record EnrichedOrder(LocalDate day, String region, BigDecimal amount) {}
    record GroupKey(LocalDate day, String region) {}
    record Totals(long count, BigDecimal revenue) {}

    static Optional<Order> normalizeAndValidate(RawOrder raw) {
        if (raw == null || raw.orderId() == null || raw.customerId() == null
                || raw.amountText() == null || raw.status() == null
                || raw.dateText() == null) {
            return Optional.empty();
        }

        String id = raw.orderId().strip().toUpperCase(Locale.ROOT);
        String customerId = raw.customerId().strip().toUpperCase(Locale.ROOT);
        String status = raw.status().strip().toUpperCase(Locale.ROOT);
        if (id.isBlank() || customerId.isBlank() || status.isBlank()) {
            return Optional.empty();
        }

        try {
            BigDecimal amount = new BigDecimal(raw.amountText().strip());
            LocalDate day = LocalDate.parse(raw.dateText().strip());
            if (amount.signum() <= 0) return Optional.empty();
            return Optional.of(new Order(id, customerId, amount, status, day));
        } catch (NumberFormatException | DateTimeParseException ex) {
            return Optional.empty();
        }
    }

    public static void main(String[] args) {
        List<RawOrder> raw = List.of(
            new RawOrder(" O-101 ", " c01 ", "250000", " paid ", "2026-11-01"),
            new RawOrder("O-102", "c02", "100000", "PAID", "2026-11-01"),
            new RawOrder("O-103", "c01", "99000", "CANCELLED", "2026-11-01"),
            new RawOrder("O-104", "c03", "abc", "PAID", "2026-11-01"),
            new RawOrder("O-105", "c99", "50000", "PAID", "2026-11-01")
        );
        Map<String, String> regionByCustomer = Map.of(
            "C01", "Bắc", "C02", "Nam"
        );

        // 1. Normalize + validate. Optional.empty() represents rejected records.
        List<Order> clean = raw.stream()
            .map(DataFlowDemo::normalizeAndValidate)
            .flatMap(Optional::stream)
            .toList();

        // 2. Filter paid orders.
        List<Order> paid = clean.stream()
            .filter(o -> "PAID".equals(o.status()))
            .toList();

        // 3. Inner join using customerId key.
        List<EnrichedOrder> enriched = paid.stream()
            .flatMap(o -> Optional.ofNullable(regionByCustomer.get(o.customerId()))
                .map(region -> new EnrichedOrder(o.day(), region, o.amount()))
                .stream())
            .toList();

        // 4. Group by date + region and aggregate order count and revenue.
        Map<GroupKey, Totals> report = enriched.stream().collect(
            Collectors.groupingBy(
                o -> new GroupKey(o.day(), o.region()),
                Collectors.reducing(
                    new Totals(0L, BigDecimal.ZERO),
                    o -> new Totals(1L, o.amount()),
                    (a, b) -> new Totals(
                        a.count() + b.count(),
                        a.revenue().add(b.revenue()))
                )
            )
        );

        // 5. Print reconciliation counts and results in deterministic order.
        System.out.printf("raw=%d clean=%d paid=%d joined=%d groups=%d%n",
            raw.size(), clean.size(), paid.size(), enriched.size(), report.size());
        report.entrySet().stream()
            .sorted(Comparator
                .comparing((Map.Entry<GroupKey, Totals> e) -> e.getKey().day())
                .thenComparing(e -> e.getKey().region()))
            .forEach(e -> System.out.printf("%s | %s | %d | %s%n",
                e.getKey().day(), e.getKey().region(),
                e.getValue().count(), e.getValue().revenue().toPlainString()));
    }
}
```

Expected output:

```text
raw=5 clean=4 paid=3 joined=2 groups=2
2026-11-01 | Bắc | 1 | 250000
2026-11-01 | Nam | 1 | 100000
```

**Reading the output layer by layer:**

1. `raw=5`: there are five input orders.
2. `clean=4`: `O-104` has `amountText="abc"`, which cannot be parsed into `BigDecimal`, so it is rejected during validation.
3. `paid=3`: `O-103` has status `CANCELLED`, which does not belong to paid revenue.
4. `joined=2`: `O-105` references `C99`, which does not exist in `regionByCustomer`, so it does not appear after the inner join.
5. `groups=2`: the two valid orders belong to two different regions, producing two report groups.

We can reconcile by count: **5 inputs = 1 invalid format + 1 filtered out by business rule + 1 missing join key + 2 aggregated**. This is a basic check, yet very useful when analyzing unexpected results.

> **Intentional limitation of the example:** `Optional.empty()` keeps the example concise but loses the **error reason**. Real systems must store rejected records along with error codes (`INVALID_AMOUNT`, `MISSING_CUSTOMER`, …), counts per reason, and reprocessing capability. The example also assumes `orderId` is unique; when duplicate or updated records occur, a deduplication/version selection policy must be added before aggregation.

### Why Use These APIs?

- `List` stores the record set at each stage; `Map` provides customer lookup by key.
- `stream().map(...)` transforms each element; `filter(...)` decides which elements to keep; `flatMap(Optional::stream)` retains only present results.
- `groupingBy(...)` defines the grouping key; `reducing(...)` combines both `count` and `revenue` quantities in a single aggregation.
- `BigDecimal` keeps monetary addition exact in base-10; never use `double` for amounts that must reconcile.
- `toList()` creates an unmodifiable result list directly in Java 17. Each stage here is a separate pass for ease of inspection; a production pipeline may fuse stages once the logic is verified.

**Note:** Java's Stream API describes operations on data within a single process. The keyword `stream()` **does not mean** the system is processing a continuous event stream like Kafka Streams or Flink.

## 5. From In-Memory Examples to Data Processing Models

The same revenue formula can operate under three models:

| Aspect | Batch | Streaming | Distributed processing |
|---|---|---|---|
| **How data is received** | Bounded set, e.g., end-of-day orders file | Events arriving continuously throughout the day | Data partitioned across multiple machines or partitions; can be batch or streaming |
| **When results are output** | When the job completes | Continuously or by window | Depends on job type and coordination mechanism across nodes |
| **State to maintain** | May be lists/groups in the job's memory | Running totals, grouping keys, open windows | Key-partitioned state, needing checkpoints/recovery for long-lived state |
| **Key challenges** | Large data, reruns, completion time | Late-arriving data, out-of-order data, backpressure | Network data transfer, machine failures, data skew, consistency |

**Batch**: At the end of the day, read all orders with transaction date `2026-11-01`, compute a report, and store the result. If the source can mutate, specify which data snapshot the run uses.

**Streaming**: Whenever an order transitions to `PAID`, update total revenue. You must decide what happens if an event arrives twice, is cancelled after payment, arrives late, or changes the customer's region.

**Distributed**: When data exceeds a single machine's capacity, the system can partition events by key `(day, region)` to aggregate across multiple nodes, then merge results. In return, you must manage inter-machine data exchange (*shuffle*), partition balance, state, and failure recovery. **Distributed is a deployment/execution strategy; it is not opposed to batch or streaming.**

### State and Time Windows in Streaming

If an event stream never ends, you cannot wait for "all data" before running `groupBy` like a finite list. Systems typically maintain **state** per key and a **window** for the computation interval:

```text
PAID event ──> determine key (region) and event time
           └─> assign to window [10:00, 10:05)
               └─> update {order count, total amount}
                   └─> emit result when window meets emission condition
```

- **Event time** is when the event actually occurred in the business domain; **processing time** is when the system receives/processes the event. The two timestamps can differ.
- **Tumbling window** divides time into non-overlapping intervals, e.g., every five minutes. **Sliding window** allows overlapping windows, e.g., ten-minute duration sliding every minute.
- **Watermark** represents the progress of event time that the system believes has passed. Events arriving after the watermark/window may be dropped, trigger compensating updates, or produce corrections depending on policy.
- Per-key/window state needs a retention period (TTL), checkpoints, or recovery mechanisms to avoid losing totals or unbounded memory growth.

If the problem only requires an end-of-day report, batch can be simpler. If near-real-time revenue tracking is needed, streaming fits better, though it demands explicit update and recovery rules.

## 6. Technical Decisions That Change Results

### 6.1. Identifying Keys and Duplicate Data

When a source resends the same `orderId`, adding the amount twice produces an inaccurate report. `distinct()` only removes elements **equal across all fields**; two versions of the same `orderId` may still differ. You must define the business key, version or update timestamp, and how late records are handled. For update/cancellation events, many systems must **retract the old value** before adding the new value.

### 6.2. Time Definition

The date in the example is a `LocalDate` already provided by the source. When receiving timestamps (`Instant`, `OffsetDateTime`), you must agree on the **business time zone** when converting to a report date. The same UTC instant can fall on two different dates in two regions. Inconsistent time zone conversion corrupts grouping keys.

### 6.3. State and Fault Tolerance

A job may read successfully but fail while writing results; if rerun, output data could be duplicated. Designs should aim for **idempotency**: writing the same report for key `(date, region, processing version)` does not create unintended duplicate copies. In streaming, *at-least-once* delivery can replay events; an *exactly-once* claim is only meaningful when considering the source, state, and output sink end-to-end.

### 6.4. Backpressure and Memory

If a source pushes faster than processing speed, queues and state will swell. **Backpressure** allows the system to signal upstream to slow down or regulate in-flight data volume. Monitor latency, queue size, active key count, and state size. For very large `List`s, holding every intermediate stage in memory like in the example is unsuitable; use chunked/streaming reads, pushdown queries at the source, or engines supporting partitioning and state.

### 6.5. Errors Must Be Classified

Do not lump every failure into a single "error record" bucket:

| Error category | Example | Common handling approach |
|---|---|---|
| **Invalid data** | Amount `"abc"`, missing order ID | Log reason to dead-letter/error stream, collect metrics, fix at source |
| **Missing reference data** | `customerId=C99` missing in customer table | Backfill reference data, keep `UNKNOWN` group, or quarantine for reprocessing |
| **Transient error** | Database timeout, flaky network | Bounded retry with backoff, avoid duplicate writes |
| **Logic or data contract error** | Wrong join key, unexpected schema change | Alert, halt/investigate, fix processing logic or schema |

## 7. End-to-End Result Verification

A pipeline that "runs without error" can still emit wrong results. Verify using both record counts and business rules:

1. **At input:** row count, time range, source version, missing-field rate, and duplicate ID count.
2. **After normalization/validation:** valid row count, invalid row count by reason code; check date formats and monetary values.
3. **After filtering:** every retained row satisfies `status=PAID`; excluded cases are counted.
4. **After join:** count unmatched keys, detect row multiplication from duplicate keys in the lookup table; compare pre-join and post-join revenue to explain differences.
5. **After aggregation:** sum of `orderCount` across groups equals the number of orders actually aggregated; sum of `revenue` equals the sum of amounts for that exact set of orders.
6. **At output:** unique report keys, order-independent values, and rerunning the same inputs/rules yields identical results.

With the sample data: `sum(orderCount)=2`, `sum(revenue)=350000`, whereas the total amount of the **three** valid `PAID` orders before joining is `400000`. The `50000` discrepancy comes from `O-105` missing a reference customer; this is a fact to explain, not a calculation bug.

In operations, emit metrics such as `input_count`, `invalid_count`, `filtered_count`, `unmatched_join_count`, `output_count`, `processing_latency`, `retry_count`; for streaming, also track `event_lag`, `watermark_lag`, and state size. Tie metrics to a **specific run or time interval** for reconciliation.

## 8. Check Your Understanding

1. If you skip normalizing `customerId`, will order `" c01 "` join with key `"C01"`? How does that affect revenue?
2. If the customer table has **two** rows for `C01`, why can the join cause revenue to double? What condition would you check before aggregating?
3. If a `PAID` order is replayed twice in a streaming pipeline, what state or key do you need to avoid double-counting?
4. An order occurs at `23:59` but is received by the system at `00:03` the next day—which date should it belong to? How does the answer change when choosing event time over processing time?
5. If `raw=5` while `joined=2`, which intermediate metrics help distinguish data errors, business filtering, and join failures?

**Key takeaway:** A data flow can be viewed as **input → normalize/validate → filter/transform → join → group/aggregate → output**. Every arrow is a place where record count, structure, or data semantics can change. Java Collections and the Stream API help practice transformations; to scale to batch, streaming, and distributed processing, you must preserve business definitions while adding mechanisms to manage time, state, load, errors, and verification.
