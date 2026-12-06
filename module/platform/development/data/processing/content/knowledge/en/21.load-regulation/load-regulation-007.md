# Trade-Offs Between Waiting, Dropping, Coalescing, and Buffering Data

> **Chapter:** Load Regulation  
> **Module:** DATA_PROCESSING — Designing data processing pipelines through normalization, filtering, transformation, grouping, joining, and aggregation with Java Collections and the Stream API; distinguishing batch, streaming, and distributed processing while managing state, time windows, errors, and result verification.

A pipeline receives 12,000 events per second from a source, while the reference-data join and database write stage sustains only 9,000 events per second. Initially, everything works: queues absorb a brief load surge. Minutes later, queues swell, memory climbs, GC slows down, latency breaches SLAs, and watermark progress stalls. Accepting unboundedly risks running out of RAM or disk. Dropping events for speed can lose transactions from reports. Coalescing events can alter their order and meaning.

For load regulation, engineers must decide **what to do when arrival rates exceed processing capacity or resources approach limits**. Four common strategy families are:

1. **Wait / apply backpressure:** stop accepting more immediately and ask upstream to slow down.
2. **Drop / shed load:** proactively discard excess work under permitted rules.
3. **Coalesce:** merge multiple updates into one representative result when semantics allow.
4. **Buffer / spill:** hold pending data in RAM, on disk, or in a durable queue.

No single default strategy fits all data types. **Payment events**, **temperature readings**, **latest display statuses**, and **debug logs** carry different constraints on data loss, ordering, timing, and replayability. This lesson's goal is not merely keeping the program from crashing, but choosing a policy that preserves business invariants within measurable, verifiable resource limits.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish intake rate, serving capacity, backlog, queuing latency, backpressure, drops, and actual data loss.
2. Analyze pros and cons of **wait**, **drop**, **coalesce**, and **spill/buffer** across correctness, latency, throughput, RAM/disk, and recovery.
3. Select tailored policies for zero-loss events, replaceable state updates, aggregatable measurements, and samplable logs.
4. Implement Java 17 examples using `ArrayDeque`, `LinkedHashMap`, `BufferedWriter`/`BufferedReader`, and temporary files to demonstrate all four choices and reconciliation invariants.
5. Use `BlockingQueue`, timed `offer`, `Semaphore`, `ExecutorService`, and ownership boundaries for proper backpressure.
6. Recognize when **coalescing breaks** event sourcing, monetary sums, min/max, update ordering, revisions, and event-time windows.
7. Design bounded buffering, replay ordering, quotas, backoff, checkpoints, retries, idempotency, and safe cleanup.
8. Verify bursts, slow consumers, poison events, shutdowns, restarts, multiple partitions, key skew, and overflows using metrics and targeted tests.

## 2. Problem Definition: A Queue Cannot Absorb Mismatches Forever

Let:

- `λ` (*lambda*): average **arrival rate**, in records/second.
- `μ` (*mu*): stage **completion processing rate**, in the same unit.
- `B(t)`: pending records at time `t` within the same measurement scope.
- `C`: slots or bytes the buffer is permitted to occupy.
- `L_q`: time a record spends waiting in the queue, excluding processing time itself.
- `S`: average serialized record size; real sizes follow a distribution rather than a constant.

If over an interval the system admits at rate `λ` and processes at `μ` with `λ > μ`, backlog grows roughly as:

\[
\Delta B \approx (\lambda-\mu)\,\Delta t,
\]

**only when** units, rates, and source/worker assumptions remain fairly steady. For example, 12,000 arriving and 9,000 leaving per second adds ~3,000 pending records/second; after 60 seconds, ~180,000 records await processing without bounds or another regulation mechanism.

Do not conclude from this that 180,000 Java objects sit on the heap: data could reside at the broker, network buffers, disk, or be aggregated/filtered in a stage. Still, *unfinished work* does not vanish on its own.

### Is Adding More Workers the Answer?

Adding workers helps only if the real bottleneck is parallelizable. If the DB handles only 9,000 writes/second, jumping from 8 to 80 tasks may just raise contention, waiting connections, and retries. A *hot-key* partition or global lock can likewise prevent additional workers from raising `μ`.

Measure each stage separately: intake rate, **committed** rate, CPU, DB connections, wait times, queue depth, and retries. Never treat `tasksSubmittedPerSecond` as real capacity: “submitted to executor” does not mean “processed”.

### Short Bursts Differ From Sustained Overload

Queues work when load spikes briefly and quickly subsides. For example, 20,000 records/second for 2 seconds followed by 1,000 records/second can be handled by a finite buffer if downstream can catch up. With sustained `λ > μ`, **no finite buffer suffices**; eventually you must block the source, shed load, add real capacity, or reject/drop per policy.

## 3. Four Strategies and What Each Actually Preserves

| Strategy | Behavior When Full | Benefits | Costs / Risks | Fitting Data Types |
|---|---|---|---|---|
| **Wait (backpressure)** | Producer stops/waits until space frees | Never drops input unilaterally; bounds held tasks | Producer latency rises; timeouts or upstream stalls | Payments/audit needing full processing, pausable/replayable sources |
| **Drop (shedding)** | Rejects/discards per policy | Protects RAM, lowers latency for kept items | Information loss; sample bias and skewed figures | Debug logs, samplable telemetry, low-priority requests |
| **Coalesce** | Replaces multiple updates with one representative per key | Cuts waiting records; retains “latest state” | Loses intermediates, reverses update semantics, breaks order/versions | Current-value snapshots, accumulators with valid merge ops |
| **Buffer / spill** | Moves pending data to another waiting area | Absorbs bursts, decouples producer–consumer speeds | Costs RAM/disk/network; complex backlog, cleanup, crash recovery | Batch spills, durable queues, replayable event logs |

**Every strategy needs a concrete contract.** “Drop” might mean drop newest, drop oldest, priority shedding, or sampling. “Coalesce” might mean keep latest update, sum deltas, take min/max, or aggregate per window; those operations **are not equivalent**. Buffering in RAM provides none of the recovery guarantees of a replicated, durably acknowledged queue.

### Policy Selection Flow

```mermaid
flowchart TD
    A["Downstream slow / queue near limit"] --> B{"Is data loss permitted?"}
    B -->|No| C{"Can source pause/replay?"}
    C -->|Yes| D["Wait + bounded backlog + checkpoint"]
    C -->|No| E["Durable queue/spill with quota + alerts"]
    B -->|Conditionally| F{"Can updates safely replace/merge?"}
    F -->|Yes| G["Coalesce by key/version/window"]
    F -->|No| H["Drop by policy/priority/sampling"]
    D --> I["Measure latency and handle timeouts"]
    E --> J["Monitor disk/quota/recovery"]
    G --> K["Reconcile original vs. suppressed updates"]
    H --> L["Record drop reasons and lost volume"]
```

If data **must not be lost**, the producer **cannot pause**, and **durable storage lacks capacity**, the constraints conflict. The system must **signal overload or reject at a clear boundary**, rather than promising safe receipt and dropping silently.

## 4. Waiting: Backpressure Protects Completeness at the Cost of Latency

Backpressure signals the work producer that downstream is not ready. Signals include:

- `BlockingQueue.put` waiting until space opens.
- `offer(item, timeout, unit)` waiting boundedly and returning `false` on expiry.
- `Semaphore` bounding in-flight requests.
- Broker partition `pause`/`resume`, or demand control in reactive streams.
- Limiting batch chunks loaded before older chunks commit.

With a queue of capacity `C`, backpressure bounds **queued elements**, yet does not automatically bound total thread-pool tasks, socket-waiting requests, or completed results awaiting sink writes. Account for **all outstanding work** across the architecture.

### Java 17 With a Bounded Queue

```java
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.BlockingQueue;
import java.util.concurrent.TimeUnit;

BlockingQueue<Event> queue = new ArrayBlockingQueue<>(200);

// Wait up to 100 ms for a slot.
boolean accepted = queue.offer(event, 100, TimeUnit.MILLISECONDS);

if (!accepted) {
    // Does not mean "processed" or "validly dropped".
    // Reject upstream / retry / route to durable spill.
    recordOverload(event);
}
```

This is a **contextual snippet**: `Event`, `event`, and `recordOverload` are application-defined. When `offer` returns `false`, report upstream that the event **was not accepted into the committed boundary**, or record a tracked policy decision. Never return success and drop the record.

### `put` Can Block Forever: Lifecycle Required

A producer calling `queue.put(event)` can block indefinitely if the consumer dies. In Java 17, `put` supports interruption, yet the system must manage:

1. Timeout/deadline and cancellation policies.
2. Not holding broad locks while waiting on queues, avoiding producer–consumer deadlocks.
3. Not spawning unbounded producer threads just to “wait”.
4. Stopping new admissions on shutdown; draining/ACKing admitted items.
5. With replayable brokers, never committing offsets past unprocessed or non-durably stored records.

**Backpressure does not raise throughput.** It mainly throttles work generation to match `μ`, trading off higher submission latency and upstream rejections.

## 5. Dropping: Which Records Drop and What Audit Trail Must Remain?

Dropping should occur only when **semantics permit** and operators can see what was lost. Policies vary:

| Policy | Rule | Pros | Risks |
|---|---|---|---|
| **Drop newest** | When full, reject incoming record | Preserves queued items and source order | New data may matter more than old data |
| **Drop oldest** | Evict oldest item for newest | Good for UIs needing fairly fresh state | Loses history/queued events, breaks offset order |
| **Priority shedding** | Discard low-priority work | Protects critical operations | Starvation risk, hard to tune fair priorities |
| **Sampling** | Keep a subset by ratio/algorithm | Cuts analytics/telemetry volume | Introduces error/bias, requires denominator tracking |
| **Drop expired** | Discard items past useful deadline | Avoids wasting work on stale tasks | Deadlines must be contractual, never arbitrary for money |
| **Dead-letter / quarantine** | Route invalid/unprocessed items elsewhere | Preserves evidence | This is **rerouting**, not dropping; await storage ACK |

Never label a dropped event `SUCCESS` just to make counters match. Record `REJECTED_OVERLOAD` or `DROPPED_BY_POLICY` with reason, source position, policy version, timestamp, and counts.

### Do Not Drop Transactional Events Like Display Readings

If a payment system receives `+100`, `-40`, and `+10`, dropping `-40` under load corrupts the balance. Drop-oldest is especially dangerous when events depend on prior events.

For telemetry too, distinguish:

- **Point-in-time samples**: samplable by policy with published error/coverage bounds.
- **Total incident counts**: dropping messages makes counts under-report.
- **Compliance audit trails**: never drop unilaterally when full retention is required.

A system can reduce **granularity** while preserving **summary metrics** if merges are designed right. That is coalescing/aggregation, **not** randomly throwing away records.

### When May a Dropped Record Be ACKed?

In replayable pipelines, if dropping is an **authorized terminal decision** and mandatory evidence/metrics/quarantine records are durably written, the checkpoint may advance. Under zero-loss policies, never ACK past unprocessed records just because the queue is full.

If an offset commits before the drop decision is durable, a crash can erase the event from both sink and audit. Source–state–sink semantics must be designed explicitly rather than patched with an in-RAM counter.

## 6. Coalescing: “Fewer Records” Does Not Guarantee “Same Result”

Coalescing replaces multiple updates with one representative record. However, **you must specify what kind of coalescing**, not assume all same-`key` records merge safely.

### 6.1. Keeping Latest State (*Latest-State Wins*)

Suppose a device emits full current snapshots:

```text
device-7 / revision 10 / temperature=23
device-7 / revision 11 / temperature=24
device-7 / revision 12 / temperature=22
```

If the consumer needs only **current temperature at the latest revision**, all three can collapse into `revision 12, temperature 22`. However, never pick the winner by **task completion order** or “last arrival” when out-of-order/replay happens. Use reliable revisions, source sequences, or `eventTime` with a contracted tie-breaker.

Latest-state output **does not preserve** fluctuation history. It cannot answer “10-minute average temperature”, “how long above 25°C”, or “how many on/off cycles” unless that metadata is explicitly tracked.

### 6.2. Accumulating Independent Deltas Conditionally

If multiple records are independent additive contributions toward a **final total**, a `(sum,count)` accumulator can merge them:

```text
HCM / window [10:00,10:05):
  +100
  +50
  -20 (valid correction)
  → sum=130, count/delta semantics must be defined
```

Check that:

- Currencies, units, and scales match.
- Event-ID deduplication prevents retries from adding deltas twice.
- You distinguish **deltas** from **replacement values**. Never add `newValue=120` as a `+120` delta if 100 was already recorded.
- If consumers need individual transaction lines or audits, storing only sums is insufficient.
- With `double`, addition order alters rounding error; use `BigDecimal` with consistent rules for money.

### 6.3. Min, Max, and Last Differ

| Merge Op | What Is Preserved? | What Is Lost or Required? |
|---|---|---|
| Latest by revision | Final snapshot | Loses intermediates; needs reliable version/tie-break |
| Sum of deltas | Total contribution | Needs dedup, currency match, correction support |
| Count | Valid event count | Must ensure “each event contributes once” |
| Min/max | Lower/upper bound | Loses timestamps/sequences unless metadata kept |
| Average | `(sum,count)` | Cannot simply average sub-averages with different weights |
| Set union | Unique value set | Needs identity, retention, and set-size bounds |
| Last arrival | Last item received | Unstable under retries/reordering; use only if policy permits |

**Never call coalescing lossless just because a sum matches.** A merge can preserve one query (e.g., sum) while losing full source traceability.

### Coalescing by Key, Window, and Version

If the pipeline aggregates by `(tenantId, region, windowStart)`, never coalesce by `region` alone. Different tenants or windows need separate state. With event-time windows, late events can arrive after window emission; configure allowed lateness, upserts/retractions, and TTLs.

When conflicting revisions occur, resolve them before summing or store prior contributions to subtract. A simple `Map.merge` summing money cannot decide which version is valid.

## 7. Buffering / Spilling: Shifting Wait Cost to Memory, Disk, or Queues

A finite buffer absorbs bursts, yet always forces answers to:

1. **Where does it live?** Heap, local disk, shared disk, durable broker, or state store?
2. **How is capacity bounded?** Record count, bytes, file count, user/tenant quotas?
3. **How long is it kept?** Deadlines, TTLs, window retention, legal policies?
4. **What happens when full?** Fall back to waiting, return errors, shed per policy, or spill to a backup tier?
5. **How does it recover after a crash?** Were buffered items fsynced/replicated/checkpointed?
6. **What is the replay order?** Preserve per-partition/sequence FIFO so new items don't jump ahead of spilled backlog?
7. **Who owns temporary data?** One run, one attempt, or a shared system?
8. **When may it be deleted?** Only after output effects commit and progress is confirmed.

### 7.1. RAM Buffers

`ArrayDeque`, `ArrayBlockingQueue`, or temporary collectors are simple and fast yet lost on process death. Heap buffers need strict caps accounting for large payloads, object overhead, in-flight tasks, response callbacks, deserialization, and GC.

**A 1,000-slot queue bounds slot count only**, not RAM at `1,000 × average event size` if payloads reach multiple MB or copies exist in other stages.

### 7.2. Local Disk Spill

When RAM is tight, stages can write *spill files* to disk — useful for external sorts, hash joins, batch shuffles, or staging slow sinks. Trade-offs:

- Adds I/O, serialization/deserialization, and latency.
- Can exhaust disk space/inodes or open file descriptors.
- Needs run/attempt-scoped filenames so concurrent jobs never overwrite each other.
- Needs checksums/record framing and handling partial writes.
- Needs cleanup on success/failure/cancel, plus orphan reapers or recovery after crashes.
- Sensitive data in scratch files must be protected.

**Local temporary files are not durable queues by default.** Calling `BufferedWriter.close()` does not provide recovery policies, atomic commits, replication, or crash survival. If sources cannot replay and data is zero-loss, use proper storage/transaction protocols before ACKing upstream.

### 7.3. Durable Queues / Logs

A broker with retention, replication, and consumer offsets cleanly decouples producers from consumers and supports replay. However, it only moves backlog elsewhere without raising downstream throughput. Manage lag, disk quotas, retention, message age, dead-letters, and expired checkpoint offsets.

**End-to-end backpressure does not end at one queue.** When a broker fills or retention nears expiry on unread records, producers and operators still need explicit handling.

## 8. Java 17 Example: One Burst, Four Different Outcomes

This example simulates a source emitting **seven device state snapshots** with arrival-order sequence numbers:

```text
sequence   key       state
0          device-A  ON
1          device-B  LOW
2          device-A  OFF
3          device-B  HOT
4          device-C  READY
5          device-A  STANDBY
6          device-D  DOWN
```

The RAM buffer has `capacity=2`, assuming **no concurrent consumer** during the burst arrival phase. Four policies are simulated:

- **WAIT:** when full, the producer lets the consumer free a slot before admitting the next item. For deterministic reproducibility without thread scheduling, the code **simulates** waiting by draining one queue element when full; it does not measure real blocking time.
- **DROP_NEWEST:** keeps the first two records; records arriving while full are dropped.
- **COALESCE_LATEST:** holds at most two **device keys**, replacing older snapshots with newer revisions/sequences for the same key. New keys are dropped when full. Output holds only the latest state **among retained items** and does not preserve full update order.
- **SPILL_TO_DISK:** keeps the first two in RAM, writes the rest to a temporary file, then reads them back. In this **ingest-entire-burst-before-draining** simulation, disk items follow the two RAM items in source order.

The program self-verifies count and state invariants. Save as `LoadRegulationTradeoffsDemo.java`; requires Java 17+:

```java
import java.io.BufferedReader;
import java.io.BufferedWriter;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayDeque;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;

public class LoadRegulationTradeoffsDemo {
    record Event(long sequence, String key, String state) {
        Event {
            Objects.requireNonNull(key, "key");
            Objects.requireNonNull(state, "state");
            if (sequence < 0 ||
                    !key.matches("[A-Za-z0-9_-]{1,30}") ||
                    !state.matches("[A-Za-z0-9_-]{1,30}")) {
                throw new IllegalArgumentException("Bad event");
            }
        }
    }

    record Outcome(
        String policy,
        List<Event> emitted,
        int dropped,
        int superseded,
        int waitSignals,
        int spilled
    ) {
        Outcome {
            emitted = List.copyOf(emitted);
        }

        int accounted() {
            return emitted.size() + dropped + superseded;
        }
    }

    static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    static Outcome waitWithBackpressure(
        List<Event> input, int capacity
    ) {
        ArrayDeque<Event> queue = new ArrayDeque<>();
        List<Event> emitted = new ArrayList<>();
        int waits = 0;

        for (Event event : input) {
            if (queue.size() == capacity) {
                // Simulates consumer taking 1 item to free a slot:
                // producer would WAIT in a real system.
                emitted.add(queue.removeFirst());
                waits++;
            }
            queue.addLast(event);
        }
        while (!queue.isEmpty()) {
            emitted.add(queue.removeFirst());
        }
        return new Outcome(
            "WAIT", emitted, 0, 0, waits, 0);
    }

    static Outcome dropNewest(
        List<Event> input, int capacity
    ) {
        ArrayDeque<Event> queue = new ArrayDeque<>();
        int dropped = 0;
        for (Event event : input) {
            if (queue.size() >= capacity) {
                dropped++;
            } else {
                queue.addLast(event);
            }
        }
        return new Outcome(
            "DROP_NEWEST", new ArrayList<>(queue),
            dropped, 0, 0, 0);
    }

    static Outcome coalesceLatest(
        List<Event> input, int capacity
    ) {
        // LinkedHashMap keeps first-seen KEY order,
        // NOT full source update order.
        Map<String, Event> latest = new LinkedHashMap<>();
        int dropped = 0;
        int superseded = 0;

        for (Event event : input) {
            Event previous = latest.get(event.key());

            if (previous != null) {
                if (event.sequence() > previous.sequence()) {
                    latest.put(event.key(), event);
                    superseded++;
                } else {
                    dropped++; // Stale item, does not replace newer.
                }
            } else if (latest.size() < capacity) {
                latest.put(event.key(), event);
            } else {
                dropped++; // New key has no remaining slot.
            }
        }

        return new Outcome(
            "COALESCE_LATEST", new ArrayList<>(latest.values()),
            dropped, superseded, 0, 0);
    }

    static String serialize(Event event) {
        // Key/state validated not to contain tabs or newlines.
        return event.sequence() + "\t"
            + event.key() + "\t" + event.state();
    }

    static Event parseSpillLine(String line) throws IOException {
        String[] fields = line.split("\\t", -1);
        if (fields.length != 3) {
            throw new IOException("Corrupt spill record");
        }

        try {
            return new Event(
                Long.parseLong(fields[0]),
                fields[1],
                fields[2]
            );
        } catch (RuntimeException invalid) {
            throw new IOException("Invalid spill record", invalid);
        }
    }

    static Outcome spillToDisk(
        List<Event> input, int capacity
    ) throws IOException {
        ArrayDeque<Event> memory = new ArrayDeque<>();
        List<Event> emitted = new ArrayList<>();
        int spilled = 0;

        // Resource belongs exclusively to this invocation.
        Path spill = Files.createTempFile(
            "load-regulation-", ".tsv");

        try {
            // Do not drain while receiving burst:
            // items beyond capacity spill to disk.
            try (BufferedWriter writer = Files.newBufferedWriter(
                    spill, StandardCharsets.UTF_8)) {
                for (Event event : input) {
                    if (memory.size() < capacity) {
                        memory.addLast(event);
                    } else {
                        writer.write(serialize(event));
                        writer.newLine();
                        spilled++;
                    }
                }
            }

            while (!memory.isEmpty()) {
                emitted.add(memory.removeFirst());
            }

            try (BufferedReader reader = Files.newBufferedReader(
                    spill, StandardCharsets.UTF_8)) {
                String line;
                while ((line = reader.readLine()) != null) {
                    emitted.add(parseSpillLine(line));
                }
            }

            return new Outcome(
                "SPILL_TO_DISK", emitted, 0, 0, 0, spilled);
        } finally {
            // Demo: clean up closed temp file.
            // Production needs quotas, durable commit/recovery,
            // and handling when cleanup itself fails.
            Files.deleteIfExists(spill);
        }
    }

    static void print(Outcome outcome) {
        System.out.println(
            outcome.policy() + ": emitted="
            + outcome.emitted().size()
            + ", dropped=" + outcome.dropped()
            + ", superseded=" + outcome.superseded()
            + ", waits=" + outcome.waitSignals()
            + ", spilled=" + outcome.spilled());
    }

    public static void main(String[] args) throws IOException {
        List<Event> input = List.of(
            new Event(0, "device-A", "ON"),
            new Event(1, "device-B", "LOW"),
            new Event(2, "device-A", "OFF"),
            new Event(3, "device-B", "HOT"),
            new Event(4, "device-C", "READY"),
            new Event(5, "device-A", "STANDBY"),
            new Event(6, "device-D", "DOWN")
        );
        int capacity = 2;

        Outcome wait = waitWithBackpressure(input, capacity);
        Outcome drop = dropNewest(input, capacity);
        Outcome latest = coalesceLatest(input, capacity);
        Outcome spill = spillToDisk(input, capacity);

        check(wait.emitted().equals(input),
            "WAIT must preserve all records and FIFO");
        check(wait.waitSignals() == 5,
            "Expected five simulated waits");

        check(drop.emitted().equals(input.subList(0, 2))
                && drop.dropped() == 5,
            "Drop-newest policy mismatch");

        check(latest.emitted().size() == 2
                && latest.superseded() == 3
                && latest.dropped() == 2,
            "Coalescing accounting mismatch");

        Map<String, Event> latestByKey = new LinkedHashMap<>();
        for (Event event : latest.emitted()) {
            latestByKey.put(event.key(), event);
        }
        check(latestByKey.get("device-A").state()
                .equals("STANDBY"),
            "Wrong latest state for device-A");
        check(latestByKey.get("device-B").state()
                .equals("HOT"),
            "Wrong latest state for device-B");

        check(spill.emitted().equals(input)
                && spill.spilled() == 5,
            "Spill must preserve FIFO in this finite demo");

        for (Outcome outcome :
                List.of(wait, drop, latest, spill)) {
            check(outcome.accounted() == input.size(),
                "Input reconciliation failed: " + outcome.policy());
            print(outcome);
        }

        System.out.println("Reconciliation: PASS");
    }
}
```

Expected output:

```text
WAIT: emitted=7, dropped=0, superseded=0, waits=5, spilled=0
DROP_NEWEST: emitted=2, dropped=5, superseded=0, waits=0, spilled=0
COALESCE_LATEST: emitted=2, dropped=2, superseded=3, waits=0, spilled=0
SPILL_TO_DISK: emitted=7, dropped=0, superseded=0, waits=0, spilled=5
Reconciliation: PASS
```

### 8.1. Meaning of the Reconciliation

Under the simulated policies, each input has one disposition: emitted, dropped, or superseded by a newer same-key version. Therefore:

\[
N_{\mathrm{input}}
=N_{\mathrm{emitted}}
+N_{\mathrm{dropped}}
+N_{\mathrm{superseded}}.
\]

`spilled` **is not a fourth mutually exclusive bucket**: it counts events **that passed through disk** before ultimately being emitted. Adding `spilled` into the equation above would double-count those records. Likewise, `waitSignals` counts how many times the producer yielded in the simulation, not lost records.

The coalesce run takes seven inputs yet outputs only two representative states, supersedes three older states, and drops two new keys due to lack of slots. Thus **coalescing in this example also drops items**, so you cannot claim “preserved latest state for every device”. Keeping latest state for all keys requires enough memory for all keys or a state/spill store with matching quotas and backpressure.

### 8.2. Why Does the Example Use a Sequential Simulation?

The goal is comparing **policy semantics** on the same burst, not benchmarking thread scheduling or disk speed. Using `Thread.sleep` and multi-threaded queues would vary ordering and fill counts across runs, obscuring basic reconciliation.

In WAIT, when full, the function removes one element upfront to free a slot; this **stands in for a completed consumer**, not a real blocking `BlockingQueue.put` call. Production needs a bounded producer–consumer with timeouts, shutdown, and sink confirmation. Never use this demo's results as latency benchmarks or proof of exactly-once.

### 8.3. What Remains Unguaranteed?

- `DROP_NEWEST` and `COALESCE_LATEST` are valid only for **device-snapshot** workloads when contracts allow dropping/superseding. Never use them to discard payment events or audit logs.
- `sequence` in the demo is a stable input index, not a source-certified timestamp. Under out-of-order arrivals or multiple partitions, use revisions/sequences scoped to the right namespace.
- The local disk spill file is **temporary and deleted before returning**; there is no fsync, durable queue, crash recovery, or source checkpointing.
- All of `input` and `emitted` still sit in `List`s for comparison, making **total demo memory O(N)**. Only **SPILL's memory queue** is bounded at capacity=2.
- Concurrent execution could admit newer events into RAM while older events sit spilled on disk. Without a FIFO emission protocol, new items can **overtake older spilled items**.
- `Files.deleteIfExists` in `finally` attempts cleanup, yet if deletion fails, a cleanup exception could mask an earlier processing error. Production must preserve primary exceptions, log cleanup failures, and run safe orphan reapers.

## 9. Combining Strategies: Systems Rarely Pick Just One

A practical policy can be layered:

```mermaid
flowchart TD
    S["Source event"] --> V["Validate / dedup per contract"]
    V --> Q{"RAM queue has quota?"}
    Q -->|Yes| R["Bounded memory queue"]
    Q -->|No| C{"Safe to coalesce by key/window?"}
    C -->|Yes| M["Coalesce / partial aggregate"]
    C -->|No| D{"Durable spill has quota?"}
    D -->|Yes| P["Spill / durable queue"]
    D -->|No| B{"Can source pause/retry?"}
    B -->|Yes| W["Backpressure + timeout"]
    B -->|No| X["Reject at admission boundary / per loss policy"]
    R --> K["Consumer → commit sink"]
    M --> K
    P --> K
    W --> Q
    K --> A["Checkpoint source when eligible"]
```

This diagram shows decision possibilities, **not** a mandatory order for every pipeline. For instance, many systems apply backpressure before touching disk; logging pipelines may drop debug entries early, whereas payment pipelines forbid record loss.

What matters is that every overload state has **bounded, observable behavior that never silently breaks the contract**.

### When Is Pausing the Source Best?

If a broker retains records durably within retention and consumers can pause partitions, stop fetching when downstream queues fill. Source backlog grows at the broker without bloating consumer heap. Still, maintain consumer heartbeats/rebalances per source protocol; pausing does not mean halting all activity or committing offsets for unprocessed records.

If the source is a synchronous HTTP request, you cannot “pause forever”: return an overload response with clear retry/backoff rules, and consider the request accepted only once durably persisted per promise.

## 10. Deciding by Data Type and Business Requirements

| Data Source | Primary Goal | Often Considered Strategies | What Not to Do |
|---|---|---|---|
| Payments, money transfers | Zero loss, zero duplication, traceable | Admission control, bounded queues, durable logs, idempotent sinks | Dropping or “latest wins” on money commands |
| Orders / corrections | Versioned, replayable/correctable | Durable queues, dedup, revision resolvers, backpressure | Merging by arrival order and deleting old versions before deltas |
| Device connection status | Latest state only for UI | Coalesce by device/version, key limits, snapshots | Using coalesced snapshots as detailed history |
| Per-second temperature readings | Current state or statistical analytics | Latest for UI; windowed sum/count/min/max for reports | Dropping samples and calling averages exact without methodology |
| Debug logs | Observability within fixed budget | Sampling, priority dropping, separating audit logs | Mixing security logs with debug and dropping all when full |
| Monitoring metrics | Counts/sums or interval stats | Window aggregation, downsampling with metadata | Last-value coalescing on cumulative counters without deltas |
| Large batch ETL | Complete, retryable output | Spill external sort/hash partitioning, bounded parallelism | Dropping rows to avoid OOM while reporting batch complete |
| Live video / previews | Prioritize fresh frames, strict deadlines | Drop old frames per policy, bounded queues | Emitting stale frames and permanently lagging display |
| Audit trails | Complete, accurate, clear retention | Durable logs, backpressure, fail-closed / admission rejection | Silent drops or unauthorized sampling |

An organization can run multiple SLA tiers: UI status feeds tolerate losing intermediate states, whereas accounting ledgers must retain every record. Separating **data paths with different constraints** usually beats forcing one queue and one drop policy on everything.

## 11. Stateful Load Regulation: Batches, Windows, and Corrections

### 11.1. Finite Batch

Batches split into chunks using fixed workers and bounded pending chunks. When RAM cannot hold sorts/joins, spill temporary runs to disk and merge. Because inputs are finite, batches can:

1. Pin a manifest and input snapshot.
2. Read a size-bounded chunk.
3. Normalize, filter, join, and aggregate per contract.
4. Write spill/staging if needed.
5. Reconcile record counts and amounts.
6. Commit final output once the entire batch validates.
7. Clean up scratch files only after retained outputs are safe.

**Drop-newest** usually fails ETL completeness requirements. If both memory and spill fill up, the job must **fail visibly while staying retryable** instead of silently skipping chunks and emitting a seemingly complete file.

### 11.2. Unbounded Streaming

In unbounded streams, long-term `λ` cannot exceed `μ` forever without shedding or scaling. Place regulation at:

- Consumer/broker fetches and partition pauses.
- Queues between normalization and join/enrichment.
- External lookup connection pools.
- Active key-windows and TTL/allowed lateness.
- Sink commit concurrency.
- Checkpoints / changelogs / state stores.

A backpressured stage can delay events reaching downstream, stalling watermarks and keeping windows open longer. **Backpressure in processing time must never alter record event time.** An event's `Instant` still places it in its original window even when processed late.

### 11.3. Window Aggregation Reduces Data Volume Under the Right Contract

Suppose 10,000 readings/second only need **5-minute average temperatures**. Storing `(sum,count)` accumulators per `(deviceId, windowStart)` emits one result per eligible window — high input volume, low output volume.

However:

- Output is an **aggregate**, no longer raw sensor history.
- Inputs must still be deduplicated per policy.
- Windows can receive late events requiring updates/upserts.
- Window state by `(key,window)` can grow huge under high cardinality or stalled watermarks.
- To compare extrema, retain min/max; for percentiles, keep richer structures or declare approximation error bounds.

### 11.4. “Latest” Coalescing vs. Event-Time Windows Are Different Goals

Keeping last-value per key works for reporting **current state**, not historical event-time aggregations. A sequence `10, 100, 10` has last-value 10, yet max is 100 and average is not 10. Dropping the first two corrupts any threshold-breach analysis.

## 12. Ordering, Checkpoints, and Retries Must Not Be Silently Compromised

Queues can be full while data is still being **prefetched** from a broker. A consumer might have read position 500 yet committed results only up to 450, with 50 items sitting in memory/spill. Advancing the checkpoint to 500 merely because they were “buffered” loses 50 records on crash.

**Rule:** acknowledge offsets/positions only up to the **prefix with durable decisions and effects**. Buffering, scheduling, coalescing, or policy-dropping does not justify an ACK if the contract still mandates commits or quarantine writes.

### Spill First or ACK First?

If the source is replayable, one option is **not ACKing past unprocessed records**, letting crashes re-read them. If the system relies on a local spool as a durable handoff to ACK the source, that spool needs a reliable **commit and recovery protocol**. An unsynced local `FileWriter` does not replace broker–sink transactions.

### On Retry, Never Add Money Twice

Example:

```text
eventId=pay-007, amount=100
attempt A: sink write succeeds -> ACK lost
attempt B: source replays same eventId
```

If the sink executes `total += 100` again, revenue doubles. Use idempotency keys `(tenantId,eventId,revision)` with conflict/correction rules, or the engine's transactional/changelog protocol.

Coalescing does not handle retry duplicates automatically. A `Map<key,lastValue>` can mask conflicts or overwrite newer revisions with stale ones without a reliable comparator.

### Reordering After Spill

When older records sit waiting on disk while new arrivals enter RAM and process immediately, output order can flip. If business logic demands per-partition or per-key ordering:

- Attach a sequence/offset to every record.
- Drain in **contiguous FIFO order**, avoiding accidentally prioritizing newer RAM items ahead of older disk backlog.
- If emitting in completion order for throughput, advance offset checkpoints by contiguous prefixes only.
- Use watermarks and late-data policies for **global event-time ordering**, rather than treating independent partition offsets as one global order.

## 13. Backpressure and Fair Scheduling in Distributed Processing

A distributed system has `P` workers and multiple partitions. A hot-key partition receiving 70% of events can stall its worker while other partitions sit idle. Adding workers fails if same-key events must execute sequentially.

Key questions to ask:

1. Are queues bounded per **worker**, **partition**, **tenant**, **key**, or application-wide?
2. Can one tenant fill the entire quota and starve others?
3. Is per-key ordering mandatory, or can associative partial aggregates merge?
4. On rebalance, who owns buffered/spilled items?
5. Can an old retry attempt write after a new worker claims the partition?
6. Do all workers run the same normalization / join-reference version?

### Per-Tenant Quotas and Priorities

In multi-tenant pipelines, a global `maxInFlight=10,000` can still be monopolized by one tenant. Combine per-tenant tokens/quotas, fair queuing, aging priorities, or SLA-isolated worker pools.

However, **priority** never authorizes silently dropping low-priority tenant data when the contract promises preservation. You can **reject at the admission boundary**, request retries, or offload to durable queues with proper retention.

### Local Coalescing Before Shuffle

When data supports valid associative merges, workers can pre-aggregate locally by key, shrinking shuffle volume from `N` rows down to local key counts. Verify that:

- Merge operations are associative with a proper identity element.
- Commutativity holds if worker order varies.
- Every event contributes exactly once.
- Metadata needed for corrections or traceability is preserved.
- Partitions share identical key/window rules and policy versions.

Never use partial aggregation to pick the “latest event” based solely on task completion speed; winners need trustworthy sequences/versions.

## 14. Latency and Little's Law: Using Exact Scopes and Assumptions

In a steady-state system meeting Little's Law assumptions:

\[
L = \lambda_{\mathrm{eff}} W,
\]

where `L` is average items **inside the measured system**, `λ_eff` is steady-state effective completion/arrival rate, and `W` is average time spent inside that system.

When measuring only the **queue** (excluding processing), use `L_q = λ_eff W_q` over the exact same scope. For instance, steady throughput of 4,000 records/s with a 0.25 s average queue wait implies ~1,000 queued items on average. This is a **steady-state average relation**, not a p99 guarantee or a rule that “capacity=1000 handles every burst”.

When `λ > μ` persists, backlog grows and the system is **not in equilibrium**; never apply steady-state Little's Law to predict stable SLAs while queues keep climbing.

### Size Buffers in Bytes, Not Records Alone

Suppose serialized events average 2 KiB and 100,000 must be held:

\[
\text{payloadBytes} \approx 100,000 \times 2\ \text{KiB}
\approx 195.3\ \text{MiB}.
\]

That covers raw payloads only, excluding heap objects, map nodes, queue pointers, compression, CRCs, metadata, buffers, and copies. With heavy-tailed size distributions, use **peak/P95/P99 sizes** and max payload limits rather than averages alone.

When spilling, extra costs include serializations, disk reads/writes, flush latency, fsync/commits, checkpoints, and file counts. Measure `spill_bytes`, `disk_used`, `recovery_duration`, and `spill_backlog_age` directly.

### Contextual Definitions of Queue Capacity

Capacity `C` can represent:

- `C_record`: max queued records.
- `C_byte`: max unfreed bytes.
- `C_task`: max in-flight tasks.
- `C_window`: max key-window states.
- `C_time`: max retention age before deadline/TTL.

Robust systems need **multiple bounds**. Bounding only `C_record` leaves OOM risk from a huge payload. Bounding only RAM can still overflow disk spools.

## 15. Overload Scenarios and Principled Decisions

### 15.1. Slow Payment Processor

**Requirement:** zero lost transactions, zero double counting, full auditability.

Sensible policy: cap in-flight work, let durable source/broker hold backlog within retention, apply backpressure / contracted admission rejections, use durable logs and idempotent sinks. If every storage tier fills up, **return intake failure** rather than ACKing success and dropping.

Never use “latest payment wins”, sample money transfers, or drop old events.

### 15.2. Device Status Dashboard

**Requirement:** viewers need only current state per device; low latency outweighs preserving every intermediate transition.

Coalesce by `deviceId` and revision, retaining latest snapshots; count superseded updates. If device counts grow huge, enforce memory/key quotas and durable/reference stores rather than promising infinite device retention in fixed memory.

If alerts check “ever crossed threshold”, evaluate alerts before discarding intermediate states or retain data needed to verify them.

### 15.3. End-of-Day ETL Needing Sorted Reports

**Requirement:** include all valid records, reconcilable, re-runnable batches.

Read in chunks with spill sorting, bounded parallel workers, staged reports, and output manifests. If disk fills up, fail in a retryable state rather than silently omitting records.

### 15.4. Bandwidth-Constrained Metrics Agent

**Requirement:** collect operational signals within a fixed budget under a declared loss policy.

Increase aggregation/downsampling, sample low-priority data, drop debug logs by priority, keep critical metrics, and record reduced-granularity counts. During incidents, dropped metrics can be vital; report **observability coverage** rather than presenting a misleadingly clean dashboard.

## 16. Errors, Timeouts, and Controlled Shutdown

When the source receives a stop signal:

1. Stop admitting/polling new work.
2. Inventory items in RAM queues, disk spills, running tasks, and commits.
3. Set a drain deadline; never block forever in `put` or locks.
4. Finish completable work, commit sink, and checkpoint safely.
5. For unfinished items, retain source positions for replay or durable handoff per contract.
6. Close run-owned readers/writers/connections/executors and clean up scoped scratch files.
7. Record `STOPPED`, `PARTIAL_DRAIN`, or `FAILED` with cause; never claim queues are empty while tasks remain running.

### `BlockingQueue` and Poison Pills

A `POISON_PILL` shutdown pattern can get stuck if queues are full, or one consumer exits before draining remaining backlog. With multiple consumers, a single marker is insufficient. Use cleaner shutdown contracts: stop producers, drain/close queues per API, send enough terminal markers or cancellation signals, and secure offsets/ACKs.

### Timeout Does Not Imply Drop

`offer(..., 100ms)` returning false means only **not added to the queue before the deadline**. Return an overload error / admission rejection or route to a business-valid alternative. Never label **system overload** as “bad data”.

### When Cleanup Fails

If spill-file deletion fails, never mask the primary job error or accidentally delete committed checkpoints/outputs. Scope scratch paths by `runId/attemptId`, log cleanup failures, and run age/owner-checked orphan reapers. When keeping spools for recovery, **never delete files before confirming durable downstream processing**.

## 17. Reconciliation and Metrics per Policy

Reliable pipelines account for where every record went, not just speed.

| Metric | Meaning / Scope |
|---|---|
| `input_received_total` | Records accepted at committed boundary, not raw fetch attempts |
| `admission_rejected_total` | Requests/events **not admitted** due to overload |
| `queue_depth_records` | Records waiting in RAM |
| `queue_bytes` | Queued payload/metadata bytes per measurement policy |
| `in_flight_tasks` | Dispatched work without terminal decisions yet |
| `backpressure_wait_seconds` | Time producers waited due to full downstream |
| `offer_timeout_total` | Admissions failing before deadline |
| `dropped_total{reason}` | Records discarded **per allowed policy**, tagged by reason |
| `coalesced_superseded_total` | Updates replaced by newer snapshots |
| `coalesced_active_keys` | Keys currently holding latest state |
| `spill_records_total`, `spill_bytes_total` | Records/bytes spilled to disk |
| `spill_backlog_age` | Age of oldest un-replayed spilled item |
| `scratch_bytes_live`, `disk_quota_remaining` | Remaining temporary storage budget |
| `consumer_committed_rate` | Durable sink throughput |
| `input_to_commit_latency` | End-to-end latency including waits and commits |
| `retry_total`, `replay_total` | Impact of errors/restarts |
| `dedup_hit_total` | Replays prevented from double-contributing |
| `event_time_lag`, `watermark_lag` | Window progress delay; clearly define reference points |
| `active_window_keys`, `state_bytes` | Live key-window cardinality and state memory |
| `checkpoint_duration`, `checkpoint_age` | Snapshot/recovery health |
| `drop_revenue_or_coverage_estimate` | Used only with reliable estimation and declared error bounds |

Metrics must separate **logical events**, **processing/retry attempts**, **post-coalesce outputs**, and **spilled passes**. An event spilled to disk and later emitted is not two new inputs.

### Four Invariants

**Final classification invariant** over a fully processed input scope where every item gets one outcome:

\[
N_{\mathrm{input}} =
N_{\mathrm{emitted}}+
N_{\mathrm{dropped}}+
N_{\mathrm{superseded}}+
N_{\mathrm{failedTerminal}}
\]

when these four buckets are designed as mutually exclusive. In the Java demo, `failedTerminal` is 0. For inputs still pending/queued when a job stops, include `N_{\mathrm{pending}}` rather than counting them as dropped.

**Monetary invariant:** for payments, final sink totals by event ID/revision must equal valid business contributions without retry duplication. Valid only when policy prohibits loss and input scope is fixed.

**Ordering invariant:** for FIFO sources, emitted records (after excluding valid policy drops/terminations) must preserve sequence within scope. For latest-state coalescing, output follows key or version order; never claim full input ordering.

**Recovery invariant:** checkpoints never advance past unprocessed records or items lacking contracted durable decisions/effects; temp spills do not replace durable ACKs without protection protocols.

### Warning Signs

- `queue_depth` climbs steadily despite adding workers: real `μ` lags `λ` or a hot key exists.
- `backpressure_wait` and p99 commit latency rise: upstream is being throttled.
- `dropped_total` spikes suddenly: verify whether that data class permits loss.
- `coalesced_active_keys` approaches unique event IDs: coalescing key is too fine-grained to shrink state.
- `spill_bytes` grows while disk quota shrinks: backlog is only being **moved**, not resolved.
- `watermark_lag` rises alongside queue backlog: event-time windows are held up; never fake timestamps to “clean” charts.
- `replay_total` climbs while sink totals exceed expectations: suspect duplicate/checkpoint/idempotency bugs.

## 18. Load and Semantics Testing

Tests must both trigger **reproducible overload** and prove results stay accurate — not merely prove the JVM didn't OOM.

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Empty input | Zero records | All four policies emit zero fake records |
| Queue below capacity | `N ≤ capacity` | No unnecessary waiting, dropping, or spilling |
| Burst above capacity | N=7, capacity=2 | Exact reconciliation as in demo |
| Wait with healthy consumer | Queue fills then drains | Zero admitted input loss; producer resumes |
| Producer interrupted on `put` | Cancel mid-wait | No false ACK, clean teardown |
| `offer` timeout | No free slot before deadline | Upstream receives clear rejection/retry |
| Drop newest | Queue full | New items dropped with exact reason and count |
| Drop oldest | Alternate policy | Evicted items identified/audited; remaining order per contract |
| Sampling | Mixed record types | Estimates/coverage include denominator and declared error |
| Latest-state same key | A v1/v2/v3 | Correct latest version kept; superseded counted |
| Latest-state new key | Buffer full of other keys | Admission/drop reason logged; never claims all devices kept |
| Out-of-order update | A revision 5 then 4 | Stale revision never overwrites newer snapshot |
| Duplicate retry | Repeated same eventId | Never adds money twice |
| Counter deltas | `+100,+20,-10` | Merges to 110 under delta contract |
| Snapshot vs. delta | `100→120` replacement | Never sums to 220 |
| Float rounding | Reordered partial sums | Evaluate error or enforce `BigDecimal` policy |
| Join fan-out | 1 input produces 3 outputs | Input metric differs from output; no fake loss alerts |
| Disk quota full | Spill write fails | Clear backpressure/failure, no silent drop |
| Corrupt spill file | Missing fields / bad checksum | Fail/quarantine, never emit corrupt records |
| Crash before spool commit | Non-durable data | Replay from source or report guarantee boundary |
| Crash after sink before ACK | Replay emitted | Idempotent sink preserves exact result |
| FIFO across RAM/disk | Old items spilled, new items in RAM | New items don't overtake when order required |
| Hot key / skew | One key gets 80% of input | Respects quotas and policy fairness |
| All windows pending | Stalled watermark | State size measured; TTL doesn't evict early |
| Late event after coalesce | Old event-time window updated | Upsert/retraction matches policy |
| Concurrent shutdown | Mid-spill write / queued | Never reports complete while busy; doesn't delete open files |
| Partition rebalance | Old worker still has callbacks | Owner fencing blocks overlapping commits/outputs |
| Batch retry | New run after partial failure | Does not inherit stale accumulators/staging |
| Multi-tenant quota | Tenant A overflows queue | Tenant B keeps contracted serving capacity |

### Controlled Performance Measurement

Use a two-phase test:

1. **Burst phase:** push arrival rate past processing speed; measure queues, memory, disk, waits, and drops/coalesces.
2. **Recovery phase:** drop arrival rate below processing speed; measure time for backlog to drain to 0 and recovery completeness.

Repeat across different key distributions: small `K` (coalesces well) and `K≈N` (minimal coalescing). Pin identical source snapshots and rule/reference versions when comparing correctness.

Great throughput numbers that lose 1% of payment events **are a failed optimization**. Conversely, a status dashboard cutting intermediate events 100× stays valid if the contract needs only final state with revision checks.

## 19. Practice Exercise

A company operates two pipelines on shared infrastructure:

- **Stream A:** payments and amount adjustments keyed by `(tenantId,eventId,revision)`. Requires zero lost contributions, no retry inflation, and auditability.
- **Stream B:** 300,000 sensors emitting temperature/status snapshots; UI needs current values only, whereas analytics needs 5-minute event-time min/max/averages.

Both streams have multiple partitions; downstream sinks occasionally handle only 60% of intake for 5 minutes. Memory is bounded, disk spools have quotas, and one partition has a hot key. Network faults, source rebalances, and post-watermark late events occur.

Complete the following:

1. Specify assumptions for `λ`, `μ`, burst duration, record size, `K`, `Q` (key-window state), RAM/disk quotas, and latency SLAs before selecting policies.
2. Choose mechanisms for A when the broker retains within retention, when broker quotas near full, and when DB commits have uncertain outcomes. Explain why drop/latest-state are disallowed.
3. Split B into a **current snapshot** output and a **historical statistics** output. For each, show which coalescing destroys vital data.
4. Design admission control via `BlockingQueue.offer(timeout)` or `Semaphore`; distinguish durably received, queued, rejected, and committed events.
5. Propose bounded RAM queues and durable spills/queues capped by bytes, files, age, and tenant. What must the system report when both RAM and disk fill?
6. Write Java 17 using `Map<deviceId, Snapshot>` selecting the latest revision with deterministic tie-breaking; prevent late older versions from overwriting.
7. Write a `(sum,count,min,max)` accumulator keyed by `(deviceId, windowStart)`, explaining when merges are associative and how duplicates/corrections interact.
8. Design a burst workload with 100,000 events across 100 keys, then 100,000 events across 95,000 keys; compare coalescing efficiency, state bytes, throughput, and p99 latency.
9. Design a two-tier RAM/disk FIFO drain policy so newly arriving events cannot overtake spilled older events when ordering is required.
10. Describe per-partition checkpoints/ACKs when 20 events sit in RAM, 30 are spilled uncommitted, and 5 wrote to the sink with lost responses.
11. Design controlled shutdown while consumers block in `put`, workers write spill files, and an old attempt gets rebalanced.
12. Write at least 12 test cases covering bursts, timeouts, lost ACKs, duplicates, reversed revisions, full disks, poison events, late windows, TTLs, cancellations, retries, and fairness.
13. Build a metric table covering `admission_rejected`, `dropped_by_policy`, `superseded`, `spilled`, `committed`, `replayed`, `queue_age`, `watermark_lag`, and `state_bytes`. Note any overlapping metrics.
14. Write a short *decision record* explaining why **wait, drop, coalesce, or spill** was chosen or rejected per stream; document accepted info loss and rollback triggers.

**Completion criteria:** a reviewer can clearly see behavior **when queues fill, disk quotas fill, sources cannot stop, events are superseded, crashes happen between sink and ACK, and sources emit late events**; plus exact methods to reconcile record counts, totals, coverage, and resources across the same boundaries.

## Takeaways

**Waiting, dropping, coalescing, and buffering are four distinct ways to relocate or accept overload costs — not four equivalent solutions.** Waiting protects contracted data while raising latency; dropping discards information and requires authorization and tracking; coalescing preserves only specified aggregates; spilling/buffering moves backlog to RAM/disk/brokers and demands quotas, cleanup, and recovery.

In DATA_PROCESSING, bound queues, in-flight work, and state; propagate backpressure upstream; separate transactional events from display snapshots; preserve event time and windows under slowdowns; coordinate checkpoints with sinks; and handle retries/corrections accurately. **A sound load-regulation policy clearly states which data stays, which is lost or superseded, which work is merely waiting, and what evidence proves final outputs still uphold the business contract.**
