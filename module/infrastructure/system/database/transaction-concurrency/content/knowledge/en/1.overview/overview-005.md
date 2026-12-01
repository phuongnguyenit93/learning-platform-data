# Distinguishing Concurrency, Parallelism, and Distributed Transactions

In a multi-user system, requests can arrive simultaneously, be processed across multiple CPU cores, or span multiple services and databases. Those three scenarios often appear together, yet they describe **three distinct dimensions**:

- **Concurrency:** multiple tasks have overlapping execution windows; their steps can interleave.
- **Parallelism:** multiple tasks actually execute at the exact same instant across separate processing resources.
- **Distributed transaction:** a business change requires coordinating writes or transactional decisions across multiple nodes, databases, or resource managers.

For databases, the key questions are respectively: **how transactions interact with one another**, **which resources execute them**, and **who is responsible for maintaining consistency when data resides in multiple places**.

## 1. Concurrency: Multiple Transactions Can Interleave

Consider two transactions `T1` and `T2` both purchasing the last unit in inventory. Both begin before the other finishes. The database management system (DBMS) can arrange their reads, writes, locks, and waits into a **schedule**.

Example of an interleaved schedule:

```text
Time →
T1: BEGIN ── read stock ─────────── update ── COMMIT
T2: ───────── BEGIN ── read stock ────────── update ── COMMIT
```

This is **concurrent** processing even if only one operation occupies the CPU at any single moment. Two transactions coexist, and the outcome can depend on their interleaving order.

The opposite case is **serial**: all operations of `T1` finish before `T2` begins, or vice versa. Serial schedules are easier to reason about, though they typically reduce request-serving capacity.

### Concurrency Does Not Automatically Guarantee Correct Data

Suppose initial stock is `quantity = 1`. The application has a workflow that reads stock, checks if it is greater than 0, and writes the new quantity:

| Step | Transaction T1 | Transaction T2 |
|---|---|---|
| 1 | Read `quantity = 1` | |
| 2 | | Read `quantity = 1` |
| 3 | Accept order A; write `quantity = 0`; commit | |
| 4 | | From read value, accept order B; write `quantity = 0`; commit |

After both transactions, the database may still show `quantity = 0`, yet the system accepted **two orders for one product**. Looking only at the final value fails to detect the business rule violation. This is an example of deciding on stale data and overwriting updates (*lost update* or *stale read–modify–write*, depending on implementation).

In PostgreSQL, one way to handle contention on **the same row** is putting the check directly inside the update statement:

```sql
-- initial quantity is 1
UPDATE inventory
SET quantity = quantity - 1
WHERE product_id = 42
  AND quantity > 0
RETURNING quantity;
```

If two sessions run this statement concurrently, PostgreSQL acquires a write lock on the target row. Once the leading transaction completes, the waiting statement re-evaluates the condition against the appropriate row version; only one transaction deducts the final unit. The application **confirms the order only when the update returns exactly one row**, and writes the order within the same local transaction if they belong to the same database.

The key takeaway: the issue here is **concurrency control**, not the number of CPUs or services.

### What Do ACID and Isolation Levels Address?

A database transaction is commonly described via ACID:

| Property | Meaning in concurrent scenarios |
|---|---|
| **Atomicity** | Changes of a local transaction commit together or roll back per DBMS capabilities |
| **Consistency** | A transaction must preserve constraints and business invariants that are properly expressed and checked |
| **Isolation** | Restricts how a transaction observes and is affected by unfinished operations of other transactions |
| **Durability** | After commit succeeds, data is persisted durably according to DBMS guarantees |

**Isolation** is the most direct property when discussing concurrency. Common isolation levels:

| Isolation level | Idea | Notes |
|---|---|---|
| `READ UNCOMMITTED` | Allows the weakest isolation level in the SQL model | Actual behavior depends on DBMS; PostgreSQL treats it equivalently to `READ COMMITTED` |
| `READ COMMITTED` | Each read sees only committed data per DBMS rules | Two `SELECT` statements in one transaction can see different results |
| `REPEATABLE READ` | Maintains a more stable view throughout the transaction | Mechanisms and remaining anomalies differ across DBMSs |
| `SERIALIZABLE` | Outcome must be equivalent to some valid serial execution order | May wait or abort and retry transactions on conflict |

Anomalies to distinguish:

- **Dirty read:** reading uncommitted changes of another transaction.
- **Non-repeatable read:** re-reading a row in the same transaction and receiving a different value because another transaction committed.
- **Phantom:** re-running a predicate query and seeing the set of matching rows change.
- **Lost update:** one write operation erases the update effect of another transaction.
- **Write skew:** two transactions rely on shared state to modify different rows; each appears valid alone, yet together they violate an invariant.

You cannot deduce isolation guarantees solely from the SQL level name: check **locking mechanisms, MVCC (Multi-Version Concurrency Control), data constraints**, and the documentation of the DBMS in use. In PostgreSQL under `SERIALIZABLE`, the application must be ready to retry the **entire transaction** upon receiving a serialization failure (`SQLSTATE 40001`).

## 2. Parallelism: Work Truly Running at the Same Time

**Parallelism** refers to how execution resources are allocated. Two tasks running on two CPU cores, two workers, or two processing nodes can genuinely advance simultaneously in physical time.

```text
Single CPU core, concurrent execution via interleaving:
Time:   |  t1  |  t2  |  t3  |  t4  |
CPU 1:  |  T1  |  T2  |  T1  |  T2  |

Two CPU cores, parallel execution:
Time:   |  t1  |  t2  |  t3  |  t4  |
CPU 1:  |  T1  |  T1  |  T1  |  T1  |
CPU 2:  |  T2  |  T2  |  T2  |  T2  |
```

In the first diagram, `T1` and `T2` are **concurrent but not parallel** at any single instant. In the second diagram, they are **both concurrent and parallel**.

In database systems, two examples are easily confused:

1. **Two transactions on two DB connections running on different workers.** They may execute truly in parallel, yet still require concurrency control if they touch shared data.
2. **One query in a single transaction using parallel scan/parallel join.** Multiple workers cooperate on one query, creating parallelism inside **one** transaction; that does not imply two competing transactions.

Adding CPUs, enlarging connection pools, or adding workers can boost throughput for suitable workloads, but it does not fix data contention bugs. In fact, raising concurrent request counts can increase lock waits, deadlocks, or retries.

## 3. Distributed Transactions: Data Boundaries Crossing Beyond One Store

Consider an e-commerce system with three components:

```text
Client
  |
Order Service ── Order DB
  |
  +──────────── Payment Service ── Payment DB / payment gateway
  |
  +──────────── Inventory Service ── Inventory DB
```

A checkout request needs to create an order, record payment, and reserve inventory. Each service may commit to its own database. If Order DB commits successfully but Payment Service fails, the system can end up with **an order created without payment**.

This is a problem of **coordinating changes across multiple resource and failure boundaries**. Unlike contention between transactions inside one DB, the application now also faces:

- Network connections that can be slow, drop, or return ambiguous outcomes.
- A service failing after having committed locally.
- No local `ROLLBACK` statement that can automatically undo an already-committed transaction in another system.
- A retried request executing payment or inventory reservation a second time if deduplication is missing.
- Data across services diverging temporarily, even while each individual DB remains ACID-correct.

**Distributed** describes coordination scope; **concurrent** describes overlapping transactions; **parallel** describes simultaneous execution. A distributed workflow can call each service **sequentially**. Conversely, thousands of transactions running concurrently on a single PostgreSQL instance are not a distributed transaction across multiple resource managers.

Additional distinctions:

- **Distributed system** simply means multiple processes/nodes communicate over a network; not every request inside it is a distributed transaction.
- **Distributed transaction in the strong ACID sense** requires a coordinated commit/rollback decision across multiple resources participating in a transaction protocol.
- **Distributed business workflow** can be structured using local transactions and compensating actions (Saga); this typically achieves eventual consistency rather than global atomicity like a single ACID transaction.
- **Sharded database** can execute distributed transactions internally if one transaction touches multiple shards. Seeing only one connection at the application layer does not determine whether the underlying execution is distributed.

## 4. Placing the Three Concepts on Independent Axes

| Scenario | Concurrent? | Parallel? | Distributed transaction? |
|---|---|---|---|
One transaction updates two tables in a single DB | Not necessarily | Not necessarily | No |
Two transactions interleave on one worker | Yes | No | No |
Two transactions execute on two cores, updating one DB | Yes | Yes | No |
One query in one transaction uses multiple CPU workers | Needs no other transaction | Yes | No, if using only one local DB |
One business flow sequentially writes two independent DBs over network | Not necessarily | Not necessarily | Has distributed transaction coordination issues |
Multiple orders processed across different services and DBs | Yes | Possibly | Possibly, depending on commit boundaries and business design |

Specifically, **multiple connections**, **multiple threads**, **multiple CPUs**, and **multiple DBs** are not four different names for the same concept.

## 5. Coordinating Commits in Distributed Systems

If a business operation requires participating resources to **all commit or all roll back**, one family of solutions is **Two-Phase Commit (2PC)**. When systems do not share a common transaction protocol or must avoid holding resources while waiting on the network, teams typically choose **Saga** for business workflows.

### 5.1. Two-Phase Commit (2PC)

2PC assumes a **coordinator** and **participants/resource managers** supporting transaction preparation and distributed commit decisions.

**Phase 1 — Prepare:** the coordinator asks each participant to prepare. Each confirms whether it can commit, persists recovery state, and may need to hold locks/resources.

**Phase 2 — Decision:** if all agree, the coordinator logs a `COMMIT` decision and sends it to participants; if any rejects, the coordinator decides `ROLLBACK`. Participants execute the decision and acknowledge.

```text
             Coordinator
                 |
          PREPARE? / \ PREPARE?
                  /   \
              DB A     DB B
                |       |
               YES     YES
                  \   /
             COMMIT decision
                  /   \
             COMMIT   COMMIT
```

2PC's strength is coordinating **atomic commit** across participants that genuinely support the protocol. In return, prepared participants can become **blocked** if the coordinator crashes or loses connectivity before delivering the final decision. The system requires recovery logs, handling for *in-doubt* transactions, timeout policies, and operational tooling.

**2PC is not synonymous with replication, consensus, or parallelism.** Raft/Paxos can help achieve consensus and persist decisions in certain systems, which is a different problem from multi-resource atomic commit protocols. A typical HTTP payment gateway also does not natively support `PREPARE`/`COMMIT`; you cannot bring it into 2PC merely by wrapping an API call in `BEGIN TRANSACTION`.

### 5.2. Saga: Sequence of Local Transactions and Compensating Actions

A Saga models a workflow as multiple steps, each committing **locally**. When a later step fails, the system executes **compensating actions** for previously succeeded steps, where business rules allow.

Example:

```text
1. Order Service:     create PENDING order    → commit Order DB
2. Inventory Service: reserve stock           → commit Inventory DB
3. Payment Service:   capture payment         → fails
4. Inventory Service: release reserved stock  → commit Inventory DB
5. Order Service:     mark PAYMENT_FAILED     → commit Order DB
```

Between step 1 and step 5, services do not share a single global snapshot of state. A Saga must explicitly design intermediate states, processing deadlines, and recovery when a compensating step itself fails.

A compensating action **is not equivalent to a physical rollback**: a refund is a new transaction, not erasing prior charge history; a sent email cannot be reliably "unsent." Thus, for hard-to-reverse side effects, design toward reserve/wait-for-confirmation first, perform final actions at the right moment, or include manual handling workflows.

Sagas are commonly coordinated in one of two ways:

- **Orchestration:** a central orchestrator holds workflow state and invokes/commands services.
- **Choreography:** services react to one another's events without a single central coordinator for the whole flow.

Both require managing retries, timeouts, idempotency, and state observability. Saga provides **process-level business consistency**, not automatic global isolation or atomicity like a single ACID transaction.

### 5.3. Outbox and Idempotency Close Real-World Gaps

Suppose Order Service commits an order and then emits an `OrderCreated` event. If the process crashes between the two steps, the DB has the order while downstream never receives the event. **Transactional Outbox** stores business data and the intended outbound event record within **the same local transaction**:

```sql
BEGIN;

INSERT INTO orders (id, status)
VALUES (1001, 'PENDING');

INSERT INTO outbox (event_id, event_type, aggregate_id, payload)
VALUES (
    'order-1001-created',
    'OrderCreated',
    1001,
    '{"orderId":1001}'
);

COMMIT;
```

A relay process reads the outbox and publishes the event; if publishing fails, it retries. This closes the gap of "DB committed without saving publish intent," though it **does not guarantee exactly-once delivery**. Consumers must check `event_id` or an idempotency key to handle duplicates safely.

In payments, an idempotency key also prevents a retried request from charging twice. Processing steps must clarify cases where it is **unknown whether the previous request succeeded** before retrying or issuing compensations.

Outbox, Saga, and idempotency are components for coordinating a distributed workflow; they do not replace the locks, constraints, or isolation required **inside each individual DB**.

## 6. One Business Flow Can Encounter All Three Problems

Suppose a ticketing system receives 100 booking requests nearly simultaneously, running on 8 workers and involving Ticket, Payment, and Notification services.

**Concurrency layer:** multiple bookings contend for remaining seats. The DB must uphold the invariant "one seat cannot be sold to two orders," using unique constraints, conditional updates, locks, or appropriate transaction isolation.

**Parallelism layer:** 8 workers execute different requests simultaneously. Adding workers helps process independent requests, though it also increases pressure on contended rows. This is about throughput and resources.

**Distributed layer:** a seat is reserved successfully, yet payment fails or the network response drops. The system needs a workflow for confirming/releasing holds, retries, and state reconciliation across services. This is about coordinating commits and handling partial failures.

A design can be broken down by layers of responsibility:

```text
Booking request
  |
  +-- Parallel workers: multiple requests execute simultaneously
  |
  +-- Ticket DB: unique constraint / locking / isolation
  |                 to control contention on the same seat
  |
  +-- Business workflow: hold seat → pay → confirm
                    | failure
                    └→ release hold / refund according to rules
```

No `SERIALIZABLE` setting on Ticket DB can automatically roll back a charge already committed externally. Likewise, no Saga can fix two transactions both passing a seat check if local seat-reservation logic is flawed.

## 7. Choosing Solutions Matched to the Problem Type

| Symptom | What needs solving | Commonly considered techniques |
|---|---|---|
Two transactions edit one row, updates overwrite each other | Local write contention | Atomic conditional update, row lock, optimistic concurrency/version |
Multiple transactions modify different rows yet violate a shared invariant | Correctness of concurrent schedules | DB constraints, lock/invariant design, `SERIALIZABLE` with retry |
CPU-heavy query splittable into independent parts | Execution speed | Parallel query, work partitioning, suitable worker count |
Throughput rises but DB frequently waits on locks | Contention under concurrency | Shorten transactions, reduce hot rows, bound concurrency when needed |
A commit decision must be atomic across multiple protocol-supporting resource managers | Distributed atomic commit | 2PC/XA or DB-platform distributed transactions, after evaluating cost |
Workflow across microservices/payment gateways with business compensations | State coordination and partial failure | Saga, state machine, idempotency, retries, and reconciliation |
DB write succeeds but event may be lost before sending | Event publishing reliability | Transactional outbox and idempotent consumers |

### Common Misconceptions

**"Having two requests at the same time means they run in parallel."** Not necessarily. They may simply interleave on one thread or wait on I/O/locks.

**"Having many threads makes data consistent."** Threads only create execution capacity; constraints and concurrency control protocols determine correctness.

**"Using microservices automatically requires 2PC."** No. Many business flows use local transactions with Sagas or other patterns; 2PC requires compatible participants and carries its own overhead.

**"Wrapping an HTTP call in a DB transaction rolls back the remote service too."** No. A DB transaction controls only resources managed by that DB/transaction protocol; external side effects are not automatically covered by rollback.

**"Saga keeps all DBs consistent at every instant."** No. Intermediate states and eventual consistency are inherent to the model.

**"Raising the isolation level lets you ignore network failures."** No. Isolation addresses interference between transactions inside a DBMS; network failures, ambiguous commits, and duplicate handling still require dedicated design.

## 8. Cross-Checking Yourself with Three Scenarios

**Scenario A.** Two people withdraw from one account in a single database; the server has only one CPU core. If the two transactions interleave, the system has **concurrency** without **parallelism**. Balance must be protected using transactions and conditional writes or appropriate locks.

**Scenario B.** An analytical query uses four workers to scan data for a single transaction. This is **parallelism**; there is no evidence of multi-transaction contention or a transaction spanning multiple resource managers.

**Scenario C.** The system creates an order in Order DB, calls a payment gateway, and updates status from the response. Steps may execute sequentially, yet there is still a **distributed transaction/workflow problem**: each party has its own commit point and failure modes. You must choose an atomic commit protocol if genuinely viable, or design a Saga/reconciliation flow for a process without global atomicity.

When analyzing a real architecture, separate three questions:

1. **Which operations overlap and share data?** From this, choose concurrency control.
2. **Which operations truly execute simultaneously on independent resources?** From this, evaluate parallelism and throughput.
3. **Across how many commit/failure boundaries must one business outcome coordinate?** From this, decide distributed transaction mechanisms, intermediate states, compensation, and recovery.

Answering these three questions independently prevents using one technique to solve the wrong class of problem.
