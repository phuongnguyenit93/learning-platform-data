# Meaning of flush in I/O and in ORM

A Java application writes data to a file, calls `flush()`, and returns "saved." Elsewhere, the same application calls `entityManager.flush()` and assumes the order has been committed. Both conclusions can be wrong. The term **flush** appears across multiple layers of a storage stack, yet **what is pushed, where it goes, and what guarantee it provides** differ for each operation.

In the **Data Durability** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module, learners need to understand the journey of data from application memory to storage systems, transactions, logs, and devices. This knowledge helps design Java persistence boundaries, explain why data can be lost when a process or server fails, handle save errors, and avoid misusing similarly named APIs.

**Core message:** `flush()` usually means "push pending items from one layer to the next." It **does not automatically mean** "the transaction committed," "the data has been physically written to disk," or "the data is guaranteed recoverable after power loss." To know accurately, you must ask **whose flush it is, where it pushes to, and what the success condition is**.

## 1. One Word, Multiple Boundaries

| Context using the term | Example API or mechanism | Where is data pushed? | What is not guaranteed by this operation alone |
| --- | --- | --- | --- |
| **Java buffered I/O** | `BufferedOutputStream.flush()`, `Writer.flush()` | From the application buffer down to the underlying stream/writer object | That data definitely resides on durable storage |
| **Java file channel** | `FileChannel.force(true)` | Requests synchronizing file changes per the `FileChannel` contract with the storage device | Atomicity of a multi-file replacement procedure, or absolute protection against every hardware failure |
| **Operating system buffers** | Writeback, `fsync`/`fdatasync` on supported platforms | Synchronizes pending data/metadata per OS and file mechanisms | That other applications or entire DB transactions also committed |
| **JPA/Hibernate ORM** | `EntityManager.flush()` | Synchronizes persistence context changes into SQL operations to the database | That a transaction `COMMIT` has occurred |
| **Database / WAL** | Log or log buffer flush | Moves generated log records through storage layers per DB mechanisms | That all data pages have immediately been written to data files |
| **JDBC transaction** | `Connection.commit()` | Asks the DB to finalize the transaction and acknowledge per configuration | That replicas in another region/provider always received the data, or backups updated |

Do not infer semantics from a single method name. For example, `BufferedWriter.flush()`, `FileChannel.force(true)`, `EntityManager.flush()`, and `Connection.commit()` are **four different operations**.

## 2. Data Path When Writing a File

A typical path when a Java application writes a local file:

```mermaid
flowchart TD
    A[Java objects / character strings] --> B[BufferedWriter / BufferedOutputStream buffer]
    B -->|Java I/O flush| C[Underlying stream / file descriptor]
    C --> D[Operating system page cache]
    D -->|writeback / sync mechanism| E[Storage controller and device]
    E --> F[Data persists per device guarantees]
```

This diagram illustrates conceptual movement and does not require every implementation to have every separate buffer. For instance, direct I/O, memory-mapped files, network filesystems, operating systems, and drive caches behave differently. The point to remember is that **leaving the Java buffer is not enough to conclude data is in the most durable location**.

### 2.1. `flush()` of `BufferedOutputStream` and `Writer`

```java
import java.io.BufferedOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;

public class BufferedFileExample {
    public static void writeMessage(Path path) throws IOException {
        try (BufferedOutputStream out = new BufferedOutputStream(
                Files.newOutputStream(path))) {
            out.write("Order received\n".getBytes(StandardCharsets.UTF_8));

            // Push remaining bytes in the Java buffer to the underlying stream.
            out.flush();

            // Do not infer that the data is durable across power loss.
        } // close() releases resources and typically completes flushing.
    }
}
```

With `BufferedOutputStream`, while the buffer is not full, `write()` may only copy bytes into an array in process memory. `flush()` forces buffered data to be written to the underlying stream. If the underlying stream is a regular file stream, the OS typically receives bytes through the page cache; this write **is not equivalent** to a command syncing OS caches down to the device.

`Writer.flush()` has a similar meaning at the character-writing layer: it pushes characters/bytes encoded and buffered by the writer down to the next layer. `flush()` is not always a **format-finalizing** operation. With compressed, encrypted, or framed protocols, `finish()`, `close()`, or an equivalent completion step may still be required to produce a valid file/stream.

### 2.2. Is `close()` the Same as `flush()`?

Many streams/writers flush remaining buffered data before releasing resources when closed. Hence, `try-with-resources` is essential to avoid forgetting to close. However:

- `flush()` typically allows **continuing** to use the stream afterward; `close()` ends stream usage.
- Not every resource or API shares the same close-time flush contract; check the documentation for the specific stream class.
- Closing a file successfully **does not automatically** mean the OS synchronized data to a power-loss-safe device.

Do not "flush continuously to be sure" after every byte: that usually negates buffering benefits without adding durability guarantees.

## 3. What Mechanism Synchronizes a File to Storage?

In Java NIO, `FileChannel.force(boolean metaData)` provides a way to request pushing file updates to the storage device per the `FileChannel` contract.

```java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public class FileForceExample {
    public static void writeAndForce(Path path) throws IOException {
        ByteBuffer bytes = StandardCharsets.UTF_8.encode(
                "order-123: ACCEPTED\n");

        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.CREATE,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            while (bytes.hasRemaining()) {
                channel.write(bytes);
            }
            // Request synchronizing contents and related metadata.
            channel.force(true);
        }
    }
}
```

Several points to distinguish:

1. `force(false)` requests writing file content changes; `force(true)` also requests updating file metadata per the API contract. Exactly which metadata is synced and behavior on non-local devices depend on the platform/filesystem.
2. `force()` applies to updates made through the corresponding file channel; do not assume it flushes **all** other buffers writing to the same file.
3. If the application holds data in a `BufferedOutputStream` or `Writer`, push that buffer via `flush()` **before** requesting synchronization at the appropriate file descriptor layer. Layer order determines which data is actually requested to sync.
4. Ultimate durability still depends on the storage device, filesystem, hardware caches, cache settings, and faithfulness to sync commands.

The example above **overwrites the file directly** to illustrate the API; it does not guarantee atomic updates if the process dies between truncating the file and finishing writes. When replacing a critical configuration or data file, the common pattern is writing to a temporary file, syncing the temporary file’s contents, renaming/replacing via an atomic move if supported by the filesystem, and considering directory metadata durability after the rename. Directory synchronization or durable renames are OS-dependent, not something a single portable Java API uniformly guarantees everywhere.

### Distinguishing “Visible” from “Durable”

Another process can read the new bytes from the page cache before they are synchronized to the device. If the OS or power fails at that moment, the data may disappear upon reboot. **Reading back successfully right after `flush()` is not sufficient proof of survival after power loss.**

## 4. OS Flush and Database Flush

Operating systems commonly use a page cache to reduce device accesses. A successful write call may only update "dirty" memory pages, which a writeback process writes out later. Mechanisms like `fsync` or `fdatasync` request syncing a scope of data and metadata; `FileChannel.force()` expresses a similar need from Java within the bounds of the API and platform contract.

Databases have **their own buffers** (buffer pool / shared buffers), transaction logs, and page-writing strategies distinct from simple file-writing applications. Therefore, "DB flush" can refer to at least two different things:

- Pushing generated **log records/WAL** onto durable storage at mandatory points.
- Pushing **dirty data pages** from DB buffers to data files during checkpoints, background writeback, or other times.

These two operations serve different goals. In a DB using **write-ahead logging (WAL)**, the design usually requires logs describing a change to be written durably **before** the data page holding that change is written to durable storage. Depending on the DB and configuration, a commit can be acknowledged once the commit log record reaches the required sync level, even if the actual data page remains in memory.

```mermaid
flowchart TD
    A[Application sends INSERT / UPDATE] --> B[DB updates data and generates log]
    B --> C[Log/WAL written and synced per policy]
    C --> D[DB acknowledges COMMIT when config condition met]
    B --> E[Dirty data pages in DB buffer]
    E --> F[Checkpoint / background writeback]
    F --> G[Data files on device]
    C --> H[Crash recovery replays / processes log as needed]
```

This diagram is a general model and does not represent every storage engine. Log-based systems may also have undo, redo, log sequence numbers, checksums, and specific recovery procedures. **A checkpoint does not equal committing an individual transaction**; checkpoints help shorten or manage recovery work and page-writing progress.

## 5. How Does Commit Relate to Durability?

In ACID, **Durability** is the expectation that committed changes survive failures within the storage system’s guaranteed scope. Three states must be distinguished:

| State | Description | Can we reply “business action completed”? |
| --- | --- | --- |
| **SQL sent / ORM flush finished** | DB received and processed write operations inside the transaction | Not sufficient while the transaction remains open |
| **Committed and DB acknowledged** | Transaction accepted per DB commit policy | Usually safe to report success, subject to durability needs and chosen configuration |
| **Backed up / replicated elsewhere** | Data reached backups or replicas via separate processes | An additional goal; not automatically implied by local commit |

Conditions for the DB to return `COMMIT` success depend on the engine, log sync settings, replication, filesystem, and devices. For example, a setting permitting **asynchronous commit** may return success before the log is synced to durable storage; if the server dies immediately afterward, recently acknowledged transactions can still be lost. Under an appropriate synchronous configuration, the goal differs. One must also distinguish durability on **a single node** from data acknowledged across **multiple nodes**.

Consequently, an application wishing to claim "durably saved" must understand the **database’s actual commit contract**, rather than reflexively adding extra ORM `flush()` calls.

### Ambiguous Commit Outcome Scenario

If an application sends `COMMIT` and loses the connection before receiving a reply, the transaction may or may not have committed in the database. A network exception at that point **does not prove a rollback occurred**. For payments, transfers, or orders, unique request identifiers, deduplication constraints, and lookup/reconciliation before retrying are required.

## 6. ORM Flush: Synchronizing Persistence Context to SQL

JPA/Hibernate maintains a **persistence context** holding managed entities. When Java mutates properties, the ORM can track changes in memory (*dirty checking*) and **does not have to send `UPDATE` immediately upon assignment**.

```java
Order order = entityManager.find(Order.class, orderId);
order.setStatus(OrderStatus.CONFIRMED);  // Change Java object state.
entityManager.flush();                  // Synchronize changes to DB via SQL.
// The transaction may still not be COMMITTED!
```

`EntityManager.flush()` asks the ORM to synchronize pending persistence context changes with the database according to the provider’s rules. This may generate `INSERT`, `UPDATE`, `DELETE`, and related actions such as version checks. The SQL normally executes **inside the current transaction**; the transaction can still be committed **or rolled back later**.

### Three States to Keep Separate

1. **Changed in Java:** a managed entity has new field values; the DB may not have received the corresponding SQL yet.
2. **After ORM flush:** the DB received/executed SQL generated by the ORM per the provider contract, yet it still belongs to an uncommitted transaction.
3. **After successful commit:** the DB accepts the changes; durability against failures depends on the DB’s storage and commit policies.

Viewed chronologically:

```text
BEGIN TRANSACTION
    entity.setStatus(CONFIRMED)  // May only be dirty in persistence context
    entityManager.flush()        // ORM sends UPDATE / error checks to DB
    ...                          // Transaction still open
    COMMIT                       // Marks the transaction as finalized
```

**Flush does not release locks held by the DB for the transaction**, does not force other transactions to see uncommitted data, and is not equivalent to `COMMIT`.

## 7. When Does ORM Flush Occur?

With JPA, `EntityManager.flush()` can be called explicitly. Additionally, depending on **flush mode**, ORM provider, and query type, flushing also happens automatically:

| Timing | What to know |
| --- | --- |
| **Before transaction completion** | For synchronized state under normal rules, the provider must process pending changes to commit. A flush typically occurs before commit. |
| **Before a query needing results consistent with pending changes** | `FlushModeType.AUTO` requires the provider to ensure relevant changes that could affect query results are reflected appropriately; the provider may flush or use another strategy. |
| **When calling `entityManager.flush()`** | Explicitly requests syncing to the DB at that point; still inside the transaction. |
| **With `FlushModeType.COMMIT`** | Primarily syncs at commit; impact of un-flushed changes on pre-commit queries can be provider-dependent and should not be assumed. |

Notes:

- Do not assume **every `SELECT` query** triggers an ORM flush, or that **no query** triggers a flush. Hibernate also has specific rules around query spaces, query types, and APIs used.
- `persist()` does not mean `INSERT` always waits until flush. Some ID generation strategies, especially database-assigned IDs on insert, may cause the provider to execute SQL early to obtain the ID.
- `remove()` or changing entity relationships can also produce different SQL on flush; operation order depends on the provider and mappings.
- Using Spring Data JPA’s `saveAndFlush()` typically triggers a flush before returning; **it does not by itself commit** the active transaction.
- `clear()` merely detaches entities from the persistence context; it is **not** an alternative way to flush. `flush(); clear();` in batch processing has a very different meaning from `clear()` alone, which can discard unsynchronized changes.

## 8. JPA Example: Flush Succeeds Followed by Rollback

The following snippet highlights the difference between flush and commit. The entities `OrderEntity` and `AuditEntry` are properly mapped JPA classes; the code focuses on transaction lifecycle:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderApplicationService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void createOrderWithAudit(String requestId) {
        OrderEntity order = new OrderEntity(requestId);
        entityManager.persist(order);

        // Force ORM to sync pending INSERT/UPDATE to the database.
        entityManager.flush();

        // At this point, the transaction has not committed.
        entityManager.persist(new AuditEntry(requestId, "CREATED"));

        // Illustrate a business failure after flushing.
        throw new IllegalStateException("Confirmation conditions not met");
    }
}
```

In a typical Spring transaction configuration, `IllegalStateException` is a `RuntimeException`, so the transaction rolls back if the exception exits the method through the transaction interceptor. **The flushed `OrderEntity` record is still rolled back with the transaction**; the un-flushed audit record is not committed either. This is the expected outcome of atomicity, not a durability bug.

In tests, run the method inside an actually managed transaction and then **query with a new transaction/connection after the method throws**. Do not simply verify that `flush()` threw no exception and conclude the data persisted durably.

### Why Might Early Flush Sometimes Be Needed?

An explicit flush can be useful when you need to:

- Detect `UNIQUE`, `NOT NULL`, foreign key, or SQL errors checked at execution time early. **Deferred constraints** can still report errors only at commit.
- Detect `@Version` conflicts or update errors before executing additional steps in the same transaction, depending on the provider.
- Ensure a set of changes appears in subsequent queries/SQL per persistence context design.
- Manage persistence context size during bulk writes using deliberate flush/clear strategies.

Early flushing **does not** guarantee all transaction errors have been caught, nor does it transition the transaction into a "succeeded" state.

## 9. JPA `@Version` and Optimistic Locking Checks at Flush

For entities with `@Version`, the ORM typically generates conditional update SQL equivalent to:

```sql
UPDATE products
SET name = :newName,
    version = :nextVersion
WHERE id = :id
  AND version = :previousVersion;
```

If the record was modified by another transaction, the `UPDATE` may affect `0` rows or the DB may raise a conflict/serialization error depending on engine and isolation. The ORM translates this into an optimistic locking exception, which may surface **at `flush()` or `commit()`**.

Design implications:

1. Do not catch a conflict exception at `flush()` and try to keep committing as if the transaction were normal. In JPA, a persistence error can mark the transaction rollback-only, leaving the persistence context unfit to continue.
2. On retry, start a **new transaction** and re-read the data/version to recompute; do not simply call `flush()` a second time on the same failed state.
3. Bulk updates or native SQL bypassing the ORM’s versioning mechanism can break concurrency control guarantees unless versions are explicitly checked and incremented.

Flush helps **bring conflicts to light earlier**, rather than solving the full retry strategy, idempotency, or commit guarantees.

## 10. Flush, Commit, Rollback, and Data Visibility

Suppose Transaction A just called ORM flush to update an order status without committing yet. Transaction B reads the order on a separate connection.

```mermaid
sequenceDiagram
    participant A as Transaction A
    participant DB as Database
    participant B as Transaction B
    A->>DB: UPDATE generated by ORM flush
    DB-->>A: SQL completed
    B->>DB: SELECT order.status
    DB-->>B: Visible status per isolation
    Note over A,DB: A has not committed yet
    A->>DB: ROLLBACK
    DB-->>A: Discard A's updates
    B->>DB: SELECT order.status again
    DB-->>B: Result depends on isolation and snapshot
```

Under common isolation levels such as `READ COMMITTED`, Transaction B normally does not see **uncommitted** updates from A. Lower isolation levels or special mechanisms have different rules. Moreover, even after A commits, B may continue seeing an old snapshot inside a transaction with a stable snapshot; visibility depends on isolation as well, not just flush/commit events.

| Action by A | Effect inside Transaction A | Meaning for Transaction B |
| --- | --- | --- |
| Mutate managed entity, no flush | Changes may exist only in persistence context | B cannot see A’s Java objects |
| `entityManager.flush()` | DB executes uncommitted SQL | B must not assume committed data; also depends on isolation |
| `connection.commit()` or transaction manager commits successfully | Transaction A finished successfully | B can read the result per B’s snapshot/isolation |
| `rollback()` after flush | Changes belonging to Transaction A are discarded | B never receives rolled-back results as committed data |

An executed SQL statement returning success **differs** from a succeeded transaction. In JDBC, `PreparedStatement.executeUpdate()` sends the operation to the database; in ORM, `flush()` can emit that operation. Both still require the transaction to commit if the changes are to endure as business outcomes.

## 11. Do Not Use Flush as a Substitute for Transaction Boundaries

A common mistake:

```java
@Transactional
public void confirmAndNotify(OrderEntity order) {
    order.setStatus(OrderStatus.CONFIRMED);
    entityManager.flush();

    // Mistake: assuming data is committed and sending notification.
    emailClient.sendConfirmation(order.getId());

    // If the transaction later rolls back, the sent email cannot be recalled.
}
```

Even if `flush()` succeeds, email lives outside the DB engine and is not part of the DB transaction. If commit fails, the recipient may have already been notified of an unconfirmed order.

A more reliable design is the **transactional outbox**:

1. Within the same transaction, update the order status and insert an `outbox_event` record describing the notification to emit.
2. Commit the transaction. If it rolls back, both the order state and the outbox event are discarded together.
3. A separate worker reads committed events and sends emails/messages, recording processing state appropriately.
4. Either sender or receiver must handle controlled duplicate delivery, because sending successfully and losing the acknowledgement can cause retries.

This approach does not turn email and the DB into a globally atomic transaction, but it eliminates the gap "DB rolls back while the event still fired because it ran before commit" by coordinating recoverably.

## 12. Performance: Flushing Too Early or Too Often

Flushing carries a cost: moving data across layers, generating SQL, network round-trips, row locks, log I/O, or device synchronization. Thus it should be placed where meaningful.

### For Java I/O

- Leverage appropriate buffer sizes and let streams flush/close at sensible boundaries.
- If writing data needing crash survival, use the appropriate sync mechanism rather than calling `BufferedWriter.flush()` repeatedly.
- Calling `FileChannel.force(true)` after every line can be very expensive; weigh batching writes against durability requirements and understand the maximum acceptable loss.

### For JPA/Hibernate

- Calling `flush()` after every `persist()` can defeat the provider’s SQL batching, increasing round-trips and transaction duration.
- For large batches, flush and `clear()` in chunks to bound managed entities in memory; however, **flush/clear does not commit**. If the entire batch stays in a single transaction, locks/logs and total-batch rollback exposure can still be huge.
- Splitting into multiple smaller transactions requires designing checkpoints, business invariants, idempotency, and handling partial batch commits.
- Do not call `flush()` solely to obtain an ID if the ID generation strategy allocates IDs differently; some `IDENTITY` strategies require early inserts anyway. Check specific provider/driver behavior.
- Flushes can expose write locks earlier in a long transaction. Keeping transactions open during HTTP calls or lengthy computations can increase contention.

Optimize at the right layer: a slow SQL query needs query/index tuning; a long transaction needs boundary review; slow disk writeback needs I/O and durability tuning. Adding more `flush()` calls rarely fixes problems in another layer.

## 13. How to Verify Every Claim

### Experiment 1: Java Buffer Flushed Does Not Prove Durability

1. Write data to a `BufferedOutputStream` and call `flush()`.
2. Read the data back using another handle and confirm the bytes are visible.
3. Explain why this read only proves **current observability**, not recovery after power loss.
4. Compare with a version using `FileChannel.force(true)` and document platform-specific limits.

Do not intentionally cut power or corrupt real data during tests. Crash durability guarantees must be assessed using OS, filesystem, and storage documentation along with proper test procedures.

### Experiment 2: ORM Flush Followed by Rollback

1. Start a real transaction in a test application.
2. `persist()` an entity, call `flush()`, and verify no SQL errors occur at that time.
3. Throw a runtime exception so the transaction rolls back.
4. Open a **new transaction/connection** and confirm the entity does not exist as committed data.

### Experiment 3: Constraint Failure at Flush or Commit

1. Create a constraint violation detectable immediately when SQL runs, such as `UNIQUE`.
2. Observe the ORM raising an error during `flush()`.
3. If the database supports deferred constraints, configure a case that defers checking until commit and compare.
4. Verify the transaction rolls back with no partial data.

### Experiment 4: Data Visibility Between Two Transactions

1. In Transaction A, modify an entity and call `flush()`, keeping the transaction open.
2. In an independent Transaction B, read the record and note the result under the active isolation level.
3. Let A commit and read again in a new transaction; repeat with A rolling back.
4. Explain the difference between **ORM flush**, **commit**, **snapshot**, and **crash durability**.

In Spring, note that `@Transactional` tests roll back by default after the test, which can mislead commit verification. Intentionally design transaction boundaries and independent connections for each measurement.

## 14. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| `BufferedWriter.flush()` means durably written to disk | It mainly pushes the Java buffer to the underlying I/O layer | Understand page cache and use sync/force mechanisms when required |
| `close()` guarantees power-loss safety | Close mainly releases resources, not equivalent to `fsync` | Design durability and crash recovery explicitly |
| `FileChannel.force(true)` makes overwriting a whole file atomic | Force and atomic replacement are two different properties | Use temp files, appropriate atomic moves, and directory metadata durability |
| ORM `flush()` equals commit | Sent SQL still belongs to an unfinished transaction | Place commit/rollback boundaries in the right spot |
| `saveAndFlush()` lets you send emails immediately as if committed | The transaction can still roll back after the method returns | Record an outbox entry in the same transaction and dispatch after commit |
| No error at flush means commit will definitely succeed | Deferred constraint, I/O, or transaction errors can still occur later | Handle commit errors and ambiguous outcome states |
| Calling flush to evict entities from the persistence context | Flush does not detach or clear entities | Use `clear()` deliberately after flush while considering transaction scope |
| Flushing after every insert in a large batch | Can defeat batching benefits and increase round-trips | Flush in suitable batches; monitor memory and transaction duration |
| Raising isolation to make `flush()` more durable | Isolation addresses concurrency phenomena, not log sync policy | Configure engine durability/commit settings, and choose isolation separately |
| Retrying after a network error during commit without reconciling | Commit may have succeeded and cause duplicate processing | Use idempotency keys and check state before retrying |

## 15. Synthesis Exercise: “If Flushed, Is It Safe?”

A Java service processes an order in the following sequence:

```text
1. @Transactional begins
2. entityManager.persist(order)
3. entityManager.flush()
4. Write "ORDER_CREATED" to BufferedWriter then writer.flush()
5. Call external payment service
6. COMMIT DB transaction
7. Return HTTP 200
```

Answer:

1. At step 3, has `order` committed?
2. At step 4, can we assert the log line survives power loss?
3. If payment succeeds at step 5 but the DB rolls back at step 6, do the two earlier flushes preserve consistency?
4. If the connection drops while step 6 is committing, why shouldn't steps 1–6 be re-run automatically?
5. How would you redesign the workflow so each change is recoverable and reconcilable?

**Suggested solution:** `entityManager.flush()` synchronizes SQL inside the open transaction; it does not commit. `writer.flush()` only pushes the Java buffer and is not an `fsync` guarantee. Payment belongs to an external system outside the DB, so a DB rollback cannot revert a captured charge; coordinate `PENDING`/`PAID` states and compensation/reconciliation, often combined with an outbox. A connection error at commit can produce an ambiguous outcome, requiring a unique request key, state lookup, and idempotency. For critical business logs, consider storing events inside the DB transaction itself and dispatching from an outbox after commit.

## 16. Takeaways for Designing Java Persistence

- **Java I/O flush:** pushes buffered content to the underlying stream layer; not by default a device sync.
- **Storage force/sync:** requests syncing data/metadata per platform mechanisms; still depends on filesystem and hardware, and does not turn a group of operations into an atomic transaction.
- **ORM flush:** translates persistence context changes into SQL inside the **current transaction**; neither commit nor per-entity `fsync`.
- **Database commit:** the transaction acceptance boundary; specific durability guarantees rest on log, storage, and replication settings.
- **Rollback after flush remains valid:** data already processed by the DB inside a transaction can be discarded if the transaction has not committed.
- **Errors can arrive late:** some constraints, optimistic locking checks, or commit failures appear at flush/commit depending on provider and engine; uncertain commit states must be reconciled.
- **Design around business invariants:** store data and outbox together in one transaction when needed, dispatch external side effects after commit, and use idempotency for safe retries.

Whenever you encounter a method named `flush`, always identify **the layer buffering the data**, **the destination of the sync operation**, and **what is guaranteed after the method returns**. Answering those three questions prevents confusing "pushed data along" with "committed and durable," helping Java applications handle storage and transaction errors accurately.
