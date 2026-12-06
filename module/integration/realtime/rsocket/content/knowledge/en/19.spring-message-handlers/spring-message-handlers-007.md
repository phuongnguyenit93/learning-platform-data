# Handling Request-Stream with Flux and Request-Channel with Input Publisher

In Spring RSocket, the input and output types of an @MessageMapping method express the RSocket interaction model. When the server needs to receive one request and emit multiple responses, the handler method typically returns Flux. When the server needs to receive a stream of requests from the client while simultaneously emitting a stream of responses back to the client, the handler accepts a Publisher as an input parameter and returns a Publisher, typically Flux.

Both interaction models use Reactive Streams, but they solve different needs:

- Request-stream: the client sends one initial request; the server returns a stream containing multiple elements.
- Request-channel: the client sends a stream of request elements; the server can emit a response stream while the request stream is still ongoing.

This lesson uses price-watching and sensor-data collection examples to illustrate how Spring maps both interaction models, how clients invoke them via RSocketRequester, and how to control backpressure, cancellation, and errors.

## 1. Flux and Publisher in Spring RSocket

Flux is a Project Reactor publisher type that can emit zero, one, or many elements and then terminate with complete or error. Publisher is the Reactive Streams interface describing an asynchronous data source capable of emitting multiple elements according to subscriber demand.

In Spring RSocket:

- Use Flux as the return type when the handler needs to emit multiple responses.
- Use Publisher<T> or Flux<T> as the input parameter when the handler receives a stream of requests.
- Use Mono<T> when the handler returns at most one result.
- Spring and RSocket convert payloads into Java types through codecs in RSocketStrategies.

Publisher is the general abstraction; Flux is a concrete implementation providing additional operators such as map, concatMap, filter, and onErrorResume. Accepting Publisher in the parameter keeps the handler decoupled from Reactor directly, while converting via Flux.from(...) allows using Reactor operators when needed.

## 2. Request-stream: One Request Opens a Response Stream

Request-stream fits when the client only needs to send query criteria once, after which the server continuously emits data. For example, the client sends a stock ticker symbol and the server returns new price updates.

~~~mermaid
sequenceDiagram
    participant C as RSocket client
    participant S as Spring RSocket server
    participant P as Price service
    C->>S: REQUEST_STREAM prices.watch
    Note over C,S: One PriceRequest payload
    S->>P: watch(symbol)
    loop On each update
        P-->>S: PriceUpdate
        S-->>C: PAYLOAD
    end
    Note over C,S: Stream ends when source completes or errors
~~~

The handler receives a normal request object and returns Flux:

~~~java
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class PriceController {

    private final PriceService priceService;

    public PriceController(PriceService priceService) {
        this.priceService = priceService;
    }

    @MessageMapping("prices.watch")
    public Flux<PriceUpdate> watch(PriceRequest request) {
        return priceService.watch(request.symbol());
    }
}
~~~

PriceRequest is a single payload, for example containing symbol = ACME. PriceService.watch(...) returns Flux<PriceUpdate> and may emit data from an event source, message broker, or another publisher. Each element is sent back to the client as a response within the same request-stream.

The client uses RSocketRequester to send one request and receive a Flux:

~~~java
Flux<PriceUpdate> updates = requester
    .route("prices.watch")
    .data(new PriceRequest("ACME"))
    .retrieveFlux(PriceUpdate.class);
~~~

The updates publisher is lazy. Data only begins to be consumed when there is a subscriber. In a reactive application, you can compose this publisher into a UI or service pipeline; there is no need to block to retrieve all data.

Request-stream does not accept a request Publisher on the server side. It accepts a single initial request. If the client needs to keep sending data while the server emits responses, use request-channel.

## 3. Request-channel: A Request Stream and a Response Stream

Request-channel is used when both sides need to emit multiple elements within the same interaction. The client sends a request Publisher; the server receives that publisher, processes the elements, and returns a response Publisher.

For example, a device continuously sends sensor samples to the server. The server evaluates each sample and emits processing results or alerts back to the client while the device continues sending data.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Spring RSocket handler
    participant P as Telemetry service
    C->>S: REQUEST_CHANNEL
    loop Client sends data
        C->>S: PAYLOAD TelemetrySample
        S->>P: evaluate(sample)
        P-->>S: TelemetryReply
        S-->>C: PAYLOAD TelemetryReply
    end
    Note over C,S: Both directions can continue exchanging independently
    C->>S: Complete request stream
    S-->>C: Complete response stream once processing finishes
~~~

In Spring, a Publisher parameter indicates that the handler accepts an incoming payload stream. A Flux return type represents the outgoing payload stream:

~~~java
import org.reactivestreams.Publisher;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class TelemetryController {

    private final TelemetryService telemetryService;

    public TelemetryController(TelemetryService telemetryService) {
        this.telemetryService = telemetryService;
    }

    @MessageMapping("telemetry.channel")
    public Flux<TelemetryReply> channel(
        Publisher<TelemetrySample> samples
    ) {
        return Flux.from(samples)
            .concatMap(telemetryService::evaluate);
    }
}
~~~

TelemetrySample is a request element, for example containing deviceId, sequence, and temperature. TelemetryService.evaluate(...) returns Mono<TelemetryReply>. concatMap invokes the service for each sample in order and emits the corresponding result into the response stream.

The service can declare a simple reactive contract:

~~~java
import reactor.core.publisher.Mono;

public interface TelemetryService {
    Mono<TelemetryReply> evaluate(TelemetrySample sample);
}
~~~

Because the method returns Flux, responses can be emitted progressively as each input element finishes processing. The client does not have to finish the entire request stream before receiving any results. This enables continuous bidirectional interaction.

## 4. Client Sends a Publisher and Receives a Flux with RSocketRequester

The client creates a publisher of sensor samples and then passes that publisher as input data for the request-channel:

~~~java
import reactor.core.publisher.Flux;

Flux<TelemetrySample> samples = Flux.just(
    new TelemetrySample("device-7", 1, 26.4),
    new TelemetrySample("device-7", 2, 27.1),
    new TelemetrySample("device-7", 3, 31.8)
);

Flux<TelemetryReply> replies = requester
    .route("telemetry.channel")
    .data(samples, TelemetrySample.class)
    .retrieveFlux(TelemetryReply.class);
~~~

Here:

- data(samples, TelemetrySample.class) provides the incoming request stream. The element class helps Spring choose how to encode payloads.
- retrieveFlux(TelemetryReply.class) declares the response element type the client wants to receive.
- Both the request publisher and the response Flux are consumed according to subscription and demand.

To observe results in a test program:

~~~java
replies
    .doOnNext(System.out::println)
    .doOnError(error -> log.error("Telemetry channel failed", error))
    .blockLast();
~~~

blockLast() is only convenient for synchronous examples or tests. In an application's reactive processing flow, subscribe at an appropriate boundary or compose replies into a pipeline. Do not call blockLast() on an event-loop thread.

## 5. Comparing Request-stream and Request-channel

| Criterion | Request-stream | Request-channel |
|---|---|---|
| Input payload | One request | A stream of requests |
| Handler parameter type | DTO or single payload | Publisher<T> or Flux<T> |
| Handler return type | Flux<T> when multiple responses | Publisher<R> or Flux<R> for response stream |
| Data direction | One request, many responses | Many requests and many responses |
| When suitable | Price watching, reading logs, event feeds | Bidirectional telemetry, continuous batch processing, interactive exchange |
| Client API | data(request).retrieveFlux(...) | data(publisher, Element.class).retrieveFlux(...) |

A quick check when reading a handler:

- Input parameter is a single DTO and output is Flux: typically request-stream.
- Input parameter is Publisher<T> and output is Flux<R>: request-channel.
- Input parameter is a single DTO and output is Mono<R>: typically request-response.

Choosing the interaction type should stem from the data contract. Do not use request-channel just because the server returns multiple responses; if the client only sends one initial request, request-stream is simpler and clearer.

## 6. Input Publisher Is a Lazy Stream

A Publisher does not necessarily emit data immediately when created. For example, Flux.fromIterable(...), Flux.interval(...), or a publisher from a message broker only executes when subscribed to. Spring/RSocket subscribes to the input publisher when the channel interaction starts.

In the handler, transform the Publisher into the returned pipeline:

~~~java
@MessageMapping("telemetry.channel")
public Flux<TelemetryReply> channel(
    Publisher<TelemetrySample> samples
) {
    return Flux.from(samples)
        .filter(this::isValid)
        .concatMap(telemetryService::evaluate);
}
~~~

Do not call subscribe() manually inside the handler:

~~~java
// Avoid: creates a subscription detached from the RSocket lifecycle.
Flux.from(samples).subscribe(telemetryService::process);
return Flux.empty();
~~~

If you subscribe manually and return Flux.empty(), Spring can no longer manage the relationship between the request stream, response stream, cancellation, and inner pipeline errors. Work may continue running after the client has disconnected, and errors may not be propagated back to the right peer. Return the composed publisher so the framework manages the subscription.

## 7. Backpressure When Receiving and Emitting Many Elements

Reactive Streams uses demand so a subscriber requests the number of elements it can accept. With request-channel, this mechanism applies to both the request stream and the response stream:

- The client regulates how many samples are sent to the server via demand on the input publisher.
- The server regulates how many responses are emitted back to the client according to demand on the response direction.
- Operators like concatMap and flatMap can create queues or concurrency; choose settings appropriate for processing capacity.

concatMap processes sequentially and preserves result order, which fits when each sample must be processed in turn or business state depends on the previous element. If items are independent and higher throughput is needed, flatMap with bounded concurrency can be used:

~~~java
@MessageMapping("telemetry.channel")
public Flux<TelemetryReply> channel(
    Publisher<TelemetrySample> samples
) {
    return Flux.from(samples)
        .flatMap(telemetryService::evaluate, 8);
}
~~~

The value 8 is an illustrative concurrency limit, not an optimal default. flatMap can emit results out of input order because tasks finish at different times. If order matters, use concatMap or design sequence numbers so the client can sort/verify items.

Backpressure does not automatically bound every buffer in an application. A service can still create unbounded queues or accumulate data outside Reactive Streams. Inspect data sources, schedulers, buffers, and concurrency limits across the entire pipeline.

## 8. Cancellation and Channel Lifecycle

A channel can end when the client completes the request stream and the server completes the response stream. Either side can also cancel the interaction before both streams finish.

For example, the user leaves the telemetry screen and the client cancels the subscription. RSocket can send a CANCEL signal asking the server to stop the corresponding stream. The server-side pipeline should propagate cancellation to the underlying data source or task.

With Flux.from(samples).concatMap(...), subscriber cancellation propagates through the Reactor pipeline. If telemetryService calls an external system that does not support cancellation, the application needs a timeout or a separate stop mechanism to avoid continuing to consume resources.

Do not confuse cancellation with normal completion:

- Complete: the publisher finishes naturally after emitting all data.
- Cancel: the subscriber no longer wants data and requests stopping the subscription.
- Error: the publisher terminates due to an error; the error propagates over the corresponding stream.

## 9. Error Handling in Request-stream and Request-channel

Errors from business services can terminate the corresponding stream. With request-stream, an error usually terminates the response stream. With request-channel, an error in the input-processing pipeline or response emission can also terminate the channel.

Known errors can be handled with onErrorResume, but only convert errors into data when the application contract explicitly defines that behavior:

~~~java
import org.reactivestreams.Publisher;
import org.springframework.messaging.handler.annotation.MessageMapping;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

@MessageMapping("telemetry.channel")
public Flux<TelemetryReply> channel(
    Publisher<TelemetrySample> samples
) {
    return Flux.from(samples)
        .concatMap(sample ->
            telemetryService.evaluate(sample)
                .onErrorResume(error ->
                    Mono.just(TelemetryReply.failed(
                        sample.deviceId(),
                        sample.sequence(),
                        "PROCESSING_FAILED"
                    ))
                )
        );
}
~~~

In the example, TelemetryReply.failed(...) is an application-defined factory method. It turns a processing error on a single sample into a business response carrying the corresponding sequence. If an error renders the session or transport unable to continue, do not mask the error with a synthetic response. Let the error propagate to RSocket so the client can decide how to recover.

The client can apply a timeout to the response stream:

~~~java
import java.time.Duration;

Flux<TelemetryReply> replies = requester
    .route("telemetry.channel")
    .data(samples, TelemetrySample.class)
    .retrieveFlux(TelemetryReply.class)
    .timeout(Duration.ofSeconds(10));
~~~

Timeout is a client-side policy. With timeout(Duration) on Flux, the wait timer resets between signals; it is typically used to detect an idle stream rather than acting as a total deadline for the entire channel. Upon expiration, the subscription terminates and the interaction may be cancelled. Do not infer that the server has not processed samples already sent; if processing has side effects, use sequence numbers or idempotency to avoid duplicate application when the client reconnects.

## 10. DTOs and Message Conversion

Input and output payloads need a clear contract. For example:

~~~java
public record TelemetrySample(
    String deviceId,
    long sequence,
    double temperature
) {
}

public record TelemetryReply(
    String deviceId,
    long sequence,
    String status,
    String message
) {
    public static TelemetryReply failed(
        String deviceId,
        long sequence,
        String code
    ) {
        return new TelemetryReply(
            deviceId,
            sequence,
            code,
            "Unable to process data sample"
        );
    }
}
~~~

Spring uses message codecs in RSocketStrategies to convert payloads into DTOs and encode responses. Client and server must agree on MIME types, codecs, and schemas. If one side sends JSON while the other expects a different format, decoding errors can occur before handler logic runs.

For long streams, each element should carry a sequence number or timestamp so the client can detect duplicates, out-of-order elements, or missed items. If resumption after reconnect is needed, business cursors must be designed separately; request-channel does not provide built-in history storage or replay.

## 11. Testing Handlers with StepVerifier

Stream logic can be tested without opening a transport by invoking the publisher returned by the handler:

~~~java
import org.reactivestreams.Publisher;
import org.junit.jupiter.api.Test;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;
import reactor.test.StepVerifier;

class TelemetryControllerTest {

    @Test
    void shouldProcessEachIncomingSample() {
        TelemetryService service = sample -> Mono.just(
            new TelemetryReply(
                sample.deviceId(),
                sample.sequence(),
                "ACCEPTED",
                "Sample processed"
            )
        );
        TelemetryController controller = new TelemetryController(service);

        Publisher<TelemetrySample> input = Flux.just(
            new TelemetrySample("device-7", 1, 26.4),
            new TelemetrySample("device-7", 2, 31.8)
        );

        StepVerifier.create(controller.channel(input))
            .expectNextMatches(reply ->
                reply.sequence() == 1
            )
            .expectNextMatches(reply ->
                reply.sequence() == 2
            )
            .verifyComplete();
    }
}
~~~

The test uses a simple TelemetryService implementation to return a Mono<TelemetryReply> for each sample. In integration tests, start an RSocket server and use RSocketRequester to verify that routes, codecs, request-channel, and response streams work over a real transport.

Scenarios to test:

1. Input publisher emits multiple elements and completes; server emits corresponding responses and completes.
2. Input publisher emits an error; verify the error propagates to the interaction or is converted per contract.
3. Client cancels the response subscription; verify server-side work is cancelled when the underlying source supports it.
4. Client sends many elements under bounded demand; verify the system does not accumulate unbounded queues.
5. One element processes slowly; verify concatMap preserves order or flatMap concurrency behaves as designed.
6. Mismatched MIME type or schema; verify decode errors are observed and logged at the appropriate layer.

## 12. Common Mistakes When Declaring Handlers

| Symptom | Common cause | How to fix |
|---|---|---|
| Handler receives only one DTO while expecting multiple requests | Declared request-stream instead of request-channel | Accept Publisher<T> as a parameter |
| Client sends Publisher but handler fails to map payload | Missing element type or incompatible codec | Declare specific generic types and configure RSocketStrategies |
| Handler emits no responses while client keeps sending | Output publisher is only built after waiting for all input or uses blocking calls | Compose a reactive pipeline and emit results progressively |
| Response data arrives out of order | Using flatMap with uneven task completion times | Use concatMap or sequence numbers to order |
| Work continues after client disconnects | Self-subscribing inside handler or non-cancellable source | Return the composed publisher and manage source resources |
| Memory grows under heavy load | Unbounded buffers or concurrency | Limit demand, buffers, concurrency, and payload sizes |

## 13. Choosing the Right Interaction Type

Choose request-stream when the client has a stable query condition and only needs the server to emit data continuously. Example: client sends a product ticker and receives price changes.

Choose request-channel when the client needs to keep sending data while the server returns results. Examples: a device continuously sends sensor samples and receives alerts per sample; an interactive analysis session sends partial inputs and receives partial results.

If the input is a large stream but the server only needs to return a single final response, consider request-channel with a single response or another interaction model fitting the contract. What matters is clearly defining how long both sides emit data, whether responses can appear before input completes, and how cancellation/errors are handled.

## 14. Conclusion

In Spring RSocket, Flux as a return type enables a handler to emit multiple responses. Request-stream typically accepts a single DTO and returns Flux. Request-channel accepts an input Publisher and returns an output Publisher/Flux, allowing both sides to exchange multiple elements in the same interaction.

Compose the input Publisher into a reactive pipeline, avoid calling subscribe() inside the handler, choose concatMap or flatMap based on ordering and concurrency requirements, and test backpressure, cancellation, and errors. When DTO contracts, codecs, and stream lifecycles are clearly defined, request-stream and request-channel form a solid foundation for bidirectional real-time applications.
