# Distinguishing ingestion, processing, storage, and presentation

In a data system, from the moment information appears at the source until users see a report, there are typically four groups of responsibilities: **ingestion/collection**, **processing**, **storage**, and **presentation/serving**. These groups may run sequentially, interleaved, or concurrently, yet they answer different questions. Distinguishing them clearly helps design pipelines with proper separation of concerns, pinpoint where to run quality checks, track errors, and choose appropriate technologies.

For the **DATA_PROCESSING** module, the focus is on processing: **normalization, filtering, transformation, grouping, joining, and aggregation**, first with Java Collections and the Stream API, and then extending to batch, streaming, and distributed systems. Even so, processing only makes sense when you know where data comes from, where results are kept, and who consumes them.

## 1. Four Stages Answering Four Questions

| Stage | Primary question | Typical tasks | Output artifacts |
| --- | --- | --- | --- |
| **Ingestion** | How does data **enter** the system? | Read CSV/JSON files, call APIs, consume events from message brokers, capture database changes (CDC); attach ingestion timestamps and source metadata | Input records/events with source metadata |
| **Processing** | What do we do so data is **accurate, consistent, and useful** for the target goal? | Validate rules, normalize types/units, drop invalid records, filter, map, join, group, aggregate | Transformed data, routed error records, metrics/result sets |
| **Storage** | **Where and how** is data kept so it can be safely read back? | Write to object storage, databases, data warehouses, caches; design keys, indexes, partitions, retention, and access control | Durable data or retrievable state |
| **Presentation** | How do people or other systems **receive and understand** results? | APIs returning JSON, dashboards, charts, reports, lookup tables, export files; name metrics, units, filters | Contextualized information ready to read or act on |

A common flow looks like this:

```mermaid
flowchart LR
    A["Sources: API, files, DB, events"] --> B["1. Ingestion"]
    B --> C[("Store raw copy")]
    C --> D["2. Processing: normalize, filter, join, aggregate"]
    D --> E[("3. Store results / curated")]
    E --> F["4. Presentation: API, reports, dashboard"]
    D --> G["Error records / quarantine"]
```

This is a **diagram of responsibilities**, not a rule that every system must execute each stage exactly once. Raw data may be stored *before* processing for traceability; stream processing can emit results directly to applications; dashboards can also run aggregate queries when a user opens a page. A technology's label does not dictate a single role: the same database can hold raw data, processed results, or intermediate state.

## 2. Ingestion: bringing data in while preserving lineage

Ingestion starts at the **data-generating source**: an application recording transactions, a sensor emitting events, a database table in another system, or a file delivered by a partner. The work must answer: how to retrieve the data, at what frequency, whether it can be redelivered on failure, and whether each record can be traced back to its source.

For example, a sales system receives `order-paid` events from a queue. The ingestion step tracks `eventId`, `orderId`, event timestamp (`eventTime`), ingestion timestamp (`ingestedAt`), source name, and next read position (offset/cursor). This metadata enables monitoring, reprocessing, and detecting duplicate deliveries.

Preliminary checks can happen at the gate, such as missing required fields, payload size, or unreadable formats. However, **successful ingestion does not mean the data is business-valid**: a syntactically valid event can still have a rule-violating negative amount, a non-existent customer ID, or a duplicate delivery.

In practice, there are two common patterns:

- **Pull:** read tables, poll APIs, or scan files on a schedule, persisting a cursor so subsequent runs fetch only new data.
- **Push:** sources send HTTP requests, messages, or events upon changes; the receiver must handle rate control and redelivery.

Checkpoints for this stage: latency from source to destination, ingested record count, retry count, missing data segments, and source traceability.

## 3. Processing: creating new meaning from input data

Processing applies rules so data has structure and semantics suited to its intended use. This is the core focus of the DATA_PROCESSING module.

| Operation | Example with order data | Decisions required |
| --- | --- | --- |
| **Normalize** | Convert `paid`, `PAID`, ` Paid ` to `PAID`; standardize time zone and numeric types | What is the canonical rule? Does it lose original information? |
| **Filter** | Keep only paid orders to compute revenue | Excluded as invalid or excluded from this metric? |
| **Transform (map)** | Derive transaction date from timestamp; parse string to `BigDecimal` | What target unit, precision, and time zone? |
| **Join / Enrich** | Match `customerId` with customer table to get customer segment | Is the join key unique? How are misses handled? |
| **Group** | Partition transactions by date and customer segment | Which grouping key? Is date evaluated in a specific time zone? |
| **Aggregate** | Compute total amount, order count, average per group | What is the metric definition and how are duplicates/errors handled? |

**Distinguish two easily confused operations:** *business filtering* (e.g., excluding `CANCELLED` orders from revenue) differs from *quarantining invalid data* (e.g., unparseable amounts). Cancelled orders may be valid records that should be kept for cancellation-rate analysis; invalid data needs its error reason preserved for investigation and upstream fixes. Do not lump both into a single "deleted" bucket.

Order of operations also affects results: data types and validity rules must be established before summing; lookup table keys and uniqueness must be verified before joining, otherwise a single transaction could be multiplied in aggregations. For money, `BigDecimal` is typically preferred over `double` to avoid binary rounding errors; for time, decide the reporting time zone instead of arbitrarily slicing date strings.

## 4. Storage: keeping raw inputs, results, and required state

Storage is deciding **what to write, where, how to retrieve it, and for how long**. A real-world pipeline often requires multiple storage layers:

- **Raw:** retains input data close to its original form for reconciliation, replay, or applying new processing rules. Should include source, timestamp, and schema version.
- **Curated/processed:** stores validated and normalized records, along with summary tables for queries. Requires identifying keys, explicit data types, and metric calculation versions.
- **State/checkpoint:** holds read progress, seen keys, join state, or window totals in stateful processing systems. This is technical recovery data, distinct from business reporting tables.
- **Serving/cache:** stores organized results for fast reads by APIs or dashboards. Caches still need refresh policies to avoid serving stale data.

Storage involves durability, transactions, access control, partitioning, backups, retention periods, and safe idempotent writes. **An in-memory Java `Map` or `List` only illustrates temporary result holding; it does not replace a durable database or object storage.**

For example, running `INSERT` on aggregated revenue on every run can duplicate rows if a job reruns. Designing a unique key such as `(date, customer_segment, metric_version)` and performing key-based upserts/replacements is easier to control. For data that may change late, a policy is needed to recompute previously calculated dates.

## 5. Presentation: delivering results in the right usage context

Presentation is where data becomes **understandable or consumable information**. The same processed result can serve multiple purposes: a revenue dashboard, an API feeding another system, a CSV report, or a threshold alert.

For example, a dashboard displays "Paid revenue by date". This label is only trustworthy alongside explicit decisions: which time zone defines the date, whether refunds are included, whether cancelled orders are excluded, up to what time data is updated, and whether values are in VND or another currency. A polished chart cannot fix a flawed aggregation upstream.

Presentation may trigger additional **query-time processing**, such as `SELECT ... GROUP BY ...` in a database; in that case, the aggregation remains a processing operation, while choosing charts, formatting, access permissions, and interpreting results belong to presentation. Keeping responsibility boundaries clear helps pinpoint where to fix discrepancies when displayed numbers do not match.

## 6. End-to-End Example with Java Collections and Stream API

Suppose order data arrives as a simple CSV with the columns:

```text
orderId,customerId,amountVnd,eventTime,status
```

Example rules: a `PAID` order contributes revenue equal to `amountVnd`; a `CANCELLED` order is valid but does not count toward revenue; negative amounts are invalid for this event type; reporting date uses the `Asia/Ho_Chi_Minh` time zone. Refunds must be modeled with separate rules/events. Task: take CSV lines, validate and normalize, join customer segments, filter paid orders, and compute revenue by **date × segment**.

The following program runs standalone on **Java 17 or later**:

```java
import java.math.BigDecimal;
import java.time.LocalDate;
import java.time.OffsetDateTime;
import java.time.ZoneId;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.TreeMap;
import java.util.stream.Collectors;

public class DataStagesExample {
    record Order(String id, String customerId, BigDecimal amountVnd,
                 LocalDate day, String status) {}

    record Sale(LocalDate day, String segment, BigDecimal amountVnd) {}

    private static Order parseOrder(String raw) {
        String[] p = raw.split(",", -1); // minimal CSV, does not handle quoted commas
        if (p.length != 5 || p[0].isBlank() || p[1].isBlank()) {
            throw new IllegalArgumentException("Missing column or identifier");
        }

        BigDecimal amount = new BigDecimal(p[2].trim());
        if (amount.signum() < 0) {
            throw new IllegalArgumentException("Negative amount");
        }

        LocalDate day = OffsetDateTime.parse(p[3].trim())
            .atZoneSameInstant(ZoneId.of("Asia/Ho_Chi_Minh"))
            .toLocalDate();

        String status = p[4].trim().toUpperCase(Locale.ROOT);
        if (!status.equals("PAID") && !status.equals("CANCELLED")) {
            throw new IllegalArgumentException("Invalid status");
        }

        return new Order(p[0].trim(), p[1].trim(), amount, day, status);
    }

    public static void main(String[] args) {
        // 1. INGESTION: simulates lines received from a CSV source.
        List<String> received = List.of(
            "O-101,C-1,120000,2026-11-28T10:00:00+07:00,paid",
            "O-102,C-2,85000,2026-11-28T11:00:00+07:00,PAID",
            "O-103,C-1,40000,2026-11-28T11:30:00+07:00,CANCELLED",
            "O-104,C-1,20000,2026-11-29T09:00:00+07:00,PAID",
            "O-105,C-2,50000,2026-11-29T11:00:00+07:00,PAID",
            "O-106,C-2,-1000,2026-11-29T12:00:00+07:00,PAID"
        );

        // 2a. PROCESSING: parse, normalize, validate, quarantine invalid lines.
        List<Order> valid = new ArrayList<>();
        List<String> quarantined = new ArrayList<>();
        for (String row : received) {
            try {
                valid.add(parseOrder(row));
            } catch (IllegalArgumentException | DateTimeParseException ex) {
                quarantined.add(row); // real systems must attach error code and source
            }
        }

        // Small lookup table simulating customer data for joining.
        Map<String, String> segmentByCustomer = Map.of(
            "C-1", "Thân thiết", "C-2", "Mới"
        );

        // 2b. PROCESSING: filter -> enrich/join -> group -> sum.
        Map<LocalDate, Map<String, BigDecimal>> revenue = valid.stream()
            .filter(order -> order.status().equals("PAID"))
            .map(order -> new Sale(
                order.day(),
                segmentByCustomer.getOrDefault(order.customerId(), "Chưa rõ"),
                order.amountVnd()
            ))
            .collect(Collectors.groupingBy(
                Sale::day, TreeMap::new,
                Collectors.groupingBy(
                    Sale::segment, TreeMap::new,
                    Collectors.reducing(
                        BigDecimal.ZERO, Sale::amountVnd, BigDecimal::add
                    )
                )
            ));

        // 3. STORAGE: revenue is currently just an in-RAM snapshot.
        // A real system would write results to a table/store with a unique key.

        // 4. PRESENTATION: print computed metrics by date and segment.
        revenue.forEach((day, segments) ->
            segments.forEach((segment, total) ->
                System.out.printf("%s | %s | %s VND%n",
                    day, segment, total.toPlainString())
            )
        );
        System.out.println("Số dòng cách ly: " + quarantined.size());
    }
}
```

Expected output (sorted by date and segment name via `TreeMap`):

```text
2026-11-28 | Mới | 85000 VND
2026-11-28 | Thân thiết | 120000 VND
2026-11-29 | Mới | 50000 VND
2026-11-29 | Thân thiết | 20000 VND
Số dòng cách ly: 1
```

**Viewing by responsibility:** `received` represents ingested input; `parseOrder`, `filter`, `map`, `groupingBy`, and `reducing` are processing; `revenue` illustrates data to store; `printf` is the presentation step. Customer data in `segmentByCustomer` is a reference source for *joining*; with large sources, a database or distributed processing system may be needed instead of loading the entire table into RAM.

This code illustrates stage boundaries and **is not yet a production pipeline**: it does not handle quoted CSV fields, duplicate event protection, durable writes, checkpointing, or parallel reads. In real systems, merely counting error lines is insufficient: you need to retain `eventId`/offset, quarantine reasons, and reprocessing policies. Joins also need a policy for unmatched customer IDs (e.g., keeping an `Unknown` group, alerting, or quarantining based on business requirements).

## 7. Batch, Streaming, Distributed: three ways to organize processing

**Batch and streaming describe how data arrives/is processed over time; distributed describes where the work runs.** They are not four new stages and are not mutually exclusive.

| Model | Characteristics | Example | Accompanying challenges |
| --- | --- | --- | --- |
| **Batch** | Bounded dataset, runs on schedule or in batches | Nightly read of daily order files to compute reports | Reruns on failure; late-arriving data; count reconciliation |
| **Streaming** | Continuous event arrival, incremental result updates | Updating paid order totals over 5-minute windows | State, late/out-of-order events, checkpointing, backpressure |
| **Distributed processing** | Splitting data and computation across multiple machines/processes | Grouping billions of events by customer on a cluster | Key partitioning, inter-node data transfer, node loss, result consistency |

A streaming pipeline can run on one machine or many. A batch job can also be distributed. **`java.util.stream.Stream` is not synonymous with event streaming:** the Java Stream API declares operations on a data source such as a `List`, usually processing a finite set of elements inside a Java process; `parallelStream()` uses execution threads within a single JVM and does not create a distributed streaming system or manage checkpoints, watermarks, or durable state.

When moving from finite lists to continuous event streams, you also need to specify:

1. **Event time and windows:** is "every 5 minutes" measured by `eventTime` or ingestion time? Tumbling, sliding, or session windows? Watermarks/allowed lateness affect when results finalize.
2. **State:** per-key counts/sums must remember prior values; state needs size bounds, expiration times, and failure recovery.
3. **Backpressure:** if arrival rate exceeds processing/write capacity, you must throttle, use bounded queues, or scale resources; avoid unbounded buffering in memory.
4. **Errors and replay:** set checkpoints/offsets, use bounded retries and a quarantine stream for bad data; determine the impact of replays on already-written data.
5. **Write correctness:** `at-least-once` can produce duplicate records; accurate results require idempotency keys, upserts, or suitable transaction/commit mechanisms. Do not claim "exactly-once" simply because a processing function executes once in code.

## 8. Verifying Outputs Across Stage Boundaries

A reliable pipeline must reconcile data from source to result. The following invariants help catch bugs:

| Checkpoint | How it is checked in the example | Meaning |
| --- | --- | --- |
| After ingestion and validation | `6 received lines = 5 valid lines + 1 quarantined line` | Do not silently lose data during parsing |
| After business filtering | `5 valid lines = 4 PAID + 1 CANCELLED` | Separate rule-excluded data from error data |
| After aggregation | `120000 + 85000 + 20000 + 50000 = 275000 VND` | Group totals must equal the sum of eligible PAID transactions |
| After storage | Read back table by date and segment, verify all four groups exist | Confirm results persisted and were not duplicated on rerun |
| At presentation | Dashboard total is `275000 VND`, with clear date/time zone/definition | Viewers interpret the metric and data period accurately |

With `BigDecimal`, compare values using `compareTo(...) == 0` to avoid decimal-scale differences breaking checks. You should also verify **completeness** (how much the source sent vs. ingested), **uniqueness** (duplicate events/orders), **freshness** (up to what timestamp data is received), and **consistency** (whether group sums match global totals). When late events arrive, metrics must be updated or marked provisional according to window policy.

For large pipelines, these checks should accompany logs, metrics, alerts, and data tests: received/processed/quarantined counts, latency, queue sizes, retry counts, latest checkpoint, and processing rule versions. Small test datasets with known answers like the example above can be run before real data.

## 9. Commonly Misclassified Scenarios

| Scenario | Primary responsible stage | Why? |
| --- | --- | --- |
| Receive JSON from API and record `receivedAt` | Ingestion | Brings data in and records lineage |
| Write raw JSON to object storage | Storage | Preserves data for reading/replaying |
| Convert string `"  PAID "` to `"PAID"` | Processing | Normalizes representation |
| Join orders with customer table to get segment | Processing | Enriches information and produces new results |
| Write daily total revenue by key to database | Storage | Makes results readable and safely updatable |
| Run SQL `SUM()` when user opens dashboard | Processing **inside** the serving path | Aggregation is still computation, even when UI-triggered |
| Display total revenue with time zone and unit | Presentation | Helps users interpret results |
| Write events to a log-retaining message broker | Ingestion **and** intermediate storage | A single component can fulfill two responsibilities |

### Check Your Understanding

Suppose every hour a system receives a transaction file, saves the raw copy, converts timestamps to Vietnam time, drops invalid rows, selects only paid transactions, joins with the customer table, computes daily totals, writes to a results table, and serves a dashboard. Identify in order: what is ingestion; what is raw storage; which processing operations are used; where results are stored; which stage serves viewers. Then ask yourself: if a file is sent twice or arrives one day late, which parts must detect it and which parts must update so revenue remains accurate?

**Key takeaway:** ingestion answers *how data enters*; processing answers *how data is validated and transformed*; storage answers *how data and state are kept, retrieved, and recovered*; presentation answers *how results are delivered and interpreted*. Good design defines clear data contracts and checkpoints across responsibilities, even when they run inside the same program or platform.
