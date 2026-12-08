# Encapsulating Queries, Persistence Operations, and Storage Technology Details

*Chapter: Data Access Layer*

This lesson belongs to the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, whose goal is **Learning Software Organization with Layered Architecture**. The data access layer is responsible for communicating with storage locations such as relational databases, document stores, or external data services. It encapsulates how data is searched, inserted, updated, deleted, and queried so that upper layers work with meaningful contracts rather than depending directly on SQL, ORMs, or vendor specifics.

When an ordering application needs to look up an order by ID, the use case should express the need as "find order", without needing to know which table holds the data, what syntax the query uses, or how the connection is configured. The data access layer translates that need into storage operations while converting results back into a form the application can use.

## 1. Role of the Data Access Layer

An application typically has related but distinct responsibilities:

- The presentation layer receives requests from HTTP or another input channel, then produces responses.
- The application layer orchestrates use cases, such as creating an order or looking up purchase history.
- The business/domain layer expresses concepts, state, and rules such as order confirmation conditions.
- The data access layer executes queries and persistence operations according to the contracts the application needs.

The data access layer separates **what the application wants to do with data** from **how data is stored and retrieved**. For example, `OrderRepository` can provide operations to find an order by identifier and save an order. The implementation of that contract can use Spring Data JPA, JDBC, or another persistence mechanism.

A well-organized data layer typically handles the following:

1. Encapsulating queries, mappings, and read/write operations.
2. Converting between application/business models and storage models when needed.
3. Hiding technical details such as ORM APIs, table names, column types, and connection setup.
4. Handling storage-related concerns such as pagination, locking, query optimization, and technical errors.
5. Providing an independently testable boundary.

This is a logical layer in software structure. It can run in the same process as controllers, application services, and business models in a Spring Boot application. Separating the data access layer does not mean deploying the database or repository as a separate network service.

## 2. Encapsulating Data Needs with Repositories and DAOs

Two common patterns are Repository and Data Access Object (DAO). They may be used almost interchangeably in some projects, but their design focus typically differs:

| Aspect | Repository | DAO |
|---|---|---|
| Perspective | Business objects or concepts needed by the application | Operations to access a data source |
| Contract | E.g., finding and saving orders | E.g., running queries, reading or updating records |
| Abstraction level | Usually close to the business model or aggregate | May be close to tables, queries, or storage structures |
| Naming examples | `OrderRepository` | `OrderDao`, `OrderJdbcDao` |

A repository usually expresses the application layer's needs in business language. A DAO may focus more directly on storage operations. There is no mandatory rule that every project must use both. A DAO can serve as the underlying implementation of a repository, or a repository can act directly as the data access abstraction.

For example, the application layer needs a contract:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);

    void save(Order order);
}
```

This contract states that the application needs the ability to find and save orders. It does not state that data must live in an `orders` table, use JPA, or invoke a stored procedure.

The application layer can depend on that contract:

```java
public class FindOrderService {
    private final OrderRepository orders;

    public FindOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    public Order execute(OrderId id) {
        return orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);
    }
}
```

The concrete implementation is provided in infrastructure. With this organization, the service does not have to instantiate `EntityManager`, write SQL, or process a `ResultSet`.

## 3. Dependency Direction and Contract Placement

In a simple layered architecture, repositories can be declared in the application layer or the business layer depending on semantics and project conventions. The data access adapter implements that contract. When applying Dependency Inversion, storage details depend on the abstraction the application needs, rather than the application layer depending on database implementations.

```mermaid
flowchart TD
    A["Application Service"] --> B["OrderRepository<br/>Contract"]
    C["JpaOrderRepositoryAdapter<br/>Persistence Adapter"] -.->|implements| B
    C --> D["Spring Data JPA"]
    D --> E[("Relational Database")]
```

The dashed arrow represents interface implementation. Runtime execution flows from the application service through the contract to the adapter and database; source-code dependencies can point inward toward the abstraction. These two perspectives should not be confused.

In Java, interfaces separate where a need is declared from where details are provided. However, simply creating an interface is not enough for a good boundary. If the interface exposes `JpaRepository`, `EntityManager`, `Pageable` everywhere, or returns entities tightly bound to the ORM, storage details still leak upward.

Contracts should reflect the operations use cases actually need. There is no need to build a generic CRUD interface with dozens of methods if the application only needs a few meaningful queries. A small, clear abstraction is usually easier to understand than a generic one that forces callers to know too many storage capabilities.

## 4. Implementing with Spring Data JPA

Spring Data JPA can automatically generate implementations for repository interfaces. For example, a persistence model represents the data structure mapped by JPA:

```java
@Entity
@Table(name = "orders")
public class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(nullable = false)
    private String status;

    @Column(name = "created_at", nullable = false)
    private Instant createdAt;

    protected OrderJpaEntity() {
    }

    // Constructors, getters, and mapping methods omitted.
}
```

The Spring Data interface can declare queries:

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {

    Optional<OrderJpaEntity> findByCustomerIdAndId(
            UUID customerId,
            UUID orderId);

    @Query("""
           select o
           from OrderJpaEntity o
           where o.status = :status
           order by o.createdAt desc
           """)
    List<OrderJpaEntity> findRecentByStatus(
            @Param("status") String status);
}
```

Spring Data can derive queries from method names or execute queries declared with `@Query`. JPQL queries reference entity names and Java properties; native queries can use database-specific SQL. Which type to choose depends on complexity, optimization needs, and the level of coupling the project accepts.

An adapter can translate between the application contract and Spring Data:

```java
@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository repository;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository repository,
            OrderMapper mapper) {
        this.repository = repository;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return repository.findById(id.value())
                .map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        OrderJpaEntity entity = mapper.toEntity(order);
        repository.save(entity);
    }
}
```

The example assumes `OrderId`, `Order`, `OrderMapper`, and `OrderJpaEntity` are already defined in the project. The adapter is responsible for calling Spring Data and converting models. The application layer only sees `OrderRepository`.

If a project uses JPA entities directly as application models, a mapper may be unnecessary. That reduces the number of classes and conversion overhead, but also binds the business model closer to the ORM. With complex domains or multiple storage mechanisms, separating the persistence model allows independent changes. Choose based on real needs rather than splitting layers by a fixed formula.

## 5. Encapsulating Queries While Keeping Intent Clear

A repository is not just a dumping ground for every SQL statement. It needs to provide queries whose names and results match the needs of the use case.

For example, an admin screen may need a list of pending orders. A paginated query can be declared:

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {

    Page<OrderJpaEntity> findByStatus(
            String status,
            Pageable pageable);
}
```

On the implementation side, Spring Data returns a page of data given pagination and sorting parameters:

```java
Page<OrderJpaEntity> page = repository.findByStatus(
        "PENDING",
        PageRequest.of(0, 20, Sort.by("createdAt").descending())
);
```

The snippet illustrates the Spring Data API. If you want to avoid letting `Page`, `Pageable`, or JPA entities escape the persistence layer, the adapter can convert the result into application-specific page types and DTOs. Limit page size and pick a deterministic sort order to avoid loading too much data or causing records to shift unpredictably between pages.

For reporting queries or lists needing only a few columns, projections can avoid loading the entire entity:

```java
public interface OrderSummary {
    UUID getId();
    String getStatus();
    BigDecimal getTotal();
}
```

Projections fetch only the data the screen needs. However, a persistence DTO/projection does not automatically have to become the public API return type. The presentation layer remains responsible for formatting responses; the application service can transform or combine data according to the use case.

Several principles for designing queries:

- Name queries after the meaning the caller needs, such as `findPendingOrdersForCustomer`, rather than vague names like `getData2`.
- Return only the fields needed for the task, especially for reports or large lists.
- Pay attention to query count, N+1 queries, fetch strategies, and pagination.
- Use query parameters instead of concatenating strings from input data.
- Keep important business logic in business models or domain services; queries can filter data, but should not silently replace all domain rules.
- Inspect indexes and execution plans when a query becomes a bottleneck, based on actual data and workloads.

Encapsulating queries does not mean hiding how queries work altogether. Maintainers still need to read the query, understand why joins/projections were chosen, and measure performance.

## 6. JDBC and Other Storage Technologies

The data access layer can use JDBC directly or via `JdbcTemplate`. Example with `NamedParameterJdbcTemplate`:

```java
@Repository
public class OrderJdbcDao {
    private final NamedParameterJdbcTemplate jdbc;

    public OrderJdbcDao(NamedParameterJdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    public Optional<OrderRow> findById(UUID orderId) {
        String sql = """
                select id, customer_id, status, total
                from orders
                where id = :id
                """;

        var parameters = new MapSqlParameterSource()
                .addValue("id", orderId);

        List<OrderRow> rows = jdbc.query(
                sql,
                parameters,
                (rs, rowNum) -> new OrderRow(
                        rs.getObject("id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getString("status"),
                        rs.getBigDecimal("total")
                )
        );

        return rows.stream().findFirst();
    }
}
```

`OrderRow` and imports are omitted to focus on the query pattern. The `:id` parameter is bound separately with the input value. Do not concatenate user data directly into SQL strings because that creates SQL injection risks.

JDBC gives clear control over SQL statements, mappings, and how data is read, but the author must manage more details than with an ORM. JPA helps represent object relationships and supports persistence context management, but requires understanding lazy loading, flushing, dirty checking, and how the ORM generates queries. Neither technology is universally superior; choose based on model complexity, performance requirements, team skills, and operational needs.

If JPA is replaced with JDBC, the adapter may need its queries and mappings rewritten. If the application contract stays stable, upper-layer use cases have a better chance of needing fewer changes. Switching technologies is never automatically free: data types, transactions, locking, pagination, engine-specific queries, and consistency behavior must still be verified.

## 7. Mapping and Storage Model Boundaries

Data in a database is usually organized by tables, foreign keys, columns, and relationships. A business model is organized by concepts and behaviors. The two models can overlap in simple applications, but they do not have to be identical.

For example, a database might store:

- An `orders` table containing order ID, customer, status, and creation time.
- An `order_lines` table containing each product, quantity, and unit price.
- A `customers` table containing customer information.

The business model may represent an `Order` together with a collection of `OrderLine` items. An adapter or mapper converts between the relational structure and business objects. Mapping must handle identifiers, null values, enums, money, timestamps, and relationships between records consistently.

Do not force the business model to know column names or how tables are joined. Conversely, the adapter must understand the storage layout to reconstitute the model accurately. If both sides share the same structure and conversion only creates boilerplate, sharing a model may be reasonable. If the schema changes frequently or the domain model has complex rules, separating the two models provides a helpful boundary.

## 8. Transactions, Concurrency, and Storage Errors

A business operation may require multiple storage statements to succeed or fail together. For example, confirming an order may update the order status, record history, and create related entries. A transaction ensures these operations execute as a consistent unit.

In Spring, transaction boundaries are usually placed on the application service so they encompass the entire use case:

```java
@Service
public class ConfirmOrderService {
    private final OrderRepository orders;

    public ConfirmOrderService(OrderRepository orders) {
        this.orders = orders;
    }

    @Transactional
    public void execute(OrderId id) {
        Order order = orders.findById(id)
                .orElseThrow(OrderNotFoundException::new);

        order.confirm();
        orders.save(order);
    }
}
```

With JPA, when an entity is managed in a persistence context, changes may be written to the database upon flush or commit; calling `save` can still be useful to express repository intent and preserve the same contract across different implementations. Exact behavior depends on how the project loads and manages entities.

Avoid opening independent transactions arbitrarily on every DAO or repository method. If each operation commits on its own, a multi-step use case can be broken into non-atomic pieces. Also avoid keeping a transaction open while calling slow network services or waiting on users, as that holds locks and connections longer.

When concurrent requests update the same data, a consistency strategy is needed. JPA supports optimistic locking with a `@Version` field:

```java
@Version
private long version;
```

If two transactions read the same version and both update, one transaction may be rejected because the version has changed. The application must decide whether to retry, report a conflict, or ask the user to reload fresh data. Optimistic locking is helpful when conflicts are infrequent; it does not replace all locking or consistency design requirements.

Database constraints such as primary keys, foreign keys, and unique constraints remain important because multiple processes may write data concurrently. Checks in Java provide early feedback, while database constraints act as the final safeguard against concurrent writes or other write paths.

Technical errors from drivers, ORMs, or databases should be handled at the appropriate boundary and translated into errors meaningful to the application whenever they can be accurately identified. Do not let the application layer depend on vendor-specific SQL codes or exception names. The presentation layer decides how to turn application errors into HTTP responses; repositories should not construct HTTP responses directly.

## 9. Testing the Data Access Layer

The data access layer needs tests that verify real queries, mappings, and persistence behavior. Application service unit tests can use fake repositories to verify orchestration, but they do not prove SQL statements or JPA mappings work correctly.

| Test type | Goal | Common tools/approaches |
|---|---|---|
| Application-layer unit test | Use case calls the contract properly and handles results appropriately | Fake or mock repository |
| JPA integration test | Mappings, derived queries, JPQL, relationships, and transactions | `@DataJpaTest` |
| JDBC integration test | SQL, parameters, RowMapper, and data types | Test database and `JdbcTemplate` |
| Broad integration test | Load/save flows across multiple layers | `@SpringBootTest` when needed |

Repositories can be tested using a real test database such as Testcontainers to closely match the production engine. In-memory H2 can be convenient and fast, but it does not always replicate exact SQL syntax, data types, collation, locking, or transaction behavior of the real database. Choose the test environment based on the features your application relies on.

Cases worth testing include:

- Record found and not found.
- Creating, updating, and reloading state.
- Filtered, sorted, and paginated queries.
- One-to-many relationship mapping and null values.
- Unique constraints, foreign keys, and version conflicts.
- Rollback when one step in a transaction fails.

Query tests should verify both returned data and query counts on performance-sensitive flows. Avoid optimizing based solely on guesswork; measure with realistic data.

## 10. Signs of a Poorly Designed Data Access Layer

Common warning signs:

- Controllers or application services write SQL directly, call `EntityManager`, or read `ResultSet`.
- ORM exception names, data types, or annotations appear throughout the business layer.
- A repository becomes a massive generic CRUD class that fails to express specific application needs.
- A complex query is hidden behind a vague method name, leaving maintainers unaware of its filter conditions or cost.
- Critical business rules live only in an undocumented, untested SQL statement or database trigger.
- Transactions are unintentionally fragmented or held open too long.
- Mock repositories replace all integration tests, allowing mapping and query bugs to go undetected.

Encapsulating data does not mean creating interfaces and adapters for every table. For a small application, a Spring Data repository may be enough. For a complex system, a dedicated adapter can protect contracts and convert models. Introduce abstractions when they reduce coupling, clarify queries, or create meaningful test boundaries.

When designing the data access layer, start from use cases: which data does the application need to find and modify, what shape should results take, which queries need optimization, and which storage details belong inside the adapter? A clear boundary lets the team change queries or storage technologies in a controlled way while keeping the application layer expressing its needs in clear language.
