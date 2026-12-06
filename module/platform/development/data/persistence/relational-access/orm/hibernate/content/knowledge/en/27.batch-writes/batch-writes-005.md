# Flush Then Clear in Chunks to Bound the Persistence Context

When using Hibernate/JPA to `persist()` or update tens of thousands or hundreds of thousands of entities in a single transaction, code may work fine at small scale yet consume more and more memory, slow down progressively, and eventually hit GC pressure or `OutOfMemoryError`.

A major cause is the **Persistence Context** (*first-level cache*). Every managed entity can require an identity entry, change-tracking state (*dirty checking*), associated collections/proxies, and Hibernate internal structures. If you keep adding new entities to the same context without releasing completed ones, management overhead grows with the total number of accumulated objects, even if the database processes INSERTs quite quickly.

The fundamental technique for chunked writing is:

```java
entityManager.persist(entity);

if (processed % chunkSize == 0) {
    entityManager.flush();
    entityManager.clear();
}
```

Here:

- `flush()` asks Hibernate to **synchronize pending changes** from the Persistence Context to the database via appropriate SQL operations.
- `clear()` **detaches all entities** from the Persistence Context so Hibernate stops holding and dirty-checking them.
- `chunkSize` bounds the number of objects/aggregates processed before each flush/clear.
- **There is no `commit()` in those two calls**: committing or rolling back remains managed by the transaction.

`flush()` and `clear()` do not replace **JDBC batching** (`hibernate.jdbc.batch_size`), nor do they make a giant transaction automatically suitable for production. They solve different layers of the problem. This lesson analyzes each layer, safe implementation patterns, errors with detached entities/cascades, chunked transaction strategies, and how to measure effectiveness.

## 1. Why does writing many entities bloat the Persistence Context?

Consider:

```java
EntityTransaction tx = em.getTransaction();
tx.begin();

for (int i = 0; i < 100_000; i++) {
    OrderEvent event = new OrderEvent(...);
    em.persist(event);
}

tx.commit();
```

Without clearing the context, after tens of thousands of `persist()` calls Hibernate may hold a massive number of `OrderEvent` instances.

Conceptually:

```text
EntityManager / Hibernate Session
  |
  └─ Persistence Context (L1 cache)
       ├─ OrderEvent#1    [managed]
       ├─ OrderEvent#2    [managed]
       ├─ OrderEvent#3    [managed]
       ├─ ...
       ├─ OrderEvent#50_000 [managed]
       └─ OrderEvent#100_000 [managed]
               |
               v
         Growing heap + GC + management overhead
```

The Persistence Context performs useful tasks:

1. Guarantees one managed representation per persistent identity in the context.
2. Holds lifecycle and state management metadata.
3. Tracks changes on loaded or persisted entities.
4. Holds related proxies/collection wrappers.
5. Supports flushing changes as a unit of work.

However, these benefits are not free. In a large import, we usually **do not need to keep 100,000 managed entities simultaneously** after sending their changes down to the database.

### 1.1. Not all heap usage is held by Hibernate

Even when calling `clear()`, if the application still keeps:

```java
List<OrderEvent> all = new ArrayList<>();

for (...) {
    OrderEvent event = new OrderEvent(...);
    all.add(event);
    em.persist(event);
}
```

then `all` still references every object; GC cannot reclaim them. `clear()` only releases management references inside the Persistence Context; **it does not delete Java references elsewhere**.

To truly bound memory, inputs and outputs must also be read/processed in streams or bounded chunks.

## 2. How do `persist()`, `flush()`, `clear()`, and `commit()` differ?

| Operation | Main effect | Entity still managed? | Can SQL be sent? | Transaction committed? |
| --- | --- | --- | --- | --- |
| `persist(x)` | Makes new entity managed, schedules INSERT | Yes | Possibly, depending on ID strategy/cascade | Not yet |
| `flush()` | Synchronizes pending changes to DB | Yes | Yes; executes required INSERT/UPDATE/DELETE | Not yet |
| `clear()` | Detaches all managed entities from context | No | Not a flush operation | Not yet |
| `detach(x)` | Detaches a specific entity | For `x`: no | Does not auto-flush | Not yet |
| `commit()` | Successfully ends transaction | Depends on context lifecycle | May auto-flush before commit | Yes |
| `rollback()` | Undoes DB transaction changes | Does not automatically restore Java object graph | DB rolls back SQL in tx | No |

**Flush synchronizes SQL within the transaction, it is not commit.** After `flush()`, a `rollback()` can still undo the INSERT/UPDATE/DELETE operations of the same transaction.

**Clear detaches, it does not delete from the database.** After `clear()`, flushed data remains inside the transaction; if the transaction rolls back, that data is not committed.

### 2.1. Timeline of a chunk

```text
BEGIN TRANSACTION
  persist #1
  persist #2
  ...
  persist #50
      |
      v
  FLUSH
      └─ SQL sent to database inside transaction
      |
      v
  CLEAR
      └─ Entities in chunk are no longer managed
  persist #51
  ...
  FLUSH
  CLEAR
  COMMIT
      └─ Database commits all chunks in the transaction
```

If an error happens before `COMMIT`, the transaction can roll back **all previously flushed chunks**. That is very different from a strategy that commits after every chunk.

## 3. Example model: importing many `OrderEvent` records

To focus on batch inserts, use a simple entity:

```java
import jakarta.persistence.*;
import java.time.Instant;
import java.util.Objects;

@Entity
@Table(
    name = "order_events",
    indexes = {
        @Index(
            name = "idx_order_events_order_id",
            columnList = "order_id"
        )
    }
)
public class OrderEvent {

    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "order_event_seq"
    )
    @SequenceGenerator(
        name = "order_event_seq",
        sequenceName = "order_event_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(name = "order_id", nullable = false)
    private Long orderId;

    @Column(name = "event_type", nullable = false, length = 40)
    private String eventType;

    @Column(name = "occurred_at", nullable = false)
    private Instant occurredAt;

    @Column(name = "payload", nullable = false, length = 1000)
    private String payload;

    protected OrderEvent() {}

    public OrderEvent(
        Long orderId,
        String eventType,
        Instant occurredAt,
        String payload
    ) {
        this.orderId = Objects.requireNonNull(orderId);
        this.eventType = Objects.requireNonNull(eventType);
        this.occurredAt = Objects.requireNonNull(occurredAt);
        this.payload = Objects.requireNonNull(payload);
    }

    public Long getId() { return id; }
}
```

The example uses `SEQUENCE` with `allocationSize = 50` because this strategy supports pooled ID allocation and JDBC insert batching better than `IDENTITY` in many Hibernate setups.

**DBMS note:** `GenerationType.SEQUENCE` requires a database/dialect supporting sequences and matching sequence setup. For H2/PostgreSQL, a migration creating the sequence may be needed. If the database sequence already exists, its increment/allocation must match the mapping and Hibernate's schema checks.

Input DTO:

```java
import java.time.Instant;

public record EventInput(
    Long orderId,
    String eventType,
    Instant occurredAt,
    String payload
) {}
```

`EventInput` is input data, not a managed entity.

## 4. Sample code: single transaction with periodic flush/clear

Assume the caller provides an `Iterator<EventInput>` that does not hold the entire dataset on the heap.

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;
import java.util.Iterator;

public final class EventImporter {

    private final EntityManagerFactory emf;

    public EventImporter(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public long importEvents(
            Iterator<EventInput> input,
            int chunkSize
    ) {
        if (chunkSize <= 0) {
            throw new IllegalArgumentException(
                "chunkSize must be positive"
            );
        }

        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        long processed = 0;

        try {
            tx.begin();

            while (input.hasNext()) {
                EventInput item = input.next();

                OrderEvent event = new OrderEvent(
                    item.orderId(),
                    item.eventType(),
                    item.occurredAt(),
                    item.payload()
                );

                em.persist(event);
                processed++;

                if (processed % chunkSize == 0) {
                    em.flush();
                    em.clear();
                }
            }

            if (processed % chunkSize != 0) {
                em.flush();
                em.clear();
            }

            tx.commit();
            return processed;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }
}
```

This is a **single-transaction** strategy, yet Hibernate accumulates at most around one chunk of simple pending `OrderEvent` entities in the Persistence Context between `clear()` calls.

If there are 10,023 events and `chunkSize = 100`:

```text
100 events -> flush -> clear
100 events -> flush -> clear
...
100 events -> flush -> clear
23 events  -> flush -> clear
commit
```

Total is 101 flush/clear passes: 100 full chunks and a final chunk of 23 events.

### 4.1. Why handle the remainder at the end of the loop?

If you only flush when:

```java
processed % chunkSize == 0
```

then the last incomplete chunk remains pending. On commit under normal flush mode, Hibernate usually auto-flushes, but **you should not rely purely on commit when you want an explicit chunk algorithm**.

This block:

```java
if (processed % chunkSize != 0) {
    em.flush();
    em.clear();
}
```

makes the final chunk boundary explicit. If `processed == 0` or the count divides evenly by batch size, this branch does not run.

### 4.2. Is clearing after the final flush mandatory?

No. If only commit and closing the EntityManager remain, the final clear may be unnecessary for memory because the context is about to close. However, pairing `flush(); clear();` consistently makes each chunk's lifecycle explicit.

If subsequent steps in the same transaction still need managed entities after the import, clearing the entire context may not fit; design state management boundaries instead of applying this mechanically.

### 4.3. Do not assume Context size always equals chunkSize

One `persist(parent)` can cascade to create hundreds of child entities. A query inside the loop can load many more entities. Thus the number of managed instances can exceed the `processed` loop counter.

`chunkSize` in this example is the **number of input records**, not a guarantee that Hibernate holds strictly that many objects.

## 5. Why must the order be `flush()` then `clear()`?

Right order:

```java
em.flush();
em.clear();
```

Dangerous order:

```java
em.clear();
em.flush();
```

`clear()` detaches all entities. Unflushed changes may fail to synchronize to the database because Hibernate no longer tracks those objects.

Example:

```java
OrderEvent event = new OrderEvent(...);
em.persist(event);

em.clear(); // Do not detach before ensuring pending work is flushed.
em.flush();
```

Do not think the subsequent `flush()` will "rediscover" detached entities and write SQL from their Java state. It only processes changes still inside the Persistence Context per provider semantics.

**Rule:** if you want to release the context while saving all work in the chunk, you must flush successfully **before** clearing.

## 6. How does `clear()` change entity state?

Before clear:

```java
em.persist(event);

System.out.println(em.contains(event)); // true
```

After flush/clear:

```java
em.flush();
em.clear();

System.out.println(em.contains(event)); // false
```

The `event` entity has become **detached**.

Consequences:

- Modifying fields on `event` after clear **is not automatically dirty-checked**.
- Uninitialized lazy associations may fail to load without an active bound context.
- To continue managed operations, reload via `find()` or use `merge()` according to the appropriate lifecycle.
- `event.getId()` can still return the allocated ID; detaching does not erase the ID field.
- `clear()` does not set the ID to `null`, does not delete database rows, and does not commit.

### 6.1. Do not mutate a detached entity expecting it to save automatically

```java
em.persist(event);
em.flush();
em.clear();

event.setPayload("changed"); // Assuming a setter exists.
// No managed dirty checking for this change.
```

To modify after clear, work with a managed instance in the transaction:

```java
OrderEvent managed = em.find(OrderEvent.class, event.getId());
managed.updatePayload("changed");
```

Or, if merging a detached object is genuinely needed:

```java
OrderEvent managedCopy = em.merge(event);
```

`merge()` returns a **managed copy**, while the original `event` remains detached. Do not merge tens of thousands of complex graphs just to "undo" an unnecessary `clear()`.

## 7. `flush()` can emit SQL earlier than expected

In the example, we placed flush after each chunk. However, Hibernate may have to execute SQL **earlier**:

- The `IDENTITY` ID generator may require an early INSERT to obtain the ID.
- A query inside the loop can trigger auto-flush under flush mode `AUTO`.
- Cascades/constraints or other operations may require synchronization per provider mechanics.
- Code may call `flush()` explicitly in another helper/repository.

Therefore, when measuring SQL execution counts, do not deduce them solely from how many times you called `flush()`.

### 7.1. `persist()` does not always stay purely in RAM

With `SEQUENCE`, Hibernate can obtain/assign identifiers beforehand and defer INSERT until flush. With `IDENTITY`, INSERT may need to run immediately to obtain the generated key, depending on provider/configuration.

The key point is that **INSERT timing and JDBC batching opportunities depend on the ID strategy**.

## 8. `hibernate.jdbc.batch_size` differs from `chunkSize`

Both concepts are often loosely called "batch", yet their functions differ:

- `hibernate.jdbc.batch_size`: number of compatible DML statements Hibernate/JDBC attempts to group into one JDBC batch.
- `chunkSize` in code: number of entities/inputs processed before `flush()` and `clear()` to manage Persistence Context size.

Example:

```properties
hibernate.jdbc.batch_size=25
```

and:

```java
int chunkSize = 100;
```

Conceptually:

```text
100 managed entities in one chunk
        |
        | flush
        v
JDBC layer can group compatible INSERTs
        |
        ├─ batch of ~25 statements
        ├─ batch of ~25 statements
        ├─ batch of ~25 statements
        └─ batch of ~25 statements
        |
        v
clear -> detach entities from Persistence Context
```

This is an illustration. If INSERTs span multiple tables/SQL shapes, or the driver/ID strategy lacks support, the number of JDBC batches can differ significantly.

### 8.1. Comparison table

| Criterion | JDBC batching | Chunked flush/clear |
| --- | --- | --- |
| Goal | Reduce round-trip cost when sending DML | Bound managed state/dirty-checking |
| Main control | `hibernate.jdbc.batch_size` | `chunkSize` variable and `em.flush()/clear()` |
| Unit | JDBC statement batch | Entity/input units in context |
| Impact on L1 memory | Does not release managed entities itself | Yes, after `clear()` |
| Impact on transaction | Does not auto-commit | Does not auto-commit |
| Can be used alone | Yes | Yes |
| Should combine for large inserts/updates | Usually yes | Usually yes |

### 8.2. Do not confuse with `@BatchSize`

```java
@org.hibernate.annotations.BatchSize(size = 16)
```

and:

```properties
hibernate.default_batch_fetch_size=16
```

are mechanisms for **batch fetching when reading lazy entities/collections**, not JDBC insert/update batching.

## 9. Configuring Hibernate JDBC batching

With Hibernate ORM:

```properties
hibernate.jdbc.batch_size=25
hibernate.order_inserts=true
hibernate.order_updates=true
```

With Spring Boot:

```properties
spring.jpa.properties.hibernate.jdbc.batch_size=25
spring.jpa.properties.hibernate.order_inserts=true
spring.jpa.properties.hibernate.order_updates=true
```

Explanation:

- `hibernate.jdbc.batch_size`: default JDBC batch size.
- `hibernate.order_inserts`: lets Hibernate group INSERTs by entity type/SQL shape, potentially increasing batching.
- `hibernate.order_updates`: sorts UPDATEs by entity type/PK, potentially increasing batching or reducing deadlocks in some workloads.

**Enabling all three settings does not guarantee every DML is batched.** ID generators, SQL shapes, drivers, cascades, version handling, and statement ordering all play a role.

### 9.1. What is a reasonable batch size?

Values 20–50 are common experimental starting points in Hibernate guides, not a fixed rule. For real workloads, benchmark 10, 25, 50, or other values.

A very large batch can:

- Increase the number of parameters/statements held in the driver.
- Increase memory buffers.
- Make error reporting/diagnostics harder.
- Hit driver or database limits.
- Fail to improve throughput if the bottleneck is disk indexes/constraints rather than network round trips.

### 9.2. Per-Session configuration

Modern Hibernate versions have an API to set JDBC batch size at Session scope:

```java
import org.hibernate.Session;

Session session = em.unwrap(Session.class);
session.setJdbcBatchSize(25);
```

Check the API of your version and remember this is Hibernate-specific. `chunkSize` in the loop remains managed by application code.

## 10. `GenerationType.IDENTITY` can hinder JDBC INSERT batching

Example:

```java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
```

When using an identity column, Hibernate usually has to execute the INSERT to retrieve the generated identifier for the entity. The Hibernate User Guide notes that identity-based ID generation causes Hibernate not to use JDBC batching for INSERTs in the normal case.

This means:

```properties
hibernate.jdbc.batch_size=50
```

is **not enough** to make 50 INSERTs of an `IDENTITY` entity be sent as a JDBC batch.

High-level comparison:

| ID strategy | Characteristics | Impact on insert batching |
| --- | --- | --- |
| `IDENTITY` | DB generates ID at INSERT | Usually hinders Hibernate JDBC INSERT batching |
| `SEQUENCE` | ORM can fetch ID before INSERT | Can batch INSERTs better |
| Sequence with allocation/pooling | Hibernate pre-fetches multiple IDs from sequence | Reduces ID allocation round trips, favors batching |
| Assigned UUID/ID | ID known before INSERT | Can batch, though mapping and indexes must be weighed |
| `TABLE` generator | Uses ID allocation table | Has overhead/locking, usually not preferred if DB supports sequences |

Do not change an ID strategy in production solely to "enable batching": migration, uniqueness, sequence allocation, foreign keys, and existing data must all be checked.

### 10.1. Sequence `allocationSize`

```java
@SequenceGenerator(
    name = "order_event_seq",
    sequenceName = "order_event_seq",
    allocationSize = 50
)
```

allows Hibernate to allocate a block of IDs without querying the database for every entity.

However, the DB sequence and mapping allocation must match the actual optimizer/DDL. In projects using schema validation, mismatches can cause bootstrap errors. A migration must be planned if changing allocation on a live schema.

## 11. Batch INSERT with relationships and cascades

Not every loop persists a standalone entity.

Suppose:

```text
Order
  ├─ OrderLine
  ├─ OrderLine
  └─ OrderLine
```

A single:

```java
em.persist(order);
```

can cascade persist to `OrderLine` instances thanks to:

```java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
```

If an order has 500 lines, `chunkSize = 50 orders` can create **over 25,000 managed entities** in a single chunk.

### 11.1. Choose chunk unit based on the aggregate graph

The chunk unit can be:

- Number of simple entities.
- Number of aggregate roots.
- Estimated total child entities.
- Volume of payload read.
- Expected number of DML statements.
- Memory/latency limit per benchmark.

Do not claim `chunkSize=100` means "only 100 entities in L1".

### 11.2. Keep relationship order valid

If a child has a `NOT NULL` FK to its parent, SQL must satisfy the dependency. Hibernate typically plans action ordering from mappings/cascades, but do not rely on Java list order as a guarantee of unique SQL ordering.

You should:

- Set the owning side of the relationship.
- Scope cascade persist appropriately to the aggregate.
- Verify FK constraints in the database.
- Do not clear before children are properly persisted/flushed.
- Do not put `CascadeType.ALL` on associations to shared entities just to save a persist call.

## 12. Do not inadvertently keep a parent managed across multiple chunks

Suppose the same `Customer` is used for 10,000 `OrderEvent` records.

```java
Customer customer = em.find(Customer.class, customerId);

for (...) {
    // persist children with an association to customer
    ...
    em.flush();
    em.clear();
}
```

After `em.clear()`, the `customer` variable still exists in Java, but is **detached**.

If you continue using it like a managed object with an inappropriate PERSIST cascade, Hibernate may throw errors about detached entities or fail to track changes as intended.

Options:

1. Do not cache a managed parent instance across chunks after clear.
2. Store the **ID**, then fetch `em.getReference(Customer.class, customerId)` in the current context when assigning the FK.
3. Or `em.find()` again if state/validation is required.
4. Do not cascade persist to an already-existing shared parent just because a new child references it.

Example:

```java
Long customerId = ...;

for (...) {
    Customer customerRef =
        em.getReference(Customer.class, customerId);

    OrderEvent event = ...; // Assuming event has an association to Customer.
    event.setCustomer(customerRef);

    em.persist(event);

    if (++count % chunkSize == 0) {
        em.flush();
        em.clear();
    }
}
```

This is a sketch for an entity with a `Customer` association, **distinct from the `OrderEvent` with only `Long orderId` at the start of the lesson**. `getReference()` can create a proxy without checking row existence; an FK/constraint or subsequent access later discovers an invalid ID.

## 13. Batch UPDATE and chunked dirty checking

Importing is not the only use case. You may need to update hundreds of thousands of orders.

Processing pattern:

```java
long updated = 0L;

tx.begin();

for (Long id : orderIds) {
    PurchaseOrder order =
        em.find(PurchaseOrder.class, id);

    if (order == null) {
        continue;
    }

    order.setStatus(OrderStatus.ARCHIVED);
    updated++;

    if (updated % chunkSize == 0) {
        em.flush();
        em.clear();
    }
}

if (updated % chunkSize != 0) {
    em.flush();
    em.clear();
}

tx.commit();
```

Here `setStatus()` is an illustrative business method; `PurchaseOrder`/`OrderStatus` must be defined in the application.

Hibernate dirty-checks managed entities and generates `UPDATE`s on flush if state changed accordingly.

### 13.1. Batch UPDATE vs `update query`

Two approaches:

**Entity-by-entity:**

```java
Order order = em.find(Order.class, id);
order.archive();
```

- Uses lifecycle and dirty checking.
- Can trigger callbacks.
- Can apply optimistic version checks.
- Needs L1 context and SELECT count management.

**Bulk HQL/SQL:**

```java
int affected = em.createQuery("""
    update Order o
    set o.status = :status
    where o.status = :oldStatus
    """)
    .setParameter("status", OrderStatus.ARCHIVED)
    .setParameter("oldStatus", OrderStatus.COMPLETED)
    .executeUpdate();
```

- One bulk statement can process many rows.
- Does not go through per-entity dirty checking like mutating managed objects.
- Can bypass default entity callbacks/version semantics; must design explicitly.
- Already-loaded entities in the Persistence Context may hold stale state.

If only changing one column across massive rows without needing entity lifecycle, a bulk UPDATE may fit better than a `find` + flush/clear loop. However, do not treat the two approaches as behaviorally equivalent.

## 14. Avoid bulk `merge()` when unnecessary

An error-prone pattern:

```java
for (DetachedOrder order : input) {
    em.merge(order);
}
```

The issue is not just memory:

- `merge()` may need a SELECT to obtain managed state.
- Cascade MERGE can traverse a large object graph.
- `merge()` returns a **managed copy**, without making the passed-in object managed.
- A stale detached graph can overwrite newer fields or associations.
- `@Version`/optimistic locking can raise conflicts at merge/flush.
- After `clear()`, all managed copies also become detached.

If input contains only an ID and a few fields to change, it is usually clearer to do:

```java
Order managed = em.find(Order.class, input.id());
managed.changeStatus(input.newStatus());
```

and flush/clear in chunks. Or use an update query with appropriate version/constraints when lifecycle is unnecessary.

Do not use `merge()` as an automatic workaround to dodge every detached error after clear.

## 15. Multiple chunk transactions vs. one large transaction

A single large transaction with many flush/clear calls still holds:

- The DB transaction open until the end of the entire import.
- Row locks/transaction resources depending on DML/isolation.
- Undo/WAL/redo logs and MVCC snapshots for a long transaction.
- Risk of rolling back everything on a late error.

For multi-million-row imports, even with L1 memory bounded, **the database transaction can still be too large**.

Another strategy is **each chunk is a separate transaction**:

```text
Chunk 1: BEGIN -> persist -> flush -> COMMIT
Chunk 2: BEGIN -> persist -> flush -> COMMIT
Chunk 3: BEGIN -> persist -> flush -> COMMIT
...
```

This shortens transaction hold time, at the trade-off of:

- Committed chunks do not roll back if a later chunk fails.
- The import is no longer atomic at the whole-file level.
- Requires designing retries, idempotency, checkpoints, and job status.
- Readers can see partially loaded new data.

### 15.1. Decision table

| Criterion | One transaction, multiple flush/clear | One transaction per chunk |
| --- | --- | --- |
| Full-import atomicity | Yes, if a single DB transaction | No |
| Bounded Persistence Context | Yes, if cleared properly | Yes, if context/transaction managed properly |
| DB locks/undo/WAL duration | Can be very long | Usually shorter per chunk |
| Rollback on error in last chunk | Undoes everything | Only failed/uncommitted chunk |
| Resume/checkpoint | Simpler atomicity, expensive rollback | Mandatory to design when needed |
| Suitable for | Moderate batches requiring all-or-nothing | Large datasets accepting partial progress |

You cannot simultaneously "commit per chunk to shorten long transactions" and "have one rollback undo every already-committed chunk" without compensation mechanisms or distributed coordination beyond basic transactions.

## 16. Example committing per chunk with Jakarta Persistence

A straightforward approach is opening a fresh EntityManager/transaction for each input group:

```java
public long importInCommittedChunks(
        Iterator<EventInput> source,
        int chunkSize
) {
    if (chunkSize <= 0) {
        throw new IllegalArgumentException("chunkSize");
    }

    long total = 0;

    while (source.hasNext()) {
        EntityManager em = emf.createEntityManager();
        EntityTransaction tx = em.getTransaction();

        int inChunk = 0;

        try {
            tx.begin();

            while (inChunk < chunkSize && source.hasNext()) {
                EventInput item = source.next();
                em.persist(new OrderEvent(
                    item.orderId(),
                    item.eventType(),
                    item.occurredAt(),
                    item.payload()
                ));
                inChunk++;
            }

            em.flush();
            tx.commit();

            total += inChunk;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        } finally {
            em.close();
        }
    }

    return total;
}
```

Each chunk uses a fresh `EntityManager` and closes it after the transaction, so `clear()` is not needed to free the context after closing. If a single transaction manages multiple chunks in the same EntityManager, flush/clear remains necessary.

### 16.1. Input reading order and retries

The example above pulls each item from the `Iterator` before commit. If the chunk fails, the source has already advanced; **you cannot automatically retry the same chunk** unless the data was buffered or the source supports checkpoints/replay.

In production, consider:

- Reading and holding the bounded chunk input until commit.
- Marking the checkpoint only after a successful commit.
- Logging job ID/chunk offset.
- Using idempotency keys and unique constraints for imported data.
- Retrying in a new transaction without duplicating rows.

## 17. Spring `@Transactional`: one large transaction or multiple chunks?

A service:

```java
@Service
public class ImportService {

    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void importAll(List<EventInput> input) {
        int i = 0;

        for (EventInput item : input) {
            em.persist(toEntity(item));

            if (++i % 100 == 0) {
                em.flush();
                em.clear();
            }
        }
    }
}
```

is still **one transaction** around the entire method, not 100 transactions just because `flush/clear` is called every 100 items.

Spring commits when the method completes successfully per the configured transaction manager. In the example, `toEntity()` is an application helper.

### 17.1. `@Transactional(readOnly = true)` is not for batch writes

Some Hibernate/Spring setups optimize flushing/dirty checking when a transaction is read-only. Do not mark an import job `readOnly = true`; writes require an appropriate write transaction.

### 17.2. Per-chunk transactions in a separate bean

A design:

```java
@Service
public class ChunkWriter {

    @PersistenceContext
    private EntityManager em;

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void write(List<EventInput> chunk) {
        for (EventInput item : chunk) {
            em.persist(toEntity(item));
        }

        em.flush();
    }
}
```

Another coordinator calls it:

```java
@Service
public class ImportCoordinator {

    private final ChunkWriter writer;

    public ImportCoordinator(ChunkWriter writer) {
        this.writer = writer;
    }

    public void importAll(Iterator<EventInput> source) {
        while (source.hasNext()) {
            List<EventInput> chunk = nextChunk(source, 100);
            writer.write(chunk);
            checkpointAfterSuccessfulCommit(chunk);
        }
    }
}
```

The `toEntity`, `nextChunk`, and `checkpointAfterSuccessfulCommit` helpers are application components to implement. With Spring proxy-based transactions, `ChunkWriter.write()` must be called **through the Spring proxy** from another bean; self-invocation inside the same class may fail to start a new transaction as expected.

### 17.3. Mind the timing of checkpoints

`writer.write(chunk)` returns after the transaction interceptor finishes committing when invoked properly through a proxy. However, checkpoints written elsewhere still require transaction/reliability design. A crash between commit and checkpoint can cause the chunk to be reprocessed. Therefore, use unique business keys, appropriate `INSERT ... ON CONFLICT`, or idempotent upsert logic depending on the domain.

## 18. Does Spring `saveAll()` solve everything automatically?

With Spring Data JPA:

```java
repository.saveAll(entities);
```

does not guarantee the application has a complete optimal batching strategy.

Depending on entity state, the repository may call `persist` or `merge` per entity. Calling `saveAll` on a massive list in one transaction can still cause the Persistence Context to retain many objects.

```java
repository.saveAllAndFlush(entities);
```

can trigger a flush, yet **flush is not clear**. While entities remain managed, the L1 cache can still grow large.

For large-scale imports:

- Check transaction boundaries.
- Check Hibernate JDBC batch settings.
- Check ID strategy.
- Choose bounded input chunks.
- Use EntityManager flush/clear or open a context/transaction per chunk.
- Measure actual SQL/JDBC batches.

Do not assume it "is already batched" just because the method name contains `All`.

## 19. Reading large inputs without loading everything onto the heap

If the source is a CSV file with millions of lines, this code:

```java
List<EventInput> all = Files.lines(path)
    .map(this::parse)
    .toList();
```

holds the entire input on the heap. Even with `em.clear()` in the processing loop, the `all` list remains alive.

A streaming approach:

```java
try (Stream<String> lines = Files.lines(path)) {
    Iterator<EventInput> iterator = lines
        .skip(1)
        .map(this::parse)
        .iterator();

    importer.importEvents(iterator, 100);
}
```

Here:

- The file stream closes when leaving `try`.
- Each line is parsed as the iterator advances.
- The Persistence Context is flushed/cleared per chunk.
- The whole file is never held in a List.

Add validation, UTF-8 encoding, CSV quoting/escaping, line-error handling, and payload size limits. `String.split(",")` is insufficient for standard CSV containing commas inside quotes.

### 19.1. Source input is another database

If copying data from a source database to a target, reading millions of source entities in the same Persistence Context can bloat the heap. Prefer ID/DTO projections, pagination, or cursors with clear lifecycles.

Do not think clearing only the target EntityManager releases the source Session; they may be two distinct persistence contexts.

## 20. Reading entities to UPDATE: keyset pagination

Suppose a large table needs updating. Avoid:

```java
List<Order> all = em.createQuery(
    "from Order",
    Order.class
).getResultList();

for (Order order : all) { ... }
```

because `all` holds all Java references and Hibernate manages a vast number of entities.

An approach reading IDs via keyset pagination:

```java
long lastSeenId = 0L;
int pageSize = 100;

while (true) {
    List<Long> ids = em.createQuery("""
        select o.id
        from Order o
        where o.id > :lastId
        order by o.id
        """, Long.class)
        .setParameter("lastId", lastSeenId)
        .setMaxResults(pageSize)
        .getResultList();

    if (ids.isEmpty()) {
        break;
    }

    for (Long id : ids) {
        Order order = em.find(Order.class, id);
        if (order != null) {
            order.archive();
        }
    }

    em.flush();
    em.clear();

    lastSeenId = ids.get(ids.size() - 1);
}
```

This is a conceptual pattern assuming positive ascending IDs, a PK index, and all operations inside well-designed transaction boundaries.

### 20.1. Why not use incrementing OFFSET while modifying the dataset?

If a paging query filters `status = 'ACTIVE'` while you change each row's status from ACTIVE to ARCHIVED, the result set shrinks after every chunk. `OFFSET 100`, `OFFSET 200` can **skip rows** because earlier rows no longer match the filter.

Keyset pagination on a stable ID:

```sql
WHERE id > :lastSeenId
ORDER BY id
LIMIT :pageSize
```

usually avoids this offset-shift bug. However:

- Concurrent inserts/deletes can still affect the visible dataset.
- IDs are not monotonically meaningful in business terms in every schema.
- If sorting by multiple columns, an appropriate keyset tuple/tie-breaker is needed.
- If an exact snapshot is needed, define a transaction isolation/snapshot policy.

### 20.2. Should you stream JPA entities and clear inside the loop?

Hibernate supports cursor/scroll/stream APIs, but reading entities from a cursor while calling `clear()` on the same Session has constraints regarding cursor lifecycle, connections, lazy loading, and provider behavior.

For critical imports/updates, **paginating IDs/DTOs and loading per chunk** is usually easier to control. If using `scroll()`/`Stream` at scale, test provider/dialect behavior, close cursors, bound memory, and avoid transactions staying open indefinitely.

## 21. Handling errors raised at flush

A `persist()` call does not immediately issue an INSERT. Consequently, an exception may appear only at:

```java
em.flush();
```

For example:

- UNIQUE constraint violation.
- Foreign key pointing to a non-existent row.
- NOT NULL/CHECK violation.
- JDBC batch error on a statement.
- Deadlock/lock timeout.
- Optimistic lock failure on UPDATE/DELETE.
- Database connection failure.

In a JDBC batch, errors may be wrapped in `BatchUpdateException`, `PersistenceException`, or an appropriate Hibernate/Spring exception.

### 21.1. After a flush error, do not continue using the context as if nothing happened

Unsafe example:

```java
try {
    em.flush();
} catch (Exception ex) {
    // Log and continue em.persist(...) in the same transaction.
}
```

If flush fails, the transaction/session may no longer be in a safe state to use. Standard handling is:

1. Record the error.
2. Roll back the transaction.
3. Close/discard the failed EntityManager/Session.
4. Start a new transaction if retry is valid.
5. Re-read needed data and follow your idempotency/concurrency policy.

Do not simply call `em.clear()` and continue to "fix" a failed JDBC batch. Clear does not restore the database transaction to a clean state.

### 21.2. Do not claim to know the exact failing record from SQL order

Hibernate can reorder INSERTs/UPDATEs and JDBC drivers can report incomplete affected counts. To identify failing records, add input IDs/business keys, audit logging, and chunk isolation/shrinking on retry, rather than relying on statement position in the batch.

## 22. Roll back everything or handle partial success?

With one large transaction:

```text
BEGIN
  flush chunk 1
  flush chunk 2
  flush chunk 3 -> constraint error
ROLLBACK
```

SQL flushed in chunks 1 and 2 remains inside the transaction and will be rolled back along with chunk 3.

With per-chunk commits:

```text
chunk 1 -> COMMIT ✓
chunk 2 -> COMMIT ✓
chunk 3 -> ROLLBACK ✗
```

Chunks 1 and 2 remain in the DB. The job needs to know where to resume.

### 22.1. Idempotency matters more than blind retries

For example, if each input event has a unique `externalEventId`, you can add a unique constraint:

```sql
ALTER TABLE order_events
ADD CONSTRAINT uk_order_events_external_event
UNIQUE (external_event_id);
```

This DDL assumes the schema has an `external_event_id` column; add the migration/field first if applying it.

When retrying a chunk that already committed before the checkpoint was saved, a unique key or idempotent upsert prevents creating duplicate events. Depending on the domain, duplicates can:

- Be ignored as a safe retry.
- Report a conflict.
- Be updated in a controlled way.
- Be routed to a dead-letter queue.

Do not automatically ignore every constraint exception: a UNIQUE violation can represent bad data, not just a duplicate retry.

## 23. Batch updates and optimistic locking

An entity with:

```java
@Version
private long version;
```

When updating a managed entity, Hibernate normally includes the version in `WHERE` to detect stale writes.

Conceptual example:

```sql
UPDATE purchase_orders
SET status = ?, version = ?
WHERE id = ? AND version = ?;
```

If another transaction modified the version, the updated row count may not match expectations, leading to an optimistic locking exception.

With JDBC batching, the driver must support appropriate affected row counts so Hibernate can process optimistic locking. Details and configuration depend on Hibernate/driver version.

**Flush/clear does not disable optimistic locking.** A conflict may surface only at flush after 100 entities. When that happens, roll back and resolve in a new transaction per business rules.

### 23.1. Native/bulk DML does not automatically carry the same version semantics

If replacing an entity loop with native SQL:

```sql
UPDATE purchase_orders
SET status = 'ARCHIVED'
WHERE status = 'COMPLETED';
```

the DB executes it directly; this SQL does not automatically increment or check version like Hibernate managed updates. To protect concurrency, design an appropriate version predicate/increment.

Do not treat bulk updates as fully equivalent in lifecycle, callbacks, and versioning.

## 24. Dirty checking and the number of managed entities

Hibernate dirty-checks managed entities on flush to decide whether UPDATEs are needed. With many managed instances, state inspection work grows.

Example:

```java
List<Order> orders = em.createQuery(
    "from Order",
    Order.class
).getResultList();

for (Order order : orders) {
    order.recalculate();
}
em.flush();
```

If `orders` contains 100,000 entities, the ORM must manage state across a massive set. Splitting into chunks helps:

- Temporarily bound the number of entities loaded at once.
- Reduce snapshots/collections held in context.
- Reduce objects considered on subsequent flushes.
- Lower heap/GC pressure.

Bytecode enhancement can optimize part of dirty tracking, but **does not solve** an application holding too many managed entities/collection graphs.

## 25. `clear()` does not free every kind of cache

There are multiple cache layers:

| Layer | Scope | What does `em.clear()` do? |
| --- | --- | --- |
| Application-held Java List/Map | Application code | Does not clear references |
| L1 Persistence Context | EntityManager/Session | Detaches all managed entities |
| Hibernate action/dirty tracking state | Per Session | Flush then clear drops completed state |
| L2 cache | SessionFactory/shared cache | Does not clear L2 cache |
| Query cache | Per provider config | Does not evict all entries |
| Database buffer pool | DB server | Unrelated |
| JDBC driver statement buffers | Driver/connection | Does not directly free all driver resources |

Do not call `em.clear()` expecting it to reset the entire heap or all caches in the system.

### 25.1. When to use `detach(entity)` instead of clear?

If you only want to detach a single entity:

```java
em.detach(entity);
```

may fit better than `clear()` inside a unit of work that still needs to manage other entities. However, for importing a stream of independent aggregates in chunks, `clear()` is usually simpler.

Do not detach individual entities before flushing if pending changes remain.

## 26. Flush mode affects synchronization timing

JPA provides:

```java
em.setFlushMode(FlushModeType.AUTO);
em.setFlushMode(FlushModeType.COMMIT);
```

- `AUTO`: the provider may flush before queries when needed to uphold query semantics.
- `COMMIT`: defers flush closer to commit in compatible situations; effects on queries inside the transaction follow specification/provider rules.
- Hibernate also has its own flush modes depending on API/version.

For batch imports, do not arbitrarily set `MANUAL` or disable auto-flush without understanding the semantics. The algorithm already explicitly calls `em.flush()` per chunk; keep configuration consistent and test whenever queries interleave in the loop.

### 26.1. Queries mid-chunk can trigger early SQL

```java
em.persist(event1);
em.persist(event2);

Long count = em.createQuery(
    "select count(e) from OrderEvent e",
    Long.class
).getSingleResult();
```

In `AUTO` mode, Hibernate can flush pending INSERTs before the count query. If a job needs high throughput, avoid unnecessary queries inside the hot loop.

## 27. SQL ordering and constraints

`hibernate.order_inserts=true`/`order_updates=true` can reorder DML to improve batching. This is **not a guarantee of preserving loop insertion order**.

Example:

```java
em.persist(eventA);
em.persist(eventB);
```

does not mean the SQL statement/DB order always puts A before B when multiple entity types/relationships exist.

If business logic needs event ordering, store an explicit sequence/timestamp column and use `ORDER BY` when reading. Do not use physical INSERT order to represent event ordering.

### 27.1. Unique constraints and "swapping" data

When two entities swap a UNIQUE value in the same transaction, executing UPDATEs in a particular order can trigger an intermediate constraint violation even though the final state is valid on paper. `flush()` does not make database constraints deferred.

Design schema/transactions/SQL explicitly (e.g., deferrable constraints if DBMS supports them, or updating via a valid temporary value) rather than hoping Hibernate action ordering always resolves it.

## 28. Benchmark batch size and chunk size independently

Suppose:
- `hibernate.jdbc.batch_size = 25`.
- `chunkSize = 100`.

Test pairs like:

| JDBC batch size | Chunk size | Experiment idea |
| ---: | ---: | --- |
| 0 | 100 | Baseline without JDBC batching, bounded context |
| 10 | 100 | Small DML batching |
| 25 | 100 | Starting point |
| 50 | 100 | Larger JDBC batches |
| 25 | 50 | More frequent flush/clear |
| 25 | 500 | Fewer flushes, larger context |
| 50 | 500 | Balance against real throughput/heap |

Do not change both parameters simultaneously or you will not know which one drove the improvement.

### 28.1. Metrics to measure

- Successful records/second.
- Total import duration and p95/p99 chunk latency.
- Used/peak heap, GC pauses, CPU.
- Actual JDBC batch executions/round trips.
- Prepared statements, SQL INSERT/UPDATE counts.
- Database CPU, WAL/redo/undo, lock waits, transaction duration.
- Query/cache behavior if SELECTs are interleaved.
- Rollback duration on mid-job or late-job failures.

### 28.2. Is JDBC batching actually enabled?

Check:
- Whether the ID strategy allows batch INSERTs.
- Whether SQL insert statements share the same shape/table.
- Whether Hibernate/JDBC batch size is set on the right Session.
- Whether the driver supports batch execution.
- Whether `order_inserts` helps group statements of the same kind.
- Whether early SQL occurs due to `IDENTITY`/query auto-flush.

A log showing 100 INSERT statements **does not prove** the driver sent 100 network round trips; likewise, fewer log lines do not prove SQL was batched. Use a datasource proxy, JDBC driver metrics, database logs, or appropriate tracing.

## 29. Hibernate Statistics and SQL logging

You can enable:

```properties
hibernate.generate_statistics=true
```

In Spring Boot:

```properties
spring.jpa.properties.hibernate.generate_statistics=true
logging.level.org.hibernate.SQL=DEBUG
```

Reading statistics:

```java
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sf =
    emf.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();
stats.clear();

long before = stats.getEntityInsertCount();

// Execute an isolated import/test.

long inserted =
    stats.getEntityInsertCount() - before;

System.out.println("Entity inserts: " + inserted);
System.out.println(
    "Flush count: " + stats.getFlushCount()
);
System.out.println(
    "Prepared statement count: " +
        stats.getPrepareStatementCount()
);
```

**Statistics are SessionFactory-scoped**; parallel tests can pollute numbers. `getPrepareStatementCount()` does not equal network round trips or JDBC batch counts. Use driver/datasource metrics to verify real batching.

Do not enable bind-parameter logging for sensitive data in production.

## 30. Integration test: flush/clear detaches entities

A test requires a real `EntityManagerFactory` with a matching schema. Example:

```java
@Test
void clearDetachesEntitiesAfterFlush() {
    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();

    Long id;

    try {
        tx.begin();

        OrderEvent event = new OrderEvent(
            101L,
            "ORDER_CREATED",
            Instant.parse("2026-01-01T00:00:00Z"),
            "{}"
        );

        em.persist(event);
        assertTrue(em.contains(event));

        em.flush();
        id = event.getId();

        em.clear();
        assertFalse(em.contains(event));

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    } finally {
        em.close();
    }

    try (EntityManager verify = emf.createEntityManager()) {
        assertNotNull(verify.find(OrderEvent.class, id));
    }
}
```

This is an **illustrative test body**, requiring JUnit imports, an `emf` fixture, schema/sequence setup, and proper teardown. `EntityManager` supports `close()`; `try-with-resources` syntax depends on the Jakarta Persistence version and project API — if the version does not implement `AutoCloseable`, use `try/finally` to close.

### 30.1. Testing rollback despite flush

```java
tx.begin();

em.persist(new OrderEvent(...));
em.flush();
em.clear();

tx.rollback();
```

After rollback, open a new EntityManager, query by business key/ID, and verify the row was not committed. Lesson: **flush is not commit**.

### 30.2. Testing an incomplete final chunk

Import 23 inputs with chunk size 10. Verify after commit there are all 23 rows, not 20. This test catches forgetting the final remainder flush logic.

### 30.3. Testing memory behavior accurately

A small test of 20 records does not prove bounded heap at 2 million records. Use a dedicated benchmark/profile with streaming input, measuring heap/GC and managed instance counts; do not put flaky hardcoded heap thresholds in unit tests.

## 31. Common issues

| Symptom | Cause | Solution |
| --- | --- | --- |
| Import very slow / heap grows steadily | L1 retains all managed entities | Flush then clear in chunks, stream input |
| Called flush yet heap remains high | Didn't clear; application List still holds objects | Clear context and release non-ORM references |
| Lost changes in final chunk | Cleared before flush or forgot remainder | Flush before clear, handle remainder |
| Called flush thinking it committed | Confused transaction semantics | Commit/rollback explicitly |
| JDBC batching not working | `IDENTITY`, batch size 0, varying SQL shapes | Check ID strategy/driver/settings |
| `saveAllAndFlush` still eats memory | Flush does not detach managed instances | Consider clear/chunked context |
| Entity not updated after clear | Became detached | Find/merge managed copy deliberately |
| Cascade throws detached entity error | Reused detached parent or wrong cascade | Use ID/getReference in current context |
| Flush fails UNIQUE after 100 records | Constraint checked at flush | Roll back and handle failing chunk in new tx |
| Flush failed, continuing causes more errors | Persistence Context/tx no longer safe | Roll back and discard context |
| Commit-per-chunk leaves partial import | Full-job atomicity no longer applies | Checkpoints, idempotency, retry policy |
| `@Transactional` inner method fails to open new tx | Self-invocation bypasses proxy | Separate bean/proxy or TransactionTemplate |
| Batch update skips records | OFFSET on shrinking dataset | Keyset pagination on stable key and tx policy |
| Stats show many prepared statements | Stats do not directly count JDBC batch trips | Use datasource/driver metrics |
| Fast on H2 yet slow on PostgreSQL | Different driver/DB plan/constraints | Benchmark on production-like DB |
| Clear causes lazy collection error | Entity/proxy was detached | Load needed data before clear or use DTOs |
| Large batches lengthen locks/undo | One giant DB transaction | Consider per-chunk commits weighing atomicity |

## 32. Strategy selection workflow

**Step 1 — Determine atomicity requirements.** Must the whole import be all-or-nothing, or is per-chunk commit acceptable?

**Step 2 — Measure baseline.** Heap, GC, throughput, SQL/JDBC batch counts, transaction duration.

**Step 3 — Check ID strategy.** If INSERTs use `IDENTITY`, do not expect JDBC insert batching like SEQUENCE.

**Step 4 — Configure JDBC batching.** Choose moderate `hibernate.jdbc.batch_size`, check driver and `order_inserts`/`order_updates`.

**Step 5 — Choose chunk unit.** By entity/aggregate count and object graph size; not just root count.

**Step 6 — Structure the loop.** `persist`/mutate → `flush` → `clear`, and handle the remainder at the end.

**Step 7 — Ensure bounded input.** Streaming/paginated IDs/DTOs, avoid Lists of millions of objects.

**Step 8 — Handle detached references.** After clear, do not reuse an old managed parent; reload/re-reference when needed.

**Step 9 — Choose transaction boundaries.** One large transaction if atomicity is required and the DB handles it; per-chunk transactions if data is massive and partial progress is managed.

**Step 10 — Handle errors and idempotency.** Roll back/discard context after flush failure, retry from chunk checkpoint, unique business keys.

**Step 11 — Verify SQL and constraints.** FKs, UNIQUE, versioning, callbacks, reordering, JDBC batch execution.

**Step 12 — Production-like benchmark.** Do not pick batch/chunk sizes solely from a tiny in-memory test.

## 33. Scenario exercises

### Exercise 1 — Flush and commit

After `em.flush()` for 100 events, the transaction rolls back. Do the events remain in the DB?

**Answer:** No, assuming the database transaction rolls back successfully. Flush does not commit.

### Exercise 2 — Clear before flush

```java
em.persist(event);
em.clear();
em.flush();
```

Is this safe?

**Answer:** No. Clear detaches before synchronizing pending changes; you must flush before clearing.

### Exercise 3 — Bounding the Persistence Context

Importing 100,000 entities with `chunkSize=100`; flushing/clearing every 100. Will L1 still accumulate all 100,000 managed instances?

**Answer:** In a simple model, no: processed instances are detached periodically. However, other memory may remain due to Lists/cascades/queries and the object graph.

### Exercise 4 — Hibernate batch 25

Configured `hibernate.jdbc.batch_size=25`, without calling clear. Is memory automatically resolved?

**Answer:** No. JDBC batching reduces DML round-trip cost; L1 still holds managed entities if you do not clear/close the context.

### Exercise 5 — `@BatchSize`

Can `@BatchSize(size=25)` be used to batch 25 INSERTs?

**Answer:** No. That annotation is for lazy fetching on reads, not JDBC DML batching.

### Exercise 6 — IDENTITY

Entity uses `GenerationType.IDENTITY`, `hibernate.jdbc.batch_size=50`, yet Hibernate still issues individual INSERTs. Why?

**Answer:** Identity IDs usually must be retrieved right after INSERT; Hibernate does not use standard JDBC insert batching for identity-generated IDs.

### Exercise 7 — Choosing sequence

Is switching `IDENTITY` to `SEQUENCE` just adding an annotation?

**Answer:** No. You must check schema, migrations, allocationSize/DB sequence increment, ID ranges, FKs, and production rollout.

### Exercise 8 — Detached entity

After `flush(); clear();`, you modify `event` and commit. Is an UPDATE guaranteed?

**Answer:** No. Event is detached, no longer dirty-checked; a fresh managed instance or appropriate merge is needed.

### Exercise 9 — Per-chunk commit

Chunks 1 and 2 committed, chunk 3 failed. Does rolling back chunk 3 delete data from chunks 1 and 2?

**Answer:** No. Prior chunks already committed. Checkpoints/idempotency or compensation are needed if business logic requires it.

### Exercise 10 — Spring transaction

A `@Transactional` method calls `flush(); clear();` 50 times. Does it create 50 transactions?

**Answer:** No. Still one transaction wrapping the method, unless genuinely separate transaction boundaries are created.

### Exercise 11 — `saveAllAndFlush()`

Why is `saveAllAndFlush()` insufficient to bound L1?

**Answer:** Flush does not detach managed instances. Clearing, closing the context, or chunked transactions are needed.

### Exercise 12 — CSV streaming

Code uses `List<Input> all = ...toList()` and then flush/clear. Heap stays high—why?

**Answer:** `all` still holds all input records; clear only releases Hibernate L1 references.

### Exercise 13 — Updating with OFFSET

First page of `status=ACTIVE` is changed to ARCHIVED; next page uses OFFSET 100. What might be skipped?

**Answer:** The ACTIVE set shrinks, causing OFFSET to skip unprocessed records. Use keyset pagination on a stable key and an appropriate transaction policy.

### Exercise 14 — Flush fails

`em.flush()` throws a foreign-key violation. Should you `clear()` and continue in the same transaction?

**Answer:** No. Roll back and discard the failed context/transaction; fix input and start a new transaction.

### Exercise 15 — Cascade graph

`chunkSize=50` aggregate roots, each root having 100 children. Does Hibernate hold at most 50 entities?

**Answer:** No. It can hold over 5,000 entities; chunking must account for graph size.

### Exercise 16 — JDBC metrics

Hibernate logs show 100 INSERT lines. Can you conclude the JDBC driver sent 100 round trips?

**Answer:** No. SQL logging and JDBC batch execution/network metrics are two different layers; driver/datasource tracing is required.

### Exercise 17 — Optimistic locking

Batch updating 100 entities with `@Version`; a conflict occurs at `flush()`. What should you do?

**Answer:** Roll back, discard the failed context, re-read state, and decide retry/conflict handling in a new transaction—do not try to continue the old batch.

### Exercise 18 — Choosing transaction strategy

A job importing 5 million events can restart and tolerates data appearing gradually. Is one 5-million-row transaction needed?

**Answer:** Typically you should evaluate commit-per-chunk with idempotency/checkpoints and consistency tests, as an overly long transaction carries heavy DB costs. The decision depends on atomicity requirements and operational constraints.

## 34. Official references

- [Hibernate ORM User Guide — Batch processing](https://docs.hibernate.org/stable/orm/userguide/html_single/#batch): JDBC batching, flush/clear during large inserts/updates, IDENTITY strategy, and stateless sessions.
- [Hibernate ORM User Guide — Persistence Context](https://docs.hibernate.org/stable/orm/userguide/html_single/#pc): managed/detached states, first-level cache, dirty checking.
- [Hibernate ORM User Guide — Flushing](https://docs.hibernate.org/stable/orm/userguide/html_single/#flushing): flush modes, SQL synchronization timing, and commit.
- [Hibernate ORM User Guide — Identifiers](https://docs.hibernate.org/stable/orm/userguide/html_single/#identifiers): sequence/identity generation and allocation strategies.
- [Hibernate ORM Javadoc — `Session`](https://docs.hibernate.org/stable/orm/javadocs/org/hibernate/Session.html): `flush`, `clear`, `setJdbcBatchSize`, and session lifecycle.
- [Jakarta Persistence 3.2 Specification](https://jakarta.ee/specifications/persistence/3.2/jakarta-persistence-spec-3.2.html): entity lifecycle, flush, persistence context, transactions, and detach.
- [Jakarta Persistence 3.2 — `EntityManager`](https://jakarta.ee/specifications/persistence/3.2/apidocs/jakarta.persistence/jakarta/persistence/EntityManager.html): `persist`, `flush`, `clear`, `detach`, `merge`.
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html): `@Transactional`, propagation, proxy semantics, and rollback.
- [Spring Data JPA — Persisting Entities](https://docs.spring.io/spring-data/jpa/reference/jpa/entity-persistence.html): repository save, persist/merge semantics.
- [PostgreSQL Documentation — Transactions](https://www.postgresql.org/docs/current/tutorial-transactions.html): transaction boundaries, commit, and rollback.

`hibernate.jdbc.batch_size`, `hibernate.order_inserts`, `hibernate.order_updates`, Hibernate `Session`, and `StatelessSession` are Hibernate-specific. SQL batching behavior and generated ID details depend on version/dialect/driver. Test on your exact deployment stack rather than assuming H2/test drivers mirror production.

## Conclusion

**Flushing then clearing in chunks** is a foundational technique for bounding the Persistence Context when Hibernate processes large write volumes. `flush()` sends pending changes to the database **within the current transaction**; `clear()` detaches processed entities so L1 does not grow indefinitely. The right order is `flush()` **before** `clear()`, and the final incomplete chunk still needs synchronization.

To optimize practically, distinguish `chunkSize` (bounding managed state) from `hibernate.jdbc.batch_size` (grouping DML at JDBC). Account for ID generators (`IDENTITY` usually hinders INSERT batching), cascade graph size, detached references, dirty checking, SQL ordering, constraints, and optimistic locking. Avoid holding all inputs in a List, choose appropriate transaction boundaries, and design rollback/retry/idempotency when committing per chunk.

Finally, **a transaction with multiple flushes is not multiple commits**. Flush/clear helps Hibernate manage the heap, but does not eliminate the database costs of long transactions. Select configurations through benchmarks and tests on production-like data/drivers/DBMSs, looking at heap, JDBC batch counts, throughput, locking, and transaction duration rather than just counting `persist()` iterations in a loop.
