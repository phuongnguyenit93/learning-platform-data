# Data Flowing Through Application Buffers, Operating System, and Storage Devices

## Learning Objectives

After this lesson, learners will be able to:

1. Describe the path of data when a Java application writes and reads through JDBC/ORM, the database, operating system buffers, and storage devices.
2. Distinguish **writing to a buffer**, **sending an SQL statement**, **flush**, **commit**, and **durable write** when failures occur.
3. Explain the role of the **write-ahead log (WAL)**, `fsync`, checkpoints, and crash recovery mechanisms.
4. Identify what can be lost when the Java process, database process, operating system, or disk fails.
5. Design transaction boundaries and handling for uncertain commit outcomes in Java applications.
6. Evaluate the trade-offs between write latency, throughput, data durability guarantees, and backup/recovery costs.

This lesson belongs to the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The goal of the module is to understand how to persist data durably in applications, from schemas, queries, and indexes to transactions, isolation, and concurrency control. Tracing the path of a single write helps learners design Java persistence boundaries, handle connection errors, and make well-founded choices for backup, security, recovery, and performance optimization.

## 1. “Written” Can Have Many Meanings

Suppose an application receives a command to create an order. The developer calls a `saveOrder()` method and receives a return value. Is the order safe if the server loses power?

The answer depends on **which operation completed and which layer acknowledged it**. The following states are not equivalent:

| Observation from the application | What can be concluded with certainty | What remains uncertain |
| --- | --- | --- |
| Java creates an `Order` object in RAM | The data exists in process memory | The DB does not necessarily know about the object |
| ORM `persist()` on an entity | The entity is managed according to the ORM contract | SQL may not have been sent yet; the transaction has not committed |
| ORM `flush()` succeeds | Pending changes to synchronize have been pushed as SQL per the ORM mechanism | The transaction can still roll back |
| JDBC `executeUpdate()` inside a transaction succeeds | The statement was processed by the DB and returned its statement result | This is not the transaction commit |
| JDBC `commit()` returns successfully | The DB acknowledged the commit according to its configuration | Does not by itself guarantee replicas, backups, or survival if the entire disk is lost |
| Data resides in the OS page cache | The operating system is holding the data in RAM | Power loss can lose content not yet pushed down to durable storage |
| The storage stack acknowledged a flush to the device | There is stronger basis to believe data passed through the required buffers | Actual safety still depends on the filesystem, controller, device, and whether they honor flush commands |

**Durability** in ACID is generally understood as: once a transaction is reported as committed successfully, its changes must be able to survive failures **within the scope of guarantees promised by the DBMS and deployment configuration**. It should not be understood as a guarantee of survival regardless of all failures, including loss of all storage media along with backups.

The running examples use **Java 17 + JDBC + PostgreSQL**, while clearly pointing out areas that may differ in MySQL/InnoDB, SQL Server, or other storage systems.

## 2. Map of a Write Operation’s Path

A single write passes through multiple memory regions and software boundaries:

~~~text
  JAVA APPLICATION
  ┌────────────────────────────────────────────┐
  │ Object / persistence context / batch      │
  │ JDBC driver and send buffers               │
  └──────────────────┬─────────────────────────┘
                     │ SQL over network connection / socket
                     ▼
  DATABASE PROCESS
  ┌────────────────────────────────────────────┐
  │ SQL checks, constraints, locks, transaction│
  │                                            │
  │          ┌──────────────┐ ┌─────────────┐ │
  │          │ WAL buffer   │ │ Buffer pool │ │
  │          │ write log    │ │ data pages  │ │
  │          └──────┬───────┘ └──────┬──────┘ │
  └─────────────────┼────────────────┼─────────┘
                    │                │
                    ▼                ▼
  OPERATING SYSTEM / FILESYSTEM
           WAL page cache     Data file page cache
                    │                │
                    ▼                ▼
            Block layer / controller cache
                    │
                    ▼
          SSD / HDD / durable storage per configuration
~~~

This is a **conceptual diagram**, not a description of a single sequential pipeline. In a DBMS with WAL, there are **two related but distinct write paths**:

- The **WAL/redo log** path writes the information needed to recover changes.
- The **data page** path keeps modified page copies in the buffer pool and writes them out to data files when appropriate.

A transaction can be acknowledged as committed once the necessary log records have been made durable **while the corresponding data pages are still in RAM**. Recovery mechanisms use the WAL to replay and complete those changes when the DB starts up after a crash.

Details of buffer pools, WAL, direct I/O, file layouts, and durability vary by engine and configuration. A DBMS may bypass the OS page cache for certain file types or use its own I/O mechanisms; therefore, the diagram should be read as a **model of responsible layers**, not a claim that every byte passes through every single box identically.

### 2.1. Application Layer: Java Memory and Library Buffers

In the application, data can exist as:

- Fields of an object in the Java heap.
- A queue, batch, cache, or buffer organized by the developer.
- An ORM persistence context (for example, JPA/Hibernate).
- Buffers in the driver, socket, or I/O library.

Each layer has its own mechanism to "push data forward." With JPA, calling `persist()` may only place the entity into the persistence context; calling `flush()` requests synchronizing pending changes down to the database via SQL. `flush()` **is not `COMMIT`**: if the transaction rolls back afterward, the executed SQL still does not become a successful transaction.

With JDBC, `PreparedStatement.executeUpdate()` executes SQL within the connection context. When `autoCommit=false`, the statement can succeed while the transaction has not ended. When `autoCommit=true`, JDBC typically manages a commit per statement according to the driver/database contract; however, this automatic behavior should not be used as a reason to omit multi-step transaction requirements.

### 2.2. Database Layer: Buffer Pool and Transaction Log

A DBMS keeps read or modified data pages in memory to avoid unnecessary I/O. For example, PostgreSQL has `shared_buffers`, and InnoDB has the `buffer pool`. When a page in RAM is modified while the data file does not yet reflect all changes, that page is commonly called a **dirty page**.

Writing every dirty page directly to the device on every UPDATE would incur heavy I/O. Therefore, many DBMSs rely on write-ahead logging:

1. Write a description of the recoverable change to the WAL/redo log.
2. Allow dirty pages to remain in memory for a period of time.
3. Enforce the required write ordering between the log and data.
4. Write data pages out to files later, typically via background processes or checkpoints.

Why is this allowed? If new data is not yet in the data file but the WAL is already durable, the DB can **redo** the necessary changes after a failure. This is central to decoupling a **durable commit** from **having every data page already written out to disk**.

### 2.3. Operating System Layer: Page Cache

When a program calls `write()` using buffered I/O, the operating system can copy the content into the **page cache** and return from the call before the storage device receives all the data. From the process’s perspective, the write completed; from a power-loss perspective, content still in memory can be lost.

The operating system has mechanisms to write out dirty pages periodically or under memory pressure. This helps coalesce and order I/O, but creates a window in which data **is present in OS RAM** and **is not yet guaranteed stable on the device**.

On some I/O paths, databases use direct I/O or synchronization options, changing how they interact with the page cache. Even so, it is necessary to clearly identify **which layer has the authority to confirm that data has been flushed**.

### 2.4. Device Layer: Controller Cache and Storage Media

SSDs, HDDs, RAID controllers, or networked storage systems can have their own caches. Some caches lose data on power loss; others have batteries or capacitors for power-loss protection (PLP), or use other durability mechanisms.

A flush command from the operating system is trustworthy only if all underlying layers actually fulfill the corresponding guarantee. A device or controller falsely reporting success, unsafe cache configurations, firmware bugs, remote storage systems, or complete hardware failure can all reduce the level of guarantee.

**Do not infer "it is on disk" just because an application write call returned successfully.** One must understand the contracts of the DBMS, filesystem, driver, controller, and storage infrastructure.

## 3. Write-Ahead Logging: Data Is Protected Before Pages Are Written

**Write-ahead logging (WAL)** is the principle of writing recovery information before the corresponding data pages are durably persisted. PostgreSQL uses WAL; InnoDB uses a redo log with its own rules.

Consider a simple transaction:

~~~sql
BEGIN;

UPDATE accounts
SET balance = balance - 100
WHERE id = 101;

UPDATE accounts
SET balance = balance + 100
WHERE id = 202;

COMMIT;
~~~

With an appropriate logging mechanism, the DBMS does not need to wait until both account pages are written out as final data in the table file before committing. It can protect the necessary information in the WAL, acknowledge the commit once the WAL flush condition is met, and write the dirty pages to data files later.

### 3.1. Minimum Ordering to Understand

~~~text
Time →
UPDATE
  ├─ Modify page/version in database memory
  ├─ Generate required WAL record
  │
COMMIT
  ├─ Write commit record to WAL
  ├─ Flush required WAL per durability configuration
  └─ Return COMMIT success
          |
          |  Dirty pages may still reside in the buffer pool
          v
     Checkpoint / background writer
          |
          v
     Write data pages to device
~~~

With a typical PostgreSQL configuration having `fsync=on` and `synchronous_commit=on`, a local commit is acknowledged after the required WAL has been durably flushed on local storage according to the I/O layer’s guarantee. That **does not mean** all data pages have finished writing.

If the database crashes after `COMMIT` was acknowledged but before data pages are written, it can read the WAL on restart to recover the committed state. If the WAL is gone because the storage drive failed completely, recoverability depends on replicas/backups and storage architecture; WAL on the same lost drive cannot help.

### 3.2. Checkpoints and Why the Log Needs Sufficient Information

A **checkpoint** is a milestone where the DB process organizes flushing the necessary dirty pages to storage, thereby bounding the amount of WAL that must be scanned/replayed on startup after a failure. A checkpoint is not the only time pages are written; the DBMS can also write pages at other times.

If the system suffers a **torn page** (part of a page was written, another part was not), data can be corrupted even if the WAL exists. PostgreSQL uses mechanisms such as `full_page_writes` to support recovering partially written pages in its designed scenarios. These protections should not be disabled merely to reduce write volume without understanding the consequences and failure model.

### 3.3. Confusion About “Data in the Table” State

A new record can be read after commit by appropriate transactions even while its page is still in the DB buffer. What a transaction can see is governed by **MVCC and isolation levels**, whereas survival after a crash is governed by **WAL, flushes, and storage infrastructure**. These are two different questions.

A `SELECT` query returning the new row **does not prove** that the log record has been flushed sufficiently to survive power loss, especially when asynchronous commit configuration is enabled.

## 4. Flush, fsync, Commit: Same Word “Write,” Different Guarantees

### 4.1. Application-Level Flush

In Java, `BufferedOutputStream.flush()` pushes bytes currently held in the library buffer down to the underlying stream. Depending on the stream type, this may only move data to the kernel or through another buffer layer.

With JPA/Hibernate, `EntityManager.flush()` focuses on synchronizing entity state with SQL inside the transaction. It **does not promise** that the data has been committed and will survive power loss.

### 4.2. OS-Level fsync/force

On supported systems, `fsync` requests the operating system to synchronize modified file contents to durable storage per the system’s contract. `fdatasync` typically focuses on data and metadata needed to retrieve that data; details vary by platform. In Java NIO, `FileChannel.force(true)` issues a request to force file updates down to the storage device; for files on remote storage systems, the level of guarantee can depend on configuration and implementation.

Example of writing a file in Java:

~~~java
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class DurableFileExample {
    public static void writeFile(Path path, String content)
            throws Exception {
        ByteBuffer data = StandardCharsets.UTF_8.encode(content);

        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            while (data.hasRemaining()) {
                channel.write(data);
            }

            // Request the storage system to synchronize data and metadata
            // according to the platform and FileChannel contract.
            channel.force(true);
        }
    }
}
~~~

This example demonstrates `force(true)` when writing a file; it **does not** establish an atomic file replacement protocol. If the goal is to update a configuration file without losing the old version on crash, the typical design is to write a temporary file, sync the new file, atomically rename when the filesystem supports it, and sync the containing directory in environments where directory entry updates must be protected. The exact guarantee depends on the OS and filesystem; `force(true)` should not be equated with backups or DB transactions.

### 4.3. Database-Level COMMIT

`COMMIT` marks the end of a transaction and asks the DBMS to execute the transaction system’s commitment. On PostgreSQL with appropriate durability settings, data is acknowledged as committed once the necessary local WAL has been flushed. Another DBMS may use a redo log, journal, or an equivalent mechanism.

This is a stronger operational contract than a Java method flushing a buffer. However, **a successful commit on one node does not automatically guarantee** that every replica has received/applied the data, that the WAL has been archived, that backups have run, or that the storage of an entire datacenter cannot fail.

## 5. Analyzing Failure Scenarios

Suppose the application sends an order-creation command. The table below separates **what was acknowledged** from **a failure occurring afterward**:

| Scenario | Possible observation/consequence | Correct interpretation |
| --- | --- | --- |
| JVM crashes before sending SQL | Unsent objects/batches can be lost | Application RAM is not durable storage |
| SQL ran but transaction has not committed; JVM/connection drops | The transaction may roll back when the DB detects disconnection | Statement success does not equal commit |
| PostgreSQL DB crashes after an acknowledged commit with WAL safely flushed | The DB can redo WAL to recover committed records | Unwritten dirty data pages can still be recovered |
| OS loses power while WAL is only in page cache due to async commit config | Some transactions reported as successful may be lost | Must know the commit acknowledgement mode |
| Device falsely reports flush or both data and WAL are irrecoverably lost | Recovery cannot be guaranteed solely from local WAL | Requires reliable storage design and backups/replicas |
| Client loses network right while `COMMIT` is processing | Client does not know whether the DB committed | **Commit outcome is unknown from the client side** |
| Primary fails before an asynchronous replica receives the data | The replica may lack the latest transactions | Local durability differs from RPO during failover |

In these scenarios, the word "may" reflects dependence on failure timing, configuration, and DBMS. One must not claim a transaction is definitely lost or definitely preserved without knowing the commit point, flush point, and storage state.

### 5.1. Why Disconnection During COMMIT Is a Special Case

Suppose the client sends `COMMIT`, the DB durably writes the WAL and commits, but the response is lost on the network. JDBC throws `SQLException` because the connection closed. **The application cannot infer** that the transaction rolled back: it may have committed successfully.

If the client immediately re-sends the "create order" command as a new request without an idempotency identifier, it can create a duplicate order. A unique business request key and post-error state lookup are required; the rule "on SQLException, retry verbatim" is usually insufficient.

### 5.2. Process Crash Differs from Full-Server Loss

A DB process stopping while the OS and disks remain running differs from sudden power loss. In a process crash, data in the OS page cache may remain intact and the DB can recover accordingly. In a power loss, caches only in RAM can disappear. Therefore, testing a "normal service restart" is not equivalent to testing durability under power loss.

A **failure model** must be defined before claiming durability: does it only cover process crashes, OS crashes, power loss, drive failure, loss of an entire availability zone, or accidental user data deletion?

## 6. PostgreSQL: Which Settings Affect Commit Acknowledgement?

Commonly observed settings include:

~~~sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;
SHOW wal_level;
~~~

General meaning:

| PostgreSQL setting | Role and cautions |
| --- | --- |
| `fsync` | Enables PostgreSQL to ask the OS to sync writes needed for crash safety. `off` can lead to **data loss or unrecoverable corruption** after a crash; do not use for production systems with data to keep |
| `synchronous_commit` | Governs the commit acknowledgement level and waiting for WAL to be written/flushed/replicated, depending on the mode and standby configuration |
| `full_page_writes` | Supports recovery protection against partial data page writes |
| `wal_level` | Amount of WAL information for needs such as recovery, standby, or logical decoding; does not by itself replace `fsync` |

With `fsync=on` and `synchronous_commit=on`, PostgreSQL generally waits for the necessary WAL to be flushed **locally** before reporting commit completion. If synchronous standbys are configured, certain `synchronous_commit` levels also wait on standbys per the corresponding contract.

With `synchronous_commit=off`, PostgreSQL can return commit **before the WAL commit record is durably flushed**. Turning off flush waiting can improve latency, but creates a window of losing recently acknowledged transactions if the server crashes. This does not by itself make transactions non-atomic; it changes the **durability of recent commits near a crash**. Do not use this mode for transactions requiring zero-loss guarantees without a risk analysis.

**Do not treat a single option as the entire guarantee.** Storage infrastructure, standbys, WAL archiving, and failover configurations must also be reviewed. If `fsync` is disabled or the device ignores flushes, setting `synchronous_commit=on` alone is not enough to establish a strong guarantee.

### 6.1. A Transaction Example with Local Acknowledgement

Create a sample orders table in a practice environment:

~~~sql
CREATE TABLE durable_orders (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id    BIGINT NOT NULL,
    request_key  TEXT NOT NULL,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount >= 0),
    created_at   TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE (tenant_id, request_key)
);
~~~

Execution example:

~~~sql
BEGIN;

-- Applies to the current transaction; assumes server fsync
-- and the storage layer are configured to protect durability.
SET LOCAL synchronous_commit = on;

INSERT INTO durable_orders (tenant_id, request_key, total_amount)
VALUES (42, 'checkout-20261122-0001', 750000.00);

COMMIT;
~~~

After receiving a successful `COMMIT` result, the application can treat the transaction as acknowledged by the DB per the verified configuration. **Do not equate** this with a promise that data already appears on every backup replica or will survive if all drives containing both data files and WAL are destroyed.

The `UNIQUE (tenant_id, request_key)` constraint helps design retry handling and ambiguous commit outcomes: two requests with the same key cannot create two rows with the same pair of values. However, the system must also verify that the payload matches the original request and determine the appropriate response when the key already exists.

### 6.2. Measuring Performance While Keeping Durability Guarantees

Useful metrics include:

- `COMMIT` latency p50/p95/p99 under low and high concurrent transactions.
- Transactions per second, WAL bytes generated, and log write/flush rates.
- I/O wait time, checkpoint rate, dirty page counts, and device health.
- Replica lag and WAL archive delay if the architecture uses replication or point-in-time recovery.
- Crash recovery time in test environments and reconciliation results for acknowledged records.

A single fast `INSERT` statement does not prove that durable `COMMIT` is fast under load. Conversely, measuring total transaction time without separating business processing, lock waits, WAL writes, and network time can lead to optimizing the wrong component.

## 7. Why Synchronous Writes Are Often Slower and How to Improve Them Safely

Making data durable can incur **flush latency**: waiting for lower layers to confirm that data has been durably written. If every transaction requires its own separate flush, device latency limits can cap throughput.

**Group commit** allows the DBMS to batch the WAL flushes required for multiple transactions into fewer flush cycles. This mechanism increases throughput under concurrent transactions while maintaining the appropriate guarantee level. Therefore, one should not assume "one transaction equals one individual device write" or "turning off durability is the only way to speed up."

Optimization directions to consider:

1. **Keep transactions short**, reducing external processing and lock waits before committing.
2. **Use appropriate batching** for workloads that can combine multiple writes into one transaction; balance latency, log size, and rollback scope.
3. **Place WAL on storage with stable latency**, checking IOPS and flush characteristics under load; separate log and data if architecture, cost, and operational constraints allow.
4. **Reduce unnecessary writes** from repeated updates, redundant indexes, or suboptimal schema design.
5. **Measure the backup, replica, and recovery paths as well**, since normal write performance is not the sole objective.
6. **Only relax durability guarantees** for regenerable data and when the business has explicitly accepted the data-loss window.

For example, temporary analytics logs may tolerate losing a few seconds of data, whereas payment transactions or accounting ledgers typically require stricter guarantees. Different data classes can use different handling strategies; the decision must stem from RPO and business invariants.

## 8. Java/JDBC: Commit Is a Critical Application Boundary

The example continues using the `durable_orders` table. The goal is to **return order-creation success only after `commit()` has returned successfully**.

~~~java
import java.math.BigDecimal;
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class DurableOrderRepository {
    private final DataSource dataSource;

    public DurableOrderRepository(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public long createOrder(
            long tenantId, String requestKey, BigDecimal totalAmount)
            throws SQLException {

        if (requestKey == null || requestKey.isBlank()) {
            throw new IllegalArgumentException("Missing request key");
        }
        if (totalAmount == null || totalAmount.signum() < 0) {
            throw new IllegalArgumentException("Invalid total amount");
        }

        String sql = """
                INSERT INTO durable_orders
                    (tenant_id, request_key, total_amount)
                VALUES (?, ?, ?)
                RETURNING id
                """;

        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);

            try {
                long id;
                try (PreparedStatement statement =
                             connection.prepareStatement(sql)) {
                    statement.setLong(1, tenantId);
                    statement.setString(2, requestKey);
                    statement.setBigDecimal(3, totalAmount);

                    try (ResultSet rs = statement.executeQuery()) {
                        if (!rs.next()) {
                            throw new SQLException(
                                    "Insert returned no row");
                        }
                        id = rs.getLong("id");
                    }
                }

                connection.commit();
                return id;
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

This is a Java 17 example for PostgreSQL. It intentionally keeps an entire INSERT and COMMIT on **one connection**. The code clarifies the JDBC call path; it does not yet implement full idempotency handling, multi-table order writes, or API orchestration.

Three particularly important points:

- `executeQuery()` retrieves `id` after INSERT, yet **the transaction can still roll back**; thus the return comes after `connection.commit()`.
- If `commit()` throws an error due to network loss, calling `rollback()` in the error branch is a cleanup effort and **does not prove the DB did not commit**. The application must check `request_key` over a new connection and handle the uncertain state.
- If `commit()` succeeds, actual durability guarantees still depend on the DBMS, commit options, filesystem, and devices; Java cannot use `synchronized` or `flush()` to strengthen the database’s guarantee.

### 8.1. Timeout Right at Commit

Suppose the API receives `POST /orders` with idempotency key `checkout-20261122-0001`. The client times out after the server sends COMMIT but before receiving the reply.

Intentional recovery workflow:

1. The client re-sends the request with the **same key and same business payload**.
2. The server uses the key and `tenant_id` to check if a record already exists, or attempts a write using a consistent upsert/unique protocol.
3. If an order exists with matching payload, return the previously created result; if the key exists with a different payload, report a conflict.
4. If not present, attempt a new transaction and return success only after a definite commit outcome.
5. For transactions involving external system calls, add an idempotency/outbox mechanism to prevent duplicate side effects.

A plain UNIQUE column pair is the **foundation** for deduplication, not the entire retry protocol. This example explains why connection errors fall within the scope of persistence and durability design.

### 8.2. In JPA/Spring, Where Do Flush and Commit Happen?

Conceptual example:

~~~java
import jakarta.persistence.EntityManager;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {
    private final EntityManager entityManager;

    public OrderService(EntityManager entityManager) {
        this.entityManager = entityManager;
    }

    @Transactional
    public void create(OrderEntity order) {
        entityManager.persist(order);
        entityManager.flush();

        // A flush command is not equivalent to a committed transaction.
        // The transaction manager handles COMMIT when the method
        // finishes successfully through the transaction management mechanism.
    }
}
~~~

`OrderEntity` is an application-defined entity; this illustrative snippet is not a complete program. In typical Spring configurations, commit is executed by the transaction interceptor **after the proxy-invoked method body completes**. Hence, code running at the end of a `@Transactional` method does not guarantee commit has occurred yet. Emitting external events or returning committed status must be designed to match the true transaction boundary, for example via post-commit transaction synchronization or an outbox.

## 9. Read Path: Multiple Cache Layers and the Meaning of a Cache Hit

Alongside the write path, reading data also involves multiple buffer layers:

~~~text
Java service / ORM 1st-level cache or business cache
            |
            v
      JDBC / SQL SELECT
            |
            v
     DB buffer pool (cached pages read)
            |
            v
     OS page cache (if used by the I/O path)
            |
            v
     Storage device
~~~

A `SELECT` can be answered quickly because the data is already in the DB buffer pool; that says nothing about whether the previous write was durable. Caches serve to **reduce read latency**. Isolation levels/MVCC determine which data version is read. WAL and flush mechanisms serve to **recover data after a crash**.

If there is a cache in the application or another service tier, data inside it can become stale after another transaction commits. This is a **cache consistency/invalidation** issue, which cannot be solved merely by `fsync`. Likewise, being able to read data after a restart must not be used as proof that data would survive total loss of the storage device.

## 10. Durability, Replication, and Backup Are Three Distinct Layers of Protection

A transaction durable on the primary’s disk can still be lost if that disk or datacenter is destroyed. Therefore, distinguish:

| Mechanism | Protects against what scenarios? | Does not by itself solve what scenarios? |
| --- | --- | --- |
| WAL + appropriate local flush | Process/OS crash and power loss within the supported infrastructure model | Total loss of the disk holding both WAL and data; intentional/accidental deletion |
| Asynchronous replication | Provides a standby copy once updates reach the replica | Primary fails before the replica receives recent transactions |
| Synchronous replication | Can reduce risk of losing acknowledged transactions on failover, depending on wait level and failover process | Does not by default protect against accidental deletions that are also replicated, logic bugs, or correlated failures |
| Periodic backup | Recovery from historical copies after failures or accidental deletion | Changes after the latest backup if there is no WAL/binlog to replay |
| Point-in-time recovery (PITR) | Recovery to a specific point in time with matching backup and WAL sequence | Useless if backups/WAL are missing or restore capability has not been tested |

In PostgreSQL, `synchronous_commit` levels such as `remote_write`, `on`, and `remote_apply` have different wait points when using synchronous standbys. Whether a replica has received the log, flushed the log, or applied it and made it ready for queries are three different states. One must inspect `synchronous_standby_names`, standby counts, and promotion/failover procedures before claiming a system-wide RPO.

To quantify recovery objectives:

- **RPO (Recovery Point Objective):** the maximum acceptable data loss to the business, typically expressed as a time interval or set of unpreserved changes.
- **RTO (Recovery Time Objective):** the maximum acceptable time to restore service.

An RPO of zero for a given failure class is feasible only when the architecture and failover process genuinely ensure no acknowledged commits are lost within **the scope of that failure class**. Having `synchronous_commit=on` on a single primary does not by itself prove RPO = 0 if a hard drive fails.

### 10.1. Sensitive Data Appears Across Many Layers

Table pages, WAL, temporary files, caches, replicas, and backups can all contain sensitive business data. Encryption and access control must cover the entire data lifecycle: transport, data files, WAL, replicas, backups, encryption keys, and data destruction processes. Deleting a row in a table does not immediately erase every byte copy in the WAL or backups.

## 11. Practice: Observing State and Mapping Guarantees

### 11.1. Preparing Observation Without Changing Dangerous Settings

On a PostgreSQL instance used for practice, read:

~~~sql
SHOW fsync;
SHOW synchronous_commit;
SHOW full_page_writes;

SELECT now() AS observed_at,
       pg_current_wal_lsn() AS wal_position;
~~~

`pg_current_wal_lsn()` returns the current log position; it does not by itself prove all WAL up to that position has been flushed to disk and is not sole proof of durability. To measure WAL volume over time, one can monitor WAL statistics appropriate to the PostgreSQL version combined with OS I/O monitoring tools.

Run the sample order-creation transaction using the SQL from Section 6. After committing, query:

~~~sql
SELECT id, tenant_id, request_key, total_amount, created_at
FROM durable_orders
WHERE tenant_id = 42
  AND request_key = 'checkout-20261122-0001';
~~~

The returned row proves the record **is currently queryable** under that connection and snapshot; it is not yet a power-loss test. Never test durability by forcibly powering off a production machine.

### 11.2. Designing Controlled Fault Injection

In a disposable/staging environment, the engineering team can prepare a test suite:

1. Write a list of unique `request_key` values and mark them "acknowledged" only after the client receives a successful `COMMIT`.
2. Inject failures at planned points: before sending SQL, after SQL before COMMIT, while waiting for COMMIT, and after COMMIT.
3. Start the DB or related processes using procedures supported by the test environment.
4. Use a new connection to look up each key and classify: committed, rolled back, or **client uncertain of outcome**.
5. Reconcile acknowledged transactions against expected guarantees; measure recovery time and inspect DB logs.
6. Practice backup/PITR restoration and verify RPO and RTO separately for disk-loss or node-loss scenarios.

Restarting the DB via a normal service stop may flush pages and close files cleanly; it **does not simulate a power-loss crash**. Proving guarantees under power loss requires appropriate fault-injection mechanisms and coordination with operations on test infrastructure.

### 11.3. Analysis Table for an Order Creation Request

Assume an API has three milestones:

~~~text
A. ORM persist() / JDBC executeUpdate()
B. DB receives COMMIT and records information in the log
C. DB returns COMMIT success to the client
~~~

Answer the following:

- JVM crashes between A and B: is it valid to return "order is durable"?
- Database crashes after C before all data pages are written: why can the WAL help?
- Network timeout between B and C: what can the server do to know whether the request committed?
- Loss of both local data files and WAL after C: what other protection layer is needed?

**Suggested answers:** Commit is not yet acknowledged at milestone A; after C, the WAL has been flushed per appropriate settings so recovery can redo; on timeout between B and C, check using the idempotency key over a new connection; when all local storage media are lost, rely on replicas/backups and RPO policies.

## 12. Common Misconceptions

**“Seeing JDBC return an updated row count means it is safe after power loss.”** If the transaction has not committed, it can still roll back. Commit durability also depends on DB and storage settings.

**“Calling `EntityManager.flush()` is a durable write.”** Flush synchronizes ORM state with SQL; the transaction can still fail or roll back.

**“When the DB returns COMMIT, all data pages are on the SSD.”** With WAL, the DB can acknowledge commit once the required log is durable, while data pages are written later and recovered via redo if needed.

**“`write()` or `BufferedOutputStream.flush()` is the same as `fsync()`.”** These operations push buffers at different levels and carry different guarantees.

**“Simply enabling `synchronous_commit=on` means data can never be lost.”** Guarantees also depend on `fsync`, devices, replication, backups, and the failure model.

**“If `commit()` throws an exception, it definitely rolled back.”** Losing connection while receiving the commit reply can leave the client uncertain whether the transaction committed.

**“Replication is backup.”** Replicas normally replicate changes, including accidental deletions; historical backups and restores serve a different role.

**“Data visible to `SELECT` is data flushed to the device.”** Visibility, cache hits, and durability are independent concepts.

## 13. Applied Exercises

**Exercise 1 — Trace the write path.** Draw the two branches from the PostgreSQL buffer pool and WAL buffer down through the OS and onto the device. Mark where `COMMIT` success can be returned before data pages are written. Explain what benefit each buffer layer provides and what risk it creates on power loss.

**Exercise 2 — Which claim holds?** A developer calls `entityManager.persist(order)`, `entityManager.flush()`, sends an "order succeeded" email, and then the transaction rolls back due to a UNIQUE error in a later statement. Explain the DB and email states. Propose using an outbox or post-commit notification mechanism.

**Exercise 3 — Lost COMMIT response.** A client with idempotency key `k-731` times out right at commit. Propose a per-tenant UNIQUE schema and a state-lookup algorithm before retrying. Explain why calling `INSERT` again with a new request key can create a duplicate order.

**Exercise 4 — Analyze RPO requirements.** A payment-recording system targets zero loss of acknowledged commits even if a storage node fails. Is primary-only WAL sufficient? Which replication type, wait level, failover policy, backups, and restore tests should be considered? Specify which failure classes are covered.

**Exercise 5 — Measure performance trade-offs.** On a test system, compare p95 `COMMIT`, WAL throughput, I/O latency, and crash recovery outcomes under configurations approved by operations. Avoid using production to test changing `fsync` or forcing power loss. Evaluate against RPO/RTO targets and recovery costs, not throughput alone.

## Takeaways

Durable data passes through **multiple buffer layers**: objects and ORM/JDBC in Java, database memory, OS page cache, and physical storage layers. **Application flushes, statement execution, COMMIT, and durable flushes are not the same event.** With PostgreSQL using WAL and safe settings, commit can be acknowledged once the required log is durable, even while data pages remain in RAM; WAL enables crash recovery.

Designing Java persistence requires placing business confirmation boundaries after commit, handling uncertain states on disconnection with idempotency, and combining WAL, storage devices, replication, backups, and restore drills aligned with the failure model and RPO/RTO requirements.
