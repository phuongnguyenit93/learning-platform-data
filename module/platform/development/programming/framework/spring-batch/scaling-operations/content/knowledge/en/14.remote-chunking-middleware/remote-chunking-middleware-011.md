# Ensuring Ordering When Business Logic Requires It in Remote Chunking

## Lesson Objectives

**Remote chunking** enables Spring Batch to distribute processing and writing across multiple worker JVMs. The manager typically reads data, builds chunks, and sends them over middleware; workers process and write them, then return results. This leverages distributed resources when worker CPU or I/O is the bottleneck. However, **chunks sent in order do not mean they are processed, committed, and take business effect in that same order**.

For many workloads like ingesting logs for analytics, order does not matter if writes are independent. For domains such as updating account balances from a sequence of transactions, applying order state-transition events, or publishing versioned events, out-of-order execution can produce invalid results. In those cases, scaling Spring Batch safely requires embedding an **ordering contract** into middleware, workers, transactions, and retry/restart mechanics.

This lesson belongs to the **Remote Chunking Middleware** chapter of the **SPRING_BATCH_SCALING_OPERATIONS** module. It focuses on guaranteeing order *when business logic requires it*, balancing thread safety, data correctness, throughput, recoverability, and operational cost.

After this lesson, you will be able to:

- Distinguish read order, dispatch order, delivery order, processing order, and commit order in remote chunking.
- Determine whether a domain needs **global order**, **per-key order**, or **no ordering**.
- Understand FIFO limits of brokers, consumer concurrency, prefetch, redelivery, and retries.
- Design workers with **sequence/version guards**, idempotency, and sequence-gap handling.
- Choose among sequential execution, key affinity, reorder buffers, and switching to partitioning.
- Measure throughput impact and head-of-line blocking when reducing concurrency to preserve order.
- Verify correctness under out-of-order chunk arrival, worker crashes, lost responses, and job restarts.

## 1. Why Can Remote Chunking Break Ordering?

Suppose the manager reads transactions sequentially:

~~~text
Chunk A: [transaction 101, transaction 102]
Chunk B: [transaction 103, transaction 104]
Chunk C: [transaction 105, transaction 106]
~~~

The manager dispatches A, B, and C in sequence. With multiple workers, B might hit lighter records and finish before A; C might commit before B. A worker could also finish A while its reply is lost, causing A to be verified or re-executed after later chunks.

~~~mermaid
sequenceDiagram
    participant M as Manager
    participant Q as Middleware
    participant W1 as Worker 1
    participant W2 as Worker 2
    participant DB as Database

    M->>Q: Send Chunk A
    M->>Q: Send Chunk B
    Q->>W1: Chunk A (slow processing)
    Q->>W2: Chunk B (fast processing)
    W2->>DB: Commit Chunk B
    W2-->>M: Reply B
    W1->>DB: Commit Chunk A
    W1-->>M: Reply A
~~~

As a result, **B commits before A** even though A was read and dispatched first. This is completely normal in a concurrent architecture and is not a framework bug.

If A and B merely insert independent records under unique keys, reordering is acceptable. If B is "shipped" and A is "paid" for the same order, applying B before A can violate state-transition rules.

**First takeaway:** distinguish ordering supported by middleware from the order of **committed business effects at the target**.

## 2. Five Types of Order to Distinguish

| Ordering layer | Meaning | What can alter it? |
| --- | --- | --- |
| **Read order** | Manager reads items in a source sequence | SQL lacking `ORDER BY`, live updates, reader state |
| **Dispatch order** | Manager builds and emits chunks sequentially | Multiple threads, buffering, async publishing, send retries |
| **Delivery order** | Broker hands messages to consumers | Partitions/queues, multiple consumers, prefetch, redelivery |
| **Processing order** | Workers start/finish execution | Varying durations, thread pools, retries and backoff |
| **Commit/effect order** | Actual DB transaction or external side effect completes | DB locks, transactions, API latency, worker failures |

A broker may provide a form of FIFO under specific conditions, yet **never promises** that multiple consumers finish processing in FIFO order. Even if one worker starts A before B, if A makes a slower HTTP call, B can still commit its side effect first.

### Specifying the Desired Guarantee Level

State requirements in testable terms:

- *No order required*: final outcome does not depend on the order of independent items.
- *Per-key*: for the same `orderId`, event version 8 must apply before version 9; different `orderId`s may run concurrently.
- *Per-group/tenant*: all events for one tenant must apply in that tenant's sequence.
- *Global*: event `globalSequence = n` must apply before `n+1` across the entire dataset.

**Per-key ordering** is usually the most practical choice when aggregates are independent: it preserves each entity's sequence while allowing distinct entities to run in parallel.

## 3. Do You Truly Need Ordering?

Before building coordination machinery, examine the mathematical and business properties of your writer.

### 3.1. Independent Writes May Need No Ordering

For example, each item is an order with its own business key, and the writer upserts the full record. Without cross-item dependencies, A then B or B then A yields the same result.

~~~sql
INSERT INTO normalized_orders(order_id, status)
VALUES (:orderId, :status)
ON CONFLICT (order_id)
DO UPDATE SET status = EXCLUDED.status;
~~~

Be careful: if the same `orderId` has multiple versions, an unconditional upsert becomes **order-dependent** because an older version can overwrite a newer one.

### 3.2. Commutative Operations Still Have Conditions

Adding numeric deltas is mathematically commutative, yet retries can add twice. Even when order doesn't matter, **idempotency** still does.

Two balance transactions `+100` and `-50` yield the same sum algebraically, yet a business rule **forbidding negative balances** makes order critical. Understand business invariants, not just arithmetic totals.

### 3.3. Order-Dependent State Chains

Consider order lifecycle events:

~~~text
order-42 / seq=1: CREATED
order-42 / seq=2: PAID
order-42 / seq=3: SHIPPED
order-42 / seq=4: DELIVERED
~~~

Applying `seq=3` before `seq=2` may be rejected. Here the true requirement is **per-`orderId` ordering**, not necessarily global ordering across all orders.

### Design Questions

1. Are two items with different business keys independent?
2. For a given key, do records carry a monotonic sequence/version?
3. If an intermediate version is missing, is skipping it allowed?
4. Can the same event be re-applied without duplicating side effects?
5. Must downstream consumers receive messages in order, or only see the correct final DB state?
6. Must ordering hold at **processing start**, at **commit**, or across external interactions too?

Never force global ordering when business rules only require per-account ordering: doing so creates an unnecessary serial bottleneck.

## 4. How Manager and Workers Operate on Chunks

Visualize a remote chunking pipeline:

~~~mermaid
flowchart LR
    SRC[("Source")] --> M["Manager Step<br/>ItemReader + chunk"]
    M --> Q[["Middleware<br/>requests"]]
    Q --> W1["Worker A<br/>process + write"]
    Q --> W2["Worker B<br/>process + write"]
    Q --> W3["Worker C<br/>process + write"]
    W1 --> DEST[("Target")]
    W2 --> DEST
    W3 --> DEST
    W1 -. "reply" .-> R[["Reply channel"]]
    W2 -. "reply" .-> R
    W3 -. "reply" .-> R
    R -.-> M
~~~

In Spring Batch, remote chunking components and Spring Batch Integration provide request/reply mechanics appropriate to your deployed version. **The chunk request contract is not by default a business-aggregate ordering contract.**

Verify two separate things:

1. **Chunk processing outcome**: the manager knows which requests completed, failed, or remain uncertain.
2. **Business effect ordering**: DB/API operations committed in the required sequence.

The manager eventually receiving all replies **does not prove** side effects occurred in order.

### Order Within a Single Chunk

Items placed into a chunk in reader order may be fed to the processor/writer in corresponding order under standard config, yet **never assume every custom writer, async processor, or DB engine writes/commits individual items in a business-meaningful sequence**.

For instance, a writer batching SQL updates requires verifying **final DB state and version constraints**, not just input list order.

### Order Across Chunks

With multiple workers or multiple chunks in flight, there is no built-in guarantee that chunk N commits before chunk N+1. If a single business key spans adjacent chunks, additional mechanisms are required.

## 5. Ordered Source Reading Is Necessary, Not Sufficient

Suppose the source is a database. A query without `ORDER BY` guarantees no record order, even if the DB currently happens to return rows in ascending ID order.

~~~sql
SELECT event_id, account_id, sequence_no, delta_cents
FROM account_events
WHERE business_date = :businessDate
ORDER BY account_id, sequence_no, event_id;
~~~

This query orders by `account_id`, then `sequence_no`, then `event_id`. Enforce sequence uniqueness explicitly at the schema level:

~~~sql
ALTER TABLE account_events
ADD CONSTRAINT uq_account_event_sequence
UNIQUE (account_id, sequence_no);
~~~

**Note:** appending `event_id` to `ORDER BY` only makes sorting deterministic if unexpected duplicate sequences exist; the unique constraint is what catches corrupt source data. Ordered reading is only the preparatory step—workers can still process the resulting chunks out of order afterward.

### Never Let Same-Key Records Fall Arbitrarily into Different Lanes

If the system must process sequentially per `account_id`, define how a key pins to a processing **lane**. Sorting data by `accountId` and publishing chunks to a multi-consumer queue **does not preserve sequential execution**.

Moreover, one account might have 2,000 events while chunk size is 500. That account spans four chunks; even if all four arrive at the same worker, processing four requests concurrently can still invert commits.

## 6. Broker FIFO Does Not Mean Commit Order

### 6.1. RabbitMQ/AMQP-Style Queues

A queue can deliver messages in queue order under favorable conditions, yet with:

- Multiple consumers reading the same queue;
- Multiple prefetched messages per consumer;
- Retries with requeue or dead-lettering;
- Worker disconnects/restarts;
- Handlers with varying execution times;

**completion and side-effect order** can no longer be deduced from publish order.

Request B may be committed by Worker 2 while Worker 1 is still executing A. Requeuing A after an error complicates ordering further.

### 6.2. Kafka-Style Partitioned Logs

Kafka preserves log order **within each topic-partition**. This helps when every event for an aggregate routes consistently to **one partition**, and the consumer processes ordered work sequentially with proper offset/retry management.

However, Kafka **does not provide global ordering across partitions**, and log append order **does not guarantee DB commit order** if a consumer dispatches messages asynchronously.

**Remote chunking trap:** a single chunk can hold multiple `account_id`s. Setting the Kafka message key to the first item's ID **does not route the remaining items in that chunk to their aggregate lanes**. To leverage key affinity, design per-key chunk grouping on the manager or an intermediate layer with an explicit contract.

### 6.3. Delivery Guarantees and Ordering Are Orthogonal

| Property | Question |
| --- | --- |
| Delivery | Can messages be lost, redelivered, or duplicated? |
| Broker order | In what order do messages traverse queues/partitions? |
| Consumer execution | How many consumers/handlers run concurrently? |
| Commit order | When do DB/API transactions take effect? |
| Recovery | After timeouts/redeliveries, can old work re-run? |

Never equate **at-least-once delivery**, **FIFO**, and **exactly-once business effects**. None implies the others automatically.

## 7. Ordering Guarantee Levels: Pick the Cheapest Sufficient One

| Requirement level | Viable solution | Cost / trade-off |
| --- | --- | --- |
| No order needed | Workers process chunks independently | Maximum parallelism; still requires idempotency |
| Global order | Single processing/commit stream at a time or strict serial coordinator | Throughput capped by the serial path |
| Per-key order | Key affinity + one in-flight unit per key or DB sequence guard | Requires accurate routing and hot-key handling |
| Final state never regresses version | Conditional update by version | May skip intermediate states if business rules do not require every event |
| Apply **every event in exact order** | Sequence gap detection + wait/park/retry or durable reorder buffer | Adds state, latency, and recovery complexity |
| Only final output sorted | Write independently then sort downstream | External side effects are not ordered |

Clarify upfront: **"preventing an old version from overwriting a newer version"** is a weaker requirement than **"applying every event in exact order without skipping any."**

For example, a latest-state projection can use conditional last-version-wins if each event holds the complete state. By contrast, a balance system summing **deltas** cannot skip `seq=10` and apply `seq=11`: doing so drops a balance change.

## 8. Option A: Full Serialization When Business Logic Requires Global Order

When a global event stream requires every event to commit strictly in order, the easiest approach to prove correct is **a single processing path with one unit of work in flight at a time**.

Simultaneous requirements:

1. Manager reads in a stable global order without unexpected sequence gaps.
2. Dispatch the next chunk only after the previous chunk **has truly completed business execution**.
3. Workers process chunk items sequentially; transactions, writers, and side effects honor the constraint.
4. Retries of an older chunk must resolve before advancing to newer chunks.
5. Manager and workers maintain durable state to recover from valid checkpoints.

Configuring one consumer **is not enough** if the manager dispatches multiple queued chunks ahead or workers use async callbacks/writers. Verify at the **commit boundary**.

In practice, when global order is mandatory, remote chunking yields very limited gains. Consider a single sequential step with tuned readers, writers, commit intervals, or algorithms before introducing middleware.

### Bounding the Limit

If every item depends on the prior operation, minimum time under a serial model approaches:

\[
T_{\mathrm{ordered}}\geq N \times t_{\mathrm{serial}}
\]

where `t_serial` is the unavoidable critical-path time per event. Actual runtime also depends on batch writes, network, and parallelizable prep work. Adding CPU cores cannot erase this logical dependency.

## 9. Option B: Per-Key Ordering with Parallelism Across Keys

In an `account_id`-scoped domain, independent accounts can execute concurrently while events **for the same account** apply sequentially.

~~~mermaid
flowchart TB
    M["Manager: events with accountId"]
    M --> H["Route by aggregate key"]
    H --> L1["Lane 1: Accounts A, D, ..."]
    H --> L2["Lane 2: Accounts B, E, ..."]
    H --> L3["Lane 3: Accounts C, F, ..."]
    L1 --> W1["Worker 1: one key at a time"]
    L2 --> W2["Worker 2: one key at a time"]
    L3 --> W3["Worker 3: one key at a time"]
    W1 --> DB[("State DB")]
    W2 --> DB
    W3 --> DB
~~~

Conditions for this design to **genuinely guarantee** per-key order:

- All work items for the same key route to **the same lane** for the policy's lifetime.
- Each lane limits concurrent execution or maintains per-key sequential queuing.
- A single key can span multiple chunks; preserve order **across chunks of that key**, not just within one chunk.
- Errors/retries on an earlier event must block subsequent events for that key until resolved or explicitly decided by business policy.
- Rebalancing when scaling workers must never let an old lane process a key while a new lane executes newer events for that key.
- Writers and DB still need idempotency/sequence guards against redeliveries or ambiguous states.

### Hash Routing Example

Illustrative router helper:

~~~java
public final class KeyLaneRouter {
    private KeyLaneRouter() {}

    public static int laneFor(String aggregateId, int laneCount) {
        if (laneCount <= 0) {
            throw new IllegalArgumentException("laneCount must be positive");
        }
        return Math.floorMod(aggregateId.hashCode(), laneCount);
    }
}
~~~

This function maps lanes consistently **while `laneCount` and keys stay constant**, yet **does not guarantee ordering by itself**. Dispatchers and workers must actually enforce lane ownership and sequential lane execution.

Changing `laneCount` from 8 to 12 mid-run remaps many keys, risking concurrent execution of the same key on old and new lanes. Plan drain/rebalance barriers and topology versioning.

### Why Are Standard Chunks Hard to Assign to One Key?

A single chunk can contain `[A:1, B:1, A:2, C:1]`. You cannot assign the whole chunk to *one account* and claim per-key routing unless grouping logic or an upstream stage splits items into per-key lanes with proper barriers/acks.

If standard remote chunking cannot cleanly enforce key affinity, **do not tweak a message header naively and claim ordering is solved**. Consider remote partitioning, where workers read independent key/shard groups directly.

## 10. Option C: Sequence/Version Guards in the Database

Even with sound routing, distributed systems face **duplicate deliveries, timeouts, and worker restarts**. A final guard at the database rejects out-of-order effects.

Suppose each event carries:

~~~java
public record AccountEvent(
        java.util.UUID eventId,
        long accountId,
        long version,
        long deltaCents) {}
~~~

Required business fields:

- `eventId`: immutable and unique to detect re-application.
- `accountId`: identifies the aggregate.
- `version`: increments by 1 per aggregate, starting from 1.
- `deltaCents`: delta to **apply exactly once**.
- If events can be amended, define payload hashes/versions or correction policies.

### Illustrative PostgreSQL Schema

~~~sql
CREATE TABLE account_projection (
    account_id      BIGINT PRIMARY KEY,
    last_version    BIGINT NOT NULL DEFAULT 0,
    balance_cents   BIGINT NOT NULL DEFAULT 0
);

CREATE TABLE applied_account_event (
    event_id        UUID PRIMARY KEY,
    account_id      BIGINT NOT NULL,
    version         BIGINT NOT NULL,
    payload_sha256  TEXT NOT NULL,
    CONSTRAINT uq_account_event_version
        UNIQUE (account_id, version)
);
~~~

Accounts are expected to initialize with `last_version=0` and valid starting balances before emitting updates. For newly arriving accounts, provide a transaction-safe creation path.

### Contiguous Sequence Guard

~~~sql
UPDATE account_projection
SET balance_cents = balance_cents + :deltaCents,
    last_version = :eventVersion
WHERE account_id = :accountId
  AND last_version = :eventVersion - 1;
~~~

Only when the existing row stands at `eventVersion - 1` can the delta apply. If 0 rows update, **never** assume the event was already applied and skip it: it could be a duplicate, an early arrival, a missing account, or corrupt data.

Inside the same **DB transaction**, coordinate checking/inserting `applied_account_event` and updating the projection so projection state and ledger never diverge. Depending on strategy, use `SELECT ... FOR UPDATE` or conditional updates plus unique constraints; test under real concurrency.

**Checking only `last_version > eventVersion` to skip events is insufficient.** In delta workloads, skipping an unapplied older event corrupts balances. Maintain a reliable event ledger or version history to verify.

## 11. Four States When Processing a Sequenced Event

Suppose account X's projection sits at `last_version=9` and a worker receives an event:

| Case | Data | Correct action when all events are required |
| --- | --- | --- |
| **Expected next** | `version=10`, absent from ledger | Apply atomically; record in ledger; advance `last_version` |
| **Exact duplicate** | `version=10` already applied, `eventId` and payload match | Return idempotent success; do not re-apply delta |
| **Gap / too early** | `version=11`, version 10 missing | Do not apply; defer/retry/park until 10 arrives |
| **Stale/conflict** | `version<=9` yet `eventId` differs from ledger | Raise conflict or escalate to reconciliation; never silently ignore |

Here, `last_version` must be checked **alongside the ledger inside the same transaction**. Order of checks matters: on duplicates, verify `eventId`, key, version, and payload hash—**not version alone**.

### Transactional Projector Pseudocode

~~~java
// Business pseudocode. All DB operations run in ONE
// transaction; the aggregate row is properly locked/guarded.
void apply(AccountEvent event) {
    AppliedRecord prior = ledger.findByEventId(event.eventId());

    if (prior != null) {
        if (!prior.matches(event)) {
            throw new ConflictingDuplicateException();
        }
        return; // same event already applied
    }

    AccountProjection current =
            projectionRepository.lockByAccountId(event.accountId());

    if (event.version() > current.lastVersion() + 1) {
        throw new SequenceGapException(
                event.accountId(), event.version());
    }

    if (event.version() <= current.lastVersion()) {
        throw new StaleOrConflictingEventException();
    }

    projectionRepository.applyDeltaAndAdvance(
            event.accountId(), event.deltaCents(), event.version());

    ledger.insert(
            event.eventId(), event.accountId(),
            event.version(), sha256OfCanonicalPayload(event));

    // Commit DB once, after BOTH projection and ledger succeed.
}
~~~

This is **algorithmic pseudocode**, not a standalone compilable Java class. Interfaces, exceptions, and transaction boundaries must be defined by your application. Keep unique constraints to block races even if application logic errs; test two workers attempting the same version or `eventId` concurrently.

### Never Hold a Transaction Open Waiting for Missing Events

If version 11 arrives before 10, **never open a DB transaction and sleep while holding a row lock** waiting for 10. That causes head-of-line blocking, starves connections, triggers timeouts, and risks deadlocks.

Instead: fail/defer fast, release the transaction, and use bounded scheduling/retries or a durable per-key inbox.

## 12. Gap Detection vs. "Last Write Wins"

There are two distinct business patterns:

### 12.1. Full-State Snapshots

If event version 12 carries the **entire current state snapshot** and the business only needs the latest state, use a conditional update such as:

~~~sql
UPDATE customer_snapshot
SET name = :name,
    tier = :tier,
    last_version = :version
WHERE customer_id = :customerId
  AND last_version < :version;
~~~

This prevents older versions from **regressing state**. However, it **does not apply intermediate changes** and fails when every intermediate event triggers required side effects or state-machine checks.

### 12.2. Delta Events or State Machines

If events carry **deltas** or critical transitions, you must apply version 10, then 11, then 12. Keeping only the highest version **drops events 10 and 11**. You need **contiguous sequences**, gap detection, and a gap-resolution workflow.

| Requirement | Control mechanism |
| --- | --- |
| Latest snapshot only | Monotonic version guard may suffice |
| Every delta required | Ledger + next-version check + gap handling |
| Every event published externally | Sequencing/ordering in outbox or downstream |
| Invalid transitions forbidden | State-machine validation inside transaction |
| Amendments/corrections exist | Explicit version/correction policy; never reorder arbitrarily |

## 13. Option D: Reorder Buffer or Durable Inbox

When middleware delivers chunks out of order and dispatch cannot enforce per-key isolation, place a **reorder layer** before business application.

~~~mermaid
flowchart TB
    Q[["Chunk requests may arrive out of order"]]
    Q --> V["Validate eventId / key / version"]
    V --> I[("Durable per-aggregate inbox")]
    I --> G["Key sequencer<br/>picks next version"]
    G --> P["Processor/Writer"]
    P --> S[("State + applied ledger")]
    P --> O[["Ack/reply per contract"]]
~~~

Idea:

1. Store incoming events into a durable inbox with unique keys `(aggregateId, version)` and `eventId`.
2. For each aggregate, compute `expectedVersion = lastApplied + 1`.
3. Select and apply only the event matching `expectedVersion`.
4. After commit, try the next version; if missing, stop advancing that key and wait.
5. Maintain metrics and policies for prolonged gaps, malformed data, TTLs, and DLQs.
6. Never let two sequencers own the same key concurrently without locks/leases/fencing.

### Illustrative Inbox Schema

~~~sql
CREATE TABLE pending_account_event (
    event_id       UUID PRIMARY KEY,
    account_id     BIGINT NOT NULL,
    version        BIGINT NOT NULL,
    payload        JSONB NOT NULL,
    received_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT uq_pending_account_version
        UNIQUE (account_id, version)
);
~~~

A worker can stage event 11 before 10 without **applying delta 11**. Once 10 commits, the sequencer drains 11 from the inbox in version order.

### Critical Boundary in Spring Batch

If a remote chunking worker **merely inserts into an inbox and immediately returns a success reply**, the manager considers the chunk finished while the core business effect **has not happened yet**. Define explicitly:

- Does job completion mean **ingested into the inbox** or **applied to the final projection**?
- Who monitors inbox backlog and drain completion?
- If the sequencer fails after the manager reports `COMPLETED`, how does the system recover?
- How is inbox data retained/cleaned up and replayed?

If SLAs require **all business effects applied before the job marks `COMPLETED`**, add a barrier verifying per-key backlog and errors—or avoid decoupling execution outside the step lifecycle without synchronization.

**A reorder buffer is not free**: it adds tables/channels, per-key ownership, timeout states, storage, and recovery logic. Use it only when ordering demands truly justify that complexity.

## 14. Option E: Switching to Key-Based Remote Partitioning

When the source can be queried directly by `account_id`, `tenant_id`, or stable shards, **remote partitioning** is often a cleaner fit than remote chunking for per-key ordering.

In remote partitioning:

- The manager creates partitions scoped by aggregate range/shard.
- Each worker `StepExecution` reads its own source slice with `ORDER BY aggregate_id, sequence_no`.
- Aggregates in separate shards execute in parallel.
- Inside each worker, keep chunk execution sequential if required.
- Writers retain guards and idempotency against retries/redeliveries.

~~~mermaid
flowchart LR
    M["Manager: split aggregates/shards"] --> Q[["Partition requests"]]
    Q --> A["Worker A: keys 0..99"]
    Q --> B["Worker B: keys 100..199"]
    Q --> C["Worker C: keys 200..299"]
    A --> DB[("Source/target")]
    B --> DB
    C --> DB
~~~

Unlike remote chunking, the manager **does not read and ship every item** over the broker. Each worker owns a data slice with its own checkpoints. Remote partitioning still requires:

- **Non-overlapping** key splits, stable across restarts.
- Ensuring one aggregate is never assigned to two `StepExecution`s simultaneously.
- Readers ordered by key/version, backed by proper indexes and a stable dataset.
- Not enabling a multi-threaded step inside a partition if doing so breaks per-key ordering.
- Working `JobRepository`, worker lifecycle, rollback/restart, and idempotent writers.

**Choose the model to fit data and domain rules**, rather than forcing remote chunking with layers of workarounds to simulate ordering.

## 15. Ordering in Spring Integration Flows: Where to Place Guarantees?

With Spring Integration, imagine the conceptual flow:

~~~text
Manager reader/chunk
    → outbound gateway/channel
    → broker request destination
    → worker inbound adapter
    → remote chunk handler
    → worker processor/writer
    → reply channel
    → manager
~~~

Places that can alter concurrency:

- Outbound channels with buffering or async sending.
- Brokers with multiple partitions/queues.
- Inbound listeners with multiple consumers.
- Channels backed by executors dispatching to thread pools.
- Worker handlers processing multiple chunks concurrently.
- Writers invoking async APIs or DB transactions finishing at different times.
- Error flows retrying/requeuing while later chunks continue advancing.

### Ask the Right Question at Every Layer

| Layer | What to verify |
| --- | --- |
| Manager reader | Stable source ordering and consistent input snapshot? |
| Chunk boundary | Can a single key span multiple chunks? |
| Outbound gateway | Bounded in-flight requests and proper correlation? |
| Broker | Per-queue/partition FIFO semantics and redelivery behavior? |
| Inbound consumer | Do concurrency/prefetch/retries reorder completion? |
| Worker handler | Are chunks processed concurrently within one JVM? |
| Writer | Sequence guard/idempotency inside real transactions? |
| Reply handling | Are out-of-order or stale replies matched accurately? |

**Never treat a single knob like `concurrency=1` at one layer as an end-to-end guarantee.** It constrains only one hop. If the manager emits multiple chunks across async channels or writers, later stages can still reorder execution.

### Illustrative Code for a Concurrency Boundary

~~~java
// Example executor setup on a custom adapter.
// This is NOT a complete remote chunking configuration.
@Bean
public java.util.concurrent.ExecutorService
        orderedLaneExecutor() {
    return java.util.concurrent.Executors
            .newSingleThreadExecutor();
}
~~~

A single-thread lane runs tasks sequentially **in the order the lane receives them**; it cannot repair order that broke upstream. Pair it with sequence validation and controlled enqueue/ack/retry/commit. In production, manage executor lifecycle and shutdown properly instead of spawning ad-hoc pools per chunk.

Spring Batch Integration and Spring Integration builders/adapters evolve across versions; base real wiring on your project's exact version contract rather than copying partial broker snippets lacking reply/error handling and assuming ordering holds.

## 16. Retries and Redeliveries Break Order More Easily Than the Happy Path

Consider:

~~~text
T0: Chunk A (seq 10) is delivered to Worker 1.
T1: Chunk B (seq 11) is delivered to Worker 2.
T2: Worker 1 hits a timeout; A must retry.
T3: Worker 2 commits seq 11 successfully.
T4: A is redelivered and writes seq 10.
~~~

Without a sequence guard on the writer, state corrupts. With a contiguous guard, B must **defer or fail retryably** while 10 remains unapplied.

### Retries at Different Layers

| Retry layer | Example | Ordering risk |
| --- | --- | --- |
| **Item-level** | Processor hits transient error on one item | Do later items apply ahead of it? |
| **Chunk transaction** | One SQL failure rolls back the whole chunk | Is the next chunk committing concurrently? |
| **Message transport** | Broker redelivers due to missing ack | Old chunk may arrive after newer chunks |
| **Manager/request timeout** | Manager missed reply | Chunk may already have committed with uncertain status |
| **Job restart** | Re-running incomplete workers/chunks | Are input order, sequences, and idempotency stable? |

**A large `retryLimit` is no substitute for ordering.** If `seq=10` has a permanent data error, endless retries stall that key forever. Separate transient errors from business errors and define investigation/remediation procedures.

### Poison Messages and Head-of-Line Blocking

A corrupted event at version 10 prevents versions 11, 12, and 13 from applying under strict ordering. Routing version 10 to a DLQ and letting 11 proceed **breaks correctness** if 10 is mandatory.

Mitigations:

- Halt only the affected aggregate rather than stalling unrelated aggregates.
- Route failures to an investigation queue with alerts and a fix/replay workflow for version 10.
- Define **explicit semantic skips** only if business policy permits, recording accepted gaps.
- Apply approved compensating snapshots or correction events through audited procedures.
- Never hold DB transactions or chunk threads open indefinitely awaiting manual intervention.

## 17. Are Out-of-Order Replies an Error?

Not necessarily. In remote chunking, the manager can observe:

~~~text
Request A sent before B
Reply B received before A
~~~

What matters for execution tracking is **correlating each reply to its exact request/chunk and state**, not sorting replies by arrival time to infer processing order.

If Reply A arrives late after timeout, verify its **correlation ID**, JobExecution/StepExecution, and request state. Never credit a late reply to a different pending chunk.

**Separate two responsibilities:**

- **Protocol correctness:** never mis-match replies, never lose work items, and handle error states accurately.
- **Business ordering:** DB/APIs never apply out-of-order transitions or skip mandatory events.

A system can have sound protocol handling yet broken business ordering, or preserve business ordering via DB guards even when replies arrive out of order. Test both independently.

## 18. How Do Chunk Size and Worker Count Affect Ordering?

Smaller chunks reduce rollback blast radius on errors while raising request/reply counts, broker traffic, and coordination overhead. Larger chunks reduce message counts yet:

- Increase payloads, serialization cost, and per-request duration.
- Mix more aggregates into one chunk, complicating per-key routing.
- Still span multiple chunks for large aggregates, leaving cross-chunk order unsolved.
- Make chunk retries heavier.
- Increase the risk of one hot key monopolizing a lane too long.

### Example Chunk Count Calculation

With 2 million items and chunk size `c`, ideal chunk count is:

\[
N_{\mathrm{chunks}}\approx\left\lceil\frac{2{,}000{,}000}{c}\right\rceil
\]

| Chunk size | Approx. chunks | What to watch |
| ---: | ---: | --- |
| 100 | 20,000 | High message/metadata volume |
| 500 | 4,000 | Balanced benchmark midpoint |
| 1,000 | 2,000 | Larger payloads and rollbacks |
| 5,000 | 400 | Fewer requests; large hot keys/chunks |

Actual traffic also includes replies, retries, redeliveries, and protocol metadata. Never equate chunk count with exact broker message count.

**Under strict per-key ordering**, choose chunk size alongside key-grouping policies and in-flight limits—not solely by commit overhead.

### Throughput Upper Bound

If one key must run serially at rate `r_key` across `K` independent keys, ideal throughput under a simplified model is:

\[
R \leq \min(K\times r_{\mathrm{key}},
            R_{\mathrm{read}},R_{\mathrm{write}},
            R_{\mathrm{transport}})
\]

Actual throughput also reflects key skew and shared limits. One hot key holding 80% of events dictates total job duration even while other lanes sit idle. This formula is illustrative only for roughly uniform keys; do not treat it as an exact forecast.

## 19. Load Balancing with a Hot Key

Suppose 10 million events belong to 100,000 accounts, yet 60% belong to one special account.

If every event for that hot account must execute in order, **that single account's lane** becomes the bottleneck. Scaling from 8 to 32 workers cannot parallelize one account if business rules forbid concurrent updates.

~~~mermaid
flowchart TB
    K["10 million events"]
    K --> H["Hot account: 6 million events"]
    K --> O["Remaining 99,999 accounts: 4 million"]
    H --> L["One ordered lane<br/>long critical path"]
    O --> P["Many parallel lanes"]
    L --> J["Job finishes when all lanes complete"]
    P --> J
~~~

Viable options:

1. **Optimize hot-key processing**: batch/coalesce events where transformations preserve exact semantics.
2. **Use verified intermediate snapshots**: reduce event replay depth if permitted by business rules.
3. **Remodel the aggregate**: split into genuinely independent sub-aggregates.
4. **Accept a distinct SLA for hot keys** or a longer processing window.
5. **Preserve strict order** instead of invalidly scattering a dependent key across lanes.

Never split one account across multiple lanes merely to saturate CPU if changes to that account still depend on one another.

## 20. Durable State Models for Ordering

An in-memory `HashMap<accountId,lastVersion>` inside a worker JVM may help transiently, yet **fails** when:

- A worker JVM is killed and replaced.
- A key migrates to another worker after rebalance.
- The manager resends a chunk after a timeout.
- Multiple processes write to the target state.
- A job restarts from a different checkpoint.

**The source of truth for applied order** belongs in durable storage or a recoverable sequencer, usually right beside the result-writing transaction.

### Minimum Required State

| State | Meaning |
| --- | --- |
| Aggregate ID | Identifies each independent stream |
| Last applied version | Committed sequence watermark |
| Applied event IDs / payload hashes | Detects duplicates and conflicts |
| Pending gaps/inbox | Tracks early versions waiting to apply |
| Ownership/lease/fencing (if used) | Prevents split-brain sequencers on one key |
| Checkpoint/StepExecution | Spring Batch unit-of-work progress |
| Correlation/request ID | Matches transport requests and replies |

Never stuff all business history and ledgers into a `StepExecution`'s `ExecutionContext`. Keep `ExecutionContext` focused on checkpoint state; per-aggregate history/idempotency belongs in the business DB or a dedicated store.

### At-Least-Once + Idempotency

A pragmatic design accepts that middleware **can redeliver** messages, then guards DB side effects with **unique keys + sequence guards + transactions**. That achieves **safe repeatable business effects** across resources inside the designed transaction.

Never promise "exactly once" across DB, broker, and external APIs without explicit cross-resource transaction/coordination protocols.

## 21. Spring Batch Restarts Do Not Automatically Recreate Business Order

Spring Batch uses `JobRepository`, `StepExecution`, and `ExecutionContext` to track state and enable restarts. Yet these components **do not know** that event 101 for account X must commit before event 102.

On restart, ensure:

- Stable input snapshot/cutoff and reader ordering.
- Accurate recognition of already-processed chunks via protocol/metadata.
- Workers may still be running after a manager timeout; prevent concurrent execution of overlapping work.
- Ledger/version guards protect data during replay.
- Key routing or ownership stays consistent when using affinity.
- Gaps and pending inboxes recover instead of vanishing when a JVM dies.
- Poison-message policies never silently skip mandatory events.

### Common Misconceptions

**"With reader `saveState(true)`, every event stays in order."** False. Reader checkpoints restore read position per reader mechanics, yet never guarantee commit order across multiple workers once items leave the manager.

**"`StepExecution COMPLETED` means every side effect ran in order."** False. It reflects framework/protocol execution completion; verify business state and out-of-transaction effects separately.

### Post-Restart Verification

Reconcile by key:

~~~sql
SELECT account_id, MAX(version) AS max_applied_version,
       COUNT(*) AS applied_events
FROM applied_account_event
GROUP BY account_id;
~~~

This query provides summary stats, yet **`MAX(version) = COUNT(*)` is insufficient** if versions do not start at 1 or edits/deletes occur. Compare against the pinned source event set, verifying uniqueness, sequence gaps, `eventId`/payload hashes, and projection state.

## 22. Intentional Out-of-Order Testing

Never test only the happy path with one worker. A proper ordering test deliberately induces **B finishing before A** and proves either the business outcome stays right or B is safely deferred.

### 22.1. Core Sequence Tests

For account 42, events:

~~~text
E1: version=1, delta=+100
E2: version=2, delta=-20
E3: version=3, delta=+50
Expected balance: 130
Expected lastVersion: 3
~~~

Send in order **E3, E1, E2**. Expectations:

1. E3 is not applied while versions 1 and 2 are missing.
2. E1 applies once.
3. E2 applies after E1.
4. E3 applies after E2.
5. After duplicate E2, balance remains 130 and ledger row count stays unchanged.
6. After another event sharing `eventId` with a different payload, the system raises a conflict.

### 22.2. Two Workers Contending on the Same Key

Have two workers attempt version 2 concurrently. DB transactions/unique constraints must stop both from incrementing the balance. When versions 2 and 3 run concurrently while `lastVersion=1`, only version 2 applies; version 3 defers/retries afterward.

### 22.3. Broker/Worker Tests

| Scenario | Expectation |
| --- | --- |
| Chunk B reaches worker before A | B's transition is not applied while A is missing |
| A runs slowly, B runs fast | Business commit order stays valid |
| Worker killed before commit | Uncommitted events reprocess |
| Worker killed after commit before ack/reply | Redelivery never applies delta twice |
| Manager receives reply B before A | Correlation matches; never infer ordering from reply arrival |
| Retry/requeue of A | B never overtakes A within the same aggregate |
| Key shifts lanes during worker scaling | Two owners never apply the same key concurrently |
| Poison version 10 | Versions 11/12 block or follow approved policy |
| JobInstance restart | No lost inbox/ledger state or uncontrolled key-ownership flips |
| Downstream API times out after receiving request | Idempotency key prevents duplicate side effects |

### 22.4. Large-Dataset Stress Tests

Across many accounts:

- Randomize per-worker processing delays.
- Skew event distribution with hot keys.
- Inject duplicate and stale events.
- Temporarily delay selected versions so they arrive late.
- Verify output against **per-account event sets and final state**, not just total `writeCount`.
- Run repeatedly on identical datasets and measure p95/p99 latency for deferred keys.

Passing a stress test without errors still **does not prove** every possible interleaving is bug-free. Prove data contracts, transactions, and protocols at design time, then validate with tests.

## 23. Observability: Don't Just Count Messages

In production, a "stalled" job might be waiting on a slow DB, a key blocked on a gap, or a broker backing up requests.

| Metric | Role |
| --- | --- |
| `chunk.request.sent` / `chunk.reply.received` | Traffic and protocol completion |
| **In-flight chunks** | Work units with unresolved outcomes |
| **Queue depth/age** | How long the broker backlog has sat |
| **Per-key backlog** | Events awaiting processing for an aggregate |
| **Sequence gap count/age** | Missing intermediate versions and wait duration |
| **Duplicate/conflict count** | Routine retries vs. data contract violations |
| **Reorder buffer size** | Whether memory/DB inbox stays within budget |
| **Last applied version** | Actual business aggregate watermark |
| **DB commit/lock wait** | Bottlenecks in transactions rather than middleware |
| **Retry/rollback/timeout** | Operational failures impacting ordering |
| **End-to-end job elapsed** | SLA compliance |
| **Reconciliation errors** | Missing/duplicated events or invalid projections |

Illustrative log entry:

~~~text
jobExecutionId=8012
stepExecutionId=8066
chunkCorrelationId=chunk-4439
worker=chunk-worker-03
aggregateId=account-42
eventId=8fe2f99c-xxxx
eventVersion=11
lastAppliedVersion=9
orderingDecision=DEFER_GAP
reason=WAITING_FOR_VERSION_10
retryAttempt=2
status=PENDING
~~~

Values above are synthetic. Never place raw account IDs or event IDs into high-cardinality metric labels; use controlled logs/tracing for granular details. Avoid logging sensitive payloads or tokens.

### Critical Alerts

- Gap persists beyond SLA threshold.
- Head-of-line blocking climbs on hot keys.
- Duplicate/conflict rates spike after a rollout.
- Queue age climbs while worker CPU sits idle.
- DB connection waits climb with consumer concurrency.
- Job marks complete while inbox retains unpermitted pending items.
- A key shows multiple active owners or two workers applying the same version.

## 24. Throughput Trade-Offs When Enforcing Order

Enforcing order generally reduces concurrency **within dependent data**, without necessarily serializing the entire job.

Hypothetical illustration:

| Architecture | Workers | Useful throughput | Per-key correctness | Notes |
| --- | ---: | ---: | --- | --- |
| Un-guarded remote chunking | 8 | 18,000 events/s | **FAIL** | Out-of-order commits |
| Single global sequential lane | 1 | 2,800 events/s | PASS | Leaves multi-key parallelism unused |
| Four per-key lanes + sequence guard | 4 | 9,200 events/s | PASS | Keys execute concurrently |
| Eight per-key lanes + sequence guard | 8 | 13,800 events/s | PASS | Productive scaling |
| Sixteen per-key lanes | 16 | 14,100 events/s | PASS | Near DB limit |
| Eight lanes + inbox/reorder | 8 | 12,300 events/s | PASS | Extra staging/wait overhead |

All figures are **hypothetical examples**, not benchmarks of Spring Batch or any specific broker. Notice that **18,000 events/s with corrupted data is invalid**, whereas an ordered configuration meeting SLAs is what delivers value.

### Analyzing Saturation

If worker CPU has headroom while `sequence_gap_age` climbs, look at key routing or missing events rather than CPU. If DB lock waits grow as lanes increase, the database is likely the bottleneck. If only one hot key builds backlog, adding lanes for other keys will not shorten total job time.

Benchmark using identical datasets, sequence distributions, duplicate/late-event ratios, and fault injection. Never optimize solely for **messages/s**: many messages "processed" only to be rejected for gaps do not equal successfully applied events.

## 25. Real-World Case: 12 Million Order-State Events

An enterprise ingests **12 million events** across many orders into a state projection. Each order has an `orderVersion` sequence starting at 1. SLA: finish within **20 minutes** after input cutoff.

Minimum required successful throughput under ideal division:

\[
R_{\mathrm{required}}=
\frac{12{,}000{,}000}{20\times 60}
=10{,}000\ \mathrm{events/s}
\]

Suppose the initial setup uses remote chunking with eight workers. The manager reads `ORDER BY order_id, version`, yet chunks mix multiple orders and workers run concurrently.

### Current Symptom: High Speed, Wrong State

In a hypothetical benchmark:

- Reading/sending reaches 17,000 events/s.
- Workers report writing 15,000 events/s.
- Several orders end in `SHIPPED` while missing `PAID`.
- Older version events overwrite newer states.
- Dropping to one worker eliminates errors, yet misses the SLA.

**Root cause:** the manager reads in order, yet chunks commit out of order. Broker FIFO does not protect business state across concurrent workers.

### Step 1 — Add Target Guards

Add `last_version` on the projection table plus an `eventId` ledger. Workers apply only the immediate next version within one transaction, accept exact duplicates idempotently, and defer gaps.

This **prevents corrupted state**, though if multi-key chunks roll back completely over a single gap event, throughput can plummet. Define item-level error handling so unrelated keys are not stalled indefinitely.

### Step 2 — Design Per-orderId Lanes

Move explicit `order_id` grouping/routing into the pipeline. All events for one order travel the same lane with at most one unit in flight per order, while distinct orders run concurrently. Workers retain DB guards as the final safety net for redelivery/restart.

If existing remote chunking **cannot group chunks cleanly by key** without major invasive changes, evaluate remote partitioning so workers read order ranges directly.

### Step 3 — Re-Measure Resources

Hypothetical post-redesign measurements:

| Configuration | Useful throughput | Data correctness | Ideal time for 12M |
| --- | ---: | --- | ---: |
| 1 global lane | 3,000 events/s | PASS | 66.7 min |
| 4 `orderId` lanes | 8,200 events/s | PASS | 24.4 min |
| 8 `orderId` lanes | 11,500 events/s | PASS | 17.4 min |
| 12 `orderId` lanes | 11,800 events/s | PASS | 16.9 min |

Numbers are **hypothetical**, and durations reflect `N/R` before startup, retries, or final reconciliation. Here eight lanes clear the ideal 10,000 events/s mark, though you still need headroom for overhead and errors. Jumping to 12 lanes yields minimal gain while risking higher DB contention.

### Pre-Production Verification

1. Pick an order with at least 20 events and deliberately split them across multiple chunks.
2. Delay the first chunk so later chunks arrive earlier.
3. Verify zero out-of-sequence transitions occur.
4. Kill a worker after commit before reply; replay events and confirm zero double applications.
5. Inject a permanent gap; verify SLA alerts and the poison-event remediation runbook.
6. Test a hot order and per-key backlog behavior.
7. Restart the `JobInstance`; compare final business state against the pinned source.

**Case takeaway:** a useful ordering guarantee must preserve **correctness** across every supported failure path while meeting throughput targets. "Broker has FIFO" or "manager queries with `ORDER BY`" is never enough.

## 26. When Not to Use Remote Chunking for Ordering

Consider switching architectures if you see these signs:

- Business rules require **strict global order** across most items.
- Keys span multiple chunks and the system cannot enforce one in-flight chunk per key.
- External side effects must run serially across APIs that are hard to coordinate transactionally.
- Reorder buffers, per-key lanes, ledgers, and barriers make remote chunking more complex than partitioning.
- The manager reader is already the bottleneck, eliminating any benefit from shipping chunks over a broker.
- Key sizes are heavily skewed and hot keys dictate the SLA.
- No stable `eventId`/sequence exists and the source cannot add one, making exact ordering nearly impossible to verify.

Alternatives:

- A sequential step with tuned JDBC batching/queries.
- Parallel steps for independent business flows.
- Local partitioning by aggregate when one JVM holds enough capacity.
- Remote partitioning by key/range with workers reading their own slices.
- Ingestion into a durable inbox paired with a dedicated sequencer when rules are complex.
- Redesigning to snapshot/versioned state if business semantics allow.

No single solution fits every problem: pick the simplest architecture proven to satisfy **your ordering contract, correctness, SLA, and restarts**.

## 27. Common Misconceptions

| Misconception | Reality to remember |
| --- | --- |
| "Manager uses ORDER BY so workers commit in order." | Read/dispatch order does not dictate worker completion/commit order. |
| "Broker supports FIFO so multiple consumers still write FIFO." | Multiple consumers and uneven latency reorder completion. |
| "Kafka guarantees ordering across an entire topic." | Kafka guarantees log order **within each partition**, not across partitions. |
| "First item is account A, so the whole chunk is A's lane." | A chunk can hold many keys; key routing needs an item/group-level contract. |
| "One consumer guarantees total ordering." | Async handlers, requeues, retries, transactions, and manager logic still matter. |
| "Adding consumers won't affect business semantics." | Later chunks can commit ahead of earlier chunks. |
| "Last-version-wins works for delta events." | Skipping intermediate versions loses delta updates. |
| "Duplicate versions can be skipped without a ledger." | Check `eventId`/payload and history to separate duplicates from conflicts. |
| "Gaps can be resolved by sleeping inside a transaction." | Holding locks/connections causes timeouts and deadlocks. |
| "DLQ version 10 and keep processing version 11." | Strict order requires explicit resolution/policy for version 10. |
| "Broker ACK means DB committed once." | ACK and commit may not be atomic; idempotency is required. |
| "Remote chunking preserves per-account order automatically." | Not by default; you must engineer routing/sequences/writers. |
| "Job COMPLETED means the inbox drained." | If workers only ingest to an inbox, add explicit drain barriers and completion checks. |
| "Checking writeCount proves projection accuracy." | Reconcile business keys, versions, gaps, and final state. |

## 28. Design Checklist for Ordering Guarantees

- [ ] Documented whether ordering is global, per-key, or unnecessary.
- [ ] Separated read, dispatch, delivery, processing, commit, and downstream effect order.
- [ ] Source uses a deterministic `ORDER BY` and a consistent input snapshot/cutoff.
- [ ] Business keys, `eventId`, and sequences/versions are explicitly defined with uniqueness constraints.
- [ ] Verified how many chunks a key can span and how cross-chunk coordination works.
- [ ] Never equated broker FIFO with commit-order guarantees.
- [ ] If using key affinity, implemented routing, single-owner/concurrency controls, and rebalance plans.
- [ ] Workers enforce sequence guards, ledgers/idempotency, and proper transaction boundaries.
- [ ] Defined explicit policies for gaps, stale/conflicting events, duplicates, and poison messages.
- [ ] Prohibited holding DB transactions open while waiting for earlier event versions.
- [ ] If using an inbox, defined whether job `COMPLETED` means ingested or fully applied.
- [ ] Configured bounded retries/backoff, timeouts, ack/redelivery, and request/reply correlation.
- [ ] Restarts preserve input/ordering contracts and durable per-key state.
- [ ] Tested intentional reordering, post-commit worker kills, duplicate requests, and late replies.
- [ ] Measured **successfully applied** throughput, not merely messages sent/received.
- [ ] Added metrics for per-key backlog, sequence gap age, DB lock waits, and head-of-line blocking.
- [ ] Evaluated switching to local/remote partitioning before over-complicating remote chunking.
- [ ] Verified both SLAs and data correctness under representative load and failures.

## 29. Self-Check Questions

**1. Why doesn't broker FIFO guarantee two chunks commit in the same order?**

Because chunks can go to different consumers, take different processing times, or retry. Channel FIFO does not dictate downstream DB/API effect order after processing.

**2. One order has four versions split across two chunks. Is sorting within each chunk enough?**

No. You must preserve order **across chunks** for that order; if the two chunks hit different workers, the later-version chunk can commit first.

**3. What is the difference between last-version-wins and strict sequential application?**

Last-version-wins accepts the latest snapshot without applying intermediate events. Strict sequential application requires every event to apply at `nextVersion`, essential for deltas and state machines.

**4. If a projection sits at version 9 and receives version 11, what should the writer do?**

Do not apply delta 11. Flag the gap and defer/retry/park per policy while waiting for version 10 or an explicit business decision.

**5. Why must sequence guards coordinate with a ledger inside one transaction?**

To protect applied state and verify exact duplicates, avoiding double projection updates or missing ledger entries if a worker crashes mid-operation.

**6. Can you route a chunk by the first item's `accountId`?**

Unsafe if the chunk mixes multiple `accountId`s. True key affinity requires grouping/routing so every event of a key hits the right lane alongside cross-chunk ordering.

**7. If workers save events to an inbox and return success replies, is business work finished?**

Only if the job contract defines completion as **inbox ingestion**. If projections must finish applying first, add synchronization/backlog reconciliation before marking complete.

**8. Why can adding workers fail to speed up a hot account?**

Because strict per-account order creates a serial critical path. Extra workers helping other accounts cannot shorten the hot account's dependency chain.

**9. When is remote partitioning simpler than remote chunking?**

When the source partitions cleanly by key/range and each worker reads its own slice in order, avoiding mixed-key chunk routing and cross-chunk broker barriers.

**10. How do you verify ordering across restarts?**

Test intentionally reordered chunks, mid/post-commit worker kills, and duplicate replays, then check `lastAppliedVersion`, ledger/`eventId`, gaps, and final business state against the pinned source.

---

**Key takeaway:** In remote chunking, **the order in which the manager reads and sends chunks does not guarantee the order in which workers commit**. Only serialize the whole pipeline when business rules strictly demand global order; when per-key order is needed, design key affinity or a durable sequencer backed by **sequence/version guards, idempotency, retry/restart controls, and data reconciliation**. Broker FIFO is a transport property, not a business correctness guarantee. Good architecture meets **ordering requirements with sensible parallelism and operational cost**.
