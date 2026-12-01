# Distinguishing ACID Consistency from Replica Consistency

In database and distributed systems literature, the word **consistency** is used in multiple senses. The two most commonly confused meanings are:

- **Consistency in ACID:** After a valid transaction, does the data continue to satisfy the defined constraints and business invariants?
- **Replica consistency:** When the same data is stored across multiple nodes, which version can read/write operations on those nodes observe, and in what order?

A money transfer transaction can execute correctly and preserve the total balance on the primary database, while a user reading immediately from a replica still sees the old balance. This illustrates that **transaction correctness** and **data freshness on a replica** are two different properties.

## 1. Consistency in ACID Protects Data Invariants

ACID describes four properties of a transaction:

| Property | Meaning |
|---|---|
| **Atomicity** | Changes within a transaction's scope commit together or roll back according to DBMS mechanisms. |
| **Consistency** | A valid transaction transitions data from a state satisfying invariants to a state that continues to satisfy invariants. |
| **Isolation** | Restricts how overlapping transactions affect and observe one another's operations. |
| **Durability** | Changes whose commit has been confirmed persist durably according to the DBMS guarantee. |

An **invariant** is a condition that database state must satisfy, such as:

- Order IDs are unique.
- Every order line item must reference an existing order.
- Balances must not be negative or must stay within an allowed limit.
- A seat in the same showtime cannot have two active bookings.
- An internal transfer must debit and credit the exact same amount per accounting rules.

We can depict ACID Consistency as:

```text
  S0: valid state, satisfies invariant set I
                  |
            Transaction T
                  |
  S1: valid state, still satisfies invariant set I
                  (if T commits properly)
```

Basic invariants can be enforced by the DBMS using `PRIMARY KEY`, `UNIQUE`, `FOREIGN KEY`, `CHECK`, locks, and transaction mechanisms. Complex invariants may require additional business logic, choosing an isolation level, and handling competing transactions.

**The DBMS does not automatically know every business rule.** If the application does not model the rule "each person may own only one ticket per showtime," a transaction can commit even though business logic considers the outcome wrong. ACID Consistency is the goal of preserving correctness constraints; it is not an automatic semantic validator for arbitrary data.

### Example: Money Transfer in a Single Database

Suppose account A has 500,000 VND, account B has 200,000 VND, and a transaction transfers 100,000 VND from A to B.

| State | Balance A | Balance B | Total |
|---|---:|---:|---:|
| Before transfer | 500,000 | 200,000 | 700,000 |
| Valid transfer | 400,000 | 300,000 | 700,000 |
| Only debit A then commit | 400,000 | 200,000 | 600,000 |

Both update statements must execute in the **same local transaction**:

```sql
BEGIN;

UPDATE accounts
SET balance = balance - 100000
WHERE id = 'A' AND balance >= 100000;
-- The application must verify that exactly 1 row was updated.
-- If not: ROLLBACK, report insufficient funds or nonexistent account.

UPDATE accounts
SET balance = balance + 100000
WHERE id = 'B';
-- If not exactly 1 row was updated: ROLLBACK everything.

COMMIT;
```

A supporting constraint is:

```sql
ALTER TABLE accounts
ADD CONSTRAINT balance_must_be_nonnegative
CHECK (balance >= 0);
```

`CHECK` helps protect the local invariant "an account's balance is non-negative." However, **preserving the total balance across both accounts** is a multi-row invariant requiring a transaction wrapping all steps plus success-checking logic before commit. A real payment system also needs duplicate-request protection, ledger entries, authorization checks, and reconciliation.

### Why Does Consistency Depend on Atomicity and Isolation?

If the system successfully debits A and commits while forgetting to credit B, the money-conservation invariant is broken. **Atomicity** allows rolling back updates belonging to the same transaction when an error is detected before commit.

When multiple transactions run concurrently, **Isolation** prevents interleaved schedules from producing invalid data. For instance, two doctors are on call; the rule requires at least one doctor on call at all times. Two concurrent transactions both read that two doctors are on call, and each takes one doctor off call. They write two different rows, yet the final result can leave nobody on call (*write skew*). Each individual SQL statement being valid is not enough: you must protect **cross-row invariants** with appropriate concurrency control, such as serializable transactions with retry handling or an equivalent locking/constraint design.

**Durability** answers a different question: how committed state is retained after a crash. All three properties assist in preserving valid state, yet none is synonymous with Consistency.

## 2. Replica Consistency Concerns Which Version Is Observed

When a system uses **replication**, the same dataset may be stored across multiple nodes. A common design is **single-leader replication**:

- **Primary / leader:** accepts writes and decides the order of updates.
- **Secondary / follower / read replica:** receives the change stream from the primary and applies it to its copy of the data; may serve reads or act as a standby node.

```text
                  Application
                      |
                UPDATE / COMMIT
                      |
                      v
                 PRIMARY DB
                 version 105
                 /         \
        replication         replication
               /             \
              v               v
          REPLICA A       REPLICA B
          version 104     version 105
```

While the primary is at version 105, Replica A may have only applied up to version 104. Replica B has caught up, whereas Replica A has not. This commonly happens with **asynchronous** replication: the primary can return commit success without waiting for every replica to receive and apply the new record.

**Replica consistency** describes the guarantees about data a client can observe when reading or writing across nodes: version freshness, update ordering, convergence, causal relationships, and staleness bounds. Exact guarantees vary by system design.

### Example: Valid Transaction, Yet Reading Stale State

An order is in `PENDING` state. The application updates it on the primary:

```sql
BEGIN;

UPDATE orders
SET status = 'PAID'
WHERE id = 501 AND status = 'PENDING';
-- Commit as a successful state transition
-- only when exactly 1 row is updated.

COMMIT;
```

Suppose the transaction commits successfully and all data constraints are valid:

```text
 Time       ──────────────────────────────────────────>

 PRIMARY:  PENDING ── commit PAID ───────────────── PAID
 REPLICA:  PENDING ─────────── PENDING ── apply ── PAID
                               ^
                               |
                   GET /orders/501 on replica
                    returns PENDING (stale read)
```

The application just returned "payment succeeded," yet an immediate read from the replica still returns `PENDING`. This is a **stale read** caused by *replication lag*, not proof that the update transaction violated ACID Consistency.

In the example above, both the old state `PENDING` and the new state `PAID` are valid under business constraints. The issue is **which point in time the reader observes the state at**.

One technical note: a replica **receiving a log record**, **durably persisting it**, and **applying it so queries can see it** can be three different moments in time. Therefore, confirming "the replica received the log" does not necessarily mean every query on that replica already sees the newly committed transaction.

## 3. Placing Both Meanings of Consistency Side by Side

| Criterion | **ACID Consistency** | **Replica Consistency** |
|---|---|---|
| Goal | Protect invariants and state validity | Guarantee how reads/writes observe versions across multiple nodes |
| Core Question | "Did the transaction put the data into a rule-breaking state?" | "Has this node seen the new change yet, and in what order?" |
| Unit Typically Examined | Transaction and related dataset/constraints | History of read/write operations and replicas |
| Illustrative Failure | Two people own the same seat even though business rules forbid it | Reading an order as `PENDING` after it was confirmed `PAID` |
| Common Tools | Constraints, transaction logic, isolation, locking, validation | Replication protocols, read routing, session guarantees, quorums, synchronization |
| Requires all replicas to match immediately? | No; the ACID C property alone does not imply this | Depends on the chosen consistency model |
| Guarantees business logic is automatically right? | Only for invariants properly defined and enforced | No, even if every replica holds the exact same value |

The two forms of consistency can be analyzed along two independent axes:

| | Replica Has Caught Up | Replica Is Lagging |
|---|---|---|
| **Invariants Valid** | Transaction is right; replicas read the new result | Transaction is right on primary; replica still holds old data |
| **Invariants Violated** | Replicas sync the exact same wrong state | Primary holds wrong state; replica still holds prior state |

For example, if an application has a logic bug and writes negative inventory `quantity = -3` into a table lacking a non-negative constraint, all replicas may faithfully replicate that exact value. **The replicas agree with each other, yet the data is still wrong by business rules.**

Conversely, the primary and a replica temporarily differing does not necessarily mean either node's individual state violates constraints. However, a business decision made using a stale replica can still cause damage if the application does not re-verify at the authoritative write point.

## 4. Common Consistency Models When Reading from Replicas

The terms below describe **visibility guarantees**, not variants of the C in ACID.

### 4.1. Eventual Consistency

If no new updates occur, the network operates long enough, and propagation/conflict resolution completes, replicas will eventually **converge** to an equivalent state.

This model may allow stale reads. **Eventual consistency by itself does not promise within how many exact seconds a read will catch up.** For example, a view-count analytics system may tolerate delayed numbers.

### 4.2. Read-Your-Writes

After a user session performs a successful write, subsequent reads in that session must see that change or a newer version.

```text
POST /profile  -> update name to "Lan" -> succeeds
GET  /profile  -> sees "Lan" (or a newer version)
```

If `GET` is routed to a lagging replica, the system can violate read-your-writes. Remedies include reading from the primary after writes, pinning the session to a sufficiently fresh replica, or carrying a version token/offset to wait until a replica reaches the required version.

### 4.3. Monotonic Reads

Once a session has observed a newer version, subsequent reads must not see an older version:

```text
1st GET on Replica B: PAID
2nd GET on Replica A: PENDING  <- violates monotonic reads
```

This can happen when a load balancer routes a user across replicas with different lag. The application must track the observed version threshold or route the session to a sufficiently up-to-date replica.

### 4.4. Causal Consistency

If event B causally depends on event A, a reader should not observe B without its required relationship to A. For instance, a comment replying to a post depends on the post already existing. Independent operations may be observed in different orders.

Causal consistency preserves causally ordered dependencies; it does not force all independent operations system-wide into a single global real-time order.

### 4.5. Bounded Staleness

A system can guarantee that a replica lags by no more than a specific time window or version count under defined conditions. For example, dashboard metrics delayed by at most 30 seconds may be acceptable, whereas a payment decision API should not rely on state that could be 30 seconds stale.

### 4.6. Linearizability — Operations Appear to Take Effect Instantaneously

**Linearizability** requires each read/write operation on an object to appear to take effect at a single point in time between its invocation and completion, while **respecting the real-time order** of completed operations.

If an update to `PAID` completed successfully **before** a read operation started, a linearizable read cannot return `PENDING` simply because it hit a slow replica—assuming no subsequent valid update transitioned the state back to `PENDING`.

A system providing this guarantee may have to wait for synchronization or reject some requests during network failures. The phrase **strong consistency** in product documentation may mean linearizability or a different guarantee: always check the exact definition.

## 5. How Synchronous Replication, Asynchronous Replication, and Quorums Differ

| Mechanism | Common Effect | Cannot Be Automatically Inferred |
|---|---|---|
| **Asynchronous replication** | Primary can acknowledge writes before replicas catch up | Every replica immediately sees new data; failover never loses acknowledged writes |
| **Synchronous replication** | Primary waits for an acknowledgment condition from one or more replicas before returning commit | Every replica has applied logs for reads; all read paths are linearizable |
| **Quorum read/write** | Requires enough nodes to participate in an operation | Merely having enough nodes automatically provides linearizability in all cases |

With synchronous replication, distinguish whether the replica **received the log**, **flushed the log to storage**, or **applied the log for reads**. These are milestones with different availability and latency characteristics.

In a simple quorum model with `N` replicas, the condition `R + W > N` is often cited so that read sets and write sets overlap. Yet **that arithmetic condition alone is not enough to prove linearizability**: the protocol must also define version handling, concurrent writes, leader transitions, network faults, and stale reads.

### Failover Can Affect Both Consistency and Durability

Suppose the primary acknowledges a write, yet the replica promoted to become the new primary does not have that write. If the architecture allows this scenario, after failover a client may no longer see an update that was previously reported as successful.

This incident can simultaneously involve:

- **Replica consistency:** the history of read/write operations before and after failover may fail to meet published visibility guarantees.
- **Durability:** if the durability contract promised acknowledged writes survive that failure class, losing the write is also a violation of durability guarantees.

Exact behavior depends on commit acknowledgment level, the set of replicas required to confirm, durable logging, and leader-election/promotion policies. Having a large replica count alone does not determine safety.

## 6. Commonly Conflated Terms

| Term | What It Requires |
|---|---|
| **ACID Consistency** | Preserving data invariants across valid transactions |
| **Isolation** | Controlling interaction among overlapping transactions |
| **Serializability** | Results of concurrent transactions are equivalent to some serial execution order |
| **Linearizability** | Operations on an object respect the real-time order of completed operations |
| **Strict serializability** | Combines serial transactional effects with real-time ordering |
| **Replica consistency** | Guarantees on ordering, freshness, convergence, and observable data across replicas |

**Serializable** and **linearizable** are not synonymous. Serializability requires outcomes equivalent to some serial order, but does not by itself require that order to respect real-time ordering between non-overlapping transactions. Linearizability directly concerns real-time ordering of operations on an object; strict serializability combines both requirements at the transaction level.

Even when a replica only exposes **committed** data, it can still return stale data. For instance, the `READ COMMITTED` isolation level prevents certain uncommitted reads per DBMS semantics, yet it does not mean "every read replica always returns the latest data from the primary."

### ACID's C vs. CAP's C

In the **CAP** theorem, the letter C typically refers to *consistency* in the sense of a strong read/write history such as **linearizability / single-copy consistency** in a distributed system. During a network partition, a system cannot simultaneously guarantee both CAP availability and that consistency level for all requests.

**ACID's C** is about **data invariants**; **CAP's C** is about **the visibility semantics of shared data across multiple nodes**. A system prioritizing CAP consistency can still produce invalid business state if invariants are not protected. A DB supporting eventual consistency across replicas can still provide full ACID transactions within each node or partition.

## 7. Applying This to API and Transaction Design

Suppose a ticketing system has a primary handling bookings and a replica serving the UI:

```text
             Buyer
               |
          POST /booking
               |
               v
          PRIMARY DB  --------> commit booking ACTIVE
               |
           replication
               |
               v
          READ REPLICA --------> GET /seats: available (stale)
```

In this case there are **two separate responsibilities**:

1. **Protect invariants at the write point:** prevent two ACTIVE bookings from owning the same seat.
2. **Satisfy display expectations:** after booking succeeds, the buyer must see the seat as reserved even though the replica may lag.

For the invariant in PostgreSQL, you can create a unique index for active bookings:

```sql
CREATE UNIQUE INDEX one_active_booking_per_seat
ON bookings (show_id, seat_id)
WHERE status = 'ACTIVE';
```

This is a **partial unique index**: at write time on the authoritative DB managing that data, two ACTIVE bookings for the same seat are rejected by the uniqueness rule. An API reading "available" from a replica only aids UI display; **it cannot replace validation and constraints at the write point**.

To ensure buyers see their own booking, you can:

- Read from the primary for a short window after writing, or for critical status APIs.
- Track a commit version/offset after commit and read only from replicas that have applied up to that version.
- Use confirmed data from the write response to update the UI, then reconcile against a source with appropriate read guarantees.
- Monitor log-apply lag and avoid routing freshness-sensitive requests to overly lagged replicas.

Pseudocode example for a minimum-version read strategy:

```text
result = primary.commit(change)
requiredVersion = result.commitVersion

replica = selectReplica(appliedVersion >= requiredVersion)
if replica is available:
    return replica.read(id)
else:
    return readFromAuthoritativeSource(id)
```

This is only an **illustrative algorithm**. How commit versions are obtained and compared depends on the DBMS; you cannot assume every system—especially sharded systems—uses a single simple version counter.

### When Data Also Spans Multiple Independent Databases

If a business flow requires updating both an Order DB and a Payment DB, there is also the problem of **distributed transaction coordination**: each DB may commit at different times, and one service may fail after a local commit. Depending on requirements, the system needs a genuinely supported atomic commit protocol or a business workflow such as a Saga with idempotency, retries, and compensation.

Enabling synchronous replication **within each individual DB** does not automatically guarantee "Order DB and Payment DB commit together or roll back together." Conversely, even with a correct transaction coordination mechanism, each DB's read replicas can still have their own visibility guarantees.

## 8. Multi-Leader Replication and Conflicting Updates

In a system allowing multiple nodes to accept writes, two replicas may accept two different edits during a disconnect:

```text
Initial: profile.name = "An"

Replica A: profile.name = "Binh"   (device 1)
Replica B: profile.name = "Chi"    (device 2)

Connection restored: must merge or resolve conflict.
```

A *last-write-wins* rule can help replicas converge, yet silently drops one update. Custom merge logic or convergent data types (such as CRDTs for certain state types) can solve specific classes of conflicts. Even so, **converging to the same value does not prove invariants like "do not oversell inventory" were preserved**.

Business rules spanning multiple writable nodes must be protected by deliberate design; never assume "the final data matches everywhere" means the transactions were valid.

## 9. How to Choose Guarantees for Real-World Requirements

| Situation | What Must Stay True | Replication/Read Guarantees to Consider |
|---|---|---|
| Money transfer | Correct debit and credit, within limits | Verify outcomes from an authoritative source; do not assume failure just because a replica shows the old balance |
| Selling the last seat | No two ACTIVE bookings for the same seat | Unique/atomic check at the write point; UI may need read-your-writes |
| Editing personal profile | Data matches schema and account rules | Read-your-writes so edits appear immediately after saving |
| View-count analytics | Counting rules are applied properly | Eventual consistency or bounded staleness may be acceptable |
| Failover recovery | Acknowledged writes meet durability guarantees | Sync policy, commit acknowledgments, leader selection, and post-failover reads |
| Multi-DB workflow | Cross-resource invariants or valid compensating state | Distributed transaction mechanisms; each DB still needs proper replica-read design |

When analyzing a feature, answer in order:

1. **What invariants must hold?** For example, never double-book a seat.
2. **What protects the invariant at commit time?** Constraints, transactions, locks, isolation levels, or multi-resource protocols?
3. **When is a write acknowledged?** Primary commit, replica log receipt, flush, or apply?
4. **How fresh does a reader need the data to be?** Eventual consistency acceptable, read-your-writes required, or linearizability?
5. **How should the system behave when replicas lag or networks partition?** Bounded wait, switch read source, return an error, or accept stale data per API contract?

Useful metrics include replication lag, log-apply lag, age of the newest version on each replica, distance to commit index or log position if supported by the DBMS, and read/write behavior during leader transitions.

## 10. Three Counterexamples to Distinguish Clearly

**Case A — ACID valid, replica stale.** Primary commits a transfer of 100,000 VND from A to B in a valid transaction. A follower has not received the change yet, so it displays the old balance. This is a **replica lag / stale read** issue, not evidence that the transfer invariant was broken.

**Case B — Replicas in sync, business logic wrong.** The application writes negative inventory due to missing constraints and business checks. Every replica copies that exact negative number. This is an **ACID Consistency failure with respect to expected business rules**, even though all replicas match.

**Case C — Both failures coexisting.** Two concurrent transactions book the same seat because an authoritative write-time constraint is missing; meanwhile, a read replica still shows the seat as available. The system has both a **concurrency invariant-protection bug** and a **replica freshness issue**. Fixing replication lag does not create a uniqueness constraint; adding uniqueness does not make followers catch up instantaneously.

When using the word **"consistent,"** always clarify whether you are evaluating **state validity after a transaction** or **visibility guarantees across replicas**. Only then can you choose the right mechanisms: constraints, transactions, and isolation to uphold invariants; replication protocols, read consistency levels, and read routing to control data ordering and freshness.
