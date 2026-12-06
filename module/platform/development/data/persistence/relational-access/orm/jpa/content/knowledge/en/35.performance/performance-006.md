# Evaluating Persistence Context Size and Change-Tracking Overhead in JPA

In **Jakarta Persistence (JPA)**, when an entity is retrieved through `EntityManager`, it usually becomes a **managed** object belonging to the **persistence context**. The provider maintains entity identity, tracks loaded state, monitors changes to persistent attributes, coordinates relationships/cascades, and synchronizes data on `flush()` or commit. Thanks to this, an application simply writes:

~~~java
Product product = em.find(Product.class, productId);
product.changePrice(new BigDecimal("125000.00"));

// The provider may automatically emit UPDATE on flush/commit.
~~~

This very convenient mechanism carries a cost. If a query returns 100,000 entities merely to display three columns, the persistence context may retain hundreds of thousands of objects, identity/entry metadata, loaded-state snapshots or dirty flags, collection wrappers, and pending actions. Even when no entity actually changes, CPU/heap can still be consumed by object management. For batch updates, an oversized flush or an overly long-lived transaction can also trigger GC pauses, slow commits, lock contention, and connection pool pressure.

**Key distinction:** SQL row count, root entity count in a query result, unique managed instance count, dirty entity count, `UPDATE` statement count, and JDBC batch count **are not the same thing**. A large context may emit zero `UPDATE`s, while an N+1 query may fire many SQL statements with a relatively small context.

This lesson guides you through evaluating **persistence context size** and **dirty-checking overhead** via memory, allocation rate, garbage collection, flush time, SQL/JDBC, and transaction metrics; as well as choosing DTO projections, pagination, chunked `flush()/clear()`, read-only optimizations, or bulk operations while safeguarding correctness.

## 1. Learning Objectives

After studying this lesson, you will be able to explain the identity map and first-level cache; describe the costs of holding managed state, dirty checking, and collection tracking; distinguish flush from commit; measure heap/GC/SQL/CPU; design bounded-memory batches; use `clear()` and `detach()` without losing data; compare entity queries with DTO projections, fetch graphs, read-only queries, JDBC batching, and bulk DML; and evaluate transaction/optimistic-locking trade-offs.

## 2. Persistence Context and Identity Map

A persistence context manages entity instances by identity. Within the same context:

~~~java
Product a = em.find(Product.class, 10L);
Product b = em.find(Product.class, 10L);

System.out.println(a == b); // true
~~~

The second call typically returns the exact same managed instance already held in the **first-level cache (L1)**.

~~~text
EntityManager
    |
    v
Persistence context / L1
 +----------------------------------------+
 | (Product, id=10) -> Product instance A |
 | (Product, id=11) -> Product instance B |
 | (Order, id=80)   -> Order instance C   |
 | state / snapshots / changes / actions  |
 +----------------------------------------+
                   |
                   v
              flush -> SQL
                   |
                   v
                Database
~~~

**L1 is not L2 cache.** A shared second-level cache (L2), if enabled by the provider, can share cached entity data across contexts, yet every loaded entity can still become a managed instance in the current context's L1.

## 3. How Managed Differs from Detached

| Entity State | In Current Persistence Context? | Can Field Edits Flush Automatically? |
| --- | --- | --- |
| New/transient | Not yet | No; needs appropriate persist |
| Managed | Yes | Potentially, via dirty checking |
| Detached | No | No |
| Removed | In remove lifecycle | Provider processes `DELETE` per transaction |

Example:

~~~java
Product p = em.find(Product.class, id);
System.out.println(em.contains(p)); // true

em.detach(p);
System.out.println(em.contains(p)); // false

p.changePrice(new BigDecimal("99.00"));
// Does not auto-UPDATE while still detached.
~~~

`detach()` **does not destroy the Java object**. If an application list/cache still holds a reference to `p`, the JVM sees it as reachable and cannot garbage collect it yet.

## 4. Components That Typically Consume Context Memory

A provider may retain:

1. Managed entity objects.
2. Entity keys / identity-map entries.
3. Loaded-state snapshots or equivalent tracking structures.
4. Collection wrappers and collection snapshots.
5. Association/proxy metadata.
6. Pending insert/update/delete actions.
7. Cascade/lifecycle-related state.

~~~text
Managed Product
  +-- Fields (sku, name, price...)
  +-- Identity key and entry
  +-- Loaded-state snapshot / dirty flags
  +-- Related entity references
  +-- Collection state if loaded
~~~

**JPA does not prescribe a single heap layout.** Hibernate, EclipseLink, and various versions/enhancement settings have different implementations. Do not treat any byte/entity figure from an example as a standard size for every application.

## 5. Dirty Checking via Loaded-State Snapshots

A provider can store state when an entity is loaded to compare later:

~~~text
Load Product:
  Current price  = 100
  Snapshot price = 100

Application:
  product.changePrice(120)

Flush:
  Current price  = 120
  Snapshot price = 100
  -> detected dirty
  -> UPDATE if mapping/lifecycle warrants
~~~

**Calling a setter does not automatically mean emitting an SQL `UPDATE`.** Assigning a value equal to the old value may leave state clean; conversely, modifying a collection can trigger SQL without touching any scalar setter.

## 6. Does Flush Always Compare Every Field of Every Entity?

No fixed algorithm/complexity is specified by JPA for all providers. In a snapshot-comparison strategy, cost can be envisioned growing with:

\[
N_{\text{managed}} \times A_{\text{attributes inspected}}
\]

However, this is only a **mental model**. Bytecode enhancement, dirty flags, read-only entities, collection tracking, pending actions, flush mode, and provider internals can alter behavior.

An application with 50,000 managed entities where only one is modified may issue few `UPDATE`s, yet still pay management/flush bookkeeping overhead. Measure in practice rather than asserting flush is always O(N) or O(1).

## 7. Tracking Overhead Can Exist Even Without UPDATEs

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p", Product.class)
    .getResultList();

// No Product modifications.
em.flush();
~~~

SQL `UPDATE` count may be 0, yet the context still holds entity objects and the provider may perform dirty checking/bookkeeping.

Therefore:

> Zero `UPDATE`s in SQL logs **does not prove** zero dirty-checking or memory overhead.

To evaluate, measure CPU profiles, flush latency, retained heap, and provider statistics alongside SQL counts.

## 8. Object Graph Matters More Than Root Result Count

Example:

~~~java
@Entity
class PurchaseOrder {
    @Id Long id;

    @OneToMany(mappedBy = "order")
    List<OrderLine> lines;

    @ManyToOne(fetch = FetchType.LAZY)
    Customer customer;
}
~~~

An Order with 1,000 Lines can carry over 1,000 entity instances, collection wrappers, and metadata. A query returning only 100 Orders can still instantiate thousands of managed objects if the fetch graph includes lines/customer/product.

**Do not use `resultList.size()` as a measure of total managed entities.** SQL `JOIN`s can repeat root rows, and a managed graph can hold more entity types than root results.

## 9. JOIN FETCH Solves N+1 Yet Can Increase Memory

~~~java
List<PurchaseOrder> orders = em.createQuery(
        "SELECT DISTINCT o FROM PurchaseOrder o " +
        "JOIN FETCH o.lines",
        PurchaseOrder.class)
    .getResultList();
~~~

`JOIN FETCH` can reduce `SELECT` counts when iterating `OrderLine`s, yet:

- SQL returns many physical rows.
- The provider materializes many `OrderLine` entities.
- Collections are initialized.
- The context holds a larger graph.

**N+1 and context growth are related yet distinct problems.** Fetching too many relationships just to lower `SELECT` count can cause heap usage to surge.

## 10. Collection Dirty Checking

~~~java
@OneToMany(
    mappedBy = "order",
    cascade = CascadeType.ALL,
    orphanRemoval = true)
private List<OrderLine> lines = new ArrayList<>();
~~~

When:

~~~java
order.getLines().removeIf(OrderLine::isExpired);
~~~

the provider may need to initialize the lazy collection, track membership, identify removed children, and schedule SQL. A large collection can be more expensive than many scalar attributes.

Cost comes not just from `Order.price` or `Order.status`, but also from **relationship structure and cascade semantics**.

## 11. Bytecode Enhancement

Some providers, such as Hibernate, support bytecode enhancement to record dirty fields:

~~~text
Snapshot-based:
  load -> snapshot -> flush -> compare

Enhanced dirty tracking:
  instrument field writes -> record changes
  flush -> use tracking when supported
~~~

Enhancement can lower CPU in some workloads, yet **does not eliminate the L1 identity map, relationship tracking, or all pending actions**.

Mutable values modified in place can have different semantics; test per provider/version. Do not assume enhanced tracking detects every mutation without snapshots.

## 12. `@Version` Does Not Replace Dirty Checking

~~~java
@Entity
public class Product {
    @Id Long id;
    @Version Long version;
    BigDecimal price;
}
~~~

When updating a managed `Product`, SQL may include:

~~~sql
UPDATE product
SET price = ?, version = ?
WHERE id = ? AND version = ?;
~~~

`@Version` protects optimistic concurrency, while dirty checking determines which state needs updating. Dropping `@Version` to shorten an SQL condition can introduce lost updates.

## 13. Flush Differs from JDBC Batching and Commit

~~~text
Managed state changes
       |
       v
Dirty checking / SQL actions
       |
       v
flush() -> JDBC INSERT/UPDATE/DELETE
       |
       v
commit() or rollback()
~~~

**Flush** synchronizes pending operations to the database without committing yet.

**JDBC batching** groups compatible DML operations to cut round trips.

**Commit** finalizes the transaction.

One flush can emit multiple SQL statements; a JDBC batch does not automatically free L1 entries; a successful flush does not mean commit.

## 14. `FlushModeType.AUTO` and `COMMIT`

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

`AUTO` allows/requires the provider to synchronize changes when needed so queries observe consistent state per JPA semantics, potentially triggering an auto-flush before a `SELECT`.

`COMMIT` alters flush timing; it is not a mechanism that automatically disables dirty checking or turns managed entities into read-only DTOs.

Example:

~~~java
Product p = em.find(Product.class, id);
p.changePrice(new BigDecimal("500.00"));

List<Product> results = em.createQuery(
        "SELECT p FROM Product p WHERE p.price > :min",
        Product.class)
    .setParameter("min", new BigDecimal("400.00"))
    .getResultList();
~~~

In `AUTO` mode, a query can trigger an auto-flush, making latency include both `UPDATE` + `SELECT`. When measuring query time, account for pre-query flushes.

## 15. A Long Transaction Can Accumulate Many Entity Types

~~~java
List<Customer> customers = loadCustomers(em);
List<Product> products = loadProducts(em);
List<PurchaseOrder> orders = loadOrders(em);
~~~

Within the same `EntityManager`, managed objects are generally not evicted from the context simply because the next query runs:

~~~text
3,000 Customers
+ 5,000 Products
+ 8,000 Orders
+ already-loaded related entities
-------------------------------
Context grows steadily
~~~

Long-lived `EntityManager`s, overly long transactions, or OSIV can make lifecycles hard to control. Holding an `EntityManager` in a singleton shared across threads also poses thread-safety risks.

## 16. Memory Estimation and Its Limits

A conceptual model:

\[
M_{\text{context}} \approx M_{\text{entities}}+M_{\text{tracking}}+M_{\text{collections}}+M_{\text{actions}}+M_{\text{overhead}}
\]

If a hypothetical benchmark measured an average of 1 KiB retained heap for one managed `Product` plus associated overhead, 100,000 `Product`s would correspond to roughly 97.7 MiB. **1 KiB is purely an illustrative assumption**, not a JPA constant.

Object graphs, field counts, `String`s, immutable references, collection snapshots, compressed object pointers, provider versions, and JDKs alter footprints significantly. Capacity planning requires measuring the real mapping/workload.

## 17. Key Metrics

| Metric | What Does It Measure? |
| --- | --- |
| Unique entities loaded | Scale of managed state |
| Query root/result row count | SQL/data shape, not live context size |
| Retained heap / peak heap | Memory pressure |
| Allocation rate | Speed of object creation |
| GC frequency and pause | JVM latency |
| Flush duration | Dirty tracking + JDBC + DB waits |
| SQL `SELECT`/`UPDATE` count | N+1, DML volume |
| JDBC batch count | SQL batching efficiency |
| Transaction duration | Lock/connection lifetime |
| Throughput (rows/s) | Business throughput |
| p95/p99 latency | API/job experience |
| DB lock waits | Concurrency pressure |

**No single metric is sufficient to declare a bottleneck.**

## 18. Does the JPA API Count Live Managed Entities?

JPA offers:

~~~java
boolean managed = em.contains(product);
~~~

However, this API checks only **one object instance**. Standard JPA lacks a simple portable method like `em.getManagedEntityCount()`.

Counting `em.contains()` over a `List` only covers objects in that `List`, missing entities fetched via associations.

Provider-specific persistence-context statistics can be used in tests/diagnostics, yet avoid making business logic depend on internal APIs that may change across provider versions.

## 19. Hibernate Statistics

With Hibernate:

~~~java
SessionFactory sf =
    emf.unwrap(SessionFactory.class);

Statistics stats = sf.getStatistics();

long loads = stats.getEntityLoadCount();
long updates = stats.getEntityUpdateCount();
long flushes = stats.getFlushCount();
long queries = stats.getQueryExecutionCount();
~~~

An example config:

~~~properties
hibernate.generate_statistics=true
~~~

Counters may be **`SessionFactory`-wide**, not scoped to a single `EntityManager`/request. Entity load count **also does not equal live managed entity count**, and query execution count does not necessarily equal all JDBC statements. Measure in isolated benchmarks or properly scoped tracing.

## 20. Measuring Flush Wall Time

~~~java
long start = System.nanoTime();
em.flush();
long elapsedNanos = System.nanoTime() - start;

log.debug(
    "flush_ms={}",
    elapsedNanos / 1_000_000.0
);
~~~

This duration can include provider dirty checking, SQL action scheduling, JDBC networking, database execution, and lock waits.

To separate tracking CPU from SQL time, combine **JFR/CPU profiler, JDBC metrics, database slow-query/lock logs, heap/GC, and provider statistics**. Do not draw conclusions from flush wall time alone.

## 21. Heap Dumps and Java Flight Recorder

When suspecting memory pressure, inspect **who holds references**, not just used heap at a point in time.

A heap dump can reveal:

~~~text
EntityManager
  -> PersistenceContext
    -> IdentityMap
      -> Managed Product

Application cache
  -> HashMap
    -> Product instances

Job coordinator
  -> ArrayList
    -> Product instances from old pages
~~~

If `em.clear()` drops references from the persistence context while the job still holds a large `ArrayList`, GC cannot reclaim the `Product` objects.

**Java Flight Recorder (JFR)** helps observe allocations, CPU samples, GC pauses, and thread activity. Pair with spans marking query/flush/commit to see whether the true cost lies in Java tracking, DB I/O, or garbage collection.

## 22. GC Does Not Manage the Persistence Context Automatically

Two distinct mechanisms:

~~~text
em.clear()/detach()/close()
  -> Drops management or ends the context.

Garbage Collector
  -> Reclaims unreachable objects.
~~~

`System.gc()` does not replace `em.clear()`, and `em.clear()` does not guarantee used heap drops immediately. The JVM may not have collected yet or may still retain committed heap.

### Why Has Memory Not Dropped After `clear`?

- Application `List`s still hold entities.
- Static caches hold references.
- Thread-locals or queues retain the graph.
- JIT/GC has not collected unreachable objects yet.
- L2 cache still holds its own cached data.
- Other allocations mask the newly freed space.

Use retained heap / dominator trees rather than a single used-heap comparison.

## 23. Naive Batch Insert

Example:

~~~java
tx.begin();

for (int i = 0; i < 100_000; i++) {
    em.persist(createProduct(i));
}

tx.commit();
~~~

One context may have to retain many managed `Product`s, pending insert actions, and cascading state until flush/commit. Depending on provider/ID strategy, SQL `INSERT`s may occur at different times.

For 100 small rows, this code may be completely fine. For 100,000 entities or complex graphs, it is a candidate for **memory and flush profiling**, rather than judging solely by loop speed.

## 24. Batch Insert: Flush and Clear in Chunks

Resource-local pattern:

~~~java
public void importProducts(
        EntityManagerFactory emf,
        List<NewProductData> inputs) {

    EntityManager em = emf.createEntityManager();
    EntityTransaction tx = em.getTransaction();
    int chunkSize = 100;

    try {
        tx.begin();

        for (int i = 0; i < inputs.size(); i++) {
            NewProductData data = inputs.get(i);

            em.persist(new Product(
                data.sku(), data.price()
            ));

            if ((i + 1) % chunkSize == 0) {
                em.flush();
                em.clear();
            }
        }

        em.flush();
        em.clear();
        tx.commit();

    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            try {
                tx.rollback();
            } catch (RuntimeException rollbackError) {
                ex.addSuppressed(rollbackError);
            }
        }
        throw ex;
    } finally {
        em.close();
    }
}
~~~

Assumes `NewProductData` is an input DTO/record and `Product` has a valid constructor and ID mapping.

### Meaning

- `persist()` puts each `Product` into managed state.
- `flush()` synchronizes pending actions within the transaction.
- `clear()` detaches all managed instances, bounding context accumulation.
- `commit()` finalizes the transaction.

### Does Flush/Clear Create Multiple Commits?

No. The code above has only **one final commit**. Flush keeps the context bounded, yet the transaction can still hold locks/resources for a long time if the job is large.

## 25. Clearing Before Flushing Can Lose Changes

Wrong example:

~~~java
tx.begin();

Product p = em.find(Product.class, id);
p.changePrice(new BigDecimal("199.00"));

em.clear();
tx.commit();
~~~

`clear()` detaches the managed `Product`, and unflushed changes may not be synchronized.

### Proper Order for Write Chunks

~~~java
p.changePrice(new BigDecimal("199.00"));

em.flush();
em.clear();

tx.commit();
~~~

**Flush does not mean commit.** If the transaction rolls back after many flushed+cleared chunks, the database still rolls back all operations in that transaction.

## 26. `clear()` Detaches the Entire Context, Not Just the Current Page

Suppose:

~~~text
Service loads managed Order
  -> modifies shippingAddress
  -> Queries 10,000 Product entities
  -> Repository calls em.clear()
  -> Service continues modifying Order
  -> commit
~~~

`clear()` detaches **both the Order** and the `Product`s in the context. Changes to `Order` after `clear` may not be dirty-tracked.

**Do not hide `em.clear()` inside a generic repository.** That is a lifecycle decision for the transaction owner / job coordinator.

If `Product`s are only needed for reading, DTO projection avoids loading them as managed entities in the first place.

## 27. Selective `detach()`

~~~java
Product p = em.find(Product.class, id);
em.detach(p);
~~~

`detach(p)` removes `p` from the context; `clear()` detaches everything.

If `CascadeType.DETACH` is configured on an association, `detach` can cascade per mapping.

### When Is It Useful?

A job reading each entity without needing to update it can detach after processing to avoid accumulating managed state, provided the application does not later access lazy relationships requiring the context.

### When Should It Be Avoided?

If the caller still plans to edit `p` and expects flush to persist it, `detach` breaks that. When updates are needed, keep `p` managed within the chunk or explicitly apply changes to a freshly managed instance.

## 28. Closing EntityManager and Object Lifetime

With an application-managed `EntityManager`:

~~~java
EntityManager em = emf.createEntityManager();
try {
    // Work
} finally {
    em.close();
}
~~~

Closing the `EntityManager` ends the management scope per JPA rules, yet entity objects still referenced by Java code can continue living as detached instances.

In Spring/JTA, the `EntityManager` is usually owned by the framework/container; do not call `close()` on an injected container-managed `EntityManager` just to "reduce heap quickly".

### Do Not Hold an EM as a Singleton

`EntityManager` is not designed for arbitrary sharing across threads. Keeping a long-lived EM creates memory/stale-state hazards and complicates transaction boundaries.

## 29. Pagination Does Not Automatically Clear L1

~~~java
for (int pageIndex = 0;
        pageIndex < 100;
        pageIndex++) {

    List<Product> page = em.createQuery(
            "SELECT p FROM Product p ORDER BY p.id",
            Product.class)
        .setFirstResult(pageIndex * 1000)
        .setMaxResults(1000)
        .getResultList();

    process(page);
}
~~~

Each query returns at most 1,000 `Product`s, yet if the same `EntityManager` keeps managing all prior pages, L1 can still grow near 100,000 managed instances.

### Options

- Use DTO projections when only reading.
- Flush/clear after each chunk when updating.
- Detach objects that no longer need management.
- Use chunked transactions/contexts if atomicity permits.

**Query result page size differs from managed context size.**

## 30. Do Not Accumulate Every Page into One Giant List

Example:

~~~java
List<Product> all = new ArrayList<>();

while (hasMorePages()) {
    List<Product> page = loadNextPage();
    all.addAll(page);
    em.clear();
}
~~~

`em.clear()` cannot free objects if `all` still holds references.

Proper direction:

~~~java
while (hasMorePages()) {
    List<Product> page = loadNextPage();
    process(page);
    em.flush();
    em.clear();

    // Do not store page in a long-lived collection.
}
~~~

For pure reads, `flush()` may not be needed; do not call `flush` if there is no transaction or no pending changes. The example above assumes a write transaction where `process` can mutate entities.

## 31. Keyset Pagination for Batch Updates

If IDs are `Long` with a stable order:

~~~java
public int updatePages(
        EntityManager em,
        BigDecimal factor,
        int size) {

    long lastId = 0L;
    int count = 0;

    while (true) {
        List<Product> page = em.createQuery(
                "SELECT p FROM Product p " +
                "WHERE p.id > :lastId " +
                "ORDER BY p.id",
                Product.class)
            .setParameter("lastId", lastId)
            .setMaxResults(size)
            .getResultList();

        if (page.isEmpty()) {
            break;
        }

        for (Product p : page) {
            p.changePrice(
                p.getPrice().multiply(factor)
            );
        }

        lastId =
            page.get(page.size() - 1).getId();
        count += page.size();

        em.flush();
        em.clear();
    }

    return count;
}
~~~

**Preconditions:** Method is called inside an active transaction; `Product` has getters/domain methods and a `Long` ID; input factor, monetary rounding, and business rules are validated separately. In multi-tenant applications, tenant/authorization predicates must be added.

### Why Is Keyset Usually Better Than Large OFFSET?

With a matching index, `WHERE id > :lastId ORDER BY id` avoids having the database skip vast numbers of rows like large `OFFSET` does.

### Yet Keyset Does Not Guarantee a Snapshot

If rows are inserted/updated while the job runs, the qualifying set can shift. Use max ID/cut-offs, transaction isolation, checkpoints, or job markers when a fixed set is required.

## 32. Entity Query vs. DTO Projection

Entity:

~~~java
List<Product> products = em.createQuery(
        "SELECT p FROM Product p", Product.class)
    .getResultList();
~~~

DTO constructor projection:

~~~java
List<ProductRow> rows = em.createQuery(
        "SELECT NEW com.example.report.ProductRow(" +
        "p.id, p.sku, p.price) " +
        "FROM Product p",
        ProductRow.class)
    .getResultList();
~~~

DTOs can hold only the fields the application needs; the provider avoids creating managed `Product` instances / dirty tracking for each row merely to compute a report.

| Aspect | Entity Result | DTO Result |
| --- | --- | --- |
| Managed identity | Yes | No for `Product` |
| Dirty checking | Potentially | No for DTO |
| Lazy associations | Can load | Only data requested by query |
| L1 tracking overhead | Yes | Avoids `Product`-managed tracking |
| Modifiable via domain method/flush | Yes | Not directly |
| Large read-only report | Needs paging/clear | Usually better suited |

**DTOs are also Java objects and consume memory.** Holding one million DTOs in a list can still cause OOM; controlled paging or output streaming is still required.

## 33. Spring `@Transactional(readOnly=true)`

~~~java
@Transactional(readOnly = true)
public List<Product> listProducts() {
    return em.createQuery(
        "SELECT p FROM Product p", Product.class)
      .getResultList();
}
~~~

`readOnly=true` can lead Spring/the provider to adjust flush mode or dirty-tracking behavior depending on integration/version; however, it **does not automatically turn an entity query into a DTO projection**.

A read-only transaction can still create many managed entity objects. The degree of snapshot optimization must be verified via profiling and provider documentation.

### Do Not Use `readOnly` as Write Security

A read-only transaction hint does not replace authorization/domain constraints. Some providers/databases reject writes, while others behave differently; do not rely on it as the sole data-protection mechanism.

## 34. Hibernate-Specific Read-Only Entity Loading

Example with Hibernate:

~~~java
Session session = em.unwrap(Session.class);
session.setDefaultReadOnly(true);
~~~

When appropriate, Hibernate can avoid keeping certain loaded-state snapshots / dirty-checking data for newly loaded read-only entities, reducing overhead.

### Limitations

- `Session` is not a portable JPA API.
- Does not clear the identity map.
- Does not guarantee all collection/cascade side effects disappear.
- If a read-only entity is later modified, changes may not sync like a writable managed entity.
- Behavior on already-managed entities can differ from newly loaded entities.

Provider-specific query read-only hints must also be verified against the Hibernate version.

## 35. `FlushModeType.COMMIT` Differs from Read-Only

~~~java
em.setFlushMode(FlushModeType.COMMIT);
~~~

JPA `COMMIT` mode mainly adjusts **flush timing**; it does not automatically make loaded entities read-only or drop all snapshots.

| Mechanism | Primary Goal |
| --- | --- |
| `FlushModeType.COMMIT` | Flush / query-visibility timing |
| Spring `readOnly=true` | Transaction / provider hints |
| Hibernate `Session` read-only | Provider-specific tracking behavior |
| DTO projection | Avoid managed entities when only fields are needed |
| `detach`/`clear` | Drop context management |

Do not substitute these mechanisms for one another without understanding the use case.

## 36. `Stream<Entity>` Is Not Zero-Memory

~~~java
try (Stream<Product> stream = em.createQuery(
        "SELECT p FROM Product p",
        Product.class).getResultStream()) {

    stream.forEach(this::processProduct);
}
~~~

Depending on provider/driver:

- `ResultSet` may still be buffered.
- JDBC cursor/connection may stay held open.
- Materialized `Product` entities remain managed.
- L1 can still grow.
- Lazy relationship access can expand the graph.

Streaming helps certain forms of result buffering, yet **does not automatically disable dirty tracking**. For very large reads, consider DTO streaming / chunked queries and manage resources/transactions carefully.

## 37. Hibernate `StatelessSession`

Hibernate provides `StatelessSession` for workloads needing data operations without the stateful first-level persistence context / automatic dirty checking of a normal `Session`.

Potential benefit: avoids identity-map/tracking overhead when batch/ETL patterns fit.

However, this is a **provider-specific API**, not simply a faster `EntityManager` with identical semantics:

- Cascades can differ.
- Lifecycle callbacks are not equivalent.
- Dirty checking does not run automatically.
- Caching and explicit operations have separate semantics.

If business logic relies on orphan removal, callbacks, version checks, or entity graph lifecycles, redesign the processing path and test thoroughly.

## 38. JDBC Batching and Hibernate Configuration

Example:

~~~properties
hibernate.jdbc.batch_size=50
hibernate.order_inserts=true
hibernate.order_updates=true
~~~

JDBC batching groups compatible DML statements to cut round trips, yet **does not automatically clear the persistence context**.

### `IDENTITY` Affects Batching

In some Hibernate versions/configurations, `GenerationType.IDENTITY` makes insert batching ineffective because the generated ID must be retrieved upon `INSERT`.

### Independent Sizes

| Size | Role |
| --- | --- |
| JDBC fetch size | `SELECT` buffering |
| Query page size | Rows/results per call |
| JDBC batch size | DML grouping |
| Flush/clear chunk size | Bounded L1 state |
| Transaction chunk size | Atomicity / lock lifetime |

Do not reuse one `batchSize` value across all of them assuming they mean the same thing.

## 39. How to Choose Chunk Size?

Candidate values to test:

~~~text
25, 50, 100, 250, 500, 1000
~~~

Too small: many flush calls, rising overhead.

Too large: memory spikes, high flush latency/GC.

Evaluate by:

- Heap peak and allocation rate.
- Flush p95.
- JDBC round trips/batches.
- End-to-end throughput.
- Transaction duration / DB locks.

There is no single best chunk size independent of entity graph, driver, ID generation, and database workload.

## 40. Flush Chunks and Transaction Chunks

**One transaction for the whole job:**

~~~text
BEGIN
  Process 100 entities -> flush/clear
  Process 100 entities -> flush/clear
  ...
COMMIT
~~~

Reduces context memory, yet the transaction stays long.

**One transaction per chunk:**

~~~text
BEGIN -> Process 1000 -> COMMIT
BEGIN -> Process 1000 -> COMMIT
...
~~~

Shortens transaction lifetime, yet introduces **partial commits**. Requires checkpoints, restarts, and idempotency.

Do not split an operation that must be atomic into multiple commits just to save RAM.

## 41. Checkpoints and Restarts

A batch job:

~~~text
Read checkpoint
    |
    v
Fetch page by stable id
    |
    v
Process/validate
    |
    v
Flush + commit
    |
    v
Save checkpoint
    |
    v
Next page
~~~

### Checkpoint Races

If you save the checkpoint before committing and the transaction rolls back, the job may **skip unprocessed rows**.

If the commit succeeds and the process crashes before saving the checkpoint, the job may reprocess the same rows.

Use idempotency markers, unique constraints, checkpoints committed transactionally with the same resource where suitable, or outbox / job state machines.

## 42. Bulk JPQL UPDATE Can Avoid Entity Materialization

~~~java
int changed = em.createQuery(
        "UPDATE Product p " +
        "SET p.active = false " +
        "WHERE p.lastSeenAt < :cutoff")
    .setParameter("cutoff", cutoff)
    .executeUpdate();
~~~

If you only need to flip a scalar field across many rows, bulk DML can avoid loading each `Product` and dirty-tracking it.

### Yet Bulk DML Has Trade-Offs

- Bypasses per-entity callbacks/validation.
- Does not automatically handle `@Version` like managed updates.
- Can leave L1/L2 cached state stale.
- Requires an active transaction.
- Requires tenant/authorization predicates.

Do not use bulk DML if business rules require calling domain methods/checks on each entity that the query cannot replace.

## 43. Native SQL/ETL for Very Large Data

A migration of millions of rows may suit native SQL, stored procedures, or ETL instead of materializing an entity graph.

However:

- DML still requires proper transactions.
- Database constraints/locks must be respected.
- Native SQL bypasses the JPA lifecycle.
- Versioning/caches may need explicit handling.
- Partial success/restart must be designed clearly.

**Faster while breaking business invariants is not a valid optimization.**

## 44. Merging a Large Detached Graph

~~~java
Order managed = em.merge(detachedOrder);
~~~

`merge()` copies state into a managed instance and can traverse graphs/cascade `MERGE`, load counterparts, create tracked state, and process collections.

If an API only needs to update an address:

~~~java
Order order = em.find(Order.class, id);
order.changeShippingAddress(nextAddress);
~~~

can be clearer, bound the graph, and protect domain invariants. Do not merge a full client-submitted entity expecting the provider to enforce tenant/authorization/version checks.

## 45. Optimizing for a Single Metric Is Dangerous

| Optimized Metric | Overlooked Risk |
| --- | --- |
| Fewer SQL statements | `JOIN FETCH` builds an enormous graph |
| Fewer managed entities | Native/bulk skips lifecycle rules |
| Fast flush | Database lock waits / slow commits |
| Low heap | Too many small transactions / round trips |
| High throughput | Partial commits, lost `@Version`/validation |
| Low query latency | Connection pool/GC impacts other requests |

A sound solution must simultaneously satisfy **business correctness, bounded memory, throughput, and operational stability**.

## 46. Controlled Benchmarking Procedure

An experiment evaluating persistence context should document:

~~~text
Database: same engine/version
JDBC driver: same version
JPA provider: same version
JDK: same version
Heap/GC: same configuration
Dataset: same row count and distribution
Indexes: identical
Transaction isolation: identical
Warm-up: sufficient to stabilize JIT/caches
Runs: multiple iterations, report median/p95
~~~

Compare:

**Case A:** load all managed entities, mutate, commit once.

**Case B:** query page by page, mutate + flush/clear every 100.

**Case C:** read-only via DTO projection with paging.

**Case D:** bulk DML where business rules permit.

Do not claim C is "faster" than A for the same **write** task, because C does not update data. For D, explicitly note any bypassed callbacks, versions, and validations.

### Results to Report

Throughput, peak memory, allocations, GC pauses, SQL count/timing, flush p50/p95, commit latency, transaction duration, and **database state correctness**. Every number must be tied to its environment/test configuration.

## 47. Separating Dirty-Checking CPU from JDBC Latency

An experiment:

1. Create committed `Product` fixtures.
2. Open a fresh `EntityManager` and appropriate transaction.
3. Load N managed `Product`s.
4. Make zero modifications.
5. Measure `em.flush()` and observe SQL `UPDATE` count.
6. Repeat for varying values of N.
7. Collect CPU profiling and GC metrics.

If SQL `UPDATE` count = 0 yet flush CPU rises clearly with entity count, that is evidence of tracking/bookkeeping overhead on the provider in use.

### Do Not Assert a Universal O(N) Law

Measurements can be affected by collection initialization, enhancement, JIT, heap pressure, and provider flush optimizations. Interpret results as a **workload characteristic**, not a universal JPA rule.

## 48. Integration Test: `clear` Detaches Entities

JUnit example with a real `EntityManagerFactory`:

~~~java
@Test
void clearDetachesManagedProduct() {
    EntityManager em = emf.createEntityManager();
    try {
        Product product =
            em.find(Product.class, productId);

        assertTrue(em.contains(product));

        em.clear();

        assertFalse(em.contains(product));
    } finally {
        em.close();
    }
}
~~~

This test verifies lifecycle semantics, **not heap usage**. The `Product` object is still referenced by the local variable `product`, so the JVM cannot reclaim it immediately.

## 49. Integration Test: Flush Before Clear

A committed fixture, then:

~~~java
EntityManager em = emf.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    Product product =
        em.find(Product.class, productId);

    product.changePrice(
        new BigDecimal("199.00")
    );

    em.flush();
    em.clear();

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
~~~

Open a **new `EntityManager`** to re-read the row and confirm the price committed.

### Testing Clear Before Flush

Create an isolated transaction/fixture, modify a managed entity, call `clear` without `flush`, commit, and re-read the DB. This demonstrates the risk of losing pending changes if detaching before synchronization.

Do not use production data to intentionally create dropped-change scenarios.

## 50. Integration Test: Pagination Does Not Auto-Detach Prior Pages

~~~java
List<Product> first = em.createQuery(
        "SELECT p FROM Product p ORDER BY p.id",
        Product.class)
    .setMaxResults(1000)
    .getResultList();

List<Product> second = em.createQuery(
        "SELECT p FROM Product p ORDER BY p.id",
        Product.class)
    .setFirstResult(1000)
    .setMaxResults(1000)
    .getResultList();

assertTrue(em.contains(first.get(0)));
assertTrue(em.contains(second.get(0)));
~~~

This checks two entity instances, not a portable measure of total managed entities in the context.

After `em.clear()`, neither is managed, yet the Java lists still hold references to them.

## 51. Integration Test: Is JDBC Batching Really Happening?

Merely enabling:

~~~properties
hibernate.jdbc.batch_size=50
~~~

is not enough to prove the driver is batching effectively.

Measure:

- JDBC batch execution counters/timings.
- Actual SQL statements.
- `INSERT`/`UPDATE` ordering.
- ID generation strategy.
- Provider logs/driver behavior.

With `IDENTITY`, batching may be limited in some Hibernate configurations. If changing ID strategies, evaluate both correctness and database schema, not just benchmarks.

## 52. Integration Test: Read-Only Optimization

Two workloads:

1. Normal entity query in a transaction.
2. Provider-specific read-only entity query or transaction hint.

Keep the same dataset, SQL shape, query result count, and JDK/GC/driver.

Measure:

- Loaded/managed objects.
- Retained heap/allocations.
- Flush CPU.
- Query duration.
- GC pauses.

### Why Verify Correctness?

With Hibernate read-only entity semantics, the application must not mutate entities and expect flush to persist them. Separate read use cases from write use cases clearly.

## 53. Integration Test: DTO Projection

Entity query:

~~~java
List<Product> entities = em.createQuery(
        "SELECT p FROM Product p",
        Product.class)
    .setMaxResults(5000)
    .getResultList();
~~~

DTO query:

~~~java
List<ProductRow> rows = em.createQuery(
        "SELECT NEW com.example.report.ProductRow(" +
        "p.id, p.sku, p.price) FROM Product p",
        ProductRow.class)
    .setMaxResults(5000)
    .getResultList();
~~~

Measure query duration, allocations, retained memory, selected columns, and provider tracking behavior.

**Do not equate DTO superiority solely to smaller result objects**: the data `SELECT`ed from the DB may also be smaller. Both are valid benefits, yet the source of the difference must be described accurately.

## 54. Integration Test: Transaction Chunks and Checkpoints

Scenario for a 10,000-`Product` job:

~~~text
Chunk 1: 1..1000, COMMIT
Chunk 2: 1001..2000, COMMIT
Chunk 3: simulate mid-way error, ROLLBACK
Restart:
  read last committed checkpoint
  reprocess safely
~~~

Test:

- Row state of committed chunks.
- Rolled-back chunks leave no partially committed state outside the protocol.
- Checkpoints never advance past committed state.
- Retries do not create duplicate effects.
- Tenant scope is never omitted.

This tests correctness alongside throughput/memory benchmarks.

## 55. Common Errors and How to Diagnose Them

| Symptom | Possibility | How to Confirm |
| --- | --- | --- |
| Heap grows across pages | L1 retains old entities | `contains` sample, provider diagnostics, heap dump |
| Heap grows even after `clear` | Lists/caches retain references | Dominator / retaining paths |
| Flush slows down despite zero `UPDATE`s | Tracking / flush bookkeeping | CPU profiler + SQL count |
| SQL `SELECT`s grow when traversing relations | N+1 | SQL trace / query count |
| One `SELECT` returns few roots yet high memory | Large `JOIN FETCH` graph | Actual SQL rows and loaded entities |
| Many `INSERT` round trips | Batching/`IDENTITY` limitations | JDBC metrics, ID strategy |
| Updates after `clear` have no effect | Entity is detached | `em.contains`, DB re-read |
| Batch processes fast yet DB locks long | Transaction too long | Transaction duration / DB lock waits |
| `readOnly` used yet DB does not update | Provider read-only tracking | Read-only semantics |
| DTO result still OOMs | Holding all DTOs in a `List` | Heap retaining paths |
| Large stream still grows L1 | Entities stay managed | Context diagnostics |
| Bulk `UPDATE` fast yet caches stale | Bypassed managed state sync | Fresh EM / refresh / cache metrics |
| Chunk commits skip rows | Checkpoint/ordering bug | Restart integration test |
| Lost optimistic checks | Bulk SQL bypasses `@Version` | Concurrent update tests |
| Large GC pauses | High object graph/allocations | JFR / GC logs |

## 56. How to Optimize Without Losing Consistency

Workflow:

1. Identify whether the workload is **read or write**.
2. If reading only scalar fields, consider DTO projection.
3. If per-entity domain logic is required, keep managed processing in chunks.
4. Choose clear `flush`+`clear` boundaries.
5. Decide transaction chunking based on atomicity, not RAM alone.
6. Preserve optimistic locking, tenant authorization, and database constraints.
7. Account for L1/L2 cache impact during bulk/native operations.
8. Include checkpoints/idempotency when committing per chunk.
9. Measure memory, CPU, SQL, and transaction metrics.
10. Verify committed database state from an independent context.

## 57. Technique Selection Diagram

~~~text
                   Workload
                      |
              +-------+-------+
              |               |
             Read            Write
              |               |
       Need only a few fields?  Need entity lifecycle?
            /    \                /      \
          Yes     No            Yes       No
           |      |              |        |
           v      v              v        v
       DTO/paging Entity     Managed    Bulk DML
                  fetch       chunk      / ETL
                             flush/clear
                                 |
                                 v
                       Choose transaction scope
                          /          \
                       Atomic       Partial commits
                        all            |
                         |             v
                         v         Checkpoint /
                      One TX       idempotency
~~~

The precondition for the bulk branch is that **business rules genuinely allow skipping per-entity lifecycles** or an explicit equivalent mechanism exists.

## 58. Practice Exercises

### Exercise 1 — Identity Map

Why do two calls to `em.find(Product.class, 10L)` in the same context normally return the same instance?

**Hint:** L1 identity map.

### Exercise 2 — Context Size

A query returns 1,000 Orders, each with 10 Lines eagerly fetched. Are there guaranteed to be only 1,000 managed entities?

**Hint:** No; `OrderLine`s can also be managed.

### Exercise 3 — Snapshot

What is a loaded-state snapshot used for?

**Hint:** Comparing against current state to detect dirty changes.

### Exercise 4 — UPDATE Count

Does zero SQL `UPDATE`s mean flush CPU is zero?

**Hint:** No.

### Exercise 5 — Enhancement

Does bytecode enhancement remove the identity map?

**Hint:** No.

### Exercise 6 — Collections

Why is removing an element from `@OneToMany(orphanRemoval=true)` costlier than a scalar assignment?

**Hint:** Collection tracking, cascade/orphan operations.

### Exercise 7 — Flush/Commit

Does a successful `em.flush()` mean the transaction has committed?

**Hint:** Not yet.

### Exercise 8 — AUTO

Why can a `SELECT` in `AUTO` flush mode execute an extra SQL `UPDATE`?

**Hint:** Auto-flush ensures query semantics.

### Exercise 9 — Clear

After `em.clear()`, what state are previously managed entities in?

**Hint:** Detached.

### Exercise 10 — Pending Changes

Why flush before clear in write batches?

**Hint:** To avoid dropping unflushed changes.

### Exercise 11 — Java References

Why can `Product` objects still occupy heap after `clear` if held in a global `List`?

**Hint:** The `List` holds references.

### Exercise 12 — Detach

Are edits to a detached entity automatically updated on commit?

**Hint:** No.

### Exercise 13 — L2 Cache

Does `em.clear()` evict every entry from the L2 cache?

**Hint:** No.

### Exercise 14 — DTO

Why do DTO constructor projections generally cut L1 tracking?

**Hint:** No need to materialize managed `Product`s.

### Exercise 15 — Read-Only

Does Spring `@Transactional(readOnly=true)` turn entity results into DTOs automatically?

**Hint:** No.

### Exercise 16 — Hibernate

Is `Session.setDefaultReadOnly(true)` a portable Jakarta Persistence API?

**Hint:** No.

### Exercise 17 — Streaming

Does `getResultStream()` detach entities automatically after each element is processed?

**Hint:** Not by default.

### Exercise 18 — Pagination

Does `setMaxResults(100)` automatically cap L1 at 100 entities?

**Hint:** No.

### Exercise 19 — Keyset

Does keyset paging by ID create a snapshot across multiple transactions?

**Hint:** No.

### Exercise 20 — JDBC Batching

Does `hibernate.jdbc.batch_size=50` automatically call `em.clear()` after every 50 entities?

**Hint:** No.

### Exercise 21 — Chunk Commits

Do 20 flush+clear cycles in one transaction create 20 commits?

**Hint:** No.

### Exercise 22 — Checkpoint

How to handle committing chunk 3 and crashing before saving the checkpoint?

**Hint:** Idempotent retry or atomic checkpoint.

### Exercise 23 — Bulk Update

Why can a bulk JPQL `UPDATE` reduce tracking overhead yet skip `@PreUpdate`?

**Hint:** It does not process each managed entity through the lifecycle.

### Exercise 24 — Concurrency

Should `@Version` be removed just to make an SQL `UPDATE` shorter?

**Hint:** No, if optimistic concurrency is required.

### Exercise 25 — SQL Count

Are N+1 and dirty checking the same type of bottleneck?

**Hint:** No; one is SQL round trips, the other is managed state/tracking.

### Exercise 26 — Memory Metrics

Name four useful metrics when evaluating context growth.

**Hint:** Retained heap, allocation rate, GC pauses, live managed count estimate, flush duration.

### Exercise 27 — Provider Statistics

Does `Statistics.getEntityLoadCount()` equal the live entity count of an `EntityManager`?

**Hint:** No.

### Exercise 28 — StatelessSession

Can you replace `EntityManager` with Hibernate `StatelessSession` while keeping all callback/cascade behaviors intact?

**Hint:** No.

### Exercise 29 — Benchmark

A bulk SQL test runs faster than a per-entity test yet skips domain validations. Is the conclusion "optimized for the same business operation" valid?

**Hint:** No; the workloads are not equivalent.

### Exercise 30 — Complete Design

Design a job updating 2 million `Product`s by tenant, covering query/page strategy, transaction chunks, flush/clear, checkpoints, error handling, and metrics.

**Hint:** Stable keyset, tenant scoping, bounded managed graphs, version policy, idempotent checkpoints, and full profiling.

## 59. Quick Reference Table

| Concept | Takeaway |
| --- | --- |
| Persistence context | Manages identity, lifecycle, and state |
| L1 cache | Bound to context |
| L2 cache | Separate shared cache, if enabled |
| Managed entity | Dirty-tracked per provider |
| Detached entity | Does not auto-flush |
| Loaded-state snapshot | One way to compare dirty state |
| Bytecode enhancement | Can optimize field tracking |
| Collection snapshot | Can consume significant RAM/CPU |
| Flush | Syncs SQL in transaction, not yet committed |
| `FlushModeType.AUTO` | May auto-flush before queries |
| `FlushModeType.COMMIT` | Adjusts timing, does not disable tracking |
| SQL `UPDATE` count = 0 | Does not prove zero tracking cost |
| Entity result count | Not equal to managed count |
| `em.clear()` | Detaches all managed entities |
| `em.detach(entity)` | Detaches entity per cascade rules |
| `em.contains(entity)` | Checks whether one entity is managed |
| Application `List` | Can retain entities even after `clear` |
| DTO projection | Avoids `Product` managed tracking for selected fields |
| `readOnly` hints | Depends on framework/provider semantics |
| JDBC fetch size | Read-side buffering |
| JDBC batch size | DML grouping |
| Flush/clear chunk | Bounds context size |
| Transaction chunk | Atomicity and lock lifetime |
| Pagination | Does not auto-clear L1 |
| Streaming entities | Does not auto-prevent L1 growth |
| Hibernate Statistics | Counters, not live managed count |
| JFR / heap dump | CPU, GC, retained references |
| `@Version` | Optimistic concurrency |
| Bulk SQL | Avoids per-row managed tracking with trade-offs |
| Good optimization outcome | Correctness + memory + throughput + stability |

## Conclusion

**The persistence context is the foundation of JPA's change-tracking and synchronization capabilities, yet it is not free in memory or CPU.** When a context holds many entities and collections, the provider may retain identity entries, loaded-state snapshots or dirty flags, relationship state, and pending actions. That cost can exist even when almost no SQL `UPDATE`s occur. However, providers, versions, and enhancements differ, so no fixed bytes/entity constant or absolute O(N) rule applies universally.

To evaluate accurately, measure **retained heap, allocations, GC, flush time, SQL/JDBC, query fetch shape, transaction duration, and business throughput** together. Fewer SQL statements does not mean a smaller graph; lower heap does not guarantee atomicity or better latency.

For read-only workloads, **DTO/scalar projections paired with reasonable paging** usually avoid unnecessary managed-state overhead. For workloads processing entities through domain lifecycles, **chunked flush-then-clear** bounds context growth, keeping in mind that `clear` detaches even entities the caller still uses and `flush` is not `commit`. JDBC batching, provider read-only hints, and `StatelessSession` can be useful when applied with exact knowledge of their semantics.

Preserve **transaction boundaries, tenant authorization, `@Version`, database constraints, callbacks, and restart/idempotency requirements** in every optimization decision. Bulk SQL or chunked transactions can accelerate jobs while altering business guarantees. Only after verifying committed data and measuring on representative workloads should you declare an approach truly effective.

Final practical principle: **keep the persistence context sized to each unit of work, avoid loading managed entities when only read data is needed, and treat memory, dirty checking, SQL, and transactions as related costs that must be measured separately**.
