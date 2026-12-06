# Setting State Retention Limits After Window End

> **Chapter:** Time and Windows  
> **Module:** DATA_PROCESSING  
> **Focus:** Determining when a window is eligible to emit results, until when late events are accepted, when results are finalized, and when state can be deleted without breaking the processing contract.

## Learning Objectives

After this lesson, you can:

1. Distinguish **window end**, **watermark**, **on-time emission**, **allowed lateness**, **finalization**, **state retention/TTL**, and **physical cleanup**.
2. Write a state-retention contract with explicit **event-time** deadlines, covering dedicated policies for late records, replays, corrections, and backfills.
3. Explain why **a window reaching its time end does not mean state can immediately be deleted**, and why even a window marked `FINAL` does not prove no future late events will arrive.
4. Bound active window count, key count, accumulator footprint, dedup history, and the memory impact of slow watermarks/partitions.
5. Design **state cleanup** alongside checkpoints, idempotent sinks, output versions, and backpressure caps; prevent old events from resurrecting already-finalized windows.
6. Write a **Java 17 example with Collections and the Stream API** simulating 5-minute windows, 2-minute allowed lateness, 1-minute extra state hold, versioned output updates, and state eviction.
7. Test edge cases across **batch, streaming, and distributed systems**, including watermark jumps, exact boundaries, crash/replay, session merges, TTL, and late-event policies.

## 1. Problem: The Window Ended at 10:05 — When Can We Delete State?

Suppose a pipeline sums revenue by SKU in **5-minute event-time windows**:

~~~text
Window W0 = [10:00, 10:05)
  PEN  10:01 → 100 units
  BOOK 10:02 →  50 units
  PEN  10:04 →  30 units
~~~

When the system observes the watermark reaching **10:05**, it can emit the on-time results:

~~~text
W0 / PEN  = 130
W0 / BOOK = 50
~~~

However, at **10:05:20**, a valid event that occurred at **10:04:50** arrives at the pipeline:

~~~text
PEN, occurredAt=10:04:50, value=20
~~~

If state was deleted the moment the watermark hit 10:05, the pipeline no longer has `130` to revise to **150**. It would drop the event, open a fresh accumulator showing `20`, or wrongly add it to the 10:05–10:10 window.

Conversely, keeping **every window forever** makes memory in a long-running system grow continuously with keys and past windows. With millions of keys, that causes **GC pressure, huge checkpoints, backpressure, and out-of-memory failures**.

**Practical problem:** choose a **mutation-acceptance horizon** and a **state-retention horizon** that satisfy late-data needs within bounded resources, while specifying deterministic behavior for events arriving beyond those horizons.

### 1.1. Role of State in DATA_PROCESSING

~~~mermaid
flowchart LR
    A["Event source"] --> B["Decode, parse, validate"]
    B --> C["Normalize key + event time"]
    C --> D["Dedup / filter"]
    D --> E["Assign event to window"]
    E --> F["Update keyed window state"]
    F --> G["Emit snapshot/version"]
    F --> H["Timers + watermarks"]
    H --> I["Finalization"]
    I --> J["State cleanup"]
    B -->|Contract violation| Q["Quarantine"]
    E -->|Too late| L["Late-event policy"]
~~~

Window state typically holds **grouped/aggregated** metrics per `(key,window)`; deduplication, joins, and window metadata may require **separate** state structures. Deleting one aggregate map does not automatically free every related piece of pipeline state.

## 2. Time Concepts That Must Stay Separate

| Concept | Meaning | Must not be equated with |
| --- | --- | --- |
| **Event time** | Business timestamp attached to the event | When the message arrived at consumer |
| **Processing time** | When the processor processes or measures wall time | When the event actually happened |
| **Window end** | Exclusive upper bound of a time interval | Time when all window events are guaranteed present |
| **Watermark** | Event-time progress signal per engine/source semantics | Global log offset or absolute proof no late events remain |
| **On-time emission** | Result emitted at the designated on-time milestone | Permanently immutable result |
| **Allowed lateness** | Horizon permitting updates/retractions after on-time emission | Query-state retention or broker retention |
| **Finalization** | Milestone where app/engine stops accepting edits under current policy | Physical state deletion or deleting published reports |
| **State retention/TTL** | Retention duration for a specific piece of state | Automatic end-to-end replay/idempotency guarantee |
| **Cleanup** | Physical state deletion or marking for garbage collection | When sink data should be deleted |
| **Sink retention** | How long published outputs are stored | How long working state stays in the processor |

In practice, frameworks vary in naming timers, triggers, allowed lateness, state TTL, and cleanup. This lesson defines an **explicit illustrative contract** to distinguish each milestone; never assume every framework exposes these exact milestones via the same API.

### 2.1. Half-Open Windows

A 5-minute tumbling window has the form:

\[
W_0=[10{:}00,10{:}05),\qquad
W_1=[10{:}05,10{:}10)
\]

An event with `eventTime = 10:04:59.999` belongs to **W0**; an event at **exact 10:05:00** belongs to **W1**. Half-open intervals prevent boundary events from being counted in two adjacent windows.

### 2.2. A Window Ending in Event Time May Not Be Closed in the Processor

If the machine wall clock shows **10:06**, you cannot infer the event-time watermark has passed **10:05**. A source partition may lag, disconnect, or still emit events carrying older timestamps.

In event-time processing, whether a window can emit or close must follow **the system's event-time progress rules**, not simply comparing `Instant.now()` against `windowEnd`.

## 3. Three-Milestone Contract: On-Time Emission, Finalization, and Cleanup

Let:

- \(E\): **endExclusive** of the window.
- \(W\): current watermark, non-decreasing within processing scope.
- \(L\): duration accepting late events past end.
- \(H\): extra state hold duration **post-finalization** for queries, diagnostics, or reconciliation.

Under this lesson's contract:

\[
T_{\mathrm{onTime}}=E
\]

\[
T_{\mathrm{final}}=E+L
\]

\[
T_{\mathrm{cleanup}}=E+L+H
\]

A stateful `window/key` passes through:

| Watermark condition | Logical state | May events update the window? | Allowed actions |
| --- | --- | --- | --- |
| \(W<E\) | `OPEN` | Yes, if valid | Update accumulator |
| \(E\le W<E+L\) | `ON_TIME_EMITTED` | Yes, per late policy | Emit revision/upsert if contribution changed |
| \(E+L\le W<E+L+H\) | `FINAL_RETAINED` | **No** under this contract | Retain state for query/reconciliation, read-only |
| \(W\ge E+L+H\) | `CLEANED` | **No** | Purge working state; retain metadata/sink per separate policy |

**Consistent boundary check:** under the table conditions, an event arriving when **`W == E + L`** is already **too late**. Never interpret "2-minute allowed lateness" as allowing edits at any wall-clock time before 10:07.

### 3.1. Concrete Example

Let `W0` be `[10:00,10:05)` with:

~~~text
WINDOW_SIZE      = 5 minutes
ALLOWED_LATENESS = 2 minutes
POST_FINAL_HOLD  = 1 minute
~~~

Timeline:

~~~text
10:00                  10:05        10:07       10:08
  |----------------------|------------|-----------|
     W0: event time      ON_TIME      FINAL       CLEANUP
                         allow late   reject      purge working
                         updates      late events state
~~~

Walkthrough:

- Watermark advances to **10:05**: emit on-time snapshots for keys observed in W0.
- A W0 event arrives at watermark **10:05:30**: still inside the acceptance horizon, added to state, emitting an updated version.
- Watermark reaches **10:07**: emit `FINAL`; from here on, reject new W0 edits per policy.
- Watermark reaches **10:08**: purge W0's accumulators and dedup state from the processor.

**Between 10:07 and 10:08**, state still exists yet **is immutable**. This is an intentional hold period, not a "reopened" window.

### 3.2. Is `H = 0` Valid?

Yes. If there is no need to retain state post-finalization, set \(H=0\) and clean up immediately upon finalizing, **after** outputs are safely preserved per commit/checkpoint contract.

Some applications pick \(H>0\) for debugging or querying finalized state directly in the processor. This consumes memory and **does not extend allowed lateness**.

### 3.3. `FINAL` Is a Contract Decision, Not Absolute Truth

Watermarks and late-event horizons reflect **operational assumptions/conditions**. Data with older timestamps can arrive **after** finalization due to networks, source recovery, manual late entry, or backfills.

The system therefore needs a policy:

- Drop and track metrics against source (appropriate only when business tolerates losing late contributions).
- Route to an auditable `TOO_LATE`/quarantine branch.
- Trigger a **backfill/recompute** workflow publishing a new version.
- Flag finalized reports as needing out-of-band correction.

No single choice fits every application. Monetary, transaction, or inventory reports generally forbid silently dropping late data.

## 4. State TTL Differs from Allowed Lateness and Sink Retention

A frequent bug is setting `state.ttl = 5 minutes` and assuming a 5-minute window will process properly.

If a window starts at 10:00, ends at 10:05, and permits late events until watermark 10:07, a 5-minute TTL measured from **the first update at 10:00** expires **before the window even finalizes**. The system loses state while still obligated to accept late events.

### 4.1. Clocks Driving TTL

| Limit type | Clock / progress basis | Risk |
| --- | --- | --- |
| **Event-time cleanup** | Watermarks and end/final/cleanup milestones | State held long if watermark stalls |
| **Processing-time TTL** | Processor runtime elapsed clock | Can expire state before event time is ready to finalize |
| **Idle timeout** | Time since last event for a key | Quiet keys can still have unfinalized windows |
| **Checkpoint/sink retention** | Durable storage retention rules | Does not automatically reflect late-event horizons |
| **Dedup TTL** | Event age, processing age, or replay horizon | Replays past TTL can get recounted |

Never lump all TTLs into one generic `retentionMinutes` parameter. Design docs should specify **which state is retained, when its clock starts, eviction conditions, triggering mechanism, and consequences for subsequent arrivals**.

### 4.2. Separate at Least Four Kinds of State

| State kind | Typical contents | Suggested cleanup condition |
| --- | --- | --- |
| **Window accumulator** | Count, sum, min/max, histogram | Once edits stop and outputs are durable |
| **Dedup state** | Event ID, source position, fingerprint | Across the **committed** replay/idempotency horizon, potentially longer than the window |
| **Join/reference state** | Records from another stream awaiting match | By join wait window, update/retraction, and its own lateness policy |
| **Sink/result state** | Final snapshots, versions, audit manifests | Per reporting, query, audit, and backfill rules |

A pipeline may purge **W0's accumulator** while retaining **idempotency keys** longer to guard against source redeliveries. Conversely, if every event targeting W0 past final is rejected anyway, **W0-scoped** dedup state can purge with the window—provided you prove that fits the contract.

### 4.3. Physical Deletion May Lag Logical Milestones

In real engines, state expiration often happens **lazily** on reads/writes, via background compaction, or on timer sweeps. Consequently:

- **Refusing late events post-final** is a logical condition.
- **Freeing bytes on disk/RAM on the dot** is a resource action that may lag.

If a design demands "all bytes vanish at exact 10:08:00," verify whether the engine/backend actually provides that guarantee. Do not infer from `TTL=1 minute` that every record is physically erased at the 60th second.

## 5. Policy for Events Arriving After Window Finalization

Receiving an event whose event time falls in an old window after `FINAL` raises the question: **preserve final or revise history?**

| Policy | Handling | When appropriate | Must disclose |
| --- | --- | --- | --- |
| `DROP_WITH_METRIC` | Do not alter state; count `tooLate` | Real-time metrics tolerating late omission | Drop rate, scope of guarantee |
| `SIDE_OUTPUT` | Divert record to late channel | Auditing/investigation and separate processing needed | Reprocessing path, retention |
| `QUARANTINE` | Hold record with reason and lineage | Late record violates data SLA | Resolution workflow and approval |
| `BACKFILL` | Recompute history from canonical source | Reports require high completeness | Replacement report version and reconciliation |
| `RETRACTION`/`REVISION` | Retract/update published output | Sink and consumers support revisions | Key, version, application order |

**Never recreate empty `window state`** after cleanup simply because an old event arrived. If W0 finalized at 150, creating fresh state at `total=20` and emitting `W0=20` overwrites history wrongly; emitting `W0 delta=20` can also be wrong if the event was a replay.

### 5.1. `TOO_LATE` and `INVALID` Are Different

An event with valid timestamp `10:04` arriving after watermark `10:07` has neither syntax errors nor invalid money. It is **overdue under the window contract**.

An unparseable timestamp, negative quantity violating contract, or arithmetic overflow is **`INVALID`** before lateness is even checked. Separating these helps operations tell:

- Whether source data quality is broken.
- Whether watermarks/allowed lateness match real source latency.
- Whether valid events are missing from official reports.

### 5.2. Replays Past Cleanup and Retaining Dedup History

Suppose `E-01` contributed 100 to W0. After cleanup, the source redelivers the same event:

- If policy rejects **all W0 events after final**, it is flagged `TOO_LATE` and **does not reopen state**.
- If the system still permits backfills or late revisions, it must know `E-01` was already counted, or **recompute from canonical sources**. Otherwise it risks double-counting.

Never claim "dedup TTL equals window size" as a universal rule. **The dedup horizon must cover the entire horizon during which the same event can still produce sink effects.**

## 6. Bounding Memory from Keys, Windows, and Lateness

Let:

- \(K\): concurrently active keys.
- \(D\): tumbling window length.
- \(L\): allowed lateness.
- \(H\): post-final retention.
- \(B\): average state bytes per `(key,window)` **including estimated overhead**.

Under steady watermark progression, windows coexist inside horizon:

\[
R=D+L+H
\]

An **illustrative estimate** for retained windows per key:

\[
N_{\mathrm{windows/key}}\approx
\left\lceil\frac{D+L+H}{D}\right\rceil
\]

With \(D=5\) minutes, \(L=2\) minutes, \(H=1\) minute:

\[
\left\lceil\frac{5+2+1}{5}\right\rceil=2
\]

This is an **estimate under a uniform tumbling model with steady watermarks**, not a hard bound for every engine. At boundaries, live stateful windows depend on creation/cleanup order and inactive keys. Far-future event timestamps, pinned checkpoints, stale state, or stalled watermarks can push actual state **above this estimate**.

With \(K=100{,}000\) keys and average \(B=240\) bytes per `(key,window)`, a rough estimate is:

\[
M\approx K\times2\times240
=48{,}000{,}000\ {\rm bytes}\approx45.8\ {\rm MiB}
\]

**Do not treat this number as a measured heap budget.** It omits:

- Dedup IDs, hash tables, state-store indexes, Java object headers, and GC metadata.
- Serialized state, checkpoints, replicas, pending writes, and compaction.
- Joins/side outputs, late-event buffers, network queues, and sliding/session windows.
- Skew/hot keys and peak-to-average ratios.

### 6.1. Sliding and Session Windows Have Different Costs

- **Tumbling:** each event typically enters one non-overlapping fixed-length window.
- **Sliding:** one event can enter **multiple windows**; contributions and state scale with slide and size.
- **Session:** window edges **depend on inter-event spacing**; a late event can **bridge two sessions**, forcing state merges and output retractions.

Never apply the tumbling formula as a hard limit across all window types.

### 6.2. Stalled Watermarks Are a State-Growth Risk

When cleanup depends solely on event-time watermarks and the watermark **stops advancing**:

1. Finalization/cleanup milestones never trigger.
2. Old state does not expire on the wall clock.
3. Events for newer windows or keys keep allocating state, growing memory.

Distributed systems may require **idle-partition detection**, source watermark policies, and queue/memory caps; any mechanism that "pushes watermarks along" must be weighed against the risk of **falsely dropping late data**.

### 6.3. Enforcing Hard Limits When Resources Run Out

A worker might enforce limits such as:

~~~text
maxActiveWindowsPerWorker = 250000
maxDedupEntriesPerWorker  = 2000000
maxPendingBytes           = 256 MiB
maxCheckpointDuration     = approved SLO threshold
~~~

These are **illustrative values, not recommended defaults**. Upon hitting a cap, never delete unfinalized state just to "free RAM."

Better responses include **backpressure, disk spill / another state backend, adding partitions, trimming post-final retention, or revising lateness policy with business sign-off**.

## 7. Closing a Window Does Not Mean Deleting Immediately

A safe design separates the steps:

~~~mermaid
flowchart TD
    A["OPEN: accept valid events"] --> B{"watermark >= end?"}
    B -->|No| A
    B -->|Yes| C["Emit ON_TIME snapshot"]
    C --> D["Allow late updates while W < end+L"]
    D -->|Valid late| E["Update state + emit revision"]
    E --> D
    D -->|W >= end+L| F["Emit FINAL + lock window"]
    F --> G["Hold state extra H, read-only"]
    G -->|W >= end+L+H| I["Cleanup state once outputs durable"]
    F --> J["Reject/side-output late beyond policy"]
    I --> J
~~~

### 7.1. Even After Emitting `FINAL`, Deletion May Wait

Even when an event-time timer fires finalization, the processor must check:

- Did the sink acknowledge the `FINAL` result per contract?
- Did checkpoints persist the associated state and source offsets?
- Could retries write duplicate outputs?
- Must cleanup timers/metadata persist for crash recovery?

For instance, emitting `FINAL W0=150` to a sink and crashing before checkpointing causes the restarted processor to replay late events and re-emit `FINAL`. If the sink merely `APPEND`s sums, totals break. Sinks should treat outputs as **versioned snapshots/upserts** or use matching transactions/idempotency.

### 7.2. Conditional Cleanup Tied to Acknowledgments/Commits

Some architectures enforce a **compound condition**:

~~~text
eligibleForCleanup =
    eventTimePassedCleanupDeadline
    AND requiredFinalOutputCommitted
    AND state/offsetCheckpointConsistent
~~~

Not every engine expresses this as an explicit boolean in user code; many coordinate via checkpoints and operator lifecycles. Still, the design must identify **what proof permits purging state without losing recoverability**.

### 7.3. What If Publishing `FINAL` Fails?

Never flip `window.state=SUCCESS` and delete everything needed for retry. Instead:

- Hold the window in `FINAL_PENDING_COMMIT`.
- Persist the snapshot and idempotency key for retry.
- Stall progress / apply upstream backpressure or checkpoint per engine rules.
- Escalate to operations once retry budgets exhaust.

**Sink failures and late events are separate failure domains.** The former needs output recovery; the latter needs a data contract.

## 8. Hands-On Example: 5-Minute Window, L=2 Minutes, H=1 Minute

We build a simulated processor for **two keys `A`, `B`**. Each event carries:

- `eventId`: unique **within `(key,window)`** in the example.
- `key`: `A` or `B`.
- `eventTime`: UTC `Instant`.
- `amount`: positive integer; sums use `Math.addExact`.

**Note:** if the source guarantees **global** IDs or can emit the same ID into another window, production requires cross-window deduplication over a matching scope/horizon. Here, dedup lives **inside `(key,window)` state**.

### 8.1. Event Sequence and Watermark Progression

| Step | Action | Watermark on arrival | Outcome |
| --- | --- | --- | --- |
| 1 | `E-01 A 10:01 +100` | 10:00 | Accepted W0/A |
| 2 | `E-02 B 10:02 +50` | 10:00 | Accepted W0/B |
| 3 | `E-03 A 10:04:30 +30` | 10:00 | Accepted W0/A |
| 4 | Identical replay `E-02` | 10:00 | `DUPLICATE`, not added |
| 5 | `E-02` same ID, amount=70 | 10:00 | `CONFLICT`, not added |
| 6 | Advance watermark to **10:05** | 10:05 | `ON_TIME`: W0/A=130, W0/B=50 |
| 7 | `E-04 A 10:04:50 +20` | 10:05 | Accepted late; W0/A becomes **150**, emit revision |
| 8 | `E-05 A 10:06 +40` | 10:05 | Accepted W1/A |
| 9 | Advance watermark to **10:07** | 10:07 | `FINAL`: W0/A=150, W0/B=50 |
| 10 | `E-06 B 10:03 +10` | 10:07 | `TOO_LATE`, does not alter W0 |
| 11 | Advance watermark to **10:08** | 10:08 | Cleanup state for W0/A and W0/B |
| 12 | Replay `E-01 A 10:01 +100` | 10:08 | `TOO_LATE`, does not reopen W0 |
| 13 | Watermark to **10:10** | 10:10 | `ON_TIME`: W1/A=40 |
| 14 | Watermark to **10:12** | 10:12 | `FINAL`: W1/A=40 |
| 15 | Watermark to **10:13** | 10:13 | Cleanup state for W1/A |

**Watermark values are simulator-driven event-time progress**, not wall-clock timestamps on a machine.

### 8.2. Published Results

| `(key,window)` | ON_TIME | Post-on-time update | FINAL | Cleanup |
| --- | ---: | ---: | ---: | --- |
| `(A,[10:00,10:05))` | 130 | 150 | **150** | 10:08 |
| `(B,[10:00,10:05))` | 50 | — | **50** | 10:08 |
| `(A,[10:05,10:10))` | 40 | — | **40** | 10:13 |

Sum of the three **FINAL** results:

\[
150+50+40=240
\]

Reconciliation of **delivery attempts**:

\[
9=5_{\mathrm{accepted}}+
1_{\mathrm{duplicate}}+
1_{\mathrm{conflict}}+
2_{\mathrm{tooLate}}
\]

Among the 5 accepted, **1 was accepted after `ON_TIME` yet before `FINAL`**. Three `(key,window)` groups received data, so end-of-run expectations are:

~~~text
onTimeEmissions=3
lateUpserts=1
finalEmissions=3
cleanedWindows=3
activeWindowStates=0
~~~

### 8.3. Emit Versions, Do Not Sum Snapshots

For W0/A:

~~~text
ON_TIME  version=1 amount=130
REVISION version=2 amount=150
FINAL    version=3 amount=150
~~~

These are **three snapshots of the same result key `(A,W0)`**, not three deltas to sum. An upsert sink retains **the highest version**; downstream must never compute `130+150+150 = 430`.

Delta-only sinks require a different protocol: unique delta versions/IDs with idempotency, or explicit retractions. The Java example demonstrates **versioned snapshots**.

## 9. Java 17: Emit, Accept Late Updates, and Clean Up State

The program uses:

- `Instant` and `Duration` for time; no guessing epoch seconds vs. millis.
- `record KeyWindow(key,start)` as state key.
- `TreeMap<KeyWindow,WindowState>` to retain state by key/window.
- `Map<eventId,Fingerprint>` to detect duplicates and conflicts **while window remains open**.
- `advanceWatermark(...)` to trigger `ON_TIME`, `FINAL`, `CLEANUP` per Section 3's contract.
- `Math.addExact` to guard additions and version numbers.
- `List<Emission>` and `Map<KeyWindow,Emission>` simulating emission history and final sink state.
- Stream API to reconcile received deliveries and sum **FINAL snapshots**, avoiding summing intermediate snapshots.

**Demo scope:** sequential processing, manually supplied watermarks, in-RAM state and sink, no brokers/checkpoints/transactions. It focuses on **late-event acceptance deadlines and state cleanup**, not replacing a stream processing framework.

### 9.1. Complete Program

Save as **WindowStateRetentionDemo.java**, compile with Java 17+:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.*;
import java.util.stream.Collectors;

public class WindowStateRetentionDemo {
    private static final long WINDOW_SECONDS = 5L * 60L;
    private static final Duration WINDOW = Duration.ofMinutes(5);
    private static final Duration LATENESS = Duration.ofMinutes(2);
    private static final Duration POST_FINAL_HOLD = Duration.ofMinutes(1);

    record Event(
        String eventId, String key,
        Instant eventTime, long amount
    ) {}

    record KeyWindow(String key, Instant start) {
        Instant end() {
            return start.plus(WINDOW);
        }
        Instant finalAt() {
            return end().plus(LATENESS);
        }
        Instant cleanupAt() {
            return finalAt().plus(POST_FINAL_HOLD);
        }
    }

    record Fingerprint(Instant eventTime, long amount) {}

    record Emission(
        KeyWindow keyWindow, String kind, long version,
        long eventCount, long amountSum
    ) {}

    private static final Comparator<KeyWindow> WINDOW_ORDER =
        Comparator.comparing(KeyWindow::start)
            .thenComparing(KeyWindow::key);

    static final class WindowState {
        long eventCount = 0L;
        long amountSum = 0L;
        long outputVersion = 0L;
        boolean onTimeEmitted = false;
        boolean finalized = false;

        // Exact within key+window scope while state still exists.
        final Map<String, Fingerprint> seen = new HashMap<>();
    }

    static KeyWindow windowOf(Event event) {
        long second = event.eventTime().getEpochSecond();
        long bucket = Math.floorDiv(second, WINDOW_SECONDS);
        long startSecond = Math.multiplyExact(
            bucket, WINDOW_SECONDS);
        return new KeyWindow(
            event.key(), Instant.ofEpochSecond(startSecond));
    }

    static final class Engine {
        private final NavigableMap<KeyWindow, WindowState> states =
            new TreeMap<>(WINDOW_ORDER);
        private final List<Emission> history = new ArrayList<>();
        private final Map<KeyWindow, Emission> latest =
            new TreeMap<>(WINDOW_ORDER);

        private Instant watermark =
            Instant.parse("2026-11-01T10:00:00Z");

        long received = 0L;
        long accepted = 0L;
        long duplicate = 0L;
        long conflict = 0L;
        long tooLate = 0L;
        long invalid = 0L;
        long lateUpserts = 0L;
        long onTimeEmissions = 0L;
        long finalEmissions = 0L;
        long cleanedWindows = 0L;

        String ingest(Event event) {
            received = Math.addExact(received, 1L);
            if (event == null
                || event.eventId() == null
                || event.eventId().isBlank()
                || event.key() == null
                || !Set.of("A", "B").contains(event.key())
                || event.eventTime() == null
                || event.amount() <= 0L) {
                invalid = Math.addExact(invalid, 1L);
                return "INVALID";
            }

            KeyWindow window = windowOf(event);
            // Check deadline BEFORE creating state.
            // Once final/cleaned, never reopen the window.
            if (!watermark.isBefore(window.finalAt())) {
                tooLate = Math.addExact(tooLate, 1L);
                return "TOO_LATE";
            }

            WindowState state = states.computeIfAbsent(
                window, ignored -> new WindowState());
            Fingerprint fp = new Fingerprint(
                event.eventTime(), event.amount());
            Fingerprint old = state.seen.get(event.eventId());
            if (old != null) {
                if (old.equals(fp)) {
                    duplicate = Math.addExact(duplicate, 1L);
                    return "DUPLICATE";
                }
                conflict = Math.addExact(conflict, 1L);
                return "CONFLICT";
            }

            // Stage checked additions before mutating state.
            long nextCount = Math.addExact(state.eventCount, 1L);
            long nextSum = Math.addExact(
                state.amountSum, event.amount());
            long nextAccepted = Math.addExact(accepted, 1L);

            state.seen.put(event.eventId(), fp);
            state.eventCount = nextCount;
            state.amountSum = nextSum;
            accepted = nextAccepted;

            // Late relative to ON_TIME milestone, yet BEFORE final.
            boolean afterOnTime = !watermark.isBefore(window.end());
            if (afterOnTime) {
                // Upsert even if a new key appears late for the first time.
                state.onTimeEmitted = true;
                emit("LATE_UPSERT", window, state);
                lateUpserts = Math.addExact(lateUpserts, 1L);
                return "ACCEPTED_LATE";
            }
            return "ACCEPTED";
        }

        private void emit(
            String kind, KeyWindow window, WindowState state
        ) {
            long nextVersion = Math.addExact(
                state.outputVersion, 1L);
            Emission item = new Emission(
                window, kind, nextVersion,
                state.eventCount, state.amountSum);

            Emission previous = latest.get(window);
            if (previous != null
                && item.version() <= previous.version()) {
                throw new IllegalStateException(
                    "NON_MONOTONIC_OUTPUT_VERSION");
            }
            state.outputVersion = nextVersion;
            history.add(item);
            latest.put(window, item);

            System.out.printf(Locale.ROOT,
                "emit=%s window=%s key=%s version=%d"
                    + " count=%d amount=%d%n",
                kind, window.start(), window.key(),
                nextVersion,
                state.eventCount, state.amountSum);
        }

        void advanceWatermark(Instant next) {
            if (next == null || next.isBefore(watermark)) {
                throw new IllegalArgumentException(
                    "WATERMARK_MUST_NOT_DECREASE");
            }
            watermark = next;
            System.out.println("watermark=" + watermark);

            // Do not use forEach and remove directly from Map.
            Iterator<Map.Entry<KeyWindow, WindowState>> it =
                states.entrySet().iterator();
            while (it.hasNext()) {
                Map.Entry<KeyWindow, WindowState> entry =
                    it.next();
                KeyWindow window = entry.getKey();
                WindowState state = entry.getValue();

                if (!state.onTimeEmitted
                    && !watermark.isBefore(window.end())) {
                    emit("ON_TIME", window, state);
                    state.onTimeEmitted = true;
                    onTimeEmissions = Math.addExact(
                        onTimeEmissions, 1L);
                }

                if (!state.finalized
                    && !watermark.isBefore(window.finalAt())) {
                    emit("FINAL", window, state);
                    state.finalized = true;
                    finalEmissions = Math.addExact(
                        finalEmissions, 1L);
                }

                if (!watermark.isBefore(window.cleanupAt())) {
                    if (!state.finalized) {
                        throw new IllegalStateException(
                            "CLEANUP_BEFORE_FINAL");
                    }
                    it.remove();
                    cleanedWindows = Math.addExact(
                        cleanedWindows, 1L);
                    System.out.printf(
                        "cleanup window=%s key=%s%n",
                        window.start(), window.key());
                }
            }
        }

        int activeStateCount() {
            return states.size();
        }

        Map<KeyWindow, Emission> latestSnapshots() {
            return Collections.unmodifiableMap(latest);
        }

        List<Emission> outputHistory() {
            return Collections.unmodifiableList(history);
        }
    }

    static Event e(
        String id, String key, String eventTime, long amount
    ) {
        return new Event(
            id, key, Instant.parse(eventTime), amount);
    }

    static void deliver(Engine engine, Event event) {
        String outcome = engine.ingest(event);
        System.out.printf(
            "receive=%s outcome=%s%n",
            event.eventId(), outcome);
    }

    public static void main(String[] args) {
        Engine engine = new Engine();

        // W0=[10:00,10:05). L=2 minutes. H=1 minute.
        Event e1 = e(
            "E-01", "A", "2026-11-01T10:01:00Z", 100);
        Event e2 = e(
            "E-02", "B", "2026-11-01T10:02:00Z", 50);
        Event e3 = e(
            "E-03", "A", "2026-11-01T10:04:30Z", 30);

        deliver(engine, e1);
        deliver(engine, e2);
        deliver(engine, e3);
        deliver(engine, e2); // Replay.
        deliver(engine, e(
            "E-02", "B", "2026-11-01T10:02:00Z", 70));

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:05:00Z"));

        deliver(engine, e(
            "E-04", "A", "2026-11-01T10:04:50Z", 20));
        deliver(engine, e(
            "E-05", "A", "2026-11-01T10:06:00Z", 40));

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:07:00Z"));
        deliver(engine, e(
            "E-06", "B", "2026-11-01T10:03:00Z", 10));

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:08:00Z"));
        deliver(engine, e1); // Old replay AFTER cleanup.

        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:10:00Z"));
        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:12:00Z"));
        engine.advanceWatermark(
            Instant.parse("2026-11-01T10:13:00Z"));

        KeyWindow a0 = new KeyWindow(
            "A", Instant.parse("2026-11-01T10:00:00Z"));
        KeyWindow b0 = new KeyWindow(
            "B", Instant.parse("2026-11-01T10:00:00Z"));
        KeyWindow a1 = new KeyWindow(
            "A", Instant.parse("2026-11-01T10:05:00Z"));

        Map<KeyWindow, Long> expected = Map.of(
            a0, 150L, b0, 50L, a1, 40L);
        Map<KeyWindow, Emission> latest =
            engine.latestSnapshots();
        Map<KeyWindow, Long> actual = latest.entrySet().stream()
            .collect(Collectors.toMap(
                Map.Entry::getKey,
                entry -> entry.getValue().amountSum()
            ));

        long finalTotal = latest.values().stream()
            .map(Emission::amountSum)
            .reduce(0L, Math::addExact);

        long onTimeOutputCount = engine.outputHistory().stream()
            .filter(o -> o.kind().equals("ON_TIME"))
            .count();
        long finalOutputCount = engine.outputHistory().stream()
            .filter(o -> o.kind().equals("FINAL"))
            .count();
        long lateOutputCount = engine.outputHistory().stream()
            .filter(o -> o.kind().equals("LATE_UPSERT"))
            .count();

        if (engine.received != 9L
            || engine.accepted != 5L
            || engine.duplicate != 1L
            || engine.conflict != 1L
            || engine.tooLate != 2L
            || engine.invalid != 0L
            || engine.received
                != engine.accepted + engine.duplicate
                    + engine.conflict + engine.tooLate
                    + engine.invalid
            || engine.onTimeEmissions != 3L
            || engine.finalEmissions != 3L
            || engine.lateUpserts != 1L
            || engine.cleanedWindows != 3L
            || engine.activeStateCount() != 0
            || !actual.equals(expected)
            || !latest.values().stream()
                .allMatch(o -> o.kind().equals("FINAL"))
            || onTimeOutputCount != 3L
            || finalOutputCount != 3L
            || lateOutputCount != 1L
            || finalTotal != 240L) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "received=%d accepted=%d duplicate=%d"
                + " conflict=%d tooLate=%d invalid=%d%n",
            engine.received, engine.accepted,
            engine.duplicate, engine.conflict,
            engine.tooLate, engine.invalid);
        System.out.printf(Locale.ROOT,
            "onTimeEmissions=%d lateUpserts=%d"
                + " finalEmissions=%d cleanedWindows=%d%n",
            engine.onTimeEmissions, engine.lateUpserts,
            engine.finalEmissions, engine.cleanedWindows);
        System.out.println(
            "activeWindowStates=" + engine.activeStateCount());
        System.out.println("finalTotal=" + finalTotal);
        System.out.println("readback=PASS");
    }
}
~~~

Run inside a directory with JDK 17:

~~~bash
javac WindowStateRetentionDemo.java
java WindowStateRetentionDemo
~~~

### 9.2. Key Output Lines

For readability, below are **the key output lines** in execution order; intermediate `receive` and `watermark` lines are also printed by the program:

~~~text
emit=ON_TIME window=2026-11-01T10:00:00Z key=A version=1 count=2 amount=130
emit=ON_TIME window=2026-11-01T10:00:00Z key=B version=1 count=1 amount=50
emit=LATE_UPSERT window=2026-11-01T10:00:00Z key=A version=2 count=3 amount=150
emit=FINAL window=2026-11-01T10:00:00Z key=A version=3 count=3 amount=150
emit=FINAL window=2026-11-01T10:00:00Z key=B version=2 count=1 amount=50
cleanup window=2026-11-01T10:00:00Z key=A
cleanup window=2026-11-01T10:00:00Z key=B
emit=ON_TIME window=2026-11-01T10:05:00Z key=A version=1 count=1 amount=40
emit=FINAL window=2026-11-01T10:05:00Z key=A version=2 count=1 amount=40
cleanup window=2026-11-01T10:05:00Z key=A
received=9 accepted=5 duplicate=1 conflict=1 tooLate=2 invalid=0
onTimeEmissions=3 lateUpserts=1 finalEmissions=3 cleanedWindows=3
activeWindowStates=0
finalTotal=240
readback=PASS
~~~

### 9.3. Why Didn't E-06 and Replayed E-01 Reopen State?

When E-06 arrives, the watermark is already **10:07**, equal to W0's \(E+L\) threshold. The program checks:

~~~java
if (!watermark.isBefore(window.finalAt())) {
    return "TOO_LATE";
}
~~~

**Before** calling `states.computeIfAbsent(...)`. Hence no new state is allocated once finalized; after cleanup, the condition still holds.

This is a **logical guardrail** protecting semantics independently of whether W0's physical state is still in RAM or deleted.

### 9.4. Why Does `latestSnapshots` Outlive Window State?

In the demo, `latest` simulates **published results at the sink**, while `states` is the processor's **working state**. After cleanup, `states` is empty yet `latest` retains the 3 `FINAL` results for verification.

In production, result storage has its **own retention policy and resource costs**; never use the demo's in-RAM `Map` as a durable reporting store.

### 9.5. Limitations and Upgrade Points

- `Engine.advanceWatermark` accepts **manually supplied** watermarks; it does not derive them from partitions or clocks.
- `TreeMap` holds state in RAM; `latest` and `history` also live in RAM with no crash recovery transactions or checkpoints.
- `emit → update map → cleanup` is not an atomic transaction against a real sink.
- Late events after `ON_TIME` use **versioned upserts**; real sinks must enforce version checks or idempotency.
- If a key **appears for the first time after on-time yet before final**, the code emits `LATE_UPSERT` version 1. This is the **first emission for that key**, without requiring a prior on-time emission at the sink.
- `seen` deduplicates within `(key,window)` and lives only until cleanup; production may need a longer or globally namespaced dedup horizon.
- For extreme `EVENT_TIME` values near range limits, `Instant.plus(...)` can throw; real inputs need timestamp-range validation.
- Post-cleanup state does not support automatic historical edits; backfills require canonical sources and a separate snapshot/revision protocol.
- No sliding/session windows or join state appear here; those are analyzed in their own sections.

## 10. Sliding Windows, Session Windows, and Timer Cleanup

### 10.1. Sliding Windows: One Event Can Belong to Many Windows

Suppose a **10-minute** window slides every **2 minutes**. One event can contribute to **5 windows** (at interior positions). State grows significantly compared to tumbling.

With sliding windows:

- Compute the exact set of windows each event belongs to.
- Schedule timers/cleanups **per window**, or use an optimized pane/aggregation structure with equivalent semantics.
- If a late event hits 3 unfinalized windows and 2 finalized windows, enforce late policy **per window**, not one blanket decision.
- Verify that one event contributing to multiple windows is **by definition**, not duplicate counting within one window.

### 10.2. Session Windows: Window End Can Shift

With a 10-minute session gap:

~~~text
Event A at 10:00
Event B at 10:05
Event C at 10:20
~~~

You initially have a first session for A/B and a second for C, depending on inclusive/exclusive gap semantics.

Yet if a late event arrives at **10:13**, spacing from B is 8 minutes and to C is 7 minutes; it can **merge both sessions** into one.

Therefore, for session windows:

- `windowEnd` can shift when new events arrive.
- Old cleanup timers may need cancellation/replacement after sessions merge.
- Aggregates of two sessions merge under compatible operators.
- Previously emitted outputs may require **retraction** before publishing the merged session.

**Never lock a fixed cleanup timer to an initial end time** on sessions that can expand or merge.

### 10.3. Duplicate Timers and Post-Recovery Callbacks

Some frameworks re-register or restore timers with state after checkpoints. Design callbacks to be **idempotent by version/milestone**:

- If `ON_TIME` already emitted for version 1, do not re-emit it as a new delta.
- If `FINAL` committed, a duplicate callback must not delete newly initialized state belonging to a later epoch.
- If a cleanup timer fires after partition ownership migrated, the stale owner must be **fenced** or stripped of write authority.

Timers should carry the full key `(key,window,run/epoch)` or framework equivalent; never key solely by `key` and risk purging a newer window.

## 11. Window State Post-Final in Distributed Systems

### 11.1. Each Partition Has Independent Event-Time Progress

A source has 3 partitions:

~~~text
P0 watermark = 10:10
P1 watermark = 10:08
P2 watermark = 10:02  (lagging)
~~~

A multi-input operator's merged watermark is typically constrained by the **slowest partition**, per engine semantics. Using P0's `10:10` to purge all state risks dropping data from P2 still at `10:02`.

**Never take the highest partition watermark as merged progress** unless the engine explicitly guarantees it. Understand:

- Where watermarks originate and how they propagate.
- Whether idle partitions are detected and temporarily excluded from merging.
- When a partition resumes, how late policy treats old events.
- Whether cross-partition barriers or transactions must be awaited.

### 11.2. State Ownership and Rescaling

When scaling worker counts, a `(key,window)` can change owner. State migration must preserve:

1. Accumulators and published output versions.
2. Necessary dedup history.
3. `ON_TIME`/`FINAL` flags and cleanup timers.
4. Matching source offsets/checkpoints.
5. Fencing so stale workers cannot mutate state post-handoff.

Migrating `sum` while losing `finalized` or `outputVersion` causes the new owner to emit wrong snapshots or reopen locked windows.

### 11.3. Checkpoints Must Stay Consistent with Eviction

Risk scenario:

~~~text
10:07  Emit FINAL W0=150 to sink successfully
10:08  Delete W0 state from RAM
10:08  Crash before state/output checkpoint persists
Restart: restores old snapshot, replays events or timers
~~~

If the sink appended `FINAL` and the processor re-emits it, downstream double-counts. A sound design pairs **transactional sinks or idempotent upserts** with coordinated source-progress/state checkpoints. Without those guarantees, never treat `Map.remove()` as durably persisted cleanup.

## 12. How Do Batch, Micro-Batch, and Streaming Differ?

| Aspect | Finite batch | Micro-batch | Continuous streaming |
| --- | --- | --- | --- |
| **Input scope** | Closed snapshot/range | Offset/epoch slices | Unbounded stream |
| **Windows** | Recomputable over whole batch | State carried across batches | Long-lived keyed window state |
| **Completion** | When all input + reconciliation finishes | When micro-batch commits | By window/watermark and contract |
| **Late data** | Rerun/backfill batch | Later batch can update older window | Late updates/retractions |
| **Retention** | Released after job commits | Purged at safe watermark/checkpoint marks | TTL/timers/state backend |
| **Recovery** | Restart/rerun job | Replay micro-batch and state | Checkpoints + source replay |
| **Backpressure** | Chunk size, I/O, staging quotas | Batch size/frequency | Bounded queues and state budgets |

### 12.1. Does a One-Shot Batch Need Allowed Lateness?

If a batch reads **an immutable snapshot containing all data for the period**, it needs no late-event waiting within that run; it produces the final report and frees state after commit.

However, if the source can supply additional historical data in future batches, the business still needs a **backfill/revision mechanism**. Never confuse "processed all files in snapshot" with "no historical data will ever arrive later."

### 12.2. Micro-Batch: Keeping State Across Runs

Suppose W0 has events in micro-batch #10, `ON_TIME` in #11, and a late update in #12. Deleting window state after #11 because "batch #11 finished" leaves #12 unable to update the total.

Micro-batches need:

- A state backend persisting across runs.
- Offset/epoch checkpoints aligned with state.
- Watermarks, lateness, and retention scoped **to the whole stream**, not a single micro-batch's age.
- Sink upserts/transactions so batch retries never duplicate snapshots/deltas.

### 12.3. Streaming: Cleanup Is Required to Run Indefinitely

On unbounded streams, old windows pile up without cleanup. State lifecycle is therefore **part of the algorithm**, not just a memory-tuning trick.

Yet shrinking lateness from 2 minutes to 10 seconds to save memory changes the accepted event set. That is an **output contract change**, not merely a GC tweak.

## 13. Choosing Allowed Lateness and Retention from Operational Data

### 13.1. Measuring Event-Time Delay

A useful metric:

\[
deliveryLag = processingReceivedAt - eventTime
\]

This quantity **is not always non-negative** if producer clocks skew or `eventTime` holds future values; verify clock sync and semantics before trusting it.

Rather than guessing "2 minutes feels fine," analyze:

- p50/p90/p99/p99.9 lag distributions and tail behavior per source.
- Outage durations, restart/replays, and periodic backfills.
- Slow/idle partitions, watermark policies, and skew.
- Business impact of classifying an event `TOO_LATE`.
- Key/window counts, state footprint, checkpoints, and report latency SLOs.

### 13.2. Trade-Offs

| Decision | Benefit | Cost |
| --- | --- | --- |
| **Small L** | Fast finalization, smaller state | More late rejections / recomputations |
| **Large L** | Captures more late events | Larger state, slower finalization, more revisions |
| **H=0** | Early post-final deletion | Less ability to query/debug live processor state |
| **Large H** | Time for reconciliation/troubleshooting | Higher live set / checkpoints / storage |
| **Side-output + backfill** | Bounds online state while retaining repair path | More complex ops and versioning |
| **Longer dedup than window** | Prevents replay double-counting over longer horizons | Extra state requiring governed retention |

You cannot optimize purely for RAM. Define **acceptable error bounds**, target finalization time, operational costs, and data-quality evidence.

### 13.3. Layered Retention Tiers

A production policy might combine:

~~~text
window D              = 5 minutes
allowed lateness L    = 2 event-time minutes
post-final hold H     = 1 event-time minute
dedup horizon         = 24 hours or per source replay policy
quarantine retention  = 30 days per data governance
report retention      = 1 year per business regulation
~~~

Values beyond D/L/H here are **illustrative examples**, not defaults. Each tier needs an owner, measurement basis, and expiration behavior.

## 14. Testing Boundary Milestones

### 14.1. Time Semantics Test Table

| Scenario | Expectation under lesson contract |
| --- | --- |
| Event at `10:04:59.999` | Belongs to W0 `[10:00,10:05)` |
| Event at `10:05:00.000` | Belongs to W1 `[10:05,10:10)` |
| `W=10:04:59.999` | W0 has not emitted on-time |
| `W=10:05:00.000` | W0 emits `ON_TIME` for keys with state |
| W0 event arrives at `W=10:06:59.999` | Still eligible for update/revision |
| W0 event arrives at `W=10:07:00.000` | `TOO_LATE`, does not alter W0 |
| `W=10:07:00.000` | W0 emits `FINAL`, state retained for `H` |
| `W=10:07:59.999` | W0 not yet eligible for cleanup |
| `W=10:08:00.000` | W0 eligible for cleanup |
| W0 event arrives after cleanup | Does not open new state; late policy applies |
| Watermark jumps from 10:04 to 10:09 | Processes required milestones, commits output before cleanup |
| Watermark drops from 10:07 to 10:06 | Rejected in simulation or per engine; never un-finalizes |
| Sink fails emitting `FINAL` | Never mark job/window successful and delete unrecoverable state |
| Crash between emit and checkpoint | Safe replay via idempotent sink / state recovery |
| New key gets W0 event post-on-time, pre-final | `LATE_UPSERT` emits versioned key snapshot |
| Duplicate inside open stateful window | Does not increment count/sum |
| Same-ID conflict inside window | Flags conflict, never overwrites silently |
| Replay past dedup TTL while events still accepted | Requires another dedup guard or contract update |
| Event hits sliding windows at varied phases | Handles lateness per window |
| Session late event bridges two sessions | Merges and retracts; never cleans up by stale timer |
| Partition watermark stalls | Monitors state growth and backpressure/idle policy |

### 14.2. Invariants to Reconcile

For each valid keyed window:

\[
aggregate_{k,w}=
\sum_{\substack{e\in accepted\\key(e)=k\\window(e)=w}}
amount(e)
\]

and:

\[
N_{\mathrm{input}}=
N_{\mathrm{accepted}}+
N_{\mathrm{duplicate}}+
N_{\mathrm{conflict}}+
N_{\mathrm{tooLate}}+
N_{\mathrm{invalid}}
\]

After cleanup, **reconcile against persisted `FINAL`/snapshot outputs** or canonical sources—not solely against live working state (which was intentionally purged).

### 14.3. Property Testing

For stronger assurance:

1. Generate an event set with deterministic event IDs and event times.
2. Compute an **oracle** sum per window over the contract-accepted subset.
3. Permute arrival order within watermark/lateness limits.
4. Inject duplicates and conflicts; verify valid state stays unchanged.
5. Advance watermarks across boundaries, including large jumps.
6. Compare `FINAL` by `(key,window)` and version against the oracle.
7. Verify old state never resurrects after cleanup.
8. Inject crashes right before/after emitting `FINAL` or cleanup; verify recovery.

**Never verify only a single grand total.** Two windows can have offsetting errors. Compare by **key + window + version**, plus error counts and input scopes.

## 15. Monitoring and Alerting State Lifecycle

| Metric | Meaning |
| --- | --- |
| `active_keyed_windows` | Count of `(key,window)` holding state |
| `state_bytes`, `state_backend_disk_bytes` | RAM/disk state footprint |
| `dedup_entries`, `dedup_state_bytes` | Replay-protection footprint |
| `open_windows`, `final_retained_windows` | Separates mutable state from `H`-retained state |
| `watermark_lag`, `idle_partitions` | Why cleanup isn't advancing |
| `on_time_emissions`, `late_upserts`, `final_emissions` | Emission and revision counts |
| `too_late_count`, `late_event_age_p95` | Overdue data metrics |
| `cleanup_due_count`, `cleanup_completed_count` | Whether physical cleanup lags |
| `cleanup_delay_seconds` | Delay from eligibility to actual purge |
| `checkpoint_age`, `checkpoint_duration` | Whether state persists and recovers in time |
| `sink_revision_conflicts`, `publish_failures` | Risk of bad/unsynced outputs |
| `consumer_lag`, `backpressure_events`, `queue_depth` | Ingress pressure vs. processing capacity |
| `memory_budget_exceeded_count` | State budget breaches |
| `reconciliation_mismatch_count` | Final aggregates diverging from source/oracle |

### 15.1. Alert on the Right Root Cause

Rising `active_keyed_windows` can mean:

- **More valid keys:** organic business growth.
- **Stalled watermark:** cleanup timers aren't firing.
- **Increased L/H:** longer retention policy.
- **Broken cleanup:** eligible state isn't getting purged.
- **Oversized dedup/reference state:** not an accumulator problem.

Each cause calls for a different fix. Never add a processing-time cron job deleting old state without proving finalization conditions hold.

### 15.2. Post-Finalization Data Quality

If `too_late_count` spikes after changing watermark policy, inspect:

- Source lag or replays.
- Watermarks advancing too fast due to idle-partition config.
- Wrong timezone or epoch units on event timestamps.
- A historical backfill source lacking a dedicated pipeline path.

`TOO_LATE` events can signal **pipeline or upstream issues**, not merely "bad data" from producers.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "At 10:05 wall clock, the 10:00–10:05 event-time window is complete." | Must check watermarks and source contracts. |
| "Window end is when state can immediately be deleted." | May need allowed lateness and retention/commit confirmation. |
| "`ON_TIME` is immutable." | Late updates/revisions can precede finalization. |
| "`FINAL` proves absolutely no old events remain." | `FINAL` is policy-based; out-of-horizon arrivals still occur. |
| "Allowed lateness and TTL are one setting." | Lateness governs edit eligibility; TTL governs state retention/eviction. |
| "Retaining state after final means late events still add." | Not under this contract; retained state may be query/debug-only. |
| "Physical deletion happens the instant TTL expires." | Backends often clean up lazily or during compaction. |
| "Saving RAM by evicting sooner is a pure optimization." | It alters completeness and output semantics. |
| "After cleanup, just create a new accumulator on old events." | Corrupts finalized reports; apply late policies instead. |
| "Dedup state always expires with the window." | True only if replay horizon and contract permit. |
| "Sink retains reports 1 year so processor must retain state 1 year." | They are separate retention tiers managed independently. |
| "Watermarks equal global broker offsets." | Watermarks measure event time; offsets measure log positions. |
| "Pick the highest watermark among three partitions to clean up faster." | Risks purging state before slow partitions deliver events. |
| "A sliding event belongs to one window." | It spans multiple windows and updates each state. |
| "Session cleanup timers never move." | Late events can extend or merge sessions. |
| "Write `FINAL` and drop RAM equals exactly-once." | Must coordinate sink idempotency/transactions and checkpoints/offsets. |
| "One right grand total proves all windows right." | Offsetting errors can hide across windows; reconcile by `(key,window)`. |

## 17. Self-Check

### Questions

1. Distinguish window end, watermark, allowed lateness, finalization, TTL, and cleanup.
2. For W0 `[10:00,10:05)`, `L=2 minutes`, `H=1 minute`, write the exact `ON_TIME`, `FINAL`, and `CLEANUP` milestones.
3. At watermark **10:06:59.999**, is a newly arrived W0 event added? What about at watermark **10:07:00**?
4. Why doesn't the watermark reaching window end prove all events arrived?
5. Does `state.ttl = 5 minutes` from first update always fit a 5-minute window with 2-minute allowed lateness?
6. W0 emitted `ON_TIME` at 130, then receives a valid +20. What should the updated snapshot be? Can downstream add 130 and 150?
7. W0 reached `FINAL` and cleaned up. Replayed `E-01` arrives with event time 10:01. What must happen to avoid wrong totals?
8. Why might you delete window accumulators yet retain dedup history or sink reports longer?
9. Why can one late event hit multiple sliding windows in different finalization states?
10. A session has event A at 10:05 and C at 10:20; late event B arrives at 10:13. With a 10-minute session gap, what is the risk?
11. If `P0=10:10`, `P1=10:08`, `P2=10:02`, can you use 10:10 to delete all window state?
12. If state emitted `FINAL` and crashed before checkpointing, what can happen on replay? What prevents duplicate effects?
13. Why is \(K\times\lceil(D+L+H)/D\rceil\times B\) not a hard memory bound in all cases?
14. In the 9-delivery example, how many accepted, duplicate, conflict, too-late events, and what are the final totals of the 3 keyed windows?
15. Why doesn't `activeWindowStates=0` post-cleanup mean published report results were deleted?
16. If the business wants absolute accuracy alongside fast closure without holding every window in RAM forever, what options exist?
17. A source emits epoch seconds while the parser reads milliseconds. How does that break the window lifecycle?
18. When changing `allowedLateness` from 2 minutes to 10 seconds, is that a resource optimization or an output contract change?

### Suggested Answers

1. `end` is the window edge; watermark is event-time progress; lateness sets edit duration; final is logical closure; TTL/retention governs keeping state; cleanup is physical reclamation.
2. **ON_TIME 10:05, FINAL 10:07, CLEANUP 10:08** by watermark.
3. **Yes** while `W < 10:07` for valid events; **no** at exact `W = 10:07` under this boundary contract.
4. Sources can lag, networks fail, replays/backfills happen, and watermarks provide policy progress rather than mathematical proof no old events exist.
5. **No.** TTL from first update can expire before finalization, losing state still needed for edits.
6. **150**; 130 and 150 are **two snapshots of one key**, requiring versioned upsert rather than summing to 280.
7. Never reopen the accumulator. Apply `TOO_LATE`/side-output/backfill per policy, keeping suitable dedup/lineage if historical edits are allowed.
8. IDs may still replay and reports have independent storage/query/audit lifetimes outside online accumulators.
9. One event spans multiple sliding windows, each having its own end/final milestones requiring per-window lateness handling.
10. Late B can **bridge two sessions**; must merge state, adjust outputs, and cancel/update stale cleanup timers.
11. **Not automatically.** Follow merged-watermark/idle policies of your engine; the slow partition can still hold older events.
12. Replay may re-emit `FINAL` or double-apply deltas. Needs state/offset checkpoints and transactional/idempotent/versioned-upsert sinks.
13. Because it ignores dedup, joins, backend/GC overhead, sliding/sessions, stalled watermarks, future timestamps, partition skew, and checkpoint copies.
14. **5 accepted, 1 duplicate, 1 conflict, 2 too-late**; FINAL `W0/A=150`, `W0/B=50`, `W1/A=40`, total **240**.
15. The processor freed **working state**, whereas sink/report storage has its own lifecycle retaining published `FINAL` results.
16. Side outputs + canonical backfills, versioned result storage, out-of-RAM state backends, and documented correction policies.
17. Events land in windows decades off, wrecking timers, late policies, and cleanup; validate units before window assignment.
18. **Both**, but fundamentally it **changes the semantics of the accepted event set**, requiring business sign-off and late-rejection monitoring.

## Takeaway

- **Window end, on-time, final, and cleanup are distinct milestones.** A window can emit results yet still require state for late updates.
- **Allowed lateness governs how long results can still change**; post-final retention governs holding state longer **without extending late-event acceptance**.
- **Cleanup is both a logical decision and a physical action**; backends may collect lazily, yet closed windows must never reopen merely because state was purged.
- **Dedup, joins, accumulators, and sink results have distinct lifecycles**; never apply one TTL across all when replay/correction horizons differ.
- **Stalled watermarks, slow partitions, and sliding/session windows** can push state well above simple estimates; enforce memory budgets, backpressure, checkpoints, and monitoring.
- **Higher-version snapshots replace older snapshots** when emitting revisions or finals. Retries and corrections require idempotency rather than summing multiple emissions of one window.
- Across **batch, micro-batch, streaming, and distributed processing**, never emit `FINAL` or purge state until **contracted completeness, state/checkpoints, and sink durability** are handled consistently.

In **DATA_PROCESSING**, setting post-window state retention limits is part of **the data-correctness contract**, not merely a RAM knob. Specify **until when events are accepted, when result edits stop, when state can be deleted, and how to recover arrivals past that point** before building pipelines for normalization, filtering, transformation, joining, grouping, and aggregation.
