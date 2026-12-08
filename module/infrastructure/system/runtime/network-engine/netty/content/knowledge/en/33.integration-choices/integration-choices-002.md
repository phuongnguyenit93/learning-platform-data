# What Programming Model Does Reactor Netty Add

Reactor Netty adds a **reactive programming model** on top of Netty's asynchronous, event-driven I/O capabilities. Instead of manually organizing the entire processing flow using callbacks, `ChannelHandler`, and `ChannelFuture`, an application can represent network data and results as `Mono` or `Flux`, and compose them using operators such as `map`, `flatMap`, `filter`, `timeout`, `retryWhen`, and `onErrorResume`.

This model is based on Reactive Streams and Project Reactor. It helps describe a composable asynchronous processing flow with error propagation, task cancellation, and data demand regulation (backpressure). Reactor Netty still uses Netty at the transport layer: `EventLoop`, `Channel`, pipeline, sockets, and buffer management remain the underlying execution foundation.

## 1. From Netty's Event-Driven API to a Reactive API

Netty provides a high-performance asynchronous networking foundation. A connection is represented by a `Channel`; read, write, connect, and channel-close events flow through a pipeline composed of multiple `ChannelHandler` instances. I/O operations typically complete via callbacks or `ChannelFuture`.

For example, with the low-level Netty API, a handler may receive data in `channelRead`, process a `ByteBuf`, and then call `writeAndFlush`. This approach gives fine-grained control over the pipeline and resource lifecycle, but when business logic needs to call multiple services, combine multiple results, or process long data streams, developers must manually coordinate callbacks, state, error handling, and orchestration across operations.

Reactor Netty provides a reactive API layer for the protocols and transports it supports. The application describes results or data streams using Reactor types; Reactor Netty translates those operations down to Netty to perform the actual I/O.

```mermaid
flowchart TD
    A[Application] --> B[Mono / Flux and Reactor operators]
    B --> C[Reactor Netty: HTTP, TCP, and UDP client/server]
    C --> D[Netty: Channel, Pipeline, EventLoop, ByteBuf]
    D --> E[Socket and OS]
```

The two layers have different responsibilities:

- **Netty** provides the data transport mechanism and fine-grained control over connections, pipelines, buffers, and `Channel` lifecycles.
- **Reactor Core** provides reactive data types and operators to describe, compose, and regulate asynchronous streams.
- **Reactor Netty** bridges those two parts, providing networking APIs that return or consume Reactive Streams types.

Therefore, Reactor Netty does not replace EventLoop or Channel. It changes how the application layer expresses and coordinates networking work.

## 2. Reactive Streams as the Core Contract

Reactive Streams defines an asynchronous protocol between a data producer and a data consumer. The key components are:

| Component | Role |
| --- | --- |
| `Publisher<T>` | Emits a sequence of signals containing data of type `T` or terminates with an error. |
| `Subscriber<T>` | Receives signals from a publisher. |
| `Subscription` | Represents the registration between the two sides; the subscriber uses it to request data or cancel the subscription. |
| `Processor<T, R>` | Acts as both a subscriber of input data and a publisher of output data. |

A subscriber receives `onSubscribe`, and can then call `request(n)` to signal how many elements it is ready to accept. The publisher sends at most the requested demand, then emits `onComplete` upon completion or `onError` on failure. The subscriber can also call `cancel()` to stop receiving data.

This contract forms the basis for backpressure: the consumer can regulate the rate at which data enters its processing stage. This is useful when a network source emits data faster than the application can decode, write to a database, or forward to another service.

## 3. `Mono` and `Flux` Represent Network Results

Project Reactor implements Reactive Streams using two frequently used types:

| Type | Number of Elements | Common Use Cases |
| --- | --- | --- |
| `Mono<T>` | Zero or one element | An HTTP response, a lookup result, a bind operation, or a single business result. |
| `Flux<T>` | Zero, one, or many elements | A byte stream, multiple records, continuous events, or chunked streaming data. |

These types are not threads, nor do they spawn a thread per request. They describe a sequence of signals that can be composed before execution. Only when a subscriber subscribes does the publisher begin or trigger work according to the data source's implementation.

For example, a client can represent an HTTP response body as a `Mono<String>`:

```java
Mono<String> greeting = HttpClient.create()
    .get()
    .uri("http://localhost:8080/hello")
    .responseContent()
    .aggregate()
    .asString();
```

`greeting` describes an asynchronous result. In a reactive application, the caller can return `Mono<String>` further up to compose with other business logic instead of blocking the current thread to obtain the string immediately.

Operators express relationships between operations:

```java
Mono<String> result = fetchProfile(userId)
    .flatMap(profile -> fetchPermissions(profile.id())
        .map(permissions -> format(profile, permissions)))
    .timeout(Duration.ofSeconds(3))
    .onErrorResume(TimeoutException.class,
        error -> Mono.just("Data temporarily unavailable"));
```

In this example, fetching permissions runs only after the profile is retrieved; `map` transforms the result, `timeout` sets a time limit, and `onErrorResume` provides an error-handling branch. Here `fetchProfile` and `fetchPermissions` represent APIs returning `Mono`; they may use Reactor Netty to communicate over the network.

## 4. Backpressure Connects Application Demand to I/O Flow

In network processing, data can arrive continuously. If an application reads quickly from a socket but processes slowly, data can accumulate in queues and buffers, increasing both latency and memory consumption.

With Reactive Streams, a subscriber signals demand via `request(n)`. Reactor operators propagate and adjust that demand along the processing chain. Reactor Netty coordinates this model with Netty's read/write mechanisms to control how network data enters and leaves the reactive chain.

For example, when receiving a data stream, an application can process it incrementally instead of loading all of it into memory:

```java
Flux<String> lines = inbound.receive()
    .asString()
    .map(String::trim)
    .filter(line -> !line.isEmpty());

return lines
    .concatMap(this::processLine)
    .then();
```

`concatMap` processes each element sequentially in order, which fits when business logic requires preserving processing order. If business logic permits concurrent processing, `flatMap` with an appropriate concurrency limit can be considered. Operator selection affects ordering, parallelism, and the amount of work in flight.

Backpressure is a throttling mechanism within the processing chain. It does not guarantee that the remote sender immediately stops emitting data: data can still sit in OS, TCP, Netty, or network device buffers. Applications must design message size limits, timeouts, and queue capacities suited to the actual protocol.

For outbound data, APIs like `send` and `sendString` accept a publisher. This allows generating data as a stream and letting the network layer consume it asynchronously rather than requiring the entire content to be materialized upfront in a large array.

## 5. Example: Building an HTTP Server and Client

Reactor Netty can be used standalone to build an HTTP server. The route handler returns a publisher representing the work of sending the response:

```java
import reactor.core.publisher.Mono;
import reactor.netty.DisposableServer;
import reactor.netty.http.server.HttpServer;

public class GreetingServer {
    public static void main(String[] args) {
        DisposableServer server = HttpServer.create()
            .host("0.0.0.0")
            .port(8080)
            .route(routes -> routes.get("/hello", (request, response) ->
                response.header("Content-Type", "text/plain; charset=UTF-8")
                    .sendString(Mono.just("Hello from Reactor Netty"))))
            .bindNow();

        // Wait for server termination on the application startup thread.
        server.onDispose().block();
    }
}
```

The handler does not need to spawn a thread per connection. `sendString` takes a `Mono<String>` and returns a publisher representing the response-sending process. `bindNow()` and `onDispose().block()` in the example belong to the startup bootstrap, waiting on the server lifecycle on the main thread; do not put this blocking pattern inside handlers running on the EventLoop.

An HTTP client can create a publisher for the response body:

```java
import java.time.Duration;
import reactor.core.publisher.Mono;
import reactor.netty.http.client.HttpClient;

public class GreetingClient {
    static Mono<String> fetchGreeting() {
        return HttpClient.create()
            .get()
            .uri("http://localhost:8080/hello")
            .responseContent()
            .aggregate()
            .asString();
    }

    public static void main(String[] args) {
        // Block at the CLI program boundary to print the result.
        String body = fetchGreeting().block(Duration.ofSeconds(5));
        System.out.println(body);
    }
}
```

In a server application or a WebFlux application, return the publisher onward so the calling layer decides how to compose and consume the result. `block()` is only suitable at a controlled synchronous boundary, such as a CLI program or an integration point that must invoke a synchronous API. Never call `block()` on an EventLoop or inside a reactive request-processing chain.

Note: `aggregate()` collects the entire body into one result before converting it to a string. This is convenient for small payloads, but can consume significant memory for large responses. For large or continuous streaming data, process each element of the `Flux`.

## 6. EventLoop Remains the Execution Foundation

Reactor Netty relies on Netty's EventLoop model to serve many connections with a controlled number of I/O threads. Reactive callbacks and operators typically continue running on the thread that emitted the current signal unless the chain switches to another scheduler. Therefore, using `Mono` or `Flux` does not automatically turn synchronous code into non-blocking code.

The following operations can stall the EventLoop if executed directly inside a handler:

- Calling a synchronous database or HTTP API and waiting for the result.
- Long-running synchronous file reads/writes.
- Calling `Thread.sleep`, `Future.get`, `CountDownLatch.await`, or `block()`.
- Performing heavy computation inside an I/O callback.

If a synchronous API must be integrated temporarily, offload that call to a scheduler meant for potentially blocking tasks:

```java
Mono<Result> result = Mono.fromCallable(() -> legacyService.load(id))
    .subscribeOn(Schedulers.boundedElastic());
```

Here `Schedulers.boundedElastic()` is designed for potentially blocking work with bounded resources. For new systems, prefer database and network clients with asynchronous or reactive APIs to keep the processing chain non-blocking end-to-end.

Two operators commonly used when adjusting schedulers are:

- `subscribeOn` affects where subscription begins and where the upstream source executes.
- `publishOn` switches execution of downstream signals starting from the operator's position.

Switching schedulers carries overhead and affects execution ordering. Only use it when there is a clear reason, especially to isolate blocking or CPU-heavy work from the EventLoop.

## 7. Errors, Cancellation, and Resource Lifecycle

In a reactive chain, errors propagate via the `onError` signal. Applications can handle errors at the right place with `onErrorResume`, transform errors with `onErrorMap`, set time limits with `timeout`, or retry with `retryWhen`.

Retries must be based on the nature of the operation. A read request may be safe to retry on transient failures; a write or payment request can cause duplicate side effects if the server already processed it but the response was lost. For operations with side effects, idempotency keys or business-level safeguards are required before configuring retries.

When a subscriber cancels its subscription, the cancellation signal propagates upstream to the publisher to stop still-stoppable work and release related resources. How much cancellation is honored by a network operation or remote server depends on the execution stage and protocol; do not assume client-side cancellation always rolls back server-side work that has already started.

Reactor Netty still uses Netty's reference-counted `ByteBuf`. When working through high-level conversions such as `asString()`, most buffer details are managed by the API. If extracting a `ByteBuf` from the chain to store or pass elsewhere, you must understand ownership and reference lifecycles: only `retain()` when retaining extra ownership, and `release()` the exact number of times required by the API contract. Holding buffers too long or releasing them incorrectly can cause memory leaks or access-after-free errors.

## 8. Which Ecosystems Does Reactor Netty Integrate With?

Reactor Netty can be used directly via its HTTP, TCP, and UDP APIs to build clients or servers. For UDP, `UdpClient` and `UdpServer` provide a way to handle datagrams as reactive streams. UDP does not guarantee delivery, ordering, or deduplication like TCP; applications must add acknowledgments, sequence numbering, or recovery mechanisms themselves if business logic requires those guarantees. Reactor Netty is also a common transport choice in the reactive Spring ecosystem:

- **Spring WebFlux** provides the model for building reactive web applications. Reactor Netty is often used as the default HTTP runtime in many WebFlux configurations, though WebFlux can also integrate with other servers/clients.
- **WebClient** provides Spring's reactive HTTP client API. When using the Reactor Netty connector, WebClient leverages Reactor Netty's HTTP client and I/O mechanisms.
- **Project Reactor** provides operators and `Mono`/`Flux` types, allowing network calls to be composed with data processing, caching, timeouts, and other asynchronous sources.

Keep the layers of responsibility distinct: WebFlux is Spring's web model; Reactor Core is the reactive library; Reactor Netty is the Netty-based networking layer. Using Reactor Netty does not require building the application with Spring, and using WebFlux does not imply every component in the system must use Reactor Netty.

## 9. When to Choose Netty Directly vs. Reactor Netty?

| Criterion | Netty Directly | Reactor Netty |
| --- | --- | --- |
| Code organization | `ChannelHandler`, callbacks, `ChannelFuture`, and pipeline. | `Mono`, `Flux`, operators, and Reactive Streams. |
| Level of control | Fine-grained control over pipeline, events, `ByteBuf`, and `Channel` lifecycle. | Focuses on data flow and business logic; still relies on Netty underneath. |
| Coordinating multiple async operations | Manually organize callbacks, state, and error handling. | Compose publishers with operators, with unified error and cancellation contracts. |
| Data throttling | Use Netty's read/write mechanisms and watermarks directly in implementation. | Combines Reactive Streams demand with Netty's I/O mechanisms. |
| Appropriate when | Building custom protocols, needing deep control, or integrating existing handlers directly. | Building HTTP/TCP client-server apps or handling UDP datagrams as reactive streams. |

Choose Reactor Netty when the workload primarily involves HTTP/TCP exchange, UDP datagram handling, composing multiple async calls, streaming data, and integrating with Project Reactor or Spring WebFlux. Choose Netty directly when the protocol requires specialized byte-level handling, fine-grained pipeline control, or the team wants to work directly with Netty's abstractions.

The two options are not mutually exclusive at the architectural level. A system can use Reactor Netty for standard HTTP client/server traffic and use Netty directly for a custom transport or protocol. Decisions should be based on required control, the API style used by the rest of the application, and the team's operational readiness.

## 10. Common Design Mistakes

1. **Assuming reactive means multithreaded.** `Mono` and `Flux` describe signals; they do not spawn threads by themselves. Understand schedulers and actual signal-emitting threads.
2. **Blocking the EventLoop.** A `block()` call or prolonged synchronous call inside a handler can stall many connections sharing that EventLoop.
3. **Buffering large streams into memory.** `aggregate()` is convenient for small payloads; for large streams, process chunks incrementally and set size limits.
4. **Using `flatMap` without bounding concurrency.** Excessive concurrent operations can overwhelm downstream services or increase queued work. Choose an appropriate concurrency level and error-handling strategy.
5. **Blindly retrying operations with side effects.** Retries can execute business operations multiple times without idempotency safeguards.
6. **Mismanaging `ByteBuf`.** Retaining or releasing buffers outside the reference-counting lifecycle can cause memory leaks or memory access errors.
7. **Creating scattered subscriptions inside business steps.** Arbitrary `subscribe()` calls break the processing chain, making it hard for callers to control errors, cancellation, and lifecycle. Normally, return publishers so the flow owner decides where to subscribe.

## 11. Mental Model to Remember

Netty provides asynchronous, event-driven I/O. Reactor Core provides the Reactive Streams model with `Mono`, `Flux`, error signals, cancellation, and backpressure. Reactor Netty combines these two so applications can describe network operations as composable asynchronous data streams.

When designing a Reactor Netty-based application, answer three questions: whether data is a single result or a stream (`Mono` or `Flux`); how consumption demand and memory bounds are controlled; and which processing can run on the EventLoop versus what must be offloaded to another scheduler. Answering these three clearly lets you leverage the reactive model while respecting Netty's operational principles.
