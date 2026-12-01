# Serializability vs. Strict Serializability in Multi-Object Transactions

In a distributed NoSQL system, business logic rarely modifies just a single key. Transfers must update two accounts; ticket bookings must hold a seat, create an order, and record payment info; transferring admin ownership may modify multiple documents simultaneously. A database can guarantee **atomic reads/writes per key** yet still produce wrong outcomes when business logic views **multiple objects together**.

Two pivotal guarantees are **serializability** and **strict serializability**. Both concern how concurrent transactions appear as a sequential execution order; the decisive difference lies in **real-time order**. A history can match running transactions one after another yet fail to reflect the real-world order in which users finished and began them.

This lesson in **NoSQL Database → Consistency Models** focuses on **multi-object transactions**: reading/writing multiple items, documents, or partitions; invariants like total balance and on-call staffing counts; limits of snapshot isolation and per-key CAS; relationships with linearizability, MVCC, and multi-region distribution; and testing guarantees claimed by a NoSQL product.

All examples of money, users, and figures are hypothetical illustrations. Feature names in MongoDB, DynamoDB, Cassandra/ScyllaDB, Redis, or distributed managed systems must be verified against **the exact version, API, configuration, read/write concerns, and actual transaction scope**—never assume a NoSQL product provides the same consistency level everywhere.

## 1. Start From the Transaction, Not Individual Documents

Suppose two accounts:

```text
Account A = 100
Account B = 100
Total balance = 200
```

A transaction transferring 10 from A to B:

```text
BEGIN T_transfer
  READ A
  READ B
  SET A = 90
  SET B = 110
COMMIT
```

Business invariant:

\[
A.balance + B.balance = 200
\]

If the two updates are **two independent commands** rather than one multi-object transaction, an observer might see:

```text
A = 90
B = 100
Total = 190
```

That is an intermediate state. Each write to A or B may be atomic—even individually linearizable—yet **the transfer itself lacks atomicity**.

A multi-object transaction must specify clearly:

- **Read set:** which objects and query predicates were read.
- **Write set:** which objects will be written.
- **Invariant:** which condition must hold when committing.
- **Commit boundary:** which changes must count as one atomic unit.
- **Consistency guarantee:** which histories other transactions may observe.
- **Failure semantics:** whether timeouts, aborts, retries, or failovers alter outcomes.

Serializability and strict serializability apply when evaluating **the whole transaction within its protected scope**, not merely whether one field update used `$inc`, CAS, or LWT.

## 2. What Is Serial Execution?

**Serial execution** means transactions run completely one after another, with no interleaving:

```text
T1: BEGIN -> READ -> WRITE -> COMMIT
T2:                              BEGIN -> READ -> WRITE -> COMMIT
T3:                                                            ...
```

If each transaction preserves invariants when run alone, serial execution makes invariant preservation straightforward to reason about: each transaction sees the state produced by its predecessor in that serial order.

However, running all transactions strictly one at a time limits throughput and latency at scale. Database engines enable **concurrent execution** via locking, MVCC, optimistic validation, or distributed protocols.

Serializability does not ask “did they physically run sequentially?” It asks:

> Even though operations interleaved, does there exist some serial execution order of the transactions whose observable outcomes match this history?

If yes, the history is **serializable** under the chosen history model and equivalence definition.

## 3. Defining Serializability

**Serializability** requires that the outcome of committed transactions be equivalent to **some valid serial order** of those transactions. A concurrent history may have multiple equivalent serial orders; the engine does not have to physically execute transactions in that order.

Example:

```text
Initially:
    X = 0
    Y = 0

T1:
    READ X = 0
    WRITE X = 1

T2:
    READ Y = 0
    WRITE Y = 1
```

Since T1 and T2 touch independent objects, they can interleave and still match both `T1→T2` and `T2→T1`.

### A Very Common Misunderstanding

**Serializability does not inherently require that serial order to respect the real-world completion and start times of transactions.**

That missing real-time requirement is precisely what separates it from strict serializability.

A “serializable” system may choose a logical order differing from the order users observed across transaction boundaries, as long as the history still matches a serial schedule under its guarantee.

## 4. Defining Strict Serializability

**Strict serializability** combines:

1. **Serializability:** transactions yield outcomes equivalent to some serial order.
2. **Real-time order:** if transaction T1 **completed** before transaction T2 **began**, T1 must precede T2 in the equivalent serial order.

Written formally:

\[
\operatorname{response}(T_1)
<
\operatorname{invocation}(T_2)
\quad\Longrightarrow\quad
T_1 \prec_{\mathrm{serial}} T_2
\]

Where:

- `invocation(T)`: time when the transaction began / was invoked.
- `response(T)`: time when the system returned the transaction's completion result.
- `T1 ≺serial T2`: T1 must precede T2 in the equivalent serial schedule.

Hence, **strict serializability** is commonly stated as:

> Every multi-object transaction appears to execute atomically at a single point between its invocation and response, and that order respects real time.

This is also described as **transaction-level linearizability**, rather than single-key linearizability.

### Inclusion Relationship

```text
Strict serializability
          |
          v
    Serializability
```

Every strict-serializable history is serializable. The converse **does not hold in general**.

## 5. Classic Example: Serializable but Not Strict

Consider a single key `X`, initially 0. Two transactions **do not overlap in time**:

```text
Time increasing
----------------------------------------------------
10:00:00  T1 starts.
10:00:01  T1 writes X = 1.
10:00:02  T1 COMMITs successfully, response received.

10:00:03  T2 starts, after T1 already finished.
10:00:04  T2 reads X = 0 from an older snapshot.
10:00:05  T2 COMMITs / read-only finishes.
----------------------------------------------------
```

T1 finished before T2 began. Yet T2 read the old value.

### Why Can This History Still Be Serializable?

Consider the hypothetical serial order:

```text
T2: READ X = 0
T1: WRITE X = 1
```

In the order **T2→T1**, T2 reading 0 is valid, and final state is still `X=1`. So this history alone **has an equivalent serial order**.

### Why Is It Not Strict Serializable?

Real time requires:

```text
T1 completed before T2 started
    => T1 must precede T2.
```

Yet if T1 comes first, T2 would have to read `X=1` in this schedule. T2 read `0`, so **no** order both matches the history and respects real time.

### Diagram

```mermaid
sequenceDiagram
    participant A as Client A
    participant DB as Database
    participant B as Client B
    A->>DB: T1: WRITE X=1, COMMIT
    DB-->>A: COMMIT OK
    B->>DB: T2: BEGIN, READ X
    DB-->>B: X=0 (old snapshot)
    Note over A,B: Serializable under order T2→T1
    Note over A,B: Not strict: real time requires T1→T2
```

**Takeaway:** once a user receives **COMMIT OK**, a subsequent transaction starting afterward that still reads pre-commit state can satisfy a real-time-unconstrained serializability model, yet **violates strict serializability** within the same guarantee scope.

Do not infer from this example that every engine advertising `SERIALIZABLE` serves stale snapshots by default; this is **a history distinguishing the two definitions**, not mandatory product behavior.

## 6. When Two Transactions Overlap, What Does Strict Serializability Require?

Suppose:

```text
T1: |--------- BEGIN ... COMMIT ---------|
T2:        |--------- BEGIN ... COMMIT ---------|
```

T2 started before T1 returned its completion response, so **no real-time edge forces T1→T2 or T2→T1 from those two intervals alone**.

Strict serializability still requires:

- An equivalent serial order exists.
- That order respects all read/write constraints in the history.
- Any **non-overlapping** pairs of transactions respect real time.

For instance, T2 might observe T1's write before T1's response returns if commit/visibility semantics allow and the history stays consistent; yet no impossible cycle of transaction constraints may arise.

A common misconception is “strict means transactions always commit in request-arrival order.” False: when two transactions overlap, the engine may pick any valid order permitted by its concurrency protocol and observations.

## 7. Quick Comparison Table

| Question | Serializability | Strict Serializability |
| --- | --- | --- |
| Can every transaction be viewed as part of a serial schedule? | **Yes** | **Yes** |
| Can transactions execute physically in parallel? | **Yes** | **Yes** |
| Protects multi-object invariants within a proper transaction? | **Yes**, if all relevant operations sit inside the transaction and protocol holds | **Yes**, under the same conditions |
| Enforces completion-before-invocation real-time order? | **No** | **Yes** |
| Must a new transaction starting after COMMIT OK see prior effects in the same guaranteed scope? | Not decided by pure serializability alone | Yes, if the read uses a guaranteed transaction/API |
| Equivalent to transaction-level linearizability? | No | Typically **yes** by history definition |
| Automatically guarantees data survives power loss? | No | No; durability is a separate axis |
| Automatically covers caches/search/queues outside the DB? | No | No |
| Automatically protects external payment gateway side effects? | No | No |

**“Strict” here refers to real-time ordering, not stronger fsync or longer transactions.**

## 8. Per-Key Linearizability Is Insufficient for Multi-Object Transactions

**Linearizability** of one object states that operations on that object appear atomic in an order respecting real time.

Suppose a system has two keys A and B; each individual `SET`/`GET` is linearizable. You can still run two separate commands:

```text
Initial: A=100, B=100.

WRITE A=90       -> success.
READ A=90        -> success.
READ B=100       -> success.
WRITE B=110      -> success.
```

Each key individually has a valid history. Yet the reader observed total 190, breaking the invariant of transferring 10 if the app promised an atomic transfer.

**Per-key linearizability ≠ multi-key serializability.**

If the application needs a transfer to be atomic across both A and B, two separate WRITEs are insufficient no matter how strong each single-key write is. You need a **multi-object transaction** with the chosen guarantee or a different domain model.

### Do Not Confuse Transaction Write Atomicity With Separate GETs

Even when a transfer commits **atomically inside a transaction**, readers must place both reads of A and B inside **the same read-only transaction/snapshot** to verify the sum at one logical instant. Two separate `GET`s separated by another transaction's commit can return values from two different points in time.

Database guarantees must be applied at **the exact boundary the application relies on**.

## 9. Under What Conditions Does “Serializability” Protect Invariants?

Example invariant:

\[
A.balance + B.balance = C
\]

If the transfer transaction reads A/B and writes both, a serializable schedule guarantees equivalence to a valid serial order. Yet to actually keep the invariant safe, you also need:

1. Every writer capable of affecting the invariant **uses the proper protocol**.
2. The transaction reads enough state or predicates for the decision.
3. The transaction aborts if state no longer meets preconditions.
4. No side effects assumed atomic occur outside the transaction.
5. Transaction boundaries stay within **what the product actually supports**.
6. Reads driving decisions use sufficient consistency.

If a background script directly edits `A.balance` outside transactions or another system modifies balances outside the database, serializability of the remaining transactions **does not protect the whole business**.

## 10. Snapshot Isolation (SI) Does Not Equal Serializability

Many NoSQL engines use **MVCC** so transactions read a consistent snapshot. **Snapshot isolation (SI)** prevents anomalies like reading uncommitted changes and can block two transactions writing the exact same document via conflict protocols.

However, SI is not serializable by default, because transactions reading multiple shared objects and **writing disjoint objects** can both commit, breaking invariants.

Famous example: **write skew**.

## 11. Write Skew: Both Doctors Leave the Shift

Invariant:

```text
Every shift must have at least one doctor ON_CALL.
```

Initial data:

```json
{
  "doctorId": "A",
  "onCall": true,
  "version": 4
}
```

```json
{
  "doctorId": "B",
  "onCall": true,
  "version": 9
}
```

Two transactions execute concurrently on the same snapshot:

```text
T1:
    READ A.onCall=true
    READ B.onCall=true
    Sees B still on call -> SET A.onCall=false.

T2:
    READ A.onCall=true
    READ B.onCall=true
    Sees A still on call -> SET B.onCall=false.
```

Because T1 writes A and T2 writes B, an SI engine may let both commit since there is no direct write-write conflict on the same document.

Result:

```text
A.onCall = false
B.onCall = false

Nobody left on call -> invariant violated.
```

### Why Is It Not Serializable?

Try order `T1→T2`:

```text
After T1, A=false and B=true.
T2 must see only B left on call.
T2 must not take B off call.
```

Try order `T2→T1`: symmetrically, T1 must not take A off call.

Since both transactions acted on “the other doctor is still on call” and both committed, **no serial order is valid under this logic**.

### Why Are Per-Document Versions Still Insufficient?

Suppose T1 updates A with `WHERE A.version=4`, and T2 updates B with `WHERE B.version=9`. Both predicates pass because neither touches the other's document. Per-document versions prevent **lost updates on that single document**, not the **A OR B** invariant.

Solutions include supported serializable transactions, a shared **guard record/version**, or an aggregate model keeping the invariant inside one atomic update unit.

## 12. Distinguishing Related Anomalies

| Phenomenon | Example | What to Check |
| --- | --- | --- |
| **Dirty read** | Reads uncommitted write that later aborts | Isolation blocking uncommitted reads |
| **Non-repeatable read** | Inside one transaction, second read of a key differs from first | Snapshot/locking semantics |
| **Read skew** | Reading related keys from two unsynchronized states | Shared snapshot / transactional read |
| **Lost update** | Two writers compute from the same old value, one overwrites the other | Conditional writes, OCC, transactions |
| **Write skew** | Two transactions read a shared invariant, write disjoint objects | Serializable transactions or guards |
| **Phantom** | Predicate query gains/loses rows due to concurrent writers | Predicate/range conflict protection |
| **Stale read after commit** | Transaction starting after COMMIT OK still sees pre-commit copy | Real-time order / strict serializability |

Stronger consistency models eliminate more anomalies, yet always check **the exact API/transaction boundary**. A read from a GSI or cache does not automatically share the source transaction's guarantee scope.

## 13. Phantoms: Invariants Over Result Sets, Not Just IDs

Suppose a room-booking system enforces:

```text
In room R1 at slot 10:00,
at most one CONFIRMED reservation.
```

Two transactions:

```text
T1:
    QUERY reservations WHERE room=R1 AND slot=10:00 AND confirmed
    -> none.
    INSERT reservation A.

T2:
    QUERY same predicate
    -> none.
    INSERT reservation B.
```

If transactions only lock/version existing rows and do not protect **the predicate “no reservation exists”**, both can insert. This is a **phantom / serialization anomaly**.

A truly serializable transaction with predicate reads and writes must detect or prevent outcomes unexplainable by any serial schedule.

Another approach when supported is modeling the slot as **one unique key** and using a conditional insert:

```text
PK = ROOM#R1#SLOT#2026-11-14T10:00
Condition: key does not exist yet
```

A unique key shrinks a multi-record predicate problem into a single conditional write. However, it only works when all rules and uniqueness truly encode into that key/condition.

## 14. Neither Serializability nor Strict Serializability Replaces Atomicity

Saying “the database is serializable” does not mean arbitrary sequences of application statements automatically bundle into one transaction.

Two operations:

```text
PUT A=90
PUT B=110
```

if outside a multi-object transaction, may be treated by the engine as **two separate single-operation transactions**. A reader interleaving between them can see new A and old B without violating per-command serializability.

Correct boundary:

```text
BEGIN TRANSFER
    assert A >= 10
    decrement A by 10
    increment B by 10
COMMIT TRANSFER
```

Translate this into the actual transaction API of your chosen NoSQL store. Never put two separate statements in one Java method and call it a transaction.

Likewise, a **read-only transaction** must read both A and B at one snapshot/serialization point to verify a consistent sum.

## 15. Formal History: Invocations, Responses, Reads, and Writes

To analyze both guarantees, write histories as:

```text
inv(T1)       T1 begins
r1(X)=0       T1 reads X=0
w1(X)=1       T1 writes X=1
commit(T1)    T1 commit acknowledged

inv(T2)       T2 begins
r2(X)=0       T2 reads X=0
commit(T2)    T2 finishes
```

When `commit(T1)` returns **before** `inv(T2)`, strict serializability adds the real-time edge:

\[
T_1 \rightarrow T_2
\]

Yet `r2(X)=0` reading pre-`w1(X)=1` state implies:

\[
T_2 \rightarrow T_1
\]

The two constraints contradict, so this history is not strict-serializable.

### Do Not Inspect Commit Timestamps Alone

A database may assign commit timestamps using logical or hybrid clocks. Those timestamps **do not automatically prove** outcomes respect real time. You must know when transactions were acknowledged, when reads began, and how timestamps/read barriers are actually enforced.

## 16. Serialization Graphs and Dependency Constraints

One way to reason about serializability is tracking **dependencies** between transactions:

- **Write→Read (WR):** T2 reads a value written by T1.
- **Write→Write (WW):** two transactions write the same object with a version order.
- **Read→Write / anti-dependency (RW):** T1 reads a state or snapshot prior to T2 writing a relevant change.

Write skew example:

```text
T1 reads B=true.
T2 writes B=false.
    => T1 has an anti-dependency edge toward T2.

T2 reads A=true.
T1 writes A=false.
    => T2 has an anti-dependency edge toward T1.
```

Dependencies form a cycle:

```mermaid
flowchart LR
    T1[Transaction T1] -->|RW on B| T2[Transaction T2]
    T2 -->|RW on A| T1
```

A cycle cannot be satisfied by any serial order for that history.

### Note on Formal Verification

For **conflict-serializability** in classic schedules, an acyclic precedence graph is the standard criterion. For **multi-version MVCC histories**, exact reasoning requires tracking which version was read, version order, predicates/ranges, and isolation semantics—not merely counting pairs of transactions touching the same key.

For strict serializability, also add **real-time edges** from completed transactions to subsequently invoked transactions. A history can have an acyclic read/write dependency graph yet **form a cycle once real-time edges are added**.

## 17. Serializability Is Not One Specific Algorithm

A database can achieve serializable execution via different techniques:

| Technique | Core Idea | Key Trade-Offs |
| --- | --- | --- |
| **Two-phase locking (2PL)** | Transactions acquire/manage locks per protocol to ensure compatible ordering | Contention, deadlocks, wait times |
| **Optimistic Concurrency Control (OCC)** | Execute optimistically, validate read/write sets before commit | Higher abort/retry rates under high contention |
| **Serializable Snapshot Isolation (SSI)** | Use snapshots and detect dangerous dependency cycles | Tracking overhead, transaction aborts |
| **Timestamp-ordering protocols** | Assign logical orders and enforce compatible access | Coordination cost, clock/order management |
| **Single sequencer / leader** | Serialize operations through one authority | Hotspots, failover, scope limits |
| **Distributed transaction protocols** | Coordinate across shards/participants | Network round trips, recovery, availability |

Having MVCC does not mean serializable; having locks does not mean strict; having consensus for metadata does not make every transaction read path strict.

### Does “Strict 2PL” Equal “Strict Serializability”?

**Strict two-phase locking** refers to holding certain locks until commit/abort to avoid non-recoverable schedules or dirty reads. It is a **locking protocol** term.

**Strict serializability** is a **transaction-history guarantee** combining serializability with real-time order. Both names share “strict,” yet must not be treated as identical definitions based on the name alone.

In a concrete design, strict 2PL combined with appropriate commit/visibility rules can implement very strong histories; always verify both transaction scope and read paths.

## 18. Strict Also Requires Respecting Real Time

An engine may maintain a serialization order via transaction IDs or logical timestamps, yet strict serializability requires that order to match **non-overlapping transactions in real time**.

Mechanisms vary by architecture:

1. **Single-writer / leader authority** per transaction scope, routing post-commit reads to sufficiently fresh state.
2. **Consensus / commit ordering** across participants so all sides agree on committed transactions.
3. **Read barriers** or snapshot timestamps ensuring transactions starting after a commit never read prior to that commit.
4. **Clock and uncertainty management** in systems using global timestamps.
5. **Commit wait** or equivalent techniques aligning acknowledgment time with external order.
6. **Failover fencing** preventing old leaders from confirming invalid writes.
7. **Recovery protocols** preserving committed state and read visibility across faults.

Not every system uses all techniques. What matters is proving **end-to-end guarantees**; raising replication factor or using single-command quorums does not imply multi-object strict serializability.

## 19. Does “Read After Commit” Always See the New Value?

It depends on **whether the read path belongs to the same guarantee scope**.

Example:

```text
T1: updates source, COMMIT OK.
T2: starts after T1, reads source via strong read transaction.
T3: starts after T1, yet reads un-invalidated Redis cache.
```

If the source provides strict serializability across T1/T2, T2 must see state consistent with T1. Yet T3 reading an **external cache** can still see stale data; the database does not automatically extend its guarantee to external caches.

Similarly:

- Search indexes via CDC may lag by seconds.
- GSIs / asynchronous read models may lag.
- Eventual-only replicas may return stale snapshots.
- Analytics warehouses sit outside the operational transaction domain.
- Event consumers may process updates out of order.

To advertise an API as “GET right after update always sees it,” specify **where GET reads from**, routing, cache invalidation, and consistency tokens / read barriers.

## 20. Session Guarantees vs. Global Real-Time Order

Some applications only need:

- **Read-your-writes:** a client reads back its own writes.
- **Monotonic reads:** a session never regresses to an older snapshot.
- **Monotonic writes:** a session's writes apply in order.
- **Writes-follow-reads:** causally related operations preserve order.

These guarantees are useful and often cheaper than global strict serializability, yet they are not equivalent to it.

Example with two distinct clients:

```text
Client A:
    PUT X=1 -> SUCCESS.

Client B (different session):
    starts GET X after SUCCESS;
    GET X=0 from stale replica.
```

A's read-your-writes still holds. B's monotonic reads still holds if B never saw `X=1` earlier. Yet this history is **not strict-serializable** if PUT and GET belong to the same strict-promised scope.

**Strict serializability is not just “my session sees my writes.”** It constrains non-overlapping transactions across different clients too.

## 21. Causal Consistency and Serializability Do Not Replace Each Other

Causal consistency focuses on **cause-and-effect order**. Independent updates can be observed in different orders across replicas depending on the model.

Serializability focuses on **all transactions** forming a single sequential order, even across concurrent independent updates.

Never collapse all consistency models onto one simple ladder ignoring scope and timing:

```text
Per-object linearizability:
    strong per key, insufficient for multi-key invariants.

Causal / session consistency:
    respects causality/sessions per contract,
    insufficient for a serial order of all transactions.

Serializable transactions:
    serial order of transactions,
    does not require real-time order.

Strict-serializable transactions:
    serial order plus real-time order.
```

One system can expose different guarantees across different APIs. Marketing labels never substitute for inspecting actual **transaction semantics and read concerns**.

## 22. Read-Only Transactions Matter Too

Many engineers focus only on atomic writes. Yet when reading multiple objects for reporting or decisions, **read-only transactions** need consistent snapshots.

Example:

```text
Opening state:
    Account A = 100
    Account B = 100

T_transfer moves 10 from A to B.

T_report:
    READ A
    READ B
    RETURN SUM
```

If `T_report` begins completely **after `T_transfer` committed and responded**, strict serializability requires the sum to reflect post-transfer state (still 200), along with any other completed updates.

If `T_report` **overlaps** `T_transfer`, the engine may order the report before or after the transfer, yet must never produce 190 or 210 from a non-transactional partial view.

### Never Treat Two Separate Point Reads as One Transaction

Application code:

```java
long a = accountRepository.getBalance("A");
long b = accountRepository.getBalance("B");
return a + b;
```

is not automatically a consistent read-only transaction if both `getBalance` calls run as independent requests. Use a transaction/snapshot read API or an appropriately consistent materialized aggregate.

## 23. Serializable Transactions and Snapshot Isolation in MongoDB

MongoDB supports **multi-document transactions** in eligible deployments. However, distinguish:

- **Atomic commit/abort** of writes inside the transaction.
- **Read concern** (e.g., `snapshot`) and how the transaction reads a consistent snapshot.
- **Write concern** controlling acknowledgment/durability per config.
- Actual **isolation semantics**—do not equate snapshot isolation with serializability.
- **Reads outside transactions** via replicas/caches may carry different semantics.

Conceptual business flow:

```javascript
// Shell/driver transaction pseudocode:
// 1. startSession()
// 2. startTransaction(...) with chosen read/write concern.
// 3. read relevant documents.
// 4. check invariant.
// 5. perform updates inside transaction.
// 6. commitTransaction().
```

**Wrapping write skew inside a snapshot transaction is not enough by itself** to enforce multi-document invariants. For instance, two doctors updating two separate documents may need a shared **guard document** updated by both or a stronger conflict-detection protocol.

### Illustrative Guard Document

```text
oncall_guard:
    shiftId = S1
    activeDoctors = 2
    version = 10

To take one doctor off call:
    conditionally update guard when activeDoctors > 1
    and increment version / decrement activeDoctors,
    while updating the doctor record in the same transaction.
```

When both transactions contend on **the same guard record**, they no longer write disjoint documents. Both guard and doctor updates must share transaction atomicity/recovery; splitting them into uncoordinated steps breaks the invariant.

Never claim all MongoDB configurations provide strict serializability across every combination of transactions and read paths. Always verify version docs, topology, concerns, failovers, and transaction limits.

## 24. DynamoDB: Transactional APIs vs. Regular Query/Scan

DynamoDB provides transactional APIs such as **TransactWriteItems** and **TransactGetItems** within documented service scopes and limits. They enable multi-item atomic writes or transactional reads.

Example two-item state transition:

```text
TransactWriteItems:
    Update item account A:
        condition availableBalance >= amount
        and version condition if needed
        decrement balance

    Update item account B:
        increment balance

    Put item transferOperation:
        unique operationId
        condition item does not exist
```

This is a domain model, not a complete API payload.

Checks to verify:

- Are item counts and sizes within transaction limits?
- Which actions/conditions can target the same item?
- Which request types receive **transactional isolation**, and at what exact level?
- Do strong `GetItem`, `Query`, `Scan`, `BatchGetItem`, and **GSIs** share `TransactGetItems` semantics?
- Do Cross-Region / Global Tables or replication alter the guarantee scope?
- How are post-commit timeouts resolved via `operationId` / client tokens and readbacks?

Never assume from **atomic `TransactWriteItems`** that querying a GSI updated by it is immediately strict-serializable. GSIs are separate read paths with their own service consistency rules.

## 25. Cassandra and ScyllaDB: Narrow-Scope LWTs Are Not General Multi-Object Transactions

In CQL, **lightweight transactions (LWT)** support conditional operations such as:

```sql
UPDATE profiles_by_id
SET display_name = ?, version = ?
WHERE tenant_id = ? AND profile_id = ?
IF version = ?;
```

LWTs provide atomic compare-and-set within **product/version-supported scope**, generally suited to invariants scoped to one partition or constrained key set.

However:

- An `IF` clause on one row does not protect invariants spanning **multiple independent partitions**.
- CQL batches do not become **general-purpose serializable SQL transactions**.
- Regular read/write consistency levels / quorums do not create multi-object serializable transactions.
- Replica repair, compaction, and tombstones handle other concerns—not transaction isolation.
- Event-driven materialized/query tables can lag and sit outside the source transaction.

For instance, “at least one doctor on call” across two partitions cannot be made serializable simply via two independent LWTs. You need a **shared authority/guard unit** or coordinated workflow.

## 26. Redis: Atomic Commands/Scripts vs. Distributed Transactions

Redis offers single-key atomic commands, **MULTI/EXEC**, **WATCH**, and Lua scripts. These prevent many concurrency bugs within their supported execution scope.

Example script on two hash fields in one key:

```lua
local active = tonumber(
    redis.call("HGET", KEYS[1], "activeDoctors") or "0"
)
if active <= 1 then
    return {0, "LAST_DOCTOR"}
end

redis.call("HINCRBY", KEYS[1], "activeDoctors", -1)
redis.call("HINCRBY", KEYS[1], "version", 1)
return {1, "APPLIED"}
```

Within a single key and eligible Redis instance/cluster slot, the script executes compare-and-update without interleaving commands.

Yet distinguish clearly:

- **Command/script execution atomicity** is not strict serializability across arbitrary keys, shards, and regions.
- `WATCH` detects modifications within one transaction window, without creating a global multi-partition serial order.
- Redis Cluster restricts multi-key operations across hash slots.
- Replicas and persistence carry their own semantics for stale reads, crash recovery, and ACKs.
- If a script guards a **guard key** while doctor records live elsewhere, you still need a cross-store consistency protocol.

Never scatter related keys across different shards and expect `MULTI/EXEC` or Lua to create a distributed transaction.

## 27. Strongly Transactional Distributed Systems and External Consistency

Some distributed databases are built to provide **serializable or strict-serializable transactions** within documented scopes. In systems literature, **external consistency** is often used to describe serializability that respects transaction real-time order.

Distributed databases such as **Google Cloud Spanner** are often cited when discussing external consistency. Still, never treat one product name as proof that every read mode, replica, API, and external integration shares the same guarantee.

When evaluating a product, determine:

1. Across **how many keys, partitions, or shards** can a transaction span?
2. Is true isolation snapshot, serializable, or strict serializable?
3. Do **read-only transactions** share the exact same guarantee?
4. Do follower/secondary/cross-region reads expose stale or bounded-staleness modes?
5. Are there limits on duration, payload size, item count, or write rate?
6. During failover or network partition, do requests block/reject or read stale?
7. On post-commit timeouts, how do clients verify outcomes?
8. Are components **outside** the transaction domain (caches, search, queues) protected?

Even a system marketed as “strongly consistent” requires analyzing **strong at what level**: single key, single read, single transaction, or full real-time order across multi-object transactions.

## 28. Multi-Shard and Two-Phase Commit: Atomicity Is Not Automatically Strict Serializability

Suppose a transfer must update Account A on shard 1 and Account B on shard 2.

A distributed commit protocol might run phases:

```text
Coordinator:
    1. Prepare participants.
    2. Each shard records preparation / required locks.
    3. Decide COMMIT or ABORT.
    4. Propagate decision and recover on failures.
```

**Two-phase commit (2PC)** coordinates **atomic commit decisions**, yet 2PC alone **does not define the isolation level** or real-time ordering across all transactions. It must pair with concurrency control, recovery, and read visibility rules.

Costs include:

- Cross-shard network round trips.
- Longer-held locks or version validation windows.
- Participant/coordinator failures and recovery.
- Conflict retries, timeouts, and uncertain commit outcomes.
- Transaction log and metadata overhead.
- p99 latency rising with participant count and geographic distance.

If workloads constantly transact across dozens of shards, revisit data modeling and aggregate boundaries rather than assuming turning on strong transactions everywhere will perform adequately.

## 29. Network Partitions, Availability, and Read Staleness

Suppose a multi-region cluster suffers a network partition. Transaction T1 commits in Region A, while Region B cannot immediately learn that state.

If Region B accepts a new read transaction and returns an old snapshot, it can violate strict serializability within that cluster-wide scope. To uphold strong guarantees, the system may have to:

- Route requests to a live authority/quorum.
- Wait for connectivity recovery or read barriers.
- Reject/time out requests when fresh state cannot be confirmed.
- Prevent an old leader from confirming unauthorized writes.
- Use a transaction protocol with accurate commit recovery.

**Strict serializability carries latency and availability costs in certain failure scenarios.** You cannot guarantee immediate responses to all reads/writes on every side of a network partition while simultaneously guaranteeing global real-time transaction order without appropriate coordination and assumptions.

Document **failure behavior** right alongside your consistency model rather than merely quoting an isolation level name.

## 30. Durability and Strict Serializability Are Two Different Axes

A transaction can execute in strict-serializable order in memory, yet if the server returns COMMIT OK before meeting durability policy and loses power, the write vanishes. That is a **durability problem**, not another definition of serializability.

Axes to keep separate:

| Axis | Question |
| --- | --- |
| **Atomicity** | Do multi-object writes in a transaction commit/abort together? |
| **Isolation / serializability** | Which histories do concurrent transactions observe? |
| **Real-time order** | Do transactions starting after a prior completion observe consistent state? |
| **Durability** | After crash/failover, do ACKed writes survive per contract? |
| **Availability** | During network partitions, can requests keep completing? |
| **Read-model freshness** | How closely do search/caches/materialized views follow the source? |
| **Idempotency** | Does retrying the same `operationId` trigger side effects twice? |

A sound system addresses these axes **independently yet cohesively**. Never say “it's strict so we don't need backups,” or “it's serializable so a commit timeout definitely failed.”

## 31. Unknown Commit Outcomes: The Transaction May Have Succeeded

A multi-object transaction:

```text
Client sends COMMIT.
Database decides COMMIT.
Response is lost due to network timeout.
Client observes TIMEOUT.
```

The client does not know whether the transaction committed. Blindly re-running the entire workflow to create orders, deduct inventory, and charge payment risks duplicate data or side effects.

Typical handling requires:

- Unique `operationId` / idempotency keys.
- Recording operation status inside the same transaction whenever feasible.
- An API to look up outcome by `operationId`.
- Protocol-level commit retries where supported by SDKs.
- Never re-emitting payment/email before resolving status.
- Reconciliation when commit states across participants are uncertain.

**Strong isolation does not replace idempotency.** Strict serializability governs transaction histories inside the database; it does not eliminate lost network responses.

## 32. Java: Expressing a Transfer Inside One Transaction

The snippet below is **vendor-neutral Java pseudocode**. Interfaces must be implemented with your chosen NoSQL store's real transaction API providing sufficient isolation.

```java
public final class TransferService {
    private final TransactionalDatabase db;

    public TransferService(TransactionalDatabase db) {
        this.db = db;
    }

    public TransferResult transfer(
            String tenantId,
            String fromId,
            String toId,
            long amountMinor,
            String operationId) {

        if (amountMinor <= 0 || fromId.equals(toId)) {
            return TransferResult.invalid();
        }

        return db.runTransaction(tx -> {
            // Transactional reads: both accounts inside tx scope.
            Account from = tx.readAccount(tenantId, fromId);
            Account to = tx.readAccount(tenantId, toId);

            if (from == null || to == null) {
                return TransferResult.notFound();
            }

            // Deduplicate by operationId within the same atomic scope.
            if (tx.operationExists(tenantId, operationId)) {
                return tx.previousResult(tenantId, operationId);
            }

            if (from.balanceMinor() < amountMinor) {
                return TransferResult.insufficientFunds();
            }

            // Both writes and operation marker commit together.
            tx.updateBalance(
                tenantId, fromId, from.balanceMinor() - amountMinor
            );
            tx.updateBalance(
                tenantId, toId, to.balanceMinor() + amountMinor
            );
            tx.recordOperation(tenantId, operationId, amountMinor);

            return TransferResult.applied();
        });
    }
}
```

This snippet is **not runnable code**: `TransactionalDatabase`, `Account`, `TransferResult`, and exception/retry mechanics are omitted; names illustrate transaction boundaries.

### Requirements for a Real Implementation

- Reading and writing A/B share the same **serializable transaction** or equivalent strong protocol.
- If strictness is required, the API/database must enforce **real-time order** across non-overlapping transactions.
- `operationId` uniqueness is enforced within transaction scope to prevent duplicates.
- Integer arithmetic checks bounds and prevents overflow.
- Transactions aborted by conflicts emit zero external side effects.
- On unknown commit outcomes, look up `operationId` rather than blindly re-executing.
- The client is authorized on both accounts.
- If the transaction API provides only snapshot isolation, multi-object read-then-write flows still require write-skew analysis and guards.

### A Bug to Avoid

If `operationExists` runs **outside** the transaction or lacks uniqueness enforcement, two concurrent requests with the same `operationId` can both see “not found” and transfer money twice.

## 33. Testing Serializability via Barrier-Synchronized Write Skew

A test actively provoking conflicts:

```text
Given:
    A.onCall = true
    B.onCall = true

T1:
    Begin transaction.
    Read A and B: both true.
    Wait at barrier.

T2:
    Begin transaction.
    Read A and B: both true.
    Wait at barrier.

Release barrier:
    T1 sets A.onCall = false.
    T2 sets B.onCall = false.
    Both attempt to commit.
```

**Expected outcomes if transactions promise serializability and protect the invariant:**

- Both must never commit leaving `A=false, B=false`.
- At least one transaction must block/abort/retry, or business validation must reject on re-evaluation.
- Final state retains at least one doctor on call.
- Any retried transaction must re-read fresh state and re-evaluate conditions rather than blindly replaying stale updates.

If both commit and both doctors are off call, the history is not serializable for that logic.

### Avoid Fake Tests

If a test runs T1 to completion before starting T2, it **never triggers write skew**. Use a barrier so both transactions read the same older snapshot before racing to commit.

## 34. Testing Strict Serializability Across Real Time

A test separating serializable from strict:

```text
Initial:
    X = 0.

Client A:
    T1 BEGIN.
    T1 WRITE X = 1.
    T1 COMMIT.
    Wait for COMMIT OK completion.

Client B:
    Only after A's COMMIT OK:
    T2 BEGIN.
    T2 READ X.
    T2 COMMIT.

Expected:
    T2 must not return X=0
    if T1 and T2 share a strict-serializable contract.
```

### Why Verify Response-Before-Invocation?

If B starts before A receives its response, the two transactions **overlap**. T2 reading `X=0` then matches `T2→T1`; do not call that a strictness violation based solely on internal timestamps.

Thus the test must enforce a reliable **happens-before** edge:

```text
A receives commit response.
A sends a direct signal to B.
B begins T2 only after receiving that signal.
```

Comparing unsynchronized clocks across two machines can mislead. Direct barriers/signals reliably prove completion-before-invocation.

### Multi-Region Testing

Repeat with B reading from another region/follower, **only when that read API is advertised under the same strict contract**. If reading in an explicitly stale/eventual mode, seeing stale data reflects that API's contract rather than a violation in the main transaction engine.

## 35. Testing Multi-Object Atomicity: Atomic Reads and Writes

For transfer `A→B`:

```text
Initial:
    A=100, B=100.

T_transfer:
    atomically move 10 from A to B.

T_report:
    read A and B inside a read-only transaction.
```

Under serializable transactions:

```text
T_report may match reading before the transfer:
    A=100, B=100, total=200

Or after the transfer:
    A=90, B=110, total=200
```

Yet it must never return:

```text
A=90, B=100, total=190
```

when both reads lie inside **the same serializable transaction** and no other logic alters the sum.

If `T_report` begins **after `T_transfer`'s COMMIT OK** under a strict contract, it must reflect post-transfer state (alongside any other validly ordered completed transactions).

Test under concurrent load, multiple partitions/shards, and failovers. Running once rarely catches rare anomalies.

## 36. Testing Phantoms and Predicate Conflicts

Another test:

```text
Initial:
    No reservations for room R1, slot 10:00.

T1:
    QUERY confirmed reservations for slot -> 0.
    INSERT reservation A.
    COMMIT.

T2:
    QUERY same predicate -> 0.
    INSERT reservation B.
    COMMIT.
```

Hold both transactions overlapping at a barrier so both observe “no booking yet.”

If **the invariant is at most one reservation** and transactions hold the proper predicate/invariant, both A and B committing confirmed creates a history impossible under any valid serial schedule of business logic.

A serializable implementation must abort/reject one or enforce a unique slot key/guard. Never test only “each individual insert succeeded atomically.”

## 37. Testing Timeouts, Failovers, and Transaction Retries

Beyond normal two-transaction schedules, actively inject:

| Scenario | What to Verify |
| --- | --- |
| **Commit response lost** | No duplicate side effects; `operationId` state is queryable |
| **Leader failover** | ACKed transactions do not vanish outside durability contract |
| **Stale follower read** | Strict APIs never return pre-commit snapshots after COMMIT OK |
| **Two writers / write skew** | Multi-object invariants hold |
| **Phantom insert** | Never creates duplicate slot bookings when domain forbids it |
| **Network partition** | System blocks/rejects/fails over per contract without silent downgrade |
| **Transaction retry** | Retries re-run validation without repeating side effects |
| **Cross-shard transfer** | Read transactions never observe half-applied transfers |
| **Long-running read** | Consistent snapshot/serialization without mixing timestamps |
| **Cache/search lag** | Explicitly scoped outside transactions or synced per API guarantee |
| **Migration / mixed writers** | No legacy weak write path bypasses invariants |
| **Multi-region concurrent writes** | Published conflict resolution / authority holds |

For distributed systems, log **invocation/response histories and read/write values**, not just final database snapshots.

## 38. Analyzing Histories With Automated Checkers

A concurrency test can log events such as:

```json
{
  "client": "B",
  "operation": "read_transaction",
  "invokeNs": 5100000000,
  "responseNs": 5200000000,
  "reads": [
    {"key": "A", "value": 90},
    {"key": "B", "value": 110}
  ],
  "result": "COMMITTED"
}
```

Across different machines, per-host nanosecond timestamps **cannot be directly compared**. Prefer causal signals, client ordering, transaction IDs, and synchronized test harnesses, or collect histories on a trusted timeline.

Tools in the **Jepsen/Elle** family help analyze asynchronous histories, dependency cycles, and isolation anomalies against declared models, though results depend heavily on instrumentation, coverage, and checker assumptions.

### Observational Limits

- One clean run without anomalies **is not absolute proof** of serializability.
- Checking only final state misses transient stale reads.
- Testing single keys misses multi-key write skew.
- Testing on one node misses failover and replica lag.
- Clock skew can misclassify overlapping transactions.
- Cache reads outside the transaction domain must be labeled separately.
- `UNKNOWN`/`TIMEOUT` outcomes must be preserved rather than coerced into `ABORT`.

Always document **exact tested scope and uncovered gaps**.

## 39. Data Modeling Patterns to Reduce Distributed Transaction Needs

Some multi-object serializability needs can simplify into a single authority.

### Single-Item Aggregates

If “one seat sold to at most one buyer” encodes as:

```text
PK = SHOW#S1#SEAT#A12
status = FREE | RESERVED | SOLD
version = n
```

A single-item conditional update protects that seat. Yet if ticket sales must also decrement an event-wide quota or reserve multiple seats atomically, **additional invariants** still need protection.

### Guard Records

All transactions touching a shared invariant conditionally update one **guard key**. That turns invisible read-set conflicts into explicit write conflicts, stopping write skew at the cost of a potential hot key.

### Single Writer per Entity

Route commands to a single partitioned actor/queue per entity for sequential ordering, paired with idempotency and recovery. That reduces contention without automatically granting serializability across multiple entities/queues.

### Intentional Denormalization

Build fast read models accepting eventual consistency for screens not making strict business decisions. Never use lagging read models to authorize inventory or uniqueness without an authoritative check.

**Consistency design is choosing where to enforce invariants**, not cranking every query to maximum isolation regardless of cost.

## 40. Cost and SLOs of Strict Serializability

Compared to eventually consistent reads from a nearby replica, strict-serializable transactions may require:

- Coordinating across shards/participants.
- Reading from authorities/quorums or waiting on read barriers.
- Validating read/write sets.
- Transaction logging and recovery protocols.
- Waiting to resolve commit ordering or clock uncertainty.
- Retrying after transaction conflicts.
- Rejecting/blocking during network partitions when safety cannot be verified.

Yet **there is no universal constant latency multiplier** saying strict is “N times slower.” Cost depends on topology, regional distance, data co-location, conflict rates, transaction size, and implementation.

Metrics to track:

```text
transaction_commit_latency_p50_p95_p99
read_only_transaction_latency_p95_p99
transaction_abort_ratio
serialization_conflict_rate
cross_shard_participants_per_transaction
commit_unknown_outcomes_total
retry_attempts_per_operation
leader_failover_pause
replica_read_staleness
transaction_log_growth
hot_guard_key_contention
```

When comparing against weaker alternatives, measure **correctness** too: lower latency that allows overbooking, overselling, or lost funds is not an acceptable improvement.

## 41. Choosing Guarantee Levels by Business Need

| Scenario | Candidate Guarantee | Reason |
| --- | --- | --- |
| View counts / trending scores | Atomic increment or eventual aggregate | Optimizes throughput if slight drift is acceptable |
| Single-document user profile edit | CAS / version on the document | Blocks lost updates within one record |
| One seat, one booking | Conditional write on seat key | Encodes uniqueness into one authority |
| Two-account money transfer | Serializable multi-object transaction; strict when real-time order is required | Protects balance conservation and confirmation order |
| At least one doctor per shift | Serializable transaction or shared guard | Prevents write skew |
| Analytics dashboards | Consistent snapshot or eventual per SLA | Global real-time unnecessary |
| Reading status right after checkout | Read-after-write under same contract; strict for cross-client real-time | Never show pre-commit state after confirmation |
| Search after update | Freshness SLA / read model | Usually outside transaction domain |
| Multi-seat simultaneous booking | Multi-seat/guard transaction where supported | All-or-nothing plus uniqueness |
| Multi-object config edits | Serializable / strict by impact | Avoids temporarily contradictory policies |

A product can mix **multiple consistency levels**: strict for money/inventory authorities, snapshots for reports, eventual for search. Crucially, APIs must never promise stronger guarantees than storage and workflows actually uphold.

## 42. Acceptance Criteria for Multi-Object Transaction Design

Example contract for ticketing:

```yaml
transactionDomain: ticket_inventory
invariants:
  - "Each seat belongs to at most one confirmed booking"
  - "Reservations and ticket ownership never conflict"
isolationRequired:
  serializable: true
  realTimeOrderRequired: true
readPaths:
  inventoryAuthority: "transactional read"
  searchCatalog: "eventually consistent, not used for booking"
failureHandling:
  commitUnknown: "lookup operationId before replay"
  conflict: "retry with bounded budget and revalidation"
acceptance:
  doubleSoldSeats: 0
  phantomBookingConflictsMissed: 0
  staleReadsAfterConfirmedCommitOnStrictAPI: 0
  duplicateOperationEffects: 0
```

This is an **illustrative template**. Real deployments must specify exact user journeys, which requests sit inside the strict contract, staleness bounds for secondary read models, topology, and product transaction APIs.

### Verification Criteria

| ID | Condition | Test |
| --- | --- | --- |
| AC-01 | Multi-object updates never expose half-applied state to transactional reads | Transfer + read-only transaction |
| AC-02 | No write skew breaks invariants | Two-doctor barrier test |
| AC-03 | No phantoms cause duplicate bookings | Concurrent predicate insert |
| AC-04 | Transactions after COMMIT OK never read pre-commit state on strict APIs | Response-before-invocation test |
| AC-05 | Per-key CAS is not mistaken for multi-key guarantees | Cross-key invariant test |
| AC-06 | Commit timeouts never produce duplicate side effects | `operationId`/idempotency test |
| AC-07 | Failover never serves invalid versions violating contract | Leader/replica failure injection |
| AC-08 | Cache/search reads remain separated from authoritative contracts | API source verification |
| AC-09 | Abort/retry budgets and p99 meet SLOs | Mixed workload load test |
| AC-10 | Shard/region boundaries verified against product docs | Topology/config review |

Never attach strict requirements to a generic database name; specify **exact transaction APIs and read/write paths**.

## 43. Exercises: Classifying Serializable and Strict Histories

### Exercise 1 — Read After Commit

```text
Initially X=0.

T1: WRITE X=10, COMMIT OK.
After T1's response:
T2: READ X=0, COMMIT.
```

**Question:** Can this history be serializable? Is it strict-serializable?

**Answer:** Serializable under order `T2→T1`; **not strict** because real time forces `T1→T2`. Assumes both operations belong to the same guaranteed scope rather than an external cache.

### Exercise 2 — Two Overlapping Transactions

```text
X=0.

T1 starts and writes X=10, response not returned yet.
T2 starts, reads X=0, and completes.
T1 returns COMMIT OK.
```

**Question:** Does T2 reading 0 automatically prove a strictness violation?

**Answer:** **Not automatically.** T1 and T2 overlap, so a serial order `T2→T1` may exist if remaining operations allow. Full history, commit semantics, and observed outcomes must be checked.

### Exercise 3 — Two Doctors

```text
A=true, B=true.
T1 reads A/B then sets A=false.
T2 reads A/B then sets B=false.
Both commit, ending with A=B=false.
```

**Answer:** Not serializable under the rule “take off call only if another doctor remains on call.” This is write skew permitted by snapshot isolation without invariant guards.

### Exercise 4 — Transfer and Read-Only Transaction

```text
Initially A=100, B=100.
Atomic transfer: A=90, B=110.
Read-only transaction returns A=90, B=100.
```

**Answer:** Equivalent to neither pre-transfer nor post-transfer state if the read-only transaction must see one serial snapshot with no other intervening changes. Hence violates transaction serializability in this model.

### Exercise 5 — Two Independent Point GETs

```text
GET A=100.
Transfer commits A=90, B=110.
GET B=110.
Application sums 100+110=210.
```

**Answer:** The two GETs **are not inside one transaction**, so they can linearize at two different points in time. Observing 210 does not prove the database violated per-GET strict serializability. The bug is the application assuming two separate requests form one snapshot.

### Exercise 6 — Booking With No Row to Lock

```text
T1 queries no booking for slot S.
T2 queries no booking for slot S.
T1 inserts booking A.
T2 inserts booking B.
Both commit.
```

**Answer:** If the invariant allows at most one booking, this is a phantom/write-skew anomaly over the result set. Use serializable transactions protecting predicates or an atomic unique/guard key.

## 44. Misconceptions to Avoid

**“Serializable means transactions physically run one by one.”** No. They can run concurrently as long as history matches some serial order.

**“Serializable automatically guarantees real-time read-after-write across all clients.”** Pure serializability does not enforce that; strict adds the real-time constraint.

**“Strict just means holding locks longer.”** No. Strict here is a transaction-history property, not a specific locking flag.

**“If each key is linearizable, a two-key transfer is serializable.”** No. Per-key strength does not compose into multi-key transactions.

**“Snapshot isolation is serializable.”** No. SI allows write skew when transactions update disjoint documents.

**“Adding a version field to every document prevents write skew.”** No. Writers modifying two different documents both pass their per-document CAS checks.

**“A batch command is always a serializable transaction.”** No. Batch semantics vary widely across products.

**“2PC automatically guarantees strict serializability.”** 2PC mainly coordinates atomic commit decisions; isolation, ordering, and read visibility are still needed.

**“Quorums mean every read sees the latest commit.”** You cannot infer that from quorums alone without inspecting protocol, topology, and read paths.

**“Because writes commit atomically, two separate GETs form a snapshot.”** No. Consistent multi-key reads require a read transaction/contract.

**“Strict serializability protects caches and search too.”** Not if those systems sit outside the transaction domain.

**“COMMIT timeout means it did not commit.”** No. Use `operationId`/idempotency and outcome lookup.

**“Strict serializability and durability are the same thing.”** No. Observation order and crash survival are separate axes.

**“One error-free run proves strictness.”** No. Histories, fault injection, and explicit scope models are required.

**“Always picking the strongest isolation makes systems faster and simpler.”** Strong transactions carry coordination overhead; apply them where invariants demand, measure latency/availability, and model data to minimize fan-out.

## 45. Process for Choosing Consistency Levels for Business Workflows

```mermaid
flowchart TD
    A[List business workflows and involved data] --> B[Identify invariants and read/write sets]
    B --> C{Invariant fits on one key?}
    C -->|Yes| D[Conditional update / CAS on authority key]
    C -->|No| E[Multi-object transaction or guard / aggregate]
    D --> F[Verify lost updates, retries, idempotency]
    E --> G{Need a serial schedule across objects?}
    G -->|Yes| H[Serializable transaction / equivalent protocol]
    G -->|No| I[Eventual/SI with reconciliation if suitable]
    H --> J{New transactions after COMMIT OK must see prior effects?}
    J -->|Yes| K[Strict serializability / external-order guarantee]
    J -->|No| L[Serializability may suffice]
    K --> M[Define read APIs and shard/region scope]
    L --> M
    I --> M
    F --> M
    M --> N[Test concurrency, real-time histories, failover]
    N --> O[Measure latency, abort rate, availability, cost]
```

Practical steps:

1. **Write down invariants:** conserved total balances, at least one doctor per shift, one sale per seat.
2. **List read/write sets:** which shards, collections, or regions hold the objects?
3. **Define transaction boundaries:** which operations must commit together, including read-only decisions?
4. **Look for single-key authorities when natural:** CAS/unique keys can be simpler than multi-shard transactions.
5. **For multiple objects**, pick serializable transactions or protocols blocking write skew and phantoms.
6. **If cross-client real-time order is required**, require strict serializability on the relevant read/write APIs.
7. **Verify product limits:** snapshots, transaction APIs, GSI/cache/replica modes, failovers.
8. **Design retries and idempotency:** conflicts must re-read and re-validate; unknown commits must be looked up.
9. **Test real histories:** write skew, predicate inserts, transfers, response-before-invocation, and network faults.
10. **Measure cost:** transaction size, p95/p99 latency, contention, partition behavior, availability.

## Conclusion

**Serializability** guarantees that concurrent transactions observe histories equivalent to **some serial order**, protecting multi-object invariants when all relevant reads and writes execute inside proper transactions. **Strict serializability** goes further by requiring that serial order **respect real time**: any transaction completing before another begins must precede it in the order.

The clearest distinction is **beginning a READ after receiving COMMIT OK yet still reading an older version**: that history can be serializable by ordering the read before the write, yet fails strict serializability within the same guarantee scope. Conversely, **per-key linearizability** can still break multi-key invariants; and **snapshot isolation** permits **write skew** even when individual documents suffer no lost updates.

In NoSQL, never infer from terms like “transaction,” “quorum,” “snapshot,” “atomic batch,” or “LWT” that a store provides strict serializability across all items, shards, and regions. Always pin down **the API, transaction scope, read paths, isolation level, real-time guarantees, and failure semantics**—then verify them with transaction histories and concrete concurrency/failover tests.

The ultimate goal is not picking the strongest buzzword, but **protecting business invariants accurately, making post-commit visibility explicit, and deliberately accepting the coordination cost needed to uphold that guarantee**.
