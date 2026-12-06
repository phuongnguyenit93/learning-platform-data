# Distinguishing Global Order from Per-Key Order

> **Chapter:** Event Streams  
> **Module:** DATA_PROCESSING  
> **Focus:** Understand ordering guarantee scopes in event streams, choose appropriate partition keys and processing rules; never confuse arrival order, per-partition order, per-entity order, and global order.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish **global/total order**, **per-key order**, **per-partition order**, **per-source order**, **event-time order**, and **processing/arrival order**.
2. Explain why per-key ordering is usually sufficient to update state for independent entities, yet **insufficient** for cross-key invariants.
3. State the conditions under which per-partition ordering preserves same-key ordering, along with routing/retry/multi-producer cases that break that assumption.
4. Read **partition offsets**, **source log positions**, **per-entity sequences**, and **timestamps** accurately, without comparing values from different scopes directly.
5. Classify **early, late, replayed, stale, conflicting, and gap** events, and design pending buffers plus state-advancement conditions.
6. Use **Java 17, Collections, and Stream API** to simulate two keys receiving `SET`/`ADD` commands out of order while applying each key's sequence properly.
7. Connect ordering to **batch, streaming, and distributed processing**, including windows, watermarks, checkpoints, retries, backpressure, and result verification.

## 1. The Problem: Two Valid Streams Can Still Produce Wrong Results

Suppose a system stores the current value of two devices `A` and `B`. Each device can receive two commands:

- `SET(x)`: sets the current value to `x`.
- `ADD(x)`: adds `x` to the current value; must check for overflow and business constraints.

For key `A`, the source emits:

~~~text
A v1: SET(100)
A v2: ADD(20)
A v3: SET(80)
A v4: ADD(10)
~~~

Result **in A's proper order**:

~~~text
v1 → 100
v2 → 120
v3 → 80
v4 → 90
~~~

If `A v3` is applied **before** `A v2`, the result becomes `100 → 80 → 100` instead of `100 → 120 → 80`. With `SET`, changing the order changes the semantics.

Meanwhile, `B` has an independent sequence:

~~~text
B v1: SET(50)
B v2: ADD(15)
B v3: SET(70)
~~~

No business rule forces `A v2` to happen before or after `B v2` **if the two devices are truly independent**. We only need to guarantee each key is processed in its own sequence.

**Core issue:** The system must establish **the order of what** and **within what scope** before deciding between a global queue, per-key partitioning, or version buffering.

### 1.1. Why Does This Belong in DATA_PROCESSING?

An event stream typically flows through:

~~~mermaid
flowchart LR
    A["Event source"] --> B["Decode / normalize"]
    B --> C["Validate + dedup"]
    C --> D["Route by key"]
    D --> E["Order / gap control"]
    E --> F["Keyed state"]
    F --> G["Join / group / aggregate"]
    G --> H["Sink + checkpoint"]
    C -->|Invalid| Q["Quarantine"]
~~~

**Stateless** operations such as string normalization can run in parallel more independently. Conversely, event-driven state updates or windowed sums easily break under **double-counting, out-of-order application, or missing records**.

## 2. Six Ordering Concepts Commonly Conflated

| Concept | Scope | Guaranteed if source/engine is designed right | Cannot be inferred |
| --- | --- | --- | --- |
| **Global total order** | Every event in a defined domain | A single shared sequence agreed/seen by all parties | Does not exist automatically just because events have timestamps |
| **Per-key order** | Events for one `entityId` | Same entity updates follow a defined sequence | Relative order between two different keys |
| **Per-partition order** | One partition of a log/broker | Messages have ordered positions in that partition | Cannot compare offsets across two different partitions |
| **Per-source/transaction order** | One source's log/transaction context | Order guaranteed by that source within its scope | Global order across independent DBs |
| **Event-time order** | Business timestamps of events | Can sort events by normalized timestamps | That timestamps reflect commit order or no late events exist |
| **Arrival/processing order** | A specific consumer/worker | Sequence in which the worker sees/consumes events | Occurrence order or required entity-application order |

**Note:** Being "sortable" by a field does not mean that field **carries an ordering guarantee**. Two events may share a timestamp; source clocks can skew; messages can replay after restarts.

### 2.1. What Is Global Total Order?

Given an event domain \(E=\{e_1,e_2,\ldots\}\), a **total order** compares any two distinct events \(a,b\) in the domain: either \(a\prec b\) or \(b\prec a\).

A system wanting **every consumer to observe the same sequence** can use:

- A sequencer/leader issuing monotonically increasing indices across the whole domain.
- A log with **one partition** or an equivalent ordering mechanism.
- Distributed ordering/consensus protocols across multiple writers, if required.

Every choice has a **cost** in coordination, latency, throughput, or fault tolerance. There is no "free" global order simply from adding workers.

### 2.2. What Is Per-Key Order?

Let \(k(e)\) be an event's key. A system has **per-key order** when, for every key \(k\), events belonging to that key apply in a deterministic sequence:

\[
e_{k,1}\prec_k e_{k,2}\prec_k \dots
\]

There need not be any ordering relation between \(e_{A,2}\) and \(e_{B,2}\). Per-key sequences can **interleave in many ways** while final states for independent keys remain right.

This resembles separate ordered queues: each queue stays ordered, while interleaving across queues is not standardized into a single global schedule.

### 2.3. Partial Order

In practice, many systems only need a **partial order**: some pairs of events have a before/after relation, while independent pairs can execute concurrently.

~~~text
A1 → A2 → A3
B1 → B2 → B3
~~~

There is no arrow between A and B unless business rules impose a dependency. Those are **two separately ordered chains**, not one combined chain.

If we add a constraint that `A2` must happen before `B3`, that dependency edge must be represented in the protocol (e.g., transaction, causal metadata, barrier, or an explicit acknowledgement event). **Hashing keys into two partitions alone creates no dependency edge.**

## 3. Example of Two Valid Interleavings

Suppose each key has three events:

~~~text
A1 → A2 → A3
B1 → B2 → B3
~~~

Both schedules below preserve per-key order:

~~~text
Schedule X: A1, B1, A2, B2, A3, B3
Schedule Y: B1, B2, A1, A2, B3, A3
~~~

In both schedules:

- For A: `A1` precedes `A2`, `A2` precedes `A3`.
- For B: `B1` precedes `B2`, `B2` precedes `B3`.
- Relative positions of events from **different keys** may vary.

For updates that **read/write only their own key's state**, both schedules yield the same final per-key state. However, a dashboard publishing a **running total after processing three messages** can show different numbers under the two schedules, because the subset of applied events differs at that point.

**Distinguish correctness of final keyed state from reproducibility of intermediate snapshots.** If users require totals reflecting **the same consistent cut** across all keys, per-key ordering alone is insufficient: define snapshot/checkpoint/barrier boundaries.

### 3.1. Cases Where Order Does Not Affect the Final Result

If state merely holds a sum:

\[
S'=S+x
\]

and all contributions are valid, share units, and suffer no drops/duplicates, mathematical addition is commutative:

\[
a+b=b+a
\]

Hence the order of two `ADD` events **may not affect** the final sum. Yet this **does not permit** skipping:

- Dedup/replay: adding the same event twice is still wrong.
- Overflow checks: `long` addition has range limits.
- Business rules: non-negative balance adjustments can depend on intermediate states.
- Other operations like `SET`, `DELETE`, `REPLACE`, order statuses, or last-write-wins.

One simple sum does not prove **the entire pipeline** is order-invariant.

### 3.2. Cases Where Order Determines the Result

Starting with \(S_0=0\):

~~~text
SET(100) → ADD(20) = 120
ADD(20) → SET(100) = 100
~~~

Since results differ, these operations do not commute. For the same entity, you must apply the order defined by the source/contract.

Similarly:

- `ORDER_CREATED → PAID → CANCELLED` has order-dependent valid state transitions.
- CDC `INSERT → UPDATE → DELETE` needs the prior row context.
- `UPDATE inventory` may require checking stock before deducting.
- `last-write-wins` must define "last" by version/commit order, never worker receipt time.

## 4. Partition Order and Keyed Order Are Related, Not Identical

In many partitioned log systems, each message in a partition has an **offset increasing by partition append position**. A sequential reader of that partition observes messages in offset order unless downstream reorders them.

Example:

~~~text
Partition P0: offset 100 -> A1
              offset 101 -> A2
              offset 102 -> A3

Partition P1: offset 210 -> B1
              offset 211 -> B2
              offset 212 -> B3
~~~

These are two valid ordered sequences. It is **meaningless** to ask whether `P0 offset 102` precedes or follows `P1 offset 210` solely from those two numbers.

### 4.1. Conditions for Partition Order to Provide Per-Key Order

A common strategy:

~~~text
partition = hash(canonicalKey) mod numberOfPartitions
~~~

If:

1. All events for the same key route **consistently** to the same partition during the active period;
2. Sources/producers write same-key events in the **desired sequence**;
3. The broker preserves in-partition order per contract;
4. Consumers process/commit same-key state in that exact order without reordering across async or multi-threaded execution;

then partition order can **preserve per-key order**.

**Yet hashing by key alone does not guarantee order if concurrent producers write the same key without a source sequence/ordering contract.** The broker preserves append order of messages received, without knowing which operation is "right" semantically.

### 4.2. Scenarios That Break the Assumption

| Scenario | Risk |
| --- | --- |
| Producers A and B write the same `orderId` concurrently | Enqueue order may differ from intent |
| Producer retries or batching misconfigured for ordering | Newer/older messages may be written/seen out of expected order |
| Consumer dispatches same-key messages to async tasks without ordered completion | Later event may commit before earlier event |
| Routing algorithm or partition count changes | Same key can move; requires proper migration/barrier |
| Switching key from `orderId` to `sku` mid-pipeline | Same-order events split across branches |
| Dead-letter queue retries | Old record re-enters after state has advanced |
| Restoring state from an old checkpoint | Replay may duplicate or drift from sink |
| CDC snapshot and log without consistent handoff | UPDATE may arrive before initial state |

Do not label the whole pipeline `ORDERED=true` merely because one broker tier has per-partition ordering. **End-to-end** guarantees also depend on how tasks process and commit results.

### 4.3. Per-Partition Ordering Does Not Imply Global Order

With 8 partitions, there are typically **8 independent offset sequences**. A dashboard needing a synchronized sum at "the same committed cut" must use:

- A **position vector**: one processed offset per partition.
- Coordinated **epochs/barriers/checkpoints** across the processing engine.
- **Sources with snapshot/transaction boundaries** if transactional consistency is required.
- Or a single total-order log with its own costs and limits.

A single offset from one partition **does not represent progress across the entire stream**.

## 5. Global Order: When Is It Truly Necessary?

Requiring all events across multiple keys to share one sequence simplifies certain invariants, yet increases coordination and limits horizontal scaling.

### 5.1. Requirements That Usually Do Not Need Total Order

| Problem | Ordering Usually Sufficient | Condition |
| --- | --- | --- |
| Update one customer profile | Per-customer | No uncontrolled cross-customer effects |
| Sum clicks per user | Per-key or commutative addition with dedup | Only final total needed, clear window and retry rules |
| Materialized state of one order | Per-order | Correct UPDATE/DELETE order/version |
| Count events per SKU | Partial aggregation possible | Proper merge, no double-counting, same period |
| Track device state | Per-device | Device `SET`/`ADD` commands applied sequentially |

### 5.2. Requirements Needing Cross-Key Coordination

Example: transferring money from account `A` to `B`:

~~~text
Debit(A, 100)
Credit(B, 100)
~~~

If downstream publishes balances right after the debit yet before the credit, a total-assets report can **temporarily drop by 100**, even though the source transaction must appear atomic.

The solution does not have to be **global total order of all events**. You can:

- Use a **transaction** spanning both keys.
- Use **transaction boundaries/commit markers** and publish snapshots only after all operations commit.
- Use dedicated transfer coordination protocols and invariants.
- If business requires strict replay on one shared timeline, use an appropriate global sequencer/log.

**Global order alone does not create transactional atomicity.** If debit and credit emit as two separate messages without a commit protocol, consecutive log positions still do not stop downstream readers from seeing half-applied state.

### 5.3. Throughput and Latency Trade-offs

One shared sequencer can become a coordination point or bottleneck. Multiple key-based partitions boost parallelism, yet demand:

- Partition key selection and hot-key handling.
- Multi-partition offset tracking.
- Consistent checkpoints/barriers when job/window-wide results are required.
- State merging rules and handling skewed progress.

Choose **the smallest ordering scope sufficient to satisfy business invariants**, rather than defaulting to total order for simplicity or blindly splitting partitions for speed.

## 6. Four Markers That Cannot Substitute for One Another

A real event may carry several fields:

~~~json
{
  "eventId": "evt-A-002",
  "entityKey": "A",
  "entityVersion": 2,
  "source": "device-command-db",
  "sourceLogPosition": "LSN-000120",
  "brokerPartition": 0,
  "brokerOffset": 3482,
  "eventTime": "2026-11-01T10:04:00Z",
  "receivedAt": "2026-11-01T10:04:05Z",
  "kind": "ADD",
  "argument": 20
}
~~~

**This is an illustrative envelope**, not the default schema of any specific broker or CDC connector.

| Field | Appropriate Scope | Used For |
| --- | --- | --- |
| `entityVersion` | One entity in a specific namespace | Determining before/after versions of the same key |
| `sourceLogPosition` | One defined source/log branch | Recovering source progress, evaluating commit context |
| `brokerPartition` + `brokerOffset` | One broker partition | Ack/checkpoint and tracking consumption progress |
| `eventTime` | Business occurrence time | Grouping into event-time windows, handling late events |
| `receivedAt` | Ingestion system | Measuring ingestion lag, operational observability |
| `eventId` | Event identity namespace | Dedup/retry when uniqueness is guaranteed |

### 6.1. Never Compare Entity Versions Across Two Keys

`A v10` and `B v3` **do not mean** A happened after B. Those two version numbers are issued in **two separate key spaces**. Comparing them as system-wide timestamps is a design bug.

### 6.2. Never Compare Offsets Across Two Partitions

`P0 offset 500` has no inherent before/after relation to `P1 offset 1000`. To snapshot cluster-wide state, save **the vector `{P0:500,P1:1000}`** with an appropriate snapshot/checkpoint mechanism rather than reducing it to `maxOffset=1000`.

### 6.3. Timestamps Do Not Replace Versions

If producer A's clock runs 3 seconds fast, an earlier event can carry a larger timestamp than a later event. Event time can also reflect **user action time** rather than DB commit order.

Timestamps suit **time windows**, yet when business logic requires applying UPDATEs in entity sequence, a proper **sequence/transaction ordering contract** is needed.

### 6.4. "Monotonically Increasing" Does Not Mean "Contiguous"

An application row version may increment by **1 per change**, yet log positions/offsets need not:

- Events for one key may sit at offsets 10, 18, 25 because other keys sit between them.
- Versions can jump if sources allocate numbers in blocks.
- Some log positions represent multiple operations.

Enforce **`version == lastVersion + 1`** only if **the source guarantees contiguous per-entity versions**. If it only guarantees monotonic increase, seeing v8 after v5 does not prove v6/v7 are missing.

## 7. Replay, Stale, Gap, Conflict, and Out-of-Order

A per-key state processor must distinguish these cases:

| Case | Example while holding A v2 | Decision under contiguous-version contract |
| --- | --- | --- |
| **Next in order** | A v3 with valid payload | Apply if state constraints allow |
| **Out-of-order future** | A v5, missing v3/v4 | Buffer and wait; do not apply yet |
| **Duplicate exact** | A v2 identical to applied event | Do not apply again |
| **Same-version conflict** | A v2 with different content from applied | Flag conflict; never choose arbitrarily |
| **Stale** | A v1 arrives again | Never overwrite v2 state |
| **Missing history** | A v1 arrives post-TTL, replay trace gone | Need another source/retention verification mechanism |
| **Invalid** | Blank key, invalid amount, overflow | Quarantine or stop per contract |

### 7.1. Out-of-Order Buffers Must Be Bounded

Buffering `A v5` lets us process once `A v3` and `A v4` arrive later. Yet on an unbounded stream, if v3 is **permanently lost**, the buffer could hold forever.

The contract needs:

1. Limits on pending events per key and per worker.
2. Appropriate wait deadlines/gap timeouts.
3. Replay from source or snapshot/resync lookup mechanisms.
4. Alerts and an **INCOMPLETE/GAP** state when unrecoverable.
5. Source offset/ack rules: never mark a gap complete while buffered events lack durable recovery.
6. Never mint **published state** merely to flush the buffer for memory relief.

### 7.2. Duplicate Differs from Stale

When full version history is kept, a redelivered v2 can be compared against the applied v2 to confirm an **exact duplicate**.

When keeping only `lastVersion=10` without v2's signature, an arriving v2 is known only to be **older**. We can label it `STALE`, yet **cannot assert it is an identical copy** of the previously processed message.

This matters for audits: a stale event may carry a payload conflicting with history; without history you lack proof of what occurred.

### 7.3. Same Version, Two Different Payloads

~~~text
A v4: ADD(10)
A v4: ADD(100)
~~~

Never assume "whichever arrived later" is right. If the source promises a single version per change, this is a **CONFLICT** and must follow source policy: quarantine, reconcile, fetch source snapshot, or halt the pipeline.

## 8. An Out-of-Order Receipt Schedule Where Per-Key State Remains Right

Suppose the source provides **contiguous per-key versions for A and B**. The Java code below intentionally receives events in a scrambled order; this **simulates ingestion/recovery layers lacking ordering guarantees**, **not** a claim that a sequential reader on one broker partition naturally sees reversed offsets.

### 8.1. Logical Event Set

For A:

| Version | Command | Result when applied in order |
| ---: | --- | ---: |
| 1 | `SET(100)` | 100 |
| 2 | `ADD(20)` | 120 |
| 3 | `SET(80)` | 80 |
| 4 | `ADD(10)` | 90 |
| 5 | `ADD(-5)` | 85 |
| 6 | `ADD(5)` | 90 |
| 7 | `SET(200)` | **200** |

For B:

| Version | Command | Result when applied in order |
| ---: | --- | ---: |
| 1 | `SET(50)` | 50 |
| 2 | `ADD(15)` | 65 |
| 3 | `SET(70)` | 70 |
| 4 | `ADD(5)` | **75** |

Thus, the sum of final states at the boundary where **A has applied through v7 and B through v4**:

\[
A_{\mathrm{final}}=200,\quad
B_{\mathrm{final}}=75,\quad
\text{SUM}=275
\]

**Note:** This sum adds final state values at the two stated versions, not a transactional snapshot across independent sources without a consistent-cut mechanism.

### 8.2. Delivery Schedule of 14 Receipts

| Delivery | Event | Decision on Receipt | Meaning |
| --- | --- | --- | --- |
| D-01 | A v2 `ADD(20)` | `BUFFERED` | Missing A v1 |
| D-02 | B v1 `SET(50)` | `APPLIED` | Initializes B |
| D-03 | A v1 `SET(100)` | `APPLIED` | Applies v1 then drains A v2 |
| D-04 | B v3 `SET(70)` | `BUFFERED` | Missing B v2 |
| D-05 | A v4 `ADD(10)` | `BUFFERED` | Missing A v3 |
| D-06 | B v2 `ADD(15)` | `APPLIED` | Applies v2 then drains B v3 |
| D-07 | A v3 `SET(80)` | `APPLIED` | Applies v3 then drains A v4 |
| D-08 | A v2 `ADD(20)` | `DUPLICATE` | Version and payload already applied |
| D-09 | B v2 `ADD(99)` | `CONFLICT` | Same version, different payload |
| D-10 | B v1 `SET(50)` | `DUPLICATE` | Exact redelivery of old event |
| D-11 | A v5 `ADD(-5)` | `APPLIED` | A goes from 90 to 85 |
| D-12 | B v4 `ADD(5)` | `APPLIED` | B goes from 70 to 75 |
| D-13 | A v7 `SET(200)` | `BUFFERED` | Missing A v6 |
| D-14 | A v6 `ADD(5)` | `APPLIED` | Applies v6 then drains A v7 |

**Receipt** classification outcome:

~~~text
received           = 14
appliedOnArrival   = 7
bufferedInitially  = 4
duplicates         = 2
conflicts          = 1
~~~

`appliedOnArrival` counts **7 receipts that triggered at least one application**; `bufferedInitially` counts **4 receipts that had to wait at first** yet were later applied via buffer draining. Hence the count of **applied logical events** is **11**, not 7, and:

\[
14_{\mathrm{delivery}}=
11_{\mathrm{unique\ valid}}+
2_{\mathrm{duplicate}}+
1_{\mathrm{conflict}}
\]

Among the 11 unique events, 4 were initially buffered, yet all 4 applied once gaps filled. **Never add `bufferedInitially` to the applied count as a separate terminal category.**

## 9. Java 17: Applying Per-Key Order Correctly Despite Out-of-Order Delivery

The program simulates per-key processing using `HashMap`/`TreeMap`, `record`, and `Stream API` for reconciliation.

Explicit conventions:

1. Allowed keys are `A`, `B`; **each key's** versions start at 1 and increment by **exactly 1**. This is **the example's** contract; do not apply it verbatim to broker offsets or LSNs.
2. Version 1 must be `SET` to initialize state; `SET` always sets a **non-negative** value.
3. `ADD` can be negative, yet post-update state must remain non-negative, and addition must use `Math.addExact`.
4. Only **one thread** interacts with the engine in the example; concurrent/distributed execution requires proper coordination and state stores.
5. Records arriving before their expected version are **buffered**; once a contiguous chain forms, the engine computes new state **in staging** before committing locally.
6. `applied` records signatures of all applied versions **in the demo batch** to distinguish exact replays from conflicts. In unbounded streaming, history cannot grow infinitely without retention/backend policies.
7. Batch completion is valid only when **all pending buffers are empty** and each key reaches its **target version** from the manifest.

### 9.1. Full Program

Save as **PerKeyOrderingDemo.java** and run with **Java 17 or later**:

~~~java
import java.util.*;
import java.util.stream.Collectors;

public class PerKeyOrderingDemo {
    enum Kind { SET, ADD }
    enum Receipt { APPLIED, BUFFERED, DUPLICATE, CONFLICT }

    record Event(
        String deliveryId, String key, long version,
        Kind kind, long argument
    ) {}

    // Business signature EXCLUDES deliveryId.
    record Command(Kind kind, long argument) {}

    record Versioned(long version, Command command) {}

    record Decision(
        String deliveryId, String key,
        Receipt receipt, int appliedNow
    ) {}

    static final class KeyState {
        long lastVersion = 0L;
        long current = 0L;

        // Full history purely to illustrate dedup in a finite batch.
        final Map<Long, Command> applied = new HashMap<>();
        final NavigableMap<Long, Command> pending = new TreeMap<>();
    }

    static final class Engine {
        private static final int MAX_PENDING_PER_KEY = 100;
        private final Map<String, KeyState> byKey = new TreeMap<>();
        private long totalAppliedEvents = 0L;

        Decision ingest(Event event) {
            if (event == null
                || event.deliveryId() == null
                || event.deliveryId().isBlank()
                || event.key() == null
                || !Set.of("A", "B").contains(event.key())
                || event.version() <= 0L
                || event.kind() == null) {
                throw new IllegalArgumentException("INVALID_EVENT");
            }

            KeyState state = byKey.computeIfAbsent(
                event.key(), ignored -> new KeyState());
            Command cmd = new Command(
                event.kind(), event.argument());

            // Already applied this version: compare signature, do not reapply.
            Command old = state.applied.get(event.version());
            if (old != null) {
                Receipt receipt = old.equals(cmd)
                    ? Receipt.DUPLICATE : Receipt.CONFLICT;
                return new Decision(
                    event.deliveryId(), event.key(), receipt, 0);
            }

            // Already buffered this version: do not add another copy.
            Command buffered = state.pending.get(event.version());
            if (buffered != null) {
                Receipt receipt = buffered.equals(cmd)
                    ? Receipt.DUPLICATE : Receipt.CONFLICT;
                return new Decision(
                    event.deliveryId(), event.key(), receipt, 0);
            }

            // If state kept partial history, this is STALE UNKNOWN,
            // not proof of an exact duplicate.
            if (event.version() <= state.lastVersion) {
                throw new IllegalStateException(
                    "OLD_VERSION_WITHOUT_HISTORY");
            }

            if (state.lastVersion == Long.MAX_VALUE) {
                throw new IllegalStateException(
                    "VERSION_EXHAUSTED");
            }
            long expected = state.lastVersion + 1L;
            if (event.version() > expected) {
                if (state.pending.size() >= MAX_PENDING_PER_KEY) {
                    throw new IllegalStateException(
                        "PENDING_CAPACITY_EXCEEDED");
                }
                state.pending.put(event.version(), cmd);
                return new Decision(
                    event.deliveryId(), event.key(),
                    Receipt.BUFFERED, 0);
            }

            // Version == expected. Gather contiguous versions
            // available in pending without mutating state yet.
            List<Versioned> ready = new ArrayList<>();
            ready.add(new Versioned(event.version(), cmd));
            long cursor = event.version();
            while (cursor < Long.MAX_VALUE) {
                Command next = state.pending.get(cursor + 1L);
                if (next == null) break;
                cursor++;
                ready.add(new Versioned(cursor, next));
            }

            // Compute new state in strict version order.
            long nextValue = state.current;
            for (Versioned entry : ready) {
                Command operation = entry.command();
                if (entry.version() == 1L
                    && operation.kind() != Kind.SET) {
                    throw new IllegalStateException(
                        "FIRST_VERSION_MUST_SET");
                }
                if (operation.kind() == Kind.SET) {
                    nextValue = operation.argument();
                } else {
                    nextValue = Math.addExact(
                        nextValue, operation.argument());
                }
                if (nextValue < 0L) {
                    throw new IllegalStateException(
                        "NEGATIVE_STATE_NOT_ALLOWED");
                }
            }

            // Complete all checks before mutating state.
            long nextTotal = Math.addExact(
                totalAppliedEvents, ready.size());
            state.current = nextValue;
            state.lastVersion = cursor;
            for (Versioned entry : ready) {
                state.applied.put(
                    entry.version(), entry.command());
                state.pending.remove(entry.version());
            }
            totalAppliedEvents = nextTotal;
            return new Decision(
                event.deliveryId(), event.key(),
                Receipt.APPLIED, ready.size());
        }

        long valueOf(String key) {
            KeyState state = byKey.get(key);
            if (state == null) {
                throw new IllegalStateException("MISSING_KEY");
            }
            return state.current;
        }

        long lastVersionOf(String key) {
            KeyState state = byKey.get(key);
            return state == null ? 0L : state.lastVersion;
        }

        int pendingOf(String key) {
            KeyState state = byKey.get(key);
            return state == null ? 0 : state.pending.size();
        }

        long totalAppliedEvents() { return totalAppliedEvents; }
    }

    static Event e(
        String id, String key, long version,
        Kind kind, long argument
    ) {
        return new Event(id, key, version, kind, argument);
    }

    public static void main(String[] args) {
        List<Event> deliveries = List.of(
            e("D-01", "A", 2, Kind.ADD, 20),
            e("D-02", "B", 1, Kind.SET, 50),
            e("D-03", "A", 1, Kind.SET, 100),
            e("D-04", "B", 3, Kind.SET, 70),
            e("D-05", "A", 4, Kind.ADD, 10),
            e("D-06", "B", 2, Kind.ADD, 15),
            e("D-07", "A", 3, Kind.SET, 80),
            e("D-08", "A", 2, Kind.ADD, 20),
            e("D-09", "B", 2, Kind.ADD, 99),
            e("D-10", "B", 1, Kind.SET, 50),
            e("D-11", "A", 5, Kind.ADD, -5),
            e("D-12", "B", 4, Kind.ADD, 5),
            e("D-13", "A", 7, Kind.SET, 200),
            e("D-14", "A", 6, Kind.ADD, 5)
        );

        Engine engine = new Engine();
        List<Decision> decisions = new ArrayList<>();
        for (Event event : deliveries) {
            Decision decision = engine.ingest(event);
            decisions.add(decision);
            System.out.printf(Locale.ROOT,
                "%s %s v%d %s appliedNow=%d%n",
                event.deliveryId(), event.key(),
                event.version(), decision.receipt(),
                decision.appliedNow());
        }

        Map<Receipt, Long> receiptCounts = decisions.stream()
            .collect(Collectors.groupingBy(
                Decision::receipt,
                () -> new EnumMap<>(Receipt.class),
                Collectors.counting()
            ));

        long arrivedAndApplied = receiptCounts.getOrDefault(
            Receipt.APPLIED, 0L);
        long initiallyBuffered = receiptCounts.getOrDefault(
            Receipt.BUFFERED, 0L);
        long duplicates = receiptCounts.getOrDefault(
            Receipt.DUPLICATE, 0L);
        long conflicts = receiptCounts.getOrDefault(
            Receipt.CONFLICT, 0L);
        long appliedEvents = engine.totalAppliedEvents();
        long total = Math.addExact(
            engine.valueOf("A"), engine.valueOf("B"));

        // Verify full batch coverage against target versions.
        boolean completed =
            engine.lastVersionOf("A") == 7L
            && engine.lastVersionOf("B") == 4L
            && engine.pendingOf("A") == 0
            && engine.pendingOf("B") == 0;

        if (!completed
            || deliveries.size() != 14
            || arrivedAndApplied != 7L
            || initiallyBuffered != 4L
            || duplicates != 2L
            || conflicts != 1L
            || appliedEvents != 11L
            || engine.valueOf("A") != 200L
            || engine.valueOf("B") != 75L
            || total != 275L
            || deliveries.size()
                != appliedEvents + duplicates + conflicts) {
            throw new IllegalStateException(
                "RECONCILIATION_FAILED");
        }

        System.out.printf(Locale.ROOT,
            "received=%d appliedEvents=%d"
                + " appliedOnArrival=%d bufferedInitially=%d"
                + " duplicates=%d conflicts=%d%n",
            deliveries.size(), appliedEvents,
            arrivedAndApplied, initiallyBuffered,
            duplicates, conflicts);
        System.out.printf(Locale.ROOT,
            "A lastVersion=%d value=%d pending=%d%n",
            engine.lastVersionOf("A"),
            engine.valueOf("A"), engine.pendingOf("A"));
        System.out.printf(Locale.ROOT,
            "B lastVersion=%d value=%d pending=%d%n",
            engine.lastVersionOf("B"),
            engine.valueOf("B"), engine.pendingOf("B"));
        System.out.println("sum=" + total);
        System.out.println("completion=PASS");
    }
}
~~~

Run:

~~~bash
javac PerKeyOrderingDemo.java
java PerKeyOrderingDemo
~~~

Expected output:

~~~text
D-01 A v2 BUFFERED appliedNow=0
D-02 B v1 APPLIED appliedNow=1
D-03 A v1 APPLIED appliedNow=2
D-04 B v3 BUFFERED appliedNow=0
D-05 A v4 BUFFERED appliedNow=0
D-06 B v2 APPLIED appliedNow=2
D-07 A v3 APPLIED appliedNow=2
D-08 A v2 DUPLICATE appliedNow=0
D-09 B v2 CONFLICT appliedNow=0
D-10 B v1 DUPLICATE appliedNow=0
D-11 A v5 APPLIED appliedNow=1
D-12 B v4 APPLIED appliedNow=1
D-13 A v7 BUFFERED appliedNow=0
D-14 A v6 APPLIED appliedNow=2
received=14 appliedEvents=11 appliedOnArrival=7 bufferedInitially=4 duplicates=2 conflicts=1
A lastVersion=7 value=200 pending=0
B lastVersion=4 value=75 pending=0
sum=275
completion=PASS
~~~

### 9.2. Key Takeaways from the Example

| Component | Meaning | Limitation |
| --- | --- | --- |
| `KeyState` | Separate state per key | In RAM, not checkpointed |
| `lastVersion` | Last contiguously applied version | Valid only because demo source promises contiguous versions |
| `pending` | Commands arriving ahead of expected version | Must bound size and handle gap recovery |
| `applied` | Applied history signatures for exact replay checks | Memory grows with event count |
| `Command` | Business payload excluding delivery ID | Replays with different delivery IDs still compare equal |
| `ingest()` | Rejects replays/conflicts, buffers future, applies ready chain | Single-threaded, no durable atomic commit |
| Staging `nextValue` | Validates arithmetic before mutating state | Does not replace external sink transactions |
| `Engine.totalAppliedEvents()` | Counts logical versions actually applied | Differs from count of `APPLIED` receipts |
| `completion` | Checks target version and empty pending buffers | Needs source manifest/coverage in production |

### 9.3. Why Not Apply in Arrival Order?

Right on the first delivery `D-01`, `A v2` arrives before `A v1`. Applying `ADD(20)` directly to default state 0 yields an invalid temporary value 20. Later, `SET(100)` overwrites it without reproducing history.

The receipt sequence also delivers `A v7 SET(200)` before `A v6 ADD(5)`. Under arrival order, `ADD(5)` yields **205** instead of **200**. That clearly proves **"arrived first" does not mean "apply first."**

### 9.4. What If A v6 Is Still Missing When the Job Ends?

If D-14 is omitted, `A v7` stays pending. Then:

~~~text
A lastVersion=5
A value=85
A pending={7:SET(200)}
completion=FAIL
~~~

Never treat `value=85` as final state through v7. Keep waiting/replaying/recovering version 6, or mark the job **INCOMPLETE/GAP**. Processing "all messages received so far" does not prove all expected versions arrived.

### 9.5. Safety Limits of the Demo Code

- `HashMap`/`TreeMap` are unsafe for concurrent multi-threaded writes to a `KeyState` without synchronization.
- Each `ingest()` stages via a `ready` list in RAM then updates maps; **no atomicity across process crashes**.
- Every applied event stays in `applied` for replay comparisons; unbounded streams need a different retention and idempotency strategy.
- No **real broker, offsets, source commit log, watermarks, CDC snapshots, or durable sinks** exist in the demo.
- The demo has two fixed keys and known batch target versions; real streams have dynamic keys, unbounded streams, or non-contiguous versions.
- `MAX_PENDING_PER_KEY` shows only a **per-key** cap; production also needs global memory/queue limits, buffer overflow workflows, and alerts.
- `CONFLICT` events are counted without mutating state; a production policy might require **halting publication for the entire job** instead of only skipping conflicts.

**Read the example as a lesson on ordering**, not a complete production implementation of CDC, a stream processor, or a transactional state store.

## 10. Multiple Producers and Consumers on the Same Key

### 10.1. Having One Key Does Not Imply One Ordering Authority

Suppose two API services both receive updates for `orderId=O-01`:

~~~text
Producer 1: SET status=PAID
Producer 2: SET status=CANCELLED
~~~

Without an **authoritative version issuer** or state-transition contract, network arrival order at the broker decides the outcome randomly. Hashing both into one partition orders only **appended messages**, without knowing whether `PAID` or `CANCELLED` holds business authority.

Possible solutions:

- CAS/optimistic concurrency at the authoritative update source.
- Versions issued by a single aggregate/entity owner.
- DB transactions followed by CDC reading committed changes.
- A per-entity event log with a clear writer/sequence contract.

### 10.2. Ordering Under Asynchronous Processing

Suppose a consumer sequentially reads:

~~~text
offset 10: A v1 SET(100)
offset 11: A v2 ADD(20)
~~~

and dispatches both to a thread pool. If v2 finishes before v1 and **commits state directly**, per-partition delivery order breaks at the application tier.

To preserve keyed order:

- **Serialize side-effecting updates** per key.
- Or parallelize stateless work (parsing, validation), then **reorder/apply by sequence** before mutating state.
- Or use keyed operators/state backends that enforce ordering.
- Offset acknowledgments must never overtake unpersisted results under checkpoint/ack boundaries.

### 10.3. Repartitioning and Changing Partition Counts

If routing changes from `hash(key) mod 4` to `hash(key) mod 8`, many keys migrate across partitions.

You cannot skip:

1. A stop/drain boundary on old writers or controlled handoff protocol.
2. Migrating `KeyState`, dedup history, and pending buffers to new owners.
3. Ensuring old messages lingering in prior partitions do not arrive **after** newer messages processed in new partitions.
4. Updating partition ownership versions/epochs and fencing tokens if needed.
5. Reconciling post-migration state against sources/checkpoints.

Without such a protocol, one key can be updated **concurrently on two workers**, even though each worker processes its own partition "in order."

## 11. State, Checkpoints, and Retries: Ordering Must Survive Restarts

Per-key ordering must hold across process crashes and message replays.

~~~mermaid
sequenceDiagram
    participant Src as Source / Broker
    participant W as Keyed Worker
    participant S as Sink
    Src->>W: A v2 ADD(20)
    W->>W: State A=120, lastVersion=2
    W->>S: Publish snapshot A=120
    S-->>W: Commit succeeded
    Note over W: Crash before checkpoint/ack
    Src->>W: Replay A v2
    Note over W: Restored state may still be v1
    W->>S: Risk overwriting or adding delta twice
~~~

### 11.1. State Components Requiring Recovery

| Component | Why Needed |
| --- | --- |
| Current value per key | Avoid wrong recomputation from 0 |
| `lastAppliedVersion` or cursor | Detect stale records and expected next version |
| Dedup signatures within required horizon | Prevent replays or detect conflicts |
| Pending out-of-order buffer | Avoid losing already-received future events |
| Source/broker offsets | Know where to resume reading |
| Window/watermark metadata if used | Restore event-time progress |
| Sink output versions/idempotency keys | Retries cause no duplicate effects |

**Partial state recovery** causes corruption: `lastVersion=5` while value is at v3, or value at v5 while pending/versions come from an older checkpoint.

### 11.2. Source Offsets and Application State Must Align

If `A v7` is acked as "received" while it sits only **buffered** in RAM, a crash wipes the buffer and prevents the source from replaying v7.

Use one of these designs:

- Pending buffers and offsets are checkpointed **together**.
- Do not ack past waiting messages, or rely on reliable rewind/replay.
- Persist pending events durably before acking.
- Use a framework providing clear guarantees relating state/checkpoints and sources.

**Reading a message does not equal applying the event.** Distinguish those two progress marks.

### 11.3. Exactly-Once Has a Scope

A framework may advertise "exactly-once state updates" while an external sink only supports **at-least-once append**. Replay can still duplicate external effects.

Define the contract:

- Is output **snapshot/upsert** by `(key,version)` or **delta**?
- Which transactions/unique constraints/idempotency tokens does the sink support?
- Over what scope do state, offsets, and sink checkpoint/commit together?
- If an ACK is lost after sink commit, how does readback guide retries?

Never claim end-to-end exactly-once merely because code has an in-memory `Map<key,lastVersion>`.

## 12. Event Time, Watermarks, and Windowed Results

In streaming, events can arrive **out of event-time order** even while entity UPDATEs maintain proper version order. These are **two distinct problems**:

- **State ordering:** which version of the entity applies first?
- **Windowing:** which business window does an event belong to, and has enough data arrived to emit?

### 12.1. Example of Event Time vs. Arrival

| Event | Event time | Arrival time | Event-time window |
| --- | --- | --- | --- |
| A v10 | 10:04:50 | 10:04:51 | `[10:00,10:05)` |
| B v8 | 10:02:20 | 10:06:00 | `[10:00,10:05)` |
| A v11 | 10:05:10 | 10:05:11 | `[10:05,10:10)` |

By **arrival order**, B v8 arrives after A v11. Yet B v8 still belongs to **window 10:00–10:05** if the contract uses event time.

Never substitute `arrivalIndex` for event time or entity version.

### 12.2. Watermarks Are Not Global Total Order

A **watermark** estimates event-time progress: the system anticipates that events older than a mark **have mostly arrived**, per source/engine policies and capabilities. It governs when to emit or close windows.

Watermarks **do not sort** all messages into a single sequence, nor imply all partitions reached **the same offset**. In multi-partition streams, combined watermarks are often paced by slow or idle partitions according to framework rules.

### 12.3. Late Events and Version Updates

If an UPDATE alters data inside an already-emitted window:

- Retract the old contribution from the **old window** if previously summed.
- Add the new contribution to the new value's proper window.
- Emit a **revision/upsert** by `(key,window,version)` or another retraction protocol.
- If the window closed past `allowed lateness`, route to late-event handling, backfill, or reject per contract.

An algorithm with **correct per-key version order** can still corrupt **windowed aggregates** without event-time and correction management.

### 12.4. Temporal Order vs. Causal Order

Two events with identical timestamps do not prove simultaneous business occurrence, nor which causally precedes the other.

If B depends on A's output, you may need **causal metadata, transaction IDs, or dependency tokens**. Never infer causal order solely from timestamps generated by unsynchronized clocks.

## 13. Per-Key Order Across Batch, Streaming, and Distributed Systems

| Aspect | Finite Batch | Continuous Streaming | Distributed Processing |
| --- | --- | --- | --- |
| **Input scope** | Fixed snapshots, files/ranges | Continuous stream, growing offsets | Multiple partitions/sources |
| **Ordering** | Can sort by `(key,sequence)` if complete | Apply by keyed state/sequence, buffer gaps | Same key requires owner/routing or protocol |
| **Memory** | Sorting may hold entire batch | State and pending need TTL/capacity | State sharded, requires migration |
| **Completion** | All ranges and target versions present | By offset/checkpoint/window; stream has no end | Barrier/checkpoint fan-in |
| **Replay** | Rerun batch; dedup by ID | Restart from checkpoint | Worker failover, rebalance |
| **Cross-key** | Can sort/merge by transaction if source carries metadata | Needs barrier/transaction boundaries | Cross-worker coordination |
| **Backpressure** | Spill/bound chunk/sort memory | Bounded queues, pause source | Throttle hot partitions/network |
| **Verification** | Oracle sort/reduce from raw input | Reconcile state per checkpoint | Compare snapshots/partials per partition |

### 13.1. Batch: Conditional Keyed Sorting

If an entire batch has **reliable per-key versions**, you can write:

~~~java
List<Event> ordered = new ArrayList<>(events);
ordered.sort(
    Comparator.comparing(Event::key)
        .thenComparingLong(Event::version)
);
~~~

Then fold each group by sequence. This is an **illustrative snippet** using the example's `Event`, without handling duplicates, conflicts, or gaps.

**Important:** Sorting does not turn incomplete data into complete data:

- `A v1,A v3` after sorting still lacks `A v2` if the source promises contiguous versions.
- Two differing payloads sharing `(A,v2)` remain a conflict.
- If events mix `SET` and `ADD` across batches, an initial state contract is needed.
- If versions are non-contiguous by design, do not treat every jump as an error.

For large batches, full sorting incurs memory/CPU/I/O cost; use external sort or partition/sort by key as needed.

### 13.2. Streaming: Cannot Wait for the Whole Stream to Sort

Streams have no natural end. To process accurately:

1. Choose/normalize keys.
2. Enforce source ordering or version contracts.
3. Maintain per-key state and track pending gaps.
4. Bound buffer sizes and define gap-timeout policies.
5. Checkpoint state alongside source progress.
6. Emit versioned/idempotent outputs.
7. Manage lateness/windows independently of entity ordering.

**Never turn every out-of-order arrival into an unbounded waitlist**; that trades an ordering bug for an out-of-memory crash.

### 13.3. Distributed: Key Scaling and Hot-Key Handling

A common multi-key scaling layout:

~~~mermaid
flowchart LR
    A["Events"] --> B["Normalize key"]
    B --> C["Partition by key"]
    C --> W0["Worker P0: state keys A,C,..."]
    C --> W1["Worker P1: state keys B,D,..."]
    W0 --> F["Merge / join / window result"]
    W1 --> F
    F --> S["Versioned sink"]
~~~

Hot keys can bottleneck a single worker. If `SET`/`ADD` commands for the same key must stay ordered, you cannot split that key across workers and merge local states arbitrarily.

You can parallelize **stateless** stages before keyed state, or shard subtasks and **commit by sequence**. If business rules only sum associative/commutative deltas with deduplication, partial aggregation works; correctness depends strictly on the operator and preconditions.

## 14. Testing Ordering and Reconciling Results

### 14.1. Per-Key Invariants

For sources guaranteeing contiguous versions starting at 1, after processing through version \(v\):

1. Every version `1..v` of the key has applied **exactly once**.
2. `lastVersion` advances strictly through contiguous versions.
3. No pending versions `<= lastVersion` remain.
4. Exact version/payload replays do not alter state.
5. Same-version conflicts never silently overwrite state.
6. Arithmetic never overflows and invariants hold (e.g., `balance>=0`).
7. Restored post-replay state matches recomputation from valid history.

### 14.2. Delivery Classification Invariant

For the 14-delivery sample after all pending items apply:

\[
N_{\mathrm{received}}=
N_{\mathrm{unique\ applied}}+
N_{\mathrm{duplicates}}+
N_{\mathrm{conflicts}}
\]

\[
14=11+2+1
\]

**Condition:** every delivery is semantically classified once, no invalid records exist outside those categories, and all unique events have applied. If any remain `PENDING`, mark status incomplete and **never treat `bufferedInitially` as a separate terminal category**.

### 14.3. Required Test Suite

| Case | Expected Result |
| --- | --- |
| A v1 then A v2 | Applied in order |
| A v2 arrives before A v1 | Buffered, then drains v1/v2 in order |
| B interleaved among A versions | Does not skew A state |
| Two different interleavings with same per-key order | Identical final keyed state |
| A v2 exact replay | Not double-added |
| A v2 same version, different payload | CONFLICT, never chosen by arrival time |
| Lower version after history expired | STALE/UNKNOWN, never labeled exact duplicate |
| V5 arrives missing v3/v4 | PENDING/GAP, state does not jump |
| Unrecoverable gap | INCOMPLETE/NEEDS_RESYNC, never published as final |
| ADD would make state negative | Halts per contract, state stays uncorrupted |
| ADD overflows `long` | ArithmeticException/failed apply, no silent wraparound |
| Two keys sharing numeric version | No cross-key order inferred |
| Two broker partitions sharing offset number | No global order inferred |
| Competing multi-producers on source | Verify producer/version authority |
| Parallel async on same key | Never commits state out of order |
| Partition increase/rebalance | Safe state migration and ownership locking |
| Crash before checkpoint | Replay does not double-write sink |
| Late event in old window | Handled per watermark/lateness and revision policy |
| Cross-key transfer | Finalized only when transaction/barrier meets invariant |
| Idle partition | Watermarks/lag do not hang forever per engine config |

### 14.4. Property-Based and Differential Testing

A strong test harness can:

1. Generate **per-key ordered command sequences** and compute a sequential oracle.
2. Interleave sequences into varied arrival schedules, optionally injecting replays.
3. Run the engine using per-key versioning.
4. Compare **final per-key state** against the oracle, never just an overall sum.
5. Intentionally inject unclosed gaps, same-version conflicts, invalid records, and overflows; verify **no false completion**.
6. Test post-checkpoint retries and rebalances on distributed engines.

Never compare just `A+B=275` and conclude both states are right: `A=190,B=85` also sums to 275. Reconcile **per key and version**.

## 15. Monitoring Ordering, Latency, and Resources

| Metric | Meaning |
| --- | --- |
| `last_applied_version_by_key` or gap stats | Ordered processing progress within key scope |
| `pending_keys`, `pending_events`, `pending_bytes` | Out-of-order buffer pressure |
| `gap_age_seconds`, `gap_recovery_count` | Lost events vs. delayed source emission |
| `duplicate_count`, `conflict_count`, `stale_count` | Ordering, replay, and version health |
| `source_partition_lag`, `consumer_offset_lag` | Whether workers keep pace with sources |
| `event_time_lag`, `watermark_lag` | Event-time and window progress |
| `state_bytes`, `dedup_history_bytes` | Keyed state and retention footprint |
| `hot_key_update_rate`, `partition_skew` | Signs of an overloaded key/worker |
| `checkpoint_duration`, `recovery_time` | Recoverability |
| `out_of_order_delivery_rate` | Frequency of future versions arriving before expected |
| `sink_version_conflict_count` | Downstream observing inconsistent snapshots/versions |
| `reconciliation_mismatch_count` | Drift from oracle/source snapshots |
| `backpressure_events`, `queue_depth` | Downstream falling behind |

Never emit raw `accountId`/`userId` into high-cardinality metric labels or public logs. Store references/audit queries in access-controlled stores and export aggregates by partition/service.

### 15.1. How Do Backpressure and Ordering Interact?

When a key hits a gap and thousands of future events keep arriving, buffers can swell rapidly. To avoid OOM:

- Cap pending items per key and globally per worker.
- Signal source pause/throttling where supported.
- Spill durably with quotas if necessary.
- Alert when `gap_age` crosses thresholds.
- Never arbitrarily delete acked yet unapplied pending records.

**Backpressure is a resource problem, while a gap is a data-completeness/ordering problem.** Adding heap buys buffer time, yet cannot conjure a missing version back into existence.

### 15.2. Performance Cost of Global Order

Measure together:

- Throughput by partition count and active key count.
- End-to-end latency `eventTime → sink`, p95/p99.
- Wait time at sequencers/barriers/transactions.
- Pending buffer depth and state memory.
- Cross-partition fan-in/checkpoint cost.

Claiming "global order is 10x slower" is unfounded without measuring the specific workload, technology, distribution, and consistency requirements.

## 16. Common Misconceptions

| Misconception | Reality |
| --- | --- |
| "Every event has a timestamp, so we have global order." | Timestamps collide, clocks skew, and event time differs from commit time. |
| "Broker partition order guarantees business order for all keys." | Needs proper producer/version/routing and downstream handling. |
| "Offset P0=100 precedes P1=200." | Offsets compare only within the same partition/stream scope. |
| "A v5 is greater than B v3, so A happened after B." | Entity versions are not comparable across keys. |
| "Hashing by key fixes multi-producer ordering." | Hashing co-locates messages; it doesn't establish who holds sequence authority. |
| "Earlier-received events always apply first." | Out-of-order arrivals and replays require version policies. |
| "ADD commutes, so dedup is unnecessary." | Replays still inflate sums; SET/DELETE are also order-dependent. |
| "Per-key order guarantees two-account transactions." | Needs atomic commits/barriers/transactional semantics. |
| "Global order guarantees readers only see complete transactions." | Ordering does not imply atomic visibility. |
| "Watermarks are a global offset for the stream." | Watermarks track event-time progress, not log offsets. |
| "On a gap, just apply the latest version." | Skips `ADD` commands, corrections, or mandatory state transitions. |
| "A version jump guarantees lost events." | True only when the contract mandates contiguous versions. |
| "Replay is 100% identical to stale." | Stale events may lack historical signatures to prove identical payloads. |
| "Running async after ordered reads preserves order." | Side effects can finish/commit out of order. |
| "Offset checkpoints guarantee exactly-once state/sink." | Needs aligned state recovery, sink idempotency, or transactions. |
| "Expiring dedup state via TTL doesn't affect ordering." | Old replays may look new or lose conflict checks. |
| "One right grand total proves every key is right." | Keys can have offsetting errors; reconcile per key/version. |

## 17. Self-Check

### Questions

1. Distinguish global total order, per-key order, and per-partition order. Can you compare `P0 offset 90` with `P1 offset 140`?
2. Why do `A v3` and `B v3` not reveal which event happened first?
3. Given `A: SET(100), ADD(20), SET(80)`, what is the right result? If you swap the final ADD and SET, what result appears?
4. Do schedules `A1,B1,A2,B2` and `B1,B2,A1,A2` both preserve per-key order? Must they produce the same running aggregate after two deliveries?
5. What extra conditions must hold for `hash(key)` partitioning to preserve end-to-end per-key processing order?
6. Why can two producers writing the same order corrupt state even though the broker keeps partition order?
7. When `A v2` arrives without `A v1`, why must we not apply `ADD(20)` immediately?
8. If `A v7` arrives before `A v6`, what does the example engine do? When is it allowed to apply v7?
9. How does redelivering A v2 with an identical payload differ from A v2 with a different payload?
10. If only `lastVersion=10` is kept without A v2 history, can an arriving A v2 be confirmed as an exact duplicate?
11. If a producer only promises monotonically increasing `version`, can you enforce `nextVersion == lastVersion+1`?
12. A consumer reads sequentially yet processes same-key events via a thread pool. What ordering risk occurs?
13. When snapshotting an entire system across partitions, why is storing only the largest offset insufficient?
14. Why does a transfer transaction between A and B need more than per-key order? Does global order alone solve atomicity?
15. Across the example's 14 deliveries, how many logical events were applied, how many duplicates, and how many conflicts? What are final A and B?
16. If only 13 deliveries arrived, missing D-14, what is A's completion status and why?
17. Event time 10:04 arriving at 10:08 belongs to which event-time window? Do watermarks restore per-key ordering?
18. An event is received and buffered yet unapplied; is it safe to ack the source and hold the buffer only in RAM?
19. When scaling partitions from 4 to 8, why are state migration and fencing critical?
20. List tests and metrics that prove a system neither applies events out of order nor double-counts them.

### Suggested Answers

1. Global order ranks every event in the domain; per-key order orders within each entity; per-partition order follows one partition log. **Never** compare cross-partition offsets directly.
2. Versions are numbered independently per entity; no global relationship exists between those two numbers.
3. **80** in original order; swapping to `SET(100), SET(80), ADD(20)` yields **100**.
4. Both preserve A and B orders; the **running aggregate** after two deliveries can differ if different events/values have applied.
5. Stable same-key routing, producer ordering contract, broker per-partition order, and consumers not reordering post-read side effects.
6. Brokers track append order, not business intent across concurrent writers; source/version authority or concurrency control is needed.
7. There is no initialized state; adding onto 0 misrepresents A's real command chain.
8. **Buffer v7**; apply only after **v6** and all contiguous prior versions have applied.
9. Same payload is **DUPLICATE**; different payload at same version/key is **CONFLICT**, never silently overwritten.
10. **No.** You only know it is stale if version is older without a signature to verify exact content match.
11. **No**, because monotonic increase does not imply contiguity.
12. A task handling a later command can commit before an earlier command, corrupting per-key state.
13. You need processed positions **per partition** or consistent checkpoints/barriers; max offset misrepresents lagging partitions.
14. Transactional atomicity/barriers/cross-key coordination are needed to avoid exposing half a transfer. **Global order does not create atomicity.**
15. **11 unique applied events, 2 duplicates, 1 conflict**; A=**200**, B=**75**, sum=**275**.
16. A is at **version 5**, value **85**, with v7 pending. Without v6, completion through v7 must fail.
17. Belongs to `[10:00,10:05)` by event time; watermarks drive window progress, **not reordering** of same-key versions.
18. **Unsafe** if pending is RAM-only and ack prevents source replay. Persist pending/checkpoints durably or preserve replayability.
19. Keys can switch owners while old/new messages are still in flight; state must migrate, stale writers must be fenced, and sequence preserved.
20. Test interleavings, duplicates, conflicts, gaps, crashes/rebalances, cross-key transactions; monitor pending counts, gap age, duplicates/conflicts, lastAppliedVersion, checkpoints, and per-key reconciliation.

## Key Takeaways

- **Global total order** imposes one common sequence across all events in a domain; **per-key order** preserves operations within each entity. Both carry distinct costs and scopes.
- **Per-partition order can support per-key order** when routing, producer sequencing, consumer processing, and state commits all honor the guarantee. It does not create global order across partitions.
- **Event time, arrival time, entity version, source position, and broker offset** live in distinct semantic domains and cannot substitute for one another.
- For order-dependent updates like `SET`/`ADD`, handle **out-of-order/gaps** explicitly instead of overwriting state by arrival time.
- **Replay, stale, and conflict** are distinct cases; dedup needs proper scope and retention.
- **Per-key ordering is insufficient** for cross-key transactions or synchronized snapshots; use transactions, barriers, or versioning as needed.
- Across **batch, streaming, and distributed processing**, checkpoints, state, pending buffers, watermarks, backpressure, retries, and sink idempotency determine end-to-end correctness.

In **DATA_PROCESSING**, ordering is part of the data and algorithmic contract—not just a log-readability concern. When designing pipelines for **normalization, filtering, transformation, joins, grouping, and aggregation**, always ask: **"Within what scope is order guaranteed?", "Which events truly depend on each other?", and "If a record arrives late, duplicated, or missing, do final state and results remain right?"**
