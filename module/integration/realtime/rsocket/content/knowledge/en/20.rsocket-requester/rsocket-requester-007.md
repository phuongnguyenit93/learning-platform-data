# Creating a Request-Channel from an Input Publisher

## Lesson Objectives

`RSocketRequester` allows sending a publisher as the request's input data source. When the publisher has multiple elements and the client receives results via `retrieveFlux()`, Spring executes a **request-channel** interaction: the client emits a stream of payloads to the server while simultaneously receiving a stream of response payloads.

After this lesson, you can:

- Create a request-channel from a `Flux<T>` or a Reactive Streams-compatible Publisher.
- Declare the input element type using `data(publisher, elementClass)`.
- Receive response data using `retrieveFlux()`.
- Distinguish request-channel from request-stream and fire-and-forget.
- Combine source publishers, routes, metadata, and codecs.
- Manage backpressure, completion, errors, and cancellation in both directions.
- Test outbound data, inbound data, and the channel lifecycle.

## When Does RSocketRequester Create a Request-Channel?

A request-channel has two data streams belonging to the same interaction:

- The **request** stream travels from requester to responder.
- The **response** stream travels from responder back to requester.

In Spring, the interaction type is implicitly determined from the cardinality of the input and output data. When the input is a multi-value publisher, `retrieveFlux()` creates a request-channel interaction. When the input is a single value and the output is a Flux, the interaction is a request-stream.

| Client Input Data | Response Reception | Interaction Type |
|---|---|---|
| A single object or single-value publisher | `retrieveMono()` | Request-response |
| A single object or single-value publisher | `retrieveFlux()` | Request-stream |
| Multi-value publisher | `retrieveFlux()` | Request-channel |
| A single object or single-value publisher | `send()` | Fire-and-forget |

There is no many-to-one RSocket interaction. Therefore, do not use `retrieveMono()` with a multi-value publisher as request input. Spring will report an error because a request stream cannot be paired into a single request-response.

```mermaid
flowchart TD
    A[Choose input Publisher] --> B{Input cardinality}
    B -->|Single value| C{Output reception}
    C -->|retrieveMono| D[Request-response]
    C -->|retrieveFlux| E[Request-stream]
    C -->|send| F[Fire-and-forget]
    B -->|Multiple values| G[retrieveFlux]
    G --> H[Request-channel]
```

Cardinality is a property of the publisher Spring receives, not the number of elements that happen to be emitted in a particular run. A `Flux<T>` that emits only one element at runtime is still a multi-value publisher according to the type contract. If you want request-response, send a single payload instead of wrapping it in a Flux.

## Preparing a Publisher Containing Request Payloads

Suppose the client needs to send device control commands. Each command is a separate payload:

```java
import reactor.core.publisher.Flux;

record DeviceCommand(
    String deviceId,
    String action,
    long sequence
) {}

Flux<DeviceCommand> commands = Flux.just(
    new DeviceCommand("device-7", "START", 1),
    new DeviceCommand("device-7", "SET_LEVEL", 2),
    new DeviceCommand("device-7", "STOP", 3)
);
```

Publishers can come from many sources:

- `Flux.just(...)` for a finite set of commands.
- `Flux.fromIterable(...)` for a collection or iterator.
- `Flux.fromStream(...)` for a Java Stream source.
- A reactive message source or event source.
- A publisher built from incrementally read data.

Each element emitted from the publisher is encoded into a separate request payload within the same channel. The publisher is not serialized as a single object containing the whole list. This is the key difference between sending a collection as a payload and sending a multi-value publisher.

With a collection:

```java
requester.route("devices.batch")
    .data(List.of(command1, command2, command3))
    .retrieveMono(BatchResult.class);
```

The server receives one payload containing the entire list. With a publisher:

```java
requester.route("devices.channel")
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceEvent.class);
```

The server receives each payload sequentially over a request-channel.

## Sending the Publisher with RSocketRequester

This is the primary call pattern for creating a channel:

```java
Flux<DeviceEvent> events = requester
    .route("devices.channel")
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceEvent.class);
```

The steps mean:

1. `route("devices.channel")` selects the responder route that will handle it. The route is placed in the metadata of the opening request.
2. `data(commands, DeviceCommand.class)` declares the input publisher and the type of each element.
3. `retrieveFlux(DeviceEvent.class)` declares the response type and requests a result stream.
4. When `events` is subscribed to, the interaction executes and the `commands` publisher is consumed according to the receiver's demand.

### Why Declare the Element Type?

`RequestSpec.data(Object)` can accept a Publisher. However, when the publisher emits multiple elements of the same type, the following overload is clearer and more efficient:

```java
.data(commands, DeviceCommand.class)
```

The element type lets Spring find the matching encoder once at the start, rather than inspecting the type and looking up an encoder for every element. It also explicitly expresses the serialization contract of the request stream.

If the element type has generic parameters, use `ParameterizedTypeReference`:

```java
import org.springframework.core.ParameterizedTypeReference;

record CommandEnvelope<T>(
    String correlationId,
    T payload
) {}

Flux<CommandEnvelope<DeviceCommand>> envelopes = commandSource();

Flux<DeviceEvent> events = requester
    .route("devices.channel")
    .data(
        envelopes,
        new ParameterizedTypeReference<CommandEnvelope<DeviceCommand>>() {}
    )
    .retrieveFlux(DeviceEvent.class);
```

Do not use `Object.class` if elements actually require codecs for a specific type. An ambiguous type may prevent the encoder from choosing the proper serialization or lose generic information.

## Complete Client-Side Example

The following example encapsulates publisher creation and opening the channel inside a client service:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

record DeviceCommand(String deviceId, String action, long sequence) {}
record DeviceEvent(String deviceId, long sequence, String state) {}

@Service
class DeviceChannelClient {

    private final RSocketRequester requester;

    DeviceChannelClient(RSocketRequester.Builder requesterBuilder) {
        this.requester = requesterBuilder.tcp("localhost", 7000);
    }

    Flux<DeviceEvent> execute(String deviceId) {
        Flux<DeviceCommand> commands = Flux.just(
            new DeviceCommand(deviceId, "START", 1),
            new DeviceCommand(deviceId, "SET_LEVEL", 2),
            new DeviceCommand(deviceId, "STOP", 3)
        );

        return requester
            .route("devices.channel")
            .data(commands, DeviceCommand.class)
            .retrieveFlux(DeviceEvent.class);
    }
}
```

The `execute` method returns a Flux instead of calling `subscribe()` itself. The caller of the service decides when to consume events and when to terminate the subscription. This ensures cancellation and errors propagate cleanly into the application's pipeline.

Example at the application layer:

```java
deviceChannelClient.execute("device-7")
    .doOnNext(event -> log.info("Device event: {}", event))
    .doOnError(error -> log.warn("Channel failed", error))
    .doFinally(signal -> log.info("Channel ended: {}", signal))
    .subscribe();
```

In a real application, manage the subscription according to the session or task lifecycle. Do not create unmanaged subscriptions on every call if the service needs to close the channel when a user leaves a session.

## Corresponding Handler on the Server Side

For the channel to work, the responder must have a handler accepting an input publisher. A typical signature takes `Flux<Request>` and returns `Flux<Response>`:

```java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record DeviceCommand(String deviceId, String action, long sequence) {}

record DeviceEvent(
    String deviceId,
    long sequence,
    String state
) {}

@Controller
class DeviceChannelController {

    private final DeviceService deviceService;

    DeviceChannelController(DeviceService deviceService) {
        this.deviceService = deviceService;
    }

    @MessageMapping("devices.channel")
    Flux<DeviceEvent> channel(Flux<DeviceCommand> commands) {
        return commands.concatMap(this::handle);
    }

    private Mono<DeviceEvent> handle(DeviceCommand command) {
        return deviceService.apply(command)
            .map(result -> new DeviceEvent(
                command.deviceId(),
                command.sequence(),
                result.state()
            ));
    }
}
```

Here:

- `Flux<DeviceCommand>` is the request stream Spring provides to the handler.
- `concatMap` processes each command in order.
- Each `Mono<DeviceEvent>` result becomes an element of the response Flux.
- When the command publisher completes and in-flight operations finish, the response Flux in this example also completes.

If `flatMap` is used, multiple commands can be processed concurrently. That can increase throughput, but events may arrive out of command order. If business logic depends on order, use `concatMap` or design explicit sequencing/ordering.

## Using a Publisher Backed by a Real Data Source

The publisher does not have to be a static list. For example, a client can transform events from a reactive source into commands:

```java
Flux<DeviceCommand> commands = uiEventSource
    .filter(event -> event.isAction())
    .map(event -> new DeviceCommand(
        event.deviceId(),
        event.action(),
        event.sequence()
    ));

Flux<DeviceEvent> responses = requester
    .route("devices.channel")
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceEvent.class);
```

The publisher is only consumed when the channel is subscribed to. If the source is a cold publisher, each subscription may create a new data stream. If the source is a hot publisher, events emitted before subscription starts may be missed depending on the source's semantics.

Therefore, explicitly decide:

- Does the command source replay data or not?
- On reconnect, should commands replay from the beginning or resume from a saved sequence?
- Does each subscription create a new source stream or share a single stream?
- If the client cancels, can the event source stop or does it keep producing data?
- Is a bounded buffer needed between the event source and the channel?

If each subscription must create an independent publisher, use `Flux.defer(...)` to initialize the source per subscription:

```java
Flux<DeviceCommand> commands = Flux.defer(
    () -> commandRepository.readPending(deviceId)
);
```

Do not hold an already-consumed Java Stream and reuse it across multiple subscriptions. If the source needs to be recreated, create a new Stream inside `defer` or switch to a Publisher with an appropriate lifecycle.

## Backpressure on Both Request and Response Directions

Request-channel has Reactive Streams backpressure in both directions.

- On the request direction, the responder requests more commands when it has capacity to process them.
- On the response direction, the requester requests more events when the subscriber is ready to receive them.
- Demand in one direction does not replace demand in the other direction.

For example, the client emits commands from a publisher reading a file or database. If the server processes slowly, demand throttles how many more commands are sent. If the client consumes events slowly, demand on the response direction helps the responder throttle event emission.

Do not assume every publisher source respects backpressure equally. An adapter for a callback API or hot source may need buffering, dropping, or another strategy. Check the source's semantics and set buffer limits.

Avoid the following patterns:

```java
// Do not load all data into memory before opening the channel.
List<DeviceCommand> allCommands = commandRepository.loadAll();

// Do not block waiting for responses on an event loop.
List<DeviceEvent> allEvents = responses.collectList().block();
```

For large datasets, emit incrementally from a reactive source and consume responses as a stream. When results must be collected for a small report, impose limits on item count or size before collecting.

## Independent Bidirectional Completion

Completion of the input publisher means the requester will send no more commands. It does not necessarily terminate the response immediately. The responder can continue emitting events generated from earlier commands or emit final results.

For example, the client finishes sending a list of commands while the server is still running background work. The handler can chain responses from an independent status source:

```java
@MessageMapping("jobs.channel")
Flux<JobEvent> submitAndWatch(Flux<JobCommand> commands) {
    Mono<Void> accepted = commands
        .concatMap(jobService::accept)
        .then();

    return accepted.thenMany(jobService.watchActiveJobs());
}
```

This snippet illustrates completing request consumption before starting to emit monitoring events. If events need to be emitted as each command arrives, compose the publishers according to the required business semantics rather than waiting for all input to complete.

Conversely, the responder can complete the response stream first while the requester is still sending. After the response Flux completes, the client must still obey channel and request publisher lifecycles per the API/interaction contract. If the goal is to maintain bidirectional exchange, design both publishers with explicit termination conditions.

## Complete, Error, and Cancel

These three signals have distinct meanings:

| Signal | Meaning | Required Behavior |
|---|---|---|
| Complete request publisher | Client has finished sending commands | Responder finishes processing what was received and may continue emitting responses |
| Complete response publisher | Server has finished emitting events | Client receives completion on the response side |
| Error | One side encountered a terminal error | Pipeline receives error; stop related work and release resources |
| Cancel | Subscriber no longer wishes to continue the channel | Cancel the interaction, stop data sources, and clean up |

When the client subscriber cancels the response Flux, the channel may be cancelled and the request publisher should not keep generating commands for an ended interaction. Use hooks like `doFinally` to observe complete, error, and cancel; cleanup should be safe when called on any branch.

Do not use `take(n)` solely to truncate responses if business logic requires sending all commands. `take(n)` can cancel the channel after receiving n responses, halting the request direction before the input publisher is fully consumed.

## Safe Error Handling and Retries

Errors can originate from many places:

- The source publisher fails to read data.
- The encoder fails to serialize an element.
- The connection closes while the channel is active.
- The server handler emits an error while processing a command.
- The client subscriber throws an error while handling a response.

Place error handling at the right boundary. Example:

```java
Flux<DeviceEvent> events = requester
    .route("devices.channel")
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceEvent.class)
    .onErrorMap(error ->
        new DeviceChannelException("Unable to complete channel", error)
    )
    .doFinally(signal ->
        metrics.recordChannelTermination(signal.name())
    );
```

Do not blindly retry the entire channel. If the publisher is re-subscribed from the start, commands already processed by the server may be sent twice. For commands with side effects, provide:

- A stable `commandId` or `idempotencyKey`.
- A `sequence` to identify position in the stream.
- Server-side deduplication for already-processed commands.
- A state/cursor to resume from the unfinished portion.
- Clear rules for commands whose outcomes are indeterminate.

Connection retry and business retry are two separate decisions. A channel may drop due to transport issues, but that does not prove the server did not process commands it already received.

## Metadata and Route on Request-Channel

The route and initial metadata are attached to the channel-opening request. For example, authentication or correlation context can be added:

```java
Flux<DeviceEvent> events = requester
    .route("devices.channel")
    .metadata(correlationId, MimeType.valueOf("message/x.example-tracing"))
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceEvent.class);
```

Route metadata and opening metadata do not need to be repeated like a new request for every item emitted by the publisher. If each command carries specific info, place that info in the command payload or use a metadata mechanism compliant with the protocol and API. Do not put sensitive tokens in payloads/logs; metadata does not replace authentication and authorization.

Ensure client and server have matching encoders/decoders for the data and metadata MIME types. If using DTO types, configure `RSocketStrategies` with the appropriate codecs, such as Jackson CBOR or JSON per the system contract.

## Testing Request-Channel

Tests must verify both commands sent and events received. `StepVerifier` can be used on the response publisher:

```java
Flux<DeviceCommand> commands = Flux.just(
    new DeviceCommand("device-7", "START", 1),
    new DeviceCommand("device-7", "STOP", 2)
);

Flux<DeviceEvent> events = requester
    .route("devices.channel")
    .data(commands, DeviceCommand.class)
    .retrieveFlux(DeviceEvent.class);

StepVerifier.create(events)
    .expectNextMatches(event -> event.sequence() == 1)
    .expectNextMatches(event -> event.sequence() == 2)
    .verifyComplete();
```

Scenarios to include:

1. Publisher emits multiple commands and server returns matching events.
2. Empty input publisher; server completes response per contract.
3. Publisher emits one element; still creates a channel because the input type is a multi-value Publisher.
4. Input publisher emits an error mid-stream.
5. Server handler emits an error when processing a command.
6. Client subscriber cancels while the channel is active.
7. Slow consumer to verify backpressure and buffer limits.
8. Publisher is a hot source with events before/after subscription.
9. Reconnect or retry does not produce duplicate commands.
10. Codecs serialize/deserialize element types and metadata accurately.

To verify server-side side effects, use a fake repository, spy, or queryable state. Confirming only that the response Flux completed does not prove every command was committed per business requirements if the server emits events before committing.

## Checklist Before Opening a Channel

Before using RSocketRequester to create a request-channel, check:

1. Is the input publisher genuinely a multi-value source?
2. Does each element match the payload type expected by the responder?
3. Has the element type been declared for the encoder using `data(publisher, Element.class)`?
4. Does the client use `retrieveFlux()` to receive responses?
5. Does the server handler take a `Flux<Request>` parameter and return an appropriate response type?
6. Does the publisher source support backpressure or have a bounded buffer?
7. Are complete, error, and cancel conditions clear in both directions?
8. Can retries send duplicate commands, and is idempotency in place?
9. Are metadata, MIME types, and codecs compatible on both sides?
10. Do integration tests cover both sending and receiving directions?

The core pattern for creating a request-channel is passing a multi-value Publisher into `data(publisher, elementType)` and receiving responses with `retrieveFlux(Response.class)`. By keeping the publisher in the same pipeline, declaring element types explicitly, and designing safe backpressure, cancellation, and retries, RSocketRequester can coordinate bidirectional exchange without manually managing protocol frames.

## References

- [Spring Framework Reference: RSocketRequester and interaction cardinality](https://docs.spring.io/spring-framework/reference/rsocket.html)
- [RSocketRequester.RequestSpec — data(Publisher, elementClass)](https://docs.spring.io/spring-framework/docs/6.2.18/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RequestSpec.html)
- [RSocketRequester.RetrieveSpec — retrieveFlux()](https://docs.spring.io/spring-framework/docs/6.2.16/javadoc-api/org/springframework/messaging/rsocket/RSocketRequester.RetrieveSpec.html)
