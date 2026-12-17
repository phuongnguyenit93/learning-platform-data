# Aggregating Multiple Services with WebClient and Bounded Concurrency

In the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, a reliable HTTP client does more than send the right URI, headers, method, and handle responses—it must also **coordinate multiple concurrent calls** without exhausting connection pools, CPU, memory, or partner quotas. A single data-aggregation request can trigger dozens or hundreds of HTTP requests. Firing all of them at once invites HTTP 429, cascading timeouts, and retry storms; calling them strictly sequentially inflates latency unnecessarily.

This lesson belongs to the **Hands-on Exercises** chapter, focusing on **Aggregating Multiple Services with WebClient and Bounded Concurrency**. We will build a lab using Java 17+, Spring Boot 3.2+/Spring Framework 6.1+, Reactor, WebClient, and JUnit 5. The Aggregator accepts a list of order IDs; for each ID, it fetches the Order, then calls Customer, Inventory, and Payment in parallel and returns the aggregated result. The pipeline uses `Flux.flatMap(..., concurrency)`, `Mono.zip`, timeouts, conservative retries, error mapping, input bounds, and real tests.

> **Core principle:** `flatMap(mapper, 6)` bounds at most **six inner publishers subscribed concurrently within a single subscription of that pipeline**. It does not inherently mean six TCP connections, six HTTP requests across the whole JVM, or six requests/second. Production systems still need coordinated global bulkheads, connection pools, rate limiters, timeouts, retry budgets, and cancellation.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Diagram dependencies of a multi-service HTTP fan-out/fan-in flow.
2. Call Customer/Inventory/Payment only after receiving the Order.
3. Use `Mono.zip` to combine three parallel calls without `block()`.
4. Bound the number of orders being aggregated simultaneously using `Flux.flatMap(..., concurrency)`.
5. Distinguish concurrent logical operations, HTTP attempts, TCP connections, HTTP/2 streams, QPS, and CPU parallelism.
6. Understand that `flatMap` output does not guarantee preserving input order.
7. Compare `flatMap`, `flatMapSequential`, and `concatMap`.
8. Control per-attempt timeouts and total per-order duration.
9. Apply bounded retries for typed transient errors; avoid retrying auth, business, or codec errors.
10. Understand why 429 requires `Retry-After` and a rate budget instead of blind retries.
11. Return explicit partial errors per ID instead of swallowing errors with `Mono.empty()`.
12. Bound inputs, decoder memory, backpressure, and concurrent subscriptions.
13. Test real requests/responses using MockWebServer.
14. Test concurrency bounds using StepVerifier virtual time.
15. Add a global per-downstream bulkhead/rate limiter when multiple callers exist.
16. Observe latency, retries, pool usage, cancellation, and resource consumption.
17. Distinguish a hands-on lab from production hardening requirements.

## 2. Problem Statement: Aggregating a List of Orders

The Aggregator API exposes:

~~~http
GET /aggregations/orders?ids=A-1&ids=A-2 HTTP/1.1
Accept: application/x-ndjson
~~~

For each order ID, the client calls four endpoints:

| Service | HTTP API | DTO | Dependency |
| --- | --- | --- | --- |
| Orders | GET `/v1/orders/{orderId}` | `OrderDto(id,customerId,sku)` | Initial |
| Customers | GET `/v1/customers/{customerId}` | `CustomerDto(id,tier)` | After Order |
| Inventory | GET `/v1/inventory/{sku}` | `InventoryDto(sku,available)` | After Order |
| Payments | GET `/v1/payments/orders/{orderId}` | `PaymentDto(orderId,status)` | After Order |

These endpoints are assumed **read-only per partner contract**. In production, verify semantics and quotas; a GET does not automatically exempt calls from rate or cost limits.

### 2.1. Sample Outcome

~~~json
{
  "orderId": "A-1",
  "value": {
    "orderId": "A-1",
    "order": {
      "id": "A-1",
      "customerId": "C-1",
      "sku": "SKU-1"
    },
    "customer": {"id": "C-1", "tier": "GOLD"},
    "inventory": {"sku": "SKU-1", "available": 8},
    "payment": {"orderId": "A-1", "status": "SETTLED"}
  },
  "error": null
}
~~~

### 2.2. Fan-Out and Fan-In Diagram

~~~mermaid
sequenceDiagram
    participant Client
    participant A as Aggregator
    participant O as Orders
    participant C as Customers
    participant I as Inventory
    participant P as Payments
    Client->>A: aggregate([A-1,A-2,...])
    A->>O: GET /orders/A-1
    O-->>A: Order(customer=C-1, sku=SKU-1)
    par independent reads
        A->>C: GET /customers/C-1
        C-->>A: Customer
    and
        A->>I: GET /inventory/SKU-1
        I-->>A: Inventory
    and
        A->>P: GET /payments/orders/A-1
        P-->>A: Payment
    end
    A->>A: Mono.zip and map to OrderAggregate
    A-->>Client: one AggregateOutcome for A-1
~~~

`Mono.zip` succeeds only when all three Monos emit a value. One failing Mono normally causes `zip` to signal an error and cancel the remaining subscriptions; a Mono completing empty can cause `zip` to complete without producing an aggregate. Therefore, map empty bodies to explicit errors.

### 2.3. HTTP Request Budget

For 50 IDs, with no retries and no errors:

\[
50 \times (1 + 3) = 200\ \text{HTTP requests}.
\]

There are 50 calls to each of Orders, Customers, Inventory, and Payments. If each GET is allowed up to two attempts, worst-case the application can generate **400 attempts**. This excludes redirects, auth-token fetches, or transparent HTTP engine retries if enabled.

Each aggregate request from a caller is **one logical batch**; each order is **one logical aggregation unit**; each HTTP GET can have multiple **physical attempts**. Define separate counters to avoid confusion.

## 3. Distinguishing Concurrency, Parallelism, and Rate

| Property | Definition | Example |
| --- | --- | --- |
| Concurrency | Overlapping in-flight work items | 6 orders aggregating simultaneously |
| Parallelism | CPU work executing simultaneously | 4 cores computing |
| RPS/QPS | HTTP requests started per second | 50 GET/s |
| Pool connections | Managed TCP connections | 10 connections |
| HTTP/2 streams | Multiplexed logical streams | Multiple streams/connection |
| Bulkhead permits | Shared work cap per downstream | 8 Payment requests across JVM |
| Backpressure | Demand regulation from subscriber | Not requesting next item yet |
| Pending acquire | HTTP calls waiting for pool/stream | 12 pending requests |

In this exercise, each active order is in one of two phases: **one** Orders GET or **three** parallel GETs after obtaining the Order. With `maxConcurrentOrders=6` and no hidden calls, roughly **18 HTTP calls** at most can be in-flight simultaneously across all four downstreams. Each individual downstream sees at most around six calls within **a single batch subscription**.

If 10 callers simultaneously subscribe to 10 batches, `flatMap(...,6)` can permit 60 active orders across the JVM. It is **not a global bulkhead**. To cap Payments across the entire application, use a bulkhead shared across all subscriptions. To cap at 20 QPS, use a separate rate limiter.

### 3.1. Estimation via Little's Law

In a steady-state system:

\[
L \approx \lambda \times W
\]

where `L` is average in-flight work, `λ` is throughput per second, and `W` is average time per operation (seconds). At an expected 30 order aggregations/s and 0.2 s average latency, average in-flight work is roughly six. Never take this calculation as a blind default for `maxConcurrency`, because p99, retries, pools, quotas, and CPU shift under load.

### 3.2. Why Doesn't Concurrency Replace Rate Limiting?

If a GET finishes in 10 ms, six concurrent operations can generate a very high request rate. A partner allowing only 100 requests/s can still return 429. Rate limiters, concurrency limiters, and connection pools protect **different resources**; they do not substitute for one another.

## 4. Choosing Reactor Operators

| Operator | Concurrency | Output order | When to use |
| --- | --- | --- | --- |
| `flatMap(mapper, 6)` | Up to 6 active inner publishers | Completion order | Optimize throughput, order unneeded |
| `flatMapSequential(mapper, 6)` | Up to 6 active inner publishers | Input order | Need ordering while keeping concurrency |
| `concatMap(mapper)` | One inner publisher at a time | Input order | Sequential / strict ordering |
| `Mono.zip(a,b,c)` | Subscribes to source Monos | One tuple when all ready | Fan-in multiple independent calls |
| `Flux.merge(...)` | Subscribes to multiple sources | No order guarantee | Combine existing streams |

### 4.1. Never Block Inside a WebClient Pipeline

~~~java
// WRONG: block() can block the Reactor Netty event-loop.
Mono<OrderAggregate> bad = getOrder(orderId)
        .map(order -> new OrderAggregate(
                orderId, order,
                getCustomer(order.customerId()).block(),
                getInventory(order.sku()).block(),
                getPayment(orderId).block()));
~~~

The methods above are illustrative. Reactive I/O requires composition:

~~~java
Mono<OrderAggregate> good = getOrder(orderId)
        .flatMap(order ->
                Mono.zip(
                        getCustomer(order.customerId()),
                        getInventory(order.sku()),
                        getPayment(orderId))
                .map(tuple -> new OrderAggregate(
                        orderId,
                        order,
                        tuple.getT1(),
                        tuple.getT2(),
                        tuple.getT3())));
~~~

This fragment explains the operators; the complete service code appears in section 9.

### 4.2. Never Use Manual subscribe() to "Run in Parallel"

~~~java
// WRONG: subscriptions detach from outer cancellation and deadlines.
ids.forEach(id ->
        loadOne(id).subscribe(this::saveResult));
~~~

Bypassing error propagation, cancellation, and backpressure can leave work running after the caller disconnects. Return a single composed chain producing `Flux<AggregateOutcome>` so the framework manages lifecycle.

## 5. Lab Rules and Success Conditions

| Constraint | Lab value |
| --- | --- |
| Input | Max 100 order IDs |
| ID format | ASCII alphanumeric/hyphen, 1–64 chars |
| Duplicate IDs | Reject before making HTTP calls |
| Concurrent orders | Default 6, configurable 1–32 |
| Per-HTTP-attempt timeout | 2 seconds |
| Retry | Once, **HTTP 503 only** |
| Backoff | 100ms + jitter |
| Per-order deadline | 5 seconds including Orders GET + fan-out + retries |
| 429 | No retry in lab; return explicit source error |
| Output | One outcome per ID, or fail-fast on unexpected schema errors |
| API response | NDJSON so callers receive results incrementally |
| Memory | Bounded batch and explicit response codec limit |
| Telemetry | Count logical calls, physical attempts, errors, and latency |

These values are strictly for practice, not production defaults. Notably, the **total batch** is not bounded by the 5 s per-order timeout; if a caller only has 10 s for the entire batch, add an outer deadline or move to an async job.

## 6. Dependencies and Configuration Setup

Use Java 17+ with Spring Boot WebFlux, JUnit 5, Reactor Test, and MockWebServer 4.x. Example in `build.gradle`:

~~~groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-webflux'

    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
    testImplementation 'com.squareup.okhttp3:mockwebserver:4.12.0'
}
~~~

Ensure versions align with dependency management. In practice, Maven/Gradle config also needs the Spring Boot plugin, Java toolchain, and test task. MockWebServer here follows the 4.x `okhttp3.mockwebserver` package.

Suggested source layout:

~~~text
src/main/java/example/integration/
  PartnerClientsConfig.java
  OrderAggregationService.java
  AggregationController.java
src/test/java/example/integration/
  AggregationHttpTest.java
  ConcurrencyBoundTest.java
  FailureAndTimeoutTest.java
~~~

Illustrative local configuration:

~~~yaml
partners:
  orders:
    base-url: http://localhost:19081
  customers:
    base-url: http://localhost:19082
  inventory:
    base-url: http://localhost:19083
  payments:
    base-url: http://localhost:19084

aggregation:
  max-concurrent-orders: 6
~~~

In tests, use MockWebServer dynamic ports rather than relying on ports 1908x.

## 7. Separate WebClient per Downstream

Create four clients at the composition root. Use the Spring Boot-managed `WebClient.Builder` to preserve customizers, noting that **four WebClient facades do not automatically create four independent connection pools**; if pool isolation is required, configure an explicit `ClientHttpConnector`/`ConnectionProvider`.

~~~java
package example.integration;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
public class PartnerClientsConfig {

    @Bean("ordersWebClient")
    WebClient ordersWebClient(
            WebClient.Builder builder,
            @Value("${partners.orders.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }

    @Bean("customersWebClient")
    WebClient customersWebClient(
            WebClient.Builder builder,
            @Value("${partners.customers.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }

    @Bean("inventoryWebClient")
    WebClient inventoryWebClient(
            WebClient.Builder builder,
            @Value("${partners.inventory.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }

    @Bean("paymentsWebClient")
    WebClient paymentsWebClient(
            WebClient.Builder builder,
            @Value("${partners.payments.base-url}") String baseUrl) {
        return builder.clone().baseUrl(baseUrl).build();
    }
}
~~~

Choose `builder.clone()` to avoid mutating state on the shared builder. These `WebClient` beans can share Reactor Netty resources; verify this when sizing pools and event loops.

### 7.1. Codec Memory Limit

If each response is only a small JSON object, set a codec aggregation limit (per API/version):

~~~java
WebClient client = builder.clone()
        .baseUrl(baseUrl)
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
~~~

`maxInMemorySize` caps certain decoding/aggregation paths, **not** total heap, max record count, or timeouts. For giant JSON arrays, use bounded streaming/NDJSON or async jobs.

## 8. DTOs, Success, and Explicit Error Contract

Assume these Java records:

~~~java
public record OrderDto(
        String id, String customerId, String sku) {}

public record CustomerDto(String id, String tier) {}

public record InventoryDto(String sku, int available) {}

public record PaymentDto(String orderId, String status) {}

public record OrderAggregate(
        String orderId,
        OrderDto order,
        CustomerDto customer,
        InventoryDto inventory,
        PaymentDto payment) {}

public record SourceError(String source, String code) {}

public record AggregateOutcome(
        String orderId,
        OrderAggregate value,
        SourceError error) {
    public boolean succeeded() { return error == null; }
}
~~~

In Java, if each record is a public top-level type, each requires its own `.java` file. In the complete service code in section 9, we nest them inside one public class.

Example explicit error outcome:

~~~json
{
  "orderId": "A-2",
  "value": null,
  "error": {"source": "payments", "code": "HTTP_503"}
}
~~~

Do not use `onErrorResume(e -> Mono.empty())`, which silently drops an order ID from the output. `succeeded()` is a Java convenience method and does not automatically become a JSON property under all Jackson configurations; if the contract requires a `succeeded` JSON field, declare it as a record component or use `@JsonProperty` with a golden JSON test.

## 9. OrderAggregationService: Complete Lab Code

To make copying into a single Java file straightforward, the class uses nested DTO types and typed exceptions. `fetch` retries only 503 exactly once; 429, config/auth/codec errors are never blindly retried.

~~~java
package example.integration;

import java.time.Duration;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.concurrent.TimeoutException;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.HttpStatusCode;
import org.springframework.http.MediaType;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.reactive.function.client.WebClientRequestException;

import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

@Service
public final class OrderAggregationService {

    public record OrderDto(
            String id, String customerId, String sku) {}
    public record CustomerDto(String id, String tier) {}
    public record InventoryDto(String sku, int available) {}
    public record PaymentDto(String orderId, String status) {}

    public record OrderAggregate(
            String orderId, OrderDto order,
            CustomerDto customer,
            InventoryDto inventory,
            PaymentDto payment) {}

    public record SourceError(String source, String code) {}

    public record AggregateOutcome(
            String orderId, OrderAggregate value, SourceError error) {
        public static AggregateOutcome success(
                String id, OrderAggregate value) {
            return new AggregateOutcome(id, value, null);
        }
        public static AggregateOutcome failure(
                String id, SourceError error) {
            return new AggregateOutcome(id, null, error);
        }
        public boolean succeeded() {
            return error == null;
        }
    }

    private static class UpstreamFailure extends RuntimeException {
        final String source;
        final String code;

        UpstreamFailure(String source, String code) {
            super(source + ": " + code);
            this.source = source;
            this.code = code;
        }
    }

    private static final class Retryable503
            extends UpstreamFailure {
        Retryable503(String source) {
            super(source, "HTTP_503");
        }
    }

    private final WebClient orders;
    private final WebClient customers;
    private final WebClient inventory;
    private final WebClient payments;
    private final int maxConcurrentOrders;

    public OrderAggregationService(
            @Qualifier("ordersWebClient") WebClient orders,
            @Qualifier("customersWebClient") WebClient customers,
            @Qualifier("inventoryWebClient") WebClient inventory,
            @Qualifier("paymentsWebClient") WebClient payments,
            @Value("${aggregation.max-concurrent-orders:6}") int maxConcurrentOrders) {

        if (maxConcurrentOrders < 1 || maxConcurrentOrders > 32) {
            throw new IllegalArgumentException(
                    "maxConcurrentOrders must be 1..32");
        }
        this.orders = Objects.requireNonNull(orders);
        this.customers = Objects.requireNonNull(customers);
        this.inventory = Objects.requireNonNull(inventory);
        this.payments = Objects.requireNonNull(payments);
        this.maxConcurrentOrders = maxConcurrentOrders;
    }

    public Flux<AggregateOutcome> aggregate(List<String> orderIds) {
        Objects.requireNonNull(orderIds, "orderIds");
        List<String> ids = List.copyOf(orderIds);

        if (ids.size() > 100) {
            throw new IllegalArgumentException(
                    "Maximum 100 IDs per batch");
        }
        if (new HashSet<>(ids).size() != ids.size()) {
            throw new IllegalArgumentException(
                    "Duplicate order IDs");
        }
        for (String id : ids) {
            if (!id.matches("[A-Za-z0-9-]{1,64}")) {
                throw new IllegalArgumentException("Invalid order ID");
            }
        }

        return Flux.fromIterable(ids)
                .flatMap(id -> loadOne(id)
                        .map(value -> AggregateOutcome.success(id, value))
                        .onErrorResume(
                                UpstreamFailure.class,
                                e -> Mono.just(AggregateOutcome.failure(
                                        id, new SourceError(e.source, e.code))))
                        .onErrorResume(
                                TimeoutException.class,
                                e -> Mono.just(AggregateOutcome.failure(
                                        id, new SourceError(
                                                "aggregation",
                                                "DEADLINE_EXCEEDED"))))
                        .onErrorResume(
                                WebClientRequestException.class,
                                e -> Mono.just(AggregateOutcome.failure(
                                        id, new SourceError(
                                                "http", "REQUEST_FAILURE")))),
                        maxConcurrentOrders);
    }

    private Mono<OrderAggregate> loadOne(String id) {
        return fetch(
                orders, "orders",
                "/v1/orders/{id}", OrderDto.class, id)
                .flatMap(order ->
                        Mono.zip(
                                fetch(customers, "customers",
                                        "/v1/customers/{id}",
                                        CustomerDto.class,
                                        order.customerId()),
                                fetch(inventory, "inventory",
                                        "/v1/inventory/{sku}",
                                        InventoryDto.class,
                                        order.sku()),
                                fetch(payments, "payments",
                                        "/v1/payments/orders/{id}",
                                        PaymentDto.class, id))
                                .map(tuple -> new OrderAggregate(
                                        id, order,
                                        tuple.getT1(),
                                        tuple.getT2(),
                                        tuple.getT3())))
                .timeout(Duration.ofSeconds(5));
    }

    private <T> Mono<T> fetch(
            WebClient client,
            String source,
            String uriTemplate,
            Class<T> type,
            Object... variables) {

        return Mono.defer(() ->
                        client.get()
                                .uri(uriTemplate, variables)
                                .accept(MediaType.APPLICATION_JSON)
                                .retrieve()
                                .onStatus(
                                        status -> status.value() == 503,
                                        response -> Mono.just(
                                                new Retryable503(source)))
                                .onStatus(
                                        HttpStatusCode::isError,
                                        response -> Mono.just(
                                                new UpstreamFailure(
                                                        source,
                                                        "HTTP_" +
                                                        response.getStatusCode()
                                                                .value())))
                                .bodyToMono(type)
                                .switchIfEmpty(Mono.error(
                                        new UpstreamFailure(
                                                source, "EMPTY_BODY"))))
                // Per-attempt upper bound.
                .timeout(Duration.ofSeconds(2))
                .onErrorMap(
                        TimeoutException.class,
                        e -> new UpstreamFailure(
                                source, "ATTEMPT_TIMEOUT"))
                // One retry on HTTP 503 only.
                .retryWhen(
                        Retry.backoff(1, Duration.ofMillis(100))
                                .maxBackoff(Duration.ofMillis(250))
                                .jitter(0.5)
                                .filter(e -> e instanceof Retryable503)
                                .onRetryExhaustedThrow(
                                        (spec, signal) -> signal.failure()));
    }
}
~~~

### 9.1. Analyzing Implementation Semantics

- `aggregate` validates inputs before HTTP calls, blocking oversized batches and duplicates.
- `Flux.fromIterable(ids)` performs no I/O until subscribed.
- `flatMap(...,maxConcurrentOrders)` keeps at most N logical orders active for one subscription.
- `loadOne` starts with Orders GET; then `Mono.zip` subscribes to the three independent calls.
- `timeout(2s)` is placed **before** retry, bounding each attempt individually.
- `retryWhen(Retry.backoff(1,...))` retries only typed 503, at most **two total attempts**.
- `onRetryExhaustedThrow` preserves the typed failure for source classification.
- `timeout(5s)` wraps a single order: Orders fetch, fan-out, and waits.
- `onErrorResume` turns recognized errors into per-order outcomes without dropping IDs.
- Unexpected codec/schema exceptions **fail-fast** at the batch level in the lab version; do not mask programmer/protocol bugs.
- No `block()` or ad-hoc `subscribe()` exists inside the mapper.

### 9.2. 429 Retry Intentionally Disabled

HTTP 429 is mapped to `HTTP_429` and returned as an explicit failure. The lab does not retry it because it lacks a `Retry-After` parser and shared partner rate limiter. Production may allow 429 retries when policy supports delay-seconds/HTTP-date, an overall deadline, a retry budget, and upstream quotas. Never retry 429 with `Retry.fixedDelay` and assume server compliance.

### 9.3. Explicit Limitations of the Initial Version

The code still requires production hardening: shared bulkheads across batches, rate limiters, dedicated connection provider/pool isolation, auth/TLS/proxy, metrics/tracing, bounded codecs, end-to-end **batch** deadlines, backpressure tests, and business-contract error mapping. `WebClientRequestException` returns `REQUEST_FAILURE` and is **not** retried because causes may include TLS trust/hostname failures.

Specifically, a 5 s per-order deadline does not mean 100 orders at concurrency 6 finish in 5 s; that takes multiple waves. If a caller has a 10 s batch deadline, add an outer timeout or switch to an asynchronous job.

## 10. WebFlux Endpoint Streaming NDJSON

~~~java
package example.integration;

import java.util.List;
import org.springframework.http.MediaType;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;
import reactor.core.publisher.Flux;

@RestController
@RequestMapping("/aggregations")
public final class AggregationController {
    private final OrderAggregationService service;

    public AggregationController(OrderAggregationService service) {
        this.service = service;
    }

    @GetMapping(
            value = "/orders",
            produces = MediaType.APPLICATION_NDJSON_VALUE)
    public Flux<OrderAggregationService.AggregateOutcome>
    aggregate(@RequestParam("ids") List<String> ids) {
        return service.aggregate(ids);
    }
}
~~~

An NDJSON response may look like:

~~~text
{"orderId":"A-2","value":{"orderId":"A-2","order":{"id":"A-2","customerId":"C-2","sku":"SKU-2"},"customer":{"id":"C-2","tier":"SILVER"},"inventory":{"sku":"SKU-2","available":4},"payment":{"orderId":"A-2","status":"SETTLED"}},"error":null}
{"orderId":"A-1","value":null,"error":{"source":"payments","code":"HTTP_503"}}
~~~

NDJSON emits **one JSON object per line**, not a JSON array. Records may arrive in completion order. If the business requires a JSON array, `collectList()` can be used **after bounding inputs and memory**; that waits for the whole batch and increases buffering. Input validation errors should map to HTTP 400 via controller advice, not default HTTP 500.

## 11. Preserving Order When Required by Contract

`flatMap` emits results as they complete, not in input order. Given `[A-1,A-2,A-3]`, the response might be `[A-2,A-3,A-1]`. Each outcome carries `orderId` so callers can correlate them.

If the API requires exact input order:

~~~java
Flux<AggregateOutcome> ordered =
        Flux.fromIterable(ids)
                .flatMapSequential(
                        id -> loadOne(id)
                                .map(value ->
                                        AggregateOutcome.success(id, value))
                                .onErrorResume(
                                        UpstreamFailure.class,
                                        e -> Mono.just(
                                                AggregateOutcome.failure(
                                                        id,
                                                        new SourceError(
                                                                e.source,
                                                                e.code)))),
                        maxConcurrentOrders,
                        1);
~~~

This snippet abbreviates error mapping to focus on the operator. `flatMapSequential` still subscribes up to N inner publishers concurrently, but may buffer A-2/A-3 results while A-1 is slow (**head-of-line blocking**). `concatMap` preserves order by processing one ID at a time, reducing concurrency to 1.

If the caller requires a JSON array:

~~~java
Mono<List<AggregateOutcome>> results =
        service.aggregate(ids).collectList();
~~~

Use this only when input/output bytes and counts are bounded. `collectList()` waits for all IDs to finish, increases buffering, and stops incremental streaming.

## 12. Partial Results and Proper Business Error Handling

This exercise selects **per-order outcomes**: an order failing at Payments gets `SourceError("payments","HTTP_503")`, while other orders can still succeed. Unexpected schema/decoder errors still fail-fast, because masking them as "no data" is dangerous.

| Policy | Behavior | Best fit |
| --- | --- | --- |
| Fail-fast batch | One source error cancels the batch | All-or-nothing processing |
| Per-order outcome | Each ID has success or error | Dashboards / batch reads |
| Per-source partial | Optional field missing with error metadata | Optional enrichment |
| Stale cache | Return stale data + freshness marker | Freshness contract exists |
| Bounded retry | Retry typed transient failures | Read-only operations |
| Async reconciliation | Background job continues / checkpoints | Large batches |

**Never fabricate data:**

~~~java
// WRONG: cannot assume Payments settled.
return getPayment(orderId)
        .onErrorReturn(new PaymentDto(orderId, "SETTLED"));
~~~

**Never silently drop an ID:**

~~~java
// WRONG: on error, orderId vanishes from results.
return loadOne(orderId)
        .onErrorResume(e -> Mono.empty());
~~~

If the business accepts an optional payment field, use `Optional`/nullable fields alongside explicit error source/category metadata, never a fabricated success default.

### 12.1. Error Classification

| Error | Category | Retry in lab |
| --- | --- | --- |
| 200 valid JSON | Success | No |
| 404 | Not found | No |
| 400/422 | Bad input/contract | No |
| 401/403 | Authentication/permission | No |
| 429 | Throttled | No |
| 503 | Transient unavailable | **Once** |
| 200 malformed JSON | Decoder/protocol error | No |
| Connect refused | Request failure | No |
| TLS hostname/trust failure | Security/config | No |
| Per-attempt timeout | `ATTEMPT_TIMEOUT` | No |
| Total order deadline | `DEADLINE_EXCEEDED` | No |
| Caller cancellation | Cancelled | No |

A `WebClientRequestException` can wrap TLS/config failures, so never retry everything matching that superclass. If production retries network failures, classify the root cause and prove operation safety.

## 13. Multi-Scope Timeouts

~~~mermaid
flowchart TD
    A["aggregate(ids): batch subscription"] --> B["flatMap concurrency=6"]
    B --> C["loadOne(A-1): total 5 seconds"]
    C --> D["Orders GET: attempt timeout 2s"]
    D --> E["Optional retry HTTP 503 + backoff"]
    E --> F["Mono.zip Customer/Inventory/Payment"]
    F --> G["Each GET: attempt timeout 2s"]
    G --> H["AggregateOutcome success/error"]
~~~

- `timeout(2s)` **before** `retryWhen`: per GET attempt.
- `retryWhen(Retry.backoff(1,...))`: at most one retry, plus backoff.
- `timeout(5s)` around `loadOne`: total per order including Orders + three downstreams + retries.
- No global batch deadline in the default service.

With 100 IDs and concurrency=6, the batch runs in multiple waves. Each order finishing within 5 s does not mean the whole batch finishes within 5 s.

### 13.1. Be Careful with Flux.timeout

~~~java
Flux<AggregateOutcome> idleTimed =
        service.aggregate(ids).timeout(Duration.ofSeconds(10));
~~~

On `Flux`, the `timeout(Duration)` overload is an **inter-signal idle timeout**, not necessarily a total batch wall-clock deadline. If the entire batch must finish within 10 s and buffering is acceptable because input is bounded:

~~~java
Mono<List<AggregateOutcome>> wholeBatch =
        service.aggregate(ids)
                .collectList()
                .timeout(Duration.ofSeconds(10));
~~~

`Mono.timeout(10s)` here bounds total batch completion, though `collectList` consumes memory and requires output byte caps. For streaming, build a total deadline using a monotonic time budget/cancellation source and propagate remaining time; test that a truncated partial stream is never treated as success.

### 13.2. Cancellation

When the caller cancels the subscription:

- `flatMap` cancels active inner publishers.
- The HTTP connector attempts to cancel I/O and release resources.
- Retry timers must not continue sending calls after cancellation.
- Never nest manual `subscribe()` calls inside mappers.
- Cancellation does not guarantee remote side effects rolled back; this lab only performs GETs.

## 14. Retry Amplification Despite Bounded Concurrency

50 orders × 4 GETs = 200 initial requests. If every GET hits 503 once and then succeeds, **up to 400 application-level attempts** occur.

Actual HTTP requests can be higher due to transparent retries, auth refreshes, or redirects; or lower because `Mono.zip` cancels sibling calls when one source fails. Count them with an HTTP loopback server and engine metrics.

### 14.1. Retries Hold the Logical Order Slot

In this service, `fetch(...)` includes backoff, so an order remains active in `flatMap` while waiting to retry. This lowers active new orders and can reduce throughput. A shared bulkhead placed outside the entire retry chain also holds permits during backoff delays; choose operator ordering intentionally.

### 14.2. 429 and Retry-After

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 4
~~~

`Retry-After: 4` means **4 seconds**, not 4 ms; the header can also be an HTTP-date. Reactor `Retry.backoff` does not automatically parse `Retry-After`. The lab intentionally returns `HTTP_429` instead of retrying before having a shared rate limiter, deadline, and parser.

### 14.3. Do Not Apply GET Retry Policy to POST

A POST may have committed on the server before the response was lost. If extending this exercise with POST, retry only when the upstream provides an explicit idempotency contract; use the **same key and payload** per logical command, and reconcile unknown outcomes. Never fire two concurrent payment POSTs to reduce tail latency.

## 15. Shared Bulkhead Across Batch Subscriptions

The `flatMap(...,6)` bound exists only per subscription. With 10 concurrent callers, up to 60 logical orders can run simultaneously. To protect Payments across the whole JVM, use a shared bulkhead:

~~~java
import java.time.Duration;

import io.github.resilience4j.bulkhead.Bulkhead;
import io.github.resilience4j.bulkhead.BulkheadConfig;
import io.github.resilience4j.reactor.bulkhead.operator.BulkheadOperator;

import reactor.core.publisher.Mono;

Bulkhead paymentsBulkhead = Bulkhead.of(
        "payments",
        BulkheadConfig.custom()
                .maxConcurrentCalls(8)
                .maxWaitDuration(Duration.ZERO)
                .build());

Mono<PaymentDto> guarded = fetch(
        payments, "payments",
        "/v1/payments/orders/{id}",
        PaymentDto.class, orderId)
        .transformDeferred(
                BulkheadOperator.of(paymentsBulkhead));
~~~

This is a fragment requiring compatible Resilience4j Bulkhead and Reactor integration versions. `paymentsBulkhead` must be a **singleton/shared bean** injected into all service instances in the JVM, not created per request. It does not automatically enforce a global bound across **multiple replicas**. When permits are exhausted, `BulkheadFullException` should map to an overloaded error rather than retrying infinitely.

**Operator order matters:** this example wraps `fetch` including retries, so permits are held during backoff. To hold permits only while a network attempt is active, extract `oneAttempt`, apply the bulkhead to the attempt, put retry outside, and test cancellation/retries.

### 15.1. Limits Do Not Substitute for One Another

| Mechanism | Bounds | Does not replace |
| --- | --- | --- |
| `flatMap` concurrency | Active inner publishers/batch | Global JVM protection |
| Shared bulkhead | Active operations/downstream | Rate limit |
| Rate limiter | Requests started/second | Connection pool |
| Connection pool | Connections/streams/pending | Logical batch queue |
| Timeout/deadline | Wait duration | Idempotency |
| Retry budget | Attempts/delay | Server error remediation |
| Circuit breaker | Admission when downstream unhealthy | Concurrency/rate policy |

HTTP/2 can multiplex many streams on one TCP connection, so `maxConnections=8` does not guarantee at most eight active HTTP requests. Conversely, a small pool limit can build a huge pending queue without bulkheads/backpressure.

## 16. Per-Downstream Pool Isolation

The four WebClient facades in section 7 **can share** Reactor Netty resources. If Catalog streaming or Payments slows down, evaluate whether connection pools should be isolated per downstream/trust boundary.

Example creating a dedicated connector for Payments:

~~~java
import java.time.Duration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

ConnectionProvider pool =
        ConnectionProvider.builder("payments-pool")
                .maxConnections(12)
                .pendingAcquireMaxCount(24)
                .pendingAcquireTimeout(Duration.ofMillis(250))
                .build();

HttpClient http = HttpClient.create(pool)
        .responseTimeout(Duration.ofSeconds(2));

WebClient paymentsClient = WebClient.builder()
        .baseUrl(paymentsBaseUrl)
        .clientConnector(new ReactorClientHttpConnector(http))
        .build();

// Dispose provider at managed application shutdown:
// pool.dispose();
~~~

`paymentsBaseUrl` is a configuration variable not declared in this fragment. When creating a custom connector, re-verify Spring Boot customizers, TLS/proxy settings, Observation, and lifecycle. `ConnectionProvider` must be disposed after in-flight requests drain; splitting pools increases total resource usage, requiring capacity planning. Across multiple replicas, each instance holds its own pool, multiplying aggregate connections and rate.

## 17. Backpressure, Buffering, and Memory

A 100-ID batch is bounded, yet if a downstream consumer is very slow, completed inner publishers can still buffer; `flatMap(concurrency)` is not a global memory cap. Ensure:

- Max input count and request URL/query size bounds.
- Max JSON response decoded bytes/codec memory.
- Bounded orders per batch.
- Shared per-service bulkheads/rate limiters.
- Pool pending limits.
- No `collectList()` on unbounded sources.
- Awareness that `flatMapSequential` can buffer head-of-line items.
- Slow subscriber/cancellation tests.
- CPU/heap/GC and event-loop metrics.
- Batch deadlines or async jobs for large volumes.

When a batch needs 100,000 IDs, total fan-out reaches 400,000 GETs before retries. A single long HTTP connection can exceed gateway timeouts. Prefer async jobs with checkpoints, persisted outcomes, paging, and bounded workers instead of raising concurrency indefinitely.

### 17.1. DataBuffer Ownership and Response Body Lifecycle

In WebFlux/Reactor Netty, some `DataBuffer` instances are backed by Netty reference-counted `ByteBuf` objects. Using `.bodyToMono(OrderDto.class)`, standard decoders manage body consumption; if consuming raw `DataBuffer` directly, consumers must obey API ownership/release semantics. Buffer leaks happen when errors or cancellations abort processing mid-stream.

Example merely counting chunk sizes of a binary response, **not** parsing JSON:

~~~java
import org.springframework.core.io.buffer.DataBuffer;
import org.springframework.core.io.buffer.DataBufferUtils;

Flux<Integer> chunkSizes = webClient.get()
        .uri("/v1/binary")
        .retrieve()
        .bodyToFlux(DataBuffer.class)
        .map(buffer -> {
            try {
                return buffer.readableByteCount();
            } finally {
                DataBufferUtils.release(buffer);
            }
        })
        .doOnDiscard(
                DataBuffer.class,
                DataBufferUtils::release);
~~~

`webClient` is a pre-configured instance; this snippet illustrates lifecycle only. If the application only needs a JSON DTO, **do not** drop down to raw `DataBuffer`, convert to `String`, and re-parse. `DataBufferUtils.join(...)` is an aggregation that consumes memory/copies and does not make a pipeline zero-copy. Test error, cancellation, discard, codec limits, and event-loop utilization before altering the default decoding path.

## 18. Accurate Metrics and Tracing

Suggested **illustrative** metrics (not provided out-of-the-box by WebClient):

| Metric | Scope |
| --- | --- |
| `aggregation.batch.total` | One batch API invocation |
| `aggregation.order.total` | Per order item |
| `aggregation.order.inflight` | Active logical items |
| `aggregation.order.duration` | From Orders lookup to fan-in |
| `integration.http.attempts` | Physical HTTP attempts |
| `integration.retry.count` | Attempts after initial |
| `integration.source.errors` | 404/429/503/timeout/decoder by source |
| `integration.pool.pending` | Waiting for connection |
| `integration.pool.acquire.duration` | Acquire wait time |
| `aggregation.partial.results` | Batches with per-ID errors |
| `aggregation.batch.duration` | Full batch completion |
| `jvm.gc.pause` | GC pressure |

Tags include downstream, operation template, outcome, status class, and client version; never use raw order ID, token, tenant ID, full URL/query, or idempotency key as metric labels.

### 18.1. HTTP 200 Does Not Mean the Whole Batch Succeeded

A streaming endpoint can return HTTP 200 NDJSON containing 48 successes and 2 failure objects. Watching only `http.server.requests{status=200}` misses business failures. Record `partial_failure_count` and per-item error categories.

### 18.2. Tracing and Context

One parent span for the batch, with child spans/events per item/HTTP attempt if sampling permits. In Reactor, verify context propagation across scheduler/thread switches; do not rely on manual Java `ThreadLocal` without a context bridge. 100% tracing on massive fan-out adds overhead, so configure sampling and retention per policy.

## 19. Practical Failure Matrix

| Scenario | Outcome | What to assert |
| --- | --- | --- |
| All four sources return 200 JSON | Success | All 4 DTOs present |
| Orders 404 | Failure `orders/HTTP_404` | 3 downstream sources not called |
| Customer 503 → 200 | Success | Customer called exactly 2 attempts |
| Payment 503 → 503 | Failure `payments/HTTP_503` | No 3rd attempt |
| Inventory 429 | Failure `inventory/HTTP_429` | 429 not retried |
| Customer 204 empty | Failure `customers/EMPTY_BODY` | Not silently empty |
| Slow response >2s | `ATTEMPT_TIMEOUT` for right source | Attempt stopped per policy |
| Total order >5s | `DEADLINE_EXCEEDED` | Does not hang forever |
| Invalid/duplicate ID | Local validation | 0 HTTP calls |
| Caller cancel | Cancelled stream | No new retries sent |
| Malformed JSON | Decoder error | Not turned into success |

When one source in `Mono.zip` fails, other sources may have already received HTTP requests before being cancelled. Do not infer exact total wire counts from outcome counts alone.

## 20. Anti-Patterns to Avoid

**"Unbounded `flatMap` is always safe."** No. With large inputs, subscription counts and pool queues can spike sharply.

**"`flatMap(...,6)` protects Payments across the cluster."** No. Each batch has its own cap, and multiple replicas multiply load.

**"Pool `maxConnections=6` means six HTTP/2 requests."** Not necessarily; HTTP/2 multiplexing differs from HTTP/1.1.

**"A connection cap also limits requests/second."** False. Fast calls can easily exceed quotas.

**"`Mono.zip` will return a tuple if one source emits `Mono.empty()`."** No; every source must emit a value.

**"When a downstream fails, assume `state=SETTLED`."** Business-incorrect.

**"`onErrorResume(e -> Mono.empty())` is partial-result handling."** It drops items from the output.

**"`WebClientRequestException` is always transient."** It can result from TLS trust/hostname/config errors.

**"`Retry.backoff` reads `Retry-After` automatically."** No.

**"Higher concurrency always means faster."** Pool pending wait, CPU, GC, and 429s can worsen p99.

**"`block()` inside `map` is still reactive."** It is blocking and can stall the event loop.

**"A new `WebClient` per ID ensures isolation."** Creates unnecessary engines and connection pools.

**"NDJSON preserves order automatically."** `flatMap` emits in completion order.

**"Cancelling on the caller means the partner rolled back all work."** Not guaranteed, especially for writes.

**"JUnit returning all results means concurrency is tested."** You must measure peak in-flight count or controlled permits.

**"A 503 retry adds at most one HTTP call per batch."** Each source and ID has its own retry policy.

## 21. Testing Architecture

| Layer | Tool | Evidence |
| --- | --- | --- |
| Reactor concurrency | StepVerifier virtual time | Active publishers ≤ N |
| Domain JSON mapping | Jackson/JUnit | Correct DTOs |
| HTTP request contract | MockWebServer | Method/path/header/body |
| Retry | MockWebServer/virtual scheduler | Exact attempts and delay policy |
| Partial error | MockWebServer | Error item present, no dropped IDs |
| Timeout/cancel | Controlled delayed response | Cancellation/release |
| Shared bulkhead | Fake async Mono and singleton bulkhead | Global per-JVM cap |
| Pool/network | Reactor Netty metrics + loopback load | Connections/queue/tail latency |
| End-to-end | Load test with synthetic server | p95/p99, errors, QPS, GC |

`MockRestServiceServer` intercepts Spring `RestClient`/`RestTemplate` request factories and is unsuitable for directly proving Reactor Netty network behavior. For WebClient, use a fake `ExchangeFunction`, MockWebServer, or WireMock; each tool answers different questions.

## 22. Unit Testing Concurrency with StepVerifier Virtual Time

A proper concurrency test must **count how many jobs are active at the same instant**, not merely assert all results arrived at the end. Use `Mono.defer` to increment a counter upon inner publisher subscription, `doFinally` to decrement on complete/error/cancel, and `Mono.delay` to simulate a waiting call.

~~~java
package example.integration;

import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;

import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class ConcurrencyBoundTest {

    @Test
    void flatMapNeverSubscribesMoreThanThreeActiveJobs() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        StepVerifier.withVirtualTime(() ->
                Flux.range(1, 12)
                        .flatMap(id -> Mono.defer(() -> {
                            int current = active.incrementAndGet();

                            peak.accumulateAndGet(
                                    current, Math::max);

                            return Mono.delay(
                                            Duration.ofMillis(100))
                                    .map(tick -> id)
                                    .doFinally(signal ->
                                            active.decrementAndGet());
                        }), 3))
                .expectSubscription()
                .thenAwait(Duration.ofSeconds(2))
                .expectNextCount(12)
                .verifyComplete();

        assertEquals(3, peak.get());
        assertEquals(0, active.get());
    }
}
~~~

### 22.1. What Does This Test Prove?

- The source has 12 IDs.
- At most 3 inner Monos are active at any given moment.
- Each inner takes 100 ms of **virtual time**, without sleeping 1.2 s in real time.
- At completion, zero active inner publishers remain.
- It does not test TCP, TLS, or the WebClient connector—this is an **operator-level test**.

`StepVerifier.withVirtualTime` must receive a **supplier creating the publisher inside**, so time-dependent operators use the virtual scheduler; if the code captured a real scheduler earlier, virtual time will not replace it automatically. Tests should not rely on emission order from `flatMap`, since multiple emissions can land on the same virtual tick.

### 22.2. Cancellation Starts No Further Work

~~~java
@Test
void cancellingStopsPendingItems() {
    AtomicInteger subscribed = new AtomicInteger();
    AtomicInteger terminated = new AtomicInteger();

    StepVerifier.withVirtualTime(() ->
            Flux.range(1, 100)
                    .flatMap(id -> Mono.defer(() -> {
                        subscribed.incrementAndGet();

                        return Mono.delay(Duration.ofDays(1))
                                .map(tick -> id)
                                .doFinally(signal ->
                                        terminated.incrementAndGet());
                    }), 3))
            .expectSubscription()
            .then(() -> assertEquals(
                    3, subscribed.get()))
            .thenCancel()
            .verify();

    assertEquals(3, subscribed.get());
    assertEquals(3, terminated.get());
}
~~~

Place this method in `ConcurrencyBoundTest` above. It verifies Reactor cancels inner publishers, not that an HTTP server stopped remote processing; to verify connector/body release, use a controlled HTTP integration test.

### 22.3. Measuring Concurrency Inside the Service Pipeline

In the example above, each Mono represents one logical order. To prove total in-flight HTTP calls across the four downstreams, place counters in a fake HTTP `ExchangeFunction` or test server and group by service. Never place a counter outside `Mono.zip` and conclude the whole system only issues three HTTP requests; each active order fans out three requests.

## 23. HTTP Integration Test with Four MockWebServers

To avoid depending on production endpoints, spin up four loopback HTTP servers returning JSON by requested ID. The test verifies:

- Each order calls Orders first, then customer/inventory/payment.
- Two IDs produce two complete outcomes.
- HTTP request count to each downstream is exactly two.
- GET paths and `Accept` headers are correct.
- Results are not mismatched even if responses finish out of order.

Example using MockWebServer 4.x:

~~~java
package example.integration;

import static org.junit.jupiter.api.Assertions.*;

import java.io.IOException;
import java.time.Duration;
import java.util.List;
import java.util.Set;
import java.util.concurrent.TimeUnit;
import java.util.stream.Collectors;

import okhttp3.mockwebserver.Dispatcher;
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import okhttp3.mockwebserver.RecordedRequest;

import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;

import example.integration.OrderAggregationService.AggregateOutcome;

class AggregationHttpTest {

    private static MockResponse json(String body) {
        return new MockResponse()
                .setResponseCode(200)
                .addHeader("Content-Type", "application/json")
                .setBody(body);
    }

    private static String lastSegment(RecordedRequest request) {
        String path = request.getPath();
        return path.substring(path.lastIndexOf('/') + 1);
    }

    private static final class Partners implements AutoCloseable {
        final MockWebServer orders = new MockWebServer();
        final MockWebServer customers = new MockWebServer();
        final MockWebServer inventory = new MockWebServer();
        final MockWebServer payments = new MockWebServer();

        Partners() throws IOException {
            orders.start();
            customers.start();
            inventory.start();
            payments.start();

            orders.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/orders/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String id = lastSegment(request);
                    String suffix =
                            id.substring(id.lastIndexOf('-') + 1);

                    return json(
                            "{\"id\":\"" + id +
                            "\",\"customerId\":\"C-" + suffix +
                            "\",\"sku\":\"SKU-" + suffix + "\"}");
                }
            });

            customers.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/customers/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String id = lastSegment(request);
                    return json(
                            "{\"id\":\"" + id +
                            "\",\"tier\":\"GOLD\"}");
                }
            });

            inventory.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/inventory/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String sku = lastSegment(request);
                    return json(
                            "{\"sku\":\"" + sku +
                            "\",\"available\":8}");
                }
            });

            payments.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    if (!request.getPath()
                            .startsWith("/v1/payments/orders/")) {
                        return new MockResponse().setResponseCode(404);
                    }

                    String orderId = lastSegment(request);
                    return json(
                            "{\"orderId\":\"" + orderId +
                            "\",\"status\":\"SETTLED\"}");
                }
            });
        }

        OrderAggregationService service(int concurrency) {
            return new OrderAggregationService(
                    WebClient.builder()
                            .baseUrl(orders.url("/").toString())
                            .build(),
                    WebClient.builder()
                            .baseUrl(customers.url("/").toString())
                            .build(),
                    WebClient.builder()
                            .baseUrl(inventory.url("/").toString())
                            .build(),
                    WebClient.builder()
                            .baseUrl(payments.url("/").toString())
                            .build(),
                    concurrency);
        }

        @Override
        public void close() throws IOException {
            orders.shutdown();
            customers.shutdown();
            inventory.shutdown();
            payments.shutdown();
        }
    }

    @Test
    void joinsFourSourcesForEachOrder() throws Exception {
        try (Partners p = new Partners()) {
            List<AggregateOutcome> results =
                    p.service(2)
                            .aggregate(List.of("A-1", "A-2"))
                            .collectList()
                            .block(Duration.ofSeconds(10));

            assertNotNull(results);
            assertEquals(2, results.size());
            assertTrue(results.stream()
                    .allMatch(AggregateOutcome::succeeded));

            Set<String> ids = results.stream()
                    .map(AggregateOutcome::orderId)
                    .collect(Collectors.toSet());

            assertEquals(Set.of("A-1", "A-2"), ids);

            for (AggregateOutcome outcome : results) {
                assertEquals(
                        outcome.orderId(),
                        outcome.value().order().id());
                assertEquals(
                        outcome.value().order().customerId(),
                        outcome.value().customer().id());
                assertEquals(
                        outcome.value().order().sku(),
                        outcome.value().inventory().sku());
                assertEquals(
                        outcome.orderId(),
                        outcome.value().payment().orderId());
            }

            assertEquals(2, p.orders.getRequestCount());
            assertEquals(2, p.customers.getRequestCount());
            assertEquals(2, p.inventory.getRequestCount());
            assertEquals(2, p.payments.getRequestCount());

            RecordedRequest request =
                    p.orders.takeRequest(1, TimeUnit.SECONDS);

            assertNotNull(request);
            assertEquals("GET", request.getMethod());
            assertTrue(request.getPath()
                    .startsWith("/v1/orders/"));
            assertEquals(
                    "application/json",
                    request.getHeader("Accept"));
        }
    }

    @Test
    void payment503TwiceProducesExplicitFailure()
            throws Exception {

        try (Partners p = new Partners()) {
            p.payments.setDispatcher(new Dispatcher() {
                @Override
                public MockResponse dispatch(RecordedRequest request) {
                    return new MockResponse().setResponseCode(503);
                }
            });

            List<AggregateOutcome> results =
                    p.service(2)
                            .aggregate(List.of("A-1"))
                            .collectList()
                            .block(Duration.ofSeconds(10));

            assertNotNull(results);
            assertEquals(1, results.size());

            AggregateOutcome failure = results.get(0);
            assertFalse(failure.succeeded());
            assertEquals("A-1", failure.orderId());
            assertEquals("payments", failure.error().source());
            assertEquals("HTTP_503", failure.error().code());

            // Initial + exactly one 503 retry.
            assertEquals(2, p.payments.getRequestCount());
        }
    }

    @Test
    void invalidOrDuplicateIdsNeverStartHttpCalls()
            throws Exception {

        try (Partners p = new Partners()) {
            OrderAggregationService service = p.service(2);

            assertThrows(
                    IllegalArgumentException.class,
                    () -> service.aggregate(
                            List.of("A-1", "A-1")));

            assertThrows(
                    IllegalArgumentException.class,
                    () -> service.aggregate(
                            List.of("invalid/id")));

            assertEquals(0, p.orders.getRequestCount());
            assertEquals(0, p.payments.getRequestCount());
        }
    }
}
~~~

### 23.1. What This Test Proves and Does Not Prove

The test goes over loopback HTTP sockets, not merely mocking Java methods. It verifies request paths, `Accept`, JSON bodies, counts, and a single 503 retry. However:

- It does not automatically prove HTTPS hostname verification, proxies, or mTLS.
- `getRequestCount()` counts requests the server **received**, not failed connect attempts that never reached the server.
- This test does not measure max in-flight HTTP requests: doing so requires concurrency counters in the Dispatcher/signal lifecycle or engine instrumentation.
- Never treat localhost response latency as representative of production WAN.
- The test does not prove rate limiters or global bulkheads across multiple callers.

### 23.2. Why Does the Test Not Assert Response Order?

Both IDs execute via `flatMap`, so A-2 can finish before A-1. The test uses `Set<String>` to verify IDs, then checks `order.id`/`customer.id`/`inventory.sku`/`payment.orderId` **within each AggregateOutcome**. That verifies accurate fan-in semantics.

If using `flatMapSequential`, you can assert A-1 arrives before A-2, while also testing head-of-line buffering.

### 23.3. Max Count in the Payment 503 Test

When Payment for A-1 returns 503 twice, `payments.getRequestCount()==2`. Orders, Customers, and Inventory may receive requests and either cancel or complete depending on timing; do not assert arbitrary exact request counts on sibling sources in the failure branch unless the Dispatcher/test deterministically controls timing.

## 24. Adding Tests for 429, 404, and Empty Body

Place these methods in `AggregationHttpTest` using the `Partners` fixture from section 23.

### 24.1. HTTP 429 Not Retried in Lab

~~~java
@Test
void inventory429DoesNotRetry() throws Exception {
    try (Partners p = new Partners()) {
        p.inventory.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return new MockResponse()
                        .setResponseCode(429)
                        .addHeader("Retry-After", "3");
            }
        });

        List<AggregateOutcome> outcomes =
                p.service(1)
                        .aggregate(List.of("A-1"))
                        .collectList()
                        .block(Duration.ofSeconds(10));

        assertNotNull(outcomes);
        assertEquals(1, outcomes.size());
        assertFalse(outcomes.get(0).succeeded());
        assertEquals(
                "inventory", outcomes.get(0).error().source());
        assertEquals(
                "HTTP_429", outcomes.get(0).error().code());

        // Intentionally NOT retried by lab policy.
        assertEquals(1, p.inventory.getRequestCount());
    }
}
~~~

`Retry-After: 3` is not parsed in the lab baseline. The right result is returning failure rather than retrying before three seconds elapse. In the extension, if retrying 429, implement the parser + fake clock/virtual time + total deadline and test `Retry-After` seconds/HTTP-date.

### 24.2. Orders 404 Does Not Fan Out

~~~java
@Test
void missingOrderNeverRequestsOtherServices()
        throws Exception {

    try (Partners p = new Partners()) {
        p.orders.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return new MockResponse().setResponseCode(404);
            }
        });

        List<AggregateOutcome> outcomes =
                p.service(1)
                        .aggregate(List.of("A-1"))
                        .collectList()
                        .block(Duration.ofSeconds(10));

        assertNotNull(outcomes);
        assertEquals(1, outcomes.size());
        assertEquals(
                "orders", outcomes.get(0).error().source());
        assertEquals(
                "HTTP_404", outcomes.get(0).error().code());

        assertEquals(1, p.orders.getRequestCount());
        assertEquals(0, p.customers.getRequestCount());
        assertEquals(0, p.inventory.getRequestCount());
        assertEquals(0, p.payments.getRequestCount());
    }
}
~~~

### 24.3. Empty Body Must Produce an Explicit Error

~~~java
@Test
void emptyCustomerBodyIsNotTreatedAsSuccess()
        throws Exception {

    try (Partners p = new Partners()) {
        p.customers.setDispatcher(new Dispatcher() {
            @Override
            public MockResponse dispatch(RecordedRequest request) {
                return new MockResponse().setResponseCode(204);
            }
        });

        List<AggregateOutcome> outcomes =
                p.service(1)
                        .aggregate(List.of("A-1"))
                        .collectList()
                        .block(Duration.ofSeconds(10));

        assertNotNull(outcomes);
        assertEquals(1, outcomes.size());
        assertFalse(outcomes.get(0).succeeded());
        assertEquals(
                "customers", outcomes.get(0).error().source());
        assertEquals(
                "EMPTY_BODY", outcomes.get(0).error().code());
    }
}
~~~

This is the lab rule: a `CustomerDto` is mandatory, so 204/empty body counts as a response contract violation. For a valid 204 DELETE, the mapping differs.

## 25. Testing Deadlines, Cancellation, and Backpressure

### 25.1. Delayed Response with MockWebServer

MockWebServer can delay headers/bodies to test timeouts:

~~~java
new MockResponse()
        .setResponseCode(200)
        .setHeader("Content-Type", "application/json")
        .setHeadersDelay(3, TimeUnit.SECONDS)
        .setBody("""
                {"id":"A-1","customerId":"C-1","sku":"SKU-1"}
                """);
~~~

Enqueue this response into the Orders dispatcher/queue test, and assert operation A-1 returns `SourceError("orders","ATTEMPT_TIMEOUT")` when the per-attempt timeout is 2 s. You do not need to make tests sleep many seconds if you decouple the HTTP client adapter and inject a Reactor scheduler/fake `ExchangeFunction`; keep socket-level delay tests short and few, and test timeout logic with virtual time.

**Note:** `setHeadersDelay` exercises local server/HTTP engine timing and can be affected by CI scheduler jitter; when measuring exact backoff/deadlines and attempt counts, prefer virtual-time unit tests. Never fill a test suite with hundreds of real sleeps that cause flakiness.

### 25.2. Slow Body Differs from Slow Headers

A response can deliver headers immediately while dribbling body chunks slowly. Testing only header delays does not prove behavior on slow bodies. Reactor Netty response timeout, per-attempt `Mono.timeout`, and read timeout have distinct semantics. Add dedicated body delay/throttle cases and observe upstream connection release after cancellation.

### 25.3. Cancellation Test

The `cancellingStopsPendingItems` test in section 22 proves active inner subscriptions terminate when the caller cancels. With real `WebClient`:

1. Have the dispatcher delay the body.
2. Subscribe to the aggregation.
3. Wait until some GETs are received.
4. Cancel the subscription.
5. Assert no new retry requests are sent.
6. Verify pool connections/buffers do not leak.
7. Verify cancellation metrics are recorded.
8. Never conclude the server undid any side effects.

### 25.4. Slow Consumer

Create a subscriber requesting one item at a time or processing items slowly. Verify:

- In-flight order count stays bounded.
- No unbounded queue grows from input.
- Some results may buffer due to `flatMap` prefetch and completion ordering.
- `flatMapSequential` holds additional results if early items are slow.
- Connection pool pending count does not grow unboundedly.
- Cancellation releases streams.

Never call `Thread.sleep` on a Reactor Netty event loop; if a test needs to simulate a slow consumer, use a separate scheduler/virtual time or controlled demand.

## 26. Adding Per-Downstream Limits, Global Rate Budgets, and Retry Controls

The main exercise bounds per-batch orders. The advanced section requires protecting upstreams when multiple batches run concurrently.

### 26.1. Shared Semaphore Bulkhead

Define a singleton `Bulkhead paymentsBulkhead` with `maxConcurrentCalls=8` and inject it into the aggregator. Apply `BulkheadOperator` per HTTP attempt or per logical operation per policy. Test 5 concurrent batches × 6 orders using a fake asynchronous Payments Mono to verify `maxPaymentsInFlight <= 8`. Never create a new `Bulkhead` inside the mapper, as that would not share permits.

If the bulkhead rejects a request, map `BulkheadFullException` to an explicit `OVERLOADED` outcome and evaluate fallback/queueing per business policy. Never immediately retry in a tight loop when the bulkhead is full.

### 26.2. Quota-Based Rate Limiter

If a partner allows only **40 requests/s** per credential, including retries:

- Scope the token bucket across all callers/replicas sharing that credential, or partition quota explicitly.
- Never apply the rate limiter only to initial attempts while skipping retries.
- A shared bulkhead of 8 permits can still exceed 40 RPS if responses are fast.
- With 4 replicas, a local cap of 40 per replica can reach 160 RPS and breach the credential quota.
- On HTTP 429, honor `Retry-After` and the total operation deadline without creating a thundering herd.

### 26.3. Caching or Deduplicating GETs

If 50 orders share customer C-1, naive fan-out calls Customers 50 times. Per-batch memoization/caching can be added (if freshness and tenant isolation contracts allow) to cut redundant calls, provided you control:

- Cache key includes tenant/auth scope when applicable.
- TTL/eviction and memory bounds.
- Whether error/empty outcomes may be cached.
- Whether concurrent same-key subscriptions share one in-flight fetch.
- Never retain cached Monos indefinitely.
- Explicit cache hit/miss metrics so request counts are never misread.

Sharing/caching publishers carry specific lifecycle and cancellation semantics; test thoroughly before optimizing.

## 27. Performance Testing and Choosing Concurrency

Use a synthetic local server with controlled latency distributions; never fire 100,000 requests at a production partner. Sweep `maxConcurrentOrders` across 1, 2, 4, 6, 8, 16, and 32 while holding input size, response shape, QPS, and retry policy constant where possible.

Results table:

| Concurrency | Batch completion | p95 per order | Max downstream in-flight | 429/503 | Pool pending | CPU/heap |
| ---: | --- | --- | ---: | --- | --- | --- |
| 1 | Measure | Measure | Measure | Measure | Measure | Measure |
| 2 | Measure | Measure | Measure | Measure | Measure | Measure |
| 4 | Measure | Measure | Measure | Measure | Measure | Measure |
| 6 | Measure | Measure | Measure | Measure | Measure | Measure |
| 8 | Measure | Measure | Measure | Measure | Measure | Measure |
| 16 | Measure | Measure | Measure | Measure | Measure | Measure |
| 32 | Measure | Measure | Measure | Measure | Measure | Measure |

Never fill in fabricated numbers and call them a benchmark. Choose concurrency based on SLOs, quotas, p95/p99, CPU/GC, downstream saturation, and total operation time. As concurrency increases, throughput may rise initially and then fall due to queueing, GC, TCP/TLS, and upstream throttling.

### 27.1. Comparing Sequential vs. Concurrent

For one order, after obtaining Order, the three C/I/P calls have latencies Lc, Li, Lp:

- Sequential: approximately `Lc + Li + Lp`.
- `Mono.zip`: approximately `max(Lc,Li,Lp)` when independent, resources are sufficient, and there is no pool/CPU queueing.

This is an ideal estimate only. In reality, serialization, scheduling, upstream contention, retries, and pool acquisition alter timings.

### 27.2. Never Compare Throughput While Ignoring Tail Latency

A `concurrency=32` setting might process more requests/s while doubling Payments p99 and increasing 429s. In that case, `concurrency=8` can deliver better **useful throughput** and reliability. Measure final success outcomes, not just accepted HTTP requests.

## 28. Pre-Submission Checklist

- [ ] Four `WebClient` beans exist for Orders/Customers/Inventory/Payments.
- [ ] URI templates and JSON DTOs match the contract.
- [ ] Customer/Inventory/Payment are called only after fetching Order.
- [ ] Three downstream reads run concurrently via `Mono.zip`.
- [ ] Multiple orders are processed via `flatMap(mapper, concurrency)`.
- [ ] `maxConcurrentOrders` is configurable 1–32, defaulting to 6.
- [ ] Input is capped at 100 IDs, validated, and unintended duplicates rejected.
- [ ] Every outcome includes `orderId`; no records are silently dropped.
- [ ] 404/429/503/empty/malformed responses are explicitly classified.
- [ ] 503 has at most one retry; 429 is not retried in the lab.
- [ ] Both per-attempt timeout and per-order deadline exist.
- [ ] Per-attempt timeout is distinct from whole-order deadline.
- [ ] No `block()` or `subscribe()` inside request mapping.
- [ ] JUnit test proves max active inner ≤ N using virtual time.
- [ ] Cancellation test proves active publishers are cleaned up.
- [ ] MockWebServer test verifies 2 IDs → 8 requests across the four services.
- [ ] Test proves Payment 503×2 → one error item, no 3rd attempt.
- [ ] Test proves Order 404 → Customer/Inventory/Payment not called.
- [ ] Test proves Inventory 429 → no blind retry.
- [ ] Test proves Customer empty body → explicit `EMPTY_BODY`.
- [ ] Test proves invalid/duplicate IDs → zero HTTP requests.
- [ ] Plan exists for shared bulkhead/rate limit across multiple callers.
- [ ] Body memory limits and connection pool monitoring are in place.
- [ ] Metrics separate logical orders, physical attempts, and retries.
- [ ] No raw IDs/secrets/PII logged in high-cardinality metrics.
- [ ] If using NDJSON, consumers know output can arrive out-of-order.
- [ ] If using `collectList`, input/bytes/deadline are bounded.
- [ ] Cancellation is not treated as server-side rollback.

## 29. Tiered Extension Exercises

### Tier 1 — Happy Path

1. Set up four MockWebServer endpoints with the JSON payloads in section 2.
2. Run the service with 2 IDs and assert all DTOs.
3. Verify each order calls all 4 APIs when no retries occur.
4. Vary `maxConcurrentOrders` between 1 and 6.
5. Make one Customer slower and observe output order changing.

### Tier 2 — Throttling and Error Handling

6. Add a `flatMapSequential` option and test ordering.
7. Add 503→200 retry for Payments and count attempts.
8. Add 429 `Retry-After` and return policy-compliant failure.
9. Add max-ID and invalid-ID validation.
10. Add per-attempt and whole-order timeouts.
11. Simulate an upstream empty body.
12. Convert a failing batch into partial results with explicit error sources.

### Tier 3 — Production Hardening

13. Add a shared Payments `Bulkhead` with `maxConcurrentCalls=8`.
14. Test multiple concurrent batches keeping Payments in-flight ≤ 8.
15. Add credential-scoped rate limiting without bypassing retries.
16. Isolate connection pools per downstream if needed.
17. Add metrics, traces, and redacted correlation IDs.
18. Test cancellation when the client disconnects mid-fan-out.
19. Add payload/codec memory bounds and a slow-consumer test.
20. Add a total batch deadline; never turn truncation into success.
21. Test HTTP/2 and proxy/TLS in a controlled environment.
22. Simulate 100 orders under a 503 storm; measure attempts, 429s, and p99.

### Tier 4 — System Optimization

23. Add per-batch customer memoization with TTL and tenant-safe keys.
24. Add upstream NDJSON support and a streaming parser.
25. Offload 10,000+ IDs to a checkpointed async job.
26. Compare latency/throughput at concurrency 1/2/4/8/16/32.
27. Write a report justifying a specific concurrency choice.
28. Build a dashboard distinguishing final business outcomes from HTTP 200.

## 30. 100-Point Grading Rubric

| Criterion | Max points | Evidence |
| --- | ---: | --- |
| Fan-out/fan-in dependency and DTO correctness | 20 | Orders before C/I/P, accurate `Mono.zip` mapping |
| Bounded concurrency and non-blocking | 20 | `flatMap` cap + virtual-time peak test |
| Error/partial-result correctness | 20 | Tests for 404/429/503/empty/invalid |
| Timeout/retry/cancellation | 15 | Attempt limits, deadlines, no retry storms |
| HTTP integration tests | 15 | MockWebServer paths/headers/counts/bodies |
| Production reasoning & metrics | 10 | Shared limits, quotas, pools, observability |
| **Total** | **100** | Zero points awarded if severe data corruption exists |

A solution that "works" using unbounded `Flux.merge` and `block()` on the event loop fails the concurrency criterion. A solution returning HTTP 200 while silently dropping IDs fails correctness. A solution passing mock tests without understanding global concurrency/rate limits fails operational readiness.

## 31. Self-Check Questions

**1. Does `Mono.zip` call Customer/Inventory/Payment sequentially?**  
No. It subscribes to the sources and combines them once all emit values; actual concurrency also depends on downstream resources and schedulers.

**2. What does `flatMap(..., 6)` limit?**  
At most six active inner publishers on a single subscription of that operator—not across the whole JVM or QPS.

**3. If 10 callers simultaneously run batches with `concurrency=6`, is the shared cap 6?**  
No. Up to 60 logical orders can be active; use a shared bulkhead/rate limiter for a global cap.

**4. Why can `flatMap` output appear out of order?**  
Inner publishers complete at different times; `flatMap` emits signals as they arrive.

**5. Which operator preserves input order while still starting multiple calls concurrently?**  
`flatMapSequential`, at the cost of buffering when earlier items are slow.

**6. If one Mono in `zip` completes empty, do you get a complete aggregate?**  
No. Convert empty bodies into explicit errors if that DTO is required.

**7. How many GET requests do 50 IDs generate at most without retries?**  
200: one Orders call plus three downstream reads per ID.

**8. If each GET allows one 503 retry, what is the max application attempt count?**  
400; actual wire counts may differ due to cancellations or transparent retries.

**9. Is HTTP 429 automatically retried by `Retry.backoff`?**  
No unless policy specifies it; backoff also does not automatically honor `Retry-After`.

**10. Why avoid retrying every `WebClientRequestException`?**  
Some causes are TLS trust/hostname, proxy auth, or configuration errors that retries cannot fix.

**11. What is the purpose of per-order `SourceError`?**  
Preserves the exact `orderId` and classifies the failed dependency so callers do not lose items silently.

**12. Is `Flux.timeout(10s)` always a total batch deadline?**  
No; on `Flux`, that overload is an idle/inter-signal timeout. For a total deadline, design explicitly or use bounded `collectList().timeout(...)`.

**13. Does cancelling a subscription roll back remote side effects?**  
No guarantee. For POST, outcomes may already be committed; this lab uses GET only.

**14. Why not use connection pool `maxConnections` as a QPS limiter?**  
Pools limit connections/streams; fast requests can complete quickly and start continuously.

**15. What test proves concurrency bounds accurately?**  
Controlled publishers with active/peak counters and `StepVerifier` virtual time; counting final results is insufficient.

**16. What does MockWebServer prove?**  
Actual requests sent to a loopback HTTP server: method/path/header/body/count. It does not prove TLS/proxy/global concurrency unless explicitly configured and measured.

**17. When 1 of 3 downstreams fails, are the other 2 guaranteed not to have been called?**  
No. `zip` may have already subscribed and dispatched requests before cancelling on the error.

**18. When should you choose an async job over HTTP streaming?**  
When ID counts, fan-out, processing duration, or gateway timeouts make a single long-lived HTTP response unsafe; use checkpoints, queues, and bounded workers.

## Conclusion

**Aggregating multiple services with WebClient** works reliably when dependencies are clearly separated: **Orders lookup first**, then **Customer/Inventory/Payment running concurrently via `Mono.zip`**, and multiple orders processed through `flatMap` with bounded concurrency. However, a per-batch limit is **not** an application-wide limit; production still requires shared bulkheads, rate limits, pool tuning, timeout/retry budgets, cancellation, and observability.

A passing lab does more than return JSON: it must prove **accurate per-order data, exact HTTP attempt counts, zero silently dropped IDs on source failures, bounded batch concurrency, and no blind retries when downstreams are overloaded**.
