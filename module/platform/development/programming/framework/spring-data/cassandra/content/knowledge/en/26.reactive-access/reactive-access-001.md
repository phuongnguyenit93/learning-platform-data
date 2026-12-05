# ReactiveCassandraRepository and ReactiveCassandraTemplate

## Learning Objectives

After this lesson, you will be able to:

- Explain **reactive access** in Spring Data Cassandra: using Reactor `Mono` / `Flux` and an asynchronous driver to perform data access in a non-blocking I/O model.
- Distinguish the roles of **`ReactiveCassandraRepository`** and **`ReactiveCassandraTemplate`** / `ReactiveCassandraOperations`; know when to use derived queries, `@Query`, or dynamic queries.
- Build `@Table` and `@PrimaryKey` entities and reactive repositories to read/write Cassandra records; understand the execution chain from Spring WebFlux -> service -> repository/template -> Cassandra Java Driver.
- Properly use `Mono<T>`, `Flux<T>`, `Mono<Void>`, `flatMap`, `concatMap`, `switchIfEmpty`, and `onErrorResume`; distinguish **publisher assembly** from **subscription for execution**.
- Avoid blocking the event loop with `block()`, `Thread.sleep`, or synchronous API calls inside a reactive chain; know when and how to isolate unavoidable blocking work.
- Design queries **with a complete partition key**, bounding data with CQL `LIMIT`, clustering order, and time buckets; do not assume reactive fixes `ALLOW FILTERING` or a flawed table design.
- Understand **backpressure, fetch size, paging state**, and the impact of `collectList()`, `take()`, and `limitRate()` on load and memory; do not confuse reactive streaming with random page access.
- Configure request consistency, deadlines, retry/idempotency, and error observability at the Spring Data/Java Driver boundary in accordance with Cassandra semantics.
- Write WebFlux endpoints, test with `StepVerifier` and integration tests against real Cassandra; monitor p95/p99, pool/in-flight, hot partitions, cancellation, and load.
- Distinguish the guarantees of reactive programming from **transactions/CAS/LWT**, and do not assume repeated subscriptions or `retryWhen` are safe for all writes.

This lesson belongs to the **Reactive Access** chapter (`menuLevel1`) in **SPRING_DATA_CASSANDRA**. The module covers accessing Apache Cassandra with Spring Data Cassandra, entity mapping, repositories, `CassandraTemplate`, and CQL; query-driven table design, partition keys, consistency, paging, and performance in a distributed data model. In this lesson, the focus is on the two reactive interfaces at the data access layer: `ReactiveCassandraRepository` and `ReactiveCassandraTemplate`. They add the ability to orchestrate non-blocking streams, **without changing Cassandra's query rules**.

> **Key takeaway:** `ReactiveCassandraRepository` lets you declare CRUD and query methods; `ReactiveCassandraTemplate` gives you finer control over queries and flexible mapping. Both can return `Mono`/`Flux` and perform non-blocking I/O, but **a query is only efficient when the schema, partition key, and request options are right**. Reactive also **does not mean** multi-table transactions, exactly-once execution, or free full-table scans.

## 1. What problem does reactive access solve?

Suppose an HTTP API must read an order from Cassandra. With a synchronous style, a request thread can be held while waiting for I/O:

~~~text
HTTP request thread
  -> call synchronous repository
  -> wait for Cassandra to return results
  -> convert row to JSON
  -> return response
~~~

When thousands of requests wait on the network simultaneously, the number of occupied threads and context-switching overhead can grow. With the reactive model, you describe the data pipeline as a `Publisher`, and the runtime subscribes to receive results asynchronously:

~~~mermaid
flowchart TD
    A["HTTP request - Spring WebFlux"] --> B["Service returns Mono/Flux"]
    B --> C{"Access path?"}
    C --> D["ReactiveCassandraRepository"]
    C --> E["ReactiveCassandraTemplate"]
    D --> F["Cassandra Java Driver async/reactive"]
    E --> F
    F --> G["Cassandra cluster: partition/replicas"]
    G --> H["onNext / onComplete / onError"]
    H --> I["WebFlux encodes and sends response"]
~~~

Key points to note:

- **Non-blocking I/O:** requests do not need to hold a thread waiting on Cassandra for the entire network round-trip.
- **Asynchronous signals:** data arrives via `onNext`, completion via `onComplete`, and failures via `onError`.
- **Composition:** multiple operations can be composed using `flatMap`, `zipWhen`, and `concatMap`, though you must understand their cost and concurrency.
- **Backpressure:** downstream can request an appropriate amount of data via `request(n)`; actual resource efficiency depends on driver/page fetches as well as application code.
- **Cancellation:** downstream can cancel a subscription, but cancellation does not guarantee that a mutation already sent to Cassandra will be rolled back.
- **Cold publishers:** many queries are built lazily; subscribing triggers I/O, and subscribing again may re-execute the query.

You should not claim that reactive is **always** faster than blocking. It helps manage concurrency, resource usage, and pipelines better for suitable workloads; the latency of a single Cassandra query is still governed by schema, replicas, network latency, data volume, and load.

### 1.1. Quick comparison table

| Perspective | Synchronous | Reactive |
| --- | --- | --- |
| Single-item response unit | `T` or `Optional<T>` | `Mono<T>` |
| Multiple rows | `List<T>`, `Iterable<T>`, `Slice<T>` | `Flux<T>` |
| Waiting on I/O | May block the caller thread | Core reactive access does not need to block waiting on I/O |
| Errors | Throw exception | `onError` signal |
| Execution timing | Usually when the method is called | Usually when a subscriber subscribes |
| Composing operations | Sequential statements | Reactor operators with controlled concurrency |
| Cassandra constraints | Must still obey CQL | **Must still obey CQL** |
| Transactional guarantees | Depends on Cassandra and design | **Do not automatically increase** just by using Flux/Mono |

### 1.2. When is reactive useful?

- APIs with many concurrent I/O-bound requests calling Cassandra.
- Streaming or processing lists incrementally without holding the entire result in RAM.
- Composing queries with other sources that also support reactive streams.
- Controlling concurrency, timeouts, cancellation, and metrics under load.
- Services already using Spring WebFlux and Reactor end-to-end.

If an application only runs small synchronous batch jobs, or all dependencies in the workflow are blocking, switching to reactive may increase complexity without practical benefit. You need before/after measurements and to account for operational readiness.

## 2. Reactor Mono and Flux in Spring Data Cassandra

`Mono<T>` emits **0 or 1 element** and then completes (or emits an error). `Flux<T>` emits **0 to many elements**.

~~~java
import reactor.core.publisher.Mono;
import reactor.core.publisher.Flux;

Mono<String> one = Mono.just("P001");
Mono<String> empty = Mono.empty();

Flux<Integer> several = Flux.just(1, 2, 3);
Flux<Integer> none = Flux.empty();
~~~

The publishers above only use in-memory data. When a Spring Data Cassandra method returns `Mono<Product>` or `Flux<Order>`, the signals originate from a **Cassandra query** composed through Reactor. That is where you must control the query, resources, and subscription.

### 2.1. What signals does a reactive stream consist of?

~~~mermaid
sequenceDiagram
    participant S as Subscriber
    participant P as Flux/Mono
    participant D as Reactive Cassandra Driver
    S->>P: subscribe()
    P-->>S: onSubscribe(subscription)
    S->>P: request(n)
    P->>D: Start/fetch query
    D-->>P: Rows / result
    P-->>S: onNext(value)
    P-->>S: onComplete()
~~~

If the query fails, the publisher emits `onError(Throwable)` instead of completing with `onComplete()`.

Missing data is not necessarily an error:

- `Mono.empty()` can mean no row was found for the ID.
- `Flux.empty()` can mean no rows matched the criteria.
- `onError` means the query or pipeline encountered a failure and should not automatically be turned into "not found" unless the business contract allows it.

### 2.2. Cold publishers and repeated subscriptions

~~~java
Mono<ProductById> lookup = repository.findById(productId);

// At this point there is usually only a query description, no I/O executed yet.
lookup.subscribe(product -> log.debug("subscriber A {}", product.getId()));
lookup.subscribe(product -> log.debug("subscriber B {}", product.getId()));
~~~

When a cold publisher is subscribed to twice, it usually **executes twice**; therefore, do not call `subscribe()` twice just "to be sure." Reactor provides `cache()`, `share()`, and multicasting operators with specific semantics, but using them for queries over changing data can cause stale data or make resource management harder.

**Especially for writes:** if `repository.save(entity)` or a similar mutation is subscribed to twice, the operation may execute twice. For counter increments, TTLs, appends, or business side effects, the consequences can be significant. Reactive does not automatically make writes idempotent.

### 2.3. Who is the final subscriber?

In Spring WebFlux, if a controller returns `Mono<ResponseEntity<T>>` or `Flux<T>`, **WebFlux is the subscriber**. Services and repositories should **return the publisher** and let the framework manage the request lifecycle.

~~~java
// Correct: return the publisher so WebFlux subscribes.
@GetMapping("/products/{id}")
public Mono<ProductById> find(@PathVariable UUID id) {
    return productService.findById(id);
}
~~~

Do not do this:

~~~java
// Wrong: manual subscribe returns the response before the query finishes.
@GetMapping("/products/{id}")
public Mono<Void> broken(@PathVariable UUID id) {
    productService.findById(id)
        .subscribe(product -> log.info("Found {}", product));
    return Mono.empty();
}
~~~

This anti-pattern makes errors, cancellation, lifecycle, and tracing hard to control; the HTTP request can finish before the side task completes.

## 3. Setting up the project and connecting to Cassandra

With a Spring Boot version compatible with Spring Data Cassandra, the reactive dependencies are:

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-data-cassandra-reactive</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
~~~

For Gradle, the corresponding dependency names are:

~~~groovy
implementation "org.springframework.boot:spring-boot-starter-data-cassandra-reactive"
implementation "org.springframework.boot:spring-boot-starter-webflux"
~~~

The Spring Boot, Spring Data, Reactor, and Java Driver versions must be compatible with the BOM. Do not force a driver version different from the BOM just to get a new method. This is especially important when the driver has changes in reactive APIs, codecs, or execution profiles.

### 3.1. Example configuration

~~~yaml
spring:
  cassandra:
    contact-points: localhost:9042
    keyspace-name: shop
    local-datacenter: datacenter1
    schema-action: none
~~~

`localhost:9042` and `datacenter1` are illustrative values for a learning environment; replace them with real contact points/DC or test cluster settings. `schema-action: none` reflects the practice of managing CQL schemas through controlled migrations.

A Cassandra cluster needs:

- Keyspace and replication matching the topology.
- Appropriate tables/indexes for the queries.
- Network/TLS/auth for production deployments.
- Least-privilege access permissions for the service.
- A driver session managed by Spring, not recreated per request.
- Tested timeout, consistency, retry/speculative execution, and metrics settings.

### 3.2. What does Spring Boot auto-configure?

With matching dependencies and properties, Spring Boot can auto-configure `CqlSession`, mapping/converter infrastructure, and `ReactiveCassandraTemplate` / reactive repository beans. Specific APIs and annotations depend on the Boot/Spring Data version.

If the project does not use auto-configuration, reactive repository configuration can be declared with the appropriate annotation such as `@EnableReactiveCassandraRepositories` along with the required Cassandra beans. **Do not mix both approaches without control** because that can create duplicate repository registrations or sessions.

### 3.3. There is no separate "reactive cluster"

Reactive Cassandra typically uses **the same CQL protocol and Java Driver** to access Cassandra. The application side differs in its API and asynchronous execution flow; the Cassandra backend still has partitions, replicas, consistency levels, paging state, compaction, and tombstones as usual.

## 4. Designing the schema around query paths

Suppose an online store has two read paths:

1. Look up **product details** by `product_id`.
2. View the **most recent orders** of a customer in a given month.

You should not create a single `orders` table and hope a reactive stream will filter or sort arbitrary columns efficiently. You need tables shaped around access patterns.

### 4.1. Product lookup table by ID

~~~sql
CREATE KEYSPACE IF NOT EXISTS shop
WITH replication = {
    'class': 'NetworkTopologyStrategy',
    'datacenter1': 3
};

CREATE TABLE IF NOT EXISTS shop.products_by_id (
    product_id uuid PRIMARY KEY,
    sku text,
    name text,
    price decimal,
    status text,
    updated_at timestamp
);
~~~

Efficient lookup:

~~~sql
SELECT product_id, sku, name, price, status, updated_at
FROM shop.products_by_id
WHERE product_id = ?;
~~~

Because the query knows the full partition key, Cassandra can locate the corresponding partition directly. Being reactive is not a reason to add `ALLOW FILTERING`.

### 4.2. Orders table by customer + month

~~~sql
CREATE TABLE IF NOT EXISTS shop.orders_by_customer_month (
    customer_id uuid,
    month_bucket text,
    created_at timestamp,
    order_id uuid,
    status text,
    total_amount decimal,
    PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
) WITH CLUSTERING ORDER BY (
    created_at DESC,
    order_id DESC
);
~~~

Query:

~~~sql
SELECT customer_id, month_bucket, created_at, order_id,
       status, total_amount
FROM shop.orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Clustering order is defined **within the partition**. If history across multiple months is needed, the application must iterate across buckets and manage the cursor; there is no global `ORDER BY` across arbitrary partitions.

### 4.3. Why does the composite key include a tie-breaker?

Two orders can be created within the same millisecond. If only `created_at` were used as the clustering key, keys could collide. Adding `order_id` ensures primary key uniqueness and is also useful for keyset pagination based on `(created_at, order_id)`.

## 5. Entities and basic ReactiveCassandraRepository

Spring Data Cassandra maps CQL rows to Java objects using annotations. Example `ProductById` entity:

~~~java
import java.math.BigDecimal;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("products_by_id")
public class ProductById {

    @PrimaryKey("product_id")
    private UUID productId;

    @Column("sku")
    private String sku;

    @Column("name")
    private String name;

    @Column("price")
    private BigDecimal price;

    @Column("status")
    private String status;

    @Column("updated_at")
    private Instant updatedAt;

    public ProductById() {}

    // Required constructors, getters, and setters.
}
~~~

For CQL `timestamp` columns, `Instant` is an appropriate Java type for an absolute point in time. Note that Cassandra stores timestamps with millisecond precision, so do not expect `Instant` nanoseconds to survive a round-trip.

### 5.1. Reactive repository interface

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;

public interface ProductRepository
        extends ReactiveCassandraRepository<ProductById, UUID> {
}
~~~

The repository inherits common reactive CRUD operations:

| Conceptual method | Return type | Meaning |
| --- | --- | --- |
| `findById(id)` | `Mono<ProductById>` | No row -> empty Mono |
| `existsById(id)` | `Mono<Boolean>` | Checks row existence |
| `save(product)` | `Mono<ProductById>` | Saves/upserts the entity according to mapping |
| `deleteById(id)` | `Mono<Void>` | Deletes by ID, emits no entity |
| `findAll()` | `Flux<ProductById>` | Returns many rows, **may perform a large table scan** |

**`findAll()` warning:** even though it returns `Flux` and may avoid holding all data in a single `List`, scanning a large Cassandra table is still very expensive. Reactive only affects consumption and concurrency; **it does not turn a full scan into a partition-key query**.

### 5.2. Reactive service

~~~java
import java.util.UUID;

import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
public class ProductService {

    private final ProductRepository repository;

    public ProductService(ProductRepository repository) {
        this.repository = repository;
    }

    public Mono<ProductById> findById(UUID id) {
        return repository.findById(id);
    }

    public Mono<ProductById> save(ProductById product) {
        return repository.save(product);
    }

    public Mono<Void> deleteById(UUID id) {
        return repository.deleteById(id);
    }
}
~~~

The service **does not call `block()`**. It returns the publisher up to the controller layer so WebFlux is responsible for subscribing and emitting the response.

### 5.3. WebFlux controller

~~~java
import java.util.UUID;

import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/api/products")
public class ProductController {

    private final ProductService service;

    public ProductController(ProductService service) {
        this.service = service;
    }

    @GetMapping("/{id}")
    public Mono<ResponseEntity<ProductById>> get(
            @PathVariable UUID id) {

        return service.findById(id)
            .map(ResponseEntity::ok)
            .defaultIfEmpty(ResponseEntity.notFound().build());
    }

    @PostMapping
    @ResponseStatus(HttpStatus.CREATED)
    public Mono<ProductById> create(@RequestBody ProductById product) {
        return service.save(product);
    }

    @DeleteMapping("/{id}")
    @ResponseStatus(HttpStatus.NO_CONTENT)
    public Mono<Void> delete(@PathVariable UUID id) {
        return service.deleteById(id);
    }
}
~~~

This is a baseline example. Production requires validation/authentication, POST idempotency handling, conflict handling, and timeouts. `save` is not insert-only by default; it can upsert on matching primary keys according to Cassandra semantics. If you must enforce "create only if it does not already exist," use LWT `IF NOT EXISTS` or a Spring Data API that supports conditional inserts.

## 6. Repository query methods and @Query

A reactive repository can declare additional methods by property name or with CQL `@Query`. However, successful method parsing **does not prove the query is efficient**: CQL still requires a partition key and a valid access path.

### 6.1. Creating a repository for the list table

The orders table entity has a composite key. One way to represent it is `@PrimaryKeyClass`:

~~~java
import java.io.Serializable;
import java.time.Instant;
import java.util.UUID;

import org.springframework.data.cassandra.core.cql.Ordering;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyClass;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyColumn;
import org.springframework.data.cassandra.core.mapping.PrimaryKeyType;

@PrimaryKeyClass
public class CustomerOrderKey implements Serializable {

    @PrimaryKeyColumn(
        name = "customer_id",
        ordinal = 0,
        type = PrimaryKeyType.PARTITIONED
    )
    private UUID customerId;

    @PrimaryKeyColumn(
        name = "month_bucket",
        ordinal = 1,
        type = PrimaryKeyType.PARTITIONED
    )
    private String monthBucket;

    @PrimaryKeyColumn(
        name = "created_at",
        ordinal = 2,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private Instant createdAt;

    @PrimaryKeyColumn(
        name = "order_id",
        ordinal = 3,
        type = PrimaryKeyType.CLUSTERED,
        ordering = Ordering.DESCENDING
    )
    private UUID orderId;

    public CustomerOrderKey() {}

    // Constructors, getters/setters, equals, and hashCode.
}
~~~

Entity:

~~~java
import java.math.BigDecimal;

import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_customer_month")
public class OrderByCustomerMonth {

    @PrimaryKey
    private CustomerOrderKey key;

    @Column("status")
    private String status;

    @Column("total_amount")
    private BigDecimal totalAmount;

    public OrderByCustomerMonth() {}

    // Constructors, getters, and setters.
}
~~~

**Note:** `CustomerOrderKey` must implement stable `equals` and `hashCode` across all key fields; the abbreviated example only shows the mapping. Clustering columns and ordering in the entity must remain consistent with the CQL table definition.

### 6.2. Repository querying by partition

~~~java
import java.util.UUID;
import org.springframework.data.cassandra.repository.Query;
import org.springframework.data.cassandra.repository.ReactiveCassandraRepository;
import org.springframework.data.repository.query.Param;
import reactor.core.publisher.Flux;

public interface CustomerOrderRepository
        extends ReactiveCassandraRepository<
            OrderByCustomerMonth, CustomerOrderKey> {

    @Query(
        "SELECT * FROM orders_by_customer_month " +
        "WHERE customer_id = :customerId " +
        "AND month_bucket = :monthBucket " +
        "LIMIT 20"
    )
    Flux<OrderByCustomerMonth> findLatestInMonth(
        @Param("customerId") UUID customerId,
        @Param("monthBucket") String monthBucket
    );
}
~~~

This read path returns `Flux` but **is already bounded by CQL `LIMIT 20`**, touching only one partition. The query needs no extra `ORDER BY` because the table already defines the clustering order. If you want a different order, check Cassandra's `ORDER BY` restrictions on clustering columns.

### 6.3. How do derived queries and @Query differ?

| Declaration style | Advantages | Points to verify |
| --- | --- | --- |
| Built-in `findById` | Concise, uses primary key | Not for multi-row queries |
| Derived query method | Avoids writing CQL for simple queries | Ensure conditions align with partition/index |
| `@Query` with CQL | Controls columns, LIMIT, conditions | CQL string must be maintained when schema changes |
| `ReactiveCassandraTemplate` | Builds `Query`/`Criteria` more flexibly | More code; still must verify access pattern |
| Direct reactive Java Driver | Full control over statements/profiles/paging | Requires more manual mapping and error handling |

Do not expose an API that filters on arbitrary entity fields and constructs random `WHERE` clauses on a Cassandra table. For multi-dimensional filtering, consider another read model, an appropriate index, or a dedicated search engine.

## 7. ReactiveCassandraTemplate: flexible query control

`ReactiveCassandraTemplate` is the implementation of reactive Cassandra operations. Instead of defining every query as a repository method, you can use `Query`, `Criteria`, and entity mapping to build queries with valid conditions.

### 7.1. Two different perspectives

~~~text
ReactiveCassandraRepository
  - Interface typed by entity and ID
  - Built-in findById/save/delete and query methods
  - Suits CRUD and fixed access patterns

ReactiveCassandraTemplate
  - Operations API based on Query/Criteria/entity class
  - Flexible with column selection, limits, inserts, and other operations
  - Suits custom data access that should not proliferate into many methods
~~~

Both rely on the Cassandra mapping infrastructure and both require a sound schema. Neither automatically creates joins, global sorting, or multi-table transactions.

### 7.2. Reading a product with template

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import org.springframework.stereotype.Repository;
import reactor.core.publisher.Mono;

@Repository
public class ProductTemplateReader {

    private final ReactiveCassandraOperations operations;

    public ProductTemplateReader(
            ReactiveCassandraOperations operations) {
        this.operations = operations;
    }

    public Mono<ProductById> findById(UUID productId) {
        return operations.selectOneById(productId, ProductById.class);
    }
}
~~~

`ReactiveCassandraOperations` is the preferred interface so code is easier to swap or test. You can also inject `ReactiveCassandraTemplate` directly when you need an implementation-specific API, but only depend on the concrete class when genuinely necessary.

If `productId` has no matching row, the reactive result normally completes empty (`Mono.empty()`). Do not automatically convert query errors into empty if the API needs to distinguish "404" from "Cassandra unavailable."

### 7.3. Query and Criteria

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import reactor.core.publisher.Flux;

public final class ProductQueryAdapter {

    private final ReactiveCassandraOperations operations;

    public ProductQueryAdapter(
            ReactiveCassandraOperations operations) {
        this.operations = operations;
    }

    public Flux<ProductById> findMatchingId(UUID productId) {
        Query query = Query.query(
            Criteria.where("product_id").is(productId)
        );

        return operations.select(query, ProductById.class);
    }
}
~~~

This example looks simple, but it illustrates the principle: `Query` uses CQL column names matching the metadata; binding and mapping are handled by Spring Data, while **efficient execution still depends on the partition key**.

### 7.4. Querying a month of orders with template

~~~java
import java.util.UUID;

import org.springframework.data.cassandra.core.ReactiveCassandraOperations;
import org.springframework.data.cassandra.core.query.Criteria;
import org.springframework.data.cassandra.core.query.Query;
import reactor.core.publisher.Flux;

public class CustomerOrderTemplateReader {

    private final ReactiveCassandraOperations operations;

    public CustomerOrderTemplateReader(
            ReactiveCassandraOperations operations) {
        this.operations = operations;
    }

    public Flux<OrderByCustomerMonth> findMonth(
            UUID customerId,
            String monthBucket) {

        Query query = Query.query(
            Criteria.where("customer_id").is(customerId)
        ).and(
            Criteria.where("month_bucket").is(monthBucket)
        ).limit(20);

        return operations.select(
            query, OrderByCustomerMonth.class);
    }
}
~~~

This condition constrains both partition key components. `limit(20)` is the **CQL/result limit** of the query generated by Spring Data, preventing a single request from loading the whole partition. If pagination is needed, add an explicit cursor contract instead of jumping by offset.

### 7.5. Creating a record with template

~~~java
public Mono<ProductById> insert(ProductById product) {
    return operations.insert(product);
}
~~~

Spring Data typically returns the mapped entity from the insert operation. However, the name `insert` **does not automatically guarantee insert-only** in the RDBMS sense without an `IF NOT EXISTS` condition. Cassandra writes normally have upsert semantics by primary key. When creating a resource that must not overwrite an existing one, use an appropriate conditional insert and check the LWT outcome.

### 7.6. When repository, when template?

| Scenario | Preferred choice |
| --- | --- |
| Single-entity CRUD by ID | `ReactiveCassandraRepository` |
| A few fixed CQL queries by partition | Repository + `@Query` |
| Multiple limit/column-selection variants within the same partition | Template + `Query` |
| Special statement options (execution profile, trace, paging state) | Template if supported by API, or reactive Java Driver |
| Complex multi-table queries | Redesign read model/service workflow; template does not auto-JOIN |
| Counter mutations with custom retry policy | Controlled CQL via Java Driver/operations adapter, not arbitrary `save` |
| CAS with explicit `[applied]` result | Conditional CQL, Spring Data options, or driver depending on control needed |

**You do not need template for every operation**. Repositories express domain access patterns clearly. Template is a tool for dynamic queries or specialized data access logic, not a "more reactive" tier above repositories.

## 8. Common Reactor operators with Cassandra

### 8.1. map: transforming an entity into a DTO

~~~java
import java.util.UUID;
import reactor.core.publisher.Mono;

public record ProductResponse(
    UUID id, String name, String status) {}

public Mono<ProductResponse> get(UUID id) {
    return repository.findById(id)
        .map(product -> new ProductResponse(
            product.getProductId(),
            product.getName(),
            product.getStatus()
        ));
}
~~~

`map` is suitable for **synchronous, lightweight, non-blocking** transformations. Do not place synchronous REST calls, JDBC queries, or large file operations inside `map` on the event loop.

### 8.2. flatMap: when the next step is also reactive

Suppose there are two separate tables/read models and you want to fetch additional details:

~~~java
public Mono<ProductSummary> findSummary(UUID productId) {
    return repository.findById(productId)
        .flatMap(product ->
            inventoryReactiveReader.findByProductId(productId)
                .map(stock -> combine(product, stock))
        );
}
~~~

`inventoryReactiveReader` must genuinely return a non-blocking publisher, and `combine` must only perform short CPU work. If the inventory source is slow or unavailable, the combined result incurs that latency or failure. Two read models do not automatically share a single snapshot; in Cassandra, denormalized tables can be updated asynchronously.

### 8.3. switchIfEmpty: distinguishing a missing row

~~~java
public Mono<ProductById> requireProduct(UUID productId) {
    return repository.findById(productId)
        .switchIfEmpty(Mono.error(
            new ProductNotFoundException(productId)
        ));
}
~~~

`Mono.error` creates an error signal. The controller or `@RestControllerAdvice` can map `ProductNotFoundException` to 404; there is no need to write a manual `subscribe`.

If the fallback is another query, build the publisher lazily:

~~~java
return repository.findById(productId)
    .switchIfEmpty(Mono.defer(() ->
        legacyProductReader.findById(productId)
    ));
~~~

`Mono.defer` is especially useful when creating the fallback has side effects or assembly-time cost. Make sure the fallback path has clear access rights and consistency rules and never leaks another tenant's data.

### 8.4. zip and zipWhen: combining data

~~~java
Mono<ProductResponse> details = productRepo.findById(productId)
    .zipWhen(product ->
        stockReader.findAvailable(product.getProductId())
    )
    .map(tuple -> new ProductResponse(
        tuple.getT1().getProductId(),
        tuple.getT1().getName(),
        tuple.getT1().getStatus()
    ));
~~~

This snippet only illustrates coordinating two sources; if you want to return stock as well, the DTO must include a stock field. The key point is that the queries can be coordinated without blocking threads. However, `zip` also has specific semantics when one source is empty: define fallbacks before zipping if the business logic expects full data.

### 8.5. concatMap and flatMap over a list

Suppose you need to update a selected set of products (each with its own primary key). Two choices:

~~~java
Flux<ProductById> updates = Flux.fromIterable(products)
    .flatMap(productRepo::save, 8);
~~~

`flatMap(..., 8)` allows up to roughly 8 inner publishers to be processed concurrently; this is useful for independent operations, though output order may differ from input order. Do not use arbitrary concurrency for multiple writes to **the same primary key**.

If operation order must be preserved:

~~~java
Flux<ProductById> sequential = Flux.fromIterable(products)
    .concatMap(productRepo::save);
~~~

`concatMap` is sequential and preserves emission order; however, **it only preserves call order within this pipeline**, not across concurrent writers to the same key in other services. If you need CAS/business ordering, use LWT or an appropriate revision field.

### 8.6. onErrorResume: preserve error distinctions

~~~java
return repository.findById(productId)
    .onErrorResume(
        ProductNotFoundException.class,
        ex -> Mono.empty()
    );
~~~

This is only an example of handling a defined **business error type**. For Cassandra timeouts, unavailable errors, authentication failures, or mapping errors, **do not** apply:

~~~java
// Anti-pattern: hiding all database errors as 404.
return repository.findById(productId)
    .onErrorResume(ex -> Mono.empty());
~~~

An API that returns 404 when the Cassandra cluster is down causes misdiagnosis and corrupts business behavior. Classify errors and map infrastructure failures to appropriate server errors while preserving correlation IDs/tracing.

## 9. Do not block the event loop in a reactive pipeline

### 9.1. Why is block() in a controller dangerous?

~~~java
// Anti-pattern in a WebFlux application:
@GetMapping("/products/{id}")
public ProductById wrong(@PathVariable UUID id) {
    return repository.findById(id).block();
}
~~~

`block()` waits for I/O on the current processing thread and defeats the non-blocking model; depending on the runtime, blocking on a Reactor non-blocking thread may be rejected with an exception. Use:

~~~java
@GetMapping("/products/{id}")
public Mono<ProductById> correct(@PathVariable UUID id) {
    return repository.findById(id);
}
~~~

In unit tests or a command-line tool, `block()` can serve as a controlled bridge when genuinely needed, but it should not appear in WebFlux request handlers, Reactor operators, or driver callbacks.

### 9.2. Do not fake reactive with Mono.just(blockingCall())

~~~java
// Wrong: blockingCall() runs immediately when assembling the publisher.
Mono<ProductById> wrong = Mono.just(
    legacyBlockingDao.findById(productId)
);
~~~

If calling a blocking library is unavoidable:

~~~java
import reactor.core.scheduler.Schedulers;

Mono<ProductById> bridge = Mono.fromCallable(
        () -> legacyBlockingDao.findById(productId)
    )
    .subscribeOn(Schedulers.boundedElastic());
~~~

This pattern isolates the blocking task onto a scheduler meant for blocking I/O; it **does not turn a synchronous driver into true reactive Cassandra access** and still requires bounding concurrency. If a library already has a reactive API, prefer that API.

### 9.3. Operations that easily block

- `Thread.sleep`, `Future.get`, `CountDownLatch.await` inside `map`/`flatMap`.
- JDBC/JPA/blocking Cassandra repositories in a WebFlux pipeline.
- Calling a synchronous REST client instead of `WebClient`.
- Reading/writing files with blocking APIs on the event loop.
- Serializing very large payloads via long CPU work inside a callback.
- Calling `subscribe()` manually and waiting on a shared variable.

Just **one blocking component** in the chain can degrade throughput and latency across the entire endpoint.

## 10. Backpressure does not automatically make queries cheap

Reactive Streams allows a subscriber to request a number of items via `request(n)`. However, Cassandra reads data in **driver pages**, and emitting `onNext` signals does not mean each row is queried in its own CQL round-trip.

### 10.1. Where does backpressure operate?

~~~mermaid
flowchart LR
    A["Subscriber demand request(n)"] --> B["Reactor Flux"]
    B --> C["Driver reactive publisher"]
    C --> D["CQL pages / fetch"]
    D --> E["Cassandra replicas"]
    E --> F["Decoded data"]
    F --> B
~~~

A driver may prefetch or buffer a number of rows/pages in memory before downstream consumes them all, depending on the implementation and request options. Therefore:

- `limitRate(n)` tunes demand at the Reactor layer; it **does not** replace CQL `LIMIT`.
- `take(20)` cancels/completes after consuming 20 items, but the underlying query may have already fetched more.
- `collectList()` must hold all emitted elements in a list, which can spike memory when results are very large.
- `buffer(100)` batches items on the client side and does not necessarily change the driver's page size or round-trips.
- Wide rows or large partitions remain expensive even if the subscriber only wants a few elements.

### 10.2. Query limit vs. Reactor take

~~~java
// Unbounded CQL; can incur high load even though the client calls take(20).
Flux<ProductById> risky = repository.findAll()
    .take(20);
~~~

Compare with:

~~~java
Query query = Query.query(
    Criteria.where("customer_id").is(customerId)
).and(
    Criteria.where("month_bucket").is(monthBucket)
).limit(20);

Flux<OrderByCustomerMonth> bounded =
    template.select(query, OrderByCustomerMonth.class);
~~~

The second pattern constrains both the partition and row count at the CQL layer. `Flux` is a way to receive results, not a query strategy.

### 10.3. collectList() and memory

~~~java
// Dangerous when the result has millions of rows:
Mono<List<ProductById>> all = repository.findAll().collectList();
~~~

Even when the source emits rows using non-blocking I/O, `collectList()` still has to retain the entire collection in memory. For HTTP JSON arrays, serializers or proxies can also add buffering depending on the response format.

If the query is already limited to 20 rows, `collectList()` can be appropriate for building a list DTO; for very large exports, you need streaming/partitioning, backpressure, and size limits instead of collecting everything into a `List`.

### 10.4. Throttling concurrency during fan-out

Example fetching multiple IDs from a trusted source:

~~~java
Flux<ProductById> products = Flux.fromIterable(productIds)
    .flatMap(repository::findById, 8);
~~~

A concurrency limit of 8 is an **illustrative value** that must be tuned by measuring in-flight requests, driver pool usage, p99 latency, rate limits, and cluster load. Avoid issuing thousands of unbounded concurrent queries just because reactive code makes them easy to express.

### 10.5. HTTP streaming does not solve capacity on its own

WebFlux can return `Flux<T>` as a JSON/NDJSON/SSE stream depending on content type and client support:

~~~java
import org.springframework.http.MediaType;

@GetMapping(
    value = "/customers/{customerId}/orders/stream",
    produces = MediaType.APPLICATION_NDJSON_VALUE
)
public Flux<OrderByCustomerMonth> streamRecent(
        @PathVariable UUID customerId,
        @RequestParam String month) {

    return orderRepo.findLatestInMonth(customerId, month);
}
~~~

In this example the repository query has `LIMIT 20`, so the stream is finite. For exporting millions of rows, you need authentication/authorization, row limits, deadlines, quotas, and a client disconnect policy. Proxies and load balancers can buffer responses, so measure streaming end-to-end rather than assuming behavior from the `Flux` return type.

## 11. Paging in reactive Cassandra

Cassandra has **server-side paging state**, and the driver supports fetching page by page. These fundamentals **do not change** under reactive access:

- Driver page size guides how many rows are fetched per round-trip, not the total rows of the query.
- CQL `LIMIT` caps the total rows returned by the query.
- Paging state is used to **resume the exact same query and bind parameters**, not as a page number for random offsets.
- Cassandra does not provide general `OFFSET n LIMIT m` across distributed tables.
- Querying across multiple partitions or time buckets requires application-level orchestration.

### 11.1. A reactive Flux is not equivalent to Page<T>

~~~java
Flux<OrderByCustomerMonth> rows =
    orderRepo.findLatestInMonth(customerId, "2026-11");
~~~

`Flux` emits rows as the query progresses; it does not provide `getTotalPages()`, `getTotalElements()`, or direct jumps to page 100. Trying to construct a `PageImpl` from `collectList()` over a large scan can be prohibitively expensive.

For feeds and timelines, a better HTTP contract is:

~~~json
{
  "items": [
    {
      "orderId": "11111111-1111-4111-8111-111111111111",
      "createdAt": "2026-11-25T10:00:00Z",
      "status": "PAID"
    }
  ],
  "hasMore": true,
  "nextCursor": "opaque-signed-cursor"
}
~~~

`nextCursor` can represent an appropriate paging state or seek key; do not return a cosmetic cursor if the service cannot actually resume the query properly.

### 11.2. Why not simply use PageRequest.of(100, 20)?

In RDBMSs, `PageRequest.of(100,20)` typically means skipping 2,000 rows. Cassandra has no general offset. Some Spring Data Cassandra APIs provide `CassandraPageRequest` and paging state mechanisms, but **their applicability to reactive repositories, factory names, and how next pages are returned depend on the version**. Never assume arbitrary page numbers can be accessed directly.

If an endpoint only needs "Load more," you can choose a keyset cursor on clustering columns or use driver paging state. Never pass a paging state token to a query with different filters or bind values.

### 11.3. Keyset pagination on clustering keys

For a table ordered as:

~~~sql
PRIMARY KEY ((customer_id, month_bucket), created_at, order_id)
WITH CLUSTERING ORDER BY (created_at DESC, order_id DESC)
~~~

First page:

~~~sql
SELECT customer_id, month_bucket, created_at, order_id,
       status, total_amount
FROM shop.orders_by_customer_month
WHERE customer_id = ? AND month_bucket = ?
LIMIT 21;
~~~

If the UI displays 20 rows, the 21st row determines `hasMore`; the cursor captures the key of the **20th returned row**, not the 21st.

The next page can use a tuple restriction on clustering columns where supported by the CQL/Cassandra version:

~~~sql
SELECT customer_id, month_bucket, created_at, order_id,
       status, total_amount
FROM shop.orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
  AND (created_at, order_id) < (?, ?)
LIMIT 21;
~~~

Because both clustering columns are sorted `DESC`, the less-than tuple operator selects subsequent rows with keys lower than the marker. For mixed `ASC`/`DESC` ordering or Cassandra versions with tuple restriction limitations, verify the exact syntax and comparison direction before use.

### 11.4. Building a bounded response with Reactor

~~~java
public Mono<OrderPageResponse> firstPage(
        UUID customerId, String monthBucket) {

    return queryFirstTwentyOne(customerId, monthBucket)
        .collectList()
        .map(rows -> {
            boolean hasMore = rows.size() > 20;
            List<OrderDto> visible = rows.stream()
                .limit(20)
                .map(this::toDto)
                .toList();

            String next = hasMore
                ? cursorFrom(rows.get(19), customerId, monthBucket)
                : null;

            return new OrderPageResponse(visible, hasMore, next);
        });
}
~~~

This is a **service skeleton**: `queryFirstTwentyOne` must genuinely limit at CQL `LIMIT 21` and provide the full partition key, `cursorFrom` must build a token bound to the query keys and protected against tampering, and `OrderPageResponse` / `OrderDto` are business DTOs you must define. Do not use `collectList()` on unbounded queries; in this example the collection holds at most 21 rows.

### 11.5. Cursors and security

A cursor should bind:

- The authorized customer ID / tenant.
- The month bucket, filters, sort order, and page size.
- The last clustering key or paging state, along with a query/contract version.
- Cursor expiration and error handling when schema/filters change.
- An HMAC signature or server-side storage; if sensitive data is included, encrypt it rather than merely base64-encoding.
- Access permissions must be **re-verified on every request**.

Cancellations, timeouts, or inserts/deletes between pages do not produce a cluster-wide snapshot. If the application requires an immutable report with `totalPages` and random page jumps, build a dedicated materialized report, checkpoint, or snapshot.

## 12. Consistency, timeouts, and request options still matter

Reactive I/O does not alter replication factor or the semantics of `LOCAL_ONE`, `LOCAL_QUORUM`, `QUORUM`, `SERIAL` / `LOCAL_SERIAL`. These choices still govern latency, availability, and observable consistency.

### 12.1. Regular consistency across replicas

Suppose a keyspace has RF=3 in the local DC:

| CL | Example acknowledgment level | Notes |
| --- | --- | --- |
| `LOCAL_ONE` | One replica in the DC | Faster for some workloads; may read stale versions |
| `LOCAL_QUORUM` | Two of three local replicas | Quorum within the local DC |
| `QUORUM` | Quorum across total replicas per topology | Can differ from local quorum in multi-DC |
| `ALL` | All replicas | Sensitive when a single node is unavailable |
| `SERIAL` / `LOCAL_SERIAL` | Dedicated serial/Paxos level | Used for LWT and serial reads per supported semantics |

With denormalized read models (for example `orders_by_id` and `orders_by_customer_month`), raising CL does not automatically synchronize **two business tables**. If a projector lags, the list view can lag even if each table is read at `LOCAL_QUORUM`.

### 12.2. Driver and Spring Data shared configuration

In Spring Boot applications, regular consistency/timeout defaults can be configured at the Boot/driver request-defaults level:

~~~yaml
spring:
  cassandra:
    keyspace-name: shop
    local-datacenter: datacenter1
    request:
      consistency: LOCAL_QUORUM
      timeout: 3s
~~~

This is **an example**, and you should verify which properties apply in your specific Boot version. The driver `CqlSession` and execution profiles can still override these, and Spring Data offers `QueryOptions` APIs depending on the operation and version.

When finer per-statement control is needed, you can use the driver async/reactive API with `PreparedStatement`, `BoundStatement`, and `DefaultConsistencyLevel`, though you must manage mapping/tracing yourself and avoid introducing an accidental blocking code path.

~~~java
import com.datastax.oss.driver.api.core.DefaultConsistencyLevel;
import com.datastax.oss.driver.api.core.cql.BoundStatement;

BoundStatement query = preparedSelect.bind(productId)
    .setConsistencyLevel(
        DefaultConsistencyLevel.LOCAL_QUORUM)
    .setPageSize(100)
    .setIdempotent(true);
~~~

This example only configures a **statement**; it does not execute it yet. In Java Driver 4.x, `BoundStatement` setters return a new statement instance—do not discard the return value. `setPageSize(100)` sets the fetch size; it does not mean CQL returns only 100 rows.

### 12.3. Reactor timeout vs. driver timeout

~~~java
Mono<ProductById> value = repository.findById(productId)
    .timeout(Duration.ofSeconds(3));
~~~

Reactor's `timeout` produces an error and cancels the subscription if the publisher does not emit an expected signal within the configured window. It **does not guarantee** that a CQL statement already sent will be rolled back by the server or was not applied.

Driver request timeouts bound execution time at the driver layer; other timers may live at the gateway, HTTP client, load balancer, or service deadline layer. Establish clear timeout ownership so the system does not accumulate conflicting thresholds that are hard to diagnose.

### 12.4. Timeout layers to coordinate

~~~text
HTTP client deadline
    > or close to gateway request deadline?
WebFlux endpoint timeout
    > Reactor operator timeout?
Java Driver request timeout
    > server-side workload timeout?
Cassandra coordinator/replica operations
~~~

There is no single "greater-than/less-than" hierarchy that fits every system; choose end-to-end deadlines based on SLAs and leave room for error handling and response serialization. If a client expires before Cassandra completes a mutation, the application must treat the outcome as **unknown**, not assume server cancellation.

## 13. Retry, cancellation, and idempotency in reactive pipelines

### 13.1. retryWhen can re-execute the query

~~~java
import java.time.Duration;
import reactor.util.retry.Retry;

Mono<ProductById> read = repository.findById(productId)
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(100))
            .filter(this::isRetryableReadFailure)
    );
~~~

`isRetryableReadFailure` is an **application-defined** classifier, not a built-in method. It must exclude mapping errors, validation errors, authorization errors, invalid queries, and cases where retrying only amplifies load. This example is meant for a **SELECT** that can be considered idempotent under current semantics, with bounded attempts and deadlines.

`retryWhen` works by re-subscribing to the source on matching errors; for a cold publisher, the database operation may be replayed. Account for Java Driver and gateway retries as well to avoid retry storms.

### 13.2. Do not blindly retry mutations

~~~java
// Anti-pattern: can save or increment a counter multiple times.
return counterMutationPublisher()
    .retryWhen(Retry.backoff(5, Duration.ofMillis(50)));
~~~

A `views = views + 1` counter, list append, TTL write, or POST workflow with side effects may be **non-idempotent**. If Cassandra already applied the mutation and the response was lost, retrying can produce duplicate effects.

Even `repository.save(entity)` with the same final values can interact differently with write timestamps, TTLs, concurrency, or auditing. You must prove idempotency across both **data and business contracts**, not just look at the method name.

### 13.3. Cancellation is not transaction rollback

A user closes the browser tab while the server is processing:

~~~text
HTTP client disconnect
  -> downstream cancels subscription
  -> driver may stop fetching/emitting further rows
  -> but a mutation already sent to Cassandra may have committed
~~~

If an API modifies money, inventory, or order status, enforce idempotency keys, an unknown-outcome policy, and reconciliation. Do not rely on cancellation to undo writes.

### 13.4. doOnNext is not for critical side effects

~~~java
return repository.findById(productId)
    .doOnNext(product -> metrics.recordLookup(productId));
~~~

`doOnNext` is useful for lightweight logging/metrics, but it can run again if the publisher is re-subscribed or retried. Do not charge cards, send emails, or write business counters inside `doOnNext` assuming it executes exactly once.

If a side effect must be guaranteed, design an explicit workflow step with an event ID or appropriate transactional boundary instead of attaching it to an observation callback.

## 14. LWT, @Version, and transactions in reactive access

Reactive repositories can use Spring Data Cassandra optimistic locking on entities with `@Version`, typically backed by **LWT**. This mechanism differs from JPA transactions.

### 14.1. When is CAS needed?

A common requirement:

> "Transition the order from CREATED to PAID only if the version is still 7."

CQL:

~~~sql
UPDATE shop.orders_by_id
SET status = 'PAID',
    version = 8
WHERE order_id = ?
IF status = 'CREATED' AND version = 7;
~~~

This is a conditional write; the `[applied]` result must be checked. If the request loses the CAS race, read the new state and decide the next business transition.

### 14.2. @Version in a reactive entity

~~~java
import java.util.UUID;
import org.springframework.data.annotation.Version;
import org.springframework.data.cassandra.core.mapping.Column;
import org.springframework.data.cassandra.core.mapping.PrimaryKey;
import org.springframework.data.cassandra.core.mapping.Table;

@Table("orders_by_id")
public class OrderState {

    @PrimaryKey("order_id")
    private UUID orderId;

    @Column("status")
    private String status;

    @Version
    @Column("version")
    private Long version;

    public OrderState() {}

    // Getters/setters.
}
~~~

A Spring Data Cassandra `@Version` entity can issue conditional statements to prevent optimistic locking conflicts according to framework semantics. In a reactive pipeline, conflicts are emitted via `Mono.error(...)` / the appropriate exception rather than being prevented merely by using `flatMap`.

If a controller receives an update:

~~~java
public Mono<OrderState> update(OrderState candidate) {
    return reactiveOrderRepository.save(candidate);
}
~~~

The `save` path can enforce versioning when mapped correctly. However, the service must still translate version conflicts into appropriate HTTP/business responses; do not catch every exception and blindly overwrite.

### 14.3. Regular and serial consistency in LWT

LWT involves two consistency groups:

- **Regular CL:** `LOCAL_QUORUM`, `QUORUM`, etc., for the learn/write phase and visibility in regular reads.
- **Serial CL:** `SERIAL` / `LOCAL_SERIAL` for the Paxos ballot scope.

If a multi-DC application has competing writers on the same key and needs a global invariant, `LOCAL_SERIAL` in two regions is not strong enough on its own. Reactive does not change this property; verify routing, failover, RF/DC, and policy.

### 14.4. @Transactional does not create multi-table ACID

Example workflow:

~~~text
UPDATE orders_by_id
INSERT orders_by_customer_month
PUBLISH message to Kafka
SEND confirmation email
~~~

Composing these steps in `Mono.zip(...)`, `then(...)`, or a method annotated with `@Transactional` does not turn them into **an atomic transaction across Cassandra and external systems**. Cassandra logged batches also do not replace multi-table ACID relational transactions.

If step B fails after step A, the application needs a workflow, outbox, idempotency, reconciliation, or a different transactional architecture. Use reactive to orchestrate flow, not to promise "all-or-nothing" when the backend provides no such guarantee.

## 15. Ordering write operations and controlling concurrency

### 15.1. then() means chaining tasks, not a transaction

~~~java
public Mono<Void> saveOrderAndEvent(
        OrderState order, OrderEvent event) {

    return orderRepository.save(order)
        .then(eventRepository.save(event))
        .then();
}
~~~

`then` only guarantees that subscription to the next task is triggered after the previous task completes successfully. If the second task fails, the first task **is not automatically rolled back**. If the first task committed and the client hits a timeout, its outcome may still be unknown.

### 15.2. When can zip increase concurrency?

~~~java
Mono<Tuple2<ProductById, Inventory>> joined =
    Mono.zip(
        productRepo.findById(productId),
        inventoryRepo.findByProductId(productId)
    );
~~~

For two independent reads, `zip` can let them execute concurrently and reduce combined latency. However:

- Two tables/read models may not reflect the same logical snapshot.
- If one source completes empty, `zip` can complete empty and cancel the other source.
- For writes, running `zip(writeA, writeB)` means they may start concurrently—**not** that they carry transactional semantics.
- Limit fan-out and measure p99 if a single endpoint combines many queries.

### 15.3. Do not mix blocking repositories into reactive methods

~~~java
// Anti-pattern:
Mono<ProductById> read() {
    ProductById product = blockingRepository.findById(id).orElseThrow();
    return Mono.just(product);
}
~~~

This code executes the blocking query **before the Mono is even created**. Use `ReactiveCassandraRepository` or `ReactiveCassandraTemplate`; if an unavoidable blocking dependency exists, isolate it with `fromCallable(...).subscribeOn(boundedElastic())` and cap resources.

## 16. Testing reactive repositories/templates

### 16.1. StepVerifier for basic pipelines

`reactor-test` provides `StepVerifier` to verify signals and errors:

~~~java
import static org.mockito.Mockito.when;
import static org.mockito.Mockito.verify;

import java.util.UUID;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ProductServiceTest {

    @Test
    void findsProductWithoutBlocking() {
        UUID id = UUID.randomUUID();
        ProductById product = new ProductById();

        when(repository.findById(id))
            .thenReturn(Mono.just(product));

        StepVerifier.create(service.findById(id))
            .expectNext(product)
            .verifyComplete();

        verify(repository).findById(id);
    }
}
~~~

This is a **test skeleton**: you need to declare/mock `repository` and instantiate `service` in a real fixture, as well as provide getters/setters/constructors for `ProductById`. It illustrates verifying a publisher without calling `block()`, not a standalone runnable JUnit file.

### 16.2. Testing when a row does not exist

~~~java
when(repository.findById(id))
    .thenReturn(Mono.empty());

StepVerifier.create(service.findById(id))
    .verifyComplete();
~~~

The empty case completes **without any `onNext`**. If the service uses `switchIfEmpty(Mono.error(...))`, the test should expect the business exception type instead of an empty completion.

### 16.3. Testing the error path

~~~java
RuntimeException failure =
    new RuntimeException("cassandra unavailable");

when(repository.findById(id))
    .thenReturn(Mono.error(failure));

StepVerifier.create(service.findById(id))
    .expectErrorMatches(e -> e == failure)
    .verify();
~~~

Do not turn every `Mono.error` into `Mono.empty()` and treat the test as passing, because the API might end up returning 404 while Cassandra is unavailable.

### 16.4. Integration testing with real Cassandra

A mocked unit test **does not prove**:

- Entity mapping matches the CQL schema.
- Compound partition keys and clustering order are right.
- `@Query` statements are valid on the target Cassandra version.
- CL, timeouts, paging state, indexes, and LWT work as expected.
- The driver handles non-blocking I/O properly under load.
- Queries return accurate row counts in the presence of large datasets/tombstones.

Therefore, write integration tests against a test Cassandra cluster or compatible Testcontainers version with an explicitly provisioned schema.

A conceptual test:

~~~java
@Test
void roundTripsAProduct() {
    ProductById newProduct = testProduct(UUID.randomUUID());

    Mono<ProductById> roundTrip =
        repository.save(newProduct)
            .flatMap(saved ->
                repository.findById(saved.getProductId())
            );

    StepVerifier.create(roundTrip)
        .assertNext(actual ->
            assertEquals(
                newProduct.getProductId(),
                actual.getProductId()
            )
        )
        .verifyComplete();
}
~~~

The `repository` and `testProduct` fixtures, keyspace, and schema must be implemented in the actual test suite. Never run against a production keyspace; use random IDs and controlled cleanup.

### 16.5. Testing pagination and keyset cursors

Prepare at least 25 rows in a single partition:

- Two rows sharing the same `created_at` but with different `order_id` values.
- Rows sorted `DESC` by the clustering pair.
- First page fetches 21, displays only 20.
- Cursor is taken from the **last displayed row**, not the lookahead row.
- Next page neither duplicates nor skips rows when data is static.
- When writes/deletes happen between pages, verify the documented live-feed contract.
- Customer A's cursor cannot be used to read customer B.

Reactive `Flux` does not eliminate the need to test sorting and seeking. If driver paging state is used, test it with matching queries/filters/bind values as well as expired or tampered tokens.

### 16.6. Testing subscription cancellation and unknown write outcomes

A fault-injection test can simulate:

~~~text
1. Service sends mutation to the driver.
2. Cassandra applies the mutation.
3. HTTP client cancels request / response is lost.
4. Client resends the same business request.
5. Verify idempotency and final state.
~~~

If the workflow uses counter increments or sends emails, this is a critical test. A mock throwing an error **before sending the mutation** is not equivalent to the server committing while the response is lost.

## 17. Production observability

### 17.1. What should be measured?

| Category | Metrics / Questions |
| --- | --- |
| HTTP/WebFlux | Request rate, p50/p95/p99, cancel rate, 5xx, bytes streamed |
| Reactor | Subscriptions count, timeouts, retries, upstream errors, scheduler saturation |
| Driver | Request latency, in-flight requests, pool usage, retries/speculations, page fetches |
| Cassandra | Read/write latency, timeouts, unavailable errors, CPU, disk I/O, compaction |
| Data model | Partition size, hot keys, tombstone warnings, read amplification |
| Paging | Rows/page, fetch count, invalid/expired cursors, payload size |
| Consistency | CL per query path, remote DC lag, quorum errors |
| Business | Duplicates, event loss, outbox/projector lag, LWT conflicts |

If a reactive endpoint has high p99 latency, do not just look at thread count. The query might **lack a partition key, read too many rows, or hit a hot partition**—none of which reactive fixes.

### 17.2. Logging and Reactor Context

Reactor `Context` propagates metadata along a subscription, unlike `ThreadLocal`. In WebFlux, correlation IDs and tracing must be implemented in a reactive-compatible way; do not rely on `ThreadLocal` propagating automatically across schedulers and operators.

~~~java
Mono<ProductById> read = repository.findById(productId)
    .contextWrite(ctx -> ctx.put("traceId", traceId));
~~~

This example stores metadata in Reactor Context; it **does not** automatically write traces into logs or driver spans. For end-to-end tracing, configure proper instrumentation and observability.

### 17.3. Debugging reactive errors

Stack traces may contain callback/assembly steps that look different from synchronous call stacks. You can use selective Reactor checkpoints or logging in appropriate environments, but do not enable unbounded debug mode across every pipeline in production if it creates overhead or logs sensitive data.

## 18. Performance runbook for Reactive Cassandra

When an endpoint returning `Flux` is slow:

1. **Read the actual CQL**: does it have the full partition key, `LIMIT`, and matching clustering order?
2. **Check row count and row size**: is `SELECT *` pulling large collections or blobs?
3. **Inspect Reactor code**: is there a table-wide `collectList()`, unbounded `flatMap` concurrency, or `block()`?
4. **Check driver request options**: timeout, page size, consistency, retry/speculative policies.
5. **Inspect replicas**: hot partitions, tombstones, compaction, CPU/IO, unavailable nodes.
6. **Measure the HTTP stream**: is a serializer/proxy buffering NDJSON/SSE? Is the client a fast or slow consumer?
7. **Check cancellation**: do cancelled requests continue running queries or mutations?
8. **Check for retry storms**: are timeouts across HTTP, Reactor, driver, and gateway compounding?
9. **Reduce fan-out**: avoid firing an unbounded number of queries.
10. **Compare against a baseline**: p95/p99 and throughput before/after, not just the first response in local dev.

If `Mono<Product>` by ID is still slow, the issue may be replica health or networking rather than a missing Reactor operator.

## 19. Hands-on exercise: Non-blocking order history API

### 19.1. Requirements

Build a customer-facing API:

- Look up product details by `product_id` using `ReactiveCassandraRepository`.
- View the 20 latest orders of **one customer in one month** using `ReactiveCassandraTemplate` or repository `@Query`.
- Use `Flux` / `Mono` end-to-end from Cassandra to Spring WebFlux; never call `block()` on the request path.
- Do not perform full-table scans or use `ALLOW FILTERING`.
- Do not promise total pages or arbitrary page jumps; support a next cursor when needed.
- Include error mapping: not found, query timeout, invalid input, unauthorized.
- Include tests for the 20/21-row boundary, duplicate timestamps, client disconnect, and concurrency.

### 19.2. Step 1 — Finalize the CQL schema

Use the two tables from Section 4:

~~~sql
SELECT product_id, sku, name, price, status, updated_at
FROM shop.products_by_id
WHERE product_id = ?;
~~~

~~~sql
SELECT customer_id, month_bucket, created_at, order_id,
       status, total_amount
FROM shop.orders_by_customer_month
WHERE customer_id = ?
  AND month_bucket = ?
LIMIT 20;
~~~

Ensure `(customer_id, month_bucket)` is the composite partition key and clustering follows `created_at DESC, order_id DESC`. Do not query by `customer_id` alone without `month_bucket` if the schema does not support that read path.

### 19.3. Step 2 — Build repository and template

Create:

- `ProductRepository extends ReactiveCassandraRepository<ProductById, UUID>`.
- `CustomerOrderRepository` with `findLatestInMonth(...)` returning `Flux<OrderByCustomerMonth>`.
- `CustomerOrderTemplateReader` building a `Query` with both partition key components and `limit(20)`.
- `ProductService` returning `Mono`, and `CustomerOrderService` returning `Flux` or `Mono<OrderPageResponse>`.

Do not make both repository and template run the same two queries per request just to "use both technologies." Choose the appropriate access path and keep the code observable.

### 19.4. Step 3 — WebFlux controller

A simple endpoint:

~~~java
import java.util.UUID;

import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/api/customers")
public class CustomerOrderController {

    private final CustomerOrderRepository orders;

    public CustomerOrderController(
            CustomerOrderRepository orders) {
        this.orders = orders;
    }

    @GetMapping("/{customerId}/orders")
    public Flux<OrderByCustomerMonth> latest(
            @PathVariable UUID customerId,
            @RequestParam String month) {

        return orders.findLatestInMonth(customerId, month);
    }
}
~~~

This snippet only demonstrates routing. Production must obtain `customerId` from proper authorization/scope and verify caller permissions, validate `month` as `YYYY-MM`, enforce rate limits, and use DTOs so internal fields are not exposed.

### 19.5. Step 4 — Add hasMore and a cursor

If you want a "Load more" button:

1. Change the initial query to `LIMIT 21`.
2. Display only 20 items.
3. Set `hasMore=true` if the 21st item is returned.
4. Derive the cursor from the **clustering key of the 20th displayed item**.
5. Query subsequent pages using the seek condition with the full partition key.
6. Sign/protect the cursor and re-verify user permissions.

Do not attach `PageRequest.of(100,20)` expecting Cassandra to jump to item 2,000. If users genuinely need to search by date range, letting them pick a month or day is much more appropriate.

### 19.6. Step 5 — Test with concrete datasets

Prepare these cases:

| Data | Expected outcome |
| --- | --- |
| No orders in the month | Empty Flux; API returns an empty list |
| Exactly 20 orders | Do not report a next page when there are no more rows |
| 21 orders | First page shows 20; next page has 1 |
| Two orders with same timestamp | `order_id` tie-breaker ensures no row is lost |
| Invalid/missing month bucket | Returns validation error; never runs a full scan |
| Customer from another tenant | Rejected before querying and when using a cursor |
| Driver timeout | Mapped to an infrastructure error with trace ID |
| Client cancels mid-request | Service does not leak subscriptions or read unboundedly |
| Flux subscribed twice | Aware that cold sources may query twice |
| Query without LIMIT | Experiment to observe memory/latency risk |
| Increasing fan-out from 8 to 1,000 | Observe pool/in-flight and p99 before choosing configuration |

### 19.7. Step 6 — Measure performance

Measure at least:

- p50/p95/p99 of GET product and GET orders.
- Rows read, bytes per page, page fetches, and number of subscriptions.
- Concurrent requests and driver pool in-flight count.
- Service CPU/GC, and Cassandra CPU/IO/compaction.
- Timeouts, unavailable errors, query cancellations, and retries.
- Latency on large/hot customer buckets vs. typical customers.
- Impact on other APIs when concurrency increases.

If an API only returns 20 rows yet p99 is high, check hot partitions and tombstones rather than immediately increasing threads or `flatMap` concurrency.

## 20. Common mistakes when using reactive Cassandra

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Calling `block()` in a WebFlux controller | Ties up event-loop thread, cuts throughput | Return `Mono` / `Flux` |
| Using `Mono.just(blockingCall())` | Blocking call runs eagerly at assembly time | Use a true reactive API, or isolate blocking I/O |
| Calling `subscribe()` manually in a service | Loses request lifecycle/error/cancellation handling | Return the publisher to the framework |
| Subscribing twice to a cold mutation | Write can happen twice | Subscribe only at the boundary; design idempotency |
| `repository.findAll().collectList()` on a large table | Full table scan and all rows held in RAM | Query by partition + LIMIT/bounded stream |
| `take(20)` instead of CQL `LIMIT 20` | Server/driver may still read/fetch extra rows | Limit at the query layer |
| Query missing partition key | Query rejected or performs poorly | Design tables around access patterns |
| Using `ALLOW FILTERING` to "make it work" | Unpredictable scan cost | Query-driven table or appropriate index |
| Unbounded `flatMap` fan-out | Overloads pool/coordinator/replicas | Bound concurrency, measure p99, rate limit |
| `flatMap` for multiple writes to same key | No business ordering guarantee | `concatMap`, CAS, or writer coordination |
| `onErrorResume(ex -> Mono.empty())` | Hides database outages as "row not found" | Classify errors; preserve infrastructure error signals |
| `retryWhen` on every mutation | Double writes, TTL refresh, counter drift | Retry only when truly idempotent, with dedup |
| Assuming cancellation rolls back writes | Real state diverges from HTTP response | Idempotency, state verification, and reconciliation |
| Assuming reactive gives multi-table ACID | Side effects drift if a later step fails | Outbox/workflow, clear transactional boundaries |
| Assuming Flux provides Page with totalPages | No total count or random offset | Cursor/keyset, or report snapshot if needed |
| Using Reactor timeout instead of driver deadline | Unknown outcomes and overlapping timeouts | Design end-to-end deadlines |
| Using `zip(writeA, writeB)` as a transaction | Only one of two mutations may succeed | Separate workflow/compensation |
| Testing only with mocked `Mono.just` | Misses schema/CQL/replication bugs | Integration tests on real Cassandra |
| Mapping full entities with large blobs into lists | Wastes memory/network/serialization | Projections/select needed columns and fit payloads |
| Thinking reactive always speeds up every query | Ignores network latency, RF, hot partitions | Compare before/after metrics against SLAs |

## 21. Self-check questions

**Question 1.** How do `Mono<T>` and `Flux<T>` differ?

*Answer:* Mono emits at most one element; Flux can emit many elements.

**Question 2.** What kind of API is ReactiveCassandraRepository best suited for?

*Hint:* CRUD and query methods scoped to an entity with relatively fixed access patterns.

**Question 3.** When should you choose ReactiveCassandraTemplate?

*Hint:* When you need flexible `Query/Criteria` construction, column/limit selection, or customized data access.

**Question 4.** Why is `repository.findAll().take(20)` not equivalent to a CQL query with a partition key and `LIMIT 20`?

*Hint:* The source query may do a full scan and the driver may read/fetch more than 20 rows.

**Question 5.** What is dangerous about calling `block()` in a WebFlux controller?

*Hint:* It blocks a non-blocking processing thread and reduces concurrency.

**Question 6.** Why can subscribing twice trigger two Cassandra queries?

*Hint:* Many reactive sources are cold publishers.

**Question 7.** What does `flatMap(..., 8)` do and what does it not guarantee?

*Hint:* It bounds concurrency of inner publishers; it does not preserve ordering or provide CAS protection.

**Question 8.** Is `Flux.collectList()` suitable for a query returning millions of rows?

*Answer:* No; it retains the entire result set in memory.

**Question 9.** Does reactive driver paging state allow jumping straight to page 100?

*Answer:* No; the state is for continuing forward, not a general offset.

**Question 10.** Why doesn't `LOCAL_QUORUM` fix projection lag between two read-model tables?

*Hint:* Replica consistency and data synchronization across two separate business tables are different things.

**Question 11.** What problem can `retryWhen` cause with counter increments?

*Hint:* Re-subscribing and executing the mutation again when the first attempt's outcome is unknown.

**Question 12.** What mechanism backs `@Version` in Spring Data Cassandra?

*Answer:* Optimistic locking via conditional CQL/LWT on supported entities/version fields.

**Question 13.** Is `Mono.zip(writeA, writeB)` an atomic transaction?

*Answer:* No; it only coordinates publishers and does not create cross-table/cross-system atomicity.

**Question 14.** When a `Mono` emits no data, does that mean Cassandra is failing?

*Answer:* No. `Mono.empty()` is distinct from `Mono.error()`.

**Question 15.** When doing HTTP streaming, why inspect proxies and serializers?

*Hint:* Buffering and downstream consumption speed can make actual behavior differ from streaming expectations.

**Question 16.** Why can querying by `customer_id` without `month_bucket` be invalid?

*Hint:* The full composite partition key of the table is `(customer_id, month_bucket)`.

## 22. Pre-production checklist

- **Dependencies:** Spring Boot, Spring Data Cassandra, Java Driver, and Reactor versions are compatible.
- **Connectivity:** Local DC is accurate; contact points/TLS/auth, RF, and topology are verified.
- **Schema:** Controlled migrations; entity mapping matches columns, primary keys, and CQL types.
- **Query-driven:** Repository/template only queries access paths supported by tables/indexes.
- **Reactive API:** `Mono/Flux` end-to-end; no `block()` in WebFlux request paths.
- **Subscriptions:** Avoid manual `subscribe()`; remember cold publishers can re-execute.
- **Backpressure:** Bound queries, page size, and concurrency; do not rely solely on `take/limitRate`.
- **Memory:** Never `collectList()` unbounded queries; select only required columns.
- **Paging:** Cursor/paging state matches the query; do not promise `OFFSET`/`totalPages` unless designed.
- **Data consistency:** Choose CL according to RF/DC; understand read-model lag and replication.
- **Request options:** Define sensible driver timeouts/consistency/page size and Reactor deadlines.
- **Retries:** Classify errors; never blindly retry non-idempotent mutations.
- **Transactions:** Use LWT/CAS for invariants on the right key; use workflows/outbox for cross-table/external effects.
- **Errors:** Distinguish not-found, invalid input, conflict, timeout/unavailable, and mapping bugs.
- **Concurrency:** Cap `flatMap` and fan-out; measure hot partitions and p99.
- **Cancellation:** Do not treat subscription cancellation as rolling back a committed mutation.
- **Security:** Verify tenant/authorization before every query and every cursor page.
- **Tests:** StepVerifier, real Cassandra integration tests, duplicate-subscribe, lost-response timeouts, and paging edge cases.
- **Observability:** HTTP metrics, Reactor errors, driver in-flight/retries, Cassandra latency/IO/compaction.
- **Operations:** Defined SLOs, rate limits, appropriate circuit breakers, load shedding, runbook, and rollback plan.
- **Step scope:** This is STEP_4 knowledge; do not perform a deep STEP_6 Content QA pass on your own.

## References

- [Spring Data Cassandra — Reference](https://docs.spring.io/spring-data/cassandra/reference/): reactive repositories, template, mapping, and Cassandra query operations.
- [Spring Data Cassandra — API](https://docs.spring.io/spring-data/cassandra/docs/current/api/): `ReactiveCassandraRepository`, `ReactiveCassandraTemplate`, `ReactiveCassandraOperations`, and version-specific methods.
- [Spring Data Commons — Reactive Repositories](https://docs.spring.io/spring-data/commons/reference/repositories/core-concepts.html): reactive CRUD/repository abstractions and query methods.
- [Project Reactor — Reference](https://projectreactor.io/docs/core/release/reference/): `Mono`, `Flux`, subscriptions, error handling, `retryWhen`, backpressure, and schedulers.
- [Reactor Test — StepVerifier](https://projectreactor.io/docs/test/release/api/reactor/test/StepVerifier.html): testing Publisher signals.
- [Apache Cassandra — CQL Reference](https://cassandra.apache.org/doc/latest/cassandra/developing/cql/index.html): primary keys, `SELECT`, `LIMIT`, clustering order, and restrictions.
- [Apache Cassandra — Data Modeling](https://cassandra.apache.org/doc/latest/cassandra/developing/data-modeling/): query-driven schema design and partitioning.
- [Apache Cassandra Java Driver 4.x](https://apache.github.io/cassandra-java-driver/): request options, reactive execution, paging, and retry policies.
- [Spring Framework WebFlux](https://docs.spring.io/spring-framework/reference/web/webflux.html): how controllers return reactive publishers and stream responses.

## Conclusion

**`ReactiveCassandraRepository`** lets you describe entity CRUD and query methods using `Mono`/`Flux`; **`ReactiveCassandraTemplate`** provides flexible access through `Query`, `Criteria`, and mapping, helping implement specialized read/write paths without creating an explosion of repository methods. Both pair naturally with Spring WebFlux to process requests asynchronously without tying up threads waiting on I/O when used properly.

However, reactive **does not change Cassandra's data model**: queries still need proper partition keys, clustering order, and CQL `LIMIT`; paging state is not an offset; `collectList()` can exhaust memory; re-subscribing or retrying can re-execute writes; and consistency and LWT still carry inherent distributed limits. When using **SPRING_DATA_CASSANDRA**, start from access patterns, pick repository or template based on required flexibility, keep pipelines non-blocking, cap concurrency, control errors and idempotency, and verify with integration tests and production metrics. That is how you build a scalable, observable, and semantically sound reactive data layer on distributed Apache Cassandra.






