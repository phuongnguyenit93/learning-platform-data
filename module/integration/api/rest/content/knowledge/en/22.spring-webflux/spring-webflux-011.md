# Distinguishing Reactive Choices from REST Style Choices

## 1. Two Distinct Architectural Decisions

A team building an order service asks: "Our API already uses REST—should we switch to Spring WebFlux to make it more *reactive*?" This question conflates two separate concerns:

- **API / REST style**: how resources are identified and manipulated over HTTP; what URIs, methods, statuses, representations, caching, conditional requests, links, and contracts mean to clients.
- **Reactive execution model**: how the server accepts requests, coordinates I/O, and delivers results; whether it avoids waiting threads and uses asynchronous data streams and backpressure.

Example of **the exact same contract**:

```http
GET /api/orders/ord-123 HTTP/1.1
Host: api.example.test
Authorization: Bearer <synthetic-access-token>
Accept: application/json
```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, no-store

{"id":"ord-123","status":"CONFIRMED","totalMinor":125000,"currency":"VND"}
```

This contract can run on **Spring MVC** or **Spring WebFlux**. Changing the runtime stack while keeping URIs, methods, representations, statuses, and security leaves the **REST contract unchanged**.

Conversely, a WebFlux controller can still expose an RPC-like action endpoint such as `POST /runEverything` with no clear resource model. `Mono` and `Flux` do not turn such an API into REST.

| Axis | Typical Options | What to Evaluate |
| --- | --- | --- |
| **External contract** | REST/resource-oriented HTTP; RPC over HTTP; GraphQL; SSE/event API | Resources, methods, statuses, compatibility, access control, caching |
| **Internal execution model** | Blocking/thread-per-request, Servlet async, reactive non-blocking | I/O, concurrency, latency, memory, backpressure, library support, complexity |

In the **Spring WebFlux** chapter of module **INTEGRATION_API_REST**, you have learned to design REST around resources/URIs, HTTP methods/statuses, pagination, caching, idempotency, OpenAPI, authn/authz, error handling, and Java/Spring testing. This lesson helps you choose the execution architecture **without confusing it with changing the API contract**.

**Objectives:** separate REST from reactive; understand `Mono`/`Flux`, the event loop, and backpressure; choose between MVC and WebFlux; preserve HTTP contracts, security, and testing.

## 2. REST Answers "What Does the API Mean?", Reactive Answers "How Is It Executed?"

### 2.1. REST Does Not Require Reactive Streams

When designing a resource-oriented API, consider:

1. URIs identify resources, such as `/api/orders/{id}`; representations convey resource state.
2. Methods carry consistent semantics: `GET` reads, `POST` creates/requests processing, `PUT` replaces, `PATCH` partially updates, `DELETE` removes per contract.
3. Status codes reflect HTTP outcomes: `200`, `201`, `202`, `204`, `400`, `401`, `403`, `404`, `409`, `412`, `429`, etc.
4. Consistent headers/contracts: `Location`, `ETag`, `If-Match`, `Cache-Control`, media types, idempotency policy, and Problem Details.
5. Architecturally, REST also considers statelessness, cacheability, uniform interface, layered system, and hypermedia when full REST constraints apply.

None of these require the backend to use non-blocking I/O, Reactor, `Flux`, virtual threads, or a specific database driver.

### 2.2. Reactive Does Not Decide HTTP Semantics

In Project Reactor, `Mono<T>` emits **at most one value** before completing or erroring; `Flux<T>` emits **0 to many values** followed by complete or error. These are asynchronous stream abstractions, not HTTP status codes:

```java
Mono<OrderView> oneOrder;
Flux<OrderEvent> manyEvents;
```

`Mono.empty()` does not mean `404` by default, and `Flux` does not mean `202` by default; the controller maps outcomes according to the HTTP contract.

For example, `POST /api/report-operations` returning immediately:

```http
HTTP/1.1 202 Accepted
Location: /api/report-operations/op-42
Content-Type: application/json

{"id":"op-42","status":"PENDING"}
```

This is an **asynchronous HTTP workflow design**, implementable in either MVC or WebFlux. It is **different** from a WebFlux `Mono<ResponseEntity<Report>>` that holds the connection open until the report finishes and returns `200`.

**Decision point:** REST and reactive can be combined or chosen independently. Choose REST for the communication contract, and reactive for concurrency/I/O and ecosystem fit; record those two decisions separately.

## 3. What Actually Happens Inside a WebFlux Application?

### 3.1. Event Loop and Non-Blocking I/O

With Reactor Netty (Spring WebFlux's common runtime), a small group of event-loop threads handles socket events. Rather than parking a thread waiting on downstream I/O, code registers callbacks/pipelines that resume once data is ready.

```mermaid
flowchart LR
    C[Client GET /orders/123] --> N[Reactor Netty event loop]
    N --> H[WebFlux handler]
    H --> S[Reactive service]
    S --> D[(Reactive DB / non-blocking HTTP)]
    D -->|Result signal| S
    S --> H
    H --> N
    N --> C
```

The potential benefit is serving **many connections waiting on I/O** with fewer threads; it does not make every endpoint faster. If work is CPU-bound, the database is already saturated, or code calls blocking libraries on the event loop, the gains vanish and tail latency can worsen.

### 3.2. Four Core Principles to Remember

- **Laziness:** many Reactor publishers are *cold*; the pipeline does not run until subscribed, and each new subscription can re-trigger I/O.
- **Composition:** use `map` for synchronous transforms and `flatMap` when callbacks return asynchronous `Mono`/`Flux`; never call `.subscribe()` manually inside normal controllers.
- **Never block the event loop:** never call `.block()`, `Thread.sleep`, blocking JDBC/JPA, or blocking REST clients directly on non-blocking paths.
- **Signals:** `onNext`, `onError`, `onComplete`, and `cancel`; HTTP errors, timeouts, and cancellations need explicit policies and should not be conflated with business failure.

For example, `Mono.just(repository.findById(id))` **is not non-blocking**: `findById` already ran synchronously before the `Mono` was created. Likewise, wrapping a JPA call inside `map(...)` can still block an event-loop thread.

### 3.3. Backpressure Has Clear Boundaries

Reactive Streams lets consumers regulate emission rate via *demand* instead of letting producers flood them; Reactor coordinates demand across operators. Still:

- Not **every source** (blocking JDBC, external callbacks, message brokers, third-party APIs) honors demand natively.
- Buffers, `flatMap` concurrency, or thread-switching pipelines can still accumulate significant memory.
- TCP/HTTP connections, browsers, and gateways still impose timeouts, bandwidth limits, and connection caps.
- Backpressure **does not** guarantee an operation executes exactly once.

Never assume "returning `Flux`" gives you quotas, retries, resource limits, or event ordering for free—those must still be engineered.

## 4. Same REST Contract, Two Ways to Write Controllers

Suppose `GET /api/orders/{id}` returns order JSON or `404`, and `GET /api/orders?limit=20&cursor=...` returns a `{items, nextCursor}` page. Statuses, schemas, permissions, and URIs must stay identical regardless of server stack.

In Spring MVC, a controller can return objects directly:

```java
@GetMapping("/{id}")
public ResponseEntity<OrderView> get(@PathVariable String id,
                                      Principal principal) {
    OrderView view = query.findVisibleTo(principal.getName(), id);
    return ResponseEntity.ok(view);
}
```

If `query.findVisibleTo` blocks on JDBC, the Servlet request thread waits until the query finishes. Moving to WebFlux **does not require changing paths, statuses, schemas, or permissions**; the difference lies in how `query` produces results.

### 4.1. Annotated WebFlux Controller Using `Mono`

Example using **Java 17+, Spring Boot 3/Spring WebFlux, Project Reactor**. The service is assumed genuinely non-blocking (R2DBC or reactive client) and enforces data access control:

```java
package example.orders.api;

import java.security.Principal;
import java.util.List;
import org.springframework.http.CacheControl;
import org.springframework.http.HttpStatus;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;
import reactor.core.publisher.Mono;

record OrderView(String id, String status, long totalMinor, String currency) {}
record OrderPage(List<OrderView> items, String nextCursor) {}

interface ReactiveOrderQuery {
    // Empty: absent or intentionally hidden when outside caller permissions.
    Mono<OrderView> visibleTo(String actor, String id);
    Mono<OrderPage> pageVisibleTo(String actor, String cursor, int limit);
}

@RestController
@RequestMapping("/api/orders")
public class OrderReactiveController {

    private final ReactiveOrderQuery query;

    public OrderReactiveController(ReactiveOrderQuery query) {
        this.query = query;
    }

    @GetMapping(value = "/{id}", produces = "application/json")
    public Mono<ResponseEntity<OrderView>> get(
            @PathVariable String id, Mono<Principal> principal) {
        return principal.flatMap(user -> query.visibleTo(user.getName(), id))
            .map(view -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore()).body(view))
            .switchIfEmpty(Mono.just(
                ResponseEntity.status(HttpStatus.NOT_FOUND)
                    .<OrderView>build()));
    }

    @GetMapping(produces = "application/json")
    public Mono<ResponseEntity<OrderPage>> list(
            @RequestParam(required = false) String cursor,
            @RequestParam(defaultValue = "20") int limit,
            Mono<Principal> principal) {
        if (limit < 1 || limit > 100) {
            return Mono.error(new org.springframework.web.server
                .ResponseStatusException(HttpStatus.BAD_REQUEST, "Invalid limit"));
        }
        return principal.flatMap(user ->
                query.pageVisibleTo(user.getName(), cursor, limit))
            .map(page -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore()).body(page));
    }
}
```

**Reading the code:** `Mono<ResponseEntity<OrderView>>` is a pipeline yielding **one HTTP result**; `.switchIfEmpty(...)` maps missing resources to `404`. `OrderPage` is a JSON object with explicit page bounds rather than forcing clients to guess whether an open `Flux` has finished. `limit` must be bounded and `cursor` validated in the service. `principal` comes from the authenticated request context; for this API, Spring Security must require authentication before reaching the controller.

This example needs a `ReactiveOrderQuery` bean, security, and error handlers; tenant/owner authorization must be checked in the service.

### 4.2. A Genuinely Asynchronous R2DBC Service

Sketch of a non-blocking service using Spring R2DBC `DatabaseClient` (table/column names are illustrative):

```java
package example.orders.api;

import org.springframework.r2dbc.core.DatabaseClient;
import reactor.core.publisher.Mono;

public final class R2dbcOrderQuery {
    private final DatabaseClient db;

    public R2dbcOrderQuery(DatabaseClient db) {
        this.db = db;
    }

    public Mono<OrderView> findForActor(String actor, String id) {
        return db.sql("""
            SELECT id, status, total_minor, currency
            FROM orders
            WHERE id = :id AND owner_subject = :actor
            """)
            .bind("id", id)
            .bind("actor", actor)
            .map((row, meta) -> new OrderView(
                row.get("id", String.class),
                row.get("status", String.class),
                row.get("total_minor", Long.class),
                row.get("currency", String.class)))
            .one();
    }
}
```

The query class is placed in the same package as `OrderView` from Section 4.1 so it can access the package-private record; in real package layouts, move DTOs to separate public files or map through domain models. **The R2DBC driver must be genuinely reactive**, parameters must be bound, and queries must enforce permission/tenant policies rather than filtering solely by ID.

**Never** convert an MVC controller to `Mono` while the service still calls blocking JPA on the event loop and declare the migration complete. That only changes the return type without changing I/O characteristics.

### 4.3. Functional Endpoints Do Not Define REST Either

WebFlux also supports functional routing (`RouterFunction` and `HandlerFunction`) alongside annotated controllers. Both route styles can expose **the same REST contract**; choose based on team conventions, testability, filter composition, and clarity. Do not cite "functional endpoints" as proof of REST compliance, nor `@RestController` as proof of blocking code.

## 5. Blocking I/O, Schedulers, and `WebClient`: Where Benefits Are Easily Lost

### 5.1. Distinguish Waiting I/O from Non-Blocking I/O

A **broken** example in a WebFlux app running on the event loop:

```java
@GetMapping("/bad")
public Mono<OrderView> bad() {
    OrderView value = jdbcRepository.findOneBlocking(); // Blocks before Mono.
    return Mono.just(value);
}
```

Equally dangerous is calling `.block()` inside a pipeline running on an event-loop thread:

```java
OrderView value = webClient.get().uri("/somewhere")
    .retrieve().bodyToMono(OrderView.class).block();
```

`Mono` cannot undo the fact that a call already blocked. Reactor Netty may detect some blocking calls and throw, yet **you should not rely on runtime detection** to ensure every blocking library is properly quarantined.

### 5.2. Temporary Bridge to Blocking Libraries

When JDBC/JPA must remain during migration, offload blocking code onto a **bounded elastic scheduler**:

```java
Mono<OrderView> temporaryBridge(String id) {
    return Mono.fromCallable(() -> legacyOrderService.loadBlocking(id))
               .subscribeOn(reactor.core.scheduler.Schedulers.boundedElastic());
}
```

`fromCallable` defers execution until subscription; `subscribeOn` schedules the blocking work on a bounded pool instead of the event loop. Still, this **consumes worker threads and DB connections**, has scheduler queues/limits, and does not automatically propagate transactions or security context across every thread. Keep the entire blocking transaction inside the service method invoked on the worker; never expect a reactive caller's transaction to wrap JPA.

This is strictly a **transitional workaround**. If most dependencies remain blocking, MVC may be both simpler and faster.

### 5.3. `WebClient` Is Reactive, Yet Partner Systems Still Have Limits

```java
package example.inventory;

import java.time.Duration;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

record InventoryView(String sku, int available) {}

public final class InventoryClient {
    private final WebClient webClient;

    public InventoryClient(WebClient.Builder builder) {
        this.webClient = builder.baseUrl("https://inventory.example.test")
            .build();
    }

    public Mono<InventoryView> available(String sku) {
        return webClient.get()
            .uri("/api/inventory/{sku}", sku)
            .retrieve()
            .bodyToMono(InventoryView.class)
            .timeout(Duration.ofSeconds(2));
    }
}
```

`.timeout(...)` caps how long the publisher is observed; it **does not guarantee downstream stops processing**. Separate HTTP client connect/read/response timeouts, connection pool sizes, and API Gateway timeouts. When retrying, cap attempts, use backoff/jitter, and retry only when the contract permits; never blindly retry a payment `POST` just because it returns a `Mono`.

**Note:** MVC can use `WebClient` too—you do not have to switch the entire server to WebFlux.

## 6. Returning `Flux` Over HTTP: JSON Page, NDJSON, or SSE?

A list endpoint should not default to returning `Flux<OrderView>` just because the service handles many records. Pick the HTTP representation first:

| Client Need | Suggested HTTP Contract | Suitable Reactive Type |
| --- | --- | --- |
| Fetch **one bounded page** with `nextCursor` | `GET /orders?limit=20` -> `200 application/json` | `Mono<OrderPage>` |
| Export thousands of rows, processed sequentially on arrival | `GET /exports/{id}/rows` -> `200 application/x-ndjson` | `Flux<Row>` |
| Follow real-time events over HTTP | `GET /orders/{id}/events` -> `200 text/event-stream` | `Flux<ServerSentEvent<Event>>` |
| Multi-minute job, client need not hold a socket | `POST /report-operations` -> `202 Location`, poll operation | `Mono` is just implementation; job state persisted durably |

### 6.1. Streaming Is Not Pagination

With standard `application/json`, a list is treated as **one complete JSON representation**. Framework buffering/flushing varies by decoder, media type, adapter, and proxy; clients typically cannot consume the payload until a complete JSON document arrives. To process items independently as they arrive, define per-record **framing** such as NDJSON or SSE.

NDJSON example (each line is an independent JSON object):

```http
HTTP/1.1 200 OK
Content-Type: application/x-ndjson
Cache-Control: private, no-store

{"id":"ord-1","status":"DRAFT"}
{"id":"ord-2","status":"CONFIRMED"}
{"id":"ord-3","status":"CONFIRMED"}
```

Streams can be severed mid-line if the connection drops. Clients must validate record framing and completion rather than treating an initial `200` status as proof that the entire export succeeded. For large re-downloadable files, generating an async export returning `202` and downloading an immutable file with range support is often better.

### 6.2. SSE Is an Event Contract, Not a Replacement for State Resources

Illustrative method inside a WebFlux controller with `OrderEventService events`, returning `Flux<OrderEvent>` from `visibleEvents(actor, id)`:

```java
@GetMapping(value = "/{id}/events",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
public Flux<ServerSentEvent<OrderEvent>> stream(
        @PathVariable String id, Mono<Principal> principal) {
    return principal.flatMapMany(p -> events.visibleEvents(p.getName(), id))
        .map(e -> ServerSentEvent.<OrderEvent>builder()
            .id(e.id()).event(e.type()).data(e).build());
}
```

Place this method in `@RestController @RequestMapping("/api/orders")` with imports from Spring WebFlux, Reactor, and `java.security.Principal`.

Response example:

```http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-store

id: evt-51
event: order-updated
data: {"id":"evt-51","type":"order-updated","orderId":"ord-123"}

```

This example does not yet solve **event history/replay**: if a client drops after `evt-51`, you need a `Last-Event-ID` policy, stable event IDs, retention, deduplication, and ordering. Check permissions **before starting the stream** and before emitting sensitive data. If an error occurs after the response commits, the server generally cannot switch to a complete Problem Details JSON body.

SSE, NDJSON, and JSON endpoints can all fit into resource-oriented HTTP systems. **Having streams does not make an API "more REST"**; the choice depends on client needs, reconnect semantics, proxy compatibility, and resource semantics.

### 6.3. Backpressure Does Not Replace Quotas and Bounded Memory

Streams producing faster than clients read can grow queues. Cap streams per user/tenant, lifetimes, connection pools, record counts, buffers, and upstream demand; monitor event-loop lag, memory, open connections, and cancellation rates.

For example, parameterless `onBackpressureBuffer()` can grow an unbounded queue; if buffering is required, use explicit bounds and testable overflow policies. Never use `onBackpressureDrop` on financial transactions or mandatory events without a replay mechanism.

## 7. REST Contracts and Security Do Not Disappear in WebFlux

### 7.1. Preserve Methods, HTTP Statuses, Headers, and Idempotency

WebFlux must still return `201 + Location` on resource-creating POSTs, `401/403` for auth failures, `404` when absent, `412` on `If-Match` mismatches, `application/problem+json` for errors, and data-appropriate cache headers. `GET` must remain free of intentional side effects; `POST` retries with the same `Idempotency-Key` must be **durably deduplicated**. `Mono.empty()` is not a default HTTP policy.

A **cold** publisher can repeat side effects on re-subscription. Never write:

```java
Mono<ChargeResult> result = paymentClient.charge(paymentRequest);
result.subscribe(); // Fire-and-forget, bypasses HTTP lifecycle and errors.
return result;      // A second subscription can invoke the charge again.
```

If side effects must not repeat, enforce operation IDs, unique constraints, and durable idempotency records. Reactor's `cache()` **cannot replace database deduplication**.

### 7.2. Reactive Spring Security

WebFlux uses `SecurityWebFilterChain` with `ServerHttpSecurity` (distinct from Servlet `SecurityFilterChain`/`HttpSecurity`):

```java
package example.orders.security;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.reactive.EnableWebFluxSecurity;
import org.springframework.security.config.web.server.ServerHttpSecurity;
import org.springframework.security.web.server.SecurityWebFilterChain;

@Configuration
@EnableWebFluxSecurity
public class ReactiveSecurityConfiguration {
    @Bean
    SecurityWebFilterChain webFluxSecurity(ServerHttpSecurity http) {
        return http
            .csrf(ServerHttpSecurity.CsrfSpec::disable)
            .authorizeExchange(ex -> ex
                .pathMatchers(HttpMethod.GET, "/api/catalog/**").permitAll()
                .pathMatchers(HttpMethod.GET, "/api/orders/**")
                    .hasAuthority("SCOPE_orders:read")
                .anyExchange().denyAll())
            .oauth2ResourceServer(oauth ->
                oauth.jwt(Customizer.withDefaults()))
            .build();
    }
}
```

**Only disable CSRF as shown when the app is a stateless Bearer-token resource server not relying on cookies/sessions for authentication.** Browser apps using cookies must evaluate CSRF carefully. JWT configuration must verify **issuer, signature, expiry, and audience** per API; a scope like `orders:read` never authorizes reading another tenant's orders.

Services must enforce object-level authorization using authoritative data—for example, `WHERE order_id = :id AND tenant_id = :tenant` using a tenant derived from verified identity, never trusting client-supplied tenants in query/body. For SSE, permissions may be revoked while a stream stays open, so define revalidation or stream-closing policies.

### 7.3. Reactive Context Is Not Servlet `ThreadLocal`

Reactive pipelines can hop across threads; never assume MDC, `ThreadLocal`, JPA sessions, or Servlet `SecurityContextHolder` stay intact. In the reactive stack, Spring Security carries security info in **Reactor Context**. Pass verified subjects/tenants explicitly at service boundaries where appropriate and clean up any context bridges.

`subscribeOn`/`publishOn` change scheduling; custom logic reading a tenant from `ThreadLocal` on the event loop can read stale data or lose identity. Test across scheduler switches and concurrency to catch these bugs. Outbound `WebClient` calls need approved token propagation; never forward user access tokens blindly to untrusted services.

### 7.4. Reactive Transactions and Cancellation

With R2DBC, related business writes can use a **reactive transaction manager/`TransactionalOperator`**. Transactions attach to the subscription/Reactor Context—do not assume blocking JPA `@Transactional` wraps an entire reactive chain. Unique constraints and compare-and-swap remain necessary for idempotency and optimistic concurrency.

**Subscription cancellation is not a system-wide rollback.** Client disconnects can cancel the publisher after an external service charged a card or the database committed. Side effects require operation states and reconciliation/outbox patterns as appropriate. Pending reactive requests also need bounded timeouts and finite retries.

## 8. When to Choose MVC vs. WebFlux?

| Real-World Context | Worth Considering | Rationale |
| --- | --- | --- |
| Standard CRUD, mostly JPA/JDBC and blocking libraries | **Spring MVC** | Simpler stack, transactions, and debugging; WebFlux does not make JDBC non-blocking |
| Many connections waiting on non-blocking HTTP/DB with reactive drivers | **Spring WebFlux** | Can reduce threads parked waiting on I/O |
| Long-lived event streams or NDJSON with high concurrent connections | **WebFlux or fitting streaming solution** | `Flux`/backpressure help, though proxies/connections/buffers must be measured |
| Multi-minute business jobs | **202 + operation resource** (works in MVC or WebFlux) | Avoids holding HTTP sockets until completion |
| Only one endpoint needs non-blocking `WebClient` | **No need to switch the whole app** | MVC can use `WebClient` and dedicated async mechanisms |
| Team lacks reactive observability/debugging and stack is still blocking | **Keep MVC, measure bottlenecks first** | Avoids concurrency complexity without real benefit |

Before deciding, measure **throughput, p95/p99 latency, event-loop lag, thread/connection pools, CPU, heap, timeout rate, and DB saturation** under normal and burst load. Compare on identical infrastructure and contracts; never pick based solely on microbenchmark "requests/second" if operational complexity grows or downstream remains the bottleneck.

**Controlled migration path:** preserve OpenAPI/consumer contracts; isolate I/O services; swap dependencies to reactive drivers selectively where beneficial; migrate endpoints while keeping 401/403/404, pagination, caching, and idempotency intact; canary-rollout with metrics and rollback criteria. Mixed architectures across separate services are fine; avoid mixing two web stacks in a single application just for "tech elegance".

## 9. Testing Reactive Pipelines and REST Contracts

`StepVerifier` verifies **Reactor signals**, while `WebTestClient` verifies **WebFlux HTTP requests/responses**. They complement each other; you cannot test authorization merely with `Mono.just` in a unit test.

```java
package example.orders.api;

import static org.junit.jupiter.api.Assertions.*;
import java.security.Principal;
import java.util.List;
import org.junit.jupiter.api.Test;
import org.springframework.http.HttpStatus;
import org.springframework.test.web.reactive.server.WebTestClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class OrderReactiveContractTest {
    private final ReactiveOrderQuery stub = new ReactiveOrderQuery() {
        public Mono<OrderView> visibleTo(String actor, String id) {
            if (!"alice".equals(actor) || !"ord-123".equals(id)) {
                return Mono.empty();
            }
            return Mono.just(new OrderView(
                "ord-123", "CONFIRMED", 125000, "VND"));
        }
        public Mono<OrderPage> pageVisibleTo(
                String actor, String cursor, int limit) {
            return Mono.just(new OrderPage(List.of(), null));
        }
    };

    @Test
    void monoReturnsResourceWithHttp200() {
        OrderReactiveController controller = new OrderReactiveController(stub);
        StepVerifier.create(controller.get(
                "ord-123", Mono.<Principal>just(() -> "alice")))
            .assertNext(response -> {
                assertEquals(HttpStatus.OK, response.getStatusCode());
                assertEquals("ord-123", response.getBody().id());
            })
            .verifyComplete();
    }

    @Test
    void invalidPageLimitReturns400() {
        WebTestClient client = WebTestClient.bindToController(
            new OrderReactiveController(stub)).build();
        client.get().uri("/api/orders?limit=0")
            .exchange().expectStatus().isBadRequest();
    }
}
```

These are **thin unit/HTTP tests with stubs**; `bindToController` does not automatically test `SecurityWebFilterChain`, JWT signatures, tenant policies, or R2DBC. For integration tests, boot the WebFlux app with Spring Security test support, tokens with/without scopes, cross-tenant users, and an appropriate database/test server. Specifically verify:

| Test | Required Outcome |
|---|---|
| GET existing vs. missing data | `200` schema-accurate JSON or `404`, never an empty `200` |
| Expired/wrong-audience token or missing scope | `401`/`403`; unauthorized objects never leaked |
| Bounded/cursor lists | Never unbounded pages or unstable ordering per contract |
| Accidental blocking call on event loop | Caught with instrumentation/`BlockHound` where compatible and event-loop lag checks |
| Slow SSE consumer disconnects | Bounded buffers, subscription cleanup, no context leaks |
| Timeouts/`WebClient` retries | No out-of-contract side-effect retries or duplicate charges |
| Concurrent PATCH on same version | CAS/transaction lets only one mutation win; proper `412` status |

## 10. Exercise and Conclusion

**Scenario:** An order service currently runs Spring MVC/JPA with 3 endpoints: `GET /orders/{id}` uses JDBC taking 15 ms; `GET /inventory/{sku}` calls three HTTP services typically waiting 600 ms; `GET /orders/{id}/events` needs long-lived event streaming. The team wants to rewrite everything in WebFlux because "REST should be reactive".

Answer: (1) Which endpoints could benefit from non-blocking I/O, and what are the prerequisites? (2) Why does wrapping JDBC in `Mono.just(...)` not help? (3) When an order GET is not found, what should HTTP return? (4) If SSE disconnects, should the order be cancelled? (5) Which three test groups must run before release?

**Hint:** Keep MVC/JPA for fast CRUD if there is no bottleneck; consider `WebClient`/async for HTTP fan-out and WebFlux/SSE for large streams **after load measurement**. If bridging JDBC, use bounded `Mono.fromCallable(...).subscribeOn(boundedElastic())` and never block the event loop. Return `404` per policy for missing orders; client SSE disconnect only cancels the subscription, never a business order. Test **HTTP contracts**, **security/tenant isolation**, and **load/backpressure/reconnect** (plus idempotency/transactions for writes).

**Key Takeaway:** **REST is a choice about interfaces and HTTP semantics; reactive is a choice about asynchronous/non-blocking execution.** Use Spring WebFlux when workloads and dependencies genuinely fit—not simply because `Mono`/`Flux` look modern. Whether choosing MVC or WebFlux, your API still needs proper resources, status codes, validation, caching, access control, resilience, and testing.
