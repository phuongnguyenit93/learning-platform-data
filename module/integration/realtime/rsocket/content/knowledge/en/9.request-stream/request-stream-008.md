# Practice: Monitoring Prices or Status Changes Over Time

A screen tracking stock prices, exchange rates, or order processing status needs to receive multiple updates after a single subscription. If the client repeatedly polls a single-response query API on a schedule, the system generates many requests and can still miss changes between polls. RSocket `request-stream` fits better when the server needs to emit a continuous stream of responses over a single interaction.

In this hands-on guide, we build an RSocket server with Spring Boot to emit simulated prices for a symbol. The client subscribes to the route `market.prices.{symbol}`, receives multiple `PriceUpdate` items as a `Flux`, and proactively stops after a certain number of items. Through the example, you will see the lifecycle of a stream, how to regulate data flow, and how to cancel a subscription when updates are no longer needed.

## 1. Objectives and Stream Contract

After completing this guide, you will be able to:

- Choose `request-stream` for a single request that opens multiple responses over time.
- Declare handlers returning `Flux` with `@MessageMapping`.
- Subscribe to a stream from a client using `RSocketRequester.retrieveFlux`.
- Understand demand, `REQUEST_N`, and backpressure at the application level.
- Cancel a stream when a screen closes or a user stops watching.
- Test reactive streams with `StepVerifier`.

Contract of the example:

| Component | Value |
|---|---|
| Sample route | `market.prices.ACME` |
| Server-side route template | `market.prices.{symbol}` |
| Request | Name of the symbol to track, passed in the route |
| Response | `PriceUpdate` containing symbol, price, observedAt, sequence |
| Interaction model | Request-stream |
| Transport | TCP |
| Number of responses | Multiple responses on the same stream until completed or canceled |

The prices in this guide are simulated data for learning stream delivery, not real market prices. When integrating a real price source, the service pulls data from an appropriate feed or event system.

## 2. How Does Request-Stream Work?

The client sends a single request to open the stream. The server emits multiple response payloads on the same `Stream ID`; the stream can stay open for a long time until the server completes, an error occurs, or the client cancels. One subscription does not create a new request for each item.

```mermaid
sequenceDiagram
    participant C as Price Client
    participant S as RSocket Server
    participant P as PriceStreamService
    C->>S: REQUEST_STREAM market.prices.ACME
    Note over C,S: Client opens stream and requests initial item count
    S->>P: watch("ACME")
    loop Whenever a new price arrives
        P-->>S: PriceUpdate
        S-->>C: PAYLOAD (same Stream ID)
    end
    C->>S: CANCEL (when client no longer needs to watch)
    Note over S,P: Cancel subscription and stop emitting if source supports it
```

On the Java side, `Flux<PriceUpdate>` represents a stream of zero, one, or more items. In Spring RSocket, a handler returning `Flux` maps to a request-stream interaction. The client side also receives a `Flux` when calling `retrieveFlux(PriceUpdate.class)`.

Comparison with request-response: request-response returns at most one response and ends; request-stream returns multiple responses over one stream. If you only need to query the current price once, request-response suffices. If you want to watch subsequent changes without repeatedly sending new requests, request-stream is the right choice.

## 3. Preparing the Spring Boot Project

Create a Spring Boot application with the RSocket starter. With Gradle and Spring Boot dependency management configured:

```groovy
dependencies {
    implementation 'org.springframework.boot:spring-boot-starter-rsocket'
    testImplementation 'org.springframework.boot:spring-boot-starter-test'
    testImplementation 'io.projectreactor:reactor-test'
}
```

Configure the server in `src/main/resources/application.properties`:

```properties
spring.rsocket.server.transport=tcp
spring.rsocket.server.port=7000
```

The server listens for RSocket over TCP on port `7000`. Client and server must agree on a payload codec; the examples below use Java DTOs and the JSON message codec configured in Spring.

## 4. Defining the PriceUpdate Data Model

Create `PriceUpdate.java` to describe a price update:

```java
import java.math.BigDecimal;
import java.time.Instant;

public record PriceUpdate(
    String symbol,
    BigDecimal price,
    Instant observedAt,
    long sequence
) {
}
```

`symbol` identifies the instrument being watched. `price` uses `BigDecimal` to avoid binary floating-point rounding errors common with `double`. `observedAt` records when the update was created, and `sequence` helps the client track item ordering in the example.

In a real application, you can add data source, currency, market, event ID, or schema version. Include only fields the client genuinely needs in the payload to reduce traffic and keep the contract clear.

## 5. Creating the Reactive Data Source

To demonstrate a continuous feed, the service emits a simulated price every second. The price starts from a base value and increases slightly with the item sequence number:

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.Locale;
import java.util.Map;
import org.springframework.stereotype.Service;
import reactor.core.publisher.Flux;

@Service
public class PriceStreamService {

    private static final Map<String, BigDecimal> BASE_PRICES = Map.of(
        "ACME", new BigDecimal("101.20"),
        "GLOB", new BigDecimal("54.80")
    );

    public Flux<PriceUpdate> watch(String requestedSymbol) {
        if (requestedSymbol == null || requestedSymbol.isBlank()) {
            return Flux.error(
                new IllegalArgumentException("symbol must not be blank")
            );
        }

        String symbol = requestedSymbol.toUpperCase(Locale.ROOT);
        BigDecimal basePrice = BASE_PRICES.get(symbol);

        if (basePrice == null) {
            return Flux.error(
                new IllegalArgumentException("Unsupported symbol: " + symbol)
            );
        }

        return Flux.interval(Duration.ofSeconds(1))
            .onBackpressureLatest()
            .map(sequence -> {
                BigDecimal change = BigDecimal.valueOf(sequence)
                    .multiply(new BigDecimal("0.05"));
                return new PriceUpdate(
                    symbol,
                    basePrice.add(change),
                    Instant.now(),
                    sequence
                );
            });
    }
}
```

`Flux.interval` creates a lazy publisher: the source starts emitting only when subscribed. `onBackpressureLatest()` sets the policy to keep the latest item when the consumer is slow; older ticks may be skipped rather than piling up in an unbounded queue. This is a simulated fixed-interval source, not how a real trading feed is read. If the symbol does not exist, the service returns an error publisher; the server terminates the corresponding stream with an RSocket error.

When connecting to a real price source, the service typically converts callbacks, a message broker, or an event API into a `Flux`. Define a policy for when the source emits faster than consumption speed: retain a bounded queue, keep only the latest price, drop older samples, or signal an error. Never allow buffers to grow unboundedly when clients are slow.

## 6. Mapping the Route with @MessageMapping

Create a controller to extract the symbol from the route and return the stream:

```java
import org.springframework.messaging.handler.annotation.DestinationVariable;
import org.springframework.messaging.handler.annotation.MessageMapping;
import org.springframework.stereotype.Controller;
import reactor.core.publisher.Flux;

@Controller
public class PriceStreamController {

    private final PriceStreamService priceStreamService;

    public PriceStreamController(PriceStreamService priceStreamService) {
        this.priceStreamService = priceStreamService;
    }

    @MessageMapping("market.prices.{symbol}")
    public Flux<PriceUpdate> watchPrice(
        @DestinationVariable("symbol") String symbol
    ) {
        return priceStreamService.watch(symbol);
    }
}
```

When a client sends route `market.prices.ACME`, Spring extracts `ACME` into the `symbol` parameter, calls the handler, and turns each item of the `Flux` into an RSocket payload. Every item belongs to the same stream interaction until the stream completes or is canceled.

The route is part of the contract. The client must send the exact `market.prices.{symbol}` structure; if the route name does not match, the handler will not be found even though the transport and RSocket session connected successfully.

## 7. Subscribing to the Stream from the Client with RSocketRequester

The client connects to the server and subscribes to the route. `retrieveFlux` decodes each payload into `PriceUpdate`:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.publisher.Flux;

public class PriceStreamClient {

    private final RSocketRequester requester;

    public PriceStreamClient(String host, int port) {
        this.requester = RSocketRequester.builder()
            .connectTcp(host, port)
            .block();
    }

    public Flux<PriceUpdate> watch(String symbol) {
        return requester.route("market.prices." + symbol)
            .retrieveFlux(PriceUpdate.class);
    }
}
```

The constructor uses `.block()` to simplify a standalone example. In a reactive application, keep the connection as a `Mono<RSocketRequester>` or initialize the requester in an appropriate lifecycle hook; avoid calling `block()` on an event-loop thread. A requester can be reused across multiple streams on the same connection.

Example receiving five updates and then stopping:

```java
RSocketRequester.builder()
    .connectTcp("localhost", 7000)
    .flatMapMany(requester ->
        requester.route("market.prices.ACME")
            .retrieveFlux(PriceUpdate.class)
            .take(5)
    )
    .doOnNext(update -> System.out.println(
        update.symbol() + " " + update.price() + " @ " + update.observedAt()
    ))
    .blockLast();
```

`take(5)` terminates the client side after five items and cancels the upstream subscription. On an active RSocket stream, cancellation translates into a `CANCEL` frame so the server can stop emitting data for that stream. If the client wants to resume watching later, it can create a new subscription.

## 8. Demand and Backpressure in Request-Stream

Request-stream has protocol-level flow control. When the client opens a stream, the `REQUEST_STREAM` frame carries the initial item count the client is ready to receive. When more data is needed, the client sends a `REQUEST_N` frame to increase demand. The server should not emit more items than the client has requested.

In Spring/Reactor applications, developers usually do not craft `REQUEST_N` frames manually. Demand from subscribers propagates through Reactive Streams; the RSocket library and Spring integration layer map that demand to protocol flow control.

Example limiting request batch size:

```java
Flux<PriceUpdate> updates = requester.route("market.prices.ACME")
    .retrieveFlux(PriceUpdate.class)
    .limitRate(16);
```

`limitRate(16)` adjusts how the subscriber requests items upstream in batches, helping control how much data is requested at once. An appropriate value depends on payload size, processing speed, and acceptable application latency; there is no single optimal number for every stream.

Backpressure works only when server-side publishers and data sources honor demand. An adapter connected to a callback API or non-pausable feed may still need bounded buffers or drop policies. For instance, a price feed may keep only the latest price per symbol instead of queuing every past change, whereas a financial transaction stream needs to preserve every event. Choose the policy according to business requirements.

## 9. Testing the Stream with StepVerifier

You can unit-test the service independently without opening a network connection. Use virtual time to test time-based publishers without waiting real seconds:

```java
import java.time.Duration;
import org.junit.jupiter.api.Test;
import reactor.test.StepVerifier;

import static org.junit.jupiter.api.Assertions.assertEquals;

class PriceStreamServiceTest {

    private final PriceStreamService service = new PriceStreamService();

    @Test
    void shouldEmitThreePriceUpdates() {
        StepVerifier.withVirtualTime(() ->
                service.watch("ACME").take(3)
            )
            .thenAwait(Duration.ofSeconds(3))
            .assertNext(update -> {
                assertEquals("ACME", update.symbol());
                assertEquals(0, update.sequence());
            })
            .expectNextCount(2)
            .verifyComplete();
    }

    @Test
    void shouldRejectUnknownSymbol() {
        StepVerifier.create(service.watch("UNKNOWN"))
            .expectError(IllegalArgumentException.class)
            .verify();
    }
}
```

`take(3)` ends the stream after three items so the test has a deterministic stop point. Virtual time lets you test time-scheduler publishers without waiting three real seconds. The second test verifies that an unsupported symbol terminates the stream with an error.

Beyond service unit tests, write integration tests running server and client over TCP to verify routing, codecs, setup, and payload delivery. A useful test receives a few items, cancels the subscription, and asserts that the server stopped work tied to that stream. Do not only verify that the client received the first item.

## 10. Handling Completion, Errors, and Stream Cancellation

A stream has three common termination outcomes:

| Scenario | Client Observation | Expected Behavior |
|---|---|---|
| Server completes | `onComplete` | Stream ends normally |
| Server emits error | `onError` | Stream ends with error; handle by error type |
| Client no longer needs data | Cancels subscription | Client sends `CANCEL`; server stops processing if source supports it |

For a continuous price feed, the server may not complete on its own. The client must cancel when the user leaves the screen, switches symbols, or closes the application. In reactive UIs, bind the subscription lifecycle to the screen or component lifecycle to prevent unintended background streams.

For example, switching from `ACME` to `GLOB` requires canceling the old subscription before subscribing to the new stream. Keeping both active unintentionally causes the client to keep receiving data for both symbols, increasing network and processing load.

Do not automatically retry every error indefinitely. If the stream fails due to an invalid symbol or denied permission, retrying the same route will keep failing. If an error is caused by a temporary connection drop, you can recreate the session and re-subscribe with backoff, while determining whether data was missed during the disconnection. For feeds requiring zero missed events, a cursor/sequence and source replay mechanism are needed.

## 11. Extending from Simulated Prices to Order Status

The same request-stream model can track order status. Instead of emitting `PriceUpdate`, the server emits `OrderStatusUpdate` whenever the status changes. The route can be `orders.watch.{orderId}`, and the client subscribes once to receive events such as `PAID`, `PACKING`, `SHIPPED`, and `DELIVERED`.

The difference lies in the data policy. For market prices, keeping only the latest price may suffice when displaying a ticker board. For order status, preserving event ordering and avoiding skipping important state transitions are usually required. Therefore, choose data sources, buffers, replay, and sequence identifiers based on business rules.

If the client needs the initial state plus subsequent changes, the server can emit a snapshot first and then continue emitting update events on the same stream. Clearly define the meaning of each item and how the client recovers if the stream is interrupted mid-way.

## 12. Practical Implementation Notes

- **Data source:** use a broker, database change stream, or dedicated feed instead of a simulated timer.
- **Backpressure:** set buffer limits and choose whether to keep, coalesce, or drop data based on business rules.
- **Resources:** cancel subscriptions when clients leave the screen or stop tracking a symbol.
- **Security:** authenticate clients, authorize access per symbol/order, and protect transport with TLS.
- **Observability:** log route, symbol, item count, stream duration, cancellation count, and error types; avoid logging sensitive payloads.
- **Recovery:** use sequences or cursors if clients must resume from their last received position after disconnect.
- **Scalability:** limit concurrent streams per client and track subscriber counts per data source.

A long-lived stream holds resources on both client and server. Enforce connection limits, idle timeout policies, keepalive, and cleanup when subscribers vanish. When many clients track the same symbol, consider sharing one upstream feed rather than opening a separate data-source connection per client.

## 13. Conclusion

`request-stream` lets a client send a single request and receive multiple responses over the same RSocket stream. In the example, `@MessageMapping("market.prices.{symbol}")` returns `Flux<PriceUpdate>`, and the client uses `RSocketRequester.retrieveFlux` to subscribe. `take`, `limitRate`, and demand mechanics control both stream lifecycle and consumed volume.

When building real-time streams, clearly define the data source, backpressure policy, how streams complete or cancel, and how to recover after disconnections. These decisions enable applications to track continuous data while keeping resources and data correctness under control.
