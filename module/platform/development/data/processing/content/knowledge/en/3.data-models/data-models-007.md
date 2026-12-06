# Data Occurrence Time vs. Ingestion Time

In a **DATA_PROCESSING** pipeline, two records can arrive at the system in a different order from when they actually occurred. For example, an order is placed at 10:00:58, yet due to flaky networking only reaches the server at 10:01:12. If revenue is computed by the minute received, this order lands in minute 10:01; if computed by the minute placed, it belongs to minute 10:00.

This is a core issue of the **Data Models** chapter: data must carry enough temporal context so normalization, filtering, transformation, grouping, joins, and aggregation yield business-accurate results. Distinguishing **occurrence time** (*event time*) from **receipt time** (*ingestion time*) also shapes how you design batch jobs, streaming pipelines, time windows, state, late-data handling, and verification across Java Collections, the Stream API, or distributed systems.

## 1. Three Common Kinds of Time in Pipelines

| Concept | Meaning | Order example | Typically recorded by |
|---|---|---|---|
| **Event time** | When the event actually happened in business terms | Customer placed order at **10:00:58** | Device, source system, or business service |
| **Ingestion time** | When a defined ingestion boundary accepted/received the event | Gateway received order at **10:01:12** | Gateway, broker, ingestion service |
| **Processing time** | When an operator or process actually executes on the event | Worker started summing at **10:01:17** | Running processing stage |

You may also need **`committedAt`/`publishedAt`**: when results were successfully persisted and made visible to consumers. It is not synonymous with processing time.

```text
Business source                Ingestion                       Processing                 Published
       |                           |                              |                         |
       v                           v                              v                         v
  10:00:58                    10:01:12                       10:01:17                  10:01:20
 occurredAt                  receivedAt                    processedAt                 committedAt
     |<------ arrival delay ------>|<----- queue wait ----->|<--- process & commit --->|
     |<----------------------------- end-to-end event-to-result delay ------------------->|
```

In the timeline above, the intervals are:

- Delay from occurrence to ingestion: **14 seconds**.
- Time from ingestion to processing start: **5 seconds**.
- Time from processing start to commit: **3 seconds**.
- Total latency from occurrence to result: **22 seconds**.

These numbers are illustrative. In real systems, timestamps from multiple devices can suffer clock skew. Thus `receivedAt - occurredAt` is the **timestamp-observed delay**, not necessarily the exact physical network latency if source and receiver clocks are unsynchronized.

### Avoid Confusing with Database Row Creation Timestamps

A table having `created_at` and `updated_at` does not guarantee it has event time. `created_at` may record when the server **wrote the row**, not when the customer actually placed the order. Similarly, Kafka/broker timestamps can reflect producer creation time or broker append time depending on configuration. Always document the **source and meaning** of every time field.

## 2. Why Does the Same Dataset Produce Different Results?

Suppose four events carry order amounts. All times in the table are on **29/11/2026**, time zone **Asia/Ho_Chi_Minh (UTC+07:00)**:

| ID | Occurred (event time) | Received (ingestion time) | Amount | Event minute | Ingestion minute |
|---|---|---|---:|---|---|
| E1 | 10:00:55 | 10:00:57 | 100 | 10:00 | 10:00 |
| E2 | 10:00:58 | 10:01:12 | 200 | 10:00 | 10:01 |
| E3 | 10:01:08 | 10:01:09 | 300 | 10:01 | 10:01 |
| E4 | 10:00:40 | 10:01:45 | 50 | 10:00 | 10:01 |
| **Total** | | | **650** | | |

Grouped by **event time**, 10:00 revenue is `100 + 200 + 50 = 350` and 10:01 is `300`.

Grouped by **ingestion time**, 10:00 is `100` and 10:01 is `200 + 300 + 50 = 550`.

Both totals sum to **650** across the entire dataset, yet they answer **two different questions**:

- "How much order value did customers actually place per minute?" → choose **event time**.
- "How much order value did the system ingest per minute?" → choose **ingestion time**.

Never swap one field for the other merely because one is easier to obtain. Simply changing the grouping timestamp alters revenue dashboards, KPI reports, and time-based anomaly detection.

## 3. Designing Record Schemas Carrying Time Information

An event schema with minimal required temporal metadata:

```json
{
  "eventId": "order-5831-created-v1",
  "eventType": "ORDER_CREATED",
  "source": "checkout-service",
  "schemaVersion": 1,
  "occurredAt": "2026-11-29T10:00:58+07:00",
  "receivedAt": "2026-11-29T03:01:12Z",
  "orderId": "order-5831",
  "amount": "200.00",
  "currency": "VND"
}
```

Above, `occurredAt` and `receivedAt` represent distinct absolute instants; `10:00:58+07:00` equals `03:00:58Z`. Time strings should carry explicit offsets or UTC. Never emit ambiguous strings like `2026-11-29 10:00:58` without an explicit time zone convention.

| Field | Purpose | Recommended rule |
|---|---|---|
| `eventId` | Identify event for reconciliation and deduplication | Keep stable when redelivering the same event |
| `occurredAt` | Support business-time calculations | Sourced as defined in the data contract |
| `receivedAt` | Measure ingest lag and pipeline entry order | Stamped at a specific ingest boundary; on replay retain initial receipt time if contract requires |
| `processedAt` (optional) | Observe processing stage execution time | Can differ per stage; never silently replace event time |
| `source` / `schemaVersion` | Track origin, format, and timestamp reliability | Supports control when sources upgrade or alter schemas |
| `orderId` / business key | Joins, business deduplication, or state updates | Never equate order key with single-event ID |

**Keep timestamp meanings consistent:**

1. Pinpoint which business milestone marks occurrence: checkout confirmation, transaction commit, or sensor measurement. Do not mix milestones for the same event type.
2. Stamp `receivedAt` at a **specific boundary**: API gateway, broker ingress, or engine input. Across multi-hop pipelines, use hop-specific names like `gatewayReceivedAt`, `brokerReceivedAt`, and `workerReceivedAt`.
3. On retry/replay, never overwrite `occurredAt` with current wall time. To log a new delivery attempt, use a separate field (`replayedAt` or `attemptReceivedAt`) and preserve historical timestamps for lineage.
4. If a source lacks a reliable event timestamp, document an explicit fallback policy or `eventTimeUnknown` state. Never silently set `occurredAt = receivedAt` and claim it is accurate business time.
5. Validate format, plausible bounds, event version order, and future-dated timestamps. A record with event time after `receivedAt` is **not always invalid**: clock skew or scheduled tasks can cause it; apply business-based validation rules.
6. Store instants with explicit timezone/offset or UTC at system boundaries; convert to business time zones only for display or calendar-date/hour assignment.

### Time Does Not Replace Identity Uniqueness

One order can have multiple events—`ORDER_CREATED`, `ORDER_PAID`, and `ORDER_CANCELLED`—with different event times. Using `orderId` alone to deduplicate all of them drops valid events. Define an event identifier (such as `eventId`), source version or sequence number, and rules for applying state when events arrive out of order.

## 4. Applying in Java Collections and the Stream API

The Java 17 example below illustrates the same list grouped two ways. `Instant` represents absolute instants, and `BigDecimal` keeps monetary amounts in exact decimal form instead of `double`:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.ZoneId;
import java.time.temporal.ChronoUnit;
import java.util.List;
import java.util.Map;
import java.util.NavigableMap;
import java.util.Objects;
import java.util.TreeMap;
import java.util.function.Function;
import java.util.stream.Collectors;

public class EventTimeVsIngestionTime {
    record OrderEvent(
            String eventId,
            Instant occurredAt,
            Instant receivedAt,
            BigDecimal amount) {

        OrderEvent {
            Objects.requireNonNull(eventId);
            Objects.requireNonNull(occurredAt);
            Objects.requireNonNull(receivedAt);
            Objects.requireNonNull(amount);
        }
    }

    static NavigableMap<Instant, BigDecimal> sumByMinute(
            List<OrderEvent> events,
            Function<OrderEvent, Instant> timestamp) {

        return events.stream()
                .collect(Collectors.groupingBy(
                        event -> timestamp.apply(event)
                                .truncatedTo(ChronoUnit.MINUTES),
                        TreeMap::new,
                        Collectors.reducing(
                                BigDecimal.ZERO,
                                OrderEvent::amount,
                                BigDecimal::add)));
    }

    static void printResult(NavigableMap<Instant, BigDecimal> totals) {
        ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");
        totals.forEach((minute, sum) ->
                System.out.printf("%s -> %s%n",
                        minute.atZone(zone), sum));
    }

    public static void main(String[] args) {
        List<OrderEvent> events = List.of(
                new OrderEvent("E1", Instant.parse("2026-11-29T03:00:55Z"),
                        Instant.parse("2026-11-29T03:00:57Z"),
                        new BigDecimal("100")),
                new OrderEvent("E2", Instant.parse("2026-11-29T03:00:58Z"),
                        Instant.parse("2026-11-29T03:01:12Z"),
                        new BigDecimal("200")),
                new OrderEvent("E3", Instant.parse("2026-11-29T03:01:08Z"),
                        Instant.parse("2026-11-29T03:01:09Z"),
                        new BigDecimal("300")),
                new OrderEvent("E4", Instant.parse("2026-11-29T03:00:40Z"),
                        Instant.parse("2026-11-29T03:01:45Z"),
                        new BigDecimal("50"))
        );

        Map<Instant, BigDecimal> byEventTime =
                sumByMinute(events, OrderEvent::occurredAt);
        Map<Instant, BigDecimal> byIngestionTime =
                sumByMinute(events, OrderEvent::receivedAt);

        System.out.println("By event time:");
        printResult(sumByMinute(events, OrderEvent::occurredAt));

        System.out.println("By ingestion time:");
        printResult(sumByMinute(events, OrderEvent::receivedAt));
    }
}
```

Output by local minute (date and time zone omitted for readability):

```text
By event time:
10:00 -> 350
10:01 -> 300

By ingestion time:
10:00 -> 100
10:01 -> 550
```

The snippet uses `Instant.truncatedTo(MINUTES)` to create fixed minute buckets; this is **grouping over an already-complete list**. In a live continuous stream, `groupingBy` over current elements does not address **when to close windows**, **late-arriving data**, or **updating published results**. The following sections cover temporal contracts for streaming.

Additionally, the example assumes valid inputs and no duplicate `eventId`s. Production pipelines must validate schemas, distinguish refunds/adjustments, and deduplicate or apply state updates per semantics before summing.

## 5. Event-Time Windows vs. Ingestion-Time Windows

A 1-minute **tumbling window** (non-overlapping) consists of half-open intervals:

```text
[10:00:00, 10:01:00)
[10:01:00, 10:02:00)
[10:02:00, 10:03:00)
```

A timestamp equal to **10:01:00** belongs to **[10:01, 10:02)**, not the preceding window. Maintain this `[start, end)` convention consistently across batch, streaming, and tests.

For E2 occurring at **10:00:58** and arriving at **10:01:12**:

- **Event-time window:** [10:00, 10:01).
- **Ingestion-time window:** [10:01, 10:02).
- **Processing-time window:** depends on execution; if the worker runs at 10:01:17 it also falls in [10:01, 10:02), yet under heavy backlog it can slip into later minutes.

### Pick the Clock That Matches the Question

| Problem | Appropriate timestamp | Reason |
|---|---|---|
| Hourly revenue when customers order | Event time | Reflects actual transaction time |
| Messages received by broker per minute | Broker ingestion time | Measures broker ingest load |
| Queue wait time and consumer capacity | Ingestion + processing/commit timestamps | Measures bottlenecks and lag |
| Sensor readings by measurement time | Device event time, with reliability policy | Preserves actual measurement sequence |
| Worker tasks completed per minute | Processing/commit time | Reflects execution throughput |
| End-of-day reconciliation by business date | Event time and agreed business time zone | Prevents late delivery from shifting dates |

Be careful with **local calendar dates**. Business day 29/11/2026 in Vietnam runs from `2026-11-28T17:00:00Z` to just before `2026-11-29T17:00:00Z`. Using `Instant.truncatedTo(DAYS)` in UTC for a "Vietnam daily" report misplaces day boundaries. Convert via `instant.atZone(ZoneId.of("Asia/Ho_Chi_Minh")).toLocalDate()` before grouping.

In time zones with daylight saving time (DST), a local calendar day can be 23 or 25 hours long; calendar-day windows must follow time zone rules rather than assuming every day is 86,400 seconds.

## 6. Out-of-Order and Late-Arriving Data

Network delays, offline sync, retries, buffers, partitioning, and load shifts cause **receipt order** to differ from **occurrence order**:

```text
Occurrence order:   E4 (10:00:40) -> E1 (10:00:55) -> E2 (10:00:58) -> E3 (10:01:08)
Ingestion order:    E1 (10:00:57) -> E3 (10:01:09) -> E2 (10:01:12) -> E4 (10:01:45)
```

Distinguish two concepts:

- **Out of order:** a record carries an event time earlier than some records already observed.
- **Late event:** a record arrives after the engine's event-time progress threshold or window-closing policy. "Lateness" depends on **watermarks/windows/lateness policies**, not solely on the seconds in `receivedAt - occurredAt`.

An event delayed 1 minute in transit might still arrive before its window closes. Conversely, on a stream with a fast-advancing watermark, a record delayed only a few seconds can arrive after its window result was finalized.

### What Is a Watermark?

A **watermark** expresses the engine's estimate of event-time progress: once the watermark reaches `T`, the engine generally treats events with event time earlier than `T` as late relative to declared progress. It **does not prove** that no older events are still in flight.

An illustrative strategy for sources with bounded out-of-orderness is:

```text
watermark ≈ max_event_time_observed - out_of_order_bound
```

For example, if the engine has observed a maximum event time of **10:05:00** with a configured **30-second** out-of-order bound, the watermark is roughly **10:04:30**. For window `[10:03:00, 10:04:00)`, whose end is 10:04:00, the engine can begin finalizing when the watermark reaches or passes end. Window `[10:04:00, 10:05:00)` has not reached its closing mark yet under this watermark.

An event occurring at **10:03:58** arriving afterward may be treated as **late** for `[10:03, 10:04)`. How it is handled depends on allowed-lateness settings, retained window state, and output update support.

The formula above is only a **simple heuristic**, not a universal rule across all streaming engines. In multi-partition systems, output watermarks are affected by the slowest partition, skewed data, idle sources, checkpoints, and watermark-combining policies. One idle partition with no events can stall window outputs across the whole pipeline unless idle-partition detection is configured.

### Watermark vs. Allowed Lateness

- **Out-of-order bound** helps the engine estimate event-time progress and decide when to emit watermark-triggered results.
- **Allowed lateness** is an extra grace period during which *some frameworks* keep window state and accept late events to update emitted results. Exact semantics, reference points, and defaults depend on the framework.
- **State retention/TTL** dictates how long window state survives; evicting too early prevents updating results for subsequent arrivals.

Examples of business policy trade-offs:

| Late-data policy | Benefit | Cost or trade-off |
|---|---|---|
| Drop after window close, emit metric | Simple; bounded time and state | Historical metrics may undercount |
| Route to side output/dead-letter for reconciliation | No silent data loss; auditable | Requires separate catch-up pipeline |
| Update past aggregates on valid late events | More complete historical data | Sink must support upsert/retraction; consumers see revised values |
| Wait longer before finalizing | Fewer revisions and drops | Higher end-to-end latency; longer state retention |

When accurate financial reporting is the goal, emit **provisional** near-real-time results and **reconcile/finalize** via batch. Clearly publish `provisional`/`final` status and when figures can still change.

## 7. Choosing Event Time and Ingestion Time in Batch, Streaming, and Distributed Systems

### Batch: Re-reading Historical Data

Batch jobs operate on finite inputs, allowing grouping by event time once a complete snapshot is read. However, "complete" must be defined: a batch running at 00:05 for yesterday's totals may miss offline transactions synced at 03:00.

A sound reconciliation design includes:

1. **Business date** derived from `occurredAt` and the agreed time zone.
2. **Input watermark or ingestion cutoff**: e.g., taking only events ingested before snapshot freeze time. This cutoff differs from business-date boundaries.
3. **Historical catch-up policy**: late arrivals for past days require partition re-runs, upserts, or adjustment entries.
4. **Deduplication and idempotency**: re-running the same snapshot never doubles revenue.
5. **Atomic publication**: mark a report version complete only after committing.

**Example:** an order placed at 23:59 on 28/11 arrives at 00:03 on 29/11. The 28/11 revenue report attributes it by occurrence date; the 29/11 ingestion-load report counts its arrival at 00:03.

### Streaming: Backpressure Must Not Rewrite the Past

A worker slowed by downstream congestion might process at 10:05 events that occurred at 10:00. Using processing time for windowing shifts results into 10:05 purely due to infrastructure lag.

With event-time processing, occurrence timestamps remain intact inside each record, while the engine relies on watermarks and late-data policies to balance **result accuracy** against **publication latency** and **state resource usage**.

### Distributed: Local Order Is Not Global Order

Partitions receive and process events in parallel. Increasing order within one partition does not guarantee global ordering across the system. Timestamps alone also cannot prove **causality** across sources with independent clocks.

To join two streams on event time, define a clear contract:

- Which join key? E.g. `orderId`—never join merely by timestamp proximity.
- What maximum time skew is permitted? E.g. payments match orders within 10 minutes in event time.
- Which side can arrive first? How long must state be retained for each side?
- What happens when one side arrives too late or never arrives?
- How do retractions/updates to prior results and deduplication interact with the sink?
- Do both sources' watermarks and watermark coordination preserve the ability to match valid records?

Many streaming engines advance joined-operator watermarks according to the slower input branch. This creates state-retention and latency risks; verify exact behavior in your chosen framework before production deployment.

## 8. A Verifiable Temporal Data Contract

An illustrative contract for orders; this is a **requirements specification template**, not directly executable configuration for the Java Stream API:

```yaml
dataset: order-events
event_identity: eventId
time_fields:
  event_time:
    name: occurredAt
    format: ISO-8601 with explicit offset
    meaning: order accepted by checkout service
    origin: source_business_service
  ingestion_time:
    name: receivedAt
    meaning: first successful acceptance at ingest gateway
    clock: gateway_clock
    preserve_on_replay: true
business_calendar:
  timezone: Asia/Ho_Chi_Minh
window:
  time_basis: event_time
  type: tumbling
  size: 1m
  interval_convention: "[start,end)"
streaming_policy:
  max_expected_out_of_order: 30s
  late_event_handling: side_output_and_reconcile
  watermark_strategy: configured_per_source_and_partition
quality_policy:
  missing_event_time: quarantine
  duplicate_event_id: deduplicate
  timestamp_in_future: validate_against_source_clock_policy
  rejected_records: count_and_audit
output:
  aggregation: sum_amount_by_event_minute
  revision_semantics: explicit_version_or_upsert
```

Never pick an arbitrary `max_expected_out_of_order: 30s` and assume it holds. Measure actual arrival delay distributions and inspect sources for offline devices, network outages, backlogs, or replays. This document uses **30 seconds only as an example**; operational telemetry dictates the final parameter.

One point to state explicitly: "gateway timestamps" and "device timestamps" carry different trust levels. If a source sends a wrong year or a future timestamp, feeding it directly into watermark calculation can advance watermarks prematurely, closing windows and dropping valid events. Bound clock skew, retain raw values for investigation, and handle timestamps according to source reliability.

## 9. Measuring Latency, Freshness, and Timestamp Quality

For each event carrying `occurredAt`, `receivedAt`, and `committedAt`:

```text
ingestion_delay    = receivedAt  - occurredAt
processing_delay   = committedAt - receivedAt
end_to_end_delay   = committedAt - occurredAt
```

These formulas express relationships between timestamps and do not by themselves guarantee precision across machines. For elapsed duration within a single process, use a monotonic clock such as `System.nanoTime()`; never subtract `nanoTime()` values from two different hosts. Across services, align clocks, propagate trace/correlation IDs, and account for source clock error.

Practical metrics to monitor:

| Metric | What to observe |
|---|---|
| `ingestion_delay_seconds` | p50/p95/p99 of event-to-ingestion delay, including negative/outlier values |
| `ingest_to_commit_seconds` | Queue wait + processing + sink commit |
| `event_to_commit_seconds` | How fresh published data is relative to real-world occurrence |
| `late_event_total`, `late_event_ratio` | Count/fraction of events exceeding the lateness policy |
| `invalid_event_time_total` | Missing, malformed, or implausibly past/future timestamps |
| `duplicate_event_total` | Replays and duplicates needing deduplication |
| `watermark_lag_seconds` | How far watermark trails source/observation clocks |
| `oldest_unprocessed_event_age_seconds` | Age of backlog |
| `window_revision_total` | How many window outputs required updates |
| `state_size_bytes`, `active_windows` | Memory cost of waiting for late events |

Never report latency solely for successfully processed records. If "very late" records are dropped from output, percentiles look artificially healthy while daily revenue is missing. **Reconcile counts** across accepted/processed/rejected/late/duplicate and monitor catch-up stores.

Avoid using `eventId` or `orderId` as metric labels due to high cardinality; use logs or traces with identifiers to investigate individual cases.

## 10. Scenarios to Test

| Scenario | Test input | Expectation |
|---|---|---|
| In-order arrival | Event time and ingestion time increase steadily | Windows assigned cleanly, no spurious lateness |
| Out-of-order arrival | E3 received before E2 despite occurring later | Event-time sum still assigns E2 to minute 10:00 |
| Exact boundary | Event at 10:01:00 | Belongs to `[10:01,10:02)`, not 10:00 |
| Late after watermark | Event for a window already past closing threshold | Configured drop/side output/revision executes |
| Duplicate `eventId` retry | Two copies of E2 | Does not double revenue when contract requires dedup |
| Fast source clock | `occurredAt` ahead of gateway clock | Detected and handled per timestamp validation policy |
| Missing timezone | `2026-11-29 10:00:58` | Rejected or decoded per declared timezone; never silently guessed |
| Batch re-run | Same snapshot executed twice | Deterministic output, no double-counting |
| Stream backlog | Worker delayed several minutes | Event time not rewritten to processing time; latency/lag metrics reflect backlog |
| Idle partition | One source stops while others continue | Watermarks, windows, and idle policy behave as configured |
| Cross-midnight event | Occurred 23:59, received 00:03 | Assigned to respective business date and receipt date |

Beyond small unit tests, test with realistic lateness rates, skewed key distributions, many concurrent windows, and traffic bursts. Longer allowed lateness increases state/retention costs; without sufficient RAM, checkpoint capacity, storage, or upsert throughput, pipelines can fail even with theoretically sound event-time logic.

## 11. Common Pitfalls and How to Avoid Them

1. **Using `LocalDateTime.now()` as event time.** It reflects only the local host clock without offset/timezone. For source events, read business timestamps; for new gateway receipts, use `Instant.now()` (from host clock) and clearly designate it as ingestion time.
2. **Using receipt time for historical business metrics.** Delayed records shift into later hours/days; group by event time when business questions ask when events occurred.
3. **Assuming `receivedAt` must always follow `occurredAt`.** Clock skew yields negative differences; classify, bound, and investigate before declaring data invalid.
4. **Assuming every older event is "late".** Lateness is relative to watermarks/windows; age alone does not determine lateness.
5. **Closing windows strictly by wall clock.** Event time and watermarks can trail wall time; drive closing by the chosen event-progress policy.
6. **Retrying without deduplicating.** Events delivered twice can be counted twice in outputs.
7. **Omitting policies for revising published figures.** Late events updating reports need explicit versioning, upsert/retraction, or reconciliation.
8. **Forgetting time zones at day boundaries.** Midnight local time does not equal midnight UTC in most regions.
9. **Retaining window state indefinitely waiting for completeness.** Bound state retention and define handling for events arriving past the bound.

## 12. Design Checklist

- [ ] Clarified whether business question requires event time, ingestion time, or processing/commit time.
- [ ] Documented field names, capture points, timezones/offsets, trust levels, and missing/invalid timestamp rules.
- [ ] Defined event identity for deduplication separately from entity keys used for joins.
- [ ] Standardized `[start,end)` window boundaries and business calendar in the right timezone.
- [ ] Defined out-of-order bounds, watermarks, allowed lateness, state retention, idle partitions, and late-data handling.
- [ ] Defined strategy when data arrives after publication: update, compensate, reprocess, or auditable drop.
- [ ] Instrumented metrics for event/ingestion skew, backlog, watermarks, missing/duplicate/late events, and resource limits.
- [ ] Tested replays, high load, future timestamps, minute/day boundaries, and batch re-runs.

**Key takeaway:** Event time answers **"when did the event happen?"**; ingestion time answers **"when did the system receive it?"**; processing time answers **"when did the system process it?"**. These three timestamps can diverge substantially. Choosing the right clock and specifying out-of-order, windowing, and late-data rules determines the reliability of the entire `DATA_PROCESSING` pipeline.
