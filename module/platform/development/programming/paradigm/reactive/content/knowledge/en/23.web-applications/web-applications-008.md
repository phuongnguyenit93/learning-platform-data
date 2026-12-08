# Backpressure Across the HTTP Boundary and Protocol Limits

In **REACTIVE_PROGRAMMING**, `Mono` and `Flux` transmit data asynchronously through the `Publisher–Subscriber` contract. A Subscriber can request a number of elements via `request(n)`, enabling upstream to regulate how much data is emitted. When a pipeline crosses a web application, data must also pass through the HTTP server/client, sockets, TCP or QUIC, proxies, and operating system buffers.

The critical point is that **HTTP does not directly transmit Reactive Streams `request(n)` signals over the network**. Network layers have their own flow-control mechanisms, usually measured in bytes or transport windows. Spring WebFlux and Reactor Netty can coordinate a Publisher's demand with transport read/write readiness, but buffers in clients, servers, proxies, and the kernel prevent backpressure from always propagating intact from the end consumer to the remote producer.

## 1. Two Different Regulation Layers

Reactive Streams and HTTP flow control both help prevent sending data faster than the receiver can accept, yet they operate at different layers:

| Mechanism | Unit of Regulation | Scope | Primary Signals |
|---|---|---|---|
| Reactive Streams backpressure | Elements (`onNext`) | Between Publisher and Subscriber in a pipeline | `Subscription.request(n)` and `cancel()` |
| TCP flow control | Bytes | Between two TCP endpoints | Receive window and ACK |
| HTTP/2 flow control | Bytes per stream and connection | HTTP/2 streams on a connection | WINDOW_UPDATE and window sizes |
| HTTP/3 flow control | Bytes per QUIC stream and connection | QUIC streams | MAX_DATA and MAX_STREAM_DATA |
| Application rate limit | Requests or operations per time interval | API or business domain | Token bucket, quota, 429/Retry-After |

For instance, a Subscriber calling `request(10)` means it is ready to receive at most ten more elements under the Reactive Streams contract. This is not equivalent to opening a network window large enough for ten messages. Each message can vary in size; transport typically controls bytes and does not understand the semantics of a Java object.

Conversely, available space in a TCP receive window does not mean the Subscriber has requested more elements. A socket may receive and hold bytes in a buffer while the application has not yet decoded or consumed them.

## 2. HTTP Has No Reactive Streams request(n) Field

Within a single Java process, a `Flux<T>` can propagate demand backward through operators to the source. When crossing HTTP, requests and responses are expressed as messages, headers, and bodies according to the HTTP protocol. There is no standard header equivalent to `Subscription.request(64)` for individual elements of a typical response.

Therefore, do not infer that:

- A client calling `request(1)` guarantees the remote server produces only one record.
- `limitRate(32)` on one side forces the producer on the other side to emit only 32 elements at a time.
- A full TCP window guarantees the server application knows the Java Subscriber lacks demand.
- HTTP chunked transfer automatically provides element-level backpressure.

Frameworks and connectors can translate demand state into pausing socket reads, throttling writes, or cancelling requests. That is coordination across multiple implementation layers, not a `request(n)` signal transmitted verbatim over HTTP.

## 3. How Do HTTP/1.1, HTTP/2, and HTTP/3 Control Data Transfer?

### HTTP/1.1 and TCP

HTTP/1.1 typically uses a TCP connection for one active exchange at a time on that connection, aside from rarely used pipelining. TCP regulates bytes with a receive window. If the receiver reads slowly, the TCP buffer can fill and the receive window shrinks, causing the sender to slow down or wait.

Chunked transfer encoding splits a body into chunks to transmit content whose length is not known upfront. Chunks are a body-framing mechanism, not an element-level demand mechanism. The application still must manage decoding, buffering, and consumption speed itself.

### HTTP/2

HTTP/2 multiplexes multiple streams over a single connection. It has flow control at two levels: per-stream windows and a connection-wide window. This allows one stream to be throttled without necessarily halting every other stream on the connection.

HTTP/2 windows are measured in bytes. They do not know how many business objects an `Event` element in `Flux<Event>` represents; mapping between frames, bytes, and elements happens at the codec/application layer.

### HTTP/3

HTTP/3 runs over QUIC. QUIC provides flow control for the connection and individual streams while handling transport over UDP. Windows still govern how many bytes can be sent before new limits must be advertised; they do not replace Publisher-level demand.

## 4. Backpressure When the Server Emits Streaming Responses

Spring WebFlux allows controllers to return `Flux` to emit responses element by element, such as NDJSON or Server-Sent Events (SSE):

```java
@RestController
class EventController {

    private final EventService eventService;

    EventController(EventService eventService) {
        this.eventService = eventService;
    }

    @GetMapping(value = "/events", produces = MediaType.APPLICATION_NDJSON_VALUE)
    Flux<EventView> events() {
        return eventService.stream()
            .limitRate(64)
            .map(EventView::from);
    }
}
```

`limitRate(64)` shapes how Reactor splits demand sent upstream within the server's pipeline. It can help bound how many elements are prefetched from `eventService`, depending on operators and sources. It does not set a 64-messages-per-second quota, nor does it send a `request(64)` command over HTTP to a remote producer.

When a client reads the response slowly, WebFlux/the connector can pace writes based on channel writability and subscription state. However, data may still reside in operator queues, Netty buffers, kernel socket buffers, reverse proxies, or client libraries. Therefore, bound buffers where the application has control and measure end-to-end behavior across the full path.

## 5. Backpressure When the Server Receives Streaming Request Bodies

For large or stream-shaped request bodies, avoid collecting the entire body into a collection if the business logic can process element by element. An endpoint receiving NDJSON can accept `Flux<EventInput>`:

```java
@PostMapping(
    path = "/events/import",
    consumes = MediaType.APPLICATION_NDJSON_VALUE
)
Mono<Void> importEvents(@RequestBody Flux<EventInput> events) {
    return events
        .limitRate(64)
        .flatMap(eventService::store, 8)
        .then();
}
```

`flatMap(..., 8)` limits at most eight inner Publishers running concurrently at that operator. `limitRate(64)` shapes upstream demand in batches. If `store` is asynchronous and respects cancellation, the pipeline can throttle body consumption when storage tasks are slow.

This is an application-layer limit. Before the controller receives `EventInput`, bytes may already have been read into socket buffers, Netty buffers, or codec buffers. If an upstream proxy already buffered the entire request body, the controller's demand does not make the proxy hand back buffered bytes. Check buffering settings and body limits at ingress/reverse proxies when handling large uploads.

## 6. Do Not Inadvertently Buffer Large Bodies in Memory

Operations such as `collectList()`, `DataBufferUtils.join(...)`, or decoding a large body into a single object may require holding large amounts of data in memory. They are suitable when body size is bounded and the application genuinely needs all content at once.

For large streams, prefer element-by-element or buffer-by-buffer processing. If the API must aggregate, enforce explicit size bounds. For example, Spring codecs can configure `maxInMemorySize` for cases requiring buffered decoding:

```java
ExchangeStrategies strategies = ExchangeStrategies.builder()
    .codecs(codecs -> codecs.defaultCodecs()
        .maxInMemorySize(256 * 1024))
    .build();

WebClient client = WebClient.builder()
    .exchangeStrategies(strategies)
    .build();
```

This limit applies to decoding paths that must buffer content in the codec; it is not a total-byte limit across all streaming responses. For streams decoded and consumed element by element, also review bounds in operators, queues, clients, and proxies.

When working directly with pooled `DataBuffer` instances, manage ownership and release buffers once consumed or discarded. Do not hold buffers in collections indefinitely or release a buffer while downstream still holds references to its memory.

## 7. Clients Reading Responses Slowly

A WebClient consumer can read a response as a `Flux` and shape demand on the application side:

```java
Flux<EventView> events = webClient.get()
    .uri("/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .retrieve()
    .bodyToFlux(EventView.class)
    .limitRate(32);
```

`limitRate(32)` affects the demand the client-side Reactor pipeline sends to the decoder/source. It does not guarantee the remote server knows the number 32 or immediately stops creating events. If the client stops reading, transport flow control can slow byte delivery; buffers in the server, proxies, and network can still hold previously sent data.

If the consumer no longer needs the response, cancel the subscription. For example, `take(100)` completes after 100 elements and requests upstream cancellation:

```java
Flux<EventView> firstHundred = events.take(100);
```

Cancellation can cause the client to close or stop reading the response. The server may detect peer closure or stream reset and halt corresponding work, though detection timing depends on transport, proxies, and how the server handles disconnects.

## 8. Buffers in Proxies and Gateways Can Alter Behavior

An HTTP path usually involves more than two endpoints:

```text
Producer
   |
   v
HTTP server / Reactor Netty
   |
   v
Ingress / reverse proxy / API gateway
   |
   v
Network buffers
   |
   v
HTTP client / decoder
   |
   v
Reactive Subscriber
```

Each layer can read ahead and buffer data. A reverse proxy may buffer the request body before forwarding upstream, or buffer the response before sending to the client. In that case, a slow client does not necessarily slow down the application producer right away; the proxy may keep accepting and holding data until its buffer fills.

For streaming responses, inspect the proxy's response-buffering features and configure them accordingly. For uploads, inspect request buffering, body limits, timeouts, and temporary disk/memory capacity. Exact configuration names depend on the ingress/gateway product in use; do not assume WebFlux can control proxy queues.

If true streaming is required, verify that data is forwarded element by element or chunk by chunk and that proxies do not gather the entire body before forwarding. Test directly across a production-like path rather than only invoking controllers in unit tests.

## 9. HTTP Streaming Does Not Mean Every Protocol Shares the Same Flow Control

Several common transport styles have distinct characteristics:

| Transport Style | Data Framing | Regulation and Limits |
|---|---|---|
| Standard HTTP response | Single response body | TCP/HTTP transport flow control; no per-element demand on the wire |
| NDJSON | One JSON document per line | Application-layer framing; flow control still handled by transport and buffers |
| Server-Sent Events | Text events in SSE format | Unidirectional server-to-client streaming; no `request(n)` in SSE |
| WebSocket | Bidirectional messages over connection | Transport flow control; requires app-level ACK/credit rules to bound business messages |
| gRPC streaming | gRPC messages over HTTP/2 | Flow control in gRPC and HTTP/2; gRPC APIs can let applications control message receipt |

NDJSON and SSE help applications split a body into incrementally processable units. They do not themselves define element-level demand. WebSocket also does not automatically know whether a consumer has finished processing a message; if the business logic must bound outstanding messages, both sides may need an acknowledgment or credit protocol.

gRPC provides flow control for streaming RPCs and exposes APIs to manage message receipt. Those are gRPC semantics built atop HTTP/2, not a standard HTTP response having `Subscription.request(n)` natively.

## 10. Combining Backpressure with Application Load Limits

Backpressure does not replace service-protection limits. An endpoint should combine multiple mechanisms as required:

- **Demand/prefetch:** regulates how many elements are requested ahead between Publishers in the same process.
- **Concurrency:** limits active downstream operations, such as `flatMap(mapper, 8)`.
- **Bounded buffers:** absorb short bursts with explicit overflow policies.
- **Rate limits:** limit requests per second or per time window.
- **Admission control:** reject early once the system reaches its in-flight work threshold.
- **Timeouts/deadlines:** bound wait times and avoid holding resources indefinitely.
- **Gateway quotas:** protect services against request volume from multiple clients.

For example, an endpoint can bound concurrency and timeouts for storage operations:

```java
Mono<Void> importEvents(Flux<EventInput> events) {
    return events
        .flatMap(
            event -> eventService.store(event)
                .timeout(Duration.ofSeconds(3)),
            8,
            1
        )
        .then();
}
```

At most eight store operations are active at this operator; each inner Publisher has prefetch 1. Timeout bounds the duration of each store operation. This is neither a requests-per-second rate limit nor a cap on total bytes a proxy may buffer.

If the server is overloaded, it can return `429 Too Many Requests` for per-client/quota limits or `503 Service Unavailable` when capacity is temporarily exhausted. When possible, include `Retry-After` so clients know when to retry appropriately. Avoid immediately retrying every 429/503 error, as many clients retrying together can amplify load.

## 11. Cancellation, Timeout, and Disconnect

These three conditions are related but not identical:

- **Cancellation:** an in-process Subscriber requests cancelling its subscription. This is a signal in the Reactive Streams contract.
- **Timeout:** an operator or transport layer terminates an operation for exceeding a deadline; typically triggers upstream cancellation and a downstream timeout error signal.
- **Client disconnect:** the network connection or stream is closed/reset. The server framework detects the event and cancels or stops response writing as supported by its implementation.

When the server receives a disconnect, active work must be able to stop or release resources. If the pipeline launched a non-cancelable task, it may continue running even though the client is no longer awaiting the result. Therefore, downstream operations should respect cancellation, set timeouts, and manage resources with `usingWhen` or equivalent mechanisms.

Do not assume every initiated side effect is undone when the client disconnects. A database transaction may already have committed before the server began emitting the response. For writes, design idempotency and explicit transaction states so clients do not create duplicate data on retry.

## 12. Testing Publisher-Level Demand vs. Real HTTP Behavior

A unit test with `StepVerifier` can verify that a service Publisher honors demand:

```java
StepVerifier.create(eventService.stream(), 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNextMatches(EventView::isValid)
    .thenRequest(1)
    .expectNextMatches(EventView::isValid)
    .thenCancel()
    .verify();
```

This test verifies the Publisher inside the JVM. It does not prove proxies, TCP, or HTTP clients propagate flow control at the exact same pace.

For HTTP endpoints, `WebTestClient` can verify streaming responses and consume the body element by element:

```java
FluxExchangeResult<EventView> result = webTestClient.get()
    .uri("/events")
    .accept(MediaType.APPLICATION_NDJSON)
    .exchange()
    .expectStatus().isOk()
    .returnResult(EventView.class);

StepVerifier.create(result.getResponseBody(), 0)
    .expectSubscription()
    .thenRequest(1)
    .expectNextMatches(EventView::isValid)
    .thenCancel()
    .verify();
```

This test verifies that the response body is decoded into a Publisher and the test subscriber can request and cancel step by step. However, `WebTestClient` may use a connector and server within the same test environment; it does not automatically represent a full production path with reverse proxies, TLS termination, and network buffers.

To validate behavior across real boundaries, run integration tests with a socket-listening server, a controlled slow client, and a proxy matching the deployment environment. Observe emission timing, byte counts, queues, cancellation, and buffered data volume. With HTTP/2, test over the actual protocol if the application relies on multiplexing or flow-control windows.

## 13. Metrics to Monitor

To tell whether backpressure is protecting the system or merely shifting data into another buffer, monitor:

1. Rates of elements produced, received, processed, and emitted downstream.
2. Demand, prefetch, and concurrency at key operator boundaries.
3. Queue depths and dropped/overflowed element counts.
4. Active connections, pending acquires, and open HTTP streams.
5. Bytes read/written, response body duration, and socket wait time.
6. Proxy/gateway buffer usage if the product exposes metrics.
7. Counts of 429/503 responses, timeouts, disconnects, and retries.
8. Heap, direct memory, DataBuffer ownership, and garbage collection.

If JVM queues stay small while proxy buffers grow, pressure has simply moved outside the application. If pending connections grow while downstream demand is low, connections may be held open by unconsumed response bodies. If bytes are sent rapidly while consumers process slowly, inspect client-side buffering and consumption policies.

## 14. Common Misconceptions

| Misconception | Reality |
|---|---|
| `request(n)` is sent over HTTP as a header | Reactive Streams demand is an in-process signal; HTTP has no standard equivalent header |
| TCP window equals per-element demand | TCP regulates bytes and has no awareness of business objects or messages |
| HTTP/2 WINDOW_UPDATE indicates the consumer processed a message | It updates the transport-layer byte window, not business processing confirmation |
| `limitRate` caps messages per second | It shapes batched demand requests inside a Reactor pipeline |
| NDJSON/SSE inherently provide backpressure | They format/frame the body; flow control is handled by transport and implementation |
| Client cancel guarantees server side effects are undone | Work may already have finished or committed before disconnect was detected |
| StepVerifier unit tests prove no buffering anywhere on the path | They test Publishers in the JVM; proxies, kernel, and clients require separate integration tests |

## 15. HTTP Streaming Design Checklist

Before putting a streaming API into production, answer:

1. Is the body emitted/received element by element or aggregated all at once?
2. Is the protocol HTTP/1.1, HTTP/2, or HTTP/3; is gRPC or application-level acknowledgment needed?
3. Is `Flux` returned directly to WebFlux or subscribed/collected mid-pipeline?
4. At which operators are demand and prefetch bounded inside the JVM?
5. Are there buffers in the server, client, codec, kernel, proxy, or gateway?
6. Do buffers and body sizes have finite limits?
7. When clients are slow or disconnect, how does the server stop work and release resources?
8. Do concurrency, rate limits, timeouts, and admission control match dependency capacity?
9. Are write requests idempotent when clients retry after timeouts or disconnects?
10. Do tests separate Publisher unit tests from transport/proxy integration tests?

Reactive Streams backpressure regulates elements between Publishers and Subscribers within a pipeline; HTTP and transport layers control byte transmission with their own mechanisms. WebFlux and Reactor Netty bridge these two layers by coordinating demand, channel reads/writes, and cancellation, yet buffers in codecs, sockets, proxies, and clients can still retain data. To protect a system across the HTTP boundary, stream bodies element by element, bound concurrency and buffers, enforce timeouts and rate limits, handle disconnects, and test across realistic network paths.
