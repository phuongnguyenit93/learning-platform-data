# Guaranteeing State Update Ordering

In dataflow, multiple events may be processed concurrently across different branches or workers. However, if multiple events mutate the same business state, the order in which they are applied can alter the outcome. For instance, an account receives credit, debit, and lock-account commands; if those commands are applied out of order, the final balance or status may no longer match business history.

**Guaranteeing state update ordering** means designing a pipeline so ordered changes are applied according to the chosen rule. Typically, a system preserves ordering per business key (per-key ordering) while allowing independent keys to run in parallel. Achieving this requires identifying which order is meaningful, choosing where serialization happens, handling out-of-order events, and protecting state from retries or duplicate processing.

This lesson belongs to the **Processing State and Feedback** chapter of the `DATAFLOW_PROGRAMMING` module. It focuses on per-key ordering, partitioning, update serialization, sequence numbers, version guards, reorder buffers, feedback loops, and implementations using Java 17, `CompletableFuture`, and Reactor.

## 1. Learning objectives

After this lesson, you will be able to:

1. Distinguish arrival order, processing order, event-time order, and causal order.
2. Explain why certain state updates must be applied sequentially.
3. Design single-writer or keyed serialization to preserve per-entity ordering.
4. Use partition keys to run in parallel across keys while serializing within each key.
5. Detect duplicates, stale updates, and sequence gaps using sequence numbers or versions.
6. Design reorder buffers and policies for late or out-of-order events.
7. Explain the roles of atomic state transitions, optimistic concurrency, and idempotency.
8. Guarantee ordering in Java 17, `CompletableFuture`, and Reactor pipelines.
9. Test race conditions, retries, rescaling, and state updates in feedback loops.

## 2. "Order" can carry several meanings

Before picking a synchronization mechanism, clarify which order the system intends to preserve. Not all orders are identical.

| Order type | Meaning | Example |
| --- | --- | --- |
| **Arrival order** | Order events arrive at an ingress point | Broker receives E1 before E2 |
| **Processing order** | Order workers start or finish processing | Worker finishes E2 before E1 |
| **Event-time order** | Order by timestamp when event occurred | E1 has event time 10:00, E2 is 10:01 |
| **Sequence order** | Order by source-assigned sequence number | sequence 41 must precede 42 |
| **Causal order** | Order mandated by dependency relationships | Order creation must precede payment confirmation |

A pipeline may receive E1 before E2 yet, due to async execution, finish E2 before E1. If the two events are independent, this can be acceptable. If E1 updates a balance before E2 checks a limit, inverting order can produce an incorrect result.

**The order to enforce must stem from business rules.** Do not serialize the entire graph if only events for the same account or order depend on each other.

### 2.1. Account update example

Suppose starting balance is 100:

1. Event E1 debits 80.
2. Event E2 also debits 50.

Applying E1 then E2 reduces balance from 100 to 20; E2 is rejected for lacking 50. If E2 applies first, balance drops to 50; E1 is rejected for lacking 80. The final result differs despite receiving the exact same two events. This is why conditional state transitions require a clear business order.

### 2.2. When can processing run in parallel?

Two updates can run in parallel if they are mutually independent or the operation is designed to combine safely.

For example, counting system-wide page views can use distributed counters and sum partial counts. By contrast, updating an order along `CREATED → PAID → SHIPPED` must obey state transition rules; `SHIPPED` must not apply before `PAID` if business rules require payment prior to shipping.

## 3. Architectural pattern: sequential per key, parallel across keys

A common approach partitions data by business key and processes events sequentially inside each partition.

~~~mermaid
flowchart LR
    S["Event source"] --> K["Extract state key"]
    K --> P["Partition by key"]
    P --> A["Serial worker A"]
    P --> B["Serial worker B"]
    P --> C["Serial worker C"]
    A --> SA["State for assigned keys"]
    B --> SB["State for assigned keys"]
    C --> SC["State for assigned keys"]
~~~

Example keys include `accountId`, `orderId`, `customerId`, or `deviceId`. Every event for the same key goes to the same partition; that partition processes events in its stream one at a time. Different partitions run concurrently.

### 3.1. Single-writer per key

A strong principle is that each state key has only one writer at a time. Events for that key enter a serial queue or an actor/worker owning the key.

Advantages:

- Prevents multiple workers from overwriting state concurrently.
- Update order is easy to observe and test.
- Avoids a global lock across all keys.
- Enables parallelism across independent keys.

Single-writer does not automatically guarantee events arrive in business order. It merely serializes in the order the writer receives them. If the source emits events out of order, sequence numbers or a reordering step are still needed before updating state.

### 3.2. Keyed partitioning

A simple partitioner can use:

\[
partition = \operatorname{floorMod}(hash(key), N)
\]

Where `N` is the partition count. With the same hash function and same `N`, identical keys map to the same partition.

However, changing `N` can shift many keys between partitions. If state lives in worker memory, rescaling requires checkpointing, state migration, or a state store accessible by key. During handoff, prevent two workers from owning and updating the same key simultaneously.

### 3.3. Partition order is not global order

While partition A processes an event for `ACC-1`, partition B can concurrently process `ACC-2`. The system guarantees ordering only within the defined scope, such as one key or one partition.

Do not assume a broker or executor automatically creates global order across multiple producers and partitions. If business logic requires global order, a sequencer or central coordinator is needed, at higher cost and lower throughput ceilings.

## 4. Mechanisms for preserving order during state updates

Multiple implementations exist, differing in throughput, complexity, and scalability.

| Mechanism | How it works | Best suited when |
| --- | --- | --- |
| **Single-threaded partition** | One worker processes events in a partition sequentially | Simplifying local state management |
| **Per-key serial queue** | Each key has a sequential queue/task chain | Many keys needing cross-key parallelism |
| **Actor per entity** | An actor owns state and receives messages sequentially | State has entity-specific lifecycle and behavior |
| **Lock per key** | Locks during read, check, and state update | Short updates inside a single process |
| **Atomic compute/CAS** | Atomic state update or version check | Short updates that can retry on conflict |
| **Database transaction/version** | Conditional update by version in state store | Multiple instances accessing durable state |

No single mechanism fits every graph. Align the serialization boundary with the business key and where state actually lives.

### 4.1. Locks must cover the entire transition

If an operation reads state, checks a condition, and writes state, locking only the write statement is insufficient.

Unsafe example:

~~~text
balance = read(account)
if balance >= amount:
    write(account, balance - amount)
~~~

Two workers may both read balance 100, both approve an 80 debit, and both write 20. Final balance is 20 despite debiting 160 total.

Locks or transactions must span the entire read → validate → update sequence. For distributed state, an in-JVM lock does not protect against workers on other nodes; concurrency control at the state store/database or fenced single-owner partitions are required.

### 4.2. Atomic updates

For simple changes like incrementing a counter, an atomic operation can suffice:

~~~java
counts.compute(key, (ignored, current) ->
    current == null ? 1L : current + 1L
);
~~~

`ConcurrentHashMap.compute` applies the calculation atomically for that key inside that map. It does not replace transactions when updating multiple keys, writing external databases, or emitting events to other systems.

## 5. Sequence numbers and version guards

### 5.1. Attaching sequence numbers to events

Sources can assign an incrementing sequence per key:

| Key | Event | Sequence | Change |
| --- | --- | ---: | --- |
| `ACC-1` | `E-101` | 41 | Debit 20 |
| `ACC-1` | `E-102` | 42 | Credit 50 |
| `ACC-1` | `E-103` | 43 | Lock account |
| `ACC-2` | `E-201` | 12 | Credit 30 |

Sequences usually matter only within a single key's scope. A global sequence number is unnecessary when account states are independent.

### 5.2. Sequence handling rules

Suppose current state has already applied sequence 41:

- Receiving sequence 42: apply as the expected next event.
- Receiving sequence 41 again: treat as duplicate/stale and do not re-apply.
- Receiving sequence 40: stale event; drop or route to inspection stream.
- Receiving sequence 43 before 42: gap detected; wait, buffer, or request replay of sequence 42.

Simple rule:

\[
sequence_{incoming}=lastSequence+1
\]

If sequence is less than or equal to `lastSequence`, the event is usually stale or duplicate. If greater than `lastSequence + 1`, a gap needs handling.

### 5.3. Version guards in a state store

State can store both version and value:

For example, assuming each account's sequence starts at 1, absent state is treated as version 0. If the source starts at another sequence, load the corresponding base version/checkpoint before applying events.

~~~java
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;

public class VersionGuardExample {
    record AccountState(long version, long balance) {}

    record AccountUpdate(
        String accountId,
        long sequence,
        long delta
    ) {}

    private static final ConcurrentMap<String, AccountState> states =
        new ConcurrentHashMap<>();

    static AccountState apply(
            AccountState current,
            AccountUpdate update) {
        long lastVersion = current == null ? 0 : current.version();

        if (update.sequence() <= lastVersion) {
            return current; // duplicate or stale update
        }
        if (update.sequence() != lastVersion + 1) {
            throw new IllegalStateException("Sequence gap");
        }

        long balance = current == null ? 0 : current.balance();
        return new AccountState(update.sequence(), balance + update.delta());
    }

    static void applyUpdate(AccountUpdate update) {
        states.compute(update.accountId(), (key, current) ->
            apply(current, update)
        );
    }
}
~~~

If a sequence gap occurs, `compute` throws an error and leaves the old state intact. The caller must decide whether to buffer, retry, replay, or quarantine the event.

**A version guard protects state from stale overwrites**, but does not recover missing events by itself. Combine it with gap detection and data recovery mechanisms.

## 6. Handling out-of-order events

Events can arrive out of order due to multiple producers, retries, networking, partition rebalancing, or async execution. Three common strategies:

1. **Serialize at source/partition:** ensure the source or broker preserves order before events enter the operator.
2. **Buffer and reorder:** hold events arriving ahead of the expected sequence in a buffer until the gap fills.
3. **Reject and replay:** reject events past the expected sequence, then re-fetch missing events from a durable source.

~~~mermaid
flowchart TD
    E["Receive event sequence n"] --> C{"n compared with expected"}
    C -->|"n = expected"| A["Apply update"]
    A --> N["Advance expected sequence"]
    N --> B{"Buffered next event exists?"}
    B -->|"Yes"| A
    B -->|"No"| W["Wait for next event"]
    C -->|"n < expected"| D["Drop duplicate / stale"]
    C -->|"n > expected"| R["Buffer or request replay"]
~~~

### 6.1. Reorder buffers must be bounded

If sequence 42 is lost while 43, 44, and 45 keep arriving, the buffer can grow unboundedly. Set:

- Maximum capacity by event count or bytes.
- Gap wait timeout.
- Maximum replay request attempts.
- Policy when a gap never fills: fail the key, quarantine, re-snapshot state, or require intervention.
- Metrics for gap age, buffer size, and rejected events.

Do not silently skip a missing-sequence event and keep updating if state transitions depend on each other. Doing so makes state diverge from complete history.

### 6.2. Timestamps do not replace sequence numbers

Sorting by event time helps when timestamps reflect business rules, yet two events can share a timestamp, producer clocks can drift, or recorded timestamps may not reflect causal relationships.

When strict per-aggregate order is needed, an authoritative source-issued sequence is generally more reliable. Watermarks help track event-time progress in windowing; they do not automatically guarantee keyed state update order.

## 7. Ordering, commutativity, and state merge operations

Not all state updates require strict serialization.

### 7.1. Commutative operations

Some updates combine in any order while yielding the same result:

- Summing counts.
- Summing revenue fragments if no intermediate-state rules apply.
- Merging sets via union, provided elements and deduplication semantics are well-defined.

For addition:

\[
(a+b)+c=a+(b+c)
\]

and:

\[
a+b=b+a
\]

These properties allow partial aggregation and merging results from multiple workers.

### 7.2. Non-commutative state transitions

Operations like reserve, cancel, ship, refund, and lock account typically depend on prior state. Different orders produce different decisions.

Examples:
- `SHIP_ORDER` before `PAYMENT_CONFIRMED` may be rejected.
- `CANCEL_ORDER` before `SHIP_ORDER` may halt shipment.
- `SHIP_ORDER` before `CANCEL_ORDER` may require a return workflow.

To run in parallel, prove updates commute/associate or use a data model with explicit merge semantics. Do not assume all updates reduce to plain addition/subtraction.

## 8. Update ordering in feedback loops

In cyclic graphs with feedback, one step's output can feed back as the next step's input. New state depends on prior state:

\[
state_{n+1}=f(state_n,event_n)
\]

~~~mermaid
flowchart LR
    I["Event n"] --> P["Process transition"]
    S["State n"] --> P
    P --> O["State n+1"]
    O --> F["Feedback channel"]
    F --> S
~~~

If multiple same-key events enter a feedback loop concurrently, token/state ordering must be defined. One approach maintains a single state token per key and allows only one transition updating that key at a time.

In SDF or KPN, FIFOs/initial tokens help express edge ordering and initial state. Yet in distributed deployments, those semantics must survive partitioning, retries, checkpointing, and recovery. Drawing a feedback edge alone does not enforce single-transition execution.

### 8.1. Preventing feedback loops from creating duplicate updates

If a state update emits a new event that loops back into the same pipeline, distinguish:
- Input events from the source.
- Result events emitted by the pipeline itself.
- Retry or replay events.
- Events produced by a stale state version.

Use `eventId`, `causationId`, `correlationId`, sequence, and version for tracing. Define rules so pipeline-generated events do not re-enter as unbounded new inputs.

## 9. Java 17: serializing tasks per key with CompletableFuture

The following example builds a separate future chain per key. Same-key events run sequentially in submission order; different keys can run concurrently on the shared executor.

~~~java
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ConcurrentHashMap;
import java.util.concurrent.ConcurrentMap;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;
import java.util.function.Consumer;

public class KeyedSerialProcessor implements AutoCloseable {
    record Update(String key, long sequence, long delta) {}

    private final ExecutorService executor =
        Executors.newFixedThreadPool(4);
    private final ConcurrentMap<String, CompletableFuture<Void>> tails =
        new ConcurrentHashMap<>();
    private final Consumer<Update> handler;
    private final Consumer<Throwable> errorHandler;
    private boolean accepting = true;

    public KeyedSerialProcessor(
            Consumer<Update> handler,
            Consumer<Throwable> errorHandler) {
        this.handler = handler;
        this.errorHandler = errorHandler;
    }

    public synchronized void submit(Update update) {
        if (!accepting) {
            throw new IllegalStateException("Processor is stopping");
        }
        if (update.key() == null || update.key().isBlank()) {
            throw new IllegalArgumentException("Missing key");
        }

        String key = update.key();

        CompletableFuture<Void> next = tails.compute(key, (ignored, previous) -> {
            CompletableFuture<Void> ready = previous == null
                ? CompletableFuture.completedFuture(null)
                : previous.handle((done, failure) -> null);

            return ready.thenRunAsync(() -> handler.accept(update), executor);
        });

        next.whenComplete((done, failure) -> {
            if (failure != null) {
                errorHandler.accept(unwrap(failure));
            }
            tails.remove(key, next);
        });
    }

    private static Throwable unwrap(Throwable error) {
        if (error.getCause() != null) {
            return error.getCause();
        }
        return error;
    }

    @Override
    public void close() {
        CompletableFuture<?>[] pending;
        synchronized (this) {
            accepting = false;
            pending = tails.values().toArray(CompletableFuture[]::new);
        }

        try {
            CompletableFuture.allOf(pending).join();
        } finally {
            executor.shutdown();
            try {
                if (!executor.awaitTermination(10, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException ex) {
                executor.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }

    public static void main(String[] args) {
        try (var processor = new KeyedSerialProcessor(
                update -> System.out.println(
                    update.key() + " seq=" + update.sequence()
                        + " delta=" + update.delta()
                ),
                Throwable::printStackTrace
        )) {
            processor.submit(new Update("ACC-1", 1, -20));
            processor.submit(new Update("ACC-2", 1, 50));
            processor.submit(new Update("ACC-1", 2, 30));
            processor.submit(new Update("ACC-1", 3, -10));
        }
    }
}
~~~

One valid output order is:

~~~text
ACC-1 seq=1 delta=-20
ACC-2 seq=1 delta=50
ACC-1 seq=2 delta=30
ACC-1 seq=3 delta=-10
~~~

The two keys can interleave depending on executor scheduling; for `ACC-1`, order 1 → 2 → 3 is preserved.

### 9.1. Limitations to understand

- Ordering is guaranteed in the order `submit` calls are accepted. If multiple threads call `submit` concurrently, lock acquisition order may not match business order; sequence numbers remain essential.
- When a handler fails, the next link in the example uses `handle` to swallow the prior error and keep running. Applications must decide whether to continue that key or transition the key into an error state.
- The `tails` map holds only in-flight futures; for long-lived per-key registries, add lifecycle management policies.
- `close` stops accepting new events, awaits tracked futures, and shuts down the executor. Production systems need deadlines, timeouts, and policies for failing or hung tasks.
- This is a single-JVM example. Multiple instances require partition ownership, state store versioning, or equivalent distributed coordination.

## 10. Reactor: parallel across partitions, sequential within partitions

With Reactor, events can be divided into a fixed number of partitions and processed using `concatMap` inside each partition. `concatMap` subscribes to and processes inner publishers sequentially, while distinct partitions run concurrently.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

public class OrderedPartitionStream {
    record Update(String key, long sequence, long delta) {}

    static Mono<Void> persistState(Update update) {
        return Mono.fromRunnable(() ->
            System.out.println(update.key() + " seq=" + update.sequence())
        );
    }

    public static void main(String[] args) {
        Flux<Update> source = Flux.just(
            new Update("ACC-1", 1, -20),
            new Update("ACC-2", 1, 50),
            new Update("ACC-1", 2, 30),
            new Update("ACC-1", 3, -10)
        );

        int partitionCount = 16;
        Mono<Void> processing = source
            .groupBy(update ->
                Math.floorMod(update.key().hashCode(), partitionCount)
            )
            .flatMap(partition ->
                partition.concatMap(OrderedPartitionStream::persistState),
                partitionCount
            )
            .then();

        processing.block();
    }
}
~~~

The same key always maps to the same partition when the hash function and partition count remain stable. `concatMap` preserves event order within that group; the outer `flatMap` lets groups execute concurrently.

### 10.1. Caveats when using groupBy

- The example assumes the source emits events in the order to preserve for each key.
- Hash partitioning can place multiple distinct keys into the same partition; they serialize together, lowering parallelism while remaining correct.
- If key cardinality is very high or groups live long, `groupBy` can retain many groups and buffers. Bound partition counts and monitor queues.
- Changing partition counts shifts key mappings; state must be handed off consistently.
- If sequence order is required yet the source delivers out of order, `concatMap` merely serializes arrival order; check sequences and reorder before updating.

Never replace `concatMap` with `flatMap` inside a partition when updates depend on order. `flatMap` runs inner publishers concurrently, allowing completions to invert order.

## 11. Optimistic concurrency in a state store

When multiple instances can update the same record, the state store or database must check versions.

A common pattern:

~~~sql
UPDATE account_state
SET balance = :new_balance,
    version = :next_version
WHERE account_id = :account_id
  AND version = :expected_version;
~~~

If affected row count equals 1, the transition applied on top of the expected version. If 0, another worker modified state or the version mismatched; the application must re-read, check sequences, and decide whether to retry.

This is called optimistic concurrency control. It does not hold locks throughout processing; instead, it detects conflicts on write.

### 11.1. Retries must recompute from new state

Do not blindly retry the same `new_balance` computed from stale state. After a conflict, read the new version/state, verify whether the event is still valid by sequence, and recompute the transition.

If the event was already applied earlier yet the response was lost, an idempotency key or event ID must prevent double-applying. Version guards prevent stale overwrites; idempotency prevents duplicate side effects; sequence gap detection catches missing events. Three mechanisms solve three distinct problems.

## 12. Testing and observing update ordering

### 12.1. Test matrix

| Scenario | Outcome to verify |
| --- | --- |
| Two consecutive events for same key | State updates in prescribed order |
| Two different keys | Can process in parallel without sharing state |
| Duplicate sequence event | Transition is not applied a second time |
| Stale sequence event | Newer state is not overwritten |
| Missing sequence event | Gap detected, buffered, or replayed |
| Two threads updating same key | No lost updates or bypassed version guards |
| Handler fails mid-sequence | Key continue/halt policy executes properly |
| Retry after timeout | No duplicate side effects created |
| Rebalance/rescale | No two owners concurrently write same key |
| Skewed event time | Timestamps not confused with business sequences |

### 12.2. Metrics and logs to monitor

Monitor:

- Counts of updates applied, dropped as duplicate/stale, or awaiting sequence gaps.
- Per-key queue lengths and partition lag.
- Time spent in reorder buffers and maximum gap age.
- Optimistic conflicts, retries, and transaction aborts.
- Hot keys, hot partitions, and active partition owners.
- Transitions rejected due to invalid prior state.

Logs/traces should include `key`, `eventId`, `sequence`, `previousVersion`, `newVersion`, `partition`, and `ownerEpoch`. Avoid per-key metric labels if cardinality is high; metrics should label by partition, outcome, and transition type.

## 13. Common design mistakes

| Symptom | Cause | Remedy |
| --- | --- | --- |
| Events complete out of order | Concurrent processing within the same key | Serialize per-key or per-partition |
| Same key processed by two workers | Unclear partition ownership or unfenced rebalance | Use owner epochs/leases and state versions |
| State overwritten by stale data | Missing sequence/version guard | Check version before committing |
| Later event applied while earlier missing | No sequence gap detection | Buffer, replay, or quarantine |
| Retries double-add/subtract | No idempotency | Use event IDs/idempotency keys |
| Entire pipeline slows down | Global serialization instead of keyed | Choose smallest key preserving business rules |
| Reorder buffer grows unbounded | Gaps have no deadline or cap | Bound buffers, set timeouts, and alert |
| Timestamps misorder causal events | Clock drift or non-authoritative timestamps | Use authoritative source sequences |
| Rescale loses state | No checkpoint/state migration | Handoff, restore, and epoch fencing |

## 14. Practice exercise

A balance-management system receives events for two accounts:

| Event | Account | Sequence | Change |
| --- | --- | ---: | ---: |
| E1 | A-01 | 1 | +100 |
| E2 | A-01 | 2 | -70 |
| E3 | A-01 | 3 | +20 |
| E4 | A-02 | 1 | +50 |
| E5 | A-01 | 2 | -70 |
| E6 | A-01 | 5 | -10 |

Tasks:

1. Compute final balances of A-01 and A-02 if duplicates are ignored and only contiguous sequences apply.
2. Explain how to handle E5 when sequence 2 was already applied.
3. E6 arrives when state is at sequence 3. Why should it not be applied immediately?
4. Propose how to buffer or replay while awaiting sequence 4.
5. Draw a graph with source, key partitioner, serial state updater, and state store.
6. If two workers receive events for A-01 after a rebalance, what mechanism prevents both from committing?
7. If updates are purely independent commutative counter increments, when can partial aggregation replace per-event serialization?
8. Write a test proving same-key events apply in order while different keys run in parallel.

### Reference answers

- A-01 applies E1, E2, E3: balance 50. A-02 applies E4: balance 50.
- E5 is duplicate sequence 2; do not re-apply.
- E6 has sequence 5 while state is at 3; sequence 4 is missing, so buffer, replay, or quarantine.
- Use partition ownership with fencing epochs, or optimistic version checks at the state store so only one transition commits.
- For pure addition, partial sums can merge if no business rules depend on intermediate state.

## 15. Key takeaways

- First identify **which order is meaningful**: arrival, processing, event time, sequence, or causal order.
- Usually ordering only needs to be preserved per key; independent keys can process in parallel.
- Single-writer, keyed queues, actors, or serial partitions avoid race conditions during state updates.
- Partitioning keeps the same key in the same place under a fixed config; rescaling requires migration and fencing to prevent dual owners.
- Sequence numbers/versions detect duplicates, stale updates, and sequence gaps.
- Reorder buffers must have capacity bounds, timeouts, and replay/quarantine policies.
- Idempotency, version guards, and gap detection solve different problems; coordinate them on retries.
- Feedback loops must preserve relationships among current state, events, and next state.
- Serialize only scopes with real dependencies to maintain throughput for independent keys.

When designing stateful pipelines, define **the state-owning key, authoritative ordering source, serialization point, missing/duplicate event detection, and state handoff on rescale**. Those decisions keep state updates properly ordered while still harnessing parallel execution.