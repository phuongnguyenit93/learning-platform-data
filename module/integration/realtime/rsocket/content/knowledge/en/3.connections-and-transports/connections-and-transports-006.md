# Multiplexing Interaction Streams and Stream Identification

## Lesson Objectives

After this lesson, you can:

- Distinguish an RSocket connection from the interaction streams running inside that connection.
- Explain multiplexing and how frames are associated with each stream ID.
- Describe stream ID allocation rules in the client/server model.
- Distinguish connection-level frames from stream-level frames.
- Understand how streams operate concurrently, complete, or get cancelled independently.
- Read logs and design tests to verify multiple interactions sharing a single connection.

## Connection and Stream Are Different Concepts

An RSocket connection is established over a transport such as TCP or WebSocket. That connection creates a communication session between two peers. Within this session, both sides can initiate multiple independent interactions.

Each interaction is called a **stream**. A stream can represent request-response, fire-and-forget, request-stream, or request-channel. Multiple streams can coexist on a single physical connection. Combining those streams onto the same connection is called **multiplexing**.

For example, a portfolio tracking application can concurrently:

- Send a request to fetch account details and wait for a single response.
- Subscribe to a price stream for a stock symbol.
- Send portfolio updates in a bidirectional session.

These three interactions can share a single RSocket connection. Each interaction has its own stream ID so both peers know which operation a received frame belongs to.

```mermaid
flowchart TB
    C[Java client] <-->|One TCP or WebSocket connection| R[RSocket connection]
    R <--> S[RSocket server]
    subgraph M["Streams on the same connection"]
        A["Stream 1: request-response"]
        B["Stream 3: request-stream"]
        D["Stream 5: request-channel"]
    end
    R --- A
    R --- B
    R --- D
```

The diagram only illustrates logical streams. On the network, their data is still packaged into frames and transmitted over the same transport connection.

## How Does Multiplexing Work?

RSocket packages interaction data into frames. Each frame has a header containing the stream ID, frame type, and relevant flags. Depending on the frame type, the remainder may contain control information, metadata, or data payload.

Conceptually, the header indicates:

| Component | Meaning |
|---|---|
| Stream ID | Identifies the stream to which the frame belongs |
| Frame type | Indicates whether this is setup, payload, demand request, cancel, or error |
| Flags | Carries control flags specific to the frame type |

The stream ID lets the receiver route the frame to the right interaction state machine. When multiple interactions are active, their frames can interleave on the connection.

For example, the client initiates three interactions. The server can send a response for stream 3 first, then send the response for stream 1, and then continue emitting data for stream 3. The client relies on the stream ID to match each frame to the corresponding interaction.

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: REQUEST_RESPONSE (stream 1)
    C->>S: REQUEST_STREAM (stream 3)
    C->>S: REQUEST_CHANNEL (stream 5)
    S-->>C: PAYLOAD (stream 3)
    S-->>C: PAYLOAD (COMPLETE flag, stream 1)
    C->>S: PAYLOAD (stream 5)
    S-->>C: PAYLOAD (stream 3)
    S-->>C: PAYLOAD (stream 5)
```

This example illustrates how frame order can interleave; there is no requirement for stream 1 to finish before stream 3 starts. One stream can keep running while another stream has completed or been cancelled.

Multiplexing also does not mean each stream owns a dedicated socket. Frames from multiple streams share a single connection and that connection's bandwidth.

## Stream Identification Rules

### Stream ID Lives in the Frame Header

RSocket uses a stream ID to identify an interaction within the scope of a connection. Per the frame format, the stream ID is a 31-bit field in the header. The value **0** is reserved for connection-level frames; regular interactions use non-zero stream IDs.

The stream ID is assigned by the peer initiating the interaction. In the standard client/server model:

- The client initiates streams with odd IDs: 1, 3, 5, 7, ...
- The server initiates streams with even IDs: 2, 4, 6, 8, ...

Each peer increments its ID by 2 when creating the next stream. The odd/even rule lets both sides initiate interactions independently without colliding on IDs over the same connection.

| Initiator | Example IDs | Rule |
|---|---|---|
| Client | 1, 3, 5, 7, ... | Starts with odd numbers and increments by 2 |
| Server | 2, 4, 6, 8, ... | Starts with even numbers and increments by 2 |
| Connection level | 0 | Does not represent a business stream |

Within an interaction, both sides use the same stream ID to exchange frames belonging to that interaction. For instance, if the client opens a request-stream with ID 3, the server's response frames also carry ID 3. If the server proactively opens a new interaction toward the client, the server allocates a separate even ID for that new stream.

### Stream ID Is Connection-Scoped

A stream ID is not a global identifier. ID 3 on connection A and ID 3 on connection B are two different streams. When logging or tracing, pair the stream ID with a connection or session identifier to avoid confusion.

A stream ID is also not:

- A route name used to select a handler.
- A user, order, or business transaction ID.
- An application-generated request ID used for deduplication.
- A connection ID used to identify a transport session.

These values serve different purposes and can coexist within a single interaction.

### Do Not Manually Assign or Reuse Stream IDs

The stream ID is a protocol detail managed by the implementation. Applications generally do not need to generate or pass stream IDs in payloads. Never manually set IDs based on routes or business IDs.

Within the same connection, a used stream ID is not reused for a new interaction. IDs increase monotonically per the initiating peer's rule. When a new connection is created, the stream ID space of the new connection starts over according to protocol rules.

## Connection-Level Frames vs. Stream-Level Frames

Not every frame belongs to a specific interaction. RSocket has connection-level control frames, typically using stream ID 0, and frames belonging to a specific stream.

| Scope | Example Frame | Role |
|---|---|---|
| Connection | SETUP | Initializes the RSocket session and negotiates required parameters |
| Connection | KEEPALIVE | Maintains or checks connection liveness |
| Connection | LEASE | Regulates interaction initiation rights when the lease mechanism is used |
| Connection | ERROR with stream ID 0 | Reports a connection-level error |
| Stream | REQUEST_RESPONSE | Initiates an interaction expecting one response |
| Stream | REQUEST_FNF | Initiates a fire-and-forget interaction |
| Stream | REQUEST_STREAM | Initiates a single-request, multiple-response interaction |
| Stream | REQUEST_CHANNEL | Initiates a bidirectional two-stream interaction |
| Stream | PAYLOAD | Transfers data and/or metadata of an interaction |
| Stream | REQUEST_N | Requests additional elements in a demand-regulated stream |
| Stream | CANCEL | Cancels a specific interaction |
| Stream | ERROR or PAYLOAD with COMPLETE flag | Ends a stream with an error or signals completion |

The table highlights commonly encountered frames; certain frame types have specific flag and state rules in the protocol.

An important point: **stream ID 0 is not the first stream**. It denotes connection scope. Regular interaction frames must carry their corresponding stream ID.

## Lifecycle of a Stream

A stream typically begins when a peer sends an interaction-initiating frame. The other peer handles the request and can send payloads, completion signals, or errors according to the interaction model.

Conceptually, the lifecycle consists of:

1. **Initiation:** one peer allocates a stream ID and sends the opening frame of the interaction.
2. **Active:** both sides exchange payloads and control frames belonging to the stream.
3. **Termination:** the stream completes, encounters an error, or is cancelled.
4. **State cleanup:** the implementation cleans up resources and state associated with the stream.

Streams have independent lifecycles. When stream 3 completes, stream 5 on the same connection can continue. When the client cancels stream 5, stream 3 is not automatically cancelled along with it.

Conversely, if the physical connection closes or the RSocket session encounters a connection-level error, all streams depending on that connection are affected. This is an important boundary between a single interaction's failure and a whole-session failure.

### Cancelling a Stream Does Not Close the Connection

For example, a client is receiving price data via a request-stream. When the user leaves the screen, the client can cancel the corresponding subscription. The cancellation propagates down to the RSocket layer to terminate that stream. Other request-response calls running on the same connection can still continue.

Only closing the requester or connection impacts all remaining interactions attached to that connection. Therefore, managing subscriptions and managing connection lifecycle are two separate responsibilities.

## Flow Control Happens Per Stream

Multiplexing lets multiple streams share a connection; backpressure regulates the amount of data emitted within a stream. With request-stream and request-channel, the receiver can send REQUEST_N to ask for an additional number of elements. When multiple streams exist, demand is tracked per stream.

For example:

- Stream 3 is watching prices and only requests 10 more elements.
- Stream 5 is exchanging collaborative data and has its own demand.
- Requesting more elements on stream 5 does not mean the client requested more elements on stream 3.

This lets each interaction express an appropriate consumption pace. However, streams still share the socket, buffers, bandwidth, and processing resources. A slow consumer does not necessarily remove demand from another stream, but shared load or transport congestion can still impact the entire connection.

Do not confuse REQUEST_N with byte count. Demand represents the number of elements the receiver wants next in the stream, not data size in bytes.

## Example with Spring RSocketRequester

In Spring, a connected `RSocketRequester` represents the communication session that the application uses to make requests. Multiple interactions can be created from the same requester; the RSocket implementation manages stream IDs and multiplexes frames over the corresponding connection.

For example, a client both fetches account information and watches prices:

```java
import org.springframework.messaging.rsocket.RSocketRequester;
import reactor.core.Disposable;
import reactor.core.publisher.Flux;
import reactor.core.publisher.Mono;

record Account(String id, String owner) {}
record PriceTick(String symbol, double price) {}

class PortfolioClient {

    private final RSocketRequester requester;

    PortfolioClient(RSocketRequester requester) {
        this.requester = requester;
    }

    Disposable watch(String accountId, String symbol) {
        Mono<Account> account = requester
            .route("accounts.find")
            .data(accountId)
            .retrieveMono(Account.class);

        Flux<PriceTick> ticks = requester
            .route("prices.watch")
            .data(symbol)
            .retrieveFlux(PriceTick.class);

        account.subscribe(
            value -> System.out.println("Account: " + value),
            error -> System.err.println("Account request failed: " + error)
        );

        Disposable priceSubscription = ticks.subscribe(
            value -> System.out.println("Price: " + value),
            error -> System.err.println("Price stream failed: " + error)
        );

        // When the price-watching screen closes, cancel this subscription.
        // Cancelling the stream does not require closing the entire requester.
        // Caller retains the Disposable in the lifecycle owner and calls dispose()
        // when the stream is no longer needed.
        return priceSubscription;
    }
}
```

Both requests are initiated from the same requester. At the protocol layer, each interaction gets its own stream ID: the request-response has one stream, and the request-stream has another. Response frames can interleave while still being matched to their respective subscribers.

This snippet illustrates creating two interactions. In a real application, store the `Disposable` in a lifecycle-managed owner to cancel the subscription at the right time. Calling `dispose()` cancels the client-side subscription and translates into a stream cancellation signal while the interaction is active.

## Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| Every request needs its own TCP connection | Multiple interactions can share a single RSocket connection |
| Stream ID is a business ID | Stream ID only identifies an interaction within the scope of one connection |
| Stream ID 0 is the first stream | 0 is reserved for connection-level frames |
| Only the client can initiate streams and server only responds | The server can also initiate its own interactions using even IDs |
| Request-channel has two stream IDs because it is bidirectional | Both data directions belong to the same stream ID |
| Cancelling a stream closes the socket | Cancelling a stream ends only that interaction; closing the connection affects the whole session |
| Multiplexing makes streams completely independent in performance | Streams still share transport and connection resources |

## Observing and Troubleshooting Multiplexing

When debugging a system, logging only the stream ID is usually insufficient because the same ID can appear on multiple connections. Useful log entries should include:

- Connection ID or session ID provided by the application/implementation.
- Stream ID if the library exposes it.
- Route or business operation name.
- Interaction type: request-response, fire-and-forget, request-stream, or request-channel.
- Start and end timestamps.
- Outcome: complete, cancel, error, or connection closed.
- Business request ID if log correlation across services is needed.

Do not use the stream ID as a long-term tracking key or embed it into business data. It is a protocol identifier whose scope and lifecycle are tied to the connection.

Useful operational metrics include:

| Metric | What to Observe |
|---|---|
| Open connections | Socket resources and session scale |
| Active streams per connection | Degree of multiplexing and load per session |
| Stream lifetime | Hung or abnormally long-running streams |
| Complete, cancel, and error rates | Interaction lifecycle health |
| Requested and emitted element counts | Consumption demand and data rate |
| Connection-level errors | Incidents impacting multiple streams simultaneously |

If an operation fails, first determine whether the error belongs to the stream or to the connection. A stream error typically affects only one interaction. A connection error can disrupt all interactions running over that session.

## Testing Multiple Streams Over One Connection

A multiplexing test should verify observable behavior, not just that individual handlers run in isolation.

You can follow this sequence:

1. Establish an RSocket connection between client and server.
2. Concurrently initiate a request-response and a request-stream via the same requester.
3. Have the server emit multiple elements in the request-stream while the request-response is still pending.
4. Verify the client receives the right responses and elements belong to the right subscribers.
5. Cancel the request-stream and verify the request-response or other interactions still work.
6. Close the connection and verify remaining streams receive the appropriate termination or error signals.

When testing at the frame level, you can verify non-zero IDs for each interaction, the initiator's odd/even rule, and that response frames use the opened stream's ID. When testing only at the Spring API level, you do not strictly need to rely on internal stream IDs; focus on verifying that concurrent interactions are routed accurately and have independent lifecycles.

## When Designing Applications

When a feature requires multiple realtime interactions, clearly determine:

- Which operations should be split into independent streams.
- Which data should be exchanged bidirectionally in the same request-channel.
- Which streams require demand and emission rate limits.
- When a stream needs to be cancelled and which component owns the subscription.
- Which errors only terminate one stream and which force recreating the connection.
- Which logs and metrics correlate streams with connections and business operations.

Multiplexing allows a single connection to serve multiple concurrent interactions and reduces the need to manage separate connections. To use it effectively, applications must manage stream lifecycles, interpret stream IDs within the proper connection scope, and account for shared transport resource limits.
