# Event Time and Processing Time

> **Time and Windows · DATA_PROCESSING** — When data is processed as a stream, an event **occurs** at one moment but may be **received and processed** by the system seconds, minutes, or days later. If a pipeline confuses *event time* with *processing time*, daily revenue reports, five-minute windows, temporal joins, and late-event detection can be wrong even when `SUM` or `COUNT` is implemented correctly. This lesson defines the two time axes, designs windows and watermarks, and illustrates them using Java 17 Collections/Stream API in the context of normalization, filtering, transformation, joining, grouping, aggregation, reconciliation, batch, streaming, and distributed processing.

## 1. Learning Objectives

After this lesson, you can:

1. Clearly distinguish **event time**, **ingestion time**, and **processing time**; know which component produces each and which questions each answers.
2. Explain why the order in which events arrive at a consumer can differ from the order in which events occurred, especially with slow networks, queue backlogs, retries, backfills, or multiple partitions.
3. Choose the right time axis for **business reporting**, **behavioral analysis**, **processing SLAs**, and **system load monitoring**.
4. Normalize timestamps to `Instant`, distinguish UTC offsets from `ZoneId`, and construct window and business-day boundaries `[start,end)`.
5. Describe how **tumbling**, **sliding**, **session windows**, **watermarks**, **triggers**, and **allowed lateness** affect results.
6. Implement a Java 17 simulation in which **the same valid transactions** yield the same total revenue yet different groupings depending on whether event time or processing time is chosen.
7. Propose strategies for handling late events: record and drop, update/retract results, or backfill a new report version.
8. Verify state, deduplication, temporal joins, checkpoints, retries, backpressure, and distributed behavior without equating the Java Stream API to a streaming engine.

## 2. An Event Can Have Multiple Timestamps

Consider a paid order:

```json
{
  "eventId": "E100",
  "orderId": "O100",
  "eventType": "OrderPaid",
  "amountVnd": "100000",
  "occurredAt": "2026-11-01T09:02:00Z",
  "receivedAt": "2026-11-01T09:07:00Z",
  "processedAt": "2026-11-01T09:08:00Z"
}
```

These three times are not three representations of the same timestamp. They represent **three different milestones** along the event's journey.

| Time axis | Definition | Who usually attaches it? | Questions typically answered |
|---|---|---|---|
| **Event time** (`occurredAt`) | When the business event actually occurred according to the source | Business system / device / producer | When was the order paid? Which business day or window does it belong to? |
| **Ingestion time** (`receivedAt`) | When the ingestion layer / broker or system recorded the event | Gateway / collector / broker | When did the data reach the system? |
| **Processing time** (`processedAt`) | When the operator / worker processed the event | Consumer / stream processor | When did the worker do the work? Is it lagging? |

There may also be `producedAt`, `committedAt`, `publishedAt`, or `sourcePosition`. Those fields are useful, but you must not assume they are equivalent to `occurredAt`.

### 2.1. Event Time Is Tied to the Business Domain

Event time is usually appropriate when the question asks **when the event happened**:

- Revenue by **sales day**.
- Number of visitors in a 5-minute window **by when they visited**.
- Detecting behavioral sequences: three failed payments within 10 minutes **by occurrence time**.
- Joining a transaction with the customer version **effective at the time the transaction occurred**.
- Counting orders whose `createdAt` falls within a specific campaign.

Event time **is not trustworthy by default**. Device clocks can drift; source data can lack offsets; timestamps can be edited; offline devices can sync days later. Therefore, a source contract and timestamp quality checks are required.

### 2.2. Processing Time Is Tied to Program Execution

Processing time is usually appropriate when the question asks **how the system is operating**:

- Number of messages a worker processes **in the current minute**.
- Request volume to an endpoint or processing tasks in the most recent window.
- Processing duration of a batch/operator.
- Write frequency, worker activity, or queue throughput.

Processing time can change significantly between two **replays of the same data**. If an event that occurred yesterday is reprocessed today, its processing-time window belongs to **today**. This behavior is sensible for monitoring workers, but wrong if the user needs **yesterday's** revenue.

### 2.3. Ingestion Time Is a Third Axis, Not the Average of the Other Two

A collector receives an event at `09:07`, while the consumer processes it at `09:08`. Ingestion time helps measure:

\[
\mathrm{ingestDelay} = \mathrm{receivedAt}-\mathrm{occurredAt}
\]

\[
\mathrm{queueAndProcessingDelay}
= \mathrm{processedAt}-\mathrm{receivedAt}.
\]

Neither delay can be assumed always positive if source or component clocks are out of sync. Furthermore, "ingestion time" may be defined as when the broker appends to the log, when the gateway receives the request, or when the event enters a processing cluster; **choose and publish a concrete definition**.

### 2.4. Source Offset Is Not a Timestamp

An offset/sequence describes **a read/write position in a log source**, which is especially useful for checkpointing and resuming after failure. It is not inherently the time the event occurred.

A partition may contain:

```text
offset 101: eventTime=09:06
offset 102: eventTime=09:02
offset 103: eventTime=09:07
```

Offsets increase, yet event time can decrease. Across multiple partitions, do not assume a global offset order exists unless the system provides a protocol for it.

## 3. Intuitive Example: Same Events, Two Window Assignments

Consider five-minute UTC windows:

```text
Window A: [09:00, 09:05)
Window B: [09:05, 09:10)
Window C: [09:10, 09:15)
```

| Event | Event time | Processing time | Amount | By event time | By processing time |
|---|---|---|---:|---|---|
| E01 | 09:00:30 | 09:01:00 | 100000 | A | A |
| E02 | 09:04:50 | 09:05:02 | 80000 | **A** | **B** |
| E03 | 09:05:10 | 09:05:20 | 50000 | B | B |
| E09 | 09:07:40 | 09:10:03 | 20000 | **B** | **C** |

Across all four records, the **total** is `250000 VND` regardless of how they are grouped. However:

- Event time: A = `180000`, B = `70000`.
- Processing time: A = `100000`, B = `130000`, C = `20000`.

**An identical grand total does not prove a time-based report is correct.** When you change the time axis, data is distributed into different buckets. If a KPI is defined by transaction date while the pipeline uses processing time, the discrepancy might be invisible in the monthly total yet appear in every individual day.

### 3.1. Timeline Illustration

```mermaid
flowchart LR
    A["E02 occurs<br/>09:04:50"] --> B["System receives<br/>after 09:05"]
    B --> C["Worker processes<br/>09:05:02"]
    A --> D["Event-time window<br/>[09:00,09:05)"]
    C --> E["Processing-time window<br/>[09:05,09:10)"]
```

The difference here is the **time axis used to assign the key**, not the summation algorithm. This is especially important when using the Java Stream API to perform `groupingBy` day or window.

## 4. Choosing the Time Axis by Metric Contract

| Question | Usually suitable axis | Why? |
|---|---|---|
| Revenue for 01/11 in Vietnam | **Event time** in `Asia/Ho_Chi_Minh` | Orders belong to the day they were actually paid |
| Transactions occurring every 5 minutes | **Event time** | Reconstructs the business time series |
| Events received by broker per minute | **Ingestion time** | Reflects the system's intake rate |
| Events processed by workers per minute | **Processing time** | Reflects operational throughput |
| Share of orders processed within 30 seconds of occurrence | **Two timestamps** | Measures `processedAt - occurredAt` |
| Broker → consumer latency | **Ingestion + processing** | Measures queue wait and processing |
| Late-event rate | **Event + ingestion/processing** | Defines lateness and threshold |
| Joining an order with customer region when order occurred | **Event time** | Selects the right historical reference record |
| API calls executed in the last minute | **Processing time** | Measures load at the time calls execute |

**Rule of thumb:** if the question asks "when did the event **occur**?", prefer event time; if it asks "when did the system **process** it?", use processing time. However, this is a starting heuristic and does not replace a specific metric definition.

## 5. Normalizing Instants with Java 17 Before Grouping

Data may arrive in different representations:

```text
2026-11-01T09:00:00Z
2026-11-01T16:00:00+07:00
```

These two strings describe **the exact same absolute instant**. Java's `OffsetDateTime` can parse strings with offsets and convert them to `Instant`:

```java
import java.time.*;

Instant a = OffsetDateTime
    .parse("2026-11-01T09:00:00Z")
    .toInstant();
Instant b = OffsetDateTime
    .parse("2026-11-01T16:00:00+07:00")
    .toInstant();

System.out.println(a.equals(b)); // true
```

### 5.1. Do Not Treat `LocalDateTime` as an `Instant` Without Specifying a Zone

`2026-11-01T09:00:00` has no offset or zone. It is a **local time** that cannot yet be uniquely mapped onto the absolute timeline. If a source only provides this value, the contract must specify the source zone and the policy for handling ambiguous or nonexistent times caused by DST.

Do not assume source times are UTC just because servers run in UTC. Do not use `ZoneId.systemDefault()` in business-date determination rules, because developer machines, containers, and production hosts can have different timezones.

### 5.2. Offset and Time Zone Are Different

- `ZoneOffset.ofHours(7)` represents a fixed `+07:00` offset.
- `ZoneId.of("Asia/Ho_Chi_Minh")` represents a **geographical region with time-varying rules**.
- `ZoneId.of("America/New_York")` has DST rules; the same local time can be **nonexistent** or **ambiguous** on transition days.

`Instant` is suitable for storing an actual point in time; `ZonedDateTime`/`LocalDate` is suitable for **displaying or grouping by calendar** after choosing a zone. Do not extract the date from a source timestamp string if the report uses a different zone.

### 5.3. Business Days Can Cut Differently from UTC

An event occurring at:

```text
2026-11-01T17:10:00Z
```

is `2026-11-02T00:10+07:00` in Vietnam:

```java
Instant occurredAt = Instant.parse("2026-11-01T17:10:00Z");
LocalDate businessDay = occurredAt
    .atZone(ZoneId.of("Asia/Ho_Chi_Minh"))
    .toLocalDate(); // 2026-11-02
```

If grouped by UTC date, the record falls into **01/11**. If grouped by Vietnam business date, it falls into **02/11**. Both are technically valid groupings, but only one matches the specific contract.

### 5.4. Half-Open Boundaries for Local Days

To select events belonging to a business day:

```java
LocalDate day = LocalDate.of(2026, 11, 2);
ZoneId zone = ZoneId.of("Asia/Ho_Chi_Minh");

Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

boolean inDay =
    !occurredAt.isBefore(start) && occurredAt.isBefore(end);
```

The interval `[start,end)` includes `start` and excludes `end` so that events at exact midnight are not counted twice. In regions with DST, a calendar day can be 23, 24, or 25 hours long, so never assume `end = start + 24 hours`.

## 6. Windowing by Event Time vs. Processing Time

### 6.1. Tumbling Window

Non-overlapping windows:

```text
[09:00,09:05), [09:05,09:10), [09:10,09:15), ...
```

An event belongs to **only one** tumbling window on the chosen time axis. Five-minute windows aligned to the UTC epoch can be determined by:

\[
\mathrm{windowStart}(t)
=\left\lfloor\frac{\mathrm{epochSeconds}(t)}{300}\right\rfloor\cdot300.
\]

```java
static Instant fiveMinuteStart(Instant t) {
    long startSeconds = Math.floorDiv(
        t.getEpochSecond(), 300L) * 300L;
    return Instant.ofEpochSecond(startSeconds);
}
```

`Math.floorDiv` handles timestamps before the Unix epoch with the correct rounding direction. In the demo, window size is fixed at **300 absolute seconds**, not "5 calendar minutes" under a special calendar rule.

### 6.2. Sliding Window

A 10-minute window sliding every 5 minutes:

```text
[09:00,09:10)
[09:05,09:15)
[09:10,09:20)
```

An event at `09:07` appears in **the first two windows**. Therefore, summing counts across all sliding windows can exceed the number of unique events — this is a consequence of the partitioning, not necessarily duplicate data.

### 6.3. Session Window

Sessions are defined by an **inactivity gap** per key. With a 30-minute threshold, events from the same user separated by less than the threshold can belong to the same session.

A late event can bridge two previously emitted groups, forcing the system to **merge sessions and update/retract outputs**. Thus, session windows depend much more heavily on state and late-event policies.

### 6.4. A Window Is a Range Partition, Not Proof of Completeness

At system clock `09:05`, the event-time window `[09:00,09:05)` might **not yet have received all events that occurred within it**. The fact that processing time has passed `09:05` does not prove an event-time window can be closed correctly.

Conversely, the processing-time window `[09:00,09:05)` reflects **the events processed during that worker clock interval** by engine definition; it does not attempt to place "earlier-occurring but late-arriving" events into an older window.

## 7. What Does a Watermark Solve?

For event-time windows, an engine needs a signal of **event-time progress** to know when it can emit or clean up a window's results. A **watermark** typically represents estimated progress: the system expects that events with timestamps older than the watermark have largely arrived under the source latency assumptions.

For example:

```text
Observed event times:
09:00, 09:01, 09:06, 09:04, 09:08

Current watermark: 09:05
→ window [09:00,09:05) can be triggered.
→ a new event with eventTime=09:02 is late relative to the watermark.
```

**A watermark is not an absolute guarantee that no older events will ever arrive.** Old events can still appear due to offline sources, retries, backfills, clock skew, or slow partitions.

### 7.1. A Watermark Is Not Processing Time

A common mistake is setting:

```text
watermark = currentSystemTime
```

without considering event-time lag. If a source syncs hourly, a watermark tracking the current wall clock can cause many valid transactions to be treated as late.

Watermarks are usually designed around event-time progression and source characteristics; for example, bounded out-of-orderness, source-emitted watermarks, or connector-managed milestones. **The algorithm and guarantees depend on the streaming engine.**

### 7.2. Triggers, Allowed Lateness, and State Retention

Concepts to separate:

- **Watermark:** signal of event-time progress.
- **Trigger:** condition for emitting results, such as when the watermark passes window end or every processing-time minute.
- **Allowed lateness:** policy allowing late events to be accepted for a period after the initial trigger, according to the engine's mechanism.
- **State retention/TTL:** when state data is cleaned up.
- **Result version:** how a revised result is distinguished from a previous one.

A system can **emit provisionally** before data is complete, **emit when the watermark passes the window**, and **emit revisions** if late events are accepted. No status named `FINAL` proves on its own that a result can never change due to business adjustments.

### 7.3. Three Policies for Handling Late Events

| Handling approach | What is needed? | Trade-offs |
|---|---|---|
| **Drop from computation, record metrics/side output** | Definition of late and drop reason | Simple results; may miss valid transactions |
| **Accept late and update/retract old results** | Retained state, upsert/version-capable sink, cleanup rules | More accurate metrics within allowed delay; higher operational complexity |
| **Backfill/recompute a historical generation** | Raw/event log, reference snapshot, staging, reconciliation, and cutover | Fixes lateness beyond TTL; resource intensive |

The decision depends on SLAs, source latency, accounting requirements, state storage cost, and replayability. Any drop branch should count **affected event count and monetary amount** if dealing with business data.

### 7.4. Multiple Partitions and Idle Partitions

A multi-partition stream often has different event-time progress per partition. A silent partition can prevent the operator-wide watermark from **advancing** if the engine must wait for it. An idle-partition configuration can help advance the watermark, but when that partition resumes activity, older events may be treated as late.

Do not take `max(eventTime)` on a single partition and conclude that **all partitions** have passed that point. You must monitor watermark lag, idle detection, and engine-specific merge policies.

## 8. Event Time and Processing Time in Data Transformations

### 8.1. `map` and `filter` Are Time-Independent — Unless They Read the Clock

Pure transformations such as normalizing customer IDs, parsing amounts, or filtering `status=PAID` produce the same output when replaying the same set of records. However, an expression like:

```java
// No longer a pure transformation on the payload:
boolean withinLastFiveMinutes = event.occurredAt()
    .isAfter(Instant.now().minusSeconds(300));
```

depends on **the clock at runtime**. Replaying the same event tomorrow yields a different result. If logic needs an observation time, pass `clock` or `asOf: Instant` explicitly; if it needs an event-time window, use parsed `occurredAt` and contracted boundaries rather than calling `Instant.now()` per record.

### 8.2. `groupingBy` Requires a Key with Specific Time and Zone

`groupingBy(e -> e.occurredAt().atZone(zone).toLocalDate())` groups by **occurrence date** in that zone.

`groupingBy(e -> e.processedAt().atZone(zone).toLocalDate())` groups by **worker processing date**.

The syntax looks similar, but the meaning differs. Choosing the right key is part of the **metric contract**, not just a field-naming choice.

### 8.3. Effective-Time (Temporal) Joins

Suppose customer `C01` belonged to Bắc before `t1` and then moved to Nam:

```text
Customer C01:
  [t0, t1) → region=Bắc
  [t1, t2) → region=Nam
```

If the report needs the customer's region **at the time the order occurred**, the join should use `order.customerId` **and** the condition:

\[
\mathrm{validFrom}\le\mathrm{order.occurredAt}<\mathrm{validTo}.
\]

Joining on `customerId` using only **the current region when the worker runs** causes historical orders to change region upon replay and produces non-reproducible results. Overlapping validity intervals can also cause a 1:N join and **multiply revenue**.

### 8.4. Event Version and Time Are Not the Same

An `OrderUpdated` event arriving later on the clock may carry an **older version** resent by the producer. To select an order's current state, prefer a **committed business version or source sequence**; do not default to `max(eventTime)` or `max(processedAt)`.

For an **event ledger** (payments and refunds), do not pick only the single latest event and discard earlier entries. Event types, line-item grain, and contribution rules must be defined before aggregating over time.

## 9. Java 17: One Valid Event Set, Two Time Groupings

The following example illustrates **two finite slices of an ongoing stream**. Each record carries both `occurredAt` and `processedAt` — in production `processedAt` is usually attached by the operator using the system clock; here it is passed **explicitly so the example runs deterministically**, independent of `Instant.now()`.

**Contract:**

1. `eventId` identifies a logical event; resending the same normalized content is a duplicate. Same ID with different content is a **conflict**.
2. `occurredAt`/`processedAt` are ISO strings with offsets. They are parsed via `OffsetDateTime` into `Instant`.
3. `amountVnd` is a positive integer; `PAID` contributes to revenue, `CANCELLED` is valid but excluded.
4. Fixed region snapshot: `C01 → Bắc`, `C02 → Nam`; `C99` is unmatched.
5. Both event-time and processing-time windows are **5 UTC minutes** long. Both reports are computed from **the same set of included events** so that differences arise **solely from the choice of time axis**.
6. Illustrative watermarks are explicitly advanced by the program from `09:05` to `09:10`. Events with `eventTime < watermark` are treated as **late and dropped from both reports** under this example's policy. This is **not** a general requirement of an independent processing-time aggregation.
7. A duplicate with a newer processing time is still recognized because **processing time is not part of the business payload compared for deduplication**.
8. State is an in-memory JVM `Map`; there are **no** broker checkpoints, distributed state stores, or transactional sinks in this example.

### 9.1. Input Data

| Chunk | Event | Customer | Value | Event time | Processing time | Decision |
|---|---|---|---:|---|---|---|
| 1 | E01 | C01 | 100000 | 09:00:30 | 09:01:00 | Included |
| 1 | E02 | C02 | 80000 | 09:04:50 | 09:05:02 | Included; window shift |
| 1 | E03 | C01 | 50000 | 09:05:10 | 09:05:20 | Included |
| 1 | E04 | C01 | 30000 | 09:02:00 | 09:05:40 | `CANCELLED` |
| 1 | E05 | C99 | 40000 | 09:03:00 | 09:06:10 | Unmatched |
| 1 | E06 | C02 | `"bad"` | 09:01:00 | 09:06:15 | Invalid |
| — | — | — | — | **Watermark → 09:05** | | |
| 2 | E02 | C02 | 80000 | 09:04:50 | 09:06:30 | Replay |
| 2 | E07 | C01 | 70000 | 09:02:30 | 09:07:00 | Late |
| 2 | E08 | C02 | 60000 | 09:06:00 | 09:07:10 | Included |
| 2 | E09 | C01 | 20000 | 09:07:40 | 09:10:03 | Included; window shift |
| 2 | E10 | C02 | 30000 | 09:10:15 | 09:10:20 | Included |
| 2 | E11 | C01 | 40000 | 09:08:59 | 09:11:05 | Included; window shift |
| 2 | E12 | C02 | 15000 | 09:04:30 | 09:11:30 | Late |
| 2 | E13 | C02 | 90000 | 09:12:20 | 09:12:25 | Included |
| — | — | — | — | **Watermark → 09:10** | | |

All timestamps in the table are **UTC on 2026-11-01**. The processing-time column represents a **simulated processing clock**; because all events are normalized to the same `Instant` representation, window comparisons can be verified independently.

### 9.2. Standalone Java 17 Program

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.time.OffsetDateTime;
import java.time.format.DateTimeParseException;
import java.util.*;
import java.util.stream.Stream;

public class EventTimeVsProcessingTimeDemo {
    enum Status { PAID, CANCELLED }

    record RawEvent(
        String eventId, String orderId, String customerId,
        String statusText, String amountText,
        String occurredAtText, String processedAtText
    ) {}

    // Business payload, NOT containing this delivery's processedAt.
    record Event(
        String eventId, String orderId, String customerId,
        Status status, BigDecimal amount, Instant occurredAt
    ) {}

    sealed interface ParseResult permits Accepted, Rejected {}
    record Accepted(Event event, Instant processedAt)
        implements ParseResult {}
    record Rejected(String eventId, String reason)
        implements ParseResult {}

    record WindowKey(Instant start, String region) {}
    record Totals(long count, BigDecimal revenue) {
        static Totals merge(Totals a, Totals b) {
            return new Totals(
                Math.addExact(a.count(), b.count()),
                a.revenue().add(b.revenue()));
        }
    }
    record Emitted(WindowKey key, Totals totals) {}

    static String normalize(String text) {
        return text == null ? null
            : text.strip().toUpperCase(Locale.ROOT);
    }

    static ParseResult parse(RawEvent raw) {
        if (raw == null) return new Rejected("?", "NULL_RECORD");

        String eventId = normalize(raw.eventId());
        String orderId = normalize(raw.orderId());
        String customerId = normalize(raw.customerId());
        String status = normalize(raw.statusText());

        if (eventId == null || eventId.isBlank())
            return new Rejected("?", "MISSING_EVENT_ID");
        if (orderId == null || orderId.isBlank())
            return new Rejected(eventId, "MISSING_ORDER_ID");
        if (customerId == null || customerId.isBlank())
            return new Rejected(eventId, "MISSING_CUSTOMER_ID");
        if (!"PAID".equals(status) && !"CANCELLED".equals(status))
            return new Rejected(eventId, "INVALID_STATUS");

        if (raw.amountText() == null ||
                !raw.amountText().strip().matches("[0-9]+"))
            return new Rejected(eventId, "INVALID_AMOUNT");

        BigDecimal amount = new BigDecimal(
            raw.amountText().strip());
        if (amount.signum() <= 0)
            return new Rejected(eventId, "INVALID_AMOUNT");

        if (raw.occurredAtText() == null ||
                raw.processedAtText() == null)
            return new Rejected(eventId, "MISSING_TIMESTAMP");

        try {
            Instant occurredAt = OffsetDateTime.parse(
                raw.occurredAtText().strip()).toInstant();
            Instant processedAt = OffsetDateTime.parse(
                raw.processedAtText().strip()).toInstant();

            return new Accepted(new Event(
                eventId, orderId, customerId,
                Status.valueOf(status), amount, occurredAt),
                processedAt);
        } catch (DateTimeParseException ex) {
            return new Rejected(
                eventId, "INVALID_OR_MISSING_OFFSET");
        }
    }

    static RawEvent row(
        String eventId, String orderId, String customerId,
        String status, String amount, String occurred, String processed
    ) {
        return new RawEvent(
            eventId, orderId, customerId, status,
            amount, occurred, processed);
    }

    static final class Simulator {
        private static final long WINDOW_SECONDS = 300L;

        private final Map<String, String> regionByCustomer;
        private final Map<String, Event> seenByEvent = new HashMap<>();

        private final Map<WindowKey, Totals> openEvent = new HashMap<>();
        private final Map<WindowKey, Totals> processing = new HashMap<>();
        private final List<Emitted> emittedEvent = new ArrayList<>();

        private Instant watermark = Instant.MIN;
        private long received, invalid, duplicates, late;
        private long filtered, unmatched, included;

        Simulator(Map<String, String> regionByCustomer) {
            this.regionByCustomer = Map.copyOf(regionByCustomer);
        }

        static Instant windowStart(Instant time) {
            long seconds = Math.floorDiv(
                time.getEpochSecond(), WINDOW_SECONDS)
                    * WINDOW_SECONDS;
            return Instant.ofEpochSecond(seconds);
        }

        static void add(
            Map<WindowKey, Totals> groups,
            WindowKey key, BigDecimal amount
        ) {
            groups.merge(
                key, new Totals(1L, amount), Totals::merge);
        }

        void accept(RawEvent raw) {
            received++;
            ParseResult parsed = parse(raw);
            if (parsed instanceof Rejected) {
                invalid++;
                return;
            }

            Accepted accepted = (Accepted) parsed;
            Event event = accepted.event();

            Event old = seenByEvent.putIfAbsent(
                event.eventId(), event);
            if (old != null) {
                if (!old.equals(event)) {
                    throw new IllegalStateException(
                        "CONFLICTING_EVENT_ID " + event.eventId());
                }
                duplicates++;
                return;
            }

            // DEMO policy: if late, exclude from BOTH reports.
            if (event.occurredAt().isBefore(watermark)) {
                late++;
                return;
            }
            if (event.status() != Status.PAID) {
                filtered++;
                return;
            }
            String region =
                regionByCustomer.get(event.customerId());
            if (region == null) {
                unmatched++;
                return;
            }

            // Same included event; only the time axis for keying differs.
            WindowKey eventKey = new WindowKey(
                windowStart(event.occurredAt()), region);
            WindowKey processingKey = new WindowKey(
                windowStart(accepted.processedAt()), region);

            add(openEvent, eventKey, event.amount());
            add(processing, processingKey, event.amount());
            included++;
        }

        void advanceWatermark(Instant next) {
            if (next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MOVED_BACKWARDS");
            }
            watermark = next;

            List<WindowKey> ready = openEvent.keySet().stream()
                .filter(key -> !key.start()
                    .plusSeconds(WINDOW_SECONDS)
                    .isAfter(watermark))
                .sorted(Comparator
                    .comparing(WindowKey::start)
                    .thenComparing(WindowKey::region))
                .toList();

            for (WindowKey key : ready) {
                Totals totals = openEvent.remove(key);
                emittedEvent.add(new Emitted(key, totals));
                System.out.printf(
                    "EMIT EVENT %s | %s | count=%d | revenue=%s%n",
                    key.start(), key.region(),
                    totals.count(), totals.revenue().toPlainString());
            }
        }

        static long count(Stream<Totals> values) {
            return values.mapToLong(Totals::count).sum();
        }

        static BigDecimal revenue(Stream<Totals> values) {
            return values.map(Totals::revenue)
                .reduce(BigDecimal.ZERO, BigDecimal::add);
        }

        void printSummary() {
            // Event-time groups already emitted + still open.
            long eventCount = count(Stream.concat(
                emittedEvent.stream().map(Emitted::totals),
                openEvent.values().stream()));
            BigDecimal eventRevenue = revenue(Stream.concat(
                emittedEvent.stream().map(Emitted::totals),
                openEvent.values().stream()));

            // Processing-time groups over the SAME included set.
            long processingCount =
                count(processing.values().stream());
            BigDecimal processingRevenue =
                revenue(processing.values().stream());

            System.out.println("PROCESSING_TIME_GROUPS");
            processing.entrySet().stream()
                .sorted(Comparator
                    .comparing(
                        (Map.Entry<WindowKey, Totals> entry) ->
                            entry.getKey().start())
                    .thenComparing(entry ->
                        entry.getKey().region()))
                .forEach(entry -> System.out.printf(
                    "PROCESS %s | %s | count=%d | revenue=%s%n",
                    entry.getKey().start(),
                    entry.getKey().region(),
                    entry.getValue().count(),
                    entry.getValue().revenue().toPlainString()));

            openEvent.entrySet().stream()
                .sorted(Comparator
                    .comparing(
                        (Map.Entry<WindowKey, Totals> entry) ->
                            entry.getKey().start())
                    .thenComparing(entry ->
                        entry.getKey().region()))
                .forEach(entry -> System.out.printf(
                    "OPEN EVENT %s | %s | count=%d | revenue=%s%n",
                    entry.getKey().start(),
                    entry.getKey().region(),
                    entry.getValue().count(),
                    entry.getValue().revenue().toPlainString()));

            System.out.printf(
                "received=%d invalid=%d duplicates=%d late=%d " +
                "filtered=%d unmatched=%d included=%d " +
                "emittedEventWindows=%d openEventWindows=%d " +
                "processingGroups=%d%n",
                received, invalid, duplicates, late,
                filtered, unmatched, included,
                emittedEvent.size(), openEvent.size(),
                processing.size());

            System.out.printf(
                "eventCount=%d processingCount=%d " +
                "eventRevenue=%s processingRevenue=%s%n",
                eventCount, processingCount,
                eventRevenue.toPlainString(),
                processingRevenue.toPlainString());

            if (eventCount != included ||
                    processingCount != included ||
                    eventRevenue.compareTo(processingRevenue) != 0) {
                throw new AssertionError(
                    "COUNT_OR_REVENUE_RECONCILIATION_FAILED");
            }
        }
    }

    public static void main(String[] args) {
        Simulator simulator = new Simulator(
            Map.of("C01", "Bắc", "C02", "Nam"));

        // Two finite slices of an ongoing stream.
        List<RawEvent> chunk1 = List.of(
            row("E01", "O101", "C01", "PAID", "100000",
                "2026-11-01T09:00:30Z", "2026-11-01T09:01:00Z"),
            row("E02", "O102", "C02", "PAID", "80000",
                "2026-11-01T09:04:50Z", "2026-11-01T09:05:02Z"),
            row("E03", "O103", "C01", "PAID", "50000",
                "2026-11-01T09:05:10Z", "2026-11-01T09:05:20Z"),
            row("E04", "O104", "C01", "CANCELLED", "30000",
                "2026-11-01T09:02:00Z", "2026-11-01T09:05:40Z"),
            row("E05", "O105", "C99", "PAID", "40000",
                "2026-11-01T09:03:00Z", "2026-11-01T09:06:10Z"),
            row("E06", "O106", "C02", "PAID", "bad",
                "2026-11-01T09:01:00Z", "2026-11-01T09:06:15Z")
        );

        List<RawEvent> chunk2 = List.of(
            row(" e02 ", "O102", "C02", " paid ", "80000",
                "2026-11-01T09:04:50Z", "2026-11-01T09:06:30Z"),
            row("E07", "O107", "C01", "PAID", "70000",
                "2026-11-01T09:02:30Z", "2026-11-01T09:07:00Z"),
            row("E08", "O108", "C02", "PAID", "60000",
                "2026-11-01T09:06:00Z", "2026-11-01T09:07:10Z"),
            row("E09", "O109", "C01", "PAID", "20000",
                "2026-11-01T09:07:40Z", "2026-11-01T09:10:03Z"),
            row("E10", "O110", "C02", "PAID", "30000",
                "2026-11-01T09:10:15Z", "2026-11-01T09:10:20Z"),
            row("E11", "O111", "C01", "PAID", "40000",
                "2026-11-01T09:08:59Z", "2026-11-01T09:11:05Z"),
            row("E12", "O112", "C02", "PAID", "15000",
                "2026-11-01T09:04:30Z", "2026-11-01T09:11:30Z"),
            row("E13", "O113", "C02", "PAID", "90000",
                "2026-11-01T09:12:20Z", "2026-11-01T09:12:25Z")
        );

        chunk1.forEach(simulator::accept);
        simulator.advanceWatermark(
            Instant.parse("2026-11-01T09:05:00Z"));

        chunk2.forEach(simulator::accept);
        simulator.advanceWatermark(
            Instant.parse("2026-11-01T09:10:00Z"));

        simulator.printSummary();
    }
}
```

### 9.3. Expected Output

```text
EMIT EVENT 2026-11-01T09:00:00Z | Bắc | count=1 | revenue=100000
EMIT EVENT 2026-11-01T09:00:00Z | Nam | count=1 | revenue=80000
EMIT EVENT 2026-11-01T09:05:00Z | Bắc | count=3 | revenue=110000
EMIT EVENT 2026-11-01T09:05:00Z | Nam | count=1 | revenue=60000
PROCESSING_TIME_GROUPS
PROCESS 2026-11-01T09:00:00Z | Bắc | count=1 | revenue=100000
PROCESS 2026-11-01T09:05:00Z | Bắc | count=1 | revenue=50000
PROCESS 2026-11-01T09:05:00Z | Nam | count=2 | revenue=140000
PROCESS 2026-11-01T09:10:00Z | Bắc | count=2 | revenue=60000
PROCESS 2026-11-01T09:10:00Z | Nam | count=2 | revenue=120000
OPEN EVENT 2026-11-01T09:10:00Z | Nam | count=2 | revenue=120000
received=14 invalid=1 duplicates=1 late=2 filtered=1 unmatched=1 included=8 emittedEventWindows=4 openEventWindows=1 processingGroups=5
eventCount=8 processingCount=8 eventRevenue=470000 processingRevenue=470000
```

### 9.4. Reading the Results Along the Two Time Axes

**Grouped by event time** (`OPEN EVENT` groups are windows not yet closed):

| Window start | Bắc | Nam | Total |
|---|---:|---:|---:|
| 09:00 | 100000 | 80000 | 180000 |
| 09:05 | 110000 | 60000 | 170000 |
| 09:10 (still open) | 0 | 120000 | 120000 |
| **All included** | **210000** | **260000** | **470000** |

**Grouped by processing time over the exact same 8 included events:**

| Window start | Bắc | Nam | Total |
|---|---:|---:|---:|
| 09:00 | 100000 | 0 | 100000 |
| 09:05 | 50000 | 140000 | 190000 |
| 09:10 | 60000 | 120000 | 180000 |
| **All included** | **210000** | **260000** | **470000** |

The example shows:

- `E02` has event time `09:04:50` but processing time `09:05:02`: by event time it belongs to **09:00**, by processing time to **09:05**.
- `E09` and `E11` occurred in event-time window **09:05**, but were processed after `09:10`, so they belong to processing-time window **09:10**.
- `E10` and `E13` belong to event-time window **09:10**; after watermark `09:10`, this window **remains open**, so there is no `EMIT EVENT`.
- `E07` and `E12` have event times before watermark `09:05` but were processed in chunk 2: the demo policy drops them labeled as **late**.
- `E02` is resent with a different `processedAt` than the first delivery, but the same normalized event content: it is counted as a **duplicate** rather than added twice.
- `E04` is `CANCELLED`, `E05` has no matching customer, `E06` has an invalid amount; each is classified and contributes no money.

**Important pedagogical point:** the two reports have **equal grand totals** because the demo intentionally uses the same included set. In an independent processing-time pipeline, `E07` and `E12` would be accepted into the new processing-time window, changing the included dataset as well. The present example isolates **the effect of time assignment**, rather than claiming that both pipeline types always have the same record count.

### 9.5. Reconciliation

```text
received
 = invalid + duplicate + late + filtered + unmatched + included
 = 1 + 1 + 2 + 1 + 1 + 8
 = 14

included = eventCount = processingCount = 8

eventCount
 = emitted[09:00,Bắc] 1
 + emitted[09:00,Nam] 1
 + emitted[09:05,Bắc] 3
 + emitted[09:05,Nam] 1
 + open[09:10,Nam] 2
 = 8

eventRevenue
 = 100000 + 80000 + 110000 + 60000 + 120000
 = 470000 VND

processingRevenue
 = 100000 + 50000 + 140000 + 60000 + 120000
 = 470000 VND

Total per region:
Bắc = 100000 + 50000 + 20000 + 40000 = 210000
Nam = 80000 + 60000 + 30000 + 90000 = 260000
```

Do not compare **per-window** sums between the two reports and expect equality, because each event can enter **two different windows on the two axes**. A valid verification invariant here is that **the same 8 events contribute exactly once in each report**, totals match in VND, and every group is clearly defined.

### 9.6. Limitations of the Example

- This is a **sequential simulation** over two finite `List`s, not a real streaming engine.
- Watermarks are **driven manually**; in production they must be based on source and engine watermark generation strategies.
- `seenByEvent` retains all valid IDs unboundedly; in long-running streams, TTL and/or durable dedup constraints aligned with the replay horizon are needed.
- `emittedEvent` and `processing` are kept in RAM for reconciliation; production requires keyed/versioned sinks, state backends, and retention cleanup.
- The example filters `late` **before** status/region filtering, so statistics reflect a **specific classification order**, not independent multi-label counts.
- Processing timestamps are pre-populated input data. In production, processing time may be determined by the operator's clock or internal scheduler and does not necessarily match `receivedAt`.
- Sample records are independent payment events; if replaced with multi-version order-state snapshots, update handling and **retraction of old contributions** are required.
- `BigDecimal` suffices for the example amounts, but multi-currency systems need currency, precision, rounding, and error policies.
- Total revenue **470000 VND** includes only events accepted by the demo policy; it is not the full revenue of all real-world events that occurred.

## 10. Handling Late Events While Keeping Results Correct

Suppose the system already emitted:

```text
window [09:00,09:05), region=Bắc
count=1, revenue=100000, version=1
```

Then `E07` (70,000 VND) arrives with event time `09:02:30`. If policy allows updates, the correct result becomes:

```text
window [09:00,09:05), region=Bắc
count=2, revenue=170000, version=2
```

An **append-only** sink without versioning could store both `v1` and `v2`, causing a dashboard `SUM` to compute `270000` if it reads both. One of these mechanisms is required:

- `UPSERT` keyed by `(metric, region, windowStart)` with an increasing version.
- Changelog with `UPDATE_BEFORE/UPDATE_AFTER` or retractions per engine/sink semantics.
- Results partitioned by `generation`, with dashboards reading only the published generation.
- Batch recomputation from retained raw sources followed by atomic generation cutover.

### 10.1. When Is Storing Only the Sum Sufficient?

For a **new** valid event entering a group, `(count,sum)` state suffices for addition. For **updating/deleting an already-counted event**, you must know the **old contribution** to subtract before adding the new one. If only the group sum is retained without `eventId` or entity snapshots, the amount to retract may not be reconstructible.

In financial problems:

\[
\mathrm{sumNew}
= \mathrm{sumOld}
-\mathrm{oldContribution}
+\mathrm{newContribution}.
\]

When an event changes **date or region**, you must retract from the **old key** and add to the **new key**. Updating only the new group double-counts.

### 10.2. Events Past TTL

Once window state has been cleaned up, an event belonging to an old window no longer has live state to safely add to or revise. You can:

1. Quarantine and record metrics on overly late transactions.
2. Run a backfill over a historical period using retained detailed source data.
3. Post an adjustment entry in the current period if required by the accounting contract.

Do not extend TTL infinitely just to avoid designing corrections; state can grow until the system becomes inoperable.

## 11. Event Time in Joins, Deduplication, and Current State

### 11.1. Joining with Historical Reference Tables

A customer changes region after a transaction occurs. If events are joined against **the current customer table at processing time**, historical reports can shift regions upon replay.

If the goal is the region **at the time of the event**, the reference condition must be defined on the event-time axis and effective version:

```sql
SELECT
    e.event_id, e.occurred_at, e.amount_vnd, c.region
FROM events AS e
JOIN customer_history AS c
  ON c.customer_id = e.customer_id
 AND c.valid_from <= e.occurred_at
 AND e.occurred_at < c.valid_to;
```

This is conceptual SQL: you must verify timestamp types, indexes, open-ended end-of-period values, and ensure **no overlapping versions** in `customer_history`. If an event matches two customer versions, the join can double revenue. Real streaming SQL/engines have specific semantics for *temporal joins* and late data conditions.

### 11.2. Stream–Stream Joins

Suppose `OrderCreated` is emitted at `09:00` and `PaymentCaptured` at `09:03`, but they arrive at the consumer in reverse order. To require payment within **10 minutes after order creation**, compare by **event time**:

\[
\mathrm{orderTime}
\le \mathrm{paymentTime}
< \mathrm{orderTime}+10\ \mathrm{minutes}.
\]

Workers must hold unmatched records in state to allow the counterpart event to arrive late. If processing time were used to check the interval, a valid transaction could be classified as "more than 10 minutes late" solely because of network or broker lag.

### 11.3. Deduplicating by ID Is Not Selecting the Latest Version

- `eventId`: identifies a replayed logical message.
- `(orderId,version)`: can identify an order's business state if the source provides reliable versions.
- `occurredAt`: business time, does not substitute for business version.
- `processedAt`: worker time, even less a business version.

Do not use `max(processedAt)` to select the "latest record" if a historical backfill job runs after live traffic. With a ledger source, do not use `distinct(orderId)` to eliminate refund entries that carry their own IDs.

## 12. Batch and Replay: Which Results Are Reproducible?

In **batch**, inputs are typically fixed by a manifest, snapshot, or offset range. A job can read historical data and group by event time to produce reproducible results **if**:

- **The source set, object versions, or source snapshot** are pinned.
- The same `ZoneId`, parsing/schema version, and window alignment are used.
- The same reference table version or as-of condition is used.
- Deduplication and updates/cancellations follow the same contract.
- Algorithm changes and published results are tracked by run/generation.

Replay **does not preserve processing-time windows** because workers may run at a different time. If you truly need a historical report of **when workers processed records earlier**, you must persist processing metadata from the original run; old processing time cannot be accurately inferred from event time alone.

### 12.1. Replaying Yesterday's Data Today

```text
On 01/11:
  eventTime   = 2026-11-01T09:02Z
  processedAt = 2026-11-01T09:05Z

Replaying on 05/11:
  eventTime   = 2026-11-01T09:02Z (unchanged)
  processedAt = 2026-11-05T12:00Z (new timestamp)
```

Reports **by event time** still place the transaction in 01/11; reports **by replay processing time** place it in 05/11. To prevent the same dashboard from counting it twice due to a replay, ensure the sink stores **current results by key/generation** rather than appending all runs and blindly calling `SUM`.

### 12.2. Late Data in Batch

A daily batch may publish **provisional** results before the data arrival grace period ends. When the source updates, you can run a **correction generation** instead of mutating the manifest of the old run. Record the ingestion cutoff, source data, reference version, and generation cutover method.

Streaming watermarks are a useful signal for event-time progress, but **they do not replace a manifest or prove a batch has read all files/partitions**.

## 13. Streaming and Distributed Systems: Multiple Clocks, Multiple Workers

### 13.1. Processing Time Can Differ Across Workers

Two workers may handle different partitions with different queue lags and system clocks. When using processing-time windows:

- Window assignment timing can depend on operator placement and engine scheduling.
- The same event replayed after failover can fall into a different window.
- Wall clocks across machines must be synchronized enough for latency metrics to be meaningful.
- To measure elapsed duration within a process, a **monotonic** clock is usually preferable to subtracting wall-clock times that can be adjusted.

Do not treat processing time as a **single, ideal cluster-wide clock** without specific synchronization mechanisms and definitions.

### 13.2. Event-Time Watermarks Must Coordinate Across Partitions

A fast partition has `eventTime≈09:20` while another partition is only at `09:05`. If a report combines both, the global watermark may need to reflect the slower partition. When a partition goes idle, the engine may mark it idle so the whole system does not stall.

These behaviors depend on the engine and connectors. Carefully verify **watermark alignment**, idle detection, state retention, and partition assignment during rescaling.

### 13.3. Key Partitioning and Fan-Out

If an `orderId` has many update events, consistent partitioning by `orderId` makes keeping per-order state easier. However, joining two streams on a very common key can create massive fan-out that exceeds processing capacity.

Some aggregations like `SUM` and `COUNT` can run partial aggregation per key/window and then merge, but **deduplication must cover the full source scope**. If the same `eventId` is summed at two workers, mathematically sound merging still yields the wrong business number.

### 13.4. When Changing a Window Definition

Switching from event time to processing time is not just changing one field. It can:

- Change the state **key**.
- Change watermark, trigger, and late-event semantics.
- Make historical windows unrecoverable from old state that only stores `sum/count`.
- Alter dashboard numbers even when grand totals stay unchanged.
- Require a new contract version, replay from raw data, or cutover at an agreed milestone.

Do not restore state keyed by event time and reinterpret it as processing time merely because the key's data type is still `Instant`.

## 14. Backpressure, Latency, and SLAs

A stream may receive data faster than it can process. If the arrival rate is `5000 events/s` and processing capacity is `3000 events/s` for 10 minutes, the idealized backlog can grow by:

\[
(5000-3000)\times600=1{,}200{,}000\ \mathrm{events}.
\]

At that point, processing time can fall far behind event time — not because transactions occurred late, but because the system **is processing slowly**. If reporting uses processing-time windows, business time charts can become severely distorted under backpressure.

### 14.1. Latencies to Measure Separately

| Metric | Interpretation | Note |
|---|---|---|
| **Source-to-ingest lag** | `receivedAt - occurredAt` | Source clock may be skewed |
| **Ingest-to-process lag** | `processedAt - receivedAt` | Reflects queueing, scheduling, and processing |
| **End-to-end lag** | `publishedAt - occurredAt` | Tied to the SLA of event-time metrics |
| **Consumer lag** | Gap between source progress and consumer | Measured in messages/offsets or time depending on system |
| **Watermark lag** | Observation clock minus watermark | Not always equal to per-record lag |
| **Checkpoint duration** | Time to persist state/progress | Can grow as state grows |
| **Late-event ratio** | Late events / events in a defined scope | Must define denominator and period |
| **Correction frequency** | Number of revisions to published results | Helps evaluate window policy |

If a source has unreliable timestamps or wall-clock skew, latency metrics should flag anomalous data instead of silently replacing event time with processing time.

### 14.2. Backpressure Is Not a Watermark

**Backpressure** throttles flow so downstream components are not overwhelmed. **Watermarks** support decisions on event-time progression. When a consumer is slow, both backlog and watermark lag can grow, yet they are two distinct mechanisms.

Remediation may include: bounded queues, I/O batching, state optimization, controlled partition scaling, reducing join fan-out, improving sink throughput, and resource monitoring. Do not "fix lag" by dropping events with old timestamps without a business policy.

## 15. Checkpoints, Replay, and Exactly-Once Result Publication

Suppose an event is added to `WindowState` and the worker crashes before committing the offset. Upon restart, the source may redeliver that event. If simply added again, revenue is multiplied.

You must consider **all three boundaries**:

1. **Source:** offset/sequence, retention, replay capability.
2. **State:** accumulators, `seenEventIds`, timers, watermarks, window metadata.
3. **Sink:** result keys, versions, commit/upsert protocol, and side effects.

**At-least-once** typically permits reprocessing; deduplication/idempotency is required. **Exactly-once** in an engine has a specific scope; it does not automatically ensure external HTTP calls, databases, or APIs are invoked once without coordination.

A practical strategy may use:

```text
State key:
  (metric, windowStart, region)

State value:
  count, sumAmount, seenEventIds/window metadata

Output:
  metric, windowStart, windowEnd, region,
  count, sumAmount, resultVersion, isFinalByPolicy

Sink:
  UPSERT by key, accepting only newer versions
```

When corrections occur, old contributions must be stored or reconstructed if retraction is needed. If the sink is append-only, readers must know how to pick the right version; do not sum `v1, v2, v3` outputs as three independent windows.

## 16. Verification: Which Questions to Start With?

### 16.1. Invariants Over Closed Data Segments

For the 14 deliveries in the Java example:

```text
received=14
invalid=1
duplicate=1
late=2
filtered=1
unmatched=1
included=8

14 = 1 + 1 + 2 + 1 + 1 + 8
```

These branches are mutually exclusive **due to the processing order in the program**. In real systems, an event can both fail schema validation and have an old event time; reporting must state the **classification priority** or use multi-label counters with distinct denominators.

Invariants of the two sample reports:

```text
SUM(eventWindow.count) = 8
SUM(processingWindow.count) = 8

SUM(eventWindow.revenue) = 470000
SUM(processingWindow.revenue) = 470000

However:
eventWindow[09:00] != processingWindow[09:00]
```

With sliding windows or 1:N joins, do not expect row counts summed across windows/groups to equal unique events if one event is permitted to contribute multiple times.

### 16.2. Boundary Test Cases

1. **Exact window edge:** event `09:05:00` belongs to `[09:05,09:10)`, not `[09:00,09:05)`.
2. **Processing delay:** event `09:04:59` processed at `09:05:01`; verify two different keys.
3. **Out-of-order:** event `09:02` arrives after `09:06` but before the watermark closes the window; is it counted accurately under event time?
4. **Late:** event `09:02` arrives after watermark `09:05`; executes side-output/correction/drop policy as specified.
5. **Redelivery:** same `eventId`, identical business payload, new processing timestamp; not counted twice.
6. **Conflict:** same `eventId` with different amount; halt/quarantine, do not pick arbitrarily.
7. **Clock skew:** `processedAt < occurredAt`; do not infer the system "processed before occurrence" when clocks are not guaranteed synchronized.
8. **Zone:** event `2026-11-01T17:10Z` belongs to `02/11` in Vietnam.
9. **DST:** local-day window in New York during a DST transition is not necessarily 24 hours long.
10. **As-of join:** customer record effective at event time is chosen accurately without row multiplication.
11. **Multi-partition watermark:** does a slow/idle partition affect windows?
12. **Retry after crash:** do state, offsets, and sink reproduce the same results?
13. **Event-time rebuild:** re-running on the same snapshot/contract keeps event-time groups identical.
14. **Processing-time replay:** why can't processing-time groups be expected to stay identical without replaying old time metadata?
15. **State TTL:** when an event arrives after TTL, is the policy applied and metered?
16. **Backpressure:** push ingress past capacity; how do queue lag, watermark lag, state size, and SLAs respond?

### 16.3. Operational Metrics to Have

- Events received per partition and observation interval.
- Counts and monetary values of invalid, duplicate, conflict, late, unmatched, and included events.
- Consumer lag and ingress rate / processing rate.
- Distributions of `processedAt - occurredAt` and `processedAt - receivedAt`.
- Current watermark, watermark lag, and idle partition count.
- Open window count, state size, pending timers, and checkpoint duration.
- Provisional / final-by-policy / correction output counts per key.
- Retry/restore counts, sink conflicts, and catch-up duration after failure.
- Schema version, algorithm version, `ZoneId`, reference table version, and published results.

**Do not check only system-wide total revenue.** Two reports can have identical totals while having incorrect allocations across windows, days, regions, or business keys.

## 17. Common Pitfalls

| Pitfall | Consequence | Replacement rule |
|---|---|---|
| Using `Instant.now()` in each `map` to define revenue date | Replay changes groupings | Use `occurredAt`/event time per contract |
| Treating `receivedAt` as event time | Pushes delayed transactions into receipt date | Separate timestamp sources and business selection |
| Treating `processedAt` as authoritative for "latest record" | Old backfill can overwrite newer updates | Use reliable business version/sequence |
| Extracting date from UTC string for all reports | Wrong date in business timezone | `instant.atZone(zone).toLocalDate()` |
| Treating `LocalDateTime` as always an absolute instant | Offset, DST, and comparison bugs | Parse explicit offset/zone; store `Instant` |
| Adding exact 24 hours to define a calendar day | Wrong boundary in DST regions | Use next day's start-of-day in `ZoneId` |
| Using closed interval `[start,end]` | Events at exact `end` counted twice | Use `[start,end)` |
| Treating processing time past window end as data completeness | Closes event-time reports prematurely | Watermarks and late-event policy |
| Treating watermark as proof no old events remain | Silent loss of late events | Side output, correction, backfill |
| Using `COUNT` without publishing time axis | Readers misinterpret KPIs | Record `timeBasis` and window definition |
| Using `max(eventTime)` of one partition as global watermark | Slow partitions get treated as late | Multi-partition watermark strategy |
| Storing only `SUM` when old events can be updated/deleted | Unknown contribution to subtract | Per-event/business-version state or replay |
| Deduplicating by raw timestamp string | Same `Instant` with different offset counted twice | Normalize to `Instant` and `eventId` |
| Assuming Java `Stream` provides watermarks/checkpoints | Loss of recovery and time accuracy | Use an appropriate engine for continuous execution |
| Joining current customer table for historical data | Wrong region allocation at transaction time | Temporal/as-of join when contract requires |
| Checking only grand total | Hides cross-window errors | Reconcile by `(key,window)` |
| Writing both old and new result rows then calling `SUM` | Double-counts output versions | UPSERT/`resultVersion`/generation |
| Reducing watermark lag by dropping events arbitrarily | Missing data that is hard to detect | Monitor lag, backpressure, transparent policy |

## 18. Practice Exercises

1. Distinguish event time, ingestion time, and processing time for a transaction occurring at `09:02`, arriving at the broker at `09:07`, and processed at `09:08`. Compute both delays.
2. Tumbling windows are `[09:00,09:05)` and `[09:05,09:10)`. Which window does an event with event time `09:04:50` and processing time `09:05:02` enter on each axis?
3. Why does replaying the same event log on 05/11 produce a different **processing-time aggregation** than on 01/11, while event-time aggregation remains reproducible?
4. The watermark is at `09:05`, and an event arrives with event time `09:02`. Name three handling strategies and how results should be published when revisions are accepted.
5. Modify the Java example so `E07` is accepted even when late. What is needed to update the already-`EMIT`ted `09:00/Bắc` window without creating duplicate figures?
6. In the sample data, why does `eventRevenue = processingRevenue = 470000` yet `09:00` window revenue differs?
7. Change the simulation into an independent processing-time aggregation that does not drop events just for being late by event time. How might total revenue change? Clearly distinguish the new **included set**.
8. An event occurs at `2026-11-01T17:10Z`. What is its business date in `Asia/Ho_Chi_Minh`? Write the corresponding Java code.
9. In New York on a DST transition day, why shouldn't `start.plus(Duration.ofHours(24))` be used as the business day end?
10. A customer changes region from Bắc → Nam after the payment time. Write the temporal join condition to preserve the historical region upon replay.
11. Given `OrderPaid` and `RefundIssued`, explain why you cannot simply pick the record with the latest `processedAt` for an order.
12. A system has 8 partitions, and one temporarily stops emitting events. How can the combined watermark and idle-partition policy affect results?
13. An event has been added to revenue, then the worker crashes before committing its offset. Design state checkpointing, offsets, and an idempotent sink to avoid double-counting.
14. A pipeline receives 5,000 events/s but processes only 3,000 events/s for 10 minutes. Calculate backlog growth under a simple model and name at least five operational metrics to monitor.
15. Build a test matrix covering: out-of-order but not late, late past watermark, duplicate after retry, conflict with same `eventId`, missing reference, and events on exact window boundaries.
16. If a metric definition changes from event time to processing time, why can't you just relabel the dashboard while keeping the already-aggregated window data?

**Takeaway:** **Event time** answers *when the event occurred*; **processing time** answers *when the system processed it*. They can be far apart and vary across runs. Choose the right time axis **before creating window keys**, use `Instant` and `ZoneId` consistently, and explicitly specify `[start,end)` boundaries, watermarks, allowed lateness, and correction policies. In **DATA_PROCESSING**, from Java Collections/Stream API to batch, streaming, and distributed processing, trustworthy metrics require not only accurate summation but also **correct temporal grouping, state/offset control, resilience to replay/backpressure, and end-to-end output reconciliation**.
