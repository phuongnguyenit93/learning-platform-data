# Avoiding Dependence on ORM Sessions and Implicit Data Loading

This lesson belongs to the `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` module, aimed at helping learners organize software using a layered architecture. In the **Design Pitfalls and Review** chapter, we examine a common mistake when using an ORM: letting business logic or the presentation layer depend on an open ORM session and inadvertently triggering queries when reading properties. Understanding entity lifecycles, transaction boundaries, and data loading plans makes queries predictable, avoids detached entity errors, and keeps contracts between layers clear.

## 1. What Are an ORM Session and Persistence Context?

With JPA, `EntityManager` manages a **persistence context**. In Hibernate, the corresponding concept is typically manipulated through `Session`. The persistence context tracks managed entities, identifies an entity by type and primary key, tracks changes, and synchronizes those changes to the database upon flush.

Within a single persistence context, the same entity type and ID are generally represented by the same object instance. The ORM also retains entity state to know which objects are managed. This is why modifying a field on a managed entity within a transaction can be saved without explicitly calling `save()` in every case.

Common entity states:

| State | Meaning | Example |
|---|---|---|
| Transient / New | New Java object, not yet managed by a persistence context | `new OrderEntity()` |
| Managed / Persistent | Managed in the current persistence context | Entity just retrieved via `EntityManager.find()` |
| Detached | Previously managed, but the persistence context closed or the entity was detached | Entity returned outward after transaction/context ends |
| Removed | Marked for deletion in the persistence context | `entityManager.remove(order)` |

A persistence context has a scope and lifecycle. It is typically tied to a transaction or a framework-managed scope. Do not hold onto an `EntityManager`/Hibernate `Session` as an application-wide shared object, pass it across threads, or keep it open during a long-running task.

## 2. Lazy Loading Is Conditional Behavior, Not a Pure Data Getter

An ORM can defer loading relationships until the application accesses them. For example, `OrderEntity` has a list of `lines`; Hibernate may load only the order first, and only query the order lines when `order.getLines()` is called.

```java
@Entity
class OrderEntity {
    @Id
    private Long id;

    @OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
    private List<OrderLineEntity> lines = new ArrayList<>();

    public List<OrderLineEntity> getLines() {
        return lines;
    }
}
```

With lazy relationships, the returned collection may be a proxy or persistent collection managed by the ORM. When accessed while the persistence context is still active, an operation that looks like merely reading data can issue SQL. Therefore, an ORM entity getter is not always a simple in-memory read.

JPA has different default fetch rules across relationship types: `@OneToMany` and `@ManyToMany` default to `LAZY`, while `@ManyToOne` and `@OneToOne` default to `EAGER` per the specification. Declaring them explicitly can make intent clearer. However, setting every relationship to `EAGER` is not a safe fix: it can cause queries to load too much data and build huge object graphs beyond what the use case needs.

## 3. LazyInitializationException and Detached Entities

If an entity with lazy relationships is accessed after the persistence context closes, the ORM no longer has anywhere to run additional queries. In Hibernate, this situation typically throws `LazyInitializationException`.

Example of a service loading an order and returning the entity outward:

```java
@Service
class OrderService {
    private final OrderRepository orders;

    OrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional(readOnly = true)
    public OrderEntity findOrder(Long id) {
        return orders.findById(id)
            .orElseThrow(() -> new OrderNotFoundException(id));
    }
}
```

If the controller or serializer calls `order.getLines()` after the transaction and persistence context have ended, the collection may not be loaded. Reading a property in an outer layer causes the application to throw an error, even though the service method returned successfully.

Do not patch this error by keeping persistence contexts open indefinitely or scattering `Hibernate.initialize()` calls without defining data needs. Design the use case so it explicitly knows what data must be loaded and passes results out of the persistence boundary in an appropriate form.

## 4. Open Session in View Can Obscure Boundaries

Some Spring applications configure Open Session in View (OSIV), keeping the persistence context open throughout the HTTP request lifecycle. When a controller or view accesses a lazy relationship, the ORM can still query the database even though the application service's transaction has finished.

OSIV may keep certain lazy-loading errors from surfacing immediately, but it also lets data reading in the presentation layer silently trigger SQL. An endpoint returning a list of orders whose serializer reads `customer`, `lines`, and `product` can generate many unexpected queries.

OSIV does not mean the entire request runs inside a single transaction. The persistence context may remain open after the business transaction completes; subsequent lazy queries may run in separate transactions/connections depending on configuration. Thus, those reads may not share the same consistency boundary as the initial business operation.

For layered applications, it is usually easier to control when the application service determines the read plan, completes DTO mapping within the needed transaction boundary, and returns plain data to the presentation layer. OSIV may be kept intentionally in certain applications, but it should not be relied on to hide the lack of a fetch plan.

## 5. N+1 Queries: A Symptom of Implicit Relationship Loading

Suppose a list page displays 50 orders along with each order's customer name. The first query fetches 50 orders. If `customer` is lazy and each call to `order.getCustomer().getName()` executes a separate query, the total number of queries can be 1 + 50. This is the **N+1 query** problem.

```java
List<OrderEntity> orders = orderRepository.findRecentOrders();

for (OrderEntity order : orders) {
    // If customer is not yet loaded, each access can trigger SQL.
    log.info("Customer: {}", order.getCustomer().getName());
}
```

N+1 does not only happen in explicit loops. It can occur inside mappers, nested getters, template engines, JSON serializers, or `toString()`/`equals()` implementations written to traverse relationships. Because queries sit behind seemingly ordinary reads, they are very easy to miss during code review.

Not every lazy access generates a new query. The persistence context may already hold the related entity, or the ORM may use batch fetching. However, without a loading plan, query count can scale with record count and cause noticeable slowdowns when production data is larger than development data.

## 6. Determine the Data Needed by the Use Case Before Querying

Each read use case should define what data it actually needs to return. An order list page may only need order ID, status, creation date, customer name, and total amount. A detail page may need shipping address and order lines. These two needs do not necessarily have to load the exact same entity graph.

A good approach is designing queries by purpose:

| Use Case | Needed Data | Potentially Suitable Loading Approach |
|---|---|---|
| Order list | ID, status, creation date, total, customer name | DTO projection |
| Single order details | Order info and order lines | Bounded fetch join or entity graph |
| Revenue report | Grouping, sums, and counts | Aggregate query/projection |
| Update order status | Aggregate to modify and data needed to check invariants | Load aggregate inside transaction |

The loading plan is part of use case design and should not be left for serializers to trigger implicitly through getters.

## 7. Using DTO Projections for Read Queries

If data is only needed for display, queries can return DTOs instead of ORM entities. DTOs do not carry lazy proxies and do not allow the presentation layer to accidentally load additional relationships.

```java
public record OrderSummary(
    Long id,
    String status,
    String customerName,
    BigDecimal total
) {}
```

JPQL constructor projection:

```java
public interface OrderJpaRepository
        extends JpaRepository<OrderEntity, Long> {

    @Query("""
        select new com.example.orders.application.OrderSummary(
            o.id, o.status, c.name, o.total
        )
        from OrderEntity o
        join o.customer c
        where o.createdAt >= :from
        order by o.createdAt desc, o.id desc
        """)
    List<OrderSummary> findSummariesSince(Instant from);
}
```

This example uses a projection with explicitly selected fields. The DTO package name in JPQL must be the fully qualified class name; parameter and property types must match the actual entity. Spring Data also supports interface projections or query-based projections depending on the case.

The application service can return `List<OrderSummary>` to the controller. The presentation layer converts DTOs into JSON responses without keeping a persistence context open. DTOs also establish a clear contract, avoiding accidental exposure of internal fields or ORM relationships.

## 8. Using Fetch Joins or EntityGraph When an Entity Graph Is Needed

For use cases needing a full aggregate to execute business logic, required relationships can be loaded in the query. JPQL `join fetch` is one option:

```java
@Query("""
    select distinct o
    from OrderEntity o
    left join fetch o.lines
    where o.id = :id
    """)
Optional<OrderEntity> findWithLinesById(Long id);
```

This query loads the order together with its lines in a single query. `distinct` helps deduplicate root entities in results when joining collections; how the ORM handles SQL and results also depends on the provider.

Spring Data JPA also supports `@EntityGraph` to declare properties to fetch on repository methods:

```java
@EntityGraph(attributePaths = {"customer", "lines"})
Optional<OrderEntity> findDetailedById(Long id);
```

`EntityGraph` is useful when expressing a fetch plan without writing manual JPQL joins. However, do not load all relationships just because you can. Pick the right graph per use case, inspect the generated SQL, and check row/join counts.

**Note on pagination and collections:** fetch-joining a collection alongside pagination can produce unexpected results or force Hibernate to fetch many rows and paginate in memory; some configurations may log warnings or throw errors. Avoid applying collection fetch joins directly to large paged queries. You can paginate IDs first, then load relationships for that set of IDs with a second query, or use an appropriate DTO projection. If using two steps, preserve page ordering and handle data changing between the two queries according to the use case's consistency requirements.

## 9. Batch Fetching and Its Limits

When accessing a lazy relationship across multiple entities, batch fetching can group multiple keys into one query instead of issuing one query per entity. Hibernate supports `@BatchSize` or the `hibernate.default_batch_fetch_size` setting.

```java
@OneToMany(mappedBy = "order", fetch = FetchType.LAZY)
@BatchSize(size = 25)
private List<OrderLineEntity> lines = new ArrayList<>();
```

Batch fetching can reduce query count in some situations, but it does not replace designing a fetch plan. It can still load unneeded data, depends on access patterns and batch limits, and does not turn an uncontrolled read query into an explicit contract. For list endpoints, DTO projections are usually more predictable when only a subset of fields is needed.

## 10. Keeping Transactions and Persistence Contexts at the Right Boundaries

The application service is typically where transaction boundaries are defined for a use case. If an aggregate must be updated, the service loads the aggregate, invokes domain behavior, and saves changes within the same transaction. If DTOs must be read, the service can run the query and map results inside the transaction, then return DTOs outward.

```java
@Service
class OrderQueryService {
    private final OrderJpaRepository repository;

    OrderQueryService(OrderJpaRepository repository) {
        this.repository = repository;
    }

    @Transactional(readOnly = true)
    public List<OrderSummary> recentOrders(Instant from) {
        return repository.findSummariesSince(from);
    }
}
```

Here, the query returns complete DTOs; the controller does not need to access lazy associations. `readOnly = true` is a hint to the transaction manager and provider, not a guarantee that all write operations are blocked across all configurations.

Do not let transactions span user-wait operations, slow network service calls, or unbounded batch processing. Long-lived persistence contexts increase memory usage, retain many managed entities, and can hold locks or connections longer depending on management settings. For large batches, process in chunks, flush/clear appropriately, and define clear transaction boundaries.

## 11. Entities Are Not Response DTOs

Returning JPA entities directly from a controller can create several issues:

- JSON serializers access lazy associations and trigger unexpected queries.
- Bidirectional relationships can cause serialization cycles.
- Table and entity structures become the API contract; changing mappings can alter JSON output.
- Internal fields, sensitive data, or relationships that should remain private may be exposed.
- Responses may depend on an open persistence context.

Instead of returning `OrderEntity`, define response DTOs:

```java
public record OrderDetailResponse(
    String orderNumber,
    String status,
    List<OrderLineResponse> lines
) {}

public record OrderLineResponse(
    String productCode,
    String productName,
    int quantity
) {}
```

Mappers convert query DTOs or explicitly loaded data into responses. Mapping should happen at the application/presentation boundary while required data is still available. Avoid letting serializers walk the entity graph on their own.

## 12. Detached Entities and Merge Operations

When a persistence context closes, entities returned outward typically become detached. Field mutations on detached entities are not automatically persisted by dirty checking. JPA `merge()` copies the state of a detached object into a managed instance; the return value from `merge()` is the managed instance, while the input object remains detached.

This matters when receiving entities from the presentation layer or using entities as request DTOs. Do not accept a client-sent object graph and `merge()` it straight into the database: clients may omit fields, send invalid relationship IDs, or overwrite data outside their permissions. Accept commands/DTOs, load the existing aggregate within a transaction, check permissions, and ask the aggregate to perform the required behavior.

Example of safer status updates:

```java
@Transactional
public void markAsPaid(OrderId id) {
    Order order = orders.findById(id)
        .orElseThrow(() -> new OrderNotFoundException(id));

    order.markAsPaid();
    orders.save(order);
}
```

The use case works with business models and repository ports. Persistence adapters manage loading and saving ORM entities. Do not let controllers hold entities across multiple requests or mutate fields on detached entities directly.

## 13. Design Symptoms to Review

When reviewing code that uses an ORM, watch for these symptoms:

| Symptom | Risk | Resolution Direction |
|---|---|---|
| Controller or serializer calls lazy association getters | SQL fires in the presentation layer, potentially causing N+1 | Return complete DTOs from query/application services |
| Service returns an entity and another layer keeps accessing relationships | Depends on persistence context and OSIV | Finalize fetch plan and mapping within the proper boundary |
| Setting all relationships to EAGER | Over-fetching data, unnecessary joins | Use LAZY intentionally by default and fetch per use case |
| A loop accesses relationships across multiple entities | N+1 queries | Projections, bounded fetch joins, EntityGraph, or batch fetching |
| `toString()`, `equals()`, or `hashCode()` traverses lazy relationships | Unexpected queries, recursion, or detached errors | Base on stable fields; do not traverse associations arbitrarily |
| Entities held in session or passed across threads | Wrong lifecycle, concurrency bugs, and context leakage | Pass IDs/DTOs and reload inside the task's transaction |
| Directly calling `merge()` on an object graph from a request | Unintended overwriting of fields or relationships | Map commands onto loaded aggregates and check permissions |

Not all lazy loading is bad. Lazy loading is a useful tool when relationships are not always needed. Problems arise when data loading is uncontrolled and callers do not know that an access operation will emit SQL.

## 14. Testing to Detect Implicit Data Loading

Domain unit tests cannot catch N+1 because they do not run the ORM. Test at repository/adapter boundaries and observe actual SQL:

- Repository integration tests verify fetch plans and mappings against a test database.
- Count SQL statements when loading a page with multiple records; query count should not scale linearly with row count if the use case is designed for batch/projection loading.
- Verify that lazy access after a transaction ends is not part of the return contract; response DTOs must be usable after the persistence context closes.
- Test pagination alongside collection relationships to catch joins duplicating rows or paginating in memory.
- Use Hibernate statistics, a datasource proxy, or SQL logging in test environments to observe query prepare/execute counts.
- Test endpoint serialization to ensure no database queries are triggered by getters during JSON generation.

For example, create 1 order and create 50 orders, then compare query counts for the list use case. If queries jump from a few queries to over 50, there may be an N+1 issue. Check both returned row count and response data, because reducing query count while missing data is not a correct result either.

## 15. Process for Choosing a Fetch Strategy

When designing a read or update use case, follow these steps:

1. Identify the output data or invariants the use case must handle.
2. Decide whether to return DTOs/projections or whether a managed aggregate is required.
3. Choose queries, fetch joins, or EntityGraphs for the exact relationships needed.
4. Check pagination, record counts, and row-multiplication risk when joining collections.
5. Keep lazy reads inside intentional transactions/persistence contexts.
6. Map data to DTOs before leaving the persistence boundary if callers do not need entities.
7. Measure query counts and latency with realistic data sizes.

There is no single fetch strategy right for every use case. A small aggregate can be loaded with a few relationships; a large list usually fits projections better; summary reports can use aggregate queries directly. Choose based on needed data and actual cost.

## 16. Key Takeaways

The persistence context/ORM session manages entity lifecycles and can execute queries when the application accesses lazy relationships. If an entity leaves the context before being accessed, Hibernate can throw `LazyInitializationException`; if the context stays open via OSIV, implicit queries can occur in controllers or serializers and create N+1 issues. Have application services define what data a use case needs, use DTO projections for read queries, bounded fetch joins or EntityGraphs when an entity graph is needed, and keep transactions within clear scopes. Do not return JPA entities directly through APIs, do not rely on OSIV to mask a missing fetch plan, and do not arbitrarily `merge()` object graphs from requests. Run integration tests with SQL/query counts and sufficiently large datasets to detect implicit loading, broken pagination, and persistence context dependencies.
