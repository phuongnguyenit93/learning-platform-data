# Managing EntityManager Lifecycles and Thread-Sharing Limits

In **Jakarta Persistence (JPA)** architecture, `EntityManager` is the primary entry point for working with entities mapped to a relational database. Inside it sits a **persistence context**, where JPA tracks currently managed objects, their identities, and changes that need to be synchronized to the database. Because it holds mutable state, `EntityManager` must be created, used, closed, and coordinated with transactions properly.

The most important rule:

> **`EntityManagerFactory` may be shared across multiple threads, whereas an actual `EntityManager` is not safe for multiple threads to use concurrently.** Under application-managed lifecycles, create a separate manager per unit of work and close it. Under environment-managed lifecycles, use the container/framework-supplied reference within proper transaction boundaries.

This lesson explains that rule in the context of a **Persistence Unit**, how to manage lifecycles in Java SE, Jakarta EE, and Spring, how to handle asynchronous tasks, and the difference between `EntityManager`-sharing bugs and conflicts when multiple transactions access the same data row.

## 1. Relationship Between Persistence Unit, Factory, and EntityManager

A **persistence unit** defines an application's entity set and data access configuration: unit name, JPA provider, data source, transaction type, and required properties. The unit name is used to obtain an `EntityManagerFactory`, the factory supplying `EntityManager` instances for units of work.

```text
Persistence Unit "shopPU"
      |
      v
EntityManagerFactory ----------------> reused across multiple requests
      |
      +-- EntityManager A
      |      |
      |      +-- Persistence context A
      |             +-- Customer#10
      |             +-- Order#101
      |
      +-- EntityManager B
             |
             +-- Persistence context B
                    +-- Customer#10
                    +-- Order#102
                       |
                       v
                Provider / JDBC
                       |
                       v
               Relational Database
```

`Customer#10` in context A and `Customer#10` in context B are typically two different Java objects representing the same row with primary key 10. Each context tracks the state of its objects independently. They do not automatically synchronize in-memory changes with each other.

| Component | Function | Shareable Across Threads? |
| --- | --- | --- |
| `EntityManagerFactory` | Creates managers using the persistence unit's configuration; usually outlives individual requests. | **Yes**: the factory API is designed for concurrent use. |
| `EntityManager` | `find`, `persist`, `merge`, `remove`, queries, and managing a persistence context. | **No**: never share a physical instance across threads. |
| Persistence context | Manages identity map, entity state, and pending changes to synchronize. | Not a synchronized shared state area across requests. |
| Transaction | Defines commit/rollback boundaries and consistency of database operations. | A transaction does not automatically transfer to another thread. |
| Entity | Java object representing business data. | Do not share managed entities with proxies/lazy collections across concurrent persistence operations. |

**Persistence context differs from JDBC Connection**: the context manages object state; the database connection is the resource executing SQL. When connections are held/acquired/released depends on the provider, configuration, and transaction. Nor is an `EntityManager` equivalent to a transaction: the two can have different lifecycles.

## 2. Lifecycle of an Application-Managed EntityManager

When **application-managed**, code calls `EntityManagerFactory.createEntityManager()` and must close that instance. This pattern is common in Java SE applications or standalone tasks where the environment does not inject a manager.

```text
Program startup
      |
      v
Create EntityManagerFactory
      |
      +---- createEntityManager() ----> EntityManager OPEN
      |                                  |
      |                                  +-- begin transaction
      |                                  +-- find / persist / update
      |                                  +-- flush when appropriate
      |                                  +-- commit or rollback
      |                                  +-- close() in finally
      |                                  v
      |                              EntityManager CLOSED
      |
      +---- createEntityManager() ----> another unit of work
      |
Program shutdown
      |
Close EntityManagerFactory
```

### 2.1. Create the Factory Once and Reuse It

A Java SE application can initialize the factory from `META-INF/persistence.xml`:

```java
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.Persistence;

EntityManagerFactory factory =
        Persistence.createEntityManagerFactory("shopPU");

try {
    // Services in the application use the factory.
} finally {
    factory.close();
}
```

A factory typically has to load mapping metadata, provider configuration, and required resources, so creating a factory per query incurs unnecessary overhead. Normally, **each persistence unit has one long-lived factory scoped to the application/component**; requests share the factory to create their own managers.

Do not close the factory while tasks still need to use it. Shutdown should stop accepting new work, finish/cancel in-flight work per application policy, and only then close the factory.

### 2.2. Create and Close a Separate EntityManager per Unit of Work

Example of a service that only reads a customer's name. Entity `Customer` is assumed to have `getName()` and a `Long` primary key:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;

public final class CustomerReader {
    private final EntityManagerFactory factory;

    public CustomerReader(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public String findName(long id) {
        EntityManager em = factory.createEntityManager();
        try {
            Customer customer = em.find(Customer.class, id);
            return customer == null ? null : customer.getName();
        } finally {
            em.close();
        }
    }
}
```

When `findName()` finishes, the manager is closed even if the query throws an exception. The service returns a `String`, avoiding forcing callers to use a managed entity or lazy association after the context has closed.

For business flows requiring a consistent snapshot across multiple reads, an appropriate transaction is needed; a simple read call outside a transaction does not guarantee every consistency requirement is met.

### 2.3. Writing Data with a `RESOURCE_LOCAL` Transaction

With a persistence unit using `RESOURCE_LOCAL`, the application controls transactions via `EntityTransaction`:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;
import jakarta.persistence.EntityTransaction;

public final class CustomerWriter {
    private final EntityManagerFactory factory;

    public CustomerWriter(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public void create(String name) {
        EntityManager em = factory.createEntityManager();
        try {
            EntityTransaction tx = em.getTransaction();
            try {
                tx.begin();
                em.persist(new Customer(name));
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
    }
}
```

This example assumes `Customer(String)` creates a valid new entity. With JTA transactions, the application must use the JTA coordination mechanism instead of `getTransaction().begin()`.

Distinguishing lifecycle operations:

| Operation | Meaning | Does It Close EntityManager? |
| --- | --- | --- |
| `persist(entity)` | Moves a new entity to managed state and schedules saving per JPA rules. | No |
| `find(type, id)` | Retrieves entity by primary key from context or database. | No |
| `flush()` | Synchronizes pending changes with SQL; transaction has not necessarily committed. | No |
| `commit()` | Commits the transaction on success. | **No**, for application-managed managers. |
| `rollback()` | Rolls back the database transaction; object state must be handled carefully. | No |
| `clear()` | Detaches all entities from the context. | No |
| `detach(entity)` | Detaches one entity from the context. | No |
| `close()` | Ends the application-managed manager's context and releases associated resources. | **Yes** |

`INSERT` statements do not necessarily run immediately when calling `persist()`. SQL execution timing can depend on flush, commit, key-generation strategies like `IDENTITY`, and the provider. After a rollback or serious transaction failure, end the unit of work and close the manager rather than reusing a context with hard-to-verify state.

### 2.4. An EntityManager Can Outlive a Single Transaction

```text
EntityManager:       |----------------------------------| close
Transaction 1:         | begin ---- commit |
Transaction 2:                             | begin --- commit |
Persistence context:  | continues managing entities unless detach/clear/close |
```

In the application-managed model, commit does not automatically detach every entity. Hence a manager kept alive too long can accumulate many objects, consume memory, and return previously loaded stale state. For independent tasks, the convention **one manager per unit of work or transaction** makes cleanup and data control clearer.

## 3. Why Must EntityManager Not Be Shared Across Threads?

`EntityManager` and its persistence context hold internal mutable state when loading data, building proxies, checking dirty state, or flushing SQL. The JPA specification **does not guarantee EntityManager is thread-safe**. Even seemingly read-only calls like `find()` can mutate context state or initialize data.

Example of a dangerous design:

```java
import jakarta.persistence.EntityManager;

public final class UnsafeCustomerService {
    private final EntityManager sharedEm;

    public UnsafeCustomerService(EntityManager sharedEm) {
        this.sharedEm = sharedEm;
    }

    public Customer find(long id) {
        return sharedEm.find(Customer.class, id);
    }
}
```

If a singleton `UnsafeCustomerService` holds a `sharedEm` created earlier via `createEntityManager()`, requests on multiple threads share the exact same physical instance. When one request closes or mutates the manager's state, other requests can fail and managed data can get mixed up. Putting a manager in a `static` field carries the same risk.

Do not rely on adding `synchronized` to individual methods to legitimize that design. Transaction lifecycles, lazy loading, and entity state can continue extending outside the synchronized block. The cleaner pattern is **each task owns its own manager**.

### 3.1. Correct Pattern: Service Shares Factory, Each Call Uses Its Own Manager

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.EntityManagerFactory;

public final class CustomerService {
    private final EntityManagerFactory factory;

    public CustomerService(EntityManagerFactory factory) {
        this.factory = factory;
    }

    public String getName(long id) {
        EntityManager em = factory.createEntityManager();
        try {
            Customer customer = em.find(Customer.class, id);
            return customer == null ? null : customer.getName();
        } finally {
            em.close();
        }
    }
}
```

A `CustomerService` with no other shared mutable state can be called by multiple threads because it holds only the **factory** and each call creates **its own manager**.

```text
Thread A                             Thread B
--------                             --------
service.getName(10)                  service.getName(10)
    |                                    |
factory.createEntityManager()        factory.createEntityManager()
    |                                    |
 emA + context A                      emB + context B
    |                                    |
 emA.close()                          emB.close()

             Shared EntityManagerFactory
                        |
                     Database
```

Both contexts can read the same `customers.id = 10` row without sharing an in-memory identity map or dirty state.

### 3.2. Thread Pools and Asynchronous Tasks

When processing in parallel, pass **IDs or DTOs**, then perform JPA access inside the task with the task's own manager:

```java
import java.util.ArrayList;
import java.util.List;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;

CustomerService service = new CustomerService(factory);
ExecutorService executor = Executors.newFixedThreadPool(4);

try {
    List<Future<String>> futures = new ArrayList<>();

    for (long id : List.of(10L, 11L, 12L, 13L)) {
        futures.add(executor.submit(() -> service.getName(id)));
    }

    for (Future<String> future : futures) {
        System.out.println(future.get());
    }
} finally {
    executor.shutdown();
}
```

The example assumes `factory` stays open while tasks use it and the application owning the factory closes it only after tasks complete. `Future.get()` can throw exceptions that callers must handle. Each task calling `getName` creates/closes its manager in `finally`.

Do not write:

```java
EntityManager em = factory.createEntityManager();

// Incorrect: tasks concurrently access the same physical manager.
executor.submit(() -> em.find(Customer.class, 10L));
executor.submit(() -> em.find(Customer.class, 11L));
```

If a unit of work needs a transaction, start and finish the transaction **inside the task**, or use a framework transaction manager scoped to the task. The submitting thread's transaction/context does not automatically transfer to executor threads.

**Virtual threads are no exception**: each virtual thread needs an appropriate persistence scope. Being able to spawn many threads does not mean the JDBC connection pool and database can handle unlimited parallel transactions.

## 4. Entity Lifecycle When the Manager Ends

A Java entity exists independently of whether it is currently managed by JPA. Common states:

```text
new / transient
      |
      | persist()
      v
   managed -------------------> removed
      |                          ^
      | close/clear/detach        | remove()
      v                          |
   detached -- merge() --> managed
               (returns managed object)
```

The diagram is a simplified illustration of common transitions. Example:

```java
Customer detached;

EntityManager first = factory.createEntityManager();
try {
    detached = first.find(Customer.class, 10L);
} finally {
    first.close();
}

// detached is still an ordinary Java object.
// Already loaded attributes can still be read:
String name = detached.getName();
```

After `first.close()`, modifying attributes on `detached` **is not automatically saved to the database by JPA**. To update, code must work with a new context inside an appropriate transaction. `merge(detached)` copies the detached object's state into a managed instance and **returns the managed instance**; the original object does not become managed itself.

### 4.1. Lazy Loading Risks

```java
EntityManager em = factory.createEntityManager();
PurchaseOrder order;

try {
    order = em.find(PurchaseOrder.class, 101L);
} finally {
    em.close();
}

// If the relationship is not initialized, this operation may fail:
String customerName = order.getCustomer().getName();
```

If `customer` is configured as lazy and has not been loaded yet, accessing it after the context closes can fail; Hibernate typically raises `LazyInitializationException`. Load needed data inside the unit of work via join fetch, entity graph, or projection and return a **DTO**:

```java
public record OrderSummary(Long id, String customerName) {}
```

A DTO built from fetched values can pass across layers or tasks without requiring an open context. Avoid extending manager scope all the way to the presentation layer merely to let arbitrary lazy accesses succeed.

## 5. Container-Managed EntityManager in Jakarta EE

In a **Jakarta EE** environment supporting JPA, the container can supply an `EntityManager` to a bean via `@PersistenceContext`:

```java
import jakarta.ejb.Stateless;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;

@Stateless
public class CustomerApplicationService {
    @PersistenceContext(unitName = "shopPU")
    private EntityManager em;

    public String getName(long id) {
        Customer customer = em.find(Customer.class, id);
        return customer == null ? null : customer.getName();
    }
}
```

With stateless EJBs, container-managed transactions default to `REQUIRED` when invoked through the container. The container binds a persistence context to the corresponding JTA transaction and manages its lifecycle. **Never call `em.close()`** on a container-injected manager; application code does not own the lifecycle of this reference.

A container-managed `EntityManager` is typically a reference coordinated by the container per active context. Thread safety when multiple requests invoke the bean relies on the **container contract**, not on assuming an `EntityManager` instance from `createEntityManager()` has become thread-safe.

### 5.1. Transaction-Scoped Context

This is the default scope:

```java
@PersistenceContext(
    unitName = "shopPU",
    type = jakarta.persistence.PersistenceContextType.TRANSACTION
)
private EntityManager em;
```

The context is normally linked to the JTA transaction. After the transaction finishes, entities managed by this context become detached unless belonging to another context.

```text
Transaction A                    Transaction B
     |                                |
Context A                        Context B
     |                                |
Customer#10                      Customer#10
     |                                |
   commit                           commit
     |                                |
Context A ends                   Context B ends
```

Even though each transaction has its own context, both transactions can still write to the same database row. That issue must be handled using concurrency control at the persistence/database layer.

### 5.2. Extended Context

In Jakarta EE, components with longer lifecycles—typically stateful session beans—can use an `EXTENDED` persistence context:

```java
import jakarta.ejb.Stateful;
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import jakarta.persistence.PersistenceContextType;

@Stateful
public class CheckoutWorkflow {
    @PersistenceContext(
        unitName = "shopPU",
        type = PersistenceContextType.EXTENDED
    )
    private EntityManager em;

    // Context can span multiple transactions of the workflow.
}
```

An extended context can keep entities managed across multiple calls/transactions to support multi-step workflows. It does not stretch a single transaction across every step, nor is it a global context shared by multiple users/threads. Longer scopes demand attention to memory, data modified by other transactions, and update conflicts.

## 6. Why Can a Spring Singleton Service Inject EntityManager?

In Spring/Spring Boot, services are usually singletons yet can still declare:

```java
import jakarta.persistence.EntityManager;
import jakarta.persistence.PersistenceContext;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerQueryService {
    @PersistenceContext
    private EntityManager em;

    @Transactional(readOnly = true)
    public String findName(long id) {
        Customer customer = em.find(Customer.class, id);
        return customer == null ? null : customer.getName();
    }
}
```

Standard Spring configuration injects a **framework-managed EntityManager proxy/reference**. When a call executes inside a transaction, the proxy routes to the actual `EntityManager` matching that transaction, typically bound to the current thread's context. Multiple requests can share the proxy reference in the singleton while actual managers per transaction are managed separately.

```text
Spring singleton CustomerQueryService
             |
      @PersistenceContext
       EntityManager proxy
             |
             +-- Transaction A --> actual EntityManager A
             |
             +-- Transaction B --> actual EntityManager B
```

This is why the distinction matters:

| Design | Conclusion |
| --- | --- |
| Singleton holding an actual `EntityManager` created via `factory.createEntityManager()` | **Wrong** when shared across threads. |
| Singleton holding a properly configured Spring-managed `@PersistenceContext` proxy | **Appropriate** under the framework's mechanism. |
| Jakarta EE bean using container-supplied `@PersistenceContext` | **Appropriate** under the environment's management contract. |

Spring `@Transactional` establishes transaction boundaries via framework mechanisms, usually proxies/interceptors. In single-database apps, Spring can use `JpaTransactionManager` without JTA. Also keep in mind self-invocation—a method in the same object calling another `@Transactional` method directly—can bypass the transaction interceptor in the default proxy model.

### 6.1. `@Async` Work Does Not Automatically Inherit the Request's Transaction

The calling thread's transaction and `EntityManager` are not automatically propagated into an `@Async` thread. The safe pattern is passing IDs and starting a transaction inside the async service:

```java
import org.springframework.scheduling.annotation.Async;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class CustomerAsyncService {
    private final CustomerUpdater updater;

    public CustomerAsyncService(CustomerUpdater updater) {
        this.updater = updater;
    }

    @Async
    public void renameInBackground(Long id, String name) {
        updater.rename(id, name);
    }
}

@Service
class CustomerUpdater {
    @PersistenceContext
    private EntityManager em;

    @Transactional
    public void rename(Long id, String name) {
        Customer customer = em.find(Customer.class, id);
        if (customer == null) {
            throw new IllegalArgumentException("Customer not found: " + id);
        }
        customer.rename(name);
    }
}
```

The example assumes the entity has a `rename` method, Spring async is enabled, and the components are Spring beans. Calling through the `CustomerUpdater` bean lets Spring's transaction interception apply under default rules. Real applications must handle async exceptions and limit concurrency appropriately. Never pass the originating request's `EntityManager` or managed entities to another task.

## 7. Not Sharing EntityManager Does Not Prevent Update Conflicts

Having a separate `EntityManager` per transaction protects **JPA's in-memory state**. However, if transactions read the same row concurrently, they can still cause a **lost update**:

```text
Time         Transaction A                 Transaction B
---------    ---------------------------   ----------------------------
t1           Read Customer#10 = "Lan"
t2                                         Read Customer#10 = "Lan"
t3           Change to "Lan A"
t4                                         Change to "Lan B"
t5           Commit
t6                                         Commit, may overwrite A
```

JPA supports **optimistic locking** with `@Version`:

```java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class Customer {
    @Id
    private Long id;

    private String name;

    @Version
    private Long version;

    protected Customer() {}

    public void rename(String newName) {
        this.name = newName;
    }
}
```

This is an illustrative class independent of earlier examples, focusing on the `version` field; in a real project configure ID generation and schema properly. When one transaction increments the version, another transaction attempting to commit against the old version can encounter an optimistic locking exception. The application decides whether to report the conflict, reload data, or retry **the entire unit of work** when business rules permit.

Other strategies such as `LockModeType.PESSIMISTIC_WRITE`, database constraints, and transaction isolation levels address different forms of contention. None of them makes a shared `EntityManager` thread-safe.

## 8. Overly Long Lifecycles: Memory and Stale Data

A persistence context typically acts as a **first-level cache** scoped to the `EntityManager`. If an import task loads or persists many objects in the same manager, the context can retain too many managed entities and increase dirty-checking overhead.

For batch imports in a `RESOURCE_LOCAL` persistence unit, you can flush and clear in chunks:

```java
EntityManager em = factory.createEntityManager();
EntityTransaction tx = em.getTransaction();

try {
    tx.begin();

    for (int i = 0; i < customersToImport.size(); i++) {
        em.persist(customersToImport.get(i));

        if ((i + 1) % 100 == 0) {
            em.flush();
            em.clear();
        }
    }

    tx.commit();
} catch (RuntimeException ex) {
    if (tx.isActive()) {
        tx.rollback();
    }
    throw ex;
} finally {
    em.close();
}
```

This example only illustrates reducing the number of managed entities and does not automatically enable JDBC batching. Certain key strategies like `IDENTITY` can limit batch insert capabilities. After `clear()`, previous entities become detached and are no longer tracked automatically.

A context living across multiple transactions can also retain objects holding previously loaded data. Calling `find()` again with the same ID may return the existing managed instance instead of automatically reading all latest column values. When fresh data is needed, review transaction boundaries, isolation levels, `refresh()`, or `clear()`; do not hold managers across requests merely to reduce instantiation count.

## 9. Common Mistakes and How to Fix Them

| Scenario | Cause | Resolution |
| --- | --- | --- |
| Singleton holds a manually created `EntityManager`. | Multiple requests use the same stateful non-thread-safe manager. | Hold `EntityManagerFactory`; create managers per task, or use a framework-managed proxy. |
| Forgetting `close()` on exception. | Missing `finally` or unclear ownership. | Wrap manager lifecycle in `try/finally`. |
| Manually closing a `@PersistenceContext`-injected manager. | Closing a resource owned by the environment. | Let container/Spring close it according to scope. |
| Accessing lazy association after returning entity from service. | Context has ended; data wasn't loaded. | Load required data inside transaction; return DTO/projection. |
| `TransactionRequiredException` when writing data. | No active suitable transaction or manager hasn't joined transaction. | Align transaction boundaries and transaction management mode. |
| `@Async` does not see the request's transaction. | Context does not automatically cross to the new thread. | Pass ID/DTO; open the task's own transaction and context. |
| Lost update despite each request having its own manager. | Two valid transactions contend on the same row. | Use `@Version`, locking, or an appropriate isolation level. |
| Memory grows when importing many records. | Context accumulates many managed entities. | Chunk work, flush/clear as needed, or use bulk operations. |
| `find()` returns stale values. | Context identity map or transaction/isolation semantics. | Adjust scope, `refresh()`, and data consistency needs. |

### Should `ThreadLocal` Be Used to Hold EntityManager?

You can build a `ThreadLocal<EntityManager>` holder yourself, yet doing so forces the application to handle allocation, transactions, rollbacks, closing managers, and `ThreadLocal.remove()` when thread pools reuse threads. Missing cleanup allows one request to leak into the next. In Spring, using `@Transactional` and `@PersistenceContext` typically avoids managing such intricate boundaries manually.

### Can Repositories Hold an EntityManager?

An application-managed repository can hold a **factory** and create/close managers for explicit units of work. A Spring/container-managed repository can inject a **proxy/managed reference** of the manager. Do not let a singleton repository hold a manually created physical manager shared across requests.

When multiple repositories participate in one business operation, transaction boundaries should be established at the service layer. If each repository opens its own transaction unintentionally, changes meant to be atomic can split apart.

### Do Read-Only Operations Need to Care About Lifecycle?

Yes. `SELECT` queries can still populate managed entities, use the first-level cache, initialize proxies, or consume connections. An application-managed `EntityManager` must still be closed after reading, and a physical manager must never be used concurrently merely because code does not call `persist()` or `remove()`.

## 10. Designing EntityManager Boundaries in a System

When designing the architecture, answer four questions:

1. **Who creates and closes the factory?** Bootstrap code or framework manages the long-lived `EntityManagerFactory` per persistence unit.
2. **Who creates and closes the manager?** The application owns `createEntityManager()` instances; the container/framework owns injected references and their contexts.
3. **Who starts and ends transactions?** `RESOURCE_LOCAL` uses `EntityTransaction`; JTA or Spring uses the appropriate transaction manager.
4. **What data leaves the context?** Pass IDs/DTOs to the web tier, queues, or async tasks; any operations needing managed entities must stay within an appropriate persistence scope.

```text
                Multiple HTTP requests / tasks
                            |
                        Service layer
                    Transaction boundary
                            |
             +--------------+--------------+
             |                             |
       Request / Task A              Request / Task B
       EntityManager A               EntityManager B
       Context A                     Context B
             |                             |
             +--------------+--------------+
                            |
                  EntityManagerFactory
                            |
                    Persistence Unit
                            |
                         Database
```

With Spring, a service can hold a shared proxy while actual managers are coordinated per transaction. With Java SE application-managed code, each unit of work explicitly creates and closes its manager. In both approaches, **never allow two threads to operate concurrently on the same physical EntityManager**.

## 11. Key Takeaways

- **`EntityManagerFactory` is designed to be shared across threads** and typically lives with the application; **an actual `EntityManager` is not thread-safe** and must be properly scoped.
- **Manager and transaction are not identical**: `commit()` does not automatically close an application-created manager; `flush()` does not mean commit.
- **Application-managed** requires calling `createEntityManager()` and `close()`; **container-managed** delegates manager/context lifecycle to the environment.
- **A `@PersistenceContext` proxy in Spring or managed reference in Jakarta EE** differs from storing a physical manager in a singleton.
- **Async tasks do not inherit transactions/contexts** automatically; pass IDs/DTOs and perform persistence inside the task's own scope.
- **Independent contexts do not prevent lost updates** in the database; design transactions, `@Version`, or locking properly.
- **Overly long contexts increase memory and stale-data risks**. Limit lifecycles, manage lazy loading, and use flush/clear as needed.

When it is clear who creates, who closes, who commits, and which thread owns each context, the JPA layer becomes far easier to maintain, avoids improper resource sharing, and handles concurrent requests cleanly.
