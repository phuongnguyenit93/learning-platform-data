# The Principle of Write-Ahead Logging (WAL)

A transaction can report **COMMIT succeeded** while part of its related data pages still remain in memory. If the server loses power right then, how can the database still recover the acknowledged changes? The answer lies in **write-ahead logging (WAL)**: writing information needed for recovery into a durable log **before** allowing the corresponding data pages to be written to storage, and synchronizing the commit log according to the chosen guarantee level.

This lesson belongs to the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Learners are building Java persistence foundations, from schemas, queries, and indexes to transactions, isolation, connection error handling, backups, and performance tuning. The lesson uses **PostgreSQL** as the primary technical example while noting differences in engines like InnoDB. One must not apply PostgreSQL’s log file structure, recovery algorithms, or configuration semantics verbatim to every storage system.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Explain why a database does not need to synchronously write all data pages during every `COMMIT`.
- State the **write-ahead logging rule** accurately and distinguish **writing to a buffer, writing to the operating system, and synchronizing to durable storage**.
- Describe the role of **log records, log sequence numbers (LSNs), commit records, checkpoints, and redo** during crash recovery.
- Distinguish durability guarantees of a committed transaction from **rollback**, **backups**, **replication**, **point-in-time recovery (PITR)**, and **idempotency**.
- Identify trade-offs between commit latency, durability, and WAL volume; know which metrics to monitor in PostgreSQL.
- Design Java error handling when a connection drops before receiving the `COMMIT` response.

## 2. Core Problem: Memory and Disk Are Not Updated Simultaneously

A database management system typically keeps accessed data pages in a **buffer pool/shared buffers**. Updating a row can modify a page in memory and mark it as a **dirty page**. Writing data pages out to disk normally happens in batches, driven by memory pressure, checkpoints, and background process decisions.

Suppose a transaction modifies two data pages:

~~~text
                  Database memory
                  +----------------------+
Transaction T1 -->| page A: modified     |----> data file on disk
                  | page B: modified     |----> data file on disk
                  +----------------------+

                        May be written at different times
~~~

If `COMMIT` had to wait for both data pages to be written directly and synchronously to disk, writes could scatter across multiple storage locations, incur heavy I/O, and prolong latency. If `COMMIT` replied before any recovery information was durably held, power loss could cause changes to vanish.

**WAL resolves this conflict by introducing an ordered change log into the write path.** Log records allow the DBMS to replay needed data when data files lag behind committed transactions.

Conceptual illustration:

~~~text
Java Application              PostgreSQL                         Storage
     |                            |                                 |
     |--- UPDATE ---------------->| modify page in memory           |
     |                            | generate WAL record             |
     |--- COMMIT ---------------->| write/flush required WAL ------>| WAL durable
     |<-- COMMIT succeeded -------|                                 |
     |                            | may write data pages later ---->| data files
~~~

This models a transaction acknowledged synchronously under an appropriate durability configuration. Actual steps among updating memory pages, creating WAL records, issuing writes, and flushing may interleave; what matters are the **ordering and durability constraints**, not forcing every box in the diagram into a single rigid chronological sequence.

## 3. Two Key Rules of Write-Ahead Logging

### 3.1. WAL Must Be Durable Before Corresponding Data Pages Are Written

**Write-ahead rule:** before a modified data page is written to durable storage, the WAL records needed to recover changes on that page must have reached the durable storage level required by the DBMS.

In LSN terms:

~~~text
Data page P has pageLSN = 250
              |
              v
Before writing that version of P to disk:
  WAL must have been flushed at least past LSN 250.
~~~

This is necessary because a page may be written before the transaction modifying it commits. If the server crashes and a page holds uncommitted changes, the DBMS still needs sufficient log records and transaction state to recover consistently. In some algorithms, WAL also carries data to **undo**; in PostgreSQL, whether uncommitted row versions are visible depends on transaction status/MVCC metadata and appropriate cleanup steps rather than simply applying reverse subtractions directly to every page.

### 3.2. Commit Is Acknowledged per the Chosen Log Sync Level

In synchronous durable commit modes, the DBMS must write and **flush** records related to committing before returning success to the client. In standard durable PostgreSQL setups, **`synchronous_commit = on`** requires WAL to be flushed locally before reporting commit success; if synchronous replication is configured, waiting for standby replicas depends on the mode and topology.

Key points:

- **`UPDATE` completing** does not mean the entire transaction committed.
- **A WAL record created in RAM** does not mean it is durable across power loss.
- **An acknowledged `COMMIT`** has durability governed by log sync settings and OS/storage device assumptions.
- **Data pages written after `COMMIT`** do not break durability as long as required logs are saved and recoverable.

Do not oversimplify WAL as "write to a log before running `UPDATE`": the core principle governs **log flush relative to data-page flush** and **transaction acknowledgement conditions**, not necessarily running an SQL log `INSERT` before any RAM modification.

## 4. Distinguishing Write, Flush, and `fsync`

The word "write" is easily confused because data passes through multiple layers:

| Layer | What happened? | Power-loss guarantee? |
| --- | --- | --- |
| **DB WAL buffer** | WAL record exists in process memory | Insufficient |
| **`write` called to OS** | Data may sit in kernel page cache or device buffer | Cannot be treated as durable solely because `write` returned success |
| **Synced via appropriate flush/`fsync`** | OS/device instructed to move data across the promised durability boundary | Basis for claiming durability, within device and config limits |
| **Data page written to data file** | Data file caught up with some changes | Does not replace WAL/commit rules |

In practice, a DB may use **`fsync`, `fdatasync`, `open_datasync`, `open_sync`**, or equivalent methods depending on OS and settings. Storage hardware must honor promises regarding caches, flushes, and write ordering. When a device reports synced while actually keeping data in a volatile cache, the DBMS’s guarantee cannot be absolute either.

Think of WAL as an ordered recovery journal. **Jotting a line on scratch paper in RAM** differs from **placing that line into storage trusted to survive a crash**.

## 5. What Do WAL Records and LSNs Represent?

Each WAL record describes recovery info for an action the DB must remember, such as a page modification, related metadata, or a transaction’s commit status. PostgreSQL uses a **log sequence number (LSN)** to identify positions in the WAL stream and track how far components have progressed.

A conceptual mock example, **not the actual WAL format**:

~~~text
LSN       Transaction    Illustrative meaning
100       T1             UPDATE account 101 row
130       T1             UPDATE account 202 row
155       T2             INSERT access log record
180       T1             COMMIT T1
210       T2             COMMIT T2
~~~

LSNs increase with position in the WAL; they are neither business IDs nor calendar timestamps. Values in the table illustrate ordering only, not real PostgreSQL LSNs expressed as plain decimal numbers.

A data page can be associated with the LSN of the newest WAL record describing that page version. During recovery, the DBMS can use page state and the WAL to decide which changes must be replayed or are already applied. Specific uses of page LSNs, redo records, checksums, full-page images, and recovery steps belong to the DBMS’s internal algorithms.

Do not assume WAL always stores full copies of every row or original SQL strings. PostgreSQL WAL normally holds physical storage-level recovery info, which may include full-page images in appropriate situations. **Logical replication** and **SQL/business audit logs** are different layers from physical recovery WAL.

## 6. Timeline of a Transaction and Potential Crash Points

Suppose transferring 100 currency units between two accounts in transaction T1. The application sends:

~~~sql
BEGIN;
UPDATE accounts SET balance = balance - 100
WHERE id = 101 AND balance >= 100;
UPDATE accounts SET balance = balance + 100
WHERE id = 202;
COMMIT;
~~~

**This illustrates transaction boundaries**, not a complete production script: each `UPDATE` must be checked to affect exactly one row, along with permission and constraint checks before `COMMIT`.

One can picture the WAL-related steps:

~~~text
t0  BEGIN T1
t1  Modify page in memory, create WAL record for UPDATE #1
t2  Modify page in memory, create WAL record for UPDATE #2
t3  Create WAL record recording T1 commit
t4  Flush WAL past the position required for T1
t5  DB returns COMMIT success (with appropriate sync commit config)
t6  Data pages may continue being written to disk in background
~~~

These milestones are a learning model: WAL may be written/flushed earlier than t4, individual data pages may be written early once corresponding WAL is durable, and multiple transactions may share one flush batch. Thus, verify **pre- and post-conditions** rather than forcing the DB through each line of the diagram identically.

### 6.1. What If It Crashes Before Commit Is Acknowledged?

From the client side alone, you cannot conclude whether the transaction committed or rolled back. If the crash occurred before the DB had a durable commit record, recovery treats it as an incomplete transaction per system mechanics. However, if commit was flushed and only the **network reply** was lost, the transaction may already be durable even though the client saw an error.

### 6.2. What If It Crashes After Commit Is Acknowledged?

With synchronous commit properly configured on compliant storage, the required WAL is durable. After restart, the DB can **redo** committed changes whose data pages were not yet written. The application does not need to force both data pages to disk during the transaction just to enable this recovery.

## 7. Recovery: Why Redo Is Needed, and How Undo Is Handled

After a crash, the DB’s RAM is lost. Data files on disk may reflect different points in time:

- Page A already contains new changes, while Page B is not yet updated.
- A page might contain data from an uncommitted transaction because it was flushed before the transaction ended.
- Durable WAL holds enough records for the DBMS to bring storage structures back to a consistent state per its algorithm.

### Redo

**Redo** is replaying required changes from the log to restore storage state after a crash. A page lagging behind the WAL can be updated via redo, even if that page was never written to the data file before the crash.

### Undo and Transaction Status

**Undo** is the logic of nullifying effects of uncommitted operations. Not every DBMS implements physical undo the same way:

- In **ARIES**-style recovery models, three phases—analysis, redo, and undo—are typically taught; log records support replaying and rolling back uncommitted transactions.
- **PostgreSQL** combines WAL with transaction status, MVCC, and row version handling. During crash recovery, it replays needed WAL records and uses commit/abort status to determine which row versions are valid to queries; unneeded versions are handled by cleanup mechanisms. Do not describe PostgreSQL as always running a physical ARIES-like undo pass over WAL for every uncommitted update.
- **InnoDB** has separate redo and undo structures for recovery and MVCC; do not equate InnoDB redo log files with PostgreSQL WAL segments.

The common concept is that **only outcomes of transactions eligible as committed become valid data state after recovery**. How that is achieved depends on each DBMS’s internal design.

## 8. Checkpoints: Bounding Recovery Work

If every restart had to read the entire WAL since the day the database was created, recovery would take far too long. Databases therefore use **checkpoints** to record data-sync progress and establish a safe recovery starting milestone.

~~~text
WAL stream:
  ---- old ---- [CHECKPOINT] ---- newer WAL records ----> present
                      |
          recovery can begin from an
          appropriate recorded milestone
~~~

A checkpoint in PostgreSQL should not be understood simply as "pause all transactions, then write everything at once." The system can spread dirty-page writes over time. A checkpoint also writes metadata identifying an appropriate redo start point; the **checkpoint record** and the **redo start LSN** are not necessarily the exact same position.

Two major trade-offs:

1. **Checkpointing too frequently** can create I/O pressure, push dirty pages early, and increase **full-page images** written under standard settings, raising write amplification.
2. **Checkpointing too infrequently** leaves more data needing redo on crash, increasing startup recovery time and retained WAL volume.

PostgreSQL parameters such as **`checkpoint_timeout`**, **`max_wal_size`**, and **`checkpoint_completion_target`** influence checkpoint cadence and I/O pacing; however, **`max_wal_size` is a soft target**, and WAL can exceed it under conditions like replication slots, archiving, or write spikes. Never manually delete files inside **`pg_wal`** to reclaim space.

## 9. Why Can WAL Write Faster Than Data Pages?

WAL organizes records as **an ordered append stream**. Coalescing data into relatively sequential writes can be far friendlier to storage devices than updating scattered data pages directly in place.

A key technique is **group commit**:

~~~text
T1 COMMIT ----+
T2 COMMIT ----+--> single shared WAL flush --> return results to transactions
T3 COMMIT ----+
~~~

Instead of each transaction demanding its own physical sync, the DB can batch multiple transactions to share flush overhead. This especially helps when many short transactions commit concurrently.

**WAL is not free:** every change still incurs record creation, WAL writing, syncing, eventual data page writes, and potentially extra I/O from full-page images or updated indexes. The benefit is coordinated durability, recovery, and overall performance—not a guarantee that every workload is automatically faster simply because WAL exists.

## 10. Full-Page Writes and Torn-Page Risk

Some devices or operating systems write a database page using multiple physical operations. If power fails mid-write, the page on disk can contain part old data and part new data, commonly called a **torn page**.

PostgreSQL provides **`full_page_writes`**: at appropriate moments—specifically the first time a page is modified after a checkpoint—the WAL can record a **full-page image** to help restore the page if needed. This increases WAL volume while protecting against a class of partial-write failures.

Notes:

- **`full_page_writes`** is not backing up every page on every `UPDATE`.
- Disabling it to reduce WAL can raise the risk of unrecoverable corruption after a crash unless underlying storage provides an equivalent guarantee.
- Checksums, page images, and WAL recovery serve related but distinct purposes; one cannot randomly pick one mechanism and assume all data corruption risks are eliminated.

Decisions to alter durability settings must be grounded in DBMS documentation, OS behavior, storage hardware, and system recovery policies.

## 11. Reading WAL Configuration and Statistics in PostgreSQL

Where observation is permitted, query these parameters:

~~~sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
SHOW wal_level;
SHOW archive_mode;
SHOW checkpoint_timeout;
SHOW max_wal_size;
~~~

General meanings:

| Setting | Role |
| --- | --- |
| **`fsync`** | Whether required data is requested to sync to durable storage via OS mechanisms |
| **`synchronous_commit`** | Conditions for WAL write/flush and, when configured, standby sync before returning `COMMIT` |
| **`full_page_writes`** | Supports safe recovery against torn pages via page images in WAL at appropriate times |
| **`wal_level`** | Amount of WAL info supporting recovery/replication/logical decoding; not a single on/off switch for durability |
| **`archive_mode`** | Whether WAL archiving is enabled for recovery/use beyond live WAL rotation |
| **`checkpoint_timeout`** | Target time interval between checkpoints |
| **`max_wal_size`** | Soft WAL size target triggering checkpoints; not a hard cap |

Aggregate statistics can be inspected (columns depend on PostgreSQL version):

~~~sql
SELECT wal_records,
       wal_fpi,
       wal_bytes,
       wal_write,
       wal_sync,
       stats_reset
FROM pg_stat_wal;
~~~

**`wal_records`** is the record count, **`wal_fpi`** is full-page images, **`wal_bytes`** is WAL generated, and **`wal_write`/`wal_sync`** reflect corresponding frequencies. These are **cumulative counters since the last stats reset**; to measure rates, take deltas between two timestamps and divide by elapsed time, rather than reading one large number and concluding a fault.

To check the current WAL position:

~~~sql
SELECT pg_current_wal_lsn();
~~~

This function reports the current WAL position on the primary per PostgreSQL semantics; **do not treat this value as proof that all WAL up to that point has been durably flushed or replayed by a standby**. Measuring replication lag requires examining write/flush/replay positions and corresponding standby metrics.

These read-only operations may depend on DB permissions or version. Never arbitrarily alter **`fsync`**, **`synchronous_commit`**, **`full_page_writes`**, or delete WAL segments while observing a live system.

## 12. `synchronous_commit` and Commit Durability Levels

PostgreSQL offers options to adjust how long to wait before acknowledging a transaction. A practical comparison:

| Scenario | When `COMMIT` returns success |
| --- | --- |
| **`synchronous_commit = on`**, normal local setup | Required WAL has been flushed locally; standby rules depend on synchronous replication settings |
| **`synchronous_commit = off`** | DB may return success before that transaction’s WAL is flushed; crash can lose some recently acknowledged commits |
| **Synchronous remote replication configured** | Can wait for standby receive, flush, or apply depending on mode; inspect exact setting |

**`synchronous_commit = off`** can lower latency for some transactions while permitting loss of recently acknowledged commits on database crash. PostgreSQL normally still preserves internal database consistency after crash; the risk here is **losing durability of recent commits**, not a promise that all other data stays intact under arbitrary infrastructure failures.

By contrast, **`fsync = off`** weakens the storage synchronization foundation and can lead to **unrecoverable data corruption** on crash. Do not treat these two options as speedups with identical risk profiles.

Different business workloads have different durability requirements:

- **Transfers, ledgers, payments:** typically require durable commit acknowledgement, idempotency, and reconciliation workflows.
- **View counts or regenerable telemetry:** may accept losing a small slice of recent data if explicitly specified.
- **Batch data ingestion:** can design application-level checkpoints and rerun capability, while controlling duplicate effects.

Do not relax synchronization guarantees to mask a slow query caused by missing indexes, lock contention, or poor transaction design.

## 13. How Do WAL, Replication, Archiving, and Backups Differ?

WAL is a building block for multiple mechanisms, each serving a distinct goal:

| Mechanism | Primary purpose | Key limitations |
| --- | --- | --- |
| **Local WAL** | Consistent crash recovery and support for related features | Does not replace backups if the entire disk is lost |
| **Streaming replication** | Streams changes to standbys for availability/reads | Replication can lag; accidental deletes and business bugs also replicate |
| **WAL archiving** | Preserves WAL history beyond local file rotation | Requires healthy archiving and continuous monitoring |
| **Base backup + matching WAL chain** | Restores data to a target time/log point within retention | Missing WAL or incompatible backups cause restore failure |
| **Independent, offline backups** | Protects against host loss, device failure, deletions, ransomware per policy | Requires restore testing and access controls |

### 13.1. Point-in-Time Recovery (PITR)

A PostgreSQL workflow can combine a **base backup** and **WAL archive** to restore to a desired point:

~~~text
Base backup at 01:00
       |
       +--- WAL archive 01:00 ... 01:30 ... 02:00
                                         |
                           Can choose a recovery target
                           within available continuous WAL
~~~

WAL alone is not an independent full copy of all data. The base backup forms the foundation, and WAL records advance that base to the target; missing a critical WAL segment in the chain can block PITR.

### 13.2. RPO and RTO

- **RPO (Recovery Point Objective):** maximum data loss accepted by the business after an incident, e.g., at most a few minutes of changes.
- **RTO (Recovery Time Objective):** target maximum time to restore service.

WAL is part of the answer, yet **RPO/RTO depend on the whole architecture**: backups, archiving, replication, shared fault domains, restore speed, WAL replay volume, failover procedures, and operational readiness. Never conclude "WAL is on, so RPO = 0 and RTO = 0."

### 13.3. Do Not Manage WAL by Manual Deletion

WAL segments may be needed for crash recovery, archiving, replication slots, or lagging standbys. If the WAL directory grows rapidly, diagnose root causes such as failing archiving, stale replication slots holding WAL, checkpoints, replication lag, or increased write load. **Deleting files managed by PostgreSQL directly can destroy recoverability.** Use official DBMS tools and procedures, assessing impact before acting.

## 14. WAL and Connection Error Handling in Java Applications

WAL ensures database recoverability, but cannot ensure a Java client always knows **whether `COMMIT` succeeded**. Two event sequences can produce the exact same application-side error:

~~~text
Case A:
  Java sends COMMIT -> connection drops -> DB did not commit

Case B:
  Java sends COMMIT -> DB flushes WAL -> COMMIT succeeds
  -> response lost -> Java receives connection error
~~~

After receiving a network error, the application cannot distinguish Case A from Case B using the exception alone. Automatically rerunning a points credit, debit, or order creation can execute it **twice**.

Required business-layer solution:

1. Attach a stable **`request_id`** to each meaningful business operation.
2. Enforce a **`UNIQUE` constraint** on the appropriate identifier scope, e.g., `(tenant_id, request_id)`.
3. Record the request outcome and data changes in the **same transaction**.
4. On timeout/ambiguous commit status, a new connection can **reconcile `request_id`** and decide whether to return the existing result or retry safely.
5. If a request with the same `request_id` carries a different payload from the original, report a conflict or handle per policy—never treat it as the same request.

In Java JDBC, transaction boundaries should be explicit:

~~~java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class PaymentRepository {
    private final DataSource dataSource;

    public PaymentRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void recordPayment(long paymentId, long amount) throws SQLException {
        if (amount <= 0) {
            throw new IllegalArgumentException("amount must be positive");
        }

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement statement = connection.prepareStatement(
                    """
                    INSERT INTO payments(payment_id, amount)
                    VALUES (?, ?)
                    """)) {
                statement.setLong(1, paymentId);
                statement.setLong(2, amount);
                statement.executeUpdate();
                connection.commit();
            } catch (SQLException | RuntimeException failure) {
                try {
                    connection.rollback();
                } catch (SQLException rollbackFailure) {
                    failure.addSuppressed(rollbackFailure);
                }
                throw failure;
            }
        }
    }
}
~~~

The example **only illustrates the transaction boundary**, assuming the **`payments`** table exists and **`payment_id`** is a unique key. It does not implement full idempotency, post-ambiguous-commit reconciliation, or payment business validations. If an error occurs inside **`connection.commit()`**, attempting to roll back may fail or cannot undo a commit the server already executed. Thus the orchestration layer still needs a **request identifier and state check over a new connection** before retrying.

With Spring **`@Transactional`**, the transaction manager handles commit/rollback across participating repositories sharing the resource. When a method returns successfully yet the HTTP response is lost, the client can still resend the request. **`@Transactional` does not automatically provide API-level exactly-once semantics**, nor does it replace request identifiers.

## 15. When WAL Suffices and When Other Mechanisms Are Required

| Requirement | Does WAL help? | What else is needed? |
| --- | --- | --- |
| Recovering from DB process crash | Yes, together with checkpoints and recovery | Proper flush config, reliable storage, restart testing |
| Not losing newly committed transactions on local crash | Yes, with proper synchronous commit settings | `fsync` and storage honoring guarantees |
| Not losing data if entire disk/server fails | Local WAL alone is insufficient | Off-site backups, replicas, or proper WAL archiving |
| Not losing data due to accidental deletion of committed rows | Local WAL does not auto-undo after commit | Backups/PITR or controlled business recovery |
| Not charging twice when client retries | No | Idempotency keys, unique constraints, reconciliation |
| DB and message broker succeeding together | No with a single local transaction | Transactional outbox or appropriate coordination |
| Immediately reading latest results on a read replica | Not automatically guaranteed | Choose read consistency, monitor replication lag |
| Preventing sensitive data leaks from WAL/backup files | No | Access controls, encryption, key management, and data lifecycle |

WAL is also a recovery source that can contain sensitive data at the storage level. Securing backups, archives, and WAL storage locations must be treated as part of data security, not solely a performance concern.

## 16. Performance, Capacity, and Signals to Monitor

Generating and flushing WAL consumes write bandwidth, CPU, storage I/O, and commit time. Common symptoms:

- **High commit latency:** may stem from slow WAL flushes, `fsync`, I/O contention, tiny transactions committing continuously, or waiting on synchronous standbys; measure before concluding.
- **Spikes in `wal_bytes`:** may stem from bulk updates, index creation, bulk loads, heavy post-checkpoint full-page images, or workload shifts.
- **WAL segments not recycled as expected:** may stem from archiving, replication slots, lagging standbys, checkpoints, or WAL retention mechanisms.
- **Longer recovery times:** may relate to WAL volume needing replay, device speed, pending changes to restore, and checkpoint settings.
- **Peak-hour I/O spikes:** may occur when checkpoints, dirty data-page flushes, and WAL pressure compete for the same device.

Reliable troubleshooting workflow:

1. Record the incident or SLO: commit p95/p99, timeout rates, startup recovery duration, WAL generated per minute.
2. Correlate DB metrics with OS and storage: IOPS, write latency, capacity, flush performance, storage errors.
3. Separate **WAL generation**, **WAL write/flush**, **data-page writes**, **archiving**, and **replication lag**; a single metric never tells the full story.
4. Inspect application patterns: overly long transactions, overly tiny batches, redundant updates, unnecessary indexes, or external work inside transactions.
5. Change durability settings only after defining acceptable data loss, measuring impact, and establishing a clear configuration rollback plan.

**WAL should not be treated as an application log to print every SQL statement.** To observe business behavior, use metrics, tracing, controlled query logging, and appropriate audits; reading/decoding WAL requires specialized tools and privileges.

## 17. Crash Scenario Analysis Practice

Consider a WAL-recoverable database. Suppose transaction T1 writes a row and commits, but the related data page has not been written to file. In another transaction T2, a row is updated and the DB crashes before T2 commits.

~~~text
Durable WAL:
  T1: UPDATE record
  T1: COMMIT
  T2: UPDATE record
  (no durable COMMIT for T2)

Data files:
  Some pages caught up to WAL, some pages remain older
~~~

The DBMS must:

- Restore necessary changes so committed transaction T1’s state is preserved.
- Prevent uncommitted T2 results from becoming valid data after recovery.
- Restore storage structural integrity even though data pages were written at different times.

In PostgreSQL, WAL redo, transaction statuses, and MVCC work together to achieve these goals. Do not assume recovery re-executes the two original SQL `UPDATE` statements or reruns Java logic. **DB-level physical recovery is not re-invoking business APIs.**

During hands-on study, you can compare **LSNs, WAL statistics, commit times, and query results** in an authorized test environment. Never disable `fsync`, pull power, or delete WAL in an environment holding important data merely to reproduce a scenario.

## 18. Common Misconceptions

| Misconception | Correct understanding |
| --- | --- |
| “`COMMIT` must write all data pages to disk.” | Normally WAL can be flushed sufficiently first and data pages written later |
| “Having a WAL record in RAM means it is durable.” | Must distinguish WAL buffer, write, and flush to durable storage |
| “WAL only needs to be written when a transaction commits.” | Data pages can be written by uncommitted transactions; corresponding WAL must exist before page flush |
| “WAL means every DB uses the exact same undo algorithm.” | PostgreSQL, InnoDB, and ARIES have different recovery mechanisms |
| “Checkpoints delete all old WAL immediately.” | Retaining/reusing WAL also depends on archiving, slots, replicas, and recovery needs |
| “Local WAL replaces backups.” | Disk loss or accidental deletion of committed data still requires backups/PITR or suitable mechanisms |
| “`synchronous_commit=off` only changes speed, not durability.” | Can lose commits acknowledged to clients if crashing before flush |
| “`fsync=off` is just like asynchronous commit.” | Can cause unrecoverable data corruption on crash |
| “`COMMIT` throwing `SQLException` definitely rolled back.” | Connection can fail after server committed; reconcile via request ID |
| “WAL automatically guarantees request-level exactly-once.” | Requires idempotency and business constraints |
| “Having a synchronous replica means data can never be lost.” | Depends on replication wait points, failover, shared fault domains, and operational policies |
| “With WAL, restore testing is unnecessary.” | Recovery can fail due to missing WAL archives, backups, or misconfiguration |

## 19. Exercises and Suggested Answers

### Exercise 1. Flush Ordering

A data page has been updated to `pageLSN = 500`, yet WAL has only been durably flushed to `LSN = 450`. Can the current version of that data page be written to disk?

**Hint:** **Not yet** under the write-ahead principle; required WAL must first be flushed at least past LSN 500, or the DB must use an equivalent mechanism ensuring recovery info is durable. WAL records sitting solely in memory are insufficient.

### Exercise 2. Commit Succeeded, Data Page Unwritten

T1 modifies page P and commit is acknowledged in durable synchronous mode; immediately afterward the system crashes before P is written to the data file. Why can T1 be recovered?

**Hint:** The required WAL and commit record are already durable; recovery can **redo** the change P had not yet received. There is no need to wait for P to be written before acknowledging commit.

### Exercise 3. Connection Error During Commit

A Java client sends `COMMIT` and receives a network error. Can it conclude the database rolled back and immediately retry the funds transfer?

**Hint:** **No**. The server may have committed and lost the response. A unique request ID, outcome data persisted within the transaction, and state verification before retrying are needed.

### Exercise 4. Enabling `synchronous_commit = off`

A view-counter logging service wants lower latency. Changing **`synchronous_commit`** from `on` to `off` alters which guarantee?

**Hint:** Commit may be acknowledged before the related WAL is durably flushed; power loss/crash can lose recently reported commits. This decision is suitable only when the business accepts losing recent data, has evaluated risks explicitly, and still protects critical operations.

### Exercise 5. Non-Continuous WAL Archive

There is a base backup at 01:00 and WAL archives from 01:00 to 03:00, but a gap exists around 02:00. Can PITR reliably restore to 02:30?

**Hint:** **No**. PITR requires a continuous matching WAL chain from the backup base to the target. A missing segment can block recovery before the desired point.

### Exercise 6. Rapidly Growing WAL

The **`pg_wal`** directory is growing while a standby is disconnected and still holds a replication slot. Should old WAL files be deleted manually?

**Hint:** **No**. WAL may be retained so the standby can catch up; manual deletion risks breaking replication/recovery. Inspect slots, lag, archiving, capacity, and follow official administrative procedures.

### Exercise 7. Comparing Two Mechanisms

One system has local WAL, and the entire server plus disk is destroyed. Another system has a base backup in another region plus sufficient WAL archives. How does recoverability differ?

**Hint:** Local WAL lost alongside the machine cannot help recover when no copy remains. The system with off-site backups and an intact WAL chain can restore from backup and replay WAL up to the supported point.

## 20. Takeaways for Designing Data Durability

**Write-ahead logging** puts durable recovery information ahead of writing corresponding data pages. As a result, a database can **acknowledge a transaction by flushing WAL** per its durability policy and defer writing data pages, while still being able to **redo** after a crash. **Checkpoints** bound recovery work; **full-page images** and storage sync mechanisms address additional page- and device-level hazards.

For Java applications, clearly separate three questions: **can the DB recover after a crash**, **can an acknowledged `COMMIT` be lost under the active configuration**, and **does the client know for sure whether `COMMIT` happened**. WAL helps answer the first two within DBMS and infrastructure guarantees; the third additionally requires **idempotency, reconciliation, and connection-error handling**. When recovery from host loss, accidental deletion, or wide failures is needed, combine WAL with **backups, archiving, replication, and restore drills**, rather than treating one log file as the entire data protection strategy.
