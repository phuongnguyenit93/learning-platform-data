# Do Not Arbitrarily Pass Sessions or Managed Entities to Another Thread

## 1. The Problem: Another Thread Does Not Mean Another Hibernate Session

In Hibernate-based applications, parallel processing helps avoid blocking request threads, run background tasks, or utilize multiple CPU cores. However, passing ORM-related objects from one thread to another carries strict limitations.

Two rules to remember:

1. **Do not concurrently use the same `Session` / `EntityManager` from multiple threads.** They are stateful objects mutating during interactions with the persistence context, transactions, and database resources; they are not designed for concurrent sharing.
2. **Do not blindly pass a *managed entity* to another thread to read, modify, or load lazy associations.** The entity stays bound to its original persistence context. Handing its Java reference to a task does not transfer the entity into that task's session.

This applies to both Hibernate's native API (`org.hibernate.Session`) and Jakarta Persistence (`jakarta.persistence.EntityManager`). When Hibernate is the provider, `Session` extends `EntityManager`; both represent an ORM working session.

Contrast with **`SessionFactory` / `EntityManagerFactory`**: factories are designed to be shared across threads to create independent sessions. Share the factory, never the active working session.

```mermaid
flowchart TD
    F["Shared SessionFactory / EntityManagerFactory"]
    F --> A["Thread A: Session A"]
    F --> B["Thread B: Session B"]
    A --> PA["Persistence context A"]
    B --> PB["Persistence context B"]
    PA --> EA["Order #42: instance A"]
    PB --> EB["Order #42: instance B"]

    X["Passing Session A or managed instance A to Thread B"] -.-> W["Risks: races, wrong transaction context, unpredictable lazy loading and dirty checking"]
```

The same database row can appear in two persistence contexts as two distinct Java instances. Two sessions can run on two different threads, provided each session is used within its own lifecycle and transaction.

## 2. Understanding Session and Persistence Context Lifecycles Properly

A `Session` (or `EntityManager`) represents a **persistence context**. Inside it, Hibernate maintains:

- Managed entities, typically keyed by entity type and identifier (*first-level cache* / *identity map*).
- Entity state used for **dirty checking**: detecting attribute changes requiring database updates.
- Pending insert, update, and delete actions awaiting synchronization (*flush*).
- Metadata and mechanisms supporting queries, lazy loading, and transaction coordination.
- JDBC resource access when needed according to the corresponding connection handling strategy.

Example:

```java
EntityManager em = emf.createEntityManager();

try {
    Order a = em.find(Order.class, 42L);
    Order b = em.find(Order.class, 42L);

    System.out.println(a == b); // Normally true in the same context.
} finally {
    em.close();
}
```

Within the same persistence context, Hibernate guarantees identity equality for an entity of the same type and primary key. Creating another `EntityManager` creates a separate identity map:

```java
EntityManager emA = emf.createEntityManager();
EntityManager emB = emf.createEntityManager();

try {
    Order a = emA.find(Order.class, 42L);
    Order b = emB.find(Order.class, 42L);

    // a and b may represent the same Order #42 row,
    // yet are not the same managed instance.
} finally {
    emB.close();
    emA.close();
}
```

### 2.1. Basic Entity States

| State | Meaning | Automatically safe to share across threads? |
|---|---|---|
| **New / transient** | Newly created Java object, not yet managed by a persistence context. | Not automatically. If mutable, requires synchronization like any Java object. |
| **Managed / persistent** | Managed by an `EntityManager`/`Session`; changes can be detected via dirty checking. | **No.** Keep within the scope of its session and transaction. |
| **Detached** | Previously managed, no longer bound to an active persistence context. | Not automatically. May still hold lazy proxies/associations and mutable fields. |
| **Removed** | Managed entity marked for deletion in the context. | No. Still under session management until state is processed. |

**Important:** *managed* is a relationship between an entity instance and a persistence context, not an annotation stamped onto a Java object or a "thread-bound" attribute. Sending the object through a queue or returning it from a `CompletableFuture` **does not detach it, clone it, or transfer management ownership**.

### 2.2. How Do Threads, Transactions, and Persistence Contexts Relate?

These are three distinct concepts:

- **Thread:** where Java code executes.
- **Transaction:** consistency boundary for data operations, with `commit` or `rollback`.
- **Persistence context:** managed entities and ORM state inside `Session`/`EntityManager`.

In many frameworks, transactions and persistence contexts are typically **bound to the current execution context**, commonly the thread handling a request. When spawning a new thread via `ExecutorService`, `new Thread(...)`, `CompletableFuture.supplyAsync(...)`, or `@Async`, never assume the calling thread's transaction and entity manager automatically appear on the new thread.

Even when configured so a session outlives a single transaction, that **does not make the session thread-safe**.

## 3. Why Is Sharing a Session Across Threads Wrong?

`Session` holds mutable state for ORM operations. Multiple calls can simultaneously touch the identity map, action queue, dirty-checking state, active queries, and session lifecycle. One thread might invoke `flush()` or `close()` while another invokes `persist()` or `find()`.

Possible consequences include:

- Query results or entity states inconsistent with code expectations.
- Entities mutated while the session is flushing, causing written data to diverge from application intent.
- Errors when one thread closes the session while another thread is still using it.
- Lazy loading or JDBC access happening outside expected transactions/sessions.
- Internal exceptions, race conditions, or hard-to-reproduce behavior; **there is no single fixed exception** catching every misuse.

### 3.1. Wrong Example: Passing the Same Session into a Thread Pool

```java
import org.hibernate.Session;
import java.util.concurrent.ExecutorService;

void unsafe(Session session,
            ExecutorService executor,
            Long orderId) {

    executor.submit(() -> {
        // WRONG: session may currently be in use by the calling thread.
        Order order = session.find(Order.class, orderId);
        order.setStatus("PROCESSED");
        session.flush();
    });
}
```

Here, a `session` reference belonging to one unit of work is used by an asynchronous task. The calling thread simultaneously using it, ending its transaction, or closing it makes matters worse.

This cannot be fixed simply with `volatile Session` or a `static` field. `volatile` only governs Java reference visibility; it **does not make Hibernate operations concurrency-safe**.

### 3.2. Code That Is Dangerous Even If Only One Thread Uses Session at a Time

```java
Session session = sessionFactory.openSession();
executor.submit(() -> session.find(Order.class, 42L));

// The current thread may move on and close the session
// before the task even gets to use it.
session.close();
```

Even without two queries running at the exact same instant, asynchronous scheduling causes a **lifecycle bug**: the task may touch an already-closed object. Transaction conditions are also unguaranteed.

Therefore, do not treat `synchronized(session)` locking as a valid session-sharing architecture. Even with locks, you would still have to solve transaction boundaries, resource closure ordering, lazy loading, error handling, and scalability. The right approach is creating/acquiring an appropriate session inside each unit of work.

## 4. Why Is Passing a Managed Entity to Another Thread Also Risky?

An ordinary Hibernate entity looks like a plain POJO:

```java
@Entity
public class Order {
    @Id
    private Long id;

    private String status;

    public void setStatus(String status) {
        this.status = status;
    }
}
```

However, once loaded via `em.find(Order.class, id)`, this object is actively managed by `em`'s persistence context. Hibernate tracks field mutations and coordinates lazy-loaded associations.

### 4.1. Wrong: Two Threads Mutating the Same Managed Instance

```java
Order order = em.find(Order.class, orderId);

executor.submit(() -> order.setStatus("SHIPPED"));

// While another thread mutates the same instance:
order.setStatus("CONFIRMED");
em.flush();
```

This is a **Java data race** on `status` as well as a Hibernate boundary design error. There is no guarantee which thread writes last, which change is visible before `flush()`, or which value reflects business intent.

Even if an entity has simple setters, a managed object is not a thread-safe shared object. Hibernate's dirty checking does not coordinate concurrent threads mutating the same object.

### 4.2. Wrong: Reading a Lazy Association After Session Closes

Suppose `Order` has a lazily loaded `items` collection:

```java
@Entity
public class Order {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderItem> items = new ArrayList<>();

    public List<OrderItem> getItems() {
        return items;
    }
}
```

The following code can fail:

```java
Order order = em.find(Order.class, orderId);

em.close();

executor.submit(() -> {
    // If items is uninitialized, accessing it may throw
    // org.hibernate.LazyInitializationException.
    int count = order.getItems().size();
    System.out.println(count);
});
```

After `close()`, the entity normally becomes detached. When a lazy collection is uninitialized, it no longer has an open persistence context to load its data. Keeping the session open so a background thread can use lazy associations falls right back into cross-thread session sharing.

**Do not enable lazy loading outside transactions or prolong sessions merely so background threads can read data.** Instead, explicitly identify what data the task needs and query or transform it within the appropriate boundary.

### 4.3. Passing an Entity Across Threads Does Not Detach It

```java
Order managed = em.find(Order.class, orderId);

executor.submit(() -> consume(managed));
```

`managed` remains the exact same Java reference, and while `em` stays open, it still belongs to the original persistence context. `consume` does not gain a new entity manager simply by running on another thread. If the main thread closes `em`, the entity detaches due to context lifecycle, not because it was handed to an executor.

### 4.4. Detached Entities Are Not Automatically Safe to Share Either

You can explicitly call `em.detach(entity)` or close `EntityManager` so the entity is no longer managed, yet a detached entity is still typically a **mutable object** that may hold references to other entities, ORM-managed collections, or uninitialized lazy proxies.

Detached only means Hibernate stops dirty-checking that instance in the old context; it **does not guarantee immutability, thread safety, or eager loading of all relationships**. When passing data between threads, an explicit snapshot/DTO format is usually much easier to control.

## 5. Approach 1: Pass the ID, Open a Separate EntityManager on the Receiving Thread

This is the right choice when a background task **needs to read or update the database**. Pass only the identifier value, then query the entity inside the task's own context.

```mermaid
sequenceDiagram
    participant Request as Request thread
    participant DB as Database
    participant Queue as Executor / Task queue
    participant Worker as Worker thread

    Request->>DB: Write Order #42 and COMMIT
    Request->>Queue: Submit orderId = 42
    Queue->>Worker: Dispatch task
    Worker->>Worker: Create EntityManager B
    Worker->>DB: BEGIN / SELECT Order #42
    DB-->>Worker: Order data
    Worker->>Worker: Mutate managed entity in B
    Worker->>DB: UPDATE / COMMIT
    Worker->>Worker: Close EntityManager B
```

### 5.1. Java SE Example Using `EntityManagerFactory`

Suppose an `Order` entity exists with `setStatus(String)` and a persistence unit configured for `RESOURCE_LOCAL` transactions:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

public final class OrderJobService implements AutoCloseable {

    // Shared factory safe across threads.
    private final EntityManagerFactory emf;

    private final ExecutorService executor =
            Executors.newFixedThreadPool(2);

    public OrderJobService(EntityManagerFactory emf) {
        this.emf = emf;
    }

    public Future<Void> processAsync(Long orderId) {
        // Pass only the ID (immutable value), never Session/Entity.
        return executor.submit(() -> {
            EntityManager em = emf.createEntityManager();

            try {
                EntityTransaction tx = em.getTransaction();

                try {
                    tx.begin();

                    Order order = em.find(Order.class, orderId);
                    if (order == null) {
                        throw new IllegalArgumentException(
                                "Order does not exist #" + orderId
                        );
                    }

                    order.setStatus("PROCESSED");

                    // Dirty checking and commit within the worker's context.
                    tx.commit();
                    return null;
                } catch (RuntimeException ex) {
                    if (tx.isActive()) {
                        tx.rollback();
                    }
                    throw ex;
                }
            } finally {
                em.close();
            }
        });
    }

    @Override
    public void close() {
        executor.shutdown();
        // Application may await remaining tasks before closing emf.
    }
}
```

Usage:

```java
// emf is initialized and lifecycle-managed by the application.
OrderJobService jobs = new OrderJobService(emf);

try {
    // This orderId must reference an already-committed record.
    Future<Void> result = jobs.processAsync(orderId);

    // Await result if caller needs confirmation task succeeded.
    result.get();
} finally {
    jobs.close();
}

// Close emf only once all work needing it has finished.
```

Explanation of boundaries:

1. `emf` can be shared. Each task calls `emf.createEntityManager()` to own a dedicated persistence context.
2. `orderId` is simple data, independent of sessions and lazy associations.
3. The worker begins and terminates its own `RESOURCE_LOCAL` transaction.
4. Entity `order` is loaded and modified **inside the worker's own entity manager**.
5. `em.close()` always runs in `finally`, even if the task fails.

The illustrative code uses `Future.get()` to surface task errors. Production systems must also decide retries, timeouts, backpressure, monitoring, and executor shutdown coordination so tasks complete before closing the factory. `shutdown()` stops accepting new tasks without automatically waiting for running tasks to finish; coordinate lifecycle accordingly.

### 5.2. Critical Condition: Commit Before the Worker Reads

Do not do this:

```java
tx.begin();
em.persist(order);

// If worker reads right away, INSERT may not yet be committed.
jobs.processAsync(order.getId());

tx.commit();
```

The worker runs a separate transaction and normally **cannot rely on uncommitted data** from the caller's transaction. An ID might already be assigned while the row remains invisible to another transaction. If the caller's transaction rolls back, the background task could even process a nonexistent record.

The simple rule is enqueueing **after successful commit**:

```java
tx.begin();
em.persist(order);
tx.commit(); // Data is now committed.

jobs.processAsync(order.getId());
```

In applications that cannot afford losing a task if the process crashes between commit and enqueue, consider a **transactional outbox** or appropriate transaction/event integration. Calling `executor.submit` after `commit` suffices for simple examples, yet does not provide atomic guarantees between database and task queue.

## 6. Approach 2: Create a DTO Snapshot If the Task Only Needs Data

If a task only sends an email, builds a report, performs calculations, or writes logs from known data, the worker does not necessarily need an ORM session. Convert the entity into a **persistence-context-independent DTO** before leaving the working scope.

Java 17 example:

```java
import java.math.BigDecimal;

public record OrderSnapshot(
        Long id,
        String customerEmail,
        BigDecimal total,
        String status
) {
}
```

Read and transform on the thread owning the `EntityManager`:

```java
Order order = em.find(Order.class, orderId);

if (order == null) {
    throw new IllegalArgumentException("Order not found");
}

// If customer is LAZY, reading email happens while em is still valid.
OrderSnapshot snapshot = new OrderSnapshot(
        order.getId(),
        order.getCustomer().getEmail(),
        order.getTotal(),
        order.getStatus()
);

executor.submit(() -> emailSender.sendConfirmation(snapshot));
```

Benefits:

- The worker never calls `getCustomer()` through a lazy proxy after the session closes.
- The DTO is detached from the persistence context and not subject to dirty checking.
- `record` expresses data cleanly with final fields; `String`, `Long`, and `BigDecimal` are well-suited snapshot value types.
- The task cannot accidentally mutate the request's managed entity through a setter.

Avoid "fake DTOs" such as:

```java
// Avoid: DTO wrapping the original managed entity.
record OrderMessage(Order order) {}
```

Also avoid placing a mutable/lazy-proxied `List<OrderItem>` inside a DTO and calling it a snapshot. Map to value collections and copy intentionally:

```java
record ItemSnapshot(String sku, int quantity) {}

record OrderDetailSnapshot(
        Long orderId,
        List<ItemSnapshot> items
) {
    public OrderDetailSnapshot {
        items = List.copyOf(items);
    }
}
```

When creating an `OrderDetailSnapshot` instance, construct `List<ItemSnapshot>` from data already loaded inside a valid context. `List.copyOf` keeps the list structurally unmodifiable after passing; the elements themselves should also be immutable value objects.

A DTO snapshot reflects **data at the moment it was captured**. It does not auto-update when the database changes and is not automatically persisted if a worker alters fields. If a task needs the latest state or must write to the database, passing an ID and opening a new context is more suitable.

## 7. Approach 3: With Spring, Use `@Async` and a Separate Transaction

In Spring, `@Transactional` typically coordinates with a transaction manager and persistence context bound to the current execution context. An `@Async` invocation executes on a different executor; **the caller's transaction does not automatically carry over to the async method**.

### 7.1. Risky Pattern: Passing a Managed Entity into `@Async`

```java
@Service
public class OrderService {

    private final AsyncOrderWorker worker;

    @Transactional
    public void confirm(Long id) {
        Order order = entityManager.find(Order.class, id);
        order.setStatus("CONFIRMED");

        // Wrong data and transaction boundary.
        worker.process(order);
    }
}

@Service
public class AsyncOrderWorker {

    @Async
    public void process(Order managedOrder) {
        // managedOrder belongs to the calling thread's context.
        System.out.println(managedOrder.getCustomer().getEmail());
    }
}
```

If `customer` is a lazy association, the worker thread may hit a context outside valid boundaries or throw `LazyInitializationException`. Even when data is preloaded, mutating the same object from two threads introduces race risks. Moreover, the worker might run before `confirm`'s transaction commits.

### 7.2. Safer Pattern: Event Carrying ID, Processed After Commit

Applications can publish an event carrying a simple value and use `@TransactionalEventListener` to trigger the worker **after the transaction succeeds**:

```java
public record OrderConfirmedEvent(Long orderId) {}
```

Write service:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.context.ApplicationEventPublisher;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class OrderService {

    @PersistenceContext
    private EntityManager em;

    private final ApplicationEventPublisher events;

    public OrderService(ApplicationEventPublisher events) {
        this.events = events;
    }

    @Transactional
    public void confirm(Long orderId) {
        Order order = em.find(Order.class, orderId);
        if (order == null) {
            throw new IllegalArgumentException("Order not found");
        }

        order.setStatus("CONFIRMED");

        // Event carries only the ID, not the managed Order.
        events.publishEvent(new OrderConfirmedEvent(orderId));
    }
}
```

Listener invoking the worker after commit:

```java
import org.springframework.stereotype.Component;
import org.springframework.transaction.event.TransactionPhase;
import org.springframework.transaction.event.TransactionalEventListener;

@Component
public class OrderEventListener {

    private final AsyncOrderWorker worker;

    public OrderEventListener(AsyncOrderWorker worker) {
        this.worker = worker;
    }

    @TransactionalEventListener(phase = TransactionPhase.AFTER_COMMIT)
    public void onConfirmed(OrderConfirmedEvent event) {
        worker.process(event.orderId());
    }
}
```

Separate worker opening its own transaction:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class AsyncOrderWorker {

    @PersistenceContext
    private EntityManager em;

    @Async
    @Transactional
    public void process(Long orderId) {
        // Executed by executor; separate transaction and context.
        Order order = em.find(Order.class, orderId);
        if (order == null) {
            return;
        }

        // Illustrative worker business operation.
        order.setStatus("PROCESSED");
    }
}
```

Asynchronous execution must be enabled via `@EnableAsync` in Spring configuration with an appropriate executor configured. Because `@Async` and `@Transactional` are normally implemented via proxies, self-invoking an `@Async` method in **the same class** can bypass the interceptor; invoking a separate `AsyncOrderWorker` bean ensures execution goes through the proxy.

In the example above, `@TransactionalEventListener(AFTER_COMMIT)` only handles the event when a qualifying Spring transaction commits. This is an **in-process** mechanism; if the application crashes between commit and worker execution, the event can be lost. For guaranteed delivery requirements, use a durable outbox/queue alongside retry/idempotency strategies.

**Note on status:** the worker switching `CONFIRMED` to `PROCESSED` is purely illustrative. In production business logic, state transition rules and task re-execution conditions must be explicitly designed.

### 7.3. For Read-Only Tasks

If `@Async` merely sends a notification using values as of confirmation time, you can publish an event carrying an immutable DTO instead of an ID to avoid re-querying the database. The DTO must be constructed while needed associations are still safely loaded and must never wrap managed entity references.

## 8. Concurrent Updates to the Same Record: Separate Threads Still Conflict

Giving each thread its own `EntityManager` solves **persistence context** sharing, yet does not solve all **data contention** issues.

Example:

```text
Transaction A                     Transaction B
    SELECT Order #42                  SELECT Order #42
    status = "PAID"                   status = "PAID"
    setStatus("SHIPPED")              setStatus("CANCELLED")
    COMMIT                            COMMIT
```

Without conflict control, one update can overwrite the other depending on isolation level and update logic.

### 8.1. Using Optimistic Locking with `@Version`

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Order {

    @Id
    private Long id;

    private String status;

    @Version
    private Long version;

    // Appropriate constructors, getters, and setters.
}
```

When a transaction updates an entity against a version already changed by another transaction, Hibernate can detect the conflict at `flush` or `commit` and raise an optimistic locking error (e.g., via `OptimisticLockException`). The application then needs a policy: report conflict, reload state, bounded retry, or reject per business rules.

`@Version` **does not** make a `Session` shared across multiple threads thread-safe. It protects update consistency across independent transactions/contexts, solving a distinct class of problems.

### 8.2. Additional Principles

- Only retry when the operation is genuinely safe to re-execute; avoid duplicate emails, payments, or external side effects.
- For background tasks, record job identifiers or idempotency keys to avoid applying operations multiple times.
- If workflow depends on current state, the worker should re-read state inside its own transaction and validate transition preconditions.
- If pessimistic locking (`PESSIMISTIC_WRITE`) is needed, evaluate lock impact, wait timeouts, and deadlocks; locking also never substitutes for the rule against sharing sessions.

## 9. Can Detached Entities and `merge()` Be Used?

Yes, provided their exact meaning is understood. `EntityManager.merge(detachedEntity)` copies state according to JPA rules into a **managed instance inside the current context** and returns that instance. The passed-in detached object does not itself become managed.

```java
// Detached entity created/loaded earlier.
Order detached = ...;

EntityManager em = emf.createEntityManager();

try {
    EntityTransaction tx = em.getTransaction();
    tx.begin();

    try {
        Order managedHere = em.merge(detached);
        // managedHere is the instance to use in this context.
        // detached remains detached.

        tx.commit();
    } catch (RuntimeException ex) {
        if (tx.isActive()) {
            tx.rollback();
        }
        throw ex;
    }
} finally {
    em.close();
}
```

This can make sense in detached-entity editing workflows or multi-tier applications with explicit contracts. However, passing raw detached objects to multiple workers still carries risks:

- Mutable objects may be mutated concurrently.
- Unloaded associations may lack data the task needs.
- Detached values may be stale relative to the database; `merge` needs coordination with optimistic locking and conflict rules.
- Cascading merges across complex object graphs can trigger unintended updates if uncontrolled.

Therefore, in most asynchronous processing, **passing an ID to reload or passing a DTO snapshot** keeps boundaries clearer than forwarding entire entity graphs.

## 10. Decision Table: Which Objects Can Be Passed to Another Thread?

| Object / Data | Recommendation | Reason |
|---|---|---|
| `SessionFactory` or `EntityManagerFactory` | **Safe to share** across threads | Factories are designed for shared use and creating separate sessions/contexts. |
| `Session` or `EntityManager` | **Do not share for concurrent use** | Holds mutable ORM state; tied to specific lifecycle and transaction boundaries. |
| `Transaction` / `EntityTransaction` | **Do not pass to another worker** | Tied to its corresponding transaction and session/manager. |
| Managed entities, Hibernate proxies, lazy collections | **Avoid passing directly** | Original context, mutable state, lazy loading, and dirty checking are hard to control. |
| Detached entities | Pass only with a strict contract; usually prefer DTOs | Detached does not guarantee immutability, complete loading, or conflict-free data. |
| Primary keys `Long`, `UUID`, `String` | **Recommended** when worker needs to query | Small, ORM-independent; worker loads in a fresh session. |
| Immutable DTOs / snapshots | **Recommended** for processing not needing ORM | Decoupled from persistence context; no lazy proxies when mapped properly. |
| `DataSource` / connection pool | Shareable per pool design | Each unit of work must still manage connections/transactions properly. |
| Active JDBC `Connection` | Do not share freely | Connections and transactions are stateful and prone to concurrent use or premature closing. |

Pragmatic rule: **pass data across thread boundaries; manage ORM resources inside the thread owning the work**.

## 11. Scenarios Requiring Special Attention

### 11.1. `parallelStream()` and One Persistence Context

```java
List<Long> ids = List.of(1L, 2L, 3L);

ids.parallelStream().forEach(id -> {
    // WRONG if em is a shared EntityManager from the calling thread.
    Order order = em.find(Order.class, id);
    process(order);
});
```

`parallelStream()` can execute lambdas across multiple ForkJoinPool workers. It does not automatically create separate persistence contexts or transactions. If tasks need the database, partition the IDs and invoke a service designed to manage a session/transaction per task; also limit concurrency to match connection pool capacity.

### 11.2. `CompletableFuture`

```java
CompletableFuture.runAsync(() -> {
    // Do not access the request's EntityManager/Session.
    processOrderById(orderId);
}, executor);
```

`processOrderById` must have a path to obtain its own entity manager/transaction, or invoke a service backed by a suitable transaction manager. Replacing `new Thread` with `CompletableFuture` alone does not solve ORM concurrency.

### 11.3. Publishing Events to a Message Broker

Consumers from Kafka, RabbitMQ, or queue systems typically run in separate threads/processes. Messages should contain **serialized IDs or DTOs**; never design around sending Hibernate managed objects directly over the wire. Consumers must verify records still exist, handle retries/idempotency, and use separate transactions.

### 11.4. Virtual Threads

Virtual threads change thread creation cost and scheduling, yet **do not change the thread-safety contract of `Session`/`EntityManager`**. A persistence context must still be used within a valid work boundary; never share it across multiple virtual threads operating concurrently.

### 11.5. Is Read-Only Access Safe to Share?

Do not conclude that "only calling `find`, without mutating entities" makes a `Session` safe to share. Even read operations populate the first-level cache, initialize lazy associations, mutate internal state, or touch JDBC. If parallel read tasks are needed, they still require separate contexts or a pre-captured immutable snapshot.

### 11.6. Open Session in View (OSIV)

OSIV keeps the persistence context open longer, typically until response rendering. That **does not** permit handing the session to background tasks or using lazy proxies across multiple threads. Do not rely on OSIV to mask unclear transaction boundaries and unclear async task data requirements.

## 12. Combined Scenario: Confirming an Order and Sending an Email

Requirements:

1. Request confirms an order.
2. Order status is committed.
3. A worker sends an email in the background.
4. Worker must not read the request's entity or session.

Appropriate design:

```mermaid
flowchart LR
    R["Request thread"]
    T["Transaction writes Order"]
    C["Commit succeeds"]
    E["Event: OrderConfirmed(orderId)"]
    Q["After-commit listener / queue"]
    W["Email worker"]
    S["New Transaction/EntityManager if DB read needed"]
    M["Send email"]

    R --> T --> C --> E --> Q --> W --> S --> M
```

If email content only requires a few fixed values and need not reflect subsequent updates, the event can carry an immutable `OrderSnapshot`, avoiding another database read. If the worker needs the latest state or broader mutable data, pass `orderId` and query inside a separate transaction.

For critical email tasks, consider a transactional outbox: the transaction updates the order status and writes an outbox record within **the same database transaction**; a publisher/worker reads the outbox after commit, dispatches the event, and marks processing state. This bridges the gap between database commit and in-process task submission, though idempotency is still needed to prevent duplicate sends on retry.

## 13. Self-Check

**Question 1.** Can an `EntityManagerFactory` be passed to multiple threads?

**Yes**, the factory is designed to be shared. Each thread/task can create its own `EntityManager` from it.

**Question 2.** Can an `EntityManager` be passed into `CompletableFuture.runAsync(...)` to share the request's transaction?

**No.** Entity managers are not thread-safe; the calling thread's transaction/context does not automatically propagate to the task. The worker needs a transaction and persistence context suited to its own work.

**Question 3.** Does passing a managed `Order` to another thread automatically detach `Order`?

**No.** Passing a Java reference neither changes ORM state nor transfers persistence context ownership.

**Question 4.** Is calling `em.detach(order)` and then passing the entity always safe?

**No.** Detached entities can still be mutable, have unloaded associations, and hold stale state. Immutable DTOs or IDs generally form clearer contracts.

**Question 5.** Do two workers each with their own entity manager avoid all conflicts?

**No.** They avoid sharing contexts, yet can still concurrently update the same data row. Transaction isolation and mechanisms like `@Version` are still needed per business rules.

**Question 6.** Why trigger database-reading tasks after the data-creating transaction commits?

Because the worker runs in a separate transaction and cannot assume visibility into uncommitted data. If the source transaction rolls back, the task would act on a nonexistent event.

## 14. Conclusion

In Hibernate, `Session`/`EntityManager` is a **state and resource management unit**; it is not an object freely shareable across threads. Managed entities also belong to a specific persistence context, even though in Java terms they look like ordinary object references. Passing that reference to another thread does not carry the persistence context or transaction along.

When parallel execution is required, **pass the ID and load the entity in a separate session/transaction** if the worker needs database operations; or **pass an immutable DTO snapshot** if the worker only needs data. For work dependent on a recent write transaction, coordinate submission after commit, handle conflicts via versioning where appropriate, and use durable task handoff mechanisms for critical jobs.

### Further Reading

- [Hibernate ORM User Guide — Persistence context and Session](https://docs.jboss.org/hibernate/orm/6.6/userguide/html_single/Hibernate_User_Guide.html)
- [Hibernate ORM JavaDoc — `Session`](https://docs.jboss.org/hibernate/orm/6.6/javadocs/org/hibernate/Session.html)
- [Jakarta Persistence Specification — EntityManager and persistence context](https://jakarta.ee/specifications/persistence/3.1/jakarta-persistence-spec-3.1)
- [Spring Framework Reference — Transaction management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework Reference — Task execution and scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
