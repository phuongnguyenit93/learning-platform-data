# Choosing Synchronous vs. Reactive Access in Spring Data Couchbase

## 1. Learning Objectives

A Spring application can interact with Couchbase via **synchronous (blocking)** or **reactive (non-blocking)** APIs. Both can read and write JSON documents, access records by document ID, execute SQL++ queries, and leverage Couchbase features. However, they differ in **how execution threads are managed, how results are represented, and how multiple I/O operations are composed**.

This lesson belongs to the **Overview** chapter of the `SPRING_DATA_COUCHBASE` module. After this lesson, you will be able to:

- Distinguish synchronous calls returning values directly from reactive APIs returning `Mono` or `Flux`.
- Understand why reactive improves concurrency under heavy I/O, yet does not automatically make an individual Couchbase operation faster.
- Choose between `CouchbaseRepository`, `CouchbaseTemplate`, and their reactive variants, and know when to use the Couchbase Java SDK.
- Write CRUD services, SQL++ queries, and optimistic-locking updates in both styles.
- Spot common pitfalls: blocking inside WebFlux, misusing `subscribe()`, missing concurrency bounds, and misplaced timeouts or retries.
- Place API selection within bucket/scope/collection design, indexes, TTL, CAS, transactions, consistency, and real-world operations.

In this context, **"reactive" refers to reactive programming**, not Couchbase automatically triggering business actions when data changes.

## 2. Introductory Example: Same Requirement, Two Execution Models

Suppose an e-commerce system receives a request to open a customer's shopping cart. The document has metadata key `cart::u-123` in collection `shop.sales.carts`:

~~~json
{
  "customerId": "u-123",
  "currency": "VND",
  "items": [
    { "sku": "A-100", "quantity": 2, "unitPrice": 120000 },
    { "sku": "B-200", "quantity": 1, "unitPrice": 90000 }
  ],
  "status": "ACTIVE"
}
~~~

A synchronous API might call `repository.findById("cart::u-123")` and receive `Optional<Cart>`. While waiting for Couchbase to respond, **the calling thread is blocked** until a result or error arrives.

A reactive API might call `reactiveRepository.findById("cart::u-123")` and receive `Mono<Cart>`. `Mono` represents an operation that can emit **0 or 1 result**, or an error; I/O execution is coordinated asynchronously once subscribed. The calling thread is free to serve other work while waiting.

~~~mermaid
sequenceDiagram
    participant C as HTTP handler
    participant T as Execution thread
    participant DB as Couchbase
    Note over C,DB: Synchronous
    C->>T: findById(key)
    T->>DB: KV get
    Note over T: Thread waits for result
    DB-->>T: Document / error
    T-->>C: Optional<Cart>
~~~

~~~mermaid
sequenceDiagram
    participant H as WebFlux handler
    participant R as Reactor pipeline
    participant DB as Couchbase
    H->>R: findById(key) -> Mono<Cart>
    R-->>H: Publisher
    Note over R: Subscribe per request
    R->>DB: Asynchronous KV get
    Note over H: Does not hold thread waiting on network
    DB-->>R: Document / error
    R-->>H: onNext/onComplete or onError signal
~~~

These are conceptual diagrams, not exact depictions of every SDK thread or callback. The core point: **blocking** holds a thread waiting on I/O; **non-blocking** models work with signals and callbacks so the runtime schedules efficiently as concurrent network waits grow.

## 3. Comparing Synchronous and Reactive

| Criterion | Synchronous | Reactive |
| --- | --- | --- |
| Invocation style | Call and wait for completion | Build pipeline, execute upon subscription |
| Return types | Entity, `Optional<T>`, `List<T>`, exception | `Mono<T>`, `Flux<T>`, completion/error signals |
| Network waiting | Calling thread typically blocked | Does not hold threads in blocking I/O wait |
| Composing operations | Sequential statements, loops, explicit futures | `map`, `flatMap`, `zip`, `concatMap`, etc. |
| Error handling | `try/catch` at call site | `onErrorResume`, `onErrorMap`, `retryWhen`, error signals |
| Concurrency control | Thread pools, queues, timeouts | Schedulers, concurrency operators, backpressure, timeouts |
| Readability for simple CRUD | Generally straightforward | Requires understanding lifecycles and operators |
| Fit with traditional Spring MVC | Very common | Can integrate, but evaluate benefits carefully |
| Fit with end-to-end WebFlux | Only when blocking is properly isolated | Natural fit for non-blocking model |
| Changes Couchbase queries/indexes | No | No |
| CAS, TTL, transactions, consistency | Must be designed | Still must be designed |

**Do not choose reactive believing it makes `findById` faster.** Gains typically come from thread efficiency when many I/O operations wait concurrently, helping the system sustain throughput under load. If the bottleneck is Query Service CPU, missing indexes, hot documents, or network bandwidth, changing the return type to `Mono` does not fix the root cause.

## 4. Which Corresponding APIs Does Spring Data Couchbase Offer?

| Access Layer | Synchronous API | Reactive API |
| --- | --- | --- |
| Repository | `CouchbaseRepository<T, ID>` | `ReactiveCouchbaseRepository<T, ID>` |
| Template | `CouchbaseTemplate` | `ReactiveCouchbaseTemplate` |
| Java SDK | SDK synchronous API | SDK reactive/async API |
| Single document | `Optional<T>` or entity | `Mono<T>` |
| Multiple documents | `List<T>` or sequential result | `Flux<T>` |

Repositories are convenient for CRUD and derived queries; Templates give more flexibility for programmatic entity operations and queries; direct SDK calls fit when you need KV options, sub-document operations, the Search Service, or specialized SDK capabilities. **The synchronous vs. reactive distinction exists across all three layers**; never confuse "using Template" with "using reactive."

A typical flow:

~~~mermaid
flowchart TD
    S["Application Service"] --> A{"Choose model"}
    A -->|Synchronous| R["CouchbaseRepository / CouchbaseTemplate"]
    A -->|Reactive| RR["ReactiveCouchbaseRepository / ReactiveCouchbaseTemplate"]
    S --> SDKD["Direct SDK if needed"]
    R --> SDK["Couchbase Java SDK"]
    RR --> SDK
    SDKD --> SDK
    SDK --> CB[("Couchbase cluster")]
    CB --> KV["KV by document ID"]
    CB --> Q["SQL++ via query/index"]
~~~

Repository, Template, and SDK can share the same Couchbase cluster. Reading the same document requires **pointing to the exact bucket, scope, collection, and document ID** with compatible mapping rules. Switching API styles does not move documents to a different store.

## 5. Preparing the Example Entity and Configuration

Assume the application configures bucket `shop` and uses collection `sales.carts`. The Cart JSON body maps to a Java POJO:

~~~java
import java.util.List;
import org.springframework.data.annotation.Id;
import org.springframework.data.annotation.Version;
import org.springframework.data.couchbase.core.mapping.Document;
import org.springframework.data.couchbase.core.mapping.Field;

@Document
public class Cart {
    @Id
    private String id;

    @Field
    private String customerId;

    @Field
    private String status;

    @Field
    private List<CartItem> items;

    @Version
    private Long version;

    public Cart() {}

    public String getId() { return id; }
    public void setId(String id) { this.id = id; }

    public String getCustomerId() { return customerId; }
    public void setCustomerId(String customerId) {
        this.customerId = customerId;
    }

    public String getStatus() { return status; }
    public void setStatus(String status) { this.status = status; }

    public List<CartItem> getItems() { return items; }
    public void setItems(List<CartItem> items) { this.items = items; }

    public Long getVersion() { return version; }
    public void setVersion(Long version) { this.version = version; }

    public static class CartItem {
        private String sku;
        private int quantity;
        private long unitPrice;

        public CartItem() {}

        public String getSku() { return sku; }
        public void setSku(String sku) { this.sku = sku; }

        public int getQuantity() { return quantity; }
        public void setQuantity(int quantity) {
            this.quantity = quantity;
        }

        public long getUnitPrice() { return unitPrice; }
        public void setUnitPrice(long unitPrice) {
            this.unitPrice = unitPrice;
        }
    }
}
~~~

- `@Document` and `@Field` participate in object–document mapping.
- `@Id` represents the **document key metadata**, with no need to manually add an `id` field into the body.
- `@Version` integrates optimistic locking via Couchbase **CAS**. It does not open a multi-document transaction.
- To target `sales.carts` instead of `_default._default`, configure scope/collection mapping compatible with your Spring Data version. Configuring only the bucket name is not enough to select that collection.

Dependencies and configuration must match the Spring Boot version in use. Gradle example for a synchronous application:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase'
}
~~~

For an application prioritizing reactive repositories, you can use the reactive starter if provided by your Spring Boot version:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-data-couchbase-reactive'
}
~~~

In practice, you do not need both starters if your chosen stack already provides all required components. Example connection configuration for the bucket:

~~~yaml
spring:
  couchbase:
    connection-string: couchbase://localhost
    username: YOUR_COUCHBASE_USERNAME
    password: YOUR_COUCHBASE_PASSWORD
  data:
    couchbase:
      bucket-name: shop
~~~

These are illustrative configuration values; supply real credentials via runtime secrets or environment variables. The cluster, bucket, scope/collection, and account permissions must be provisioned. Never create a new Couchbase connection per request; use the application-managed, reused beans/clients.

## 6. Synchronous Style: Repository and Service

Defining a repository:

~~~java
import java.util.List;
import org.springframework.data.couchbase.repository.CouchbaseRepository;

public interface CartRepository
        extends CouchbaseRepository<Cart, String> {

    List<Cart> findByStatus(String status);
}
~~~

Synchronous service:

~~~java
import java.util.List;
import java.util.Optional;
import org.springframework.stereotype.Service;

@Service
public class CartService {
    private final CartRepository carts;

    public CartService(CartRepository carts) {
        this.carts = carts;
    }

    public Optional<Cart> getCart(String customerId) {
        return carts.findById("cart::" + customerId);
    }

    public Cart saveCart(Cart cart) {
        return carts.save(cart);
    }

    public List<Cart> activeCarts() {
        return carts.findByStatus("ACTIVE");
    }
}
~~~

`getCart` returns `Optional<Cart>` once the I/O call finishes. `saveCart` returns the saved entity or throws an exception. `activeCarts` returns the full matching list.

**Difference in data paths:**

- `findById("cart::u-123")` knows the exact key → typically KV access.
- `findByStatus("ACTIVE")` filters a JSON field → typically generates SQL++ and needs a matching secondary index.

Example SQL++ index for collection `shop.sales.carts`:

~~~sql
CREATE INDEX ix_carts_status
ON `shop`.`sales`.`carts`(status);
~~~

Index selection depends on the actual query; if Spring Data adds a type discriminator or additional predicates, verify the index with `EXPLAIN`. Simply using a Repository does not make Couchbase create optimal indexes automatically.

### 6.1. When Is Synchronous a Sensible Choice?

- The application runs Spring MVC with the standard request-per-thread model.
- Most operations are straightforward under moderate load, and the team prioritizes readable sequential logic and simple debugging.
- The system relies on many other blocking libraries, so a reactive pipeline would constantly bridge blocking calls.
- Connection pools and thread pools are properly sized, and data access already has appropriate keys/indexes.

**Synchronous does not mean lower quality.** It is the right choice whenever it meets latency, throughput, resource utilization, and maintainability requirements.

## 7. Reactive Style: Repository and Reactor Pipelines

Reactive repository:

~~~java
import org.springframework.data.couchbase.repository.ReactiveCouchbaseRepository;
import reactor.core.publisher.Flux;

public interface ReactiveCartRepository
        extends ReactiveCouchbaseRepository<Cart, String> {

    Flux<Cart> findByStatus(String status);
}
~~~

Reactive service:

~~~java
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@Service
public class ReactiveCartService {
    private final ReactiveCartRepository carts;

    public ReactiveCartService(ReactiveCartRepository carts) {
        this.carts = carts;
    }

    public Mono<Cart> getCart(String customerId) {
        return carts.findById("cart::" + customerId);
    }

    public Mono<Cart> saveCart(Cart cart) {
        return carts.save(cart);
    }

    public Flux<Cart> activeCarts() {
        return carts.findByStatus("ACTIVE");
    }
}
~~~

Return types express **result contracts**:

| Type | Meaning | Example |
| --- | --- | --- |
| `Mono<Cart>` | 0 or 1 cart, or an error | Read by ID, save an entity |
| `Flux<Cart>` | Stream of 0..n carts, or an error | Query multiple carts |
| `Mono<Void>` | Completion or error, no value | Delete document |
| `Mono<List<Cart>>` | Collect a bounded stream into a list | When an API genuinely needs a small, bounded list |

With a reactive Repository, returning `Mono` does not "write to the database immediately" when the Java method returns. Under Reactor's Publisher model, execution is triggered by **subscription**; in WebFlux, the framework subscribes to the value returned by the handler. Never call `subscribe()` inside a service just to fire-and-forget, as that easily loses errors, request lifecycle binding, and transaction coordination.

### 7.1. A Reactive Controller Never Needs `block()`

~~~java
import org.springframework.http.HttpStatus;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/carts")
public class CartController {
    private final ReactiveCartService service;

    public CartController(ReactiveCartService service) {
        this.service = service;
    }

    @GetMapping("/{customerId}")
    public Mono<Cart> get(@PathVariable String customerId) {
        return service.getCart(customerId)
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(
                                HttpStatus.NOT_FOUND,
                                "Cart not found")));
    }
}
~~~

The framework receives `Mono<Cart>` and manages subscription, HTTP response serialization, and error propagation through the pipeline. Apply authentication, authorization, and input validation at the appropriate layer. Deriving a document ID from `customerId` does not guarantee the caller is authorized to view that customer's cart.

### 7.2. `map` vs. `flatMap`

~~~java
Mono<Cart> cartMono = carts.findById("cart::u-123");

// Transform value in memory only, no new Couchbase operation:
Mono<String> status = cartMono.map(Cart::getStatus);

// Chaining a second Couchbase operation must use flatMap:
Mono<Cart> saved = carts.findById("cart::u-123")
        .flatMap(cart -> {
            cart.setStatus("CHECKOUT");
            return carts.save(cart);
        });
~~~

`map` performs a synchronous in-memory transformation. When a lambda returns a `Mono` representing another I/O operation, use `flatMap` to flatten and chain the pipeline. Calling `map(cart -> carts.save(cart))` produces `Mono<Mono<Cart>>` and does not execute the save as intended.

**There is no JPA-style dirty checking.** Whether synchronous or reactive, mutating a Java field does not automatically update Couchbase. You must call `save` or an explicit write operation.

## 8. When Multiple Couchbase Requests Are Needed: Compose Instead of Blocking

Suppose a customer overview page needs to read both the profile and the cart by ID concurrently; the two documents are independent and both keys are known.

Example service with two reactive repositories:

~~~java
import reactor.core.publisher.Mono;

public Mono<CustomerDashboard> loadDashboard(
        String customerId) {

    Mono<Customer> profile = profiles.findById(
            "customer::" + customerId);
    Mono<Cart> cart = carts.findById(
            "cart::" + customerId);

    return Mono.zip(profile, cart)
            .map(tuple -> new CustomerDashboard(
                    tuple.getT1(), tuple.getT2()));
}
~~~

This assumes `profiles` and `carts` are injected and `CustomerDashboard` is a DTO taking both entities. `Mono.zip` subscribes to both Publishers, allowing them to execute concurrently instead of waiting for the profile read to finish before starting the cart read. **If either source completes empty**, `zip` completes without emitting a dashboard; decide whether to supply a default empty cart or fail according to business rules.

In a synchronous service, the straightforward version is:

~~~java
Customer profile = profiles.findById(profileId).orElseThrow();
Cart cart = carts.findById(cartId).orElseThrow();
return new CustomerDashboard(profile, cart);
~~~

These two lines run sequentially on the calling thread unless the application explicitly introduces concurrency. Reactive makes asynchronous composition expressive, though it does not guarantee lower latency for each individual query. When sequential execution is required by business constraints, use `flatMap`/`concatMap` appropriately instead of parallelizing blindly.

## 9. Backpressure, Concurrency Bounds, and Pagination

**Backpressure** in Reactive Streams allows downstream consumers to signal demand. Still, do not assume returning a `Flux` from a SQL++ query makes Couchbase Server produce rows one by one only on demand. Pagination, prefetching, buffering, and query cancellation depend on the client, driver, and underlying API.

Example of loading each document given a list of IDs:

~~~java
import java.util.List;
import reactor.core.publisher.Flux;

public Flux<Cart> loadCarts(List<String> cartIds) {
    return Flux.fromIterable(cartIds)
            .flatMap(
                    id -> carts.findById(id),
                    8 // limit maximum concurrent active inner Publishers
            );
}
~~~

The parameter `8` illustrates concurrency bounding; tune the actual limit based on connection pools, Couchbase capacity, document size, and overall concurrent load. `flatMap` can emit items **out of input order**. If order must be preserved, consider `flatMapSequential` or `concatMap`, trading off throughput/concurrency.

Key guidelines:

- Apply `LIMIT` and proper pagination in SQL++ at the source; never load hundreds of thousands of documents into Java just to filter them.
- `collectList()` buffers all items in memory. Use it only when the stream is known to be finite and small.
- Cap result counts and concurrency for bulk loading tasks.
- When hydrating results from the Search Service, preserve ranking and handle documents deleted between search and KV hydration.
- Monitor query plans, Index/Query Service latency, and heap usage rather than looking only at thread counts.

## 10. Mistakes When Mixing Blocking and Reactive

### 10.1. `Mono.just(blockingCall())` Still Blocks

**Wrong:**

~~~java
Mono<Cart> getCart(String id) {
    return Mono.just(syncRepository.findById(id).orElseThrow());
}
~~~

`findById` runs **eagerly when constructing `Mono.just`**, blocking the calling thread. It does not make the operation non-blocking.

**A transitional workaround when a blocking API cannot yet be replaced** is deferring execution onto a scheduler dedicated to blocking tasks:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Cart> getCartWithLegacyClient(String id) {
    return Mono.fromCallable(
            () -> syncRepository.findById(id).orElseThrow()
    ).subscribeOn(Schedulers.boundedElastic());
}
~~~

This keeps the event loop unblocked, yet it **still consumes a thread waiting on I/O** and relies on a bounded scheduler. For long-lived WebFlux pipelines, use reactive repositories/SDKs rather than offloading every blocking call onto a scheduler.

### 10.2. `block()` Breaks the Pipeline

**Wrong inside a WebFlux handler:**

~~~java
Cart cart = reactiveRepository.findById(id).block();
return cart;
~~~

`block()` waits synchronously for the result and can stall request handling or throw exceptions on non-blocking threads. Instead, return `Mono<Cart>` to WebFlux or compose operators.

### 10.3. Never Call `subscribe()` Manually Inside a Service

**Wrong:**

~~~java
public void updateStatus(Cart cart) {
    carts.save(cart).subscribe();
}
~~~

The method returns before the write is confirmed; errors can be swallowed, and request cancellation or transaction coordination breaks down. **Better:** return `Mono<Cart>` or `Mono<Void>` so the caller composes and subscribes properly.

### 10.4. Choosing the Wrong `Mono` vs. `Flux`

Searching customers by email can return **multiple documents** if uniqueness is not enforced. Declaring `Mono<Customer>` is only valid when the data contract guarantees 0..1 result. For multi-result queries, use `Flux<Customer>` or return a bounded page.

### 10.5. Retrying Without Refreshing Data

On a CAS conflict, blindly retrying the exact same `save(cart)` with the stale version simply repeats the conflict. You must **re-read**, reapply the business change onto the fresh version, and perform a bounded retry without repeating side effects.

## 11. CAS and Optimistic Locking in Both Styles

Suppose two browser tabs add items to the same cart concurrently:

~~~text
T0: Tab A reads cart, CAS=C1
T1: Tab B reads cart, CAS=C1
T2: Tab A adds SKU-X, save -> succeeds, CAS=C2
T3: Tab B adds SKU-Y on stale data, save with C1 -> conflict
~~~

Couchbase manages CAS per document. Spring Data can use `@Version` to detect when a document has changed. This is crucial because reactive flows often drive **high concurrent I/O**, though synchronous services face the exact same race conditions.

Reactive service performing an explicit update:

~~~java
import reactor.core.publisher.Mono;

public Mono<Cart> markCheckout(String customerId) {
    return carts.findById("cart::" + customerId)
            .switchIfEmpty(Mono.error(
                    new IllegalArgumentException("Cart not found")))
            .flatMap(cart -> {
                cart.setStatus("CHECKOUT");
                return carts.save(cart);
            });
}
~~~

When `save` fails with an optimistic locking error, handle the error signal per API contract: return HTTP 409, ask for a refresh, or perform a bounded retry. You can use `Mono.defer` so **each retry re-reads and reapplies the mutation**, rather than retrying a write with the stale entity. Still, retry only when the operation is idempotent and will not duplicate payments, debits, or notifications.

With the SDK, pass CAS options on `replace` or sub-document operations. Using the reactive SDK does not bypass the need for CAS, TTL, or durability protection.

## 12. SQL++, Secondary Indexes, and Query Consistency

When key `cart::u-123` is known, both synchronous and reactive Repositories can use KV **without needing a secondary index**. When you need "all ACTIVE carts updated in the last 24 hours", you must query by fields, typically via SQL++ and an appropriate index.

Illustrative SQL++ example (not guaranteed to be the exact SQL++ generated by Spring Data):

~~~sql
SELECT META(c).id AS documentId,
       c.customerId, c.status, c.updatedAt
FROM `shop`.`sales`.`carts` AS c
WHERE c.status = "ACTIVE"
  AND c.updatedAt >= $fromTime
ORDER BY c.updatedAt DESC
LIMIT 50;
~~~

A starter index might be:

~~~sql
CREATE INDEX ix_carts_status_updated
ON `shop`.`sales`.`carts`(status, updatedAt DESC);
~~~

Here `updatedAt` is business data that **the application must populate** if you want to query on it; Couchbase does not automatically inject that field into every JSON body. Real index design should check `EXPLAIN`, generated queries, discriminator predicates, and selectivity.

**Reactive does not alter how secondary indexes update.** After a KV write, a SQL++ query using default scan consistency may temporarily omit the new document. When read-your-writes is required in queries, evaluate options like `request_plus` or mutation-state/token consistency where supported by your API and version, and measure the latency impact. The same applies to Search Service queries since Search indexes update independently: they do not become synchronous simply because the client returns a `Flux`.

## 13. Timeouts, Cancellation, Error Handling, and Observability

In synchronous code, Couchbase operations complete with a value or throw an exception. In reactive code, errors flow through **`onError`**; timeouts and cancellation must also propagate cleanly through the pipeline.

Example enforcing a timeout at the service boundary:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;

public Mono<Cart> getCartWithTimeout(String id) {
    return carts.findById(id)
            .timeout(Duration.ofSeconds(2));
}
~~~

`timeout` emits an error if no signal arrives within the deadline. However, do not assume cancelling a Publisher immediately aborts a running query on the server; **SDK/request-level timeouts**, cancellation propagation, and application retry policies must be evaluated together.

Handle errors by category:

- Document not found: map to 404 or an absent value per contract; `Mono.empty()` is not always an error.
- CAS conflict: return 409 or run a controlled retry after re-reading.
- Timeout/connection error: apply bounded retry with backoff when operations are safe to retry.
- Query/index error: check indexes, permissions, SQL++ syntax, and query plans; never turn every error into an empty list.
- Authentication/authorization error: report appropriately without logging credentials or sensitive data.

**Never use `onErrorResume(e -> Mono.empty())` as a catch-all.** That hides system failures behind fake "no data" responses.

Operational metrics to monitor:

| Metric | Helps Answer |
| --- | --- |
| Request rate, p50/p95/p99 latency | Is the system meeting SLAs under load? |
| Active requests, thread/scheduler queue counts | Are threads blocked or schedulers saturated? |
| KV latency and timeouts | Is the Data Service or network degraded? |
| SQL++ query latency, index scans/fetches | Are indexes actually serving the queries? |
| CAS conflict rate | Which documents experience write contention? |
| Error rate and retry count | Are retry policies amplifying load? |
| CPU/heap/GC and cluster resources | Is the bottleneck in the app or Couchbase? |

## 14. TTL, Durability, and Transactions Are Independent of Reactive

### 14.1. TTL

TTL/expiry is metadata enabling automatic document expiration, useful for sessions, temporary codes, or guest carts per product rules. Merely adding an `expiresAt` JSON field does not turn it into real expiry. In both synchronous and reactive APIs, check expiry options, whether updates preserve or reset existing expiry, and exact behavior per SDK/Spring Data version.

### 14.2. Durability

Durability governs write persistence acknowledgment guarantees when a mutation succeeds. Choose it based on risk and business requirements, regardless of whether a method returns an entity directly or `Mono<Entity>`. Higher durability levels can increase latency and impact throughput.

### 14.3. Transactions

A single `save` on one document differs from a multi-document transaction. Creating an order while deducting inventory requires an appropriate transaction or compensating workflow. Couchbase offers transaction APIs in supported versions, but **do not assume placing `@Transactional` on a reactive service puts every `Mono`/`Flux` inside the same transaction**. Verify transaction managers, transaction boundary placement, and integration support for your exact Spring Data/SDK/Server versions.

### 14.4. CAS and Reactive Concurrency

Reactive makes it easy to generate high concurrent I/O; it does not make concurrent updates serializable. Consumer counts, `flatMap` concurrency, and optimistic locking must be designed together with domain invariants. For a heavily edited cart, throughput may be capped by **a single hot document** rather than thread count.

## 15. Decision Guide

Choose based on **your workload and current architecture**, rather than technology buzzwords.

~~~mermaid
flowchart TD
    A{"Which model does the app use?"}
    A -->|Spring MVC, mostly blocking dependencies| B["Prefer synchronous APIs"]
    A -->|WebFlux or non-blocking I/O pipeline| C{"Do key dependencies have reactive APIs?"}
    C -->|Yes| D["Prefer Reactive Repository/Template/SDK"]
    C -->|Not enough yet| E["Isolate blocking temporarily; consider migration"]
    B --> F["Measure latency/throughput/thread usage"]
    D --> F
    E --> F
    F --> G{"Primary bottleneck?"}
    G -->|Index / SQL++ / Couchbase Server| H["Optimize queries, indexes, and cluster"]
    G -->|Too many threads waiting on I/O| I["Evaluate reactive pipeline"]
    G -->|CAS conflicts / hot keys| J["Review aggregates and concurrency"]
~~~

### 15.1. Selection Matrix for Real-World Cases

| Case | Recommendation | Rationale |
| --- | --- | --- |
| Internal CRUD app, dozens of req/s, Spring MVC | Synchronous Repository | Simple and sufficient if metrics meet targets |
| WebFlux API serving many independent network-bound requests | Reactive Repository/Template | Leverages non-blocking waits on Couchbase |
| Synchronous batch job integrating many blocking JDBC/SDK calls | Synchronous or controlled parallelism | Avoid rewriting an entire pipeline just for one dependency |
| API reading profile and cart concurrently | Reactive with `Mono.zip` if stack fits | Clean composition of independent I/O |
| Slow SQL++ query due to missing index | Fix indexes and query plan | Switching to reactive does not fix it |
| Cart saves hitting frequent CAS conflicts | Redesign aggregates and conditional retries | Concurrency model matters more than API style |
| Search + hydrating 100 results | Reactive with concurrency limits/pagination | Avoid firing 100 unbounded concurrent KV requests |
| Service requiring multi-document transactions | Verify transaction support in current versions | Confirm semantics before picking call style |

**Questions to answer before deciding:**

1. Is the system genuinely thread-starved from waiting on I/O?
2. Do primary dependencies (HTTP, database, message broker) offer end-to-end non-blocking APIs?
3. Do real queries hit KV or SQL++? Are indexes already appropriate?
4. What maximum result sizes and concurrency limits must be enforced?
5. Which mutations require CAS, TTL, durability, or transactions?
6. Is the team equipped to debug operator chains, cancellation, timeouts, and reactive errors?
7. What load-test results demonstrate better behavior under representative traffic?

## 16. Practice Exercise

An online learning application uses Couchbase to store student profiles, learning progress, and access sessions. There are four scenarios:

1. **MVC API loading progress by `(studentId, courseId)`.** Document key is known, low traffic.
2. **WebFlux API concurrently loading profile and 5 most recent courses.** Requires field query needing an index.
3. **Background processor updating lesson progress from multiple devices.** One document may receive competing writes.
4. **Temporary session expires after 15 minutes.** Users must not be able to use expired sessions.

Choose the API and mechanisms for each scenario.

| Scenario | Suggested Solution | Points to Verify |
| --- | --- | --- |
| 1 | Synchronous Repository `findById` using deterministic key | No need for reactive without thread pressure |
| 2 | Reactive Repository/Template, compose `zip`/`flatMap` and paginated query | Indexes, empty/error handling, concurrency limits |
| 3 | `@Version`/CAS, re-read, and bounded retry | Prevent lost updates; preserve "progress never goes backward" invariant |
| 4 | Real TTL/expiry on the session document | Update behavior and session validation correctness |

### Self-Check Questions

**1.** Does `Mono<Cart>` mean `findById` runs faster than `Optional<Cart>`?

*No. `Mono` models an asynchronous result contract; performance still depends on I/O, indexes, load, and runtime.*

**2.** Why is `Mono.just(syncRepository.findById(id))` not non-blocking?

*Because the synchronous call executes eagerly before `Mono` is even created.*

**3.** Should you call `subscribe()` inside a service to "make sure the save runs"?

*Usually no. Return the Publisher to the orchestrating layer so the framework or proper boundary subscribes and handles errors.*

**4.** Does `flatMap` preserve result order when multiple inner Publishers run concurrently?

*Not guaranteed. If ordering matters, consider `flatMapSequential`/`concatMap` and accept the trade-offs.*

**5.** When `@Version` reports a conflict, is retrying the same `save` with the stale entity enough?

*No. Re-read fresh state, reapply the change safely, and bound retry attempts.*

**6.** Does a reactive API cause secondary indexes to update immediately when `save` completes?

*No. SQL++/Search query consistency must be designed separately.*

## 17. Conclusion

**Synchronous and reactive are two ways of organizing I/O waiting and coordination with Couchbase**, not two different databases. For ID-based CRUD in Spring MVC or moderate-load services, synchronous `CouchbaseRepository` is typically simple and appropriate. In WebFlux or high-concurrency I/O applications, `ReactiveCouchbaseRepository`, `ReactiveCouchbaseTemplate`, and the reactive SDK help build non-blocking pipelines, model results with `Mono`/`Flux`, and control concurrency.

Whichever style you choose, the Spring Data Couchbase access layer still requires sound design for **bucket/scope/collection, document IDs, SQL++ indexes, CAS, TTL, transactions, consistency, timeouts, and authorization**. The best choice comes from workload characteristics and operational telemetry: reactive improves thread utilization during network waits, while indexes, document design, and business invariants ultimately govern fast and accurate data access.
