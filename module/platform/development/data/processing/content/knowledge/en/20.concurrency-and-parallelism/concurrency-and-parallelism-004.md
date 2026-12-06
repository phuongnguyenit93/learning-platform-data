# Data and State Ownership Across Tasks

When a pipeline reads, normalizes, filters, transforms, groups, joins, and aggregates data across **multiple concurrent tasks**, speed may improve, yet correctness no longer depends on individual functions alone. A record could be processed by two threads; two workers could update the same counter; one task could be writing results while another clears state or receives the same event again. Without defining **who owns the data, who is permitted to mutate state, and when ownership is transferred**, results can suffer lost updates, duplication, or non-reproducibility.

In the **Concurrency and Parallelism** chapter of **DATA_PROCESSING**, this lesson establishes a **data ownership / state ownership** contract applicable to Java Collections, the Stream API, batch, streaming, and distributed processing. Topics include safely shareable data, local or keyed state, the *single-writer* principle, inter-task handoff design, the Java Memory Model, backpressure, checkpoints, rebalancing, idempotency, and concurrency testing.

> **Foundational principle:** an immutable object can be read concurrently by multiple tasks; for mutable state, there must be **a proven ownership or coordinated update mechanism**. Running in parallel does not mean every task can freely read and write the same `HashMap` or the same sum variable.

## 1. Data Ownership Differs from Task Ownership

A **task** is an execution unit: a call in a thread pool, a partition consumer, an operator instance, or a sub-job. **Data** consists of records flowing between stages. **State** is accumulated information used to process future records, such as:

| Resource | Example | Can reads be shared? | Who is allowed to write? |
|---|---|---|---|
| Normalized, immutable record | `PaymentEvent` with keys, cents, and `Instant` | Multiple tasks can read safely if properly published | Never mutated in place |
| Reference snapshot table | Versioned immutable `Map<SKU, Price>` | Yes, if values inside are also immutable | Task building a new snapshot before swapping version |
| Per-customer accumulator | `count`, `totalCents` | Snapshots can be produced for other stages to read | Owner of `CustomerKey` or equivalent transaction |
| Deduplication state | `seen(eventId)`, applied outcome | Requires consistent lookup API | Owner of event key or atomic idempotency store |
| Join buffers | Left/right records awaiting a match | Coordinated read/write | Owner of join key/window |
| Checkpoints, offsets, timers | Safe progress watermark of a partition | Exposed for observability/restore | Coordinator or backend with fencing/CAS |
| Sink writes | Keyed/versioned UPSERT of results | Multiple clients may call API | Sink must enforce valid ordering/commit conditions |

**Ownership is not necessarily a fixed physical thread forever.** It is a rule defining **who holds authority to produce valid mutations at a given time and within a given state scope**. Keyed state can move from worker A to B during rescaling; during transfer, both owners must be prevented from writing concurrently or allowing the old worker to overwrite after handoff.

### Four questions for every stage

1. Is the ownership unit a **record**, **entity key**, **window**, **partition**, or **whole job**?
2. Is state **immutable**, **thread-confined**, **shared mutable**, or **durable/distributed**?
3. When a task hands output to the next task, is it passing a **data copy**, an **immutable reference**, or **state-update authority**?
4. If a task crashes after writing output but before checkpointing, **who is responsible for reprocessing** and how do you avoid applying the effect twice?

Merely configuring `threads=8` or calling `parallelStream()` without answering these four questions does not produce a sound concurrent design.

## 2. A Very Easy Lost-Update Bug

Suppose a payment has `amountCents=1000` and two distinct payments each increment the event count for the same customer. Two tasks run concurrently:

```java
import java.util.Map;

// WRONG EXAMPLE: shared HashMap with uncoordinated reads and writes.
Map<String, Long> totals = new java.util.HashMap<>();
totals.put("KH01", 0L);

// Task A and Task B both execute:
long old = totals.get("KH01"); // both may read 0
long next = old + 1000L;       // both compute 1000
totals.put("KH01", next);      // ends at 1000 instead of 2000
```

The bug is not only `HashMap`: even if replaced with `ConcurrentHashMap`, the sequence **`get -> compute -> put`** remains multiple separate steps and does not become an atomic increment. Beyond lost updates, an unsynchronized shared `HashMap` creates **data races**, missing visibility guarantees, and dangerous structural corruption under concurrent operations.

### Interleaving fails silently without throwing an exception

```text
Initial amount: 0

Task A: read total -> 0
Task B: read total -> 0
Task A: compute 0 + 1000
Task B: compute 0 + 1000
Task A: write total = 1000
Task B: write total = 1000

Expected result: 2000
Possible observed result: 1000
```

Even though every write is a valid `long`, the **business invariant** is broken. This bug often fails to reproduce in single-threaded tests, and sprinkling `Thread.sleep` into tests does not prove concurrency correctness.

### Multiple fields forming a single state

For a group, we often need to track simultaneously:

```text
eventCount = 2
totalCents = 2000
lastEventId = "e02"
```

If a task increments `eventCount` before updating `totalCents`, another reader peeking mid-update sees an inconsistent combination. One `AtomicLong` for count and a second `AtomicLong` for total **do not automatically** provide an atomic snapshot of **both**. You need a proper update/snapshot boundary.

## 3. Ownership Contracts by Business Key

In DATA_PROCESSING, grouping, dedup, joins, and windows naturally have **keys**:

| Stage | Suggested key/ownership | Invariant to protect |
|---|---|---|
| Customer totals | `(tenantId, customerId)` | Every contribution for a customer is applied once |
| Order status | `(sourceId, orderId)` | Old revisions do not overwrite newer revisions |
| Event deduplication | `(sourceId, eventId)` within namespace scope | Same event creates no duplicate effects |
| Revenue windows | `(tenantId, customerId, windowStart, windowEnd)` | Same accumulator updated sequentially/consistently |
| Pending join by SKU | `(tenantId, sku, referenceVersion)` | Pending facts match the right version without drops |
| Source checkpoint | `(sourceId, partition)` | Offset never jumps past unconfirmed output |

**Ownership keys must include full namespaces.** If two tenants both have `customerId=42`, hashing by `customerId` alone can both corrupt data merges and leak across shared state. Include tenant in keys, check access controls, and standardize normalization across workers.

### Keyed partitioning

One structural layout:

```text
                       key hash / stable routing
Source -> validate --------------------------------------+
            |                                            |
            +-> owner-0 -> state keys A, D, ...           |
            +-> owner-1 -> state keys B, E, ...           |
            +-> owner-2 -> state keys C, F, ...           |
                         |                               |
                         +--> immutable results ---------+--> sink
```

Events sharing **the same key** are routed to the same owner; independent keys run in parallel. This model is usually easier to reason about than letting every task mutate a single shared map. However:

- Consistent routing only guarantees events **reach the same owner**, not that they arrive in the desired **revision/event-time** order.
- An owner can hold many keys; **one hot key** can still bottleneck it.
- On rescale, hash/owner mappings can shift; state must migrate accurately per key.
- If a business operation updates **two keys at once**, per-key single-writers **do not automatically provide a cross-key transaction**.

## 4. Common State Ownership Models

| Model | How it works | Suitable for | Limitations |
|---|---|---|---|
| **Immutable / copy-on-write** | Each task reads a snapshot and produces new values | Parse, normalize, map/filter, reference snapshots | Copying has cost; large states need efficient structural sharing |
| **Thread confinement** | State is accessed by only one thread | Local accumulators, pipeline workers | Requires routing tasks to the right thread |
| **Single-writer / actor** | One owner processes a key's messages from a queue | Keyed aggregation, dedup, session state | Queues can back up; lacks durability by itself |
| **Lock / synchronized** | Multiple threads share state while locking operations | Simple update sections within one JVM | Lock contention, deadlocks, atomic scope must match |
| **Atomic/CAS per key** | Conditional update by version/predicate | Single per-key state in `ConcurrentHashMap` or DB | No built-in atomicity across multiple keys/sinks |
| **Transactional store** | Durable store supporting ACID/conditional writes | Multi-key invariants, output + checkpoint in same DB | Transaction overhead, isolation, and contention |
| **Partitioned state backend** | Runtime distributes keyed state, checkpoints, rescales | Distributed streaming | Depends on framework, sink, and source contracts |

No single model fits all cases. For a pure `map` stage, sharing immutable events is enough. For summing by `customerId`, one owner/key or local reduction + safe merge works well. For a balance transfer between two accounts requiring sum conservation, transactions or distributed protocols are required; two separate `ConcurrentHashMap.compute` calls are not enough.

## 5. Data Ownership: True Immutability and Aliasing

Java `record`s help declare `final` fields, yet **a record does not automatically make referenced objects deeply immutable**.

Dangerous example:

```java
record UnsafeEnvelope(String eventId, byte[] payload) {}

byte[] bytes = { 1, 2, 3 };
UnsafeEnvelope e = new UnsafeEnvelope("E01", bytes);
bytes[0] = 99;              // The record is mutated indirectly.
e.payload()[1] = 88;       // The receiver also mutates the same array.
```

Similarly, `List.copyOf(items)` only creates an **unmodifiable list view preventing add/remove/replace**, without deep-copying mutable elements inside. If a `Payment` holds a `Map<String,MutableValue>` passed across a task queue, the producer can still mutate it after the consumer reads it.

### Java 17: creating records safe to share

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.List;
import java.util.Objects;

record NormalizedPayment(
    String sourceId,
    String eventId,
    String tenantId,
    String accountId,
    long amountCents,
    Instant eventTime,
    List<String> tags
) {
    NormalizedPayment {
        Objects.requireNonNull(sourceId, "sourceId");
        Objects.requireNonNull(eventId, "eventId");
        Objects.requireNonNull(tenantId, "tenantId");
        Objects.requireNonNull(accountId, "accountId");
        Objects.requireNonNull(eventTime, "eventTime");
        Objects.requireNonNull(tags, "tags");
        if (amountCents < 0) {
            throw new IllegalArgumentException("Negative amount");
        }
        // Safe only because String elements are immutable.
        tags = List.copyOf(tags);
    }
}
```

`String`, `Instant`, and `BigDecimal` are immutable types suitable for sharing once validated. For byte arrays, defensively copy on construction and return:

```java
import java.util.Arrays;
import java.util.Objects;

final class ImmutablePayload {
    private final byte[] content;

    ImmutablePayload(byte[] source) {
        this.content = Objects.requireNonNull(
            source, "source"
        ).clone();
    }

    byte[] copyBytes() {
        return content.clone();
    }

    int size() {
        return content.length;
    }
}
```

Once immutable data is constructed, each stage should **create a new record** for transformed fields rather than mutating source objects another task may be reading. For large payloads, copying incurs overhead: read-only buffers, reference counting, or strictly managed ownership transfer can be used, provided you can prove the sender no longer mutates and the receiver does not read freed resources.

## 6. Java Memory Model: Visibility Safety Is Not Atomicity

Within a JVM, the **Java Memory Model (JMM)** defines how reads and writes across multiple threads are observed. Without proper synchronization relationships, thread B is not guaranteed to observe thread A's updates in the expected order.

Common mechanisms:

- `final` supports immutable value construction and safe publication under JMM rules, but does not freeze mutable referenced objects.
- `volatile` guarantees visibility and certain ordering for single reads/writes, **without** making `count++` atomic.
- `synchronized` and `Lock` guard groups of operations within a critical section.
- `AtomicLong`, `AtomicReference`, and CAS provide atomic operations on a single cell/condition, not multi-object invariants by default.
- Concurrent queues and `ExecutorService` provide handoff/publication mechanics across threads; producers must still avoid mutating payloads after submission.
- `Future.get()` or compatible completion hooks let callers wait for task completion; **waiting for completion** does not prove external sinks durably committed.

### `volatile` does not fix lost updates

```java
class WrongCounter {
    volatile long count;

    void increment() {
        count++; // Read -> add -> write; not atomic.
    }
}
```

If you only need a counter independent of other fields, `AtomicLong.incrementAndGet()` fits. If you must update **both count and amount together**, swap an immutable state via CAS, a critical section, or a single owner.

**Specifically in pipelines:** a task seeing the latest `amount` does not mean the corresponding output effect reached the sink. Memory consistency and transactional durability are two distinct problems.

## 7. Stream API: Parallelizing Pure Transformations

A side-effect-free `map/filter` stage is typically easiest to parallelize:

```java
import java.util.List;

List<NormalizedPayment> source = List.of(/* immutable events */);

List<NormalizedPayment> eligible = source.parallelStream()
    .filter(p -> p.amountCents() > 0)
    .map(p -> new NormalizedPayment(
        p.sourceId(), p.eventId(),
        p.tenantId(), p.accountId(),
        p.amountCents(), p.eventTime(), p.tags()
    ))
    .toList();
```

`filter` and `map` above only read inputs and produce outputs; they mutate no shared maps or counters. Still, never assume `parallelStream` is automatically faster: task creation, source splitting, result merging, memory traffic, and contention can cost more than processing each element.

### Wrong: side effects inside `forEach`

```java
import java.util.HashMap;
import java.util.Map;

Map<String, Long> totals = new HashMap<>();

// WRONG when executed concurrently against a plain map:
source.parallelStream().forEach(p -> {
    long old = totals.getOrDefault(p.accountId(), 0L);
    totals.put(p.accountId(), old + p.amountCents());
});
```

This suffers from both `HashMap` data races and lost updates. Changing `forEach` to `forEachOrdered` restricts parallel execution in part of the pipeline, yet **is not a clear ownership design** and typically defeats parallel speedups.

### Better: reduction via a collector with a combiner

```java
import java.util.Map;
import java.util.stream.Collectors;

record PaymentGroup(String tenantId, String accountId) {}

Map<PaymentGroup, Long> byAccount =
    source.parallelStream().collect(
        Collectors.toMap(
            p -> new PaymentGroup(p.tenantId(), p.accountId()),
            NormalizedPayment::amountCents,
            Math::addExact
        )
    );
```

The collector obeys `Stream.collect` contracts to accumulate and combine branch results; no threads concurrently mutate an external `HashMap`. With `long`, `Math.addExact` catches overflow instead of silently wrapping around. Map iteration order may vary; if stable output ordering is required, sort by key after aggregation.

**Important precondition:** the source is already normalized, filtered, and **replays deduplicated by event identity** if each event counts once. The `toMap` collector above **does not automatically dedup** duplicate events. Two valid payments with distinct event IDs on the same account should both contribute; one event delivered twice must be deduplicated in the proper scope.

## 8. Associativity, Commutativity, and Reduction Order

When splitting an aggregation across tasks and merging, the combiner must satisfy suitable properties:

| Operation | Can split then merge? | Notes |
|---|---|---|
| Integer `COUNT` | Yes, if partitions do not double-count | Needs replay protection, overflow checks |
| Integer-cents `SUM` | Yes, if range suffices and elements count once | `Math.addExact` detects overflow |
| `MIN/MAX` over valid values | Yes | `null`, NaN, and tie-break policies must be explicit |
| Arithmetic mean | Merge **(sum,count)** then divide | Never take unweighted average of averages |
| Exact distinct | Merge identity sets or exact equivalent | Summing per-partition distinct counts fails when keys overlap |
| Top-K | Can merge candidates with right algorithm | Must address tie-breaking and updates |
| Exact median/percentile | Usually cannot merge from arbitrary small scalars | Needs full distribution, specialized structure, or approximation |
| `SET` then `MULTIPLY` updates | **Cannot** reorder arbitrarily | Must preserve revision/transition order |

**Floating-point addition** has rounding error: `(a+b)+c` can differ from `a+(b+c)` in `double`. Running the same data with different thread counts can change the last digits. For counts/money requiring exactness, use integer cents, `BigInteger`/`BigDecimal`, or suitable representations; for `double` measurements, bound errors and use numerically stable algorithms where needed.

### Local aggregation and merge

```text
Task A -> {KH01: 1000, KH02: 2000}
Task B -> {KH01: 3000, KH03: 4000}
                     |
                     v
          merge by SAME key:
          {KH01: 4000, KH02: 2000, KH03: 4000}
```

When merging, designate **one owner of the final output** so two tasks never publish the same group as two independent totals. Chunk partial aggregates can be persisted and merged, provided partials carry stable keys; replaying a chunk and merging its partial twice still corrupts results despite addition being associative.

## 9. Java 17: One State Owner per Shard

The complete example below simulates **append-only payment data**, where each event belongs to **one account**. Events are routed by `AccountKey(tenantId,accountId)` to one of several **single-threaded executors**. Each executor owns an isolated `ShardState`; tasks for the same account run **sequentially** on the same executor. Accounts in different shards run in parallel.

Features:

- **Immutable input/output records**, never exposing references to internal mutable `Map`s.
- **Count and total cents counters** guarded by `Math.addExact`.
- **Applied-event tracking** by `(sourceId,eventId)` **per account**, checking replays and conflicting amounts.
- **Bounded queue** per owner; rejects explicitly when full.
- `CompletableFuture` delivers computation results to the caller; **makes no durable sink commit guarantee**.

This is a **single-process JVM pattern illustrating ownership**, not a distributed exactly-once engine.

### 9.1. A compilable Java 17 example

```java
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.RejectedExecutionException;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

record AccountKey(String tenantId, String accountId) {}
record EventKey(String sourceId, String eventId) {}

record Payment(
    String tenantId,
    String accountId,
    String sourceId,
    String eventId,
    long amountCents
) {
    AccountKey key() {
        return new AccountKey(tenantId, accountId);
    }
}

record AccountTotals(long eventCount, long totalCents) {}
record ApplyOutcome(
    boolean appliedNow,
    AccountKey key,
    AccountTotals totals
) {}

public final class KeyedOwnershipExample {
    // Only the owning thread may access its ShardState.
    private static final class ShardState {
        private final Map<AccountKey, AccountTotals> accounts =
            new HashMap<>();
        private final Map<AccountKey, Map<EventKey, Long>> seen =
            new HashMap<>();

        ApplyOutcome apply(Payment p) {
            AccountKey key = p.key();
            EventKey eventKey = new EventKey(
                p.sourceId(), p.eventId()
            );
            Map<EventKey, Long> known = seen.get(key);
            Long oldAmount = known == null
                ? null : known.get(eventKey);

            AccountTotals current = accounts.getOrDefault(
                key, new AccountTotals(0L, 0L)
            );
            if (oldAmount != null) {
                if (oldAmount.longValue() != p.amountCents()) {
                    throw new IllegalStateException(
                        "Same event identity with conflicting amount"
                    );
                }
                return new ApplyOutcome(false, key, current);
            }

            // Compute both fields BEFORE mutating state.
            AccountTotals next = new AccountTotals(
                Math.addExact(current.eventCount(), 1L),
                Math.addExact(current.totalCents(), p.amountCents())
            );

            if (known == null) {
                known = new HashMap<>();
                seen.put(key, known);
            }
            known.put(eventKey, p.amountCents());
            accounts.put(key, next);
            return new ApplyOutcome(true, key, next);
        }
    }

    private final ThreadPoolExecutor[] owners;
    private final ShardState[] shards;

    public KeyedOwnershipExample(
            int ownerCount, int maxQueuedPerOwner) {
        if (ownerCount <= 0 || maxQueuedPerOwner <= 0) {
            throw new IllegalArgumentException("Positive limits required");
        }
        owners = new ThreadPoolExecutor[ownerCount];
        shards = new ShardState[ownerCount];
        for (int i = 0; i < ownerCount; i++) {
            shards[i] = new ShardState();
            owners[i] = new ThreadPoolExecutor(
                1, 1, 0L, TimeUnit.MILLISECONDS,
                new ArrayBlockingQueue<>(maxQueuedPerOwner),
                new ThreadPoolExecutor.AbortPolicy()
            );
        }
    }

    private static void validate(Payment p) {
        if (p == null || p.tenantId() == null
                || p.tenantId().isBlank()
                || p.accountId() == null
                || p.accountId().isBlank()
                || p.sourceId() == null
                || p.sourceId().isBlank()
                || p.eventId() == null
                || p.eventId().isBlank()
                || p.amountCents() <= 0) {
            throw new IllegalArgumentException("Invalid payment");
        }
    }

    public CompletableFuture<ApplyOutcome> submit(Payment p) {
        validate(p);
        int shardId = Math.floorMod(
            p.key().hashCode(), owners.length
        );
        CompletableFuture<ApplyOutcome> result =
            new CompletableFuture<>();
        try {
            owners[shardId].execute(() -> {
                try {
                    result.complete(shards[shardId].apply(p));
                } catch (RuntimeException error) {
                    result.completeExceptionally(error);
                }
            });
        } catch (RejectedExecutionException fullOrClosed) {
            // Event not admitted. Caller must retry/throttle.
            result.completeExceptionally(fullOrClosed);
        }
        return result;
    }

    public void shutdown() {
        for (ThreadPoolExecutor owner : owners) {
            owner.shutdown();
        }
    }

    public static void main(String[] args) {
        KeyedOwnershipExample pipeline =
            new KeyedOwnershipExample(2, 128);
        try {
            var a = pipeline.submit(
                new Payment("T1", "KH01", "GW", "e1", 1000L)
            );
            var b = pipeline.submit(
                new Payment("T1", "KH01", "GW", "e2", 2000L)
            );
            var replay = pipeline.submit(
                new Payment("T1", "KH01", "GW", "e2", 2000L)
            );

            if (!a.join().appliedNow()
                    || !b.join().appliedNow()
                    || replay.join().appliedNow()
                    || replay.join().totals().eventCount() != 2
                    || replay.join().totals().totalCents() != 3000L) {
                throw new AssertionError("Ownership/dedup failed");
            }
        } finally {
            pipeline.shutdown();
        }
    }
}
```

### 9.2. Why does a single-threaded owner make logic easier to prove?

- Calls to `apply` for the **same shard** execute sequentially; internal `HashMap`s are never mutated by multiple owner threads concurrently.
- Routing hashes **the same `AccountKey`**, so all events for one account hit the same shard within a fixed-owner run.
- Returned `ApplyOutcome` and `AccountTotals` are **immutable**, preventing consumers from obtaining and mutating internal `Map`s.
- `Math.addExact` surfaces overflow **before mutating count/total**.
- The finite `ArrayBlockingQueue` and `AbortPolicy` reject under overload. **Never use `CallerRunsPolicy`** in a single-owner pattern: letting a producer abruptly run `apply` on the calling thread breaks single-thread ownership.
- The caller receives a completed `CompletableFuture` only after the operator finishes computing. If the queue rejects, the future completes exceptionally and the event **was never admitted**; the caller retains input ownership to retry, durably log, or fail safely.

### 9.3. Guarantees this example does **NOT** provide

1. `HashMap`/`seen` live only in RAM; restarts lose state, so replays can re-apply. Durable checkpoints/idempotency are required when needed.
2. The queue bounds **queued task count** only, excluding active tasks, payload byte sizes, or in-flight results.
3. Shard count is fixed per run; changing `ownerCount` alters routing. Using record `hashCode` is for demo routing—**never use it directly as a durable partition protocol across JVMs, versions, or rescales** without a versioned hash contract.
4. Code does not handle updates/DELETEs, out-of-order revisions, event-time windows, or two independent events sharing an event ID across **two accounts**. The example contract scopes identity to `(tenantId,accountId,sourceId,eventId)`.
5. `CompletableFuture.join()` signals completion **in RAM**, not committed output or source checkpoints.
6. Tasks for the same key sent by **two concurrent producers** serialize in executor submission order, which is **not necessarily** source commit, revision, or event-time order.
7. Writing `seen` and `accounts` maps is not crash-safe transactional. Fatal errors like OOM or process death between updates are unhandled; production needs a checkpointed/transactional state backend with proper recovery.
8. There is no `seen` cleanup; in unbounded streaming, state grows forever without TTL or durable idempotency policies.

## 10. Handoff: When Does Ownership Transfer?

A pipeline typically spans multiple stages:

```text
Source reader
     |
     | handoff immutable event + provenance
     v
Validation / normalization (stateless workers)
     |
     | handoff canonical event
     v
Partition by key
     |
     | transfer responsibility: queue admission
     v
Keyed state owner
     |
     | immutable result / changelog entry
     v
Sink writer + durable acknowledgment
     |
     | confirmation
     v
Checkpoint/progress coordinator
```

**Passing an in-RAM reference does not transfer durable responsibility.** Once a source pushes an event into an in-RAM queue, if the worker crashes the queue is lost; if the source already acked/deleted the event without replayability, data is lost.

Handoff contracts should define:

| Boundary | Sender commits to | Receiver commits to |
|---|---|---|
| Reader → validator | Event carries source position & ID, replayable | Classify valid/invalid |
| Validator → keyed owner | Immutable normalized event; complete key | Admit per capacity/backpressure, no double-apply |
| Keyed owner → sink | Output carries result key/version and provenance | Idempotent/transactional write, receipt per contract |
| Sink → checkpoint | Receipt proves only committed portion | Advance frontier only over safe inputs |

### Update authority and read authority are not the same

A dashboard task may need to read per-customer totals. Never grant it a reference to `ShardState.accounts`. Instead, the owner returns an immutable `AccountTotals` or a versioned snapshot. For consistent reads across multiple accounts, use a **snapshot barrier/transaction**; sequential snapshot calls across two owners can reflect two different points in time.

## 11. `ConcurrentHashMap`, `compute`, and Atomicity Limits

When state must be shared in-JVM, `ConcurrentHashMap` supports atomic updates **per individual key**:

```java
import java.util.concurrent.ConcurrentHashMap;

record Counts(long events, long cents) {}

final class ConcurrentAccountCounters {
    private final ConcurrentHashMap<String, Counts> counters =
        new ConcurrentHashMap<>();

    void accept(String accountId, long amountCents) {
        if (accountId == null || accountId.isBlank()
                || amountCents < 0) {
            throw new IllegalArgumentException("Invalid input");
        }
        counters.compute(accountId, (key, previous) -> {
            Counts old = previous == null
                ? new Counts(0L, 0L) : previous;
            return new Counts(
                Math.addExact(old.events(), 1L),
                Math.addExact(old.cents(), amountCents)
            );
        });
    }
}
```

Within **one account key**, the `compute` callback is coordinated to replace the value atomically per `ConcurrentHashMap`'s contract. However:

- This code **does not dedup `eventId`**: calling with the same event adds twice.
- Callbacks must not perform slow/blocking I/O or external sink calls; holding bin/key locks causes contention and deadlock risks.
- `compute` on key A and `compute` on key B **do not form a joint transaction**.
- Reading `entrySet()` while writers mutate can observe a **non-point-in-time picture**.
- A `ConcurrentHashMap<String,Long>` using `get` then `put` still loses updates. **You must pick the right atomic operation.**

### `LongAdder` is not the answer for every metric

`LongAdder` is helpful for high-contention counters, yet calling `sum()` while threads are updating is not an atomic snapshot of concurrent changes; nor does it keep `count` and `total` mutually consistent. Use it for **operational metrics** rather than payment accounts needing strict transactions, idempotency, and auditing.

## 12. Multi-Key Invariants: Local Locks Are Not Enough

Suppose we transfer 500 cents from account A to B:

```text
Before: A=1000, B=2000
After:  A=500,  B=2500
Invariant: A+B = 3000
```

If A belongs to owner-0 and B belongs to owner-1:

```text
Owner-0: A -= 500   (succeeded)
        --- CRASH ---
Owner-1: B += 500   (never ran)
```

Each owner updated its own account properly, yet the **overall transaction** failed. Solutions depend on requirements:

1. **Database transaction** covering both accounts with appropriate isolation.
2. **Immutable ledger** with transaction IDs; build projections with idempotency, debit/credit reconciliation, and explicit compensation.
3. **Saga/orchestration** for distributed systems lacking shared transactions; embrace and manage intermediate states/compensation.
4. **Co-location** of keys that must mutate atomically into the same transaction scope, where problem semantics allow and prove it.

That is why **invariant boundaries** must be defined before choosing partition keys. Never assume "one owner per account" suffices for multi-account business rules.

## 13. Batch: Partition Work, Then Merge by Contract

In finite batches, a source can be split by file/chunk across independent tasks:

```text
Immutable snapshot
    |
    +--> Chunk 0 -> transform, validate -> partial aggregates
    +--> Chunk 1 -> transform, validate -> partial aggregates
    +--> Chunk 2 -> transform, validate -> partial aggregates
                                      |
                                      v
                           deterministic merge by key
                                      |
                                      v
                          verify and publish final output
```

To stay safe:

- **Source snapshot/cutoff must be frozen**, with clear chunk ranges/keys; workers must never treat a mutating file as a fixed snapshot.
- **Each task owns its chunk's temporary output**; never concurrently mutate a shared output file without a synchronization protocol.
- **Partials carry stable keys** `(runId,chunkId,groupKey)` so chunk retries do not append effects a second time.
- **Merge by key with valid combiners**: COUNT/SUM in matching units; average via sum and count; distinct via identity, never unconditionally summing distinct counts.
- **Publish job output only** once all required chunks confirm, rejected branches reconcile, and errors follow the contract.
- If chunks finish out of order, **checkpoints advance only across contiguous confirmed ranges** or record per-chunk markers independently—never advance to the highest offset while skipping missing chunks.

### Avoid aliasing across chunks

If `List.subList` creates a view over a mutable `ArrayList`, one thread modifying the backing list while another reads a chunk causes inconsistent data. Freeze the source, use immutable snapshots, or copy appropriately. Avoid running `Stream` over concurrently modified collections lacking explicit concurrency contracts.

## 14. Streaming: Keyed State, Windows, and Join Ownership

Streaming introduces **time and state lifecycle** concerns:

| State | Owner should be keyed by | Must also check |
|---|---|---|
| Window sum | `(tenant,key,windowStart,windowEnd)` | Event time, watermark, allowed lateness, updates/retractions |
| Seen event set | Event identity namespace | Replay retention, consistency between state and sink |
| Entity revision | `(sourceId,entityId)` | Full after-image vs. delta/patch, tombstones/version fencing |
| Stream join buffers | Join key and window/time interval | Both sides meet same owner, match multiplicity, cleanup expiration |
| Session state | Session key and boundaries | Late events can merge two sessions |

**Key routing does not mean event-time ordering.** An owner may receive a 10:06 event followed by a 10:03 event. For deduplicated append-only addition, arrival order might not alter the final sum; for windows, arrival relative to the **watermark** determines expiration. For changelog revisions, compare authoritative revisions/log positions—never treat "last arrived" as latest.

### Window state and ownership transfer

If an operator emits INITIAL at watermark `10:05` while allowing late updates until `10:07`, the window owner must retain the accumulator to apply late events. On rescale, timers, watermark-relevant state, and emission versions must migrate with the accumulator. If worker B takes over the key after A emitted without migrating state, B can recompute from 0 or re-emit INITIAL, corrupting totals.

### Two-stream joins

When joining orders and payments by `orderId`, both sides must meet the same join owner or a backend supporting compatible lookups/transactions. If an order arrives after its payment, the pending payment must not expire before the event-time match window closes. For N:M joins, output pair count also depends on `L(k)×R(k)`; single-owner prevents races, **not** cardinality errors.

## 15. Distributed: Leases, Epochs, and Fencing on Owner Changes

Within one JVM, a `ThreadPoolExecutor` can guard a shard. Across a cluster, key/partition ownership requires a **handoff protocol**:

```text
Epoch 7: worker A owns partition P
  -> A checkpoints state + offset
  -> coordinator reassigns partition P
Epoch 8: worker B restores state + offset, becomes owner

Worker A may still be alive though partitioned/slowed by network.
If A writes to sink after B took epoch 8 -> stale write.
```

A **fencing token** (*epoch/generation*) incremented on every ownership grant lets sinks/state stores reject stale-owner operations:

```text
conditionalWrite(
    partition=P,
    ownerEpoch=8,
    outputKey=(P,windowId),
    resultVersion=12
)

Sink accepts only if epoch/version is valid
according to the persisted contract.
```

**Lease expiration** alone is insufficient if the old worker pauses and wakes up still believing it is owner. The old worker must be **fenced at the authoritative write target**, not merely via an in-RAM `isLeader` flag.

### Rescaling and partition consistency

- Use a stable, versioned routing/key-group algorithm; `hashCode() % workerCount` is for demos, not a durable cross-restart restore protocol.
- At handoff, a key's state must move to the exact new owner along with source progress, dedup markers, window timers, and versions.
- Across independent source partitions, do not assume global order; checkpoints may be **offset vectors**.
- Changing key normalization can shift partition owners and orphan old state if un-migrated.
- Broadcast reference snapshots must share the same version across workers so joins and enrichments stay consistent.

### Hot keys and resource fairness

An extremely hot account can slow one owner while others sit idle. Increasing worker count does not help if the key still routes to one owner. You may need:

- Splitting by subkey for **associative** aggregations, then merging accurately.
- Enforcing per-key, per-tenant, byte, and backlog quotas; applying upstream backpressure.
- Local pre-aggregation if each event contributes once and the merge operation is valid.
- Avoiding state sharding where invariants demand **per-entity ordering or transactions**.

A balance transfer or sequential patch must never be arbitrarily sharded across multiple owners just to boost throughput.

## 16. Acks, Retries, Checkpoints, and Ownership Under Failures

**Execution authority** and **durable result publication authority** must be designed together. A task may:

```text
1. Receive event E
2. Update keyed state
3. Emit output R
4. Sink commits R
5. Save checkpoint/offset
```

If a crash occurs between (4) and (5), the source replays E. If state/checkpoint also restores to before E, E can be reprocessed. Therefore:

- Retain **stable `eventId` / `resultKey` / output version**.
- Use an **idempotent/transactional** sink or checkpoint protocol integrated with the sink.
- Distinguish `Task completed` from `Sink durably acknowledged`.
- **Never ack the source merely because an event entered an in-RAM queue** or its computation future completed.
- When sink commit outcome is unknown after a timeout, retry using the idempotency key or query commit status; never guess "not written."
- Advance checkpoints only past data whose outputs or mandatory reject paths are durably confirmed.

### Failures and remaining responsibilities

| Failure point | What owner/source must do | What must NEVER happen |
|---|---|---|
| Queue full | Hold event for retry, apply backpressure, or fail explicitly | Drop event and ack |
| Task rejected | Do not treat event as admitted to keyed state | Advance offset anyway |
| State overflow | Raise error and avoid committing partial update | Wrap `long` to bogus value |
| Worker crash | Restore state/offset properly, replay | Start with empty map and treat all replays as new |
| Sink timeout | Idempotent retry / inspect commit marker | Append unkeyed duplicate effect |
| Coordinator assigns new owner | Fence old owner at sink/backend | Trust old owner to stop immediately on its own |
| Late event after cleanup | Follow late/correction/backfill policy | Spin up a fresh zeroed old window and append new total |

**End-to-end exactly-once** is a verified property of an entire source–state–sink scope, not a default feature of `synchronized`, `ConcurrentHashMap`, `CompletableFuture`, or any framework simply because it has checkpoints.

## 17. Backpressure and Bounded In-Flight Work

Even with safe state ownership, unbounded queues can exhaust JVM RAM. Each owner needs:

| Limit | Example | What it protects |
|---|---|---|
| `maxQueuedPerOwner` | 128 waiting tasks | Prevents queue bloat |
| `maxInFlightOutputs` | 256 results awaiting sink ack | Prevents overloading sink |
| `maxQueuedBytes` | 64 MiB payload | Stops a few huge elements from exhausting memory |
| `maxStateKeys` | 200,000 keyed states/worker | Protects state backend |
| `maxPendingJoinPerKey` | 1,000 buffered records | Stops one key from monopolizing buffers |
| `stateRetention` | Per window/watermark or replay SLA | Timely eviction instead of unbounded retention |
| `taskTimeout` / `maxRetryAge` | Per SLA and failure class | Stops infinite retry waits |

In the `ThreadPoolExecutor` example, `AbortPolicy` throws `RejectedExecutionException` when the queue is full or the executor is stopped. The caller gets a failed future, yet the source must know **which events were never admitted**. **Never** catch all exceptions and return `SUCCESS` or save checkpoints; that breaks data completeness.

**Queue-depth counts** do not reflect running tasks; **byte quotas** cannot be inferred from record counts when payload sizes vary. With async sinks, every result must track who owns retry responsibility until a durable ack arrives.

## 18. Reconciliation and Monitoring Ownership

Design metrics around **worker/shard/partition/contract version**, avoiding individual `eventId`s as labels:

| Metric | Usage |
|---|---|
| `keyed_owner_assignments` / `owner_epoch` | Track ownership grants, detect split-brain owners |
| `keys_per_shard` | State distribution across owners |
| `hot_key_processing_lag` | Detect bottlenecked keys |
| `queue_depth` / `queued_bytes` | Backpressure and buffer budgets |
| `inflight_count` / `sink_ack_lag` | Computed work not yet durably persisted |
| `state_entries` / `state_bytes` | Capacity and TTL/cleanup tracking |
| `duplicate_attempts` / `identity_conflicts` | Replays and ID conflicts |
| `revision_stale_count` | Out-of-order changes |
| `fenced_stale_writes` | Old owners attempting writes after revocation |
| `checkpoint_duration` / `restore_failures` | Recovery health |
| `repartitioned_keys` | Scale of state migration |
| `reconciliation_mismatches` | Compare results against finalized batches |

### Checking invariants at the right grain

For the append-only payment model in the Java example:

```text
acceptedUniqueEventCount =
    sum of eventCount across accounts in the same snapshot

acceptedUniqueAmountCents =
    sum of totalCents across accounts in the same snapshot

deliveryAttempts =
    acceptedAttempts + replayAttempts + invalidAttempts
    + rejectedBeforeAdmissionAttempts + conflictAttempts
    (when branches are disjoint, at the same cutoff)
```

If events can switch accounts or update amounts, an append-only additive model cannot be used; old contributions must be retracted and new ones added atomically. Reconciliation must also distinguish **delivery attempts** from **unique business events**.

With multiple workers, reading individual owners at different times does not form a **job-wide consistent snapshot**. Use checkpoint barriers/versions/cutoffs or backend snapshot mechanisms when comparing against recomputation.

## 19. Concurrency and Ownership Test Matrix

Passing a single-threaded test does not mean a parallel pipeline is safe. Test across **task ordering, ownership transfers, crashes, and high load**.

| Case | How to trigger | Expectation |
|---|---|---|
| Two events same key | Two producers submit concurrently | No lost updates; accurate count and amount |
| Two different keys | Submit across shards | Processed in parallel; no state mixing |
| Same account ID across tenants | `T1/KH01` and `T2/KH01` | Never merged together; no data leakage |
| Replay same event | Re-send identical identity and payload | Never counted a second time |
| Same ID different payload | Same identity, different amount | Reports `CONFLICT`; never picks later arrival |
| Shared mutable array | Producer mutates payload after handoff | Prevented via immutable copy/ownership contract |
| Lost-update race | Multi-threaded `get-put` on shared map | Test/analysis exposes risk and fixes properly |
| Single-key atomicity | Concurrent `compute` on same key | No key lost update, though dedup checked separately |
| Multi-key invariant | Transfer A→B across two owners | Transaction/compensation preserves total |
| Queue full | Push more events than capacity | Clean rejection; input retains retry ownership |
| Executor shutdown | Submit events after shutdown | Controlled failure; no false ack |
| Task overflow | `long` sum exceeds range | Refuses to write corrupt state |
| Hot key | Majority of events hit one key | Lag/quotas observed; no dropped data |
| Out-of-order same key | Revision 3 before revision 2 | Sequential owner needs version guard to decide right |
| Late event/window | Old event time after watermark | Handled per allowed lateness/correction |
| Two-source join | Both sides arrive staggered | State meets on same key; no missed valid matches |
| Slow worker A after rescale | A writes after B gets new epoch | A's write is fenced |
| Crash after sink commit | Checkpoint not persisted, source replays | Sink avoids double effect |
| State restore | Replay from older offset | Dedup/revision/window state restores cleanly |
| Parallel reduction | Run same data at varying parallelism | Cents/count match regardless of interleaving |

### Example test for the reduction stage

```java
import java.time.Instant;
import java.util.List;
import java.util.Map;
import java.util.stream.Collectors;

List<NormalizedPayment> input = List.of(
    new NormalizedPayment(
        "GW", "e1", "T1", "KH01", 1000L, Instant.EPOCH, List.of()
    ),
    new NormalizedPayment(
        "GW", "e2", "T1", "KH01", 2000L, Instant.EPOCH, List.of()
    ),
    new NormalizedPayment(
        "GW", "e3", "T2", "KH01", 3000L, Instant.EPOCH, List.of()
    )
);

Map<PaymentGroup, Long> parallelSums = input.parallelStream()
    .collect(Collectors.toMap(
        p -> new PaymentGroup(p.tenantId(), p.accountId()),
        NormalizedPayment::amountCents,
        Math::addExact
    ));

if (parallelSums.get(new PaymentGroup("T1", "KH01")) != 3000L
        || parallelSums.get(new PaymentGroup("T2", "KH01")) != 3000L
        || parallelSums.size() != 2) {
    throw new AssertionError("Parallel reduction changed totals");
}
```

This check verifies keyed aggregation on a small set; it **does not** prove distributed partitioning, checkpoints, idempotent sinks, or real-pipeline races. Stress-test with many workers, repeat with varied arrival orders, change partition mappings, inject crashes, and compare against a **batch reference on the same snapshot/cutoff**.

## 20. Pre-Production Design Checklist

1. **Which data is immutable?** Are arrays, collections, or mutable objects hidden inside records shared across threads?
2. **What is the unit of state ownership**—key, window, partition, task, or multi-key transaction? Are namespaces/tenants explicit?
3. **Does only one owner hold write authority at a time?** If not, which lock/CAS/transaction protects invariants?
4. **Which operations must be atomic?** A single counter, a `(count,sum)` pair, or multiple accounts/partitions/sinks?
5. **Are handoffs sound** from immutable events to bounded queues, owners, sinks, and checkpoints? Where do acks sit?
6. **Does Stream API parallelization** avoid external side effects and use valid collectors/combiners?
7. **Are aggregations** safely mergeable by associativity, units, and overflow policies?
8. **Are replay/dedup/versioning** keys and state retention defined? Is a sequential owner mistaken for revision ordering?
9. **Do rescale/rebalances** migrate full state, timers, watermarks, offsets, and fence old workers?
10. **Do multi-key invariants** have suitable transactions or coordination/compensation protocols?
11. **Are queues and state quotas** bounded by counts, bytes, age, hot keys, and in-flight work?
12. **Does the sink** have stable output keys, idempotency, or a commit protocol so replays never multiply effects?
13. **Do checkpoints** advance only past contract-confirmed data, never confusing "task finished" with "durable output"?
14. **Does observability** expose owner epochs, skew, rejected tasks, replays, conflicts, restores, and sink ack lag?
15. **Does testing** cover races, contention, hot keys, crashes, rescales, late event times, and reconciliation against a frozen snapshot?

**Conclusion:** data and state ownership clarifies **where mutation is permitted** in concurrent pipelines. For stateless stages, prefer immutable values and pure functions; for keyed aggregations, dedup, windows, and joins, choose a single owner or verified atomic update mechanism; for multi-key business rules, use transactions or compensation protocols. Ownership must hold across **handoffs, backpressure, checkpoints, restores, rescales, and sink writes**, because thread safety is only part of correctness. Once contracts are designed and tested at the right grain, a DATA_PROCESSING pipeline can scale parallelism without sacrificing accuracy, recoverability, or reproducibility.
