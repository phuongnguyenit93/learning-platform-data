# Distinguishing Transport Protocols from Application Protocols

## 1. Why Distinguish Between the Two Protocol Layers?

When writing a TCP server in Netty, developers frequently encounter terms such as **TCP**, **UDP**, **HTTP**, **WebSocket**, **DNS**, and **custom binary protocols**. All participate in exchanging data over a network, yet they answer different questions:

- **Transport protocol** answers: *How is data moved between processes on two machines?* Does it establish a connection? Does it guarantee ordering, retransmit lost data, control flow, or preserve datagram boundaries?
- **Application protocol** answers: *What do those bytes mean to both sides?* What constitutes a complete request, what command types exist, what is the message layout, and what do replies and error codes mean?

In the **RUNTIME_NETWORK_ENGINE_NETTY** module, distinguishing these two layers dictates how you choose `Channel`s, TCP/UDP transports, codecs, pipeline handlers, `ByteBuf` usage, and backpressure mechanisms. **Netty provides tools to move and process bytes over the network; the application must still define or properly implement the protocol agreed upon by both sides.**

For example, TCP can deliver all bytes in the exact right order, yet TCP has no idea that `LOGIN alice` is a login request, cannot verify a password, and does not know when a business message ends.

## 2. Placing Both Layers in the Network Model

A simplified view following the TCP/IP architecture:

~~~text
Application                      HTTP, DNS, MQTT, WebSocket,
                                custom binary protocols, ...
             |
             v
Transport protocol               TCP or UDP
             |
             v
Network                          IP (addressing and packet routing)
             |
             v
Link / Physical                  Ethernet, Wi-Fi, ...
~~~

In this model:

1. **IP** delivers packets toward a destination IP address across networks; IP itself defines neither business commands nor socket ports.
2. **TCP/UDP** uses **ports** to distinguish application endpoints on a host. A TCP connection is commonly identified by the 4-tuple of source IP, source port, destination IP, and destination port.
3. **Application protocol** uses the transported data to exchange messages understood by both client and server.

Typical path of an HTTP request under HTTP/1.1 or HTTP/2:

~~~text
HTTP request (method, path, headers, body)
               |
          [TLS if HTTPS]
               |
        TCP byte stream
               |
              IP
               |
     Ethernet / Wi-Fi / ...
~~~

The receiver works in reverse: receives network packets, reconstructs the TCP byte stream, decrypts TLS if present, and then parses HTTP syntax. No layer "knows" all the rules on behalf of another layer.

**Scope limitation of the diagram:** this is a common illustration, not a rule that every application protocol runs directly over TCP/UDP. For example, HTTP/3 runs over **QUIC**, while QUIC runs over UDP and provides many capabilities typically associated with a transport layer. QUIC therefore needs a more detailed multi-layer diagram.

## 3. What Does the Transport Protocol Do?

### 3.1. TCP: Ordered, Reliable Byte Stream

TCP (Transmission Control Protocol) is a **connection-oriented** transport protocol. Key traits:

- Establishes a connection before exchanging application data, typically via a TCP handshake.
- Provides a **continuous, ordered byte stream**: on the receiving side, the application reads bytes ordered by TCP.
- Uses acknowledgments, retransmissions, and congestion control to provide reliable delivery while the connection remains active. If unrecoverable errors occur, the connection can close or error out; TCP **does not guarantee every send succeeds forever**.
- Provides **flow control** so the sender does not overflow TCP's receive buffer, and **congestion control** to pace data injected into the network.

TCP **does not guarantee application message boundaries**. Suppose a client writes data twice:

~~~text
write("HELLO")
write("WORLD")
~~~

The server may receive the result split in many ways:

~~~text
read() -> "HELLOWORLD"
or
read() -> "HEL"
read() -> "LOWO"
read() -> "RLD"
or another split, as long as byte order is preserved
~~~

Therefore, the application must determine where each message ends: a delimiter (e.g., `\n`), fixed size, length prefix, or self-describing format.

> **Important distinction:** A TCP ACK confirms that the receiver's TCP stack received bytes per protocol mechanics. It does not prove the server decoded them, saved to a database, processed a payment, or succeeded at returning a business reply.

### 3.2. UDP: Sending Datagrams with Fewer Guarantees

UDP (User Datagram Protocol) is a transport protocol **without TCP-style connection setup**. Traits:

- Applications send individual **datagrams** to a destination IP and port.
- UDP preserves **datagram boundaries** at the send/receive interface: one datagram is one unit, never merged into a continuous byte stream like TCP.
- UDP by itself **does not guarantee** datagrams reach the destination, arrive in order, retransmit when lost, or deduplicate.
- UDP lacks general-purpose congestion control and reliability mechanisms like TCP; the application or a protocol layered atop UDP must add them when needed.

For example, a client sends three independent datagrams:

~~~text
send("A")   send("B")   send("C")
~~~

The server might receive `A, B, C`; or only `A, C`; or `B, A, C`; or even duplicates due to network or system factors. Never assume "calling send means the other side definitely received it."

When sending UDP, pay special attention to datagram size, MTU, IP fragmentation, and truncation if the receive buffer is too small. UDP is not automatically suited for "arbitrarily large packets." In Java NIO, `DatagramChannel` is an API for sending/receiving datagrams; in Netty, you can use `NioDatagramChannel` and `DatagramPacket`.

**No TCP connection** does not mean APIs lack a `connect()` operation for UDP: that call can configure a default peer address and filter incoming packets by peer, yet it does not create TCP's handshake, reliability, or byte stream.

### 3.3. Quick Comparison: TCP vs. UDP

| Property | TCP | UDP |
| --- | --- | --- |
| Data model | Byte stream | Datagram |
| Connection setup | Yes | No TCP-style connection handshake |
| Delivered data order | Ordered by byte | Datagram order not guaranteed |
| Retransmission on loss | Built-in retransmission | Not performed by UDP itself |
| Message boundaries | Does not preserve `write()` boundaries | Preserves datagram boundaries |
| Flow / congestion control | Built-in mechanisms | No equivalent inside UDP itself |
| Typical Netty classes | `NioSocketChannel`, `NioServerSocketChannel` | `NioDatagramChannel`, `DatagramPacket` |
| Example uses | HTTP/1.1, HTTP/2, SSH, custom TCP protocols | Classic DNS, UDP telemetry, transport substrate for QUIC |

These traits do not mean TCP is always better than UDP. For instance, a real-time protocol may prefer custom loss handling over waiting for TCP to retransmit stale bytes. Conversely, services needing complete, ordered bytes usually fit TCP or another reliable transport.

## 4. What Does the Application Protocol Do?

The **application protocol** defines how two sides represent and interpret messages. Depending on the problem, it specifies one or more of:

- **Syntax and structure:** where a message begins, its fields, data types, encoding, version, and length limits.
- **Semantics:** how `PING` differs from `LOGIN`; what `GET /orders/42` means; what status `404` or `401` signifies.
- **Interaction order:** which request the client sends first; whether the server can push proactive notifications; how application-level handshakes work.
- **Business errors:** malformed requests, unauthorized accounts, missing resources, or duplicate operations.
- **Identity and correlation:** request IDs, correlation IDs, session tokens, application-level confirmation mechanisms if needed.
- **Compatibility:** how fields are added, versions evolve, and capabilities are negotiated.

For example, HTTP/1.1 defines methods, paths, headers, status codes, and message formatting. TCP knows nothing about those concepts.

~~~http
GET /products/42 HTTP/1.1
Host: shop.example
Accept: application/json

~~~

This illustrates **application-layer request content**. On the wire, HTTP data is encoded as bytes and transported by lower layers. In HTTP/1.1, request headers end with an empty CRLF; body and length rules follow HTTP's format spec. TCP has no awareness of line breaks, statuses, or JSON.

An application protocol can also be **custom-designed**. For example, a device system defines:

~~~text
[4-byte payloadLength][1-byte messageType][payloadLength bytes payload]
~~~

That layout is an **application convention**, even when carried over TCP. If the length prefix were meant to cover `messageType + payload`, that must be stated explicitly because differing counts break codecs.

### Do Not Confuse "Application Protocol" with "Specific Application"

HTTP is an application protocol; an e-commerce website is an **application using HTTP**. DNS is an application protocol; a DNS resolver program is **software implementing DNS**. A protocol specifies the rules of exchange; libraries, frameworks, or servers are concrete **implementations**.

## 5. Comparing Responsibilities: Transport vs. Application

| Question | Transport protocol | Application protocol |
| --- | --- | --- |
| "Which process receives the data?" | Uses ports and endpoints | Often identifies a service, resource, or action within that endpoint |
| "Where does one message begin/end?" | TCP does not know; UDP preserves datagrams | Defines framing, parsers, and schemas per protocol |
| "What if data is lost?" | TCP has retransmission; UDP does not | May need request retries, response timeouts, idempotency, app-level ACKs |
| "Is this command valid?" | Unaware of commands | Validates syntax, version, required fields |
| "Is the sender allowed to do this?" | Does not determine business permissions | Application authentication and authorization |
| "Did the payment succeed?" | Unaware | Business status replies and corresponding guarantees |
| "What if the receiver is slow?" | TCP flow control; UDP lacks a built-in equivalent | Applies bounded queues, rate limits, appropriate backpressure |
| "Is it encrypted?" | Plain TCP/UDP does not encrypt content | Typically pairs with TLS/DTLS/QUIC or another security layer per design |

So when encountering the claim "TCP already guarantees reliability, so the app doesn't need retries," always ask **reliability at which level**. TCP can deliver bytes to the peer's TCP stack, yet the peer application might crash after reading bytes and before committing. Application-layer retries are sometimes still necessary, paired with request IDs and idempotency rules to avoid running operations twice.

## 6. The Relationship Is Not Always One-to-One

One application protocol can run over different transports, and one transport can carry many application protocols.

| Protocol or ecosystem | Common transport substrate | Key takeaway |
| --- | --- | --- |
| HTTP/1.1 | TCP (usually over TLS if HTTPS) | HTTP defines request/response; TCP carries bytes |
| HTTP/2 | TCP (usually over TLS on public Internet) | HTTP/2 adds app-layer streams and frames; still relies on TCP byte stream |
| HTTP/3 | QUIC over UDP | QUIC provides streams and reliability in its own layer atop UDP |
| Classic DNS | UDP **and** TCP | Cannot assume "DNS only uses UDP"; also DoT, DoH depending on deployment |
| SSH | TCP | SSH adds authentication, encryption, and logical channels over TCP |
| WebSocket | Usually runs over an upgraded HTTP connection on TCP/TLS; extensions exist for HTTP/2/3 | WebSocket defines message framing and bidirectional interaction |
| Standard Java gRPC | HTTP/2 over an appropriate transport (commonly TCP/TLS) | Stubs/RPC are high-level APIs; can use Netty underneath |
| Custom binary protocols | TCP or UDP per design | Application defines framing, message types, and needed reliability |

### Where Do TLS and QUIC Fit?

These are two common sources of confusion:

- **TLS** protects data with encryption and peer authentication per configuration. In HTTPS over TCP, TLS sits **between HTTP and TCP**. TCP itself does not provide TLS, and enabling TLS does not change the fact that HTTP is an application protocol.
- **QUIC** runs over UDP while providing transport capabilities such as secure connections, streams, retransmissions, flow control, and congestion control. QUIC integrates TLS 1.3 directly into its handshake and packet protection; do not think of HTTP/3 as "HTTP/2 + standard TLS + TCP." HTTP/3 uses QUIC.

Both stacks can be drawn as:

~~~text
HTTP/2  -> TLS (HTTPS) -> TCP -> IP
HTTP/3  -> QUIC (integrated TLS 1.3) -> UDP -> IP
~~~

Because intermediate protocols and technologies vary, the goal of a layered model is **understanding responsibilities**, not forcing every product into a single rigid box.

## 7. Direct Mapping to Netty Programming

Netty is an event-driven networking framework. When using Netty to write asynchronous clients/servers, we typically split two parts:

- **Transport and event loop:** `Channel` type (TCP/UDP), connections, I/O registration, reads/writes, lifecycle, and backpressure.
- **Pipeline and protocol handlers:** turning bytes/datagrams into application messages, validating structure, and running business logic.

### 7.1. TCP Channels Deliver a Byte Stream; Decoders Deliver Messages

In Netty 4.x, two common classes:

- `NioServerSocketChannel`: accepts incoming TCP connections for a server.
- `NioSocketChannel`: channel for an accepted TCP connection or a client-initiated connection.

When a channel reads data, we typically receive a `ByteBuf`. One `channelRead` **does not equal** one application message; a framing decoder is needed before processing.

Custom protocol example:

~~~text
Message:
[4-byte big-endian length = 4][4-byte UTF-8 "PING"]

Over TCP:
Read 1: [00 00 00 04 50 49]    (length + "PI")
Read 2: [4E 47]                ("NG")
~~~

The decoder must wait for all four payload bytes before emitting one `PING` message. In Netty, `LengthFieldBasedFrameDecoder` handles this job.

### 7.2. Netty Example: Receiving a Message Split Across Multiple Reads

The snippet below uses `EmbeddedChannel` to test a pipeline without opening real sockets. It uses Netty 4.x APIs; Netty modules must be on the classpath.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.LengthFieldBasedFrameDecoder;
import io.netty.handler.codec.string.StringDecoder;
import java.nio.charset.StandardCharsets;

public final class TcpFrameExample {
    public static void main(String[] args) {
        EmbeddedChannel channel = new EmbeddedChannel(
            // maxFrameLength, lengthFieldOffset, lengthFieldLength,
            // lengthAdjustment, initialBytesToStrip
            new LengthFieldBasedFrameDecoder(1024, 0, 4, 0, 4),
            new StringDecoder(StandardCharsets.UTF_8)
        );

        try {
            ByteBuf first = Unpooled.buffer();
            first.writeInt(4); // Payload is 4 bytes long.
            first.writeBytes(new byte[] {'P', 'I'});
            channel.writeInbound(first);

            String premature = channel.readInbound();
            System.out.println(premature); // null: no complete frame yet.

            channel.writeInbound(
                Unpooled.wrappedBuffer(new byte[] {'N', 'G'})
            );

            String message = channel.readInbound();
            System.out.println(message); // PING
        } finally {
            channel.finishAndReleaseAll();
        }
    }
}
~~~

In this configuration:

1. A 4-byte prefix sits at offset 0; its value is the **payload** length, excluding the prefix itself.
2. `initialBytesToStrip = 4` removes the 4 length bytes before passing the frame to `StringDecoder`.
3. The decoder stitches chunks arriving from separate reads. The application sees `PING` **only when** a full frame arrives.
4. `EmbeddedChannel` verifies codec/pipeline behavior, **not TCP retransmission or congestion control**.
5. `ByteBuf` can use reference counting; the example lets the decoder and `EmbeddedChannel` manage input ownership down the handler chain, cleaning up leftover messages via `finishAndReleaseAll()`.

With raw Java NIO `SocketChannel`, your team would have to store partial reads manually, parse prefixes, validate lengths, reassemble payloads, and manage per-connection buffers. Netty organizes that via decoders and pipelines; the length-prefix protocol itself remains an application choice.

### 7.3. UDP Channels Deliver Datagrams; Parsers Interpret Content

With Netty UDP, use `Bootstrap` paired with `NioDatagramChannel`. In the pipeline, handlers process individual `DatagramPacket`s:

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.socket.DatagramPacket;
import java.nio.charset.StandardCharsets;

public final class UdpAckHandler
        extends SimpleChannelInboundHandler<DatagramPacket> {

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, DatagramPacket packet) {
        // Decode content per custom application convention.
        String request =
            packet.content().toString(StandardCharsets.UTF_8);

        ByteBuf payload = Unpooled.copiedBuffer(
            "ACK:" + request, StandardCharsets.UTF_8
        );

        ctx.writeAndFlush(
            new DatagramPacket(payload, packet.sender())
        );
    }
}
~~~

This is an **illustrative handler** that must be attached to an active UDP channel pipeline to run. It sends back a datagram with `ACK:...` to the sender address, yet **creates no automatic reliability**: responses can be lost, duplicated, or reordered. In a real protocol, enforce payload limits, validate senders, guard against abuse, and define request IDs and retry rules if needed.

Here `SimpleChannelInboundHandler<DatagramPacket>` auto-releases the inbound message once `channelRead0()` returns. The handler only reads content during the callback; the response buffer is a new instance handed to the pipeline on `writeAndFlush()`.

### 7.4. Netty Can Implement Both Standard and Custom Protocols

If a server runs HTTP over Netty, the pipeline may contain an HTTP codec like `HttpServerCodec` and matching handlers:

~~~text
NioServerSocketChannel (TCP server)
   |
NioSocketChannel (per TCP connection)
   |
[SslHandler if HTTPS]
   |
HttpServerCodec / aggregation, HTTP framing
   |
HTTP business handler (request -> response)
~~~

In this pipeline, **TCP** moves bytes, **TLS** protects the session when enabled, the **HTTP codec** parses HTTP messages, and the business handler processes requests. Picking `NioSocketChannel` alone does not turn bytes into `HttpRequest`: you must add the proper codec and configuration.

Never copy a TCP/HTTP configuration onto a UDP channel expecting it to work. Channel types, inbound/outbound message types, framing traits, and error handling all differ.

## 8. Common Misconceptions

### Misconception 1: "Using TCP means I don't need to design message structure"

False. TCP does not preserve write boundaries. A custom TCP protocol still requires framing, encoding, versioning, and bounds checks. When using `LengthFieldBasedFrameDecoder`, enforce maximum frame size and length-field semantics to avoid reading/buffering excessive data.

### Misconception 2: "UDP is connectionless, so no UDP application can have sessions"

False. UDP has no TCP-style connection, yet an application protocol can still build **sessions**, tokens, sequence numbers, timers, deduplication, and per-peer state.

### Misconception 3: "HTTP is a transport protocol because it transfers data"

False. HTTP is an application protocol. It defines methods, paths, headers, statuses, and message content; the underlying transport can be TCP (HTTP/1.1, HTTP/2) or QUIC over UDP (HTTP/3).

### Misconception 4: "TCP ACK alone is enough business confirmation"

False. A TCP ACK and a `200 OK` response or `ORDER_COMMITTED` message prove different things. When avoiding duplicates matters, design idempotency keys, transaction IDs, retry timeouts, and commit states accordingly.

### Misconception 5: "Netty handles backpressure automatically for every case"

Insufficient. TCP has transport flow control; Netty offers `Channel.isWritable()`, `channelWritabilityChanged()`, and write-buffer watermarks to signal outbound write pressure. The application must still throttle inputs, cap queues, offload heavy work, and enforce overload policies. With UDP, UDP itself provides no TCP-like flow control.

### Misconception 6: "The application protocol dictates whether sockets block"

False. HTTP or a custom protocol describes message semantics; blocking sockets, non-blocking sockets, or the `EventLoop` model are I/O implementation choices. Netty enables asynchronous programming across suitable transports and codecs. Handlers must never inadvertently block the event loop with slow synchronous I/O or heavy computation.

### Misconception 7: "Having TCP or UDP means data is encrypted by default"

False. Base TCP and UDP do not encrypt payload contents. When confidentiality is needed, add an appropriate protection layer—such as TLS for TCP, DTLS for applicable UDP cases, or QUIC with its integrated security. Trust, certificates, authentication, and authorization must still be configured and verified separately.

## 9. How to Choose a Transport and Design a Protocol

Consider two different requirements:

**Scenario A — Device gateway sending ordered binary telemetry.** Devices open TCP connections and send `[length][type][payload]` messages. You can use Netty `NioServerSocketChannel`, frame decoders, codecs, business handlers, and `ByteBuf` management. If each message must take business effect exactly once, TCP alone is not enough: add request IDs, processing outcomes, idempotency, and recovery mechanisms.

**Scenario B — Devices sending independent location pings every second.** If losing an older ping is acceptable and network conditions allow, UDP may fit. You can use `NioDatagramChannel` and a datagram parser; the application handles timestamps, sequence numbers, sender addresses, size caps, and stale-packet discard rules. If every message must arrive, add upper-layer reliability or pick a more suitable transport.

Before designing, answer in order:

1. **Is the data a byte stream or independent datagrams?** Do you require ordering and delivery guarantees?
2. **What makes up an application message?** What are the framing, schema, command codes, version, encoding, and size limits?
3. **At which layer is success defined?** Queued to socket, bytes received by peer, or processed and committed by server?
4. **Who manages timeouts and retries?** Only the transport, or also business retries, idempotency, and deduplication?
5. **How are security and load handled?** TLS/QUIC, authentication, resource limits, backpressure, and avoiding event loop blocking?

## 10. Self-Check

**Question 1.** A client writes two 100-byte messages over TCP; is the server guaranteed to get exactly two `read()` calls of 100 bytes each?

**No.** TCP provides a byte stream and does not preserve application write boundaries. You need a decoder/framing.

**Question 2.** An application uses UDP, yet implements sequence numbers, retries, and application-defined ACKs. Is it still using UDP?

**Yes.** UDP remains the underlying transport. The added capabilities belong to the protocol layered on top of UDP.

**Question 3.** Accessing HTTPS over HTTP/2—does that make HTTP a transport protocol?

**No.** HTTP/2 is an application protocol, typically running over TLS and then TCP. TLS secures the exchange; TCP carries the bytes.

**Question 4.** When writing a Netty TCP server, is using `NioSocketChannel` enough to receive `HttpRequest` objects?

**Not yet.** You need an appropriate HTTP decoder/codec in the pipeline. The Channel provides the connection and I/O events; the codec produces HTTP messages.

**Question 5.** TCP reports a write succeeded—can you conclude the order was saved to the server's database?

**No.** I/O-layer write status is not equivalent to business processing confirmation. You need an application reply and retry/idempotency design matching requirements.

**Key takeaway:** **The transport protocol defines how data moves between endpoints; the application protocol defines how both sides understand and process that data.** In Netty, channels/event loops and transports handle data movement, while decoders/encoders and handlers implement message rules and business logic. Separating the two layers prevents TCP framing bugs, clarifies UDP's properties, and leads to more reliable, secure asynchronous systems.
