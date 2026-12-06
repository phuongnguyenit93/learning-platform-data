# Background and Asynchronous Tasks Need Their Own Context and Transaction

## 1. The Problem: Request Finishes While Database Work Continues

In a Spring application using Hibernate ORM, not every business operation finishes before the HTTP response is returned. Common tasks include:

- Processing import files with tens of thousands of rows.
- Generating reports or exporting data.
- Sending notifications after an order is confirmed.
- Synchronizing data with another system.
- Processing queues or events.
- Running scheduled jobs to close expired orders, clean up data, and compute metrics.
- Running post-commit computations after a primary transaction finishes.

An error-prone approach is taking an entity or `EntityManager` from an HTTP request and handing it to a background thread:

```java
@Transactional
public void createOrder(CreateOrderRequest request) {
    PurchaseOrder order = orderRepository.save(toEntity(request));

    // Wrong if the task uses the request's entity or session.
    CompletableFuture.runAsync(() -> {
        order.getLines().size();
        order.setStatus(OrderStatus.PROCESSED);
    });
}
```

This snippet has at least four problems:

1. `CompletableFuture.runAsync` by default runs on another executor, **without carrying the request's transaction**.
2. `order` may hold lazy associations or Hibernate proxies bound to the original thread's Persistence Context.
3. `order.setStatus(...)` in the background thread will not be dirty-checked by the already-ended request transaction.
4. The task may run **before the Order-creating transaction commits**, failing to find the row or reading unexpected state.

This is a **context and transaction boundary** bug, not merely a Java thread synchronization issue.

This lesson explains why each background task must define its own Persistence Context, transaction, security/tenant context, and lifecycle, then presents implementation patterns using `@Async`, `@Scheduled`, Spring events, `TransactionTemplate`, and transactional outboxes.

## 2. What Does "Context" Include Here?

The word "context" carries multiple meanings. Never lump everything into one object copyable across threads:

| Context Type | What It Holds | Automatically Travels with `@Async` Thread? |
|---|---|---|
| Hibernate Persistence Context | Managed entities, identity map, snapshots, dirty checking | **No** |
| Database transaction | Connection/transaction resources, commit/rollback boundary | **No**, in standard thread-bound transaction models |
| Spring transaction synchronization | Thread-bound resources and transaction synchronizations | **No** |
| HTTP request context | Request attributes, request-scoped beans | Should not be assumed |
| Security context | Principal, authentication, authorities | Not guaranteed by default; has separate propagation mechanisms |
| Tenant context | Tenant ID, schema routing, Hibernate filters | Architecture-dependent; must be set explicitly |
| Logging/tracing context | MDC, trace ID, correlation ID | Needs explicit propagation |
| Application job context | Job ID, retry count, checkpoint, business parameters | Should be passed explicitly/persisted |

A background task may need **certain information from the request**, such as `orderId`, `tenantId`, `initiatedByUserId`, and `traceId`. Yet it must never inherit the request's live transaction, `Session`, JDBC `Connection`, or live entity graph.

### Core Principle

**Pass required data/identifiers; create or acquire dedicated resources on the worker thread.**

```text
HTTP request thread                          Worker thread
-------------------                          -------------
Validate request
Start transaction A
Persist Order
Commit transaction A
        |
        +--- orderId / tenantId / jobId ---> Start transaction B
                                            Load Order by ID
                                            Check current state
                                            Update entity
                                            Commit transaction B
```

Transactions A and B may be related in business logic, yet they are **not the same transaction**.

## 3. Hibernate's Persistence Context Is Tied to One Unit of Work

Inside a normal JPA transaction:

```java
@Transactional
public void updateOrder(long orderId) {
    PurchaseOrder order = entityManager.find(
        PurchaseOrder.class, orderId
    );

    order.setStatus(OrderStatus.PROCESSED);
    // Hibernate dirty checking at flush/commit.
}
```

`order` is a managed instance in that transaction/service operation's Persistence Context. Hibernate keeps an identity map, tracks modifications, and emits SQL `UPDATE` on flush.

After the transaction/context closes, the instance becomes detached; an unloaded lazy collection no longer has a valid `Session` to initialize it.

### Session and EntityManager Are Not Thread-Safe Resources

Never share a `org.hibernate.Session` instance or a **concrete EntityManager** across multiple threads concurrently. They are stateful resources not designed for arbitrary concurrent manipulation.

```java
// Do not do this:
Session session = sessionFactory.openSession();

executor.submit(() -> session.find(Order.class, 1L));
executor.submit(() -> session.find(Order.class, 2L));
```

Both tasks touch the same `Session`, risking concurrency errors, corrupted transaction/flush state, or inconsistent state.

### Then Is `@PersistenceContext` in a Singleton Service Safe?

In Spring, a field injected with `@PersistenceContext` is normally a **shared proxy** resolving the `EntityManager` for the current thread/transaction:

```java
@Service
public class OrderService {
    @PersistenceContext
    private EntityManager entityManager;
}
```

Injecting this proxy into a singleton Spring bean is standard. What is unsafe is **extracting a concrete EntityManager, concrete Session, or managed entities from one unit of work and passing them to another thread**.

## 4. Transactions in Spring Are Normally Thread-Bound

In Spring imperative transaction management, `JpaTransactionManager` or the matching transaction manager binds resources and transaction state to the executing thread via transaction synchronization.

```java
@Transactional
public void handleRequest() {
    // Transaction A on the request thread.

    executor.execute(() -> {
        // Another thread is NOT automatically inside transaction A.
    });
}
```

`@Transactional` on the caller **does not extend the transaction onto another thread**.

If the task uses JPA, it needs its own transaction/`EntityManager` when starting database work.

### Are There Exceptions?

Reactive applications use a different transaction model based on Reactor Context rather than Java `ThreadLocal`. This lesson focuses on **Spring MVC / imperative Spring Data JPA / Hibernate ORM**; do not apply thread-bound rules to explain all reactive transactions.

In standard Spring JPA, design around this principle:

> Every worker invocation performs DB work inside a transaction opened by the worker/its service itself, never reusing a request transaction from another thread.

## 5. Three Timestamps to Understand When Spawning an Asynchronous Task

```text
T0 — Request starts transaction.
T1 — Request persists Order and submits async task.
T2 — Worker starts executing.
T3 — Request commits.
```

There is no guarantee `T3 < T2` if the task is submitted before commit. A fast scheduler can run at T2 while the new `Order`:

- Has not yet flushed.
- Has flushed yet has not committed.
- Is not yet visible under another transaction's isolation.
- Later rolls back.

Race-prone example:

```java
@Transactional
public void createOrder(CreateOrderRequest request) {
    PurchaseOrder order = repository.save(toEntity(request));
    asyncProcessor.processAsync(order.getId()); // May run before commit.
}
```

The worker using transaction B to call `findById(orderId)` may find no row or read unexpected state.

### Guarantees Must Be Explicit

If the task may run only after the order **commits successfully**, use an appropriate after-commit mechanism or transactional outbox. Never patch with `Thread.sleep(1000)`: commit and scheduler timing are nondeterministic.

## 6. @Async Is Asynchronous Execution, Not @Transactional

Spring provides `@Async` to run a method on an executor:

```java
@Service
public class NotificationDispatch {

    @Async("applicationExecutor")
    public CompletableFuture<Void> notifyOrder(long orderId) {
        // Runs on a worker thread managed by the executor.
        return CompletableFuture.completedFuture(null);
    }
}
```

`@Async` **does not automatically open a database transaction**. If the worker reads/writes via JPA, declare a transaction boundary or call a transactional service.

When an `@Async` method is invoked through a Spring proxy, the caller normally returns immediately (or receives a `Future`) while work runs on another thread. Still, because of proxy/advisor lifecycles, never assume every Java call to an annotated method executes asynchronously.

## 7. @Transactional Is a Transaction, Not Background Execution

`@Transactional`:

```java
@Transactional
public void updateStatus(long orderId) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();
    order.setStatus(OrderStatus.PROCESSED);
}
```

in Spring proxy mode starts or joins a transaction on **the thread executing the method**.

It does not:

- Spawn a background thread.
- Transfer transactions across executors.
- Guarantee proxy interception if called via `this`.
- Roll back external side effects alongside the DB.

### REQUIRED and REQUIRES_NEW

By default, `@Transactional` uses `REQUIRED` propagation: join an existing suitable transaction on the current thread, or open a new one if none exists.

On a worker thread genuinely separated from the request, **no request transaction exists**, so `REQUIRED` already opens a new transaction.

`REQUIRES_NEW` is useful to **explicitly isolate** a transaction even when the current thread already has another transaction; it is not an "async switch." Overusing it increases connection demand when an outer transaction suspends and the inner needs another connection.

## 8. Self-Invocation Bug: Annotations Are Not Applied Through `this`

Example:

```java
@Service
public class OrderService {

    public void start(long id) {
        this.processAsync(id);
    }

    @Async("applicationExecutor")
    @Transactional
    public void processAsync(long id) {
        // Not guaranteed to go through proxy due to direct this call.
    }
}
```

In Spring AOP **default proxy mode**, `this.processAsync(...)` is an internal call within the same object, bypassing the proxy. Thus `@Async` and `@Transactional` advice may not apply as the author expects.

Do not fix this by casually grabbing a reference back to the bean. A clearer design **separates the orchestrating bean from the executing bean**.

### A Safer Structure

```text
OrderController
      |
      v
OrderCommandService
      |
      v
OrderAsyncFacade (@Async, Spring proxy)
      |
      v
OrderWorkerService (@Transactional, Spring proxy)
      |
      v
OrderRepository / EntityManager
```

Calls between Spring beans pass through proxies, cleanly separating executor boundaries and transaction boundaries.

## 9. Design Pattern: @Async Facade + @Transactional Worker

First define the transactional worker:

```java
@Service
public class OrderWorkerService {

    private final OrderRepository orderRepository;

    public OrderWorkerService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional
    public void processOne(long orderId) {
        PurchaseOrder order = orderRepository.findById(orderId)
            .orElseThrow(() -> new IllegalStateException(
                "Order not found: " + orderId
            ));

        if (order.getStatus() == OrderStatus.PROCESSED) {
            return; // Idempotent no-op for already-processed state.
        }

        if (order.getStatus() != OrderStatus.ACCEPTED) {
            throw new IllegalStateException(
                "Order not ready for processing"
            );
        }

        order.setStatus(OrderStatus.PROCESSED);
        // Hibernate dirty checking on transaction flush/commit.
    }
}
```

Async facade:

```java
@Service
public class OrderAsyncFacade {

    private final OrderWorkerService worker;

    public OrderAsyncFacade(OrderWorkerService worker) {
        this.worker = worker;
    }

    @Async("applicationExecutor")
    public CompletableFuture<Void> processAsync(long orderId) {
        worker.processOne(orderId);
        return CompletableFuture.completedFuture(null);
    }
}
```

Assumes `OrderRepository` is a Spring Data JPA repository and `OrderStatus`/`PurchaseOrder` are properly mapped.

### Where Does the Real Transaction Live?

- `processAsync` runs on an executor thread.
- It calls `worker.processOne(...)` on a different Spring bean.
- Transaction advice opens a transaction on **the executor thread**.
- `findById` loads `PurchaseOrder` **freshly inside the worker's Persistence Context**.
- When `processOne` succeeds, the transaction manager flushes/commits.
- If an exception matches rollback rules, transaction B rolls back.

The cleanest aspect is separating **"which thread runs it"** from **"which method starts/ends the DB transaction."**

## 10. Configuring a Bounded ThreadPoolTaskExecutor

Never use an unbounded/uncontrolled common pool for database tasks that consume connections.

```java
@Configuration
@EnableAsync
public class AsyncConfiguration {

    @Bean("applicationExecutor")
    public ThreadPoolTaskExecutor applicationExecutor() {
        ThreadPoolTaskExecutor executor =
            new ThreadPoolTaskExecutor();

        executor.setCorePoolSize(4);
        executor.setMaxPoolSize(8);
        executor.setQueueCapacity(200);
        executor.setThreadNamePrefix("order-worker-");
        executor.setRejectedExecutionHandler(
            new ThreadPoolExecutor.AbortPolicy()
        );

        executor.setWaitForTasksToCompleteOnShutdown(true);
        executor.setAwaitTerminationSeconds(20);
        executor.initialize();
        return executor;
    }
}
```

Required imports:

```java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.scheduling.annotation.EnableAsync;
import org.springframework.scheduling.concurrent.ThreadPoolTaskExecutor;
import java.util.concurrent.ThreadPoolExecutor;
```

### Why Must It Be Bounded?

Databases have finite connection pools. If an executor launches hundreds of concurrent tasks that each hold a transaction and connection, it can exhaust the pool, spike latency, and starve foreground requests.

Relationship to evaluate:

```text
Thread pool concurrency
  -> concurrent transactions
  -> DB connections needed
  -> locks + DB CPU + I/O
```

`maxPoolSize = 8` is only an example, **not a universal number for every system**. Account for connection pool size, DB capacity, workload duration, and foreground traffic.

### Queues Are Not Durable Job Storage

Executor queues live in process memory. When the process crashes/restarts, unpersisted tasks are lost. If work must execute **at least once** after commit, use a durable queue/job table/outbox rather than relying solely on `ThreadPoolTaskExecutor`'s queue.

## 11. Pass IDs or DTOs, Never Managed Entities

Instead of:

```java
asyncFacade.processAsync(order); // Easily carries proxies/lazy state.
```

do:

```java
asyncFacade.processAsync(order.getId());
```

Or pass an immutable command DTO holding only needed info:

```java
public record ProcessOrderCommand(
    long orderId,
    String tenantId,
    String initiatedBy,
    String requestId
) {}
```

Advantages:

- No managed entities/proxies shared across threads.
- No reliance on the request's Persistence Context.
- Can be persisted/serialized into a job payload for durable processing.
- The worker loads **current** state from the DB and re-validates business rules.

### An ID Does Not Guarantee "Same Data"

Between submission and execution, an `Order` may be deleted, cancelled, or modified. Workers must handle:

```java
PurchaseOrder order = repository.findById(command.orderId())
    .orElseThrow(...);

if (order.getStatus() != OrderStatus.ACCEPTED) {
    // Distinguish already processed, cancelled, missing, and conflict.
}
```

Never assume the entity still holds the same state as at request time.

## 12. LazyInitializationException Across Thread Boundaries

Entity:

```java
@Entity
public class PurchaseOrder {
    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLine> lines;
}
```

Request:

```java
PurchaseOrder order = repository.findById(id).orElseThrow();
asyncFacade.handle(order);
```

In the background thread:

```java
int count = order.getLines().size();
```

If `lines` was not initialized and its `Session` closed, Hibernate throws `LazyInitializationException`.

Even if the original `Session` were still open, you **must not** touch the same entity/proxy across concurrent threads because persistence resources are not thread-safe.

### Fix

```java
@Transactional(readOnly = true)
public OrderReportData loadForReport(long orderId) {
    // Query DTO/projection or appropriate fetch inside worker transaction.
}
```

The worker receives the ID, loads data inside its own context, constructs the DTO, and completes all lazy data access **before the transaction ends**.

`@Transactional(readOnly = true)` is a read-only hint/optimization, not an authorization mechanism or physical lock blocking all writes across every DB.

## 13. Open EntityManager in View Does Not Solve Background Contexts

In some Spring MVC setups, Open EntityManager in View (OSIV) keeps the `EntityManager` alive across the HTTP request lifecycle to support lazy loading while rendering.

OSIV:

- Relates to the HTTP request thread/lifecycle.
- Does not propagate the Persistence Context across executors by default.
- Is not a transaction commit mechanism for background writes.
- Can make lazy association accesses outside service transactions harder to notice.

**Never enable OSIV to fix LazyInitializationException in background tasks.** Define explicit query/fetch plans inside worker transactions.

## 14. @Scheduled Also Needs Its Own Transaction

A method invoked by a scheduler does not run inside any HTTP request transaction:

```java
@Component
public class ExpiredOrderScheduler {

    private final ExpiredOrderService service;

    public ExpiredOrderScheduler(ExpiredOrderService service) {
        this.service = service;
    }

    @Scheduled(fixedDelay = 60_000)
    public void run() {
        service.expireOldOrders();
    }
}
```

Service:

```java
@Service
public class ExpiredOrderService {

    private final OrderRepository repository;

    public ExpiredOrderService(OrderRepository repository) {
        this.repository = repository;
    }

    @Transactional
    public void expireOldOrders() {
        Instant cutoff = Instant.now().minus(30, ChronoUnit.DAYS);

        List<PurchaseOrder> candidates =
            repository.findExpirableBefore(cutoff);

        for (PurchaseOrder order : candidates) {
            if (order.getStatus() == OrderStatus.NEW) {
                order.setStatus(OrderStatus.EXPIRED);
            }
        }
    }
}
```

`@EnableScheduling` must be enabled in an appropriate configuration. This example illustrates the transaction boundary, **not an optimal plan for millions of rows**; on large tables, chunk work, use bulk `UPDATE`s, or claim jobs.

### Why Separate Scheduler and Service?

The scheduler orchestrates timing. The transactional service owns the business operation and Persistence Context. Testing, configuring retries, and guaranteeing proxy invocations are easier than cramming everything into one method.

## 15. When Multiple Instances Run @Scheduled Simultaneously

Suppose an application runs three replicas:

```text
App A -- @Scheduled every minute
App B -- @Scheduled every minute
App C -- @Scheduled every minute
```

Every replica runs the same task, leading to:

- Re-processing the same `Order`.
- Sending duplicate notifications.
- Lock contention.
- Out-of-order updates.

`@Scheduled` does not create a **cluster-wide singleton job**.

Options:

- Distributed locks/leader election.
- DB row claiming with status/leases and unique constraints.
- Queues with consumer coordination.
- Idempotent workers for at-least-once processing.

Example atomic conditional update:

```sql
UPDATE jobs
SET status = 'CLAIMED'
WHERE id = :id
  AND status = 'READY';
```

Only the worker observing `rowsAffected == 1` proceeds. On heavy workloads, use claiming queries with locking/`SKIP LOCKED` if supported by the database/dialect; test concurrency and transaction boundaries.

## 16. Request Transaction Must Commit Before Worker Queries Data

A classic race bug:

```java
@Transactional
public long registerOrder(CreateOrderRequest request) {
    PurchaseOrder order = repository.save(toOrder(request));

    asyncFacade.processAsync(order.getId());
    return order.getId();
}
```

When `processAsync` starts early, the new transaction may not see `Order` because `registerOrder`'s transaction has not committed yet.

Solutions depending on requirements:

1. `@TransactionalEventListener(phase = AFTER_COMMIT)`: triggers processing after commit **within the same application process**.
2. Transactional outbox: persists work intent in the same transaction; a dispatcher processes post-commit and survives restarts.
3. Durable message queue with safe publishing coordinated via outbox/CDC or equivalent guarantees.

Pick based on acceptable task loss tolerance, latency, and system infrastructure.

## 17. Spring @TransactionalEventListener AFTER_COMMIT

Once a data change has committed, start the async task.

Application event:

```java
public record OrderAcceptedEvent(
    long orderId,
    String tenantId
) {}
```

Service:

```java
@Service
public class OrderCommandService {

    private final ApplicationEventPublisher publisher;
    private final OrderRepository repository;

    public OrderCommandService(
            ApplicationEventPublisher publisher,
            OrderRepository repository) {
        this.publisher = publisher;
        this.repository = repository;
    }

    @Transactional
    public void acceptOrder(long orderId, String tenantId) {
        PurchaseOrder order = repository
            .findByIdAndTenantId(orderId, tenantId)
            .orElseThrow();

        order.accept();

        publisher.publishEvent(
            new OrderAcceptedEvent(orderId, tenantId)
        );
    }
}
```

Listener:

```java
@Component
public class OrderAcceptedListener {

    private final OrderAsyncFacade asyncFacade;

    public OrderAcceptedListener(OrderAsyncFacade asyncFacade) {
        this.asyncFacade = asyncFacade;
    }

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void afterCommit(OrderAcceptedEvent event) {
        asyncFacade.processAsync(
            event.orderId(),
            event.tenantId()
        );
    }
}
```

Corresponding async method:

```java
@Async("applicationExecutor")
public CompletableFuture<Void> processAsync(
        long orderId,
        String tenantId) {

    worker.processOne(orderId, tenantId);
    return CompletableFuture.completedFuture(null);
}
```

`worker.processOne(...)` needs `@Transactional` on a separate Spring bean and must validate tenant/authorization itself.

### Significance

- If the command transaction rolls back, the `AFTER_COMMIT` listener is not invoked.
- When the listener runs after commit, the worker opens a new transaction and sees committed data.
- Event payload carries ID + `tenantId`, no managed entity.

### Important Limitations

`@TransactionalEventListener` **is not a durable queue**. If the process crashes after DB commit yet before the listener/async work finishes, the event can be lost because it was not durably stored for retry.

In addition, the listener only fires by default when an appropriate transaction exists; publishing outside a transaction does not run it with default `fallbackExecution`. Verify exact contracts for your Spring version.

## 18. AFTER_COMMIT May Still See Bound Resources While the Old Transaction Has Ended

An easily missed detail in Spring:

`@TransactionalEventListener(phase = AFTER_COMMIT)` runs **after the transaction has committed**, yet some transaction resources/synchronizations may still be bound during the callback.

Avoid doing this expecting new data to commit with the old transaction:

```java
@TransactionalEventListener(
    phase = TransactionPhase.AFTER_COMMIT
)
public void afterCommit(OrderAcceptedEvent event) {
    // Avoid writing to the DB here relying on the committed transaction.
    auditRepository.save(new AuditRecord(event.orderId()));
}
```

Inside after-completion/after-commit callbacks, data accesses can interact with lingering resources that have no subsequent commit for the already-finished transaction.

If synchronous DB writes inside the callback are unavoidable, invoke **another transactional service with `REQUIRES_NEW`** through a Spring proxy:

```java
@Service
public class AuditWriter {

    @Transactional(propagation = Propagation.REQUIRES_NEW)
    public void writeAudit(long orderId) {
        // New transaction with its own commit.
    }
}
```

In the pattern from the previous section, the listener only submits to an `@Async` facade; the worker thread inherits no old transaction and opens its own, keeping boundaries clearer.

**If losing audits/tasks is unacceptable**, write to an outbox inside the original transaction instead of writing post-commit.

## 19. Durable Processing via Transactional Outbox

Suppose the requirement is:

> Once an Order is ACCEPTED, it must eventually be processed; system restarts must never lose the intent to process it.

Calling `@Async` or firing an in-process Spring event after commit lacks that durability.

Transactional outbox:

```text
Transaction A:
  UPDATE orders SET status='ACCEPTED'
  INSERT INTO outbox_events(type, aggregate_id, payload, status)
  COMMIT
            |
            v
Dispatcher reads committed outbox
            |
            v
Queue or worker
            |
            v
Transaction B: load order + process + record result
```

If transaction A rolls back, both `Order` and outbox row roll back. If the process crashes after commit, the outbox row remains for the dispatcher to retry.

Illustrative schema:

```sql
CREATE TABLE outbox_events (
    id BIGINT PRIMARY KEY,
    aggregate_type VARCHAR(80) NOT NULL,
    aggregate_id BIGINT NOT NULL,
    event_type VARCHAR(100) NOT NULL,
    payload_json TEXT NOT NULL,
    status VARCHAR(20) NOT NULL,
    created_at TIMESTAMP NOT NULL,
    attempts INTEGER NOT NULL DEFAULT 0
);
```

Inside one transaction:

```java
@Transactional
public void acceptOrder(long orderId) {
    PurchaseOrder order = orderRepository.findById(orderId)
        .orElseThrow();

    order.accept();

    OutboxEvent event = OutboxEvent.orderAccepted(order.getId());
    outboxRepository.save(event);
}
```

Dispatcher and worker have separate transactions. To prevent multiple workers from claiming the same event, use an atomic status/lock/lease protocol. After external delivery, update outbox state per a retry-aware policy.

### At-Least-Once and Idempotency

Outboxes normally provide **at-least-once processing/delivery**, not exactly-once external side effects by default. Crashing between sending a message and marking `DELIVERED` causes redelivery. Consumers must deduplicate/be idempotent on `eventId` or business keys.

## 20. After Submitting a Future, Exceptions Do Not Return to the Caller Automatically

A method:

```java
@Async("applicationExecutor")
public void sendNotification(long orderId) {
    externalClient.send(orderId);
}
```

may throw an exception on the background thread. The HTTP caller already received its response and cannot catch it.

If an `@Async` method returns `void`, configure logging and `AsyncUncaughtExceptionHandler` or appropriate reporting so failures are never silently dropped.

With `CompletableFuture`:

```java
CompletableFuture<Void> result =
    asyncFacade.processAsync(orderId);

result.whenComplete((ignored, failure) -> {
    if (failure != null) {
        logger.warn("Async order processing failed", failure);
    }
});
```

Yet this callback only observes errors **while the process remains alive**. It does not replace persistent job states, retry policies, or durable queues.

### Do Not Block Requests Accidentally

If you call:

```java
asyncFacade.processAsync(orderId).join();
```

the request waits for the task to finish. That may suit a bounded fan-out with a deadline, yet forfeits early response benefits. For long jobs, returning `202 Accepted` + `jobId` with a status endpoint is usually better.

## 21. @Async on Methods Returning Future Also Requires Proxying

Common mistakes:

```java
@Service
public class BrokenService {

    public void start() {
        processAsync(); // Self-invocation.
    }

    @Async
    public CompletableFuture<Void> processAsync() {
        return CompletableFuture.completedFuture(null);
    }
}
```

`@Async` has no effect under proxy-mode self-invocation. Similarly:

```java
new OrderAsyncFacade(...).processAsync(id);
```

Manually `new`-ed objects are not Spring-managed proxies.

Therefore:

- Put `@Async` methods on a separate bean.
- Inject that bean via Spring.
- Enable `@EnableAsync`.
- Use an explicitly named executor.
- Run integration tests confirming thread names and transaction boundaries.

## 22. Spring @Transactional Only Applies When Advice Runs

Like `@Async`, `@Transactional` in proxy mode has limits:

- `this.transactionalMethod()` bypasses the proxy.
- Calls from constructors or internal methods may bypass advice.
- Objects instantiated with `new` are not Spring bean proxies.
- Proxy technique, method visibility/`final` classes, and Spring version affect interception.

Example:

```java
@Service
public class ImportService {

    public void importAll(List<Long> ids) {
        for (Long id : ids) {
            this.processOne(id); // Does not create a separate TX per id.
        }
    }

    @Transactional
    public void processOne(Long id) {
        // May run without the boundary the author expects.
    }
}
```

Solution:

```java
@Service
public class ImportCoordinator {
    private final ImportItemService itemService;

    public void importAll(List<Long> ids) {
        for (Long id : ids) {
            itemService.processOne(id);
        }
    }
}

@Service
public class ImportItemService {
    @Transactional
    public void processOne(Long id) {
        // Separate transaction if current thread has none,
        // or per chosen propagation.
    }
}
```

**Never assume each iteration gets a new transaction if the coordinator already holds an outer transaction with `REQUIRED` propagation.** Define boundaries by requirement and actual transaction propagation.

## 23. TransactionTemplate: Explicitly Opening Transactions in a Runnable

For workers where relying on AOP proxies is awkward, use `TransactionTemplate`:

```java
@Component
public class OrderTaskRunner {

    private final TransactionTemplate transactionTemplate;
    private final OrderRepository repository;

    public OrderTaskRunner(
            PlatformTransactionManager txManager,
            OrderRepository repository) {

        this.transactionTemplate =
            new TransactionTemplate(txManager);
        this.repository = repository;
    }

    public void process(long orderId) {
        transactionTemplate.executeWithoutResult(status -> {
            PurchaseOrder order = repository.findById(orderId)
                .orElseThrow();

            if (order.getStatus() == OrderStatus.ACCEPTED) {
                order.setStatus(OrderStatus.PROCESSED);
            }
        });
    }
}
```

`TransactionTemplate` begins/commits/rolls back on **the thread executing the callback**. When `process` runs on a worker thread, the transaction belongs to that worker thread.

### When to Use?

- Explicit transaction boundaries needed inside job/chunk callbacks.
- Worker logic invoked from contexts awkward for proxies.
- Varying propagation/isolation/timeout per dedicated configured template.

The downside is putting transaction concerns directly in code, whereas `@Transactional` is usually more concise. Both are valid; choose per architecture.

### Do Not Share Mutable Config Across Threads

If different policies are needed, configure separate `TransactionTemplate` beans. Never mutate timeout/propagation on a shared template instance used concurrently by multiple workers.

## 24. Spring Transaction Propagation in Background Jobs

| Propagation | Meaning on Current Thread | Notes |
|---|---|---|
| `REQUIRED` | Joins existing transaction or opens new | Common for worker services |
| `REQUIRES_NEW` | Suspends existing and opens independent transaction | Can consume extra connections |
| `MANDATORY` | Requires an existing transaction | New worker threads fail if none opened yet |
| `SUPPORTS` | Joins if present; otherwise runs non-transactionally | Unsuitable when atomic writes are required |
| `NOT_SUPPORTED` | Runs non-transactionally, suspending existing | Not for multi-step atomic DB mutations |
| `NEVER` | Errors if a transaction exists | Useful in special contracts |
| `NESTED` | Uses savepoint in outer transaction if manager supports | Not uniformly supported by default in JPA |

On an `@Async` thread, the original request transaction is absent; thus `REQUIRES_NEW` is unnecessary just to "separate from the request." `REQUIRED` usually suffices.

### Reminder on REQUIRES_NEW

If the same thread holds an outer transaction with a connection, inner `REQUIRES_NEW` normally needs a second connection or new transaction resource. Multiple threads concurrently holding outer transactions while waiting for inner ones risk connection pool exhaustion/deadlocks. Size pools and transaction designs accordingly.

## 25. Commit Per Item, Per Chunk, or Whole Job?

An import of 100,000 rows can:

- Commit per item: isolates failures easily, yet high transaction overhead.
- Commit per chunk of 100–1000 items: typically balances throughput and retries.
- Commit whole job: strong all-or-nothing, yet long transactions, large locks/WAL.

There is no single optimal size for every database.

Example:

```java
@Service
public class ImportChunkService {

    @Transactional
    public void persistChunk(List<ImportRow> rows) {
        for (ImportRow row : rows) {
            entityManager.persist(mapToEntity(row));
        }

        entityManager.flush();
        entityManager.clear();
    }
}
```

Coordinator without an enclosing outer transaction:

```java
for (List<ImportRow> chunk : chunks) {
    importChunkService.persistChunk(chunk); // Calls across another bean.
    checkpointRepository.recordCommittedChunk(...);
}
```

This illustrates the boundary; writing `recordCommittedChunk` in a separate transaction leaves a post-commit crash window. For durable/atomic checkpoints, store the checkpoint **in the same chunk transaction** or use idempotency to guard retries.

### Stateful Batches

Hibernate stateful `Session` holds a Persistence Context; large jobs need periodic `flush/clear`, JDBC batching configuration, and avoiding holding all entities in one graph.

`StatelessSession` fits certain workloads, yet has different callback/cascade/cache/batching semantics depending on version. Never switch to stateless merely to get background transactions.

## 26. Job Status and APIs for Long-Running Work

For jobs taking minutes, returning the final result synchronously in the HTTP response is usually impractical.

Design:

```text
POST /imports
  -> 202 Accepted
  -> jobId

GET /imports/{jobId}
  -> status / progress / failed rows
```

Model:

```java
public enum JobStatus {
    QUEUED,
    RUNNING,
    SUCCEEDED,
    FAILED,
    CANCELLED
}

public record ImportJobView(
    long jobId,
    JobStatus status,
    long totalRows,
    long processedRows,
    String errorCode
) {}
```

Separate transaction boundaries:

1. Create job record/intent and commit.
2. Worker claims job in a short transaction.
3. Process each chunk in its own transaction.
4. Update progress/checkpoint.
5. Mark `SUCCEEDED` once all required steps are durable.

Never treat `CompletableFuture.isDone()` as the sole business status: Futures vanish on JVM restarts, and a completed Future does not automatically mean external side effects succeeded.

## 27. Job State and Claiming Must Be Atomic

A jobs table:

```sql
CREATE TABLE jobs (
    id BIGINT PRIMARY KEY,
    status VARCHAR(20) NOT NULL,
    attempt INTEGER NOT NULL DEFAULT 0,
    lease_until TIMESTAMP NULL,
    updated_at TIMESTAMP NOT NULL
);
```

Two workers can both read `status='QUEUED'` and both execute if you merely write:

```text
SELECT job WHERE status='QUEUED'
if found:
  UPDATE job status='RUNNING'
```

without concurrency protection.

An atomic claim:

```sql
UPDATE jobs
SET status = 'RUNNING',
    attempt = attempt + 1
WHERE id = :jobId
  AND status = 'QUEUED';
```

Only the worker observing `rowsAffected = 1` proceeds. Real distributed queues also need leases/heartbeats, recovery, lock semantics, and expiration if a worker dies.

This is **business-level concurrency**, not solved by `@Transactional` or `@Async` alone.

## 28. Retries: Each Attempt Must Open a Fresh Transaction

Background tasks can hit:

- Deadlocks.
- Lock timeouts.
- Connection timeouts.
- Network failures to external services.
- Optimistic locking conflicts.
- Invalid data or unique constraint violations.

Not every error should be retried. Classify transient vs. permanent errors.

Pattern:

```text
attempt 1:
  begin tx
  process job
  DB deadlock
  rollback tx

backoff

attempt 2:
  begin NEW tx
  re-read current state
  process job
  commit tx
```

**Never retry the failing statement inside a broken Session/transaction** hoping state stays safe. After a persistence exception, the transaction may be rollback-only or the DB transaction aborted.

### Idempotency Is a Prerequisite for Retries

If attempt 1 called an external API successfully yet crashed before marking complete, attempt 2 will call it again.

Solutions:

- Idempotency keys sent downstream.
- Unique constraints for business operations.
- Outbox/inbox deduplication.
- State machine checks before processing.
- External APIs designed with clear retry semantics.

Never claim "exactly once" merely because you use DB transactions or queues.

## 29. Database Transactions Do Not Enclose Email/HTTP APIs

Example:

```java
@Transactional
public void completeOrder(long orderId) {
    PurchaseOrder order = repository.findById(orderId)
        .orElseThrow();

    order.complete();
    emailClient.sendConfirmation(orderId);
}
```

If the database transaction rolls back after sending the email, the sent email cannot be recalled.

Conversely, if sending the email fails after another step committed, the system can fall out of sync.

Off-DB side effects usually require:

- Outbox events inside the same DB transaction.
- Retries/deduplication.
- Sagas/compensation for multi-step workflows.
- Observability and manual intervention tools when needed.

**Never keep a DB transaction open while waiting on slow HTTP calls** unless truly necessary, as connections/locks remain held throughout network latency.

## 30. SecurityContext Does Not Cross Executors by Default

In web requests, Spring Security stores `Authentication` in a thread-bound context.

Background tasks on other threads should not naively read:

```java
SecurityContextHolder.getContext().getAuthentication();
```

assuming it represents the originating user.

### When the Worker Needs to Know Who Initiated It

Pass explicit ID/actor metadata:

```java
public record ExportCommand(
    long jobId,
    String requestedByUserId,
    String tenantId
) {}
```

Then:

- Verify the initiator has permission to create the job in the initial transaction.
- At execution time, apply the background service's authorization policies.
- Decide whether permissions are evaluated at **enqueue time** or **execution time**; outcomes differ if user rights are revoked in between.
- Never store passwords, access tokens, or entire HTTP Sessions in payloads.

### When SecurityContext Propagation Is Mandatory

Spring Security offers executor wrappers like `DelegatingSecurityContextAsyncTaskExecutor` for controlled security context propagation. This is an intentional choice, not a default for every worker.

Jobs running hours later should use service principals/identities and explicit authorization policies rather than relying on expired request-scoped `Authentication`.

## 31. Tenant Context and Data Isolation

In multi-tenant systems, background jobs break easily when tenant IDs live in HTTP request `ThreadLocal`s:

```java
TenantContext.setCurrentTenant("tenant-A");
// HTTP request ends and context is cleared.
```

Worker threads do not automatically receive `tenant-A`. Worse, thread pools reuse threads; if tenant context is not cleared, the next task can accidentally run under a previous tenant.

### Pattern for Explicit Tenant Passing

```java
public record TenantJobCommand(
    long jobId,
    String tenantId
) {}
```

Inside the worker:

```java
public void execute(TenantJobCommand command) {
    String tenantId = command.tenantId();

    // Verify tenant from trusted job record.
    // Use appropriate repository/multitenancy routing.
    workerService.processJob(command.jobId(), tenantId);
}
```

With schema/database-per-tenant routing, connections must be acquired **after tenant context/routing is established**, and context must be cleared in `finally`:

```java
try {
    TenantContext.setTenantId(tenantId);
    transactionalWorker.processJob(jobId);
} finally {
    TenantContext.clear();
}
```

This pattern only works if your project's resolver/transaction manager reads that context accordingly. If Hibernate multi-tenancy uses `CurrentTenantIdentifierResolver` or tenant-specific sessions, follow that API rather than setting a `ThreadLocal` and assuming all queries/connections follow it.

### Crucial Point

Setting tenant context inside an already-opened transaction can be **too late** if the connection/schema was already chosen. Separate the tenant-routing facade from the transactional worker so the tenant is set before the transactional proxy acquires/binds a connection.

Native SQL, bulk DML, and filters must also be tested separately to prevent cross-tenant leaks.

## 32. MDC, Trace IDs, and TaskDecorator

Logging contexts such as MDC are also typically ThreadLocal-bound. When requests launch async tasks, worker logs can lose correlation IDs.

Spring `TaskDecorator` lets you capture and restore small metadata contexts for tasks:

```java
@Bean("applicationExecutor")
public ThreadPoolTaskExecutor applicationExecutor() {
    ThreadPoolTaskExecutor executor = new ThreadPoolTaskExecutor();
    executor.setCorePoolSize(4);
    executor.setMaxPoolSize(8);
    executor.setQueueCapacity(200);
    executor.setThreadNamePrefix("worker-");

    executor.setTaskDecorator(task -> {
        Map<String, String> captured = MDC.getCopyOfContextMap();

        return () -> {
            Map<String, String> previous = MDC.getCopyOfContextMap();
            try {
                if (captured == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(captured);
                }
                task.run();
            } finally {
                if (previous == null) {
                    MDC.clear();
                } else {
                    MDC.setContextMap(previous);
                }
            }
        };
    });

    executor.initialize();
    return executor;
}
```

This illustrates `org.slf4j.MDC` and `TaskDecorator`, omitting full production imports/configuration.

### Do Not Copy Every ThreadLocal

`TaskDecorator` fits `traceId` or `correlationId`, yet **must never copy Hibernate Session, EntityManager, JDBC Connection, or Spring transaction resources** to a worker. Those resources are not built to migrate arbitrarily across threads.

For modern observability, prefer tracing instrumentation frameworks with native context propagation over hand-rolled propagation.

## 33. TaskExecutor and Connection Pool Must Be Designed Together

Suppose:

```text
HTTP request concurrency: 40
Worker concurrency:       20
Hikari maxPoolSize:       20
```

If both requests and workers regularly hold connections at the same time, workers can saturate the entire pool and starve HTTP requests.

You cannot simply raise worker pool sizes to "run faster" while ignoring database capacity.

Measures:

- Bound worker concurrency.
- Separate queues/processes/connection pools if workload size and architecture justify it.
- Use batched processing and short transactions.
- Apply clear backpressure/rejection policies.
- Monitor connection acquisition times and active/idle/pending connections.
- Avoid holding transactions open during network waits or sleeps.

### Executor Rejections Need a Handling Path

With a bounded queue + `AbortPolicy`, task submission can be rejected. If the caller already committed data and the task gets rejected, logging and ignoring loses the work.

With durable job tables/outboxes, rejection merely delays dispatch; the job stays persisted for retry.

Without a durable queue, define overload behavior: fail before commit, apply backpressure, or compensate—never silently swallow rejections.

## 34. Timeouts and Cancellation Do Not Roll Back Already-Committed Work

A worker may have a time limit. However:

- `CompletableFuture.cancel(true)` does not guarantee in-flight SQL or remote calls stop instantly.
- Thread interruption does not always abort JDBC drivers as expected.
- Transaction timeouts depend on manager/driver/database and query execution.
- Already-committed chunks never roll back automatically when a job is cancelled.

For cancellable jobs, design:

```text
RUNNING
  -> cancel requested
  -> worker checks between chunks
  -> stops claiming new chunks
  -> commits/rolls back current chunk per policy
  -> CANCELLED
```

Stopping/rollback logic needs persistent state and crash/restart testing.

## 35. Read-Only Transactions and Large Queries

An export task:

```java
@Transactional(readOnly = true)
public List<OrderReportRow> loadPage(int offset, int size) {
    return repository.findReportRows(offset, size);
}
```

For very large exports, avoid:

```java
@Transactional(readOnly = true)
public void exportEverything() {
    List<PurchaseOrder> all = repository.findAll();
    // Slow file generation inside the same transaction.
}
```

because:

- Materializing every entity consumes RAM.
- Transactions/connections stay open too long.
- Long MVCC snapshots/locks persist.
- Serialization/file writing rarely needs an open DB transaction.

Instead:

1. Query DTOs/IDs page by page or chunk by chunk.
2. Give each chunk a short read transaction where appropriate.
3. Write DTOs to files outside transactions.
4. Maintain checkpoints and a clear consistency contract (snapshot vs. eventual).
5. On rapidly mutating datasets, consider keysets/snapshots/export staging.

**`@Transactional(readOnly = true)` does not make queries automatically fast or connection-free.**

## 36. Lazy Loading When Building Notifications/Reports

A job needs to send emails containing customer names and order lines:

```java
public record OrderEmailData(
    String orderNumber,
    String customerEmail,
    List<OrderLineData> lines
) {}
```

Prefer:

```text
Transactional loader:
  select Order + customer + lines/projection
  build immutable OrderEmailData
  commit/close context
              |
              v
Email renderer/sender:
  uses DTO, no managed entities
```

Example:

```java
@Service
public class OrderEmailDataLoader {

    @Transactional(readOnly = true)
    public OrderEmailData load(long orderId) {
        // Query DTO with explicit fetch plan, or load entity graph
        // inside this transaction and build complete DTO.
        return ...;
    }
}
```

Note: combining to-many `JOIN FETCH` with pagination can force Hibernate to paginate in memory; split ID/DTO queries where needed. For a single order's email, the fetch plan is simpler.

## 37. Consistency: Should Workers See Latest Data or Enqueue-Time Snapshots?

When a request creates a job at T0 and the worker runs at T1, the `Order` may have changed:

```text
T0: Order ACCEPTED, job created.
T0+3s: User CANCELS Order.
T1: Worker begins.
```

The worker must decide:

- Process against the `ACCEPTED` snapshot from enqueue time?
- Abort because the `Order` is now `CANCELLED`?
- Process yet record a separate audit result?

Never let the Persistence Context decide business semantics by accident.

### Two Models

**Load current state:** payload carries `orderId`; worker loads fresh state and validates valid transitions.

**Capture snapshot:** payload carries immutable business facts captured at enqueue time; worker operates on the persisted snapshot alongside version/event IDs.

For money or access control, define explicitly which fields are snapshotted and which must be revalidated at execution.

## 38. Optimistic Locking for Competing Background Tasks

Entity:

```java
@Entity
public class PurchaseOrder {
    @Id
    private Long id;

    @Version
    private long version;

    private OrderStatus status;
}
```

Two workers both load version 3:

```text
Worker A: loads version 3 -> sets PROCESSED
Worker B: loads version 3 -> sets CANCELLED
Worker A: commits version 4
Worker B: commits -> optimistic conflict
```

Hibernate throws an exception when the version check fails. Worker B must:

1. Roll back the transaction.
2. Re-read state inside a new transaction.
3. Decide whether to retry, skip, or report conflict per business rules.

Never auto-retry every optimistic failure if the state transition is no longer valid.

### Pessimistic Locking

For workloads requiring serialized updates, `LockModeType.PESSIMISTIC_WRITE` can be used inside an appropriate transaction. Still measure lock durations, deadlocks, and throughput; never hold locks across external HTTP calls.

## 39. Events and Transactions: Realistic Timeline

```mermaid
sequenceDiagram
    participant C as HTTP Client
    participant S as CommandService
    participant DB as Database
    participant L as AFTER_COMMIT Listener
    participant E as Async Executor
    participant W as Transactional Worker
    C->>S: POST /orders/accept
    S->>DB: Begin transaction A
    S->>DB: Update Order
    S->>S: publishEvent(orderId)
    S->>DB: Commit transaction A
    S->>L: Invoke AFTER_COMMIT callback
    L->>E: Submit work(orderId)
    S-->>C: Response
    E->>W: Invoke worker bean on new thread
    W->>DB: Begin transaction B
    W->>DB: Read current Order
    W->>DB: Update progress/result
    W->>DB: Commit transaction B
```

The diagram shows **the primary ordering relationship**, not an absolute guarantee across all web frameworks about when the callback completes relative to flushing the socket response.

Properties:

- Transaction B is not inside transaction A.
- Rolling back A skips `AFTER_COMMIT` normally.
- If the JVM crashes after A commits yet before B starts, in-memory tasks are lost.
- When durable delivery is mandatory, outbox/job table writes belong inside A.

## 40. Common Mistakes and Fixes

### Mistake 1: Passing an Entity from Request into `@Async`

**Problem:** detached/lazy proxies and concurrent access. **Fix:** pass ID/immutable payload; worker reloads in its own transaction.

### Mistake 2: Passing `EntityManager`/`Session` into a `Runnable`

**Problem:** Persistence Context is not thread-safe. **Fix:** inject Spring-managed proxies/services and create per-thread units of work.

### Mistake 3: Calling `this.asyncMethod()`

**Problem:** self-invocation bypasses proxy. **Fix:** extract to a separate bean.

### Mistake 4: Calling `@Async` Before Transaction Commit

**Problem:** worker runs before data is visible. **Fix:** `AFTER_COMMIT` or outbox depending on durability needs.

### Mistake 5: Assuming Caller `@Transactional` Flows into `@Async`

**Problem:** thread-bound transactions. **Fix:** `@Transactional`/`TransactionTemplate` inside the worker thread.

### Mistake 6: `@Async` + `@Transactional` on the Same Method Without Verifying Proxy/Advisor

**Problem:** execution boundaries become unclear depending on config/version. **Fix:** separate async facade and transactional worker across two beans, with integration tests.

### Mistake 7: `@Scheduled` Across Multiple Replicas Without Coordination

**Problem:** duplicate job runs. **Fix:** job claiming/distributed locks/idempotency.

### Mistake 8: Using `Thread.sleep` to Wait for Commit

**Problem:** race conditions remain. **Fix:** tie task lifecycle to commit properly.

### Mistake 9: Treating `@TransactionalEventListener` as a Durable Queue

**Problem:** in-memory events can be lost on crashes. **Fix:** transactional outbox or durable job table.

### Mistake 10: Writing to DB in `AFTER_COMMIT` Using the Old Transaction

**Problem:** transaction already completed; lingering bound resources will not commit again. **Fix:** new transaction via service, or write in original transaction via outbox.

### Mistake 11: Using Unbounded Common Pools for DB Operations

**Problem:** connection exhaustion/uncontrolled backpressure. **Fix:** bounded executor and coordinated queue/DB pool sizing.

### Mistake 12: Treating `Future` as Durable Job State

**Problem:** Futures vanish on restarts. **Fix:** persist job state/checkpoints.

### Mistake 13: Copying `ThreadLocal` Transactions to Workers

**Problem:** violates thread/transaction resource ownership. **Fix:** propagate only appropriate metadata; each worker opens its own transaction.

### Mistake 14: Forgetting to Clear Tenant/MDC on Pooled Threads

**Problem:** prior job's context leaks into the next job. **Fix:** `try/finally` and context propagation libraries with explicit cleanup.

### Mistake 15: Automatically Retrying Every Exception

**Problem:** permanent data errors loop forever, duplicating side effects. **Fix:** classify errors, backoff, max attempts, dead-lettering, and idempotency.

### Mistake 16: Holding One Transaction Open While Sending Emails

**Problem:** long transaction, lock/connection contention. **Fix:** commit DB work first, run external side effects via durable workflows.

## 41. Practice Exercise 1: Proving Transactions Do Not Propagate Across `@Async`

Create services:

```java
@Service
public class TransactionProbe {

    private final AsyncProbe asyncProbe;

    @Transactional
    public void start() {
        log.info("caller active = {}",
            TransactionSynchronizationManager
                .isActualTransactionActive());

        asyncProbe.inspect();
    }
}

@Service
public class AsyncProbe {

    @Async("applicationExecutor")
    public void inspect() {
        log.info("worker active = {}",
            TransactionSynchronizationManager
                .isActualTransactionActive());
    }
}
```

**Requirements:**

1. Enable `@EnableAsync` and create a named executor.
2. Compare caller and worker thread names.
3. Compare `isActualTransactionActive()` outputs.
4. Create a separate transactional service called by the worker; verify a transaction exists inside that service.
5. Never use `Thread.sleep` to determine commit ordering.

This probes Spring's imperative transaction model; actual results also depend on AOP, transaction manager, and test setup.

## 42. Practice Exercise 2: Reproducing LazyInitializationException

Entity `Order` has a lazy `lines` collection.

1. In the request transaction, load `Order` without initializing `lines`.
2. Pass the entity to an `@Async` method.
3. Access `order.getLines().size()` after the request context closes.
4. Observe the exception or unexpected state.
5. Refactor to pass `orderId`.
6. Worker invokes a transactional loader and builds a DTO.
7. Pass only the fully initialized DTO to the external sender.

Explain why enabling OSIV is not a solution for background threads.

## 43. Practice Exercise 3: Pre-Commit Race

Create method:

```java
@Transactional
public void createAndSubmit() {
    PurchaseOrder order = repository.save(newOrder());
    asyncFacade.processAsync(order.getId());

    // In tests, use a controlled barrier/latch
    // to force the worker to start before commit.
}
```

**Requirements:**

1. Prove the worker can fail to see the uncommitted `Order`.
2. Replace with `ApplicationEventPublisher` + `@TransactionalEventListener(AFTER_COMMIT)`.
3. Rerun with transaction rollback; verify the listener does not run.
4. Simulate process crash after commit before worker starts; explain the durability gap.
5. Add an outbox row inside the original transaction.

Never use `sleep` as a test synchronization tool; barriers/latches must be placed on proper threads with timeouts to avoid deadlocks.

## 44. Practice Exercise 4: Two Workers Processing One Job

Seed:

```text
jobs[1001] = QUEUED
```

Run two workers concurrently:

1. Both read status.
2. Try processing without atomic claiming; observe duplicates.
3. Use `UPDATE ... WHERE status='QUEUED'` and inspect affected row count.
4. Guarantee only one worker claims successfully.
5. Add a lease/recovery policy if a worker crashes.
6. Add idempotency keys for side effects.

Must be tested against a real database to understand locking and transaction semantics.

## 45. Practice Exercise 5: Tenant/MDC Propagation

Create two jobs:

```text
Job A: tenant-A, trace-A
Job B: tenant-B, trace-B
```

Use a single-thread executor to force thread reuse.

1. Set tenant context before opening the worker's transaction.
2. Add an MDC decorator cleaning up in `finally`.
3. Run A then B.
4. Verify logs contain no mismatched trace IDs.
5. Verify B's queries cannot access `tenant-A` rows.
6. Have one task throw an exception; verify tenant/MDC still clear.
7. Run native SQL/bulk DML if your project uses them, testing isolation separately.

Never use "MDC looks right" as proof that tenant routing is safe; those are two independent mechanisms.

## 46. Practice Exercise 6: Retries and Chunk Transactions

Import 1,000 rows with chunk size 100. Row 251 violates a unique constraint.

**Requirements:**

1. Write `ImportChunkService.persistChunk` with `@Transactional`.
2. Coordinator calls through a separate Spring bean, no self-invocation.
3. When chunk 201–300 fails, roll back that chunk.
4. Quarantine the failure with its record ID.
5. Mark chunks committed only after commit.
6. Retry the failed chunk after fixing input in a new transaction.
7. Restart the job and prove zero duplicate rows.
8. Measure active DB connections as worker concurrency rises.

Never equate "task submitted" with "chunk committed."

## 47. Practice Exercise 7: Lost Events and Transactional Outbox

Design:

```text
Transaction A: Order ACCEPTED + outbox event
Dispatcher: claim event
Worker: update Order
Dispatcher: mark event delivered
```

Introduce failure points:

- Before commit A.
- After commit A yet before dispatch.
- After dispatch yet before worker commit.
- After worker commit yet before mark delivered.
- When the worker retries concurrently.

Explain:

1. At which points can events be lost if only `@Async` is used?
2. How does the outbox preserve work intent?
3. Why can duplicate events be delivered?
4. Where should unique constraints/idempotency keys live?
5. When is the job marked `SUCCEEDED`?

## 48. Self-Check Questions

1. Why doesn't an HTTP request's transaction automatically exist inside an `@Async` worker?
2. Are Persistence Context and `EntityManager` thread-safe?
3. Is `@PersistenceContext` on a singleton Spring service equivalent to sharing a concrete `EntityManager` across threads?
4. Why shouldn't managed entities/lazy proxies be passed to background tasks?
5. Does `@Async` automatically start a database transaction?
6. Does `@Transactional` automatically run a method on a background thread?
7. Why can `this.processAsync()` bypass `@Async`?
8. Why doesn't `@Transactional` on `this.processOne()` guarantee a new transaction?
9. When a task must read a newly created `Order`, should it be submitted before commit?
10. Does `@TransactionalEventListener(AFTER_COMMIT)` guarantee durable delivery?
11. Why might writing to the DB after commit require `REQUIRES_NEW`?
12. Why is `REQUIRES_NEW` usually unnecessary just to separate a worker thread from a request thread?
13. On which thread does `TransactionTemplate` open a transaction?
14. Why can `@Scheduled` execute redundantly across replicas?
15. When retrying, why are a fresh transaction and idempotency required?
16. Why doesn't a DB transaction roll back an already-sent email?
17. How do workers obtain the right tenant and avoid leaking to the next task?
18. Should `TaskDecorator` copy `EntityManager`/transaction resources?
19. Why doesn't an executor queue replace a durable job queue?
20. When cancelling a `Future`, do already-committed DB chunks roll back automatically?

**Hints:** (1) thread-bound transactions; (2) no; (3) no, Spring normally injects a proxy; (4) detached/lazy and concurrent access; (5) no; (6) no; (7) self-invocation bypasses proxy; (8) same reason; (9) no if committed data must be visible; (10) no; (11) old transaction already finished; (12) worker is already on another thread; (13) the callback's executing thread; (14) each replica runs its own scheduler; (15) failures/side effects may repeat; (16) external side effect outside DB; (17) trusted ID/tenant + set/clear; (18) no; (19) RAM is not durable; (20) no.

## 49. Key Principles to Remember

1. **Every background task needs its own Persistence Context and transaction** when accessing the database; never use a `Session` or transaction from a request on another thread.
2. **Spring imperative transactions are normally thread-bound.** `@Async` does not carry transactions from caller to worker.
3. **`@Async` and `@Transactional` perform two separate jobs.** Separating an async facade and a transactional worker across Spring beans keeps boundaries clear.
4. **Self-invocation via `this` normally bypasses AOP proxies.** Never assume annotations apply on internal calls.
5. **Pass IDs/immutable command DTOs instead of managed entities.** Workers load state inside transactions and recheck business state.
6. **Lazy associations must be handled inside valid contexts.** OSIV is not a solution for background threads.
7. **Never submit tasks depending on uncommitted data.** Use `AFTER_COMMIT` for in-process coordination, or an outbox when durability is required.
8. **`AFTER_COMMIT` does not mean a durable job was recorded**; crashing after commit loses unpersisted tasks.
9. **If DB writes after commit are needed, open a fresh transaction intentionally.** Watch out for lingering bound resources in callbacks.
10. **`@Scheduled` does not guarantee single execution across a cluster.** Use locking/claiming/idempotency.
11. **Task retries require rollback boundaries, fresh transactions, backoff, and idempotency.** Never retry inside a failed `Session`.
12. **Executor concurrency must match connection pools and DB capacity.** Bounded queues still live only in memory.
13. **Security, tenant, and tracing contexts have their own propagation rules.** Never copy `ThreadLocal` transactions to workers; always clean up contexts when threads are reused.
14. **External side effects sit outside DB transactions.** Use outbox/saga or matching protocols to prevent lost or duplicated work.
15. **For large jobs, process in chunks with durable checkpoints**; avoid holding massive transactions and entity graphs.

Keep a simple separation of responsibilities in mind: **the request transaction records business truth; after-commit/outbox mechanisms confirm work intent; the worker transaction processes current state; job state/metrics ensure observability and retries**. With those boundaries clear, bugs involving `LazyInitializationException`, detached entities, missing transactions, pre-commit task races, and cross-tenant leaks become far easier to prevent.

### Official References

- [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html)
- [Spring Framework — Declarative Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/declarative.html)
- [Spring Framework — Programmatic Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction/programmatic.html)
- [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html)
- [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html)
- [Spring Framework — @Async](https://docs.spring.io/spring-framework/reference/integration/scheduling.html#scheduling-annotation-support-async)
- [Spring Security — Concurrency Support](https://docs.spring.io/spring-security/reference/features/integrations/concurrency.html)
- [Hibernate ORM User Guide — Persistence Context](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#pc)
- [Hibernate ORM User Guide — Flushing](https://docs.jboss.org/hibernate/orm/current/userguide/html_single/Hibernate_User_Guide.html#flushing)
- [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/)
