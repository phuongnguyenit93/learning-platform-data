# Impact of Idle Partitions on Progress

> **Chapter:** Time and Windows  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while handling state, time windows, backpressure, failures, and result verification.

A pipeline consumes orders from two partitions (`partition-0` and `partition-1`), aggregating revenue in 5-minute windows by **event time**. `partition-0` continuously sends new data, whereas `partition-1` sees no transactions for an hour. Even though `partition-0` has already processed events at 10:30, the 10:00–10:05 window report never appears. The cause can be **the pipeline-wide watermark being held back by the idle partition**.

This is not an arithmetic bug nor necessarily a network outage. In many distributed processing engines, the watermark at a merge point is determined by the **minimum progress** across inputs still considered active. If one input stops advancing its watermark, it can keep the entire pipeline from closing subsequent windows. Conversely, if the system hastily marks that partition *idle*, the watermark jumps forward, yet any older event appearing later gets classified as late and may find its state already purged.

**Core message:** "no new events" does not mean "all old events have arrived." Detecting idle partitions, excluding them from watermark calculation, and re-admitting them when data resumes must adhere to **a contract covering time, sources, state, late data, and recoverability**.

## 1. Learning Outcomes

After this lesson, you can:

1. Explain why a silent partition can freeze the **merged watermark** even when other partitions have progressed far ahead in event time.
2. Distinguish event time, processing time, ingestion time, watermarks, idle status, end-of-input, and partitions stalled by backpressure.
3. Compute the merged watermark from active inputs, state the conditions for taking the minimum, and explain why published watermarks must not move backward.
4. Design idle-detection strategies using actual observation time, source heartbeats/metadata, and recovery signals.
5. Analyze when windows can close, aggregates publish, keyed/window state clean up, and late events be accepted after a partition resumes activity.
6. Write a Java 17 simulation covering two partitions, idleness, resumption, non-decreasing watermarks, and `[startInclusive, endExclusive)` window decisions.
7. Recognize limits in batch, distributed streaming, rebalancing, checkpoints, TTL, retries, key skew, latency, and output consistency.

## 2. Reviewing Time Types in a Pipeline

An event typically carries at least two timestamps:

| Concept | Example | Meaning |
| --- | --- | --- |
| **Event time** | Transaction occurred at 10:02:30Z | Assigns record to a window by occurrence time |
| **Ingestion time** | Broker received event at 10:03:10Z | Measures transport delay and source observation |
| **Processing time** | Worker processed at 10:07:00Z | Affected by backlog, retries, CPU, network |
| **Watermark** | Event-time progress at an input is 10:03Z | Signal/estimate that data before that point has generally passed |
| **Window boundary** | `[10:00Z,10:05Z)` | Grouping rule; invariant to processing clock |
| **Allowed lateness** | Permits late result updates for a configured span | Governs state cleanup timing and correction emissions |

For example, a `Sale` with `eventTime=10:02Z` and `processedAt=10:10Z` still belongs to the 10:00–10:05 window if reporting uses event time. Switching to processing time simply because it processed late breaks the business date/window.

### A Watermark Is Not the "Machine Wall Clock"

In many models, a watermark is a **progress milestone** emitted by a source/operator. It may be derived from observed event timestamps plus out-of-order tolerance, or obtained directly from a progress-tracking source.

A watermark cannot be established from `Instant.now()` alone. A partition silent for 30 minutes may still have old events in a queue or an upstream recovering; thus current processing time proves nothing about event-time progress.

Nor should watermarks be treated as absolute promises that **no** older event will ever arrive. Many systems accept late events via drop, side-output, upsert, or retraction policies. Watermarks primarily coordinate output emission progress and state lifecycles under source latency assumptions.

## 3. Why Can One Idle Partition Stall Every Window?

Suppose two partitions feed into a 5-minute window operator:

| Source | Local watermark | Status |
| --- | --- | --- |
| `partition-0` | 10:15:00Z | Active |
| `partition-1` | 10:03:00Z | Emitting no new events/watermarks |

If the operator requires progress from **both** inputs and takes the minimum watermark:

\[
W_{\mathrm{global}}=\min(W_{p0},W_{p1})
=\min(10{:}15,10{:}03)=10{:}03.
\]

Window `[10:00,10:05)` needs a progress signal indicating **past the 10:05 end boundary** under the active convention. With global watermark stuck at 10:03, the window cannot close even though one side reached 10:15.

Distinguishing per-source watermarks from the merged watermark is crucial:

```mermaid
flowchart LR
    P0["partition-0\nwatermark 10:15"] --> M["Merge: min watermark\n10:03"]
    P1["partition-1\nwatermark 10:03\nno new data"] --> M
    M --> W["Window [10:00,10:05)\nnot yet eligible to emit"]
```

If `partition-1` is **validly determined idle** and excluded from `min`, the active inputs' watermark becomes 10:15. The window becomes eligible to fire under policy.

**Implicit condition to state:** the `min` model here applies to an event-time merge point across inputs maintaining individual watermarks while considered active. Real frameworks vary in propagation, alignment, watermark generation, and triggering. Never assume every engine shares exact APIs or firing boundaries with a simulation.

### Distinguishing Watermark Boundary Conventions

For precision in this lesson, we use an **exclusive event-time frontier watermark** for future event timestamps: upon publishing `W`, the system expects no more new events with `eventTime < W`. A window `[a,b)` is eligible to emit on-time when `W >= b`.

Some engines define watermarks as "events with timestamp `<= W` are deemed passed" and trigger at `end-1 ms` or a threshold matching timestamp precision. The two conventions are conceptually equivalent, yet you must not flip `<`/`<=` casually. **Implement strictly according to your engine's semantics and timestamp precision.**

## 4. "No Data Emitted" Can Mean Several Different Things

Do not equate every silent partition with safe idleness.

| Situation | What is observed | Risk if falsely marked idle |
| --- | --- | --- |
| **True source idleness** | Partition has little/no traffic; source is healthy and reports no pending data | If condition is reliable, can exclude from min; still needs resume policy |
| **Temporarily quiet input** | No events received for an interval | Late events may still arrive; idle timeout is just a heuristic |
| **Consumer under backpressure** | Downstream is slow, old data sits in queues | Marking idle advances watermark wrongly while events wait |
| **Network partition / connection error** | Neither messages nor heartbeats arrive | Unknown whether new data exists at source |
| **Source paused by orchestration** | Polling intentionally stopped | No new worker events, yet backlog remains in broker |
| **Unassigned / initializing partition** | Has not emitted its first watermark | Never assume it has caught up to history's frontier |
| **Rebalance / lost ownership** | Partition moves to another worker | Epoch desync can skew watermarks and state |
| **Finite partition ended** | Source-confirmed end-of-input | Handle via dedicated completion signal, not idle timeout |

Some frameworks support idleness detection at the source-split/partition level. Prefer the engine/source's built-in mechanism before inventing ad-hoc timers. The goal is not "push the watermark forward at all costs," but **advance when justified and handle the consequences of dropping an input from the active set**.

## 5. Active, Idle, and Finished Are Three Distinct States

A minimal state machine:

```mermaid
stateDiagram-v2
    [*] --> ACTIVE: assign source / register
    ACTIVE --> IDLE: idle criteria satisfied
    IDLE --> ACTIVE: receive event or progress signal
    ACTIVE --> FINISHED: end-of-input confirmed
    IDLE --> FINISHED: source ended
    FINISHED --> [*]: lifecycle complete
```

- **ACTIVE:** input participates in merged progress calculation. If it lacks a watermark yet, the system must define an initialization/hold policy rather than assuming a huge timestamp.
- **IDLE:** input is temporarily excluded from `min` per policy; checkpoints must still retain its state and last recorded progress.
- **FINISHED:** input ended in a finite source per source protocol. The system knows no new events will arrive from it within that snapshot/version.

When **all inputs are idle**, never automatically emit an "infinite" watermark just because the active set is empty: there is no proof the streams ended permanently. A pipeline may hold the last watermark or wait for a special control signal depending on the engine.

Conversely, once **all inputs are FINISHED** and all finite data has been processed/reconciled, a completion hook can flush remaining windows. Confirmed end-of-input is completely different from seeing no events for 60 seconds.

### When a New Partition Is Created

If a source scales from two to three partitions, the new partition may not yet have a watermark. Assuming it already caught up to 10:30 is baseless. The source or engine must establish its initial progress, active/idle status, and ownership before it participates in watermark aggregation.

## 6. Java 17: Simulating Merged Watermarks, Idleness, and Resumption

The example builds a coordinator for two partitions. Each partition has a local watermark and active/idle flags. The coordinator publishes new progress only when **active inputs have watermarks**. It never decreases a previously published watermark, even when a formerly idle partition resumes with an old event.

**This is a pedagogical model**, not a full streaming engine with checkpoints and watermark generators. Watermarks are supplied **explicitly** to separate progress signals from individual event timestamps.

Conventions in the example:

- `watermark` is an **exclusive frontier**: events with `eventTime < watermark` are considered late relative to published progress.
- Window `[startInclusive,endExclusive)` is eligible to fire when `publishedWatermark >= endExclusive`.
- Active partitions without a watermark block the coordinator from advancing.
- Idle partitions are excluded from `min`; if all are idle, **hold the published watermark**, never infer `Instant.MAX`.
- When an idle partition resumes, old events are classified late if preceding the published watermark; local watermarks do not drop automatically.
- Never use idle transitions as proof that sink outputs committed; state and commits need dedicated mechanisms.

Save as `IdlePartitionWatermarkDemo.java`; standalone for Java 17+:

```java
import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.Map;
import java.util.Objects;
import java.util.Optional;

public class IdlePartitionWatermarkDemo {
    static final class PartitionProgress {
        Instant watermark;      // null = no progress yet
        boolean idle;           // active by default
        boolean finished;       // end-of-input confirmed
    }

    static final class Coordinator {
        private final Map<String, PartitionProgress> byPartition =
            new HashMap<>();
        private Instant publishedWatermark;

        void register(String partition) {
            Objects.requireNonNull(partition, "partition");
            if (byPartition.putIfAbsent(
                partition, new PartitionProgress()) != null) {
                throw new IllegalArgumentException(
                    "Partition already registered: " + partition);
            }
        }

        private PartitionProgress get(String id) {
            PartitionProgress state = byPartition.get(id);
            if (state == null) {
                throw new IllegalArgumentException(
                    "Unknown partition: " + id);
            }
            return state;
        }

        void updateWatermark(String partition, Instant newWm) {
            Objects.requireNonNull(newWm, "newWm");
            PartitionProgress state = get(partition);
            if (state.finished) {
                throw new IllegalStateException(
                    "Partition is finished");
            }
            if (state.watermark != null &&
                    newWm.isBefore(state.watermark)) {
                throw new IllegalArgumentException(
                    "Local watermark cannot move backward");
            }
            state.watermark = newWm;
            state.idle = false;
            recompute();
        }

        void markIdle(String partition) {
            PartitionProgress state = get(partition);
            if (state.finished) {
                throw new IllegalStateException(
                    "Finished partition cannot become idle");
            }
            state.idle = true;
            recompute();
        }

        // Event arrives after idle: assess lateness against
        // PUBLISHED watermark before handling the event.
        boolean resumeWithEvent(
            String partition, Instant eventTime
        ) {
            Objects.requireNonNull(eventTime, "eventTime");
            PartitionProgress state = get(partition);
            if (state.finished) {
                throw new IllegalStateException(
                    "Event after end-of-input");
            }
            boolean late = publishedWatermark != null
                && eventTime.isBefore(publishedWatermark);
            state.idle = false;
            // Do not lower local watermark just for an old event.
            recompute();
            return late;
        }

        void markFinished(String partition) {
            PartitionProgress state = get(partition);
            state.finished = true;
            state.idle = false;
            recompute();
        }

        private void recompute() {
            Instant minimum = null;
            boolean hasActive = false;

            for (PartitionProgress state : byPartition.values()) {
                if (state.finished || state.idle) {
                    continue;
                }
                hasActive = true;
                if (state.watermark == null) {
                    // An active input has no progress yet:
                    // cannot safely compute min.
                    return;
                }
                if (minimum == null ||
                        state.watermark.isBefore(minimum)) {
                    minimum = state.watermark;
                }
            }

            // No active inputs: keep current watermark.
            // Emit separate end-of-input signal if needed.
            if (!hasActive) return;

            // Merged published watermark never moves backward.
            if (publishedWatermark == null ||
                    minimum.isAfter(publishedWatermark)) {
                publishedWatermark = minimum;
            }
        }

        Optional<Instant> watermark() {
            return Optional.ofNullable(publishedWatermark);
        }

        boolean windowCanFire(Instant endExclusive) {
            Objects.requireNonNull(endExclusive, "endExclusive");
            return publishedWatermark != null &&
                !publishedWatermark.isBefore(endExclusive);
        }

        long activeCount() {
            return byPartition.values().stream()
                .filter(p -> !p.idle && !p.finished)
                .count();
        }

        long idleCount() {
            return byPartition.values().stream()
                .filter(p -> p.idle && !p.finished)
                .count();
        }
    }

    static Instant t(String hhmm) {
        return Instant.parse(
            "2026-11-29T" + hhmm + ":00Z");
    }

    static void check(boolean condition, String message) {
        if (!condition) throw new AssertionError(message);
    }

    public static void main(String[] args) {
        Coordinator coordinator = new Coordinator();
        coordinator.register("p0");
        coordinator.register("p1");

        Instant windowEnd = t("10:05");

        // p0 advances while p1 is still ACTIVE with no WM:
        // never assume p1 has caught up.
        coordinator.updateWatermark("p0", t("10:15"));
        check(coordinator.watermark().isEmpty(),
            "Unknown active input must block progress");

        // p1 advances only to 10:03, pulling min down to 10:03.
        coordinator.updateWatermark("p1", t("10:03"));
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:03")),
            "Global watermark must equal active minimum");
        check(!coordinator.windowCanFire(windowEnd),
            "10:00-10:05 should not fire yet");

        // Policy marks p1 idle; only p0 remains active.
        coordinator.markIdle("p1");
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:15")),
            "Idle input should not hold back active min");
        check(coordinator.windowCanFire(windowEnd),
            "Window should become eligible to fire");
        check(coordinator.idleCount() == 1,
            "Expected one idle partition");

        // Both idle DOES NOT mean source ended.
        coordinator.markIdle("p0");
        check(coordinator.activeCount() == 0,
            "Both inputs should be idle");
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:15")),
            "All idle must not imply end-of-input");

        // p1 resumes with an old event: late relative to
        // published merged watermark 10:15.
        boolean late = coordinator.resumeWithEvent(
            "p1", t("10:02"));
        check(late, "Resumed old event must be late");
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:15")),
            "Global watermark must never move backward");

        // When p1 emits new progress 10:20, subsequent windows
        // can keep advancing even while p0 remains idle.
        coordinator.updateWatermark("p1", t("10:20"));
        check(coordinator.watermark().orElseThrow()
                .equals(t("10:20")),
            "Active partition should advance watermark");

        // Silence does not create a 24h Duration;
        // 15 minutes here is simply the span between two watermarks.
        check(Duration.between(t("10:05"), t("10:20"))
                .equals(Duration.ofMinutes(15)),
            "Unexpected interval");

        System.out.println("Before idle: 10:03");
        System.out.println("After p1 idle: 10:15");
        System.out.println("Window [10:00,10:05) eligible: true");
        System.out.println("All idle holds: 10:15");
        System.out.println("Resumed event 10:02 is late: " + late);
        System.out.println("After p1 catches up: " +
            coordinator.watermark().orElseThrow()
                .toString().substring(11, 16));
    }
}
```

Expected output:

```text
Before idle: 10:03
After p1 idle: 10:15
Window [10:00,10:05) eligible: true
All idle holds: 10:15
Resumed event 10:02 is late: true
After p1 catches up: 10:20
```

### Explaining the Model in the Example

1. **Active inputs without watermarks block merged progress:** after p0 sends 10:15, p1 is active with unknown progress; the coordinator must not emit 10:15.
2. **Take min over active inputs:** once p1 sends 10:03, global stays at 10:03 so the window ending 10:05 cannot fire yet.
3. **Idle excludes input from min:** once p1 is idle, global advances to p0's 10:15; window 10:00–10:05 becomes eligible to fire.
4. **All idle is not end-of-input:** once both p0 and p1 are idle, global holds 10:15. Real systems may add processing-time triggers/heartbeats, yet never emit "infinite" event time just due to silence.
5. **Resumption and old events:** p1 sends 10:02 after global 10:15 was published. That event is late relative to the published frontier; you cannot revert the watermark to 10:02 to "reopen the past" automatically.
6. **Local watermark updates:** when p1 emits 10:20, it resumes contributing progress. In a real pipeline, source timestamps and watermarks can diverge; window/late policies must be defined separately.
7. **Ownership:** `Coordinator` is a mutable object for a sequential demo. Under concurrent callbacks, updates to `HashMap` and `publishedWatermark` must run on a single owner thread or be synchronized under a concurrency contract. `ConcurrentHashMap` alone does not make the whole min/checkpoint computation atomic.
8. **Finished signal:** the example includes `markFinished` to contrast with idle, without inventing an end-of-source watermark. Real engines have finite/end-of-input protocols that should be used instead of adding an arbitrary "infinity" timestamp.

**Critical limitation:** the model classifies late events on arrival, yet stores no window state, emits no revisions, and lacks watermark alignment, checkpoints, or source ownership. It demonstrates progress mechanics; the full requirements must be built into the complete pipeline.

## 7. Which Clock Does Idle Detection Use?

To measure "how long has a partition been silent," detectors usually watch **processing time / a monotonic clock**: elapsed time since the last meaningful source signal or event. Past `idleTimeout`, it may mark the partition idle.

However, **the clock detecting silence is not a watermark**. A 30-second timeout does not prove event time advanced by 30 seconds.

### 7.1. Choosing Activity Signals

Observation approaches:

| Signal | Pros | Limitations |
| --- | --- | --- |
| Last **event** received at source | Simple, close to "no new data" | Cannot tell truly empty source from slow network/consumer |
| Source heartbeat with **attested progress** | Separates live silent sources from data gaps | Needs source semantic support and checkpoint alignment |
| Broker end-offset / consumer lag | Shows whether partition still has backlog | Lag does not show event-time progress or downstream in-flight items |
| Empty poll/probe per broker API | Closer to source than downstream arrival | Still does not guarantee no old events arrive later |
| Operator/in-flight queue progress | Separates source idle from downstream stall | Needs clear metrics and ownership boundaries |
| Framework-provided idle timeout | Synchronized with source split/watermark implementation | Policy, lag, and resume behavior depend on engine |

If a downstream operator only sees "no callback for 30 seconds" while upstream is backpressured, marking idle is **dangerously wrong**: old data already exists and is simply waiting on CPU/network. Place idleness detection where source and queue states are directly visible.

### 7.2. Timeout Trade-Offs

**Short timeout:**

- Windows emit results sooner.
- Easily misclassifies sparse sources that still receive old events later.
- Increases late events and corrections/retractions when partitions resume.

**Long timeout:**

- Avoids prematurely excluding intermittently active partitions.
- Increases watermark stall duration, report latency, and window state retention.
- Raises checkpoint, memory, and late-backlog pressure across other partitions.

No universal timeout suits every system. Measure **inter-arrival time** distributions, source lag, watermark lag, producer pauses, traffic schedules, networking, and publication SLAs. Choosing a threshold is an **operational decision paired with a late-data policy**, not just "tuning for speed."

### 7.3. Low-Traffic Partitions

A low-volume region might emit one order every few hours while another region emits thousands per second. If each region is a source partition, the low-traffic region's low watermark can stall the whole shared report.

Mitigations:

- Enable partition/split-level idleness detection.
- Split pipelines/aggregates by source tier if business rules allow.
- Let sources emit valid watermarks/heartbeats when idle if sources can genuinely prove progress.
- Size allowed lateness and sink corrections to fit the low-traffic region's delay.
- Avoid rules like "no events for 5 minutes means end-of-day" unless guaranteed by the source.

## 8. When a Partition Resumes, What Happens?

Suppose:

```text
p0: watermark 10:15, active
p1: watermark 10:03, marked idle
Global watermark excluding p1: 10:15

Later p1 sends an event with eventTime 10:02.
```

This event sits **behind the already-published global watermark**. You cannot pull the published watermark "back to 10:02" because downstream operators may already have closed, emitted, and purged state for that window.

### 8.1. Common Late-Event Policies

| Policy | When sensible | Consequence |
| --- | --- | --- |
| **Drop and meter** | Event is overdue and contract allows dropping | Result excludes event; track `late_dropped_count` |
| **Side output / quarantine** | Needs inspection or out-of-band reprocessing | Preserve lineage, reason, source offset, and event time |
| **Allowed lateness + update** | Window state still retained, sink supports updates | Emits new `UPSERT`/version |
| **Retraction/delta** | Already aggregated and must add/subtract delta | Must retain prior contribution and ensure idempotency |
| **Backfill/recompute** | Late past retention yet accuracy is mandatory | Re-run historical range with pinned source/ref/rule versions |

A late event **does not automatically mean corrupt data**. It can be a valid transaction arriving late due to sparse traffic, broker retries, or an aggressive idleness timeout. Attach a reason code and policy rather than "fixing" `eventTime` to `processingTime`.

### 8.2. Watermark Doesn't Regress; State Updates Only If Retained

For window `[10:00,10:05)` emitted at global 10:15, accepting a `10:02` event requires satisfying the engine's **late-update and retention policies**. Once state is deleted, you cannot magically update it by calling `groupingBy` on one lone event expecting the system to remember the prior total.

When business rules allow updates, emit outputs with a **window key** and version/upsert semantics:

```text
key=(region=HCM, windowStart=10:00)
version=1 amountTotal=100   # initial output
version=2 amountTotal=120   # late correction
```

Consumers must know version 2 supersedes version 1 instead of summing `100 + 120 = 220`. When emitting deltas, ensure `+20` applies exactly once.

### 8.3. Local Watermark of a Resumed Partition

A newly resumed partition may retain its old local watermark or re-initialize per source/framework protocol. Published global watermark **must not decrease**. Even if the partition's low local watermark yields a lower raw `min`, the operator must uphold published monotonicity.

This does not permit ignoring old events without tracking them. Late events must follow the chosen handle/quarantine/drop policy; over time, the partition must emit fresh progress so it stops pinning the global watermark.

## 9. Watermarks, 5-Minute Windows, and Time Boundaries

A 5-minute event-time tumbling window takes the form:

\[
I_k = [t_0 + 5k\text{ minutes},\ t_0 + 5(k+1)\text{ minutes}).
\]

An event at exact `10:05:00.000Z` belongs to `[10:05,10:10)`, not `[10:00,10:05)`. Never use `<= endExclusive` or you double-count boundaries.

In Java 17, compute window starts using Unix seconds:

```java
import java.time.Instant;

static Instant windowStart(Instant eventTime) {
    long seconds = eventTime.getEpochSecond();
    return Instant.ofEpochSecond(
        Math.floorDiv(seconds, 300L) * 300L
    );
}
```

`Math.floorDiv` properly rounds pre-epoch timestamps down to window boundaries. The window has `endExclusive = windowStart.plusSeconds(300)`. This produces **fixed 300-second windows**, not calendar days in a timezone.

### Never Tie Idle-Detection Intervals Directly to Window Size

A partition quiet for 10 **processing-time** minutes does not mean all events across **10 event-time minutes** have arrived. Never auto-advance watermarks via `lastEventTime.plusMinutes(10)` without source proof and an out-of-order model.

If reports require **local calendar days**, define boundaries with `LocalDate` and `ZoneId`; DST transition days differ from 24 hours. Partition silence never alters business-day start/end boundaries—it affects only when operators may emit results.

## 10. Idleness and Closing Windows: Latency vs. Correctness

Excluding an idle input from `min` can jump the watermark from 10:03 to 10:15. Effects include:

1. Windows newly satisfied by the watermark trigger.
2. Downstream emits on-time aggregates.
3. Due event-time timers fire.
4. State past **retention** gets purged per policy.
5. Late events arriving when the partition resumes get dropped or require corrections.

Never evaluate a solution solely by "latency dropped from 12 minutes to 0." Also measure:

- Share of events arriving behind the watermark.
- Correction/retraction count.
- Share of data dropped past allowed lateness.
- Completeness/revenue accuracy of final outputs.
- State and checkpoint sizes.
- Determinism when replaying with pinned rule/source versions.

### Event-Time Triggers Do Not Always Mean Permanent Closure

A window may emit an initial result when the watermark crosses its boundary yet keep state open for late arrivals during a grace period. Thus separate:

- **On-time firing:** emitting the initial result.
- **Late update:** updating emitted results while policy/retention permits.
- **State cleanup:** purging state when no longer obligated to accept/revise under contract.

Frameworks configure triggers and cleanup independently; never assume passing window end immediately purges all state. Conversely, if defaults grant zero allowed lateness, events resuming after idleness are immediately dropped.

## 11. Keyed State, TTL, and Surviving Windows

Suppose there are `K` grouping keys (regions, product categories, or customers) and `W` retained windows. Actual accumulators roughly match active `(key, window)` pairs, denoted `Q`:

\[
0 \le Q \le K \times W.
\]

When a watermark stalls on an idle partition, many windows fail to close and expire. In a continuous stream, `Q` and checkpoint sizes keep climbing even if per-event updates run in `O(1)` or `O(\log K)` amortized time.

**Proper idle detection** unblocks watermarks, triggers cleanup, and shrinks state. **Faulty idle detection** evicts state too soon, losing the ability to apply late updates. This trades off latency, resources, and completeness.

### Processing-Time TTL Differs from Event-Time Retention

A state store's TTL may track processing time while windows and watermarks track event time. A 5-minute wall-clock TTL since last update can expire a window before event-time policy closes it for late events.

Design sequence:

1. Define when a window may emit.
2. Define until when late events are accepted.
3. Pick cleanup/TTL preserving at least the state needed for edits/dedup per policy.
4. Define post-cleanup handling: quarantine/backfill vs. reject.
5. Verify restarts/checkpoints do not unexpectedly alter TTLs.

Never assume "idleness triggered = purge all partition state"; keyed/window state can span multiple partitions by key and requires consistent checkpointing.

## 12. Distinguishing Idleness from Backpressure and Broken Partitions

A partition can "emit no new data to an operator" because:

- The broker holds backlog while the consumer stops polling due to in-flight limits.
- The consumer polls yet workers stall in parsing/joins.
- A slow sink backpressures upstream.
- The partition is rebalancing, lost ownership, or paused.
- Network errors drop both heartbeats and events.

With only a `secondsSinceLastEvent` counter, all of these look identical. Yet several of them **have older events already sitting in flight**, so dropping that input's watermark makes downstream emit and purge windows before queued events arrive.

### Checks Before Marking Idle

| Observation | Question to answer |
| --- | --- |
| `source_lag` | Does the broker still have unfetched records? |
| `fetched_vs_processed` | Are events buffered/in-flight awaiting processing? |
| `last_poll_time` | Is the consumer actively polling the source? |
| `last_heartbeat_time` | Is the source/owner alive? |
| `checkpoint_age` | Is state/sink progress wedged? |
| `backpressure_ratio` | Is a slow stage choking ingress? |
| `last_watermark_change` | Is the local watermark advancing or frozen? |
| `owner_epoch` | Is a rebalance, stale worker, or new owner active? |

Not every metric is available in every engine; the point is **never use absence of downstream callbacks as sole proof**. When infrastructure trouble is suspected, holding the watermark protects completeness, whereas advancing under policy requires accepting corrections; whichever you choose, document it explicitly.

### Empty Broker Partition vs. Empty Consumer

A broker partition having no new records at poll time observes **the current source**, yet still doesn't prove producers won't send past-dated events late. A consumer receiving no records because it is paused or queued observes **reading mechanics**, proving even less about event time.

## 13. Batch End-of-Input Differs from Streaming Idleness

In finite batch, once a partition finishes reading all files/chunks in its manifest, verifies counts, and completes effects, it can signal **finished**. The engine uses end-of-source signals to flush remaining windows.

In continuous streaming, a source may stay quiet for hours and then resume. It is not "finished"; it is only marked temporarily idle under policy.

| Criterion | Temporary idleness | Confirmed end-of-input |
| --- | --- | --- |
| Nature | No new progress in observation window or idle signal | Finite source exhausted at snapshot/version |
| Can new events arrive? | Yes | No, within the finished snapshot scope |
| Should watermark go to infinity? | No | Only per completion protocol and finalization checks |
| Can it resume? | Yes; requires lateness checks | No within the completed scope |
| Impact on state | Allows windows to fire, yet keep lateness | Can flush end-of-source and clean up per policy |
| Use in backfill | Possible, but never replaces EOF signals | Must rely on trustworthy manifests/EOF/checkpoints |

A batch job with 100 partitions where 10 partitions contain zero rows can still complete. Once the engine formally knows empty partitions are finished, they **don't hold watermarks forever**. However, reading 0 rows due to permission errors or disconnects is not proof of an empty partition.

## 14. Distributed Processing: Source Splits, Merged Watermarks, and Rebalance

In multi-worker setups, one worker can read multiple source partitions. Each partition tracks a local watermark and idle status, merged at worker level and merged again downstream.

Illustration:

```mermaid
flowchart TD
    A["Source split p0\nwatermark 10:15"] --> W0["Worker-0\nwatermark from active inputs"]
    B["Source split p1\nidle"] --> W0
    C["Source split p2\nwatermark 10:12"] --> W1["Worker-1\nwatermark from active inputs"]
    W0 --> M["Downstream merge\nwatermark min(10:15,10:12)=10:12"]
    W1 --> M
    M --> D["Event-time windows / timers"]
```

If idleness is observed only after worker-level merging rather than at **source-split level**, identifying which input is blocking becomes hard. Frameworks support idleness and watermark alignment at specific layers; configure them at the right boundary.

### Rebalancing and Resuming Inputs

When partition p1 moves from worker A to worker B:

1. Worker A stops/relinquishes ownership by owner epoch.
2. Checkpoints/source progress and state commit per protocol.
3. Worker B restores confirmed progress, local watermark, and idleness properly.
4. If B reads events older than downstream's global watermark, they obey late policy instead of reopening history.
5. Stale worker A must not commit checkpoints or sink writes after losing ownership where fencing is required.

**Never equate a new worker's watermark with current processing time.** If the source holds older timestamps, initializing watermark to "now" turns valid records into late records en masse.

### Watermark Alignment Differs from Idle Detection

- **Idle detection:** excludes temporarily quiet inputs from holding back the merged watermark.
- **Watermark alignment:** throttles fast inputs relative to slow ones to bound skew and buffer/state size, if supported by the engine.

The two solve opposite problems. An empty partition needs idle detection; a high-volume partition lagging behind needs lag inspection or alignment, not false idleness.

## 15. In Multi-Input Joins, Idle Inputs Also Affect Join Correctness

Window aggregations are not alone. **Interval joins**, **temporal joins**, and **two-stream joins** typically need watermarks from both sides to know when candidate state can expire.

Example:

```text
Orders stream (event time):   progressed to 10:30
Payments stream (event time): stuck at 10:03, silent
Join window:                  waiting for matching payment
```

If `Payments` goes idle, timeouts/cleanups can fire per policy. Yet if a payment for a 10:10 order arrives very late after `Payments` was dropped from watermarks, join state may already be gone.

For multi-input joins, agree on:

- What watermark semantics each input emits.
- Conditions allowing an idle input to be excluded.
- How long join state survives when one side goes silent.
- Whether late matches drop, quarantine, or emit corrections.
- Whether `LEFT/OUTER JOIN` emits "unmatched" early and revises it if a late match arrives.
- Whether event-time reference versions are retained for accurate replays.

**Advancing watermarks by dropping silent inputs can increase result-correction latency**, not just speed up initial displays.

## 16. Resources, Complexity, and Bottlenecks

Let:

- `P`: source partition count.
- `A`: active partition count.
- `I = P - A`: idle or finished partitions (track separately).
- `N`: events arriving in a measurement interval.
- `K`: active grouping keys.
- `Q`: `(key, window)` pairs holding state.
- `L`: watermark skew across partitions.
- `C`: windows fired/cleaned up after a large watermark jump.

A simple coordinator scanning every partition on each update costs `O(P)` per update, or `O(UP)` across `U` updates. For huge `P`, heaps/trees or incremental structures reduce overhead while handling active/idle transitions. The Java 17 snippet above prioritizes clarity over scaling to hundreds of thousands of partitions.

Aggregation state scales with `Q`:

\[
S_{\mathrm{state}} \approx O(Q)
\]

when each pair holds a bounded accumulator, excluding dedup state, buffers, reference indexes, and checkpoints. If a watermark stalls, `Q` grows with new events and uncleaned windows.

When an input becomes idle and the global watermark leaps forward, **many timers come due at once**, causing bursts in CPU, I/O, and sink writes:

- Emitting batches of window results.
- Purging large amounts of keyed state.
- Writing large checkpoints.
- Generating many upserts/retractions if late events appear afterward.

Monitor **peak spikes** when watermarks unstick, not only steady-state behavior while stuck. Backpressure often strikes right when a watermark finally jumps forward.

### Do Not Confuse Latency Reduction with Resource Savings

Proper idle detection shrinks pending windows and memory. Yet if a source flaps between active and idle frequently, repeated late corrections and sink writes raise total I/O. Evaluate throughput, lateness rate, correction rate, peak state, and sink costs together.

## 17. Key Metrics and Alerts

| Metric | Question answered |
| --- | --- |
| `partition_idle_count` | How many splits are currently marked idle? |
| `partition_active_count` | How many splits participate in watermark calculation? |
| `partition_last_event_age` | How long since source received a meaningful event? |
| `partition_last_watermark_age` | How long has local watermark stayed frozen? |
| `watermark_global` | Published event-time progress of the pipeline |
| `watermark_lag_seconds` | Gap between target progress and actual watermark? Specify reference |
| `watermark_skew_seconds` | How far apart are active inputs' progress? |
| `blocking_partition_count` | How many partitions determine the minimum? |
| `late_event_count` | Events arriving behind published progress |
| `late_dropped_count` | Events dropped past deadline |
| `late_correction_count` | Upserts/retractions emitted due to late events |
| `active_window_count`, `state_bytes` | Retained windows and state footprint |
| `event_time_timer_backlog` | Timers queued waiting on watermarks |
| `watermark_jump_seconds` | How far watermark jumped after idleness |
| `source_backlog` / `consumer_lag` | Events waiting at source |
| `in_flight_count` / `backpressure_ratio` | Is consumer stalled rather than source empty? |
| `checkpoint_duration` / `checkpoint_age` | Are state and progress persisting reliably? |
| `partition_owner_epoch` | Rebalances or stale workers emitting progress |

Labels like partition ID can have high cardinality; dashboards must balance granularity against metric cardinality. Never attach `eventId` as a metric label; for personal or payment events, logs and side outputs must enforce proper access control and retention.

### Alert Playbooks

- **Global watermark frozen while inputs still have throughput:** find the active partition with the lowest watermark; compare backlog and idle status.
- **Idle count spikes suddenly:** check whether sources are genuinely empty or networks/brokers failed.
- **Late-dropped spikes after changing timeout:** suspect premature idle detection or a consumer recovering old data.
- **State bytes climb alongside watermark lag:** windows are accumulating behind a slow input.
- **Huge watermark jump and sink latency spike:** timer/emit/cleanup burst upon excluding an idle input.
- **Post-rebalance resume tries to lower global watermark:** inspect local watermark/owner state; keep published frontier monotonic.

## 18. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating no events as end-of-input | Closes windows and purges state early | Separate temporary idleness from source-confirmed finished |
| Taking min including already-idle partitions | Watermark stalls indefinitely on sparse sources | Use proper framework idleness handling |
| Marking idle merely because downstream has no callbacks | Backpressure mistaken for idleness | Check source lag, queues, and in-flight work |
| Letting watermark regress when partition resumes | Contradicts already-fired timers/windows | Keep published watermark monotonic; route late events |
| Using `Instant.now()` as watermark during silence | Drops valid events with older event times | Base watermarks on source progress and policy |
| Marking all idle and emitting `Instant.MAX` | Permanently flushes when sources may still resume | Hold last watermark; reserve infinity for true EOF |
| Failing to track late events after idleness | Unaccounted missing revenue | Metrics, side outputs, corrections/backfills |
| Purging state immediately on on-time window fire | Cannot revise results within allowed lateness | Retention aligned to policy |
| Summing output versions | Double-counts revised figures | Upsert or idempotent retraction/deltas |
| Using processing-time TTL instead of event-time retention | State evicted before late data arrives | Align TTL, watermarks, retries, and corrections |
| Partitioning reports by processing time on recovery | Events land in wrong dates/windows | Keep `Instant` and event-time windowing |
| Forgetting to checkpoint watermark/idleness/cursors | Non-reproducible progress on replay | Snapshot state and source progress consistently |
| Treating local offsets as global order | Breaks across partitions with independent offsets | Track per-partition progress and merge event-time frontier |
| Setting timeout too short just to cut latency | Raises late drops and corrections | Measure inter-arrival/lag; tune with verified SLAs |
| Setting timeout too long | Stuck watermarks, rising RAM and latency | Use source-backed idle detection |
| Assuming every engine uses exact `>= end` | Boundary mismatches | Verify engine watermark and precision semantics |

## 19. Scenario Testing and Invariants

A thorough test suite checks not only happy paths, but **completely empty inputs, backpressure, false idleness, late events, and checkpoint recovery**.

| Test case | Setup | Expected outcome |
| --- | --- | --- |
| Two advancing partitions | p0=10:15, p1=10:12 | Global = min = 10:12 |
| One partition lacks WM | p0=10:15, p1 active uninitialized | Does not jump to p0 unconditionally |
| One idle partition | p0=10:15, p1 idle at 10:03 | Global reaches 10:15 |
| All idle | Both have no events yet can resume | Does not mark source finished |
| True end-of-input | Manifest/EOF confirmed | Flushes end-of-source per framework policy |
| Resume with old event | Global 10:15, p1 event=10:02 | Classified late; global WM does not regress |
| Resume with new event | Valid p1 event advances local WM | Global advances per active inputs |
| Backpressure with backlog | Downstream quiet, source has 1,000 queued | Does not treat source as safely idle |
| Large watermark skew | p0=11:00, p1=10:00 | Global bounded or idle policy governs |
| Late event within retention | Window emitted, state retained | Updates/retracts exactly once |
| Late event past retention | State evicted | Drop/quarantine/backfill per policy |
| Corrected event changes group | HCM → HN, event time unchanged | Subtract old contribution, add new |
| New partition | Uninitialized partition added | Initializes progress properly, never uses `now` |
| Rebalance | p1 moves worker | Owner epoch and watermark/state stay consistent |
| Checkpoint/replay | Restore local/global WM and keyed state | Does not lower published global or double-count |
| Idle timeout edge | Event just before/after threshold | Matches elapsed-time/heartbeat rules |
| Exact window edge | Event timestamp exact 10:05 | Enters `[10:05,10:10)`, not `[10:00,10:05)` |
| Long all-idle period | 1 hour with no events | Bounded state/timers with monitoring |
| Watermark jump | p1 idle jumps global 12 minutes | Timers/emissions/cleanups accurate, burst metered |
| Processing-time lag | Event 10:02 processed at 10:30 | Correct event-time window; explicit late policy |

### Invariant 1 — Published Watermark Never Decreases

For any two consecutive publications:

\[
W_{\text{published},t+1}\ge W_{\text{published},t}.
\]

An input resuming with a low local watermark must never cause downstream to receive a smaller watermark than already published. Late events obey policy rather than silently rewriting closed history.

### Invariant 2 — Min of Active Set Once All Have Progress

When every active input has a watermark, candidate progress is:

\[
W_{\text{candidate}}=\min_{p\in \mathrm{ACTIVE}} W_p.
\]

New published progress respects monotonicity and engine protocols. An active input lacking a watermark must never be assumed caught up to the fastest input. An empty active set must never imply an infinite watermark.

### Invariant 3 — Event Window Is Invariant to Arrival Time

For the same `eventTime` and window definition, an event retains the same window key even when processed after an idle timeout. **Whether it is still accepted or can update results** is a separate question governed by watermarks and late policy.

### Invariant 4 — Input vs. Late-Handling Reconciliation

If an input range has `N` logical events and each reaches a disjoint final decision:

\[
N = N_{\mathrm{onTimeAccepted}}
+ N_{\mathrm{lateAccepted}}
+ N_{\mathrm{lateDropped}}
+ N_{\mathrm{invalid}}
+ N_{\mathrm{otherExplicit}}.
\]

Separate still-unprocessed/in-flight records; in a running job, never count in-flight items as failed. Also separate redelivered messages from unique business event IDs.

### Invariant 5 — Monetary Totals After Corrections

When each sale has one final valid contribution and the sink applies upserts or exact deltas:

\[
\sum_{\text{window,key}}\mathrm{amountFinal}
=
\sum_{\text{accepted logical sale}}\mathrm{amount}.
\]

If overdue events are dropped per policy, the right-hand side includes only sales **accepted under that same policy**, or requires a separate reconciliation for dropped records. Never compare an on-time-only sum against an output containing late corrections without matching scopes.

### Invariant 6 — Only Finished Finite Sources Flush on EOF

A partition silent for a long time does not prove it is finished. End-of-input must be attested by the source contract/manifest/connector; restarts in unbounded streaming can resume delivering records.

## 20. Practice Exercise

An e-commerce platform has four Kafka-like partitions, each assigned to a worker in a consumer group. Records contain `tenantId`, `eventId`, `revision`, `region`, `amount`, `eventTime`, `partitionId`, and `offset`. Revenue uses **5-minute event-time tumbling windows**, and the sink supports upserts by `(region, windowStart, ruleVersion)`.

During 15 minutes of operation:

- `p0` receives continuous transactions; local watermark reaches 10:30.
- `p1`'s last transaction occurred at 10:04; local watermark sits at 10:03.
- `p2` is slow on DB lookups, fetched up to offset 900 with 200 records still queued, local watermark 10:12.
- `p3` has zero events in a finite source snapshot; the connector provides an official end-of-input signal.
- At 10:20 processing time, operators haven't emitted several 10:05–10:15 windows; the business needs timely reports without silently losing revenue.
- After `p1` is marked idle, it later emits an old event at `10:02` plus a valid revision for an already-recorded transaction.

Requirements:

1. Compute the merged watermark while `p0`/`p1`/`p2` are active and `p3` is finished; explain why `p1` blocks windows despite `p0` reaching 10:30.
2. Design an idle-detection policy for `p1` (sparse source) and list signals to verify before excluding it from `min`.
3. Explain why `p2` must **not** be marked idle merely from downstream silence while 200 records sit in flight.
4. Once `p1` is idle, determine the candidate watermark from `p0`/`p2`. Is `[10:05,10:10)` eligible to fire under exclusive-frontier rules?
5. When `p1` resumes with `10:02`, distinguish being **late relative to the published watermark** from eligibility for **late updates** if window state remains.
6. Design allowed lateness, TTL, and correction/retraction so the revised transaction's amount reflects exactly once.
7. Describe behavior when **all of `p0`/`p1`/`p2` go idle** while the source is not finished; can "end-of-stream" emit automatically? Why or why not?
8. Design partition state covering `ACTIVE/IDLE/FINISHED`, local watermark, checkpoints, owner epoch, and last-event activity; draw the state transition machine.
9. Explain restoring watermarks/keyed state when `p1` rebalances to a new worker without watermark regression or stale writes from the old worker.
10. Design metrics/alerts for stuck global watermarks, idle counts, queued records, late drops, corrections, window state bytes, checkpoint duration, and watermark jumps.
11. Write at least ten tests covering `p1` idle, `p2` backpressure, all idle, finished, old/new resumption, window boundaries, rebalance, recovery, and corrections.
12. Propose an A/B experiment comparing two `idleTimeout` settings; specify how to evaluate report latency, late correction rate, dropped revenue, state footprint, and consistency instead of looking only at first-window emission time.

**Completion criteria:** a reviewer can explain **which input governs the merged watermark, why it may or may not be excluded from `min`, what happens to old events when it resumes, and which results/state remain editable once the watermark advances**.

## Takeaway

**An idle partition can freeze an entire pipeline's watermark as long as it stays active.** In `min`-based watermark merging, valid idle marking unblocks watermarks and windows, yet never proves that partition's data has ended permanently. When traffic resumes, old timestamps become late; published watermarks must never move backward.

In DATA_PROCESSING, distinguish **true idleness, slow sources, backpressure, rebalancing, and end-of-input**; place idleness detection at the right source/framework layer; and monitor event-time lag, state size, late events, and corrections. Keep event-time windows intact, preserve checkpoints/keyed state, and specify clear late-data policies to accelerate publication **while keeping outputs explainable, reconcilable, and accurately recoverable**.
