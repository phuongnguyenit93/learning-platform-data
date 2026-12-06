# Choosing WebFlux Based on I/O Model and Dependency Ecosystem

A REST API aggregates data from PostgreSQL, an inventory service, and a pricing service. As concurrency grows, the team considers **Spring WebFlux** instead of MVC. However, if dependencies still use JDBC/JPA or synchronous SDKs, changing a controller to return **Mono** does not turn I/O into non-blocking I/O. WebFlux delivers value when many requests are waiting on genuinely asynchronous I/O.

This lesson belongs to the **Spring WebFlux** chapter of **INTEGRATION_API_REST**, combining HTTP contracts, Java/Spring, security, and testing. The focus is on the **stack selection decision**, not syntax conversion.

## 1. Objectives and Technology Selection Principles

After this lesson, you will be able to:

1. Distinguish the **thread-per-request model** commonly used in Spring MVC from the **event-loop/non-blocking I/O** model of WebFlux.
2. Identify **I/O-bound**, **CPU-bound**, and streaming workloads, along with limits imposed by connection pools and downstream services.
3. Audit the compatibility of **JDBC/JPA, R2DBC, WebClient, SDKs, and message brokers** before committing to a stack.
4. Use **Mono, Flux, flatMap, zipWhen, and boundedElastic** in the right contexts; avoid blocking the event loop and unbounded fan-out.
5. Design reactive HTTP APIs with authentication, tenant isolation, error mapping, timeouts, backpressure, and idempotency.
6. Measure and test concurrency, cancellation, data integrity, authorization, and dependency failure behavior using **WebTestClient/StepVerifier**.

**Choose WebFlux when most waiting time is non-blocking I/O, there is a genuine concurrency/streaming need, and dependencies support it**. With synchronous JPA/JDBC, **MVC remains a reasonable choice**.

## 2. How Does an HTTP Request Consume Resources?

### 2.1. MVC and WebFlux Differ in How They Wait for I/O

Synchronous Spring MVC uses a **Servlet worker thread**: when making a blocking JDBC/HTTP call, the thread waits for the response. Servlet also has async APIs, but this model typically holds one worker per in-flight request.

WebFlux is built on **Reactive Streams** and can run on **Reactor Netty** or non-blocking Servlet containers. The event loop resumes a request when I/O signals readiness, instead of holding a thread while waiting on the network.

~~~mermaid
flowchart TB
    subgraph MVC["Spring MVC + blocking dependencies"]
        A["Request A"] --> TA["Worker A waits on JDBC"]
        B["Request B"] --> TB["Worker B waits on HTTP"]
        C["Request C"] --> TC["Worker C waits on HTTP"]
    end
    subgraph WEBFLUX["WebFlux + non-blocking dependencies"]
        R1["Request A/B/C"] --> E["Event loop"]
        E --> IO["R2DBC / WebClient async I/O"]
        IO --> E
    end
~~~

This diagram is illustrative only. **WebFlux does not increase throughput infinitely**: DB pools, rate limits, CPU, memory, and network remain constraints.

### 2.2. High Concurrency Does Not Mean High CPU

At **1,000 requests/second**, an average duration of **0.4 seconds** corresponds to roughly **400 concurrent requests** in steady state (Little's Law). Non-blocking helps when requests are mostly waiting on I/O; if the work is mostly computation, **CPU remains the bottleneck**.

Measure **p95/p99, throughput, threads, CPU, GC, heap, pools, and downstream throttling**; do not benchmark "hello world".

### 2.3. Reactive Streams and Backpressure

**Mono<T>** emits at most one element, while **Flux<T>** emits 0..N. The subscriber signals **demand** so the publisher regulates its emission rate, reducing the risk of unbounded buffering.

**Reactor backpressure does not automatically propagate end-to-end** across all SDKs, HTTP connections, or brokers. A 100 MB response or a source that does not honor demand still requires size limits, buffer bounds, and rate control.

## 3. Decision Matrix: When Does WebFlux Add Value?

| Scenario | Spring MVC | Spring WebFlux | Recommended Direction |
|---|---|---|---|
| Small CRUD, stable JDBC/JPA | Very suitable | Easily becomes a reactive facade around blocking DB | **MVC** is usually simpler |
| Aggregating multiple remote APIs with non-blocking clients | Can use async, but management is complex | Good for composition/timeout/cancellation | **Consider WebFlux** |
| Thousands of long-lived SSE/stream connections | Has streaming/async support | Reactor pipeline and non-blocking are convenient | **WebFlux is worth testing** |
| CPU-bound: PDF rendering, compression, encryption | Needs a dedicated executor | Still needs a dedicated executor/worker | Do not choose just because it is reactive |
| Complex JPA entity graphs, imperative transactions | Broad library support | Mixing JPA into the event loop is wrong | **MVC** or split into a separate service |
| Most partner SDKs only have blocking APIs | Reasonable to use directly | Must isolate onto a scheduler/pool | Analyze migration cost |
| Low load, team familiar with imperative style | Easy to read/debug | Unnecessary abstraction | **MVC** |
| Suitable R2DBC, WebClient, and reactive security/data available | Can still use reactive client | End-to-end reactive is viable | **WebFlux** is a strong candidate |

**There is no rule of thumb like "at X requests/second you must use WebFlux"**. The threshold depends on wait time, thread configuration, dependency characteristics, memory budget, and SLOs. Base the decision on **production-like benchmarks and the entire dependency graph**, not just the controller.

### 3.1. Do Not Overlook MVC with Virtual Threads

On **Java 21+**, compatible Spring Boot versions can configure virtual threads for Servlet applications, keeping blocking code readable while reducing the cost of holding platform threads during waits. Example configuration in supported versions:

~~~yaml
spring:
  threads:
    virtual:
      enabled: true
~~~

Virtual threads do not make JDBC/SDKs non-blocking, do not increase DB connections, or remove rate limits; watch out for pinning. Compare **standard MVC, MVC with virtual threads, and WebFlux** under identical load.

## 4. Audit the Dependency Ecosystem Before Switching Stacks

**The first question is not "does the controller return Mono?" but "do any I/O stages block a thread?"**

| Component | Non-blocking/Reactive Direction | What to Check |
|---|---|---|
| HTTP client | **WebClient** / Reactor Netty or async connector | Timeouts, connection pool, TLS, circuit breaker |
| SQL | **Spring Data R2DBC** + R2DBC driver | DB/driver support, queries/transactions, mapping differs from JPA |
| Existing SQL | **JDBC/JPA/Hibernate ORM** | **Blocking**; `@Repository` does not make it reactive |
| MongoDB | Spring Data Reactive MongoDB with reactive driver | Do not confuse with synchronous `MongoTemplate` |
| Redis | `ReactiveRedisTemplate` with an appropriate driver | Verify whether the actual operations/pipelines are non-blocking |
| Messaging | Verified reactive connector or async adapter | Consumer ack, demand, and backpressure do not map automatically |
| Cloud/payment SDK | Check real async client APIs | Many APIs wrap `CompletableFuture` or block; measure behavior |
| Cache / filesystem | Check specific client API and driver | Disk/file scans/serialization may still be blocking/CPU-heavy |
| Authentication | Spring Security WebFlux | Reactor Context, tenant, and security propagation |
| Metrics/tracing | Micrometer Observation / Reactor integration | Context propagation and cardinality |

**R2DBC is not reactive JPA**: persistence context, lazy loading, and transactions behave differently. Migrating a JPA codebase carries significant cost.

**WebClient can be used in MVC**. When both **spring-boot-starter-webflux** and **spring-boot-starter-web** are present, Boot usually selects **MVC** by default; verify the application type. Importing `Mono` does not determine the runtime.

### 4.1. Audit Along the Actual Request Path

~~~text
GET /v1/products/{id}
  -> JWT verify                     Small CPU
  -> PostgreSQL product lookup       Blocking JDBC? or async R2DBC?
  -> Inventory HTTP                  Blocking RestTemplate? or WebClient?
  -> Promotion rules                 CPU / cache / remote?
  -> JSON response                   Serialize CPU
~~~

Document each dependency: **blocking?**, p95/p99 latency, connection limits, cancellation support, timeout, retry/idempotency, observability, alternative libraries, and migration cost. A route with **a single long blocking JDBC stage** may still require threads from `boundedElastic` even if every other stage returns `Mono`; overall system throughput will then remain bounded by the threads/connections of that blocking stage.

## 5. Reactor Programming Mindset: Composition Instead of Waiting for Results

In WebFlux, a handler typically **returns a Publisher describing the work**. The framework subscribes to the publisher to produce the HTTP response; code does not need to call `subscribe` directly in the controller.

~~~java
// Reactive: describe the pipeline, do not block a thread to get the result.
Mono<ProductView> result = products.findByIdAndTenantId(id, tenantId)
        .flatMap(product -> stockClient.load(tenantId, product.id())
                .map(stock -> new ProductView(
                        product.id(), product.name(), product.priceMinor(),
                        product.currency(), stock.available())));
return result;
~~~

Choose operators by intent:

| Operator | Use When | Common Pitfalls |
|---|---|---|
| **map** | Short, synchronous transformation that does not return a publisher | Calling JDBC, `Thread.sleep`, or synchronous APIs inside |
| **flatMap** | Function creates a new Mono/Flux, asynchronous I/O | Unbounded fan-out of too many requests |
| **concatMap** | Sequential processing is needed and order within a Flux must be preserved | Lower throughput than parallel if business logic does not require ordering |
| **zip / zipWhen** | Combining results from multiple sources | An empty Mono can cause `zip` to emit nothing |
| **onErrorResume** | Policy-driven recovery on error | Masking errors as misleading "success" data |
| **timeout** | Limiting wait time for a pipeline segment | Cancellation does not guarantee external side-effect rollback |
| **retryWhen** | Bounded retry for classified errors | Repeating non-idempotent POSTs, amplifying load |
| **doOnNext/doOnError** | Safe observation/logging | Mistaking it for a place to execute exactly-once side effects |

A "cold" Publisher typically executes I/O upon subscription; subscribing again may invoke the DB/HTTP call again. Write side effects require an operation ID/idempotency.

### 5.1. Why Is block() Dangerous on the Event Loop?

~~~java
// Anti-pattern inside a WebFlux request pipeline:
ProductRow row = productRepository.findById(id).block();
~~~

**block()** blocks the thread until the Mono terminates; on non-blocking threads managed by Reactor, it is typically detected and throws an error such as **IllegalStateException**. Even if a configuration allows it to run, it negates the benefits of the event loop and can cause bottlenecks or deadlocks when tasks depend on the same executor.

Also avoid **Thread.sleep**, JDBC/JPA, synchronous HTTP libraries, large file reads/writes, or heavy CPU work directly inside **map** on a pipeline running on the event loop. Do not assume wrapping with **Mono.just(blockingCall())** is reactive: the blocking call already executed **before** the Mono was created.

### 5.2. When You Must Call a Blocking Library

During a transition phase, blocking I/O can be isolated onto a dedicated scheduler:

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<LegacyRecord> record = Mono.fromCallable(
            () -> legacyJdbcClient.loadById(id))
        .subscribeOn(Schedulers.boundedElastic());
~~~

**fromCallable** defers the invocation; **subscribeOn(boundedElastic)** shifts the blocking work onto a bounded worker pool. This is a **bridging workaround with overhead**, not a way to make JDBC non-blocking. `boundedElastic` has thread/queue limits; if too many blocking calls accumulate, latency and memory still increase. Measure scheduler saturation and connection pool usage separately; for a route that is predominantly blocking, **keeping MVC** may be simpler and more reliable.

**publishOn** switches the scheduler for signals downstream of where it is placed; **subscribeOn** affects where the upstream source subscribes. Do not add schedulers arbitrarily after every `map`: context switching adds overhead and hurts observability.

### 5.3. Bounding Fan-Out and In-Memory Data

~~~java
Flux<ProductView> views = Flux.fromIterable(productIds)
        .flatMap(id -> catalog.findVisible(tenantId, id), 8);
~~~

The parameter **8** here limits the number of inner publishers subscribed concurrently within `flatMap`. It is not sufficient to replace **connection pools, HTTP rate limits, and global concurrency limits**, but serves as a pipeline-level control. If result ordering must be preserved, use **flatMapSequential** or **concatMap** as required. Avoid **collectList()** on an unbounded Flux: it holds everything in RAM, eliminating streaming benefits.

## 6. Spring WebFlux REST API Example with Non-Blocking Dependencies

Scenario: **GET /v1/products/{id}** reads a tenant-scoped product from PostgreSQL via **R2DBC**, then calls the inventory service via **WebClient**. Only data belonging to the authenticated principal may be read; resources outside the tenant may be hidden with **404**. The example uses Spring Boot 3, Java 17, Spring Data R2DBC, and reactive Spring Security; the code consists of snippets that must be integrated with an actual schema, database, and identity setup.

~~~http
GET /v1/products/41ea9158-1338-4868-ac5d-ac04b2c6c7c0 HTTP/1.1
Host: api.example.test
Authorization: Bearer <access-token>
Accept: application/json
~~~

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: no-store

{
  "id": "41ea9158-1338-4868-ac5d-ac04b2c6c7c0",
  "name": "Camera A",
  "priceMinor": 3590000,
  "currency": "VND",
  "available": 12
}
~~~

### 6.1. Reactive Repository

~~~java
import java.util.UUID;
import org.springframework.data.annotation.Id;
import org.springframework.data.relational.core.mapping.Table;
import org.springframework.data.repository.reactive.ReactiveCrudRepository;
import reactor.core.publisher.Mono;

@Table("products")
record ProductRow(
        @Id UUID id, UUID tenantId, String name,
        long priceMinor, String currency) {}

interface ProductRepository
        extends ReactiveCrudRepository<ProductRow, UUID> {
    Mono<ProductRow> findByIdAndTenantId(UUID id, UUID tenantId);
}

record StockView(long available) {}
record ProductView(
        UUID id, String name, long priceMinor,
        String currency, long available) {}
~~~

The R2DBC driver must support the chosen database and Spring Data mapping. **ReactiveCrudRepository** returns a Publisher, but the query must be backed by an index on **tenant_id + id** and a bounded connection pool; reactive method names do **not** automatically guarantee isolation or authorization.

### 6.2. WebClient and Service Composition

~~~java
import java.time.Duration;
import java.util.UUID;
import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@Service
class CatalogService {
    private final ProductRepository products;
    private final WebClient inventory;

    CatalogService(ProductRepository products,
            @Qualifier("inventoryWebClient") WebClient inventory) {
        this.products = products;
        this.inventory = inventory;
    }

    Mono<ProductView> findVisible(UUID tenant, UUID id) {
        return products.findByIdAndTenantId(id, tenant)
                .flatMap(row ->
                    inventory.get()
                        .uri("/v1/tenants/{tenant}/stock/{id}",
                                tenant, row.id())
                        .retrieve()
                        .bodyToMono(StockView.class)
                        .timeout(Duration.ofSeconds(2))
                        .map(stock -> new ProductView(
                                row.id(), row.name(),
                                row.priceMinor(), row.currency(),
                                stock.available())));
    }
}
~~~

The **inventoryWebClient** bean must be configured with a **trusted base URL, TLS, connection limits, network timeouts, and service-to-service credentials**. Downstream must verify the corresponding tenant/resource; a path containing `tenantId` does not protect data by itself. The 2-second timeout here is an **operator limit**, not a replacement for production connect/read timeouts.

### 6.3. Controller and Security Principal

~~~java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/v1/products")
class CatalogController {
    private final CatalogService catalog;
    private final TenantResolver tenants;

    CatalogController(CatalogService catalog, TenantResolver tenants) {
        this.catalog = catalog;
        this.tenants = tenants;
    }

    @GetMapping("/{id}")
    Mono<ProductView> get(
            @PathVariable UUID id,
            @AuthenticationPrincipal Jwt jwt) {
        UUID tenant = tenants.resolveValidatedTenant(jwt);
        return catalog.findVisible(tenant, id)
                .switchIfEmpty(Mono.error(
                        new ResponseStatusException(HttpStatus.NOT_FOUND)));
    }
}

interface TenantResolver {
    UUID resolveValidatedTenant(Jwt jwt);
}
~~~

`TenantResolver` must determine the tenant from a **verified JWT with issuer/audience/claims validation**, never from client query parameters or request body. When a product does not belong to the tenant, the lookup returns `Mono.empty` and the API hides the resource with **404**; when downstream inventory fails, it must **not** turn that error into a 404 product-not-found response. Dependency errors must be mapped to HTTP **502/503/504** according to the hop and error type, with safe Problem Details.

### 6.4. Reactive Security Configuration

~~~java
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
class ReactiveApiSecurity {
    @Bean
    SecurityWebFilterChain webFilterChain(ServerHttpSecurity http) {
        return http
                .authorizeExchange(ex -> ex
                    .pathMatchers(HttpMethod.GET, "/v1/products/**")
                        .hasAuthority("SCOPE_catalog:read")
                    .anyExchange().authenticated())
                .oauth2ResourceServer(oauth2 ->
                    oauth2.jwt(Customizer.withDefaults()))
                .build();
    }
}
~~~

The code assumes an OAuth2 JWT resource server and omits details such as CORS, CSRF policy, issuer/audience validation, rate limiting, and error handlers. If using **cookies/sessions for write operations**, CSRF still needs to be evaluated; do not disable CSRF blindly just because the API uses WebFlux. Route scopes and **row-level tenant checks** in the service protect **two different layers**.

## 7. Resilience and HTTP Error Contracts in the Pipeline

**Non-blocking** does not mean **never timing out**. Clients must configure **connect/response timeouts** on the WebClient connector, an overall service deadline, connection pools, and retry limits. The **timeout(Duration)** operator protects a publisher segment; it does not replace socket settings, load policies, or cancel external side effects.

Example mapping a known timeout into an intentional error:

~~~java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import reactor.core.publisher.Mono;

Mono<StockView> loadStock(Mono<StockView> remote) {
    return remote.timeout(Duration.ofSeconds(2))
            .onErrorMap(TimeoutException.class,
                    ex -> new InventoryTimeoutException());
}

class InventoryTimeoutException extends RuntimeException {}
~~~

Response following **Problem Details (RFC 9457)**:

~~~http
HTTP/1.1 503 Service Unavailable
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/inventory-unavailable",
  "title": "Inventory is temporarily unavailable",
  "status": 503,
  "code": "INVENTORY_TIMEOUT"
}
~~~

**503** is a suitable choice if inventory is temporarily unavailable; at a gateway, invalid upstream responses or timeouts may also lead to **502/504**. Do not return **404 PRODUCT_NOT_FOUND** when the DB finds the product but inventory times out. Never send stack traces, internal URLs, or credentials in a `ProblemDetail`.

### 7.1. Retries Must Classify Requests

~~~java
import reactor.util.retry.Retry;
import java.time.Duration;

Mono<StockView> retried = inventoryCall()
        .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
                .jitter(0.5)
                .filter(this::isRetryableTransportOrUpstreamError));
~~~

The example assumes **inventoryCall()** and the predicate **isRetryableTransportOrUpstreamError** are implemented separately; at most two retries **after the initial attempt**. Add an **overall deadline** and retry budget, and avoid having the client, gateway, and backend all retry simultaneously and multiply attempts. `GET` is usually idempotent, yet you still should not retry 400/401/403 or trigger a retry storm when upstream is overloaded.

For a `POST` creating orders or refunds, **retryWhen** will **resubscribe**, which can repeat side effects if the server lacks an `Idempotency-Key` + unique operation record. Even for `GET`, data may change between attempts, so the final result is not guaranteed to be identical across retries. Do not use **onErrorResume** to return a fabricated `stock=0` on infrastructure errors, as that distorts business semantics.

### 7.2. Reactor Context and Tracing

In a reactive pipeline, execution can switch threads. A self-managed **ThreadLocal** is no longer a safe default place to retrieve principal, tenant, or trace ID; reactive Spring Security uses **Reactor Context** for `SecurityContext`. Use **@AuthenticationPrincipal**, **ReactiveSecurityContextHolder**, or framework-supported context propagation mechanisms rather than reading authentication from an arbitrary `ThreadLocal` inside `map`.

Every outbound call needs tracing metadata and service auth per policy, but **do not log JWTs, API keys, or personal payloads**. Tag metrics by route template, method, and status, avoiding high-cardinality labels like raw `productId` or `userId`.

## 8. Reactive Database Transactions and Consistency

With **R2DBC**, transactions can be coordinated using **ReactiveTransactionManager** and **TransactionalOperator**. Unlike imperative transactions tied to thread-bound resources, a reactive transaction is bound to the subscription's **Reactor Context**.

~~~java
import java.util.UUID;
import org.springframework.http.HttpStatus;
import org.springframework.r2dbc.core.DatabaseClient;
import org.springframework.transaction.reactive.TransactionalOperator;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

class StockReservation {
    private final DatabaseClient db;
    private final TransactionalOperator tx;

    StockReservation(DatabaseClient db, TransactionalOperator tx) {
        this.db = db;
        this.tx = tx;
    }

    Mono<Long> reserve(UUID tenant, UUID product, long qty) {
        if (qty <= 0) {
            return Mono.error(new ResponseStatusException(
                    HttpStatus.BAD_REQUEST, "Invalid quantity"));
        }
        return db.sql("""
                UPDATE inventory
                   SET available = available - :qty
                 WHERE tenant_id = :tenant
                   AND product_id = :product
                   AND available >= :qty
                """)
                .bind("qty", qty)
                .bind("tenant", tenant)
                .bind("product", product)
                .fetch().rowsUpdated()
                .flatMap(count -> count == 1
                    ? Mono.just(count)
                    : Mono.error(new ResponseStatusException(
                            HttpStatus.CONFLICT, "Insufficient stock")))
                .as(tx::transactional);
    }
}
~~~

There is only a single `UPDATE` in this example, so the transaction is shown to illustrate the reactive boundary; with multiple related operations, **all of them must run within the same managed pipeline/connection**. Do not mix in JPA/JDBC calls expecting them to automatically join the R2DBC transaction. Spring can support **@Transactional** on methods returning reactive types when an appropriate reactive transaction manager is configured; subscription boundaries must still be verified.

**Concurrency races must be prevented at the DB** using conditional updates, unique constraints, or optimistic locking. **Cancellation when a client disconnects does not guarantee that an uncommitted transaction or external side effect is rolled back**. For write operations, you still need **operation identity/idempotency, outbox, and reconciliation** according to business requirements.

## 9. Streaming: Where Flux Has a Clearer Advantage

A **Server-Sent Events (SSE)** endpoint sends long-lived state changes:

~~~java
import org.springframework.http.MediaType;
import org.springframework.http.codec.ServerSentEvent;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Flux;

record EventView(String id, String type, String message) {}

interface AuthorizedEventFeed {
    Flux<EventView> streamForCurrentUser();
}

@RestController
class EventController {
    private final AuthorizedEventFeed feed;
    EventController(AuthorizedEventFeed feed) { this.feed = feed; }

    @GetMapping(value = "/v1/events",
                produces = MediaType.TEXT_EVENT_STREAM_VALUE)
    Flux<ServerSentEvent<EventView>> events() {
        return feed.streamForCurrentUser()
                .map(item -> ServerSentEvent.<EventView>builder()
                        .id(item.id())
                        .event(item.type())
                        .data(item)
                        .build());
    }
}
~~~

**feed** must enforce the subscriber's permissions in the reactive security context and scope data by tenant. Verify whether proxies buffer SSE, timeouts/heartbeats, concurrent connection counts, memory, slow-client behavior, and **Last-Event-ID** replay if required by the contract. When the client disconnects, the subscription is typically cancelled, but upstream message sources or work already running in other systems may continue.

For ordinary REST lists, **Flux does not replace pagination**. Large collection APIs should still use **limit/cursor, Link next, max page size**, and cache/ETag where appropriate. Streaming an unbounded dataset under a normal JSON `GET` often causes issues for clients, gateways, and observability; choose SSE/NDJSON/streaming media types when the contract truly requires them.

## 10. Testing, Benchmarking, and Deployment Decisions

| Test | How to Perform | Evidence |
|---|---|---|
| HTTP/auth | WebTestClient `GET` missing token, wrong scope token | 401/403, no data leak |
| Tenant isolation | Product ID belonging to another tenant | 404, no stock call made for unauthorized data |
| Reactive composition | Mock R2DBC + downstream HTTP | `StepVerifier` confirms values, completion, and errors |
| Timeout | Hold inventory unresponsive | 503/Problem Details per policy, no fabricated stock |
| Blocking detection | High load and blocking detection tools | No JDBC/`Thread.sleep` on event loop |
| Retry | Downstream 503/timeout, many concurrent requests | Bounded attempts/deadline, no retry storm |
| Slow client/stream | Slow SSE consumer then disconnect | Stable memory, observed subscription/cancellation |
| Realistic load | Compare MVC, MVC virtual threads, and WebFlux | Same SLOs, dataset, pools, and downstream limits |

**WebTestClient** tests the HTTP contract; **StepVerifier** tests Publisher behavior. Abbreviated examples assuming fixtures, mock beans, and security test context are configured:

~~~java
@Test
void missingTokenIsRejected() {
    webTestClient.get().uri("/v1/products/{id}", productId)
            .exchange()
            .expectStatus().isUnauthorized();
}

@Test
void productPipelineCompletes() {
    StepVerifier.create(catalog.findVisible(tenantId, productId))
            .assertNext(p -> assertEquals("Camera A", p.name()))
            .verifyComplete();
}
~~~

When testing **time/Retry.backoff**, use **virtual time** where appropriate to avoid waiting in real time; cancellation and race tests must also verify effects on the DB/downstream. The code above consists of **illustrative test snippets**, not standalone runnable tests. Benchmarks must also measure p95/p99, pool saturation, `boundedElastic` queue, heap/GC, and CPU—not just RPS.

## 11. Case Study Exercise

An API handles **800 requests/second**; each request reads from PostgreSQL, calls two HTTP services, and returns JSON. 85% of the time is spent waiting on the network; the team currently uses **JPA, RestTemplate, and a blocking payment SDK**. They plan to add SSE for order status.

Tasks: **(1)** map blocking vs. non-blocking dependencies; **(2)** recommend keeping MVC, adopting MVC virtual threads, or migrating to WebFlux, along with conditions; **(3)** if migrating, identify which stages need WebClient/R2DBC and which must be isolated; **(4)** describe tenant protection, POST timeout/retry handling, and at least five tests; **(5)** choose go/no-go metrics.

**Hint:** WebFlux is promising for HTTP fan-out and SSE, but **has no end-to-end advantage** if blocking JPA/SDKs still dominate. You may keep MVC for checkout/PSP, split SSE/aggregator into a reactive service after benchmarking, or evaluate virtual threads before replacing persistence. Roll out only when latency, stability, security, and operational cost meet criteria.

## 12. Checklist and References

- [ ] Measured the **I/O wait** share and inventoried every blocking SDK/repository.
- [ ] Compared MVC, virtual threads, and WebFlux under equivalent load/limits.
- [ ] No **block(), JDBC, or Thread.sleep** on the event loop; `boundedElastic` is bounded.
- [ ] Timeouts, retry budget, cancellation policy, concurrency limits, and resource pools are in place.
- [ ] Reactive security preserves **tenant isolation** and context across operators.
- [ ] Data writes use appropriate reactive transactions; POST has idempotency/reconciliation.
- [ ] WebTestClient, StepVerifier, load tests, downstream failures, and slow clients are verified.

References: **Spring WebFlux**, https://docs.spring.io/spring-framework/reference/web/webflux.html; **Spring Data R2DBC**, https://docs.spring.io/spring-data/relational/reference/r2dbc.html; **Project Reactor Reference**, https://projectreactor.io/docs/core/release/reference/; **Spring Security Reactive**, https://docs.spring.io/spring-security/reference/reactive/index.html; **RFC 9110 HTTP Semantics**, https://www.rfc-editor.org/rfc/rfc9110.html.

**Conclusion:** WebFlux fits when **I/O is genuinely non-blocking, concurrency/streaming matters enough, and dependencies support it**. If most work still blocks on JDBC/JPA/SDKs, switching controllers to `Mono` only adds complexity. Decide via **dependency audit, benchmarking, security, and failure testing**, not by framework name.
