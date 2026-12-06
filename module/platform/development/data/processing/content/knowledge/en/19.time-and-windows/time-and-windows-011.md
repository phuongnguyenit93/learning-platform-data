# Rules for Retaining or Dropping Data Beyond Allowed Lateness

## 1. Why Does Late-Arriving Data Need Its Own Policy?

In the **DATA_PROCESSING** module, data is read from Java Collections, files, queries, or event streams, then normalized, filtered, transformed, grouped, joined, and aggregated via the Java Stream API, batch, or distributed streaming systems. When processing events by business occurrence time, **generation order** frequently diverges from **receipt and processing order**.

A transaction occurs at **10:04:00 UTC**, yet network delays deliver it to the worker at **10:06:20 UTC**. If the revenue report uses event-time windows `[10:00,10:05)`, the transaction still belongs to that window. Shifting it to 10:05–10:10 merely because it arrived late alters the report's meaning.

However, the older window may already be published or its state purged. Thus the system must decide:

1. **Keep in open results** while the window has not reached its closing threshold.
2. **Accept within allowed lateness** and emit a revised result if a preliminary output was already published.
3. **Stop updating directly** once past the hard deadline, routing instead to side output, quarantine, or a repair workflow.
4. **Drop from real-time reporting with evidence** if the business tolerates a disclosed loss level.

There is no universal rule saying "delete anything over two minutes late." **Technical thresholds** must tie to watermarks, window lifetimes, result updatability, and business requirements.

### 1.1. Learning Objectives

Learners will:

- Distinguish out-of-order, receipt lag, and too-late relative to event-time windows.
- Understand watermarks, window end, allowed lateness, cutoffs, state TTL, and replay horizons.
- Define exact conditions at time boundaries, including zero allowed lateness.
- Design routing across `WINDOW_OPEN`, `LATE_CORRECTION`, `TOO_LATE`, `DUPLICATE`, and `INVALID`.
- Write Java 17 examples using `Instant`, `Duration`, `BigDecimal`, `Map`, and the Stream API.
- Guarantee idempotency across retries, `UPDATE/DELETE`, and corrections.
- Build batch repair, streaming side-output, and reconciliation strategies.
- Verify result completeness alongside state cost, checkpoints, and backpressure.

## 2. Times and States That Must Not Be Mixed

| Concept | Question answered | Example |
| --- | --- | --- |
| **Event time** | When did the transaction occur? | 10:04:00Z |
| **Ingestion/received time** | When did the gateway/broker receive it? | 10:06:20Z |
| **Processing time** | When did the worker execute the math? | 10:06:21Z |
| **Window** | Which business time span does it belong to? | [10:00,10:05) |
| **Watermark** | Which event-time point has the engine reached? | 10:05:30Z |
| **Allowed lateness / grace** | How long after closing threshold are updates still permitted? | 2 minutes |
| **State TTL** | Until when is keyed/window state kept? | Per window and recovery policy |
| **Business correction horizon** | How long can finalized figures still be adjusted? | Until period accounting close |

**Receipt delay** = `receivedAt − eventTime`, assuming clocks are reliably comparable. In the example, that is **2 minutes 20 seconds**. That figure **does not itself decide** whether the window remains updatable.

### 2.1. Out-of-Order Is Not Necessarily Too-Late

~~~text
Arrival stream:  A        B        C
Event time:    10:02    10:04    10:03
Receipt seq:     1        2        3
~~~

C arrives after B yet has an older event time. It is **out-of-order**. While the watermark for `[10:00,10:05)` remains below `windowEnd`, C applies normally. Never conclude an event is overdue simply because its `eventTime` is smaller than the highest `eventTime` seen so far.

### 2.2. Watermark Is Not `Instant.now()`

A watermark is an event-time progress mechanism governed by the engine contract. Some systems estimate it from the highest observed timestamp minus an out-of-order allowance; some connectors supply it directly. Watermarks are influenced by slow partitions, idle sources, corrupted future timestamps, and backpressure.

Never substitute processing time for watermarks or say "wall clock moved past the hour so the window is definitely closed." A batch backfill job replaying data from six months ago does not treat every event as overdue merely because it runs today.

## 3. Threshold Model: Window End, Grace, and Cutoff

Assume a half-open **tumbling event-time window**:

\[
W=[start,end).
\]

Let `G` be a non-negative grace `Duration`. For this lesson, the illustrative rule defines:

\[
cutoff = end + G.
\]

When the engine supplies current watermark **wm**, the classifier routes by:

\[
Route(wm,end,G)=
\begin{cases}
WINDOW\_OPEN & wm < end\\
LATE\_CORRECTION & end \le wm < cutoff\\
TOO\_LATE & wm \ge cutoff.
\end{cases}
\]

**Upper-bound convention:** a watermark equal to `cutoff` is already overdue. This is an explicit illustrative policy, **not a claim that every framework shares identical timers/triggers**. Some engines fire at `windowEnd − 1ms` or manage allowed lateness differently; check actual semantics before implementing.

### 3.1. Boundary Table with Two-Minute Grace

Window is **[10:00,10:05)**; `grace=2 minutes`; `cutoff=10:07`.

| Current watermark | Route | Meaning |
| --- | --- | --- |
| 10:04:59.999Z | WINDOW_OPEN | Initial closing threshold not yet reached |
| 10:05:00Z | LATE_CORRECTION | Past end, still inside grace |
| 10:05:30Z | LATE_CORRECTION | Revisions allowed if state/sink support it |
| 10:06:59.999Z | LATE_CORRECTION | Just before cutoff, revisions still allowed |
| **10:07:00Z** | **TOO_LATE** | Reached cutoff; overdue |
| 10:10:00Z | TOO_LATE | Sent to overdue processing path |

When `G=0`, `cutoff` equals `end`; under this policy `wm >= end` is already overdue. An event with `eventTime` at **exact 10:05:00** belongs to **[10:05,10:10)** — not as a late event of the prior window.

### 3.2. `WINDOW_OPEN` Does Not Certify On-Time Arrival

An event can have `eventTime < watermark` while `windowEnd > watermark`. `WINDOW_OPEN` then means only **the window remains open under processing rules**, not that the producer's clock is accurate or free of transport lag.

### 3.3. Never Equate Grace with `receivedAt − eventTime`

A record received 20 minutes late can still be accepted in a prior-day batch repair; conversely, a record received just seconds late can be overdue if the watermark already passed `cutoff` due to stream progress or bad timestamps.

## 4. Choosing Actions for Each Branch

| Route/policy | Behavior | Preconditions |
| --- | --- | --- |
| **WINDOW_OPEN** | Apply to state, await trigger or emit provisional | Valid key/window state |
| **LATE_CORRECTION** | Update window and emit revision/retraction/upsert | Inside grace, state intact, sink supports updates |
| **TOO_LATE_SIDE_OUTPUT** | Write idempotently to a repair stream | Business-critical, past cutoff |
| **QUARANTINE_FOR_REVIEW** | Isolate with reason and source metadata | Needs verification or manual review |
| **BATCH_RECOMPUTE** | Recompute window from authoritative snapshot | State expired yet report must be fixed |
| **POST_ADJUSTMENT** | Book adjustment entry in an allowed period | Prior accounting period locked |
| **DROP_WITH_AUDIT** | Skip real-time update; record metrics/minimal evidence | Loss permitted by business contract |
| **INVALID_TIME** | Flag parse/schema/time-quality error | Missing or malformed `eventTime`, not lateness |

**`TOO_LATE` does not mean corrupt data.** A valid payment may be overdue for a real-time dashboard yet must still be preserved for accounting. **Dropping from an aggregate** is not deleting the business audit trail.

### 4.1. Illustrative Processing Flow

~~~mermaid
flowchart TD
    A["Receive record + source metadata"] --> B{"Schema / event time valid?"}
    B -->|No| X["INVALID -> quarantine"]
    B -->|Yes| C["Resolve event identity / dedup"]
    C -->|Already decided| D["DUPLICATE -> do not reapply"]
    C -->|First seen| E["Compute window from eventTime"]
    E --> F["Get watermark + grace policy"]
    F --> G{"wm < windowEnd?"}
    G -->|Yes| H["WINDOW_OPEN -> update state"]
    G -->|No| I{"wm < cutoff?"}
    I -->|Yes| J["LATE_CORRECTION -> update + revision"]
    I -->|No| K["TOO_LATE -> side output / review / drop"]
    H --> L["Durable result + checkpoint"]
    J --> L
    K --> M["Durable route/audit decision"]
    M --> L
~~~

Invalid records, `eventId` conflicts, or failed side-output sinks need separate error states; never lump everything into `TOO_LATE` and retry infinitely.

### 4.2. Minimal Audit Schema

~~~text
sourceSystem, topic/partition/offset or sourcePosition
eventId / idempotency key
eventTime, receivedAt, windowStart, windowEnd
watermarkAtDecision, allowedLateness, cutoff
route, reasonCode, policyVersion
outputRevision or repairCaseId
decisionCommittedAt, transaction/checkpointRef
~~~

This metadata explains **why an event was excluded from a report** and verifies whether post-crash replays reached consistent decisions. Do not retain sensitive payloads forever merely to back a dashboard.

## 5. Running Sample Data

Task: aggregate USD transactions by **(customerId, windowStart, currency)** using 5-minute event-time tumbling windows with `grace=2 minutes`. Watermarks are **injected by engine/test**, never computed from the worker's wall clock.

| Arrival | eventId | eventTime | Watermark at processing | Amount USD | Decision |
| ---: | --- | --- | --- | ---: | --- |
| 1 | e-1 | 10:01:00 | 10:03:00 | 10.00 | WINDOW_OPEN |
| 2 | e-2 | 10:04:00 | 10:05:30 | 5.00 | LATE_CORRECTION |
| 3 | e-3 | 10:02:00 | 10:07:00 | 2.50 | TOO_LATE |
| 4 | e-4 | 10:05:00 | 10:07:00 | 7.00 | WINDOW_OPEN, next window |
| 5 | e-2 replay | 10:04:00 | 10:07:10 | 5.00 | DUPLICATE |

All timestamps are **29/11/2026 UTC**. Logical outcomes:

- Window **[10:00,10:05)**: A = 10.00 + 5.00 = **15.00 USD**, count=2.
- Window **[10:05,10:10)**: A = **7.00 USD**, count=1.
- `e-3` is technically overdue, recorded separately in the too-late branch with **2.50 USD**.
- `e-2 replay` is not added again, even though the watermark at replay passed `cutoff`.
- Directly applied total = **22.00 USD** (3 unique events).
- If the business must recognize all four valid `eventId`s, authoritative total = **24.50 USD**; the **2.50 USD** difference requires a repair/adjustment workflow.

Counts here track **source delivery occurrences** during classification: **5 = 2 window-open + 1 late accepted + 1 too late + 1 duplicate**.

## 6. Java 17: Classifying by Watermark and Updating State

The example below is an in-RAM simulation runnable on Java 17+. It intentionally separates **supplied watermarks** from `eventTime`; it does not implement source watermarks, state stores, or distributed transactions.

Contract:

- Events have parsed `eventTime` as `Instant` and exact scale-2 `BigDecimal` USD amounts.
- Each `eventId` is business-unique; same ID and payload is duplicate, same ID and different payload is conflict.
- Watermarks in tests never decrease.
- Fixed 5-minute windows aligned to Unix epoch, 2-minute grace.
- Overdue events go only to the `tooLate` map, excluded from `totals`.
- Deduplication runs before lateness checks so replays do not alter prior decisions.

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.EnumMap;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LateWindowExample {
    enum Route {
        WINDOW_OPEN, LATE_CORRECTION, TOO_LATE, DUPLICATE
    }

    record Event(
        String id, String customerId, String currency,
        BigDecimal amount, Instant eventTime
    ) {}

    record Input(Event event, Instant watermark) {}

    record WindowKey(
        String customerId, String currency, Instant start
    ) {}

    record Summary(long count, BigDecimal total) {
        Summary add(BigDecimal amount) {
            return new Summary(
                Math.addExact(count, 1L), total.add(amount));
        }
    }

    static class Processor {
        private final Duration windowSize;
        private final Duration grace;
        private final Map<String, Event> seen = new HashMap<>();
        private final Map<String, Event> tooLate = new HashMap<>();
        private final Map<WindowKey, Summary> totals =
            new HashMap<>();
        private Instant previousWatermark = null;

        Processor(Duration windowSize, Duration grace) {
            Objects.requireNonNull(windowSize, "windowSize");
            Objects.requireNonNull(grace, "grace");
            if (windowSize.isZero() || windowSize.isNegative()
                    || windowSize.getNano() != 0
                    || grace.isNegative()) {
                throw new IllegalArgumentException(
                    "Invalid window size or grace");
            }
            this.windowSize = windowSize;
            this.grace = grace;
        }

        static void validate(Event e) {
            Objects.requireNonNull(e, "event");
            if (e.id() == null || e.id().isBlank()
                    || e.customerId() == null
                    || e.customerId().isBlank()
                    || !"USD".equals(e.currency())
                    || e.amount() == null
                    || e.amount().signum() < 0
                    || e.amount().scale() != 2
                    || e.eventTime() == null) {
                throw new IllegalArgumentException("Invalid event");
            }
        }

        Instant windowStart(Instant instant) {
            long seconds = instant.getEpochSecond();
            long width = windowSize.getSeconds();
            long start = Math.multiplyExact(
                Math.floorDiv(seconds, width), width);
            return Instant.ofEpochSecond(start);
        }

        Route classify(Instant watermark, Instant end) {
            Instant cutoff = end.plus(grace);
            if (watermark.isBefore(end)) {
                return Route.WINDOW_OPEN;
            }
            if (watermark.isBefore(cutoff)) {
                return Route.LATE_CORRECTION;
            }
            return Route.TOO_LATE;
        }

        Route process(Input input) {
            Objects.requireNonNull(input, "input");
            Event e = input.event();
            Instant wm = Objects.requireNonNull(
                input.watermark(), "watermark");
            validate(e);

            if (previousWatermark != null
                    && wm.isBefore(previousWatermark)) {
                throw new IllegalStateException(
                    "Watermark regression in example");
            }
            previousWatermark = wm;

            Event old = seen.get(e.id());
            if (old != null) {
                if (!old.equals(e)) {
                    throw new IllegalStateException(
                        "Conflicting eventId");
                }
                return Route.DUPLICATE;
            }

            Instant start = windowStart(e.eventTime());
            Instant end = start.plus(windowSize);
            Route route = classify(wm, end);

            if (route == Route.TOO_LATE) {
                tooLate.put(e.id(), e);
            } else {
                WindowKey key = new WindowKey(
                    e.customerId(), e.currency(), start);
                totals.compute(key, (k, state) -> state == null
                    ? new Summary(1L, e.amount())
                    : state.add(e.amount()));
            }

            // Record decision ledger after RAM state operations.
            seen.put(e.id(), e);
            return route;
        }

        Map<WindowKey, Summary> totals() {
            return Map.copyOf(totals);
        }

        Map<String, Event> tooLate() {
            return Map.copyOf(tooLate);
        }
    }

    static Event event(String id, String time, String amount) {
        return new Event(
            id, "A", "USD", new BigDecimal(amount),
            Instant.parse(time));
    }

    static Input arrival(Event event, String watermark) {
        return new Input(event, Instant.parse(watermark));
    }

    public static void main(String[] args) {
        Processor p = new Processor(
            Duration.ofMinutes(5), Duration.ofMinutes(2));

        Event e1 = event(
            "e-1", "2026-11-29T10:01:00Z", "10.00");
        Event e2 = event(
            "e-2", "2026-11-29T10:04:00Z", "5.00");
        Event e3 = event(
            "e-3", "2026-11-29T10:02:00Z", "2.50");
        Event e4 = event(
            "e-4", "2026-11-29T10:05:00Z", "7.00");

        List<Input> rows = List.of(
            arrival(e1, "2026-11-29T10:03:00Z"),
            arrival(e2, "2026-11-29T10:05:30Z"),
            arrival(e3, "2026-11-29T10:07:00Z"),
            arrival(e4, "2026-11-29T10:07:00Z"),
            arrival(e2, "2026-11-29T10:07:10Z")
        );

        EnumMap<Route, Integer> counts =
            new EnumMap<>(Route.class);
        for (Input row : rows) {
            Route route = p.process(row);
            counts.merge(route, 1, Math::addExact);
        }

        Instant t1000 =
            Instant.parse("2026-11-29T10:00:00Z");
        Instant t1005 =
            Instant.parse("2026-11-29T10:05:00Z");

        System.out.println(counts);
        // WINDOW_OPEN=2, LATE_CORRECTION=1,
        // TOO_LATE=1, DUPLICATE=1.

        System.out.println(p.totals().get(
            new WindowKey("A", "USD", t1000)));
        // Summary[count=2, total=15.00]

        System.out.println(p.totals().get(
            new WindowKey("A", "USD", t1005)));
        // Summary[count=1, total=7.00]

        System.out.println(p.tooLate().size()); // 1
    }
}
~~~

### 6.1. Why Use `Math.floorDiv`?

For event-time tumbling windows aligned to Unix epoch:

\[
start=\left\lfloor\frac{epochSeconds}{windowSeconds}\right\rfloor
\times windowSeconds.
\]

`Math.floorDiv` floors negative pre-1970 timestamps accurately. For timestamps carrying nanoseconds, using `epochSecond` places records into the proper whole-second window; an event at exact `end` enters the new window.

### 6.2. Why Deduplicate Before Checking Overdue Status?

`e-2` was accepted at `watermark=10:05:30`, and later redelivered by the broker at `watermark=10:07:10`. A decision was already recorded for **the same `eventId` and payload**, so the replay neither re-adds the event nor pushes `e-2` into the overdue side output.

Conversely, **same `eventId` with different payload** is a conflict, not a duplicate. Production needs a stable fingerprint of the business payload, excluding fields like `receivedAt` that change across redeliveries.

### 6.3. Limitations of the Java Example

Maps and decision ledgers live **in RAM** and vanish on JVM crash. The example lacks source watermarks, engine out-of-order handling, state TTL, checkpoints, atomicity between aggregates and side outputs, versioned sinks, and multi-JVM coordination. Real deployments must persist state and commit evidence durably with idempotent side effects and race-condition guards.

The code also does not emit correction payloads to a sink. Route `LATE_CORRECTION` merely indicates **state updated and a new version should emit if prior output existed**, rather than guaranteeing dashboards already see the revision.

### 6.4. Reconciliation Using Stream API

Within the scope of `p` and the defined records above, you can run:

~~~java
Map<WindowKey, Summary> snapshots = p.totals();

long accepted = snapshots.values().stream()
    .mapToLong(Summary::count)
    .reduce(0L, Math::addExact);

BigDecimal usdTotal = snapshots.values().stream()
    .map(Summary::total)
    .reduce(BigDecimal.ZERO, BigDecimal::add);

System.out.println(accepted); // 3
System.out.println(usdTotal); // 22.00
~~~

This includes only **accepted window contributions**, excluding overdue `e-3`. With hopping windows, one event can enter multiple windows, so summed window counts need not equal unique logical events.

## 7. Preliminary, Correction, and Final-by-Policy

A window can transition across:

~~~text
OPEN
  -> INITIAL_RESULT / PRELIMINARY
  -> GRACE_OPEN
  -> FINAL_BY_TECHNICAL_POLICY
  -> (if needed) REPAIRED_BY_NEW_REPORT_VERSION
~~~

A preliminary output is not immutable. When a late event arrives within grace, emit a **revision**:

~~~text
window = [10:00,10:05), customer=A, currency=USD
revision 1: count=1, total=10.00
revision 2: count=2, total=15.00
reason: LATE_CORRECTION
supersedes: revision 1
~~~

If the sink performs keyed upserts per window, revision 2 replaces revision 1. If the sink appends two snapshots and a consumer sums both 10.00 and 15.00, the output becomes an erroneous **25.00**. Append-only sinks require retractions, deltas with idempotency keys, or consumer logic selecting the active revision.

**Final-by-policy** means only that the window closed per technical rules; business rules may still mandate revisions afterward. Never claim "100% complete" when a `TOO_LATE` branch or revision flow exists.

## 8. State TTL and Correction Horizons Are Not the Same Thing

| State/retention type | Example key | Goal |
| --- | --- | --- |
| Window state | `(customerId,currency,windowStart)` | Keep summary until safe to close |
| Dedup state | `eventId → fingerprint/decision` | Prevent replays and double processing |
| Correction ledger | `(windowKey,revision)` | Prevent duplicate writes of output versions |
| Side-output queue | `eventId → reason/sourceRef` | Hold too-late records awaiting repair |
| Source retention | `topic/partition/offset` or log | Enable source replay |
| Audit retention | `decisionId/policyVersion` | Trace drop/retain decisions |
| Business correction horizon | `reportingDate/accountingPeriod` | Govern which periods remain editable |

If `grace=10 minutes` yet window state expires after 2 minutes, the system cannot apply corrections as promised. If dedup TTL is 1 minute while brokers can replay a day later, events get double-counted even while window state stays open.

### 8.1. When Window State Has Already Been Deleted

Never create fresh state starting at **sum=0, add the late event**, and publish that as the complete total. Consider instead:

- Restoring window snapshot/checkpoint.
- Looking up the committed summary version.
- Recomputing from an authoritative source.
- Recording a versioned adjustment linked to the original transaction.
- Quarantining if the data needed for editing cannot be verified.

This differs from parse errors. Use a reason such as **`STATE_EXPIRED_FOR_CORRECTION`** to trigger dedicated repair handling.

### 8.2. Conditions for Releasing State

Beyond `watermark >= cutoff`, ensure no uncommitted in-flight updates remain, required outputs persisted durably, side outputs saved, checkpoints are recoverable, and a repair process exists if business rules require it.

Never purge source/dedup ledgers on a wall-clock timer while replay or correction horizons remain active.

## 9. Business Decisions: Real-Time Speed vs. Authoritative Source

Not all overdue records should be treated identically.

| Scenario | Post-grace choice | Why |
| --- | --- | --- |
| Revenue trend dashboard | Side output + hourly repair | Needs fast display while still reconciling |
| Payment settlement | Transaction ledger + mandatory correction | Never drop payments just because real-time window closed |
| Security alerting | Suppress stale alerts; keep forensics | Preserves investigation trail |
| Best-effort telemetry | Drop with audit if SLA permits | Saves state/cost |
| Critical device monitoring | Quarantine and notify source owner | Overdue readings still hold value |
| Closed accounting report | Adjustment in appropriate period | Never silently rewrite locked periods |

Whenever dropping, track counts, reasons, time spans, and missing ratios. **Never publish a report that dropped valid events as if it were the complete dataset.**

## 10. Watermarks with Multiple Partitions and Skewed Data

In distributed streaming, partitions advance at different rates:

~~~text
partition-0 watermark = 10:10
partition-1 watermark = 10:04
~~~

If a window operator consumes both partitions, global progress is not 10:10 just because partition-0 is ahead. Many engines combine watermarks using the **slowest active input**, paired with dedicated idle-source detection.

### 10.1. Idle Partitions

When partition-1 emits no events for a long period, its watermark stalls and prevents windows from closing. **Idle-source detection** temporarily bypasses quiet partitions so pipeline progress doesn't hang.

However, if that partition later resumes with older `eventTime`s, those events may be classified late. Design:

- Idleness criteria, timeout threshold, and resumption behavior.
- Rules for handling old events once a source resumes.
- Per-partition watermark-lag and watermark-stall metrics.
- Never using the fastest partition's watermark to force-close all windows.
- Retaining side outputs/repairs for technically overdue valid records.

### 10.2. Future Timestamps Causing Premature Closure

A producer accidentally sends `eventTime` in year 2099. If watermarks derive from max observed timestamps, that bad timestamp shoots the watermark forward and drops normal traffic en masse.

Validate **timestamp ranges, clock skew, and source quality** before letting timestamps drive watermarks. Erroneous future timestamps are **`INVALID/FUTURE_EVENT_TIME`**, distinct from window lateness. Never push watermarks backward in engines requiring monotonicity; use appropriate recovery/re-initialization workflows instead.

### 10.3. Backpressure and Watermarks

A slow sink queues up batches; events still hold older `eventTime`s while processing wait climbs. Use bounded queues, cap in-flight work, and align checkpoints with source commits so messages are not marked complete merely upon entering a buffer.

Raising grace does not fix a sink bottleneck; measure latency, queue depth, watermark lag, and committed throughput.

## 11. Late UPDATE and DELETE Are Not Simple Additions

A CDC update can modify `customerId`, `amount`, or `eventTime` of an entity:

~~~text
before: order-17, customer=A, 10.00 USD, eventTime=10:04
after:  order-17, customer=B, 12.00 USD, eventTime=10:06
~~~

Once the new revision is source-confirmed:

1. Retract old contribution from `A / window [10:00,10:05)`.
2. Apply new contribution to `B / window [10:05,10:10)`.
3. Emit corrections or output versions for both groups.
4. Commit entity state, aggregate state, and source progress consistently.

If the old window already passed grace yet business rules mandate correction, never skip retracting and add only the new side. Run a versioned, reconciled **repair/compensation**.

### 11.1. Event Time Differs from Update Order

A fresh CDC UPDATE today can revise a transaction that occurred yesterday. Using **`MAX(eventTime)`** to pick the latest revision can mistakenly drop the newer update. Rely on source revision, log position, or transaction sequence within source bounds; use event time / effective time to assign groups and windows.

With bitemporal data, also separate **valid time** (when price/rule took effect) from **system time** (when the system learned of the change). Past-grace edits may require retaining both published history and new amendments.

## 12. Sink Outputs: Upsert, Retraction, and Versioning

Accepting a late event does not guarantee users see right numbers unless sinks/consumers understand corrections.

| Sink semantics | Two emissions: 10.00 then 15.00 | Proper usage |
| --- | --- | --- |
| Upsert snapshot | Revision 1 → revision 2 | Only latest revision takes effect |
| Retract + insert | REMOVE 10.00, ADD 15.00 | Apply change pair once |
| Delta | +5.00 with unique `correctionId` | Idempotent delta addition |
| Append-only snapshots | Two records 10.00 and 15.00 | Select latest version; never add snapshots |
| Versioned report files | `report-v1` and `report-v2` | Publish manifest/pointer to new version |
| Accounting adjustment | Entry `+5.00` with reference | Never silently overwrite closed period |

### 12.1. Crash Immediately After Sink Write

~~~text
t0  e-2 arrives within grace
t1  Aggregate A/window 10:00 rises from 10.00 to 15.00
t2  Sink writes revision 2 successfully
t3  Worker crashes before source checkpoint
t4  Broker replays e-2; watermark is now past cutoff
~~~

Checking only the watermark at `t4` shunts `e-2` into too-late even though it was **already counted** at `t2`. Durable dedup/decision ledgers, idempotent sinks, or coordinated transactions/checkpoints are required to prevent conflicting side effects.

### 12.2. Timeout Does Not Prove Rollback

On a sink timeout, the transaction may have committed while the response got lost. Before retrying, query by **`windowKey`, `revision`, `correctionId`, and checksum**. If the exact result already exists, record success. If the same key/revision holds a different payload, raise **`OUTPUT_CONFLICT`** instead of silently overwriting.

### 12.3. One Event Can Impact Multiple Windows

In hopping windows, a single event spans multiple windows. When `UPDATE/DELETE` modifies that event, retract/reapply across **all affected windows**. In session windows, late events can bridge two sessions requiring merges/retractions rather than simple appends.

## 13. Business Dates and Timezones

For daily revenue reports, windows must match **business days** and timezones, not just UTC calendar dates.

~~~text
2026-11-29T16:59:59Z -> 23:59:59 on 29/11 in Vietnam
2026-11-29T17:00:00Z -> 00:00:00 on 30/11 in Vietnam
~~~

Under `Asia/Ho_Chi_Minh` with midnight cutoff, those two events belong to two different dates. A record occurring before midnight yet processed the next day stays on its occurrence date under event-time revenue contracts.

### 13.1. Calendar Windows Differ from Fixed 24-Hour Windows

In DST regions, calendar days can span 23 or 25 hours:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneId;

ZoneId zone = ZoneId.of("America/New_York");
LocalDate day = LocalDate.of(2026, 11, 1);
Instant start = day.atStartOfDay(zone).toInstant();
Instant end = day.plusDays(1).atStartOfDay(zone).toInstant();

System.out.println(Duration.between(start, end).toHours());
// 25 on the DST fall-back day in New York.
~~~

`Duration.ofDays(1)` is always 24 hours and cannot represent local DST days automatically. For 06:00 cutoffs or special shift schedules, use a versioned **business calendar** and policy.

### 13.2. Transaction Date Differs from Accounting Date

A valid transaction can occur on 29/11 yet post on 30/11. Transaction-date reports use `paidAt/occurredAt`, whereas accounting reports use authoritative posting dates. Stream late-data cutoffs do not determine whether locked accounting periods may be edited.

## 14. Batch Backfill, Repair, and Full Recomputation

A historical batch job may process data from six months ago for a **specified snapshot and period**. Never mark the whole batch overdue merely because `Instant.now()` is six months ahead of `eventTime`.

### 14.1. Overdue Data Repair Workflow

~~~mermaid
flowchart LR
    A["Too-late side output"] --> B["Durable repair queue"]
    B --> C["Fetch authoritative snapshot + dedup"]
    C --> D["Recompute affected window / prove delta"]
    D --> E["Reconcile count, sum, currency"]
    E --> F["Publish version / adjustment"]
    F --> G["Mark repair committed"]
~~~

A repair run should persist event identities, source positions, window/key/currency, `policyVersion`, `sourceSnapshotId`, `runId`, `outputVersion`, and deterministic replay metadata.

### 14.2. Replacement Differs from Delta

Real-time reports showed `22.00 USD`; after authoritative batch reconciliation, the true figure is `24.50 USD`.

- **Full replacement:** publish snapshot `24.50` superseding `22.00`.
- **Proven delta:** emit correction `+2.50` with an idempotency key when no other changes occurred.

Never add `22.00 + 24.50 = 46.50`. For `UPDATE/DELETE`/group changes, derive deltas from before/after images or recompute fully from snapshots.

### 14.3. Side-Output Sink Failures

A too-late event routed to repair whose queue write fails is not resolved. Use retries/idempotency, transactional outboxes, or aligned checkpoints; never commit source progress past a record that failed to persist.

## 15. Choosing Grace from Data and SLOs, Not Gut Feeling

No magic 2, 10, or 30 minutes works everywhere. Measure real latency and simulate watermarks on representative traces.

### 15.1. What to Measure?

- `receivedAt − eventTime` for trustworthy source clocks: p50/p95/p99/p99.9.
- Watermark lag, watermark stalls, and inter-partition skew.
- Shares of `WINDOW_OPEN`, `LATE_CORRECTION`, `TOO_LATE`, `DUPLICATE`.
- Active key-windows, state bytes, checkpoint sizes, and restore durations.
- Correction write load on sinks and output revisions per window.
- Repair backlog, oldest pending event, and repair turnaround time.
- Divergence between real-time outputs and authoritative batch.

If p99 source→receipt lag is six minutes, a one-minute grace yields many overdue records. However, **you cannot deduce the exact `TOO_LATE` rate from p99 lag alone**, since outcomes depend on watermarks, `windowEnd`, and per-partition progress.

### 15.2. Cost of Increasing Grace

Larger grace keeps window state alive longer, raising RAM/disk usage, checkpoint bytes, restore times, and correction volume. With high key cardinality or hot-key skew, costs climb sharply.

Balance **latency SLOs, completeness, state budgets, sink capabilities, correction costs, and business correction horizons**. Never hike grace just to make drop metrics look smaller if doing so destabilizes the state store.

### 15.3. Policy Changes Must Be Versioned

If one run uses `grace=2 minutes` and another uses 20 minutes, they classify the same source into different sets. Store **`latePolicyVersion`**, window definitions, timezone/cutoffs, and watermark strategies. Backfills or policy updates need provenance and reconciliation—never silent mutations of published outputs.

## 16. Observability, Metrics, and Invariants

| Metric | Meaning |
| --- | --- |
| `events_received_total` | Source occurrences received |
| `events_invalid_time_total` | Invalid timestamps |
| `events_window_open_total` | Applied while window open |
| `events_late_accepted_total` | Applied within grace |
| `events_too_late_total` | Exceeded technical cutoff |
| `events_duplicate_total` | Recognized duplicate replays |
| `events_dropped_total` | Dropped per policy |
| `events_quarantined_total` | Isolated awaiting inspection |
| `corrections_committed_total` | Committed output revisions |
| `repair_queue_size` / `oldest_repair_age` | Backlog and pending age |
| `watermark_lag_seconds` | Watermark progress lag per engine |
| `active_window_state_bytes` | Keyed/window state footprint |
| `checkpoint_age_seconds` | Age of durable checkpoint |
| `state_expired_for_correction_total` | Old state missing when correction arrived |
| `future_event_clock_skew_total` | Anomalous future timestamps |

### 16.1. Occurrence Conservation Invariant

When each occurrence takes exactly one branch and none remain pending:

\[
N_{\mathrm{received}} =
N_{\mathrm{windowOpen}}+
N_{\mathrm{lateAccepted}}+
N_{\mathrm{tooLate}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{invalid}}.
\]

In the example:

\[
5=2+1+1+1+0.
\]

Count across applied tumbling windows:

\[
N_{\mathrm{applied}}
=\sum_{window,key}count(window,key)=3.
\]

Applied amount = **22.00 USD**, whereas total across four unique valid events = **24.50 USD**. The **2.50 USD** gap must be accounted for by overdue `e-3` and repair status. Never publish 22.00 as full figures when authoritative rules require completeness.

### 16.2. Window-Level Reconciliation

Matching grand totals never prove individual windows right, especially if `receivedAt` and `eventTime` were confused. Compare **(windowStart, groupKey, currency, policyVersion)** and correction counts. For hopping windows, one event maps to multiple windows; summed window counts match **event–window assignments**, not unique event counts.

Avoid attaching raw `eventId`/`customerId` as metric labels due to high cardinality and sensitive data; keep detailed traces in access-controlled audit logs.

## 17. Common Design Mistakes

**Using `receivedAt − eventTime > grace` as the sole criterion.** That is ingest delay, not watermark/window progress.

**Using `processingTime` instead of `eventTime`.** Retrying the same event moves it to a different window.

**Equating out-of-order with too-late.** Windows can still be open despite reordered arrivals.

**Confusing `[start,end)` boundaries.** Events at exact `end` enter the new window.

**Failing to define exact watermark cutoff inequality.** Two workers can classify boundary events differently.

**Mixing `INVALID_EVENT_TIME` with `TOO_LATE`.** Blurs source data bugs with lateness.

**Dropping without auditing.** Dashboards claim completeness while omitting valid transactions.

**Accepting corrections while consumers sum snapshots.** 10.00 + 15.00 becomes 25.00.

**Dedup TTL expiring before replay horizon.** Same event gets applied twice.

**Deleting state while corrections are in flight.** Leaves state and checkpoints inconsistent.

**Handling `UPDATE` as `INSERT`.** Forgets to retract prior group/window.

**Driving watermarks by the fastest partition.** Drops slow-partition data en masse.

**Not guarding against future timestamps.** One bad record pushes watermarks too far ahead.

**Not re-measuring state after increasing grace.** Checkpoints and recovery times balloon.

**Forgetting timezone/cutoff.** Revenue shifts onto the wrong business day.

**Having no owner for side-output backlogs.** Events aren't dropped, yet never get repaired either.

## 18. Test Matrix and Fault Injection

| Test | Condition | Expected |
| --- | --- | --- |
| T01 | Window `[10:00,10:05)`, `wm=10:04:59.999` | `WINDOW_OPEN` |
| T02 | `wm` exact `10:05`, grace 2m | `LATE_CORRECTION` per lesson rules |
| T03 | `wm=10:06:59.999`, grace 2m | `LATE_CORRECTION` |
| T04 | `wm` exact cutoff `10:07` | `TOO_LATE` |
| T05 | `Grace=0`, `wm` exact `end` | `TOO_LATE` |
| T06 | `EventTime` exact `10:05:00` | Belongs to `[10:05,10:10)` |
| T07 | Out-of-order yet window still open | Applied normally |
| T08 | High receipt lag, `wm` still before `end` | Not dropped |
| T09 | Null/invalid event time | `INVALID_EVENT_TIME` |
| T10 | Far-future timestamp | Clock-skew check; does not advance watermark |
| T11 | Replay `e-2` past cutoff | `DUPLICATE`, no double-count |
| T12 | Same ID, different amount | `EVENT_ID_CONFLICT` |
| T13 | Replay too-late `e-3` | Does not create two repair cases |
| T14 | Late correction v2 delivered twice | Idempotent sink |
| T15 | Sink timeout after commit | Reconcile via revision/`correctionId` |
| T16 | Window state lost before correction | `STATE_EXPIRED`, repair |
| T17 | Dedup TTL shorter than replay horizon | Catches double-apply risk |
| T18 | Multi-partition skewed watermarks | Does not pick max watermark |
| T19 | Idle partition resumes | Follows idleness policy |
| T20 | Decreasing watermark in Java demo | Rejects regression |
| T21 | Hopping window | Reconciles assignment counts |
| T22 | `UPDATE` changes customer/window | Retract old, apply new |
| T23 | `DELETE` past closed period | Adjustment/repair per contract |
| T24 | Vietnam day boundary at 17:00 UTC | Correct business date |
| T25 | 25-hour DST day | Calendar window does not assume 24h |
| T26 | Batch backfill six months prior | Never auto-dropped against `now` |
| T27 | Changing grace/timezone across runs | Policy versioning and reconciliation |
| T28 | 5 sample occurrences | Routes 2/1/1/1, accepted amount 22.00 |
| T29 | 4 logical events | Source total 24.50, gap 2.50 |
| T30 | Side-output write failure | No false completion checkpoint |
| T31 | Crash after sink write before source commit | Replay does not double-apply |
| T32 | Backpressure builds deep queue | Bounded queues and proper progress |
| T33 | Two corrections share revision, differ in payload | `OUTPUT_CONFLICT` |
| T34 | Raising grace under high cardinality | Benchmark resources and recovery |
| T35 | Repair backlog breaches SLA | Alert and escalation |

### 18.1. Testing Exact Boundaries

Beyond normal records, test **`wm=end−1ns`**, **`wm=end`**, **`wm=cutoff−1ns`**, **`wm=cutoff`**, plus events right at `windowEnd`. If the engine supports only milliseconds, test at true precision without assuming nanoseconds survive everywhere.

## 19. Practice Exercise: Overdue Transactions Without Losing Money

Pipeline:

~~~text
Kafka -> validate/normalize -> dedup eventId
      -> 5-minute event-time window + 2-minute grace
      -> BigDecimal sum by (customerId,currency,window)
      -> upsert dashboard
      -> too-late side output -> repair batch
~~~

Assume `paidAt` is the authoritative event time; `receivedAt` is for metrics only. The real-time dashboard accepts preliminary outputs, while final financial reports must include every valid transaction.

**Requirements:**

1. Design the event schema including `eventId`, source position, `paidAt`, `receivedAt`, `currency`, `amount`, `schemaVersion`.
2. Specify `WINDOW_OPEN`, `LATE_CORRECTION`, and `TOO_LATE` thresholds with exact inequalities.
3. Define a sink supporting upserts/retractions by window revision.
4. Explain why replaying `e-2` past cutoff must yield `DUPLICATE` rather than re-applying or spawning a side-output entry.
5. Choose among side output, quarantine, or repair for overdue `e-3` given financial accuracy rules.
6. Define separate state TTL, dedup TTL, broker retention, and audit retention.
7. Describe idle partitions, future timestamps, backpressure, and watermark skew.
8. For CDC `UPDATE` changing `paidAt`/`customerId`, design retract-old and apply-new.
9. Provide checkpoints/transactions or idempotent sinks covering crashes after write before commit.
10. Design batch repair with `runId`, snapshot, `policyVersion`, `outputVersion`, and reconciliation.
11. Instrument late accepted, too late, dropped, correction count, and repair backlog.
12. Evaluate increasing grace from 2 to 20 minutes across resources, completeness, and latency.
13. Write tests for `grace=0` and watermark at exact `cutoff`.
14. Reconcile real-time `22.00` against authoritative `24.50 USD` on the same snapshot.

### 19.1. Extended Java Practice

Building on `LateWindowExample`:

- Add `reasonCode` and `latePolicyVersion` to `Decision`.
- Implement an idempotent side-output sink keyed by `eventId`.
- Persist `seen`/`tooLate` behind a durable state-store interface.
- Emit output revisions inside the `LATE_CORRECTION` branch.
- Add tests for `wm=end`, `wm=cutoff`, and negative pre-epoch timestamps.
- Test ID conflicts and replays after restore.
- Add multiple currencies without ever mixing currencies during reconciliation.
- Implement a batch recomputation for the 10:00 window from an authoritative source.

## 20. Pre-Deployment Checklist

- [ ] Separated event time, ingestion time, and processing time.
- [ ] Published `[start,end)` windows, grace, cutoff, and boundary inequalities.
- [ ] Verified actual framework watermark and allowed-lateness semantics.
- [ ] Separated routes for `WINDOW_OPEN`, `LATE_CORRECTION`, `TOO_LATE`, `DUPLICATE`, and `INVALID`.
- [ ] Business owners approved `KEEP`, `CORRECT`, `SIDE_OUTPUT`, `QUARANTINE`, or `DROP`.
- [ ] No critical transactions are silently lost when real-time windows close.
- [ ] Sink supports revisions/upserts/retractions or an equivalent repair workflow.
- [ ] Dedup/correction ledgers withstand retries across the cutoff boundary.
- [ ] State TTL aligns with grace, replay horizon, and correction horizon.
- [ ] Source/state/sink/side-output commits support recovery and idempotency.
- [ ] Handled clock skew, future timestamps, watermark stalls, idle partitions, and backpressure.
- [ ] Defined timezone, business cutoff, and policy version if using a business calendar.
- [ ] Batch backfills never classify by worker wall clock.
- [ ] Metrics, audits, repair owners, and backlog alerts are in place.
- [ ] Reconciled by window, key, currency, and authoritative snapshot.
- [ ] Tested cutoff equality, zero grace, `UPDATE/DELETE`, crashes, and multiple partitions.

**Conclusion:** Rules for retaining or dropping data past allowed lateness must rest on **business semantics**, **event-time windows**, **watermarks**, and **explicitly contracted grace/cutoffs**—not simply receipt time minus occurrence time. Events within grace can emit corrections; events past cutoff may need side outputs, batch repairs, or audited adjustments. In DATA_PROCESSING, combining Java `Instant`/`Duration`, Collections, and Stream API with state TTL, deduplication, checkpoints, idempotent sinks, and reconciliation keeps batch, streaming, and distributed pipelines accurate when late events occur.
