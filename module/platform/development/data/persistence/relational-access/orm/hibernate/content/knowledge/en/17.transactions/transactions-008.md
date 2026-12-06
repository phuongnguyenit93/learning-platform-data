# Impact of Long-Running Transactions on Locks, Connections, and Data Versioning in Hibernate

A transaction is a unit of work that must succeed or fail together. In Hibernate applications, we typically open a transaction, load entities, apply business changes, and let the ORM `flush` SQL statements and commit. Short transactions keep lock retention, connection usage, and concurrency conflicts manageable.

Conversely, a **long-running transaction** can make the system slow or unstable even when every individual SQL statement is fast. For instance, a request opens a transaction, runs `SELECT ... FOR UPDATE`, calls a payment API taking several seconds, and only then commits. Meanwhile, the database may have to hold locks; the connection may remain tied to that request; other transactions updating the same data must wait. With optimistic locking, holding entities longer also increases the chance that an entity holds a stale version when flushed.

This lesson explains three primary consequences of long-running transactions across **Hibernate/JPA, Spring transaction management, and relational databases**:

1. **Locks:** row/table locks or write conflicts are held longer, causing waits, deadlocks, and timeouts.
2. **Connections:** transactions can occupy connections from the connection pool, starving other requests.
3. **Data versioning:** entities and snapshots read early can grow stale; other transactions commit updates; `@Version` detects certain conflicts, while MVCC/isolation governs which snapshots queries see.

The focus is not "every long transaction is wrong," but that **keeping a transaction open longer than actually needed raises costs and risks**. When a business workflow legitimately spans minutes or hours, separate the *business workflow* from *database transactions* using business states, versioning, or messages/events for coordination.

## 1. What Truly Makes a Transaction "Long-Running"?

A transaction's duration is measured from when it **starts** until it **commits or rolls back**. "Long" is relative: a 300 ms transaction can be long in a system handling tens of thousands of requests per second, whereas a multi-second batch job may be acceptable if properly isolated and designed.

There is no fixed threshold applicable to every DBMS and application. Evaluation depends on:

- Target API latency.
- Number of concurrent transactions.
- Read/write ratio and record contention level.
- Connection pool size.
- Database locking model and isolation level.
- Query latency, round-trip count, and data volume processed.
- Whether the transaction performs network calls, reads large files, waits for user input, or sleeps while open.

### 1.1. Distinguishing a Long Transaction from a Long-Lived `Session`

**Hibernate `Session`/JPA `EntityManager`** is the persistence context managing entity identity, dirty checking, and the first-level cache. **Database transaction** is the atomicity boundary for database modifications. They are related, yet **not identical**.

| Component | Role | Must Live as Long as the Transaction? |
|---|---|---|
| Entity object | Java representation of a record | No; can outlive the transaction as detached |
| Persistence context (`Session`/`EntityManager`) | Holds managed entities and snapshots | Not necessarily; transaction-scoped is short, extended/long session can differ |
| Database connection | Channel executing SQL in the DBMS | Borrowed and released per connection handling mode, transaction manager, and pool |
| Database transaction | Boundary for commit/rollback/isolation/locks | Ends upon commit or rollback |
| Business workflow | Multi-step process possibly waiting on users/other systems | May span minutes or days; should not default to one DB transaction |

A long-open `Session` can cause stale entities or accumulate many objects in memory, yet **never assume it always holds a database transaction and JDBC connection for its entire lifetime**. Hibernate supports lazy connection acquisition and environment-specific release modes. Conversely, once a transaction actually opens and runs SQL, it typically holds associated resources until completion.

### 1.2. Example of an Unnecessarily Prolonged Transaction

```java
@Transactional
public void approveInvoice(Long invoiceId) {
    Invoice invoice =
        entityManager.find(Invoice.class, invoiceId);

    invoice.approve();

    // Suppose external HTTP call takes 8 seconds.
    externalAccountingClient.notifyApproval(invoiceId);

    // Transaction still has not ended.
}
```

Even though Hibernate may not emit the `UPDATE` for `invoice.approve()` until the method exits, the transaction and persistence context remain alive across the 8-second I/O wait. If code acquired a pessimistic lock or flushed before calling HTTP, database impact is even worse. If the network hangs for 30 seconds, the transaction risks staying open just as long.

**Never place a slow HTTP call inside a transaction just because both actions sit in one service method.** Determine what truly requires database atomicity and how to notify external systems after commit.

## 2. Lifecycle of a Typical Hibernate Transaction

Spring example:

```java
@Service
public class InvoiceService {
    @PersistenceContext
    private EntityManager entityManager;

    @Transactional
    public void approve(Long invoiceId) {
        Invoice invoice =
            entityManager.find(Invoice.class, invoiceId);

        if (invoice == null) {
            throw new NoSuchElementException(
                "Invoice not found");
        }

        invoice.approve();

        // Hibernate flushes when needed within the transaction.
    }
}
```

Timeline diagram:

```mermaid
sequenceDiagram
    participant Client
    participant Service
    participant ORM as Hibernate
    participant DB as Database

    Client->>Service: approve(invoiceId)
    Note over Service: Transaction begins
    Service->>ORM: find(Invoice, id)
    ORM->>DB: SELECT ...
    DB-->>ORM: Entity, version
    ORM-->>Service: Managed invoice
    Service->>Service: invoice.approve()
    Note over ORM: Dirty state in persistence context
    Service-->>ORM: Business logic finishes
    ORM->>DB: Flush UPDATE ... WHERE version=?
    DB-->>ORM: Update result
    ORM->>DB: COMMIT
    DB-->>ORM: Commit succeeded
    Service-->>Client: Result
```

Exactly when Hibernate sends SQL depends on flush mode, identifier strategy, queries, and mappings. What matters is that **every second spent between opening and closing the transaction** extends resource retention or ages the read version further.

### 2.1. A Long Transaction Can Still Have Very Fast SQL

Suppose:

- SELECT takes 5 ms.
- Java logic takes 2 ms.
- External system call takes 12 seconds.
- UPDATE takes 4 ms.
- COMMIT takes 3 ms.

Total SQL execution time is only a few milliseconds, yet the transaction stayed open over 12 seconds. Slow-query metrics alone will miss this problem. Monitor **transaction duration**, **connection hold time**, and **lock waits**, not merely query execution time.

## 3. First Consequence: Locks Held Too Long

Databases use locks to protect consistency when concurrent transactions read and write shared data. Lock types and retention rules depend on the DBMS, isolation, statements, and indexes.

### 3.1. Row Locks During Updates

An `UPDATE` normally acquires locks on affected rows and holds necessary lock privileges until transaction completion per DBMS rules.

Example of two transactions updating one invoice:

```text
T1: BEGIN
T1: UPDATE invoices SET status = 'APPROVED' WHERE id = 42
T1: ... waits 15 seconds on API call ...
T2: BEGIN
T2: UPDATE invoices SET status = 'CANCELLED' WHERE id = 42
T2: waits for T1 to release lock
T1: COMMIT
T2: proceeds / checks constraints / may fail
```

T2 gets **blocked**, rather than being slow due to a complex query. When many requests modify a "hot" record, lock-wait queues drive up latency across the board.

### 3.2. Pessimistic Locks from `SELECT FOR UPDATE`

In JPA:

```java
Invoice invoice = entityManager.find(
    Invoice.class,
    invoiceId,
    LockModeType.PESSIMISTIC_WRITE
);
```

Hibernate requests the corresponding write lock if supported by the DBMS/driver, typically via syntax like `SELECT ... FOR UPDATE`. When a transaction acquires this lock and then waits on slow I/O or business pauses, other transactions needing a conflicting lock must wait.

```mermaid
sequenceDiagram
    participant T1 as Transaction T1
    participant DB as Database
    participant T2 as Transaction T2

    T1->>DB: SELECT invoice 42 FOR UPDATE
    DB-->>T1: Lock granted
    Note over T1: Slow processing / network wait
    T2->>DB: UPDATE invoice 42
    Note over T2,DB: T2 blocked waiting for lock
    T1->>DB: COMMIT
    Note over DB: T1's lock released
    DB-->>T2: Allowed to proceed if valid
    T2->>DB: COMMIT / ROLLBACK
```

Pessimistic locking fits operations that truly must serialize on a record, yet **transactions must stay short**. Never lock a row when a user opens an edit form and hold it until they click Save.

### 3.3. There Is More Than One Type of Lock

| Conflict / Resource Type | Example | Impact When Transaction Runs Long |
|---|---|---|
| Row locks | `UPDATE` or `SELECT FOR UPDATE` | Other transactions wait to update/lock the row |
| Table / metadata locks | DDL or related structural changes | Migrations/schema operations may be blocked depending on DBMS |
| Gap / range / predicate locks | Certain isolation/lock modes, especially InnoDB | Inserts/updates within the locked range can be blocked |
| Foreign-key-related locks | Inserting child, deleting parent, checking relationships | Transactions touching related rows may block each other |
| Advisory / application locks | Explicitly acquired application locks | Holding too long creates dedicated bottlenecks |
| Deadlock-induced waits | T1 holds A waiting for B; T2 holds B waiting for A | DB must detect/abort one transaction or wait for timeout |

Not all DBMSs use identical lock names or acquisition timing. For example, PostgreSQL and MySQL InnoDB both use MVCC, yet gap locks, predicate locks, range locking, and `SELECT` details differ considerably.

### 3.4. Locks Can Trigger at Flush, Not at Setter Invocation

```java
Invoice invoice =
    entityManager.find(Invoice.class, invoiceId);

invoice.approve(); // Modifies Java state.

entityManager.flush(); // UPDATE sent; DB starts handling locks.
```

For normal managed entities, mutating a Java field does not emit `UPDATE` on that line. The database lock from the SQL update may only start when Hibernate flushes. Still, **never assume operations before flush hold no locks**: `SELECT FOR UPDATE`, native DML, `IDENTITY` inserts, other queries, or explicit locks may have executed already.

If a transaction opens early and flushes only at the end, the `UPDATE` row-lock window may be shorter than flushing early and waiting. Even so, long transactions still hold connections/snapshots and create stale entities; never rely on delaying flush as an excuse to keep transactions overly long.

## 4. Blocked Transactions, Lock Waits, and Deadlocks

### 4.1. Lock Waits Cause Cascading Latency

Suppose multiple workers update a single invoice's status. T1 locks the row and stalls for 10 seconds; T2 arrives and waits; T3 also waits. When incoming requests outpace transaction completion, queues grow and multiple threads stay pinned holding separate connections.

This effect is called **contention**: multiple operations competing for a shared resource. A well-indexed, fast SQL query can still become slow simply waiting on locks.

### 4.2. Deadlocks

A simple deadlock:

```text
T1: UPDATE account A     -- holds lock A
T2: UPDATE account B     -- holds lock B
T1: UPDATE account B     -- waits on T2
T2: UPDATE account A     -- waits on T1
```

```mermaid
flowchart LR
    T1["Transaction T1"] -->|"waits for lock B"| B["Row B"]
    B -->|"held by"| T2["Transaction T2"]
    T2 -->|"waits for lock A"| A["Row A"]
    A -->|"held by"| T1
```

The DBMS detects and resolves deadlocks (or times out), normally choosing one transaction as victim and rolling it back. Long transactions widen the contention window, though short transactions can also deadlock when acquiring locks in opposite orders.

Reduce risk by:

- Updating multiple records in a **consistent lock order**, such as ascending ID.
- Keeping transaction logic short without waiting on external systems.
- Maintaining proper indexes so `UPDATE`/`DELETE` queries do not scan and lock unnecessary rows.
- Choosing optimistic or pessimistic locking matched to contention levels.
- Designing retries for deadlock/serialization conflicts when operations are **idempotent or safely re-runnable**.

**Never retry a failed SQL statement inside the same transaction already aborted by the DB.** Normally roll back that transaction and start **a fresh transaction** to retry the entire business unit, with bounded attempts and backoff.

### 4.3. Different Kinds of Timeouts

| Timeout | What It Limits | When It Triggers |
|---|---|---|
| Connection acquisition timeout | Wait time to borrow a connection from pool | Before obtaining a JDBC connection |
| Lock timeout | How long a statement may wait for a lock | When a needed lock is held by another transaction |
| Query / statement timeout | SQL execution/wait limit per DB/driver | During a statement |
| Transaction timeout | Allowed transaction lifespan per transaction manager/DB | Across the transaction or at commit |
| Network / socket timeout | Wait for DB/socket response | During network communication |

One timeout does not substitute for the others. For instance, a connection pool timeout can happen even with zero slow SQL queries because other long transactions are occupying all connections.

## 5. Second Consequence: Connection Pool Exhaustion

In Spring Boot applications, connection pools are commonly configured via HikariCP or equivalent. Pools enforce a **maximum pool size**; each physical connection incurs cost on both application and DB.

A transaction performing JDBC work typically holds its connection until completion, depending on the transaction manager and connection handling mode. When many long transactions run concurrently, the pool suffers **starvation**: new requests wait for connections even though DB CPU is not maxed out.

### 5.1. Distinguishing Transaction Start from Physical Connection Acquisition

It is not always true that `@Transactional` immediately borrows a connection in every configuration. Hibernate can **acquire connections lazily** when JDBC is first needed, and release modes vary by environment. A transaction that has run no SQL yet may not have borrowed a connection under certain configs.

Once a transaction executes SQL and must maintain consistent transaction state, however, the connection resource is commonly retained across subsequent waits. Therefore:

**Never use lazy connection acquisition as an excuse to put slow I/O inside `@Transactional`.** Keep transaction boundaries tightly wrapped around the atomic database operations.

### 5.2. Illustrating Connection Pool Congestion

Suppose a pool has at most **10 connections**, and each request holds a connection for an average of **10 seconds**. Under a simplified ideal model, capacity is roughly:

\[
\text{Theoretical max throughput}
\approx \frac{\text{Number of connections}}{\text{Hold time per connection}}
\]

That yields roughly `10 / 10 = 1` request/second if each request holds one connection for 10 seconds with no other bottlenecks. Reducing hold time to 100 ms theoretically lets the exact same pool serve orders of magnitude more throughput, subject to database, CPU, I/O, and workload limits.

This is solely an **illustrative model**, not a HikariCP tuning formula or throughput guarantee. The point is that connection hold time directly governs concurrency capacity.

```mermaid
flowchart TB
    subgraph Requests["Concurrent requests"]
      A["Request A<br/>Transaction waiting on HTTP"]
      B["Request B<br/>Transaction waiting on lock"]
      C["Request C<br/>Transaction running slow batch"]
      D["Request D<br/>Wants to query"]
    end
    subgraph Pool["Connection pool - fixed limit"]
      P1["Connection 1 - occupied"]
      P2["Connection 2 - occupied"]
      P3["Connection 3 - occupied"]
    end
    A --> P1
    B --> P2
    C --> P3
    D -->|"waiting for free connection"| Pool
```

### 5.3. Signs of Connection Pool Starvation

Observable symptoms include:

- API latency rising across the board, including lightweight read endpoints.
- `active` connections pinned near pool maximum for extended periods.
- `idle` connections near 0 while `pending`/`waiting` climbs.
- Pool logging connection-acquisition timeouts.
- Thread dumps showing many threads waiting for connections or blocked on external service calls inside transactions.
- DB CPU remaining relatively low; the bottleneck is locks or connection hold time.

**Never treat raising pool size as the default cure.** Too many connections can overload DB threads/processes, worsen contention, and spike memory. Identify why connections are held long and shrink hold times first.

### 5.4. Example Pool Configuration and Metrics

In Spring Boot with HikariCP:

```properties
spring.datasource.hikari.maximum-pool-size=20
spring.datasource.hikari.connection-timeout=3000

# Expose metrics via Actuator/Micrometer if already configured.
management.endpoints.web.exposure.include=health,info,metrics
```

These are **illustrative numbers**, not a universal optimum. Pool sizing depends on application instance count, DB connection limits, workload, and connection hold time.

Metrics such as active/idle/pending connections, acquisition wait time, usage/hold time, and timeout counts can be collected via HikariCP/Micrometer depending on version and observability setup. Never expose sensitive Actuator endpoints publicly just for debugging.

### 5.5. `@Transactional(readOnly = true)` Still Uses Connections

Read-only transactions can cut Hibernate flush/dirty-checking overhead or pass hints to JDBC/DB depending on integration. Still, **read-only does not mean zero JDBC connections**: a `SELECT` query still hits the database.

If a read-only transaction loads data and stays open for minutes processing a CSV, it can still hold connections or snapshots per implementation and starve the pool. Separate data reads from slow CPU/I/O work when semantics allow.

## 6. Third Consequence: Stale Data and Entity Versioning

When a transaction loads an entity, Hibernate keeps a **managed instance** along with a dirty-checking snapshot in the persistence context. If the transaction lingers, other transactions can update the database. T1's entity becomes **stale**—reflecting outdated state while looking valid in RAM.

### 6.1. Stale Data Example in Persistence Context

```text
T1 (long-running):            T2 (short):
BEGIN
SELECT invoice 42
  status = DRAFT
  version = 7
                               BEGIN
                               UPDATE invoice 42
                                  status = APPROVED
                                  version = 8
                               COMMIT
... processing for seconds ...
invoice in T1 still has
  status = DRAFT
  version = 7
```

Within the same persistence context:

```java
Invoice first =
    entityManager.find(Invoice.class, invoiceId);

Invoice again =
    entityManager.find(Invoice.class, invoiceId);

System.out.println(first == again); // true
```

The second `find` returns the same managed instance without automatically re-querying the row. Hibernate is **not a push-sync service updating live Java objects whenever other transactions commit**.

### 6.2. MVCC and Transaction Snapshots

Many relational DBMSs like PostgreSQL and MySQL InnoDB use **MVCC (Multi-Version Concurrency Control)**. Instead of blocking every reader behind every writer, the database retains row versions so readers see a consistent snapshot per engine rules.

While improving concurrency, long-running transactions incur additional MVCC costs:

- Holding an old snapshot long forces the DB to retain older row versions longer, impacting vacuum/garbage collection/undo retention per engine.
- Queries in the same transaction may keep seeing the old snapshot under higher isolation levels even after other transactions commit newer data.
- A subsequent write may hit serialization or optimistic version conflicts because underlying data changed.
- Memory/caches and transaction-tracking resources stay tied up longer.

**MVCC rules are not identical across all DBMSs.** PostgreSQL `READ COMMITTED` normally takes a fresh snapshot per statement; `REPEATABLE READ` maintains a fixed snapshot across the transaction. MySQL InnoDB `REPEATABLE READ` has its own consistent-read and locking-read semantics that do not identically match PostgreSQL. SQL Server supports multiple read-committed/row-versioning modes. Know your target DBMS rather than relying on isolation names as absolute guarantees.

### 6.3. Snapshots and First-Level Cache Are Two Different Mechanisms

Suppose PostgreSQL runs at `READ COMMITTED` and T2 already committed. Inside T1, a **fresh SQL SELECT** can see the new version via its statement snapshot. Yet if the application calls `entityManager.find` for an **already-managed** entity, Hibernate returns the old object from the first-level cache without sending a SELECT.

Thus stale reads have two independent causes:

1. **Database isolation/MVCC:** fresh SQL may see an old snapshot per isolation.
2. **Hibernate persistence context:** SQL may **never be sent** because the entity is already managed.

`entityManager.refresh(entity)` reloads state from the database, yet **never bypasses** DB transaction isolation/snapshots. Inside a fixed-snapshot transaction, `refresh` still will not see newer external commits; a fresh read transaction may be needed.

## 7. `@Version` Detects Conflicts in Long-Running Transactions

Hibernate/JPA supports **optimistic locking** via `@Version`:

```java
@Entity
@Table(name = "invoices")
public class Invoice {
    @Id
    private Long id;

    @Version
    @Column(name = "row_version", nullable = false)
    private long version;

    @Enumerated(EnumType.STRING)
    @Column(name = "status", nullable = false)
    private InvoiceStatus status;

    protected Invoice() {}

    public void approve() {
        if (status != InvoiceStatus.DRAFT) {
            throw new IllegalStateException(
                "Only draft invoices can be approved");
        }
        status = InvoiceStatus.APPROVED;
    }

    public long getVersion() { return version; }
    public InvoiceStatus getStatus() { return status; }
}

public enum InvoiceStatus {
    DRAFT, APPROVED, CANCELLED
}
```

When Hibernate updates a versioned managed entity, the SQL may resemble:

```sql
UPDATE invoices
SET status = ?,
    row_version = ?
WHERE id = ?
  AND row_version = ?;
```

If T1 read version 7 while T2 committed version 8, T1's `UPDATE ... WHERE row_version = 7` matches zero rows. Hibernate throws `OptimisticLockException` or a Spring-translated subclass.

### 7.1. Long Transactions Increase Stale-Version Odds

```mermaid
sequenceDiagram
    participant T1 as T1 - slow processing
    participant DB as Database
    participant T2 as T2 - fast processing

    T1->>DB: SELECT invoice 42, version=7
    DB-->>T1: DRAFT, v7
    Note over T1: Waiting on user / slow work
    T2->>DB: UPDATE invoice 42 WHERE version=7
    DB-->>T2: 1 row, version=8
    T2->>DB: COMMIT
    T1->>DB: UPDATE invoice 42 WHERE version=7
    DB-->>T1: 0 rows / optimistic conflict
    Note over T1: Roll back and handle conflict
```

`@Version` **does not prevent data from becoming stale**; it detects conflicts when the ORM attempts to write in supported flows. The wider the gap between **reading version** and **writing**, the larger the window for another transaction to intervene.

### 7.2. Failures May Surface at Flush or Commit

`invoice.approve()` only modifies a Java field. Hibernate emits SQL at `flush()` or before commit. Thus optimistic conflicts rarely surface right on the domain method call.

```java
invoice.approve();

// SQL may not have run yet here.
entityManager.flush(); // Can throw optimistic conflict.
```

Once an optimistic conflict or database error occurs, the transaction must normally roll back; never manually bump version fields inside a broken transaction and try flushing again.

### 7.3. Do Not Manually Increment Version

```java
@Version
private long version;
```

This is Hibernate/JPA-managed metadata. Never add `setVersion(version + 1)` to work around optimistic locking. When a workflow must force a version check/increment even without field edits, JPA provides lock modes like `OPTIMISTIC_FORCE_INCREMENT` per contract; evaluate its use carefully against domain and transaction semantics.

### 7.4. Limitations of `@Version`

- Bulk JPQL/HQL `UPDATE` does not automatically enforce per-entity versioning like dirty-checked managed updates.
- Native SQL does not check/increment versions unless coded explicitly.
- Database triggers or external writers modifying rows without maintaining the version column break conflict detection.
- Single-entity optimistic locking does not protect cross-table/cross-row invariants.
- `@Version` does not replace `UNIQUE`/FK/`CHECK` constraints or transaction isolation.

When mixing bulk updates with versioned entities, explicitly maintain versions/conditional updates and handle stale managed entities.

## 8. How Do Long Transactions Increase Lost-Update Risk?

A **lost update** occurs when a valid committed change from an earlier transaction is silently overwritten by a later transaction.

Example:

```text
Initial stock quantity: 10

T1 reads: 10
T2 reads: 10
T2 sells 3, writes 7, COMMIT
T1 sells 2, writes 8, COMMIT
Final result: 8 instead of 5
```

If both load the entity and compute new values from stale snapshots without versioning/locking, T1 overwrites T2. Long transactions widen the window for this interleaving.

### 8.1. Optimistic Locking to Detect and Retry

With `@Version`, T1 fails when updating against an outdated version. When retrying, the application must:

1. Roll back the failed transaction.
2. Open a fresh transaction.
3. Reload the latest inventory under suitable isolation.
4. Re-check the "enough stock remaining" rule.
5. Recompute the target quantity.
6. Commit if no further conflict occurs.

Never merely retry `flush()` on the old entity. If the operation has external side effects, ensure idempotency so events/emails are never sent twice.

### 8.2. Atomic Conditional UPDATE

Where appropriate, a database conditional update shrinks the read–write window:

```sql
UPDATE inventory_items
SET quantity = quantity - :amount,
    row_version = row_version + 1
WHERE id = :item_id
  AND quantity >= :amount
  AND row_version = :expected_version;
```

If 1 row is updated, the operation succeeded under all conditions. If 0, stock may be low, version changed, or the ID is missing; distinguish as required by business logic.

This is the **conditional mutation** pattern. It bypasses JPA lifecycle callbacks and entity domain methods, and leaves already-managed instances in the same persistence context stale. Use it only when all needed invariants fit inside the update condition and transaction.

### 8.3. Pessimistic Locking to Serialize

Another option is acquiring `PESSIMISTIC_WRITE` on the inventory row, checking, and updating in a short transaction:

```java
@Transactional
public void reserveStock(Long itemId, int amount) {
    InventoryItem item = entityManager.find(
        InventoryItem.class,
        itemId,
        LockModeType.PESSIMISTIC_WRITE
    );

    if (item == null) {
        throw new NoSuchElementException(
            "Inventory item not found");
    }

    item.reserve(amount);
}
```

This fits high-contention cases or when multiple fields must be read consistently inside the critical section. Yet if `reserve` calls an external API or waits on a user, `PESSIMISTIC_WRITE` holds locks far too long and causes severe contention.

## 9. Long Transactions and Isolation Levels

Isolation levels govern what a transaction sees and which anomalies are prevented. Under long transactions, isolation impacts become much more pronounced.

| Isolation Level | General SQL Meaning | Notes for Long Transactions |
|---|---|---|
| `READ UNCOMMITTED` | Weakest standard isolation; DBMS behavior varies | Many DBMSs do not actually permit dirty reads in this mode |
| `READ COMMITTED` | Avoids reading uncommitted data | Statements within the transaction can see different committed data |
| `REPEATABLE READ` | Restricts non-repeatable reads per standard | Snapshot/locking behavior differs across PostgreSQL, InnoDB, and other engines |
| `SERIALIZABLE` | Outcome equivalent to a serial transaction schedule | Can cause blocking/serialization failures; requires retry design |

Never treat the isolation table as uniform across all DBMSs. PostgreSQL `REPEATABLE READ` uses MVCC snapshots with different serialization-conflict rules than InnoDB; `SERIALIZABLE` algorithms also differ across engines.

### 9.1. Long Snapshots and MVCC Overhead

In MVCC engines, databases keep older row versions to serve active snapshots. A transaction clinging to an old snapshot prevents reclaiming old row versions or extends undo/history retention.

PostgreSQL relies on vacuum to clean dead tuples; long transactions delay reclaiming obsolete versions. In MySQL InnoDB, long-running consistent reads increase undo history/purge lag. Exact mechanics vary, yet **long transactions impose version-retention storage overhead** even without holding blocking row locks the entire time.

### 9.2. Read-Only Transactions Can Also Cause Trouble

A reporting query opening a `REPEATABLE READ` transaction, taking a snapshot, and streaming CSV processing for an hour keeps that snapshot open the entire time. Even without `UPDATE`s, the DB must preserve consistency for that transaction.

Consider:

- Using smaller queries/pages/chunks and ending transactions promptly.
- Reading under an explicit snapshot only when full-dataset consistency is truly required.
- Offloading to read replicas or warehouses when appropriate, accounting for replication lag.
- Avoiding holding cursors/connections/transactions open across slow network file writes.
- When a huge consistent snapshot is mandatory, budgeting its cost and scheduling in an appropriate batch window rather than pretending it is a quick HTTP request.

## 10. Hibernate Persistence Contexts Can Also Bloat in Long Transactions

Besides database resources, Hibernate maintains the **first-level cache**, identity map/dirty-checking snapshots, action queues, and collection snapshots. A transaction loading or persisting huge numbers of entities inflates application heap usage.

### 10.1. Unbounded Batch Example

```java
@Transactional
public void importAll(List<InvoiceInput> inputs) {
    for (InvoiceInput input : inputs) {
        Invoice invoice = convert(input);
        entityManager.persist(invoice);
    }

    // With 200,000 inputs, the persistence context
    // retains vast numbers of entities/actions until commit.
}
```

Very large batches risk:

- Rising heap usage and GC pauses.
- Slow flushes scanning huge numbers of managed entities/collections.
- Long transactions holding connections/snapshots/locks.
- Expensive rollbacks if a failure hits near the end.
- Large DB transaction logs/WAL/undo and increased replication lag depending on engine.

### 10.2. Batching with Periodic Flush/Clear

Technical pattern:

```java
@Transactional
public void importChunk(List<InvoiceInput> chunk) {
    final int flushEvery = 50;

    for (int i = 0; i < chunk.size(); i++) {
        Invoice invoice = convert(chunk.get(i));
        entityManager.persist(invoice);

        if ((i + 1) % flushEvery == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

This limits persistence context memory and enables JDBC batching, yet **flush/clear does not split one transaction into smaller transactions**. If `importChunk` processes one million records inside a single `@Transactional`, the DB transaction stays open until the method returns and commits.

To commit chunks independently, the application must split into multiple transactions:

```text
Read input list
    ↓
Chunk 1 -> transaction 1 -> commit
    ↓
Chunk 2 -> transaction 2 -> commit
    ↓
Chunk 3 -> transaction 3 -> commit
    ...
```

Rethink atomicity: if chunk 3 fails, already-committed chunks 1–2 do not automatically roll back. Use checkpoints, idempotent operations, job state tracking, and resumability.

### 10.3. Batching and Identity Generators

JDBC batching cuts round trips, yet `GenerationType.IDENTITY` often hinders batch inserts because IDs must be generated per insert by the DB. `SEQUENCE` or compatible generators batch much better in several DBMSs/workloads. Never switch ID generators blindly for tuning without verifying schema, ID semantics, and migrations.

## 11. Long Transactions with External I/O: A Common Design Flaw

Inside a transaction, applications sometimes perform non-database work:

- Calling REST/gRPC services on external systems.
- Waiting for payment gateway responses.
- Sending emails or uploading files to object storage.
- Rendering heavy PDFs/Excel files.
- Waiting on message brokers.
- Calling `Thread.sleep(...)` or waiting on external service retries.
- Waiting for user confirmation on web/mobile.

These actions normally **cannot roll back alongside the database** via a standard JPA transaction. Holding the DB transaction open does not make external side effects atomic.

### 11.1. Anti-Pattern: Waiting on External APIs While Holding Locks

```java
@Transactional
public void payInvoice(Long invoiceId) {
    Invoice invoice = entityManager.find(
        Invoice.class,
        invoiceId,
        LockModeType.PESSIMISTIC_WRITE
    );

    invoice.markPaymentPending();

    PaymentResult result =
        paymentGateway.charge(invoice.getAmount());

    invoice.applyPaymentResult(result);
}
```

If the gateway takes 20 seconds, the lock is held for 20 seconds. If the gateway charges successfully yet the DB commit fails, money was collected externally while the invoice remains unupdated—a **distributed consistency problem**, not a flush bug.

### 11.2. Designing with Explicit States and Short Transactions

A widely used pattern:

```mermaid
flowchart TD
    A["Payment request"] --> B["Transaction 1: validate & write PENDING + outbox"]
    B --> C["COMMIT"]
    C --> D["Worker picks up outbox / job"]
    D --> E["Call payment gateway outside DB transaction"]
    E --> F{"Result?"}
    F -- "Success" --> G["Transaction 2: write PAID / event"]
    F -- "Failure" --> H["Transaction 2: FAILED / retry policy"]
    G --> I["COMMIT"]
    H --> I
```

Conceptually simple, real implementations need:

- An idempotency key for payment requests.
- A transactional outbox or reliable job handoff.
- Bounded retries with backoff.
- Reconciliation when gateway outcome is ambiguous.
- Version/state verification before applying outcomes.
- Handling duplicate or late-arriving responses.

**Never simply move the gateway call outside `@Transactional` and assume everything stays atomic.** Design a workflow resilient to partial failures.

## 12. Long Transactions from User Interaction: Never Hold DB Transactions Across Screens

An "edit invoice" screen might stay open for 10 minutes. The mistake is:

1. Opening a DB transaction when the user clicks "Edit."
2. Loading the invoice and holding a lock.
3. Waiting while the user types.
4. Committing only when the user clicks Save.

In normal web apps, never hold a database transaction open across HTTP requests or user think time. Instead:

```text
GET /invoices/42
  -> short read transaction
  -> return DTO { id: 42, version: 7, ... }
  -> end transaction

User edits in browser for 10 minutes

PUT /invoices/42
  -> short write transaction
  -> load current entity/version
  -> compare client-supplied version
  -> apply valid edits
  -> commit
```

### 12.1. DTO Carrying Version

```java
public record InvoiceEditView(
    Long id,
    long version,
    String description,
    BigDecimal amount
) {}

public record UpdateInvoiceCommand(
    Long id,
    long expectedVersion,
    String description
) {}
```

In the service:

```java
@Transactional
public void updateDescription(UpdateInvoiceCommand cmd) {
    Invoice invoice = entityManager.find(
        Invoice.class,
        cmd.id()
    );

    if (invoice == null) {
        throw new NoSuchElementException("Invoice not found");
    }

    if (invoice.getVersion() != cmd.expectedVersion()) {
        throw new ConcurrentModificationException(
            "Invoice changed since it was opened");
    }

    invoice.changeDescription(cmd.description());
    // ORM still checks @Version on flush to block post-check races.
}
```

Checking the version in Java gives earlier, clearer error messages; it **does not replace** the optimistic SQL check at flush, because T2 could commit right after the Java check. When the client version is stale, the API can return HTTP 409 Conflict or 412 Precondition Failed if using `ETag`/`If-Match`.

Never directly `merge` an entire deserialized entity from a request, as omitted client fields could overwrite existing data with nulls.

### 12.2. Extended Persistence Context Does Not Mean Extended Transaction

JPA supports `extended persistence context` in certain application models. It can keep entities managed across multiple steps, yet **never justifies holding database transactions and row locks open across user interactions**. State can still become stale and requires version/conflict handling upon final write.

For most Spring web applications, short transactions plus DTOs are cleaner and easier to operate.

## 13. Spring `@Transactional` and Transaction Duration

In Spring Boot, `@Transactional` usually establishes a transaction boundary around a method when invoked through the framework's proxy/transaction infrastructure.

### 13.1. Wrap Only the Steps That Truly Need Atomicity

Avoid:

```java
@Transactional
public InvoiceResponse processInvoice(Long invoiceId) {
    Invoice invoice =
        invoiceRepository.findById(invoiceId).orElseThrow();

    ExternalProfile profile = externalClient.fetchProfile();
    byte[] attachment = reportRenderer.render(profile);
    objectStorage.upload(attachment);

    invoice.approve();

    return toResponse(invoice);
}
```

Here the transaction wraps network calls, rendering, and uploads that need not be atomic with the DB. Better to narrow the boundary:

```java
public InvoiceResponse processInvoice(Long invoiceId) {
    ExternalProfile profile =
        externalClient.fetchProfile();

    byte[] attachment =
        reportRenderer.render(profile);

    String objectKey =
        objectStorage.upload(attachment);

    return invoiceTxService.approveWithAttachment(
        invoiceId, objectKey
    );
}
```

```java
@Service
public class InvoiceTxService {
    @Transactional
    public InvoiceResponse approveWithAttachment(
            Long invoiceId, String objectKey) {

        Invoice invoice =
            invoiceRepository.findById(invoiceId)
                .orElseThrow();

        invoice.attachDocument(objectKey);
        invoice.approve();

        return toResponse(invoice);
    }
}
```

This shortens the transaction, **yet note the upload already happened before commit**; if the DB commit fails, an orphan file remains. Add cleanup, outbox, a `PENDING` state, or compensation if high consistency is needed. `approveWithAttachment` must be called through a Spring-managed bean/proxy for the transaction annotation to work under normal proxy rules.

### 13.2. Self-Invocation May Not Start a New Transaction

In standard Spring proxy mode, calling a `@Transactional` method from another method **on the same `this` object** bypasses the proxy, so the inner annotation is ignored:

```java
public void outer() {
    innerTransactionalMethod(); // May bypass proxy.
}

@Transactional
public void innerTransactionalMethod() {
    // ...
}
```

To genuinely separate transactions, extract to another bean, use `TransactionTemplate`, or configure suitable transaction management. Never assume adding `@Transactional` to a private/internal method creates a new boundary.

### 13.3. `@Transactional(timeout = ...)`

```java
@Transactional(timeout = 5)
public void updateInvoice(Long id) {
    // Short DB work.
}
```

Spring transaction timeouts are specified in seconds per API contract, yet enforcement depends on the transaction manager, JDBC driver, and DBMS. Sometimes timeouts apply to SQL statements or mark the transaction rollback-only; **never treat this as a kill switch immediately halting stuck Java code**.

Configure separate timeouts for HTTP clients, DB lock waits, JDBC queries, connection pools, and external services. Once a transaction times out or turns rollback-only, roll back and start a new transaction when appropriate.

### 13.4. `REQUIRES_NEW` Propagation and Connection Pool Pressure

An open transaction calling a `REQUIRES_NEW` service suspends the outer transaction and starts an independent one. Depending on the transaction manager and connection handling, the request may borrow **an additional connection** while the outer transaction still holds its own.

If enough concurrent threads hold outer connections while waiting for a connection for inner `REQUIRES_NEW`, the pool can exhaust completely—even creating a pool-level resource deadlock.

```java
@Transactional
public void outerOperation() {
    updateOuterEntity();
    auditService.writeAuditInNewTransaction();
}
```

```java
@Service
public class AuditService {
    @Transactional(
        propagation = Propagation.REQUIRES_NEW
    )
    public void writeAuditInNewTransaction() {
        // Separate transaction.
    }
}
```

`REQUIRES_NEW` also alters **commit semantics**: the inner transaction can commit even if the outer transaction later rolls back. If the audit must strictly reflect committed outer state, use a fitting pattern rather than using `REQUIRES_NEW` just to "force a flush."

## 14. Open Session in View (OSIV) and Long Requests

Some web applications enable Open Session in View to keep the persistence context open until the end of the HTTP request. It lets views/controllers access lazy associations without immediate detached errors, yet can hide SQL queries outside the service layer.

**OSIV does not mean holding a database transaction open across the entire request in all setups.** Still, depending on connection release, lazy queries, and transactions, it can add connection/pool pressure or cause unpredictable lazy loading.

Controls to keep:

- Never use OSIV as an excuse to skip designing fetch plans and DTOs.
- Avoid arbitrary lazy loading in serializers causing N+1 queries.
- Never assume keeping a `Session` open gives fresh data; first-level cache can still hold stale entities.
- Never claim "OSIV enabled means every request holds locks until the response finishes"—check actual transaction boundaries.
- For streaming responses or requests making external calls, be extra careful not to hold transactional/persistence resources unnecessarily.

In most services, loading needed data in a short transaction and mapping to DTOs before exiting the service is much more observable and tunable.

## 15. Breaking Long Transactions into Short Units

Not all tasks fit into one short transaction—especially million-record imports, reconciliations, or multi-stage workflows. Instead, break **database transactions** into meaningful units rather than wrapping everything in one huge transaction.

### 15.1. Chunk Processing

Import job example:

```text
Input 100,000 records
       ↓
Validate before writing
       ↓
Chunk 1: 500 records -> transaction -> commit
       ↓
Record checkpoint
       ↓
Chunk 2: 500 records -> transaction -> commit
       ↓
...
```

Benefits:

- Each transaction holds locks/snapshots/connections briefly.
- Rolling back one chunk costs far less than rolling back the entire job.
- Persistence context memory stays bounded per chunk.
- Easier progress tracking and resumption.

Trade-offs:

- The job is no longer atomic across all 100,000 records.
- Partial completion states must be explicitly modeled.
- Deduplication and idempotency keys may be needed.
- Multi-worker execution requires work-claiming and concurrency protection.
- Checkpoints and chunk data must stay consistent; never write a checkpoint before its chunk commits uncontrollably.

### 15.2. `TransactionTemplate` for Batch Boundaries

When explicit programmatic boundaries are needed in Spring:

```java
@Service
public class InvoiceImportService {

    private final TransactionTemplate txTemplate;
    private final InvoiceWriter writer;

    public InvoiceImportService(
            PlatformTransactionManager transactionManager,
            InvoiceWriter writer) {

        this.txTemplate =
            new TransactionTemplate(transactionManager);
        this.writer = writer;
    }

    public void importAll(List<InvoiceInput> inputs) {
        for (List<InvoiceInput> chunk : partition(inputs, 200)) {
            txTemplate.executeWithoutResult(status -> {
                writer.persistChunk(chunk);
            });
        }
    }
}
```

`partition(...)` is an application-provided helper, not a Jakarta Persistence API. In this example, `importAll` must not be called inside an existing transaction if each `txTemplate.execute...` is meant to open its own transaction under `PROPAGATION_REQUIRED`; if an outer transaction already exists, it would join that outer transaction rather than creating a new one. Configure propagation and transaction ownership accurately.

### 15.3. Proper Atomicity Boundaries Matter More Than Row Counts

Do not commit every 200 rows blindly. Identify **the data unit that must stay consistent together**: an invoice with its line items, a transfer between two accounts, an order with its reservation, or an independent import chunk.

Splitting a transaction across an invariant requiring atomicity corrupts data. When a multi-step workflow cannot live in one DB transaction, design a state machine, saga, or compensation instead of slicing arbitrarily.

## 16. Pessimistic vs. Optimistic Locking When Transactions Can Run Long

Comparing both strategies:

| Criterion | Optimistic Locking (`@Version`) | Pessimistic Locking (`PESSIMISTIC_WRITE`) |
|---|---|---|
| Conflict handling | Allows concurrency, detects version conflicts at write time | Attempts to acquire lock before entering critical section |
| DB lock held from read | Does not hold write row locks merely from reading | Can hold lock from acquisition until transaction end |
| When contention is rare | Usually efficient with minimal blocking | May hold unnecessary locks |
| When contention is very high | Can suffer many conflicts/retries | Serializes access yet increases wait times |
| Long-running transactions | Versions easily go stale, spiking conflicts | Locks held long, blocking other requests |
| Execution requirements | Proper `@Version`/query versioning, retry policy | Short transactions, lock ordering, timeouts, bounded row locks |
| Long UI edit sessions | Pass version tokens across requests | Never hold locks waiting on users |

**Neither strategy makes long transactions free.** Optimistic reduces blocking yet raises retry rates under concurrent writes; pessimistic avoids overwritten edits yet can stall the system under concurrent load.

## 17. Avoiding "Idle in Transaction"

A dangerous state occurs when **a transaction is open and has executed SQL, yet the application performs no DB work for a long period**, e.g., waiting on an HTTP response.

In PostgreSQL, monitoring views show sessions in the `idle in transaction` state. This does not mean a slow query is running; the connection sits inside an open transaction while currently executing no statement.

Consequences include:

- Retaining previously acquired locks.
- Holding transaction/snapshot resources.
- Interfering with vacuum or causing bloat depending on the DB engine.
- Tying up pool connections and starving other requests.
- Complicating diagnosis because slow-SQL logs show no 20-second query.

### 17.1. Database-Level Idle Transaction Limits

Some DBMSs support timeouts for sessions idle in transaction. PostgreSQL provides `idle_in_transaction_session_timeout`. Depending on the environment, setting an appropriate limit prevents forgotten sessions from holding transactions open forever.

However, **DB-level timeouts are a last-resort guardrail**, not a substitute for proper application transaction boundaries. When the DB terminates a session, the application hits connection/transaction errors and must roll back and clean up per framework rules.

### 17.2. Even When No Query Is Running, Locks May Still Exist

Never see `state=idle` in monitoring and assume the DB is unblocked. An `idle in transaction` session may be running zero SQL at the moment of inspection yet still hold locks until commit or rollback if acquired earlier.

## 18. Observing and Diagnosing Long Transactions

Any transaction-heavy system needs visibility across **three layers**: application/ORM, connection pool, and database.

### 18.1. Application and Hibernate

Track:

- Execution duration of `@Transactional` service methods.
- Time spent waiting on external APIs inside transactions.
- Entities loaded/modified per transaction and batch sizes.
- Flush counts and flush durations.
- Rates of `OptimisticLockException`, deadlocks, and serialization failures.
- Transaction rollback rates and timeout counts.
- N+1 queries inflating transaction times.

Hibernate provides SQL logging and statistics depending on release/config:

```properties
logging.level.org.hibernate.SQL=DEBUG
spring.jpa.properties.hibernate.generate_statistics=true
```

Enable deep logging only in appropriate environments. Bind parameter logs can expose PII/secrets; never turn on full parameter tracing carelessly in production.

### 18.2. HikariCP / Connection Pool

Monitor:

- Active, idle, and pending connections.
- Connection acquisition wait time.
- Connection usage/hold duration.
- Connection timeout counts.
- Maximum pool size relative to DB limits and app instance count.
- Threads borrowing connections while blocked on networking or business logic.

Pool leak detection flags long-held connections, yet **long hold time is not always a connection leak**. A valid slow transaction can also trigger leak warnings. Inspect stack traces and transaction durations before concluding code forgot to close a connection.

### 18.3. Database: PostgreSQL Example

A basic PostgreSQL inspection query when the account has permission to read session metadata:

```sql
SELECT
    pid,
    state,
    wait_event_type,
    wait_event,
    now() - xact_start AS transaction_age,
    now() - query_start AS query_age,
    application_name
FROM pg_stat_activity
WHERE xact_start IS NOT NULL
ORDER BY xact_start;
```

Columns:

- `transaction_age`: age of the currently open transaction.
- `state`: `active`, `idle in transaction`, and other states.
- `wait_event_type`/`wait_event`: type of resource currently awaited.
- `query_age`: age of the current/last query metadata; **never equate this with DB transaction duration**.

To diagnose blocked sessions, use `pg_locks`, `pg_stat_activity`, and `pg_blocking_pids(pid)` per PostgreSQL documentation and permissions. Never kill production backends recklessly without understanding rollback consequences and transaction ownership.

### 18.4. MySQL/InnoDB and Other Engines

MySQL exposes InnoDB transaction, lock wait, Performance Schema, and process/session views depending on version. SQL Server provides DMVs for locks/waits/transactions; Oracle provides corresponding system views. Table names, privileges, and semantics vary; never apply PostgreSQL monitoring queries blindly across other DBMSs.

### 18.5. Correlation IDs and Timelines

When investigating a slow request, a timeline reveals far more than a single slow-SQL log line:

```text
12:00:00.000 request started
12:00:00.005 @Transactional entered
12:00:00.010 SELECT invoice
12:00:00.015 row lock acquired
12:00:00.020 external gateway call started
12:00:10.050 gateway returned
12:00:10.055 UPDATE/flush
12:00:10.061 COMMIT
12:00:10.064 response sent
```

Looking only at the 6 ms `UPDATE` hides the nearly 10-second lock hold. Correlate application traces, pool metrics, and DB wait events.

## 19. N+1, Lazy Loading, and Long Transactions

Even a read transaction can drag on simply because the ORM fires excessive queries navigating lazy associations:

```java
@Transactional(readOnly = true)
public List<InvoiceDto> listInvoices() {
    List<Invoice> invoices =
        entityManager.createQuery(
            "from Invoice i",
            Invoice.class
        ).getResultList();

    return invoices.stream()
        .map(i -> new InvoiceDto(
            i.getId(),
            i.getCustomer().getName()
        ))
        .toList();
}
```

If `customer` is lazy and uninitialized, the loop issues many extra SELECTs. This lengthens transaction duration and connection occupancy even with zero writes.

Fixes depending on the use case:

- JPQL constructor projections fetching only needed columns.
- `JOIN FETCH` or entity graphs when full entity graphs are needed.
- Batch fetching tuned to mappings and volume.
- Pagination and bounded row counts.
- Never serialize entity graphs directly outside the transaction unintentionally.

Never "fix" N+1 by keeping transactions open longer; fix the fetch plan and query.

## 20. Fresh Data After Commit: `refresh` and Transaction Isolation

Suppose a long transaction loaded an invoice at version 7, and T2 updated it and committed. T1 wants the new data:

```java
entityManager.refresh(invoice);
```

`refresh` asks the provider to reload the entity from the DB, with key caveats:

- The entity must be managed or satisfy provider contracts.
- Unflushed Java edits on that entity may be overwritten.
- Transaction isolation governs which snapshot the fresh SQL SELECT sees.
- If the transaction is already rollback-only due to an error, `refresh` cannot salvage it.
- Second-level/query caches and external data sources carry their own semantics.

When needing to re-process using post-commit state from T2, a clean pattern is:

1. Roll back/close T1 on conflict.
2. Start a fresh transaction.
3. Load the fresh entity.
4. Re-evaluate business preconditions.
5. Apply updates and commit.

Never try to "cure" stale state by calling `find` repeatedly inside the same persistence context.

## 21. Impact on Replicas, Replication Lag, and Consistency

Large or very long write transactions can stress log/replication pipelines and DB resources depending on the engine. Furthermore, when reading from **read replicas**, data may lag behind the primary even after primary transactions commit.

Distinguish this from stale first-level cache or MVCC snapshots:

| Source of Stale Data | Mechanism | Remedy |
|---|---|---|
| Already-loaded managed entity | Hibernate first-level cache | Refresh/clear or new transaction/context |
| Transaction snapshot | Isolation / MVCC | Fresh transaction / suitable isolation |
| Lagging read replica | Replication hasn't applied latest commits | Read-your-writes routing to primary or waiting for replay per design |
| Unrefreshed materialized view | Precomputed summary data | Refresh policy and freshness model |
| Second-level / query cache | Cache entry not yet invalidated/expired | Accurate eviction / TTL / invalidation |

A short transaction does not automatically make all replicas or cached queries reflect the latest commit. Define explicit consistency targets per use case.

## 22. Case Study: Updating Order Status Across Multiple Workers

Suppose workers process orders:

```text
Order PENDING
  -> worker picks up task
  -> calls external system
  -> writes DONE/FAILED
```

### 22.1. Holding the Transaction Open Throughout

```java
@Transactional
public void processOrder(Long id) {
    Order order = entityManager.find(
        Order.class,
        id,
        LockModeType.PESSIMISTIC_WRITE
    );

    ExternalResult result = externalService.call(order);
    order.apply(result);
}
```

Likely consequences:

- Worker holds a row lock across slow network calls.
- Other workers stall waiting on the same row.
- Connection pool stays occupied.
- External call may succeed while DB rolls back.
- Timeouts or thread cancellations leave complex error states.

### 22.2. Splitting into Claim–Process–Complete

```text
Transaction 1 (short):
  UPDATE order
  SET status = PROCESSING, claimed_by = worker
  WHERE status = PENDING
  -> commit

No DB transaction open:
  Call external service with idempotency key

Transaction 2 (short):
  Verify status/lease/version
  UPDATE order SET status = DONE/FAILED
  -> commit
```

Some designs add **lease timeouts**, heartbeats, claim tokens, or `SELECT FOR UPDATE SKIP LOCKED` (DBMS-specific) to distribute jobs. If a worker dies after claiming, `PROCESSING` records need a recovery/reclaim mechanism; on retries, external calls must be idempotent or reconciled.

In this model, each database transaction stays short while the **long business workflow** is governed by a state machine and idempotency rather than long-held DB locks.

## 23. Common Misconceptions

### "Long Transactions Are Only Dangerous If Queries Are Slow"

No. SQL can be fast while the transaction stalls on external APIs, user input, or holds snapshots/connections/locks for long periods. Measure transaction duration and connection hold time.

### "Just Increase Maximum Pool Size"

Raising pool size may temporarily reduce wait times yet can overload the DB with connections and intensify lock contention. Shrink connection hold times and fix transaction boundaries first.

### "With `@Version`, Concurrency Issues Disappear"

`@Version` detects certain entity overwrites yet does not prevent stale in-memory data, guard arbitrary bulk/native writes, or enforce cross-row invariants. Long transactions still raise conflict rates.

### "`READ COMMITTED` Always Shows Managed Entities the Latest Version"

A fresh SQL query can see newer snapshots per DBMS, yet `entityManager.find` inside the same persistence context can return the already-managed entity without issuing SQL.

### "`REPEATABLE READ` Has Zero Cost"

Holding a stable snapshot in a long transaction increases MVCC/undo/vacuum overhead and can trigger write conflicts at transaction end depending on the engine.

### "`@Transactional(readOnly=true)` Does Not Acquire a Connection"

`SELECT` queries still need DB connections. Read-only optimizes flushing yet does not eliminate I/O, snapshots, or connection usage.

### "Keeping a `Session` Open Long Always Holds Row Locks"

Not necessarily. Session lifetime differs from database transaction lifetime; row locks depend on SQL and active transactions. Inspect actual configuration and runtime behavior.

### "Flushing Early Commits Earlier"

No. Flush syncs SQL without committing. Flushing early and then waiting on slow external steps can actually hold row locks even longer.

### "After Rollback, Java Objects Revert Automatically"

Not by default. Objects often retain mutated fields; after an error, persistence contexts should generally not be reused as valid transactions.

### "Just Retry the Deadlocked `UPDATE` Statement"

Normally you must roll back the failed transaction and rerun the entire business unit in a fresh transaction with bounded retries, backoff, and idempotent external effects.

### "Setting `timeout=5` in `@Transactional` Guarantees Requests Finish Within 5 Seconds"

Timeout enforcement depends on transaction manager/DB/driver and does not always interrupt Java I/O. Configure HTTP, SQL, lock, and connection pool timeouts independently.

### "`REQUIRES_NEW` Always Reduces Lock Hold Time"

An independent inner transaction adds connection pressure while the outer one stays open. Never treat propagation as an automatic performance optimization without understanding commit semantics and pool capacity.

### "Batch `flush`/`clear` Every 50 Entities Commits Every 50 Entities"

No. `flush()`/`clear()` does not split transactions. Committing per chunk requires distinct transaction boundaries.

### "`PESSIMISTIC_WRITE` Fits Locking Records Until the User Clicks Save"

Never hold DB locks across lengthy UI edit sessions. Use versions/ETags and a short transaction when the user submits changes.

### "With OSIV Enabled, Every Request Holds a Transaction Until Response Completion"

OSIV keeps the persistence context open per deployment model, yet does not mandate holding a DB transaction across the entire request. Separate `Session`, connection, and transaction concepts.

## 24. Design Process to Avoid Long-Running Transactions

A practical checklist:

1. **Identify mandatory atomic units.** Which rows must commit/roll back together?
2. **Spot every blocking step.** HTTP/gRPC, files, PDFs, queues, sleeps, user interactions, network retries, and heavy CPU processing.
3. **Wrap transactions tightly around DB work.** Validate/prepare inputs before opening a transaction if DB snapshots aren't needed; trigger external side effects after commit or via outbox.
4. **Prefer managed entities + domain methods for complex logic.** Use optimistic versioning to detect conflicts.
5. **Acquire pessimistic locks deliberately.** Lock as late as possible and release promptly via commit/rollback.
6. **Keep queries efficient.** Good indexes, proper fetch plans, zero N+1s, bounded rows and round trips.
7. **Configure layered timeouts.** Pool acquisition, lock waits, SQL/statements, transactions, and external HTTP.
8. **Design bounded retries.** Roll back failed transaction, start a fresh transaction, enforce idempotency and backoff for deadlocks/serialization/optimistic conflicts.
9. **Batch by atomicity.** Commit valid units, save checkpoints, and handle partial completion.
10. **Monitor production.** Transaction age, idle-in-transaction, lock waits, pool active/pending, Hibernate flushes, version conflicts, and slow requests.
11. **Define freshness policies.** First-level cache, MVCC, replicas, and materialized views introduce distinct staleness modes.
12. **Test against the real DBMS.** PostgreSQL, MySQL, SQL Server, and Oracle differ in isolation, locking, and timeouts.

### 24.1. Strategy Selection by Use Case

| Use Case | Usually Suitable Strategy | Caution |
|---|---|---|
| Update one entity in a short request | `@Transactional` + managed entity + `@Version` | Handle retries/feedback on optimistic conflict |
| Simple conditional state transition | Conditional `UPDATE` with state/version predicates | Bulk SQL skips callbacks/domain methods |
| Lock a high-contention resource for update | `PESSIMISTIC_WRITE` in a short transaction | Lock waits, deadlocks, DB-specific behavior |
| User edits a form over several minutes | DTO + version/ETag; short transaction on Save | Never hold transactions/locks between requests |
| Calling a payment gateway | State machine + outbox/idempotency | Partial failures and reconciliation |
| Importing millions of rows | Chunked transactions + checkpoints | No whole-job atomicity; need resume/dedup |
| Read-heavy dashboard | DTO/projections, pagination, read-only | Connection/snapshot/replica freshness |
| Worker processing slow jobs | Short claim/lease → process outside tx → short complete | Retries, lease expiry, idempotency |
| Reporting transaction needing large snapshot | Explicitly designed isolation/snapshot | MVCC retention, connections, and performance |

## 25. Conclusion

**Long-running transactions extend how long the system must guard incomplete state.** That drives three core impacts:

- **Locks:** row locks, write conflicts, lock waits, and deadlocks persist longer, blocking concurrent transactions.
- **Connections:** database connections stay occupied longer, causing connection pool starvation, timeouts, and falling throughput.
- **Data versioning:** Hibernate entities and DB snapshots age; `@Version` catches conflicts at update time yet never refreshes stale data, while MVCC/isolation increases history/snapshot maintenance cost.

Crucially, **never equate business workflow duration with DB transaction duration**. A workflow can span 10 minutes yet consist of several millisecond-long transactions linked via states, versions, idempotency, and reliable events. Conversely, a 20-line service method can hold a transaction open for 20 seconds if it waits on a network call.

With Hibernate, wrap `@Transactional` around **the data operations that truly need atomicity**, keep pessimistic locks short, use optimistic versions across long edit flows, chunk batches into committable units, and monitor transaction age, lock waits, and pool metrics. Short transaction design not only improves speed, it lowers conflict rates and makes failures far easier to diagnose.

### Version-Specific Reference Documentation

- [Hibernate ORM User Guide](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html) — transactions, persistence context, flushing, optimistic/pessimistic locking, batching, and connection handling.
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/) — `EntityManager`, `@Version`, `LockModeType`, transactions, and isolation-related semantics.
- [Spring Framework Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html) — `@Transactional`, propagation, timeouts, and transaction boundaries.
- [HikariCP Documentation](https://github.com/brettwooldridge/HikariCP) — pool sizing, connection timeouts, and connection metrics.
- [PostgreSQL Documentation: Explicit Locking](https://www.postgresql.org/docs/current/explicit-locking.html) — row/table locks and deadlocks.
- [PostgreSQL Documentation: Transaction Isolation](https://www.postgresql.org/docs/current/transaction-iso.html) — snapshots, isolation, and serialization.
- [MySQL Reference Manual: InnoDB Transaction Isolation Levels](https://dev.mysql.com/doc/refman/8.4/en/innodb-transaction-isolation-levels.html) — isolation and locking reads in InnoDB.

Exact locking, MVCC, timeout, and connection release behavior depend on your DBMS, JDBC driver, Spring transaction manager, and Hibernate version. Verify your deployed technology stack before making assumptions about concurrent behavior or physical connection counts.
