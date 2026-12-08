# Distinguishing One-Way, Request–Response, and Server Push

## 1. One TCP Connection Can Serve Multiple Interaction Styles

A chat application or monitoring system often has three needs simultaneously:

- Devices send telemetry to the server without needing a business reply for every single message.
- Clients send commands and need to receive corresponding results.
- The server proactively pushes alerts or updated state down to clients when events occur.

Those are three **application-layer interaction patterns**: one-way, request–response, and server push. They describe who initiates a message and whether the message requires a business-level reply.

A common misconception is that TCP is a one-way protocol. An established TCP connection is a **full-duplex** byte stream: both ends can send and receive data independently. An application can choose to use only one direction, use request–response, or let the server push over that very same connection.

The lesson **"Distinguishing One-Way, Request–Response, and Server Push"** belongs to the **TCP server** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**. The module teaches how to build asynchronous clients/servers with Netty, understanding EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP; while practicing ByteBuf management, reference counting, backpressure, TLS, EmbeddedChannel, and avoiding blocking the event loop.

**Key distinction:** A TCP ACK confirms at the transport layer that bytes were received by the peer's TCP stack per TCP semantics. It does not prove the peer application parsed the message, wrote data to a database, or completed business processing. If the business logic needs confirmation, the protocol must define an application-level acknowledgment.

## 2. Three Application-Layer Interaction Patterns

```mermaid
flowchart TB
    subgraph O["One-way — unidirectional send"]
      O1["Sender"] -->|"Event / telemetry"| O2["Receiver"]
    end
    subgraph R["Request–response — request and result"]
      R1["Client"] -->|"Request + requestId"| R2["Server"]
      R2 -->|"Response + same requestId"| R1
    end
    subgraph P["Server push — server initiates send"]
      P1["Client registers subscription"] --> P2["Server"]
      P2 -->|"Event on change"| P1
    end
```

| Pattern | Who usually initiates? | Business reply expected? | Example |
| --- | --- | --- | --- |
| **One-way** | One side sends | Not required per message | Telemetry, logs, event ingest |
| **Request–response** | Client sends request | Has a matching response | Login, query, order creation |
| **Server push** | Server sends after subscription or on events | No new request needed right before each event | Chat notifications, real-time prices, alerts |

These patterns can coexist on a single Channel. For instance, a client sends SUBSCRIBE, then sends a GET_STATUS request, while the server pushes ALERT at any time.

### 2.1. This Is an Application Protocol Contract

TCP only provides an ordered byte stream on a connection. It does not know that PING is a request, ALERT is a push, or METRIC is telemetry. Those meanings must be defined in the wire protocol: message type, request ID, event ID, version, payload, and error rules.

## 3. Full-Duplex TCP and the Role of Netty Channel

Once the TCP handshake completes, both sides can transmit data concurrently. A Netty Channel represents a connection or I/O endpoint and provides asynchronous APIs to read, write, close the connection, and access the pipeline.

```text
Client process                         Server process
    |                                       |
    |------ TCP connect / accept ---------->|
    |                                       |
    |---- request / telemetry ------------>|
    |<--- response / server event ----------|
    |---- another request ----------------->|
    |<--- push event ------------------------|
    |                                       |
    |<========== full-duplex ==============>|
```

On the server side, ServerChannel listens for new connections. Each accepted connection creates a dedicated child Channel with its own pipeline and lifecycle. Multiple child channels can be distributed across a finite set of EventLoops.

```java
ServerBootstrap bootstrap = new ServerBootstrap()
    .group(bossGroup, workerGroup)
    .channel(NioServerSocketChannel.class)
    .childHandler(new ApplicationChannelInitializer());

Channel serverChannel = bootstrap.bind(port).sync().channel();
```

`sync()` here illustrates the bootstrap snippet in the main thread. Do not call `sync()` or `await()` to wait for I/O inside handlers running on an EventLoop.

### 3.1. One Connection Does Not Mean One Thread

Netty normally uses event loops to serve many channels. Handlers receive callbacks when data arrives, writes finish, channel writability changes, or the channel closes. Do not create a dedicated thread per message and do not block the EventLoop waiting for responses.

## 4. One-Way: Sending Messages Without Waiting for Business Replies

In the one-way pattern, the sender sends a message and moves on. The receiver processes the message according to contract, without sending a response per message.

Example of a device sending telemetry:

```text
DEVICE → SERVER
type = TELEMETRY
deviceId = sensor-17
sequence = 8201
payload = temperature=24150 milli-C
```

The server can parse, validate, enqueue, or persist it. The client does not wait for a TelemetryResponse for every message.

### 4.1. One-Way Does Not Mean Fire-and-Forget Is Guaranteed to Succeed

After calling:

```java
ChannelFuture writeFuture = channel.writeAndFlush(message);
```

the future reports the result of the write operation within the pipeline/transport per Netty's contract. If the future succeeds, that does not prove the server-side business handler processed it or that data was committed to a database.

| Level | What can be concluded |
| --- | --- |
| writeAndFlush future succeeds | Netty completed the write operation per the channel's contract |
| TCP ACK | Peer TCP stack acknowledged byte receipt per TCP |
| Application ACK | Peer application received/acknowledged the message per protocol |
| Durable ACK | System confirmed durable storage per a specific contract |
| Business result | Business action completed and produced a result |

Do not name a metric `messages_processed` based solely on successful write futures.

### 4.2. When Is One-Way Appropriate?

- Telemetry that can be aggregated or sampled.
- Logs/events sent to a dedicated ingest system.
- Notifications that do not require the sender to wait immediately for results.
- Data that can be retried in batches or reconciled later.
- High-frequency traffic where the sender needs to avoid a round trip per message.

It is unsuitable if the sender needs to know the exact processing outcome before continuing, or for high-risk operations lacking confirmation, retry, and idempotency mechanisms.

### 4.3. Batched Application Acknowledgments

One-way can be augmented with batched or sequence-window ACKs:

```text
Sender                         Receiver
  |--- event seq 1 ------------->|
  |--- event seq 2 ------------->|
  |--- event seq 3 ------------->|
  |<-- ACK through seq 3 --------|
```

This ACK is no longer purely one-way per message, yet reduces round trips compared to per-event ACKs. The contract must define whether ACK means received, validated, or durably persisted.

## 5. Request–Response: Matching Requests with Results

In request–response, the client sends a request and the server sends a corresponding response. A request should carry an identifier so the client knows which operation a response belongs to.

```text
Client → Server
type: GET_DEVICE_STATUS
requestId: 1042
deviceId: sensor-17

Server → Client
type: DEVICE_STATUS
requestId: 1042
status: ONLINE
lastSeen: ...
```

`requestId` is a protocol-level correlation ID. It is especially crucial when the client sends multiple requests without waiting for responses one by one.

### 5.1. Sequential Request–Response

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request 1
    S-->>C: Response 1
    C->>S: Request 2
    S-->>C: Response 2
```

The simplest way is to send one request, wait for the response, and then send the next request. The advantage is simple state and ordering management. The drawback is that serialized round-trip latency can limit throughput.

### 5.2. Multiplexing Multiple Concurrent Requests

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: Request id=101
    C->>S: Request id=102
    C->>S: Request id=103
    S-->>C: Response id=102
    S-->>C: Response id=103
    S-->>C: Response id=101
```

Responses may return out of order if the server processes asynchronously. The client uses `requestId` to complete the matching future. If the protocol mandates responses in request order, either the server or client must enforce explicit serialization/reordering.

### 5.3. Correlation ID Is Not an Idempotency Key

- `requestId` matches responses to pending requests.
- `idempotencyKey` helps the server recognize retries of the same business operation.
- `eventId` identifies an emitted event.
- `sequence` determines an event's position in a stream.

One ID can serve multiple roles if clearly defined by the protocol, but they should not be assumed interchangeable by default.

## 6. Pending Request Map on the Client

An asynchronous client typically maintains a map from `requestId` to the pending promise/future. When a response arrives, the handler looks up the matching entry, completes the promise, and removes the entry. On timeout or write failure, the entry must also be removed.

A clean design keeps state on the channel's EventLoop:

```java
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;

public final class PendingRequest {
    final long requestId;
    final Promise<Response> promise;
    ScheduledFuture<?> timeoutTask;

    PendingRequest(long requestId, Promise<Response> promise) {
        this.requestId = requestId;
        this.promise = promise;
    }
}
```

Illustrative handler:

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.Promise;
import io.netty.util.concurrent.ScheduledFuture;
import java.nio.channels.ClosedChannelException;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.concurrent.TimeoutException;

public final class ClientResponseHandler
        extends SimpleChannelInboundHandler<Response> {

    private final Map<Long, PendingRequest> pending = new HashMap<>();

    public Future<Response> sendRequest(
            ChannelHandlerContext ctx,
            Request request,
            long timeoutMillis) {

        if (!ctx.executor().inEventLoop()) {
            throw new IllegalStateException(
                "Call sendRequest on the channel EventLoop");
        }

        Promise<Response> promise = ctx.executor().newPromise();
        PendingRequest entry =
            new PendingRequest(request.requestId(), promise);

        if (pending.putIfAbsent(request.requestId(), entry) != null) {
            promise.setFailure(
                new IllegalArgumentException("Duplicate requestId"));
            return promise;
        }

        entry.timeoutTask = ctx.executor().schedule(() -> {
            PendingRequest removed = pending.remove(request.requestId());
            if (removed != null) {
                removed.promise.tryFailure(
                    new TimeoutException("Request timed out"));
            }
        }, timeoutMillis, TimeUnit.MILLISECONDS);

        ctx.writeAndFlush(request).addListener(write -> {
            if (!write.isSuccess()) {
                PendingRequest removed = pending.remove(request.requestId());
                if (removed != null) {
                    removed.timeoutTask.cancel(false);
                    removed.promise.tryFailure(write.cause());
                }
            }
        });

        return promise;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Response response) {
        PendingRequest entry = pending.remove(response.requestId());
        if (entry == null) {
            // Late, duplicate, or already timed-out/canceled response.
            recordUnexpectedResponse(response);
            return;
        }

        entry.timeoutTask.cancel(false);
        entry.promise.trySuccess(response);
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) throws Exception {
        for (PendingRequest entry : pending.values()) {
            entry.timeoutTask.cancel(false);
            entry.promise.tryFailure(new ClosedChannelException());
        }
        pending.clear();
        super.channelInactive(ctx);
    }
}
```

This is a structural example; `Request`, `Response`, `TimeoutException`, and `recordUnexpectedResponse` must be supplied by the application. `HashMap` is safe here because all operations are confined to the same EventLoop. If invoked from another thread, schedule the operation onto `ctx.executor()` instead of accessing the map directly.

In production implementations, you also need to handle `handlerRemoved`, caller cancellation, request ID wraparound, max pending request limits, timeout policies, and shutdown. Do not allow the map to grow unbounded when the peer stops responding.

## 7. Timeouts, Retries, and Idempotency

A timeout means the client did not receive a response within the specified window. It **does not prove** the server failed to execute the operation.

```text
Client                 Server
  |--- CREATE_ORDER ---->|
  |                      | commit order
  |      response lost   |
  |--- timeout           |
  |--- retry ------------>|
```

If the server treats the retry as a brand-new command, it may create two orders. For operations with side effects, use an idempotency key and store results by key within an appropriate scope.

Rules:

- Set timeouts according to SLA and request type.
- Retry with backoff and jitter; never retry infinitely.
- Only retry safe operations or ones with an idempotency contract.
- Bound the retry budget per request and across the client.
- Distinguish connection errors, transient errors, and non-retryable business errors.
- Handle late responses arriving after timeout as responses with no waiter.
- Server deduplicates idempotency keys within a defined retention window.

### 7.1. Request Cancellation

Callers may cancel a request when they no longer need the result. Canceling the client-side promise does not automatically stop server-side work. If the protocol needs true cancellation, define a CANCEL message with request ID, and have the server cancel only if the operation can still be stopped safely.

## 8. Server Push: Server Sends Data Without a New Request

Server push is a pattern where the server proactively emits events down to a connected client, typically after the client subscribes to a data stream.

```text
Client → Server: SUBSCRIBE topic="device/sensor-17"
Server → Client: SUBSCRIBED subscriptionId="sub-91"

... a moment later ...

Server → Client: EVENT
  subscriptionId="sub-91"
  eventId="evt-820"
  sequence=820
  payload={ "temperatureMilliC": 24150 }
```

The client does not need to send a request immediately before each EVENT. The server can send notifications whenever state changes.

### 8.1. Push Needs a Subscription Contract

A push protocol must define:

- How clients subscribe and unsubscribe?
- Can one channel hold multiple subscriptions?
- Are subscriptions scoped per user, tenant, or resource?
- Which events are allowed to be sent to which clients?
- Are there sequence numbers or event IDs?
- Can events be duplicated or missed?
- Does client reconnect replay old events?
- Do subscriptions expire when the channel closes?

Do not push data solely because a Channel is active. The server must verify authorization and the principal's subscribe permissions.

### 8.2. Push Does Not Mean Broadcasting to Every Client

A server may hold thousands of connections, yet each event belongs only to a subset of subscribers. You must manage membership per topic/tenant/user, remove inactive channels, and limit fan-out.

Simple example using ChannelGroup:

```java
import io.netty.channel.group.ChannelGroup;
import io.netty.channel.group.DefaultChannelGroup;
import io.netty.util.concurrent.GlobalEventExecutor;

ChannelGroup subscribers =
    new DefaultChannelGroup(GlobalEventExecutor.INSTANCE);

// When a client subscribes after authorization:
subscribers.add(ctx.channel());

// When publishing an event to the group:
subscribers.writeAndFlush(event);
```

This is only a group-management snippet. Production requires separate groups per topic, permission verification, cleanup on unsubscribe/channelInactive, fan-out limits, and policies for slow subscribers. Do not use one global group for all event types if doing so could leak data across tenants.

Events used for broadcasting should remain immutable throughout encoding/writing. If the payload contains a byte array or mutable collection, do not modify it after publishing; create a snapshot or an immutable message suited for the serializer.

## 9. One Channel Can Carry Both Responses and Pushes

When request–response and push share a TCP connection, the client needs to distinguish message types. Example envelope:

```json
{
  "version": 1,
  "type": "RESPONSE",
  "requestId": 1042,
  "payload": { "status": "ONLINE" }
}
```

```json
{
  "version": 1,
  "type": "EVENT",
  "subscriptionId": "sub-91",
  "eventId": "evt-820",
  "sequence": 820,
  "payload": { "temperatureMilliC": 24150 }
}
```

Client dispatcher routing:

- RESPONSE: look up pending request by `requestId`.
- EVENT: look up subscription by `subscriptionId`, deliver to consumer.
- ERROR: handle protocol/business error by request ID if present.
- PING/PONG: heartbeat per contract.

Do not rely on "first message is response, next message is push." When the server can push at any time, interleaved ordering is normal.

### 9.1. Push May Arrive Before Response

For example, the client sends SUBSCRIBE, the server confirms the subscription, and immediately a new event is published. The protocol must specify either that the SUBSCRIBED response is written before the first event or that events carry sequence/replay tokens so the client handles the race.

An easy-to-reason-about design has the server finish registration and write SUBSCRIBED first, then permit the publisher to send events for that subscription on the same channel event loop.

## 10. One-Way, Request–Response, and Push Can Be Combined

```mermaid
sequenceDiagram
    participant C as Client
    participant S as TCP Server
    C->>S: TELEMETRY (one-way)
    C->>S: GET_STATUS requestId=11
    S-->>C: STATUS responseId=11
    C->>S: SUBSCRIBE topic=alerts
    S-->>C: SUBSCRIBED subscriptionId=7
    S-->>C: ALERT eventId=900
    C->>S: ACK_EVENT eventId=900
    C->>S: PING requestId=12
    S-->>C: PONG responseId=12
```

Here, telemetry has no per-message ACK; status and ping use request–response; alert is a server push, though the application can still send an ACK event if processing confirmation is required.

Do not hardwire a single communication style to a socket. Define semantics per message type.

## 11. Building a Message Envelope

A unified envelope helps the dispatcher distinguish message types and correlation:

```java
public enum MessageType {
    REQUEST,
    RESPONSE,
    EVENT,
    ACK,
    ERROR,
    PING,
    PONG
}

public record Envelope(
    int protocolVersion,
    MessageType type,
    long requestId,
    String eventId,
    String subscriptionId,
    long sequence,
    byte[] payload
) {}
```

This is an illustrative model. A real protocol must define which fields are present for each type, maximum lengths, payload encoding, byte order if binary, and rules for unknown types.

| Type | Required fields | Purpose |
| --- | --- | --- |
| REQUEST | requestId, payload | Requests server execution |
| RESPONSE | requestId, payload or error | Returns request result |
| EVENT | eventId, subscriptionId, sequence, payload | Server push |
| ACK | eventId or sequence | Confirms event per contract |
| ERROR | code, message, requestId if applicable | Reports errors |
| PING/PONG | nonce or requestId | Checks liveness |

Do not use an undifferentiated `id` field for request, event, subscription, and sequence if semantics are unclear.

## 12. Netty Pipeline for a Bidirectional Protocol

A TCP pipeline may look like:

```java
ch.pipeline().addLast(
    sslHandler,
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME_LENGTH, 0, 4, 0, 4),
    new LengthFieldPrepender(4),
    new EnvelopeDecoder(),
    new EnvelopeEncoder(),
    new ApplicationDispatcher()
);
```

Inbound:

1. SslHandler decrypts TLS records into plaintext bytes.
2. LengthFieldBasedFrameDecoder extracts a complete frame.
3. EnvelopeDecoder deserializes the payload into an envelope.
4. ApplicationDispatcher routes REQUEST/RESPONSE/EVENT.

Outbound flows backward from the dispatcher:

1. EnvelopeEncoder encodes the envelope into bytes.
2. LengthFieldPrepender adds the length prefix.
3. SslHandler applies TLS encryption.
4. Transport sends bytes.

This ordering assumes the encoder takes an Envelope object and produces a payload ByteBuf, and the prepender adds the prefix. Ensure `MAX_FRAME_LENGTH` matches prefix/payload limits per contract; verify your specific Netty version and codec configuration.

### 12.1. Dispatcher Should Not Do Heavy Business Work on the EventLoop

The dispatcher should only classify messages, run basic envelope validation, and offload heavy tasks to a bounded executor. When the worker finishes, update state/write responses on the channel's EventLoop.

Do not run synchronous database calls, `Future.get()`, `sync()`, or sleep inside callbacks. One slow handler can delay all channels on the same EventLoop.

## 13. Responses and Pushes Need Shared Ordering Rules

On a TCP connection, bytes are sent in the order written to the outbound stream. Yet if multiple threads call write simultaneously, business order may diverge from the order events occurred.

To preserve ordering:

- Funnel all writes through the channel's EventLoop.
- Assign sequence numbers at the ordering authority.
- If a response must precede an event, perform both operations within the same event-loop task.
- Do not assume worker futures complete in request order.
- For fan-out, define ordering per subscriber rather than globally across the system.

A push event will not interleave between two bytes of another frame when framing/encoders are used properly; the outbound pipeline emits frames as contiguous byte messages. However, frames can interleave in enqueue order across multiple producers. Do not split header and payload into separate unsynchronized writes if atomic framing is needed; construct a complete frame and write it.

## 14. Backpressure: What Should Server Push Do When Clients Are Slow?

Server push can generate data faster than a client reads. If the server blindly calls `writeAndFlush()` for every event, outbound buffers and pending queues can grow until memory runs out.

Monitor `channel.isWritable()` and configure write buffer watermarks:

```java
bootstrap.childOption(
    ChannelOption.WRITE_BUFFER_WATER_MARK,
    new WriteBufferWaterMark(32 * 1024, 64 * 1024)
);
```

The handler can react:

```java
@Override
public void channelWritabilityChanged(ChannelHandlerContext ctx) {
    if (ctx.channel().isWritable()) {
        resumePush(ctx.channel());
    } else {
        pausePush(ctx.channel());
    }
    ctx.fireChannelWritabilityChanged();
}
```

`resumePush`/`pausePush` are application logic. When a channel is non-writable, you can:

- Pause the producer for that subscriber.
- Coalesce events that can be merged, e.g., keeping only the latest state.
- Drop expendable telemetry events per contract.
- Push events into a bounded durable queue if replay is required.
- Disconnect overly slow subscribers per policy.
- Throttle the publisher via application-layer flow control.

Not every event can be dropped. Financial alerts or audit commands may need durable persistence/replay; latest-state telemetry may simply coalesce.

### 14.1. Per-Channel and Server-Wide Quotas

Beyond watermarks, cap in-flight requests awaiting response, pending events per subscription, total pending outbound bytes per channel, total pending outbound bytes server-wide, queue sizes and max event age, subscriptions per principal, and retry/replay rates.

Watermarks are writability signals, not a system-wide memory budget.

## 15. Heartbeats, Liveness, and Channel Lifecycle

A TCP connection can stay alive while the peer application is unresponsive. Application-layer heartbeats detect liveness per contract:

```text
Client → Server: PING nonce=abc
Server → Client: PONG nonce=abc
```

Or the server proactively pings the client if the protocol requires. Set timeouts based on network latency, scheduling, and idle policies. Do not treat TCP keepalive, heartbeats, and application responses as the same thing.

Netty events commonly handled:

- `channelActive`: connection active, set up session state.
- `channelInactive`: connection closed, clean up pending requests/subscriptions.
- `exceptionCaught`: handle errors and decide close/forward.
- `channelWritabilityChanged`: pause/resume producer.
- `handlerAdded`/`handlerRemoved`: manage resources bound to the handler.

When a channel closes, fail pending requests, cancel timeouts, unregister subscriptions, release retained buffers/queues, and avoid holding references to the channel longer than necessary.

## 16. Server Push and Reconnect: Sequence, Replay, Resync

When a TCP connection drops, in-memory channel state does not recover automatically. On client reconnect, server and client must specify how subscriptions are recreated and how missed events are handled.

An event can contain a unique `eventId`, a `sequence` number in the stream, a `subscriptionId`, a `cursor` marking the client's confirmed position, and `occurredAt` if timestamp semantics are defined.

Example:

```text
Client reconnect:
  SUBSCRIBE topic=orders
  resumeAfterSequence=820

Server:
  SUBSCRIBED currentSequence=825
  EVENT sequence=821
  EVENT sequence=822
  ...
  EVENT sequence=825
```

This is a replay contract. The server must retain events long enough or provide a snapshot/resync mechanism. If historical data is unavailable, send a current state snapshot and explicitly indicate that the client missed events during the disconnect window.

### 16.1. At-Most-Once, At-Least-Once, and Effectively-Once

- **At-most-once:** events may be lost but are never redelivered; suitable for non-critical telemetry.
- **At-least-once:** retry/replay to reduce data loss; clients may receive duplicates.
- **Effectively-once:** uses event IDs, deduplication, and idempotent processing to achieve near-once semantics within a defined scope.

Do not promise end-to-end exactly-once just because TCP guarantees byte ordering on a single connection. Reconnects, retries, crashes, and business commits create a different problem.

## 17. Subscription Security and Push Authorization

Server push is a path where the server actively sends data; authorization bugs can leak data across users or tenants.

- Authenticate peers before accepting subscriptions.
- Authorize every topic/resource per principal.
- Bind subscriptions to the tenant/user session.
- When tokens/sessions expire or permissions change, revoke subscriptions.
- Limit topic counts and subscription rates.
- Never trust a client-guessed `subscriptionId` to deliver data.
- Never send sensitive events to a channel merely because it is active.
- Log subscribe/unsubscribe and authorization decisions without recording tokens or secret payloads.

TLS secures the transport connection, but does not determine which topics a client is authorized to subscribe to.

## 18. Testing with EmbeddedChannel

EmbeddedChannel lets you verify dispatcher and handler logic without real sockets. The example illustrates a handler receiving both responses and events on the same pipeline.

```java
public final class InboundDispatcher
        extends SimpleChannelInboundHandler<Envelope> {

    private final Consumer<Envelope> responseConsumer;
    private final Consumer<Envelope> eventConsumer;

    public InboundDispatcher(
            Consumer<Envelope> responseConsumer,
            Consumer<Envelope> eventConsumer) {
        this.responseConsumer = responseConsumer;
        this.eventConsumer = eventConsumer;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, Envelope message) {
        switch (message.type()) {
            case RESPONSE -> responseConsumer.accept(message);
            case EVENT -> eventConsumer.accept(message);
            default -> ctx.fireChannelRead(message);
        }
    }
}
```

`Envelope` here is a non-reference-counted Java object. If the envelope holds a `ByteBuf` or any `ReferenceCounted` payload, ownership rules must be defined when dispatching/forwarding.

### 18.1. Responses and Pushes Are Routed Separately

```java
@Test
void dispatchesResponseAndEventOnSameChannel() {
    List<Envelope> responses = new ArrayList<>();
    List<Envelope> events = new ArrayList<>();

    EmbeddedChannel channel = new EmbeddedChannel(
        new InboundDispatcher(responses::add, events::add)
    );

    try {
        Envelope response = Envelope.response(10, "OK");
        Envelope event = Envelope.event("evt-1", "sub-1", 7);

        channel.writeInbound(response);
        channel.writeInbound(event);

        assertEquals(List.of(response), responses);
        assertEquals(List.of(event), events);
    } finally {
        channel.finishAndReleaseAll();
    }
}
```

The `Envelope.response(...)` and `Envelope.event(...)` factory methods are defined by the application model. The test demonstrates routing by message type.

### 18.2. Testing Pending Request Timeouts and Cleanup

When testing the pending request handler, verify:

- Request ID is inserted into the map before writing.
- Matching response ID completes the right promise.
- Unknown response ID is recorded as late/unexpected.
- Timeout removes the entry from the map and fails the promise.
- Write failure cleans up the entry and cancels the timeout task.
- `channelInactive` fails all remaining pending requests.
- Duplicate request IDs are rejected.
- Pending request quota blocks a client from sending too many requests.

Use `EmbeddedChannel` and an appropriate test executor/scheduler; if using scheduled tasks, drive pending tasks via EmbeddedChannel's API instead of real sleeps.

### 18.3. Testing Server Push

Test:

- Client subscribes after successful authorization.
- Events arrive only at the right subscribers.
- Unsubscribing prevents subsequent events.
- `channelInactive` unregisters automatically.
- Event sequence increments properly.
- Reconnect with a cursor triggers replay or snapshot request.
- Non-writable channel causes the producer to pause/coalesce/drop per policy.
- Exceeding queue quota produces explicit behavior.

EmbeddedChannel tests handlers and pipelines. It does not fully simulate TCP disconnects, TLS handshakes, network partitions, multi-process servers, or real client speeds; those cases require integration/load tests.

## 19. Interaction Pattern Selection Matrix

| Criterion | One-way | Request–response | Server push |
| --- | --- | --- | --- |
| Latency sender waits | Does not wait for per-message business reply | Waits or receives future later | No request immediately preceding event |
| Correlation ID | May be omitted; event ID helpful | Usually required | Event ID/sequence helpful |
| Timeout | Write/transport and ACK if present | Explicit request timeout | Subscription/heartbeat/idle timeout |
| Retry | Batch/replay per contract | Idempotency and retry budget | Replay by cursor/sequence |
| Backpressure | Bound ingest queue | Bound pending requests | Bound event queue/fan-out |
| Ordering | Sequence if needed | Request ID; responses may be out-of-order | Sequence per subscription |
| Reconnect | Reconcile/batch resend | Safe retry via idempotency | Resubscribe/replay/snapshot |
| Use case | Telemetry, logs | Commands/queries | Notifications, real-time feeds |

Do not choose a pattern merely because it takes less code. Choose based on the semantics that must hold under timeouts, disconnects, retries, slow clients, and server restarts.

## 20. Common Mistakes

**Mistake 1 — Thinking TCP ACK means business logic processed it.** Transport ACK is neither an application ACK nor a durable commit.

**Mistake 2 — Thinking a TCP connection only transmits in one direction.** TCP is full-duplex; the application selects the interaction pattern.

**Mistake 3 — Using response order to match requests.** Use request IDs, because responses can arrive out of order.

**Mistake 4 — Using request ID in place of an idempotency key.** Correlation and deduplication serve different purposes.

**Mistake 5 — Retrying side-effecting operations without idempotency.** This can create duplicate outcomes.

**Mistake 6 — Treating server push as a response without a request ID.** Push needs its own event ID, subscription, and sequence semantics.

**Mistake 7 — Sharing push and responses on one connection without a message type.** The client cannot reliably demultiplex them.

**Mistake 8 — Failing to clean up pending requests on channelInactive.** Promises and maps leak memory or hang callers.

**Mistake 9 — Broadcasting to all active Channels.** Risks data leaks and uncontrolled fan-out.

**Mistake 10 — Ignoring slow clients.** Push queues and outbound buffers can grow without bound.

**Mistake 11 — Calling synchronous databases on the EventLoop.** One slow channel stalls many channels on the same loop.

**Mistake 12 — Assuming reconnect automatically recovers lost events.** You need cursors, replay, snapshots, or explicit gap acceptance.

**Mistake 13 — Promising exactly-once using TCP alone.** Retries, crashes, and business commits require deduplication/idempotency.

**Mistake 14 — Holding Channels or ByteBufs in static collections without cleanup.** Keeps resources alive after clients close.

## 21. Interaction Protocol Design Checklist

Before implementing, answer:

1. Which messages are one-way, which are request–response, and which are server push?
2. Does the TCP connection use both directions simultaneously?
3. Does the envelope include appropriate `type`, `requestId`, `eventId`, `subscriptionId`, and `sequence`?
4. Does application ACK confirm receipt, processing, or durable storage?
5. How are timeouts, cancellation, and retries defined?
6. Do side-effecting operations carry an idempotency key?
7. Are out-of-order responses permitted?
8. How does push handle subscriptions, authorization, and unsubscribing?
9. Does reconnect use replay, cursors, or snapshots?
10. For slow clients, do you pause, coalesce, drop, persist, or disconnect?
11. Do pending requests, subscriptions, event queues, and outbound bytes have quotas?
12. Which promises, timeouts, subscriptions, and buffers does `channelInactive` clean up?
13. Where are TLS/authentication/authorization enforced?
14. Do tests cover interleaved responses/pushes, timeouts, retries, duplicates, and reconnects?

## 22. Self-Check Questions and Exercises

1. Why does full-duplex TCP not force an application to use both directions?
2. How does a TCP ACK differ from an application ACK and a durable ACK?
3. Under what conditions is one-way suitable for telemetry? When are batched ACKs needed?
4. What is the job of a request ID? How does it differ from an idempotency key?
5. Why can responses arrive in a different order than requests?
6. How must a pending request map clean up on timeout, write failure, and `channelInactive`?
7. Does a timeout prove the server never executed the command?
8. What mechanism does retrying `CREATE_ORDER` need to prevent duplicate orders?
9. Which fields does server push need to support subscriptions and replay?
10. Why must push and responses sharing a TCP connection carry a message type?
11. How do you guarantee `SUBSCRIBED` is sent before the first event?
12. Is `ChannelGroup` sufficient for authorization and tenant isolation?
13. When a channel becomes non-writable, how should a push producer react?
14. Why do watermarks not replace server-wide quotas?
15. Does TCP reconnect restore missed events?
16. How do at-most-once and at-least-once differ?
17. Which parts of the dispatcher should the EventLoop handle, and which should be offloaded?
18. What can `EmbeddedChannel` test, and what requires integration tests?

**Practical exercise:** build a Netty TCP server with three message types: TELEMETRY (one-way), GET_STATUS/STATUS (request–response with request ID), and SUBSCRIBE/EVENT (server push). Use one envelope and length-prefix framing. Write a client with a pending request map, timeouts, and cleanup on channel close; add a subscriber registry with authorization, sequencing, and unsubscribe. Use `EmbeddedChannel` to test interleaved responses/events, out-of-order responses, timeouts, duplicate request IDs, event pushes, and ByteBuf ownership. Then run integration tests with slow-reading clients, mid-stream reconnects, and TLS; measure pending bytes, event loop latency, and queue sizes.

## 23. Takeaways

**One-way, request–response, and server push are three application-layer interaction patterns running over full-duplex TCP transport.** One-way does not inherently guarantee business processing; request–response requires correlation IDs, timeouts, cleanup, and idempotency on retry; server push needs subscriptions, authorization, event IDs/sequences, replay, and backpressure. One TCP Channel can carry both responses and events, so envelopes and dispatchers must clearly distinguish message types. In Netty, manage state per EventLoop, never block callbacks, bound pending requests/queues/outbound bytes, and clean up all resources when the channel closes. Use `EmbeddedChannel` to verify routing/lifecycle, then validate reconnects, TLS, slow clients, and ordering with integration tests.
