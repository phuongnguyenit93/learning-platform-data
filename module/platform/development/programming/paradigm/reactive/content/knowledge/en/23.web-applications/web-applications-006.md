# Streaming Response Serialization and Buffer Limits

In the **Web Applications** chapter, this lesson explains how Spring WebFlux turns reactive data into HTTP responses, how to choose a format for multi-element responses, and how to limit memory when codecs must buffer data. A controller returning `Flux<T>` does not automatically guarantee that the client receives each element as soon as data is available. The media type format, encoder, how the application composes publishers, and buffer configuration all affect response delivery behavior.

This lesson belongs to the **REACTIVE_PROGRAMMING** module. The module guide states: "Learn reactive thinking through asynchronous event streams, the Publisher–Subscriber contract, and Reactive Streams backpressure. Practice Mono, Flux, operator composition, scheduler control, error handling, and pipeline testing in the Java ecosystem." Accordingly, we need to design responses so data is serialized in compliance with the HTTP contract, memory remains bounded, and subscription cancellation propagates to the source when the client stops receiving.

## 1. From Publisher to HTTP Response

In WebFlux, a controller can return `Mono<T>`, `Flux<T>`, or another supported response type. The framework subscribes to the publisher, converts elements into bytes via a codec, and writes those bytes to the response.

```mermaid
flowchart LR
    A["Controller returns Mono / Flux"] --> B["Content negotiation"]
    B --> C["HttpMessageWriter / Codec"]
    C --> D["Serialize into DataBuffer"]
    D --> E["HTTP response"]
    E --> F["Client"]
    F -. "stops reading / closes connection" .-> A
```

Responsibilities to distinguish:

- **Publisher** determines the data, signals, and demand.
- **Content negotiation** selects the media type based on endpoint mapping and the `Accept` header.
- **Codec** converts Java objects into bytes in the selected format.
- **HTTP server** writes bytes to the connection and coordinates writing.
- **Client** consumes the response; if the client closes the connection, writing can be cancelled and cancellation propagates backward through the pipeline.

Therefore, to confirm streaming response behavior, inspect the publisher type, media type, actual codec, and how the client reads the response. Looking at the `Flux<T>` signature alone is not enough.

## 2. Distinguishing Single Responses, Collections, and Streams

The following three declarations carry different meanings:

```java
Mono<OrderView> oneOrder();

Mono<List<OrderView>> allOrdersAsOneResult();

Flux<OrderView> ordersAsAStream();
```

- `Mono<OrderView>` represents at most one object.
- `Mono<List<OrderView>>` represents a single result that is a list; the application typically must gather all elements before emitting the list.
- `Flux<OrderView>` represents multiple elements emitted over time.

For example, `collectList()` turns `Flux<T>` into `Mono<List<T>>` and holds all elements until the source completes:

```java
Mono<List<OrderView>> snapshot =
    orderService.findAll()
        .map(OrderView::from)
        .collectList();
```

This approach is suitable when the API needs a complete JSON array and the dataset size is bounded. For millions of records or a non-terminating source, collecting everything causes memory to grow with element count and may never emit a result.

If the client needs to process each record as it arrives, keep the data as a `Flux` and choose a response format that supports streaming.

## 3. Choosing a Media Type for Multi-Element Data

Media type is not merely a descriptive content label. It affects how the encoder frames and emits data.

| Media type | Data shape | Suitable when |
|---|---|---|
| `application/json` | A single JSON document, typically an object or array | Finite response meant to be interpreted as one complete document |
| `application/x-ndjson` | Each line is an independent JSON value | Client processes records sequentially, line by line |
| `application/stream+json` | Sequence of JSON values emitted in Spring codec's streaming format | Need to transmit consecutive JSON values per client support |
| `text/event-stream` | SSE events with `data`, `id`, `event` fields and delimiters | Server pushes events to a browser or SSE client |

With `application/json`, clients expect one complete JSON document. Depending on the encoder and configuration, a `Flux<T>` may be collected into a collection and serialized as a JSON array. This means the response may have to wait for the source to complete before the encoder produces the final document.

With streaming media types supported by the codec, the encoder can serialize and flush each element individually. Elements are sent over time without buffering everything into a single collection. Verify the media type and behavior of your Spring version; do not assume all JSON media types use the same framing.

### NDJSON: One JSON Value Per Line

NDJSON is useful for exports, logs, or event lists where clients want to process line by line:

```java
@GetMapping(
    value = "/orders/export",
    produces = "application/x-ndjson"
)
public Flux<OrderExportRow> exportOrders() {
    return orderService.findAll()
        .map(OrderExportRow::from);
}
```

An illustrative response:

```text
{"id":"O-101","status":"PAID"}
{"id":"O-102","status":"PENDING"}
{"id":"O-103","status":"SHIPPED"}
```

Each line is an independent JSON document. The client can parse and process the first line before the last line is sent. Ensure codecs supporting the corresponding NDJSON media type are configured and tested; if another media type is used, both sides must agree on the same format.

### Server-Sent Events: Emitting Protocol-Framed Events

SSE uses `text/event-stream`. Spring WebFlux can serialize `ServerSentEvent<T>` into event fields:

```java
@GetMapping(
    value = "/orders/events",
    produces = MediaType.TEXT_EVENT_STREAM_VALUE
)
public Flux<ServerSentEvent<OrderEvent>> events() {
    return orderEventService.events()
        .map(event -> ServerSentEvent.builder(event)
            .id(event.id())
            .event("order-update")
            .build());
}
```

An SSE event on the wire looks like:

```text
id: 42
event: order-update
data: {"orderId":"O-101","status":"PAID"}

```

A blank line terminates an event. Browsers can receive new events as they are emitted, rather than waiting for the entire stream to finish. For long-lived streams, design heartbeats, reconnection policies, and how clients handle duplicate or missed events.

## 4. Do Not Collect a Stream If the Goal Is Element-by-Element Delivery

A common mistake is converting a `Flux` into a list before returning the response:

```java
@GetMapping("/events")
public Mono<List<Event>> events() {
    return eventService.stream()
        .collectList();
}
```

This is a collection-style response. The framework only obtains the list after the publisher completes, so it does not fit continuous sources or large datasets.

If streaming is desired, return the publisher directly and declare a streaming media type:

```java
@GetMapping(
    value = "/events",
    produces = "application/x-ndjson"
)
public Flux<Event> events() {
    return eventService.stream();
}
```

Avoid operations that destroy streaming behavior such as `collectList()`, `reduce` into a large collection, or manually reading the entire body into a byte array before returning the response. Aggregation operations are still useful when business logic truly requires a single result, but they change memory requirements and when the response can begin.

## 5. Limiting Codec Memory with maxInMemorySize

Codecs sometimes must buffer data in memory before decoding or encoding. Examples include reading a large JSON document, decoding a value requiring buffering, or gathering multiple elements to form a non-streaming JSON array. Without a limit, one large request or many concurrent requests can consume unbounded heap.

In Spring WebFlux, you can configure the memory limit for default codecs via `maxInMemorySize`:

```java
@Configuration
public class WebFluxCodecConfiguration
        implements WebFluxConfigurer {

    @Override
    public void configureHttpMessageCodecs(
            ServerCodecConfigurer configurer) {
        configurer.defaultCodecs()
            .maxInMemorySize(512 * 1024);
    }
}
```

The example sets a 512 KiB limit for codec operations that require buffering. Choose the real value based on valid payload sizes, concurrent request counts, and the application's heap budget.

When buffered data exceeds the limit, the codec may emit `DataBufferLimitException`. This signals that a buffering operation exceeded the configured threshold; it does not mean every response larger than the limit fails. A stream encoded and written element by element may not need to hold the entire response in memory, whereas a single oversized object or element can still exceed the buffer limit.

### This Limit Is Not a Total Response Size Limit

Distinguish carefully:

- `maxInMemorySize` limits in-memory codec buffering along buffered processing paths.
- It is not a quota on total bytes an endpoint is allowed to send over its lifetime.
- It is not the maximum size of a TCP packet or HTTP chunk.
- It does not automatically limit the number of elements in a `Flux`.

If you need to limit total records, use operators like `take(n)` or business-level pagination. If you need to limit total bytes, design quotas/stream accounting at the application layer or an appropriate gateway.

## 6. Estimating Memory by Element Size and Request Count

Suppose each response must buffer an average of 400 KiB before serialization, and 100 such requests are active concurrently. The buffered data alone may require roughly:

\[
400\,\text{KiB} \times 100 = 40{,}000\,\text{KiB}
\]

This figure excludes object overhead, intermediate buffers, serialization copies, server memory, and other requests. With large responses, the number of concurrent requests can matter more than the size of a single individual request.

Ways to reduce heap pressure include:

- Use NDJSON or SSE when clients can process element by element.
- Paginate data when the API does not need to transmit the entire result set.
- Avoid `collectList()` on datasets without an explicit upper bound.
- Set `maxInMemorySize` according to heap budget and valid payloads.
- Monitor heap usage, allocation rate, active writing requests, and response sizes.
- Limit concurrency at the source or service if generating data is expensive.

Do not raise `maxInMemorySize` simply to make a failing request disappear. First identify which part the codec is buffering, what valid sizes are, and whether the API can move to streaming or pagination.

## 7. Backpressure and Writing Responses

Reactive Streams allows downstream to request elements according to demand. In WebFlux, response writing can coordinate consuming the publisher based on the server's write readiness and intermediate buffers.

However, backpressure does not mean the entire transmission path is buffer-free. Data can be held in codecs, HTTP server buffers, sockets, the OS kernel, proxies, or clients. A proxy can buffer the response and prevent the client from seeing individual elements even when the application emits them over time.

When designing streaming:

- Keep each element reasonably sized.
- Do not materialize an unbounded list in memory beforehand.
- Check buffering settings in reverse proxies and gateways.
- Do not set a fixed `Content-Length` if the total size is not known upfront.
- Observe emission rate at the source and write rate to the network.
- Have timeouts and policies for handling slow clients.

With HTTP/1.1, the server can use chunked transfer encoding when `Content-Length` is unknown upfront; HTTP/2 uses DATA frames per its protocol. Applications normally do not need to construct chunks or set transfer headers manually. Let the server manage HTTP framing appropriately.

Backpressure coordinates demand between publishers, but does not replace resource limits, timeouts, quotas, or policies for handling overly slow clients.

## 8. Flushing and Latency When Sending Individual Events

Streaming is only beneficial if data is flushed to the client at the expected pace. Some encoders or servers flush each element for streaming media types. With SSE, each event is framed and flushed so the client receives it early. With NDJSON, the client can read each line as its bytes arrive.

However, proxies, CDNs, compression middleware, or client libraries may aggregate data before forwarding. Therefore, when measuring stream latency, measure on both server and client. A test verifying only that a controller emits three elements does not prove the browser receives them in three separate deliveries.

Do not flush too frequently for tiny, high-frequency elements if that increases overhead. Choose batch sizes and emission cadence matching target latency, throughput, and network cost. If events must be grouped before sending, use bounded batching instead of unbounded buffering.

## 9. Handling Errors After the Response Has Started

A streaming response may already have sent status and some bytes before the source emits `onError`. Once the response is committed, the server usually cannot change the status code or replace the entire body with a new JSON error envelope.

For example, the client has already received two NDJSON lines and then the source errors on the third element. The server cannot go back and turn the already-sent response into HTTP 500 with a complete JSON document. The client may observe a prematurely terminated stream and needs to know how to detect incomplete data.

With SSE, the application can represent a business error as an event named `error` if the API contract permits, and then complete the stream. This is application-protocol-level data and does not replace transport errors or server failures occurring after response commit.

Decide in advance:

- Which errors can be turned into an error item/event.
- Which errors must terminate the stream immediately.
- How the client distinguishes normal stream completion from mid-stream truncation.
- Whether reconnection is possible and from which event ID or cursor to resume.
- Whether data received before the error requires idempotency upon replay.

Do not use `onErrorResume` to silently turn every error into an empty stream if the client needs to distinguish complete data from missing data.

## 10. Cancellation When the Client Disconnects

When the client closes the connection or stops reading the response, the server can cancel the subscription to the source publisher. The pipeline must respect cancellation to stop queries, release cursors, close files, and halt no-longer-needed work.

For example, a large data reader should tie cleanup to the lifecycle:

```java
Flux<Row> exportRows() {
    return databaseClient.sql("SELECT * FROM orders")
        .map(this::toRow)
        .all()
        .doFinally(signal ->
            log.debug("Export ended: {}", signal)
        );
}
```

`doFinally` observes terminal signals such as complete, error, or cancel. If using manual resource APIs, ensure resources are closed when the subscription is cancelled; prefer lifecycle-managed reactive abstractions such as driver publishers or `usingWhen` when appropriate.

Not all underlying I/O can stop instantaneously. An in-progress blocking operation may not respond to cancellation immediately. Therefore, in addition to propagating cancellation, set timeouts and use clients/drivers that support task cancellation.

## 11. Testing Streaming Responses with WebTestClient

When testing streaming responses, avoid `expectBodyList` if the goal is to verify that data arrives element by element. That method collects the body into a list and asserts on an aggregated result.

You can obtain the response body as a `Flux` using `returnResult`:

```java
FluxExchangeResult<OrderEvent> result =
    webTestClient.get()
        .uri("/orders/events")
        .accept(MediaType.APPLICATION_NDJSON)
        .exchange()
        .expectStatus().isOk()
        .expectHeader()
        .contentTypeCompatibleWith(MediaType.APPLICATION_NDJSON)
        .returnResult(OrderEvent.class);

StepVerifier.create(result.getResponseBody())
    .expectNextMatches(event -> event.id().equals("O-101"))
    .expectNextMatches(event -> event.id().equals("O-102"))
    .thenCancel()
    .verify();
```

This test checks that the response has the expected status, media type, and body publisher emitting the expected elements. `thenCancel()` simulates a subscriber stopping consumption after two elements; with a cancellation-observable source, verify that upstream resources are released.

You can test buffer-limit errors with an integration test configuring the codec with a small threshold and sending a payload larger than that threshold. Be clear about whether the test exercises request decoding or response encoding, as the configuration and codec paths triggered may differ.

For SSE, check `text/event-stream`, event IDs, event names, and data. If inter-event latency is a requirement, test arrival timing of each event using appropriate timing mechanisms; checking only a final list does not prove responses are flushed over time.

## 12. Design and Diagnostic Workflow

When an endpoint returns large or continuous data, proceed in order:

1. **Define the response contract.** Does the client need one JSON document, NDJSON records, SSE events, or another format?
2. **Check the publisher type.** Does the endpoint return a single value, a collected list, or a multi-element stream?
3. **Inspect the codec and media type.** Does the encoder support streaming for the chosen media type? Is there aggregation?
4. **Check memory limits.** Determine `maxInMemorySize`, element sizes, and concurrent request count.
5. **Audit aggregation steps.** Look for `collectList()`, `reduce`, `join`, or operations converting the whole body into a byte array.
6. **Observe flushing.** Check whether the server, proxy, compression, or client buffers data.
7. **Test cancellation and errors.** Disconnect the client mid-stream, make the source error after a few elements, and verify cleanup.
8. **Measure under load.** Monitor heap, buffer count, connections, time to first element, and consumption rate.

Measurements should distinguish time to first element, inter-element spacing, total completion time, and total bytes. An endpoint with fast total time where the first element arrives very late may be buffering the entire response.

## 13. Common Pitfalls

- **Assuming `Flux<T>` is always sent streaming.** Behavior also depends on media type and codec.
- **Using `collectList()` on large or unbounded sources.** All elements must be retained before emitting the list.
- **Using `application/json` when clients need to process each record immediately.** Consider NDJSON or SSE if compatible with the contract.
- **Increasing `maxInMemorySize` without understanding the cause.** A higher limit increases the memory budget each request can consume.
- **Treating `maxInMemorySize` as a total response limit.** It bounds codec buffering, not the entire byte stream.
- **Ignoring proxy buffering.** The application may emit element by element while a proxy buffers before forwarding to the client.
- **Assuming HTTP status can be changed after sending part of the body.** A committed response cannot be replaced with a new status/error document.
- **Failing to handle cancellation.** The client leaves while the source keeps reading the database or holding resources.
- **Testing only with aggregated bodies.** Tests need to read the response body as a Flux to verify streaming behavior.

## 14. Practice Exercise

An order-export API can return hundreds of thousands of records. Currently the controller calls `collectList()`, returns `application/json`, and occasionally fails with `DataBufferLimitException` under high concurrency.

Redesign the endpoint under two contracts:

1. A bounded snapshot endpoint returning a size-limited, paginated JSON array.
2. An export endpoint returning NDJSON so clients process each record as it arrives.

For each endpoint, explain the media type, publisher type, when sending begins, behavior when the source errors mid-way, and how clients detect incomplete data. Configure `maxInMemorySize` according to a reasonable budget; do not rely solely on raising the limit to handle an unbounded dataset.

Next, write tests with `WebTestClient` verifying content type, record ordering, cancellation after a few elements, and exceeding the buffer limit. Run through a proxy or production-like environment to check whether data is flushed incrementally to the client or buffered at an intermediate layer.

A sound reactive response requires an explicit format contract, data delivery suited to source size and rate, intentional memory limits, and deterministic behavior when clients are slow, disconnect, or the source errors.
