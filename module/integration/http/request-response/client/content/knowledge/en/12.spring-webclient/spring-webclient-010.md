# block, Event Loop, and the Risk of Stalling I/O Threads

**Spring WebClient** offers a reactive HTTP API built on `Mono` and `Flux`. Thanks to non-blocking I/O, a relatively small pool of threads can serve many network-waiting connections. Yet placing even one **blocking** operation on the event-loop thread—such as `block()`, synchronous JDBC, `Thread.sleep()`, or slow file reads—can strip the application of its capacity to serve other connections even while CPU utilization looks low.

Within the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module, the goal is designing reliable HTTP clients from URIs, headers, methods, responses, and authentication through timeouts, retries, connection management, observability, and network fault testing. This **Spring WebClient** chapter lesson focuses on an operational question: **why can a non-blocking WebClient still stall a server, when does `block()` actually throw, and how do you handle a blocking dependency without occupying the event loop?**

Examples use Java 17+, Spring Framework 6.x/Spring WebFlux, and compatible Reactor/Netty versions. Verify against the transport APIs/configs in newer releases. All `.example` domains are placeholders.

## 1. Scenario: an ordering service must check inventory

An endpoint receives an order request and calls:

~~~http
GET /api/stocks?sku=SKU-42 HTTP/1.1
Host: inventory.example
Accept: application/json
Authorization: Bearer <access-token>
~~~

The server responds:

~~~json
{"sku":"SKU-42","available":7}
~~~

We want to return `StockDto` or a meaningful error. These two styles are **not equivalent** in a Spring WebFlux application:

~~~java
// WRONG in a request handler running on an event-loop thread.
StockDto stock = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .block();
~~~

~~~java
// RIGHT in the reactive model: return the Publisher for the framework to subscribe.
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class);
~~~

`block()` does not simply "extract a value from a Mono". It **subscribes and waits synchronously**, holding the current thread until a terminal signal arrives. Reactor detects certain blocking calls on threads marked `NonBlocking` and throws `IllegalStateException`. Even worse, if a callback runs on a thread lacking that marker, another blocking call may **not throw an exception at all and instead silently hold the thread**, making the bug harder to diagnose.

## 2. Understanding WebClient, Publisher, and HTTP transport

| Concept | Role | Common misconception |
| --- | --- | --- |
| `WebClient` | API for building HTTP requests and returning `Mono`/`Flux` | Does not automatically make all business steps non-blocking |
| `Mono<T>` | Publisher emitting at most one value before completing or erroring | Not an already-available `T` for synchronous access |
| `Flux<T>` | Publisher emitting 0..N values or an error | Does not guarantee all payloads stream without buffering |
| `subscribe()` | Starts consuming a Publisher via a subscription | Should not be called inside controllers while discarding the result |
| `block()` | Subscribes and waits synchronously on the current thread | Must never be called on event-loop / `NonBlocking` threads |
| HTTP connector | Connects WebClient to Reactor Netty, Jetty, JDK `HttpClient`, etc. | Not every connector uses the exact same event-loop model |
| I/O event loop | Handles socket events, read/write dispatch, and callbacks | Not a dedicated thread per HTTP request |
| Connection pool | Reuses connections and coordinates waiting for connections | Not a cap on total Publishers or logical business requests |

In typical **Reactor Netty** setups, threads named `reactor-http-nio-*` handle I/O; in WebFlux apps running on Netty, client and server often share default event-loop resources. Other connectors use different threading models, so never rely solely on thread names to draw conclusions.

A `Mono` created by WebClient is normally a **cold publisher**: assembling the pipeline sends no network request; each subscription can trigger a new HTTP exchange. Therefore:

~~~java
Mono<StockDto> source = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class);

// No HTTP call occurs just by creating the source variable.
// Two independent subscriptions normally trigger two requests:
source.subscribe(first -> handleFirst(first));
source.subscribe(second -> handleSecond(second));
~~~

This snippet **only illustrates semantics**—do not subscribe twice manually like this. If multiple consumers need the same result, design caching/sharing explicitly with scope, TTL, consistency, and error handling. Never apply unbounded caches to token- or user-specific responses.

## 3. How does an event loop work?

In a thread-per-request server model, one thread sits idle waiting for an external connection. With a non-blocking event loop, a single thread monitors many sockets and acts only when a socket is ready to read or write. Network wait times no longer tie up one thread per request.

~~~mermaid
sequenceDiagram
    participant U as HTTP caller
    participant E as WebFlux / event loop
    participant W as WebClient
    participant N as Inventory API
    U->>E: GET /orders/check?sku=SKU-42
    E->>W: Create & subscribe HTTP Mono
    W->>N: Send non-blocking request
    Note over E: Event loop handles other sockets/requests
    N-->>W: Response ready event
    W-->>E: Emit StockDto or error
    E-->>U: Complete HTTP response
~~~

**There is no dedicated event loop per request.** A small number of I/O threads serve many sockets. When a callback stalls an event-loop thread for several seconds, every other network event sharing that thread waits in line.

### I/O wait vs. CPU work

- **Non-blocking I/O wait:** while waiting for a response, the connector registers interest and yields the thread for other work.
- **CPU work:** JSON parsing, signature checks, compression/decompression, and data transforms still consume CPU. Prolonged CPU work on the event loop adds latency even without calling blocking APIs.
- **Blocking work:** `Thread.sleep`, synchronous JDBC, file stream reads, sync HTTP clients, or lock waits hold the thread idle while waiting.
- **Backpressure:** paces Publisher consumption when supported by publisher and transport. It does not by itself limit new HTTP calls initiated across thousands of independent subscriptions.

~~~mermaid
flowchart LR
    A["Many HTTP requests"] --> B["Small pool of I/O event-loop threads"]
    B --> C["Socket A ready"]
    B --> D["Socket B ready"]
    B --> E["Socket C ready"]
    C --> F["Run short callback"]
    D --> G["Run short callback"]
    E --> H["Run short callback"]
    F --> I["Yield thread"]
    G --> I
    H --> I
~~~

If a callback in box `F` blocks for 2 seconds, other events bound to that event loop queue behind it. The risk compounds when WebFlux server and WebClient share Reactor Netty event-loop resources.

## 4. What does `block()` do and when does it throw?

`Mono.block()` creates a subscription and waits for a result (or error / empty completion). If the publisher emits a value, it returns that value; if it completes empty, it returns `null`; if it errors, Reactor rethrows the error.

Overloads like `block(Duration)` bound the wait **for that `block` call**, yet do not replace business deadline policies and do not mean the upstream cancelled the transaction when the caller timed out.

On threads marked `NonBlocking` by Reactor (typically event-loop / `Schedulers.parallel()` / `Schedulers.single()`), operations like `block()`, `blockFirst()`, and `blockLast()` can throw:

~~~text
java.lang.IllegalStateException:
block()/blockFirst()/blockLast() are blocking,
which is not supported in thread reactor-http-nio-...
~~~

This message is an **illustrative error shape**; exact thread names and stack traces depend on runtime.

### 4.1. Wrong: calling `block()` inside a WebFlux controller

~~~java
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;

@RestController
class BadStockController {
    private final WebClient client;

    BadStockController(WebClient client) {
        this.client = client;
    }

    @GetMapping("/stocks/{sku}")
    StockDto stock(@PathVariable String sku) {
        // ANTI-PATTERN in a WebFlux controller.
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .block();
    }
}
~~~

Depending on how Spring schedules controller methods, a synchronous method might be dispatched onto another executor under certain configurations; **never rely on that** to assume `block()` is safe in reactive architectures. On a `NonBlocking` thread, `block()` throws `IllegalStateException`; on a regular worker thread, it still pins a worker waiting on the network.

### 4.2. Right: preserve reactive return types

~~~java
import reactor.core.publisher.Mono;

@RestController
class StockController {
    private final WebClient client;

    StockController(WebClient client) {
        this.client = client;
    }

    @GetMapping("/stocks/{sku}")
    Mono<StockDto> stock(@PathVariable String sku) {
        return client.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class);
    }
}
~~~

The framework subscribes to write the HTTP response. The controller neither calls `block()` nor calls `subscribe()` itself just to "make it run". Calling `subscribe()` manually and returning an unrelated value severs lifecycle, error handling, cancellation, and HTTP response propagation.

### 4.3. When can `block()` be acceptable?

Spring documentation permits **synchronous use of WebClient at system boundaries** when the calling thread is a managed blocking thread. Examples:

- Short-lived CLI commands or `main()` running on standard threads.
- Batch jobs or synchronous schedulers with bounded threads and timeouts.
- Legacy synchronous libraries whose contract cannot change immediately (where `RestClient` is another option).

~~~java
// Strictly at a valid synchronous boundary, never a Reactor event loop:
StockDto result = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .block(Duration.ofSeconds(3));
~~~

Key conditions: the caller thread is allowed to block, deadlines are explicit, concurrent calls are bounded, and `null`/exceptions are handled. When combining multiple calls, **compose them first and block once at the boundary** rather than blocking sequentially on every request. In WebFlux controllers, returning `Mono`/`Flux` remains the better default.

## 5. You can still stall the event loop without `block()`

A subtle bug is invoking a blocking method inside `map`, `doOnNext`, `filter`, or callbacks:

~~~java
// ANTI-PATTERN: traditional JDBC is blocking.
Mono<OrderView> result = webClient.get()
        .uri("/api/stocks/{sku}", "SKU-42")
        .retrieve()
        .bodyToMono(StockDto.class)
        .map(stock -> jdbcRepository.saveAndBuildView(stock));
~~~

`map` runs on whichever thread emitted the upstream signal unless a scheduler switch occurred. If the HTTP call completes on a Reactor Netty event loop, the JDBC call stalls that event loop waiting on the DB pool or database. Reactor may not flag this because it is not `Mono.block()`; the app simply suffers dropping throughput and climbing latency.

Other blocking examples:

~~~java
// Avoid inside callbacks/handlers running on I/O threads:
Thread.sleep(1000);                              // Pins thread for 1 second
Files.readAllBytes(veryLargeFile);               // File I/O and large allocations
legacyRestTemplate.getForObject(url, Dto.class); // Synchronous HTTP
future.get();                                    // Waits on Future
lock.lock();                                     // May contend long on a lock
heavyPdfOrImageEncoding();                       // Heavy CPU even without I/O wait
~~~

These are **anti-pattern illustrations**; undefined variables/functions are not meant as a complete program. Not every `Files.readAllBytes` is slow, yet execution time cannot be guaranteed short on large files or slow storage. Likewise, ordinary JSON parsing is usually fast, yet deserializing huge payloads can occupy the event loop.

### Typical symptoms

| Symptom | Likely cause |
| --- | --- |
| `IllegalStateException` mentioning `block ... not supported` | `block()` called on a `NonBlocking` thread |
| Moderate CPU yet p99 latency spikes sharply | Event loop blocked on network, file, or database waits |
| Unrelated requests time out together while upstream is healthy | Few event-loop threads pinned, delaying queued callbacks |
| Stack traces showing `reactor-http-nio-*` inside JDBC/`Thread.sleep` | Blocking call placed directly on the I/O path |
| Reactor Netty pending connections rising | Slow upstream or low quota; possibly compounded by event-loop lag |
| Adding worker threads does not help | Bottleneck sits on event loops, upstream, or connection acquisition |

**Never catch `IllegalStateException` and return a fake success.** It flags a threading-model violation; fix where the blocking actually happens.

## 6. Keep pipelines asynchronous end to end

In WebFlux, **return the Publisher to the framework** and compose calls using Reactor operators rather than waiting manually. For example, calling inventory and pricing concurrently:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

record StockDto(String sku, int available) {}
record PriceDto(String sku, BigDecimal amount) {}
record ProductView(String sku, int available, BigDecimal amount) {}

public Mono<ProductView> loadProduct(
        WebClient inventoryClient,
        WebClient pricingClient,
        String sku) {

    Mono<StockDto> stock = inventoryClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class);

    Mono<PriceDto> price = pricingClient.get()
            .uri("/api/prices/{sku}", sku)
            .retrieve()
            .bodyToMono(PriceDto.class);

    return Mono.zip(stock, price)
            .map(pair -> new ProductView(
                    sku, pair.getT1().available(),
                    pair.getT2().amount()))
            .timeout(Duration.ofSeconds(3));
}
~~~

Both upstreams can execute **concurrently once the publisher is subscribed to**. Never write:

~~~java
// WRONG: two sequential blocks inside a reactive flow.
StockDto stock = inventoryClient.get().uri("/...").retrieve()
        .bodyToMono(StockDto.class).block();
PriceDto price = pricingClient.get().uri("/...").retrieve()
        .bodyToMono(PriceDto.class).block();
~~~

One detail with `Mono.zip`: if either source completes **empty**, `zip` completes empty without producing `ProductView`. When the API contract requires both payloads, convert empty into a meaningful error via `switchIfEmpty(Mono.error(...))` before zipping. Avoid substituting error responses with default DTOs that mimic real data.

### Dependent sequential workflows

When request B needs data from A, use `flatMap`:

~~~java
Mono<ReservationQuote> quote =
        inventoryClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class)
                .flatMap(stock -> pricingService.quote(
                        stock.sku(), stock.available()));
~~~

Here `pricingService.quote(...)` must return `Mono<ReservationQuote>`, not secretly execute synchronous JDBC and wrap the result in `Mono.just(...)` on the event loop. `flatMap` chains async publishers without `block()` in the middle.

### Never call `subscribe()` inside a business method

~~~java
// ANTI-PATTERN: fire-and-forget; errors and cancellation detach from the HTTP request.
webClient.get().uri("/api/stocks/{sku}", sku)
        .retrieve().bodyToMono(StockDto.class)
        .subscribe(stock -> cache.put(stock.sku(), stock));
return Mono.just("accepted");
~~~

This can return `"accepted"` before knowing whether inventory succeeded, drops errors without an error consumer, and keeps running after caller cancellation. If an operation truly requires **fire-and-forget**, use a proper job/queue subsystem with ownership, retries, and monitoring—not random `subscribe()` calls inside controllers.

## 7. When a blocking library is unavoidable: boundedElastic

Not every system has reactive DB drivers, async file APIs, or non-blocking SDKs. Reactor provides `Schedulers.boundedElastic()` to **isolate blocking work** off event loops with bounded threads and queues. This is a pragmatic bridge, not an excuse to ignore overload.

### 7.1. Correct pattern: `fromCallable` + `subscribeOn`

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

public Mono<CustomerRecord> loadCustomer(String customerId) {
    return Mono.fromCallable(() ->
                    blockingCustomerRepository.findById(customerId))
            .subscribeOn(Schedulers.boundedElastic());
}
~~~

In this example, `blockingCustomerRepository` is a synchronous JDBC/SDK repository in the app and `CustomerRecord` is its DTO. `Mono.fromCallable(...)` **defers execution until subscription**; `subscribeOn(Schedulers.boundedElastic())` runs the blocking source on an appropriate worker. Never run JDBC eagerly while assembling the pipeline.

Compare with the broken version:

~~~java
// WRONG: findById runs synchronously before creating the Mono.
CustomerRecord customer =
        blockingCustomerRepository.findById(customerId);
return Mono.just(customer)
        .subscribeOn(Schedulers.boundedElastic());
~~~

In the broken version, `subscribeOn` sits **after** the JDBC call already finished, so it cannot offload that JDBC work.

### 7.2. Combining WebClient with a blocking dependency cleanly

~~~java
Mono<CustomerRecord> customer = Mono.fromCallable(
                () -> blockingCustomerRepository.findById(customerId))
        .subscribeOn(Schedulers.boundedElastic());

Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class);

Mono<OrderCheckResult> checked = Mono.zip(customer, stock)
        .map(tuple -> checkOrder(
                tuple.getT1(), tuple.getT2()));
~~~

`checkOrder` must be short, non-blocking CPU work; if it calls a synchronous DB or SDK, isolate it too. Using the scheduler keeps the event loop free from waiting on the repository, **yet a worker thread still blocks on JDBC**. With 500 concurrent JDBC queries, `boundedElastic` can also saturate; add semaphores/bulkheads or concurrency limits.

### 7.3. How `subscribeOn` differs from `publishOn`

| Operator | Primary effect | Usage relevant to this lesson |
| --- | --- | --- |
| `subscribeOn(scheduler)` | Chooses the scheduler for subscription and the upstream source; generally governs upstream from the call site | Recommended pattern for wrapping blocking sources via `fromCallable` |
| `publishOn(scheduler)` | Switches **downstream signals from that operator onward** onto the scheduler | Moves a downstream `map`/`doOnNext` block onto another pool |
| `flatMap(..., concurrency)` | Caps active concurrent inner publishers **in that pipeline** | Controls fan-out to upstream; not an app-wide bulkhead |

`publishOn` example:

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .publishOn(Schedulers.boundedElastic())
        .map(item -> legacyBlockingEnrichment(item));
~~~

`legacyBlockingEnrichment` executes after the scheduler switch in normal signal flow, yet remains blocking work that needs load caps. When blocking work can be encapsulated as an independent source, `fromCallable(...).subscribeOn(...)` yields clearer ownership and boundaries. Never scatter `publishOn(boundedElastic())` everywhere as a Band-Aid—it adds context switching and hides architectural flaws.

### 7.4. `boundedElastic` is not infinite

- Designed for legacy blocking I/O; threads and queued tasks are **bounded** and reject once saturated.
- On some Java 21+ and newer Reactor configurations, shared `boundedElastic` may use virtual threads. That **does not** turn blocking DB/socket calls into non-blocking I/O or exempt you from upstream quotas.
- `Schedulers.parallel()` and `Schedulers.single()` are not meant for blocking I/O. Certain Reactor blocking APIs are forbidden on those schedulers.
- If a blocking dependency ignores interruption or timeouts, cancelling the Publisher **does not guarantee** the underlying blocking task stops immediately.

**Architectural recommendation:** whenever reliable non-blocking drivers/APIs exist (R2DBC, reactive SDKs), using them end-to-end beats wrapping thousands of JDBC calls on `boundedElastic()`. Otherwise, enforce tight limits on workers, queues, deadlines, and dependency pools.

## 8. Subscription lifecycle, cancellation, and response bodies

An HTTP sequence in WebClient follows these stages:

~~~mermaid
flowchart TD
    A["Build WebClient request/publisher"] --> B["Framework or caller subscribes"]
    B --> C["Wait for quota/connection, send request"]
    C --> D["Receive status and response body"]
    D --> E["Decode into DTO or streaming Flux"]
    E --> F["onNext / onComplete or onError"]
    B --> G["Caller cancels / client disconnects"]
    G --> H["Cancellation propagates upstream where supported"]
    H --> I["Clean up owned resources"]
~~~

### Common points of confusion

1. Calling `bodyToMono(StockDto.class)` **does not** send the request immediately; subscribing starts the cold publisher.
2. `Mono.block()` subscribes internally, so calling `block()` twice on the same WebClient publisher usually issues **two HTTP requests**. Never use it to "re-read" data.
3. When an HTTP caller cancels (e.g., disconnects), the subscription can cancel and the connector can abort the in-flight I/O exchange; never infer the server rolled back work.
4. When using `retrieve().bodyToMono(...)` or `exchangeToMono(...)` per contract, the framework/codec manages response body lifecycle inside the reactive chain. Never retain `ClientResponse` to read later after the pipeline ends.
5. With streaming `Flux<DataBuffer>` or custom consumers, the app owns releasing `DataBuffer` instances it handles directly to prevent direct-memory leaks.

### `exchangeToMono` and body responsibility

When you only need status and JSON, `retrieve()` usually suffices. When branching by status without relying on default handling:

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .exchangeToMono(response -> {
            if (response.statusCode().is2xxSuccessful()) {
                return response.bodyToMono(StockDto.class);
            }
            if (response.statusCode().value() == 404) {
                return Mono.error(new StockNotFoundException(sku));
            }
            return response.createException()
                    .flatMap(Mono::error);
        });
~~~

`StockNotFoundException` is an application-defined exception. `exchangeToMono` checks and releases unconsumed body content once the returned Publisher finishes per Spring's contract; **never** pass `ClientResponse` out of the callback expecting arbitrary later reads. Never use legacy `exchange()` in ways that leak connections or bodies. When writing custom decoders over raw `DataBuffer`, consult `DataBufferUtils.release(...)` and the buffer type's ownership rules.

### Streaming does not mean unbounded buffering

For a large JSON array, `bodyToMono(List.class)` can force the decoder to buffer the entire payload before returning. When an API provides NDJSON or a streaming response:

~~~java
Flux<StockDto> stream = webClient.get()
        .uri("/api/stocks/stream")
        .accept(MediaType.APPLICATION_NDJSON)
        .retrieve()
        .bodyToFlux(StockDto.class);
~~~

Here the server must **actually** emit a compatible streaming format; calling `bodyToFlux` alone does not turn every JSON array into efficient streaming across all converters. Bound single-item size, parallel requests, and consumer pace.

## 9. Where does `block()` belong? Architecture comparison

| Context | Is `block()` appropriate? | Why |
| --- | --- | --- |
| Spring WebFlux controller on event loop | **No** | Can throw `IllegalStateException` and stall I/O |
| `map` / `doOnNext` in a WebClient pipeline | **No** | Breaks reactive execution; risks deadlock/starvation |
| `Schedulers.parallel()` / `single()` | **No** | Marked `NonBlocking` by Reactor; forbids blocking APIs |
| `boundedElastic()` worker handling legacy I/O | Can run blocking, yet **prefer wrapping via `fromCallable`** | Bounded threads/queues; using `block()` as a bridge is usually redundant |
| Synchronous Spring MVC / servlet endpoint | Acceptable when forced synchronous; not optimal default | Pins servlet thread; consider `RestClient` or async return types |
| CLI / batch / synchronous test thread | Acceptable intentionally | Enforces timeouts, concurrency caps, and error handling |
| WebClient filters, event-loop callbacks | No | Stalls the event loop serving many sockets |
| `StepVerifier` in tests | Use `StepVerifier` instead of `block()` | Verifies signals, errors, and cancellation cleanly |

Spring's **synchronous use** documentation notes that `block()` can be used at boundaries, while recommending avoiding `block()` in Spring MVC or Spring WebFlux controllers whenever framework-native return types can be used. If a service uses `WebClient` behind a synchronous contract, blocking at the boundary is a deliberate trade-off—not proof that the system is non-blocking end-to-end.

## 10. WebClient, Reactor Netty, and connection pools

`WebClient` requires an **HTTP connector** to send requests. Spring supports Reactor Netty, JDK `HttpClient`, Jetty Reactive HttpClient, and Apache HttpComponents; never assume every connector shares identical event-loop models or timeout settings. In many Spring WebFlux apps, Reactor Netty is the default connector.

### 10.1. Creating and reusing WebClient

~~~java
import org.springframework.web.reactive.function.client.WebClient;

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .defaultHeader("Accept", "application/json")
        .build();
~~~

Keep `WebClient` shared per upstream configuration (e.g., as a Spring bean). Per invocation, build an isolated request spec carrying URI, bearer token, correlation ID, and method/body. Never build a fresh `WebClient` per request just to change a header; doing so impedes resource sharing and observability, especially if new HTTP engines/pools are created alongside it.

`WebClient` does not automatically limit total in-flight business requests. Requests can wait on the connection pool while Publishers retain memory, contexts, and callbacks. **A small event loop does not imply small connection or request counts.**

### 10.2. Configuring Reactor Netty with ConnectionProvider

Example using a dedicated pool for Inventory API to bound capacity and wait times:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;

ConnectionProvider provider = ConnectionProvider.builder("inventory-pool")
        .maxConnections(40)
        .pendingAcquireMaxCount(80)
        .pendingAcquireTimeout(Duration.ofMillis(300))
        .maxIdleTime(Duration.ofSeconds(20))
        .build();

HttpClient httpClient = HttpClient.create(provider)
        .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 1_000)
        .responseTimeout(Duration.ofSeconds(2));

WebClient inventoryClient = WebClient.builder()
        .baseUrl("https://inventory.example")
        .clientConnector(new ReactorClientHttpConnector(httpClient))
        .codecs(configurer ->
                configurer.defaultCodecs().maxInMemorySize(1024 * 1024))
        .build();

// Share inventoryClient and provider across the app lifecycle;
// dispose provider when no requests remain.
~~~

This is an **illustrative configuration**, not universal optimal numbers. `maxConnections(40)` caps pool connections; `pendingAcquireMaxCount(80)` allows the specified number of requests waiting **to acquire a connection** in that pool; `pendingAcquireTimeout` caps wait time. Never take 40 as proof that the entire app has only 40 active HTTP requests, especially with multiplexed protocols or pipelines assembled before acquisition.

`maxInMemorySize(1 MiB)` applies to built-in codecs supporting bounded buffering, guarding against oversized payloads in memory. It is not a total bandwidth/file-size cap across streaming pipelines. For large uploads/downloads, use streaming with explicit per-unit and total-byte caps.

### 10.3. Who closes connection providers and event loops?

Reactor Netty normally uses **shared global resources** to share event-loop threads and pools across client/server where suitable. When creating a custom `ConnectionProvider` as above, the application owns its lifecycle. **Never call `provider.dispose()` after each HTTP request**; subsequent calls fail and pooling is defeated.

With Spring lifecycles, declare the connection provider as a bean with an appropriate destroy callback. On shutdown, stop accepting new work, allow in-flight exchanges to finish/cancel within a budget, and then release **application-owned** transport resources. Never dispose global Reactor Netty resources from one gateway while other components still use them. In long-lived processes that start/restart Spring contexts, consider Spring's `ReactorResourceFactory` to tie global resources to context lifecycles.

| Resource | Recommended scope | Signs of mismanagement |
| --- | --- | --- |
| Built `WebClient` | Singleton or per policy/upstream | Creating thousands of instances per request |
| Reactor Netty event loop | Shared per process/context plan | Spawning excess event loops or disposing while active |
| `ConnectionProvider` | Shared per pool policy | Disposing after one request; sudden pending-acquire failures |
| Access token | Per request / auth context | Storing "current token" in a singleton field |
| Reactor subscription | Per logical operation | Calling `subscribe()` manually and losing error/cancellation |

## 11. Timeouts: non-blocking I/O can still wait past deadlines

Non-blocking does not guarantee fast responses. Calls slow down due to pool saturation, DNS, connect, TLS, server processing, body download, or decoding.

| Timeout level | Example configuration | Where does it apply? |
| --- | --- | --- |
| Pool acquire | `ConnectionProvider.pendingAcquireTimeout(...)` | Waiting for an available pooled connection |
| TCP connect | `ChannelOption.CONNECT_TIMEOUT_MILLIS` | Establishing a new TCP socket |
| TLS handshake | SSL provider/handshake configuration in Reactor Netty | TLS phase; distinct from TCP connect |
| Response | `HttpClient.responseTimeout(...)` | Transport response/I/O wait per Reactor Netty semantics |
| Reactive publisher | `Mono.timeout(Duration)` / `Flux.timeout(...)` | Waiting for signals at the operator's position |
| Business deadline | Gateway/controller orchestration | Total across all attempts, backoff, decode, queues, and business work |

### Example overall publisher timeout

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .timeout(Duration.ofSeconds(3));
~~~

`timeout(Duration)` monitors downstream signal arrival on the Publisher, without replacing transport-specific timeouts. On a `Mono<StockDto>` expecting one final result, it prevents waiting forever on this chain; if blocking steps follow `timeout` or retries sit outside it, place operators carefully to protect the **overall deadline**.

### Broken retry budget example

~~~java
// Risk of breaching SLA: all three attempts can wait 3 seconds each.
Mono<StockDto> unsafe = getStockMono(sku)
        .timeout(Duration.ofSeconds(3))
        .retry(2);
~~~

`retry(2)` retries blindly on errors without backoff or jitter. Production code must filter retryable errors and enforce a budget covering **all attempts**. A timeout never proves the upstream did not process a transaction.

## 12. HTTP errors, transport errors, and safe retries

`WebClient.retrieve()` treats HTTP 4xx/5xx as errors by default, typically emitting `WebClientResponseException` with status, headers, and error body. Connection failures (DNS, TCP, TLS) surface via `WebClientRequestException`. Reactor `Mono.timeout` emits `TimeoutException` (which may be wrapped by layers) and should be classified separately.

| Situation | Signal | Gateway handling |
| --- | --- | --- |
| 200 with valid JSON | `onNext(StockDto)` then complete | Validate fields and return result |
| 204 or empty body | `Mono.empty()` | Define "missing data" explicitly per contract |
| 400/401/403 | 4xx `WebClientResponseException` | Do not retry indefinitely; never log credentials |
| 404 | Default error response | Map to "not found" only if contract defines it |
| 429/503 | Retryable status in some APIs | Bounded retries, backoff/jitter, honor `Retry-After` if feasible |
| DNS/TCP/TLS | `WebClientRequestException` or I/O cause | Classify cause; never treat as HTTP 500 |
| Malformed response JSON | Codec/decoder exception | Upstream data error; never fake success |
| `Mono.timeout` | Reactive chain timeout | Stop per SLA; mark outcome unknown if side-effecting |
| Caller cancel | Subscription receives cancel | Clean up connections/resources; never assume server rollback |

### 12.1. Retrying a GET with strict limits

The example below retries **only** HTTP 429 or 503, at most twice, with exponential backoff and jitter. It does not retry JSON parse errors, 400, 401, or unclassified TLS/transport failures:

~~~java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;
import org.springframework.web.reactive.function.client.WebClientResponseException;

Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .bodyToMono(StockDto.class)
        .timeout(Duration.ofSeconds(2))     // At most 2s per attempt.
        .retryWhen(Retry.backoff(2, Duration.ofMillis(150))
                .maxBackoff(Duration.ofSeconds(1))
                .jitter(0.5)
                .filter(error -> {
                    if (error instanceof WebClientResponseException ex) {
                        int status = ex.getStatusCode().value();
                        return status == 429 || status == 503;
                    }
                    return false;
                }))
        .timeout(Duration.ofSeconds(4));    // Entire pipeline including backoff.
~~~

`Retry.backoff(2, ...)` allows **at most 2 retries after the initial attempt**, i.e., up to 3 attempts total. Placing `timeout` **before** retry applies to each resubscription; placing `timeout` after retry caps the entire chain up to that point. When the budget expires, the chain errors and cancels upstream. On APIs returning `Retry-After`, honor that header within an explicit cap and deadline; this snippet omits full header parsing.

**Never extend this filter casually to POST.** Timeouts or socket resets after the server commits leave the outcome undetermined. If reservation/payment APIs support `Idempotency-Key`, reuse **the exact same key** across attempts of the same operation and retry strictly per server contract. Otherwise, reconcile before creating a new request.

### 12.2. `onStatus` for custom error contracts

~~~java
Mono<StockDto> stock = webClient.get()
        .uri("/api/stocks/{sku}", sku)
        .retrieve()
        .onStatus(
                status -> status.value() == 404,
                response -> Mono.error(
                        new StockNotFoundException(sku)))
        .bodyToMono(StockDto.class);
~~~

`StockNotFoundException` is an application business exception. `onStatus` maps errors where status context exists, rather than swallowing all exceptions into `Mono.empty()`. Avoid building fallback values like "stock = 0" on 503 or timeouts when downstream business decisions require truthful error states.

## 13. Queues and call limits: never let the event loop mask overload

Suppose the inventory service receives an average of **200 requests/second**. By Little's Law at steady state:

\[
L \approx \lambda W
\]

| Mean latency | Throughput | Mean in-flight requests |
| --- | ---: | ---: |
| 100 ms | 200/s | 20 |
| 500 ms | 200/s | 100 |
| 2 seconds | 200/s | 400 |

With non-blocking WebClient, 400 in-flight requests may not occupy 400 caller threads; yet they still consume connections/streams, pending acquires, buffers, heap, and upstream quotas. If in-flight requests grow unbounded, non-blocking I/O **does not prevent** saturation or cascading failure.

### `flatMap(..., concurrency)` caps fan-out per pipeline

~~~java
Flux<StockDto> allStock = Flux.fromIterable(skus)
        .flatMap(sku -> webClient.get()
                .uri("/api/stocks/{sku}", sku)
                .retrieve()
                .bodyToMono(StockDto.class), 16);
~~~

This subscribes to at most roughly 16 inner publishers simultaneously **within this single Flux chain**. If 50 concurrent controller calls run 50 similar pipelines, the limit of 16 does not cap total app requests to inventory at 16. For a **dependency-wide quota**, enforce a shared admission control or bulkhead across callers (never blocking the event loop on `Semaphore.acquire()`), with bounded pending queues and wait timeouts.

The HTTP connection pool limit **differs** from the logical in-flight limit. Over HTTP/2, many streams share one connection; over HTTP/1.1, sockets track concurrent requests more closely. Regardless of protocol, excessive pending publishers still consume memory and raise latency.

### Controlling batches and total bytes

If an endpoint receives 100,000 SKUs and runs `flatMap` for 100,000 GETs, even concurrency 16 keeps work running for a long time and complicates shutdown and cancellation. Bound batch sizes, paginate, enforce per-user quotas, and cap operation lifetimes. For streaming data, combine backpressure **with** caps on concurrent open streams.

## 14. Context propagation and observing the event loop

As reactive signals cross event loops, `boundedElastic`, and worker schedulers, **the active thread can change**. Custom `ThreadLocal` variables from legacy servlet code do not automatically follow callbacks. Use tracing/context propagation supported by Spring and Reactor; for small, simple metadata, `Reactor Context` cleanly represents subscription-scoped state.

### 14.1. Propagating correlation IDs via Reactor Context

~~~java
import reactor.core.publisher.Mono;
import reactor.util.context.Context;

Mono<StockDto> call = Mono.deferContextual(contextView -> {
    String correlationId =
            contextView.getOrDefault("correlationId", "not-provided");

    return webClient.get()
            .uri("/api/stocks/{sku}", sku)
            .header("X-Correlation-ID", correlationId)
            .retrieve()
            .bodyToMono(StockDto.class);
}).contextWrite(Context.of("correlationId", "trace-order-682"));
~~~

This snippet assumes `webClient` and `sku` exist. In production, read correlation IDs from a trusted request/tracing context rather than constants. Reactor Context is **per-subscription** data, not a store for global mutable current-user tokens. For identity/credentials, integrate Spring Security reactive context or your chosen auth mechanism so tokens never leak across users.

### 14.2. What should be measured?

| Metric / signal | Meaning | Why separate? |
| --- | --- | --- |
| End-to-end p50/p95/p99 latency | Time experienced by the caller | Includes pool queue, all attempts, backoff, and decoding |
| HTTP attempt duration | Network/upstream latency | Excludes multi-attempt backoff |
| Event-loop lag and thread dumps | Detects blocked callbacks/threads | Low CPU does not prove a healthy event loop |
| Pool active/idle/pending connections | Detects pending acquire and transport saturation | Not identical to logical request counts |
| In-flight requests per dependency | Detects uncontrolled fan-out | Pool limits do not replace bulkheads |
| Retry count and final outcome | Detects retry storms | A 503 after 3 attempts is still one final failure |
| `boundedElastic` active/queued | Detects blocking-offload saturation | Offloading does not create infinite capacity |
| HTTP 429/5xx, timeouts, TLS failures | Distinguishes upstream, network, and protocol errors | Never lump everything into "HTTP 500" |
| Memory/direct buffers, payload sizes | Detects buffering or `DataBuffer` leaks | Streaming still requires resource ownership |

Use Micrometer/Observability, Reactor Netty metrics, thread dumps/JFR, and APM to monitor. When automatic tracing is active, avoid adding duplicate manual spans/metrics. Tag metrics with **dependency name, route template, method, and status/error class**—never raw SKUs, tokens, full URL queries, or sensitive bodies.

### 14.3. Detecting event-loop blocking

- Thread dumps showing `reactor-http-nio-*` stuck in `Thread.sleep`, JDBC, lock waits, or file I/O.
- `IllegalStateException` logs reading `block()/blockFirst()/blockLast() are blocking ...`, flagging Reactor blocking APIs on `NonBlocking` threads.
- Event-loop lag metrics climbing even while upstream responses return quickly.
- **BlockHound** can detect many blocking calls on non-blocking threads in tests; support varies across JDK/Reactor versions and APIs, and it never replaces integration/load tests.
- `Schedulers.isInNonBlockingThread()` helps **diagnose** in tests—not as an excuse to blindly bounce every call to another thread.

**Never disable blocking detection just to silence exceptions.** Locate the blocking call and replace it with an async API or isolate it onto bounded `boundedElastic` with explicit quotas.

## 15. Testing HTTP and testing thread blocking

Pure unit tests for reactive services can use `StepVerifier` to assert `onNext`, `onComplete`, `onError`, and cancellation **without calling `block()` in production code**. For HTTP, use a socket-backed mock server to simulate slow responses, error statuses, and connection resets.

### 15.1. WebClient + MockWebServer + StepVerifier example

The snippet below uses **OkHttp 4.x** `MockWebServer` conventions (`okhttp3.mockwebserver`). On OkHttp 5.x, match the corresponding artifact/package:

~~~java
import okhttp3.mockwebserver.MockResponse;
import okhttp3.mockwebserver.MockWebServer;
import org.junit.jupiter.api.Test;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class WebClientStockTest {
    record StockDto(String sku, int available) {}

    @Test
    void decodesStockWithoutBlockingServiceCode() throws Exception {
        MockWebServer server = new MockWebServer();
        server.enqueue(new MockResponse()
                .setResponseCode(200)
                .setHeader("Content-Type", "application/json")
                .setBody("{\"sku\":\"SKU-42\",\"available\":7}"));
        server.start();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl(server.url("/").toString())
                    .build();

            Mono<StockDto> result = client.get()
                    .uri("/api/stocks/{sku}", "SKU-42")
                    .retrieve()
                    .bodyToMono(StockDto.class);

            StepVerifier.create(result)
                    .assertNext(stock -> {
                        assertEquals("SKU-42", stock.sku());
                        assertEquals(7, stock.available());
                    })
                    .verifyComplete();

            assertEquals("/api/stocks/SKU-42",
                    server.takeRequest().getPath());
        } finally {
            server.shutdown();
        }
    }
}
~~~

`StepVerifier` comes from `reactor-test`. Spring WebFlux, a Jackson converter, JUnit 5, and compatible `MockWebServer` are needed on the classpath. This test verifies HTTP/JSON mapping and signals, **not the absence of event-loop blocking across all paths**. Pair with fault tests, thread monitoring, and load testing.

### 15.2. Testing Reactor's ban on blocking on NonBlocking schedulers

~~~java
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;
import reactor.test.StepVerifier;

class BlockingDetectionTest {
    @Test
    void blockOnParallelThreadIsRejected() {
        Mono<String> bad = Mono.fromCallable(
                () -> Mono.just("data").block())
                .subscribeOn(Schedulers.parallel());

        StepVerifier.create(bad)
                .expectError(IllegalStateException.class)
                .verify();
    }
}
~~~

This is an **intentional negative test** showing the safety guard. Never put this pattern in real services. When running tests with custom schedulers, verify whether the test thread carries the `NonBlocking` marker.

### 15.3. Network and load test matrix

| Test case | How to simulate | Expectation |
| --- | --- | --- |
| GET 200 JSON | Mock HTTP server returns DTO | `Mono<StockDto>` emits exact value and completes |
| GET 204 | Bodyless response | Empty handled per contract; no fabricated DTO |
| HTTP 401/403 | Invalid token/permission | Classified accurately; Bearer token never logged |
| HTTP 429/503 | Server returns transient error | Bounded retries, backoff, and chain deadline |
| DNS/TCP/TLS failure | Test server/proxy/TLS setup | `WebClientRequestException` or matching transport cause |
| Slow server | Delay 2–5 seconds | Timeout fires on budget without holding event loop via `block()` |
| Connect/pool saturation | Tiny pool, many calls | Pending acquire bounded; no runaway queue |
| Blocking JDBC inside `map` | Test dependency sleeping 1s | Lag detected; fixed via reactive driver or `boundedElastic` |
| `boundedElastic` full | Blocking load exceeds quota | Queuing/rejections and admission control verified |
| Client disconnect/cancel | Cancel subscription mid-call | Upstream cancelled/cleaned up where supported |
| POST lost response | Server commits then resets socket | No duplicate transaction retry when outcome undetermined |
| Oversized response | Payload exceeds codec cap | Bounded failure; body not buffered endlessly |
| NDJSON streaming | Server emits objects slowly | Consumer processes incrementally without unwanted collection |
| Event loop and CPU callbacks | Heavy parse/encode | Lag diagnosed and offloaded to scheduler if needed |

For testing Reactor time-based operators, `StepVerifier.withVirtualTime(...)` works when the source and scheduler support virtual time. Yet **virtual time cannot simulate real TCP/TLS**; never substitute it for integration tests verifying pool or transport timeouts.

## 16. Anti-patterns and fixes

| Anti-pattern | Consequence | Fix |
| --- | --- | --- |
| `.block()` directly in a WebFlux controller | Throws `IllegalStateException` or pins workers | Return `Mono`/`Flux` |
| `.block()` inside `map` | Blocks signal thread; risks deadlock/starvation | Use `flatMap` with a Publisher |
| `Mono.just(jdbcCall())` | JDBC runs eagerly before any scheduler switch | `Mono.fromCallable(...).subscribeOn(boundedElastic())` |
| Synchronous JDBC inside `doOnNext` | Pins I/O thread when running on event loop | Reactive DB/SDK or quota-bounded `boundedElastic` |
| Manual `subscribe()` in controller then returning | Detaches errors/cancellation from HTTP lifecycle | Return Publisher to framework |
| Using `Schedulers.parallel()` for blocking I/O | Reactor rejects blocking APIs; starves CPU pool | Use `boundedElastic` for legacy blocking |
| Wrapping every operator in `publishOn(boundedElastic())` | Adds context switches and masks bottlenecks | Isolate only truly blocking work |
| Unbounded `flatMap` across thousands of calls | Pending acquire, memory, and upstream overload | Pipeline concurrency + global bulkhead |
| Maximizing `maxConnections` when timeouts appear | Can amplify upstream 429/503 errors | Measure pool/upstream first; limit admission |
| `retry()` without filter/backoff/deadline | Retry storms and breached SLAs | `retryWhen` with max attempts, backoff/jitter, deadline |
| `onErrorResume(error -> Mono.empty())` for all errors | Turns 401/503 into "missing data" | Fall back only when contract permits |
| `bodyToMono(List.class)` on huge responses | Heap spikes; decoder hits limits | Paginate or stream properly |
| Logging full URLs/tokens/bodies in reactive debug logs | Exposes secrets and blows up cardinality | Route templates, redaction, structured tracing |
| Disposing shared event loops after a request | Breaks other calls sharing resources | Manage lifecycle at application scope |
| Treating `timeout` as server rollback | Can duplicate already-committed POSTs | Idempotency keys / reconciliation |

### Diagnostic playbook when p99 spikes

1. Check for `block()` exceptions and stack traces on `reactor-http-nio-*` threads.
2. Inspect event-loop lag; identify callbacks containing JDBC, file I/O, `sleep`, lock contention, or heavy CPU work.
3. Measure connection pool active/idle/pending counts, pending acquire timeouts, and upstream 429/503 rates.
4. Measure in-flight requests per dependency, inner subscriptions, and batch/fan-out sizes.
5. Check whether `boundedElastic` is full or queuing heavily; inspect JDBC/SDK resource pools.
6. Break down HTTP attempt latency, retry backoff, JSON decoding, and business processing time.
7. Fix blocking boundaries or quotas; re-run load tests under matching traffic and upstream latency to verify.

**Evidence-based diagnosis:** seeing a `block()` exception reveals at least one bug; eliminating the exception by moving work to `boundedElastic` does not prove throughput, deadlines, or backpressure are healthy.

## 17. Lab exercise: InventoryGateway under load without blocking the event loop

**Context:** an ordering service runs on Spring WebFlux; each order checks the Inventory API and Pricing API. A customer lookup step still uses traditional JDBC. Upstreams can slow down or return 429/503; when connections drop after a reservation POST, the system does not know whether the server committed.

**Goal:** implement an async flow without calling `block()` in controllers/pipelines while managing blocking dependencies, connection pools, timeouts, retries, cancellation, and business outcomes.

### Implementation requirements

1. **Shared WebClients:** create `inventoryClient` and `pricingClient` with fixed base URLs and full TLS verification; configure connectors and pools per upstream. Never store global access tokens in a mutable field.
2. **Reactive controller:** return `Mono<OrderCheckResult>` rather than blocking. Never call `subscribe()` manually inside the controller.
3. **Two HTTP APIs:** use `Mono.zip` when independent or `flatMap` when dependent; attach URI query/path params, `Accept`, Authorization, and correlation IDs per request.
4. **Legacy JDBC:** wrap with `Mono.fromCallable(() -> blockingRepository...)` and `subscribeOn(Schedulers.boundedElastic())`, or switch to a reactive repository if available.
5. **Concurrency caps:** bound inner subscriptions in batches; add a **shared bulkhead/quota** for Inventory API across all callers.
6. **Timeouts:** separate pending acquire, connect, HTTP response, `Mono.timeout`, and overall deadline across retries; document budgets per layer.
7. **Retries:** retry only contract-permitted transient errors with max attempts, backoff, jitter, and total time caps. For reservation POSTs, preserve idempotency keys or reconcile.
8. **Responses:** classify 2xx, 204, 4xx, 429/503, malformed JSON, network timeouts, and cancellations. Never return `onErrorReturn` with "stock = 0" for unexplained errors.
9. **Observability:** measure end-to-end p95/p99, event-loop lag, pool pending, `boundedElastic` saturation, retry attempts, and error classes; never log tokens or sensitive bodies.
10. **Testing:** use `StepVerifier` and a mock HTTP server to simulate responses/faults; write a test deliberately placing blocking JDBC inside `map` to demonstrate its harm, then fix it.

### Architecture hint

~~~mermaid
flowchart TD
    A["WebFlux OrderController"] --> B["OrderCheckService returning Mono"]
    B --> C["Non-blocking Inventory WebClient"]
    B --> D["Non-blocking Pricing WebClient"]
    B --> E["Mono.fromCallable legacy JDBC"]
    E --> F["Quota-bounded boundedElastic"]
    C --> G["Inventory pool/timeout/metrics"]
    D --> H["Pricing pool/timeout/metrics"]
    G --> I["Inventory API"]
    H --> J["Pricing API"]
    C --> K["zip/flatMap, validation, retry/deadline"]
    D --> K
    F --> K
    K --> L["Mono<OrderCheckResult> to Controller"]
~~~

Starter snippet:

~~~java
public Mono<OrderCheckResult> check(String sku, String customerId) {
    Mono<StockDto> stock = inventoryClient.get()
            .uri("/api/stocks/{sku}", sku)
            .retrieve()
            .bodyToMono(StockDto.class);

    Mono<CustomerRecord> customer = Mono.fromCallable(
                    () -> blockingCustomerRepository.findById(customerId))
            .subscribeOn(Schedulers.boundedElastic());

    return Mono.zip(stock, customer)
            .map(pair -> validateAndCombine(
                    pair.getT1(), pair.getT2()))
            .timeout(Duration.ofSeconds(3));
}
~~~

This starter omits Pricing API, retries, quotas, and error mapping—implement those yourself. `validateAndCombine` must be fast and non-blocking; `OrderCheckResult` and `CustomerRecord` are application types. The **3-second deadline** bounds only the current `Mono` chain and does not cancel requests spawned outside the subscription or non-cancellable database work.

### Measurement table

| Scenario | Event-loop lag | In-flight requests | Pool pending | boundedElastic active/queued | End-to-end p95 | Result |
| --- | ---: | ---: | ---: | ---: | ---: | --- |
| API responds in 50 ms | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |
| API delayed 2 seconds | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |
| Blocking JDBC misused in `map` | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |
| JDBC offloaded to `boundedElastic` | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |
| Saturated pool | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |
| HTTP 503 with retries | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |
| POST commits then response lost | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(measure)* | *(fill)* |

Evaluate more than raw throughput. High throughput paired with unbounded queues, climbing p99, retry storms, or duplicate reservations **is not** a reliable design.

## 18. Self-check questions

1. Does `Mono<StockDto>` mean `StockDto` has already been fetched? When does a normal WebClient request start?
2. What does `Mono.block()` do, and what happens on threads marked `NonBlocking`?
3. Why can a method that never calls `block()` still stall the event loop if it calls JDBC inside `map`?
4. Why do `reactor-http-nio-*` threads frequently appear in stack traces of blocking bugs?
5. How does `Mono.fromCallable(() -> blockingApi())` differ from `Mono.just(blockingApi())` in execution timing?
6. At which scheduling boundary does `subscribeOn(boundedElastic())` differ from `publishOn(boundedElastic())`?
7. Does moving an entire pipeline onto `boundedElastic` make JDBC I/O non-blocking?
8. Why is `Schedulers.parallel()` inappropriate for synchronous database calls?
9. Does `flatMap(this::callApi, 16)` guarantee at most 16 total API requests across **all concurrent controller requests**?
10. Does a 40-connection pool mean every logical request finishes within 40 slots?
11. What distinguishes `pendingAcquireTimeout`, TCP connect timeout, Reactor Netty `responseTimeout`, and `Mono.timeout`?
12. If `timeout` is placed **before** `retryWhen`, does each attempt get its own budget? How do you enforce an overall deadline?
13. When using `Mono.zip` and one source completes empty, do you receive a tuple containing `null` by default?
14. Why does calling `subscribe()` manually in a controller detach errors and cancellation from the HTTP response?
15. If a response returns HTTP 200 with malformed JSON, how do HTTP latency metrics and business outcomes diverge?
16. When a caller cancels a POST after the server wrote data, can you assume the server rolled back?
17. Why does `maxInMemorySize` not replace streaming policies and total-byte limits across all body types?
18. Which `ThreadLocal` problem does Reactor Context solve when pipelines switch schedulers?
19. Can `StepVerifier` tests prove real socket reuse or TLS handshakes? What additional tests are needed?
20. If you removed every `block()` call yet event-loop lag still climbs, what three groups of causes should you measure next?

## 19. Official references

- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html): reactive API, connectors, and HTTP request/response model.
- [Spring Framework — Synchronous Use](https://docs.spring.io/spring-framework/reference/6.2/web/webflux-webclient/client-synchronous.html): `block()` at synchronous boundaries and composing multiple calls before blocking.
- [Spring Framework — WebFlux Threading Model](https://docs.spring.io/spring-framework/reference/web/webflux/new-framework.html): event-loop threads, Reactor Netty, and client/server resource sharing.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring/reference/7.0/web/webflux-webclient/client-builder.html): `ClientHttpConnector`, custom Reactor Netty transport, and context-scoped resource management.
- [Project Reactor — Threading and Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html): `parallel`, `single`, `boundedElastic`, and blocking bans on `NonBlocking` threads.
- [Project Reactor — How Do I Wrap a Synchronous, Blocking Call?](https://projectreactor.io/docs/core/release/reference/faq.html): `fromCallable(...)` and `subscribeOn(Schedulers.boundedElastic())`.
- [Reactor Netty — HTTP Client Reference](https://projectreactor.io/docs/netty/release/reference/http-client.html): connection pools, pending acquire, response timeout, and transport settings.

**Conclusion:** WebClient provides the **capability** for non-blocking HTTP calls, yet actual efficiency depends on **the entire reactive pipeline**. Calling `block()` on an event loop may be rejected by Reactor; other blocking APIs silently stall threads without throwing. Keep HTTP calls as `Mono`/`Flux`, compose via `flatMap`/`zip`, isolate unavoidable blocking sources onto bounded `boundedElastic`, and govern connection pools, retries, timeouts, deadlines, backpressure, and observability. The ultimate goal is not merely avoiding exceptions—it is maintaining low latency and correctness when upstreams slow down or networks misbehave.
