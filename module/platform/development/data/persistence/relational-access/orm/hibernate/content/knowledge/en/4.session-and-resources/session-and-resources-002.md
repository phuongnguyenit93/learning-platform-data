# Hibernate `Session` Is Not Thread-Safe and How to Choose Its Lifetime Scope

In Hibernate ORM, `Session` is the entry point for reading, creating, modifying, and deleting entities. It also manages the **persistence context** (the memory tracking entities), pending changes awaiting synchronization, and related JDBC operations. Therefore, the lifecycle of a `Session` must align with a clearly bounded **unit of work**. A common design mistake is storing a `Session` in a singleton, sharing it across multiple requests, or passing it into tasks running in parallel.

The foundational rule of this lesson: **a `Session` is not thread-safe; a single `Session` must be used sequentially within an explicitly managed unit of work.** `SessionFactory`, by contrast, is designed to be reused across threads. This document uses Hibernate ORM 6.x terminology; the corresponding concepts apply to `jakarta.persistence.EntityManager`, though how a framework manages resources may vary depending on integration.

## 1. Distinguishing `SessionFactory`, `Session`, Transaction, and Persistence Context

| Concept | Role | Typical Lifecycle | Concurrent use across threads? |
| --- | --- | --- | --- |
| `SessionFactory` | Holds configuration and compiled mapping model; creates `Session`; manages shared services | Initialized once per persistence unit/configuration, closed on application shutdown | **Yes**; designed to be shared |
| `Session` | Provides ORM operations, manages a persistence context, and coordinates DB synchronization | One unit of work, usually corresponding to one business transaction | **No**; must not be used concurrently |
| Persistence context | Holds managed entities, identity map, snapshots/state for dirty checking | Tied to a specific `Session`/`EntityManager` | **No**; inherits the session's constraint |
| Transaction | Defines commit/rollback boundaries so data operations are consistent | One business operation or part of it | Must not be assumed freely transferable across threads |
| JDBC connection | Physical connection to the DB, usually supplied by a pool; Hibernate acquires and releases per connection handling policy | May be shorter than or differ from `Session` lifecycle | Do not infer shareability just because the DB driver supports connections |

A `Session` can span multiple transactions in certain specialized models; conversely, opening a `Session` **does not automatically** start a transaction. Hence these concepts must not be treated as identical. In typical web applications, **using a business transaction as the default boundary for a persistence context** is an easy-to-understand and maintainable choice.

```mermaid
flowchart TD
    SF[Shared SessionFactory] --> S1[Session for request A]
    SF --> S2[Session for request B]
    SF --> S3[Session for background task C]
    S1 --> P1[Persistence context A]
    S2 --> P2[Persistence context B]
    S3 --> P3[Persistence context C]
    P1 --> DB[(Database via JDBC/pool)]
    P2 --> DB
    P3 --> DB
```

The diagram shows **three independent `Session` instances**, even though they originate from one `SessionFactory`. Session A and B can read the same data row while holding **two different managed objects and two separate sets of tracked state**. Synchronizing consistency between them is a matter of database and ORM transactions, isolation, and optimistic/pessimistic locking; it does not turn a session into a cross-thread coordination tool.

## 2. Why Is `Session` Not Thread-Safe?

### 2.1. Session Holds Mutable State

`Session` is not merely a wrapper around `Connection` or a stateless DAO object. Hibernate manages several mutable structures during its usage:

- **First-level cache/identity map:** within the same persistence context, the same entity key normally maps to the same managed Java object.
- **Entity entries and snapshots:** record the state needed to perform dirty checking, optimistic locking, and data updates.
- **Action queue:** the set/order of insert, update, and delete actions executed during flush.
- **Collection state:** tracks managed collections, lazy initialization, and association modifications.
- **Query execution and JDBC resources:** participates in loading data, binding parameters, flushing, and coordinating work within a transaction.

These structures are optimized for a workflow where **one thread accesses them at a time under a sequential usage model**, with no synchronization guarantees for two threads operating together.

For example, two threads fetching an entity from the same `Session` and modifying different fields are not two independent transactions. They are mutating **the same managed entity and the same persistence context**. Hibernate may not observe the sequence of changes in the way the programmer expects; flushing or loading a lazy association may interfere with the other thread's mutations.

### 2.2. Observable Consequences

When sharing a `Session` across multiple threads, a program may encounter:

- `flush()`/`clear()` calls on one thread affecting entities currently being processed by another thread.
- Entities and collections being modified while Hibernate iterates over state to synchronize with the database.
- Lazy loading mechanisms or JDBC statements colliding over resource state.
- One thread calling `commit()`, `rollback()`, or `close()` causing another thread to fail mid-operation.
- Unpredictable business results or bugs that only surface under high load; an explicit "Session used concurrently" exception is not guaranteed.

**The root issue cannot be fixed by adding `synchronized` onto a few repository calls.** Even if locking serializes certain operations, transaction lifecycles, entity ownership, lazy loading, closing, and accompanying resources remain difficult to manage. The practical solution is to **separate `Session`/transaction for each independent task**, and only exchange clearly bounded data.

### 2.3. Sharing Entities Differs from Sharing `Session`

Even when each thread uses its own session, multiple threads mutating **the same mutable entity object** on the heap still must be controlled like any non-thread-safe Java object. It is best for each task to load and manage entities inside its own persistence context. If results must be passed between threads, prefer **IDs, immutable DTOs, or commands/events** and let the receiving task fetch data in its own transaction.

## 3. Anti-Pattern: Holding `Session` in a Singleton

Incorrect example:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;

public class OrderService {
    // WRONG: one Session shared across all requests calling this service.
    private final Session session;

    public OrderService(SessionFactory sessionFactory) {
        this.session = sessionFactory.openSession();
    }

    public PurchaseOrder find(Long id) {
        return session.get(PurchaseOrder.class, id);
    }
}
```

In an application handling many requests, services are normally shared. Consequently, multiple threads can call `find()` concurrently on the **same** session. The session also risks living too long, accumulating managed entities, retaining stale data, and making timely resource closure difficult.

The right approach with the native Hibernate API is to keep a **shared `SessionFactory`**, while creating a session within the task boundary:

```java
import org.hibernate.Session;
import org.hibernate.SessionFactory;
import org.hibernate.Transaction;

public final class OrderService {
    private final SessionFactory sessionFactory;

    public OrderService(SessionFactory sessionFactory) {
        this.sessionFactory = sessionFactory;
    }

    public PurchaseOrder find(Long id) {
        try (Session session = sessionFactory.openSession()) {
            Transaction transaction = session.beginTransaction();
            try {
                PurchaseOrder result = session.get(PurchaseOrder.class, id);
                transaction.commit();
                return result;
            } catch (RuntimeException ex) {
                if (transaction.isActive()) {
                    transaction.rollback();
                }
                throw ex;
            }
        }
    }
}
```

Here, each `find()` call opens its own session and transaction. Upon exiting `try`, the session closes regardless of whether execution succeeded or failed. The method returns an entity in a **detached state after the session closes**; therefore, callers should not assume they can access an uninitialized association. In real APIs, a DTO fully constructed inside the transaction can be returned to avoid leaking lazy-loading state outside the service.

> When Hibernate throws an exception during JDBC/ORM operations, you should roll back the transaction and discard the current session; do not attempt to keep using the session as if the persistence context were still in a valid state.

### 3.1. A Transaction Must Have a Clear Owner

If a use case consists of multiple changes that must commit together, the transaction must span **the entire use case**:

```java
public void confirmOrder(Long orderId) {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            PurchaseOrder order = session.get(PurchaseOrder.class, orderId);
            if (order == null) {
                throw new IllegalArgumentException("Order not found: " + orderId);
            }

            order.confirm();            // Mutate managed entity state
            session.persist(new AuditEvent(orderId, "CONFIRMED"));
            tx.commit();                 // Flush/commit changes in one transaction
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}
```

`PurchaseOrder#confirm()` and `AuditEvent` here are **hypothetical** domain components illustrating a business transaction. If replaced by two repositories where each opens its own session and commits independently, atomicity is easily lost: the first step succeeds while the next fails. In an application with a transaction manager, let the service layer define the transaction boundary; repositories merely participate in that transaction.

## 4. Choosing `Session` Lifetime Scope by Unit of Work

### 4.1. Common Options

| Scope | How It Is Used | Suitable When | Risks / Notes |
| --- | --- | --- | --- |
| **One business transaction (recommended default)** | Open or acquire a session bound to the transaction; commit/rollback and end the scope | Web/API services, message processing, business commands | Must prepare return data before session closes; avoid lazy access outside transaction. |
| **One HTTP request** | Session opens at request start and closes at request end; may have shorter transactions | Certain web application models with specific justification | Easily creates lazy-loading dependencies in the presentation layer; keeps persistence context longer than transaction; hides implicit queries. |
| **One background job / message** | Each task or message has its own session and transaction | Workers, schedulers, queue consumers | Do not share sessions across workers; consider idempotency and retries. |
| **One batch chunk** | Process N records in a bounded session/transaction; flush/clear or split chunks | Bulk imports/exports and batch updates | Manage persistence context size, per-chunk failures, and job-wide atomicity. |
| **One multi-step conversation (extended context)** | Keep persistence context across multiple transactions under a specialized design | Stateful workflows genuinely needing to track the same entity set across steps | Stale state, memory, concurrency, version conflicts, and complex resource cleanup. |
| **One long-lived user session/websocket** | Keep an ORM session per user or persistent connection | Normally **inappropriate** | Concurrent requests, timeouts, memory growth, stale data, and resource leaks. |

The choice primarily depends on **business consistency boundaries**: which operations must succeed or fail together, when the caller needs results, and who is responsible for closing resources. Never open a session simply because the application "might still need data somewhere" without knowing when it will close.

### 4.2. Default Model: Session/Transaction per Unit of Work

```mermaid
sequenceDiagram
    participant C as Controller/Consumer
    participant S as Application Service
    participant H as Hibernate Session
    participant DB as Database
    C->>S: Handle a business request
    S->>H: Open/obtain Session; begin transaction
    S->>H: Load and mutate entities
    H->>DB: SQL SELECT when needed
    S->>H: Commit
    H->>DB: Flush DML; commit transaction
    S->>H: Close/end Session scope
    S-->>C: DTO/result
```

In this model, one `Session` serves one flow of operations with clear ownership; **multiple repository calls can participate in the same session and transaction** if properly coordinated. "Session per transaction" is a common pattern, though the name does not mean calling `openSession()` automatically creates a transaction.

### 4.3. Why Session per Request Requires Careful Consideration

The **Open Session in View (OSIV)** pattern keeps the session accessible during response rendering, potentially allowing lazy loading in the controller/view layer. However, it produces hard-to-observe side effects:

- Controllers or serializers can trigger extra SQL when traversing entity associations; repeated lazy loads easily lead to **N+1 queries**.
- Once the business transaction has ended, loading data during the rest of the request may occur under different transaction/connection conditions than originally intended.
- The persistence context lives longer, making response generation and client speed affect ORM state retention; resource usage depends on connection handling configuration.
- Directly serializing entities can expose too many fields, causing circular association references and unexpected queries.

Prefer designing **explicit fetch plans** (`join fetch`, entity graphs, suitable projections) and building DTOs inside the transaction. OSIV is not inherently wrong in every system, but it must be a deliberate choice with query measurement and clear data boundaries.

## 5. `openSession()`, `getCurrentSession()`, and Framework `EntityManager`

### 5.1. Self-Management via Native Hibernate

- `sessionFactory.openSession()` creates a new session and **the caller is responsible for closing it**.
- `sessionFactory.getCurrentSession()` obtains the session bound to the configured **`CurrentSessionContext`**; its lifecycle and transaction binding depend on mechanisms such as JTA, thread context, or framework integration. You cannot assume this method always works if no context is configured.
- HQL queries, Criteria, and entity operations do not substitute for establishing an appropriate transaction.

Do not arbitrarily mix a manually opened session with a transaction manager managing a different session. Doing so can cause repositories to think they share a transaction when in reality they do not share a persistence context or commit together.

### 5.2. Spring + JPA: Transaction-Scoped `EntityManager`

In Spring applications using JPA, the common pattern is to let Spring manage transactions and provide an `EntityManager` bound to the current scope:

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
    public OrderDto getOrder(long id) {
        PurchaseOrder order = entityManager.find(PurchaseOrder.class, id);
        if (order == null) {
            throw new IllegalArgumentException("Order not found: " + id);
        }
        return new OrderDto(order.getId(), order.getCode());
    }
}

public record OrderDto(Long id, String code) {}
```

The example assumes `PurchaseOrder` has the corresponding getters. In standard Spring integration, `@PersistenceContext` injects into the singleton service **a proxy object that resolves the `EntityManager` for the current transaction**, rather than meaning every request shares a single real persistence context. This allows the service to be managed by Spring as a singleton. **The real `EntityManager` behind the proxy is still not thread-safe.**

Note: `@Transactional` is typically enforced via a Spring proxy, so an internal call from one method to another `@Transactional` method on the exact same object may bypass the interceptor. Design entry points to go through a managed bean or choose an explicit transaction management mechanism.

When using native Hibernate instead of JPA, the principle remains the same: inject `SessionFactory`, do not inject an already-open `Session` into a singleton unless it is a scoped proxy managed by the framework under a clear contract.

## 6. Do Not Pass `Session` to a New Thread

### 6.1. Wrong Example with `CompletableFuture`

```java
try (Session session = sessionFactory.openSession()) {
    CompletableFuture<PurchaseOrder> future =
            CompletableFuture.supplyAsync(
                    () -> session.get(PurchaseOrder.class, 42L)
            ); // WRONG: Session created on this thread is used on another thread.

    // Caller may close the session before the future finishes.
}
```

There are **two independent errors** here: the session is shared without safe ownership boundaries, and the future's lifetime is not guaranteed to fall within the session's lifetime. Even if `future.join()` is called before `close()`, using the same session on multiple threads and expecting the transaction context to propagate automatically is an inappropriate design.

### 6.2. Each Task Owns Its Own Session/Transaction

```java
CompletableFuture<OrderDto> future = CompletableFuture.supplyAsync(() -> {
    try (Session session = sessionFactory.openSession()) {
        Transaction tx = session.beginTransaction();
        try {
            PurchaseOrder order = session.get(PurchaseOrder.class, 42L);
            if (order == null) {
                throw new IllegalArgumentException("Order not found");
            }

            OrderDto dto = new OrderDto(order.getId(), order.getCode());
            tx.commit();
            return dto;
        } catch (RuntimeException ex) {
            if (tx.isActive()) {
                tx.rollback();
            }
            throw ex;
        }
    }
}, executor); // executor is a managed/provided Executor.
```

Each task uses a new session; the result passed across threads is a DTO. If the task runs under Spring, have **a container-invoked service method** open its own transaction via `@Transactional`, rather than expecting the submitting thread's transaction to move automatically to the worker thread. Thread-bound contexts (transaction, security, request scope) only propagate when the framework has explicitly configured support; even with context propagation, it **does not automatically make a Hibernate Session thread-safe**.

**Running N tasks in parallel does not always mean needing N active connections simultaneously**, due to Hibernate's connection acquisition/release mechanisms; however, concurrency must still be bounded according to the connection pool, database load, and query characteristics. A single request spawning dozens of parallel DB tasks can exhaust the pool and increase contention.

### 6.3. Parallel Streams and Managed Entities

Avoid passing a collection of managed entities into `.parallelStream()` and invoking getters that trigger lazy loading or mutating attributes across multiple threads. Entities in the collection remain bound to the original persistence context; lazy associations/collections may require the `Session` to load, and their state could be mutated during synchronization.

If parallel CPU processing is needed, first convert the required data into immutable DTOs (having completed queries inside the transaction), then parallelize **the pure computation part**. For independent DB write operations, split them into tasks owning separate transactions and agree on how to handle data conflicts.

## 7. Short vs. Long: How Does Lifetime Affect Data?

### 7.1. Persistence Context Does Not Auto-Refresh When DB Changes

Within one session, a second `find()` for the same entity ID can return the same managed instance from the first-level cache without re-reading the entire row from the database. If another transaction has updated that row, a long-lived session may keep holding stale data. Depending on requirements, redesign the scope or actively use `refresh()`, `clear()`, optimistic locking, or an appropriate synchronization mechanism.

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        Product p1 = session.get(Product.class, 7L);
        Product p2 = session.get(Product.class, 7L);
        System.out.println(p1 == p2); // Normally true within the same persistence context.
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
```

This example uses a hypothetical `Product` entity. This is the **entity identity** property of the persistence context, not a system-wide cache, and it does not mean Hibernate always checks the database on every `get()`.

### 7.2. Long Transactions Are Not the Way to Keep an "Editing" Screen Open

Suppose a user opens a form, thinks for 10 minutes, and clicks Save. Keeping a DB transaction open for 10 minutes can hold locks/connections, reduce throughput, and increase timeout risk. The usual approach:

1. In a short transaction, load the data needed for display as a DTO and return it to the client.
2. Close the persistence context/transaction; the user edits data outside any DB transaction.
3. Upon clicking Save, open a new transaction, read the current state, and apply the command subject to business constraints.
4. Use `@Version` or an appropriate concurrency strategy to detect conflicting edits between the two interactions.

```java
@Entity
class Product {
    @Id
    Long id;

    @Version
    long version;

    String name;
}
```

With optimistic locking, if two transactions update the same entity based on an old version, the later transaction may encounter a conflict error (typically manifested via `OptimisticLockException` or the corresponding Hibernate exception). **`@Version` handles update contention on data; it does not make a `Session` thread-safe.** To detect overwrites from clients submitting stale form data, the application must design a way to carry and verify the version the client read, rather than assuming every request inherently knows the prior version.

### 7.3. Extended Persistence Context Is Only for Controlled Workflows

JPA has an **extended persistence context** model tied to specially managed stateful interaction flows that can live across multiple transactions. This model differs from keeping a session open alongside a long-running JDBC transaction. Still, the persistence context can accumulate entities and encounter stale data; concurrent operations still need serialization at the design level rather than relying on `EntityManager` thread-safety.

For stateless HTTP applications or many concurrent user sessions, **short DTO/command + new transaction on save** is usually simpler and more resilient than a long-lived extended session.

## 8. Flush, Clear, Detach, Close: Not Interchangeable

| Operation | Effect | What Does **Not** Happen by Default |
| --- | --- | --- |
| `flush()` | Synchronizes pending changes from the persistence context into SQL within the transaction per flush rules | **Does not** commit the transaction; a rollback can still undo DB changes. |
| `clear()` | Detaches all entities from the persistence context and empties managed state | **Does not** close the session; unflushed changes may be lost from the sync queue. |
| `detach(entity)` | Stops managing a specific entity | **Does not** delete the entity from the database. |
| `refresh(entity)` | Reloads entity state from the database per API semantics | **Does not** turn the session into a realtime update observer; may overwrite unflushed local changes. |
| `close()` | Ends the session, releasing resources under its management and the persistence context | **Does not** mean commit; transaction management must still be explicit and accurate. |
| `commit()` / `rollback()` | Terminates a transaction by confirming/aborting | **Does not** guarantee the session closes automatically if the caller manually opened a native session. |

Two common mistakes: calling `clear()` to "make the session thread-safe" (incorrect), or calling `flush()` and thinking changes are already committed (also incorrect). In a normal transaction, Hibernate may flush automatically on commit or before certain queries depending on flush mode; avoid forcing `flush()` after every change just to "be sure it saved."

### 8.1. Large Batches: Chunking and Bounding the Persistence Context

If importing 100,000 rows in one session and calling `persist()` continuously, the persistence context/action queue can accumulate a huge number of objects. In a model that intentionally requires one long transaction, you can flush/clear in batches to manage memory:

```java
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        int count = 0;
        for (ImportRow row : rows) {
            session.persist(mapToEntity(row));

            if (++count % 50 == 0) {
                session.flush(); // Push pending SQL into the transaction
                session.clear(); // Remove already-managed entities from context
            }
        }
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}
```

`ImportRow`, `rows`, and `mapToEntity` are illustrative components. This example is still **a single transaction**; periodic `flush()` calls do not create commit checkpoints. In real batches, you should generally split work into chunks with separate transactions if business logic allows, to limit rollback scope, lock duration, and enable retries. Also pay attention to ID strategies (e.g., identity generation can affect JDBC batching), dependency relationships between entities, and retry policies when a chunk fails.

`StatelessSession` is a separate API that can be useful for certain bulk tasks because it does not provide a persistence context or dirty checking like a regular `Session`. It has different semantics regarding cascades, lifecycles, and entity operations; it is **not** a way to make a data access session thread-safe, and should not replace `Session` without understanding the differences.

## 9. After the Session Closes: Lazy Loading and Detached Entities

### 9.1. What Does `LazyInitializationException` Tell Us About Scope?

```java
PurchaseOrder order;
try (Session session = sessionFactory.openSession()) {
    Transaction tx = session.beginTransaction();
    try {
        order = session.get(PurchaseOrder.class, 10L);
        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) tx.rollback();
        throw ex;
    }
}

// If order.getItems() is an uninitialized LAZY collection,
// the operation below may cause LazyInitializationException:
int itemCount = order.getItems().size();
```

Do not fix this by stretching the session across all layers or turning on eager fetching for every association. Instead, determine the exact data the caller needs and fetch it within the transaction, for example via JPQL `join fetch`, an entity graph, or a DTO projection. If an entity is already detached and needs updating, design a new transaction to load the managed entity or apply `merge()` appropriately.

### 9.2. Detached State and `merge()` Are Not Session Ownership Transfer

An entity leaving the persistence context becomes **detached**; it may carry stale data. When calling `entityManager.merge(detached)`, JPA returns **a managed object** containing the merged state per mapping rules, while the passed-in argument **remains detached**. This is not an operation that moves a managed object intact from session A to session B or allows two sessions to manage the same instance simultaneously.

```java
Product managed = entityManager.merge(detachedProduct);
// Continue working with 'managed' in the current transaction.
// 'detachedProduct' remains a detached object.
```

Merging data from clients must consider field update permissions, associations, and version conflicts. For APIs receiving partial payloads, it is usually safer to **load the current entity in a new transaction and apply only allowed fields** rather than blindly merging an entire entity sent from the client.

## 10. Multi-Threading and Multi-Transaction: Two Different Kinds of Consistency

A system with two requests modifying the same row simultaneously will need database-level concurrency control, even when each request has its own Session and encounters zero thread-safety bugs.

```mermaid
sequenceDiagram
    participant A as Transaction A / Session A
    participant DB as Database
    participant B as Transaction B / Session B
    A->>DB: Read Product id=5, version=3
    B->>DB: Read Product id=5, version=3
    A->>DB: UPDATE ... SET version=4 WHERE version=3
    DB-->>A: Success
    B->>DB: UPDATE ... SET version=4 WHERE version=3
    DB-->>B: No matching row updated
    B-->>B: Handle optimistic-lock conflict
```

Distinguish clearly:

| Issue | Cause | Mitigation |
| --- | --- | --- |
| **`Session` thread safety** | Multiple threads touching the same mutable persistence context | Do not share sessions; each unit of work has its own scope. |
| **Lost update / concurrent write** | Multiple independent transactions writing the same data | `@Version`, conditional writes, isolation/locking, conflict handling. |
| **Stale reads** | Data changed in another transaction while an old context still holds managed state | Short transaction scopes, refresh when appropriate, consistency controls. |
| **Deadlock / lock contention** | Multiple transactions contending for DB resources in different orders | Short transactions, consistent update ordering, indexing, and controlled retries. |
| **Resource exhaustion** | Too many sessions/transactions or parallel queries using connections | Bound concurrency, pool sizing, timeouts, and load testing. |

Separating sessions establishes proper ORM memory boundaries. It does **not** automatically resolve business conflicts between two transactions, nor does creating separate sessions replace database concurrency control strategies.

## 11. Scope Selection Guide for Real-World Scenarios

### REST API Reading a List

A service method opens a read-only transaction (if supported by the framework), queries a projection/DTO, closes the context, and returns the list. If the volume is large, use pagination or resource-managed streaming; do not return entities with lazy associations that require loading during JSON serialization. `@Transactional(readOnly = true)` in Spring is primarily a **hint to the transaction manager/provider**; do not treat it as an absolute guarantee that the database will reject every write statement.

### REST API Updating an Order

Open one transaction for the entire business command; load the required entities, validate invariants, update, and commit. The controller does not hold a session; the service defines the transaction boundary. If there are slow external operations (HTTP calls, uploads, etc.), consider placing them outside the transaction and using an outbox/saga pattern per consistency requirements; avoid holding a DB transaction open while waiting on the network unless necessary.

### Message Consumer or Scheduler

Each message/task is a unit of work with its own session and transaction. If processing in parallel, each worker owns its own ORM state. When a consumer retries, determine whether the message can safely re-run, preventing duplicate writes via idempotency keys, unique constraints, or appropriate handling.

### Multi-Step Profile Editing UI

Read into a DTO within a short transaction, hold form state on the client or an appropriate state layer, then start a new transaction to validate and write. Use version/ETag if overlapping edits need detection. Do not tie a user to a single session held from form open until submit.

### Large Imports or Periodic Processing

Split into chunks according to business requirements, one worker/transaction/session per chunk, avoiding holding tens of thousands of managed entities indefinitely. Use controlled flush/clear/batching, monitor memory and connection pool size. If the job strictly requires global atomicity, carefully evaluate the cost of a single long transaction before designing.

## 12. Misconceptions to Avoid

1. **"`SessionFactory` is thread-safe, so `Session` is also thread-safe."** False: they have different roles and shareability levels. Create or obtain a session per unit of work boundary.
2. **"One HTTP request always equals one DB transaction."** Not mandatory. A request may invoke multiple use cases or steps unrelated to the DB. Determine transactions from business consistency requirements.
3. **"Closing `Session` means committing."** Incorrect. Transactions must be committed/rolled back according to the application's management mechanism.
4. **"Having `@Transactional` carries the transaction across `CompletableFuture`."** Do not assume so. Default transaction scope typically binds to the current thread and framework invocation.
5. **"If you see `LazyInitializationException`, just enable OSIV."** OSIV carries trade-offs regarding queries, resources, and data access boundaries; choose fetch plans/DTOs first.
6. **"`clear()` will make a session safe to run in parallel."** `clear()` only mutates the persistence context and can drop pending unflushed changes.
7. **"Two sessions mean no data conflicts."** Two transactions can still overwrite or lock each other; a separate concurrency strategy is needed.
8. **"An `EntityManager` injected into a Spring singleton means sharing one real `EntityManager`."** In typical `@PersistenceContext` integration, the framework injects a proxy resolving the context by scope; never store a real `EntityManager` in an application-wide field yourself.
9. **"Using `StatelessSession` is how you run multi-threaded ORM."** `StatelessSession` changes persistence context semantics; it does not provide thread safety.
10. **"Keeping a session alive longer saves resources."** Long lifetimes increase managed state, stale data risks, and complicate resource cleanup; reusing the factory is the proper way to share.

## 13. Design Principles to Remember

**Share `SessionFactory`; scope `Session` to a unit of work; keep transactions short and consistent; return well-bounded data; never pass sessions or managed entities across concurrent processing threads.** Whenever a new task needs the database, it needs its own session and transaction scope. When a user interaction lasts longer than a few seconds, split it into multiple short transactions and resolve data conflicts with business rules/optimistic locking, rather than holding an ORM session or JDBC transaction open for long periods.

Designing lifetimes properly not only prevents state-contention bugs inside `Session`. It also makes it clear where SQL originates, who is responsible for rollback/close, why data might be stale, and where to apply transaction isolation, fetch plans, retries, or locking for a stably operating Hibernate system.
