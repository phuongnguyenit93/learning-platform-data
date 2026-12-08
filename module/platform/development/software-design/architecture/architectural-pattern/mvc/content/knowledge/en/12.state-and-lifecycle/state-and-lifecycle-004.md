# Thread Safety When a Controller Handles Concurrent Requests

In an MVC web application, many users can send requests at the same time. One person views a product list, another updates a shopping cart, while another is checking out. The server may process these requests on multiple execution threads that overlap in time. Therefore, Controllers, services, and shared objects must be designed not to mix data between requests, overwrite each other's changes, or break business rules.

Spring MVC typically manages Controllers as singleton beans: one instance is used by many requests. That does not mean Spring automatically serializes every call to the Controller. A handler method can be invoked concurrently by multiple threads. Safe design generally keeps Controllers and services free of request state in fields, uses local data or immutable objects, and protects mutable state with appropriate synchronization mechanisms.

## 1. Concurrency in an MVC Web Application

**Concurrency** is a situation where multiple tasks have overlapping execution progress or need to access shared resources. **Parallelism** is when multiple tasks literally run at the same instant on multiple cores or processors. A web server can handle requests concurrently even if some tasks take turns on the same core.

In a Servlet environment, the container typically uses a thread pool to process requests. When a request reaches Spring MVC, `DispatcherServlet` locates the handler and invokes the Controller method on the corresponding worker thread. Another request may concurrently invoke the same method on the same Controller instance.

~~~mermaid
flowchart TD
    R1[User A Request] --> T1[Worker Thread 1]
    R2[User B Request] --> T2[Worker Thread 2]
    R3[User C Request] --> T3[Worker Thread 3]
    T1 --> D[DispatcherServlet]
    T2 --> D
    T3 --> D
    D --> C[Singleton Controller]
    C --> S[Service]
    S --> DB[(Database)]
~~~

The diagram shows that multiple threads can invoke the same Controller and service. The container manages the request lifecycle and worker threads, while the application is responsible for protecting its own shared state.

A typical request has its own request and response objects. Data attached to request attributes normally belongs to that request. However, singleton beans, shared caches, static variables, external resources, and HTTP sessions can be accessed concurrently by multiple requests.

## 2. Why Are Controllers Usually Singletons?

In Spring, beans default to singleton scope within the `ApplicationContext`. Spring creates one Controller instance and reuses that instance to serve many requests. This saves instantiation overhead and fits stateless Controllers well.

Example of a structurally safe Controller:

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProductController {
    private final ProductService productService;

    public ProductController(ProductService productService) {
        this.productService = productService;
    }

    @GetMapping("/products/{id}")
    public ProductResponse detail(@PathVariable long id) {
        Product product = productService.findById(id);
        return ProductResponse.from(product);
    }
}
~~~

The Controller holds only an immutable dependency reference in a field. The ID, product, and response belong to the current invocation and are stored in parameters or local variables. Request A and Request B do not overwrite each other's ID.

A singleton Controller has no issue merely because multiple threads call it simultaneously. Problems arise when threads concurrently read/write mutable state without proper protection.

## 3. Do Not Store Request Data in Controller Fields

This is a common mistake:

~~~java
@RestController
public class UnsafeReportController {
    private long currentUserId;

    @GetMapping("/reports/{id}")
    public ReportResponse report(
            @PathVariable long id,
            @AuthenticationPrincipal CurrentUser user
    ) {
        currentUserId = user.id();
        Report report = reportService.findForUser(id, currentUserId);
        return ReportResponse.from(report);
    }
}
~~~

Suppose Request A from user 10 sets `currentUserId = 10`. Before A uses that value, Request B from user 20 may set `currentUserId = 20`. When Request A continues, it may query using B's ID. The result is wrong data or, worse, a data leak between users.

Keep request data in parameters and local variables:

~~~java
@RestController
public class ReportController {
    private final ReportService reportService;

    public ReportController(ReportService reportService) {
        this.reportService = reportService;
    }

    @GetMapping("/reports/{id}")
    public ReportResponse report(
            @PathVariable long id,
            @AuthenticationPrincipal CurrentUser user
    ) {
        Report report = reportService.findForUser(id, user.id());
        return ReportResponse.from(report);
    }
}
~~~

Local variables belong to the method invocation. Each handler call has its own stack frame, so another request cannot directly write to that invocation's local variables. The object referenced by a local variable could still be a shared object; therefore, you must also consider the lifecycle and mutability of the referenced object.

## 4. Identifying Risky Shared State

When reviewing a Controller or service, classify the data:

| Data Category | Examples | How to Handle |
|---|---|---|
| Request parameters | ID, query, form DTO | Receive via handler parameters or request object |
| Local variables | Query results within one call | Keep within method scope |
| Immutable dependencies | Repositories, services, mappers | Inject via constructor; never reassign reference |
| Shared mutable objects | Caches, lists, counters, runtime config | Use concurrent structures or proper synchronization |
| User state | Shopping cart, selections, wizard | Partition by user/session and enforce access control |
| Persistent state | Orders, inventory, balances | Protect with transactions and storage-layer concurrency control |

Not every field is dangerous. A `final` field referencing a stateless service is usually appropriate. However, `final` only prevents reassigning the reference; it does not make the referenced object immutable or thread-safe.

For instance, a `final` field holding an `ArrayList` can still be modified concurrently by multiple threads adding or removing elements. Evaluate the behavior of the underlying object, not just the `final` keyword.

## 5. Race Conditions and Lost Updates

A race condition occurs when the outcome depends on the order or timing of threads accessing shared state. A classic case is a lost update: two requests read the same stale value, each computes a new value and writes it back; one update gets overwritten.

Suppose current inventory is 5:

1. Request A reads inventory 5.
2. Request B also reads inventory 5.
3. A orders 4 and writes remaining inventory 1.
4. B orders 3 based on the stale value 5 and writes remaining inventory 2.

The final result is 2, even though total quantity sold is 7. The system has oversold beyond initial inventory.

~~~mermaid
sequenceDiagram
    participant A as Request A
    participant B as Request B
    participant DB as Inventory
    A->>DB: Read available = 5
    B->>DB: Read available = 5
    A->>A: Compute 5 - 4 = 1
    B->>B: Compute 5 - 3 = 2
    A->>DB: Write available = 1
    B->>DB: Write available = 2
    Note over DB: One update is overwritten
~~~

Having a separate Controller invocation per request does not prevent race conditions on shared data. If state lives in a database, transaction and concurrency mechanisms suited to the business requirements must be used.

## 6. Thread Safety of Java Data Structures

Standard collections like `ArrayList`, `HashMap`, and `HashSet` are not designed for arbitrary concurrent reads/writes by multiple threads without synchronization. If multiple requests mutate a shared collection concurrently, lost updates, inconsistent data, or iteration failures can occur.

Java provides options:

- `ConcurrentHashMap` for a shared map with thread-safe individual operations.
- `CopyOnWriteArrayList` when reads vastly outnumber very infrequent updates.
- `BlockingQueue` for work handoff between producers and consumers.
- `AtomicInteger`, `AtomicLong` for atomic updates on a single variable.
- `synchronized`, `Lock`, or other synchronization mechanisms when a group of operations must execute as a unit.

The `volatile` keyword can ensure threads see the latest value of a variable and establish necessary memory ordering relationships for suitable cases, such as a stop flag. However, `volatile` does not make read-modify-write operations like `count++` atomic and does not protect an invariant spanning multiple fields. If you need to increment a counter, use `AtomicLong`; if you need to protect multiple steps, use a lock or an appropriate transactional mechanism.

Shared counter example:

~~~java
import java.util.concurrent.atomic.AtomicLong;

public final class RequestCounter {
    private final AtomicLong count = new AtomicLong();

    public long increment() {
        return count.incrementAndGet();
    }

    public long current() {
        return count.get();
    }
}
~~~

If you use `long count` and write `count++`, the operation actually consists of read, add, and write. Two threads can read the same value and write the same result, losing an increment. `AtomicLong` provides an atomic increment operation.

However, concurrent structures only guarantee operations according to their contract. For example, `if (!map.containsKey(key)) map.put(key, value)` is still a sequence of two separate operations; two threads can both observe the key as absent. Use `putIfAbsent`, `computeIfAbsent`, or an appropriate synchronized block when compound behavior is required.

## 7. Protecting a Group of Operations in Memory

When an invariant spans multiple fields or requires a check-then-act sequence, per-field atomics alone are not enough. You must protect the entire read–check–write operation.

In-memory reservation example:

~~~java
public final class InMemoryInventory {
    private int available;

    public InMemoryInventory(int initialAvailable) {
        if (initialAvailable < 0) {
            throw new IllegalArgumentException("Invalid inventory");
        }
        this.available = initialAvailable;
    }

    public synchronized boolean reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }

        if (available < quantity) {
            return false;
        }

        available -= quantity;
        return true;
    }

    public synchronized int available() {
        return available;
    }
}
~~~

The `synchronized` keyword ensures only one thread at a time executes the bodies of synchronized methods on the same instance. Checking inventory and decrementing quantity are inside the same protected region, so two requests cannot concurrently pass the check based on the same stale value.

This example protects only a single instance within a single JVM process. If the application runs multiple instances or data lives in a database, `synchronized` does not protect across other processes. In that case, storage-layer concurrency control or a shared coordination service is needed.

Do not lock too broadly. Holding a lock while calling an external API or executing slow network queries forces other requests to wait and reduces throughput. Keep critical sections short, wrapping only the operations that need protection.

## 8. Singleton Services Must Also Be Designed Safely

Controllers typically call application services or domain services. If a service is a singleton and keeps mutable per-request state, the exact same bugs occur even if the Controller has no state fields.

Unsafe service example:

~~~java
@Service
public class UnsafeCheckoutService {
    private CheckoutCommand currentCommand;

    public Order checkout(CheckoutCommand command) {
        currentCommand = command;
        validate(currentCommand);
        return createOrder(currentCommand);
    }
}
~~~

Two requests can overwrite `currentCommand`. Pass data through parameters and keep the service stateless:

~~~java
@Service
public class CheckoutService {
    private final OrderRepository orders;
    private final InventoryService inventory;

    public CheckoutService(
            OrderRepository orders,
            InventoryService inventory
    ) {
        this.orders = orders;
        this.inventory = inventory;
    }

    @Transactional
    public Order checkout(CheckoutCommand command) {
        inventory.reserve(command.productId(), command.quantity());
        Order order = Order.create(command);
        return orders.save(order);
    }
}
~~~

The service uses dependencies injected via constructor and local variables for invocation data. This structure is easy to test and has minimal shared state needing synchronization. The example still requires ensuring `InventoryService` uses a safe inventory update mechanism at the storage layer.

## 9. Transactions Do Not Automatically Solve Every Race Condition

Transactions group storage operations into a single commit or rollback unit. However, simply adding `@Transactional` does not mean two concurrent transactions cannot overwrite each other. The outcome also depends on isolation level, query types, locking, and how the application updates data.

For instance, two transactions can both read inventory 5 and both write a new value if the update statement lacks a lock or version condition. A transaction can ensure each write is atomic, but it does not automatically enforce the rule "do not oversell inventory" if the read–modify–write logic still has a race.

Common isolation levels:

| Isolation | Overview Characteristics | Considerations |
|---|---|---|
| READ UNCOMMITTED | Can read uncommitted data | Rarely used for business logic requiring reliability |
| READ COMMITTED | Reads only committed data | One transaction can read a different value on a subsequent read |
| REPEATABLE READ | Read rows remain more stable within the transaction | Exact behavior and phantoms depend on the DBMS |
| SERIALIZABLE | Aims for equivalence to serial execution | May reduce throughput and cause retries on conflict |

Isolation level names have standard meanings, but detailed behavior and implementation mechanisms differ across database management systems. Rely on your DBMS documentation and test with realistic contention scenarios.

## 10. Optimistic Locking with JPA

Optimistic locking is suitable when conflicts are infrequent. An entity has a version field; upon update, JPA checks whether the version in the database still matches the version that was read.

~~~java
import jakarta.persistence.Entity;
import jakarta.persistence.Id;
import jakarta.persistence.Version;

@Entity
public class InventoryItem {
    @Id
    private Long productId;

    private int available;

    @Version
    private long version;

    protected InventoryItem() {
    }

    public void reserve(int quantity) {
        if (quantity <= 0) {
            throw new IllegalArgumentException("Quantity must be greater than 0");
        }
        if (available < quantity) {
            throw new InsufficientStockException();
        }
        available -= quantity;
    }
}
~~~

If two transactions read version 7, the first transaction commits and bumps the version to 8. The other transaction, updating under the condition that version is still 7, fails to update and receives an optimistic locking error. The application can ask the client to reload data or retry according to policy.

Do not blindly retry indefinitely. If business rules require the user to reconfirm quantity or price after a conflict, return a clear conflict error, typically HTTP 409. Automatic retries are only appropriate when the operation can be safely repeated and the number of attempts is bounded.

## 11. Pessimistic Locking and Conditional Updates

Pessimistic locking locks data in the database so competing transactions must wait or fail when accessing under conflicting modes. With JPA, a repository can declare a write lock:

~~~java
import jakarta.persistence.LockModeType;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Lock;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;

import java.util.Optional;

public interface InventoryRepository
        extends JpaRepository<InventoryItem, Long> {

    @Lock(LockModeType.PESSIMISTIC_WRITE)
    @Query("select i from InventoryItem i where i.productId = :id")
    Optional<InventoryItem> findForUpdate(@Param("id") long productId);
}
~~~

The service invokes this method inside a transaction, then checks and updates inventory. Locks should be held only within the transaction and released when the transaction ends. Pay attention to timeouts, deadlocks, and lock acquisition ordering across multiple records.

For a simple update, a conditional SQL statement can be more efficient than read-then-write:

~~~sql
UPDATE inventory
SET available = available - :quantity
WHERE product_id = :productId
  AND available >= :quantity;
~~~

The application checks the affected row count. If one row is updated, the reservation succeeded; if zero rows are updated, the product does not exist or inventory is insufficient under the condition. Before running the statement, you must still validate that `quantity` is greater than 0 and distinguish resource-not-found from out-of-stock if the contract requires it.

## 12. Spring Scopes and Request/Session State

Spring supports multiple bean scopes. Choose a scope based on data lifecycle, but scope does not replace concurrency design.

| Scope | Lifecycle | Concurrency Notes |
|---|---|---|
| singleton | One instance in `ApplicationContext` | May be accessed by many requests simultaneously; avoid mutable request state |
| prototype | Creates a new instance each time requested from container | If injected directly into a singleton, the injected instance usually remains the single one created at singleton startup |
| request | One instance per HTTP request | Suitable for request-bound data; not shared across requests |
| session | One instance per HTTP session | Multiple requests/tabs in the same session can still access concurrently |
| application | One instance bound to `ServletContext` | Application-wide shared state; must be protected like a singleton |

You can use `@RequestScope` for objects that live only during one request or `@SessionScope` for session-bound data. When injecting a narrower-scoped bean into a singleton, Spring typically needs a scoped proxy or `ObjectProvider` to resolve the lifecycle-appropriate instance.

Specifically, session scope does not mean only one request runs at a time. A user can open two tabs and send two simultaneous requests with the same session. If both requests update a mutable object in the session, a race condition can still happen. Use immutable structures, synchronization, or an appropriate versioned update mechanism.

## 13. ThreadLocal Is Not the Default Solution for Request State

`ThreadLocal` stores values specific to each thread, which can be useful for technical contexts such as certain logging mechanisms. However, thread pools reuse threads across many requests. If values are not cleared promptly, data from a previous request can leak into a subsequent request running on the same thread.

Additionally, a request can switch to another thread when using async processing. `ThreadLocal` does not automatically propagate data to new threads. Therefore:

- Prefer passing required data through parameters.
- Use framework-managed context propagation mechanisms when truly needed.
- If using `ThreadLocal` directly, always remove it in `finally` and verify behavior when requests go async or dispatch multiple times.
- Do not use `ThreadLocal` as a replacement for authentication/session or to hold business data.

Spring Security manages `SecurityContext` per thread and integrates with the request lifecycle. When using async, configure the appropriate context propagation mechanism rather than assuming `ThreadLocal` automatically follows the task.

## 14. Async Processing and Transactions

Spring MVC can process requests asynchronously via `Callable`, `DeferredResult`, or other async mechanisms. When work switches to another thread, consider:

- Controllers/services must not assume the same thread from start to finish.
- Local variables of an invocation still belong to that invocation, but shared objects still need to be thread-safe.
- `ThreadLocal` and `SecurityContext` may not propagate automatically without proper integration.
- Transactions bound to a thread in standard Spring configurations do not automatically transfer to another thread.
- Background tasks need to open their own transactions when transactional data access is needed.

For instance, an `@Async` method invoked after a request begins runs on an executor thread. If that method requires a transaction, declare appropriate transaction boundaries on the async method or the service it calls. Do not rely on the original request thread's transaction.

Do not hold a transaction or database lock while waiting for a long network operation unless necessary. Long transactions increase lock hold times and system contention risks.

## 15. External Side Effects and Idempotency

Concurrent requests do not just compete for in-memory or database data. They can also concurrently send emails, call payment gateways, generate invoices, or emit events.

Measures to consider:

- Use idempotency keys for operations a client might send repeatedly, such as creating a payment.
- Store processing outcomes tied to the key so duplicate requests receive the recorded result instead of repeating the side effect.
- Use unique constraints or business keys to prevent creating duplicate records.
- Only trigger external side effects after primary data has committed when required.
- Use the Transactional Outbox pattern when events must be durably recorded alongside the business transaction.
- Design idempotent consumers because message brokers may deliver events multiple times.

Redirecting after POST helps reduce browser form resubmissions on refresh, but it does not replace idempotency. Two POST requests can arrive concurrently before the browser receives the redirect.

## 16. Testing Thread Safety

Concurrency tests need to create scenarios where multiple threads access state simultaneously. Avoid relying solely on `Thread.sleep` hoping a race condition appears; use `CountDownLatch`, `CyclicBarrier`, or an executor to coordinate start timing.

Example testing an in-memory reservation holder:

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;

import java.util.concurrent.CountDownLatch;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Future;
import java.util.ArrayList;
import java.util.List;

import org.junit.jupiter.api.Test;

class InMemoryInventoryTest {
    @Test
    void concurrentReservationsNeverMakeStockNegative() throws Exception {
        InMemoryInventory inventory = new InMemoryInventory(10);
        int workers = 20;
        CountDownLatch ready = new CountDownLatch(workers);
        CountDownLatch start = new CountDownLatch(1);
        ExecutorService pool = Executors.newFixedThreadPool(workers);

        try {
            List<Future<Boolean>> results = new ArrayList<>();
            for (int i = 0; i < workers; i++) {
                results.add(pool.submit(() -> {
                    ready.countDown();
                    start.await();
                    return inventory.reserve(1);
                }));
            }

            ready.await();
            start.countDown();

            int successful = 0;
            for (Future<Boolean> result : results) {
                if (result.get()) {
                    successful++;
                }
            }

            assertEquals(10, successful);
            assertEquals(0, inventory.available());
        } finally {
            pool.shutdownNow();
        }
    }
}
~~~

The example above illustrates concurrency testing for an in-memory instance. For databases, integration tests must use multiple independent transactions concurrently updating a record or placing orders. Running tests inside a single test-framework-managed transaction may fail to reproduce real contention between transactions.

Scenarios to verify:

1. Multiple requests updating the same resource concurrently do not lose updates.
2. Two requests reserving the same stock cannot drive inventory negative.
3. The same idempotency key does not create two transactions.
4. Two different sessions do not see each other's private state.
5. Multiple tabs in the same session do not unintentionally overwrite session state.
6. Optimistic lock conflicts are handled and return an appropriate result.
7. Async tasks do not depend on the request thread's transaction or `ThreadLocal`.
8. Mid-step failures do not leave partial corrupt state behind.

## 17. Observing Concurrency Bugs at Runtime

Race conditions can be hard to reproduce. Add appropriate observability:

- Log correlation IDs or request IDs to stitch together log lines belonging to the same request.
- Record connection pool wait times, lock timeouts, and transaction durations.
- Monitor optimistic locking errors, deadlocks, retries, and conflicts.
- Capture thread dumps when the application has many threads waiting on locks or the executor is congested.
- Monitor active task counts and executor queue sizes.
- Never log tokens, passwords, or sensitive data just to debug concurrency.

Logs should help distinguish two requests and event ordering without exposing identities or data outside authorized scope. For critical data, audit events should include business identifiers and commit timestamps.

## 18. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Storing user ID or current DTO in a Controller field | Other requests overwrite data | Use parameters and local variables |
| Singleton service holding a mutable command | Data across invocations gets mixed | Design stateless services |
| Using shared `ArrayList`/`HashMap` without protection | Race conditions and inconsistent data | Use concurrent collections or synchronization |
| Thinking `final` means thread-safe | Internal mutable object is still modified | Use immutable objects or internal protection |
| Just adding `@Transactional` to solve lost updates | Two transactions can still overwrite each other | Use locking, isolation, or conditional updates |
| Using `synchronized` in one instance to protect multiple servers | Other instances do not share the same lock | Protect at the DB or shared coordination service |
| Assuming session scope only ever has one request | Multiple tabs in the same session can still run concurrently | Protect mutable session state |
| Using `ThreadLocal` without cleanup | Data leaks to another request on the thread pool | Clean up in `finally` or use framework context propagation |
| Switching to `@Async` while expecting the old transaction | Task runs outside the intended transaction | Open a dedicated transaction at the async boundary |
| Relying on PRG to prevent duplicate requests | Two POSTs can still arrive concurrently | Use idempotency keys and business constraints |

## 19. Thread-Safe Controller Design Checklist

Before deploying Controllers and services into a multi-request environment, check:

- Is the Controller holding per-request data in fields?
- Do singleton fields reference shared mutable objects?
- Does any service hold commands, users, entities, or results from a previous call in fields?
- Are user and request data passed through parameters or contexts with clear lifecycles?
- Do shared collections and caches have appropriate concurrency mechanisms?
- Are multi-field invariants protected as an atomic operation?
- Do database updates guard against lost updates and overselling?
- Are transactions and isolation levels suitable for the DBMS in use?
- Are optimistic locks, pessimistic locks, unique constraints, or idempotency keys needed?
- Have session and async processing been reviewed for concurrent requests and multiple threads?
- Do tests create truly competing transactions or threads?
- Are logs and metrics sufficient to diagnose conflicts without leaking sensitive data?

A thread-safe Controller is usually a Controller that stores no request state in its shared instance. However, making the Controller stateless alone is not enough: services, caches, sessions, and databases must also have clear concurrency policies. Protect data where it is shared and place locking or transaction mechanisms close to the invariants that must be maintained. That enables concurrent requests to be processed without mixing user data, losing updates, or violating business rules.
