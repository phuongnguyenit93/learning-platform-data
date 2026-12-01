# Distributed Locks, Leases, and Fencing Tokens to Block Expired Writers

## 1. A Worker That Lost Its Lock Can Still Keep Writing

In distributed NoSQL systems, multiple processes can work on the same resource simultaneously: updating a report, running a migration, processing a job, writing a checkpoint, refreshing a cache, or advancing an order's state. To stop two processes from modifying the same resource concurrently, engineers typically reach for a **distributed lock**.

With a time-limited lock (a lease), execution can unfold like this:

```text
00s  Worker A acquires lock on report:daily, lease 15s.
03s  A reads data and starts computing the report.
05s  A hits a GC pause or disconnects for 25s.
15s  A's lease expires at the lock service.
16s  Worker B acquires a new lock and starts computing.
23s  B writes the new result into the NoSQL database.
30s  A resumes after the GC pause.
31s  A writes its stale result, overwriting B's data.
```

The lock service behaved completely properly by granting B the lock after A's lease expired. The problem is that **a TTL does not halt A's CPU, cancel an in-flight HTTP request, or force the target database to reject a late command**.

This is a **stale owner / stale writer** failure: an actor that lost authorization still produces side effects. The central mechanism to stop it is a **fencing token**: ownership grants are numbered with monotonically increasing generations, and the write target must reject older generations.

This lesson sits in the **Concurrent Updates** chapter of **NoSQL Database**. The goal is not merely acquiring a lock, but **protecting the correctness of writes under concurrency, pauses, failovers, network partitions, and retries**.

### Learning Objectives

After this lesson, you will be able to:

1. Distinguish local mutexes, distributed locks, leases, owner IDs, fencing tokens, CAS revisions, and idempotency keys.
2. Explain why TTL locks and heartbeats alone cannot prevent stale writers.
3. Design a monotonically increasing token issuer that never reuses tokens across failovers.
4. Enforce fencing at the target resource via atomic conditional mutations.
5. State the exact limit between **highest-seen token** and **current authorized generation**.
6. Combine fencing with revisions, operation IDs, transactions, or workflows.
7. Analyze usage patterns across Redis, etcd, ZooKeeper, MongoDB, DynamoDB, and other systems.
8. Build tests intentionally triggering GC pauses, timeouts, partitions, retries, and out-of-order writes.
9. Decide when a distributed lock is unnecessary and a conditional write alone suffices.

## 2. Concept Map

| Term | Meaning | Does Not Mean |
|---|---|---|
| **Local mutex** | Synchronizes threads inside one process/OS scope | Locking across multiple servers |
| **Distributed lock** | Authority grants permission to act on a resource | All side effects become transactional |
| **Lease** | Time-bounded ownership requiring renewal or expiry | The old worker is forcibly killed |
| **Owner ID** | Identifier for a specific acquisition or process | A generation-ordered value |
| **TTL** | Lease time limit tracked by the authority | A reliable global timestamp for fencing |
| **Fencing token** | Generation incremented when rights are reissued | A secret key or authentication token |
| **CAS** | Atomic state check and update | Two separate GET and PUT calls |
| **Revision** | Record version incremented after mutations | Lock acquisition generation |
| **Idempotency key** | Identifies the same business intent across retries | Proof of an active lease |
| **Heartbeat** | Attempt to renew a lease before expiration | Proof that all in-flight requests remain safe |
| **Resource-side guard** | Target logic rejecting writes from wrong generations | Merely logging the token |

Example metadata on a document:

```json
{
  "_id": "report:daily",
  "currentFence": 42,
  "revision": 107,
  "operationId": "BUILD-20261114",
  "resultRef": "reports/daily/epoch-42.json"
}
```

- `currentFence = 42`: generation currently permitted to modify the resource.
- `revision = 107`: document version used to prevent lost updates.
- `operationId`: logical operation ID blocking duplicate retries.
- `resultRef`: result location, which can be immutable per generation.

One holder may write multiple times within **the same fence 42**, changing `revision` each time. Never collapse these three distinct version concepts into a single field if their increment rules differ.

## 3. Timeline of a Stale Writer Failure

### 3.1. Lock Service Is Right, Data Ends Up Wrong

```mermaid
sequenceDiagram
    participant A as Worker A
    participant L as Lock authority
    participant B as Worker B
    participant D as NoSQL Database
    A->>L: acquire(report)
    L-->>A: owner=A, TTL=15s
    A->>A: Compute result A
    Note over A: Long GC pause
    L-->>L: Lease A expires
    B->>L: acquire(report)
    L-->>B: owner=B
    B->>D: PUT report = B
    D-->>B: OK
    Note over A: Worker A resumes
    A->>D: PUT report = A
    D-->>A: OK if unguarded
```

Storage sees two ordinary write requests and applies them in arrival order. A does not know ownership transferred; even if it did, a write dispatched before expiration could sit queued on the network and arrive late.

### 3.2. Reasons A Does Not Stop on Its Own

- JVM stop-the-world GC or runtime pause.
- Thread preempted by the OS scheduler.
- Network partition isolating A from the lock service only.
- Hung DNS resolution, TLS handshake, or RPC.
- Driver-level retries or timeouts.
- VM freeze/resume.
- Worker skipping lease checks between steps.
- Write dispatched before lease loss, delivered late by the network.
- Coordination session expired before the error event reached the client.

**Conclusion:** lease expiration is an event at the authority, not an action that cancels computations or in-flight messages on every node.

## 4. Locks, Leases, and Fencing Solve Different Goals

### 4.1. Distributed Lock: Coordinating Who Starts

An authority may offer:

```text
acquire(resource, ownerId)
release(resource, ownerId)
```

Under normal conditions, one owner gets permission while others wait. Locks reduce duplicate work and contention, yet control holds only within the protocol's scope.

### 4.2. Lease: Recovering When an Owner Dies

Leases add:

```text
acquire(resource, ownerId, ttl)
renew(resource, ownerId, ttl)
release(resource, ownerId)
```

If A crashes, lease expiration lets B take over. This provides **liveness**. Yet automatic expiration introduces the window where two actors are **concurrently executing code** before A notices it lost ownership.

### 4.3. Fencing: Protecting Writes at the Destination

The authority issues:

```text
A -> token=41
B -> token=42 (after A loses rights)
```

The database tracks the accepted token watermark:

```text
highestAcceptedFence=41

B sends update(token=42)
-> store advances highestAcceptedFence=42, accepts B's write

A sends update(token=41)
-> 41 < 42, REJECT STALE_FENCE
```

Protection holds only when **token verification and the mutation execute atomically where the side effect happens**, or via an equivalent trustworthy protocol.

### 4.4. Three Properties Must Be Specified Separately

- **Authority mutual exclusion:** whom the authority recognizes as owner.
- **Lease lifecycle:** when rights expire, renew, or transfer.
- **Resource write safety:** which mutations are accepted, from which generation, and when.

A system can satisfy the first property while failing the third if the destination DB ignores fencing tokens.

## 5. What Guarantees Must a Fencing Token Have?

A token used to compare generations should be:

1. **Ordered:** newer tokens are strictly greater than older ones within the same resource/lock scope.
2. **Strictly increasing per new grant:** never reuse generations.
3. **Issued by a sufficiently consistent authority:** two processes never increment independently from stale copies.
4. **Non-regressing across failovers or restores:** token-issuing state must be protected.
5. **Clearly scoped:** lock A's tokens need not compare with lock B's.
6. **Propagated to the right resource:** writes carry the exact generation granted for that ownership.
7. **Enforced at the target:** higher tokens register per protocol; older tokens are blocked.
8. **Access-controlled for registration:** unauthorized clients cannot submit huge numbers to hijack the guard.
9. **Overflow/serialization safe:** never pass 64-bit integers through precision-losing number formats.
10. **Recoverable cleanly:** restoring an authority from backup must not reissue previously issued generations.

### 5.1. UUIDs Are Good Owner IDs, Not Fencing Orders

Two acquisitions:

```text
A: owner=550e8400-e29b-41d4-a716-446655440000
B: owner=6d0f1e44-6715-4bd2-a20b-9e4df4d86213
```

UUIDs identify who holds the lock when releasing. Yet lexicographical comparison of UUIDs does not say who got the lock later. You need an accompanying **monotonic sequence/revision/epoch**.

### 5.2. Timestamps Are Not Reliable on Their Own Either

Never rely on worker `Date.now()` as the sole ordering source:

- Clocks across nodes can skew.
- Precision limits allow two grants to share a timestamp.
- Wall clocks can jump backwards or forwards under NTP adjustments.
- A renewed TTL does not represent a new generation.
- Client clocks say nothing about authority consensus state.

A revision issued under a protocol with appropriate linearizable/serializable semantics is far more trustworthy.

### 5.3. Per-Lease Token or Per-Operation Token?

**Per-lease:** A with token 41 can write multiple times. B taking over receives 42.

**Per-operation:** every mutation gets a new sequence and the target accepts only strictly larger sequences. This satisfies both operation ordering and ownership.

If a per-lease token stays fixed, enforcing `token > lastSeenToken` on **every** write would reject the second write of the same lease. Instead use `token >= lastSeenToken` or match **equality against the registered generation**, combined with CAS revisions or per-operation ordering.

## 6. Monotonically Increasing Token Issuers

An authority can be modeled as:

```text
grantLease(resource, owner):
    verify no active owner
    currentGeneration = currentGeneration + 1
    set owner and lease deadline
    return currentGeneration
```

The entire handoff and generation increment must use primitives strong enough for your fault model. Two concurrent callers must never increment local counters independently.

### 6.1. Grant and Renew Example

```text
A acquire -> generation 104
A renew   -> still generation 104
A release -> generation 104 no longer active
B acquire -> generation 105
B crash
C acquire -> generation 106
```

Renewing the same lease typically **does not increment generation**. Re-acquiring after expiration must receive a fresh generation even if the same worker process name returns.

### 6.2. Failover Causing Token Regression

```text
Primary issues token=200 to A.
Primary crashes before replica receives counter=200.
Replica is promoted with counter=199.
Replica reissues token=200 to B.
```

Two distinct ownership sessions share the same token. This is a fencing design flaw. An atomic `INCR` on a single instance **does not automatically prevent** counter regression across asynchronous failovers.

### 6.3. Epoch and Sequence

Generations can be structured as tuples:

```text
(epoch=7, sequence=120)
(epoch=7, sequence=121)
(epoch=8, sequence=1)
```

Compare lexicographically by `epoch` first, then `sequence`. However, new epochs must be issued by a sufficiently reliable authority—workers cannot invent epochs locally and call it a global order.

### 6.4. Large Integers and JSON

A 64-bit token can exceed JavaScript `Number`'s exact integer range. When needed, APIs should serialize tokens as **decimal strings** and parse them into safe integer types. Never round generations or use floating point for CAS.

## 7. Conditional Writes at the Resource: The Real Protection Layer

Suppose a resource:

```json
{
  "_id": "report:daily",
  "highestAcceptedFence": 41,
  "revision": 10,
  "status": "READY"
}
```

Conceptual protocol:

```text
write(resource, token, expectedRevision, payload):
    ATOMICALLY:
        if token < highestAcceptedFence:
            return STALE_FENCE
        if expectedRevision != revision:
            return REVISION_CONFLICT
        highestAcceptedFence = max(highestAcceptedFence, token)
        payload = payload
        revision = revision + 1
        return SUCCESS
```

**ATOMICALLY** is the critical requirement. If executed as:

```text
GET highestAcceptedFence
IF token >= value:
    PUT payload
```

across two separate requests, a new owner can bump the fence and write data right after the GET. The late PUT still overwrites: the classic TOCTOU (*time-of-check to time-of-use*) bug.

### 7.1. CAS Revision Is Still Needed for Multiple Writes Under One Token

Worker B holding token 42 can send updates for revisions 10 and 11 that arrive reordered by the network. Checking only fence 42 lets the older update overwrite.

Add:

- `expectedRevision` matching the current revision.
- Monotonic offset/checkpoint predicates.
- Per-operation sequences when domain ordering applies.
- Idempotency keys for retrying the same task.

Fencing governs **owner generation**; revision governs **record mutation ordering**.

### 7.2. A Larger Token Does Not Prove the Caller Is Authorized

If an untrusted client can send token `1,000,000,000` and the target only checks `token > highestFence`, it can hijack the guard. Targets require authentication/authorization, or a protocol where only authority-authenticated grants may register.

### 7.3. Multi-Item Scope

If one guard item holds fence 42 while payload lives in another item, updating the guard and updating the payload separately are not automatically atomic. When business invariants couple both, use multi-item transactions within DB-supported scope, or design an authoritative conditional pointer commit.

## 8. A Crucial Limitation of Highest-Seen Fencing

Suppose:

```text
T0: A token=41 is recognized by the resource.
T1: A's lease expires.
T2: Lock authority grants B token=42.
T3: Resource still holds highestSeenFence=41.
T4: A sends write(token=41).
T5: B finally sends write(token=42).
```

If storage only enforces `token >= highestSeenFence`:

- At T4, A **can still be accepted**, because the resource hasn't seen 42 yet.
- At T5, B raises the watermark to 42.
- After T5, A's token 41 is rejected.

Thus highest-seen fencing guarantees **old generations cannot overwrite after the target has seen the new generation**. It **does not instantly revoke A's write ability at the exact moment B receives the lease** if the target hasn't heard about generation 42 yet.

### 8.1. Three Stronger Design Directions

**Direction A — Authority and data live in the same consistency domain.** Store `currentFence` on the record itself or a transactionally checked guard. Owner handoff and mutations share an atomic/linearizable DB protocol.

**Direction B — Register the generation at the target before the new worker operates.** B calls `registerFence(42)`, receives ACK, and only then commits results. Once registered, token 41 is blocked. Note there is still a **gap between authority granting 42 and target registering 42**, so do not claim A is blocked instantaneously at grant time.

**Direction C — Target verifies current owner/generation atomically with the side effect.** Querying the authority via RPC and then issuing a separate PUT still races. Use a transaction, proxy, or protocol enforcing ownership at commit time, not just a pre-check.

### 8.2. Match Guarantees to Business Needs

| Requirement | Suggested Mechanism |
|---|---|
| Prevent A from overwriting B's committed result | Target-enforced highest-seen fencing |
| Only B may write once target acknowledges 42 | Register fence then conditional write |
| Block A from writing the instant authority transfers lease | Stronger coupling between ownership and write point; highest-seen alone isn't enough |
| Never run a logical operation twice | Idempotency ledger |
| Write multiple records all-or-nothing | Properly scoped transaction or workflow |
| Never let progress regress | Monotonic checkpoint predicate alongside fence |

Document these guarantee levels explicitly in system specs.

## 9. Lease Lifecycle and State Machine

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> ACQUIRING
    ACQUIRING --> ACTIVE: grant token, TTL
    ACQUIRING --> IDLE: denied
    ACTIVE --> ACTIVE: renew success
    ACTIVE --> SUSPECT: renew failure / timeout
    ACTIVE --> RELEASING: work completed
    SUSPECT --> STOPPING: cannot prove ownership
    STOPPING --> RELEASING: cleanup safely
    RELEASING --> IDLE: conditional release / expiry
```

### 9.1. ACTIVE

The worker holds owner ID, token, lease metadata, and operation ID. For every write:

- Check local state and deadline to avoid wasted work.
- Send the token to the target.
- Use target-side guards.
- Add CAS revision/idempotency where needed.
- Avoid holding DB transactions open across long jobs whenever possible.

### 9.2. SUSPECT

When a renewal times out or returns unknown:

- Stop emitting new side effects.
- Cancel abortable computations.
- Re-verify ownership with the authority per contract if feasible.
- Never treat "haven't received a loss notification yet" as proof you still hold the lock.
- In-flight writes remain guarded by the resource.

### 9.3. Release

Release only if the lock key/record still belongs to **this exact acquisition**. A late release from A must never delete a lease newly granted to B.

### 9.4. Re-Acquire

If A lost token 41 and later reacquires ownership, A must receive a new token (e.g., 43). Never reuse token 41 just because hostname/PID stayed the same.

## 10. Redis: `SET NX PX`, Owner-Safe Renew, and Release

Redis serves as a lock store for some workloads due to speed and simplicity. Distinguish **best-effort locks** from strong guarantees for critical business invariants.

### 10.1. Acquire

```redis
SET lock:report:daily owner-a8c9 NX PX 15000
```

- `NX` sets only if the key does not exist.
- `PX 15000` sets a 15,000 ms TTL.
- Owner value should be sufficiently unique per acquisition.

The value `owner-a8c9` is illustrative. It identifies the owner for safe renew/release; **it is not a fencing sequence**.

### 10.2. Release via Lua Compare-and-Delete

```lua
-- KEYS[1]: lock key
-- ARGV[1]: owner value of current acquisition
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("DEL", KEYS[1])
end
return 0
```

Because scripts execute atomically per Redis scripting semantics, A cannot delete B's lock if B replaced the owner value.

Never issue `GET` then `DEL` in two separate requests: between them, the lock can expire and transfer to another owner.

### 10.3. Renew via Owner-Checking Lua

```lua
-- KEYS[1]: lock key
-- ARGV[1]: owner value
-- ARGV[2]: new TTL in milliseconds
if redis.call("GET", KEYS[1]) == ARGV[1] then
    return redis.call("PEXPIRE", KEYS[1], tonumber(ARGV[2]))
end
return 0
```

Returning 0 means the worker is no longer recognized by this lock. On timeout, renewal status is unknown; the client should halt dangerous writes until verified.

### 10.4. Why `INCR` Does Not Automatically Give Strong Fencing

```redis
INCR lock:fence:report:daily
```

Atomicity on a single Redis instance does not mean:

- The counter cannot regress across failover under asynchronous replication.
- The token is bound atomically to a successful lock acquisition.
- Target DBs validate the token.
- Expired leases cannot trigger side effects outside Redis.

If counter=100 was acknowledged by the primary before replicating, a promoted replica on failover can reissue 100. For hard correctness, use a generation authority with appropriate **durability and consistency**, rather than blindly trusting `INCR`.

### 10.5. Lock Failover and Redis Replication

Under some asynchronous replication modes:

```text
A acquires on primary.
Primary crashes before replica receives lock key.
Replica is promoted without the key.
B acquires.
```

B receives the lock while A still believes it holds it. This is part of the failure model to assess before using Redis locks for critical state. Waiting for replica acknowledgments lowers certain risks but does not automatically turn every deployment into a consensus lock authority.

### 10.6. Redlock

Redlock runs across multiple independent Redis instances with explicit timing assumptions and differing technical evaluations regarding timing, partitions, and safety. Never treat the algorithm's name alone as automatic proof of:

- Monotonically increasing fencing tokens.
- Target-side atomic write validation.
- Cross-DB/object-storage transactions.
- Linearizable mutual exclusion across all faults.

If you adopt it, study its specification and threat model, verify real-world assumptions, and still guard against stale writes at the destination.

## 11. etcd: Leases, Mutexes, and Revisions

etcd provides a consensus-backed KV store, transactions, leases, watchers, and concurrency primitives. A lock protocol can create a lease-bound contender key, observe ordering via revisions, and select the owner per the library contract.

Conceptual example:

```text
grant lease
create /locks/report-daily/<unique-owner> with lease
observe contender keys using ordered revisions
wait until eligible to own lock
use a monotonic revision/generation as fence
```

This is a **model**, not enough commands to hand-roll a mutex. Use the proper concurrency API and understand session states, grant ordering, cancellation, and timeouts.

### 11.1. Lease ID Differs from Fencing Token

A Lease ID manages key lifetime. Never assume lease IDs increase monotonically per lock generation.

An etcd-issued `createRevision` or sequence can serve as a fence **if the lock protocol genuinely binds that revision to grant order** and the target validates it properly. Never pick an arbitrary revision and declare it an ownership epoch.

### 11.2. Session Expiration

Client A can disconnect, its lease expires, its key is deleted, and B takes over. Yet A can still send writes to MongoDB, S3, or other services. etcd cannot block writes outside its KV namespace unless targets enforce fencing.

### 11.3. Checking the Lock Then Writing Still Races

```text
if etcd says A still holds lock:
    db.update(...)
```

Between querying etcd and executing the DB command, ownership can transfer. Use target-side guards or a protocol coupling ownership atomically with the mutation.

## 12. ZooKeeper: Ephemeral Sequential Znodes and Generations

ZooKeeper commonly uses **ephemeral sequential znodes** in distributed lock recipes.

```text
/locks/report-daily/lock-0000000101
/locks/report-daily/lock-0000000102
/locks/report-daily/lock-0000000103
```

Clients create ephemeral sequential nodes, determine queue position, and typically watch their predecessor to avoid herd effects. Session expiration removes the ephemeral znode, letting the next contender proceed.

### 12.1. Using the Sequence as a Fence

A znode's sequence number can serve as generation order if:

- Issued under the same lock domain and proper acquisition protocol.
- Never reused across namespace/cluster restores.
- Verified by the target on every mutation.
- Valid holder rules are clearly specified.

Never recreate the path and issue low sequence numbers while targets still retain higher historical tokens.

### 12.2. Missing Watcher Events Does Not Mean You Still Hold the Lock

If A hasn't received a watcher event yet, never assume its lease is valid. The session could expire while A is paused; the event processes only when the client resumes. Target fencing catches late mutations.

## 13. MongoDB: Fence and Revision on the Same Document

When data can be guarded directly on the document, MongoDB provides suitable atomic conditional updates.

### 13.1. Resource

```javascript
db.resources.insertOne({
  _id: "report:daily",
  currentFence: NumberLong("41"),
  revision: NumberLong("10"),
  state: "READY",
  resultRef: "object://report/v10"
});
```

### 13.2. Registering a New Generation

Assuming token 42 was issued by a **trusted authority** and only authorized services may register:

```javascript
const newFence = NumberLong("42");

const registration = db.resources.updateOne(
  {
    _id: "report:daily",
    currentFence: { $lt: newFence }
  },
  {
    $set: { currentFence: newFence }
  }
);

if (registration.matchedCount !== 1) {
  // Record missing or already has generation >= 42.
  // Re-read with appropriate consistency to classify.
}
```

Never use `matchedCount=0` as an excuse to "reset fence to 0."

### 13.3. Writing Only When Both Fence and Revision Match

```javascript
const token = NumberLong("42");
const expectedRevision = NumberLong("10");

const result = db.resources.updateOne(
  {
    _id: "report:daily",
    currentFence: token,
    revision: expectedRevision
  },
  {
    $set: {
      state: "COMPLETE",
      resultRef: "object://report/v11"
    },
    $inc: {
      revision: NumberLong("1")
    }
  }
);

if (result.matchedCount !== 1) {
  // Could be STALE_FENCE, REVISION_CONFLICT, or missing record.
  // Never retry with an unconditional PUT.
}
```

Filter and mutation on the same document enforce the condition **at write time**. If stale holder A with token 41 sends a command after the resource advanced to `currentFence=42`, the update fails to match.

### 13.4. Guard in One Document, Payload in Another

If a service runs:

```text
1. Update guard.currentFence
2. Update report.resultRef (unconditionally)
```

the two operations **are not automatically atomic**. Step 2 can still receive stale writes, or the service can crash between steps. For cross-document invariants, use properly scoped multi-document transactions or a consistent **guard/pointer commit** model.

### 13.5. Highest-Seen vs. Current Authorized

Another option:

```javascript
db.resources.updateOne(
  {
    _id: "report:daily",
    highestSeenFence: { $lte: token }
  },
  {
    $set: {
      highestSeenFence: token,
      resultRef: nextResult
    }
  }
);
```

This blocks lower tokens once a higher token has been **seen by the resource**, yet leaves a window between B's grant and B's first write. When A must be blocked immediately upon grant, use a stronger protocol.

## 14. DynamoDB: Conditional Mutations and Guard Items

DynamoDB supports conditional item writes and transaction APIs within service limits/scope.

### 14.1. Item Carrying Generation

```json
{
  "PK": "RESOURCE#R1",
  "SK": "STATE",
  "currentFence": 42,
  "revision": 100,
  "status": "READY"
}
```

Worker with `token=42` updating:

```json
{
  "TableName": "Resources",
  "Key": {
    "PK": { "S": "RESOURCE#R1" },
    "SK": { "S": "STATE" }
  },
  "UpdateExpression": "SET #s = :next, revision = revision + :one",
  "ConditionExpression": "currentFence = :fence AND revision = :rev",
  "ExpressionAttributeNames": {
    "#s": "status"
  },
  "ExpressionAttributeValues": {
    ":next": { "S": "COMPLETE" },
    ":fence": { "N": "42" },
    ":rev": { "N": "100" },
    ":one": { "N": "1" }
  }
}
```

An old holder with token 41 fails the condition once the target registered 42. Same token 42 with stale revision 99 also fails.

### 14.2. Registering the Fence

```json
{
  "TableName": "Resources",
  "Key": {
    "PK": { "S": "RESOURCE#R1" },
    "SK": { "S": "STATE" }
  },
  "UpdateExpression": "SET currentFence = :new",
  "ConditionExpression": "currentFence < :new",
  "ExpressionAttributeValues": {
    ":new": { "N": "43" }
  }
}
```

This assumes `currentFence` already exists on the item. Bootstrapping needs dedicated logic and must avoid resetting generation on missing/null data.

### 14.3. When Transactions Touch Multiple Items

If guard and data span multiple related items, use `TransactWriteItems` with conditions on appropriate actions. Never place two separate actions targeting **the same item** when disallowed by transaction APIs; attach `ConditionExpression` directly to the update action.

Never assume a conditional write on a guard atomically updates other unrelated tables.

### 14.4. Multi-Region

If two regions accept concurrent updates to the same logical resource and replication resolves conflicts asynchronously, a condition checked in region A **does not establish a global total order**. For hard invariants, evaluate single-region ownership, consensus authorities, ownership partitioning, or conditional quota/escrow designs.

## 15. Java Demo: Simulating Resource-Side Fencing

The Java snippet below illustrates **target-side logic** using `synchronized` inside **one JVM**. It does not implement a distributed lock or protect multiple processes; production must replace it with atomic/transactional mutations at an authoritative DB or service.

```java
import java.util.Objects;

public final class FencedResource {
    private long fence = 0L;
    private long revision = 0L;
    private String value = "";

    public synchronized void registerFence(long nextFence) {
        if (nextFence <= fence) {
            throw new IllegalStateException("FENCE_NOT_ADVANCING");
        }
        fence = nextFence;
    }

    public synchronized long write(
            long workerFence,
            long expectedRevision,
            String nextValue) {
        Objects.requireNonNull(nextValue);

        if (workerFence != fence) {
            throw new IllegalStateException("STALE_FENCE");
        }
        if (expectedRevision != revision) {
            throw new IllegalStateException("REVISION_CONFLICT");
        }

        value = nextValue;
        return ++revision;
    }

    public synchronized Snapshot read() {
        return new Snapshot(fence, revision, value);
    }

    public record Snapshot(long fence, long revision, String value) {}

    public static void main(String[] args) {
        var resource = new FencedResource();

        resource.registerFence(41);       // A is granted ownership.
        var staleSnapshot = resource.read();

        resource.registerFence(42);       // B takes over.
        resource.write(42, 0, "Result from B");

        try {
            resource.write(
                41,
                staleSnapshot.revision(),
                "Late result from A"
            );
            throw new AssertionError("Stale write accepted");
        } catch (IllegalStateException expected) {
            System.out.println(expected.getMessage());
        }

        System.out.println(resource.read().value());
        // Result remains "Result from B".
    }
}
```

What the demo clarifies:

- The target must know `currentFence`.
- Once the target accepted 42, write 41 is rejected.
- Revision is checked within the same mutation.
- Writes from distinct nodes must pass through **a real consistency domain**; `synchronized` only demonstrates the principle in-process.

Production requires key issuance, authentication/authorization, auditing, idempotency, error handling, and durability.

## 16. Fencing Does Not Replace Operation Ordering Within the Same Generation

Suppose B holds token 42 and writes checkpoints:

```text
B emits checkpoint=100
B emits checkpoint=120
Network delivers 120 before 100.
```

If the target only checks `token >= highestFence`, both pass, and checkpoint **regresses from 120 back to 100**.

Add:

```text
IF token == currentFence AND nextCheckpoint > currentCheckpoint:
    checkpoint = nextCheckpoint
```

For data without natural numeric ordering, use CAS `expectedRevision` or operation sequences. In multi-partition event logs, offsets compare only per partition, not globally.

### 16.1. How Does Compare-and-Set Differ from Fencing?

CAS checks **data version**; fencing checks **owner generation**. Both combine cleanly:

```text
IF workerFence == currentFence
   AND expectedRevision == currentRevision
THEN update payload, revision++
```

A record can be updated repeatedly by the worker within the same generation while fence stays constant.

### 16.2. Can the Fence Counter Be Eventually Replicated?

If replicas A and B update a resource's guard/high-water independently and reconcile later, stale writes can slip into both before convergence. When invariants demand strong correctness, **target-side guards require appropriate consistency**, not just numbers in an eventual projection.

## 17. Object Storage and Files: Use Immutable Artifacts + Pointer

Not every object store or REST API lets you compare a `fenceToken` against stored state inside an atomic update.

### 17.1. Unconditional PUT Has Zero Fencing Effect

```text
PUT /reports/daily/latest.json (token=42, value=B)
PUT /reports/daily/latest.json (token=41, value=A)
```

If the API blindly overwrites bytes, putting a token in metadata **does not stop A from winning**. You need conditional PUT/ETag/If-Match where supported, a trusted proxy service, or a different data model.

### 17.2. Making Results Immutable

Instead of overwriting a shared key:

```text
reports/daily/generation-41.json
reports/daily/generation-42.json
```

Each worker writes only its own artifact. An authoritative item stores:

```json
{
  "reportId": "daily",
  "currentFence": 42,
  "currentObjectKey": "reports/daily/generation-42.json",
  "revision": 12
}
```

Workers commit via CAS on the pointer. If A arrives late, it may write an obsolete-generation object, yet it cannot flip the active pointer back to 41.

Handle:

- Orphan artifacts never selected.
- TTL and retention of old outputs.
- Authentication/authorization when updating the pointer.
- Consistency between object existence and pointer target.
- Recovery if writing the object succeeds but pointer commit fails.
- Never use "latest object by timestamp" naming instead of a CAS-guarded pointer.

### 17.3. When the Target Lacks Conditional Writes

If the target cannot check generations, consider:

- A proxy service responsible for serializing writes and validating guards.
- Immutable artifact writes + CAS pointer.
- Replacing the source with an authoritative state machine.
- Tolerating idempotent/recomputable outputs if business rules allow.
- Compensating workflows if side effects cannot be atomically revoked.

You cannot bolt fencing onto a blind-write API merely by stuffing a token field into the payload.

## 18. Locks Do Not Turn Multi-Record Workflows Into Transactions

A worker holds a lock and runs:

```text
1. Deduct inventory.
2. Create order.
3. Publish event.
4. Charge payment.
```

If step 2 fails, the lock does not roll back step 1. If payment succeeds and the ACK drops, the lock does not refund money. If the event publishes and the worker dies, consumers may already apply side effects.

Mechanisms to consider:

- **Multi-item/document transactions** within NoSQL DB scope.
- **Conditional writes** for single-record invariants.
- **Reservations/escrow** for workflow capacity holds.
- **Transactional outbox** to write records and events in one transaction.
- **Sagas/compensation** across services.
- **Idempotency keys** per logical operation.
- **Reconciliation** for interrupted workflows.

### 18.1. Skip Locks When an Atomic Claim Suffices

A job record:

```json
{
  "_id": "job:J42",
  "status": "PENDING",
  "revision": 7
}
```

If the DB supports:

```text
UPDATE job:J42
IF status = PENDING AND revision = 7
SET status = RUNNING, revision = 8
```

then only one worker can claim it per contract—no need to layer a Redis lock on top. For long jobs where workers might crash, embed lease/generation inside **the job state itself** with conditional updates.

### 18.2. When Distributed Locks Are Useful

- Avoiding redundant CPU-heavy migrations or index rebuilds.
- Leader election for schedulers.
- Coordinating access to non-DB resources.
- Long checkpointed tasks.
- Reducing write contention upfront while targets still enforce guards.

This is a coordination role, **not proof that all side effects are safe**.

## 19. Idempotency Protects Retries, Fencing Protects Generations

Suppose worker B with token 42 writes successfully, misses the ACK, and retries:

```text
B token=42, operationId=REBUILD-20261114
B sends write.
Storage commits.
ACK lost.
B resends the same write.
```

Fencing allows both writes since both carry token 42, causing duplicate side effects. You need an **operation ID**:

```text
IF operationId already completed:
    return recorded result
ELSE IF token is authorized AND revision matches:
    apply change
    persist operation result
COMMIT
```

If the operation ledger and payload live in stores without a shared transaction, handle via a reconcilable workflow rather than pretending separate check-then-write is idempotent.

### 19.1. Tokens Do Not Protect Business Payloads

Request ID R42 is used for:

```json
{
  "sku": "BK-01",
  "quantity": 1
}
```

Retrying with the same R42 but `quantity=10` must be rejected as a conflict or invalid retry—never return the old result as if both intents matched. Store a request hash/owner in the ledger.

### 19.2. Unknown Commits

Three outcomes:

| Outcome | Handling |
|---|---|
| Commit confirmed | Return result and retain operation ID |
| Condition failed / stale fence | Do not force write; classify and stop/re-read |
| Timeout, commit unknown | Look up operation ledger with sufficient read consistency; avoid blind retries |

A read from an eventual replica missing the ledger **does not prove the operation failed to commit**.

## 20. Timeouts and Lease Renewals

### 20.1. Never Rely Solely on Local Clocks

TTLs belong to the authority. Clients can use monotonic local clocks to stop early conservatively, yet clock skew, scheduling pauses, and network delays mean locally computed `expiresAt` values are never global proof.

### 20.2. Heartbeats Do Not Create Safety Guarantees

Example:

```text
Lease TTL = 30s
Worker renews every 10s
Worker hits an 80s GC pause
```

Even a well-tuned renewal schedule cannot stop the lease from expiring during an 80s pause. Upon resuming, memory still says `isLeader=true`. Treat local state as potentially stale and rely on target validation.

### 20.3. Failed or Unknown Renewals

Conservative policy:

1. Transition worker to `SUSPECT`.
2. Stop initiating new writes.
3. Cancel abortable work.
4. Re-verify rights per authority contract.
5. Rely on fencing/conditional writes to guard in-flight requests.

### 20.4. Renewed Lease, Yet Work Is Still Stale

A worker holding a valid lease can still read from a lagging replica, compute on stale data, and write wrong results. Fencing does not cure **stale reads**. Pair with CAS revisions, read concerns, or appropriate transactions.

## 21. Network Partitions and Split Brain

```text
A ---X--- Lock authority
A ------- Database
B ------- Lock authority
B ------- Database
```

A is cut off from the authority yet still reaches the database. The authority expires A's lease and issues B a higher token. If the target database ignores generations, A still writes.

### 21.1. When the Target Already Recognized the New Token

B registers token 52 at the target. A sends a command with token 51; the target rejects it. That is fencing doing its primary job.

### 21.2. When the Target Is Also Partitioned

If two replicas accept mutations independently with divergent high-water marks, both can accept writes that cannot reconcile cleanly under the invariant.

**The guard store must also inhabit an appropriate consistency domain.** It isn't enough to issue tokens cleanly; the mutation point must reject stale generations under a reliable protocol during partitions.

### 21.3. Multi-Region and Leader Election

A leader-election epoch issued in region A does not automatically constrain concurrent writes hitting region B if both regions resolve eventually. Choose an authoritative writer, consensus/quorum with suitable guarantees, partitioned ownership, or a state machine designed for eventual consistency.

## 22. Leader Election and Late Events

Scheduler leader A holds epoch 8; B takes over at epoch 9. A may publish an event right before losing its lease, and the message broker delivers A's event **after** B's event.

```text
A(epoch 8) -> DispatchJob(J42) [delayed in queue]
B(epoch 9) -> DispatchJob(J42) [processed]
Later A(epoch 8) arrives at consumer.
```

The consumer or authoritative job service must check epoch and operation ID to reject stale/duplicate work when required by contract.

- Epoch blocks old owners.
- Source event version prevents state regression.
- Operation ID blocks duplicates.
- Log offsets order messages only within a log/partition scope, not global commit order.

Locking at the publisher never erases old messages already sitting in the broker.

## 23. Access Control and Preventing Lock Poisoning

Fencing tokens are not passwords. A malicious client might attempt:

```text
registerFence(resource, 9999999999)
```

If the target only checks for larger integers, it could lock out legitimate workers.

Defenses:

- Authenticate and authorize acquire/renew/release calls.
- Restrict force-revoke/admin actions to dedicated roles.
- Never allow clients to register arbitrary tokens without a valid grant.
- Use TLS, ACLs, and namespace protection on the lock store.
- Bind lock keys to tenant/resource scope.
- Audit owner/generation transfers.
- Rate-limit and quota acquire/renew calls.
- Never log secrets, capability tokens, or unnecessary sensitive data.
- Re-check authorization at the **resource**; a high token never proves caller permission to modify data.

If using signatures/capability tokens to prove grants, manage keys, expirations, and revocations per your threat model. Never mix them up with monotonic ordering integers.

## 24. Observability and Operations

| Metric | Meaning |
|---|---|
| `lock_acquire_attempts` | Acquisition requests |
| `lock_acquire_latency_p99` | Authority latency |
| `lock_contention_rate` | Frequency of competing contenders |
| `lease_renew_failures` | Failed renewals |
| `lease_expiry_during_work` | Leases expiring mid-job |
| `fence_registration_failures` | Target failed to acknowledge new generation |
| `stale_fence_rejections` | Stale worker mutations blocked |
| `revision_conflicts` | Writes within same generation or from stale snapshots |
| `generation_regressions` | Token regression/reuse on failover — critical |
| `unknown_commit_outcomes` | Timeouts with uncertain outcomes |
| `idempotency_duplicate_hits` | Retried operations caught |
| `job_takeover_count` | Ownership handoffs |
| `long_gc_pause_seconds` | Pauses risking TTL expiration |
| `orphan_artifact_count` | Old-generation outputs never committed |
| `release_owner_mismatch` | Late releases from expired owners |
| `outbox_pending_age` | Delayed outbox event publishing |

**Stale rejections are not necessarily guard failures.** They often prove the defense layer works. Still, rising rates warrant investigating TTLs, pauses, networking, renewals, and contention.

Trigger critical alerts if a token is reused, a target accepts a write below the registered generation, or an old owner's release deletes a new owner's lock.

## 25. Controlled Concurrency Tests

### 25.1. A Pauses, B Takes Over

1. A acquires token 41 and reads data.
2. Pause A longer than TTL.
3. B acquires token 42 and registers it at target.
4. B commits result.
5. Resume A and let A send write 41.

**Expected:** A receives `STALE_FENCE`; B's result is untouched.

### 25.2. B Has Not Registered Fence Yet

1. Target holds `highestSeen=41`.
2. Authority grants B 42.
3. Before B registers, A with 41 sends a write.

**Expected:** under highest-seen-only protocols, A **may succeed**. This test exposes the boundary so contracts stay honest—never claim "tokens block the instant a grant happens" unless your protocol enforces it.

### 25.3. Late Release

A's lease expires; B acquires a new lock; A calls release. **Expected:** B's lock stays intact because release checks owner atomically.

### 25.4. Same-Generation Out-of-Order Writes

B with token 42 sends checkpoint 120 before checkpoint 100 arrives. **Expected:** checkpoint never regresses thanks to CAS/monotonic predicates.

### 25.5. Authority Failover

Authority issues token 100 and crashes. **Expected:** next generation neither regresses nor duplicates within scope; if the chosen store cannot guarantee this, reclassify the workload instead of claiming hard safety.

### 25.6. Lost ACK on Acquire or Renew

Client does not know if it holds valid rights. **Expected:** never assume ownership or invent tokens; halt new side effects and reconcile.

### 25.7. Committed Write with Lost ACK

Client retries with the same operation ID. **Expected:** single business effect; ledger returns prior result.

### 25.8. Forged Token

Unauthorized caller sends an enormous generation. **Expected:** resource rejects it without advancing the fence.

### 25.9. Restoring an Old Snapshot

Authority counter restores to 900 while target still holds fence 1000. **Expected:** detect mismatch, block mutations, or advance epoch via recovery protocol. Never reset target to 0 as a "fix."

### 25.10. Write Path Bypassing Guard

A batch script writes straight to the resource without a token. **Expected:** blocked, or flagged as a bypass to eliminate. Every writer touching the invariant must honor the same protocol.

## 26. Practice Exercises

### Exercise 1 — Is a Lease Enough?

A holds a 10s lease but hits a 35s GC pause. B acquires a new lease and writes; A resumes and overwrites.

**Task:** explain why the lock service wasn't necessarily broken yet data got corrupted. Propose where the guard belongs.

**Hint:** target-side fencing inside an atomic mutation at the resource, not just checking lock state in A.

### Exercise 2 — Owner ID vs. Generation

A and B receive distinct UUIDs and tokens 17 and 18 respectively.

**Question:** What is the UUID for? What is the token for? Why not compare UUIDs lexicographically?

**Hint:** UUID protects owner-safe renew/release; token lets targets distinguish newer vs. older generations.

### Exercise 3 — Redis

Write `SET NX PX` acquisition and Lua compare-and-delete. Explain why `INCR` is insufficient fencing in all Redis failover scenarios.

**Hint:** primary can issue an unreplicated counter and crash; sequence numbers get reused.

### Exercise 4 — MongoDB

Resource:

```json
{
  "_id": "job:J42",
  "currentFence": 52,
  "revision": 8,
  "checkpoint": 300
}
```

A holds token 51; B holds token 52 and revision 8. Write B's update filter. What happens if B retries with revision 8 after the record moves to 9?

**Hint:** filter on `_id`, `currentFence`, and `revision` together; both stale fences and stale revisions are rejected.

### Exercise 5 — Highest-Seen Gap

B is granted token 62 while the target still has `highestSeen=61`. A (61) writes before B.

**Question:** Can a target checking only `token >= highestSeen` accept A? What extra step is required if A must be blocked immediately upon grant?

**Hint:** yes; you need a stronger authority-target protocol, not merely changing the comparison operator.

### Exercise 6 — Object Storage

Two workers generate large report files. Design generation-immutable object keys and a CAS pointer.

**Hint:** old worker cannot roll back the active pointer once a new fence is registered, even if it leaves an unselected artifact behind.

### Exercise 7 — Lease Lost Mid-Payment

A pauses waiting on a payment gateway; B takes over and re-processes the order.

**Task:** explain why fencing on `Orders` DB alone does not stop double charging. Propose an appropriate protocol.

**Hint:** payment intents, gateway idempotency keys, authoritative state machines, reconciliation, and compensation.

### Exercise 8 — Checkpoints

A (token 20) wrote checkpoint=800. B (token 21) wrote checkpoint=1200. A late message from A arrives.

**Task:** describe two guard layers preventing state regression. What if B sends checkpoint=1100 after writing 1200?

**Hint:** fence blocks A; monotonic offset or revision blocks stale updates from B.

### Exercise 9 — Choosing Lock Scope

A system has 500 tenants and 50,000 jobs per tenant, each running 30 minutes.

**Task:** choose per-job, per-tenant, or global scope and analyze hot keys, contention, heartbeats, checkpoints, and cleanup.

**Hint:** pick the narrowest scope matching the invariant; never use one global lock if jobs are independent.

### Exercise 10 — Designing a Test Harness

Support pausing a worker at three points: before computation, before commit, and after commit before ACK. Write interleavings and postconditions for stale writes, unknown commits, and retries.

**Hint:** tests must verify final data, owner generation, revision, and operation ledger—not merely HTTP 200.

## 27. Pre-Deployment Checklist

### Invariants and Authority

- [ ] Identified which write effects must be protected from stale owners?
- [ ] Decided whether hard safety or best-effort duplicate avoidance is needed?
- [ ] Does the lock service match the required failure model and consistency?
- [ ] Are generations strictly monotonic across failover, restore, and restart?
- [ ] Does each acquisition have a unique owner ID for safe renew/release?
- [ ] Are lease TTLs and heartbeats sized from p99 pauses and network latency?
- [ ] Is there a policy for unknown outcomes on acquire/renew timeouts?

### Target-Side Correctness

- [ ] Do all protected writes carry the token?
- [ ] Does the write target validate the token **atomically with the mutation**?
- [ ] Distinguished highest-seen vs. current-authorized generation?
- [ ] If immediate cutoff at grant time is required, does the protocol satisfy it?
- [ ] Are CAS revisions or operation sequences enforced within the same generation?
- [ ] Is the target guard consistent enough across replication/multi-region?
- [ ] Are unauthorized clients blocked from bumping/registering fences?
- [ ] Do non-DB targets use conditional writes, proxies, or immutable pointers?

### Retries, Security, and Operations

- [ ] Are idempotency keys / operation ledgers in place?
- [ ] Is lost ACK after commit handled cleanly?
- [ ] Are cross-system side effects covered by transactions or sagas/outbox?
- [ ] Are owner, resource, generation, and write outcomes audited?
- [ ] Are stale rejections, renewals, and regressions monitored?
- [ ] Tested pauses, network partitions, failovers, and late releases?
- [ ] Is there a recovery protocol for restoring old backups?
- [ ] Are key cardinality, hot locks, and orphan artifact cleanup bounded?

## 28. References

In real implementations, consult documentation for your **exact version, topology, and consistency level**:

- [Redis Distributed Locks](https://redis.io/docs/latest/develop/use/patterns/distributed-locks/) — lock acquisition/release and distributed assumptions.
- [Redis SET](https://redis.io/docs/latest/commands/set/) — `NX`, `PX`, expiration semantics.
- [Redis Transactions](https://redis.io/docs/latest/develop/interact/transactions/) — `WATCH`, `MULTI`, `EXEC`, and errors.
- [etcd Concurrency API](https://etcd.io/docs/v3.5/dev-guide/api_concurrency_reference_v3/) — versioned mutex/session/lease references.
- [etcd API Guarantees](https://etcd.io/docs/v3.5/learning/api_guarantees/) — consistency and revisions.
- [Apache ZooKeeper Recipes](https://zookeeper.apache.org/doc/current/recipes.html) — ephemeral sequential locks.
- [ZooKeeper Programmer's Guide](https://zookeeper.apache.org/doc/current/zookeeperProgrammers.html) — session expiration/watchers.
- [MongoDB Write Atomicity](https://www.mongodb.com/docs/manual/core/write-operations-atomicity/) — single-document conditional atomic mutations.
- [MongoDB Transactions](https://www.mongodb.com/docs/manual/core/transactions/) — multi-document transaction semantics.
- [DynamoDB Conditional Expressions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/Expressions.ConditionExpressions.html) — conditional writes and optimistic concurrency.
- [DynamoDB Transactions](https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/transaction-apis.html) — `TransactWriteItems` and supported scope.
- [HashiCorp Consul Sessions](https://developer.hashicorp.com/consul/docs/automate/session) — session/lock primitives.

Documentation for a lock service describes only its own scope. **Write paths to external systems must be evaluated separately**; an acquire call returning success never proves downstream side effects cannot be performed by a stale worker.

## 29. Conclusion

**A distributed lock decides who holds authority to work; a lease decides how long that authority lasts; a fencing token lets write targets distinguish new generations from old ones.** These three concepts complement each other without replacing one another.

A stale worker can resume after a GC pause, timeout, or network partition. Never rely solely on TTLs or heartbeats to protect data. Tokens must increase monotonically from a sufficiently consistent authority, and every side-effect target must verify the token atomically. Pair with revisions/CAS or operation sequences for multiple writes in the same generation, idempotency for retries, and scoped transactions or recoverable workflows across multiple systems.

Above all, understand the boundary of **highest-seen fencing**: it blocks stale tokens after the target acknowledges a newer generation, but does not automatically block the old owner at the exact instant the authority transfers the lease if the target hasn't been updated yet. Stronger cutoffs require handoff and write protocols sharing an appropriate consistency boundary.

The final question is never **"Did the worker acquire the lock?"** but **"If the worker loses rights, stalls, and wakes up after a new generation takes over, can every side-effect target reject its late actions in accordance with our committed invariants?"**
