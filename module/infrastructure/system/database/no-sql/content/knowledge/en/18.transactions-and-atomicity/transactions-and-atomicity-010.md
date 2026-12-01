# Cost of Distributed Transactions, Locks, and Resource Hold Time

In a NoSQL database, updating a single document or key can be very fast. However, business operations such as **reserving stock, transferring funds, placing an order, or transferring ownership** often require multiple records to change consistently. When data spans multiple shards, partitions, or nodes, the system must coordinate across data owners. The cost is not merely the number of write statements: it also includes **network round trips, logging, conflict checks, locking or version retention, commit waits, retries, and recovery**.

The topic *Cost of Distributed Transactions, Locks, and Resource Hold Time* in the **Transactions and Atomicity** chapter focuses on three questions:

1. Which business invariants genuinely require atomicity, and which data scope actually participates?
2. What coordination, lock/conflict, and durability costs does a distributed transaction pay?
3. How do you keep transactions short, avoid hot keys, and prevent retry storms while still recovering cleanly on failure?

This lesson uses MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, and multi-service orchestration flows for illustration. Each technology has **different transaction scopes, isolation, consistency, and durability across versions/topologies**; the 2PC diagrams below illustrate reasoning principles rather than implying every system runs that exact algorithm.

## 1. Distinguishing Atomic Updates from Distributed Transactions

An operation like “deduct stock of Product A if sufficient” can be protected by an atomic conditional update on that single record. Yet if an order must hold **Product A and Product B** and transition Order state, the system introduces cross-record invariants.

| Scope | Example | What to Verify |
|---|---|---|
| Single key / document | Deduct remaining tickets if `available >= q` | Condition and deduction share one atomic operation |
| Multiple documents in one engine | Deduct Stock and create Reservation | Are multi-document transactions or recovery protocols available? |
| Multiple shards / partitions | Order touches Stock-A, Stock-B, Order-C across three owners | Requires coordination, logs, conflict handling, and commit |
| Multiple services / systems | Order DB alongside payment provider | No automatic shared ACID transaction exists |

**ACID** is commonly summarized as:

- **Atomicity:** changes within the transaction scope commit as one unit or not at all.
- **Consistency:** invariants are preserved from one valid state to the next, though the database does not automatically know all business rules.
- **Isolation:** concurrent transactions interact under the published isolation level.
- **Durability:** committed outcomes survive covered failure classes per the write-concern/durability contract.

Never infer from “the database has transactions” that you get serializable isolation across multiple Regions or that external systems outside the database are covered.

## 2. Running Example: One Order, Three Data Units

~~~text
Order ord-1001:
  SKU-A, Warehouse HN, quantity=2
  SKU-B, Warehouse HCM, quantity=1

Partition 1: stock SKU-A = 10
Partition 2: stock SKU-B = 5
Partition 3: Order ord-1001 = PENDING_HOLD
~~~

Invariants:

1. Every pool always satisfies `availableStock >= 0`.
2. Order is published as `HELD` only when both SKUs are reserved per policy.
3. One `reservationId` / idempotency key never deducts quantities more than once.
4. Releases/expirations never restore the same stock twice.
5. Never declare payment succeeded simply because the database transaction committed.

If Stock-A is deducted and an error occurs before Stock-B, a single-item atomic step is insufficient. You need a transaction within database scope **or** a workflow with intermediate states, compensation, and reconciliation.

## 3. Multi-Participant Coordination Diagram

~~~mermaid
sequenceDiagram
    participant C as Client
    participant O as Transaction Coordinator
    participant A as Shard A
    participant B as Shard B
    participant R as Order Shard
    C->>O: Reserve order
    O->>A: Prepare/validate Stock A
    O->>B: Prepare/validate Stock B
    O->>R: Prepare Order state
    A-->>O: Ready
    B-->>O: Ready
    R-->>O: Ready
    O->>O: Durable commit decision
    O->>A: Commit
    O->>B: Commit
    O->>R: Commit
    O-->>C: Result
~~~

This illustrates a conceptual **prepare/commit** coordination model, not the exact wire protocol of MongoDB, DynamoDB, or Cassandra. Engines may use coordinators, snapshot timestamps, validation, replication quorums, transaction logs, or combinations thereof.

One slow or failing participant affects the entire transaction, even if the other two participants already finished their local work.

## 4. Breaking Down Distributed Transaction Cost

| Component | Cause | Manifestation |
|---|---|---|
| Network RTT | Coordinator calls multiple nodes/shards | Higher latency, sensitive to cross-Region links |
| Routing / fan-out | Locating and contacting multiple data owners | Multiple RPCs and responses |
| Read / validation | Checking versions, stock, predicates | CPU, I/O, abort probability |
| Prepare / commit | Coordinating a shared decision | Multiple rounds and transaction state |
| Recovery logging | Persisting decision/redo/undo per engine | I/O, fsync, or quorum waits |
| Locks / conflict tracking | Guarding concurrent updates | Waits, aborts, deadlocks |
| Snapshot retention | Retaining versions for active transactions | RAM/disk/GC pressure and delayed cleanup |
| Retry / backoff | Conflicts, timeouts, or failovers | Higher total load and p99 |
| Index maintenance | Modified fields carry indexes | Write amplification |
| Coordinator recovery | Resolving prepared / in-doubt states | Higher operational complexity |

A simple timing model:

\[
T_{tx}\approx T_{routing}+T_{validation}+T_{coordination}+T_{commit}+T_{waiting}+T_{response}
\]

Steps may overlap in parallel, so this is **not an exact timing formula for any single product**. It helps categorize root causes in traces. When `T_waiting` dwarfs everything else, micro-optimizing serialization barely improves tail latency.

## 5. Two-Phase Commit: Two Phases Are Not Free

Classic **Two-Phase Commit (2PC)** coordinates participants via:

- **Prepare:** coordinator asks participants whether they can commit; each participant validates, persists prepared state, and guarantees it can honor the eventual decision per protocol.
- **Commit / Abort:** coordinator decides and notifies; participants finalize or discard.

~~~mermaid
flowchart TD
    A["BEGIN"] --> B["PREPARE participants"]
    B --> C{"All READY?"}
    C -->|No| D["ABORT decision"]
    C -->|Yes| E["COMMIT decision"]
    D --> F["Notify abort and release"]
    E --> G["Notify commit and release"]
~~~

**2PC cost:** extra network round trips, state logging, waiting for prepare, holding resources until the decision arrives, and recovering in-doubt transactions. In classic 2PC, a coordinator crashing at an awkward moment can leave prepared participants **blocked awaiting the decision** until the coordinator or recovery protocol resolves it.

### 5.1. 2PC Differs from Consensus and Replication

2PC resolves **a shared decision across participants**. Consensus, such as the Raft/Paxos family, solves agreement among replicas under a specific fault/quorum model. A system may use consensus to persist durable transaction decisions or replicate records, yet 2PC and consensus **are not synonymous**.

Having quorum on each shard individually does not automatically turn multi-shard updates into an atomic transaction. Conversely, 2PC does not automatically survive every coordinator crash without durable decision logging and recovery protocols.

## 6. Cost of the Slowest Participant

When a coordinator sends prepare in parallel to three shards, the phase usually waits for all required participants:

\[
T_{\text{phase}}\gtrsim\max(T_A,T_B,T_C)
\]

This models **tail latency**, not equating full transaction time to a single `max`. Any shard experiencing network jitter, compaction, cache misses, or GC pauses drags down the entire transaction. Touching more owners gives more chances to hit a slow participant.

If data spans multiple Regions, cross-Region RTT can vastly exceed intra-cluster RTT. You cannot compute end-to-end p99 simply by summing per-shard p99s without accounting for ordering, dependencies, and correlated delays. Trace real transactions.

## 7. Lock Types and Concurrency Mechanisms

The word “lock” does not mean only an application mutex:

| Mechanism | Purpose | Trade-Off |
|---|---|---|
| Exclusive write lock | Blocks conflicting writes in a scope | Other writers wait or abort |
| Shared / read lock | Allows concurrent reads | May block writers depending on engine |
| Intent lock | Signals locking intent at a higher level | Requires understanding hierarchy/engine |
| Document / key lock | Narrow record scope | Hot records create contention |
| Range / predicate lock | Protects key sets/ranges per isolation | Widens contention scope |
| Metadata / schema lock | Coordinates DDL/indexes and data | Migrations can collide with traffic |
| MVCC snapshot | Readers see consistent versions per isolation | Retains old versions/metadata |
| Optimistic CAS / OCC | Write only if version/predicate unchanged | Aborts/retries under contention |
| Distributed lease | Time-bounded ownership in an external service | Expiry requires fencing to stop stale writes |

**Not every database holds exclusive locks from `BEGIN` to `COMMIT`.** Engines may use MVCC, optimistic concurrency, and conflict detection. Understand that **transaction lifetime** differs from **how long any specific lock is held**.

## 8. Transaction Lifetime Differs from Lock Hold Time

- **Transaction lifetime:** from transaction start until commit/abort and release of transaction state.
- **Lock hold time:** how long a specific lock is held.
- **Resource retention time:** how long snapshots, connections, transaction metadata, undo/write sets, or prepared states tie up resources.

For example, a transaction opens, reads a snapshot for 2 seconds, and modifies one document in the final 10 ms. Never claim the document write lock was held for 2 seconds if the engine acquires write locks only at write time. Still, snapshot and transaction state persisted for those 2 seconds and exerted real pressure.

A long transaction can affect:

- Old-version retention, delaying garbage collection or cleanup.
- Occupied session, connection, and transaction slots.
- Memory for read/write sets and recovery metadata.
- Duration during which competing writers encounter conflicts or lock waits.
- Prepared participants waiting on decisions and recovery when clients vanish.

The optimization goal is **minimizing how long contended resources are held**, not merely tuning the final statement.

## 9. Hot Keys: One Invariant Can Bottleneck an Entire Cluster

Suppose hundreds of thousands of users contend on one pool:

~~~text
capacityPool:event-42:standard
  available = 100
~~~

Every request must update the same counter in a centralized design. Even across many cluster nodes, coordinating on **one authoritative quota record** creates a hotspot.

Under an idealized model where only one operation uses the resource exclusively at a time, if each takes `H` seconds:

\[
\mu_{\text{serial}}\lesssim 1/H
\]

| Serial Hold Interval | Illustrative Ideal Capacity |
|---|---:|
| 2 ms | ~500 ops/s |
| 10 ms | ~100 ops/s |
| 50 ms | ~20 ops/s |

This is a **serialized single-resource ceiling model**, not a published benchmark or limit of MongoDB, Redis, or DynamoDB. Real engines add batching, conflict retries, sharding/escrow, CPU, network, and other factors.

When arrival rate exceeds sustainable throughput, queues grow; clients time out and retry, and retries inflate load further. A latency hiccup can escalate into a **retry storm** without backoff and admission control.

## 10. Little's Law and the Cost of Overly Long Transactions

In steady state, Little's Law states:

\[
L=\lambda W
\]

where `L` is average in-flight work in the system, `λ` is average completion throughput, and `W` is average residence time per job.

Suppose the system sustains 500 transactions/s:

| Average Duration | Average In-Flight Transactions |
|---|---:|
| 20 ms | 10 |
| 50 ms | 25 |
| 200 ms | 100 |
| 500 ms | 250 |

If lifetime grows from 50 ms to 200 ms while throughput stays at 500/s, active transactions jump from 25 to 100. Those active transactions consume connections, snapshot metadata, memory, and engine-specific slots.

**Never equate `L` with held lock count** if `W` is measured from initial HTTP request to final response. Once saturated, throughput drops, so steady-state illustrations cannot predict queue length during overload.

## 11. Deadlocks, Lock Waits, and Write Conflicts

A classic deadlock:

~~~text
Transaction T1                 Transaction T2
--------------                 --------------
Holds lock Stock-A             Holds lock Stock-B
Wants lock Stock-B             Wants lock Stock-A
Waits on T2                    Waits on T1
~~~

Transactions hold resources needed by each other, forming a wait cycle. Engine handling varies: **deadlock detection** choosing a victim to abort, lock timeouts, timestamp priority, or optimistic conflict resolution.

| Phenomenon | Meaning | Handling Direction |
|---|---|---|
| Lock wait | Waiting to acquire a resource | Measure wait duration; reduce contention |
| Deadlock | Unresolvable wait cycle | Abort one transaction; retry safely |
| Write conflict | Two transactions make incompatible writes | Inspect state; retry per contract |
| Client timeout | Client did not observe outcome in time | Never assume commit did not occur |
| Transaction abort | Transaction changes were not committed | Return business error or appropriate retry |

**A timeout does not prove the transaction failed to commit.** The client can lose the response after the database durably persisted the result. Retrying with a new ID risks deducting stock or creating orders twice.

### 11.1. Consistent Resource Ordering

If multiple transactions need both `Stock-A` and `Stock-B`, accessing them in a fixed canonical order like `Stock-A -> Stock-B` eliminates a class of lock-inversion deadlocks. Still, query planners or engines may reorder execution, and other conflicts remain. Measure under realistic load rather than treating ordering rules as an absolute guarantee.

## 12. MVCC and Snapshot Isolation: Lock-Free Reads Do Not Guarantee All Invariants

**MVCC (Multi-Version Concurrency Control)** serves readers matching versions per snapshot/visibility rules, avoiding blocking every reader behind writers as simple locking models do. The trade-off is maintaining old versions, transaction metadata, conflict checks, and cleanup.

A key anomaly to understand is **write skew**:

~~~text
Invariant: at least one doctor must be on call.

Initially:
  Doctor A = ON_CALL
  Doctor B = ON_CALL

T1 reads both, sees B on call -> sets A = OFF_CALL
T2 reads both, sees A on call -> sets B = OFF_CALL

If both transactions write different records and commit
under isolation that allows this schedule:
  Zero doctors remain ON_CALL.
~~~

Snapshot isolation in certain systems permits this anomaly even though neither write loses data. You need **serializable isolation**, an authoritative on-call quota record, conditional updates, or another invariant guard matching your actual engine.

Never equate “readers see a consistent snapshot” with “all transactions behave as if run serially.” Safety still depends on isolation level and the read/write predicates involved.

## 13. Lock Scope and Hold Duration Drive Contention

An overly broad lock forces unrelated updates to wait on one another:

~~~text
Update Product p100
Update Product p101
~~~

If an application uses one global mutex for the whole catalog, those two operations serialize needlessly. Conversely, if an invariant spans two adjacent seats, locking each seat individually without a group protocol can leave a customer with only half a pair.

Design questions:

1. Does the invariant live in one document, one partition, or multiple records?
2. Do we need key locks, document locks, range/predicate locks, or version CAS?
3. From when to when does each transaction hold resources?
4. Can the condition check move inside an atomic update?
5. Will one slow request stall other requests touching the same resource?

The goal is **the narrowest protection scope that still keeps business rules valid**, not the smallest lock at any cost.

## 14. Never Call Slow APIs While Holding a Database Transaction

Anti-pattern:

~~~text
BEGIN TRANSACTION
  Update Stock
  Call external payment provider over HTTPS
  Call delivery API
  Insert Order
COMMIT
~~~

Payments can take seconds, stall, or drop responses. Meanwhile the transaction holds snapshots, connections, commit state, or locks per engine. Retryable transaction callbacks can charge payment twice; a DB abort after payment capture does not automatically roll back the external provider.

Better workflow:

~~~text
1. Short DB transaction:
   hold Stock + create PENDING Reservation/Order
2. COMMIT, release DB resources
3. Authorize payment with a stable paymentAttemptId
4. Short DB transaction:
   confirm conditionally and write outbox
5. Send fulfillment/email from outbox consumer
6. Void/refund/reconcile if both sides diverge
~~~

**No natural ACID transaction spans a DB and a payment provider.** External network waits belong outside database transactions unless a specialized, verified protocol dictates otherwise.

### 14.1. Multi-Layer Deadlines

If HTTP times out in 3 seconds, DB transaction timeout is 30 seconds, and payment provider timeout is 60 seconds, the client can abandon the request while background work keeps consuming resources. Implement **deadline propagation, cancellation, and cleanup**, while never assuming cancelling an HTTP request automatically cancels an already-triggered commit.

Uncertain commit states must be reconciled by business ID or parked in `PENDING_RECONCILIATION`.

## 15. MongoDB: Multi-Document Transactions

MongoDB supports multi-document transactions on supported topologies. Goal: decrement two stock pools and create a `Reservation` atomically together.

Illustrative Node.js MongoDB driver example (conceptual model; not a complete production service):

~~~javascript
async function holdOrder(client, db, command) {
  const { reservationId, orderId, lines } = command;

  if (!reservationId || !orderId || !Array.isArray(lines) ||
      lines.length === 0) {
    throw new Error("INVALID_COMMAND");
  }

  // Production code must normalize duplicate SKU lines and verify tenant.
  const ordered = [...lines].sort(
    (a, b) => a.poolId.localeCompare(b.poolId)
  );

  const session = client.startSession();
  try {
    return await session.withTransaction(async () => {
      const existing = await db.collection("reservations").findOne(
        { _id: reservationId }, { session }
      );
      if (existing) {
        // Must compare full payload and tenant, not just orderId.
        if (existing.orderId !== orderId) {
          throw new Error("IDEMPOTENCY_CONFLICT");
        }
        return existing;
      }

      for (const line of ordered) {
        if (!Number.isSafeInteger(line.quantity) ||
            line.quantity <= 0) {
          throw new Error("INVALID_QUANTITY");
        }

        const r = await db.collection("stockPools").updateOne(
          {
            _id: line.poolId,
            available: { $gte: line.quantity }
          },
          {
            $inc: {
              available: -line.quantity,
              held: line.quantity
            }
          },
          { session }
        );
        if (r.matchedCount !== 1) {
          throw new Error("INSUFFICIENT_STOCK");
        }
      }

      const r = await db.collection("orders").updateOne(
        { _id: orderId, status: "PENDING_HOLD" },
        { $set: { status: "HELD" } },
        { session }
      );
      if (r.matchedCount !== 1) {
        throw new Error("INVALID_ORDER_STATE");
      }

      const reservation = {
        _id: reservationId,
        orderId,
        lines: ordered,
        status: "HELD",
        createdAt: new Date()
      };
      await db.collection("reservations").insertOne(
        reservation, { session }
      );

      return reservation;
    }, {
      readConcern: { level: "snapshot" },
      writeConcern: { w: "majority" }
    });
  } finally {
    await session.endSession();
  }
}
~~~

**Limitations of the example:** production requires tenant ownership checks, full idempotency-key payload matching, `expiresAt`, unique rules, max transaction lifetime, timeouts/retries, write conflicts, topology checks, and driver-level `UnknownTransactionCommitResult` handling. Never call payment providers or email inside the callback.

In MongoDB, cross-shard transactions incur significantly more coordination and network overhead than single-document updates; never assume every few-document transaction runs as fast as one `updateOne`.

### 15.1. Transaction Callbacks and Side Effects

Transaction helpers can retry callbacks on transient errors. Business IDs must remain stable outside the callback. Never generate random `PaymentAttempt`s or send emails inside callbacks, because re-running a callback does not roll back external side effects.

If commit succeeded yet the client timed out, retrying with the same business key should read the existing state and return it rather than creating a new Reservation.

## 16. DynamoDB: Conditional Writes and Transactional Items

Single-item conditional update:

~~~text
UpdateItem(
  Key = { PK:"STOCK#SKU-A", SK:"WAREHOUSE#HN" },
  ConditionExpression = "available >= :q",
  UpdateExpression = "SET available = available - :q"
)
~~~

This is **pseudocode**, not a full SDK payload. Putting the condition inside the write stops deductions past the item's available count.

To modify multiple items within DynamoDB's supported scope, use **`TransactWriteItems`**. Check limits on item counts, sizes, conditions, transaction conflicts, idempotency tokens, Region/table scopes, and throughput against current service docs.

| Option | Scope | Trade-Off |
|---|---|---|
| Single-item conditional write | One invariant source | Does not atomically write Order in another item |
| Multi-item transactional write | Cross-item invariants within supported scope | Coordination / conflicts / latency |
| Cross-system or cross-Region Saga | Small local transactions per step | Intermediate states and compensation |

An eventually consistent GSI or read replica must never serve as the final authority for quota grants; enforce conditions at the authoritative source.

## 17. Cassandra / ScyllaDB: LWT Has Distinct Costs and Scope

A conditional CQL update:

~~~sql
UPDATE quota_by_event
SET available = 9
WHERE event_id = 'E42'
IF available = 10;
~~~

This demonstrates compare-and-set on an expected value. The response reports applied/not-applied per CQL; on mismatch, the application re-reads and decides whether to retry. This is not a generic subtraction across arbitrary collections or rows.

In supporting systems, **Lightweight Transactions (LWT)** incur extra serial coordination/consensus cost per deployment. Never equate LWT with arbitrary multi-partition/multi-table transactions. CQL batches also carry specific semantics and limits rather than serving as a shortcut for relational ACID workflows.

If every request edits a single hot quota partition, contention spikes even if total data spans many nodes. Measure error rates, p95/p99, LWT latency, and load before locking in the design.

## 18. Redis: Server Atomicity Differs from System-Wide Durability

Redis provides atomic commands and scripting to perform check-and-update in a single server operation:

~~~lua
local q = tonumber(ARGV[1])
if not q or q <= 0 or q % 1 ~= 0 then
  return redis.error_reply("INVALID_QUANTITY")
end

local available = tonumber(redis.call("HGET", KEYS[1], "available"))
if not available then
  return redis.error_reply("POOL_NOT_FOUND")
end
if available < q then
  return 0
end

redis.call("HINCRBY", KEYS[1], "available", -q)
redis.call("HINCRBY", KEYS[1], "held", q)
return 1
~~~

The script protects counters on one key within server execution, yet it neither creates a durable Reservation elsewhere nor stops double-deductions when a client retries. Redis Cluster also enforces hash-slot constraints on multi-key operations.

`MULTI/EXEC` and `WATCH` support command grouping and optimistic checks, yet do not automatically bring relational-DB rollback, isolation, multi-node scope, and durability. Verify AOF/RDB, `fsync` policies, replication, and failover if Redis is a critical transactional source.

## 19. Post-Commit Timeouts: Unknown Outcomes

~~~text
Client                          DB
POST /reservations -----------> BEGIN, WRITE, COMMIT
                       X <---- response lost
Client timeout
~~~

The transaction **may have committed** or **may not have committed**. You must:

1. Generate a stable business-intent ID before calling.
2. Persist state/outcome keyed by that ID within an appropriate consistency boundary.
3. Retry with the same ID and same payload.
4. On duplicates, verify the payload and return the existing outcome.
5. While still unresolved, keep status as `UNKNOWN/PENDING` and reconcile.
6. Never mint a fresh intent ID simply because the first response was lost.

Idempotency does not mean “any command can be retried arbitrarily.” A raw counter decrement will still deduct twice if intent identity is not tracked.

## 20. Retry Budgets, Jitter, and Error Classification

~~~text
for attempt in 1..maxAttempts:
    try:
        executeTransactionWithStableBusinessId()
        return result
    catch transientConflict:
        backoffWithJitter()
    catch unknownCommitResult:
        checkResultByBusinessIdOrDriverCommitProtocol()
    catch businessRejection:
        return failure
return RETRY_BUDGET_EXCEEDED
~~~

This is policy pseudocode, not a replacement for your driver's retry protocol. Distinguish:

- Transient conflict / abort: retry per contract if code emits no duplicate side effects.
- Unknown commit: resolve outcome; never blindly replay a payment.
- Business rejection (out of stock, invalid status): infinite retries never help.
- Auth / validation failure: never retry with unchanged bad inputs.
- Network outage: retries require deadlines, circuit breakers, and admission control.

**Exponential backoff with jitter**, retry budgets, and bounded concurrency prevent retry storms. Set a deadline on the overall request rather than giving every retry an unbounded clock.

## 21. Distributed Locks, Leases, and Fencing Tokens

If an application builds a TTL-based distributed lock:

~~~text
Worker A acquires lock "reconcile:order42" with 10s lease.
A freezes for 15s.
Lease expires; Worker B acquires lock and processes.
A wakes up and writes to the authoritative store.
~~~

An expired lease does not stop Worker A from writing afterward. **Distributed locks alone cannot protect invariants** if the write target cannot recognize stale ownership.

A safer protocol uses monotonically increasing **fencing tokens**:

~~~text
A receives token 101
B receives token 102

Target rejects writes carrying a token lower than
the highest accepted token per the authoritative protocol.
~~~

Tokens must be issued and compared atomically and durably. Never use wall-clock timestamps as tokens assuming monotonicity across nodes.

If the problem is simply decrementing a non-negative counter in one DB, a conditional update at the source is far cleaner and less risky than an external distributed lock paired with read-then-set.

## 22. Sagas: Trading Long Transactions for Intermediate States

When Order and Payment span systems without a shared ACID transaction, a **Saga** coordinates small steps with compensation:

~~~mermaid
flowchart TD
    A["Order PENDING_HOLD"] --> B["Hold SKU-A"]
    B --> C{"A held?"}
    C -->|No| X["HOLD_FAILED"]
    C -->|Yes| D["Hold SKU-B"]
    D --> E{"B held?"}
    E -->|No| F["Release SKU-A"]
    F --> X
    E -->|Yes| G["Order HELD"]
~~~

A saga is not instant all-or-nothing atomicity: between Hold-A and Hold-B, partial stock is held. Every step and compensating action needs idempotency, durable state, and retry/reconciliation support.

Benefit: avoids holding DB transactions open while waiting on payment providers or remote services; local transactions stay short. Price: more states, duplicate or out-of-order events, timeouts, failed compensations, and reconciliation overhead.

## 23. Outbox, Inbox, and Reconciliation Keep Transactions Short

An Order commits, then the service crashes before emitting events to Inventory, Search, or Email. Without recovery, the DB holds accurate state while projections and consumers stay unaware.

**Transactional outbox** writes the event inside the DB transaction:

~~~text
BEGIN LOCAL TRANSACTION
  Update Order -> CONFIRMED
  Insert OutboxEvent(evt-1001, OrderConfirmed, PENDING)
COMMIT

Outbox publisher reads event and sends to broker.
Consumer processes idempotently by eventId.
~~~

In engines supporting multi-document transactions, Order and Outbox must share the atomic boundary. Without multi-document atomicity, use embedded events, transaction logs/CDC, or another design with explicit recovery.

An outbox does not guarantee messages are sent only once. The publisher can deliver successfully and crash before marking `SENT`; on restart, it republishes. **Consumer inbox/deduplication** ensures one `eventId` never triggers duplicate side effects.

Periodic reconciliation catches:

- Expired `HELD` reservations whose quota was never released.
- `CONFIRMED` orders missing corresponding projection events.
- Authorized/captured payments where the Order is still `PENDING_PAYMENT`.
- Requested compensations still incomplete.
- Transactions or intents stuck past deadlines.

Reconciliation runs off the critical request path, avoiding long-held DB transactions just to wait for every projection to sync.

## 24. Escrow Quotas and Reducing Hot-Key Contention

If every request competes on `available=1000` in one document, contention caps throughput. One scaling pattern is **pre-allocated quota rights (escrow quotas)**.

Example:

~~~text
Global capacity = 1000

Owner VN: 600 hold rights
Owner SG: 300 hold rights
Unallocated: 100 rights

Sum of allocated + unallocated rights always = 1000
~~~

Each owner allocates strictly within its granted quota, cutting per-request coordination. Rebalancing quota requires a safe transfer protocol:

1. Owner A must stop allocating transferred quota before releasing it.
2. Owner B must not allocate transferred quota until the transfer is confirmed by an authoritative source.
3. Each `transferId` applies at most once across retries.
4. If a transfer times out, look up its outcome instead of transferring again.
5. Total sellable rights across all owners never exceed global capacity.

Escrow **turns per-order coordination into periodic quota-rebalancing coordination**; it does not eliminate consistency requirements. One Region may temporarily sell out while another still holds stock—an explicit trade-off between performance and flexibility.

## 25. Bounding Resources Participating in a Transaction

A transaction touching few documents across many shards/Regions can cost more than one touching many local documents; conversely, touching too many documents on one shard creates huge write sets. There is no simplistic rule that “under N documents is always cheap.”

Variables to factor in:

| Variable | Why It Matters |
|---|---|
| Participant / shard count | Increases coordination and straggler probability |
| Reads / writes per participant | Increases validation, index updates, logging |
| Hot keys | Increases waits, conflicts, and retries |
| Geographic span | Cross-Region RTT and failure modes |
| Transaction lifetime | Holds state, snapshots, and locks longer |
| Document / item size | Network, memory, log, and serialization costs |
| Isolation / write concern | Synchronization level and overhead |
| Index count | Amplifies write cost |
| Retry rate | Multiplies effective traffic over business traffic |
| Background operations | Compaction, index builds, failovers, resharding |

Ways to shrink scope:

- Define proper aggregate roots so key invariants fit in one small unit.
- Use conditional updates when one counter or record suffices.
- Co-locate data **only when access patterns genuinely demand it** and shard keys allow, without building giant hot partitions.
- Move post-commit side effects to outboxes.
- Keep batch migrations and reporting out of user-facing transactions.
- Split long workflows into short state transitions when intermediate states are acceptable.
- Cap line-item counts per transactional order and handle oversized orders explicitly per policy.

**Never fracture an invariant requiring atomicity merely to make transactions shorter.** If steps A and B truly must happen together, use a protocol that upholds the contract rather than splitting APIs and hoping nothing fails.

## 26. Choosing Reasonable Transaction Deadlines and Timeouts

Every transaction needs a **time budget** aligned with business SLAs and engine behavior. Never set an enormous timeout to “prevent timeouts”; that keeps resources pinned during node or network stalls.

Example 2-second request deadline:

~~~text
Request deadline              2000 ms
  Authentication + routing     100 ms
  DB transaction budget        600 ms
  Application processing       150 ms
  Network / response           150 ms
  Buffer / uncertainty        1000 ms
~~~

This is an **illustrative budget**, not universal constants for every system. If a transaction routinely hits 1.5 seconds at p99, investigate the root cause (conflicts, network, data model) rather than raising the timeout to 60 seconds.

### 26.1. Cancellation and Cleanup

When a client disconnects:

- Uncommitted sessions/transactions must abort and clean up per driver contract.
- Never leave connections or transaction states dangling indefinitely.
- When commit outcome is unknown, verify via business ID rather than assuming abort.
- Background workers need leases/ownership or checkpoints.
- Resources held by coordinators/participants require recovery when processes crash.

Measure **HTTP request duration** and **DB transaction lifetime** separately. Track max/oldest active transaction age and transactions waiting on conflicts/locks.

## 27. Overload Protection: Admission Control, Bounded Concurrency, and Backpressure

During traffic spikes, letting every request enter transactions concurrently does not always increase throughput. Queues, lock waits, and conflicts can grow faster than processing capacity.

Load-shedding architecture:

~~~mermaid
flowchart TD
    A["Incoming requests"] --> B["Rate limit / admission"]
    B --> C{"Capacity available?"}
    C -->|No| D["Reject / retry-after"]
    C -->|Yes| E["Bounded concurrency queue"]
    E --> F["Short DB transaction"]
    F --> G{"Success?"}
    G -->|Yes| H["Return result"]
    G -->|Conflict| I["Bounded backoff + retry"]
    I --> E
    G -->|Business fail| J["Return business rejection"]
~~~

Techniques:

- **Admission control / waiting rooms:** cap concurrent requests hitting the same pool.
- **Bounded queues:** never buffer unbounded requests in RAM.
- **Per-key concurrency limits:** avoid flooding a single hot key with conflicting transactions.
- **Circuit breakers / backpressure:** ease load on degraded dependencies.
- **Timeout budgets:** drop stale queued work instead of letting it wait forever.
- **Backoff and jitter:** prevent synchronized retry waves.
- **Load shedding:** controlled rejections beat timing out every request.

When rejecting requests, define clear API contracts: is retrying safe, must the business key stay fixed, when to retry, and whether uncertain prior attempts need reconciliation. Never treat `429`/`503` as proof that an earlier transaction did not commit.

## 28. Which Metrics Measure Transaction Cost?

A dashboard showing only throughput and average latency is blind. Track at least:

| Group | Metrics |
|---|---|
| Latency | p50, p95, p99 end-to-end and DB-only transaction latency |
| Lifecycle | In-flight transactions, active/oldest age, timeouts/aborts |
| Coordination | Participants per transaction, cross-shard calls, network RTT |
| Contention | Lock wait duration, conflicts, deadlocks, abort rates |
| Retries | Attempts per intent, backoff delays, retry success/exhaustion |
| Durability | Commit latency, log sync/quorum waits, replica lag |
| Resources | Connections, session state, memory, write-set size, disk I/O |
| Hot keys | Key/partition contention, queue wait, per-pool throughput |
| Workflow | Saga `PENDING` age, compensation lag, stuck reservations |
| Side effects | Payment reconciliation, outbox/inbox duplicates and lag |

**Transaction abort rate** must separate business rejections (out of stock) from technical aborts (write conflicts, timeouts). Never lump every failure into “database failure.”

With tracing:

~~~text
Trace reservationId = res-1001
  API auth              8 ms
  DB transaction begin  2 ms
  Read/validate        10 ms
  Wait/conflict         0 ms
  Write participants   25 ms
  Commit/quorum        18 ms
  API response          5 ms
~~~

Numbers are purely illustrative. Tag spans with safe correlation/transaction IDs without logging secrets or unnecessary PII. Separate wall-clock duration from actual server work; spans can overlap.

### 28.1. Watch p99, Not Just Averages

Suppose:

~~~text
99% transactions: 30 ms
 1% transactions: 2,000 ms
~~~

The average looks small while 1% of users suffer timeouts or severe slowdowns. Tail latency is often driven by hot partitions, lock waits, aborts/retries, or straggler shards. Measure p95/p99 under load and during failovers or compactions.

## 29. Experiment 1: Local Atomic Update vs. Cross-Shard Transaction

**Assumption:** a test environment running a database supporting multi-document transactions; data spans one or multiple partitions/shards per test.

Design three variants:

| Variant | Operation | Invariant Checked |
|---|---|---|
| A | Conditional update on one Stock document | Stock non-negative |
| B | Transaction updating 2 Stock + 1 Order | Either both SKUs reserved or Order not `HELD` |
| C | Saga of two small holds + compensation | Never `HELD` when partially reserved; release at most once |

Steps:

1. Seed data and keys/partitions so exact placement is known.
2. Run a sequential baseline, then ramp concurrency in stages.
3. Measure offered load, achieved throughput, p50/p95/p99, and conflicts/aborts.
4. Repeat with local participants versus multi-shard/multi-Region participants where topology permits.
5. Induce one slow shard and measure transaction tail-latency impact.
6. Measure DB transaction lifetime and lock wait separately; never infer lock hold time from HTTP latency.
7. Verify **committed** outcomes uphold invariants rather than counting only HTTP 200s.
8. Record version, topology, replication/write concern, indexes, concurrency, dataset, and seed.

Never generalize “2PC is always X times slower” from one test, as engine internals and workloads shift results.

## 30. Experiment 2: Hot Keys and Resource Hold Time

Create a pool with capacity 10 and fire 100 concurrent requests for 1 unit each, each with its own business ID.

~~~text
For i in 1..100 concurrently:
    Reserve(pool="event-42", quantity=1, intentId="req-" + i)

After all settled:
    Read authoritative state
    Assert available >= 0
    Assert held + confirmed <= 10
    Assert each intent applied at most once
~~~

Next, test:

- Run a transaction containing only required DB operations.
- Run a variant with an intentional 100 ms sleep inside the transaction (in lab only).
- Run the same variant with 500 ms; measure conflicts, lock waits, and p99.
- Cap in-flight transactions from 100 down to 10, then down to 5.
- Compare throughput and latency while counting rejected/timed-out requests.

If an engine does not hold write locks during sleep, impact surfaces in snapshot retention, transaction age, write conflicts, or other resources; **never attribute all slowdowns to locks** without metrics proving it.

A system may reject many requests for out-of-stock; that is valid business rejection, distinct from technical failures. Never force exactly 10 HTTP 200 responses when timeouts or admission limits apply—yet **never exceed 10**.

## 31. Experiment 3: Fault Injection Around Commit and Retries

Key scenarios:

| Scenario | Verification |
|---|---|
| Client times out before server starts | Zero side effects |
| Client times out while DB executes | Either aborted or committed; verify by ID |
| Commit succeeds, response lost | Retrying same ID never duplicates |
| Coordinator crashes between prepare/commit | Recovery drives participants to valid state per protocol |
| One participant stalls abnormally | Bounded waits, p99, and cleanup |
| Two transactions acquire Stock-A/Stock-B in opposite order | Deadlocks/conflicts handled cleanly with bounds |
| Worker holds SKU-A and crashes before SKU-B in Saga | Compensation/recovery retries cleanly |
| Outbox publishes successfully yet publisher ACK lost | Duplicate events produce no duplicate side effects |
| Payment authorized yet Order unconfirmed | Reconciled, voided, or refunded per policy |
| Old worker lease expires while worker still runs | Fencing blocks stale writes |

Never inject crashes or failovers in production “to test luck.” Build a test harness observing transaction outcomes and final authoritative state, then assert invariants.

## 32. Decision Table: Transaction or Workflow?

| Need | Starting Choice to Evaluate | Rationale |
|---|---|---|
| Decrement a non-negative counter | Atomic conditional update | Single invariant source, minimal coordination |
| Update multiple fields in one document | Atomic document update | Keeps boundary tight |
| Order + Reservation in one engine | Multi-document transaction if suitable | Protects joint commit invariant |
| Multiple shards in one engine | Distributed transaction per contract | Ensures atomicity, pays coordination cost |
| DB and payment provider | State machine + provider idempotency + reconciliation | No shared ACID transaction |
| Warehouses/Regions lacking shared transactions | Business Saga / escrow | Allocates rights, manages intermediate states |
| Exclusive background job | Lease + fencing or CAS | Stops stale workers from writing |
| Search/cache update after Order commit | Outbox/CDC + idempotent projection | Avoids stretching DB transactions |
| Batch migration of millions of records | Chunks + checkpoints/retries + reconciliation | Avoids oversized/long transactions |

The choice depends on **invariant requirements**, not dogma like “NoSQL must be eventual consistency” or “everything must be an ACID transaction.” Broad transactions can be correct yet expensive; sagas can keep hot paths cheap yet demand solid recovery engineering.

## 33. Common Misconceptions

| Misconception | Why It Is Wrong | Sound Practice |
|---|---|---|
| Multi-document transactions run as fast as single-key updates | Adds coordination, locks, and logging | Benchmark across real participants and topology |
| Having transactions means serializable everywhere | Isolation levels differ | Verify exact isolation contract and invariants |
| MVCC uses no locks so it holds no resources | Snapshot/version retention still costs | Track transaction age and cleanup |
| Client timeout means rollback | Commit may succeed while ACK drops | Idempotency IDs + outcome lookup |
| Infinite retries increase success rate | Causes retry storms and queue collapse | Backoff, jitter, retry budgets |
| TTL distributed locks alone stop races | Stale workers can write past expiry | Fencing tokens or atomic source conditions |
| 2PC solves all coordinator failures automatically | Prepared participants can block pending recovery | Durable decision logs and recovery protocols |
| Consensus equals 2PC | Solves different problems and scopes | Distinguish replication/quorum from atomic commit |
| Same shard means zero contention | Hot records/partitions still contend | Track hot keys and conflict rates |
| Cross-Region transactions add just one RPC | Multiplies RTT, commit, quorum, and tail latency | Measure end-to-end in actual topology |
| Extending transaction timeouts fixes errors | Holds resources longer, worsens p99 | Fix root causes; bound transaction lifetime |
| Calling payment inside a transaction is safe | Payments do not roll back with DBs | State machines, idempotent provider calls |
| Sagas give instant all-or-nothing | Intermediate states exist | Compensation and reconciliation |
| Outbox guarantees once-only publishing | Publishers can redeliver | Idempotent consumers / inbox |
| Broader locks make correctness free | Destroys concurrency | Protect the smallest sufficient boundary |
| Benchmarks need only successful TPS | Hides timeouts, aborts, and tail latency | Measure offered load, rejects, p99, and invariants |

## 34. Design Exercise

**Context:** a platform sells 1,000 tickets for an event. Customers can buy 1–4 tickets, held for 5 minutes before payment. Traffic arrives across two Regions. Some tickets have numbered seats; the payment provider is external.

### Part A — Invariants and Boundaries

1. Write the conservation formula linking `capacity`, `available`, `held`, and `confirmed`.
2. Distinguish the total ticket quota from per-seat uniqueness.
3. Identify which operations need only one document/key and which span multiple units.
4. For an Order mixing general-admission and VIP seats, where does the all-or-nothing invariant sit?
5. Can escrow quotas split inventory across both Regions? State conditions for safe quota transfers.

### Part B — Transaction Cost

1. Sketch prepare/commit across two warehouses or two shards.
2. Separate network, validation, logging, lock wait, and commit in a latency budget.
3. At 200/s throughput and 50 ms lifetime, apply Little's Law to find average in-flight transactions.
4. If lifetime rises to 250 ms at constant throughput, how does in-flight count change?
5. Explain when Little's Law **cannot** be interpreted as held locks.

### Part C — Failures and Isolation

1. Construct an A→B, B→A deadlock example and propose mitigations.
2. Construct a write-skew example where two transactions edit two different documents.
3. After a post-commit client timeout, how does the system verify outcome by business ID?
4. Why isn't a TTL lease enough to block stale workers? Design fencing tokens.
5. What risks arise from calling a payment API inside a MongoDB transaction callback?

### Part D — Operations

1. Compare p95/p99 of conditional updates versus multi-document transactions.
2. Test hot-key contention and concurrency caps.
3. Track aborts, lock waits, retries, and long-lived snapshot transactions.
4. Simulate a slow participant or unknown commit outcome.
5. Write a runbook for an expired `HELD` Reservation whose payment was captured while the Order stayed unconfirmed.

## 35. Self-Check Questions

1. Does a single-key atomic update solve all-or-nothing for an Order spanning two SKUs?
2. Which costs and waiting states does 2PC introduce?
3. Why does 2PC differ from consensus/quorum replication?
4. How can the slowest participant dominate a multi-shard transaction?
5. Are transaction lifetime and lock hold time always identical?
6. Why can MVCC retain old versions for a long time?
7. Does snapshot isolation protect every multi-document invariant?
8. How does a hot key create contention even in a sharded cluster?
9. Under what condition does Little's Law apply to transaction measurements?
10. How do timeouts, deadlocks, and write conflicts differ?
11. Why should external providers never be called inside DB transactions?
12. Which side effects can duplicate inside retryable transaction callbacks?
13. How do conditional updates and business idempotency solve different problems?
14. Do DynamoDB transactional writes share the exact same limits as MongoDB transactions?
15. Can Cassandra LWT replace arbitrary cross-partition transactions?
16. Is an atomic Redis script sufficient for system-wide durable commits?
17. Why do lease-based distributed locks require fencing?
18. Sagas avoid holding long DB resources, but which costs do they increase?
19. Does an outbox still require consumer deduplication?
20. When a transaction slows down, in what order should you inspect lock waits, network, commit, and retries?
21. When do escrow quotas reduce hot-key contention?
22. Why can blindly raising transaction timeouts worsen p99?
23. How do you confirm whether a transaction committed after losing its response?
24. Why must benchmarks measure business rejections separately from technical aborts?
25. What factor should drive the choice between a broad transaction and a Saga?

## 36. Summary

**Distributed transactions carry overhead because multiple data owners must agree on one outcome**, while each owner has independent network latency, durability, state, and failure modes. Core costs include coordination round trips, validation, transaction logging, contention/locks, snapshot retention, aborts/retries, and recovery. Large participant counts and hot keys can spike p95/p99 rapidly even when individual statements are short.

To keep systems accurate under load, start with **invariants and the smallest atomic boundary sufficient to uphold them**. Use conditional updates when one data unit suffices; use multi-document/shard transactions when joint commits are truly required; use Sagas, escrow quotas, outboxes, idempotency, and reconciliation whenever workflows cross transaction boundaries. Always distinguish transaction lifetime from lock hold time, avoid waiting on payments or slow RPCs inside transactions, enforce deadlines and retry budgets, and monitor hot keys, lock waits, abort rates, transaction age, and p99.

Good design is not “zero locks”; it is **knowing exactly where locks or conflicts occur, how long resources are held, who owns commit authority, and how the system recovers when outcomes are ambiguous**.
