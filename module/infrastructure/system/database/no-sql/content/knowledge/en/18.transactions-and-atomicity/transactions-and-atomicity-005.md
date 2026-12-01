# Isolation, Snapshots, and Data Visibility in Transactions

When two requests operate concurrently on a NoSQL database, the question is not just **whether a write command succeeds**, but **which version of the data each transaction sees**. If transaction A reads an order and transaction B then updates it, does A see the new version when reading again? If A just wrote without committing, who is allowed to read that change? If two transactions both check a rule and then write to two different documents, does the rule still hold after commit?

Those are questions of **isolation** in transactions. In NoSQL, they are especially critical because data models can span multiple documents, partitions, shards, and replicas. Some systems support single-document atomic operations, some support multi-document transactions, some use **snapshot isolation**, and each product offers a different guarantee scope.

This lesson explains the differences between **atomicity, isolation, and durability**, **MVCC/snapshot** mechanics, concurrent anomalies such as *non-repeatable reads*, *phantoms*, *lost updates*, and *write skew*, plus verification using **two MongoDB sessions**. The focus is on understanding **which data is actually permitted to be visible inside each transaction**, rather than assuming calling a transaction automatically resolves all concurrency issues.

## 1. Where Does Isolation Sit in ACID?

| Property | What Is Protected | Example |
| --- | --- | --- |
| **Atomicity** | Changes within a transaction boundary commit or abort together | Never create an order if a required stock write fails |
| **Consistency** | Data state obeys valid invariants | Never allow negative stock when prohibited by business rules |
| **Isolation** | How concurrent transactions can observe and affect each other | Can T1 see T2's uncommitted update? |
| **Durability** | Committed data survives covered failure classes | Order remains intact after appropriate crash/failover |

The word *consistency* in ACID refers to **validity rules over data state**. It differs from *consistency levels* in distributed systems, which concern how nodes/replicas confirm and expose data. The two layers are related, yet **not synonymous**.

### 1.1. Atomicity Does Not Guarantee Isolation

A transaction can atomically update one document and still contribute to an invalid outcome when run concurrently with another transaction.

For example, an on-call scheduling app has two doctors A and B. Business invariant:

> At every valid point in time, at least one doctor must be on call.

Two transactions run concurrently:

```text
Initially: A.onCall=true, B.onCall=true

Transaction T1                 Transaction T2
----------------------------   ----------------------------
Read A=true, B=true
                               Read A=true, B=true
Set A.onCall=false
                               Set B.onCall=false
COMMIT
                               COMMIT

Final: A=false, B=false
```

Each transaction modifies only one document and can commit atomically. Yet the final outcome violates the invariant. This problem is **write skew**, and it can occur under a snapshot isolation model that does not automatically protect the global rule.

### 1.2. Durability and Isolation Are Two Distinct Axes

A value may be visible to transactions in RAM before reaching durability under log-sync policies; conversely, data durably saved on one replica may not yet be visible on another replica.

Therefore, “visible when read” does not equal “durably persisted,” and “durable” does not mean every transaction sees the exact same version.

## 2. What Does It Mean for a Transaction to “See” Data?

Suppose an order initially has `status = PENDING`.

```text
Time →

T1 starts          T2 updates & commits         T1 reads again
     |                       |                         |
     | READ=PENDING          | UPDATE=PAID             |
     |                       | COMMIT                  |
     |                       |                         |
     +-----------------------+-------------------------+
```

T1's second read might observe:

- **PENDING** because transaction T1 is pinned to an older snapshot.
- **PAID** because the isolation level allows each statement to see newer committed state.
- Another value or an error if additional writers, conflicts, replica lag, or special read rules intervene.

You must determine the **isolation level**, **when the snapshot is established**, **session**, **read concern**, and **target node** before drawing conclusions.

### 2.1. Three Moments to Keep Separate

1. **Begin transaction:** the application invokes the start-transaction operation.
2. **Snapshot / read-timestamp establishment:** the engine chooses the logical view for reads.
3. **Commit:** the transaction's writes are accepted and published per contract.

Not every system pins the snapshot **at the exact moment `startTransaction()` is called**. Some take the snapshot at the first command, the first read, or via their own time-coordination protocol.

### 2.2. Consistent Does Not Necessarily Mean Latest

A transaction holding a snapshot can read a set of documents **consistent as of an older point in time**. That is helpful for multi-query reporting, but may be unsuitable when an operation needs **the freshest state at decision time**.

To guard decisions that depend on current data, you often need **conditional writes**, versions/locks/guards, or stronger isolation levels.

## 3. Common Read and Write Concurrency Anomalies

### 3.1. Dirty Read — Reading Uncommitted Changes

```text
T1                                T2
---------------------------------- --------------------------------
UPDATE price=200
                                   READ price -> 200
ROLLBACK
```

If T2 reads 200 before T1 commits, and T1 then rolls back, T2 acted on a value that **never became committed data**.

An isolation level that prevents dirty reads can still allow **the same transaction to read two different committed values**.

### 3.2. Non-Repeatable Read — Same Document, Different Value

```text
T1                                T2
---------------------------------- --------------------------------
READ price -> 100
                                   UPDATE price=200
                                   COMMIT
READ price -> 200
```

T1 re-reads the document and gets the newly committed value. That is a *non-repeatable read*. If the transaction inspects related fields across multiple reads, this change can produce inconsistent calculations.

### 3.3. Phantom Read — Result Set Membership Changes

```text
T1                                       T2
----------------------------------------- --------------------------------
COUNT orders WHERE status=PENDING -> 3
                                          INSERT order-4 PENDING
                                          COMMIT
COUNT orders WHERE status=PENDING -> 4
```

The same predicate returns a different set of matching documents because another transaction inserted, updated, or deleted records. This is a *phantom read*.

**Non-repeatable read** focuses on a previously read record; **phantom** involves **membership of a result set**.

### 3.4. Lost Update — Losing an Update

```text
counter = 10

T1 READ counter=10
T2 READ counter=10
T1 WRITE counter=11
T2 WRITE counter=11

Result: 11 instead of 12.
```

Both clients read 10, compute locally, and overwrite with `11`. One increment is lost. This can be prevented via atomic increments, compare-and-set, optimistic versioning, or suitable conflict detection.

### 3.5. Read Skew — Reading an Inconsistent Cross-Time Combination

Suppose two accounts hold A=60 and B=40; another transaction transfers 10 from A to B.

```text
T1 reads A=60.
T2 transfers funds, commits A=50 and B=50.
T1 reads B=50.

T1 computes sum 110, whereas every valid state sums to 100.
```

T1 mixed two different snapshots. A consistent snapshot across both A and B prevents this within a supported transaction scope.

### 3.6. Write Skew — Deciding from a Snapshot, Writing Different Documents

```text
Constraint: count(doctors where onCall=true) >= 1

T1 reads: A=true, B=true
T2 reads: A=true, B=true

T1 UPDATE A.onCall=false
T2 UPDATE B.onCall=false

T1 COMMIT
T2 COMMIT

Final: 0 doctors on call
```

The two transactions do not update the same document, so mechanisms that detect only **write-write conflicts on the same object** may fail to block them. This is the classic limitation of **snapshot isolation**.

## 4. Commonly Referenced Isolation Levels

| Level | General Meaning | Phenomena Still Requiring Attention |
| --- | --- | --- |
| **Read Uncommitted** | May allow reading uncommitted data in some models | Dirty reads |
| **Read Committed** | Does not read uncommitted changes from other transactions | Non-repeatable reads, phantoms |
| **Repeatable Read** | Aims to stabilize repeated reads of records | Phantoms and write conflicts depend on implementation |
| **Snapshot Isolation (SI)** | Transactions read a consistent snapshot, typically checking write-write conflicts | **Write skew** |
| **Serializable** | Execution schedule is equivalent to some serial order of transactions | Can increase conflicts, aborts, and retries |

This table is explanatory, **not a guarantee that every NoSQL store supports all five levels or implements them identically**. Snapshot isolation is not simply an “ANSI SQL tier” appearing under the same name in every engine.

### 4.1. What Does Serializable Mean?

A schedule of multiple transactions is *serializable* if its effects and valid observations are equivalent to **running the transactions one after another** in some serial order.

In the two-doctor problem:

- If T1 runs completely before T2, T2 must see only B on call and must not take B off call.
- If T2 runs completely before T1, T1 must see only A on call.

The schedule where both read “two on call” and both go off call is not equivalent to any invariant-preserving serial schedule.

### 4.2. Serializable Does Not Equal Linearizable

- **Serializability:** equivalence to a serial order of multi-operation transactions.
- **Linearizability:** requires a linear total order respecting the real-time ordering of individual operations.
- **Strict serializability:** adds real-time ordering requirements to serializable transaction schedules.

Never use these three terms interchangeably when evaluating distributed products.

## 5. MVCC: The Common Foundation of Snapshots

**Multi-Version Concurrency Control (MVCC)** maintains multiple **logical versions** of the same data item so readers can view an appropriate version without necessarily blocking writers.

Example:

| Version | Value | Logical Commit Time |
| --- | --- | --- |
| v1 | `balance=500` | 100 |
| v2 | `balance=700` | 120 |
| v3 | `balance=650` | 135 |

A transaction with a snapshot at 110 reads v1; another at 125 reads v2; one reading at 140 reads v3.

```text
Commit time -->
  100      110      120      125      135      140
   |--------|--------|--------|--------|--------|
   v1     Snap A     v2     Snap B     v3      Snap C

A reads 500, B reads 700, C reads 650.
```

These are **pedagogical logical timestamps**, not necessarily OS wall-clock timestamps.

### 5.1. A Snapshot Is Not a Full Database Copy

Saying “a transaction reads a snapshot” does not mean the database copies the entire collection into RAM per transaction. The engine uses versions and metadata to reconstruct visibility.

An approximate model:

```text
visible(version, snapshotTime):
    version is committed
    AND version.commitTime <= snapshotTime
    AND not superseded by another valid version or tombstone
```

Real implementations also handle commit ordering, uncommitted transactions, shard metadata, write conflicts, tombstones, and versions written by the transaction itself.

### 5.2. MVCC Is a Technique; Isolation Is a Contract

An engine using MVCC can still expose read committed, snapshot, or other semantics. **You cannot deduce the isolation level merely from knowing the engine uses MVCC.**

### 5.3. Old Snapshots Consume Resources

If T1 holds a snapshot open for a long time, the engine may have to retain many older versions until T1 finishes. Consequences:

- Increased history storage or cache footprint.
- Higher conflict risk.
- Delayed garbage collection of old versions, compaction, or checkpoints depending on implementation.
- Higher latency and timeout likelihood.
- Possible history-window / snapshot-too-old errors in engines with bounded retention.

Therefore, snapshot transactions should normally be **short and narrowly scoped**.

## 6. Read-Your-Writes: Seeing a Transaction's Own Writes

Suppose:

```text
Transaction T1:
    READ status -> PENDING
    UPDATE status=APPROVED
    READ status -> APPROVED
    COMMIT
```

Under standard transactional semantics, T1 observes **uncommitted changes created by T1 itself**, while other transactions must not automatically read those changes.

Mental model:

```text
T1's read view
  = valid snapshot data
  + writes created by T1 itself
  - records deleted by T1 itself
```

This does not mean **every replica sees the change immediately** after T1 commits. Read-your-writes within a transaction and read-after-write across separate requests are **two distinct guarantees**.

## 7. What Does Snapshot Isolation Protect, and What Does It Not?

A typical SI model exhibits:

1. Transactions read from **a consistent snapshot**.
2. They do not read uncommitted changes from other transactions.
3. Transactions see their own writes.
4. Certain write-write conflicts on the same object are rejected or trigger an abort.
5. **It does not automatically detect all conflicts over the read set**, so write skew can still occur.

### 7.1. Non-Repeatable Reads and Phantoms Within the Same Snapshot

If T1 runs the same query before and after T2 commits, T1 generally continues reading its older snapshot view. Documents newly inserted by T2 do not suddenly appear in T1's snapshot.

However, if **T1 itself** inserts or updates documents matching the query, read-your-writes still applies. Saying “a snapshot always returns identical data on every read” is an oversimplification.

### 7.2. An Old Snapshot Does Not Grant Unconditional Overwrites

T1 may still read `status=PENDING` even after T2 committed `status=PAID`. Yet if T1 tries to update **that exact document**, the engine can raise a **write conflict** and require abort/retry.

Being able to **read an old version** is distinct from permission to **overwrite a newer version**.

### 7.3. Seeing No Phantoms Yet Still Breaking Quotas

Rule: at most 10 PENDING orders.

```text
Initially 9 PENDING orders.
T1 snapshot sees 9 -> inserts order-X.
T2 snapshot sees 9 -> inserts order-Y.
T1 commits.
T2 commits, absent conflict/guard.

Result: 11 PENDING orders.
```

Neither transaction saw a phantom when re-reading its own snapshot, yet the total count invariant is violated.

## 8. Preventing Write Skew and Protecting Multi-Document Invariants

### 8.1. Consolidate the Invariant into One Document

If data shape and scale permit:

```json
{
  "_id": "shift-night-01",
  "onCallDoctors": ["doctor-A", "doctor-B"],
  "version": 4
}
```

Any operation taking a doctor off duty modifies **the same document**, conditioned on the list never becoming empty. You can use atomic conditional updates or version checks.

Pros: the invariant sits inside a single atomic boundary. Cons: the document can become a hot key; size limits and contention must be weighed.

### 8.2. Use a Shared Guard Document

Keep each doctor's details in separate documents, but require every transaction changing on-call status to write a shared guard document:

```json
{
  "_id": "shift-guard-night-01",
  "revision": 12
}
```

If both T1 and T2 read revision 12 and **both must write the guard**, write-write conflict detection or a conditional update forces one transaction to fail and retry against a fresh snapshot.

**Merely reading the guard is not enough.** The guard must be used in a protocol that forces competing decisions to conflict or re-verify.

### 8.3. Use Serializable Isolation Where Supported

If the engine guarantees serializable transactions over the relevant data, it detects invalid schedules and forces retries. However, not every NoSQL engine provides that level across all operation types or shards.

### 8.4. Application-Level Coordination

You can use an exclusive scheduler per shift, lease/token/reservation mechanisms, or a state machine owning the decision. Even then, the database still needs safe write conditions and recovery when a worker loses its lease or crashes.

## 9. Lost Updates: Atomic Operations and Conditional Writes

### 9.1. The Bug-Prone Approach

```javascript
const product = db.products.findOne({ _id: "p1" });
const nextStock = product.stock - 1;

db.products.updateOne(
  { _id: "p1" },
  { $set: { stock: nextStock } }
);
```

Two clients both read `stock=10` and both write 9, losing one decrement.

### 9.2. Atomic Conditional Update in MongoDB

```javascript
const result = db.products.updateOne(
  {
    _id: "p1",
    stock: { $gte: 1 }
  },
  {
    $inc: { stock: -1 }
  }
);
```

MongoDB updates a single document atomically. The `stock >= 1` filter guards the local stock condition.

**Note:** if a client times out after `$inc` has already applied and retries the same request, stock can decrement **twice**. Concurrency safety of an atomic update differs from **retry idempotency**.

### 9.3. Optimistic Concurrency via Version

```javascript
const result = db.products.updateOne(
  { _id: "p1", version: 7 },
  {
    $set: { price: 150000 },
    $inc: { version: 1 }
  }
);
```

If another writer already incremented `version`, the filter fails to match. The application must reload, inspect the conflict, or merge per contract—never treat `matchedCount=0` as success.

## 10. MongoDB: Transactions and `snapshot` Read Concern

MongoDB supports multi-document transactions in **replica sets and sharded clusters** given a suitable deployment and version. The examples below **are not intended for a default standalone `mongod`** without multi-document transaction support.

Starting a session:

```javascript
const conn = db.getMongo();

const sessionA = conn.startSession({
  causalConsistency: false
});

sessionA.startTransaction({
  readConcern: { level: "snapshot" },
  writeConcern: { w: "majority" }
});
```

Meaning:

- **Session:** context managing the transaction.
- **Transaction:** group of operations within commit/abort scope.
- **Read concern `snapshot`:** requests reading from a consistent snapshot within MongoDB's supported scope.
- **Write concern `majority`:** required commit acknowledgment level; plays a role in durability and snapshot guarantees.
- **Read preference:** target node selection per deployment requirements; write transactions follow MongoDB restrictions.

### 10.1. Distinguishing `local`, `majority`, and `snapshot`

| MongoDB Read Concern | Approximate Interpretation | Do Not Assume Automatically |
| --- | --- | --- |
| `local` | Reads node's local state | All data is majority-committed |
| `majority` | Reads under supported majority-commit guarantees | Multiple statements outside a transaction share one snapshot |
| `snapshot` | Uses a consistent snapshot view per supported API/scope | Serializable isolation for every invariant |

Guarantees depend on configuration, write concern, session, and topology. **Never treat `readConcern: "majority"` as another name for a snapshot transaction.**

## 11. MongoDB Lab: One Transaction Observing Stale State

Use `mongosh` and a scratch database `nosql_isolation_lab`.

> **Warning:** the seed script drops the `orders` collection in the lab database. Do not run on production data. The environment must support transactions.

### 11.1. Seed Data

```javascript
const lab = db.getSiblingDB("nosql_isolation_lab");

lab.orders.drop();

lab.orders.insertOne({
  _id: "order-01",
  tenantId: "tenant-a",
  status: "PENDING",
  total: 100000,
  version: 1
});
```

### 11.2. Session A Reads with Snapshot

```javascript
const conn = db.getMongo();
const sessionA = conn.startSession({ causalConsistency: false });

sessionA.startTransaction({
  readConcern: { level: "snapshot" },
  writeConcern: { w: "majority" }
});

const dbA = sessionA.getDatabase("nosql_isolation_lab");

const first = dbA.orders.findOne({ _id: "order-01" });

print("A first:", first.status);
// Expected output: PENDING
```

The first read anchors A in a snapshot view appropriate for the test.

### 11.3. Session B Updates and Commits Independently

```javascript
const sessionB = conn.startSession({ causalConsistency: false });
const dbB = sessionB.getDatabase("nosql_isolation_lab");

const updateB = dbB.orders.updateOne(
  {
    _id: "order-01",
    status: "PENDING"
  },
  {
    $set: { status: "PAID" },
    $inc: { version: 1 }
  },
  {
    writeConcern: { w: "majority" }
  }
);

print("B modified:", updateB.modifiedCount);

print(
  "B current:",
  dbB.orders.findOne({ _id: "order-01" }).status
);
// Expected output: PAID
```

### 11.4. A Reads Again Inside Its Own Snapshot

```javascript
const second = dbA.orders.findOne({ _id: "order-01" });

print("A second:", second.status);
// Expected output: PENDING

sessionA.commitTransaction();

sessionA.endSession();
sessionB.endSession();

print(
  "New read:",
  lab.orders.findOne({ _id: "order-01" }).status
);
// Expected output: PAID
```

**Observation:** B committed a new value, yet transaction A continues reading the older version from A's snapshot. Once A finishes, a fresh read observes `PAID`.

This example tests **snapshot visibility**, not performance benchmarks or power-loss durability.

## 12. MongoDB Lab: Read-Your-Writes

Reset the document to baseline:

```javascript
lab.orders.updateOne(
  { _id: "order-01" },
  {
    $set: { status: "PENDING", version: 1 }
  }
);
```

Open session C:

```javascript
const sessionC = conn.startSession({ causalConsistency: false });

sessionC.startTransaction({
  readConcern: { level: "snapshot" },
  writeConcern: { w: "majority" }
});

const dbC = sessionC.getDatabase("nosql_isolation_lab");

print(
  "Before:",
  dbC.orders.findOne({ _id: "order-01" }).status
);

dbC.orders.updateOne(
  { _id: "order-01", status: "PENDING" },
  {
    $set: { status: "APPROVED" },
    $inc: { version: 1 }
  }
);

print(
  "After own write:",
  dbC.orders.findOne({ _id: "order-01" }).status
);
// Expected output: APPROVED

sessionC.commitTransaction();
sessionC.endSession();
```

`APPROVED` appears in **C's own read before commit**. That does not mean other sessions can read C's uncommitted change.

## 13. MongoDB Lab: Two Doctors and Write Skew

### 13.1. Seed Data

```javascript
lab.doctors.drop();

lab.doctors.insertMany([
  { _id: "doctor-A", shiftId: "night-01", onCall: true },
  { _id: "doctor-B", shiftId: "night-01", onCall: true }
]);
```

Rule: **at least one doctor with `onCall=true` must remain on shift `night-01`**.

### 13.2. Both Transactions Read Before Writing

```javascript
const sa = conn.startSession({ causalConsistency: false });
const sb = conn.startSession({ causalConsistency: false });

sa.startTransaction({
  readConcern: { level: "snapshot" },
  writeConcern: { w: "majority" }
});

sb.startTransaction({
  readConcern: { level: "snapshot" },
  writeConcern: { w: "majority" }
});

const da = sa.getDatabase("nosql_isolation_lab");
const dbb = sb.getDatabase("nosql_isolation_lab");

const seenA = da.doctors.find({
  shiftId: "night-01",
  onCall: true
}).toArray();

const seenB = dbb.doctors.find({
  shiftId: "night-01",
  onCall: true
}).toArray();

print("A sees:", seenA.length);
print("B sees:", seenB.length);
// Expected output: both A and B see 2.
```

### 13.3. Each Transaction Writes a Different Document

```javascript
if (seenA.length >= 2) {
  da.doctors.updateOne(
    { _id: "doctor-A", onCall: true },
    { $set: { onCall: false } }
  );
}

if (seenB.length >= 2) {
  dbb.doctors.updateOne(
    { _id: "doctor-B", onCall: true },
    { $set: { onCall: false } }
  );
}
```

### 13.4. Commit and Verify

```javascript
try {
  sa.commitTransaction();
  sb.commitTransaction();
} catch (error) {
  print("One transaction may abort:", error.message);
  try { sa.abortTransaction(); } catch (_) {}
  try { sb.abortTransaction(); } catch (_) {}
} finally {
  sa.endSession();
  sb.endSession();
}

printjson(
  lab.doctors.find({ shiftId: "night-01" })
    .sort({ _id: 1 })
    .toArray()
);
```

Under a snapshot isolation schedule **allowing both transactions to commit** because they modify disjoint documents, the final data can become:

```json
[
  { "_id": "doctor-A", "shiftId": "night-01", "onCall": false },
  { "_id": "doctor-B", "shiftId": "night-01", "onCall": false }
]
```

This is **write skew**: each transaction had a consistent view, yet together they violated the global invariant after commit.

**There is no guarantee every run on every deployment produces this exact result.** Engines, resource contention, and scheduling may abort one transaction. In production, never rely on checking `seen.length >= 2` on a snapshot and updating independent documents without an invariant-enforcement mechanism.

## 14. When a Transaction Hits a Write Conflict

Another schedule:

```text
A reads order.status=PENDING in an older snapshot.
B updates the same order to PAID and commits.
A still reads PENDING in its snapshot.
A tries to update that exact order.
```

A can encounter a **write conflict**. Hence:

- A snapshot allows **re-reading an older state**.
- A snapshot does not allow **overwriting a newer state arbitrarily**.
- On abort, you must **re-read and recompute logic** inside a fresh transaction.

If an application catches the error, drops the transaction, and writes outside the transaction using stale snapshot data, it defeats the very protection isolation was meant to provide.

## 15. Long Transactions and Snapshot Retention Cost

Suppose A holds a snapshot open for 15 minutes while tens of thousands of updates occur. To let A keep reading the older version, the MVCC engine may have to retain many versions no longer needed by newer readers.

Risks:

- Consumes memory and history storage.
- Slows down garbage collection of old versions.
- Increases conflicts when the old transaction eventually writes.
- Increases runtime, lock waits, or timeouts.
- Can hit errors when snapshots exceed the product's history window limit.

A typical design should follow:

```text
Prepare request outside transaction
    |
    v
BEGIN
    |
    v
Read minimal dataset
    |
    v
Check constraints
    |
    v
Write changes requiring atomicity
    |
    v
COMMIT early
```

Never hold a transaction open waiting for user confirmation, large file uploads, external API calls, or long background jobs without a specific reason and mechanism.

## 16. Transaction Retries and Unknown Commit Results

In engines with optimistic concurrency, transactions can abort due to write conflicts. Drivers may offer retry helpers; each retry must **re-read data from a fresh snapshot**, re-check conditions, and re-write if valid.

Conceptual pattern using a MongoDB session:

```javascript
const session = conn.startSession();

try {
  session.withTransaction(
    () => {
      const txDb = session.getDatabase("nosql_isolation_lab");

      const current = txDb.orders.findOne({
        _id: "order-01"
      });

      if (!current || current.status !== "PENDING") {
        throw new Error("Order not eligible");
      }

      txDb.orders.updateOne(
        {
          _id: "order-01",
          status: "PENDING"
        },
        {
          $set: { status: "PAID" }
        }
      );
    },
    {
      readConcern: { level: "snapshot" },
      writeConcern: { w: "majority" }
    }
  );
} finally {
  session.endSession();
}
```

This illustrates the boundary; production code must handle transaction errors, unknown commit outcomes, and version/driver APIs thoroughly.

### 16.1. Never Invoke External Side Effects Inside Retryable Callbacks

```text
Transaction callback:
  UPDATE order
  CALL payment gateway
  SEND email

Conflict occurs -> callback may re-run
=> payment/email can be triggered twice.
```

A MongoDB transaction **cannot roll back** a request already sent to a payment gateway or email provider.

A common pattern:

1. The transaction writes business data and an **outbox event** within the supported atomic boundary.
2. Post-commit, a worker reads the event and calls external systems.
3. Each consumer uses an **`operationId`/idempotency key** to tolerate retries.
4. Delivery and reconciliation states are tracked independently.

Outboxes help cross-system consistency, **without automatically turning snapshot isolation into serializability**.

### 16.2. Commit Errors Do Not Mean the Transaction Aborted

A client may send commit and lose the response. Retrying the business operation with a new operation ID risks applying it twice.

Distinguish an **unknown commit result** from a definitive transaction failure, using driver commit-retry/reconciliation support and a stable business operation ID.

## 17. Isolation Does Not Automatically Extend to Caches and Search

A transaction may group two operations in MongoDB:

```text
MongoDB transaction:
  UPDATE products
  INSERT orders
```

Yet related systems may include:

```text
MongoDB committed state
    |
    +--> Redis cache: may still hold stale data
    +--> Search index: updated asynchronously
    +--> Event broker: event may still be queued
    +--> Analytics: processed in batches
```

A MongoDB transaction does not automatically make Redis, search, and message brokers commit together or share a snapshot.

If access to a product was revoked, a stale cache continuing to serve content is a severe risk. You need outboxes, CDC, invalidation/suppression, read-path authorization checks, or other mechanisms fitting requirements.

**Transaction isolation inside one database** and **eventual consistency across read models** are two axes that must be designed separately.

## 18. Replica Consistency Differs from Snapshot Isolation

| Concept | Meaning |
| --- | --- |
| **Read-your-writes in a transaction** | Transaction sees its own writes |
| **Read-after-write across requests** | Does a client reading after a write see that write? |
| **Causal consistency** | Preserves causal ordering of operations within supported scope |
| **Monotonic reads** | Client never sees data move backward in time under chosen model |
| **Snapshot isolation** | Transaction reads observe a consistent snapshot |
| **Durability** | Committed data survives failures within fault model |
| **Replica consistency level** | Which replicas acknowledge/serve reads per system protocol |

A client writing to primary and reading from a lagging secondary can observe stale data, even after the write transaction committed.

Achieving read-after-write may require choosing suitable read preferences, sessions, causal consistency, or read concerns. **Increasing isolation inside a transaction does not make every replica update instantaneously.**

## 19. Other NoSQL Systems Have Different Transaction Semantics

### 19.1. MongoDB

- Modifying **a single document** is atomic.
- Multi-document transactions are supported in compatible deployments.
- Offers `readConcern: "snapshot"` and conflict detection.
- Do not assume snapshot transactions automatically equal serializable.

### 19.2. DynamoDB

- Conditional writes protect item versions and states.
- Provides `TransactWriteItems` and `TransactGetItems` with dedicated transaction scopes/limits.
- `BatchWriteItem` **is not a batch-wide transaction**.
- Inspect isolation guarantees between transactional APIs and single-item operations.

### 19.3. Redis

- `WATCH` and `MULTI/EXEC` support optimistic concurrency for certain workflows.
- Not a long multi-statement MVCC snapshot model like MongoDB.
- `EXEC` has its own semantics and does not arbitrarily roll back already-executed commands if one command raises a runtime error.

Conceptual Redis example:

```redis
WATCH inventory:item-1
GET inventory:item-1
MULTI
DECR inventory:item-1
EXEC
```

The application must still check stock conditions and handle `EXEC` failing when the watched key changes. Never treat this snippet alone as a complete solution against negative stock.

### 19.4. Cassandra

- Uses consistency levels, timestamps, and transaction models distinct from document databases.
- **Lightweight transactions (LWT)** support conditional operations within product-defined scopes.
- CQL `BEGIN BATCH` **does not create a serializable multi-partition transaction** like SQL transactions.
- Never extrapolate LWT guarantees to ordinary CQL writes.

### 19.5. Other Graph / Document Stores

Each system may restrict transactions by document, partition, shard, or cluster. Determine:

- When is the read timestamp acquired?
- Can uncommitted data be read?
- Is read-your-writes supported?
- How are conflicts detected when updating the same document?
- Are predicate/range constraints protected?
- Is serializability offered within that scope?

Never see the word **transaction** and infer every guarantee at once.

## 20. Choosing Based on Business Requirements

| Problem | Risk | Approach Worth Considering |
| --- | --- | --- |
| Public listing | New updates may arrive late | Read concern / replica matching SLO |
| Multi-document report | Read skew | Consistent snapshot |
| Deducting stock for one SKU | Lost updates, negative stock | Atomic conditional update |
| Order alongside ledger | Partial commit | Appropriately scoped transaction |
| At least one doctor on call | Write skew | Shared guard, single-document model, or serializable |
| At most 10 pending orders | Predicate constraint | Quota document, conditional counter, or serializable |
| Write then read secondary | Replica lag | Read-after-write / causal routing |
| Cache / search after update | Stale projection | Outbox / invalidation and lag monitoring |
| Multi-minute workflow | Long transactions, timeouts | Reservations / sagas / idempotency |
| Payments | Duplicate retries, audits, durability | Operation IDs, ledgers, transactions, and verification |

You do not need the strongest isolation on every request. Stronger isolation can increase conflicts, aborts, retries, and latency. Find **the level matching your invariant** and structure data so atomic boundaries stay small and verifiable.

## 21. Designing Concurrency Experiments

A unit test running T1 then T2 sequentially misses many anomalies. You need coordinated execution schedules.

| Test | Simulated Schedule | Observation Target |
| --- | --- | --- |
| I1 | A reads, B commits, A reads again | Non-repeatable read |
| I2 | A queries range, B inserts, A queries again | Phantom |
| I3 | Two writers modify the same document | Lost update / write conflict |
| I4 | Two writers modify different documents from a shared constraint | Write skew |
| I5 | A updates then reads itself inside transaction | Read-your-writes |
| I6 | B reads while A is uncommitted | Dirty read |
| I7 | A commits, client reads secondary | Read-after-write |
| I8 | A holds snapshot long while many writers update | Snapshot age / resource pressure |
| I9 | Response lost at commit | Unknown result |
| I10 | Transaction callback retries with external call | Duplicate side effect |

### 21.1. Barriers in Write-Skew Tests

```text
T1: BEGIN -> READ doctors ------ BARRIER -> WRITE A -> COMMIT
T2: BEGIN -> READ doctors ------ BARRIER -> WRITE B -> COMMIT
```

Both transactions must read the initial snapshot before starting writes to reproduce the critical schedule.

If T1 finishes before T2 reads, T2 sees the updated state and will not trigger the bug. Never treat a passing sequential test as proof against write skew.

### 21.2. Checking Final Invariants

Beyond transaction commit/abort counts, check:

- Is at least one doctor still on call?
- Is any stock negative?
- Was the order quota exceeded?
- Was any logical payment applied twice?
- Do retries re-read a fresh snapshot and re-evaluate?
- Do search/caches serve unauthorized data after commit?

An unexpected conflict abort **does not prove the entire isolation level is serializable**. Rely on documented guarantees and test multiple schedules.

## 22. Observing Isolation in Operations

| Metric | Purpose |
| --- | --- |
| Transaction latency p50/p95/p99 | Transaction latency |
| Commit/abort counts | Completed vs. aborted transactions |
| Write conflict rate | Contention on hot keys/guards |
| Retry attempts | Retry storm risk |
| Snapshot age | Transactions holding old history too long |
| History/cache pressure | MVCC overhead |
| Lock wait / timeout | Concurrency bottlenecks |
| Replica / read lag | Impact on read-after-write |
| Unknown commit outcomes | Reconciliation workload |
| Invariant violations | Actual business discrepancies |

Some aborts are **a data-protection mechanism**, not bugs to silence by turning off checks. However, high abort rates or unbounded retries can signal overly wide transaction boundaries, hot keys, or a mismatched concurrency model.

## 23. Common Misconceptions

### 23.1. “Having transactions means serializable by default”

No. Transactions may provide a weaker isolation level.

### 23.2. “Snapshots always reflect the latest data”

No. A snapshot is a consistent point-in-time view, which may be stale.

### 23.3. “Inside a transaction you cannot read your own uncommitted writes”

Incorrect for common transaction semantics. Transactions normally see **their own writes**.

### 23.4. “No phantoms means no write skew”

False. Snapshots can prevent phantoms yet still violate multi-document invariants.

### 23.5. “A write conflict is an error you can catch and bypass outside the transaction”

False. It is often the guard preventing writes from a stale snapshot. Retry properly at the transaction boundary.

### 23.6. “Read concern `majority` gives a fixed snapshot across multiple requests”

Not by default. The durability level of read data and a stable multi-statement view are two different things.

### 23.7. “MongoDB transactions roll back external emails and payments”

False. Use outboxes and idempotency for external side effects.

### 23.8. “Longer transactions are safer”

No. Long-running transactions increase MVCC overhead, conflicts, and timeouts.

### 23.9. “Serializable, linearizable, and strict serializable are the same”

No. They impose different requirements on transaction schedules and real-time ordering.

### 23.10. “Every NoSQL database implements isolation identically”

No. Key, document, partition, shard, and API semantics vary across products.

## 24. Practice Exercises

### Exercise 1: Reading an Older Value

A reads `price=100`, B commits `price=200`, and A reads again and still sees 100. Can this be valid?

**Hint:** Yes, when A holds a snapshot taken before B's commit.

### Exercise 2: Non-Repeatable Read

A reads `price=100`, B commits `price=200`, and A reads again and gets 200 inside the same transaction. What phenomenon is this?

**Hint:** Non-repeatable read.

### Exercise 3: Phantom

A counts 3 PENDING orders, B inserts a PENDING order and commits, and A counts again and gets 4. What is this?

**Hint:** Phantom read.

### Exercise 4: Lost Update

Two clients both read `stock=10` and both write `stock=9`, even though two decrements were needed. How do you fix this?

**Hint:** Atomic `$inc` with a stock condition, or optimistic locking by version.

### Exercise 5: Read-Your-Writes

A updates `status` to `APPROVED` inside a transaction, has not committed yet, and reads it again. Can A see `APPROVED`?

**Hint:** Yes, under transactional read-your-writes semantics.

### Exercise 6: Write Skew

Two doctors are on call, and two transactions each take one doctor off call based on the initial snapshot. Why can this break the invariant?

**Hint:** The two transactions update two different documents, avoiding a direct write-write conflict.

### Exercise 7: Shared Guard

If every transaction must update `shift-guard-night-01`, how does that help?

**Hint:** Turns competing decisions into contention on a single write target or version, forcing retries and re-checks.

### Exercise 8: Majority and Snapshot

Two independent read commands both use `readConcern: "majority"`. Can you assume they share the same snapshot?

**Hint:** No. An explicit snapshot/transaction mechanism is required.

### Exercise 9: Replica Lag

A client writes to primary, reads from secondary, and sees stale state. Is changing only the write transaction's isolation sufficient?

**Hint:** No. Check read preference, read-after-write/causal consistency, and replication lag.

### Exercise 10: Retrying Callbacks

A transaction callback calls a payment gateway and then gets retried. Main risk?

**Hint:** Payment is charged twice. Use an operation ID and idempotency/outbox.

### Exercise 11: Serializable and Real Time

Is a schedule equivalent to a serial order—but violating real-time ordering—automatically strictly serializable?

**Hint:** No. Strict serializability adds the real-time ordering requirement.

### Exercise 12: MongoDB Standalone

Why might the multi-document transaction lab fail on a default standalone `mongod`?

**Hint:** Requires a deployment supporting transactions, such as a replica set or compatible sharded cluster.

### Exercise 13: Long Snapshot

A transaction holds a snapshot for 20 minutes while many writers update data. What are the risks?

**Hint:** History retention, stale snapshots, write conflicts, timeouts, and heavy resource consumption.

### Exercise 14: Testing Write Skew

Why does running T1 to completion before starting T2 fail to reproduce write skew?

**Hint:** T2 sees T1's post-commit state. Use a barrier so both read the initial snapshot before writing.

## 25. Checklist for Applying Isolation in a NoSQL Model

Before adopting transactions, answer in order:

1. Does the **business invariant** span one document, multiple documents, or multiple systems?
2. Up to what scope does the engine guarantee atomicity?
3. What is the isolation level; is snapshot or serializable available?
4. When is the snapshot / read timestamp established?
5. Does the transaction provide read-your-writes?
6. Can dirty reads, non-repeatable reads, phantoms, lost updates, or write skew occur?
7. Are conflicts detected only on write targets or also on read predicates?
8. Can an atomic conditional update replace a larger transaction?
9. Do we need a shared guard, versioning, or a reservation protocol?
10. Upon abort, does the application recompute its decision from a fresh snapshot?
11. On an unknown commit result, is there an operation ID to reconcile?
12. Are caches, search, replicas, or external APIs sitting **outside** the transaction?
13. Do read concern, write concern, and durability meet requirements?
14. Could long-held transactions cause history pressure or retry storms?
15. Do concurrency tests exercise the right schedules and verify final invariants?

**Conclusion:** Isolation defines what data a transaction is allowed to observe and which concurrent read/write schedules are permitted. **Snapshots** give reads a consistent view, though that view can be stale; **MVCC** is a common mechanism for implementing multiple versions; **read-your-writes** lets a transaction see its own changes. Crucially, **snapshot isolation does not automatically prevent write skew or protect all multi-document invariants**. Sound design combines the right isolation level, conditional writes, guards or serializability where needed, safe transaction retries, and a clear distinction between **isolation, replica consistency, and durability**.
