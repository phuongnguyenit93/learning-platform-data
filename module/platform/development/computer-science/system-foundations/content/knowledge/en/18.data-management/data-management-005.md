# Transactions, Atomicity, Consistency, and Durability

A banking application needs to transfer 500,000 VND from account A to account B. The system must debit A and credit B. If the process stops after debiting A but before crediting B, the data becomes wrong: money vanishes from the sender's account without arriving at the recipient's account. If two transactions read A's balance simultaneously before updating, both might spend the same funds. If the server reports success and loses power before the data is durably stored, the user may see a confirmed transaction whose data disappears after restart.

Database management systems use **transactions** to group related operations into a single unit with rules for starting, completing, or aborting. The four ACID properties describe the core guarantees:

- **Atomicity:** all changes of the transaction are applied, or none are applied.
- **Consistency:** a valid transaction moves data from one rule-satisfying state to another rule-satisfying state.
- **Isolation:** concurrent transactions do not observe or overwrite each other in ways that violate the chosen isolation level.
- **Durability:** after the DBMS confirms a commit, results are protected against failure types within the system's guaranteed scope.

ACID is the foundation for understanding how applications store data safely, how databases handle concurrent access, and how they recover after crashes. Exact guarantees depend on the DBMS, configuration, storage type, and transaction implementation.

## 1. What is a transaction?

A **transaction** is a sequence of data read or write operations treated by the DBMS as a single logical unit. A transaction may consist of one SQL statement or multiple statements that must succeed together.

For example, a money transfer involves:

1. Verifying the sender and recipient accounts.
2. Checking the balance and account status.
3. Debiting the sender's account.
4. Crediting the recipient's account.
5. Recording the transaction history.
6. Finalizing all changes together.

If any mandatory step fails, the system must abort all uncommitted changes. If all conditions are met, the system commits the transaction.

### Transaction lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE: BEGIN
    ACTIVE --> ACTIVE: read / write data
    ACTIVE --> COMMITTED: COMMIT succeeds
    ACTIVE --> ABORTED: ROLLBACK or error
    ACTIVE --> ABORTED: crash / transaction canceled
    COMMITTED --> [*]
    ABORTED --> [*]
~~~

A transaction typically passes through these states:

- `ACTIVE`: operations are currently executing.
- `COMMITTED`: the DBMS has accepted and recorded the transaction's results.
- `ABORTED`: the transaction is canceled; uncommitted changes are not retained as results of the transaction.

Applications must not infer that a single SQL statement succeeding means the entire transaction has committed. Only when commit succeeds according to the DBMS contract is the transaction considered complete.

### BEGIN, COMMIT, and ROLLBACK

In SQL, an explicit transaction typically looks like:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A';

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B';

COMMIT;
~~~

- `BEGIN` starts an explicit transaction.
- Subsequent read/write statements belong to that transaction.
- `COMMIT` asks the DBMS to confirm and finalize changes.
- `ROLLBACK` cancels the uncommitted changes of the transaction.

If a statement fails, how the transaction reacts depends on the DBMS and error type. Some DBMSs mark the transaction as failed and require a rollback; the application must check each statement's result and the commit result.

The application may also lose its connection right after sending `COMMIT` before receiving acknowledgment. In that case, the commit outcome on the client side is unknown: the database may have committed and only the response was lost. Never assume a dropped connection means the transaction rolled back. For critical business operations, attach a unique transaction ID to look up commit status or retry idempotently.

### Autocommit

Many database tools and libraries enable **autocommit** mode: each standalone statement is automatically committed if it succeeds. When multiple statements must belong to a single business unit, the application must open an explicit transaction or use the library's transaction API.

Do not assume two consecutive statements always belong to the same transaction. Check autocommit defaults and how the driver manages connections.

## 2. Atomicity

Atomicity ensures a transaction is processed on an **all-or-nothing** basis. If the transaction commits, all of its changes take effect. If the transaction aborts or rolls back, uncommitted changes are not left partially applied as a valid transaction outcome.

### Money transfer example

Suppose account A has 1,000,000 VND and account B has 200,000 VND. A 500,000 VND transfer must bring the system to:

| Account | Before transaction | After transaction if committed |
|---|---:|---:|
| A | 1,000,000 | 500,000 |
| B | 200,000 | 700,000 |
| Total | 1,200,000 | 1,200,000 |

If updating A succeeds but updating B fails, rollback must restore A to 1,000,000 VND. The system must not keep a half-finished state.

~~~mermaid
flowchart TD
    A["BEGIN transaction"] --> B["Debit 500,000 from A"]
    B --> C["Credit 500,000 to B"]
    C --> D{"All steps valid?"}
    D -->|Yes| E["COMMIT: keep both changes"]
    D -->|No| F["ROLLBACK: undo both changes"]
~~~

### SQL example with conditional checks

The example below illustrates transfer logic inside a transaction. Specific syntax for checking affected row counts and handling errors must be adapted to the programming language, driver, and DBMS.

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A'
  AND status = 'ACTIVE'
  AND balance >= 500000;

-- The application must verify exactly one row was updated.
-- If not, ROLLBACK and report insufficient balance or missing account.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B'
  AND status = 'ACTIVE';

-- The application must verify exactly one row was updated.
-- If not, ROLLBACK.

INSERT INTO transfers (from_account, to_account, amount, status)
VALUES ('A', 'B', 500000, 'COMPLETED');

COMMIT;
~~~

The key point is that all changes must be inside the transaction together: updating both balances and recording the transfer history. If history is recorded outside the transaction, a transfer record could exist without matching committed balances, or vice versa.

### Rollback and savepoints

`ROLLBACK` discards all uncommitted changes of a transaction. For a business flow with optional steps, an application can create a **savepoint** to roll back partially:

~~~sql
BEGIN;

UPDATE orders
SET status = 'PROCESSING'
WHERE order_id = 2048;

SAVEPOINT before_optional_discount;

-- Try applying an optional discount.
UPDATE orders
SET discount = 50000
WHERE order_id = 2048;

-- If the discount step is invalid:
ROLLBACK TO SAVEPOINT before_optional_discount;

COMMIT;
~~~

A savepoint allows rolling back to a point within the same transaction. It is not an independent transaction and does not make data durable before the outermost transaction commits.

### How is atomicity implemented?

A DBMS may use logs, page copies, undo information, versioning, or a combination of techniques. The general idea is that the system knows which changes belong to which transaction and holds enough information to preserve committed changes and discard uncommitted changes after an error.

Atomicity does not automatically ensure operations outside the database are undone. If a transaction inserts an order and sends an email, rolling back the database cannot unsend the email. For external side effects, design an outbox, saga, or separate compensation mechanism.

## 3. Consistency

Consistency in ACID means a valid transaction must preserve defined **invariants** and data constraints. If the pre-transaction state is valid, the post-commit state must also be valid.

Example invariants:

- An account balance must not be negative if overdrafts are disallowed.
- Customer IDs must be unique.
- Every order must reference an existing customer.
- Inventory quantity must not fall below 0.
- An order total must equal the sum of line items plus taxes and fees per calculation rules.
- A transfer transaction must have a valid sender account, recipient account, and amount.

### Database constraints

A DBMS can enforce many rules with constraints:

~~~sql
CREATE TABLE accounts (
    account_id   VARCHAR(32) PRIMARY KEY,
    owner_id     BIGINT NOT NULL,
    balance      DECIMAL(18, 2) NOT NULL,
    status       VARCHAR(16) NOT NULL,
    CONSTRAINT chk_balance_nonnegative CHECK (balance >= 0),
    CONSTRAINT chk_account_status
        CHECK (status IN ('ACTIVE', 'FROZEN', 'CLOSED'))
);

CREATE TABLE transfers (
    transfer_id  BIGINT PRIMARY KEY,
    from_account VARCHAR(32) NOT NULL REFERENCES accounts(account_id),
    to_account   VARCHAR(32) NOT NULL REFERENCES accounts(account_id),
    amount       DECIMAL(18, 2) NOT NULL CHECK (amount > 0),
    status       VARCHAR(16) NOT NULL,
    CONSTRAINT chk_transfer_accounts_differ
        CHECK (from_account <> to_account)
);
~~~

Common constraint types:

| Constraint | Guarantee |
|---|---|
| `PRIMARY KEY` | Each row has a unique, non-NULL identifier. |
| `UNIQUE` | Value or combination of values is not duplicated per DBMS rules. |
| `FOREIGN KEY` | Referenced values obey inter-table relationships. |
| `NOT NULL` | Column must contain a value. |
| `CHECK` | Value must satisfy a conditional expression. |

Constraints protect data even when multiple applications write to the database concurrently. Validation in the UI or application code is still necessary for friendly error messages, but should not be the sole defense for critical invariants.

### Consistency does not automatically know every business rule

The DBMS only checks rules that are explicitly expressed and configured. For example, a `balance >= 0` constraint does not automatically ensure total funds across two accounts are conserved if the application debits one account and forgets to credit the other. Multi-row or multi-table rules may require transactions, appropriate constraints, triggers, or carefully designed application logic.

Thus, consistency results from combining:

- Database constraints and data types.
- Business logic in applications or stored procedures.
- Transactions ensuring related changes complete together.
- Audits and monitoring to detect anomalous data.

### ACID consistency is not CAP consistency

Both terms translate as "consistency," yet they refer to two different concepts:

- **ACID consistency:** transactions preserve data invariants and constraints.
- **Consistency in CAP or distributed models:** replicas or nodes observe data ordering and values according to a specific consistency model.

Do not use these two concepts interchangeably. A database can enforce constraints with ACID while still having lagging read replicas if configured with asynchronous replication.

## 4. Isolation

Isolation addresses situations where multiple transactions execute concurrently. The goal is to prevent interleaved operations from corrupting data or producing unexpected results.

If transactions only ran strictly one after another, reasoning would be easy, but throughput would be low. Databases allow concurrent execution to improve throughput. Isolation defines what one transaction can see from other transactions and how conflicts are resolved.

### Execution schedules

An execution schedule describes the ordering of read/write operations across multiple transactions. Two transactions can interleave:

~~~text
Transaction T1       Transaction T2
---------------      ---------------
BEGIN
READ balance(A)
                     BEGIN
                     READ balance(A)
UPDATE balance(A)
                     UPDATE balance(A)
COMMIT
                     COMMIT
~~~

Without appropriate isolation, T2 can write based on a stale read and overwrite T1's change.

### Concurrency anomalies

**Dirty read:** T1 modifies a value without committing; T2 reads that value. T1 then rolls back. T2 has acted on a value that never became committed data.

**Non-repeatable read:** T1 reads a row; T2 updates and commits that row; T1 reads the same row again and sees a new value.

**Phantom read:** T1 queries a set of rows matching a condition; T2 inserts or deletes rows affecting that condition and commits; T1 re-runs the same query and gets a different result set.

**Lost update:** two transactions read an old value, each computes a new value and writes it; the later write can overwrite the earlier transaction's update.

**Write skew:** two transactions read the same snapshot and each updates a different row. Each transaction individually sees the business rule satisfied, yet when both commit, the overall invariant is violated.

Write skew example: a shift must always have at least one doctor on call. Two doctors A and B are both on call. Two concurrent transactions both read that two doctors are on call; T1 takes A off call, T2 takes B off call. Because each updates a different row, both can commit, leaving nobody on call if the system lacks suitable isolation or constraints.

### Transaction isolation levels

SQL defines standard isolation levels. Exact behavior and implementations can vary across DBMSs.

| Isolation level | Dirty read | Non-repeatable read | Phantom read | Notes |
|---|---|---|---|---|
| Read Uncommitted | Possible | Possible | Possible | Weakest level; some DBMSs implement it nearly like Read Committed. |
| Read Committed | No | Possible | Possible | Each statement typically reads data committed as of an appropriate point. |
| Repeatable Read | No | No per standard | Possible per standard | Phantom and snapshot handling depends on the DBMS. |
| Serializable | No | No | No | Aims for equivalence to some valid serial order; transactions may wait or abort. |

Do not assume an isolation level name guarantees identical internal behavior across every DBMS. Read your DBMS documentation and verify how it implements snapshots, locking, and serialization failures.

### Serializable

Serializable is the strongest standard SQL isolation level. The outcome of concurrent transactions must be equivalent to some serial execution order.

A DBMS may achieve this via locking, conflict checks, dependency tracking, or a combination of techniques. A transaction may be aborted if the DBMS detects an unserializable schedule. Applications must be prepared to retry an entire transaction aborted due to a serialization failure.

Serializable does not mean every transaction physically executes one by one from start to finish. The DBMS can still run transactions concurrently as long as the outcome matches a valid serial order.

### Snapshot isolation and MVCC

Many DBMSs use **Multi-Version Concurrency Control (MVCC)**. Instead of forcing every reader to wait for writers, the DBMS retains multiple row versions and lets a transaction read the version corresponding to its snapshot.

Common benefits:

- Readers block writers less.
- Writers block readers less.
- Transactions can read a consistent point-in-time or snapshot view.

However, snapshot isolation is not synonymous with serializable. Two transactions can read the same snapshot and update different rows, creating write skew. Some DBMSs provide Serializable Snapshot Isolation or conflict-detection mechanisms to prevent this.

~~~mermaid
flowchart TD
    A["Transaction begins"] --> B["Take snapshot / determine visible versions"]
    B --> C["Read matching versions"]
    C --> D["Create new write version"]
    D --> E{"Write conflict?"}
    E -->|No| F["Commit new version"]
    E -->|Yes| G["Wait, check, or abort"]
~~~

### Locking and two-phase locking

One way to implement isolation is via locks:

- **Shared lock (S):** allows multiple transactions to read a resource concurrently.
- **Exclusive lock (X):** grants exclusive write access; typically prevents other transactions from reading/writing per locking rules.

In the **Two-Phase Locking (2PL)** protocol, a transaction has an acquiring phase and a releasing phase. Strict 2PL holds write locks until commit or rollback, avoiding certain schedules that read uncommitted data and simplifying recovery.

Locks increase isolation but can cause waiting, deadlocks, and reduced concurrency. The DBMS must detect deadlocks and abort a transaction to break the wait cycle.

### Deadlocks

A deadlock occurs when transactions wait on each other in a cycle:

~~~mermaid
flowchart LR
    T1["T1 holds lock A"] --> W1["T1 waits for lock B"]
    T2["T2 holds lock B"] --> W2["T2 waits for lock A"]
    W1 --> T2
    W2 --> T1
~~~

For example, T1 locks row A and waits for B, while T2 locks B and waits for A. Neither transaction can progress without intervention.

The DBMS typically detects cycles in a wait-for graph, picks a victim transaction, and rolls it back. Applications must handle deadlock errors by retrying the transaction after a short bounded wait.

Deadlocks can be reduced by:

- Accessing resources in the same consistent order across all transactions.
- Keeping transactions short.
- Locking only the rows needed.
- Avoiding waiting on users or network calls while holding locks.
- Implementing bounded retries with jitter.

## 5. Durability

Durability guarantees that once the DBMS confirms a transaction commit, its results survive the failure types the system configuration commits to withstand.

For example, after a bank confirms a successful transfer, a power outage or database process crash must not cause the committed transaction to disappear from recovered data.

### Write-Ahead Logging (WAL)

Many DBMSs use **Write-Ahead Logging (WAL)**. Changes are recorded in the log before corresponding data pages are written to their main storage locations.

Core rule: log records describing a change must be durably persisted before the DBMS writes the data page containing that change in the required order.

A general flow:

1. A transaction modifies data in the DBMS buffer/cache.
2. The DBMS generates log records describing the change.
3. On commit, the DBMS writes a commit record to the log.
4. The log must be flushed to durable storage per durability settings.
5. Data pages can be written later; not all data pages must be written immediately at commit time.
6. After a crash, the DBMS reads the log to redo committed changes and undo or discard uncommitted changes per its recovery mechanism.

~~~mermaid
flowchart TD
    A["Transaction updates data in buffer"] --> B["Create log record"]
    B --> C["Append log in WAL order"]
    C --> D["Write commit record"]
    D --> E["Flush log durably"]
    E --> F["Confirm COMMIT"]
    F --> G["Write data page later"]
    H["Crash / restart"] --> I["Read recovery log"]
    I --> J["Redo committed transactions"]
    I --> K["Undo / discard uncommitted transactions"]
~~~

WAL lets the DBMS recover without forcing every data page to disk on every commit. This improves performance while preserving log-based recoverability.

### Buffer cache and storage devices

The DBMS typically modifies data pages in the buffer cache first. A page modified in memory but not yet written to disk is called a dirty page. WAL allows deferring dirty page writes as long as the necessary log records are durably written in order.

True durability ultimately depends on actual flushes reaching the storage device and the device honoring flush commands. A controller or drive with volatile caching unprotected against power loss can undermine guarantees if it reports writes complete before data is truly durable.

### Commit acknowledgment and configuration

Not all configurations offer the same guarantee level:

- Synchronous commit modes typically wait for the commit log record to be flushed before returning success.
- Some configurations allow asynchronous commit to lower latency; a crash can lose recently acknowledged transactions.
- Synchronous vs. asynchronous replication affects whether data exists on a standby node if the primary fails.
- `fsync` settings, device caches, filesystems, and storage infrastructure all affect actual durability.

Therefore, understand precisely what the DBMS confirms when returning a successful commit. Do not describe an asynchronous commit setup as absolute durability against all failures.

### Durability is not backups

WAL and crash recovery handle process or server crashes within supported limits, but do not replace backups:

- A user accidentally deletes data and commits; that transaction is still durable.
- An application writes wrong data that still passes constraints; the DBMS does not know business intent.
- Logic bugs or malware can modify or delete committed data.
- Total storage failure or site disasters require proper backups and replication.

Backups, point-in-time recovery, replication, and restore testing are complementary layers to transaction durability.

## 6. Complete example: transferring money in a transaction

A basic design requires:

1. Authenticating the caller and checking account permissions.
2. Validating a positive amount and valid, distinct sender/recipient accounts.
3. Opening a transaction.
4. Debiting conditionally to prevent negative balances.
5. Crediting the recipient account.
6. Recording transfer history.
7. Committing.
8. Returning success only after commit is confirmed.

Illustrative SQL example:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 500000
WHERE account_id = 'A'
  AND status = 'ACTIVE'
  AND balance >= 500000;

-- Application verifies affected row count equals 1.
-- If 0: ROLLBACK and return an appropriate error.

UPDATE accounts
SET balance = balance + 500000
WHERE account_id = 'B'
  AND status = 'ACTIVE';

-- Application verifies affected row count equals 1.
-- If 0: ROLLBACK.

INSERT INTO transfers (
    transfer_id, from_account, to_account, amount, status
)
VALUES (
    90001, 'A', 'B', 500000, 'COMPLETED'
);

COMMIT;
~~~

This illustrates transaction structure, not a complete stored procedure. In real applications, handle the rollback branch when any condition fails, avoid reusing `transfer_id`, and check commit errors. Use `DECIMAL` or smallest integer currency units for money; never use binary floating-point numbers for exact monetary amounts.

### Two transactions withdrawing concurrently

Suppose A has 600,000 VND. Two concurrent requests each try to withdraw 400,000 VND:

- T1 reads balance 600,000.
- T2 reads balance 600,000.
- T1 computes remaining 200,000.
- T2 also computes remaining 200,000.
- Both write 200,000.

This causes a lost update if the system does not prevent writes based on stale reads. Worse, if both transactions insert separate withdrawal records, the ledger may record 800,000 VND withdrawn while the balance only dropped by 400,000 VND.

A safe approach uses a conditional update:

~~~sql
UPDATE accounts
SET balance = balance - 400000
WHERE account_id = 'A'
  AND balance >= 400000;
~~~

The DBMS locks or checks conflicts when updating the row. Only one transaction can succeed if the balance cannot cover both. The application must inspect the updated row count and execute the full business flow inside a transaction. Depending on the DBMS and isolation level, explicit row locks or retries on serialization failures may be needed.

## 7. Transactions and data constraints

Transactions help multiple operations succeed together, but `COMMIT` alone does not prove all business rules were obeyed. Transactions must be combined with constraints and business checks.

### Check before writing or check during writing?

A common bug is reading and checking in the application, then writing without locking or conditions:

~~~text
balance = SELECT balance
if balance >= amount:
    UPDATE balance = balance - amount
~~~

Two requests can read the same balance and both pass the check. Instead:

- Put the condition into the `UPDATE` statement.
- Use `SELECT ... FOR UPDATE` when rows must be locked before deciding.
- Use optimistic concurrency with a `version` column and `WHERE version = ...`.
- Choose an isolation level strong enough to protect invariants.

### Optimistic concurrency control

For low-contention data, applications can use version numbers:

~~~sql
UPDATE documents
SET content = 'new content',
    version = version + 1
WHERE document_id = 42
  AND version = 7;
~~~

If updated rows equal 1, the application wrote against the expected version. If 0, the document was modified by another transaction or no longer exists; the application must re-read, merge changes, or report a conflict.

### Deferred constraints

Some DBMSs support deferring certain constraint checks until the end of a transaction. This is useful when a sequence of edits temporarily violates a constraint while the final state is valid, such as swapping two unique values. Support and syntax depend on the DBMS; not all constraint types can be deferred.

## 8. Choosing an appropriate isolation level

Higher isolation levels reduce unexpected execution schedules but can increase waiting, aborts, and retries. Lower levels can increase throughput but require applications to understand which anomalies are allowed.

### Selection guide

| Workload type | Consideration |
|---|---|
| Reading lists or dashboards tolerant of changes between statements | Read Committed may suffice. |
| Updating a single row conditionally in one statement | Read Committed is often suitable, though verify row counts and DBMS locking rules. |
| Multi-row calculations needing a consistent snapshot | Repeatable Read or snapshot isolation may fit; check for write skew risk. |
| Preserving complex invariants across multiple rows | Serializable or explicit locks/constraints as appropriate. |
| Financial, inventory, or booking tasks | Design transactions and invariants carefully; do not just pick an isolation level and assume all bugs are solved. |

There is no single best isolation level for every query. Start from the invariants to protect, identify concurrent schedules that could violate them, and then pick suitable constraints, locks, version checks, or isolation.

### Retrying aborted transactions

At Serializable or with optimistic concurrency, the DBMS may abort a transaction to preserve correctness. Applications should:

1. Recognize retryable errors such as deadlock victims or serialization failures.
2. Roll back the current transaction if not already aborted automatically.
3. Wait a short duration with jitter.
4. Re-run the entire transaction from the beginning with fresh data.
5. Bound the number of retries and log when limits are exceeded.

Never re-run only the final statement if earlier steps relied on an old snapshot or stale reads.

## 9. Transaction boundaries and performance

Transactions that are too short may fail to cover required business steps; transactions that are too long can hold locks, data versions, and resources for extended durations, reducing throughput.

### Keep transactions short

- Prepare data and validate inputs before opening a transaction if they do not depend on mutable database state.
- Include only the database operations requiring atomicity inside the transaction.
- Do not wait for user confirmation while a transaction is open.
- Avoid HTTP calls, sending emails, or waiting on message brokers while holding transactions/locks.
- Create suitable indexes to shorten query execution and lock duration.
- Commit or roll back early once the outcome is known.

### Do not split transactions arbitrarily

Splitting a transfer into two separate transactions allows the system to commit the debit and crash before the credit. Only split when the business domain permits intermediate states and has clear recovery, compensation, or workflow handling.

### Long transactions and MVCC

In MVCC systems, transactions holding old snapshots for a long time prevent old versions from being cleaned up, increasing storage usage and vacuum/cleanup cost. Long transactions can also hold locks and block other operations. Monitoring transaction age, lock waits, and version bloat is an essential part of operations.

## 10. Transactions in distributed systems

Traditional ACID transactions are typically scoped to a single database or transaction manager. When a business process spans multiple independent services and databases, you cannot assume a local `BEGIN`/`COMMIT` will make all systems commit or roll back together.

### Two-Phase Commit (2PC)

Two-Phase Commit is a protocol coordinating multiple resource managers:

1. **Prepare phase:** the coordinator asks participants to prepare to commit and durably record sufficient state.
2. **Commit phase:** if all participants report ready, the coordinator orders commit; if any participant refuses, the coordinator orders abort.

2PC can provide atomic commit across supporting participants, but requires a coordinator and durable logs. Under certain network failures or coordinator crashes, participants may have to block waiting for a decision, holding resources and reducing availability. 2PC is not the default choice for every microservice architecture.

### Saga

A Saga breaks a long-lived process into local transactions. Each step commits independently; if a later step fails, the system executes defined compensating actions for preceding steps.

Example:

1. Reserve inventory.
2. Charge payment.
3. Create shipping order.
4. If creating the shipping order fails, refund payment and release inventory per business rules.

Sagas do not provide instant atomic rollback like single-database transactions. While the workflow runs, services may observe intermediate states. Compensating actions can also fail and require retries or reconciliation.

### Outbox and inbox

A transactional outbox writes business changes and outgoing messages in the same local transaction. A dispatcher sends messages after commit; on duplicate deliveries, consumers use an inbox/deduplication mechanism to avoid applying the same event multiple times.

Outbox/inbox patterns close failure windows between a database and message broker, but do not automatically turn external side effects into a global ACID transaction.

## 11. Crash recovery

When a database process terminates unexpectedly, the buffer pool may contain modified pages not yet written to disk. Upon restart, the DBMS must determine which transactions committed and which remained incomplete.

In WAL-based systems, recovery typically:

- Reads the most recent checkpoint and subsequent log records.
- Identifies committed transactions.
- Redoes necessary changes of committed transactions whose data pages were not yet written.
- Undoes or discards changes of uncommitted transactions per DBMS mechanisms.
- Completes recovery before allowing normal workload per policy.

### Checkpoints

A checkpoint records a recovery point so the DBMS does not have to scan the entire log from system creation. A checkpoint does not mean every preceding transaction has been written to every data page; it is a milestone recovery uses together with WAL rules and log records.

### Distinguishing crash recovery from backups

Crash recovery restores consistent state after a process or server stops. Backups and point-in-time recovery handle scenarios like accidental deletes, committed bad writes, widespread corruption, or restoring to an earlier point in time. Production systems require both.

## 12. Common misconceptions

- **Assuming every SQL statement is a transaction:** this is only true under autocommit or single-statement configuration; many statements can belong to an explicit transaction.
- **Assuming atomicity protects all side effects:** emails or external APIs do not automatically roll back with the database.
- **Assuming consistency means identical data on all replicas:** ACID consistency concerns transaction invariants, not directly replication.
- **Assuming constraints replace transactions:** constraints enforce specific rules; transactions group multiple changes into one unit.
- **Assuming Repeatable Read behaves identically across all DBMSs:** snapshot and phantom semantics differ across implementations.
- **Assuming MVCC eliminates all locks:** updates, constraints, DDL, and other operations may still require locks.
- **Assuming Serializable never aborts:** the DBMS can abort transactions to preserve serializability.
- **Assuming a successful commit means synchronous replication:** durability and replication are related but distinct configurations.
- **Assuming WAL must write all data pages before returning commit:** WAL allows persisting log records durably first while writing data pages later.
- **Assuming backups replace WAL or crash recovery:** backups address recovery at a different scope.
- **Assuming distributed transactions behave like single-DB transactions:** 2PC and sagas have distinct properties, limits, and recovery behaviors.

## 13. Process for designing and testing a transaction

When designing a business operation with multiple data operations, follow these steps:

1. **Identify invariants:** what must hold true before and after the transaction?
2. **Define boundaries:** which operations must succeed together?
3. **Add constraints:** use primary keys, unique, foreign keys, check, and not null for rules enforceable in the DB.
4. **Choose isolation:** identify how concurrent transactions could violate invariants.
5. **Handle conflicts:** use appropriate locks, conditional updates, version checks, or serializable isolation.
6. **Define commit semantics:** the application reports success only after commit is confirmed.
7. **Handle errors:** roll back on failure; retry the entire transaction for retryable deadlock/serialization errors.
8. **Verify durability:** understand WAL, synchronous commit, replication, and storage configuration.
9. **Test failures:** kill processes mid-step, induce concurrent conflicts, and inspect state after recovery.
10. **Monitor operations:** track long transactions, lock waits, deadlocks, rollbacks, log flushes, and commit errors.

Important tests include:

- Intentionally fail the second step of a transfer; verify the first step is not persisted.
- Run two concurrent withdrawals; verify balance and transfer history remain consistent.
- Induce a controlled deadlock; verify the DBMS picks a victim and the application retries properly.
- Kill the database mid-write; restart and verify committed vs. uncommitted transactions.
- Read from a replica after commit; verify behavior matches the system's consistency model.

## 14. Self-check questions

1. Why must a money transfer run in a single transaction instead of two independent statements?
2. How does atomicity differ from consistency?
3. Which constraint is appropriate to guarantee a non-negative balance?
4. Why can checking a balance in the application before updating create a race condition?
5. How do dirty reads and non-repeatable reads differ?
6. In what execution schedule does a lost update occur?
7. How can write skew violate an invariant even when two transactions write to different rows?
8. What does Serializable guarantee, and why can transactions still abort?
9. How does MVCC reduce blocking between readers and writers? Why does MVCC not automatically guarantee serializability?
10. What wait cycle forms a deadlock? How can you reduce the risk?
11. Why must WAL be persisted durably before data pages are written in the required order?
12. What role do checkpoints play in crash recovery?
13. Why do synchronous and asynchronous commit differ in durability?
14. How do backups differ from crash recovery in purpose?
15. How do 2PC and sagas differ regarding atomic commit and intermediate states?

If you can identify invariants, choose transaction boundaries, explain the four ACID properties, and predict what happens under conflicts or crashes, you have mastered the foundation for designing safe data operations.

## Conclusion

Transactions group related data operations into a unit that can commit or roll back. Atomicity prevents partially updated states; consistency preserves invariants and constraints; isolation controls interference between concurrent transactions; durability protects committed results against failures within the configured scope.

These guarantees are implemented via transaction managers, constraints, locks or MVCC, write-ahead logs, and recovery procedures. Applications must choose isolation levels based on invariants, keep transactions short, handle deadlocks/serialization failures by retrying the entire transaction, and understand commit/replication settings. When workflows span multiple services, 2PC, sagas, and outboxes each have distinct characteristics; you cannot assume a local transaction automatically spans the entire system.
