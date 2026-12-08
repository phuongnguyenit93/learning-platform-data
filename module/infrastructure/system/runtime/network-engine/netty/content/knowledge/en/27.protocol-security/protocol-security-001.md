# Threat Modeling at the Network Data Ingestion Boundary in Netty

## 1. Why Must the Network Boundary Be Treated as Untrusted Data?

In the `RUNTIME_NETWORK_ENGINE_NETTY` module, learners build asynchronous clients/servers using Netty, understanding `EventLoop`, `Channel`, pipeline handlers, TCP/UDP codecs, `ByteBuf` management, reference counting, backpressure, TLS, and testing with `EmbeddedChannel`. A server can work properly with legitimate clients yet still be attacked right when receiving bytes from the socket: before any business logic has a chance to inspect the data.

For example, a normal TCP client sends a 200-byte frame under a fixed-length protocol; an attacker can send a header declaring a 2 GiB frame, send one byte very slowly, send millions of empty frames, craft deeply nested JSON data, or send plaintext HTTP to a TLS port. If the program reads data and allocates/parses under the assumption that "the client certainly follows the protocol", an attacker can exhaust memory, stall the `EventLoop`, or reach an unprotected code path.

A **threat model** is a systematic way to describe: which assets we want to protect, who can interact with the system, which trust boundaries data crosses, what can go wrong, where risks lie, and how to control/test them.

In this lesson, the **network data ingestion boundary** spans everything from when a public endpoint receives TCP/UDP bytes or HTTP/WebSocket requests until the application recognizes a structured message that has been properly authenticated/authorized and is permitted to enter business processing.

After this lesson, you can:

- Draw data flows and mark trust boundaries for a Netty server.
- List assets, actors, attacker capabilities, and concrete misuse scenarios.
- Use STRIDE combined with resource-exhaustion analysis to prioritize threats.
- Place controls **before** decoding/parsing or allocating large amounts of memory.
- Design pipelines with frame limits, timeouts, quotas, TLS, authentication, load control, and `ByteBuf` cleanup.
- Test fragmented inputs, malformed frames, abnormal rates, TLS failures, and memory leaks using `EmbeddedChannel` combined with integration tests.

## 2. Defining Scope and Model Assumptions

A useful threat model always states the **protection scope** clearly rather than offering a generic list of attacks.

### 2.1. Example System

Consider a Netty server serving two types of clients:

1. **TCP with TLS**: clients send length-prefixed binary messages; the server decrypts, authenticates sessions, and handles read/write state commands.
2. **HTTPS/WSS**: browsers connect over TLS, perform a WebSocket Upgrade, send JSON events, and receive real-time responses.

Some clients may send data from the public network; a load balancer or reverse proxy may sit in front of Netty. The server calls an authentication service, database, and broker; results are returned over the corresponding channels.

```mermaid
flowchart LR
    A["Client / Attacker<br/>Untrusted network"] --> B["LB / reverse proxy<br/>(if present)"]
    B --> C["TCP/UDP Socket<br/>Netty Channel"]
    C --> D["TLS / transport guard"]
    D --> E["Framing, codec,<br/>message limits"]
    E --> F["Validation + authn"]
    F --> G["Authorization +<br/>business handler"]
    G --> H["DB / broker / API"]
    G --> I["Outbound response<br/>backpressure"]
    I --> A
```

The diagram shows the logical flow. When a proxy terminates TLS, the **TLS boundary sits at the proxy**, not at the backend; between proxy and backend there must be dedicated network/TLS/authentication policies. If the proxy passes TLS end-to-end unchanged, the Netty backend must still place `SslHandler` before application codecs.

### 2.2. Assets to Protect

| Asset | Consequence If Compromised |
| --- | --- |
| Availability of `EventLoop`, worker pools, and sockets | Legitimate clients disconnect, latency spikes, or outage |
| Heap, direct memory, TLS buffers, `ByteBuf` | Out-of-memory, memory leaks, GC pressure |
| CPU for TLS, framing, JSON parsing, decompression | Starvation, CPU saturation, cascading timeouts |
| TLS private keys, tokens, sessions, and user data | Confidentiality loss, identity spoofing |
| Integrity of commands and business state | Corrupted data writes, unauthorized operations executed |
| Load limits of dependent databases/brokers/APIs | Cascading failure when invalid requests still hit downstream |
| Logs and telemetry | Loss of forensic capability, log injection, sensitive data leaks |

### 2.3. Actors and Assumed Capabilities

An attacker from the Internet can:

- Open/close many connections, control send timing, fragment bytes, send zero bytes for long periods, or send large bursts.
- Craft arbitrary headers, length fields, bodies, frames, JSON/CBOR/Protobuf fields, and WebSocket control data.
- Attempt to send out-of-protocol messages, replayed messages, out-of-order messages, expired messages, or over-limit messages.
- Measure response timings and continuously send failing requests.
- Spoof certain application-layer fields such as `Origin`, `X-Forwarded-For`, or session IDs if unprotected.

Do not assume the attacker possesses the server private key, admin privileges, or database access. If a scenario involves a logged-in client that has been compromised, add the **authenticated but malicious client** actor: TLS and login do not make a client's payload safe.

### 2.4. Trust Boundaries

```text
UNTRUSTED NETWORK BYTES
  → TLS authenticated transport?  (does not imply client is authenticated)
  → valid protocol frame?         (structural validity only)
  → valid application message?    (basic syntax/semantics only)
  → authenticated identity?       (who is sending?)
  → authorized operation?         (what are they allowed to do?)
  → accepted for business work?   (quota/capacity available?)
  → business side effects
```

**Do not collapse these milestones together.** A valid server certificate tells the client which server it is talking to, yet **does not automatically authenticate the client user**. A valid JSON frame does not mean the command is permitted to run. Even an authenticated session does not allow sending unlimited data.

## 3. Analysis Using STRIDE and Resource-Exhaustion Threats

STRIDE is a structured prompt for asking "what can go wrong" at each component/data flow:

| Category | Scenario at Netty Boundary | Required Controls and Evidence |
| --- | --- | --- |
| **Spoofing** | Spoofing session/token, trusting IP in untrusted headers, spoofing UDP source address | TLS endpoint validation, mTLS when needed, authn, trust proxy headers only from permitted sources |
| **Tampering** | Payload modified in transit, malformed frames, data interpreted differently across proxies | TLS, single-rule parsers, thorough validation, end-to-end tests |
| **Repudiation** | Cannot determine who sent a command, log line injection, or missing request ID | Minimal audit events, trustworthy trace IDs, log escaping/redaction |
| **Information disclosure** | Returning stack traces, sending detailed certificate/token errors, accidentally echoing secrets | Stable error responses, minimal public details, telemetry/log protection |
| **Denial of service** | Oversized frames, slowloris, overly deep JSON, connection floods, CPU-heavy decoding, retry storms | Byte/time/concurrency/rate limits, bounded queues, overload policies |
| **Elevation of privilege** | Using routes/message types without permission checks, treating TLS connections as admin clients | Per-command authentication + authorization, isolated session state |

In network services, **DoS also needs to be broken down by resource**: memory, CPU, file descriptors, threads, TLS handshakes, inbound parsers, outbound buffers, connection pools, and dependencies. The same payload can cost very little on the attacker's side while costing far more on the server.

### 3.1. Template for Recording a Threat

Example:

| Field | Content |
| --- | --- |
| ID | `NET-IN-01` |
| Entry point | TCP port receiving length-prefixed frames |
| Asset | Direct memory and EventLoop availability |
| Attacker controls | 4-byte length header, body send rate, Channel count |
| Behavior | Declares a huge length and then stops sending body |
| Impact | Retains parse/connection state; can trigger allocations or CPU/memory cost depending on implementation |
| Controls | `LengthFieldBasedFrameDecoder` with maxFrameLength, frame assembly deadline, connection quota |
| Testing | Header above max; incomplete fragments; 1,000 concurrent connections |
| Residual risk | Bursts across multiple connections below per-quota caps, timing drift due to EventLoop lag |

This is a reviewable document. Threat modeling does not end when the diagram is drawn; it should produce **testable requirements** and be updated whenever a protocol, encoder, proxy, or business path is added.

## 4. Identifying Entry Points in Netty

`channelRead()` is not the only input path:

- `Bootstrap` / `ServerBootstrap` accepts Channels and configures socket options.
- TLS handler reads TLS records, performs handshakes, certificate validation, and alerts.
- `ByteToMessageDecoder`/`MessageToMessageDecoder` constructs frames from bytes.
- HTTP decoders, WebSocket protocol handlers, and aggregators process their own syntax.
- `IdleStateEvent`, close/reset, user events, and scheduled tasks affect lifecycle.
- Proxy metadata, peer info, credentials, and application headers can alter auth/routing decisions.
- UDP datagrams carry packet source addresses that do not guarantee trustworthy origin without proper authentication.
- Async results returning from workers/downstream to the `EventLoop` may carry data controlled by an external source.

A pipeline diagram clarifies the right order:

```text
TCP bytes
  -> [SslHandler if TLS]
  -> [Frame length / HTTP decoder / WS frame decoder]
  -> [Size + syntax guard]
  -> [Authentication/session gate]
  -> [Authorization + per-identity quota]
  -> [Business handler and downstream limits]

Outbound:
  Business response -> encoder -> TLS -> ChannelOutboundBuffer -> socket
```

With TLS, `SslHandler` must decrypt before application decoders see plaintext. If a business handler is placed before `SslHandler` on the inbound path, it may receive raw TLS records or bypass intended controls. **Handler ordering is part of the threat model**, not merely a code organization choice.

## 5. Framing: Only Trust a Message After Valid Boundaries Are Established

TCP is a **byte stream**, not a message stream. A single `channelRead` may contain half a frame, multiple frames, or the tail of a previous frame plus the start of the next. Never assume "each received `ByteBuf` is one JSON request".

Example protocol with a 4-byte unsigned length header in network byte order followed by payload:

```text
+----------------------+---------------------------+
| Length: 4 bytes      | Payload: length bytes     |
+----------------------+---------------------------+
  00 00 00 04            50 49 4e 47  ("PING")
```

Risks:

1. **Excessive length:** parser allocates a buffer using an attacker-chosen value.
2. **Negative/overflowing length:** unsafe casting or length addition produces wrong sizes.
3. **Truncated frame:** attacker claims a body exists but does not send enough bytes.
4. **Overlapping/misaligned frames:** hand-rolled parsers may misread body segments or reuse bytes.
5. **Many tiny frames:** per-message processing overhead outweighs the bytes sent.

To handle the basic case, use a decoder with a frame limit:

```java
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;

// Length header: 4 bytes, big-endian; keep payload, strip 4 header bytes.
// maxFrameLength includes the length header itself (4 bytes).
LengthFieldBasedFrameDecoder frameDecoder =
        new LengthFieldBasedFrameDecoder(
                16 * 1024, // maxFrameLength: 16 KiB including 4-byte header
                0,         // lengthFieldOffset
                4,         // lengthFieldLength
                0,         // lengthAdjustment
                4,         // initialBytesToStrip
                true);     // failFast on frames exceeding threshold
```

With this setup, the effective maximum payload is about **16 KiB minus 4 header bytes**. Setting `failFast=true` makes the decoder report an oversized error immediately upon recognizing the declared size exceeds the limit rather than waiting for the entire payload.

**Never take the upper bound from a client-supplied field.** Limits must be configured server-side per protocol and real requirements. Even when the decoder catches oversized frames early, the server still needs a policy to close the Channel on error instead of keeping an unbounded stream of malicious data open.

### 5.1. Max Frame Length Alone Does Not Stop Slowloris

An attacker can still send a header declaring 100 bytes and then send one byte every few seconds, holding the Channel open for a long time with an incomplete frame. A `ReadTimeoutHandler` only tracks intervals with **no read data**, so a trickling attacker can evade the idle timeout.

Combine additional controls:

- **Absolute deadline per frame**: from the first byte of the frame until frame completion, capped at a policy duration.
- **Reasonable minimum throughput** after warmup, with exceptions for legitimately slow networks.
- **Cap on connections with incomplete handshakes/frames**, with per-source and node-wide quotas.
- **Message rate limits**, especially for empty or very small frames.

Measuring an absolute deadline may require a custom decoder or a handler tracking frame assembly state; do not claim `IdleStateHandler` solves every type of slowloris by itself.

## 6. Risks Remain in Payload Content After Framing

A message within size bounds is not automatically safe to parse:

| Data Format | Attack Vector | Control |
| --- | --- | --- |
| UTF-8 | Invalid byte sequences, overlong encodings, odd Unicode causing two sides to compare differently | Charset decoder reporting errors, canonicalization defined in protocol |
| JSON | Very deep nesting, many fields, huge strings, huge numbers, duplicate keys | Max depth/field count/string length, strict parser, duplicate-key policy |
| Protobuf/CBOR | Repeated fields, deep nested messages, malformed varints, excessive unknown fields | Size/depth/recursion limits, versioned schema, strict error handling |
| Compressed data | Tiny compressed data expands to hundreds of MB on decompression | Limit both compressed bytes and decompressed bytes plus CPU |
| HTTP | Large headers, ambiguous transfer encodings, abnormal request pipelining | Header/body limits, uniform proxy/backend parser; reject conflicting framing |
| WebSocket | Oversized frames/messages, unbounded fragmentation, invalid control frames | Frame/message aggregate caps, UTF-8 validation, fragment/time limits |
| Binary file upload | Spoofed format, false metadata, mismatched contents | Bounded streaming, true format inspection, avoid buffering whole file in RAM |

### 6.1. Validate Early Across Layers

A sensible control order is usually:

```text
max wire size
  -> frame syntax & length
  -> decompression output cap (if applicable)
  -> character encoding / schema validation
  -> authentication & session state
  -> per-command/object authorization
  -> business logic / backend admission
```

If the application requires authentication before spending CPU parsing large payloads, design a **protocol authentication gate** that accepts only small auth messages with dedicated limits; do not let large data requests reach business parsers before authn completes.

### 6.2. Compression Limits Must Apply After Decompression

Suppose 5 KiB of compressed data inflates to 50 MiB. A 16 KiB compressed frame limit does not protect post-decompression memory. Enforce **max decompressed bytes** directly during streaming decompression rather than inflating everything first and checking size afterward.

For WebSocket per-message compression, control negotiation and the behavior of `WebSocketFrameAggregator`/compression handlers. If the system does not need compression, disabling the extension shrinks both attack surface and CPU cost.

## 7. TLS, Authentication, and Identity at the Boundary

TLS protects confidentiality/integrity when configured properly, yet does not replace all application-layer controls.

### 7.1. Server Authentication Is Not Client Authentication

When a client verifies the server certificate and hostname, the client has grounds to trust it is talking to the right endpoint. However, **the server still does not know who the sender is**, unless mTLS or an application auth mechanism like tokens/sessions is used.

With mTLS, the server must still validate the client certificate against a trust policy. Even then, an authenticated client can still send oversized frames, unauthorized commands, or over-quota requests.

### 7.2. Proxy Spoofing Scenarios

A common flaw is trusting any `X-Forwarded-For` or `Forwarded` value supplied in a request for quotas/IP allowlists. If the endpoint is directly reachable from the Internet, an attacker can set headers spoofing a legitimate user's address.

Trust proxy metadata only when:

1. Connections arrive from a proxy controlled by network rules, TLS/mTLS, or appropriate infrastructure policy.
2. The proxy **strips or overwrites** externally supplied headers before appending trusted values.
3. The application uses only hops from a trusted proxy list; never blindly pick the first element and treat it as identity.

If using the TCP PROXY protocol, enable it only on listeners with an appropriate trust boundary. Never let Internet clients send raw PROXY headers and claim arbitrary source addresses.

### 7.3. WebSocket and Origin

Browsers send `Origin` during the WebSocket handshake. For apps using cookies/sessions, the server should validate allowed Origins to mitigate **Cross-Site WebSocket Hijacking**. However, Origin can be forged by non-browser clients, so **Origin is not authentication**. Validate tokens/sessions and per-command permissions, and enforce handshake, frame, and message limits.

For WebSocket over HTTP, also control the upgrade URL path, header sizes, selected subprotocol, and allowed extensions; never accept an arbitrary subprotocol the application does not understand.

## 8. Resource-Based Denial-of-Service Threat Model

### 8.1. TCP, File Descriptors, and TLS Handshakes

Many new connections can consume:

- File descriptors, kernel socket buffers, and per-Channel state.
- TLS handshake CPU and `SSLEngine`/native SSL engine state.
- Handshake/read/idle timers; scheduling and canceling many tasks also incurs cost.

Limit active Channels and in-flight handshakes; at the appropriate layer, add per-IP/subnet rate limits or node-wide token buckets. NAT can place many legitimate users behind one IP, so rigid per-IP caps must weigh false-positive risk.

### 8.2. Parsing CPU and Message Floods

An attacker can send many structurally valid frames where each frame triggers JSON parsing, complex regexes, or database access. Even with small frames, high processing rates can saturate CPU.

Mitigations:

- Cap **message rate** and **CPU budget** per connection/identity.
- Avoid unbounded regexes susceptible to catastrophic backtracking.
- Classify commands and set concurrency caps for heavy operations.
- Never run blocking I/O on the `EventLoop`; offload to bounded executors with admission checks before submission.
- For multi-step requests, enforce an overall deadline and a memory quota for pending state.

### 8.3. Outbound Amplification and Slow Receivers

A 20-byte request can trigger a multi-MB response or fan-out to many clients. If the server buffers outbound data endlessly for slow-reading clients, an attacker can cause memory pressure simply by **not reading** responses.

Enforce response byte caps, page sizes, per-session in-flight limits, `WriteBufferWaterMark`, and `Channel.isWritable()`. When a Channel becomes unwritable, pause producers, coalesce replaceable data, reject, or close the session per policy. **Watermarks are not hard caps**: applications can still call `write()` and grow pending bytes, so bounded queues/admission are still required.

### 8.4. Connection Storms Are Not Only Caused by Attackers

A simultaneous reconnect wave after an outage can create DoS-like load. Threat models should treat **operational faults and non-malicious traffic spikes** as harmful inputs: exponential backoff with jitter on clients, server-side admission, and TLS/auth/replay rate limits remain vital.

## 9. Building a TCP/TLS Pipeline with Early Guards

The following example uses Netty 4.1, assuming the length-prefixed TCP protocol shown earlier:

```text
00 00 00 04 50 49 4e 47
|--len---| |---PING---|
```

The server allows exactly one demo command `PING`, replying `PONG`; any other command closes the connection. This illustrates **parsing control**, not a production authentication/business protocol.

### 9.1. Handler Receiving Framed Payloads

```java
import io.netty.buffer.ByteBuf;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;

import java.nio.charset.StandardCharsets;

public final class StrictPingHandler
        extends SimpleChannelInboundHandler<ByteBuf> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, ByteBuf frame) {
        // LengthFieldBasedFrameDecoder already guarantees frame <= configured max.
        // Application-layer message grammar must still be validated.
        int i = frame.readerIndex();
        if (frame.readableBytes() != 4
                || frame.getByte(i) != 'P'
                || frame.getByte(i + 1) != 'I'
                || frame.getByte(i + 2) != 'N'
                || frame.getByte(i + 3) != 'G') {
            ctx.close();
            return;
        }

        // Response uses the same format: 4-byte length + ASCII payload.
        ByteBuf response = ctx.alloc().buffer(8);
        response.writeInt(4);
        response.writeCharSequence("PONG", StandardCharsets.US_ASCII);

        // Outbound pipeline owns response after writeAndFlush.
        ctx.writeAndFlush(response)
                .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        // Record error category in sanitized metrics/logs at monitoring layer.
        // Never send stack traces, certificate details, or internal parser info.
        ctx.close();
    }
}
```

`SimpleChannelInboundHandler<ByteBuf>` defaults to **auto-releasing** the inbound `ByteBuf` once `channelRead0` completes. The code above only reads bytes within the callback; it neither stores nor forwards the inbound buffer to workers, so `retain()` is unnecessary.

If passing the buffer itself to an async task, transfer ownership properly: call `retain()` before the callback returns, and `release()` on all completion/error/cancellation paths while the task still owns it. If the buffer/frame has already been handed to `ctx.write(...)`, the caller must not release the same reference again.

### 9.2. ChannelInitializer Placing Layers in Proper Order

```java
import io.netty.channel.ChannelInitializer;
import io.netty.channel.socket.SocketChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslHandler;

public final class SecureTcpInitializer
        extends ChannelInitializer<SocketChannel> {

    private final SslContext tlsContext;

    public SecureTcpInitializer(SslContext tlsContext) {
        this.tlsContext = tlsContext;
    }

    @Override
    protected void initChannel(SocketChannel ch) {
        // SslContext created once at startup; new SslHandler per Channel.
        SslHandler ssl = tlsContext.newHandler(ch.alloc());
        ssl.setHandshakeTimeoutMillis(8_000);

        ch.pipeline()
                .addLast("tls", ssl)
                .addLast("frame", new LengthFieldBasedFrameDecoder(
                        16 * 1024, 0, 4, 0, 4, true))
                .addLast("ping", new StrictPingHandler());
    }
}
```

Assume `tlsContext` on the server is configured with an appropriate certificate/private key and clients are required to verify the server certificate. The timeout and 16 KiB values are only examples. In a real system, **add** an authentication gate, per-channel rate limiter, authorization, business admission, and error classification before accepting sensitive commands.

If a port uses plaintext TCP by architectural requirement, do not force `SslHandler` onto that pipeline; instead, document eavesdropping/tampering threats and suitable compensating controls. Do not implement a listener that "auto-guesses" TLS vs. plaintext from the first few bytes unless protocol and trust boundaries explicitly permit it, as that easily introduces downgrade paths or parser ambiguity.

## 10. Placing Admission and Quotas Before Business Handlers

A pipeline with only TLS + a frame decoder is still vulnerable to floods of syntactically valid `PING`s. Before the business handler, enforce **cost limits per source**.

### 10.1. Per-Channel Token Bucket Example on the EventLoop

The sample below permits bursts up to 20 messages, refilling at 10 tokens/second. The token bucket uses a monotonic clock; state belongs to a single Channel and the handler instance must not be shared across Channels.

```java
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;

public final class PerChannelRateGuard
        extends ChannelInboundHandlerAdapter {

    private static final double CAPACITY = 20.0;
    private static final double TOKENS_PER_SECOND = 10.0;
    private double tokens = CAPACITY;
    private long lastNanos = System.nanoTime();

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg)
            throws Exception {
        long now = System.nanoTime();
        long elapsed = Math.max(0L, now - lastNanos);
        lastNanos = now;

        tokens = Math.min(
                CAPACITY,
                tokens + elapsed / 1_000_000_000.0 * TOKENS_PER_SECOND);

        if (tokens < 1.0) {
            // Drop + close policy; do not forward msg downstream.
            io.netty.util.ReferenceCountUtil.release(msg);
            ctx.close();
            return;
        }
        tokens -= 1.0;
        ctx.fireChannelRead(msg); // Transfer ownership to next handler.
    }
}
```

When `PerChannelRateGuard` intercepts a message and does not call `ctx.fireChannelRead(msg)`, it **must release** the message if reference-counted. When forwarding down the pipeline, it must not release again. This is a common mistake when writing security handlers.

A per-Channel token bucket **does not prevent** an attacker from opening thousands of Channels; you need connection budgets/quotas per IP, identity, tenant, and whole node at appropriate layers. Before authentication, only relatively untrusted network-source info is available; after authn, apply stronger identity-based quotas.

### 10.2. Pipeline Insertion Point

```java
ch.pipeline()
        .addLast("tls", tlsContext.newHandler(ch.alloc()))
        .addLast("frame", new LengthFieldBasedFrameDecoder(
                16 * 1024, 0, 4, 0, 4, true))
        .addLast("rate", new PerChannelRateGuard())
        .addLast("protocol", new StrictPingHandler());
```

The example omits authentication because the PING protocol is public. For business protocols, `rate` only provides baseline protection before auth; an authentication/authorization handler must precede data-manipulating handlers. If business logic uses a CPU-heavy parser, enforce byte and quota controls right where bytes become messages to avoid doing too much work before counting tokens.

## 11. Enforcing Time and Connection-State Bounds

Threat modeling targets not only bytes, but also **how long an attacker can force the server to hold state**.

| Stage | Recommended Principle for Deadlines/Limits |
| --- | --- |
| TCP accepted, TLS incomplete | Handshake timeout and quota on in-flight handshakes |
| Frame under assembly | Absolute deadline/minimum throughput for frame, max frame size |
| Pre-authentication | Permit only auth commands, max attempts, pre-auth timeout |
| Authentication in-flight | Concurrency cap, backend timeout, never block EventLoop |
| Authenticated | Message rate, per-command authorization, per-session in-flight |
| Business request processing | Bounded worker queue, clear deadline, clear cancellation |
| Sending response | Max bytes, `isWritable()`, bounded outbound queue, close on expiry |
| Disconnect | Cancel timers, release session state and reference-counted buffers |

`IdleStateHandler` example:

```java
import io.netty.handler.timeout.IdleStateHandler;
import java.util.concurrent.TimeUnit;

// Illustrative example: 15-second read idle once inside an appropriate phase.
ch.pipeline().addLast("idle",
        new IdleStateHandler(15, 0, 0, TimeUnit.SECONDS));
```

An `IdleStateEvent` only reflects a period without reads/writes; it does not prove the peer is dead and **does not close the Channel automatically**. The application must decide how to handle the event, alongside an absolute deadline for slowloris byte trickling.

Valid timeouts can also fire late if the `EventLoop` is blocked. Monitoring event-loop lag and avoiding synchronous I/O in handlers is therefore part of risk control.

## 12. Safe Error Responses Across Layers

The server cannot always return a rich error response:

| Failure Stage | Typical Safe Reaction |
| --- | --- |
| TCP listener quota exhausted | Close/reject connection, let clients retry with backoff |
| TLS handshake failure | Let TLS engine send alerts when possible, close Channel; **never try sending HTTP JSON** |
| Invalid header/frame | Reject/close per protocol; avoid continuing to parse corrupted state |
| Unauthenticated client sends business command | Return small bounded error or close; avoid exposing internal structure |
| Authenticated yet insufficient permissions | Return stable permission error, audit event as needed |
| Over-quota request | Reject early, return overload code with backoff hint if protocol supports |
| Outbound congested | Do not enqueue error responses endlessly; close per deadline if needed |

**Logs:** never log arbitrary raw payloads, credentials, private keys, or stack traces in public responses. Attacker-controlled data can contain newlines, control characters, or huge fields causing **log injection** and filling disks. Emit structured logs, escape data, and cap lengths.

**Metrics:** prefer stable reason buckets such as `oversized_frame`, `invalid_encoding`, `auth_failed`, `rate_limited`, `handshake_failed`. Never put whole messages, arbitrary IPs, or user IDs into high-cardinality metric labels.

## 13. Distinct Threat Modeling for TCP, WebSocket, and UDP

### 13.1. Raw TCP

- Preserves byte order, but lacks message boundaries; custom framing must handle fragmentation/coalescing.
- No content confidentiality without TLS or an equivalent suitable protection layer.
- Attackers can open many connections, hold partial frames, and build outbound backlogs.
- Connection quotas, frame deadlines, and buffering policies are essential.

### 13.2. HTTP/HTTPS and WebSocket

- Enforce limits on request line, headers/body, path, content length, and transfer encoding.
- Behind reverse proxies, verify consistent parser settings to mitigate **request smuggling** from differing HTTP framing interpretations.
- For WSS, TCP → TLS → HTTP Upgrade → WebSocket must each have deadlines; never start business messages before the upgrade succeeds.
- Enforce WebSocket frame/message limits, fragmentation rules, UTF-8 text validity, Ping/Pong/Close control frames, and Origin policy when using browser cookie auth.
- Compression and extensions expand the attack surface; enable only options the application genuinely supports.

A valid WebSocket request still needs app authentication and per-message-type authorization. The Origin header does not prove identity.

### 13.3. UDP and Datagrams

UDP provides neither ordering nor delivery guarantees, and source addresses can be spoofed in many environments. Attackers can exploit services returning large responses to small datagrams to cause **reflection/amplification** against a victim address.

Mitigations:

- Cap datagram/message size, message rate, and processing cost; never allocate arbitrarily from datagram fields.
- Never send large responses to sources not verified by an appropriate protocol mechanism; consider authenticated anti-replay challenges/cookies.
- Cap the ratio of returned bytes to received bytes prior to verification.
- For sensitive data, use proper secure/authenticated UDP protocols; never treat "came from IP X" as identity verification.
- If the app needs ordering or delivery guarantees, design sequence numbers, ACKs/retries/budgets explicitly; never assume them from UDP.

## 14. Turning the Threat Model into Test Requirements

A threat model is only valuable if every major threat has at least one **test case** or control evidence.

### 14.1. Testing Framing with EmbeddedChannel

The snippet below verifies a `PING` message sent across two separate TCP chunks. `EmbeddedChannel` simulates fragmented data without opening real sockets:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class ProtocolBoundaryTest {

    private static EmbeddedChannel newChannel() {
        return new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64, 0, 4, 0, 4, true),
                new StrictPingHandler());
    }

    @Test
    void splitFrameBecomesExactlyOneMessage() {
        EmbeddedChannel ch = newChannel();

        ByteBuf first = Unpooled.buffer();
        first.writeInt(4);
        first.writeByte('P');
        ch.writeInbound(first);
        assertNull(ch.readOutbound());

        ByteBuf second = Unpooled.wrappedBuffer(
                new byte[] {'I', 'N', 'G'});
        ch.writeInbound(second);

        ByteBuf response = ch.readOutbound();
        assertNotNull(response);
        assertEquals(4, response.readInt());
        assertEquals("PONG",
                response.toString(java.nio.charset.StandardCharsets.US_ASCII));

        response.release(); // Test owns the extracted outbound buffer.
        ch.finishAndReleaseAll();
    }

    @Test
    void malformedCommandIsRejectedAndChannelClosed() {
        EmbeddedChannel ch = newChannel();
        ByteBuf invalid = Unpooled.buffer();
        invalid.writeInt(4);
        invalid.writeBytes(new byte[] {'E', 'V', 'I', 'L'});

        ch.writeInbound(invalid);
        assertFalse(ch.isActive());
        ch.finishAndReleaseAll();
    }
}
```

Unit tests prove the decoder does not depend on one read = one message, the validator rejects other commands, and read buffers are released. They do **not** test TLS, TCP congestion, brokers, real slowloris, or node-wide limits.

### 14.2. Oversized Frame

With `maxFrameLength = 64`, a header declaring 1,000 bytes must be rejected rather than causing unbounded allocation:

```java
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInboundHandlerAdapter;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class OversizedFrameTest {
    @Test
    void oversizedLengthClosesChannel() {
        EmbeddedChannel ch = new EmbeddedChannel(
                new LengthFieldBasedFrameDecoder(
                        64, 0, 4, 0, 4, true),
                new ChannelInboundHandlerAdapter() {
                    @Override
                    public void exceptionCaught(
                            ChannelHandlerContext ctx, Throwable cause) {
                        ctx.close();
                    }
                });

        ch.writeInbound(Unpooled.buffer(4).writeInt(1_000));
        assertFalse(ch.isActive());
        ch.finishAndReleaseAll();
    }
}
```

Adjust this test if the pipeline uses a different exception handler. The invariant is that oversized input is detected early, the Channel stops business processing, and no application-held buffers remain.

### 14.3. Threat Test Matrix

| Threat | How to Trigger in Test | Expected Outcome |
| --- | --- | --- |
| Length over max | Huge length header | Rejected early, no allocation by declared length |
| Negative/overflow length | Boundary bit patterns like `0xFFFFFFFF` | Rejected, no overflow/misallocation |
| Incomplete frame | Send header and a few bytes, then go silent | Deadline/cleanup upon timeout |
| Slowloris trickle | Send one byte before idle timeout | Absolute frame deadline or throughput policy triggers |
| Many small frames | Burst thousands of PINGs | Rate limit/CPU budget engages |
| Fragmented TCP | Split payload at every byte boundary | Emits message only when frame completes |
| Multiple frames in one read | Concatenate two valid frames | Decoder emits exactly two messages |
| Malformed payload encoding | Invalid UTF-8 | Rejected by schema/encoding guard |
| Deep JSON nesting | Build deeply nested object | Parser stops at max depth |
| Compression bomb | Small compressed payload with huge expansion | Decompression halts at output cap |
| Pre-auth request | Send business command before login | Business handler/downstream never called |
| Valid token, missing permission | Send high-privilege command | Rejected by authorization |
| Spoofed proxy header | Client sends X-Forwarded-For | Does not alter trusted identity |
| Disallowed WebSocket Origin | Upgrade from disallowed origin | Handshake rejected per policy |
| Slow response reader | Pause TCP reading | Outbound bounded, protecting EventLoop/memory |
| Many concurrent connections | Load test from many IPs/tenants | Connection/admission cap engages |
| Disconnect mid-async task | Close Channel while worker runs | Permit/timer/ByteBuf cleaned up exactly once |
| UDP spoof/reflection | Datagrams with simulated spoofed source in test env | No unverified response amplification |

### 14.4. Fuzzing and Property-Based Testing

For custom binary protocols, fuzz length fields, flags, frame ordering, bad bytes, fragment counts, and inter-fragment timing. **Properties** to verify:

1. No arbitrary input makes the app exceed defined frame limits.
2. The parser never enters an infinite loop or monopolizes CPU on one frame.
3. When input is rejected, no business side effects occur.
4. No double releases, use-after-releases, or `ByteBuf` memory leaks occur.
5. After handling valid messages with proper authentication/authorization, outputs match schema.
6. Parse errors never corrupt the state of other Channels sharing the `EventLoop`.

Combine unit tests with integration tests over real TCP/TLS while observing latency/resource usage. `EmbeddedChannel` is very useful yet does not replace real socket testing, handshakes, proxy parser differentials, or kernel backpressure.

## 15. From Threat Diagram to Production Policy

Sample limits for a custom TCP service (only **practice assumptions**, not standard configs):

| Control | Initial Example | What to Measure/Tune |
| --- | --- | --- |
| Max wire frame | 16 KiB | Message size distribution and framing overhead |
| Max decompressed message | 64 KiB | Compression ratio, CPU, and memory |
| TLS handshake timeout | 8 seconds | RTT, event-loop lag, client types |
| Max in-flight pre-auth | 1 request/channel | Auth load, legitimate client counts |
| Post-auth message rate | 10 msg/s, burst 20 | Legitimate frequency, cost/command |
| Business in-flight/channel | 4 | Latency, memory, and fairness |
| Global backend concurrency | Per dependency capacity | Backend p95/p99, rejection rate |
| Outbound watermark | Low 32 KiB, High 64 KiB | Slow receivers, queue budgets |
| Frame assembly deadline | Per payload and target network | Slowloris vs. legitimately slow networks |
| Total active connections | Per FD/CPU/direct memory | Load tests, node headroom |

Do not just set one huge limit and assume safety. Limits must coordinate so an attacker cannot push pressure from the decoder into worker queues or `ChannelOutboundBuffer`. Have quotas **per connection, per identity/tenant, and node-wide**.

### 15.1. Monitoring Needed for Investigation

| Metric | Purpose |
| --- | --- |
| `active_channels` / `connection_rejected_total` | Observe connection creation pressure |
| `tls_handshake_inflight` and `tls_handshake_failed_total` | Protect CPU/TLS state |
| `frames_rejected_total{reason}` | Too long, bad encoding, schema violation |
| `preauth_attempts_total` | Identify pre-authentication floods |
| `rate_limit_rejected_total{scope}` | Track per-channel, per-identity, global |
| `business_inflight` / `backend_rejected_total` | Downstream admission |
| `channel_unwritable_seconds` / `outbound_pending_bytes` | Detect responses held too long |
| `event_loop_lag_seconds` | Detect CPU/blocking inside handlers |
| `direct_memory_used_bytes` / leak warnings | Track memory and reference counting |
| `parser_failure_total{stage}` | Identify which stage rejects input |

Do not turn metrics into a new DoS surface: keep cardinality low, sample high-volume errors, rate-limit logs, and avoid synchronous disk writes on the EventLoop.

### 15.2. Risk Prioritization

Rough scoring example **likelihood (1–5) × impact (1–5)** to prioritize work. Scores are illustrative and do not replace organization-specific data assessments:

| Threat ID | Scenario | Likelihood | Impact | Illustrative Priority |
| --- | --- | ---: | ---: | --- |
| NET-IN-01 | Oversized frame length exhausts memory | 4 | 5 | 20 |
| NET-IN-02 | Small-frame flood stalls EventLoop | 4 | 4 | 16 |
| NET-IN-03 | Client sends business command before auth | 3 | 5 | 15 |
| NET-IN-04 | Spoofed proxy header bypasses quota | 3 | 4 | 12 |
| NET-IN-05 | Slowloris holds incomplete frame | 4 | 4 | 16 |
| NET-IN-06 | Slow receiver retains outbound memory | 4 | 4 | 16 |
| NET-IN-07 | UDP amplification from spoofed-source datagram | 3 | 5 | 15 |

After deploying controls, reassess **residual risk** and attach tests/metrics proving effectiveness. Priorities must be updated when architecture changes (e.g., adding a proxy, enabling compression, raising upload size, adding a UDP endpoint).

## 16. Practice Exercises

**Exercise 1 — Draw a threat model.** Design a data-flow diagram for a WSS server receiving JSON chat, using TLS, an authentication service, and a message broker. Mark every trust boundary; explain why a successful TLS handshake does not permit sending a "ban user" command.

**Exercise 2 — Framing and memory.** Create a `LengthFieldBasedFrameDecoder` with a 4 KiB max, send a header declaring 100 MiB, a complete 16-byte frame, and a frame sending only 2/16 bytes before going silent. Propose tests for each case, including an absolute deadline.

**Exercise 3 — Backpressure.** A client sends 200 requests/second, each producing a 50 KiB response, yet the client reads only 10 KiB/second. Design admission quotas, max response size, bounded outbound queues, and disconnect policy. Explain why `isWritable()` is not a hard cap.

**Exercise 4 — ByteBuf lifecycle.** Write a `ChannelInboundHandlerAdapter` that drops rate-limited messages. Demonstrate releasing the message when dropped, and not releasing when ownership is forwarded downstream. Use `EmbeddedChannel.finishAndReleaseAll()` and the leak detector in tests.

**Exercise 5 — Proxy trust.** Configure a server behind a reverse proxy where external clients send `X-Forwarded-For: 127.0.0.1`. Describe how to prevent attackers from bypassing allowlists/quotas and how to handle an exposed direct backend port.

**Exercise 6 — Auth + schema.** Design states `CONNECTED → TLS_READY → AUTHENTICATED → READY`, accepting auth messages up to 1 KiB only before AUTHENTICATED, with dedicated quotas for all business commands. Write negative tests for out-of-order commands.

**Exercise 7 — UDP.** Suppose a UDP server receives a 20-byte request and replies with 20 KiB to the declared source address. Analyze amplification, present source verification before large responses, and set rate/byte limits.

### Self-Assessment Questions

1. Why does the concept of "untrusted input" still apply to authenticated clients?
2. Why does `LengthFieldBasedFrameDecoder` need `maxFrameLength`?
3. Why does `ReadTimeoutHandler` alone fail to stop trickling slowloris attacks?
4. Why does a TLS server certificate not authenticate the client user?
5. When a handler drops a `ByteBuf` without forwarding it, who must release it?
6. Why does capping compressed frame size fail to prevent decompression bombs?
7. Why should `X-Forwarded-For` not be treated as a trusted IP without a proxy trust boundary?
8. If a tiny request triggers a large response and the client stops reading, which resources risk being held?
9. Why are per-Channel limits insufficient against connection floods across many Channels?
10. Which pipeline changes require updating the threat model?

**Hints:** (1) valid identity neither makes payloads valid nor guarantees benign behavior; (2) avoids unbounded allocation/waiting from attacker-chosen length; (3) each byte can reset the idle timer; (4) that authenticates the server, not the client; (5) the handler deciding to drop; (6) decompressed data can be much larger; (7) headers can be spoofed; (8) outbound buffers, kernel send buffers, and application queues; (9) many individual quotas combined can exceed node capacity; (10) proxy, TLS, decoder, compression, auth, queue, or new endpoint.

## 17. Review Checklist Before Opening Service Ports

- [ ] Identified attacker profiles, entry points, assets, and trust boundaries.
- [ ] Size limits enforced at the **earliest layer** that can know message length; no allocation from unverified lengths.
- [ ] Deadlines configured for handshakes, frame assembly, authentication, and business tasks.
- [ ] Parsers handle fragmentation/coalescing properly; never assume one read equals one message.
- [ ] Format-appropriate limits on nesting/field count/decompression output.
- [ ] Proper TLS, SNI, and certificate validation; never use trust-all in production.
- [ ] Authentication and authorization enforced before commands with side effects.
- [ ] Proxy headers or UDP addresses trusted only via proper verification mechanisms.
- [ ] Quotas for connections, message rates, in-flight work, queue bytes, and outbound backpressure.
- [ ] No blocking I/O, `Semaphore.acquire()`, or `Future.sync()` on the EventLoop.
- [ ] Every drop/error/timeout/close path has explicit `ByteBuf` ownership/release rules.
- [ ] Public errors never leak stack traces, tokens, or private keys; logs are bounded and sanitized.
- [ ] Unit tests for decoders with malicious inputs, fuzz/property tests, and real integration tests.
- [ ] Residual risks, control owners, and monitoring metrics documented.

## 18. Conclusion

Threat modeling at the network data ingestion boundary is not a single list of "bad payloads", but the process of identifying **which transformations and trust decisions untrusted data crosses** before reaching business logic. With Netty, those transition points are especially clear in `ChannelPipeline`: TCP/UDP sockets, TLS, framing, decoding, validation, authentication, authorization, and outbound.

A solid design applies **early, multi-layered limits**: frame sizes, message assembly times, parsing costs, rates/concurrency, access permissions, and pending memory. At the same time, keep the `EventLoop` unblocked, manage `ByteBuf` ownership cleanly, never trust proxy/Origin headers as identity, and never let responses for slow clients pile up endlessly.

A threat model is complete only when risks are converted into **testable controls, observable metrics, and a process to update as architecture evolves**. This is the foundation for deploying TCP, HTTP/WebSocket, and UDP safely with Netty on public networks.

### References

- [Netty 4.1 API — ChannelPipeline](https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html).
- [Netty 4.1 API — ByteToMessageDecoder](https://netty.io/4.1/api/io/netty/handler/codec/ByteToMessageDecoder.html).
- [Netty 4.1 API — LengthFieldBasedFrameDecoder](https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html).
- [Netty 4.1 API — SimpleChannelInboundHandler](https://netty.io/4.1/api/io/netty/channel/SimpleChannelInboundHandler.html).
- [Netty 4.1 API — ReferenceCountUtil](https://netty.io/4.1/api/io/netty/util/ReferenceCountUtil.html).
- [Netty 4.1 API — SslHandler](https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html).
- [Netty 4.1 API — IdleStateHandler](https://netty.io/4.1/api/io/netty/handler/timeout/IdleStateHandler.html).
- [Netty 4.1 API — WriteBufferWaterMark](https://netty.io/4.1/api/io/netty/channel/WriteBufferWaterMark.html).
- [Netty 4.1 API — EmbeddedChannel](https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html).
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446).
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455).
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112).
- [OWASP Cheat Sheet — Input Validation](https://cheatsheetseries.owasp.org/cheatsheets/Input_Validation_Cheat_Sheet.html).
- [OWASP Cheat Sheet — Denial of Service](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html).
- [OWASP Cheat Sheet — WebSocket Security](https://cheatsheetseries.owasp.org/cheatsheets/WebSocket_Security_Cheat_Sheet.html).
