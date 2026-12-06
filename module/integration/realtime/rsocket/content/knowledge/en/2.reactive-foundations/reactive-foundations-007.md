# Asynchronous, Non-Blocking Execution and the Reactor Netty Flow

Reactor Netty combines Netty's asynchronous, non-blocking networking with Project Reactor's Reactive Streams programming model. As a result, a small number of I/O threads can serve many concurrent connections. Each connection does not need to occupy a dedicated thread for the entire duration of network waiting; instead, the EventLoop detects when a socket has data or is writable and invokes the corresponding handlers in the Channel Pipeline.

Understanding this model properly helps build services with predictable latency and efficient resource usage. This is especially valuable for realtime systems: an RSocket service can maintain many TCP or WebSocket sessions, handle request-response, fire-and-forget, request-stream, and request-channel interactions, and regulate how much data is transmitted. However, keep the layers distinct: Reactor Netty is a networking library integrating Netty with Reactor; RSocket Java has its own Netty transport. Both may use EventLoop and Reactive Streams principles, yet they are not the same library or the same transport implementation.

## 1. Distinguishing Asynchronous, Non-Blocking, and Reactive

These three concepts often appear together but describe different aspects.

| Concept | Meaning | Misconception to Avoid |
|---|---|---|
| Asynchronous | Work is initiated and the result is notified later; the calling thread does not wait for the result immediately at the call site. | Asynchronous does not automatically mean non-blocking. An API can return results via callbacks while still blocking synchronously underneath. |
| Non-blocking | When an I/O operation is not yet ready, the thread is not held waiting; the system continues handling other work. | Non-blocking I/O does not mean all application code is non-blocking. Calling synchronous JDBC on an EventLoop still stalls the thread. |
| Reactive | Data and results are represented as signal streams; the receiver can request data, handle errors, and cancel the subscription. | Using `Mono` or `Flux` does not automatically turn a blocking call into a non-blocking one. |

For example, a synchronous HTTP call can hold a thread for several hundred milliseconds waiting for a response. An asynchronous HTTP call can register a callback, yet if the callback invokes a blocking API, the thread executing the callback is still held. With Reactor Netty, socket operations are performed using a non-blocking model; Reactor represents results with `Mono` or `Flux` so processing steps can be wired into a pipeline.

In Reactor, `Mono<T>` represents at most one element (or empty completion), while `Flux<T>` represents zero to many elements. They are Reactive Streams `Publisher` instances. A pipeline typically begins executing only when a subscriber subscribes; while running, data, completion signals, errors, and element demand propagate through the pipeline components.

## 2. Components Forming the Processing Flow

Reactor Netty can be viewed through four coordinating components:

1. **Netty Socket and Channel** represent the network connection and read/write operations on that connection.
2. **EventLoop and EventLoopGroup** manage I/O events and tasks bound to Channels.
3. **Channel Pipeline** consists of handlers that process inbound events, outbound events, data, and errors.
4. **Reactor Publishers** (`Mono`, `Flux`) describe the data stream and asynchronous processing steps at the application layer.

An `EventLoopGroup` manages multiple `EventLoop` instances. Each Channel is normally registered with one EventLoop and remains bound to that EventLoop for its active lifetime. One EventLoop can serve many Channels. Therefore, the system does not need to allocate a separate thread for each open connection.

Tasks for a Channel are scheduled sequentially on its corresponding EventLoop. This reduces synchronization needs when handling Channel-bound state, while also establishing an essential rule: handlers running on an EventLoop must finish quickly. If a handler performs long-running blocking work, other Channels served by that same EventLoop may also experience delays.

The Channel Pipeline is the chain of handlers Netty traverses when receiving or sending data. Inbound, data from the socket flows through handlers for decoding, transformation, and processing. Outbound, data is encoded and written down to the socket. Reactor Netty bridges these events to the reactive API so applications can return a `Publisher` instead of manually managing low-level I/O callbacks.

## 3. How a Request Flows Through Reactor Netty

For a TCP server, the overall lifecycle can be described as follows:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Socket / Channel
    participant E as EventLoop
    participant P as Channel Pipeline
    participant R as Reactor pipeline
    C->>S: Send bytes
    S-->>E: Socket readable
    E->>P: Fire read event
    P->>R: Feed data into inbound Publisher
    R->>R: Operators process data
    R->>P: Publisher emits output data
    P->>E: Register write operation
    E->>S: Write when socket is writable
    S-->>C: Return bytes
```

This is a conceptual diagram; internal details may vary by transport type, library version, and configuration. The flow can be broken down into steps:

**Step 1 — Register connection.** The server binds to an address and port. When a client connects, Netty creates or initializes a Channel and registers that Channel with an EventLoop.

**Step 2 — Receive I/O events.** When a socket has data to read, the OS I/O mechanism notifies readiness events. The EventLoop processes events and invokes appropriate handlers. The EventLoop does not sit waiting dedicatedly on each socket.

**Step 3 — Feed data into the pipeline.** Handlers in the Channel Pipeline can decode bytes into messages or pass data to Reactor Netty's inbound API. At the application layer, data is typically consumed through a `Flux`.

**Step 4 — Execute reactive logic.** Operators such as `map`, `filter`, `flatMap`, or `concatMap` describe how data is transformed and combined. Operators do not necessarily create new threads. Without a scheduler boundary, many processing steps continue running on the thread that emitted the preceding signal, which is often the EventLoop for I/O callbacks.

**Step 5 — Write data.** The application returns a `Publisher` for the send operation. Reactor Netty connects that Publisher to the Channel's write activity. When the socket is writable, the EventLoop continues pushing data down to the transport.

**Step 6 — Complete or close the connection.** The Publisher can complete, emit an error, or be canceled. The connection can remain open for subsequent message exchanges or be closed according to protocol and application lifecycle.

The key takeaway is that the EventLoop handles I/O events and short callbacks; the reactive pipeline describes the work to run when data arrives. When waiting on the network, no thread needs to be held as in a thread-per-request model.

## 4. Example TCP Server with Reactor Netty

The following snippet creates a simple TCP server. The server converts received data to strings and echoes each chunk back to the client:

```java
import reactor.netty.tcp.TcpServer;

public class EchoServer {
    public static void main(String[] args) {
        TcpServer.create()
            .host("0.0.0.0")
            .port(7000)
            .handle((inbound, outbound) ->
                outbound.sendString(
                    inbound.receive()
                        .asString()
                        .map(message -> "echo: " + message)
                ).then()
            )
            .bindNow()
            .onDispose()
            .block();
    }
}
```

TCP is a byte stream and does not preserve application-layer message boundaries. Therefore, a single `receive()` call can yield chunks different from the boundaries the client used when sending. The example above illustrates wiring the inbound stream to the outbound stream; if a protocol needs to process complete messages, the application must define explicit framing, such as a delimiter or length prefix, and decode according to that framing.

In this example:

- `TcpServer.create()` initializes the TCP server configuration.
- `handle(...)` receives inbound and outbound abstractions for the connection.
- `inbound.receive()` provides the incoming data stream; `asString()` converts received data into strings using Reactor Netty's API.
- `map(...)` transforms each received data chunk.
- `outbound.sendString(...)` sends the string stream to the connection.
- `then()` represents completion of the send operation without emitting output data elements.
- `bindNow()` waits for the server to bind successfully on the startup thread; `onDispose().block()` keeps the process alive until the server is disposed.

`bindNow()` waits for the server bind to succeed, while `onDispose().block()` keeps the startup thread waiting until the server is disposed. These two blocking waits belong in the standalone application's startup code. Never copy this synchronous waiting pattern into request handlers or callbacks running on an EventLoop. In a Spring Boot application, let the application lifecycle manage the server rather than manually binding and blocking in processing flows.

## 5. EventLoop and Thread Boundaries

A common misconception is thinking that simply using Reactor makes every operator run on its own thread. In reality, Reactor does not automatically create threads per operator. Operators normally run on the thread emitting the signal, unless the pipeline changes schedulers or an integrating library performs a thread handoff.

Two operators commonly used to control schedulers are:

- `publishOn(scheduler)` switches handling of signals downstream of that position to the specified scheduler.
- `subscribeOn(scheduler)` affects the thread executing subscription upstream; it is typically placed near the data source.

Example:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<String> result = remoteCall()
    .publishOn(Schedulers.parallel())
    .map(this::calculate);
```

In this example, `map` and subsequent downstream steps are processed on the `parallel` scheduler after signals pass through `publishOn`. The `remoteCall()` source is still subscribed to according to the rules of the pipeline and the library creating the source.

For an unavoidable blocking call, you can isolate it on `boundedElastic`:

```java
import reactor.core.publisher.Mono;
import reactor.core.scheduler.Schedulers;

Mono<Customer> customer = Mono.fromCallable(
        () -> legacyJdbcRepository.findById(customerId)
    )
    .subscribeOn(Schedulers.boundedElastic());
```

`fromCallable` defers calling the function until subscription; `subscribeOn` moves source execution to a scheduler suited for blocking tasks. In new systems, prefer reactive drivers and clients to keep processing non-blocking end-to-end. `boundedElastic` is an isolation zone for blocking code that cannot be eliminated immediately, not a reason to push every task onto an arbitrary thread pool.

Schedulers can be chosen based on the nature of the work:

| Workload Type | Recommended Approach |
|---|---|
| Network read/write via Reactor Netty | Use the reactive client/server API; let the library schedule I/O. |
| Short, independent CPU work | Can shift to `Schedulers.parallel()` when isolation from the EventLoop is needed. |
| Calling blocking APIs or libraries | Isolate with `Schedulers.boundedElastic()` or replace with non-blocking APIs. |
| Ordered work requiring context preservation | Design pipeline and schedulers deliberately; do not rely on assuming every callback always runs on the same thread. |

Do not shift every operator onto another scheduler out of habit. Thread switching incurs scheduling overhead and can forfeit the benefits of sequential Channel-bound processing. Introduce scheduler boundaries only when workload characteristics or latency requirements truly call for them.

## 6. Why Is Blocking on the EventLoop Dangerous?

Suppose an EventLoop is serving many connections. If a handler makes a synchronous call taking two seconds, the EventLoop cannot process other events during that interval. One slow connection can raise latency for many connections sharing the same EventLoop, even though the remaining clients have no issues.

Operations to avoid on an EventLoop include:

- `Thread.sleep(...)` or busy-wait loops.
- Calling synchronous JDBC/JPA, synchronous HTTP clients, or thread-blocking SDKs.
- Large synchronous file reads/writes.
- Calling `block()`, `blockFirst()`, `blockLast()`, or waiting on `Future.get()` inside the I/O processing path.
- Running long-duration heavy CPU computations inside a callback.

When you need to call another service, use WebClient or the corresponding reactive client and compose results with `flatMap`. When a blocking API is unavoidable, offload that specific call to an appropriate scheduler. For heavy CPU tasks, isolate them from the EventLoop and cap concurrency to avoid exhausting machine resources.

A notable symptom is latency rising across many requests simultaneously even though overall CPU utilization has not peaked. When that happens, inspect thread dumps, callback execution times, and blocking calls in the pipeline instead of merely increasing connection counts or timeouts.

## 7. Backpressure and Data Stream Control

Reactive Streams has a demand mechanism: a subscriber asks the publisher to emit at most a given number of elements via `request(n)`. This mechanism lets the consumer regulate the rate of incoming data and limit producing more elements than it can process.

For example, when a service reads an event stream and writes to another destination, the pipeline must account for the speed of both source and sink. If the writer is slower, the system needs a throttling strategy, bounded buffers, or handling for delayed items.

```java
import reactor.core.publisher.Flux;

Flux<Event> events = eventSource.readEvents()
    .limitRate(64)
    .flatMap(this::processAsync, 8);
```

In this example, `limitRate(64)` shapes how data is requested from upstream in batches; the `8` argument caps the number of inner Publishers `flatMap` processes concurrently. These parameters should be chosen based on real load, latency, and resources at each stage.

Several operators behave differently when upstream is faster than downstream:

| Operator | Primary Behavior | Considerations |
|---|---|---|
| `onBackpressureBuffer(...)` | Holds elements in a buffer when downstream cannot consume fast enough. | Must cap capacity and decide what happens when the buffer is full. |
| `onBackpressureDrop(...)` | Discards newly arriving elements when downstream falls behind. | Suitable only when losing some updates is acceptable. |
| `onBackpressureLatest()` | Keeps only the latest value while downstream is slow. | Useful for state or metrics where fresh values matter more than full history. |
| `limitRate(...)` | Regulates the demand chunks sent upstream. | Useful when controlling the element-request cadence. |

Not all types of backpressure are the same. Distinguish at least three layers:

1. **Reactive Streams demand** regulates element counts between Publisher and Subscriber inside the pipeline.
2. **RSocket flow control** regulates how many payloads a peer is allowed to send in streaming interactions under the RSocket protocol, such as request-N.
3. **TCP flow control** regulates how many bytes a sender can transmit based on the TCP connection's receive window.

These three layers relate to load control but are not identical. Application-layer demand does not mean every `request(n)` call corresponds one-for-one to `n` TCP packets or `n` RSocket payloads. When designing an RSocket stream, control how the application consumes the `Flux`, the protocol's request-N strategy, and transport resource limits alike.

For realtime data, policy choice depends on data semantics. Stock price feeds or device status streams may prioritize the latest value; transaction or audit streams normally cannot drop elements. Do not use `onBackpressureDrop` or `onBackpressureLatest` if business requirements demand processing every event.

## 8. Combining Asynchronous Operations

Operators that combine Publishers govern ordering and pipeline concurrency.

- `flatMap` subscribes to inner Publishers and allows concurrent processing; results may arrive out of source order.
- `concatMap` processes each inner Publisher sequentially, moving to the next element only after the current Publisher completes.
- `flatMapSequential` allows concurrent execution while emitting results in the original source order.

For example, if each message needs to call another reactive service:

```java
Flux<Response> responses = inboundMessages
    .flatMap(message -> downstreamClient.send(message), 16);
```

The `16` argument limits how many inner Publishers are subscribed to concurrently. Without an appropriate limit or if buffers grow unchecked, a large input stream can create too much pending work. If business logic requires preserving order, consider `concatMap` or `flatMapSequential`, while evaluating the impact on throughput and latency.

Do not call `collectList()` on an unbounded or very large stream merely for convenience. That forces the application to hold every element in memory. For long-lived streams, process element by element or in bounded windows.

## 9. Errors, Timeouts, and Subscription Cancellation

In a reactive pipeline, errors propagate as `onError` signals. Errors can be handled at appropriate points with `onErrorResume`, `onErrorReturn`, or `retryWhen`. How you handle an error must depend on its nature:

- Invalid data errors typically require returning a business error or discarding the message under an explicit policy.
- Transient connection errors can be retried with backoff and a capped retry count.
- Timeouts cap wait duration for a stage, though you must clarify whether the timeout applies to one request, one element, or the entire stream.
- Subscription cancellation can happen when a client disconnects, times out, or an upper layer no longer needs data. Downstream tasks should react to cancellation and release resources.

Example of bounded retry:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.util.retry.Retry;

Mono<Reply> reply = requestRemoteService()
    .timeout(Duration.ofSeconds(3))
    .retryWhen(
        Retry.backoff(2, Duration.ofMillis(200))
            .maxBackoff(Duration.ofSeconds(2))
    );
```

Retries can increase load when the target system is already overloaded. Retry only recoverable errors, cap attempt counts, and consider operation idempotency. For long-lived realtime streams, decide whether retrying creates a new stream, resumes from a checkpoint, or risks replaying data.

You can use `doOnError`, `doFinally`, or matching observation hooks to record errors and subscription lifecycles. Do not use observation hooks as a substitute for structured error propagation or resource cleanup.

## 10. Relation to RSocket Systems

RSocket provides interaction models including request-response, fire-and-forget, request-stream, and request-channel. For request-stream and request-channel, data streams can outlive a typical HTTP request; therefore, controlling demand, cancellation, and connection resources becomes especially critical.

Reactor Netty principles explain how a reactive network server handles many connections on EventLoops, how data moves through the Channel Pipeline, and why handlers must avoid blocking. In RSocket Java applications, the Netty transport in `rsocket-transport-netty` handles network communication; the RSocket API typically represents payloads and interaction streams with reactive types. Do not assume that using RSocket means the server is running directly via `reactor.netty.tcp.TcpServer` or `reactor.netty.http.server.HttpServer`.

When designing a realtime service, consider these points:

- **Sessions can be long-lived:** avoid holding expensive per-session resources unnecessarily; track active connection count, lifetime, and disposal status.
- **Streams can be canceled:** when a peer disconnects or unsubscribes, stop upstream work when possible and release associated resources.
- **Both sides may have different speeds:** use appropriate demand and flow control; cap buffer sizes and concurrency levels.
- **Messages may require ordering:** pick combining operators that match business requirements rather than relying on arbitrary completion order of `flatMap` tasks.
- **Errors need clear boundaries:** determine whether an error belongs to one message, one stream, or the whole connection; prevent a local failure from tearing down unrelated sessions.
- **Never block I/O threads:** use reactive APIs for databases, HTTP, and message brokers whenever possible; isolate blocking libraries when they cannot yet be replaced.

An example at the Spring RSocket handler layer can return a `Flux` for a streaming route:

```java
@MessageMapping("device.telemetry")
public Flux<Telemetry> telemetry(DeviceQuery query) {
    return telemetryService.streamFor(query.deviceId());
}
```

The method returns a `Flux` to represent a telemetry data stream. The underlying service must honor cancellation, bound resources, and apply an appropriate backpressure policy. This snippet illustrates the reactive API of the RSocket application layer; the specific transport is configured separately.

## 11. Observing and Verifying the System

When a Reactor Netty service exhibits high latency or dropping throughput, inspect both the network layer and the reactive layer:

- **Thread dumps:** look for EventLoop threads executing JDBC, synchronous HTTP calls, waiting on locks, or sleeping.
- **Stage-by-stage latency:** measure time from message receipt to processing start and completion; separate upstream wait time from CPU time.
- **Connection and request metrics:** track active connections, request counts, errors, timeouts, and response times.
- **Buffers and concurrency:** inspect queues, buffers, active task counts, and queued task counts.
- **Cancellation and disposal:** verify that closing a connection or canceling a subscriber stops unneeded work.
- **Blocking detection:** use blocking-detection tools in development or testing environments to catch blocking calls accidentally running on inappropriate threads.

In tests, use `StepVerifier` to verify element counts, ordering, completion signals, errors, and cancellation behavior of a `Flux` or `Mono`. For real servers, add integration tests covering dropped connections, slow-reading clients, long-running streams, and concurrent load. A pipeline passing unit tests with a few elements does not prove it is memory- and latency-safe under thousands of connections.

## 12. Practical Design Rules

When implementing Reactor Netty or a reactive transport for a realtime system, use the following rules as a checklist:

1. Keep callbacks on the EventLoop short and non-blocking.
2. Prefer reactive clients, drivers, and APIs to avoid unnecessary thread switches.
3. Isolate blocking operations on a bounded scheduler; never use `block()` inside request processing paths.
4. Choose `flatMap`, `concatMap`, or `flatMapSequential` based on ordering and concurrency requirements.
5. Set explicit bounds on buffers, prefetch, concurrency, and retry counts.
6. Distinguish Reactive Streams demand, RSocket request-N, and TCP flow control when analyzing bottlenecks.
7. Treat cancellation, timeouts, and disposal as part of lifecycle design.
8. Measure real latency and load before changing EventLoop counts or thread pool sizes.

Reactor Netty performs effectively when the application preserves non-blocking behavior from data receipt through completion. The EventLoop handles I/O scheduling, Reactor expresses processing chains and demand, and the application decides how to bound work, handle errors, and release resources. When these responsibilities are clearly separated, a service can serve many concurrent connections while keeping latency and memory under control.
