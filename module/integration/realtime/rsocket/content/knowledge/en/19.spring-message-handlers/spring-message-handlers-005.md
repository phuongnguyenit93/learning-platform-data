# Choosing an Interaction Model from Handler Input and Output Types

## Lesson Objectives

In Spring RSocket, a handler method's signature expresses how the application receives data and emits results. The input parameter type indicates whether the handler receives a single payload or a stream of payloads; the return type indicates whether the handler returns no data, at most one result, or emits multiple results.

Spring uses these characteristics to map the handler to one of the four RSocket interaction models: request-response, fire-and-forget, request-stream, and request-channel.

After this lesson, you will be able to:

- Read a handler signature and identify the corresponding interaction model.
- Distinguish request cardinality from response cardinality.
- Choose appropriate Mono, Flux, and parameter types in Spring.
- Write an RSocketRequester client that invokes the right interaction type.
- Design request-channel when both sides need to exchange streams of data.
- Avoid pitfalls such as returning Flux when only one result is needed, using fire-and-forget when confirmation is required, or calling subscribe manually inside a handler.

## Principle: Look at Input and Output

An RSocket route does not determine the interaction type solely by route name. Spring analyzes the signature of the method annotated with @MessageMapping to determine incoming and outgoing data shapes.

There are two questions to answer:

1. **How many payloads does the handler receive?** A single payload or a stream of payloads?
2. **How many results does the handler emit?** No business response, at most one response, or multiple responses?

Common reactive types:

- **Mono<T>:** an asynchronous publisher that can emit at most one element of type T and then complete.
- **Flux<T>:** an asynchronous publisher that can emit zero, one, or many elements of type T and then complete.
- **Mono<Void>:** a publisher that only signals completion or error of work without emitting a business value.

In the examples below, DTO parameters such as `OrderRequest` represent a single input payload. A `Flux<OrderCommand>` parameter represents the input payload stream of a request-channel.

## Interaction Model Selection Table

This table summarizes common handler signatures:

| RSocket Model | Handler input | Typical return type | Meaning |
|---|---|---|---|
| Request-response | One payload `T` | `Mono<R>` | One request, at most one response |
| Fire-and-forget | One payload `T` | `Mono<Void>` | One request, no business response |
| Request-stream | One payload `T` | `Flux<R>` | One request, multiple responses |
| Request-channel | `Flux<T>` | `Flux<R>` | Bidirectional request stream and response stream |

`Mono` and `Flux` are not just return data types. They describe cardinality and the asynchronous lifecycle of a publisher. Specifically, with request-channel, the input parameter is a multi-element publisher; the handler consumes that stream and returns a publisher for the response direction.

```mermaid
flowchart TD
    A[Read input parameter] --> B{Single payload or stream?}
    B -->|Single payload T| C[Read return type]
    C -->|Mono<R>| D[Request-response]
    C -->|Mono<Void>| E[Fire-and-forget]
    C -->|Flux<R>| F[Request-stream]
    B -->|Flux<T>| G[Flux<R> response]
    G --> H[Request-channel]
```

These are typical signature patterns for designing handlers. Keep signatures clear and avoid overly broad return types or raw Publishers unless necessary, because generic types help Spring select codecs and convert payloads accurately.

## Request-response: One Request, One Result

Use request-response when the client sends one payload and needs at most one result to continue business logic. Examples: looking up inventory levels, fetching a user profile, or calculating an order's price.

Server side:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record StockRequest(String sku) {}

record StockView(String sku, int available) {}

@Controller
class StockController {

    private final StockService stockService;

    StockController(StockService stockService) {
        this.stockService = stockService;
    }

    @MessageMapping("stock.lookup")
    Mono<StockView> lookup(StockRequest request) {
        return stockService.find(request.sku());
    }
}
```

The input is a single `StockRequest`; the output is `Mono<StockView>`. This is request-response. The Mono may emit one StockView and complete, or complete empty if the service has no result according to the application contract.

The client invokes the route with `retrieveMono`:

```java
Mono<StockView> result = requester
    .route("stock.lookup")
    .data(new StockRequest("SKU-42"))
    .retrieveMono(StockView.class);
```

Use request-response when the result needs to be correlated with the initial request. If the handler needs to emit multiple updates over time, consider request-stream. If the client needs to continuously send multiple payloads, consider request-channel.

## Fire-and-forget: Send One Request, Do Not Wait for a Business Response

Use fire-and-forget when the client sends a signal or command without needing a response from the server in that interaction. Examples: recording a telemetry event, emitting an invalidation signal, or sending a best-effort notification.

Server side:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Mono;

record ViewEvent(String itemId, String action) {}

@Controller
class ViewEventController {

    private final ViewEventService eventService;

    ViewEventController(ViewEventService eventService) {
        this.eventService = eventService;
    }

    @MessageMapping("views.record")
    Mono<Void> record(ViewEvent event) {
        return eventService.record(event);
    }
}
```

The input is a single payload. `Mono<Void>` represents server-side asynchronous work that emits no response payload. Whether the handler completes or errors still matters for internal processing lifecycle and logs, but the requester receives no business result via fire-and-forget.

The client calls `send()`:

```java
Mono<Void> sent = requester
    .route("views.record")
    .data(new ViewEvent("item-42", "OPEN"))
    .send();
```

Distinguish two things:

- `send()` completing on the client side indicates that the client's send operation finished per the API and transport.
- It does not confirm that the server committed data or finished business processing.

If the client needs to know the server accepted a command, use request-response to return an acknowledgement or design a command ID accompanied by a status-query route. Do not choose fire-and-forget for critical operations just to avoid waiting for a response.

## Request-stream: One Request, Multiple Responses

Use request-stream when a single initial request opens a stream of data from the server to the client. Examples: watching prices, device status, job progress, or changes to an object.

Server side:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

record PriceWatch(String symbol) {}

record PriceTick(String symbol, long sequence, double price) {}

@Controller
class PriceController {

    private final PriceService priceService;

    PriceController(PriceService priceService) {
        this.priceService = priceService;
    }

    @MessageMapping("prices.watch")
    Flux<PriceTick> watch(PriceWatch request) {
        return priceService.watch(request.symbol());
    }
}
```

The input is still a single `PriceWatch` payload, while the output is `Flux<PriceTick>`. Therefore, this is request-stream rather than request-channel.

The client calls `retrieveFlux`:

```java
Flux<PriceTick> ticks = requester
    .route("prices.watch")
    .data(new PriceWatch("ACME"))
    .retrieveFlux(PriceTick.class);
```

The client can receive multiple elements over time. The stream can complete when the data source ends, emit an error when a failure occurs, or be cancelled when the client is no longer interested.

Request-stream does not mean the server emits infinitely. Define termination conditions, timeout/idle policies, and cleanup of subscriptions to data sources. If data needs to be replayed after a reconnect, the event source must support state storage or cursors at the application level.

## Request-channel: Two Data Streams

Use request-channel when the client sends multiple payloads and the server can also emit multiple response payloads within the same interaction. This fits collaborative sessions, bidirectional telemetry, device control, or processing a series of commands while the server sends progress.

Server side:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

record DeviceCommand(String deviceId, String action) {}

record DeviceEvent(String deviceId, String state) {}

@Controller
class DeviceChannelController {

    private final DeviceService deviceService;

    DeviceChannelController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.channel")
    Flux<DeviceEvent> channel(Flux<DeviceCommand> commands) {
        return commands.concatMap(deviceService::handle);
    }
}
```

The `Flux<DeviceCommand>` parameter indicates that the handler receives a stream of commands. The `Flux<DeviceEvent>` result is the response stream sent back to the client. This is request-channel.

The client calls `retrieveFlux` and passes a publisher as input data:

```java
Flux<DeviceCommand> commands = Flux.just(
    new DeviceCommand("device-7", "START"),
    new DeviceCommand("device-7", "SET_LEVEL"),
    new DeviceCommand("device-7", "STOP")
);

Flux<DeviceEvent> events = requester
    .route("devices.channel")
    .data(commands)
    .retrieveFlux(DeviceEvent.class);
```

In this example, `concatMap` processes each command in order and waits for the previous command's result Mono to complete before processing the next command. If `flatMap` is used, multiple commands can be processed concurrently; response event order may differ from command order. When concurrency is needed, set explicit limits.

Request-channel allows both directions to complete independently. The client can finish sending all commands and continue receiving events. The server can also complete the response direction while the client is still sending requests, depending on design. Completing one direction does not mean cancelling the entire channel.

Do not call `subscribe()` inside the handler to process `commands`. Return the publisher so Spring/Reactor can manage subscription, demand, cancellation, and errors according to the interaction lifecycle.

## Reading Signatures with Synchronous and Reactive Types

Spring supports various payload and return types, but in reactive RSocket applications, `Mono` and `Flux` signatures usually make intent clearest.

Some guidelines:

- A single payload parameter like `StockRequest request` represents one request payload.
- A `Flux<Command>` parameter represents the request stream of a request-channel.
- `Mono<Response>` represents at most one result.
- `Mono<Void>` represents emitting no response payload.
- `Flux<Response>` represents multiple responses.

Do not use `Flux<Response>` simply because the service uses Reactor. If business logic produces only one result, `Mono<Response>` expresses the true cardinality and lets the client use `retrieveMono`. Conversely, do not force an update stream into a Mono by taking only the first element if the client needs continuous updates.

A method returning a synchronous object may be simple for lightweight CPU tasks, but if I/O or processing could take time, return an appropriate publisher so network threads are not blocked. Do not wrap a blocking call in `Mono.just(...)` and assume it has become non-blocking; use an appropriate scheduler or reactive I/O API.

## Choosing Based on Business Needs

| Client question | Suitable model | Example |
|---|---|---|
| I send one request and need one result | Request-response | Inventory lookup |
| I only send a signal, no business response needed | Fire-and-forget | Record view event |
| I subscribe to a data source and receive many updates | Request-stream | Watch market prices |
| I send many commands and receive many events in the same session | Request-channel | Device control |
| I need confirmation that a command was accepted | Request-response | Return command ID or ACCEPTED status |
| I need to track progress of a long-running task | Request-stream or channel | Track job by command ID |

Start from the business contract: what data is sent, what response is needed, and who controls the lifetime of the interaction. Only then choose the Java signature.

## Common Model Selection Mistakes

### Returning Mono<Void> When the Client Expects Confirmation

Mono<Void> emits no response payload. If the client calls `retrieveMono(Ack.class)` on a fire-and-forget route, the contract mismatches. To receive an Ack, the handler must return a response type such as `Mono<Ack>` and the client uses request-response.

### Returning Flux When There Is Only One Result

Flux still works with one element, but it signals the capability to emit multiple elements. If the business operation only has one result, Mono is clearer and avoids misleading readers into thinking the route is a stream.

### Using a Single Parameter While Assuming the Handler Is Request-Channel

A `Command command` parameter is a single input payload. Even if the method returns Flux, the interaction is still request-stream: one request opens multiple responses. To receive a request stream, the handler needs a parameter of type `Flux<Command>`.

### Taking an Input Flux but Subscribing Manually

The following example is incorrect:

```java
@MessageMapping("commands.bad")
Mono<Void> handle(Flux<Command> commands) {
    commands.subscribe(commandService::handle);
    return Mono.empty();
}
```

Manual subscription detaches processing lifecycle from the RSocket interaction. Spring can no longer properly manage demand, errors, and cancellation for that work. Return the composed publisher from the pipeline instead of creating a side subscription:

```java
@MessageMapping("commands.good")
Mono<Void> handle(Flux<Command> commands) {
    return commands
        .concatMap(commandService::handle)
        .then();
}
```

If the client needs to receive events while sending commands, change the return type to `Flux<Event>` and design the corresponding channel pipeline.

### Using Fire-and-Forget for High-Reliability Operations

FNF does not return a business acknowledgement. For operations with critical side effects, you need acceptance confirmation, idempotency, status queries, or durable storage depending on requirements.

### Forgetting Stream Lifecycle

Request-stream and request-channel can be long-lived. Perform cleanup on complete, error, or cancel; limit resources and define behavior when the client disconnects.

## Testing Signatures and Interaction Types

Tests should verify the exact number of elements and completion mode, not merely that the route responds.

Request-response:

```java
StepVerifier.create(
        requester.route("stock.lookup")
            .data(new StockRequest("SKU-42"))
            .retrieveMono(StockView.class)
    )
    .expectNextMatches(view -> view.sku().equals("SKU-42"))
    .verifyComplete();
```

Fire-and-forget:

```java
StepVerifier.create(
        requester.route("views.record")
            .data(new ViewEvent("item-42", "OPEN"))
            .send()
    )
    .verifyComplete();
```

Testing FNF requires verifying side effects through a mock repository, spy, or observable server-side state. `send()` completing does not prove that server-side business state was committed.

Request-stream:

```java
StepVerifier.create(
        requester.route("prices.watch")
            .data(new PriceWatch("ACME"))
            .retrieveFlux(PriceTick.class)
            .take(3)
    )
    .expectNextCount(3)
    .verifyComplete();
```

Request-channel:

```java
Flux<DeviceCommand> commands = Flux.just(
    new DeviceCommand("device-7", "START"),
    new DeviceCommand("device-7", "STOP")
);

StepVerifier.create(
        requester.route("devices.channel")
            .data(commands)
            .retrieveFlux(DeviceEvent.class)
    )
    .expectNextCount(2)
    .verifyComplete();
```

The snippets above illustrate testing client publishers; in integration tests, start a real or test RSocket server, configure codecs, and connect the requester. For long-lived streams, use `thenCancel()` or `take(n)` to test intentional termination and cleanup.

## Practical Workflow for Choosing a Model

Before writing a method, follow this sequence:

1. Determine whether the client sends one payload or multiple payloads.
2. Determine whether the server needs to return no data, one result, or multiple results.
3. Choose the matching parameter and return type signatures.
4. Choose the client API matching the contract: `retrieveMono`, `send`, or `retrieveFlux`.
5. Define complete, error, cancel, timeout, and backpressure behavior.
6. Check whether the client needs business acknowledgement or post-send status tracking.
7. Write integration tests to confirm the interaction type and lifecycle.

An easy rule of thumb: single input plus Mono output is request-response; single input plus Mono<Void> is fire-and-forget; single input plus Flux output is request-stream; Flux input plus Flux output is request-channel. When designed around cardinality and business needs, Spring RSocket signatures clearly express the communication contract between client and server.
