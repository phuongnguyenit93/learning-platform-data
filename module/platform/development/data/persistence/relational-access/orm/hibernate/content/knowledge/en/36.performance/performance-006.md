# Controlling Persistence Context Size in Long-Running Tasks

An import job for one million products might need only a few hundred MB if processed in small batches. However, if a single Hibernate `Session` is used to `persist()` all entities before committing, memory can grow continuously even though every SQL statement runs quickly. The cause is usually not just the input list: **the Persistence Context retains managed entities, data needed for dirty checking, collection state, and related references throughout the Session's lifetime**.

The standard solution with a Stateful Session is to **flush in batches and then clear the Persistence Context**, while controlling the input source and transaction boundaries. However, `flush()` and `clear()` solve two different problems; JDBC batching alone does not bound the number of managed entities; and committing in chunks is an atomicity decision, not just a performance one.

Foundational example:

~~~java
int batchSize = 50;
int processed = 0;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        for (Product product : readProductsLazily()) {
            session.persist(product);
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
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

This example illustrates a single transaction for the entire job, while releasing the Persistence Context in batches. If the dataset is very large, transaction duration and lock lifetime can still be long; later sections distinguish **flush/clear batches** from **transaction chunks**.

> **Scope:** Java 17+, Hibernate ORM 6.x, Jakarta Persistence, JDBC, and Spring/Spring Batch form the illustrative context. Certain APIs and behaviors depend on Hibernate/Spring Batch versions, ID generators, JDBC drivers, and DBMSs. `Session` is Hibernate's stateful API; `EntityManager` provides equivalent operations such as `flush()` and `clear()`.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Explain why the Persistence Context grows in memory during batch jobs.
2. Distinguish managed entities, first-level cache, snapshots, collection state, and JDBC statement batching.
3. Use `flush()` and `clear()` in the right order to bound tracked entities.
4. Choose batch sizes and measure effects on heap, GC, SQL throughput, and the database.
5. Distinguish ORM batch size, JDBC batch size, and transaction chunk size.
6. Design short transaction boundaries with appropriate retry/checkpoint handling.
7. Choose streaming, keyset pagination, scroll/cursor, or Spring Batch for large data sources.
8. Identify issues caused by cascades, associations, detached entities, optimistic locking, and generated IDs.
9. Know when to consider `StatelessSession`, bulk DML, or direct JDBC.
10. Test and operate long-running tasks without retaining an ever-growing Persistence Context.

## 2. What Is the Persistence Context?

In Hibernate, the Persistence Context is the area that manages entity instances attached to a `Session`. In JPA, it is the entity management environment of an `EntityManager`.

It serves several functions:

- **Identity map:** An entity key within the same context typically has a single managed instance representing it.
- **First-level cache:** Subsequent loads of the same identity can return the already-managed object without re-SELECTing.
- **Dirty checking:** Tracks state to detect which attributes changed.
- **Loaded-state snapshots:** Stores reference state for comparison during flush, depending on entity/mapping/provider.
- **Collection tracking:** Tracks managed collections and their modifications.
- **Action queue:** Accumulates pending INSERT/UPDATE/DELETE/collection actions to execute on flush.
- **Association management:** Tracks entity relationships, proxies, and managed/detached states.

This foundation enables Hibernate to provide unit-of-work semantics. However, a Persistence Context holding hundreds of thousands of entities carries substantial overhead.

## 3. Why Does Memory Grow?

Suppose a job reads a million-row CSV and calls `persist()`:

~~~java
@Transactional
public void importAll(List<Product> products) {
    for (Product product : products) {
        entityManager.persist(product);
    }
}
~~~

Memory may simultaneously hold:

1. The input `List<Product>` and all strings/objects from the parser.
2. One million managed entities inside the Persistence Context.
3. Loaded-state/snapshot data for dirty checking where applicable.
4. Entity entries, keys, and association references.
5. Collection wrappers/snapshots if entities have collections.
6. Pending actions and metadata for flushing.
7. JDBC statements/buffers and query results.
8. Other application objects still holding references to entities.

Even after Hibernate has sent some SQL during flushes, **managed entities can remain inside the Persistence Context**. Flushing does not remove them from memory.

## 4. Persistence Context Grows with Managed Entity Count

Conceptual model:

~~~text
Session / EntityManager
    |
    +-- Entity key A -> Product A + tracking state
    +-- Entity key B -> Product B + tracking state
    +-- Entity key C -> Product C + tracking state
    +-- ...
    +-- Entity key N -> Product N + tracking state
    |
    +-- Collection entries / snapshots
    +-- Pending actions / metadata
~~~

If a job calls `persist()` continuously without detaching/clearing, the number of managed entities generally grows with the total number of processed records.

One million entities are not just one million plain Java objects. Entity mappings, strings, `BigDecimal`s, relationships, snapshots, and collection state can make the footprint considerably larger.

No single RAM multiplier fits every case: it depends on entity size, field counts, collections, JVM, Hibernate version, and loaded graphs.

## 5. First-Level Cache Differs from Second-Level Cache

| Component | Scope | Role |
|---|---|---|
| Persistence Context / L1 | Single Session/EntityManager | Managed state, identity map, dirty checking |
| Second-level cache / L2 | Shared across Sessions per configuration | Caches entity/collection data |
| Query cache | Per SessionFactory/provider configuration | Caches query results/identifiers |
| JDBC driver buffers | Statement/ResultSet/connection | Transfers and receives SQL data |
| Application heap | Entire process | Lists, DTOs, queues, references |

`clear()` removes managed state from **the current Persistence Context**. It does not clear L2 cache, free objects still retained by the application, or immediately reclaim all heap memory.

Similarly, disabling L2 cache does not solve a single Session retaining one million managed entities.

## 6. What Does `flush()` Do?

`flush()` instructs Hibernate to synchronize pending changes in the Persistence Context with the database:

~~~java
entityManager.persist(product);
entityManager.flush();
~~~

Hibernate may:

- Emit INSERTs for new entities.
- Emit UPDATEs for dirty managed entities.
- Emit DELETEs for removed entities.
- Emit collection table/association SQL.
- Trigger database constraints evaluated at execution time.
- Order/execute actions per mapping and action queue rules.

Once flush succeeds, the SQL has been executed within **the current transaction**. Yet the transaction can still roll back.

~~~text
persist / change entity
        |
        v
pending ORM actions
        |
      flush()
        |
        v
SQL executed inside current transaction
        |
        +---- commit -> changes durable
        |
        +---- rollback -> changes undone
~~~

**Flush is neither commit nor clear.**

## 7. What Does `clear()` Do?

~~~java
entityManager.clear();
~~~

`clear()` detaches all currently managed entities from the current Persistence Context. Afterward:

- Entity references held by code remain Java objects.
- They are no longer automatically dirty-checked.
- Field changes on detached objects are not automatically flushed.
- Subsequent loads may create new managed instances.
- Old association references do not automatically become managed again.

In Hibernate `Session`, `session.clear()` has the same meaning.

**Clear does not delete data in the database.** It only removes managed state from the current context.

## 8. Why Flush Before Clear?

This is a critical rule:

~~~java
session.persist(product);

// Wrong if you want to ensure pending inserts are sent before detaching:
session.clear();
~~~

When clearing, pending state in the Persistence Context is detached/discarded; unflushed changes may not be synchronized as expected.

The standard safe pattern is:

~~~java
session.flush();
session.clear();
~~~

Order:

1. Complete changes in the batch.
2. Call `flush()` so Hibernate sends SQL.
3. If flush succeeds, call `clear()` to detach managed entities.
4. Proceed to the next batch.

If `flush()` throws an exception, do not continue calling `clear()` and reusing the same Session as if the batch succeeded. The transaction must roll back per policy; after a severe Hibernate/JDBC exception, you should typically close/discard the Session and start a fresh unit of work.

## 9. Complete Example with Batch Flush/Clear

~~~java
int batchSize = 50;
int count = 0;

try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try {
        for (Product product : productSource()) {
            session.persist(product);
            count++;

            if (count % batchSize == 0) {
                session.flush();
                session.clear();
            }
        }

        session.flush();
        session.clear();

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

With batch size 50, the number of managed entities right before each clear is generally bounded close to one batch, provided each iteration creates a single new entity and retains no additional entity graphs.

That **does not bound** RAM of `productSource()` if the source returns a `List` containing the entire dataset. Streaming or pagination on the input side is also necessary.

## 10. Flush/Clear by Record Count, Not by Time

A predictable pattern:

~~~java
int batchSize = 100;
int processed = 0;

for (Product product : source) {
    session.persist(product);

    if (++processed % batchSize == 0) {
        session.flush();
        session.clear();
    }
}
~~~

Record-count batch boundaries help:

- Bound managed entity counts.
- Reduce memory fluctuations over processing duration.
- Simplify progress/checkpoint logging.
- Make benchmarking batch sizes straightforward.

If each record creates a graph with a parent and many children, actual entity counts can exceed `batchSize`. Measure by **entity count/graph size**, not just input line count.

## 11. The Final Flush Is Essential

If total records are not divisible by batch size, a smaller remainder batch exists at the end:

~~~java
for (Product product : source) {
    session.persist(product);

    if (++count % batchSize == 0) {
        session.flush();
        session.clear();
    }
}

// Flush remainder.
session.flush();
session.clear();
tx.commit();
~~~

Even without an explicit remainder flush, normal transaction commit may trigger a flush depending on config/provider, yet writing an explicit final flush makes the final synchronization point clear and observable. Never call `clear` before final pending changes have been flushed.

## 12. Batch Flush/Clear Does Not Split Transactions

Example:

~~~java
Transaction tx = session.beginTransaction();

for (...) {
    // persist
    session.flush();
    session.clear();
}

tx.commit();
~~~

This is still **one transaction**. Multiple flush/clear cycles do not commit individual batches.

Advantages:

- All-or-nothing for the entire job in one transaction, if DB/transaction support allows.
- Smaller Persistence Context.

Drawbacks:

- The transaction can run very long.
- Locks/undo/WAL/MVCC resources can stay active for a long time.
- The connection can be held for a long time.
- Rolling back one million records can be very expensive.
- Timeout/deadlock risk rises with workload.
- Restarting from the middle of the job is harder.

Therefore, decide separately: **only bound Persistence Context size** or **also split the transaction into chunks**.

## 13. Distinguish Three Kinds of Batch Size

| Type | What It Controls | Example |
|---|---|---|
| ORM flush/clear batch | Number of managed entities between clears | Flush + clear every 50 entities |
| JDBC statement batch | Number of statements grouped in a JDBC batch | `hibernate.jdbc.batch_size=50` |
| Transaction chunk | Number of records committed per transaction | Commit every 1,000 records |

They may share the same numeric value yet have completely different meanings.

Example:

~~~text
Transaction chunk: 1,000 records
    |
    +-- Persistence Context batch: 100
    |      flush + clear
    |      flush + clear
    |      ...
    |
    +-- JDBC batch: 50 statements (if mapping/driver supports)
           executeBatch multiple times
    |
    +-- COMMIT chunk
~~~

One transaction chunk can contain multiple flush/clear batches; each flush can issue one or more JDBC batches.

## 14. Configuring JDBC Batching

Common Hibernate settings:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

Meaning:

- `hibernate.jdbc.batch_size`: caps how many prepared-statement executions are grouped per batch under eligible conditions.
- `hibernate.order_inserts`: orders insert actions to improve grouping of compatible statements.
- `hibernate.order_updates`: orders update actions, which can assist batching and reduce certain deadlocks in suitable workloads.

This configuration **does not call `clear()` for you** and does not limit managed entity count in the Persistence Context.

Actual batching depends on:

- Entity ID generator.
- SQL statement shape.
- Mapping/table grouping.
- Dialect.
- JDBC driver/database support.
- Hibernate version.
- Operations requiring generated keys or special statements.

Do not assume JDBC batching works just because the property is set; measure batch executions and actual SQL.

## 15. IDENTITY Can Restrict Insert Batching

With:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.IDENTITY)
private Long id;
~~~

Hibernate usually must execute the `INSERT` to obtain the generated identity value. This can prevent or restrict JDBC insert batching for entities using `IDENTITY` across many configurations.

With sequences:

~~~java
@Id
@GeneratedValue(strategy = GenerationType.SEQUENCE)
private Long id;
~~~

IDs can be retrieved prior to `INSERT`, creating favorable conditions for batching. However, sequence allocation and batching behavior still depend on database/provider/version.

Do not change an ID strategy just to enable batching if doing so breaks schema/semantics. Benchmark with the appropriate generator and inspect generated SQL.

## 16. What Batch Size Is Reasonable?

There is no single right value for every system.

Starting points to test:

| Workload | Initial Test Range |
|---|---:|
| Small entities, few associations | 25–100 |
| Large entities, many fields | 10–50 |
| Complex parent-child graphs | 10–50 aggregate roots; measure total entities |
| JDBC batch size | 25–50 statements |
| Transaction chunk | 500–2,000 records, depending on DB/job |

These are **testing ranges**, not fixed recommendations.

Batch too small:

- High flush overhead.
- Underutilizes JDBC batching.
- Frequent clear/flush cycles.

Batch too large:

- Large Persistence Context.
- Slow flush/dirty checking.
- Increased heap/GC pressure.
- Overloaded JDBC batches or DB transactions.

Measure throughput, heap, GC, DB locks, transaction duration, and error/retry rates to choose.

## 17. Persistence Context Size Differs from Heap Size

After `clear()`, entities are no longer managed, yet objects may still be retained by:

~~~java
List<Product> processed = new ArrayList<>();

for (Product p : source) {
    session.persist(p);
    processed.add(p); // Application retains reference.
}
~~~

Here the Persistence Context is small, yet `processed` still retains all `Product` objects.

You must control **both**:

- ORM-managed state.
- Application-owned references.
- Input parser buffers.
- Output/error collections.
- Queue backlogs.
- JDBC ResultSet/driver buffers.

Do not conclude a memory leak is fixed solely from calling `clear`.

## 18. Use Streaming Input Instead of Giant Lists

Poor for large datasets:

~~~java
List<Product> products = parseEntireFile(csvFile);

for (Product p : products) {
    session.persist(p);
}
~~~

Better to read sequentially:

~~~java
try (BufferedReader reader =
         Files.newBufferedReader(path, StandardCharsets.UTF_8)) {

    String line;
    int count = 0;

    while ((line = reader.readLine()) != null) {
        Product product = parseProduct(line);
        session.persist(product);

        if (++count % batchSize == 0) {
            session.flush();
            session.clear();
        }
    }

    session.flush();
    session.clear();
}
~~~

The example omits headers, CSV quoting, and error handling to focus on memory. In production, use a proper CSV parser; do not naive-`split(",")` if fields can contain commas/quotes/newlines.

## 19. Reading from the Database via Pagination

When the source is a large table, pagination bounds the data read per iteration.

Offset pagination:

~~~java
List<Product> page = entityManager.createQuery(
    "select p from Product p order by p.id",
    Product.class
)
.setFirstResult(offset)
.setMaxResults(pageSize)
.getResultList();
~~~

Large offsets can be expensive for the DB since it must skip many rows. Concurrent inserts/deletes can also shift page boundaries and cause duplicate/missing rows depending on sort/order.

For long-running jobs, keyset pagination is usually worth considering.

## 20. Keyset Pagination

If there is a stable increasing ID:

~~~java
List<Product> page = entityManager.createQuery(
    """
    select p from Product p
    where p.id > :lastId
    order by p.id
    """,
    Product.class
)
.setParameter("lastId", lastSeenId)
.setMaxResults(pageSize)
.getResultList();
~~~

After processing a page, update `lastSeenId` to the last processed ID. Each page is a bounded dataset.

Advantages:

- Avoids scanning/skipping large offsets.
- Easy to resume from checkpoints.
- Reduces risk of position shifts from inserts ahead of the offset.
- Combines cleanly with per-page/chunk transactions.

Requirements:

- Sort key must be stable with deterministic ordering.
- If the key is non-unique, add a tie-breaker (e.g., `(created_at, id)`).
- Define a snapshot/cutoff when new rows are inserted while the job runs.
- Do not use a cursor key that mutates during processing.

## 21. Keyset Pagination Over Two Columns

When ordering by `created_at, id`:

~~~java
List<Product> page = entityManager.createQuery(
    """
    select p from Product p
    where p.createdAt > :lastCreatedAt
       or (p.createdAt = :lastCreatedAt and p.id > :lastId)
    order by p.createdAt, p.id
    """,
    Product.class
)
.setParameter("lastCreatedAt", lastCreatedAt)
.setParameter("lastId", lastId)
.setMaxResults(pageSize)
.getResultList();
~~~

Composite cursors need a matching index:

~~~sql
CREATE INDEX ix_product_created_id
ON product(created_at, id);
~~~

If `NULL`s, timezone precision, or timestamp rounding are involved, cursor comparisons must be explicitly designed. Unique IDs are usually simpler to operate when business ordering is not mandatory.

## 22. Each Page Needs a Short Persistence Context

Pattern:

~~~java
Long lastId = 0L;

while (true) {
    List<Long> ids = readNextIds(lastId, 500);

    if (ids.isEmpty()) {
        break;
    }

    processChunk(ids);

    lastId = ids.get(ids.size() - 1);
}
~~~

`readNextIds()` and `processChunk()` should have appropriate transaction boundaries, such as a read transaction per page and a write transaction per chunk. If both participate in a single long outer transaction, transaction-lifetime benefits are lost.

When only IDs are needed for work discovery, scalar ID projections avoid hydrating full entities in the discovery step.

## 23. Use Scalar/DTO Projections If Managed Entities Are Unneeded

No need to load the full entity just to export three columns:

~~~java
public record ProductRow(
    Long id,
    String sku,
    String name
) {}
~~~

~~~java
List<ProductRow> rows = entityManager.createQuery(
    """
    select new com.example.ProductRow(
        p.id, p.sku, p.name
    )
    from Product p
    where p.id > :lastId
    order by p.id
    """,
    ProductRow.class
)
.setParameter("lastId", lastId)
.setMaxResults(500)
.getResultList();
~~~

DTO projections:

- Do not create full managed entities per row like entity queries.
- Need no dirty checking for read-only data.
- Select only required columns.
- Can still materialize large lists if pages are unbounded.
- Do not replace validation/domain methods when business mutation is needed.

This is often a more effective optimization than loading an entity graph and reading just a few properties.

## 24. Scroll/Stream Queries and Resource Lifetimes

Hibernate can provide scrollable results to iterate large row counts without materializing a full `List`.

Illustrative Hibernate-specific example:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();

    try (ScrollableResults<Product> results =
             session.createSelectionQuery(
                 "from Product p order by p.id",
                 Product.class
             )
             .setFetchSize(200)
             .scroll(ScrollMode.FORWARD_ONLY)) {

        int count = 0;

        while (results.next()) {
            Product p = results.get();

            // Process p.

            if (++count % 100 == 0) {
                session.flush();
                session.clear();
            }
        }

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
}
~~~

Generic signatures/try-with-resources and result types may differ across minor versions; verify against your project's Hibernate 6.x Javadocs. Calling `clear()` while a cursor is open also needs testing with your driver, fetch strategy, and associations; chunked keyset pagination often has a cleaner lifecycle.

**Fetch size is a JDBC driver hint**, not a guarantee that only N rows exist in heap. Cursors typically hold a connection and transaction for the duration of reading; do not hold them open for hours when shorter page/chunk cycles are an option.

## 25. Do Not Use `getResultList()` for an Entire Table

~~~java
List<Product> all =
    entityManager.createQuery(
        "from Product",
        Product.class
    ).getResultList();
~~~

Even if the Persistence Context is cleared every 100 records inside the loop, every `Product` is already sitting in `all` from the start. You have already materialized the entire dataset.

Solutions:

- `setMaxResults()` by page.
- Keyset pagination.
- Scroll/stream with an appropriate driver.
- DTO/scalar projections.
- Spring Batch `ItemReader`.
- DB export/bulk tooling when appropriate for the workload.

Bounding ORM context and bounding input result memory are two distinct goals.

## 26. `@Transactional(readOnly=true)` Does Not Replace `clear()`

Read-only transactions can reduce dirty-checking overhead depending on Hibernate/Spring integration, yet:

- The Session still has a Persistence Context.
- Entities can still be retained as managed.
- Collections/proxies still occupy memory.
- Application Lists still retain references.
- Read-only does not detach entities.
- It does not bound returned row counts.

When reading millions of rows, combine projections, pagination/streaming, and explicit context lifecycle management.

## 27. Hibernate `StatelessSession` Is Another Option

`StatelessSession` has no Persistence Context/first-level managed identity map like a stateful `Session`.

~~~java
try (StatelessSession session =
         sessionFactory.openStatelessSession()) {

    Transaction tx = session.beginTransaction();

    try {
        for (Product product : productSource()) {
            session.insert(product);
        }
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
~~~

Advantages:

- Does not accumulate managed entities in an L1 context.
- No automatic dirty checking.
- Explicit CRUD.
- Useful for bulk operations on independent rows.

Trade-offs:

- No standard cascade lifecycle.
- No orphan removal tracking like `Session`.
- No managed identity map.
- No dirty checking; modifying an object requires calling `update()` explicitly.
- Standard entity callbacks/events may be bypassed per `StatelessSession` semantics.
- Associations and lazy loading do not behave like stateful `Session`.
- Versioning, batching, and API behavior must be verified for the exact Hibernate release.

`StatelessSession` reduces ORM context overhead, yet **does not automatically solve** giant input Lists, JDBC buffering, overly long transactions, or idempotency.

## 28. Bulk HQL/JPQL DML When Many Rows Share the Same Rule

To mark all expired products inactive:

~~~java
int updated = entityManager.createQuery(
    """
    update Product p
    set p.active = false
    where p.expiryDate < :cutoff
    """
)
.setParameter("cutoff", cutoff)
.executeUpdate();
~~~

A bulk update can replace thousands of entity loads/updates with a single SQL statement.

However, bulk DML:

- Bypasses per-entity dirty checking/callback lifecycles.
- Leaves an open Persistence Context potentially stale.
- Does not trigger cascades/orphan removal per entity.
- Does not automatically handle `@Version` like entity-by-entity updates unless the query writes explicit version logic.
- Requires checking L2/query cache behavior per provider.
- DB-specific SQL may behave differently from HQL.

After bulk DML, consider `flush()` beforehand and `clear()` afterward to synchronize context, provided you understand pending changes and that managed entities will become detached.

## 29. Direct JDBC for Very Large Ingestion

For simple imports where throughput matters and ORM entity lifecycle is unnecessary, JDBC batching can fit:

~~~java
String sql = """
    INSERT INTO product(sku, name, price)
    VALUES (?, ?, ?)
    """;

try (Connection connection = dataSource.getConnection()) {
    connection.setAutoCommit(false);

    try (PreparedStatement ps = connection.prepareStatement(sql)) {
        int count = 0;

        for (ProductRow row : source) {
            ps.setString(1, row.sku());
            ps.setString(2, row.name());
            ps.setBigDecimal(3, row.price());
            ps.addBatch();

            if (++count % 500 == 0) {
                ps.executeBatch();
            }
        }

        ps.executeBatch();
        connection.commit();
    } catch (SQLException ex) {
        connection.rollback();
        throw ex;
    }
}
~~~

This example omits connection pooling/exception translation and leftover batch policy. Direct JDBC gives control over SQL and batching, yet the application becomes responsible for:

- Mapping values.
- FK ordering.
- Defaults/validation.
- Versioning/concurrency.
- Auditing/domain events.
- Transaction management.
- Cache invalidation if the same database is read by the ORM.

Do not switch to JDBC based on a small benchmark if business semantics depend on the ORM lifecycle.

## 30. Cascades and Entity Graphs Inflate Batch Size

Suppose each Order has 20 OrderLines:

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.PERSIST
)
private List<OrderLine> lines;
~~~

Persisting 100 Orders manages 2,000 additional OrderLines. A batch size of 100 **aggregate roots** does not mean only 100 managed entities.

When estimating memory, account for:

- Root entities.
- Cascaded child entities.
- Collection wrappers/snapshots.
- Associated reference entities.
- Embeddables/element collections.
- Application DTOs/commands.

If each aggregate is very large, batch by total entities or by a bounded aggregate count; measure actual peak heap.

## 31. Insert Ordering and Foreign Keys

Example:

~~~sql
CREATE TABLE purchase_order (
    id BIGINT PRIMARY KEY
);

CREATE TABLE order_line (
    id BIGINT PRIMARY KEY,
    order_id BIGINT NOT NULL
        REFERENCES purchase_order(id)
);
~~~

When inserting a graph, the parent usually must have an ID before child rows can reference the FK. Hibernate's action queue and cascades coordinate stateful inserts; `StatelessSession`/JDBC requires more explicit ordering in code.

~~~text
INSERT purchase_order
    |
    v
parent ID available
    |
    v
INSERT order_line rows
~~~

Do not place a batch boundary between parent and child if the child cannot be validly inserted yet. When chunking, ensure cross-chunk references resolve cleanly and do not depend on a managed object that has already been cleared.

## 32. Clear Detaches References; Do Not Use Old Objects as Managed

~~~java
Product p = session.get(Product.class, id);

session.flush();
session.clear();

p.rename("New name");

// p is now detached; field changes do not auto-UPDATE.
~~~

If you need to keep modifying it:

~~~java
Product managed = session.merge(p);
managed.rename("New name");
~~~

`merge()` returns **another managed instance or the corresponding managed instance**; the object passed in does not necessarily become managed. Continue operating on the returned object.

In batch processing, it is usually cleaner to reload needed entities by ID in the new chunk rather than holding full detached graphs across iterations.

## 33. Clear Detaches Shared Reference Entities Too

Suppose a `Category` is shared across many Products:

~~~java
Product p = new Product(...);
p.setCategory(category);
session.persist(p);

session.flush();
session.clear();
~~~

After `clear`, the `category` reference held by the application is also detached if it was managed by that Session. When creating Products in the next chunk, do not assume Hibernate still tracks the old `Category`.

Options:

- Store `categoryId` and load the reference in the new chunk.
- Use `session.getReference(Category.class, id)` after clearing.
- Give entities/references clear lifecycles.
- Use DTO/command data instead of keeping managed graphs.
- Do not merge an entire large graph just to link an FK.

Be cautious with `MERGE`/`PERSIST` cascades: merging an old graph can overwrite state unintentionally.

## 34. Cascade and Orphan Removal Across Chunk Boundaries

If an Order and its OrderLines are handled as one aggregate:

- Do not clear while the graph still has pending operations.
- Flush the entire graph at an appropriate boundary.
- Only clear after SQL succeeds.
- When a subsequent chunk needs to modify that aggregate, reload the aggregate/children.
- Do not expect orphan removal to be detected once a collection is detached.
- Do not pass lazy proxies across threads or outside the Session.

An aggregate with interdependent rows should usually be processed within a single unit of work/transaction, unless the domain allows intermediate states.

## 35. Optimistic Locking When Chunking

Entity:

~~~java
@Version
private long version;
~~~

When transaction chunk A loads row version 5 and updates it, transaction chunk B may also have loaded version 5. If A commits first, B can hit an optimistic lock conflict.

In long-running jobs:

- Do not hold stale entities across multiple chunks.
- Reload state inside a fresh transaction.
- Define a retry policy for `OptimisticLockException`.
- Partition data to reduce concurrent writes on the same aggregate.
- Do not blindly retry non-idempotent commands.
- Check row counts/versions in bulk SQL if managing manually.

A small Persistence Context does not resolve concurrency conflicts on its own.

## 36. Transaction Chunking: Partial Commits

A single transaction for millions of rows can be too long. You can commit every 1,000 records:

~~~text
Chunk 1: BEGIN -> process 1,000 -> COMMIT
Chunk 2: BEGIN -> process 1,000 -> COMMIT
Chunk 3: BEGIN -> process 1,000 -> COMMIT
...
~~~

Benefits:

- Reduces transaction lifetime.
- Releases locks/resources after each commit.
- Narrower retry scope.
- Checkpoints progress after commit.
- Limits rollback work.

Trade-offs:

- The whole job is no longer all-or-nothing.
- Data can exist in a partial-completion state.
- Requires idempotency/checkpointing/restartability.
- Other consumers can observe individual committed chunks.

Choose this only when the domain accepts partial progress or uses a staging/publish strategy.

## 37. Spring `TransactionTemplate` per Chunk

Imperative Spring example:

~~~java
@Service
public class ProductImportJob {

    private final TransactionTemplate transactionTemplate;
    private final SessionFactory sessionFactory;

    public ProductImportJob(
            PlatformTransactionManager transactionManager,
            SessionFactory sessionFactory) {
        this.transactionTemplate =
            new TransactionTemplate(transactionManager);
        this.sessionFactory = sessionFactory;
    }

    public void importChunks(Iterator<ProductRow> input) {
        while (input.hasNext()) {
            List<ProductRow> chunk = nextChunk(input, 1000);

            transactionTemplate.executeWithoutResult(status -> {
                try (Session session =
                         sessionFactory.getCurrentSession()) {
                    // With Spring-managed current Session, ownership/
                    // closing depends on config; this example illustrates
                    // the transaction callback, see note below.
                    for (ProductRow row : chunk) {
                        session.persist(toEntity(row));
                    }

                    session.flush();
                    session.clear();
                }
            });
        }
    }
}
~~~

**Important note:** When using Spring `HibernateTransactionManager` or `JpaTransactionManager` with current-session/EntityManager integration, Spring manages the transaction-bound Session/EntityManager lifecycle. Do not manually close a current Session owned by the transaction manager. The snippet illustrates the transaction callback; actual Session acquisition must follow your project's integration. If you call `openSession()` manually, you must manage connection/transaction/session ownership explicitly and ensure it joins the right transaction.

A clearer option is using an injected `EntityManager` and `TransactionTemplate` with a transaction-scoped persistence context; each callback starts a new transaction and ends the scope after each chunk.

## 38. Do Not Call an Inner `@Transactional` via Self-Invocation for Chunking

Anti-pattern:

~~~java
public void importAll() {
    while (...) {
        this.importChunk(); // Proxy does not intercept internal calls.
    }
}

@Transactional
public void importChunk() {
    // ...
}
~~~

In proxy-based Spring AOP, `this.importChunk()` bypasses the transaction proxy, so it does not create a new transaction as expected.

Options:

- `TransactionTemplate` inside the loop.
- Extract `ChunkWriter` into another Spring bean and invoke via the proxy.
- Use Spring Batch chunk-oriented processing.
- Design transaction boundaries on externally invoked methods.

Verify actual transactions using integration tests/logs; do not rely solely on annotations.

## 39. Spring Batch Chunk-Oriented Processing

Spring Batch uses the model:

~~~text
ItemReader
    |
    v
ItemProcessor
    |
    v
ItemWriter
    |
    v
Commit interval
    |
    v
Transaction commit
~~~

Conceptual configuration example:

~~~java
@Bean
Step importStep(
        JobRepository jobRepository,
        PlatformTransactionManager transactionManager,
        ItemReader<ProductRow> reader,
        ItemProcessor<ProductRow, Product> processor,
        ItemWriter<Product> writer) {

    return new StepBuilder("importProducts", jobRepository)
        .<ProductRow, Product>chunk(1000, transactionManager)
        .reader(reader)
        .processor(processor)
        .writer(writer)
        .build();
}
~~~

Each chunk runs in a transaction per the Step configuration. However, **the commit interval alone does not guarantee every Persistence Context used by writers/readers is cleared properly**. Understand transaction-scoped EntityManagers, your `ItemWriter` implementation, flush/clear behavior, and your Spring Batch version.

Spring Batch also provides restartability, checkpoints, and skip/retry policies; these are major advantages for long-running jobs.

## 40. JPA `ItemWriter` Needs a Clear Lifecycle

If a writer calls `EntityManager.persist()` for an entire chunk:

~~~java
public void write(Chunk<? extends Product> chunk) {
    for (Product p : chunk) {
        entityManager.persist(p);
    }
    entityManager.flush();
    entityManager.clear();
}
~~~

This is an illustrative example. Built-in Spring Batch/JPA writer implementations may already perform flush/clear per their contract/version; do not blindly duplicate clear/flush without checking your writer's behavior.

Ensure:

- `EntityManager` participates in the chunk's transaction.
- `clear` occurs only after a successful flush.
- No pending changes get detached.
- Managed entity references are not needed after the writer.
- Errors/rollbacks are handled by the Step transaction.

## 41. Checkpoints and Idempotency on Restart

If each chunk commits independently, the process may crash:

~~~text
Chunk 1 committed
Chunk 2 committed
Chunk 3 partially processed, rolled back
Process crash
Restart job
~~~

A reliable checkpoint should be persisted **after the chunk commits**, or inside the same transaction if the repository/job metadata supports it.

Duplicate-prevention techniques:

- Unique natural key/import key.
- Upsert by business key.
- A `processed_import_row` table.
- Job ID + source record ID.
- Deterministic transformations.
- Keyset-cursor checkpoints.

Do not advance checkpoints before chunk data commits; if a checkpoint moves ahead of DB data, restarts may skip unwritten rows.

## 42. Skip/Retry and Mid-Batch Failures

If a batch flush fails due to a unique/FK constraint:

- The transaction may be marked rollback-only or the DB transaction aborted.
- The Hibernate Session may no longer be safe to continue using.
- Do not swallow the exception and keep inserting rows into the same Session.
- Roll back the chunk and start a fresh unit of work.
- Classify data-invalid errors vs. transient DB errors.
- Record rejected rows/checkpoints per your policy.

If you want to skip a bad row and still commit remaining rows, design a savepoint/transaction strategy or pre-validate; do not catch exceptions in a loop and assume the database can continue the transaction normally.

## 43. Transaction-per-Row Is Usually Too Small

Opening a transaction per individual record:

~~~text
BEGIN -> INSERT -> COMMIT
BEGIN -> INSERT -> COMMIT
...
~~~

can significantly increase round trips, commit overhead, and reduce throughput.

Yet overly large transactions are also harmful. Pick a chunk size balancing:

- DB commit cost.
- Lock lifetime.
- Rollback scope.
- Connection pool.
- Memory/PC size.
- Retry cost.
- Business atomicity.

Batches of 500–2,000 can be a testing starting point, not a rule. Some DBs/workloads need smaller or larger chunks.

## 44. Transaction Chunks and Persistence Context Chunks Should Work Together

Design:

~~~text
Transaction chunk: 1,000 rows
    |
    +-- 10 ORM batches × 100 entities
           |
           +-- persist 100
           +-- flush + clear
           +-- persist 100
           +-- flush + clear
           ...
    |
    +-- final flush
    |
    +-- COMMIT
    |
    +-- checkpoint
~~~

Notice that even if the Persistence Context is cleared every 100 rows, the transaction stays open for 1,000 rows. On commit or failure, all entities flushed/cleared earlier are still part of the DB transaction and roll back together with the chunk if the chunk fails.

This is often a useful balance: small PC while keeping transactions bounded. Remember that external side effects do not roll back with the DB transaction.

## 45. Clear All or Detach Individual Entities?

`clear()` detaches the entire context. To release a specific entity, Hibernate `Session` provides:

~~~java
session.detach(entity);
~~~

JPA `EntityManager.detach(entity)` has matching semantics.

However:

- Detaching a parent does not automatically free all children retained by the application.
- Associated entities may still stay managed.
- Pending changes on a detached entity may not be flushed unless flushed first.
- Collection snapshots/other managed entities remain.
- Graph management is more complex than `clear`.

In independent batch inserts, `flush()+clear()` is usually simpler. When part of the managed context must stay (e.g., reference entities), design and measure carefully.

## 46. `clear()` Is Not `System.gc()`

~~~java
session.flush();
session.clear();
~~~

removes managed references from the Persistence Context, yet the JVM reclaims objects only when **no strong references remain** and GC decides to run.

Do not call `System.gc()` after every batch to “fix” memory. That can trigger full GC pauses and does not resolve application-held references.

If heap does not drop after clearing, inspect:

- Input collections/Lists.
- Static caches.
- Queues/metric labels.
- Logging buffers.
- Batch result lists.
- Entity graph references.
- `ThreadLocal`/MDC/custom contexts.
- Unclosed JDBC ResultSets/streams.

Use heap dumps/profilers to locate retaining paths.

## 47. Read-Only Queries and Read-Only Entities Do Not Shrink Context Size

A query can be marked read-only:

~~~java
query.setReadOnly(true);
~~~

or Session default:

~~~java
session.setDefaultReadOnly(true);
~~~

This can reduce dirty-checking/snapshot overhead depending on mapping/version, yet **entities can still be retained in the Persistence Context**.

If a query loads 500,000 entities and the application keeps a long-lived Session, the read-only flag does not replace pagination/clearing/streaming. Do not confuse `@Transactional(readOnly=true)` with `StatelessSession`.

## 48. Lazy Collections Can Expand Footprint Unexpectedly

A small root entity holds a collection wrapper; when code calls:

~~~java
order.getLines().size();
~~~

Hibernate may load thousands of children into the Persistence Context. A batch of 100 Orders can pull in tens of thousands of child entities.

To control this:

- Fetch only needed associations.
- Use DTO projections for reports.
- Batch-fetch lazy associations when appropriate.
- Avoid loading multiple to-many collections simultaneously.
- Do not call `size()`/iterate huge collections without understanding the SQL.
- Process graphs and clear at safe boundaries.

`@BatchSize` or `hibernate.default_batch_fetch_size` groups **association SELECT fetching**, not JDBC DML batching, and does not automatically bound the Persistence Context.

## 49. Distinguish Batch Fetching from JDBC Batching

| Mechanism | Data Direction | Goal |
|---|---|---|
| JDBC statement batching | Writes | Group INSERT/UPDATE/DELETE executions |
| Hibernate batch fetching | Reads | Group proxy/collection loads |
| Flush/clear batching | ORM memory | Bound managed entities |
| Pagination/chunking | Input/output | Bound records processed per iteration |
| Transaction chunking | Database transaction | Bound commit/rollback scope |

Example batch-fetching configuration:

~~~properties
hibernate.default_batch_fetch_size=32
~~~

This can help avoid N+1 in certain association loads, yet does not mean only 32 entities are kept in the Persistence Context.

## 50. A Long-Lived Session Also Risks Stale State

The Persistence Context does not just consume memory. It can also hold stale state:

- Another transaction updates a row.
- The job holds an old entity for several minutes.
- Flushing an update may overwrite with stale state.
- Optimistic locking can detect conflicts if mapping/versioning is used.
- Without appropriate versioning/locks, lost updates can occur.

Clearing/reloading across chunks shrinks units of work and reads fresh state under new transactions/isolation. Still, it does not replace concurrency control.

## 51. Long Transactions Pressure the Database

A transaction kept open too long can:

- Hold row/table locks.
- Hold long-lived MVCC snapshots, hindering cleanup/vacuum in some DBs.
- Accumulate undo/WAL/transaction logs.
- Occupy a connection pool slot.
- Increase timeout/deadlock risk.
- Make rollbacks slow on failure.
- Keep uncommitted data invisible to other transactions.

Thus, batch flush/clear addresses **Persistence Context memory**, which is not enough if transaction lifetime remains too long. When the workload permits partial commits, split into transaction chunks.

## 52. A Controlled Import Pipeline

~~~mermaid
flowchart TD
    A["Read input sequentially"] --> B["Parse + validate"]
    B --> C["Create bounded chunk"]
    C --> D["Open chunk transaction"]
    D --> E["Persist/update in ORM batches"]
    E --> F["Flush"]
    F --> G["Clear Persistence Context"]
    G --> H{"More records in chunk?"}
    H -- "Yes" --> E
    H -- "No" --> I["Commit chunk"]
    I --> J["Checkpoint after commit"]
    J --> K{"More input?"}
    K -- "Yes" --> C
    K -- "No" --> L["Complete"]
~~~

The diagram separates:

- Input chunk.
- ORM flush/clear boundaries.
- Transaction commit.
- Checkpoint.

These boundaries can align or nest depending on memory/atomicity requirements.

## 53. Choosing Between Stateful Session, StatelessSession, and Bulk SQL

| Requirement | Option to Consider |
|---|---|
| Complex domain logic and cascades | Stateful Session + flush/clear |
| Moderate entity graph import | Stateful Session + batch boundaries |
| Independent rows, no ORM lifecycle needed | `StatelessSession` |
| Uniform update rule across many rows | Bulk HQL/SQL |
| Very large ingestion, simple schema | JDBC batch / DB bulk loader |
| Report reading a few columns | DTO/scalar projection |
| Job needing restart/skip/retry/checkpoint | Spring Batch |
| Ordered scan of large dataset | Keyset pagination or cursor |

No single option fits every job. Prioritize domain semantics first, then benchmark throughput and resource usage.

## 54. Batch Updating Managed Entities

Example updating many Products:

~~~java
int batchSize = 100;
int count = 0;

for (Long id : productIds) {
    Product p = session.find(Product.class, id);

    if (p != null) {
        p.recalculatePrice();
    }

    if (++count % batchSize == 0) {
        session.flush();
        session.clear();
    }
}

session.flush();
session.clear();
~~~

Calling `find()` per ID can emit N SELECTs if not paired with appropriate batching/queries. Optimize the ID source and loading strategy separately.

After `clear()`, entity `p` is detached. Do not keep a list of `p` and continue mutating afterward. If an entity is updated across multiple chunks, reload it in the chunk that processes it.

## 55. Batch Deletes

If entities must be removed individually to preserve cascades/callbacks:

~~~java
int count = 0;

for (Long id : ids) {
    Product p = session.find(Product.class, id);

    if (p != null) {
        session.remove(p);
    }

    if (++count % batchSize == 0) {
        session.flush();
        session.clear();
    }
}

session.flush();
session.clear();
~~~

Using bulk HQL `DELETE` sharply cuts statement counts, yet per-entity lifecycle/cascade semantics differ. Choose based on audit, cascade, soft-delete, and cache consistency needs.

Do not call `deleteAllInBatch()` assuming it behaves identically to calling `remove()` on each entity.

## 56. Handling Multiple Parent-Child Aggregates

An aggregate graph should be written inside the same transaction chunk when FKs/invariants depend on each other.

~~~java
for (OrderInput input : chunk) {
    Order order = mapOrder(input);

    for (OrderLine line : order.getLines()) {
        line.setOrder(order);
    }

    session.persist(order);
}
session.flush();
session.clear();
~~~

With `PERSIST` cascade, persisting the root cascades to children per the mapping. Without cascade, persist children explicitly.

Do not clear between persisting the root and pending children if ordering/ownership has not been resolved. After flushing, clear detaches both root and children.

## 57. Generated Identifiers and Checkpoints

If IDs are generated by the database on `INSERT`, the application may receive generated IDs only after the appropriate operation/flush.

If a checkpoint needs the DB ID:

~~~java
session.persist(entity);
session.flush();

Long generatedId = entity.getId();
~~~

However, ID generation timing depends on strategy. Do not rely on generated IDs as the sole checkpoint if job restarts can create duplicates; use a stable source key/import ID and unique constraints.

Sequence gaps after rollbacks are normal; do not assume IDs must be contiguous.

## 58. Pre-Flush Validation Makes Failed Batches Less Costly

A constraint violation on the last record of a chunk can roll back the entire chunk. Some failures can be reduced by:

- Validating required fields before `persist`.
- Normalizing natural keys.
- Checking format/length.
- Resolving referenced IDs.
- Checking business invariants that can be safely verified.
- Relying on DB constraints as the final layer for concurrency/integrity.

Do not replace database constraints with “SELECT first to check for duplicates”: two transactions can race. Unique/FK/NOT NULL constraints remain essential.

## 59. Separating Rejected Records from Committed Records

An import job may need to skip invalid data instead of rolling back the whole job. Design:

~~~text
Input row
   |
Parse / validate
   |
   +-- Invalid -> rejected_rows / error report
   |
   +-- Valid -> transaction chunk
                    |
                    +-- DB success -> commit/checkpoint
                    |
                    +-- DB transient error -> rollback/retry
                    |
                    +-- DB permanent error -> handling policy
~~~

Do not write rejected records inside the same aborted transaction and expect to continue. Rejection reports can be written after rollback in a new transaction or stored in files/object storage, depending on requirements.

## 60. How to Measure Persistence Context and Heap

To evaluate batch sizes, monitor:

- Heap used/committed/max.
- Allocation rate.
- GC frequency/pause time.
- Entity loads/inserts/updates.
- Flush count and flush duration.
- JDBC prepared statements/batch executions.
- Transaction duration.
- Connection pool active/pending.
- DB CPU/IO/lock waits.
- Rows per second and error/retry rate.

Hibernate Statistics can provide aggregate metrics:

~~~java
SessionFactory sf =
    entityManagerFactory.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();

long loadsBefore = stats.getEntityLoadCount();
long insertsBefore = stats.getEntityInsertCount();
long flushesBefore = stats.getFlushCount();

// Run isolated workload.

long loads = stats.getEntityLoadCount() - loadsBefore;
long inserts = stats.getEntityInsertCount() - insertsBefore;
long flushes = stats.getFlushCount() - flushesBefore;
~~~

Statistics are SessionFactory-scoped and can suffer interference from other threads. Enable/capture only in controlled tests or benchmarks; do not clear global stats between production requests.

## 61. Profiling When Heap Does Not Drop

If heap grows despite clearing:

1. Take a heap histogram or heap dump in test/staging.
2. Inspect the top object types by size/count.
3. Inspect retaining paths to GC roots.
4. Check Lists/Maps/queues and static caches.
5. Check entity graphs still retained by the application.
6. Check unclosed streams/ResultSets/JDBC resources.
7. Check `ThreadLocal`, callbacks, listeners, and logging buffers.
8. Compare after each chunk and after the input source finishes.

Do not infer a memory leak solely from `Runtime.freeMemory()`: the JVM may keep committed heap for reuse even though objects are already eligible for GC.

## 62. SQL and Flush Timing in Logs

A job can log:

~~~text
chunk=12 started rows=1000
flush batch=1 elapsed=45ms
clear batch=1
flush batch=2 elapsed=52ms
clear batch=2
chunk=12 committed elapsed=410ms
checkpoint=12000
~~~

Useful log fields:

- Job ID.
- Chunk sequence.
- Row count.
- Duration.
- Transaction outcome.
- Last committed source key.
- Retry count.
- Error classification.

Do not log full entity payloads, PII, or uncontrolled SQL bind values. Chunk ID is operational metadata; do not use it as a metric label if cardinality is high.

## 63. Testing That Flush/Clear Does Not Lose Data

A basic integration test:

~~~java
@Test
void persistsRowsAcrossFlushAndClearBoundaries() {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        try {
            for (int i = 0; i < 250; i++) {
                session.persist(new Product("SKU-" + i));

                if ((i + 1) % 50 == 0) {
                    session.flush();
                    session.clear();
                }
            }

            session.flush();
            session.clear();
            tx.commit();
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }

    try (Session verify = sessionFactory.openSession()) {
        Long count = verify.createSelectionQuery(
            "select count(p) from Product p",
            Long.class
        ).getSingleResult();

        assertEquals(250L, count);
    }
}
~~~

The `Product(String sku)` constructor and test schema are illustrative fixtures. Tests should run on a DB matching actual dialect/ID strategies.

## 64. Testing That Clear Detaches Entities

~~~java
@Test
void clearDetachesManagedEntities() {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();

        Product product = new Product("SKU-DETACH");
        session.persist(product);
        session.flush();

        assertTrue(session.contains(product));

        session.clear();

        assertFalse(session.contains(product));

        product.rename("Changed in memory");
        tx.commit();
    }

    // Read in a new Session to confirm fields changed after clear
    // were not automatically dirty-checked.
}
~~~

The test illustrates `Session.contains()` to verify managed status. When checking database state, open a new Session and query by ID/SKU instead of asserting against old Java objects.

## 65. Testing Transaction Chunks and Partial Progress

A test can:

1. Commit chunk 1.
2. Trigger a unique constraint violation in chunk 2.
3. Roll back chunk 2.
4. Confirm chunk 1 still exists.
5. Confirm checkpoint stops at the end of chunk 1.
6. Restart the job and reprocess chunk 2.
7. Confirm idempotency does not duplicate chunk 1.

This tests something distinct from flush/clear inside one big transaction: **chunk commits as atomicity boundaries**.

## 66. Common Mistakes

| Mistake | Cause | Resolution |
|---|---|---|
| Heap grows with record count | Persistence Context not cleared | Flush + clear per batch |
| Clearing loses pending writes | `clear` before `flush` | Flush successfully, then clear |
| RAM still grows after clearing | Application keeps references/Lists | Stream input, bounded queues |
| JDBC batch enabled yet PC stays large | Confusing batching with clearing | Manage ORM context separately |
| Job holds DB connection too long | Single transaction for whole job | Transaction chunks if domain allows |
| Final flush fails | Constraint/DB error | Roll back chunk, discard failed Session |
| Old entity stops auto-updating | `clear` detached the entity | Reload or merge and use returned object |
| Modifying old object after merge | Merge copies state into managed instance | Use merge's return value |
| Missing children on clear | Cleared mid-aggregate graph | Flush full graph at boundary |
| Duplicates on restart | Missing checkpoint/idempotency | Stable key, commit-aware checkpoint |
| Input query uses giant List | `getResultList` for whole table | Keyset/stream/DTO |
| N+1 inside batch | Lazy access per entity | Fetch plan/batch fetching/DTO |
| Identity generator skips insert batching | Generated key needs immediate insert | Evaluate sequence or suitable strategy |
| Connection pool exhausted | Long-running transaction/stream | Shorten scope, close resources |
| Full-job rollback takes too long | Overly large transaction | Chunk transactions or staging |
| Bulk DML makes cache stale | Bypasses managed lifecycle | Flush/clear/cache invalidation |

## 67. Strategy Selection Flow

~~~mermaid
flowchart TD
    A["Long-running task processing many records"] --> B{"Need entity lifecycle/cascades?"}
    B -- "Yes" --> C["Stateful Session"]
    C --> D["Streaming/chunked input"]
    D --> E["Persist/update in batches"]
    E --> F["flush + clear"]
    F --> G{"Transaction too long?"}
    G -- "Yes" --> H["Commit chunks + checkpoint"]
    G -- "No" --> I["Single transaction if atomicity requires"]
    B -- "No" --> J{"Independent rows or single SQL rule?"}
    J -- "Independent rows" --> K["StatelessSession / JDBC batch"]
    J -- "Single rule" --> L["Bulk HQL/SQL"]
    H --> M["Measure heap, JDBC, DB, and retry"]
    I --> M
    K --> M
    L --> M
~~~

## 68. Pre-Production Checklist for Jobs

**Data Source and Memory**

- [ ] Is input read sequentially/paged rather than materialized all at once?
- [ ] Does the Persistence Context have flush/clear boundaries?
- [ ] Is batch size calculated by total entity graph rather than only root count?
- [ ] Does the application avoid holding references to all processed entities?
- [ ] Are collections/lazy associations bounded?
- [ ] Are JDBC streams/resultsets closed in proper scopes?

**ORM and JDBC**

- [ ] Flush before clear?
- [ ] Are no managed references needed after clear?
- [ ] Has JDBC batch behavior been verified?
- [ ] Does the ID generator affect batching?
- [ ] Are cascade/FK ordering correct?
- [ ] Is there a policy for optimistic locking/version conflicts?
- [ ] Have bulk DML/cache effects been checked?

**Transactions and Restart**

- [ ] Is transaction chunk size appropriate?
- [ ] Are partial commits acceptable to the domain?
- [ ] Do checkpoints advance only after commit?
- [ ] Do retries/idempotency use stable keys?
- [ ] Do flush failures trigger rollback and Session disposal?
- [ ] Can the job resume after a crash?
- [ ] Are connection lifetime/timeout/lock policies clear?

**Observability and Operations**

- [ ] Are heap, allocation, GC, and flush duration measured?
- [ ] Are SQL/batch execution counts and rows/sec measured?
- [ ] Are Hikari active/pending/acquire metrics measured?
- [ ] Are DB locks/IO/transaction durations monitored?
- [ ] Do logs record job/chunk/last-key/commit outcome?
- [ ] Is there a runbook for failed chunks and replay?

## 69. Practice Exercises

1. Import 100,000 Products in a single Session without clearing; measure heap and GC.
2. Add `flush()+clear()` every 100 records; compare managed context size and heap.
3. Keep all input in a List, then switch to a streaming reader; measure the two changes separately.
4. Compare `hibernate.jdbc.batch_size=50` on vs. off while keeping flush/clear fixed.
5. Test `IDENTITY` and `SEQUENCE` on a supporting database; measure JDBC insert batches.
6. Commit transactions every 1,000 records; force the third chunk to fail and inspect partial progress.
7. Add ID-based checkpointing; kill the job mid-run and restart.
8. Create Orders with 20 OrderLines each; calculate total managed entities per chunk.
9. Clear between parent/child operations and diagnose detached/transient reference errors.
10. Mutate an entity after clear and prove no dirty checking happens; try `merge` and use the returned object.
11. Compare keyset pagination against offset pagination at high IDs.
12. Use a DTO projection to export only three columns; measure allocations.
13. Use `StatelessSession` for independent rows; verify cascade/callback differences.
14. Run a bulk HQL update and inspect first-level cache stale state.
15. Use a Spring Batch chunk step; observe transaction/EntityManager lifecycles and restart metadata.
16. Trigger a constraint violation at the end of a chunk; verify rollback and Session disposal.
17. Use a heap dump to find retaining paths if heap does not drop after clear.
18. Add a concurrent updater to test `@Version` conflicts across chunks.

## 70. Summary

**Controlling Persistence Context size means managing the lifecycle of entities tracked by Hibernate, not just enabling JDBC batching.**

- `flush()` sends pending ORM changes to the DB **within the current transaction**.
- `clear()` detaches all managed entities from the current context.
- The standard pattern is **successful flush followed by clear** per bounded record count/entity graph.
- `hibernate.jdbc.batch_size` groups JDBC statements; it does **not** automatically reduce managed entity counts.
- Transaction chunking bounds commit/rollback scope; it is an atomicity decision separate from flush/clear.
- Streaming, keyset pagination, and DTO projections bound input/output data.
- `StatelessSession`, bulk HQL/SQL, and JDBC batching reduce ORM overhead while changing lifecycle/cascade/dirty-check semantics.
- Clearing does not free objects still held by the application; analyze heap via retaining paths.
- Long transactions still hold locks, MVCC snapshots, and connections even when the Persistence Context has been cleared.

**Practical rule:** First bound input; next bound managed entities via `flush()+clear()`; then pick transaction chunks based on atomicity/restart needs; finally measure heap, GC, JDBC batching, connection pool, and database on representative workloads. Making each boundary explicit keeps long-running jobs memory-stable while preserving business semantics.
