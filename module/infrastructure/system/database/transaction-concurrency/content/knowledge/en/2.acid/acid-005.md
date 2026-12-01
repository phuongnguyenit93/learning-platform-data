# How ACID Relates to Constraints, Logs, and Recovery Mechanisms

A database transaction can update multiple rows and multiple tables, and must handle both concurrent users and the risk of a process stopping mid-flight. To understand why a system can still guarantee a correct outcome, we need to connect the four **ACID** properties to three concrete groups of mechanisms:

- **Data constraints** define and enforce part of the permitted stored states.
- **Transaction logs (write-ahead logs)** store the information needed to recover changes when on-disk data does not yet fully reflect a transaction.
- **Recovery mechanisms** use durable information and transaction state to reconstruct data after a failure, preserving what was committed and eliminating the effects of uncommitted work.

ACID is a **set of desired properties**; constraints, locks, MVCC, logs, and recovery algorithms are the **mechanisms that help achieve** those properties. No single mechanism should be equated with all of ACID.

## 1. Reviewing ACID from an Implementation Perspective

| Property | Transaction-Level Guarantee | Directly Related Mechanisms | Common Misconception |
| --- | --- | --- | --- |
| **Atomicity** | A transaction is applied as a single unit: all valid changes commit together, or none take effect as a completed transaction. | Transaction state management, rollback, undo information, or MVCC combined with recovery. | Every SQL statement succeeding does not mean the whole workflow committed. |
| **Consistency** | A valid transaction moves the database from a state satisfying protected rules to a state that still satisfies them. | `NOT NULL`, `CHECK`, `UNIQUE`, `FOREIGN KEY`, business logic, transaction design. | The database does not inherently know business rules that have not been expressed. |
| **Isolation** | Concurrent transactions must not interact in ways that violate the chosen isolation level. | Locks, MVCC, version control, conflict detection, isolation levels. | Simply writing `BEGIN`/`COMMIT` does not prevent every race condition. |
| **Durability** | Once the database confirms a commit under the configured durability policy, the outcome must survive the failure types covered by that policy. | Durable logging, flush/sync mechanisms, redo, checkpoints, crash recovery. | Data does not need to be flushed to all physical table pages before the application receives commit success. |

The four properties are related but do not substitute for one another. For example, two transactions updating two different rows based on an earlier read can cause **write skew**: both are durably logged and recovered, yet the outcome violates a business invariant. That is an isolation and invariant-protection issue; WAL alone cannot solve it.

### Understanding Consistency Properly

Let `I(S)` be the predicate "state `S` satisfies the required invariants." The meaning of a valid transaction can be described as:

~~~text
I(S_before) = true
transaction T transforms S_before into S_after
I(S_after_commit) = true
~~~

This condition only has meaning once you have defined **which invariants must hold** and **how to enforce them**. A database can enforce foreign keys and unique keys, yet it will not inherently know "every shift must always have at least one doctor on duty" if the application has not designed a mechanism to protect that rule.

*Consistency* in ACID also differs from *replica consistency* in distributed systems. A primary can maintain valid data in every transaction while an asynchronous replica lags by a few seconds; the two consistency concepts address two different kinds of guarantees.

## 2. Tracing a Transaction from SQL to Commit

For a relational database using write-ahead logging (WAL), the processing flow can be summarized as follows:

~~~mermaid
flowchart TD
    A["Application sends BEGIN and SQL statements"] --> B["DB checks syntax, permissions, and relevant constraints"]
    B --> C["Reads/writes under locking or MVCC"]
    C --> D["Writes change info into log buffer"]
    D --> E{"Can the transaction commit?"}
    E -- "No" --> R["ROLLBACK / transaction has no effect"]
    E -- "Yes" --> F["Writes commit status to the log"]
    F --> G["Ensures commit log is durable per configuration"]
    G --> H["Reports COMMIT success"]
    H --> I["Data pages are written to storage on a separate schedule"]
    I --> K["Checkpoints and log management"]
~~~

The diagram shows **functional relationships**, not a fixed CPU order across all DBMSs. A database may check constraints per statement or at commit; generate log records while modifying pages; or write data pages to disk before or after commit if its recovery protocol allows. The mandatory safety ordering is that log information needed to recover a change must be made durable **before the data page containing the corresponding change is durably written**. In standard safe WAL configurations, the commit record must also be made durable before reporting commit success.

Note two distinct layers:

1. **Logical committed state:** the transaction is recognized as complete; other transactions will observe the outcome according to isolation rules.
2. **Physical state of data pages:** changes may still reside in the buffer pool and not yet appear in table files. WAL is sufficient for the system to recover after a crash.

Therefore, a transaction does not need to wait for all related data pages to be written to table files to satisfy durability. This is one reason WAL enables databases to handle many commits efficiently.

## 3. How Do Data Constraints Support Consistency?

Constraints are rules checked by the database on the write path. They serve as an essential line of defense because they remain effective even when data is modified via an API, batch job, admin tool, or another application.

| Constraint | Typical Rule | Protection Scope |
| --- | --- | --- |
| `NOT NULL` | A required attribute must have a value | One column per row |
| `CHECK` | `balance_cents >= 0`, `quantity >= 0` | Valid row-level expression; exact capabilities vary by DBMS |
| `PRIMARY KEY` / `UNIQUE` | No two accounts share an ID; a request key cannot be issued twice | Uniqueness on a key or composite key |
| `FOREIGN KEY` | An order must reference an existing customer | Relationship between parent and child tables |
| DBMS-specific constraints | Such as PostgreSQL exclusion constraints or partial unique indexes | Advanced rules expressible with corresponding structures |

PostgreSQL schema example for an internal payment system:

~~~sql
CREATE TABLE accounts (
    id BIGINT PRIMARY KEY,
    balance_cents BIGINT NOT NULL
        CHECK (balance_cents >= 0)
);

CREATE TABLE transfers (
    request_id UUID PRIMARY KEY,
    source_id BIGINT NOT NULL REFERENCES accounts(id),
    target_id BIGINT NOT NULL REFERENCES accounts(id),
    amount_cents BIGINT NOT NULL CHECK (amount_cents > 0),
    CHECK (source_id <> target_id)
);
~~~

These constraints block different failure cases:

- Negative balances are rejected by `CHECK` when data fails the condition.
- A transfer with zero or negative amount cannot be written to `transfers`.
- Transferring to a nonexistent account violates `FOREIGN KEY`.
- Two writes with the same `request_id` contend on the `PRIMARY KEY` constraint; the database will not accept two committed rows with the same key.

However, this schema **does not by itself prove** that the amount debited from the source account equals the amount credited to the target account. That is an invariant spanning multiple changes. It must be ensured via the transactional write path, appropriate ledger design, or stronger enforcement if multiple update paths exist.

### One Business Request, Multiple Layers of Defense

Suppose a customer transfers 7,000 minor currency units from account 101 to 202. An application-driven transaction might look like:

~~~sql
BEGIN;

UPDATE accounts
SET balance_cents = balance_cents - 7000
WHERE id = 101
  AND balance_cents >= 7000
RETURNING id;

-- If not exactly one row is returned:
-- ROLLBACK; report insufficient funds or nonexistent account.

UPDATE accounts
SET balance_cents = balance_cents + 7000
WHERE id = 202
RETURNING id;

-- If not exactly one row is returned:
-- ROLLBACK; target account does not exist.

INSERT INTO transfers (
    request_id, source_id, target_id, amount_cents
) VALUES (
    :request_id, 101, 202, 7000
);

COMMIT;
~~~

This is an **illustration of an application-controlled flow**, not a script run straight through while ignoring the commented branches. The application must verify affected row counts, check for SQL errors, and issue `COMMIT` only when all required operations succeed.

Each part plays a distinct role:

- **Atomicity:** if the credit step fails, the transaction rolls back the earlier debit step; it never leaves an isolated debit committed.
- **Consistency:** constraints guard balances and transfer record fields. The application must also uphold the rule that debited amount equals credited amount.
- **Isolation:** two transactions debiting account 101 concurrently must be coordinated. PostgreSQL's `UPDATE ... WHERE balance_cents >= 7000` acquires a row lock and evaluates the condition inside the write operation; a competing transaction waits and re-evaluates the condition when needed, rather than relying on a stale `SELECT`.
- **Durability:** once commit is durably confirmed, logs and recovery can restore the changes even if table pages have not yet been flushed.

In bidirectional transfers across many accounts, transactions may acquire locks in opposite orders and cause deadlocks. A protocol that locks accounts in a consistent ID order, combined with rollback/retry handling, reduces this risk. Use integers in minor currency units or appropriate decimal types and handle arithmetic bounds.

`request_id` also identifies the request when a client retries after a lost response. If the key already exists, the system should read the recorded result and compare request payloads; reusing a key with different parameters must be treated as a conflict, not interpreted as a new transfer.

### Immediate vs. Deferred Constraints

Not every intermediate violation forces a transaction to fail immediately at each statement. Some DBMSs support **deferrable constraints**, allowing a transaction to create a temporarily invalid intermediate state that must be resolved before commit.

PostgreSQL example:

~~~sql
CREATE TABLE parents (
    id BIGINT PRIMARY KEY
);

CREATE TABLE children (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT REFERENCES parents(id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;

INSERT INTO children (id, parent_id)
VALUES (1, 42);

-- parent_id = 42 does not exist yet, but the FK is deferred until commit.
INSERT INTO parents (id) VALUES (42);

COMMIT;
~~~

The two individual statements would not form an always-valid sequence under immediate FK checking, yet the **end-of-transaction state** satisfies the foreign key. If the parent row is missing at commit time, the FK check fails the transaction.

Note the scope of support: in PostgreSQL, `FOREIGN KEY` and certain constraints like `UNIQUE` can be declared deferrable under supported conditions, whereas `NOT NULL` and `CHECK` cannot be deferred in this way. Behavior in other DBMSs may differ.

## 4. When Constraints Cannot Express the Entire Rule

Consider the rule: **Each shift must have at least one doctor on call**. Table `shift_doctors(shift_id, doctor_id, on_call)` has two doctors A and B both on call.

~~~text
Initial state:
Shift 7: A = on_call, B = on_call   => on-call doctor count = 2

Transaction T1: sees COUNT = 2, takes A off call
Transaction T2: sees COUNT = 2, takes B off call

Both commit:
Shift 7: A = off, B = off           => on-call doctor count = 0
~~~

In PostgreSQL `REPEATABLE READ` (based on snapshot isolation), T1 and T2 can read the same snapshot and then update two different rows. There is no direct write-write conflict on the same row, so *write skew* can occur. Each row still satisfies its data types and local `CHECK` constraints, yet the aggregate invariant is broken.

The solution does not lie in enabling stronger WAL. You must protect decision-making across transactions:

- **Shared lock per shift:** every write path modifying the schedule must lock an existing `shifts(id)` row before counting and modifying. Used properly under `READ COMMITTED`, the second transaction waits for the first and re-reads the doctor count.
- **`SERIALIZABLE`:** the DBMS's conflict management detects non-serializable execution schedules and may abort one transaction. The application must retry the **entire** transaction with a bounded policy.
- **Data model redesign:** move decision state into a row that can be conditionally updated or into a structure the database can enforce.

Key point: **ACID Consistency depends simultaneously on the expressed invariants and an Isolation level strong enough to preserve them under contention**. Having the database check constraints before commit does not mean it knows every multi-row business rule.

## 5. What Does the Transaction Log Actually Store?

A log in the ACID context is usually the DBMS's **recovery log**, not simply an application log line like "user transferred money." Representations differ across DBMSs, but typically required information groups include:

- **Change identity/position:** transaction ID, log position (such as LSN), related page or object metadata.
- **Recovery information:** physical change description, redoable records, or undo information, depending on architecture.
- **Transaction status:** commit/abort markers and metadata enabling restoration of a consistent state.
- **Checkpoint information:** identifies positions and state useful for shortening restart recovery.

A simple conceptual model:

~~~text
LSN 100: T42 begins
LSN 110: T42 modifies account 101
LSN 120: T42 modifies account 202
LSN 130: T42 inserts transfer record
LSN 140: T42 commits
        (corresponding log is now durable)
...
Related data pages are written to table files later.
~~~

This list is **not the actual WAL format** of PostgreSQL, MySQL, or SQL Server; it merely illustrates the events recovery must distinguish. Real WAL records may operate at the page level, data-structure level, or internal change stream level.

### The Write-Ahead Principle

Suppose the buffer pool holds a modified data page while the table file on disk is still old. If the database wants to flush the modified page, it must ensure the log information needed to recover that change is already durable first. This is the **write-ahead** principle: **the log goes ahead of the data page**.

In a typical WAL implementation with durable commits:

1. The transaction produces changes in memory along with corresponding log records.
2. On commit, the system marks the transaction complete per its protocol and ensures the required log portion, including commit info, is durably written.
3. The database can confirm commit without having flushed all table pages.
4. When the process or server restarts after a crash, recovery reads the log to handle pages missing updates.

Sequential log writes are generally much more efficient than synchronous writes to many scattered pages in data files. A DBMS can also perform **group commit**: batching log syncs across multiple transactions to reduce I/O cost while preserving the durability guarantee of each confirmed commit.

### WAL Is Neither an Audit Log Nor a Replication Log

| Log Type | Primary Purpose | Important Notes |
| --- | --- | --- |
| Recovery/WAL/redo log | Recover database state after a crash; serves durability and internal mechanics | Format and lifecycle managed by the DBMS; not a human-readable business document. |
| Undo log / undo information | Roll back or supply older versions depending on DBMS architecture | Not every DBMS has a separate undo file or uses the same mechanism. |
| Audit log | Record who performed which action and when, for auditing | Requires separate policies, access controls, retention, and reliability design. |
| Application log | Diagnose application flows, errors, processing latency | A "succeeded" log line does not prove data was durably committed. |
| Change stream / CDC | Deliver recorded changes to other systems | May leverage internal log data, but has its own contract and consumption mechanics. |
| Replication log / stream | Transmit or replay changes to replicas | Relationship to WAL varies by DBMS; sync/async modes determine the guarantee boundary. |

Never delete, edit, or read recovery log files directly as ordinary application data. Retaining too little log can break recovery/PITR; retaining logs indefinitely risks filling the disk. Log management is an operational responsibility with dedicated configuration and tooling.

## 6. What Does Recovery Do After a Crash?

A database can stop due to power loss, a process crash, server reboot, or hardware failure. On restart, the DBMS must answer two questions: **which transactions were validly committed** and **which physical states must be completed or discarded so data matches those outcomes**?

Conceptually, there are two kinds of work:

- **Redo:** reapply changes that durable state indicates should exist, but stored data pages do not yet fully reflect.
- **Undo / discarding uncommitted effects:** prevent changes from incomplete transactions from becoming committed state; achieved via undo records, page restoration, marking transactions invalid, or version visibility rules.

Many descriptions of ARIES-family recovery algorithms present **analysis → redo → undo** phases. This is an important model for understanding WAL/undo-redo recovery, **not** an exact description of every DBMS's algorithm.

Examples of architectural differences:

- **MySQL's InnoDB** uses a redo log and an undo log; undo also supports consistent read versions for MVCC.
- **PostgreSQL** uses WAL and transaction status alongside MVCC; data from uncommitted transactions never becomes a valid version visible to other transactions. PostgreSQL does not maintain a traditional InnoDB-style undo log for every row update. Recovery uses WAL to restore necessary pages/state and commit status to determine visibility.

What the application observes is the ACID contract, whereas how old versions are stored, how pages are recovered, and how commits are marked are engine-specific details.

### What Do Checkpoints Help With, and What Don't They?

A **checkpoint** is a milestone at which the DBMS has synced enough relevant state to know where recovery needs to start or to bound recovery work. Checkpoints reduce the amount of log that must be scanned or redone upon restart, while coordinating page flushing and log reuse/recycling according to retention policies.

A checkpoint is **not** a `COMMIT` for all transactions, and it does not mean only transactions before the checkpoint are durable. A transaction that commits after a checkpoint is still recovered via logs synced under the protocol.

### Four Crash Timing Scenarios

| Crash Timing | What Has Definitely Happened | Outcome to Understand |
| --- | --- | --- |
| Before transaction commits | Transaction is in-flight or already rolled back | Uncommitted changes are not recognized as completed outcomes; recovery discards their effects. |
| Durably committed, but client has not received response | Database reached the commit point; response packet may be lost | Transaction may have committed; client must query status via an idempotency key rather than blindly retrying as a new transaction. |
| Client received "commit succeeded," yet some table pages are still in buffer | Log holds sufficient recovery info per enabled durability policy | After a crash, recovery brings pages/state to the committed outcome. |
| Data already fully checkpointed/flushed | Pages already reflect state at that milestone | Recovery may have less work, yet still must process changes after that milestone. |

This table assumes storage and database configuration honor durability commitments. If durable sync mechanisms are intentionally disabled or hardware lies about write completion, the system cannot guarantee the outcomes above.

## 7. Constraints, WAL, and Recovery Working Together When Errors Occur

Revisit the 7,000-unit transfer between two accounts. Suppose after the first `UPDATE`, before crediting the destination account, the database process abruptly terminates.

For **Atomicity**, because the transaction did not commit, subsequent application runs must never observe a completed transfer consisting solely of the debit. The system recovers or discards the effect of the uncommitted change depending on engine mechanics.

For **Consistency**, when the transaction is only allowed to commit after both updates succeed, final data cannot enter a state where only one side was debited. `CHECK (balance_cents >= 0)` also independently guards against negative balances. However, if the application **intentionally commits after only debiting**, recovery will faithfully restore that flawed transaction; it cannot infer that the business logic missed the credit statement.

For **Isolation**, while the transfer transaction is in progress, locking/MVCC prevents other transactions from misprocessing intermediate results according to the designed isolation level and write paths. Another task debiting the same account must resolve contention through DB mechanics.

For **Durability**, if both updates, the transfer record, and the commit were durably confirmed by the DBMS before the crash, recovery has enough information to retain the committed result. Unflushed table pages do not lose that valid transaction.

This coordination can be summarized as:

~~~text
                      BUSINESS INVARIANTS
                               |
                 DB constraints + transaction logic
                               |
                  Isolation guards concurrency
                               |
            Atomicity decides commit/rollback together
                               |
             WAL records durable recovery information
                               |
             Recovery preserves commit effectiveness
                               |
           Durability across failures within contract
~~~

Recovery mechanisms **preserve the system's transaction decisions**. They are not a business validator replacing constraints, concurrency protocols, or application logic.

## 8. Does Transaction Commit Require Everything to Be on Disk?

No. Databases commonly use a **buffer pool / page cache** to avoid synchronous disk writes on every row modification. We can distinguish these milestones:

1. **Statement executed:** changes are applied in transaction state and related memory structures.
2. **Transaction logically committed:** the engine accepted completion conditions and recorded commit status.
3. **Commit log durable:** enough evidence exists to recover committed results; this is the key durability milestone in standard WAL configurations.
4. **Data pages flushed:** primary table files reflect the corresponding changes. This step can happen later.

When configuration allows **asynchronous commit**, confirmation may arrive before the commit record is durably synced. For example, PostgreSQL offers `synchronous_commit = off`: transactions are still managed consistently while the database is running, yet a crash close to commit time can lose transactions just reported as successful. Therefore, durability across all configurations should never be described with a single absolute promise.

A useful distinction:

- **Commit latency**: how long the application waits to receive commit confirmation.
- **Data-page flush latency**: when specific data pages reach table files.
- **Recovery time**: when a crash occurs, how long the database takes using checkpoints/logs to bring the system back to serviceable state.

All three values relate to I/O activity, yet they are not the same measurement.

## 9. Isolation and Logging Solve Two Different Problems

A common mistake is assuming that **having WAL makes all concurrent transactions safe**. WAL primarily supports durable state and recovery. It does not by itself choose valid ordering for business decisions.

Consider `inventory(sku, stock)` with 5 units in stock. Two orders each want to buy 4 units:

~~~sql
-- Conditional update approach in PostgreSQL:
BEGIN;

UPDATE inventory
SET stock = stock - 4
WHERE sku = 'SKU-1'
  AND stock >= 4
RETURNING stock;

-- Create the order and COMMIT only if UPDATE returns one row.
-- If no row is returned, ROLLBACK or exit without creating an order.

COMMIT;
~~~

The conditional `UPDATE` resolves **contention on the same row**. A `CHECK (stock >= 0)` constraint adds another line of defense. Meanwhile, WAL enables the database to recover a committed stock deduction even if a crash occurs before all data pages are flushed.

If an order reserves multiple SKUs in one transaction, you must simultaneously handle update atomicity and proper locking. If a rule spans multiple rows—such as "total credit limit across a group of customers"—you need an additional aggregate-invariant strategy, such as a shared lock point or serializable isolation.

| Question | Mechanism That Usually Answers It |
| --- | --- |
| Can stock quantity become negative? | `CHECK` or schema rules and conditional updates |
| Can two concurrent buyers exceed available stock? | Row locks, conditional updates, OCC, or an appropriate isolation level |
| Can stock be reserved without successfully creating the order? | Atomicity within the same transaction |
| If the server crashes after commit, do the order and stock update remain? | Durability via durable logging and recovery |
| What if sending an event to the broker fails? | Outbox, retries, and deduplication; a local DB transaction does not cover the broker |

## 10. Operational Limits of Recovery You Need to Know

### Durability Does Not Equal Every Form of Data Safety

Durability across **process crashes or restarts** differs from protecting data against physical disk failure, firmware bugs, accidental deletion, ransomware, buggy application commits, or losing an entire cluster. Separate the safeguards:

- **WAL/redo:** enables crash recovery and reconstructs committed changes within intact storage.
- **Backups and restore testing:** protect against total loss, accidental deletion, major corruption, or needing to revert to an earlier point.
- **Point-in-time recovery (PITR):** combines base backups with an appropriate WAL/archive sequence to restore to a point in time within retained history.
- **Replication:** improves availability and node replacement; post-failover guarantees depend on sync mode, lag, and role-transition procedures.

With **asynchronous replication**, a primary can report commit success before a replica receives the changes. If the primary is permanently lost and failover promotes a lagging replica, some recent commits may not exist on the new primary. This does not contradict the primary's local ACID rules; it indicates that durability guarantees **across failover** require separate mechanisms and configuration.

### Logs Have Lifecycles and Costs

WAL must be generated, flushed, retained, archived, or recycled per policy. If the log disk fills up, a replication slot retains WAL for too long, or checkpoints fall behind, the database may degrade in performance, reject writes, or halt service. If archived logs are lost, a PITR plan may fail to reach the desired recovery target.

Useful operational metrics include commit latency, WAL sync time, checkpoint frequency, WAL volume, replication lag, recovery duration, transaction abort/retry rates, and deadlock counts. Exact metric names and counters must be checked for the specific DBMS in use.

### Applications Must Be Ready for "Unknown Whether Commit Succeeded" Errors

A network connection can drop at the exact moment the database commits. The client receives a timeout error, yet **cannot infer** the transaction rolled back. For operations like money transfers, order creation, inventory deductions, or resource allocation, you must:

1. Assign a stable request/idempotency key before executing.
2. Store the outcome or processing trace under that key within the appropriate transaction scope.
3. On retry, look up the key to determine whether the previous request was already applied.
4. Re-execute only when the protocol confirms it is safe; every retry path must preserve invariants.

This is where durability and API design meet: the DB may have committed properly, yet the application still needs a way to discover the outcome when the response is lost.

## 11. When Transactions Involve Message Brokers or Other Services

For example, a transaction creates an order in the database, and then the application publishes an `OrderCreated` event to a broker. There are two classic failure schedules:

- **Commit first, publish later:** the database has the order, but the process crashes before publishing the event.
- **Publish first, commit later:** the broker received the order event, but the database transaction rolls back.

A local database transaction does not automatically turn database writes and message publishing into a single joint ACID operation. A common solution is the **transactional outbox**:

~~~sql
BEGIN;

INSERT INTO orders (id, status)
VALUES (:order_id, 'CREATED');

INSERT INTO outbox_events (
    event_id, aggregate_id, event_type, payload
) VALUES (
    :event_id, :order_id, 'OrderCreated', :payload
);

COMMIT;
~~~

Because both the order record and the outbox record sit in the same database transaction, ACID protects the relationship **"if the order commits, the intent to publish the event also commits."** An independent publisher reads outbox records and attempts delivery to the broker, retrying on failure. Consumers must handle duplicates, typically via `event_id` and a processed-events tracking table.

This way, WAL/recovery continues to preserve both the order and outbox records across crashes. Message delivery, retries, and deduplication are **application/distributed-system protocols**, not properties automatically produced by WAL.

Some architectures use distributed transactions or two-phase commit, yet that requires support from participating components, carries coordination overhead, and needs dedicated failure handling. Never assume a framework annotation like `@Transactional` automatically extends an ACID transaction across all external APIs, brokers, and payment gateways.

## 12. Mapping Failures to the Properties That Protect Against Them

| Situation | Direct Risk | Layer That Must Handle It |
| --- | --- | --- |
| Source account update succeeds, destination account update fails | One-sided transfer | Atomicity: roll back the entire transaction |
| Two requests use the same booking code | Duplicate records | Consistency: `UNIQUE` or business key |
| Two concurrent transactions both read stock available before ordering | Overselling inventory | Isolation and appropriate conditional updates/constraints |
| Two doctors on different rows both request time off | *Write skew* and broken aggregate invariant | Strong enough isolation and multi-row rule protection strategy |
| Process crashes after commit while table pages are still in memory | Risk of losing changes without durable logging | WAL and recovery for Durability |
| Database commits but HTTP response is lost | Client does not know the outcome | Idempotency and state lookup |
| Primary dies before async replica receives WAL | Loss of latest commits on failover | Replication policy and RPO/RTO targets |
| A user accidentally deletes data and commits | Business-wrong yet transactionally valid change | Authorization, backups/PITR, auditing, business recovery procedures |

In these scenarios, **crash recovery cannot fix a business-flawed transaction that already committed**. If the application validates and commits an incorrect transfer, WAL will faithfully preserve and recover that exact wrong result. Avoiding such errors requires designing constraints, update conditions, permissions, transaction boundaries, and isolation up front.

## 13. How to Apply This When Designing a New Business Flow

You can move from business guarantees to database mechanisms in the following order.

**Step 1 — State the invariants.** For instance, "balance is non-negative," "one seat has at most one active holder," or "ledger entries for a transfer sum to zero." Distinguish rules that must hold at commit from temporary intermediate states permitted by business logic.

**Step 2 — Find the enforcement point closest to the data.** Use `NOT NULL`, `CHECK`, `UNIQUE`, and `FOREIGN KEY` whenever expressible. If a rule spans multiple rows, identify representative data, a shared lock row, update ordering, or an appropriate isolation level.

**Step 3 — Wrap decisions and co-dependent writes in one transaction.** For example, both decrementing inventory and creating the order. Check returned row counts; never partially commit when a mandatory step fails.

**Step 4 — Define behavior when two transactions compete.** Contention on orders, balances, seats, schedules, or quotas may require conditional updates, locking, optimistic concurrency control, or serializable isolation with retries. WAL does not replace this step.

**Step 5 — Verify actual durability policies.** Understand log flushing, asynchronous commit options, replication, backups, and acceptable data loss. Design recovery for both process crashes and storage node loss.

**Step 6 — Design retries and external work.** Use idempotency keys when commit outcomes can be ambiguous, use an outbox when publishing events, and prepare reconciliation steps for multi-system workflows.

In real-world design, always ask two questions: **"What prevents a transaction from committing an invalid state?"** and **"If the system stops right after reporting commit success, how is the data recovered?"** The first leads to constraints, isolation, and transaction boundaries; the second leads to WAL, durability, and recovery.

## Conclusion

The relationship between ACID and its underlying mechanisms is a chain of guarantees with clear responsibilities: **constraints together with business logic define valid state; isolation protects decisions under concurrency; atomicity combines changes into a single commit or rollback outcome; and durable logging with recovery preserves committed outcomes across crashes**. A system is truly reliable only when these layers align around the same business invariants, with durability configurations and failure scopes understood accurately.
