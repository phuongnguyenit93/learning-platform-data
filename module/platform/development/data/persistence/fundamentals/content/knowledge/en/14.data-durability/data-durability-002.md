# Distinguishing Write Call Completion from Durable Data

In a Java application, a write command returning successfully **does not necessarily** prove that the data is safe against all failures. A repository method may finish while the transaction has not yet committed. A `COMMIT` statement may be acknowledged by the database after the transaction log has been synced to storage, yet a replica in another datacenter has not received the data. Conversely, sometimes the database has committed successfully while the network drops before the application receives the response, making the outcome **uncertain** from the application’s perspective.

This lesson belongs to the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. Its goal is to clarify the promises that the Java persistence layer can make: from JDBC, transactions, WAL, and disk sync mechanisms to replicas, backups, failover, and recovery. Understanding these milestones accurately allows learners to design writes, handle connection errors, and confirm success in line with business requirements.

> **Key takeaway:** “The write call finished,” “the transaction committed,” “it has been durably written on one machine,” “it has been safely replicated,” and “it can be recovered after a disaster” are distinct states. Each state requires its own mechanism and evidence.

## 1. Learning Objectives

After this lesson, learners will be able to:

- Distinguish the success of a Java/JDBC call from commit and physical durability of data.
- Describe the path from application buffers to the database, WAL, operating system, and storage devices.
- Explain why `fsync`, synchronous commit configuration, replication, and backups affect the scope of guarantees.
- Analyze pre-commit and post-commit failure windows, including lost ACKs.
- Design write APIs with idempotency keys and verification steps when commit state is uncertain.
- Verify durability via configuration queries, controlled crash tests, and recovery drills.
- Place transaction boundaries accurately in JDBC/Spring and communicate operation success precisely to users.

## 2. “Write Succeeded” Has Multiple Meanings

Consider a funds transfer feature. Java invokes a repository to write two entries into PostgreSQL:

~~~java
int affectedRows = jdbcTemplate.update(
    "UPDATE accounts SET balance = balance - ? WHERE id = ?",
    amount, senderId
);
~~~

If `affectedRows` equals 1, it tells you that the `UPDATE` affected one row **within the call’s transaction context**. It does not by itself prove that the open transaction committed, that the counterpart credit to the recipient also succeeded, or that the WAL was flushed to storage.

At least six milestones should be separated:

| Milestone | What can be stated? | What cannot be concluded yet |
|---|---|---|
| **A. Java receives SQL statement result** | The server processed the statement and returned a result per the current protocol | If the transaction is still open, data is uncommitted; outcomes of later statements are unknown |
| **B. Transaction commit acknowledged by database** | The DB recognizes the transaction as committed per current settings | Data is not guaranteed to be on replicas/backups; power-loss durability depends on config and infrastructure |
| **C. Commit log made durable on primary machine** | With properly functioning mechanisms and devices, crash recovery is possible within the guaranteed scope | Does not eliminate machine/device failure or whole-region loss risks |
| **D. Replica receives/writes/flushes/applies changes** | Depending on mode, a copy has reached a specific milestone | Not all replication ACKs imply the same durability level or readiness to serve read queries |
| **E. Backup/snapshot is restorable** | Data resides in a verified recovery point | Does not mean the newest transactions are in the backup |
| **F. Business process complete across services** | Dependent steps such as payment, inventory, and events reached required states | A local DB `COMMIT` does not automatically guarantee this state |

Therefore, method names like `save()`, `flush()`, `executeUpdate()`, or `send()` only describe the **API invoked**. To know the durability point, one must examine the transaction manager, DBMS, configuration, replicas, and failure scope.

### 2.1. Commit, Visibility, and Durability Are Three Different Dimensions

- **Atomicity:** a transaction’s changes are published together or none are published, within the scope of data sources supporting the transaction.
- **Visibility / isolation:** when and under which snapshot other transactions are allowed to see changes.
- **Durability:** once the database acknowledges a commit, whether the data continues to exist after the failure classes the system promises to protect against.

For example, a transaction runs an `UPDATE` without committing yet. That same transaction can read back the new value; other transactions normally do not see the new value under appropriate isolation mechanisms. This difference in *data visibility* does not prove the new value is durable.

Conversely, an asynchronous replica might not yet see a transaction durably committed on the primary. Not seeing it on the replica is an issue of **replication lag or read consistency**, not necessarily a durability failure on the primary.

## 3. Path from a Java Call to Durable Storage

A simplified model for a write-ahead logging (WAL) DBMS:

~~~mermaid
flowchart TD
    A["Java / JDBC<br/>executeUpdate"] --> B["Open DB transaction"]
    B --> C["Modify data pages in memory"]
    C --> D["Generate WAL describing change"]
    D --> E["COMMIT and WAL commit record"]
    E --> F["Write/flush WAL per configuration"]
    F --> G["DB sends commit ACK"]
    G --> H["Java receives result"]
    F --> I["Crash recovery can replay WAL"]
    D -.-> J["Data pages are written to disk later"]
~~~

This diagram is a conceptual model, not a claim that every DBMS shares the exact same internal flow. In WAL-based mechanisms, primary data pages can be written out later; the recovery engine uses the necessary log records to restore committed states.

### 3.1. Application Buffers Are Not Durable Storage

A layer in Java may write data into a library buffer. A stream’s `flush()` typically pushes data from a Java buffer to the underlying layer; that operation **does not by default require the storage device to acknowledge a durable write**.

Even when the operating system’s `write()` returns successfully, data may remain in the OS page cache. If power or the OS fails before proper synchronization, recent data may be lost.

### 3.2. Database Buffers and WAL Have Different Roles

A DBMS typically holds data pages in a buffer pool to reduce I/O cost. On writes, it may dirty pages in memory and generate WAL records before the data pages are actually flushed to disk.

**Write-ahead principle:** logs required for recovery must reach an appropriate durability milestone before modified data pages are written in a way that could break correctness after a crash.

In DBMSs like PostgreSQL, WAL allows recovering committed transactions after a failure even if main data pages were not yet written to the device. If WAL/flush guarantees are omitted, merely seeing modified data pages in cache is insufficient evidence.

### 3.3. write(), flush(), fsync(), and Storage Devices

One can picture an abstract chain:

~~~text
Java Application
    -> library / user-space buffer
    -> operating system / page cache
    -> filesystem and block layer
    -> controller / durable storage device
~~~

Operation names that are easily confused:

| Operation or concept | What does it usually mean? | Limitations |
|---|---|---|
| Java `OutputStream.flush()` | Pushes stream-owned buffers to the underlying layer | Does not automatically equal `fsync` |
| File `write()` completes | OS accepted/requested writing the reported number of bytes | Data may still remain in caches |
| `fsync()`/`fdatasync()` or `FileChannel.force()` | Requests synchronizing changes to the device per API/OS semantics | Safety still depends on filesystem, storage/controller, and hardware honoring the contract |
| DB `COMMIT` | Ends the transaction per the DBMS contract | ACK timing and durability depend on log/commit settings |
| Replica ACK | A replication milestone was acknowledged | “Received,” “written to OS,” “durably flushed,” and “applied” can differ |
| Backup completed | Created a dataset for recovery | Must verify consistency, WAL chain, access permissions, and restore capability |

Even when a program calls `fsync` successfully, one must check whether the device has power-loss-protected write caches, whether the filesystem fulfills the contract, and whether actual restore tests pass. Never equate a syscall with "immune to data loss in all scenarios."

## 4. How Does an SQL Transaction Complete?

Consider an order placement example with two related writes:

~~~sql
BEGIN;

INSERT INTO orders (order_id, customer_id, status)
VALUES ('6bff7a7e-6c2e-4d73-8ca2-93f9f527b009', 101, 'PENDING');

INSERT INTO order_audit (order_id, action)
VALUES ('6bff7a7e-6c2e-4d73-8ca2-93f9f527b009', 'CREATED');

COMMIT;
~~~

Key milestones:

1. `BEGIN` creates the transaction context.
2. The first `INSERT` is acknowledged by the server, while the transaction remains open.
3. The second `INSERT` may succeed or fail; there is no commit result yet.
4. `COMMIT` is the point where the database finalizes its decision on the transaction; receiving a success ACK must be interpreted according to the DBMS’s durability settings.
5. If the connection drops during `COMMIT`, the application may **not know whether the commit happened**. Lookup using a stable business identifier is required.

### 4.1. What If an INSERT Succeeds and the Transaction Later Rolls Back?

The transaction is not committed, so changes inside the transaction do not appear as committed data. An earlier "successful" `INSERT` statement does not mean the user has an order.

### 4.2. What If COMMIT Succeeds and the DB Server Crashes?

If the DB ensured a durable commit log flush and storage honors its contract, the recovery engine is designed to preserve committed transactions across crashes within the guaranteed scope. If the commit mode allows ACKing before the log is made durable, **some recently ACKed transactions near the crash time may be lost**.

### 4.3. What If COMMIT Executed but the Response to Java Was Lost?

From Java’s side, receiving an `SQLException` or timeout does not always distinguish among:

- `COMMIT` was never processed by the DB.
- `COMMIT` was processed, but the DB returned an error before finalizing.
- `COMMIT` was finalized, and the ACK was lost on the network.
- The connection dropped while the result was being sent.

This is an **ambiguous commit outcome**. Do not automatically re-invoke the entire business flow with a new ID, as it may create duplicate records or charge money twice.

## 5. Failure Table: Which Actions Are Durable?

Assume JDBC `autoCommit=false`, the primary DB uses synchronous commit ensuring local WAL flush, and storage honors its contract:

| Failure timing | What can be asserted? | How to handle |
|---|---|---|
| Java has not sent SQL | DB has not received this command | Can retry per business logic |
| SQL ran, but not yet `COMMIT` | Transaction is not published; server will roll back if session aborts | Do not report to user that save succeeded |
| DB crashes during `COMMIT`, outcome unclear | May or may not have committed; client does not know | Re-check state after recovery via business key |
| DB acknowledged `COMMIT`, then only Java process crashes | DB committed; JVM crash does not undo commit | On restart, resume flow based on durable ID/state |
| `COMMIT` flushed WAL durably, DB/OS crashes afterward | Recovery should restore the commit within guaranteed scope | Check startup/recovery, do not replay business logic arbitrarily |
| Commit ACKed before flush due to async config, OS crashes | Some recent commits may be lost | Acceptable only when RPO requirements and risk align |
| Primary permanently lost, only lagging async replica remains | Some primary commits may be missing on the replica | Evaluate replication policy, RPO, and failover |
| Entire storage cluster lost, must restore old backup | Can recover only up to the point in available backups/WAL | Requires backups, off-site storage, and restore drills |

This table does not imply "lost ACK means rollback." **A lost response differs from execution failure**, and must be designed as a distinct state.

## 6. PostgreSQL: `synchronous_commit`, `fsync`, and WAL

PostgreSQL serves as a concrete example to clarify the options. Durability is determined not solely by the DBMS name, but also by operational configuration and storage behavior.

Read the relevant settings:

~~~sql
SHOW fsync;
SHOW synchronous_commit;
SHOW synchronous_standby_names;
SHOW full_page_writes;
SHOW wal_level;
~~~

These are configuration-reading commands. Results must be checked against the PostgreSQL version, actual configuration, and cluster operational documentation.

### 6.1. `fsync` and `full_page_writes`

- **`fsync = on`:** PostgreSQL attempts to ensure required changes are synchronized to the device per the OS/storage contract. Disabling `fsync` can leave the database unable to recover safely after a crash; do not disable it as an arbitrary optimization "trick."
- **`full_page_writes = on`:** supports recovery from partially written data pages (torn pages) by recording necessary information in the WAL, particularly after checkpoints. This is a critical component of crash safety under standard configurations.

Durable committing relies on a chain of conditions: correct WAL mechanisms, proper flushing, hardware genuinely retaining data, and the ability to replay WAL after a crash. No single setting can be isolated from the rest of the system.

### 6.2. `synchronous_commit` Changes the ACK Milestone

Common modes in PostgreSQL:

| Value | Conceptual acknowledgement point | Things to remember |
|---|---|---|
| `off` | May return commit result before the WAL commit record is flushed locally | DB/OS crash can lose some recently ACKed commits; does not automatically imply structural database corruption if remaining safeguards hold |
| `local` | Waits for WAL commit record to be flushed locally | Does not wait for remote flush even if synchronous standbys exist |
| `on` | Waits for local WAL flush and, if synchronous standbys are appropriately configured, waits for the required standby flush milestone | Without an active synchronous standby, do not infer a durable replica copy exists |
| `remote_write` | With an eligible synchronous standby, waits for standby to write WAL to its OS, not necessarily flushed to durable storage | Can protect against standby process crashes in certain cases, but lacks the same protection as remote flush on standby power loss |
| `remote_apply` | With an eligible synchronous standby, waits for standby to apply the commit and make the transaction visible on standby per mode semantics | Increases latency; depends on synchronous standby availability and configuration |

Remote-related modes are meaningful only when synchronous replication is configured and standbys actually participate. The parameter name `synchronous_commit` **does not by itself prove** that replicas exist, that replicas are durable, or that data exists in an independent fault zone.

Under an appropriate default synchronous commit mode, PostgreSQL can acknowledge commit once WAL has been flushed locally; table data pages do not need to be physically written at that instant, since WAL handles crash recovery.

### 6.3. Synchronicity, Performance, and Risk

An application executing many small write transactions can reduce latency by allowing asynchronous commits, since not every transaction waits for the same flush milestone. In return, it accepts a window where recently ACKed commits may be lost if the DB/OS crashes.

Conversely, synchronous replication can increase durability against primary loss if standbys genuinely receive and flush commits as configured, but adds network dependency and dependence on standby availability. When standbys are unavailable, transactions may wait and miss latency targets. This is a decision about **RPO, RTO, topology, and performance**, not just flipping an option to go "faster."

Do not alter durability settings in production without evaluation, approval, and impact measurement. In this lesson, `SHOW` commands are used strictly for observation.

## 7. JDBC: `executeUpdate` Success Differs from Commit Success

Example SQL executed with `autoCommit=false`:

~~~java
public UUID createOrder(DataSource dataSource, UUID orderId, long customerId)
        throws SQLException {
    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);
        try {
            try (PreparedStatement statement = connection.prepareStatement(
                    "INSERT INTO orders(order_id, customer_id, status) " +
                    "VALUES (?, ?, 'PENDING')")) {
                statement.setObject(1, orderId);
                statement.setLong(2, customerId);

                int rows = statement.executeUpdate();
                if (rows != 1) {
                    throw new SQLException("Expected exactly one order row");
                }
                // This is statement success within the transaction.
            }

            connection.commit();
            // From here on, the DB acknowledged commit per current configuration.
            return orderId;
        } catch (SQLException | RuntimeException ex) {
            try {
                connection.rollback(); // Attempt to clean up if transaction is still open.
            } catch (SQLException rollbackFailure) {
                ex.addSuppressed(rollbackFailure);
            }
            throw ex;
        }
    }
}
~~~

Details to note:

- `executeUpdate()` returns the number of rows affected by the **statement**, not certification that all related transactions committed.
- `commit()` is a separate operation; it can also throw an exception.
- If `commit()` throws an error due to lost connection, a subsequent `rollback()` attempt may fail or cannot reverse a commit decision already finalized by the server. **Do not claim "we rolled back, so the order definitely wasn't created"** when the commit outcome is uncertain.
- If `autoCommit=true` is used, JDBC typically commits each statement upon completion per the driver/DB contract. Even so, durability still depends on DB settings and does not imply replication or backup.
- Changes in another database or external API do not participate in this transaction simply because the code sits inside the same Java method.

The example assumes a schema with a UUID `order_id` column and a valid `status`. The code illustrates the handling sequence; production applications must control connection policies, transaction managers, timeouts, idempotency, and business boundaries.

### 7.1. When Commit Outcome Is Unclear: Use a Stable Business Key

If a request times out after the DB might have committed, the client may retry. Do not generate a new `orderId` on every attempt for **the same business request**. Keep a client-provided or stably server-assigned `requestId` and place a UNIQUE constraint:

~~~sql
CREATE TABLE order_requests (
    request_id uuid PRIMARY KEY,
    order_id   uuid NOT NULL UNIQUE,
    status     text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
~~~

Typical flow:

1. Client sends a stable `requestId=R`; server validates the request and checks whether `R` already has an outcome.
2. In one local transaction, write `requestId=R`, the order, and required changes atomically.
3. If returning success, supply the corresponding `orderId`.
4. If disconnected right during commit, before retrying with `requestId=R`, read back state from the authoritative data source once the DB is available.
5. If `R` already has an outcome, return the existing result; if not and no attempt is currently in progress, proceed per a safe retry policy.

**Concurrent attempts carrying the same `requestId`** must be handled, for instance via UNIQUE constraints and post-conflict lookup logic. If outcome storage lives only in Java memory, restarts or multiple instances lose deduplication capability.

Idempotency keys solve the risk of *duplicate business effects* when requests are resent; they do not by themselves make data on the primary more durable against storage failure.

## 8. Spring `@Transactional`: When Has a Method Call Actually Committed?

Service-layer example using the Spring transaction manager:

~~~java
@Service
public class OrderService {
    private final OrderRepository orders;

    public OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public UUID placeOrder(UUID orderId, long customerId) {
        orders.insert(orderId, customerId);
        return orderId; // On return inside the method, the proxy still has to commit.
    }
}
~~~

With a call passing through a transactional proxy and **a new transaction created by the proxy**, the general sequence is:

~~~text
Caller
  |
  v
Spring transaction proxy: BEGIN
  |
  v
OrderService.placeOrder()
  |
  +-- Repository INSERT -> statement succeeds
  |
  +-- Method returns orderId to proxy
  |
  v
Spring transaction proxy: COMMIT
  |
  v
Proxy returns orderId to caller
~~~

If `COMMIT` fails and the transaction manager throws an error, the caller will not necessarily receive a normal return value even though the method body finished running.

**Two important exceptions when reasoning about commit timing:**

1. If the method **joins an existing transaction** under default propagation, it does not commit on its own when exiting. The outer transaction may continue running much longer and eventually roll back.
2. If an internal call uses `this.placeOrder()` within the same bean under typical proxy mechanisms, the annotation may not be applied as intended.

Inspect the actual transaction manager, `DataSource`, and propagation before using a method name or repository log to declare a write durable.

### 8.1. ORM Flush Is Not COMMIT

JPA `EntityManager.flush()` causes pending changes in the persistence context to be synchronized into SQL statements per the ORM mechanism. It **is not equivalent** to a transaction commit call. `INSERT` or `UPDATE` statements issued during flush can still roll back.

Example:

~~~java
@Transactional
public void createOrder(Order order) {
    entityManager.persist(order);
    entityManager.flush();     // SQL may already have been sent.
    validateAdditionalRules(); // On error, the transaction can still roll back.
}
~~~

If logs show SQL `INSERT` executed before `validateAdditionalRules()` threw an exception, that does not prove the data committed. One must observe the transaction outcome orchestrated by the framework.

### 8.2. Do Not Treat Post-Commit Callbacks as a Durable Log

A Spring callback running after commit may be suitable for non-critical tasks, but it usually lives inside the same Java process:

~~~java
@TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
public void sendNotification(OrderCreated event) {
    emailClient.send(event);
}
~~~

If the DB commits and the JVM dies before the callback runs, the email may not be sent. If the email was sent but the response was lost, retrying can cause duplicates. **A DB commit does not automatically make an in-memory callback durable.**

When dependent tasks must execute after commit, the transactional outbox pattern can write the record to emit within the same transaction as the business data; a worker reads the outbox and dispatches with retries/idempotency. However, an outbox solves coordinating **publication intent**, and does not replace WAL/fsync and backups for ensuring database survival.

## 9. File I/O: `write()` and `flush()` Are Insufficient for Critical Data

Not all persistence uses an RDBMS. If a Java application writes configuration files or checkpoints itself, it must also distinguish buffering data from durable persistence.

Minimal example:

~~~java
Path target = Path.of("checkpoint.dat");
byte[] content = checkpointBytes();

try (FileChannel channel = FileChannel.open(
        target,
        StandardOpenOption.CREATE,
        StandardOpenOption.WRITE,
        StandardOpenOption.TRUNCATE_EXISTING)) {
    ByteBuffer buffer = ByteBuffer.wrap(content);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
~~~

The snippet calls `force()` after writing. However, **`TRUNCATE_EXISTING` followed by write** is unsafe with respect to file replacement: if the process or machine crashes midway, the old file may already be truncated while the new file is incomplete.

For checkpoints requiring atomic replacement, a common strategy is:

1. Write the entire content to a temporary file **on the same filesystem**.
2. Synchronize the temporary file per the OS contract.
3. Rename/move the temporary file to the main name via an atomic move operation **if the filesystem supports it**.
4. Synchronize parent directory metadata when the environment requires it to preserve the filename entry across crashes; details vary by OS/filesystem.
5. Test crash recovery; maintain version numbers/checksums to detect corrupted files.

Do not claim `Files.move(..., ATOMIC_MOVE)` automatically provides all durability guarantees across every OS. Rename atomicity and directory entry durability are two distinct questions.

For data with complex transactions, it is usually better to delegate this to a properly designed and operated database rather than building a custom storage system out of ad-hoc file writes.

## 10. Committed on Primary Differs from Having a Safe Replica

A PostgreSQL primary can flush WAL, return a commit ACK, and then lose the entire server. If only **asynchronous** replicas exist, standbys may not yet have received the last transaction. When failing over traffic to a standby, a previously client-acknowledged transaction might not exist on the new primary.

~~~mermaid
sequenceDiagram
    participant J as Java API
    participant P as Primary DB
    participant S as Async standby
    J->>P: COMMIT T42
    P->>P: Flush local WAL
    P-->>J: COMMIT OK
    Note over P,S: WAL T42 has not reached standby
    P-xP: Primary completely lost
    Note over S: Promote standby
    J->>S: SELECT T42
    S-->>J: T42 not found
~~~

This **does not contradict** the fact that T42 was durable on the primary before the machine was lost. It shows that local durability guarantees and **post-failover guarantees** cover different failure scopes.

### 10.1. Replication Milestones

For a replica using WAL/transaction logs, distinguish:

- **Received:** the replica received data sent over the network.
- **Written:** written into OS buffers on the replica.
- **Flushed:** synchronized to storage media per the replica’s contract.
- **Applied/Replayed:** changes applied to state observable by queries on the replica per the corresponding mechanism.

Do not use a bare statement "the replica ACKed" without specifying which milestone was ACKed.

### 10.2. Synchronous Replication Solves Part of the Risk

When a commit policy waits for at least one eligible replica to flush data, the system can reduce the risk of losing ACKed transactions if the primary fails. Still, examine:

- Number of replicas and truly independent fault domains: sharing the same power supply or storage region can cause simultaneous data loss.
- Failover rules and new primary selection: an eligible replica must be chosen and dual-active primaries (split-brain) avoided.
- Replica failure or network partition scenarios: synchronous commit can increase wait times or stall write acceptance.
- Storage infrastructure: "flushed" is reliable only if storage honors its contract.
- Which backups contain the data and restore capability if both primary and replica are lost.

**Replicated does not mean backed up.** Accidental `DELETE` statements, application-tier corruption, or ransomware can replicate across multiple replicas. Backups with history/recovery points form a separate protection layer.

## 11. Crash Durability Differs from Disaster Recovery

To assess real requirements, classify failures instead of merely saying "the system has high durability":

| Failure class | Data question | Mechanism to evaluate |
|---|---|---|
| JVM crash | Does a committed DB keep the data? | DB transactions, commit state, idempotency |
| DB process crash | Do acknowledged commits recover on restart? | WAL, recovery, commit config |
| OS crash or power loss | Were logs synced to suitable storage? | `fsync`, storage controller, power supply |
| Disk/controller failure | Are there independent durable copies or redundancy? | RAID, replicated storage, replicas, failure testing |
| Server/availability zone loss | Which replica holds ACKed transactions? | Synchronous replication, fault domains, failover |
| Entire cluster or region loss | Are copies/backups in another fault domain? | Offsite backups, disaster recovery |
| Accidental deletion or buggy writes | Can we roll back to a point before the error? | Historical backups, PITR, audit/reconciliation |
| Loss of encryption keys | Can stored data be decrypted/restored? | Key management, key backups, recovery drills |

### 11.1. RPO and RTO

- **RPO (Recovery Point Objective):** acceptable data loss measured in time after a failure. For example, an RPO of 5 minutes means the recovery target permits losing at most roughly 5 minutes of data changes, not an automatic guarantee that it will be met.
- **RTO (Recovery Time Objective):** target time to restore service to an acceptable operational state.

These targets must align with business requirements and practical design. **An always-ready replica** helps RTO, yet if it lags, RPO may be missed. **A scheduled backup** helps recover historical data, yet may take a long time to restore.

### 11.2. A Successful Backup Has Value Only If Restorable

A system can report "backup completed" and still be unrecoverable due to a missing base backup, missing archived WAL, corrupted copy, lost encryption key, or wrong runbook.

A verification workflow should:

1. Select the backup set and required WAL data for the desired recovery point.
2. Restore into an isolated environment without overwriting production.
3. Verify the database starts, the schema is consistent, and sample data is present.
4. Verify the Java application connects, queries, and confirms critical invariants.
5. Measure restore duration and the final recovered data point to verify whether RPO/RTO are met.

Having millions of records copied to another drive does not prove a backup can be restored into a valid DB.

## 12. HTTP Calls and Message Brokers Also Have Multiple ACK Levels

When a Java application calls external services, the same issue arises: an HTTP 200/201/202 response or a message producer receiving an ACK has meaning only within **that service’s contract**.

### 12.1. HTTP 200, 201, and 202

- HTTP 200/201 indicates the receiving API returned a success status per the endpoint’s contract. It **does not automatically prove** the result resides on durable storage unless the contract states so.
- HTTP 202 Accepted generally means the request was accepted for processing, and background work may not be complete yet.
- An HTTP timeout does not prove the target system failed to execute the request. A payment request may have been recorded at the provider even if the client received no reply.

Therefore, transfer or order-creation APIs should distinguish "request received," "PENDING state written," "payment processed," and "business workflow completed" instead of using a single "success" label for everything.

### 12.2. Broker ACK and Message Durability

A producer sends a message and receives a broker ACK; this ACK must be interpreted according to the broker’s persistence settings, replication factor, quorum, or transaction mode. Some setups can acknowledge when a message is in memory or accepted by the broker without reaching the desired recoverability across all failures.

Even when a broker stores a message durably, **a consumer may process it and die before ACKing**, causing redelivery. Hence consumers need to tolerate duplicates and preserve correctness when processing.

With DB updates and messaging, two independent commits create the **dual-write problem**:

~~~text
DB COMMIT succeeds ---- process dies ---- broker publish never occurred
broker publish succeeds ---- DB ROLLBACK ---- event describes nonexistent data
~~~

A transactional outbox stores publication intent within the same DB transaction; a worker later publishes with retries. When operated properly, it typically provides at-least-once semantics for the publish step, so consumers still require idempotency.

### 12.3. Object Storage: PUT Was Received, Where Are the Copies?

Object storage services may offer strong durability guarantees within the product’s scope, but you must read the contract regarding request ACKs, versioning, cross-region replication, deletion policies, and restore capabilities. A successful PUT does not mean object metadata in a separate DB committed atomically.

A safe pattern for document uploads uses `PENDING`/`UPLOADING`/`READY` states, stable object keys, and a reconciliation job aligning metadata with objects. To prevent file loss from accidental deletion, versioning and backups serve a different role than standard replication.

## 13. Verifying Durability Through Testing and Observation

Durability is a guarantee that must be tested **against specific failure scopes**, and cannot be concluded from the execution time of an `INSERT` statement. A test procedure can be executed in a managed staging environment:

### 13.1. Test A: Statement Succeeded, Transaction Uncommitted

1. Open a transaction on a JDBC connection with `autoCommit=false`.
2. `INSERT` a record with a fixed `requestId`.
3. Confirm `executeUpdate()` returns success.
4. From another connection, read by `requestId` under an appropriate isolation level and verify the record is not visible.
5. `ROLLBACK` the first transaction.
6. Read again, confirming the record does not exist in committed state.

**Conclusion to verify:** statement success does not equal transaction commit. Power-loss simulation is unnecessary to demonstrate this point.

### 13.2. Test B: Commit Acknowledged, DB Process Restart

1. Verify DB and staging filesystem/storage durability settings.
2. `COMMIT` a record with a known ID, logging only after commit returns normally.
3. Stop/restart the DB process under an intentional crash test scenario in an isolated environment, not a graceful service shutdown.
4. After recovery, read back the record and related invariants.

**Note:** simulating a DB process death is not identical to power loss, because the OS page cache may remain intact. Verifying power-loss recovery requires suitable test infrastructure/environments and dedicated procedures. Nor does one successful test prove all future failure types are covered.

### 13.3. Test C: Lost Commit ACK

Use fault injection at the network/proxy layer in a dedicated environment to create a scenario where the DB may have executed `COMMIT` while the client times out or loses connection before receiving the result.

The application must:

- Record an **UNKNOWN / verification-needed** state instead of assuming rollback.
- Look up by `requestId` from the authoritative database once connectivity recovers.
- If the ID already exists and its state is valid, return the corresponding result.
- If no result exists yet, retry under a policy guarded by UNIQUE/idempotency.
- Ensure a single business operation never creates two orders, two debit charges, or two uncontrolled events.

This tests recovery of **ambiguous outcomes**, not merely log durability.

### 13.4. Test D: Primary Loss, Failover to Replica

Create a transaction with a known ID, commit it, and then simulate primary unavailability at a controlled point. Check whether the new primary contains that transaction, comparing against synchronous/asynchronous replication policies and actual lag.

Outcomes must be evaluated against **post-failover RPO**. Do not infer from "the primary previously returned COMMIT OK" that every replica holds the transaction.

### 13.5. Test E: Backup Restore

Take a backup from a known milestone and restore to a chosen point in time. Verify data, indexes, constraints, application connectivity, and restore duration.

This is how **recoverability** is tested; merely seeing backup files present on storage is insufficient.

## 14. Designing a Clear Write API Contract

An order-creation API must define when it may return "created" versus only "request accepted." Example asynchronous processing contract:

~~~text
POST /orders
Idempotency-Key: 7b285b32-0c66-4c96-8614-20b90307d72e

Step 1: write order(status=PENDING) + outbox(event=OrderCreated)
        within one local transaction.
Step 2: COMMIT is acknowledged by the DB per durability settings.
Step 3: HTTP 202 Accepted, returning orderId and PENDING status.
Step 4: Worker publishes event from outbox; inventory/payment processes it.
Step 5: Order transitions to CONFIRMED or CANCELLED.
Step 6: GET /orders/{id} or webhook can return the final status.
~~~

HTTP 202 is appropriate only if the endpoint contract truly represents **asynchronous processing**. A simple write API may return 201 after a successful DB commit. Do not choose status codes simply because a message broker is in use; describe the actual business milestone.

If the connection drops during Step 2, the handler cannot know for sure whether commit succeeded. The client reusing the same `Idempotency-Key` enables the server to look up and return the same result when possible. If the record exists while the event has not been published, a durable outbox allows the dispatcher to resume after restart.

**Scope of the promise:** a success response after DB commit guarantees only the DB’s level per its configuration and storage; it does not automatically mean inventory is reserved, payment completed, or backups in another region are ready.

### 14.1. Terminology Recommended for Logs, Metrics, and Interfaces

| Status | Clear interpretation |
|---|---|
| `RECEIVED` | Server received the request; durable write may not have occurred yet |
| `VALIDATED` | Input passed validation; not necessarily committed |
| `DB_COMMITTED` | Local transaction acknowledged by the DB |
| `PUBLISH_PENDING` | Event publication intent recorded; broker has not necessarily received it |
| `EVENT_ACKNOWLEDGED` | Broker returned an ACK per broker policy |
| `REPLICATED` | Must specify replica, position, and receive/flush/apply milestone |
| `COMPLETED` | Reached final business state per contract |
| `UNKNOWN` | Execution outcome uncertain; requires reconciliation |

Do not log passwords, tokens, or sensitive card data to track durability. Use appropriate transaction IDs, `requestId`, `orderId`, or correlation IDs to trace work.

## 15. Design and Operations Checklist

- [ ] Know whether a write call runs under `autoCommit` or a framework-managed transaction.
- [ ] Distinguish `executeUpdate`/`flush` success from transaction `COMMIT` success.
- [ ] Know the DBMS, WAL/`fsync`/`synchronous_commit` settings, and storage device contract.
- [ ] Define the failure scope to protect against: process, OS, disk, server, zone, or entire region.
- [ ] Do not equate local durability with replica durability or restorable backups.
- [ ] When failover requires tight RPO, verify replication policies and replica promotion procedures.
- [ ] Have idempotency keys/UNIQUE constraints for requests that may be resent after timeouts.
- [ ] Handle ambiguous `COMMIT` outcome states and read back from an authoritative source.
- [ ] Do not call external APIs inside a DB transaction and assume those APIs are also committed/rolled back.
- [ ] For mandatory dual-writes, consider an outbox, retries, and idempotent consumers.
- [ ] Maintain independent backups, retention policies, key protection, and restore drills.
- [ ] Monitor commit latency, `fsync`/storage errors, replica lag, WAL backlog, backup delay, and recovery time.
- [ ] Run controlled fault tests in staging; do not rely on API names or a single happy-path run.

## 16. Self-Check Exercises

### Exercise A — JDBC Returns 1 Row

A method calls `executeUpdate()`, gets `1`, and logs "Order durably written." Later, another SQL statement in the same transaction throws an exception and the transaction rolls back.

**Question:** Where is the log message wrong, and what should be logged instead?

**Hint:** One statement affected 1 row inside the transaction, which has not committed. Logging at that point should only note statement success or preparing to commit. Announce transaction success only after the actual commit boundary, while still understanding durability configuration limits.

### Exercise B — Flush Followed by Crash

Java calls `entityManager.persist()`, `entityManager.flush()` succeeds, and then the JVM dies before commit.

**Question:** Can we assert the entity exists durably?

**Hint:** No. `flush` may have sent `INSERT` to the DB, yet the transaction never committed; the DB has mechanisms to roll back when a connection/transaction terminates abnormally. Inspect DB state after recovery; do not equate sent SQL with committed data.

### Exercise C — COMMIT OK but Replica Missing Record

A PostgreSQL primary uses asynchronous replication and returns `COMMIT OK` for transaction `T`. Immediately afterward, the primary is permanently lost. A replica is promoted but does not contain `T`.

**Question:** Does this mean `COMMIT` never succeeded? What does this say about durability?

**Hint:** `T` may have committed and been durable on the old primary; the replica had not yet received the WAL and thus lacks `T`. Distinguish local crash durability from post-failover durability. To reduce risk, use appropriate synchronous replication policies and evaluate fault domains and RPO/RTO.

### Exercise D — Switching `synchronous_commit` to `off`

A team observes lower `COMMIT` latency when setting `synchronous_commit=off`. They conclude "SQL still returns success, so data cannot be lost."

**Question:** What is the flaw in this reasoning?

**Hint:** The ACK can occur before the WAL commit record is flushed locally. On DB/OS crash, some recently ACKed commits may be lost. This is a trade-off between latency and a data-loss window; it must be evaluated against RPO, and safety cannot be inferred from a single benchmark.

### Exercise E — Timeout While Creating an Order

A client sends an order-creation request with idempotency key `R`. The DB may have committed the order, but the ACK to Java is lost. The client retries with a new idempotency key `R2`.

**Question:** What is the risk and how should it be redesigned?

**Hint:** Two orders can be created. The client must keep the same key `R` for one business intent; the server persists the key with a UNIQUE constraint and returns the existing result on retry. When the commit outcome is uncertain, verify via the authoritative data source.

### Exercise F — Backups Exist but Cannot Restore

A system creates daily backups and stores them in the same storage account. When recovery is needed, operations discovers missing WAL segments for point-in-time recovery and the decryption key is gone.

**Question:** Why does a "backup success" report fail to prove durability sufficient for the business?

**Hint:** Recoverability requires the data along with necessary metadata/keys/logs and a tested restore procedure. Drills, RPO/RTO measurement, copies in appropriate fault domains, and key management are required.

## 17. Knowledge Summary

A completed write call may only prove that **one layer of the system received or processed a request**. Data durability is the result of a chain of guarantees across transactions, WAL, flushes to storage, replicas, and backups—each layer protects against a specific set of failures.

When building persistence for Java:

1. Identify the **actual commit milestone** instead of trusting names like `save`, `flush`, or `executeUpdate`.
2. Define the **failure scope** the DB is configured to withstand, distinguishing primary from replicas.
3. Prepare for **ambiguous commit outcomes** when ACKs are lost, using stable business keys and idempotency.
4. Verify via **crash recovery, failover, and restore**, not write-speed benchmarks alone.

An API should promise "data is durable" only when the designer knows precisely **against which failure classes, on which resources, and up to which recovery point**.
