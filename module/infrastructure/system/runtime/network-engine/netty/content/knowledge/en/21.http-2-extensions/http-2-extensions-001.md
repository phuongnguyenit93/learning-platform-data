# Connection, Stream, and Frame in HTTP/2

> **Chapter:** HTTP/2 and Extensions  
> **Module:** `RUNTIME_NETWORK_ENGINE_NETTY` — build asynchronous network clients/servers with Netty, understand EventLoop, Channel, pipeline handlers, codecs, and TCP/UDP transports; practice managing ByteBuf, reference counting, backpressure, TLS, testing with EmbeddedChannel, and avoiding blocking the EventLoop.

HTTP/2 retains many familiar HTTP concepts such as the `GET` method, the `200` status code, header fields, and body, but changes how they are exchanged over a connection. Instead of sending an HTTP/1.1 message as continuous lines of text, HTTP/2 uses **binary framing**, in which multiple independent **streams** are multiplexed over a single TCP/TLS **connection**. Each stream is formed by a sequence of **frames** sharing the same stream ID.

These three easily confused concepts have different lifetimes and scopes:

- **Connection:** An HTTP/2 transport channel between two endpoints, typically a TCP connection with TLS. A connection has SETTINGS, HPACK state, a connection-level flow-control window, and multiple streams.
- **Stream:** A **bidirectional** logical sequence of frames carrying a single request/response exchange or protocol-defined unit of work. A stream has its own ID, lifecycle, timeout, flow-control window, and state.
- **Frame:** A binary unit of HTTP/2, consisting of a fixed 9-byte header and a type-dependent payload. A frame may serve a single stream (HEADERS/DATA/RST_STREAM) or the entire connection (SETTINGS/PING/GOAWAY).

Understanding this boundary correctly is the foundation for configuring `Http2FrameCodec`, `Http2MultiplexHandler`, and `Http2StreamChannel` in Netty, building handlers that do not block the EventLoop, and avoiding mixing responses across multiple concurrent requests.

## 1. Learning Objectives

After this lesson, you can:

1. Accurately describe the one connection – many streams – many frames relationship in HTTP/2.
2. Compare HTTP/2 multiplexing with HTTP/1.1 keep-alive and pipelining.
3. Read the 9-byte binary header of an HTTP/2 frame and identify its length, type, flags, and stream ID.
4. Distinguish frames with stream ID 0 from frames belonging to a specific stream.
5. Understand odd client-initiated stream IDs, even server-initiated stream IDs, and the rule against reusing IDs.
6. Explain the idle, open, half-closed, reserved, and closed states.
7. Understand HEADERS, DATA, CONTINUATION, and why END_HEADERS differs from END_STREAM.
8. Know that HTTP/2 uses HPACK to encode header blocks and does not use HTTP/1.1 chunked transfer coding.
9. Understand the two layers of flow control: stream window and connection window; distinguish them from TCP flow control.
10. Distinguish `SETTINGS_MAX_CONCURRENT_STREAMS`, `SETTINGS_INITIAL_WINDOW_SIZE`, and `SETTINGS_MAX_FRAME_SIZE`.
11. Understand PING, RST_STREAM, GOAWAY, and how they affect retries and shutdown.
12. Build an HTTP/2 h2c prior-knowledge server using `Http2FrameCodecBuilder` + `Http2MultiplexHandler`.
13. Open an outbound stream from a client using `Http2StreamChannelBootstrap`.
14. Use `Http2HeadersFrame`/`Http2DataFrame` with proper ownership and end-of-stream semantics.
15. Design memory limits, in-flight streams, timeouts, backpressure, and abuse protection.
16. Test stream handlers with `EmbeddedChannel` and state clearly what additional integration tests are needed for wire protocol, TLS ALPN, and multiplexing.

## 2. Overview Diagram: One Connection, Many Streams

```text
                         HTTP/2 CONNECTION
               TCP socket (+ TLS in HTTPS deployments)
      ┌───────────────────────────────────────────────────┐
      │  Connection state: SETTINGS, HPACK, flow window   │
      │                                                   │
      │  Stream 1: HEADERS → DATA → DATA(END_STREAM)       │
      │  Stream 3: HEADERS(END_STREAM) ← HEADERS → DATA    │
      │  Stream 5: HEADERS → DATA ← HEADERS → DATA         │
      │                                                   │
      │  Frames of different streams can interleave on wire│
      └───────────────────────────────────────────────────┘
```

Requests A (stream 1), B (stream 3), and C (stream 5) can be sent before receiving the full response for A. When the server finishes B before A, B's response frames carry stream ID 3. The client does not need to assume that "the next response belongs to the first request."

### What is shared on the connection

- TCP socket, local/remote addresses, TLS session, and cipher suite;
- The physical Channel's EventLoop and pipeline;
- Connection preface, SETTINGS, and GOAWAY lifecycle;
- HPACK compression context per transmission direction;
- Connection-level flow-control window;
- Outbound memory/queues and per-connection resource limits.

### What belongs to each stream

- Stream ID and state machine;
- HEADERS/DATA for that request and response;
- End-of-stream state for each direction;
- Stream-level flow-control window;
- Deadline, cancellation, response aggregator/promise;
- In Netty multiplex mode: a child `Http2StreamChannel` with its own stream pipeline.

**A stream is the multiplexing unit of HTTP/2, not a new TCP socket.** Opening 100 streams on one connection is not equivalent to creating 100 TCP sockets.

## 3. Where Do HTTP/1.1 and HTTP/2 Differ?

| Aspect | HTTP/1.1 | HTTP/2 |
| --- | --- | --- |
| Framing | Text start-line/headers + body framing | Binary frames |
| Unit of concurrency | Connection, with limited pipelining | Multiple streams within the same connection |
| Response-to-request matching | Response order on a connection per HTTP/1.1 | Stream ID |
| Headers | Text field lines | HPACK-compressed header block |
| Body end boundary | Content-Length, chunked, or close-delimited | END_STREAM on DATA/HEADERS |
| Application flow control | No standard HTTP stream window | Stream-level and connection-level |
| Error in one exchange | Often affects socket/pipeline | Can reset a single stream |
| Server shutdown | Connection close/keep-alive policy | GOAWAY + drain streams |
| TLS | Optional depending on URI | HTTPS typically negotiates ALPN h2 |
| TCP head-of-line | Yes | Still has **TCP-level HOL** if a packet is lost |

HTTP/2 multiplexing reduces head-of-line blocking caused by request/response serialization at the HTTP/1.1 layer. However, because multiple streams share **a single TCP byte stream**, a lost TCP segment can still stall subsequent data across all streams until TCP recovers. HTTP/2 **does not eliminate TCP-level head-of-line blocking**.

HTTP/3 solves a different problem using multiple QUIC streams, not merely "HTTP/2 over UDP."

## 4. What Is a Connection in HTTP/2?

According to RFC 9113, a connection is a transport connection between two endpoints using HTTP/2. In practice:

```text
TCP connect
   ↓
TLS handshake (if HTTPS), ALPN selects "h2"
   ↓
HTTP/2 connection preface + SETTINGS
   ↓
Multiple concurrent HEADERS/DATA streams
   ↓
GOAWAY / connection close
```

A connection can be long-lived and serve thousands of requests **over time**, while the number of *concurrently open* streams is bounded by SETTINGS and application resources.

### H2 over TLS and h2c

- `h2`: HTTP/2 over TLS, typically negotiated via ALPN with the protocol identifier `"h2"`.
- `h2c`: HTTP/2 without TLS, commonly used in trusted/testing environments; has **prior knowledge** and **HTTP/1.1 Upgrade** mechanisms.
- A server that only supports h2c prior knowledge will **not** automatically support HTTP/1.1 Upgrade unless the corresponding codec/upgrade handling is installed.
- Public HTTP/2 services should use TLS according to security/deployment requirements and verify certificates/hostnames; do not expose an h2c demo to the Internet without a trust boundary.

### One TCP Channel, Two Pipeline Levels

In Netty multiplex mode, the parent `SocketChannel` holds the HTTP/2 connection. Stream child channels are created by `Http2MultiplexHandler` when new streams appear. Do not configure a new SSL handler for **each child stream**: TLS belongs to the parent transport connection.

## 5. Connection Preface and Initial SETTINGS

In HTTP/2, the client sends a connection preface with a fixed byte sequence:

```text
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n
```

This is **24 octets**, not a valid HTTP/1.1 request to be handled like normal application traffic. Following the preface, the client sends a SETTINGS frame; the server sends its own SETTINGS frame as the start of the server-side connection preface.

### Two Principles

1. Connection preface/SETTINGS is the responsibility of the HTTP/2 codec, **not** for a business handler to concatenate strings and `writeAndFlush` manually when already using a Netty codec.
2. SETTINGS **are directional**: the parameters each endpoint advertises typically describe the limits/capabilities when that endpoint **receives** frames/streams; both sides do not necessarily use the same values.

For example, a server advertising `SETTINGS_MAX_CONCURRENT_STREAMS=100` means **the client should not open more than 100 concurrently active streams to the server** under SETTINGS rules; it does not mean the server is allowed to arbitrarily open 1000 streams to the client.

## 6. Frame: The Basic Binary Unit

Every HTTP/2 frame has an **exact 9-byte header** (72 bits), followed by a payload whose length is declared in the header.

```text
  0                   1                   2                   3
  +-----------------------------------------------+---------------+
  | Length (24 bits)                              | Type (8 bits) |
  +---------------+-------------------------------+---------------+
  | Flags (8 bit) | R (1) + Stream ID (31 bits)                    |
  +---------------+-----------------------------------------------+
  | Frame payload (0..Length bytes)                               |
  +---------------------------------------------------------------+
```

| Field | Size | Meaning |
| --- | --- | --- |
| `Length` | 24 bits | Number of **payload** bytes, excluding the 9-byte header |
| `Type` | 8 bits | HEADERS, DATA, SETTINGS, PING... |
| `Flags` | 8 bits | Meaning depends on frame type |
| `R` | 1 bit | Reserved bit |
| `Stream Identifier` | 31 bits | Stream ID; `0` is reserved for connection-scoped frames |

**Do not use TCP segmentation to find frame boundaries.** An HTTP/2 decoder must read the full 9-byte header and the exact `Length` payload even if TCP splits the bytes across arbitrary receive calls.

### Example DATA Frame with 2 Bytes of Payload

Suppose stream 1 was previously opened with HEADERS. A DATA frame with content `OK` and the `END_STREAM` flag:

```text
00 00 02       Length = 2
00             Type = DATA (0x00)
01             Flags = END_STREAM (0x01)
00 00 00 01    Reserved=0, Stream ID=1
4F 4B          Payload = "OK"
```

This is **11 bytes on the wire**: 9 header bytes + 2 payload bytes. However, DATA cannot open an idle stream on its own; valid HEADERS must precede it.

### Max Frame Size

The initial value of `SETTINGS_MAX_FRAME_SIZE` is **16,384 payload bytes**; a receiver may advertise a value from 16,384 to 16,777,215 bytes. Some frame types also have stricter specific limits; do not assume every frame payload is 16 MiB simply because the length field is 24 bits.

## 7. Common Frame Types

| Frame | Type code | Scope | Role |
| --- | --- | --- | --- |
| DATA | `0x0` | Stream | Carries content bytes, subject to flow control |
| HEADERS | `0x1` | Stream | Opens a stream or sends headers/trailers |
| PRIORITY (legacy) | `0x2` | Stream-related | Legacy priority; should not be confused with Extensible Priorities |
| RST_STREAM | `0x3` | Stream | Cancels/closes a stream due to error or cancellation |
| SETTINGS | `0x4` | Connection, ID 0 | Advertises configuration, ACK settings |
| PUSH_PROMISE | `0x5` | Stream | Server push (limited support/deployment) |
| PING | `0x6` | Connection, ID 0 | Liveness/RTT check, ACK |
| GOAWAY | `0x7` | Connection, ID 0 | Signals stopping acceptance of new streams/draining |
| WINDOW_UPDATE | `0x8` | Stream or connection | Replenishes flow-control credit |
| CONTINUATION | `0x9` | Stream | Continuation of an HPACK header block |

HTTP/2 is designed to be extensible with new frame types/settings. Receivers must follow the protocol rules for handling unknown frame types rather than arbitrarily treating all unknown frames as malformed requests.

### Frame Type Alone Does Not Indicate HTTP Method

A HEADERS frame does not automatically mean GET. Method and path reside in **HPACK-decoded header fields** such as `:method` and `:path`.

## 8. HEADERS and DATA: Building a Request/Response

Example `GET /items` request on stream 1:

```text
Client → Server: HEADERS(stream=1, :method=GET,
                                  :scheme=https,
                                  :authority=api.example,
                                  :path=/items,
                                  END_STREAM=true)
```

A bodyless GET can end the request immediately with `HEADERS END_STREAM`.

The server returns the response on that same stream:

```text
Server → Client: HEADERS(stream=1, :status=200, END_STREAM=false)
Server → Client: DATA(stream=1, "part A", END_STREAM=false)
Server → Client: DATA(stream=1, "part B", END_STREAM=true)
```

The client application knows the response is finished when it receives end-of-stream for the response side, **not** when the TCP socket closes.

### Two Commonly Confused Flags

- **`END_HEADERS`**: the entire header block has been transmitted across HEADERS/CONTINUATION; it does not mean the body or stream has ended.
- **`END_STREAM`**: the sending endpoint has finished sending data **in that direction** of the stream; it can still receive from the peer if the peer has not ended the reverse direction.

For example, `HEADERS END_HEADERS` without `END_STREAM` may be followed by multiple DATA frames.

## 9. HEADERS, CONTINUATION, and HPACK

HTTP/2 does not transmit header lines as HTTP/1.1 text. It uses **HPACK** (RFC 7541) to encode the header field section into a binary header block, which may reference static/dynamic tables.

A header block too large to fit in a single frame can be split:

```text
HEADERS(stream 1, END_HEADERS=0)
CONTINUATION(stream 1, END_HEADERS=0)
CONTINUATION(stream 1, END_HEADERS=1)
```

These CONTINUATION frames belong to **the same header block**. Do not arbitrarily interleave frames of stream 3 between a HEADERS frame and an unfinished CONTINUATION sequence. This rule protects HPACK decoder state from inconsistency.

### HPACK State Is Connection-Scoped

- Dynamic tables are maintained per **encoding/decoding direction** of a connection.
- Multiple streams on the same connection can mutate the shared compression state.
- Applications must not reuse HPACK decoder state across two independent connections.
- Header size must be limited by **decompressed length**, not only wire byte count.
- Do not log cookies/authorization headers or confuse header compression with encryption.

Netty `Http2HeadersFrame` provides the **decoded list of headers**; application child-stream handlers do not parse CONTINUATION or HPACK manually.

## 10. Pseudo-Header Fields and HTTP Semantics

HTTP/2 uses pseudo-headers starting with a colon:

| Field | Meaning | Example |
| --- | --- | --- |
| `:method` | HTTP method | `GET` |
| `:scheme` | URI scheme | `https` |
| `:authority` | Authority/host | `api.example.net` |
| `:path` | Path + query | `/items?page=1` |
| `:status` | Response status code | `200` |

Pseudo-headers must precede regular header fields in the field section. Header names use lowercase. Hop-by-hop headers like `connection` and `transfer-encoding` must not be used as in HTTP/1.1; `TE` in HTTP/2 only allows the value `trailers` as specified.

### HTTP/2 Does Not Use Transfer-Encoding: chunked

A response can have multiple DATA frames, but **DATA frames are not HTTP/1.1 chunks**. Do not manually write `4\r\nWiki\r\n0\r\n\r\n` into an HTTP/2 DATA payload to "chunk" the body, unless that is genuinely literal application content per the application contract.

HTTP/2 knows the body has ended via `END_STREAM`. `Content-Length` may still be present as metadata indicating the number of content octets and must be consistent with total DATA content when sent, but it does not drive TCP/HTTP2 framing the way HTTP/1.1 does.

## 11. Stream ID: Request/Response Correlation Scope

A Stream ID is a **positive 31-bit integer** unique within an HTTP/2 connection:

- Client-initiated streams have **odd** IDs: 1, 3, 5, ...
- Server-initiated streams have **even** IDs: 2, 4, 6, ... (associated with server push/extension mechanisms, not servers arbitrarily initiating requests to clients).
- **Stream ID 0** is reserved for connection-scoped frames; stream 0 cannot be opened.
- An endpoint opening a new stream must use an ID **greater than all previously opened or reserved IDs by that endpoint**.
- Stream IDs are **never reused** within the same connection after a stream closes.
- When the valid ID space is exhausted, create a new connection to serve more streams.

### Stream ID Differs from a Custom RPC Request ID

In HTTP/2, the stream ID suffices to separate responses A/B on a single connection. However, an HTTP business request may still need its own request/correlation ID for tracing across proxies/services or an idempotency key for safe retries.

In particular, after a reconnect, stream 1 on the new connection **differs** from stream 1 on the old connection. If using a global pending map, the key must include connection identity or use child-channel per-stream state.

## 12. Stream Lifecycle: Half-Closed Matters

An HTTP/2 stream is bidirectional. When one side sends `END_STREAM`, **only that side's sending direction** ends. The other side can still send its response.

```text
idle
  └─ HEADERS ──► open
                 ├─ local END_STREAM ──► half-closed (local)
                 ├─ remote END_STREAM ─► half-closed (remote)
                 └─ RST_STREAM ───────► closed

half-closed(local)  ─ remote END_STREAM ─► closed
half-closed(remote) ─ local END_STREAM  ─► closed

PUSH_PROMISE (if supported):
idle → reserved(local/remote) → half-closed → closed
```

### Common States

| State | Meaning | What the application must note |
| --- | --- | --- |
| Idle | No valid stream HEADERS/PUSH_PROMISE yet | DATA must not open a stream on its own |
| Reserved (local/remote) | Stream reserved for push | Not used for normal GET |
| Open | Both directions can send valid frames | Manage in-flight body + response |
| Half-closed (local) | We finished sending | Still receiving peer response |
| Half-closed (remote) | Peer finished sending | We may still need to send response |
| Closed | Both directions finished or reset | Clean up stream state/promise/timer |

On the client side, a bodyless GET request typically sends `HEADERS END_STREAM` and transitions to **half-closed (local)** while still waiting for the response. If code closes the entire parent TCP Channel immediately upon request END_STREAM, all responses can be lost.

## 13. Multiplexing: Frames from Different Streams Can Interleave

Example:

```mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS stream 1 GET /slow END_STREAM
    C->>S: HEADERS stream 3 GET /fast END_STREAM
    C->>S: HEADERS stream 5 GET /other END_STREAM
    S-->>C: HEADERS stream 3 :status 200
    S-->>C: DATA stream 3 END_STREAM
    S-->>C: HEADERS stream 1 :status 200
    S-->>C: HEADERS stream 5 :status 200
    S-->>C: DATA stream 5 END_STREAM
    S-->>C: DATA stream 1 part A
    S-->>C: DATA stream 1 part B END_STREAM
```

Frames interleave, yet **ordering within each stream** remains meaningful. It is completely valid for the client to receive stream 3's response before stream 1's.

### Not All Frames Can Interleave Arbitrarily

- HEADERS + CONTINUATION sequence must preserve field-section completion rules.
- Flow-control conditions may pause DATA on a given stream.
- A reset/closed stream must not arbitrarily keep sending DATA.
- Connection-level frames such as SETTINGS/PING affect the entire connection.

Do not mix body bytes from different streams into a single application `ByteBuf` without stream identity.

## 14. Flow Control: Two Concurrent Credit Windows

HTTP/2 has **two-level flow control** for DATA frames:

1. **Per-stream flow-control window:** how many DATA bytes the receiver allows the sender to transmit on a single stream.
2. **Per-connection flow-control window:** total DATA bytes allowed to be sent across the entire connection.

A DATA frame requires available credit in both windows. This rule is **an additional layer** on top of TCP flow control, not a replacement for TCP congestion control.

```text
Connection window = 65,535 bytes
    ├── Stream 1 window = 65,535
    ├── Stream 3 window = 65,535
    └── Stream 5 window = 65,535

Sender must obey both connection + stream windows.
One stream having credit does not mean the connection has credit.
```

### Default Numbers

- Initial window for a new stream: **65,535 octets**.
- Initial window for a connection: **65,535 octets**.
- `SETTINGS_INITIAL_WINDOW_SIZE` changes the peer's initial stream window (and affects active streams per RFC), **without directly changing the connection window**.
- The connection window can be increased via `WINDOW_UPDATE` with stream ID 0.
- The effective maximum flow-control window per RFC is `2^31-1`; invalid updates result in an error.

### Only DATA Is Subject to HTTP/2 Flow Control

Under RFC 9113, among the frame types specified therein, **only DATA** consumes HTTP/2 flow-control credit; HEADERS/PING/SETTINGS do not. DATA padding also counts toward flow-controlled bytes, not just the bytes visible to the application.

However, the fact that HEADERS do not consume the flow window does **not** mean unlimited headers can be sent: size, compression, buffer, and CPU limits still apply.

## 15. WINDOW_UPDATE and Application Backpressure

When the receiver has consumed DATA and is ready to accept more, it grants credit with `WINDOW_UPDATE`. The receiver may update the window for a single stream or for the entire connection.

### Why Backpressure Cannot Rely Only on TCP

If a service accepts 100 streams and holds all DATA chunks in RAM, it can OOM even while the transport appears healthy. You need:

- Limits on concurrent streams and retained bytes;
- Bounded queues for disk/worker processing;
- Signaling data consumption to the codec's flow-control mechanism only when data is actually accepted;
- Using child `Channel.isWritable()` as one signal, not the entire flow-control policy;
- Never blocking the EventLoop with I/O, blocking databases, or `Future.sync()`.

### Netty Has Multiple API Levels

At the low-level `Http2FrameCodec`, returning inbound flow-control credit has dedicated APIs/contracts such as `Http2WindowUpdateFrame`. When using `Http2MultiplexHandler`, the codec coordinates child streams and stream-level writability; check your exact Netty version and do not write extra `WINDOW_UPDATE` frames arbitrarily when higher-level APIs already manage credit, avoiding double counting.

**Netty documentation note:** Child stream writability reflects remote stream flow control, but **does not by itself represent the entire connection-level window**. Ignoring writability can cause large outbound queues on the parent.

## 16. SETTINGS_MAX_CONCURRENT_STREAMS Differs from Flow-Control Windows

Two commonly confused limits:

| Limit | Counted by | Example impact |
| --- | --- | --- |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | Number of active streams | Cannot open more streams once the threshold is reached |
| `SETTINGS_INITIAL_WINDOW_SIZE` | Number of DATA bytes sendable before more credit is granted per stream | A large stream may pause mid-body |
| Connection window | Total flow-controlled DATA bytes | Multiple streams compete for credit |
| `SETTINGS_MAX_FRAME_SIZE` | Payload bytes per frame | A large body requires multiple DATA frames |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | Uncompressed header field section size advertised by policy | Reduces header bloat risk |
| Application pending quota | Service requests/bytes/CPU tasks | Prevents OOM even when SETTINGS still has room |

`SETTINGS_MAX_CONCURRENT_STREAMS=100` does **not** mean 100 TCP sockets or 100 threads. Streams may still share a single parent EventLoop, even if the application offloads work to a worker pool.

### When the Peer Limits Streams

The application must queue or reject opening new streams under a bounded policy. Netty's `Http2FrameCodecBuilder.encoderEnforceMaxConcurrentStreams(boolean)` has an option to buffer outbound streams under certain conditions, but **buffering does not mean unbounded**: deadlines, quotas, and GOAWAY/connection close handling are still required.

## 17. SETTINGS, PING, GOAWAY, and RST_STREAM

| Control frame | Scope | Key behavior |
| --- | --- | --- |
| SETTINGS | Connection | Advertises configuration changes; peer ACKs |
| PING | Connection | 8-byte opaque payload, optional ACK flag; measures liveness/RTT |
| WINDOW_UPDATE | Connection or stream | Grants new credit |
| RST_STREAM | Stream | Resets one stream; other streams on the connection can continue |
| GOAWAY | Connection | Signals termination/draining, prevents opening new streams on that connection |

### SETTINGS Are Directional

Each side advertises its own settings. If the client receives `SETTINGS_MAX_FRAME_SIZE=32768` from the server, the client can send frame payloads to the server within that received limit; the reverse direction still follows the settings advertised by the client.

SETTINGS ACK confirms receipt/application of settings, **not** acknowledgment of a business request.

### PING Does Not Replace Application Readiness

PING can indicate that the peer's HTTP/2 stack is still responsive and help measure RTT, but it does not prove a backend database or business dependency is healthy. Use application-level health checks as needed; avoid excessive pinging that adds load.

## 18. RST_STREAM: Local Error Without Closing the Whole TCP Connection

Suppose request A on stream 1 is canceled because the client no longer needs the result. The client can send `RST_STREAM` for stream 1 while streams 3 and 5 continue.

```text
Connection X
    Stream 1 ── RST_STREAM (CANCEL) ──► closed
    Stream 3 ── HEADERS / DATA ───────► still active
    Stream 5 ── HEADERS / DATA ───────► still active
```

**Do not call `parentChannel.close()` just because a single stream timed out** if the protocol/connection is still healthy. With Netty child streams, cancellation/failure should typically target the specific child stream or `Http2ResetFrame`, rather than mistaking the parent Channel for a single request.

### RST_STREAM Does Not Reverse Side Effects

The server may already have received the request and started business processing before `RST_STREAM` arrives. Resetting a stream does not guarantee rollback. For POST/side-effecting operations, retries must have clear idempotency key/semantics.

### Stream Errors vs Connection Errors

- Stream-level: a single stream violates protocol, is canceled, or is refused; try to reset only that stream.
- Connection-level: HTTP/2 preface/frame serialization/HPACK/flow-control state is severely corrupted; GOAWAY and closing the connection may be necessary.

The Netty codec handles many protocol errors; business handlers should not swallow framing errors and reuse a desynchronized connection.

## 19. GOAWAY: Draining Before Closing a Connection

`GOAWAY` contains **last-stream-id**: the highest peer-opened stream ID that the sender **has processed or might have processed**. It lets the receiver identify streams newer than last-stream-id that have not been processed, enabling safer protocol-level retries.

However, streams with IDs **less than or equal to** last-stream-id **may already have had side effects**, so do not automatically retry non-idempotent business operations.

### Proper Shutdown Sequence

1. Stop accepting/creating new streams on the draining connection.
2. Emit an appropriate GOAWAY (via Netty codec/graceful shutdown policy).
3. Allow already-accepted streams to continue until a deadline.
4. Fail/cancel streams past the deadline; do not retain ByteBufs/promises indefinitely.
5. Close the parent Channel when no active streams remain or the bounded shutdown deadline expires.
6. Create a new connection for new requests; do not open further streams on a GOAWAY connection.

### Retry and GOAWAY Do Not Mean "Safe for Every POST"

A stream ID greater than last-stream-id carries a stronger guarantee that the GOAWAY sender did not process that stream. For any other request (especially side-effecting ones), retry only if the operation is idempotent or has an idempotency key with proper deduplication/transaction semantics.

## 20. Header Compression, Priority, and Resource Limits

### HPACK

HPACK reduces repeated header fields using static/dynamic tables, but it maintains per-connection state, so **header blocks cannot be decoded arbitrarily out of wire order**. Compression saves bandwidth but introduces CPU/memory costs and sensitive-data considerations.

### Priority

HTTP/2 has a legacy PRIORITY mechanism as well as newer priority extensions (e.g., Extensible Priorities per RFC 9218). Do not assume "lower stream ID" is always processed first. Actual scheduling depends on implementation and server policy; priority is not a latency/SLA guarantee.

### DoS Mitigation Limits

- Max concurrent streams;
- Max header list size **after decompression**;
- Max frame size and decoding checks;
- Max body bytes per stream and total in-flight bytes;
- Max connection count per source/tenant;
- Bounded producer/worker queues and EventLoop CPU budget;
- Rate limits on excessive PING/SETTINGS/RESET/empty DATA frames;
- Header/body/stream deadline, idle, and graceful close timeouts.

One connection can carry many streams, so limiting by **connection** alone is insufficient to prevent a peer from holding excessive state.

## 21. Netty 4.x: Parent Pipeline and Child Stream Pipeline

Netty provides cooperating abstractions:

- `Http2FrameCodec`: parses/encodes HTTP/2 frames and manages protocol state.
- `Http2MultiplexHandler`: creates an `Http2StreamChannel` child per stream.
- `Http2StreamChannelBootstrap`: opens an outbound child stream from the client side.
- `Http2HeadersFrame` / `Http2DataFrame`: objects passed through the child stream pipeline.
- `Http2StreamFrameToHttpObjectCodec`: adapter when you want to handle each stream using familiar `HttpObject` types.

### Parent Pipeline

```java
ch.pipeline()
  // .addLast("ssl", sslHandler) if HTTPS/h2.
  .addLast("h2FrameCodec",
      Http2FrameCodecBuilder.forServer().build())
  .addLast("h2Multiplex", new Http2MultiplexHandler(
      new ChannelInitializer<Channel>() {
          @Override
          protected void initChannel(Channel stream) {
              stream.pipeline().addLast(new H2StreamHandler());
          }
      }));
```

### Child Pipeline

```text
SocketChannel (parent)
  ├─ [SslHandler if h2/TLS]
  ├─ [Http2FrameCodec]
  └─ [Http2MultiplexHandler]
       ├─ Http2StreamChannel stream 1 → H2StreamHandler
       ├─ Http2StreamChannel stream 3 → H2StreamHandler
       └─ Http2StreamChannel stream 5 → H2StreamHandler
```

A child Channel is **not** a separate TCP socket. Children typically share the parent's EventLoop and have per-stream writability semantics.

### API Notes

- `Http2MultiplexCodec`/`Http2MultiplexCodecBuilder` are deprecated in recent Netty 4.1 releases; prefer `Http2FrameCodecBuilder` + `Http2MultiplexHandler`.
- A child channel becomes `active` when registered on an EventLoop, **which does not mean the HTTP/2 stream has opened successfully**; the stream only becomes active in HTTP/2 when HEADERS are validly sent/received.
- Outbound writes on a child must be `Http2StreamFrame` or pass through an appropriate adapter; do not send raw `ByteBuf` directly to the head of a child pipeline expecting it to turn into a DATA frame automatically.

## 22. Example h2c Prior-Knowledge Server in Netty 4.1

An HTTP/2 server example **without TLS** to clearly show parent/child separation. The server serves `GET /hello` and returns `200` with body `Hello over HTTP/2`; other requests return 404. The demo only accepts bodyless GET (`HEADERS END_STREAM`); requests with a body have their stream reset.

**File:** `H2PriorKnowledgeServer.java`, requires Netty 4.1.x and JDK 8+.

```java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.buffer.Unpooled;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http2.DefaultHttp2DataFrame;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.DefaultHttp2ResetFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2Error;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2ResetFrame;
import io.netty.handler.codec.http2.Http2Settings;
import io.netty.handler.codec.http2.Http2StreamFrame;

import java.nio.charset.StandardCharsets;

public final class H2PriorKnowledgeServer {

    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup worker = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, worker)
                .channel(NioServerSocketChannel.class)
                .childHandler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        Http2Settings settings = new Http2Settings()
                            .maxConcurrentStreams(100)
                            .initialWindowSize(65_535)
                            .maxHeaderListSize(8 * 1024);

                        ch.pipeline().addLast("frameCodec",
                            Http2FrameCodecBuilder.forServer()
                                .initialSettings(settings)
                                .build());

                        ch.pipeline().addLast("multiplex",
                            new Http2MultiplexHandler(
                                new ChannelInitializer<Channel>() {
                                    @Override
                                    protected void initChannel(Channel stream) {
                                        stream.pipeline().addLast(
                                            "app", new HelloStreamHandler());
                                    }
                                }));
                    }
                });

            Channel server = bootstrap.bind(8080).sync().channel();
            System.out.println("h2c prior-knowledge on :8080");
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().sync();
            worker.shutdownGracefully().sync();
        }
    }

    // One instance per child stream, NOT per parent connection.
    static final class HelloStreamHandler
            extends SimpleChannelInboundHandler<Http2StreamFrame> {

        private boolean receivedRequestHeaders;

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Http2StreamFrame frame) {
            if (frame instanceof Http2HeadersFrame) {
                Http2HeadersFrame headersFrame =
                    (Http2HeadersFrame) frame;

                if (receivedRequestHeaders) {
                    ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                        Http2Error.PROTOCOL_ERROR));
                    return;
                }
                receivedRequestHeaders = true;

                // Demo only accepts bodyless requests.
                if (!headersFrame.isEndStream()) {
                    ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                        Http2Error.CANCEL));
                    return;
                }

                Http2Headers request = headersFrame.headers();
                CharSequence method = request.method();
                CharSequence path = request.path();

                if (method != null && path != null
                    && "GET".contentEquals(method)
                    && "/hello".contentEquals(path)) {
                    sendText(ctx, "200", "Hello over HTTP/2");
                } else {
                    sendText(ctx, "404", "Not Found");
                }
            } else if (frame instanceof Http2DataFrame) {
                // Demo has no request-body reader.
                // Do not pass DATA into other handlers indiscriminately.
                ctx.writeAndFlush(new DefaultHttp2ResetFrame(
                    Http2Error.CANCEL));
            } else if (frame instanceof Http2ResetFrame) {
                // Peer reset; clean up per-stream application state.
            }
            // SimpleChannelInboundHandler auto-releases DATA ByteBuf.
        }

        private static void sendText(ChannelHandlerContext ctx,
                                     String status,
                                     String body) {
            Http2Headers headers = new DefaultHttp2Headers()
                .status(status);
            headers.add("content-type", "text/plain; charset=utf-8");

            // Not END_STREAM yet: a DATA frame follows.
            ctx.write(new DefaultHttp2HeadersFrame(headers, false));

            ChannelFuture sent = ctx.writeAndFlush(
                new DefaultHttp2DataFrame(
                    Unpooled.copiedBuffer(
                        body, StandardCharsets.UTF_8),
                    true)); // END_STREAM on the response direction.

            sent.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            // Stream-specific error: close child stream.
            cause.printStackTrace();
            ctx.close();
        }
    }
}
```

### Key Points in the Server

1. `ServerBootstrap` creates one TCP Channel per peer.
2. The parent `SocketChannel.pipeline()` contains `Http2FrameCodec` then `Http2MultiplexHandler` in that exact order.
3. `initialSettings` advertises max concurrent streams and header-list limits the server wants applied when receiving.
4. When the client opens a valid new stream, Netty creates an `Http2StreamChannel` and invokes the child initializer.
5. Each child gets its own `HelloStreamHandler`, never sharing state between streams A and B.
6. `HEADERS END_STREAM` from the client ends **the request-sending side**, while the server is still permitted to send a response.
7. `DefaultHttp2HeadersFrame(headers,false)` indicates that response headers are followed by a body.
8. `DefaultHttp2DataFrame(bytes,true)` emits the body and closes the response-sending direction.
9. If a stream errors, the demo sends RST_STREAM/closes the child without intentionally closing all sibling streams.
10. `SimpleChannelInboundHandler` automatically releases inbound `Http2DataFrame` after the callback.

### Testing with a Prior-Knowledge h2c Client

```bash
curl --http2-prior-knowledge -v http://127.0.0.1:8080/hello
```

`curl` must be built with HTTP/2 support. `--http2` is usually not equivalent to `--http2-prior-knowledge` over cleartext. Because this server lacks an HTTP/1.1 upgrade handler, do not send plain HTTP/1.1 traffic to port 8080.

### Intentional Limitations

- No TLS, authentication, graceful GOAWAY shutdown, or application request deadlines.
- Does not handle streaming request bodies, trailers, or push.
- Does not enforce quotas on total bytes across active streams.
- Do not use this single test as proof of protection against HPACK bombs/slow clients.
- For production, add observability, timeouts, rate limiting, TLS ALPN, and bounded offload for blocking I/O.

## 23. Client Example: Opening an Outbound Stream on a Parent HTTP/2 Connection

On the client side, distinguish:

- **Parent Channel:** an established TCP connection with client-side frame codec + multiplex handler.
- **Child stream:** opened via `Http2StreamChannelBootstrap(parent).open()` and then sending HEADERS/DATA on the child itself.

Each outgoing request should have its own per-child state/future rather than sharing one response buffer across all streams.

**File:** `H2PriorKnowledgeClient.java` — single-request demo, Netty 4.1.x.

```java
import io.netty.bootstrap.Bootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioSocketChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2Headers;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamChannel;
import io.netty.handler.codec.http2.Http2StreamChannelBootstrap;
import io.netty.handler.codec.http2.Http2StreamFrame;
import io.netty.util.concurrent.Future;
import io.netty.util.concurrent.FutureListener;

import java.nio.charset.StandardCharsets;

public final class H2PriorKnowledgeClient {
    public static void main(String[] args) throws InterruptedException {
        EventLoopGroup group = new NioEventLoopGroup(1);

        try {
            Channel parent = new Bootstrap()
                .group(group)
                .channel(NioSocketChannel.class)
                .handler(new ChannelInitializer<SocketChannel>() {
                    @Override
                    protected void initChannel(SocketChannel ch) {
                        ch.pipeline()
                          .addLast("frameCodec",
                              Http2FrameCodecBuilder.forClient().build())
                          .addLast("multiplex", new Http2MultiplexHandler(
                              new ChannelInitializer<Channel>() {
                                  @Override
                                  protected void initChannel(Channel stream) {
                                      // Demo does not use server push.
                                      stream.close();
                                  }
                              }));
                    }
                })
                .connect("127.0.0.1", 8080)
                .sync()
                .channel();

            Future<Http2StreamChannel> opened =
                new Http2StreamChannelBootstrap(parent)
                    .handler(new ClientResponseHandler(parent))
                    .open();

            opened.addListener(
                (FutureListener<Http2StreamChannel>) done -> {
                    if (!done.isSuccess()) {
                        System.err.println("Open stream failed: " +
                            done.cause());
                        parent.close();
                        return;
                    }

                    Http2StreamChannel stream = done.getNow();
                    Http2Headers headers = new DefaultHttp2Headers()
                        .method("GET")
                        .scheme("http")
                        .authority("127.0.0.1:8080")
                        .path("/hello");

                    // END_STREAM=true: bodyless GET request.
                    stream.writeAndFlush(
                        new DefaultHttp2HeadersFrame(headers, true))
                        .addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
                });

            // Main waits for demo completion; do not block EventLoop.
            parent.closeFuture().sync();
        } finally {
            group.shutdownGracefully().sync();
        }
    }

    static final class ClientResponseHandler
            extends SimpleChannelInboundHandler<Http2StreamFrame> {

        private final Channel parent;

        ClientResponseHandler(Channel parent) {
            this.parent = parent;
        }

        @Override
        protected void channelRead0(ChannelHandlerContext ctx,
                                    Http2StreamFrame frame) {
            if (frame instanceof Http2HeadersFrame) {
                Http2HeadersFrame h = (Http2HeadersFrame) frame;
                System.out.println("status=" + h.headers().status());
                if (h.isEndStream()) {
                    finish(ctx);
                }
            } else if (frame instanceof Http2DataFrame) {
                Http2DataFrame data = (Http2DataFrame) frame;
                System.out.println("data=" + data.content().toString(
                    StandardCharsets.UTF_8));
                if (data.isEndStream()) {
                    finish(ctx);
                }
            }
        }

        private void finish(ChannelHandlerContext ctx) {
            ctx.close();    // Child stream only.
            parent.close(); // Demo has only 1 request: close parent.
        }

        @Override
        public void exceptionCaught(ChannelHandlerContext ctx,
                                    Throwable cause) {
            System.err.println("Response failed: " + cause);
            finish(ctx);
        }
    }
}
```

### Easy-to-Miss Details in the Client

- `open()` returns `Future<Http2StreamChannel>`; opening the child channel does not yet guarantee the HTTP/2 stream has been assigned an ID on the wire.
- The first HEADERS frame opens the logical stream; it carries `:method`, `:scheme`, `:authority`, `:path`.
- Do not call `parent.writeAndFlush(new DefaultHttp2HeadersFrame(...))` as if the parent were a request stream when using multiplex child mode.
- The response handler **must wait for END_STREAM**, rather than finishing on the first HEADERS or first DATA frame.
- Each `Http2DataFrame` holds a reference-counted `ByteBuf`; `SimpleChannelInboundHandler` auto-releases after the callback.
- UTF-8 bodies can be split across multiple DATA frames; production needs an incremental charset decoder or bounded byte accumulation rather than calling `toString` per chunk assuming whole characters.
- The demo closes the parent after one response; production clients **keep the parent open** for other streams and close only the completed child.

## 24. TLS ALPN: h2 Is Not Enabled Just by Installing the Frame Codec

When deploying HTTPS:

```text
TCP connect
  ↓
SslHandler (TLS + ALPN)
  ↓ selects protocol "h2"
Http2FrameCodec
Http2MultiplexHandler
  ↓
child stream handlers
```

`ApplicationProtocolNegotiationHandler` can install the HTTP/2 pipeline once `SslHandler` completes negotiation and returns protocol `"h2"`. If ALPN selects `http/1.1`, a different HTTP/1.1 codec/pipeline must be used; do not send an HTTP/2 connection preface to an HTTP/1.1 peer.

### Design Pseudocode

```java
// Inside ChannelInitializer<SocketChannel>:
ch.pipeline().addLast("tls",
    sslContext.newHandler(ch.alloc()));
ch.pipeline().addLast("alpn",
    new ApplicationProtocolNegotiationHandler(
        ApplicationProtocolNames.HTTP_1_1) {
        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx, String protocol) {
            if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                ctx.pipeline().addLast("h2",
                    Http2FrameCodecBuilder.forServer().build());
                ctx.pipeline().addLast("multiplex",
                    new Http2MultiplexHandler(streamInitializer));
            } else if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                ctx.pipeline().addLast(new HttpServerCodec());
                ctx.pipeline().addLast(http1Handler);
            } else {
                ctx.close();
            }
        }
    });
```

This snippet is **wiring pseudocode**: `sslContext` must be created with valid certificates/keys and ALPN configuration; `streamInitializer`/`http1Handler` are application components. Do not use TLS handlers with trust-all/fake certificates in production. On clients, hostname verification/SNI and ALPN must also be properly configured.

## 25. Http2StreamFrameToHttpObjectCodec: Bridging HTTP Objects

If an application already has handlers processing `HttpObject` from HTTP/1.1, Netty provides `Http2StreamFrameToHttpObjectCodec(boolean isServer)` to convert between `Http2StreamFrame` and HTTP/1.x-compatible objects.

```java
new ChannelInitializer<Channel>() {
    @Override
    protected void initChannel(Channel stream) {
        stream.pipeline()
          .addLast("h2ToHttp", new Http2StreamFrameToHttpObjectCodec(true))
          .addLast("aggregate", new HttpObjectAggregator(64 * 1024))
          .addLast("app", new MyFullHttpRequestHandler());
    }
}
```

### Adapter Limitations

- It is an **object-model adapter**, not something that turns an HTTP/2 stream into a TCP connection or real HTTP/1.1 wire format.
- It may mark HTTP objects with chunked-compatible semantics for streaming bodies; that does **not** mean HTTP/2 transports `Transfer-Encoding: chunked`.
- Place the aggregator **per child stream** to avoid mixing bodies across different streams.
- `HttpObjectAggregator(64*1024)` should only be applied to small messages; large uploads require streaming and a total-body quota.
- Do not assume every HTTP/1.1 handler is safe to reuse: connection-specific state, pipelining assumptions, `Host`/pseudo-headers, resets, and trailers differ.

When flow control, server push, or HTTP/2 semantics need fine-grained optimization, handlers working directly with `Http2StreamFrame` are usually clearer.

## 26. Reference Counting in a Child Stream

`Http2DataFrame` implements `ByteBufHolder` and `ReferenceCounted`. Receivers must respect ownership:

```java
final class DataHandler
        extends SimpleChannelInboundHandler<Http2StreamFrame> {

    @Override
    protected void channelRead0(ChannelHandlerContext ctx,
                                Http2StreamFrame frame) {
        if (frame instanceof Http2DataFrame) {
            Http2DataFrame data = (Http2DataFrame) frame;
            int n = data.content().readableBytes();
            // Use synchronously inside the callback.
            // Base handler auto-releases after return.
        }
    }
}
```

### Do Not Accidentally Retain ByteBuf

If passing DATA to a worker thread:

```java
Http2DataFrame data = (Http2DataFrame) frame;
ByteBuf in = data.content();

byte[] snapshot = new byte[in.readableBytes()];
in.getBytes(in.readerIndex(), snapshot);

// snapshot does not use a reference-counted ByteBuf.
boundedWorker.execute(() -> process(snapshot));
```

`boundedWorker` and `process` are application components; handle executor rejections to avoid losing state or stalling the EventLoop. If `retain()` must be used to avoid copying, the consumer must call `release()` exactly once on every branch.

### Outbound

```java
ctx.writeAndFlush(new DefaultHttp2DataFrame(
    Unpooled.copiedBuffer("OK", StandardCharsets.UTF_8),
    true));
```

The outbound pipeline takes ownership of the frame/content per Netty rules. Do not manually release that buffer after `writeAndFlush`. If the write future fails, report the transaction error; do not reuse a `ByteBuf` whose ownership has been handed over.

## 27. Stream Deadlines Differ from Connection Deadlines

A parent HTTP/2 connection can still be healthy while stream A times out due to a slow backend. Separate your deadlines:

| Deadline/timer | Scope |
| --- | --- |
| TCP connect timeout | Establishing parent socket |
| TLS handshake timeout | Establishing parent TLS |
| HTTP/2 connection preface / SETTINGS deadline | Bringing connection to protocol-ready state |
| Stream request deadline | One request/response exchange |
| Stream read idle timeout | No DATA/HEADERS on stream within interval |
| Connection idle timeout | Parent has no valid active streams/traffic per policy |
| Graceful drain timeout | Waiting for active streams after GOAWAY |

When stream A times out:

1. Fail A's application promise;
2. Cancel per-stream timers/bounded worker tasks;
3. Reset/close child stream A per policy;
4. Release retained ByteBufs, aggregators, and business state;
5. **Do not** close the parent and fail streams B/C unless there is a connection-level error.

### END_STREAM and Stream Close Are Not Identical

`END_STREAM` marks the end of **one direction**. A half-closed stream can still receive frames in the remaining direction. Do not treat `END_STREAM` on an outbound GET as "the client has received the full response."

## 28. Pooling and Concurrency Limits with HTTP/2

In HTTP/1.1, a pool typically lends out a TCP Channel for one sequential request–response. In HTTP/2, many requests are served over **one parent Channel** with multiple child streams.

Therefore:

- Pooling the number of **parent HTTP/2 connections** and capping **streams per connection** are two separate concerns.
- Do not call `ChannelPool.release(parent)` immediately when one child stream finishes if the parent still has other streams.
- Manage active stream counts, pending-open queues, and per-request deadlines.
- One parent can experience connection-level flow-window exhaustion or TCP packet loss, affecting multiple streams.
- When a service genuinely needs higher throughput/fault isolation, multiple parent connections can be used, but socket counts and total request bytes must be bounded.

### Misleading Simplification

```text
Wrong: 1 request = 1 TCP Channel = 1 HTTP/2 stream.

Right:
  1 HTTP/2 parent Channel
      ├─ request A → stream child 1
      ├─ request B → stream child 3
      └─ request C → stream child 5
```

If a server advertises `MAX_CONCURRENT_STREAMS=50`, that does not mean you can fire unlimited new requests and let Netty buffer them forever. Bounded queues and producer backpressure are required.

## 29. EmbeddedChannel Tests for Per-Stream Handlers

`EmbeddedChannel` lets you test **handler logic processing `Http2StreamFrame` objects** without a real socket. It does not by itself verify connection preface, HPACK, ALPN, and stream ID wire encoding if you only inject objects.

### JUnit Test: HEADERS → Response HEADERS + DATA

**File:** `H2StreamHandlerTest.java`. Place in the same Java package to access the demo's `HelloStreamHandler`.

```java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http2.DefaultHttp2Headers;
import io.netty.handler.codec.http2.DefaultHttp2HeadersFrame;
import io.netty.handler.codec.http2.Http2DataFrame;
import io.netty.handler.codec.http2.Http2HeadersFrame;
import org.junit.jupiter.api.Test;

import java.nio.charset.StandardCharsets;

import static org.junit.jupiter.api.Assertions.*;

class H2StreamHandlerTest {
    @Test
    void returnsResponseOnSameChildStream() {
        EmbeddedChannel child = new EmbeddedChannel(
            new H2PriorKnowledgeServer.HelloStreamHandler());

        try {
            child.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("GET")
                    .scheme("http")
                    .authority("localhost:8080")
                    .path("/hello"),
                true));

            Http2HeadersFrame headers = child.readOutbound();
            Http2DataFrame data = child.readOutbound();

            try {
                assertNotNull(headers);
                assertEquals("200", headers.headers().status().toString());
                assertFalse(headers.isEndStream());

                assertNotNull(data);
                assertEquals("Hello over HTTP/2",
                    data.content().toString(StandardCharsets.UTF_8));
                assertTrue(data.isEndStream());
            } finally {
                if (data != null) data.release();
            }

            assertNull(child.readOutbound());
        } finally {
            child.finishAndReleaseAll();
        }
    }

    @Test
    void rejectsUnknownPathWithoutKillingParentConnection() {
        EmbeddedChannel child = new EmbeddedChannel(
            new H2PriorKnowledgeServer.HelloStreamHandler());

        try {
            child.writeInbound(new DefaultHttp2HeadersFrame(
                new DefaultHttp2Headers()
                    .method("GET")
                    .scheme("http")
                    .authority("localhost:8080")
                    .path("/unknown"),
                true));

            Http2HeadersFrame headers = child.readOutbound();
            Http2DataFrame data = child.readOutbound();

            try {
                assertNotNull(headers);
                assertEquals("404", headers.headers().status().toString());
                assertNotNull(data);
                assertTrue(data.isEndStream());
            } finally {
                if (data != null) data.release();
            }
        } finally {
            child.finishAndReleaseAll();
        }
    }
}
```

### What This Test Actually Proves

- The handler receives `Http2HeadersFrame` and reads `:method`/`:path`;
- Logic returns the expected 200/404 status;
- Response headers do not end the stream, while the final DATA has `END_STREAM=true`;
- The test takes ownership of outbound DATA after `readOutbound` and releases the ByteBuf;
- The test runs without opening a socket.

The test does **not** prove the parent stays healthy after a real error, because there is no real parent `Http2MultiplexHandler`. That must be tested at the integration level.

## 30. Testing the 9-Byte Binary Frame Header

A standalone test can confirm your understanding of the wire frame header using `ByteBuf`. It does **not** build a production HTTP/2 parser:

```java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import org.junit.jupiter.api.Test;

import static org.junit.jupiter.api.Assertions.*;

class Http2FrameHeaderTest {
    @Test
    void parsesLengthTypeFlagsAndStreamId() {
        ByteBuf wire = Unpooled.wrappedBuffer(new byte[] {
            0x00, 0x00, 0x02,       // DATA payload length = 2
            0x00,                   // DATA frame type
            0x01,                   // END_STREAM
            0x00, 0x00, 0x00, 0x01, // Stream ID 1
            0x4F, 0x4B              // "OK"
        });

        try {
            int length = wire.readUnsignedMedium();
            int type = wire.readUnsignedByte();
            int flags = wire.readUnsignedByte();
            int streamId = wire.readInt() & 0x7fffffff;

            assertEquals(2, length);
            assertEquals(0, type);       // DATA
            assertEquals(1, flags);      // END_STREAM
            assertEquals(1, streamId);
            assertEquals("OK", wire.readCharSequence(
                length, java.nio.charset.StandardCharsets.US_ASCII)
                .toString());
            assertEquals(0, wire.readableBytes());
        } finally {
            wire.release();
        }
    }
}
```

**Protocol condition:** A DATA frame is only valid after the stream has been opened with HEADERS. The `ByteBuf` test only parses bits and does not validate the full state machine. Netty `Http2FrameCodec` performs protocol-layer parsing/validation.

## 31. Mandatory Integration Tests for Multiplexing and TLS

| Scenario | Setup | Expected |
| --- | --- | --- |
| h2c prior knowledge | Real client sends preface + SETTINGS | Server accepts and returns response |
| Wrong HTTP/1.1 protocol | Send HTTP/1.1 to h2c-only port | Not "misdecoded" as an h2 request |
| Two concurrent streams | GET A/B on same parent | Responses go to their respective child streams |
| Out-of-order responses | Server completes B faster than A | A/B receive their exact contents |
| One stream reset | RST_STREAM A | B continues, parent remains healthy |
| Parent TCP close | Close socket while A/B are open | Both fail and clean up |
| GOAWAY drain | Server sends GOAWAY | No new streams created, valid drain |
| Stream limit | Small SETTINGS maxConcurrentStreams | Bounded rejection/queuing |
| Flow-control stall | Consumer does not read DATA | Sender pauses, no OOM |
| HPACK header block | Large/repeated headers | Decoder keeps valid state, enforces quota |
| Header bomb | Excessive decompressed size | Rejected per limit |
| TLS ALPN h2 | TLS handshake negotiates `h2` | Correct HTTP/2 pipeline runs |
| TLS ALPN http/1.1 | Fallback if allowed | Does not send h2 preface |
| Frame fragmentation | TCP splits 9-byte frame header | Parser remains accurate |
| Ping flood/empty DATA | Peer sends many control frames | Rate/CPU limits apply |
| ByteBuf leak | Cancel stream mid-DATA | Resources properly released |

For wire-level tests, you can use a real HTTP/2 client, packet captures after TLS termination, HTTP/2 conformance tools, or a fixture controlling TCP bytes. An `EmbeddedChannel` test of an **application child handler** only tests logic and does not replace full h2 codec interoperability tests.

## 32. Common Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating an HTTP/2 stream as a TCP socket | Excess connections, misunderstood lifecycle | One parent Channel, multiple child streams |
| Treating a DATA frame as a TCP segment | Broken parser on TCP splits | Use an HTTP/2 codec |
| Treating HTTP/2 DATA frames as chunked HTTP/1.1 | Double framing, protocol error | Use END_STREAM, no chunked TE |
| Treating stream ID 0 as a request | Confuses control frames | ID 0 is reserved for connection |
| Reusing stream IDs after close | Protocol error | Monotonic IDs, new connection when exhausted |
| Sending HEADERS without required pseudo-headers | Invalid request | Validate `:method`/`:scheme`/`:path`... |
| Sending uppercase HTTP/2 header names | Protocol error | Lowercase header names |
| Decoding HPACK independently per stream | Broken compression state | HPACK per direction/connection |
| Interleaving arbitrary frames within CONTINUATION | Corrupted header block | Let the codec handle framing |
| Confusing END_HEADERS with END_STREAM | Prematurely ending requests | Track end-of-stream per direction |
| Closing parent after one stream completes | Breaks sibling streams | Close/reset the specific child |
| Retrying non-deduped POST after stream timeout | Duplicate side effects | Idempotency key/transaction |
| Assuming RST_STREAM rolls back business work | False conclusions | Cancellation is best-effort |
| Assuming GOAWAY means all requests were unprocessed | Unsafe retries | Check last-stream-id/semantics |
| Treating SETTINGS_MAX_CONCURRENT_STREAMS as thread count | Wrong capacity planning | Stream count, separate EventLoop |
| Treating maxFrameSize as total body limit | OOM | Separate body/header quotas |
| Assuming flow-control window = CPU backpressure | Unbounded task queues | Bounded worker queues and deadlines |
| Assuming child isWritable reflects all windows | Parent queue fills up | Also enforce connection budget |
| Blocking EventLoop with `sync()` | Stalls all streams on parent | Async listeners/worker offload |
| Holding DATA ByteBuf past callback without retain | Use-after-release | Copy/retain and release clearly |
| Releasing DATA twice | IllegalReferenceCountException | Follow message ownership |
| Closing TLS per child stream | Pipeline/lifecycle errors | TLS lives only on parent |
| Using deprecated `Http2MultiplexCodec` | Reliance on legacy API | FrameCodec + MultiplexHandler |
| Treating EmbeddedChannel child test as ALPN test | Unverified wire/TLS | Real h2/h2c integration tests |
| Limiting only parent socket count | One socket holds too many streams | Stream + byte quotas |
| No drain deadline after GOAWAY | Hanging shutdown | Bounded graceful shutdown |

## 33. Practice Exercises

### Exercise A — Draw State Scopes

Draw a parent connection with three streams 1, 3, 5. Assign `Http2FrameCodec`, `Http2MultiplexHandler`, stream handlers, HPACK tables, flow windows, TLS session, and request timeouts to the proper connection or stream level.

### Exercise B — Analyze a Wire Frame

Given bytes:

```text
00 00 02 00 01 00 00 00 01 4F 4B
```

Identify `Length`, `Type`, `Flags`, `Stream ID`, and payload. Explain why this frame must not be sent first on an idle stream.

### Exercise C — Out-of-Order Responses

Client opens GET streams 1, 3, and 5. Server responds 5, 1, 3. Test that all result futures complete for their respective streams, not in arrival order on the parent connection.

### Exercise D — Half-Closed Stream

Client sends HEADERS END_STREAM; server has not yet returned DATA. Draw the stream state on each side. Explain why the parent must not be closed just because the client sent END_STREAM.

### Exercise E — Reset One Stream

Create two child streams A/B. Cancel A with RST_STREAM and verify B still completes. Observe A's pending tasks/ByteBufs/Promises being cleaned up.

### Exercise F — Flow Control

Simulate connection window remaining 20 KiB and stream A window remaining 60 KiB. Explain why the sender cannot immediately send 32 KiB of DATA even though stream A has credit. Design how the consumer returns credit once bytes are accepted.

### Exercise G — SETTINGS

Server advertises `MAX_CONCURRENT_STREAMS=2`. Client sends three requests on the same parent. Choose a bounded queue policy, verify the third stream does not exceed the limit, and give it its own deadline.

### Exercise H — HPACK and Header List

Generate many repeated headers and a very large header. Verify connection-wide compression state, header-list limit, memory usage, and handling when a peer violates limits.

### Exercise I — TLS ALPN

Configure an HTTPS server choosing `h2` or `http/1.1`. Use an HTTP/2-capable client and verify the right pipeline is installed. Verify certificate hostname instead of using trust-all to mask errors.

### Exercise J — GOAWAY and Retry

Server sends GOAWAY with last-stream-id=3 while the client has streams 1, 3, 5. Determine which request is guaranteed unprocessed by the server, which may have caused side effects, and safe retry conditions.

### Exercise K — Combining HTTP/1.1 Adapter

Use `Http2StreamFrameToHttpObjectCodec(true)` to reuse a `FullHttpRequest` handler. Compare aggregation/memory overhead and explain why the actual wire output remains HTTP/2 frames rather than HTTP/1.1 chunked encoding.

### Self-Assessment Questions

1. How do connection, stream, and frame differ in HTTP/2?
2. How many streams can be opened on a single TCP socket?
3. Why does HTTP/2 reduce HTTP-level HOL yet still suffer TCP-level HOL?
4. How many bytes long is an HTTP/2 frame header?
5. Does the 24-bit Length field include the 9-byte header?
6. Which frame types use Stream ID 0?
7. Do client-initiated streams use odd or even IDs?
8. Can a closed stream ID be reused on the same connection?
9. How does END_HEADERS differ from END_STREAM?
10. Why can a bodyless GET send HEADERS END_STREAM?
11. Does the HPACK table belong to the connection or the stream?
12. Why cannot arbitrary frames be interleaved within a single header block's CONTINUATION sequence?
13. Which pseudo-headers appear in a GET request and in a response?
14. Does HTTP/2 use Transfer-Encoding: chunked?
15. How many bytes are the two default flow-control windows?
16. Which HTTP/2 frames are subject to flow control?
17. Does SETTINGS_INITIAL_WINDOW_SIZE directly increase the connection window?
18. Does SETTINGS_MAX_CONCURRENT_STREAMS mean thread count?
19. How do RST_STREAM and GOAWAY differ in scope?
20. How does GOAWAY last-stream-id affect retries?
21. Can an HTTP/2 server receive TCP fragments split in the middle of a frame header?
22. What different responsibilities do Http2FrameCodec and Http2MultiplexHandler have?
23. Does a child Http2StreamChannel open a new TCP socket?
24. When is an outbound child considered to have opened a real HTTP/2 stream?
25. Why should raw ByteBuf not be sent directly to the head of a child pipeline?
26. Who manages the reference count of an inbound Http2DataFrame?
27. Why should a single stream timeout not close the parent?
28. How do ALPN h2 and h2c prior knowledge differ?
29. What does an EmbeddedChannel child handler test fail to prove?
30. What quotas are needed to protect against excessive concurrent streams and header bombs?

## 34. Key Takeaways

**A connection is the HTTP/2 transport/session; a stream is a bidirectional logical exchange unit; a frame is the binary unit on the wire.** A single TCP/TLS connection can carry many concurrent streams, each with its own ID and lifecycle. Frames have a 9-byte header, and frames of the same stream are identified by stream ID — TCP fragmentation does not alter the frame concept.

HTTP/2 uses **HEADERS/DATA + END_STREAM**, **not** HTTP/1.1 chunked transfer coding. HPACK maintains connection-scoped compression state. DATA is subject to flow control at both stream and connection levels; `MAX_CONCURRENT_STREAMS` limits stream count, not bytes or threads. RST_STREAM terminates only one stream, whereas GOAWAY affects the entire connection and requires proper last-stream-id/retry semantics.

In Netty 4.x, the parent pipeline uses `Http2FrameCodec` + `Http2MultiplexHandler`; child `Http2StreamChannel` handles each request/response via `Http2HeadersFrame` and `Http2DataFrame`. Keep state/timers/Promises per stream, manage ByteBuf ownership, never block the EventLoop, bound queues/bytes, configure TLS ALPN, and test multiple streams with out-of-order responses using real h2/h2c integration tests.

## 35. References

- RFC 9113 — HTTP/2: https://www.rfc-editor.org/rfc/rfc9113.html
- RFC 7541 — HPACK: https://www.rfc-editor.org/rfc/rfc7541.html
- RFC 9218 — Extensible Priorities for HTTP: https://www.rfc-editor.org/rfc/rfc9218.html
- Netty 4.1 `Http2FrameCodec`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodec.html
- Netty 4.1 `Http2FrameCodecBuilder`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2FrameCodecBuilder.html
- Netty 4.1 `Http2MultiplexHandler`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2MultiplexHandler.html
- Netty 4.1 `Http2StreamChannelBootstrap`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamChannelBootstrap.html
- Netty 4.1 `Http2HeadersFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2HeadersFrame.html
- Netty 4.1 `Http2DataFrame`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2DataFrame.html
- Netty 4.1 `Http2Settings`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2Settings.html
- Netty 4.1 `Http2StreamFrameToHttpObjectCodec`: https://netty.io/4.1/api/io/netty/handler/codec/http2/Http2StreamFrameToHttpObjectCodec.html

These examples use the Netty **4.1.x** API family and focus on connection/stream/frame structure along with ownership. Before applying in production, verify Javadocs for your exact dependency version, test HTTP/2 interoperability/TLS ALPN, flow control under load, and security policies. This content does not replace dedicated training-system QA.
