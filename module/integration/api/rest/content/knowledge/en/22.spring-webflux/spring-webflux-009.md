# Request Cancellation, Timeouts, and Resource Cleanup

A customer opens an order status screen and navigates away while the API is still waiting on a shipping service. The browser closes the connection; the server is calling another HTTP API, reading from the database, and holding a pooled connection. If the application keeps running work nobody will receive, it wastes resources; if it cancels improperly, an operation already sent to another system may still execute even though the client thinks it was "cancelled".

In **Spring WebFlux**, requests are typically modeled as `Mono`/`Flux` chains under Reactive Streams. **Cancellation** is a downstream-to-upstream signal asking to stop consumption—not an instruction to "undo all work that already occurred". **Timeout** is usually a policy causing the pipeline to emit an error and request upstream cancellation; **cleanup** is the responsibility to reclaim resources across all three paths: completion, error, and cancellation. All three must be designed together.

This lesson belongs to the **Spring WebFlux** chapter of the **INTEGRATION_API_REST** module, applying resources/URIs, HTTP methods and statuses, data contracts, caching, idempotency, security, error handling, and REST API testing with Java/Spring. Examples target **Java 17, Spring Boot 3, Reactor Core, Spring WebFlux, and Reactor Netty**. They focus on principles and boundaries; exact configuration must be verified against your application version.

**After this lesson**, you will be able to distinguish `cancel` from `onError`, place timeouts at the right layers, reclaim connections/files/`DataBuffer`s safely, avoid "orphaned" work caused by manual `subscribe()`, design proper HTTP status codes, and test cancellation/timeouts using `StepVerifier` and `WebTestClient`.

## 1. Request Lifecycle Diagram in WebFlux

```mermaid
sequenceDiagram
    participant C as HTTP client
    participant N as Reactor Netty server
    participant W as WebFlux handler
    participant R as Reactor pipeline
    participant U as WebClient / R2DBC
    C->>N: GET /api/v1/orders/123/summary
    N->>W: Dispatch route + security
    W->>R: Return Mono<OrderSummary>
    R->>U: Subscribe, start async I/O
    alt Completes before deadline
        U-->>R: onNext(result), onComplete
        R-->>N: JSON + HTTP 200
        N-->>C: Response
    else Upstream exceeds deadline
        R->>U: cancel upstream subscription
        R-->>W: onError TimeoutException
        W-->>N: 504 / standardized error if response uncommitted
        N-->>C: Error response
    else Client closes connection
        C--xN: Connection closed
        N->>R: May cancel active subscription
        R->>U: Best-effort cancellation
        Note over R,U: Cannot send a response to a departed client
    end
```

This diagram illustrates the **typical model**, not a guarantee that every driver or code path automatically halts work. Whether an HTTP client disconnect propagates as `cancel` into the pipeline depends on timing, response read/write stages, server adapters, and whether the application detached the subscription from the request. Observe and test on your real stack.

**Principle:** A live request owns the subscription serving its response. Returning a publisher to WebFlux lets the framework manage subscription and backpressure. If a controller calls `subscribe()` manually on another pipeline, it detaches that work from the request lifecycle; client cancellation **will not automatically cancel that separate subscription**.

## 2. Three End Signals: Complete, Error, and Cancel

Reactive Streams defines `onNext`, `onError`, `onComplete`, and `Subscription.cancel()`. `cancel` is not a terminal `onError` delivered to the subscriber; it is a request sent from downstream to upstream.

| Event | Example Cause | What Does the Pipeline See? | What Must Be Done? |
|---|---|---|---|
| **Complete** | `WebClient` returns valid JSON, stream finishes | `onComplete` after final value | Release leases/buffers, record success metrics |
| **Error** | JSON decode error, DB failure, `timeout` operator error | `onError(Throwable)` | Clean up, map error per contract, avoid leaking stack traces |
| **Cancel** | Client disconnects, subscriber loses interest, `take(n)`, timeout cancels upstream | Upstream receives `cancel()`, not necessarily `onError` | Stop stoppable work and clean up resources |

`Mono` emits at most one value; `Flux` emits 0..N values. **Backpressure** via `request(n)` regulates item counts, while **cancel** ends demand for more items; neither automatically means "every resource has been released".

### 2.1. Placement of `doOnCancel` and `doFinally`

`doOnCancel` runs when the subscription at that operator's position is cancelled; `doFinally` runs when the sequence terminates with `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. They suit **lightweight synchronous metrics/cleanup**, not distributed transactions or compensation frameworks.

```java
import java.time.Duration;
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Mono;
import reactor.core.publisher.SignalType;

AtomicInteger cancelled = new AtomicInteger();
Mono<String> upstream = Mono.delay(Duration.ofSeconds(4))
    .map(n -> "shipment")
    .doFinally(signal -> {
        if (signal == SignalType.CANCEL) {
            cancelled.incrementAndGet();
        }
    });

Mono<String> response = upstream.timeout(Duration.ofSeconds(2));
```

In this example, **timeout** causes `upstream` to be cancelled so the inner hook sees `CANCEL`, whereas the outer pipeline terminates with **`ON_ERROR`** via `TimeoutException`. Therefore, do not count every `CANCEL` as "browser went away": upstream can be cancelled **by a timeout, `take`, switching to a fallback**, or other operators.

**Warning:** launching `asyncCleanup().subscribe()` inside `doFinally` creates a detached subscription whose cleanup errors are ignored. For resources needing reliable asynchronous cleanup, use `usingWhen` or a lifecycle-managed abstraction (Section 7).

## 3. Layered Timeouts and HTTP Statuses

A single request spans multiple independent deadlines:

| Layer | Example | Goal |
|---|---|---|
| Gateway / Netty server | Response/idle/read timeout | Avoid holding sockets too long; gateway may error before backend |
| `Mono.timeout` / `Flux.timeout` | Timeout inside Reactor pipeline | Emit error and cancel upstream when exceeded |
| `WebClient`/Netty client | Connect, response, and pool-acquire timeouts | Bound outbound connections and HTTP dependencies |
| R2DBC/DB | Pool wait, statement/query timeout | Avoid holding DB connections/queries indefinitely |
| Business deadline | Remaining budget after auth/DB/retries | Keep total time and quotas within configured bounds |

For example, a gateway allows **5 seconds**, the application budgets **4 seconds**, an HTTP dependency gets **2 seconds**, and the database has its own limit. These are illustrative numbers, not an additive guarantee that requests finish within 4 seconds: pooling, DNS, backoff, and retries all consume budget.

**Operator semantics:** `Mono.timeout(Duration)` typically bounds waiting for the signal to arrive, emitting `TimeoutException` and cancelling upstream when exceeded. `Flux.timeout(Duration)` can measure the **interval between items**, meaning a steady stream can outlast the total deadline. For an **end-to-end** deadline, enforce an overall budget separately. `timeout(duration, fallback)` switches to a fallback publisher and cancels upstream; the fallback must not silently trigger duplicate side effects. Reactor timeouts start on **subscribe**, not when constructing the `Mono` object.

| Failure | HTTP Contract |
|---|---|
| Server did not receive full HTTP request from client in time | `408 Request Timeout` when appropriate—**never** for general slow processing |
| API acts as gateway/proxy and upstream missed deadline | `504 Gateway Timeout` if response is uncommitted |
| Service overloaded / temporarily unable to serve | `503 Service Unavailable`, optionally with `Retry-After` |
| Client closed the connection | No response can be sent; `499` is a **non-standard proxy status code** |
| Timeout after bytes already streamed | Status/headers cannot be changed; use an appropriate stream protocol |

Do not label every `TimeoutException` a gateway error: CPU timeouts, pool starvation, and connection drops have distinct meanings. Measure which layer expires first and avoid exposing upstream URLs or stack traces.

## 4. `WebClient`: Bounding Network I/O and the End-to-End Publisher

For a Reactor Netty-backed `WebClient`, set timeouts on both the **connector/network** and the **Reactor pipeline**. Example:

```java
import io.netty.channel.ChannelOption;
import java.time.Duration;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;

@Configuration
class RemoteClientConfiguration {
    @Bean
    WebClient shippingWebClient() {
        HttpClient netty = HttpClient.create()
            .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1000)
            .responseTimeout(Duration.ofSeconds(2));
        return WebClient.builder()
            .baseUrl("https://shipping.example.invalid")
            .clientConnector(new ReactorClientHttpConnector(netty))
            .build();
    }
}
```

`CONNECT_TIMEOUT_MILLIS` bounds the **TCP connect** phase; `responseTimeout` bounds Reactor Netty's read/response wait, not the total request time including pooling, queuing, or backoff. Pool acquisition wait and DNS resolution also need management; exact timeout semantics depend on connector versions. Do not use the config above to claim "every request is guaranteed under 2 seconds".

### 4.1. Service Using a `Mono` with Clear Ownership

```java
import java.time.Duration;
import java.util.UUID;
import java.util.concurrent.TimeoutException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.web.reactive.function.client.WebClient;
import org.springframework.web.server.ResponseStatusException;
import reactor.core.publisher.Mono;

record ShipmentView(String status, String trackingCode) {}

@Service
class ShippingClient {
    private final WebClient webClient;
    ShippingClient(WebClient shippingWebClient) {
        this.webClient = shippingWebClient;
    }

    Mono<ShipmentView> findShipment(UUID shipmentId) {
        return webClient.get()
            .uri("/api/shipments/{id}", shipmentId)
            .retrieve()
            .bodyToMono(ShipmentView.class)
            .timeout(Duration.ofSeconds(3))
            .onErrorMap(TimeoutException.class, ex ->
                new ResponseStatusException(
                    HttpStatus.GATEWAY_TIMEOUT, "Shipping provider timed out"));
    }
}
```

This is a **read-only call**. When `timeout` triggers, Reactor asks `WebClient` to cancel the publisher; the adapter/driver attempts to stop I/O, **but cannot guarantee the provider stops processing an already-received request**. Nor does the snippet silently turn every 4xx/5xx from the provider into 504: `retrieve()` creates errors for non-2xx HTTP responses by default, requiring explicit domain mappings such as "tracking not found", rate limit, or 503.

**Timeout ordering:** a 2-second network `responseTimeout` may fire before the 3-second `timeout(3s)` operator, producing an exception other than `TimeoutException`. For a consistent 504 contract, classify **connector network connect/response timeouts** alongside Reactor timeouts—never map every `WebClientRequestException` to timeout (it may be DNS, TLS, or connection refused). Never blindly retry all failures.

## 5. WebFlux Controller: Return the Publisher, Do Not Manually Subscribe

Suppose an order service uses R2DBC to verify tenant and state before calling a dependency:

```java
import java.util.UUID;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.security.core.annotation.AuthenticationPrincipal;
import org.springframework.security.oauth2.jwt.Jwt;
import org.springframework.web.bind.annotation.*;
import org.springframework.web.server.ResponseStatusException;
import org.springframework.http.HttpStatus;
import reactor.core.publisher.Mono;

record OrderSummary(String orderId, String shippingStatus) {}

@RestController
@RequestMapping("/api/v1/orders")
class OrderSummaryController {
    private final OrderSummaryService orders;
    OrderSummaryController(OrderSummaryService orders) {
        this.orders = orders;
    }

    @GetMapping("/{orderId}/summary")
    Mono<ResponseEntity<OrderSummary>> getSummary(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {
        return orders.findVisibleSummary(jwt.getSubject(), orderId)
            .switchIfEmpty(Mono.error(new ResponseStatusException(
                HttpStatus.NOT_FOUND)))
            .map(body -> ResponseEntity.ok()
                .cacheControl(CacheControl.noStore())
                .body(body));
    }
}
```

`OrderSummaryService.findVisibleSummary` is an abstraction to implement: verify actor/tenant **before** reading or fetching sensitive data; never trust a query-supplied `tenantId`. This `GET` endpoint has no business side effects; the `Mono` is **returned** for WebFlux to subscribe. `404` may be used to hide cross-tenant existence; `401/403` are handled by Spring Security and authorization policies.

### 5.1. Preventing Detached Subscriptions

Anti-pattern:

```java
@PostMapping("/imports")
Mono<Void> importFile() {
    remoteService.startImport().subscribe(); // Detached from HTTP lifecycle!
    return Mono.empty();                      // Client receives success too early.
}
```

When processing **belongs to the request**, return the combined publisher:

```java
@PostMapping("/imports")
Mono<ResponseEntity<Void>> importFile() {
    return remoteService.startImport()
        .thenReturn(ResponseEntity.accepted().<Void>build());
}
```

However, `202` in the second example is honest **only if** `startImport()` durably records the **processing intent**; if it executes the entire import synchronously before completing, 202 may be the wrong contract. If a job must **continue after client disconnect**, persist an *operation resource* and durable outbox/queue entry inside a transaction, returning `202 + Location` for polling; a worker owns its independent lifecycle. Never use fire-and-forget `subscribe()` in a controller as an unpersisted queue.

## 6. Does Cancel Stop a DB Query, Thread, or Side Effect?

**No universal guarantee exists.** `Subscription.cancel()` means the consumer no longer wants signals; whether work actually stops depends on the library and how far execution progressed:

| Work | What Can Cancel Do? | What Else Must Be Designed? |
|---|---|---|
| Reactor timers or pure Reactor publishers | Cancels unexecuted scheduling/work if supported by operators | Cleanup hooks; avoid out-of-pipeline side effects |
| `WebClient` I/O | Usually stops reading/sending and releases the channel | Connector timeouts, pool bounds; target server may still process |
| R2DBC query | Driver/protocol dependent; may request query cancellation | DB statement timeout, bounded pool, cancellation tests |
| JDBC/JPA called on `boundedElastic()` | Subscription cancels, yet running blocking calls **may continue** | Query/driver timeouts, concurrency caps, never block event loop |
| HTTP POST creating payments/emails | Cancelled response **does not undo** already-sent effects | `Idempotency-Key`, outbox, provider dedupe/reconciliation |
| File upload/stream/download | Can stop emitting/receiving bytes | Clean up temp files, buffers, upload sessions, orphans |

`Mono.fromCallable(() -> jdbcRepository.query(...)).subscribeOn(Schedulers.boundedElastic())` avoids blocking the Netty event loop, **does not turn JDBC into non-blocking I/O**, and does not guarantee the driver stops immediately on cancellation. Set max concurrency, query timeouts, and pool budgets. Prefer R2DBC in reactive pipelines for full WebFlux apps when appropriate.

### 6.1. Transactions May Roll Back on Cancel, Yet Never Undo the World

With Spring reactive transactions (e.g., R2DBC + `TransactionalOperator`), cancelling before commit can trigger rollback via the transaction lifecycle. However, **you cannot infer that client disconnects always roll back every change**: commit may have already happened, the transaction scope may have exited, or external HTTP side effects never participated in the DB transaction.

Example saving an operation and outbox entry in the **same DB transaction**:

```java
Mono<Void> acceptImport(ImportCommand command) {
    return operationRepository.insertIfAbsent(command)
        .flatMap(op -> outboxRepository.insertOnce(op.id(), "IMPORT_REQUESTED"))
        .as(transactionalOperator::transactional)
        .then();
}
```

This snippet illustrates the boundary and requires configured repositories and `TransactionalOperator`. If an operation committed and the `202` was delayed or lost, retries must look up the **same operation ID** via the idempotency key. Never treat client cancellation as a signal to delete a durable business job that should proceed.

## 7. Cleanup on Success, Error, and Cancel

`doFinally` fits lightweight metrics/cleanup; it **does not await a self-`subscribe()`d cleanup publisher**. For asynchronous resource management, Reactor offers `Mono.usingWhen`/`Flux.usingWhen`, accepting separate cleanup hooks for **complete, error, and cancel**.

### 7.1. Temporary Files in WebFlux Uploads

```java
import org.springframework.http.codec.multipart.FilePart;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Mono;

@Service
class UploadWorkflow {
    private final TempStore temps;
    private final Scanner scanner;

    UploadWorkflow(TempStore temps, Scanner scanner) {
        this.temps = temps; this.scanner = scanner;
    }

    Mono<ScanResult> receive(FilePart file) {
        return Mono.usingWhen(
            temps.allocate(),
            lease -> file.transferTo(lease.path())
                .then(scanner.scan(lease.path())),
            lease -> temps.delete(lease),           // success
            (lease, error) -> temps.delete(lease),  // error
            lease -> temps.delete(lease)            // cancel
        );
    }
}
```

`TempStore`/`Scanner`/`TempLease` are application abstractions. Cleanup must be **idempotent**, tolerate partially written files, and avoid blocking file I/O on the Netty event loop (offload blocking filesystem calls to an appropriate scheduler). On crashes or power loss, cleanup publishers never run: keep a janitor to purge orphaned sessions/files. Never delete a file that was **promoted to a durable resource** when the cleanup scope exits.

### 7.2. `DataBuffer` and Memory

- Pooled `DataBuffer`s (commonly Netty-backed) are reference-counted. When the **application owns the buffer**, release on complete/error/cancel/discard using the right API, e.g., `DataBufferUtils.release(...)`.
- `doOnDiscard(DataBuffer.class, DataBufferUtils::release)` handles buffers discarded by operators, **not all cleanup**; never double-release buffers owned by a writer or framework.
- Never `DataBufferUtils.join(...)` multi-GB files into one buffer; stream with backpressure, quotas, and appropriate `maxInMemorySize`.
- On `Flux<DataBuffer>` downloads, client cancel must close the upstream reader/connection or file and release ownership properly. Prefer Spring's lifecycle-managed helpers over holding blocking `InputStream`s.

## 8. Bounding Time Budgets and Safe Retries

A **deadline** is the point in time when a request may no longer continue per policy; a **timeout** is how long one operation may wait. They are distinct. An operation with 3 seconds remaining must not make a 2-second dependency call followed by 2 retries with 2-second backoffs.

For a request allowed **4 seconds** after authorization:

1. Check the remaining deadline/budget before each step, including pool wait, DB, and network.
2. Set per-dependency timeouts that **never exceed the remaining budget**.
3. Retry only transient errors on safe/idempotent operations; apply exponential backoff + jitter with **caps on total duration and attempts**.
4. If a timeout fires and upstream could still produce a side effect, do not treat "cancelled subscription" as "provider did nothing".
5. When returning `202` for long jobs, run work in a worker with an operation ID and statuses `PENDING/RUNNING/SUCCEEDED/FAILED/UNKNOWN` instead of tying it to the browser connection.

If accepting a deadline header from clients, **never blindly trust client-asserted deadlines** to bypass server policies. Normalize clocks/timezones, cap maximum budgets, and do not trust external clocks for security. Propagate explicit deadline context across API gateways/backends when coordinating multi-service calls.

### 8.1. Timeouts After a POST Differ from GET Timeouts

Read-only order GETs can typically retry with bounded backoff. However, `POST /payments` reaching a provider may have **already charged before the connection timed out**. Retrying is safe only with the **same `Idempotency-Key`**, genuine provider deduplication within a valid window, or transaction inquiry/reconciliation. When outcome is unknown, keep `UNKNOWN` rather than assuming `FAILED`. Reactive cancellation **does not** add cross-network exactly-once guarantees.

## 9. HTTP Errors and Security in WebFlux

Never turn all Reactor errors into `500` or `200 {"error": ...}`. Separate the contract:

| Case | Suggested Contract |
|---|---|
| Missing, invalid, or expired token | `401` + `WWW-Authenticate: Bearer` from reactive Spring Security |
| Principal not allowed to access tenant/resource | `403` or hiding `404` per policy |
| Invalid request body | `400`, stable error code, no raw payload leaked |
| Dependency timeout when API acts as gateway | `504` with Problem Details if response uncommitted |
| Service overloaded / unavailable | `503`, optionally `Retry-After` |
| Resource state forbids operation | `409`; stale `If-Match` usually `412` |
| Client disconnected | **No valid response can reach a departed client**; record appropriate telemetry |

Example mapping a classified timeout:

```java
import java.net.URI;
import org.springframework.http.*;
import org.springframework.web.bind.annotation.*;

class DependencyTimeoutException extends RuntimeException {
    DependencyTimeoutException(Throwable cause) {
        super("Dependency timed out", cause);
    }
}

@RestControllerAdvice
class ReactiveProblemAdvice {
    @ExceptionHandler(DependencyTimeoutException.class)
    ResponseEntity<ProblemDetail> dependencyTimeout(
            DependencyTimeoutException ignored) {
        ProblemDetail problem =
            ProblemDetail.forStatus(HttpStatus.GATEWAY_TIMEOUT);
        problem.setType(URI.create(
            "https://api.example.com/problems/dependency-timeout"));
        problem.setTitle("Dependency timed out");
        problem.setProperty("code", "DEPENDENCY_TIMEOUT");
        return ResponseEntity.status(HttpStatus.GATEWAY_TIMEOUT)
            .cacheControl(CacheControl.noStore())
            .contentType(MediaType.APPLICATION_PROBLEM_JSON).body(problem);
    }
}
```

For the `WebClient` service in Section 4, if using this advice, map `TimeoutException` to `DependencyTimeoutException` (do not mix two strategies in one app). Verify `application/problem+json` serialization against actual message writers and config. Once partial streaming begins, `@ExceptionHandler` may **not** be able to send a new error body or change the status.

**Reactive-specific security:** use `SecurityWebFilterChain`, never copy Servlet `SecurityFilterChain` configs into WebFlux; verify JWT/scopes before controllers and enforce **per-resource tenant authorization** in services. Reactor's **Context** is bound to the subscription; never assume `ThreadLocal`/MDC or security contexts automatically follow thread switches. When spawning tasks on other schedulers, propagate/read context via supported mechanisms instead of storing principals in singletons. Configure CORS, CSRF, and cookie sessions to match the client type; stateless Bearer APIs differ from cookie-based BFFs.

Never log full `Authorization` headers, bodies, tokens, signed URLs, or tenant data. Clients can repeatedly open and cancel requests to trigger costly dependency work; combine rate limits, quotas, bulkheads, and concurrency/buffer caps rather than relying solely on cancellation.

## 10. Testing Cancellation, Timeouts, and Cleanup

### 10.1. `StepVerifier` Checking `CANCEL` Signals

```java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.test.StepVerifier;
import reactor.test.publisher.PublisherProbe;

class CancellationTest {
    @Test
    void cancelIsNotOnError() {
        PublisherProbe<Integer> probe =
            PublisherProbe.of(Flux.<Integer>never());
        StepVerifier.create(probe.flux()).thenCancel().verify();
        probe.assertWasSubscribed();
        probe.assertWasCancelled();
    }
}
```

### 10.2. Virtual Time for Timeouts

```java
import java.time.Duration;
import java.util.concurrent.TimeoutException;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class TimeoutTest {
    @Test
    void timeoutEmitsError() {
        StepVerifier.withVirtualTime(
                () -> Mono.<String>never().timeout(Duration.ofSeconds(3)))
            .expectSubscription()
            .thenAwait(Duration.ofSeconds(3))
            .expectError(TimeoutException.class)
            .verify();
    }
}
```

Construct time-based publishers **inside the `withVirtualTime` supplier**. To verify upstream cancellation, combine with `PublisherProbe` or `doFinally`. For `usingWhen`, test all three branches—complete, error, and cancel—ensuring cleanup runs exactly once; bound async cleanup awaits rather than asserting prematurely.

### 10.3. HTTP Integration and Test Matrix

`WebTestClient` can assert endpoint statuses and Problem Details—for instance, mocking a dependency to return `Mono.never()` and expecting 504 per contract. To test **real client socket disconnects mid-stream**, use a real HTTP server/connector; in-process `WebTestClient` does not prove TCP cancellation. Maintain auth/tenant fixtures; `@WithMockUser` or mock JWTs do not verify real JWT signatures.

| Test | What Must Be Proven |
|---|---|
| Downstream cancels `Flux.never()` or HTTP stream | Upstream receives cancellation; not confused with `onError` |
| Reactor timeout vs. `WebClient` connect/response timeouts | Accurate error classification; DNS/TLS errors not mapped to 504 |
| Gateway expires before backend | No false promise of Problem Details; cleanup/tracing still intact |
| Continuously emitting `Flux` | Per-item timeout differs from total deadline |
| `usingWhen` success/error/cancel; aborted upload | Correct branch runs cleanup; janitor handles orphans |
| Pooled `DataBuffer` discarded | No leaks and no double releases |
| R2DBC and blocking JDBC cancelled | Driver/DB timeouts and pool quotas actually enforce limits |
| Client misses 202 response after operation commit | Retry with same key creates no duplicate job/side effect |
| Tenant B reads/creates Tenant A's job | 403/404 and upstream holding A's data is never called |
| Retry storm / 429/503 throttling | Backoff/jitter/budget honored; connections stay within caps |

Beyond HTTP status, inspect **pool usage, temp files, direct memory, job/side-effect counts, and trace IDs**. Inject slow upstreams, lost ACKs, and mid-response aborts in test environments; never run overload tests directly against production.

## 11. Exercise: Large Reports in Multi-Tenant SaaS

A SaaS platform has `GET /reports/{id}/preview` using R2DBC + a chart API (clients may close connections) and `POST /reports/{id}/exports` generating files over 60+ seconds. Exports expose `GET /exports/{operationId}` for polling and file download when `READY`; each tenant has DB, CPU, and storage quotas.

**Requirements:** (1) trace cancellation from browser to R2DBC/`WebClient`; (2) set deadlines at gateway, network, DB, and Reactor without letting retries exceed budgets; (3) use `usingWhen` to reclaim temp files on complete/error/cancel plus a crash janitor; (4) explain why cancelling JDBC/HTTP POST does not guarantee rollback; (5) design `202 + Location`, `Idempotency-Key`, and a durable outbox worker; (6) design authn/tenant + HTTP error responses; (7) write at least 10 tests using `StepVerifier`, `WebTestClient`, and fake HTTP/storage.

**Hint:** preview binds its subscription to the request with a short timeout; export is an **operation resource** owned by a worker, never manually `subscribe()`d inside the controller. Enforce quotas and authorization at every read/write point, and tie cleanup steps to explicit resource ownership.

## 12. Checklist and Reference Materials

- [ ] Controllers **return `Mono`/`Flux`**, never detaching request-scoped work via `subscribe()`.
- [ ] Complete/error/cancel distinguished; timeouts error downstream and cancel upstream.
- [ ] Deadlines + timeouts configured at gateway, `WebClient`, pools, DB, and Reactor; retries bounded.
- [ ] 408 not used for general processing timeouts; 499 not treated as standard HTTP.
- [ ] `usingWhen`/scopes reclaim resources on complete/error/cancel; file cleanup does not block the event loop.
- [ ] `DataBuffer`/stream/DB connection ownership clear; orphan cleanup handles crashes.
- [ ] Client cancellation never assumed to roll back transactions or undo external side effects.
- [ ] Long jobs use operation IDs, outbox, `Idempotency-Key`; auth/tenant/quotas and safe logging enforced.
- [ ] Tests cover `StepVerifier`/virtual time, `WebTestClient`, socket disconnects, and real resource metrics.

**References:** Reactive Streams (*Subscription.request/cancel*), Reactor Reference (*Cancellation*, *usingWhen*, *Testing*), Spring Framework Reference (*WebFlux*, *WebClient*, *DataBuffer*), Spring Security (*Reactive Security*), Reactor Netty (*HTTP Client timeouts*), RFC 9110 (*HTTP Semantics*), and RFC 9457 (*Problem Details*). Cross-check your actual Spring and driver versions during implementation.

**Takeaway:** **Timeouts** bound waiting and usually emit errors, **cancellation** requests best-effort stopping rather than rollback, and **cleanup** must hold across complete, error, and cancel. Short requests bind their subscription to HTTP; long jobs belong in durable operation resources that survive disconnects safely.
