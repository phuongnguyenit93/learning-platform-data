# Repository Proxy, Dependency Injection, and Boundaries of Responsibility

## 1. Where Do Repositories Fit in Spring Data Cassandra?

In **Spring Data Cassandra**, developers typically declare a **repository interface** to interact with Apache Cassandra tables without writing an implementation class for every CRUD method. Spring Data creates a repository object at application startup, registers it as a **Spring bean**, and allows services to receive that bean via **dependency injection (DI)**.

Repositories reduce repetitive data-access boilerplate, yet they **do not alter Cassandra's distributed rules**. To query properly, the application still needs to know the partition key, clustering columns, CQL query capabilities, paging-state pagination, and required consistency. Thus, three questions should be understood together:

1. Who implements the repository interface and actually issues CQL?
2. How does Spring provide the repository instance to a service?
3. Where do the repository's boundaries of responsibility lie so business logic or distributed data orchestration is not misplaced into this layer?

```mermaid
flowchart TD
    H["HTTP request"] --> C["Controller<br/>HTTP, validation, response"]
    C --> S["Application Service<br/>use case, authorization, coordination"]
    S --> R["Repository interface"]
    R --> P["Repository proxy created by Spring Data"]
    P --> M["Spring Data Cassandra mapping / query execution"]
    M --> D["Cassandra Java Driver<br/>CqlSession"]
    D --> DB["Apache Cassandra<br/>CQL + partition"]
    S --> T["CassandraTemplate (when needed)"]
    T --> M
```

**Desired outcome:** Controllers are unaware of CQL; services do not manage connections themselves; repositories do not enforce business permissions or multi-table transactions. The data layer only executes queries designed to fit Cassandra.

## 2. How Is a Repository Proxy Created?

Consider the interface:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

In a properly configured Spring Data Cassandra application, Spring creates a **bean implementing this interface**. Services can call `findById`, `save`, and `deleteById` without writing a `class OrderByIdRepositoryImpl` for standard operations.

### 2.1. The Bean Creation Chain

Conceptual flow:

1. **Spring Boot or Spring Data configuration** enables Cassandra repository infrastructure and determines which packages to scan.
2. The infrastructure discovers matching repository interfaces, such as `OrderByIdRepository`.
3. The **repository factory** inspects the domain type (`OrderById`), ID type (`UUID`), mapping metadata, and the methods declared on the interface.
4. The factory creates a **repository proxy**. The proxy routes method calls to the corresponding implementation: basic CRUD operations, queries derived from method names, `@Query`, or custom repository fragments.
5. Spring registers that object as a bean and injects it into the constructor of services that use it.
6. When an actual call occurs, the repository infrastructure uses Spring Data mapping and the Cassandra Java Driver to execute CQL.

```mermaid
sequenceDiagram
    participant Boot as Spring container
    participant Factory as Repository factory
    participant Service as OrderQueryService
    participant Proxy as Repository proxy
    participant Driver as CqlSession
    participant Db as Cassandra
    Boot->>Factory: Scan and configure repository interfaces
    Factory-->>Boot: Repository bean/proxy
    Boot->>Service: Inject repository via constructor
    Service->>Proxy: findById(orderId)
    Proxy->>Driver: CQL with bound parameter
    Driver->>Db: Native protocol
    Db-->>Driver: Data row
    Driver-->>Proxy: Decoded result
    Proxy-->>Service: Optional<OrderById>
```

The diagram shows the **flow of responsibilities** only; inside the proxy there are also query strategies, mapping, and Spring Data execution components. You should not assume a specific concrete proxy class or a fixed CQL statement across all Spring Data versions.

### 2.2. A Proxy Is Neither an Entity Nor a Connection

- **Repository interface** describes the data-access API for an entity/table.
- **Repository proxy bean** is the object the application receives via DI; it is typically reused, not recreated per HTTP request.
- **Entity** is a value mapped to a CQL row, not the owner of a connection lifecycle.
- **`CqlSession`** belongs to the Java Driver and manages metadata, connections, prepared statements, and request routing. Never create a new session inside individual repository methods.
- **`CassandraTemplate`** is a data API at a lower level than repositories, also built on Cassandra mapping/session infrastructure; it is not a separate database.

A Spring Data repository is not a remote HTTP proxy or REST client. It is an **in-process Java proxy** coordinating Cassandra access through the driver.

## 3. Constructor-Based Dependency Injection

**Dependency injection** means a service only declares the dependencies it needs, while the Spring container takes responsibility for supplying appropriate beans. This keeps the service decoupled from how the repository is instantiated.

### 3.1. Minimal Configuration Example

Maven dependency when using Spring Boot:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra</artifactId>
</dependency>
```

You do not need to specify separate Spring Data Cassandra or Java Driver versions when using the proper Spring Boot BOM. Basic connection properties, with a local Cassandra example:

```yaml
spring:
  cassandra:
    contact-points: 127.0.0.1:9042
    local-datacenter: datacenter1
    keyspace-name: shop_app
    schema-action: none
```

`shop_app` must exist; `datacenter1` must match the actual DC name. The configuration above is only a local example and does not create tables automatically. For production, authentication, TLS, replication, consistency, and reachable nodes must be configured according to the real environment.

Example package layout:

```text
com.example.shop
├── ShopApplication.java
├── api
│   └── OrderController.java
├── application
│   └── OrderQueryService.java
└── persistence
    ├── OrderById.java
    └── OrderByIdRepository.java
```

If the `@SpringBootApplication` configuration class resides in `com.example.shop`, Spring Boot typically finds components and repositories in subpackages when Cassandra auto-configuration is active. If repositories are placed outside the scan scope or the application uses manual configuration, you may need to specify scope via `@EnableCassandraRepositories` and corresponding entity scanning. Do not add redundant scanning annotations when default configuration already covers them.

### 3.2. Inject Repositories into Services; Do Not Instantiate Them Yourself

```java
import java.util.Optional;
import java.util.UUID;

import org.springframework.stereotype.Service;

@Service
public class OrderQueryService {

    private final OrderByIdRepository orders;

    public OrderQueryService(OrderByIdRepository orders) {
        this.orders = orders;
    }

    public Optional<OrderById> findById(UUID orderId) {
        return orders.findById(orderId);
    }
}
```

With a single constructor, modern Spring versions do not require `@Autowired` on the constructor. This approach helps in three ways:

1. **Explicit dependencies:** Looking at the constructor tells you which repositories the service needs.
2. **Harder to construct with missing dependencies:** Dependencies are supplied when Spring creates the bean, and fields can remain `final`.
3. **Easier unit testing:** Instantiate the service with a fake/mock repository without spinning up a Cassandra cluster just to test business rules.

**Do not do this:**

```java
// Conceptually wrong: a repository is normally an interface,
// not an object to instantiate with new in business code.
// OrderByIdRepository orders = new OrderByIdRepository();
```

Similarly, avoid creating a `CqlSession` per request or inside a service to "bypass" DI. Doing so easily makes consistency, security, codecs, metrics, and connection lifecycles inconsistent.

### 3.3. Controllers Only Forward Requests to Services

```java
import java.math.BigDecimal;
import java.util.UUID;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

record OrderResponse(UUID orderId, String status, BigDecimal totalAmount) {
}

@RestController
@RequestMapping("/orders")
public class OrderController {

    private final OrderQueryService service;

    public OrderController(OrderQueryService service) {
        this.service = service;
    }

    @GetMapping("/{orderId}")
    public ResponseEntity<OrderResponse> getById(
            @PathVariable UUID orderId) {
        return service.findById(orderId)
                .map(order -> ResponseEntity.ok(new OrderResponse(
                    order.getOrderId(),
                    order.getStatus(),
                    order.getTotalAmount()
                )))
                .orElseGet(() -> ResponseEntity.notFound().build());
    }
}
```

This is a minimal read path without authentication/authorization. In a real application, the service must verify **whether the caller is permitted to view the order**; do not treat hard-to-guess UUIDs as a security control. Returning a DTO such as `OrderResponse` rather than exposing the entity directly decouples the HTTP contract from the storage structure.

**Define a one-way dependency direction:** `Controller → Service → Repository`. Never let a repository call back into a controller, do not pass `ResponseEntity` or HTTP details into a repository, and do not make the controller responsible for duplicating data across multiple tables.

## 4. Complete Example from CQL to Entity and Repository

First, define a table for the **direct lookup path by order ID**:

```sql
-- Use replication factor 1 only for a single-node learning environment.
CREATE KEYSPACE IF NOT EXISTS shop_app
WITH replication = {
    'class': 'SimpleStrategy',
    'replication_factor': 1
};

CREATE TABLE IF NOT EXISTS shop_app.orders_by_id (
    order_id uuid PRIMARY KEY,
    customer_id uuid,
    created_at timestamp,
    status text,
    total_amount decimal
);
```

Corresponding entity class:

```java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderById {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("customer_id")
    private UUID customerId;

    @Column("created_at")
    private Instant createdAt;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    protected OrderById() {
    }

    public OrderById(UUID orderId, UUID customerId, Instant createdAt,
                     String status, BigDecimal totalAmount) {
        this.orderId = orderId;
        this.customerId = customerId;
        this.createdAt = createdAt;
        this.status = status;
        this.totalAmount = totalAmount;
    }

    public UUID getOrderId() {
        return orderId;
    }

    public UUID getCustomerId() {
        return customerId;
    }

    public Instant getCreatedAt() {
        return createdAt;
    }

    public String getStatus() {
        return status;
    }

    public BigDecimal getTotalAmount() {
        return totalAmount;
    }
}
```

The repository uses `UUID` as its ID type because `@PrimaryKey` is on a `UUID` field:

```java
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;

public interface OrderByIdRepository
        extends CassandraRepository<OrderById, UUID> {
}
```

**Key point:** `findById(orderId)` fits `orders_by_id` because `order_id` is the partition key. However, `findAll()` on a large table can scan a wide range of data, and `count()` should not be assumed cheap by default. The convenience of CRUD methods does not exempt Cassandra queries from their execution cost.

### Why Can't One Repository Serve Every Screen?

If the UI needs to display **a customer's 20 latest orders by day**, the `orders_by_id` lookup table does not support that query efficiently because its partition key is not customer and time.

Design an additional read model:

```sql
CREATE TABLE IF NOT EXISTS shop_app.orders_by_customer_day (
    customer_id uuid,
    day_bucket date,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (created_at DESC, order_id ASC);
```

In this table, `(customer_id, day_bucket)` is the partition key, while `created_at` and `order_id` are clustering columns. A second repository represents **a separate read path** and uses the corresponding entity/key:

```java
import java.io.Serializable;
import java.time.Instant;
import java.time.LocalDate;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class OrderByCustomerDayKey implements Serializable {

    @PrimaryKeyColumn(name = "customer_id", ordinal = 0,
        type = PrimaryKeyType.PARTITIONED)
    private UUID customerId;

    @PrimaryKeyColumn(name = "day_bucket", ordinal = 1,
        type = PrimaryKeyType.PARTITIONED)
    private LocalDate dayBucket;

    @PrimaryKeyColumn(name = "created_at", ordinal = 2,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.DESCENDING)
    private Instant createdAt;

    @PrimaryKeyColumn(name = "order_id", ordinal = 3,
        type = PrimaryKeyType.CLUSTERED, ordering = Ordering.ASCENDING)
    private UUID orderId;

    // Example focused on annotations: add no-arg constructor,
    // getters/setters, equals(), and hashCode() over the full key.
}
```

```java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_day")
public class OrderByCustomerDay {

    @PrimaryKey
    private OrderByCustomerDayKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    // Add constructors and accessors per project conventions.
}
```

Repository for a bounded list within **a single partition**:

```java
import java.time.LocalDate;
import java.util.List;
import java.util.UUID;

import org.springframework.data.cassandra.repository.CassandraRepository;
import org.springframework.data.cassandra.repository.Query;

public interface OrderByCustomerDayRepository
        extends CassandraRepository<OrderByCustomerDay, OrderByCustomerDayKey> {

    @Query("""
        SELECT * FROM orders_by_customer_day
        WHERE customer_id = ?0
          AND day_bucket = ?1
        LIMIT 20
        """)
    List<OrderByCustomerDay> findLatestTwenty(
            UUID customerId, LocalDate dayBucket);
}
```

The snippet above is a **mapping illustration**: the key and entity classes need full constructors and accessors to run as a standalone application. `LIMIT 20` only caps results within a single partition; if the API must traverse history across multiple days, the service needs to orchestrate queries across buckets, sort/merge, and manage API-level cursors.

## 5. How Does the Repository Proxy Handle Methods?

Not every repository method is implemented in the same way.

| Method Type | Example | Implementation or Handling Source |
| --- | --- | --- |
| Built-in CRUD | `findById(id)`, `save(entity)`, `deleteById(id)` | Spring Data Cassandra repository infrastructure |
| Derived from name (*query derivation*) | `findByStatus(String status)` | Spring Data parses the name and metadata to generate a query; **does not guarantee valid/efficient CQL** |
| Explicit CQL declaration | `@Query("SELECT ... WHERE ...")` | Spring Data binds parameters, executes CQL, and maps results |
| Specialized custom methods | Custom repository fragment | Application-implemented code; composed into the proxy by repository infrastructure |
| Lower-level access than repository | `CassandraTemplate`, `CqlSession` | Called from a service or dedicated adapter by design |

### 5.1. Query Derivation Does Not Bypass CQL Constraints

In a relational database, a method named `findByStatus("PAID")` might be expected to work via an index or SQL optimizer. In Cassandra, if a table has `PRIMARY KEY ((customer_id, day_bucket), created_at, order_id)` and `status` is a regular column, querying solely by `status` **does not match the primary access path**.

```java
// Do not add arbitrarily when the table has no access path by status:
// List<OrderByCustomerDay> findByStatus(String status);
```

Even though Spring Data can derive a query from the method name, Cassandra still enforces `WHERE` restrictions, partition keys, clustering keys, and declared indexes. The result can be a query error, or a broad and resource-intensive scan. `ALLOW FILTERING` is not a general-purpose solution.

**Start from valid CQL and query boundaries**, then choose how to express it as a repository method. When a new filter becomes a critical use case, evaluate another read table such as `orders_by_customer_status_day`, the write amplification cost, and synchronization rules when status changes.

### 5.2. `@Query` Makes the Read Path Explicit

```java
@Query("""
    SELECT * FROM orders_by_customer_day
    WHERE customer_id = ?0 AND day_bucket = ?1
    LIMIT 20
    """)
List<OrderByCustomerDay> findLatestTwenty(
        UUID customerId, LocalDate dayBucket);
```

The placeholders `?0`, `?1` are bound by Spring Data to the method arguments; avoid concatenating raw HTTP input into CQL strings. Explicit queries are helpful when you want code readers to immediately see the required partition key and result limit.

Still, `@Query` **does not validate latency, select an appropriate consistency level, or create tables**. For complex CQL statements or numerous driver options, consider `CassandraTemplate` or the `CqlSession` API inside an adapter instead of creating long, hard-to-maintain repository methods.

## 6. Boundaries of Responsibility: Who Is Responsible for What?

A maintainable architecture divides responsibilities as follows:

| Layer | Should Be Responsible For | Should Not Contain |
| --- | --- | --- |
| Controller / API | Parsing parameters, validating HTTP input, invoking use cases, mapping DTOs/status codes | CQL, `CqlSession`, multi-partition sorting logic |
| Application service | Business rules, read/write authorization, idempotency, coordinating multiple repositories, fallback decisions | Opening sessions per request, CQL codec/binding details |
| Repository | Data access by table and partition key; querying, mapping, CRUD | Cross-aggregate business rules, inspecting HTTP headers |
| `CassandraTemplate` / adapter | Controlled dynamic CQL, specialized queries, lower-level mapping than repository | Returning `ResponseEntity` or deciding who may view an order |
| Cassandra Java Driver | Sessions, connections, native protocol, prepared statement execution, paging state, request options | Deciding business transactions or tenant authorization |
| Cassandra schema | Keyspace/replication, query-driven tables, keys, clustering, TTL | Business validation or HTTP orchestration |

The tricky part in Cassandra is that **a single business concept often has multiple data copies**, each dedicated to one read path. For example, when creating an order:

```text
OrderCommandService
    ├── validate request + authorize customer
    ├── generate stable orderId / idempotency key
    ├── write orders_by_id
    ├── write orders_by_customer_day
    ├── handle retry and partial failures
    └── return API result
```

**The service or a dedicated application layer** must govern write ordering, idempotency, retries, reconciliation, and read-after-write expectations. Each repository only knows the table/data path it serves. A `save` through one repository does not automatically synchronize all remaining read models.

### 6.1. `@Transactional` Does Not Turn Cassandra into a Relational Database

You cannot assume:

```java
// Do not assume this has ACID properties across two Cassandra tables.
// @Transactional
// void createOrder(...) {
//     orderByIdRepository.save(...);
//     orderByCustomerDayRepository.save(...);
// }
```

Behaves as an ACID transaction like Spring Data JPA. Cassandra does not provide multi-table relational transactions in that manner; `@Transactional` is only meaningful when an appropriate `PlatformTransactionManager` actually manages the invoked operations, and it does not establish atomic guarantees across multiple Cassandra read models.

Cassandra offers batch writes and lightweight transactions within distinct scopes, yet **batches are not a general speedup mechanism** and do not replace idempotency/reconciliation design when duplicating data. If business rules require strict invariants across multiple datasets, design the architecture accordingly rather than simply adding an annotation to a service.

### 6.2. Handling Errors at the Right Layer

- Repositories/drivers can throw data-access exceptions, timeouts, or CQL errors. Spring Data infrastructure typically translates supported exceptions into Spring's data-access exception hierarchy.
- Services classify errors into policy-based retryable failures, business errors, or alertable failures; never retry indefinitely.
- Controllers translate handled results or exceptions into appropriate HTTP responses. Avoid exposing stack traces, contact points, or credentials directly to clients.

A timed-out request **does not always prove the write completely failed**. If a service retries order creation, it must use a stable ID and idempotency mechanisms so it does not unintentionally create another business record.

## 7. How Does Dependency Injection Help Testing?

### 7.1. Unit Testing Services: No Cassandra Needed

If a service receives `OrderByIdRepository` via its constructor, you can substitute a mock to test orchestration or business decisions alone:

```java
import static org.junit.jupiter.api.Assertions.assertTrue;
import static org.mockito.Mockito.when;

import java.util.Optional;
import java.util.UUID;

import org.junit.jupiter.api.Test;
import org.mockito.Mockito;

class OrderQueryServiceTest {

    @Test
    void returnsEmptyWhenOrderDoesNotExist() {
        OrderByIdRepository repo =
                Mockito.mock(OrderByIdRepository.class);
        OrderQueryService service = new OrderQueryService(repo);

        UUID id = UUID.randomUUID();
        when(repo.findById(id)).thenReturn(Optional.empty());

        assertTrue(service.findById(id).isEmpty());
    }
}
```

This test verifies that the service invokes its dependency properly, **not that the CQL is valid or the Cassandra mapping is correct**. When a service contains multiple business steps, unit tests checking processing order, idempotency, or error-handling behavior on dependency failures are far more valuable than testing a simple pass-through method.

### 7.2. Integration Testing Repositories: Requires a Real Cassandra

To verify the proxy, bean wiring, mapping, and queries, you need a Cassandra test instance (or a representative test cluster) with **properly created keyspace and schema**:

1. Boot the Spring context with the Spring Data Cassandra starter and configure contact points, local DC, and keyspace.
2. Verify that the repository interface is registered as a bean and the service receives the dependency.
3. Insert an `OrderById` with a fixed UUID, read it back via `findById`, and assert field values.
4. For the customer/day table, write two orders in the same partition with different clustering keys; call `findLatestTwenty` and verify ordering.
5. Test missing keys, null entities/missing keys, and network errors or timeouts within the capabilities of the test environment.
6. For multi-bucket APIs, test paging state, cursors, concurrent updates, and query cost.

Testcontainers can help launch Cassandra for integration tests; match dependencies, image versions, and schema creation approaches with your actual Spring Boot/Java Driver setup. Never treat unit tests with mocks as proof that a repository query is accepted by Cassandra.

### 7.3. Risk of Over-Mocking

Avoid mocking every method of `CqlSession`, session builders, codecs, `CassandraTemplate`, and proxies just to claim a query returns the right data. When testing persistence infrastructure, integration tests against Cassandra are far more reliable. Mocks are especially useful **at the service boundary** for testing business decisions, not as a replacement for testing against a real schema.

## 8. Pagination, Consistency, and Performance: Repositories Do Not Replace Application Design

### 8.1. Using the Right Paging Mechanism

Repositories can support paginated results such as `Slice`, depending on the method and Spring Data Cassandra API used. However, Cassandra does not offer cheap offset paging like many relational databases; paging state is bound to a **specific query and execution parameters**.

For the endpoint:

```http
GET /customers/{customerId}/orders?day=2026-11-25&limit=20&cursor=...
```

The service should:

- Require `customerId` and `day` to identify the partition.
- Bound the page size and traversable time range.
- Wrap the paging state into an opaque cursor, verifying it belongs to the right customer, day, filter, and permissions.
- Return `nextCursor` rather than promising `totalPages` or random offset access if doing so requires counting/scanning large datasets.
- When traversing multiple days, manage cursors at the service layer across **multiple partitions**, without assuming a single paging state can scan the entire history.

### 8.2. Consistency Levels Belong to Data-Access Policy

The Java Driver/Cassandra supports multiple consistency levels, such as `LOCAL_ONE`, `LOCAL_QUORUM`, and per-request overrides when needed. Specific choices depend on replication factor, topology, fault tolerance, and business requirements.

Do not assume that using a default repository means operations always "read the latest data", nor assume changing consistency alone suffices to keep two denormalized tables consistent at all times. Services must clearly express read-after-write contracts and synchronization workflows between tables.

### 8.3. Convenient Methods That Can Be Dangerous at Scale

| Method or Pattern | Risk on Large Tables | Better Alternative |
| --- | --- | --- |
| `findAll()` on a large event table | Reads vast numbers of partitions and rows | Query by partition key with bounded limits |
| `count()` to return `totalPages` | Counts large volumes of data; not necessarily cheap | `Slice`/cursor indicating whether more data exists |
| `deleteAll()` for business operations | Overly broad deletion scope, tombstones/operational cost | Delete by specific keys, planned retention/TTL |
| Derived queries on regular columns only | Mismatch with CQL schema; may error or scan broadly | Query-driven read tables or benchmarked indexes |
| Reading a customer with millions of orders in one partition | Hot partition, high p99 latency, partition growth | Time bucketing if workload requires |
| Raising timeouts to fix slow queries | Masks bottlenecks and builds up queued load | Measure CQL, partitions, fan-out, tombstones, and p95/p99 |

**Repositories are tools for expressing data access**, not automatic optimizers for Cassandra. Repositories, `CassandraTemplate`, and direct CQL all require the same query-driven table design discipline.

## 9. Common Mistakes with Proxies and DI

| Symptom | Possible Cause | What to Check |
| --- | --- | --- |
| `No qualifying bean of type OrderByIdRepository` | Missing starter, repository outside scan package, or repositories not enabled | Check dependencies, root package, auto-configuration, `@EnableCassandraRepositories` if manual |
| Creating a repository with `new` fails | Repository is an interface; bean is generated by Spring Data factory | Inject via constructor |
| Service injects repository but session initialization fails | Wrong contact points, local DC, keyspace, auth, TLS | Check `spring.cassandra.*` config and cluster |
| Entity maps to wrong table or ID | `@Table`/`@PrimaryKey` does not match CQL | Compare against actual schema, types, and generic ID |
| Derived query fails despite valid method name | Missing partition key or filtering on unsupported column | Write/verify key-based CQL, design a read model |
| Mock unit tests pass, integration query fails | Mocks do not execute real CQL | Add integration tests with Cassandra |
| Assuming `save` is "insert if not exists" | Cassandra uses upsert by primary key | Use business preconditions and LWT when required |
| Assuming `@Transactional` spans multiple tables | No ACID transactions across read models | Design idempotency, retries, reconciliation |
| Controllers call repositories directly everywhere | Authorization, DTOs, use cases become scattered | Move to application services and set clear boundaries |
| Creating a `CqlSession` per request | Connection overhead, hard to manage resources/config | Reuse the container-managed session |

## 10. Design Workflow and Checklist

For a new endpoint, you can follow this process:

1. **Define the use case:** who calls it, what filtering/sorting/paging is needed, and what latency is acceptable.
2. **Design CQL first:** determine the partition key and clustering columns; verify key-based queries have a well-defined scope.
3. **Create schema-aligned entities:** `@Table`, `@PrimaryKey`, `@PrimaryKeyClass` for composite keys, accurate data types and column names.
4. **Define repository interfaces:** accurate entity/ID generics, exposing only query methods actually supported by the table.
5. **Inject into services via constructors:** services own use cases, authorization, read-model replication, and error handling.
6. **Controllers translate inputs into business requests:** do not let the HTTP layer build queries, manage raw paging states, or touch the driver.
7. **Test the two layers separately:** unit test services with mocks; integration test repositories/proxies/queries against Cassandra.
8. **Measure under realistic load:** p95/p99 latency, partitions touched, paging behavior, tombstones, hot keys, and write amplification.

### Practical Exercises

**Exercise 1 — Proxy:** Create `BookRepository extends CassandraRepository<Book, UUID>` without writing `BookRepositoryImpl`. Explain who creates the runtime implementation object, how Spring registers the bean, and why a service can receive it via constructor injection.

**Exercise 2 — Mismatched Read Path:** Table `orders_by_customer_day` has primary key `((customer_id, day_bucket), created_at, order_id)`. Someone adds `findByStatus("PAID")` to the repository. Analyze why a valid Java method name is not enough for CQL to be valid or fast, and propose an alternative schema/endpoint.

**Exercise 3 — Responsibility Split:** An order-creation API must write to both `orders_by_id` and `orders_by_customer_day`. Design repository interfaces for each table, an application service responsible for idempotency/retries, and a controller returning a DTO. Explain why this workflow should not belong to a single repository or simply have `@Transactional` added.

**Exercise 4 — Testing:** Write a service unit test using a mock repository and an integration test with real Cassandra to verify a `@Query` query and composite-key mapping. State clearly which bugs each test catches and which ones it misses.

**Exercise 5 — Paging:** An endpoint needs to display a customer's 20 latest orders, traversing across multiple days. Explain why `findAll()` followed by `stream().filter(...)` is a poor choice; propose a cursor API, bucket bounding rules, and how to measure partitions/requests touched.

### Self-Check Questions

1. Who creates a repository proxy and how does it differ from an entity or `CqlSession`?
2. Why is constructor injection preferable to a service instantiating its own repository?
3. When should `@Query` be declared, and when is query derivation acceptable?
4. Why can Spring Data generate a repository method while Cassandra still rejects the query?
5. Which layer should own idempotency logic and synchronization between two denormalized tables?
6. Why does `@Transactional` not turn two Cassandra repository operations into a relational transaction?
7. How do service unit tests with mocks differ from repository integration tests with Cassandra?
8. Why do `findAll()`, `count()`, and offset-based paging require caution on large Cassandra datasets?

## Conclusion

A Spring Data Cassandra **repository proxy** is a bean generated by the Spring Data infrastructure from an interface; **dependency injection** lets services consume that bean without managing implementations or connections themselves. Repositories are responsible for expressing **CQL-compatible data access paths**, whereas services are responsible for **use cases, authorization, coordinating multiple read models, idempotency, and error handling**. Controllers should only manage HTTP communication, and `CassandraTemplate`/the Java Driver are used when lower-level query control is needed. Regardless of the tool chosen, partition keys, clustering columns, consistency, paging, and performance metrics still govern the real-world quality of a distributed Cassandra system.
