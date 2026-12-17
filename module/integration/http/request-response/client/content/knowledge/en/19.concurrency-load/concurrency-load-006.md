# Response-Reading Backpressure and Server-Side Protection Limits

## 1. The problem: receiving data faster than it can be processed

Suppose a Java application calls `GET /events` on a partner service. The server streams NDJSON continuously at **8,000 events/second**, whereas the client's persistence pipeline processes only **1,000 events/second**. If the client keeps pulling and buffering events unchecked, roughly 7,000 events accumulate every second. After one minute, the backlog reaches 420,000 events; if each event plus metadata takes 1 KiB, buffered payload alone hits hundreds of MiB, before counting object and buffer overhead.

The reverse failure mode is equally dangerous: 500 concurrent user requests cause the app to open 500 HTTP calls against an upstream rated for 30 concurrent calls. As the upstream slows, active connections and wait times climb; retries pile on even more load.

Two distinct problems must be solved **together using different mechanisms**:

- **Response-reading backpressure**: regulating emission/consumption rates within a stream or pipeline, bounding buffered data, and deciding when to cancel.
- **Server protection limits (upstream protection)**: capping **how many concurrent or per-second HTTP operations/attempts** are dispatched to a dependency so one consumer cannot overload an upstream.

This lesson belongs to the **Concurrency and Load** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_CLIENT** module. The module targets reliable HTTP client engineering: URIs, headers, HTTP methods and responses, authentication, timeouts, retries, connection pooling, observability, and abnormal network testing. This lesson focuses on response streaming and upstream capacity while connecting them to client-side resource protection.

### Learning outcomes

After this lesson, you will be able to:

1. Explain `Subscription.request(n)`, demand, buffering, cancellation, and how Reactive Streams demand differs from TCP/HTTP/2 flow control.
2. Choose `bodyToFlux` vs. `bodyToMono` appropriately and avoid unbounded `collectList()`.
3. Build Spring WebClient/Reactor pipelines for slow consumers using bounded concurrency and deliberate prefetch.
4. Manage `DataBuffer` and response body lifecycles across file streaming, errors, and cancellations.
5. Apply bulkheads, rate limiters, connection pool caps, deadlines, and retry budgets to protect downstream servers.
6. Distinguish **per-process**, **per-host**, **per-route**, **per-logical-upstream**, and **cluster-wide** limits.
7. Write tests measuring demand, concurrent HTTP calls, response buffering, 429/503 responses, cancellation, and resource cleanup.

**Version scope:** Java 17, Spring Framework 6.x / Boot 3.x, Project Reactor 3.x, Reactor Netty 1.x, and Resilience4j 2.x. Examples use `Mono`/`Flux` and primarily assume `WebClient` backed by Reactor Netty; verify your exact HTTP adapter and dependency versions before production.

## 2. Four mechanisms often lumped together as "backpressure"

| Mechanism | What unit does it protect? | Common tools | What it does not guarantee |
|---|---|---|---|
| **Reactive Streams demand** | Items a Subscriber is ready to accept from a Publisher | `Subscription.request(n)` and Reactor operators | Does not make remote servers send only `n` HTTP records |
| **TCP flow control** | Byte stream between two TCP endpoints | Receive window, send buffer, congestion control | Does not eliminate memory buffers across app/codec layers |
| **HTTP/2 stream/connection flow control** | DATA frame octets received per stream and connection | `WINDOW_UPDATE` / flow-control windows | Does not bound logical concurrent requests or business operations |
| **Admission / rate control** | Calls admitted/sent, concurrency, or request rate | Semaphore bulkhead, RateLimiter, gateway quotas | Does not automatically halt bytes already in flight inside an active response |

**Backpressure** in Reactive Streams is a protocol between **Publisher and Subscriber**: downstream signals demand, and the Publisher must not emit more than requested. It is not HTTP 429, a server queue cap, or a protocol command saying `GET n records`.

Transport **flow control** throttles in-flight bytes; **overload protection** decides whether to accept another request at all. Reliable systems coordinate all layers rather than expecting one Reactor operator to solve everything.

### 2.1. What backpressure cannot do

- Cannot force an arbitrary remote server to change how it queries its database just because the client called `request(1)`.
- Cannot stop a server from materializing an entire JSON response in server RAM first.
- Cannot replace concurrency caps on active HTTP requests.
- Cannot force an HTTP/1.1 API to trickle individual objects inside one JSON array.
- Cannot fix upload/download endpoints built on blocking codecs or unbounded buffers.
- Cannot enforce a cluster-wide quota when each replica only runs a local limiter.

## 3. Anatomy of a streaming response

```mermaid
flowchart LR
    A["Upstream server producer"] --> B["HTTP serialization / network write"]
    B --> C["TCP / HTTP/2 flow control"]
    C --> D["Client HTTP transport"]
    D --> E["DataBuffer / decoder"]
    E --> F["Flux events"]
    F --> G["Async processing"]
    G --> H["DB / queue / file"]
    I["Admission / rate limit"] -. "Before each HTTP attempt" .-> D
    J["Demand: request(n)"] -. "Propagates upstream in Reactive pipeline" .-> F
    K["Timeout + cancellation"] -. "Stops when caller no longer needs data" .-> D
```

**Buffers can sit at multiple stages**: server response encoders, kernel send buffers, TLS, TCP receive buffers, Reactor Netty channels, pooled `ByteBuf`s, decoders, `publishOn` queues, `flatMap` inner queues, and downstream DB pipelines.

Even when `Flux` honors demand strictly, bytes remain in flight or buffered across network layers. Never claim "`request(1)` means at most one event exists in machine memory". Budget the **entire buffering path**.

### 3.1. When the client is slower than the producer

If the server keeps producing when socket writes slow down, data piles up **on the server**. Client backpressure propagates effectively over the transport only when both the server and its upstream data sources **respond to write pressure**. A service that buffers a huge file in memory before writing to the socket can OOM before TCP flow control ever slows it down.

Thus "server-side protection limits" encompass both the client **not sending excessive requests** and the upstream enforcing **bounded queues**, work caps, and overload rejection.

## 4. Reactive Streams: request(n), demand, and cancellation

A `Publisher<T>` normally begins work upon subscription. The `Subscriber` calls `Subscription.request(n)` to request up to `n` additional items. Calling `request(n)` with `n <= 0` violates the Reactive Streams specification and triggers an error; never use `request(0)` to "pause forever" after subscribing.

Illustrative example:

```java
Flux<Integer> source = Flux.range(1, 5)
    .doOnRequest(n ->
        System.out.println("Upstream demand: " + n));

source.subscribe(new BaseSubscriber<Integer>() {
    @Override
    protected void hookOnSubscribe(Subscription subscription) {
        request(1);
    }

    @Override
    protected void hookOnNext(Integer value) {
        System.out.println("Received: " + value);
        request(1);
    }
});
```

`BaseSubscriber` comes from Reactor Core, and `Subscription` is `org.reactivestreams.Subscription`. This snippet demonstrates per-item demand—**not TCP flow control testing**.

Lambda-based subscribe calls such as:

```java
source.subscribe(value -> process(value));
```

typically request **unbounded** demand via `Long.MAX_VALUE` (depending on overload), so slow `process` callbacks do not demonstrate controlled backpressure. Slow blocking callbacks on an event loop also threaten all other connections.

### 4.1. Completion, error, and cancel are three distinct outcomes

- `onComplete`: publisher finished normally.
- `onError`: processing failed; downstream receives the exception.
- `cancel()`: downstream needs no further items. Cancellation can close/reset the stream or connection, yet never rolls back server-side work already performed.

Every outcome must execute **resource cleanup**: body buffers, file handles, subscriptions, bulkhead permits, and temporary files.

## 5. Reactor demand is not a bytes/second limit

The unit of `request(1)` is **one element `T`**, not one byte, one HTTP frame, or one request/second.

Examples:

- `Flux<BookEvent>`: demand `n` means `n` decoded events.
- `Flux<DataBuffer>`: demand `n` means `n` buffers, each carrying varying byte counts.
- `Flux<List<BookEvent>>`: demand `n` means `n` lists, each potentially holding thousands of events.
- `Flux<ByteBuffer>` or JDK `Flow.Publisher<List<ByteBuffer>>`: demand applies in their respective item units.

If one event is 1 KiB and another is 10 MiB, "at most 16 pending events" **does not mean** at most 16 KiB of memory.

### 5.1. limitRate splits demand into batches

```java
Flux<EventDto> events = webClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(EventDto.class)
    .limitRate(16);
```

`limitRate(16)` reshapes large downstream demand into smaller upstream batches. With the two-argument overload `limitRate(highTide, lowTide)`, you control replenishment thresholds; `lowTide=0` yields stricter non-overlapping batches.

**This is not "16 HTTP requests/second" or "16 KiB/s".** Nor does it cap total items flowing through the stream. Units remain item counts, and actual demand is still shaped by surrounding operators.

### 5.2. take(n) is not equivalent to limitRate(n)

```java
Flux<EventDto> first100 = events.take(100);
```

`take(100)` terminates the stream after 100 events and cancels upstream. This **truncates the stream mid-flight**—appropriate when business logic truly wants only 100 events, wrong when downloading a complete report.

`limitRate(100)` still reads **the entire stream**, merely batching demand. The two represent different data semantics, not just performance tweaks.

## 6. Operators can alter demand

Reactor operators frequently introduce **prefetch** or internal buffering:

| Operator | Purpose | What to control |
|---|---|---|
| `map` | Fast synchronous transformation | Never run blocking DB/file I/O on event loops |
| `flatMap(mapper, concurrency, prefetch)` | Concurrent inner publishers | Concurrency, prefetch, error handling, ordering |
| `concatMap` | Sequential inner publishers | Throughput drops if one step is slow |
| `publishOn(scheduler, prefetch)` | Switches downstream scheduler | Queue/prefetch, avoid memory bloat |
| `buffer(n)` | Groups `n` items into a list | Demand shifts to lists rather than individual items |
| `window(n)` | Splits into sub-publishers | Window count and consumption |
| `limitRate` | Splits upstream demand | Not a time-based rate limiter |
| `onBackpressureBuffer` | Buffers when source outpaces downstream | Bounded capacity and overflow policy |
| `onBackpressureDrop` | Drops items when downstream lags | Only if contract permits data loss |
| `onBackpressureLatest` | Keeps only most recent item | Unsuitable for transactions/complete event logs |
| `collectList` | Buffers all items until complete | Easy OOM on large or infinite streams |

Default `prefetch` values vary across operators and Reactor releases. Never assume "Flux holds at most `n` events because I wrote `flatMap(..., 8)`"; additional queues can still exist in network and decoder layers.

### 6.1. Never default to unbounded buffers

```java
Flux<EventDto> risky = events.onBackpressureBuffer();
```

When producers outpace consumers for sustained periods, unbounded buffers cause OOM. Even with bounded buffers, overflow requires an explicit **policy decision**: fail, drop, keep latest, or pause the source. For financial, transactional, or audit events, **silent dropping violates correctness**.

A bounded approach:

```java
Flux<EventDto> bounded = events
    .onBackpressureBuffer(
        128,
        dropped -> metrics.increment("event_buffer_overflow")
    );
```

This uses a bounded overload where overflow triggers an error per API/version semantics; the callback must not be mistaken for "automatically rescuing the stream". When a source is already demand-aware, prefer preserving natural backpressure rather than inserting extra buffers just to "smooth" flow.

## 7. WebClient: bodyToFlux for streams, bodyToMono for single objects

### 7.1. Finite JSON GET

```java
Mono<BookDto> book = catalogWebClient.get()
    .uri("/api/books/{id}", id)
    .retrieve()
    .bodyToMono(BookDto.class);
```

Suited for a reasonably sized single JSON object. Emitting at most one `BookDto` **does not mean** the response body goes unbuffered; the JSON decoder buffers the object's bytes before parsing.

### 7.2. NDJSON or SSE streams with multiple events

```java
Flux<BookEvent> stream = catalogWebClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(BookEvent.class);
```

When the response is genuinely `application/x-ndjson`, a compatible decoder emits records incrementally. For `text/event-stream`, use appropriate SSE models/decoders rather than treating all streams as the same media type.

**An HTTP response carrying a JSON array** does not necessarily stream identically to NDJSON. Depending on codec and type, a JSON array may decode element-by-element or require buffering; verify payload behavior against your actual Spring version. Never infer from the name `bodyToFlux` that codecs never buffer.

### 7.3. Avoid unbounded collection

```java
// Unsuitable for infinite streams or huge JSON lines:
Mono<List<BookEvent>> all = stream.collectList();
```

`collectList()` imposes no item cap. Prefer pagination for paginated APIs; for long streams, process record-by-record with bounded concurrency and storage backpressure. If a full list is strictly required, enforce maximum item count and body size in the contract.

## 8. Decoder buffer limits and record sizes

Spring WebFlux enforces default limits on buffering codecs (commonly **256 KiB** in Spring Framework 6.x) to prevent unbounded allocations; exceeding it raises `DataBufferLimitException`. For delimited streaming records, the limit typically applies **per buffered record**, not to total stream bytes.

Configuration example:

```java
@Bean
WebClient reportsWebClient(WebClient.Builder builder) {
    return builder
        .baseUrl("https://reports.example")
        .codecs(codecs ->
            codecs.defaultCodecs()
                .maxInMemorySize(512 * 1024))
        .build();
}
```

**Never** bump this to hundreds of megabytes just to silence `DataBufferLimitException`. First ask whether the API returns an oversized JSON blob, lacks pagination, emits an NDJSON line missing delimiters, or sends the wrong `Content-Type`.

Beyond codec limits, bound:

- **Total bytes** of downloads/uploads per contract maximums.
- **Record count** permitted in a single logical operation.
- **Max single-record size**, especially against semi-trusted upstreams.
- **JSON depth/structure**, where parser limits exist.
- **Processing duration / deadline**, even while bytes trickle steadily.

For high-volume transfers, prefer framed, streamable formats; a single 500 MB JSON object is a poor fit for memory-constrained pipelines.

## 9. Processing events with capped concurrency

Suppose each `BookEvent` is written to a non-blocking storage API returning `Mono<Void>`:

```java
Mono<Void> consume = catalogWebClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(BookEvent.class)
    .flatMap(
        event -> eventRepository.storeAsync(event),
        8,  // Max 8 active inner publishers
        16  // Prefetch per inner publisher per Reactor API
    )
    .then();
```

`eventRepository.storeAsync` is an illustrative application method. `flatMap` merges inner publisher outputs; when `storeAsync` returns `Mono<Void>`, `then()` completes once all jobs finish.

**A cap of 8 inner publishers does not mean** at most eight network buffers or eight application-wide upstream requests. To cap **HTTP calls to the server**, place a bulkhead where requests originate (covered later). `flatMap` also maintains prefetch and internal queues; measure memory when the event source outpaces storage.

### 9.1. When strict ordering is required

```java
Mono<Void> sequential = catalogWebClient.get()
    .uri("/api/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(BookEvent.class)
    .concatMap(eventRepository::storeAsync)
    .then();
```

`concatMap` preserves inner publisher execution order when publishers succeed, though one slow record stalls the entire stream. If the server also requires ordering, rely on explicit sequence numbers/cursors and idempotent storage rather than network arrival order alone.

### 9.2. Never perform blocking I/O on the event loop

Wrong:

```java
Flux<BookEvent> bad = stream.map(event -> {
    legacyJdbcRepository.saveBlocking(event);
    return event;
});
```

If downstream runs on an event loop, blocking JDBC holds the I/O thread and stalls unrelated connections. When no async API exists, offload blocking work to an appropriate scheduler:

```java
Flux<BookEvent> boundedBlocking = stream.flatMap(event ->
    Mono.fromCallable(() -> {
        legacyJdbcRepository.saveBlocking(event);
        return event;
    }).subscribeOn(Schedulers.boundedElastic()),
    8
);
```

`boundedElastic()` has thread/queue caps and is not infinite. `flatMap(..., 8)` bounds active inner operations in this pipeline, while database connection pools and competing workloads on the shared scheduler must also be sized.

## 10. DataBuffer is a lifecycle-managed resource, not a plain byte[]

When WebClient reads raw binary bodies:

```java
Flux<DataBuffer> raw = fileWebClient.get()
    .uri("/api/files/{id}", id)
    .retrieve()
    .bodyToFlux(DataBuffer.class);
```

A `DataBuffer` may be backed by a pooled, reference-counted Netty `ByteBuf`. When application code receives, stores, forwards, or drops buffers, it must manage ownership. Spring provides `DataBufferUtils.release(...)` / `retain(...)` and helpers with explicit contracts.

**Never** cache a raw `DataBuffer` long-term or re-emit it after release. To retain a snapshot, copy bounded bytes under application ownership and release the buffer promptly.

### 10.1. Safe per-DataBuffer reading example

Suppose we only count bytes without allocating large arrays:

```java
Mono<Long> countBytes = fileWebClient.get()
    .uri("/api/files/{id}", id)
    .retrieve()
    .bodyToFlux(DataBuffer.class)
    .map(buffer -> {
        try {
            return (long) buffer.readableByteCount();
        } finally {
            DataBufferUtils.release(buffer);
        }
    })
    .reduce(0L, Long::sum);
```

Here `map` performs a fast read and releases the buffer immediately. When operators can **discard, drop, or cancel** buffers before the callback executes, register discard cleanup matching buffer ownership:

```java
.doOnDiscard(DataBuffer.class, DataBufferUtils::release)
```

Never attach duplicate `release` calls across two layers sharing buffer ownership. For codecs producing `BookEvent`/DTOs, Spring handles decoding buffer release; **never** release a `DataBuffer` another layer still needs to read.

### 10.2. DataBufferUtils.write overloads have different contracts

- `DataBufferUtils.write(Publisher<DataBuffer>, OutputStream/Channel)` returns `Flux<DataBuffer>` and **does not close the OutputStream/channel or release buffers automatically**; callers must manage both.
- `DataBufferUtils.write(Publisher<DataBuffer>, Path, OpenOption...)` returns `Mono<Void>` and manages the file per the `Path` API; verify exact lifecycle and buffer ownership for your Spring version.
- Cancellation must close file handles and clean up temporary files even after network interruption.

Never copy snippets calling `DataBufferUtils.write(...).subscribe()` and assume the file is complete: without observing completion/errors, you cannot know when to verify checksums, rename files, or report success.

## 11. Large file downloads: stream to disk, never collect byte arrays

Example using Spring's `Path` overload:

```java
Path temp = Paths.get("/data/downloads/report.partial");

Flux<DataBuffer> body = fileWebClient.get()
    .uri("/api/files/{id}", id)
    .retrieve()
    .bodyToFlux(DataBuffer.class);

Mono<Void> download = DataBufferUtils.write(
    body, temp,
    StandardOpenOption.CREATE,
    StandardOpenOption.TRUNCATE_EXISTING,
    StandardOpenOption.WRITE
);
```

`download` is a **lazy publisher** that does nothing until subscribed; in Spring WebFlux, return or compose it at the request-handling layer. File writes introduce disk I/O operations/scheduling that must be benchmarked.

Production code must also:

1. Cap total bytes/response and concurrent downloads.
2. Validate HTTP status, `Content-Type`, and expected size.
3. Write to a temporary file and verify EOF and checksum where contracted.
4. Publish or rename the file only after `download` completes normally.
5. Delete partial files on error or cancellation.
6. Verify `DataBuffer` release if customizing pipeline stages or switching `write` overloads.

**Never** push raw `DataBuffer`s onto an unbounded queue; pooled direct/heap memory can leak or stay pinned indefinitely.

## 12. exchangeToFlux, error statuses, and body cleanup

Use `exchangeToFlux` when body handling depends on HTTP status:

```java
Flux<BookEvent> events = catalogWebClient.get()
    .uri("/api/events")
    .exchangeToFlux(response -> {
        if (response.statusCode().is2xxSuccessful()) {
            return response.bodyToFlux(BookEvent.class);
        }
        return response.createError().flux();
    });
```

Per Spring Framework rules, once the returned `Flux` completes, any unconsumed response body is inspected and released to prevent leaks. **Never pass `ClientResponse` outside the callback to read later**; decode inside the callback. If a custom handler consumes raw `DataBuffer`s, still enforce ownership and cancellation cleanup.

Status policies:

- 4xx such as 400/422: do not retry merely because body decoding failed.
- 401/403: never bypass authentication to continue streaming.
- 429: honor `Retry-After` and quotas.
- 503: retry with backoff only **if** the operation/stream defines cursor and replay semantics.
- 200 with invalid schema or truncated body: treat as a data failure—never silently drop records and return success.

Receiving HTTP 200 headers on a long-lived stream does **not** mean the operation succeeded; the connection/HTTP/2 stream remains open.

## 13. Cancellation: closing streams when downstream stops needing data

When callers disconnect, gateway timeouts fire, or clients shut down, cancel subscriptions or close responses cleanly. Otherwise sockets, HTTP/2 streams, and buffers remain tied up delivering valueless data.

Observation example:

```java
Flux<BookEvent> events = catalogWebClient.get()
    .uri("/api/events")
    .retrieve()
    .bodyToFlux(BookEvent.class)
    .doFinally(signalType ->
        metrics.recordStreamClosed(signalType.name()));
```

`doFinally` observes `ON_COMPLETE`, `ON_ERROR`, or `CANCEL`. Use it to track stream lifecycles—never as proof that the upstream rolled back or stopped emitting events.

### 13.1. Never fire-and-forget live subscriptions without an owner

Discouraged:

```java
public void startStreaming() {
    webClient.get()
        .uri("/api/events")
        .retrieve()
        .bodyToFlux(BookEvent.class)
        .subscribe(this::onEvent);

    // Discards Disposable, lacks lifecycle/cleanup ownership.
}
```

This detaches the subscription from the request lifecycle, allowing it to outlive disconnected users or stopping contexts. In WebFlux controllers, **return the publisher to the framework** so client disconnects propagate cancellation down to outbound calls.

If a background worker intentionally subscribes, retain the `Disposable` or manage it via `Lifecycle`/shutdown hooks, cap worker/stream counts, and cancel when required.

### 13.2. Cancellation does not replace graceful drain

During deploys/shutdowns:

1. Stop admitting new streams/downloads.
2. Allow finite operations with sufficient remaining deadline to finish.
3. Cancel long-lived streams per service policy.
4. Verify cleanup of `DataBuffer`s, files, connections, and bulkhead permits.
5. Close resources owned by the Spring `ApplicationContext`.

Cancellation may reset an HTTP/2 stream or close an HTTP/1.1 connection; it **does not** force server business cancellation or guarantee socket reuse.

## 14. Blocking HTTP clients: backpressure takes a different form

`RestClient`, `RestTemplate`, Apache HttpClient classic, OkHttp `Call.execute()`, and JDK `HttpClient.send()` typically use **blocking response reads**. Reading bodies in small chunks as storage keeps pace lets TCP flow control slow the sender when receive buffers fill. There is, however, no automatic Reactive Streams `Subscription.request(n)` on an `InputStream`.

JDK HttpClient example:

```java
HttpRequest request = HttpRequest.newBuilder(
        URI.create("https://files.example/api/export"))
    .timeout(Duration.ofSeconds(30))
    .GET()
    .build();

HttpResponse<InputStream> response = httpClient.send(
    request, HttpResponse.BodyHandlers.ofInputStream());

if (response.statusCode() != 200) {
    try (InputStream ignored = response.body()) {
        throw new IOException(
            "Unexpected status " + response.statusCode());
    }
}

try (InputStream in = response.body();
     OutputStream out = Files.newOutputStream(tempPath)) {
    byte[] block = new byte[64 * 1024];
    int size;
    while ((size = in.read(block)) != -1) {
        out.write(block, 0, size);
    }
}
```

Imports, timeout wrappers, and partial-file cleanup are omitted for brevity. Each call holds **one blocked thread** while reading or writing; 500 concurrent calls still risk exhausting threads and file descriptors. Bound concurrency with executors/bulkheads and enforce read and overall timeouts.

### 14.1. Comparing JDK BodyHandlers

| BodyHandler | Behavior | Risks under high load |
|---|---|---|
| `ofString()` | Buffers body into a String | Heap scales with response count and size |
| `ofByteArray()` | Buffers raw bytes | OOM on large files |
| `ofInputStream()` | Lets caller stream after receiving metadata | Must close stream; each blocking reader holds a thread |
| `ofFile(path)` | Streams response directly to file | Disk budget, permissions, error cleanup |
| `ofPublisher()` | Returns Java `Flow.Publisher<List<ByteBuffer>>` | Must enforce `Flow.Subscription` demand/cancel and `ByteBuffer` contract |

`Flow.Publisher` is Java's reactive abstraction, yet **does not** make the server meter responses by Java objects. Using `ofPublisher()` requires a compliant `Flow.Subscription` consumer and cleanup tests; never convert it naively into an unbounded `List<ByteBuffer>`.

### 14.2. RestClient.exchange() for streaming

`RestClient` offers `exchange((request, response) -> ...)` to read raw bodies inside a callback. Once the callback returns, Spring may close the response; never return an unmanaged `InputStream` outside. Under `exchange()`, `retrieve()` status handlers **do not run automatically**, so inspect HTTP statuses explicitly inside the callback.

Always use Spring-managed bean pools; never instantiate a new client or connection manager per record or chunk.

## 15. Single-response backpressure does not cap concurrent requests

This is the most critical boundary of the lesson.

Suppose every streaming response has an exemplary pipeline: bounded `flatMap`, small decoder buffers, and a slow consumer that never buffers unboundedly. Still, if **1,000 callers** launch **1,000 WebClient requests** simultaneously, the upstream must handle 1,000 concurrent HTTP exchanges/sessions.

Protecting the server requires admission limits **before firing HTTP calls**, not just `limitRate(16)` **after** responses start arriving.

```mermaid
flowchart TD
    A["Incoming logical operations"] --> B{"Admission / bulkhead"}
    B -->|Full| C["Fast fail / bounded wait / queue"]
    B -->|Accepted| D{"Rate limiter / quota"}
    D -->|Not permitted| E["429 / retry-after policy"]
    D -->|Permitted| F["HTTP client: pool acquire + send"]
    F --> G["Upstream server"]
    G --> H["Streaming response"]
    H --> I["Bounded decode + processing demand"]
    I --> J["Storage / caller"]
    K["Deadline + cancellation"] -. "Applies to every phase" .-> F
```

A **per-logical-upstream bulkhead** caps concurrent active calls, often spanning response body reads. A **rate limiter** caps requests/second. A **connection pool cap** limits sockets/connections per HTTP backend. None of the three substitutes for another.

## 16. A simple bulkhead for WebClient

In a singleton service, use non-blocking `Semaphore.tryAcquire()` at subscription time:

```java
@Service
public class PartnerGateway {
    private final WebClient webClient;
    private final Semaphore permits = new Semaphore(12, true);

    public PartnerGateway(
            @Qualifier("partnerWebClient") WebClient webClient) {
        this.webClient = webClient;
    }

    public Mono<PartnerDto> fetch(String id) {
        return Mono.defer(() -> {
            if (!permits.tryAcquire()) {
                return Mono.error(
                    new UpstreamBusyException("partner"));
            }

            return webClient.get()
                .uri("/api/partners/{id}", id)
                .retrieve()
                .bodyToMono(PartnerDto.class)
                .doFinally(signal -> permits.release());
        });
    }
}
```

`PartnerDto` and `UpstreamBusyException` are application types. `tryAcquire()` rejects immediately when full without blocking the event loop. `doFinally` releases the permit on completion, error, or cancellation.

**Caveats to understand:**

- `12` caps **concurrently subscribed, permit-holding calls** in this gateway instance—not 12 TCP connections or 12 requests/second.
- While response headers arrived and the body is still being read, `bodyToMono` remains active and holds the permit until its terminal signal.
- Across 10 replicas configured with 12 each, theoretical cluster concurrency reaches 120.
- Every code path hitting the partner must go through this shared gateway/limiter; bypassing it defeats the cap.
- Production code should bind policies cleanly via global beans/registries and verify cleanup if pipeline construction fails.

If using Resilience4j, `BulkheadOperator` from `resilience4j-reactor` with a singleton `Bulkhead` can replace hand-rolled semaphores after checking bulkhead type, integration, and permission lifecycle behavior.

### 16.1. Admission before the connection pool

If a pool allows only 10 HTTP/1.1 connections while 10,000 requests enter, excess requests wait on acquisition or pile up in upstream queues. A bulkhead of cap=10 fails fast at the service boundary, bounding pending work, memory/threads, and retry pressure.

**Never just raise `maxConnections`** to clear pending waits when the upstream is saturated: doing so slows the server further, increases 503s, and worsens p99.

## 17. flatMap(concurrency) vs. a global bulkhead

Suppose a batch job maps a list of IDs to upstream calls:

```java
Flux<PartnerDto> details = Flux.fromIterable(ids)
    .flatMap(
        id -> partnerWebClient.get()
            .uri("/api/partners/{id}", id)
            .retrieve()
            .bodyToMono(PartnerDto.class),
        6
    );
```

Within **one subscription** to `details`, `flatMap(..., 6)` bounds concurrent inner publishers, providing useful per-job throttling.

Yet if **100 web requests** launch this pipeline concurrently, **600 HTTP calls** can run at once. Add a shared global/per-upstream bulkhead bean if the upstream tolerates only 20 concurrent calls.

Another common error is writing:

```java
Flux.fromIterable(ids)
    .flatMap(id -> partnerWebClient.get()
        .uri("/api/partners/{id}", id)
        .retrieve()
        .bodyToMono(PartnerDto.class));
```

without checking default concurrency/prefetch. Against tens of thousands of IDs and multiple callers, pending work and network traffic grow unchecked. Always choose concurrency against capacity and apply a batch deadline.

## 18. Rate limiters: requests/second quotas differ from semaphores

If a partner allows only 60 HTTP requests/second, a 12-slot semaphore is insufficient: 12 requests completing in 100 ms yield ~120 requests/second under continuous demand.

With Resilience4j:

```java
RateLimiterConfig config = RateLimiterConfig.custom()
    .limitRefreshPeriod(Duration.ofSeconds(1))
    .limitForPeriod(60)
    .timeoutDuration(Duration.ZERO)
    .build();

RateLimiter partnerRateLimiter =
    RateLimiter.of("partner-outbound", config);
```

This creates the limiter; apply it at **each HTTP attempt boundary** via the matching decorator/operator. Placing it outside retries lets one logical call spend one permit across multiple wire attempts, breaching upstream quotas.

### 18.1. Interpreting 429/503 properly

| Response | Meaning | Client action |
|---|---|---|
| **429 Too Many Requests** | Server/gateway enforcing rate/quota | Read `Retry-After` if present, back off within deadline, throttle rate |
| **503 Service Unavailable** | Server unavailable, overloaded, or in maintenance | Back off / circuit break; prevent retry storms |
| **413 Content Too Large** | Request body exceeds server limit | Shrink payload / chunk per contract; do not retry verbatim |
| **408 Request Timeout** | Server timed out waiting for request payload | Inspect upload/body transfer and replayability |
| **Connection reset / timeout** | Can occur before or after server processing | Never invent HTTP status; classify phase and enforce idempotency |

`Retry-After` may be integer seconds or an HTTP-date. If the required wait exceeds the remaining business deadline, stop or offload to deferred processing instead of holding request threads indefinitely.

### 18.2. Retries must respect quotas and budgets

Intended ordering pattern:

```text
OverallDeadline(
  CircuitBreaker(
    Retry(
      RateLimiter(
        Bulkhead(
          HTTP call
        )
      )
    )
  )
)
```

Here each retry attempt re-acquires RateLimiter/Bulkhead permits before sending, avoiding blind overload. Never retry `CallNotPermittedException` when the breaker is OPEN, or `BulkheadFullException` immediately when the bulkhead is full. For side-effecting POSTs, retry only with replayable bodies, server idempotency/reconciliation, and explicit policy approval.

## 19. Server-side protection: upstreams must protect themselves too

Client-side limits are always **scoped** to an app, pod, or API key. Servers must enforce their own defenses against competing consumers, misconfigurations, and misbehaving clients.

A responsible upstream:

1. **Caps concurrent requests** per route/endpoint and resource.
2. **Enforces request rate limits** per client credential, tenant, route, or SLA.
3. **Bounds queue sizes and wait times** instead of queueing indefinitely.
4. **Caps request body sizes** and individual multipart parts.
5. **Caps response sizes** on report/snapshot endpoints; supports pagination/streaming.
6. **Enforces timeouts and cancellation** across DB, network, and file work.
7. **Bounds SSE / long-lived streams** and HTTP/2 streams to capacity.
8. **Signals overload accurately**, returning 429 or 503 with `Retry-After` when appropriate.
9. **Applies network-write backpressure** or pauses producers when downstreams stall.
10. **Exposes metrics and health** separating rejected, queued, active, timed-out, and cancelled requests.

**Never** let a server load millions of DB rows into RAM before writing the first response byte. Even if the client requests `request(n)` conservatively, an upstream producing unboundedly in memory will still OOM.

### 19.1. Servers must handle slow clients

A slow-reading client can tie up server resources long-term without sending high RPS. Servers need:

- Maximum stream lifetimes or timeouts (where endpoint contracts allow).
- Bounded write queues instead of accumulating unlimited response buffers.
- Concurrency caps for long downloads.
- Heartbeats on SSE and producer cancellation on client disconnect.
- Minimum progress / rate policies for slow reads where permitted.
- Non-blocking writes so event loops never stall when sockets become unwritable.

On the client side, avoid leaving unneeded streaming connections open; cancellation is part of **mutual protection**.

## 20. HTTP/1.1 vs. HTTP/2: flow control is not a business quota

### 20.1. HTTP/1.1

Typically one connection serves one active response at a time. When a client reads slowly, receive buffers and TCP windows eventually throttle server `write`s—though the server may already have buffered large amounts at the application layer.

HTTP/1.1 connection pool caps indirectly constrain concurrent requests, yet **never replace** logical bulkheads because multiple pools, routes, streaming downloads, redirects, and retries interact differently.

### 20.2. HTTP/2 multiplexing

HTTP/2 multiplexes many streams onto one connection. `WINDOW_UPDATE` and flow-control windows govern **DATA frame bytes** per stream and connection—they do not enforce requests/second quotas.

`SETTINGS_MAX_CONCURRENT_STREAMS` is a protocol cap on concurrent streams advertised per connection, not a business quota for a tenant across a cluster. An app with just 2 HTTP/2 connections can still open huge numbers of concurrent logical requests.

**Crucial:** Reactive Streams demand does not map 1:1 to `WINDOW_UPDATE` frames via "n objects = n bytes". HTTP transport, decoders, and intermediate buffers determine how pressure propagates down to the protocol. Verify HTTP/2 behavior with integration tests and metrics rather than reasoning from `request(1)` alone.

### 20.3. HTTP/2 flow control can affect sibling streams

A slow consumer can tie up memory or flow-control windows and create head-of-line or resource contention across streams sharing a connection, depending on transport settings. Monitor:

- Stream-level latency/bytes and flow-control stalls.
- Connection-level memory and write queues.
- Logical concurrency per route.
- Per-stream cancellation/reset instead of dropping the whole connection unintentionally.
- Server `maxConcurrentStreams` and per-tenant/API-key quotas at the application/gateway.

## 21. Capacity planning: from throughput to concurrency and memory

Little's Law for a stable system:

\[
L = \lambda \times W
\]

- `L`: average work items in the system.
- `\lambda`: average throughput in operations/second.
- `W`: average residence time per operation in the measured scope.

If an upstream receives 120 HTTP calls/second averaging 0.25 seconds each, average concurrency ≈ **30 calls**. With HTTP/2 multiplexing, that does not equal 30 TCP connections, nor does it account for bursts or p99 caps.

### 21.1. Calculating queue growth rate

If an upstream emits 8,000 events/s while the consumer processes 1,000 events/s, backlog grows roughly at:

\[
8{,}000 - 1{,}000 = 7{,}000\ \text{events/s}
\]

With a 3,500-event queue cap and no real backpressure, the queue fills in **0.5 seconds**. Upon overflow, policy must take effect: pause upstream, fail/recover later, bounded disk spooling, or drop **only if the contract allows**.

**Never** assume low CPU means the system is healthy: queues can be growing toward an OOM minutes later.

### 21.2. Estimating memory budgets

Rough model:

\[
M_{\text{pending}} \approx N_{\text{streams}} \times
N_{\text{buffered items/stream}} \times
\text{average bytes/item}
\]

With 200 streams, 64 buffered events per stream, and 8 KiB per parsed event:

\[
M \approx 200 \times 64 \times 8\ \mathrm{KiB}
= 100\ \mathrm{MiB}
\]

This covers only **estimated event payloads**, excluding object headers, network/TLS buffers, `DataBuffer`s, decoder state, `flatMap` inner queues, and GC. Event sizes often have heavy tails, so average sizes underestimate peaks.

**Solution:** bound stream counts, prefetch, item sizes, queue lengths, and total bytes while planning for occasional oversized items; monitor heap, direct memory, and queue depth.

### 21.3. Choosing limits from real resources

There is no universal `maxConcurrentCalls=100` for every upstream. Measure:

- Maximum request rate the server sustains before latency/errors spike.
- Max active requests for short endpoints vs. long-lived streams.
- TCP connection and HTTP/2 stream limits.
- Upstream DB connections, CPU threads, and storage throughput.
- End-to-end p50/p95/p99 and time spent in each queue.
- 429/503 errors, timeouts, cancellations, and retry attempts.
- Replica counts, autoscaling behavior, and cluster-wide quotas.

When throughput plateaus while p99 climbs with concurrency, lower admission/queue limits or fix server bottlenecks instead of adding more connections.

## 22. Fairness: long streams must not starve short requests

A system serving fast JSON GETs alongside 2 GB report downloads against the same upstream risks **noisy neighbor** interference:

- Downloads hold network/body lifecycles for minutes.
- Slow reads hold connections or HTTP/2 stream slots open.
- Large transfers consume bandwidth, queues, and direct memory.
- Small GETs wait behind multi-minute transfers despite needing only a few KB.

Separate traffic classes explicitly:

| Traffic class | Policy |
|---|---|
| Short metadata GET | Higher concurrency cap, tight deadline |
| Batch API | Dedicated concurrency and rate caps, pagination |
| Large file download | Low stream cap, byte limit, stream to disk |
| Long-lived SSE | Cap subscription counts, heartbeat/reconnect, cleanup |
| Payment POST | Strict quota, idempotency, no blind retries |
| Health probe | Small budget; never overload the upstream |

Separate connection pools or `WebClient` configs **can** help, though they do not partition total server capacity by themselves. Use logical bulkheads per upstream and traffic class and track aggregate upstream load.

### 22.1. Can one slow client impact multiple upstreams?

If multiple HTTP clients share event-loop threads and a `map` callback accidentally runs blocking JDBC/file I/O, every connection sharing that event loop slows down. Keep I/O threads unblocked, isolate blocking work on `boundedElastic` or dedicated bounded executors, and monitor scheduler queues.

Never spin up a dedicated event loop per request; network resources also need clear lifecycle ownership and socket/thread budgets.

## 23. Retries and backpressure: raising load right when the server is weakest

Suppose 100 logical HTTP operations/second each retry twice when the upstream slows. During sustained errors, the upstream can face nearly **300 HTTP attempts/second**, while slow response bodies hold permits and streams longer.

Risks:

- Retries inflate active request counts.
- Backoff holds pending logical operations in memory longer.
- With Retry outside RateLimiter, every attempt must spend rate quota; with RateLimiter outside Retry, outbound rate quotas can be exceeded.
- With Retry inside a logical Bulkhead, permits stay pinned across backoff sleeps.
- Retrying 503s triggers self-reinforcing `retry storm`s.
- Reconnecting dropped streams endlessly multiplies subscriptions and creates duplicate events without cursors.

Principles:

1. Retry only recoverable errors within an **attempt budget and overall deadline**.
2. Retry only replayable bodies and safe/idempotent operations.
3. Use exponential backoff with jitter and honor `Retry-After` where applicable.
4. Rate-limit **each outbound attempt** when upstreams enforce request-rate quotas.
5. Cap retries/concurrent ops; never immediately retry `BulkheadFullException` or `CallNotPermittedException`.
6. For streams, reconnect using cursor/resume contracts and cap re-subscriptions.
7. Cancel old subscriptions promptly so accidental duplicate streams never accumulate.

**Backpressure on one response never protects a server from thousands of concurrent retry attempts.** Design resilience and admission together as one unified system.

## 24. Observability: distinguishing slow downstreams from slow upstreams

Essential metrics:

| Category | Signals |
|---|---|
| Response stream | Items/s, bytes/s, time-to-headers, first-byte, body-complete |
| Demand | `doOnRequest` in tests, downstream lag, pending items |
| Processing | In-flight `flatMap`, queue depth, storage latency/errors |
| Buffers | Decoder limit errors, direct/heap memory, discarded items |
| HTTP clients | Active/idle/pending connections, pool-acquire duration, timeouts |
| HTTP/2 | Active streams, stream resets, flow-control stalls (when instrumented) |
| Admission | Bulkhead current/max, rejections, queue wait |
| Rate limiting | Permits granted/denied, wait time, 429/`Retry-After` |
| Retries | Logical ops vs. HTTP attempts, retry counts, backoff |
| Server health | 503s, queue occupancy, thread saturation, DB pool, p99 latency |
| Cancellation | Cancelled streams, incomplete bodies, cleanup failures |

### 24.1. Symptom diagnostic table

| Observation | Hypothesis | What to check |
|---|---|---|
| Heap grows when event processing slows | Unbounded `collectList`/`onBackpressureBuffer` or queues | Buffer caps, downstream throughput |
| High event-loop CPU, all call latencies climb | Blocking work on I/O threads | Thread dumps, BlockHound in tests |
| High connection pool pending | Too many concurrent operations | Bulkheads, response body cleanup, server p99 |
| Server 429 despite client rate limiter | Retries, multi-pod quotas, wrong limiter scope | Server-side attempt counts, API key quotas |
| Server 503 rises after raising pool max | Upstream already saturated | Throughput vs. concurrency, DB saturation |
| Bytes arrive steadily with zero decoded events | Incomplete records / decoder batching | Media type, framing, codec max size |
| Low HTTP/2 connection count, high latency | Multiplexing / stream contention | Stream counts, flow-control metrics |
| Stream stops on client close while server keeps working | Unpropagated cancellation / non-cooperative producer | Server disconnect handling, resource ownership |

Never put tokens, cookies, raw URL queries, user IDs, or sensitive payloads in metric labels. Stick to low-cardinality upstream names, route templates, and status classes.

## 25. Testing demand with StepVerifier

First verify backpressure **at the Reactor level**—remembering this does not prove TCP/HTTP flow control.

```java
AtomicLong requested = new AtomicLong();

Flux<Integer> source = Flux.range(1, 3)
    .doOnRequest(requested::addAndGet)
    .limitRate(1);

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNext(1)
    .thenRequest(1)
    .expectNext(2)
    .thenRequest(1)
    .expectNext(3)
    .verifyComplete();
```

`StepVerifier` belongs to `reactor-test`. This proves the publisher respects bounded subscriber demand. `requested` is illustrative: operators like `limitRate` alter upstream demand batching; **never** assert that `request` counts equal TCP socket reads.

### 25.1. Testing flatMap concurrency limits

```java
AtomicInteger running = new AtomicInteger();
AtomicInteger peak = new AtomicInteger();

Flux<Integer> result = Flux.range(1, 40)
    .flatMap(i -> Mono.defer(() -> {
        int n = running.incrementAndGet();
        peak.accumulateAndGet(n, Math::max);

        return Mono.delay(Duration.ofMillis(20))
            .thenReturn(i)
            .doFinally(signal -> running.decrementAndGet());
    }), 4);

StepVerifier.create(result)
    .expectNextCount(40)
    .verifyComplete();

assertTrue(peak.get() <= 4);
```

This uses Reactor Test / JUnit and `Mono.delay` to model async non-blocking work. It proves `flatMap(..., 4)` caps inner publishers within **one subscription**. It **does not** prove requests across multiple service instances are bounded.

`doFinally` on an inner publisher can execute slightly after downstream observes terminal signals; if asserting `running == 0`, wait with a bounded test deadline rather than asserting immediately after `verifyComplete()` and risking a race.

### 25.2. Testing buffer overflow

Use a fast producer **ignoring demand** in an isolated fixture (e.g., noncompliant `TestPublisher`) or an async producer paired with a controlled slow downstream. Attach a small bounded buffer and assert overflow errors or drops per policy.

When zero loss is required, assert **zero missing events**; never treat `onBackpressureDrop()` as passing simply because it avoided OOM. When handling raw `DataBuffer`s, verify release/discard follows ownership rules.

## 26. Real HTTP testing for server protection

Use MockWebServer, WireMock, or controllable stub servers supporting delays, concurrent handlers, and TCP/HTTP/2. Mocking WebClient to return `Mono.just(dto)` tests neither connection reuse nor flow control nor server overload.

### 26.1. Testing pre-network bulkheads

1. Configure global/per-upstream bulkhead cap=2.
2. Have the stub server hold two responses open with a latch.
3. Start 10 concurrent caller subscriptions.
4. Assert at most 2 HTTP exchanges actually reach the stub while the latch stays closed.
5. Verify remaining callers fast-fail or queue per policy without issuing extra requests.
6. Release the latch and verify permits return and the test completes without hanging.

**Never rely solely on `sleep(100ms)` as proof**; use latches, bounded deadlines, server counters, and client permit metrics.

### 26.2. Testing slow streaming consumers

1. Stub server emits NDJSON records in multiple chunks.
2. Client reads via `bodyToFlux` into a rate-controlled non-blocking sink.
3. Measure queue/buffer sizes, throughput, and memory pressure.
4. Verify zero unbounded growth and zero drops when completeness is contracted.
5. On HTTP/2, inspect stream flow-control metrics where supported.
6. Cancel mid-body and assert cleanup without treating partial records as complete.

Testing "Reactor requested only 1" never proves the server stopped querying its database; inspect server-side instrumentation or socket write metrics.

### 26.3. Testing large downloads

- Stream files larger than heap budget into temp files without allocating full-body `byte[]`.
- Enforce total byte limits and checksums.
- Verify truncated server bodies never publish temp files.
- Verify cancellation deletes temp files and frees buffers.
- Apply status policies and body-size limits across all responses (2xx/4xx/5xx).
- Verify concurrent large downloads do not starve short GETs beyond SLOs.

### 26.4. Testing 429/503 and retry amplification

- Stub 429 with `Retry-After`; assert client does not exceed quota with early retries.
- Stub 503 after holding response bodies long; verify rate limiters and retry budgets hold.
- Stub 400/422; verify malformed requests are not retried.
- Model 5 pods or independent clients sharing one credential; verify cluster quotas and distributed limiters where contracted.
- Assert metrics for actual upstream attempts, not just outer decorator calls.

### 26.5. HTTP/2 multiple streams

Test many concurrent streams on one TCP connection; a low pool `maxConnections` **does not** imply max 2 logical requests. Assert logical bulkhead caps, independent stream cancellations, and HTTP/2 metrics where available.

## 27. Illustrative incidents

### 27.1. Queues grow despite transport flow control

**Symptom:** client reads NDJSON, pushes every event onto an unbounded queue in a callback while a slow DB consumer lags; heap climbs steadily.

**Cause:** backpressure broke when the adapter accepted every item and called `queue.offer`; downstream stopped exerting demand upstream.

**Fix:** connect downstream as an async publisher with bounded concurrency, or use a fixed-capacity queue with explicit admission. Never hide slow consumers from Reactor behind unbounded executor queues.

### 27.2. Server 503s after raising connection pool size

**Symptom:** pool raised from 20 to 200 connections; throughput stayed flat, p99 jumped sharply, upstream reported overload.

**Cause:** server DB/CPU could sustain only 30 concurrent requests; larger pools simply let requests pile up on the server.

**Fix:** enforce a capacity-matched bulkhead, shrink pending queues, fix server bottlenecks, and load test by concurrency rather than socket count alone.

### 27.3. limitRate configured yet partner quota still exceeded

**Symptom:** `limitRate(16)` on response Flux, yet upstream still returns HTTP 429.

**Cause:** `limitRate` shapes **Reactive Streams element demand within a response**, not HTTP request count or request rate.

**Fix:** place a `RateLimiter` ahead of outbound HTTP attempts and check per-API-key quotas across replicas. Keep `limitRate` for per-response demand shaping.

### 27.4. File stream returns 200 yet ends incomplete

**Symptom:** server sends 200 with large `Content-Length`; user closes page cancelling client, yet the partial file gets exposed as complete.

**Cause:** mistaking HTTP status/headers arrival for body EOF completion; missing atomic publish and cancel cleanup.

**Fix:** write to temp files, verify EOF/size/checksum, publish atomically only on completion, and delete or mark incomplete on cancel.

### 27.5. HTTP/2 shows few sockets yet high CPU

**Symptom:** dashboard shows 2 TCP connections so team assumes light load, while hundreds of streams/calls run concurrently.

**Cause:** HTTP/2 multiplexing decouples socket count from logical concurrency.

**Fix:** monitor HTTP stream/request concurrency, decoder buffers, flow-control windows, and CPU; enforce logical bulkheads instead of relying on `maxConnections`.

## 28. Misconceptions to avoid

1. **"`request(1)` tells the server to return only one JSON object."** False: demand is a Reactive Streams signal, not an HTTP API contract.
2. **"`limitRate(10)` means 10 requests/second."** False: it splits item demand.
3. **"One DataBuffer always equals one HTTP frame or JSON record."** False: framing/decoding boundaries differ from network packets.
4. **"`bodyToFlux` guarantees zero buffering."** False: decoders, transports, and operators still buffer.
5. **"`collectList()` is safe on infinite streams."** False: there is no item limit.
6. **"`onBackpressureBuffer()` permanently solves speed mismatches."** False if the buffer is unbounded.
7. **"Dropping events is acceptable because it stopped OOMs."** False when business data must be complete.
8. **"`flatMap(..., 8)` enforces an app-wide quota of 8 calls."** False: it typically applies per subscription.
9. **"HTTP pool max=8 means HTTP/2 runs at most 8 requests."** False: multiplexing allows many streams.
10. **"Threads never block if JDBC callbacks are slow."** False when blocking code runs on event loops.
11. **"Codec byte limit = total response limit."** Not necessarily; streaming record caps have a different scope.
12. **"Client backpressure alone keeps servers from needing bounded queues."** False: servers can over-produce before the network layer.
13. **"429 should always retry immediately."** False: enforce `Retry-After`, backoff, and budgets.
14. **"Bulkhead and RateLimiter are the same thing."** False: concurrency differs from rate.
15. **"Raising maxConnections always boosts throughput."** It can overload the server.
16. **"Cancelling a Mono rolls back a POST."** False: the server may already have committed.
17. **"Receiving 200 headers means the stream succeeded."** False: the full body must still be read.
18. **"One per-pod rate limiter protects a cluster-wide quota."** False across multiple replicas.
19. **"Pooled DataBuffers are safe to stash in queues untouched."** False: ownership and release are critical.
20. **"Mocking Flux.range proves TCP flow control."** False: test real transport and server instrumentation.

## 29. Production deployment checklist

- [ ] Classify endpoints: short DTOs, JSON arrays, NDJSON, SSE, or binary downloads.
- [ ] Separate Reactive Streams demand, TCP/HTTP/2 flow control, and overload admission.
- [ ] Avoid `collectList()` and unbounded buffers on large or infinite streams.
- [ ] Size total buffers/events across all pipeline stages.
- [ ] Tune `flatMap` concurrency and prefetch to storage/CPU capacity.
- [ ] Keep blocking work off Netty event loops; bound executors/schedulers as well.
- [ ] Set explicit codec `maxInMemorySize` and max record/body byte limits.
- [ ] Manage raw `DataBuffer` ownership, release, and discard/cancel cleanup.
- [ ] Stream file downloads to temp files with checksums and atomic publish on completion.
- [ ] Decode bodies inside `exchangeToFlux` callbacks without leaking `ClientResponse`.
- [ ] Enforce global/per-upstream bulkheads before dispatching outbound HTTP calls.
- [ ] Enforce per-attempt rate limiters when upstreams apply RPS quotas.
- [ ] Cap long-lived streams and bandwidth so they never starve short GETs.
- [ ] Manage connection pools, pending acquisition, timeouts, and response body lifecycles.
- [ ] Bound retries/redirects within quotas using jittered backoff and deadlines.
- [ ] Test HTTP/2 multiplexing and stream limits explicitly.
- [ ] Scale per-pod quotas accurately against replica counts and cluster-wide quotas.
- [ ] Ensure upstreams enforce bounded queues, body size limits, and 429/503 policies.
- [ ] Propagate cancellation to network, file, buffer, and storage operations.
- [ ] Track metrics for event/byte throughput, queues, permits, actual HTTP attempts, and p99.
- [ ] Keep raw payloads, tokens, cookies, and user IDs out of metric labels.
- [ ] Combine StepVerifier demand tests, slow/overloaded server integration tests, and concurrent load tests.
- [ ] Test truncated bodies, 429 `Retry-After`, upstream 503s, and cancelled downloads.

## 30. Self-check questions

1. How does Reactive Streams backpressure differ from a TCP receive window?
2. Why is `Subscription.request(1)` not an HTTP command telling the server to emit one record?
3. How do `limitRate(16)` and `take(16)` differ?
4. Why can `Flux.buffer(10)` multiply upstream demand relative to downstream requests?
5. When is `bodyToMono` preferable to `bodyToFlux`?
6. Given an NDJSON stream with 10 MB lines and a 100 GB total stream, how do per-record codec caps differ from total body limits?
7. Why is `collectList()` risky with SSE?
8. Does `flatMap(..., 8)` cap calls across the whole JVM?
9. Why can calling JDBC inside `map` slow down all Netty HTTP calls?
10. When is `onBackpressureDrop` acceptable, and when is data loss a business violation?
11. With `DataBufferUtils.write` into an `OutputStream`, who closes the stream and releases buffers?
12. Why does receiving HTTP 200 headers not mean a file download succeeded?
13. How do you tie inbound WebFlux request cancellation to outbound WebClient publishers?
14. With 20 pods at 10 bulkhead permits/pod, what is the max cluster-wide concurrency?
15. Which specific limits do Bulkhead, RateLimiter, and connection pool caps protect?
16. If a server handles at most 30 concurrent calls, what happens when you raise the pool from 30 to 300?
17. How does HTTP/2 `WINDOW_UPDATE` differ from `SETTINGS_MAX_CONCURRENT_STREAMS`?
18. Why can one HTTP/2 connection carry multiple logical HTTP calls?
19. Calculate queue growth rate at 8,000 events/s inbound vs. 1,000 events/s consumed.
20. Estimate payload memory for 200 streams buffering 64 events/stream at 8 KiB each.
21. On 429 with `Retry-After` longer than the deadline, should you retry immediately?
22. Describe a latch-based test proving `bulkhead cap=2` blocks excess requests before hitting the network.
23. Why does a StepVerifier demand test not prove the upstream server stops reading its database?
24. Propose a combined policy separating metadata GETs, large file downloads, and SSE so they do not block each other.

## 31. References

- **Reactive Streams — JVM Specification:** Publisher, Subscriber, Subscription, and demand rules. https://www.reactive-streams.org/
- **Project Reactor — Backpressure & demand:** `request(n)`, `limitRate`, `buffer`, `flatMap`, and prefetch. https://projectreactor.io/docs/core/release/reference/coreFeatures/simple-ways-to-create-a-flux-or-mono-and-subscribe-to-it.html
- **Project Reactor — Test:** `StepVerifier`, `TestPublisher`, and virtual time. https://projectreactor.io/docs/core/release/reference/testing.html
- **Spring Framework — WebClient retrieve:** `bodyToMono`, `bodyToFlux`, and error status handling. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-retrieve.html
- **Spring Framework — WebClient exchange:** `exchangeToMono`, `exchangeToFlux`, and body release. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-exchange.html
- **Spring Framework — WebClient Configuration:** `maxInMemorySize` and connector resources. https://docs.spring.io/spring-framework/reference/web/webflux-webclient/client-builder.html
- **Spring Framework — Reactive Core:** Reactive Streams, codecs, per-object memory limits, and streaming. https://docs.spring.io/spring-framework/reference/web/webflux/reactive-spring.html
- **Spring Framework — DataBufferUtils Javadoc:** pooled buffer lifecycles, release, and file write overloads. https://docs.spring.io/spring-framework/docs/6.2.x/javadoc-api/org/springframework/core/io/buffer/DataBufferUtils.html
- **Spring Framework — Data Buffers and Codecs:** pooled buffers, retain/release, and decoding. https://docs.spring.io/spring-framework/reference/core/databuffer-codec.html
- **Reactor Netty — HTTP Client:** connection pools, pending acquire, HTTP/2, and metrics. https://projectreactor.io/docs/netty/release/reference/http-client.html
- **Resilience4j — Bulkhead:** concurrency caps, semaphores, and thread-pool isolation. https://resilience4j.readme.io/docs/bulkhead
- **Resilience4j — RateLimiter:** permits per time period and wait policies. https://resilience4j.readme.io/docs/ratelimiter
- **Java SE 17 — HttpResponse.BodyHandlers:** `ofString`, `ofInputStream`, and `ofPublisher`. https://docs.oracle.com/en/java/javase/17/docs/api/java.net.http/java/net/http/HttpResponse.BodyHandlers.html
- **RFC 9113 — HTTP/2:** DATA frames, multiplexing, flow control, `WINDOW_UPDATE`, and stream limits. https://www.rfc-editor.org/rfc/rfc9113
- **RFC 9110 — HTTP Semantics:** 429/503, `Retry-After`, status codes, and representations. https://www.rfc-editor.org/rfc/rfc9110

**Takeaway:** Response-reading backpressure answers **"how fast can downstream receive and process incoming data?"**; server protection limits answer **"how many HTTP calls may be sent and active at once?"**. `request(n)` does not rate-limit HTTP calls, and TCP socket counts do not measure HTTP/2 concurrency. A reliable HTTP client coordinates **bounded demand + bounded buffering + resource cleanup + admission/bulkheads + rate limiters + timeout/retry budgets**, and proves it with metrics and real HTTP tests.
