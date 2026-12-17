# flatMap, concatMap, and Concurrency Limits in Reactor

An application needs to synchronize inventory for 10,000 products over HTTP. Calling each product sequentially can take far too long; firing all 10,000 requests simultaneously can overwhelm the connection pool, memory, and upstream service. In **Project Reactor**, two very common operators are **flatMap** and **concatMap**, yet they carry distinct semantics for **active inner publishers, output ordering, and backpressure**. Choosing the wrong operator or omitting the concurrency limit can turn a small integration into thousands of HTTP attempts waiting for connections.

This lesson belongs to the **Concurrency and Load** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. In line with module goals, we design reliable HTTP clients for service integration—from URIs, headers, methods, and responses to authentication, timeouts, retries, connection management, observability, and testing abnormal network conditions. Here the focus is **flatMap, concatMap, and concurrency limits in Reactor**, particularly when orchestrating **Spring WebClient**.

After this lesson, you will be able to:

1. Explain **Publisher, Subscriber, subscribe, and demand**, and why a WebClient Mono normally starts a network request only upon subscription.
2. Distinguish **map**, **flatMap**, **concatMap**, and **flatMapSequential**, and recognize when output ordering is a business requirement.
3. Use **flatMap(mapper, concurrency)** to bound concurrent inner publishers within a pipeline.
4. Understand **prefetch, backpressure, and buffering**, and why concurrency is not requests/second, socket count, or a RAM ceiling.
5. Coordinate Reactor operators with **WebClient connection pools**, HTTP/1.1, HTTP/2, rate limiters, and bulkheads.
6. Configure safe timeouts, retries, and cancellation without causing retry storms or repeating POST side effects.
7. Handle per-item errors without losing HTTP status and network failure classification.
8. Write JUnit/Reactor tests and socket-based integration tests proving concurrency bounds, output ordering, request counts, and cleanup.

> **Version scope:** Examples use Java 17+, Reactor Core 3.5/3.6, and Spring Framework 6.x with WebClient/Reactor Netty. Specific overloads, default prefetch/concurrency values, and metrics may vary across versions; verify against the JavaDocs of your actual dependencies. Limits such as 4, 8, and 16 in examples are illustrative, not production tuning recommendations.

## 1. Reactor orchestrates publishers, not "one thread per request"

**Flux** emits 0 to many elements, while **Mono** emits 0 or 1 element. A pipeline declared with Reactor operators is normally **lazy**: no significant work occurs until a subscriber subscribes, apart from accidental side effects executed eagerly while constructing the pipeline.

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<Integer> numbers = Flux.just(1, 2, 3);
Flux<Integer> doubled = numbers.map(n -> n * 2);

Mono<String> product = webClient.get()
        .uri("/v1/products/{id}", "SKU-42")
        .retrieve()
        .bodyToMono(String.class);

// Declaring a publisher does not mean an HTTP request was sent.
// Only when a subscriber subscribes is the pipeline triggered.
~~~

In Spring WebClient, a **Mono** representing an HTTP exchange is typically a **cold publisher**: each subscription can trigger a new HTTP request. If a Mono is subscribed twice without intentional sharing or caching, never assume only one HTTP attempt occurred.

### 1.1. map vs. flatMap

~~~java
Flux<String> ids = Flux.just("A", "B", "C");

Flux<Mono<ProductDto>> nested = ids.map(id ->
        webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class));

Flux<ProductDto> flattened = ids.flatMap(id ->
        webClient.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class));
~~~

**map** transforms each ID into a **Mono<ProductDto>**, yielding **Flux<Mono<ProductDto>>** without subscribing to the inner Monos. **flatMap** accepts a mapper returning a Publisher, subscribes to the inner publishers, merges their signals, and produces **Flux<ProductDto>**.

When the mapper returns a WebClient **Mono**, each inner subscription typically corresponds to one logical HTTP request. When the mapper returns a streaming **Flux**, a single inner subscription can stay alive long-term and emit thousands of items. Thus, **concurrency is counted by inner publishers**, not output items.

### 1.2. Do not equate concurrency with parallelism

Key concepts:

| Concept | Meaning | Example |
| --- | --- | --- |
| **Concurrency** | Multiple tasks existing/progressing over overlapping time intervals. | Eight HTTP exchanges waiting on I/O. |
| **Parallelism** | Multiple tasks actively executing across multiple CPU resources simultaneously. | Decoding multiple CPU-bound chunks across threads. |
| **Non-blocking I/O** | Threads do not block waiting on each network operation. | Reactor Netty handles many connections via event loops. |
| **Backpressure** | Subscriber signals demand upstream to limit emitted items. | Downstream requests a controlled batch of items. |
| **Rate limiting** | Limits how many requests may start over time. | API key capped at 100 requests/second. |
| **Connection pooling** | Manages and reuses sockets/HTTP connections. | Pool capped at 32 TCP connections per remote endpoint. |

**flatMap(concurrency=8)** does not spawn eight threads. With WebClient/Reactor Netty, many requests share a small set of event-loop threads. Conversely, **parallel()** and CPU-bound schedulers serve a different purpose and do not replace HTTP request concurrency limits.

### 1.3. One source and multiple inner subscriptions

~~~mermaid
flowchart TD
    A["Flux IDs: A, B, C, D"] --> B["flatMap mapper"]
    B --> C["Mono GET A"]
    B --> D["Mono GET B"]
    B --> E["Mono GET C"]
    C --> F["Merge completed results"]
    D --> F
    E --> F
    F --> G["Flux ProductDto"]
~~~

This diagram shows the concept; with **concurrency=2**, flatMap maintains at most two active inner subscriptions from this mapper at any moment. When one inner finishes, the operator can subscribe to the next. Actual concurrency also depends on source availability, downstream demand, and per-publisher completion times.

## 2. flatMap: eager subscription and potentially out-of-order emissions

An essential overload is:

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> fetchProduct(id),
        8);
~~~

Here:

- **ids** is an application-provided `Flux<String>`.
- **fetchProduct(id)** returns **Mono<ProductDto>** (e.g., WebClient GET).
- **8** is the **maximum number of concurrently subscribed inner publishers** within this operator.
- When one Mono finishes, flatMap can start the next Mono without waiting for other Monos.
- **Results are emitted as inner publishers complete**, not necessarily in input ID order.

### 2.1. Given the same IDs, completion order can vary

Suppose:

~~~text
Input IDs: A, B, C

Server latencies:
  A: 300 ms
  B:  50 ms
  C: 120 ms

flatMap(..., 3):
  time 0ms: subscribe A, B, C
  time 50ms:  emit B
  time 120ms: emit C
  time 300ms: emit A

Completion-ordered output: B, C, A
~~~

This is valid behavior. If business logic only needs the set of ProductDtos for later aggregation, reordering may be harmless. If data must be applied sequentially—such as **version updates 1 → 2 → 3**—flatMap does not preserve order and can overwrite newer state with stale data.

### 2.2. WebClient example with an explicit limit

~~~java
import java.time.Duration;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClient;

public final class CatalogBatchClient {
    private final WebClient client;

    public CatalogBatchClient(WebClient client) {
        this.client = client;
    }

    public Flux<ProductDto> fetchMany(Flux<String> ids) {
        return ids.flatMap(
                id -> client.get()
                        .uri("/v1/products/{id}", id)
                        .retrieve()
                        .bodyToMono(ProductDto.class)
                        .timeout(Duration.ofSeconds(3)),
                8);
    }
}
~~~

**ProductDto** is an application domain DTO. This example runs at most eight **concurrent inner subscriptions within a single subscription to fetchMany**. It **does not limit requests across other pipelines** sharing the same WebClient.

If 20 workflows invoke **fetchMany** concurrently, each with concurrency=8, total HTTP operations can approach **20 × 8 = 160**. To enforce a shared limit across the whole application/upstream, add a **shared bulkhead/semaphore or admission control** alongside operator settings.

### 2.3. Choosing concurrency by request type

| Operation type | Concurrency considerations | Constraints to measure |
| --- | --- | --- |
| Small JSON metadata GET | Can be higher with matching pool/quota. | P95/P99 latency, rate limit, decode memory. |
| Large file / streaming GET | Usually needs a lower dedicated cap. | Socket/stream age, bandwidth, disk, memory. |
| Payment POST | Must respect transaction/API quotas. | Idempotency, per-entity serialization, unknown timeout outcomes. |
| Per-entity event updates | Consider concatMap per key. | Ordering and version consistency. |
| Multiple independent entities | Can process in parallel across groups. | Preserve ordering within each entity. |

Never assume **higher concurrency always yields higher throughput**. Once the server hits saturation, extra requests only increase pending queues, latency, 429/503 responses, and retries.

### 2.4. When inner Flux streams never complete

~~~java
Flux<EventDto> events = tenantIds.flatMap(
        tenantId -> streamEventsFromTenant(tenantId),
        4);
~~~

If each **streamEventsFromTenant** is an infinite SSE stream, the first four inner publishers can occupy all four slots forever. Remaining tenants **will never be subscribed** unless an active stream terminates or is cancelled. This is not a Reactor bug: the operator is enforcing the requested concurrency limit.

Remedies include **partitioning streams, managing subscriptions explicitly, bounding stream lifetimes, or changing the streaming topology**, rather than raising concurrency indefinitely. An infinite stream must also never be fed into **collectList()**, which never completes and accumulates unbounded data.

## 3. concatMap: one inner Publisher at a time, preserving output order

**concatMap** subscribes to the next inner Publisher **only after the current inner completes**, making it suited when both execution and output must follow source order.

~~~java
Flux<ProductDto> products = ids.concatMap(
        id -> fetchProduct(id));
~~~

Compared with flatMap:

~~~text
Input IDs: A, B, C
Latencies: A=300ms; B=50ms; C=120ms

concatMap:
  0–300ms:    request A
  300–350ms:  request B
  350–470ms:  request C
Output: A, B, C
~~~

### 3.1. "Sequential" scoped to a single inner subscription

concatMap guarantees:

1. Within a single subscription to the operator, the next inner is not subscribed before the previous inner completes per concatMap semantics.
2. Results are emitted in the order of inner publishers matching the source.
3. If an inner Flux emits multiple items, all of its items emit before moving to the next inner.

It **does not** guarantee that other downstream consumers in the app are sequential, nor that two separate subscriptions to the same pipeline won't run concurrently. When multiple instances process the same entity, concatMap in one JVM **is not a distributed lock**.

### 3.2. Example: ordered version updates

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

Flux<UpdateResult> results = changes
        .concatMap(change -> webClient.put()
                .uri("/v1/documents/{id}", change.documentId())
                .bodyValue(change)
                .retrieve()
                .bodyToMono(UpdateResult.class));
~~~

Here **changes** is an ordered Flux of updates to send, and **change.documentId()** comes from the domain record/class. concatMap ensures **the next PUT request is not started before the previous one finishes in this pipeline**. However:

- It does not turn write requests into an exactly-once transaction.
- A timeout after sending does not prove the server did not write.
- If the source contains updates for many independent documents, serializing the entire stream can be too slow.
- Add ETag/If-Match, idempotency, or version checks when required by the contract.

### 3.3. concatMap and head-of-line blocking

If request A takes 30 seconds, B and C must wait even if B/C would respond in milliseconds. This is application-level **head-of-line blocking**. Enforce per-attempt timeouts/overall deadlines, classify failures, and consider **grouping by key** to preserve required ordering without blocking independent entities.

With an infinite inner stream, concatMap will never subscribe to subsequent inners. Ordered pipelines must define clear **termination conditions for each inner**.

### 3.4. concatMap has no concurrency > 1 in the same sense

Configuring something like **concatMap(concurrency=8)** as in flatMap makes no sense, because concatMap's purpose is subscribing to one inner at a time to preserve order and sequential execution. Some concatMap overloads accept **prefetch** or error-delay modes; **prefetch is not concurrency**. When you need concurrent execution with source-ordered output, look at **flatMapSequential**.

## 4. Comparing map, flatMap, concatMap, flatMapSequential, and switchMap

| Operator | What does mapper return? | Concurrent inners | Output order | Best fit |
| --- | --- | --- | --- | --- |
| **map** | Plain value, no inner Publisher subscription. | Not an inner merge. | Source order. | Synchronous, pure DTO transformations. |
| **flatMap** | Publisher. | Multiple, optionally bounded by concurrency. | Emission order, may reorder. | Independent GETs, HTTP fan-out. |
| **concatMap** | Publisher. | Sequential, one inner after another. | Preserves strict order. | Ordered updates, sequential side effects. |
| **flatMapSequential** | Publisher. | Multiple inners concurrently. | Emits in source order. | Higher throughput than concatMap with ordered output. |
| **switchMap** | Publisher. | Switches to latest inner and cancels previous. | Favors newest source item. | Search suggestions as user types continuously. |

### 4.1. flatMapSequential: start in parallel, emit sequentially

~~~java
Flux<ProductDto> ordered = ids.flatMapSequential(
        id -> fetchProduct(id),
        8);
~~~

**flatMapSequential** subscribes to multiple inners like flatMap, yet **buffers results from early-completing inners** so emissions follow source order. If A is slow while B and C finish quickly, B and C are held until A emits.

This introduces a clear trade-off:

- Multiple HTTP operations run concurrently.
- Output maintains source order.
- **Buffer memory and latency for later-ordered results** can increase.
- A long/infinite inner Flux at the front can stall subsequent items for a long time.

Thus, **flatMapSequential is not a "free ordered flatMap"**. It trades memory and buffering latency for ordering.

### 4.2. switchMap cancels old work, unsuitable for every API

Changing search inputs A → AB → ABC can use **switchMap** to discard stale responses. However, **cancellation does not guarantee the upstream never received the request or never executed side effects**. Never use switchMap to "auto-cancel" payment or order-creation POSTs lacking an explicit business contract.

### 4.3. Choosing the right operator

~~~mermaid
flowchart TD
    A["Multiple items requiring HTTP calls?"] --> B{"Must execute strictly in order?"}
    B -->|"No"| C["flatMap with bounded concurrency"]
    B -->|"Yes"| D{"Can call concurrently if emitted in order?"}
    D -->|"Yes"| E["flatMapSequential, watch buffering"]
    D -->|"No"| F["Sequential concatMap"]
    A --> G{"Pure data transform without Publisher?"}
    G -->|"Yes"| H["map"]
~~~

Choose the operator based on **business contract, data characteristics, response sizes, and upstream capacity**—not because flatMap looked "faster" in a trivial micro-benchmark.

## 5. What does flatMap concurrency actually limit?

Example:

~~~java
Flux<ProductDto> result = Flux.fromIterable(productIds)
        .flatMap(id -> fetchProduct(id), 8);
~~~

**8** means flatMap keeps at most eight inner publishers concurrently subscribed for **that subscription**. When the mapper returns a cold WebClient **Mono<ProductDto>**, this generally bounds concurrent logical HTTP operations within **one pipeline**.

However, it is **not**:

- A **JVM-wide** limit if multiple pipelines run concurrently.
- A **cluster-wide** limit across multiple instances.
- A limit on **HTTP requests/second** or API key quotas.
- A limit on Reactor Netty **TCP connections**.
- A limit on **buffered bytes** across codecs or Flux queues.
- A guarantee of **exactly eight network requests at all times**; an item might yield `Mono.empty()` or a cache hit.
- A guarantee that one inner subscription produces only one network attempt when retries, redirects, or filters exist.

### 5.1. When is a concurrency slot released?

Suppose the mapper returns **Mono<ProductDto>** and a request receives HTTP 200. The inner may still be reading or decoding the body; the concurrency slot is replaced only when the publisher completes (or is cancelled on its execution path). A continuously streaming inner **Flux** can hold a slot for a long time.

Combine with:

- **Overall/per-attempt timeouts** for stalled requests.
- Proper **body consumption/cancellation**.
- **Shared bulkheads** to bound concurrency across pipelines.
- Appropriately sized **connection pools** and pending acquire limits.

### 5.2. maxConcurrency and maxConnections belong to different layers

~~~text
flatMap(..., concurrency=8)
  -> Up to 8 in-flight inner HTTP operations in this pipeline.

ConnectionProvider.maxConnections(4)
  -> Physical connection cap per remote endpoint/pool.

Result:
  In simple HTTP/1.1, 4 requests are served on sockets while
  4 requests wait on the pool.
~~~

With **HTTP/2**, multiple streams can share a single TCP connection, so 4 connections do not mean 4 requests. Regardless of protocol, a **pending acquisition timeout** is a local resource contention failure, not an upstream HTTP 503.

### 5.3. An easily forgotten multiplication

~~~text
Server instances:                    6
Batch pipelines per instance:        5
flatMap concurrency per pipeline:    8

Simple upper bound on inner subscriptions:
  6 × 5 × 8 = 240
~~~

This is not a socket or RPS formula, yet it demonstrates why **flatMap(..., 8)** alone cannot serve as a global policy. If the upstream handles only 50 concurrent operations, enforce **cluster-wide admission control** or partition quotas to match scale.

## 6. Backpressure and prefetch: two distinct parameters

Under **Reactive Streams**, a Subscriber sends **request(n)** signals expressing demand for items. Reactor uses this demand to regulate data flow, while operators like flatMap manage multiple inner publishers and may **prefetch** items to sustain throughput.

### 6.1. flatMap(mapper, concurrency, prefetch)

~~~java
Flux<InventoryEvent> events = ids.flatMap(
        id -> fetchInventoryEvents(id),
        4,
        16);
~~~

In this example:

- **concurrency = 4** caps active inner subscriptions in the operator at four.
- **prefetch = 16** sets initial demand toward **each inner Publisher**, replenished according to Reactor's demand strategy.
- Prefetch **is not HTTP requests/second**, TCP connections, or a pipeline-wide heap cap.
- When the mapper returns a **Mono** emitting at most one item, prefetch matters far less than for multi-item inner **Flux** streams.
- Default prefetch/concurrency values on certain overloads can vary across Reactor versions; specify them explicitly when control matters.

The outer source may also be requested ahead by a batch so flatMap keeps inner slots fed. That does not mean queued IDs have already fired HTTP requests: **pulling an ID from the source** and **subscribing to a WebClient Mono** are separate events.

### 6.2. Visualizing intermediate queues

~~~mermaid
flowchart LR
    A["Outer Flux: product IDs"] --> B["flatMap concurrency=4"]
    B --> C["Inner Flux A"]
    B --> D["Inner Flux B"]
    B --> E["Inner Flux C"]
    B --> F["Inner Flux D"]
    C --> G["Merge queues / downstream demand"]
    D --> G
    E --> G
    F --> G
    G --> H["Downstream subscriber"]
~~~

If downstream consumes slower than producers emit, items sit inside operator, codec, or transport buffers/queues. Even a modest item count can occupy large memory if each item is a big JSON payload or DataBuffer.

### 6.3. Estimating buffering cost

An intuitive estimate:

\[
\text{buffered payload} \approx
\text{active inners}
\times \text{prefetch per inner}
\times \text{average item size}
\]

For example, four inner streams with prefetch 16 and 256 KiB items yield roughly **4 × 16 × 256 KiB = 16 MiB** of payload. This is not Reactor's total memory ceiling—it excludes object overhead, Netty buffers, decoders, other queues, and in-processing items. Occasional multi-MiB items amplify memory pressure further.

### 6.4. concatMap can prefetch the outer source while keeping HTTP sequential

**concatMap** keeps one inner active at a time, yet may prefetch outer items depending on overload/version. Buffering a few outer IDs **does not mean their inner WebClient Monos have been subscribed**.

If the source is infinite or outer items are huge, measure outer memory as well. concatMap avoids concurrent HTTP requests within **one subscription**, but does not automatically make an unbounded source safe.

### 6.5. Do not fix slow throughput with unbounded buffers

~~~java
Flux<InventoryEvent> events = source
        .onBackpressureBuffer()
        .flatMap(event -> sendToPartner(event), 8);
~~~

This is an **anti-pattern** if the producer outpaces downstream HTTP capacity. Unbounded buffers accumulate events, increase heap/GC pressure, and cause callers to process stale work. Consider instead:

1. A naturally backpressured source.
2. Bounded buffering with a contract-compliant overflow policy.
3. Durable queues when **zero event loss** across restarts is required.
4. Rate limiters and concurrency limits matching upstream quotas.
5. Drop/latest strategies only for data where loss is business-acceptable.

Never apply **onBackpressureDrop** to payments or mandatory events simply to cap memory. When data cannot be lost, use durable storage with checkpoints and replay.

### 6.6. limitRate differs from requests/second limits

Reactor **limitRate(n)** reshapes demand requested from upstream; it does not count requests per second against a wall clock. Even with `limitRate(10)`, a fast downstream can dispatch hundreds of HTTP requests/second. If an API key enforces 100 requests/second, use a real **rate limiter**.

Likewise, **delayElements** merely delays emissions; it does not coordinate quotas across multiple JVM instances or honor `Retry-After` from HTTP 429.

## 7. Coordinating flatMap concurrency with the WebClient connection pool

With WebClient backed by Reactor Netty, **ConnectionProvider** manages sockets and pending acquisition queues. Example:

~~~java
import java.time.Duration;
import io.netty.channel.ChannelOption;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.netty.http.client.HttpClient;
import reactor.netty.resources.ConnectionProvider;

@Configuration
public class CatalogHttpConfig {

    @Bean(name = "catalogConnectionProvider", destroyMethod = "dispose")
    ConnectionProvider catalogConnectionProvider() {
        return ConnectionProvider.builder("catalog-http")
                .maxConnections(16)
                .pendingAcquireMaxCount(32)
                .pendingAcquireTimeout(Duration.ofMillis(500))
                .maxIdleTime(Duration.ofSeconds(30))
                .build();
    }

    @Bean
    WebClient catalogWebClient(
            @org.springframework.beans.factory.annotation.Qualifier(
                    "catalogConnectionProvider")
            ConnectionProvider provider) {

        HttpClient transport = HttpClient.create(provider)
                .option(ChannelOption.CONNECT_TIMEOUT_MILLIS, 2_000)
                .responseTimeout(Duration.ofSeconds(5));

        return WebClient.builder()
                .baseUrl("https://api.example.com")
                .clientConnector(
                        new ReactorClientHttpConnector(transport))
                .build();
    }
}
~~~

Values **16 connections / 32 pending / 500 ms** are illustrative—never copy them blindly into production.

| Layer | Example setting | Responsibility |
| --- | --- | --- |
| flatMap | concurrency=8 | Caps inner subscriptions within a single pipeline. |
| ConnectionProvider | maxConnections=16 | Caps connections per pool/remote endpoint. |
| ConnectionProvider | pendingAcquireMaxCount=32 | Caps requests waiting for a connection. |
| ConnectionProvider | pendingAcquireTimeout=500ms | Max wait time to acquire a connection. |
| HttpClient | responseTimeout=5s | Protects transport response reads; does not replace overall deadline. |

If 50 pipelines run `flatMap(..., 8)` concurrently, a 16-connection pool still saturates. A pending acquisition timeout is a **local capacity failure**, not an upstream HTTP 503. Add a **shared bulkhead** or upstream admission controller when a global limit is required.

### 7.1. HTTP/2 changes the request-to-connection ratio

With HTTP/2, many streams multiplex over one TCP/TLS connection. Thus, **maxConnections=4 does not guarantee at most four concurrent HTTP requests**. Upstreams also impose API key quotas and stream limits.

Measure **in-flight HTTP operations, attempt counts, active connections, pending acquisitions, and negotiated protocol**. A proxy may accept HTTP/2 from the client while forwarding over HTTP/1.1 to the backend hop.

### 7.2. Response bodies affect slot hold time

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> client.get()
                .uri("/v1/products/{id}", id)
                .retrieve()
                .bodyToMono(ProductDto.class),
        8);
~~~

An inner Mono generally completes only after the response body is read and decoded, not as soon as HTTP 200 headers arrive. Downloading a large file or streaming endlessly holds the concurrency slot longer. With low-level response APIs, consume or clean up bodies per contract; never retain **ClientResponse/DataBuffer** beyond its valid lifecycle.

### 7.3. Codec buffer limits do not cap total streaming memory

~~~java
WebClient client = WebClient.builder()
        .clientConnector(new ReactorClientHttpConnector(transport))
        .codecs(configurer -> configurer.defaultCodecs()
                .maxInMemorySize(256 * 1024))
        .build();
~~~

**maxInMemorySize** bounds buffering codecs per contract, **not total bytes across all streaming Flux operations**. For large files, bound concurrent downloads, byte/disk limits, body progress timeouts, and `DataBuffer` lifecycles.

## 8. Error handling in flatMap: fail-fast vs. per-item outcomes

By default, this pipeline fails fast if any inner Publisher emits `onError`:

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> fetchProduct(id),
        8);
~~~

An HTTP 404, 429, 503, or body read failure for one ID can **error the entire Flux**, cancelling other active inners. Some inners may already have written HTTP bytes before cancellation and still be processed upstream. Therefore, **flatMap is not an atomic transaction**.

### 8.1. Choosing error semantics per contract

| Business requirement | Appropriate handling | Cautions |
| --- | --- | --- |
| Every ID must succeed. | Fail-fast, propagate classified error. | Earlier items may already have emitted before the failure. |
| A 404 means missing; batch continues. | Map HTTP 404 explicitly to domain not-found. | Never swallow 401/403/503 along with it. |
| Return per-ID success/error. | Inner emits a **Result** carrying status/errorKind. | May require auditing and memory limits when collecting. |
| Let other inners finish before emitting error. | Evaluate **flatMapDelayError** for your Reactor version. | Does not exempt timeouts, cleanup, or buffering. |
| Side effects must stay ordered. | `concatMap` with an idempotency contract. | Head-of-line blocking when one inner is slow. |

### 8.2. Anti-pattern: swallowing all errors into Mono.empty

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id)
                .onErrorResume(error -> Mono.empty()),
        8);
~~~

This discards every error, including **401, 403, 429, 503, certificate failures, and malformed JSON**. Consumers may treat the batch as successful despite missing records. Never do this just to keep tests green.

### 8.3. Mapping HTTP 404 specifically

~~~java
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import org.springframework.web.reactive.function.client.WebClientResponseException;

record ProductLookup(String id, ProductDto product, String errorKind) {
    static ProductLookup success(String id, ProductDto product) {
        return new ProductLookup(id, product, null);
    }
    static ProductLookup notFound(String id) {
        return new ProductLookup(id, null, "NOT_FOUND");
    }
}

Flux<ProductLookup> lookups = ids.flatMap(
        id -> fetchProduct(id)
                .map(dto -> ProductLookup.success(id, dto))
                .onErrorResume(WebClientResponseException.NotFound.class,
                        ex -> Mono.just(ProductLookup.notFound(id))),
        8);
~~~

**Only 404 is translated into not-found**. If the underlying client configures a `defaultStatusHandler` mapping 404 to another exception, catch that custom exception instead. 503 and transport errors still propagate for policy handling rather than becoming empty values.

### 8.4. Per-item Results beat silently missing entries

When a batch must continue despite individual failures, model a `Result` record containing:

- The matching **id** (never use a raw URL containing tokens as a key).
- **success(dto)** after validation.
- **not_found** when the contract treats 404 as expected absence.
- **transient_failure** carrying status and sanitized `Retry-After`.
- **permanent_failure** for validation/auth/contract errors.
- **attemptCount** and **elapsedMs** for gateway auditing.

Never expose raw response bodies with PII or `Authorization` headers in public API exceptions/messages. A `401` may warrant failing the entire batch rather than continuing other IDs; enforce that at the business layer.

### 8.5. delayError does not make an infinite stream terminate

**flatMapDelayError** defers error emission per policy so remaining inners can run, yet still requires completion of all publishers before terminating. If an inner Flux is infinite, errors can be held indefinitely. Active inners, result sizes, buffers, and total deadlines must still be bounded.

**concatMapDelayError** preserves source order while delaying errors, yet does not solve POST side effects or exactly-once processing.

## 9. Cancellation, timeouts, and when HTTP requests are actually sent

An inner can be cancelled when:

- The user closes the page or the caller no longer wants the result.
- **Mono.timeout** expires.
- Another inner errors and triggers `flatMap` fail-fast.
- **switchMap** receives new input and drops the previous inner.
- Downstream applies **take(n)** and completes before the source.
- Another workflow completes or a circuit/bulkhead policy aborts execution.

**Cancellation is best effort.** A POST may already have been processed on the server before the client cancels the subscription. Never assume successful cancellation means the upstream rolled back.

### 9.1. Per-inner timeout

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id)
                .timeout(Duration.ofSeconds(2)),
        8);
~~~

Each **Mono<ProductDto>** gets its own time limit starting when subscribed. If one inner times out unhandled, the entire flatMap can error and cancel sibling inners. This per-inner timeout does not cap the total batch duration at two seconds.

### 9.2. Flux.timeout is not an absolute overall deadline

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id),
        8)
        .timeout(Duration.ofSeconds(5));
~~~

**Caution:** On a **Flux**, `timeout(Duration)` monitors the gap until the next `onNext` signal (and initially until the first item). If items continue trickling in every four seconds, the batch can run indefinitely without timing out.

To enforce an **overall deadline** on a small, finite, bounded-size batch:

~~~java
Mono<java.util.List<ProductDto>> boundedBatch = ids
        .flatMap(id -> fetchProduct(id), 8)
        .collectList()
        .timeout(Duration.ofSeconds(5));
~~~

**collectList** retains all results in memory; use it only when item counts and response sizes are bounded. For large or infinite streams, enforce an external deadline around **completion of the entire operation**, using an orchestration mechanism that cancels the publisher when the budget expires rather than unbounded `collectList`.

### 9.3. Wrapping retries in a deadline

~~~java
Mono<ProductDto> product = fetchProduct("SKU-42")
        .retryWhen(retryPolicy)
        .timeout(Duration.ofSeconds(3));
~~~

**retryPolicy** is an application-defined Reactor `Retry`. Placing `timeout` **after `retryWhen`** bounds the full sequence of attempts and backoffs. Per-stage timeouts for pool acquire, connect, TLS, and response are still needed to classify root causes accurately.

### 9.4. Observing terminal signals

~~~java
Flux<ProductDto> results = ids.flatMap(
        id -> fetchProduct(id)
                .doFinally(signal -> recordSignal(id, signal)),
        8);
~~~

**doFinally** is useful for tracking active subscriptions and cleaning up application resources across **ON_COMPLETE, ON_ERROR, and CANCEL**. **recordSignal** is an application instrumentation hook. However, `CANCEL` does not prove the server never committed a POST; never log payloads or tokens when investigating cancellations.

## 10. Retries inside vs. outside flatMap behave differently

Per-ID retry:

~~~java
Flux<ProductDto> products = ids.flatMap(
        id -> fetchProduct(id)
                .retryWhen(retryPolicy),
        8);
~~~

A single logical item can generate multiple HTTP attempts over time due to retries, even though flatMap keeps at most eight inners active concurrently. Across 100 IDs at max three attempts each, the upstream can see up to **300 HTTP requests**. Concurrency is not a rate limit and does not replace a retry budget.

### 10.1. Putting retry outside flatMap can replay the whole batch

~~~java
Flux<ProductDto> products = ids
        .flatMap(id -> fetchProduct(id), 8)
        .retryWhen(retryPolicy);
~~~

**This pattern causes nasty surprises.** When one inner fails the entire Flux, an outer `retryWhen` can **resubscribe to the entire source**, re-issuing GETs that already succeeded on the prior run. With POST side effects, replaying the whole batch can cause severe damage.

Place retries **per ID** when the contract calls for independent retries, and never wrap a write-heavy source in an outer retry without idempotency and reconciliation.

### 10.2. Retry storms can still happen with concurrency=8

~~~text
Gateway A -> Service B -> Partner client C
  A retries 2 more times.
  B retries 2 more times.
  C retries 2 more times.

Worst-case partner attempts = 3 × 3 × 3 = 27
for a single incoming logical operation.
~~~

When each batch item runs inside `flatMap(..., 8)`, attempt counts amplify without the operator knowing upstream quotas. Designate **one retry-owning layer**, use backoff + jitter, bound max attempts, and enforce a shared deadline.

### 10.3. Retrying by HTTP status and idempotency

| Situation | Appropriate policy |
| --- | --- |
| GET + 502/503/504 | Bounded retries allowed when upstream can recover. |
| GET + 429 | Only when honoring `Retry-After` within remaining deadline. |
| GET + 401/403/404 | Do not blindly retry the identical request. |
| HTTP 501 | Do not retry merely because status is 5xx. |
| Order/payment POST | Never auto-retry without server-supported idempotency key. |
| Pool acquire timeout | Local overload; do not immediately retry by default. |
| JSON decode error | Contract/data failure; do not retry by default. |
| Truncated GET stream | Check cursor, Range/ETag, or restart semantics. |

### 10.4. Retry-After must fit within the budget

~~~http
HTTP/1.1 429 Too Many Requests
Retry-After: 30
~~~

**Retry-After** may be a non-negative integer of seconds or an HTTP-date. If the server asks to wait 30 seconds while the caller's deadline has four seconds left, never retry after one second just to chase the SLA; fail or hand off to a deduplicated durable deferred workflow if permitted.

### 10.5. One failed inner does not prove other inners caused no side effects

If flatMap has eight active POSTs and one times out, others may already have sent requests or committed on the server. Cancellation/fail-fast only changes whether the client **keeps listening**; it does not create a distributed transaction. For critical business operations, use idempotency, status reconciliation, and explicit state machines instead of treating batch failures as rollbacks.

## 11. Bulkheads and rate limiters: protecting resources across pipelines

While `flatMap(..., concurrency=8)` protects a single subscription reasonably well, multiple concurrent batches can still overload an upstream. Understand the differences among protection mechanisms:

| Mechanism | Unit limited | Typical scope |
| --- | --- | --- |
| **flatMap concurrency** | Inner publishers of one operator subscription. | One reactive pipeline. |
| **Bulkhead / semaphore** | Logical operations holding a permit. | One gateway/client or multiple shared pipelines. |
| **Rate limiter** | Requests/attempts per time window / API key. | One instance, or system-wide with shared state. |
| **Connection pool** | TCP/TLS connections and pending acquisitions. | One client transport/pool/remote endpoint. |
| **Circuit breaker** | Rejects new calls based on failure/slow-call health. | One upstream / operation group. |
| **Retry budget** | Additional attempts permitted on failure. | One logical operation or aggregate upstream traffic. |

### 11.1. Shared bulkhead vs. operator concurrency

~~~text
Subscription A: flatMap(..., 8)
Subscription B: flatMap(..., 8)
Subscription C: flatMap(..., 8)
                    |
                    v
Shared gateway bulkhead: max 12 in-flight operations
                    |
                    v
HTTP client -> connection pool -> upstream
~~~

Here, total inner subscriptions across three pipelines could reach 24, yet routing every attempt through the shared bulkhead caps concurrent gateway calls per policy. Excess requests either **fail fast** or wait within a bounded limit. Never block on a semaphore on a Netty event loop.

### 11.2. Reactor operators are not distributed limiters

Suppose an upstream enforces **100 requests/second per API key**. Five instances each running `flatMap(..., 8)` with fast HTTP 200 responses can still exceed 100 requests/second. Putting a local 100/s rate limiter on each instance can yield nearly **500 requests/second** combined.

For cluster-wide quotas:

- Use a distributed rate limiter or centralized egress gateway managing quotas.
- Split budgets across instances while accounting for autoscaling.
- Include retry and redirect attempts when the contract counts HTTP requests.
- Honor `Retry-After` from 429/503 responses.
- Monitor quota usage at the upstream as well as local metrics.

### 11.3. Mind the ordering between rate limiter and retry

~~~text
Retry (outer)
  -> RateLimiter (inner)
     -> WebClient attempt
~~~

Each attempt requests fresh quota. Placing **RateLimiter outside Retry** lets one logical operation consume one permit and emit three HTTP attempts, violating quotas counted by physical requests.

Similarly, a bulkhead outside retries can **hold permits during backoff**, whereas a per-attempt bulkhead releases between tries. Choose deliberately per policy, document which layer owns what, and test against actual HTTP request counts.

### 11.4. Do not stack long queues

A single request might wait in:

~~~text
Durable work queue
  -> local admission queue
     -> rate limiter wait
        -> bulkhead wait
           -> connection provider pending queue
              -> response timeout
~~~

Never allow any queue to hold requests indefinitely. Propagate **remaining deadlines**, propagate cancellation across every layer, and measure per-queue wait times. If work must survive restarts, use a durable queue with checkpoints and idempotency—not an in-memory pending-acquire queue holding jobs for hours.

## 12. Blocking code destroys non-blocking concurrency advantages

Reactor Netty serves many connections on event-loop threads. If a mapper or downstream callback runs blocking I/O, `Thread.sleep`, or a synchronous database client on the event loop, unrelated requests stall even when `flatMap` concurrency is just 8.

### 12.1. Anti-pattern: blocking inside a reactive mapper

~~~java
Flux<ProductDto> products = ids.flatMap(id -> {
    // WRONG: blocking HTTP call executes directly inside the mapper.
    ProductDto value = legacyBlockingClient.fetch(id);
    return Mono.just(value);
}, 8);
~~~

**legacyBlockingClient.fetch** blocks whichever thread invokes the mapper. Returning `Mono.just` afterward does not make the I/O non-blocking. In WebFlux, this can run on the event loop and stall many unrelated connections.

### 12.2. Isolating unavoidable blocking I/O

~~~java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Flux<ProductDto> products = ids.flatMap(
        id -> Mono.fromCallable(
                    () -> legacyBlockingClient.fetch(id))
                .subscribeOn(Schedulers.boundedElastic()),
        8);
~~~

Here **fromCallable** defers the blocking call until subscription, and **subscribeOn(boundedElastic)** shifts blocking execution to a bounded scheduler. However:

- This **does not** convert a blocking client into a non-blocking transport.
- `boundedElastic` has thread/queue caps; concurrency limits are still necessary.
- Timeouts/cancellations may not immediately stop a blocking socket call if the underlying transport ignores interrupts.
- For non-blocking WebClient HTTP calls, do not wrap them in `boundedElastic` just to chase concurrency.

### 12.3. publishOn vs. subscribeOn

| Operator | Primary effect | Common mistake |
| --- | --- | --- |
| **subscribeOn(scheduler)** | Controls which scheduler executes subscription and upstream work per publisher behavior. | Assuming every later callback is guaranteed to stay on that scheduler. |
| **publishOn(scheduler)** | Switches downstream signal execution to the given scheduler from that point onward. | Inserting excessive `publishOn` stages causing context switching and buffering. |
| **flatMap(mapper, concurrency)** | Subscribes to and merges multiple inner publishers. | Assuming it spawns one new thread per inner. |
| **parallel() / runOn()** | Splits processing across rails/schedulers for certain workloads. | Using it as a replacement for HTTP connection limits or rate limiters. |

A WebClient callback performing heavy CPU work on DTOs inside `map` may warrant shifting CPU work to an appropriate scheduler, while over-switching adds context switches and buffers. Profile CPU, event-loop latency, and heap before tuning schedulers.

### 12.4. Manual subscribe inside a mapper is an anti-pattern

~~~java
Flux<String> wrong = ids.map(id -> {
    fetchProduct(id).subscribe(
            value -> saveProduct(value),
            error -> logError(error));
    return id;
});
~~~

**Broken model:** manual subscription detaches the request from the outer pipeline's lifecycle. Downstream has no idea when the real request finishes, **flatMap concurrency provides zero protection**, errors do not propagate properly, parent cancellation does not cancel children, and thousands of unbounded requests can fire.

**Correct approach:** return Publishers for `flatMap`/`concatMap` to orchestrate:

~~~java
Flux<SaveResult> saved = ids.flatMap(
        id -> fetchProduct(id)
                .flatMap(product -> saveProductAsync(product)),
        8);
~~~

**saveProductAsync** must return a Publisher with a managed lifecycle, and side effects require idempotency if retried. Never call **block()** inside reactive mappers or callbacks on an event loop.

## 13. Metrics and tracing for Reactor concurrency

Setting `flatMap` concurrency=8 is only a configuration choice; measure whether the system behaves as intended:

| Metric | Meaning | Diagnostic question |
| --- | --- | --- |
| **In-flight logical operations** | Batch items currently awaiting completion. | Is a pipeline/operator exceeding its cap? |
| **HTTP attempts/s** | Network attempts including retries. | Is there retry amplification or quota breach? |
| **Per-item latency p50/p95/p99** | Duration to process a single ID. | Is the upstream slow or local queue stalled? |
| **Batch end-to-end latency** | Total time until batch finishes. | Is a tail item stuck via `concatMap` head-of-line? |
| **Connection pool active/idle/pending** | Socket/lease pressure. | Local acquire timeouts despite healthy upstream? |
| **Pool acquire latency** | Time spent acquiring a connection. | Concurrency too high for pool, or bodies held open? |
| **Rate limiter / bulkhead rejections** | Local capacity enforcement. | Enough quota, or oversized queues? |
| **HTTP 429/503** | Real upstream status codes. | Need rate reduction or circuit breaker? |
| **Retry attempts/backoff** | Extra traffic and retry wait time. | Are retries actually improving success rate? |
| **Cancellation rate** | Inners cancelled by caller/error/timeout. | Do unused sources/fallbacks stop promptly? |
| **Heap / GC / codec memory** | Operator and response body buffering. | Are prefetch or concurrency too high? |
| **Event-loop lag / CPU** | Are Netty event loops blocked? | Any blocking code inside callbacks? |

### 13.1. Counting inner subscriptions and terminal signals

Local instrumentation example:

~~~java
import java.util.concurrent.atomic.AtomicInteger;
import reactor.core.publisher.Flux;

AtomicInteger active = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Flux<ProductDto> metered = ids.flatMap(
        id -> fetchProduct(id)
                .doOnSubscribe(subscription -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);
                })
                .doFinally(signal -> active.decrementAndGet()),
        8);
~~~

**active/peak** tracks only inner subscriptions in this specific block; it is not a service-wide metric and instant snapshots may race between completion and `doFinally`. **doFinally** runs on complete, error, or cancel, making it suitable for cleanup accounting; in multi-instance production, use Micrometer/Observation with stable metric names and tags.

### 13.2. Avoid high-cardinality metric labels

Use **upstream name**, **route template**, **HTTP method**, **status family**, **operation group**, and **failure kind**. Never put raw product IDs, emails, tokens, `Authorization` headers, or signed query URLs into labels.

Spring WebClient supports `ObservationRegistry`/Micrometer and Reactor Netty metrics for HTTP attempts and connection pools. Verify that registries, handlers, and exporters are actually wired; **using WebClient does not automatically give you complete dashboards**.

### 13.3. Breaking down latency as concurrency increases

~~~text
At concurrency=4:
  HTTP response p99:        180 ms
  pool acquire p99:           3 ms
  batch throughput:          20 items/s

At concurrency=64:
  HTTP response p99:      1,700 ms
  pool acquire p99:         900 ms
  upstream 429 rate:       rising
  batch throughput:          22 items/s
~~~

Raising concurrency 16x yielded tiny throughput gains while spiking tail latency and errors. This signals upstream saturation, pool contention, or retry storms. **Never pick 64 just because one short test completed more items**; compare sustained throughput, p95/p99, error rates, and resource usage on both sides.

### 13.4. Correlating logical items and HTTP attempts

One ID may produce multiple attempts. Tracing helps when it distinguishes:

~~~text
Batch catalog sync
  item: SKU-42
    attempt 1: HTTP 503, 140ms
    backoff: 250ms
    attempt 2: HTTP 200, 110ms
  item outcome: SUCCESS, 2 attempts
~~~

Never log raw response bodies containing PII; keep only sanitized correlation IDs, route templates, and statuses. When batches write to files, record success/failure counts, reconciliation state, and total attempts so silent data loss is caught.

## 14. Testing Reactor operators with controlled data sources

Before testing over real sockets, write unit tests verifying **output order, inner subscription order, and cancellation** semantics. They run fast and separate operator bugs from network bugs.

### 14.1. Testing that flatMap can emit out of order

**Sinks.One** lets tests complete each inner deterministically instead of relying on `Thread.sleep` and schedulers:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Sinks;
import reactor.test.StepVerifier;

class FlatMapOrderingTest {
    @Test
    void flatMapEmitsSecondWhenItCompletesFirst() {
        Sinks.One<Integer> first = Sinks.one();
        Sinks.One<Integer> second = Sinks.one();

        Flux<Integer> result = Flux.just(1, 2)
                .flatMap(i -> i == 1
                        ? first.asMono()
                        : second.asMono(), 2);

        StepVerifier.create(result)
                .then(() -> second.tryEmitValue(2))
                .expectNext(2)
                .then(() -> first.tryEmitValue(1))
                .expectNext(1)
                .verifyComplete();
    }
}
~~~

This is a **deterministic emission-order test**: inner 2 finishes first so flatMap emits 2 before 1. No HTTP socket is opened; it solely verifies the operator's merge semantics.

### 14.2. Testing that concatMap subscribes to the next inner only after the previous finishes

~~~java
import java.util.concurrent.atomic.AtomicInteger;

@Test
void concatMapWaitsForFirstInner() {
    Sinks.One<Integer> first = Sinks.one();
    Sinks.One<Integer> second = Sinks.one();
    AtomicInteger subscribed = new AtomicInteger();

    Flux<Integer> result = Flux.just(1, 2)
            .concatMap(i -> reactor.core.publisher.Mono.defer(() -> {
                subscribed.incrementAndGet();
                return i == 1 ? first.asMono() : second.asMono();
            }));

    StepVerifier.create(result)
            .then(() -> {
                assertEquals(1, subscribed.get());
                second.tryEmitValue(2); // Pre-populating data does not cause early subscription.
                first.tryEmitValue(1);
            })
            .expectNext(1, 2)
            .verifyComplete();

    assertEquals(2, subscribed.get());
}
~~~

This test demonstrates both **subscription order** and **output order**. `Sinks.One` can hold an emitted value before subscription, yet `concatMap` refuses to subscribe to the second inner while the first is pending. Do not mistake this test as proof that HTTP POSTs across separate threads or instances are globally serialized.

### 14.3. Testing that flatMapSequential starts concurrently but emits in source order

~~~java
@Test
void flatMapSequentialKeepsOriginalOrder() {
    Sinks.One<Integer> first = Sinks.one();
    Sinks.One<Integer> second = Sinks.one();

    Flux<Integer> result = Flux.just(1, 2)
            .flatMapSequential(i -> i == 1
                    ? first.asMono()
                    : second.asMono(), 2);

    StepVerifier.create(result)
            .then(() -> second.tryEmitValue(2))
            .expectNoEvent(java.time.Duration.ofMillis(10))
            .then(() -> first.tryEmitValue(1))
            .expectNext(1, 2)
            .verifyComplete();
}
~~~

Here value 2 arrives first but must wait for value 1 to preserve source order. `expectNoEvent(10ms)` is illustrative only and tiny timing windows should be avoided as stability gates on loaded CI; prefer control-signal assertions when strictly verifying no early emission.

### 14.4. Testing flatMap concurrency limits

A probe can increment a counter on inner subscription and decrement on completion:

~~~java
import static org.junit.jupiter.api.Assertions.*;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

class ConcurrencyLimitTest {
    @Test
    void neverSubscribesMoreThanThreeInners() {
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        Flux<Integer> result = Flux.range(1, 12)
                .flatMap(i -> Mono.defer(() -> {
                    int now = active.incrementAndGet();
                    peak.accumulateAndGet(now, Math::max);

                    return Mono.delay(Duration.ofMillis(40))
                            .map(signal -> {
                                active.decrementAndGet();
                                return i;
                            });
                }), 3);

        List<Integer> values = result.collectList()
                .block(Duration.ofSeconds(10));

        assertNotNull(values);
        assertEquals(12, values.size());
        assertTrue(peak.get() <= 3);
        assertEquals(0, active.get());
    }
}
~~~

This uses **Mono.delay** to model an async inner rather than real HTTP. It verifies the operator's **upper bound** on inner subscriptions. Never assert that peak must equal exactly 3 on every run: scheduler/source timing can yield a lower observed peak.

The demo decrements right when mapping the value to avoid assertion races. In production, **doFinally** is safer because it handles errors and cancellations; tests using `doFinally` must await finalization callbacks before asserting `active == 0`.

### 14.5. Testing errors and cancellation of sibling inners

An additional test should:

1. Have inner A emit `Mono.error` while inner B is active.
2. Attach `doFinally` to B to record `SignalType.CANCEL`.
3. Subscribe to the outer flatMap with `StepVerifier`.
4. Verify outer emits the error and B receives cancellation.
5. Over real HTTP, check server counts: request B may have already been sent before cancel arrived.

Never assume cancellation triggers server rollback. If the mapper issues POSTs, tests should check **side-effect counters, idempotency keys**, and reconciliation results.

### 14.6. Virtual time applies only to Reactor clocks

**StepVerifier.withVirtualTime** helps test delays and retries driven by Reactor schedulers. TCP, TLS, HTTP servers, and the OS kernel still run on **wall-clock time**. Never expect virtual time to fast-forward a response body held open on a real socket.

Separate tests into:

- **Unit tests**: operator ordering, concurrency, timeout/retry signals, exception mapping.
- **Integration tests**: WebClient + Reactor Netty + loopback server, response bodies, pool saturation, cancellation.
- **Load/soak tests**: throughput, p95/p99, 429/503, heap, event-loop lag, and cluster-wide quotas.

## 15. Testing WebClient concurrency against a real HTTP server

To prove an operator actually bounds concurrent requests **at the server**, run a loopback Reactor Netty `HttpServer`. Holding each response briefly lets the server count overlapping exchanges.

### 15.1. JUnit integration test with Reactor Netty HttpServer

~~~java
import static org.junit.jupiter.api.Assertions.*;

import java.time.Duration;
import java.util.List;
import java.util.concurrent.atomic.AtomicInteger;
import org.junit.jupiter.api.Test;
import org.springframework.http.client.reactive.ReactorClientHttpConnector;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.client.HttpClient;
import reactor.netty.http.server.HttpServer;
import reactor.netty.resources.ConnectionProvider;

class WebClientConcurrencyIntegrationTest {

    @Test
    void flatMapLimitsInFlightHttpResponses() {
        AtomicInteger received = new AtomicInteger();
        AtomicInteger active = new AtomicInteger();
        AtomicInteger peak = new AtomicInteger();

        DisposableServer server = HttpServer.create()
                .host("127.0.0.1")
                .port(0)
                .route(routes -> routes.get("/slow",
                        (req, res) -> {
                            received.incrementAndGet();
                            Mono<String> body = Mono.defer(() -> {
                                int now = active.incrementAndGet();
                                peak.accumulateAndGet(now, Math::max);
                                return Mono.delay(
                                        Duration.ofMillis(120))
                                        .map(t -> "ok")
                                        .doFinally(signal ->
                                                active.decrementAndGet());
                            });
                            return res.sendString(body);
                        }))
                .bindNow();

        ConnectionProvider pool =
                ConnectionProvider.builder("test-catalog")
                        .maxConnections(8)
                        .pendingAcquireMaxCount(16)
                        .build();

        try {
            WebClient client = WebClient.builder()
                    .baseUrl("http://127.0.0.1:" + server.port())
                    .clientConnector(
                            new ReactorClientHttpConnector(
                                    HttpClient.create(pool)))
                    .build();

            List<String> responses = Flux.range(1, 12)
                    .flatMap(i -> client.get()
                                    .uri("/slow?i={id}", i)
                                    .retrieve()
                                    .bodyToMono(String.class),
                            3)
                    .collectList()
                    .block(Duration.ofSeconds(15));

            assertNotNull(responses);
            assertEquals(12, responses.size());
            assertTrue(responses.stream()
                    .allMatch("ok"::equals));
            assertEquals(12, received.get());
            assertTrue(peak.get() <= 3);
        } finally {
            pool.dispose();
            server.disposeNow();
        }
    }
}
~~~

**What the test verifies:**

1. Uses **port(0)** so the OS assigns an unused port avoiding test collisions.
2. **received** counts requests actually reaching the server.
3. Each body is held ~120 ms so exchanges overlap reliably.
4. **flatMap concurrency=3** keeps at most three WebClient Monos active in this pipeline.
5. **pool maxConnections=8** is intentionally larger than the operator limit so the test does not accidentally measure pool saturation instead.
6. **peak <= 3** verifies the server-side concurrency bound; all 12 requests arrive.
7. **finally** disposes both pool and server so resources never leak across tests.

This measures **active response body publishers**, not every moment a TCP socket stays open. To assert connection limits explicitly, write a separate test with a small **ConnectionProvider.maxConnections**, inspect pool active/pending metrics, and pin HTTP/1.1 if needed.

### 15.2. Control test without a concurrency limit

A control test can use uncapped **flatMap(mapper)** with enough requests and an instrumented server. Do not assume Reactor always opens exactly 256 HTTP requests by default: default concurrency/prefetch depends on version, downstream demand, and source. What matters is demonstrating that **observed in-flight concurrency changes when concurrency=3 is configured vs. unconfigured**.

### 15.3. Testing concatMap over a socket

Keep the same `HttpServer` and change the pipeline to:

~~~java
List<String> responses = Flux.range(1, 8)
        .concatMap(i -> client.get()
                .uri("/slow?i={id}", i)
                .retrieve()
                .bodyToMono(String.class))
        .collectList()
        .block(Duration.ofSeconds(15));
~~~

Within one subscription, **concatMap** subscribes to the next inner only after the previous finishes, keeping active logical HTTP operations at one. A stricter test can assert **peak active body <= 1** on the server and verify recorded ID order.

Again, this limit applies **inside one pipeline**, not as distributed serialization across apps calling the same upstream.

### 15.4. Essential HTTP integration test matrix

| Scenario | What to measure |
| --- | --- |
| 12 fast GETs, flatMap concurrency=3 | All 12 results received; measured server peak in-flight never exceeds 3. |
| 12 slow GETs, concatMap | Server sees strictly sequential inners; output matches input order. |
| flatMapSequential with skewed response latencies | HTTP requests overlap; output retains source order. |
| One inner returns 404 | Fail-fast or `Result.notFound` contract applied accurately. |
| One inner returns 503 | Retries/aborts per policy without exceeding attempt budget. |
| 429 + Retry-After | Never retries early; rate limiter enforces quota. |
| Server holds body open indefinitely | Per-item timeout/cancellation frees slots properly. |
| Stream truncated mid-transfer | Decode/body error emitted; never reports fake success. |
| Pool maxConnections < flatMap concurrency | Pending acquisitions rise; local error not mislabeled as HTTP 503. |
| Caller cancels batch | Unstarted IDs never subscribed; in-flight requests cleaned up. |
| Multiple concurrent subscriptions | Each pipeline respects its own cap; shared bulkhead caps aggregate. |
| HTTP/2 multiplexing | Stream/attempt counts tracked separately from TCP socket counts. |
| Server slow for 5 seconds | Healthy p99, CPU, and memory; event loop never blocked. |
| POST with idempotency key | No duplicate side effects after timeouts or retries. |

### 15.5. Never use Thread.sleep to guess ordering

If a test must prove request A received headers before B began, use **CountDownLatch**, **Sinks.One**, recorded requests, or synchronized test server signals. `Thread.sleep(50)` merely guesses scheduler timing; slow CI nodes can let B run before A. When testing timeouts, always include bounded watchdogs and clean up resources on failure paths.

## 16. Choosing concurrency based on metrics and upstream capacity

**Little's Law** estimates average concurrency in steady state:

\[
L \approx \lambda W
\]

Where:

- \(L\): average concurrent operations in the measured scope.
- \(\lambda\): throughput (operations/second).
- \(W\): average time an operation occupies the resource (seconds).

### 16.1. Initial estimation

Suppose an instance processes **80 GETs/second**, averaging **0.2 seconds** each when the upstream is healthy:

\[
L \approx 80 \times 0{,}2 = 16
\]

**16** is only a theoretical average concurrency, not a mandatory `flatMap` setting. Account for:

1. P95/P99 latency being several times larger than the mean.
2. Bursty arrival patterns rather than uniform traffic.
3. Large response bodies holding slots longer.
4. HTTP/2 multiplexing altering request-to-socket ratios.
5. Multiple concurrent pipelines per instance.
6. Retries and redirects adding extra HTTP attempts.
7. Hard upstream quotas and concurrency caps.
8. RAM, event-loop CPU, and JSON decoding overhead.

### 16.2. Benchmarking concurrency across a matrix, not a single point

Test values like **1, 2, 4, 8, 16, 32** under controlled datasets and server capacities. Record at least:

| Concurrency | Throughput | HTTP p99 | Pool acquire p99 | 429/503 errors | Heap / CPU |
| ---: | ---: | ---: | ---: | ---: | --- |
| 1 | 5 items/s | 200 ms | 1 ms | 0% | Low |
| 4 | 19 items/s | 230 ms | 2 ms | 0% | Low |
| 8 | 35 items/s | 280 ms | 3 ms | 0% | Moderate |
| 16 | 46 items/s | 550 ms | 40 ms | 1% | Moderate |
| 32 | 48 items/s | 1,800 ms | 600 ms | 8% | High |

**These numbers are purely illustrative**, not empirical benchmarks or Reactor defaults. Notice how raising concurrency from 16 to 32 adds negligible throughput while spiking tail latency and error rates. Choose the cap based on **SLAs, quotas, error budgets, and sustained stability**, not just started requests.

### 16.3. Throughput is not initiated requests

If a server only handles 50 requests/second, sending 500 requests/second does not make it complete 500 requests/second; it produces:

- Client and upstream queues.
- TCP connection churn or HTTP/2 stream contention.
- HTTP 429/503/504 responses.
- Extra retry attempts.
- Higher p99 latency and timeout rates.

Track **completed successful operations/s**, not **submitted attempts/s**, as throughput.

### 16.4. Bounding by remaining downstream budget

A pipeline with a 3-second overall deadline that already waited 2.8 seconds on a rate limiter has almost no budget left for an HTTP response. If `flatMap` pulls an ID from the source right as the caller's deadline expires, starting a fresh request is pointless. Cancel upstream or propagate remaining deadlines into inner attempts.

For durable work that must finish completely, prefer a **durable work queue with bounded worker concurrency** over holding HTTP requests in pending-acquire queues for minutes.

## 17. Advanced pattern: parallel across entities, sequential per entity

Some event streams require:

- Updates for the **same order ID** strictly in order.
- Updates for **different orders** running concurrently.

One option is **groupBy + concatMap + flatMap**:

~~~java
import reactor.core.publisher.Flux;

Flux<UpdateResult> results = changes
        .groupBy(ChangeEvent::entityId)
        .flatMap(group -> group.concatMap(
                change -> sendChangeToPartner(change)),
                8);
~~~

How it works:

1. **groupBy(entityId)** partitions events by key.
2. **concatMap inside each group** processes events for the same entity sequentially.
3. **flatMap(..., 8)** keeps at most eight **groups subscribed** concurrently in the outer operator.

### 17.1. Risks of groupBy with high key cardinality and unbounded streams

If **changes** is a long or infinite Flux, groups can stay open indefinitely. Open leading groups occupy outer `flatMap` slots; once group counts exceed concurrency or groups go unconsumed, **backpressure stalls, accumulation, or liveness issues** can arise depending on source and operators.

Never use `groupBy` on **millions of dynamic keys** without group lifecycle/eviction policies. Alternatives include:

- Hashing entity IDs into a fixed number of shards.
- Durable streaming platforms with partition keys and consumer ordering.
- Monitoring active key counts, group lifetimes, and buffering.
- Server-side version checks, idempotency, and consistency controls when transactional updates are required.

**groupBy/concatMap does not turn multiple JVM instances into a distributed lock.** If two instances receive events for the same entity, single-pipeline ordering is insufficient; use partition routing or distributed coordination.

### 17.2. Watch operators that alter ordering

~~~text
Input: entity X version 1, X version 2, Y version 1

flatMap across requests:
  X version 2 may finish before X version 1.

concatMap over entire stream:
  Preserves order, but Y must wait behind X.

Partition/keyed ordering:
  X version 1 -> X version 2 sequentially.
  Y version 1 processes concurrently with X's chain.
~~~

The last approach improves throughput when many independent entities exist, at the cost of partition lifecycle management and buffer controls.

## 18. Anti-patterns when using Reactor for HTTP concurrency

| Anti-pattern | Why is it dangerous? | Fix |
| --- | --- | --- |
| **flatMap without explicit concurrency** on huge batches. | Default concurrency may exceed desired capacity. | Set explicit limits per upstream and load test. |
| **Using concatMap for every GET** even when independent. | Single active inner, low throughput, head-of-line blocking. | Bounded `flatMap` when order is unnecessary. |
| **Using flatMap for strictly ordered updates**. | Responses/side effects may reorder. | `concatMap` per entity or keyed ordering. |
| **Treating flatMapSequential as cost-free**. | Buffers early results behind slow leaders to preserve order. | Measure RAM/p99; weigh `concatMap` or unordered handling. |
| **Assuming flatMap(..., 8) is a global limit**. | Multiple subscriptions/instances multiply concurrency. | Shared bulkhead, limiter, or central orchestration. |
| **Confusing flatMap concurrency with requests/second**. | Fast responses can repeat many times per second. | Real rate limiter matching quota. |
| **Equating maxConnections with max HTTP requests**. | HTTP/2 multiplexing or multiple pools/instances. | Track in-flight requests and sockets separately. |
| **Growing pendingAcquire queues to hide errors**. | Backlogs spike latency/RAM and expire deadlines. | Admission control and bounded queues. |
| **Increasing prefetch to cure upstream 503s**. | Grows client buffers without adding upstream capacity. | Reduce load, bound concurrency and retries. |
| **Unbounded onBackpressureBuffer()**. | OOM when producers outpace network capacity. | Bounded buffers or durable queues. |
| **Swallowing all errors with Mono.empty()**. | Drops data while reporting batch success. | Per-item Results, status classification, auditing. |
| **Placing retryWhen outside flatMap** unintentionally. | Replays entire batch after a single error. | Place retries per item with idempotency. |
| **Retrying every error**. | 401/403/404, malformed JSON, and pool overload never self-heal. | Filter explicitly for retryable statuses/transport errors. |
| **Calling subscribe() inside map/flatMap mappers**. | Detaches child requests from backpressure, limits, and cancel. | Return Publishers for operators to manage. |
| **Calling block() or Thread.sleep on Netty event loops**. | Stalls many unrelated requests. | Stay non-blocking; isolate unavoidable blocking work. |
| **Calling collectList on infinite streams**. | Never completes, exhausts memory. | Process via bounded streams/windows. |
| **Measuring only HTTP 200 headers**. | Body may hang or truncate mid-transfer. | Wait for body completion/validation before marking success. |
| **Treating Flux.timeout as an absolute total deadline**. | Every emitted item resets the inactivity timer. | Enforce an overall operation deadline with right semantics. |
| **Cancelling a POST and assuming rollback**. | Server may already have committed before cancel arrived. | Idempotency keys, reconciliation, unknown states. |
| **groupBy over unbounded entity IDs**. | Unconsumed/un-evicted groups accumulate endlessly. | Fixed shards/partitions and managed group lifecycles. |
| **Using Thread.sleep in tests to guess ordering**. | Flaky under CI/parallel execution. | Sinks, latches, StepVerifier, request counters. |

## 19. Production implementation checklist

1. **Know what Publisher type the source and mapper return**: finite Mono or long-lived streaming Flux.
2. **Use map** for pure data transforms and **flatMap** for independent HTTP publishers.
3. **Use concatMap** when business rules demand sequential execution, not merely ordered output.
4. **Use flatMapSequential** if overlapping execution plus source-ordered output is required, with bounded buffering.
5. **Specify concurrency explicitly** based on SLAs, upstream quotas, and load-test data.
6. **Do not confuse prefetch with concurrency**, and never use prefetch as a requests/second limiter.
7. **Account for multiple pipelines and instances**, never treating one subscription's concurrency as a global cap.
8. **Configure bounded connection pools and pending queues**, measuring acquire wait and protocol version.
9. **Combine bulkheads and rate limiters** for gateway-wide concurrency caps or API-key QPS quotas.
10. **Bound response bodies and memory** across transport, codecs, and downstream buffers; never collect infinite streams.
11. **Consume or close response bodies** properly and propagate cancellation upstream.
12. **Separate per-item timeouts, HTTP transport timeouts, and overall deadlines**, especially with `Flux.timeout`.
13. **Retry per item when appropriate**, avoiding accidental full-batch replay.
14. **Never retry non-idempotent POSTs**, even on client timeout or cancellation.
15. **Honor Retry-After** and an aggregate retry budget to prevent upstream retry storms.
16. **Never block Netty event loops**; isolate unavoidable blocking I/O cleanly.
17. **Never subscribe manually inside mappers**, preserving backpressure and lifecycle tracking.
18. **Classify HTTP status, transport, decode, pool acquire, and local rejection errors** distinctly in the error model.
19. **Monitor in-flight ops, active/pending connections, HTTP attempts, p95/p99 latency, retries, and heap**.
20. **Test operator semantics deterministically** with Sinks/StepVerifier and verify HTTP resource behavior over real sockets.
21. **Evaluate per-key ordering needs**; never assume single-JVM `concatMap` provides distributed ordering.
22. **Document concurrency ownership**: which operator, gateway, and tenant enforces each limit.

### Self-check questions

1. Given three GETs A/B/C taking 300/50/120 ms, in what orders can `flatMap(..., 3)` and `concatMap` emit results?
2. Does `flatMap` concurrency=8 limit HTTP requests/second, TCP connections, or active inner subscriptions?
3. If 10 pipelines run concurrently with concurrency=8 each, how many active inners can exist across the application?
4. How does `flatMapSequential` differ from `concatMap` in subscription timing and buffering cost?
5. Does `prefetch=16` in `flatMap` mean at most 16 HTTP requests are sent?
6. Why can `onBackpressureBuffer` cause OOM when the upstream serves faster than downstream processes?
7. If a WebClient Mono is still downloading a large body after receiving HTTP 200, has the concurrency slot been released yet?
8. Why is `timeout(5s)` directly on a multi-item `Flux` not always a 5-second overall deadline?
9. How does placing `retryWhen` outside `flatMap` vs. inside the mapper change replay behavior?
10. If `flatMap` runs concurrent payment POSTs, how must ambiguous timeouts be handled?
11. When is `limitRate` useful, and why does it not replace a requests/second rate limiter?
12. If the connector uses HTTP/2, does `maxConnections=4` guarantee at most four concurrent HTTP streams?
13. Why does calling `subscribe` inside `map` break concurrency limits and cancellation?
14. What test proves `concatMap` truly does not subscribe to the next inner early?
15. Why must HTTP tests assert server-received request counts instead of only checking returned `List` sizes?
16. When wanting per-entity ordered updates alongside cross-entity parallelism, what risk does `groupBy/concatMap` introduce?

**Conclusion:** **flatMap** runs multiple inner publishers concurrently and emits as each completes; **concatMap** executes inners sequentially to preserve order and restrict concurrency; **flatMapSequential** allows overlap while buffering outputs to maintain source order. The **concurrency** parameter bounds only **one Reactor pipeline**—it never replaces connection pools, rate limiters, global bulkheads, retry budgets, or overall deadlines. A reliable HTTP client aligns **operator semantics, backpressure, resource lifecycles, quotas, load testing, and failure observability** to increase throughput without breaching SLAs or business consistency.

### References

- [Project Reactor — Flux API](https://projectreactor.io/docs/core/release/api/reactor/core/publisher/Flux.html) — `flatMap`, `concatMap`, `flatMapSequential`, prefetch, concurrency, and `delayError`.
- [Project Reactor — Reference Guide](https://projectreactor.io/docs/core/release/reference/) — Reactor concepts, backpressure, scheduling, and testing.
- [Reactor Core — Backpressure and request](https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html) — subscribe and request demand.
- [Project Reactor — Testing](https://projectreactor.io/docs/core/release/reference/testing.html) — StepVerifier, virtual time, and Publisher testing.
- [Project Reactor — Schedulers](https://projectreactor.io/docs/core/release/reference/coreFeatures/schedulers.html) — `publishOn`, `subscribeOn`, `boundedElastic`.
- [Spring Framework — WebClient](https://docs.spring.io/spring-framework/reference/web/webflux-webclient.html) — requests/responses, body extraction, cancellation.
- [Spring Framework — WebClient Configuration](https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html) — codecs, Reactor Netty resources, connector.
- [Reactor Netty — HTTP Client](https://projectreactor.io/docs/netty/release/reference/http-client.html) — `ConnectionProvider`, response timeout, and metrics.
- [Resilience4j — Bulkhead](https://resilience4j.readme.io/docs/bulkhead) — isolation and concurrency permits.
- [Resilience4j — RateLimiter](https://resilience4j.readme.io/docs/ratelimiter) — requests per period and quotas.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — method idempotency, status codes, and HTTP semantics.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585#section-4) — 429 Too Many Requests.
