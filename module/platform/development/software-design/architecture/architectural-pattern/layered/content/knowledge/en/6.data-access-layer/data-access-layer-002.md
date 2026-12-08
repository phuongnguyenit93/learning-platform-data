# Distinguishing Repository, DAO, and ORM Tools by Contract and Abstraction Level

This lesson belongs to the **Data Access Layer** chapter of the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED`, in the curriculum for **learning software organization with layered architecture**. The data access layer connects use cases and business models with storage mechanisms such as relational databases, document stores, or external services. In Java, three terms frequently appear in this area: **Repository**, **DAO (Data Access Object)**, and **ORM (Object-Relational Mapping)**. They are related but describe different aspects: the contract the application needs, how storage operations are encapsulated, and the data mapping technology.

A repository is typically designed around a business concept or aggregate that the application wants to retrieve. A DAO typically provides data access operations organized by table, query, or data source. An ORM is a tool that maps between an object model and relational structures, and can also manage entity lifecycles and synchronize changes. A repository may use a DAO or an ORM underneath; a DAO may also use an ORM. These three concepts do not need to be viewed as mutually exclusive choices.

After this lesson, you will be able to identify repositories, DAOs, and ORMs by contract and abstraction level; read a Spring/JPA project without confusing repository interfaces with ORMs; choose an appropriate organization for writes and queries; and evaluate the cost of separating these layers.

## 1. Looking from Three Different Questions

| Concept | What does it describe? | What does the contract usually speak about? | Java example |
|---|---|---|---|
| Repository | Access gateway to objects or aggregates in business terms | Finding, saving, or retrieving a collection of business objects | `OrderRepository.findById(OrderId)` |
| DAO | Object encapsulating read/write operations on a data source | Queries, statements, records, or datasets | `OrderDao.findRowsByCustomer(UUID)` |
| ORM | Technology mapping object models to relational data | Entity mapping, identity, relationships, queries, and change synchronization | Jakarta Persistence, Hibernate |

Use three questions to tell them apart:

1. **What does the application need to ask for?** This is a question about the contract. If a use case needs to load an order and save its changes, a repository can express that need in business language.
2. **How are data operations organized?** This is a question about encapsulating access. A DAO can provide queries by table, projections, or specific SQL statements.
3. **How are Java objects converted to rows/columns?** This is a question about ORM. Hibernate or a JPA provider handles mapping and tracking entity changes.

In a small application, a Spring Data JPA interface may simultaneously carry the name Repository and directly provide persistence operations. In an application that needs to isolate the domain model from JPA, a repository adapter can call Spring Data JPA or `EntityManager` internally. Both approaches are valid as long as dependency boundaries, transactions, and responsibilities are clearly understood.

## 2. Repository: Access Contract Around the Business Model

### What Is a Repository?

A repository is a design pattern that provides an interface resembling an in-memory collection of business objects so the application/domain can find and persist them without knowing whether the data is stored via SQL, an ORM, or another source. In usage associated with Domain-Driven Design, a repository usually focuses on the **aggregate root**: the caller loads an aggregate, mutates state through domain behaviors, and then asks to save that aggregate.

For example, an order placement or cancellation use case needs to find an order by `OrderId` and save it after invoking a business behavior. The contract can be written as follows:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

This contract uses `Order` and `OrderId` from the business model. It does not expose `EntityManager`, `JpaRepository`, `ResultSet`, SQL, or types tied to a specific database. The application service can orchestrate the use case through the interface:

```java
public class CancelOrderService {
    private final OrderRepository orders;

    public CancelOrderService(OrderRepository orders) {
        this.orders = orders;
    }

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

This is a simplified example. Transaction boundaries are usually placed on the application service or an equivalent use case orchestrator. The repository provides persistence capability; it does not decide the entire order cancellation workflow on its own.

### Repository Contracts Should Express Business Needs

Method names should help callers understand what they are fetching or saving. For instance, `findOpenOrdersForCustomer(CustomerId)` has clearer business meaning than a generic `executeQuery(String sql)`. A repository does not have to contain only `save` and `findById`; it can provide queries needed by use cases, provided the contract remains at an appropriate level.

A repository should not become a mirror of every SQL operation. If an interface has dozens of methods like `selectColumnA`, `updateTableX`, or accepts a `ResultSet`, it is exposing persistence details and is closer to a DAO. Conversely, there is no need to force every complex reporting query into loading a large aggregate. For specialized read queries, a query service or a DAO returning projections may be more suitable.

### A Repository Does Not Have to Be an In-Memory Collection

The collection metaphor helps repository consumers work with business objects rather than SQL. It does not mean every repository must load all data or provide every add/remove/filter operation like a real collection. Queries requiring pagination, sorting, filtering, or result limits can still be expressed clearly in the contract.

For example:

```java
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    Page<OrderSummary> findRecentByCustomer(
            CustomerId customerId, Pageable pageable);
    void save(Order order);
}
```

`Pageable` and `Page` here are Spring Data types. If you want the domain/application contract to be independent of Spring, you can define application-owned `PageRequest` and `PageResult` types. This is a decision about framework coupling, not a mandatory rule for every project.

## 3. DAO: Encapsulating Data Access Operations

### What Is a DAO?

A DAO (Data Access Object) is a design pattern that separates data-source manipulation code from its callers. A DAO typically provides read/write methods organized by query, table, record set, or storage structure. A DAO can hide SQL, JDBC, stored procedures, drivers, or data-source APIs.

Example of a JDBC-oriented DAO:

```java
public interface OrderDao {
    Optional<OrderRow> findRowById(UUID orderId);
    List<OrderRow> findRowsByCustomer(UUID customerId);
    int updateStatus(UUID orderId, String status);
}
```

`OrderRow` can be a projection reflecting data columns. The JDBC implementation is responsible for creating a `PreparedStatement`, binding parameters, reading the `ResultSet`, managing resources, and converting data into Java types.

```java
@Repository
public class JdbcOrderDao implements OrderDao {
    private final JdbcTemplate jdbc;

    public JdbcOrderDao(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Override
    public Optional<OrderRow> findRowById(UUID orderId) {
        var rows = jdbc.query(
                "select id, customer_id, status from orders where id = ?",
                (rs, rowNum) -> new OrderRow(
                        rs.getObject("id", UUID.class),
                        rs.getObject("customer_id", UUID.class),
                        rs.getString("status")),
                orderId);
        return rows.stream().findFirst();
    }

    @Override
    public int updateStatus(UUID orderId, String status) {
        return jdbc.update(
                "update orders set status = ? where id = ?",
                status, orderId);
    }
}
```

The example omits imports and the `OrderRow` class. `JdbcTemplate` manages acquiring/returning connections and closing statements/result sets; the SQL uses placeholders and binds parameters to avoid concatenating input data directly into SQL strings. A DAO can participate in a transaction opened by the application layer if it uses the corresponding transaction manager and connection/resource.

### DAOs Are Often Closer to Storage Structures

A DAO can focus on a single table, a group of tables, an aggregate, or a type of query. There is no rule that one DAO must correspond to exactly one table. A reporting DAO can join multiple tables and return a projection. A DAO can use plain JDBC, `JdbcTemplate`, MyBatis, JPA `EntityManager`, or another ORM.

A DAO is well suited when:

- Fine-grained control over SQL, joins, batch updates, or optimized queries is required.
- Queries return reporting/projection data rather than domain aggregates.
- The application needs to hide the details of a specific data source behind an interface.
- Multiple use cases need to share a low-level data operation.

A DAO does not decide business rules on its own. An `updateStatus(orderId, "CANCELLED")` method can update a column, but it does not guarantee the order is eligible for cancellation. Business decisions must be made in the domain/application before invoking the persistence operation, or further protected by atomic conditions and appropriate constraints.

## 4. ORM: Mapping Objects and Relational Data

### What Problem Does ORM Solve?

ORM (Object-Relational Mapping) maps Java classes/objects to tables/rows/columns in a relational database. Instead of manually writing all SQL and mapping code for every operation, the developer declares entities, relationships, and mapping rules; the ORM provides APIs to query, manage object state, and synchronize changes.

In the Java ecosystem:

- **Jakarta Persistence (JPA)** is the API and mapping specification for persistence in Java.
- **Hibernate ORM** is a popular implementation/provider of Jakarta Persistence and also has its own APIs.
- **Spring Data JPA** builds a repository abstraction on top of Jakarta Persistence, typically using a provider like Hibernate underneath.
- **JDBC** is a lower-level database access API; it is not an ORM.

Therefore, JPA is not synonymous with Hibernate, and Spring Data JPA is not another name for ORM. A Spring Data JPA application may use Spring Data repositories to invoke JPA, a JPA provider to manage entities, and JDBC at the driver level to communicate with the database.

### Entities and Mapping

Example of a simple JPA entity:

```java
@Entity
@Table(name = "orders")
public class OrderEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Enumerated(EnumType.STRING)
    @Column(nullable = false)
    private OrderStatus status;

    protected OrderEntity() {}

    // Constructors, getters, and state-changing methods omitted.
}
```

The ORM reads metadata to know that `OrderEntity` maps to the `orders` table, which field maps to which column, and how types are converted. When an entity is managed within a persistence context, the provider can track changes (dirty checking) and emit SQL upon flush or commit. Saving an entity does not necessarily correspond to an immediate `INSERT` statement at the line where `save` is called.

### ORM Mechanisms You Need to Understand

- **Persistence context / identity map:** within a context, the provider typically maintains a single managed instance per entity identity. Multiple lookups of the same ID within the context can return the same managed instance.
- **Unit of Work:** the provider tracks new, modified, or removed entities to synchronize them upon flush/commit.
- **Dirty checking:** changes on a managed entity can be detected and translated into SQL statements without manually calling `update` for each field.
- **Relationship mapping:** annotations like `@ManyToOne` and `@OneToMany` describe links between entities. `cascade` and `orphanRemoval` affect save/delete lifecycles and must be configured intentionally.
- **Lazy/eager loading:** relationships can be loaded on demand or eagerly. Lazy loading can cause extra queries or errors if accessed outside the persistence context; eager loading can load excessive data.
- **Query language:** JPQL, Criteria API, or provider-specific APIs allow querying by entities/fields; native SQL can still be used when database-specific features are needed.

ORM reduces repetitive mapping code, but it does not eliminate query cost, does not automatically choose the right aggregate model, and does not make SQL disappear. Developers still need to understand indexes, joins, transactions, locking, and query execution plans.

## 5. How Do They Work Together?

A layered structure may have a repository on the inside and an adapter using an ORM or DAO on the outside:

```mermaid
flowchart LR
    UseCase[Application use case]
    Contract["OrderRepository\nBusiness contract"]
    Adapter["JpaOrderRepositoryAdapter"]
    SpringData["Spring Data JPA repository"]
    ORM["JPA provider / Hibernate\nEntityManager, persistence context"]
    JDBC[JDBC driver]
    DB[(Relational database)]
    UseCase --> Contract
    Adapter -. "implements" .-> Contract
    Adapter --> SpringData
    SpringData --> ORM
    ORM --> JDBC --> DB
```

In this example:

1. Application calls `OrderRepository`, the contract expressing business needs.
2. `JpaOrderRepositoryAdapter` implements the contract and converts between the domain model and persistence entities if the two models are separated.
3. The adapter calls the Spring Data JPA repository or `EntityManager`.
4. A JPA provider such as Hibernate manages entities and generates SQL operations.
5. The JDBC driver sends statements to the database.

In a smaller project, you can omit the separate adapter and let the application depend directly on the `JpaRepository` interface. In that case, the Spring Data interface acts both as a repository under the framework's naming convention and as the persistence access abstraction; Hibernate remains the ORM provider. This shortcut reduces boilerplate, but couples the application to Spring Data/JPA and persistence entities. That is a trade-off to choose deliberately.

### Repository Adapter Using Spring Data JPA

```java
public interface SpringDataOrderRepository
        extends JpaRepository<OrderEntity, UUID> {
    List<OrderEntity> findByCustomerId(UUID customerId);
}

@Repository
public class JpaOrderRepositoryAdapter implements OrderRepository {
    private final SpringDataOrderRepository jpa;
    private final OrderMapper mapper;

    public JpaOrderRepositoryAdapter(
            SpringDataOrderRepository jpa, OrderMapper mapper) {
        this.jpa = jpa;
        this.mapper = mapper;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpa.findById(id.value()).map(mapper::toDomain);
    }

    @Override
    public void save(Order order) {
        jpa.save(mapper.toEntity(order));
    }
}
```

The example illustrates an architecture with separate domain models and persistence entities; `OrderMapper` is omitted. Spring Data typically generates the implementation for the repository interface at runtime. The adapter shields the domain contract from `JpaRepository` and `OrderEntity` types. Depending on how entities are managed, the mapper may need to handle IDs, versions, and associations properly to avoid overwriting or creating duplicate entities.

### DAOs Using an ORM Are Also Normal

The name DAO does not require using JDBC. A `JpaOrderDao` can call `EntityManager` and return projections or DTOs for queries. Conversely, an `OrderRepository` can use JDBC if JDBC is the best way to implement the business contract. The pattern name describes the role/contract; the underlying technology is a separate decision.

## 6. Comparing Abstraction Levels and Impact on Callers

| Criterion | Repository | DAO | ORM |
|---|---|---|---|
| Focus | Business model and needs | Data read/write operations | Persistence object mapping and lifecycle |
| Typical caller | Application/domain service | Repository adapter, application, or query service | DAO/repository or persistence code |
| Contract types | Aggregates, domain entities, value objects, or business query results | Rows, records, projections, query parameters | Entities, persistence context, query API |
| Knows SQL/database details? | Should be minimized in business contracts | May expose or hide SQL depending on abstraction | Provider generates/executes SQL; developers still need database knowledge |
| Transaction role | Participates in the use case's transaction | Executes operations within a transaction | Manages entity synchronization within persistence context/transaction |
| Can they be used together? | Yes | Can implement a repository or query service | Can be the underlying technology for both |

Do not treat this table as a rigid rule about class names. Many frameworks and codebases name things differently. Read the interface, the data types it accepts/returns, and the caller's responsibilities to determine the actual abstraction level.

## 7. Choosing an Organization for Each Type of Need

### Writing and Mutating Aggregates

When a use case loads an aggregate, invokes domain behavior, and persists the new state, a repository is usually the appropriate contract. The adapter can use an ORM to load the aggregate and synchronize changes. If the domain model is separated from JPA entities, mappers and adapters add code but reduce persistence coupling.

### Reporting Queries and Read Screens

A reporting screen often needs to join multiple tables, filter, sort, and return a few columns. Loading multiple aggregates only to transform them into view models can waste resources and be unnecessary. A DAO or query service returning projections can be simpler:

```java
public interface OrderReportDao {
    List<OrderReportRow> findMonthlyTotals(
            UUID customerId, YearMonth from, YearMonth to);
}
```

The query can use JDBC, JPQL projections, or native SQL. The output is read data for reporting and does not need to instantiate full domain objects. This approach is often referred to as separating read and write paths at the application level; it does not require deploying full CQRS or separate databases.

### Small Applications and Modular Monoliths

For a small Spring Boot application, an `OrderRepository extends JpaRepository<OrderEntity, UUID>` interface may be sufficient. Adding extra domain repository interfaces, adapters, DAOs, mappers, and wrappers just to forward calls can make code harder to follow. When domain boundaries require independence, persistence logic is complex, or multiple adapters serve the same contract, separating layers provides clearer value.

### Multiple Data Sources or External Integrations

If a use case reads from a database and an external API, separate ports such as `OrderRepository` and `ShippingStatusGateway` can be defined. Adapters implement them using JPA, JDBC, or an HTTP client. Do not call a remote API an ORM; also avoid forcing an external service gateway into a repository if its contract does not resemble persisting/retrieving a collection of objects.

## 8. Problems ORM Does Not Automatically Solve

### N+1 Queries and Over-Fetching

If you load a list of orders and then access each `items` collection, the ORM may emit one query for the list plus one additional query per order. This is the N+1 problem. Conversely, fetch-joining multiple collections can multiply row counts and produce duplicate results. Measure queries and choose fetch plans, projections, batch fetching, or use-case-specific queries accordingly.

### Lazy Loading and Transaction Boundaries

Accessing a lazy association after the persistence context has closed can throw a `LazyInitializationException` in Hibernate. Extending transactions or enabling Open Session in View may hide the error in some cases, but can also trigger queries during view rendering. It is usually better for the use case to load the required data explicitly and return an appropriate DTO/read model.

### Entity Mapping Does Not Replace the Domain Model

JPA entities often have to obey provider requirements for constructors, IDs, relationships, and mappings. The domain model may need different behaviors, invariants, and value objects. The same class can serve as both entity and domain object in simple applications; when persistence starts driving business design, consider separating the two models. Separation is not a universal requirement and does not automatically make an architecture better.

### Change Synchronization and Locking

An ORM can track changes and flush automatically, but it does not replace transaction boundaries or concurrency control. Two transactions can still overwrite each other without optimistic locking (`@Version`), pessimistic locks, or appropriate conditional updates. Database constraints remain necessary to protect data across multiple write paths.

## 9. Testing Repositories, DAOs, and ORMs

Each level requires an appropriate type of test:

| Test level | Goal | Example |
|---|---|---|
| Application/domain unit test | Verify the use case uses the repository contract properly and business rules hold | Mock `OrderRepository`, test not found/rejected/created branches |
| Adapter/DAO test | Verify mappings and queries work properly with the database | Save then read entities; test SQL projections and conditional updates |
| ORM integration test | Verify mapping, cascades, lazy/eager loading, dirty checking, transactions, and locking | Use a test database or Testcontainers to confirm entities persist correctly |
| Contract test | Verify different implementations adhere to the same contract | Both JDBC adapter and JPA adapter satisfy `OrderRepository` behavior |

Mocking the ORM does not prove mappings are correct. Testing against H2 does not always reproduce PostgreSQL/MySQL behavior, especially for SQL dialects, locking, constraints, or isolation levels. For critical queries, use the matching database engine or Testcontainers and inspect actual SQL statements when performance matters.

## 10. Common Misconceptions to Avoid

1. **"A repository is an ORM."** A repository is an access contract; an ORM is a mapping and entity-management technology. A repository can use ORM, JDBC, or another source.
2. **"A DAO is always one table."** A DAO is a way of encapsulating data operations; it can query multiple tables or serve a projection.
3. **"Spring Data JPA is Hibernate."** Spring Data JPA provides a repository abstraction; JPA is the specification; Hibernate may be the underlying provider.
4. **"If you use an ORM, you don't need to know SQL."** ORMs still generate SQL and can produce inefficient queries. You still need to understand joins, indexes, fetch plans, and transactions.
5. **"Every query must go through a domain repository."** Reporting queries or read models may fit a specialized DAO/query service better.
6. **"Every project must have repositories, DAOs, and an ORM."** Only add abstractions when they protect a boundary or genuinely reduce complexity.
7. **"A JPA entity is always a domain object."** They can be combined in simple applications, but the two roles have different goals and constraints.

## 11. How to Choose the Abstraction Level

When designing the data access layer, start from the caller and its needs:

1. If the caller needs to work with a business concept or aggregate, define a repository using the types and language of that model.
2. If the caller needs specific data queries, projections, or low-level storage operations, consider a DAO or query service.
3. Choose the underlying implementation technology based on requirements: Spring Data JPA/Hibernate for entity mapping and unit of work; JDBC or `JdbcTemplate` for controlled SQL; MyBatis or other tools where appropriate.
4. Place transactions at the use case boundary requiring consistency; ensure repositories/DAOs participate in the right transaction manager.
5. Test the contract on the caller side and test mappings/queries against the database on the adapter side.
6. Only separate interfaces, adapters, DAOs, and entities when the benefits for dependencies, performance, ownership, or changeability outweigh the cost of code and mapping.

For example, `CancelOrderService` can depend on `OrderRepository` to load and save the aggregate. `JpaOrderRepositoryAdapter` uses Spring Data JPA; Spring Data calls a JPA provider like Hibernate; Hibernate manages entities and generates SQL through the JDBC driver. A separate revenue report can use `OrderReportDao` returning projections from optimized SQL. In this structure, repository, DAO, and ORM perform distinct roles while collaborating to fulfill the responsibilities of the data access layer.
