# State Ownership When Increasing Parallelism

## 1. Why can adding workers corrupt data?

In **Dataflow Programming**, an actor may process each event independently or maintain state across multiple activations. For instance, an actor computing revenue per customer must remember the current total; an actor tracking account balances must apply transactions in proper order; an actor detecting anomalous devices must keep recent history per device.

When a system has only one worker, all events might happen to be processed sequentially. When scaling up to multiple workers, two events updating the same state can run concurrently:

```text
state[customer-A] = 100

Worker 1 reads 100, adds 20 -> plans to write 120
Worker 2 reads 100, adds 30 -> plans to write 130

If both overwrite:
Final result may be 120 or 130
Correct result must be 150
```

This is a **lost update**: an update disappears because concurrent tasks read the same state version and overwrite each other's results. Adding workers boosted throughput on independent branches, yet exposed state ownership and synchronization bugs.

**State ownership** defines which component is authorized to read, update, and publish a new version of a piece of state at any given time. When increasing parallelism, the system must preserve these invariants:

- All updates to the same state obey a defined ordering or synchronization rule.
- Two workers never concurrently write the same state in a way that loses updates.
- Events route to the right state owner.
- When ownership transfers, state and source read positions transfer consistently.
- Retries, replays, and late results do not double-apply state or allow stale owners to overwrite it.

```mermaid
flowchart LR
    E["Events"] --> R["Route by key"]
    R --> W1["Worker 1<br/>owns keys A, C"]
    R --> W2["Worker 2<br/>owns keys B, D"]
    W1 --> S1["State partition 1"]
    W2 --> S2["State partition 2"]
```

The core idea is **increasing parallelism across independent states**, while preserving consistent update rights within each state. Doing so requires understanding who owns state, how keys route, and how rescaling transfers ownership.

## 2. State and ownership: defining exactly what is owned

State is information retained across executions. It can be:

- **Keyed state:** state dedicated to a key such as `customerId`, `accountId`, or `deviceId`.
- **Operator state:** state belonging to an operator/partition, not necessarily bound to a business key.
- **Window state:** data accumulated within a time window.
- **Session state:** state of a session, which may merge on late events.
- **Timer state:** scheduled callbacks bound to a key or window.
- **External state:** data persisted in a database, Redis, or another storage service.

Ownership must answer three questions:

1. **Who is the writer?** One actor, one worker, one partition owner, or multiple writers with a synchronization protocol?
2. **What is the state scope?** One key, one partition, one window, or the entire operator?
3. **What is the owner's lifecycle?** How long does ownership last, who takes over on failure, and where is state restored from?

A worker can own many keys. A key can move between workers during rescaling, yet at any logical point only one owner should hold commit authority under a single-writer model. A shared-state system can allow multiple writers, provided the database or synchronization protocol resolves contention.

### 2.1. State ownership differs from memory access

Two workers might both reach a database record, yet that does not dictate who has valid update authority. Conversely, an in-memory state map can reside on one worker and require no locks if the runtime ensures all partition updates run sequentially.

**Ownership is a system-level consistency rule**, not merely an object's physical location. It must hold across:

- Multiple threads within a process.
- Multiple processes or containers.
- Restarts and recovery.
- Rebalancing/rescaling.
- Retries and replays.
- Changes to partitioners or state schemas.

### 2.2. Business key, partition key, and state key

These keys are related yet not always identical:

| Key type | Role | Example |
| --- | --- | --- |
| **Business key** | Identifies a business entity. | `customerId=C-10`. |
| **State key** | Identifies the state entry to update. | `(tenantId, customerId)`. |
| **Partition key** | Determines which partition an event routes to. | `hash(stateKey) mod P`. |
| **Event ID** | Identifies an event for deduplication/replay. | `eventId=evt-901`. |

If `customerId` can collide across tenants, using `customerId` alone as the state key mixes two tenants' data. A composite key `(tenantId, customerId)` is better suited.

Event IDs do not replace state keys. Many distinct events can update the same state key; an event ID usually identifies a single event emission.

## 3. State ownership models

No single model fits every kind of state. The choice depends on ordering needs, throughput, latency, transaction scope, and fault tolerance.

| Model | How it works | Pros | Trade-offs |
| --- | --- | --- | --- |
| **Single-writer per key/partition** | One owner handles all updates for a key or partition. | Easy to preserve order; often lock-free for local state. | A hot key is capped by one owner's capacity. |
| **Actor/mailbox** | Messages for an actor queue up; actor processes its private state sequentially. | Clean state isolation and coordination. | Mailbox needs bounds; an actor can bottleneck. |
| **Shared state + synchronization** | Multiple workers update shared storage via transactions, locks, or CAS. | Easy data sharing across workers. | Contention, latency, and sync overhead. |
| **Partitioned state** | State splits into shards/partitions; each shard has an owner. | Scales with partitions and workers. | Requires routing, rebalancing, and state migration. |
| **Replicated state / CRDT** | Multiple replicas update locally and merge via convergent rules. | Can boost availability and distributed writes. | Fits only updates with valid merge semantics. |
| **Event-sourced state** | Event log is the source of truth; state is a rebuilt projection. | Provides auditability and replayability. | Requires managing logs, projections, versions, and replays. |

### 3.1. Single-writer per key

Each key is assigned to one owner at a time. All events with that key route to that owner. The owner processes sequentially or via a mechanism guaranteeing per-key ordering.

For example, all transactions for `account-42` route to the same state owner. The owner reads the balance, applies the transaction, and writes the new version. Other accounts still run in parallel on other workers.

### 3.2. Actors and mailboxes

An actor holds private state and receives messages via a mailbox. An actor processes messages sequentially, preventing concurrent multi-threaded mutation inside the actor.

```mermaid
flowchart LR
    E1["Event A"] --> M["Mailbox<br/>Account 42"]
    E2["Event B"] --> M
    E3["Event C"] --> M
    M --> A["Actor<br/>single state owner"]
    A --> S["Balance state"]
```

Mailboxes must have capacity bounds or overflow policies. If messages arrive faster than the actor processes them, an unbounded mailbox grows memory indefinitely. The actor model clarifies ownership, but does not automatically provide backpressure, durability, or exactly-once semantics.

### 3.3. Synchronized shared state

Multiple workers can update the same record if storage offers suitable primitives:

- Transactions with isolation levels sufficient for invariants.
- Compare-and-set (CAS) on versions.
- Atomic increments for simple additions.
- Distributed locks with leases and fencing tokens.
- Stored procedures or conditional updates.

Versioned update example:

```text
read balance=100, version=7
compute balance=120
UPDATE account
SET balance=120, version=8
WHERE account_id='A-1' AND version=7

If update count = 0:
  state changed; re-read and retry per policy
```

CAS prevents overwriting a modified version, yet callers must still handle conflicts, bounded retries, and related side effects.

### 3.4. Replicated state and CRDTs

Some state can be updated independently across replicas and merged via convergent merge rules. For instance, certain distributed counters can use CRDT structures.

Not all state merges safely. Account balances, conditional order state transitions, or global quotas typically carry invariants needing tight coordination. You cannot simply sum two balance replicas if the same transaction applied to both.

## 4. Keyed state and routing by key

In dataflow, **keyed state** is state accessed via a logical key. For single-writer to work, events with the same state key must route consistently to the same state owner within a partitioning epoch.

A common rule:

\[
\operatorname{partition}(k)=\operatorname{floorMod}(hash(k),P)
\]

Where:

- `k` is the state key.
- `hash(k)` is the designated hash function.
- `P` is the logical partition count.

```mermaid
flowchart TB
    E["Incoming events"] --> K["Extract state key"]
    K --> H["Partitioner"]
    H --> P0["Partition 0<br/>keys A, D"]
    H --> P1["Partition 1<br/>keys B, E"]
    H --> P2["Partition 2<br/>keys C, F"]
    P0 --> W0["Owner Worker 0"]
    P1 --> W1["Owner Worker 1"]
    P2 --> W2["Owner Worker 2"]
```

What matters is not that events for a key hit the exact same physical machine forever. When rescaling, owners can change. What must hold is **routing consistent with the active ownership mapping**, and mapping changes must follow a safe state transfer protocol.

### 4.1. Matching partitioners across related operators

If operator A creates state by `customerId` and operator B further updates state by that same key, both operators need compatible partitioning rules or an explicit exchange step. Otherwise, events may arrive at a worker lacking the needed state.

Two streams sharing a `customerId` field are not automatically co-partitioned. They must share:

- Key normalization rules.
- Hash algorithm or custom partitioner.
- Partition count and mapping version.
- Key serialization format if routing across languages/runtimes.

### 4.2. Partitions are not keys

One partition typically holds many keys. A worker can own many partitions; each key belongs to exactly one partition in a given mapping.

With 256 logical partitions across 8 workers, each worker might handle roughly 32 partitions. Adding a 9th worker lets the system shift some partitions onto the new worker without changing individual key identities.

### 4.3. Keeping partition IDs stable

Using `hash(key) % workerCount` directly shifts many keys' mappings whenever workers are added. A common technique uses a fixed number of **virtual partitions/shards**, then maps shards onto physical workers.

Example:

```text
state key -> virtual shard -> worker

Before rescale:
shard 0..31   -> Worker A
shard 32..63  -> Worker B
shard 64..95  -> Worker C

After rescale:
shard 0..23   -> Worker A
shard 24..47  -> Worker B
shard 48..71  -> Worker C
shard 72..95  -> Worker D
```

Virtual shards do not eliminate state migration; they make the unit of transfer explicit and avoid re-hashing every key when adding workers.

## 5. Increasing parallelism is not increasing partition count

These two settings have distinct effects:

- **Parallelism:** number of tasks/workers able to process concurrently.
- **Partition count:** number of logical data/state units split apart.

Keeping partition count fixed while adding workers lets the scheduler spread existing partitions across more workers. If partition count is smaller than worker count, some workers sit idle with no partitions.

Increasing partition count requires revisiting mappings and potentially migrating state. Adding workers without raising partition counts may not boost throughput if existing partitions are already busy or a hot key dominates traffic.

| Change | Primary impact | What to verify |
| --- | --- | --- |
| Increase workers, keep partition count | Changes owners of some partitions. | State migration, assignment, and routing epochs. |
| Increase partition count | Alters key splitting and shard count. | Repartitioning, migration, ordering, and compatibility. |
| Increase threads inside one worker | More concurrent tasks within a process. | Concurrent access to state maps; whether executor keeps per-key order. |
| Add replicas to shared store | Scales storage capacity or availability. | Consistency, replication lag, and write conflicts. |
| Split hot key into subkeys | One logical key handled across sub-shards. | Whether calculation merges cleanly; whether final aggregation preserves invariants. |

## 6. Why can changing worker count lose state?

Suppose initial mapping is:

```text
partition(key) = floorMod(hash(key), 2)

Worker 0 owns partition 0
Worker 1 owns partition 1
```

Scaling to 3 partitions with the same formula:

```text
partition(key) = floorMod(hash(key), 3)
```

Many keys shift partitions. Changing routing without moving state sends new events for a key to the new worker with empty state while old state stays on the previous worker.

Consequences:

- Counters restart from 0 or lose partial totals.
- One key has two state copies and two concurrent writers.
- Old and new events process out of order.
- Checkpoints record new offsets while state snapshots miss corresponding updates.
- Retries may apply an event once on the old owner and once on the new owner.

**Rescaling is an ownership change**, not merely changing thread or container counts.

## 7. Safe rescaling and state transfer procedure

Transferring ownership must synchronize three things: **state**, **source read position**, and **write authority**. Exact steps vary by engine, but a conceptual workflow includes:

```mermaid
flowchart TB
    A["Select shards to move"] --> B["Block or drain new events"]
    B --> C["Await in-flight updates"]
    C --> D["Snapshot state + source position"]
    D --> E["Transfer snapshot to new owner"]
    E --> F["Restore and verify state"]
    F --> G["Grant new ownership epoch"]
    G --> H["Update routing"]
    H --> I["Resume consumption"]
```

### 7.1. Choosing the unit of transfer

You can move a partition, virtual shard, or key range. Smaller units enable flexible load balancing at higher metadata and coordination cost. Larger units are easier to manage yet risk skew.

### 7.2. Pausing intake and draining

Before snapshotting, establish which event boundary has been processed. Pause source partitions, block shard admission, or use runtime-coordinated checkpoint barriers.

Never snapshot while a state update is still in flight yet the source offset is already marked past that event. Doing so drops updates on restore.

### 7.3. Snapshotting state with source position

Checkpoints must pair state with the matching source position (offset, sequence, or cursor). A consistent checkpoint ensures:

- Events before the boundary are reflected in state.
- Events after the boundary will be replayed or read next.
- No gap exists between state snapshot and source position.
- If events reprocess, deduplication or transactional semantics prevent corrupting state.

### 7.4. Restoring before switching routing

The new owner must fully restore state and validate schema/version before receiving new events. Switching routing before restore finishes routes events to missing state.

### 7.5. Fencing the old owner

Leases alone may be insufficient. If an old worker suffers a network partition and misses lease revocation, it can keep running and sending writes even after a new worker took over.

A monotonically increasing **fencing token/epoch** enables storage to reject writes from stale owners:

```text
partition 17, epoch 41 -> Worker A
partition 17, epoch 42 -> Worker B

Ownership grant atomically sets currentEpoch = 42
Storage accepts a write only when write.epoch == currentEpoch
Storage rejects stale writes with epoch 41
```

Granting the new epoch and checking it on every write must be protected atomically at the state store. Once epoch 42 is active, storage rejects epoch 41 and also rejects higher epochs not issued and registered by the coordinator. Merely attaching an epoch to messages without sink verification still allows stale owners to overwrite.

### 7.6. Cutover and resuming

Once the new owner restores and receives its epoch, update routing so new events reach the new owner. After confirming the old owner can no longer commit, release old snapshots/buffers per retention policy.

Rescaling may incur brief downtime or run nearly continuously using barriers and complex handoffs. Never claim zero downtime or exactly-once unless the runtime and sink actually provide those guarantees.

## 8. Ordering, concurrency, and per-key consistency

Single-writer typically preserves update ordering per key, yet you must specify **which order** must be preserved:

- Producer send order.
- Broker storage order within a partition.
- Business-assigned sequence numbers.
- Event time.
- Scheduler task arrival order.

These orders do not always match. Event time can arrive late; two producers can send concurrently; schedulers can receive callbacks in a different order than event occurrence.

### 8.1. Per-key ordering is not global ordering

Systems usually only need ordering per account or per order. All keys system-wide need not run sequentially. Partitioning enables:

```text
Account A: A1 -> A2 -> A3
Account B: B1 -> B2
Account C: C1 -> C2 -> C3

Chains A, B, C can run in parallel.
```

If business logic demands global order, a global sequencer/coordinator is needed, usually reducing scalability and increasing latency.

### 8.2. CompletableFuture does not automatically preserve per-key order

Calling `CompletableFuture.supplyAsync` repeatedly on a multi-worker pool does not guarantee two same-key tasks run sequentially. If two callbacks read and write a mutable map, race conditions still happen.

Use one of these mechanisms:

- Serial executor/mailbox per key or partition.
- Chaining futures per key so each task awaits the prior one.
- Locks/transactions/CAS on shared state.
- A keyed stream processor guaranteeing ownership and ordering.

Do not lock the entire graph if synchronization is only required per key; global locks eliminate parallel gains.

## 9. Java 17 example: each partition has a sequential state owner

This example uses multiple executors, each having exactly one worker thread and its own state map. Events route by key to a partition; same-partition events run sequentially, while different partitions run concurrently.

```mermaid
flowchart LR
    A["key=A"] --> P0["partition 0"]
    C["key=C"] --> P0
    B["key=B"] --> P1["partition 1"]
    D["key=D"] --> P1
    P0 --> E0["Single-thread executor 0<br/>State map 0"]
    P1 --> E1["Single-thread executor 1<br/>State map 1"]
```

**Java 17+** code, saved as `PartitionOwnedStateDemo.java`:

```java
import java.util.ArrayList;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ArrayBlockingQueue;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.ThreadPoolExecutor;
import java.util.concurrent.TimeUnit;

public final class PartitionOwnedStateDemo implements AutoCloseable {
    private final List<ThreadPoolExecutor> executors = new ArrayList<>();
    private final List<Map<String, Long>> stateByPartition = new ArrayList<>();

    public PartitionOwnedStateDemo(int partitionCount, int queueCapacity) {
        if (partitionCount <= 0 || queueCapacity <= 0) {
            throw new IllegalArgumentException("Invalid capacity");
        }
        for (int i = 0; i < partitionCount; i++) {
            executors.add(new ThreadPoolExecutor(
                    1,
                    1,
                    0L,
                    TimeUnit.MILLISECONDS,
                    new ArrayBlockingQueue<>(queueCapacity),
                    new ThreadPoolExecutor.AbortPolicy()));
            stateByPartition.add(new HashMap<>());
        }
    }

    private int partitionFor(String key) {
        return Math.floorMod(key.hashCode(), executors.size());
    }

    public CompletableFuture<Long> add(String key, long delta) {
        Objects.requireNonNull(key, "key");
        if (key.isBlank()) {
            throw new IllegalArgumentException("Blank state key");
        }
        int partition = partitionFor(key);

        // Only this partition's executor accesses the corresponding map.
        // The single-thread executor serializes updates within the partition.
        return CompletableFuture.supplyAsync(() -> {
            Map<String, Long> state = stateByPartition.get(partition);
            long oldValue = state.getOrDefault(key, 0L);
            long newValue = Math.addExact(oldValue, delta);
            state.put(key, newValue);
            return newValue;
        }, executors.get(partition));
    }

    @Override
    public void close() {
        executors.forEach(ThreadPoolExecutor::shutdown);
        for (ThreadPoolExecutor executor : executors) {
            try {
                if (!executor.awaitTermination(5, TimeUnit.SECONDS)) {
                    executor.shutdownNow();
                }
            } catch (InterruptedException e) {
                executors.forEach(ThreadPoolExecutor::shutdownNow);
                Thread.currentThread().interrupt();
                return;
            }
        }
    }

    public static void main(String[] args) {
        try (PartitionOwnedStateDemo processor =
                     new PartitionOwnedStateDemo(4, 100)) {
            CompletableFuture<Long> a1 = processor.add("customer-A", 100);
            CompletableFuture<Long> b1 = processor.add("customer-B", 50);
            CompletableFuture<Long> a2 = processor.add("customer-A", 25);

            CompletableFuture.allOf(a1, b1, a2).join();

            System.out.println("A after first event = " + a1.join());
            System.out.println("B after first event = " + b1.join());
            System.out.println("A after second event = " + a2.join());
        }
    }
}
```

Output for the two `customer-A` events submitted sequentially in `main`:

```text
A after first event = 100
B after first event = 50
A after second event = 125
```

### 9.1. Why does the state map need no locks?

- Each partition has one `ThreadPoolExecutor` with one worker thread.
- All events with the same key go to the same partition via `partitionFor`.
- Only that partition's worker accesses its state map.
- Updates inside a partition execute sequentially; other partitions run concurrently.

The map is not shared across workers. This is the **single-writer per partition** model—not because `HashMap` is thread-safe, but because access is restricted by ownership.

### 9.2. Limitations to understand

- Distinct keys hashing to the same partition still serialize together; raising partition counts increases parallelism yet requires migration.
- Order is guaranteed in task submission order at the executor. If multiple producers submit concurrently, arrival order may differ from event time; sequencing/reordering is needed if business logic demands it.
- Queues are bounded. When full, `AbortPolicy` rejects submissions with `RejectedExecutionException`; callers must handle admission/retries. Never use `CallerRunsPolicy` here because running tasks on the caller thread breaks single-writer guarantees.
- The example keeps state in RAM; process restarts lose state. Production requires checkpoints or durable state backends.
- No rescaling protocol exists; partition count is fixed for this instance's lifetime.

## 10. Shared state: when are locks, transactions, or CAS needed?

Routing every update to a single owner is not always possible. Some state is accessed by multiple services or requires atomic multi-key updates. Shared storage must then provide primitives preserving invariants.

### 10.1. Atomic increments

If an operation merely adds an independent value, storage may offer atomic increments, simpler than application-level read-modify-write. However, if conditions like "balance must stay non-negative" apply, check and update must combine in one transaction/atomic operation.

### 10.2. Optimistic concurrency and CAS

Each record carries a version. A worker reads version `v`, computes new state, and updates conditionally if version is still `v`. If another worker wrote first, CAS fails and the worker must re-read.

CAS fits low-contention workloads. If a hot key updates constantly, retries spike and throughput drops.

### 10.3. Pessimistic locks and transactions

Pessimistic locks hold locks throughout updates. They protect complex invariants yet increase wait times, deadlocks, and lower parallelism. When updating multiple keys, enforce lock acquisition order or use a transaction manager to curb deadlocks.

### 10.4. Distributed locks need fencing

Lock leases can expire while the old owner keeps executing due to long pauses or network partitions. Once a new owner acquires the lock, both may believe they are owner.

Monotonically increasing fencing tokens checked by storage on every write reject stale owners. Locks coordinate who should act; fencing protects sinks from stale writes.

## 11. Migrating state when raising parallelism: partition example

Suppose a system has 4 virtual partitions and 2 workers:

```mermaid
flowchart TB
    subgraph old["Before rescale"]
        P0["P0"] --> A["Worker A"]
        P1["P1"] --> A
        P2["P2"] --> B["Worker B"]
        P3["P3"] --> B
    end
    subgraph new["After rescale"]
        Q0["P0"] --> C["Worker C"]
        Q1["P1"] --> A2["Worker A"]
        Q2["P2"] --> B2["Worker B"]
        Q3["P3"] --> C
    end
```

After rescaling, P0 and P3 move to Worker C. State for those two partitions must be snapshotted from old owners and restored on the new owner. P1/P2 can stay on current workers if the runtime allows.

A partition transfer must store at least:

- State of all keys belonging to the partition.
- Timer/window metadata, if any.
- Corresponding source offsets or sequences.
- State snapshot schema/version.
- Ownership epoch and routing metadata.
- In-flight details if the runtime supports checkpointing during active tasks.

If state resides in an external store without physical movement, ownership mappings and fencing still need updating so only the new owner can commit.

### 11.1. Stop-the-world handoff

A simple approach pauses sources/partitions, drains running work, snapshots state and offsets, transfers state, updates owners, and resumes. This is straightforward to reason about, at the cost of brief downtime.

### 11.2. Checkpoint/barrier handoff

A runtime with coordinated checkpointing creates a consistent boundary across operators. State and source positions snapshot at the exact same logical point. The runtime then restores state and resumes from matching offsets.

Never snapshot state and offsets at unrelated timestamps and treat them as a consistent checkpoint. If state reflects events up to offset 100 while source resumes from 95, some events can double-apply; if source resumes from 105, events 101–104 can be lost.

## 12. Hot keys and limits of single-owner

Partitioning lets many keys run in parallel, yet one hot key still has only one owner in the single-writer model. For instance, if 70% of events belong to `global-counter`, the partition owning that key bottlenecks even while other workers sit idle.

Options depend on semantics:

| Approach | When suitable | Trade-offs |
| --- | --- | --- |
| Increase partition count | Many keys with uneven spread. | Cannot split a single hot key. |
| Optimize owner processing | Per-key work can run faster. | Gains capped by CPU/I/O and ordering. |
| Local pre-aggregation | Sums/counts can aggregate before reaching owner. | Requires merging partial state and managing flushes. |
| Salting/sharded keys | Computation splits into independent shards. | Needs final reduce step; unsuitable for sequential state. |
| Separate read/write models | Reads use replicas/caches; writes keep an owner. | Must handle consistency and read lag. |
| Shared atomic primitives | Storage supports simple atomic operations. | Can shift hotspot to storage. |

### 12.1. When is salting possible?

Counting events or summing revenue can split key `A` into `(A, shard-0)`, `(A, shard-1)` and combine partial aggregates:

```text
shard 0: customer-A -> sum 120
shard 1: customer-A -> sum  80
shard 2: customer-A -> sum 100

final reduce: customer-A -> sum 300
```

However, updating account balances, real-time credit checks, or ordered order transitions cannot be split arbitrarily like this. Business invariants must hold; if a sequential key-wide decision is needed, an owner must still coordinate it.

## 13. Multi-key state and transactions

A task may need to update multiple keys together, such as transferring 100 units from account A to B. If the two keys live in different partitions, single-writer per key does not automatically create a cross-partition atomic transaction.

Options:

- Use database transactions if state shares the same transactional store.
- Use a coordinator/transaction protocol for distributed commits.
- Use sagas with steps and compensating actions if eventual consistency fits business rules.
- Design aggregate boundaries so atomically updated state shares one owner, if reasonable.

For instance, a money transfer cannot run two independent writes and assume both always succeed:

```text
debit(A, 100) succeeds
process crashes
credit(B, 100) never runs
```

Systems need transactions or recovery workflows so money is not lost. Increasing parallelism does not erase atomicity requirements; it forces transaction boundaries to be specified explicitly.

## 14. Failures, replays, and state recovery

When a partition-owning worker fails, the new owner must restore state from checkpoints/snapshots and resume from the proper source position.

Conceptual recovery sequence:

1. Ensure the old owner is no longer allowed to commit.
2. Select the latest consistent checkpoint.
3. Restore partition state and metadata.
4. Grant a new ownership epoch.
5. Route/replay events from the appropriate offset.
6. Deduplicate or commit per runtime/sink semantics.
7. Resume emitting outputs.

### 14.1. At-least-once and duplicate updates

If events replay after a checkpoint, `state = state + amount` can add twice. Mitigations:

- Deduplicate via event IDs and store seen IDs within an appropriate scope.
- Use transactional state/offsets if the runtime supports them.
- Use idempotent sinks keyed by event/version.
- Ensure retries of the same activation cause no duplicate side effects.

### 14.2. Stale owners and split brain

If both old and new owners believe they own a partition, the system enters split brain. States can diverge and overwrite each other. Ownership epochs/fencing must be enforced at commit time in storage, not merely via coordinator notifications.

### 14.3. State schema migration

When new code changes state layout, older snapshots must be readable via compatible schemas or migrated. Snapshot versions must be persisted explicitly. Rescaling and schema migration are separate concerns that may coincide; control their ordering and rollback capability.

## 15. Observing state ownership

Looking at overall CPU alone cannot reveal ownership issues. Monitor per worker, partition, and key group:

| Metric | Meaning | Signal to investigate |
| --- | --- | --- |
| Keys/partition | Number of keys managed per partition. | Heavily skewed distribution. |
| State bytes | State size per partition. | One partition growing abnormally. |
| Event rate/key | Update frequency per key. | Hot key dominating traffic. |
| Queue depth/age | Backlog waiting on owner. | Queue rising steadily or events waiting too long. |
| Processing latency | Time from arrival to state commit. | p95/p99 spikes after rescaling. |
| Lock/CAS conflicts | Contention updating shared state. | Rising retries/conflicts. |
| Ownership epoch | Active owner version. | Writes from stale epochs or erratic epoch jumps. |
| Migration duration | Time to transfer state. | Large partitions causing downtime. |
| Restore duration | Time to load snapshots. | Prolonged recovery. |
| Duplicate/late writes | Repeated or stale writes. | Potential consistency loss. |

Traces/logs should carry sanitized `stateKey`, `partitionId`, `workerId`, `epoch`, `eventId`, and `checkpointId`. Avoid high-cardinality keys as metric labels; use sampling, top-key reports, or controlled logs.

## 16. Common design mistakes

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Adding threads while sharing a raw `HashMap` | Race conditions, lost updates, or structural corruption. | Single-writer, concurrent primitives, or proper synchronization. |
| Using `hash(key) % workerCount` and changing worker count directly | Keys switch owners while state stays behind. | Virtual partitions and rescale protocol. |
| Migrating state without source offsets | Events can be lost or double-applied. | Consistent snapshots of state and source position. |
| Using leases without fencing stale owners | Old owner still writes after lease expires. | Sink-verified epochs/fencing. |
| Assuming `CompletableFuture` auto-orders per key | Two updates for same key run concurrently. | Serial executors/mailboxes or CAS/transactions. |
| Raising partition count to fix a single hot key | Key still funnels to one owner. | Partial aggregation/salting when semantics permit. |
| Global shared lock across all keys | Kills parallelism and spikes contention. | Per-key/partition locks or proper transaction boundaries. |
| Retrying without deduplication | Counters/sums double-applied. | Event IDs, idempotency, and consistent checkpoints. |
| Multi-key updates without transactions | Partial state updates on failure. | Transactions, coordinators, or sagas. |
| Unbounded owner queues | Memory grows endlessly when owner slows down. | Bounded queues, backpressure, and admission control. |

## 17. Process for designing state ownership when scaling parallelism

### Step 1 — Inventory state and invariants

For each state, specify key, value, update operations, validity rules, ordering requirements, and atomicity scope. For instance, balances require non-negative invariants; metric totals may only need addition.

### Step 2 — Choose an ownership model

Pick single-writer per key/partition, actors, shared transactional state, or replicated merges. Do not pick shared state merely because many workers need access; consider routing data to keep state local.

### Step 3 — Define keys and partitioners

Normalize keys, handle nulls, tenant boundaries, and versions. Choose logical partition counts, hash functions, and mapping versions. Operators sharing state must use compatible routing or explicit exchanges.

### Step 4 — Specify ordering and duplicate semantics

Define per-key ordering, sequence/event time, deduplication, retries, and idempotency. Never equate task arrival order with business order.

### Step 5 — Design rescaling before load requires it

Specify migration units, checkpoints, source positions, draining, restores, epochs/fencing, routing cutover, and rollbacks. Verify state schema compatibility.

### Step 6 — Bound resources

Configure bounded queues, in-flight activation caps, state size/TTL limits, and concurrency. Under owner overload, apply backpressure/rejection/spilling per policy instead of unbounded queues.

### Step 7 — Test failures and rescaling

Simulate worker crashes mid-update, restarts from checkpoints, event replays, stale owners, interrupted migrations, hot keys, and partition mapping changes. Verify state invariants after every scenario.

### Step 8 — Monitor after scaling

Compare throughput, latency, state bytes, queue age, and key distribution before/after rescaling. Confirm new workers actually handle load without introducing new hotspots.

## 18. Self-assessment exercises

**Exercise A — Lost update.** Initial state is 40. Two workers read 40; worker 1 adds 10, worker 2 adds 20 and writes. Why can the final result be wrong? Give two fixes.

**Hint:** overwrites cause lost updates, yielding 50 or 60 instead of 70. Use single-writer/serial executors or atomic increments/CAS/transactions.

**Exercise B — Partition mapping.** A system uses `floorMod(hash(key), 4)` and scales up to 5 partitions. What happens to state owners?

**Hint:** many keys switch partitions. State migration and routing cutover are required; do not merely change the modulus in the hash function.

**Exercise C — Single-writer.** Can accounts A and B update in parallel? Can one account receive two concurrent transactions?

**Hint:** A and B can run in parallel if state is independent. Two transactions for the same account require ordering or proper atomic synchronization.

**Exercise D — Rescaling.** Why must source offsets be snapshotted alongside state?

**Hint:** offsets indicate which events are already reflected in state. Inconsistency risks losing or double-replaying events.

**Exercise E — Hot key.** One key receives 80% of events. Does raising workers from 8 to 32 solve it?

**Hint:** not if the key stays on one sequential owner. Pre-aggregate/salt if mergeable; if sequential invariants are required, optimize the owner or adjust business design.

**Exercise F — Stale owner.** Worker A loses coordinator contact yet keeps writing; worker B already took the partition. What mechanism is needed at the sink?

**Hint:** monotonically increasing fencing epochs, and the sink must reject writes from older epochs.

**Exercise G — Multi-key transaction.** Transferring money from A to B across two partitions. Why are two independent writes insufficient?

**Hint:** failure between the two writes can debit without crediting. Distributed transactions, coordinators, or sagas with compensation are required.

## 19. Key takeaways

**State ownership defines who is authorized to update a piece of state and under what rules.** When increasing parallelism, the safe scaling path partitions state by key/partition so multiple owners process independent subsets, while keeping single-writer or synchronization protocols within each state requiring consistency.

Adding workers does not automatically make state safer. Align keys and partitioners, preserve business-scoped ordering, bound queues, handle duplicates/retries, and design the **checkpoint → migrate → restore → fencing → routing cutover** flow upfront. With shared state, transactions/CAS/locks must protect invariants; with hot keys, shard only when operations merge without breaking semantics.