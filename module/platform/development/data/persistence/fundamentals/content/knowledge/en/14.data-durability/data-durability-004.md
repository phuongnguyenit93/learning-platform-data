# Synchronizing Data to Devices and Infrastructure Guarantee Limits

In the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, we explore what actually happens between the moment a Java application calls a write function and the moment data can be recovered after a failure. A successful `write()` call, a `COMMIT`ted transaction, or a replica having received data each carry different meanings. Designing a reliable persistence layer requires understanding **buffer layers**, **device synchronization mechanisms**, **database commit boundaries**, and **failures that exceed the guarantees of a single device**.

The goal of this lesson is to answer four practical questions: *Where is data located when the write call returns? What action instructs the operating system to store data durably? Under what conditions does the database acknowledge a commit? If a device, server, or entire deployment zone fails, what remains to recover?*

## 1. Data Durability Is a Scoped Guarantee

In ACID, **Durability** means: once a database acknowledges that a transaction has committed successfully, that transaction’s changes must survive **the failure types that the system and its configuration promise to withstand**.

This does **not** mean every `write()` statement hit disk, every replica holds the newest data, or data cannot be lost in any disaster.

For example, a customer completes payment and the API returns "Order recorded." Shortly afterward, the database process stops abruptly. If the system acknowledged commit under an appropriate durable storage mode, the order record should recover when the database restarts. However, if the entire storage system is destroyed without replicas or backups, a single device alone cannot guarantee data survival.

These concepts must be distinguished:

| Concept | What is guaranteed or requested | What **cannot** yet be concluded |
| --- | --- | --- |
| **Writing to an application buffer** | Bytes were copied into a buffer managed by the application/library. | That the operating system or device has seen the data. |
| **Write call returns success** | Some number of bytes were passed to the next I/O layer per the API contract. | That bytes are durably saved on the device. |
| **Buffered stream `flush()`** | Requests pushing buffered data down to the underlying stream. | That OS or device caches have been durably synced. |
| **`fsync`/`fdatasync` or equivalent** | Requests the OS to sync file changes down to storage per the platform contract. | Whether the device actually honors the command, or whether data survives losing the whole device. |
| **Database `COMMIT` succeeds in synchronous mode** | The database acknowledges per the configured WAL/log and synchronization policy. | That all replicas, backups, or external applications are updated. |
| **Synced to replicas/backups** | One or more additional data copies are held elsewhere per a specific policy. | That loss from accidental deletion, logical corruption, or shared failures can never occur. |

Therefore, any claim that "data is safe" must be paired with a **failure model** and **success acknowledgement conditions**.

## 2. Which Layers Does a Byte Pass Through Before Being Stored?

When Java writes a file or sends SQL to a database, data typically traverses multiple layers. A simplified diagram for local file I/O:

```text
Java Application
    │
    ▼
Application/library buffer (if any)
    │  buffer flush()
    ▼
Write system call (write/pwrite or equivalent)
    │
    ▼
Operating system page cache ──────► May be written back later in background
    │
    │  fsync / fdatasync / FileChannel.force(...)
    ▼
Filesystem and block I/O layer
    │
    ▼
Storage controller / device cache
    │  flush / FUA / power-loss protection, if supported
    ▼
Non-volatile storage medium (retains data across power loss)
    (NAND flash, magnetic platter, or equivalent durable media)
```

Each layer can **acknowledge receipt of data** before the layer below writes it durably. For instance, a file write call on common operating systems can return as soon as data enters the **RAM page cache**. Physical writing happens later according to kernel policy.

Key layers to understand:

- **Java buffers:** `BufferedOutputStream`, `BufferedWriter`, and libraries can keep data in process memory. If the process dies before pushing the buffer, data may never reach the OS.
- **OS page cache:** speeds up reads/writes using RAM. On server power loss or kernel crash, data sitting solely in RAM can vanish.
- **Filesystem:** manages data blocks and metadata such as filenames, sizes, and block locations; may use journaling or copy-on-write to keep structure consistent.
- **Device cache:** SSDs, HDDs, or RAID controllers may use write caches; behavior on power loss depends on hardware, firmware, and whether the device supports power-loss protection.
- **Remote storage:** network filesystems, SANs, cloud block volumes, or distributed storage add transport and acknowledgement steps. What "write finished" means depends on the service’s contract and settings, and cannot be inferred from Java source code.

These mechanisms serve performance, but also create a **time window where the application considers data written while it would not yet survive certain failures**.

## 3. How Do `flush()`, `close()`, `fsync()`, and `force()` Differ?

This is the most common source of confusion when implementing custom storage or file handling in Java.

### 3.1. `flush()` Only Pushes the Buffer Owned by That Layer

Example:

```java
try (var writer = java.nio.file.Files.newBufferedWriter(path)) {
    writer.write("order=123,status=PAID");
    writer.flush();
}
```

`writer.flush()` requests that characters currently in `writer`’s buffer be passed to the underlying stream. It **is not** a request to sync OS caches to a durable device. `close()` usually performs stream flush/cleanup steps, yet a normal file close **is not synonymous** with `fsync`.

Similarly, `Files.writeString(...)` or `Files.write(...)` succeeding indicates the write executed per the API contract, **not by default a power-loss survival contract**.

### 3.2. `fsync` and `fdatasync` Are OS-Level Synchronization Requests

On POSIX-like operating systems:

- **`fsync(fd)`:** requests synchronizing file contents and associated metadata per the OS contract.
- **`fdatasync(fd)`:** focuses on contents and metadata necessary to retrieve those contents accurately (such as file size when extended), potentially skipping some other metadata.

Both can be expensive calls because they wait for required I/O operations. They still rely on the filesystem, driver, hardware, or storage service **faithfully executing** the request.

Syncing **a file** does not necessarily sync the **directory entry** holding that filename. When creating a new file or renaming, path durability may require syncing the parent directory; feasibility and semantics vary by platform.

### 3.3. Java Provides `FileChannel.force(...)` and `FileDescriptor.sync()`

Java NIO can request file synchronization via `FileChannel.force(boolean metaData)`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class DurableFileWriter {
    public static void appendRecord(Path file, String record) throws IOException {
        byte[] bytes = (record + "\n").getBytes(StandardCharsets.UTF_8);

        try (FileChannel channel = FileChannel.open(
                file,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.APPEND)) {

            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer); // Do not assume a single write writes the entire buffer.
            }

            channel.force(true); // Request persisting file data and metadata.
        }
    }
}
```

Under Java’s contract, the meaning of `force(...)` depends on device type: for files on a **local storage device**, the call requests synchronizing file changes to that device; on some non-local filesystems, guarantees may differ. Passing `true` requests both data and metadata; `false` requires only file data within the API contract’s scope.

Crucially, **wait for `force(...)` to complete before acknowledging an operation requiring durability as successful**. If it throws an exception, durable persistence cannot be reported.

However, the example above **is not yet a complete transactional log system**:

1. If multiple processes write concurrently, suitable coordination/locking must be designed; do not assume each application record is written atomically.
2. A record can be partially written if the process or server fails before sync. On read-back, complete records must be identifiable (e.g., via length, checksum, sequence number).
3. If the file was **newly created**, durable survival of the filename also depends on directory entry synchronization and filesystem semantics.
4. Keeping multiple related files consistent with one another requires a transaction or journal protocol, not merely calling `force(true)` on each file.

Java also provides `FileDescriptor.sync()` in related I/O APIs. Choose the mechanism matching the I/O classes the application uses; avoid mistakenly calling `flush()` on a Java stream object and assuming the device was synced.

### 3.4. Quick Reference Table

| Call/operation | Primary effect | Enough on its own to claim power-loss survival? |
| --- | --- | --- |
| `BufferedOutputStream.flush()` | Pushes Java buffer to underlying stream. | **No**. |
| `OutputStream.close()` | Closes stream and usually flushes its buffer. | **Not by default**. |
| `Files.write(...)` | Writes contents per file API and returns when call completes. | **Not by default**. |
| `FileChannel.force(false)` | Requests syncing file data per API contract. | Can protect data within device/filesystem scope; **does not cover all metadata and paths**. |
| `FileChannel.force(true)` | Requests syncing file data and metadata. | **Stronger**, still depends on infrastructure and may need directory sync. |
| DB `COMMIT` | Finalizes transaction per DB configuration. | Depends on WAL/log, sync mode, replication, and acknowledgement rules. |

## 4. Modifying or Replacing Files: Correct Data Is Not Enough, the Filename Matters Too

Many applications save configs or snapshots via "write a temporary file then rename." This prevents readers from seeing a half-written file, yet **atomic rename** and **durable rename** are two distinct concepts.

On supported filesystems, a common strategy is:

```text
1. Create temporary file on the same filesystem as the target file
2. Write the entire new content
3. fsync / FileChannel.force(true) the temporary file
4. Rename temporary file to target file using an atomic move mechanism
5. Sync the parent directory per platform mechanism (when needed and supported)
6. Acknowledge success only once the durability policy has been met
```

Why are multiple steps needed?

- **Skipping step 3:** the new filename could point to contents not yet durably saved.
- **Skipping step 4 or using non-atomic replacement:** readers could see a truncated file or partial writes.
- **Skipping step 5:** after a failure, the rename/directory entry change might not be guaranteed to survive, even though the new file’s contents were synced.

In Java, `Files.move(source, target, StandardCopyOption.ATOMIC_MOVE)` requests an atomic move **if supported by the filesystem** and may throw `AtomicMoveNotSupportedException`. The semantics of replacing an existing target alongside `ATOMIC_MOVE` are implementation-dependent; explicit handling per OS is necessary rather than assuming every system allows the same combination of options.

**There is no short, purely portable Java snippet** that guarantees the entire temporary file → rename → directory sync chain across all filesystems. For multi-step business data, using a database or a storage library with a tested recovery protocol is usually safer and easier to verify.

## 5. How Do Databases Use WAL to Acknowledge Commits?

A transactional database generally does not need to write **every data page** immediately to the device before returning `COMMIT`. Doing so could make commits very slow. Instead, many DBMSs use **write-ahead logging (WAL)** or an equivalent recovery log mechanism.

Core idea:

1. Before acknowledging commit, the database prepares a **log with sufficient information** to recover the transaction’s changes.
2. The database synchronizes the log to the appropriate milestone per the enabled **durability policy**.
3. The database returns commit success.
4. Data pages can be written to the device **later**; on failure, the recovery process uses the log to restore a valid state.

```text
Transaction updates order
            │
            ▼
Modify in database memory / buffer
            │
            ▼
Write transaction record to WAL / redo log
            │
            ▼
Sync WAL to commit milestone per configuration
            │
            ▼
       Return COMMIT success
            │
            ▼
Data pages written to device on separate schedule
            │
            ▼
On failure: recovery reads log to reconstruct committed state
```

**Write-ahead** means log records needed for recovery must be made durable before the corresponding data page changes are treated as safely stored. Correctness relies on write ordering, checkpoints, page management, and handling partial writes (*torn writes*).

For example, a transaction committed, its commit log is durable, and the `orders` page is still in RAM when the server crashes: upon restart, the database can use the redo log to restore the change. Conversely, if the commit log itself sits only in volatile buffers, occasional data page writes are not enough to promise that a recently acknowledged transaction will always recover properly.

### WAL Is Not the Same as a Filesystem Journal

Filesystem journaling primarily protects the structure and consistency of the **filesystem** after a failure, depending on mode; it does not understand business boundaries such as "debit then credit." A database’s WAL describes sufficient detail for the engine to recover transactions according to its rules.

Thus, saying "the disk uses a journaling filesystem" does not substitute for **database WAL + proper flush policy + recovery**.

### Group Commit to Avoid Syncing Every Transaction Individually

A single device synchronization can take significant time. **Group commit** batches log records from multiple transactions and performs one or a few shared syncs before acknowledging eligible transactions.

Example:

```text
WAL buffer: [T101 commit][T102 commit][T103 commit]
                         │
                         ▼
                     Sync log
                         │
                         ▼
               ACK T101, T102, T103
```

As a result, throughput can be higher than giving each transaction its own physical flush. The cost may trade off into slight group-wait latency depending on workload, device, and DBMS implementation. Applications **should not insert `sleep()` inside transactions** to simulate group commit; that mechanism is managed by the database.

## 6. Configuration Points Affecting Commit Promises

Specific parameter names vary across products. The goal when inspecting configuration is to establish: **when the database returns "commit succeeded," how far has the log been synced, and under what policy?**

### PostgreSQL

PostgreSQL uses WAL and has related settings:

- **`fsync`:** controls whether PostgreSQL requests the OS to synchronize relevant records to durable storage. Turning it off removes critical safeguards and can cause data corruption after a crash; never treat it as a default production optimization.
- **`synchronous_commit`:** determines the wait level when acknowledging a transaction commit. In local normal modes, the database waits for the WAL commit to be flushed locally; if synchronous replicas are configured, other wait modes also involve replicas receiving, writing, or applying logs. Setting `off` allows returning success before the WAL commit is flushed, **permitting loss of some recently reported transactions** after a failure.
- **`full_page_writes`:** logs extra page images to assist recovery from incomplete page writes; not merely an option to toggle off to save log space without evaluating the storage stack.

"Enabling `synchronous_commit`" must not be interpreted as having synchronous replicas: **waiting for local flush** and **waiting for another replica** are two different guarantee levels. Replication setup and commit acknowledgement policies must be evaluated together.

### MySQL/InnoDB

For MySQL/InnoDB, commonly evaluated settings include:

- **`innodb_flush_log_at_trx_commit`:** governs when InnoDB writes and flushes the redo log around transactions. Mode `1` is used to require write/flush on every commit per engine mechanics; modes reducing flush frequency can improve performance while increasing the transaction-loss window on OS or power loss.
- **`sync_binlog`:** controls synchronizing the binary log. If the system relies on the binary log for replication or point-in-time recovery, durability of **both the redo log and binary log**—and how the database coordinates them—must be examined.

Do not deduce operational behavior from a single parameter alone. Evaluate MySQL version, redo/binlog settings, runtime environment, filesystem traits, and acknowledgement rules in the actual replication topology.

### Why Optimizing by Disabling Flush Is Risky

Suppose a database returns commit success while the WAL is still in RAM. In the window after the ACK and before device flush, the process may continue writing until the server suddenly loses power. After reboot, transactions reported as successful during that window **may be gone**. This is a **durability-versus-throughput/latency trade-off**, requiring an explicit RPO requirement and design-level sign-off.

One cannot invoke "we have backups" to casually accept losing commits: backups may be minutes or hours old and **do not make an acknowledged transaction durable at the moment of acknowledgement**.

## 7. Infrastructure Limits: Devices May Fail to Keep Promises

Even when an application calls `fsync` successfully, guarantee coverage still depends on lower layers. Different storage systems have vastly different fault tolerances.

| Layer or component | Points to verify | Risk if assumed wrongly |
| --- | --- | --- |
| **HDD/SSD drive** | Does the device honor flushes, cache flush/FUA, and power-loss protection? | Writes in volatile cache lost on power failure; firmware bugs cause loss/corruption. |
| **Flash SSD** | Is there suitable power-loss protection for both data and FTL mapping metadata? | Power loss during mapping/flash updates can cause data loss or corruption. |
| **RAID controller** | Is write-back cache protected by battery/capacitor? Are flushes passed down properly? | Controller reports write done while data sits in volatile cache. |
| **Filesystem** | Journaling/COW mode, write ordering, sync and atomic rename support? | File contents or filenames not durably saved as the application expects. |
| **VM/container** | Is the disk a persistent volume or ephemeral storage? Does the host pass flush commands properly? | Recreating/deleting instance loses data, or sync guarantees are weakened. |
| **Network filesystem/SAN** | Does the server commit data to durable drives before ACKing? What do protocol and mount options guarantee? | Client gets ACK before remote server stores durably. |
| **Cloud block storage** | Provider durability contract, fault zones, snapshots, replication, and flush behavior? | Confusing single-host/drive protection with zone-loss or accidental-delete protection. |

**Power-loss protection (PLP)** on an SSD or controller typically preserves buffered data during sudden power loss, yet you must check what the vendor guarantees: ACKed data, mapping metadata, protection scope, and reliability over device lifespan.

**UPS** units can keep servers running long enough for graceful shutdowns on grid outages, but do not protect against every scenario: internal power cables unplugged, controller failure, kernel panic, firmware bugs, natural disasters, or destruction of the storage array. UPS and PLP SSDs are **risk-reduction layers**, not replacements for backups and recovery processes.

**RAID is not backup.** RAID can improve disk-fault tolerance and availability per configuration, yet it replicates accidental deletions or malicious encryption. A shared storage array can also suffer correlated failures or deletion under the same administrative credentials.

## 8. Distinguishing Failure Classes to Understand Real Guarantees

An accurate statement about durability must specify the **failure class** considered:

| Failure | If data is only in volatile buffers | If WAL is durably saved and storage honors its contract | What else is needed? |
| --- | --- | --- | --- |
| **Java process dies** | Unflushed Java buffers can be lost. | Data synced to files or DB commits per policy usually remain. | Log format able to recover partial records, resource management. |
| **Database process crash** | Uncommitted transactions may roll back; unflushed WAL can be lost. | Recovery can restore committed transactions per policy. | WAL, checkpoints, recovery testing. |
| **Kernel panic / sudden reboot** | Unsynced page cache can be lost. | Synced WAL/files have a basis for recovery per lower-layer guarantees. | Verify flush modes and filesystem. |
| **Full machine power loss** | Volatile RAM/controller caches can be lost. | Only devices honoring flushes with proper protection uphold the promise. | PLP, UPS, appropriate testing, reliable storage. |
| **Single storage device failure** | All data on that device can be lost. | WAL/files are also lost if stored solely on the failed device. | Redundancy, replicas, offsite backups. |
| **Entire site/region loss** | Data at that site is lost. | Local sync cannot save data lost alongside the site. | Replicas/backups in independent fault domains. |
| **Accidental delete or bad migration** | Wrong changes may be completely synced. | Durability preserves logical errors too. | Point-in-time backups, access controls, and audits. |

A system can be durable against **process crashes** without being durable against **power loss**, or survive **a single server failure** without surviving **an entire deployment zone outage**. When choosing a persistence architecture, explicitly state which failure classes must be tolerated.

## 9. Single-Machine Sync Differs from Replication and Backups

When a database transaction commits successfully on the primary node, multiple milestones can exist:

```text
Primary writes WAL
       │
       ├─ WAL flushed locally
       │
       ├─ Replica receives log records over network
       │
       ├─ Replica writes log into its storage stack
       │
       ├─ Replica syncs log durably
       │
       └─ Replica replays/applies changes for queries
```

**Receive**, **write**, **flush**, and **apply** milestones are not synonymous. Synchronous commit policies may require one or more milestones across one or more replicas, depending on the database and settings.

### Asynchronous Replication

In **asynchronous replication**, the primary can acknowledge commit **before** the replica receives the new record. If the primary is permanently lost right after commit and the system promotes a lagging replica, some ACKed transactions may **not appear** on the new primary.

This is **data loss on failover**, even though the transaction on the primary was properly acknowledged under *local* durability. Assessing this risk requires monitoring **replication lag** and whether the old primary remains accessible.

### Synchronous Replication

In **synchronous replication**, at least one replica can be required to confirm receiving/durably writing logs up to a given milestone before the primary reports commit. This reduces commit loss risk on single-node failure, at the cost of network overhead, wait latency, and potentially stalled writes if required replicas become unresponsive.

**Synchronous does not always mean the replica has finished applying data for queries.** If the application reads immediately from a replica, understand which wait level is configured and the difference between data **durably saved** versus **visible to queries**.

### Backups and Point-in-Time Recovery

Replication helps availability; **backups** provide recovery after accidental deletions, logical corruption, ransomware, or simultaneous loss of multiple copies. A typical strategy includes:

- Consistent base/full backups via DBMS tools.
- Continuous WAL/binlog or log streams sufficient for **point-in-time recovery (PITR)** to a target timestamp.
- Protecting backups with separate permissions, encryption, retention policies, and independent storage locations.
- **Periodic restore drills**, verifying data and recovery duration; a job reporting "backup succeeded" is insufficient proof of restorability.

### RPO and RTO Must Be Quantified

- **RPO (Recovery Point Objective):** maximum acceptable data loss, typically expressed as a time span. For instance, an RPO of 5 minutes means the organization targets losing no more than roughly 5 minutes of changes in the defined scenario.
- **RTO (Recovery Time Objective):** target maximum duration to bring the service back after a failure.

These two metrics differ: a backup from an hour ago may restore quickly yet still violate a 5-minute RPO; a nearly caught-up replica may keep RPO low while a slow manual failover violates RTO.

## 10. Commit Boundaries for Java Applications

With JDBC, `Connection.commit()` asks the database to conclude the transaction per the server contract and active durability settings. **Returning `1` from `PreparedStatement.executeUpdate()` does not mean the transaction committed**.

Simple example:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class OrderWriter {
    private final DataSource dataSource;

    public OrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createOrder(String requestId, long orderId) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try {
                try (PreparedStatement statement = connection.prepareStatement(
                        "INSERT INTO orders (id, request_id, status) " +
                        "VALUES (?, ?, 'PENDING')")) {
                    statement.setLong(1, orderId);
                    statement.setString(2, requestId);
                    if (statement.executeUpdate() != 1) {
                        throw new SQLException("Failed to insert order");
                    }
                }

                connection.commit(); // Reply OK only after returning successfully.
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
```

The example assumes an `orders` table with a **UNIQUE** constraint on `request_id`. This illustrates transaction boundaries; production programs need write-permission checks, input validation, error-type handling, and idempotency policies.

### The Hardest Error: Not Knowing Whether Commit Succeeded

Consider the sequence:

```text
Application sends COMMIT
        │
Database writes WAL and completes commit
        │
Network connection drops before application receives ACK
        │
Application receives I/O error or timeout
```

Here, the database **may have committed** even though the client caught an exception. If the application automatically re-sends the order creation request as a new transaction, it could create **duplicate orders**, charge twice, or double-decrement inventory.

The solution is to **attach a durable request identifier** such as `request_id` to a business intent and enforce a uniqueness constraint in the DB. When encountering an ambiguous commit outcome, the application must reconcile against a suitably consistent data source (usually the primary or a zero-lag read path), confirm whether the request already has an outcome, and only then decide to retry.

Notes:

1. `rollback()` after a commit error does not prove the transaction did not commit. The connection may be broken or the database may have finalized it.
2. Retrying on **serialization failure/deadlock** differs from retrying after a **lost commit ACK**. The former is known to have rolled back; the latter may require a reconciliation query.
3. Emitting an event post-commit via a separate network call leaves a gap: "committed but event not sent." The **transactional outbox** pattern stores the pending event in the same transaction; a worker retries delivery and consumers must be idempotent.
4. A "server returned 200 OK" response does not automatically guarantee an **external** service finished processing; each system has its own durability and acknowledgement boundaries.

## 11. Designing Different Durability Levels per Data Class

Not all data requires the same synchronization level. What matters is **explicitly defining what is permitted to be lost** and **never advertising guarantees stronger than the chosen configuration**.

| Data type | Common design approach | Rationale |
| --- | --- | --- |
| Orders / transfer ledgers | DB transactions, appropriate WAL flush, idempotency, backup/PITR | Cannot silently lose acknowledged transactions. |
| Critical audit records | Ordered writes, unique IDs, append-restricted storage, independent backups | Requires traceability and evidence recovery. |
| User sessions | May use distributed stores, TTLs, replication per accepted RPO | Can prioritize availability, depending on the app. |
| Recomputable caches | Can tolerate loss on process/server crash | Authoritative source data can be recovered to rebuild the cache. |
| Temporary metrics | Batch or buffer with explicit sample-loss limits | Reduces per-sync cost; prioritizes throughput. |
| File uploads | Storage objects/files with checksums, completion confirmation, backup/versioning per policy | Prevents confirming upload before data is durable or integrity-checked. |

For instance, a shopping cart system might accept losing the latest change in certain situations if product owners explicitly agree. However, a payment system must not adopt that same durability policy merely for lower latency.

When documenting architecture, specify:

- **Confirmation event:** when is the API allowed to report success?
- **Failure model:** must the system survive process crashes, host loss, single-drive failure, or site loss?
- **RPO/RTO:** which target numbers must be met?
- **Storage:** how are WAL/flushes, replicas, backups, and recovery tests configured?
- **Limits:** which data classes may be lost, and which operations have ambiguous outcomes requiring reconciliation?

## 12. Performance: Durable Synchronization Usually Has a Cost

A device synchronization can force the write path to wait for multiple I/O layers to complete. Under workloads with many small transactions, this cost often dominates **tail latency (p95/p99)** and throughput.

Sensible optimization approaches:

1. **Use short transactions and proper boundaries.** Do not hold transactions open while waiting for external APIs, user input, or long network calls.
2. **Let the database perform group commit and WAL optimizations.** Do not disable sync manually just because a benchmark shows lower latency.
3. **Measure realistically:** commit latency, WAL flush wait time, flush counts, throughput, I/O pressure, lock wait time, and replication lag.
4. **Use storage suited for the workload**, with verified flush behavior and power-loss protection, rather than looking solely at advertised sequential write speeds.
5. **Batch data permitted to be lost** per product decision. State explicitly how much data can be lost if the server crashes before flush.
6. **Separate durable data from caches:** do not force non-critical metrics/logs to wait like a monetary transaction.

A proper benchmark must include **throughput, latency, error rate, and post-failure recoverability**. A system that writes faster while losing recently acknowledged transactions may have made the wrong trade-off for business requirements.

### Do Not Confuse Commit Latency with per-Data-Page Speed

WAL lets the database sync one sequential log stream before pushing individual data pages to disk. Thus, expanding caches or tuning checkpoint schedules can help performance, yet safety still hinges on whether **required log records** were durably persisted in the right order before acknowledging commit.

## 13. Testing Durability via Controlled Failures

Recoverability must be **verified**, not inferred from configuration or an app running successfully on a developer’s machine. Testing can be conducted in a controlled staging environment:

### 13.1. Process Crash Scenario

1. Send a request with a unique `request_id`; wait for the API to report commit success.
2. Abruptly stop the database process in a dedicated test environment using a safe, appropriate method.
3. Restart and wait for recovery to complete.
4. Verify acknowledged records remain intact, uncommitted transactions do not appear as committed, and data invariants still hold.

This is a valuable test for recovery and WAL, though it **does not fully simulate host or storage controller power loss**.

### 13.2. Disconnection During Commit Scenario

Drop the application’s connection right around `COMMIT`. This can be simulated using test network proxies/fault layers instead of disrupting live environments. Verify:

- The application recognizes the **uncertain outcome** state.
- Duplicate business actions are not created when `request_id` already committed.
- If no outcome was recorded yet, retry logic completes the action exactly **once**.
- The system logs/records sufficient metrics to reconcile incidents.

### 13.3. Device Loss and Backup Restore Scenario

Test restoring into an **isolated environment**, such as spinning up a new instance from backups and related logs. Verify critical data using business queries or appropriate checksums, then measure **actual RPO/RTO**.

Real power-loss testing, block-layer fault injection, or destructive device tests should only run in controlled, recoverable test environments. Never use the result of killing a process to claim infrastructure definitely survives power loss.

### 13.4. Metrics to Monitor

| Metric | What question does it help answer? |
| --- | --- |
| Commit latency p50/p95/p99 | Is waiting for sync slowing down the business flow? |
| WAL/redo flush time and flush counts | Is the storage layer becoming a bottleneck? |
| I/O errors, filesystem errors, SMART/health signals | Are there signs of device or infrastructure risk? |
| Replication lag and replica status | How far behind the primary is the replica and does it meet failover policy? |
| Timestamp of last successful backup | How recent is the latest available backup? |
| Most recent restore test and completion time | Can the backup be **restored** within the RTO target? |
| Count of ambiguous commit outcomes hit by clients | Do reconciliation/idempotency or connectivity need improvement? |

## 14. Misconceptions to Avoid

| Common belief | Accurate understanding |
| --- | --- |
| “Calling `flush()` puts data on disk.” | `flush()` usually pushes only library-tier buffers, not replacing `fsync`. |
| “Closing a file guarantees power-loss safety.” | `close()` does not automatically mean durable sync on every system. |
| “`fsync` succeeded so data cannot be lost in any disaster.” | The contract also depends on filesystem, devices, and failure model; losing whole devices requires replicas/backups. |
| “WAL must write all data pages to disk before commit.” | WAL allows committing once required logs are durable per policy, while data pages can be written later. |
| “The filesystem has a journal so the DB doesn’t need WAL.” | Filesystem journals and transaction recovery logs cover two different scopes. |
| “RAID or replicas are backups.” | They typically replicate logical errors/accidental deletes; backups must be independent and restorable. |
| “Synchronous replication means replica queries immediately see every change.” | Having received/flushed logs does not necessarily mean replayed and ready for every query. |
| “`executeUpdate() == 1` means the order committed.” | The UPDATE/INSERT may still sit inside an uncommitted transaction. |
| “Client sees timeout on commit so the DB rolled back.” | Commit may have succeeded while the ACK was lost; reconciliation by identifier is needed. |
| “Green backup jobs mean data can be rescued.” | Must test restores and verify RPO/RTO under realistic conditions. |

## 15. Self-Check Questions

**Question 1.** Java calls `BufferedWriter.flush()` and returns HTTP 200. The server immediately loses power. Can the application claim the file content is durable?

**No.** `flush()` pushes Java buffers down to the underlying layer; data may still sit in volatile page caches. Proper synchronization, filesystem/device guarantees, and metadata handling (if creating or renaming files) are required.

**Question 2.** Why can a database return commit success even though the corresponding data page has not been written to the main file?

Because **WAL/redo logs** hold enough recovery information and have been synced to the commit milestone per policy. Upon restart, the database uses the log to restore missing data page changes.

**Question 3.** The primary acknowledges commit and is permanently lost; an asynchronous replica lacks the newly acknowledged transaction. Does this contradict the primary having saved locally durably?

**No.** Durability on **one device/node** and guaranteeing **zero data loss after failover** are two different scopes. Asynchronous replication can lag; stronger guarantees require designing topology and ACK policies accordingly.

**Question 4.** If an application called `FileChannel.force(true)` on a temporary file before `Files.move(..., ATOMIC_MOVE)`, is the new filename guaranteed to exist after any failure?

**Not yet.** Syncing a **file’s** contents/metadata does not automatically sync the **directory entry** after rename. OS/filesystem directory-sync support, semantics, and storage limits must be checked.

**Question 5.** When `Connection.commit()` throws an error due to a broken connection, why must a payment operation not be re-sent immediately?

Because the database may have committed and merely lost the reply. Retrying without idempotency can create duplicate charges. You must look up the transaction via `request_id` and handle ambiguous outcomes through a recoverable workflow.

**Question 6.** Why are two replicas still insufficient to protect against mass accidental deletion?

Because deletes valid to the DBMS are **replicated** to replicas. Independent backups with suitable recovery points and restore testing are what allow recovering state prior to deletion.

## Conclusion

Write calls, buffer flushes, device synchronization, and commit acknowledgements lie at **different guarantee boundaries**. At the file layer, one must understand `flush()`, `FileChannel.force(...)`, directory metadata, and true filesystem/device behavior. At the database layer, one must understand WAL, flush ordering, commit acknowledgement modes, and crash recovery workflows. At the system level, replication, backups/PITR, RPO/RTO, and ambiguous-commit reconciliation must be added.

When designing Java persistence boundaries, start from **the failure classes to tolerate** and **the data permitted to be lost**, then choose synchronization mechanisms, hardware, and acknowledgement policies that can be measured and tested. No single `flush` command or single drive can replace end-to-end durability design from application through infrastructure and recovery procedures.
