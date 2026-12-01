# Distinguishing Serializability and Strict Serializability

When multiple transactions run concurrently, the database must produce an intelligible result even though read and write operations interleave. **Serializability** and **strict serializability** both describe the correctness of a *transaction execution history*. They differ in one crucial aspect: **the real-time order observed by clients**.

- **Serializability** requires the effect of transactions to be equivalent to some valid serial execution order. That equivalent order **does not necessarily have to preserve** the order of transactions that finished before other transactions started.
- **Strict serializability** requires serializability **and** respects real-time ordering: if one transaction completes before another begins, the equivalent serial order must place the completed transaction first.

In other words, serializability answers **“Can the outcome be explained as if the transactions ran one after another?”**; strict serializability asks further **“Does that explanation preserve the before–after relationships that clients actually observed?”**

This distinction is vital in distributed database systems, multi-replica services, and business flows requiring “once a success confirmation is received, new requests must see the result.”

## 1. First: what is a transaction history?

Suppose two transactions `T1` and `T2` access the same data. An **execution history** (schedule/history) describes the start, read, write, commit, response events, and the timing of transaction interleaving.

For example, with initial value `x = 0`:

```text
Time        Transaction T1               Transaction T2
----------------------------------------------------------------
t1          BEGIN
t2          READ(x) -> 0
t3                                       BEGIN
t4                                       READ(x) -> 0
t5          WRITE(x, 1)
t6          COMMIT succeeded
t7                                       COMMIT succeeded
```

The two transactions **overlap in time**: `T2` started before `T1` completed. A schedule with interleaved operations is not necessarily wrong. What must be evaluated is whether that schedule is equivalent to a serial schedule and meets additional guarantees.

A **serial schedule** is one in which all operations of one transaction finish before the next transaction performs any of its operations:

```text
T1: [BEGIN --- read/write --- COMMIT]
T2:                                 [BEGIN --- read/write --- COMMIT]
```

Conversely, an actual schedule can be concurrent yet still **serializable** because its outcome is equivalent to a serial schedule. The DBMS does not need to force transactions to run one at a time to achieve serializability.

### What must be observed in a history

To understand strict serializability accurately, distinguish two kinds of milestones:

| Milestone | Meaning |
|---|---|
| **Invocation / start** | The client invokes the transaction or requests starting the transaction operation at the API under consideration. |
| **Response / completion** | The client receives a response confirming the transaction has finished successfully or failed. |
| **READ / WRITE** | Operations on data within the transaction. |
| **COMMIT / ABORT** | Confirmation or cancellation outcome of the transaction. |

In a distributed system, **when an internal server finishes processing** and **when the client receives the response** can differ. When talking about real-time ordering of operations at the API, the key criterion is whether the earlier operation **completed at the client** before the later operation **was invoked**.

For simplicity, the examples below focus on successfully committed transactions on the same logical database. Aborted transactions and requests without responses must be handled under the system's full history model.

## 2. Serializability: outcome equivalent to a serial order

A history is **serializable** when there exists at least one serial ordering of the transactions such that read observations and data effects are equivalent to the actual history under the chosen equivalence model.

Example with two transactions:

```text
T1: transfer 30 from A to B
    A = A - 30
    B = B + 30

T2: read both A and B to generate a report
```

Initially `A = 100`, `B = 100`. If `T2` truly reads both values inside **a single serializable transaction**, valid schedules can be equivalent to:

- `T2 → T1`: `T2` sees `(A, B) = (100, 100)`.
- `T1 → T2`: `T2` sees `(A, B) = (70, 130)`.

Assuming both transfer updates and both reads belong to the described transactions, a result `(70, 100)` cannot be explained by either serial order, indicating a lack of transactional consistency. If the report reads the two values in **two separate transactions**, the problem changes: having each individual read in a serializable transaction does not automatically turn two disjoint reads into an atomic snapshot.

### 2.1. Note: “equivalent” does not mean matching start order

Multiple equivalent serial orders may exist. When two transactions do not interact or run concurrently, the DBMS is free to choose an explanatory order as long as it does not violate dependencies required by the serializability model.

Ordinary serializability **does not require** a transaction that finished before another started to precede that transaction in the equivalent order. That is precisely the gap between serializability and strict serializability.

### 2.2. Conflict serializability and dependency graphs

A familiar check in database theory is **conflict serializability**. For conflicting operations (read–write, write–read, write–write on the same data item), add edges in a **precedence graph**:

```text
T1 --mandatory conflict before--> T2
```

If the graph **has no cycles**, the schedule is considered conflict-serializable under the appropriate transaction/read-write model. If it has a cycle, the schedule is not conflict-serializable. This is a useful tool for explaining dependencies, though not every schedule equivalence notion equals conflict serializability; view serializability is theoretically broader.

More importantly, **a conflict graph based solely on data operations can miss real-time requirements**. Strict serializability also demands a before–after relationship between non-overlapping transactions.

## 3. Strict serializability: adding real-time constraints

Strict serializability is a stronger guarantee. It can be stated as:

A transaction history is **strictly serializable** if there exists a serial transaction order equivalent to that history that also satisfies:

> If the completion response of `T1` occurs before the start invocation of `T2`, then `T1` must precede `T2` in the serial order.

Denote `T1 <rt T2` for the relation “`T1` finished before `T2` started” (real-time order). If `S` is the equivalent serial order, strict serializability requires:

```text
T1 <rt T2   =>   T1 precedes T2 in S
```

This is a form of **linearizability applied to atomic transactions**: each transaction can be pictured as having a logical effective point (linearization point) somewhere between its invocation and its response. The DBMS can still process many transactions concurrently; the effective point is an abstract way to explain observable behavior, not necessarily a specific machine instruction or lock timestamp.

### 3.1. A serializable yet not strictly serializable schedule

Initial value of `x` is `0`. Consider the history:

```text
Time              T1: write x = 1                T2: read x
----------------------------------------------------------------
t1                BEGIN
t2                WRITE(x, 1)
t3                COMMIT succeeded
t4                Client receives OK response
t5                                             BEGIN
t6                                             READ(x) -> 0
t7                                             COMMIT succeeded
t8                                             Client receives OK response
```

Here `T1` **completed** before `T2` started. No other transaction wrote `x = 0` back in between.

- Under **plain serializability**, `READ(x) = 0` can be explained by the serial order `T2 → T1`. `T2` reads the initial value; afterward `T1` writes `1`.
- Under **strict serializability**, the order `T2 → T1` is forbidden because real time requires `T1 → T2`. If `T1` precedes `T2`, `T2`'s read must return `1`. Therefore, the history is **not strictly serializable**.

This is the classic counterexample separating the two criteria using one writing transaction and one reading transaction.

Such a situation can occur when a system allows transactions to read from an old snapshot or lagging replica even after a write transaction returned success. However, **you must not assume a specific DBMS configured at `SERIALIZABLE` will produce this schedule**; many primary-node implementations provide stronger guarantees. The schedule's purpose is to clarify the **logical definition** of the two guarantee levels.

### 3.2. When transactions overlap, strict serializability still permits flexibility

Consider another schedule:

```text
Time              T1                           T2
---------------------------------------------------------------
t1                BEGIN
t2                                             BEGIN
t3                WRITE(x, 1)
t4                COMMIT; returns OK
t5                                             READ(x) -> 0
t6                                             COMMIT; returns OK
```

`T2` **already started before `T1` completed**, so the two transactions overlap. The real-time relation between the two **whole transactions** does not force `T1` before `T2`. By definition, the serial order `T2 → T1` can still be valid if no other dependencies or API promises disallow it.

The subtlety is: even though `T2`'s **read operation** executes after `T1`'s commit, **transaction `T2` began before `T1` finished**. Strict serializability governs the ordering of entire transactions, without forcing every internal `SELECT` to see the newest value at the instant that SQL statement runs.

Only if we change the history so `T2` **begins after** `T1`'s client receives the OK response does the real-time requirement force `T1 → T2`.

## 4. Direct comparison of the two guarantees

| Criterion | Serializability | Strict serializability |
|---|---|---|
| An equivalent serial transaction schedule exists | **Required** | **Required** |
| Preserves finish-before-start order of non-overlapping transactions | **Not required** | **Required** |
| A transaction starting after a confirmed write may read the old value when no other write occurred | Valid under **serializability definition** if equivalent order places read before write | **Invalid** |
| Allows transactions to execute physically concurrently | Yes | Yes |
| Accepts all snapshot isolation anomalies | No | No |
| Automatically guarantees business rules are coded right | No | No |
| Must resolve conflicts that cannot fit a valid schedule | Yes | Yes |
| Strength relationship | Weaker than strict serializability | Stronger than serializability |

The set relationship can be expressed as:

```text
Strict serializable histories
             ⊂
Serializable histories

=> Strict serializable  => Serializable
=> Serializable         =/=> Strict serializable
```

The subset symbol here describes **sets of acceptable histories**, not speed, performance, or forcing a DBMS to run transactions one by one.

## 5. Distinguishing from easily confused concepts

### 5.1. “Strict schedule” is not “strict serializability”

In database concurrency theory, a **strict schedule** is a schedule forbidding other transactions from reading or overwriting a data item written by an **unfinished** transaction. Its primary goal is avoiding dirty reads, dirty writes, and supporting recovery without cascading aborts.

That rule **does not prove serializability**.

The following write skew example can avoid reading uncommitted data yet still fail serializability:

```text
Initially: Doctor A.on_call = true
           Doctor B.on_call = true
Rule: there must always be at least one doctor on call.

T1: READ(A, B) -> both are on call
T2: READ(A, B) -> both are on call
T1: WRITE(A.on_call = false)
T2: WRITE(B.on_call = false)
T1: COMMIT
T2: COMMIT
```

The two transactions only write **two different rows** and do not read each other's uncommitted records, yet if both commit, the rule is broken. In any serial schedule obeying the check “only go off duty if someone else remains on call,” whichever transaction runs second sees only one doctor on call and cannot take the last doctor off duty. Thus a schedule where both commit cannot be equivalent to a valid serial schedule of this logic.

**Strict** in “strict schedule” refers to restricting access to uncommitted changes. **Strict** in “strict serializability” refers to **serializability combined with real-time ordering**.

### 5.2. Strict two-phase locking (strict 2PL) is not another name for strict serializability

**Two-phase locking (2PL)** is a family of locking techniques with a lock-acquisition phase followed by a lock-release phase. **Strict 2PL** adds the rule of holding exclusive write locks until the transaction ends, helping avoid reading/writing uncommitted data and aiding recovery.

When 2PL is applied comprehensively to all conflicts needing protection, it is one way to implement serializability. However:

- **Strict 2PL is a locking algorithm/mechanism**; **strict serializability is an observable property of transaction histories**.
- Systems can achieve strict serializability via other mechanisms such as ordered transaction confirmation, MVCC with conflict checking, and cross-node coordination.
- If a service allows reads from stale caches/replicas outside strong transaction scope, merely saying “the primary uses strict 2PL” is not enough to promise strict serializability for **the entire API**.
- The word “strict” in strict 2PL comes from how write locks are held, not a direct definition of real-time ordering between API calls and responses.

In a centralized architecture with comprehensive locking where commit returns success only after the new state takes effect, a 2PL implementation can satisfy real-time order. That is a property to prove from the implementation, not because both terms share the word “strict.”

### 5.3. Per-key linearizability differs from multi-row transaction strict serializability

**Linearizability** is normally defined for operations on a single logical object, such as a register `x` with `read(x)` and `write(x)`. Each operation must be placeable at a point between invocation and response while preserving real-time ordering.

Strict serializability applies a similar view to **an entire atomic transaction**, which may contain multiple reads/writes across multiple rows or tables.

A system can provide **linearizable reads/writes per key** without necessarily having **atomic, serializable multi-key transactions**. For example, a transfer updating A and then B as two separate key operations leaves a window where a reader sees A deducted while B has not been credited. Each key operation may be completely linearizable, yet the overall transfer is not a strictly serializable transaction.

### 5.4. Snapshot isolation and REPEATABLE READ are not automatically serializable

**Snapshot isolation (SI)** lets a transaction read from a stable snapshot and typically prevents direct write–write conflicts between concurrent transactions. Yet SI can allow **write skew**, making outcomes non-serializable.

Therefore:

```text
Consistent snapshot
   does not itself imply Serializable
Serializable
   does not itself imply Strict Serializable
Strict Serializable
   implies Serializable and preserves real-time order
```

SQL isolation level names and actual mechanisms also depend on the product. For instance, `REPEATABLE READ`, `SERIALIZABLE`, and snapshot read options across different DBMSs must not be equated by name alone. In particular, consistency when reading from a secondary/replica can be a separate contract from transactions on the primary.

### 5.5. Session consistency and causal consistency do not mean strict serializability either

**Read-your-writes** lets a client see changes it wrote itself. **Monotonic reads** prevent a client from seeing data “move backward” across reads under a session policy. **Causal consistency** preserves certain causal dependency relationships.

Those properties are valuable, yet they do not guarantee:

- All transactions are serializable across the entire dataset.
- A transaction from **client B** starting after **client A**'s transaction finishes will observe the corresponding order.
- Multi-row operations are seen as a single atomic transaction unit.

Strict serializability is a **global guarantee over transaction histories within the committed data scope**, not merely an agreement per independent session.

## 6. Business example: one confirmed write followed by a new request

Suppose a configuration API has a flag `feature_enabled`. Client A turns the feature on and receives a “success” result; only afterward does Client B query the feature's status.

```text
Client A                        Service                         Client B
   |                                |                                |
   |-- set(true) ------------------>|                                |
   |<----------------------- SUCCESS|                                |
   |                                |<------------------- get() -----|
   |                                |------ false ------------------>|
```

Assuming no one wrote `false` back:

- A system **promising only serializability** could still permit this schedule if the transactions are equivalent to “read false first, write true later.” However, it **does not match the real-time expectation** the two clients just established.
- A system **promising strict serializability for both writes and reads** must not return `false` to a read request that started after the write's success response. It must return the new value, or fail to complete the read transaction successfully while unable to uphold the guarantee, depending on the API and error policy.

Check **what SUCCESS means**. If A only received “queued for processing” (`202 Accepted`), or a response confirming an intermediate step rather than transaction commit, there is no basis yet to demand B see a committed change. You must clearly define when a **commit is confirmed**.

### 6.1. Reading via an asynchronous replica

This is an intuitive scenario:

```text
       T1 writes on Primary                T2 reads on Replica
               |                                   |
       COMMIT succeeded                            |
               |                                   |
       Returns SUCCESS to A                        |
               |                                   |
               +------ replication is lagging -----+
                                                   |
                                       B starts read transaction
                                       -> sees stale data
```

A service may provide serializable transactions on the primary while allowing **stale reads** on replicas via a separate endpoint. If users mistakenly assume the stale-read endpoint also has strict serializability, they will see a violation of “write succeeded so subsequent read must see it.”

You must define the **guarantee scope**: is strict serializability promised for both read/write transactions on every endpoint, only on the primary, or only when selecting a strongly consistent read mode? You cannot lump read paths of different guarantees under one blanket promise.

### 6.2. Orders and payment status

Suppose transaction `Tpay` transitions an order to `PAID` and commits successfully, and only afterward does `Tship` read the status to decide whether to ship.

If `Tship` starts **after** `Tpay`'s commit confirmation reaches the client, strict serializability places `Tpay` before `Tship`. Thus `Tship` cannot rely on an old `UNPAID` snapshot in a strictly serializable history of the same logical data when no intervening write occurred.

Under plain serializability, reading the old snapshot could still be explained by another serial order, even though that order contradicts real time. This affects applications requiring fresh state after receiving payment confirmation.

Even strict serializability **does not automatically ensure** that calling an external payment gateway and writing to the database form one atomic unit, does not prevent duplicate requests, and does not replace authorization rules. Those requirements need dedicated business mechanisms.

## 7. How to identify real-time order in a history

To check a history, first construct the **relations between non-overlapping transactions**.

Example:

```text
Timeline -------------------------------------------------------->

T1: [begin ------ commit, response]
T2:                [begin ------ commit, response]
T3:                                               [begin -- response]
```

In the diagram above:

- `T1` and `T2` **overlap**: `T2` started before `T1` finished. Real-time order does not force an ordering between them based on wall-clock intervals alone.
- `T1` finished before `T3` started: `T1 <rt T3` is mandatory.
- `T2` finished before `T3` started: `T2 <rt T3` is mandatory.

Any serial order used to prove strict serializability must place `T3` after both `T1` and `T2`. Depending on read/write dependencies, the ordering between `T1` and `T2` can go either way.

A graph-based view:

```text
Edges from data dependencies:
  T1 -> T2 ... (depending on read/write)

Edges from real time:
  T1 -> T3
  T2 -> T3

A valid serial order must satisfy all
corresponding constraints.
```

For multi-version transaction models or complex histories, checking correctness is not simply adding edges to a basic conflict graph. You must account for values read, version relationships, and the schedule equivalence constraints in use. Still, **finish-before-start relationships** are the unmistakable distinction.

### 7.1. Non-overlapping does not mean the server must queue physically

Strict serializability does not require the server to execute transactions in a single queue. The DBMS can still:

- Run transactions on independent data in parallel.
- Use MVCC to avoid locking ordinary read queries.
- Order or validate transactions according to conflict constraints.
- Use consensus protocols, bounded timestamps, or other coordination mechanisms depending on architecture.

What must be satisfied is the **externally observable history**, not serial execution of every internal step.

## 8. Do not confuse real-time order with timestamps stored in data

Strict serializability rests on the actual relation **“T1's response occurred before T2's invocation.”** This is an observable causal relation, not simply comparing two `created_at` columns.

For example, two clients have skewed clocks. Client B stamps a smaller timestamp even though it started its transaction after receiving a completion signal from Client A. System clocks can jump or drift. Therefore:

- Comparing `NOW()` or client-assigned timestamps alone is not enough to prove real-time order.
- Distributed systems may use synchronized clocks with safe waits, or coordination protocols independent of wall clocks, to maintain real-time order.
- The clearest causal order in testing is **waiting for A to receive SUCCESS, and only then invoking B**. You do not need synchronized clocks across two machines to know that order.

Also distinguish **internal commit** order, **message arrival** order, **replica sync** order, and **client response** order. They do not always coincide.

## 9. Verifying with two clients and explicit transactions

A basic check uses two independent connections or clients. Below is a **logical scenario** adaptable to SQL for the DBMS in use; it is not a complete proof for all histories.

### 9.1. Preparing data

```sql
CREATE TABLE consistency_probe (
    id BIGINT PRIMARY KEY,
    value_num INTEGER NOT NULL
);

INSERT INTO consistency_probe (id, value_num)
VALUES (1, 0);
```

Run only on a dedicated test table, after confirming setup statements have committed.

### 9.2. Checking non-overlapping order

**Client A:** starts a write transaction and waits for actual commit confirmation.

```sql
BEGIN;

UPDATE consistency_probe
SET value_num = 1
WHERE id = 1;

COMMIT;
-- Wait for client to receive successful COMMIT result.
```

**Client B:** *starts the read transaction only after* Client A has received success:

```sql
BEGIN;

SELECT value_num
FROM consistency_probe
WHERE id = 1;

COMMIT;
```

Within a system promising strict serializability for both transactions and with no third transaction modifying the row, `B` must read `1`. If `B` reads `0` and truly started after A's commit response, the history is a counterexample to strict serializability for **the tested access path**.

To analyze accurately, record:

- Where A and B connect: primary, follower, cache, or a service in front of the database.
- Read mode: strong/linearizable or explicitly stale/snapshot-at-time.
- Whether `BEGIN` actually begins the transaction at the intended moment, or whether the driver/framework takes the snapshot earlier or later.
- Whether A actually received **commit** confirmation rather than request acceptance.
- Whether another transaction rewrote `value_num`.

If testing against a single primary DBMS node that always reads fresh values, the result may always be `1`; that does not erase the theoretical difference between the two guarantees.

### 9.3. Checking multi-row and overlapping transactions

Testing a single key does not prove multi-row serializability. You can add two more scenarios:

**Transferring funds between two accounts.** T1 updates both `A` and `B` in the same transaction; T2 reads both in a read-only transaction. Observe whether T2 ever sees half a change, after ruling out cases where T2 intentionally uses an older snapshot.

**Write skew.** T1 and T2 both read a multi-row condition and write different rows. If both commit and the final state has no valid serial order, the schedule is not serializable and thus not strictly serializable either.

SQL example illustrating write skew (coordinate two sessions so both read before writing):

```sql
-- Initial data: doctors A and B both have on_call = TRUE.
-- Each session starts its own transaction.

SELECT COUNT(*)
FROM doctors
WHERE on_call = TRUE;
-- Both sessions see 2.

-- Session T1:
UPDATE doctors
SET on_call = FALSE
WHERE id = 'A';

-- Session T2:
UPDATE doctors
SET on_call = FALSE
WHERE id = 'B';

-- Observe whether both COMMITs succeed or
-- one transaction blocks, rolls back, or raises a conflict error.
```

This test must be tied to a specific isolation level and DBMS; the described schedule is a scenario for reasoning, not a guarantee that every system lets both commit.

### 9.4. Finite testing does not replace verifying the consistency contract

A single read-after-write returning the right result only shows that **the tested schedule** is compatible with strict serializability. Distributed systems have many transaction orderings, connection failures, failovers, and routing paths. To draw solid conclusions, combine product guarantee documentation, actual configuration, specific read/write paths, interleaved tests under varying load, and error monitoring.

Conversely, just **one valid counterexample history** is enough to refute strict serializability for that API scope.

## 10. What does strict serializability give an application?

Three groups of scenarios clearly benefit:

| Scenario | What the application needs | Meaning of strict serializability |
|---|---|---|
| Client A confirms an update finished, then Client B queries the same state | A read starting after SUCCESS must read state consistent with the confirmed update | Forces the serial order to keep A finishing before B starts. |
| Updating multiple rows in one transaction | Readers never see half a transaction | The serializability part protects transactional serial equivalence. |
| Multi-step workflows across clients depending on prior step outputs | Later steps cannot be explained as having run before earlier steps finished | Real-time constraints preserve externally established before–after relations. |

However, even strict serializability does **not automatically** provide:

- **Correctness of all business rules:** if a single transaction allows negative balances or writes invalid states, strict serializability does not fix buggy logic.
- **Exactly-once requests:** a client retrying after a timeout can create two valid transactions; idempotency keys or appropriate constraints are needed.
- **Atomicity across external services:** payment APIs, message brokers, or emails do not automatically join DB transactions; outbox, sagas, or corresponding protocols are needed.
- **Availability during network partitions:** to preserve strong consistency, a distributed system may have to reject or delay operations when safe coordination is impossible.
- **One freshest snapshot everywhere outside committed scope:** caches, analytics, search indexes, and stale-read endpoints must not be assumed strictly serializable transactions.

A guarantee only has meaning when you know **which data objects, transaction types, and endpoints are in scope**.

## 11. Frequently asked questions

### Does serializable guarantee reading an update that just committed?

**From the definition of serializability alone, you cannot conclude that.** A schedule reading the old value can still be equivalent to a serial order placing the reading transaction before the writing transaction, regardless of real time. On a specific DBMS/configuration, guarantees around sessions, primaries, snapshots, or external consistency may be stronger and prevent that schedule.

If a requirement demands “once COMMIT OK is received, a new read must see the change,” verify **strict serializability or an equivalently strong consistency guarantee for the relevant operations**, rather than looking only at an isolation level name.

### If two transactions overlap, does strict serializability enforce start order?

**No.** The start order of two overlapping transactions does not itself determine serial order. Real-time constraints apply when one transaction **completes before the other begins**. Data dependencies or other API promises may still constrain order.

### Does strict serializability mean every SELECT always sees the latest version at the exact second it runs?

**No.** For a read-only transaction that started before a write transaction finished, the model can linearize the read transaction at a point before the write, even if some internal SQL statements run later. Reason at **the boundaries of the entire transaction**.

### Is strict serializability the same as SQL SERIALIZABLE?

**You cannot assume so.** `SERIALIZABLE` is the name of an SQL isolation level; product contracts regarding snapshots, replica routing, commit confirmation timing, and distributed transactions must be examined separately. Some real implementations guarantee more than minimal serializability, but you should not infer real-time guarantees solely from an isolation level name.

### If every single-row read/write is linearizable, is a multi-row transaction strictly serializable?

**Not necessarily.** Per-object linearizability does not automatically turn a sequence of multiple operations into **one atomic transaction**. The system must also guarantee atomic visibility and serializable ordering for **the entire** transaction unit.

### Does strict serializability require a perfectly accurate global clock?

**Not required by the definition.** The requirement is respecting real before–after relationships and producing a serial-equivalent outcome. Distributed implementations can use inter-node coordination, consensus, bounded-error timestamps, safe waits, or other techniques to fulfill the guarantee. Client-attached timestamps alone cannot substitute for a proof.

## 12. Practice exercises on reasoning about histories

Assume `x = 0` initially and no other write transactions exist besides `T1`:

**Schedule A**

```text
T1: BEGIN, WRITE(x=1), COMMIT, returns SUCCESS
T2:                                            BEGIN, READ(x)=0, COMMIT
```

The two transactions **do not overlap**. The order `T2 → T1` can explain the read value under serializability, yet contradicts real-time order. **Schedule A is serializable but not strictly serializable**.

**Schedule B**

```text
T1: BEGIN, WRITE(x=1) ------- COMMIT, SUCCESS
T2:       BEGIN ---------------- READ(x)=0, COMMIT
```

The two transactions **overlap**. With no extra dependencies, `T2 → T1` explains the read value without violating the real-time relationship of the two whole transactions. **Schedule B can be strictly serializable**, even though `READ` ran after `T1` committed.

**Schedule C**

```text
T1: BEGIN, WRITE(x=1), COMMIT, SUCCESS
T2:                                        BEGIN, READ(x)=1, COMMIT
```

The serial order `T1 → T2` both produces the right read result and preserves real-time order. **Schedule C satisfies strict serializability**.

**Schedule D**

Two write-skew transactions both read two doctors on call, then each takes one doctor off duty, and both commit. If any serial order would prevent the second transaction from taking the last doctor off duty under its own business check, then **Schedule D is not serializable**; hence it is not strictly serializable either. Rearranging real-time order cannot rescue a schedule that has no valid serial order in the first place.

## 13. Key takeaways

**Serializability** is the ability to explain transaction outcomes as if they executed in some serial order. **Strict serializability** adds the requirement that this order respect external system events: **a transaction that finished before another began must come first**.

Two distinctions prevent confusion: **overlapping runs can still be strictly serializable**, and **a write transaction committing followed by a later transaction reading an old snapshot can be serializable yet not strictly serializable**. When applying this to real services, clearly define API scope, what a success response means, replica/snapshot policies, and the full protected transaction boundaries.
