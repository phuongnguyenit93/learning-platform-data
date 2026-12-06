# Source, Processing Stage, and Sink Model

> **Chapter:** Flow Design  
> **Module:** `DATA_PROCESSING` — Design data processing pipelines using normalization, filtering, transformation, grouping, joining, and aggregation; use Java Collections and the Stream API while understanding batch, streaming, distributed processing, and operational concerns.

## 1. Learning Objectives

After this lesson, learners can:

1. Draw and explain a pipeline in terms of three component groups: **source**, **processing stage**, and **sink**.
2. Define the inputs, outputs, validity conditions, and error handling for each stage before writing Java code.
3. Choose how to organize normalization, filtering, transformation, joining, grouping, and aggregation operations according to business goals.
4. Distinguish the impact of batch, streaming, and distributed processing on ordering, state, time, and writing results.
5. Propose ways to verify data, prevent duplicate writes, and observe the flow in production.

## 2. View the Entire Flow Before Writing Transformations

A **data processing flow** is an intentional path of data from its point of origin to a usable result. Each processing node accepts a specific data shape, performs a clearly described responsibility, and produces data for the next step. A flow can branch, merge multiple sources, or route invalid records to a separate storage location.

Consider the requirement: *From order events, calculate the total paid order value by day and customer for reporting.* A logical-level design could be:

```mermaid
flowchart LR
    A[(Source: order events)] --> B[Read / decode]
    B --> C{Validate}
    C -->|Invalid| X[(Error sink: quarantine / DLQ)]
    C -->|Valid| D[Normalize and deduplicate events]
    D --> E[Filter PAID status]
    E --> F[Group by day and customer]
    F --> G[Aggregate amount]
    G --> H[(Result sink: daily_revenue)]
    G --> I[Reconciliation and operational metrics]
```

In the diagram, `source` provides records, the rectangles are `stage`s, and both storage locations for results and errors are `sink`s. Arrows represent **the data contract passed between steps**, not merely function call order.

This example carries an important business assumption: each `PAID` event represents a payment amount to be counted once. If the system emits multiple `PAID` events for the same payment, a payment transaction identifier key or update rule is required; you cannot simply sum every record with status `PAID`.

### Three Perspectives to Separate

| Perspective | Question to Answer | Example |
|---|---|---|
| **Logical** | Which data passes through which transformations? | Validate → normalize → filter → aggregate |
| **Physical** | Where do the data and tasks actually run? | Files on object storage, Java job, database table |
| **Operational** | How are progress, errors, and recovery managed? | Offset, checkpoint, retry, invalid-record alerts |

A correct logical diagram is not enough to run reliably. The design must connect all three perspectives.

## 3. Source: Clearly Describe Where Data Comes From

A **Source** is the interface that brings data into the pipeline; it can be bounded data or an unbounded stream of events with no known end.

| Source Type | Common Unit of Reading | Risks to Design For |
|---|---|---|
| CSV/JSON/Parquet files | File, line, or data block | Incomplete files, duplicate files, format errors, schema changes |
| Database | Snapshot or cursor-based records | Inconsistent snapshots, concurrent updates, DB overload |
| External API | Result page, cursor | Rate limits, timeouts, missing/duplicate pagination |
| Message broker (e.g., Kafka) | Message with partition and offset | Duplicate delivery, cross-partition ordering skew, read progress |
| CDC (change data capture) | Data change events | Initial snapshot, updates/deletes, per-key ordering |

For each source, document a **source contract**:

- **Format and schema:** field names, data types, required fields, version, how `null` is represented, currency unit, timezone.
- **Identifiers:** `eventId`, `orderId`, business keys, and duplicate detection rules.
- **Read boundary:** which files, which time range, which `offset`/`cursor`, snapshot at which point in time.
- **Time semantics:** `eventTime` is when the event occurred; `ingestionTime` is when the system received it. The two timestamps can differ.
- **Input guarantees:** whether records can arrive late, repeat, arrive out of order, or be updated.
- **Scale:** records per day, byte volume, peak rate, growth rate, and read limits.

For example, `amount = 120000` is ambiguous without `currency = VND`; `2026-11-27 00:10` is also ambiguous without specifying a timezone. Do not leave each `stage` to guess the meaning of source data.

Reading from a source should be separated from business logic: an *adapter* is responsible for reading, decoding, and emitting typed records; downstream stages process data without needing to know whether it came from CSV or a message broker. This makes the flow easier to test and allows swapping sources with minimal impact on logic.

## 4. Processing Stage: One Contract per Stage

A stage should have a behavior-based name, clearly described inputs/outputs, and a strategy for handling invalid records. Below are common stages in `DATA_PROCESSING`:

| Stage | Example Input → Output | Design Notes |
|---|---|---|
| Decode and validate | JSON → `OrderEvent`, invalid record → quarantine | Distinguish syntax errors from business rule errors |
| Normalize | `" paid "` → `"PAID"`; trimmed customer ID | Specify locale, timezone, units of measure |
| Filter | Keep only successful payment events | Can reduce record count; clearly state which records are excluded |
| Transform (`map`) | Event → reporting-shaped record | Prefer deterministic, side-effect-free functions |
| Join / enrich | Order + customer info → enriched record | Choose join key, handle missing data and effective time |
| Group and aggregate | `(day, customer)` → total amount | Requires retaining state across records; watch for duplicates |
| Sort / partition | By `customerId`, `eventTime` | Ordering may only be guaranteed within each partition |
| Format output | Aggregated result → table row | Choose unique key, numeric types, and write rules |

In real flows, `filter` may exclude valid records because they are **outside the reporting target**, whereas `validate` identifies records that **violate the contract**. Do not merge both reasons into a single "skipped" counter, as that destroys reconciliation capability.

### Stateful and Stateless Stages

`trim`, uppercasing, checking required fields, and mapping one record to one new record are typically **stateless**: the output depends only on the current input and the processing rules. In contrast, deduplication, multi-record joins, counting, `groupingBy`, or windowed sums are **stateful**: data must be retained across processing steps.

For a stateful stage, answer upfront:

1. **What is the state key:** `eventId`, `customerId`, or `(customerId, day)`?
2. **Where is state stored:** process memory, database, or distributed state store?
3. **How long does it live:** a single batch run, until window close, or by TTL?
4. **How is it recovered:** re-reading source data, checkpoint, changelog, or snapshot?
5. **Late/updated/deleted inputs:** update old results, emit compensating records, or route to a reconciliation flow?

Failing to design state upfront easily leads to wrong totals after restarts, excessive memory consumption, or inability to handle late-arriving events.

### Joins Require a Time Assumption

Suppose an order has a `customerId` and needs the customer tier (`tier`) added. In batch, you can join events against a customer table at a defined snapshot. In streaming, a customer's `tier` can change: the pipeline must choose either **the current value at processing time** or **the value effective at `eventTime`**. Both options are valid for different business needs, yet they can produce different results. Clearly document the join rule, key, handling of unmatched records, and lookup data version.

## 5. Sink: Define How the "Correct Result" Is Written

A **Sink** is the destination receiving processed data: relational table, analytical warehouse, report file, cache, search index, new topic, or alerting system. A single pipeline can have multiple sinks: **business results**, **error records**, **metrics/reconciliation**.

Sink design must define:

| Decision | Question | Example for `daily_revenue` |
|---|---|---|
| Result type | Append events or current snapshot? | Latest total per `(day, customerId)` |
| Write key | What uniquely identifies a row? | Primary key `(day, customer_id)` |
| Write mode | Insert, append, upsert, or partition replace? | Upsert by primary key |
| Accuracy | Can it tolerate duplicate events or late writes? | Re-writing a result does not double revenue |
| Atomicity | When writing multiple rows, how are partial failures handled? | Transaction or partition/batch commit |
| Consumption contract | What numeric type, freshness, and timezone do readers expect? | `DECIMAL`, UTC date, updated after each run |
| Maintenance | How are retention, backfill, and access control handled? | Retain history and support controlled reruns |

**Idempotency** means executing the same operation with the same input multiple times still produces the same resulting state as executing it once. For example, `UPSERT daily_revenue SET total = 150000` by a stable key can be idempotent; `UPDATE daily_revenue SET total = total + 150000` will add repeatedly on retry. Even with upsert, computed totals can still be wrong if the source contains unhandled duplicate records.

**Do not equate successful processing with successful writing.** If results have been written to the sink but read progress has not yet been acknowledged, the next run may re-read the same records. Achieving *end-to-end exactly-once* requires coordination across source, state, and sink (such as transactions or checkpoint/sink support); it does not happen automatically just because a Java Stream runs once.

## 6. Designing Contracts Between Steps

A `contract` keeps code, data, and testing aligned on meaning. For the order flow, we can specify:

| Boundary | Minimum Data | Invariant to Preserve | Where Do Errors Go? |
|---|---|---|---|
| Source → validate | `eventId`, `orderId`, `customerId`, `occurredAt`, `status`, `amount`, `currency` | May arrive duplicated or out of order; data not yet trusted | Unparseable records → error sink |
| Validate → normalize | Typed record with required fields | Non-negative amount; valid timestamp; supported currency | Quarantine with reason code |
| Normalize → filter | Uppercased status, trimmed IDs | `eventId` used to identify duplicate events | Duplicate records counted separately |
| Filter → aggregate | Only `PAID` entries to count | Consistent UTC date rule; same currency unit | Processing errors logged and alerted |
| Aggregate → sink | `(day, customerId, total)` | Total uses `BigDecimal`, stable write key | Bounded retries; then alert/investigate |

Several end-to-end invariants require special verification:

- **Do not silently convert units:** if multiple currencies arrive, aggregate per `currency` or convert using an exchange rate with a defined source and effective time; never add VND and USD directly.
- **Do not lose lineage:** keep `eventId`, timestamp, and source through stages needed for reconciliation, or store an equivalent traceability reference.
- **Do not drop errors silently:** records read must reconcile with accepted, legitimately filtered, deduplicated, and rejected counts; note that one-to-many joins can increase record counts, so compare at each boundary.
- **Do not change time semantics implicitly:** a date in UTC can differ from a date in Vietnam time (`Asia/Ho_Chi_Minh`); pick one business timezone and use it consistently.

## 7. Batch Example with Java Collections and the Stream API

The Java 17 example below simulates a source already decoded into `List<OrderEvent>`. The code separates validation/normalization/deduplication, then uses the Stream API to filter, group, and aggregate. `System.out.printf` only simulates writing to a sink; a production system must use a repository or writer with explicit keys and commit rules.

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import java.util.stream.Collectors;

public class OrderFlowExample {
    record OrderEvent(
        String eventId,
        String orderId,
        String customerId,
        Instant occurredAt,
        String status,
        BigDecimal amount,
        String currency
    ) {}

    record DailyKey(LocalDate day, String customerId) {}

    public static void main(String[] args) {
        // SOURCE: sample data already decoded into Java types.
        List<OrderEvent> source = List.of(
            new OrderEvent("ev-1", "ord-1", "c-01",
                Instant.parse("2026-11-27T01:00:00Z"), " paid ",
                new BigDecimal("120000"), "VND"),
            new OrderEvent("ev-2", "ord-2", "c-01",
                Instant.parse("2026-11-27T03:00:00Z"), "PAID",
                new BigDecimal("30000"), "VND"),
            new OrderEvent("ev-2", "ord-2", "c-01",
                Instant.parse("2026-11-27T03:00:00Z"), "PAID",
                new BigDecimal("30000"), "VND"), // duplicate event
            new OrderEvent("ev-3", "ord-3", "c-02",
                Instant.parse("2026-11-27T04:00:00Z"), "PENDING",
                new BigDecimal("10000"), "VND"),
            new OrderEvent("ev-4", "ord-4", "c-02",
                Instant.parse("2026-11-27T05:00:00Z"), "PAID",
                new BigDecimal("-10000"), "VND") // contract violation
        );

        // STAGE 1: validate, normalize, detect duplicate events.
        List<OrderEvent> normalized = new ArrayList<>();
        List<OrderEvent> rejected = new ArrayList<>();
        Set<String> seenEventIds = new HashSet<>();
        int duplicates = 0;

        for (OrderEvent e : source) {
            if (e.eventId() == null || e.eventId().isBlank()
                    || e.orderId() == null || e.orderId().isBlank()
                    || e.customerId() == null || e.customerId().isBlank()
                    || e.occurredAt() == null || e.status() == null
                    || e.amount() == null || e.amount().signum() < 0
                    || e.currency() == null
                    || !"VND".equalsIgnoreCase(e.currency().strip())) {
                rejected.add(e);
                continue;
            }

            String eventId = e.eventId().strip();
            if (!seenEventIds.add(eventId)) {
                duplicates++;
                continue;
            }

            normalized.add(new OrderEvent(
                eventId,
                e.orderId().strip(),
                e.customerId().strip(),
                e.occurredAt(),
                e.status().strip().toUpperCase(Locale.ROOT),
                e.amount(),
                "VND"
            ));
        }

        // STAGE 2: filter then aggregate. Sum VND currency only.
        Map<DailyKey, BigDecimal> dailyTotals = normalized.stream()
            .filter(e -> "PAID".equals(e.status()))
            .collect(Collectors.groupingBy(
                e -> new DailyKey(
                    e.occurredAt().atZone(ZoneOffset.UTC).toLocalDate(),
                    e.customerId()
                ),
                Collectors.reducing(
                    BigDecimal.ZERO, OrderEvent::amount, BigDecimal::add
                )
            ));

        // SINK (illustration): in production use UPSERT by (day, customerId).
        dailyTotals.forEach((key, total) -> System.out.printf(
            "UPSERT day=%s customer=%s totalVnd=%s%n",
            key.day(), key.customerId(), total.toPlainString()
        ));
        System.out.printf("Rejected=%d, duplicates=%d%n",
            rejected.size(), duplicates);
    }
}
```

With the sample input, the sink prints a total of **150000 VND** for customer `c-01` on `2026-11-27` UTC, along with `Rejected=1, duplicates=1`. The `PENDING` record is valid but does not contribute to revenue; the negative-amount record is rejected, and the duplicate `ev-2` is not added again.

Several **intentional** limitations of this example:

- `HashSet` deduplicates only within a single run and does not survive restarts. Streaming requires a state store, TTL/checkpoint, or durable unique key per the source contract.
- `eventId` identifies replayed messages; if two events with different IDs represent the same payment, an additional payment transaction key must be defined to avoid double-counting.
- `List` holds all data in memory, which is unsuitable for very large files or unbounded streams. For large batches, read in chunks or use an out-of-core processing engine; for streaming, use bounded state/windows.
- The example does not handle refunds, post-payment order cancellations, retroactive status changes, or currency conversion. Those cases must be modeled via adjustment events, updates, or appropriate recomputation.
- `System.out` is not a database sink; when integrating in production, verify transactions, retries, idempotency, and reconcilability.

## 8. The Same Logical Flow in Batch, Streaming, and Distributed Processing

| Aspect | Batch | Streaming | Distributed (Batch or Streaming) |
|---|---|---|---|
| Data boundary | Bounded set by file/run period | Continuous stream with no known end | Data and tasks partitioned across multiple nodes |
| Aggregation approach | Over the run's dataset | Over windows or updated state tables | Requires key-based partitioning and merging partial results |
| Progress | Job ID, processed files/partitions | Offset, checkpoint, watermark | Per task/partition with coordinated checkpoints |
| Reprocessing | Rerun period with controlled overwrite/upsert | Replay messages, restore state | Avoid double-counting when tasks retry or migrate across nodes |
| Key risks | Data too large, mid-job failure | Late arrival, backpressure, state growth | Shuffle, skew, ordering, partial failures |

**Batch:** If running a nightly revenue report, choose a clear data boundary such as `occurredAt` within the UTC day and record `runId`. You must handle cases where yesterday's orders are updated after the run: recompute the affected partition/day or emit adjustment events.

**Streaming:** Suppose every event updates total revenue immediately. If daily results are needed, you must define daily windows and finalization conditions. A `watermark` is a mechanism to estimate event-time progress; it helps decide when a window has sufficient data, though it does not guarantee all prior events have arrived. Events arriving past the acceptance threshold need an explicit policy: update results, route to a late-event stream, or reconcile via batch.

**Distributed:** Records for the same `(day, customerId)` usually must be routed to the same place maintaining the sum state; improper partitioning can produce multiple unmerged partial totals. A highly skewed partition key (one customer generating most events) causes **skew**, slowing down a single node and reducing overall throughput. Distributed execution also requires attention to task retries after failures, shuffles, and ordering limits.

## 9. Paths for Errors, Load Congestion, and Late Data

To make a pipeline operable, draw **error paths** right in the design:

```mermaid
flowchart TD
    A[Read record] --> B{Is record valid?}
    B -->|No| C[(Quarantine + error code + lineage)]
    B -->|Yes| D[Business processing]
    D --> E{Sink write succeeded?}
    E -->|Yes| F[Acknowledge progress / checkpoint]
    E -->|Transient error| G[Bounded retry + backoff]
    G --> E
    E -->|Unrecoverable / threshold exceeded| H[(Store error + alert)]
```

The diagram shows the logical decision order without prescribing a single commit protocol. Checkpointing or acknowledging offsets must occur only after meeting the write guarantees chosen by the system; the exact coordination mechanism depends on the source and sink.

### Classify Errors to Handle Them Properly

- **Invalid data:** missing fields, schema mismatch, unsupported currency. Save the original record (or safe reference), error code, and metadata for later correction or replay.
- **Transient infrastructure errors:** DB timeout, network blip, slow broker. Bounded retry with backoff and jitter; never retry indefinitely and stall the entire flow.
- **Logic or invariant errors:** unexpected negative total, join producing unexpected row counts, reconciliation discrepancy. Log and alert; decide whether to halt the job or quarantine data depending on severity.

**Backpressure** occurs when the incoming data rate exceeds processing/writing capacity. For instance, a source receives 10,000 events/sec while the sink can only write 3,000 events/sec over a sustained period; queues or state will grow. Countermeasures include throttling read rates, batch writes, scaling sink capacity, proper partitioning, and monitoring queue lag. Do not handle it by silently dropping business events.

**Failure recovery:** you must know the replayable unit (`file`, `partition`, `offset`), the location of saved state, and what data has already been written to the sink. On rerun, results must be verifiable, especially in stateful stages.

## 10. Design Verification and Runtime Observability

Metrics should be attached to **stage boundaries** and measured over the same period/unit. For example:

| Metric / Check | Meaning | Action on Anomaly |
|---|---|---|
| `records_read`, `records_valid`, `records_rejected` | Records read and validation outcomes | Investigate rising invalid-record rate |
| `records_duplicate`, `records_filtered` | Distinguish replays from business filtering | Review event keys or filter conditions |
| Group count, total amount, transaction count | Reconcile data products | Compare against independent sources and prior periods |
| Processing latency, sink latency | Measure per-stage latency | Identify bottleneck step |
| Consumer lag / backlog | Is source arriving faster than processing capacity? | Throttle load or scale the bottleneck |
| Checkpoint age, retry count, DLQ size | Health of recovery and error handling | Alert, perform controlled replay |
| Event-time lateness, late records | Delay relative to window/watermark | Adjust late-data policy |

When testing, prepare at least these cases: valid data; missing required fields; duplicate `eventId`; excluded status; different timezone near midnight; out-of-order events; retry after sink write; late-arriving events; multiple records with the same key; empty source; and join records without a match. For batch, compare the result of running the same data a second time against the first run to detect erroneous additive writes.

Count-based reconciliation must also understand each transformation: `filter` reduces records, `flatMap` or one-to-many joins can increase records, and `groupBy` collapses many records into fewer groups. Therefore, you cannot demand equal row counts across all stages; define expectations at each boundary.

## 11. Process for Designing a New Pipeline

1. **Specify required outputs:** which metrics, who uses them, target freshness, time scope, and exact business definitions.
2. **List sources and source contracts:** location, schema, keys, timestamps, frequency, load limits, replay capability.
3. **Draw the logical flow:** what each stage does; which streams are filtered, rejected, or joined; mark stateful stages.
4. **Choose sinks and write contracts:** table or message, result key, append/upsert, update rules, and retry tolerance.
5. **Decide execution mode:** batch or streaming; if distributed, select partition keys and state merge strategy; define watermarks/TTL where needed.
6. **Design errors and recovery:** quarantine, retries, checkpoints, replay, backfill, and reconciliation.
7. **Write a small sample dataset and verify:** test duplicates, late arrivals, schema errors, join misses, and restarts before scaling up.

The minimum output of the design phase should include: a source → stages → sinks diagram; schemas/contracts at each boundary; a list of business assumptions; state and time decisions; write semantics; and a verification dataset.

## 12. Practice Exercise

A system receives two sources: `orders` containing orders and `payments` containing payment transactions. It needs to generate a daily successful payment revenue report by customer region; data can arrive up to 48 hours late, `payments` can be replayed, and customer region information can change.

Design a source → stages → sinks diagram, then answer:

1. Which key joins orders with payments? Can a single order have multiple payments?
2. Which key is needed to deduplicate payments, and how long should deduplication state be retained?
3. Is customer region taken as of payment time or from current data?
4. Which timezone defines the daily reporting window? After 48 hours, are late events updated or routed to a reconciliation process?
5. When the sink has written results but the job crashes before checkpointing, what mechanism prevents doubling revenue?
6. Which metrics prove that results are explainable and traceable back to source records?

A good design does more than get the syntax of `filter`, `map`, `join`, or `collect` right. It also specifies where data originates, what each stage guarantees, how results are written, and how the entire flow responds when data or infrastructure deviates from expectations.
