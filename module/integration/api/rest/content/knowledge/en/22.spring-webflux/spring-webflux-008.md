# Backpressure and Its Limits Over HTTP

## 1. Scenario: Fast Producer, Slow Consumer

A REST API streams order events via `GET /orders/events`. The database can supply 5,000 events/second, while a mobile app on a weak network handles only 50 events/second. If the server fetches every event and pushes it into an in-memory queue, memory grows steadily, latency degrades, and the service can eventually crash. If the server drops events unilaterally to avoid running out of memory, inventory or billing consumers can lose critical data.

**Backpressure** solves part of this problem: downstream signals how much data it can accept so upstream does not produce or deliver too quickly. Spring WebFlux uses Reactor (`Flux`, `Mono`) and Reactive Streams to propagate this signal **within a reactive processing chain**. However, HTTP clients, TCP, proxies, databases, message brokers, and UIs do not automatically form one seamless end-to-end Reactive Streams chain.

This lesson belongs to the **Spring WebFlux** chapter of module `INTEGRATION_API_REST`, connecting resource/URI design, HTTP methods/statuses, data contracts, pagination, caching, idempotency, OpenAPI, authn/authz, error handling, and Java/Spring testing. The goal is to understand **what backpressure actually guarantees**, **where its boundaries lie when data crosses HTTP**, and how to keep the system safe when receivers slow down or stop reading.

After this lesson, you will be able to:

- Explain `request(n)`, `onNext`, `onError`, `onComplete`, `cancel()`, and the properties of reactive streams.
- Distinguish Reactive Streams demand from TCP/HTTP/2 flow control, rate limiting, and overload control.
- Design NDJSON/SSE streaming, choosing appropriate cold/hot sources and buffer/drop/fail policies.
- Control blocking I/O, concurrency, timeouts, memory, and lifecycle when clients disconnect.
- Build WebFlux servers/`WebClient` consumers testable with `StepVerifier` and `WebTestClient`, protecting tenants, quotas, and sensitive data.

## 2. Reactive Streams: Demand Flows Against Data

Abstractly, a `Publisher<T>` emits items to a `Subscriber<T>`. The subscriber receives a `Subscription`, then calls `request(n)` to request up to *n* more items; it may call `cancel()` when no more items are needed.

```mermaid
flowchart LR
    P["Publisher: data"] -->|onNext: up to remaining demand| S["Subscriber: process"]
    S -->|request(n)| P
    S -->|cancel()| P
    P -->|onComplete / onError| S
```

Example where a subscriber initially requests 2 items:

```text
Subscriber -> Subscription.request(2)
Publisher  -> onNext(A)
Publisher  -> onNext(B)
              [stops emitting when demand reaches 0]
Subscriber -> Subscription.request(1)
Publisher  -> onNext(C)
Publisher  -> onComplete()
```

Key points:

1. `request(n)` counts **items**, not bytes, TCP packets, or "send *n* HTTP responses". One item could be a 200-byte DTO or a 1 MiB `DataBuffer`.
2. A compliant publisher never emits more `onNext` signals than total unfulfilled demand; invalid requests such as `request(0)` are protocol errors. Terminal signals (`onComplete`/`onError`) end the subscription.
3. `cancel()` asks upstream to stop work if possible. It is a **cooperative** signal and cannot undo already-committed side effects.
4. Operators in Reactor act as subscribers to upstream and publishers to downstream, so demand signals are adjusted at each stage.
5. Demand is **not** a cap on objects created everywhere: operator prefetch, queues, codecs, network buffers, hot sources, or driver libraries can still hold data in memory.

`Mono<T>` emits at most one value; `Flux<T>` emits 0..N values. Both implement `Publisher`; merely returning `Flux` does not prove a pipeline is non-blocking or well-bounded in resources.

### Demonstrating Demand with Reactor

```java
Flux<Integer> source = Flux.range(1, 5)
    .doOnRequest(n -> log.debug("upstream requested {}", n))
    .doOnCancel(() -> log.debug("cancelled"));

StepVerifier.create(source, 0)
    .expectSubscription()
    .thenRequest(2)
    .expectNext(1, 2)
    .thenRequest(3)
    .expectNext(3, 4, 5)
    .verifyComplete();
```

`Flux.range` is a **cold, synchronous, demand-respecting** source: it does not pre-allocate five separate items before they are requested. This test proves a local Reactor chain honors demand; it does **not** prove an HTTP client can ask a server for exactly 2 JSON objects using a standard header.

## 3. Backpressure Is Not Network Flow Control

| Mechanism | Unit / Layer | Effect and Limits |
| --- | --- | --- |
| **Reactive Streams** | `request(n)` by item between Publisher/Subscriber | Regulates internal signals; does not bound all queues/bytes |
| **TCP flow control** | Byte-based receive window on a connection | Slows byte transmission; does not tell DB a record finished processing |
| **HTTP/2 flow control** | `DATA` frames per stream/connection | Bounds bytes per hop, not JSON object counts |
| **Rate/admission limiting** | Request, tenant, and concurrency quotas | Rejects excess new load (429/503); does not replace stream demand |
| **Bounded buffer** | Queue bounded by items/bytes | Absorbs brief spikes; when full, must wait, drop, or fail |

```mermaid
flowchart LR
    DB["DB / broker"] --> FLUX["Flux operators"]
    FLUX --> NET["Reactor Netty"]
    NET --> PROXY["Proxy buffers"]
    PROXY --> HTTP["HTTP client"]
    HTTP --> APP["UI / consumer"]
    APP -. "internal request(n)" .-> HTTP
    NET -. "TCP / HTTP2 flow control" .-> PROXY
    FLUX -. "demand when source supports it" .-> DB
```

**There is no standard HTTP header asking for "the next 5 JSON objects".** A proxy can read quickly from the origin and buffer data while the client reads slowly; the origin sees the proxy accepting bytes and has no idea how many events the UI has processed. HTTP/1.1 relies on TCP flow control; HTTP/2 adds stream/connection windows, yet neither equals a business-level ACK.

## 4. Demand Propagation in WebFlux Is Conditional

WebFlux response writers can propagate demand upstream to the publisher; cooperative sources such as `Flux.range` or capable reactive drivers will emit at that pace. However, there is **no end-to-end guarantee** when:

- Operators such as `flatMap`, `publishOn`, `buffer`, or codecs use **prefetch/queues**; buffered items at a stage may exceed demand.
- **Cold** sources emit per subscription and usually pause on demand/cancel; **hot** sources from sockets, brokers, or sinks may keep generating events.
- Drivers fetch in batches, buffer internally, or cannot pause; actual behavior must be measured.
- Serializers, TCP send buffers, or buffering/compressing proxies/CDNs decouple client delivery from `onNext`.

```java
// Cold: each subscriber gets its own sequence, respecting demand.
Flux<Integer> cold = Flux.range(1, 1_000);

// Scheduler-driven ticks, not a durable event queue.
Flux<Long> ticks = Flux.interval(Duration.ofMillis(10));
```

`Flux.interval` can emit an overflow error if ticks fire without demand. Never use it as a lossless source for payments or audits. Data requiring completeness and ordering needs durable logs, cursors/replay, and checkpoints—not an in-memory Reactor buffer.

## 5. REST Streaming: NDJSON Differs from SSE and Standard JSON

A standard `application/json` response with a single JSON array usually requires completing the array before conventional clients parse it. To process objects as they arrive, use **NDJSON** (one JSON object per line) or **Server-Sent Events** (SSE).

| Format | Content-Type | Best For | Watch Out For |
| --- | --- | --- | --- |
| JSON object/array | `application/json` | Small finite results | Client may have to buffer everything to parse |
| NDJSON | `application/x-ndjson` | Large finite record sets, one JSON per line | A single line can span multiple TCP packets; needs a streaming parser |
| SSE | `text/event-stream` | Server -> browser event feeds, IDs/reconnect | Long-lived connections; events may be lost without replay |
| WebSocket | Separate upgraded protocol | Bidirectional interaction | Requires dedicated queue/flow control and message policies |

NDJSON illustration:

```http
GET /orders/events?limit=3 HTTP/1.1
Accept: application/x-ndjson
Authorization: Bearer <access-token>

HTTP/1.1 200 OK
Content-Type: application/x-ndjson
Cache-Control: private, no-store

{"sequence":101,"eventType":"CREATED","orderId":"ord-1"}
{"sequence":102,"eventType":"PAID","orderId":"ord-1"}
{"sequence":103,"eventType":"CREATED","orderId":"ord-2"}
```

This example omits HTTP/1.1 framing; in practice chunked transfer encoding may be used when `Content-Length` is unknown. HTTP/2 uses `DATA` frames and **never** `Transfer-Encoding: chunked`. One NDJSON line does not equate to one packet or one HTTP chunk; proxies and receivers may still buffer.

SSE illustration:

```http
GET /orders/notifications HTTP/1.1
Accept: text/event-stream

HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache

id: 101
event: order-updated
data: {"sequence":101,"orderId":"ord-1","status":"PAID"}

: keep-alive

```

Clients can reconnect with `Last-Event-ID`, but that **only helps if the server stores and can replay events by ID**. An in-memory `Flux.interval` provides no history to a disconnected client. Heartbeats, timeouts, proxy compatibility, and max concurrent connections must all be designed.

**Never promise real-time delivery based on Content-Type alone:** a reverse proxy can buffer, encoders can batch items, and client decoders can lag. Test over a real network path to verify per-item latency.

## 6. WebFlux Server: Return Flux Without Pre-Building a List

Spring Boot 3 / Spring WebFlux / Java 17+ example returning order events as NDJSON; the repository abstracts a source supporting reactive backpressure (such as an appropriate R2DBC driver). `findByTenantAfter` must query by **tenant and deterministic ordering**, never letting callers pick another tenant via query parameters.

```java
record OrderEventDto(long sequence, String eventType, String orderId) {}
record OrderEvent(long sequence, String eventType, String orderId) {
    OrderEventDto toDto() {
        return new OrderEventDto(sequence, eventType, orderId);
    }
}

@RestController
@RequestMapping("/orders")
class OrderEventController {
    private final ReactiveOrderEventRepository events;
    private final TenantAuthorization authorization;

    OrderEventController(
        ReactiveOrderEventRepository events,
        TenantAuthorization authorization
    ) {
        this.events = events;
        this.authorization = authorization;
    }

    @GetMapping(path = "/events",
                produces = MediaType.APPLICATION_NDJSON_VALUE)
    Flux<OrderEventDto> list(
        @RequestParam(defaultValue = "100") int limit,
        @RequestParam(defaultValue = "0") long after,
        Principal principal
    ) {
        if (limit < 1 || limit > 1_000 || after < 0) {
            throw new ResponseStatusException(
                HttpStatus.BAD_REQUEST, "Invalid limit/after");
        }
        String tenant = authorization.requireTenant(principal);
        return Flux.defer(() ->
            events.findByTenantAfter(tenant, after)
                .take(limit)
                .map(OrderEvent::toDto)
        );
    }
}
```

If the repository loads all 100,000 rows into an in-memory `List` before wrapping it in a `Flux`, this controller **does not solve upstream buffering**. Use keyset/cursor queries, row limits, demand-aware drivers, and bounded record sizes. Pagination remains useful when clients need resume and snapshots; streaming does not replace pagination/cursor strategies.

**Note on errors:** validation, access checks, and admission control should fail **before the response starts emitting body bytes**. If a stream emits several lines and then hits a DB failure, the server normally cannot retroactively switch status 200 to 503 or emit a complete Problem Details JSON body; the connection may abort abnormally. Clients must detect incomplete streams and use cursors/checkpoints to retry safely.

## 7. WebClient: Consume at Processing Pace, Not `collectList()`

A WebFlux client can read NDJSON as `Flux<OrderEventDto>` instead of loading the entire body into RAM. For workloads writing each event to a database, process sequentially and **request more only after the prior item finishes**:

```java
@Component
class OrderFeedConsumer {
    private final WebClient client;
    private final AsyncEventProcessor processor;

    OrderFeedConsumer(WebClient client, AsyncEventProcessor processor) {
        this.client = client;
        this.processor = processor;
    }

    Mono<Void> consumeOnePage() {
        return client.get()
            .uri("/orders/events?limit=1000")
            .accept(MediaType.APPLICATION_NDJSON)
            .retrieve()
            .bodyToFlux(OrderEventDto.class)
            .limitRate(16)
            .concatMap(processor::persistIdempotently, 1)
            .then()
            .timeout(Duration.ofMinutes(2));
    }
}
```

In this example, `AsyncEventProcessor.persistIdempotently` returns `Mono<Void>`, is non-blocking, and uses the event ID to prevent duplicate side effects on replay. `concatMap(..., 1)` processes items one at a time in order; `limitRate(16)` shapes demand between Reactor operators—it **does not send an HTTP header telling the server to return 16 JSON objects**. `timeout` on the final **completing Mono** is an overall deadline for this consumption pass, not a guarantee that the HTTP server stops all side effects.

Pitfalls:

- `collectList()` accumulates the entire stream before returning; never do this on unbounded sources or very large files.
- `block()`/`blockLast()` in WebFlux request handlers stalls the event loop; use blocking only at permitted application boundaries, never inside reactive request processing.
- `retrieve()` turns 4xx/5xx into WebClient errors by default; handle 429/503 and `Retry-After` per policy, separately from errors occurring **mid-stream**.
- `limitRate` does not bound the byte size of one JSON record, total response bytes, connection duration, or total concurrent jobs across the service.
- Subscriptions should be managed by the application or framework lifecycle; never call `subscribe()` arbitrarily in controllers to launch "fire-and-forget" tasks without cancellation or observability.

If parallel processing is acceptable, `flatMap(processor::persistIdempotently, 8)` sets concurrency to 8; **completion order may change**. If the domain requires strict ordering, `concatMap` is clearer. Never raise concurrency just to push a bottleneck onto the database.

## 8. Use Operators to Bound Capacity, Not Hide Data Loss

| Reactor Mechanism | Effect | Risk / Trade-off |
| --- | --- | --- |
| `limitRate(32)` | Shapes upstream demand in batches | Not a QPS/byte limit or quota |
| `concatMap(fn, 1)` | Sequential per-item processing | Lower throughput, preserves order |
| `flatMap(fn, 8)` | Up to ~8 concurrent inner operations | May reorder; each inner still buffers |
| `flatMapSequential(fn, 8)` | Concurrent execution, emits in original order | May buffer results waiting on slow items |
| `onBackpressureBuffer(128)` | Bounded queue for sources ignoring demand | Errors when full; **does not throttle a hot producer** |
| `onBackpressureDrop()` | Drops items when downstream lags | Loses events; valid only if business allows it |
| `onBackpressureLatest()` | Keeps only the latest pending state | Suits gauges/UI snapshots, not transactions |
| `onBackpressureError()` | Errors when demand is lacking | Requires retry/replay contract; does not self-heal |

Example feed carrying **only online user counts**, where dropping stale updates is acceptable:

```java
Flux<OnlineCount> liveGauge = liveMetricsFeed()
    .onBackpressureLatest()
    .doOnDiscard(OnlineCount.class, dropped ->
        metrics.recordDroppedSnapshot());
```

Conversely, for `OrderPaid`, `MoneyTransferred`, or audit logs, **never** use drop/latest to "fix errors". You need durable sources with offsets, consumer checkpoints, idempotency, replay, and retry budgets; when falling behind, shed load or pause the consumer via the broker's protocol.

A buffer of 128 **items** can still be huge if each item is several MiB. Bound both **record counts and byte sizes** in the API contract alongside queue length, heap, and concurrency. In some operators, downstream demand can trigger larger upstream prefetch than expected; verify real operator semantics and measure queued items rather than guessing from method names.

### Why `onBackpressureBuffer` Is Not a Durable Queue

`onBackpressureBuffer(128)` holds data **in-process**. If the producer continues outpacing downstream, the buffer fills and the pipeline can fail; if the process restarts, uncommitted items vanish. Never use it in place of Kafka/Redis Streams, a database outbox, or a job queue when **at-least-once delivery** is required.

## 9. HTTP Request Bodies: Backpressure Does Not Replace Upload Limits

Backpressure is often discussed for response streaming, but WebFlux also consumes request bodies as publishers. When a client uploads rapidly, TCP/HTTP/2 flow control and Reactor Netty can throttle socket reads; however, the server must still enforce:

- Limits on **total request size**, part sizes, part counts, and upload concurrency at the gateway/server.
- JSON/string codecs may **buffer data**; `@RequestBody Mono<LargeDto>` does not guarantee field-by-field streaming or low RAM.
- With `Flux<DataBuffer>`, buffers may be pooled; manual handling requires understanding **reference counting, retain/release** to avoid leaks or double releases. Prefer APIs like `DataBufferUtils` with verified lifecycles.
- Read bodies in a single pass; do not silently `cache()`, `collectList()`, or retry-resubscribe a one-shot body source.
- Perform auth and quota checks early; do not wait until an enormous payload is parsed before rejecting the caller.

Illustrative setting for codec buffer limits when codecs **must aggregate data**:

```yaml
spring:
  codec:
    max-in-memory-size: 256KB
```

`max-in-memory-size` is **not a total upload byte limit across all body types/codecs**; enforce separate HTTP request limits. Many streaming formats allow individual elements below the threshold while the overall stream grows huge. Rate limits, timeouts, tenant quotas, and cancellation policies must live at their appropriate layers.

## 10. Never Block the Event Loop: `boundedElastic` Is Only an Isolation Zone

WebFlux typically uses a small number of event-loop threads for network I/O. If callbacks execute blocking JDBC, `Thread.sleep`, heavy file I/O, or synchronous HTTP calls, those threads cannot serve other connections. Backpressure **does not free an event loop that is blocked**.

When a blocking library must be used during migration:

```java
@GetMapping("/legacy-reports/{id}")
Mono<LegacyReportDto> getLegacy(
        @PathVariable String id, Principal principal) {
    String tenant = authorization.requireTenant(principal);
    return Mono.fromCallable(
            () -> blockingReportDao.loadAuthorized(tenant, id))
        .subscribeOn(Schedulers.boundedElastic());
}
```

This snippet lives inside a controller with injected `authorization` and `blockingReportDao`; imports/DI are omitted. `boundedElastic` moves blocking calls onto a bounded pool—it **does not make them non-blocking**. Excessive load can still exhaust the pool or queue; add timeouts, circuit breakers/concurrency caps, and latency metrics. For sustained high-load workloads, prefer R2DBC/truly reactive drivers or background job queues.

With reactive Spring Security, **do not rely on ThreadLocal security contexts** across scheduler switches; use Reactor Context and framework context propagation properly and test it. Never log raw credentials or sensitive payloads while running on worker pools.

## 11. Slowing Down Under Overload: Admission Control and HTTP Statuses

Backpressure only throttles an already-accepted pipeline. If a server accepts 2,000 concurrent streams, every "demand-compliant" stream can still exhaust DB connections and memory. When safe capacity is exceeded, **reject early or offload work to a durable queue**.

| Situation | API Choice |
| --- | --- |
| Caller exceeded quota/request rate | `429 Too Many Requests`, optionally with `Retry-After` |
| Service temporarily lacks capacity | `503 Service Unavailable`, optionally with `Retry-After` |
| Body too large | `413 Content Too Large` with explicit limits |
| Query takes minutes, durable result needed | `202 Accepted` + job/status resource instead of holding an endless stream |
| Client cancelled stream | Cancel upstream/release resources; do not always treat as a business failure |

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 10
Content-Type: application/problem+json
Cache-Control: no-store

{"type":"https://api.example.test/problems/rate-limit",
 "title":"Rate limit exceeded","status":429}
```

`Retry-After` signals a **wait duration**, not permission to retry every `POST` or stream blindly. Clients need backoff/jitter, deadlines, and idempotency when side effects exist. Per-tenant rate limits, active stream quotas, and backend semaphores play a different role from `limitRate`.

**Response commit boundary:** if admission control returns 429/503 **before the response stream begins**, the client receives the right status. Once NDJSON lines have started streaming under status 200, a backend failure cannot rewrite the status; handle termination/recovery per format instead of injecting an unexpected Problem Details JSON object into an NDJSON stream as if it were a business event.

## 12. Cancellation, Disconnects, and Replaying Data

When a mobile client closes a screen, drops network, or cancels a subscription, WebFlux can propagate `cancel()` upstream and free DB cursors or HTTP connections. Never assume this guarantees **all initiated work stops or rolls back**: committed side effects cannot be undone, hot sources may keep emitting, and proxies may mask the true client disconnect.

Observe lifecycle safely without altering data:

```java
Flux<OrderEventDto> feed = events.findByTenantAfter(tenant, cursor)
    .map(OrderEvent::toDto)
    .doOnCancel(() -> metrics.countCancelledFeed())
    .doFinally(signal -> metrics.recordTerminalSignal(signal.name()));
```

`doFinally` executes on complete/error/cancel; never log individual sensitive records. For critical record processing, advance checkpoints **only after downstream durably processes the item**, not when the server calls `onNext` or writes bytes to a socket. HTTP has no built-in ACK proving a JSON object was durably applied by the client's UI or DB.

### SSE and `Last-Event-ID`

For notification feeds requiring reconnects, use:

```java
@GetMapping(path = "/orders/notifications",
            produces = MediaType.TEXT_EVENT_STREAM_VALUE)
Flux<ServerSentEvent<OrderNotice>> notifications(
        @RequestHeader(value = "Last-Event-ID", required = false)
            String afterId,
        Principal principal) {
    String tenant = authorization.requireTenant(principal);
    return notificationLog.replayAndFollow(tenant, afterId)
        .map(n -> ServerSentEvent.<OrderNotice>builder(n.payload())
            .id(n.id()).event("order-updated").build());
}
```

`notificationLog.replayAndFollow` is an abstraction that must stitch **replay from a durable log** seamlessly to **live tailing** without gaps that lose events. On reconnect, duplicates can occur: use monotonic/stable IDs, idempotent consumers, and clear retention rules. For UI state that tolerates missed updates, you can deliberately keep only the latest snapshot and re-GET current state; for transactions, drops are unacceptable.

## 13. Security and Monitoring for Long-Lived Streams

| Risk | Mitigation |
| --- | --- |
| Cross-tenant data access | AuthN/AuthZ before streaming; filter tenant in repository |
| Too many connections/queues | Concurrent stream quotas, bounded buffers, idle/max-duration timeouts |
| Oversized events/JSON | Cap bytes/record, JSON depth, total request size, codec memory |
| Private data cached or logged | Proper `Cache-Control`, PII masking, CORS/cookie policies |
| SSE reconnect and lost events | Revalidate permissions, durable log, replay window, and event IDs |
| Disconnects/cancellations | Release DB cursors/sockets; never rely on cancel for rollback |

CORS is not authorization. Keep access tokens out of URLs and logs, and never retain pooled `DataBuffer`s beyond their lifecycle. Monitor active streams, duration, cancellations, bytes/s, event lag, queue occupancy, 429/503 counts, and event-loop latency. Use route templates and error categories in metric labels—**never** order/user IDs, raw cursors, or tokens. Writing bytes over HTTP does not confirm durable UI processing.

## 14. Testing: Local Demand vs. HTTP Are Two Different Levels

### 14.1. `StepVerifier` Verifying Demand/Cancellation

```java
@Test
void coldSourceEmitsOnlyWhenRequested() {
    AtomicLong demand = new AtomicLong();
    Flux<Integer> source = Flux.range(1, 4)
        .doOnRequest(demand::addAndGet);

    StepVerifier.create(source, 0)
        .expectSubscription()
        .thenRequest(1)
        .expectNext(1)
        .thenRequest(2)
        .expectNext(2, 3)
        .thenCancel()
        .verify();

    assertEquals(3L, demand.get());
}
```

This test uses Reactor Test and project `AtomicLong`/JUnit imports. In complex operator chains, requests may be reshaped by prefetch; do not assert every intermediate stage receives exact 1/2 demands. This test proves a **cold Publisher honors demand**, not that TCP packets arrive one-for-one per item.

### 14.2. `WebTestClient` Verifying HTTP Streaming

```java
@Test
void ndjsonFeedReturnsThreeEvents() {
    FluxExchangeResult<OrderEventDto> response =
        webTestClient.get()
            .uri("/orders/events?limit=3")
            .accept(MediaType.APPLICATION_NDJSON)
            .exchange()
            .expectStatus().isOk()
            .expectHeader()
                .contentTypeCompatibleWith(MediaType.APPLICATION_NDJSON)
            .returnResult(OrderEventDto.class);

    StepVerifier.create(response.getResponseBody(), 0)
        .thenRequest(1).expectNextCount(1)
        .thenRequest(2).expectNextCount(2)
        .verifyComplete();
}
```

The fixture needs a security context/tenant and a repository emitting three events. `WebTestClient` may decode/buffer under the hood; these assertions prove the client received three DTOs and completed, **not** that the server paused querying precisely after the first item. To test anti-buffering, combine demand-recording fake sources, memory/heap metrics, and integration tests through Reactor Netty/proxies with slow-reading clients.

| Test Case | Expectation |
| --- | --- |
| Cold source, `request(0)` then `request(2)` | No over-emission; cancellation stops subscription |
| `flatMap` concurrency 8 | Active inner jobs stay bounded; out-of-order completion tolerated |
| `onBackpressureBuffer(2)` with fast source | Overflow follows policy; no unbounded RAM growth |
| Slow NDJSON reader | Buffers/memory stay within budget; no thousands of queued futures |
| Client cancels mid-stream | Cursor/connection released; checkpoint not advanced prematurely |
| Fast hot source | Defined drop/latest/error or replay behavior verified |
| Client disconnects and SSE reconnects | `Last-Event-ID` loses no events; duplicates handled idempotently |
| Cross-tenant stream GET | 403/404 per policy; zero event leaks |
| Concurrent stream quota exceeded | 429/503 before body starts, optional `Retry-After` |
| Oversized JSON record/file | No OOM; 413/4xx per policy when still pre-commit |
| Source errors after emitting 200 | Client detects truncation and resumes safely instead of treating as complete |
| Legacy blocking DAO | Does not block event loop; `boundedElastic` bounded and metered |

## 15. Practice Exercise: Event Feed for 10,000 Clients

**Context:** `GET /orders/events?after=<cursor>` returns tenant order events over NDJSON. There are 10,000 clients reading at varying speeds. `PAID` events **must never be lost**; an open-orders count metric for a dashboard may drop stale snapshots. A gateway may buffer data.

**Deliverables:**

1. Diagram the path from DB/durable log -> `Flux` -> Reactor Netty -> gateway -> client; mark where `request(n)` applies and where only TCP/HTTP/2 flow control exists.
2. Write a Spring WebFlux NDJSON GET endpoint with record-count caps, cursors, tenant authorization, active stream quotas, and durable history for resume.
3. Write a `WebClient` consumer using `concatMap` or bounded `flatMap`, without `collectList()` or `block()` on the event loop.
4. Choose a **no-drop** policy for `PAID` (replay + durable checkpoint) and deliberate **latest/drop** for the dashboard gauge. Explain what happens when buffers fill.
5. Define HTTP 429/503, `Retry-After`, deadlines, timeouts, and cancellation; ensure clients do not retry infinitely or duplicate side effects.
6. Test `StepVerifier` demand, `WebTestClient` NDJSON, slow clients, disconnects, overflow, and cross-tenant access. Measure active streams, buffer occupancy, latency, and event loss.

**Grading Rubric (100 points):** Reactive Streams semantics 20; HTTP/proxy boundaries 20; buffer/replay policy and domain correctness 25; Spring/WebClient/tests 25; security/observability 10.

## 16. Self-Check Questions

1. Does `request(5)` mean five Reactor items or five HTTP requests?
2. Why does returning `Flux<T>` not automatically guarantee non-blocking execution or bounded RAM?
3. How does TCP/HTTP/2 flow control differ from business ACKs and quotas?
4. How can proxy buffering hide a slow-reading client?
5. Why does `onBackpressureLatest` fit a gauge but not `OrderPaid` events?
6. How does `limitRate` differ from a rate limiter, active stream quota, and 429?
7. Why does `@RequestBody Mono<Dto>` not replace body size limits?
8. How are errors handled after emitting HTTP 200 and several NDJSON lines?
9. What mechanism does SSE `Last-Event-ID` require to avoid losing events?
10. What demand does `StepVerifier` prove, and what HTTP behavior does `WebTestClient` verify?

**Takeaway:** Reactive Streams backpressure is an **item-based demand contract within a single pipeline**, not an end-to-end HTTP guarantee or a memory cap. Across TCP, HTTP/2, proxies, and clients, you must pair capable sources with bounded queues/concurrency, quotas, authorization, cancellation/timeouts, replay/checkpoints, and real-network testing. `Flux` alone never guarantees immunity to overload or event loss.
