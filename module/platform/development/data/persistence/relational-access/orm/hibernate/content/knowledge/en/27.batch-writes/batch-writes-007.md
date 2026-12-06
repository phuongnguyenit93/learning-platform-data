# StatelessSession and Its Differences from Context-Managed Session in Hibernate

In Hibernate ORM, a job importing hundreds of thousands of products can use a standard `Session` or a `StatelessSession`. Both APIs work with entity mappings and the database, yet differ in **object state management, SQL emission timing, cascades, and application code responsibilities**.

- **`Session` (stateful)** has a *persistence context*, first-level cache, identity map, dirty checking, write-behind/action queue, and cascade/lifecycle mechanisms.
- **`StatelessSession`** does not maintain a first-level persistence context in that manner. Read entities are not dirty-checked; write operations require explicit `insert()`, `update()`, or `delete()` calls; standard ORM cascades and entity events/interceptors do not run as in a Session.

Example with StatelessSession:

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        Product p = new Product("SKU-001", "Pen", new BigDecimal("15000"));
        ss.insert(p);

        p.rename("Blue Pen");
        ss.update(p);  // No automatic dirty checking.

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

With a standard Session, an entity passed to `persist()` or returned by `get()` becomes managed; Hibernate can detect modifications on the next flush:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Product p = new Product("SKU-002", "Notebook", new BigDecimal("25000"));
        session.persist(p);
        p.rename("Notebook A");

        tx.commit();  // Dirty checking/flush per Session.
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

> **Scope:** Examples follow Hibernate ORM 6.x, Java 17+, Jakarta Persistence, and JDBC. StatelessSession is a **Hibernate-specific** API, not standard JPA `EntityManager`. Batching, multi-row APIs, custom SQL, and certain features differ across Hibernate 5, 6.x, and 7.x releases. Verify against your exact application version; never assume all releases behave identically.

## 1. Why consider StatelessSession?

A naive import might look like this:

~~~java
List<Product> products = parseEntireCsv();
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    for (Product p : products) {
        session.persist(p);
    }
    tx.commit();
}
~~~

With one million records, memory may hold:

1. One million objects in `products`.
2. Entity entries and managed objects in the first-level persistence context.
3. Snapshots for dirty checking.
4. Pending actions prior to flush.
5. Associations/collections and JDBC buffers.

Even if the code is valid, the operation can suffer `OutOfMemoryError`, GC pauses, and lengthy flushes. StatelessSession reduces part of the **ORM state-tracking** overhead; however, if the input is still a List of one million objects, RAM remains huge.

The two competing approaches to compare are **stateful Session + flush/clear** and **StatelessSession + explicit operations**. When many rows can be updated by a single SQL statement, bulk DML/JDBC loaders are a third option.

## 2. Persistence context in stateful Session

The persistence context holds entity instances managed by Hibernate. Within the same Session:

~~~java
Product a = session.get(Product.class, 42L);
Product b = session.get(Product.class, 42L);

assert a == b;
~~~

This comes from the **identity map**: the same entity key has a single managed representation in the context.

~~~java
Product p = session.get(Product.class, 42L);
p.rename("New Name");

// Inside a transaction, Hibernate can UPDATE on flush.
~~~

Related components:

- **Managed lifecycle:** Entities are bound to the persistence context.
- **Dirty checking:** Detects differences between current state and tracked state.
- **Write-behind/action queue:** Groups and orders pending operations until an appropriate flush.
- **Cascades:** Propagates `PERSIST`, `MERGE`, `REMOVE` per association mapping.
- **Callbacks/events:** Coordinates entity listeners and Hibernate events.
- **Auto-flush:** Synchronizes pending SQL per flush mode.

This mechanism is helpful for aggregate/domain logic, yet carries overhead when the number of managed entities becomes huge.

## 3. StatelessSession does not manage dirty state

~~~java
Product p = ss.get(Product.class, 42L);
p.rename("New Name");

// Does not automatically UPDATE the database.
~~~

To write:

~~~java
ss.update(p);
~~~

StatelessSession does not maintain a first-level managed identity map like Session; calling `get()` multiple times can create independent Java objects for the same row:

~~~java
Product a = ss.get(Product.class, 42L);
Product b = ss.get(Product.class, 42L);

// Do not rely on a == b.
~~~

"Stateless" does not mean a Hibernate object has zero operational state. It still holds a JDBC connection, transaction, and query resources. The key point to remember: **there is no managed entity state lifecycle like a stateful Session**.

## 4. Comparison table

| Property | Session with persistence context | StatelessSession |
|---|---|---|
| First-level cache/identity map | Yes | Not in the stateful sense |
| Managed entities | Yes | Not dirty-checked as managed entities |
| Dirty checking | Yes | No |
| Automatic flush of changes | Yes per flush mode | No managed dirty state to flush |
| SQL write-behind/action queue | Yes | Not in the stateful mechanism |
| Common CRUD | `persist`, `merge`, `remove`, `get` | `insert`, `update`, `delete`, `get` |
| ORM cascade | Yes per mapping | No standard lifecycle cascades |
| Orphan removal | Yes per mapping | Not detected automatically |
| Entity events/callbacks | Yes per lifecycle | Bypasses standard lifecycle events/interceptors |
| Entity aliasing in same session | Identity map mitigates risk | Can have multiple copies of the same ID |
| L2 cache | Can use | Typically bypassed |
| JDBC connection/transaction | Yes | Yes |
| Suitable for | Domain CRUD, entity graphs | Bulk reading/writing independent rows |
| JPA portability | Has JPA equivalent | Hibernate-specific |

SQL count and throughput are not fixed solely by this table: generators, mappings, JDBC batching, drivers, and database dialects still affect results.

## 5. Diagram of the two models

~~~mermaid
flowchart LR
    A["Application"] --> B["Stateful Session"]
    B --> C["Persistence context"]
    C --> D["Dirty checking + actions"]
    D --> E["Flush SQL/JDBC"]
    A --> F["StatelessSession"]
    F --> G["Explicit get/insert/update/delete"]
    G --> E
    E --> H["Database"]
~~~

Stateful:

~~~text
get/persist -> managed -> mutate field -> dirty checking -> flush -> commit
~~~

Stateless:

~~~text
get -> Java object -> mutate field -> update(entity) -> commit
~~~

When StatelessSession is called to write, SQL may execute immediately per operation; however, the transaction can still roll back until commit. There is no dirty-check write-behind like a stateful Session.

## 6. Product entity used throughout

~~~java
import jakarta.persistence.*;
import java.math.BigDecimal;

@Entity
@Table(name = "product")
public class Product {
    @Id
    @GeneratedValue(
        strategy = GenerationType.SEQUENCE,
        generator = "product_generator"
    )
    @SequenceGenerator(
        name = "product_generator",
        sequenceName = "product_id_seq",
        allocationSize = 50
    )
    private Long id;

    @Column(nullable = false, unique = true, length = 60)
    private String sku;

    @Column(nullable = false, length = 200)
    private String name;

    @Column(nullable = false, precision = 15, scale = 2)
    private BigDecimal price;

    @Version
    private long version;

    protected Product() {}

    public Product(String sku, String name, BigDecimal price) {
        this.sku = sku;
        this.name = name;
        this.price = price;
    }

    public Long getId() { return id; }
    public String getSku() { return sku; }
    public String getName() { return name; }
    public BigDecimal getPrice() { return price; }
    public long getVersion() { return version; }

    public void rename(String name) { this.name = name; }
    public void changePrice(BigDecimal price) { this.price = price; }
}
~~~

Illustrative PostgreSQL DDL:

~~~sql
CREATE SEQUENCE product_id_seq START WITH 1 INCREMENT BY 50;

CREATE TABLE product (
    id BIGINT PRIMARY KEY,
    sku VARCHAR(60) NOT NULL UNIQUE,
    name VARCHAR(200) NOT NULL,
    price NUMERIC(15,2) NOT NULL,
    version BIGINT NOT NULL
);
~~~

In a real project, sequence allocation/increment, schema migrations, and mappings must align. This snippet serves the lesson only and does not replace production migrations.

## 7. Creating a StatelessSession

~~~java
import org.hibernate.SessionFactory;
import org.hibernate.StatelessSession;

try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    // The owner must close StatelessSession.
}
~~~

If using Hibernate as a JPA provider:

~~~java
SessionFactory sessionFactory =
    entityManagerFactory.unwrap(SessionFactory.class);
~~~

`StatelessSession` is not a standard `EntityManager`, and its API differs from `Session`.

### With Spring `@Transactional`

Do not assume a newly opened `sessionFactory.openStatelessSession()` participates in the exact same transaction/connection as a Spring-managed EntityManager. Verify integration, transaction manager, session ownership, and the actual connection. When managing the session manually, the `beginTransaction/commit/rollback` pattern is clear and illustrative.

## 8. Transactions still matter

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        ss.insert(new Product(
            "SKU-101", "Ballpoint Pen", new BigDecimal("5000")
        ));
        ss.insert(new Product(
            "SKU-102", "Notebook", new BigDecimal("30000")
        ));
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

If the second INSERT fails a unique/FK constraint, rollback reverts previous transactional changes when the DB supports atomicity. `StatelessSession` does not automatically create a distributed transaction for side effects like HTTP calls, message brokers, or filesystem writes.

Do not swallow SQL errors and continue using an aborted transaction; PostgreSQL and many DB environments have strict rollback rules after statement errors.

## 9. Reading with get()

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Product p = ss.get(Product.class, 42L);
    if (p != null) {
        System.out.println(p.getName());
    }
}
~~~

Hibernate hydrates the object per entity mapping, yet that object is not automatically dirty-checked. A new read can return a different Java instance. If only ID/SKU/price are needed for export, a scalar/DTO projection can be cheaper than instantiating full entities.

## 10. insert(): explicit write required

~~~java
Product product = new Product(
    "SKU-203",
    "Keyboard",
    new BigDecimal("800000.00")
);

try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        ss.insert(product);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

`insert()` uses the entity mapping to determine the table, columns, and generated identifier. It **does not** place product into a managed context for Hibernate to track subsequent changes, and **does not cascade** persist to children.

IDENTITY/SEQUENCE generators affect ID allocation and batching capabilities. Never assume a single insert operation always takes exactly one network round trip.

## 11. update(): without dirty checking, it must be called explicitly

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        Product p = ss.get(Product.class, 42L);
        if (p == null) {
            throw new IllegalArgumentException("Product not found");
        }

        p.changePrice(new BigDecimal("199000.00"));
        ss.update(p);

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

If you only call `p.changePrice()` without calling `ss.update(p)`, the database does not change automatically.

Note that `update(entity)` may emit SQL covering many mapped columns, not just the changed field. If the entity is an incompletely constructed object or holds stale state, update can overwrite valid data. For partial updates, consider an SQL UPDATE with an explicit column list.

## 12. delete(): no standard cascade REMOVE

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        Product p = ss.get(Product.class, 42L);
        if (p != null) ss.delete(p);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

If Product is referenced by child rows, DB FKs can reject the DELETE. A `cascade = REMOVE` annotation on the association does not cause StatelessSession to perform ORM cascades automatically.

If the FK has `ON DELETE CASCADE`, the database automatically deletes child rows when the parent row undergoes a physical DELETE; that is a **DB cascade**, not an entity lifecycle cascade. Java `@PreRemove` callbacks on DB-deleted children will not be invoked.

## 13. Do not confuse update() with merge()

JPA/stateful Session has `merge(detachedEntity)`:

~~~java
Product managed = entityManager.merge(detachedProduct);
~~~

Merge copies state into a managed instance inside the persistence context. StatelessSession has no equivalent managed context; `update()` is an explicit write operation per entity mapping.

Do not mechanically replace `merge()` with `stateless.update()` without checking:

- Is the entity new or existing?
- Is the identifier valid?
- Is the version stale?
- Which fields are NULL or unloaded?
- Do relationships require separate handling?
- Were callbacks/validations previously running automatically?

An object with only ID and price populated while other fields are NULL can cause data loss when updating multiple columns. SQL mutations targeting exact columns are often safer.

## 14. Flush/clear belongs to the stateful pattern

In Session:

~~~java
session.persist(product);
session.flush();
session.clear();
~~~

`flush()` synchronizes pending changes with the DB; `clear()` detaches managed entities, shrinking the first-level cache.

StatelessSession does not have an equivalent managed dirty-state queue to flush/clear in this fashion. To bound memory, process inputs in chunks and manage transactions/objects in application code.

Do not port methods from `Session` to `StatelessSession` merely because names look similar.

## 15. Cascading must be replaced by explicit operations

Suppose:

~~~java
@Entity
class PurchaseOrder {
    @Id Long id;

    @OneToMany(
        mappedBy = "order",
        cascade = CascadeType.ALL,
        orphanRemoval = true
    )
    List<OrderLine> lines = new ArrayList<>();
}

@Entity
class OrderLine {
    @Id Long id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "order_id")
    PurchaseOrder order;
}
~~~

With Stateful Session:

~~~java
session.persist(order);
// Cascade PERSIST can save children per mapping.
~~~

With StatelessSession:

~~~java
ss.insert(order);
// Does not automatically insert all OrderLines.
~~~

An explicit algorithm is required:

~~~java
ss.insert(order);

for (OrderLine line : lines) {
    line.attachTo(order);
    ss.insert(line);
}
~~~

Order, ID generation, and owning side/FKs must match the real schema. Lacking ORM cascades does not mean the database ignores referential integrity.

## 16. INSERT/DELETE order and foreign keys

Schema:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL REFERENCES purchase_order(id)
);
~~~

Typical insert order:

~~~text
INSERT purchase_order
INSERT order_line (order_id already valid)
~~~

Delete order when FKs do not cascade:

~~~text
DELETE order_line
DELETE purchase_order
~~~

Stateful Hibernate uses its action queue/cascades to coordinate with mappings. Stateless code must explicitly sequence operations. When batch-importing complex graphs, this difference can significantly raise application complexity.

## 17. orphanRemoval does not detect orphans automatically

With Stateful Session, removing a child from a managed collection marked `orphanRemoval=true` can make Hibernate DELETE the child on flush.

StatelessSession does not track collection snapshots to detect children removed from a parent. To delete an OrderLine, call `ss.delete(line)` or an appropriate SQL DELETE.

Do not assume mutating `order.getLines()` and calling `ss.update(order)` will automatically detect removed/added children. Child/association operations must be designed explicitly.

## 18. Entity callbacks and interceptors

With Stateful Session, annotations like:

~~~java
@PrePersist
void beforeInsert() {
    // Set createdAt, normalize SKU...
}

@PreUpdate
void beforeUpdate() {
    // Record metadata...
}

@PreRemove
void beforeDelete() {
    // Check invariant...
}
~~~

can run according to lifecycle. **StatelessSession bypasses the standard Hibernate event model/interceptors and JPA entity callbacks.**

Therefore, if `@PrePersist` previously populated timestamps, a stateless batch insert may miss timestamps.

Approaches:

- Validate and normalize in the service before `insert()`.
- Call domain methods explicitly.
- Use appropriate DB DEFAULT/CHECK/UNIQUE/NOT NULL constraints.
- If auditing applies to all writers, use database triggers/CDC or an outbox workflow.
- Do not place authorization/tenant checks solely inside callbacks that might be bypassed.

Database triggers can still fire on SQL from stateless operations, unlike Java ORM callbacks.

## 19. Identity aliasing and lost updates

Because there is no identity map:

~~~java
Product first = ss.get(Product.class, 10L);
Product second = ss.get(Product.class, 10L);

first.changePrice(new BigDecimal("200000"));
second.rename("New Name");

ss.update(first);
ss.update(second);
~~~

If two objects hold different versions of state, the second UPDATE can overwrite fields from the first update:

~~~text
DB:     price=100000, name=A
first:  price=200000, name=A
second: price=100000, name=New Name

update(first):  price=200000, name=A
update(second): price=100000, name=New Name
~~~

This is a **data aliasing risk**, even within a single thread. Deduplicate by ID/natural key, use version checking, avoid partial entities, and consider column-specific SQL updates.

## 20. Optimistic locking with `@Version`

An entity can declare:

~~~java
@Version
private long version;
~~~

Stateful Session integrates versioning with managed entity updates. Stateless operations on versioned entities can use optimistic locking depending on mapping/Hibernate version, yet do not assume identical semantics to dirty checking in all cases.

Integration tests should:

1. Have two transactions read the same row/version.
2. Transaction 1 updates and commits.
3. Transaction 2 updates based on the old state.
4. Verify conflict/version exception or appropriate policy.
5. Confirm DB version incremented properly.

If using native SQL:

~~~sql
UPDATE product
SET price = :newPrice,
    version = version + 1
WHERE id = :id
  AND version = :expectedVersion
~~~

A result of 0 rows should be treated as conflict/not-found. Do not substitute StatelessSession for a concurrency strategy.

## 21. Memory can still grow when stateless

Not keeping a first-level cache does not mean the whole system uses O(1) RAM.

Other causes:

- Reading the entire CSV into `List<Product>`.
- JDBC driver buffering rows while streaming.
- An unbounded queue holding messages.
- Consumers accumulating result/error lists.
- Associations/DTOs retained after processing.

An effective pipeline usually looks like:

~~~text
Line-by-line CSV reader
      |
parse + validate
      |
small batch in RAM
      |
StatelessSession explicit INSERT/UPDATE
      |
commit + checkpoint
      |
next batch
~~~

Merely swapping Session for StatelessSession in a `for` loop over a huge List will not solve input memory bloat.

## 22. Batch writing with Session + flush/clear

If cascades/callbacks are required, Session can still batch-write effectively:

~~~java
int batchSize = 50;
int processed = 0;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        for (Product p : readProductsLazily()) {
            session.persist(p);
            processed++;

            if (processed % batchSize == 0) {
                session.flush();
                session.clear();
            }
        }

        session.flush();
        session.clear();
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

`readProductsLazily()` is an illustrative input source with its own resource lifecycle.

Pros: preserves managed lifecycle, cascades, and callbacks. Cons: requires flush/clear at the right points; clear detaches the whole context, risking lost pending changes if misused and leaving references detached.

With large association graphs, batch boundaries must preserve relational consistency.

## 23. Batch writing with StatelessSession

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        for (Product p : readProductsLazily()) {
            validate(p);
            ss.insert(p);
        }
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

No need for flush/clear to manage a persistence context. However, you must handle explicitly:

- Per-row validation/defaults.
- Parent-child/FK ordering.
- Generated IDs and version mapping.
- Duplicate ID/unique key behavior.
- Transactions/rollback.
- Retries/idempotency.
- JDBC batching support in your exact Hibernate version.

**A `for` loop does not automatically prove JDBC statement batching occurs.**

## 24. Transaction batching differs from JDBC batching

**Transaction batch:** Writing 1,000 rows then committing. This is an atomicity and resource duration decision.

**JDBC batch:** Grouping multiple statement executions via the JDBC batch API to reduce network round trips.

Two independent concepts:

~~~text
Transaction: 1,000 rows
     |
     +--- JDBC batch 50 statements (if supported)
     +--- JDBC batch 50 statements
     +--- ...
~~~

StatelessSession suits processing many rows with low context overhead, yet the degree of JDBC batching **varies by Hibernate version/API**. Do not claim it automatically obeys `hibernate.jdbc.batch_size` across all 5/6/7 releases.

Before choosing:

- Identify the exact Hibernate version.
- Inspect StatelessSession batching APIs in that version.
- Measure JDBC batch executions/round trips.
- Check IDENTITY/SEQUENCE mappings.
- Compare against Session + flush/clear and direct JDBC.

## 25. Configuring batching for context-managed Session

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

Stateful Session can use these settings to group/order compatible SQL operations. Actual usage depends on ID generator, SQL shape, mapping, dialect, and driver.

**Do not automatically carry this conclusion over to StatelessSession.** Some versions have separate batching mechanisms or do not apply the same settings. Observe actual JDBC metrics/SQL.

## 26. How do IDENTITY and SEQUENCE differ?

With:

~~~java
@GeneratedValue(strategy = GenerationType.IDENTITY)
~~~

Hibernate usually must execute INSERT to obtain the database-generated ID, limiting deferred/batched inserts in several configurations.

With:

~~~java
@GeneratedValue(strategy = GenerationType.SEQUENCE)
~~~

IDs can be retrieved before INSERT; appropriate sequence pooling/allocation can reduce ID-allocation round trips and favor batching in supported environments.

However:

- Not all DBs have native sequences.
- `allocationSize` must match the schema.
- Sequence gaps can be normal.
- Stateless batching rules still vary by version.
- Benchmark with real workloads.

## 27. Per-chunk transactions to avoid giant transactions

A transaction writing millions of rows can hold locks/undo/WAL for a long time, roll back slowly, and time out easily. If the domain allows partial progress:

~~~java
void writeBatch(List<Product> batch) {
    try (StatelessSession ss = sessionFactory.openStatelessSession()) {
        Transaction tx = ss.beginTransaction();
        try {
            for (Product p : batch) {
                validate(p);
                ss.insert(p);
            }
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) tx.rollback();
            throw ex;
        }
    }
}
~~~

Outside:

~~~java
List<Product> batch = new ArrayList<>(1000);

for (Product p : incomingProducts()) {
    batch.add(p);
    if (batch.size() == 1000) {
        writeBatch(batch);
        batch.clear();
    }
}
if (!batch.isEmpty()) {
    writeBatch(batch);
}
~~~

If batch A commits and batch B fails, data is partially written. Checkpoints and idempotency are required; if all-or-nothing is mandatory, consider staging + publish/merge or a different transaction policy.

These are **batch transactions**, not automatically equivalent to JDBC statement batching.

## 28. Retries and idempotency

If a table has `sku UNIQUE`, retrying an already-committed batch can violate the constraint:

~~~sql
INSERT INTO product(sku, name, price)
VALUES ('SKU-A', 'Product A', 100000);
~~~

Options include:

- Checkpoint after commit, resuming at the right position.
- Unique natural keys and duplicate-checking logic.
- Database UPSERT, e.g., PostgreSQL `ON CONFLICT`, if DB-specific syntax is acceptable.
- Staging tables and merge.
- Import job ID/row hashes.

Do not assume `ss.insert()` means UPSERT. Some Hibernate versions add an upsert API, yet availability/dialects vary.

## 29. DB errors must roll back properly

Unsafe:

~~~java
for (Product p : batch) {
    try {
        ss.insert(p);
    } catch (Exception ex) {
        log.warn("Skipped", ex);
        // May now be inside an aborted transaction.
    }
}
~~~

With PostgreSQL, a normal SQL error can force the transaction to roll back before continuing, unless savepoints are properly managed.

Reliable design:

1. Validate before writing.
2. Roll back the failed batch.
3. Log row ID/natural key and cause.
4. Retry in smaller batches if policy permits.
5. Use savepoints only when DB/transaction manager explicitly supports them.
6. Do not continue using a Session after severe Hibernate/JDBC exceptions if the provider requires ending the unit of work.

Swallowing exceptions can lead to incomplete data and inaccurate reporting.

## 30. Second-level cache and stale state

Stateful Session can read/write L2 cache per configuration. StatelessSession typically bypasses the second-level cache.

However, when StatelessSession mutates DB rows, another stateful Session or process may retain stale data in L1/L2 caches. Never assume all caches synchronize completely automatically.

When multiple writers/readers exist:

- Check invalidation/eviction behavior for your Hibernate version.
- Inspect entity, collection, and query cache regions.
- For SQL outside the ORM, establish a dedicated invalidation policy.
- Test caches and persistence contexts across multiple sessions.
- Do not rely on stale cached entities as the sole source for concurrency decisions.

Evicting L2 does not automatically update managed objects inside another first-level context.

## 31. StatelessSession is not thread-safe

StatelessSession lacks a managed PC, yet still owns a connection, transaction, and query resources. It is not an immutable singleton to share across threads.

Avoid:

~~~java
StatelessSession shared = sessionFactory.openStatelessSession();
// Multiple threads concurrently calling shared.insert(...).
~~~

Prefer:

- Each worker owns its own session and transaction.
- Partition input by key to reduce conflicts.
- Bound concurrency to connection pool/DB capacity.
- Use bounded queues instead of accumulating infinitely.
- Have retry logic for deadlock/serialization conflicts.

**Stateless regarding entity state does not mean thread-safe.**

## 32. Associations and lazy fetching

Stateful Session manages lazy proxies/collections via context. StatelessSession lacks an equivalent managed context, so do not assume every lazy association behaves like in a regular Session.

When related data is needed:

- Use HQL/SQL projections with explicit JOINs.
- Query children separately in batches.
- Check explicit fetch support for your StatelessSession version.
- Do not retain entities and access LAZY associations after closing the session.
- Do not expect cascades to load/write graphs automatically.

DTO example:

~~~java
record ProductRow(Long id, String sku, String name) {}

List<ProductRow> rows = ss.createQuery(
    """
    select new com.example.ProductRow(p.id, p.sku, p.name)
    from Product p
    where p.price >= :minimum
    """,
    ProductRow.class
)
.setParameter("minimum", new BigDecimal("100000"))
.getResultList();
~~~

`com.example.ProductRow` is a placeholder for the real DTO class; constructor parameters must match. For large datasets, stream or paginate rather than materializing the entire List.

## 33. Soft deletes, filters, and custom SQL

When an application uses soft deletes or Hibernate custom SQL, e.g.:

~~~java
@SQLDelete(sql = "UPDATE product SET deleted = true WHERE id = ?")
@SQLRestriction("deleted = false")
@Entity
class Product {
    // Entity attributes.
}
~~~

Verify behavior in your **exact Hibernate version**. Custom SQL with `@Version` can require special placeholders or semantics. Newer Hibernate versions also introduce other soft-delete mechanisms.

Before using `ss.delete()`:

1. Inspect the actual SQL emitted.
2. Confirm whether the row is physically deleted or marked deleted.
3. Verify stateless queries apply restrictions/filters properly.
4. Check auditing and retention policies.
5. Write integration tests against a production-like DB.

Do not rely on an annotation alone to assert every release behaves identically to stateful Session.

## 34. Multi-tenancy and data security

If the system depends on:

- Hibernate `@Filter`, `@TenantId`, multi-tenancy.
- Entity listeners setting tenantId/createdBy.
- Application permissions.
- Database row-level security.

then switching to StatelessSession must be tested specifically. Logic placed inside `@PrePersist` may not run. Tenant ID and authorization must be enforced in the service and/or at the database level.

Never use a bypassable callback as the sole security barrier.

## 35. Bulk HQL/SQL may be more suitable

If increasing prices on hundreds of thousands of products under a single rule:

~~~java
int changed = entityManager.createQuery(
    """
    update Product p
    set p.price = p.price * :factor
    where p.active = true
    """
)
.setParameter("factor", new BigDecimal("1.05"))
.executeUpdate();
~~~

A bulk query can be more efficient than loading and calling `update()` on each Product. However, bulk HQL/native DML also bypasses per-row managed entity lifecycles and requires managing cache/version/context consistency.

| Need | Tool to consider |
|---|---|
| Each row computed individually in Java | StatelessSession or Session batch |
| Same update formula across many rows | Bulk HQL/SQL |
| Massive data ingestion | JDBC batch, COPY, DB bulk loader |
| Full callbacks/cascades required | Stateful Session |
| Exporting only a few columns | DTO/scalar projection |

StatelessSession still uses Hibernate entity mappings; it is not a renamed JDBC PreparedStatement.

## 36. Read-only stateful Session vs. StatelessSession

In a regular Session:

~~~java
session.setDefaultReadOnly(true);
~~~

Or:

~~~java
query.setReadOnly(true);
~~~

can reduce dirty-checking overhead in certain scenarios, yet the Session **still has a persistence context/identity map**.

| Technique | Meaning |
|---|---|
| Stateful Session | Managed entities |
| Read-only Session/query | Still stateful, yet reduces part of tracking |
| StatelessSession | No stateful-style managed PC |
| DTO projection | Does not hydrate full managed entities |
| Keyset pagination | Bounds batch/page and provides resume points |

For simple reports, DTO projection + pagination may suffice without switching to stateless.

## 37. Using StatelessSession to read many rows

~~~java
try (StatelessSession ss = sessionFactory.openStatelessSession()) {
    Transaction tx = ss.beginTransaction();
    try {
        Query<Product> query = ss.createQuery(
            "select p from Product p order by p.id",
            Product.class
        );
        query.setFetchSize(250);

        try (Stream<Product> stream = query.stream()) {
            stream.forEach(this::writeCsvRow);
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

Even without L1 dirty tracking, JDBC can still hold a ResultSet, Statement, and connection/cursor. `fetchSize` is a driver hint, not a guarantee that only 250 rows sit on the heap. The stream must be closed via try-with-resources.

When jobs are very long or need resumption, keyset pagination with short transactions is usually easier to manage than holding a cursor open for hours.

## 38. Writing parent-child in a transaction

Stateless insert of Order and children:

~~~java
ss.insert(order);

for (OrderLine line : orderLines) {
    line.attachTo(order);
    ss.insert(line);
}
~~~

If the tenth child hits a constraint error, roll back the whole transaction if Order needs atomicity.

For updating/deleting graphs, every child operation or appropriate SQL/FK action must be explicit. Do not split a dependent aggregate across multiple transactions if intermediate states are invalid.

## 39. Comprehensive import pipeline

~~~mermaid
flowchart TD
    A["Read line by line"] --> B["Parse + validate"]
    B --> C["Normalize SKU/price/tenant"]
    C --> D["Bounded batch in RAM"]
    D --> E["StatelessSession + transaction"]
    E --> F["Explicit insert/update"]
    F --> G{"Success?"}
    G -- "Yes" --> H["Commit"]
    H --> I["Checkpoint"]
    I --> J["Next batch"]
    G -- "No" --> K["Rollback"]
    K --> L["Log/retry/reject per policy"]
~~~

The pipeline must answer:

- How are duplicate IDs/SKUs handled?
- Will retrying after commit but before checkpoint double-insert?
- Does the import need all-or-nothing atomicity?
- Where were callbacks/audits/tenant constraints moved?
- Can other users modify rows concurrently?

StatelessSession does not automatically provide exactly-once processing or idempotency.

## 40. Integration tests distinguishing dirty checking

~~~java
@Test
void statelessNeedsExplicitUpdate() {
    Long id = insertFixtureProduct("SKU-TEST-1");

    try (StatelessSession ss = sessionFactory.openStatelessSession()) {
        Transaction tx = ss.beginTransaction();
        Product p = ss.get(Product.class, id);
        p.rename("Changed only in Java");
        tx.commit();
    }

    try (StatelessSession verify = sessionFactory.openStatelessSession()) {
        Product actual = verify.get(Product.class, id);
        assertNotEquals("Changed only in Java", actual.getName());
    }
}
~~~

Contrasted with `update()`:

~~~java
@Test
void explicitUpdatePersists() {
    Long id = insertFixtureProduct("SKU-TEST-2");

    try (StatelessSession ss = sessionFactory.openStatelessSession()) {
        Transaction tx = ss.beginTransaction();
        Product p = ss.get(Product.class, id);
        p.rename("Persisted Name");
        ss.update(p);
        tx.commit();
    }

    try (StatelessSession verify = sessionFactory.openStatelessSession()) {
        Product actual = verify.get(Product.class, id);
        assertEquals("Persisted Name", actual.getName());
    }
}
~~~

`insertFixtureProduct()` and `sessionFactory` belong to the project's test fixture. Also test version conflicts, FKs, callbacks, and caches if relevant.

## 41. Testing cascades and callbacks via the right mechanism

A trap test: if an FK has `ON DELETE CASCADE`, deleting a parent via StatelessSession may delete children **because of the database**, not ORM cascades.

So:

- Test FKs without ON DELETE CASCADE to observe stateless parent deletes being blocked by the DB.
- Test stateful Session with cascade REMOVE to observe the ORM lifecycle.
- Distinguish DB triggers from JPA callbacks.
- Test `orphanRemoval` on a managed stateful graph.
- Confirm stateless parent insert does not automatically insert children.
- Verify actual SQL and row counts rather than relying solely on Java state.

## 42. Sensible benchmarking

| Variant | What to measure |
|---|---|
| Naive stateful | Peak heap, flush time |
| Stateful + flush/clear | Managed entity count, throughput |
| Stateful + JDBC batching | Batch executions, round trips |
| StatelessSession | Heap, SQL count, batching behavior |
| JDBC batch/DB loader | Throughput with minimal ORM lifecycle |
| Bulk HQL/SQL | Speed when sharing one update rule |

Measure rows/s, DB CPU/IO/WAL, network RTT, GC, transaction duration, connection pool waits, rollback/retry, and audit behavior.

Do not consider a benchmark fair if one variant skips validations/callbacks that another variant executes completely.

## 43. Common errors

| Symptom | Cause | Fix |
|---|---|---|
| Mutated field yet DB unchanged | No dirty checking | Explicit `update()` |
| Parent exists, children missing | No cascade persist | Insert children with proper FK |
| Parent delete fails FK | No cascade remove | Handle child/DB referential actions |
| Callbacks do not run | Stateless bypasses lifecycle | Service validation/DB defaults |
| Two objects with same ID overwrite each other | No identity map | Deduplicate, optimistic locking |
| Update loses other fields | Stale/partial entity | Versioning/column-specific SQL update |
| RAM grows despite stateless | Input List/driver buffer | Stream inputs, bounded batches |
| JDBC batching doesn't run | Version/config/generator | Verify Hibernate version, metrics |
| Import partially fails | No checkpoint/idempotency | Staging, retry strategy |
| Cache stays stale | L2/other contexts | Cache invalidation policy |
| Tenant/soft delete wrong | Mapping/callback assumptions | Integration tests per DB/version |
| Concurrency failures | Sharing StatelessSession across threads | Dedicated session per worker |
| Transaction aborted | Continuing after SQL exception | Roll back before retrying |

## 44. Choosing an API by scenario

| Scenario | Usually suitable option |
|---|---|
| Aggregate CRUD with many children/listeners | Stateful Session/JPA |
| Importing millions of independent rows | StatelessSession or JDBC batch |
| Import needing complex cascade graphs | Stateful + flush/clear or explicit stateless graph algorithm |
| Updating many rows with the same rule | Bulk HQL/SQL |
| Exporting a few fields | DTO/scalar projection + stream/pagination |
| Long job needing retry/resume | Keyset pagination + batched transactions |
| Domain relying on entity listeners | Stateful or refactor first |
| Need portability across JPA providers | JPA EntityManager |
| Maximum DB ingestion throughput | DB bulk loader/COPY/staging |
| Concurrent updates matter | Explicit version/lock strategy |

## 45. Pre-deployment checklist

**Domain and semantics**

- [ ] Accepted dropping dirty checking and managed identity map?
- [ ] Cascades/orphan removal replaced with explicit operations?
- [ ] Callbacks/audits/timestamps/tenantId have alternative mechanisms?
- [ ] No stale/partial entity updates risking lost fields?
- [ ] Versioning/locking tested?

**Schema and mapping**

- [ ] ID generator and DB sequence/identity appropriate?
- [ ] Operation order satisfies FKs?
- [ ] Soft deletes/custom SQL/filters/tenancy verified?
- [ ] Unique constraints and deduplication in place?
- [ ] Required field constraints enforced at DB?

**Operations**

- [ ] Input does not materialize entire file?
- [ ] Transaction batch size/rollback policy clear?
- [ ] JDBC batching behavior verified on exact Hibernate version?
- [ ] Checkpoints/idempotency for partial commits?
- [ ] Session never shared across threads?
- [ ] Heap/SQL/DB load measured?

**Testing**

- [ ] Stateful vs stateless dirty checking?
- [ ] Cascade/callback behavior?
- [ ] Version/FK/duplicate/rollback?
- [ ] Cache/tenant/soft-delete?
- [ ] Production-like database/dialect?

## 46. Frequently asked questions

**1. Is StatelessSession always faster than Session?** No. It reduces context overhead, yet SQL, JDBC batching, drivers, constraints, and transaction policy still determine throughput.

**2. Does StatelessSession have a first-level cache?** No identity map/persistence context like Session-managed entities.

**3. Should `flush()` be called after every 50 inserts?** Do not use the stateful flush/clear pattern; manage transaction batches and version-appropriate batching APIs.

**4. Does `CascadeType.ALL` automatically save children?** Not via standard lifecycle cascades. Child operations must be explicit.

**5. Can `@Version` be used?** Yes, potentially, though optimistic locking semantics must be tested for the exact mapping/version; native/bulk DML differs.

**6. Is it thread-safe?** Never treat it as thread-safe; one session/transaction per worker.

**7. If read-only, is stateless required?** Not necessarily; read-only Session, DTO projections, and pagination may suffice.

**8. What about the L2 cache?** Stateless traditionally bypasses it, yet other cache readers can become stale when the DB changes; an invalidation strategy is needed.

**9. Does it work inside Spring `@Transactional`?** Verify that the stateless session actually joins the right transaction; do not assume `openStatelessSession()` joins an existing EntityManager transaction automatically.

**10. When should you not switch to StatelessSession?** When heavily dependent on dirty checking, callbacks, cascades, identity map, or complex association graphs not yet explicitly handled.

## 47. Final mental model

~~~mermaid
flowchart TD
    A["Need batch writes"] --> B{"Need cascades, callbacks, dirty checking?"}
    B -- "Yes" --> C["Stateful Session"]
    C --> D["flush + clear / JDBC batching"]
    B -- "No" --> E{"Same SQL rule for all rows?"}
    E -- "Yes" --> F["Bulk HQL/SQL/DB loader"]
    E -- "No" --> G["StatelessSession"]
    G --> H["Explicit CRUD + FK order + validation"]
    H --> I["Batched transactions"]
    I --> J["Version/cache/idempotency"]
    J --> K["Benchmark real DB"]
    D --> K
    F --> K
~~~

**Context-managed Session** handles the entity lifecycle: identity map, dirty checking, cascades, events, and flushing. **StatelessSession** uses entity mappings **without keeping a first-level persistence context to track changes**; writes are explicit and coordination responsibilities shift to the application.

In batch writes, choose tools according to domain complexity, transaction boundaries, FK constraints, callbacks, caches, and optimistic locking. Measure performance on your **exact Hibernate version and JDBC driver**; do not treat StatelessSession as a switch that automatically enables JDBC batching or preserves all stateful Session semantics.
