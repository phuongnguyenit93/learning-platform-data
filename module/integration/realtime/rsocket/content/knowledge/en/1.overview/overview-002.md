# Why Asynchronous Communication and Continuous Data Streaming Are Needed

## Context: Applications Do Not Just Exchange Once and Finish

A profile lookup API typically receives a request, processes it, and returns a single result. However, many modern systems must work with continuously changing data: IoT devices sending temperatures, trading applications receiving price fluctuations, dashboards tracking order statuses, or operations services receiving logs and alerts in real time.

If every interaction is organized as "send a request, wait for a response, and only then proceed," the system easily wastes resources waiting on the network, struggles to handle multiple concurrent data flows, and often resorts to polling to check whether new data is available. Asynchronous communication lets components continue doing work while waiting for results; continuous data streaming lets receivers get updates as soon as they occur.

Within real-time integration, RSocket provides these interaction patterns over a single connection via TCP or WebSocket. RSocket supports request-response, fire-and-forget, request-stream, and request-channel, along with demand-based flow regulation driven by the receiver. To understand why these capabilities are useful, we first need to look at the limitations of synchronous communication.

## 1. Limitations of Synchronous Communication

In the common synchronous model, the caller sends a request and waits for the callee to finish. For example, an application calls an inventory service to check product stock:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant I as Inventory API
    participant DB as Database
    C->>I: Check inventory
    I->>DB: Query quantity
    DB-->>I: Query result
    I-->>C: Return quantity
~~~

This flow is easy to understand and fits operations needing an immediate result, but it has several limitations as processing times or interaction counts grow.

### Wait Time Consumes Resources

Suppose a network call takes 800 ms. During that time, the client's processing thread may have to wait for the response. If thousands of requests wait simultaneously, the server must manage many pending tasks, increasing memory usage and connection counts. A slow downstream service call can also lengthen the completion time of the entire processing chain.

Frameworks can use thread pools, non-blocking I/O, or virtual threads to manage waiting more efficiently. However, changing how threads are managed does not solve everything on its own: the application still needs a model to represent multiple results, bidirectional data, consumption demand, and cancellation of a running stream.

### Latency Propagation Across Multiple Services

A request may sequentially call authentication, pricing, inventory, and payment services. If each step must wait for the previous one, total response time is affected by all steps. When one service becomes slow or disconnected, pending requests can pile up in the remaining services.

Asynchronous communication allows the caller to initiate work and process the result when it is ready. For independent tasks, the application can also launch them concurrently and combine the results afterward. This improves resource utilization, though it does not make the network operation or business processing itself inherently faster.

### A Request Usually Returns Only a Snapshot of Data

Traditional request-response returns one result at a single point in time. If the client needs to track changing state, it usually has to call the API repeatedly:

~~~text
Client                         Server
  |---- current status ----------->|
  |<--- status: processing --------|
  |                                |
  |---- current status ----------->|
  |<--- status: packing -----------|
  |                                |
  |---- current status ----------->|
  |<--- status: shipping ----------|
~~~

This repeated querying is called polling. Polling is simple and still suitable when data changes infrequently or a delay of a few seconds is acceptable. However, when there are no updates, many requests are still sent; when an update occurs right after a poll, the client must wait until the next cycle to see the data.

## 2. What Does Asynchronous Communication Solve?

Asynchronous communication enables a component to initiate an operation without holding an execution thread in a waiting state until a result arrives. The result can be handled later via a callback, `Future`, `CompletableFuture`, or a reactive publisher such as `Mono` and `Flux`.

Example in Java:

~~~java
CompletableFuture<Inventory> future =
    inventoryService.findAsync("SKU-001");

// The application can perform independent work while waiting.
prepareOrderSummary();

future.thenAccept(inventory ->
    updateOrderAvailability(inventory)
);
~~~

`findAsync` returns an object representing a result that will be available in the future. The client registers how to handle the result and continues its independent work. Once the result completes, the callback executes according to the executor or framework in use.

The key point is that **asynchrony describes how work and results are coordinated**, not necessarily how data is stored or transmitted. An HTTP call can be handled asynchronously on the client side; conversely, a system using a message broker can accept a message asynchronously and persist it durably before processing. These two implementations have different characteristics.

| Aspect | Blocking Synchronous Communication | Asynchronous Communication |
|---|---|---|
| Control flow | Caller typically waits for the result before proceeding | Caller can continue independent work |
| Result | Typically received directly in the calling thread | Handled when the operation completes or data arrives |
| Resources | May hold a thread during the wait | Can use callbacks or reactive pipelines to avoid holding threads waiting on I/O |
| Errors | Typically surface directly at the call site | May surface later in a callback or publisher and must be handled there |
| Suitable cases | Short queries needing a result before continuing | High-latency I/O, multiple concurrent tasks, data streams, or long-lived interactions |

Asynchrony does not mean "never having to wait" in all situations. An application may still need to wait for a result before deciding the next step. The difference lies in how waiting is represented and managed, whether a thread must be held while waiting, and whether the application can process multiple results over time.

## 3. Why Is Continuous Data Streaming Needed?

For data that changes over time, a single response quickly becomes stale. Continuous data streaming allows the server to emit multiple pieces of data within the same interaction; the client receives each piece as it becomes ready.

For example, a dashboard monitoring a device might receive events:

~~~text
10:00:01  temperature = 28.4°C
10:00:03  temperature = 28.6°C
10:00:04  fan           = ON
10:00:06  temperature = 27.9°C
~~~

Instead of querying the server every few seconds, the client subscribes to a data stream and receives updates when new events occur. This approach is useful for telemetry, market prices, long-running progress updates, notifications, device status, and real-time data.

Continuous streaming brings several benefits:

- **Fresher data:** updates can be sent as soon as they occur, reducing latency caused by polling intervals.
- **Fewer polling requests:** the client does not need to keep querying the server when there are no changes.
- **Natural representation of multiple results:** a single interaction can emit 0, 1, or many elements over time.
- **Support for bidirectional interaction:** the client can send commands while the server continues sending statuses or events.

Streaming also introduces new requirements. The client needs to know when a stream ends, how to unsubscribe, how to handle mid-stream errors, and how to recover when a connection drops. If the application needs to replay missed events, it must have a strategy to store or re-query data; an active streaming connection by itself is not a durable event store.

## 4. What Interaction Models Does RSocket Provide?

RSocket is an application protocol for reactive asynchronous data exchange. It can run over transports such as TCP and WebSocket. On a single connection, both sides can establish multiple independent interaction streams. Rather than defining only a request-response style, RSocket provides four interaction models to choose from based on the business data shape.

| Interaction Model | Exchanged Data | Usage Example |
|---|---|---|
| **Request-response** | One request, one response | Looking up the current status of a device |
| **Fire-and-forget** | One request, no business response | Sending a telemetry event or command that does not need a return result |
| **Request-stream** | One request, multiple responses over time | Subscribing to a temperature or price fluctuation stream |
| **Request-channel** | Multiple requests and multiple responses bidirectionally | Client continuously sends commands; server returns statuses and processing results |

### Request-response

The client sends one payload and receives exactly one response for that interaction. This model is close to a conventional API call, but it can be implemented in a non-blocking and reactive manner.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Request: sensor.status
    S-->>C: Response: DeviceStatus
~~~

Choose request-response when the business operation requires a single result, such as looking up current status or calculating a quote.

### Fire-and-forget

The client sends a payload and does not request a business response. This model is suitable when the sender only needs to emit a message, such as sending a telemetry sample or recording an event without needing an immediate processing result back.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Event: sensor.reading
    Note over C,S: No business response
~~~

Because there is no business response, the client cannot rely on a response to know whether the server-side operation completed. If the business logic needs confirmation, a processing result, or status queryability, use an interaction model with a response or design a separate confirmation channel. When resending after a network error, account for potential duplicate processing.

### Request-stream

The client sends an opening request and the server returns a stream of multiple responses. The stream can continue until completion, an error occurs, or it is canceled by the client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Request: subscribe readings
    S-->>C: Reading 1
    S-->>C: Reading 2
    S-->>C: Reading 3
    S-->>C: ...
    C--xS: Cancel stream
~~~

Request-stream fits dashboards, market prices, long-running progress, or sensor data. The client does not need to send a new request for each element in the stream.

### Request-channel

Request-channel allows both client and server to send multiple payloads within the same interaction. The client can continuously send commands or input data; the server simultaneously emits events, results, or statuses back to the client.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as RSocket Server
    C->>S: Command 1
    S-->>C: Status 1
    C->>S: Command 2
    S-->>C: Status 2
    S-->>C: Device event
    C->>S: Command 3
    S-->>C: Status 3
~~~

This model is useful for real-time device control, live interactive sessions, or workflows where both sides have data to send. If only one side emits multiple items, request-stream or a unidirectional model can be simpler.

## 5. Reactive and Backpressure: Regulating Data Rates

A data stream can be generated faster than the client can process it. For example, a sensor emits 5,000 events per second while a dashboard can only process 500 events per second. If the server sends data without limits, data can accumulate in buffers, increasing latency and memory consumption; eventually the application may overload.

**Backpressure** is a mechanism for the consumer to express demand, helping the producer adjust the amount of data sent. In Reactive Streams, a subscriber requests a number of elements via `Subscription.request(n)`. RSocket has protocol-level flow control for streaming interactions: the receiver grants permission to send based on the number of elements it is ready to accept.

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant C as Consumer
    C->>P: Request N (grant demand)
    P-->>C: Send at most N payloads
    C->>P: Request M more
    P-->>C: Send at most M payloads
~~~

For example, a client capable of processing 20 elements can grant demand for the next 20 elements. When processing finishes and more data is needed, the client requests more. In this way, transmission speed can be coordinated with consumption capacity instead of pushing data unboundedly by default.

Backpressure does not automatically make every segment of the system memory-bounded. If the application places an unbounded queue before the publisher, or uses an unbounded buffering strategy, data can still accumulate there. When designing a stream, clearly determine:

- Whether the producer can be slowed down.
- When overloaded, whether to use bounded buffering, drop old data, drop new data, or store data for later processing.
- Which elements must be processed completely and which can be sampled or coalesced.
- Whether server-side work is stopped and resources are released when the client cancels the subscription.

For example, a dashboard displaying current temperature may only need the latest value; skipping intermediate values can be acceptable. However, a financial transaction recording system generally cannot arbitrarily drop events. The throttling strategy must be based on business requirements.

## 6. Example with Spring Boot and RSocket

Spring supports mapping RSocket routes to methods annotated with `@MessageMapping`. Reactive parameter and return types express the interaction model directly in the method signature.

The following example illustrates a server providing a sensor data stream and receiving a stream of control commands:

~~~java
@Controller
class SensorRSocketController {

    private final SensorService sensorService;
    private final DeviceService deviceService;

    SensorRSocketController(
            SensorService sensorService,
            DeviceService deviceService) {
        this.sensorService = sensorService;
        this.deviceService = deviceService;
    }

    // Request-stream: one query, many Readings.
    @MessageMapping("sensor.readings")
    Flux<Reading> readings(SensorQuery query) {
        return sensorService.readings(query.sensorId());
    }

    // Request-channel: receive many commands and emit many events.
    @MessageMapping("sensor.control")
    Flux<DeviceEvent> control(Flux<DeviceCommand> commands) {
        return commands.concatMap(deviceService::handle);
    }
}
~~~

The client can subscribe to the reading stream using `RSocketRequester`:

~~~java
Flux<Reading> readings = requester
    .route("sensor.readings")
    .data(new SensorQuery("sensor-01"))
    .retrieveFlux(Reading.class);

Disposable subscription = readings.subscribe(
    reading -> updateDashboard(reading),
    error -> showConnectionError(error)
);

// When the user leaves the dashboard or no longer needs data:
subscription.dispose();
~~~

`retrieveFlux` represents multiple responses over time. When the subscription is canceled, the cancel signal propagates through the pipeline so involved components have the opportunity to stop emitting data and release resources.

The remaining interaction models can also be expressed through client return types:

~~~java
// Request-response: receive one status.
Mono<DeviceStatus> status = requester
    .route("sensor.status")
    .data(new SensorQuery("sensor-01"))
    .retrieveMono(DeviceStatus.class);

// Fire-and-forget: send an event, receive no business response.
Mono<Void> sendReading = requester
    .route("sensor.telemetry")
    .data(new Reading("sensor-01", 28.4))
    .send();
~~~

The snippets above assume `RSocketRequester`, DTOs, and services are already configured in the application. They illustrate how to choose an interaction model; transport configuration, serializers, security, and error handling must be added according to the deployment environment.

## 7. Design Concerns When Using Asynchronous Communication

Asynchronous communication and streaming help handle long-lived interactions, but results and errors no longer always appear right at the call site. The application needs to clearly design the lifecycle of each interaction.

### Timeouts and Cancellation

A request should not wait indefinitely. Set timeouts according to business requirements and handle timeout cases. For streams, define completion conditions and when the client should cancel the subscription. Canceling a stream reduces work and resource usage when users leave a screen or data is no longer needed.

### Errors and Retries

Errors can occur during connection setup, while a stream is running, or when processing a payload. Retries are only safe when the operation can be re-executed without unintended side effects. For transaction-creating or state-updating commands, include identifiers/idempotency keys and duplicate-handling rules. In particular, if the connection drops after sending but before the client learns the result, the client may not know whether the server processed the payload.

### Disconnection and Recovery

Real-time clients need a reconnect policy with appropriate backoff intervals, retry limits, and a way to report connection status. Reconnecting does not mean missed data will automatically be replayed. If full recovery is needed, the application can use sequence numbers, cursors, or timestamps to ask the server to resume from the last processed position; the source data must be retained long enough to satisfy that request. RSocket has resume capabilities depending on configuration and implementation, but applications should not assume every connection automatically recovers and replays all payloads.

### Ordering and Consistency

If business logic depends on event ordering, determine the scope of ordering that must be guaranteed: within a single stream, per device, or across multiple sources. When processing in parallel, results may complete out of input order. For example, in Spring, `concatMap` processes commands sequentially in the order received; parallel operators can increase throughput but must be chosen alongside ordering requirements.

### Security and Metadata

TCP connections should be protected with TLS when traversing untrusted networks; secure WebSocket deployments typically use WSS. Applications must authenticate peers and authorize by route or resources the user is permitted to access. RSocket metadata can carry routing, authentication, or tracing information depending on configuration; define formats, validate inputs, and avoid placing secrets in unprotected metadata.

### Observability and Resource Limits

A stream can live much longer than a typical HTTP request. Monitor connection counts, active streams, lifetimes, send/receive rates, errors, reconnects, and cancellations. At the same time, limit streams per client, payload sizes, send rates, and buffer capacities so a slow client does not impact the entire system.

## 8. When Should You Choose RSocket?

RSocket fits when an application needs multiple interaction styles on a unified communication model, especially data streaming, bidirectional communication, and receiver-driven flow regulation. Some examples:

| Need | Typically Suitable Interaction Model | Reason |
|---|---|---|
| Look up current status | Request-response | One request needs one result |
| Send telemetry without needing a business response | Fire-and-forget | Only needs to emit a payload |
| Monitor temperature or prices over time | Request-stream | One request opens multiple updates |
| Send commands and receive device events continuously | Request-channel | Both sides have data streams |

Not every API needs RSocket. Standard CRUD, integrations with HTTP-only systems, or tasks not requiring continuous updates can remain well suited to REST. Server-Sent Events can serve one-way server-to-browser data pushes; WebSocket provides a bidirectional channel when the application needs to define its own exchange protocol. RSocket is worth considering when you need request-response, fire-and-forget, stream, and channel interaction models alongside reactive flow control in a single protocol.

| Criterion | REST/HTTP request-response | SSE | WebSocket | RSocket |
|---|---|---|---|---|
| Request-response | Native | Not the primary goal | Application-designed | Built-in |
| Server pushes multiple items | Requires additional streaming mechanism | Yes | Yes | Yes |
| Bidirectional | Possible via multiple requests | Unidirectional server to client | Yes | Yes |
| Standardized interaction models | Primarily request-response | Unidirectional event stream | Application-defined payloads | Request-response, fire-and-forget, request-stream, request-channel |
| Consumer demand-based flow control | Solution-dependent | Must be designed by application | Must be designed by application | Has stream flow control mechanism |

Technologies can be combined. For example, a system might still use REST for administrative operations and RSocket for a real-time dashboard. Protocol selection should be based on interaction shape, client/server capabilities, and operational cost—not simply on which technology is newer.

## Conclusion

Asynchronous communication helps applications coordinate high-latency work without holding processing threads in a waiting state; streaming represents continuously changing data through a long-lived interaction; backpressure coordinates emission speed with consumption speed. RSocket combines these ideas through four interaction models and supports bidirectional communication over TCP or WebSocket.

When designing a real-time flow, start from the business question: do you need a single result, to send a single event, to receive multiple updates, or to exchange data continuously in both directions? Then select the interaction model and define policies for backpressure, timeouts, cancellation, retries, reconnection, and security. Those decisions are what keep a real-time connection stable when load increases or the network is no longer ideal.
