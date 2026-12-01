# Snapshot Isolation and the Anomalies That Can Still Happen

When a NoSQL system allows transactions to read data from **a consistent snapshot**, applications easily assume that every check performed inside a transaction will always lead to a valid business outcome. In practice, **snapshot isolation (SI)** is very useful for preventing several read anomalies, yet **it is not equivalent to serializable isolation**. Two transactions can both read a valid state, update **two different records**, both commit, and produce a state **violating a cross-record invariant**. The classic anomaly is **write skew**.

For example, a hospital ward requires **at least one doctor on call at all times**. Initially both A and B are on call:

~~~text
Doctor A: onCall = true
Doctor B: onCall = true

Transaction T1: reads A and B, sees B still on call, takes A off call.
Transaction T2: reads A and B, sees A still on call, takes B off call.

T1 updates Doctor A = false.
T2 updates Doctor B = false.

If both commit:
    A = false, B = false

=> Nobody is on call.
~~~

Each transaction read a valid snapshot. Because they wrote **two disjoint records**, a mechanism that only detects write–write conflicts on the same record may reject neither transaction. That is why you must understand **the product's isolation contract**, not just rely on the words “transaction” or “snapshot.”

This lesson progresses from MVCC fundamentals, how snapshots are constructed, which anomalies are prevented and which remain, to invariant-protection patterns in NoSQL, code examples, and concurrency testing strategies.

> **Scope:** SI is a theoretical isolation model with specific characteristics. MongoDB, DynamoDB, Firestore, Cosmos DB, Couchbase, Cassandra/ScyllaDB, Redis, and transactional key–value stores can use very different mechanisms. A product offering snapshot reads does not necessarily provide full theoretical SI; another product may support isolation stronger than SI. Version, topology, SDK, API, and configuration can change guarantees. Always consult documentation for the exact system deployed.

## 1. What Problem Does Isolation Solve?

In a system with only one writer running sequentially, “read then update” looks simple:

~~~text
READ current state
CHECK business rule
WRITE new state
~~~

In practice, many requests run these steps concurrently. Reads and writes interleave:

~~~text
Time            Transaction T1             Transaction T2
-----------------------------------------------------------------
t0              BEGIN
t1              READ A
t2                                          BEGIN
t3                                          READ A
t4              WRITE A
t5                                          WRITE B
t6              COMMIT
t7                                          COMMIT
~~~

**Isolation** defines which interactions among concurrent transactions are allowed to be observed or committed. Atomicity says only that a transaction commits as a whole or not at all; it **does not determine** which schedules concurrent transactions may produce.

### 1.1. Four Questions to Keep Separate

| Question | Related Property | Example |
|---|---|---|
| Does a multi-document transaction commit all-or-nothing? | **Atomicity** | Order and Outbox succeed together or roll back together |
| What data may two concurrent transactions see? | **Isolation** | Does T1 see T2's uncommitted update? |
| After ACK, which failures does data survive? | **Durability** | Losing leader node after commit |
| When do readers on replicas see the new version? | **Replication/read consistency** | Follower still returns old state |

You cannot infer from “strong read consistency” that multi-record transactions are always serializable; nor can you infer from “atomic single-document write” that every cross-document invariant holds.

### 1.2. Invariants Matter More Than Buzzwords

Examples:

- Total reserved quantity never exceeds authoritative inventory.
- A normalized username key belongs to at most one account.
- At least one doctor is on call per shift.
- Sum of Order line items matches locked prices and discounts.
- A money transfer neither creates nor destroys value.
- An account cannot concurrently approve two requests exceeding its quota.

Each invariant needs an appropriate **check–commit boundary**. SI provides a consistent snapshot read, yet a valid snapshot alone may not suffice to protect a multi-record invariant.

## 2. What Is Snapshot Isolation?

In a standard SI model, each transaction reads from a **stable snapshot of committed versions** at a logical point in time. Uncommitted changes from other transactions do not appear in the snapshot. The transaction can re-read the same data and keep seeing its snapshot's version even if other transactions commit newer versions meanwhile.

Systems supporting SI typically use **multi-version concurrency control (MVCC)** or an equivalent mechanism. Instead of storing only one current copy, the storage engine retains multiple logical versions of a record for as long as older reading transactions need them.

~~~mermaid
flowchart LR
    V1["K = 10\ncommit version 100"] --> V2["K = 15\ncommit version 110"]
    V2 --> V3["K = 20\ncommit version 120"]
    S1["Snapshot S=105"] -. "sees K=10" .-> V1
    S2["Snapshot S=115"] -. "sees K=15" .-> V2
    S3["Snapshot S=125"] -. "sees K=20" .-> V3
~~~

The snapshot point is a logical concept, not necessarily a wall-clock timestamp comparable directly across every node.

### 2.1. Selecting Which Version Is Visible

A simplified representation:

~~~text
Visible(record, snapshot):
    choose the latest valid version
    committed no later than the snapshot point,
    under the engine's transaction visibility rules.
~~~

This is intuition only. Real engines also handle uncommitted transactions, commit timestamps, delete markers, version chains, shards, causal/replication state, and snapshot creation. Never build business logic by guessing a product's internal commit timestamps.

### 2.2. Read-Your-Own-Writes

Typically, a transaction can observe **changes made by itself** within API-defined semantics, even though the external snapshot represents an earlier version.

~~~text
T1 BEGIN at snapshot S=100
T1 READ Order.status -> PENDING
T1 UPDATE Order.status -> CONFIRMED
T1 READ Order.status -> CONFIRMED   (if API supports reading own writes)
~~~

Check this per API. Some SDKs restrict read/write ordering or query visibility inside transactions, so do not treat that pseudocode as a guarantee across all products.

### 2.3. A Snapshot Is Not a Physical Full-Database Copy

You do not copy every data file when opening a transaction. MVCC selects existing versions and retains them as needed. Long-running snapshots can delay pruning older versions, increasing storage pressure, compaction work, or garbage collection depending on the engine.

### 2.4. Consistent Snapshot vs. Latest Snapshot

A transaction starting at S can keep reading S's data even after another writer commits S+1. Reading **consistently** does not mean reading **latest**.

## 3. A Simple Example of Versions and Timing

Suppose initial Inventory:

~~~text
Available(SKU-A) = 10
~~~

Timeline:

~~~text
t0: Transaction T1 BEGIN, snapshot = S100
t1: T1 READ Available -> 10
t2: Transaction T2 BEGIN
t3: T2 UPDATE Available = 8
t4: T2 COMMIT, version = S101
t5: T1 READ Available -> 10 (per snapshot S100)
t6: T1 COMMIT/END
t7: New Transaction T3 READ Available -> 8
~~~

T1 sees a stable snapshot. That is SI's major strength: reports and multi-step calculations avoid seeing the same record jump mid-transaction.

Yet if T1 acts on `Available = 10` and writes a **different record** without re-verifying the invariant at commit, T1 can make a decision no longer valid against Inventory's current state.

## 4. Which Anomalies Does Standard SI Usually Prevent?

In standard SI with consistent snapshots and write–write conflict detection (often called first-committer-wins or first-updater-wins), anomalies divide as follows:

| Phenomenon | Under Standard SI | Explanation |
|---|---|---|
| **Dirty read** | Prevented | Never reads uncommitted data from another transaction |
| **Non-repeatable read** | Prevented within same snapshot | Re-reading a record returns the same snapshot version |
| **Phantom on repeating the same query** | Prevented within a consistent snapshot | Repeated queries see the same snapshot version set |
| **Dirty write** | Prevented | Disallows overwriting uncommitted changes against semantics |
| **Lost update when two transactions write the same record** | Usually prevented in standard SI via write conflict detection | One transaction aborts when two writers race on the same record |
| **Write skew across two different records** | **Can still happen** | Both transactions read a shared invariant yet write disjoint records |
| **Predicate/constraint anomaly** | **Can still happen** | Each transaction inserts a distinct record after checking a set predicate |
| **Serializability for all histories** | **Not guaranteed by SI alone** | Dependency cycles across transactions can exist |

**Note:** These rows describe **standard theoretical SI**, not every feature containing the word “snapshot.” Some databases provide snapshot reads only or weaker scope/semantics. Some support serializable isolation, eliminating further anomalies. Always verify exact product rules.

### 4.1. Dirty Reads

T2 changes price from 100 to 80 without committing yet. If T1 sees 80 and T2 later rolls back, T1 acted on a value that never committed. SI prevents this via snapshot visibility.

### 4.2. Non-Repeatable Reads

T1 reads `Status = PENDING`; T2 commits changing it to `CONFIRMED`; T1 reads again and still sees `PENDING` from its initial snapshot. Repeated reads inside the same snapshot stay stable.

### 4.3. Phantoms: Distinguish Two Meanings

A query:

~~~text
SELECT all reservations WHERE eventId = E AND status = ACTIVE
~~~

Inside a **true snapshot**, if T2 inserts a new Reservation after T1's snapshot point, T1 usually does not see it when repeating the query; hence **no phantom occurs on repeated reads inside one snapshot**.

However, **two transactions can both query a predicate**, then insert **two different records** breaking a predicate-based invariant once both commit. That is a **predicate anomaly / write skew**, fully compatible with each transaction reading a stable snapshot.

### 4.4. Be Precise About Lost Updates

Many summaries state “SI prevents lost updates.” That holds for **standard SI with first-committer-wins on the same written item**. Yet if an app reads outside a transaction, performs an unconditional write inside another transaction, uses a weaker API, or another writer bypasses versioning, application-level lost updates can still occur.

~~~text
Request A: read Order v7 outside transaction
Request B: update Order -> v8
Request A: replace whole Order using old document v7
~~~

If A omits an `expectedVersion` condition, the fact that the database *supports SI* on another API does not protect A's replace operation.

## 5. Write Skew: The Classic Anomaly of SI

Return to the doctor problem. Initially:

~~~text
Doctor A: onCall = true
Doctor B: onCall = true

Invariant:
    COUNT(Doctor WHERE onCall = true) >= 1
~~~

Two concurrent transactions:

~~~text
T1 snapshot S0: READ A=true, B=true
T2 snapshot S0: READ A=true, B=true

T1: sees B still on call, UPDATE A.onCall=false
T2: sees A still on call, UPDATE B.onCall=false

T1 COMMIT.
T2 COMMIT.

Final:
    A=false, B=false
    COUNT(onCall=true)=0
~~~

### 5.1. Execution Schedule

| Time | Transaction T1 | Transaction T2 |
|---|---|---|
| t0 | BEGIN, snapshot S0 | |
| t1 | READ A=true, B=true | |
| t2 | | BEGIN, snapshot S0 |
| t3 | | READ A=true, B=true |
| t4 | UPDATE A=false | |
| t5 | | UPDATE B=false |
| t6 | COMMIT | |
| t7 | | COMMIT |
| t8 | \multicolumn{2}{c}{A=false, B=false: invariant violated} |

T1 and T2 **do not write the same record**. If SI only rejects transactions when **write sets intersect**, both commit. Each made a reasonable choice inside its snapshot, yet their combined choices are wrong.

### 5.2. Why Can It Not Fit Any Serial Order?

Try `T1` before `T2`:

~~~text
T1 commits A=false.
If T2 runs after T1 in any real serial order,
T2 must read A=false and must not take B off call.
~~~

Try `T2` before `T1`:

~~~text
T2 commits B=false.
T1 running after T2 must read B=false
and must not take A off call.
~~~

Neither order matches the observed reads. Thus the history can be valid under SI yet **not serializable**.

### 5.3. Why Is This Not an Atomicity Failure?

Suppose each transaction updates only one doctor:

~~~text
T1 updates Doctor A all-or-nothing.
T2 updates Doctor B all-or-nothing.
~~~

Atomicity of T1 and T2 can be 100% intact. The bug is that both transactions **decided based on a cross-record invariant**, while isolation was too weak to prevent the dangerous interleaving.

## 6. Viewing Write Skew Through Read–Write Dependencies

A useful mental tool is the **serialization graph**. Each transaction is a vertex; edges capture dependencies between them.

In the doctor example:

- T1 **read B=true**, while T2 **wrote B=false** after T1's snapshot. This creates a read–write anti-dependency edge `T1 → T2`.
- T2 **read A=true**, while T1 **wrote A=false** after T2's snapshot, creating anti-dependency `T2 → T1`.

~~~mermaid
flowchart LR
    T1["T1: reads B, writes A"] -->|"rw anti-dependency on B"| T2["T2: reads A, writes B"]
    T2 -->|"rw anti-dependency on A"| T1
~~~

There is a **cycle** `T1 → T2 → T1`, so no compatible serial order exists. An engine checking only **write sets** sees no overlap: T1 wrote A and T2 wrote B.

### 6.1. What Is a Read–Write Edge?

In serializability reasoning, one transaction reading an older version while another creates a newer version of the same item/predicate establishes an ordering constraint. When conflicting constraints form a cycle, the history is non-serializable.

You do not need to build a serialization graph in normal app code, yet understanding it explains why **“no write conflict” does not prove “no business conflict.”**

### 6.2. Serializable Snapshot Isolation (SSI)

Some engines provide stronger isolation than SI, often described as **Serializable Snapshot Isolation** or dangerous-structure detection. The idea is tracking read–write dependencies that could produce non-serializable histories and aborting a conflicting transaction.

Never assume an engine with MVCC or snapshot reads **automatically provides SSI**. Serializable isolation must be explicitly documented and enabled per API/configuration.

### 6.3. Serializable Isolation May Abort One Transaction

Under proper serializable execution, the expected outcome is not “both T1 and T2 somehow commit.” The DB may abort one transaction. The application must retry **the entire unit of work**; upon re-reading the fresh snapshot, it sees the other doctor already went off call and refuses to take the remaining doctor off call.

## 7. Set-Based Anomalies: Creating Duplicate Usernames

Suppose a system stores each account under a generated random key:

~~~text
User(userId=U1, username=an123)
User(userId=U2, username=an123)
~~~

Business rules require `username` to be unique. Two clients concurrently run:

~~~text
T1: query "username = an123" -> 0 rows
T2: query "username = an123" -> 0 rows

T1: INSERT User(U1, an123)
T2: INSERT User(U2, an123)

T1 COMMIT
T2 COMMIT
~~~

Without a unique constraint, conditional key, or serializable predicate protection, **two inserts writing two distinct records** can both succeed. Each read a snapshot without `an123`; after both commit, uniqueness is broken.

### 7.1. Is This a Phantom Read?

Not necessarily. Within each transaction, repeating the query in the same snapshot still returns 0 rows. The problem is that **the predicate “no such username exists” is not protected through commit against concurrent writers inserting new records**.

### 7.2. Designing an Authoritative Key

An effective NoSQL pattern uses the canonical username as a **contended unique key**:

~~~text
UsernameRegistry:
    key = (tenantId, canonicalUsername)
    value = userId

Conditional create:
    INSERT key only if absent
~~~

Two requests with the same `canonicalUsername` must contend on one key. If conditional create is atomic in scope, at most one succeeds.

If User profile and registry creation must be atomic together, verify transaction scope or use a stateful reservation workflow so the registry never points to a missing User.

### 7.3. Normalize Names Before Guarding Uniqueness

If `An123`, `an123`, and Unicode equivalents count as the same username in business rules, apply consistent canonicalization rules before forming the key. Strong transactions cannot fix an **inconsistent key definition**.

## 8. Quota Anomalies: Each Transaction Writes a Different Reservation

A meeting-room system allows at most **10 seats**:

~~~text
Room R1:
    capacity = 10

Current reservations:
    R-1 quantity = 5
~~~

Two users concurrently request 4 seats each:

~~~text
T1 snapshot:
    SUM(activeReservation.quantity) = 5
    5 + 4 <= 10 => allowed
    INSERT Reservation(R-2, qty=4)

T2 snapshot:
    SUM(activeReservation.quantity) = 5
    5 + 4 <= 10 => allowed
    INSERT Reservation(R-3, qty=4)

Two different records both commit.
Final SUM = 13 > 10.
~~~

Each snapshot validly observed sum 5, yet the invariant over the sum of **a dynamic set of records** broke.

### 8.1. The Fix Is Not “Query More Carefully”

Re-querying inside the same snapshot still yields 5. Protecting the invariant requires a commit-time mechanism:

- A **counter / quota owner** decremented atomically with a condition.
- A transaction with properly scoped **serializable isolation**.
- A **guard record** acting as a shared contention point.
- Pre-allocated per-shard quotas guaranteed never to exceed 10 total.

### 8.2. Never Decide From a Lagging Read Model

If reservation totals come from a search index or asynchronously updated projection, even an SI transaction on the Orders source does not make that index query consistent. Quota invariants must be verified at **the authoritative source and proper commit boundary**.

## 9. How Do SI, Read Committed, Repeatable Read, and Serializable Differ?

Familiar isolation names can be implemented differently across products. The table below is a **conceptual guide**, not a substitute for DB contracts.

| Model | Data Visibility | Limits to Remember |
|---|---|---|
| **Read uncommitted** | May see uncommitted data in some engines | Dirty reads and many anomalies |
| **Read committed** | Usually reads only committed values; separate reads may see different snapshots | Non-repeatable reads / read skew can occur |
| **Repeatable read** | Rules stabilizing repeated reads; exact semantics vary by engine | Never assume it equals SI or serializable |
| **Snapshot isolation** | Reads a consistent snapshot; standard SI prevents concurrent write–write conflicts | Write skew and predicate anomalies can still occur |
| **Serializable** | Outcomes match some serial transaction order | Does not automatically enforce real-time order |
| **Strict serializable** | Serializable plus real-time order of completed transactions | Usually requires stronger coordination / read–write paths |

### 9.1. Snapshot Isolation Does Not Equal Serializable

SI lets multiple transactions read older snapshots concurrently, conflicting only on overlapping record writes per conflict rules. Serializable must reject histories **that match no serial order**, even when writes touch disjoint records.

### 9.2. Serializable Does Not Equal Linearizability of Every API

**Linearizability** describes individual object operations in real-time order. **Serializability** describes an equivalent serial schedule of transactions without necessarily enforcing real-time precedence. **Strict serializability** combines serializability with real-time order.

A system may offer serializable transactions on one item set while another read API hits weaker replicas; never collapse everything into “every access is linearizable.”

### 9.3. A Stable Snapshot Can Still Be Stale

A transaction holding snapshot S open for seconds or minutes keeps seeing S even while other writers commit. That is consistent with snapshot isolation. If UI/checkout must verify state **right at decision time**, use sufficiently strong conditions/transactions rather than merely an older snapshot read.

### 9.4. “Strong Consistency” Does Not Equal Serializable Transactions

A database can provide strong reads on single items without multi-item transactions. Conversely, a multi-item SI transaction can read from an older snapshot. Keep **freshness / replica consistency** separate from **concurrent transaction isolation**.

## 10. Anomalies Caused by Using the Wrong Scope

Many bugs blamed on “SI is weak” actually happen because the application **failed to place all operations inside one transaction scope**.

### 10.1. Reading Outside the Transaction, Writing Inside

~~~text
read Order v7 outside transaction
other writer commits Order v8
begin transaction
replace Order using full object v7
commit
~~~

Without a version/predicate condition, lost updates still happen. Snapshot isolation in another transaction cannot protect reads performed outside the transaction.

### 10.2. Transactions Scoped to One Partition

If Order and Inventory live on two logical partitions in a store supporting only single-partition transactions, the two writes share neither atomicity nor isolation. Calling a method `saveTransactional` does not make it a real transaction.

### 10.3. Reading From Caches or Projections

A lagging read model can return stale stock. Even if the Order write transaction uses SI, **the stock-decrement decision** is still wrong if the decision input sat outside the transaction contract.

### 10.4. Another Writer Bypassing the Version Policy

If a background job updates `Doctor.onCall` without updating the guard/version used by the main app, invariants break even when one endpoint uses transactions cleanly.

### 10.5. Multi-Region Writers

Two regions accept writes against local snapshots/counters and sync later. Without sufficient cross-region transactions or coordination, local SI does not protect global invariants.

## 11. Preventing Write Skew: Put the Invariant in One Record

The simplest approach when feasible is placing data that must change atomically inside **one bounded aggregate/document**.

For example, instead of two separate doctor records acting as decision sources, one Ward record can hold a small bounded on-call list:

~~~json
{
  "_id": "ward-A",
  "onCallDoctorIds": ["A", "B"],
  "version": 7
}
~~~

A conditional end-shift update:

~~~text
Remove doctor A from Ward.onCallDoctorIds
IF doctor A is present AND numberOfOnCallDoctors >= 2
~~~

If the DB supports atomic single-document conditional updates for these predicates, concurrent requests removing A and B contend on **the same Ward record** rather than two disjoint Doctor records.

### 11.1. Benefits

- Invariant checked on one local state source.
- No multi-record coordination needed when all decision data lives in the document.
- Easy to guard with CAS/versioning or atomic conditional updates.

### 11.2. Limitations

- Documents have size and growth limits.
- Hot documents suffer high contention under heavy writes.
- If child entities have separate lifecycles or permissions, embedding may be awkward.
- If separate Doctor records remain authoritative, they must stay synced inside the same transaction or Ward must be the sole source of truth.

Never embed an unbounded array just to avoid transactions. Aggregate design must match **real read/write patterns and growth bounds**.

## 12. Preventing Write Skew: Guard Records as Contention Points

When data cannot be merged into one document, create a **guard record** representing the shared invariant.

~~~text
WardGuard(wardId = ward-A):
    onCallCount = 2
    version = 7

Doctor A:
    onCall = true

Doctor B:
    onCall = true
~~~

Every transaction taking a doctor off call must:

1. Verify the doctor is currently onCall.
2. Update `WardGuard` with **condition `onCallCount > 1`**, decrementing count and advancing version atomically.
3. Update `Doctor.onCall=false`.
4. Commit both changes in **the same real transaction**, or use another design with equivalent guarantees.

Both transactions now write `WardGuard`:

~~~text
T1: update WardGuard (2 -> 1), Doctor A -> false
T2: update WardGuard (2 -> 1), Doctor B -> false
~~~

If transactions detect write–write conflicts on `WardGuard`, one transaction must abort. Upon retry, `count` is already 1, so the next leave request is rejected by the business rule.

### 12.1. Why Does a Guard Help?

A guard turns a multi-record invariant into **a directly contended write target**, which standard SI detects via write–write conflicts rather than letting indirect read–write edges slip by.

### 12.2. Every Writer Must Update the Guard

If an admin tool edits `Doctor.onCall` directly without updating `WardGuard`, `count` drifts. A guard is useless if only some code paths respect it. Make `WardGuard` authoritative or update it atomically in every related command.

### 12.3. Guards Do Not Fix Insufficient Transaction Scope

If `WardGuard` and `Doctor` live in different partitions without cross-partition transactions, the app might decrement `count` and then fail updating `Doctor`. Choose a shared partition key, a single aggregate, a strong-enough transaction, or a reconcilable workflow.

### 12.4. Guards Can Become Hot Keys

A large hospital with thousands of doctors changing shifts simultaneously can contend heavily on `WardGuard`. Measure throughput, conflict rates, and whether invariants naturally partition by ward/shift—never split arbitrarily in ways that break the shared constraint.

## 13. MongoDB Example: Updating a Guard Inside the Same Transaction

The MongoDB example below demonstrates **every transaction modifying a shared guard record**, converting write skew into a write conflict or business precondition failure.

Suppose three collections:

~~~text
wards:
  { _id: "ward-A", onCallCount: 2, version: 7 }

doctors:
  { _id: "doc-A", wardId: "ward-A", onCall: true }
  { _id: "doc-B", wardId: "ward-A", onCall: true }

outbox:
  { _id: "doctor-offcall:command-001", ... }
~~~

JavaScript pattern using the MongoDB driver:

~~~javascript
async function endDoctorShift(
  mongoClient, db, wardId, doctorId, commandId
) {
  const session = mongoClient.startSession();
  try {
    return await session.withTransaction(async () => {
      const doctors = db.collection("doctors");
      const wards = db.collection("wards");
      const outbox = db.collection("outbox");

      const doctor = await doctors.findOne(
        { _id: doctorId, wardId, onCall: true },
        { session }
      );
      if (!doctor) {
        throw new Error("DOCTOR_NOT_ON_CALL");
      }

      // Every transaction must contend on the same WardGuard.
      const guardResult = await wards.updateOne(
        {
          _id: wardId,
          onCallCount: { $gt: 1 }
        },
        {
          $inc: { onCallCount: -1, version: 1 }
        },
        { session }
      );
      if (guardResult.matchedCount !== 1) {
        throw new Error("LAST_DOCTOR_MUST_STAY");
      }

      const doctorResult = await doctors.updateOne(
        { _id: doctorId, wardId, onCall: true },
        { $set: { onCall: false } },
        { session }
      );
      if (doctorResult.matchedCount !== 1) {
        throw new Error("DOCTOR_STATE_CHANGED");
      }

      await outbox.insertOne(
        {
          _id: "doctor-offcall:" + commandId,
          type: "DoctorOffCall",
          wardId, doctorId
        },
        { session }
      );
      return { doctorId, state: "OFF_CALL" };
    });
  } finally {
    await session.endSession();
  }
}
~~~

This is **illustrative mechanism code**, not production-ready. Production still requires:

- Confirming the MongoDB deployment supports transactions and configuring proper read/write concerns.
- Enforcing tenant scope, authorization, and unique indexes.
- Distinguishing business rejections, write conflicts, timeouts, and unknown commit outcomes.
- Idempotency on `commandId`; retrying after commit must not execute a new mutation.
- Never sending emails/payments inside the callback since the driver may retry transactions.
- Ensuring all other writers keep `WardGuard` and `Doctor` in sync.
- Checking transaction size/duration limits and keeping events inside the same atomic boundary.

### 13.1. Why Not Rely on Snapshot Reads Alone?

If two transactions only update Doctor A and Doctor B, their write sets are disjoint. By updating `WardGuard` together, their write sets intersect, giving transaction conflict detection a shared record to coordinate on.

### 13.2. When a Transaction Aborts

Never retry just `updateOne(Doctor)`. You must **re-run the entire transaction callback**: read Doctor, check `WardGuard`, update, and write Outbox in a fresh attempt per documented SDK retry semantics.

### 13.3. When Commit Result Is UNKNOWN

Clients must not assume the transaction aborted. Look up `commandId` at the source or use driver commit-retry mechanics per docs. A resubmitted business command must never emit duplicate events or decrement `count` again.

## 14. Example of a Single-Document Conditional Update

If Ward is **the sole authoritative source** for shifts, you can design an atomic single-document update instead of a two-collection transaction.

A schema with bounded count/array:

~~~json
{
  "_id": "ward-A",
  "onCallCount": 2,
  "onCallDoctorIds": ["A", "B"],
  "version": 7
}
~~~

In MongoDB, a filter and update removing A:

~~~javascript
const result = await db.collection("wards").updateOne(
  {
    _id: "ward-A",
    onCallCount: { $gt: 1 },
    onCallDoctorIds: "A"
  },
  {
    $pull: { onCallDoctorIds: "A" },
    $inc: { onCallCount: -1, version: 1 }
  }
);

if (result.matchedCount !== 1) {
  // Doctor not on call, ward missing,
  // or not enough doctors left to end shift.
}
~~~

The predicate and modifications inside **one document** execute atomically per update semantics. Still ensure:

- `onCallCount` always equals the number of valid elements in `onCallDoctorIds` across all writers.
- No duplicates or unbounded growth; keep the array bounded.
- All APIs reading/writing shift state use the same source.
- Array conditions/semantics and indexes fit the schema.

If separate Doctor profiles in another collection must remain the real source of truth, a transaction with guard/doctor is still needed unless an eventual projection fits by design.

## 15. Serializable Isolation: A More General Protection

If the engine offers **serializable transactions** in the required scope, a write skew schedule like the doctor scenario must be blocked: one transaction commits while the other aborts due to a serialization conflict.

### 15.1. Not Every Error Under Serializable Is a System Bug

A serialization failure can be **expected behavior** protecting invariants. The application needs:

~~~text
BEGIN new transaction
READ current A/B state
VALIDATE at least one doctor remains
WRITE candidate changes
COMMIT

If documented retryable serialization abort:
    retry entire unit of work with new reads
~~~

Never replay an update computed from an older snapshot.

### 15.2. Serializable Must Actually Cover the Scope

If Order queries run in a serializable transaction while Inventory lives in another service, Order's isolation cannot protect Inventory. Transaction scope must **encompass the invariant's data**.

### 15.3. Cost and Contention

Serializable isolation can increase conflict/abort rates, read/predicate range tracking, or coordination compared to SI. For hot keys or long transactions, latency may rise. Yet **picking weak isolation for throughput** while breaking business correctness is never a valid optimization.

### 15.4. SSI Is Not Locking the Entire Database

Some serializable engines use MVCC and conflict tracking rather than locking every record for the whole transaction. So never assume “serializable” always means every read locks data. Read the engine's implementation docs and benchmark.

## 16. Unique Keys, Quotas, and Conditional Writes Instead of Large Transactions

Not every invariant requires a multi-record serializable transaction.

| Invariant | Typical Fit | What Must Be Protected |
|---|---|---|
| Unique username | Conditional create on `canonicalUsername` key | One winner on shared key |
| Non-negative stock | Atomic decrement conditioned on `available >= qty` | Check and decrement at same source |
| One active booking per seat | Atomic seat reservation key or unique registry | Never issue same seat twice |
| At least one doctor on call | Single Ward document or `WardGuard` + transaction | Every command contends on invariant |
| Total quota across reservations | Central quota counter/guard or serializable | No two separate inserts exceed quota |
| Transfer A→B | Properly scoped transaction / ledger protocol | Never commit half a transfer |
| Order + Outbox | Shared atomic transaction boundary | Never lose event intent when Order commits |

### 16.1. Conditional Decrement

Illustrative operation:

~~~text
UPDATE Inventory(SKU-A)
IF available >= requested
THEN available = available - requested
~~~

If the DB evaluates the predicate and writes atomically on the source item, two concurrent requests cannot oversell past the boundary.

**However:** if a client times out after the operation committed, retrying can decrement a second time. You still need **`reservationId` / idempotency** against duplicate intent, not atomicity alone.

### 16.2. Do Not Forget the User Profile When Using a Unique Key

Keeping username registry and User profile in two separate items risks a registry existing without a profile. Without a shared transaction, use a stateful reservation workflow with TTL/deadlines and safe reconciliation.

### 16.3. Pre-Transaction Predicate Reads Remain Risky

An app may pre-check `available >= qty` for fast UX feedback, yet **the final decision** must be re-verified inside an atomic write or strong transaction. Early checks never substitute for commit-time preconditions.

## 17. Snapshot Isolation and Event-Driven NoSQL

A system uses SI to update Orders while read models follow asynchronous events:

~~~mermaid
flowchart LR
    TX["Order transaction"] --> SRC["Orders source of truth"]
    TX --> OUT["Outbox in same transaction"]
    OUT --> BUS["Message broker"]
    BUS --> SEARCH["Search index"]
    BUS --> ANALYTICS["Analytics projection"]
~~~

### 17.1. Source Transactions Do Not Make Projections Update Instantly

Right after commit, the search index can still hold stale state. That does not prove the source transaction lost atomicity or violated SI.

### 17.2. Readers Combining Multiple Sources Can See Read Skew

An app reads Order from the primary while reading price/stock from a cache or replica updated on a different schedule. Those values can come from different points in time. SI **inside one DB transaction** does not create a **consistent snapshot across multiple systems**.

### 17.3. Event Ordering and Idempotency

Outbox event v8 may arrive after v9. Consumers must check version/order or deduplicate; source transactions do not guarantee delivery order at every consumer.

### 17.4. External Payments Sit Outside SI

An Order transaction cannot roll back a charge at an external payment gateway. You need `paymentId`, idempotent APIs, workflow states, compensation, and separate reconciliation.

## 18. SI in NoSQL: Check Contracts Product by Product

Never assume all of the following products **provide SI with identical scope**. This table lists mechanisms to look up and common traps:

| System / Family | Relevant Mechanisms | Questions Before Applying |
|---|---|---|
| **MongoDB** | Multi-document transactions; snapshot read concern on supported deployments | Which snapshot scope, write concern, write conflicts, and retries? |
| **DynamoDB** | Conditional writes and transaction APIs | Which API's transaction isolation, region scope, item/action limits, and retries? |
| **Cloud Firestore** | Transactions with specific semantics and callback retries | Actual isolation, read-before-write rules, contention modes, SDK retries? |
| **Cosmos DB for NoSQL** | ETag, transactional batch / stored procedures within logical partition | Do items share a partition key; what are isolation and region modes? |
| **Couchbase** | Distributed transactions and transaction staging via SDK | Documented isolation, durability, cleanup, attempt retries? |
| **Cassandra/ScyllaDB** | LWT / conditional writes, batches with specific semantics | Which mechanism guards a key/partition; are multi-record transactions supported in scope? |
| **Redis** | Atomic commands/Lua, WATCH/MULTI/EXEC | Does WATCH block stale-snapshot writers; how do key-slots and persistence behave? |
| **Transactional KV** | MVCC/conflict ranges/serializable or custom transaction models | Actual isolation level, conflict ranges, size/time limits, retries? |

### 18.1. MongoDB: Snapshot Reads Are Not Automatically Serializable

On supported deployments and APIs, MongoDB offers multi-document transactions and `readConcern: "snapshot"` under matching conditions. This is great for reading multiple documents from one consistent snapshot. Yet snapshot reads alone must not be taken as proof that **arbitrary cross-record predicates** have serializable protection.

Check carefully:

- Does the session transaction truly cover all reads and writes?
- Do all reads pass the same session?
- How are document write conflicts handled?
- What conditions apply to read concern, write concern, and sharded topology?
- Can snapshots be stale, and how do driver retry semantics work?

The earlier guard-record pattern **deliberately induces a write conflict** for the invariant rather than hoping snapshots stop write skew by themselves.

### 18.2. DynamoDB: Transaction APIs Are Not a Blanket “SI” Label

DynamoDB offers atomic conditional writes and transaction APIs like `TransactWriteItems`/`TransactGetItems` within supported scopes. They carry specific isolation/consistency contracts; do not call everything “snapshot isolation” merely because an app reads multiple items.

For multi-item invariants, read documentation on transaction scope, conditions, conflicts, concurrent readers, and global tables. For single-item invariants, a conditional update is often simpler and better suited than a multi-item transaction.

### 18.3. Firestore: Read Isolation by Edition and Mode

Firestore's transaction semantics and concurrency control options depend on environment/edition. Never assume Firestore transactions are weak SI allowing write skew; check the exact documented isolation guarantee and SDK execution rules, including callback retries and read-before-write rules.

If a product promises serializable transactions in scope, the doctor test must be evaluated against **serializability**, rather than mechanically expecting “SI definitely lets both commit.”

### 18.4. Cosmos DB for NoSQL: Logical Partitions Are the Boundary

Transactional batches / stored procedures are typically constrained to **one logical partition key** per API. If Order and Inventory live in different logical partitions, never assume they share a snapshot or atomicity from a local batch.

Check `ETag`/`If-Match`, consistency levels, multi-region writes, and exact API limits.

### 18.5. Couchbase: Check Specific Isolation and Durability

Couchbase provides SDK transactions with staging metadata and cleanup. Do not infer from callback retries that isolation is specifically SI; verify the documented isolation level for your version and topology. Test callback retries, conflicts, and post-crash cleanup.

### 18.6. Cassandra/ScyllaDB: LWT Differs from SI

CQL `IF`/LWT guards conditional mutations within supported scope, yet logged batches or read consistency levels do not become SI or serializable transactions across arbitrary partitions. Never build an “at least one doctor on call” invariant across two partitions using only two separate LWTs.

### 18.7. Redis: Atomic Commands Are Not MVCC Snapshots

Redis `WATCH` with `MULTI/EXEC` provides optimistic concurrency on watched keys. Atomic scripts handle check–modify within supported scope. Never call that multi-document SI when the API has no snapshot isolation contract.

### 18.8. Transactional Key–Value Stores Are Not Necessarily Weaker Than SI

Some KV stores provide multi-key transactions and stronger-than-SI conflict detection within specific scopes. Always read isolation levels from **official contracts**, rather than guessing from “key–value” or “document” labels.

## 19. Snapshots Across Multiple Shards and Regions

In distributed systems, a consistent **cross-shard** snapshot cannot be inferred simply because each shard has MVCC.

### 19.1. Two Local Snapshots Do Not Automatically Make One Global Snapshot

~~~text
Shard A snapshot at logical point SA
Shard B snapshot at logical point SB
~~~

If SA and SB are not coordinated by a database protocol, a reader combining values from two points in time can see read skew or a state that never existed simultaneously.

True **distributed snapshot isolation** needs coordinated version/commit selection and consistent visibility across the declared scope. A store offering per-partition snapshots does not promise cluster-wide snapshots.

### 19.2. Snapshot Reads via Replicas

If T1 reads shard A from a primary and shard B from a lagging follower, the two values may not belong to the same logical instant. Depending on the DB, session/readConcern/consistency modes may or may not coordinate them. Never fake a “snapshot” by running two GETs and attaching the same client timestamp.

### 19.3. Multi-Region Writers and Conflict Resolution

Two regions accepting writes may reconcile via last-write-wins or another policy. A local transaction protecting state in Region A does not prove a global invariant holds when Region B also accepts writes.

For tight balances, inventory, or quotas, evaluate single-writer authorities, per-region escrow/quotas, or strong coordination protocols as needed.

### 19.4. Regional Availability vs. Real-Time Order

Even if each region serves consistent reads of its local state, real-time order across requests in two regions is not guaranteed under asynchronous replication. Never equate SI with worldwide strict serializability.

## 20. Snapshot Lifetime and Operational Cost

A long-running snapshot read transaction can force the engine to retain old versions:

~~~text
T0: Transaction T1 opens snapshot S100
T1: reads a large report for a long time
T2..T100: many writers commit new versions

Engine may need old versions for T1 until it ends.
~~~

Depending on the engine, consequences can include:

- Growing storage footprint for historical versions.
- Higher GC/compaction pressure or long version chains.
- Slower queries traversing old snapshots.
- Higher contention/abort rates on concurrent updates.
- Hitting transaction timeouts or snapshot lifetime limits.

### 20.1. Never Hold Transactions Open Across HTTP Calls

Avoid:

~~~text
BEGIN snapshot transaction
READ Cart
CALL external tax service (slow)
WAIT user confirmation
UPDATE Cart
COMMIT
~~~

External network or human delays stretch past transaction deadlines and age snapshots. Prepare whatever can be prepared beforehand, then run a **short** transaction to re-verify mandatory preconditions and commit.

### 20.2. Long Read Transactions Rarely Fit OLTP

A report scanning millions of rows on a long snapshot can degrade the write path. Consider read replicas, reporting pipelines, or snapshot exports per contract—just never use lagging projections to authorize transactional invariants.

### 20.3. Snapshots Are Not Free

Costs show up in version storage, metadata, commit tracking, and retries. Choose isolation and transaction durations by SLOs, not by assuming “snapshot reads don't lock so they're free.”

## 21. Testing Write Skew in a Real Database

A concurrency test should intentionally force this schedule:

~~~text
INITIAL:
    Doctor A = true
    Doctor B = true

T1:
    BEGIN snapshot transaction
    READ A, B
    BARRIER
    UPDATE A = false
    COMMIT

T2:
    BEGIN snapshot transaction
    READ A, B
    BARRIER
    UPDATE B = false
    COMMIT
~~~

### 21.1. Measure More Than “Both Clients Returned 200”

Log:

~~~text
transactionId / commandId
attemptId
start and finish timestamps
snapshot/version information if exposed
read values
write keys
commit/abort outcome
error class
final authoritative state
deployment topology / consistency config
~~~

If both commit and final count is 0 on an engine promising only SI, this **demonstrates write skew**. If the product promised serializable isolation for that scope, this is a counterexample requiring deep investigation. If the two records sit outside transaction scope, the test only shows the design exceeded the engine's guarantee.

### 21.2. Barriers Force Both Reads Into the Same Snapshot

Two worker threads starting together do not necessarily read the same state; OS scheduling and network timing may let one finish before the other reads. Placing a barrier **after both have read** and before either writes maximizes reproducing write skew.

### 21.3. Watch Out for Auto-Retry Callbacks

Some SDKs automatically re-run transaction callbacks on conflicts. If a barrier always waits for two workers on every attempt, a retrying attempt can deadlock because the other worker already finished. Apply the barrier only on the first attempt or build attempt-aware test hooks.

### 21.4. Do Not Use Tests to Mislabel a Product's Isolation

If the DB guarantees serializable isolation, the expected test result is that one transaction aborts/retries and the invariant holds. If the DB guarantees SI, a write-skew test illustrates the risk. Always document which isolation level is required and whether it was actually enabled.

## 22. Java: An Abstraction for the Two-Doctor Test

To avoid tying the test harness to one vendor's API, create an integration-test adapter:

~~~java
public record WardId(String value) {}
public record DoctorId(String value) {}

public enum EndShiftResult {
    ENDED,
    LAST_DOCTOR_MUST_STAY,
    KNOWN_CONFLICT_ABORT,
    UNKNOWN_COMMIT
}

public interface WardTransactionAdapter {
    void resetWard(
        WardId ward, DoctorId doctorA, DoctorId doctorB
    );

    // Must use a real transaction on the target NoSQL database.
    // Test adapter may expose a callback after dependent reads.
    EndShiftResult endShift(
        WardId ward,
        DoctorId doctor,
        String commandId,
        Runnable afterReadsBarrier
    );

    int authoritativeOnCallCount(WardId ward);
}
~~~

### 22.1. JUnit Test Skeleton

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.util.concurrent.*;
import org.junit.jupiter.api.Test;

class SnapshotIsolationWriteSkewTest {
    private final WardTransactionAdapter adapter =
        TestEnvironment.wardAdapter();

    @Test
    void concurrentShiftEndingsExposeIsolationContract()
            throws Exception {
        WardId ward = new WardId("ward-test-1");
        DoctorId a = new DoctorId("A");
        DoctorId b = new DoctorId("B");
        adapter.resetWard(ward, a, b);

        CountDownLatch ready = new CountDownLatch(2);
        CountDownLatch proceed = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(2);

        Runnable firstAttemptBarrier = () -> {
            ready.countDown();
            try {
                if (!proceed.await(10, TimeUnit.SECONDS)) {
                    throw new IllegalStateException("barrier timeout");
                }
            } catch (InterruptedException ex) {
                Thread.currentThread().interrupt();
                throw new RuntimeException(ex);
            }
        };

        try {
            Future<EndShiftResult> f1 = pool.submit(() ->
                adapter.endShift(ward, a, "command-A",
                    firstAttemptBarrier));
            Future<EndShiftResult> f2 = pool.submit(() ->
                adapter.endShift(ward, b, "command-B",
                    firstAttemptBarrier));

            assertTrue(ready.await(10, TimeUnit.SECONDS));
            proceed.countDown();

            EndShiftResult r1 = f1.get(20, TimeUnit.SECONDS);
            EndShiftResult r2 = f2.get(20, TimeUnit.SECONDS);

            int onCall = adapter.authoritativeOnCallCount(ward);

            // For SI without a shared guard, this assertion
            // may FAIL: that failure demonstrates write skew.
            // For a correct guard/serializable design it must hold.
            assertTrue(onCall >= 1,
                "Business invariant violated; outcomes: "
                    + r1 + ", " + r2);
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

This is a **test skeleton**; `TestEnvironment` must be implemented by your team against your real database and configuration. This test can be **expected to fail** when intentionally running the naive model under SI to demonstrate write skew. With a proper guard or serializable isolation, the invariant must hold.

### 22.2. Skeleton Limitations

- The barrier does not guarantee both transactions truly read the same snapshot unless the adapter invokes it right after the reads.
- `Runnable` assumes invocation only on the initial attempt; adapters with auto-retry must gate the barrier per attempt.
- `UNKNOWN_COMMIT` results must be reconciled by `commandId` before drawing conclusions.
- Never run against production data; `resetWard` must target an isolated test namespace only.
- Repeat across many seeds/schedules and capture transaction histories for stronger evidence.

### 22.3. Adding a Positive Test for the Guard

After updating the endpoint so every transaction writes `WardGuard`, run the same harness. Expect **never both ending their shifts**. One transaction may abort on conflict or return `LAST_DOCTOR_MUST_STAY` after retrying. Never require both to succeed when the invariant forbids it.

## 23. Testing Predicate Anomalies With Usernames

Test:

~~~text
Create fresh tenant namespace with no username "an123".

T1:
    query username=an123 -> absent
    wait barrier
    insert User(U1, an123)

T2:
    query username=an123 -> absent
    wait barrier
    insert User(U2, an123)

commit both if database allows.
~~~

Measure:

- Number of committed transactions.
- Number of users sharing `canonicalUsername` in the source.
- Whether a real unique key/constraint exists.
- Whether queries executed in a properly scoped transaction snapshot.
- Which errors report conflicts/duplicates.

If a `UsernameRegistry` conditional insert on a shared key is used, expect at most one winner. If only unguarded queries run, both distinct-ID inserts can succeed under standard SI.

### 23.1. Do Not Confuse Read Queries With Uniqueness Constraints

A `COUNT = 0` query on a snapshot does not lock “all future records with this username” unless the engine/isolation protects predicates or enforces a unique key.

### 23.2. Testing Across Partitions

If the username registry is partitioned by tenant, ensure uniqueness is required only per tenant. If business rules require **global** uniqueness, partition keys and distributed protocols must cover that global scope.

## 24. Testing Quotas and Counters

Given quota 10 and active reservations summing to 5. Two transactions both want to reserve 4:

~~~text
T1 reads SUM=5 -> inserts R2 qty=4
T2 reads SUM=5 -> inserts R3 qty=4
~~~

**Naive model:** inserting two separate records without conflict leaves final `SUM=13`.

**Quota-owner model:**

~~~text
Quota.available = 5

T1 conditional decrement 4 -> available=1
T2 conditional decrement 4 -> fails, available<4
~~~

Yet if the quota owner and reservation records live in different partitions, protect both changes in a transaction or use an idempotent workflow/ledger so quotas never drift out of sync.

### 24.1. Test External Retries Too

If a quota decrement succeeds while the client times out and retries, you need `commandId` to prevent decrementing twice. Neither SI nor atomic decrements automatically provide exactly-once request processing.

## 25. When a Long-Running Transaction Uses an Older Snapshot

Suppose a price-approval job runs:

~~~text
t0: T1 BEGIN snapshot, Price=100
t1: T2 updates Price=120; COMMIT
t2: T1 checks Price<=100 using snapshot
t3: T1 writes Approval record
t4: T1 COMMIT
~~~

If T1 never writes Price or a linked guard, an SI transaction can commit Approval based on the stale price. That may be valid under the isolation contract, yet wrong if business rules require “never approve a price above 100 at commit time.”

### 25.1. Solution Is Commit-Time Preconditions

If Approval must depend on current Price:

- Use a properly scoped serializable transaction.
- Update a guard/version on Price inside the same transaction to trigger conflict.
- Model Approval as a state transition on the same aggregate holding price/version.
- Use conditional updates / compare-and-set appropriately.

### 25.2. Business Rules May Actually Want an Older Snapshot

Not every stale snapshot is wrong. A revenue report “as of 12:00” may specifically require a consistent snapshot at that point. What matters is **stating explicitly in the business contract which point in time is needed**, rather than assuming “newest” always applies.

## 26. Distinguishing SI From Transaction-Design Bugs

### 26.1. True Write Skew

Two transactions read a valid snapshot, write disjoint items, and both commit, breaking a cross-item invariant. This is the signature anomaly possible under SI.

### 26.2. Read Skew From Combining Uncoordinated APIs

An app reads Account A at t1 and Account B from a lagging replica at t2. That is not an SI transaction across A/B if both reads did not share one snapshot scope.

### 26.3. Lost Update From Replacing Outside a Transaction

A client sends a full old document without a version condition. Do not blame SI for failing to prevent lost updates if the SI transaction did not cover the read step.

### 26.4. Partial Commit From Splitting Into Two Transactions

Order and Outbox write in two separate requests on a single-partition transaction store. The bug is missing **atomic boundary**, not SI per request.

### 26.5. Stale Reader From a Secondary Index

Search does not show a newly committed Order yet. That is usually a **visibility/replication/eventual index** issue, measured separately.

### 26.6. Duplicates From Retrying Requests

A client times out and resends the same command with a new ID. The database commits two completely valid transactions. The bug is missing **business-layer idempotency**, not an isolation anomaly.

## 27. Monitoring: Measuring Isolation and Invariant Violations

Useful metrics:

| Metric | Meaning |
|---|---|
| Transaction conflict/abort rate | Contention level and isolation cost |
| Serialization failures | How often the engine rejects invalid schedules |
| Snapshot age / active transaction age | How long transactions hold old snapshots open |
| MVCC version retention / backlog | Whether old versions drive storage pressure |
| Hot key / guard contention | Whether guards become bottlenecks |
| Transaction p95/p99 | Latency and retry impact |
| Write skew / invariant check failures | Signals of shared-rule violations |
| Conditional updates failed by predicate | Rejections from quota/status/version checks |
| Unknown commit outcomes | Requests needing reconciliation |
| Idempotency duplicates prevented | Duplicate requests blocked |
| Replica / index lag | How far derived data trails |
| Distributed transaction / partition failures | Topology-driven availability loss |

### 27.1. Invariant Audits

For quotas, run periodic reconciliation audits:

~~~text
Assert:
    SUM(activeReservations.quantity) <= roomCapacity
    Quota.available + SUM(activeReservations.quantity) == totalCapacity
~~~

For shifts:

~~~text
Assert:
    COUNT(onCallDoctors per ward) >= 1
~~~

Audits do not replace commit-time prevention, yet they catch regressions, writers bypassing guards, migration bugs, or pre-existing corrupt data.

### 27.2. Separate Conflicts From Business Rejections

`LAST_DOCTOR_MUST_STAY` is a valid business rejection. `WRITE_CONFLICT` is a retryable concurrency conflict. `TRANSACTION_TOO_LARGE` is a design limit hit. `UNKNOWN_COMMIT` requires reconciliation. Lumping all of them into “transaction failed” makes root-cause analysis painful.

### 27.3. Protecting Sensitive Data in Traces

Transaction traces should log protected keys/IDs, read/write sets, and outcomes—never dump personal sensitive fields, auth tokens, or payment info into technical logs just to inspect SI.

## 28. Trade-Offs When Choosing Protection Patterns

| Approach | Pros | Limits / Must Verify |
|---|---|---|
| **Single aggregate/document** | One atomic conditional update, easy invariant protection | Size limits, hot document, bounded growth |
| **Guard record** | Turns write skew into write conflict | All writers must obey; guard hotspot; needs transaction with secondary records |
| **Serializable transaction** | Protects broad anomalies in scope | Conflicts/retries, overhead, topology limits |
| **Unique / conditional key** | Efficient for uniqueness or ownership | Requires consistent key design and lifecycle |
| **Atomic quota decrement** | Checks and decrements on one source | Must handle `reservationId`, retries/timeouts, and secondary items |
| **Single writer / queue** | Serializes decisions for one owner | Backlogs, failover, idempotency, latency |
| **Per-shard/region quota/escrow** | Reduces global key contention | Requires pre-allocation and rebalancing |
| **Saga / compensation** | Fits multi-service flows | Exposes intermediate states; requires compensation and reconciliation |

### 28.1. Do Not Pick “Strongest” Mechanically

If an invariant lives inside one Inventory item, an atomic conditional decrement can be simpler than a multi-item serializable transaction. If an invariant truly spans multiple records and SI falls short, use a stronger mechanism or redesign boundaries.

### 28.2. Measure Cost Under Your Real Workload

Updating one guard record on thousands of concurrent requests lowers throughput. Yet removing the guard for higher throughput while allowing oversells is not a valid optimization. Test queues/quotas, repartitioning, or clean invariant scoping.

### 28.3. Ensure a True Source of Truth

If an index or cached count is not authoritative, a transaction guarding it still misses writers updating the real source. Clearly assign ownership and update responsibilities across every write path.

## 29. Common Misconceptions

### “Using Snapshots Makes Every Read/Write in a Transaction Serializable”

No. SI can still permit write skew and predicate anomalies.

### “Two Transactions Write Different Records, So They Cannot Conflict”

False. Both can depend on a shared cross-record invariant.

### “Write Skew Is an Atomicity Bug”

No. Both transactions can commit atomically on their own while the combined history is non-serializable.

### “SI Always Has Phantoms When Repeating a Query”

In a **true fixed snapshot**, repeating a query never reveals records committed after the snapshot. The remaining anomaly is **different transactions inserting distinct records that jointly break a predicate after commit**, not necessarily intra-snapshot query phantoms.

### “SI Always Allows Lost Updates on the Same Record”

False for standard SI with write-conflict detection. However, applications can still cause lost updates by reading/writing outside protected boundaries.

### “MVCC Equals SI”

No. MVCC is a versioning technique that can serve multiple isolation levels.

### “Serializable Automatically Means Linearizable in Real Time”

No. Strict serializability adds the real-time precedence requirement.

### “A Strong Read from One Replica Protects Multi-Document Transactions”

Not automatically. Transaction isolation and single-read freshness are separate questions.

### “A Snapshot Transaction on Order Protects Inventory in Another Service”

No. Invariants exceeding transaction scope need other mechanisms.

### “Just Query COUNT Again Before Commit”

If that query still runs in the same older snapshot, the count will not change. Use predicates, guards, or serializable isolation.

### “With a Guard, You Can Drop Transactions”

If the guard and secondary data update in two independent operations, partial commits can still occur. Verify the atomic boundary.

### “With Serializable Isolation, No Conflict Handling Is Needed”

Transactions can still abort to preserve serializability. Applications must retry properly.

### “SI Means a Global Snapshot Across Every Cluster and Region”

Not by default. Snapshot scope depends on API and topology.

### “A Lagging Read Replica Proves the Source Transaction Failed”

Not necessarily. It may simply reflect allowed replication lag or consistency modes.

### “Java Checked the Invariant, So the DB Doesn't Need To”

Separate read–check–write is race-prone; enforce preconditions at commit or in a strong transaction.

### “A Timeout After Commit Means the Transaction Aborted”

No. Use idempotency and reconcile unknown outcomes.

### “Stronger Transactions Automatically Fix Existing Corrupt Data”

No. Pre-existing invariant violations from legacy writers, migrations, or bugs remain until audited and repaired.

## 30. Workflow for Designing a Feature Under Snapshot Isolation

1. **Write the invariant** as a verifiable expression.
2. **Identify the owner** and all items/predicates the invariant depends on.
3. **Determine transaction scope:** single item, logical partition, multiple shards, or services.
4. **Read the real isolation contract:** SI, serializable, or limited snapshot reads.
5. **Trace concurrent schedules:** at least two transactions concurrently reading the invariant.
6. **Compare write sets:** if two transactions can update disjoint items, check for write skew.
7. **Check predicate inserts/deletes:** is a `COUNT`/absence query protected through commit?
8. **Choose protection:** single-document atomic update, guard record, unique key, serializable isolation, or quota owner.
9. **Audit all writers:** background jobs, admin tools, consumers, and migrations must all comply.
10. **Design retries:** aborted conflicts re-run from the start; business rejections do not blindly retry.
11. **Design idempotency:** stable `commandId` across timeouts and duplicate submissions.
12. **Isolate external effects:** outbox and sagas when crossing atomic boundaries.
13. **Run concurrency tests:** post-read barriers, varied schedules, authoritative final-state checks.
14. **Run fault tests:** lost commit ACKs, failovers, replica lag, cross-region where relevant.
15. **Monitor operations:** conflict rates, snapshot age, hot keys, p99 latency, and invariant audits.

### 30.1. Technical Decision Template

~~~yaml
useCase: stop-doctor-shift
businessInvariant: "at least one doctor on-call per ward"
sourceOfTruth: "Ward aggregate / Guard record"
records:
  - "Doctor A"
  - "Doctor B"
  - "WardGuard for one shift"
transactionScope: "<verified product and topology scope>"
isolation: "<documented level>"
risk:
  - "write skew when two doctors quit concurrently"
solution:
  - "every transaction conditionally updates the same WardGuard"
  - "doctor state and guard commit in the same supported transaction"
retry:
  - "confirmed write conflict: redo entire UoW"
  - "last doctor condition: reject as business rule"
  - "unknown commit: reconcile by stable commandId"
observability:
  - "transaction conflict rate"
  - "guard hot key latency"
  - "periodic on-call invariant audit"
tests:
  - "two concurrent leave commands"
  - "write conflict and retry"
  - "commit ACK lost"
  - "background writer update"
~~~

Fill placeholders according to your real product; this is not a pre-verified transaction contract.

## 31. Practice Exercises

### Exercise 1 — Doctor Write Skew Schedule

Two doctors A and B are on call. T1 reads both and takes A off call; T2 reads both and takes B off call. Write the R/W/COMMIT schedule for both. Prove no serial order matches both committing.

### Exercise 2 — Dirty Reads vs. Repeatable Reads

T1 opens snapshot S100 and reads `Price=100`; T2 updates `Price=120` and commits. T1 reads Price again. Explain what standard SI returns, and why that does not mean T1 is reading the latest price.

### Exercise 3 — Phantom or Predicate Anomaly?

Two transactions both query that username `an123` is absent, then insert two Users with different IDs. Explain why both queries return 0 and repeating the query inside each snapshot stays stable, yet uniqueness breaks.

### Exercise 4 — 10-Seat Quota

A room has capacity 10 with 5 seats currently held. Two transactions both insert 4-seat reservations based on `SUM=5`. Analyze the write skew and design an atomic counter/guard or serializable transaction.

### Exercise 5 — Serialization Graph

Given T1 reading B then writing A and T2 reading A then writing B, draw both read–write anti-dependency edges and explain how the cycle yields a non-serializable history.

### Exercise 6 — Single-Document Ward

Design a Ward document holding a bounded list of on-call doctors. Write the atomic condition removing A only when at least two doctors remain on call. Note size and hot-document limits.

### Exercise 7 — Guard Record

Design `WardGuard(onCallCount, version)` and a transaction updating both Guard and Doctor. If T1 decrements count from 2 to 1, what must T2 do on retry? Why must every writer obey the Guard?

### Exercise 8 — MongoDB Transactions

Translate the Doctor A/B problem into two separate updates inside one snapshot transaction. Analyze the risk without updating a Guard. Add the Guard and pinpoint which record triggers the write conflict.

### Exercise 9 — Comparing Isolation Levels

Build a table for read committed, SI, serializable, and strict serializable covering snapshot visibility, write skew, and real-time order. Explain why the name `repeatable read` alone is insufficient to assume SI across engines.

### Exercise 10 — Multi-Region Inventory

Two regions each accept reservations for 8 units out of 10 total while replication lags. Is local SI sufficient? Propose single-writer or pre-allocated quotas and explain how to verify outcomes after convergence.

### Exercise 11 — Test Harness

Write a JUnit concurrency test using a post-read barrier for the two doctors. Design a positive test for the guard and a negative test for naive SI. What information should be captured from transaction histories?

### Exercise 12 — Auto-Retry Callbacks

An SDK may automatically re-run callbacks after write conflicts. Why can putting a barrier on every attempt deadlock? Why does sending emails inside the callback risk duplicate emails?

### Exercise 13 — Long-Running Snapshots

A transaction holds a snapshot open for 10 minutes amid heavy concurrent writes. Analyze impacts on stale business decisions, version retention, and resource recovery time. When is an older snapshot actually desired?

### Exercise 14 — Unknown Commits and Idempotency

A transaction decrements `Quota.available` successfully, yet the response times out. The client retries with a new `commandId`. Explain why this fails even though the single-item update is atomic, and design `reservationId` deduplication.

### Exercise 15 — Reviewing an Architecture Claim

An internal doc claims: “Our database uses MVCC and strong reads, so all Order and Inventory transactions are serializable across regions; no CAS is needed.” List the flawed inferences and the documentation/evidence/tests required before accepting any such claim.

### Exercise 16 — Pre-Existing Drift

`WardGuard` records `count=2`, yet only one Doctor is actually on call because a legacy job bypassed the Guard. A new transaction sees `count > 1` and takes the last doctor off call. Propose how to prevent writers bypassing the protocol, audit/repair existing data, and establish the authoritative source.

---

**Conclusion:** Snapshot isolation provides **a stable read snapshot and eliminates many read anomalies**, yet does not automatically guarantee a valid serial order for all transactions. The signature anomaly is **write skew**: two transactions read a shared invariant, update disjoint records, and both commit—breaking the invariant even though each transaction remained atomic. Predicate checks such as “no such username exists” or “total reservations fit quota” can also break unless protected at commit time. In NoSQL, solutions must start from **authoritative sources and real transaction scopes**, choosing appropriate **single-document atomic updates / conditional keys, guard records, or serializable isolation**, then testing races, retries, read consistency, and failovers against the product's exact contract. **A consistent snapshot does not equal serializability, the latest snapshot, cross-service transactions, or global guarantees across all regions.**
