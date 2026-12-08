# Repository and Data Access Layer

In an MVC application, the Controller receives requests and invokes a use case; the use case coordinates business rules; data needs to be read and written through a persistence mechanism. If business logic depends directly on SQL, `EntityManager`, or an ORM API, database changes can ripple across many layers and make testing harder.

A Repository provides a contract for business logic to work with persistent objects without needing to know query details or database technology. The data access layer implements that contract using JDBC, JPA, Spring Data, or another data source.

This lesson explains the role of Repository in MVC, distinguishes Repository from DAO, identifies aggregate boundaries, structures data access adapters, and addresses practical concerns such as transactions, pagination, performance, concurrency, and testing.

The Java snippets in this lesson are Spring/JPA examples. Some imports, domain types, and configuration details unrelated to the boundary being explained are omitted; supplement them according to your project's actual model when applying them.

## 1. Objectives

After this lesson, you will be able to:

- Explain what problem a Repository solves in an MVC application.
- Distinguish between Repository, DAO, ORM Entity, and Domain Entity.
- Identify the aggregate root managed by a Repository.
- Design a Repository interface and data access implementation.
- Connect a Repository with Spring Data JPA without leaking persistence APIs into the Controller.
- Place transaction boundaries at the use case level.
- Handle read queries, pagination, N+1, and concurrent updates.
- Test business logic, Repository adapters, and integration flows.

## 2. Repository in the MVC Architecture

A web request typically flows through the following components:

1. The Router selects a Controller.
2. The Controller binds data and validates the input contract.
3. The Controller invokes a use case or application service.
4. The Application coordinates the Domain Model and required dependencies.
5. The Repository reads or writes persistent data.
6. The result is returned to the Controller to produce a View or response.

~~~mermaid
flowchart LR
    Browser["Browser / API client"]
    Controller["Controller"]
    App["Application Service"]
    Domain["Domain Model"]
    Repo["Repository"]
    Adapter["Data Access Adapter"]
    DB[("Database")]

    Browser --> Controller
    Controller --> App
    App --> Domain
    App --> Repo
    Repo -. "interface / port" .-> Adapter
    Adapter --> DB
~~~

The Repository sits between business logic and storage. It provides access to objects in the language of the domain or the needs of the application. Business logic can ask to find an order by code, save an order, or retrieve orders matching a condition. It does not need to know which tables store the data, how SQL queries are written, or how the ORM generates statements.

The Repository does not replace the Domain Model. The Domain Model still holds state and business rules. The Repository only handles retrieving and persisting objects according to the defined contract.

## 3. What Is a Repository?

A Repository is an abstraction that models a collection of business objects that can be queried and persisted with changes. Rather than having the application work directly with tables or SQL statements, the Repository exposes methods that are meaningful to the business.

For example:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
~~~

The application can use this contract:

~~~java
public class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public void cancel(OrderId id) {
        Order order = orders.findById(id)
            .orElseThrow(OrderNotFoundException::new);

        order.cancel();
        orders.save(order);
    }
}
~~~

The use case knows it needs an order and needs to save changes. It does not know whether `Order` is loaded via JPQL, SQL, cache, or another storage service.

A well-designed Repository typically has these characteristics:

- Method names reflect meaningful retrieval needs.
- Returns objects or results matching the business logic's contract.
- Hides table details, SQL queries, and ORM internals.
- Manages data according to the domain's consistency boundaries.
- Contains no UI control logic or HTTP handling.
- Does not turn into a home for all business rules.

It is not necessary to create a Repository for every class or every table. Create one when a meaningful data access boundary is needed to decouple dependencies.

## 4. Distinguishing Repository, DAO, and ORM Entity

These terms are related but not completely synonymous.

| Component | Primary Responsibility | Example |
|---|---|---|
| Repository | Provide collection-like retrieval and persistence of objects in domain language | `OrderRepository.findById` |
| DAO (Data Access Object) | Encapsulate technical-level data read/write operations | `OrderDao.findRowById` |
| ORM Entity | Represent data mapped by an ORM to a table or storage structure | `OrderEntity` |
| Domain Entity | Represent an object with identity and business behavior | `Order` |
| Spring Data Repository | Interface implemented by Spring Data to provide persistence operations | `JpaRepository<OrderEntity, UUID>` |

A DAO often focuses on data operations close to tables or queries. A Repository in Domain-Driven Design typically centers on an aggregate root and ubiquitous domain language. Within a project, a class may share characteristics of both; the label matters less than actual responsibilities and boundaries.

A Spring Data Repository is a persistence framework abstraction. It can be used directly in simple CRUD applications. For applications with a Domain Model and clear business boundaries, it is usually better to place a Repository port on the inside and write an adapter translating between the domain and Spring Data.

### 4.1. Why Shouldn't the Controller Call a DAO Directly?

An inappropriate example:

~~~java
@PostMapping("/orders/{id}/cancel")
public String cancel(@PathVariable UUID id) {
    OrderEntity entity = entityManager.find(OrderEntity.class, id);
    entity.setStatus("CANCELLED");
    entityManager.merge(entity);

    return "redirect:/orders";
}
~~~

The Controller is directly accessing persistence and mutating state itself. Order cancellation rules can be bypassed; APIs or background jobs might duplicate similar logic; testing the Controller also requires understanding storage structures.

A better organization:

- The Controller translates the request into a business command.
- The Application service invokes `OrderRepository`.
- The Domain Model checks whether the cancellation is valid.
- The Repository adapter performs reads and writes.

### 4.2. Do Not Equate Domain Entity with ORM Entity

One class can act as both a Domain Entity and a JPA Entity in simple applications. This is a pragmatic choice if the model has few rules and ORM dependencies do not cause friction.

When the domain is complex, has multiple storage mechanisms, or requires strict dependency control, separating the two can be beneficial:

- The Domain Entity holds state and business behavior.
- The ORM Entity holds annotations, relationships, and persistence-oriented structure.
- A Mapper converts between the two models.

Do not split them mechanically if mapping overhead outweighs the benefits. Base the decision on the complexity and reasons for change of each model.

## 5. Repository and Aggregate Root

In Domain-Driven Design, an aggregate is a cluster of business objects managed as a single consistency unit. The aggregate root is the external entry point for accessing and modifying that cluster.

For example, an order may contain order lines:

~~~text
Order (Aggregate Root)
├── OrderLine
├── OrderLine
└── OrderLine
~~~

If `OrderLine` only makes sense inside an `Order`, external code should modify order lines through `Order`'s behavior:

~~~java
order.addLine(productCode, quantity, unitPrice);
order.removeLine(lineId);
order.confirm();
~~~

Do not create a separate `OrderLineRepository` just because an `order_line` table exists. Repositories are usually scoped to the aggregate root:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

This allows the Domain Model to protect invariants between the order and its lines. If each line were updated independently through another repository, total amount rules, statuses, and order validity could be broken.

### 5.1. Choosing Reasonable Aggregate Boundaries

Do not bundle every related object into one giant aggregate. Overly large aggregates increase lock contention, make updates expensive, and hurt scalability.

Some principles:

- Group objects that must maintain invariants together within one business transaction.
- Use identifiers to reference other aggregates instead of embedding the entire object graph.
- Load only the data needed for the behavior being performed.
- Accept that some cross-aggregate rules may require eventual consistency or multi-step workflows.
- Avoid using a Repository to return a massive object graph for every screen.

For instance, `Order` can reference `CustomerId` rather than holding the full `Customer` inside the aggregate. When the customer's name is needed for a details page, a query can combine data from both sources.

### 5.2. A Repository Is Not One Method per Table

A Repository should serve the needs of the aggregate or application, not mirror the schema verbatim. If there are audit tables, join tables, or auxiliary tables, they can be handled inside the adapter or via dedicated queries.

This allows the schema to evolve without forcing every business class to change alongside it.

## 6. Where Should the Repository Interface Live?

There are two common placements, depending on architecture and contract ownership.

### 6.1. Interface Belonging to the Domain

In DDD, the Repository is often defined near the aggregate it manages:

~~~text
domain/
└── order/
    ├── Order.java
    ├── OrderLine.java
    └── OrderRepository.java
~~~

The domain defines how the aggregate must be retrieved and saved. Infrastructure implements that interface.

This approach fits when the Repository is part of the domain model and returns aggregate roots.

### 6.2. Interface Belonging to the Application

In ports and adapters architecture, the application layer can define an output port describing what the use case needs:

~~~text
application/
└── port/
    └── LoadOrderPort.java
~~~

The port can be designed around a specific use case, such as loading an order for cancellation or finding a list of orders matching criteria. Infrastructure provides the adapter implementing the port.

This approach fits when the contract reflects application needs more than a domain Repository concept.

### 6.3. Choose One Consistent Placement

There is no rule that every Repository interface must always live in the domain or always live in the application layer. Identify who owns the contract:

- If it expresses how an aggregate is persisted and retrieved, the domain can own it.
- If it expresses a specific need of a use case, the application layer can own it.
- The database access implementation lives in infrastructure.

What matters is that the application and domain layers do not depend backwards on JPA or JDBC implementations.

## 7. Implementing Repositories with Spring Data JPA

Spring Data JPA reduces data access boilerplate by providing repository interfaces and generating implementations from declarations.

Example persistence interface:

~~~java
public interface SpringDataOrderJpaRepository
        extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByOrderNumber(String orderNumber);
}
~~~

Spring Data provides basic operations such as `findById`, `save`, `delete`, and supports derived query methods by name.

In an adapter-based architecture, this interface only works with the ORM Entity. It does not need to be injected directly into Controllers or Domain Models.

### 7.1. Adapter Implementing the Domain Repository

Suppose the Domain defines the contract:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The adapter converts between the Domain Model and the JPA Entity:

~~~java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository dataRepository;
    private final OrderPersistenceMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository dataRepository,
            OrderPersistenceMapper mapper) {
        this.dataRepository = dataRepository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return dataRepository.findById(id.value())
            .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        OrderEntity entity = mapper.toEntity(order);
        dataRepository.save(entity);
    }
}
~~~

The adapter is the right place to:

- Call Spring Data, JPA, or JDBC.
- Convert between ORM Entities and Domain Entities.
- Choose fetch strategies for queries.
- Translate persistence exceptions into application/domain contract errors when needed.
- Hide database and framework details.

If the Domain Entity and JPA Entity are the same class, a mapper may not be necessary. When the two models differ, clearly define how identifiers, state, version, and relationships are mapped.

Spring Data's `save` method usually participates in the current persistence context and transaction; SQL statements may only be flushed to the database later, such as at transaction commit. Therefore, do not assume every database constraint has already been checked immediately at the line calling `save`. Only use `flush` when the flow genuinely needs early write-error detection or persistence context synchronization.

### 7.2. Mapper Between Domain and Persistence

Illustrative example:

~~~java
@Component
public class OrderPersistenceMapper {

    public OrderEntity toEntity(Order order) {
        OrderEntity entity = new OrderEntity();
        entity.setId(order.id().value());
        entity.setCustomerId(order.customerId().value());
        entity.setStatus(order.status().name());

        entity.setLines(
            new ArrayList<>(order.lines().stream()
                .map(this::toLineEntity)
                .toList())
        );

        return entity;
    }

    public Order toDomain(OrderEntity entity) {
        List<OrderLine> lines = entity.getLines().stream()
            .map(this::toDomainLine)
            .toList();

        return Order.reconstitute(
            new OrderId(entity.getId()),
            new CustomerId(entity.getCustomerId()),
            lines,
            OrderStatus.valueOf(entity.getStatus())
        );
    }

    private OrderLineEntity toLineEntity(OrderLine line) {
        OrderLineEntity entity = new OrderLineEntity();
        entity.setProductCode(line.productCode().value());
        entity.setQuantity(line.quantity());
        entity.setUnitPrice(line.unitPrice().amount());
        entity.setCurrency(line.unitPrice().currency().getCurrencyCode());
        return entity;
    }

    private OrderLine toDomainLine(OrderLineEntity entity) {
        return OrderLine.reconstitute(
            new ProductCode(entity.getProductCode()),
            entity.getQuantity(),
            new Money(
                entity.getUnitPrice(),
                Currency.getInstance(entity.getCurrency())
            )
        );
    }
}
~~~

The `reconstitute` methods and helper types are illustrative examples. In a real system, reconstituting an aggregate must guarantee invariants; avoid exposing public setters that could put an object into an arbitrary state.

A mapper must also handle `version`, bidirectional relationships, and null cases according to the contract. When mapping bidirectional JPA collections, the adapter must synchronize the owning side of the relationship (e.g., assigning the `Order` reference on each `OrderLineEntity`), not just assign the list on one side. If the aggregate uses optimistic locking, `version` must pass through the mapper and the adapter must preserve the updated version after saving. Never silently drop fields that carry business meaning.

## 8. Spring Data JPA and Query Methods

Spring Data JPA allows declaring queries via method names:

~~~java
public interface SpringDataOrderJpaRepository
        extends JpaRepository<OrderEntity, UUID> {

    List<OrderEntity> findByCustomerId(UUID customerId);

    Optional<OrderEntity> findByOrderNumber(String orderNumber);

    Page<OrderEntity> findByStatus(
        OrderStatusEntity status,
        Pageable pageable
    );
}
~~~

This works well for simple queries where method names remain readable. When queries grow complex, you can use:

- `@Query` with JPQL.
- Native SQL when database-specific features are needed.
- Criteria API or `Specification`.
- Projections to select only required columns.
- Dedicated queries in a read model.

Do not let Controllers depend on Spring Data's `Pageable`, `Page`, `Sort`, or `Specification` if the goal is to keep application boundaries framework-independent. Convert them into internal pagination types and have the adapter map to Spring Data APIs.

## 9. Read Queries and the Write Model

Not every screen needs to load a complete aggregate. An order list page might only need the order number, creation date, customer name, and total amount.

If every row in the list loads the full aggregate along with all its relationships, queries can become heavy and wasteful.

You can separate the two needs:

- **Write model:** loads aggregates to execute behavior and protect invariants.
- **Read model:** queries projections or DTOs containing only the data needed for display.

Example of a query service:

~~~java
public interface OrderQueries {
    PageResult<OrderSummary> search(OrderSearchCriteria criteria);
}
~~~

`OrderSummary` can hold pre-aggregated data for the list:

~~~java
public record OrderSummary(
    UUID orderId,
    String orderNumber,
    String customerName,
    BigDecimal totalAmount,
    String currency,
    String status
) {}
~~~

Infrastructure can implement this query using a JPQL projection, SQL, or Spring Data projection. The Controller receives results already shaped for the View without iterating through entities to aggregate data itself.

This is a form of read/write separation at the application level. Implementing full CQRS with separate databases is not required; separate queries from aggregates only when it makes queries clearer and more efficient.

### 9.1. Do Not Put Presentation Logic in the Repository

A Repository should not return HTML or UI-formatted strings. It can return typed data such as `BigDecimal`, `Instant`, or `OrderStatus`; the presentation layer decides how to format dates, currencies, and status labels.

Similarly, never return Spring MVC's `Model` from a Repository.

## 10. Pagination, Sorting, and Filtering

Large datasets should not be loaded entirely into memory. Pagination limits the amount of data returned and controls query costs.

A framework-independent pagination contract might look like:

~~~java
public record PageRequestData(
    int page,
    int size,
    String sortBy,
    SortDirection direction
) {
    public PageRequestData {
        if (page < 0) {
            throw new IllegalArgumentException("Page must not be negative");
        }
        if (size < 1 || size > 100) {
            throw new IllegalArgumentException("Page size is out of range");
        }
    }
}
~~~

And the result:

~~~java
public record PageResult<T>(
    List<T> items,
    int page,
    int size,
    long totalElements
) {}
~~~

The adapter converts `PageRequestData` into Spring Data's `Pageable` and maps `Page` back to `PageResult`.

Validate `sortBy` using an allowlist. Never interpolate client-supplied column names directly into dynamic SQL or JPQL. When using `Sort`, only map supported sort keys such as `createdAt`, `orderNumber`, or `totalAmount`.

For frequently changing data, offset pagination can skip or duplicate records across pages when items are added or deleted. For very large lists or stable traversal, consider keyset pagination based on a cursor and a unique sort key.

## 11. Transactions and Persistence Boundaries

A use case may read from multiple sources and write multiple objects. If every Repository method opens its own separate transaction, the overall operation can split into non-atomic parts.

For example, placing an order might require:

1. Reading the product price.
2. Checking inventory.
3. Creating the order.
4. Saving the order and order lines.
5. Reserving or deducting inventory.

Operations requiring atomicity must reside within an appropriate transaction boundary. Typically, the transaction boundary is placed on the application service or use case because it knows the full set of operations that must complete together.

~~~java
@Service
public class PlaceOrderService {
    private final ProductRepository products;
    private final OrderRepository orders;

    public PlaceOrderService(
            ProductRepository products,
            OrderRepository orders) {
        this.products = products;
        this.orders = orders;
    }

    @Transactional
    public OrderId place(PlaceOrderCommand command) {
        Product product = products.findByCode(command.productCode())
            .orElseThrow(ProductNotFoundException::new);

        Order order = Order.create(
            command.customerId(),
            product,
            command.quantity()
        );

        orders.save(order);
        return order.id();
    }
}
~~~

In Spring applications, `@Transactional` is typically placed on the service or use case to define the transaction boundary. If the application module must stay completely independent of Spring, a transaction decorator or transaction-coordinating adapter can be applied at the composition layer.

Several considerations:

- Do not keep a transaction open across user-wait steps or slow network calls.
- Avoid calling external services inside a long-running database transaction whenever possible.
- Use a rollback policy aligned with exception types.
- Ensure related reads and writes execute within the proper transaction.
- Do not assume two databases, or a database and a message broker, commit atomically without an appropriate distributed mechanism.

### 11.1. Transactions Do Not Automatically Solve All Concurrency Issues

A transaction protects a group of operations according to the database's isolation level, but does not by itself prevent every business conflict. When multiple requests update the same order simultaneously, consider optimistic locking, pessimistic locking, or database constraints.

## 12. Concurrent Updates and Optimistic Locking

Suppose two users open an order at version 4. The first user updates and saves version 5. The second user still submits changes based on version 4. Without conflict detection, the later update can overwrite the earlier one.

JPA supports optimistic locking via `@Version`:

~~~java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Version
    private long version;

    // Other persistence fields.
}
~~~

When updating, JPA uses `version` to detect whether the row has been modified. If the version no longer matches, the operation can fail with an optimistic locking exception.

The application or adapter must translate this conflict into a meaningful outcome, such as `OrderChangedException`. The Controller can return HTTP 409 or display a prompt to reload data.

Pessimistic locking can suit flows that need to lock records during a transaction, though it introduces risks of lock contention and deadlocks. Choose a strategy based on real contention levels and consistency needs.

## 13. Performance and Common Pitfalls

### 13.1. N+1 Queries

N+1 occurs when one query loads a list of entities, and then each entity triggers a separate query to load a lazy relationship.

For example, loading 100 orders and then accessing each customer can generate 100 additional queries. Solutions depend on the situation:

- Use fetch joins or `EntityGraph` for relationships that are genuinely needed.
- Use projections to select only display fields.
- Use batch fetching where appropriate.
- Avoid expanding the fetch graph too widely, which can cause a Cartesian product.
- Check query counts in integration tests or SQL logs.

Do not default every relationship to eager. Overly broad eager loading causes over-fetching and makes queries hard to control.

### 13.2. Select Only Needed Columns

A list page does not need all notes, history, or relationships of an order. Projections or DTO queries reduce data read and conversion overhead.

### 13.3. Indexes and Query Predicates

Fields frequently used in search filters, joins, or sorting may need indexes. Indexes are not free: they increase write overhead and storage size. Base decisions on real queries and execution plans.

### 13.4. Avoid Unsafe Dynamic Queries

Use parameter binding for query values. If dynamic sorting or column selection is required, map from an allowlist of permitted keys. Never concatenate request strings directly into SQL.

### 13.5. Never Load Unbounded Data

Enforce page size limits, collection binding limits, and query limits. For large exports, use streaming or batch processing rather than loading all records into the heap.

## 14. Error Handling in the Data Access Layer

Persistence errors can stem from:

- Unique constraint violations.
- Foreign key violations.
- Timeouts or lost connections.
- Deadlocks.
- Optimistic locking conflicts.
- Data mapping or conversion failures.
- Transaction rollbacks.

Do not let JDBC or JPA exceptions propagate raw to the View. The adapter or application layer can translate known errors into more meaningful exceptions. For example:

| Persistence Error | Application Meaning |
|---|---|
| Unique constraint | Order number or email already exists |
| Foreign key | Referenced data is no longer valid |
| Optimistic locking | Record was modified by another user |
| Timeout | Temporarily unable to complete operation |
| Connection failure | Storage system unavailable |

Not every database error should be turned into a validation error. Technical failures should be logged with a correlation ID and return a safe message; predictable business conflicts should be mapped into handleable outcomes.

In Spring, exception translation converts many persistence errors into the `DataAccessException` hierarchy. Controller advice or exception mappers can convert application errors into appropriate responses. Avoid exposing SQL, table names, stack traces, or connection details to clients.

## 15. Testing Repositories and the Data Access Layer

Each layer requires an appropriate type of test.

### 15.1. Domain Unit Tests

Verify aggregate behavior and invariants without a database:

- An empty order cannot be confirmed if business rules forbid it.
- An order cannot be cancelled from a disallowed status.
- Totals are calculated accurately.
- Order lines cannot mutate aggregate state outside public behavior.

### 15.2. Application Unit Tests

Use fake Repositories to test use cases:

~~~java
class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        data.put(order.id(), order);
    }
}
~~~

Application tests verify that the use case calls the right contracts, handles not-found cases, and saves only when business rules succeed.

Fakes must preserve behavior faithful enough to the contract. They do not replace integration tests because they do not simulate real constraints, transactions, or SQL.

### 15.3. Integration Tests for JPA Adapters

With Spring Boot, `@DataJpaTest` can test repository mappings and queries in a persistence environment. Verify:

- Saving and reloading an aggregate preserves all data accurately.
- Relationships between the aggregate and order lines behave properly.
- Query methods return accurate results.
- Constraints and `version` behave as expected.
- Mappers reconstitute domain state accurately.

For databases with specific behaviors, use Testcontainers or a matching database engine in test environments to reduce differences from production.

### 15.4. Testing Transactions and Concurrency

Some bugs appear only when multiple operations run concurrently. Include integration tests for optimistic locking, rollbacks, and critical constraints. Do not rely solely on mocks to conclude that transactions behave correctly.

### 15.5. Testing Queries and Performance

Monitor query counts, execution times, and query plans for critical flows. Tests can assert that query count does not grow abnormally as list size increases, while avoiding brittle coupling to unstable SQL details where unnecessary.

## 16. Package Organization for Repositories

A feature-based package structure might look like:

~~~text
com/example/shop/
└── order/
    ├── web/
    │   ├── OrderController.java
    │   └── OrderViewMapper.java
    ├── application/
    │   ├── PlaceOrderService.java
    │   ├── PlaceOrderCommand.java
    │   └── OrderQueries.java
    ├── domain/
    │   ├── Order.java
    │   ├── OrderLine.java
    │   ├── OrderStatus.java
    │   └── OrderRepository.java
    └── infrastructure/
        └── persistence/
            ├── JpaOrderRepositoryAdapter.java
            ├── SpringDataOrderJpaRepository.java
            ├── OrderEntity.java
            └── OrderPersistenceMapper.java
~~~

This structure helps readers locate all code related to orders. In small projects, package-by-layer can be used; what matters is maintaining clear boundaries between interfaces and implementations.

If the application layer owns a query port or a use-case-specific repository port, placing that interface in `application/port` also makes sense. Do not force every repository into a single package if their contracts have different owners.

## 17. Common Design Mistakes

### Repository Becomes the Home for All Business Logic

A Repository should retrieve and store objects. Do not place pricing logic, order confirmation rules, or complex authorization checks inside repository methods. Put those rules in the Domain Model or application service.

### One Repository per Table

This usually mirrors the schema rather than the business model. When multiple tables belong to one aggregate, the aggregate root's Repository can manage them as a unit.

### Controller Calls Spring Data Directly

This couples the Controller to persistence and mixes queries with presentation. Have the Controller invoke an application service or query service.

### Leaking Spring Data Types into Application Contracts

Do not let `Page`, `Pageable`, `Sort`, `Specification`, or `JpaRepository` appear in application contracts if the goal is framework independence. Use application data types and map inside the adapter.

### Each Repository Method Opens Its Own Transaction

This can leave a multi-step use case non-atomic. Place transactions at the use case boundary when operations must succeed or roll back together.

### Returning ORM Entities Directly to the View

The View should not depend on lazy proxies, ORM relationships, or table structures. Use View Models or DTOs prepared from queries.

### Overusing Eager Loading

Loading every relationship on every query inflates data volume and can trigger Cartesian products. Choose fetch plans based on each use case's needs.

### Testing Only with Mocks

Mocks do not verify mappings, SQL, constraints, transactions, or optimistic locking. Supplement with integration tests for adapters and the database.

## 18. Repository Design Workflow

When building a feature with persistence, follow this sequence:

1. **Identify aggregates or query needs.** Clarify which objects must be loaded and saved as a single consistency unit.
2. **Define Repository contracts.** Choose methods in domain language or aligned with application needs.
3. **Place interfaces on the owning side.** The domain or application defines the appropriate port.
4. **Choose persistence technology.** JPA, JDBC, document database, or another data source.
5. **Create adapters.** Implement ports, handle mapping, and manage query details.
6. **Define transaction boundaries.** Wrap the use case requiring atomicity in a transaction.
7. **Design read queries.** Use projections, pagination, and controlled sorting where needed.
8. **Address concurrency.** Choose optimistic/pessimistic locking or appropriate constraints.
9. **Map errors.** Translate persistence failures into meaningful application errors and safe messages.
10. **Test across layers.** Domain unit tests, application tests with fakes, adapter integration tests, and concurrency tests.

Before finishing, ask yourself:

- Does the Repository manage a clear aggregate root or query need?
- Does the Controller know about SQL, `EntityManager`, or Spring Data?
- Does the interface live on the contract-owning side?
- Are ORM Entities exposed to Views or APIs?
- Does the transaction wrap an exact use case?
- Do queries avoid N+1 and unnecessary data fetching?
- Are pagination and sorting safely bounded?
- Can concurrent updates overwrite data?
- Are there integration tests for mappings, constraints, and transactions?

## 19. Conclusion

A Repository creates a boundary between business logic and how data is stored. In MVC, Controllers should invoke use cases; the application layer coordinates Domain Models and Repositories; data access adapters implement contracts using JPA, JDBC, or another suitable technology.

Designing Repositories around aggregate roots or query needs protects consistency, reduces framework coupling, and clarifies testing. Combined with properly scoped transactions, query projections, pagination, concurrency controls, and integration tests, the data access layer can evolve without forcing unnecessary changes onto the UI or business rules.
