# Integrating Spring While Keeping Context and Transaction Boundaries Explicit

Spring and Hibernate are commonly paired to build Java applications with a persistence layer. Spring manages dependencies, bean lifecycles, and transaction boundaries; Hibernate handles object-relational mapping, entity state management, and SQL generation; the database enforces integrity and stores data. Integration bugs often arise when these boundaries are blurred: a controller accidentally triggers lazy loading, a method with a transaction annotation runs without going through the proxy, a test always rolls back and fails to verify real commits, or an async task assumes it shares the request's transaction when it actually runs on another thread.

The goal of this lesson is to structure Spring/Hibernate integration so you can clearly answer:

- Where is the Spring `ApplicationContext` created, and which beans own lifecycles?
- Where is the JPA `PersistenceContext` opened, bound to a transaction, and closed?
- Around which use cases do transactions begin and end?
- When is an entity still managed, and when has it become detached?
- Which code is permitted to access lazy associations?
- How do you verify these boundaries with unit tests and integration tests?

**Architectural principle:** let Spring manage beans, let the service/application layer define transaction boundaries, let repositories perform persistence operations, and let controllers exchange DTOs. Entities should only be used within an intentional persistence context scope. Never let opening a Session, starting a transaction, or hitting the database become an invisible side effect inside serialization, background threads, or test fixtures.

> **Example scope:** Java 17+, Spring Boot 3.x, Spring Framework 6, Jakarta Persistence, and Hibernate ORM 6.x. Examples use Spring Data JPA, JUnit Jupiter, and AssertJ. Specific APIs may vary by Spring Boot/Hibernate version; rely on dependency management and documentation for your project's exact version line.

---

## 1. Distinguishing three kinds of context

The word "context" is used across several layers. In a Spring/Hibernate application, distinguish at least three concepts.

| Concept | Managed by | Typical scope | Contains |
| --- | --- | --- | --- |
| Spring `ApplicationContext` | Spring container | Application lifetime | Beans, configuration, environment, event infrastructure |
| JPA `PersistenceContext` | JPA provider/Hibernate, via `EntityManager` | Usually bound to a transaction in Spring | Managed entities, identity map, dirty checking, snapshots |
| Database transaction | Transaction manager and database | One atomic unit of work | Locks, isolation, uncommitted writes, commit/rollback state |

The three concepts are related yet not synonymous.

### Spring ApplicationContext

`ApplicationContext` is the container that creates and manages Spring beans: controllers, services, repositories, `DataSource`, `EntityManagerFactory`, `PlatformTransactionManager`, configuration properties, event listeners, and other infrastructure beans.

`ApplicationContext` typically lives for the entire application lifecycle. It is not where entities loaded during a request reside.

### JPA PersistenceContext

`PersistenceContext` is the entity-management scope of an `EntityManager`. A managed entity has an identity in that context; Hibernate tracks its changes for dirty checking and synchronizes SQL on flush.

In standard Spring JPA setups, `EntityManager` is injected into beans via a shared proxy. When code runs inside a transaction, the proxy resolves the real `EntityManager` bound to the current transaction/thread.

A `PersistenceContext` can exist outside a transaction in certain configurations, such as Open EntityManager in View. Therefore, never infer that "the Session is still open" means "a transaction is still open".

### Database transaction

A transaction is the commit/rollback scope. It governs which SQL changes commit together and how concurrent transactions observe data per isolation level.

Transactions are usually opened by Spring via annotations or `TransactionTemplate`. Hibernate uses the `EntityManager`/`Session` participating in that transaction to flush SQL.

### Typical processing flow

```mermaid
sequenceDiagram
    participant C as Controller
    participant P as Spring Proxy
    participant S as Service
    participant R as Repository
    participant H as Hibernate / EntityManager
    participant DB as Database

    C->>P: Call use case
    P->>P: Begin transaction
    P->>S: Execute method
    S->>R: Find entity
    R->>H: Query
    H->>DB: SQL SELECT
    DB-->>H: Rows
    H-->>S: Managed entity
    S->>S: Apply domain rules / map DTO
    S->>R: Persist/update if needed
    R->>H: Mutate persistence context
    S-->>P: Return result
    P->>H: Flush pending changes
    H->>DB: SQL INSERT/UPDATE
    DB-->>P: Result
    P->>DB: COMMIT
    P-->>C: Return DTO
```

This is a conceptual flow. Hibernate may flush earlier than commit, such as before a query under `FlushMode.AUTO` or when the application calls `EntityManager.flush()`.

## 2. Assigning responsibilities per layer

A common structure:

```mermaid
flowchart TD
    HTTP["HTTP / Messaging / Scheduler"]
    C["Controller / Entry adapter"]
    S["Application service<br/>Use case + transaction boundary"]
    D["Domain model<br/>Rules and invariants"]
    R["Repository interface / implementation"]
    H["EntityManager / Hibernate"]
    DB[("Database")]

    HTTP --> C
    C --> S
    S --> D
    S --> R
    R --> H
    H --> DB
```

| Layer | Primary responsibility | Should not own |
| --- | --- | --- |
| Controller/adapter | Parse request, auth context, invoke use case, return DTO | Opening `EntityManager`/transactions per endpoint |
| Application service | Orchestrate use case, define transaction boundary, map results | Writing SQL or serializing lazy entities |
| Domain model | Invariants, state transitions, calculations | Depending on Spring container or `EntityManager` |
| Repository | Load/persist aggregates, query per contract | Deciding the entire use-case transaction |
| Hibernate/JPA | Mappings, persistence context, dirty checking, SQL | Business rules |
| Database | Constraints, isolation, durable storage | Orchestrating HTTP/application workflows |

Not every project needs a separate domain layer. Regardless of architecture, a clear place must own the transaction for each use case.

## 3. Letting Spring manage beans

Spring Boot typically auto-configures `EntityManagerFactory` and the transaction manager when appropriate dependencies and properties are present. Services and repositories should be Spring beans injected via constructors.

```java
@Service
public class PurchaseOrderService {

    private final PurchaseOrderRepository orders;

    public PurchaseOrderService(
            PurchaseOrderRepository orders) {
        this.orders = orders;
    }
}
```

Avoid instantiating dependencies with `new` in application code:

```java
public class PurchaseOrderController {

    private final PurchaseOrderService service =
        new PurchaseOrderService(
            new JpaPurchaseOrderRepository()
        );
}
```

Doing so bypasses Spring lifecycle, dependency injection, transaction proxies, exception translation, and shared configuration.

Constructor injection makes dependencies explicit, allows immutable beans, simplifies unit testing with fakes/mocks, catches circular dependencies early, and avoids field injection in tests.

### Do not manually create EntityManager in ordinary services

Avoid doing the following inside a Spring-managed service:

```java
EntityManagerFactory factory = ...;
EntityManager entityManager =
    factory.createEntityManager();

entityManager.getTransaction().begin();
```

This creates a separate persistence context outside Spring's transaction management. It may not join transactions with other repositories, may not close properly, and is hard to test.

Inject the Spring-managed `EntityManager` or use Spring Data repositories. Only create an `EntityManager` manually when you genuinely need a manual persistence lifecycle, such as infrastructure code independent of Spring; in that case, explicitly own begin/commit/rollback/close.

## 4. Configuring persistence in Spring Boot

Example configuration:

```yaml
spring:
  datasource:
    url: jdbc:postgresql://localhost:5432/orders
    username: app_user
    password: ${DB_PASSWORD}

  jpa:
    open-in-view: false
    hibernate:
      ddl-auto: validate
    properties:
      hibernate:
        jdbc:
          batch_size: 50
        order_inserts: true
        order_updates: true

  flyway:
    enabled: true
```

This is an illustrative configuration. Credentials must come from environment/secret management; never commit real passwords.

### Why disable Open EntityManager in View?

`spring.jpa.open-in-view=false` ensures the web layer does not rely on an `EntityManager` remaining open across the HTTP request. The service must load all required data and map DTOs before returning.

This configuration keeps controllers from accidentally lazy-loading entities after the service transaction, stops JSON serialization from silently emitting SQL, keeps required queries explicit in services/repositories, and ensures integration tests accurately reflect persistence boundaries.

Some server-rendered applications may intentionally choose OSIV. If enabled, understand that it opens a persistence context around the request rather than holding a single database transaction open throughout the request. This lesson prefers an API/service architecture with OSIV disabled.

### Hibernate ddl-auto

- `validate`: verifies partial mapping/schema compatibility supported by Hibernate.
- `none`: does not ask Hibernate to manage the schema.
- `create`/`create-drop`: usually reserved for intentional test/dev usage.
- `update`: should not be used as a production migration strategy.

Use Flyway/Liquibase or a managed migration tool to create schemas. Running Hibernate `validate` after migrations catches certain mismatches, though it does not replace verifying indexes, triggers, RLS policies, native SQL, or data contracts.

## 5. Placing transaction boundaries at the application service

A transaction should encompass an entire use case requiring atomicity.

```java
@Service
public class ConfirmOrderService {

    private final PurchaseOrderRepository orders;

    public ConfirmOrderService(
            PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public OrderSummary confirm(long orderId) {
        PurchaseOrder order = orders.findById(orderId)
            .orElseThrow(() ->
                new OrderNotFoundException(orderId)
            );

        order.confirm();

        return OrderSummary.from(order);
    }
}
```

The transaction starts before the method runs through the Spring proxy and commits when the method exits normally. If the method throws an unchecked exception, the transaction rolls back by default.

Here the service defines the boundary because it knows the use case must load `Order`, apply rules, and persist changes in one unit of work.

### Dirty checking: no need to save every managed entity

If `order` was loaded inside the transaction and remains managed, Hibernate tracks changes:

```java
@Transactional
public void rename(long id, String newName) {
    PurchaseOrder order = orders.findById(id)
        .orElseThrow();

    order.rename(newName);
    // Hibernate emits UPDATE on flush.
}
```

With Spring Data JPA, calling `repository.save(order)` after modifying a managed entity is unnecessary. Dirty checking synchronizes state on flush. Calling `save` may still conform to the repository contract, yet it is not required for Hibernate to detect changes on managed entities.

For new or detached entities, semantics differ; use `persist`/`save`/`merge` according to lifecycle and the appropriate repository API.

## 6. Repositories are not the sole place deciding transactions

Spring Data JPA repositories carry default transaction configuration for inherited CRUD methods. Read methods usually have a read-only hint; write methods have transactions. Custom declared query methods do not automatically receive identical transaction settings as inherited CRUD methods unless configured.

Even though repository methods have their own transactions, the application service should still define the boundary for multi-step use cases.

```java
@Transactional
public void transfer(long fromId, long toId, BigDecimal amount) {
    Account source = accounts.findById(fromId).orElseThrow();
    Account target = accounts.findById(toId).orElseThrow();

    source.withdraw(amount);
    target.deposit(amount);
}
```

Relying solely on two independent repository calls could result in two separate transactions; if the second fails, the first may already have committed. A service-level transaction keeps both changes in one transaction.

Repositories provide query/fetch behavior; application services own use-case atomicity.

## 7. Injecting EntityManager properly

When direct JPA APIs are needed:

```java
@Repository
public class JpaPurchaseOrderReader {

    @PersistenceContext
    private EntityManager entityManager;

    public Optional<PurchaseOrder> findWithLines(long id) {
        return entityManager.createQuery("""
            select distinct o
            from PurchaseOrder o
            left join fetch o.lines
            where o.id = :id
            """, PurchaseOrder.class)
            .setParameter("id", id)
            .getResultStream()
            .findFirst();
    }
}
```

In Spring, `@PersistenceContext` typically injects a shared `EntityManager` proxy. This proxy resolves the actual `EntityManager` bound to the current transaction/persistence context.

Constructor injection for `EntityManager` can use the shared proxy if configured properly, though `@PersistenceContext` is the traditional, easily recognizable JPA idiom in persistence adapters.

Never store an `EntityManager` in a mutable field holding a single manually opened instance across requests. Never share a Hibernate `Session` across threads.

## 8. PersistenceContext and transactions are related, not identical

In Spring JPA, a transaction usually pairs with an `EntityManager`/persistence context. However, a persistence context can open before or outlive a transaction, one context can participate in sequential transactions in some lifecycles, one transaction can coordinate multiple resources via an appropriate transaction manager, and entities become detached when the context closes or entities are cleared/detached.

### Entity states

```mermaid
stateDiagram-v2
    [*] --> Transient
    Transient --> Managed: persist / persist cascade
    Managed --> Detached: close / clear / detach
    Detached --> Managed: merge returns managed copy
    Managed --> Removed: remove
    Removed --> [*]: flush + commit
```

| State | Meaning |
| --- | --- |
| Transient | Java object not yet managed by a persistence context |
| Managed | Entity currently tracked by `EntityManager` |
| Detached | Entity previously managed, no longer in the context |
| Removed | Entity marked for deletion in the context |

`merge()` does not necessarily turn the passed-in object into a managed one. It copies state into a managed instance and returns that instance. Always use the return value of `merge` when a managed entity is needed.

## 9. Do not return entities directly across the HTTP boundary

A controller returning a JPA entity can accidentally trigger lazy loading inside the JSON serializer, N+1 queries as the serializer walks collections, infinite JSON recursion across bidirectional associations, exposure of internal fields, SQL running after the service transaction ended if OSIV is on, or `LazyInitializationException` if OSIV is off.

Return DTOs instead:

```java
public record OrderLineView(
    String productCode,
    int quantity,
    BigDecimal unitPrice
) {}

public record OrderDetails(
    long id,
    String orderNumber,
    String status,
    List<OrderLineView> lines
) {}
```

Map DTOs inside the service transaction:

```java
@Transactional(readOnly = true)
public OrderDetails getDetails(long id) {
    PurchaseOrder order = orders.findWithLinesById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));

    List<OrderLineView> lines = order.getLines().stream()
        .map(line -> new OrderLineView(
            line.getProductCode(),
            line.getQuantity(),
            line.getUnitPrice()
        ))
        .toList();

    return new OrderDetails(
        order.getId(),
        order.getOrderNumber(),
        order.getStatus().name(),
        lines
    );
}
```

The method maps all necessary data while the persistence context is still available. Once the service returns, the transaction interceptor commits/closes; the controller receives plain Java DTOs.

The controller only coordinates HTTP:

```java
@RestController
@RequestMapping("/orders")
public class PurchaseOrderController {

    private final PurchaseOrderService service;

    public PurchaseOrderController(
            PurchaseOrderService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public OrderDetails get(@PathVariable long id) {
        return service.getDetails(id);
    }
}
```

Controllers do not need `@Transactional` in normal cases. They should not control `EntityManager` lifecycles or decide query fetch graphs.

## 10. Loading the right data before mapping DTOs

Disabling OSIV does not mean every association must become eager. Choose a fetch strategy per use case.

### Fetch join

```java
@Query("""
    select distinct o
    from PurchaseOrder o
    left join fetch o.lines
    where o.id = :id
    """)
Optional<PurchaseOrder> findWithLinesById(long id);
```

Fits when loading one aggregate with a small collection that is explicitly needed.

### EntityGraph

```java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<PurchaseOrder> findDetailsById(long id);
```

`EntityGraph` expresses which associations to load for a specific query without forcing all queries on the entity to be eager.

### Projection

```java
public record OrderListRow(
    Long id,
    String orderNumber,
    String status
) {}

@Query("""
    select new com.example.orders.OrderListRow(
        o.id, o.orderNumber, o.status
    )
    from PurchaseOrder o
    where o.status = :status
    """)
List<OrderListRow> findRowsByStatus(OrderStatus status);
```

Projections fit list views that do not need to hydrate a full entity graph.

### Be careful with collection fetch joins and pagination

Collection fetch joins combined with pagination can cause duplicate rows, in-memory pagination, or Hibernate warnings/behaviors. For paginated list endpoints, it is usually better to query page IDs/projections first, load associations for that ID set in a second query preserving page ID order, or use DTO projections directly.

Do not use one collection fetch join for every query.

## 11. Open EntityManager in View (OSIV) and lazy loading

OSIV keeps an `EntityManager` open across the web request. It is often used to prevent `LazyInitializationException` when views/serializers access associations after a service method finishes.

However, OSIV can obscure persistence boundaries:

- Controllers/serializers do not realize they are emitting SQL.
- N+1 queries can happen during serialization.
- SQL can run after the business transaction.
- Response latency includes late-triggered queries.
- Tests may pass thanks to a request-bound `EntityManager` even when the service failed to load enough data.

### OSIV does not mean one transaction spans the whole request

An open persistence context does not necessarily mean a database transaction remains open. After the service transaction completes, lazy loads can run under different mechanics depending on provider/configuration and emit SQL outside business transactions.

Do not use OSIV as a substitute for fetch planning or DTO mapping.

### When might OSIV be enabled?

A legacy server-rendered application may intentionally enable OSIV. If enabled, document the reason and scope, monitor SQL during view rendering/serialization, test query counts, avoid writes outside service transactions, and avoid returning large entity graphs.

For APIs, disabling OSIV and mapping DTOs inside the service is a clear default.

## 12. @Transactional works via Spring proxies

The `@Transactional` annotation does not open a transaction by magic simply because a method is annotated. Spring typically wraps the bean in a proxy that intercepts invocations to apply transaction advice.

```mermaid
flowchart LR
    Caller["Controller / another bean"] --> Proxy["Spring transaction proxy"]
    Proxy --> Begin["Begin or join transaction"]
    Begin --> Method["Target service method"]
    Method --> Complete["Commit / rollback"]
    Complete --> Caller
```

Calls must go through the proxy for transaction advice to apply.

### Self-invocation bypasses the proxy

```java
@Service
public class ImportService {

    public void importAll() {
        importOne(); // Direct call on this
    }

    @Transactional
    public void importOne() {
        // No new transaction advice from self-invocation.
    }
}
```

If a caller invokes `importAll()` through the proxy, the proxy sees only `importAll`. The internal call `this.importOne()` never re-enters the proxy, so the annotation on `importOne` is not intercepted as expected.

How to handle:

- Move the transactional use case to a separate bean and invoke through the injected dependency.
- Place the transaction on the actual entry-point method invoked through the proxy.
- Use `TransactionTemplate` when programmatic boundaries are needed.
- Do not rely on self-injection or calling the proxy through itself as a default workaround.

```java
@Service
public class ImportCoordinator {

    private final ImportBatchService batches;

    public ImportCoordinator(ImportBatchService batches) {
        this.batches = batches;
    }

    public void importAll(List<Long> ids) {
        for (Long id : ids) {
            batches.importOne(id);
        }
    }
}

@Service
public class ImportBatchService {

    @Transactional
    public void importOne(Long id) {
        // One batch/item gets its own transaction.
    }
}
```

In this example, each call to `importOne` goes through `ImportBatchService`'s Spring proxy. Choose per-item vs whole-import transactions based on atomicity and workload size.

## 13. Method and class visibility affect proxies

To avoid misunderstandings:

- Spring proxy-based transaction management applies when invocations pass through the proxy.
- Public methods on service beans are the most predictable choice.
- JDK dynamic proxies and class-based proxies have different constraints.
- Final classes/methods cannot be overridden by CGLIB subclasses as required.
- Private methods are not suitable entry points for transaction annotations in proxy mode.

Some Spring versions support broader visibility cases in class-based proxies, yet transaction boundaries should not rely on subtle proxy behaviors. Use public methods on Spring-managed service beans and verify your actual configuration.

`@EnableTransactionManagement` is normally handled by Spring Boot auto-configuration when transaction infrastructure is present; there is no need to add it mechanically when Boot configures it. In Spring Framework applications without Boot, configure transaction management explicitly.

## 14. Propagation: join or start a new transaction?

Propagation determines how a method behaves when the caller already has a transaction.

| Propagation | General meaning | When to use |
| --- | --- | --- |
| `REQUIRED` | Join current transaction or start a new one | Default for most use cases |
| `REQUIRES_NEW` | Suspend current transaction, start a new one | Intentionally independent audit/side-effect writes |
| `SUPPORTS` | Join if present; otherwise run non-transactionally | Certain read operations depending on contract |
| `MANDATORY` | Caller must already have an active transaction | Persistence operations only valid inside a larger use case |
| `NOT_SUPPORTED` | Suspend current transaction and run non-transactionally | Work that should not hold a transaction |
| `NEVER` | Reject if a transaction is active | Explicit constraint for non-transactional operations |
| `NESTED` | Savepoint/nested semantics if supported by transaction manager | Special cases; not portable across all JPA setups |

Example:

```java
@Transactional
public void placeOrder(...) {
    inventory.reserve(...);   // REQUIRED: same transaction
    payments.recordIntent(...);
    orders.save(...);
}
```

If a `REQUIRED` operation throws an exception causing rollback, the entire shared transaction can roll back.

### REQUIRES_NEW is not a free "always save logs" trick

```java
@Transactional(propagation = Propagation.REQUIRES_NEW)
public void recordAudit(...) {
    auditRepository.save(...);
}
```

`REQUIRES_NEW` creates an independent transaction. It can commit the audit entry even if the outer business transaction rolls back. Sometimes that is intended, yet it can also record an audit entry stating an action succeeded when the business operation actually failed.

Moreover, the outer transaction may hold a connection while the new transaction demands a second connection, putting pressure on the connection pool. Use only when semantics are clearly defined.

### NESTED is not a universal nested JPA transaction

`NESTED` usually relies on savepoints and transaction manager/database support. Do not assume it acts like a nested `EntityManager` transaction across all JPA configurations. Check your specific transaction manager and DBMS before using it.

## 15. Isolation and readOnly are transaction attributes

Example:

```java
@Transactional(
    readOnly = true,
    isolation = Isolation.READ_COMMITTED
)
public OrderDetails getDetails(long id) {
    ...
}
```

- `isolation` can request an isolation level for a new transaction, though enforcement depends on the DBMS/transaction manager.
- `readOnly = true` is a hint to the transaction manager/provider/driver; it is not always a database-enforced prohibition on writes.
- `timeout` can cap transaction duration per manager support.
- `rollbackFor`/`noRollbackFor` control rollback rules.

Do not set `SERIALIZABLE` isolation on every method to be "safe"; it can increase blocking and retries. Choose based on consistency requirements and test on the target DB.

A read-only transaction does not solve N+1, missing indexes, or overly broad fetch graphs. Query design and observability are still required.

## 16. Default rollback rules and checked exceptions

By default, Spring rolls back transactions when a method throws a `RuntimeException` or `Error`. Checked exceptions normally do not trigger rollback under default rules.

```java
@Transactional
public void process() throws IOException {
    repository.save(entity);
    throw new IOException("File processing failed");
}
```

Depending on rollback rules, the transaction can commit even though a checked exception was thrown. If a checked exception indicates a failure requiring rollback:

```java
@Transactional(rollbackFor = IOException.class)
public void process() throws IOException {
    repository.save(entity);
    throw new IOException("File processing failed");
}
```

`noRollbackFor` can be configured when an exception represents a business outcome that should not roll back, though it must be deliberate.

### Do not catch and swallow exceptions inside a transaction

```java
@Transactional
public void updateOrder(long id) {
    try {
        repository.updateSomething(id);
    } catch (DataAccessException ex) {
        log.warn("Update failed", ex);
        // Returning normally may let the transaction commit
        // if the transaction was not marked rollback-only.
    }
}
```

If a database error already marked the transaction rollback-only, returning normally can still trigger `UnexpectedRollbackException` at commit. If rollback is desired, throw an appropriate exception or explicitly mark the transaction rollback-only.

Do not catch exceptions merely to hide failures and continue writing inside an invalidated transaction.

## 17. Flush is not commit

Three distinct actions:

- `persist()` puts a new entity into the persistence context.
- `flush()` synchronizes pending changes to SQL within the current transaction.
- `commit()` confirms the transaction and makes changes durable per DB semantics.

Flush does not guarantee the transaction committed. After flush, the transaction can still roll back.

SQL can be flushed when the application calls `EntityManager.flush()`, when the transaction commits, before a query when `FlushMode.AUTO` requires synchronization, or under provider-specific conditions.

Use flush in tests or when detecting constraint errors early, never as proof of a successful commit.

## 18. Handling constraint errors at the right boundary

A unique constraint may fail only when SQL is emitted at flush/commit. Thus, the exception can happen inside the method at an explicit flush, after the method body returns when the transaction interceptor commits, or at the caller's transaction boundary if a transaction was joined.

Do not put try/catch only around a repository call if the error actually triggers at commit after the repository returns.

Application boundaries can translate persistence errors into response/domain errors while preserving proper transaction rollback. Controller advice can handle exceptions after the proxy finishes rolling back.

## 19. Transaction boundaries should not wrap long remote calls

An anti-pattern:

```java
@Transactional
public void checkout(long orderId) {
    Order order = orders.findById(orderId).orElseThrow();

    paymentClient.charge(order.total()); // HTTP call
    shippingClient.reserve(order);        // HTTP call

    order.markPaid();
}
```

The DB transaction holds connections/locks while waiting on the network. Remote calls can time out, retry, or succeed while the DB rolls back. Database transactions do not span external HTTP services.

Options:

- Move external system calls outside the DB transaction.
- Use a state machine/pending state.
- Use an outbox to publish events after commit.
- Use sagas/compensation for multi-service workflows.
- Design idempotency keys for payment/remote operations.
- Keep transactions short, wrapping only DB changes needing atomicity.

You cannot achieve distributed atomicity merely by putting `@Transactional` on a method calling multiple clients.

## 20. Transactional events: after commit

Spring supports `@TransactionalEventListener` to process events by transaction phase:

```java
@Component
public class OrderEventListener {

    @TransactionalEventListener(
        phase = TransactionPhase.AFTER_COMMIT
    )
    public void onOrderConfirmed(OrderConfirmed event) {
        // Runs only after the publishing transaction commits.
    }
}
```

This avoids sending notifications for DB changes that rolled back.

However, an `AFTER_COMMIT` listener provides no durable delivery guarantee by itself. The process can crash after commit before the listener completes. When events must be delivered reliably, use a transactional outbox: write an outbox row in the same transaction as the aggregate, then let a worker publish and retry idempotently.

After commit, the original transaction has finished. If the listener needs a new transaction, put the handler method in another bean with `@Transactional(propagation = REQUIRES_NEW)` or use an appropriate transaction template. Avoid self-invocation that drops proxy advice.

`@Async` runs on another executor/thread. The caller's thread-bound transaction context does not automatically transfer to the new thread. If an async listener needs DB access, open a separate transaction in the worker/service and pass IDs/DTOs, never managed entities.

## 21. @Async, executors, and thread boundaries

Spring JPA transaction resources are typically bound to the current thread. Therefore:

- Never pass `EntityManager`/`Session` to another thread.
- Never share managed entities across threads.
- Never assume `@Async` inherits the caller's transaction.
- Never use parallel streams over entity collections to run persistence operations on a shared context.
- Pass identifiers or immutable DTOs.
- Let workers open their own transactions when needed.

Example:

```java
@Service
public class OrderExportScheduler {

    private final OrderExportWorker worker;

    public OrderExportScheduler(OrderExportWorker worker) {
        this.worker = worker;
    }

    @Async
    public CompletableFuture<Void> exportAsync(long orderId) {
        worker.exportOne(orderId);
        return CompletableFuture.completedFuture(null);
    }
}

@Service
public class OrderExportWorker {

    private final PurchaseOrderRepository orders;

    public OrderExportWorker(PurchaseOrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public void exportOne(long orderId) {
        PurchaseOrder order = orders.findById(orderId)
            .orElseThrow();
        // Load data and produce a detached DTO/export payload.
    }
}
```

`OrderExportWorker` is a separate bean so transactional calls pass through the proxy. If `exportAsync` called a private transactional method on itself, the annotation would not apply under proxy mode.

## 22. Scheduled jobs and batch processing

A scheduled job may process thousands of rows. Do not default to a single transaction for the whole job.

### Whole-job transaction

Fits small datasets where whole-batch atomicity is required and transaction duration/locks are controlled. Risks include long-held connections/locks, large persistence contexts, and costly rollbacks.

### Per-chunk transaction

```java
@Component
public class ExpiredOrderJob {

    private final ExpiredOrderChunkService chunks;

    public ExpiredOrderJob(ExpiredOrderChunkService chunks) {
        this.chunks = chunks;
    }

    @Scheduled(cron = "0 */5 * * * *")
    public void run() {
        Long cursor = null;

        while (true) {
            ChunkResult result = chunks.processNext(cursor, 200);

            if (result.processed() == 0) {
                break;
            }
            cursor = result.lastId();
        }
    }
}

@Service
public class ExpiredOrderChunkService {

    @Transactional
    public ChunkResult processNext(Long cursor, int size) {
        // Load one stable chunk, update it, return checkpoint.
    }
}
```

Each chunk gets its own transaction; a failing chunk does not roll back previously committed chunks. Checkpoints/idempotency are needed so jobs can restart safely.

When processing many entities, consider flushing/clearing per chunk to keep the persistence context from holding too many managed objects. Be careful when clearing, as entities kept in memory become detached.

## 23. Transactions and Spring Data repository methods

A service may call multiple repositories; all should participate in the corresponding transaction manager and resource.

```java
@Transactional
public void confirmAndReserve(long orderId) {
    PurchaseOrder order = orders.findById(orderId)
        .orElseThrow();

    order.confirm();
    inventory.reserve(order.getLines());
    audit.recordConfirmation(orderId);
}
```

If `inventory` and `audit` share the same `DataSource`/transaction manager, `REQUIRED` joins the active transaction. If they use a different datasource, a single default transaction manager does not automatically produce an atomic commit across both DBs.

With multiple datasources, specify which transaction manager to use via `@Transactional("ordersTransactionManager")` or matching configuration. If distributed atomicity is required, evaluate XA/JTA or outbox/saga designs; never assume two local transactions act as one atomic transaction.

## 24. Multiple transaction managers and multiple persistence units

An application may have two databases:

- `ordersDataSource` + `ordersEntityManagerFactory` + `ordersTransactionManager`.
- `reportingDataSource` + `reportingEntityManagerFactory` + `reportingTransactionManager`.

Each repository must bind to the right persistence unit. Services must select the matching transaction manager.

```java
@Transactional("ordersTransactionManager")
public void updateOrder(...) {
    ...
}
```

If a method writes to both the orders DB and reporting DB, annotating with one transaction manager does not guarantee simultaneous commit/rollback on the other DB.

How to handle depends on consistency requirements: eventual consistency via outbox/CDC, distributed transactions if infrastructure supports them, or two-step writes with compensation. Document failure modes explicitly.

## 25. Do not open transactions too early in controllers

A controller annotated `@Transactional` can inadvertently hold a transaction open throughout request parsing, validation, service calls, DTO serialization, and response writing.

This boundary is usually too wide and hard to observe. Let controllers call services; services open transactions for persistence/use cases.

Exceptions may exist in server-rendered apps or very specific use cases, yet must be justified explicitly and transaction durations measured.

## 26. Domain events inside transactions

An aggregate can record domain events during state transitions:

```java
public void confirm() {
    if (status != OrderStatus.DRAFT) {
        throw new IllegalStateException("Order is not draft");
    }

    status = OrderStatus.CONFIRMED;
    registerEvent(new OrderConfirmed(id));
}
```

The application service then persists the aggregate and writes an outbox row in the same transaction:

```java
@Transactional
public void confirm(long id) {
    PurchaseOrder order = orders.findById(id).orElseThrow();
    order.confirm();

    outbox.save(OutboxMessage.from(order.pullEvents()));
}
```

When commit succeeds, both the order and the outbox row become durable. A publisher reads the outbox in a separate transaction and sends messages. Publishers need retries/idempotency because publishing can succeed while marking the row sent fails.

Never publish messages directly before DB commit if consumers might act on state that later rolls back.

## 27. Entity callbacks do not replace application transaction design

JPA callbacks like `@PrePersist`, `@PreUpdate`, and `@PostLoad` suit limited entity-lifecycle logic. They should not perform remote HTTP calls, send emails, open complex nested transactions, call repositories via Spring beans indirectly, or orchestrate multi-aggregate business workflows.

Callbacks execute inside the persistence provider's lifecycle with clear constraints. Keep orchestration in application services or event/outbox flows.

## 28. Transaction timeouts and connection pools

Long transactions hold connections from the pool and locks in the DB. When many requests do this simultaneously, pending pool requests rise, other requests wait for connections, DB lock waits climb, deadlocks/timeouts can occur, and throughput drops even when application CPU is low.

Monitor transaction duration, connection acquisition time, active/pending connections, DB lock waits, and slow queries.

```java
@Transactional(timeout = 10)
public void processOrder(long id) {
    ...
}
```

Timeout semantics depend on the transaction manager/driver/database and may not abort every remote operation. Never treat timeouts as a substitute for designing short transactions.

## 29. Optimistic locking within service boundaries

Entities carry a version field:

```java
@Version
private long version;
```

When two transactions load version V, the first to commit increments version. The second updates with stale version V, fails to match, and Hibernate throws an optimistic lock exception.

The service or boundary can translate the conflict:

```java
@Transactional
public void changeAddress(long id, Address address) {
    PurchaseOrder order = orders.findById(id)
        .orElseThrow();

    order.changeAddress(address);
}
```

The exception can surface at flush/commit—after the service body exits. Controller advice or application boundaries must handle the conflict appropriately, typically returning a conflict response or asking the client to reload/retry.

Do not automatically retry a transaction that performs external side effects without idempotency design.

## 30. Pessimistic locking and transaction scope

Repositories can use:

```java
@Lock(LockModeType.PESSIMISTIC_WRITE)
@Query("select o from PurchaseOrder o where o.id = :id")
Optional<PurchaseOrder> findForUpdate(long id);
```

Locks are held per transaction/database semantics. Transactions must be short; make no remote API calls while holding locks; configure timeouts appropriately; verify DBMS/dialect; handle lock timeouts/deadlocks; and test with two real transactions.

Do not use pessimistic locks simply to hide a domain invariant that could be protected by a unique constraint or optimistic version.

## 31. Transactional boundaries across controller, service, and repository

An understandable convention:

| Component | Default transaction |
| --- | --- |
| Controller | Does not open transactions |
| Application service command | `@Transactional` |
| Application service query | `@Transactional(readOnly = true)` when appropriate |
| Repository | Spring Data/default transaction or joins caller transaction |
| Domain object | Does not manage transactions |
| DTO mapper | Runs inside service transaction if reading lazy state |
| Async worker | Own transaction inside worker service |
| Scheduled entry point | No long transaction; invokes transactional chunk service |

This is a guideline, not a rigid law. A pure query projection might not need explicit annotations if the repository manages it. However, use cases combining multiple persistence operations need explicit service boundaries.

---

## 32. Testing: distinguishing Spring context from persistence behavior

Tests can boot a Spring `ApplicationContext` without proving transaction semantics. Likewise, domain logic can be tested without Spring.

| Test kind | Spring context | Hibernate/DB | Goal |
| --- | --- | --- | --- |
| Pure unit | No | No | Domain rules/service orchestration |
| Repository slice | Partial | Yes | Mappings/queries/persistence behavior |
| Service integration | Yes | Yes | DI, transaction boundaries, repositories working together |
| Full application | Yes, broad | Yes | HTTP/security/events/config end-to-end |

### Unit testing services with constructor injection

```java
@ExtendWith(MockitoExtension.class)
class ConfirmOrderServiceTest {

    @Mock
    PurchaseOrderRepository orders;

    @InjectMocks
    ConfirmOrderService service;

    @Test
    void confirmsExistingOrder() {
        PurchaseOrder order = draftOrder();

        when(orders.findById(10L))
            .thenReturn(Optional.of(order));

        service.confirm(10L);

        assertThat(order.getStatus())
            .isEqualTo(OrderStatus.CONFIRMED);
    }
}
```

This is a unit test of logic/service orchestration. It does not prove `@Transactional` is applied because the service is instantiated directly by the test, bypassing Spring proxies.

## 33. Repository tests with @DataJpaTest

```java
@DataJpaTest
class PurchaseOrderRepositoryTest {

    @Autowired
    PurchaseOrderRepository orders;

    @Autowired
    TestEntityManager entityManager;

    @Test
    void reloadsPersistedOrder() {
        PurchaseOrder order = draftOrder();

        entityManager.persist(order);
        entityManager.flush();
        entityManager.clear();

        PurchaseOrder loaded =
            orders.findById(order.getId()).orElseThrow();

        assertThat(loaded.getStatus())
            .isEqualTo(OrderStatus.DRAFT);
    }
}
```

`@DataJpaTest` creates a JPA-focused test slice. Default configuration may swap the datasource for an embedded database if dependencies permit. Use Testcontainers or explicit configuration when testing the target DBMS.

### Default transactions in @DataJpaTest

Spring Boot JPA slice tests typically run each test in a transaction and roll back afterward. This helps isolation, yet does not prove real commits: after-commit listeners do not fire as for committed transactions; other threads do not join the test transaction; deferred constraints might only fail on commit; and async workers cannot see uncommitted data.

Flush/clear remains useful to verify SQL and reload within the test transaction, though it does not replace commit/visibility tests.

## 34. Testing service transactions through Spring proxies

To verify transaction behavior, invoke the Spring-managed bean from `ApplicationContext`, not via `new`.

```java
@SpringBootTest
class ConfirmOrderTransactionTest {

    @Autowired
    ConfirmOrderService service;

    @Autowired
    PurchaseOrderRepository orders;

    @Test
    void serviceCommitsOrderState() {
        long id = createCommittedDraftOrder();

        service.confirm(id);

        // Verify via a fresh repository/context or new transaction.
    }
}
```

This illustrates obtaining the bean from Spring. If the test method itself has `@Transactional`, a `REQUIRED` service joins the test transaction and no real commit occurs until the end of the test, which the test framework then rolls back. To prove commit, control test transactions explicitly or leave the test method non-transactional.

### Verifying with TransactionTemplate

```java
@Autowired
PlatformTransactionManager transactionManager;

@Autowired
PurchaseOrderRepository orders;

@Test
void committedStateIsVisibleInNewTransaction() {
    long id = createCommittedDraftOrder();

    service.confirm(id);

    TransactionTemplate verifier =
        new TransactionTemplate(transactionManager);

    OrderStatus status = verifier.execute(tx ->
        orders.findById(id).orElseThrow().getStatus()
    );

    assertThat(status).isEqualTo(OrderStatus.CONFIRMED);
}
```

Ensure the test method has no outer transaction if verifying independent service commits. In real tests, create fixtures in committed transactions and clean up explicitly.

## 35. Testing service rollbacks

A use case may modify two records. When the second step fails, both must roll back.

You can write an integration test: create committed fixtures; invoke the service via the Spring proxy; force the second step to throw an unchecked exception after the first step mutated a managed entity; catch the exception outside the proxy call; open a fresh transaction and verify database state did not change.

Never assert only the exception. Verify DB state after rollback through a fresh persistence context.

If the service catches the exception and returns normally, the transaction interceptor may never see the exception to apply default rollback rules. Unless the transaction was marked rollback-only, changes could commit. Design exception handling and rollback rules by contract, not assuming "logging an error is enough".

## 36. Testing after-commit events

An after-commit test should prove the listener runs only after commit: invoke the use case via Spring proxy, confirm the listener has not run before commit, commit the transaction, confirm the listener ran, roll back another case, and confirm the listener did not run.

If the listener is async, wait for completion using synchronization/polling with timeouts instead of fixed sleeps.

If event delivery must survive process crashes, test the outbox row in the same transaction and publisher retries; never treat an in-memory listener as durable messaging.

## 37. Testing lazy boundaries with OSIV disabled

An integration test should load entities inside the service transaction, map DTOs inside the service, return DTOs to the controller/test, confirm serialization requires no persistence context, and separately test that accessing lazy associations on detached entities throws an exception if that is the expected boundary.

Set `spring.jpa.open-in-view=false` in the test profile to match production. If tests leave OSIV enabled, controller tests may pass thanks to a request-bound context even though the service forgot to load needed data.

## 38. Testing async transactions

To test workers:

- Invoke the async entry point through the Spring proxy.
- Worker opens its own transaction.
- Pass IDs/DTOs rather than managed entities.
- Use latches/futures/Awaitility to await results.
- Verify DB state via a fresh transaction.
- Include timeouts so CI cannot hang.
- Never assume the test transaction transfers to worker threads.

Do not put `@Transactional` on the test method, launch an async worker, and expect the worker to see uncommitted fixtures. Commit fixtures before starting the worker.

## 39. Testing transaction propagation

Some integration tests can verify `REQUIRED` joining the caller transaction, `REQUIRES_NEW` committing independently when the outer transaction rolls back, `MANDATORY` failing when no transaction exists, `NOT_SUPPORTED` running outside transactions, rollback-only propagation, and timeouts/isolation if supported by the DBMS.

There is no need to test every propagation mode if the application does not use it. Focus on semantics that form real codebase contracts.

Example testing `REQUIRED`: service A calls service B; B writes a row; A throws an exception; a fresh transaction confirms both changes rolled back.

Example testing `REQUIRES_NEW`: B writes an independent audit record; A rolls back; the audit record still exists if that is the chosen policy. The test should also verify whether those semantics match business intent.

## 40. Testing with a production-like database

H2 can suit portable repository tests, yet does not prove all PostgreSQL/MySQL/Oracle semantics.

Use Testcontainers when verifying dialect-specific SQL, JSON/array/UUID types, sequences/identity, locking/isolation, native queries, migration DDL, generated columns/triggers, and precision/timezone behavior.

Point the test datasource to the container and run real migrations if that is how production builds its schema.

---

## 41. ApplicationContext startup and test slicing

Not every test needs to boot the entire application.

- `@DataJpaTest`: focused on JPA/repositories.
- `@JdbcTest`: focused on JDBC.
- `@WebMvcTest`: focused on MVC/controllers, usually mocking services.
- `@SpringBootTest`: boots a broader application context.
- Pure JUnit: does not boot Spring.

Pick the slice matching the question. `@WebMvcTest` proves a controller returns the expected status/body with a mocked service, not transactions/Hibernate. `@DataJpaTest` proves repository behavior, not HTTP/security filters. `@SpringBootTest` checks wide integration at the cost of slower startup and broader dependencies.

### Do not manually construct ApplicationContext in production flows

Avoid calling `new AnnotationConfigApplicationContext(...)` inside controllers/services merely to fetch beans. `ApplicationContext` belongs to the application lifecycle, not per-request object factories.

If multiple configurations are needed, use profiles/configuration classes and dependency injection. Never boot nested contexts per test method.

## 42. Spring bean scope and EntityManager scope are different

Service/repository beans are typically singletons. That does not mean they hold a single shared `EntityManager`/`Session` across all requests.

The shared `EntityManager` proxy is thread/transaction-aware infrastructure. It resolves the actual `EntityManager` for the active context.

Never store managed entities in singleton fields:

```java
@Service
public class BadOrderCache {

    private PurchaseOrder currentOrder; // Unsafe

    public void setCurrentOrder(PurchaseOrder order) {
        this.currentOrder = order;
    }
}
```

Entities become detached after transactions, get shared across requests, and carry unsafe lazy proxies.

If caching is needed, use a cache abstraction with DTOs/immutable values or an appropriate cache provider; never use managed entities as application-wide shared state.

## 43. Transaction contexts do not cross threads via ThreadLocal

Spring imperative transaction management typically binds resources to the current thread. Consequently, `CompletableFuture.supplyAsync` on another thread does not join the transaction; `@Async` does not inherit `EntityManager`; parallel streams are unsafe with shared persistence contexts; and new threads need their own transactions if accessing the DB.

Reactive transactions use the Reactor context, with semantics distinct from thread-bound imperative JPA. JPA/Hibernate is a blocking persistence API. Do not put `EntityManager` into a reactive pipeline expecting it to behave like a reactive transaction manager. If combining WebFlux with JPA, manage blocking execution and thread boundaries explicitly; consider a reactive database stack when non-blocking end-to-end is required.

## 44. Application events and transaction synchronization

Spring application events by default can publish and invoke listeners synchronously on the current thread. If an event is published inside a transaction, listeners normally run immediately upon publish unless `@TransactionalEventListener` is used.

Phases: `BEFORE_COMMIT`, `AFTER_COMMIT`, `AFTER_ROLLBACK`, and `AFTER_COMPLETION`.

Choose the phase matching semantics. `BEFORE_COMMIT` stays inside the transaction and listener failures can affect commit. `AFTER_COMMIT` runs once the transaction committed; listener failures cannot roll back an already committed transaction.

Do not use listeners to obscure transaction boundaries. Event names and phases should make clear when side effects are permitted to happen.

## 45. Outbox when reliable event delivery is needed

```mermaid
flowchart TD
    A["Application service transaction"] --> B["Update aggregate"]
    B --> C["Insert outbox row"]
    C --> D["Commit both together"]
    D --> E["Outbox publisher"]
    E --> F["Message broker"]
    F --> G["Consumer"]
    G --> H["Idempotent handling"]
```

The publisher runs in a separate transaction, claims rows, sends messages, and marks them sent per policy. If the broker receives a message yet the app crashes before marking sent, the message may be redelivered. Consumers must be idempotent.

Outbox ensures DB state and publish intent are written atomically; it does not turn network delivery into absolute exactly-once.

## 46. Transaction boundaries for file import/export

Large file imports contain many rows. Do not read an entire file and hold a transaction open across the whole parse.

One approach:

1. Parse/validate the file into chunks outside DB transactions.
2. Call a transactional service per chunk.
3. Record checkpoints and results.
4. Retry failed chunks via idempotency keys.
5. Maintain job state for resumption.
6. Never hold `EntityManager` open while waiting on network uploads/downloads.

If the business demands whole-file all-or-nothing, evaluate data size, staging tables, bulk loading, validation phases, and transaction cost. Do not assume one gigantic transaction is a safe default.

## 47. Transaction boundaries for read APIs

A read API typically loads projections/entity graphs per use case, maps DTOs, closes the transaction, and serializes responses outside the persistence context.

```java
@Transactional(readOnly = true)
public Page<OrderListItem> search(OrderFilter filter, Pageable page) {
    return repository.searchRows(filter, page);
}
```

If the repository returns DTO projections, the method does not need to retain an entity graph. If it returns entities, map before the method ends.

Do not use `readOnly = true` as an excuse to return entities to controllers hoping OSIV handles lazy loading.

## 48. Transaction boundaries for command APIs

Command APIs typically wrap loading the aggregate, validating domain transitions, updating the aggregate, persisting atomic outbox/audit rows, and constructing response DTOs in one transaction.

```java
@Transactional
public OrderDetails cancel(long id, CancelReason reason) {
    PurchaseOrder order = orders.findById(id)
        .orElseThrow();

    order.cancel(reason);
    outbox.save(OutboxMessage.orderCancelled(order));

    return mapper.toDetails(order);
}
```

Any associations the mapper needs must be prepared explicitly. Never leave controllers or serializers to lazy-load after commit.

## 49. Spring Security and transaction ordering

When transactions depend on tenant/user context, establish the ordering: authentication, authorization/tenant resolution, transaction begin, Hibernate tenant/session selection, repository queries, transaction completion, and context cleanup.

Tenant context must be set before Hibernate opens a Session or resolves a tenant connection. `ThreadLocal` tenant contexts must be cleared on every path, including exceptions. Async workers must receive tenant identity explicitly and establish their own context.

Never read tenant from a mutable singleton field. Test both request boundaries and persistence tenant isolation.

## 50. Multi-tenancy and EntityManager lifecycles

With Hibernate multi-tenancy, the tenant identifier is typically resolved when the `Session`/`EntityManager` is created. Do not switch tenants mid-flight within the same persistence context.

One service transaction should belong to one tenant. To process multiple tenants, split by tenant and open separate persistence contexts/transactions per unit of work.

Test that Tenant A cannot read Tenant B's rows, cache keys include tenant, native SQL/JDBC paths respect tenant policies, background jobs open Sessions with the right tenant, tenant contexts clear after requests, and cross-tenant associations are blocked by schema/constraints/policies.

---

## 51. Common Spring/Hibernate integration mistakes

1. **Instantiating services with `new`:** bypasses proxies/DI. Inject beans via constructors.
2. **Opening `EntityManager` manually in services:** does not join Spring transactions. Use shared `EntityManager`/repositories.
3. **Putting transactions on controllers:** overly wide boundaries. Put them on application services.
4. **Confusing `ApplicationContext` with `PersistenceContext`:** two different lifecycles. Distinguish bean containers from entity identity maps.
5. **Assuming an open Session means an open transaction:** OSIV can keep contexts open outside transactions. Disable OSIV or understand its behavior.
6. **Returning entities to JSON serializers:** lazy SQL/N+1/loops. Map DTOs in services.
7. **Self-invocation with `@Transactional`:** bypasses proxies. Extract beans or adjust entry boundaries.
8. **Annotating private methods:** proxy mode does not intercept as expected. Use public service entry points.
9. **Calling transactional methods within the same class:** annotations do not apply via proxy. Move the method to another bean.
10. **Catching exceptions and returning normally:** transactions may commit or be rollback-only. Define rollback semantics clearly.
11. **Assuming checked exceptions always roll back:** default rules usually do not roll back checked exceptions. Use `rollbackFor` when needed.
12. **Making remote HTTP calls inside DB transactions:** holds connections/locks without distributed atomicity. Separate workflows/outbox.
13. **Using `REQUIRES_NEW` casually:** causes independent commits and extra connection usage. Use only when semantics require it.
14. **Assuming `NESTED` always works with JPA:** savepoint support depends on manager/DB. Check configuration.
15. **Treating `readOnly` as a security control:** it is typically a hint. Use DB permissions/constraints when enforcement is needed.
16. **Treating `flush` as `commit`:** flush only sends SQL within the transaction. Only commit ends the transaction.
17. **Relying on repository transactions for multi-step use cases:** calls can split across transactions. Place boundaries at the service.
18. **Never testing real commits:** test transaction rollbacks mask behaviors. Use explicit test transactions.
19. **Passing managed entities from requests to async tasks:** persistence contexts are not thread-safe. Pass IDs/DTOs.
20. **Overly long scheduled job transactions:** pool/locks/persistence contexts grow. Split into chunks.
21. **Collection fetch joins with pagination:** duplicates/in-memory paging. Page IDs/projections and fetch in a second query.
22. **OSIV hiding N+1:** SQL runs during serialization. Disable OSIV and test query behavior.
23. **Testing with manually constructed instances instead of Spring beans:** proves nothing about transactions. Obtain beans from `ApplicationContext`.
24. **Reading uncommitted test fixtures from worker threads:** workers cannot see uncommitted data. Commit fixtures first.
25. **Using two transaction managers assuming atomicity:** local transactions do not coordinate automatically. Use outbox/XA/sagas as required.
26. **Treating `AFTER_COMMIT` listeners as durable:** processes can crash before delivery. Use outbox when durability is required.
27. **Singleton entity caches:** managed/detached state shared across threads. Cache DTOs/immutable values.
28. **Changing tenants after Session opens:** persistence context retains old tenant. One tenant per context.
29. **Testing only repositories and skipping service boundaries:** leaves orchestration/rollback untested. Add use-case integration tests.
30. **Enabling OSIV in tests while disabling it in production:** tests fail to reflect real boundaries. Align profiles or test both explicitly.

---

## 52. Practice exercises

1. **Create Spring service and repository:** create a Spring Boot application with `EntityManagerFactory`, transaction manager, repository, and service. Inject dependencies via constructors.
2. **Command transaction boundary:** create `Order` and `OrderLine`s in one service transaction; if one line is invalid, confirm full rollback.
3. **Distinguish the three contexts:** log Spring bean identities across requests and managed entity identities within transactions; verify singleton services do not imply one shared `EntityManager`.
4. **Disable OSIV and map DTOs:** set `spring.jpa.open-in-view=false`, load lines via fetch join/entity graph, and map DTOs inside the service; verify serialization emits no SQL.
5. **Catch self-invocation bugs:** create service A calling an internal transactional method on itself; demonstrate the annotation fails to create a new boundary; refactor the method into bean B.
6. **Verify rollback rules:** persist an entity then throw `RuntimeException` and a checked exception; observe default behavior, add `rollbackFor`, and re-verify.
7. **`REQUIRED` and `REQUIRES_NEW`:** verify `REQUIRED` rolls back together; verify `REQUIRES_NEW` commits independently when the outer transaction rolls back.
8. **Dirty checking:** load a managed entity, modify a field without calling `save`, flush and reload; then detach the entity and observe the difference.
9. **Async workers:** pass an entity ID instead of an entity; the worker opens its own transaction, loads data, and writes results; commit fixtures before running.
10. **After-commit and outbox:** publish an event inside a transaction, verify the listener does not run on rollback; write outbox alongside the aggregate and verify atomicity.
11. **Chunked scheduled job:** process data using keyset pagination, each chunk in its own transaction with checkpoints; stop and resume to verify idempotency.
12. **Test slices:** write repository tests with `@DataJpaTest` and service transaction tests with `@SpringBootTest`; document what each test proves.
13. **Test real commits:** leave the test method non-transactional; invoke the service through the Spring proxy and verify in a fresh transaction.
14. **Test fetch plans:** build a paginated list endpoint; compare projections, entity graphs, and collection fetch joins; verify query counts.
15. **Tenant/thread boundaries:** set tenant context on requests, launch async workers with explicit tenant identity, confirm fresh Sessions use the right tenant and contexts clear cleanly.

---

## 53. Self-check questions

**1. What is the Spring `ApplicationContext`?**  
The container managing beans, configuration, and application infrastructure across the application lifecycle.

**2. What is the JPA `PersistenceContext`?**  
The `EntityManager` scope managing managed entities, the identity map, and dirty checking.

**3. How does a database transaction differ from `PersistenceContext`?**  
A transaction controls commit/rollback and isolation; `PersistenceContext` tracks entity state. They are commonly paired in Spring JPA yet are not identical.

**4. Why shouldn't you create an `EntityManager` manually inside ordinary services?**  
It may sit outside Spring's transaction/resource lifecycle and be difficult to close properly.

**5. Why are transaction boundaries typically placed on services?**  
Services know the full use case and which persistence operations must be atomic.

**6. What is dirty checking?**  
Hibernate detecting changes on managed entities and synchronizing them at flush.

**7. Does a managed entity need `save` after every mutation?**  
Not necessarily; if the entity remains managed in an active transaction, dirty checking suffices.

**8. Does `flush()` commit a transaction?**  
No; flush sends SQL within the current transaction, which can still roll back.

**9. Why return DTOs instead of entities?**  
DTOs prevent serializers from touching lazy state, triggering N+1, creating cycles, or leaking fields beyond the contract.

**10. What does OSIV do?**  
Keeps an `EntityManager`/persistence context open across web requests per configuration, potentially allowing lazy loading outside service transactions.

**11. Does OSIV mean a transaction stays open throughout the request?**  
No. Persistence context and database transaction are separate lifecycles.

**12. Why does disabling OSIV clarify boundaries?**  
Services must load and map required data before returning responses; serialization cannot emit hidden SQL.

**13. How is `@Transactional` applied?**  
Typically via a Spring AOP proxy intercepting invocations on Spring-managed beans.

**14. What is self-invocation?**  
A method in a bean calling another method on `this`; internal calls bypass the proxy so transaction advice on the target method may not execute.

**15. Why prefer public service entry points?**  
They are predictable and compatible with proxy-based transaction management.

**16. What does `REQUIRED` mean?**  
Join the active transaction or create a new one if none exists.

**17. What does `REQUIRES_NEW` mean?**  
Suspend the current transaction and create a new independent transaction.

**18. Why can `REQUIRES_NEW` be dangerous?**  
It can commit independently of outer business logic and consumes an extra connection while the outer transaction still holds resources.

**19. Does `NESTED` always work with JPA?**  
No; it depends on transaction manager, savepoint, and DB support.

**20. Does `readOnly=true` forbid all database writes?**  
Not necessarily; it is typically a hint to the transaction manager/provider/driver.

**21. On which exceptions does Spring roll back by default?**  
Unchecked `RuntimeException` and `Error`; checked exceptions usually do not roll back unless configured.

**22. How do you roll back on checked exceptions?**  
Use `rollbackFor` appropriately or configure rollback rules.

**23. Why can catching an exception and returning normally be dangerous?**  
The transaction may commit or already be marked rollback-only; handle rollback semantics explicitly.

**24. Why not call HTTP services inside long DB transactions?**  
Holds connections/locks during network waits and provides no distributed atomicity.

**25. Does `@Async` inherit the caller's transaction?**  
No; new threads do not receive thread-bound transaction contexts automatically.

**26. What should async workers receive?**  
Identifiers or immutable DTOs; workers load entities inside their own transactions when needed.

**27. What does `@TransactionalEventListener(AFTER_COMMIT)` guarantee?**  
The listener runs after the transaction commits; it does not guarantee durable delivery across process crashes.

**28. When is a transactional outbox needed?**  
When DB updates and event publish intent must be recorded atomically with durable retries/delivery.

**29. Why don't `@DataJpaTest` tests prove real commits?**  
Test slices typically wrap each test in a transaction that rolls back afterward.

**30. How do you test service transactions through Spring proxies?**  
Inject the bean from `ApplicationContext` and invoke via that bean, never `new`.

**31. Why must async tests commit fixtures first?**  
Worker threads cannot see uncommitted data inside another thread's test transaction.

**32. Are collection fetch joins always suitable with pagination?**  
No; they can create duplicate rows or in-memory pagination. Page IDs/projections and fetch separately.

**33. Why not store managed entities in singleton fields?**  
Entities can become detached, hold lazy proxies, and be shared unsafely across requests/threads.

**34. Does one transaction manager commit two databases atomically?**  
No; distributed transactions or alternative consistency designs like outbox/sagas are needed.

**35. Which boundaries must be clearest in Spring/Hibernate?**  
Bean lifecycles belong to Spring `ApplicationContext`; entity state belongs to `PersistenceContext`; atomicity belongs to transactions; use-case services define where persistence operations open and complete.

---

## 54. Spring/Hibernate integration checklist

### Spring container and persistence context

1. [ ] Services/repositories are managed by Spring and injected via constructors.
2. [ ] `EntityManager` is not manually created in ordinary application services.
3. [ ] `ApplicationContext`, `PersistenceContext`, and database transactions are clearly distinguished.
4. [ ] `EntityManager`/`Session` and managed entities are never shared across threads.
5. [ ] Transient/managed/detached/removed entity lifecycles are understood.
6. [ ] Entities are not stored in singleton fields or global caches.
7. [ ] `EntityManagerFactory`/transaction managers are explicitly configured.
8. [ ] Multiple datasources use matching transaction managers/persistence units.

### Transaction boundaries

9. [ ] Command transactions sit at application services/use cases.
10. [ ] Read methods carry `readOnly` hints where appropriate.
11. [ ] Transactions are short and never wrap long remote calls.
12. [ ] `REQUIRED`/`REQUIRES_NEW`/`NESTED` propagation is used deliberately.
13. [ ] Checked/unchecked exception rollback rules are well understood.
14. [ ] Exceptions are not caught/swallowed to corrupt commit semantics.
15. [ ] Flush is not confused with commit.
16. [ ] Locks/isolation/timeouts are chosen per DB behavior.
17. [ ] Optimistic/pessimistic locking is tested if business logic relies on it.
18. [ ] Scheduled/batch jobs use chunk boundaries and checkpoints.

### HTTP, lazy loading, and async

19. [ ] Controllers return DTOs instead of entities.
20. [ ] DTOs are mapped inside service transactions when lazy associations are needed.
21. [ ] Fetch plans are explicit via projections/entity graphs/fetch joins.
22. [ ] Pagination does not rely on unsafe collection fetch joins.
23. [ ] OSIV is disabled or backed by an explicit, documented decision.
24. [ ] Async workers receive IDs/DTOs and open their own transactions.
25. [ ] After-commit side effects run in the right phase.
26. [ ] Outbox is used when event delivery requires durability.
27. [ ] Tenant context is set before opening persistence contexts and cleared cleanly.

### Testing and operations

28. [ ] Pure domain logic has unit tests without Spring.
29. [ ] Repository mappings/queries have `@DataJpaTest` or equivalent integration tests.
30. [ ] Service transactions are tested through Spring-managed proxies.
31. [ ] Rollbacks and real commits are tested when required by contracts.
32. [ ] After-commit tests are not masked by outer test transactions.
33. [ ] Async fixtures are committed before workers run.
34. [ ] Test profiles match production OSIV/schema behavior.
35. [ ] Critical dialects/locking/native SQL are tested against the target DBMS.
36. [ ] Transaction durations, pool waits, lock waits, and SQL errors are monitored.
37. [ ] Migration tools manage schemas; Hibernate `validate` runs within its supported scope.
38. [ ] Runbooks identify which transactions/workers/caches to inspect during incidents.

## 55. Summary

- Spring `ApplicationContext` manages beans; JPA `PersistenceContext` manages entity state; database transactions manage commit/rollback. These three concepts must stay distinct.
- Application services are the right place to define transaction boundaries for multi-operation use cases.
- Spring Data repositories execute queries and persistence; default repository transactions do not replace use-case boundaries.
- Inject shared `EntityManager` through Spring/JPA; do not create Sessions manually in ordinary services.
- Managed entities are tracked by Hibernate via dirty checking; flush does not mean commit.
- Disabling OSIV and mapping DTOs inside services keeps lazy loading and fetch boundaries clear.
- `@Transactional` relies on Spring proxies; self-invocation and `new`-instantiated objects can bypass transaction advice.
- Propagation, rollback rules, `readOnly`, isolation, and timeouts must align with business and DBMS semantics.
- Never hold DB transactions open while waiting on remote services; use outbox/sagas for cross-system workflows.
- Async/scheduled workers need their own persistence contexts and transactions; pass IDs/DTOs instead of managed entities.
- Transaction tests must invoke Spring-managed beans through proxies; `@DataJpaTest` default rollbacks do not prove real commits.
- Query fetch plans, OSIV, thread boundaries, multiple datasources, and tenant contexts must all be verified at the appropriate integration boundaries.

**Final takeaway:** when every layer owns a single clear responsibility, you always know where Spring beans live, which context Hibernate manages entities in, and which transaction is responsible for committing data. That clarity makes lazy loading, rollbacks, async processing, and integration testing predictable.

---

## References

1. [Spring Framework — Transaction Management](https://docs.spring.io/spring-framework/reference/data-access/transaction.html): declarative transactions, propagation, rollback rules, and transaction synchronization.
2. [Spring Boot — Data Access](https://docs.spring.io/spring-boot/reference/data/sql.html): datasources, JPA, Hibernate, and transaction auto-configuration.
3. [Spring Data JPA Reference](https://docs.spring.io/spring-data/jpa/reference/): repository abstractions, query methods, transactions, projections, and entity graphs.
4. [Hibernate ORM User Guide](https://docs.hibernate.org/orm/6.6/userguide/html_single/Hibernate_User_Guide.html): persistence contexts, entity states, flushing, fetching, locking, and transactions.
5. [Jakarta Persistence Specification](https://jakarta.ee/specifications/persistence/): `EntityManager`, lifecycles, relationships, and transaction semantics.
6. [Spring Boot Testing Reference](https://docs.spring.io/spring-boot/reference/testing/index.html): test slices, `@DataJpaTest`, `@SpringBootTest`, and test transaction behavior.
7. [Spring Framework — Transaction-bound Events](https://docs.spring.io/spring-framework/reference/data-access/transaction/event.html): `@TransactionalEventListener` and transaction phases.
8. [Spring Framework — Task Execution and Scheduling](https://docs.spring.io/spring-framework/reference/integration/scheduling.html): `@Async`, task executors, and scheduled methods.
9. [Testcontainers for Java](https://java.testcontainers.org/): database containers for integration tests.
10. [Flyway Documentation](https://documentation.red-gate.com/flyway): versioned schema migrations and validation.

Examples in this lesson are architectural templates. Adjust transaction managers, proxy modes, datasources, migration configurations, DB dialects, and imports to your actual stack. Behaviors depending on commits, threads, or the DBMS must be confirmed via integration tests on the corresponding configuration.
