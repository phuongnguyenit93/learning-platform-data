# Putting Data Access Behind a Contract and Preventing ORM Entity Leakage

This lesson belongs to the **Existing System Refactoring** chapter of the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, in the **learning software organization with layered architecture** curriculum. In a long-lived Java application, controllers or application services may call Spring Data JPA directly, return `Page<Entity>` from APIs, or let ORM entities flow across multiple layers. While convenient at first, this gradually couples business logic to schemas, persistence contexts, lazy loading, and the storage framework.

The goal of this lesson is to refactor step by step: place data operations behind a contract needed by the application layer, place the JPA implementation in a data access adapter, and convert ORM entities into domain models or application DTOs before crossing boundaries. This separation makes changing storage technology or APIs easier to control, though it must follow a staged roadmap so existing behavior is not broken.

After this lesson, you will be able to identify where ORM entities are leaking, design right-sized data access contracts, migrate a use case behind an adapter while preserving transactions and outcomes, and test the refactoring slice by slice.

## 1. Identifying the problem in an existing system

A Spring Boot application might start with a controller calling a Spring Data repository directly:

```java
@RestController
@RequestMapping("/orders")
public class OrderController {
    private final SpringDataOrderRepository orders;

    public OrderController(SpringDataOrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping
    public Page<OrderEntity> list(Pageable pageable) {
        return orders.findAll(pageable);
    }
}
```

This code is short and may work well in a small application. However, it exposes several persistence decisions through the HTTP API:

- The controller knows `SpringDataOrderRepository`, `Pageable`, and `Page`.
- The response serializes `OrderEntity` directly, so changing JPA fields or relationships can unexpectedly alter the JSON.
- Entities may contain lazy relationships, proxies, or reference cycles; serializers can trigger extra queries, throw lazy-loading errors, or produce overly deep JSON.
- Clients receive structures closely tied to tables/entities and gradually depend on storage representation.
- If a CLI, message consumer, or another API needs the same logic, they may duplicate queries and custom mapping.

Another sign is an application service accepting `EntityManager`, `JpaRepository`, `HttpServletRequest`, or returning `OrderEntity`. In that case, the application layer knows technical or protocol details it does not necessarily need to know.

Not every application needs to separate JPA entities from domain models. Using the same class as both entity and domain object can be a reasonable choice when the system is small, the model is simple, and the team accepts the dependency. This lesson focuses on cases where boundaries have become a real problem: multiple layers depend on persistence, APIs are bound to entities, or data changes cause wide ripple effects.

## 2. What is a data access contract?

A **data access contract** is an interface or abstraction describing the operations the application needs from storage. It lives on the consumer side—usually in application/core or an API package with clear ownership. Data access adapters implement that contract using JPA, JDBC, MyBatis, or another data source.

For example, an order cancellation use case needs to find an order by ID and save changes. The contract can be:

```java
// package com.example.orders.application.port
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

The contract uses `Order` and `OrderId` from the business model. It does not return `OrderEntity`, `JpaRepository`, `EntityManager`, `Pageable`, or `ResultSet`. Application knows it needs an order and wants to save it after applying rules; the adapter handles converting to and from the storage representation.

### Contracts should express needs, not copy framework APIs

An interface like this usually only renames an abstraction without creating a useful boundary:

```java
public interface OrderRepository {
    JpaRepository<OrderEntity, UUID> getJpaRepository();
}
```

Or:

```java
public interface OrderRepository {
    Page<OrderEntity> findAll(Pageable pageable);
    void saveAll(Iterable<OrderEntity> entities);
    void flush();
    // Plus all generic Spring Data CRUD methods...
}
```

If Application must know entities, `Pageable`, and JPA-specific operations, dependencies still leak across the contract. Define methods around actual use cases or query needs, such as `findOpenOrders(customerId, pageRequest)` or `save(order)`.

A contract does not need to have only two methods. For reporting queries, a dedicated query port can return projections/read models. For bulk updates, a specialized method like `reserveStockIfAvailable(...)` may make more sense than loading thousands of entities and modifying each one. What matters is that contract inputs, outputs, and semantics do not depend on the ORM.

## 3. Placing the JPA implementation inside an adapter

One way to organize packages is:

```text
com.example.orders
├── presentation
│   └── OrderController.java
├── application
│   ├── CancelOrderService.java
│   └── port
│       └── OrderRepository.java
├── domain
│   ├── Order.java
│   └── OrderId.java
└── dataaccess
    └── jpa
        ├── SpringDataOrderRepository.java
        ├── JpaOrderRepositoryAdapter.java
        ├── OrderEntity.java
        └── OrderMapper.java
```

Here, `application` owns the `OrderRepository` interface; `dataaccess` owns the JPA entity, Spring Data interface, mapper, and adapter. Source code dependency arrows point from the adapter toward the contract it implements. At runtime, Application still calls the interface and Spring provides the concrete adapter.

### JPA entities belong solely in the persistence adapter

Example persistence entity:

```java
@Entity
@Table(name = "orders")
class OrderEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    protected OrderEntity() {}

    UUID id() { return id; }
    UUID customerId() { return customerId; }
    OrderStatus status() { return status; }

    void updateFrom(Order order) {
        this.customerId = order.customerId().value();
        this.status = order.status();
    }

    static OrderEntity from(Order order) {
        var entity = new OrderEntity();
        entity.id = order.id().value();
        entity.updateFrom(order);
        return entity;
    }
}
```

This is a condensed example; actual constructors, accessors, and mappings depend on entity design. The class is package-private to reduce the chance of code outside the adapter using it directly. The entity keeps JPA annotations and schema details in the persistence layer.

The Spring Data repository is purely an internal detail inside the adapter:

```java
interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, UUID> {
}
```

The adapter implements the application contract:

```java
@Repository
class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository jpa;
    private final OrderMapper mapper;

    JpaOrderRepositoryAdapter(SpringDataOrderRepository jpa,
                              OrderMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        var entity = jpa.findById(order.id().value())
                .orElseGet(() -> OrderEntity.from(order));
        entity.updateFrom(order);
        jpa.save(entity);
    }
}
```

This example illustrates simple mapping for a single entity. For aggregates with multiple collections/relationships, the mapper must handle IDs, associations, cascades, orphan removal, and version fields explicitly; avoid replacing an entire object graph with a new entity if that could delete or overwrite data unintentionally. Within a transaction, an entity loaded by the persistence context may already be managed; updating that entity is picked up by ORM dirty checking on flush. The specific `save` strategy must match entity lifecycle and how Spring Data detects new vs. existing entities.

### Mappers as the conversion boundary

`OrderMapper` converts between `OrderEntity` and `Order`:

```java
@Component
class OrderMapper {
    Order toDomain(OrderEntity entity) {
        return Order.rehydrate(
                new OrderId(entity.id()),
                new CustomerId(entity.customerId()),
                entity.status());
    }
}
```

Here `rehydrate` reconstructs domain state from persisted data; the domain model can provide a dedicated factory to protect invariants. A mapping library is not mandatory. With a few fields, explicit mapping is often easier to read and review; for large mappings, code-generation tools can reduce boilerplate, though conversion rules still need verification.

## 4. Routing a use case through the contract while preserving behavior

The application service knows only `OrderRepository`:

```java
@Service
public class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public CancelOrderResult execute(CancelOrderCommand command) {
        var order = orders.findById(command.orderId());
        if (order.isEmpty()) {
            return new CancelOrderResult.NotFound();
        }

        var decision = order.get().cancel(command.reason());
        if (decision instanceof Order.CancelDecision.Rejected rejected) {
            return new CancelOrderResult.Rejected(rejected.reason());
        }

        orders.save(order.get());
        return new CancelOrderResult.Cancelled(order.get().id());
    }
}
```

Application does not need to know `OrderEntity` or how JPA persists changes. Transaction boundaries remain around the use case requiring consistency; the adapter participates in the Spring-managed transaction if it uses the appropriate transaction manager and resource. Putting a repository behind an interface does not mean every operation opens its own transaction.

When refactoring, preserve critical behaviors:

- Found/not-found conditions and handling of deleted records.
- State update rules, optimistic locking/versions, and unique constraints.
- Transaction boundaries, rollback behavior, and post-commit side effects.
- Pagination, sorting, filtering, and result ordering.
- Loaded relationships, cascade/orphan removal, and default fields.
- Error codes, responses, and contracts currently used by clients.

A change that merely relocates code yet accidentally alters any of the behaviors above is still an unsafe refactoring.

## 5. Preventing ORM entities from leaking through APIs and the application layer

### Do not return entities directly from controllers

Controllers should accept request DTOs and return response DTOs:

```java
public record OrderResponse(
        UUID id,
        String status,
        BigDecimal total) {}

@RestController
@RequestMapping("/orders")
public class OrderController {
    private final GetOrderUseCase getOrder;

    @GetMapping("/{id}")
    public OrderResponse get(@PathVariable UUID id) {
        var result = getOrder.execute(new GetOrderQuery(id));
        return new OrderResponse(
                result.id(), result.status().name(), result.total());
    }
}
```

In this example, `OrderResponse` is the HTTP contract. Application returns `OrderView` or a use case result model; the controller maps it to the response DTO. The API can rename fields, change date formats, nest structures, or version contracts without forcing entity/database changes.

### Do not put entities in application results

Signatures like these leak persistence:

```java
Page<OrderEntity> findOrders(Pageable pageable);
Optional<OrderEntity> getOrder(UUID id);
List<OrderEntity> listByCustomer(UUID customerId);
```

Instead, use types owned by the application:

```java
public record OrderSearch(
        CustomerId customerId,
        OrderStatus status,
        int page,
        int size) {}

public record OrderSummary(
        OrderId id,
        OrderStatus status,
        BigDecimal total) {}

public record OrderPage(
        List<OrderSummary> items,
        int page,
        int pageSize,
        long totalItems) {}

public interface OrderQueries {
    OrderPage search(OrderSearch search);
}
```

The persistence adapter converts `Page<OrderEntity>` or SQL projections into `OrderPage`. Application does not need to depend on `Page`, `Pageable`, or JPA entities. Custom pagination types can be simpler; if an application already accepts Spring Data at the application layer, keeping `Pageable` is a deliberate trade-off rather than an automatic error.

### Avoid lazy loading during serialization

JPA entities can contain `LAZY` relationships. If a controller returns an entity, the JSON serializer may access relationships after the transaction or persistence context closes, causing `LazyInitializationException`—or if the session remains open, the serializer may trigger N+1 queries. The fix is to identify the data needed for the response, load the exact projection/fetch plan in the query adapter, map to a DTO/read model within the appropriate scope, and close the persistence boundary before serialization.

Do not switch every relationship to `EAGER` to avoid lazy-loading errors. Eager loading can pull unnecessary data and make queries heavy. Likewise, do not rely on Open Session in View to let controllers/templates trigger arbitrary queries if the goal is explicit control over data access.

## 6. Separating read and write paths when needed

Not every query needs to load a domain aggregate. A list screen may need only ID, status, customer name, and total amount. Using a repository to load full aggregates for every screen can cause redundant queries and unnecessary mapping.

You can define a separate query port:

```java
public interface OrderQueries {
    OrderPage search(OrderSearch search);
}
```

The JPA adapter can use projections or constructor expressions to select only needed columns and return `OrderPage`. The write path continues to use `OrderRepository` to load aggregates, invoke domain behavior, and save changes. This contract-level read/write split does not require full CQRS or two databases; it simply reflects two distinct data access needs.

If reporting queries are very complex, a DAO/query adapter returning projections may suit better than an aggregate repository. What matters is not passing `OrderEntity` through the application layer simply because the ORM generated that class.

## 7. Refactoring incrementally without disrupting the system

Do not migrate every repository and controller at once if the system has many active flows. Refactor one use case or vertical slice at a time.

### Step 1: Map where entities are currently used

Find controllers, application services, event handlers, jobs, and public APIs that accept/return JPA entities or call Spring Data directly. Record queries, transactions, lazy associations, cascades, and JSON fields clients rely on. The goal is to understand the actual contract before changing anything.

### Step 2: Pick a small use case and define the contract

Choose a well-scoped flow, such as viewing order details or cancelling an order. Define an interface matching the use case's needs with application/domain data types. Preserve semantics and avoid bringing the entire Spring Data API into the new interface.

### Step 3: Wrap the existing implementation with an adapter

Create a JPA adapter that delegates to the existing Spring Data repository. Initially, the adapter can perform minimal conversion to preserve behavior. You do not need to change schemas or databases in the same step.

### Step 4: Route one caller through the contract

Update one application service's constructor dependency to the new interface. Keep transactions and execution order intact. If a controller currently calls JPA directly, route it through a use case/query service before removing the old path.

### Step 5: Remove entities from signatures and responses

Introduce domain models, commands/results, or response DTOs at appropriate boundaries. Map data in adapters or application according to type ownership. Verify existing JSON outputs so API compatibility is not accidentally broken.

### Step 6: Migrate remaining flows and remove legacy access paths

Migrate controllers, jobs, and message handlers one by one. Once no direct callers remain, delete legacy dependencies or restrict package visibility. Avoid keeping two write paths with different semantics in parallel for too long.

### Step 7: Add architectural guardrails

Once boundaries stabilize, add architecture tests ensuring application does not reference `..dataaccess.jpa.entity..`, presentation does not call `..dataaccess.jpa..`, and public contracts do not expose web/persistence types. Rules should reflect the project's actual design choices.

```mermaid
flowchart TD
    Legacy["Controller / Service calling Spring Data directly"]
    Contract["Define application contract"]
    Adapter["JPA adapter wrapping current implementation"]
    Caller["Migrate one use case/caller"]
    DTO["Map entity to domain/result/DTO"]
    Verify["Verify behavior and transactions"]
    Guard["Architecture test prevents leakage"]
    Remove["Remove legacy access path"]
    Legacy --> Contract --> Adapter --> Caller --> DTO --> Verify --> Guard --> Remove
```

## 8. Testing during migration

Each kind of test protects a different commitment:

| Test type | What to verify | Example |
|---|---|---|
| Application unit test | Use case orchestrates properly through the contract | Fake `OrderRepository`; check not found, rejected, and saved |
| Adapter integration test | JPA mapping and queries preserve semantics | Save/read entities, enums, associations, pagination, and projections against a test database |
| Transaction test | Atomic changes commit/rollback together | Trigger failure after one write and verify no partial state remains |
| API contract test | Responses do not change unexpectedly | Compare JSON fields, status, sorting, and pagination before/after refactoring |
| Architecture test | Dependencies do not point back into adapters | Application does not reference entities/JPA; presentation does not call JDBC/JPA adapters |
| Regression test | Existing flows keep behavior | Cancellation, status updates, access permissions, and error handling behave as before |

Mock repositories do not prove JPA mappings are correct. Integration tests against an appropriate database are required to verify queries, constraints, lazy/eager behavior, cascades, and locking. H2 does not always replicate PostgreSQL/MySQL behavior; for dialect- or concurrency-dependent features, Testcontainers with the same database engine as production can be used.

During migration, you can run tests for the new adapter alongside existing tests, or use characterization tests to capture legacy behavior. Do not perform dual production writes solely to compare outputs, as duplicate side effects may occur. When comparison is needed, use fixtures/test databases or controlled shadow reads.

## 9. Common refactoring mistakes

1. **Merely renaming `JpaRepository` to `OrderRepository`.** If the interface still returns entities and Spring Data types, no real boundary has been established.
2. **Extracting the interface but placing it in data access.** Application still depends on the implementation package. If dependencies are meant to point inward, the contract belongs in application/core or an independent API module.
3. **Mapping entities to domain too late.** If the controller receives entities and maps to responses only at the edge, application and other callers still depend on persistence. Move mapping to the adapter/query boundary.
4. **Creating a brand-new entity and overwriting the whole graph.** This can lose relationships, versions, or fields absent from the request. Update managed entities following aggregate and explicit semantics.
5. **Breaking transaction boundaries.** Moving repository methods can unintentionally alter propagation or cause individual steps to commit separately. Keep transactions around use cases needing consistency.
6. **Using DTOs as full clones of entities.** DTOs should reflect caller/API needs; there is no need to copy every column and relationship.
7. **Enabling eager loading to fix serialization errors.** This can inflate data volume and query count. Choose fetch plans/projections per use case.
8. **Refactoring the entire system in one go.** Large scopes make regressions hard to isolate. Migrate by use case and verify each step.
9. **Creating abstractions with zero benefit.** An adapter class that merely forwards a single method without protecting a contract, mapping, or dependency only adds code. Split only when the boundary solves a real problem.

## 10. Criteria for deciding the level of separation

Choose the level of abstraction based on system cost and needs:

| Context | Potentially suitable option | What to accept/verify |
|---|---|---|
| Small app, simple entities, internal API | Using JPA entities directly in some layers may be acceptable | Accept coupling; avoid letting entities become a stable external public API |
| Multiple use cases sharing logic, multiple adapters needed | Application-owned port/repository and JPA adapter | Requires mapping, adapter tests, and clear composition root |
| Queries/reports needing projections and complex joins | Separate query port/DAO returning read models | Keep queries optimal; avoid loading unnecessary aggregates |
| Entities/ORM already leaked into public API | DTO/versioned responses and mapping at the boundary | Must manage compatibility and client migration |
| Refactoring legacy system with many callers | Migrate one use case at a time; keep temporary old adapter | Requires characterization/regression tests and a plan to remove old paths |

Do not separate every entity, repository, and DTO solely because a pattern recommends it. Separate when the boundary helps control dependencies, protect API contracts, clarify transactions/fetching, or allow persistence changes without rippling through the whole system.

## 11. Checklist for a refactoring slice

Before completing a slice, verify:

- Application depends only on the contracts it needs; interfaces do not return entities or ORM types.
- JPA entities and Spring Data repositories reside in persistence adapters.
- Controllers accept/return DTOs per the API contract; entities are not serialized directly.
- Entity/domain/result mapping has clear ownership and handles relationships/versions correctly.
- Transaction boundaries, rollbacks, locking, and side effects remain correct.
- Queries fetch the exact data needed without unexpected lazy-loading errors or N+1 queries.
- Appropriate unit, integration, API contract, and architecture tests all pass.
- Legacy callers have been migrated or have a clear removal plan.

Putting data access behind a contract is a refactoring of dependencies and type ownership. ORM entities can still exist and an ORM can remain the right technology; what needs control is where entities are known and how data crosses boundaries. Migrating one use case at a time, preserving behavior, and adding architectural tests helps an existing system evolve gradually toward a more maintainable structure without rewriting the entire application.
