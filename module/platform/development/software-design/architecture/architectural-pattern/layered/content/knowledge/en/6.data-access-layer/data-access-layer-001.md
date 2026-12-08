# Data Access Layer

## Retrieval, Persistence, and Data Conversion Responsibilities of the Data Access Layer

In the module `SOFTWARE_DESIGN_ARCHITECTURE_ARCHITECTURAL_PATTERN_LAYERED` — **Learning Software Organization with Layered Architecture** — the data access layer is responsible for communicating with where data is stored or provided. This layer translates the application's read/write requests into operations suited to a specific technology, receives the results, and converts the data into a form that the rest of the system can use.

The three core groups of work are **retrieval**, **persistence**, and **data conversion**. They often appear together inside an adapter or repository implementation, but need to be clearly understood to avoid letting business rules, HTTP formats, or database details leak into other layers.

This lesson uses a Java/Spring example with orders persisted via JPA. Class names and package organization are for illustration only; a project may use JDBC, jOOQ, MyBatis, MongoDB, files, or external data services.

## 1. Position of the Data Layer in the Architecture

The data layer usually sits on the outer side of the business logic. It knows how to communicate with a specific database or data source; the application layer uses contracts to request reads and writes. In an organization with dependency inversion, interfaces/ports are declared in the application or domain part, while adapters implementing the interfaces reside in infrastructure.

```text
Client
  |
  v
Presentation (HTTP / UI)
  |
  v
Application (orchestrates use cases)
  |                         ^
  | calls via port          | implements port
  v                         |
Domain                 Data Access Adapter
                              |
                              v
                       Database / Data Source
```

The diagram illustrates a common design choice: application depends on a persistence contract; the data adapter implements that contract and uses a storage technology. In classic layered architecture, the interface and implementation may be placed together in the data layer. Whichever approach is chosen, keep the dependency direction clear so the business logic is not coupled to JPA or a specific schema.

The data layer may include repository implementations, DAOs, ORM mappings, queries, connection configuration, and adapters for caches or data services. Not every project needs to split each responsibility into a separate module.

## 2. Data Retrieval Responsibility

**Data retrieval** means fetching data from a data store according to the requirements of a use case. This work includes determining how to find the data, executing queries, processing results, and providing data according to the published contract.

Common operations include:

- Finding a record or aggregate by identifier.
- Finding by criteria such as customer, status, time range, or transaction type.
- Returning paginated and sorted lists.
- Executing aggregate or projection queries for reporting screens.
- Handling cases such as not found, duplicate data, or results exceeding allowed limits.

For example, the view order details use case needs to look up an order by `OrderId`. The application layer expresses the need through the `OrderRepository` contract; the JPA adapter decides how to query using Spring Data JPA.

```java
// Contract used by the application service
public interface OrderRepository {
    Optional<Order> findById(OrderId id);
    void save(Order order);
}
```

```java
// Spring Data repository on the infrastructure side
interface SpringDataOrderRepository
        extends JpaRepository<OrderJpaEntity, UUID> {
}
```

The application layer does not need to know whether the query uses `findById`, SQL, indexes, or which table name. When complex criteria are needed, the adapter can use query methods, JPQL, Criteria API, or SQL depending on the technology. Contracts should express the application's needs, such as `findOpenOrdersForCustomer`, rather than exposing table structure like `selectRowsFromOrderTable`.

### List Queries and Read Data

Not every query should load the entire entity by default. For large lists, the data layer needs to support pagination, row limits, and deterministic sorting. For reports or screens that only need a few fields, a projection or read model can avoid loading the entire aggregate and reduce the amount of data transferred.

For example, an order history screen may only need the order ID, creation date, and total amount. A projection query can return `OrderSummary` instead of loading the full `Order` along with unnecessary associations. The read model should use data types belonging to the application contract, without letting `Page<OrderJpaEntity>` or a JPA proxy leak outside the adapter.

The data layer also needs to consider repeated queries causing N+1 issues, overly broad association loading, unpaginated queries, and holding lazy-loaded objects after a transaction ends. These are data execution concerns; the application layer specifies what data is needed for the use case, while the adapter chooses how to fetch it efficiently and in accordance with the contract.

## 3. Data Persistence Responsibility

**Data persistence** means writing changes to the data store and ensuring operations conform to the contract. With relational databases, this work may include creating, updating, deleting, flushing, and coordinating with the framework's transaction management mechanism.

For example, when `PlaceOrderService` finishes creating an order, it calls `OrderRepository.save(order)`. The data adapter converts the object into the appropriate storage form and invokes Spring Data JPA to write it.

```java
@Repository
class JpaOrderRepository implements OrderRepository {
    private final SpringDataOrderRepository jpaRepository;

    JpaOrderRepository(SpringDataOrderRepository jpaRepository) {
        this.jpaRepository = jpaRepository;
    }

    @Override
    public Optional<Order> findById(OrderId id) {
        return jpaRepository.findById(id.value())
            .map(OrderJpaEntity::toDomain);
    }

    @Override
    public void save(Order order) {
        jpaRepository.save(OrderJpaEntity.fromDomain(order));
    }
}
```

The snippet assumes `OrderJpaEntity` provides the corresponding mapping methods. In a real application, the adapter may also handle deletion, custom queries, constraint errors, and translating storage exceptions into meaningful contract errors.

### Who Is Responsible for Transactions?

A transaction is a technical mechanism that helps a group of data operations preserve atomicity and consistency within the scope supported by the data store. The application layer usually decides the **transaction boundary of a use case** because it knows which steps must succeed or fail together. In Spring, `@Transactional` is typically placed on the application service or an appropriate orchestration method; the repository/DAO executes operations within the active transaction.

Some Spring Data methods have their own default transaction configuration, but that does not replace deciding the boundary for the entire use case. If `PlaceOrderService` needs to read data, update an order, and write a related change in the same database, the transaction usually needs to span those operations. The exact configuration depends on the technology and the system's consistency model.

A database transaction does not automatically span an HTTP call to a payment gateway or a message sent to a broker. For workflows involving multiple systems, consider idempotency, retries, outbox, sagas, or compensating actions according to business requirements. Avoid holding a database transaction open for a long time while waiting on the network if a more suitable workflow can be designed.

## 4. Data Conversion Responsibility

The data source and the business model often have different shapes. The data layer is responsible for mapping between the storage representation and the data types required by the application's contracts. This work may include:

- Converting SQL columns and types to Java attributes, or vice versa.
- Converting foreign keys and table relationships into appropriate references or collections.
- Converting value types such as money, date/time, status, and identifiers.
- Converting data from a persistence entity to a domain model or read model.
- Handling differences between the current schema and the model exposed by the application.

### Persistence Entity and Domain Model

In a separated design, `OrderJpaEntity` is the model for the ORM, while `Order` is the domain model containing business rules. The adapter maps between the two:

```java
@Entity
@Table(name = "orders")
class OrderJpaEntity {
    @Id
    private UUID id;

    @Column(name = "customer_id", nullable = false)
    private UUID customerId;

    @Column(name = "total_amount", nullable = false)
    private BigDecimal totalAmount;

    @Column(name = "status", nullable = false)
    private String status;

    protected OrderJpaEntity() { }

    static OrderJpaEntity fromDomain(Order order) {
        OrderJpaEntity row = new OrderJpaEntity();
        row.id = order.id().value();
        row.customerId = order.customerId().value();
        row.totalAmount = order.total().amount();
        row.status = order.status().name();
        return row;
    }

    Order toDomain() {
        return Order.reconstitute(
            new OrderId(id),
            new CustomerId(customerId),
            Money.of(totalAmount),
            OrderStatus.valueOf(status)
        );
    }
}
```

The types `Order`, `OrderId`, `CustomerId`, `Money`, and `OrderStatus` are illustrative domain models. The `reconstitute` method represents restoring persisted state; restoration must preserve the domain model's invariants. The example omits constructors, getters, and mapping details to focus on the conversion boundary.

Separating the persistence entity from the domain model prevents schema, ORM annotations, and storage relationships from forcing changes onto the business model. In return, mappings must be maintained and many objects may need to be converted. For simple applications, the domain model can also serve as the JPA entity if that coupling is acceptable. This is an architectural choice based on complexity and change requirements, not a mandatory rule.

### Do Not Mix Different Types of DTOs

The following data types serve different boundaries:

| Data type | Purpose | Where it is typically used |
| --- | --- | --- |
| HTTP request/response DTO | Represents the communication contract with the client | Presentation/API |
| Command/query model | Represents the input or result of a use case | Application |
| Domain model | Represents business concepts and rules | Domain |
| Persistence entity/row | Represents storage structure and ORM mapping | Data access |

Do not return a JPA entity directly from a controller. Doing so can expose the schema, pull in lazy associations, cause circular references during serialization, or cause database changes to break the API. Likewise, do not let SQL rows or JPA proxies become the return type of an application service. Convert at the appropriate boundary.

## 5. Distinguishing Repository and DAO

**DAO (Data Access Object)** typically provides data access operations organized around a data source or group of queries. It may focus on SQL statements, tables, or stored procedures.

**Repository** is typically expressed as a collection of domain objects that can be retrieved and persisted by identifier or aggregate boundary. A repository hides how data is stored so the application works in the language of the domain or use case.

In practice, naming and implementation can overlap. Spring Data JPA uses repository interfaces and generates implementations; an adapter may call a DAO or a framework repository underneath. What matters is whether the public contract accurately expresses the caller's needs and whether the implementation hides storage details.

Avoid creating a generic repository with dozens of methods just because every entity has `save`, `delete`, and `findAll`. The contract should reflect the operations actually needed. For aggregates, avoid exposing methods that allow external callers to modify individual child tables directly if doing so could break aggregate invariants.

## 6. What the Data Layer Should Not Decide

The data layer can check technical errors and storage constraints, but it should not replace the domain or application layer in the following decisions:

- Do not decide business policies such as which customer is eligible for a refund or which order can be cancelled; it executes queries and persists state requested by the application/domain.
- Do not orchestrate an entire use case such as sending emails, calling payment, and then changing order status; that is the job of the application service or an appropriate application workflow.
- Do not format HTTP statuses, JSON responses, or user-facing messages; that is presentation's responsibility.
- Do not let the database schema become an API accessed directly by every layer.

For example, the adapter may report a `DuplicateKeyException` or a connection error. The application layer decides whether that error means a business conflict, can be retried, or must return a failure result. Translating technical exceptions into appropriate error types should be done at the adapter/application boundary according to the chosen contract; do not let JDBC or JPA details spread arbitrarily throughout the codebase.

## 7. Quality and Testing of the Data Layer

The data layer must ensure queries are correct, mappings preserve data semantics, and write operations conform to the contract. It can be tested at multiple levels:

- Unit tests for mappers: verify that converting between domain models and persistence entities preserves identifiers, money, statuses, and timestamps.
- Repository integration tests with an appropriate database: verify that queries, writes, associations, constraints, and pagination work correctly.
- Application service tests with fake repositories or mock ports: verify that use cases request the right operations and handle results appropriately.
- Performance tests for critical queries: check query counts, N+1 issues, pagination, and data volume.

When testing JPA, only use an alternative in-memory database in the test suite if its SQL behavior and dialect are compatible with the runtime environment. Certain bugs related to data types, constraints, locking, or queries only appear on the actual database engine. For critical flows, integration testing against the corresponding database type helps uncover discrepancies.

Useful questions when reviewing the data layer:

1. Does the query contract express the use case's needs without exposing tables or frameworks?
2. Does the adapter handle pagination, sorting, association loading, and result limits appropriately?
3. Does mapping preserve identifiers, monetary values, timestamps, statuses, and invariants when reconstituting domain objects?
4. Do transactions span the exact set of data operations that must be consistent?
5. Are technical errors translated across the boundary using a clear contract?
6. Are any JPA entities, lazy proxies, or driver types leaking into the API/application layer?

A well-designed data layer enables the application to read and write data accurately and efficiently while allowing technology changes with controlled impact. Clear boundaries also make each part easier to test: application focuses on orchestration, domain focuses on business rules, and the data adapter focuses on querying, persistence, and mapping.

## Self-Check

1. Why should an application service depend on a repository contract instead of directly creating an `EntityManager` or calling JDBC?
2. When should a list query return a projection/read model instead of loading the full domain aggregate?
3. What benefits does separating `OrderJpaEntity` from `Order` bring, and what costs does it add?
4. Why does `@Transactional` on a repository not always replace the transaction boundary of an application service?
5. What risks arise if a controller returns a JPA entity directly to the client?
