# Local, Keyed, and Shared State

A dataflow transformation may simply read an input token and produce an output token without remembering prior executions. However, many problems must remember information across events: count received, total amount for an account, status of an order, items seen within a time window, or the currently active configuration. Information retained in this manner is called **processing state**.

Where state is stored determines who has read/write access, how parallel updates can run, and how the system recovers when a worker fails or data is moved to another partition. In the **DATAFLOW_PROGRAMMING** module, three common scopes should be distinguished:

- **Local/operator state:** belongs to a single operator instance or worker.
- **Keyed state:** belongs to a business key; the runtime routes events with the same key to the corresponding state region.
- **Shared state:** accessed by multiple workers or operators via a sharing mechanism, such as a state store, database, or coordination service.

These three scopes differ in ownership, synchronization, consistency, scalability, and recovery cost.

## 1. State in a dataflow graph

A stateless operator depends only on the current token:

```mermaid
flowchart LR
    I["Input token"] --> F["Transform"]
    F --> O["Output token"]
```

For example, an operator converting temperature from Celsius to Fahrenheit does not need to remember previously processed tokens:

\[
F = C \times \frac{9}{5} + 32
\]

A stateful operator adds state retained across executions:

```mermaid
flowchart LR
    I["Input event"] --> O["Stateful operator"]
    S[("Processing state")] <--> O
    O --> R["Output / feedback"]
```

For example, an operator counting received events must read the current counter, increment the counter, and emit the new value. Given an event sequence A, B, C, state transitions from 0 to 1, 2, and 3 respectively.

State can include counters, sums, min/max, business status, recent data for deduplication, time-window buffers, timers, caches, or recovery metadata.

**State is not synonymous with output.** Output is data emitted to the downstream step; state is information the operator retains to process subsequent inputs. An operator may update state without emitting output, or emit output based on current state.

## 2. Local state: belonging to an instance or worker

Local state is owned by a specific operator instance or worker. It is typically stored in process memory for fast access:

```mermaid
flowchart TD
    S["Input stream"] --> P["Partition / scheduler"]
    P --> W1["Worker 1"]
    P --> W2["Worker 2"]
    W1 <--> L1[("Local state 1")]
    W2 <--> L2[("Local state 2")]
```

The two workers have separate states. If Worker 1 counts 120 events and Worker 2 counts 80 events, each counter reflects only the subset of data that worker processed. To obtain a system-wide total, an aggregation step or a broader-scoped state store is needed.

### Characteristics of local state

- **Clear ownership:** one operator instance or worker is responsible for updating its state.
- **Fast access:** state on the heap typically avoids database round-trips.
- **Easy isolation:** one worker's state causes little direct contention with other workers.
- **Instance scalability:** workers can be added, creating additional local states.
- **Not automatically shared:** other workers do not see changes without a mechanism to propagate results.
- **Volatile on restart:** in-RAM state is lost when the process stops, unless checkpointed or persisted.

Local state suits local counters, per-worker caches, temporary buffers, and intermediate statistics that can be merged later.

### Example: local counter of an operator

```java
public final class LocalEventCounter {
    private long count;

    public long onEvent(String event) {
        count++;
        return count;
    }

    public long snapshot() {
        return count;
    }

    public void restore(long snapshot) {
        this.count = snapshot;
    }
}
```

Each `LocalEventCounter` instance has its own counter. Creating three instances for three workers yields three independent counters. Their snapshots can be summed to get a total if each event is counted once across those scopes.

The example above assumes a single sequential execution flow calling `onEvent`. If multiple threads call it concurrently on one instance, `count++` is not atomic and updates can be lost. Callbacks must be serialized via a mailbox, locks, or an appropriate atomic type. Simply switching to `AtomicLong` resolves contention within the same JVM; it does not turn the counter into shared state across multiple processes.

### Local state and caches

A cache inside a worker is also local state, with the added issue of consistency with the source of truth. If every worker caches a configuration and one worker updates it, other workers may keep using the stale version. Explicit TTL, versioning, invalidation events, or refresh mechanisms are required.

Do not use a local cache as the source of truth for data requiring system-wide consistent updates, unless synchronization lag is acceptable and conflict resolution rules are defined.

## 3. Keyed state: each entity has its own state

Keyed state binds state to a business key, such as `accountId`, `customerId`, `deviceId`, or `orderId`. Events are routed by key so events updating the same state arrive at the same logical partition:

```mermaid
flowchart LR
    I["Events"] --> K["Partition by key"]
    K --> W1["Worker 1"]
    K --> W2["Worker 2"]
    W1 <--> S1[("Keys A, C")]
    W2 <--> S2[("Keys B, D")]
```

For instance, the balance state of account ACC-10 must be updated from transactions of that exact account. Transactions for ACC-20 can be processed independently and in parallel.

### How does keyed state differ from local state?

Keyed state is typically **physically stored on a worker** like local state, but **logically owned per key**. A worker may manage state for many keys; when a partition moves to another worker, the state of those keys must also be migrated or restored.

Thus, keyed state does not mean each key runs in its own process. It is a way of organizing and routing state so data with the same key can be processed with consistent semantics.

### Example: account balance state

```java
import java.util.HashMap;
import java.util.Map;

public final class AccountState {
    private final Map<String, Long> balanceByAccount = new HashMap<>();

    // Assumes calls for the same instance are serialized.
    public long apply(String accountId, long delta) {
        long next = balanceByAccount.getOrDefault(accountId, 0L) + delta;
        balanceByAccount.put(accountId, next);
        return next;
    }

    public long balanceOf(String accountId) {
        return balanceByAccount.getOrDefault(accountId, 0L);
    }
}
```

The code snippet illustrates a keyed state map within one operator instance. In real systems, the runtime may provide a keyed state API, key-groups, and dedicated state backends; the Java example above does not distribute the map across multiple machines.

If multiple threads call `apply` on the same instance, `HashMap` and read-modify-write are unsafe. Processing can be serialized by key or synchronized explicitly. Even with `ConcurrentHashMap`, balance updates must be atomic and business rules such as disallowing negative balances must be checked within the same transaction.

### Choosing the right key

The key should represent the unit of state that must be updated consistently:

| Business domain | Common key | Example state |
| --- | --- | --- |
| Account balance | `accountId` | Balance, version, latest transaction |
| Shopping cart | `customerId` or `cartId` | Item list, total amount |
| Order status | `orderId` | Created, paid, shipped |
| Device telemetry | `deviceId` | Latest reading, rolling statistics |
| Per-customer rate limit | `customerId` | Request count in time window |

If the key is too broad, unrelated entities are serialized on the same partition, reducing parallelism. If the key is too narrow, updates for the same entity can land in separate independent states requiring complex joins/synchronization.

### Partitioning and key skew

A simple partitioning scheme is:

\[
partition = hash(key) \bmod N
\]

Events with the same key route to the same partition while `N` and the hash rule remain unchanged. When the partition count changes, the mapping can shift; the system needs a mechanism to redistribute/migrate state, or use runtime-managed key-groups/consistent assignment.

A hot key can overload a single partition. For instance, one large account might generate 40% of all transactions. Adding workers does not necessarily help if all transactions for that account must be processed sequentially. State updates may need optimization, batching, partial aggregation, or business redesign if permitted.

## 4. Shared state: concurrent access by multiple workers

Shared state is state read/written by multiple workers or operators. The sharing scope may be multiple threads in one process, multiple operator instances in one runtime, or multiple processes/nodes in a cluster.

These three scopes are not equivalent. A static `Map` or `ConcurrentHashMap` is only shared within the same JVM; it does not replicate across machines nor persist across process stops.

```mermaid
flowchart TD
    W1["Worker 1"] --> S["Shared state service / database"]
    W2["Worker 2"] --> S
    W3["Worker 3"] --> S
    S --> P["Persistent storage"]
```

Shared state is useful when multiple workers must read common configuration, coordinate global quotas, or update an entity that cannot be pinned to one partition. However, it introduces network overhead, contention, and consistency requirements.

### Shared memory within one JVM

Within the same JVM, `ConcurrentHashMap`, `AtomicLong`, locks, or other concurrent structures can share state across threads. These structures only protect operations per their contract; a multi-step business workflow may still require locks or transactions.

For example, incrementing a process-wide counter:

```java
import java.util.concurrent.atomic.LongAdder;

public final class ProcessSharedMetrics {
    private final LongAdder acceptedEvents = new LongAdder();

    public void recordAccepted() {
        acceptedEvents.increment();
    }

    public long totalAccepted() {
        return acceptedEvents.sum();
    }
}
```

`LongAdder` fits statistical counters with high thread write concurrency. A read during updates may observe a transient snapshot; it is not a transaction for business state. Nor is this counter shared across JVMs or recovered after restart unless exported/persisted separately.

### Shared state via a database or state service

When state must be accessed from multiple processes, an external mechanism with explicit atomicity and consistency contracts is required. For instance, a database can perform addition directly in a single statement:

```sql
UPDATE account_balance
SET balance = balance + :delta,
    version = version + 1
WHERE account_id = :account_id;
```

An atomic update statement avoids unsafe read-then-write patterns when the database executes the update in an appropriate transaction. Still, the application must check affected row counts, balance constraints, conflict retries, and request idempotency.

For distributed shared state, define consistency (latest read vs. eventual consistency), atomicity (which fields change together), concurrency control (versioning, compare-and-set, locks, or transactions), failure semantics (timeout before vs. after commit), and availability policy when the store is unreachable.

Do not default to a single shared mutable object across all workers. It can become a bottleneck, increase network round-trips, or create a single point of failure.

## 5. Comparing the three state scopes

| Criterion | Local state | Keyed state | Shared state |
| --- | --- | --- | --- |
| Logical ownership | Operator instance/worker | Key or key-group | Multiple workers/operators |
| Typical storage | Worker RAM, local state backend | Key-partitioned state backend | Shared store, database, service, or shared memory |
| Access | Usually fast, no network needed | Fast when key belongs to current partition | May require locks, network, or transactions |
| Parallelism | Across instances | Across keys/partitions | Multiple workers contend on state |
| Ordering | Per instance if runtime serializes | Can be sequential per key if runtime guarantees | Must be defined via transactions/versions/locks |
| Scale out | Add instances, each with its own state | Split keys/partitions and redistribute state | Scale shared store capacity or sharding |
| Recovery | Requires checkpoint or persistence | Requires snapshot/restore per key | Depends on store durability and replication |
| Main risks | State loss or divergence across workers | Hot keys, wrong partitioning, state migration | Contention, stale reads, conflicts, store outages |
| Best suited for | Local counters/caches, intermediate state | Per-entity business state | Shared config, global quotas, multi-worker coordination |

No single state type is always best. Choose the smallest scope that satisfies consistency requirements. The more widely state is shared, the costlier coordination becomes; the more local state is, the more carefully cross-worker aggregation or synchronization must be designed.

## 6. Synchronization and consistency during state updates

Stateful operators must define what happens when multiple events update the same state simultaneously.

### Serialize per instance or per key

If the runtime guarantees an operator instance processes only one callback at a time, local state can be updated sequentially without per-field locks. If multiple callbacks run concurrently, explicit synchronization is required.

With keyed state, events for the same key can be serialized in a mailbox or partition. Different keys still run in parallel. This approach typically preserves correctness without locking the entire operator.

Do not assume every runtime automatically serializes by key. Check the specific scheduler and state API contracts.

### Atomic updates and lost updates

Suppose two workers both read a counter as 10, each increments by 1, and writes back 11. The final result is 11 instead of 12. This is a lost update caused by non-atomic read-modify-write operations.

Solutions include serializing updates at a single owner, using atomic increments/compare-and-set, database transactions and locks, versioning to detect conflicts and retry, or associative/commutative aggregation if business rules allow.

### Idempotency and duplicate events

In distributed systems, retries or redeliveries can cause an event to be processed multiple times. If state adds funds or increments counters on each receipt, duplicates corrupt results. An event ID/idempotency key, deduplication state, or a transaction combining result persistence and marking the event processed is needed.

Exactly-once processing must consider the entire path from source to state backend to sink. Snapshotting state properly does not automatically guarantee external side effects happen once. Sinks need transactions, idempotency, or an appropriate commit protocol.

## 7. State lifecycle: creation, expiration, checkpointing, and recovery

State must not only be updated correctly; it must also be created and removed at the right time.

### Initialization and deletion

- Local state can be created when an operator instance starts.
- Keyed state is typically created when a key first appears or when the runtime allocates a state handle.
- Shared state can be initialized via migrations, seed data, or administrative workflows.
- State may expire by TTL, be deleted when an entity ends its lifecycle, or be compacted when no longer needed.

TTL must align with business meaning. Deleting state too early can treat late events as new; retaining state forever increases memory and snapshot costs.

### Checkpointing

Checkpointing captures a consistent point of state so the system can recover from failures. In a dataflow runtime, checkpointing usually coordinates operator state with source offsets/positions and the state of in-flight items between operators.

```mermaid
flowchart TD
    A["Source offsets"] --> C["Checkpoint coordinator"]
    B["Operator state"] --> C
    D["In-flight / channel state"] --> C
    C --> S["Durable checkpoint"]
    S --> R["Restore after failure"]
```

Snapshotting state without recording source progress or in-flight channel data under a consistent protocol can cause recovery to drop or duplicate events.

### Restore and rebalancing

When a worker restarts, the runtime can restore local/operator state from a checkpoint. When a partition moves to another worker, the corresponding keyed state must be transferred or reloaded into the new owner. This requires stable operator and state identifiers, managed key/partition mappings, versioned and schema-compatible snapshots, rules for handling events during partition transfer, and preventing two workers from inadvertently owning the same key simultaneously.

Shared state can be durably stored in a database, yet still requires handling connection recovery, in-flight transactions, expired locks, and post-timeout retries.

### Schema evolution

When state structure changes, older checkpoints may be unreadable by new code. Schema versioning, defaults for new fields, migrations, or compatibility policies are needed. Do not alter state data types without a migration plan and restore verification.

## 8. State in windows and time-based processing

Windowed processing is a common example of keyed state. The system maintains elements or aggregates per key and per window:

```text
state[(customerId, windowStart)] = {
    count,
    totalAmount,
    maxEventTime
}
```

When the watermark crosses the window close threshold, the operator can emit results and delete state per policy. If late events are allowed, the window may be updated or emit adjusted results.

Window state must manage key and window identity, event-time timestamps and watermarks, triggers/timers, allowed lateness, emission policies, TTL/cleanup, and state/timer checkpointing.

If a key creates too many windows or events arrive late continuously, state can grow rapidly. Bound lateness, set TTLs, and monitor open window counts.

## 9. Choosing state scope based on requirements

Before picking storage, answer:

1. Does state belong to one worker, one business key, or the entire application?
2. Which events must update state in order?
3. Do multiple workers need to read/write concurrently?
4. What is the maximum acceptable read/write latency?
5. Is losing state on restart acceptable?
6. Can state be recomputed from an event log, or must it be snapshotted?
7. Does state have a TTL or an explicit end-of-life?
8. When scaling out or changing partition counts, how is state migrated?

| Requirement | Scope to consider |
| --- | --- |
| Counting records processed by one worker | Local state |
| Tracking balance per individual account | Keyed state by `accountId` |
| Computing rolling count per device | Keyed state by `deviceId` and window |
| Sharing read-heavy, rarely updated configuration | Shared config store with cache/versioning |
| System-wide request rate limiting | Shared atomic store or quota service |
| Total pipeline-wide event count | Local partial counters then aggregate, or metrics backend |
| Preventing duplicates across workers | Deduplication state by event ID with persistence/checkpointing |

Sometimes a hybrid works best: local cache for fast reads, keyed state for per-entity logic, and a shared store as the authoritative data source. Versioning/invalidation is then required so caches do not break consistency.

## 10. Comprehensive example: all three state scopes in one pipeline

Suppose a system receives transactions from many accounts:

```mermaid
flowchart LR
    S["Transaction source"] --> K["Partition by accountId"]
    K --> W["Account processor"]
    W <--> KS[("Keyed balance state")]
    W --> L["Local metrics counter"]
    W --> SH["Shared risk limits"]
    KS --> O["Transaction result"]
    SH --> W
```

- **Local metrics counter:** each worker counts the transactions it processes. Counters can be exported and summed for system-wide observability.
- **Keyed balance state:** each `accountId` has its own balance and version. Transactions for the same account must update in accordance with ordering rules.
- **Shared risk limits:** multiple workers read shared limits or check quotas. Quota updates require atomic operations/transactions if exceeding limits due to race conditions is disallowed.

If a worker restarts, local metrics may be restored or reset depending on measurement goals; keyed balances require checkpoint/restore; shared risk limits must remain durable in the shared store. Recovery policies need not be identical across all three state types.

## 11. Testing and observing state

Testing stateful pipelines must verify both values and lifecycle:

| Test case | What to verify |
| --- | --- |
| Two events for same key | State updates with proper ordering/atomicity |
| Two different keys | Can process in parallel without mixing state |
| Duplicate event | Does not double-add or apply unintended side effects twice |
| Worker restart | State restores accurately from checkpoint |
| Rebalance/partition migration | Keys still have a single valid owner and no state is lost |
| TTL expiration | State is removed at the exact business time |
| Late event | Window/state updates according to allowed lateness |
| Concurrent shared update | No lost updates or quota overruns |
| Shared store timeout | Retries/fallbacks do not cause duplicate updates |
| New schema reading old checkpoint | Migration/compatibility works |

Metrics to monitor include key counts and state sizes per operator/partition, state read/write latency, checkpoint duration/size/failure rate, restore duration, TTL evictions, hot keys/partition skew, lock wait/conflict/retry counts, shared store availability and stale-read rates, and duplicate/dedup hit rates.

Do not monitor only total state size. A partition may be small in bytes yet contain a hot key causing severe contention; conversely, many tiny keys can inflate metadata and checkpoint overhead.

## 12. Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Treating local state as global state | Each worker holds different values | Aggregate or use a shared store with clear contracts |
| Using shared mutable state for every update | Contention and bottlenecks | Move state to keyed or local aggregation |
| Picking a key misaligned with entity | Updates to same entity split or unrelated entities locked together | Choose key matching unit of business consistency |
| Assuming keyed state is always serialized | Race conditions when runtime allows concurrent callbacks | Verify scheduler semantics or synchronize |
| Using `ConcurrentHashMap` instead of business transactions | Read-modify-write steps can still race | Atomic operations, locks, or transactions |
| Not checkpointing state | Restarts lose accumulated data | Snapshots/persistence and restore |
| Checkpointing state without coordinating source progress | May lose or double-process events | Consistent checkpoints with source/channel state |
| TTL too short or no TTL | Losing needed state or unbounded state growth | Set TTL matching business lifecycle |
| Ignoring hot keys | One partition becomes a bottleneck | Optimize key strategy or partial aggregation |
| Retrying non-idempotent shared updates | Counters/balances updated twice | Idempotency keys and transactions |

## 13. Self-check exercises

**Q1.** Three workers have local counters of 20, 30, and 50 respectively. Can you read Worker 1's counter and treat it as the system-wide total?

*Answer:* No. That is only the count processed by Worker 1. To get the total, aggregate the counters or use a suitably scoped metrics/state store.

**Q2.** Transactions for the same `accountId` must update the balance in order. How should state be organized?

*Answer:* Use keyed state by `accountId`, route identical keys to the same logical partition, and ensure updates are serialized/atomic per runtime contract.

**Q3.** Does a `ConcurrentHashMap` in a JVM automatically share state with a worker on another machine?

*Answer:* No. It only shares within the same process/JVM. Cross-machine state requires a distributed store or protocol.

**Q4.** Two workers both read remaining quota as 1, each checks and decrements quota independently. What can happen?

*Answer:* Both can accept requests and exceed the quota. Checking and decrementing quota must be an atomic operation in a shared store or serialized at a single owner.

**Q5.** Operator state is checkpointed without saving source progress. What is the risk?

*Answer:* After restore, the source may replay or skip events relative to the restored state. Checkpoints must be consistent between state and source/channel progress.

**Q6.** When a key becomes inactive, why should there be a TTL or cleanup policy?

*Answer:* To free unneeded state and curb memory/checkpoint growth. The TTL must be long enough not to evict state still needed by late events.

## Key takeaways

**Local state** belongs to an operator instance/worker; **keyed state** belongs to a business key and routes to the partition owning that key; **shared state** is accessed by multiple workers via a sharing mechanism. Keyed state physically resides on workers but has logical ownership per key. Shared memory inside one JVM is not shared state across nodes.

Choose state scope by the required unit of consistency, specify serialized/atomic updates, manage key skew and lifecycle, and design checkpoint/restore alongside retry/idempotency. When ownership and consistency are clearly defined, pipelines can run in parallel across keys while keeping per-entity state accurate and recoverable after failures.