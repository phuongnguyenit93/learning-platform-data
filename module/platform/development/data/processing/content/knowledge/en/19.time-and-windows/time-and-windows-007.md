# Event-Time Progress Milestones (Watermark)

A stream processing system does not necessarily receive data **in the order events occurred**. A record from 10:01 can arrive after a record from 10:07 due to networking, retries, differing source speeds, congested partitions, or recovery. When aggregating "revenue per 5-minute window," an operator must decide **when it has enough basis to emit a window's result** and **when to stop holding state waiting for older data**. It cannot rely solely on arrival time or wait until "all data finishes," because a continuous stream may never end.

**Watermarks** (*event-time progress markers*) solve this: a watermark is a signal indicating **how far a processor has progressed in event time**, triggering decisions for windows, timers, joins, and state cleanup. A watermark is not an arbitrary timestamp attached to an event, is not a guarantee that all older events have arrived, and does not prevent duplicates on its own.

Within the **Time and Windows** chapter of the **DATA_PROCESSING** module, this lesson analyzes how watermarks are generated and propagated, multi-partition coordination, idle sources, late data, allowed lateness, timers, and checkpoints. The Java 17 sections illustrate the difference between **tracking progress** and **using progress to govern results**, connecting Java Collections/Stream API with batch, streaming, and stateful distributed processing.

> **Core idea:** A watermark is an **estimate or progress commitment per source policy**, not an absolute truth about the future. When a watermark crosses a time boundary, the system may trigger actions **under the chosen contract**; if older events still arrive, a late-event and result-correction policy must handle them.

## 1. Three Non-Interchangeable Kinds of Time

Each event can carry multiple timestamps:

| Time type | Description | When used? |
|---|---|---|
| **Event time** | When the business event actually occurred in the data, e.g., when a transaction was confirmed | Defining business windows, computing lag, and as-of joins |
| **Ingestion/receive time** | When the broker or ingest layer recorded the event | Measuring transport latency, monitoring ingest lag |
| **Processing time** | When a worker executes logic on the event | Operational timeouts, latency metrics, some triggers/TTLs |

Suppose a source emits:

```text
Event A: eventTime=10:01, received=10:07
Event B: eventTime=10:06, received=10:06

Occurrence order: A -> B
Arrival order:    B -> A
```

If processing time is used to bucket events into windows, A falls into 10:05–10:10 even though it actually belongs to 10:00–10:05. Using event time keeps A in the right period, raising the question: **has that period already emitted or finalized?**

### A Watermark Is a Signal Distinct from Event Timestamps

Seeing an event with `eventTime=10:06` does not itself prove an event for `10:01` won't arrive later. A watermark `W=10:05` emitted by a source/engine under policy roughly means: "event-time progress has reached 10:05; any events earlier than that, if they still arrive, will be treated as late data under the contract." **Never conclude** every event prior to 10:05 is already present; this is a decision boundary, not a completeness certificate for historical data.

## 2. What Decisions Are Made Using Watermarks?

A streaming operator can use watermarks to:

1. **Trigger event-time windows:** emit provisional/initial results once progress passes window end.
2. **Fire event-time timers:** execute a callback scheduled for an event-time milestone.
3. **Manage allowed lateness:** allow revising emitted results during an extra grace period.
4. **Reclaim keyed/window state:** purge accumulators when the contract no longer obligates accepting late updates.
5. **Bound interval/stream joins:** know when a record can no longer find an on-time counterpart.
6. **Monitor progress and alert:** identify which worker or partition is holding the watermark back.

Watermarks do **not** by themselves:

- Eliminate redeliveries of the same `eventId`.
- Guarantee sums, joins, or averages are mathematically right.
- Order CDC change revisions.
- Commit outputs durably to sinks.
- Guarantee producer event-time timestamps are trustworthy.
- Turn an infinite stream into a finished batch unless sources announce completion.

**Watermarks serve temporal logic**, whereas identity, versioning, deduplication, checkpoints, and idempotent sinks are separate contracts that must cooperate.

## 3. How Watermarks Originate from Sources

No single watermark algorithm fits every system. Common approaches:

| Progress mechanism | Idea | Pros and limitations |
|---|---|---|
| **Explicit source watermarks** | Producer knows commit/completion marks in event time and emits progress signals | Potentially stronger than guesses if source truly commits; verify guarantees |
| **Monotonic timestamps** | Assumes input event times are non-decreasing | Fast, but breaks if sources have out-of-order events |
| **Bounded out-of-orderness** | Max observed event time minus a tolerance slack | Pragmatic; does not guarantee no events arrive past the slack |
| **Punctuated watermarks** | Special markers/messages indicate progress per source rules | Depends on marker reliability and semantics |
| **Periodic watermarks** | Periodically emit estimated frontier from observed signals | Needs timers and policy for silent sources |
| **Custom source progress** | Combines offsets, transaction/time partitions, or completion marks from source | Accuracy depends on the source contract |

An illustrative formula for one partition:

\[
W_p(t)=\max_{e\text{ observed on }p}\big(\mathrm{eventTime}(e)\big)-\Delta
\]

where `\Delta` is the **assumed maximum out-of-orderness**. For example:

```text
Max observed event-time = 10:07
Expected out-of-order   = 1 minute
Candidate watermark     = 10:06
```

If an event with `eventTime=10:03` arrives afterward, it may be **late** relative to watermark 10:06; that event does not imply the watermark should regress. Conversely, an erroneous `12:00` event from a broken producer clock can jump progress far ahead, prematurely closing earlier windows. Therefore **validating input event times**, timezones, clock skew, and extreme future timestamps is mandatory.

### Out-of-Orderness Slack Is Not Allowed Lateness

Two parameters frequently confused as the same "wait time":

- **Out-of-orderness `\Delta`:** governs how **watermarks are generated** from observed events. Increasing `\Delta` slows watermark advancement, usually raising latency while reducing how many events count as late.
- **Allowed lateness `L`:** governs how long a window **keeps accepting updates after its first trigger** in event-time progress. It sets the late-update deadline and state retention, not the source watermark formula.

Setting `\Delta=1 minute` and `L=2 minutes` does not mean events can arrive up to three minutes late in **processing time**. You must factor in event time, watermarks across relevant partitions, trigger policies, arrival times, and actual state.

## 4. Watermarks Must Advance Monotonically

Within a run/operator, published watermarks are normally kept **non-decreasing**. Emitting `W=10:06` and later `W=10:03` would unexpectedly "reopen" closed windows, misfire timers, and fail to bring back already-purged state.

A simple logical rule:

\[
W_{\text{new}}=\max(W_{\text{current}},W_{\text{candidate}}).
\]

This **does not forbid** receiving old events: a newly arriving record can still carry an event time below the current watermark, in which case the late-event policy classifies it. Watermarks and individual event timestamps are separate streams of information.

### Is an Event Earlier Than the Watermark Always Dropped?

**No.** A window may emit a provisional result when the watermark crosses `windowEnd` yet remain open for **allowed lateness** to accept updates. Until the watermark reaches the state-closing deadline, late events for that window can still be accepted.

Example:

```text
window    = [10:00, 10:05)
watermark = 10:06
lateness  = 2 minutes
deadline  = 10:07

eventTime=10:03 arrives now:
  event is older than watermark,
  yet window still accepts updates => can ACCEPT.

watermark=10:07 under >= deadline close rule:
  eventTime=10:03 arrives next => TOO_LATE.
```

The examples use an explicit convention for clarity. Real engines may place timers at `end-1 ms` or use `>` instead of `>=`; check engine docs and test exact boundaries.

## 5. Multi-Partition Watermarks: Typically Held Back by Slow Inputs

When an operator consumes multiple partitions concurrently, a progress milestone is safe under policy **only when all relevant active inputs have progressed far enough**.

In the common model:

\[
W_{\text{operator}}
=\min_{p\in\text{active partitions}} W_p.
\]

Consider two partitions A and B with `\Delta=1 minute`:

| Partition | Max observed event-time | Local watermark |
|---|---|---|
| A | 10:07 | **10:06** |
| B | 10:03 | **10:02** |
| **Operator** | — | **min = 10:02** |

Even though A has seen 10:07, the operator **should not yet emit windows ending at 10:05** while B remains an active input at 10:02. B can still deliver earlier events belonging to that window.

### Why Not Take the Max Watermark?

Using `max(W_A,W_B)=10:06` causes the operator to trigger or close windows before B has had a chance to supply its records. Consequently, B's subsequent events become needlessly late or get dropped after state expires.

### Silence Does Not Prove Data Is Exhausted

A partition emitting no events for 30 minutes might be:

1. Genuinely quiet during that interval.
2. Experiencing an outage or disconnect.
3. Congested with an unread backlog.
4. Waiting on an event with an older event time.

Assuming "silence equals complete" lets the watermark sprint ahead. You need a bounded **idle** detection mechanism, source heartbeats, or a published runtime policy, alongside metrics tracking the reliability of that assumption.

## 6. Idle Partitions: Unblocking Progress Without Creating New Guarantees

Many streaming engines allow marking a partition **IDLE** to temporarily exclude its watermark from the `min`. In the example above:

```text
Before B is marked IDLE:
  min(A=10:06, B=10:02) = 10:02

When B is IDLE:
  only A is active => operator watermark can advance to 10:06

When B resumes activity:
  published watermark DOES NOT regress from 10:06 back to 10:02
  old events from B follow the late-event policy.
```

**Idle detection trades off latency against lateness.** Marking idle too quickly triggers windows before returning partition data arrives. Never marking idle allows one quiet partition to stall the whole pipeline.

When **all partitions are idle**, never treat that as "source permanently ended" and advance the watermark to `Instant.MAX`. **Idle** is temporary inactivity; **end-of-input** is a completion signal with its own contract. For closed finite batches, end-of-input permits flushing all remaining windows.

### Resuming an Idle Partition

A partition resuming with older event times can:

- Deliver events whose windows remain open under allowed lateness.
- Deliver overly late events needing reconciliation.
- Temporarily hold back **subsequent watermark advances** until its local watermark catches up, depending on source/runtime policy.

Crucially, never let the watermark **regress** after resumption. Some frameworks offer watermark alignment to bound partition skew or pause fast sources; specifics belong to engine configuration and cannot be assumed uniform across pipelines.

## 7. Java 17: Simulating Per-Partition Watermarks

The snippet below simulates **bounded out-of-orderness**. It suits learning the algorithm over a **finite, single-threaded event set**; `register`, `observe`, and `setIdle` are invoked explicitly. It is **not** a production watermark generator with timeouts/heartbeats, checkpoints, or distributed state.

### 7.1. Progress Tracker

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;

record PartitionProgress(Instant maxEventTime, boolean idle) {}

final class WatermarkTracker {
    private final Duration outOfOrderBound;
    private final Map<String, PartitionProgress> partitions =
        new HashMap<>();
    private Instant current = Instant.MIN;

    WatermarkTracker(Duration outOfOrderBound) {
        Objects.requireNonNull(outOfOrderBound, "bound");
        if (outOfOrderBound.isNegative()) {
            throw new IllegalArgumentException("Negative delay");
        }
        this.outOfOrderBound = outOfOrderBound;
    }

    void register(String partitionId) {
        if (partitionId == null || partitionId.isBlank()) {
            throw new IllegalArgumentException("Invalid partition");
        }
        if (partitions.putIfAbsent(
                partitionId, new PartitionProgress(null, false)
            ) != null) {
            throw new IllegalStateException("Partition already registered");
        }
    }

    void observe(String partitionId, Instant eventTime) {
        Objects.requireNonNull(eventTime, "eventTime");
        PartitionProgress previous = requirePartition(partitionId);
        Instant oldMax = previous.maxEventTime();
        Instant newMax = oldMax == null || eventTime.isAfter(oldMax)
            ? eventTime : oldMax;

        // New data arrived: partition is no longer idle.
        partitions.put(
            partitionId, new PartitionProgress(newMax, false)
        );
        recompute();
    }

    void setIdle(String partitionId, boolean idle) {
        PartitionProgress previous = requirePartition(partitionId);
        partitions.put(
            partitionId,
            new PartitionProgress(previous.maxEventTime(), idle)
        );
        recompute();
    }

    Instant watermark() {
        return current;
    }

    private PartitionProgress requirePartition(String id) {
        PartitionProgress p = partitions.get(id);
        if (p == null) {
            throw new IllegalArgumentException("Unknown partition: " + id);
        }
        return p;
    }

    private void recompute() {
        Instant minimum = null;
        boolean activeFound = false;
        for (PartitionProgress p : partitions.values()) {
            if (p.idle()) {
                continue;
            }
            activeFound = true;

            // An active source with no events yet holds progress back.
            if (p.maxEventTime() == null) {
                return;
            }
            // Example assumes timestamps lie within valid business range.
            Instant candidate = p.maxEventTime().minus(outOfOrderBound);
            if (minimum == null || candidate.isBefore(minimum)) {
                minimum = candidate;
            }
        }

        // No active partitions does NOT mean end-of-input.
        if (!activeFound) {
            return;
        }

        // Published watermark only advances, never regresses.
        if (minimum.isAfter(current)) {
            current = minimum;
        }
    }
}
```

Explanation:

- `register` creates every partition the operator tracks; an **active partition without events** holds progress at `Instant.MIN`. It is excluded from `min` only when explicitly marked idle with basis.
- `observe` only increases `maxEventTime` per partition; older events do not lower candidates.
- `recompute` takes the **min over active candidates**, then **max with the published watermark** to prevent regression.
- `setIdle` requires an external coordination signal; the demo does not infer idleness from an arbitrary timeout.
- If timestamps lie close to `Instant.MIN` or `Instant.MAX`, `minus` can overflow; production must validate timestamp bounds and handle errors.

### 7.2. Example with Two Partitions and Idleness

```java
import java.time.Duration;
import java.time.Instant;

Instant t0 = Instant.parse("2026-11-29T10:00:00Z");
WatermarkTracker tracker =
    new WatermarkTracker(Duration.ofMinutes(1));

tracker.register("A");
tracker.register("B");

tracker.observe("B", t0.plusSeconds(180)); // B sees 10:03
// A has no events yet, watermark stays Instant.MIN.

tracker.observe("A", t0.plusSeconds(420)); // A sees 10:07
Instant w1 = tracker.watermark();          // 10:02

tracker.setIdle("B", true);                // B determined idle
Instant w2 = tracker.watermark();          // 10:06

tracker.setIdle("B", false);               // B resumes activity
Instant w3 = tracker.watermark();          // still 10:06

tracker.observe("B", t0.plusSeconds(240)); // B gets event at 10:04
Instant w4 = tracker.watermark();          // still 10:06; no regression

if (!w1.equals(t0.plusSeconds(120))
        || !w2.equals(t0.plusSeconds(360))
        || !w3.equals(w2)
        || !w4.equals(w2)) {
    throw new AssertionError("Watermark progress is incorrect");
}
```

B's new event with `eventTime=10:04` **arrives after watermark 10:06**, making it potentially late. Whether it gets accepted into the 10:00–10:05 window depends on **allowed lateness/retention**, not simply checking `eventTime < watermark`.

**Sample limitations:** partition lists must be registered accurately and updated when partitions are added/removed; a newly active partition with an old timestamp can slow subsequent advances even though the watermark won't regress. `HashMap` is not thread-safe. There is no state persistence across restarts, reliable idle timeouts, explicit source watermarks, or network watermark propagation. `Instant.MIN` is a simulation sentinel, not a recommendation for arbitrary serialization across engines.

## 8. Watermarks Triggering Windows: End Boundaries and Late Deadlines

For a 5-minute **tumbling window**, an event with event-time `10:04:59.999` sits in `[10:00,10:05)`, while exact `10:05` belongs to the next window:

\[
W_k=[\mathrm{start}_k,\mathrm{end}_k).
\]

Suppose policy specifies:

- **First trigger:** when `watermark >= windowEnd`.
- **Late updates allowed:** when `windowEnd <= watermark < windowEnd + allowedLateness`.
- **Close and clean up state:** when `watermark >= windowEnd + allowedLateness`.
- **Events arriving after close:** routed to `TOO_LATE`, never silently added to a fresh accumulator under the same key.

Timeline pattern:

```text
event time:
10:00                   10:05          10:07
  |-----------------------|--------------|
  [  window 10:00–10:05 )   allowed lateness 2 minutes
                          ^              ^
                       INITIAL         FINAL / cleanup
                        at W=10:05       at W=10:07
```

**Emitting INITIAL is not FINAL.** While state remains retained after the first trigger, older valid events can change totals/counts and force downstream to accept an `UPDATE`. At `FINAL`, the result is finalized **under the normal late-data policy**, which does not claim historical business corrections can never happen.

### Distinguishing Processing Delay from Allowed Lateness

If an event occurred at 10:03 and arrived at 10:30 while the watermark is **still 10:04** due to a slow partition, the event belongs to an **untriggered** window. Conversely, a 10:03 event arriving at 10:06 is already overdue if the watermark jumped to 10:10. Therefore, never judge "lateness" via `processingNow - eventTime` alone; use watermarks and operator policies.

## 9. Java 17: Classifying Window Phases by Watermark

Separating **window evaluation** logic from watermark generation clarifies that the two stages have distinct responsibilities. The code below operates on a watermark already received by an operator rather than computing watermarks from wall-clock time.

```java
import java.time.Duration;
import java.time.Instant;
import java.util.Objects;

enum WindowPhase {
    OPEN,            // Before end boundary
    LATE_ACCEPTED,   // Triggered, still accepting late updates
    CLOSED           // Past closing deadline
}

final class WindowDeadline {
    private WindowDeadline() {}

    static WindowPhase phase(
            Instant windowEnd,
            Duration allowedLateness,
            Instant watermark) {
        Objects.requireNonNull(windowEnd, "windowEnd");
        Objects.requireNonNull(allowedLateness, "allowedLateness");
        Objects.requireNonNull(watermark, "watermark");
        if (allowedLateness.isNegative()) {
            throw new IllegalArgumentException("Negative lateness");
        }

        Instant closeAt = windowEnd.plus(allowedLateness);
        if (!watermark.isBefore(closeAt)) {
            return WindowPhase.CLOSED;
        }
        if (!watermark.isBefore(windowEnd)) {
            return WindowPhase.LATE_ACCEPTED;
        }
        return WindowPhase.OPEN;
    }
}
```

Testing at exact boundaries:

```java
Instant end = t0.plusSeconds(300);       // 10:05
Duration lateness = Duration.ofMinutes(2);

WindowPhase p1 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(299)); // OPEN

WindowPhase p2 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(300)); // LATE_ACCEPTED

WindowPhase p3 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(419)); // LATE_ACCEPTED

WindowPhase p4 = WindowDeadline.phase(
    end, lateness, t0.plusSeconds(420)); // CLOSED

if (p1 != WindowPhase.OPEN
        || p2 != WindowPhase.LATE_ACCEPTED
        || p3 != WindowPhase.LATE_ACCEPTED
        || p4 != WindowPhase.CLOSED) {
    throw new AssertionError("Wrong window deadline policy");
}
```

Variables `t0` and `tracker` from the earlier snippet belong to the same sequence; organize them into properly scoped classes/tests in real projects. **Closing FINAL via `>= closeAt` is this example's choice**; map it to your production engine's timer semantics.

### Do Not Rely Only on CLOSED Status

`WindowPhase` indicates whether an event is **temporally permitted** to update a window, but does not prove:

- That the event's `eventId` was never applied before.
- That the event has valid `groupKey`, currency unit, and schema.
- That the window's accumulator state still exists and restored cleanly.
- That the previous output version committed successfully at the sink.

A complete stage must therefore combine validation, dedup/versioning, state, and sink commits. If a source resends the same valid event 10 times during `LATE_ACCEPTED`, the window must **not** increment `COUNT` 10 times.

## 10. Watermarks, Triggers, and Output Updates/Retractions

One window may emit multiple messages:

| Emission timing | Output type | Event count | Total cents |
|---|---|---:|---:|
| Watermark passes 10:05 | `INITIAL` | 3 | 5,000 |
| 10:03 event arrives late, within limit | `UPDATE` | 4 | 8,000 |
| Watermark passes 10:07 | `FINAL` | 4 | 8,000 |

These three messages **do not mean** three separate revenue amounts `5,000 + 8,000 + 8,000` occurred. They are three **versions of the same total**. Downstream can use:

```text
resultKey = (tenantId, customerId, windowStart, windowEnd)
v1 INITIAL -> total=5000
v2 UPDATE  -> total=8000
v3 FINAL   -> total=8000

Currently effective result = total of latest version = 8000.
```

If the sink supports `UPSERT`, give results stable keys and versions/sequences that do not mutate arbitrarily on retry. For append-only sinks, emit explicit changelogs/retractions/deltas to consumers that know how to apply them. **Never simply append new totals** and let reports run `SUM(total)` across all output versions.

### When an Event Arrives for a Brand-New Key After Watermark Passed End

An easily missed edge case: the watermark already passed `windowEnd`, and then a **new customer** appears for the first time with an event time inside the old window, yet before the close deadline. Without an existing accumulator, the pipeline must decide:

- Create state for the new key and **emit INITIAL immediately** (if policy allows late first arrivals), or
- Flag a separate state and emit updates/recomputations per sink protocol.

Do not wait for "the watermark to reach end again," since the watermark already passed it and normally only moves forward. When engines use per-key triggers/timers, test creating keys/timers behind the watermark against actual engine semantics.

## 11. Timers and Cleanup: Do Not Purge State Before Responsibilities End

An operator may need two kinds of milestones:

```text
windowEnd              -> trigger INITIAL
windowEnd + lateness   -> finalize, cleanup accumulator
```

In a model with **late updates**, deleting the window accumulator right after `INITIAL` forces late events to start from 0 or lose update capability. Therefore distinguish:

- **Output emission:** publishing a version of the result.
- **Window closure:** ending acceptance of late data per contract.
- **State eviction:** reclaiming computation structures, potentially later than logical closure.
- **Result retention:** storing finalized outputs in the sink; often far longer than operator state.

### Sliding Windows and Session Windows

- **Sliding windows:** one event can contribute to multiple overlapping windows. Watermarks must coordinate **end and cleanup per window**, avoiding deleting prior contribution history while trailing windows still need it.
- **Session windows:** boundaries depend on activity gaps rather than fixed schedules. Late events can **bridge two already-emitted sessions**, requiring state merges and retracting/upserting old outputs.
- **Interval/temporal joins:** concluding a left record can no longer match the right side requires checking the latest matchable event time and the **right side's watermark**, not just a timer on the left side.

**Processing-time timers** serve different purposes: operational timeouts, retries, heartbeats, or idle detection. Never replace event-time timers with `Thread.sleep` or `Instant.now()` expecting accurate windows under skewed sources.

## 12. Watermarks and Retroactive Corrections

An event-time watermark passing `10:07` closes the 10:00–10:05 window under a two-minute lateness policy. Yet tomorrow the source sends a **valid correction** for yesterday's transaction:

```text
eventId = payment-81
revision = 4
old amount = 1000 cents
new amount = 1500 cents
effectiveEventTime = yesterday
```

This is not a simple redelivery of `payment-81`. If the event is a **full after-image** carrying a new revision, update entity state and apply compensation:

\[
\text{aggregateNew}
=\text{aggregateOld}
-\text{contributionOld}
+\text{contributionNew}.
\]

If the old window is already `FINAL` and its state purged, the edit may require:

1. A **historical correction** path using committed snapshots/changelogs.
2. An adjustment entry in the next period if required by accounting contracts.
3. Recomputing affected windows and publishing a new result version.
4. Auditing/versioning so consumers can reconcile old vs. corrected reports.

**Watermarks do not replace version guards.** Revision 3 arriving after revision 4 is still stale, even if its event time appears newer. Conversely, revision 5 editing a very old `eventTime` is valid at the entity level yet must take the correction path because the historical window already finalized.

### Delta/Patch Streams Must Check Change Chains

If a source emits patches instead of full after-images, never pick the highest revision and discard older ones expecting the right final value. Patches are often non-commutative; buffer/replay missing revisions or restore from a recent snapshot. Watermarks measure only **business-time progress**, not completeness of per-entity version chains.

## 13. Two-Stream Joins: Both Sides' Watermarks Matter

Suppose we join two event types on `orderId`:

```text
OrderCreated  O7, eventTime=10:02, arrived=10:07
PaymentMade   O7, eventTime=10:03, arrived=10:04

Join condition: same orderId, separated by at most 5 minutes.
```

Using processing time only, the payment might be dropped as "missing order." Under event time, this is a valid match. Streaming joins must hold **pending state on both sides** long enough for the time condition and corresponding watermark progress.

For an interval join `t_L - a <= t_R <= t_L + b`, a left record at `t_L` can be cleaned up only after right-side progress passes the **latest matchable timestamp** `t_L+b` and allowed lateness/retention conditions are met. Exact boundaries depend on join type and framework.

### Outer Joins and Concluding "No Match"

A `LEFT OUTER JOIN` can emit a row with a `null` right side once **sufficient basis exists that no match will arrive per contract**. Emitting too early causes a late-arriving order to emit a real match while the earlier `null` row remains counted as a separate record.

If an engine emits **provisional** outer-join results, downstream must handle updates/retractions. One side's fast watermark does not prove the other side is caught up, so **both inputs' watermarks** typically need coordination.

### Fan-Out Must Still Be Checked Separately

A valid watermark does not guarantee **at most one match per key**. If `L(k)=100` and `R(k)=20`, an equality join produces `2000` output pairs. Replayed keys or unfiltered multi-version reference tables multiply rows further. Bound buffers, monitor cardinality, and define output grain independently of time policies.

## 14. Watermarks, Backpressure, and Operational Latency

A slow watermark can stem from:

- A source partition genuinely holding older event times or carrying a backlog.
- An empty partition not yet marked idle.
- Producer clock errors or skew.
- Out-of-orderness `\Delta` configured far larger than reality.
- Upstream watermarks not propagating or downstream stalling.
- Long worker checkpoints, GC pauses, network shuffles, or slow state backends.

In a streaming pipeline, **watermark lag** rises when processing slows. Still, a lagging watermark alone does not pinpoint the root cause: combine **event ingestion lag, backlog, processing latency, idle partitions, checkpoint duration**, and source health.

### Do Not Use Watermarks to "Fix" Resource Shortages

Shrinking `\Delta` or aggressively marking partitions idle speeds up watermarks, closes state sooner, and saves memory—but simultaneously **changes late-event classification** and increases records diverted to reconciliation. That is a **semantic change**, not a harmless tuning tweak.

Appropriate flow-control mechanisms include:

- **Backpressure** when sinks or state stores fall behind sources.
- Quotas on keys, bytes, timers, pending joins, and unacknowledged outputs.
- Bounded retries with backoff for transient errors; never retry infinitely in RAM.
- Disk-spilling state backends with checkpoints and storage caps.
- Key partitioning, skew/hot-key monitoring, and workload balancing.

**Never delete window state still responsible for late events** just because heap is getting full. Failing safely and preserving replay/recovery beats silently publishing incomplete metrics.

## 15. Batch, Streaming, and Distributed Systems Use Watermarks Differently

| Aspect | Finite batch | Continuous streaming | Distributed systems |
|---|---|---|---|
| Input boundaries | Snapshots/files and end markers | No common global endpoint | Partitions/workers advance at different rates |
| Sorting | Can sort by event time before grouping | Cannot wait forever to globally sort | Local sorts do not form global order |
| Watermarks | Can simulate progress or flush on end-of-input | Essential time signal for triggers/cleanup | Must merge progress, handle idleness and rescaling |
| Late data | Reload snapshot / re-run batch | Needs allowed lateness and correction paths | Skewed by a single slow partition |
| State | Chunk/window accumulators | Long-lived keyed/window state | State ownership, backends, checkpoints |
| Recovery | Re-run on pinned snapshot | Restore state + source offsets + timers | Restore compatible per-partition watermarks/state |

**Batch:** when input is strictly finite and closed, you can read all data, sort or group by `eventTime`, and emit one final output. An **end-of-input** signal can flush remaining windows. This is totally different from a streaming partition pausing temporarily.

**Streaming:** watermarks are normally indispensable for event-time windows and joins; they pair with triggers, allowed lateness, checkpoints, and source replays.

**Distributed:** watermarks crossing shuffles or multi-input operators must respect all upstream sources that affect outputs; rescaling and restoring must keep state/offsets/timers/watermarks consistent rather than treating one worker's max progress as job-wide progress.

### Watermark Alignment and Hot Partitions

If one partition sprints far ahead of others, operators must buffer many windows/changelogs while the combined watermark waits. Some frameworks provide **watermark alignment** to throttle fast sources and cap event-time skew. This reduces state pressure at the cost of throughput; it does not replace investigating source lag and partition design.

### Bad Timestamps Jumping the Watermark Far Ahead

If a source sends `eventTime=2099` due to parsing or seconds/milliseconds confusion, candidate watermarks jump far into the future. Consequences: near-present windows finalize, state cleans up, and normal subsequent events become `TOO_LATE`. Therefore:

1. Parse timestamps into `Instant` with validation and exact units.
2. Check plausible time bounds against source and business context.
3. Quarantine out-of-range records instead of feeding them straight into watermark generation.
4. Emit metrics and traceable alerts for future skew.
5. Never move a published watermark backward; run backfill/correction if results were affected.

## 16. Checkpoints and Persistence of Event Progress

Watermarks represent **logical progress**. After a crash, an operator may need to restore:

| Component | Why restore together in the same scope? |
|---|---|
| Source partition offsets | Know where to replay and which messages may recur |
| Watermark or generator state | Avoid incompatible progress signals after restart |
| Window/keyed accumulators | Avoid losing processed contributions |
| Event-time timers | Fire triggers/cleanups at the right milestones after restore |
| Seen-event IDs or version state | Prevent replays from inflating sums or regressing entities |
| Output emission versions/commit markers | Help sinks recognize re-emissions of `INITIAL`/`UPDATE`/`FINAL` |
| Schema/normalization version | Re-runs do not change keys or units |

Runtime **completed checkpoints** normally guarantee state and source progress, yet do not automatically cover **external sinks**. For example:

```text
Event -> update window state
      -> emit UPDATE to sink
      -> crash before checkpoint/offset persists

Restart -> replay event
        -> may re-emit UPDATE
```

If the sink appends a new total row every time, replay duplicates metrics. Use keyed `UPSERT` with versions, transactional sinks, or idempotent side effects. On timeouts, never assume "sink didn't write"; retry with an idempotency key or check commit markers.

### Advancing Watermarks Does Not Mean Sink Writes Are Durable

"Watermark passed 10:07" does not imply "the 10:00–10:05 report persisted durably." Timers can fire in RAM while sink writes fail. Recovery invariants must ensure **corresponding outputs** or durable retry ownership are confirmed before source progress/checkpoints are deemed safe under the chosen protocol.

## 17. Testing Watermarks at Key Boundaries

A strong test suite injects **events, watermarks, and idle states** independently to isolate progress-tracking bugs from windowing bugs.

| Test case | Scenario | Expected |
|---|---|---|
| Missing source | A has events, active B has none | Combined watermark does not jump ahead of B |
| Single-partition out-of-order | Sees 10:07 then 10:03 | Max event time does not drop; watermark does not regress |
| Two partitions | A=10:06, B=10:02 | Operator holds min of active inputs |
| Idle partition | B confirmed idle | Can advance with A without assuming end-of-input |
| Resumed partition | B sends old event after idle | Watermark does not regress; event evaluated for lateness |
| All idle | No active partitions left | Never emits `Instant.MAX` as if source ended |
| Out-of-order bound | Raise `\Delta` from 1 to 3 minutes | Candidate watermark advances slower for same data |
| Future timestamp | Record has `eventTime` out of reasonable bounds | Reject/quarantine; do not push watermark blindly |
| Window `[start,end)` | Event exactly at `end` | Belongs to next window |
| Just before `end` | Watermark `end - 1 ms` | Window stays `OPEN` under example policy |
| Watermark at exact `end` | First trigger | Emits `INITIAL`, can retain state |
| Watermark between end and close | Unseen older event arrives | Allows late update while within deadline |
| Late first arrival | New key appears after trigger yet before close | Accepted and emitted per policy |
| Exact close | Watermark `end + L` | `CLOSED` under `>=` rule of lesson |
| Overdue | Event for already-closed window | Side output/reconcile; never recreate old accumulator |
| Duplicate event | Same identity/payload while window open | Do not recount; dedup separately |
| Large watermark jump | Steps past both `end` and `close` in one leap | Never emits conflicting/duplicate totals |
| Session merge | Late event bridges two sessions | Merge state, update/retract emitted outputs |
| Two-stream join | One side slow, one fast | Do not finalize unmatched before join deadline |
| Crash after output | Sink committed, checkpoint incomplete | Idempotent replay |
| Rescale | Keys and sources shift workers | Progress + state/timers restore properly |
| State quota | Many open windows due to stalled watermark | Backpressure/alert, never silent data drops |

### Direct Verification with Java 17

Using the classes from Sections 7 and 9:

```java
WatermarkTracker test = new WatermarkTracker(
    Duration.ofMinutes(1)
);
test.register("A");
test.register("B");

test.observe("A", t0.plusSeconds(420)); // A=10:07
if (!test.watermark().equals(Instant.MIN)) {
    throw new AssertionError("Uninitialized B must hold progress");
}

test.observe("B", t0.plusSeconds(180)); // B=10:03
if (!test.watermark().equals(t0.plusSeconds(120))) {
    throw new AssertionError("Min active watermark is wrong");
}

test.setIdle("B", true);
if (!test.watermark().equals(t0.plusSeconds(360))) {
    throw new AssertionError("Idle exclusion did not advance");
}

test.observe("B", t0.plusSeconds(60)); // old event, B active
if (!test.watermark().equals(t0.plusSeconds(360))) {
    throw new AssertionError("Published watermark must not regress");
}

WindowPhase status = WindowDeadline.phase(
    t0.plusSeconds(300),
    Duration.ofMinutes(2),
    test.watermark()
);
if (status != WindowPhase.LATE_ACCEPTED) {
    throw new AssertionError("Window should still accept late event");
}
```

These checks prove policy only in a **local simulation**. Production tests must also cover runtime/broker watermark generation, checkpointed/restored timers, idle detectors, boundary behaviors, source replays, full sink commits, and post-rescale outputs. When reconciling against batch on the same snapshot, state the **late policy**: streaming may drop an overdue event whereas batch recomputes completely; the two totals cannot be compared directly as if covering identical scope.

## 18. Metrics and Progress Reconciliation

Do not just glance at "what time is the watermark." Useful metrics:

| Metric | How to read it |
|---|---|
| `input_event_time_max` per partition | Max event time observed at source |
| `source_watermark` per partition | Local progress mark per source policy |
| `operator_watermark` | Progress after merging active inputs |
| `watermark_lag` | Difference between measurement/monitor clock and watermark, explicitly defined |
| `idle_partitions` | Sources excluded from min due to idleness |
| `late_accepted_count` | Events older than watermark accepted into state |
| `too_late_count` | Events diverted past deadline |
| `window_initial_count` / `window_final_count` | Initial and final emission counts |
| `late_update_emissions` | Outputs replacing prior values due to late events |
| `open_windows` / `window_state_bytes` | State pressure by key/window |
| `event_time_skew_rejects` | Invalid or out-of-range timestamps |
| `checkpoint_duration` / `restore_failures` | Recovery and progress-loss risk |
| `sink_commit_lag` / `backpressure_time` | Why emitted results aren't durable or outputs stall |

Record `pipelineVersion`, watermark generator config, `\Delta`, `L`, schema version, timezone, source snapshot/log range, and policy changes. Interpret **watermark lag** alongside backlog/idleness: a watermark 10 minutes behind wall clock can indicate an issue in live traffic, yet a batch source replaying last year's history intentionally carries last year's watermark.

### Too-Late Rate Needs the Right Denominator

To evaluate source quality:

```text
tooLateRate = tooLateEvents / validFirstSeenEvents
```

If the denominator counts **delivery attempts** including replays while the numerator counts **new event identities**, the ratio misrepresents scope. Separate `delivery_attempts`, `unique_events_accepted`, `redeliveries`, `invalid_timestamp`, `late_accepted`, and `too_late` into disjoint branches or publish overlapping metric definitions explicitly. Never let one redelivery increment two disjoint buckets while expecting branches to sum to total attempts.

## 19. Pre-Deployment Checklist

1. **Where does source event time come from?** Are units, timezone, and resolution verified and validated?
2. **Are watermarks explicit from the source or estimated?** If using `maxObserved - \Delta`, what latency measurements justify `\Delta`?
3. **Is watermark monotonicity guaranteed?** Could restarts or rescales make it regress?
4. **How are multiple partitions merged?** Using min of relevant active inputs rather than max of the fastest?
5. **How is idleness detected?** When an idle partition resumes with old events, what happens to outputs and watermarks?
6. **How is end-of-input distinguished from idleness?** Is there a batch flush mechanism without faking streaming signals?
7. **Windows:** tumbling, sliding, session, or global? Have `[start,end)` and runtime boundaries been tested?
8. **Are first triggers, allowed lateness, and FINAL rules explicit?** Until when is state kept?
9. **Can late events within deadline revise outputs?** Does the sink support keyed upsert/retraction/versioning?
10. **Do too-late events have a side output, historical correction/backfill, or audited drop policy?**
11. **Are identity and revisions checked independently of watermarks** to avoid counting replays or regressing CDC?
12. **Do temporal joins use both sides' watermarks** and hold pending records until exact deadlines?
13. **Do checkpoints persist state, offsets, timers, and output versions** coordinated with sink idempotency?
14. **Do resources have state quotas**, slow-partition handling, backpressure, hot-key mitigation, and watermark-lag alerts?
15. **Do tests cover** far-future timestamps, large watermark jumps, idle-resume, late first arrivals, crashes/replays, and rescales?

**Conclusion:** A watermark is an **event-time progress milestone** enabling pipelines to make timely decisions when data arrives out of order and streams have no endpoint. Design grounded watermark generation, merge progress properly across partitions, separate idleness from end-of-input, and lock down triggers, allowed lateness, and state retention. Combining watermarks with **event identity, change versioning, output compensation, checkpoints, and idempotent sinks** allows DATA_PROCESSING pipelines to compute over event time with reasonable latency while detecting, explaining, and handling late or out-of-order events.
