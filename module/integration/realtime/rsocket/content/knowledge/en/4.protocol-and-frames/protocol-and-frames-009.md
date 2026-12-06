# Framing Differences Between TCP and WebSocket

RSocket uses the same frame format at the protocol layer whether running on TCP or WebSocket. The difference lies in how the transport determines the boundaries of each frame over the network. TCP provides a continuous byte stream, so RSocket must prepend a length field so the receiver knows where a frame ends. WebSocket already provides message boundaries, so each RSocket frame is carried as the payload of a WebSocket binary message.

Understanding framing properly helps you read packet captures, handle partial reads, avoid bugs when multiple frames arrive in a single read, and distinguish RSocket frames from WebSocket frames or TCP segments.

## 1. RSocket Frames and Transport Boundaries

An RSocket frame is the protocol's unit of data. Depending on frame type, its contents may include:

- **Stream ID** to identify the interaction the frame belongs to; certain connection-control frames use stream ID 0.
- **Frame type and flags** to indicate whether it is `SETUP`, `KEEPALIVE`, `REQUEST_RESPONSE`, `REQUEST_STREAM`, `PAYLOAD`, `ERROR`, or another frame type.
- **Metadata and data** if that frame type carries a payload.

Frame contents and frame-type semantics belong to the RSocket protocol. The transport only needs to deliver the intact frame to the peer. However, how the transport tells the application "one complete frame has arrived" differs:

| Transport | RSocket frame boundary is determined by |
|---|---|
| TCP | A 3-byte length field preceding the frame |
| WebSocket | Payload length of a WebSocket binary message |

```mermaid
flowchart TD
    A[RSocket frame: stream ID, type, flags, payload] --> B{Transport}
    B -->|TCP| C[Prepend 3-byte length prefix]
    B -->|WebSocket| D[Place frame into binary message]
    C --> E[TCP byte stream]
    D --> F[WebSocket message]
```

Once extracted from the transport, RSocket frames share the exact same protocol structure. You do not need to change routes, stream IDs, or interaction models merely because an application switches from TCP to WebSocket.

## 2. RSocket Framing on TCP

TCP is a *byte stream* protocol. It guarantees byte ordering and retransmits lost data via TCP mechanisms, but does not preserve application write boundaries. One `write` on the sender does not correspond to one `read` on the receiver.

Therefore, RSocket over TCP places a **3-byte length prefix** before every frame. This field is a 24-bit unsigned integer in network byte order (*big-endian*) representing the length of the RSocket frame, **excluding the 3-byte length prefix itself**. In terms of representation, this field can describe up to `2^24 - 1` bytes; practical application limits are usually lower and should be configured explicitly.

```text
TCP byte stream

  3-byte length       RSocket frame
  +---------------+   +-----------------------------------+
  | 00 00 0A       |   | stream ID | type/flags | payload  |
  +---------------+   +-----------------------------------+
  <---------------- One framed unit ---------------------->

  3-byte length       Next RSocket frame
  +---------------+   +-----------------------------------+
  | 00 00 08       |   | stream ID | type/flags | payload  |
  +---------------+   +-----------------------------------+
```

In the diagram, `00 00 0A` illustrates a following frame of 10 bytes; `00 00 08` illustrates a subsequent frame of 8 bytes. These numbers only illustrate length encoding, not a complete protocol session.

### Why Is a Byte Accumulator Needed?

When reading from TCP, an application can encounter three situations:

1. **Partial read:** the buffer holds only part of the length prefix, or the prefix and part of a frame. The parser must retain the received bytes and wait for the next read.
2. **Exact read:** the buffer holds exactly one complete frame.
3. **Multi-frame read:** the buffer holds multiple frames back-to-back. The parser must loop to read each prefix and extract each frame.

For example, the sender writes two frames consecutively. The receiver might read 5 bytes on the first read, 20 bytes on the next, and the rest afterward. Those read boundaries are decided by the OS and transmission schedule, not RSocket frame boundaries.

Conceptual TCP parser algorithm:

```text
onTcpBytesReceived(newBytes):
    append newBytes to pendingBuffer

    while pendingBuffer has at least 3 bytes:
        length = readUnsigned24BitBigEndian(pendingBuffer[0..2])

        validate length against protocol and configured limits

        if pendingBuffer has fewer than 3 + length bytes:
            stop and wait for more bytes

        frame = remove 3-byte prefix and the next length bytes
        deliver frame to RSocket decoder
```

The parser removes the prefix only once the entire frame has arrived. If not enough bytes are present, it keeps the prefix and partial data intact to merge with the next read. If the buffer contains multiple frames, the loop continues until the remaining bytes cannot form a complete frame.

### Java Parser Example

The following code illustrates extracting frames from an accumulating `ByteBuffer`. The buffer is assumed to be in write mode right after reading new data from a socket. In production applications, manage buffer expansion, frame size limits, minimum frame validation, and turning protocol errors into connection errors.

```java
static List<byte[]> extractFrames(ByteBuffer pending) {
    List<byte[]> frames = new ArrayList<>();
    pending.flip();

    while (pending.remaining() >= 3) {
        pending.mark();

        int length = ((pending.get() & 0xFF) << 16)
                   | ((pending.get() & 0xFF) << 8)
                   |  (pending.get() & 0xFF);

        if (length == 0) {
            throw new IllegalArgumentException("Invalid RSocket frame length");
        }

        if (pending.remaining() < length) {
            pending.reset();
            break;
        }

        byte[] frame = new byte[length];
        pending.get(frame);
        frames.add(frame);
    }

    pending.compact();
    return frames;
}
```

`mark()` and `reset()` rewind back to the start of the prefix when the frame has not arrived in full. `compact()` retains unprocessed bytes and switches the buffer back to write mode so the next read appends to them. This example is not a full RSocket decoder: a production parser must also validate size against configured limits before allocating memory, handle undersized buffers, validate headers, and close the connection when malformed data arrives.

## 3. RSocket Framing on WebSocket

WebSocket operates over an HTTP handshake, then maintains a bidirectional channel. Unlike raw TCP, WebSocket is message-framed. RSocket leverages that boundary: **each RSocket frame is transmitted as the payload of one WebSocket binary message**.

```text
WebSocket connection

  Binary message 1
  +-----------------------------------------------------+
  | One RSocket frame: header and payload                |
  +-----------------------------------------------------+

  Binary message 2
  +-----------------------------------------------------+
  | Next RSocket frame                                   |
  +-----------------------------------------------------+
```

On WebSocket transport, do not prepend TCP's 3-byte length prefix to the RSocket frame. The WebSocket stack already knows the message payload length and hands the complete message to the RSocket layer. Thus, the decoder receiving a binary message payload passes those bytes directly to the RSocket frame decoder.

WebSocket defines both **WebSocket frames** and **WebSocket messages**. One message may travel in a single WebSocket frame or be split across multiple fragmented WebSocket frames (*fragmentation*). The WebSocket library reassembles fragments to deliver a complete message to the application. Hence, never assume one socket read equals one message or one WebSocket frame equals one RSocket frame.

RSocket over WebSocket uses binary messages. WebSocket text messages are not a valid encapsulation for RSocket frames. Applications should let the WebSocket library handle masking, fragmentation, payload length, and WebSocket wire-level details.

## 4. Distinguishing Three Commonly Confused Units

The word "frame" appears at multiple layers, yet they do not mean the same thing:

| Unit | Layer | Role |
|---|---|---|
| TCP segment | TCP/IP | Splits data into network transmission units; segment boundaries are not application message boundaries |
| WebSocket frame | WebSocket | Carries WebSocket data or control signals; multiple data frames can form one message |
| RSocket frame | RSocket | Carries a protocol event such as `SETUP`, `REQUEST_STREAM`, `PAYLOAD`, or `ERROR` |

Key relationships to remember:

- One RSocket frame on TCP can span multiple TCP segments or multiple `read` calls.
- One TCP `read` can contain multiple consecutive RSocket frames.
- One RSocket frame on WebSocket resides in one binary message; that message may be fragmented into multiple WebSocket frames underneath.
- TCP segments and WebSocket frames do not carry RSocket stream or request semantics.

For example, if a packet capture shows a TCP segment containing part of a length prefix and a few payload bytes, that is not a corrupted RSocket frame. The parser must wait for the full byte count declared by the length. Likewise, if a WebSocket message consists of multiple fragments, the WebSocket library reassembles the message before handing its payload to RSocket.

## 5. Comparing the Two Framing Approaches

| Aspect | RSocket over TCP | RSocket over WebSocket |
|---|---|---|
| Underlying transport | TCP byte stream | WebSocket bidirectional messages |
| RSocket frame boundary | 3-byte length prefix | Binary message boundary |
| Length representation | 24-bit unsigned big-endian integer; excludes prefix | Payload length provided by WebSocket |
| RSocket-specific transport prefix | Yes | Does not use TCP's 3-byte prefix |
| Multiple frames | Prefix/frame units back-to-back in byte stream | Multiple consecutive binary messages |
| Extraction | Parser accumulates bytes and splits by prefix | WebSocket library reassembles fragments and delivers message |
| WebSocket control | None | Has Ping/Pong/Close and HTTP handshake |
| RSocket frame structure | Identical | Identical |

The most important difference is where length comes from. Over TCP, RSocket reads length from the 3-byte transport framing prefix. Over WebSocket, length comes from the message boundary already handled by the WebSocket stack.

## 6. Different Kinds of Keepalive Are Not the Same

When analyzing realtime traffic, distinguish three mechanisms that may coexist:

| Mechanism | Layer | Meaning |
|---|---|---|
| TCP keepalive | TCP and OS | Probes an idle TCP connection to detect an unresponsive peer; behavior depends on OS configuration |
| WebSocket Ping/Pong | WebSocket | Control frames to check peer liveness and keep the WebSocket connection active |
| RSocket `KEEPALIVE` | RSocket | Protocol frame for RSocket connection keepalive; can carry a flag requesting peer reply |

WebSocket Ping/Pong is not RSocket `KEEPALIVE`, and TCP keepalive does not replace RSocket's `KEEPALIVE` frame. Each operates at a different layer. When deploying behind proxies, idle timeouts must align with the keepalive cadence the application actually uses.

## 7. Client Configuration: Same Interaction, Different Transport

In Spring, `RSocketRequester` provides an application-level API for making requests. Applications can choose TCP or WebSocket when creating the connection:

```java
Mono<RSocketRequester> tcpRequester = RSocketRequester.builder()
    .connectTcp("localhost", 7000);

Mono<RSocketRequester> websocketRequester = RSocketRequester.builder()
    .connectWebSocket(URI.create("ws://localhost:8080/rsocket"));
```

Once a requester is created, how you send a request to a route stays the same:

```java
Mono<OrderView> order = requester
    .route("orders.find")
    .data(new FindOrderRequest("ORD-1001"))
    .retrieveMono(OrderView.class);
```

Changing transport alters how the connection is established and framed at the transport layer. It does not change the `orders.find` route, the `request-response` interaction model, or business payload structure. Exact APIs may vary slightly depending on Spring Framework and RSocket connector versions.

## 8. Reading Packet Captures and Handling Framing Errors

When inspecting traffic, identify the transport first before interpreting bytes:

### For TCP

1. Confirm the TCP connection is established to the right host and port.
2. Follow the byte stream in order and read the 3-byte prefix to know the next frame's length.
3. Extract a frame only after receiving the full declared byte count.
4. Continue processing remaining bytes because one buffer can hold multiple frames.
5. Check for abnormal prefixes, lengths exceeding limits, or invalid frame headers; never allocate memory blindly from an unvalidated length value.

### For WebSocket

1. Confirm the HTTP handshake upgraded to WebSocket successfully.
2. Verify application data arrives as binary messages.
3. Read the entire message payload as one RSocket frame; do not strip 3 leading bytes using TCP rules.
4. Let the WebSocket library handle fragmentation, masking, and control frames.
5. If using `wss`, note that packet captures on encrypted segments will not show WebSocket payloads directly without TLS decryption.

| Symptom | Likely cause | Remediation |
|---|---|---|
| TCP parser frequently waits for more bytes | Data arrives across multiple reads; or prefix declares invalid length | Retain buffer and wait for bytes; validate prefix, frame limit, and stream sync |
| TCP parser produces frames too short or too long | Wrong byte order, including prefix in length, or buffer desync | Verify 24-bit big-endian and that length excludes the 3-byte prefix |
| A single TCP read is treated as one frame | False assumption about `read` boundaries | Use an accumulating parser driven by length prefix |
| WebSocket decoder strips first 3 bytes | Wrongly applying TCP framing rules | Pass the raw binary message payload as the RSocket frame |
| WebSocket receives text messages | Client or proxy sends wrong message type | Ensure transport sends binary messages |
| WebSocket handshake succeeds but RSocket reports frame errors | Malformed payload or protocol mismatch between sides | Inspect binary message, RSocket header, SETUP, and protocol version |

## 9. Minimal Testing Checklist

A framing test suite should cover both split data and coalesced data rather than only sending one frame per write.

- **TCP, split prefix:** send part of the 3-byte length prefix, then send the rest with the payload; parser emits the frame only after receiving all bytes.
- **TCP, split frame:** send prefix and part of the frame, then send remaining payload; parser must not emit early.
- **TCP, multiple consecutive frames:** send two or more prefix/frame units in one write; parser extracts the exact count in order.
- **WebSocket, binary message:** send a binary message containing one RSocket frame; decoder receives the exact frame payload.
- **WebSocket, fragmentation:** if the library allows sending fragmented messages, verify the application receives the message only after all fragments are reassembled.
- **Invalid inputs:** test length 0, length exceeding configured limit, truncated header, or WebSocket text message; system must handle errors cleanly.

Do not test a TCP parser assuming every `write` matches one `read`, because that assumption silently hides buffer accumulation bugs. Also do not test WebSocket by manually prepending a TCP length prefix to the payload, since WebSocket messages already define RSocket frame boundaries.

## 10. Technical Conclusion

RSocket keeps the same frame format and protocol semantics across both TCP and WebSocket. The framing difference sits at the transport layer: TCP is a byte stream and requires a 3-byte big-endian length prefix before each frame; WebSocket uses binary message boundaries and omits that TCP prefix. A TCP parser must accumulate bytes and split frames by length, while the WebSocket stack reassembles messages before handing payloads to RSocket.

When reading logs or packet captures, always separate TCP segments, WebSocket frames/messages, and RSocket frames. Keeping these layers distinct prevents parsing bugs, handles fragmentation and keepalives accurately, and lets applications switch transports without changing RSocket interaction logic.
