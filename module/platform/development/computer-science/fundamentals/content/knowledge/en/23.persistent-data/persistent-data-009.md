# Transactions, ACID, and Guarantee Boundaries

> **Chapter:** Persistent Data  
> **Module:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs operate across operating systems, networks, databases, and real-world problems.

An application transfers 300,000 VND from account A to account B. If the program debits A and then stops before crediting B, where did the money go? If two people withdraw at the same time, how do we avoid both seeing the old balance and both being approved? If the database replies "commit succeeded" yet immediately loses power, is the data still there? And if the data did commit, yet the network drops before the client receives the response, should the client resend the request?

Those questions motivate **transactions**. A transaction provides a boundary around a group of operations on data, within which the database enforces specified guarantees regarding **atomicity, consistency, isolation, and durability (ACID)**. Yet ACID is not magic that automatically makes every operation across the application, network, storage system, and external services consistent.

An accurate way to read it:

> **ACID describes a specific set of guarantees within the scope of one transactional system and its configuration.** To know whether an email, an HTTP request, a replica, or a queue holds the same state, you must inspect **what boundary is actually covered**.

~~~mermaid
flowchart LR
    A["Client / application"] --> T
    subgraph DB_SCOPE["Scope of a transaction inside the DB"]
        T["BEGIN / COMMIT"] --> C["Table accounts"]
        T --> D["Table transfers"]
    end
    A --> E["Email service: outside the transaction"]
    A --> F["Message broker: outside the transaction"]
~~~

In the diagram, the box **Scope of a transaction inside the DB** shows the tables that can be updated within one local transaction. The email service and message broker sit **outside that boundary**; an email send placed between two SQL statements **does not automatically** become part of the same DB transaction.

This lesson uses the relational database model, SQL, and **SQLite/Python** examples to illustrate local operations, while distinguishing properties that **depend on PostgreSQL, MySQL/InnoDB, SQLite, distributed systems, and operational configuration**. The code snippets are instructional examples only, **were not executed during authoring**, and do not substitute for testing against a real DB version.

## 1. Learning Objectives

After this lesson, learners can:

1. State what a **transaction** is and identify its start, commit, and rollback points.
2. Explain each letter of **ACID**, specifying **what is guaranteed** and **what is not automatically guaranteed**.
3. Decompose a money transfer into changes that must happen together and identify business **invariants**.
4. Distinguish **atomicity** from automatic rollback of external side effects outside the DB.
5. Distinguish ACID **consistency** from **replica consistency**, **eventual consistency**, cache reads, and unencoded business rules.
6. Recognize **dirty read, non-repeatable read, phantom, lost update, and write skew**, and cases where having a transaction alone is still insufficient to prevent bugs.
7. Understand the differences among SQL **isolation levels** and concrete lock/MVCC implementations.
8. Read an execution *schedule* and explain why an outcome is or is not equivalent to a valid serial order.
9. Design SQL **conditional updates, constraints, and transaction boundaries** that prevent invariant violations.
10. Write Python examples using SQLite with **BEGIN, COMMIT, ROLLBACK**, testing rollbacks and error handling.
11. Explain the roles of **WAL, logs, fsync, crash recovery, checksums, replicas, and backups** in durability without treating these concepts as synonymous.
12. Distinguish **single-database** transactions from **distributed transactions, 2PC, sagas, and transactional outboxes**.
13. Handle cases where a client has an **unknown COMMIT outcome** due to timeouts/dropped connections without creating duplicate transfers.
14. Evaluate **lock overhead, contention, deadlocks, long transactions, and retries**, and design tests for concurrency and crashes.

## 2. What Problem Do Transactions Solve?

### 2.1. A Business Update Can Consist of Multiple Statements

Consider an `accounts` table:

| Account | Balance Before Transfer (VND) |
| --- | ---: |
| A | 1,000,000 |
| B | 500,000 |
| **Total** | **1,500,000** |

To transfer 300,000 VND from A to B, the application must perform at least two logical changes:

~~~sql
UPDATE accounts
SET balance = balance - 300000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 300000
WHERE account_id = 'B';
~~~

If both succeed under the right conditions:

| Account | Balance After Transfer (VND) |
| --- | ---: |
| A | 700,000 |
| B | 800,000 |
| **Total** | **1,500,000** |

If the program stops after the first statement and before the second, the intermediate state has A = 700,000, B = 500,000, total = 1,200,000. **A single business operation** was left half-completed.

### 2.2. Transactions Create a Commit/Rollback Boundary

Place both updates inside a transaction:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 300000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 300000
WHERE account_id = 'B';

COMMIT;
~~~

This is generic SQL syntax; details of `BEGIN` and autocommit vary across DBMSs. When a transaction executes properly within the DB's supported scope:

- **Successful commit:** the transaction's changes are recognized as one committed transaction outcome.
- **Rollback:** uncommitted changes belonging to that transaction are discarded per DB mechanics.
- How other transactions observe state **depends on the isolation level**.
- What survives a crash **depends on the durability contract and configuration**.

Do not assume two statements are automatically correct just because `BEGIN/COMMIT` wraps them: if account B **does not exist**, or A lacks funds, an `UPDATE` can affect **0 rows** **without raising an SQL error**. The application must verify postconditions and roll back when business rules fail.

### 2.3. A Transaction Is a Logical Unit, Not Necessarily One SQL Statement

A transaction may contain:

- Multiple `INSERT`, `UPDATE`, and `DELETE` statements.
- Multiple `SELECT` queries checking conditions.
- Modifications across several related tables.
- DBMS-specific operations such as savepoints, row locking, or DDL statements where supported.

Conversely, many DBs in default **autocommit** mode may treat **each individual statement** as its own transaction. In that case, two consecutive `UPDATE`s **do not form an atomic unit** unless the application explicitly starts a transaction.

### 2.4. Two Invariants in the Transfer Example

Suppose business rules forbid negative balances and charge no fees in this example:

1. **Non-negativity invariant:** \(\mathrm{balance}_i \ge 0\) for every account \(i\).
2. **Sum-conservation invariant:** \(\displaystyle\sum_i \mathrm{balance}_i = \text{constant}\) across internal transfers with no deposits, withdrawals, or fees.

In addition:

- Both source and destination accounts must exist and be valid.
- Transfer amount \(m > 0\).
- Each transfer request carries a distinct ID to prevent duplicate processing.
- The transfer ledger and account balances must reconcile according to the storage policy.

This is the **correctness specification** of the problem. ACID helps enforce certain invariants **if they are encoded via constraints, conditional operations, and proper coordination**—the DB cannot infer business rules from table names alone.

### 2.5. Does a Transaction Have a Single Linearization Point?

For successful **serializable** transactions, execution histories can be explained via an equivalent serial order under the DB's defined guarantees. However, **serializability does not automatically imply external real-time ordering / strict serializability / linearizability** in all systems.

For instance, a system with an asynchronous replica may let a client read a lagging replica after commit; that does not necessarily violate transactions on the primary, yet it can violate the application's **read-your-writes** requirement if reads go to the wrong node.

Thus "a transaction looks like a single operation" is a helpful intuition, but you must ask: **from which observer, at which isolation level, on which replica, and at what point in time?**

### 2.6. Systems Rarely Have Just One Transaction at a Time

Under concurrent requests:

~~~text
T1: Transfer A -> B, 300,000 VND.
T2: Withdraw from A, 900,000 VND.
T3: Read A's balance for display.
~~~

Without isolation rules, `T1` and `T2` might both observe A's initial balance = 1,000,000 and make **conflicting** decisions. `T3` might read an intermediate state or a stale snapshot.

Transactions address not only **crashes between statements**, but also how **concurrent** operations interact.

### 2.7. Table Distinguishing Completion Points

| Event | Meaning |
| --- | --- |
| App sent `COMMIT` command | Client **issued the request**; no guarantee DB finished processing |
| DB received `COMMIT` | DB may be validating and writing logs; outcome not yet returned |
| DB reported commit success | Transaction was accepted under the **DB/config contract** |
| Client received commit response | Client knows DB reported success; does not guarantee external services updated |
| One replica received data | Depends on replication/ack mode; not all replicas may have applied it |
| Data appeared in backup | Depends on backup timing and verified restore capability |

You cannot infer from an event higher in the left column that all lower events hold. **Evidence boundaries** matter just as much as SQL syntax.

## 3. ACID: Four Properties, Four Questions

### 3.1. A — Atomicity

**Question:** If a transaction performs multiple changes, can the system leave behind a new set of changes that is **only partially committed**?

Atomicity requires that changes within a transaction be treated as **all-or-nothing at the guaranteed commit/abort boundary**. If the transaction rolls back, uncommitted changes within that rollback scope must not become committed results.

Atomicity **does not mean**:

- Every application step executes as one uninterruptible CPU instruction.
- Other transactions never see any intermediate state: that also involves **isolation**.
- An email or HTTP POST sent during the transaction is automatically retracted upon SQL rollback.
- External files or logs outside the DB revert to their prior state.

### 3.2. C — Consistency (with Respect to Invariants)

**Question:** Does a valid transaction preserve the defined correctness rules of the data?

In the ACID interpretation, consistency connects to the system **moving data from one invariant-satisfying state to another invariant-satisfying state**, assuming valid transactions and properly encoded constraints/logic.

Example:

~~~sql
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);
~~~

`CHECK (balance >= 0)` lets the DB reject negative balances per contract. However, this `CHECK` **does not preserve total balance**, detect duplicate transactions carrying the same business request under different IDs, or deduce what "transfer" means if application code adds/subtracts incorrectly.

**ACID consistency does not mean**:

- All replicas synchronize instantaneously.
- Caches are always as fresh as the DB.
- Every endpoint provides read-after-write consistency.
- Data stays correct despite application logic bugs.

### 3.3. I — Isolation

**Question:** When multiple transactions execute concurrently, how may they observe or interfere with one another?

Isolation governs **which states and concurrency anomalies** a transaction is permitted to observe. The strongest level typically cited is **serializable**: the outcome of committed transactions is equivalent to some valid serial execution order.

Weaker levels may permit phenomena such as **non-repeatable reads, phantoms, or write skew**, depending on the DBMS and implementation. Thus **having a transaction** is not enough to prove all business race conditions are prevented.

### 3.4. D — Durability

**Question:** Once a transaction reports commit success, which failure classes do its changes survive under the stated guarantee?

Durability typically describes that **committed changes are not lost when the process/DB crashes and restarts** within the DB's fault model and configuration. Real systems may use write-ahead logging, `flush`/`fsync`, replication, or other durable storage mechanisms.

Durability **does not automatically mean**:

- Surviving **every** conceivable loss, datacenter fire, physical media destruction, or operator error.
- Every replica immediately observes the commit.
- Backups and restores are unnecessary.
- Data remains readable even if DB credentials/access are lost.

### 3.5. Summary Table of ACID vs. Corresponding Failures

| Letter | Core Guarantee | Example Problem Addressed | Misconceptions to Avoid |
| --- | --- | --- | --- |
| A | Group of DB changes commits/aborts atomically | Debiting A without crediting B after crash | Rolling back external HTTP/email calls |
| C | Preserves specified constraints and invariants | Negative balances, orphaned foreign keys | DB intuitively understanding all business rules |
| I | Controls interaction across concurrent transactions | Double-spending the same balance, write skew | Every isolation level being serializable |
| D | Commits survive the guaranteed fault set | DB process crash right after commit ACK | No need for backups; replicas always up to date |

### 3.6. An Example Needing All Four Simultaneously

Suppose concurrent transactions `T1` and `T2` both withdraw 800,000 VND from A when A has 1,000,000 VND:

- **A:** all steps of one withdrawal commit or roll back together.
- **C:** balance never goes negative, and withdrawal records follow business rules.
- **I:** `T1` and `T2` are coordinated so both cannot spend the same initial balance.
- **D:** a confirmed committed withdrawal survives crashes per the durability contract.

Using `BEGIN/COMMIT` alone **without checking balance at update time** can still break business logic. Adding `CHECK` constraints while **writing the transfer ledger in another system** also fails cross-system atomicity.

### 3.7. "ACID-Compliant" Requires Scope

When reading that a "DB supports ACID," ask:

1. Which **storage engine/table type**? Are there non-transactional tables or engines?
2. What **isolation level** is actually active?
3. What **durability mode**: synchronous commit, `fsync`, WAL, battery-backed storage, replication?
4. Which statements trigger an **implicit commit**?
5. Does a transaction span **one DB node, one shard, multiple partitions, or multiple participants**?
6. Which **external side effects** lie outside its scope?
7. What transaction timeout, size, or lock limits apply?

No generic "ACID" label is detailed enough to skip consulting the specific DBMS documentation, version, and configuration.

## 4. Atomicity: From Rollback to Crash Recovery

### 4.1. Rollback When the Application Detects an Error

Hypothetical example:

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 300000
WHERE account_id = 'A';

-- Application detects invalid destination account.
ROLLBACK;
~~~

Under proper transaction semantics, the debit on A **never becomes a committed change**. Opening another transaction afterward sees A's balance consistent with other committed transactions, without the aborted partial debit.

**Rollback does not mean "execution time is refunded."** Held locks, generated logs, network round-trips, allocated memory, CPU spent, and external resources/side effects may still have occurred before abort.

### 4.2. SQL Errors Do Not Always Roll Back Identically Everywhere

DBMSs differ when a statement inside a transaction fails. In some engines, one error puts the **entire transaction into an aborted state** until rolled back. In others, the transaction may continue executing subsequent statements depending on policy and error type.

Therefore, when using DB APIs:

~~~text
BEGIN
  |- statement 1: succeeds
  |- statement 2: constraint error
  +- ?
~~~

Never catch and swallow exceptions only to proceed to `COMMIT` without understanding DB semantics. Application-level safety rule: **if you cannot prove the transaction's postconditions, roll back per contract or terminate the transaction in a defined error state**.

### 4.3. In-Flight Transactions vs. Committed Transactions

Consider the timeline:

~~~text
T0: BEGIN
T1: UPDATE A
T2: UPDATE B
T3: COMMIT
T4: DB reports commit succeeded
~~~

If the **application process dies at T2** before committing, the DB typically must abort uncommitted changes from that transaction upon detecting session loss or during recovery, per DB configuration/contract.

If the **application process dies after T4**, a committed transaction **does not automatically roll back** just because the client vanished. Distinguishing **client process lifetime** from **committed DB transaction outcome lifetime** is fundamental.

### 4.4. WAL and the Write-Ahead Rule

Many storage engines use **write-ahead logging (WAL)** or an equivalent journal to recover atomicity and durability. Intuition:

~~~mermaid
flowchart TD
    A["BEGIN transaction"] --> B["Modify data in memory / buffers"]
    B --> C["Write log records describing changes and transaction state"]
    C --> D["Ensure log reaches required durable tier before dependent steps"]
    D --> E["Acknowledge COMMIT per durability contract"]
    E --> F["Write/checkpoint data pages later or per engine strategy"]
~~~

The core principle is that information needed to **redo/undo or determine commit status** must be durably ordered ahead of dependent storage writes according to the engine's recovery algorithm. Not every DB uses identical WAL formats, flush ordering, or page-writing strategies.

### 4.5. What Roles Do Redo and Undo Play?

Two logical recovery actions:

- **Redo:** reapply or complete committed changes that must be present after a crash.
- **Undo:** remove or invalidate uncommitted changes (or those needing reversal per the recovery algorithm).

An engine may rely on **MVCC**, redo logs, undo logs, immutable segments, copy-on-write, or a combination. Never claim "every DB has exact files `redo.log` and `undo.log`." These describe **recovery purposes**, whereas physical data structures and implementations vary.

### 4.6. Crashes at Different Points in Time

| Hypothetical Crash Point | Logical State | Expected Behavior Under Transaction Contract |
| --- | --- | --- |
| Before `BEGIN` | No changes started | No new outcome |
| After `UPDATE A`, before `UPDATE B` | Transaction uncommitted | Must not leave half-committed transfer |
| After both `UPDATE`s, before commit decided | Still potentially uncommitted | Recovery aborts or commits per log/protocol, never guessing from statements run |
| After commit confirmed per durability contract | Committed | Changes must survive the covered crash classes |
| After DB commits, before client receives response | DB may have committed; client unsure | Client must handle **unknown outcome** |

A program must not rely on "already sent `COMMIT` over the socket" to assume the outcome. Data may or may not have committed if the connection breaks along the response path.

### 4.7. Savepoints Are Not Independent Transactions

Many DBs support **savepoints** to roll back part of the work inside a transaction:

~~~sql
BEGIN;
INSERT INTO audit_log(event) VALUES ('started');
SAVEPOINT before_optional_step;

-- Optional step fails and rolls back to the savepoint.
ROLLBACK TO SAVEPOINT before_optional_step;

COMMIT;
~~~

`SAVEPOINT` helps revert to an earlier point within the transaction, yet **does not create durability independent** of the enclosing transaction. If the outer transaction rolls back, earlier uncommitted changes before the savepoint can also be discarded.

`ROLLBACK TO SAVEPOINT`, `RELEASE SAVEPOINT`, and `COMMIT` have DB-specific rules; do not assume `RELEASE` makes work durable like a top-level commit.

### 4.8. You Cannot Place Arbitrary Network APIs Inside DB Atomicity

Pseudocode built on a false assumption:

~~~text
BEGIN TRANSACTION ON DATABASE
UPDATE accounts
send_email("Transfer completed")
UPDATE transfers
ROLLBACK
~~~

If `send_email` already succeeded, SQL `ROLLBACK` **cannot pull the email back out of the recipient's inbox**. Likewise, creating cloud resources, calling external payment gateways, or issuing HTTP requests produces external side effects.

Reliable end-to-end workflows require **outboxes, idempotency, compensation/sagas, or true distributed transactions where supported by participants**, never pretending an SQL transaction spans the entire world.

## 5. Consistency: DB Enforces Constraints, App Enforces Meaning

### 5.1. An Invariant Is a Checkable Statement

A **data invariant** is a property that must hold across recognized committed states within the business scope. For example:

\[
\forall a,\quad a.\mathrm{balance}\ge 0,
\]

\[
\forall t,\quad t.\mathrm{amount}>0,
\]

\[
\mathrm{source}(t)\ne\mathrm{destination}(t)
\quad\text{if self-transfers are disallowed.}
\]

For a closed internal transfer system with no fees, deposits, or withdrawals, total balance is conserved across completed transactions:

\[
\sum_a\mathrm{balance}_a^{(\mathrm{after})}
=\sum_a\mathrm{balance}_a^{(\mathrm{before})}.
\]

Invariants may reside in DB constraints, transaction logic, or broader system design. Strongest enforcement usually comes from **placing invariants as close to where data commits as possible**.

### 5.2. Constraints Protect Regardless of Code Path

Illustrative SQL schema:

~~~sql
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    balance INTEGER NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfers (
    transfer_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES accounts(account_id),
    target_id TEXT NOT NULL REFERENCES accounts(account_id),
    amount INTEGER NOT NULL CHECK (amount > 0),
    CHECK (source_id <> target_id)
);
~~~

These constraints protect certain invariants whether writes arrive from **CLI tools, batch workers, or API servers**, not just one application route. However:

- `balance >= 0` does not enforce total sum conservation.
- Foreign keys may need to be **explicitly enabled/enforced** depending on DBMS/config; e.g., in SQLite watch for `PRAGMA foreign_keys = ON` per connection where appropriate.
- DDL differs across DBMSs regarding deferred constraints, type handling, and other limits.
- Constraints will not detect a **duplicate business transfer** if two submissions carry different IDs.

### 5.3. Do Not Confuse Consistency with Freshness

**ACID consistency:** a valid transaction moves data between states satisfying declared constraints/invariants.

**Replica consistency:** how and when replicas observe the same update history.

**Read-your-writes:** after a successful write, the client sees that exact change on subsequent reads within a defined guarantee scope.

**Eventual consistency:** assuming no new updates arrive and the system continues progressing, replicas converge toward the same data per contract.

A primary DB can enforce `balance >= 0` **perfectly**, while an asynchronous read replica serves a stale balance for a period. Those are **two different dimensions of consistency**.

### 5.4. Constraints Do Not Replace Authorization and Business Checks

Suppose:

~~~sql
UPDATE accounts
SET balance = balance - 100
WHERE account_id = 'A';
~~~

If account A holds 1,000,000, this satisfies `CHECK (balance >= 0)` even if **the caller is unauthorized to debit A**. You still need:

- Authentication/authorization at API/service boundaries.
- Business rule validation.
- Idempotency when requests can be retried.
- Audit logs and approval workflows where applicable.

Database constraints guard **data validity**, not every permission and organizational policy.

### 5.5. Cross-Row and Cross-Table Invariants Are Harder Than One CHECK

Consider "each department must always have at least one on-call doctor":

~~~text
on_call:
  Dr A: true
  Dr B: true
~~~

One transaction reads that B is on call and lets A go off call. Concurrently, another transaction reads that A is on call and lets B go off call. If isolation permits **write skew**, both may commit, leaving nobody on call.

A per-row `CHECK (on_call IN (0, 1))` **cannot express the aggregate invariant `count(on_call) >= 1`**. Enforcing it requires proper transaction/locking/serializable isolation, or redesigning data so updates conflict explicitly on one guard point.

### 5.6. Consistency Does Not Prove Application Math Is Correct

A transaction might run:

~~~sql
UPDATE accounts SET balance = balance + 300000
WHERE account_id = 'A';

UPDATE accounts SET balance = balance + 300000
WHERE account_id = 'B';
~~~

Non-negativity constraints remain satisfied, yet total money grew by 600,000. The DB cannot recognize that bug without a **ledger/specification model** enforcing value conservation.

Test:

- Arithmetic correctness.
- Postconditions after commit.
- Zero, negative, and overflow cases.
- Concurrent execution schedules.
- Retries when previous commit outcome is uncertain.

### 5.7. Store Money as Integers or Exact Decimals

Using **integer minor units** (e.g., whole VND or cents) avoids binary floating-point representation errors during addition/subtraction. Depending on requirements, use the smallest currency unit or exact **`DECIMAL`/`NUMERIC` types** with explicit rounding rules.

Avoid unguarded binary `float` for systems requiring accounting-unit precision. ACID **does not fix rounding errors**, overflow, insufficient precision, or mismatched units.

## 6. Isolation: Recognizing Schedules That Cause Anomalies

### 6.1. Execution Schedule Notation

We write:

- \(R_i(x)\): transaction \(T_i\) reads \(x\).
- \(W_i(x=v)\): transaction \(T_i\) writes \(x = v\).
- \(C_i\): \(T_i\) commits.
- \(A_i\): \(T_i\) aborts/rolls back.

Example:

~~~text
T1: R(A=100) -------- W(A=90) ---- C1
T2:       R(A=100) -------- W(A=80) ---- C2
~~~

This is an illustrative logical schedule, **not asserting every DB allows both writes to commit**. Locks or MVCC conflict checks may block or abort the second transaction.

### 6.2. Dirty Read: Reading Uncommitted Changes

~~~text
T1: BEGIN -> W(balance=50) --------- ROLLBACK
T2:                     R(balance=50) -> make decision
~~~

If `T2` reads `50` before `T1` commits, `T2` may act on data **that is ultimately rolled back**. That is a **dirty read**.

In common DBs, higher isolation levels prevent dirty reads; for instance, PostgreSQL maps `READ UNCOMMITTED` requests to `READ COMMITTED` behavior in practice. Never assume all DBs implement `READ UNCOMMITTED` identically.

### 6.3. Non-Repeatable Read: Same Row, Two Different Reads

~~~text
T1: BEGIN -> R(A=100) ----------- R(A=150) -> COMMIT
T2:           BEGIN -> W(A=150) -> COMMIT
~~~

Within `T1`, two reads of the **same row** return different values because `T2` committed in between. This phenomenon is a **non-repeatable read**.

Unlike a dirty read, `T2`'s value `150` **was committed** before `T1`'s second read.

### 6.4. Phantom Read: Condition Query Returns a Changing Set of Rows

~~~text
T1: BEGIN -> SELECT COUNT(*) WHERE status='open' -> 5
T2:           INSERT row status='open' -> COMMIT
T1: SELECT COUNT(*) WHERE status='open' -> 6 -> COMMIT
~~~

If `T1` observes a **newly appearing row** between two executions of the same predicate, that illustrates a **phantom** in traditional terminology. Snapshot-based `REPEATABLE READ` implementations may hide phantoms in plain snapshot reads, yet that isolation level **still may not be serializable** due to other anomalies.

### 6.5. Lost Update: Overwriting Another Update

Suppose an initial visit counter is `10`:

~~~text
T1: R(counter=10)
T2: R(counter=10)
T1: W(counter=11) -> COMMIT
T2: W(counter=11) -> COMMIT
~~~

Both requests increment by one; the intended total is `12`, yet the result is **11**. One transaction's update was **overwritten**—a read-modify-write lost update.

Do not assume from an isolation level's name alone whether every DB prevents or allows lost updates identically. In some DBs, concurrent updates to the same row lock, block, or abort; yet **application logic reading outside a transaction and then writing an absolute value** still creates lost updates.

A better pattern for simple integer increments:

~~~sql
UPDATE counters
SET value = value + 1
WHERE counter_id = 'visits';
~~~

This acts as an **atomic update statement** under appropriate DB transactions/locking rather than two application steps (`SELECT value` → compute → `UPDATE value = old + 1`). It reduces lost update risk for this increment, though it **does not solve arbitrary multi-table invariants**.

### 6.6. Write Skew: Different Rows, Shared Invariant

Two doctors example:

~~~text
Initial: A_on_call=true, B_on_call=true.

T1 reads A=true, B=true; decides A goes off call.
T2 reads A=true, B=true; decides B goes off call.
T1 writes A=false; T2 writes B=false.
Both transactions may commit under isolation permitting write skew.

Result: A=false, B=false -> violates at least 1 doctor on call.
~~~

The subtle point: `T1` and `T2` **write to different rows**, so mechanisms detecting only **same-row write–write conflicts** miss the logical conflict over the shared invariant.

Write skew is the classic proof that **snapshot isolation is not necessarily serializable**, even though it prevents dirty reads, non-repeatable reads, and many lost updates.

### 6.7. Read Skew and Asynchronous Reads

Suppose a transfer moves 100 from A to B. A client reading A after the new state becomes visible while reading B from an **inconsistent snapshot or lagging replica** may observe a temporary non-conserved sum.

A transaction with a DB-consistent snapshot ensures reads reflect **one logical point in time**; however, if an application combines reads across **two separate systems or two different replicas**, neither DB's local isolation stretches to form a global snapshot.

### 6.8. Anomalies Are Not a Closed List

Terms like dirty read, non-repeatable read, phantom, and lost update serve as an introduction but **do not exhaustively characterize all concurrency schedules**. Deeper models examine **dependency cycles, write skew, read-only anomalies, predicate conflicts**, and real-time ordering guarantees.

When choosing isolation for financial or reservation systems, never check off four anomaly names and assume "all races are solved." Identify **invariants** and test/design accordingly.

## 7. Isolation Levels: Standard Names vs. Implementation Contracts

### 7.1. Four Common SQL Isolation Level Names

| Isolation Level | Intuition | What to Watch Carefully |
| --- | --- | --- |
| `READ UNCOMMITTED` | Weakest level in classical taxonomy | Some DBs do not actually allow dirty reads under this setting |
| `READ COMMITTED` | Reads see only committed data per contract | Two `SELECT`s may see different committed states |
| `REPEATABLE READ` | Stronger intra-transaction read consistency | Snapshot vs. range locks vary across DBs; may not be serializable |
| `SERIALIZABLE` | Outcome equivalent to a valid serial order | Transactions may abort on conflict; app must retry properly |

These names are a **classification interface**, not a complete implementation spec. Always check your DBMS/engine/version behavior for plain reads (*plain SELECT*) and locking reads.

### 7.2. Phenomenon Matrix Under the Classical SQL Model

| Phenomenon | `READ UNCOMMITTED` | `READ COMMITTED` | `REPEATABLE READ` | `SERIALIZABLE` |
| --- | --- | --- | --- | --- |
| Dirty read | Possible | No | No | No |
| Non-repeatable read | Possible | Possible | No under classical model | No |
| Phantom (classical classification) | Possible | Possible | Possible at minimum standard | No |

**Note:** This table reflects the minimum/traditional phenomenon taxonomy, **not an exact predictor** for every version of PostgreSQL, MySQL, SQLite, or Oracle. It also **omits lost update / write skew**, so it cannot alone prove an important invariant holds.

### 7.3. `READ COMMITTED` Often Uses Statement-Level Snapshots

In the model used by many MVCC systems, each `SELECT` under `READ COMMITTED` observes a snapshot of commits completed as of statement start:

~~~text
T1: BEGIN
T1: SELECT balance FROM accounts WHERE id='A' -> 100
T2: UPDATE A=150; COMMIT
T1: SELECT balance FROM accounts WHERE id='A' -> 150
T1: COMMIT
~~~

Neither `SELECT` in `T1` reads **uncommitted data**, yet `T1` observes changes between statements. This is not a DB bug when the chosen isolation level permits non-repeatable reads.

### 7.4. `REPEATABLE READ` Does Not Have One Universal Implementation

Examples:

- **PostgreSQL** implements `REPEATABLE READ` via snapshot isolation, preventing more classical anomalies than the minimum SQL table in several respects, yet still permitting **write skew**.
- **MySQL InnoDB** uses snapshot-based consistent reads alongside locking/current reads with distinct rules; gap/next-key locks influence phantoms and contention.
- **SQLite** uses a single-writer model; with WAL, readers hold snapshots while a writer commits, and upgrading a stale read snapshot to a write can trigger `SQLITE_BUSY_SNAPSHOT`-class errors.

Never assume `REPEATABLE READ` in DB X and `REPEATABLE READ` in DB Y permit the same schedules or share identical lock semantics.

### 7.5. Snapshot Isolation Is Not Automatically Serializable

Snapshot isolation lets transactions read a **consistent logical snapshot** while checking certain write conflicts. It is helpful for read-heavy applications and avoids weak read anomalies.

Still, write skew occurs when two transactions read **the same dataset** yet write **different rows**:

~~~text
T1 and T2 both read snapshot: A=true, B=true.
T1 writes A=false.
T2 writes B=false.
No same-row write-write conflict.
Both can commit under certain snapshot isolation implementations.
~~~

That violates "at least one doctor on call." Therefore, if business correctness requires **serializability**, do not assume "we have snapshots so we're safe."

### 7.6. Serializable Does Not Mean Every Transaction Succeeds

A DB can implement serializable via **locking**, **optimistic validation**, **serialization graph/conflict tracking**, or other techniques. Upon detecting a non-serializable cycle, the DB may **abort a transaction** to preserve correctness.

For instance, PostgreSQL can raise `SQLSTATE 40001` (*serialization_failure*) in certain cases. The application must **retry the entire transaction with fresh reads**, not merely re-issue `COMMIT` or the last statement.

Even at `SERIALIZABLE`, transactions can fail from **deadlocks, timeouts, unique constraints, or dropped connections**. Each failure needs its own handling policy; never retry blindly forever.

### 7.7. Serializable Is Not Necessarily Strict Serializable

**Serializability** requires outcomes equivalent to some serial execution order in the model. **Strict serializability** further requires respecting **real-time ordering of non-overlapping transactions**, per its formal definition.

If `T1` finishes and is acknowledged to the client before `T2` begins, a globally strictly serializable system must order `T1` before `T2` in the equivalent serial history. Do not assume this property holds automatically on every `SERIALIZABLE` label when considering replication, read replicas, multi-region deployments, or external observers.

### 7.8. Where to Set Isolation Level?

In some DBs like PostgreSQL:

~~~sql
BEGIN;
SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;
-- Transaction operations.
COMMIT;
~~~

Exact syntax and timing rules differ across MySQL/InnoDB, SQLite, and drivers. Some DBs require setting the level **before the first data-accessing command** or at session configuration. When using connection pools, never allow one request to accidentally **inherit the isolation setting** left behind by a previous request if the driver/pool does not reset session state.

### 7.9. When Is Strong Isolation Needed?

Consider:

- **Read-only dashboards** not mutating data: lightweight snapshots may suffice depending on freshness needs.
- **Incrementing a counter**: a single `UPDATE value = value + 1` usually beats `SELECT` followed by writing back an absolute value.
- **Booking the last seat / reservation:** needs conditional updates, unique constraints, or serializable isolation to stop double booking.
- **Cross-row invariants:** require locking sufficient scope, encoding invariants as explicit conflicts, or `SERIALIZABLE` with retries.
- **Consistent accounting reports:** need snapshot consistency across the entire read set in one appropriate transaction.

Stronger isolation **may** raise contention/abort rates and overhead; yet weak isolation patched with unproven workarounds can be far costlier when business corruption happens.

## 8. How Do DBs Enforce Isolation?

### 8.1. Pessimistic Locking

In a **pessimistic** model, the DB uses locks to stop conflicting operations from proceeding simultaneously. Lock granularities include:

- Row locks for one or multiple rows.
- Table locks.
- Range, gap, next-key, or predicate-related locks depending on engine.
- Metadata and schema locks.

Holding a row lock too long stalls other transactions, even when their SQL is valid. Correctness and latency must be evaluated together.

### 8.2. `SELECT ... FOR UPDATE` Is Not Universal SQL

In PostgreSQL and certain other DBMSs:

~~~sql
BEGIN;

SELECT balance
FROM accounts
WHERE account_id = 'A'
FOR UPDATE;

-- Check funds, write updates, and COMMIT.
~~~

This is a **locking read** under specific DB contracts. It locks selected rows so concurrent modifiers must coordinate. However:

- **SQLite does not support this `SELECT ... FOR UPDATE` syntax.**
- Locking row A does not automatically guard an invariant spanning an **entire table or predicate**.
- The same `SELECT` locks differently in InnoDB depending on indexes, ranges, and isolation level.
- Locking accounts in **opposing orders** across concurrent transactions can trigger deadlocks.

### 8.3. MVCC: Multiple Row Versions

**Multi-Version Concurrency Control (MVCC)** keeps version metadata so readers see **versions appropriate for their snapshots** under engine rules.

~~~text
Row A:
  Version 1: balance=100, visible to snapshot S1
  Version 2: balance=150, committed later, visible to S2

Reader R1 on S1 -> sees 100.
Reader R2 on S2 -> sees 150.
~~~

MVCC reduces reader-blocking-writer stalls in many scenarios, yet **it never means transactions cannot block or collide**. Writer–writer conflicts, locks, old-version cleanup, and storage limits still apply.

### 8.4. Stale Snapshots and Version Retention

If a read transaction holds a snapshot open for a long time, an MVCC DB may have to retain old row versions that could otherwise be reclaimed. Depending on engine:

- WAL or undo history accumulates.
- Vacuum/garbage collection is constrained.
- Disk usage, I/O, and latency climb.
- Other transactions block on locks or require retries.

A **long transaction** is not slow solely when it executes many statements; merely staying open holds **resource ownership** and delays cleanup of other versions.

### 8.5. Optimistic Concurrency Control

An **optimistic** model lets transactions read and compute first, checking at write/commit time whether underlying data changed. On conflict, a transaction aborts and retries.

A common application pattern uses a **version column**:

~~~sql
UPDATE inventory
SET quantity = :new_quantity,
    version = version + 1
WHERE item_id = :item_id
  AND version = :previous_version;
~~~

If affected rows = 0, the row changed concurrently or no longer exists; the app must **re-read and decide whether to retry or fail**. This guards single-row updates against stale snapshots, **but does not automatically stop cross-row write skew** without extra validation.

### 8.6. Deadlocks

Two transactions:

~~~text
T1: locks account A
T2: locks account B
T1: waits for B held by T2
T2: waits for A held by T1
~~~

This is a **lock wait cycle**. The DB can detect the cycle and abort one victim transaction, or apply timeouts/detection per engine. Do not label every long lock wait a deadlock; it may simply be **unidirectional lock contention**.

A risk-reduction tactic: when locking multiple accounts, lock them in a **consistent canonical order**, such as ascending account ID. This does not replace deadlock detection, though it reduces wait cycles.

### 8.7. Distinguishing Serialization Failures from Deadlocks

Example handling policy:

| Error | Typical Handling to Consider |
| --- | --- |
| Serialization conflict | Roll back and **retry the whole transaction** if safe |
| Deadlock victim | Roll back and retry with bounded backoff |
| Lock timeout | Inspect load and deadlines; retry if appropriate |
| Unique constraint | May be valid duplicate retry or business error; inspect/compare existing result |
| Check constraint | Invalid input/invariant; usually **do not retry unchanged** |
| Connection lost at commit | Outcome may be **unknown**; query state by ID before retrying |

Never write `except Exception: retry()` across all SQL errors. A negative amount will fail forever, whereas a transfer that committed before a dropped response can **execute twice** without idempotency.

### 8.8. Multi-Row Invariants Require Real Conflicts

In the on-call doctors problem, write skew can be avoided through designs such as:

- Running **serializable** transactions and retrying aborted transactions.
- Locking a shared **guard/summary** record representing the "at least one on call" invariant before editing.
- Designing data so concurrent edits **conflict on a shared row or constraint**.
- Using locking reads with wide enough scope and DB-guaranteed predicate semantics.

Locking two existing rows is sometimes insufficient if the invariant depends on **rows that could be inserted/deleted matching a predicate**; consider phantom/range conflicts.

### 8.9. Last-Item Reservation Example

A table:

~~~sql
CREATE TABLE inventory (
    item_id TEXT PRIMARY KEY,
    quantity INTEGER NOT NULL CHECK (quantity >= 0)
);
~~~

Instead of reading `quantity` in app code and writing back an outdated computed difference, use a single conditional statement:

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE item_id = :item_id
  AND quantity >= 1;
~~~

Then check **affected rows = 1**. Under DB transaction/locking semantics, two concurrent commands cannot both turn `quantity = 1` into two valid sales by sneaking past the predicate; one will match 0 rows or abort/retry per engine.

Still, if you must also **record orders, payments, and call an external payment gateway**, a single conditional update alone does not complete the whole workflow.

### 8.10. Algorithms Have Costs, and Transactions Have Costs

From a computer science standpoint:

- **Reading** data: plans and indexes govern pages/records touched.
- **Locking / version checks:** concurrency level and contention zones drive waits and retries.
- **Logging and committing:** flushes and storage hardware shape commit latency.
- **Recovery:** retention, backups, and checkpoints consume background resources.

Real optimization reduces **unnecessary work and lock scope** while **preserving invariants**—not discarding transactions to score faster benchmarks while corrupting data.

## 9. Designing a Sounder Transfer Transaction

### 9.1. Define Preconditions and Postconditions

For transferring amount \(m\) from A to B with preconditions:

\[
m>0,\quad A\ne B,\quad A,B\text{ exist},
\quad \mathrm{balance}_A\ge m.
\]

Postconditions if committed:

\[
\mathrm{balance}'_A=\mathrm{balance}_A-m,
\]

\[
\mathrm{balance}'_B=\mathrm{balance}_B+m.
\]

For all other accounts \(i\notin\{A,B\}\), balances are unchanged by this transaction, and \(A+B\) is conserved ignoring fees/taxes/FX.

Postconditions when **rejected/rolled back**: no half-committed transfer exists, and no new `transfer_id` is recorded.

### 9.2. Table Model Needs Sufficient Constraints

Illustrative SQL schema:

~~~sql
CREATE TABLE accounts (
    account_id TEXT PRIMARY KEY,
    balance BIGINT NOT NULL CHECK (balance >= 0)
);

CREATE TABLE transfers (
    transfer_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL REFERENCES accounts(account_id),
    target_id TEXT NOT NULL REFERENCES accounts(account_id),
    amount BIGINT NOT NULL CHECK (amount > 0),
    CHECK (source_id <> target_id)
);
~~~

`BIGINT` illustrates storing money in **integer units**, yet carries a **range limit**; validate amounts and additions against overflow. For real accounting systems, a **double-entry ledger** is often superior to mutable balance rows alone because it supplies audit trails and transaction-level balance checks. This schema is not yet core banking.

### 9.3. Why Is `SELECT balance` Followed by `UPDATE balance = old - amount` Error-Prone?

Buggy app pattern:

~~~text
read account A balance=1000
if 1000 >= 700:
    ... do other work ...
    UPDATE accounts SET balance=300 WHERE account_id='A'
~~~

If another transaction modifies A between the **read** and the **write**, `300` was computed from a stale snapshot. Depending on schedule and isolation, you get a lost update, conflict/abort, or stale input decisions.

Putting the condition directly inside `UPDATE` combines **checking and updating** in one statement:

~~~sql
UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount;
~~~

Check **affected rows** afterward. If 0, never proceed to credit the recipient. In PostgreSQL, `RETURNING` can return the updated row; rowcount/`RETURNING` APIs depend on the driver.

### 9.4. Sketch of a Thoroughly Checked Transaction

~~~text
INPUT: transfer_id, source_id, target_id, amount

Validate amount > 0, source != target, currency/limits.

BEGIN TRANSACTION
    Claim transfer_id via UNIQUE/PRIMARY KEY.
    If duplicate ID:
        ROLLBACK the new transaction;
        look up prior ID state/outcome;
        verify prior parameters match current parameters.

    Debit source via conditional UPDATE (balance >= amount).
    If affected_rows != 1: ROLLBACK; report insufficient funds or missing source.

    Credit target via UPDATE matching account_id.
    If affected_rows != 1: ROLLBACK; report missing target.

    Record/audit transfer and status per schema.
COMMIT

If COMMIT confirmed: return outcome for transfer_id.
If connection lost on COMMIT: look up transfer_id to resolve unknown outcome.
~~~

This is **algorithmic pseudocode**, not verbatim runnable SQL. In real implementations, **claiming the ID and recording the audit row** can be unified in one `transfers` `INSERT` at transaction start; never `INSERT` twice under the same key.

### 9.5. One ID-Claiming Pattern in PostgreSQL

Example tailored for **PostgreSQL**, assuming the `transfers` schema above:

~~~sql
BEGIN;

INSERT INTO transfers (
    transfer_id, source_id, target_id, amount
)
VALUES (
    :transfer_id, :source_id, :target_id, :amount
)
ON CONFLICT (transfer_id) DO NOTHING
RETURNING transfer_id;

-- Application must verify exactly one new row returned:
-- If no row returned, ROLLBACK and look up the prior request;
-- do not execute debit/credit again.

UPDATE accounts
SET balance = balance - :amount
WHERE account_id = :source_id
  AND balance >= :amount
RETURNING balance;

-- Application verifies exactly one row; if 0, ROLLBACK.

UPDATE accounts
SET balance = balance + :amount
WHERE account_id = :target_id
RETURNING balance;

-- Application verifies exactly one row; if 0, ROLLBACK.
COMMIT;
~~~

**Important note:** `:transfer_id` and `:amount` here are **documentation parameter placeholders**, not syntax accepted verbatim by every PostgreSQL client. In real code, use driver binding APIs (`$1`, `%s`, etc.) instead of string concatenation.

The snippet highlights **check points after every statement**. Blindly executing it as a script while ignoring `RETURNING` counts **loses essential correctness guards**. Real code wires abort checks into driver code or a carefully structured stored procedure.

### 9.6. Duplicate ID Checks Must Also Verify the Payload

If `transfer_id = TX-001` already committed 100,000 from A to B, and a client resends `TX-001` with `amount = 200,000`, that is **not a valid retry of the same transaction**.

The server should store or compute a **canonical representation of request parameters** and check:

| ID | Parameters | Response |
| --- | --- | --- |
| New | A→B, 100,000 | Process first time and persist state |
| Exists | A→B, 100,000 | Return stored outcome, do not re-apply |
| Exists | A→B, 200,000 | Reject as **ID reuse with mismatched payload** |

Idempotency does not mean "every request carrying an existing ID returns success." Verify **identical logical intent** and honor the stored result's retention policy.

### 9.7. Unique Constraints Are Useful Synchronization Points

If two clients simultaneously submit the same `transfer_id`, a DB unique constraint creates an **explicit conflict point**. One transaction claims the key; the other blocks, conflicts, or sees no inserted row depending on implementation and schedule. Thus idempotency avoids relying solely on:

~~~text
SELECT COUNT(*) FROM transfers WHERE transfer_id = ?
if count == 0:
    INSERT ...
~~~

`SELECT` before `INSERT` is **not atomic**: two requests can both observe `count = 0`. A **database-enforced unique key** is far stronger for preventing duplicate IDs from committing.

### 9.8. Double-Entry Ledgers and Conservation

In a **double-entry ledger**, each transfer can emit:

~~~text
transfer TX-001:
  account A: -300000
  account B: +300000
  sum = 0
~~~

Postcondition:

\[
\sum_{\mathrm{entry}\in\mathrm{TX}} \mathrm{amount}=0.
\]

A real accounting system must handle **clearing accounts, currencies, exchange rates, rounding, fees, refunds, pending holds**, and sum enforcement. A ledger does not make everything automatically bug-free, yet it enables far clearer auditing and reconciliation than mutable balance fields alone.

### 9.9. Transaction Outcomes Can Span Multiple Tables

In a simple system:

~~~text
Transaction:
    1. Debit A.
    2. Credit B.
    3. Insert transfer record.
    4. Insert outbox event: "TransferCommitted".
COMMIT.
~~~

When the **outbox table** resides in the same DB and transaction, the outbox record and account changes commit **together**. Publishing the event to the broker and sending emails still occur as **separate steps** after commit.

### 9.10. Avoid Slow HTTP Requests Inside Transactions Whenever Possible

Example:

~~~text
BEGIN
lock account A
call external risk API (takes 8 seconds)
update account B
COMMIT
~~~

During those 8 seconds waiting on the API, the transaction can hold locks, snapshots, and DB resources, stalling other traffic. Consider **gathering data / running risk checks before the transaction**, then using a short transaction that revalidates mutable preconditions, backed by idempotency and rules for changed inputs. Never push checks outside the transaction and **trust stale snapshots forever**.

## 10. Python/SQLite Practice: Commit, Rollback, and Idempotency

### 10.1. Why Choose SQLite for Demonstration?

SQLite is an embedded file database offering transactions, constraints, and journal/WAL modes, handy for observing **commit/rollback in a single process** without running a separate DB server. However, it **does not share PostgreSQL's or MySQL InnoDB's concurrency and row-locking model**.

In this demo:

- Monetary amounts are stored in **whole VND**.
- The database uses `demo_transfers.sqlite3` if learners run the code outside the lesson workspace.
- Each write transaction uses SQLite's **`BEGIN IMMEDIATE`**, acquiring write transaction reservation upfront under SQLite rules and avoiding certain read-to-write upgrade deadlocks.
- Uses `isolation_level=None` in `sqlite3`'s transaction control mode to **manage `BEGIN`/`COMMIT`/`ROLLBACK` explicitly**; Python 3.12+ also adds an `autocommit` parameter with version-specific semantics.
- Enables `PRAGMA foreign_keys = ON` on every connection.

**Do not use this demo as a real banking system**: it lacks authentication, a full accounting ledger, currency handling, audit/permissions, distributed retries, and retention policies.

### 10.2. Self-Contained SQLite Program

~~~python
# transaction_demo.py -- run separately in a learning environment if desired.
# If executed, creates/updates demo_transfers.sqlite3
# in the learner's working directory.
from contextlib import closing
from pathlib import Path
import sqlite3

DB_PATH = Path("demo_transfers.sqlite3")


def open_db(path: Path) -> sqlite3.Connection:
    conn = sqlite3.connect(path, isolation_level=None, timeout=5.0)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def initialize(path: Path) -> None:
    with closing(open_db(path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS accounts (
                    account_id TEXT PRIMARY KEY,
                    balance INTEGER NOT NULL CHECK (balance >= 0)
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS transfers (
                    transfer_id TEXT PRIMARY KEY,
                    source_id TEXT NOT NULL REFERENCES accounts(account_id),
                    target_id TEXT NOT NULL REFERENCES accounts(account_id),
                    amount INTEGER NOT NULL CHECK (amount > 0),
                    CHECK (source_id <> target_id)
                )
            """)
            conn.execute(
                "INSERT OR IGNORE INTO accounts VALUES (?, ?)",
                ("A", 1_000_000),
            )
            conn.execute(
                "INSERT OR IGNORE INTO accounts VALUES (?, ?)",
                ("B", 500_000),
            )
            conn.commit()
        except BaseException:
            conn.rollback()
            raise


def transfer(
    path: Path,
    transfer_id: str,
    source: str,
    target: str,
    amount: int,
) -> str:
    if (not transfer_id or not source or not target or
            source == target or type(amount) is not int or amount <= 0):
        raise ValueError("Invalid transfer request")

    with closing(open_db(path)) as conn:
        conn.execute("BEGIN IMMEDIATE")
        try:
            previous = conn.execute(
                """SELECT source_id, target_id, amount
                   FROM transfers WHERE transfer_id = ?""",
                (transfer_id,),
            ).fetchone()

            if previous is not None:
                if previous != (source, target, amount):
                    raise ValueError("Duplicate ID with mismatched parameters")
                conn.commit()
                return "already_applied"

            debit = conn.execute(
                """UPDATE accounts
                   SET balance = balance - ?
                   WHERE account_id = ? AND balance >= ?""",
                (amount, source, amount),
            )
            if debit.rowcount != 1:
                raise ValueError("Missing source account or insufficient funds")

            credit = conn.execute(
                """UPDATE accounts
                   SET balance = balance + ?
                   WHERE account_id = ?""",
                (amount, target),
            )
            if credit.rowcount != 1:
                raise ValueError("Target account does not exist")

            conn.execute(
                """INSERT INTO transfers
                   (transfer_id, source_id, target_id, amount)
                   VALUES (?, ?, ?, ?)""",
                (transfer_id, source, target, amount),
            )
            conn.commit()
            return "applied"

        except BaseException:
            conn.rollback()
            raise


def balances(path: Path) -> dict[str, int]:
    with closing(open_db(path)) as conn:
        rows = conn.execute(
            "SELECT account_id, balance FROM accounts"
        ).fetchall()
        return dict(rows)


if __name__ == "__main__":
    initialize(DB_PATH)
    print("Before:", balances(DB_PATH))
    print(transfer(DB_PATH, "TX-001", "A", "B", 300_000))
    print(transfer(DB_PATH, "TX-001", "A", "B", 300_000))
    print("After:", balances(DB_PATH))
~~~

**Expected output if the database is created fresh on the first run:**

~~~text
Before: {'A': 1000000, 'B': 500000}  # Key display order may vary
applied
already_applied
After: {'A': 700000, 'B': 800000}
~~~

If the DB file already existed from a prior run, `INSERT OR IGNORE` preserves existing balances and `TX-001` may already be recorded; results **will not necessarily match a fresh run**. Use a **dedicated test database** when learning, and never point experimental code at real data.

### 10.3. Why Does the Code Use `closing`?

In Python's `sqlite3`, `Connection`'s context manager manages **commit/rollback** under certain transaction settings, rather than closing the connection upon exiting `with conn:`.

`contextlib.closing` ensures `conn.close()` runs at block exit. Here **commit/rollback are called explicitly**, while `closing` manages handle lifetime; do not confuse the responsibilities of the two APIs.

### 10.4. Why `BEGIN IMMEDIATE`?

SQLite allows concurrent readers alongside exclusive writer rules. `BEGIN IMMEDIATE` proactively starts a **write transaction** and coordinates write access per SQLite rules, preventing two concurrent `transfer` calls on the same file from upgrading independently.

This **does not mean SQLite locks individual rows like PostgreSQL**, nor **does it give SQLite multiple concurrent writers on one DB file**. Concurrency modes, journaling modes, and `database is locked` behavior must be evaluated against SQLite rules.

### 10.5. Checking Affected Rows

This snippet:

~~~python
debit = conn.execute(
    """UPDATE accounts SET balance = balance - ?
       WHERE account_id = ? AND balance >= ?""",
    (amount, source, amount),
)
if debit.rowcount != 1:
    raise ValueError("Missing source account or insufficient funds")
~~~

prevents the transaction from **proceeding to commit** if the debit failed to update exactly one row. A syntactically successful `UPDATE` **does not prove a row matched**. Even with `account_id` as `PRIMARY KEY` (at most one matching row), you must still check for 0 rows.

### 10.6. Why Is Credit After Debit Still Safe If the Target Is Missing?

If the debit already subtracted from A yet the credit fails to find B, the function raises `ValueError` and the `except` branch calls `rollback`. After rollback, A returns to its pre-transaction state (accounting for serialized transactions), and no transfer record is inserted.

A test on a fresh test database:

~~~python
before = balances(DB_PATH)
try:
    transfer(DB_PATH, "TX-BAD", "A", "DOES-NOT-EXIST", 100)
except ValueError:
    pass
else:
    raise AssertionError("Should reject missing target account")

assert balances(DB_PATH) == before
~~~

This is an **illustrative test snippet**, requiring the defined functions and a test DB. If external processes concurrently modify balances, comparing full-table before/after snapshots is **unsuitable**; tests should isolate test accounts or assert invariants under controlled schedules.

### 10.7. Why Check `type(amount) is int`?

In Python, `bool` subclasses `int`, so `isinstance(True, int)` returns `True`. A financial API must not silently interpret `True` as **one VND**.

`type(amount) is int` rejects `bool` and non-integer types in the demo. Production code must also enforce **64-bit/DB integer ranges, currency units, business caps**, and permissions—not Python type checks alone.

### 10.8. Overflow Considerations

Standard SQLite integers use 64-bit signed limits where applicable; other DBMSs have distinct numeric types and overflow rules. If B nears the type maximum, `balance + amount` can raise an error, change storage class, or behave differently across engines.

Atomicity **rolls back changes on abort**, yet does not automatically prevent arithmetic overflow. **Constrain input ranges** according to currency, maximum limits, and storage types.

### 10.9. Why a Single SQLite File Does Not Replace a Distributed Database?

In the demo, both tables update **inside one DB file** via one SQLite transaction. If account A lives in another database, account B in a different service, and notifications go to a queue, `BEGIN IMMEDIATE` **does not cover** those external resources.

That marks the boundary of the example: it proves **single-database local operations**, not cross-database or cross-service atomicity.

### 10.10. Thorough Testing Requires Concurrency

Beyond basic success, rollback, and duplicate-ID checks, design controlled multi-actor tests for:

1. Two requests withdrawing the last remaining balance concurrently.
2. Concurrent A→B and B→A transfers verifying total conservation.
3. Concurrent requests sharing the same `transfer_id`.
4. Retries reusing an old ID with a different amount.
5. Crashes before and after commit at chosen points.
6. Lock timeouts, DB busy errors, dropped connections, and storage faults per test environment.

Because SQLite serializes or returns busy errors for writers on a single file, SQLite tests do not directly test PostgreSQL or MySQL MVCC/write-skew behavior. Always run **integration tests against your actual target DB**.

## 11. Durability: Commit, Logs, Disk, and Recovery

### 11.1. Program Memory Is Not Durable Memory

Writing in program code:

~~~python
balance = 700_000
~~~

only updates process RAM. When the process exits, the OS reclaims its memory. To preserve balances across restarts, store them in a system **offering a persistence contract**, such as a DB or file with proper write and recovery procedures.

Even after bytes reach the **kernel page cache**, that does not guarantee **survival across power loss**. Memory, OS, disk caches, and storage controllers can all buffer writes.

### 11.2. Distinguish Failure Classes

| Failure | What Might Still Be Alive? | Durability Question to Ask |
| --- | --- | --- |
| App/client process crash | DB server still running | Had transaction committed? How does connection drop behave? |
| DB server process crash | OS/storage may survive | Does WAL/journal recovery restore confirmed commits? |
| OS/kernel crash | Kernel RAM may be lost | Did logs/data reach persistent storage per contract? |
| Whole-machine power loss | Controller/disk caches may lose unpersisted data | Are devices and `fsync`/write barriers honored? |
| Single disk loss | Remaining media may not hold data | Is there redundancy, replicas, backups, and restore procedures? |
| Whole datacenter outage | Local systems unavailable | Do copies exist in an independent failure domain? |
| Accidental delete / logic bug | Storage works normally | Are backups, point-in-time recovery, and audits available? |

A DB durable across **process crashes** may lack equivalent guarantees against **power loss or total storage destruction** if hardware/flush settings differ. Always state the **fault model**.

### 11.3. Why Does WAL Aid Recovery?

Rather than waiting to flush all modified data pages at commit time, a DB can persist **log records containing enough information** to reconstruct changes and write data pages later. Upon crash:

~~~mermaid
flowchart TD
    A["DB restarts"] --> B["Read checkpoint + log/journal"]
    B --> C["Determine committed/aborted transactions"]
    C --> D["Redo needed committed changes"]
    C --> E["Undo/discard uncommitted changes"]
    D --> F["Produce valid DB state per recovery algorithm"]
    E --> F
~~~

WAL has no single universal layout across all engines. Some engines use **append-only/immutable segments**, undo logs, shadow paging, or manifests to achieve similar invariants without updating pages identically to the diagram above.

### 11.4. Write-Ahead Rule and Durability Ordering

A common recovery invariant: before a **modified data page** is treated as durable, the log information required to recover it must be durably recorded in proper order. When a commit is confirmed under synchronous durability mode, log/commit records and related prerequisites must reach their promised durability tier.

However, **group commit** can batch multiple transactions into one flush, and many databases also factor in replication acknowledgments. Hence:

> "WAL enabled" **does not automatically mean** "every `COMMIT` executes a dedicated `fsync` and survives every power outage."

Actual guarantees depend on **configuration, engine algorithms, OS filesystem, and storage hardware**.

### 11.5. `flush`, `fsync`, and Durable Storage

In a program writing files:

~~~text
Application buffer
  | library/runtime flush
  v
Kernel page cache
  | fsync / appropriate sync when called
  v
Filesystem + block layer
  | controller / storage media
  v
Persistent storage per device contract
~~~

- Stream `flush` typically pushes bytes from **user-space buffers** down to the kernel, not guaranteeing survival across power loss.
- `fsync` or equivalent instructs the OS to sync file data/metadata per API, yet final safety depends on **filesystem, drivers, hardware, and honored flush/barriers**.
- **Atomic rename** ensures readers see either the old or new name under OS/filesystem semantics, though it does not guarantee the rename **persists across power loss** unless directory metadata durability is also handled per contract.

Storage hardware that falsely acknowledges flushes or suffers physical loss can break DB assumptions; ACID **cannot defeat every hardware failure** through software alone.

### 11.6. Durability Modes Are Trade-Offs, Not a Single Switch

Common settings that must be verified against **actual engine/version documentation**:

- **PostgreSQL:** settings like `synchronous_commit` tune when commit success is reported relative to WAL confirmation at the appropriate tier; with replication, additional sync options apply.
- **MySQL/InnoDB:** `innodb_flush_log_at_trx_commit` and `sync_binlog` govern log/binlog flushing and risk windows; tuning one alone is insufficient when binlog/replication matter.
- **SQLite:** `journal_mode` (rollback journal or WAL) and `synchronous` (e.g., `FULL`/`NORMAL`) govern performance and crash/power-loss guarantees on the filesystem.

**Never mix config names across DBMSs.** SQLite's `PRAGMA synchronous=FULL` is not a PostgreSQL setting. Whenever relaxing durability for throughput, know **how much data can be lost** under your chosen fault model.

### 11.7. What Does SQLite WAL Mode Mean?

SQLite in **WAL journaling mode** allows one writer alongside concurrent readers under snapshot rules, using a `-wal` file and checkpointing. Still:

- WAL mode does not turn SQLite into a multi-writer row-locking DB like PostgreSQL.
- Not all filesystems or network filesystems behave reliably with it.
- Very long-lived readers can block checkpointing and let the `-wal` file grow.
- The `synchronous` setting still shapes power-loss durability guarantees.

Properly configured, SQLite provides atomic transactions and reliable crash recovery within its stated contract. Never infer from seeing a `-wal` file that an **entire cluster has synchronous replication**.

### 11.8. Commit ACK and "Possibly Losing the Last Few Transactions"

If a DB is configured to **acknowledge commits before logs/data reach power-loss-safe storage**, clients may receive success yet still **lose recent transactions** in certain crashes.

That is not "the DB lying" when documentation states the trade-off, yet the app must recognize the **failure class and loss window**. If financial rules permit **zero lost confirmed transactions** within a given fault model, design appropriate **durability, replication, and monitoring**—never benchmark low commit latency in async mode and claim synchronous durability.

### 11.9. Crash Consistency Does Not Replace Backups

A DB can recover cleanly after a process crash and still lose all data due to:

- Physical disk failure.
- Ransomware or accidental deletion.
- A bad migration running an unwanted **`DELETE` that committed**.
- Application bugs writing values that are **constraint-valid yet business-wrong**.
- Total storage loss in a failure domain.

Recovery logs return the DB to a **transaction-consistent state** after crashes; they do not undo a **validly committed `DELETE`**. Backups and point-in-time recovery address different failure classes.

### 11.10. Do Not Measure Durability Simply by Killing Your Program

Killing a client process and finding rows intact does not prove a DB survives **sudden power loss right after commit**. Proper validation requires authorized, isolated, recoverable fault-injection testing or relying on **verified DB/hardware contracts and test suites**.

**Never pull power plugs or inject faults on production data** to experiment with durability; such tests belong strictly in dedicated test environments with recovery plans.

## 12. Replicas, Backups, RPO, and Durability Boundaries

### 12.1. Primary and Read Replicas Can Lag in Time

An architecture:

~~~mermaid
flowchart LR
    A["Client write"] --> P["Primary DB"]
    P --> R1["Replica 1"]
    P --> R2["Replica 2"]
    Q["Client read"] --> R1
~~~

Under **asynchronous replication**, the primary can report commit success before replicas receive or apply changes. A client reading a replica immediately after commit may observe stale data.

This is a **replication/read consistency issue**, not proof that the primary broke transaction invariants. Achieving `read-your-writes` requires routing reads appropriately, causal tokens, waiting for replica catch-up, or system-supported mechanisms.

### 12.2. Synchronous Replication Has Multiple Variants

When a system advertises "synchronous replication," ask:

- Does the replica acknowledge **bytes received**, **durable log write**, or **applied state**?
- How **many replicas** must acknowledge before the primary returns success?
- If a replica disconnects, does the primary **wait, reject writes, or degrade guarantees**?
- Do read transactions on replicas preserve client real-time ordering?

Two systems both labeled "sync" yet answering differently can exhibit vastly different **RPO, latency, and availability**. Check actual semantics rather than trusting the label.

### 12.3. Failover Can Produce Unexpected Outcomes

Suppose a primary confirms a commit and crashes before an asynchronous replica receives it. If that lagging replica is **promoted to primary**, the old primary's final committed transaction may be missing on the new primary.

~~~text
Client -> Primary P: COMMIT T1
P -> Client: success
P -X- crashes before Replica R receives T1
R gets promoted -> does not contain T1
~~~

This illustrates **failover contracts and RPO**, not a claim that every replicated DB loses data identically. Quorum/consensus/sync-failover designs can eliminate or shrink this window in exchange for availability or latency trade-offs.

### 12.4. RPO and RTO

**Recovery Point Objective (RPO):** the maximum acceptable amount of data loss measured in time/recovery point during a disaster.

**Recovery Time Objective (RTO):** the target maximum duration allowed to restore service after an outage.

Examples:

| System | Hypothetical Target | Design Implications |
| --- | --- | --- |
| Experimental blog | RPO 24 hours, RTO 4 hours | Daily backups may suffice if restores are tested |
| E-commerce orders | RPO 5 minutes, RTO 30 minutes | Requires granular logs/replicas/backups |
| Critical financial ledger | Near-zero RPO within fault model | Requires strict commit/replication protocols and monitoring |

These are **hypothetical targets**, not industry mandates. Achieving RPO 0 under a fault model **never implies surviving simultaneous destruction of every copy**.

### 12.5. A Good Backup Must Be Restorable

A backup strategy must answer:

1. How are snapshots/backups taken at a **transaction-consistent point**?
2. Do backups include **schemas, indexes, metadata, keys, and logs** needed to restore?
3. What is the backup frequency and retention window?
4. Are copies stored in an **independent failure domain** with proper access control and encryption?
5. Are **restore drills tested regularly** in non-production environments?
6. What actual RPO/RTO was measured during restore tests?

A backup file sitting on disk **does not prove** restores succeed. Copying files off a live DB without compatible backup/snapshot APIs can capture **physically inconsistent state**, depending on the DBMS.

### 12.6. A DB Snapshot Is Not a Whole-System Snapshot

If orders live in a DB, images in object storage, and payments in an external gateway, a clean snapshot of the **DB alone** may be out of sync with the other two systems.

Restoring the DB to yesterday while leaving object storage at today creates **dangling or mismatched file references**. Cross-service recovery requires **cross-service backup consistency**, reconciliation, versioned objects, event replay, or domain-specific recovery plans.

### 12.7. Consistency and Availability Across Failure Domains

A distributed system must decide how to behave when nodes become unreachable: continue accepting writes or wait for enough peers to preserve promised consistency. While connected to distributed systems limits, **never reduce this to "ACID vs. CAP"**:

- ACID describes transactional properties within a defined scope.
- Distributed consistency models govern **observations across multiple nodes/clients**.
- Availability and partition tolerance describe behavior during network partitions.

A system can support ACID transactions within a shard while exposing different replication consistency or availability semantics cluster-wide.

### 12.8. Durability Alone Cannot Ensure Business Correctness

If an app mistakenly writes `balance = 10_000_000` instead of `1_000_000` and commits durably, the DB will **very durably preserve the wrong value**. Combine durability with:

- Input validation and invariant testing.
- Auditing and reconciliation.
- Access controls and migration reviews.
- Anomaly monitoring.
- Backups, restores, and compensating workflows.

**Durable data** does not mean **correct data**.

## 13. Distributed Transactions: Multiple Stores, One Business Operation

### 13.1. A Local Transaction Cannot Span Arbitrary Databases

Suppose account A lives in DB X and account B lives in DB Y:

~~~text
Application
    |-- DB X: debit account A
    +-- DB Y: credit account B
~~~

If the application attempts:

~~~text
BEGIN on DB X
BEGIN on DB Y
debit A on X
credit B on Y
COMMIT on X
crash before COMMIT on Y
~~~

DB X may commit while DB Y does not. Two local transactions **do not fuse into a global atomic transaction** just by sitting inside the same `try`/`finally` block.

### 13.2. Distributed Atomic Commit Requires a Protocol Among Participants

**Atomic commit** requires multiple participants to agree on committing or aborting under specific fault assumptions. A classic protocol is **two-phase commit (2PC)**.

Components:

- **Coordinator:** drives the commit/abort decision.
- **Participants / resource managers:** systems holding state that must decide together, such as two DBs supporting `prepare`.
- **Durable records:** logs sufficient to recover decisions and transaction state after crashes.

Not every DB or HTTP service exposes **prepare** and **commit prepared** APIs; 2PC only applies when all participants properly support the protocol.

### 13.3. Two-Phase Commit Consists of Two Phases

~~~mermaid
sequenceDiagram
    participant C as Coordinator
    participant X as DB X
    participant Y as DB Y
    C->>X: PREPARE transaction
    C->>Y: PREPARE transaction
    X-->>C: YES, prepared durably
    Y-->>C: YES, prepared durably
    Note over C: Durably log COMMIT decision per protocol
    C->>X: COMMIT prepared
    C->>Y: COMMIT prepared
    X-->>C: ACK
    Y-->>C: ACK
~~~

**Phase 1 — prepare/vote:** participants check if they can commit, durably retain needed state, and reply YES/NO per contract.

**Phase 2 — decision:** if all vote YES and protocol rules hold, the coordinator decides `COMMIT`; otherwise `ABORT`. It distributes the decision and tracks completion.

A sound 2PC implementation handles **durable logs, coordinator/participant crash recovery, timeouts, duplicate messages, and prepared-transaction management**. This diagram is not a production implementation.

### 13.4. 2PC Can Block When the Coordinator Fails

A participant that voted YES and entered **prepared** state may hold locks while waiting for the final outcome. If the coordinator crashes or suffers a network partition right then, the participant **cannot always unilaterally abort** without risking global atomicity.

~~~text
DB X: prepared, awaiting decision.
DB Y: prepared, awaiting decision.
Coordinator: unreachable.
~~~

This is a classic trade-off of 2PC: potential **blocking / in-doubt transactions**. Real systems add recovery mechanisms, timeouts, operator controls, coordinator replication, or alternative protocols; never claim 2PC is simultaneously atomic and non-blocking across arbitrary partitions.

### 13.5. Lingering Prepared Transactions Carry Cost

Unresolved prepared transactions can:

- Hold locks and block concurrent writers.
- Pin old row versions, logs, or metadata.
- Grow storage and raise operational risk.
- Require monitoring and guaranteed resolution paths.

Thus 2PC is never "just adding a cheap `PREPARE`." DBMSs like PostgreSQL gate prepared transactions behind configuration and strict operational care; do not enable them casually without a proper coordinator and recovery loop.

### 13.6. 2PC Does Not Cover Emails or Arbitrary HTTP Endpoints

An email API with only a "send email" endpoint has no protocol to **prepare an email without sending it, then atomically commit or abort**. Calling an HTTP POST inside a loop does not turn it into a 2PC participant.

When external side effects **do not support a transaction coordinator**, design workflows using **compensation, idempotency, and outboxes**. Some effects cannot be truly undone: an already-read email or displayed alert cannot be "rolled back" from the user's memory.

### 13.7. Saga: Sequence of Local Transactions with Compensations

A **saga** structures a long-lived business workflow as a sequence of **local transactions**, paired with **compensating actions** if later steps fail.

Travel booking example:

~~~mermaid
flowchart TD
    A["Reserve hotel room"] --> B["Reserve flight ticket"]
    B --> C["Charge payment"]
    C --> D["Confirm booking"]
    B -->|"Fails"| X["Cancel hotel reservation (compensation)"]
    C -->|"Fails"| Y["Cancel flight + hotel as possible"]
~~~

Sagas **do not provide instantaneous cross-service atomicity**: mid-flight, an observer may see a **hotel reserved without a flight**. Compensations themselves can fail, lag, or fail to undo completely. Workflows require **durable state, retries, idempotency, timeouts, and reconciliation**.

### 13.8. Compensation Differs from Rollback

| Property | DB Transaction Rollback | Saga Compensation |
| --- | --- | --- |
| Scope | Uncommitted changes within a transaction | Already-executed/committed business actions |
| Executed by | DB storage/transaction engine | Application/workflow and participating services |
| Restores exact prior state? | Per transaction atomicity guarantee | **Not always**; may emit reversing entries or compensating steps |
| Needs retry/idempotency? | Per transaction/driver contract | Almost always needed over networks |
| Intermediate visibility | Governed by isolation level | Intermediate states may be visible |

For example, a refund is a **new business transaction**, not "erasing the history of the original charge." Audit trails retain both the charge and the refund.

### 13.9. TCC: Try–Confirm–Cancel

Another pattern is **Try–Confirm–Cancel**:

1. **Try:** tentatively reserve capacity, rights, or bounded resources.
2. **Confirm:** finalize and consume the reserved allocation.
3. **Cancel:** release the reservation if the workflow fails.

TCC works when target services support **time-bounded holds** and idempotent confirm/cancel operations. It still must handle **expired leases, duplicate requests, crashes, and temporary inconsistencies**. It is not "free 2PC"; services must explicitly implement all three steps and state storage.

### 13.10. Distributed Databases and Consensus

Some distributed databases provide atomic/serializable transactions across keys or shards using **replication consensus, timestamps, transaction coordinators, or custom protocols**. That can deliver stronger contracts than naive standalone 2PC within a fault model, yet still verify:

- Does transaction scope span every needed shard and region?
- What isolation level and external consistency guarantees apply?
- Can commits succeed across network partitions?
- What quorums are needed, and what latency trade-offs arise?
- Do read replicas or secondary APIs share the same guarantees?

Never infer from "uses consensus" that **external emails, caches, and object stores join the transaction**. Consensus over a state-replication group still has **resource and API boundaries**.

### 13.11. Decision Tree for Choosing an Approach

~~~text
What needs to update atomically?
  |
  +-- Single database/engine supporting transactions
  |     -> local ACID transaction + constraints + isolation.
  |
  +-- Multiple resource managers supporting prepare/commit
  |     -> consider 2PC or distributed DB transactions,
  |        evaluating blocking, logging, and recovery.
  |
  +-- Services exposing only independent APIs
        -> saga / TCC / outbox / idempotency and reconciliation,
           handling or tolerating intermediate states.
~~~

Choose after identifying the **invariants to protect**. Do not pick 2PC merely because "atomic" sounds strong, and do not pick a saga to dodge getting a single local transaction right.

## 14. Transactional Outbox: Bridging DB Commits and Messaging

### 14.1. The Dual-Write Problem

A service needs to:

1. Insert an order into the DB.
2. Publish an `OrderCreated` event to a message broker for downstream services.

Unsafe pattern:

~~~text
COMMIT order into DB
publish OrderCreated to broker
~~~

If the process dies **between the two steps**, the DB has the order while the broker **never received the event**.

Reversing the order:

~~~text
publish OrderCreated
COMMIT order into DB
~~~

If the DB commit fails, the broker holds an event for an **order that does not exist**. No ordering of calls to two independent APIs creates cross-system atomicity by itself.

### 14.2. Writing the Outbox Inside the Same Transaction

**Transactional outbox** solution:

~~~sql
BEGIN;

INSERT INTO orders(order_id, status)
VALUES (:order_id, 'created');

INSERT INTO outbox(
    event_id, event_type, aggregate_id, payload, published
)
VALUES (
    :event_id, 'OrderCreated', :order_id, :json_payload, FALSE
);

COMMIT;
~~~

This is **illustrative SQL** with placeholders; exact syntax varies by DBMS. Both **`orders` and `outbox` rows live inside the same DB transaction**, so if commit succeeds, the intent to publish is persisted atomically alongside the order state.

### 14.3. Dispatcher Reads Outbox and Publishes to Broker

~~~mermaid
sequenceDiagram
    participant A as API server
    participant D as Database
    participant W as Outbox worker
    participant B as Message broker
    A->>D: BEGIN; INSERT order + outbox; COMMIT
    D-->>A: Commit result
    W->>D: Read unpublished outbox rows
    W->>B: Publish event_id + payload
    B-->>W: ACK per broker contract
    W->>D: Mark published / advance checkpoint
~~~

If the worker crashes before publishing, the outbox record **remains queued** for retry. If it crashes **after the broker receives the message** yet **before marking the outbox row published**, it may republish the same `event_id`.

Therefore, an outbox eliminates **lost events from dual writes** under the model, **yet does not guarantee exactly-once delivery or side effects on its own**. Consumers still need deduplication.

### 14.4. Inbox / Idempotent Consumer

A consumer can maintain a table:

~~~sql
CREATE TABLE processed_events (
    event_id TEXT PRIMARY KEY,
    processed_at TEXT NOT NULL
);
~~~

Within the **same transaction** as its business state update, the consumer attempts to claim `event_id` via its unique key; if already present, it treats the message as a redelivery and **skips repeating side effects**.

~~~text
BEGIN consumer DB transaction
    claim event_id
    if new: update business state
COMMIT
ACK broker per contract
~~~

If the transaction commits yet the broker ACK drops, the broker redelivers; the consumer sees `event_id` already claimed and skips re-applying. If the consumer also calls an **external service** mid-step, that service likewise needs idempotency/reconciliation across the new boundary.

### 14.5. Why Not ACK Before Committing?

~~~text
receive event
ACK broker
write DB
process crashes before DB commit
~~~

Depending on broker delivery semantics, the event may be marked processed and **never redelivered**, leaving no record in the DB. The typical rule for at-least-once delivery is **commit durable state before ACKing**, paired with deduplication in case the **commit succeeds yet the ACK fails**.

No single rule covers every broker; verify actual **visibility timeouts, leases, redelivery, and acknowledgement semantics**.

### 14.6. Outboxes Need Operations Too

A production outbox needs:

- Indexes for efficient reading of unpublished batches.
- **Claim/lease** coordination to avoid uncontrolled duplicate dispatching across workers.
- Retries/backoff, batch size bounds, and broker backpressure limits.
- Poison-message / dead-letter handling or error states.
- Monitoring for **outbox lag, oldest unpublished event, and error rate**.
- Cleanup/retention after publication while preserving required audit records.
- Recovery across dispatcher, DB, or broker restarts.

If the outbox backs up due to a broker outage, **producer DB transactions can still commit** while downstream workflows stall or lag. Define event-delivery SLOs and backlog thresholds.

### 14.7. Eventual Consistency Is Intentional at This Boundary

Right after the API commits `orders` + `outbox` and returns success, email, search, or indexing services may **not yet have processed the event**. This propagation delay is an intentional part of **eventual propagation**.

The application should present state honestly:

- The order is recorded in the **source-of-truth DB**.
- Notifications/search/indexing may be **pending**.
- If a response must wait until an email is sent, model a separate **workflow step/ACK contract**.

Never wave the "ACID transaction" label to promise immediate cross-service visibility after a DB commit.

### 14.8. Transactional Outbox vs. 2PC

| Criterion | 2PC | Transactional Outbox |
| --- | --- | --- |
| Goal | Atomic commit across protocol-capable participants | Persisting durable publish intent alongside DB state |
| Requires `prepare` support? | Yes, across participating resource managers | Not required; broker receives publish post-commit |
| Intermediate state | Prepared / in-doubt locks | Propagation lag from DB commit to broker publish |
| Typical risks | Blocking coordinator, lingering prepared locks | Duplicate publishes, outbox backlog |
| Consumer idempotency | Still needed in many workflows | Essential due to at-least-once redelivery |
| Best fit | Resource managers speaking a shared commit protocol | Event-driven services pairing local DB + broker |

This table offers **guidance**, not a declaration that one technique always dominates the other. Choose based on participants, fault model, throughput, and required outcome boundaries.

## 15. Unknown Commit Outcomes, API Retries, and Idempotency

### 15.1. A Timeout Is Not Proof of Rollback

Consider the exchange:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as API server
    participant D as Database
    C->>S: POST /transfers (ID=TX-123)
    S->>D: BEGIN, debit, credit, COMMIT
    D-->>S: Commit succeeded
    Note over S,C: Connection drops before HTTP response reaches client
    C--xS: Client observes timeout/reset
~~~

The client does not know whether the transaction committed, even though the DB may have committed it. If the client resends the request **with a brand-new ID**, the server may transfer the money **a second time**.

Key principle:

> **No response received ≠ transaction definitely failed.** A network failure at commit time produces an **unverified / unknown outcome**.

### 15.2. Three Outcomes to Distinguish

| Observed Outcome | Safe Interpretation |
| --- | --- |
| DB returns commit success and client receives valid confirmation | Can treat as committed under **DB durability contract** |
| DB explicitly returns rollback / transaction failure | That transaction did not commit per contract; still inspect external side effects |
| Connection drops / times out during `COMMIT` | **Unknown outcome**: do not assume success or rollback |

For unknown outcomes, the application must **query state by a stable ID**, or rely on server-side idempotency/deduplication backed by durable storage.

### 15.3. Idempotency Is an Operation Property

In mathematics, a transformation \(f\) is idempotent if:

\[
f(f(x))=f(x).
\]

In APIs, the intuition is that **submitting the same logical request multiple times** does not multiply unintended business side effects within the defined scope and contract.

Examples:

- "Set order status to PAID" can be designed so repeated calls cause no extra change.
- "Add 100,000 to balance" is **not idempotent** if every call adds again.
- "Transfer 100,000 with `transfer_id=TX-123`" can be idempotent **if the DB enforces the unique ID and records outcomes properly**.

Idempotency does not require **every call to return the exact same immediate HTTP status**; the first request might return `processing`, and a later query `completed`. What matters is **avoiding duplicate logical effects**.

### 15.4. Designing a Deduplication Table

Illustrative schema:

~~~sql
CREATE TABLE idempotency_requests (
    request_id TEXT PRIMARY KEY,
    request_hash TEXT NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('processing', 'completed', 'failed')
    ),
    result_json TEXT
);
~~~

The server must define:

- **Identifier scope:** global request ID or `(tenant/user, request_id)`?
- **Payload mismatch:** reusing an ID with a different payload must be rejected.
- **Pending state:** if the earlier transaction is still running, what status/wait behavior applies?
- **Completed state:** return the saved result.
- **Retention:** how long are IDs kept? Pruning too soon makes a late retry look brand-new.
- **Atomicity:** are the idempotency record and business effect committed in the **same transaction**?

Storing IDs only in volatile in-memory caches wiped on restart is **not sufficient to prove idempotency across crashes**.

### 15.5. A Request Hash Is Not a Security Signature

A payload comparison hash can be built from a **canonical representation** of business parameters, ignoring insignificant differences such as JSON key order, whitespace, or numeric formatting.

Still, an unkeyed hash **does not authenticate the sender**. Authentication and authorization are separate boundaries; bind idempotency IDs to the authenticated **tenant/identity** so one client cannot read or hijack another client's ID.

### 15.6. Retrying Serialization Failures vs. Unknown Commits

Two distinct cases:

**Confirmed serialization failure from DB:** the DB aborted the transaction, so it is safe to retry **the whole transaction** with fresh reads, subject to bounded backoff and guarding external side effects.

**Connection dropped during `COMMIT`:** outcome is uncertain; never generate a new transfer with a fresh ID. **Look up status or execute a duplicate-safe retry using the same stable ID**.

Never run a blanket `except Exception: retry_transfer(new_uuid())`.

### 15.7. Retry Loop with Budget and Backoff

Pseudocode:

~~~text
deadline = now_monotonic() + total_budget
request_id = stable_id_for_same_logical_operation

while now_monotonic() < deadline:
    try:
        outcome = submit_or_query(request_id, original_payload)
        if outcome is definitively completed: return outcome
        if outcome is definitively rejected: raise business_error
        # Processing/unknown: wait per protocol
    except transient_network_error:
        # Do not assume the transaction rolled back.
        pass
    wait_with_bounded_exponential_backoff_and_jitter()

raise UnknownOutcome(request_id)
~~~

This is **pseudocode**. Once the deadline expires, an API may need to return a **pending/unknown** state with the ID for follow-up polling rather than claiming "transaction failed" without evidence.

### 15.8. Transactions and Network Timeouts

Suppose the client request timeout is 3 seconds, while the server runs a 5-second transaction. After 3 seconds the client disconnects; the server might:

- Continue and commit.
- Receive cancellation and roll back if not yet committed.
- Already have committed before seeing cancellation.
- Drop the connection while returning the response.

No rule says "client timeout implies automatic DB rollback" across all frameworks. Inspect **cancellation propagation, transaction scopes, connection pools, and server state**, while preserving idempotency.

### 15.9. Irreversible Side Effects Require Compensation

An order-creation workflow might execute:

~~~text
1. DB COMMIT order
2. Publish event
3. Send email
4. Charge payment provider
~~~

If step 4 succeeds yet the response drops, blind retries can **double-charge**. Use the **payment provider's idempotency key** if supported, and durably store **payment intent/transaction references** in the DB.

If a refund is needed, it is typically a **new compensating transaction**, not an SQL rollback of an external payment system.

### 15.10. "Exactly Once" Must Specify the Observed Layer

Ask "exactly once" at which layer:

- **One log record appended?**
- **One broker message delivery?**
- **One consumer DB update?**
- **One customer account debit?**
- **One email dispatched?**

A broker with special delivery protocols still cannot guarantee **exactly-once side effects at an external non-transactional API**. End-to-end guarantees are stitched together via **transactional state, IDs, protocols, and recovery**.

### 15.11. Error-Handling Table by Source

| Observation | Error Class | Wrong Reaction | Right Direction to Consider |
| --- | --- | --- | --- |
| Negative input amount | Validation | Blindly retry unchanged | Reject request |
| Insufficient balance | Business invariant | Remove condition and go negative | Return business error |
| Duplicate unique transfer ID | Idempotency/constraint | Generate a new ID and re-transfer | Compare payload; return prior result |
| Serializable transaction abort | Isolation conflict | Retry `COMMIT` alone | Retry **entire transaction** within limits |
| Deadlock victim | Locking | Hold infinitely and swallow error | Roll back, log, retry with backoff |
| DB connection lost at commit | Unknown outcome | Assume rollback | Query request ID / stable state |
| Broker publish ACK lost | Dual-write delivery | Generate new event ID per retry | Retry same event ID; consumer dedupes |
| Stale balance from replica | Replication lag | Assume primary didn't commit | Route / use appropriate consistency |
| DB reports disk full | Storage | Ignore error and return success | Roll back/recover; inspect durability |

### 15.12. Designing Responses Around True State

An API might respond:

~~~json
{
  "request_id": "TX-123",
  "state": "completed",
  "source": "A",
  "target": "B",
  "amount": 300000
}
~~~

Or when completion evidence is not yet confirmed:

~~~json
{
  "request_id": "TX-123",
  "state": "processing"
}
~~~

These JSON shapes are **protocol examples**, not SQL standards. The server must specify **which durable event** each state reflects, whether early return before commit is forbidden, and how clients poll status by ID.

## 16. Transaction Costs, Diagnostics, and Fault Testing

### 16.1. Transactions Provide Correctness, Not Free Performance

A transaction can consume:

- CPU to parse, plan, and execute SQL.
- I/O reading index and data pages.
- Memory for state, row versions, and buffers.
- Locks, latches, and metadata.
- Log records, flushes, and checkpoints.
- Network round-trips between app and DB.
- Wait time behind **other transactions** or replication.

Thus transaction duration is far more than `UPDATE` runtime. Even a fast single-statement transaction can **stall at lock acquisition or commit flush**.

### 16.2. Distinguishing Throughput from Latency

**Transaction latency:** elapsed time from transaction start/request arrival until outcome confirmation at the measurement boundary.

**Throughput:** committed transactions per second under a given workload.

Adding concurrent writers may increase throughput up to a point and then degrade it via contention. Expanding a connection pool from 20 to 200 **does not multiply DB work by 10x**, especially when requests contend on the same hot rows.

### 16.3. Little's Law and In-Flight Transactions

In a stable system with mean completion rate \(\lambda\) transactions/second and mean residency time \(W\) seconds within the measurement boundary:

\[
L=\lambda W,
\]

where \(L\) is the mean number of transactions **concurrently in the system** inside that boundary.

For example, with \(\lambda = 100\) tx/s and \(W = 0.2\) s:

\[
L = 100 \times 0.2 = 20.
\]

On average, roughly 20 transactions are in flight—**not meaning all 20 are using CPU**. Many may be blocked on locks, storage, network, or connection pools.

### 16.4. Long Transactions Pin Resources

If an application runs:

~~~text
BEGIN
SELECT ... FOR UPDATE
call HTTP API taking 10 seconds
UPDATE ...
COMMIT
~~~

locks remain held far longer than necessary. Improvements include:

1. Moving non-DB I/O outside transactions when **doing so does not break invariants**.
2. Tuning SQL queries and indexes for critical predicates.
3. Reducing **network round-trips** inside transactions.
4. Setting appropriate **lock/statement/transaction timeouts**.
5. Separating slow query scans from lock waits.

Never treat lock contention by raising timeouts indefinitely; queues grow and P99 worsens.

### 16.5. Hot Rows and Contention

A `counters` table with one single row incremented by thousands of transactions creates a **hot spot**. Even with trivial SQL, writers serialize on that row's lock.

One mitigation is **sharded counters** summed on read, though that alters consistency models and complicates reads/totals. Never blindly shard account balances when invariants require atomic single-row checks.

### 16.6. Batch Commits and Trade-Offs

Grouping many small writes into one transaction reduces **per-commit/flush overhead**, yet:

- Holds locks and snapshots longer.
- Rolls back the whole batch on one error.
- Increases work requiring retry.
- Strains logs/memory and spikes tail latency.

Choose batch sizes from **workload, isolation, CPU/I/O, failure rates, and latency goals**—no universal number fits all systems.

### 16.7. What to Measure When Transactions Are Slow?

| Metric | Question Answered |
| --- | --- |
| Query execution time | Which SQL statements burn CPU/I/O? |
| Lock wait time | Are transactions queuing behind others? |
| Deadlocks / serialization retries | Are concurrent schedules colliding? |
| Commit / WAL flush latency | Is storage logging or sync replication the bottleneck? |
| Transactions per second | What throughput holds at each load tier? |
| P50 / P95 / P99 | Is there a heavy latency tail? |
| Connection pool wait | Are clients waiting for free connections? |
| Long-running snapshots | Are old snapshots stalling GC/vacuum/checkpoints? |
| Replica lag | Are replica reads stale relative to primary? |
| Backup / restore status | Can data actually be recovered after loss? |
| Outbox lag | Are downstream consumers keeping up with commits? |

Never blame CPU from one utilization metric alone; **storage, locks, network, and queuing** can all dominate.

### 16.8. Benchmarks Must Verify Correctness

A sound transaction benchmark must:

- Use identical datasets, schemas, indexes, and constraints.
- Perform the **exact same business work**.
- Assert **invariants across concurrent schedules**.
- Document isolation level, durability mode, and replication settings.
- Keep client concurrency, hot-key skew, and read/write mixes consistent.
- Report throughput **alongside latency percentiles** and abort/retry rates.
- Never compare a DB with `synchronous_commit = off` against a sync DB and credit speed solely to "a faster engine."

Disabling `fsync`, dropping constraints, or omitting ID checks boosts TPS by **changing the problem and shrinking the guarantee boundary**.

### 16.9. Fault Points Must Be Tested at Exact Boundaries

For a transfer:

~~~text
T0 before BEGIN
T1 after debit, before credit
T2 after credit, before COMMIT
T3 during COMMIT
T4 after DB COMMIT, before client response
T5 after response, before publishing event
T6 after publishing, before broker ACK
~~~

Each boundary has **distinct durability state and client certainty**. A trustworthy test suite verifies:

- At T1/T2, zero **half-committed transfers**.
- At T3, client handles **unknown outcomes**.
- At T4, retrying with the same ID never duplicates the transfer.
- At T5, the outbox prevents losing the event per contract.
- At T6, republished events are deduplicated safely by consumers.

Fault-injection tests belong in isolated non-production environments with proper tooling; **never kill production DBs or cut real power** for exercises.

### 16.10. Reasoning About Interleaving Schedules

Given two transactions reading/writing variable `x`:

~~~text
T1: read x=0
T2: read x=0
T1: write x=1
T2: write x=1
~~~

If each transaction aims to increment `x` by 1, the correct postcondition is `x = 2`. That interleaving yields `x = 1` without update protection. Spotting the anomaly needs no live execution; you can **build a state table and trace step by step**.

Determining whether a specific DB permits that schedule still requires checking its **isolation level and locking/MVCC/validation behavior**, followed by integration tests on that DB.

### 16.11. Reviewing Migrations and DDL

DBMSs differ on **transactional DDL**. In some systems DDL participates in transactions like DML, whereas in others certain DDL statements force implicit commits or cannot roll back as expected.

So never write:

~~~text
BEGIN
ALTER TABLE ...
UPDATE millions of rows
ROLLBACK definitely reverts schema changes on every DB
~~~

as a universal SQL law. For production migrations:

- Check DDL transactional rules per DBMS and statement type.
- Evaluate lock duration and runtime impact.
- Maintain tested backups and rollback plans.
- Prefer backward-compatible staged migrations when needed.
- Monitor replication lag and free storage.

### 16.12. Connection Pools and Transaction Boundaries

A classic bug: code checks out a pooled connection, issues `BEGIN`, runs queries, and skips rollback on an exception. Returning a connection still inside an **open transaction** leaks locks, holds snapshots, and corrupts subsequent requests.

Pools/drivers should **reset sessions and roll back on return**, and app code must use context managers or `try`/`except`/`finally`. Also verify isolation levels, timezones, session settings, and temp tables do not **leak state across requests**.

### 16.13. Application Logs Do Not Drive Transaction Guarantees

Writing application logs around commits:

~~~text
log("transfer completed")
COMMIT
~~~

can log "completed" even if commit fails. Conversely:

~~~text
COMMIT
log("transfer completed")
~~~

can commit cleanly yet crash before logging. That makes **logs an observability signal, not the single source of truth** for transaction outcomes.

Events required to update downstream systems belong in a **transactional outbox**, not ephemeral post-commit stdout logs.

### 16.14. When Is a Simple Transaction Enough?

Not every task needs sagas or 2PC. Simply inserting a `notes` row with a primary key and simple checks can succeed cleanly inside a single statement or implicit/autocommit transaction.

Escalate complexity only when facing:

- Multiple changes that must commit together.
- Concurrency-sensitive invariants.
- Side effects spanning multiple systems.
- Crash or cross-replica recovery requirements.
- Clear deadlines, audit trails, and business accountability.

The foundational mindset is **starting from invariants and fault models**, then selecting the simplest mechanism provably enforcing them rather than starting with the most complex buzzword.

## 17. Guided Exercises and Solutions

### Exercise 1 — A Split Transfer

**Prompt:** A holds 900,000 VND and B holds 100,000 VND. A program debits A by 200,000 and crashes before crediting B, with both `UPDATE`s running in separate autocommit statements. What can the total balance become?

**Solution:** Because the first `UPDATE` already committed while the second never ran, A = 700,000 and B = 100,000, dropping the total to **800,000 VND**—down 200,000 from the original 1,000,000. Separate statements do not form an **atomic transaction**. Wrap both updates in one transaction, verify both succeed, and only then commit.

### Exercise 2 — Classifying A/C/I/D

**Prompt:** Match each statement to an ACID letter:

1. A multi-table transaction must never end half-committed.
2. Committed data survives DB process crashes per contract.
3. Concurrent transactions cannot create schedules violating the chosen isolation level.
4. `balance` stays non-negative per constraint.

**Answer:** (1) **A — Atomicity**; (2) **D — Durability**; (3) **I — Isolation**; (4) **C — Consistency**. For (4), the app and DB must **explicitly define and enforce the constraint**; ACID does not infer "non-negative" from naming a column `balance`.

### Exercise 3 — Constraints Do Not Automatically Enforce Conservation

**Prompt:** A table has `CHECK (balance >= 0)`. Two `UPDATE accounts SET balance = balance + 100` statements run on A and B and commit. Does the DB stop creating 200 new units of money?

**Answer:** No. Both balances remain non-negative. That constraint enforces only a **local per-row invariant**, not \(\sum \text{balance}\) across the system. Conservation requires transactional logic, ledgers, or additional checks.

### Exercise 4 — When Rollback Fails to Undo Side Effects

**Prompt:** Inside a DB transaction, an app updates `orders`, sends an email, catches an error, and runs SQL `ROLLBACK`. Can you guarantee the user never received the email?

**Answer:** No. If the mail provider accepted and dispatched it, SQL `ROLLBACK` **cannot reverse external actions there**. Use a **post-commit outbox and idempotent consumer**, never sending email mid-transaction assuming it participates in atomicity.

### Exercise 5 — Dirty Read

**Prompt:** `T1` writes `A = 50` without committing. `T2` reads `A = 50`, and then `T1` rolls back. What phenomenon occurred?

**Answer:** A **dirty read**, because `T2` read `T1`'s uncommitted change. Under isolation levels disallowing dirty reads, `T2` sees only committed state per contract rather than the uncommitted `50`.

### Exercise 6 — Non-Repeatable Read

**Prompt:** `T1` reads `A = 10`. `T2` updates `A = 20` and commits. `T1` reads `A` again and gets `20`. Is this a dirty read?

**Answer:** No. `T2` committed before `T1`'s second read. This is a **non-repeatable read**: reading the same row twice within `T1` yields different values. It can occur under `READ COMMITTED` depending on the DB.

### Exercise 7 — Phantom

**Prompt:** `T1` counts 7 rows where `status = 'open'`; `T2` inserts a row with `status = 'open'` and commits; `T1` counts again and gets 8. What phenomenon is this?

**Answer:** A **phantom read** in classical classification, because the set of rows matching the predicate changed. Check the DB's predicate/range/snapshot semantics to see which isolation levels prevent this schedule.

### Exercise 8 — Lost Update

**Prompt:** A counter starts at 10. `T1` and `T2` both read 10, compute 11, and write 11, leaving 11. What was the intended value and how do you fix a simple increment?

**Answer:** The intended value is **12**. This is a lost update. In a DB supporting transactional updates properly, use:

~~~sql
UPDATE counters
SET value = value + 1
WHERE id = 'counter-1';
~~~

and check affected rows. Operations depending on multi-row or complex state also need version checks, locks, or suitable serializable isolation.

### Exercise 9 — Write Skew and Two Doctors

**Prompt:** Doctors A and B are both on call. `T1` reads both and marks A off call; `T2` reads both and marks B off call. Both write different rows and commit under isolation allowing write skew. Which invariant broke?

**Answer:** \(\mathrm{oncall}(A) + \mathrm{oncall}(B) \ge 1\). After both commit, the sum is 0. Fix by using **serializable isolation with conflict retries**, locking a shared guard row, or structuring data to force explicit write conflicts.

### Exercise 10 — Does Snapshot Isolation Equal Serializable?

**Prompt:** A transaction sees a consistent snapshot and never reads uncommitted data. Does that prove every execution schedule is serializable?

**Answer:** **No.** Snapshot isolation can still allow **write skew** despite consistent snapshots. Verify the full isolation contract, especially for cross-row invariants.

### Exercise 11 — `SERIALIZABLE` and Retries

**Prompt:** PostgreSQL returns a serialization failure for a five-statement transaction. Should you retry just the last statement or the **whole transaction**?

**Answer:** Typically **roll back and retry the entire transaction**, including re-reading inputs and recomputing decisions. Retries must enforce **bounds/backoff**, keep stable request IDs, and avoid duplicating external side effects.

### Exercise 12 — Conditional Update for the Last Ticket

**Prompt:** Inventory holds one last seat. Two concurrent requests try to buy it. Write one statement decrementing `quantity` only when available, and explain how to tell who succeeded.

**Answer:**

~~~sql
UPDATE inventory
SET quantity = quantity - 1
WHERE item_id = :item_id
  AND quantity >= 1;
~~~

Inspect affected rows: **1** means this request updated the row; **0** means sold out or missing item. Keep the statement inside the same transaction as inserting the booking/order—never return success before commit completes.

### Exercise 13 — Unique IDs and Races

**Prompt:** Two requests both run `SELECT COUNT(*) WHERE transfer_id = 'T1'`, both get 0, and both `INSERT` `T1`. Did pre-selecting solve the race?

**Answer:** No. Concurrent reads can both observe 0. A **DB-enforced `UNIQUE` constraint / `PRIMARY KEY`** on `transfer_id` prevents two rows with the same key from committing; code must handle the conflict and compare prior payloads instead of inventing a new ID to double-transfer.

### Exercise 14 — Balance Sum Invariant

**Prompt:** A = 500, B = 300, C = 200. `T1` transfers 100 A→B; `T2` transfers 50 B→C. Assuming both commit properly with no fees or other activity, find final balances and total.

**Solution:** After `T1`: A = 400, B = 400, C = 200. After `T2`: A = 400, B = 350, C = 250. Total:

\[
400 + 350 + 250 = 1000
= 500 + 300 + 200.
\]

In practice `T1` and `T2` do not have to finish in **that fixed order**; under the given preconditions, transfers conserve the sum. If funds run short or external activity occurs, analyze commits/rollbacks accordingly.

### Exercise 15 — SQLite Rollback When Target Missing

**Prompt:** In Section 10's SQLite `transfer` function, the debit updated one row on A yet the credit updated **0 rows** on B. When code raises an exception and calls `rollback`, what must happen?

**Answer:** The uncommitted debit from that transaction must be undone, and no new `transfer_id` commits from it. Never place an unconditional `COMMIT` inside `finally`, which could commit a broken half-transfer.

### Exercise 16 — SQLite's `BEGIN IMMEDIATE`

**Prompt:** Can you reuse PostgreSQL's exact `SELECT ... FOR UPDATE` row-locking pattern verbatim in SQLite?

**Answer:** No. SQLite **does not support that `FOR UPDATE` syntax**. It manages write exclusivity differently; `BEGIN IMMEDIATE` proactively starts a write transaction under SQLite's contract. Always verify SQLite's locking semantics instead of assuming PostgreSQL-style row locks.

### Exercise 17 — Durability and Power Loss

**Prompt:** A Python program writes to a file, calls `stream.flush()`, and succeeds. Does that guarantee bytes survive power loss on every system?

**Answer:** No. A user-space stream `flush()` does not guarantee `fsync` or durable disk media persistence. You must evaluate **filesystem, OS, `fsync`/storage barriers, hardware, and the fault model**. In databases, durability depends on journals/WAL, commit settings, and hardware configuration.

### Exercise 18 — Why WAL Does Not Replace Backups

**Prompt:** A DBA claims "WAL logs every transaction, so we do not need backups even if an operator accidentally deletes a table and commits." Correct?

**Answer:** No. WAL supports crash recovery and replication, yet a **validly committed `DELETE`** is dutifully persisted as part of the consistent history. Recovering state prior to the mistake requires backups or point-in-time recovery tested via restores. Without sufficient snapshots/log archives, prior state may be unrecoverable.

### Exercise 19 — RPO/RTO

**Prompt:** A service tolerates losing at most 10 minutes of data and must recover within 2 hours. Identify RPO and RTO.

**Answer:** **RPO = 10 minutes**, **RTO = 2 hours**, within the defined fault model and scope. Taking backups every 10 minutes does **not by itself guarantee** meeting RTO: restore duration, data volume, consistency checks, DNS/traffic cutover, and operations also count.

### Exercise 20 — Primary/Replica and Read-Your-Writes

**Prompt:** A client writes an order to the primary, gets commit success, reads from an async replica, and misses the order. Does that prove the primary violated ACID?

**Answer:** No. The replica may simply have **not yet applied** the commit. This is **replication lag / read-path consistency**. If the API promises read-your-writes, route reads to the primary or wait for replica catch-up rather than hoping it speeds up.

### Exercise 21 — Unknown Commit Outcome

**Prompt:** A client sends `COMMIT` and loses the connection before receiving the response. Should it assume rollback and submit a new transfer with a fresh UUID?

**Answer:** **No.** The outcome is **unknown**: the DB may have committed. Keep the **same stable transfer ID**, query durable state/status, or retry through an idempotent contract to prevent double transfers.

### Exercise 22 — 2PC Coordinator Crash

**Prompt:** In 2PC, DB X entered `prepared` and voted YES, and then the coordinator gets partitioned before sending the decision. Can X unilaterally abort immediately while still guaranteeing atomicity with DB Y?

**Answer:** Not in classic 2PC. If X aborts unilaterally while the coordinator decided commit and Y committed, global atomicity breaks. Participants may have to **wait for recovery or authoritative resolution**, causing prepared-transaction blocking and held locks.

### Exercise 23 — Sagas and Compensation

**Prompt:** Hotel booking commits a room hold, flight booking fails, so the app invokes the hotel cancellation API. Should you describe the workflow as an "atomic rollback"?

**Answer:** No. This is **saga compensation**: the hotel hold already executed externally; cancellation is a separate new action that can lag or fail. Maintain durable workflow state, retries/idempotency, and visibility into **compensating** states.

### Exercise 24 — Dual Write and Outbox

**Prompt:** A service commits an order to the DB and crashes before publishing the event. Suggest the minimal change so crashes there never drop the "intent to publish."

**Answer:** Insert both the **order and the outbox event inside the same local DB transaction**; have a dispatcher publish after commit. The worker retries by `event_id`; consumers enforce **deduplication/idempotency** since crashes between broker ACK and marking outbox published can cause duplicate deliveries.

### Exercise 25 — ACKing the Broker Before DB Commit

**Prompt:** A consumer receives an event, ACKs the broker immediately, and then writes the DB—crashing before DB commit. Why is this dangerous?

**Answer:** The broker may mark the message delivered and **stop redelivering** per contract, leaving no DB update. Under at-least-once delivery, commit durable state and claim `event_id` in the DB first, **then ACK**, handling occasional duplicates if an ACK fails post-commit.

### Exercise 26 — Retrying Serialization vs. Unknown Outcomes

**Prompt:** Compare two errors: (A) DB aborts for serialization conflict; (B) connection drops during `COMMIT`. Pick the strategy for each.

**Answer:** (A) **Retry the entire transaction** with fresh reads, bounded backoff, and the same logical ID. (B) **Inspect durable state by stable ID/deduplication** before deciding further action, because the commit may have succeeded. Never handle both with a loop generating fresh UUIDs.

### Exercise 27 — Long Transactions and Locks

**Prompt:** A transaction locks account A and then calls an 8-second HTTP API. If 100 other requests try to modify A, what happens?

**Answer:** Requests queue behind the lock, time out, or pile up, hurting tail latency and throughput. Move **external HTTP calls outside the transaction** and revalidate conditions in a short transaction, or adopt an appropriate multi-step workflow if cross-service atomicity is needed.

### Exercise 28 — Designing an End-to-End Solution

**Prompt:** Placing an order requires: (i) decrementing inventory in the DB, (ii) inserting the order in the same DB, (iii) notifying shipping via a broker, and (iv) charging payment via an external gateway API. Propose guarantee boundaries.

**Solution Hints:**

1. Use a **local DB transaction** for (i), (ii), constraints, and an **outbox event** where business timing fits.
2. Decrement inventory using a **conditional `UPDATE`** and verify affected rows.
3. Enforce a durable order/request ID with unique constraints and saved outcomes to stop duplicates.
4. Let the outbox dispatcher publish to the broker; shipping consumers apply deduplication against redelivery.
5. Coordinate the payment gateway via a **workflow/saga** using provider idempotency keys if available.
6. When payment fails, run **compensation** or mark order/inventory reservation expired/cancelled per design.
7. If the payment request times out, **query payment intent/status by ID** rather than blindly re-charging.
8. Add reservation deadlines/leases/TTL, audits, reconciliation, and metrics.
9. Never mislabel the whole flow a **single global ACID transaction** unless all systems genuinely join a distributed transaction protocol.
10. Test crashes along **commit / publish / payment / ACK** boundaries and verify invariants.

### 17.1. Quick Self-Check Quiz

**1. Does a successful `COMMIT` mean the confirmation email was sent?**  
No, unless a separate workflow mechanism tracks and confirms email completion per contract.

**2. Does `ROLLBACK` erase an external HTTP POST that already executed?**  
No. You need idempotency or explicit compensation at the receiving service.

**3. Does reading a consistent snapshot guarantee serializability?**  
No; write skew can still happen.

**4. Can a syntactically valid transaction fail under `SERIALIZABLE`?**  
Yes; the DB may abort it to preserve serializability, requiring full-transaction retries.

**5. Should a dropped connection during `COMMIT` be treated as a definite rollback?**  
No, the outcome is unknown.

**6. Does primary durability mean read replicas immediately see the commit?**  
No; that depends on the replication contract.

**7. Does WAL undo the damage of an already-committed `DELETE`?**  
Not automatically; restoring earlier state requires backups or PITR.

**8. Does 2PC hurt availability for free?**  
No; prepared participants may block while awaiting an unreachable coordinator's decision.

**9. Does an outbox guarantee publishing strictly once?**  
Not by itself; redeliveries require idempotent consumers.

**10. Does a unique constraint verify that a retried request carries the exact same payload?**  
No; application logic must compare canonical parameters and define ID semantics.

**11. Are `fsync` and Python's `stream.flush()` equivalent?**  
No; they operate on different layers with different durability contracts.

**12. Can a long-running read transaction still strain resources without writing anything?**  
Yes—it can pin snapshots, connections, locks, or delay garbage collection depending on the DB.

## 18. Summary: Designing Transactions from Guarantee Boundaries

### 18.1. Ten Core Takeaways

**One — A transaction is a logical boundary.** Statements inside a local transaction commit or abort together under the DB's contract, without pulling external services inside that boundary.

**Two — Atomicity does not mean "no external effect ever happened."** It protects **DB transaction outcomes**, never automatically retracting sent emails, HTTP calls, or provisioned cloud resources.

**Three — Consistency needs explicit, enforced invariants.** The DB enforces declared constraints; application logic must accurately encode money arithmetic, authorization, state transitions, and checks.

**Four — Isolation governs all concurrent schedules.** `READ COMMITTED`, `REPEATABLE READ`, snapshot isolation, and `SERIALIZABLE` differ in meaning and implementation; write skew can still occur under consistent snapshots.

**Five — Serializable does not eliminate errors and retries.** DBs can abort transactions to preserve serializability; applications must retry **the full logic** within bounds and with idempotency.

**Six — Durability depends on fault models and configuration.** WAL, flushes, `fsync`, hardware, and replication determine which commits survive which failures. "Committed" never guarantees surviving all disasters automatically.

**Seven — Backups/restores differ from crash recovery.** A DB can restart cleanly after crashes yet still require restoration after accidental deletes, storage corruption, or business bugs. Test RPO and RTO regularly.

**Eight — Cross-service atomicity must be explicitly engineered.** 2PC requires protocol-capable participants; sagas involve intermediate visibility and compensations; outboxes persist **publish intent** rather than guaranteeing single delivery on their own.

**Nine — Timeouts do not prove failure.** When a client loses a response during commit, rely on **stable IDs and state lookup**; retrying with fresh IDs invites double execution.

**Ten — Optimizing transactions must never alter correctness.** Shrink lock durations, use conditional updates, and tune indexes/queues—benchmarking under identical isolation and durability rather than turning off constraints or sync guarantees to inflate numbers.

### 18.2. Tool Selection Table by Boundary

| Problem | Suitable Starting Point | What to Verify |
| --- | --- | --- |
| Single independent DML statement | Statement transaction / autocommit | Constraints, affected rows, commit |
| Multiple tables in one DB | Local transaction + rollback | Atomicity, isolation, DDL rules |
| Decrementing last inventory unit | Conditional `UPDATE` + affected rows | Contention/locks and order insert in same TX |
| Cross-row invariant | `SERIALIZABLE`, guard locks, or schema redesign | Write skew, phantoms, retries |
| HTTP-retried money transfer | Transaction + stable transfer ID | Unique ID, payload check, unknown commits |
| DB plus message broker | Transactional outbox + idempotent consumer | Duplicate publishes, lag, retention |
| Multiple DBs supporting `prepare` | 2PC or distributed DB transaction | Blocking/recovery, participants, coordinator |
| Independent non-prepare APIs | Saga / TCC / workflow | Intermediate states, compensations, leases, retries |
| Commits surviving power loss | Durability settings + storage contract | WAL/`fsync`/barriers, config, fault model |
| Recovery from regional outage | Replication + backups / PITR | RPO/RTO and restore drills |
| Immediate reads after write on replicas | Routing / causal tokens / sync wait | Read-your-writes guarantees |
| Slow transactions under load | Lock, WAL, query, and pool profiling | Throughput, P99, abort rate, queuing |

### 18.3. Checklist Before Claiming "ACID Guaranteed"

1. **Define invariants** and pre/postconditions explicitly in words or formulas.
2. **Map transaction scope**: DBs, engines, tables, shards, and participants.
3. **Verify schema constraints** and affected row counts on every DML statement.
4. **Pick isolation level** for invariant correctness, not speed alone.
5. **Handle concurrency** with conditional updates, versioning/locks, or serializable isolation.
6. **Keep transactions short** and avoid unnecessary network waits while holding locks.
7. **Define commit/rollback** in every error path; prevent open transactions leaking in pools.
8. **Verify durability settings** across WAL/`fsync`/storage/replication contracts.
9. **Design for unknown outcomes** on connection loss at `COMMIT`.
10. **Enforce stable request IDs and idempotency** on side-effecting calls.
11. **Do not pretend external APIs sit inside DB ACID**; use outbox, sagas, or 2PC where applicable.
12. **Design crash recovery** across steps already committed in external systems.
13. **Maintain backups/restores and RPO/RTO** for failures local durability cannot cover.
14. **Run concurrency and fault-injection tests** in isolated environments across commit/publish/ACK edges.
15. **Measure throughput, tail latency, lock waits, retries, and outbox lag** under realistic workloads.
16. **Document guarantee limits** matching actual DB versions, configurations, and connected services.

### 18.4. Conclusion

**Transactions and ACID** provide the foundation for reasoning about state mutations: **atomicity** binds changes inside a commit/abort boundary; **consistency** ties valid states to invariants; **isolation** governs concurrent interactions; and **durability** protects confirmed commits across defined failure classes.

Yet the four letters of ACID do not answer **every question in a real system**. A sound transaction on a primary DB does not mean replicas caught up, emails went out, brokers avoided duplicates, payment gateways charged once, or data survived total hardware loss. Each boundary carries its own **API contract, protocol, timing, and fault model**.

In practice, start from **checkable invariants and success conditions**; pick strong enough transactions, isolation, and constraints; recover via durable log/storage contracts; use **stable IDs, transactional outboxes, idempotency, sagas, or distributed commit** when crossing boundaries; and test crashes, races, and dropped responses. This connects **persistent data** with **logic, algorithms, concurrency, operating systems, networking, databases, and fault-tolerant software design**—building systems that not only run fast, but **stay right when events happen out of order**.
