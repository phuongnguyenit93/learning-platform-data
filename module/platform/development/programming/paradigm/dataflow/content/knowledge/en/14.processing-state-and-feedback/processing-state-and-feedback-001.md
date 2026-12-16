# Stateless Nodes and Stateful Nodes

In a dataflow graph, each node receives data from one or more edges, performs a transformation, and emits results to the next node. Some nodes only need to inspect the current data to produce output; other nodes must remember information from previous executions to compute the correct result.

Those two kinds of nodes are called:

- **Stateless node:** the result of an execution depends on the current input and the node's fixed configuration, not on data processed in previous executions.
- **Stateful node:** the result or behavior of the current execution depends on the current input **and retained state** from previous executions.

This distinction directly affects parallelization, retries, data partitioning, memory, checkpointing, failure recovery, and how feedback is implemented. A stateless node is generally easier to scale by adding workers; a stateful node must determine whether state belongs to a key, partition, window, or the entire operator, while ensuring state updates are properly coordinated.

This lesson belongs to the **Processing State and Feedback** chapter of the `DATAFLOW_PROGRAMMING` module. The content focuses on stateless/stateful semantics, state lifecycle, keyed processing, concurrency management, and state recovery in a pipeline.

## 1. The two node types differ in data retained across executions

Consider a pipeline receiving payment events:

```mermaid
flowchart LR
    S["Payment events"] --> V["Validate"]
    V --> N["Normalize"]
    N --> A["Aggregate by account"]
    A --> O["Output totals"]
```

The `Validate` and `Normalize` nodes can process each event independently. If the same event is fed in with the same configuration, the validation and normalization results do not need to know what previous events were. This is stateless processing.

The `Aggregate by account` node must remember the current total for each account. When receiving a new event, it reads the old total, adds the new amount, and stores the new total. This is stateful processing.

| Criterion | Stateless node | Stateful node |
|---|---|---|
| Data needed for one execution | Current input and configuration | Current input, previous state, and configuration |
| Business memory across executions | Not required | Required |
| Examples | Parse, validate, normalize, map, filter | Count, sum, join, dedup, window aggregate |
| Parallelization | Generally easier | Requires partitioning or synchronizing state |
| Retry | Easy to recompute if transformation is pure | Must check whether state was already updated |
| Recovery | Usually only needs input replay | Must restore state together with input progress |
| Lifecycle | Usually tied to each input | Must create, update, expire, and clean up state |

**Stateless does not mean the node uses no RAM.** A node may still hold buffers, configuration, connection pools, or technical caches. The point is that the business result of an input does not depend on the history of processed inputs.

Similarly, **stateful does not mean state must reside in RAM or exist forever**. State can reside in memory, a state store, a database, or a snapshot; retention duration depends on business requirements.

## 2. Stateless node: independent transformation per input

A stateless transformation typically has the form:

```text
output = f(input, configuration)
```

Examples:

- Normalizing strings to lowercase.
- Checking that an amount is positive.
- Converting measurement units.
- Selecting required fields from a record.
- Filtering events by a fixed condition.
- Parsing JSON into a structured data type.

```mermaid
flowchart LR
    A["Input 1"] --> F["Stateless transform"]
    B["Input 2"] --> F
    C["Input 3"] --> F
    F --> O1["Output 1"]
    F --> O2["Output 2"]
    F --> O3["Output 3"]
```

Inputs can be processed across multiple workers because there is no need to update shared business state. If the transformation is a pure function, the same input and configuration produce the same output with no external side effects.

### 2.1. Stateless is not necessarily one-to-one

A stateless node can have different cardinality forms:

| Form | Behavior | Example |
|---|---|---|
| 1 → 1 | One input produces one output | Normalizing a record |
| 1 → 0 or 1 | May drop an input | Filtering invalid events |
| 1 → N | One input produces multiple outputs | Splitting an order into line items |
| N → M | Combines inputs within the same invocation | Parsing a batch into multiple records |

A per-batch transformation can still be stateless if the batch result depends only on that batch itself and configuration, not on previously processed batches.

### 2.2. Purity and side effects

A stateless function can still produce side effects if it writes logs, calls an API, or writes to a database. In that case, even though it retains no internal state across calls, external operations can mutate the system.

For example, a node that sends an email per input needs no internal state, yet retrying the same input may send the email twice. Therefore, distinguish:

- **Stateless regarding processing state:** retains no business data from previous calls.
- **Pure function:** has no side effects and produces the same output for the same input/configuration.
- **Idempotent operation:** repeatedly invoking the same operation does not change the final outcome beyond the first call.

These three properties are related but not synonymous.

## 3. Stateful node: results depend on prior state

A stateful node can be described by two functions:

```text
(newState, output) = step(oldState, input)
```

The node reads the current state, processes the input, then updates the state and may emit output.

Counter example:

```text
state = 0

on each event:
    state = state + 1
    emit(state)
```

With an input of three events, the outputs are 1, 2, 3 in turn. If only the third event is fed into a fresh node whose state is 0, the output will be 1, not 3. To continue correctly, prior state must be restored or sufficient inputs replayed in the same order.

```mermaid
flowchart LR
    I["Input event"] --> P["Stateful node"]
    S["Previous state"] --> P
    P --> O["Output"]
    P --> N["Updated state"]
    N -->|"Next firing"| P
```

Common stateful examples:

- Total amount per account.
- Counting events per time window.
- Remembering processed event IDs for deduplication.
- Joining order events with pending payment events.
- Maintaining user session state.
- Computing a moving average or EMA.
- A controller using the previous cycle's result as the next input.

A stateful node might not emit output on every input received. For instance, a window aggregate only emits when a trigger condition is met or when the window closes.

## 4. State needs an explicit scope

The first question when designing a stateful node is: **who or what data scope does this state belong to?**

| State scope | Example | Partitioning approach |
|---|---|---|
| Operator-wide | Total event count across the entire pipeline | Single owner or distributed aggregation mechanism |
| Keyed | Total amount per `accountId` | Partition by key |
| Keyed + window | Total per account in each 5-minute window | Key + window |
| Session-scoped | Interaction state of a session | Session ID and timeout |
| Partition-scoped | Offset, counter, or local state of a shard | Partition ownership |
| Process-instance-scoped | Temporary cache of one worker | Not automatically shared across instances |

If state is defined by `accountId`, every event updating the same account must route to the same owner or be coordinated through a store with atomic operations. If two workers each keep a separate total for the same account, each worker may produce a locally correct result while the system-wide total is wrong or incomplete.

### 4.1. Keyed state

A common model is:

```text
state[key] = value
```

When an event has `accountId = AC-7`, the node reads and updates only the state for key `AC-7`. Other accounts can be processed independently if they share no business constraints.

```mermaid
flowchart TD
    E["Payment event"] --> K["Extract accountId"]
    K --> P["Partition by key"]
    P --> W1["Worker 1<br/>state AC-1, AC-2"]
    P --> W2["Worker 2<br/>state AC-7, AC-8"]
    P --> W3["Worker 3<br/>state AC-9"]
```

Keyed partitioning helps scale state and preserve update ordering for the same key, but requires handling hot keys, rebalancing, and state migration when workers change.

## 5. State lifecycle: create, update, expire, and cleanup

State cannot be kept indefinitely if the number of keys or windows grows continuously. A stateful node must specify a lifecycle:

1. **Create:** state is created when a key/window/session first appears.
2. **Update:** state changes on each input or trigger.
3. **Read:** state is used to compute output or make processing decisions.
4. **Expire:** state is no longer valid according to time or business rules.
5. **Cleanup:** state is removed from memory/store once no longer needed.
6. **Restore:** state is recovered after a restart or partition move.

For example, deduplication state might retain event IDs for 24 hours. Window state can be cleaned up after the watermark passes window end plus allowed lateness. Account state might need to be kept longer because account balances are business data.

### 5.1. TTL and window are not the same

- **TTL (Time To Live):** the duration an entry is kept, which may be measured from the last update or creation time.
- **Window:** a data scope defined by time/key rules, e.g., 10:00–10:05.
- **Watermark:** an event-time progress signal used to decide when a window can be finalized or its state cleaned up.
- **Session timeout:** an inactivity gap or business condition for closing a session.

Do not use a short processing-time TTL in place of allowed lateness if data is classified by event time. A late event may still belong to an older window; cleaning up state too early prevents the system from updating results properly under the policy.

## 6. State can be a scalar, collection, or complex structure

A stateful node does not just hold a single number. State structure depends on the computation:

| Computation | Possible state held | Notes |
|---|---|---|
| Count | Integer | Easy to increment |
| Sum | Running total | Must handle overflow and corrections |
| Average | Sum + count | Do not store only average if updates/deletes are needed |
| Dedup | Set of event IDs or index | Needs TTL/capacity |
| Join | Pending events by key | Needs timeout/window |
| Sliding window | Queue/ring buffer and aggregate | Old data must be evicted properly |
| Session | State and last activity timestamp | Sessions may merge/split on late events |
| Feedback | Previous cycle state | Seed and update ordering are critical |

Richer state structures incur higher memory, serialization, checkpointing, and migration costs. Retain only the information needed to compute outputs, while defining how state is reconstructed or recovered.

## 7. Stateless vs. stateful impact on parallelization

With stateless nodes, inputs can generally be processed independently:

```mermaid
flowchart TD
    I["Input stream"] --> D["Distribute"]
    D --> W1["Worker 1"]
    D --> W2["Worker 2"]
    D --> W3["Worker 3"]
    W1 --> M["Merge outputs"]
    W2 --> M
    W3 --> M
```

If output does not depend on ordering and there are no side effects requiring serialization, adding workers is usually straightforward.

With stateful nodes, parallelization must consider:

- **State ownership:** which worker is authorized to update a key?
- **Ordering:** do events for the same key need ordered processing?
- **Atomicity:** can two concurrent updates overwrite each other?
- **Hot key:** does one key receive too many events and bottleneck a partition?
- **Migration:** how is state transferred during scale out/in?
- **Consistency:** does output reflect committed state or only an in-memory update?

### 7.1. Concurrency does not automatically make state safe

A `HashMap` shared across multiple threads is unsafe under concurrent writes. Switching to `ConcurrentHashMap` protects the map's internal structure, but does not automatically make a multi-step sequence an atomic transaction.

Example:

```java
long current = totals.get(accountId);
totals.put(accountId, current + amount);
```

Two threads can read the same old value and overwrite each other. `merge`, `compute`, atomic operations, or per-key locking can be used for atomic updates. However, when coordinating with a database or emitting events, transactions and ordering must be considered at a broader level.

## 8. Retry and recovery differ between the two node types

Stateless nodes can usually be re-run on the same input to regenerate output, provided the transformation is deterministic and causes no unprotected side effects.

Stateful nodes are more complex. Suppose a node receives event E, increases the total from 100 to 150, and the process crashes before acknowledging the source. When event E is replayed:

- If state 150 was durably persisted, reprocessing may produce 200 — wrong.
- If state 150 was not committed, replaying from state 100 can reproduce 150 — right.
- If state and offset/checkpoint are restored inconsistently, the system may drop an event or apply an event twice.

State must be coordinated with source progress:

```mermaid
flowchart LR
    I["Input + offset"] --> P["Stateful operator"]
    P --> S["State update"]
    P --> O["Output / sink"]
    S --> C["Checkpoint"]
    O --> C
```

Checkpointing typically needs to persist state and the corresponding input position within a consistent boundary. External sinks also need transactions, idempotency, or commit protocols to avoid duplicate side effects. Enabling checkpointing alone does not automatically guarantee end-to-end exactly-once across all systems.

### 8.1. Idempotency and deduplication

If the same event can be replayed, a node can use `eventId` to identify already-processed events. However, checking the event ID, updating the aggregate, and persisting the result must be atomic or have an equivalent recovery mechanism. If these three operations are separate, a crash between them still leaves a failure window.

## 9. Feedback is a form of state dependency

A feedback loop uses the output of the previous cycle as input to the next cycle:

```mermaid
flowchart LR
    I["Input x(k)"] --> P["Process"]
    P --> O["Output y(k)"]
    P --> D["Delay / state"]
    D -->|"y(k) becomes next cycle state"| P
```

Example:

```text
state(k+1) = f(state(k), input(k))
```

Initial state (seed) must be defined so the first cycle can run. If a process reads state before any process emits a seed, the cycle may deadlock. While the network runs, each state update must follow proper token/version ordering.

Feedback state differs from a cache: feedback state is part of the computation's semantics; if state is altered or lost, subsequent cycle results can change. A cache is usually a regenerable optimization. Therefore, an expiring cache should not be used as the sole source for feedback state requiring accuracy.

## 10. Java 17 example: stateless normalization and stateful aggregate

The program below has two nodes:

- `normalize` is a stateless function: validates and normalizes each event independently.
- `AccountTotalNode` is a stateful node: maintains totals per `accountId`, updating whenever a new event arrives.

```java
import java.util.HashMap;
import java.util.List;
import java.util.Map;

public class ProcessingStateDemo {
    record PaymentEvent(
            String eventId,
            String accountId,
            long amountMinor) {}

    record NormalizedPayment(
            String eventId,
            String accountId,
            long amountMinor) {}

    // Stateless: output depends only on the current input.
    static NormalizedPayment normalize(PaymentEvent event) {
        if (event.eventId() == null || event.eventId().isBlank()
                || event.accountId() == null || event.accountId().isBlank()
                || event.amountMinor() <= 0) {
            throw new IllegalArgumentException("Invalid payment event");
        }

        return new NormalizedPayment(
                event.eventId().trim(),
                event.accountId().trim().toUpperCase(),
                event.amountMinor()
        );
    }

    // Stateful: state is retained across accept calls.
    static final class AccountTotalNode {
        private final Map<String, Long> totals = new HashMap<>();

        // Sequential example; synchronized guards updates within this JVM.
        synchronized long accept(NormalizedPayment payment) {
            return totals.merge(
                    payment.accountId(),
                    payment.amountMinor(),
                    Math::addExact
            );
        }

        synchronized Map<String, Long> snapshot() {
            return Map.copyOf(totals);
        }
    }

    public static void main(String[] args) {
        List<PaymentEvent> input = List.of(
                new PaymentEvent("EV-1", "ac-7", 100_000),
                new PaymentEvent("EV-2", "ac-8", 50_000),
                new PaymentEvent("EV-3", "AC-7", 25_000)
        );

        AccountTotalNode aggregate = new AccountTotalNode();

        for (PaymentEvent event : input) {
            NormalizedPayment normalized = normalize(event);
            long currentTotal = aggregate.accept(normalized);

            System.out.println(
                    normalized.accountId() + " total=" + currentTotal);
        }

        System.out.println("State keys=" + aggregate.snapshot().size());
    }
}
```

Save as `ProcessingStateDemo.java`, then run `javac ProcessingStateDemo.java` and `java ProcessingStateDemo` (Java 17 or later). Output:

```text
AC-7 total=100000
AC-8 total=50000
AC-7 total=125000
State keys=2
```

**What the example demonstrates:**

- Feeding the same event into `normalize` always produces the same normalized record, without knowing prior events.
- `AccountTotalNode` retains the map across calls. The third event updates the total for AC-7 from 100,000 to 125,000.
- State is partitioned by `accountId`; the two accounts have independent totals.
- `Math.addExact` detects overflow rather than silently corrupting the total.
- `synchronized` protects operations within one JVM instance. It does not share state across multiple processes and does not replace transactions or checkpointing.

The example lacks deduplication, persistence, TTL, and out-of-order event handling. If EV-1 is replayed, the total will increase again. A real system needs idempotency/deduplication and state storage matching delivery semantics.

## 11. State migration during scale out or scale in

When increasing the worker count, keys may be redistributed. If state resides only in the old worker's memory, a new worker cannot correctly continue processing a key until it receives the corresponding state.

A migration procedure typically includes:

1. Identifying partitions/keys to move.
2. Stopping new event delivery to the old owner or establishing an ordered handoff boundary.
3. Taking a consistent snapshot of state and input progress.
4. Transferring state to the new owner.
5. Restoring state, timers, and required metadata.
6. Shifting traffic/ownership once the new worker is ready.
7. Monitoring duplicates, late events, ordering, and lag during the transition.

With large state, transferring can consume network bandwidth and cause pauses. Incremental snapshots or smaller partitions may be needed. If state cannot be moved, revisit partitioning or use a shared store.

## 12. Controlling state size

Stateful nodes must bound memory and lifecycle:

- TTL per key or window.
- Maximum number of keys/entries.
- Byte limits or collection size caps.
- Watermarks and allowed lateness for windows.
- Cleanup when a session ends.
- Spill-to-disk or durable state store.
- Backpressure when state nears capacity.
- Alerts for hot keys and abnormal cardinality.

For example, if a node receives 2,000 new keys per second and retains each key for 15 minutes:

```text
active keys ≈ 2,000 × 900 = 1,800,000 keys
```

If each entry averages 120 bytes, the base payload/state alone is around 216 MB, excluding overhead from maps, objects, allocators, and checkpoints. This is only an estimate; measure on the actual runtime.

Do not evict state still needed for correctness just because memory is full. If eviction destroys deduplication or aggregation capability, retries/late events can produce wrong results. When capacity is insufficient, apply backpressure, durable storage, or policy-driven load shedding.

## 13. Observing and testing stateful nodes

Metrics to track:

| Metric | Meaning |
|---|---|
| Active keys | Number of keys currently holding state |
| State bytes | State size per node/partition |
| State age | Age of entries or windows |
| Updates per key | Load concentration and hot keys |
| Expired/evicted entries | Count of expired or evicted state entries |
| Checkpoint duration/size | Cost of persisting state |
| Restore duration | Recovery time after failure |
| State migration bytes/time | Cost of scaling/rebalancing |
| Duplicate/conflict count | Replayed events or same key with differing payload |
| Late-event count | Events arriving after watermark/window policy |

Useful test categories:

1. **Stateless repeatability:** same input/configuration produces same output.
2. **State transition:** ordered inputs yield expected state/output.
3. **Key isolation:** events for one key do not alter another key's state.
4. **Concurrency:** concurrent updates do not lose increments.
5. **Duplicate/replay:** replayed events cause no duplicate side effects if the contract requires dedup.
6. **Expiry:** state expires accurately per TTL/window.
7. **Checkpoint/restore:** restoring state and input progress produces the same result.
8. **Migration:** partition moves neither drop nor double-process outside contract.
9. **Failure between steps:** test crashes between state update, sink commit, and ACK/checkpoint.

## 14. Common design mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Treating every node as stateless | Missing state needed for aggregates/joins | Identify state dependencies before implementation |
| Keeping global unkeyed/unpartitioned state | Hard to scale and prone to contention | Choose clear scope and ownership |
| Each worker keeps separate state for same key | Distributed results are inconsistent | Partition by key or use a shared store |
| Using `ConcurrentHashMap` with multi-step updates | Race conditions and lost updates | Atomic compute/transactions |
| No TTL or cleanup | State grows unbounded over time | Clear state lifecycle and capacity bounds |
| Using processing-time TTL instead of event-time policy | State cleaned up while late events are still valid | Window/watermark/allowed lateness |
| Retrying stateful events without dedup | Aggregates or side effects double-applied | Idempotency and transactions |
| State checkpoint misaligned with offset | Lost or double-processed events | Consistent snapshot of state and input progress |
| Scaling workers without migrating state | New workers lack state | Drain, snapshot, restore, and ownership handoff |
| Using cache as sole source of state | Cache eviction alters results | Durable state store when correctness requires |

## 15. Decision process for stateless vs. stateful nodes

When designing a transformation, answer:

1. Can the output be computed solely from the current input and configuration?
2. Does the computation need prior events, a running total, seen events, or session status?
3. If state is needed, does it belong to the whole operator, a key, a partition, a window, or a session?
4. Do events for the same key need ordering preserved?
5. By what rules is state created, updated, expired, and cleaned up?
6. Must state survive restarts or scale migrations?
7. Can retries/replays apply the same input a second time? Where is idempotency/dedup needed?
8. Can execution be parallelized across keys while preserving correctness?
9. How are capacity, checkpoint size, restore time, and hot keys observed?

If a computation needs state, define state transitions and lifecycle as part of the node contract. Do not let state emerge implicitly in static variables, caches, or collections lacking ownership and recovery policies.

## 16. Applied exercise

A pipeline processes payment events having `eventId`, `accountId`, `amountMinor`, and `occurredAt`. The pipeline consists of:

- Node A: checks `amountMinor > 0`.
- Node B: normalizes `accountId`.
- Node C: sums amounts by `accountId`.
- Node D: skips already-processed events.
- Node E: outputs totals per 5-minute window.

**Questions:**

1. Can Nodes A and B be stateless? Why?
2. What state and scope does Node C need?
3. What state does Node D need to keep? Can it keep state only in one worker's memory if events can reach multiple workers?
4. What information does Node E need to keep to update windowed totals?
5. If events for the same account arrive concurrently on two workers, what can happen if state is updated via separate read-then-write operations?
6. When scaling out and moving partitions, what must be transferred besides aggregate values?
7. If events are replayed after a checkpoint, how do you avoid adding money twice?

**Suggested answers:**

1. Yes. Validating and normalizing each record can depend solely on the current input and configuration, without needing event history.
2. A map `accountId → total`, or state keyed by `(accountId, window)` if totals are split by time; requires ordered/atomic updates for the same key.
3. A set of event IDs or idempotency keys along with a retention policy. If multiple workers can receive the same event, strict partition ownership or a shared store with atomic operations is required.
4. Key/window boundaries, current aggregate, data supporting corrections, watermark, allowed lateness, version, and necessary timers/metadata.
5. Both workers could read the same old value and overwrite each other, losing an increment. Requires atomic updates or a single owner per key.
6. State, timers/window metadata, watermark/offset or input progress, schema/version, and ownership metadata.
7. Coordinate state with checkpoint/offset and sink transactions, or use event ID/idempotency to handle replays safely.

### Key takeaways

**Stateless nodes process inputs independently; stateful nodes combine inputs with retained state.** Stateless is usually easier to parallelize and rerun; stateful requires clear scope, key ownership, ordering, lifecycle, capacity, and recovery. When designing dataflow, make state transitions and state lifecycle part of the node contract so the pipeline can scale, replay, and recover while preserving accurate results.