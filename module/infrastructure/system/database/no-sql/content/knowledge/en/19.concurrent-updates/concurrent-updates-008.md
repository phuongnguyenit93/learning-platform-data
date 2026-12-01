# Pessimistic Locking and Equivalent Mechanisms by System

## 1. Concurrent Updates and the Question "Who Gets to Write First?"

In a NoSQL application, multiple processes can read and write the same object:

- Two customers simultaneously reserve the last ticket.
- Two workers simultaneously pull a job from a queue.
- A user and a background task simultaneously update an order's status.
- A sync job runs concurrently on two machines after autoscaling.
- Two nodes simultaneously try to update a critical configuration.
- A payment flow spans multiple steps and must not execute twice.

If each process independently reads state, checks conditions, and writes, two processes can both observe the same stale state and make conflicting decisions.

Example of a job:

~~~text
jobId=J100
status=READY

Worker A                           Worker B
--------                           --------
Read status=READY
                                   Read status=READY
Start processing
                                   Start processing
Send notification
                                   Send notification
Mark DONE
                                   Mark DONE
~~~

The database ends up with `status=DONE`, yet the user received **two notifications**.

One approach is **pessimistic locking**: when a process prepares to operate on a resource, it acquires exclusive or shared access under a defined protocol; other processes must wait or be rejected before performing conflicting operations.

However, NoSQL systems are not uniform:

- Some products provide explicit document-locking APIs.
- Some use locks managed internally by a transaction engine without exposing explicit SQL `SELECT ... FOR UPDATE` controls to the app.
- Some primarily provide **conditional writes, CAS, or optimistic concurrency control (OCC)**.
- Many applications build **distributed leases** on items/keys and check versions or fencing tokens.
- Some workloads fit a **single-writer queue** better without long-lived locks.

The goal of this lesson is to identify **which locks actually exist, what scope they protect, what happens when a process crashes, and when to choose an equivalent mechanism rather than trying to mimic SQL row locks**.

## 2. What Is Pessimistic Locking?

**Pessimistic concurrency control** assumes conflicts are significant or frequent enough to block competing operations upfront. A process must hold rights on a resource before modifying it, or the transaction engine holds corresponding locks internally.

Diagram:

~~~text
                 Resource R
                     |
            +--------+--------+
            |                 |
            v                 v
        Worker A          Worker B
        acquire(R)        acquire(R)
            |                 |
            v                 v
        GRANTED            WAIT / FAIL
            |
        read-modify-write
            |
        release(R)
                              |
                              v
                           GRANTED
                              |
                          update(R)
~~~

With genuine exclusive locking, two tasks cannot simultaneously hold write rights on the same resource at the same logical instant under the system's guarantees.

### 2.1. "Pessimistic" Does Not Mean Poor Performance

It describes how conflicts are handled:

- **Pessimistic:** block/wait or reject conflicting operations before letting them enter the protected section.
- **Optimistic:** let processes prepare concurrently and check versions/conditions at commit time; on conflict, one side fails and may retry.

Pessimistic locking can be very efficient when transactions are short, contention is high, and the engine supports suitable locks. Conversely, a long-held lock across a distributed network can cause bottlenecks, deadlocks, or stale-owner risks.

### 2.2. Shared Locks vs. Exclusive Locks

In systems with read/write locks:

| Type | Purpose | Can coexist? |
|---|---|---|
| Shared/read lock | Allows multiple readers while guarding against conflicting mutations per engine semantics | Multiple shared locks can usually coexist |
| Exclusive/write lock | Only one holder may modify the resource within lock scope | Usually cannot coexist with conflicting locks |
| Intent locks | Signal lower-level locking intent in hierarchical lock managers | Depends on compatibility matrix |
| Advisory lock | Application voluntarily follows a lock protocol; DB does not automatically block bypassing writes | Safe only if all writers cooperate |

Not every NoSQL database exposes all of these. In particular, a **Redis key created via `SET NX`** does not automatically block an `UPDATE` on MongoDB. It is an **application-level advisory lock**, not a physical row lock enforced by MongoDB.

### 2.3. Locks Have Scope and Lifetime

A lock may bind to:

- A key;
- A document/item;
- A row;
- A partition;
- A collection/table;
- A transaction;
- An external resource: file, job, printer, device, third-party API.

Lifetimes may run:

- Until transaction commit/rollback;
- Until the caller invokes unlock;
- Until the session/connection dies;
- Until the **lease expires**;
- Until a coordinator revokes ownership.

A lock is trustworthy only when you know **its owner, protected target, expiration conditions, and failure behavior**.

## 3. Comparing Pessimistic Locking, OCC, and Single-Writer Coordination

| Criterion | Pessimistic lock | Optimistic CAS/OCC | Single-writer queue |
|---|---|---|---|
| How it works | Acquire rights before modifying | Check condition/version on write | Route requests for the same key to one execution stream |
| On contention | Wait or reject lock acquisition | One request conflicts/retries | Queued sequentially |
| Best suited for | Short critical sections, high race risk | Low/moderate contention, short updates | Hot keys, ordered processing |
| Primary cost | Waiting, holding locks, deadlocks/leases | Retries, re-reads, CAS contention | Queue latency, coordinator operations |
| If worker dies | DB/session/lease must release | Uncommitted or API-determined state | Broker/consumer needs retries and ownership |
| Protection scope | Engine scope or lock protocol scope | Conditional mutation scope | Only if routing and failover preserve a single owner |
| Crossing to another system | Needs sink enforcement/fencing | Needs cross-system transaction/workflow | Needs idempotency/fencing |
| Automatically gives exactly-once? | No | No | No |

**Rule of thumb:** if the invariant lives entirely inside one item/document and the database supports **atomic conditional updates**, evaluate that **before** building a distributed lock. Removing a coordination layer is simpler, faster, and has fewer failure modes.

## 4. What Needs Protection: Operation, Invariant, or Side Effect?

Look at three problems:

### 4.1. Deduct Stock Only If Sufficient

~~~text
Inventory(P100) = {available: 1}
~~~

If only `available >= 0` is required:

~~~text
ATOMIC:
  IF available >= 1:
    available := available - 1
~~~

A **single-item conditional update** usually suffices; no need to acquire a lock, read, subtract, and release.

### 4.2. Only One Worker Processes a Job

~~~text
Job(J100) = {state: READY}
~~~

If a worker must claim a job and process it outside the database, an update:

~~~text
IF state = READY:
  state := PROCESSING
  owner := workerA
~~~

stops two workers from claiming it **at that moment**. Yet if worker A dies, the job must be reassigned: you need leases/deadlines, retries, and idempotency.

### 4.3. Only One Call to a Payment API

Even if only one worker holds lock J100, calling a payment API can:

1. Succeed at the payment gateway;
2. Worker times out before recording the result;
3. Lease expires;
4. Another worker re-processes the job.

A lock **cannot by itself promise** that two independent systems executed a transaction exactly once. You need an idempotency key at the payment provider, durable state logging, reconciliation, and recovery workflows.

**Never choose a locking mechanism before writing down the invariants to protect and the systems affected.**

## 5. Atomicity and Isolation Are Not Always "Having a Lock"

A database operation can be atomic without exposing a long-lived locking API to the application.

### 5.1. Atomic Conditional Update

A conditional mutation evaluated and applied by the engine as one unit:

~~~text
UPDATE product
IF available >= quantity
SET available = available - quantity
~~~

If the engine guarantees atomicity within the item boundary, two competing commands cannot both succeed against stale pre-update state.

This has **an effect equivalent to serializing a single check-and-write step**, without meaning the caller holds a lock across three more network round trips.

### 5.2. Transaction-Managed Locking

A transaction can read, write, and hold internal locks until commit/rollback. How the engine implements it (pessimistic, optimistic, MVCC, conflict detection) varies by product, SDK, isolation level, and mode.

Do not assume having transactions automatically equals SQL `SELECT FOR UPDATE` or locks every read.

### 5.3. Linearizability, Serializability, and Durability

- **Atomicity:** mutations inside the guaranteed scope never half-execute.
- **Isolation:** rules governing how concurrent transactions observe/contend on state.
- **Linearizability:** each operation appears to occur at a single point respecting real-time order of non-overlapping operations.
- **Serializability:** the outcome of concurrent transactions matches some valid serial order.
- **Durability:** how committed data survives failures.

Having **CAS** does not mean cluster-wide operations have serializable isolation. Having a **lock** does not mean durability across failovers. Having **strong reads** does not turn two independent writes into a transaction.

## 6. Application Locks vs. Storage-Engine-Managed Locks

### 6.1. Engine-Enforced Locks

For example, a database offering a document `getAndLock` API: while a client holds the lock under product semantics, competing updates to that document are controlled by the engine.

Advantage: every client going through the engine is subject to it, not only clients that "voluntarily read a lock key."

Limitations: lock duration/size/transaction semantics, cost, and version-specific constraints.

### 6.2. Application-Created Advisory Locks

Example:

~~~text
redis key "lock:report:2026-11-14" = "worker-A"
~~~

The application convention states:

> Only the writer holding the Redis lock may update the report.

Yet if another process bypasses Redis and writes the report straight into MongoDB, MongoDB will not check the Redis lock. To protect the destination resource, either every writer must obey the protocol or **the destination resource must enforce versions/fencing tokens**.

### 6.3. When to Question a Locking Mechanism

Ask:

1. Who issues the lock?
2. Can two clients in two regions both acquire it simultaneously?
3. Can the lock vanish on failover?
4. Is every write to the resource forced to check the lock?
5. If an owner pauses and wakes up after losing the lock, what stops it?
6. Are writes to another database protected?
7. Does a timeout mean the lock wasn't granted or unknown?
8. How long does the lock live and how is it renewed?

Until you can answer these, never call the solution "strict mutual exclusion."

## 7. Leases: Time-Bounded Ownership

In distributed systems, a **lease** is usually far more practical than an indefinitely held lock.

Example coordination record:

~~~json
{
  "jobId": "J100",
  "ownerId": "worker-A",
  "leaseUntil": "2026-11-14T08:05:00Z",
  "fencingToken": 41,
  "state": "PROCESSING"
}
~~~

Each field plays a distinct role:

- `ownerId`: who currently holds the right.
- `leaseUntil`: when the right expires under the protocol.
- `fencingToken`: monotonically increasing generation number used to block stale owners.
- `state`: business state of the job.

### 7.1. Lease Lifecycle

~~~text
READY
  |
  | acquire succeeds
  v
LEASED(owner=A, token=41, until=T1)
  |
  +---- heartbeat/renew ----> until=T2
  |
  +---- finish by valid owner ----> DONE
  |
  +---- lease expired ---------> eligible for acquire by B
                                    |
                                    v
                          LEASED(owner=B, token=42)
~~~

**"Lease expired" does not mean worker A stopped running.** It only means A no longer holds protocol rights and the resource must reject A's actions whenever protection is required.

### 7.2. Guaranteeing Safety and Liveness

A design needs both:

- **Safety:** never two owners simultaneously recognized as authorized to perform conflicting operations on the protected resource.
- **Liveness:** if a worker dies, another worker can eventually resume the work.

A never-expiring lock gives partial safety when healthy but zero liveness if the owner crashes. Leases restore liveness, while requiring **fencing/owner checks** so stale owners cannot break safety.

## 8. Redis: `SET NX PX` as a Basic Distributed Lease

Redis is widely used for caches, sessions, and short-term lock coordination. A common pattern:

~~~redis
SET lock:job:J100 96d682ce-f01c-4810-8e26-uniqueowner NX PX 30000
~~~

Meaning:

- `NX`: set only if the key does not exist;
- `PX 30000`: expire the key after 30,000 ms;
- Value is an **unpredictable random owner token**, unique per acquisition attempt.

On a single Redis instance per command semantics, two clients running `SET NX` on the same key concurrently cannot both succeed for an existing key.

### 8.1. Why Not GET Then SET?

Broken:

~~~text
A GET lock -> nil
B GET lock -> nil
A SET lock=A
B SET lock=B
~~~

Both clients believe they hold the lock. `SET ... NX` combines existence check and write into one atomic command.

### 8.2. Why Must There Be a TTL?

If an owner crashes without a TTL on the lock, the key lingers forever and the job stalls. TTL lets the system recover after failures.

Yet TTL carries a risk: a worker taking longer than the lease without renewing can lose ownership midway.

### 8.3. Releasing a Lock Must Check the Owner

Broken:

~~~redis
DEL lock:job:J100
~~~

Suppose:

~~~text
T0: A acquires 30s lock
T1: A pauses 60s
T2: A's lock expires
T3: B acquires a new lock
T4: A resumes and DELs key -> deletes B's lock
~~~

A script checking owner before deleting atomically:

~~~lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token for this acquisition

if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
else
    return 0
end
~~~

This script protects the **release** in Redis. It does not block writes to another database that worker A already dispatched after its lease expired.

### 8.4. Renewing a Lease Must Also Check the Owner

A script:

~~~lua
-- KEYS[1] = lock key
-- ARGV[1] = owner token
-- ARGV[2] = new TTL in milliseconds

if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], ARGV[2])
else
    return 0
end
~~~

Workers must:

- Renew **before** the deadline with a safety margin;
- Track response latency and network errors;
- Abort/stop work if ownership is lost;
- Never treat a timeout as a successful renewal;
- Avoid long critical sections exceeding lock duration.

### 8.5. Redis Cluster and Multi-Key Lua

If a script touches multiple keys in Redis Cluster, keys must live in the same hash slot per Redis rules. You cannot assume a Lua script coordinates arbitrary keys across shards atomically.

For locks guarding multiple resources, design key scoping, orchestration, and atomicity carefully.

### 8.6. A Redis Lock Is Not a Cross-System Durable Transaction

Redis replication/failover has its own guarantees. A lock written to a primary before reaching a replica can disappear during failover depending on deployment.

Therefore, never treat a simple `SET NX PX` as a **cluster-wide guarantee surviving all network partitions and crashes**, especially for money or external resources without fencing/idempotency.

## 9. Redlock and Multi-Node Redis Lock Limits

Some architectures use **Redlock**, where clients attempt to acquire the same lock across multiple independent Redis nodes and judge success by majority quorum and elapsed time.

Points to understand:

- It is an **application-level lock/lease algorithm**, not a native row lock on the source database.
- Timing assumptions, network latency, clock behavior, crashes/restarts, and resource semantics all affect guarantees.
- A worker paused past the lease can still send stale requests to systems outside Redis.
- Technical debate and analyses exist regarding Redlock's suitability under strong safety requirements.

Thus, when protecting resources where two writers must never both act, evaluate **fencing tokens checked by the target resource**, and/or a coordination service with suitable guarantees. Never conclude "multiple Redis nodes means the lock is 100% bulletproof."

For regenerable cache data, simple locking may suffice. When errors have irreversible consequences, stronger proof is required.

## 10. Fencing Tokens: Blocking Expired Owners

### 10.1. Stale Worker Scenario

~~~text
T0: A acquires lease, token=41
T1: A pauses for 60s due to GC/pause
T2: A's lease expires
T3: B acquires new lease, token=42
T4: B writes data successfully
T5: A resumes and also writes data
~~~

If the target resource trusts only that A once held a lock, it can accept A's stale write.

### 10.2. Fencing at the Actual Write Target

The resource tracks `maxAcceptedToken`:

~~~text
WRITE(token=42, value="new")
    maxAcceptedToken = 42
    ACCEPT

WRITE(token=41, value="old")
    41 < 42
    REJECT
~~~

The token check must run **atomically with the mutation at the target resource**.

MongoDB sink example:

~~~javascript
db.outputs.updateOne(
  {
    _id: "job:J100",
    lastFence: { $lt: 42 }
  },
  {
    $set: {
      result: "new-result",
      lastFence: 42
    }
  }
);
~~~

This snippet illustrates an existing document with `lastFence` and monotonic fencing. For initial creation or upserts, add conditions/unique keys to prevent duplicate creation.

### 10.3. Owner Tokens Differ from Fencing Tokens

| Token | Role | Requirement |
|---|---|---|
| Random owner token | Proves caller acquired that key/lease when renewing/releasing | Must not be reused or easily guessed |
| Monotonic fencing token | Tells the target resource which writer belongs to a newer generation | Must increase across grants and be verified by target |
| Business version | Tracks how source entity state changed | Must have appropriate scope/version semantics |
| Idempotency key | Prevents repeating the same business intent | Stable for the same request |

A random owner UUID has no ordering, so it cannot substitute for a fencing token.

### 10.4. Fencing Token Generation Must Be Trustworthy

Do not blindly assume `INCR fenceCounter` on a Redis setup that can lose writes on failover provides a **durable, strictly monotonic sequence** in every scenario. Monotonicity must be guaranteed by the token-issuing authority under your required fault model.

When a target resource cannot validate tokens (e.g., a third-party API without preconditions), fencing elsewhere **does not block** requests already sent by an old worker. Use idempotency, a gated proxy/gateway, or redesign the flow to mitigate risk.

## 11. DynamoDB: No SQL Row Locks, Use Conditional Claims/Leases

DynamoDB does not provide SQL `SELECT ... FOR UPDATE` syntax for an application to hold a long-lived session lock on an item. Instead, common patterns use:

- `ConditionExpression` on PutItem/UpdateItem/DeleteItem;
- `TransactWriteItems` within supported transaction scope;
- An application- or library-managed lock/lease item;
- Sequential processing per business key when appropriate.

### 11.1. Designing a Lock Item

Example `JobLocks` table keyed by `PK`:

~~~json
{
  "PK": "JOB#J100",
  "ownerId": "worker-A",
  "leaseUntilEpoch": 1794643500,
  "fence": 41,
  "state": "PROCESSING"
}
~~~

Epoch numbers illustrate format only; real timestamps must come from a clock/deadline consistent with your design.

### 11.2. Atomic Acquire When Lease Expires

Conceptual `UpdateItem`:

~~~text
KEY PK = "JOB#J100"

CONDITION:
  attribute_exists(PK)
  AND (
       attribute_not_exists(leaseUntilEpoch)
       OR leaseUntilEpoch < :now
  )

UPDATE:
  SET ownerId = :owner,
      leaseUntilEpoch = :newDeadline
  ADD fence :one
~~~

If `JobLocks` items are pre-created with explicit keys, a succeeding acquire increments `fence` and assigns the new owner in the same atomic operation.

Depending on schema, you can allow conditional creation when the key doesn't exist; handle missing attributes carefully so duplicate locks are never created. The snippet above is a **condition pattern**, not a complete API JSON payload.

### 11.3. Clock and Lease Expiration Notes

DynamoDB does not automatically substitute `:now` with "server time" inside `ConditionExpression`. If clients supply `now` and two workers have large clock skew, one worker might treat a lease as expired prematurely.

Requirements:

- Clock synchronization and clear timeout/lease rules;
- Safety margins;
- Fencing at the sink when stale-write risk is significant;
- Never use a DynamoDB TTL field as a second-accurate release signal: TTL deletion is asynchronous.

### 11.4. Conditional Renew and Release

Renew:

~~~text
UPDATE lock
IF ownerId = :owner
   AND fence = :fence
   AND leaseUntilEpoch > :now
SET leaseUntilEpoch = :later
~~~

Finish:

~~~text
UPDATE lock
IF ownerId = :owner AND fence = :fence
SET state = "DONE"
REMOVE ownerId, leaseUntilEpoch
~~~

If stale worker A sends `fence=41` while worker B holds `42`, A's operation is rejected.

### 11.5. Lock Client Libraries

DynamoDB-backed lock client libraries exist using leases, heartbeats, record version numbers, or equivalent approaches. Using a battle-tested library beats writing an ad-hoc protocol in a few lines, yet you must still verify:

- Behavior when the owner process crashes;
- Behavior on network partitions and timeouts;
- When a renew write succeeds but the response drops;
- When a lease expires while the old owner keeps running;
- When regions/failovers shift;
- When fencing is needed at the target resource.

**A lock library does not turn external non-DynamoDB side effects into atomic transactions.**

### 11.6. Direct Conditional Writes Are Often Simpler Than Lock Items

If the requirement is simply:

> Deduct 2 from stock when `available >= 2`.

Prefer:

~~~text
UpdateItem Inventory(P100)
  ConditionExpression: available >= 2
  UpdateExpression: available = available - 2
~~~

No need to create `JobLocks(P100)`, acquire, read inventory, subtract, and release. Multi-step lock protocols introduce extra crash windows and latency.

## 12. MongoDB: Atomic Updates, Transactions, and Lease Documents

MongoDB handles internal concurrency inside its storage engine, supporting **single-document** atomic operations and multi-document transactions within supported topologies/limits. MongoDB does not expose a general SQL-like `SELECT FOR UPDATE` for clients to hold explicit long-lived row locks while issuing arbitrary round trips.

### 12.1. Claiming a Job with `findOneAndUpdate`

Suppose collection `jobs` has:

~~~json
{
  "_id": "J100",
  "state": "READY",
  "leaseUntil": null,
  "ownerId": null,
  "fence": 0,
  "payload": {"taskType": "EXPORT"}
}
~~~

A worker can try claiming a ready job:

~~~javascript
const now = new Date();
const leaseUntil = new Date(now.getTime() + 30_000);
const workerId = "worker-A";

const claimed = db.jobs.findOneAndUpdate(
  {
    _id: "J100",
    state: "READY",
    $or: [
      { leaseUntil: null },
      { leaseUntil: { $lte: now } }
    ]
  },
  {
    $set: {
      state: "PROCESSING",
      ownerId: workerId,
      leaseUntil: leaseUntil
    },
    $inc: { fence: 1 }
  },
  {
    returnDocument: "after"
  }
);
~~~

Here filter and mutation act on **the same document**, so two workers cannot both claim the same initial state under atomic document update guarantees.

Note that `state: "READY"` only claims from READY. To reclaim a `PROCESSING` job after lease expiration, explicitly design state filters and retry counting.

### 12.2. Claiming the Next Job from a Queue

Across multiple documents:

~~~javascript
const now = new Date();

const job = db.jobs.findOneAndUpdate(
  {
    state: "READY",
    $or: [
      { leaseUntil: null },
      { leaseUntil: { $lte: now } }
    ]
  },
  {
    $set: {
      state: "PROCESSING",
      ownerId: "worker-A",
      leaseUntil: new Date(now.getTime() + 30_000)
    },
    $inc: { fence: 1 }
  },
  {
    sort: { priority: -1, createdAt: 1, _id: 1 },
    returnDocument: "after"
  }
);
~~~

Single-document matching and updating execute atomically, though "all workers always pull jobs in strict global order" is a stronger requirement affected by concurrent inserts, sorting, indexes, and specific semantics. Add appropriate indexes for job lookup fields.

### 12.3. Heartbeat Only While Still Owner

~~~javascript
db.jobs.updateOne(
  {
    _id: "J100",
    state: "PROCESSING",
    ownerId: "worker-A",
    fence: 41,
    leaseUntil: { $gt: new Date() }
  },
  {
    $set: {
      leaseUntil: new Date(Date.now() + 30_000)
    }
  }
);
~~~

If unmatched, the worker must stop assuming it still holds ownership. In production, account for clock skew and unknown heartbeat outcomes on timeout.

### 12.4. Mark Done Only While Still Owner

~~~javascript
db.jobs.updateOne(
  {
    _id: "J100",
    ownerId: "worker-A",
    fence: 41,
    state: "PROCESSING",
    leaseUntil: { $gt: new Date() }
  },
  {
    $set: {
      state: "DONE",
      finishedAt: new Date()
    },
    $unset: {
      ownerId: "",
      leaseUntil: ""
    }
  }
);
~~~

This protects the **job document**. If the worker calls an external API before marking DONE, you still need idempotency/outbox to avoid duplicate calls on timeouts.

### 12.5. MongoDB Transactions Are Not Long-Lived Application Locks

Inside a transaction, the engine manages conflicts, snapshots, and commits per product semantics. Reading multiple documents in a transaction is not a license to hold business resources for minutes waiting on user clicks or external services.

Never hold a MongoDB transaction open waiting on payments or long file transfers. Long transactions cause lock/snapshot/resource overhead and hit lifetime limits.

When ownership must persist across a long workflow, store a **durable reservation/lease state** rather than stretching short transactions into long business locks.

## 13. Cassandra: LWT Is CAS-Equivalent, Not a Long-Lived Row Lock

Apache Cassandra has no SQL `SELECT FOR UPDATE` for clients to hold row locks across multiple requests. When conditional updates are needed, Cassandra provides **Lightweight Transactions (LWT)** using CQL conditions such as `IF NOT EXISTS` or `IF version = ...`.

### 13.1. Claiming a Job with LWT

Example:

~~~sql
CREATE TABLE jobs_by_id (
    job_id text PRIMARY KEY,
    state text,
    owner_id text,
    lease_until timestamp,
    generation bigint
);
~~~

Suppose job J100 is in READY state:

~~~sql
UPDATE jobs_by_id
SET state = 'PROCESSING',
    owner_id = 'worker-A',
    generation = 41
WHERE job_id = 'J100'
IF state = 'READY';
~~~

CQL returns an `[applied]` column indicating whether the condition held. Here, generation `41` was supplied by the application; **never assume LWT automatically generates increasing fencing tokens just because a generation column exists**.

To issue generations safely, use a properly guarded protocol. For instance, the app can read the current generation and issue an LWT matching that exact old value while writing the new generation in one statement; on conflict, re-read and retry.

### 13.2. LWT Uses a Consensus Protocol

LWT incurs coordination across replicas via Cassandra's Paxos mechanism. It provides guarded check-and-write within supported scope, not a lock the caller holds across an entire external workflow.

Never interpret it as:

~~~text
IF state = READY succeeded
    |
    +--> client holds a row lock for 10 minutes
~~~

Instead, the statement completed a transition. If processing takes 10 minutes and can fail over, build **lease owner/generation and retries** in your data/application layer.

### 13.3. Contention and Hot Partitions

Thousands of workers running LWT on the same partition spike latency and cut throughput. Monitor serial consistency, replica health, timeouts, latency, and conflicts.

Never extrapolate LWT throughput from normal insert benchmarks. If a key gets too hot, consider per-key queues or a different data model.

### 13.4. LWT on One Table Does Not Lock Denormalized Tables

Suppose:

~~~text
jobs_by_id[J100]          -> PROCESSING
jobs_by_owner[worker-A]   -> missing
jobs_by_state[READY]      -> still lists J100
~~~

An LWT on `jobs_by_id` does not wrap updates to `jobs_by_owner` and `jobs_by_state` into a multi-table ACID transaction. If using events/outbox or read models, synchronize and reconcile explicitly.

### 13.5. Never Call a Cassandra BATCH Pessimistic Locking

Cassandra batches have distinct semantics, not relational session transactions with row locks. A multi-partition batch does not automatically enforce compound check-and-write invariants across arbitrary tables.

If invariants span multiple objects, redesign the aggregate, consolidate authority into one partition, or adopt another workflow.

## 14. Firestore: Transaction Modes Vary by SDK and Configuration

Cloud Firestore is notable because the term "transaction" covers differing concurrency modes.

### 14.1. Server Transactions

Firestore server SDKs run backend-coordinated transactions. Under **pessimistic concurrency** configuration in supported environments, reading a document in a transaction can hold locks on the involved documents, causing competing transactions/writes to wait or fail per service semantics.

This is an example of **database-managed pessimistic locking**, unlike a Redis advisory lock.

However, concurrency mode can depend on **database edition and configuration**. Some setups use optimistic concurrency. Never look at `runTransaction()` alone and assume pessimistic locking is active.

### 14.2. Mobile/Web Transactions

Mobile/web SDKs implement optimistic concurrency based on document versions/preconditions regardless of database concurrency mode in documented contexts. Never describe them as holding server-side document locks like server transactions.

### 14.3. Inventory Deduction Transaction Example

Suppose `db` is an initialized Firestore server SDK instance:

~~~javascript
const productRef = db.collection("inventory").doc("P100");

const reserved = await db.runTransaction(async (tx) => {
  const snapshot = await tx.get(productRef);

  if (!snapshot.exists) {
    return false;
  }

  const available = snapshot.get("available");

  if (typeof available !== "number" || available < 2) {
    return false;
  }

  tx.update(productRef, {
    available: available - 2
  });

  return true;
});
~~~

Whether the backend runs pessimistic or optimistic mode, the application must treat **transaction commit** as the authoritative decision point. On contention aborts, the SDK may retry the callback.

### 14.4. Beware Side Effects Inside Transaction Callbacks

Broken design:

~~~javascript
await db.runTransaction(async (tx) => {
  const snapshot = await tx.get(orderRef);

  await chargePayment(); // Side effect outside Firestore.

  tx.update(orderRef, {
    status: "PAID"
  });
});
~~~

If the callback retries or the transaction fails, `chargePayment()` can execute multiple times or succeed while the DB never commits.

A safer approach commits state + a durable event marker within the supported transaction scope, then lets an idempotent worker trigger the external side effect.

### 14.5. Transactions Must Not Wait for Humans

Never hold a Firestore transaction open waiting minutes for a user to press "Confirm". For long tasks, persist a deadline-bound reservation/lease state and run short transactions per step.

## 15. Couchbase: `getAndLock` as an Explicit Document Lock Example

Couchbase is one of the few NoSQL stores offering **explicit document locking** via APIs like `getAndLock` and `unlock` in compatible SDKs.

### 15.1. Concept

~~~text
Client A                           Couchbase
--------                           ---------
getAndLock(K, lockTime) --------->
                <--------------- Document + CAS token

Client B: replace(K) ------------>
                <--------------- Locked / conflict

Client A: replace/unlock with
matching CAS --------------------->
                <--------------- Success / release
~~~

Locks are time-bounded by the product, not infinite. In common Couchbase versions, explicit lock durations are typically capped at **a few seconds up to around 30 seconds**, with exact defaults/maxima dependent on your SDK/server version.

### 15.2. Pseudocode

~~~text
locked = collection.getAndLock("order::O100", lockTime=10s)

try:
    newDoc = transform(locked.content)
    collection.replace(
        "order::O100",
        newDoc,
        cas=locked.cas
    )
finally:
    if stillOwnsLock:
        collection.unlock("order::O100", locked.cas)
~~~

This is **pseudocode**, not verbatim API for every Couchbase SDK. After a successful `replace`, the lock may already be released per API semantics; never blindly call `unlock` with a stale CAS token expecting success.

### 15.3. Why Is There a CAS Token Even When Locked?

CAS identifies the exact document revision and prevents a stale caller from interacting incorrectly with a modified document. Lock/unlock behavior if the document mutates while locked must be verified against SDK contracts.

### 15.4. Limitations

- Short, capped lock duration.
- Do not hold locks across multi-minute workflows.
- Increases contention on hot documents.
- Does not protect APIs outside Couchbase.
- Does not automatically provide multi-document transactions.
- Must handle failover/timeouts and lock expiry before client completion.

Couchbase explicit document locks suit **brief single-document critical sections**, not general distributed workflow locking.

## 16. Azure Cosmos DB for NoSQL: ETag, Batches, and Application Leases

Azure Cosmos DB for NoSQL mainly provides concurrency control via **ETag/If-Match** and scoped transactions, not long-lived SQL-style client row locks.

### 16.1. OCC with ETag

An item:

~~~json
{
  "id": "O100",
  "tenantId": "T1",
  "status": "PAID",
  "_etag": "\"etag-7\""
}
~~~

Client reads ETag and sends update/replace with `If-Match`. If the item's ETag changed, the request is rejected, typically with `412 Precondition Failed` per API contract.

This is **optimistic concurrency**. It holds no lock while a user reads and prepares edits.

### 16.2. Transactional Batch

When items share the same logical partition key, Cosmos DB for NoSQL `TransactionalBatch` provides atomic updates within service limits.

If an invariant crosses two logical partitions, a standard batch does not span both. Redesign partition keys/aggregates or use a recoverable workflow.

### 16.3. Lease Documents

An application can maintain coordination documents:

~~~json
{
  "id": "lease:J100",
  "tenantId": "T1",
  "ownerId": "worker-A",
  "leaseUntil": "2026-11-14T08:05:00Z",
  "generation": 41
}
~~~

Then use ETag/preconditions or supported stored procedures/transactions to acquire and renew safely.

**Storing a document with `ownerId` does not create a lock by itself.** Every transition must be guarded atomically. If two clients both read "lease expired" and both replace without preconditions, both think they won.

### 16.4. Change Feed Processor Leases Are Not General Business Locks

Some Cosmos DB SDKs/services use a **lease container** to coordinate change-feed workers. Those leases partition change-feed processor progress; never treat them as exclusive locks for business resources.

Keep stream coordination distinct from order/inventory invariant guards.

## 17. HBase: Row-Level Atomic Mutations Instead of Long Client Locks

Apache HBase supports **row-scoped** atomic operations within engine boundaries, such as `CheckAndMutate`, using internal mechanisms to serialize competing row mutations.

### 17.1. Conceptual Example

~~~text
RowKey = INVENTORY#P100

IF column stock:available >= 1
THEN decrement stock:available by 1
~~~

Actual syntax and supported predicates depend on your HBase API/version; this is a **request model**, not a directly runnable HBase command.

### 17.2. Do Not Assume Multi-Row Transactions

An atomic row mutation does **not** combine:

~~~text
Row INVENTORY#P100
Row ORDER#O100
Row AUDIT#A100
~~~

into a multi-row ACID transaction. Check external transaction layers if available or redesign the data model.

### 17.3. Internal Row Locks Are Not User-Held Session Locks

A database may use internal row locks to execute a row mutation, which is completely different from an SDK lock held by a caller for minutes across multiple requests.

Architectural lesson: **row-level atomicity does not imply a long-lived pessimistic locking API**.

## 18. Elasticsearch/OpenSearch: Optimistic Concurrency Is Not a Transactional Lock

Elasticsearch uses metadata such as `_seq_no` and `_primary_term` for single-document optimistic concurrency:

~~~text
GET document
  _seq_no=42
  _primary_term=3

UPDATE if_seq_no=42&if_primary_term=3
~~~

If the document changed, the request conflicts rather than blindly overwriting.

This is very useful when updating search documents, but:

- It does not turn Elasticsearch into a transactional business store.
- Do not hold locks while calling external services.
- It does not replace event-projector idempotency.
- Search indexes have refresh/visibility lag per engine semantics.
- Search copies are usually derived from an authoritative source.

If business logic must ensure only one worker pays an order, locking on a search document targets the wrong boundary.

## 19. ZooKeeper, etcd, and Consul: Coordinators for Distributed Locks

When multiple services or databases need a shared coordination authority, a dedicated coordination service can be used.

Systems like Apache ZooKeeper, etcd, or Consul provide primitives such as:

- Consensus-backed key/value storage;
- Sessions or leases;
- Watches/notifications;
- Revisions/sequences;
- Conditional transactions;
- Leader election;
- Ephemeral keys/nodes.

Exact capabilities vary by product. Never treat them as interchangeable, especially around ordering, session expiration, and failure semantics.

### 19.1. ZooKeeper Ephemeral Sequential Nodes

A classic lock recipe uses ephemeral sequential nodes:

~~~text
/locks/report/lock-00000101  (worker A)
/locks/report/lock-00000102  (worker B)
/locks/report/lock-00000103  (worker C)
~~~

The worker with the lowest sequence number holds the lock. Others **watch only the immediately preceding node**; when that predecessor disappears, they re-check order.

Watching the predecessor prevents waking every waiting worker on every release (unlike all watching the lowest node).

Ephemeral nodes bind to sessions. If a session expires, the node disappears and another worker wins; **the old worker may still be running** if it hasn't detected session loss yet.

### 19.2. etcd Leases and Revisions

etcd supports leases, compare-and-swap transactions, and concurrency libraries/primitives. A worker holds a key under a lease; on expiry, the key is revoked.

Monotonic revision/index values in etcd can support fencing designs when aligned with cluster scope and history. Ensure the target resource checks for newer tokens; merely logging a revision is insufficient.

### 19.3. Leader Election Does Not Mean the Stale Leader Has Stopped

A paused leader that lost its session may not yet know its leadership ended. A new leader is elected while the old leader wakes up and sends stale writes.

Thus **leader election requires fencing or sink write conditions** whenever two simultaneous leaders causing side effects would be harmful.

### 19.4. Coordinator Overhead

A strong coordinator manages ownership, yet introduces:

- Infrastructure to operate;
- Network round trips;
- Acquisition latency;
- Throughput ceilings on hot locks;
- Session renewals;
- Quorum-loss failure modes;
- Authorization and auditing needs.

Never route lightweight counter increments through a coordinator when storage-level atomic increments already satisfy the invariant.

## 20. Single Writer per Key: An Alternative Worth Considering

Another pattern **serializes commands sharing the same business key**.

~~~text
Commands:
  UpdateOrder(O100, ...)
  CancelOrder(O100, ...)
  ShipOrder(O100, ...)

          |
          v
Partition by orderId
          |
          v
One active consumer for O100
          |
          v
Apply state transitions in order
~~~

If the broker/consumer group guarantees one active owner per partition under your model, same-key commands execute sequentially in a single stream.

### 20.1. Advantages

- Eliminates CAS contention on hot keys.
- Preserves per-key command ordering easily.
- Avoids holding long locks per request.
- Fits state machines, per-entity ledgers, and job queues well.

### 20.2. Limitations

- During rebalances/failovers, an old consumer may still run or commit late.
- Broker delivery usually still requires idempotency.
- Does not protect commands spanning **two different partitions**.
- If any writer writes straight to the DB bypassing the queue, invariants break.
- External side effects still require idempotency/fencing.
- A consumer can crash after DB commit before ACK -> redelivery.

Single-writer is an **execution topology**, not automatic exactly-once magic.

## 21. Deadlocks: Two Locks, Two Workers Waiting on Each Other

Suppose A updates Order then Inventory, while B updates Inventory then Order.

~~~text
Worker A                              Worker B
--------                              --------
lock(Order)                           lock(Inventory)
lock(Inventory) -> WAIT               lock(Order) -> WAIT

        A waits for B; B waits for A
                 DEADLOCK
~~~

Some database transaction engines detect deadlocks and abort one transaction. With **advisory distributed locks**, the application itself must enforce timeouts, lock ordering, and recovery.

### 21.1. Global Lock Ordering

Define a fixed order:

~~~text
ORDER locks first
INVENTORY locks second
~~~

All workers acquire in the same order to eliminate cycles. For multiple IDs of the same type, sort keys canonically before acquiring.

### 21.2. Try-Lock and Timeouts

A worker can:

1. Attempt acquisition with a bounded timeout.
2. On failure, release all already-held locks.
3. Back off with jitter.
4. Retry boundedly or enqueue.

Never hold one lock while retrying indefinitely for the second, which easily causes deadlocks or starvation.

### 21.3. Larger Lock Scopes Increase Contention

A global `lock:all-orders` is simple yet forces all orders to wait in line. Locking per `orderId` raises parallelism while making cross-order invariants harder.

Right granularity beats "lock more to be safer."

## 22. Starvation, Fairness, and Priority Inversion

### 22.1. Starvation

A worker repeatedly fails acquisition because others keep grabbing the lock first. It may never make progress even though the system stays busy.

Redis `SET NX` or conditional item writes generally **do not guarantee FIFO fairness**. When fairness matters, use a queue or lock manager with explicit ordering.

### 22.2. Priority Inversion

A high-priority task waits on a lock held by a low-priority task that is delayed by unrelated work.

With long leases or external I/O inside critical sections, this becomes severe. Rule of thumb:

> **Keep critical sections short and avoid unpredictable I/O while holding a lock.**

### 22.3. Thundering Herd

When a lock expires, thousands of workers rush to acquire it, flooding Redis/DynamoDB/Cassandra.

Mitigations:

- Backoff with jitter;
- Limiting contender concurrency;
- Per-key queues;
- Events/watches for selective wakeup;
- Sharding resources across keys where invariants allow;
- Timeouts and bounded retries.

Never fix thundering herds by removing safety conditions; that merely trades a bottleneck for a race condition.

## 23. Transaction Boundaries and Long-Running Workflows

### 23.1. Short Transactions

A well-behaved transaction looks like:

~~~text
BEGIN
  read/check
  update related records
COMMIT
~~~

Execution is brief, never waiting on UI input or uncontrolled external APIs.

### 23.2. Long Business Workflows

A flow like:

~~~text
Book ticket -> Wait 10 minutes for payment -> Issue ticket -> Send email
~~~

must not hold a transaction or row lock for 10 minutes. Use explicit states:

~~~text
AVAILABLE
   |
   v
RESERVED(expiresAt, owner, generation)
   |
   +--> PAID -> ISSUED
   |
   +--> EXPIRED -> AVAILABLE
~~~

Each step commits via a **conditional transition**. Expiration workers check current state before releasing tickets rather than releasing unconditionally.

### 23.3. TTL Does Not Undo Side Effects

If a reservation record vanishes via TTL:

- The ticket count might remain deducted;
- The payment gateway might already hold funds;
- An event might still sit in a queue.

TTL cleans up storage; it does not replace compensation/undo workflows or ledgers.

## 24. Network Errors and Uncertain Acquire Outcomes

A worker sends:

~~~text
SET lock:job:J100 tokenA NX PX 30000
~~~

The server grants the lock, but the response drops. The client sees a timeout:

~~~text
Client --> lock server: acquire
Server: lock created
Server --> Client: response lost
Client: timeout, unknown whether it holds the lock
~~~

If the client retries with a different owner token, it either collides with its own lock or creates ambiguity.

Protocols need:

- An owner token **stable per attempt**;
- Safe ownership re-querying where appropriate;
- Distinguishing `granted`, `denied`, and `unknown`;
- Never triggering critical side effects without proof of valid ownership;
- Never deleting keys unconditionally to "clear errors";
- Tying request timeouts to actual lease deadlines.

Similarly with DynamoDB conditional writes: timeouts do not mean condition failure and do not prove a lock wasn't granted.

## 25. Crash After Side Effect: Why Locks Do Not Guarantee Exactly-Once

Timeline:

~~~text
T0: A acquires lock J100
T1: A sends email successfully
T2: A crashes before marking DONE
T3: Lease expires
T4: B acquires lock J100
T5: B sends email a second time
~~~

The lock worked as specified: at most one active owner at a time. Yet the email side effect still duplicated.

### 25.1. Action-Level Idempotency

Create a stable `operationId`:

~~~json
{
  "jobId": "J100",
  "operationId": "SEND_EMAIL#J100",
  "recipientId": "U42",
  "state": "PENDING"
}
~~~

Workers pass the same `operationId`, and downstream targets supporting idempotency reject duplicate execution.

If a third party lacks idempotency, design auditing/reconciliation and evaluate business tolerance for rare duplicates. Internal locks cannot deliver end-to-end exactly-once across uncoordinated external systems.

### 25.2. Outbox

When state transitions and outbox records share a suitable transaction:

~~~text
BEGIN
  J100 -> DONE
  INSERT outbox event SEND_NOTIFICATION
COMMIT
~~~

a relay publishes events at-least-once, and idempotent consumers process them. Outbox closes the DB-to-publish gap, though external side effects still need idempotency.

## 26. Multi-Record Invariants and Write Skew

A lock on each individual document still may not protect an aggregate invariant.

Suppose:

~~~text
doctor D1: onCall=true
doctor D2: onCall=true

Invariant: always at least one doctor on call.
~~~

D1 reads D2 is on call and turns D1 off. D2 reads D1 is on call and turns D2 off. If each only CASes/locks **its own document**, both mutations succeed:

~~~text
D1=false
D2=false

Invariant violated.
~~~

This is **write skew**.

### 26.1. Choosing the Right Scope

Options:

- A `ShiftOnCall` aggregate holding the set of doctors, updated atomically;
- A transaction with strong enough isolation for the invariant;
- A single on-call "slot" managing ownership;
- A coordinator/serial command processor per shift;
- A shared condition/lock that every transition must touch.

Locking two independent documents helps only if every mutation participates in a protocol actually guarding the shared invariant.

### 26.2. Do Not Confuse Locking with Constraints

A lock blocks competing writers, yet business rules like "never more than 3 ACTIVE orders per customer" must still be **modeled in data and checked properly**.

Without knowing what invariant you are guarding, you can lock cleanly at the code level while still breaking business rules.

## 27. Hot Keys: When Locks Bottleneck the System

Suppose 10,000 req/s contend on:

~~~text
lock:global-inventory
~~~

If each critical section takes 10 ms, a serialized exclusive lock cannot sustain unbounded concurrency. Intuitively, throughput is bounded by hold time and coordination overhead:

\[
throughput_{max}\ \lesssim\ \frac{1}{holdTime}
\]

This is a rough upper bound for **one serialized exclusive chain**, not a general database SLA.

### 27.1. Narrow the Scope

Replace `lock:global-inventory` with `lock:inventory:P100` when invariants belong to one product. Other products proceed in parallel.

### 27.2. Shorten Hold Duration

Never hold a lock while:

- Calling payment APIs;
- Waiting on email delivery;
- Reading large files;
- Rendering reports;
- Waiting on user input;
- Sleeping or running long I/O retries.

Hold locks only during shared-state protection, preparing inputs before and dispatching outputs after the critical section when safe.

### 27.3. Replace Locks with Atomic Operations

To increment a view count, use `INCR` or database atomic increments instead of lock, read, add, write, release.

To claim a job, use a single-item conditional state transition. When thousands contend on one key, consider partitioned queues.

## 28. Java: Illustrative `LeaseManager` Interface

An application can abstract coordination details from specific Redis/DynamoDB/MongoDB code:

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.Optional;

public interface LeaseManager {

    record Lease(
            String resourceId,
            String ownerId,
            long fencingToken,
            Instant expiresAt
    ) {}

    Optional<Lease> tryAcquire(
            String resourceId,
            String ownerId,
            Duration leaseDuration
    );

    boolean renew(Lease lease, Duration leaseDuration);

    boolean release(Lease lease);
}
~~~

This is a **conceptual interface**, not a safety-guaranteed implementation. Methods must run against an authority with atomic conditions; `Lease` is just a data carrier and does not make a lock trustworthy by itself.

### 28.1. Safer Usage Pattern

~~~java
import java.time.Duration;
import java.util.Optional;
import java.util.UUID;

public final class JobRunner {
    private final LeaseManager leases;
    private final JobService jobs;

    public JobRunner(LeaseManager leases, JobService jobs) {
        this.leases = leases;
        this.jobs = jobs;
    }

    public void tryRun(String jobId) {
        String owner = UUID.randomUUID().toString();

        Optional<LeaseManager.Lease> acquired =
                leases.tryAcquire(
                        jobId,
                        owner,
                        Duration.ofSeconds(30)
                );

        if (acquired.isEmpty()) {
            return;
        }

        LeaseManager.Lease lease = acquired.get();

        try {
            // jobs.process must validate fencing token
            // at the target resource and enforce idempotency.
            jobs.process(jobId, lease.fencingToken());
        } finally {
            // Release only if owner/generation still match.
            leases.release(lease);
        }
    }

    public interface JobService {
        void process(String jobId, long fencingToken);
    }
}
~~~

This snippet **omits heartbeat/renew/cancellation**. Never copy it into production assuming jobs running over 30 seconds stay safe. Its purpose is to show passing owner and fencing token into execution.

### 28.2. What Else Do Long Jobs Need?

- Controlled scheduled heartbeats/renewals;
- Deadlines and cancellation tokens;
- Stopping or aborting cancelable work if renewal fails or returns unknown;
- Target-side fencing token validation;
- Idempotency keys for side effects;
- Crash recovery and resumption;
- Lease acquisition/release logging;
- Bounded retries;
- Compensation for partial completion.

Never spin up an unchecked heartbeat thread without understanding GC pauses, network partitions, and callbacks firing after lease expiry.

## 29. Comparing Mechanisms Across Systems

| System | Explicit pessimistic client lock? | Common mechanisms | Scope & limits to remember |
|---|---|---|---|
| Redis | Not a business DB row lock; key advisory locks | `SET NX PX`, Lua compare-release/renew, `WATCH` | Key/slot, TTL, replication/failover, stale owners |
| DynamoDB | No `SELECT FOR UPDATE` | `ConditionExpression`, `TransactWriteItems`, lease items | Item/transaction limits, clocks, and regions |
| MongoDB | No long-lived public SQL-style row locks | Atomic document updates, transactions, lease docs | Single document or bounded transaction, write conflicts |
| Cassandra | No application-session row locks | `IF` / LWT (Paxos), state + owner | Consensus cost, hot partitions, doesn't lock derived tables |
| Firestore | Server transactions can be pessimistic per mode | Transactions, preconditions | Mobile/web SDKs differ from server; callback retries; txn limits |
| Couchbase | `getAndLock` document API where supported | Explicit document lock + CAS token | Short lock durations, single document |
| Cosmos DB for NoSQL | No long-lived SQL-style row locks | ETag/If-Match, transactional batch, lease docs | Item scope and same logical partition for batches |
| HBase | Internal row serialization | CheckAndMutate / row mutations | Single row, not automatic multi-row transactions |
| Elasticsearch/OpenSearch | Not for business row locking | Sequence/version optimistic concurrency | Document index, refresh/visibility lag |
| ZooKeeper/etcd/Consul | Dedicated coordination primitives | Leases, ephemeral nodes, watches, revisions | Needs target-side fencing, session failures, quorum ops |
| Partitioned queue | Not a database lock | Single active consumer per key | Rebalances, retries, idempotency, not cross-partition atomic |

This table is a **design guide**, not a literal API contract across all versions and editions. Verify support in your exact SDK and production configuration.

## 30. Choosing the Right Mechanism by Use Case

### 30.1. Single-Product Inventory

**Prefer:** conditional decrement on the authoritative item/document.

Reason: the invariant lives on one record and executes briefly. Adding an external distributed lock adds overhead without extra guarantees.

### 30.2. Two Users Editing a Profile

**Prefer:** OCC via version/ETag/CAS token; return conflict on stale snapshots.

Reason: form editing involves long human think time; holding a lock for minutes is impractical. On conflict, users can merge meaningfully.

### 30.3. 20-Minute Video Processing Job

**Prefer:** lease + heartbeat + fencing/idempotency + checkpoints; often queue-backed.

Reason: far too long for DB transactions or `getAndLock`. Workers may crash or pause.

### 30.4. Hourly Singleton Scheduler

Use leader election/leases if a single coordinator is helpful; still enforce **per-period idempotency** so an old and new leader cannot duplicate side effects across lease handoffs.

Example business key:

~~~text
REPORT#2026-11-14T09:00Z
~~~

Conditional creation per period and idempotent processing usually matter more than single-leader election alone.

### 30.5. Money Transfer Between Two Accounts

**Never rely on a simple Redis lock as the sole guard.** Use ledgers, transactions, or protocols protecting multi-record invariants, idempotency, and auditing.

### 30.6. Recomputable Cache Refresh

`SET NX PX` can suffice to reduce stampeding recomputation. If a lock expires and two workers both recompute, they waste CPU without corrupting business state—often an acceptable trade-off.

### 30.7. Seat/Ticket Booking with Deadlines

Use versioned/leased reservation state, conditional transitions, and an authoritative store. If a seat was already reallocated, late payment callbacks must be rejected or compensated per business policy.

## 31. Testing Locks and Leases Under Distributed Faults

Sequential tests:

~~~text
A acquire -> success
B acquire -> fail
A release
B acquire -> success
~~~

are necessary but insufficient.

### 31.1. Two Concurrent Callers

- Place a barrier so 100 callers try acquiring the same resource simultaneously.
- Assert at most one caller wins within a generation.
- Verify losing callers execute zero side effects.
- Record wait times and attempt counts.

### 31.2. Owner Crashes Without Releasing

- A acquires, then crashes.
- Observe lease expiring per contract.
- B takes over and proceeds.
- Ensure A's uncommitted partial work is never treated as succeeded.

### 31.3. Pause Longer Than Lease

- A acquires token 41.
- Freeze A longer than lease duration.
- B acquires token 42 and writes to sink.
- A wakes up and tries writing to sink.
- Sink must reject token 41 when fencing is required.

This is the single most important test separating **"valid lock key"** from **"stale workers cannot cause harm."**

### 31.4. Lost Response After Acquire

- Server grants lock, response is dropped.
- Client must not misinterpret ownership in a way that causes duplicates.
- Verify attempt and owner-token recovery.

### 31.5. Renewal Timeout

- A sends renew; response drops.
- A must not extend its lease on blind faith.
- B may acquire if the real deadline passed.
- Fencing protects the sink if both run briefly.

### 31.6. Failover and Network Partitions

- Evaluate lock state across Redis primary/replica role changes;
- DynamoDB region/replication semantics;
- ZooKeeper/etcd quorum loss;
- Node clock skew;
- Consumer rebalances.

Base chaos tests on your actual system's failure model; never run disruptive production chaos tests without strict safeguards.

### 31.7. Deadlocks and Starvation

- A locks R1 and waits for R2; B locks R2 and waits for R1.
- Observe timeouts/recovery.
- Check whether any worker starves indefinitely due to unfairness.

### 31.8. Once-Per-Business-Key Side Effects

- A sends payment/email successfully, then crashes.
- B picks up the job.
- Verify idempotency stops duplicates within external system limits.

## 32. Monitoring and SLOs for Locking Mechanisms

| Category | Metrics to Measure | Why It Matters |
|---|---|---|
| Acquire | Success/denied/timeout/unknown | Distinguishes contention from infra faults |
| Waiting | p50/p95/p99 wait-to-acquire | Spots lock bottlenecks |
| Hold | Lock/lease hold duration | Spots overly long critical sections |
| Renewal | Renew success/failure/late | Spots owners at risk of losing leases |
| Contention | Attempts per key, retries/backoff | Spots hot keys and thundering herds |
| Fencing | Stale writes rejected | Proves sink blocks expired owners |
| Crash recovery | Jobs reclaimed, time-to-recovery | Evaluates liveness |
| Correctness | Duplicate jobs, oversells, lost updates | Verifies true invariants |
| Distributed | Session expirations, quorum loss, failovers | Monitors coordination health |
| Cost | RU/RCU/WCU, CPU, network, storage | Quantifies lock and retry overhead |

A strong SLO ties to business outcomes, e.g.:

> Each periodic report job publishes at most one final output; every write carrying a stale generation is rejected at the output store.

Latency SLO:

> p95 acquire wait time stays below the target threshold at representative load.

**Never judge a locking mechanism solely by acquire speed.** A blazingly fast lock that occasionally lets a stale worker corrupt state fails high-safety domains.

## 33. Common Pitfalls

**"Every NoSQL store has `SELECT FOR UPDATE`."** No. Many only offer atomic conditional writes or scoped transactions.

**"CAS is a pessimistic lock."** No. CAS is conditional/OCC; it gives mutual exclusion for one transition without holding a long-lived lock.

**"Having `locked=true` in a document locks the resource."** Not if check and write aren't atomic, or if other writers ignore that field.

**"Redis `SET NX` survives every failover intact."** Not automatically. Understand replication, crash modes, and failure guarantees.

**"Having a TTL stops the old worker."** No. Lease expiration does not kill a paused process/thread.

**"Checking the token on release protects all side effects."** No. Sinks need fencing/idempotency when old workers can still issue writes.

**"A random owner UUID is also a fencing token."** No. Random UUIDs carry no monotonic generation order.

**"Issuing fencing tokens from any counter is safe."** Not if the counter can roll back or lose monotonicity across failovers.

**"DynamoDB TTL frees leases to the exact second."** No. TTL deletion is asynchronous; lease logic must check deadline conditions.

**"MongoDB transactions can stay open while the user pays."** Do not do this. Long transactions hit limits and contention; use reservation states.

**"Cassandra LWT holds row locks after the statement ends."** No. It is a conditional Paxos-backed operation, not a long-lived session lock.

**"All Firestore SDKs use pessimistic document locks."** No. Modes and SDKs affect semantics.

**"Couchbase `getAndLock` protects an entire multi-minute workflow."** No. Document lock durations are bounded and do not guard external systems.

**"Two individual locks always protect a global invariant."** No; write skew can still happen.

**"Locks guarantee exactly-once."** No. Crashing after a side effect creates ambiguity; idempotency and recovery are required.

**"Acquire timeout means you definitely didn't get the lock."** No. The response can drop after the server granted it.

**"On conflict, just retry continuously."** Causes thundering herds/starvation; use backoff and limits.

**"One global lock for everything is safest."** Serializes the whole system onto one hotspot. Pick the tightest scope protecting the invariant.

**"Once the coordinator elects a leader, all leader writes are valid."** Stale leaders can keep running; enforce fencing at the resource.

## 34. Self-Check Exercises

### Exercise 1 — Real Locks vs. Advisory Locks

An app uses Redis key `lock:order:O100`. Another service updates MongoDB order `O100` directly without checking Redis.

**Question:** Does the Redis key automatically block the MongoDB command?

**Hint:** No. It is an advisory lock unless all writers cooperate or the MongoDB sink checks fencing/ownership.

### Exercise 2 — CAS or Lock?

Stock for P100 is 1 and two clients order concurrently. The database supports atomic updates with condition `available >= 1`.

**Question:** Do you need a separate distributed lock?

**Hint:** Usually no. A single-item conditional decrement protects the invariant directly and more simply.

### Exercise 3 — Expired Lease

A gets a 30s lease and pauses for 45s. B acquires a new lease before A wakes up.

**Question:** Why is A still dangerous?

**Hint:** A can continue executing side effects after losing rights. Sink-side fencing/authorization is needed.

### Exercise 4 — Which Token for Release?

A Redis lock stores a random owner UUID. Worker A wants to release.

**Question:** Should it run `DEL lockKey` or atomic compare-then-delete?

**Hint:** Atomic compare-and-delete; avoids deleting B's newer lock.

### Exercise 5 — Fencing

A gets token 41; B gets 42 and writes to the sink. A sends a write with 41.

**Question:** What must the sink do?

**Hint:** Reject stale token 41 atomically since the sink already accepted 42.

### Exercise 6 — DynamoDB Lock Item

Two workers read `leaseUntilEpoch=1000` and both see `now=1100`. Both send unconditional updates.

**Question:** Does this guarantee a single owner?

**Hint:** No. Put `leaseUntilEpoch < :now` inside `ConditionExpression` on the same UpdateItem.

### Exercise 7 — Clock Skew

A computes `now` from a clock running 60s fast; B uses an accurate clock.

**Question:** What can go wrong with leases relying on client-supplied `now`?

**Hint:** A may treat an active lease as expired. Use clock discipline, safety margins, and fencing when stakes are high.

### Exercise 8 — MongoDB Job Claim

Two workers call `findOneAndUpdate` filtering `state="READY"`, mutating `state="PROCESSING", ownerId=...` on the same document.

**Question:** What stops both from claiming READY?

**Hint:** Filter and update run atomically on the document under MongoDB semantics.

### Exercise 9 — Cassandra LWT

A client runs CQL `UPDATE ... IF state='READY'`, gets `[applied]=true`, and runs a 20-minute job.

**Question:** Is Cassandra holding a row lock for all 20 minutes?

**Hint:** No. LWT only performs a conditional transition. Safe reclamation needs leases/generations and side-effect guards.

### Exercise 10 — Firestore Callback

A Firestore transaction callback sends an email and then updates a document. The SDK retries the callback twice.

**Question:** How many emails might be sent?

**Hint:** Risk of multiple emails. Move side effects out of the callback and use an idempotent outbox/workflow.

### Exercise 11 — Couchbase `getAndLock`

A worker locks a document for 10 seconds but processes for 40 seconds.

**Question:** Can you trust the lock for all 40 seconds?

**Hint:** No. Lock duration is finite; keep critical sections short or use another mechanism.

### Exercise 12 — Locking Two Resources

A locks Order then Inventory; B locks Inventory then Order.

**Question:** What can happen and how do you mitigate it?

**Hint:** Deadlock. Enforce consistent lock ordering, timeouts, releasing held locks, and jittered retries.

### Exercise 13 — Write Skew

Two doctors check that the other is on call, then each turns off `onCall` on their own document using CAS.

**Question:** Why did both CASes succeed while breaking the invariant?

**Hint:** The invariant spans two documents and isn't guarded by per-document CAS. Use a shared aggregate, transaction, or authority.

### Exercise 14 — Singleton Scheduler

Two pods run yesterday's report. Both contend on a leader lease, and an old pod may resume after a timeout.

**Question:** Besides leader election, what else is needed?

**Hint:** Idempotency per report date, fencing/conditional publishing, and stale-leader handling.

### Exercise 15 — Post-Crash Side Effect

Worker A holds a lock, calls payment successfully, and crashes before writing DONE. B acquires the lock and calls payment again.

**Question:** Did the lock prevent duplicate payment?

**Hint:** No. You need a payment-provider idempotency key, durable records, and reconciliation.

### Exercise 16 — Fairness

100 workers hammer a Redis lock; a few never acquire it.

**Question:** Does this violate FIFO fairness promised by Redis `SET NX`?

**Hint:** `SET NX` makes no default FIFO fairness promise. If fairness is needed, use a queue or ordered lock manager.

### Exercise 17 — Multi-Region

Two independent write regions both acquire a "global lock" stored via local conditions before replication syncs.

**Question:** Does this guarantee a single global owner?

**Hint:** Not by default. You need a globally coordinated authority or an appropriate conflict/resource model.

### Exercise 18 — Stale Owner and Redis Renew

A's lease expired, and B acquired the lock with a different token. A sends an unconditional `PEXPIRE`.

**Question:** What is the risk?

**Hint:** A can erroneously extend B's lock. Renewals must compare the owner token atomically.

### Exercise 19 — Architecture Choice

Three tasks:

1. Increment a cache counter on each request;
2. User edits profile over 5 minutes;
3. Worker exports a video taking 30 minutes.

**Question:** Choose atomic increment, OCC, long-lived lock, or lease?

**Hint:** (1) Atomic increment; (2) OCC/version; (3) Lease + heartbeat + idempotency/fencing—never hold a DB transaction for 30 minutes.

### Exercise 20 — Test Design

A team claims "our distributed lock is safe because two workers never acquired the lock simultaneously in tests."

**Question:** What tests are missing?

**Hint:** Pauses longer than TTL, network partitions, renew timeouts, failovers, unknown acquire outcomes, stale writes, fencing, post-side-effect crashes, and idempotency.

## 35. Production Lock Selection Checklist

- [ ] Invariants to protect are explicitly documented and testable.
- [ ] Authoritative key/document/partition or resource is identified.
- [ ] Checked whether a single atomic conditional write already suffices.
- [ ] If transactions are needed, verified actual scope and isolation.
- [ ] If using advisory locks, verified whether all writers cooperate or sinks enforce.
- [ ] Leases use a unique owner token per acquisition.
- [ ] Acquisition is guarded by an atomic check-and-write.
- [ ] Renew/release verify both owner and generation.
- [ ] Explicit deadline and clock-skew policies exist without relying on instant TTL cleanup.
- [ ] When ownership is lost, workers stop or sinks reject stale writes.
- [ ] Fencing tokens are strictly monotonic and atomically checked at sinks when needed.
- [ ] Timeouts, backoff/jitter, bounded retries, and unknown-outcome handling are in place.
- [ ] Deadlock and starvation mitigations exist when acquiring multiple locks.
- [ ] Critical sections stay short without waiting on users or slow external APIs.
- [ ] External non-DB side effects have idempotency or reconciliation.
- [ ] Recovery workflows handle crashed workers and expired leases.
- [ ] Multi-region, failover, and replication consistency were evaluated.
- [ ] Metrics track contention, wait times, renewals, and stale-writer rejections.
- [ ] Tested pauses, post-commit timeouts, failovers, and duplicate business actions.
- [ ] Never claiming "exactly-once" solely because a lock exists.

## 36. Summary

**Pessimistic locking** is one option to stop conflicting operations before they mutate state. In NoSQL systems, equivalents appear across multiple layers: Couchbase's **explicit document locks**, **transaction-managed locks** in supported Firestore modes, **conditional updates/CAS** in MongoDB, DynamoDB, Cassandra, and Cosmos DB, or **leases** built on Redis, database items, or coordinators like ZooKeeper/etcd.

The key distinction is that **an atomic CAS is not a long-lived lock**, and **an advisory lock in Redis does not automatically block writes to another database**. When work spans seconds or minutes, define what happens on worker pauses, lease expirations, failovers, or dropped responses. **Sink-validated fencing tokens**, alongside owner/generation checks and idempotency, keep stale workers and duplicate business actions at bay.

To choose the right design, start with **the invariant to protect and its data scope**, then pick the simplest mechanism that works: atomic conditional writes for single items, OCC for long forms, transactions for multi-object updates within supported limits, single-writer queues for hot keys, or leases/coordinators for long distributed jobs—always accounting for contention, deadlocks, clocks, retries, recovery, and monitoring.

**Core principle:** a locking mechanism is trustworthy only when granted atomically with clear scope and lifetime, and **every impactful write verifies current ownership at the actual write target**. Cross-system business flows still require transactions, idempotency, or recovery workflows rather than delegating everything to a lock key.
