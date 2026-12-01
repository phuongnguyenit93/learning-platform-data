# Fencing Tokens to Reject Operations from Expired Actors

A worker receives authority to process a report-export job, holds a **distributed lock** with a 30-second TTL, and begins writing the output file. Then the worker stalls due to a **GC pause**, VM suspend, or network disruption for longer than 30 seconds. The lock expires; another worker acquires authority and writes the newer output. The old worker wakes up, still holding its in-memory flag **"I acquired the lock"**, and proceeds to write—overwriting the newer worker's result.

The danger here is that **lock expiration in the coordinator does not force the old process to stop running**. Nothing external guarantees a worker that lost authority will notice and halt right before its next side effect. For critical data sources, you need a mechanism enabling **the receiving target** to recognize and **reject stale actors**.

**Fencing tokens** solve exactly this problem: each new authority grant carries a **higher generation/version number**, and the target resource checks that token when accepting operations. Once the target recognizes generation 42, operations carrying generation 41 are rejected—even if worker 41 is still alive, its network recovered, and it knows the exact write endpoint.

This lesson belongs to the **Consensus and Write Authority** chapter of the **Distributed NoSQL Databases** module. It covers GC-pause failure histories, token issuance rules, target-side conditions, distinguishing leases/CAS/versions/idempotency, and implementations across MongoDB, DynamoDB, Cassandra, Redis, etcd, ZooKeeper, and resources outside databases. Examples also highlight **limitations**: a monotonically increasing token is no silver bullet if the sink skips checking it or has not seen the new generation yet.

## 1. The Problem: A Worker Lost Its Lock Yet Can Still Write

Suppose a **GenerateDailyReport** job uses a distributed lock:

~~~text
lock name: report:daily:2026-11-14
lease duration: 30 seconds
~~~

Timeline:

~~~text
t=00s  Worker A acquires lock -> SUCCESS
t=02s  A starts reading data and building report
t=05s  A hits GC pause / VM suspend
t=30s  Lease A expires
t=31s  Worker B acquires lock -> SUCCESS
t=34s  B writes new report, version B
t=40s  A resumes running
t=41s  A writes old report, version A
~~~

If the target only accepts:

~~~text
PUT /reports/daily/2026-11-14
body = report content
~~~

then A's operation at t=41 can **overwrite** the newer report written by B at t=34.

Things A may still believe:

- "I acquired the lock successfully."
- "I received no lock-revocation event."
- "I checked the lease before starting computation."
- "I hold a valid connection to the database or object storage."

None of these proves **A still holds write authority at t=41**.

## 2. Why Are TTLs and Distributed Locks Insufficient?

A distributed lock/lease typically controls **granting at the coordinator**:

~~~text
acquire(lockName) -> ownerId, expiresAt
renew(lockName, ownerId) -> success/fail
release(lockName, ownerId) -> success/fail
~~~

Once TTL expires, the coordinator can grant the lock to someone else. Yet process A that acquired earlier:

- May stall **after checking authority**, right before writing.
- May wait on a very slow network call.
- May send a request before expiry that arrives at the sink after expiry.
- May never receive lease-expiry notifications.
- May ignore renewal failures due to a bug or exception path.
- May still hold an open connection to the sink despite losing lock authority.

A classic **time-of-check to time-of-use (TOCTOU)** bug:

~~~text
A: checkLease() -> still valid
A: pauses 40 seconds
B: acquires new lock and writes
A: write() using stale checkLease result
~~~

Adding another `checkLease` call right before writing only narrows the race window; it **does not eliminate the race** when authority checks and side effects live in two independent systems.

**Fencing shifts enforcement from client-side trust to a mandatory condition checked at the target resource.**

## 3. What Is a Fencing Token?

A **fencing token** represents a **new authority generation**. In the standard model, successive grants for the same scope receive monotonically increasing tokens:

\[
f_1 < f_2 < f_3 < \dots
\]

Example:

~~~text
Worker A acquires lease -> fencing token 41
Worker B acquires lease -> fencing token 42
Worker C acquires lease -> fencing token 43
~~~

Every call to the sink must carry its token:

~~~json
{
  "resourceId": "report:daily:2026-11-14",
  "fencingToken": 42,
  "operationId": "generate-report-2026-11-14-v42",
  "reportContent": "..."
}
~~~

The target stores the **highest recognized generation** or verifies **current active authority** per protocol:

~~~text
sink has accepted token 42

request token 41 -> REJECT_STALE_OWNER
request token 42 -> handle per conditions of same owner/operation
request token 43 -> accept only if grant contract
                    and write rules allow new generation
~~~

A token does not have to be a single raw integer. It can be **term + sequence, generation, revision, or any unambiguously ordered value** per protocol. What matters is **never reusing old generations and having unambiguous comparison within the protected resource scope**.

## 4. History With Fencing: Stale Actor Blocked

~~~mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock/Lease Authority
    participant B as Worker B
    participant S as Fenced Resource
    A->>L: acquire(report)
    L-->>A: lease, token=41
    Note over A: Long GC pause
    Note over L: Lease 41 expired
    B->>L: acquire(report)
    L-->>B: lease, token=42
    B->>S: write(result B, token=42)
    S-->>B: ACCEPT, maxFence=42
    Note over A: A wakes up
    A->>S: write(result A, token=41)
    S-->>A: REJECT_STALE_FENCE
~~~

Key insight: A can still send the request. **You do not have to rely on A halting itself**; the sink proactively rejects stale tokens based on its recognized state.

Illustrating sink state:

~~~text
Before:
  report = old result A
  highestFence = 40

B writes with token 42:
  report = result B
  highestFence = 42

A writes with token 41:
  rejected
  report is still = result B
  highestFence is still = 42
~~~

## 5. Token Verification Rules Must Be Defined Precisely

A common policy to **prevent writes from lower generations after a higher generation has been recognized**:

~~~text
if token < storedHighestFence:
    reject STALE_FENCE
else:
    atomically apply mutation and update storedHighestFence
~~~

If the same owner may perform multiple writes, a token equal to `highestFence` is usually allowed **within that tenure**, while still requiring operation IDs, record state, permissions, and business preconditions.

If each token may be used only **once**, policy may require:

~~~text
token > storedHighestFence
~~~

so any reuse is rejected. However, that policy breaks if one valid lease needs to perform multiple updates with the same token.

| Policy | Suitable for | Risk if misunderstood |
|---|---|---|
| **token >= highestSeen** | Multiple operations under one lease while blocking lower generations | Retries with the same token can still cause double effects |
| **token > highestSeen** | A single operation/transition per generation | Subsequent valid operations from the same owner are rejected |
| **token == activeEpoch** | Resource knows exact active authority | Requires synchronizing authority source and effects properly |
| **token + operationId + state/version** | Multiple business operations within one generation | More complex metadata and checks |

No single `<` or `<=` operator fits every problem. Write out the **sequential specification** of the protected resource.

## 6. Crucial Limitation: highestSeen Only Blocks After Seeing the New Token

Suppose:

~~~text
Sink highestFence = 40

A holds lease 41.
A's lease expires.
B receives lease 42.

B has NOT sent request to sink yet.
A sends write with token 41.
~~~

If the sink only checks:

~~~text
incomingToken >= highestFence
~~~

then **41 >= 40** and A's operation may be accepted, even though A's lease already expired.

More precisely:

> Comparing **highestSeen fence at the sink** prevents an actor **below a generation already recognized by the sink** from overwriting afterward. It **does not prove the sink immediately knows every lease expiration or new token grant in the coordinator**.

To reject **every operation the instant authority expires**, you need a stronger contract, such as:

- The sink checks **active epoch/owner and lease validity** from an authoritative source ordered consistently with effects.
- Authority and protected state live inside **one atomicity/transaction boundary**.
- The protocol forces **the new generation to be registered/fenced at the sink** before old actors may continue or before new writes start.
- The target supports **fencing/lease-aware writes** natively in its protocol.

Checking active epoch in an external service and then writing to a separate sink introduces a **new TOCTOU window**. Two separate steps do not automatically become atomic.

This is the difference between **fencing by observed generation order** and **instantaneous real-time revocation**. Every implementation must state accurately what it actually guarantees.

## 7. Fencing Tokens Must Be Issued by an Authoritative Source

A valid token needs at least:

1. **Monotonic growth** across valid grants for the same resource.
2. **No reuse** across restarts, failovers, or restores within the guarantee scope.
3. **Binding to ownership/leases** granted through a controlled protocol.
4. **Comparability** by the sink without trusting arbitrary client timestamps.
5. Detection of **forged tokens, wrong scopes, or replays**, per trust model.
6. Generation **atomically with the grant decision** or via a protocol guaranteeing two valid competing owners cannot arise.

Often overlooked: **an independent incrementing counter does not by itself create safe lock authority**. If both A and B grab numbers 41 and 42 without rules governing who actually owns the resource, those tokens are just sequence numbers, not proof of ownership.

## 8. Never Use Wall Clocks as Fencing Tokens

A flawed design:

~~~text
fencingToken = currentTimeMillis()
~~~

Two servers can have skewed clocks:

~~~text
Worker A executes earlier yet clock runs fast:
  token = 1000500

Worker B receives authority later yet clock runs slow:
  token = 1000100
~~~

If the sink picks the larger number, stale A's token looks "newer" than B's.

In addition:

- Clocks can be stepped by NTP.
- Two requests can land in the same millisecond.
- New hosts can boot with wrong clocks.
- Rising timestamps do not prove ownership was granted.

**Fencing needs order established by an authority/protocol**, not a self-reported client timestamp.

## 9. Monotonically Increasing Counters and Consensus

One way to build a token source is maintaining a **per-resource counter** in a store with atomic conditional updates and suitable guarantees:

~~~text
Acquire(resource K):
  transaction:
    if current lease is invalid or expired:
      token := previousToken + 1
      owner := newWorkerId
      leaseId := newLeaseId
      expiresAt := ...
      return token, leaseId
    else:
      reject BUSY
~~~

If the system uses **consensus** to order acquisitions, issued generations can tie to **log index/term/revision** per product contract.

Things to verify:

- Two competing acquires never both succeed for the same exclusive right.
- Tokens never decrease during leader failovers.
- Recognized counters never roll back across restarts/snapshot restores.
- A client timing out during acquire can verify **which token and owner** were actually granted.
- Lease renewals **do not arbitrarily mint a new token** if the contract treats them as the same tenure.

**Consensus does not mean every API on that cluster is linearizable**; verify the exact operation/read mode used to issue tokens.

## 10. Separate Resource Scope and Ordering Scope

Tokens can increment **per resource**:

~~~text
report:daily:2026-11-14
  41, 42, 43, ...

report:daily:2026-11-15
  12, 13, 14, ...
~~~

Or use a namespace-wide generation if the allocator supports it.

Crucially, the sink must compare tokens within **the right scope**:

~~~text
(resourceId, fencingToken)
~~~

Token 42 for the 14th's report is not meaningfully greater than token 13 for the 15th's report if ordering is guaranteed only **per resource**.

Keys must explicitly distinguish:

- `tenantId`.
- logical `resourceId`.
- operation type.
- ownership scope.
- topology/allocator epoch if applicable.

Missing tenant scope can **mix tokens across two customers**, while an unnecessary global counter can create a hot key.

## 11. How Do Fencing Tokens Differ from Lock IDs, Lease IDs, and UUIDs?

| Value | Purpose | Monotonically ordered? |
|---|---|---|
| **Lock name** | Identifies protected resource | No |
| **Owner ID** | Identifies worker/process | Not necessarily |
| **Lease ID** | Tracks lease lifecycle | Not necessarily |
| **Random UUID** | Distinguishes two acquires/operations | No reliable numeric order |
| **Fencing token** | Orders authority generations and blocks stale ones | Must have valid ordering relation |
| **Data record version** | Optimistic concurrency on data | May increase, yet not automatically ownership |
| **Operation ID** | Deduplicates retries of one intent | Not necessarily |
| **Term/epoch** | Marks tenure/protocol generation | Can serve as fence component |

A **random UUID** suffices to verify "only the owner that created the lock may release it," yet **is insufficient** for a sink to tell stale owner A from new owner B without a trusted active-owner store.

Fencing tokens and operation IDs are commonly used **together**, because they solve two different problems.

## 12. Fencing Differs from Optimistic Locking / CAS

**Optimistic locking** protects a record against overwriting a newer data version:

~~~text
record.version = 7

UPDATE record
IF version == 7:
    set payload, version = 8
~~~

**Fencing** protects **actor authority**:

~~~text
Worker A holds generation 41.
Worker B holds generation 42.

Sink recognized generation 42.
All mutations from 41 must be rejected.
~~~

They often combine:

~~~text
Write accepted iff:
  token is not older than protected generation
  AND recordVersion matches expectedVersion
  AND businessState permits transition
  AND operationId not yet applied (if required)
~~~

A **proper CAS on the target record itself** already prevents many races fencing targets. Yet in long-running lease workflows spanning **multiple resources or external side effects**, you still must track which actor may act and where enforcement happens.

## 13. Fencing Differs from Idempotency

Two requests:

~~~text
A, token 41, operationId export-9001
B, token 42, operationId export-9002
~~~

**Fencing:** prevents A (41) from overwriting after B (42) was recognized by the sink.

**Idempotency:** if B (42) resends **export-9002** due to a response timeout, the sink does not apply **export-9002** a second time.

One valid token 42 might be used for:

~~~text
INCR counter +1
INCR counter +1   // retry same operation
~~~

If you only check `token >= highestSeen`, both commands will increment. Therefore:

> **Fencing protects authority order. Idempotency protects how many times an intent applies.**

For payments, inventory reservations, or notifications, fencing cannot replace idempotency.

## 14. Fencing Must Be Enforced Where Effects Occur

Suppose:

~~~text
Lock service: etcd
Protected data: Object storage
Worker: Java service
~~~

The worker gets token 42 from etcd, yet writes to object storage via an unconditional PUT. If object storage ignores tokens:

~~~text
A(token 41) PUT report
B(token 42) PUT report
A(token 41) PUT report again
~~~

the object gets overwritten by A. **Logging the token while the sink ignores it provides zero protection.**

Strategies:

1. **Native conditional writes** if the resource supports predicates on authoritative versions/generations.
2. **Atomic fenced row/document updates** when effects reside in the same database.
3. **Single fenced gateway** accepting mutations, verifying tokens, and forwarding effects under a protocol that avoids introducing new races.
4. **Immutable outputs + atomic pointer/version switch**: workers write separate immutable artifacts, then update the "current" pointer via CAS/fencing.
5. **Reconciliation and idempotency** for external systems lacking shared fencing or transactions.

Never claim "the gateway checks the token before PUT" is enough if **gateway check** and **external PUT** can reorder after the gateway loses authority.

## 15. Safe Pattern: Immutable Artifacts and a Fenced Pointer

Suppose two workers export a report:

~~~text
Worker A (token 41):
  writes reports/2026-11-14/run-41.json

Worker B (token 42):
  writes reports/2026-11-14/run-42.json
~~~

Both files are **immutable and uniquely named**, so A cannot overwrite B's bytes if write permissions are scoped to the path.

A small record manages the active copy:

~~~json
{
  "reportId": "daily:2026-11-14",
  "currentObject": "reports/2026-11-14/run-42.json",
  "highestFence": 42
}
~~~

The sink updates **`currentObject` + `highestFence`** in one atomic conditional mutation. Once token 42 is recognized, token 41 cannot revert the pointer back to `run-41`.

Advantages:

- Older artifacts remain available for auditing without becoming current.
- No distributed transaction needed between writing object bytes and updating the pointer if orphan artifacts are acceptable.
- Pointer commits only after the artifact is completely written and integrity-checked.
- Orphan cleanup runs separately and must never delete the currently referenced artifact.

**Publish correctness lives in the fenced pointer**, not in whether two workers both created files.

## 16. Simple Pattern of a Fenced Write

State:

~~~text
resource R:
  value = initial
  highestFence = 40
~~~

Pseudocode:

~~~text
function fencedWrite(resourceId, token, operationId, value):
    atomic transaction on protected resource:
        record = read(resourceId)

        if token < record.highestFence:
            return STALE_OWNER

        if operationId already applied:
            return PREVIOUS_RESULT

        verifyBusinessPrecondition(record, value)
        write value
        set highestFence = max(record.highestFence, token)
        record operationId and result

    return SUCCESS
~~~

**Essential requirement:** checking the token, applying the effect, and updating `highestFence` must share **one atomicity boundary or sufficiently strong synchronization protocol**. Reading `highestFence` and then writing the payload unconditionally:

~~~text
check(token 41) -> pass
B(token 42) commits
A(token 41) writes payload
~~~

still races.

Some target stores only support optimistic CAS on a single record; when CAS fails, the application must re-read state and distinguish **stale fence** from **business version conflict**.

## 17. MongoDB: Fenced Update Within One Document

If **protected state and `highestFence` live in the same MongoDB document**, a conditional update enforces the check at the source.

Example document:

~~~javascript
{
  _id: "report:daily:2026-11-14",
  currentObject: "reports/old.json",
  highestFence: NumberLong(40),
  lastOperationId: "run-40"
}
~~~

Worker B with token 42:

~~~javascript
const token = NumberLong(42);

const result = db.reportPointers.updateOne(
  {
    _id: "report:daily:2026-11-14",
    highestFence: { $lte: token }
  },
  {
    $set: {
      currentObject: "reports/2026-11-14/run-42.json",
      highestFence: token,
      lastOperationId: "run-42"
    }
  },
  {
    writeConcern: { w: "majority" }
  }
);

printjson(result);
~~~

After success, A tries token 41:

~~~javascript
db.reportPointers.updateOne(
  {
    _id: "report:daily:2026-11-14",
    highestFence: { $lte: NumberLong(41) }
  },
  {
    $set: {
      currentObject: "reports/2026-11-14/run-41.json",
      highestFence: NumberLong(41)
    }
  }
);
~~~

Once the document holds `highestFence=42`, A's filter fails to match and A cannot overwrite via this command.

### Example Limitations

- **Initialize the document and `highestFence` with consistent types**, never allowing an unguarded upsert to recreate a record with a lower fence.
- Updates on **one document** are atomic within MongoDB's guarantees; if the pointer and `highestFence` live in **two documents**, two separate updates are not automatically atomic.
- Token 42 can repeat; the code above **is not full idempotency** for multi-effect operations.
- Choose majority write concern per durability/failover contract; never use a stale secondary read to decide ownership.
- Tokens must come from a **trusted authority**. A client arbitrarily sending token 999 must not automatically be treated as the valid owner.
- Inspect **`matchedCount`/`modifiedCount`** and errors; write timeouts can leave outcomes `UNKNOWN`.

## 18. MongoDB: Granting Tokens and Leases in One Authority Record

Suppose a `resourceLeases` collection holds:

~~~json
{
  "_id": "report:daily:2026-11-14",
  "generation": 41,
  "owner": "worker-A",
  "leaseId": "lease-41",
  "leaseExpiresAt": "2026-11-14T10:00:30Z"
}
~~~

An acquire design must **check the current lease, increment generation, and record owner/leaseId** within the same transaction or atomic conditional operation.

Pseudocode:

~~~text
ACQUIRE(resourceId, workerId):
  atomic conditional mutation on resourceLeases[resourceId]:
    condition:
      lease is empty or determined expired by authority
    effect:
      generation := generation + 1
      owner := workerId
      leaseId := freshLeaseId()
      leaseExpiresAt := newExpiry
    return generation, leaseId
~~~

Never make **the client's clock** the final arbiter of expiration. When using timestamps in MongoDB, understand time sources, clock skew, predicate consistency, and concurrency handling. A conditional update with a valid predicate driven by flawed time can still grant authority erroneously.

When the protected resource lives in another collection, **acquire and fenced write remain two separate operations**. The sink must enforce its own guard; never assume that minting a token in MongoDB makes every external write safe automatically.

## 19. DynamoDB: ConditionExpression as a Target Item Guard

DynamoDB supports conditional writes on single items. With a protected item:

~~~text
PK = RESOURCE#daily-report#2026-11-14
highestFence = 42
currentObject = "run-42.json"
~~~

An `UpdateItem` carrying token 41 can use:

~~~text
Key:
  PK = "RESOURCE#daily-report#2026-11-14"

ConditionExpression:
  attribute_not_exists(#fence) OR #fence <= :token

UpdateExpression:
  SET #fence = :token,
      #current = :object

ExpressionAttributeNames:
  #fence = "highestFence"
  #current = "currentObject"

ExpressionAttributeValues:
  :token = Number(41)
  :object = "run-41.json"
~~~

When `highestFence=42`, the condition evaluates false and the write is rejected with a conditional check failure per API.

Design points:

- If the item **does not exist yet**, `attribute_not_exists` permits bootstrap; restrict initialization rules and permissions carefully.
- **Prevent low tokens from resetting the resource** after Delete/recreate when high-water marks must be preserved.
- `ConditionExpression` and `UpdateExpression` on the same item provide atomic updates within DynamoDB's guarantees.
- Add **version/status predicates** and `operationId` to enforce invariants and deduplicate retries.
- For multi-item effects, evaluate **`TransactWriteItems`** and its limits; single-item `UpdateItem` does not create cross-system transactions.
- Strongly consistent reads and multi-Region transactions have distinct scopes/limits; eventual GSIs cannot replace authoritative decision sources.

If the token allocator and sink are two separate items, reading the active token on the allocator and then calling `UpdateItem` on the sink creates TOCTOU. Use transactions/conditions or a different protocol if the contract requires active-owner checks at mutation time.

## 20. DynamoDB: Granting Authority and Generations in One Item

A lease item:

~~~text
PK = LEASE#daily-report#2026-11-14
generation = 41
owner = worker-A
leaseId = lease-41
expiresAt = ...
~~~

Acquire can be expressed as a **conditional update**:

~~~text
if lease is free or expired under a reliable policy:
  generation := generation + 1
  owner := newWorker
  leaseId := newLeaseId
  expiry := newExpiry
else:
  reject BUSY
~~~

This is conceptual logic, not a ready-to-run API payload. Define **expired** so it does not rely on flawed client-time assumptions and never lets two acquires succeed together.

The **atomic increment** of generation should occur inside the same authority-grant decision, never performed by a client beforehand and only then checked for lock ownership. Skipped generations are usually harmless, whereas a token minted without authority plus a worker self-declaring success breaks security if the sink only checks the highest number.

## 21. Cassandra: LWT and CAS Instead of Timestamp Overwrites

In Cassandra, regular read/write consistency levels like `QUORUM` **do not turn a SELECT followed by an UPDATE into a CAS**. To enforce conditions on a row/partition, use **lightweight transactions (LWT)** within API scope.

Example schema:

~~~sql
CREATE TABLE report_pointer_by_id (
    report_id text PRIMARY KEY,
    highest_fence bigint,
    current_object text
);
~~~

Suppose the row holds:

~~~text
report_id = "daily:2026-11-14"
highest_fence = 42
current_object = "run-42.json"
~~~

A compare-and-set operation:

~~~sql
UPDATE report_pointer_by_id
SET highest_fence = 43,
    current_object = 'run-43.json'
WHERE report_id = 'daily:2026-11-14'
IF highest_fence = 42;
~~~

The application must inspect **`[applied]`**. If another worker already changed `highest_fence`, CAS fails.

### How Is Token 41 Blocked?

A worker must not read current and then blind-write. The protocol needs:

1. Read `highestFence`/row state appropriately.
2. Verify **incoming token is not older than `highestFence`** and was genuinely granted.
3. Update only via **LWT conditioned on the observed value**.
4. If `[applied]=false`, re-read and decide whether to reject or retry.

Using regular unconditional `UPDATE` relies on Cassandra's cell timestamp/conflict semantics; a large timestamp from a stale actor can defeat fencing intentions. Solid guards require conditional/transactional mechanisms and proper token issuance.

**LWT carries its own scope and cost** and never forms an atomic transaction with S3, payment providers, or other partitions.

## 22. Redis: SET NX PX Does Not Provide Fencing on Its Own

A common Redis lock:

~~~redis
SET lock:daily-report lease-abc NX PX 30000
~~~

This ensures at most one client creates the lock key when absent within the instance/protocol scope, yet **`lease-abc`** may simply be a UUID used to release for the right owner.

Timeline:

~~~text
A SET NX -> OK.
A pause > TTL.
B SET NX -> OK.
B write protected resource.
A resume -> write protected resource.
~~~

Redis TTL expiration does not inform the sink that A lost authority.

One idea is minting fencing generations via **`INCR`**:

~~~redis
INCR fence:daily-report
~~~

yet extreme caution is needed:

- **Separate `INCR` and `SET` lock calls** do not form one atomic grant decision.
- Redis replication can be asynchronous; failover/persistence configs may not preserve **non-reusable monotonicity** across all failures.
- Using **`WAIT`** or other replica acknowledgments does not turn Redis into a consensus allocator with every desired guarantee.
- Fetching a high token does not prove the client holds a valid lock.
- The sink still has to check and reject stale tokens.

Redis can be used in systems accepting its failure boundaries, or paired with suitable protocols and durability. However, **never claim Redlock/`SET NX PX` automatically issues monotonically increasing fencing tokens**; random tokens identifying owners are a separate concept.

## 23. Redis: Safe Lock Release and Its Limits

Another bug occurs when A's lease expires and A calls `DELETE`, accidentally deleting B's new lock:

~~~text
A lock value = lease-A
lease A expires
B lock value = lease-B
A DEL lock
-> deletes B's lock
~~~

Therefore release must perform an **atomic compare-owner-then-delete** within Redis's guarantees:

~~~lua
-- KEYS[1] = lock key
-- ARGV[1] = caller's leaseId
if redis.call("GET", KEYS[1]) == ARGV[1] then
  return redis.call("DEL", KEYS[1])
end
return 0
~~~

This prevents **deleting someone else's lock**. It still **does not block A's writes to an external resource outside Redis** once A loses authority. Never conflate:

- Correct release: does not delete B's lease.
- Lease expiry: allows B to acquire.
- Fencing at sink: rejects mutations from A once A is no longer valid per contract.

These three complement one another; none replaces the others.

## 24. etcd: Revisions/Leases and Conditional Transactions

**etcd** is an example of a consensus-backed KV store for metadata coordination. It offers:

- **Leases** with TTLs and keep-alive mechanisms.
- **Transactions (Txn)** supporting compare-then-put/delete.
- **Revision metadata** on keys tracking modification order.
- Lock/coordination APIs per protocol.

A lock design can store keys:

~~~text
/locks/reports/daily-2026-11-14/<owner-key>
~~~

with a lease attached to the key. In lock implementations using **creation revision** or key creation order to determine the owner, the relevant revision can act as a **fencing generation**, provided protocol guarantees are respected.

Conceptual flow:

~~~text
1. Worker registers lock candidate under lease.
2. Waits until valid ownership turn.
3. Obtains fencing token as revision/generation per protocol.
4. Sends token in every request to protected sink.
5. Sink uses atomic predicate to reject lower generations.
~~~

### Caveats

- **Never use an arbitrary revision from an unrelated operation** as proof of ownership.
- Distinguish **create revision, mod revision, lease ID**, and actual lock ownership.
- A disconnected client cannot know for sure whether its lease is still alive; handle renewals and uncertain states.
- An etcd `Txn` does not create a transaction spanning Redis, MongoDB, or object storage.
- If tokens reset due to restoring or migrating the coordination namespace, sinks may hold a higher `highestFence` and reject all new tokens; maintain a consistent epoch/restore plan.

When all protected state lives **inside etcd itself**, a `Txn` comparing current owner/revision and updating the protected key in one transaction can be stronger than forwarding tokens externally.

## 25. ZooKeeper: Ephemeral Sequential Nodes and Authority Ordering

In ZooKeeper, a classic distributed lock recipe uses **ephemeral sequential znodes**:

~~~text
/locks/report-77/lock-0000000041
/locks/report-77/lock-0000000042
/locks/report-77/lock-0000000043
~~~

Candidates wait/watch their predecessor according to the algorithm until acquiring ownership. **Session expiry** removes the ephemeral znode, yet the old client may keep running before noticing its session expired.

Sequence/generation numbers provide ordering for fencing if:

- Tokens belong to the right namespace/lock scope.
- Only the worker that actually reached its acquire turn counts as owner.
- Ordering is never reused within the protected lifetime.
- Parent znodes/namespaces are never deleted and recreated in a way that resets sequences while sinks still hold old history.
- The sink receives the token and enforces a comparison guard.

A **contender's sequence number** is not a write permit before that contender actually becomes the owner; distinguish **receiving a sequence number** from **acquiring the lock**.

## 26. Kafka Consumer Generations and Message-Processing Workers

A worker reads a partition from a broker:

~~~text
Consumer A is assigned partition 3.
A pauses long.
Group rebalances.
Consumer B receives partition 3.
A wakes up, continues sending updates to sink.
~~~

This is a variant of stale ownership. **Consumer group generation / member fencing** can block certain broker interactions per protocol, yet **does not automatically stop external writes** already dispatched by A to a database.

Downstream design:

~~~text
Sink key = (topic, partition, aggregateId)
OwnerGeneration = generation recognized by broker/authority
Write:
  require matching generation
  require event offset/operationId not yet processed
  apply transition atomically
~~~

Never treat a **Kafka offset** itself as a consumer-authority fencing token:

- Offsets describe event position in a partition, not directly **owner tenure**.
- Group assignment generations and transactional producer epochs have distinct meanings.
- Offset checkpoints, event deduplication, and owner fencing must be designed for their respective scopes.

When processing idempotent events from a durable log, the **aggregate's version or event sequence** can matter even more for source-state correctness than worker authority.

## 27. Kubernetes Leases and resourceVersion

A Kubernetes controller may participate in leader election via a **Lease object**. A controller whose lease expired can keep running or have in-flight requests to other APIs/DBs.

Common misconceptions:

- Successful lease renewal does not form an atomic transaction with external protected data.
- Kubernetes **`metadata.resourceVersion`** is an API-server concurrency/watch token per its contract; **never parse or compare it arbitrarily as a global monotonic fencing number across objects**.
- Pod names, UIDs, or pod start times do not establish authority order.

If a controller must protect mutations on a database record, use a generation/term issued under an appropriate protocol paired with **CAS/conditional updates in the database**, or an ownership store sharing a transaction with the protected resource.

## 28. Tokens Must Be Persisted Durably at the Sink

Suppose a sink saved:

~~~text
highestFence = 42
~~~

After a crash, if the sink restarts with:

~~~text
highestFence = 0
~~~

worker A with token 41 could be accepted again.

Therefore, fence state must:

- Be persisted with required durability.
- Replicate under guarantees matching failover needs.
- Not vanish on data-record TTLs or cache evictions while the resource still needs protection.
- Never reset on restoring an old backup without an epoch/authority plan.
- Update **atomically with the effect** or via a safe protocol.

If a new sink is spun up from an old snapshot, include a **bootstrap/rehydration step** ensuring high-water marks never regress behind recognized generations.

### "Replacing the Sink" Must Also Preserve Generations

If a protected file moves from storage A to storage B, storage B does not know token 42. A safe migration **transfers fence metadata alongside data** or relies on an authority validating active generation before writes, with a cutover protocol leaving no gap accepting old tokens.

## 29. Tokens Can Be Forged or Used Out of Scope

A request:

~~~json
{
  "resourceId": "report:daily:2026-11-14",
  "fencingToken": 999999,
  "payload": "malicious update"
}
~~~

If the sink only checks "token > highestFence" and clients are unauthenticated, anyone can send a huge token to lock out legitimate owners (**fence poisoning**).

You need a trust model:

- Only authenticated services may call the sink.
- The sink knows tokens were issued by a trusted authority or signed/verified per protocol.
- Owner, resource, tenant, and token scopes are bound together.
- Never leak authority across tenant A and tenant B.
- Never accept a higher token without required grant/authorization validation.
- Guard integer types and overflow; oversized tokens must not break the allocator.

**Fencing tokens are authorization-enforcement metadata**, not a **secret bearer token** replacing authn/authz.

## 30. Monotonic Tokens Resetting on Restore

A dangerous operational mistake:

~~~text
Before disaster:
  allocator had issued token 1000.
  sink had stored highestFence 1000.

Restore allocator from old snapshot:
  counter is only 900.

New worker receives token 901.
Sink rejects because 901 < 1000.
~~~

If operators disable the sink check "just to get things running again," the system opens the door to stale actors.

Design approaches:

- Restore coordination state and sinks via a recovery protocol preserving generations.
- Use a **durably issued new epoch**, with tokens structured as **`(allocatorEpoch, sequence)`** ordered lexicographically per protocol.
- When rotating namespaces/authorities, run a transition step updating guards on protected resources.
- Never reissue tokens by resetting counters to 0.
- Maintain a runbook for "new token lower than sink high-watermark" rather than lowering fences ad hoc.

Note: incrementing an **epoch** must also be issued and persisted non-regressively. Simply bumping a number on a hostname or deployment version does not prove the new generation holds authority.

## 31. Tokens Do Not Resolve Every Race Across Multiple Resources

Workflow:

~~~text
Worker B token 42:
  1. write object storage
  2. update database status
  3. publish event
~~~

Suppose each destination tracks its own `highestFence`. Observation order can differ:

~~~text
Object storage has already seen token 42.
Database status has only seen token 41.
Message consumer has not seen token 42.
~~~

A fence on object storage **does not automatically stop** A from writing to database status if the database has not yet enforced the new generation.

For cross-system side effects:

1. Pick the **source of truth** for decisions.
2. Separate **preparing immutable outputs** from **committing/publishing pointers**.
3. Protect the commit point with CAS/fencing.
4. Use **outbox/inbox** for idempotent event emission and consumption.
5. Use sagas/reconciliation when external providers cannot join transactions.

Never declare "we have fencing" without specifying **which sinks check tokens**, which guards are atomic, and which side effects can still slip through.

## 32. Late-Arriving Pending Writes: Evaluate at Commit Time

Worker A held a valid lease when **sending** a request, yet network delay stalled it:

~~~text
t1: A token 41 sends write, lease still valid.
t2: Lease 41 expires.
t3: B receives token 42.
t4: B writes successfully at sink.
t5: A's old request only now reaches sink.
~~~

If the sink recorded `highestFence=42` at t4, A's token-41 request must be rejected at t5.

Key point: **send time does not equal effect-acceptance time**. The sink must enforce its guard on arrival, never trusting a client-supplied timestamp:

~~~text
"sentAt": "before lease expired"
~~~

A client can fabricate `sentAt`, and networks can delay packets arbitrarily. Fencing relies on **the authority generation recognized by the sink**, not such hints.

## 33. Comparing Fencing With Killing the Old Process

Another approach tries to terminate old workers:

~~~text
Lease expires -> send kill/terminate to worker A.
~~~

Problems:

- Worker A may be offline and miss the kill signal.
- The OS may delay scheduling.
- An HTTP request already sent by A may still be in flight.
- Side effects to external systems may be retried by proxies/brokers.
- The worker may sit in a partitioned network unreachable by control commands.

**Killing an old worker** reduces wasted work, yet gives no proof the sink will reject delayed requests.

Fencing places the guard at the resource itself, protecting against stale processes you cannot directly control.

## 34. Fencing and Distributed Locks for Cron Jobs

Suppose a **CloseMonthlyInvoices** cron runs across multiple pods:

~~~text
Pod A locks -> token 57
Pod B waits
A is suspended
Lease A expires
B locks -> token 58
~~~

Simple yet flawed design:

~~~text
if (holdLock):
  for each invoice:
    closeInvoice()
~~~

Better design:

~~~text
Acquire lease -> fencingToken
For each invoice:
  closeInvoice(
    expectedState=OPEN,
    expectedOwnerGeneration=fencingToken,
    operationId="close:" + invoiceId + ":" + period
  )
~~~

For each invoice, the source checks business state and deduplicates. Once an invoice is **CLOSED**, a second run must never issue a duplicate charge.

This also explains why a single cron lock cannot fully protect thousands of external operations unless each operation carries conditional/idempotent semantics.

## 35. Fencing in Object Storage: Not Every API Supports Arbitrary Token Comparisons

An object store may support **ETag/conditional PUTs**, object versioning, or other preconditions, yet not necessarily:

~~~text
PUT object IF fencingToken >= highestFence
~~~

Options:

- If object version/ETag serves as CAS, clients fetch the expected version and handle precondition failures.
- Store the **manifest/pointer record** in a database supporting conditional updates and write artifacts to immutable paths.
- Restrict direct worker writes to the "current" path.
- If protected resources require active-epoch validation, co-locate the guard at the commit point or bind via an authority protocol.

**Putting a token in object metadata does not make storage compare tokens.** Check API docs for actual supported predicates, atomicity scope, and versioning/failover behavior.

## 36. When an External API Does Not Support Fencing

For example, a payment provider only offers:

~~~text
POST /capture(paymentIntentId)
~~~

with no awareness of `fencingToken`.

An expired worker A can still call capture. You cannot guarantee the provider rejects A merely because etcd issued a higher token.

Approach:

1. Maintain an **authoritative state machine** for `paymentIntent` in your DB.
2. Issue at most one **stable idempotency key** per logical capture intent.
3. Workers A/B must compete on a **conditional claim** before dispatching the command.
4. Use an **outbox** so commands are never lost between commit and publish.
5. Reconcile with the provider when outcomes are `UNKNOWN`.
6. If stale workers must be blocked after ownership handoff, route all provider calls through a guarded gateway—while accounting for remaining TOCTOU limits with external providers.

**DB fencing does not replace payment-provider idempotency and reconciliation.** Without cross-system atomic transactions, designs must model pending/unknown states explicitly.

## 37. Fencing for Queue Workers and Heavy Computation Outputs

A heavy compute job can run for minutes:

~~~text
Job ID: embedding-index:tenant-A:v5
Worker A token 71 starts
Worker A pauses
Worker B token 72 redoes
Worker B finishes
Worker A finishes late
~~~

You do not necessarily have to abort A's computation if:

- A writes outputs to its own **immutable artifact**.
- B writes to its own separate artifact.
- Only one **publish pointer** updates via fenced compare.
- Unpublished artifacts are cleaned up afterward.

This pattern is far easier to keep safe than letting both workers mutate the same shared records **while** building the index.

If incremental writes into a shared datastore are required, every mutation or batch must carry the token/expected generation—never check authority only at job start.

## 38. Fencing and Lease Heartbeats/Renewals

Workers typically renew:

~~~text
lease TTL = 30s
renew every 10s
~~~

Renewals can fail due to:

- Flaky networks.
- Coordinator losing quorum.
- Process pauses.
- Expired credentials.
- Lease genuinely transferred to another owner.

When renewal returns **`UNKNOWN`**, the worker must not assume infinite authority. Nor should you assume stopping locally immediately **recalls requests already sent**.

A design may:

- Put the worker into **`UNSAFE_TO_PUBLISH`** whenever the lease cannot be confirmed.
- Stop initiating new side effects without proof of ownership.
- Let harmless local computation continue if safe.
- Require target-side guards at publish time.
- Re-check/refresh `leaseId` and token before critical steps.

**Client-side stopping and sink-side fencing are complementary layers.**

## 39. Is Enforcing Lease Expiry at the Sink Easy?

If a sink stores:

~~~text
activeToken = 42
expiresAt = ...
~~~

you might want:

~~~text
accept iff incomingToken == activeToken
           AND now < expiresAt
~~~

This condition is stronger than `highestSeen`, yet holds only when:

- The sink has a **well-defined time/lease arbiter**.
- Condition and mutation run **atomically** within sink scope.
- Renewals/new grants update sink state race-free.
- Clock skew, failovers, and restarts cannot distort expiry.
- No bypass write path skips the condition.

If lease state lives in etcd and payloads live in MongoDB, having the sink read etcd and then update MongoDB opens a race window. Instantaneous revocation requires a protocol or transaction boundary enforcing authority and effect together.

Never assume adding an `expiresAt` field to every record eliminates distributed timing hazards.

## 40. Token Ordering and Multiple Writes by the Same Owner

Suppose worker B with token 42 needs to:

~~~text
write chunk 1
write chunk 2
write chunk 3
publish complete
~~~

If the sink only allows tokens **strictly greater than `highestFence`**, B's chunk 2 gets rejected after chunk 1 because 42 is not greater than 42.

Two approaches:

**Approach A — Token as generation, separate operation IDs**

~~~text
generation 42
  chunk 1 operationId=op-1
  chunk 2 operationId=op-2
  chunk 3 operationId=op-3
~~~

The sink permits **tokens equal to active/highest generation** per contract, while each op is deduplicated and checked against state/version.

**Approach B — Each commit carries its own sequence**

~~~text
token=(generation=42, sequence=1)
token=(generation=42, sequence=2)
token=(generation=42, sequence=3)
~~~

The sink compares the pair lexicographically and handles out-of-order arrivals. Internal sequence issuance must be protected so two threads never claim the same sequence for different effects.

**Do not let "increasing tokens" imply every command from the same owner must re-acquire a new lock**, unless the problem specifically requires that.

## 41. When Two Requests With the Same Token Arrive Out of Order

Worker B token 42:

~~~text
Request 1: set state=PROCESSING
Request 2: set state=COMPLETED
~~~

Due to the network:

~~~text
Request 2 arrives first -> COMPLETED
Request 1 arrives later -> PROCESSING
~~~

If the sink checks only **`token >= highestFence`**, both carry token 42 and both succeed: state regresses.

Therefore within the same generation also add:

- **Record versions / sequence numbers**.
- **State machine transition predicates**.
- **Operation IDs and causal order**.
- Or an ordered transaction/queue.

**Fencing separates owner generations; it does not automatically order operations within a single generation.**

## 42. Global Tokens vs. Per-Resource Tokens

A global allocator:

~~~text
fence:global -> 1000001, 1000002, ...
~~~

simplifies comparisons, yet can become a **hot key / coordination bottleneck** and impose stronger ordering than needed.

A per-resource allocator:

~~~text
fence:report-77 -> 41,42,...
fence:report-78 -> 8,9,...
~~~

reduces contention when resources are independent.

However:

- If one worker touches **multiple resources**, each resource may have a different generation.
- Multi-resource tasks need dedicated transactions/coordination to protect cross-resource invariants.
- Resource IDs must be canonicalized and unambiguous per tenant.
- Moving a resource to another namespace requires preserving its high-water mark.

**Granting strict ordering only over the scope that genuinely needs protection** lowers overhead.

## 43. Using (Term, Sequence) as an Ordered Token

In some leader-and-log systems, generations can be represented as:

~~~text
token = (term, sequence)
~~~

Lexicographical comparison:

~~~text
(term=8, seq=100) < (term=9, seq=1)
~~~

because term 9 is newer than term 8 per protocol.

Required conditions:

- **Terms increase monotonically and never reset** across failovers/restores in the protected scope.
- Sequences are scoped to terms and never duplicated across conflicting operations.
- Token pairs are issued by the authority, never invented by clients.
- Sinks store and compare both term and sequence—never drop the term.
- Never mix terms/indices from independent clusters lacking shared ordering.

If you only use a **per-leader local sequence** without the term, a new leader restarting from 1 gets rejected as stale by the sink.

## 44. Rejecting Stale Writes Differs from Controlling All Data Races

Consider these failures:

| Failure | Is fencing alone enough? | Combined mechanisms needed |
|---|---|---|
| A token 41 writes after sink saw B token 42 | **Yes**, if guard is atomic and unbypassable | `highestFence` comparison |
| A token 41 writes after B granted 42, sink unaware | **Uncertain** with pure `highestSeen` | Active owner/epoch validation or protocol |
| B token 42 retries `INCR` for same op | **No** | Idempotency / event markers |
| B token 42 sends `COMPLETE` then `PROCESSING` out of order | **No** | Version / state transitions |
| Cross-key invariant across two keys | **No** | Transactions / coordination |
| Forged token 999 sent by attacker | **No** | Authentication / authorization |
| Sink restores high-watermark from old backup | **No** if fence regresses | Restore / epoch protocol |
| Old worker calls external API ignoring tokens | **No** | Sink/gateway guards, idempotent workflows |
| Sink accepts new token, effect not durable | Depends on durability | Replication / commit / restore guarantees |

Sound designs typically combine **fencing + conditional mutations + idempotency + durability**, tailored to business invariants.

## 45. Interpreting `STALE_FENCE` Errors at the API Layer

An API may distinguish:

~~~text
SUCCESS
STALE_FENCE
NOT_OWNER
LEASE_EXPIRED
CONDITION_FAILED
DUPLICATE_OPERATION
UNKNOWN_TIMEOUT
RESOURCE_UNAVAILABLE
~~~

These codes may not exist verbatim in drivers; applications map them from engine errors.

**`STALE_FENCE`** means the incoming generation is lower than the generation recognized by the resource; the worker should:

1. Stop all further publish attempts with the old token.
2. Never increment its token locally to a higher number.
3. Never retry infinitely with the same token.
4. Transition job state to **`SUPERSEDED`** or equivalent.
5. Retain audit logs for investigation if needed.

**`UNKNOWN_TIMEOUT`** is different: the effect may already have committed, so verify via `operationId`/result pointer before retrying.

## 46. Do Not Release a New Lock When Cleaning Up an Old One

Worker A (token 41) lost authority, yet its `finally` block still executes:

~~~text
finally:
    release("report:daily")
~~~

If release deletes the key by name alone, A deletes B's lock. Safe release requires:

~~~text
release iff:
  storedOwner == workerA
  AND storedLeaseId == lease41
  AND storedGeneration == 41
~~~

executed atomically per lock-store semantics.

Artifact cleanup:

~~~text
A is allowed to delete "run-41.json" owned by A if unpublished.
A must not delete "currentObject" or B's "run-42.json".
~~~

**Per-attempt private temporary paths** make cleanup safe; never let an old token clean up shared resources of a newer generation.

## 47. Testing With Operation Histories

A fencing test must create a **genuine stale owner**, not merely two sequential acquires:

~~~text
1. A acquires -> token 41.
2. A prepares payload yet is blocked before write.
3. Wait for A's lease to expire per test harness.
4. B acquires -> token 42.
5. B writes to sink -> SUCCESS.
6. Unblock A; A writes token 41.
7. Expected: A is rejected; sink keeps B's result.
~~~

Log structured records:

~~~json
{
  "resourceId": "daily:2026-11-14",
  "operationId": "op-A-41",
  "workerId": "worker-A",
  "leaseId": "lease-41",
  "fencingToken": 41,
  "sinkHighestBefore": 42,
  "outcome": "STALE_FENCE",
  "sinkHighestAfter": 42
}
~~~

This is an illustrative test; real tests must capture invocation/response timestamps, acquire/commit times, and exact error classes.

## 48. Critical Test: A Writes Before B Registers the New Generation at the Sink

Do not test only the easy case:

~~~text
B token 42 writes successfully.
A token 41 writes later -> rejected.
~~~

Also test:

~~~text
A lease 41 expired.
B acquires 42 at lock authority.
B has not sent write yet.
A sends write with 41.
~~~

If the sink only holds **`highestSeen=40`**, A can be accepted. This is not necessarily a bug in a "block generations lower than already seen" policy, yet it violates a stricter requirement that "all operations from an expired owner must fail immediately."

Teams must decide:

- Is the true requirement **never overwrite a new owner's result**?
- Or **reject every operation after lease expiry**?
- How does the sink learn the active epoch?
- How tightly are registering the new generation and applying effects made atomic?

Document the answers in the API contract before labeling a solution "fencing-safe."

## 49. Fault Injection With GC Pauses and Network Partitions

Failure histories to test:

| Scenario | Risk | Evidence to verify |
|---|---|---|
| A pauses past TTL, B publishes | A overwrites B | A's old token rejected by sink |
| A's request delayed in network | Effect lands after new grant | Guard enforced at commit |
| A renewal times out | A assumes lease still active | Worker stops publishing / re-verifies |
| B acquire times out after commit | B re-acquires, minting extra tokens | Authority knows true owner/token |
| Sink crashes then recovers | `highestFence` resets | Fence metadata never regresses |
| Allocator failover | Duplicate tokens issued | Monotonic/durable generation |
| A releases after B acquires | A deletes B's lock | Owner+lease compare |
| Retries with same token | Double increment/payment | Operation deduplication |
| Two writes with same token reorder | State regression | Sequence/version/state machine |
| Forged huge token | Fence poisoning | Authz and token validation |
| External sink ignores tokens | Old worker still causes effects | Guard at sink/gateway |
| Multi-region replication lag | Old region ACKs stale owner | Per-region consistency/epoch |

Run fault injection only in authorized environments; never arbitrarily partition or kill production nodes.

## 50. Observability for Fencing

Track:

| Metric/log | Purpose |
|---|---|
| Current owner/generation per resource | Know authoritative generation |
| Lease renewal failures | Detect workers losing authority |
| Acquire contention/timeouts | Spot hot locks or authority issues |
| Stale fence rejection count | Count operations from expired owners |
| Highest fence update latency | Detect slow generation registration at sinks |
| Unknown outcome count | Track commits with lost responses |
| Duplicate operation suppressed | Distinguish deduplication from fencing |
| Owner transitions/term changes | Trace failovers |
| Fence rollback alarms | Detect restores to lower tokens |
| Protected write p95/p99 | Measure cost of guards/CAS/quorums |
| Invariant violations | Verify final business outcomes |

Never put high-cardinality `resourceId` or `tenantId` values into every metric label. Traces/audits can retain IDs with appropriate access controls and retention.

A useful log line includes:

~~~text
resourceId, tenantScope, operationId,
workerId, leaseId, fencingToken,
storedFenceBefore, storedFenceAfter,
predicateResult, commitResult, traceId
~~~

During an incident, these fields answer **where the old worker's request was blocked**, rather than merely showing "lock expired."

## 51. Decision Flow by Resource Type

~~~mermaid
flowchart TD
    A["Multiple workers competing for same resource?"] --> B{"Where does the effect live?"}
    B -->|"One record/transaction supporting CAS"| C["Conditional write and generation guard with effect"]
    B -->|"External sink with conditional write"| D["Use native compare/version and scope token"]
    B -->|"External sink without fencing"| E["Immutable outputs + fenced pointer / gateway + reconciliation"]
    C --> F["Identify token-issuing authority"]
    D --> F
    E --> F
    F --> G["Define lease semantics, monotonicity, and durability"]
    G --> H["Define equal-token, operationId, business state"]
    H --> I["Design UNKNOWN retries / release / cleanup"]
    I --> J["Test pauses, failovers, restores, late requests, forged tokens"]
    J --> K["Metrics and runbook"]
~~~

Steps to apply:

1. **Identify the protected resource:** key, report pointer, stock reservation, invoice, upload, leader job.
2. **State the invariant:** stale owner outputs must not overwrite newer owners—or stronger: no writes after lease expiry.
3. **Choose the authority** issuing permissions and generations within the same resource scope.
4. **Prove tokens never regress** across acquires, failovers, and restores.
5. **Define target-side guards:** `highestSeen`, `activeEpoch`, CAS, versions, and business predicates.
6. **Make guard + effect atomic** or enforce an equivalent safe protocol.
7. **Deduplicate retries of the same operation** via stable operation IDs.
8. **Specify behavior when acquire/renew/write returns `UNKNOWN`.**
9. **Prevent stale release/cleanup** from interfering with new owners' resources.
10. **Test failure histories**, especially GC pauses and in-flight writes.
11. **Monitor and reconcile** resource generations, stale rejections, and business invariants.
12. **Plan recovery** if a coordinator or sink is restored from older state.

## 52. Common Misconceptions

| Misconception | Why it is wrong | Correct understanding |
|---|---|---|
| "Once lock TTL expires, A cannot run anymore." | Process can pause and resume | Sink must protect itself |
| "Checking lease before write is enough." | TOCTOU between check and effect | Atomic guard at sink |
| "A lock UUID is a fencing token." | UUIDs lack generation ordering | Need a comparable token |
| "Client timestamps are increasing tokens." | Clock skew and rollbacks | Authority issues ordering |
| "Any larger token proves authority." | Tokens can be forged | Authz and proof of grant |
| "Having `highestSeen` gives instant knowledge of new leases." | Sink only knows generations it saw | Active epoch/protocol if needed |
| "Redis `INCR` always survives every failover." | Replication/persistence ≠ consensus | Verify real guarantees |
| "`SET NX PX` fences automatically." | TTL locks do not check protected sinks | Guard at sink |
| "Redlock random values are monotonic tokens." | Owner identifiers lack order | Design separate generations |
| "Any etcd revision is lock authority." | May be an unrelated revision | Use revisions per protocol |
| "Receiving a ZooKeeper sequence means owning the lock." | Contender must still wait its turn | Grant only upon acquiring |
| "Kubernetes `resourceVersion` is a global numeric fence." | Opaque API concurrency token | Honor scope and guarantees |
| "Fencing replaces idempotency." | Same owner can retry double effects | Operation IDs / deduplication |
| "Equal tokens make all writes safe." | Same generation can arrive out of order | State / versions / sequences |
| "A fenced DB update blocks external side effects." | External systems do not check tokens | Guard each sink or workflow |
| "Putting tokens in object metadata suffices." | Storage may ignore metadata | Native preconditions / fenced pointers |
| "Resetting a counter to 0 only hurts performance." | New tokens fall below old high-watermarks | Restore / epoch protocol |
| "One global counter is always better." | Hot allocator and cross-scope contention | Per-resource where appropriate |
| "Once failover finishes, no old requests remain." | Requests can still be in flight | Sinks reject stale generations |
| "Fix contention by setting a huge lease TTL." | Stale owners can still happen | TTL tuning + fencing |
| "On `STALE_FENCE`, retry with token + 1." | Clients have no right to mint tokens | Re-acquire via authority |
| "One passing test proves all failures safe." | Other failure interleavings exist | Fault histories and specs |

## 53. Practice Exercises

### Exercise 1 — GC-Pause History

A acquires a lock at `t=0` with a 30-second TTL. A pauses from `t=5` to `t=45`. B acquires at `t=31` and writes at `t=35`. Describe how A overwrites B without fencing, even though both acquisitions obeyed TTL rules.

### Exercise 2 — HighestSeen Fencing

Sink `highestFence=41`. B writes with token 42, then A sends token 41. Write the predicate blocking A and explain why checking the token must be atomic with the mutation.

### Exercise 3 — Limit When the Sink Has Not Seen the New Token

Sink `highestFence=40`. A's lease 41 expired, and B was granted 42 yet has sent nothing to the sink. A sends token 41. If the sink only checks `token >= highestFence`, what happens? Propose a stronger protocol if every expired actor must be rejected immediately.

### Exercise 4 — TOCTOU

Worker A calls `checkLease()` and gets valid, then pauses 40 seconds before PUTting an object. B already acquired and wrote. Prove `checkLease` is insufficient and specify where the guard must execute.

### Exercise 5 — UUID vs. Increasing Token

Two acquisitions return different UUID lease IDs. Why can the sink not compare UUIDs to identify the newer generation? Design `ownerId`, `leaseId`, and `fencingToken` as three distinct fields.

### Exercise 6 — Skewed Clocks

Worker A receives authority earlier yet its clock runs 500 ms fast; B receives authority later yet its clock runs 300 ms slow. Construct a history showing `currentTimeMillis` is not a valid fencing allocator.

### Exercise 7 — Per-Resource Tokens

Report A has generation 42; report B has generation 9. Why should 42 never be compared against 9 across two namespaces? Design a key incorporating `tenantId` and `resourceId`.

### Exercise 8 — MongoDB

Create a report-pointer document with `highestFence=42`. Write an `updateOne` carrying token 41 with a filter rejecting stale operations. List what must be verified regarding atomicity, missing fields, `matchedCount`, and majority write concern.

### Exercise 9 — MongoDB Token Issuance

Design a `resourceLeases` record containing `generation`, `owner`, `leaseId`, and `expiresAt`. Describe atomic conditional acquisition and handling two workers acquiring concurrently. Explain the limits of `expiresAt` derived from client clocks.

### Exercise 10 — DynamoDB UpdateItem

Write a `ConditionExpression` using `highestFence` and an `UpdateExpression` storing the new object pointer. Why must you guard against Delete/recreate resets and prevent arbitrary clients from sending huge tokens?

### Exercise 11 — DynamoDB and Two Items

The lease item sits at `PK=LEASE#R` and protected state at `PK=RESOURCE#R`. A worker reads the lease and then writes the resource. Point out the TOCTOU flaw and propose `TransactWriteItems`, a unified data model, or an alternative protocol.

### Exercise 12 — Cassandra LWT

Write `UPDATE ... IF highest_fence=42` on a row and advance it to 43. Explain why an unconditional regular `UPDATE` can break fencing when an old writer sends a conflicting timestamp.

### Exercise 13 — Redis SET NX PX

A holds lock `lease-A`, whose TTL expires; B holds `lease-B`. A calls `DEL` by key name. Describe the bug and write a Lua compare-owner-before-delete script. Why does a correct release script still fail to fence external resources?

### Exercise 14 — Redis INCR and Failover

Suppose a Redis allocator issues 42, yet the primary dies before replicas persist the update. After failover, generations can go backward. Explain the impact and what the allocator needs for durable monotonicity.

### Exercise 15 — etcd

Design a lock candidate under an etcd lease using the appropriate creation revision/generation as a fencing token. Explain why you must distinguish receiving a revision from actually winning the lock.

### Exercise 16 — ZooKeeper

Two ephemeral sequential nodes hold sequences 41 and 42. A holds the lock with 41, loses its session, and B wins 42. What must the sink persist to block A after B? What happens if the parent znode is deleted and recreated?

### Exercise 17 — Kafka Workers

A held a partition, paused, and rebalanced to B. Distinguish broker consumer generation, message offset, and external DB fences; write a contract preventing stale writes and duplicate events.

### Exercise 18 — Kubernetes Lease

Two controllers use a `Lease` object for leader election. Why should `resourceVersion` not be parsed into a general fencing number? Propose conditional updates in the protected DB.

### Exercise 19 — Object Storage

Workers A and B generate reports from the same source. Design **immutable artifacts + current pointer** protected by fenced CAS, plus safe orphan-artifact cleanup.

### Exercise 20 — Payment Provider Ignoring Tokens

A payment API only accepts `capture(paymentIntentId)`. Show why holding token 42 in etcd does not block A with token 41 from calling the provider. Propose idempotency, an authoritative state machine, outbox, and `UNKNOWN` reconciliation.

### Exercise 21 — Multiple Writes Within One Generation

B with token 42 sends `PROCESSING` and `COMPLETED`, yet `COMPLETED` arrives before `PROCESSING`. Why does `token >= highestFence` fail to block state regression? Design version/state transitions.

### Exercise 22 — Retries With the Same Token

B with token 42 sends `INCR +1`; the server commits yet the response times out. B retries with the same token. Does fencing prevent double-incrementing? Design an atomic `operationId`/marker solution.

### Exercise 23 — Security

An unknown request sends token 999999 to a sink at `highestFence=42`. Design authentication, resource scoping, proof of grant, and defenses against fence poisoning.

### Exercise 24 — Restore

The allocator is restored to generation 900 while the sink holds `highestFence=1000`. Explain why the sink must never be downgraded to 900, and propose recovery using a new authoritative allocator epoch.

### Exercise 25 — Multi-Resource Workflow

A worker with token 42 must update object storage, MongoDB, and publish an event. Mark the **commit point**, where guards are needed, where idempotency is needed, and which effects may need reconciliation.

### Exercise 26 — Metrics and Fault Injection

Design a test suite injecting GC pauses, network delays, owner changes, failovers, and sink restores. Define expected behavior for stale tokens, unknown outcomes, retries, releases, and observability metrics.

### Exercise 27 — API Contract Design

Write a contract for:

~~~text
POST /reports/{date}/publish
~~~

Include resource scope, token-issuing authority, lease semantics, stale-token rejection rules, equal-token rules, operation IDs, guard+effect atomicity, durability, behavior before the sink sees the new token, timeouts/retries, authentication, recovery, and observability.

### Exercise 28 — Proving Solution Boundaries

A team claims: "Because every request carries a token, no expired worker can ever write at any time." Construct a counterexample history where **B acquired a new token yet the sink is unaware**, then refine the guarantee statement accurately or propose a protocol meeting the stricter requirement.

---

**Conclusion:** Fencing tokens close a critical loophole in distributed locks: **an actor that lost authority can keep executing and issuing operations**. A trusted authority must mint **monotonically increasing authority generations**, and target resources must **verify and update the fence atomically with the effect** to reject stale generations. Never confuse **lease IDs with ordered tokens**, **tokens with idempotency**, or **client-side lease checks with target-side guards**. In particular, a policy comparing only **`highestSeen`** guards against regressions **after the sink has observed the new generation**; immediately rejecting all operations upon lease expiration requires synchronization or active-owner validation within a matching atomicity boundary. In NoSQL, MongoDB conditional updates, DynamoDB `ConditionExpression`, Cassandra LWT, and coordination services like etcd/ZooKeeper can serve as building blocks; plain Redis TTLs, random tokens, and external APIs ignoring tokens **do not provide fencing by themselves**. Safe systems combine **write authority, CAS/state transitions, idempotency, durability, and reconciliation** per resource scope—and validate them against GC pauses, failovers, and delayed requests.
