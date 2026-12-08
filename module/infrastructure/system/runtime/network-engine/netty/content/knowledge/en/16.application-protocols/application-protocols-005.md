# Handshake and Protocol Capability Negotiation

## 1. A successful TCP connection does not mean both peers understand the same protocol

A client opens a TCP connection to a Netty server. The TCP handshake finishes, and `connectFuture` reports success. Yet the client sends the bytes `01 00 00 04 ...` while the server interprets the first byte as the version and the next as the message type. Both peers are connected at the transport layer, but **have not agreed on how to interpret data at the application layer**.

Before exchanging business requests, both sides need an **application handshake** to establish:

- Which protocol version do both support?
- Which optional features can be enabled, such as compression, heartbeats, or multiplexing?
- What is the shared payload/frame size limit?
- Which peer acts as client or server during negotiation?
- When no compatible version or required feature exists, how is the connection rejected?

This process is called **handshake and capability negotiation**. It produces a shared set of session parameters used for the entire lifetime of the Channel. Business handlers should receive application messages only after the connection state transitions to **ESTABLISHED**.

This lesson belongs to the **Application Protocols** chapter of the **RUNTIME_NETWORK_ENGINE_NETTY** module. The module focuses on building asynchronous network clients and servers with **EventLoop, Channel, ChannelPipeline, handlers, codecs, TCP/UDP**, while managing **ByteBuf, reference counting, backpressure, TLS**, **EmbeddedChannel** testing, and avoiding EventLoop blocking.

### Learning objectives

After this lesson, you will be able to:

1. Distinguish TCP connect, TLS handshake, and application handshake.
2. Design a per-Channel state machine: `NEW → WAITING → ESTABLISHED/FAILED`.
3. Negotiate versions over supported ranges, select compatible minor versions, and reject incompatible major versions.
4. Compute intersections of capability flags, shared payload limits, and required conditions.
5. Build control frames, handshake codecs, timeouts, and guards blocking application data before negotiation finishes.
6. Control downgrades, unknown capabilities, framing errors, replay/session binding, and authentication.
7. Test codecs, negotiation logic, and state transitions using JUnit 5 and `EmbeddedChannel`.

## 2. Three distinct readiness stages

A secure connection can pass through three stages:

~~~mermaid
flowchart TD
    A["TCP connect / accept"] --> B["Transport channel established"]
    B --> C["TLS handshake if TLS is used"]
    C --> D["Encrypted channel ready"]
    D --> E["Application HELLO / WELCOME / READY"]
    E --> F["Version + capabilities negotiated"]
    F --> G["Application protocol ESTABLISHED"]
    G --> H["Request / Response"]
~~~

| Stage | Confirmed by | Meaning | Not yet guaranteed |
| --- | --- | --- | --- |
| **TCP connect** | Netty transport / socket | TCP connection established | TLS, protocol, authentication, business logic |
| **TLS handshake** | `SslHandler.handshakeFuture()` | TLS session negotiated cipher/protocol and completed configured authentication | Application protocol or business capabilities |
| **Application handshake** | Protocol HELLO/WELCOME/READY | Both sides confirmed compatible version, features, and limits | Business requests have been processed |

**Never collapse these three outcomes into a single `connected` boolean.** A client can succeed at TCP connect while TLS fails; TLS can succeed while no common application version exists; the application handshake can succeed while the first request still fails.

### When should you use TLS ALPN?

**ALPN (Application-Layer Protocol Negotiation)** negotiates a protocol identifier directly inside the TLS handshake, such as choosing `h2` or `http/1.1`. If the sole goal is selecting a protocol already identified by ALPN, consider using ALPN rather than a redundant negotiation round trip.

An application handshake remains valuable when a protocol supports multiple **minor versions, capabilities, frame limits, compression modes, heartbeat intervals, or extensions**. In that setup, ALPN selects the protocol family while HELLO/WELCOME/READY confirms the exact session configuration.

## 3. Handshake is a per-Channel state machine

A handshake is not a single `if` check. It involves states, timeouts, out-of-order data, peer disconnects, and error branches.

### Client state machine

~~~mermaid
stateDiagram-v2
    [*] --> NEW
    NEW --> WAIT_WELCOME: channelActive / send HELLO
    WAIT_WELCOME --> WAIT_READY_WRITE: valid WELCOME / send READY
    WAIT_READY_WRITE --> ESTABLISHED: READY write completed locally
    WAIT_WELCOME --> FAILED: REJECT / malformed / timeout / close
    WAIT_READY_WRITE --> FAILED: READY write failure / timeout / close
    ESTABLISHED --> [*]
    FAILED --> [*]
~~~

### Server state machine

~~~mermaid
stateDiagram-v2
    [*] --> WAIT_HELLO: accepted Channel
    WAIT_HELLO --> NEGOTIATING: valid HELLO
    NEGOTIATING --> WAIT_READY: WELCOME write completed locally
    WAIT_READY --> ESTABLISHED: valid READY received
    WAIT_HELLO --> FAILED: malformed / timeout / close
    NEGOTIATING --> FAILED: no common version / write failure
    WAIT_READY --> FAILED: invalid READY / timeout / close
    ESTABLISHED --> [*]
    FAILED --> [*]
~~~

State must be **per Channel**. Two clients can connect concurrently while supporting different versions and features; never store the negotiated version in a server-wide static field.

### Operational rules

- The server accepts only an initial **HELLO** in state `WAIT_HELLO`.
- The client accepts only **WELCOME or REJECT** in state `WAIT_WELCOME`, then sends READY to confirm the chosen configuration.
- The server transitions to `ESTABLISHED` only after receiving a READY matching the WELCOME it sent.
- Before `ESTABLISHED`, never process application requests.
- Timeouts must be bounded; a peer must not hold a Channel in handshake state indefinitely.
- A Channel may close in any state; all timers, pending promises, and per-channel resources must be cleaned up.
- Stateful handlers must not be annotated `@ChannelHandler.Sharable`.
- Never use `sync()`, `await()`, sleep, or wait loops on the EventLoop.

## 4. Designing HELLO/WELCOME/READY before writing handlers

We use an illustrative protocol named **NTY1**. The goal is to stay compact enough for testing while including components common in real-world systems.

### 4.1. Control frame over TCP

Each control message has:

~~~text
+----------------------+-------------------------------+
| 4-byte frame length  | 16-byte handshake payload     |
+----------------------+-------------------------------+
                       | magic 4 bytes                 |
                       | message type 1 byte           |
                       | version fields 3 bytes        |
                       | capabilities 4 bytes          |
                       | maxPayload 4 bytes            |
                       +-------------------------------+
~~~

The handshake payload is strictly **16 bytes**:

| Offset in payload | Size | Field |
| ---: | ---: | --- |
| 0 | 4 | Magic `0x4E545931` (`NTY1`) |
| 4 | 1 | Message type: HELLO=1, WELCOME=2, REJECT=3, READY=4 |
| 5 | 1 | HELLO: major; WELCOME/READY: major; REJECT: reject code |
| 6 | 1 | HELLO: minMinor; WELCOME/READY: selectedMinor |
| 7 | 1 | HELLO: maxMinor; WELCOME/READY/REJECT: reserved=0 |
| 8 | 4 | HELLO: supported capability mask; WELCOME/READY: selected mask; REJECT: 0 |
| 12 | 4 | HELLO: proposed maxPayload; WELCOME/READY: selected maxPayload; REJECT: 0 |

On the wire, the frame has a **4-byte length prefix** equal to 16 followed by the 16-byte payload. `LengthFieldPrepender(4)` adds this prefix; `LengthFieldBasedFrameDecoder` strips it before the handshake decoder reads the payload.

### 4.2. HELLO: client proposes capabilities

Client sends:

~~~text
HELLO {
  major: 1,
  minMinor: 0,
  maxMinor: 3,
  capabilities: COMPRESSION | HEARTBEAT | MULTIPLEX,
  maxPayload: 65536
}
~~~

Meaning:

- The client accepts only major version 1.
- The client supports minor versions 0 through 3.
- The client can use all three capabilities if the server also supports them.
- The client will not accept payloads larger than 65,536 bytes.

### 4.3. WELCOME and READY: both peers confirm the exact configuration

Suppose the server supports:

~~~text
server {
  major: 1,
  minMinor: 1,
  maxMinor: 2,
  capabilities: HEARTBEAT | MULTIPLEX,
  maxPayload: 32768
}
~~~

Result:

~~~text
WELCOME {
  major: 1,
  selectedMinor: 2,
  capabilities: HEARTBEAT | MULTIPLEX,
  maxPayload: 32768
}
~~~

The server selects the highest minor within the overlapping range, intersects capability flags, and picks the smaller payload limit. The server sends WELCOME; the client validates it and sends **READY** confirming acceptance of that exact configuration. The server transitions to ESTABLISHED only upon receiving a valid READY. From that point on, **both peers must use only the selected values**, not their full initial capabilities.

READY uses the same 16-byte layout as WELCOME, with `message type=4`. Major, selectedMinor, capability mask, and maxPayload must match WELCOME exactly.

Control message sequence:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HELLO(version range, capabilities, maxPayload)
    S->>S: Select intersecting configuration
    S-->>C: WELCOME(selected version, capabilities, maxPayload)
    C->>C: Validate WELCOME
    C->>S: READY(same selected values)
    S->>S: Validate READY against WELCOME
    Note over C,S: Application path opens after READY
    C->>S: Application request
    S-->>C: Application response
~~~

### 4.4. REJECT: unable to agree

The server sends REJECT when:

- The major version is unsupported.
- There is no overlapping minor version.
- HELLO is malformed or has invalid required fields.
- A client-required capability is unsupported by the server.
- Server policy disallows the connection.

In this example, REJECT is a fixed 16-byte control frame. `rejectCode` helps the client classify failures; never include sensitive details or internal data in responses to untrusted peers.

## 5. Version negotiation

### Major and minor versions carry different semantics

A common convention:

- **Major version** changes on breaking changes to framing, semantics, or behavior.
- **Minor version** adds backward-compatible features within the same major version, following rules published by the protocol.

This is a design convention, not a universal law across all protocols. What matters most is that server and client explicitly define which changes are compatible.

### Selecting the highest minor version in the intersection

Let:

- Client support `[clientMin, clientMax]`.
- Server support `[serverMin, serverMax]`.

Overlap:

\[
\text{commonMin} = \max(clientMin, serverMin)
\]

\[
\text{commonMax} = \min(clientMax, serverMax)
\]

If `commonMin > commonMax`, there is no common version. Otherwise, choose:

\[
\text{selectedMinor} = \text{commonMax}.
\]

Examples:

| Client | Server | Outcome |
| --- | --- | --- |
| 0–3 | 1–2 | Choose 2 |
| 1–1 | 1–3 | Choose 1 |
| 3–4 | 0–2 | No common version |
| Major 1 | Major 2 | Reject if major versions are incompatible |

Do not automatically fall back to an older major version on handshake failure unless explicitly specified by the protocol. Silent fallback can mask implementation bugs and create **downgrade attack** vectors.

## 6. Negotiating capabilities and limits

### 6.1. Capability mask

Capabilities can be represented as bit flags:

~~~java
static final int CAP_COMPRESSION = 1 << 0;
static final int CAP_HEARTBEAT   = 1 << 1;
static final int CAP_MULTIPLEX   = 1 << 2;
static final int KNOWN_CAPS =
    CAP_COMPRESSION | CAP_HEARTBEAT | CAP_MULTIPLEX;
~~~

If all capabilities are optional, the selected set is:

\[
\text{selectedCaps} =
\text{clientCaps} \mathbin{\&} \text{serverCaps}.
\]

For example, if the client sends `111` (binary) and the server supports `110`, the result is `110`. Both sides enable HEARTBEAT and MULTIPLEX; COMPRESSION remains disabled.

### 6.2. Required vs. optional capabilities

Not every feature is optional. If a client requires payload encryption or mandatory semantics, proceeding when the server lacks that feature can make the connection insecure or break business logic.

Production protocols should distinguish:

- `supportedCapabilities`: all features the sender can use.
- `requiredCapabilities`: features that must be selected.
- `selectedCapabilities`: subset chosen by the server and accepted by the client.

The server must ensure:

\[
\text{clientRequired} \subseteq \text{serverSupported}
\]

and:

\[
\text{selected} \subseteq
\text{clientSupported} \cap \text{serverSupported}.
\]

In this lesson's NTY1 example, only a single capability mask is sent and all features are treated as optional to keep the control payload small. When implementing mandatory features, extend the HELLO schema with `requiredCapabilities` and add dedicated reject tests.

### 6.3. Unknown capability bits

When a newer client sends bits an older server does not recognize:

- Unknown optional bits can be ignored by intersecting with the server's supported mask.
- Unknown required bits must trigger rejection.
- Never interpret an unknown bit as a different feature.
- Never change the meaning of existing bits across compatible versions.

### 6.4. Negotiating maxPayload

The client proposes `clientMaxPayload`; the server permits `serverMaxPayload`. Shared limit:

\[
\text{negotiatedMaxPayload}
= \min(clientMaxPayload, serverMaxPayload).
\]

The value must be greater than 0 and must not exceed the server's hard limit. This caps the **application payload**, which is not necessarily equal to total frame bytes. If frames carry a 4-byte header:

\[
\text{maxFrameLength} =
4 + \text{negotiatedMaxPayload}.
\]

Beyond payload size, production systems often negotiate or configure concurrent request limits, compression ratios, datagram sizes, heartbeat intervals, and flow-control windows.

## 7. A pure negotiation function for testability

Separating version/capability selection logic from Channel handlers makes testing easy and avoids mixing protocol decisions with I/O.

**HandshakeConfig.java**

~~~java
final class HandshakeConfig {
    final int major;
    final int minMinor;
    final int maxMinor;
    final int capabilities;
    final int maxPayload;

    HandshakeConfig(int major, int minMinor, int maxMinor,
                    int capabilities, int maxPayload) {
        if (major < 0 || major > 255
                || minMinor < 0 || minMinor > 255
                || maxMinor < minMinor || maxMinor > 255
                || maxPayload < 1 || maxPayload > 64 * 1024) {
            throw new IllegalArgumentException("Invalid handshake config");
        }
        this.major = major;
        this.minMinor = minMinor;
        this.maxMinor = maxMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}
~~~

**Hello and Welcome** are immutable POJOs in real code; they do not hold ByteBufs:

~~~java
final class Hello implements HandshakeMessage {
    final int major, minMinor, maxMinor, capabilities, maxPayload;

    Hello(int major, int minMinor, int maxMinor,
          int capabilities, int maxPayload) {
        this.major = major;
        this.minMinor = minMinor;
        this.maxMinor = maxMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}

final class Welcome implements HandshakeMessage {
    final int major, selectedMinor, capabilities, maxPayload;

    Welcome(int major, int selectedMinor,
            int capabilities, int maxPayload) {
        this.major = major;
        this.selectedMinor = selectedMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}

final class Ready implements HandshakeMessage {
    final int major, selectedMinor, capabilities, maxPayload;

    Ready(int major, int selectedMinor,
          int capabilities, int maxPayload) {
        this.major = major;
        this.selectedMinor = selectedMinor;
        this.capabilities = capabilities;
        this.maxPayload = maxPayload;
    }
}

final class Reject implements HandshakeMessage {
    final int code;

    Reject(int code) {
        if (code < 0 || code > 255) {
            throw new IllegalArgumentException("Invalid reject code");
        }
        this.code = code;
    }
}
~~~

Marker interface:

~~~java
interface HandshakeMessage { }
~~~

Server configuration selection function:

~~~java
static Welcome negotiate(Hello hello, HandshakeConfig server) {
    if (hello.major != server.major) {
        throw new IllegalArgumentException("Unsupported major version");
    }
    if (hello.minMinor > hello.maxMinor
            || hello.maxPayload < 1
            || hello.maxPayload > 64 * 1024) {
        throw new IllegalArgumentException("Invalid HELLO fields");
    }

    int commonMin = Math.max(hello.minMinor, server.minMinor);
    int commonMax = Math.min(hello.maxMinor, server.maxMinor);
    if (commonMin > commonMax) {
        throw new IllegalArgumentException("No common minor version");
    }

    int selectedMinor = commonMax;
    int selectedCapabilities = hello.capabilities & server.capabilities;
    int selectedMaxPayload = Math.min(
        hello.maxPayload, server.maxPayload);

    return new Welcome(
        server.major, selectedMinor,
        selectedCapabilities, selectedMaxPayload);
}
~~~

The client must validate WELCOME rather than trusting every value sent by the server:

~~~java
static void validateWelcome(Welcome welcome, HandshakeConfig client) {
    if (welcome.major != client.major
            || welcome.selectedMinor < client.minMinor
            || welcome.selectedMinor > client.maxMinor
            || (welcome.capabilities & ~client.capabilities) != 0
            || welcome.maxPayload < 1
            || welcome.maxPayload > client.maxPayload) {
        throw new IllegalArgumentException("Invalid WELCOME selection");
    }
}
~~~

This function ensures the server neither selects a capability the client did not offer nor raises the payload limit above what the client accepts. If `requiredCapabilities` is present, the client must also verify all required bits appear in WELCOME.

## 8. Handshake codec: framing and message decoding

Handshake messages are fixed 16-byte control payloads. We wrap them with an outer 4-byte length prefix:

~~~java
static final int MAGIC = 0x4E545931; // NTY1
static final int TYPE_HELLO = 1;
static final int TYPE_WELCOME = 2;
static final int TYPE_REJECT = 3;
static final int TYPE_READY = 4;
static final int HANDSHAKE_BYTES = 16;
static final int LENGTH_BYTES = 4;
static final int MAX_APPLICATION_PAYLOAD = 64 * 1024;
static final int MAX_FRAME =
    LENGTH_BYTES + MAX_APPLICATION_PAYLOAD;
~~~

### 8.1. MessageToMessageEncoder

The encoder turns POJOs into exact 16-byte buffers. `LengthFieldPrepender` positioned ahead of the handshake handler adds the outer length prefix.

~~~java
final class HandshakeMessageEncoder
        extends MessageToMessageEncoder<HandshakeMessage> {
    @Override
    protected void encode(ChannelHandlerContext ctx,
                          HandshakeMessage message,
                          List<Object> out) {
        ByteBuf payload = ctx.alloc().buffer(16, 16);
        boolean transferred = false;
        try {
            payload.writeInt(MAGIC);
            if (message instanceof Hello) {
                Hello h = (Hello) message;
                payload.writeByte(TYPE_HELLO);
                payload.writeByte(h.major);
                payload.writeByte(h.minMinor);
                payload.writeByte(h.maxMinor);
                payload.writeInt(h.capabilities);
                payload.writeInt(h.maxPayload);
            } else if (message instanceof Welcome) {
                Welcome w = (Welcome) message;
                payload.writeByte(TYPE_WELCOME);
                payload.writeByte(w.major);
                payload.writeByte(w.selectedMinor);
                payload.writeByte(0); // Reserved.
                payload.writeInt(w.capabilities);
                payload.writeInt(w.maxPayload);
            } else if (message instanceof Ready) {
                Ready r = (Ready) message;
                payload.writeByte(TYPE_READY);
                payload.writeByte(r.major);
                payload.writeByte(r.selectedMinor);
                payload.writeByte(0); // Reserved.
                payload.writeInt(r.capabilities);
                payload.writeInt(r.maxPayload);
            } else if (message instanceof Reject) {
                Reject r = (Reject) message;
                payload.writeByte(TYPE_REJECT);
                payload.writeByte(r.code);
                payload.writeByte(0);
                payload.writeByte(0);
                payload.writeInt(0);
                payload.writeInt(0);
            } else {
                throw new IllegalArgumentException(
                    "Unknown handshake message: " + message.getClass());
            }

            if (payload.readableBytes() != HANDSHAKE_BYTES) {
                throw new IllegalStateException("Wrong handshake size");
            }
            out.add(payload);
            transferred = true;
        } finally {
            if (!transferred) {
                payload.release();
            }
        }
    }
}
~~~

`HandshakeMessageEncoder` handles only POJOs implementing the marker interface. Application `String` messages do not match the type and pass onward to the appropriate outbound handler. Output ByteBuf ownership transfers to the outbound pipeline once added to `out`.

### 8.2. MessageToMessageDecoder

This decoder remains in the pipeline only until the handshake completes. It requires exactly 16 bytes, validates magic/type/reserved fields, and emits POJOs:

~~~java
final class HandshakeMessageDecoder
        extends MessageToMessageDecoder<ByteBuf> {
    @Override
    protected void decode(ChannelHandlerContext ctx, ByteBuf in,
                          List<Object> out) {
        if (in.readableBytes() != HANDSHAKE_BYTES) {
            throw new CorruptedFrameException(
                "Invalid handshake payload size");
        }
        if (in.readInt() != MAGIC) {
            throw new CorruptedFrameException("Invalid handshake magic");
        }

        int type = in.readUnsignedByte();
        int a = in.readUnsignedByte();
        int b = in.readUnsignedByte();
        int c = in.readUnsignedByte();
        int capabilities = in.readInt();
        int maxPayload = in.readInt();

        switch (type) {
            case TYPE_HELLO:
                if (b > c || maxPayload < 1
                        || maxPayload > MAX_APPLICATION_PAYLOAD) {
                    throw new CorruptedFrameException("Invalid HELLO");
                }
                out.add(new Hello(a, b, c, capabilities, maxPayload));
                break;
            case TYPE_WELCOME:
                if (c != 0 || maxPayload < 1
                        || maxPayload > MAX_APPLICATION_PAYLOAD) {
                    throw new CorruptedFrameException("Invalid WELCOME");
                }
                out.add(new Welcome(a, b, capabilities, maxPayload));
                break;
            case TYPE_READY:
                if (c != 0 || maxPayload < 1
                        || maxPayload > MAX_APPLICATION_PAYLOAD) {
                    throw new CorruptedFrameException("Invalid READY");
                }
                out.add(new Ready(a, b, capabilities, maxPayload));
                break;
            case TYPE_REJECT:
                if (b != 0 || c != 0
                        || capabilities != 0 || maxPayload != 0) {
                    throw new CorruptedFrameException("Invalid REJECT");
                }
                out.add(new Reject(a));
                break;
            default:
                throw new CorruptedFrameException(
                    "Unknown handshake message type: " + type);
        }
        // MessageToMessageDecoder auto-releases the input ByteBuf.
    }
}
~~~

`Reject` is a small POJO holding a `code` field. The decoder never forwards the source ByteBuf, so it does not retain it. When payload validation fails, `CorruptedFrameException` enters the pipeline error path; the application must close the Channel per policy.

### 8.3. Outer frame codec

~~~java
pipeline.addLast("frameDecoder",
    new LengthFieldBasedFrameDecoder(
        MAX_FRAME, 0, LENGTH_BYTES, 0, LENGTH_BYTES));
pipeline.addLast("framePrepender",
    new LengthFieldPrepender(LENGTH_BYTES));
pipeline.addLast("handshakeDecoder", new HandshakeMessageDecoder());
pipeline.addLast("handshakeEncoder", new HandshakeMessageEncoder());
~~~

`MAX_FRAME` is the example's hard cap for the entire connection. During handshake, valid control payloads must be exactly 16 bytes. After negotiation, `NegotiatedPayloadGuard` enforces the session-specific limit. Systems with very strict handshake limits can install a smaller frame decoder for the control phase and swap in the application decoder upon completion.

## 9. State handlers and non-blocking EventLoop timeouts

Each accepted Channel gets its own `ServerHandshakeHandler`; each client Channel gets its own `ClientHandshakeHandler`. These handlers maintain state, so **never share instances across Channels**.

### 9.1. EventLoop timeout

~~~java
private ScheduledFuture<?> timeoutTask;

private void startTimeout(ChannelHandlerContext ctx, long timeoutMillis) {
    timeoutTask = ctx.executor().schedule(() -> {
        if (state != State.ESTABLISHED && state != State.FAILED) {
            state = State.FAILED;
            ctx.fireExceptionCaught(
                new TimeoutException("Application handshake timed out"));
            ctx.close();
        }
    }, timeoutMillis, TimeUnit.MILLISECONDS);
}

private void cancelTimeout() {
    if (timeoutTask != null) {
        timeoutTask.cancel(false);
        timeoutTask = null;
    }
}
~~~

The task is scheduled on the Channel's executor, normally its EventLoop. It spawns no separate waiter thread and does not block the EventLoop. This timeout bounds the **application handshake**, separate from TCP connect timeout or TLS handshake timeout.

### 9.2. Client: send HELLO, confirm WELCOME with READY

~~~java
final class ClientHandshakeHandler extends ChannelInboundHandlerAdapter {
    enum State { NEW, WAIT_WELCOME, WAIT_READY_WRITE, ESTABLISHED, FAILED }

    private final HandshakeConfig config;
    private State state = State.NEW;
    private ScheduledFuture<?> timeoutTask;

    ClientHandshakeHandler(HandshakeConfig config) {
        this.config = config;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        state = State.WAIT_WELCOME;
        timeoutTask = ctx.executor().schedule(() -> {
            if (state == State.WAIT_WELCOME
                    || state == State.WAIT_READY_WRITE) {
                state = State.FAILED;
                ctx.close();
            }
        }, 5, TimeUnit.SECONDS);

        Hello hello = new Hello(
            config.major, config.minMinor, config.maxMinor,
            config.capabilities, config.maxPayload);
        ctx.writeAndFlush(hello).addListener(f -> {
            if (!f.isSuccess()) {
                state = State.FAILED;
                ctx.close();
            }
        });
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (state != State.WAIT_WELCOME) {
            ReferenceCountUtil.release(msg);
            state = State.FAILED;
            ctx.close();
            return;
        }

        if (msg instanceof Reject) {
            state = State.FAILED;
            cancelTimeout();
            ctx.close();
            return;
        }
        if (!(msg instanceof Welcome)) {
            ReferenceCountUtil.release(msg);
            state = State.FAILED;
            ctx.close();
            return;
        }

        Welcome welcome = (Welcome) msg;
        try {
            validateWelcome(welcome, config);
        } catch (IllegalArgumentException invalid) {
            state = State.FAILED;
            cancelTimeout();
            ctx.close();
            return;
        }

        state = State.WAIT_READY_WRITE;
        Ready ready = new Ready(
            welcome.major, welcome.selectedMinor,
            welcome.capabilities, welcome.maxPayload);
        ctx.writeAndFlush(ready).addListener(f -> {
            if (!f.isSuccess()) {
                state = State.FAILED;
                cancelTimeout();
                ctx.close();
                return;
            }
            state = State.ESTABLISHED;
            cancelTimeout();
            finishHandshakePipeline(ctx, welcome);
        });
    }

    private void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        if (state != State.ESTABLISHED) state = State.FAILED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        state = State.FAILED;
        cancelTimeout();
        ctx.close();
    }
}
~~~

This snippet covers the core paths; production applications should standardize logging, reject reasons, close handling, and `exceptionCaught`. `finishHandshakePipeline(...)` fires `ProtocolReady` and removes handshake-only codecs/handlers as shown next.

### 9.3. Server: receive HELLO, send WELCOME, and await READY

~~~java
final class ServerHandshakeHandler extends ChannelInboundHandlerAdapter {
    enum State { WAIT_HELLO, NEGOTIATING, WAIT_READY, ESTABLISHED, FAILED }

    private final HandshakeConfig config;
    private State state = State.WAIT_HELLO;
    private Welcome selected;
    private ScheduledFuture<?> timeoutTask;

    ServerHandshakeHandler(HandshakeConfig config) {
        this.config = config;
    }

    @Override
    public void channelActive(ChannelHandlerContext ctx) {
        timeoutTask = ctx.executor().schedule(() -> {
            if (state == State.WAIT_HELLO
                    || state == State.NEGOTIATING
                    || state == State.WAIT_READY) {
                state = State.FAILED;
                ctx.close();
            }
        }, 5, TimeUnit.SECONDS);
        ctx.fireChannelActive();
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (state == State.WAIT_HELLO && msg instanceof Hello) {
            try {
                selected = negotiate((Hello) msg, config);
            } catch (IllegalArgumentException incompatible) {
                state = State.FAILED;
                cancelTimeout();
                ctx.writeAndFlush(new Reject(1))
                   .addListener(ChannelFutureListener.CLOSE);
                return;
            }

            state = State.NEGOTIATING;
            ctx.writeAndFlush(selected).addListener(f -> {
                if (!f.isSuccess()) {
                    state = State.FAILED;
                    cancelTimeout();
                    ctx.close();
                    return;
                }
                // Server still waits for client to confirm WELCOME with READY.
                state = State.WAIT_READY;
            });
            return;
        }

        if (state == State.WAIT_READY && msg instanceof Ready) {
            Ready ready = (Ready) msg;
            if (ready.major != selected.major
                    || ready.selectedMinor != selected.selectedMinor
                    || ready.capabilities != selected.capabilities
                    || ready.maxPayload != selected.maxPayload) {
                state = State.FAILED;
                cancelTimeout();
                ctx.close();
                return;
            }
            state = State.ESTABLISHED;
            cancelTimeout();
            finishHandshakePipeline(ctx, selected);
            return;
        }

        ReferenceCountUtil.release(msg);
        state = State.FAILED;
        cancelTimeout();
        ctx.close();
    }

    private void cancelTimeout() {
        if (timeoutTask != null) {
            timeoutTask.cancel(false);
            timeoutTask = null;
        }
    }

    @Override
    public void channelInactive(ChannelHandlerContext ctx) {
        cancelTimeout();
        if (state != State.ESTABLISHED) state = State.FAILED;
        ctx.fireChannelInactive();
    }

    @Override
    public void exceptionCaught(ChannelHandlerContext ctx, Throwable cause) {
        state = State.FAILED;
        cancelTimeout();
        ctx.close();
    }
}
~~~

The server does not transition to `ESTABLISHED` immediately when the WELCOME write succeeds. It transitions to `WAIT_READY`, opening the application path only upon receiving a READY whose version, capabilities, and maxPayload match the sent WELCOME. The client sends READY only after validating WELCOME, and emits `ProtocolReady` and application data only after the READY write completes locally. TCP preserves byte order, so the server receives READY before any subsequent application frames on the same Channel.

READY confirms that the client received and accepted the server's selection. It is not an ACK for individual business requests; business operation confirmation still requires dedicated responses and request IDs.

### 9.4. Removing handshake-only handlers after completion

The handshake codec only understands 16-byte control messages. Keeping `HandshakeMessageDecoder` in the pipeline would misinterpret application payloads as handshake messages and reject them. Therefore, once negotiation finishes, remove the three handshake-only handlers:

~~~java
final class ProtocolReady {
    final int major;
    final int minor;
    final int capabilities;
    final int maxPayload;

    ProtocolReady(Welcome w) {
        this.major = w.major;
        this.minor = w.selectedMinor;
        this.capabilities = w.capabilities;
        this.maxPayload = w.maxPayload;
    }
}

static void finishHandshakePipeline(
        ChannelHandlerContext ctx, Welcome welcome) {
    // Fire event to downstream application/guard handlers.
    ctx.fireUserEventTriggered(new ProtocolReady(welcome));

    ChannelPipeline p = ctx.pipeline();
    p.remove("handshakeDecoder");
    p.remove("handshakeEncoder");
    p.remove("handshakeHandler");
}
~~~

`ProtocolReady` carries the negotiated parameters. Application handlers should not re-read HELLO or recompute the intersection.

### 9.5. Guard blocking application payloads before and after handshake

The outer frame decoder enforces the hard cap. A guard positioned behind the handshake handler enforces **negotiatedMaxPayload** per Channel and blocks application data if the handshake has not finished:

~~~java
final class NegotiatedPayloadGuard extends ChannelDuplexHandler {
    private int maxPayload = -1; // -1: not yet ESTABLISHED.

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof ProtocolReady) {
            maxPayload = ((ProtocolReady) evt).maxPayload;
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    public void channelRead(ChannelHandlerContext ctx, Object msg) {
        if (msg instanceof ByteBuf) {
            ByteBuf b = (ByteBuf) msg;
            int size = b.readableBytes();
            if (maxPayload < 1 || size > maxPayload) {
                ReferenceCountUtil.release(msg);
                ctx.close();
                return;
            }
        }
        ctx.fireChannelRead(msg);
    }

    @Override
    public void write(ChannelHandlerContext ctx, Object msg,
                      ChannelPromise promise) {
        if (msg instanceof ByteBuf) {
            ByteBuf b = (ByteBuf) msg;
            int size = b.readableBytes();
            if (maxPayload < 1 || size > maxPayload) {
                ReferenceCountUtil.release(msg);
                promise.tryFailure(
                    new TooLongFrameException("Negotiated payload limit"));
                return;
            }
        }
        ctx.write(msg, promise);
    }
}
~~~

The guard sits **after the handshake handler and before the application decoder/encoder** in pipeline order. Inbound ByteBufs pass through the guard before `StringDecoder` reads them. Outbound ByteBufs produced by `StringEncoder` flow backward through the guard before reaching `LengthFieldPrepender`. Handshake messages written from the handshake handler start outbound at that context and bypass the guard, so control frames are never mistaken for application payloads.

## 10. Complete pipeline and handler ordering

A child pipeline can be assembled in this order:

~~~java
static void installPipeline(ChannelPipeline p,
                            HandshakeConfig localConfig,
                            boolean client) {
    p.addLast("frameDecoder",
        new LengthFieldBasedFrameDecoder(
            MAX_FRAME, 0, 4, 0, 4));
    p.addLast("framePrepender",
        new LengthFieldPrepender(4));
    p.addLast("handshakeDecoder",
        new HandshakeMessageDecoder());
    p.addLast("handshakeEncoder",
        new HandshakeMessageEncoder());

    if (client) {
        p.addLast("handshakeHandler",
            new ClientHandshakeHandler(localConfig));
    } else {
        p.addLast("handshakeHandler",
            new ServerHandshakeHandler(localConfig));
    }

    p.addLast("payloadGuard", new NegotiatedPayloadGuard());
    p.addLast("stringDecoder", new StringDecoder(StandardCharsets.UTF_8));
    p.addLast("stringEncoder", new StringEncoder(StandardCharsets.UTF_8));
    p.addLast("application", client
        ? new ClientApplicationHandler()
        : new ServerApplicationHandler());
}
~~~

### Inbound before handshake completes

~~~text
HEAD
  -> frameDecoder
  -> handshakeDecoder
  -> handshakeHandler
  -> payloadGuard
  -> stringDecoder
  -> application
  -> TAIL
~~~

HELLO, WELCOME, and READY are decoded into POJOs and terminate at the handshake handler. The guard has not received `ProtocolReady` yet, so any application ByteBuf arriving before READY is accepted gets rejected.

### Outbound when sending HELLO/WELCOME/READY

~~~text
handshakeHandler
  -> handshakeEncoder
  -> framePrepender
  -> HEAD
~~~

### Outbound after handshake succeeds

~~~text
application
  -> stringEncoder
  -> payloadGuard
  -> framePrepender
  -> HEAD
~~~

Outbound travels backward from Tail to Head. Therefore `framePrepender` is added before `stringEncoder` in pipeline order so `StringEncoder` runs before the prepender receives the ByteBuf.

### Why must the handshake decoder be removed?

Once READY is accepted, subsequent frames carry application payloads. If the handshake decoder remained ahead of the payload guard, it would attempt to read control magic/types from application data and close the Channel. Removing handshake-only codecs provides a clean phase transition.

An alternative design uses a single **stateful protocol decoder** handling both control and application messages by state; that works for complex protocols, provided control state is kept separate from business state and all transitions are tested.

## 11. Client and server application handlers run only after ProtocolReady

The client can send its first request upon receiving `ProtocolReady`:

~~~java
final class ClientApplicationHandler extends SimpleChannelInboundHandler<String> {
    private boolean ready;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof ProtocolReady) {
            ProtocolReady readyInfo = (ProtocolReady) evt;
            ready = true;
            System.out.println("Negotiated minor=" + readyInfo.minor);
            ctx.writeAndFlush("PING");
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String response) {
        if (!ready) {
            ctx.close();
            return;
        }
        System.out.println("Response: " + response);
    }
}
~~~

The server application handler processes messages after the guard enforces the negotiated payload limit:

~~~java
final class ServerApplicationHandler
        extends SimpleChannelInboundHandler<String> {
    private boolean ready;

    @Override
    public void userEventTriggered(ChannelHandlerContext ctx, Object evt) {
        if (evt instanceof ProtocolReady) {
            ready = true;
        }
        ctx.fireUserEventTriggered(evt);
    }

    @Override
    protected void channelRead0(ChannelHandlerContext ctx, String request) {
        if (!ready) {
            ctx.close();
            return;
        }
        String response = "PING".equals(request) ? "PONG" : "ERR";
        ctx.writeAndFlush(response)
           .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
    }
}
~~~

This is a text application protocol example to keep the focus on the handshake. Real systems should use structured message objects with **request ID, type, version, and validation** instead of raw String commands.

## 12. How can capability negotiation alter behavior?

Enable a feature only after both server and client select it. Examples:

| Capability | When selected | When not selected |
| --- | --- | --- |
| **COMPRESSION** | Both sides agree on algorithm, dictionary, and decompressed size limit | Send uncompressed payloads |
| **HEARTBEAT** | Both sides use defined ping/pong and timeout rules | Do not send protocol heartbeats |
| **MULTIPLEX** | Multiple concurrent requests on one Channel, requiring stream/request IDs | Serialize requests under default rules |
| **CHECKSUM** | Enable checksum per defined algorithm and byte coverage | Rely on default integrity mechanism, e.g., TLS |
| **BATCHING** | Pack multiple messages using batch format | Send each message individually |

### Dependent features

Some capabilities are valid only when another feature is enabled—for example, MULTIPLEX requires REQUEST_ID. The server must not merely bitwise-AND flags if the resulting combination is invalid.

You can validate dependencies:

~~~java
static boolean validSelection(int caps) {
    boolean multiplex = (caps & CAP_MULTIPLEX) != 0;
    boolean requestId = (caps & CAP_REQUEST_ID) != 0;
    return !multiplex || requestId;
}
~~~

After computing the intersection, the server must verify `validSelection(selectedCapabilities)`. If invalid, drop the optional dependent feature per a deterministic policy or reject if it was mandatory.

### Never infer capabilities by guessing

Never turn on compression just because a client sends compressible-looking payloads. Never infer heartbeats from Channel inactivity. **Capabilities are an explicitly agreed contract**, and per-request usage may still require message-level metadata.

## 13. Security: downgrades, spoofing, and handshake bounds

Handshakes travel across the network, so every field must be treated as untrusted input.

### 13.1. Downgrade attacks

An intermediary may try to tamper with HELLO/WELCOME to force both sides onto an older version or disable a security capability.

Countermeasures:

- Perform negotiation inside an **authenticated TLS session** whenever possible.
- Client verifies WELCOME falls inside its offered version range and capabilities are a subset of its proposal.
- Server selects only from the intersection and never forces features the client did not offer.
- Never silently fall back to a weaker major version.
- If the protocol signs or MACs the handshake, bind the entire transcript plus nonce/session identity.

**Capability negotiation is not authentication.** HELLO states which features a client supports, not who the client is.

### 13.2. TLS and ALPN

When using TLS:

1. TCP connect/accept.
2. TLS handshake and certificate verification.
3. Application HELLO/WELCOME/READY inside the encrypted channel, if separate negotiation is needed.
4. Only then permit application requests.

If ALPN already selected the protocol identifier, the application handshake must not renegotiate a conflicting protocol name. It can still negotiate **versions and capabilities within that selected protocol**.

### 13.3. Block early application data

Before ESTABLISHED, accept only valid control messages matching the current state. If an application frame arrives before READY completes:

- Do not pass it to business handlers.
- Do not buffer it in an unbounded queue waiting for the handshake.
- Release the buffer if a handler drops it.
- Close the Channel or send REJECT per policy.

The guard in this lesson initializes `maxPayload=-1` before `ProtocolReady` to reject early data.

### 13.4. Resource limits

- Set hard caps on control frames and application frames.
- Keep handshake timeouts short, separate from TLS timeouts.
- Cap the number of connections with incomplete handshakes.
- Cap bytes and messages held in cumulation/queues.
- Reject repeated HELLO messages so clients cannot reset timeouts or mutate state.
- Log reject codes and Channel IDs; never log secrets or sensitive payloads.
- Rate-limit new connections and protocol errors per IP/identity where appropriate.

### 13.5. Replay and session binding

If a handshake only selects versions and capabilities without establishing authentication state, replay may have limited business impact but can still cause repeated connection setup. When a handshake includes authentication, key exchange, session tokens, or nonces, enforce replay protection and bind the transcript to TLS session/peer identity.

Never rely on a client-supplied nonce as replay protection unless the server checks uniqueness, freshness, or valid signatures/MACs.

## 14. Error handling and lifecycle

A solid state machine defines outcomes for every scenario:

| Event | Current state | Recommended handling |
| --- | --- | --- |
| Valid HELLO | Server WAIT_HELLO | Compute WELCOME, write, and move to WAIT_READY after local write completion |
| Unsupported major in HELLO | Server WAIT_HELLO | REJECT then close |
| No common minor version | Server WAIT_HELLO | REJECT then close |
| Non-HELLO message | Server WAIT_HELLO | Release if needed, close |
| Non-READY message | Server WAIT_READY | Release if needed, close |
| Valid WELCOME | Client WAIT_WELCOME | Validate selection, send READY, await local write completion |
| Valid READY | Server WAIT_READY | Verify exact match, move to ESTABLISHED |
| READY write succeeded | Client WAIT_READY_WRITE | Move to ESTABLISHED and fire ProtocolReady |
| WELCOME picks out-of-range version | Client WAIT_WELCOME | Reject peer, close |
| REJECT | Client WAIT_WELCOME | Record error code, close |
| Application data pre-handshake | Not ESTABLISHED | Do not forward to business; close |
| Handshake timeout | WAIT_HELLO/NEGOTIATING/WAIT_READY/WAIT_WELCOME/WAIT_READY_WRITE | FAILED and close |
| WELCOME write failure | Server NEGOTIATING | FAILED, close |
| READY write failure | Client WAIT_READY_WRITE | FAILED, close |
| Channel inactive | Any state | Cancel timer, clean up pending resources |
| Decoder/magic/size error | Any pre-handshake state | Exception path, close |

### Closing the Channel mid-handshake

Override `channelInactive` to cancel timers and notify waiting components:

~~~java
@Override
public void channelInactive(ChannelHandlerContext ctx) {
    cancelTimeout();
    if (state != State.ESTABLISHED) {
        state = State.FAILED;
    }
    ctx.fireChannelInactive();
}
~~~

Never leave a `ChannelPromise` or `CompletableFuture` representing `connect + handshake` hanging indefinitely. If an application API returns a future for the full handshake, complete it on success, rejection, timeout, and channel close.

### WriteFuture is not a peer ACK

When the server writes WELCOME and `writeFuture` succeeds, the server only transitions to `WAIT_READY`; that does not prove the client received or accepted the selection. The client must **receive, decode, validate WELCOME, and send READY**. The server fires `ProtocolReady` only after a valid READY arrives; the client fires `ProtocolReady` after the READY write completes locally. Likewise, a successful HELLO write does not mean the server accepted it.

To confirm the server processed a post-handshake request, you need a business response/ACK with a request ID; never substitute `writeFuture`.

## 15. UDP and handshakes

UDP lacks TCP connection state, so handshakes must be designed around **datagrams and session identity**:

- Each HELLO/CHALLENGE/ACCEPT is a `DatagramPacket`.
- Nonces, cookies, or tokens may be needed to avoid allocating state for spoofed source addresses.
- Datagrams can be lost, duplicated, or reordered; handshakes need sequencing/idempotency and retries.
- Cap control datagram sizes to prevent IP fragmentation.
- Never send a large reply in response to a small HELLO if amplification is possible.
- Sender address alone does not prove peer identity.

A UDP handshake state machine needs TTLs and session-map cleanup; never allocate unbounded state for every address sending HELLO. For protocols needing reliability and congestion control, consider QUIC or an established transport instead of reimplementing everything over raw UDP.

## 16. Testing negotiation logic with JUnit 5

The pure `negotiate(...)` function needs no sockets:

~~~java
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class HandshakeNegotiationTest {
    private static final int HEARTBEAT = 1 << 1;
    private static final int MULTIPLEX = 1 << 2;

    @Test
    void choosesHighestCommonMinorAndCapabilityIntersection() {
        HandshakeConfig server =
            new HandshakeConfig(1, 1, 2,
                HEARTBEAT | MULTIPLEX, 32768);
        Hello hello = new Hello(
            1, 0, 3,
            HEARTBEAT | MULTIPLEX | (1 << 5),
            65536);

        Welcome welcome = negotiate(hello, server);
        assertEquals(1, welcome.major);
        assertEquals(2, welcome.selectedMinor);
        assertEquals(HEARTBEAT | MULTIPLEX, welcome.capabilities);
        assertEquals(32768, welcome.maxPayload);
    }

    @Test
    void rejectsWhenNoMinorVersionIntersects() {
        HandshakeConfig server =
            new HandshakeConfig(1, 0, 1, 0, 1024);
        Hello hello = new Hello(1, 2, 3, 0, 1024);
        assertThrows(IllegalArgumentException.class,
            () -> negotiate(hello, server));
    }

    @Test
    void rejectsDifferentMajorVersion() {
        HandshakeConfig server =
            new HandshakeConfig(2, 0, 3, 0, 1024);
        Hello hello = new Hello(1, 0, 3, 0, 1024);
        assertThrows(IllegalArgumentException.class,
            () -> negotiate(hello, server));
    }

    @Test
    void clientRejectsCapabilitiesItDidNotOffer() {
        HandshakeConfig client =
            new HandshakeConfig(1, 0, 2, HEARTBEAT, 4096);
        Welcome invalid = new Welcome(
            1, 1, HEARTBEAT | MULTIPLEX, 2048);
        assertThrows(IllegalArgumentException.class,
            () -> validateWelcome(invalid, client));
    }
}
~~~

These tests verify version intersection, capability intersection, max payload, and client-side selection validation. If the protocol adds `requiredCapabilities`, add tests for missing required bits.

## 17. Testing codecs and state transitions with EmbeddedChannel

### 17.1. Testing control message encoding

The outbound pipeline must append the handshake payload and then the outer length prefix:

~~~java
EmbeddedChannel encoder = new EmbeddedChannel(
    new LengthFieldPrepender(4),
    new HandshakeMessageEncoder());
~~~

Calling `writeOutbound(hello)`, `writeOutbound(welcome)`, `writeOutbound(ready)`, and `writeOutbound(reject)` traverses backward from Tail: **HandshakeMessageEncoder** runs first, then **LengthFieldPrepender**. Each control message must produce a 16-byte payload; `EmbeddedChannel` may emit two separate ByteBufs: header and payload.

Tests should:

1. Read the header and verify length = 16.
2. Read the payload and verify magic, type, version, capabilities, and the corresponding message type.
3. Combine the two buffers into a single wire buffer using explicit indexed copy overloads if feeding into a decoder.
4. Release header, payload, and wire buffers per ownership rules.

### 17.2. Decoding and round trip

~~~java
EmbeddedChannel decoder = new EmbeddedChannel(
    new LengthFieldBasedFrameDecoder(20, 0, 4, 0, 4),
    new HandshakeMessageDecoder());
~~~

Feed a wire buffer with length=16 and a HELLO, WELCOME, READY, or REJECT payload. `readInbound()` must return the matching POJO with identical fields. `MessageToMessageDecoder` auto-releases the input frame ByteBuf; control message POJOs need no release.

### 17.3. Testing the state machine

With the full pipeline installed in `EmbeddedChannel`, test:

- Server receives valid HELLO → sends WELCOME → `WAIT_READY`; receives matching READY → fires `ProtocolReady`.
- Client receives valid WELCOME → sends READY; READY write succeeds → fires `ProtocolReady`.
- Server receives incompatible major/version → sends REJECT and closes.
- Client receives WELCOME with unoffered capability → closes.
- Application frame arriving before READY → never reaches business handler.
- Timeout → Channel closes and application connect future fails.
- Channel closes during `NEGOTIATING`/`WAIT_READY`/`WAIT_READY_WRITE` → timer canceled and `ProtocolReady` never fires.

**Never use sleep in tests to wait for timeouts.** Inject very short timeouts or abstract the scheduler/clock for deterministic control; inspect state using `runScheduledPendingTasks()` within the capabilities of `EmbeddedChannel` and your test framework.

### 17.4. Limitations of EmbeddedChannel

`EmbeddedChannel` verifies pipeline and state logic in memory. It does not prove:

- Real TCP connect/accept behavior.
- Real TLS certificates, cipher suites, or ALPN handshakes.
- Packet loss, UDP replay, NAT, or amplification.
- EventLoop latency under load.
- Exact OS/scheduler timeout precision in production.

Those aspects require integration tests over real sockets, test TLS certificates, and load/soak tests.

## 18. Application handshake design checklist

Before shipping a protocol to production, verify:

| Area | Questions |
| --- | --- |
| **Framing** | Do HELLO/WELCOME/READY have explicit formats, bounded lengths, magic, and type? |
| **Version** | Do major/minor ranges have clear compatibility and fallback rules? |
| **Capabilities** | Are optional, required, and unknown bits strictly defined? |
| **Limits** | Are maxPayload, maxFrame, concurrent requests, and timeouts bounded? |
| **State** | Is state per Channel, ordered, and rejecting duplicate HELLO messages? |
| **Pipeline** | Are handshake decoders removed or switched after completion? |
| **Ownership** | Are rejected/dropped buffers released and forwarded buffers free of double-release? |
| **Security** | Are TLS/authentication, downgrade protection, and nonce/session binding appropriate? |
| **Lifecycle** | Do timeouts, closes, write failures, and executor rejections clean up properly? |
| **Observability** | Are version, selected capabilities, reject codes, duration, and Channel ID logged? |
| **Testing** | Are mismatches, malformed frames, partial/coalesced frames, early data, and timeouts tested? |

## 19. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating TCP connect success as application ready | Sends requests before server understands protocol | Signal readiness only after valid READY |
| Missing handshake timeout | Peers hold Channels and state indefinitely | Per-Channel timer, close on expiry |
| Picking server's highest version without checking client | Both peers use different semantics | Select within intersection range |
| Client failing to validate WELCOME | Server could pick unoffered features/versions | Verify selection is a subset within range |
| Enabling every capability client sends | Uses features server does not actually support | Intersect with supported mask |
| Not separating required vs. optional capabilities | Connection succeeds missing critical features | Add required mask or reject explicitly |
| Leaving handshake decoder active after ESTABLISHED | Application payloads fail control parsing | Remove or switch stateful decoder |
| Sharing one mutable handshake handler | Channel states overwrite each other | Instantiate separate handler per Channel |
| Allowing application data before READY | Bypasses negotiation, corrupts parser state | Guard before business logic |
| Silent fallback to older version | Downgrades or hard-to-trace bugs | Explicit, guarded fallback policy |
| Logging exceptions without Channel ID/version | Hard to diagnose mismatches | Log state, selected version, reject code |
| Blocking EventLoop waiting for handshake | Delays other Channels on same EventLoop | Async listeners and scheduled timeouts |
| Treating WELCOME writeFuture as client ACK | Server assumes peer accepted without proof | Wait for READY confirming selection |
| Negotiating compression without output cap | Decompression bomb / memory exhaustion | Cap both compressed and decompressed sizes |
| Unbounded UDP session map | State exhaustion | TTLs, cookies/challenges, and rate limits |

## 20. Practice exercises

### Exercise A — Design a version range

The client supports major 1, minor 1–4. The server supports major 1, minor 2–3. Determine the selected version. Then change the server to major 2 and explain why it must not automatically drop to a lower minor of major 1.

### Exercise B — Capability intersection

The client supports `COMPRESSION | HEARTBEAT | MULTIPLEX`; the server supports `HEARTBEAT | MULTIPLEX`. Compute the selected mask. Then mark COMPRESSION as required and design the reject path.

### Exercise C — Payload limits

The client proposes 64 KiB; the server permits 16 KiB. Calculate `negotiatedMaxPayload` and `maxFrameLength` with a 4-byte header. Write an inbound/outbound guard enforcing the selected limit.

### Exercise D — Fix the state machine

A `ServerHandshakeHandler` receives HELLO, sends WELCOME, and immediately moves to ESTABLISHED without waiting for READY. Identify the bug and fix it so the server opens the application path only after receiving a matching READY, and the client sends READY only after validating WELCOME.

### Exercise E — Block pre-handshake application data

Use `EmbeddedChannel` to send an application frame before HELLO and before READY. Verify the business handler receives no message. Then send valid HELLO/WELCOME/READY and verify requests arrive only after `ProtocolReady`.

### Exercise F — Timeouts and close

Design tests for: client missing WELCOME for 5 seconds, client READY write failure, server timing out waiting for READY, and Channel closing while a timer is pending. Verify timers are canceled, futures complete, and no messages leak.

### Exercise G — TLS and ALPN

A service supports `h2` and `my-protocol/1`. Identify what should be negotiated via ALPN and what belongs in application HELLO/WELCOME. Analyze the risks if the application handshake runs before TLS authentication finishes.

### Exercise H — UDP handshake

Design a HELLO/CHALLENGE/RESPONSE/ACCEPT flow with nonces or cookies, TTLs, and retries. Explain how to mitigate state exhaustion, replay, and amplification.

### Self-assessment questions

1. How does TCP connect success differ from TLS handshake success?
2. What information does the application handshake establish?
3. What does READY confirm that WELCOME's writeFuture does not?
4. Why must state be stored per Channel?
5. What semantics should major and minor versions carry?
6. How is the intersecting version range computed?
7. Why must the client validate WELCOME?
8. Which operation computes capability intersection?
9. How do required capabilities differ from optional capabilities?
10. How should unknown capability bits be handled?
11. How does `maxPayload` differ from `maxFrameLength`?
12. When should TLS ALPN be used instead of an application handshake?
13. Why must handshake timeouts never block the EventLoop?
14. Why remove handshake decoders after reaching ESTABLISHED?
15. How should application data arriving before READY be handled?
16. Does WELCOME's `writeFuture` success prove the client received it?
17. How can downgrade attacks manipulate versions or capabilities?
18. Why does compression require a post-decompression size limit?
19. How does a UDP handshake differ from a TCP handshake?
20. What does `EmbeddedChannel` prove and what does it not prove?

**Completion criteria:** Learners can design a per-Channel handshake state machine, negotiate versions/capabilities/limits deterministically, open the application path only after both peers accept the configuration, defend against timeouts and downgrades, and test codecs/state transitions with `EmbeddedChannel`.

## 21. References

- **Netty 4.1 — ChannelPipeline:** https://netty.io/4.1/api/io/netty/channel/ChannelPipeline.html — inbound/outbound handler ordering.
- **Netty 4.1 — ChannelFuture:** https://netty.io/4.1/api/io/netty/channel/ChannelFuture.html — completion of connect/write/close.
- **Netty 4.1 — ChannelHandlerContext:** https://netty.io/4.1/api/io/netty/channel/ChannelHandlerContext.html — scheduling tasks on executors and propagating events.
- **Netty 4.1 — LengthFieldBasedFrameDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldBasedFrameDecoder.html — bounded length-prefixed framing.
- **Netty 4.1 — LengthFieldPrepender:** https://netty.io/4.1/api/io/netty/handler/codec/LengthFieldPrepender.html — outbound frame length prefixing.
- **Netty 4.1 — MessageToMessageDecoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageDecoder.html — control payload decoding and input ownership.
- **Netty 4.1 — MessageToMessageEncoder:** https://netty.io/4.1/api/io/netty/handler/codec/MessageToMessageEncoder.html — handshake message encoding.
- **Netty 4.1 — SslHandler:** https://netty.io/4.1/api/io/netty/handler/ssl/SslHandler.html — TLS `handshakeFuture` and TLS pipeline.
- **Netty 4.1 — EmbeddedChannel:** https://netty.io/4.1/api/io/netty/channel/embedded/EmbeddedChannel.html — in-memory testing of pipelines and state.
- **RFC 7301 — TLS Application-Layer Protocol Negotiation (ALPN):** https://www.rfc-editor.org/rfc/rfc7301 — negotiating protocol identifiers inside TLS.
- **Netty Reference-counted objects:** https://netty.io/wiki/reference-counted-objects.html — ownership, retain, and release.
