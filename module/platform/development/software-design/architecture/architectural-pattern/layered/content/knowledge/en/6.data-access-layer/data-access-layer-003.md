# Designing Persistence Interfaces Based on Use Case Needs

The data access layer provides ways to read and write data for the rest of the application. When designing a persistence interface, the starting point should be what the use case needs to do and what guarantees the business requires. From there, determine the operations a repository or storage port should provide.

A good persistence interface expresses intent at the application or domain level, such as finding orders to process, saving changes to an order, or retrieving transaction history over a time range. It should not force the Application layer to know table names, SQL statements, JPA entity types, or how a specific database organizes data.

In the module **Learning Software Organization with Layered Architecture**, designing persistence interfaces is how you maintain the boundary between use cases and storage technologies. The interface must be specific enough to protect responsibilities and contracts, yet concise enough not to introduce extra abstraction layers just to wrap a simple CRUD call.

## 1. Starting from Use Case Needs

Consider an e-commerce application with use cases: placing an order, cancelling an order, viewing order details, and looking up purchase history. Each use case requires different persistence capabilities:

| Use case | Data needs | Meaningful persistence operations |
|---|---|---|
| Place order | Retrieve product information, create order | Find product by ID, save new order |
| Cancel order | Read order and check current status | Load order to cancel, save status after cancellation |
| View details | Retrieve display information for an order | Query details by order ID |
| Purchase history | Retrieve list by customer, sorted and paginated | Find orders by customer with filters and pagination |

If you look only at table structures, a team might create a generic interface with methods like insert, update, delete, and findAll. Those methods describe how to manipulate data at a low level, but they do not express why a use case needs the data, which data it needs, or what conditions must hold.

Instead, read the business flow and note:

- Which objects or pieces of information need to be loaded?
- What identifier, status, owner, or criteria should be searched?
- Does the use case mutate an aggregate's state, or only read data for display?
- Are atomicity, locking, or concurrent update detection required?
- Does the result need to be an aggregate, a projection, a page of data, or an aggregated value?

These answers shape the persistence contract. The same database table can serve multiple use cases through different interfaces; conversely, a single use case may need to coordinate multiple repositories or data sources.

## 2. Interfaces Should Express Intent, Not Expose Database Details

A repository for the order aggregate can provide business-level operations:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
~~~

Application or Domain can use this contract to load an order, execute behavior on the aggregate, and persist the changes. Method names state what object is being found or saved, without revealing which table stores the data or which query technology is used.

By contrast, an interface like the following exposes the storage model and lacks semantic meaning:

~~~java
public interface GenericDao<T> {
    T select(String table, String whereClause);
    void insert(String table, Map<String, Object> values);
    void update(String table, Map<String, Object> values);
    void delete(String table, Object id);
}
~~~

The caller must know table names, column structures, and condition syntax. Those details couple the Application layer to the database. Moreover, the interface cannot express rules such as "only pending orders can be cancelled" or "only load orders belonging to the current customer." Business rules must still be enforced in the use case and Domain, but the persistence contract should support them with clear operations.

Also avoid overly broad interfaces such as a single repository containing dozens of methods for every screen and data type. When one interface holds many unrelated responsibilities, changing a read requirement can affect places that only need write operations. Group methods by the concepts and capabilities they serve.

## 3. Not Every Use Case Needs Its Own Repository

Designing from use case needs does not mean creating one interface per use case. Use cases can share a contract if they operate on the same concept and require the same guarantees.

For example, PlaceOrder and CancelOrder can both use OrderRepository to load and save the Order aggregate. There is no need to create PlaceOrderRepository and CancelOrderRepository just to rename the same findById method.

However, query requirements for an order history screen can differ significantly from loading an aggregate. The screen may need product names, total amounts, statuses, and creation dates, potentially gathered from multiple tables. It does not need to instantiate the full Order aggregate with all its relationships. In that case, a dedicated query port makes sense:

~~~java
public record OrderHistoryFilter(
        UUID customerId,
        OrderStatus status,
        Instant from,
        Instant to
) {}

public record OrderHistoryItem(
        UUID orderId,
        Instant createdAt,
        BigDecimal total,
        String statusLabel
) {}

public record PageResult<T>(
        List<T> items,
        long totalItems,
        int page,
        int pageSize
) {}

public interface SearchOrderHistory {
    PageResult<OrderHistoryItem> search(
            OrderHistoryFilter filter,
            int page,
            int pageSize
    );
}
~~~

This port reflects the read needs of the purchase history use case. Infrastructure can implement it via JPQL projections, SQL, or another query tool. The use case does not need to know how many tables are joined.

Key distinction:

- Aggregate repositories typically support loading and saving objects that have business rules, state, and lifecycles.
- Query ports typically return DTOs or read models optimized for a query, report, or screen.
- Both are contracts at the application boundary, but they have different purposes and data shapes.

There is no need to force every query through an aggregate repository. Likewise, do not turn a query port into a place for business rules. It supplies data according to requested criteria; Application and Domain still decide which actions are valid.

## 4. Where Should Interfaces Live and Who Implements Them?

Where an interface lives depends on the responsibility the contract serves:

- If the contract describes how to retrieve a Domain aggregate, it can reside in Domain.
- If the contract is a port an Application use case needs to perform its work, it can reside in Application.
- Implementation classes using JPA, JDBC, MongoDB, or external APIs belong in Infrastructure.

Example module structure:

~~~text
orders
├── domain
│   ├── Order.java
│   ├── OrderId.java
│   └── OrderRepository.java
├── application
│   ├── PlaceOrderService.java
│   ├── CancelOrderService.java
│   └── SearchOrderHistory.java
└── infrastructure
    └── persistence
        ├── JpaOrderRepositoryAdapter.java
        ├── SpringDataOrderJpaRepository.java
        └── OrderJpaEntity.java
~~~

At compile time, dependencies flow from Application/Domain toward the contracts; Infrastructure depends on the contracts to provide implementations. At runtime, Spring can inject adapters into use cases via dependency injection.

~~~mermaid
flowchart LR
    A[Application use case] --> P[Storage port / interface]
    D[Domain] --> P
    I[Infrastructure adapter] -. implements .-> P
    I --> J[Spring Data / JDBC]
    J --> DB[(Database)]
~~~

There is no single rule forcing every repository to live in Domain. If a query specifically serves a screen or report, placing the query port in Application often expresses intent better because that need belongs to the use case. What matters is that the interface does not pull Infrastructure dependency types into higher layers.

## 5. Choosing Meaningful Method Signatures and Return Types

A persistence interface is a contract between two parts of the system. Method signatures should clearly convey input conditions and possible query outcomes.

### Use Meaningful Identifiers

If the system has multiple ID types, dedicated identifier types such as OrderId can be used instead of passing UUID or String everywhere. This helps prevent accidentally passing a productId into a method expecting an orderId.

~~~java
public record OrderId(UUID value) {}

public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

In simple systems, using UUID directly can still be reasonable. Dedicated identifier types are helpful when they clarify the model and reduce bugs, though they also add conversion and declaration overhead.

### Represent the Not-Found Case

If not finding a record is a valid outcome of a query operation, Optional can express that:

~~~java
Optional<Order> findById(OrderId id);
~~~

The use case decides how to handle an empty result, such as returning an OrderNotFound error or showing a not-found page. Some systems choose to throw an exception directly from the repository; that choice can also be reasonable if agreed upon consistently, but it must be clear who is responsible for turning the error into an application outcome.

Avoid returning null, as it forces every caller to remember to check and easily causes NullPointerException.

### Distinguish Creating New vs. Saving Changes When Meaningful

A single save method can handle both insert and update if the repository's semantics are clearly defined. If the system needs to distinguish creating a new record, updating, or ensuring an aggregate already exists, more specific methods can be used. Do not expose SQL operation names merely because the adapter uses SQL.

### Design Bounded Pagination and Sorting

For large list queries, the contract should accept pagination criteria and return page metadata. Do not return all records and let Application filter or sort in memory.

Limit pageSize, establish a deterministic sort order, and avoid letting clients pass arbitrary SQL column names directly. You can define an enum for supported sort fields and validate ascending/descending direction. For very large or continuously changing datasets, cursor/keyset pagination may be more appropriate than offset pagination.

### Do Not Return Storage Framework Types Across the Interface

Be cautious of types like EntityManager, JpaRepository, Spring Data's Page<Entity>, or Specification in contracts that Application depends on. They couple the Application layer to the framework. Convert them to application-defined PageResult, filter, or sort models, and let the adapter map to the framework-specific types.

## 6. Spring Data JPA Adapter Example

An aggregate contract can be implemented with an adapter. The adapter is responsible for translating between the Domain model and persistence entities:

~~~java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
~~~

The Spring Data repository is an internal detail of Infrastructure:

~~~java
interface SpringDataOrderJpaRepository
        extends JpaRepository<OrderJpaEntity, UUID> {
}
~~~

The adapter converts using a mapper or conversion methods:

~~~java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderJpaRepository jpa;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderJpaRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value())
                .map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        OrderJpaEntity entity = OrderJpaEntity.fromDomain(order);
        jpa.save(entity);
    }
}
~~~

This example omits mapping details and version handling to focus on the boundary. In a real project, the adapter must decide how to map relationships, value objects, statuses, and version locks. If a domain aggregate is loaded partially, the adapter must ensure enough data is present to execute the behaviors invoked by the use case.

A query adapter can implement SearchOrderHistory using a projection:

~~~java
@Repository
public class JpaSearchOrderHistoryAdapter
        implements SearchOrderHistory {
    private final SpringDataOrderHistoryRepository jpa;

    public JpaSearchOrderHistoryAdapter(
            SpringDataOrderHistoryRepository jpa) {
        this.jpa = jpa;
    }

    @Override
    public PageResult<OrderHistoryItem> search(
            OrderHistoryFilter filter,
            int page,
            int pageSize) {

        Pageable pageable = PageRequest.of(
                page,
                Math.min(pageSize, 100),
                Sort.by(Sort.Direction.DESC, "createdAt")
        );

        Page<OrderHistoryProjection> result =
                jpa.search(filter, pageable);

        List<OrderHistoryItem> items = result.getContent().stream()
                .map(row -> new OrderHistoryItem(
                        row.getOrderId(),
                        row.getCreatedAt(),
                        row.getTotal(),
                        row.getStatusLabel()
                ))
                .toList();

        return new PageResult<>(
                items,
                result.getTotalElements(),
                result.getNumber(),
                result.getSize()
        );
    }
}
~~~

The illustrative method still needs page/pageSize validation and an appropriate query in the Spring Data repository. The key point is that Spring Data's Page type stays inside the adapter; Application receives the application-defined PageResult.

## 7. Which Contract Owns Transactions and Concurrent Updates?

A persistence interface is not just a list of methods. It also participates in the guarantees a use case needs.

Normally, the Application service defines the transaction boundary for a use case. For instance, placing an order may need to check products, create an Order, and save the order within the same transaction. Each repository method should not open and commit an independent transaction if the use case requires multiple atomic operations.

~~~java
@Service
public class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void cancel(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        order.cancel();
        orders.save(order);
    }
}
~~~

In this example, the cancellation rule lives in Order; the use case orchestrates and defines the transaction. The repository only loads and saves the aggregate. If multiple repositories are called in the same use case, the transaction configuration must cover them according to consistency requirements.

When two concurrent requests modify the same aggregate, a lost update can occur. The adapter can use optimistic locking with a version field, such as JPA @Version, to detect that a record has changed since it was read. The application must decide how to respond: retry when appropriate, report a conflict, or ask the user to refresh data.

If concurrency handling is an important part of the contract, express it clearly via recognizable exceptions or result types rather than letting upper layers guess at generic database errors. Avoid putting JPA annotations or LockModeType on Application interfaces just to control a specific adapter.

## 8. Avoiding Persistence Interface Anti-Patterns

| Design | Problem | How to adjust |
|---|---|---|
| Generic DAO operating on table names and column maps | Application layer knows storage structure | Name methods after business objects and needs |
| One massive repository for all queries | Many unrelated responsibilities and dependencies | Split by aggregate or purposeful query group |
| Interface returning JpaRepository, EntityManager, or JPA entities | Framework and schema leak across the boundary | Use ports and DTOs defined by Application/Domain |
| Creating a repository per use case despite identical methods | Duplicated interfaces and adapters | Share contracts when semantics and guarantees match |
| Returning all records and filtering in Application | Wastes memory and transfers excess data | Move filtering, pagination, and projections into query ports |
| Repository deciding business rules itself | Responsibility boundaries inverted | Repository provides data; Domain/Application decides validity |

You do not need to eliminate every CRUD interface. For a small application, a Spring Data repository can be a good enough choice if kept inside Infrastructure and prevented from leaking framework types to Application. The goal is not to add abstraction at all costs; the goal is to create a useful contract where change boundaries exist or dependencies need protection.

## 9. Testing Persistence Contracts

A use case can be tested with a fake implementation of the interface to verify application behavior without a database:

~~~java
class InMemoryOrderRepository implements OrderRepository {
    private final Map<OrderId, Order> data = new HashMap<>();

    @Override
    public Optional<Order> findById(OrderId id) {
        return Optional.ofNullable(data.get(id));
    }

    @Override
    public void save(Order order) {
        data.put(order.getId(), order);
    }
}
~~~

A fake repository is useful for Application and Domain unit tests, but it does not prove the JPA adapter works properly. Adapter integration tests are required to verify mappings, queries, transactions, optimistic locking, and database behavior.

Testing can be organized into three layers:

- **Use case tests:** use fakes or mocks to verify orchestration flows, not-found cases, and save behavior.
- **Adapter integration tests:** run against a compatible test database to verify queries, mappings, and repository semantics.
- **Contract tests:** if multiple adapters implement the same port, run a shared test suite to ensure they uphold the same contract, including how missing data, pagination, and conflict errors are represented.

A contract should specify what callers can rely on: what happens when not found, the scope of returned data, ordering and pagination, persistence behavior, and the kinds of errors that can arise. Readable method names are necessary, but insufficient if their semantics are ambiguous.

## 10. Process for Designing a Storage Port

When adding a new use case, you can follow this process:

1. Write down the goal and business steps of the use case clearly.
2. Identify what data needs to be read, what data needs to be modified, and what invariants must be protected.
3. Choose an aggregate repository if the use case loads and persists a domain object with a lifecycle; choose a query port if a projection or specialized query result is needed.
4. Define input and output types in the language of Application/Domain; avoid framework- or database-dependent types.
5. Define semantics for not-found cases, large datasets, concurrent updates, and persistence failures.
6. Write the use case against the interface, then implement the adapter in Infrastructure.
7. Test the use case with fakes/mocks and test the adapter against a real or compatible database.

Not every use case needs a new interface. Share contracts when use cases need the same capability with the same semantics; split contracts when requirements, return data, or guarantees differ noticeably.

Designing persistence interfaces around use case needs helps Application express what it requires, Domain hold the rules, and Infrastructure stay free to choose storage technologies. A well-scoped contract makes code easier to understand, easier to test, and less impacted when database schemas or technologies change.
