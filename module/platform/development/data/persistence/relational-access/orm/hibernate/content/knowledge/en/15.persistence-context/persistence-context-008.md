# Long-Lived Sessions, Memory Growth, and Stale Data in Hibernate ORM

## 1. Context: A Session Is Not an Infinite Data Store

Imagine an e-commerce system with **Customer**, **PurchaseOrder**, **OrderItem**, and **Product** entities. Initially the application handles just one order per HTTP request, and Hibernate performs fine. Later the team adds a nightly job:

- Read 300,000 unsynchronized orders.
- Normalize the status of each order.
- Send data to an external system.
- Record the synchronized timestamp.

A developer wraps the entire loop in **@Transactional** and uses **findAll()** to fetch the list. At first the program works, yet after several minutes heap usage climbs, the garbage collector runs continuously, flush duration stretches out, or it eventually throws **OutOfMemoryError**.

Another bug surfaces on the admin screen: the same EntityManager/Session is kept open too long. Staff member A updates an order status and commits, while staff member B queries the same record through the old Session and still sees the prior status.

Both phenomena share one factor: **a long-lived first-level persistence context retaining the state of managed entities**.

In Hibernate ORM, a long-lived Session does not automatically cause errors on its own. The trouble arises when **the Session accumulates too many entities/collections**, or **the application assumes data refreshes on every query while the persistence context keeps returning old objects**.

### Lesson Objectives

After this lesson, you will be able to:

1. Distinguish **Session**, **EntityManager**, **persistence context**, transactions, and JDBC connections.
2. Explain why increasing managed entity count increases heap usage, dirty-checking overhead, and flush time.
3. Understand why calling **find()** twice in the same persistence context can return the same object even after the DB changed.
4. Intentionally use **flush()**, **clear()**, **detach()/evict()**, **refresh()**, and transaction boundaries.
5. Process batches in chunks to avoid holding hundreds of thousands of entities in a single Session.
6. Organize **@Transactional**, **spring.jpa.open-in-view**, streaming, and long-running tasks with proper scopes.
7. Distinguish stale data in the persistence context from second-level caches, isolation levels, and optimistic locking.
8. Observe and test memory/stale-data issues via SQL logs, Hibernate Statistics, and integration tests.

Examples use Java 17+, Jakarta Persistence (package **jakarta.persistence**), Hibernate ORM 6.x, Spring Boot 3.x, and PostgreSQL. Core strategies apply to plain Hibernate applications as well; configuration names and advanced API details can vary by version.

## 2. Objects with Different Lifecycles

Before addressing long-lived Sessions, avoid mixing up layers of responsibility:

| Component | Role | Typical Lifecycle |
|---|---|---|
| **SessionFactory / EntityManagerFactory** | Factory managing mapping metadata, creating Sessions/EntityManagers | Long-lived and shared in the application; designed to be thread-safe |
| **Session / EntityManager** | Unit of work with persistence context, entity read/write API | Typically short-lived, tied to one operation/transaction or managed scope |
| **Persistence context** | Set of managed entities by identity and tracking state | Tied to EntityManager/Session; can live across multiple transactions if intentionally extended |
| **Transaction** | Commit/rollback boundary and atomicity of DB operations | Should be short, scoped to one use case or one batch |
| **JDBC connection** | Physical/logical connection to database from pool | Can be acquired and returned to pool per connection management mode |
| **HTTP request** | Client communication boundary | May contain one or more use cases/transactions; not inherently a transaction |

**A Session is not a JDBC connection.** A Session can stay open without holding a connection for its entire lifetime; Hibernate has different connection acquisition/release modes. Conversely, a long transaction can hold locks or a connection for a long time even with few entities in cache.

**A Session is also not a transaction.** Depending on application configuration, a Session can outlive multiple transactions. That is a common source of stale data and lingering state.

~~~mermaid
flowchart TD
    SF[SessionFactory - shared] --> S1[Session A]
    SF --> S2[Session B]
    S1 --> PC1[Persistence context A]
    S2 --> PC2[Persistence context B]
    PC1 --> A1[Customer #10]
    PC1 --> A2[Order #51]
    PC1 --> A3[Order #52]
    PC2 --> B1[Customer #10 - different instance]
    S1 -. SQL within transaction .-> DB[(Database)]
    S2 -. SQL within transaction .-> DB
~~~

Two Sessions can manage **two different Java objects for the same row** Customer #10. Session A updating its own object does not automatically update the Customer #10 object inside Session B.

## 3. First-Level Cache: Which Entities Does Hibernate Remember?

Every persistence context has an **identity map**: for a specific entity type and identifier, within a standard context there is only one corresponding managed instance. When calling:

~~~java
Customer first = entityManager.find(Customer.class, 10L);
Customer second = entityManager.find(Customer.class, 10L);

System.out.println(first == second); // true in the same persistence context
~~~

Hibernate can use the already-managed object for the second read without running SQL again. This is useful for:

- Preserving object graph consistency within a unit of work.
- Avoiding redundant repeated reads of the same entity.
- Tracking changes and auto-flushing via dirty checking.
- Managing relationships, proxies, and cascades within the same boundary.

However, the first-level cache **is not a cache that auto-expires after a few seconds**. As long as the persistence context keeps an entity managed, Hibernate does not by default evict old entities based on TTL, count, or heap size. A local variable going out of scope **does not mean** the entity is freed if the persistence context still references it.

### 3.1. Entity Lifecycle Related to Memory

~~~mermaid
flowchart LR
    N[Transient - new] -->|persist| M[Managed]
    D[Detached] -->|merge returns managed copy| M
    M -->|detach / clear / close| D
    M -->|remove| R[Removed]
    R -->|flush/commit| X[(Row deleted)]
    M -->|dirty checking and flush| DB[(SQL INSERT/UPDATE)]
~~~

A **managed** entity is tracked by Hibernate. A **detached** entity remains a valid Java object yet is no longer tracked by the old persistence context. **clear()** and **detach()** switch management status; they do not remove objects from memory if your code still holds references in a List, Map, queue, or singleton field.

### 3.2. What Else Does Hibernate Store Beyond Entities?

Depending on mappings and Hibernate mechanisms, a persistence context can retain:

- Managed entity instances indexed by entity key/ID.
- Entry/state metadata tracking entity status and version.
- Snapshots of loaded properties for dirty checking; certain read-only/enhancement settings can alter how tracking is stored.
- Collection wrappers and persistent collection snapshots.
- Proxies and metadata for initializing lazy associations.
- Pending actions for unflushed INSERT/UPDATE/DELETE operations.

Thus, an order with 10 lines, each referencing a product, can pull in far more objects and metadata than a standalone PurchaseOrder record. If code join-fetches multiple collections, the number of created/retained objects grows even faster.

## 4. Why Does a Long-Lived Session Grow Heap Usage?

Consider an import service written like this:

~~~java
@Service
public class BadOrderMaintenanceService {
    private final PurchaseOrderRepository orders;

    public BadOrderMaintenanceService(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void normalizeAll() {
        List<PurchaseOrder> all = orders.findAll();
        for (PurchaseOrder order : all) {
            order.normalizeStatus();
        }
    }
}
~~~

This example assumes the entity has a **normalizeStatus()** method. The problem is not the method name, but two behaviors:

1. **findAll()** loads the entire dataset into a huge List.
2. Entities are loaded in **the same persistence context** and can remain managed by Hibernate until the transaction ends.

In a 300,000-order batch, the application can simultaneously retain the Java List, hundreds of thousands of entities, snapshots, collections/proxies, and the action queue. Toward the end, dirty checking and flushing must process a massive amount of state. Heap grows, GC runs constantly, and the transaction drags on.

### 4.1. Replacing `findAll` with Individual Queries Still Inside the Same Session

A variation that looks improved on the surface:

~~~java
@Transactional
public void normalizeAll() {
    for (long id = 1; id <= 300_000; id++) {
        PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);
        if (order != null) {
            order.normalizeStatus();
        }
    }
}
~~~

This snippet avoids holding a 300,000-element List. Yet **every found entity can still enter the persistence context**. Without clearing/detaching or ending the context, managed state keeps accumulating. Additionally, the code fires huge numbers of per-ID queries and handles missing/gapped IDs poorly.

Reducing the number of objects held by **one Java variable** does not necessarily reduce the objects retained by **Hibernate**.

### 4.2. The Cost Is Not Just Memory

| Symptom | Common Mechanism | Consequence |
|---|---|---|
| Heap grows steadily | Entities, loaded-state, collections, action queue accumulate | GC pressure, OutOfMemoryError |
| Flush gets slower | Many entities/collections must be checked and synced | Commit latency increases |
| Overly long transaction | Single transaction holds hundreds of thousands of changes | Long locks, huge log/WAL, costly rollback |
| Unexpected SQL | Lazy associations or auto-flush | High statement count, N+1 |
| Stale data | Managed objects reused in a long-lived PC | Logic relies on outdated state |
| Failure at end of batch | Constraints, deadlocks, lock timeouts detected late | Massive amount of work must roll back |

Each cause has a different fix: **clear()** can reduce managed entity counts, yet does not shorten a transaction; splitting transactions bounds transaction duration, yet fails to help if outside code still holds the entire List in memory.

## 5. Flush, Clear, Detach, Refresh, and Close: Different Effects

Hibernate/JPA provides several operations. They are not interchangeable synonyms:

| Operation | Primary Effect | Writes Pending SQL? | Removes Entity from Persistence Context? |
|---|---|---|---|
| **flush()** | Synchronizes current state into SQL within transaction | Yes, when writable changes exist | **No** |
| **clear()** | Detaches all entities in persistence context | **Does not auto-flush** | **Yes**, for all managed entities |
| **detach(entity)** / Hibernate **evict(entity)** | Stops managing one specific entity | Does not auto-flush | **Yes**, only the specified entity |
| **refresh(entity)** | Reloads state from DB into managed entity | Does not mean commit; may interact with flush mode | **No** |
| **close()** | Closes EntityManager/Session; ends management scope | Not a commit operation | Context ends; old objects are no longer managed there |
| **commit()** | Completes transaction after proper sync | Typically flushes before commit | Does not necessarily close an extended Session |

**Two most dangerous confusions:**

- Calling **flush()** repeatedly without **clear()**: entities stay managed and keep occupying heap.
- Calling **clear()** while unflushed changes remain: unsynchronized pending state can be lost, depending on operation state and earlier flushes.

### 5.1. Flush Does Not Mean Commit

~~~java
entityManager.persist(order);
entityManager.flush(); // SQL INSERT may have executed; transaction is still open.
// If the transaction rolls back afterward, flushed data is rolled back.
~~~

Flush causes Hibernate to send SQL needed to synchronize state with the database **within the current transaction**. Seeing an INSERT in the logs does not mean data is committed and readable from other transactions.

### 5.2. Clear Does Not Mean Deleting DB Data

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
order.changeNote("reconciled");
em.clear(); // Without flushing first, Hibernate no longer tracks this change.
~~~

After clear, **order** remains a Java object, yet detached. Subsequent edits are not automatically saved by Hibernate. When wanting to release state after writing, the usual order is:

~~~java
em.flush();  // SQL sent within transaction.
em.clear();  // Release persistence context managed state.
~~~

**Do not use clear merely as a RAM-freeing trick while forgetting changes needing saving.** Within a large transaction, flush+clear reduces what the context holds, yet the transaction stays open and can still hold DB locks/state for a long time.

### 5.3. Detach or Evict When Dropping Only One Entity

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.detach(order);

order.changeNote("not auto-written");
~~~

Sometimes you need to keep other entities in the context while stopping tracking a read-only object. **detach()** (JPA) or **Session.evict()** (Hibernate) can help. Still, association/cascade detach rules and already-loaded object graphs must be understood properly; detaching a parent does not guarantee every related object/collection stops being managed.

### 5.4. Refresh to Reload Fresh DB Data

~~~java
PurchaseOrder order = em.find(PurchaseOrder.class, orderId);
em.refresh(order); // Requests re-reading current state from DB.
~~~

**refresh()** differs from clear: it keeps the object managed and reloads mapped values, potentially **overwriting unsaved local changes**. It does not bypass transaction isolation limits: inside a REPEATABLE READ transaction, the DB snapshot may remain the old snapshot per database rules, even when refresh is called.

When only needing the latest updated value after another transaction, it is usually better to **end the current transaction/use case and open a new persistence context/transaction**, rather than keeping a Session alive long-term and refreshing hundreds of entities.

## 6. Practical Rule: Short Transactions, One Persistence Context per Batch

For large imports/migrations/maintenance jobs, an easily controlled strategy is:

1. Read a bounded batch via pagination/keyset.
2. Open a transaction to process that batch.
3. Load/edit required entities, commit the batch.
4. Let the batch's persistence context end.
5. Continue to the next batch with a new transaction.

~~~mermaid
flowchart TD
    A[Start job] --> B[Fetch first batch by ID]
    B --> C{Records left?}
    C -->|No| H[Finish job]
    C -->|Yes| D[Transaction: process batch]
    D --> E[Flush / commit]
    E --> F[Close batch persistence context]
    F --> G[Save lastId checkpoint]
    G --> B
~~~

Advantages:

- Managed entity count at any instant stays bounded near the batch size (aside from lazy/fetched relationships and other references).
- Each transaction is smaller, making locks/rollbacks easier to manage.
- Checkpoints allow resuming the job if one batch fails.
- Prevents a Session from staying open for hours.

**Trade-off:** the job no longer has a single atomic transaction for all records. Earlier committed batches do not auto-roll back when a later batch fails. Cross-batch consistency requires checkpoints, idempotency, retries, and an appropriate workflow.

### 6.1. Repository Reading by Keyset ID

~~~java
package com.example.shop.persistence;

import com.example.shop.domain.PurchaseOrder;
import java.util.List;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;

public interface PurchaseOrderRepository
        extends JpaRepository<PurchaseOrder, Long> {

    List<PurchaseOrder> findByIdGreaterThanOrderByIdAsc(
        Long lastId,
        Pageable pageable
    );
}
~~~

Querying by **id > lastId ORDER BY id** avoids growing OFFSET costs and does not assume contiguous IDs. A unique/stable key is needed for ordering. If business data changes concurrently, define selection conditions (e.g., cutoff time or status) explicitly; keyset only solves part of pagination.

### 6.2. Service Processing Exactly One Batch

~~~java
package com.example.shop.application;

import com.example.shop.domain.PurchaseOrder;
import com.example.shop.persistence.PurchaseOrderRepository;
import java.util.List;
import org.springframework.data.domain.PageRequest;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderBatchWorker {
    private final PurchaseOrderRepository orders;

    public OrderBatchWorker(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public BatchResult processAfter(Long lastId, int batchSize) {
        if (batchSize < 1 || batchSize > 1_000) {
            throw new IllegalArgumentException("batchSize must be between 1..1000");
        }

        List<PurchaseOrder> batch =
            orders.findByIdGreaterThanOrderByIdAsc(
                lastId, PageRequest.of(0, batchSize));

        for (PurchaseOrder order : batch) {
            order.normalizeStatus();
        }

        Long nextId = batch.isEmpty()
            ? lastId
            : batch.get(batch.size() - 1).getId();

        return new BatchResult(batch.size(), nextId);
        // Transaction commits after method returns successfully.
    }

    public record BatchResult(int count, Long lastId) {}
}
~~~

This example assumes **PurchaseOrder.normalizeStatus()** is a business method with proper checks and that the operation is safely repeatable. Each batch loads at most `batchSize` root entities; if `normalizeStatus` touches large collections or association graphs, further bound the fetch plan.

### 6.3. Orchestrator Outside the Transaction

~~~java
package com.example.shop.application;

import org.springframework.stereotype.Component;

@Component
public class OrderMaintenanceJob {
    private final OrderBatchWorker worker;

    public OrderMaintenanceJob(OrderBatchWorker worker) {
        this.worker = worker;
    }

    public void run() {
        Long lastId = 0L;
        while (true) {
            OrderBatchWorker.BatchResult result =
                worker.processAfter(lastId, 200);

            if (result.count() == 0) {
                break;
            }

            lastId = result.lastId();
            // Write durable checkpoint if job needs resume capability.
        }
    }
}
~~~

**Why split into two Spring beans?** Because proxy-based **@Transactional** in Spring only applies when calls pass through the proxy. If a method in the same class directly calls another method on itself (self-invocation), the transaction annotation on the callee may not apply as imagined.

In this structure, **OrderMaintenanceJob.run()** does not open a huge transaction; each call to **OrderBatchWorker.processAfter()** through the Spring bean gets its own transaction and ends after the batch. With standard transaction manager setup, the batch's transaction-bound EntityManager/Session is released once the transaction finishes.

Do not place **@Transactional** on `run()` if the goal is one transaction per batch: an outer transaction removes the short boundary and can force operations into the same context/transaction unexpectedly.

### 6.4. Choosing Batch Size

There is no single optimal number. A batch of 50–500 root entities is a typical starting point for testing, though if each root has many relationships a smaller number may be needed; very simple operations can go higher. Measure:

- Remaining heap after each batch and after GC.
- SQL counts, row counts, and latency.
- Commit/flush duration.
- Locks, network, and connection pool behavior.
- Actual entity graph size, not merely the root List size.

Do not raise `batchSize` just to make fewer repository calls. Excessively large batches cause the context and transaction to bloat again.

## 7. Batch Flush + Clear in One Transaction: When Is It Useful?

Sometimes business rules mandate all-or-nothing processing in one transaction, or the framework hands you a fixed Session. Then you can **periodically flush then clear**:

~~~java
@Transactional
public void importWithinOneTransaction(List<OrderInput> source) {
    int count = 0;

    for (OrderInput input : source) {
        PurchaseOrder order = PurchaseOrder.from(input);
        entityManager.persist(order);

        if (++count % 100 == 0) {
            entityManager.flush();
            entityManager.clear();
        }
    }

    entityManager.flush();
    entityManager.clear();
}
~~~

The example assumes **OrderInput**, **PurchaseOrder.from(input)**, and **entityManager** are defined in the application. This is an illustrative structure, not standalone runnable code. For very large datasets, **source** itself should not be a List holding the whole dataset; use a streaming or chunked reader.

**Advantage:** the context does not hold every processed entity. **Limitations:**

- The entire loop remains in one transaction; locks, WAL/undo, and rollback cost can still grow large.
- After clear, earlier objects are detached; further edits are not auto-saved.
- If later steps need an earlier entity as managed, reload it or redesign.
- Object graph size and ActionQueue within each chunk still need monitoring.
- For statements depending on IDs/relationships, understand persist/flush order and constraints.

For multi-hour imports, **per-batch transactions** are usually a more resilient design. Use flush+clear in one transaction only when atomicity is strictly required and the transaction cost is acceptable.

### 7.1. JDBC Batching Is a Different Concern

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true
~~~

**hibernate.jdbc.batch_size** groups compatible JDBC statements when Hibernate flushes, cutting round trips in suitable cases. It **does not limit how many managed entities sit in the persistence context**. With IDENTITY ID generation, batch inserts may be restricted because Hibernate needs IDs immediately.

Keep three concepts separate:

- **Processing page/batch:** bounds how many records the application handles at once.
- **JDBC batch:** groups compatible SQL for efficient transmission.
- **flush + clear:** synchronizes and then clears managed state.

They can work together, yet do not replace one another.

## 8. When Only Reading Data: Projections, Read-Only, and Streaming

If a job exports CSV/JSON reports **without modifying entities**, loading each PurchaseOrder as managed is unnecessary.

### 8.1. DTO Projections Reduce Managed State

~~~java
public record OrderExportRow(Long id, Long customerId, String status) {}
~~~

~~~java
@Query("""
    select new com.example.shop.application.OrderExportRow(
        o.id, o.customerId, o.status
    )
    from PurchaseOrder o
    where o.id > :afterId
    order by o.id
    """)
List<OrderExportRow> findExportRowsAfter(
    @Param("afterId") Long afterId,
    Pageable pageable
);
~~~

This illustrates a repository query method where PurchaseOrder has matching **id**, **customerId**, and **status** fields (if the actual entity has a Customer association, the query should use **o.customer.id** instead of `o.customerId`). DTO projections avoid turning every row into a managed PurchaseOrder, usually saving memory and dirty-checking overhead.

Pair DTOs with keyset/paging to cap the List size allocated in memory. Even with DTOs, **a List of millions of items can still trigger OutOfMemoryError**.

### 8.2. Reading Read-Only Entities

Spring:

~~~java
@Transactional(readOnly = true)
public List<PurchaseOrder> findRecent() {
    return repository.findTop100ByOrderByIdDesc();
}
~~~

**readOnly = true** is a transaction hint and policy; Hibernate/Spring can optimize flush modes and read-only entity state depending on configuration. It **does not turn a long-lived Session into one with automatic eviction**, nor does it block all write forms in every database. Entities loaded into the persistence context can still be retained until the context ends.

Hibernate also has **Session.setDefaultReadOnly(true)** and query read-only hints for certain use cases; in read-only mode, Hibernate can shrink or skip retaining dirty-checking snapshots for corresponding entities. Yet you must track which objects loaded before changing the flag and how read-only entity updates behave. For pure-read reports, **DTO projection + batching** is still usually simpler.

### 8.3. Stream/Scroll Does Not Automatically Prevent Cache Growth

Hibernate and Spring Data JPA support reading results via streams/cursors:

~~~java
@Query("select o from PurchaseOrder o order by o.id")
Stream<PurchaseOrder> streamAll();
~~~

And the stream must be closed after use:

~~~java
@Transactional(readOnly = true)
public void export() {
    try (Stream<PurchaseOrder> stream = repository.streamAll()) {
        stream.forEach(this::writeRow);
    }
}
~~~

The example assumes the class has **repository** and **writeRow**. The stream must be consumed while the transaction/EntityManager stays open and then closed; the JDBC driver can hold a cursor/connection while reading. Server-side streaming depends on driver, fetch size, auto-commit, and configuration.

Crucially: **Stream<ENTITY> can still put entities into the persistence context**. If a stream iterates over hundreds of thousands of rows without managing state, memory can still climb. Therefore, for large datasets consider:

- Streaming **DTOs/scalars** instead of entities if only exporting data.
- Reading page by page with keyset and letting the transaction/context end after each page.
- Streaming through advanced APIs with controlled fetch size and state release.
- Using **StatelessSession** for independent operations when a persistence context is not needed.

Avoid opening a stream and returning it out to an HTTP controller after the transaction ends: lazy loading/cursors can fail; keeping a transaction open across a large HTTP download also needs lock, timeout, and system-load evaluation.

## 9. `StatelessSession`: An Advanced Option for Batching

Hibernate provides **StatelessSession**, differing from a normal Session:

| Characteristic | Normal Session | StatelessSession |
|---|---|---|
| First-level cache / identity map | Yes | Not in the stateful model |
| Automatic dirty checking | Yes for managed entities | Not via standard stateful tracking |
| Field changes auto-flushed | Yes, per transaction/flush | No; explicit operations required |
| Entity graph cascades like normal Session | Yes per mapping | No traditional stateful Session cascade behavior |
| Collection wrappers/persistent graph | Yes | Does not manage collections in stateful fashion |
| Suitable for rich business aggregates | Yes | Requires caution |
| Suitable for high-volume explicit operations | Yes, with context management | Can fit well |

Conceptual example:

~~~java
try (var session = sessionFactory.openStatelessSession()) {
    var tx = session.beginTransaction();
    try {
        PurchaseOrder order = session.get(PurchaseOrder.class, orderId);
        order.normalizeStatus();
        session.update(order); // Explicit, does not rely on dirty checking.
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
~~~

This is a Hibernate API example, not portable JPA. How the session interacts with SQL, batching, lifecycles, caching, and advanced features can vary between Hibernate versions, so read documentation for your exact version and test before broad adoption.

StatelessSession **is not suitable as an unconditional drop-in replacement for normal Sessions**:

- Cascade/orphan-removal logic and collection mutations do not behave like a managed graph.
- Reading the same row twice can produce independent objects without persistence-context identity guarantees.
- Business methods relying on lazy associations or entity lifecycle callbacks must be redesigned.
- If optimistic locking exists, understand version handling on explicit operations.

It is useful when a job processes independent records with explicit SQL/actions and needs to avoid persistence context accumulation.

## 10. Stale Data: Two Sessions, One Row

Suppose the database initially holds:

~~~text
purchase_orders:
id = 51
status = DRAFT
version = 0
~~~

Sequence:

~~~mermaid
sequenceDiagram
    participant A as Session A
    participant DB as Database
    participant B as Session B
    A->>DB: SELECT order #51
    DB-->>A: status=DRAFT, version=0
    Note over A: Order #51 kept managed
    B->>DB: SELECT order #51
    DB-->>B: status=DRAFT
    B->>DB: UPDATE status=CONFIRMED, version=1
    B->>DB: COMMIT
    Note over DB: Database is now CONFIRMED
    A->>A: find(Order, 51) again
    Note over A: May reuse old managed object DRAFT
    A->>DB: refresh or new transaction/context
    DB-->>A: CONFIRMED per appropriate isolation
~~~

Session A can still return **DRAFT** because Order #51 already sits in its persistence context. The first-level cache takes precedence for calls like **find()** to maintain consistent identity and state within the unit of work.

### 10.1. Re-Querying Does Not Always Mean Refreshing Entities

A JPQL query:

~~~java
List<PurchaseOrder> result = em.createQuery(
    "select o from PurchaseOrder o where o.id = :id",
    PurchaseOrder.class
).setParameter("id", 51L).getResultList();
~~~

can send a SELECT to the database, yet an entity with that ID that is **already managed** can be reused without overwriting all held fields. Outcomes depend on query, flush mode, and context state; do not assume "there is a SQL SELECT in the logs so the object has the newest values".

That is a crucial trait whenever developers keep an EntityManager across multiple requests or transactions.

### 10.2. Two Different Causes of Stale Data

| Cause | Example | Remedy |
|---|---|---|
| **Stale state in persistence context** | Second `find` returns previously loaded Order instance | End context, clear/detach then reload, or refresh appropriately |
| **Transaction isolation retains old DB snapshot** | REPEATABLE READ transaction does not see another transaction's commit | End transaction/change boundaries or review isolation policy |

Even after clearing the persistence context, a running REPEATABLE READ transaction can continue seeing the old DB snapshot. Conversely, under READ COMMITTED, a new query can observe the latest committed data **at the statement level**, while the persistence context can still return an already-managed object. Never conflate these two layers.

**A new Session does not guarantee "absolute real-time data"** if the system has replica lag, a stale second-level cache from out-of-band writers, differing transaction isolation, or data changing again right after reading. Define consistency requirements for each use case.

## 11. Three Ways to Handle Stale State: New Scope, Refresh, Clear

### 11.1. Prefer Short Unit-of-Work Boundaries

For standard APIs, the simplest way to avoid long-lived stale state is **not keeping Sessions alive long-term**. Each use case starts a transaction, reads required data, processes/writes, then closes the transaction and lets the context end.

~~~java
@Service
public class OrderQueryService {
    private final PurchaseOrderRepository repository;

    public OrderQueryService(PurchaseOrderRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public OrderStatus getStatus(Long id) {
        PurchaseOrder order = repository.findById(id)
            .orElseThrow(() -> new IllegalArgumentException("Order not found"));
        return order.getStatus();
    }
}
~~~

This example returns an enum/DTO outside the transaction rather than returning a raw managed entity. When a new request uses a fresh transaction-bound persistence context, it does not reuse managed entities from the prior request via the first-level cache.

### 11.2. Refresh When You Truly Need to Re-read One Entity

~~~java
@Transactional
public OrderStatus reloadStatus(Long id) {
    PurchaseOrder order = em.find(PurchaseOrder.class, id);
    em.refresh(order);
    return order.getStatus();
}
~~~

Important conditions:

- The entity must be managed to refresh in standard usage.
- **refresh can overwrite unsaved local changes** on the entity.
- It can trigger extra SQL and pull in relationship states per mapping/cascade rules.
- Does not guarantee seeing external commits if transaction isolation still holds an old snapshot.

Do not call refresh after every find as a global "disable cache" workaround; doing so forfeits identity map benefits and adds redundant queries.

### 11.3. Clear to Reset State Within the Same EntityManager

~~~java
PurchaseOrder old = em.find(PurchaseOrder.class, id);
em.clear();
PurchaseOrder reloaded = em.find(PurchaseOrder.class, id);

System.out.println(old == reloaded); // false for two distinct objects
~~~

After clear, `old` is detached; `reloaded` is loaded as a fresh managed instance. Yet within a REPEATABLE READ transaction, both queries may still read the old SQL snapshot. And if code still uses the **old** variable after clear, it still holds stale in-memory data.

Calling **em.clear()** affects **every** managed entity in the context, which can strip dirty tracking from other parts of the use case. To drop only one entity, use detach; with multiple unflushed writes, handle pending changes before clearing.

## 12. Optimistic Locking Protects Against Overwrites, Not Automatically Refreshing Reads

One danger of long-lived Sessions is **overwriting newer state with stale data** (*lost update*). For instance, Session A reads DRAFT, Session B confirms the order to CONFIRMED, then Session A edits a note and flushes the whole Order state. Depending on mapping/updates, A risks updating based on outdated data.

Adding a version:

~~~java
@Entity
public class PurchaseOrder {
    @Id
    @GeneratedValue(strategy = GenerationType.IDENTITY)
    private Long id;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    private String note;

    @Version
    private long version;

    protected PurchaseOrder() {}

    public void changeNote(String newNote) {
        this.note = newNote;
    }
}
~~~

Hibernate can generate an update statement similar to:

~~~sql
UPDATE purchase_orders
SET note = ?, version = ?
WHERE id = ? AND version = ?;
~~~

If Session B already committed causing version to advance from 0 to 1, Session A updating with **WHERE version = 0** no longer matches the row, and Hibernate throws an optimistic locking failure. The application handles it by reporting the conflict or **re-reading state in a new transaction and retrying the use case after checking business rules**.

### 12.1. Version Is Not a Refresh Mechanism

Session A can keep **displaying stale DRAFT** until re-read/refreshed, even when using `@Version`. Version primarily prevents silent commits based on an outdated version; it **does not push DB changes into all open Sessions**.

### 12.2. Bulk JPQL/Native SQL Can Bypass `@Version`

~~~java
int changed = em.createQuery("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
    .setParameter("status", OrderStatus.CONFIRMED)
    .setParameter("id", orderId)
    .executeUpdate();
~~~

Bulk JPQL updates typically operate directly on the DB, **do not sync state of already-managed entities** in the persistence context, and do not automatically apply the same version/lifecycle event mechanics as entity dirty checking. If a use case requires versioning, design appropriate version queries/predicates or use entity-managed updates.

After a bulk update, **previously loaded** entities can remain stale. Do not assume that because SQL affected a row, the corresponding managed object updated its fields.

## 13. Bulk Updates, Native Queries, and Stale Persistence Contexts

A very common situation:

~~~java
@Transactional
public void markConfirmed(Long orderId) {
    PurchaseOrder loaded = em.find(PurchaseOrder.class, orderId);

    em.createQuery("""
        update PurchaseOrder o
        set o.status = :status
        where o.id = :id
        """)
        .setParameter("status", OrderStatus.CONFIRMED)
        .setParameter("id", orderId)
        .executeUpdate();

    // loaded.getStatus() may still be the pre-bulk-UPDATE value.
}
~~~

Solutions depending on use case:

1. **Do not use bulk updates** if editing just one managed entity; call business methods and let dirty checking flush.
2. After bulk updates, call **clear()** when no pending managed changes need preserving, then reload.
3. Call **refresh(entity)** if needing to sync a specific entity and mapping/isolation permits.
4. For broad bulk tasks, run DML in a **separate transaction/persistence context**, avoiding simultaneously holding a large managed graph under modification.

In Spring Data JPA:

~~~java
@Modifying(flushAutomatically = true, clearAutomatically = true)
@Query("""
    update PurchaseOrder o
    set o.status = :status
    where o.id = :id
    """)
int bulkChangeStatus(@Param("id") Long id,
                     @Param("status") OrderStatus status);
~~~

**flushAutomatically = true** requests flushing before running the query; **clearAutomatically = true** requests clearing the context afterward. This is useful yet should not be enabled mechanically: flushing other changes can emit SQL early, while clearing detaches every entity in the context, leaving subsequent Java operations unmanaged.

With native SQL from another process, the same situation occurs: the database changes while the existing Session does not know state needs updating. Database triggers can modify columns after INSERT/UPDATE; Hibernate needs matching generated mappings or refresh to reflect those values.

## 14. Open Session in View: Extending Scope Through the Web Layer

In web applications, **Open Session in View (OSIV)** or **Open EntityManager in View** keeps the EntityManager/Session open during request handling and view rendering/response serialization. One benefit is controllers/views can access lazy associations after the service transaction finishes.

However, OSIV has trade-offs:

- The persistence context lives longer than the service transaction scope.
- JSON serialization can accidentally initialize many lazy relationships, causing N+1 queries.
- Web-layer code can become a source of SQL unmeasured/uncontrolled in services.
- When view/response processing takes long, the Session stays open long; connection cost depends on connection acquisition/release and transaction settings, **not automatically holding one JDBC connection from start to finish of the request**.
- If multiple transactions or external DB operations happen within the same request, already-managed entities may not auto-reflect changes.

With Spring Boot, you can choose an explicit policy:

~~~yaml
spring:
  jpa:
    open-in-view: false
~~~

When disabling OSIV, construct response DTOs inside **@Transactional services** and fetch exact required data:

~~~java
@Transactional(readOnly = true)
public OrderDetailView getDetail(Long id) {
    PurchaseOrder order = repository.findDetailById(id)
        .orElseThrow(() -> new IllegalArgumentException("Order not found"));
    return new OrderDetailView(
        order.getId(),
        order.getStatus(),
        order.getItems().stream()
            .map(i -> new ItemView(i.getId(), i.getQuantity()))
            .toList()
    );
}
~~~

This snippet assumes **OrderDetailView**, **ItemView**, **findDetailById**, and the **items** association are defined appropriately. The goal is clarifying data-read boundaries; not turning all associations into EAGER.

**OSIV is not the only cause of long Sessions.** Sessions can also stay open long due to:

- Manually created EntityManagers left unclosed.
- Conversation-scoped/extended persistence contexts.
- `@Transactional` wrapping a very long background job.
- Application layers storing an EntityManager or managed entity graph in a singleton field.
- Unclosed streams/cursors.

Turning off OSIV while still holding manual EntityManagers open for hours leaves the problem unsolved.

## 15. Sessions Are Not Thread-Safe and Must Not Live in Singletons

**Hibernate Session/EntityManager is not designed for concurrent use across threads.** SessionFactory/EntityManagerFactory can be shared; normal Sessions cannot.

Wrong example:

~~~java
@Component
public class UnsafeSessionHolder {
    private final Session session;

    public UnsafeSessionHolder(SessionFactory factory) {
        this.session = factory.openSession();
    }

    public PurchaseOrder load(Long id) {
        return session.get(PurchaseOrder.class, id);
    }
}
~~~

If this is a Spring singleton, every request calls the same Session. Consequences can include:

- Race conditions on a non-thread-safe persistence context.
- Managed entities accumulating across requests.
- Stale data being reused.
- Tangled transaction/connection management and Session leaks.

Proper design injects **EntityManager** via Spring/JPA so the framework provides a proxy routing to the current transaction/request context, or opens a Session in a clean scope and closes it:

~~~java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        PurchaseOrder order = session.get(PurchaseOrder.class, orderId);
        // Short work inside transaction.
        tx.commit();
    } catch (RuntimeException ex) {
        tx.rollback();
        throw ex;
    }
}
~~~

This example uses native Hibernate APIs; with Spring Boot, **@Transactional** and dependency injection are usually more convenient and safer for standard services. When using async or thread pools, each task needs its own transaction/context; **do not pass an open Session to another thread**.

## 16. Extended Persistence Context: Exists for a Reason, Must Be Managed

JPA supports **extended persistence contexts** in certain stateful application environments, surviving across multiple transactions and tied to a business *conversation*. The goal might be letting a user edit a graph across multiple steps before committing.

This is a deliberate choice, not a default pattern for stateless REST APIs.

Risks as a conversation drags on:

- Loaded entities stay managed for long periods.
- Memory grows as each step loads more data.
- External data changes may not appear in the held graph.
- At final commit, version or constraint conflicts surface late.
- Requires managing conversation timeouts, rollback/cancellation, and entity count limits.

For multi-step workflows like checkout, many systems save **DTOs/draft state** (or dedicated draft records) instead of holding one Session and managed graph from the first HTTP call to the last. Each step reads/writes in a short transaction using **@Version** and validation rules before confirming.

If genuinely using an extended context, define refresh/merge, conflict resolution, and memory-budget strategies; do not treat it as "a Session allowed to live forever".

## 17. Monitoring: Distinguishing Memory Leaks from Large Working Sets

Do not guess solely from "heap grew". A batch run can allocate many temporary objects and free them normally after GC. A Session retaining managed objects only creates a sustained leak when objects are no longer needed yet remain held by the context.

### 17.1. Signals to Monitor

| Signal | Question to Answer |
|---|---|
| Used heap after full GC or across batches | Does the working set keep growing or stabilize? |
| GC pause/time and allocation rate | Is there excessive object allocation/retention pressure? |
| Entity load count in Hibernate Statistics | How many managed entities does each batch create? |
| Flush/commit duration | Does it grow with total entities processed in one context? |
| Prepared statement count | Are there N+1s or excessive per-ID queries? |
| Rows read and fetch size | Is data bounded incrementally? |
| DB transaction age, lock waits | Are long transactions holding DB resources? |
| Connection pool active/awaiting | Are connections/cursors held too long? |

Do not deduce "the session holds N entities" solely from **getEntityLoadCount()**: Statistics are cumulative counters, not live counts of currently managed entities. They gauge load volume, whereas identifying retaining references requires inspecting heap, session scopes, and object graphs.

### 17.2. Hibernate Statistics

~~~yaml
spring:
  jpa:
    properties:
      hibernate:
        generate_statistics: true

logging:
  level:
    org.hibernate.SQL: DEBUG
~~~

Reading statistics:

~~~java
import jakarta.persistence.EntityManagerFactory;
import org.hibernate.SessionFactory;
import org.hibernate.stat.Statistics;

SessionFactory sessionFactory = emf.unwrap(SessionFactory.class);
Statistics stats = sessionFactory.getStatistics();

long loads = stats.getEntityLoadCount();
long statements = stats.getPrepareStatementCount();
long flushes = stats.getFlushCount();
long updates = stats.getEntityUpdateCount();
~~~

This example assumes **emf** is an available EntityManagerFactory. Counters belong to **SessionFactory**, accumulating since startup or last clear; multiple requests/batches increment them concurrently. They do not directly answer "who retains the heap" or "which row is stale".

In isolated tests, compare metrics before/after a batch. Do not call **Statistics.clear()** from a production request as it resets application-wide metrics.

### 17.3. SQL Logs and Heap Inspection

Locally with Hibernate 6:

~~~yaml
logging:
  level:
    org.hibernate.SQL: DEBUG
    org.hibernate.orm.jdbc.bind: TRACE
~~~

The bind logger can expose personal info, so enable it only under security policies and for appropriate durations. SQL logs help spot:

- Hundreds of thousands of **SELECT by ID** queries instead of batched queries.
- N+1 queries from loading OrderItem/Product.
- Many pending UPDATE/INSERT statements executing at job-end flush.
- Whether re-reading Order via `find()` fires SQL or reuses a managed object.

For memory, use Java Flight Recorder, VisualVM, heap histograms, or heap dumps in authorized environments to inspect retained objects and reference paths. Heap dumps can contain sensitive user data; manage access and storage carefully. **Do not label something a memory leak** if heap rises temporarily and returns to baseline after GC.

## 18. Testing Stale Data and Memory Growth Scenarios

### 18.1. Testing the Identity Map in One Context

~~~java
@Transactional
public void showIdentity(Long id) {
    PurchaseOrder a = em.find(PurchaseOrder.class, id);
    PurchaseOrder b = em.find(PurchaseOrder.class, id);

    if (a != b) {
        throw new AssertionError("Same persistence context must have consistent identity");
    }
}
~~~

Watch SQL logs to see that the second `find` typically needs no SELECT if the entity is already managed. This proves the first-level cache is active.

### 18.2. Testing Stale State with Two Contexts

Create two separate EntityManagers from the same EntityManagerFactory and run explicit transactions:

1. **EM A**: start transaction, read Order #51 as DRAFT.
2. **EM B**: in another transaction, change Order #51 to CONFIRMED and commit.
3. **EM A**: read again via **find()** and compare the managed object/state.
4. **EM A**: try **refresh()** and observe state under current isolation level.
5. End A's transaction/context, open a new **EM C**, and read Order #51.

Under PostgreSQL READ COMMITTED, refresh or a new context generally sees B's commit at the start of a new statement; under REPEATABLE READ, transaction A still sees the old snapshot. Actually configure the intended isolation and avoid letting test auto-rollbacks mask results.

### 18.3. Testing Bulk Updates

Within the same persistence context:

1. `find` Order #51, record status on the Java object.
2. Run a JPQL bulk UPDATE to change status.
3. Read status from the managed object and from SQL/database.
4. Call clear or refresh appropriately and observe again.

Goal: demonstrate that bulk DML does not auto-hydrate managed entities.

### 18.4. Testing Flush + Clear on a Batch

Create a representative dataset, e.g., 50,000 orders (no need to generate data inside the lesson). Run variants on a test schema:

| Variant | Approach | What to Observe |
|---|---|---|
| A | Single transaction, load all entities, commit at end | Heap, entity load count, final flush time |
| B | Batches of 200 or 500 entities, separate transaction per batch | Mid-batch heap, commit latency, total duration |
| C | Single transaction with flush+clear every 200 entities | Heap drops, yet transaction/locks remain long |
| D | Keyset DTO projection for export report | Fewer managed entities; still bound DTO list size |

Measurements must be taken by the learner rather than guessing exact megabytes or milliseconds for all systems. What matters is **comparing the same workload** and explaining differences from persistence context lifecycles.

## 19. Subtle Cases Often Missed

### 19.1. OutOfMemoryError Even After Calling `clear`

Code might still keep a List of all entities:

~~~java
List<PurchaseOrder> all = repository.findAll();
em.clear();
// all still holds the Java objects; heap is not freed.
~~~

**clear()** only drops Hibernate's management references, not references inside **all**. Switch to paged/streamed DTO reading or drop references from application collections.

### 19.2. Paged Reads Yet One Transaction Still Retains Many Entities

~~~java
@Transactional
public void processPages() {
    for (int page = 0; page < 1_000; page++) {
        List<PurchaseOrder> chunk =
            repository.findAll(PageRequest.of(page, 200)).getContent();
        chunk.forEach(PurchaseOrder::normalizeStatus);
    }
}
~~~

Each List holds 200 rows, yet **one transaction/persistence context** can retain all loaded entities. Furthermore, large OFFSETs make queries progressively more expensive and dataset changes during paging can skip/duplicate rows. Use per-batch transactions or flush+clear, and consider keyset pagination.

### 19.3. Clearing After Updating Part of a Graph

If a managed Order has an unflushed OrderItem, a sudden clear can lose pending changes. If business logic later needs to keep editing that graph after clear, the object is detached. Modifying **order** expecting Hibernate to auto-save at commit will no longer work as before.

**Rule:** place clear at boundaries where a unit of work is complete and synchronized; never insert clear mid-way across invariants checked on the same managed graph.

### 19.4. Batches with Slow External APIs

Do not hold a transaction open while making multi-minute HTTP calls to external systems:

~~~java
@Transactional
public void synchronize(PurchaseOrder order) {
    externalApi.sendOrder(order); // Can time out or be slow.
    order.markSynchronized();
}
~~~

Consider patterns like outbox, queues, checkpoints/idempotency, or splitting reads and status writes into short transactions. Calling external APIs while holding locks/connections/transactions raises contention risk, and a transaction rollback cannot automatically undo already-sent HTTP side effects.

### 19.5. Retrying Optimistic Lock Errors in the Same Old Session

After an optimistic locking failure, the transaction is usually no longer suitable to continue. Do not patch the version or retry using the exact old managed entity in the same transaction. **Roll back, open a new transaction/persistence context, read current state, and decide whether to retry the whole use case** if business rules allow.

### 19.6. Prolonging Read-Only Transactions to "Keep Data Consistent"

A long read-only transaction can prevent certain inter-query changes depending on isolation level, yet can also pin DB snapshots long-term, increasing MVCC/vacuum pressure in PostgreSQL and affecting resources. Read-only does not mean zero operational cost. For large reports, determine what snapshot consistency is truly required and choose an appropriate export method.

## 20. Quick Diagnostic Table

| Symptom | Likely Cause | Resolution |
|---|---|---|
| Heap grows steadily in a large batch | Persistence context holds entities/snapshots/collections | Process in short-context batches; flush+clear when appropriate |
| Heap doesn't shrink despite `em.clear()` | Application List/Map/queue still holds object references | Drop references, switch to bounded paging/DTO/streaming |
| Job-end commit takes very long | Huge dirty-checking/action queue, long transaction | Batch transactions, bound entity graphs, inspect SQL |
| Second `find` with same ID fires no SELECT | First-level cache holds managed object | Expected semantics; open new context or refresh if fresh data needed |
| SELECT ran yet entity fields stayed stale | Managed instance was reused | Refresh/clear at boundaries; check isolation |
| Updated data lost after clear | Cleared before flushing; entities detached | Flush before clear, or avoid clearing mid-use-case |
| Still stale after refresh | Transaction snapshot/replica lag or different data source | Check isolation, new transaction, DB read path |
| Update hits `OptimisticLockException` | DB version changed, local entity stale | Roll back, reload in new transaction, handle conflict |
| Bulk update succeeds yet Java keeps old status | Bulk DML bypassed managed state | Flush/clear or refresh as appropriate |
| Many SQL statements serializing response | OSIV/lazy loading or N+1 | Build DTOs in service, proper fetch plans, consider disabling OSIV |
| Stream reads long and holds connection | Unclosed cursor/transaction | Close stream, use paging/short transactions |
| Session corrupts under concurrent requests | Shared Session across threads | Share only SessionFactory; dedicated context per task |
| JDBC batch enabled yet RAM still climbs | JDBC batching does not evict entities | Manage persistence context independently |
| `@Transactional` has no effect | Self-invocation or non-proxied bean | Separate service/worker bean or explicit transaction management |

## 21. End-of-Lesson Lab

Build a small Spring Boot + Hibernate + PostgreSQL application with **customers**, **purchase_orders**, **order_items**, and **products** tables. Design PurchaseOrder with **@Version**, **status**, **note**, and a LAZY relationship to OrderItem. Perform:

**Part A — Memory**

1. Seed tens of thousands of orders and line items in a test database.
2. Write a version processing everything in one transaction with `findAll()`; record heap/SQL/flush time.
3. Write a version reading 200 orders per batch, one transaction per batch; use ID-based keyset pagination.
4. Try a single transaction calling flush+clear every 200 entities; explain lock/rollback trade-offs.
5. Replace full-entity queries with DTO projections for an export-only job.
6. Compare post-GC heap, transaction age, and total execution time; do not compare statement counts alone.

**Part B — Stale Data**

1. Open EM A and read Order #51.
2. Use EM B to update, commit, and advance version.
3. Call **find()** again through EM A, then try **refresh()** and a new transaction.
4. Repeat the test under READ COMMITTED and REPEATABLE READ isolation if your environment supports it.
5. Run a bulk JPQL update inside a context that already loaded Order, proving managed entities can turn stale.
6. Attempt editing the stale Order with `@Version` and observe the optimistic locking conflict.

**Part C — Application Boundaries**

1. Disable **spring.jpa.open-in-view**, write a service returning an order-detail DTO.
2. Put job orchestrator and worker in two beans, verifying each batch gets its own transaction.
3. Try querying via stream, ensuring transaction/cursor closure; observe why streaming entities still needs context management.
4. Discuss separating external API calls from DB transactions using queues/outbox or checkpoints.

Target outcome is being able to prove via SQL, DB data, logs, and memory metrics:

- **Managed entities are not freed just because local variables go out of scope.**
- **Flush does not clear; clear does not commit.**
- **Long-lived Sessions can hold stale state even after other transactions update the DB.**
- **`@Version` prevents lost updates but does not turn a Session into an always-fresh data source.**
- **Short transactions/contexts and bounded batch processing are the safe default for large workloads.**

## 22. Final Design Principles

A Session is a **unit of work**, not a long-term store for every object in the application. Hibernate maintains the persistence context to guarantee identity, lazy loading, and dirty checking **within a useful scope**; when that scope lacks a clear end, two risks emerge:

1. **Memory growth:** the context keeps referencing entities, snapshots, collections, proxies, and pending actions. Fix it by bounding work volume, ending transactions/contexts, or intentionally flushing+clearing/detaching.
2. **Stale data:** the context keeps returning previously loaded managed instances. Fix it by setting proper transaction/persistence context boundaries, using refresh/clear when truly needed, and protecting concurrent updates with versions/locks per business rules.

Do not treat symptoms by arbitrarily bumping heap size, turning on JDBC batching, or calling refresh everywhere. Start by asking: **Who creates this Session, how many entities does it manage, where does it end, and how fresh does the data inside it need to be?**

When you answer those questions clearly, you can use Hibernate ORM effectively in both small HTTP requests and jobs processing millions of records, keeping data consistent without turning the persistence context into an uncontrollable long-lived state store.
