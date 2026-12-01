# Distinguishing Replica Consistency from ACID Business Consistency

In a distributed NoSQL system, the term **“consistency”** is commonly used to talk about two **different** problems:

1. **Replica consistency:** when data is stored across multiple nodes/replicas, **which node has seen which version, in what order, and at what time**?
2. **ACID Consistency:** after a valid transaction, **does the data state continue to satisfy business constraints and invariants**?

For example, a customer updates their shipping address, yet the next page load reads from a lagging replica and still returns the old address. That is primarily a problem of **data visibility across replicas**. By contrast, two users book the last seat on a trip simultaneously, and the system confirms both bookings even though only one seat remained: that is a **business invariant** problem. Adding more replicas or switching a query to “majority read” will not automatically fix every booking bug.

Both meanings of consistency appear side by side in NoSQL because an application typically has **multiple replicas, multiple documents, multiple requests, and multiple services**. Understanding each axis helps select appropriate read/write concerns, isolation, transactions, conditional writes, and verification strategies.

This lesson builds that mental model using shopping cart, inventory, reservation, and ledger examples, demonstrating with MongoDB while contrasting DynamoDB, Cassandra, and Redis. The goal is not to find one “strongest consistency” setting for every case, but to **pinpoint the exact correctness conditions the business needs**.

---

## 1. Two “Consistency” Questions to Separate from the Start

| Criterion | Replica Consistency | ACID Business Consistency |
| --- | --- | --- |
| **Main question** | Do replicas observe the same version/write order? | Does data satisfy business rules after a transaction? |
| **Objects** | Nodes, replicas, versions, client sessions, read/write order | Documents, orders, accounts, inventory, unique keys, relationships |
| **Failure example** | Name was just updated, yet secondary returns old name | 11 tickets sold when only 10 seats existed |
| **Guarantee unit** | Can be per key, session, partition, request, or system-wide | Along the designed invariants and transaction boundaries |
| **Common mechanisms** | Replication protocol, quorum, read/write concern, session guarantees | Validation, unique/conditional write, transaction, isolation, guard, ledger |
| **Operational concerns** | Replication lag, stale reads, failover, rollback, read-after-write | Conflicts, constraint violations, write skew, business bugs, retries |
| **Desired outcome** | Ordered, sufficiently fresh reads/writes per contract | Every accepted state is valid according to business rules |

**Do not substitute one column for the other.** Choosing majority write concern changes replica acknowledgment behavior, yet **does not create a “remaining seats non-negative” condition**. Conversely, an atomic inventory update at the primary can protect seat count, yet **does not make every secondary see the change instantaneously**.

### 1.1. A Two-Axis Diagram

```mermaid
flowchart LR
    C[Client requests] --> P[Primary / leader]
    P --> R1[Replica 1]
    P --> R2[Replica 2]
    P --> M[Business state]
    M --> I{Satisfies invariants?}
    R1 --> V{Which version does client see?}
    R2 --> V
    I --> BI[ACID Consistency]
    V --> RC[Replica Consistency]
```

The **replica consistency** branch concerns replicas, read visibility, and observation order. The **ACID Consistency** branch concerns state validity when operations are accepted.

---

## 2. What Does “Consistency” in ACID Actually Mean?

ACID consists of four properties:

| Property | Meaning | Does Not Mean |
| --- | --- | --- |
| **Atomicity** | Changes in a transaction commit together or abort together within supported scope | Does not mean the transaction is automatically business-valid |
| **Consistency** | A valid transaction transitions a valid state to another valid state, preserving defined and enforced invariants | Does not mean all replicas look identical immediately |
| **Isolation** | How concurrent transactions observe/interact with one another | Does not mean every isolation level is serializable |
| **Durability** | After commit, data survives the promised failure classes | Does not mean every client immediately reads the new version |

In theoretical terms: if the state before a transaction satisfies the invariants and the transaction executes according to the required rules, the committed state must continue to satisfy them.

**Crucial condition:** the database **cannot guess all business rules by itself**. If the application fails to declare, check, or checks an invariant at the wrong time, invoking a transaction will not preserve that invariant automatically.

### 2.1. What Is a Business Invariant?

An *invariant* is a condition that must hold for every state accepted by the system at defined boundaries.

Examples:

- **Inventory:** `availableStock >= 0`.
- **Seat booking:** a seat belongs to at most one confirmed reservation.
- **Identity:** within the same tenant, two active accounts do not share the same normalized email if policy forbids it.
- **Ledger:** total Debit equals total Credit for a recorded journal entry.
- **Invoice:** total amount equals the sum of valid line items plus tax/fees per calculation rules.
- **Relationship:** an order is not confirmed if the required reservation does not exist.
- **State:** a `CANCELLED` order cannot transition directly to `SHIPPED` if the workflow forbids it.

Some invariants live inside **one document**; others span **multiple documents**, **multiple partitions**, or **multiple services**. Protection strategies therefore differ.

### 2.2. Who Enforces Invariants?

| Layer | Rules It Can Protect | Limitations |
| --- | --- | --- |
| Schema validator | Data types, required fields, certain intra-document constraints | Cannot protect arbitrary multi-document relationships |
| Unique index | Uniqueness of keys within index scope | Only protects the declared constraint |
| Atomic conditional update | Condition + update on a single record/document | Cannot inspect data in another collection |
| Transaction + proper isolation | Constraints across multiple changes within transaction scope | Snapshot isolation can still suffer write skew |
| Application/service logic | Domain-specific policies and state machines | Race-prone if using unguarded read-check-write |
| Ledger/reservation/outbox | Invariants and states for multi-step workflows | Requires designing retries, compensation, and reconciliation |

ACID Consistency is **a property of the entire transactional system and enforced rules**, not merely a configuration flag.

### 2.3. Even With a Transaction, Invalid Data Can Commit

Suppose a transaction executes:

```text
BEGIN
  Read remaining seats: 0
  INSERT booking(status=CONFIRMED)
COMMIT
```

If the transaction does not check `remainingSeats >= 1` or lacks an appropriate unique/conditional guard, the database may atomically and durably commit the insert, yet the state **violates business rules**.

Transactions **do not read the designer's mind**.

---

## 3. What Problem Does Replica Consistency Solve?

In a distributed system, an entity may reside on multiple nodes:

```text
                  Write: status=PAID
                           |
                           v
                     Primary (A)
                      status=PAID
                       /      \
           replication        replication
                    /          \
                   v            v
             Replica B       Replica C
             status=PAID     status=PENDING
                             (lagging behind)
```

If a request reads A or B, it sees `PAID`; reading C, it may see `PENDING`, depending on the read model and guarantee level. The data on C is not necessarily “corrupted”; it may simply **not have received the new update yet**.

Replica consistency examines:

1. **Ordering:** in what order do nodes apply writes?
2. **Visibility:** after a write completes, which reads are allowed to see an older version?
3. **Lag:** how long does a replica take to catch up?
4. **Failures:** if the primary dies, which records are visible to the new leader?
5. **Causality:** if operation B depends on A, can a client see B before A?
6. **Client view:** can a single client read “backward” from a newer version to an older one?

None of these questions **automatically contain the “non-negative seat count” invariant**.

### 3.1. Consistent Replicas Do Not Have to Be Identical at Every Instant

Under *eventual consistency*, replicas may temporarily diverge. Once no new updates occur, faults are resolved, and convergence conditions hold, they **converge toward the same state under the system's reconciliation rules**.

Convergence may require network connectivity to recover, repair/anti-entropy to complete, no unresolved conflicts, and an appropriate conflict resolution mechanism.

**Eventual consistency does not promise every read is fresh**, does not promise convergence within exactly N milliseconds unless the service defines an explicit SLO, and does not guarantee converged data is **business-valid**.

### 3.2. Linearizable Consistency: A Strong Observation Guarantee

A **linearizable** model requires every operation to appear to take effect at an atomic point between its start and completion, while respecting real-time order: if write W completed before read R began, R must reflect W or a later write in a valid history.

Example for a register/key:

```text
W: SET status=PAID -------- ACK
                              |
                              v
                          R starts
                          GET status
```

If operations on the key are genuinely **linearizable** within the promised scope, R must not return the stale value `PENDING` merely because the chosen replica lagged.

However, **linearizable reads/writes per key do not automatically turn a rule spanning two keys into a serializable transaction**. Protecting multi-object invariants remains a separate concern.

---

## 4. Common Replica Consistency Models

| Model | Core Idea | Typical Scenario |
| --- | --- | --- |
| **Eventual consistency** | Replicas may temporarily diverge and converge when conditions hold | Feeds, caches, data without immediate strict coupling |
| **Object-level strong/linearizable** | Reads guaranteed to observe completed writes in real-time order | Lock/lease state, data requiring immediate authoritative decisions |
| **Sequential consistency** | Operations appear in a shared order preserving per-client program order, without enforcing full real-time order | Theoretical distributed shared-memory model |
| **Causal consistency** | Causally related operations are seen in a consistent order | Comments must follow their parent post |
| **Read-your-writes (session)** | A client sees its own writes within the guaranteed scope | Editing a profile and refreshing |
| **Monotonic reads (session)** | A client never sees versions move “backward” across consecutive reads | Switching between replicas |
| **Monotonic writes (session)** | A single client's writes are applied in order | Sequential state updates |
| **Consistent prefix** | Reads never see effects while skipping part of a required prefix of write order | Observing ordered event streams |

Names may vary or may not exist as direct configuration flags across products. In particular, **“strong consistency”** is a broad phrase; accurate design requires checking the exact contract: linearizable, transactional, snapshot, bounded staleness, or another guarantee.

### 4.1. Causal Consistency vs. ACID Consistency

A client creates post P and then creates comment C referencing P. Causal consistency helps prevent valid observations from showing C without its causal prerequisite P, within the supported model scope.

However, if business rules forbid a suspended user from posting, causal consistency **does not enforce posting permissions**. The rule `user.status == ACTIVE` must still be verified and protected against races at the authoritative layer.

### 4.2. Read-Your-Writes vs. Transaction Read-Your-Writes

- **Session read-your-writes:** a user edits their profile, and the next read in the session sees the new value per the guarantee.
- **Transaction read-your-writes:** an open transaction reads uncommitted changes made by itself.

The two guarantees overlap in intuition, yet **differ in scope and execution rules**.

---

## 5. Four Combinations Highlighting the Two Independent Axes

To separate them clearly, evaluate both **whether replica data is fresh enough for requirements** and **whether committed state is business-valid**.

| | Business Invariants Valid | Business Invariants Violated |
| --- | --- | --- |
| **Replicas meet desired read consistency** | System satisfies both requirements | Replicas agree on a **wrong** state |
| **Replicas do not meet desired read consistency** | Source data may be valid, yet clients read **stale** data | Both stale/divergent reads and broken invariants |

### 5.1. Stale Replica, Valid Business State

- The primary executes an atomic conditional update decrementing stock from 2 to 1.
- A secondary has not caught up yet and still shows 2.
- A client reading the secondary sees 2—a stale value.
- If **every order placement decision** goes through a conditional update at the authoritative source, two valid bookings cannot exceed stock just because a display was stale.

Replicas can be **stale** while invariants remain protected on the write path.

### 5.2. Synchronized Replicas, Broken Business State

- Two requests both read a snapshot showing `doctor-A.onCall=true` and `doctor-B.onCall=true`.
- Each request takes one doctor off call, and both commit.
- After replication, **all nodes see A=false, B=false**.

Replicas may have completely converged, yet the business invariant **“at least one doctor on call” has been broken**.

### 5.3. Both Correct

- State transitions are validated via appropriate transactions/guards.
- Reads use the required freshness contract or session guarantee.
- Replicas/quorums meet observation requirements.
- Final invariants hold.

This is the target when the business needs both valid state and immediately fresh reads.

### 5.4. Both Broken

- A service writes an invalid stock count because a guard is missing.
- A read model also lags by several seconds.
- Users may see an old number; once synced, they see the new number, which is **still business-invalid**.

Simply reducing replication lag does not fix bugs on the write path.

---

## 6. Concrete Example: Out of Stock, Yet Page Still Shows “1 Left”

Suppose a product has `stock=1`. Clients A and B are both viewing the page.

```text
T=0: Primary stock=1, Secondary stock=1
T=1: A reads Secondary: stock=1
T=2: A places order via primary, stock 1 -> 0
T=3: Primary commits, Secondary has not received update yet
T=4: B reads Secondary: stock=1
T=5: B attempts to place order
```

There are two different designs.

### Design A: Check Inventory Where Writes Happen

B sends the request:

```javascript
db.products.updateOne(
  {
    _id: "sku-bike",
    stock: { $gte: 1 }
  },
  {
    $inc: { stock: -1 }
  }
);
```

Since A already set stock to 0, B fails to match the filter. Outcome: **B's screen was stale, yet no oversell occurs**.

### Design B: Trust the Displayed Value

Application B uses `stock=1` from the secondary and inserts a `CONFIRMED` order without a guard at the authoritative source. Outcome: orders can be confirmed beyond available stock.

In Design B, **a stale read exposed a flaw in the business protocol**: a critical decision relied on potentially stale data without re-verifying at commit time. Yet the root cause cannot be reliably fixed merely by “changing every read to majority” if concurrent races still exist.

**Proper pattern:** display reads may accept bounded staleness; operations mutating scarce resources require **atomic conditional writes or transactions protecting invariants**.

---

## 7. Why Can a System With Valid Data Return a “Broken-Looking” State?

Consider a total-assets invariant:

\[
A + B = 100
\]

Initially A=60, B=40. A valid transaction transfers 10 from A to B, committing A=50, B=50.

If the application reads A from the old version (60) and B from the new version (50), their sum is **110**.

```text
State S0:       A=60, B=40  -> Total=100
State S1:       A=50, B=50  -> Total=100

Client reads:   A from S0 (60)
                B from S1 (50)
                ----------------
                Observed total =110
```

**Both committed states are valid**, yet combining multiple reads from different points in time makes the displayed figures appear to violate the invariant.

This can be **read skew / fractured observation**—not proof that the write transaction broke conservation of total balance.

### 7.1. Separate Two Questions When Investigating

1. **Is the actual committed state at the source of truth valid?**
2. **Did the reads observe the same logical point in time?**

For reports that must aggregate multiple documents at a consistent point in time, a **snapshot read** or a consistently computed projection/ledger may be needed. Changing read concern alone does not guarantee **multiple separate queries** share the same snapshot.

### 7.2. Snapshots Do Not Guarantee Business Invariants Either

A snapshot gives a consistent view, yet it can be **a consistent view of an invalid state committed by another transaction** if the write path does not enforce invariants.

Snapshots solve consistency of **observation**, not automatic correctness of **write decisions**.

---

## 8. How Does ACID Isolation Relate to ACID Consistency?

These two ACID properties are distinct yet closely connected.

- **Consistency** is the goal: post-commit state satisfies invariants.
- **Isolation** provides concurrency guarantees so invariant checks are not subverted by races.
- **Atomicity** ensures partial mandatory changes do not commit alone.
- **Durability** ensures committed state survives promised failures.

### 8.1. An Atomic Transaction That Still Violates Invariants

For instance, a transaction updates price but forgets to update tax when rules require them to stay in sync. The engine atomically commits all statements **it was given**, but the application **omitted a required statement**.

Atomicity does not replace business logic.

### 8.2. Snapshot Isolation and Write Skew

Two doctors on call:

```text
T1 reads A=true, B=true
T2 reads A=true, B=true
T1 writes A=false
T2 writes B=false
Both T1 and T2 commit if no appropriate conflict blocks them
```

Both transactions see a consistent snapshot. They do not write the same document; mechanisms that only block write-write conflicts may miss **conflicts through the read set**.

Thus, having **snapshot isolation** does not automatically protect all multi-document invariants.

### 8.3. When Is Serializability Needed?

A serializable schedule is equivalent to running all of T1 before T2 or vice versa. If the logic “allow one doctor off only while another remains on call” is properly enforced, a valid serial schedule **cannot** end with both A and B off call.

Some engines support serializable transactions within specific scopes; others require designing a **guard document**, conditional writes, or domain coordination. Always rely on the engine's actual guarantees, not merely the word “transaction.”

---

## 9. What Determines Replica Consistency?

There are three main groups of factors.

### 9.1. Replication Protocol

- **Leader–follower:** writers usually send writes to a leader; followers receive changes afterward.
- **Multi-leader:** multiple nodes accept writes; conflict detection and convergence must be defined.
- **Leaderless / quorum-oriented:** multiple replicas participate in reads/writes; requires reconciliation, versioning, and conflict resolution policies.

A topology name alone does not tell whether every read is fresh. Leader–follower setups can serve stale reads from lagging followers; quorum systems can also return stale data if protocol and implementation conditions are insufficient.

### 9.2. Write Acknowledgment Level

Write concern / consistency level answers: **how many or what kind of replicas must acknowledge a write, and to what persistence stage?**

Distinguish between:

- Replica received data in RAM.
- Replica applied it in memory.
- Replica persisted it to journal/WAL per policy.
- Replica achieved majority acknowledgment or protocol commit.
- Read path is now able to surface that version.

Saying “two replicas ACKed” **does not tell you** whether both replicas fsynced or whether the business transaction is valid.

### 9.3. Read Level

Read concern / consistency level specifies which data a read may use, from which node, or across how many replicas it must verify.

Examples:

- Reading a nearby follower to reduce latency while accepting possible staleness.
- Reading the leader/primary with an appropriate policy.
- Reading via quorum or a linearizable model where supported by the product.
- Reading in a session with causal consistency to preserve read-your-writes under defined conditions.

**Read policies do not enforce “inventory non-negative.”** That constraint must be established on the write path and in transaction logic.

---

## 10. Quorums: The Intersection Formula Is Not a “Blanket Warranty”

In an idealized quorum model with \(N\) replicas, read quorum \(R\), and write quorum \(W\), the condition:

\[
R + W > N
\]

ensures that a read quorum and a write quorum **share at least one overlapping replica** within the assumed set configuration.

Example:

\[
N=3,\quad R=2,\quad W=2 \Rightarrow R+W=4>3
\]

However, do not conclude from this alone that the system is **automatically linearizable**, **writes can never be lost**, or **business invariants are protected**.

### 10.1. Why Quorum Intersection Alone Is Not Enough

To guarantee observing the latest version, you must also examine:

1. Which replicas actually belong to current membership.
2. Whether sloppy quorums, hinted handoffs, or dynamic reconfigurations occur.
3. Write ordering/versioning; whether the overlapping replica returns and prefers the right version.
4. How two concurrent writers can create conflicts.
5. Whether reads perform read repair or track an appropriate commit index.
6. How failover and journal durability behave.
7. Whether the system provides a valid linearization point.

**The formula is a set-intersection condition in a simplified model**, not a substitute for the product's consistency protocol documentation.

### 10.2. Quorums Do Not Understand Business Rules Either

Even if every read sees the latest value of a single key, two operations on **two different keys** can still break a sum invariant.

Quorums and per-key linearizability address **single-key value observation order**, not multi-key serializable transactions.

---

## 11. MongoDB Example: Read Concern and Write Concern

MongoDB commonly uses a replica set with one primary and multiple secondaries. Several concerns must be distinguished.

| Setting | General Effect | Does Not Automatically Guarantee |
| --- | --- | --- |
| `writeConcern: {w: 1}` | Receives primary acknowledgment per MongoDB semantics | Majority-committed durability or business invariant validity |
| `writeConcern: {w: "majority"}` | Requires majority acknowledgment suitable for the deployment | All secondaries updated instantaneously; all business rules valid |
| `readConcern: "local"` | Allows reading node state under local conditions | Majority-committed data |
| `readConcern: "majority"` | Reads data satisfying MongoDB's majority guarantee | Multiple queries outside a transaction sharing one snapshot |
| `readConcern: "snapshot"` | Reads a consistent snapshot within supported API scope | Default serializable transactions |
| `readConcern: "linearizable"` | Provides linearizable read guarantees within MongoDB's supported scope and prerequisites | Multi-document serializable transactions from a single read |
| `readPreference: "secondary"` | Routes eligible reads to secondaries | Secondaries always holding the latest value |

Always read documentation for your **running version and configuration**: journaling, default write concerns, topology, and read preference all affect exact guarantees.

### 11.1. Example of a Potentially Stale Read

Suppose the primary committed `status=PAID`, while a secondary still holds `PENDING`.

```javascript
// Illustrates read routing choices; requires a replica set.
const lab = db.getSiblingDB("nosql_consistency_lab");

// Writer requests majority acknowledgment.
lab.orders.updateOne(
  { _id: "order-01" },
  { $set: { status: "PAID" } },
  { writeConcern: { w: "majority" } }
);
```

Another client using secondary read preference may read a secondary that has not caught up yet under the chosen read concern. **Majority write acknowledgment does not mean every secondary updates at the exact same instant**.

Whether a read is stale depends on topology, replication schedule, and timing. Do not write tests **asserting a secondary must be stale**, because in a fast test environment it may already have caught up.

### 11.2. Majority Read Concern Is Not Automatically a Multi-Query Snapshot

Two reads outside a transaction:

```javascript
const one = lab.orders.findOne({ _id: "order-01" });

// Another writer may commit between the two reads.

const two = lab.orders.findOne({ _id: "order-01" });
```

Even when a read concern guarantees majority-committed data, two queries at different times **do not automatically share one snapshot**. To read multiple documents consistently at a single point in time, use an appropriate snapshot/transaction mechanism.

### 11.3. ACID Consistency Requires Guards on the Write Path

If business rules forbid negative quantities:

```javascript
lab.products.updateOne(
  {
    _id: "p1",
    availableStock: { $gte: 1 }
  },
  {
    $inc: { availableStock: -1 }
  },
  {
    writeConcern: { w: "majority" }
  }
);
```

**Two parts serve two purposes:**

- Filter `availableStock >= 1` plus single-document atomic update: protects **the local inventory invariant**.
- `writeConcern: "majority"`: specifies **the replica acknowledgment requirement**.

If you omit the filter and blindly run `$inc: -1` when stock=0, majority write concern will still happily acknowledge **a negative value**.

---

## 12. MongoDB Lab: Replicas Synchronized, Yet Logic Is Wrong

> **Environment:** use a dedicated test database. The seed commands below drop collections in the learning database; do not run on production.

### 12.1. Create Product and Inventory

```javascript
const lab = db.getSiblingDB("nosql_consistency_lab");

lab.products.drop();

lab.products.insertOne({
  _id: "p1",
  tenantId: "tenant-a",
  availableStock: 1,
  version: 1
});
```

### 12.2. Unguarded Write Operations

```javascript
lab.products.updateOne(
  { _id: "p1" },
  { $inc: { availableStock: -1 } },
  { writeConcern: { w: "majority" } }
);

lab.products.updateOne(
  { _id: "p1" },
  { $inc: { availableStock: -1 } },
  { writeConcern: { w: "majority" } }
);

printjson(lab.products.findOne({ _id: "p1" }));
```

The logical result can be `availableStock = -1`.

**Key lesson:** both operations may have been majority-acknowledged, and all replicas may eventually converge to `-1`. Replica consistency does not turn a negative number into a valid one.

### 12.3. Reset Data to Test State

```javascript
lab.products.updateOne(
  { _id: "p1" },
  {
    $set: { availableStock: 1, version: 1 }
  }
);
```

### 12.4. Atomic Guard Prevents Negative Stock

```javascript
function reserveOne(productId) {
  return lab.products.updateOne(
    {
      _id: productId,
      tenantId: "tenant-a",
      availableStock: { $gte: 1 }
    },
    {
      $inc: {
        availableStock: -1,
        version: 1
      }
    },
    {
      writeConcern: { w: "majority" }
    }
  );
}

const first = reserveOne("p1");
const second = reserveOne("p1");

printjson({
  firstMatched: first.matchedCount,
  secondMatched: second.matchedCount,
  product: lab.products.findOne({ _id: "p1" })
});
```

In sequential execution, the first matches 1 document and the second matches 0; stock ends at 0, never negative.

When two requests run concurrently, the atomic conditional update on **the same document** also protects the non-negative stock invariant under MongoDB semantics. However, **non-idempotent retries** of an order request still require an operation ID or separate transaction/protocol: if a client times out after reserving one unit, it must not blindly retry as a brand-new order.

### 12.5. Invariants Still Depend on Business Rules

Keeping stock non-negative is necessary but insufficient for a complete ordering system. You may also need:

- At most one reservation per `orderId`.
- No double payment.
- No stock decrement if an order was cancelled before reservation.
- Restoring stock exactly once upon reservation cancellation.
- Synchronizing history and reporting per rules.

These can span **multiple documents** and require transactions, unique keys, and idempotency.

---

## 13. MongoDB Lab: Write Skew and Multi-Document Invariants

A system may use multi-document transactions with snapshot isolation. Snapshots provide a **consistent view**, yet do not automatically block all forms of write skew.

### 13.1. Two Doctors on Call

```javascript
lab.doctors.drop();

lab.doctors.insertMany([
  { _id: "doctor-A", shiftId: "night-01", onCall: true },
  { _id: "doctor-B", shiftId: "night-01", onCall: true }
]);
```

Rule: shift `night-01` must always have at least one doctor on call.

### 13.2. Two Sessions Read the Same Logical Snapshot

This example uses `mongosh` against a **replica set or sharded cluster supporting transactions**, not a default standalone `mongod`.

```javascript
const conn = db.getMongo();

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

const da = sa.getDatabase("nosql_consistency_lab");
const dbb = sb.getDatabase("nosql_consistency_lab");

const seenA = da.doctors.find({
  shiftId: "night-01",
  onCall: true
}).toArray();

const seenB = dbb.doctors.find({
  shiftId: "night-01",
  onCall: true
}).toArray();

print("Session A sees", seenA.length);
print("Session B sees", seenB.length);
```

Both sessions read `2` before writing. Each relies on the condition “another doctor remains on call.”

### 13.3. Two Sessions Modify Different Documents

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

If both transactions can commit without another conflict blocking them, the result leaves nobody on call.

```javascript
try {
  sa.commitTransaction();
  sb.commitTransaction();
} catch (error) {
  print("One transaction aborted/conflicted:", error.message);
  try { sa.abortTransaction(); } catch (_) {}
  try { sb.abortTransaction(); } catch (_) {}
} finally {
  sa.endSession();
  sb.endSession();
}

printjson(
  lab.doctors.find({ shiftId: "night-01" }).toArray()
);
```

**Important note:** this scenario illustrates what snapshot isolation can allow, without guaranteeing both always commit in every run. Testing true concurrent schedules requires barriers/concurrency control; one run aborting due to execution timing does not prove the system guarantees serializability for every workload.

### 13.4. Why Majority Write Concern Does Not Fix Write Skew

Even if every transaction requests majority commit, **majority only specifies a protocol acknowledgment level**. It does not make the database automatically enforce the predicate `count(onCall=true)>=1` across all doctor documents.

**The bug is missing invariant protection between the two transactions, not missing replicas.**

---

## 14. Protecting Multi-Document Invariants: Four Design Approaches

### 14.1. Co-Locate State Into One Document

If the shift has few people and manageable contention:

```json
{
  "_id": "night-01",
  "onCallDoctors": ["doctor-A", "doctor-B"],
  "version": 7
}
```

Every operation modifying the shift updates **the same document**, conditioned on at least one doctor remaining in the list after the update. Because MongoDB provides single-document atomicity, this can be a sound protection boundary.

Trade-off: the document may become a hot key; conditional updates and conflict handling are still required.

### 14.2. Shared Guard/Version Document

Keep doctor documents separate, yet require every transaction altering the shift to **write a guard document**:

```json
{
  "_id": "shift-guard-night-01",
  "revision": 12
}
```

Two transactions both relying on revision 12 and both writing the guard will collide or fail the version condition under engine semantics. The aborted transaction must re-read state and re-check the invariant before retrying.

**Simply reading a guard is not enough** without a write/lock/condition mechanism forcing competing decisions to be detected.

### 14.3. Serializable Transactions

If the database provides serializable isolation across the exact constraint scope, you can request it and handle transaction aborts/retries.

Do not assume “supports transactions” equals **serializable**. Documentation may only guarantee snapshot isolation or per-partition conditional atomicity.

### 14.4. Reservation or Coordinator Service

A booking app can use a `reservation` with a unique key `(tripId, seatId)` or a single allocator for the trip. Conflicting conditions are enforced on the write path instead of relying solely on a “seat available” query.

For scarce resources, **turning the invariant into an enforceable constraint** is generally far more reliable than broadly increasing replica consistency.

---

## 15. What Does a Unique Index Protect That Replication Does Not?

Consider a seat booking collection:

```json
{
  "_id": "reservation-01",
  "tripId": "trip-A",
  "seatId": "S12",
  "status": "CONFIRMED"
}
```

If business rules forbid two confirmed reservations for the same `(tripId, seatId)`, an enforceable constraint is needed.

MongoDB can use a **unique partial index** for reservations in seat-occupying states:

```javascript
db.reservations.createIndex(
  {
    tripId: 1,
    seatId: 1
  },
  {
    unique: true,
    partialFilterExpression: {
      status: "CONFIRMED"
    }
  }
);
```

When a reservation transitions into `CONFIRMED`, the system enforces uniqueness within the index scope.

**Do not just query beforehand:** two clients both run `findOne({tripId,seatId})`, both see “nobody booked it,” and both insert. Even if both read from the primary with strong guarantees, a race still exists between **read and insert** without a unique constraint or atomic operation.

### 15.1. Limits of a Unique Index

An index only protects what it declares. You may also need to check:

- Does seat `S12` actually exist on this trip?
- Has the seat been disabled or placed under maintenance?
- Does an expired reservation still block the seat?
- Is `HELD` allowed to overlap with `CONFIRMED`?
- Is the tenant/trip scope set correctly?
- Is payment tied to the exact reservation ID?

Other invariants require their own data guards and protocols.

---

## 16. Ledger: Example of Business Constraints That Cannot Be Inferred from Replica Count

A transaction transferring 100 units from A to B must maintain:

\[
A_{\text{after}} + B_{\text{after}}
=
A_{\text{before}} + B_{\text{before}}
\]

Meanwhile, in double-entry bookkeeping:

\[
\sum \text{Debit} = \sum \text{Credit}
\]

for every posted journal entry per system rules.

### 16.1. An Incomplete Transaction Design

```text
BEGIN
    UPDATE account A: balance -= 100
COMMIT
```

If the application forgets to credit B, the transaction can atomically commit that single operation. **Replicating that transaction to five nodes merely produces five copies of the same wrong result**.

### 16.2. A Transaction Updating Both Accounts Still Needs Guards

```text
BEGIN
    READ A.balance
    IF A.balance >= 100:
        UPDATE A.balance -= 100
        UPDATE B.balance += 100
COMMIT
```

In practice you need:

- Isolation/locking/conditional writes preventing concurrent transfers from racing.
- An idempotency key so one transfer is never applied twice on retry.
- Appropriate atomicity scope when A and B are two documents.
- Rules for non-negative balances, currency, precision, and rounding.
- Ledger/audit trails for reconciliation.

**Atomicity + isolation + correct logic** together protect business correctness. **Replication** serves fault tolerance and contract visibility; it does not replace transfer logic.

### 16.3. Ledger Reads Can Still Skew Even When Commits Are Valid

If a dashboard reads A's balance from an older replica and B's from a newer replica, the displayed total can temporarily be wrong. For consistent reporting, use a snapshot or a consistently computed projection/ledger.

This illustrates three separate dimensions:

1. Was the transfer transaction itself valid?
2. Is that transaction durable and acknowledged by which replicas?
3. Did the dashboard read from a single consistent snapshot?

---

## 17. Which Use Cases Fit Eventual Consistency?

Not every invariant requires identical instantaneous state across all replicas.

### 17.1. Data That Typically Tolerates Lag

- Statistical like counts or view counts.
- Periodically refreshed leaderboards.
- Search indexes and autocomplete lagging by a few seconds when product policy accepts it.
- Cached product descriptions that do not determine final inventory.
- Analytics and non-real-time reports.

In these scenarios, a stale replica may affect UX, yet does not necessarily break **invariants enforced on the write path**.

### 17.2. Decisions That Usually Need Stronger Protection

- Decrementing inventory, allocating a unique seat.
- Money transfers, ledger posting, preventing double charges.
- Revoking access permissions or locking accounts.
- Issuing unique identifiers.
- Consuming scarce quotas.
- Legal/business states that must not revert illegitimately.

Not every read needs to be linearizable; however, **decision and commit points** need strong enough guarantees to protect the rules.

### 17.3. Is “Eventually Right” Good Enough?

Some discrepancies are temporarily tolerable, such as a post's like count updating slightly late. Yet you cannot cite eventual consistency to permit **two people being assigned the same unique seat** when the product promised exclusive ownership.

Distinguish between:

- **Data convergence:** replicas eventually agree on the same state.
- **Business validity:** the final state satisfies product constraints.
- **Real-world side effects:** a seat was issued, goods shipped, money moved; an automatic “merge” may not undo real-world consequences.

---

## 18. CRDTs and Convergence Do Not Automatically Protect Every Invariant

Some systems use **Conflict-free Replicated Data Types (CRDTs)** or merge strategies so concurrent updates converge cleanly.

For example, a counter can allow multiple replicas to increment without losing increments when properly merged. That works well for view counts or metrics that tolerate eventual visibility.

Yet if the counter represents **remaining seats** and the invariant is **never negative**, letting each replica decrement independently and merge later can cause **over-allocation** before convergence.

Protecting hard limits may require:

- **Escrow/bounded counters** allocating consumption budgets across replicas.
- A central coordinator granting rights.
- Bounded reservation tokens.
- Transactions or conditional writes against an authoritative source.

**A convergent merge operation does not automatically make every business rule conflict-free.**

### 18.1. Designing Invariants by Data Semantics

| Data Type | Does Independent Merge/Convergence Fit Easily? | Additional Needs |
| --- | --- | --- |
| View counts | Usually yes | Deduplication, event IDs |
| Tag sets | Possible | Concurrent add/remove semantics |
| Shopping cart | Possible depending on policy | Quantity conflicts, final checkout check |
| Unique seat | Hard if allocated distributedly without coordination | Reservations / escrow / uniqueness |
| Money/balances | Very strict requirements | Ledger, idempotency, audit |
| Access permissions | May require immediate revocation | Freshness, authorization at decision time |

---

## 19. Local Transactions vs. Cross-Service Consistency

Suppose a checkout workflow spans four systems:

```text
Order Service ----> MongoDB orders
Inventory Service -> Inventory database
Payment Service --> External payment provider
Search Service ----> Search index
```

A MongoDB transaction **does not commit atomically** with an external payment provider or a search engine.

What can happen:

1. Order committed.
2. Payment gateway succeeded.
3. Inventory service timed out.
4. Search has not updated yet.

Here both **cross-system business state** and **visibility across replicas/read models** require explicit protocol handling.

### 19.1. Saga or State Machine

A workflow can model:

```text
ORDER_CREATED
   |
   v
STOCK_RESERVED
   |
   v
PAYMENT_AUTHORIZED
   |
   v
ORDER_CONFIRMED
```

If a step fails, the system transitions to error handling, compensation, or retry according to policy.

**Not every intermediate state violates ACID Consistency.** A system can define `PENDING` as a valid state alongside the rule “do not ship before payment confirmation.” Business consistency is maintained via **a state machine and transition guards**, rather than pretending a single transaction spans every service.

### 19.2. Outbox and Read Models

A transaction saves the order and an **outbox event** within the same supported boundary:

```text
Commit order + outbox event
             |
             v
        Event relay
          /      \
         v        v
    Search index  Cache/projection
```

Consumers updating read models may lag behind. That is a **replica/projection freshness** concern, not necessarily a bug in the order-creation transaction.

Handle duplicate, out-of-order, and undelivered events with operation IDs, versions, idempotent retries, and lag monitoring.

### 19.3. When a Read Model Must Not Be Stale

If an account just had permissions revoked, the system should not let a stale cache grant access merely because a projection has not processed the event yet.

For security decisions, you may need to read **the authoritative source** or apply a sufficiently strong suppression/version gate. Acceptable staleness must be decided by domain risk, not latency optimization alone.

---

## 20. NoSQL Features to Understand Correctly by Product

### 20.1. MongoDB

- **Single-document atomicity:** updates multiple fields within one document in a single atomic operation.
- **Multi-document transactions:** supported in eligible deployments with specific isolation/read-concern semantics.
- **Write concern:** specifies write/commit acknowledgment level across the replica set.
- **Read concern:** defines which data may be read under supported levels.
- **Read preference:** selects target read nodes; secondaries can lag.
- **Unique indexes / validation:** enforce specific business invariants.
- **Snapshot reads:** provide a consistent view, not serializability by default.

Using `w:"majority"` for stronger acknowledgment **does not replace** `stock >= 1` filters, unique indexes, or write-skew guards.

### 20.2. DynamoDB

- **Eventually consistent reads** and **strongly consistent reads** offer different guarantees; strong reads apply per supported item/API, not as a global business transaction.
- **Conditional writes** protect item-level conditions at write time.
- **TransactWriteItems/TransactGetItems** provide transactional semantics within documented service limits.
- **BatchWriteItem** optimizes multi-item writes, not all-or-nothing batch transactions.
- **Global tables** and multi-region replication carry specific conflict/replication semantics documented for the active mode.

For allocating a unique seat, use scoped conditional writes or transactions rather than assuming a strong read before an insert prevents races.

### 20.3. Cassandra

- **Consistency levels** like ONE/QUORUM/ALL tune access guarantees and cost across replicas/protocols.
- **Regular CQL writes** do not provide multi-partition serializable transactions.
- **Lightweight transactions (LWT)** provide conditional/consensus mechanisms within supported scope.
- **Batches** differ from SQL transactions; logged batches do not automatically provide global isolation.
- Timestamps, tombstones, repair, and replication topology all affect convergence.

A `QUORUM` query does not enforce “non-negative stock” if two clients perform unguarded read-then-write sequences.

### 20.4. Redis

- Redis provides replication and persistence with specific guarantees; replicas may lag.
- Single-server atomic commands and appropriate scripts can protect certain invariants.
- `WATCH` + `MULTI/EXEC` supports optimistic guards.
- `WAIT` and replication acknowledgments must not be equated with **durable transactions or cluster-wide serializability**.
- Reads from replicas or cached keys must be evaluated against freshness targets.

A `DECR` command is atomic in Redis yet **still produces negative numbers** unless the application guards against it. Atomically doing the wrong operation is still wrong.

### 20.5. Other Document/Graph Systems

When reading documentation for any NoSQL store, separate two sets of questions:

**Replica/read model:** commit timing, ACK semantics, read routing, staleness, read-your-writes, quorums, failover.

**Business constraints:** atomicity scope, isolation, uniqueness/conditions, transaction conflicts, multi-key constraints, retries, and idempotency.

Never carry over the exact meaning of a consistency setting from Product A to Product B just because both APIs use the word `majority` or `transaction`.

---

## 21. CAP Does Not Replace Distinguishing the Two Meanings of Consistency

CAP discusses **Consistency, Availability, and Partition Tolerance** under a **network partition**. Its C is typically formulated as a form of **single-copy/linearizable consistency** within the theorem's model—**not ACID's C**.

### 21.1. A Partition Does Not Erase Business Rules

When part of a cluster loses connectivity, a system may reject some operations to uphold strong read/write guarantees, or continue accepting writes on each side and reconcile later by design.

Either way, the business still has to decide:

- May two sides both assign the same seat?
- Should bookings be accepted as `PENDING` instead of `CONFIRMED`?
- Should a payment be confirmed without reserving inventory?
- Once connectivity returns, how are conflicting bookings handled?

An application can **preserve validity of confirmed state** by rejecting or deferring decisions when authoritative state is unreachable, even while read models remain stale.

### 21.2. Avoid Saying “NoSQL Chose AP, So It Cannot Have ACID”

That is an inaccurate oversimplification.

- CAP describes trade-offs under network partitions in a formal model.
- ACID describes transaction properties.
- One product may offer strong local transactions alongside eventually consistent read replicas.
- Strong APIs and weaker APIs often coexist within one service.
- A system may accept lower availability for seat allocation while keeping high availability for analytics dashboards.

**Analyze per operation and invariant rather than slapping a single label on an entire product.**

---

## 22. Designing an Order Protocol That Satisfies Both Axes

Suppose an application needs:

1. Fast product page responses.
2. Never confirm orders beyond available stock.
3. Users must see their just-created order in their personal orders screen.
4. Search index may lag by a few seconds.
5. Disconnections during submission must not create duplicate orders.

A possible architecture:

```text
[Product page]
  Read cache / secondary (may be slightly stale)
        |
        v
[Place order API]
  Validate identity + operationId
        |
        v
[Authoritative DB]
  Atomic stock reservation + order
  Appropriate transactions / conditional writes
        |
        v
  Commit + outbox
        |
        +----> Personal order read (session/primary/consistent route)
        |
        +----> Search and analytics (eventually consistent)
```

### 22.1. A Separate Contract for Each Path

| Path | Replica Consistency Requirement | Business Requirement |
| --- | --- | --- |
| Catalog page | Short staleness acceptable | No allocation decision made here |
| Place order | Fresh read/write at decision point | No oversell, no duplicate order |
| “My orders” screen | Read-your-writes after commit per SLO | Only show orders belonging to the user |
| End-of-day report | Consistent snapshot/source at cutoff | Accurate totals matching ledger and accounting rules |
| Search | Can be eventual | Do not expose prohibited/revoked items per policy |
| Cancel order | Must observe current state conditionally | Never refund stock twice, never cancel from invalid state |

Not every path needs to be forced onto the same read concern. **Both business correctness and operational cost are optimized when guarantees are applied at the right boundary.**

### 22.2. Errors and Retries Are Part of the Contract

If the order API times out after the database already committed, the user may resubmit. A stable `orderRequestId` and a unique/transactional guard are needed to ensure **the same logical order** is acknowledged rather than reserving two units for one click.

Replica consistency may govern when the user sees the order, while **idempotency governs whether a duplicate order is accidentally created**.

---

## 23. Measuring and Monitoring the Two Types of Consistency Separately

### 23.1. Replica-Related Metrics

| Metric | Meaning |
| --- | --- |
| Replication lag (time/operations) | How far behind a replica is in time or operations |
| Stale read rate | Share of reads failing required freshness |
| Read-your-writes violations | A session failing to observe its own acknowledged write |
| Monotonic read violations | A client observing versions move “backward” |
| Failover/rollback events | Whether leader changes lost or reverted expected versions |
| Read/write latency | Cost of the chosen consistency level |
| Availability under partition | Operations allowed to proceed during network faults |

### 23.2. Business-Invariant Metrics

| Metric | Meaning |
| --- | --- |
| Negative stock count | Number of products with negative inventory |
| Duplicate confirmed seat | Number of seats confirmed for multiple reservations |
| Unique conflict rate | Frequency of identifier contention |
| Write skew / invariant violation alerts | Invalid final states detected |
| Transaction abort/conflict | Requests rejected to protect against conflicts |
| Idempotency collisions | Repeated requests with identical or differing payloads |
| Ledger reconciliation differences | Discrepancies between Debit/Credit or projections |
| Saga stuck / compensation failures | Workflows failing to reach a valid terminal state |

**A dashboard showing replication lag = 0 does not prove business data is valid.** Conversely, zero invariant violations does not prove users always read the freshest state.

### 23.3. Necessary Fault/Concurrency Injection Tests

A practical test suite can simulate:

- Reading a secondary immediately after writing to the primary.
- Failover between a write and a read.
- Two clients booking the same seat simultaneously.
- Two transactions updating different documents based on the same count.
- Timeout after commit followed by retry.
- Paused replication while a read model continues serving old data.
- Consumers receiving duplicate or out-of-order events.
- Concurrent order cancellation and stock restoration.
- Reports reading multiple documents across different points in time.

Each scenario should log **commit point, target read replica, operation ID, version, and invariant state** so root causes stay clear.

---

## 24. Common Misconceptions

### 24.1. “Replicas Are in Sync, So the Data Is Business-Valid”

No. They can all agree on a negative stock count or a duplicate reservation.

### 24.2. “ACID Consistency Means Every Replica Looks Identical Immediately”

No. ACID Consistency addresses transaction state invariants, not immediate data freshness across every replica.

### 24.3. “Majority Reads Make Every Decision Safe”

No. Majority reads do not lock predicates or couple a prior read to a subsequent write.

### 24.4. “Read Concern Majority Equals Serializable”

No. Majority and serializability address different aspects.

### 24.5. “Using Transactions Automatically Protects Every Invariant”

No. Transactions only enforce the statements and guards written into them; snapshot isolation can still suffer write skew.

### 24.6. “Atomic Increment Is Enough for Exactly-Once Ordering”

No. It prevents lost updates and negative counts, yet retrying the same logical order after a timeout can still decrement inventory twice without idempotency.

### 24.7. “A Skewed Total on Read Means the Database Committed a Bad Total”

Not necessarily. Reads may have combined values from different points in time even when every committed state was valid.

### 24.8. “Eventual Consistency Will Automatically Fix Business Conflicts”

No. Data convergence does not refund money, recall issued seats, or undo external real-world effects.

### 24.9. “Adding More Replicas Eliminates Write Skew”

No. Write skew is an isolation/constraint-logic issue, not a replica-count issue.

### 24.10. “Single-Key Linearizability Equals Multi-Key Serializable Transactions”

No. Constraints spanning multiple keys require a broader mechanism.

### 24.11. “CAP's C Is the Same as ACID Consistency”

No. The two C's are defined in different formal models.

### 24.12. “ACK from Two Replicas Means Both Fsynced”

You cannot infer that from ACK count alone. Check write concern, durability/journaling, and the actual protocol.

### 24.13. “A Stale Cache Is Always Just a UX Issue”

No. If cached data gates access control or resource allocation, stale data can cause security or business bugs.

### 24.14. “Testing Single Requests One at a Time Is Enough”

No. Invariant violations often surface only under **concurrent schedules**, timeouts, or failovers.

---

## 25. Practice Exercises and Classification Scenarios

### Exercise 1: New Address, Stale Replica Response

A user changes their address to “Ha Noi” and the primary commits; the next request hits a secondary and gets the old address.

**Question:** Which type of consistency is primarily involved?

**Hint:** Replica/session consistency (stale read). If no business rule was broken, we cannot conclude ACID Consistency was violated.

### Exercise 2: Every Node Sees Negative Stock

Two unguarded stock decrements leave `stock=-1`, and after replication every node sees `-1`.

**Question:** Have replicas converged? Is the business state valid?

**Hint:** Replicas may have converged, yet the invariant `stock >= 0` is violated.

### Exercise 3: Majority Write and Stock Guard

Two approaches:

```javascript
// Approach A
db.products.updateOne(
  { _id: "p1" },
  { $inc: { stock: -1 } },
  { writeConcern: { w: "majority" } }
);

// Approach B
db.products.updateOne(
  { _id: "p1", stock: { $gte: 1 } },
  { $inc: { stock: -1 } },
  { writeConcern: { w: "majority" } }
);
```

**Question:** Which approach directly protects `stock >= 0`?

**Hint:** B, thanks to the atomic predicate on the write path. Majority does not check inventory.

### Exercise 4: Total Assets Observed as 110

Both committed states satisfy `A+B=100`, yet a dashboard reads A from the old snapshot and B from the new snapshot, computing 110.

**Question:** Can the source still be free of invariant violations?

**Hint:** Yes. This can be read skew from mixing timestamps; a consistent snapshot read is needed.

### Exercise 5: Doctor Write Skew

Two transactions both read two doctors on call, then each takes a different doctor off call by updating different documents.

**Question:** Why might snapshot isolation fail to block this?

**Hint:** There is no direct write-write conflict on the same document; the constraint is a multi-document predicate.

### Exercise 6: Quorum

Given `N=3, R=2, W=2`.

**Question:** From `R+W>N`, can we guarantee every operation is linearizable under all failures?

**Hint:** No. It also depends on membership, versioning/order, conflict resolution, failover, durability, and protocol details.

### Exercise 7: Booking After Pre-Read

Two clients both read “S12 is available” from a very fresh source, then both insert separate bookings.

**Question:** Is a fresh read enough to prevent double booking?

**Hint:** No. A unique constraint or atomic reservation/transaction is required.

### Exercise 8: ACID Transaction Missing a Step

A transaction debits 100 from A, forgets to credit 100 to B, and commits successfully.

**Question:** Does this contradict atomicity? Is it business-valid?

**Hint:** Atomicity still held for the submitted statements; the transaction logic omitted a step, breaking the invariant.

### Exercise 9: Permission Revocation Cache

An account is locked at the authoritative store, while the permissions cache stays stale for 10 seconds.

**Question:** Should staleness here be treated the same as view-count staleness?

**Hint:** Usually not if stale cache grants dangerous access; authoritative checks or proper suppression rules are needed.

### Exercise 10: Read-Your-Writes

A user updates their name and immediately reloads from a lagging secondary.

**Question:** Which guarantees should be examined?

**Hint:** Read-your-writes / session consistency, read preference, and read/write levels.

### Exercise 11: CRDTs for Likes vs. Seats

A CRDT counter converges cleanly for likes.

**Question:** Why can't the same approach alone allocate seats without exceeding a quota?

**Hint:** Convergence does not enforce hard upper/lower bounds when multiple replicas allocate concurrently; escrow/reservations are needed.

### Exercise 12: CAP and ACID

Someone claims: “Cassandra has consistency level ONE, so it can never enforce business invariants.”

**Question:** What is missing from that claim?

**Hint:** Operation type, conditional writes/LWT, invariant scope, and other APIs must be considered. You cannot infer all ACID Consistency properties from one request's consistency level.

### Exercise 13: Transactions and Sagas

A workflow has created an order while payment is still `PENDING`.

**Question:** Is this necessarily an invalid state?

**Hint:** No, if the state machine treats `PENDING` as valid and blocks fulfillment until confirmation. Invariants should be defined per state.

### Exercise 14: Testing Both Axes

Design two tests: one checking replica staleness, and one checking oversell under concurrent client contention.

**Hint:** The first measures version/lag/read-your-writes after a write; the second forces multiple writers to race for the last unit and verifies at most one reservation succeeds.

### Exercise 15: Choosing Where to Apply Strong Guarantees

An application's search index updates after 3 seconds, yet orders must never duplicate an `orderRequestId`.

**Question:** Should search be forced to be linearizable, or should uniqueness/idempotency on the order write path be prioritized?

**Hint:** Prioritize protecting `orderRequestId` via unique keys/transactions; set search freshness to its own SLA.

---

## 26. Decision Process in NoSQL Design

Before configuring read/write concerns or transactions, work through these steps in order:

1. **List business invariants.** E.g., `stock >= 0`, unique seats, balanced ledger.
2. **Identify invariant boundaries.** One field, one document, multiple documents, multiple shards, or multiple services?
3. **Identify the source of truth.** Which write decides final success?
4. **Choose write-path protection.** Unique index, conditional update, transaction, guard, reservation, ledger, or state machine.
5. **Define the isolation model.** Can lost updates or write skew occur? Is serializability needed?
6. **Define read requirements.** Read-after-write, monotonic reads, causal, reporting snapshots, or acceptable staleness?
7. **Select replication/write acknowledgments.** Which replicas must confirm, and what journaling/durability is required?
8. **Map external projections.** Do caches, search, event consumers, and analytics have separate staleness SLOs?
9. **Design retries and idempotency.** Timeouts / unknown commits must never create duplicate effects.
10. **Test concurrency and failures.** Network partitions, failovers, stale reads, double bookings, write skew, delayed events.
11. **Track two separate metric sets.** Replication lag/freshness vs. invariant violations/conflicts.
12. **Communicate clear contracts to users.** “Order confirmed” differs from “sync pending”; “page shows seats available” is not a booking guarantee.

**Final sanity check:** *If every replica became identical instantaneously, could the system still accept a business-invalid state?* If yes, you are missing ACID Consistency / invariant protection. *If every transaction preserves invariants, could a user still read stale data from a replica?* If yes, you need to design replica consistency / visibility.

**Conclusion:** **Replica consistency** concerns **which data is visible on which nodes and sessions, at what time and in what order**. **ACID business consistency** concerns **whether committed state continues to satisfy defined invariants**. The two dimensions interact and support each other, yet **neither replaces the other**. Building reliable NoSQL systems requires protecting invariants on **the authoritative write path**, then choosing read, replication, and transaction semantics tailored to each observation requirement—rather than trying to fix business bugs by adding replicas or turning every query into “strong.”
