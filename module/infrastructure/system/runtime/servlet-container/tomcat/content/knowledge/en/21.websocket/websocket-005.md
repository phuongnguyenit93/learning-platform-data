# Message Size Limits and Buffers

WebSocket allows browsers and servers to exchange data bidirectionally over a long-lived connection. With Apache Tomcat, once an HTTP request is upgraded to WebSocket, a WebSocket `Session` can receive many text or binary messages without creating new HTTP requests. That very continuous transmission capability creates risk: one client sending an oversized message, many clients sending concurrently, or one client reading too slowly can pressure **heap, buffers, threads, CPU, bandwidth, and send queues** across the entire JVM.

To operate reliably, clearly distinguish **WebSocket frame**, **WebSocket message**, **implementation buffer**, **business limits**, and **backpressure**. HTTP Connector limits such as `Content-Length` or `maxPostSize` are **not** mechanisms for limiting WebSocket payloads after a connection has upgraded. This lesson covers how to design quotas, use the Jakarta WebSocket API in Tomcat, receive fragmented data without buffering everything in RAM, handle oversized messages, monitor, and test on staging.

## 1. Learning objectives

After this lesson, you should be able to:

1. Distinguish HTTP Upgrade, frame, message, fragmentation, and buffer.
2. Understand why a small message at the business level can still incur large memory costs at runtime.
3. Set defaults and configure per-`jakarta.websocket.Session` limits.
4. Know the protection scope of `@OnMessage(maxMessageSize = ...)`, whole-message handlers, and partial-message handlers.
5. Manually limit accumulated size when receiving fragmented/streaming messages.
6. Handle closing connections with an appropriate close code, especially `1009`.
7. Control outbound queues, slow clients, WebSocket compression, and concurrent connection counts.
8. Create tests and dashboards tracking memory, close reasons, throughput, and production errors.

The scope is Tomcat acting as a servlet container for Java applications. Syntax uses the `jakarta.websocket.*` namespace, appropriate for Tomcat versions based on the Jakarta WebSocket API. For Tomcat 9/Java EE WebSocket API, imports are typically `javax.websocket.*`; do not mix the two namespaces in the same application.

## 2. A WebSocket message is not synonymous with a WebSocket frame

WebSocket has a two-tier data structure:

- **Frame:** the transmission unit over the WebSocket protocol, containing opcode, metadata, and part of the payload. The first frame can declare it is not the final part.
- **Message:** the text or binary unit processed by the application. A message may reside in **one frame or multiple fragmented frames**.
- **Control frame:** ping, pong, and close; subject to separate protocol limits and rules, not a large application message.

```mermaid
flowchart LR
    W[WebSocket message: 180 KiB binary] --> F1[Frame 1: 64 KiB]
    W --> F2[Continuation frame 2: 64 KiB]
    W --> F3[Continuation frame 3: 52 KiB]
    F1 --> T[Tomcat WebSocket parser]
    F2 --> T
    F3 --> T
    T --> H[Application receives 1 logical message]
```

**Example:** an application allows at most 128 KiB per message. A client can send 10 frames, each smaller than 128 KiB, yet the total payload of **one message** exceeds the threshold. If you only check the size of individual frames, the system can still accept data exceeding the limit.

Conversely, multiple separate messages on the same connection do not need to be summed into one "giant message"; however, **rate limits, bandwidth, and per-connection/time memory budgets** are still needed.

## 3. Whole messages, partial messages, and streaming

Jakarta WebSocket allows processing data in multiple ways:

| Handling style | Illustrative API | Memory characteristics |
|---|---|---|
| Receive whole text | `@OnMessage void receive(String text)` | Runtime must provide the complete text content to the callback |
| Receive whole binary | `@OnMessage void receive(ByteBuffer data)` | May need a buffer large enough to hold the message |
| Receive partial text | `@OnMessage void receive(String part, boolean last)` | App can process incrementally instead of concatenating everything |
| Receive partial binary | `@OnMessage void receive(ByteBuffer part, boolean last)` | App can check quota and consume each chunk |
| Receive via Reader/InputStream | Streaming handlers if supported by runtime per API | Avoids materializing the whole message itself, but stream must be closed/consumed per lifecycle |

**Whole handlers** are convenient for chat or small commands, but unsuitable for payloads without clear bounds. **Partial/streaming handlers** support larger data incrementally, yet **do not automatically guarantee no OOM**: if the application concatenates Strings, writes into an unbounded `ByteArrayOutputStream`, or keeps all chunks in a list, the cost equals a whole message.

A safe limit must be enforced **on the total message across received parts**, while also capping temporary resource generation.

## 4. Types of limits to distinguish

| Limit | Meaning | Where typically enforced |
|---|---|---|
| Payload size per **frame** | Bytes within a single frame | WebSocket protocol parser/implementation |
| Payload size per **message** | Total content across frames of the same message | Endpoint/container quota and app logic |
| **Text message buffer** | Amount of text the runtime can buffer for processing | `Session`/`WebSocketContainer` |
| **Binary message buffer** | Amount of binary data the runtime can buffer | `Session`/`WebSocketContainer` |
| Messages/second | Prevents clients from sending too many small messages | App, gateway, quota logic |
| Total bytes/second or minute | Prevents bandwidth and CPU abuse | App/network policy |
| Connection count | Concurrent session quota | Tomcat, proxy, application, infrastructure |
| Outbound queue/in-flight bytes | Prevents slow clients from holding excessive queued data | Application send queue, remote endpoint policy |
| Size after **decompression** | Prevents small compressed messages inflating massively | Runtime/app quota and extension policy |

A variable named `maxMessageSize` in an application might represent **bytes**, whereas another API limits **character units** or buffer size. Always document units, data types, and check timing; never assume limits are equivalent.

## 5. Message receive lifecycle through Tomcat

```mermaid
sequenceDiagram
    participant C as Client
    participant P as Proxy / LB
    participant T as Tomcat WebSocket runtime
    participant A as Endpoint @OnMessage
    C->>P: wss://... handshake
    P->>T: Upgrade or corresponding protocol
    T-->>C: Establish WebSocket
    C->>T: Frame / continuation frames
    Note over T: Parse, validate protocol, apply supported buffers/limits
    T->>A: Whole message or partial chunks
    Note over A: Quota, validation, business processing
    A-->>C: Response / close if needed
```

When using HTTP/1.1, the WebSocket handshake usually goes through HTTP Upgrade with a `101 Switching Protocols` response. WebSocket over HTTP/2 uses a different mechanism per each proxy/Connector's support; do not assume every WebSocket always has a 101 response at every hop.

Once WebSocket is established, data frames are processed by the **WebSocket parser**, not Servlet POST HTTP body logic. Therefore, lowering `maxPostSize` from 2 MiB to 1 MiB **does not mean WebSocket messages are limited to 1 MiB**.

## 6. Define business quotas before configuring

Identify the message types the application actually needs:

| Example message type | Suggested lab quota | Rationale |
|---|---:|---|
| Heartbeat/command | 1–4 KiB | Payload is usually status or minimal metadata |
| Regular chat text | 16–64 KiB | Limit prevents giant chat messages |
| JSON event | 32–128 KiB | Balance event count and schema size |
| Binary telemetry | 64–256 KiB | May need streaming in small batches |
| Large files, images, video | Do not send arbitrarily huge single messages | Consider chunked HTTP upload/object storage |

These are merely **illustrative design values**, not Tomcat defaults or fixed prescriptions. Proper quotas depend on mobile clients, schema versions, connection counts, memory headroom, actual size distributions, and SLAs.

Specify clearly: “a JSON event up to 65,536 **UTF-8 bytes after decompression**,” rather than a vague statement like “text buffer equals 64 KB.”

## 7. Setting defaults via `ServerContainer`

With Jakarta WebSocket server, Tomcat exposes `ServerContainer` for the web application in the Servlet context. Default buffer sizes can be configured during initialization per supported APIs:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import jakarta.websocket.server.ServerContainer;

@WebListener
public final class WebSocketDefaults implements ServletContextListener {
    @Override
    public void contextInitialized(ServletContextEvent event) {
        Object candidate = event.getServletContext().getAttribute(
                "jakarta.websocket.server.ServerContainer");

        if (!(candidate instanceof ServerContainer container)) {
            throw new IllegalStateException("No Jakarta WebSocket ServerContainer");
        }

        container.setDefaultMaxTextMessageBufferSize(64 * 1024);
        container.setDefaultMaxBinaryMessageBufferSize(256 * 1024);
        container.setDefaultMaxSessionIdleTimeout(120_000L);
    }
}
```

In the example, buffer units are **the integers used by the API**, typically expressed as byte size for binary and text buffering length per implementation mechanics. Timeout `120_000L` is in **milliseconds**. Check Java language level: pattern matching in `instanceof` requires a compatible JDK; on older JDKs use a traditional cast.

Important notes:

- The chosen values are for illustration; never set production thresholds without measuring traffic.
- `ServerContainer` is retrieved from ServletContext after the container initializes WebSocket integration; configure it at a valid stage of application startup.
- If the application/framework already sets default or per-session limits, determine **precedence order**.
- Buffer APIs are **not the sole limiter** for all streaming styles, message counts, or outbound queues.
- If using Tomcat 9, the corresponding attribute/API namespace is typically `javax.websocket.server.ServerContainer`.

## 8. Per-session configuration in `@OnOpen`

When different policies are needed across endpoints or session types, limits can be set on each `Session`:

```java
import jakarta.websocket.OnOpen;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/events")
public class EventsEndpoint {
    @OnOpen
    public void onOpen(Session session) {
        session.setMaxTextMessageBufferSize(32 * 1024);
        session.setMaxBinaryMessageBufferSize(128 * 1024);
        session.setMaxIdleTimeout(60_000L);
        session.getAsyncRemote().setSendTimeout(10_000L);
    }
}
```

Distinguish each line:

- `setMaxTextMessageBufferSize`: limits the runtime's **text buffer** size for the session.
- `setMaxBinaryMessageBufferSize`: limits the **binary buffer**.
- `setMaxIdleTimeout`: inactivity duration before the session times out per container; not a message-size limit.
- `setSendTimeout` on AsyncRemote: limits asynchronous send duration if supported by runtime, not the number of queued bytes.

For some endpoints, whole-message handlers may reject content exceeding buffer capacity; for partial/streaming handlers, build an explicit **total message** limit. Never treat buffer configuration as a “firewall” guaranteed to block every abnormal payload.

## 9. Limiting via `@OnMessage(maxMessageSize)` annotation

Jakarta WebSocket has a `maxMessageSize` attribute for annotated handlers. Example endpoint receiving small JSON commands:

```java
import jakarta.websocket.OnMessage;
import jakarta.websocket.server.ServerEndpoint;

@ServerEndpoint("/commands")
public class CommandsEndpoint {
    private static final long MAX_MESSAGE_SIZE = 64L * 1024L;

    @OnMessage(maxMessageSize = MAX_MESSAGE_SIZE)
    public void onCommand(String json) {
        // Parse and validate JSON after runtime accepts the message.
        // Do not log full payloads and do not run heavy work on the I/O thread.
    }
}
```

Points to understand:

1. `maxMessageSize` is **handler** metadata; the container handles it per the API contract and handler style in use.
2. Actual rejection and close behavior may depend on the provider/Tomcat version, especially with partial/stream handler types.
3. Default buffer limits and `maxMessageSize` can be two distinct mechanisms. Test the full real path.
4. Do not rely on the annotation alone to limit **rate**, connection count, total daily data, JSON depth, or processing cost.
5. Continuous sending of large messages can still exhaust CPU/bandwidth even when each message is below the threshold.

For critical workloads, define **business-layer quotas**, use annotations/buffers as an additional control layer, and run negative tests.

## 10. Text: UTF-8 bytes differ from `String.length()`

WebSocket text transmits data in UTF-8, whereas Java `String.length()` returns the number of **UTF-16 code units**. They are not identical to bytes on the wire or user-perceived character count.

Example:

```java
import java.nio.charset.StandardCharsets;

String value = "Xin chào 🌏";

int utf16Units = value.length();
int utf8Bytes = value.getBytes(StandardCharsets.UTF_8).length;

System.out.println("UTF-16 units=" + utf16Units);
System.out.println("UTF-8 bytes=" + utf8Bytes);
```

Therefore:

- If the policy is **64 KiB UTF-8 bytes**, do not merely check `text.length() <= 65_536`.
- If the policy is **character count or UI length**, use dedicated criteria; code points also differ from user-visible grapheme clusters.
- Once a full `String` is received in a whole-message handler, the application **has already paid an allocation cost**. Checking afterward does not prevent all pre-callback allocations.
- If using partial text chunks and measuring bytes by re-encoding each chunk, define policy for Unicode characters that might span chunk boundaries; never equate `String.length()` with byte size.

Application-layer check example for a small message:

```java
private static final int MAX_UTF8_BYTES = 64 * 1024;

private boolean withinLimit(String text) {
    return text.getBytes(StandardCharsets.UTF_8).length <= MAX_UTF8_BYTES;
}
```

This snippet is convenient as an **extra check once you already have a String**, though it allocates a temporary byte array to count. Under high traffic, consider a bounded UTF-8 counter or appropriate streaming, and always maintain sensible container buffer limits.

## 11. Binary: limiting total bytes per message

For binary messages, `ByteBuffer.remaining()` gives the readable bytes in the current chunk. When using a partial handler, accumulate bytes across **parts belonging to the same logical message**, then reset on the final part.

Example endpoint processing chunks without buffering the whole message in RAM:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnMessage;
import jakarta.websocket.Session;
import jakarta.websocket.server.ServerEndpoint;
import java.io.IOException;
import java.nio.ByteBuffer;

@ServerEndpoint("/binary-stream")
public class BinaryStreamEndpoint {
    private static final long MAX_BYTES_PER_MESSAGE = 1024L * 1024L;
    private long receivedInCurrentMessage;

    @OnMessage
    public void onChunk(ByteBuffer chunk, boolean last, Session session)
            throws IOException {
        int chunkBytes = chunk.remaining();

        // Subtraction comparison avoids overflow when adding first.
        if (chunkBytes > MAX_BYTES_PER_MESSAGE - receivedInCurrentMessage) {
            receivedInCurrentMessage = 0L;
            session.close(new CloseReason(
                    CloseReason.CloseCodes.TOO_BIG,
                    "Binary message exceeds permitted size"));
            return;
        }

        receivedInCurrentMessage += chunkBytes;

        // Bounded processing: stream to controlled storage
        // or parse chunk. Never keep all chunks in a list.
        processChunk(chunk);

        if (last) {
            receivedInCurrentMessage = 0L;
        }
    }

    private void processChunk(ByteBuffer chunk) {
        // Placeholder illustrating processing site; implement with real I/O quotas.
    }

    @OnClose
    public void onClose(Session session, CloseReason reason) {
        receivedInCurrentMessage = 0L;
        // Clean up temporary files / resources if any.
    }
}
```

The illustrative snippet assumes one endpoint instance is bound per connection per standard deployment and message callbacks do not concurrently mutate this state. If using a `Configurator` that reuses endpoint instances, a custom executor, or non-standard concurrency, synchronize state **per session**, never via a global field.

**Do not turn `processChunk` into an unbounded data sink.** Writing temporary files requires disk quotas, per-user quotas, access permissions, checksums, disconnect cleanup, end-of-message transaction/commit, and abandoned-partial cleanup logic. A message smaller than the WebSocket limit can still be invalid at the business level.

## 12. Do not equate protocol fragments with application chunks

Fragmentation is a feature at the WebSocket **protocol** level. When the container invokes `@OnMessage(ByteBuffer part, boolean last)`, chunks are delivered to the app based on how the implementation dispatches messages; callback chunks do not necessarily align one-to-one with TCP segments or WebSocket frames sent by the client.

Therefore:

- Do not assume “each part is exactly 16 KiB” to calculate limits.
- Do not treat `last=true` as a separate message; it marks completion of the **message currently being received**.
- Do not reset the counter upon seeing a new chunk; reset after the message completes or is aborted/closed.
- Across consecutive messages, counters/temporary state must be cleanly reinitialized.
- For text messages, the parser must verify valid UTF-8; the app should not treat arbitrary byte sequences as text without proper decoding.

If the application needs business-level chunking (such as uploading a large file across **multiple WebSocket messages**), design an **application protocol** with upload ID, sequence number, total quota, checksum, timeout, and recovery mechanism. Do not rely on WebSocket fragmentation to build resume across connections.

## 13. Oversized messages: close code 1009

WebSocket Close frames carry a **status code** indicating the close reason. `1009` (“Message Too Big”) is usually appropriate when an endpoint receives a message exceeding capacity/quota.

Example of controlled session closing:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.Session;
import java.io.IOException;

public void rejectTooLarge(Session session) throws IOException {
    if (session.isOpen()) {
        session.close(new CloseReason(
                CloseReason.CloseCodes.TOO_BIG,
                "Message size limit exceeded"));
    }
}
```

Notes:

- `1009` expresses that the message exceeded limits; there is no guarantee the client always receives the close frame if the socket already errored or was severed by proxy/runtime.
- `1008` typically covers broader policy violations; pick a code reflecting the actual cause.
- `1006` is reserved for **reporting abnormal closure locally at client/runtime**, and must not be sent as a Close frame on the wire.
- Do not embed sensitive data, payload contents, or stack traces in the close reason; Close frames have size limits.
- Tomcat may terminate the connection itself before invoking application callbacks if buffer/protocol limits are exceeded; monitor `@OnError` and runtime logs.

Applications should agree on error codes **within the application protocol** if clients need to show detailed notices before closing, without pushing huge payloads or long responses into an already overloaded connection.

## 14. `@OnError`, `@OnClose`, and cleanup

When a connection errors or closes, per-session state must be released:

```java
import jakarta.websocket.CloseReason;
import jakarta.websocket.OnClose;
import jakarta.websocket.OnError;
import jakarta.websocket.Session;

@OnClose
public void onClose(Session session, CloseReason reason) {
    // Remove user → session mapping, cancel tasks, clean up buffers/temp files.
    // Record close code metric; do not log session tokens or payloads.
}

@OnError
public void onError(Session session, Throwable error) {
    // Log exception category and correlation ID sufficient for investigation.
    // Do not print full message contents.
}
```

The illustrative callbacks live inside the active endpoint class, not a standalone Java file. Depending on parser errors, network conditions, memory pressure, and close timing, callback order/count may vary. Critical cleanup must be **idempotent** so running it twice causes no errors.

A connection severed mid-partial-message can leave behind temp upload files, transactions, or unflushed buffers. Have TTL/quota cleanup outside callbacks to avoid garbage if the process crashes or callbacks do not run on fatal errors.

## 15. Input buffers differ from outbound queues

Message receive limits address the **client → server direction**. Another issue is **server → client**: Tomcat or the application produces messages faster than the client reads them. Asynchronous send calls can inflate queued data or create resource pressure.

```mermaid
flowchart LR
    P[Producer: 500 events/s] --> Q[Application send queue]
    Q --> R[WebSocket AsyncRemote]
    R --> C[Slow browser: 20 events/s]
    Q --> M[Memory growth if unbounded]
```

This is **backpressure**: production rate exceeds consumption rate.

Setting `setMaxTextMessageBufferSize` **does not limit the application's send queue** or queued `AsyncRemote.sendText` calls. Similarly, `setSendTimeout` helps terminate slow/broken sends per implementation policy, not act as a queue memory quota.

Broadcast or push notification systems must have strategies to drop slow clients, coalesce/drop events cleanly, cap in-flight bytes, and set timeouts.

## 16. Policies against slow clients

Four common strategies:

| Policy | Suitable for | Trade-off |
|---|---|---|
| Limit to **one pending send** per session | Simple telemetry where overlapping sends are forbidden | Drops/coalesces new events while busy |
| Queue bounded by message count and bytes | Messages requiring ordered delivery | Must handle full-queue condition and per-item sizing |
| Coalesce latest state | Current prices, progress, dashboards | Loses intermediate states |
| Close slow client per policy | Multi-client real-time feeds, preventing one client dragging down the server | Client must reconnect and recover state |

Example limiting to **one active asynchronous send** for droppable data (do not use for transactions requiring delivery guarantees):

```java
import jakarta.websocket.Session;
import java.util.concurrent.atomic.AtomicBoolean;

public final class LossyTelemetrySender {
    private final AtomicBoolean inFlight = new AtomicBoolean();

    public boolean trySend(Session session, String event) {
        if (!session.isOpen()) {
            return false;
        }
        if (!inFlight.compareAndSet(false, true)) {
            return false; // Event dropped per lossy policy.
        }

        try {
            session.getAsyncRemote().sendText(event, result -> {
                inFlight.set(false);
                if (!result.isOK()) {
                    // Record error metric; cleanup/close per appropriate lifecycle.
                }
            });
            return true;
        } catch (RuntimeException failure) {
            inFlight.set(false);
            throw failure;
        }
    }
}
```

**One `LossyTelemetrySender` instance must belong to one WebSocket session** if used this way. If shared globally, client A could inadvertently block client B. Where zero message loss is required, use a bounded queue and an appropriate persistent broker/ack/retry mechanism instead of dropping events.

## 17. Estimating memory budget by connection count

Setting huge buffers for every session can strain the heap when thousands of connections coexist. A rough estimation model:

```text
Potential memory ≈
    active_connections × per_connection_buffer_budget
  + total_outbound_queued_bytes
  + application_session_state
  + runtime/protocol/TLS overhead
```

Illustrative example:

- 10,000 open WebSocket connections.
- Each connection is **assumed** to hold on average 128 KiB of buffers/working state.
- That portion alone equals about 1.22 GiB, **before counting** Java objects, business app heap, outbound queues, TLS/IO, and GC overhead.

**This is not a guarantee that Tomcat pre-allocates the full max buffer per connection.** The runtime may allocate on demand, reuse, release, or hold various memory regions. Use profilers/heap dumps/JFR, active session counts, and real load tests to calibrate the budget.

The goal is picking a **buffer size × connection count** pair small enough that the system retains headroom even when many clients send simultaneously.

## 18. Compression and the “small on wire, huge when decompressed” risk

WebSocket can use extensions such as `permessage-deflate` to compress data. A small payload on the wire can decompress into vastly larger data, increasing CPU and memory usage.

Example of what to distinguish:

| Size | Meaning |
|---|---|
| 5 KiB compressed bytes | Network size of payload after compression |
| 500 KiB uncompressed content | Data needing decoding/processing after decompression |
| 1 MiB parsed JSON objects | Object-graph memory cost can exceed text size |

A limit placed at the proxy solely on compressed bytes may **not match** the uncompressed message limit at the application. Depending on Tomcat/extension version, decompression and buffering can happen before `@OnMessage`.

Defensive measures:

1. Enable compression only when there is a measurable benefit for the workload.
2. Cap **decompressed** payloads per WebSocket implementation and app logic capabilities.
3. Apply CPU/processing-time quotas, concurrent message limits, and heap headroom.
4. Test highly compressible payloads on staging, never using destructive traffic.
5. For deep JSON schemas, limit nesting depth/structure during parsing, not just total bytes.
6. Evaluate compression side-channel data leakage risk in messages mixing secrets with attacker-controlled data per your threat model.

If the extension is unnecessary, disable negotiation via appropriate endpoint/server configuration after testing client compatibility and Tomcat version behavior.

## 19. CPU and JSON depth are also a form of “size”

A 40 KiB JSON message can contain deeply nested structures, large arrays, or data causing high parse/validation cost. Conversely, a small binary message may trigger expensive business-layer decompression/decoding.

Design rules:

- Limit both **byte count** and post-parse **depth/complexity**.
- Allow only defined message types/schemas; reject invalid payloads early.
- Apply authentication/authorization to requested actions, not just handshake protection.
- Set quotas per user/tenant, connection, and time window.
- Avoid long blocking operations directly on I/O threads.
- Never allocate arrays based on unvalidated client-supplied lengths or counts.
- For large data transfer commands, return a job ID over WebSocket and perform uploads/downloads over quota-enforced HTTP/object storage.

A 1 MiB WebSocket limit does not guarantee a 1 MiB JSON payload is cheap to process.

## 20. HTTP Connector parameters do not replace WebSocket quotas

Tomcat has familiar HTTP attributes, but their scopes differ:

| Configuration | Proper scope | Must not be mistaken for |
|---|---|---|
| `maxHttpRequestHeaderSize` | HTTP header size, including handshake request | Max WebSocket message |
| `maxPostSize` | Limit with specific semantics when Tomcat parses form parameters | Limit on all WebSocket messages |
| `maxSwallowSize` | How Tomcat handles certain remaining HTTP body cases | Frame limit after Upgrade |
| `connectionTimeout` | Certain HTTP Connector wait states | Timeout rule for individual WebSocket messages |
| `maxConnections` | Connection acceptance capacity at Connector | Per-session message byte quota |
| `maxThreads` | Processing threads per Executor/Connector config | Backpressure and per-WebSocket-session buffers |

WebSocket shares system resources with the Connector/Tomcat, yet **once the protocol upgrades**, message framing is no longer an HTTP POST body. Use proper WebSocket APIs and app policies to bound payloads.

Tomcat may expose implementation-specific properties for buffers/timeouts and WebSocket extensions; property names/defaults can change across branches. Never copy a property from another Tomcat version's documentation without verifying via API, logs, and actual tests.

## 21. Reverse proxy and load balancer: limits at which hop?

A typical production topology is:

```mermaid
flowchart LR
    B[Browser wss://] --> E[CDN / Nginx TLS termination]
    E -->|HTTP Upgrade / upstream WS| T[Tomcat WebSocket]
    T --> A[Endpoint /ws]
```

Points to clarify:

- Proxies can limit the **HTTP Upgrade request size** and headers.
- Once the WebSocket tunnel is established over HTTP/1.1, Nginx's `client_max_body_size` is **not** a reliable per-WebSocket-message quota.
- Proxies can impose tunnel idle/read/write timeouts and total connection caps.
- Some gateways/WAFs support dedicated WebSocket message/frame quotas; verify real semantics and backend compatibility.
- If the backend also uses TLS, protect the proxy–Tomcat link per topology.
- When scaling multiple Tomcat nodes, design routing/stickiness or pub/sub for connection state and broadcasting.

Nginx example supporting HTTP/1.1 Upgrade, with `map` declared in the `http` context:

```nginx
map $http_upgrade $connection_upgrade {
    default upgrade;
    ''      close;
}

upstream tomcat_ws {
    server 127.0.0.1:8080;
}

server {
    listen 443 ssl;
    server_name ws.example.com;
    ssl_certificate     /etc/nginx/tls/fullchain.pem;
    ssl_certificate_key /etc/nginx/tls/privatekey.pem;

    location /ws/ {
        proxy_pass http://tomcat_ws;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection $connection_upgrade;
        proxy_set_header Host ws.example.com;
        proxy_read_timeout 75s;
    }
}
```

This illustrates a proxy and backend on the same host. Do not use loopback when the proxy and Tomcat are on separate machines. Additionally, configure trusted `X-Forwarded-*`, Origin policy, authentication, TLS, timeouts, connection limits, and application streaming settings. `proxy_read_timeout` **does not limit message size**; it governs waiting for upstream data on the connection.

## 22. Idle timeouts, ping/pong, and long-lived connections

WebSocket maintains long-lived connections, so timeouts are part of the resource budget:

- `Session.setMaxIdleTimeout(long)`: container inactivity duration; value in **milliseconds**.
- Ping/Pong: control frames to check liveness and keep connections alive per design.
- Proxy idle timeout: can close the tunnel if no data arrives within a configured window.
- Client reconnect: can trigger connection storms if many clients reconnect simultaneously without backoff.

For example, if an app uses a 30-second heartbeat, appropriate app/proxy idle timeouts may need to exceed the heartbeat period plus network latency. Do not assume one fixed formula fits every topology.

Too small a timeout causes spurious disconnects; too large a timeout retains inactive connections/queues and raises memory consumption. Test on real mobile networks, browser sleep/wake, failovers, and load balancers.

## 23. Blocking small-message flood abuse

A 64 KiB/message cap will not protect the server if a client sends **10,000 1 KiB messages per second**. Also add:

1. Per-connection message rate limit (e.g., token bucket).
2. Total inbound bytes over a time window.
3. Per-user/tenant quota across connections.
4. Per-user/IP connection limits per threat model, avoiding locking out many users behind NAT.
5. Parsing timeouts and concurrent processing limits.
6. Bounded work queues, thread pools, and database connection pools.
7. Application-protocol error responses and closing connections on severe violations.

Do not equate connection count with unique users: one user can open many tabs and WebSockets; one NAT IP can mask many legitimate users.

If reliable event delivery is required, use a message broker/ack/durable queue rather than just growing outbound buffers when clients fall behind.

## 24. Production observability

Useful metrics by endpoint, version, and node:

| Metric | Purpose |
|---|---|
| Active WebSocket connections | Control connection quotas and load trends |
| Incoming messages/sec, bytes/sec | Detect traffic spikes |
| Message size p50/p95/p99 and histogram | Choose thresholds based on data |
| Rejected/closed-too-big count, close code `1009` | Detect payloads exceeding quota |
| Invalid payload / schema failure count | Separate protocol errors from business errors |
| Outbound queued messages/bytes | Alert on slow clients and OOM risk |
| Async send latency and timeouts | Assess backpressure |
| WebSocket error count by cause | Detect parser/IO/implementation errors |
| Heap, Metaspace, direct memory, and GC | Observe JVM pressure |
| Active connections per node | LB distribution and detecting imbalanced nodes |

Never use WebSocket session IDs or user IDs as unbounded-cardinality metric labels. Never log raw payloads, session cookies, bearer tokens, personal data, or access keys.

A WebSocket `1009` recorded by the runtime may never have entered `@OnMessage`; correlate container logs, application events, and reverse proxy logs by correlation ID to investigate the right layer.

## 25. Symptom and resolution table

| Symptom | Possible cause | Check |
|---|---|---|
| Client closed when sending large message | Exceeded buffer, annotation limit, or app quota | Close code `1009`, Tomcat logs, post-decode size |
| Each frame is small yet message fails | Total message across fragments exceeded limit | Total bytes of one logical message |
| Sending text with emoji rejected unexpectedly | Confusing UTF-16 units with UTF-8 bytes or other parser limit | Policy units and Unicode structure |
| Heap grows when uploading over WebSocket | Whole handler or app buffering all chunks | Heap histogram, allocations, partial handler |
| Heap grows despite small inbound messages | Unbounded outbound queue, slow clients | Queue bytes, send latency, websocket connections |
| Fails only when compression enabled | Decompressed size or CPU pressure | Negotiated extensions and inflate ratio |
| Proxy returns 413 before WebSocket opens | HTTP handshake/request blocked at proxy | HTTP request, headers/body, not yet WS data |
| Proxy closes after 60 seconds | Idle/read timeout differs from heartbeat | Proxy timeout, Ping/Pong, network path |
| User A overloads a node | Per-connection quota without per-user/tenant quota | Number of tabs, per-principal traffic |
| `@OnMessage` never called | Parser or buffer rejected prior to callback | `@OnError`, close reason, and Tomcat logs |
| Binary stream leaves temp files after disconnect | Cleanup missed, process crash | TTL cleanup, temp quota, and ownership |
| Errors after upgrading Tomcat version | Defaults/protocol properties/implementation changed | Release notes and regression suite |

Never diagnose solely from a “WebSocket disconnected” message. Determine the message being sent, close code, HTTP Upgrade status, receiving node, proxy timeout, and resource pressure at that timestamp.

## 26. Lab 1: testing message-size thresholds

Set up a dedicated staging application, e.g., `wss://staging.example.internal/ws/commands`, with `@OnMessage(maxMessageSize = 64L * 1024L)` and appropriately configured text buffers.

Steps:

1. Establish a valid WebSocket connection and verify the handshake succeeds.
2. Send a very small text payload (1 KiB) and confirm the endpoint processes it.
3. Gradually increase near the defined threshold; record data type, UTF-8 bytes, and response.
4. Send a payload just above the threshold **on resource-capped staging**, and verify the close code/error reported by the runtime.
5. Repeat with multi-byte Unicode characters to verify byte/character units.
6. Send the same total message across multiple fragments using a fragmentation-capable client/test harness; verify the total limit is enforced.
7. Check application and Tomcat logs, active connection count, and heap.
8. Ensure no raw payloads/session tokens are logged.
9. Tune thresholds and re-run tests for any Tomcat/WebSocket implementation change.

Browser JavaScript example strictly for a test endpoint:

```javascript
const socket = new WebSocket("wss://staging.example.internal/ws/commands");

socket.addEventListener("open", () => {
  socket.send("x".repeat(1024)); // Small, controlled lab payload.
});

socket.addEventListener("close", event => {
  console.log("close code", event.code);
  console.log("clean closure", event.wasClean);
});
```

Browser APIs do not let you directly control WebSocket frame fragmentation. To test fragmentation, use a client/test harness that allows frame-level control in an authorized lab environment. Never run stress tests or malformed traffic against production.

## 27. Lab 2: testing slow clients and outbound backpressure

Objective: prove inbound buffer limits **do not prevent** memory growth when sending lots of data to slow clients.

1. Create a staging endpoint emitting telemetry at a small, controllably scalable rate.
2. Measure send latency, in-flight messages, queue bytes, and heap with normal-reading clients.
3. Simulate a slow client in a lab network; **never** target real systems.
4. Observe outbound queue length if the code enqueues every event.
5. Add a bounded queue policy or single in-flight send for droppable data.
6. When full, apply intentional drop/coalesce/close per business rules.
7. Re-measure memory, GC, and latency; verify they no longer grow continuously.
8. For guaranteed-delivery data, replace unbounded queues with an appropriate durable broker/ack/reconnect protocol.

Tests must enforce concurrency limits, duration caps, and traffic bounds. If a node hits alert thresholds, stop the test and verify connection cleanup.

## 28. Production rollout workflow for limits

A limit-change workflow should include:

1. **Traffic survey:** measure text/binary message size distributions, connection counts, and outbound queues.
2. **Endpoint classification:** chat, notifications, telemetry, and uploads do not necessarily share quotas.
3. **Metric selection:** post-decode bytes, text length, message count/rate, in-flight bytes, and heap budget.
4. **Policy definition:** per-message limit, per-connection rate, user quota, timeout, close code/error contract.
5. **Tomcat/API configuration:** default buffers and per-session/handler limits at the right lifecycle phase.
6. **App-level checks:** quotas for partial/streaming, schema validation, and total work bytes.
7. **Staging tests:** boundary payloads, Unicode, binary fragmentation, compression, slow consumers.
8. **Proxy tests:** WSS Upgrade, idle timeouts, and connection routing via load balancer.
9. **Node-by-node rollout:** monitor 1009 closes, client errors, heap, send latency, and reconnect rates.
10. **Rollback and communication:** if legitimate clients are blocked, adjust policies via safe release; avoid opening unlimited caps as a quick fix.

If there is a breaking change (e.g., older clients used to send 5 MiB JSON), upgrade client protocols or provide a quota-enforced upload endpoint rather than permitting unbounded payloads indefinitely.

## 29. Production checklist

- [ ] Every endpoint clearly defines maximum message size, measurement units, and rejection behavior.
- [ ] Frame/fragment is distinguished from logical message; limits do not check only single chunks.
- [ ] Text UTF-8 bytes and Java `String.length()` are not treated as identical units.
- [ ] `ServerContainer` default buffers fit the workload type and Tomcat version.
- [ ] Session or `@OnMessage(maxMessageSize)` is configured where supported.
- [ ] Partial/stream handlers **sum total** message bytes and clean up on abnormal events.
- [ ] No unbounded growth of Strings/ByteBuffers/arrays/temp files when processing messages.
- [ ] Oversized messages are handled with an appropriate close reason, usually `1009`.
- [ ] Inbound rate/byte limits exist per connection and user/tenant, not just size/message.
- [ ] Outbound bounded queues, timeouts, and slow-client/backpressure policies are in place.
- [ ] Compression/`permessage-deflate` is evaluated for inflate ratio, CPU, and heap.
- [ ] JSON/parsers enforce quotas on nesting, complexity, and object counts.
- [ ] Proxy/WebSocket tunnels do not mistake `client_max_body_size` for a message limit.
- [ ] Tested WebSocket Upgrade, `wss://`, heartbeats, and proxy idle timeouts.
- [ ] Monitoring tracks connection count, message-size histograms, `1009`, send errors, and queue bytes.
- [ ] Staging tests cover boundaries, Unicode, fragmentation, compression, and slow consumers.
- [ ] Logs contain no raw payloads, cookies, access tokens, or secrets.
- [ ] Have a rollback runbook and verify after every Tomcat/Java/runtime upgrade.

## 30. Self-check questions

1. How do a WebSocket frame and a message differ? Why can a message exceed the limit even if each frame is small?
2. How does a whole-message handler create memory pressure differently from a partial-message handler?
3. Does `Session.setMaxTextMessageBufferSize` automatically protect all inbound/outbound limits?
4. At which phase should `ServerContainer.setDefaultMaxBinaryMessageBufferSize` be called?
5. What scenario does `@OnMessage(maxMessageSize)` address, and why are business quotas still needed?
6. Is `String.length()` the UTF-8 byte count of a text message?
7. For partial binary messages, when should bytes be summed and the counter reset?
8. What does close code `1009` mean? Why must `1006` not be sent on the wire?
9. Why can a slow client cause OOM even without sending oversized inbound messages?
10. How does `AsyncRemote.setSendTimeout` differ from an outbound queue-size limit?
11. Why does a small compressed payload not equate to low memory cost after decompression?
12. Why do `maxPostSize` and `client_max_body_size` not cap WebSocket messages after Upgrade?
13. Which metrics should be measured when scaling WebSocket connections to many thousands?
14. When should large file uploads move from WebSocket to HTTP/object storage?
15. Design a lab testing large messages/fragmentation and backpressure without impacting production.

## 31. Conclusion

In Tomcat, limiting WebSocket cannot be reduced to a single `bufferSize` parameter. A **message** can span multiple **frames**, and apps can receive **whole**, **partial**, or **streaming** data. Therefore you must combine default buffers, handler limits, total per-message quotas, rate limits, connection caps, and slow-client handling. Distinguish UTF-8 bytes, post-decompression data, Java object costs, and outbound queues. HTTP limits like `maxPostSize` do not replace WebSocket quotas after handshake. With monitoring, close code `1009`, bounded queues, cleanup, staging tests, and controlled rollouts, WebSocket systems on Tomcat achieve explicit resource boundaries and greater resilience as production traffic scales.
