# Handling Process Crashes, OS Halts, and Device Failures

A Java application can write data successfully and encounter a failure right afterward: the Java process stops, the database process crashes, the operating system loses power, or the storage drive fails completely. These scenarios sound alike yet require **different recovery mechanisms**. A `COMMIT`ted transaction can survive a DBMS restart thanks to write-ahead logs; however, logs sitting on a failed device cannot rescue data on their own without replicas or backups elsewhere.

This lesson belongs to the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Within Java’s persistence boundary, durability ties directly to transactions, commit acknowledgements, connection errors, duplicate request handling, backups, recovery, and performance configuration choices. Technical examples below use **PostgreSQL** when illustrating concrete mechanics; similar principles exist in MySQL/InnoDB or other DBMSs, though parameter names and guarantees may differ.

## 1. What Does Durability Actually Promise?

**Durability** is the **D** in **ACID**: when a DBMS acknowledges a transaction as committed under the chosen durability settings, recorded changes must survive the failure classes that the system’s storage architecture is designed to withstand.

The crucial question is **"survive which failures?"**, because the guarantee level depends on:

- Whether the DBMS logs and acknowledges commits synchronously.
- Whether the operating system and storage hardware genuinely honor write/flush requests.
- Whether the failure wipes only one process’s memory, the entire machine’s RAM, or **the storage media itself**.
- Whether replicas or backups exist in an independent failure domain.
- Whether sufficiently recent, intact, restorable logs or backups are available.

For example, PostgreSQL with standard WAL flushing can recover committed transactions after a database process crash or machine power loss, **assuming devices persist durably according to flush commands**. Yet an unreadable physical drive holding both data files and WAL can lose records on that drive; recovery requires independent replicas or backups.

**Durability differs from availability:** after a crash, the system may take time on restart to read WAL and recover before serving queries. Zero data may be lost while service remains temporarily disrupted.

## 2. Classifying Three Failure Tiers

| Failure | What vanishes or stops? | Primary handling mechanism | What must not be assumed automatically |
|---|---|---|---|
| **Java application process stops** | Process RAM, threads, client-side connections | DBMS preserves committed transactions; uncommitted sessions are terminated and rolled back when DB detects disconnect | Do not assume request failed if client died right after `COMMIT` |
| **DBMS process stops unexpectedly** | DBMS private memory; OS may remain up, disk data remains | DBMS restarts, checks state, and runs **crash recovery via WAL/redo** | Do not assume all in-flight transactions committed |
| **OS halts / power loss** | RAM and unsynced machine caches may be lost | Machine boots, DBMS WAL, `fsync`/flush, and recovery mechanisms | Do not assume all data written to page cache survived |
| **Storage device fails or is lost** | Part or all of data files, WAL, filesystem may be unreadable | Switch to trusted replica, restore **backup + WAL archive/PITR**, replace hardware | WAL on the lost device itself is not a backup |

The three tiers named in the lesson title are **process stops, OS halts, and device failures**. Within the "process" tier, distinguish the **Java process** from the **DBMS process**: only a DBMS crash triggers the DBMS’s own crash recovery.

### 2.1. When the Java Application Stops

Suppose a Java service executes:

~~~text
BEGIN -> INSERT order -> COMMIT -> send HTTP response
~~~

There are four distinct moments:

1. Java dies **before sending `COMMIT`**: the unconfirmed transaction is not persisted; the DB must terminate/roll back the uncommitted session once it detects the lost connection.
2. Java sends `COMMIT` and dies **before receiving the reply**: the DB may or may not have committed; the application **cannot know the outcome from the process crash alone**.
3. Java **already received `COMMIT` success** and dies before returning the HTTP response: data may already be committed even though the user sees an error/timeout.
4. Java returns a successful response and dies: the response is not a storage mechanism; rely on the commit guarantee established beforehand.

Thus, **"HTTP request did not receive 200" does not mean "transaction did not commit."** This is a classic source of duplicate orders when retrying without an idempotency key.

### 2.2. When the DBMS Process Crashes

The DBMS may have modified data pages in its **buffer pool** without yet writing all of them to data files on disk. After restart, the DBMS reads checkpoint metadata and WAL logs to restore required changes, bringing the database back to a consistent state.

Committed transactions are **redone** if data pages do not yet reflect them, while uncommitted transactions must not become committed changes. Exact commit marking, rollback management, and recovery details vary by DBMS.

In PostgreSQL’s model, MVCC and WAL allow restoring a consistent state without forcing every dirty page into data files at `COMMIT` time.

### 2.3. When the Operating System or Whole Machine Halts

An OS crash, kernel panic, or power loss is more severe than a process crash because **OS page cache and RAM-only data can vanish**. A **successful `write()`** normally proves only that data entered suitable buffer layers—insufficient to claim survival across power loss.

DBMSs rely on flush/sync mechanisms and write-ordering guarantees to force required logs onto storage regarded as durable before acknowledging commit per chosen settings. That guarantee also depends on drives, controllers, filesystems, VMs, and hardware **faithfully executing flush requests**.

### 2.4. When a Device Fails

This scenario differs fundamentally from ordinary crashes: the system may no longer be able to read the bytes needed to recover. A failed drive holding both WAL and data files can destroy both source data and the logs needed for redo.

This requires **copies in an independent fault domain**, restorable backups, or properly engineered replication/fault-tolerant storage. Replication reduces downtime and data loss for certain failures, yet **does not replace backups**, since accidental `DELETE`s or logical corruption replicate too.

## 3. Path of a Change: From Java to Device

An SQL statement does not teleport from Java into a "durable hard drive cell." Multiple layers sit in between:

~~~text
Java application
    |
    | JDBC PreparedStatement / transaction
    v
DBMS: execute SQL, check constraints, modify RAM buffers
    |
    +--> WAL buffer (log of required changes)
    |         |
    |         +--> WAL file / OS cache
    |                   |
    |                   +--> flush/sync to durable storage layer
    |
    +--> Data buffer (dirty pages)
              |
              +--> data files, usually written later via background writer/checkpoint

COMMIT is acknowledged per durability mode and DBMS flush conditions.
~~~

**Write-Ahead Logging (WAL)** is the rule: log records needed to recover a change must be ensured written before the corresponding data page is treated as durably saved. It lets the DBMS acknowledge commit without immediately writing every modified data page to data files.

To appreciate WAL’s role, separate three states:

- **Executed in DB memory:** an `UPDATE` modified a page in the buffer; losing RAM before the log is durable can lose that change on restart.
- **Required recovery WAL flushed:** the DBMS has the basis to recover after a crash per configuration.
- **Data page written to file:** does not have to occur right at `COMMIT`; checkpoints and background writers handle it gradually.

Do not confuse **WAL** with an independent backup system. WAL is part of consistency and crash recovery; if both WAL and data are lost, recovery sources outside that device are required.

## 4. Crash Recovery: WAL, Checkpoints, and Redo

Suppose transaction T1 writes data and commits at 10:00:00. Before its dirty page is written to the data file, the DBMS process dies at 10:00:01.

~~~text
Before crash:
  WAL:       [write T1 changes][commit T1] ---- durably flushed
  Data file:            [page still holds old version]
                               |
                            DB crash
                               |
Restart:
  Read checkpoint + required WAL
  REDO changes with valid log records
  Establish proper transaction statuses
  Database returns to consistent state
~~~

### 4.1. What Is a Checkpoint?

**Checkpoints** give the DBMS a recovery anchor and reduce how much WAL must be read on restart. They flush suitable data pages to storage and record info identifying where recovery begins.

Checkpoints **do not replace WAL** and do not mean "transactions become durable only when a checkpoint runs." Under a proper synchronous WAL setup, committed transactions recover from WAL even if dirty data pages have not yet been checkpointed.

In return, overly frequent checkpoints can cause I/O spikes, while sparser checkpoints increase WAL replay volume and recovery duration. Tune based on real workload and recovery targets.

### 4.2. Redo Differs from Rollback During Crash Recovery

- **Redo:** re-apply changes recorded in WAL needed for database consistency and reflecting durable commits.
- **Rollback / discarding uncommitted transactions:** ensure unfinished work is never treated as committed.

Do not assume mechanically that a DBMS runs an SQL `ROLLBACK` statement for every pre-crash transaction. Handling depends on recovery architecture, MVCC, and transaction metadata. In PostgreSQL, commit-status visibility and WAL recovery together ensure uncommitted transactions never appear as confirmed data.

### 4.3. Why Do “Torn Pages” Happen?

A DB data page is often larger than the hardware’s actual atomic write unit. If power fails while writing a page, part of the page may contain new data and the rest old data (**torn page**). This is not simply "missing one transaction," as it can break page integrity.

PostgreSQL uses **`full_page_writes`**: under specific conditions, WAL carries full-page images to enable recovery when partial page writes risk corruption. This complements WAL and assumes reliable I/O; it does not protect against losing the entire device storing WAL and data.

## 5. Differences Among `write`, `flush`, `fsync`, and `COMMIT`

A common misconception: **an `INSERT` statement returning success** means data survives power loss.

| Concept | What can be understood | Limitations |
|---|---|---|
| **SQL `INSERT`/`UPDATE` succeeds** | DBMS processed the statement in the current transaction | If transaction has not `COMMIT`ted, it can still roll back |
| **`write` to file/OS cache** | OS accepted data into a buffer layer | Data may not have reached durable devices yet |
| **`fsync`/`fdatasync`/DBMS flush** | Requests the storage stack to persist required data | Depends on OS/driver/controller/device honoring guarantees |
| **`COMMIT` returns success** | Transaction acknowledged by DBMS per active commit settings | Performance-oriented modes may risk losing recent commits on crash |
| **Backup completed and restore-tested** | Independent recovery source exists at backup time | Does not necessarily hold transactions after the backup point |

When using PostgreSQL with **`fsync=on`** and **`synchronous_commit=on`** in normal local configurations, the backend waits for required commit WAL to flush durably before returning `COMMIT` success. This protects acknowledged transactions across many process/OS crashes **provided hardware and storage layers honor durable write requests**.

If asynchronous commit modes are enabled, you must accept a window where recently acknowledged commits can disappear on crash. That is a deliberate latency-versus-durability trade-off, not a detail the "DB handles automatically."

## 6. Related PostgreSQL Settings

Current configuration can be inspected with read-only commands:

~~~sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
SHOW wal_level;
SHOW archive_mode;
~~~

### 6.1. `fsync`

With **`fsync=on`**, PostgreSQL instructs the OS to flush data and WAL at required points to protect post-crash durability and consistency. This is the baseline configuration for production systems using reliable storage.

**Disabling `fsync`** can boost benchmark numbers yet during an OS crash or power loss can cause **data loss or corruption unrecoverable using existing WAL alone**. Never use **`fsync=off`** as a speedup trick for critical production data.

### 6.2. `synchronous_commit`

**`synchronous_commit`** controls how long `COMMIT` waits on WAL writing; specific modes also interact with synchronous replication configuration.

- In standard **`on`** mode, local transaction WAL is flushed per DBMS guarantees before acknowledging commit.
- With **`off`**, PostgreSQL can return commit before WAL is durably flushed. If server/OS crashes during that window, recently reported commits may **vanish after recovery**, even though PostgreSQL still aims to preserve structural database consistency while `fsync` remains enabled.
- With **synchronous replication**, modes like **`remote_write`**, **`remote_apply`**, and **`on`** carry different standby confirmation semantics. Never infer solely from the name `on` that every replica has applied and made the data visible.

Do not arbitrarily lower `synchronous_commit` for payments, balances, or workflows where losing acknowledged transactions is unacceptable. Temporary/regenerable operations may accept that risk, provided RPO and business policies explicitly document it.

### 6.3. `full_page_writes`

**`full_page_writes=on`** helps PostgreSQL recover when pages are torn after a crash. Disabling it merely for smaller WAL increases consistency risks when storage does not guarantee atomic page writes.

Proper DB settings cannot fix storage that **reports flushed while keeping data in volatile cache**. Audit the filesystem, RAID/controller, drives, SAN/cloud volumes, and power protection.

### 6.4. WAL Archiving and `wal_level`

**`wal_level`**, **`archive_mode`**, and archive settings govern supplying WAL for recovery/replication. **`archive_mode=on`** alone **is insufficient** for PITR: a working archiving mechanism, safe WAL retention, matching base backups, and tested restore procedures are all required.

Also distinguish **crash recovery on restart** from **point-in-time recovery (PITR)**: crash recovery uses local WAL to bring an existing database back to consistency; PITR typically restores from a base backup and replays archived WAL up to a target time or LSN.

## 7. Device Failure: Why WAL and RAID Are Not Enough

Suppose data files, WAL, and backups all sit on **the same drive**. That drive fails completely. No bytes remain to read WAL, no base data remains to apply WAL onto, and no backup remains to restore.

~~~text
Configuration with single point of failure:

  [Drive X]
    ├── Database data files
    ├── Local WAL
    └── Backups on same drive
               |
          Drive X fails
               |
      Both data and recovery sources lost
~~~

A layered risk-reduction design:

~~~text
             PostgreSQL Primary
                    |
          +---------+----------+
          |                    |
   Standby/replica       Base backups
  independent fault      independent storage
      domain                   |
                        Archived WAL
                       with retention
                               |
                       Restore/PITR tests
~~~

**Replicas:** hold a relatively recent copy, shortening failover downtime when the primary fails. Yet replicas can lag, disconnect, or receive accidental `DELETE`s from the primary. Synchronous replication narrows the data-loss window, while exact failover behavior and RPO still depend on architecture.

**RAID:** tolerates certain drive failures and improves availability. RAID **does not** replace backups: it cannot undo accidental deletions, software bugs, or multi-drive failures beyond its tolerance threshold.

**Independent backups:** enable recovery after device loss, operator error, software bugs, or data corruption. Backups need separate fault domains, retention policies, access isolation, integrity checks, and **restore drills**.

**Protecting against ransomware/admin mistakes:** if one account can delete both DB and backups, an incident or mistake can wipe all copies. Consider immutable storage and isolated backup credentials matching system criticality.

## 8. RPO and RTO in Recovery

Two targets must be agreed upon with stakeholders before choosing an architecture:

- **RPO — Recovery Point Objective:** maximum acceptable data loss (amount or time span) upon recovery.
- **RTO — Recovery Time Objective:** maximum acceptable duration to restore service.

Examples:

| Operational model | Achievable RPO | Achievable RTO | Constraints |
|---|---|---|---|
| Single DB host, local WAL | Protects commits across host crashes per config, yet device loss can lose everything | Depends on restart/recovery; hardware loss can take long | No independent copy |
| Nightly backups, no continuous WAL archiving | May lose changes since last backup until failure | Downloading backup + restoring can be slow | Must test recoverability and verify valid backups |
| Base backup + continuous WAL archive for PITR | Can restore close to target time within archived WAL bounds | Depends on backup size and WAL replay volume | Unarchived WAL may be lost; archive must be intact |
| Replica in another fault domain | RPO/RTO depend on lag, sync mode, and failover workflow | Can be shorter than large restores | Does not replace backups or guard against logic bugs |

These rows are **qualitative descriptions**, not automatic SLAs. Never promise "RPO=0" simply because a standby exists or `synchronous_commit=on` is set on the primary. State precisely where commits are acknowledged, how far replication is synchronous, and how failover handles network partitions.

If the business demands **RPO under 5 minutes**, nightly backups alone fail to qualify. If **RTO under 10 minutes** is required, test failover and startup times rather than assuming restoring a huge backup will finish fast enough.

## 9. Java Application Scenario: `COMMIT` Succeeds but Client Crashes

An order-creation API receives **`request_id`** from the client. The order is inserted into the DB and the app calls **`commit()`**, yet the JVM stops before sending the HTTP response. When the client retries, creating a second order must be avoided.

### 9.1. Schema Design Supporting Idempotency

~~~sql
CREATE TABLE order_requests (
    request_id VARCHAR(80) PRIMARY KEY,
    customer_id BIGINT NOT NULL,
    amount NUMERIC(14, 2) NOT NULL CHECK (amount > 0),
    status VARCHAR(20) NOT NULL CHECK (status IN ('CREATED', 'CANCELLED')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
~~~

**`request_id`** is the unique key of a business request; the client reuses the **same `request_id`** when retrying the same request instead of minting a new ID on every timeout. The row stores enough details to validate business parameters; never treat the same key with a different customer or amount as the same valid request.

Example reconciliation query:

~~~sql
SELECT customer_id, amount, status, created_at
FROM order_requests
WHERE request_id = ?;
~~~

The **`?`** symbol is a JDBC parameter placeholder, not literal SQL console syntax.

### 9.2. JDBC Pattern: Detecting Ambiguous Commit Outcomes

The Java snippet below separates failures **before** calling `COMMIT` from failures **during** `COMMIT`. It assumes the service acquires a fresh `Connection` from a `DataSource` and targets PostgreSQL/JDBC 4.x.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DurableOrderService {
    private final DataSource dataSource;

    public DurableOrderService(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createOrder(
            String requestId, long customerId, BigDecimal amount
    ) throws SQLException {
        if (requestId == null || requestId.isBlank()
                || customerId <= 0 || amount == null
                || amount.signum() <= 0) {
            throw new IllegalArgumentException("Invalid order information");
        }

        try (Connection connection = dataSource.getConnection()) {
            if (!connection.getAutoCommit()) {
                throw new SQLException("Connection already in another transaction");
            }
            connection.setAutoCommit(false);

            boolean commitAttempted = false;
            boolean transactionEnded = false;
            try {
                try (PreparedStatement insert = connection.prepareStatement(
                        "INSERT INTO order_requests "
                        + "(request_id, customer_id, amount, status) "
                        + "VALUES (?, ?, ?, 'CREATED')")) {
                    insert.setString(1, requestId);
                    insert.setLong(2, customerId);
                    insert.setBigDecimal(3, amount);
                    if (insert.executeUpdate() != 1) {
                        throw new SQLException("Failed to save order");
                    }
                }

                commitAttempted = true;
                connection.commit();
                transactionEnded = true;
            } catch (SQLException failure) {
                if (commitAttempted) {
                    // COMMIT was called; DB may have committed and lost the reply.
                    // Do not assume rollback can cancel the transaction.
                    // Caller must reconcile via requestId on a fresh connection.
                    throw new CommitOutcomeUnknownException(
                            "Unknown COMMIT outcome for " + requestId,
                            failure);
                }

                try {
                    connection.rollback();
                    transactionEnded = true;
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            } finally {
                if (transactionEnded) {
                    connection.setAutoCommit(true);
                }
                // If commit/rollback state is unclear, do NOT reset
                // autoCommit. Pool/driver must clean or evict this connection.
            }
        }
    }

    public static final class CommitOutcomeUnknownException
            extends SQLException {
        public CommitOutcomeUnknownException(String message, Throwable cause) {
            super(message, cause);
        }
    }
}
~~~

**Explanation:** an error inside **`executeUpdate()`** is handled by rollback. If an error occurs **inside `connection.commit()`**, the code enters an **ambiguous** state because commit may have finished on the server while the response was lost. Closing the connection handles resource cleanup; the application must still configure its connection pool/driver to roll back or evict connections with indeterminate transaction state. If closing or restoring settings fails, preserve logs/causes and treat the connection as unsafe to reuse.

This example does not solve every retry and UNIQUE-conflict branch; that belongs to the system-wide idempotency protocol. If a client retries the same `requestId` and hits a **unique violation**, inspect the committed row to confirm `customer_id`, `amount`, and `status`, returning the prior outcome if matching or reporting a business conflict if mismatched. Never retry with a **new `requestId`** to "dodge" the unique constraint.

### 9.3. Two Reconciliation Queries

A service can use a new connection to check:

~~~sql
SELECT customer_id, amount, status
FROM order_requests
WHERE request_id = ?;
~~~

- **Row exists and matches:** DB has proof the transaction committed; return the corresponding outcome.
- **Row exists with different data:** key was reused for a different request; return conflict error.
- **No row seen yet:** insufficient to prove the earlier request can never commit if a transaction is still running or a replica lags; coordinate with server status, primary UNIQUE constraints, timeouts, and reconciliation policies.

When reconciling, read from the **authoritative source** (primary or a guaranteed zero-lag read path); reading a lagging asynchronous replica can miss recently committed transactions.

## 10. Health Checks and Observing PostgreSQL

The following commands are **read-only status queries** for operators with appropriate permissions.

Check baseline durability settings:

~~~sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
SHOW archive_mode;
~~~

Check whether PostgreSQL is acting as primary or standby in recovery:

~~~sql
SELECT pg_is_in_recovery() AS is_in_recovery;
~~~

Monitor database-level transaction commits/rollbacks:

~~~sql
SELECT datname, xact_commit, xact_rollback, deadlocks
FROM pg_stat_database
WHERE datname = current_database();
~~~

**`xact_commit`** is a statistic of committed transactions, not verification that all commits are durable across all hardware. Nor does it replace failover or restore testing.

Check overall WAL archiving status (when WAL archiving is enabled):

~~~sql
SELECT archived_count,
       last_archived_wal,
       last_archived_time,
       failed_count,
       last_failed_wal,
       last_failed_time
FROM pg_stat_archiver;
~~~

If **`failed_count`** increases, or **`last_archived_time`** lags behind WAL traffic during active writes, diagnose the WAL archiving pipeline. Conversely, the absence of newly archived WAL **does not prove failure** if the database generated no new segments or archiving is off. Always correlate with WAL generation rates and archive config.

### 10.1. Warning Signals

- Disk nearly full, especially volumes holding WAL.
- Rising I/O latency, unusually slow flush/`fsync` durations.
- Frequent DB process restarts or lengthy crash recovery logs.
- Repeated WAL archive failures, backup gaps, or retention failing PITR needs.
- Growing replica lag or standbys unable to keep up with the primary.
- Missed/failing backups, or long periods without a successful **restore test**.
- Rising Java errors right after `COMMIT`, generating many reconciliation cases.

Observability should collect metrics, DB logs, and application logs tagged with **`correlation_id`/`request_id`**. Avoid logging passwords, tokens, sensitive payment info, or unnecessary personal payloads.

## 11. Recovery Procedures per Failure Type

### 11.1. Java Process Stops

1. Check if other service instances remain healthy; restart the application via normal procedures.
2. Identify requests with interrupted responses, especially around `COMMIT`.
3. Reconcile via **`request_id`/`operation_id`** against the DB; avoid non-idempotent retries.
4. Check pool, connection, and open-transaction status; the DB cleans up broken sessions once disconnect is detected.
5. Ensure related outbox/events dispatch from committed state without duplicate publishing.

### 11.2. DBMS Process Stops or OS Crashes

1. Verify storage devices and filesystems operate cleanly with no hardware fault indicators.
2. Start the DBMS per operational runbooks; inspect **recovery logs**, WAL replay, and readiness.
3. Never ignore missing-WAL warnings or special recovery prompts; starting up cleanly does not replace integrity verification.
4. Run post-recovery business sanity checks: balances, orders, primary keys, critical invariants.
5. Handle application connection errors per policy; transactions unconfirmed prior to crash require reconciliation, especially when `COMMIT` outcomes are unclear.
6. Record actual recovery time to compare against RTO targets.

### 11.3. Storage Device Failure or Database Cannot Read Data

1. **Isolate the incident:** determine which disks/volumes were lost, where data and WAL remain, and which replicas/backups are independent.
2. **Protect recovery sources:** never overwrite damaged data files impulsively or run actions that wipe surviving backups.
3. Select the path matching RPO/RTO: fail over to a trusted standby or **restore backup + WAL/PITR**.
4. Verify backup integrity, continuous WAL chain, replay ordering, and target recovery point; document potentially lost transactions.
5. Verify business invariants once service resumes, reconciling gap-window operations with external systems.
6. Afterward, remediate hardware/storage root causes and update backup, monitoring, and alerting processes.

**Never issue "reset WAL" or delete log files to force a DB to start just because startup failed.** Storage-level data salvage needs specialist evaluation on protected copies; discarding WAL can leave the database inconsistent and destroy clean recovery paths.

## 12. Backups, WAL Archives, and Restore Drills

An untested backup **has not proven** it can rescue data when a device fails. Recovery plans should specify:

- **Consistent base backups:** collected with suitable tools, carrying metadata/timestamps and validity checks.
- **WAL needed for recovery:** archived continuously, ensuring no gaps exist to replay to the target point.
- **Independent location:** never keep all backups on the same drive, host, or under the same administrative credentials vulnerable to simultaneous deletion.
- **Retention:** retain backups and WAL long enough for RPO, legal requirements, and recovery plans.
- **Encryption and access control:** backups hold real data; protect access and encryption keys.
- **Restore runbook:** specify target hosts, step order, credentials, needed configs, and validation checks.
- **Periodic restore drills:** restore into an isolated environment, verify DB startup, run data validations, and measure actual RTO/RPO.

### 12.1. What Can and Cannot PITR Do?

**Point-in-Time Recovery (PITR)** restores a database from a valid base backup and replays a continuous WAL chain up to a point prior to a logical error, such as before an accidental deletion.

However:

- PITR can reach only points supported by available backups and WAL.
- Lagging WAL archives or missing segments restrict recoverable timestamps.
- Rolling back an entire database to the past loses valid transactions after that point; plan reconciliation or selective object recovery depending on business needs.
- PITR does not automatically revert side effects **outside the DB**, such as captured payments or sent emails.

Therefore, alongside WAL and backups, business systems need **request IDs**, proper audit logs, and external reconciliation mechanisms.

## 13. Controlled Failure Testing

Never wait for real power loss or disk death to discover whether your application recovers. A test plan can use an **isolated staging environment, synthetic data, and protected backups**.

| Scenario | What to verify | Passing evidence |
|---|---|---|
| Kill Java process before `COMMIT` | Uncommitted request does not persist as completed data | No invalid committed records appear |
| Kill Java right after sending `COMMIT` | Client retry does not produce duplicate business actions | Idempotency key reconciliation yields exactly one effect |
| Abruptly kill DBMS in staging | DB starts via crash recovery | Valid committed data remains; uncommitted data stays invisible |
| Simulate OS/power loss using purpose-built test infra | Verify flush and recovery on realistic stack | Clean startup and data checks; make no guarantees if storage cannot simulate it |
| Destroy test data volume/drive | Restore from independent replica/backup | DB recovers in new environment, with RPO/RTO measured |
| Simulate missing WAL archive segment | Determine PITR limits and alerting | Workflow detects gap and refuses to falsely report restore success |
| Restore latest backup | Verify readability and full restore workflow | DB opens, constraint/app checks succeed |

**Safety rule:** never test killing DBs or breaking storage in production. For risky I/O experiments, isolate the environment and confirm recoverability for the test environment itself.

### 13.1. Small Lab Test on Durability Logic

In staging, create a table tracking `request_id` and committed status:

~~~sql
CREATE TABLE durability_probe (
    request_id VARCHAR(80) PRIMARY KEY,
    note TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

BEGIN;
INSERT INTO durability_probe (request_id, note)
VALUES ('probe-001', 'committed sample');
COMMIT;
~~~

After restarting the staging database per test procedure, query:

~~~sql
SELECT request_id, note
FROM durability_probe
WHERE request_id = 'probe-001';
~~~

Seeing the row after **one normal restart** proves only that single scenario; it does not prove immunity to all device or hardware failures. Combine controlled fault injection and restore drills to evaluate real targets.

## 14. Common Mistakes

| Misconception | Accurate explanation |
|---|---|
| “SQL `INSERT` succeeded means it survives power loss.” | Without commit and compliant WAL/flush modes, no such guarantee holds. |
| “`COMMIT` returned success proves every replica has the data.” | Depends on sync configuration and replication acknowledgement level. |
| “Java timeout means the database rolled back.” | `COMMIT` may already have executed; idempotency and reconciliation are required. |
| “WAL is a backup.” | Local WAL serves crash recovery; losing the device can wipe the WAL too. |
| “With RAID, backups are unnecessary.” | RAID does not guard against accidental deletion, logic bugs, or multi-drive loss beyond limits. |
| “Transactions only become durable when a checkpoint runs.” | Properly flushed WAL enables redo of commits before dirty pages checkpoint. |
| “`fsync` only affects speed, safe to turn off.” | Disabling `fsync` risks unrecoverable loss or corruption after OS crash. |
| “Replicas prevent accidental data deletion.” | Legitimate `DELETE`s or app bugs normally replicate to replicas. |
| “Backups are good because the job returned success.” | Must run restore tests and validate data. |
| “If data files survive, corrupted WAL does not matter.” | DB may fail to recover consistency; assess recovery explicitly. |
| “Successful DBMS restart means the API doesn’t need retry handling.” | Clients may not know whether transactions committed; handle retries safely. |
| “RPO=0 and near-zero RTO need only one DB server.” | Such targets cannot be claimed from a single host; require explicit architecture and testing. |

## 15. Self-Check Exercises

### Exercise 1 — Java Process Stopped

The API calls **`commit()`** for order 1001. The JVM dies before sending the response. The client resends the same request. Why must a new order not be inserted immediately under a new `request_id`?

**Hint:** the first transaction may have committed. Use a stable `request_id` to look up state and apply an idempotent protocol to avoid double writes.

### Exercise 2 — Process Crash with Dirty Pages

A transaction committed, required WAL flushed safely, yet dirty pages were not yet written to data files. The DBMS process crashes. Which mechanism recovers the changes?

**Hint:** crash recovery uses durable WAL and checkpoints to redo, so commit need not wait for every dirty page to hit data files.

### Exercise 3 — OS Crash and Cached Data

The DBMS called `write` on the WAL file without completing durable sync flushes. The machine loses power. Can we assert that transaction survives restart?

**Hint:** no. Data may remain solely in RAM/OS cache. Proper `fsync`/flush settings and compliant storage are required.

### Exercise 4 — Device Failure

The single drive storing data, WAL, and backups fails. Can WAL recover the data on its own?

**Hint:** no WAL/data source remains readable. Backups or replicas in an independent failure domain are required; every recovery source on the same drive can be lost together.

### Exercise 5 — Designing RPO/RTO

A system requires **maximum RPO of 5 minutes** and **maximum RTO of 15 minutes**, yet runs backups only once every 24 hours. Is this design sufficient?

**Hint:** insufficient to meet RPO; off-disk capture like properly configured WAL archiving/replicas is required. RTO must be measured via real restore/failover drills.

### Exercise 6 — `synchronous_commit`

A scratch table tolerates losing a few latest transactions, while a payment system tolerates zero loss of acknowledged transactions. Should `synchronous_commit=off` be enabled database-wide?

**Hint:** do not apply uniformly when business workloads differ in durability needs. Select policies per workload and recognize losing reported commits is a real risk under `off`.

### Exercise 7 — Backups and Replicas

After a mistaken `DELETE` commits, the replica has also received the `DELETE`. Can simply failing over to the replica bring back the deleted rows?

**Hint:** normally no, because the replica replicated the change. Backups/PITR or historical recovery mechanisms are needed, followed by reconciling valid post-recovery-point changes.

### Exercise 8 — Ambiguous `COMMIT` Outcome

A Java app catches `SQLException` right at commit and then calls `rollback` successfully. Can it conclude the transaction definitely did not commit?

**Hint:** no. If the DB committed before the reply was lost, a subsequent rollback cannot undo an already committed transaction; reconcile against the authoritative data source.

## 16. Takeaways and Application

**Process stops** typically require restarts and reconciling ambiguous transactions. **OS halts or power loss** require properly functioning WAL, flush/`fsync`, checkpoints, and recovery, alongside storage hardware honoring write guarantees. **Device failures or losses** require recovery sources in independent failure domains such as suitable replicas or restorable backups, potentially paired with WAL archives/PITR.

In Java, the persistence layer must treat `COMMIT` as a data boundary and **never infer success or failure solely from HTTP timeouts or broken connections**. Design `request_id`/idempotency, manage transactions explicitly, monitor recovery errors, and reconcile ambiguous outcomes. Operationally, translate durability needs into **RPO/RTO**, monitor backups/WAL/replicas, and run recovery drills to prove the system truly restores to a valid state after failure.
