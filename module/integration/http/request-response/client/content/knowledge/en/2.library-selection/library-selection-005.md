# Choosing a Client for Spring MVC, WebFlux, or Standalone Java Applications

## 1. Why Does Application Architecture Determine HTTP Client Selection?

In a service-integration application, the **HTTP client** is the component responsible for actively constructing requests, sending them to external APIs, receiving responses, and returning data or errors to business logic. Several libraries can accomplish this, yet they differ in execution model, data handling, framework dependencies, and resource management.

This lesson belongs to the **Library Selection** chapter of the `INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT` module, aimed at designing reliable HTTP clients: from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and network-fault testing. In that context, the first question is not "which library is fastest?" but rather **"what model is the application running on, and how should HTTP calls fit into that model?"**

Three common cases:

1. **Spring MVC:** the application handles requests in a servlet model where business methods are mostly synchronous → typically choose **Spring `RestClient`** for synchronous HTTP calls.
2. **Spring WebFlux:** the application builds a reactive processing flow and wants to preserve non-blocking I/O along the call path → typically choose **Spring `WebClient`** and return `Mono`/`Flux`.
3. **Standalone Java:** a Java application without Spring or aiming to minimize dependencies → typically start with **JDK `java.net.http.HttpClient`** (which offers both synchronous and asynchronous APIs).

These choices are **sensible defaults**, not rigid boundaries: Spring MVC can also use `WebClient`, and standalone Java applications can adopt other HTTP libraries when specific requirements arise.

**Learning outcomes:** after this lesson, you will be able to distinguish blocking, asynchronous, and reactive; explain why `RestClient`, `WebClient`, or JDK `HttpClient` fits each architecture; read basic Java examples; spot mistakes that block a reactive app or exhaust threads in a servlet app; and establish selection criteria that account for reliability.

## 2. Distinguish Execution Models Before Choosing a Library

### 2.1. Synchronous, Asynchronous, and Non-Blocking Are Not Synonymous

Suppose a service must call an Inventory API, and the partner API takes 500 ms to respond.

**Synchronous call:** calling code waits for the result before continuing. With JDK `HttpClient.send()` or `RestClient.retrieve().body(...)`, the calling thread is typically blocked while waiting for I/O.

**Asynchronous call:** calling code receives an object representing a future result, such as `CompletableFuture` or `Mono`, and registers how to process it once ready. This **does not automatically prove** the underlying I/O is non-blocking; you must inspect the client's execution mechanics.

**Non-blocking I/O:** a thread does not sit waiting for each operation's socket to complete; the runtime can serve other tasks while data travels over the network. `WebClient` with a suitable reactive connector is the common choice in Spring WebFlux.

**Reactive:** the program describes a stream of data/events and its transformations, supporting cancellation, error handling, asynchronous composition, and demand control (*backpressure*) via Reactive Streams. In Spring, `Mono<T>` represents at most one element and `Flux<T>` represents 0 to many elements.

| Characteristic | Blocking Call | Asynchronous API | Reactive Stream |
| --- | --- | --- | --- |
| Typical return type | `T` or exception | `CompletableFuture<T>` | `Mono<T>` / `Flux<T>` |
| How caller continues | After the request completes | Via callback / completion stage | Via operator / subscription |
| Calling thread | Usually must wait on I/O | Can return to other work | Must not block event-loop threads |
| Illustrative tools | `RestClient`, JDK `send()` | JDK `sendAsync()` | Spring `WebClient` |
| Conditions to realize benefits | Sufficient threads and timeout governance | Knowing how to compose, handle errors, and cancel tasks | Entire chain avoids blocking and manages resources properly |

**Note:** A reactive API does not automatically make the whole system non-blocking. For example, calling blocking JDBC inside `map(...)` of a `WebClient` pipeline still holds a thread waiting on the database. Conversely, under moderate load, simple blocking code with proper timeouts can easily meet requirements.

### 2.2. Impact of Spring MVC and WebFlux Models

- **Spring MVC** usually runs on a servlet container; a synchronous request is handled by one thread until the controller returns a result. It supports asynchronous mechanisms such as `Callable`, `DeferredResult`, or `CompletableFuture`, yet a typical synchronous controller still waits on blocking HTTP calls.
- **Spring WebFlux** typically uses an event-loop model with a network runtime supporting non-blocking I/O. Blocking for long periods on an event-loop thread slows down other requests. Reactive controllers or handlers normally return `Mono`/`Flux` so the framework coordinates when data is emitted.
- **Standalone Java applications** are not bound by Spring: CLI tools, workers, desktop apps, or background services can choose synchronous or asynchronous execution depending on task volume and how results are combined.

These models show that **choosing a client is choosing how to integrate with the system's execution flow**, not merely swapping import statements.

## 3. Quick Decision Tree

```mermaid
flowchart TD
    A["Application needs to call HTTP APIs"] --> B{"Is the application using Spring?"}
    B -->|No| J["JDK HttpClient"]
    B -->|Yes| C{"Is the current processing flow reactive / WebFlux?"}
    C -->|Yes| W["WebClient + Mono / Flux"]
    C -->|No, primarily Spring MVC| D{"Intentionally coordinating async I/O?"}
    D -->|No| R["RestClient"]
    D -->|Yes| H["Consider WebClient + MVC async APIs"]
    J --> P["Configure timeouts, errors, retries, connections, observability"]
    W --> P
    R --> P
    H --> P
```

Absent special requirements, choose **`RestClient` for synchronous Spring code, `WebClient` for reactive Spring pipelines, and JDK `HttpClient` for standalone Java**. Then check conditions that may alter the decision: framework versions, streaming needs, concurrent call count, existing monitoring setup, team skills, and whether external systems can handle that connection load.

## 4. Spring MVC: Prefer `RestClient` for Synchronous Business Calls

### 4.1. Why Does It Fit?

In a traditional Spring MVC application, a controller typically calls a service, the service calls an external API, and returns a DTO to the controller. `RestClient` provides a fluent API for synchronous requests: defining URIs, headers, and bodies, receiving responses, and converting JSON into Java objects via Spring's converters.

`RestClient` was introduced in **Spring Framework 6.1**. In Spring Boot with auto-configuration for `RestClient.Builder` (such as the Boot 3.2+ line), you can inject the builder and declare clients at the adapter layer. If the application is on an older Spring version, evaluate upgrading or using existing synchronous tools rather than assuming `RestClient` is always present.

Example adapter calling an Inventory service in a compatible Spring Boot application:

```java
import org.springframework.http.MediaType;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class InventoryClient {
    private final RestClient restClient;

    public InventoryClient(RestClient.Builder builder) {
        this.restClient = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    public Stock findStock(String sku) {
        return restClient.get()
                .uri("/v1/stocks/{sku}", sku)
                .accept(MediaType.APPLICATION_JSON)
                .retrieve()
                .body(Stock.class);
    }

    public record Stock(String sku, int available) {}
}
```

In this example, `findStock` returns `Stock` after the HTTP request finishes. `RestClient` using `retrieve()` normally turns 4xx/5xx responses into exceptions by default; the application should map them explicitly to business errors at the integration boundary. The snippet focuses on **library selection**; actual authentication, timeout, and error-handling configuration still must be added.

**When to choose:** Spring MVC applications using synchronous controllers and services; controlled outbound request volume; teams wanting readable, easy-to-debug code that integrates smoothly with Spring message converters, interceptors, logging, and observability.

**Points to watch:** if 200 requests arrive simultaneously and each waits a long time on a partner API, many servlet threads can be occupied waiting. Expanding threads indefinitely does not fix connection limits or target API speed. Timeouts, concurrency limits, and real measurements are required.

### 4.2. Must Spring MVC Use `RestClient`?

No. Spring MVC can use `WebClient`, especially when needing to run **multiple HTTP calls in parallel** and aggregate results asynchronously. In that case, controller outputs should also use async mechanisms supported by Spring MVC, rather than writing `webClient.get()...block()` on every request just for reactive syntax.

`RestTemplate` still exists in many Spring projects. If an existing system runs stably with it, there is no need to replace everything solely because a new feature is being added; you can adopt `RestClient` for new synchronous code after evaluating compatibility, configuration policies, and migration cost.

Another option is using **virtual threads** on supported Java/Spring versions to reduce thread cost for many blocking operations. That does not make the target API faster, does not replace timeouts or connection limits, and does not turn `RestClient` into a reactive client.

## 5. Spring WebFlux: Prefer `WebClient` and Keep the Pipeline Reactive

### 5.1. Why Does `WebClient` Fit WebFlux?

Spring `WebClient` is a reactive HTTP client providing a request/response API built around `Mono`/`Flux`. With a non-blocking connector such as Reactor Netty, an application can await many I/O requests without dedicating a blocked thread to each connection.

Example WebFlux controller calling Inventory and returning data to the caller:

```java
import java.time.Duration;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@RestController
@RequestMapping("/stocks")
public class StockController {
    private final WebClient inventoryApi;

    public StockController(WebClient.Builder builder) {
        this.inventoryApi = builder
                .baseUrl("https://inventory.example.com")
                .build();
    }

    @GetMapping("/{sku}")
    public Mono<Stock> find(@PathVariable String sku) {
        return inventoryApi.get()
                .uri("/v1/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(Stock.class)
                .timeout(Duration.ofSeconds(3));
    }

    public record Stock(String sku, int available) {}
}
```

The controller **returns `Mono<Stock>`**, allowing WebFlux to subscribe and coordinate the call within the HTTP processing lifecycle. The `timeout` operator here limits the reactive wait time of this operation; connect timeouts, HTTP connector response timeouts, and overall chain budgets must be configured separately.

When an API returns an event stream or large dataset, `WebClient` can receive and process a `Flux<T>` instead of buffering everything in memory. For continuous streaming, you must still control consumption speed, buffer sizes, and subscription cancellation if the caller disconnects.

### 5.2. Avoid Turning Reactive Pipelines into Blocking Ones

Common mistakes:

- **Calling `block()` on the event loop:** the thread is held waiting; in some non-blocking Reactor contexts, this behavior is rejected with an exception.
- **Calling `subscribe()` manually inside a controller and returning immediately:** the task detaches from the response lifecycle; errors and cancellation fail to propagate cleanly to the caller. Normally, **return `Mono`/`Flux`** so the framework subscribes.
- **Using blocking libraries inside `map(...)`:** such as blocking JDBC, synchronous filesystem calls, or synchronous HTTP clients directly on the event loop. When blocking code must be integrated, isolate it on an appropriate scheduler like `Schedulers.boundedElastic()` and bound resources; that is a compatibility workaround, not a substitute for an aligned I/O architecture.
- **Assuming `WebClient` retries automatically:** by default there is no safe business retry policy for every request. When using `retryWhen(...)`, specify exact retry conditions, attempt limits, and idempotency.

**When to choose:** Spring WebFlux applications genuinely maintaining a reactive pipeline; needing to coordinate many non-blocking I/O calls or streaming; teams equipped with observability, connection management, and Reactor proficiency.

**When to think twice:** if most processing still depends on blocking libraries, using `WebClient` will not deliver expected throughput gains. Inspect the entire processing path before changing architectures merely for a reactive API.

## 6. Standalone Java: Start with JDK `HttpClient`

### 6.1. Why Is JDK `HttpClient` a Good Default?

Since **Java 11**, the `java.net.http` package provides `HttpClient`, `HttpRequest`, `HttpResponse`, and related types with no Spring dependency. The client supports HTTP/1.1 or HTTP/2 depending on connectivity and configuration, plus both synchronous `send()` and asynchronous `sendAsync()` returning `CompletableFuture`.

This suits command-line tools, batch jobs, background services, and Java applications aiming to keep dependencies lean. However, JDK `HttpClient` covers the HTTP core: converting JSON to DTOs, schema validation, business error mapping, retries, and telemetry generally fall to application code or helper libraries.

Java 11+ example sending an **asynchronous** request and handling status explicitly:

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class InventoryGateway {
    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofSeconds(2))
            .build();

    public CompletableFuture<String> fetchExampleStock() {
        HttpRequest request = HttpRequest.newBuilder()
                .uri(URI.create(
                        "https://inventory.example.com/v1/stocks/SKU-42"))
                .timeout(Duration.ofSeconds(5))
                .header("Accept", "application/json")
                .GET()
                .build();

        return client.sendAsync(
                        request, HttpResponse.BodyHandlers.ofString())
                .thenApply(response -> {
                    if (response.statusCode() == 200) {
                        return response.body(); // Raw JSON, not yet schema-validated
                    }
                    throw new IllegalStateException(
                            "Inventory API returned HTTP " + response.statusCode());
                });
    }
}
```

Key difference from Spring `RestClient`: **JDK `HttpClient` returns responses even for 4xx/5xx statuses**, leaving the decision to application code. With `sendAsync()`, I/O failures generally complete the `CompletableFuture` exceptionally; handle them with `handle(...)`, `exceptionally(...)`, or equivalent. This sample illustrates API selection; production code needs stricter security policies, resource limits, and granular error classification.

A JDK client should be **created once and reused** whenever possible rather than rebuilt per request. With `send()`, the calling thread blocks until a response or exception arrives; with `sendAsync()`, not blocking the calling thread **does not mean** the application has Reactive Streams semantics or backpressure.

### 6.2. When Should Another Library Be Considered?

If a standalone Java app already uses a specialized networking framework, has unusual HTTP requirements, or needs deep integration with a telemetry system, third-party clients can be evaluated. However, compare based on concrete requirements (streaming, proxy, TLS, authentication, connection management, maintenance, licensing) rather than pulling in extra dependencies just to send GET/POST requests.

## 7. Comparison Table for Architectural Decisions

| Criterion | Spring `RestClient` | Spring `WebClient` | JDK `HttpClient` |
| --- | --- | --- | --- |
| Natural environment | Spring, especially synchronous Spring MVC | Spring WebFlux/reactive; also usable in MVC | Java 11+, no Spring required |
| Primary programming style | Fluent, blocking | Fluent, reactive | Blocking `send()` or async `sendAsync()` |
| Typical return values | DTO / `ResponseEntity` / exception | `Mono<T>` / `Flux<T>` | `HttpResponse<T>` / `CompletableFuture<HttpResponse<T>>` |
| JSON ↔ Java | Spring message converters | Spring codecs | Integrate your own JSON library |
| Common default status handling | `retrieve()` raises errors for 4xx/5xx | `retrieve()` emits error signals for 4xx/5xx | Returns status for explicit inspection |
| Spring config integration | Strong | Strong | Must wire into config manually if used in Spring |
| High-concurrency I/O | Typically holds waiting threads; depends on runtime/virtual threads | Suits non-blocking async coordination with an appropriate connector | Provides `CompletableFuture`, coordinated manually by the author |
| Streaming | Stream-reading capability depending on API/converters | Strong at `Flux` stream processing | Has `BodyHandler`/`BodySubscriber` suited for streaming |
| Retries, timeouts, pooling | Requires configuring request factory and policies | Requires configuring connector and reactive policies | Requires configuring client/request and policies |
| Code organization complexity | Low in synchronous codebases | Reasonable if codebase is already reactive; high if team is unfamiliar | Low for basic HTTP; rises when building a full integration layer |

Do not compare throughput using fixed numbers: outcomes depend on the target server, latency, TLS, connection counts, body size, application server, thread limits, and especially how code is written. **Run real load measurements** before changing libraries for performance reasons.

## 8. Four Scenarios and Decision Making

### Scenario A: Synchronous REST API in Spring MVC

A `GET /orders/{id}` endpoint receives browser requests, calls a Customer API once, and returns JSON. Payloads are moderate, timeouts apply, and streaming is not needed.

**Choosing `RestClient`** is the straightforward path: a dedicated `CustomerApiClient` class returning DTOs, mapping 404 and connection errors to domain exceptions. If load grows, inspect waiting servlet threads and system limits before switching architectures.

### Scenario B: Aggregating Three APIs from a Spring WebFlux Controller

A Dashboard API needs Inventory, Pricing, and Promotions. Three independent calls can start nearly simultaneously.

**Choose `WebClient`** and combine the `Mono`s with `Mono.zip(...)`, attaching timeouts and per-API fallback rules. Return the pipeline to WebFlux. Define how remaining calls are cancelled if one API fails; do not mask data loss by returning empty results for every error.

### Scenario C: Standalone Java Batch Syncing a Catalog

A scheduled job calls a partner API page by page, converts JSON into records, and writes to a data store.

**Choose JDK `HttpClient`** if Spring is unnecessary. You can start with `send()` for a sequential loop; only move to `sendAsync()` with concurrency limits when multiple pages must load concurrently. Even asynchronously, throttle call rates to avoid 429s and partner connection limits.

### Scenario D: Spring MVC Needing Dozens of Independent APIs per Request

Sequential `RestClient` calls could make total latency approximate the sum of all wait times. You can **consider `WebClient` with an async Spring MVC controller**, or another suitable concurrency model, to run independent calls concurrently. Still, never fire tens of thousands of unbounded requests: fan-out limits, connection caps, end-to-end timeouts, circuit breakers, and downstream pressure remain architectural responsibilities.

## 9. Reliability Requirements Do Not Vanish When Swapping Libraries

API selection only addresses sending, receiving, and coordinating requests. To build a reliable HTTP client, **all three paths** still require the following decisions.

### 9.1. URIs, Headers, Data, and API Contracts

Use URI builders or template parameters instead of raw string concatenation with untrusted input; set `Accept` and `Content-Type` accurately; separate integration DTOs from domain DTOs when needed. Validate bodies even on success statuses: a `200` carrying JSON missing a required field is still a contract error.

### 9.2. Authentication and Data Protection

Use HTTPS with TLS verification; send tokens only to the intended target API; keep `Authorization`, API keys, and sensitive data out of logs. If hosts/paths are externally influenced, restrict allowed targets to prevent SSRF. At the client layer, token attachment can live in a `RestClient` interceptor, a `WebClient` filter, or a JDK request builder wrapper.

### 9.3. Timeouts Aligned to a Time Budget

Separate concepts: **connect timeout**, **response receipt time**, **stream read timeout** if applicable, and **overall business deadline**. Never assume a single `timeout(...)` call covers every phase across every connector. For example, a 2-second business deadline cannot permit three retries waiting 5 seconds each before failing.

### 9.4. Retries, Idempotency, and Unknown Outcomes

Do not retry every error. `429`, `502`, `503`, or certain connection errors may be transient, but check the contract, the possibility that the server already processed the request, and retry limits. Use exponential backoff with jitter and honor `Retry-After` when present. `GET` is normally a safer retry candidate than a payment-creating `POST`, though real API semantics still apply.

**A timeout on a write request does not prove the server did not write.** If `POST /payments` times out, the client should rely on a server-supported idempotency key or a transaction status lookup API before resending—regardless of HTTP library.

### 9.5. Connections, Resources, and Load Limits

Reuse clients and configure pools/connectors for real traffic. Bound concurrent requests; read, consume, or release bodies per library API to avoid holding connections uselessly. For streaming, design cancellation, backpressure, and memory bounds. Never raise concurrency merely because a client lets you launch many calls.

### 9.6. Observability and Network Fault Testing

Emit request, latency, status, timeout, and retry-count metrics; propagate trace/correlation IDs where appropriate; normalize routes in metrics to avoid label cardinality explosions; avoid logging tokens. Test using a mock HTTP server capable of generating `404`, `429`, `503`, returning invalid JSON schemas, delaying responses, dropping connections, or holding streams open. With `WebClient`, verify pipeline completion, error, and cancellation behavior in addition to payloads.

## 10. Mistakes When Selecting and Using Clients

| Inaccurate Claim | What to Check Instead |
| --- | --- |
| "Every Spring app should use WebClient." | Is most business logic blocking or reactive? Synchronous APIs with `RestClient` are usually simpler in MVC. |
| "WebClient + `block()` makes Spring MVC non-blocking." | `block()` still waits for the result; async controllers and matching execution flows are needed for asynchronous benefits. |
| "Using RestClient in WebFlux causes no trouble." | A blocking call on an event loop can slow down other requests. |
| "`sendAsync()` means Reactor-style backpressure." | `CompletableFuture` does not provide a Reactive Streams processing mechanism. |
| "Libraries automatically retry all network errors." | Inspect specific policies; retrying unsafe operations can create duplicate records or payments. |
| "HTTP 2xx means valid data." | Validate response structure and semantics. |
| "Having a timeout is enough for safety." | Consider whether the server already executed the operation, end-to-end deadlines, and uncertain outcomes. |
| "Swapping clients automatically increases throughput." | Throughput depends on thread architecture, connections, target servers, and actual workload patterns. |

## 11. Pre-Implementation Decision Checklist

Before committing to a library, answer in order:

1. **Current architecture:** is the app running Spring MVC, Spring WebFlux, or standalone Java? Do Java/Spring versions support the target client?
2. **Processing path:** are HTTP results consumed synchronously or kept async/reactive? Are there unavoidable blocking steps?
3. **Request profile:** how many APIs are called concurrently, how large are responses, is there streaming, and are cancellation or shared deadlines required?
4. **Error contract:** how does the server represent "not found," "rate limited," "unauthorized," and "temporarily unavailable"? Which operations are safe to retry?
5. **Operations:** who configures timeouts, pools, tokens, certificates, redirects, metrics, tracing, and test servers? Can the client be created and reused at the proper scope?
6. **Maintenance cost:** is the team familiar with `Mono`/`Flux`? Does adding a framework or moving to reactive solve a measurable requirement?

If the app already uses synchronous Spring MVC, the answers usually point to `RestClient`. If using WebFlux end-to-end and needing non-blocking I/O, `WebClient` usually fits. For standalone Java apps, JDK `HttpClient` is a clean starting point. Any exceptions should have **documented reasons and verification via testing/load measurement**, because "popular" or "modern" does not replace real requirements.

## 12. Summary

**Choose the HTTP client according to the application's execution model and how results are consumed.** Synchronous Spring MVC aligns with `RestClient`; reactive WebFlux aligns with `WebClient`; standalone Java can start with JDK `HttpClient`. Spring MVC can still use `WebClient` when deliberately designing asynchronous calls, and JDK `HttpClient` also supports `CompletableFuture`.

No library handles every integration risk automatically: timeouts, authentication, error classification, safe retries, connection limits, observability, and abnormal network testing must always be designed explicitly. When selection is grounded in runtime behavior, API contracts, and load characteristics, applications become easier to maintain and far more predictable during network failures.
