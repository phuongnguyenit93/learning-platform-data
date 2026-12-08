# Synchronous and Asynchronous Message Sending and Receiving

Apache Tomcat not only processes HTTP request/response pairs under the Servlet model, but also provides WebSocket so clients and servers can maintain a bidirectional connection. After a successful WebSocket handshake, the server can proactively push notifications to browsers, other Java applications, or connected devices without waiting for a new HTTP request.

When programming WebSocket on Tomcat, there are two important ways to **send**: synchronous `RemoteEndpoint.Basic` and asynchronous `RemoteEndpoint.Async`. Meanwhile, **receiving** data typically happens in an event-driven fashion, via `@OnMessage` or `MessageHandler`. Misunderstanding the completion point of a send, message ordering, or queue management responsibilities can lead to blocked threads, lost events, `IllegalStateException`, and heap growth when encountering slow clients.

This lesson explains WebSocket messages, the thread/callback model, both send APIs, receiving text/binary, fragmentation, Future/SendHandler, ordering and concurrency, backpressure, timeouts, lifecycle, JavaScript clients, and production scenarios. Examples use Tomcat 11's `jakarta.websocket.*` namespace; cross-check the WebSocket API/JDK corresponding to your actual runtime.

## 1. WebSocket in Apache Tomcat

### 1.1. A WebSocket connection begins with a handshake

With HTTP/1.1, a client can send a protocol upgrade request:

~~~http
GET /shop/ws/echo HTTP/1.1
Host: example.com
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Version: 13
Sec-WebSocket-Key: <client-generated-key>
~~~

If Tomcat accepts, illustrative response:

~~~http
HTTP/1.1 101 Switching Protocols
Connection: Upgrade
Upgrade: websocket
Sec-WebSocket-Accept: <derived-value>
~~~

From that point on, data is transported via WebSocket frames and messages rather than independent HTTP request/response pairs over the same connection.

This is an HTTP/1.1 example. WebSocket over HTTP/2 has a different setup mechanism when supported by the infrastructure, so do not assume every WebSocket handshake produces status 101.

### 1.2. WebSocket URL and context path

An endpoint in a WAR can be declared as:

~~~java
@ServerEndpoint("/ws/echo")
public class EchoEndpoint {
    // WebSocket lifecycle methods.
}
~~~

If the WAR is deployed at context path `/shop`, clients can use:

~~~text
ws://localhost:8080/shop/ws/echo
wss://example.com/shop/ws/echo
~~~

`ws://` does not provide TLS, whereas `wss://` runs over TLS. In production serving real users, use `wss://` and verify authentication, Origin, and API authorization.

### 1.3. Session, frame, and message differ

| Concept | Meaning |
|---|---|
| WebSocket Session | Bidirectional conversation, represented via `jakarta.websocket.Session` |
| RemoteEndpoint | Object representing the far end of the connection for sending data |
| Frame | Framing unit of the WebSocket protocol |
| Message | A logical text/binary unit, which may span multiple frames |
| Control frame | Ping, Pong, and Close following specific rules |
| MessageHandler | Application callback invoked when data arrives |
| Endpoint instance | Application object handling the connection |

A TCP/TLS connection preserves byte order, but **the order in which multiple business tasks concurrently produce events** does not automatically turn into database commit order or timestamps. The application must define and preserve business ordering when needed.

### 1.4. Tomcat provides the runtime; the application owns the business protocol

Tomcat handles WebSocket transport, lifecycle, frame reading/writing, callback invocation, and connection resource management. Tomcat does not automatically understand fields like `orderId`, `tenantId`, or `messageId` in a JSON message, nor does it decide which events must be stored for replay after reconnect.

A chat, dashboard, or notification system must separately define: schema, authentication, authorization, ACK, retry, quotas, and observability.

## 2. Synchronous vs. asynchronous differences when sending

### 2.1. RemoteEndpoint.Basic: synchronous

~~~java
session.getBasicRemote().sendText("hello");
~~~

`BasicRemote.sendText(String)` waits until the data is written to the **underlying connection** or an error occurs. The calling thread can be blocked by a slow client, network congestion, or system buffering.

**Finished writing does not mean the client has processed the content.** A receiving application may not have parsed the JSON, saved to the database, or sent a business acknowledgment yet.

### 2.2. RemoteEndpoint.Async: asynchronous

~~~java
Future<Void> pending = session.getAsyncRemote()
        .sendText("hello");
~~~

or:

~~~java
session.getAsyncRemote().sendText("hello", result -> {
    if (result.isOK()) {
        // Send completed per the WebSocket API.
    } else {
        Throwable failure = result.getException();
        // Record metric and handle error.
    }
});
~~~

Async initiates the send and then **returns control before transmission completes**. The outcome is tracked via `Future` or `SendHandler`/`SendResult`. The callback may run on a different thread from the thread that called send.

### 2.3. Comparison table

| Question | Basic | Async |
|---|---|---|
| Obtained via Session | `getBasicRemote()` | `getAsyncRemote()` |
| Text send method | `sendText(String)` | `sendText(String)` or callback overload |
| Calling thread held until send finishes? | Yes for standard whole-message send | No |
| Error tracking | `IOException`, runtime exceptions | `Future`/`SendResult` and certain immediate call-time errors |
| Multi-part sending support | `sendText(part, isLast)`, stream/writer | Standard API focuses on whole-message sending |
| Best suited for | Simple echo/handlers with timeouts | Fan-out, push notifications, slow consumers |
| Guarantees client processed it? | No | No |
| Handles queue/backpressure automatically? | No | No |

Asynchronous sending is not automatically faster in bandwidth. Its main benefit is **not holding the calling thread while waiting on network writes**. If the producer is faster than the client, queues can still grow.

### 2.4. Asynchronous sending and receiving are two separate concepts

A WebSocket server receives data via the event-driven `@OnMessage` callback. This callback may execute synchronous code, perform heavy work, or hand data off to another executor.

There is no standard `session.receiveText()` method mirroring `sendText()` in the Jakarta WebSocket API. If another consumer should receive messages, the application designs its own bounded queue or reactive pipeline.

## 3. WebSocket endpoint lifecycle

### 3.1. Annotations

| Annotation | When does the container invoke it? |
|---|---|
| `@OnOpen` | WebSocket connection accepted and Session created |
| `@OnMessage` | A text/binary/Pong message or partial message arrives |
| `@OnError` | Container reports an error to the endpoint |
| `@OnClose` | WebSocket Session closes |

Skeleton example:

~~~java
package com.example.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/ws/events")
public class EventsEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        // Initialize per-connection state.
    }

    @OnMessage
    public void onText(String text, Session session) {
        // A message from the peer has arrived.
    }

    @OnError
    public void onError(Session session, Throwable cause) {
        // Log error per policy and clean up appropriate state.
    }

    @OnClose
    public void onClose(Session session) {
        // Remove Session from registry, clean up subscriptions.
    }
}
~~~

Tomcat normally creates a separate endpoint instance per WebSocket connection. This **does not make static fields, singleton services, or shared queues thread-safe**. Never store a Session in a static map and forget to remove it on close.

### 3.2. WebSocket Session is not HttpSession

`jakarta.websocket.Session` is an open WebSocket conversation, distinct from `jakarta.servlet.http.HttpSession` used for HTTP sessions/the `JSESSIONID` cookie. Closing a WebSocket does not necessarily invalidate HttpSession, and logout must be reflected in the authorization of open WebSockets per application policy.

### 3.3. Using RemoteEndpoint

~~~java
RemoteEndpoint.Basic basic = session.getBasicRemote();
RemoteEndpoint.Async async = session.getAsyncRemote();
~~~

Both send to **the same peer on the same WebSocket Session**. They are not two independent connections. Checking `session.isOpen()` does not eliminate race conditions: the connection can close right after the check, so send failures must still be handled.

## 4. Receiving text, binary, and Pong

### 4.1. Receiving whole text messages

~~~java
@OnMessage
public void onText(String text, Session session) {
    // Validate schema/permissions per application.
    int chars = text.length();
}
~~~

Tomcat calls the method once the whole text message is ready. If the handler runs a slow database query or waits on another HTTP service, the container callback thread can be tied up, reducing throughput.

Do not log raw `text` if it may contain tokens/PII. Instead, log validated message type, length, and correlation ID.

### 4.2. Receiving binary via ByteBuffer

~~~java
@OnMessage
public void onBinary(ByteBuffer bytes, Session session) {
    int size = bytes.remaining();
    // Validate size, content, and authorization before processing.
}
~~~

`remaining()` reflects the readable bytes from position to limit; `capacity()` is not the payload size. If handing off to a worker for later processing, understand buffer ownership/lifecycle; the safe option is typically copying bounded bytes with explicit memory management.

### 4.3. Receiving Pong

~~~java
@OnMessage
public void onPong(PongMessage pong) {
    ByteBuffer data = pong.getApplicationData();
    // Update heartbeat metrics if needed.
}
~~~

`PongMessage` is a protocol control message, not an ACK for a business event. The browser WebSocket API has no public `sendPing` for JavaScript to manually generate protocol Pings; the browser stack handles Ping/Pong at the protocol layer.

### 4.4. @OnMessage can return a reply explicitly or implicitly

A handler can return a `String` for the container to send as a response:

~~~java
@OnMessage
public String echo(String text) {
    return "echo: " + text;
}
~~~

This is concise for demos. If you need control over completion/errors, concurrency, timeouts, or outbound queues, send explicitly via Basic/Async.

## 5. Synchronous example: Basic echo endpoint

~~~java
package com.example.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.io.IOException;
import java.util.logging.Level;
import java.util.logging.Logger;

@ServerEndpoint("/ws/basic-echo")
public class BasicEchoEndpoint {

    private static final Logger LOG =
            Logger.getLogger(BasicEchoEndpoint.class.getName());

    @OnOpen
    public void open(Session session) {
        LOG.info("opened session " + session.getId());
    }

    @OnMessage
    public void onText(String message, Session session)
            throws IOException {

        if (message.length() > 4096) {
            session.close();
            return;
        }

        session.getBasicRemote().sendText("echo: " + message);
    }

    @OnError
    public void error(Session session, Throwable cause) {
        LOG.log(Level.WARNING, "websocket error", cause);
    }

    @OnClose
    public void close(Session session) {
        LOG.info("closed session " + session.getId());
    }
}
~~~

### 5.1. BasicRemote timeline

~~~text
Tomcat receives text message
       |
       v
calls BasicEchoEndpoint.onText()
       |
       v
getBasicRemote().sendText("echo: ...")
       |
       |  thread waits for write operation to finish
       v
sendText returns or throws error
       |
       v
@OnMessage finishes
~~~

If the client reads slowly or the network is congested, the thread can be held for a long time. Never broadcast thousands of messages to many slow clients using a Basic loop on a callback thread.

### 5.2. Limitations of the example

The `message.length()` cap is a Java character count, not a container frame byte limit or application-wide quota. The example lacks authentication, authorization, or schema validation. Production must add those layers and control memory/connection counts.

### 5.3. Error handling

`sendText` can throw `IOException` on write errors. When two send operations overlap, the API can raise `IllegalStateException`. `@OnError` receives certain container-reported errors, but the application must still manage cleanup, error metrics, and lifecycle.

## 6. Asynchronous example: Async echo endpoint

~~~java
package com.example.websocket;

import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.OnMessage;
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

import java.util.logging.Level;
import java.util.logging.Logger;

@ServerEndpoint("/ws/async-echo")
public class AsyncEchoEndpoint {

    private static final Logger LOG =
            Logger.getLogger(AsyncEchoEndpoint.class.getName());

    @OnOpen
    public void open(Session session) {
        session.getAsyncRemote().setSendTimeout(5000);
    }

    @OnMessage
    public void onText(String message, Session session) {
        session.getAsyncRemote().sendText(
                "echo: " + message,
                result -> {
                    if (result.isOK()) {
                        LOG.fine("send completed");
                    } else {
                        LOG.log(Level.WARNING,
                                "async send failed",
                                result.getException());
                    }
                });
    }

    @OnError
    public void error(Session session, Throwable cause) {
        LOG.log(Level.WARNING, "websocket error", cause);
    }

    @OnClose
    public void close(Session session) {
        LOG.info("closed " + session.getId());
    }
}
~~~

### 6.1. SendHandler can run on a different thread

~~~mermaid
sequenceDiagram
    participant C as Client
    participant T as Tomcat callback
    participant W as WebSocket sender
    T->>W: sendText(text, SendHandler)
    W-->>T: return immediately
    T-->>T: @OnMessage can finish
    W->>C: write WebSocket message
    W-->>T: SendHandler(SendResult)
~~~

The `SendHandler` callback is not guaranteed to run on the thread that initiated the send. Do not access a `HashMap`, request-scoped context, or thread-local MDC without handling thread-safety and context propagation.

### 6.2. SendResult is not a business ACK

`result.isOK()` states that the send operation completed per the WebSocket API. It does **not** prove the peer parsed/persisted the message. To know the client processed it, you need an application-layer ACK message with a correlation ID.

### 6.3. The example does not yet solve concurrent sends

If multiple `@OnMessage` calls or background jobs concurrently send over one `Session`, async calls can overlap before the previous message completes. The echo code above is for learning the API; production needs a mechanism managing **one outbound sender per session**, a bounded queue, and overflow handling.

## 7. Future<Void> and SendHandler

### 7.1. Future returned by AsyncRemote

~~~java
Future<Void> pending =
        session.getAsyncRemote().sendText("status-updated");
~~~

A thread permitted to wait can check the outcome:

~~~java
try {
    pending.get(3, TimeUnit.SECONDS);
} catch (TimeoutException e) {
    // Only know that the thread waited past its deadline.
} catch (ExecutionException e) {
    // Send error is in e.getCause().
} catch (InterruptedException e) {
    Thread.currentThread().interrupt();
}
~~~

Imports include `java.util.concurrent.Future`, `TimeUnit`, `TimeoutException`, `ExecutionException`, and `InterruptedException`.

**Do not call `Future.get()` right inside `@OnMessage` just to wait for the send to finish** if the goal is to avoid blocking the callback thread.

### 7.2. Future.get timeout differs from send timeout

- `future.get(3, SECONDS)` only limits how long **the current thread waits on the Future**.
- `session.getAsyncRemote().setSendTimeout(5000)` limits how long the implementation tries to send the message.

A `get` timeout expiring does not prove the message failed or did not reach the peer. Do not retry unconditionally when the business message may already have been processed by the client.

### 7.3. When to use callbacks?

Callbacks fit multi-event pipelines: once sending finishes, update metrics, clean up resources, or schedule the next message. Keep callbacks short; do not run long network calls or blocking queries.

### 7.4. When to use Future?

Future fits when a dedicated worker needs to know the result within a fixed deadline. Do not create a Future and ignore it forever when the system is required to monitor send failures.

## 8. Text, binary, and custom objects

### 8.1. Sending text

~~~java
session.getBasicRemote().sendText("hello");

session.getAsyncRemote().sendText("hello", result -> {
    if (!result.isOK()) {
        // Log/error handling.
    }
});
~~~

WebSocket text uses UTF-8 at the protocol layer. If the payload is JSON, validate schema, size, action type, and access rights; valid text does not mean the action is permitted.

### 8.2. Sending binary

~~~java
byte[] bytes = new byte[] {1, 2, 3, 4};

session.getBasicRemote()
       .sendBinary(ByteBuffer.wrap(bytes));

byte[] snapshot = bytes.clone();
ByteBuffer buffer = ByteBuffer.wrap(snapshot);

session.getAsyncRemote().sendBinary(buffer, result -> {
    if (!result.isOK()) {
        // Cleanup/error metrics.
    }
});
~~~

When sending binary asynchronously, **do not modify or reuse the ByteBuffer for other tasks before the send finishes**. The Jakarta WebSocket API warns about position/limit and buffer state on send errors; for mutable data, create a snapshot or manage buffer ownership explicitly.

### 8.3. Sending objects via Encoder

Jakarta WebSocket supports `sendObject` if an appropriate encoder exists. Example encoding only an integer:

~~~java
package com.example.websocket;

public record CounterEvent(int value) {}
~~~

~~~java
package com.example.websocket;

import jakarta.websocket.EncodeException;
import jakarta.websocket.Encoder;
import jakarta.websocket.EndpointConfig;

public class CounterEncoder
        implements Encoder.Text<CounterEvent> {

    @Override
    public String encode(CounterEvent event)
            throws EncodeException {
        return "{\"counter\":" + event.value() + "}";
    }

    @Override
    public void init(EndpointConfig config) {}

    @Override
    public void destroy() {}
}
~~~

~~~java
@ServerEndpoint(
    value = "/ws/counter",
    encoders = {CounterEncoder.class}
)
public class CounterEndpoint {

    @OnOpen
    public void onOpen(Session session) {
        session.getAsyncRemote().sendObject(
                new CounterEvent(7),
                result -> {
                    if (!result.isOK()) {
                        // Error handling.
                    }
                });
    }
}
~~~

The simple example is safe because the encoded data is an integer. When building JSON from arbitrary text, use a serializer with proper escaping, never unchecked string concatenation.

### 8.4. Decoder on the receiving side

You can use `Decoder.Text<T>` or `Decoder.Binary<T>` to map messages to objects, or parse JSON inside `@OnMessage(String)`. A decoder does not perform authorization automatically. A valid payload can request a dangerous operation the client is unauthorized to perform.

## 9. Partial sending and receiving

### 9.1. Sending fragmented text messages

~~~java
RemoteEndpoint.Basic basic = session.getBasicRemote();

basic.sendText("part-1", false);
basic.sendText("part-2", false);
basic.sendText("part-3", true);
~~~

The three calls above send parts of **one logical text message**, not three independent messages. `isLast=true` marks the final part.

### 9.2. Do not interleave other messages before finishing

After sending the first fragment with `isLast=false`, do not start another text/binary message on the same session before finishing the in-progress message. The Jakarta WebSocket API states this constraint explicitly.

### 9.3. Receiving partial messages

~~~java
@ServerEndpoint("/ws/partial")
public class PartialTextEndpoint {

    @OnMessage
    public void onPart(String part,
                       boolean last,
                       Session session) {
        // Process each part within application limits.
        // last=true means the final part of the logical message.
    }
}
~~~

A handler with a boolean parameter can receive partial messages. Do not register competing whole-handlers and partial-handlers for the same message type on the same endpoint.

### 9.4. Writer and OutputStream

`RemoteEndpoint.Basic` also provides:

- `getSendWriter()` for streaming a text message.
- `getSendStream()` for streaming a binary message.

Close the writer/stream properly to finish the message. Do not let other workers start a new message while a writer/stream is still mid-write.

### 9.5. Fragmentation is not free

Fragmentation allows incremental processing, yet still requires limits on total bytes, duration, fragment count, and buffers. A slow consumer or a peer that keeps sending without ever finishing a message can still create resource pressure.
## 10. Whole messages, receive buffers, and size limits

### 10.1. Whole-handlers must accumulate messages

When an endpoint uses `@OnMessage(String)` or `MessageHandler.Whole<String>`, the implementation must be able to accumulate a complete message before calling the application handler.

The Tomcat 11 WebSocket How-To notes a default buffer size of **8192 bytes** for text and binary messages that must be delivered as whole messages (when the application does not define a corresponding partial handler). Never assume a WebSocket message is allowed to grow without bound.

### 10.2. Configuring per WebSocket Session

~~~java
@OnOpen
public void open(Session session) {
    session.setMaxTextMessageBufferSize(64 * 1024);
    session.setMaxBinaryMessageBufferSize(128 * 1024);
}
~~~

These values limit the **receive message buffer**, not the outgoing queue. If an incoming message cannot fit per policy, the container may close the connection with close code `TOO_BIG` (1009).

### 10.3. Tomcat-specific configuration per webapp

Example in `WEB-INF/web.xml`:

~~~xml
<context-param>
    <param-name>org.apache.tomcat.websocket.textBufferSize</param-name>
    <param-value>65536</param-value>
</context-param>

<context-param>
    <param-name>org.apache.tomcat.websocket.binaryBufferSize</param-name>
    <param-value>131072</param-value>
</context-param>
~~~

These are servlet context configuration parameters, not Connector attributes. Add them only within the existing `web.xml` structure and verify against your exact Tomcat version.

### 10.4. Why not increase buffers indefinitely?

Suppose 10,000 connections each might need hundreds of KiB of buffer: total heap pressure can be enormous, not counting WebSocket session state, outbound queues, and the application itself.

When messages get closed for being too large, determine:

1. How many bytes does the payload genuinely need?
2. Can it be split into smaller business records?
3. Would a partial handler fit?
4. Are there limits on total bytes, part count, and duration?
5. How many concurrent connections exist?
6. Should the client upload files over HTTP instead of WebSocket?

Do not use WebSocket as an unbounded file-receiving channel just because it is a long-lived connection.

## 11. Concurrent sends and message ordering

### 11.1. One Session has only one sending connection

Suppose two workers concurrently call:

~~~text
Worker A: basic.sendText("event-101")
Worker B: basic.sendText("event-102")
~~~

If two sends overlap, `RemoteEndpoint.Basic` may throw `IllegalStateException` because the connection is busy sending. When using Async, you must still be careful with multiple in-flight send operations and event ordering.

**Basic and Async share the same connection**, not two independent write paths. Do not let one thread use Basic and another thread use Async on the same Session without a single coordinator.

### 11.2. Order on the wire does not mean business order

WebSocket preserves the order of frames/messages on a connection once properly submitted per protocol. However, if events are produced by multiple distinct producers, the application may submit a later-committed event to the sender before an earlier-committed one.

~~~text
DB commits event 101 ---> worker A busy processing
DB commits event 102 ---> worker B enqueues first
                           |
                           v
Client receives 102 then 101
~~~

This is a **business event ordering** bug, not TCP reordering bytes by itself. You need sequence numbers, a single ordered producer, or a per-session queue driven by confirmed ordering.

### 11.3. One outbound owner per Session rule

A controllable model:

- Each WebSocket Session has one component managing sends.
- Producers only submit validated events to that component.
- There is only **one send in-flight** at a time when strict ordering is needed.
- Send the next message after receiving completion of the current message.
- On failure/timeout/close, apply an error/cleanup policy.
- Never allow the queue to grow without limit.

### 11.4. Per-session queue diagram

~~~mermaid
flowchart LR
    P1[Business worker 1] --> Q[Bounded outbound queue]
    P2[Business worker 2] --> Q
    P3[Business worker 3] --> Q
    Q --> S[One async send in-flight]
    S --> H[SendHandler completion]
    H -->|OK| Q
    H -->|Failed| E[Mark failed and cleanup]
~~~

**AsyncRemote does not automatically ensure an application queue is bounded**; the sender must have its own backpressure design.

### 11.5. Pseudocode for a serial sender

~~~text
offer(message):
    if connection closed:
        reject
    if queuedCount >= maxMessages OR queuedBytes >= maxBytes:
        applyOverflowPolicy
    otherwise:
        put message into queue
        if no send is in-flight:
            scheduleNext()

scheduleNext():
    if connection closed:
        clear queue and stop
    if queue empty:
        mark idle and stop
    take next message and mark in-flight
    asyncRemote.sendText(next, result ->:
        if failure:
            mark failed, cleanup, report metrics
        otherwise:
            mark previous complete
            scheduleNext()
    )
~~~

This is **pseudocode**, not runnable production code. In a real Java implementation, use locks or thread-safe primitives to protect state, handle callbacks that may arrive on another thread, avoid unbounded callback recursion, use a bounded executor, and handle the case where `sendText` throws an exception **right before registering the callback**.

### 11.6. What to do when the queue is full?

| Policy | Suitable for |
|---|---|
| Drop oldest samples | Telemetry that does not require every point |
| Coalesce latest state | Live dashboards, presence state |
| Reject producer early | Business API backpressure |
| Close slow consumer | Real-time feeds with strict SLAs |
| Write to durable broker | Business events that must not be lost |
| Throttle update frequency | UI interactions or sampleable event streams |

Never let every connection create an unbounded queue; thousands of slow clients can exhaust JVM heap.

## 12. Timeouts for Basic, Async, idle, and proxies

### 12.1. Tomcat blocking send timeout

The Tomcat 11 WebSocket How-To describes the default synchronous send timeout as **20,000 ms**, i.e., 20 seconds. It can be tuned per WebSocket Session:

~~~java
session.getUserProperties().put(
    "org.apache.tomcat.websocket.BLOCKING_SEND_TIMEOUT",
    Long.valueOf(5000));
~~~

The value must be `Long` in milliseconds. `-1` means an infinite timeout for this Tomcat-specific property.

Do not use an infinite timeout on a critical serving thread without monitoring/controls; slow clients can hold threads indefinitely.

### 12.2. Async send timeout

~~~java
session.getAsyncRemote().setSendTimeout(5000);
~~~

`RemoteEndpoint.Async.setSendTimeout(long)` takes milliseconds. Per the API, non-positive values mean unlimited; the default timeout depends on `WebSocketContainer.getDefaultAsyncSendTimeout()`, and **should not be assumed to equal the 20-second blocking timeout**.

### 12.3. Future.get timeout

~~~java
future.get(3, TimeUnit.SECONDS);
~~~

This call only limits how long **the calling thread waits on the Future**. It does not configure the WebSocket sender's timeout and does not prove the message failed to reach the client if `TimeoutException` occurs.

Do not perform unbounded business retries based solely on waiting-for-result timeouts. Use idempotency/ACK by message ID when needed.

### 12.4. Idle timeout

~~~java
session.setMaxIdleTimeout(60_000);
~~~

WebSocket session idle timeout differs from single-message send time. Tomcat also provides specific user properties:

~~~text
org.apache.tomcat.websocket.READ_IDLE_TIMEOUT_MS
org.apache.tomcat.websocket.WRITE_IDLE_TIMEOUT_MS
~~~

They allow timeouts based on receive/send activity. Coordinate them with `Session.setMaxIdleTimeout`, WebSocket ping/pong, and reverse proxy/load balancer idle timeouts.

### 12.5. Timeout errors still require cleanup

On timeout or send failure:

1. Record metrics and a minimal error category.
2. Mark the session unhealthy if policy requires.
3. Stop accepting more messages into the sender.
4. Clear the queue and subscriptions.
5. Close the session if not already closed.
6. Let the client reconnect with backoff and fresh authentication.

7. For critical events, handle retries via a durable store with idempotency.

Never let `Future`, `SendHandler`, or an event queue hold references to a closed Session indefinitely.

## 13. Backpressure on receive and send sides

### 13.1. Outbound: fast server, slow client

~~~text
Business events -> AsyncRemote -> Slow client
                         |
                         v
                  Pending data grows
~~~

Async keeps the calling thread from waiting on I/O, but does not make the network faster. If you keep enqueuing 100 messages/second for a client that only handles 10 messages/second, the backlog can grow continuously.

Limit both **message count** and **total bytes** pending. When exceeded, coalesce/drop/reject/close per policy.

### 13.2. Inbound: fast client, slow worker

~~~text
Client spam -> Tomcat @OnMessage -> Unbounded executor queue
                                          |
                                          v
                                       Heap grows
~~~

Do not push every message into an unbounded work queue. Enforce:

- Limits on incoming message bytes.
- Message rate limits per identity/IP.
- Bounded worker queues or credit-based flow control.
- Downstream processing timeouts.
- Protection for dependent databases/services.
- Rejecting or closing policy-violating connections.

### 13.3. Never wait indefinitely in @OnMessage

Example not to do:

~~~java
@OnMessage
public void onText(String text) throws InterruptedException {
    while (!downstreamReady()) {
        Thread.sleep(1000);
    }
}
~~~

This loop ties up the callback thread and prevents the system from scaling. Better: hand off to a bounded executor with an overload state and clear rejection conditions.

### 13.4. Browser bufferedAmount

~~~javascript
if (socket.readyState === WebSocket.OPEN &&
    socket.bufferedAmount < 65536) {
  socket.send(JSON.stringify({type: "client-status", seq: 42}));
}
~~~

`bufferedAmount` is the number of bytes queued for WebSocket sending on the browser side, **not the number of bytes received by the peer**. If the value remains elevated for long, throttle down, coalesce, or close per policy.

### 13.5. Application-level flow control

An application can specify a window of N unacknowledged events:

~~~text
Server sends events 1..N
Client processes and ACKs
Server receives ACK, grants more credit
Server sends next batch
~~~

This is application business logic, not automatically provided by `getAsyncRemote()`. ACKs must be bound to an authenticated identity and valid message IDs.

## 14. Send completion differs from business acknowledgement

### 14.1. Three completion levels

| Level | What happened | How observed |
|---|---|---|
| Accepted | Event entered application queue | Queue metric |
| Sent | Send completed per WebSocket remote endpoint | Basic return, Async Future/SendHandler |
| Processed | Peer applied business logic | Peer's explicit ACK, business state |

A successful `SendHandler` **does not mean the client saved the message to a database**. If level 3 is required, design ACKs and durable storage.

### 14.2. Message ID and ACK

Example event:

~~~json
{
  "type": "order-status",
  "messageId": "evt-101",
  "orderId": "order-42",
  "status": "SHIPPED"
}
~~~

Once processed, the peer can send:

~~~json
{
  "type": "ack",
  "messageId": "evt-101"
}
~~~

The server must verify which client is authorized to ACK the message, preventing spoofed or duplicate ACKs from corrupting state.

### 14.3. Reconnect does not automatically replay

When a WebSocket connection closes and the client reconnects, the protocol does not automatically replay previously sent business messages. For critical systems:

- Messages carry a sequence or offset.
- Client retains the last acknowledged ID.
- Server uses a durable store/broker.
- Client reconnects with an authenticated resume cursor.
- Message processing is idempotent.

A static map holding `Session` in the JVM does not replace durable storage when Tomcat restarts.

### 14.4. Ordering and deduplication

If message 101 is sent and the server times out before receiving ACK, resending may cause the client to see two copies. Client or server must deduplicate by message ID; with multiple producers, event sequencing must be clearly defined.

## 15. Ping/Pong, Close, and lifecycle

### 15.1. Ping/Pong protocol

~~~java
session.getBasicRemote().sendPing(
        ByteBuffer.wrap(new byte[] {1, 2, 3}));
~~~

WebSocket Ping/Pong control frames are limited to **125 bytes** of payload per RFC 6455. Do not use protocol Ping to carry large JSON business events.

Protocol-level Pong does not prove the client's business handler is working; it mainly shows the WebSocket stack still responds under prevailing conditions.

### 15.2. Closing WebSocket Session

~~~java
session.close(new CloseReason(
        CloseReason.CloseCodes.NORMAL_CLOSURE,
        "Normal shutdown"));
~~~

Common close codes:

| Code | Meaning |
|---|---|
| 1000 | Normal closure |
| 1001 | Going away |
| 1002 | Protocol error |
| 1003 | Unsupported data |
| 1009 | Message too big |
| 1011 | Server unexpected condition |

Do not send stack traces or sensitive data in close reasons. Close reasons have a length limit when UTF-8 encoded.

### 15.3. Cleanup after close

When `@OnClose` runs:

- Remove Session from registries.
- Clean up subscriptions and timers.
- Purge pending messages from the outbound queue.
- Cancel/update state of related callbacks/futures.
- Release per-session buffers.
- Record close reason category and required metrics.

`session.isOpen()` may return false after close; send calls can still fail even if `isOpen()` was previously true due to races. Handle failures rather than relying only on boolean checks.

### 15.4. Tomcat close timeouts

Tomcat 11 provides session user properties:

~~~text
org.apache.tomcat.websocket.SESSION_CLOSE_TIMEOUT
org.apache.tomcat.websocket.ABNORMAL_SESSION_CLOSE_SEND_TIMEOUT
~~~

Per the WebSocket How-To, their defaults are **30,000 ms** waiting for peer close and **50 ms** for writing an abnormal-close message, respectively. They are **not** idle timeouts or `AsyncRemote` send timeouts.

## 16. Security and authentication for WebSocket messages

### 16.1. Use wss and validate Origin

In production, use `wss://` to protect data in transit. Browsers can send `Origin` during handshake; enforce an appropriate origin allowlist/policy and valid authentication.

HTTP `fetch` CORS does not automatically become a policy blocking all WebSocket connections. Especially with cookie-based sessions, consider **Cross-Site WebSocket Hijacking** if an unfamiliar website opens a socket using cookies automatically sent by the browser.

### 16.2. Authentication at handshake, authorization on every message

Even after a connection is accepted, every business message must verify which actions the user/service is allowed to perform on which resources. Do not trust a `userId` sent by the client in JSON to grant permissions.

If the user logs out, roles are revoked, or the session expires, the application should close the WebSocket or stop accepting unauthorized messages, depending on the threat model.

### 16.3. Do not let untrusted input drive unbounded queues

Controls:

- Maximum text/binary message bytes.
- Rate limits per user/tenant/IP.
- Subscription creation rate limits.
- Work queue and outbound queue limits.
- Schema validation and quotas.
- Slow consumer policy.
- Auditing of event types and rejected actions.

### 16.4. Do not log raw payloads or tokens

Never put bearer tokens into the WebSocket URL query string; they can appear in access logs and monitoring. Never log full message bodies containing PII, session secrets, or financial data. Prefer logging message type, ID, authenticated principal, and length per policy.
## 17. WebSocket client in the browser

### 17.1. Sending and receiving with JavaScript

Standalone HTML example to test an endpoint deployed at `/shop/ws/async-echo` on localhost:

~~~html
<!doctype html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <title>WebSocket echo test</title>
</head>
<body>
  <button id="send">Send</button>
  <pre id="events"></pre>

  <script>
    const output = document.querySelector("#events");
    const log = (text) => {
      output.textContent += text + "\n";
    };

    const ws = new WebSocket(
      "ws://localhost:8080/shop/ws/async-echo"
    );

    ws.onopen = () => {
      log("connected");
    };

    ws.onmessage = (event) => {
      log("received: " + event.data);
    };

    ws.onerror = () => {
      log("transport error");
    };

    ws.onclose = (event) => {
      log("closed: " + event.code);
    };

    document.querySelector("#send").onclick = () => {
      if (ws.readyState !== WebSocket.OPEN) {
        log("connection is not open");
        return;
      }

      ws.send("hello from browser");
      log("message queued");
    };
  </script>
</body>
</html>
~~~

In the example, `ws.send(...)` **does not wait for Tomcat to receive or process**. The browser normally only puts the message into its outgoing buffer. For business confirmation, the client must receive a reply/ACK with a correlation ID.

Use `textContent` instead of `innerHTML` when displaying peer-sent data to avoid interpreting untrusted text as HTML. `ws://` is only appropriate for localhost/labs; public environments should use `wss://`.

### 17.2. Connection states

JavaScript WebSocket has:

| Value | Meaning |
|---|---|
| `WebSocket.CONNECTING` | Establishing connection |
| `WebSocket.OPEN` | Open; can send |
| `WebSocket.CLOSING` | Close handshake in progress |
| `WebSocket.CLOSED` | Closed or connection failed |

Only call `send` when `readyState === WebSocket.OPEN`, though state can still change immediately afterward. In production code, catch failures and manage retry/reconnect.

### 17.3. Receiving binary in the browser

~~~javascript
ws.binaryType = "arraybuffer";

ws.onmessage = (event) => {
  if (typeof event.data === "string") {
    // Text message.
    return;
  }

  if (event.data instanceof ArrayBuffer) {
    const bytes = new Uint8Array(event.data);
    // Validate size and format before parsing.
  }
};
~~~

Do not treat binary payloads as file operations or executable commands just because data came over an already-connected WebSocket. Format and usage permissions must still be validated.

### 17.4. bufferedAmount and browser-side slow consumer

~~~javascript
if (ws.readyState === WebSocket.OPEN &&
    ws.bufferedAmount < 128 * 1024) {
  ws.send(JSON.stringify({
    type: "telemetry",
    sequence: 42
  }));
} else {
  // Drop, coalesce, or retry per application policy.
}
~~~

`bufferedAmount` is only the number of bytes queued by the browser for sending that have not yet finished transmitting per the WebSocket API, not an accurate measure of whether the client/server finished business processing.

## 18. Java WebSocket client using the Jakarta API

### 18.1. ClientEndpoint

A Java program can use `WebSocketContainer` from a Jakarta WebSocket client implementation:

~~~java
package com.example.websocket;

import jakarta.websocket.ClientEndpoint;
import jakarta.websocket.OnMessage;
import jakarta.websocket.Session;

import java.util.concurrent.CountDownLatch;

@ClientEndpoint
public class EchoClient {

    final CountDownLatch received = new CountDownLatch(1);

    @OnMessage
    public void onText(String text) {
        System.out.println("client received: " + text);
        received.countDown();
    }
}
~~~

### 18.2. Opening, sending, and bounded waiting for reply

~~~java
package com.example.websocket;

import jakarta.websocket.ContainerProvider;
import jakarta.websocket.Session;
import jakarta.websocket.WebSocketContainer;

import java.net.URI;
import java.util.concurrent.TimeUnit;

public final class EchoClientMain {

    public static void main(String[] args) throws Exception {
        EchoClient endpoint = new EchoClient();

        WebSocketContainer container =
                ContainerProvider.getWebSocketContainer();

        try (Session session = container.connectToServer(
                endpoint,
                URI.create(
                    "ws://localhost:8080/shop/ws/basic-echo"))) {

            session.getBasicRemote().sendText("hello");

            boolean gotReply =
                    endpoint.received.await(3, TimeUnit.SECONDS);

            if (!gotReply) {
                throw new IllegalStateException(
                        "No application reply before timeout");
            }
        }
    }
}
~~~

The snippet separates two concerns: BasicRemote sends synchronously, and `CountDownLatch` awaits the **application reply**. These are two distinct completion points. A real application needs correlation IDs because replies may arrive in an unexpected order.

`ContainerProvider.getWebSocketContainer()` requires a WebSocket client implementation on the classpath, not just the compile API dependency. For clients connecting over `wss://`, TLS certificates and hostnames must be verified.

### 18.3. Client connection timeout differs from send timeout

Tomcat's WebSocket client has properties in `ClientEndpointConfig.userProperties` for connection-setup timeouts, such as `org.apache.tomcat.websocket.IO_TIMEOUT_MS`. This is not the send duration of a message after WebSocket has opened.

Do not conflate connect timeout, async-send timeout, idle timeout, and application ACK timeout into one single configuration.

## 19. Choosing Basic vs. Async by workload

### 19.1. Simple echo and request/reply

With few connections, small messages, and simple logic, `BasicRemote` is readable. You still need a blocking send timeout and `IOException` handling, especially when the peer closes.

### 19.2. Broadcasting to thousands of clients

Do not use a container callback thread to loop through a list of clients calling `BasicRemote.sendText` for each: a slow client can hold the thread and stall everyone else.

Async with a per-session serial sender and bounded queue is usually more suitable. Still, a 10 KiB broadcast to 10,000 connections carries significant network/buffer cost; measure CPU, heap, and egress.

### 19.3. Live dashboards or telemetry

If only the latest state is needed, you can **coalesce** or drop stale updates when the queue is full. Sending every sample with equal priority does not necessarily produce a better experience.

### 19.4. Chat, orders, and critical events

These cases may require:

- Message ID/sequence.
- Per-recipient authorization.
- Durable broker or database.
- Business acknowledgment.
- Idempotent handling.
- Replay/resume after reconnect.

Basic/Async only governs how bytes are transported; neither automatically provides exactly-once processing or restart recovery.

### 19.5. Selection table

| Scenario | Approach |
|---|---|
| Echo demo, short messages | Basic |
| Fan-out to many clients with varying speeds | Async + bounded per-session queue |
| Very large messages | Partial/streaming with quotas |
| Client sending too fast | Rate limits + bounded workers |
| Critical notifications | Async + durable event store/ACK |
| Dashboard prioritizing latest data | Coalesce updates |
| Business ordering requirements | Sequence IDs + ordered producer/queue |

## 20. Observing performance and errors

### 20.1. Essential metrics

| Metric | Question |
|---|---|
| Active WebSocket connections | How many connections are alive? |
| Accepted/rejected handshakes | Are there auth, Origin, or routing errors? |
| Messages received/sent | What is the message rate? |
| Bytes received/sent | Are bandwidth and payloads exceeding expectations? |
| Send completion latency | Are peers receiving slowly? |
| Async send failures/timeouts | How many write errors occur? |
| Outbound queue depth/bytes | Is backpressure happening? |
| Dropped/coalesced events | How much data is affected by overload policies? |
| Receive TOO_BIG violations | Are clients sending oversized payloads? |
| Close code distribution | Are connections closing normally, via protocol, or server failure? |
| Reconnect attempts | Are proxies, networks, or servers unstable? |
| Application ACK latency | How long does peer business processing actually take? |
| Heap/GC/thread pool utilization | Are Tomcat resources still safe? |

Never log raw text/binary payloads to gather metrics. Log appropriately pseudonymized session/client IDs, validated message ID and type, length, duration, and error category.

### 20.2. Do not use HTTP access logs to explain every error

If the opening handshake fails, you may see HTTP 401, 403, 400, 404, or a proxy error. Once the handshake succeeds, each WebSocket message does not create a new HTTP access log entry like a fresh HTTP request.

Combine handshake logs, close codes, WebSocket send callback errors, endpoint logs, and application ACK metrics.

### 20.3. Common errors

| Symptom | Likely cause | Resolution direction |
|---|---|---|
| `IllegalStateException` on send | Overlapping send operations on the same Session | One outbound owner/per-session serial queue |
| Basic send stuck | Slow consumer or congested network | Blocking timeout; avoid sending on critical threads |
| Async callback failed | Connection closed, timeout, or network error | Check `SendResult.getException()`, cleanup |
| `Future.get` timeout yet peer got the event | Only thread wait deadline expired | Distinguish get timeout from send timeout |
| `@OnMessage` not invoked | Wrong endpoint/URL, failed handshake, handler signature | Verify context path, handshake, and deployment |
| Large text closed with 1009 | Receive buffer insufficient | Cap payload, partial handler, or adjust buffer |
| Events in wrong business order | Producers/queues did not preserve commit order | Sequence IDs, ordered producer |
| Memory grows with slow clients | Unbounded outbound queues | Bounded queue, overflow policy |
| Threads spike during broadcast | Sequential/blocking Basic sends | Async + bounded executor |
| Corrupted binary data | Reusing ByteBuffer before completion | Snapshot/ownership |
| Client loses messages on reconnect | WebSocket does not replay | Durable event store, ACK, and resume cursor |
| Idle connection severed | Proxy/LB or Tomcat idle timeout | Heartbeats, read/write idle settings |
| Socket stays in singleton after close | Missing cleanup | `@OnClose` removes from registry/timers |
| Send succeeds yet client didn't process | Missing business ACK | Application ACK and idempotency |
| Browser connection rejected | Origin/auth/TLS/WSS config | Check handshake and security policy |
| Proxy returns 502 | Upstream does not support/route WebSocket | Check proxy timeouts and WebSocket config |

### 20.4. Check the handshake before debugging messages

With HTTP/1.1, status `101` shows the Upgrade succeeded, not that the endpoint can send/receive every message. `404` typically points to URL/context, `401/403` to auth/policy, `400` possibly to an invalid handshake, and `502/504` possibly to the reverse proxy.

After the handshake, rely on close codes, send errors, queue metrics, and application logs, not just HTTP status.

## 21. Lab exercises

### 21.1. Lab 1: Basic and Async echo

1. Deploy a WAR with `BasicEchoEndpoint` and `AsyncEchoEndpoint`.
2. Open the exact context-path URL from a test browser.
3. Send a short message, receive the echo, measure send completion.
4. Observe Basic waiting for write completion while Async reports later via callback.
5. Try sending multiple messages consecutively and observe when errors occur.
6. Do not conclude callback OK means the browser processed it.

### 21.2. Lab 2: Binary and fragmented messages

1. Add an endpoint receiving `ByteBuffer` and inspect `remaining()`.
2. Send small binary payloads, compare byte counts.
3. Construct a message larger than Tomcat's default receive buffer.
4. Observe the close code or error.
5. Switch to a partial handler or configure bounded buffers.
6. Use `BasicRemote.sendText(part, isLast)` to send one message in three parts and verify only **one logical message** arrives.

### 21.3. Lab 3: Concurrent sends

1. Have two workers send concurrently to the same Session.
2. Record actual errors/races/ordering; never assume parallel sends are safe.
3. Switch to one outbound owner/per-session queue.
4. Bound the queue by both event count and bytes.
5. Trigger overflow and observe the handling policy.
6. Close the connection while sends are pending and verify cleanup.

### 21.4. Lab 4: Slow clients and timeouts

1. Throttle the connection in staging/lab.
2. Measure Basic send latency and blocked thread count.
3. Set `BLOCKING_SEND_TIMEOUT` on the Session.
4. Set `AsyncRemote.setSendTimeout` separately.
5. Compare with `Future.get(timeout)`, proving they are not the same.
6. Monitor queue depth and handle the slow consumer.
7. Test both Tomcat and proxy/LB idle timeouts.

### 21.5. Lab 5: Business acknowledgment

1. Create events carrying message IDs.
2. Client sends ACK after completing processing.
3. Server verifies the ACK belongs to an authenticated client.
4. Simulate disconnects before and after ACK.
5. Design replay from a durable store.
6. Resend the same ID and demonstrate idempotent processing.

### 21.6. Lab completion criteria

Learners must distinguish **send completion, receive callback, and business ACK**, explain why concurrent sends fail, prove receive buffers and queues are bounded, interpret timeouts/close codes, and handle reconnects without duplicating critical events.

## 22. Production checklist

Before putting WebSocket into operation:

1. Matching WebSocket API and Tomcat runtime; avoid packaging conflicting APIs inside the WAR.
2. Correct `ws/wss` URLs, context paths, and proxy WebSocket support.
3. Appropriate TLS/hostname validation, Origin policy, and authentication.
4. Per-message/action/resource authorization, not just at handshake.
5. Schema validation and text/binary size limits.
6. Protect `@OnMessage` from blocking work and floods.
7. Per-user/tenant/client rate limits and connection quotas.
8. Choose Basic/Async according to real load characteristics.
9. Basic has an explicit timeout and is never used in long-blocking broadcast loops.
10. Async has callbacks/Futures monitored as needed.
11. Never call `Future.get` immediately in a callback to fake asynchronicity.
12. Distinguish send timeout, Future wait timeout, idle timeout, and proxy timeout.
13. One outbound sender/queue per Session when multiple producers send.
14. Queues are bounded by message count and bytes; overflow policy defined.
15. Never mutate `ByteBuffer` before async send completes.
16. Never interleave messages during fragmented sends.
17. Heartbeat/cleanup exists for dead or expired connections.
18. Clean up Session registries, timers, subscriptions, and pending work on close.
19. Critical business events have IDs, ACKs, retry/replay, and idempotency.
20. Metrics exist for connections, send latency, failures, queue depth, and close codes.
21. Load-tested with slow consumers, concurrent sends, reconnects, and server restarts.
22. Measured heap, threads, GC, network egress, and proxy connection limits.
23. Never log raw sensitive payloads, tokens, cookies, or credentials.
24. Have a rollback runbook when message protocols or deployments change.

## 23. Summary

**Synchronous** sending via `RemoteEndpoint.Basic` means the send call waits until writing to the connection completes per the WebSocket API. **Asynchronous** sending via `RemoteEndpoint.Async` returns early and reports the outcome via `Future` or `SendHandler`; callbacks may execute on a different thread. Neither **automatically guarantees the peer processed the content**, so critical systems require business ACKs, message IDs, durable replay, and idempotency.

**WebSocket receiving** on Tomcat happens through `@OnMessage` callbacks or `MessageHandler.Whole/Partial`. Whole-handlers may need to buffer an entire message, whereas partial/streaming lets you process incrementally under designed limits. Fragmented sends produce parts of **one message**, not multiple separate messages.

To operate at scale, choosing an API is only one step. The factors determining stability include **concurrent-send coordination, per-session bounded queues, backpressure, timeouts, lifecycle cleanup, authentication/authorization, and observability**. Design these conditions explicitly before scaling WebSocket to thousands of connections.

## References

- [Apache Tomcat 11.0.29 – WebSocket How-To](https://tomcat.apache.org/tomcat-11.0-doc/web-socket-howto.html): WebSocket deployment, blocking send timeout, read/write idle, close timeout, and buffer defaults.
- [Apache Tomcat 11 – RemoteEndpoint.Basic Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/jakarta/websocket/RemoteEndpoint.Basic.html): synchronous sends, partial sends, and writer/stream.
- [Apache Tomcat 11 – RemoteEndpoint.Async Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/jakarta/websocket/RemoteEndpoint.Async.html): Future, SendHandler, send timeout, and async sends.
- [Apache Tomcat 11 – Session Javadoc](https://tomcat.apache.org/tomcat-11.0-doc/websocketapi/jakarta/websocket/Session.html): remote endpoints, receive buffers, and Session lifecycle.
- [Jakarta WebSocket Specification](https://jakarta.ee/specifications/websocket/): Jakarta WebSocket standard, endpoints, message handlers, encoders/decoders.
- [RFC 6455 – The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455): frames, messages, fragmentation, Ping/Pong, and Close.
- [MDN – WebSocket Web API](https://developer.mozilla.org/en-US/docs/Web/API/WebSocket): JavaScript WebSocket, readyState, bufferedAmount, onmessage, and send.
