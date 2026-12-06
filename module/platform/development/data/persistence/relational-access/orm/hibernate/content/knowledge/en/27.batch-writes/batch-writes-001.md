# Distinguishing JDBC Batching, Bulk DML, and Chunked Entity Processing

In Java applications using Hibernate ORM, the requirement for "batch writing" often appears when inserting tens of thousands of events, updating the status of many orders, deleting expired data, or synchronizing data from another system. The issue is that the phrase **batch processing** can refer to three different techniques:

1. **JDBC batching:** grouping multiple executions of SQL statements with the same shape into batches at the JDBC layer, reducing the number of round trips to the database.
2. **Bulk DML:** sending a set-based `UPDATE`/`DELETE` command (or a bulk insert depending on Hibernate/SQL capabilities) so the database processes multiple rows itself.
3. **Chunked entity processing:** loading or creating a small group of entities, applying the ORM lifecycle to each entity, then calling `flush()`/`clear()` and continuing with the next group.

All three can process many records, but they are **not synonymous and not unconditionally interchangeable**. JDBC batching and chunk processing can also be used **at the same time**: each entity still goes through the Hibernate lifecycle, while the `INSERT`/`UPDATE`/`DELETE` SQL statements are sent via JDBC in batches.

Choosing the wrong technique can lead to:

- Missing optimization opportunities by only calling `saveAll()` without JDBC batching.
- Consuming excessive RAM by loading 500,000 managed entities into a single persistence context.
- Bypassing `@PreUpdate`, `@PreRemove`, cascades, or auditing when switching to bulk DML.
- Reading stale state because bulk queries do not synchronize the first-level cache.
- Failing to detect optimistic locking conflicts as expected.
- Locking too many rows for too long in a single transaction, causing deadlocks or replication lag.
- Skipping rows when using offset pagination on a dataset being modified or deleted.

This lesson places the three techniques side by side, explaining SQL flows, Hibernate configuration, transaction boundaries, error handling, and how to choose based on business semantics.

## 1. One problem, three ways of thinking

Suppose the system stores `ActivityLog`. Each log has a creation timestamp and an archived flag:

```java
@Entity
@Table(name = "activity_logs")
public class ActivityLog {

    @Id
    @GeneratedValue(strategy = GenerationType.SEQUENCE)
    private Long id;

    @Column(nullable = false)
    private Instant createdAt;

    @Column(nullable = false)
    private boolean archived;

    @Version
    private long version;

    protected ActivityLog() {}

    public ActivityLog(Instant createdAt) {
        this.createdAt = createdAt;
        this.archived = false;
    }

    public Long getId() {
        return id;
    }

    public boolean isArchived() {
        return archived;
    }

    public void archive() {
        if (!archived) {
            archived = true;
        }
    }
}
```

Task: mark 100,000 logs before `cutoff` as archived.

### Approach A: entity-by-entity

```java
List<ActivityLog> logs = entityManager.createQuery("""
    select l from ActivityLog l
    where l.createdAt < :cutoff
      and l.archived = false
    """, ActivityLog.class)
    .setParameter("cutoff", cutoff)
    .getResultList();

for (ActivityLog log : logs) {
    log.archive();
}
```

Hibernate tracks each managed entity and generates an `UPDATE` on flush. With 100,000 entities held simultaneously, memory and dirty checking can become very expensive.

### Approach B: bulk JPQL UPDATE

```java
int affected = entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true
    where l.createdAt < :cutoff
      and l.archived = false
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

The database processes a set of rows matching the predicate. No 100,000 Java entities are hydrated or have `archive()` called on them.

### Approach C: entity-by-entity in chunks, optionally with JDBC batching

```text
Load 200 entities -> call archive() on each entity
   -> flush (Hibernate emits UPDATEs)
   -> clear (release managed state)
   -> load next 200 entities
   -> ...
```

In approach C, **chunking** bounds memory and the number of concurrently managed entities. If `hibernate.jdbc.batch_size` is enabled and the SQL statements are compatible, Hibernate can use **JDBC batching** directly within the flush step of each chunk.

This demonstrates that **chunk processing and JDBC batching are two independent axes**, not two names for the same operation.

## 2. Quick comparison table

| Criterion | JDBC batching via ORM | Bulk JPQL/HQL/SQL | Chunked entity processing |
|---|---|---|---|
| Unit of thought | Multiple SQL executions with the same shape | One set-based mutation | A bounded number of entities per pass |
| Hydrate entities? | Depends on operation, usually yes for update/delete | Not needed | Yes if processing existing entities |
| Persistence context? | Yes when using Hibernate stateful Session | Query runs in context but bypasses per-entity state | Yes, cleared via flush/clear |
| Entity callbacks/listeners | Yes per lifecycle | Not invoked per entity | Yes per lifecycle |
| ORM cascade | Yes per mapping | Does not run automatically | Yes per mapping |
| Optimistic `@Version` | Per entity operations | Does not automatically check/increment version | Per entity operations |
| Logical SQL count | Multiple executions, sent in batches | Fewer set-based statements | Multiple executions; can be batched |
| Hibernate RAM | Depends on number of managed entities | Usually low | Bounded by chunk |
| SQL predicate | Usually by ID and version | By dataset condition | SELECT by condition, UPDATE/DELETE by entity |
| Key strength | Reduces round trips, preserves lifecycle | Set-based throughput | Bounds RAM, preserves lifecycle |
| Key risk | Cannot batch due to SQL shape/generator | Bypasses lifecycle, stale context | Many SELECTs, long transaction/skipped rows |

**There is no universal winner.** You must determine which semantics the operation needs to preserve before optimizing throughput.

## 3. What is JDBC batching actually?

JDBC provides the ability to add multiple statement executions to a batch:

```java
try (PreparedStatement statement = connection.prepareStatement(
        "update activity_logs set archived = ? where id = ?")) {

    for (Long id : ids) {
        statement.setBoolean(1, true);
        statement.setLong(2, id);
        statement.addBatch();
    }

    int[] updateCounts = statement.executeBatch();
}
```

Each `addBatch()` stores a set of bind values for the **same SQL statement**. `executeBatch()` asks the driver to execute those items in a batch.

Conceptually:

```text
Without batching:
  send UPDATE(id=1)  -> database
  send UPDATE(id=2)  -> database
  send UPDATE(id=3)  -> database

With batching:
  prepare UPDATE
  addBatch(id=1)
  addBatch(id=2)
  addBatch(id=3)
  executeBatch()    -> driver/database
```

JDBC batching **does not automatically turn three UPDATEs into a single SQL UPDATE with WHERE IN**. The driver may optimize how it sends them or rewrite them into multi-row syntax in some cases, but that is a capability specific to the driver/DBMS, not a general guarantee of the JDBC API.

### Two main benefits

- Reduces JDBC call overhead/round trips when many executions are compatible.
- Reuses prepared statements and execution plans under suitable conditions.

### What JDBC batching does not change

- Each row is still affected according to the individual SQL predicate of each execution.
- SQL constraints and optimistic-lock row counts still apply.
- The ORM lifecycle does not disappear just because JDBC batching is enabled.
- A batch is not automatically a transaction. A transaction can contain multiple batches, or a batch can run within the caller's transaction.

## 4. Configuring JDBC batching in Hibernate

A common configuration:

```properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
```

In a Spring Boot application, Hibernate properties are typically passed through the namespace:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Meaning:

- `hibernate.jdbc.batch_size`: target JDBC batch size for compatible statements.
- `hibernate.order_inserts`: allows Hibernate to order insert actions more favorably for batching.
- `hibernate.order_updates`: orders update actions favorably for batching, which can affect lock ordering.
- The driver, generator, SQL shape, transaction, and mapping still determine actual batching.

These configurations do not cause every SQL statement to be batched. You need to verify that the API/property is still supported in the exact Hibernate version you are using.

### Setting batch size per Session

In supported Hibernate versions, it can be adjusted on the Session:

```java
Session session = entityManager.unwrap(Session.class);
session.setJdbcBatchSize(100);
```

This is useful for a batch job whose workload differs from regular requests, but you need to consider the Session scope and ensure the configuration does not affect operations outside the intended scope.

### What size should you choose?

`20`, `50`, or `100` are common starting points for experimentation, **not universal optimal numbers**. A batch that is too small barely reduces round trips; one that is too large can increase memory, payload size, lock duration, or error-handling complexity. Benchmark against the real driver/DBMS, measuring throughput and P95/P99 latency.

## 5. Example of persisting multiple entities with Hibernate JDBC batching

```java
@Transactional
public void importLogs(
        EntityManager entityManager,
        List<Instant> timestamps) {

    final int chunkSize = 50;

    for (int i = 0; i < timestamps.size(); i++) {
        entityManager.persist(new ActivityLog(timestamps.get(i)));

        if ((i + 1) % chunkSize == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
```

This is a **flow that has both entity chunking and the potential for JDBC batching**:

1. `persist` registers a new entity in the persistence context.
2. Hibernate prepares entity insert actions, ID generation, and lifecycle callbacks.
3. Every 50 items, `flush` sends pending SQL.
4. If the INSERTs are compatible, JDBC can batch them.
5. `clear` detaches entities, preventing the persistence context from growing with the total row count.
6. The outer transaction still commits only when the service finishes.

**Do not call `clear()` before `flush()`** because pending inserts/updates may not have been sent yet; clearing can discard unflushed changes.

### The difference between flush and commit

`flush()` sends SQL to the database within the transaction. `commit()` confirms the transaction.

```text
persist 50
 -> flush: SQL has been executed in the transaction
persist next 50
 -> flush: SQL continues to be executed
 -> commit: confirms everything
```

If the transaction rolls back after the tenth flush, the inserts that were already flushed can still be rolled back. Flush is not a durable checkpoint.

## 6. When INSERT cannot be batched: IDENTITY

An important limitation of Hibernate ORM is the primary key generation strategy.

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

With `IDENTITY`, the database typically generates the ID as soon as the INSERT runs. Hibernate needs that ID to manage persistent identity. In the standard ORM INSERT path, Hibernate **may have to execute the INSERT immediately** and does not apply JDBC insert batching to entities using identity generation; Hibernate documentation explicitly states this insert batching limitation across many versions.

Switching to sequence-based generation on a DBMS that supports it can help enable batching:

```java
@Id
@GeneratedValue(
    strategy = GenerationType.SEQUENCE,
    generator = "activity_log_seq"
)
@SequenceGenerator(
    name = "activity_log_seq",
    sequenceName = "activity_log_seq",
    allocationSize = 50
)
private Long id;
```

A sequence allocator can pre-allocate multiple identifiers, allowing Hibernate to queue multiple INSERTs in the action queue and batch them via JDBC.

**You must align the sequence configuration in the database with Hibernate's allocation/optimizer.** Do not switch `IDENTITY` to `SEQUENCE` merely by changing annotations without migrating and testing the real schema.

### What about MySQL?

MySQL primarily uses auto-increment for IDs. Without a sequence generator suitable for the schema, you can still optimize bulk SQL or JDBC paths outside the ORM, but you should not assume `@GeneratedValue(SEQUENCE)` works just because Hibernate provides that annotation.

## 7. SQL shape determines batch grouping

Suppose there are two entity types:

```text
ActivityLog -> INSERT activity_logs (...)
AuditEntry  -> INSERT audit_entries (...)
```

If the code interleaves them:

```java
persist(log1);
persist(audit1);
persist(log2);
persist(audit2);
```

Hibernate may see an alternating sequence of SQL shapes. JDBC batching usually only groups executions that share the same statement shape and execution context. `hibernate.order_inserts=true` can help group insert actions by entity type, improving batching.

Similarly, `@DynamicUpdate` can cause entities of the same type to generate different UPDATE SQL depending on which fields changed:

```text
UPDATE accounts SET name=? WHERE id=?
UPDATE accounts SET status=? WHERE id=?
UPDATE accounts SET name=?, status=? WHERE id=?
```

Statements with different shapes cannot be combined into a single simple prepared-statement batch. Dynamic SQL avoids updating unnecessary columns, but can reduce batching opportunities. You must balance the number of columns written, SQL plan reuse, and batch throughput.

### Batching is never determined by a single property alone

Even when `batch_size=50`:

- ID generation can prevent insert batching.
- Different SQL shapes split batches.
- Flushing too frequently makes batches too small.
- The driver/connection might not support the expected optimization.
- Generated values/version handling may require additional SQL.
- Configuring action ordering can change the execution order compared to the Java call order.

## 8. JDBC batching and optimistic locking

An entity with `@Version`:

```java
@Entity
public class Account {

    @Id
    private Long id;

    @Version
    private long version;

    private BigDecimal balance;

    public void credit(BigDecimal amount) {
        this.balance = balance.add(amount);
    }
}
```

Hibernate typically uses SQL of the form:

```sql
update accounts
set balance = ?, version = ?
where id = ? and version = ?;
```

When a managed entity is updated, Hibernate knows the old version and can check the affected-row count to detect conflicts. JDBC batching **does not mean Hibernate drops optimistic locking**. However, how the driver returns update counts in a batch and how Hibernate verifies them depends on the JDBC driver/provider/version.

A driver may return `Statement.SUCCESS_NO_INFO` for part of the results, making row count information less detailed. Therefore, you need to test `@Version` conflicts with batching enabled on the real DBMS, especially under concurrent transactions.

### Do not equate this with bulk update

A bulk JPQL UPDATE does not go through automatic optimistic checking for each managed entity; this issue is analyzed in the bulk DML section below.

## 9. Batch errors: failures can happen after multiple executions have been sent

With JDBC:

```java
int[] counts = statement.executeBatch();
```

If one statement violates a constraint, the driver may throw `BatchUpdateException`. Depending on the driver and configuration, statements before the error may have already executed, while subsequent items may not have executed or may continue to be processed.

Do not assume batch execution is atomic merely because `executeBatch()` is used.

**Atomicity is primarily determined by the transaction.** If they are in the same transaction and the database supports rollback, the caller should roll back on unrecoverable errors. Exception translation performed by Hibernate/Spring must be handled properly; avoid swallowing exceptions and then committing an unintended state.

### How to find the failing row?

- Log correlation IDs/import batch IDs.
- Log the index/chunk number and non-sensitive IDs.
- Read nested SQLState/vendor error codes.
- If the JDBC driver provides update counts, interpret them according to the driver documentation.
- You can split into smaller batches to isolate errors, but do not automatically retry data that violates constraints.
- For imports requiring partial success, design validation/staging tables rather than relying on ambiguous driver continuation behavior.

## 10. Three different meanings of the word "batch" in Hibernate

It is very easy to confuse these settings:

| Term/Configuration | Purpose | Performs bulk SQL mutation? |
|---|---|---|
| `hibernate.jdbc.batch_size` | Groups DML executions at the JDBC layer | No, still multiple executions |
| `@BatchSize` / `hibernate.default_batch_fetch_size` | Batch fetching when loading lazy entities/collections | No, this is a SELECT optimization |
| `hibernate.jdbc.fetch_size` / `setFetchSize` | Hint for number of rows the driver fetches per round from a ResultSet | No, related to reading data |
| Chunk size `200` in a loop | Limits number of entities processed per pass | Does not perform JDBC batching on its own |
| JPQL bulk `update/delete` | One DML over a row-set predicate | Yes, in the sense of set-based mutation |

Reading the name `batch_size` without knowing whether it belongs to write batching or fetch batching can lead to misconfiguration.

**Batch fetching** solves N+1 SELECTs on associations, not reducing round trips for INSERT/UPDATE/DELETE. **Fetch size** is a hint for the driver when reading a ResultSet, and does not automatically create DML batches.

## 11. What is Bulk DML?

Bulk DML affects a **set of rows matching a predicate** rather than requiring Java to load and modify each entity individually.

JPQL UPDATE example:

```java
int affected = entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true
    where l.createdAt < :cutoff
      and l.archived = false
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Hibernate can translate this into SQL like:

```sql
update activity_logs
set archived = true
where created_at < ?
  and archived = false;
```

The database optimizes a single DML command across many rows. Java does not need to hydrate each ActivityLog.

### Bulk DELETE

```java
int deleted = entityManager.createQuery("""
    delete from ActivityLog l
    where l.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

### Bulk INSERT

Portable JPA JPQL primarily has bulk UPDATE and DELETE. Hibernate HQL has bulk INSERT capabilities such as `insert into ... select ...` depending on version and mapping; native SQL also supports `INSERT ... SELECT` or DB-specific multi-row inserts. Do not treat HQL bulk INSERT as portable across all JPA providers.

For importing data from files, DB-native bulk loaders/staging tables can far outperform entity-by-entity inserts when the ORM lifecycle is not needed.

## 12. Bulk DML is not multiple JDBC batch calls

Let us compare the conceptual SQL:

**JDBC batching:**

```sql
update activity_logs
set archived = ?, version = ?
where id = ? and version = ?;

-- Same SQL shape, executed repeatedly with multiple bind-value sets in a JDBC batch.
```

**Bulk JPQL UPDATE:**

```sql
update activity_logs
set archived = true
where created_at < ?
  and archived = false;
```

Bulk DML can process hundreds of thousands of rows in a single statement. A JDBC batch can send hundreds or thousands of executions by ID. Both are executed by the database, but **the unit of operation and data semantics are different**.

### Is Bulk DML always just a single SQL statement?

No. If an entity is mapped across multiple physical tables or inheritance strategies such as `JOINED`, Hibernate may need temporary ID tables, CTEs, or multiple SQL statements to ensure deletion/updating matches the mapping. This is still bulk DML with entity-level semantics, not a `remove()` loop.

The affected entity count returned by `executeUpdate()` does not necessarily equal the total physical rows across all tables.

## 13. Bulk DML bypasses the per-entity lifecycle

Consider:

```java
@Entity
public class PurchaseOrder {

    @Id
    private Long id;

    private OrderStatus status;

    @PreUpdate
    void beforeUpdate() {
        // Lifecycle-dependent audit or invariant.
    }

    @PreRemove
    void beforeRemove() {
        // Per-entity audit or side effect.
    }
}
```

When loading an entity and modifying fields, Hibernate can invoke the appropriate callbacks at flush time. When using bulk JPQL:

```java
entityManager.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.createdAt < :cutoff
    """)
    .setParameter("status", OrderStatus.EXPIRED)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

Hibernate **does not invoke `@PreUpdate` for each row**. Similarly, bulk DELETE does not invoke `@PreRemove` per entity and does not automatically execute JPA `CascadeType.REMOVE` or `orphanRemoval`.

| Feature | Entity update/delete (can be JDBC batched) | Bulk DML |
|---|---|---|
| `@PreUpdate` / `@PreRemove` | Yes per lifecycle | Not per row |
| Entity listeners | Yes per lifecycle | Not per row |
| Cascade `REMOVE` | Yes when remove is called and mapping permits | Not applied automatically |
| `orphanRemoval` | Yes on appropriate relationship changes | Not applied automatically |
| Hibernate dirty checking | Yes | Not per entity |
| Entity-specific validation in methods | Yes if code calls the method | No |
| Database triggers | Yes if corresponding SQL runs | Yes if corresponding SQL runs |
| FK `ON DELETE CASCADE` | Per schema when DELETE occurs | Per schema when DELETE occurs |

### Do not confuse ORM cascade with database cascade

`CascadeType.REMOVE` happens in the entity lifecycle. Foreign key `ON DELETE CASCADE` happens at the DBMS and can still run with bulk DELETE. However, database cascade **does not invoke** Hibernate entity callbacks.

If the business logic requires per-entity callbacks/auditing/outbox, consider chunked entity processing or design an equivalent tested set-based audit/DB trigger.

## 14. Bulk UPDATE bypasses automatic optimistic locking

Entity with a version:

```java
@Version
private long version;
```

The entity update path usually has the predicate:

```sql
update activity_logs
set archived = ?, version = ?
where id = ? and version = ?;
```

Bulk JPQL:

```java
int updated = entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true
    where l.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

does not automatically check the old version of each managed entity, nor does it automatically increment the version via lifecycle as dirty checking does.

### Can you increment the version manually in a bulk query?

For an entity with a numeric version, you can proactively design a bulk query:

```java
int updated = entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true,
        l.version = l.version + 1
    where l.createdAt < :cutoff
      and l.archived = false
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();
```

This is an application-written concurrency policy, not Hibernate automatically checking each expected version. In Hibernate HQL, there is also `update versioned` subject to version/provider constraints; do not use it as portable JPQL syntax.

If you need optimistic compare-and-swap for a single row:

```java
int changed = entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true,
        l.version = l.version + 1
    where l.id = :id
      and l.version = :expectedVersion
    """)
    .setParameter("id", id)
    .setParameter("expectedVersion", version)
    .executeUpdate();

if (changed != 1) {
    throw new OptimisticLockException(
        "Entity was modified or does not exist"
    );
}
```

If you need to check individual versions per entity, entity-by-entity can be simpler and safer than a complex bulk statement.

## 15. Bulk DML does not synchronize the persistence context

Example:

```java
ActivityLog log = entityManager.find(ActivityLog.class, id);
boolean before = log.isArchived();

entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true
    where l.id = :id
    """)
    .setParameter("id", id)
    .executeUpdate();

boolean after = log.isArchived();
```

`after` **may still hold the old value**, because `log` is a managed object loaded before the bulk query ran. Hibernate does not automatically mutate the fields of every entity in the first-level cache when bulk DML updates the database.

Similarly, a bulk DELETE can remove the row while the object remains managed.

### Approaches to handle this

- `entityManager.refresh(entity)` if a specific entity needs to be synchronized.
- `entityManager.clear()` to detach all managed entities and reload when needed.
- Isolate the bulk operation into a separate transaction/persistence context.
- Avoid using affected managed objects after a bulk query.

### Flush before, clear after pattern

```java
entityManager.flush();

int affected = entityManager.createQuery("""
    update ActivityLog l
    set l.archived = true
    where l.createdAt < :cutoff
    """)
    .setParameter("cutoff", cutoff)
    .executeUpdate();

entityManager.clear();
```

`flush()` synchronizes necessary pending entity changes before the bulk query. `clear()` prevents further use of stale state in the persistence context, but it **detaches all entities**, not just ActivityLog. If there are unflushed pending changes, clearing can discard those changes.

`clear()` does not mean the L2 cache has been evicted; you must check the cache invalidation behavior of the HQL/native SQL path being used.

## 16. Bulk DELETE and foreign keys

Suppose:

```sql
create table customers (
    id bigint primary key
);

create table purchase_orders (
    id bigint primary key,
    customer_id bigint not null,
    foreign key (customer_id) references customers(id)
);
```

Bulk DELETE on customers:

```java
entityManager.createQuery("""
    delete from Customer c
    where c.inactive = true
    """).executeUpdate();
```

can be rejected by the database because PurchaseOrder still references customer. `CascadeType.REMOVE` in the Customer mapping is not executed because a bulk query does not load and remove each entity.

Approaches:

- Delete child rows before parent using bulk DML with the right condition.
- Use FK `ON DELETE CASCADE` if the domain allows it.
- If entity callbacks/cascade logic are needed, delete each managed parent in chunks.

Do not drop FKs just to make bulk DELETE work. Constraints protect data at the database level; design the appropriate deletion order and semantics instead.

## 17. What is chunked entity processing (chunking)?

Chunking is a strategy of **splitting the total workload into small groups**, without necessarily changing the ORM API.

```text
100,000 entities
  |
  +-- chunk 1: 200
  |      -> load/process/flush/clear
  +-- chunk 2: 200
  |      -> load/process/flush/clear
  +-- ...
  +-- chunk 500: 200
         -> load/process/flush/clear
```

Goals:

- Avoid holding hundreds of thousands of managed entities at once.
- Bound memory of the persistence context, snapshots, and collections.
- Establish clear `flush` points.
- Optionally control transactions per chunk if the business logic allows it.
- Still preserve ORM lifecycle, callbacks, cascades, validation, and version semantics.

Chunking **does not automatically reduce the number of SQL executions**. To reduce round trips, JDBC batching can be enabled alongside it.

### Chunk size is different from JDBC batch size

You can choose:

```text
chunkSize = 500 entities
jdbc.batch_size = 50 statements
```

Each chunk can produce multiple JDBC batches; the actual count depends on SQL shapes, entity actions, and cascades. The two numbers do not have to be equal.

## 18. Why not load everything before updating?

```java
List<ActivityLog> logs = entityManager.createQuery("""
    select l from ActivityLog l
    where l.archived = false
    """, ActivityLog.class)
    .getResultList();

for (ActivityLog log : logs) {
    log.archive();
}
```

With 500,000 rows, Hibernate must manage a massive number of Java objects and persistent snapshots. Even with JDBC batching enabled, the action queue and persistence context can still grow huge until flush/clear.

Risks:

- Heap pressure, prolonged garbage collection.
- `OutOfMemoryError`.
- Time-consuming dirty checking.
- Long-held locks if the transaction executes everything at the end.
- Difficult checkpointing/retrying.

Chunking solves the RAM problem, while splitting transactions per chunk additionally addresses lock duration/partial failure, though it changes atomicity.

## 19. Chunking with keyset pagination

When progressively updating or deleting a dataset, **avoid offset pagination** over a changing result set. Use a stable sort key, such as an ascending ID.

A chunk processing pattern:

```java
@Transactional
public void archiveOldLogs(Instant cutoff) {
    Long lastId = 0L;
    final int chunkSize = 200;

    while (true) {
        List<ActivityLog> chunk = entityManager.createQuery("""
            select l
            from ActivityLog l
            where l.id > :lastId
              and l.createdAt < :cutoff
              and l.archived = false
            order by l.id
            """, ActivityLog.class)
            .setParameter("lastId", lastId)
            .setParameter("cutoff", cutoff)
            .setMaxResults(chunkSize)
            .getResultList();

        if (chunk.isEmpty()) {
            break;
        }

        for (ActivityLog log : chunk) {
            log.archive();
        }

        lastId = chunk.get(chunk.size() - 1).getId();

        entityManager.flush();
        entityManager.clear();
    }
}
```

Characteristics:

- Each pass loads at most `chunkSize` entities.
- The ID cursor advances, avoiding skipped rows caused by the `archived=false` predicate changing after flush.
- The `archive()` entity method still runs and Hibernate performs dirty checking.
- JDBC batching can group UPDATEs by SQL shape.
- The whole method transaction remains a single transaction if `@Transactional` is actually applied.

The example assumes positive IDs and a stable ID ordering. For UUID keys, composite keys, or potentially negative IDs, you need to adjust the cursor/comparison and initial value. With concurrent inserts/updates, a simple keyset does not guarantee an immutable snapshot; appropriate cutoffs and isolation must be defined.

## 20. The offset pagination bug when modifying a dataset

Suppose the initial data has IDs 1–10, all with `archived=false`. Each chunk fetches 3 rows, archives them, and then queries again with an offset:

```text
Pass 1: offset 0 -> [1, 2, 3] -> archive
Remaining unarchived data: [4, 5, 6, 7, 8, 9, 10]

Pass 2: offset 3 -> [7, 8, 9]
Skipped: [4, 5, 6]
```

The offset is evaluated against the **new result set**, no longer the result set before the update.

The same bug occurs when deleting rows and continuing to use an incrementing offset. Fixes:

- Use keyset pagination with a stable ascending ID/cursor.
- Select IDs once into a staging table and then process them.
- Use a DBMS-level claim/queue mechanism if there are multiple workers.
- If the query always fetches `offset 0`, there must be a predicate change so the process does not loop forever; concurrency still needs consideration.

## 21. Deleting entities individually in chunks

If deleting a customer requires `CascadeType.REMOVE` and `@PreRemove`, you can process by keyset:

```java
@Transactional
public void removeExpiredCustomers(Instant cutoff) {
    Long lastId = 0L;

    while (true) {
        List<Customer> chunk = entityManager.createQuery("""
            select c
            from Customer c
            where c.id > :lastId
              and c.expiredAt < :cutoff
            order by c.id
            """, Customer.class)
            .setParameter("lastId", lastId)
            .setParameter("cutoff", cutoff)
            .setMaxResults(100)
            .getResultList();

        if (chunk.isEmpty()) {
            break;
        }

        lastId = chunk.get(chunk.size() - 1).getId();

        for (Customer customer : chunk) {
            entityManager.remove(customer);
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

Hibernate handles the lifecycle and cascades according to the mapping. However, if each Customer has 1,000 child entities, a chunk of 100 parents can still load/process a huge number of objects. Chunk size must be chosen based on the **actual cardinality of the object graph**, not just the root row count.

With batch deletes, SQL batching depends on statement shapes, DB driver, version semantics, and action ordering. Chunking protects RAM better, but does not guarantee a batch will always contain exactly 100 DELETEs.

## 22. Using `flush()` and `clear()` in the right order

In chunked entity processing:

```java
for (ActivityLog log : chunk) {
    log.archive();
}

entityManager.flush();
entityManager.clear();
```

- `flush` sends SQL for pending actions.
- `clear` detaches objects and frees state held by the persistence context.
- Java references remaining in `chunk` stay alive until the scope ends/GC runs, but are no longer managed after clear.
- The transaction remains open if not yet committed.
- Entities detached after clear no longer automatically save subsequent changes.

### Wrong order

```java
for (ActivityLog log : chunk) {
    log.archive();
}

entityManager.clear(); // Risk of discarding unflushed pending changes.
```

If the code continues modifying detached entities expecting Hibernate to flush automatically, the data may not be saved.

### Additionally, `flush` is not always cheap

Flush can trigger many INSERT/UPDATE/DELETE and cascade actions. If a chunk is large, the flush itself can still be heavy. Both root count and object graph cardinality should be bounded.

## 23. One large transaction or one transaction per chunk?

There are two main choices.

### A. One transaction for the entire job

```text
BEGIN
  chunk 1 -> flush/clear
  chunk 2 -> flush/clear
  ...
  chunk N -> flush/clear
COMMIT
```

Pros:

- The entire operation is atomic within the transaction.
- An error in a later chunk can roll back all previous changes.

Cons:

- Long-running transaction, accumulating many locks/logs/undo.
- Connection held for a long time.
- Replication lag/bloat may increase depending on the DBMS.
- Large rollback if an error occurs near the end.

### B. One transaction per chunk

```text
BEGIN chunk 1 -> COMMIT
BEGIN chunk 2 -> COMMIT
...
BEGIN chunk N -> COMMIT
```

Pros:

- Reduces lock hold duration.
- Allows retry/resume from a checkpoint.
- Limits rollback scope and log pressure.

Cons:

- Loses overall atomicity.
- Mid-run failures leave partial completion.
- Requires idempotency, checkpoints, and monitoring.
- Must define semantics when data changes between chunks.

**`flush()/clear()` does not automatically create a new transaction.** If you want to commit each chunk in Spring, you need genuinely separate transaction boundaries, such as each chunk being called on another service through a proxy with `REQUIRES_NEW` or using `TransactionTemplate`. Self-invocation to a `@Transactional` method in the same bean may not trigger the transaction proxy as expected.

## 24. Splitting transactions with `TransactionTemplate`

Design skeleton for committing per chunk:

```java
public void runCleanup(Instant cutoff) {
    Long lastId = 0L;

    while (true) {
        Long cursor = lastId;

        ChunkOutcome result = transactionTemplate.execute(status -> {
            List<ActivityLog> chunk = entityManager.createQuery("""
                select l from ActivityLog l
                where l.id > :cursor
                  and l.createdAt < :cutoff
                  and l.archived = false
                order by l.id
                """, ActivityLog.class)
                .setParameter("cursor", cursor)
                .setParameter("cutoff", cutoff)
                .setMaxResults(200)
                .getResultList();

            if (chunk.isEmpty()) {
                return new ChunkOutcome(0, cursor);
            }

            for (ActivityLog log : chunk) {
                log.archive();
            }

            Long next = chunk.get(chunk.size() - 1).getId();
            entityManager.flush();

            return new ChunkOutcome(chunk.size(), next);
        });

        if (result == null || result.count() == 0) {
            break;
        }
        lastId = result.lastId();
    }
}

record ChunkOutcome(int count, Long lastId) {}
```

This is an illustrative skeleton. It assumes `TransactionTemplate` is configured, `EntityManager` is a proxy bound to the current transaction, and each callback has a valid transaction. Do not take an application-managed EntityManager and use it out of scope, and do not replace transaction management with a hand-rolled loop that never commits.

If each chunk commits separately, persist a durable checkpoint and design idempotently so the job can resume after errors or restarts.

## 25. Concurrency: when do you need locking or row claiming?

If two workers run cleanup simultaneously:

```text
Worker A: SELECT IDs 101–200
Worker B: SELECT IDs 101–200
Worker A: UPDATE
Worker B: UPDATE same rows
```

With a `@Version` entity, one worker may encounter an optimistic locking conflict. With a bulk update predicate containing `archived=false`, the second worker may affect 0 rows or get blocked on a lock, depending on isolation and timing.

Design options:

- Allow only one job instance to run at a time.
- Use partitioning by key range.
- Use atomic claim/state transitions.
- Use pessimistic locking or DB-specific `SKIP LOCKED` for queue processing.
- Use optimistic version checks with bounded retries.
- Use idempotent operations and checkpoints.

`SKIP LOCKED` is useful for queue workers, but is not a portable option across all JPQL queries/dialects. It can skip locked rows, so a reprocessing mechanism must be designed; do not use it when a complete snapshot and strict ordering are required.

## 26. Bulk DML and large transactions

A single command:

```sql
delete from activity_logs
where created_at < ?;
```

can delete millions of rows. Even though it is one SQL statement, the database still has to:

- Locate rows via index/scan.
- Maintain constraints and indexes.
- Write WAL/redo/undo per the DBMS.
- Hold locks and handle concurrency.
- Fire triggers or FK cascades if present.
- Generate vacuum/bloat or replication lag depending on the engine.

Bulk DML does not automatically avoid long transactions. For massive data retention, consider:

- Deleting in ID/time intervals with checkpoints.
- Using native SQL to limit rows per DBMS.
- Using a staging table for the set of IDs to delete.
- Using partition drop/detach if the table is partitioned by time and the DBMS supports it.
- Choosing off-peak run times and monitoring replication/lock pressure.

With bulk chunking, each chunk can be **a small bulk DML**, distinct from entity-by-entity chunk processing. The two concepts can also be combined as needed.

## 27. Pattern for deleting via multiple small bulk DELETEs

One strategy is to fetch a page of IDs and delete them with a bulk statement:

```java
List<Long> ids = entityManager.createQuery("""
    select l.id
    from ActivityLog l
    where l.createdAt < :cutoff
    order by l.id
    """, Long.class)
    .setParameter("cutoff", cutoff)
    .setMaxResults(500)
    .getResultList();

if (!ids.isEmpty()) {
    int deleted = entityManager.createQuery("""
        delete from ActivityLog l
        where l.id in :ids
        """)
        .setParameter("ids", ids)
        .executeUpdate();

    entityManager.clear();
}
```

Each pass can delete up to the selected number of IDs without hydrating entities. This is **chunked bulk DML**, not deleting each entity through its lifecycle.

Notes:

- Do not use an incrementing offset on a set being deleted.
- SQL `IN` has DBMS/driver bind parameter limits.
- If children have FKs, handle the order or DB cascade properly.
- Selecting IDs and running DELETE can race with other transactions.
- If committing each pass, the operation is no longer atomic overall.
- Clear if managed objects could be affected by the bulk query; clear does not substitute for handling L2/query caches.
- If per-ID version predicates are needed, a simple bulk `IN` does not provide per-row compare-and-swap.

## 28. Spring Data JPA: `saveAll` does not automatically promise JDBC batching

A repository:

```java
public interface ActivityLogRepository
        extends JpaRepository<ActivityLog, Long> {
}
```

When calling:

```java
repository.saveAll(logs);
```

Spring Data typically saves entities one by one via JPA `persist`/`merge` depending on state. **`saveAll` is not proof that JDBC batching is enabled or active**.

You must check at the same time:

- `hibernate.jdbc.batch_size`.
- Entity ID generation; `IDENTITY` can prevent insert batching.
- Whether `save` takes the `persist` or `merge` path.
- SQL shape and ordering.
- Transaction boundaries.
- Flush frequency.
- Driver behavior.

Similarly, `saveAllAndFlush` requests a flush, but does not guarantee an optimal batch. Calling `saveAndFlush` in a per-entity loop usually breaks the opportunity to group multiple statements.

### `saveAll` with very large sets

```java
repository.saveAll(halfMillionLogs);
```

can cause the persistence context to manage a massive number of entities until commit. Splitting into chunks, flushing/clearing via EntityManager, or using appropriate transaction boundaries will control RAM much better.

## 29. Spring Data JPA bulk methods differ from entity delete

Example:

```java
public interface CustomerRepository
        extends JpaRepository<Customer, Long> {

    @Modifying(
        flushAutomatically = true,
        clearAutomatically = true
    )
    @Query("""
        delete from Customer c
        where c.inactive = true
        """)
    int deleteInactiveInBulk();
}
```

This is a bulk JPQL DELETE, not going through `EntityManager.remove` for each customer.

Similarly, Spring Data JPA's `deleteAllInBatch()` or `deleteAllByIdInBatch(ids)` methods perform bulk operations depending on implementation/version. Do not treat them as equivalent to `delete(entity)` or a derived delete method where the repository may load entities and remove them to preserve callbacks.

### flushAutomatically and clearAutomatically

- `flushAutomatically` requests a flush before the modifying query.
- `clearAutomatically` requests a clear after the modifying query.
- Clear detaches the entire current persistence context; not just the deleted entities.
- Requires a valid transaction.
- Does not make bulk DML run ORM callbacks/cascades.

If the service still holds important pending changes, understand the side effects of auto-clear before enabling it.

## 30. StatelessSession: a different path from the three main techniques

Hibernate has `StatelessSession`, a specialized API for manipulating data without using a first-level persistence context in the way a stateful `Session` does.

General characteristics:

- No automatic dirty checking on a managed entity graph like Session.
- No first-level cache in the stateful model.
- `insert`/`update`/`delete` operations have more explicit semantics regarding direct execution.
- Does not apply the full persistence-context lifecycle/cascades like stateful Session.
- Has different batching limits and capabilities depending on the Hibernate version.

`StatelessSession` is **not bulk JPQL UPDATE** and **does not mean every statement is automatically JDBC batched**. If you need to use it for bulk import/export, check the exact Javadocs/version, entity callbacks, collections, generated IDs, batching, and transaction semantics.

Do not replace `EntityManager` with StatelessSession just to avoid calling `clear()` without analyzing the loss of lifecycle/cascades.

## 31. Direct JDBC as a fourth option

If you need to write raw rows without using the entity lifecycle, you can use JDBC `PreparedStatement.addBatch` or a database-native bulk loader. It differs from Hibernate ORM JDBC batching in the layer of control:

```java
try (PreparedStatement ps = connection.prepareStatement("""
        insert into activity_logs(created_at, archived)
        values (?, ?)
        """)) {

    int count = 0;

    for (Instant time : timestamps) {
        ps.setTimestamp(1, Timestamp.from(time));
        ps.setBoolean(2, false);
        ps.addBatch();

        if (++count % 500 == 0) {
            ps.executeBatch();
        }
    }

    ps.executeBatch();
}
```

The `id` column is omitted from the example assuming the database has a default/identity generator; DDL and generated keys must be designed properly. In an app using Hibernate, obtain the JDBC connection within the transaction via `Session.doWork()/doReturningWork()` instead of opening a separate unrelated connection. Do not close a `Connection` managed by Hibernate.

Direct JDBC avoids hydrating entities, but:

- Does not run ORM cascades/callbacks/dirty checking.
- Can make the persistence context and L2 cache stale.
- Requires manual management of SQL types, error handling, and generated keys.
- Tends to be more coupled to the database schema.

It is appropriate when you intentionally want to bypass the ORM, not as an equivalent drop-in replacement for `persist`.

## 32. Bulk DML and audit/outbox

If the application writes audit records in `@PreUpdate`:

```java
@PreUpdate
void audit() {
    // Lifecycle-based audit logging.
}
```

then switching to bulk `update ActivityLog ...` will not invoke that callback for each row.

There are three approaches:

1. **Keep entity-by-entity** (with JDBC batching/chunking) if per-entity callbacks are mandatory.
2. **Write set-based audit records with SQL** in the same transaction, if very large row counts must be processed.
3. **Use database triggers/outbox** with a clear contract if all write paths need to be captured.

If publishing events to a broker, use a transactional outbox when you need to ensure events are only published after commit. A loop calling HTTP/message brokers inside `@PreUpdate` is not a transaction side effect that can roll back with the database.

Bulk DML can be faster, but cannot "naturally" replicate every domain behavior of the entity lifecycle.

## 33. Measuring performance in the right place

Do not just look at Hibernate logs showing fewer SQL lines and conclude JDBC batching is working.

### For JDBC batching, measure

- Number of logical entity mutations.
- Number of JDBC batch executions and operations per batch.
- Round trips/network traffic.
- Total flush and commit time.
- Whether SQL shapes are actually grouped.
- Driver-specific rewrites/optimizations.
- CPU/memory and number of managed entities.

### For bulk DML, measure

- Affected row count.
- Execution plan, index scan, IO.
- Lock wait, deadlock, rollback/redo/undo/WAL.
- Trigger/FK cascade overhead.
- Transaction duration.
- Query compilation and temp-table/CTE strategy if inheritance is complex.

### For chunk processing, measure

- Peak heap and persistence-context size.
- Query cost per chunk.
- Flush/clear duration.
- Total SQL count, N+1 selects caused by cascades/lazy loading.
- Checkpoint/retry behavior.
- Conflict rate when running multiple workers.

Hibernate statistics help observe part of the activity, but prepared-statement count does not by itself prove the number of network round trips or batching quality. Use a JDBC datasource proxy, driver metrics, database monitoring, or appropriate tracing to see actual batch execution.

## 34. Illustrative configuration and logs

A test configuration set:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=50
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true

spring.jpa.properties.hibernate.generate_statistics=true
logging.level.org.hibernate.SQL=DEBUG
logging.level.org.hibernate.orm.jdbc.bind=TRACE
```

Logger names may differ between Hibernate major versions. `hibernate.generate_statistics` is useful for observing flushes/entity actions; it has overhead so it is usually enabled only in tests/performance investigations.

**Do not unconditionally enable bind-value TRACE in production**, as it can expose sensitive data and significantly increase log volume.

### Verifying in integration tests

- Create 200 entities using `SEQUENCE`.
- Configure JDBC batch size 50.
- Persist and flush; observe the actual batch count from the datasource/driver/database.
- Switch to `IDENTITY` in a compatible fixture and compare.
- Toggle `order_inserts` on/off to measure impact when multiple entity types exist.
- Test rollback of a batch if the last element violates a constraint.
- Test optimistic locking conflicts during batch updates.

This is testing the project's performance/behavior, not assuming a configuration is definitely effective just from a property.

## 35. Benchmark example: 100,000 ActivityLogs

Suppose 100,000 logs need to be archived; qualitative comparison:

| Approach | Java objects to load | Logical SQL | Strengths | Weaknesses |
|---|---|---|---|---|
| Load all then update | 100,000 | Many UPDATEs by ID | Full lifecycle | High RAM; heavy flush/dirty checking |
| Load 200/chunk, JDBC batch 50 | ~200 per pass | Many UPDATEs, grouped | Lifecycle and bounded RAM | Needs SELECT/chunk; still many mutations |
| Single bulk UPDATE | No 100,000 entities needed | Usually one set-based mutation | Usually high throughput | Skips callbacks/version checks; locks/stale context |
| Bulk UPDATE by key ranges | No hydration needed | One DML per range | Bounds transaction/log | Partial completion, checkpointing |
| Raw JDBC batch INSERT | No entities needed | Many batched INSERT executions | Direct SQL control | No ORM lifecycle/cascade |

The table above does not give hypothetical timings like "bulk is 100x faster." Actual gains depend on the DBMS, indexes, cardinality, triggers, relationship graph, transaction, and network. Benchmarks should use data with a production-like distribution.

## 36. When should you choose JDBC batching?

Choose JDBC batching when:

- You need to preserve the JPA/Hibernate entity lifecycle.
- You are inserting/updating/deleting many entities by ID.
- Mapping/cascade/callback/version semantics must be preserved.
- SQL shapes are uniform enough to form batches.
- ID generation allows batching, especially for inserts.
- An appropriate flush/call size can be configured.

For example, importing domain entities that need constructor validation, `@PrePersist`, or versioned updates. JDBC batching reduces I/O overhead without changing the logical semantics of `persist`/`merge`/`remove`.

**However, JDBC batching does not fix persistence context bloat.** If the number of entities is large, combine it with chunking.

## 37. When should you choose bulk DML?

Choose bulk DML when:

- Processing rules can be clearly expressed as a set-based predicate.
- Per-row entity callbacks/cascades/version checks are not needed, or an alternative mechanism is in place.
- You want to avoid hydrating large numbers of entities.
- The database can optimize the SQL statement via indexes/plans.
- There is a clear flush/clear/refresh/cache invalidation strategy.
- Transaction/log/lock footprint is controlled.

Example:

```java
@Transactional
public int archiveBefore(Instant cutoff) {
    entityManager.flush();

    int affected = entityManager.createQuery("""
        update ActivityLog l
        set l.archived = true
        where l.createdAt < :cutoff
          and l.archived = false
        """)
        .setParameter("cutoff", cutoff)
        .executeUpdate();

    entityManager.clear();
    return affected;
}
```

This is an appropriate operation if archiving is purely a conditional data change without mandatory per-row callbacks/events. If there are versioned concurrent workers, a concurrency strategy must be defined.

## 38. When should you choose chunked entity processing?

Choose chunking when:

- Per-entity lifecycle must be preserved.
- The volume is too large to keep in a single persistence context.
- Business methods need to be invoked on each entity.
- Per-row auditing/cascades/versioning are required.
- You want to control memory and flush points.
- A keyset cursor, transaction boundaries, and retry can be designed.

For example, closing individual contracts:

```java
for (Contract contract : chunk) {
    contract.closeBecauseExpired(now);
}
entityManager.flush();
entityManager.clear();
```

The business method can check invariants, generate domain events/outbox entries, and mutate related entities. Bulk UPDATE is hard to substitute if the logic for each contract is complex.

Chunking is a workload organization technique. It does not exclude `hibernate.jdbc.batch_size`.

## 39. Decision matrix by business requirement

| Requirement | First to consider |
|---|---|
| Insert many new entities, callbacks needed | Entity persist + JDBC batching + chunked flush/clear |
| Update 1 million rows with a simple condition | Bulk UPDATE, possibly split transactions if large |
| Delete parents with children and ORM cascade needed | Chunked entity remove, combined with batching where possible |
| Delete expired logs, no callbacks needed | Bulk DELETE or partition retention |
| Per-entity optimistic check required | Entity lifecycle/JDBC batch or conditional DML with explicit version |
| Database has FK `ON DELETE CASCADE` and domain allows | Bulk DELETE may be suitable |
| Must emit audit/outbox per row | Entity chunk or set-based audit in the same transaction |
| Must avoid OOM when processing 200,000 entities | Chunking + flush/clear |
| Want to reduce round trips while keeping ORM semantics | JDBC batching |
| Want to reduce physical rows held in long transactions | Split bulk/chunks into multiple commits when allowed |
| Vendor-specific bulk loader API needed | JDBC/native SQL/staging table with clear auditing |
| Multiple entity types and SQL shapes | `order_inserts`/`order_updates`, review grouping |
| `IDENTITY` makes insert batching ineffective | Consider another generator/schema or import strategy |
| Using only `saveAll` and seeing slowness | Check batching, ID strategy, flush, and persistence context |

If both high throughput and full lifecycle are needed, configuring **JDBC batching + chunk processing** is usually a pragmatic starting point.

## 40. Common misconceptions

### "Calling saveAll means Hibernate batches"

No. `saveAll` is a repository operation loop; batching depends on Hibernate configuration, ID generation, SQL shape, transactions, driver, and flushing.

### "A JDBC batch is one SQL UPDATE with WHERE IN"

No. Usually it is multiple executions of the same prepared statement sent via a JDBC batch. The driver may rewrite it, but that is not guaranteed.

### "Bulk DML is Hibernate running entity remove faster"

No. Bulk JPQL/SQL bypasses the per-managed-entity lifecycle: automatic callbacks/cascades/optimistic versions do not run like entity operations.

### "Enabling batch size is enough, no need for clear"

No. The persistence context can still hold hundreds of thousands of managed objects. Chunked flush/clear bounds memory.

### "Flush commits the chunk"

No. Flush sends SQL; commit confirms the transaction. `@Transactional` wrapping the whole method is still one transaction.

### "Bulk UPDATE automatically increments @Version"

No. Bulk mutations do not automatically apply optimistic version semantics like entity dirty checking; design version predicates/increments if needed.

### "Bulk DELETE still runs CascadeType.REMOVE"

No. ORM cascades only run on entity operations; FK `ON DELETE CASCADE` is a separate database mechanism.

### "Enabling @DynamicUpdate always makes updates faster"

Not necessarily. It may reduce the number of updated columns, but it creates multiple SQL shapes, reducing JDBC batching opportunities.

### "@BatchSize makes inserts faster"

No. `@BatchSize` is a batch fetching optimization when loading associations/entities.

### "Offset pagination is always suitable for batch jobs"

Not when the dataset is being updated/deleted, because offsets on the shifting result set can skip rows.

### "A single bulk DELETE has no lock risks"

No. One DML deleting millions of rows can hold heavy locks/logs/undo, slow down replication, or cause bloat.

### "StatelessSession is bulk SQL"

No. StatelessSession is a different session model; it is not synonymous with `update Entity set ... where ...`.

## 41. Technique selection workflow

```mermaid
flowchart TD
    A["Need to write/delete many rows"] --> B{"Need per-entity lifecycle?"}
    B -->|No| C["Consider set-based bulk DML"]
    B -->|Yes| D{"Very large dataset?"}
    D -->|Yes| E["Chunked entity processing"]
    D -->|No| F["Standard entity operations"]
    E --> G["Enable JDBC batching if SQL is compatible"]
    F --> G
    C --> H["Design predicate, FK, version, cache"]
    G --> I["Check ID generator, SQL shape"]
    H --> J["Bound transactions/locks as needed"]
    I --> J
    J --> K["Benchmark, observe SQL, and integration tests"]
```

Pre-implementation checklist:

1. Do business rules depend on per-entity callbacks/cascades?
2. Is optimistic locking against the old version required?
3. How many entities are there, what is the object graph size, and peak RAM?
4. Is the JDBC batch size configuration actually taking effect?
5. Is the ID generator IDENTITY or SEQUENCE/other?
6. Are SQL shapes similar enough to batch?
7. Are `hibernate.order_inserts`/`order_updates` needed?
8. Are there hidden N+1 SELECTs/cascades causing overhead?
9. Can the operation be expressed as semantically correct bulk DML?
10. If bulk, could managed state become stale, and how is it handled?
11. Are FK constraints, database triggers, and L2 cache affected?
12. Can stable keyset pagination be used instead of offset?
13. Does each chunk commit or does the whole job commit once?
14. If partial success exists, are checkpoints/retries/idempotency clear?
15. Has it been tested on the production DBMS/driver/version?

## 42. End-to-end example: choosing import and archive approaches

Suppose each day there are two jobs:

**Job A — import 200,000 new ActivityLogs:**

- Needs entity initialization and passing through `@PrePersist`.
- Use `persist` in chunks of 100–500 entities.
- Enable a JDBC batch size around 20–100 for benchmarking.
- Review the generator; `IDENTITY` can hinder ORM INSERT batching.
- Flush/clear each chunk to bound persistence-context memory.
- Decide between committing the whole job or per chunk based on rollback/recovery requirements.

**Job B — archive all logs before the cutoff date:**

- Only flips the `archived` flag; no per-row callbacks and no per-row version checks needed.
- Use bulk JPQL UPDATE by predicate with an appropriate index.
- Flush pending entity state before the bulk query.
- Clear/refresh managed entities that might be affected.
- If there are millions of rows, consider range-based bulk / transaction chunks.
- Monitor lock time, log growth, affected count, and idempotency.

Both jobs are "batch writes", yet the right optimization techniques can differ completely because their semantics differ.

## 43. Summary

The three most important terms:

**JDBC batching:** multiple DML executions with compatible SQL shapes sent through JDBC in groups. It reduces communication overhead, without changing the nature of entity operations. Hibernate can still run callbacks, cascades, dirty checking, and version checks.

**Bulk DML:** a mutation query over a set of rows, usually directly via JPQL/HQL/SQL. It avoids hydrating many entities and can be much faster, but does not execute the per-row entity lifecycle, does not automatically apply optimistic locking semantics, and does not automatically synchronize the first-level cache.

**Chunked entity processing:** a way to bound the number of entities loaded/processed/held in a single pass. It helps control memory and transaction strategy while preserving entity logic. Chunking itself does not reduce SQL counts; combine it with JDBC batching to reduce round trips.

Mindset for choosing a technique:

1. **Determine semantics before performance.** Are callbacks, cascades, auditing, versioning, or domain methods needed?
2. **If per-entity processing is needed, use the ORM lifecycle.** When data volume is large, split into chunks and enable JDBC batching if feasible.
3. **If the business operation is a set-based transformation, consider bulk DML.** But you must handle transactions, locks, FKs, caches, and the persistence context.
4. **Do not confuse a transaction with a batch.** Flush, JDBC executeBatch, and commit are three different events.
5. **Do not trust configuration without measuring.** IDENTITY, SQL shape, dynamic updates, drivers, and fetch strategies can make batching effectiveness very different from expectations.
6. **Use keyset/chunking when data is changing.** Avoid offset pagination that skips or duplicates rows.
7. **Design partial failure deliberately.** A job that commits per chunk needs checkpoints and idempotency; a single large transaction needs lock/log control.

Optimizing batch writes in Hibernate is not about picking a single "fastest API", but about properly coordinating **entity semantics**, **set-based SQL**, **JDBC protocol**, **memory management**, and **transaction boundaries**. Once you understand each layer clearly, you can increase throughput without sacrificing data correctness or business behavior.
