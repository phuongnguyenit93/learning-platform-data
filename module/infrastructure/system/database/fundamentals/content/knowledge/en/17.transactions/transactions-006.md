# Durability Once a Transaction Is Confirmed

A banking application transfers 500,000 VND from account A to account B. The server replies **"Transaction succeeded,"** and immediately afterward the database process crashes abruptly. When the system restarts, will the new balances still be there? If the user received confirmation yet the data vanishes after a crash, trust in the system collapses.

In ACID, **Durability** requires that changes from a transaction **that has successfully committed (`COMMIT`)** survive failures within the system's guaranteed fault model. This is a commitment to retain committed outcomes, typically implemented via **write-ahead logging (WAL)**, durable log writes, crash recovery, and appropriate storage configurations.

This lesson belongs to the **Transactions** chapter of the **DATABASE_FUNDAMENTALS** module. It connects transaction concepts, integrity constraints, concurrent access, DBMS operations, backups, and data recovery. Implementation examples use PostgreSQL; other DBMSs have their own logging, flushing, checkpointing, and synchronization settings.

## 1. Learning Objectives

After this lesson, learners can:

1. Accurately explain Durability in ACID and distinguish it from Atomicity, Consistency, and Isolation.
2. State the conditions under which a transaction is considered **committed and confirmed**.
3. Describe the roles of WAL, log flush, data pages, checkpoints, and crash recovery.
4. Distinguish committed data from data already written to main data files.
5. Understand the impact of PostgreSQL settings such as `fsync` and `synchronous_commit`.
6. Compare synchronous replication, asynchronous replication, backups, and point-in-time recovery (PITR).
7. Handle cases where the client loses connection right as it sends `COMMIT`, when the transaction outcome is uncertain to the application.
8. Establish procedures to verify durability in test and operational environments.

## 2. Durability in the ACID Property Set

A transaction is a logical unit of work consisting of one or more data read/write operations. ACID describes four properties that make transactions reliable:

| Property | Core Question | Meaning |
|---|---|---|
| **Atomicity** | Can it happen halfway? | The transaction completes in full or leaves no partial outcome appearing successful |
| **Consistency** | Is the new state valid? | A valid transaction moves the database from a constraint-satisfying state to another state that continues to satisfy constraints |
| **Isolation** | How do concurrent transactions affect each other? | Controls how transactions observe and interact with changes from other transactions |
| **Durability** | After reporting success, do results persist? | Committed changes are preserved across failures covered by the guarantee scope |

**Durability focuses on the period after COMMIT.** Atomicity handles completion or cancellation; Consistency handles state validity; Isolation handles concurrent interactions; Durability protects confirmed outcomes against loss when the system suffers failures covered by the recovery model.

### 2.1. Money Transfer Example

Suppose:

- Account A has 2,000,000 VND.
- Account B has 1,000,000 VND.
- Transfer 500,000 VND from A to B.

Desired state after the transaction:

| Account | Before | After |
|---|---:|---:|
| A | 2,000,000 | 1,500,000 |
| B | 1,000,000 | 1,500,000 |
| **Total** | **3,000,000** | **3,000,000** |

If the system already confirmed the transaction succeeded, then when the DBMS recovers after a power outage within the protected scope, both new balances must be restored consistently. The result must never become "A was debited while B was not credited."

### 2.2. "Command Sent" Does Not Mean "Committed"

Distinguish these states:

1. Application begins a transaction.
2. Application sends data-modification statements.
3. DBMS executes the statements inside the transaction.
4. Application sends `COMMIT`.
5. DBMS completes the commit under its active durability settings and sends confirmation.
6. Application receives the success confirmation.

Just because an `UPDATE` returns an affected row count **does not mean** the transaction has committed. If `ROLLBACK` happens later, or the connection closes before commit finishes, the change may never become a confirmed transaction outcome.

In operations, applications typically treat a successful response from `COMMIT` as the confirmation milestone. However, if the connection drops right during commit, the application may **not know for sure** whether the server committed or not. This scenario is analyzed separately in Section 10.

## 3. Within What Scope Is Durability Guaranteed?

Durability does not mean "data can never be lost under any circumstances." You must define the **failure model** and the assumptions jointly upheld by the DBMS, OS, hardware, and storage infrastructure.

| Failure | Mechanism Expected to Handle It | Limitations to Understand |
|---|---|---|
| DBMS process terminates abruptly | WAL and crash recovery | Required logs must have been written properly |
| Server reboots or loses power | Flushed WAL and reliable flush mechanism | Hardware must honor flush requests |
| Data page not yet written to main files | Replay changes from WAL | Required logs must remain intact and valid |
| Complete disk failure | RAID, backups, replication, or off-device restore | A single copy on the same device does not protect against that device failing |
| User accidentally deletes data and commits | Backups, PITR, historical copies | Durability preserves that committed deletion |
| App bug writes bad data and commits validly | Business validation, constraints, auditing, and recovery | Durability does not fix incorrect data automatically |
| Malware or attacker has rights to destroy backups too | Access separation, isolated/immutable copies, incident response | A backup accessible under the same privileges is also exposed |

Therefore, when saying "a durable transaction," clarify: **durable against what type of failure, under what configuration, on what type of storage**. Backups and disaster recovery extend protection; they do not replace durable commit settings for transactions.

## 4. WAL: The Foundation of Crash Recovery

Many DBMSs use a form of **transaction log** to record information needed to recover changes. In PostgreSQL, this mechanism is **Write-Ahead Logging (WAL)**.

Core principle of WAL:

> **Log records describing changes must be durably written before the corresponding data pages are allowed to be written to the main data files.**

Thanks to this, the DBMS does not need to force every modified data page out to the main table files immediately at commit time. It can write WAL first, confirm commit once required logs meet flush conditions, and write data pages later at appropriate times.

### 4.1. High-Level Write Flow

```mermaid
flowchart TD
    A["Application sends INSERT / UPDATE / DELETE"] --> B["DBMS modifies pages in buffer cache"]
    B --> C["Generate WAL record describing change"]
    C --> D["COMMIT: write commit record and flush WAL"]
    D --> E["DBMS sends commit confirmation"]
    E --> F["Data pages can be written to main files later"]
    F --> G["Checkpoints bound the scope of crash recovery"]
```

This diagram illustrates the high-level flow, not an exact internal sequence for every DBMS. In PostgreSQL, changes are applied in shared buffers; WAL records are created; the commit record is written; once synchronization conditions are satisfied, the DBMS can confirm the commit. Writing data pages can happen before or after commit depending on background activity, while the WAL rule ensures necessary log records are flushed before corresponding data pages are written.

### 4.2. Why Not Write Every Data Page Immediately?

A transaction can modify many data pages scattered across disk locations. Forcing writes to each main page at commit time would cause high latency and costly random I/O.

WAL enables:

- Writing logs more sequentially compared to scattered updates across many data pages.
- Confirming commits once the required log portion is flushed.
- Batching multiple log writes into one flush (*group commit*) when many transactions commit close together.
- Writing main data pages later via buffer management and checkpoints.

Hence, **"committed" does not mean "every data page is already sitting in its final place in the table file."** Durability is protected by the log and recovery mechanism.

### 4.3. Redo and Crash Recovery

When PostgreSQL starts after a crash, the DBMS reads checkpoint information and replays (*redoes*) required WAL records to bring data pages to a consistent state. Changes from committed transactions are recovered from the log; changes from uncommitted transactions do not become visible committed data. Cleaning up obsolete row versions can occur afterward.

Do not picture crash recovery simply as "re-running all SQL statements from scratch." WAL records DBMS-level information needed for recovery; PostgreSQL uses the log and transaction status to determine which changes to apply.

## 5. WAL Flush, fsync, and Confirmation Boundaries

### 5.1. Memory vs. Durable Storage

When an application updates a row, data can reside across multiple layers:

1. Application process memory.
2. DBMS buffer memory (shared buffers, WAL buffers).
3. Operating system page cache.
4. Storage controller or device write cache.
5. Non-volatile storage media.

Writing data to DBMS memory or invoking an OS write call **does not guarantee** the data sits safely on non-volatile media. Cache layers may still hold data in RAM and lose it on power loss.

**Flush** is the request to push required log data through cache layers down to durable state according to the OS and device contract. On POSIX systems, the mechanism typically involves `fsync` or an equivalent sync method; other platforms have corresponding APIs.

### 5.2. Role of fsync in PostgreSQL

In PostgreSQL, the `fsync` parameter controls whether the DBMS asks the OS to ensure updates are durably written to disk to survive crashes. When `fsync = on`, PostgreSQL uses appropriate synchronization calls to protect data integrity after a crash. This is the normal default configuration.

If `fsync` is turned off, PostgreSQL may confirm transactions whose required logs or data are not yet durably saved. When the OS or server crashes, there is a risk of losing transactions reported as succeeded or even corrupting data needed for recovery. **Never turn off `fsync` on systems requiring durability.**

Inspect active settings:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
```

Results depend on actual configuration, config files, startup parameters, and managed DBMS environments. Do not assume default settings remain untouched on every server.

### 5.3. WAL Flush Before Data Pages

Consider this scenario:

- A transaction updates balance A.
- The data page holding the new balance is still in shared buffers.
- The WAL record and commit record have been durably flushed.
- The server loses power before the data page is written to the main file.

Upon restart, PostgreSQL uses WAL to **redo** the needed changes. Thus, the confirmed transaction is recovered even though the main data page had not been written at commit time.

This is precisely why WAL protects Durability without forcing every data page to flush on every commit.

## 6. How Is a Checkpoint Different From COMMIT?

**COMMIT** is the successful completion of a transaction. A **checkpoint** is a recovery milestone created by the DBMS to ensure changes prior to a certain log position have been processed/written per system rules, thereby bounding how much WAL must be replayed during crash recovery.

| Concept | Role | Is It a Transaction Confirmation Milestone? |
|---|---|---|
| **COMMIT** | Ends a transaction and confirms outcomes per durability config | **Yes** |
| **WAL flush** | Makes required log records durable | Critical condition for confirming a durable commit in sync modes |
| **Data page write** | Writes main data pages from buffer memory to data files | Not necessarily finished at commit |
| **Checkpoint** | Creates a recovery milestone and manages WAL/data pages | Does not replace COMMIT |
| **Backup** | Creates a copy for restoring when data/devices are lost or corrupted | Not an application transaction commit |

Checkpoints that are too infrequent can increase recovery time and the volume of WAL needing replay; checkpoints that are too frequent can create I/O pressure. Checkpoint tuning is part of operations, yet **you never wait for a checkpoint before considering a transaction committed**.

### 6.1. Illustrative Timeline

```text
T0: UPDATE modifies page in memory
T1: WAL record is generated
T2: COMMIT record is written to WAL
T3: WAL is flushed per durability mode
T4: DBMS confirms COMMIT succeeded
T5: Data page is written to main file
T6: A later checkpoint marks recovery progress
```

In normal synchronous mode, confirmation at T4 is sent only after the required flush condition at T3 is satisfied. T5 can occur later. Background activity and group commit interleave exact timings across multiple transactions, while the WAL rule must always hold.

## 7. PostgreSQL: `synchronous_commit` and Wait Levels at COMMIT

PostgreSQL provides the `synchronous_commit` parameter to control when a transaction is confirmed relative to WAL flushing and, if synchronous replication is configured, relative to standby status.

### 7.1. Common Values

| Value | Main Wait Condition | Meaning for Durability |
|---|---|---|
| `on` | WAL durably flushed on primary; if synchronous standby exists, waits for configured sync flush level | Standard mode for confirming durable commits on primary and meeting chosen standby sync level |
| `local` | WAL flushed on primary, does not wait for standby acknowledgment | Locally durable; may not yet be received/flushed by standby if primary fails |
| `remote_write` | Waits for synchronous standby to write WAL to standby's OS | Higher protection than network send alone, though data may not yet be durably flushed on standby's storage device |
| `remote_apply` | Waits for synchronous standby to replay WAL so changes become visible there | Can increase latency; useful when standby must have already applied the transaction |
| `off` | Does not wait for WAL flush before returning commit confirmation | Recent transactions reported as succeeded can be lost on server crash; DBMS still recovers to an internally consistent state |

The semantics of `remote_write`, `remote_apply`, and waiting for standbys only apply when **synchronous replication** is appropriately configured, including designated standbys. Without a synchronous standby, remote modes do not automatically create synchronous replicas.

### 7.2. Checking and Changing at Session Level

```sql
SHOW synchronous_commit;

-- For a single session demonstration only:
SET synchronous_commit = on;

SHOW synchronous_commit;
```

`SET` above changes the setting only for the **current session**; values may be overridden by transaction, role, database, or system settings depending on precedence. In production deployments, verify effective configuration and change-management policies.

**Do not toggle durability settings solely for benchmarking without evaluating consequences.** `synchronous_commit = off` can lower commit latency yet creates a window where recently confirmed transactions are lost if the primary crashes. That is an RPO/durability trade-off, not a harmless optimization.

### 7.3. Why `synchronous_commit = off` Does Not Mean Data Vanishes Immediately

When `synchronous_commit = off`, PostgreSQL can return confirmation before the WAL record is flushed. WAL is still written and flushed shortly afterward; if no crash happens within that window, the transaction remains intact. If a crash occurs before required logs are flushed, some recently confirmed transactions may be lost after recovery.

PostgreSQL still preserves internal consistency after a crash; what is relaxed is **the guarantee of retaining all recently confirmed transactions**, not permitting the database to recover into an arbitrary corrupt structure.

### 7.4. `fsync` and `synchronous_commit` Do Not Replace Each Other

- `fsync` determines whether the DBMS requests durable OS-level syncing to storage.
- `synchronous_commit` determines how far a transaction waits before sending commit confirmation.

If `fsync = off`, merely setting `synchronous_commit = on` does not restore the durable flush guarantee disabled by `fsync`. Evaluate **all related settings together**, not a single parameter in isolation.

## 8. Durability and Data Replication

**Replication** maintains one or more copies of data across separate servers. It can improve availability and reduce data-loss risk when one server fails, though you must distinguish:

- **Synchronous replication:** primary waits for one or more standbys to satisfy the configured acknowledgment level before returning commit.
- **Asynchronous replication:** primary does not wait for standbys to flush/apply transactions; standbys may lag behind.

### 8.1. Replication Diagram

```mermaid
flowchart LR
    A["Application"] --> P["Primary DB"]
    P --> W["WAL stream"]
    W --> S1["Standby 1"]
    W --> S2["Standby 2"]
    P --> R{"Confirmation mode"}
    R -->|Synchronous| C["Wait for standby per config"]
    R -->|Asynchronous| D["Primary may return commit first"]
```

The diagram shows high-level data paths. How standbys are selected, quorums, and flush vs. apply status depend on specific configuration.

### 8.2. Comparing Sync and Async

| Criterion | Synchronous | Asynchronous |
|---|---|---|
| Confirmation timing | May wait for standby to satisfy condition | Primary can confirm before standby receives/flushes |
| Write latency | Usually higher due to network and standby wait | Usually lower |
| Data loss risk on failover | Can be significantly reduced if failing over to the confirmed standby with sufficient config | Can lose transactions committed on primary that did not reach standby yet |
| Availability if standby is slow/disconnected | Can block commits or be impacted per config | Primary usually continues accepting writes while healthy |
| Best suited for | Systems needing minimal RPO and able to accept latency | Systems prioritizing latency/throughput and accepting replication lag |

**Synchronous replication does not automatically protect against every data-loss scenario.** You must configure eligible confirming standbys properly, ensure failover picks a replica containing the required data, and verify standby storage honors flushes. A synchronous replica also receives and replicates accidental deletions or bad committed data.

### 8.3. Reading From Standby Can Have Lag

With asynchronous replication, a transaction committed on the primary may not appear immediately when the application reads from a standby. This is **replication lag**. Applications needing to read just-written data immediately may need to read from the primary, wait for the standby to catch up, or use synchronization suited to the requirement.

With `remote_apply`, the primary can wait for the standby to apply the log before confirming; in return, commit latency may increase. Not every application needs standbys to have replayed every transaction at commit time.

## 9. Backups, WAL Archiving, and PITR

Replication and backups address different risks:

- **Replication** maintains up-to-date copies for failover and read scaling.
- **Backups** create more independent recovery points when data is deleted, corrupted, or needs full system restoration.
- **WAL archiving** retains continuous logs needed to replay changes after a base backup.
- **Point-in-time recovery (PITR)** allows restoring to a specific timestamp or log position prior to a damaging operation.

### 9.1. Why a Replica Is Not a Backup

If an operator executes `DELETE FROM important_table;` and commits, that valid deletion is recorded in WAL and replicated to standbys. Both primary and standby then reflect the deletion. An online replica does not by itself provide a way to jump back before the operation.

Backups and WAL archives enable restoring data to a point before the mistake, depending on established capabilities and procedures.

### 9.2. Essential Components for PITR in PostgreSQL

At a high level, a PITR workflow requires:

1. A valid **base backup** of the cluster.
2. A continuous sequence of archived WAL segments from backup time up to the target recovery point.
3. Proper archive/restore configuration, access permissions, and sufficient storage.
4. A controlled recovery target environment along with a target timestamp or LSN.
5. Procedures to validate restored data and cut traffic back into service.

PITR does not work automatically just because replication is enabled. If any WAL segment in the middle is missing, recovery to the desired target may fail.

### 9.3. RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable data loss, usually measured in time or transaction volume.
- **RTO (Recovery Time Objective):** maximum desired time to restore service.

| Mechanism | Primary Impact |
|---|---|
| WAL flush at commit | Protects confirmed transactions against supported failures on the primary |
| Synchronous replication | Can reduce RPO when primary fails, trading off latency and standby dependency |
| Asynchronous replication | Can leave a data-loss window upon failover |
| Periodic backups | Provides restore points, though changes after backup may be lost without WAL archiving |
| Backup + WAL archive + PITR | Allows choosing a recovery point within available log coverage |

Recovery design should set RPO/RTO from business requirements, not merely from the technical capabilities of one feature.

## 10. Client Loses Connection Right During COMMIT

This is a challenging yet very common scenario in distributed applications:

1. Application sends `COMMIT` to the DBMS.
2. DBMS may have written WAL, finished committing, and sent the response.
3. Network connection breaks before the application receives the response.
4. Application only sees a timeout or connection error.

**The application cannot conclude the transaction definitely failed.** There are two possibilities:

- The DBMS has not committed; the transaction rolls back or remains unconfirmed.
- The DBMS committed, and the response was lost on the return path; the transaction persists.

This is an **unknown outcome from the client's viewpoint**, not necessarily a Durability violation by the DBMS. The server may have honored its commitment while the application missed the confirmation.

### 10.1. Why Blind Retries Can Create Duplicate Transactions

If the application resends a 500,000 VND debit thinking the first failed, when in fact the first committed, the account can be debited **twice**.

A common strategy is using an **idempotency key** or unique request ID generated by the application:

- Every transfer request carries a unique `request_id`.
- The DBMS enforces `UNIQUE(request_id)`.
- Recording the request and updating balances happen in the same transaction.
- On retry, the application looks up the result by `request_id` or handles the unique conflict so the business effect is not applied a second time.

### 10.2. Example Idempotent Request Table Design

This is a structural example, not a complete transfer service:

```sql
CREATE TABLE payment_requests (
    request_id UUID PRIMARY KEY,
    source_account BIGINT NOT NULL,
    destination_account BIGINT NOT NULL,
    amount NUMERIC(14,2) NOT NULL CHECK (amount > 0),
    status TEXT NOT NULL
        CHECK (status IN ('PENDING', 'COMPLETED', 'REJECTED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
```

The PK on `request_id` prevents two requests from being stored as two independent records with the same key. Still, the application must design the transaction flow, conflict handling, result storage, and state lookup to determine whether the request was already processed.

**Idempotency does not replace Durability.** It lets the application safely handle resends when the prior outcome is unclear; WAL/flush and recovery protect committed transactions.

## 11. PostgreSQL Example: Money Transfer Transaction

The following example creates two accounts in a learning schema and executes a transfer inside one transaction. Run only in a test database where schema creation is allowed; do not use on real financial systems.

### 11.1. Creating the Accounts Table

```sql
CREATE SCHEMA training_durability;

CREATE TABLE training_durability.accounts (
    account_id BIGINT PRIMARY KEY,
    owner_name TEXT NOT NULL,
    balance NUMERIC(14,2) NOT NULL
        CHECK (balance >= 0)
);

INSERT INTO training_durability.accounts
    (account_id, owner_name, balance)
VALUES
    (1, 'Account A', 2000000),
    (2, 'Account B', 1000000);
```

The `CHECK(balance >= 0)` constraint protects a domain rule. It contributes to Consistency; whether a commit survives crashes is a Durability question.

### 11.2. Transferring Money in One Transaction

```sql
CREATE OR REPLACE FUNCTION training_durability.transfer_funds(
    p_source BIGINT,
    p_destination BIGINT,
    p_amount NUMERIC
)
RETURNS VOID
LANGUAGE plpgsql
AS $function$
DECLARE
    v_source_balance NUMERIC(14,2);
BEGIN
    IF p_source = p_destination THEN
        RAISE EXCEPTION 'Source and destination accounts must differ';
    END IF;

    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'Transfer amount must be greater than 0';
    END IF;

    -- Lock both rows in account_id order to reduce deadlock risk
    -- when two transactions transfer in opposite directions.
    IF p_source < p_destination THEN
        SELECT balance INTO v_source_balance
        FROM training_durability.accounts
        WHERE account_id = p_source
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Source account not found';
        END IF;

        PERFORM 1
        FROM training_durability.accounts
        WHERE account_id = p_destination
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Destination account not found';
        END IF;
    ELSE
        PERFORM 1
        FROM training_durability.accounts
        WHERE account_id = p_destination
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Destination account not found';
        END IF;

        SELECT balance INTO v_source_balance
        FROM training_durability.accounts
        WHERE account_id = p_source
        FOR UPDATE;
        IF NOT FOUND THEN
            RAISE EXCEPTION 'Source account not found';
        END IF;
    END IF;

    IF v_source_balance < p_amount THEN
        RAISE EXCEPTION 'Insufficient balance';
    END IF;

    UPDATE training_durability.accounts
    SET balance = balance - p_amount
    WHERE account_id = p_source;

    UPDATE training_durability.accounts
    SET balance = balance + p_amount
    WHERE account_id = p_destination;
END;
$function$;

BEGIN;
SELECT training_durability.transfer_funds(1, 2, 500000);
COMMIT;
```

The function locks both accounts in ID order, verifies account existence and balance before updating. If any check or statement raises an error, the function call fails and the current transaction is marked failed; the application must `ROLLBACK` rather than treating the transaction as succeeded. Once the function completes, `COMMIT` confirms both changes. In a real application, add ledger/audit recording, function execution privileges, and deadlock/retry handling per business policies.

After a successful commit, according to active durability configuration, PostgreSQL protects the result via WAL. Data pages might not yet be written to table files; crash recovery uses the log to restore committed state.

### 11.3. Checking State After Commit

```sql
SELECT account_id, owner_name, balance
FROM training_durability.accounts
ORDER BY account_id;
```

Expected output:

| account_id | owner_name | balance |
|---:|---|---:|
| 1 | Account A | 1,500,000 |
| 2 | Account B | 1,500,000 |

Reading from another session after commit verifies result visibility. However, **being readable after commit does not by itself prove** storage, replication, or backup configurations satisfy every failure scenario; those conditions must be verified separately.

## 12. Safely Testing Durability

You cannot prove durability just by running a `SELECT` right after `COMMIT`. Identify failure scenarios and design controlled tests.

### 12.1. Testing Layers

| Layer | Objective | How to Verify |
|---|---|---|
| **Basic commit** | Confirm changes are visible after commit | Commit and read from an independent session |
| **Rollback** | Confirm uncommitted transactions are not kept | Make changes, roll back, and verify |
| **Crash recovery in lab** | Verify WAL recovers committed transactions | Use an isolated environment, controlled fault-injection tools, restart, and reconcile |
| **Replication** | Verify standby received/flushed/applied state | Monitor WAL status and test failover in lab |
| **Backup/PITR** | Confirm recovery to a required point is possible | Run periodic restore drills in a separate environment |
| **Client timeout at commit** | Verify app handles unknown outcomes | Simulate network failure, retry with `request_id`, and verify results |

### 12.2. Do Not Test by Breaking Production Servers

Never intentionally cut power, kill DBMS processes, or disconnect storage on a **production system** to "prove durability." Crash testing must only occur in isolated environments with test data, a recovery plan, and operator authorization.

A sound test might:

1. Provision a PostgreSQL cluster with synthetic data on a test VM/disk.
2. Run a writer program issuing transactions with monotonically increasing IDs, recording confirmed commits.
3. Simulate a crash using controlled lab testing tools.
4. Restart the cluster and let PostgreSQL finish crash recovery.
5. Reconcile confirmed transactions against recovered data within the configured settings and device assumptions.
6. Repeat with selected sync/async settings to understand trade-offs; never extrapolate lab hardware assumptions blindly to all platforms.

The goal is **verifying assumptions and procedures**, not causing random outages.

### 12.3. Checking PostgreSQL Configuration and Operations

Useful configuration inspection commands:

```sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
SHOW wal_level;
SHOW archive_mode;
SHOW archive_timeout;
```

Not every parameter supports dynamic changes at runtime; some require reload or restart depending on the setting. Seeing `archive_mode = on` is also **not sufficient** proof that WAL archiving is complete: you must verify archive commands succeed, log continuity holds, base backups are valid, and actual restores work.

## 13. Hardware and Infrastructure Factors That Can Break Assumptions

WAL and `fsync` can only guarantee what underlying layers actually honor.

### 13.1. Device Write Caches

A disk or controller may have a write cache. If a device reports a flush complete without actually persisting data across power loss, the DBMS relies on a false promise. Therefore ensure:

- Storage devices honor flush semantics reliably.
- Controllers/RAID have appropriate cache protection (e.g., battery/flash-backed write cache when needed).
- Virtualization/cloud platforms uphold their documented storage semantics.
- Write barriers/flushes are never disabled in ways that compromise correctness.

### 13.2. Device Failure and Regional Disasters

Local durability does not automatically protect against:

- Total failure of a disk holding both data and WAL.
- Loss of an entire server or data center.
- Data corruption propagating to synchronous replicas.
- Operational mistakes or malware holding privileges across all copies.

These risks require redundant architectures, isolated backups, access controls, encryption, monitoring, and restore drills.

### 13.3. Backups Must Be Restore-Tested

A backup file sitting on storage **does not prove** it can be restored. Periodically:

- Verify backup completion and run appropriate checksums/integrity checks.
- Check WAL archive continuity.
- Perform restores into a separate environment.
- Measure recovery time and verify data up to the target point.
- Audit who has permission to delete/modify backups and how off-system copies are protected.

**An untested backup is an unverified assumption.**

## 14. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "`COMMIT` returning success means every data page is written to table files." | Required WAL may be flushed; main data pages can be written later. |
| "Only a checkpoint makes transactions durable." | Commit and WAL flush form the confirmation boundary; checkpoints assist recovery. |
| "WAL is a complete backup." | WAL supports logging/recovery; PITR needs a base backup plus a matching WAL chain. |
| "`fsync off` only slows startup." | Disabling fsync can lose confirmed transactions and risk corruption after a crash. |
| "`synchronous_commit off` means every transaction is lost." | Only transactions in the unflushed WAL window risk loss on crash; they persist if flushed afterward. |
| "Replication is a backup." | Replicas can receive deletions or bad committed data; backups/PITR serve a different purpose. |
| "Synchronous replication protects against every disaster." | Scope depends on standbys, confirmation mode, flushing, failover, and hardware. |
| "Application timeout during `COMMIT` means the transaction rolled back." | Commit may have completed while the response was lost; client outcome is unknown. |
| "Durability ensures data is always business-valid." | It preserves committed outcomes, even if the application committed wrong data. |
| "Reading from the same session after `UPDATE` means it is durable." | It may still be in an uncommitted transaction or memory; commit confirmation and flush settings are needed. |
| "Backup succeeded means restore is guaranteed to succeed." | Actual restore tests and WAL chain checks are required. |

## 15. Applied Exercises

### Exercise 1. Distinguishing COMMIT and Data Page Writes

A transaction `UPDATE`s two accounts. PostgreSQL wrote the commit record and flushed WAL in synchronous mode; new data pages have not yet been written to table files. Immediately afterward, the server loses power.

**Question:** After restarting and crash recovery, what mechanism does the DBMS use to recover the transaction? Why isn't it necessary to force every data page out to disk before confirming?

### Exercise 2. Evaluating Configuration

A DBA sets `synchronous_commit = off` to reduce latency. The application receives commit confirmation and the primary crashes immediately afterward.

**Question:** Can the recently confirmed transaction be lost? Does that mean PostgreSQL will necessarily recover into corrupted data? Explain the difference.

### Exercise 3. Distinguishing Replication and Backups

An administrator accidentally drops/deletes an important table's rows and commits. An asynchronous standby receives and applies the deletion.

**Question:** Why doesn't the standby help recover the table? What components are needed to restore to the point before the deletion?

### Exercise 4. Client Timeout During COMMIT

An application sends `COMMIT` to transfer 500,000 VND and times out before receiving a response.

**Question:** Why shouldn't it automatically send a fresh debit/credit request? Propose how to use `request_id` to handle this safely.

### Exercise 5. Choosing RPO/RTO

A course registration service can tolerate up to 30 seconds of data loss in a regional disaster; a payment service cannot accept losing confirmed transactions during normal failover.

**Question:** Which replication, WAL, backup/PITR, and testing mechanisms must be evaluated for each service? Why can't a single generic setting be used without considering business requirements?

<details>
<summary>Suggested Answers</summary>

**Exercise 1.** PostgreSQL uses flushed WAL to redo needed changes during crash recovery. Data pages can be written later because WAL enforces the write-ahead rule; the DBMS does not have to flush all main pages at every commit.

**Exercise 2.** Yes. With `synchronous_commit = off`, a commit can be confirmed before the associated WAL is flushed; if a crash occurs in that window, recent transactions can be lost. This does not mean the database recovers into an arbitrary corrupt structure: PostgreSQL still uses WAL and transaction states to recover internal consistency. The risk is losing some recently confirmed commits.

**Exercise 3.** Replication propagates valid committed deletions to the standby, so the standby loses the data too. You need a valid base backup and a continuous chain of WAL archives to perform PITR to a time before the deletion, followed by data verification and service cutover procedures.

**Exercise 4.** A timeout does not tell whether `COMMIT` completed or not. Retrying blindly could apply the transfer twice. Generate a unique `request_id`, store the request and result in the same transaction, enforce PK/UNIQUE on `request_id`; on retry, look up the stored status or handle the unique conflict before deciding whether to execute the business operation.

**Exercise 5.** The registration service may accept asynchronous replication if lag/failover is measured and meets the 30-second RPO, yet it still requires WAL, backups, archiving, PITR, and restore drills. The payment service must evaluate local commit flushing, synchronous replication to eligible standbys, failover procedures guaranteed to pick a confirmed copy, independent backups, and drills. RTO, latency, and availability must also be defined. No single parameter solves every failure mode.

</details>

## 16. Summary

- **Durability** requires that confirmed committed transactions persist across failures within the system's guaranteed fault scope.
- In PostgreSQL, **WAL** is the recovery foundation: required logs are flushed according to configuration before confirming a synchronous commit; data pages can be written to main files later.
- **COMMIT**, **WAL flush**, **data page write**, and **checkpoint** are distinct concepts; a checkpoint is not a transaction confirmation milestone.
- `fsync` and `synchronous_commit` directly control durable persistence conditions; understand active settings before altering them.
- **Synchronous/asynchronous replication**, **backups**, **WAL archiving**, and **PITR** address different risks. A replica does not replace backups.
- When a client loses connection at `COMMIT`, the outcome may be unknown from the application's view; **idempotency keys** and lookup mechanisms enable safe retries.
- Durability does not protect against bad committed data, accidental deletions, or every disaster type; constraints, audits, isolated backups, and restore drills are needed.

Before claiming a transaction is "safely persisted," determine **at what level the DBMS confirmed it, how WAL was flushed, whether standbys are truly synchronous, and how far the system can recover**. That turns Durability from an ACID textbook definition into a verifiable operational commitment.
