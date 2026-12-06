# Equating Flush With Commit or With Device Durability

A developer calls `entityManager.flush()` after adding an order and sees the `INSERT` statement appear in the SQL log. They conclude the order is safely saved, return `201 Created`, and send a confirmation email. Immediately afterward, the transaction rolls back due to another constraint or an exception raised at commit time. The email was sent, yet the order does not exist. At a lower layer, an `OutputStream.flush()` call may push data out of a Java buffer without guaranteeing that the data survives a power loss.

The design pitfall here is using a single word—**flush**—to mean three very different guarantees: **pushing data out of a buffer**, **completing a transaction**, and **preserving data on storage media after a crash**. They are not equivalent; for a Java application to behave correctly, it must identify exactly which boundary is being guaranteed.

This lesson belongs to the **Design Pitfalls** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. The module covers durable data storage from data models, schemas, queries, and indexes to transactions, isolation, and concurrency; learners design persistence boundaries for Java, handle connection failures, schema evolution, security, backups, and performance tuning. This lesson's goal is to **recognize semantic differences and design business promises at the right commit/durability boundary**, rather than merely memorizing API names.

The main examples use Spring, JPA/Hibernate, JDBC, and PostgreSQL. Exact behavior of `flush`, constraints, durability, and replication depends on the ORM/provider, DBMS version, transaction configuration, and storage system. Do not generalize from a single PostgreSQL example to all databases or all storage media.

## 1. Seeing the Full Path of a Write

A typical write operation passes through multiple buffer layers and confirmation boundaries:

```text
Java application
  |  mutate entity / call repository.save(...)
  v
JPA persistence context (managed state, dirty checking)
  |  EntityManager.flush(): synchronize changes into SQL
  v
JDBC driver / network / PostgreSQL transaction
  |  INSERT/UPDATE/DELETE may have executed but NOT YET COMMITTED
  v
PostgreSQL shared buffers + WAL buffers
  |  COMMIT and WAL handling per sync policy
  v
OS page cache / filesystem / storage controller / device
  |  fsync / write ordering / cache power-loss protection
  v
Where data can be recovered after the assumed failure class
```

**This is a logical diagram, not a fixed physical write schedule.** PostgreSQL may write data pages before or after commit depending on checkpoints/background writer; transaction preservation relies on WAL and recovery, without requiring every data page to be written immediately at `COMMIT`. JDBC also does not necessarily have a buffering layer like JPA's persistence context.

A short sequence diagram illustrates the timing:

```mermaid
sequenceDiagram
    participant Java as Java / JPA
    participant PG as PostgreSQL
    participant Disk as WAL / storage
    Java->>Java: persist(order), mutate managed state
    Java->>PG: flush() generates and sends SQL
    PG-->>Java: SQL executes inside uncommitted transaction
    Note over PG: Rows/locks may exist inside the transaction
    Java->>PG: COMMIT
    PG->>Disk: Write/sync WAL per configuration
    Disk-->>PG: Confirmation at configured durability level
    PG-->>Java: COMMIT acknowledged
```

If the transaction rolls back after `flush`, the sequence from `COMMIT` downward **does not occur as a successful commit**. If connectivity drops right at commit, Java may **not know** whether the database committed; an exception does not prove rollback with certainty.

## 2. Comparison Table: `flush`, SQL Execution, `commit`, `fsync`

| Milestone | Meaning | Can It Still Roll Back? | Visible to Other Transactions? | Durable Across Power Loss? |
|---|---|---|---|---|
| JPA `persist`/entity mutation | Registers state in persistence context; SQL may not have run | Yes, if inside transaction | Normally not yet | **Not guaranteed** |
| JPA `flush()` completes | Syncs pending changes to SQL and executes in transaction | **Yes**, while uncommitted | Normally not under PostgreSQL MVCC | **Not guaranteed** |
| JDBC `executeUpdate` in manual tx | Statement processed by DB per return count | Yes, while uncommitted | Normally not yet | **Not guaranteed** |
| Transaction `COMMIT` succeeds | DB ends transaction, applies visibility and durability rules per config | Committed transaction cannot roll back | Visible per appropriate isolation/snapshot and routing | **Depends on commit policy and storage stack** |
| WAL flush/fsync succeeds | Required WAL synced to storage layer per OS/DB protocol | Not a Java commit operation | Does not make uncommitted tx readable | Critical component for **crash durability**, assuming honest storage |
| File stream `flush()` | Pushes bytes out of stream/writer-managed buffer | Not a DB transaction | Depends on file-reading app | Not equivalent to `fsync` |
| `FileChannel.force(true)` | Requests syncing file contents and metadata per platform semantics | Not directly tied to DB rollback | Filesystem-dependent | Stronger than `flush`, still depends on OS/filesystem/device |

**Core takeaway:** completing one stage proves only **that stage's** guarantee, and does not automatically promote it to a later stage's guarantee. For instance, `flush()` can surface a unique error early, yet is not proof that commit succeeded; a successful `COMMIT` under asynchronous configuration does not always mean WAL has reached durable storage to the level the business expects.

## 3. What Does `EntityManager.flush()` Actually Do?

JPA uses a **persistence context** to manage entities. When code calls `persist`, `merge`, modifies a managed entity, or removes an entity, the provider can hold changes until **synchronization** with the database is needed. `EntityManager.flush()` instructs the provider to synchronize unwritten state into appropriate SQL operations within the **active transaction**.

```java
// Illustration inside a Spring/JPA transaction
entityManager.persist(order);
order.setStatus("PENDING");
entityManager.flush(); // SQL may have been sent/executed.

// There is no COMMIT here; the transaction is still active.
```

Common outcomes after `flush`:

- Pending SQL may have executed; SQL errors such as unique or FK violations **may** surface at `flush` rather than at commit.
- The database may now hold related **row locks, index locks, or transaction state**; competing transactions can block on contention.
- Within the same transaction, reads can observe changes made by the transaction itself per DB semantics.
- Under PostgreSQL MVCC, independent transactions must not read **uncommitted** data as a confirmed record.
- If the transaction rolls back, transactional writes executed by `flush` are undone, even if SQL logs recorded `INSERT` or the driver returned success.

### 3.1. `flush()` Does Not Mean SQL Only Appears When Calling Flush

The provider may auto-flush before certain queries, before commit, or when data/IDs are needed. `FlushModeType.AUTO` grants the provider authority to keep query results consistent with persistence context changes per contract; `FlushModeType.COMMIT` has different visibility rules depending on provider and query type. Hibernate also has specific modes such as `ALWAYS` or `MANUAL` in its API.

With certain key-generation strategies like database `IDENTITY`, the provider may have to perform `INSERT` early to fetch the generated ID, **before an explicit flush call**. Thus claiming "`save()` always stays only in RAM until `flush()`" is also wrong. Observe actual SQL and understand the specific strategy; do not count `flush()` calls to count emitted SQL.

### 3.2. `saveAndFlush()` Does Not Commit Either

Spring Data JPA provides methods like `saveAndFlush`, meaning save and trigger flush within the appropriate transaction scope, **not automatically turning an open larger transaction into a commit**. If an outer service opened `@Transactional`, `repository.saveAndFlush(entity)` joins that transaction; a subsequent exception can still roll back all the work.

Do not call `flush()` after every entity change as a "just to be safe" habit. Excessive flushing hurts batching, emits SQL prematurely, prolongs lock waits, and increases round trips. If you need early constraint error detection within a transaction, flushing can help, **but you must accept the transaction is unfinished and can still fail afterward**.

## 4. What Does `COMMIT` Confirm in PostgreSQL?

A transaction is the unit of **atomicity** and **visibility**: PostgreSQL ensures changes commit together or roll back together, while using MVCC and isolation to determine which row version other transactions see. A successful `COMMIT` marks the end of the transaction in the database. However, answering **"does 'success' still hold after a power loss or failover?"** requires inspecting the configured durability policy.

### 4.1. Visibility and Durability Are Distinct Properties

- **Atomicity:** within one transaction, table A cannot end up committed while table B rolls back if both are DB-managed transactional operations.
- **Visibility/isolation:** when another transaction sees the new row version depends on commit status and snapshot/isolation. Under PostgreSQL `READ COMMITTED`, a new statement generally sees commits completed before that statement's snapshot; a `REPEATABLE READ` transaction with an older snapshot can still see the older version.
- **Durability:** for transactions acknowledged under the configured durability level and assuming storage honors its contract, WAL/recovery protects changes across crashes within the supported scope.

**After `COMMIT`, an asynchronous replica may still not have received/applied the change.** Reading stale data from a replica does not prove commit failed on the primary. If an API promises *read-your-writes*, read from a sufficiently fresh source or wait on log position/version rather than checking SQL timing alone.

### 4.2. `COMMIT` Can Still Fail After Multiple Successful `flush()` Calls

Errors can still occur at commit time—for example, deferred constraints, I/O errors, or a transaction marked rollback-only by the transaction manager. In Spring, an inner operation failing inside a `REQUIRED` transaction and marking it rollback-only can cause the outer service to throw `UnexpectedRollbackException` at the commit boundary, even though earlier repository methods returned normally.

Therefore, **never emit a business signal saying "committed" simply because the last SQL statement or `flush()` finished**. Confirmation steps belong where the transaction boundary is genuinely owned or after a transaction finishes cleanly; if crash reliability is required, persist state/outbox intent inside the transaction itself.

## 5. Spring/JPA Experiment: Flush Succeeds, Then Rollback

Consider a simple PostgreSQL table:

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
);
```

JPA entity with application-assigned key (e.g. `OrderEntity.java`):

```java
import jakarta.persistence.Column;
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Table;

@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private Long id;

    @Column(nullable = false)
    private String status;

    protected OrderEntity() {} // JPA requires a no-arg constructor.

    public OrderEntity(Long id, String status) {
        this.id = id;
        this.status = status;
    }
}
```

Service writing an entity then intentionally throwing an error after flush (e.g. `OrderWriteService.java`):

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderWriteService {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void createThenFail(long orderId) {
        em.persist(new OrderEntity(orderId, "PENDING"));
        em.flush(); // INSERT may have run; this is NOT COMMIT.

        // Illustrates another runtime error happening after flush.
        throw new IllegalStateException("Business step failed");
    }
}
```

If `createThenFail` is called **through the Spring transaction proxy**, with no outer transaction transferring commit ownership, and Spring/JPA configuration behaves as expected, `IllegalStateException` rolls back the transaction per default unchecked-exception rules. The `INSERT` statement may appear in logs, yet after the method fails, a query from a **different transaction/connection** will not find the rolled-back order.

What easily misleads people?

1. Log `insert into orders...` proves only that the ORM/driver executed SQL, not that data committed.
2. A `SELECT` executed inside the **same transaction** can see the record; that is not proof another transaction can see it.
3. Calling the method via **self-invocation** (`this.createThenFail(...)`) instead of through the Spring proxy may prevent `@Transactional` from applying as expected. Verify transaction boundaries in integration tests rather than inferring from annotation presence.
4. If someone already sent an email/webhook right after `em.flush()`, database rollback **cannot recall** that message.

### 5.1. Using `TransactionTemplate` to Control Boundaries

When you need to explicitly pinpoint where a transaction ends for a use case, you can use Spring `TransactionTemplate` with the **matching `PlatformTransactionManager`**. The snippet below illustrates orchestration outside the transaction:

```java
// Assumes called with NO active outer transaction and template
// uses the JpaTransactionManager matching this EntityManager.
Long orderId = transactionTemplate.execute(status -> {
    entityManager.persist(new OrderEntity(501L, "PENDING"));
    entityManager.flush(); // Early check for some SQL errors.
    return 501L;
}); // Commit/rollback of the template-created transaction happens here.

// This point is reached only if the template-owned transaction finished cleanly.
// Calling HTTP/broker right here still has a crash window (see outbox section).
```

**Important limitation:** With propagation `REQUIRED`, `TransactionTemplate` can **join an already-open transaction**. In that case, `execute(...)` returning **does not mean the outer transaction committed**. Hence the example assumes no outer transaction and a matching manager. `REQUIRES_NEW` can create an independent transaction when configured properly, but must not be used casually if business changes must be atomic with the outer transaction.

### 5.2. Flush and Commit Can Throw Errors at Different Times

- **Non-deferred** unique constraints can typically be caught during statement execution/flush.
- Optimistic locking/version conflicts can surface when the ORM flushes `UPDATE ... WHERE version = ?` and sees the expected row count was not updated.
- Deferred constraints may only be checked at **commit** (or when switched to `IMMEDIATE`), after earlier `flush` calls succeeded.
- Operations outside the DB (brokers, HTTP) are not undone by the transaction manager if already executed separately.

Thus, errors must be handled and observed **at both the statement/flush boundary and the transaction boundary**. Catching exceptions inside a `@Transactional` method body and returning success can hide real errors occurring when the proxy commits after the target method returns.

## 6. JDBC: `executeUpdate`, `executeBatch`, and `autoCommit`

Not using JPA does not make this confusion disappear. With JDBC and `autoCommit=false`, successful SQL execution still is not a commit:

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.SQLException;
import javax.sql.DataSource;

public final class JdbcOrderWriter {
    private final DataSource dataSource;

    public JdbcOrderWriter(DataSource dataSource) {
        this.dataSource = dataSource;
    }

    public void createOrder(long id) throws SQLException {
        try (Connection connection = dataSource.getConnection()) {
            connection.setAutoCommit(false);
            try (PreparedStatement insert = connection.prepareStatement(
                    "INSERT INTO orders(id, status) VALUES (?, ?)")) {
                insert.setLong(1, id);
                insert.setString(2, "PENDING");
                int rows = insert.executeUpdate(); // Statement succeeded.
                if (rows != 1) {
                    throw new SQLException("Unexpected row count: " + rows);
                }

                connection.commit(); // Separate transaction commit.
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

This pattern clarifies: `executeUpdate()` completes before `connection.commit()`; statement success does not guarantee transaction success. If `commit()` throws a connection error, the **outcome may be unknown**; calling `rollback()` in `catch` does not prove commit never occurred. For non-repeatable business operations, use an operation ID and reconcile rather than immediately retrying `createOrder` with another ID.

`executeBatch()` is similar: batch/row-count results are not proof the transaction committed. Batches also have mid-batch failure behaviors depending on driver and configuration; you must inspect transaction scope, statement outcomes, rollback, and post-error connection state. Do not read only the `updateCounts` array and conclude all data is durable.

### 6.1. What About JDBC `autoCommit=true`?

By default, a JDBC connection is often in **auto-commit** mode: each completed statement is treated as a transaction, and the driver/database commits per statement semantics. This differs from the `setAutoCommit(false)` example above. However:

- Do not claim "JDBC `executeUpdate` is always uncommitted" if the connection has `autoCommit=true`.
- On statements returning a `ResultSet`, when a statement is considered complete under JDBC can relate to reading/closing results; manage lifecycles properly.
- Implicit commit after a statement still **does not create a shared transaction** wrapping an `INSERT` followed by an `UPDATE` if each runs in separate auto-commits.
- Even when the database reports statement/commit success, crash durability still follows DB, WAL, OS, and storage configuration.

In Spring, `JdbcTemplate` normally participates in transactions managed by `DataSourceTransactionManager`/`JdbcTransactionManager` when an appropriate transaction context exists. Do not manually call `setAutoCommit(true)` or `commit()` inside a repository managed by Spring's transaction manager, as doing so can break framework-owned consistency boundaries.

## 7. Java Stream/File `flush` Differs From `fsync`

The word **flush** is also commonly confused between ORMs and file I/O. With a `BufferedOutputStream`, `flush()` primarily requests transferring bytes from the **Java-side buffer** to the underlying stream. It **does not carry the same contract** as forcing/syncing to storage media:

```java
import java.io.BufferedOutputStream;
import java.io.FileOutputStream;
import java.io.IOException;

public void writeReport(String path, byte[] bytes) throws IOException {
    try (FileOutputStream file = new FileOutputStream(path);
         BufferedOutputStream buffered = new BufferedOutputStream(file)) {
        buffered.write(bytes);
        buffered.flush(); // Pushes bytes out of buffered stream; DOES NOT guarantee fsync.
    }
}
```

After `flush()`, bytes may still sit in kernel page cache, storage controller cache, or a device with non-durable write policies. Nor should `close()` be treated as a guaranteed `fsync`, unless a specific API/platform explicitly defines it that way.

### 7.1. `FileChannel.force(true)` Moves Closer to Crash Durability

When writing an important file to a filesystem, Java NIO provides `FileChannel.force(...)`:

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public void writeFile(Path path, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true); // Requests forcing contents and metadata per platform.
    }
}
```

This is still **not a complete atomic and durable file-replacement protocol**: if the old file is truncated before the new write finishes and the process/machine crashes, contents can be left partial. For replacing config files or snapshots with strong requirements, you typically need to **write a temp file on the same filesystem, force the file, perform an atomic rename if supported, and sync the parent directory metadata** per OS/filesystem capabilities. Java does not provide a simple portable contract guaranteeing directory `fsync` across all systems; NFS/object storage/cloud file semantics must be verified separately.

**Do not deduce that `FileChannel.force(true)` protects against every form of power loss or firmware bug.** It only asks the system to synchronize per the API and platform; actual results depend on real storage, write caches, battery/power-loss protection, filesystem, and the path from OS to device. Similarly, `OutputStream.flush()` is not equivalent to SQL transaction commit or PostgreSQL WAL flush.

## 8. WAL, Checkpoints, and Why Data Pages Need Not Be Forced at Commit

PostgreSQL uses a **write-ahead log (WAL)** to protect consistency and crash recovery within its configured scope. When a transaction modifies a data page, WAL records the changes needed for **redo/recovery**. The write-ahead rule states that the corresponding WAL must be synced in the required order **before data pages containing those changes are considered safe on storage**.

A typical timeline with local synchronous commit:

```text
T0  BEGIN
T1  UPDATE orders ...       -- state change inside transaction
T2  ORM flush()             -- SQL runs, WAL records generated
T3  COMMIT request
T4  WAL commit record + WAL flush processed per config
T5  PostgreSQL acknowledges COMMIT to client
T6  Data pages may be written later by background writer/checkpoint
```

T2 **does not** equal T5. And T5 **does not** require all data pages to already be written to durable storage: properly synced WAL allows the database to recover changes after a restart. A system can have `shared_buffers` holding dirty pages in RAM while commit has been acknowledged, provided the WAL information needed for recovery satisfies the promised durability level.

### 8.1. Three Operations Frequently Conflated

| Operation | Goal | Why Not Sufficient Alone? |
|---|---|---|
| **WAL record generation** | Record changes in the DB's internal logical/physical log | Log may still reside only in memory, not durably flushed |
| **WAL write/flush** | Write and sync log info up to configured guarantee | Supports recovery when paired with commit protocol; a WAL write for an uncommitted tx alone does not make it committed |
| **Data page checkpoint/writeback** | Flush dirty data pages to storage, bounding WAL replay needed | Does not replace WAL ordering; pages can be written at times separate from commit |

PostgreSQL also features **group commit**, allowing multiple transactions to share WAL flush work and reducing physical syncs. Therefore, claiming "every `COMMIT` always issues a dedicated `fsync` for exactly one transaction" is also a false oversimplification. Distinguish achieved durability from raw syscall or flush counts.

### 8.2. `fsync`, `full_page_writes`, and Storage Assumptions

In PostgreSQL, parameters like `fsync`, `full_page_writes`, and checkpoint settings affect crash safety. **Never disable `fsync` in production for extra throughput**: if the OS or hardware fails, missing WAL sync can lose transactions and even corrupt the database beyond normal recovery. `full_page_writes` helps protect against partial/torn page writes; do not casually disable it as a default optimization.

Even when the DB configures `fsync=on`, the crash durability contract still depends on **the filesystem, storage controller, and device actually honoring flush/sync requests**. A controller claiming durable writes while keeping data in volatile cache without power-loss protection can break the database's assumptions. No single database setting protects against every scenario such as losing an entire data center, firmware bugs, accidental admin deletions, or ransomware; those risks require replication, backups/PITR, and proper privilege separation.

## 9. `synchronous_commit` and PostgreSQL Write Acknowledgment Levels

The `synchronous_commit` setting controls **which milestone PostgreSQL waits for before acknowledging commit**. It does not share the same meaning as JPA `flush`. The table below focuses on key interpretations; remote waiting is fully meaningful only when `synchronous_standby_names` and synchronous standbys are configured properly.

| `synchronous_commit` Value | Primary Acknowledgment Condition | What Must Not Be Inferred |
|---|---|---|
| `off` | May acknowledge commit **before commit WAL is durably flushed locally** | Do not assume every ACKed commit survives an OS crash; PostgreSQL preserves transactional consistency by design, yet recent transactions can be lost |
| `local` | Waits for WAL flush on primary/local | Does not wait for synchronous standby; does not promise zero data loss upon region/primary loss |
| `on` | Waits for local WAL flush; if synchronous standbys configured, waits for corresponding remote flush | Not all read replicas have applied data; remote ACK depends on sync replication setup |
| `remote_write` | When sync standby configured, waits for standby to write WAL to OS, not necessarily durable flush | Standby OS crash can lose unflushed recent WAL; do not call this remote durable flush |
| `remote_apply` | When sync standby configured, waits for standby to apply WAL per requested ACK level | Does not guarantee every other replica caught up; does not replace backups or system-wide distributed transactions |

Without `synchronous_standby_names` configured, remote modes **do not automatically create synchronous standbys**; do not conclude `remote_apply` gives remote guarantees without proper configuration and targets. Inspect cluster settings, standby count/quorum, topology, and run failover tests. The value `on` in typical setups with `fsync=on` and reliable storage supports **local crash durability** after commit ACK, yet does not mean data exists across multiple regions.

### 9.1. Example Inspecting Configuration Without Blindly Changing Parameters

```sql
SHOW fsync;
SHOW full_page_writes;
SHOW synchronous_commit;
SHOW synchronous_standby_names;
SHOW wal_level;
```

`SHOW` commands only read active configuration; verify on the right primary/cluster and understand permissions/dynamic config. In replicated environments, inspect standby state:

```sql
SELECT application_name,
       state,
       sync_state,
       sent_lsn,
       write_lsn,
       flush_lsn,
       replay_lsn
FROM pg_stat_replication;
```

A row appearing in `pg_stat_replication` does not prove that standby is a synchronous standby per policy. Read `sync_state`, config, and topology; LSNs indicate WAL positions at **sent, write, flush, and replay** stages. **Replay/apply** differs from **flush**, and a SELECT on an asynchronous replica carries its own lag.

### 9.2. Why `synchronous_commit=off` Is Not "Faster Flush Yet Still Guaranteed"

In async commit mode, PostgreSQL can respond with success before the commit WAL record has been flushed to durable storage. If the server/process crashes in a way that loses unsynced buffers before the WAL writer flushes them, recently ACKed transactions **can vanish after recovery**. PostgreSQL strives to preserve consistent state (no half-committed transactions), yet **losing commits the application believed succeeded** may be unacceptable to the business.

There is no fixed constant like "only loses exactly X milliseconds" valid across all configurations and failures. Even if the risk appears small in benchmarks, for financial transactions, ordering, token issuance, or granting permissions, returning success with no surviving record after a crash can break the API contract. Only alter acknowledgment levels after evaluating RPO, consistency, failover, and data owner approval.

## 10. Failure Matrix: Which Layer Is Guaranteed?

| Scenario | `flush()` Completed, Not Committed | Commit ACK With Local WAL Flush and Compliant Storage | What Must Be Added |
|---|---|---|---|
| Exception in tx followed by rollback | Transactional changes rolled back | N/A if uncommitted | Verify business state and already-emitted side effects |
| Java process dies before commit | DB detects closed connection and rolls back uncommitted tx per tx behavior | Commits completed before Java died are not "uncommitted" | Idempotency and reconciliation when caller missed ACK |
| PostgreSQL process crash then restart | Uncommitted changes do not become committed | WAL recovery typically restores acknowledged commits per policy | Recovery tests, backups, connection-error handling |
| OS/host power loss | Flush does not protect uncommitted SQL | Expected to survive if WAL forced durably and storage honors flush | Storage power-loss protection, `fsync`, crash drills |
| Total disk/host failure | Unprotected | Local commits may still be lost if physical storage is unrecoverable | Properly configured replicas, backups/PITR outside failure domain |
| Failover to lagging standby | Uncommitted cannot be authoritative | Primary may have ACKed while promoted standby lacks that commit (async replication) | RPO, synchronous replication when needed, fencing, proper standby selection |
| User accidentally deletes data | Not a flush question | Valid deletes commit and replicate as well | Historical backups/PITR, access controls, tested restores |

**Do not confuse a process crash with an OS/power crash**: data sitting in the OS page cache may survive if only the Java process dies, yet not necessarily survive machine power loss. Likewise, a PostgreSQL process crash can recover from on-disk WAL; its risk profile differs from losing all storage. Every "durable" promise must state **which failure class is tolerated**.

### 10.1. A System Has Multiple Concurrent Durability Layers

A request may reach **local commit ACK** while still missing other conditions:

- Not yet replicated sufficiently to another region to meet disaster RPO.
- A read replica serving GETs has not replayed the record yet.
- The transactional outbox holds the event, yet the dispatcher has not published it.
- The latest backup lacks WAL covering the commit timestamp.
- Downstream consumers have not processed it yet and may retry or receive duplicates.

Therefore, use explicit states such as **`committed_locally`**, **`replicated_to_quorum`** (only when backed by evidence and configuration), **`published`**, and **`consumed`** rather than an ambiguous `flushed=true`. Do not automatically treat `replicated_to_quorum` as durable against every failure class if the system has not verified the exact quorum ACK level.

## 11. Deferred Constraints and Auto-Increment Values: Two Traps When Testing Flush

Some constraints are checked immediately when a statement runs; constraints designed as `DEFERRABLE` can be checked **later, at commit**. Therefore, saying "flush threw no exception, so all constraints passed" is false.

### 11.1. Deferred Foreign Key Example in PostgreSQL

Run in an isolated test environment:

```sql
CREATE TABLE parent_records (
    id BIGINT PRIMARY KEY
);

CREATE TABLE child_records (
    id BIGINT PRIMARY KEY,
    parent_id BIGINT NOT NULL,
    CONSTRAINT child_parent_fk
        FOREIGN KEY (parent_id) REFERENCES parent_records(id)
        DEFERRABLE INITIALLY DEFERRED
);

BEGIN;
INSERT INTO child_records(id, parent_id) VALUES (1, 999);
-- INSERT succeeds because the FK check is deferred.

COMMIT;
-- foreign_key_violation (23503) error because parent id=999 does not exist.
-- Transaction did not commit successfully.
```

With JDBC or JPA, the SQL insert may have completed, yet the **error surfaces at `COMMIT`**. Inserting `parent_records(999)` before commit satisfies the constraint and allows the transaction to succeed. `SET CONSTRAINTS ... IMMEDIATE` can be used inside a transaction when early checking is needed, yet **checking early does not make the transaction committed**.

PostgreSQL does not allow arbitrarily deferring all constraint types with identical semantics; for example, `NOT NULL` and `CHECK` differ from deferred FK/unique constraints. When designing tests, know which constraints are checked at statement, flush, or commit rather than assuming all validation waits for commit.

### 11.2. Sequence/Identity Gaps Do Not Prove Transaction Commit

In PostgreSQL, `nextval()`/sequences are **not transactional like row INSERTs**: issued sequence values are generally not rolled back when a transaction rolls back. Thus:

```sql
BEGIN;
SELECT nextval('order_number_seq');
ROLLBACK;
-- Next nextval call may skip the number just issued.
```

This example assumes `order_number_seq` was created beforehand. Certain ORM IDENTITY/sequence strategies also produce **ID gaps** on rollback, failover, or ID caching. Do not rely on contiguous ID numbers to prove rows committed, nor treat gaps as evidence of DB data loss. If business rules require gapless invoice numbers for legal compliance, design a dedicated numbering mechanism and evaluate concurrency/rollbacks properly.

### 11.3. Commit Success Does Not Mean Everything in the Workflow Succeeded

A local transaction can commit `orders` and `order_items`, while subsequent email sending or message publishing fails. Conversely, a webhook sent **before** commit can arrive even when the transaction ultimately rolls back. Both cases represent gaps between the **database transaction** and **external side effects**; adding more `flush` calls fixes neither.

## 12. Fixing the Design Pitfall With Transactional Outbox and Clear Boundaries

Common counterexample:

```java
@Transactional
public void createOrder(OrderEntity order) {
    entityManager.persist(order);
    entityManager.flush();
    externalEmailClient.sendOrderCreated(order); // Wrong boundary.

    // Another operation may fail, rolling back the DB.
}
```

`flush()` does not make email part of the PostgreSQL transaction. If the email goes out and the DB rolls back, the recipient receives notification for a nonexistent order. Simply moving to "send email after commit" still leaves the **commit succeeds, process dies before sending email** window. `@TransactionalEventListener(phase = AFTER_COMMIT)` helps run listeners only after commit per Spring semantics, yet an in-memory process listener **is not a durable queue** if the process stops after commit.

### 12.1. Outbox: Storing Both Business Data and Event Intent in One Transaction

The following DDL commands illustrate an **independent environment** separate from the `orders` table example in Section 5; if real tables already exist, add only the outbox table and compatible constraints without recreating `orders`.

```sql
CREATE TABLE orders (
    id BIGINT PRIMARY KEY,
    status TEXT NOT NULL
);

CREATE TABLE outbox_events (
    event_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES orders(id),
    event_type TEXT NOT NULL,
    payload JSONB NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

BEGIN;

INSERT INTO orders(id, status)
VALUES (1001, 'PENDING');

INSERT INTO outbox_events(event_id, order_id, event_type, payload)
VALUES ('5d2546ae-6acd-4c51-858b-234b84b438d1',
        1001, 'OrderCreated', '{"orderId":1001}');

COMMIT;
```

Within the **same local PostgreSQL transaction**, both `INSERT`s either commit together or roll back together. A dispatcher running afterward reads committed outbox records, publishes to the broker, and marks status per designed rules. If the dispatcher crashes after publishing but before recording delivery, the event may be redelivered: consumers must be **idempotent**, typically deduplicating via `event_id`.

An outbox does not by itself guarantee `exactly once` across all systems, nor does it create a transaction across two databases. It solves **atomicity between business data and event publishing intent inside one DB**; publishing/consuming still requires retries, duplicate handling, ordering, and reconciliation.

### 12.2. Caution With `AFTER_COMMIT` and Transaction Context

When a post-commit callback executes in Spring, the transaction has completed from the transaction manager's commit perspective, yet resources like connections/sessions may not yet be cleaned up when the callback runs. Do not assume any database operation inside the callback will automatically open an independent transaction and commit anew. If another state write is needed **after** commit, use an appropriate transaction boundary (e.g., `REQUIRES_NEW` via proxy/`TransactionTemplate`) and verify retries; however, a new write still creates two transactions that may not both succeed. For critical events, an outbox is generally more suitable than relying solely on in-memory callbacks.

## 13. Disconnection at Commit: "No ACK Received" Differs From "Rolled Back"

Consider this timeline:

```text
Java                 Network                  PostgreSQL
 | BEGIN/INSERT/flush --------------------------->|
 |<----------- SQL OK ----------------------------|
 | COMMIT --------------------------------------->|
 |                     [Connection lost]          | WAL flush / COMMIT
 |<---- No ACK received                           | Transaction may have committed
 |
 | SQLException: connection lost                  |
 | Insufficient proof that DB rolled back         |
```

From the application's perspective, the outcome is an **unknown commit outcome**. At least two possibilities exist: PostgreSQL committed and the response was lost, or the transaction did not commit and rolled back. Calling `flush()` earlier cannot distinguish them. Calling `rollback()` after the connection already broke does not produce reliable confirmation that commit never happened.

### 13.1. Designing Stable Operation IDs and Authoritative Data

A critical write API should accept or generate an **operation ID stable across retries of the same request**, paired with an idempotency checking mechanism:

```sql
CREATE TABLE order_requests (
    operation_id UUID PRIMARY KEY,
    order_id BIGINT NOT NULL UNIQUE,
    request_hash TEXT NOT NULL,
    status TEXT NOT NULL
);

-- In the same transaction creating the order, write operation ID and status;
-- orders/outbox table structures must be designed accordingly.
```

Suggested handling flow:

1. Client resends the same `operation_id` when no result was received; server does not mint a completely different ID for a retry request.
2. Server checks the request hash when reusing the same ID to prevent ID reuse with a different payload.
3. If the DB confirms the operation ID committed with a complete result, return the saved result; only when certain it was never created after reconciling against the authoritative write source in a stable state should the idempotent operation execute per workflow.
4. If still unclear due to failover, replication lag, or prolonged disconnection, return a **reconciliation-pending** status per API contract instead of guessing success/failure.
5. Track `commit_unknown` backlog and result-confirmation duration; do not conclude "does not exist" from an asynchronous replica that has not caught up.

SQLSTATE class `08` describes connection errors, yet a connection error is **not automatically retryable at the business operation level** if non-idempotent side effects may have occurred. Even with SQLSTATE `40001` or `40P01` which typically require retrying the entire transaction, you must cap attempts, apply backoff/jitter, and avoid repeatedly sending external HTTP requests or emails outside the DB.

## 14. Proper Observability: Measure Flush, Commit, WAL, and Business Outcomes Separately

A dashboard showing only `sql_execution_ms` or `Hibernate: insert ...` logs is insufficient to prove durability. Meaningful signals must be tied to specific **boundaries**:

| Suggested Signal / Metric | Where Measured? | Meaning and Limitations |
|---|---|---|
| `orm_flush_duration` | JPA/Hibernate instrumentation | Time to flush/synchronize; not transaction commit latency |
| `db_statement_duration` | JDBC/driver/DB trace | Statement duration; may include network/fetch depending on instrumentation |
| `db_transaction_commit_duration` | Properly instrumented transaction manager/driver | Time to process commit and receive ACK; does not prove whole cluster/region safety |
| `db_transactions_committed_total` | DB source or clearly defined transaction manager | Commit count; if collected from app, must separate unknown commit outcomes |
| `db_transactions_rolled_back_total` | DB or transaction manager | Rollback count; do not infer all rollbacks are system failures |
| `commit_unknown_total` | API/service boundary upon lost ACK | Requires reconciliation; do not automatically increment definite business success/failure |
| WAL bytes / flush / sync time | PostgreSQL statistics and OS/storage metrics | Helps locate log bottlenecks; **does not replace crash-durability testing** |
| Replica write/flush/replay LSN | PostgreSQL replication statistics | Shows standby stage; not read freshness on every replica |
| Outbox backlog age / publish retries | Dispatcher and broker | Downstream steps remain unfinished despite DB commit |

In PostgreSQL, cumulative transaction counters can be read via:

```sql
SELECT datname,
       xact_commit,
       xact_rollback,
       deadlocks,
       stats_reset
FROM pg_stat_database
WHERE datname = current_database();
```

**These are cumulative counters**, not transactions/s. Computing rates requires comparing two timestamps or using a metrics system that handles counter resets. Views such as `pg_stat_wal`, `pg_stat_io`, and `pg_stat_checkpointer` can provide additional details depending on PostgreSQL version; check existence, permissions, and collection configuration before relying on them. Correlate application commit duration with WAL sync latency and I/O metrics, **but do not infer causation merely because two chart lines rise together**.

### 14.1. Do Not Mechanically Measure Commit With a Timer Inside `@Transactional`

With standard Spring proxy-based transactions:

```text
Caller -> TransactionInterceptor opens transaction
           -> target service method runs and returns
           -> TransactionInterceptor commits/rolls back
        -> Caller receives result or exception
```

A timer placed **inside the target method** can stop **before** the transaction interceptor executes commit, missing commit latency and exceptions raised at commit time. Place the timer in the caller **outside the proxy owning the transaction**, or instrument the transaction manager itself reliably; note that propagation `REQUIRED` can join a larger transaction owned by an outer caller.

Do not label a `flush_success_total` metric as `durable_writes_total`; that is an **invalid observability data contract** and can drive alerts or recovery decisions on false promises. For business SLOs, count success only after a sufficiently reliable outcome, handling unknown commits per policy rather than counting every SQL success as business success.

## 15. Testing Each Boundary and Practicing Failure Drills

To independently verify flush differs from commit, you can use **two independent PostgreSQL sessions** at default `READ COMMITTED` isolation. Run these commands on a **test database** containing the `orders` table with a nonexistent ID:

**Session A (connection A):**

```sql
BEGIN;
INSERT INTO orders(id, status) VALUES (2002, 'PENDING');
SELECT id, status FROM orders WHERE id = 2002;
-- A sees the row A just wrote.

-- Keep transaction open while B reads.
```

**Session B (connection B, while A has not committed):**

```sql
SELECT id, status FROM orders WHERE id = 2002;
-- 0 rows: cannot see A's uncommitted INSERT.
```

**Back to Session A:**

```sql
ROLLBACK;
-- Transactional change canceled.
```

**Session B reads again:**

```sql
SELECT id, status FROM orders WHERE id = 2002;
-- Still 0 rows, even though INSERT in A previously completed.
```

This experiment proves **SQL statement success and same-transaction visibility do not equal commit**, though it **does not test WAL fsync**. To test crash durability, controlled fail-stop/restart methods on a test system matching storage configuration are required, per tool and platform capabilities. Never pull the plug, disable `fsync`, or intentionally break a production database to "verify".

### 15.1. Test Matrix for Java and PostgreSQL Applications

| Scenario | How to Reproduce in Test Environment | What to Verify |
|---|---|---|
| JPA flush then throw `RuntimeException` | Call `createThenFail` via Spring proxy | SQL may be logged yet row does not exist after rollback |
| Visible only inside transaction A | Run two-session SQL as above | A sees uncommitted row; B does not under proper isolation |
| `saveAndFlush` in outer `@Transactional` | Flush succeeds then outer fails | No independent commit just from repository `saveAndFlush` |
| Deferred FK | Run Section 11 example | INSERT succeeds, commit fails, transaction not confirmed |
| JDBC auto-commit | Compare `autoCommit=true` and `false` | Document exact transaction boundary of each mode |
| Sequence gap | Call `nextval` then roll back | Subsequent issued value can skip despite row rollback |
| File stream flush then process crash | Test in sandbox with varying close/force | Do not claim file is crash-durable from stream flush alone |
| Local synchronous commit crash recovery | Use test PostgreSQL/volume with defined flush policy | Reconcile acknowledged commits after recovery, logs, and WAL |
| `synchronous_commit=off` in test | Create loss-tolerant workload, simulate safe crash | Identify risk of ACK before WAL flush; do not generalize as production guarantee |
| Async standby lag failover | Controlled promotion while standby lags | Do not infer primary ACK means promoted standby has the record |
| Disconnect right at commit | Fault injection on test proxy/network + stable operation ID | Do not assert rollback from exception; query authoritative source and avoid duplicates |
| Event sent before commit | Publisher test, force DB rollback | Detect ghost event, proving need for outbox or proper protocol |
| Outbox dispatcher crash | Publish then stop before marking sent | Event may repeat and consumer deduplicates by `event_id` |

In Spring integration tests, note that `@Transactional` placed on a **test method** can make the framework auto-roll back after the test; such tests may skip real commit or mask deferred constraint failures at commit. To test commit boundaries, execute business logic via the transaction manager in the test, **actually end the transaction**, and read results from an independent connection/transaction. For race conditions, use latches/barriers rather than `Thread.sleep` hoping for lucky execution order.

### 15.2. False Claims to Eliminate During Code Review

- **"Called `flush()`, so data is definitely on disk."** False for JPA flush and stream flush; even force/sync carries platform-specific contracts.
- **"Hibernate logged INSERT, so the order was created successfully."** Not certain; the transaction can roll back or fail at commit.
- **"`saveAndFlush` is how to force Spring to commit."** No; it does not alter an open transaction boundary.
- **"`executeBatch` returned update counts, so it is durable."** False for uncommitted manual transactions.
- **"`COMMIT` succeeded, meaning every read replica sees the data."** False with asynchronous replication or stale snapshots.
- **"WAL flush means all data pages are written to disk."** No; WAL recovery allows later page writeback.
- **"`synchronous_commit=off` is just as safe as `on`, only faster."** No; ACK can arrive before durable WAL flush.
- **"`fsync=off` only loses the last few transactions."** Very dangerous: can corrupt the database beyond normal recovery after a crash.
- **"No exception on `flush()` means commit will definitely succeed."** False with deferred constraints, rollback-only, or commit-time errors.
- **"Disconnection at commit proves the DB did not write."** False; the outcome may be unknown.
- **"Running `ROLLBACK` after a commit error is enough to know no data exists."** No, if commit actually completed or the connection is no longer reliable.
- **"Publishing an event after flush is safe."** No; events do not roll back with the DB and can be observed before data commits.

## 16. Design Checklist to Avoid Conflating Flush, Commit, and Durability

1. **Have you identified which `flush` API?** `EntityManager.flush`, stream `flush`, JDBC batch flush, and WAL flush have different contracts.
2. **Who owns the transaction?** Spring proxy, `TransactionTemplate`, manual JDBC transaction, or auto-commit? Could an outer transaction shift the commit point?
3. **What is a successful `flush()` used to prove?** Only SQL synchronization/early error detection, or is it misused as business success?
4. **Are visibility and durability separated?** Is it clear other transactions only see data per commit/snapshot/isolation, not SQL logs?
5. **Are deferred constraints and commit errors handled?** Have deferred constraints, rollback-only, and errors outside the `@Transactional` body been tested?
6. **Is PostgreSQL durability configuration verified?** Are `fsync`, `synchronous_commit`, WAL, storage flush semantics, group commit, and checkpoints properly understood?
7. **Which failure classes do RPO/RTO cover?** Do process crashes, power loss, disk loss, region loss, and logic errors each have dedicated mechanisms?
8. **Which replica can recover/serve new results?** Have `write_lsn`/`flush_lsn`/`replay_lsn`, synchronous standby policy, and failover been tested?
9. **Are there side effects before commit?** Are external emails, HTTP calls, brokers, caches, and ledgers separated/coordinated via outbox/idempotency?
10. **Is there a reconciliation path for unknown commit outcomes?** Operation IDs, authoritative write source, unique constraints, retry budgets, and duplicate prevention?
11. **Are telemetry milestones accurate?** Are SQL duration, flush duration, transaction commit duration, and business outcomes labeled accurately?
12. **Does file persistence have distinct durability requirements?** Have stream flush, `FileChannel.force`, atomic rename, directory metadata, and storage controller been considered properly?
13. **Do tests go through actual commit?** Are two connections, rollback after flush, deferred constraints, crash recovery, and failover verified in test/staging?
14. **Have backups/PITR been rehearsed?** Local crash durability and replication do not replace backup history, failure-domain separation, and restore permissions.

**Conclusion:** In persistence design, **flush synchronizes a state or buffer layer; commit completes a transaction; and durability is the guarantee of recoverability under the WAL policy, storage sync behavior, and assumed failure class**. They are related, not interchangeable. When building Java with JDBC/JPA/Spring and PostgreSQL, confirm business success only at the appropriate boundary, never trigger side effects from `flush()`, handle unknown commit outcomes with idempotency and reconciliation, and test crashes/failovers against true RPO/RTO requirements. That avoids turning a successful SQL execution into **a durability promise the system does not actually uphold**.
