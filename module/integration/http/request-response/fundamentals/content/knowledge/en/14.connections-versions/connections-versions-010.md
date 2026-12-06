# Flow Control and Concurrent Stream Limits

An application is downloading an 80 MB report while needing to fetch `GET /v1/notifications/count` of only a few dozen bytes. Both requests may run on **two HTTP/2 streams over a single TCP connection**, or **two HTTP/3 request streams over a single QUIC connection**. Yet if the receiver processes the body slowly, flow-control windows empty, or active stream counts hit the cap, the small request may still wait. **Multiplexing does not mean unlimited streams, memory, or bandwidth.**

In this topic, distinguish **two independent questions**:

1. **Concurrency / stream limit:** *How many streams may be opened or active simultaneously?* Can a new request obtain a stream?
2. **Flow control:** *How many more bytes may an already-open stream send before the receiver grants additional quota?* A stream may open yet still be unable to transmit its body.

Alongside these sit **congestion control**, client/gateway connection limits, server worker counts, DB connection pools, HTTP caches, and timeouts. Any of these can slow down a request, yet **they are not the same limit**.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. We will connect flow control to URLs, methods, HTTP statuses, headers, bodies, caching, redirects, content negotiation, and transport errors to diagnose accurately when a request–response stalls.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **stream**, **connection**, **request**, **response**, **user session**, and **in-flight data**.
2. Explain **receiver-driven flow control**, **backpressure**, and credit replenishment mechanics.
3. Read HTTP/2 mechanics: **per-stream window**, **connection window**, `WINDOW_UPDATE`, and `SETTINGS_INITIAL_WINDOW_SIZE`.
4. Explain how `SETTINGS_MAX_CONCURRENT_STREAMS` differs from byte windows.
5. Note that HTTP/2 flow control applies only to **DATA frames**, not every frame type.
6. Explain how QUIC/HTTP/3 uses `MAX_STREAM_DATA`, `MAX_DATA`, `MAX_STREAMS`, and initial transport parameters.
7. Recognize that **QUIC MAX_STREAMS caps initiated streams cumulatively**, not identically to an HTTP/2 "active stream counter".
8. Distinguish **flow-control blocking**, **stream-limit blocking**, **congestion**, **TCP HOL**, **QPACK blocking**, and **backend queueing**.
9. Write a Java 17 client preferring HTTP/2, consuming streaming bodies, and enforcing **bounded application concurrency**.
10. Diagnose timeouts, stream resets, `429`/`503`/`504`, proxy conversion, and safe retries per HTTP semantics.

## 2. Map of Limit Layers

```mermaid
flowchart TB
    A["Application creates multiple HTTP requests"] --> B["Client concurrency policy\nSemaphore / task queue"]
    B --> C["HTTP connection pool\nConnection reuse / queue"]
    C --> D["HTTP/2 stream concurrency\nSETTINGS_MAX_CONCURRENT_STREAMS"]
    C --> E["HTTP/3 QUIC stream credits\nMAX_STREAMS"]
    D --> F["HTTP/2 DATA flow control\nStream window + connection window"]
    E --> G["QUIC STREAM flow control\nMAX_STREAM_DATA + MAX_DATA"]
    F --> H["TCP receive window / congestion control"]
    G --> I["QUIC congestion control / path"]
    H --> J["Gateway + origin + DB"]
    I --> J
```

This diagram is a **causal model**, not a single stack where HTTP/2 and HTTP/3 run simultaneously on the same connection.

| Mechanism | Question Answered | Common Units/Tools |
| --- | --- | --- |
| **Stream concurrency limit** | May another new stream be opened? | Stream count, `SETTINGS_MAX_CONCURRENT_STREAMS` (h2); stream credits/`MAX_STREAMS` (QUIC) |
| **Flow control** | How many more **bytes** may the sender transmit? | Windows/offsets, `WINDOW_UPDATE`, `MAX_DATA`, `MAX_STREAM_DATA` |
| **Congestion control** | How many bytes in flight can the network path sustain? | RTT, ACK, loss, congestion window |
| **TCP receive window** | How many bytes can the TCP receiver still buffer? | TCP advertised window |
| **HTTP connection pool** | Does client/gateway have an eligible connection? | Pool max/active/idle/waiters |
| **Thread/DB pool** | Does the backend have execution capacity? | Worker slots, DB connections, queue wait |
| **Rate limiting** | How many requests over time does policy allow? | Quota/rate, HTTP `429` if responded |
| **Business dependency** | Must request B wait for A's result? | Transactions, locks, business rules |

**A stream may open successfully yet be blocked from sending DATA.** Conversely, **connection windows may have ample space while the client still cannot open a new stream** once stream/concurrency limits are reached.

## 3. Requests, Streams, and Connections Are Not the Same Thing

An HTTP request is a message with a method, target URI, headers, and optional body; a response has a status, metadata, and optional body.

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

```

```http
HTTP/1.1 200 OK
Content-Type: application/json
Cache-Control: private, max-age=30

{"id":42}
```

In HTTP/1.1, there are no HTTP/2 stream IDs or QUIC stream IDs. Clients may **reuse a TCP connection sequentially** or open multiple connections. HTTP/1.1 pipelining lets multiple requests be outstanding on one connection, yet requires final responses in request order.

In HTTP/2, an ordinary HTTP request–response maps to one **HTTP/2 stream** with an ID. In HTTP/3, an ordinary request–response maps to one **client-initiated bidirectional QUIC stream**.

### 3.1. Two Requests on One HTTP/2 Connection

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: One TCP/TLS connection
    C->>S: Stream 1 HEADERS GET /v1/reports/7
    C->>S: Stream 3 HEADERS GET /v1/notifications/count
    S-->>C: Stream 3 HEADERS :status=200
    S-->>C: Stream 3 DATA + END_STREAM
    S-->>C: Stream 1 HEADERS :status=200
    S-->>C: Stream 1 DATA part A
    S-->>C: Stream 1 DATA part B + END_STREAM
```

HTTP/2 lets stream 3's response finish before stream 1's. Yet if the **connection-level flow-control window** runs out of credit, the server can temporarily **send no DATA** for any stream on that connection, even after emitting valid headers.

### 3.2. One Stream Is Not One User Session

- A TCP or QUIC connection identifies a **transport path**, not a user.
- A stream ID identifies a **logical transaction on a connection**, not an orderId or sessionId.
- Cookies, bearer tokens, authentication, and authorization are evaluated **per HTTP request**.
- CDNs/gateways can translate requests onto different upstream connection/stream IDs.
- Never assume two streams on one connection share the same `Authorization` or access rights.

## 4. What Is Flow Control?

**Flow control** is a receiver-side mechanism regulating how much more data the sender may transmit so it does not overwhelm the receiver's **receiving/buffering/consumption** capacity.

Think of a system with:

- A sender with data to send.
- A receiver with bounded buffers.
- The receiver advertising a **receive credit**.
- The sender tracking bytes sent against that credit.
- The receiver **granting more credit** once ready to accept more.

```mermaid
sequenceDiagram
    participant S as Sender
    participant R as Receiver

    Note over S,R: Receiver grants 64 KiB window
    S->>R: Send DATA/STREAM bytes within window
    Note over S: Remaining credit 0 → pause sending flow-controlled data
    Note over R: Application reads/consumes bytes, freeing capacity
    R-->>S: Grant more flow-control credit
    S->>R: Continue sending DATA/STREAM bytes
```

### 4.1. Flow Control Is Not Rate Limiting

| Flow Control | Rate Limiting |
| --- | --- |
| Protects receiver from flooding **bytes in flight/buffered** | Caps **request frequency/volume** per policy |
| Typically per stream and per connection | Typically per user, API key, IP, tenant, route |
| Receiver updates quota dynamically | Policy often measured per second/minute/window |
| Stalls without needing an HTTP response status | Can return HTTP `429 Too Many Requests` |
| Does not decide whether a request is allowed by business rules | Does not replace transport flow control |

For instance, a rate limit of "100 requests/minute" says nothing about how many DATA bytes of an 80 MB response a sender may currently transmit.

### 4.2. Flow Control Is Not Congestion Control

**Flow control** answers "does the receiver have buffer room?". **Congestion control** answers "can the network path sustain this sending rate?".

A receiver can consume data instantaneously so flow-control windows stay wide open, yet heavy network packet loss triggers congestion control to slow down. Conversely, the network path can be healthy while the client stops reading a response body, exhausting flow-control windows.

### 4.3. Backpressure Is Cross-Layer Behavior

**Backpressure** lets slow consumers signal/throttle producers from generating data too fast. Protocol flow control can form part of a backpressure chain:

```mermaid
flowchart LR
    A["Database / file producer"] --> B["Server response writer"]
    B --> C["HTTP flow control"]
    C --> D["Network transport"]
    D --> E["Client buffer / stream reader"]
    E --> F["JSON parser / consumer"]
    F -->|"Reads slowly"| E
    E -->|"Credit grows slowly"| C
    C -->|"Blocks sending more DATA"| B
    B -->|"Must pause producer"| A
```

If a server application loads an entire 2 GB file into RAM anyway despite backpressure from the HTTP stack, protocol flow control **alone cannot protect application memory**.

## 5. HTTP/2 Has Two Flow-Control Windows

HTTP/2 uses binary framing over one TCP connection. **DATA frames** are subject to two simultaneous limits:

1. **Stream-level flow-control window:** maximum DATA payload bytes the sender may transmit next for that stream.
2. **Connection-level flow-control window:** maximum combined DATA payload bytes the sender may transmit next across **all streams on the connection**.

```mermaid
flowchart TD
    C["HTTP/2 connection A\nConnection window"] --> S1["Stream 1 window\nGET /large"]
    C --> S3["Stream 3 window\nGET /fast"]
    C --> S5["Stream 5 window\nGET /events"]
    S1 --> D1["DATA of /large"]
    S3 --> D3["DATA of /fast"]
    S5 --> D5["DATA of /events"]
```

The sender may emit DATA on stream 3 only if **both stream-3 window and connection window have sufficient credit** for the intended DATA payload.

### 5.1. Initial Values

In HTTP/2, the default initial flow-control windows are:

- **65,535 octets** per stream.
- **65,535 octets** for the connection.

The **initial stream window** size can be adjusted via `SETTINGS_INITIAL_WINDOW_SIZE`; the connection window is increased using `WINDOW_UPDATE` on **stream 0**. Never assume adjusting the initial stream window automatically increases the connection window.

**These are limits on unreplenished data in flight, not maximum total body sizes.** An 80 MB response can still be transferred over many update cycles.

### 5.2. An Illustrative Calculation

Suppose a sender has three HTTP/2 streams ready to send DATA. At the observed moment:

```text
Connection window:  65,535 bytes
Stream 1 window:    65,535 bytes
Stream 3 window:    65,535 bytes
Stream 5 window:    65,535 bytes

Sender sends stream 1 DATA: 40,000 bytes

Remaining:
  Connection window: 25,535 bytes
  Stream 1 window:   25,535 bytes
  Stream 3 window:   65,535 bytes
  Stream 5 window:   65,535 bytes
```

Next, stream 3 wants to send 30,000 bytes. Even though stream 3 still has 65,535 bytes of credit, **the connection only has 25,535 bytes left**. The sender must not emit all 30,000 bytes at once under current windows; it must send at most what is allowed and **wait for a connection WINDOW_UPDATE** for the rest.

If stream 1 receives +50,000 bytes of credit **at stream 1 scope only**, while the connection window remains exhausted, sending DATA for both stream 1 and stream 3 remains blocked by the connection limit.

### 5.3. Outcome Table by Window State

| State | Stream 1 | Connection | Can Send Stream 1 DATA? |
| --- | ---: | ---: | --- |
| Credit available in both | 20 KB | 30 KB | Yes, up to fitting frame/window allowance |
| Stream credit exhausted | 0 | 30 KB | **No** |
| Connection credit exhausted | 20 KB | 0 | **No** |
| Both equal 0 | 0 | 0 | **No** |
| Only stream 1 UPDATED | Increased | Still 0 | **Not yet** |
| Connection UPDATED, stream 1 still 0 | 0 | Increased | **Not yet** |

This table addresses **flow-controlled DATA payloads**; it does not mean the application cannot process control frames, receive HEADERS, or update protocol state.

## 6. HTTP/2 WINDOW_UPDATE: Granting Additional Byte Credit

**`WINDOW_UPDATE`** is an HTTP/2 control frame used to increase the flow-control window available to the sender.

- `WINDOW_UPDATE` with a **specific stream ID** updates that stream's window.
- `WINDOW_UPDATE` with **stream ID = 0** updates the **connection** window.
- The window increment must be valid: non-zero and must not push the window past the protocol limit.
- Receivers must manage memory and consumption progress to avoid blindly granting excessive credit.
- This is a **control frame**, not an HTTP `200` response.

### 6.1. A 100 KiB Response

Suppose a DATA response is 102,400 bytes; the server starts with 65,535 bytes of stream and connection credit:

```mermaid
sequenceDiagram
    participant S as HTTP/2 Server
    participant C as HTTP/2 Client

    S-->>C: HEADERS stream 1: :status=200
    S-->>C: DATA stream 1 total 65,535 bytes (across multiple frames)
    Note over S: Initial stream + connection credits exhausted
    Note over C: Client reads/consumes body
    C->>S: WINDOW_UPDATE stream 1: +36,865
    C->>S: WINDOW_UPDATE stream 0: +36,865
    S-->>C: DATA stream 1: remaining 36,865 bytes + END_STREAM
```

Numbers are chosen so **total DATA equals 102,400 bytes**; actual framing splits DATA into frames not exceeding `SETTINGS_MAX_FRAME_SIZE` while respecting both windows. Real receivers **do not have to wait for windows to hit zero** before sending updates and may use different increment sizes and cadences.

### 6.2. HEADERS Are Not Subject to HTTP/2 DATA Flow Control

An often missed detail: in HTTP/2, **flow control applies to DATA frames**, not HEADERS, CONTINUATION, SETTINGS, PING, RST_STREAM, GOAWAY, or WINDOW_UPDATE.

That **does not** mean headers can grow unboundedly or control frames can be spammed without limit. They remain governed by:

- Framing/stream state rules.
- Header-list size and HPACK decoder limits.
- Memory/CPU caps and anti-abuse policies.
- TCP congestion and network capacity.
- Other protocol/implementation control limits.

### 6.3. Padding in DATA Also Counts

HTTP/2 flow-control accounting counts the **entire DATA frame payload**, including padding bytes and padding length when used, not just the application body bytes. Seeing a 10,000-byte body consume slightly more window is not necessarily a bug.

### 6.4. Each Direction Has Its Own Windows

HTTP/2 streams are **bidirectional**:

- Client sends DATA for a large request body → must respect **server receive windows**.
- Server sends DATA for a large response body → must respect **client receive windows**.
- Within one connection, each peer acts as sender/receiver depending on direction.
- **Request uploads** and **response downloads** can hit flow-control stalls independently.

Never use server→client window stats to diagnose a client→server upload stall.

## 7. HTTP/2 SETTINGS_INITIAL_WINDOW_SIZE Differs from WINDOW_UPDATE

`SETTINGS_INITIAL_WINDOW_SIZE` tells the peer the **initial window value applied to streams**. It adjusts existing open streams per protocol delta rules as well as future streams.

```text
Initial per-stream receive window:
  65,535

Server advertises SETTINGS_INITIAL_WINDOW_SIZE = 131,072

Peer adjusts stream windows by the matching delta.
Connection window does not automatically change from this setting.
```

One subtle detail: when the setting is reduced, adjusted stream windows can become **temporarily negative**. The sender **must not send new DATA** exceeding allowance; it waits for WINDOW_UPDATE/window progression to resume. Do not treat a negative window after a SETTINGS change as automatically a parser bug.

### 7.1. Related Settings/Frames with Different Purposes

| Name | What Is It? | Affects |
| --- | --- | --- |
| `SETTINGS_INITIAL_WINDOW_SIZE` | HTTP/2 SETTINGS parameter | Stream flow-control initial window |
| `WINDOW_UPDATE` | HTTP/2 frame | Increases a stream or connection window |
| `SETTINGS_MAX_CONCURRENT_STREAMS` | HTTP/2 SETTINGS parameter | Limit on concurrent streams opened by peer |
| `SETTINGS_MAX_FRAME_SIZE` | HTTP/2 SETTINGS parameter | Max **per-frame payload** accepted by peer |
| `SETTINGS_MAX_HEADER_LIST_SIZE` | HTTP/2 SETTINGS parameter | Advisory/capped header field section size |
| `SETTINGS_HEADER_TABLE_SIZE` | HTTP/2 SETTINGS parameter | Size of HPACK dynamic table used by encoder per rules |
| TCP receive window | TCP | Transport-layer byte flow |
| TCP congestion window | TCP | In-flight data per congestion state |

**The default single DATA frame payload limit is 16,384 bytes**, distinct from the 65,535-byte initial flow-control window. A stream can emit **multiple DATA frames** before needing more credit.

### 7.2. Do Not Confuse Frame Limits with Body Limits

`SETTINGS_MAX_FRAME_SIZE = 16,384` **does not mean response bodies are capped at 16 KB**. Likewise `INITIAL_WINDOW_SIZE = 65,535` does not cap bodies at 64 KiB. With streaming and credit updates, bodies can be vastly larger.

## 8. HTTP/2 SETTINGS_MAX_CONCURRENT_STREAMS: Active Stream Limit

`SETTINGS_MAX_CONCURRENT_STREAMS` caps **how many peer-initiated streams** an endpoint is willing to handle concurrently on one connection.

This is a **stream count**, not bytes, not requests/second, not HTTP connections, and not cumulative stream IDs ever opened.

### 8.1. Example Limit of 2 Streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    S-->>C: SETTINGS_MAX_CONCURRENT_STREAMS = 2
    C->>S: Stream 1 GET /large (open)
    C->>S: Stream 3 GET /slow (open)
    Note over C: Has third request yet already at 2 concurrent streams
    Note over C: Queue third request on client per policy
    S-->>C: Stream 3 response + END_STREAM
    C->>S: Stream 5 GET /fast (opened once slot frees)
    S-->>C: Stream 5 response + END_STREAM
```

This diagram shows **the client honoring the advertised limit**. An HTTP stack should not keep opening streams past the limit and treat the server's reaction as a business bug.

### 8.2. "Concurrent" Differs from "Connection Lifetime Total"

Even with `MAX_CONCURRENT_STREAMS=2`, one connection can serve **thousands of HTTP requests over time**, provided active streams never exceed the cap at any single moment.

```text
Turn 1: streams 1, 3 active
Stream 1 closed

Turn 2: streams 3, 5 active
Stream 3 closed

Turn 3: streams 5, 7 active
...
```

Stream IDs **are never reused** on the same connection, yet closing a stream frees a slot in the **concurrency budget**.

### 8.3. Advertised Limits and Internal Limits

HTTP/2's initial state does not mandate a universal fixed concurrent stream count like "every server defaults to 100". Before SETTINGS specifies a value, the protocol specifies no single universal default for `MAX_CONCURRENT_STREAMS`; implementations still enforce policy/resource limits.

In practice, servers, proxies, and HTTP clients apply their own thresholds to guard against overload. **Inspect actual received SETTINGS, queue metrics, and runtime configuration**, rather than assuming one example number applies everywhere.

### 8.4. Lowering the Setting While Streams Are Open

A peer may adjust SETTINGS during a connection's lifetime per rules. A lower limit affects **opening further streams** and enforcement policy, without automatically killing all already-valid open streams just because the config dropped.

Do not conclude every open stream is a violation merely from a "limit decreased" log.

### 8.5. Concurrency Limit Differs from Rate Limit

| Observation | Concurrency Limit | Rate Limit |
| --- | --- | --- |
| 100 requests completed in one minute | Normal even with active limit = 2 | Would exceed a 50/min quota |
| Two streams stay open a long time | Occupies 2 concurrency slots | Does not necessarily exceed requests/minute |
| Third request waits in client queue | Possibly max concurrent streams | Also possibly client policy |
| HTTP `429` | Not generated automatically by SETTINGS | Possibly rate limit at application/gateway |

`SETTINGS_MAX_CONCURRENT_STREAMS=2` **does not mean** the server allows only 2 requests per second.

## 9. Stream States and How a Stream Holds a Slot

HTTP/2 streams have states such as `idle`, `open`, `half-closed (local)`, `half-closed (remote)`, and `closed`, plus reserved states for legacy server push.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Open: HEADERS
    Open --> HalfClosedLocal: Local END_STREAM
    Open --> HalfClosedRemote: Remote END_STREAM
    HalfClosedLocal --> Closed: Remote END_STREAM
    HalfClosedRemote --> Closed: Local END_STREAM
    Open --> Closed: RST_STREAM / applicable error
    Closed --> [*]
```

This **simplified** diagram omits server-push cases and reset/trailer subtleties, yet clarifies:

- A client can send a bodyless `GET` with `END_STREAM` on HEADERS → **request direction finished**, stream still awaiting response.
- The server can send response HEADERS before finishing the body → **stream not closed yet**.
- A stream can still occupy a concurrency slot while one direction is half-closed.
- An infinite streaming response like SSE can hold a stream active for a long time.
- A client neglecting to read a body or properly cancel a stream reduces capacity for other requests.

### 9.1. Must Consume or Cancel Response Bodies

With HTTP clients, reading only `statusCode()` without handling the body can leave:

- Buffered/unconsumed body data sitting around.
- Flow-control windows unreplenished as expected.
- The stream stuck active.
- Connection pool efficiency degraded.
- Other requests waiting for slots or data progress.

Exact cancellation/closing mechanics depend on the library; the principle is **use an appropriate body handler, close/cancel when no longer needed, and enforce clear deadlines**.

## 10. A Combined Case: Slots Available, Yet Window Exhausted

Suppose an HTTP/2 server advertises:

```text
SETTINGS_MAX_CONCURRENT_STREAMS = 10
SETTINGS_INITIAL_WINDOW_SIZE    = 65535
```

Currently the client has only 2 active streams—clearly **below the limit of 10**. Yet stream 1's response is downloading a large file, consuming nearly the entire connection-level DATA window. If the client has not sent `WINDOW_UPDATE stream 0`, the server may **hold off sending stream 3's DATA**, even though stream 3 opened validly and its body is just 1 KB.

```mermaid
flowchart TD
    A["Active streams = 2 < concurrency limit 10"] --> B["Stream 3 opened validly"]
    B --> C{"Connection DATA window has credit?"}
    C -->|"No"| D["Stream 3 body waits for WINDOW_UPDATE on stream 0"]
    C -->|"Yes"| E{"Stream 3 window has credit?"}
    E -->|"No"| F["Wait for WINDOW_UPDATE stream 3"]
    E -->|"Yes"| G["Can send DATA within frame/window limits"]
```

**Do not bump `MAX_CONCURRENT_STREAMS` from 10 to 100 to fix a connection-window stall.** Conversely, raising windows from 64 KiB to 1 MiB **frees zero slots** when all allowed streams are open and the server blocks opening new ones.

## 11. The Reverse: Plenty of Window, Yet Zero Slots

Suppose:

```text
SETTINGS_MAX_CONCURRENT_STREAMS = 2
Remaining connection window     = 2 MiB
Remaining stream windows        = 1 MiB/stream

Active streams:
  1. GET /events (long-lived SSE)
  3. GET /large-download (long-lived download)

Client wants to open:
  5. GET /notifications/count
```

Request 5 must **wait for a stream slot**, despite huge amounts of flow-control credit available. You must address concurrency policy, stream lifetime, or additional connections per client/server policy—**not WINDOW_UPDATE**.

### 11.1. SSE, Downloads, and Long-Lived Streams

Certain endpoints produce **long-lived responses**:

- Server-Sent Events (SSE), `text/event-stream`.
- Large file downloads.
- Streaming JSON/logs.
- Reverse proxies streaming upstream responses.
- HTTP/2 CONNECT tunnels where supported.

Every long-lived stream occupies a slot, and slow body consumption adds flow-control stalls. Plan capacity for a **mix of short-lived and long-lived requests**, not just aggregate requests/second.

### 11.2. A Request Waiting for a Slot Might Not Have Hit the Network Yet

If the client queues a new request before opening a stream, the server may **not have received HEADERS for that request**. Do not search origin logs or look for `429` for a request never transmitted.

## 12. HTTP/2 and TCP: Two Distinct Data-Receiving Layers

HTTP/2 flow-control windows operate **above TCP**, while TCP runs its own flow and congestion controls.

```mermaid
flowchart TB
    A["Server app has JSON body to send"] --> B["HTTP/2 stream DATA window"]
    B --> C["HTTP/2 connection DATA window"]
    C --> D["TLS/TCP send buffers"]
    D --> E["TCP receive window"]
    E --> F["TCP congestion control / network"]
    F --> G["Client HTTP/2 decoder + body reader"]
```

This is a **conceptual diagram**, not the exact code-path sequence of every stack; flow and congestion controls jointly constrain transmission.

### 12.1. TCP Receive Window

The TCP receive window reflects the byte buffer a TCP receiver can accept. It **does not inspect HTTP stream IDs**, nor distinguish `/reports` JSON from `/notifications`.

The HTTP/2 connection window is the receive allowance for **DATA payloads** at the HTTP/2 layer. The two values need not match and are updated via separate mechanisms.

### 12.2. TCP Congestion Control

TCP congestion control limits in-flight traffic based on ACKs, RTT, packet loss, and algorithms. It protects the network path; do not attempt to "fix" it by raising `SETTINGS_INITIAL_WINDOW_SIZE` when packet loss/congestion is the true bottleneck.

### 12.3. TCP Head-of-Line Blocking

If a TCP segment is lost, trailing bytes may have to wait for gap recovery before TCP delivers contiguous data up to the HTTP/2/TLS stack. Multiple HTTP/2 streams share one ordered TCP byte stream and can stall together.

```mermaid
sequenceDiagram
    participant S as H2 sender
    participant N as TCP network
    participant R as H2 receiver

    S->>N: TCP segment carrying stream 1 DATA
    Note over N: Segment lost
    S->>N: Later segment carrying stream 3 DATA
    N-->>R: Bytes arrive yet TCP has an earlier gap
    Note over R: H2 parser cannot receive trailing bytes yet
    S->>N: Retransmission of missing bytes
    N-->>R: TCP byte stream restored
    Note over R: Stream 1 and stream 3 can proceed
```

**That is transport HOL, not an HTTP/2 `WINDOW_UPDATE` credit shortage.** Both can occur simultaneously; inspect TCP retransmissions alongside HTTP flow-control counters.

## 13. HTTP/3: Flow Control Moves Down to QUIC

HTTP/3 carries HTTP HEADERS/DATA frames inside **QUIC streams**. QUIC transports data reliably over UDP and enforces **per-stream and per-connection flow control** at the QUIC layer.

Important frames/values:

- **`MAX_STREAM_DATA`:** peer grants a higher send data offset limit for a stream.
- **`MAX_DATA`:** peer grants a higher total STREAM bytes limit across the entire connection per accounting rules.
- **`MAX_STREAMS`:** peer raises the limit on opened streams, tracked separately for bidirectional vs unidirectional.
- **`STREAM_DATA_BLOCKED`, `DATA_BLOCKED`:** notifies that the sender is currently blocked by flow control as applicable.
- **`STREAMS_BLOCKED`:** notifies that the sender cannot open more streams due to stream-count limits.
- **Initial transport parameters:** define initial data/stream quotas before updates arrive.

**HTTP/3 does not use HTTP/2's `WINDOW_UPDATE`.** QUIC uses its own transport control frames.

### 13.1. QUIC Bytes Differ from HTTP/2 DATA Bytes

In HTTP/2, flow control counts **DATA frame** payloads only, excluding HEADERS frames. In HTTP/3, QUIC flow control applies to **STREAM data bytes**, i.e., byte streams on QUIC streams carrying all of:

- HTTP/3 `HEADERS` frame bytes (QPACK header field sections).
- HTTP/3 `DATA` frame bytes and bodies.
- HTTP/3 control-stream bytes.
- QPACK encoder/decoder-stream bytes.

These categories travel in QUIC STREAM frames across their respective streams. **You cannot say "HTTP/3 flow-controls only DATA bodies like HTTP/2".** QUIC accounting operates on **stream offsets and total bytes**, not just one HTTP frame type.

### 13.2. A Two-Window QUIC Model

```mermaid
flowchart TD
    C["QUIC connection A\nMAX_DATA (total stream bytes)"] --> S0["Bidi stream 0\nMAX_STREAM_DATA"]
    C --> S4["Bidi stream 4\nMAX_STREAM_DATA"]
    C --> Q["Unidirectional streams\nHTTP/3 control + QPACK"]
    S0 --> A["HEADERS/DATA /large"]
    S4 --> B["HEADERS/DATA /fast"]
    Q --> D["SETTINGS and QPACK instructions"]
```

One connection-level limit is shared across many streams, including protocol-critical unidirectional streams. Resource/credit starvation can affect **control/QPACK progress** depending on scheduling and circumstances.

### 13.3. QUIC Flow Control Uses Offset Limits, Not "Negative Windows"

In QUIC, `MAX_STREAM_DATA` specifies a **maximum allowed stream offset** the sender must not exceed. The receiver raises the permitted offset as capacity frees up; do not expect QUIC to exhibit negative windows from `SETTINGS_INITIAL_WINDOW_SIZE` changes like HTTP/2.

Similarly, `MAX_DATA` is a connection-wide limit across cumulative stream offsets/bytes; retransmitted data **does not consume new quota twice** when resending offsets already accounted for.

### 13.4. Counting Directions

A QUIC bidirectional stream carries data in **two directions**:

- Client sends request headers/body → obeys **server-advertised** limits in client→server direction.
- Server sends response headers/body → obeys **client-advertised** limits in server→client direction.
- `initial_max_stream_data_bidi_local`/`initial_max_stream_data_bidi_remote`/`initial_max_stream_data_uni` govern per-stream-type limits by initiator and stream type.
- Never use server response limits to deduce client request upload limits.

## 14. HTTP/3: Stream Count Limits Live in QUIC, Not h2 SETTINGS

HTTP/3 **does not use** HTTP/2's `SETTINGS_MAX_CONCURRENT_STREAMS`. QUIC limits streams via:

- Transport parameters `initial_max_streams_bidi` and `initial_max_streams_uni`.
- `MAX_STREAMS` frames to raise quotas.
- `STREAMS_BLOCKED` to signal stream-credit exhaustion when appropriate.

### 14.1. Four QUIC Stream Types

In QUIC v1, stream IDs encode **initiator** and **directionality**:

| Stream Type | Example Stream ID Sequence | HTTP/3 Role |
| --- | --- | --- |
| Client-initiated bidirectional | `0, 4, 8, 12, ...` | **Ordinary HTTP/3 request–responses** |
| Server-initiated bidirectional | `1, 5, 9, ...` | Supported by QUIC, not ordinary HTTP/3 request streams |
| Client-initiated unidirectional | `2, 6, 10, ...` | Client control/QPACK streams |
| Server-initiated unidirectional | `3, 7, 11, ...` | Server control/QPACK/push streams when used |

**QUIC stream 0 can be a valid HTTP/3 request stream.** Never confuse it with **HTTP/2 stream ID 0** reserved for connection control frames.

### 14.2. Why Is MAX_STREAMS Not Identical to "Active Stream Count"?

QUIC `MAX_STREAMS` tells the peer the **cumulative count of streams permitted to be initiated** of a given type, based on stream count/IDs opened over time. Credit can be increased after older streams close to allow opening new ones.

It is not a "currently exact N active requests" field, nor identical to HTTP/2's `SETTINGS_MAX_CONCURRENT_STREAMS`.

```text
Simple example:
  MAX_STREAMS bidi = 2
  Client may initiate bidi streams 0 and 4.

When stream 0 completes:
  Server may grant more quota:
  MAX_STREAMS bidi = 3

Client is allowed to initiate stream 8.
Old stream IDs are never reused.
```

If quota is not incremented, closing an old stream **does not automatically let the client exceed the advertised cumulative stream count**. This is an important detail when explaining why a QUIC client still waits for `MAX_STREAMS` even after finishing prior requests.

### 14.3. Unidirectional Streams Also Consume Credit

An HTTP/3 endpoint needs **unidirectional streams** for control and QPACK (encoder/decoder), typically at least three types per HTTP/3 setup. If QUIC uni stream quota is too low, HTTP/3 may **fail to open required protocol streams**.

Do not take total remaining uni streams and assume they can all serve GET requests. Ordinary GETs travel on **client-initiated bidirectional streams**.

### 14.4. MAX_STREAMS Differs from MAX_DATA and MAX_STREAM_DATA

| QUIC Limit | Unit | When Exhausted |
| --- | --- | --- |
| `MAX_STREAMS` bidi | **Initiated stream count** | Cannot open another new bidi stream |
| `MAX_STREAMS` uni | **Initiated stream count** | Cannot open another new uni stream |
| `MAX_STREAM_DATA` | **Bytes/offset** of one stream | That stream cannot send more STREAM data |
| `MAX_DATA` | **Total stream-data bytes** of connection | Cannot send new data on streams past limit |
| Congestion window | **In-flight network data** | Sender awaits ACKs or throttles rate |
| HTTP rate limit | **Requests/time** | HTTP policy may return `429` |

Increasing `MAX_DATA` does not help when lacking quota to **open a new stream**; increasing `MAX_STREAMS` does not help when a stream is blocked by **MAX_STREAM_DATA**.

## 15. An HTTP/3 Request Opened, Yet the Body Has Not Arrived

Suppose a client uploads 1 MiB via `POST /v1/uploads` on QUIC request stream 0. The server permits creating the bidi stream, yet the **server receive stream-data limit** currently leaves only a small allowance.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant S as HTTP/3 Server

    Note over C,S: Bidi stream 0 is open
    C->>S: HEADERS POST /v1/uploads
    C->>S: DATA bytes within MAX_STREAM_DATA and MAX_DATA
    Note over C: Hits stream-data limit → pauses sending new bytes
    Note over S: App reads/consumes data and frees capacity
    S-->>C: QUIC MAX_STREAM_DATA raises stream 0 limit
    S-->>C: QUIC MAX_DATA if connection limit needs raising
    C->>S: Remaining DATA bytes then FIN
    S-->>C: HEADERS :status=201 + DATA response + FIN
```

This is a logical model: in reality **HTTP/3 DATA sits inside QUIC STREAM data bytes**, while `MAX_STREAM_DATA` and `MAX_DATA` are transport-layer **QUIC frames**. Updates can arrive before quotas hit zero; servers are not forced to wait until buffers empty completely.

### 15.1. Having Body Bytes Does Not Mean the Body Is Complete

An HTTP/3 stream having HEADERS and partial DATA does not guarantee the request finished. Complete stream data and a valid FIN (or corresponding termination) must be received.

Just like `END_HEADERS` is not `END_STREAM` in HTTP/2, before writing data to a DB, applications must verify body size, schema, and completeness per contract.

## 16. Flow-Control Stalls Differ from QPACK Blocking

HTTP/3 uses **QPACK** to compress header fields. A HEADERS field section can reference a dynamic entry not yet arrived at the decoder on the encoder stream.

```mermaid
sequenceDiagram
    participant E as QPACK Encoder
    participant R as HTTP/3 Request Stream
    participant D as QPACK Decoder
    E->>D: Encoder instruction INSERT entry A (in transit)
    E->>R: HEADERS field section referencing A
    R->>D: HEADERS arrives before INSERT A
    Note over D: Wait for entry A → QPACK blocked
    E->>D: INSERT A arrives completely
    Note over D: Header decoding progresses
```

This is a **header compression dependency**, not directly a shortage of `MAX_STREAM_DATA` or `MAX_STREAMS`. QPACK enforces `SETTINGS_QPACK_BLOCKED_STREAMS` to bound how many streams may block under its rules.

| Issue | Is Stream Open? | Can Transport Bytes Be Sent? | What Is Missing? |
| --- | --- | --- | --- |
| QUIC `MAX_STREAMS` limit | **New stream not yet opened** | Cannot send data on new stream | Stream-opening credit |
| QUIC `MAX_STREAM_DATA` limit | Already open | Cannot send more bytes past per-stream limit | Stream-data credit |
| QUIC `MAX_DATA` limit | Already open | Cannot send new bytes past connection limit | Connection-data credit |
| QPACK blocked HEADERS | Open and HEADERS bytes may have arrived | Can receive STREAM bytes, yet **cannot decode field section** | Dynamic table insertion state |
| Constrained congestion window | May already be open | Network packet emission capped | ACK/congestion capacity |
| Backend queue | Request received/decoded | Transport may be healthy | Worker/DB/other resource |

Never try fixing QPACK blocking by blindly raising `MAX_STREAMS`.

## 17. HTTP/2 vs HTTP/3: Accurate Comparison

| Aspect | HTTP/2 | HTTP/3 over QUIC |
| --- | --- | --- |
| Transport | TCP | QUIC/UDP |
| Request stream ID | Client typically 1,3,5... | Client bidi typically 0,4,8... |
| Request–response framing | HEADERS/DATA, `END_STREAM` | HEADERS/DATA on QUIC stream, FIN |
| Header compression | HPACK | QPACK |
| Stream concurrency limit | `SETTINGS_MAX_CONCURRENT_STREAMS` | QUIC initial stream limits/`MAX_STREAMS` |
| Stream limit model | Active peer-opened streams on connection | Initiatable stream quota incremented cumulatively |
| Flow control | HTTP/2 stream/connection windows | QUIC per-stream/connection limits |
| What HTTP flow control counts | DATA frame payload (including padding) | QUIC STREAM data bytes (HEADERS, DATA, control, QPACK) |
| Credit increase signal | `WINDOW_UPDATE` | `MAX_STREAM_DATA` / `MAX_DATA` |
| Blocked signal | Stack tracks window remaining | `STREAM_DATA_BLOCKED`, `DATA_BLOCKED`, `STREAMS_BLOCKED` |
| Congestion control | TCP | QUIC |
| Loss HOL | Shared TCP byte order affects streams | QUIC stream reassembly avoids TCP byte-order HOL; shared limits remain |

## 18. Why Do Window Sizes Affect Throughput?

Even when receiver and server are fast, **round-trip time (RTT)** limits how fast credit updates travel back to the sender.

Suppose the network path has a high **bandwidth–delay product (BDP)**:

\[
\text{BDP} \approx \text{Bandwidth} \times \text{RTT}
\]

If a sender emits data matching the initial 65,535-byte window and must wait 100 ms RTT for a `WINDOW_UPDATE` or `MAX_DATA` before sending more, average link utilization drops below capacity.

### 18.1. Do Not Blindly Copy One Formula

The BDP calculation is a **theoretical intuition**, not a fixed constant to hardcode everywhere. Real throughput depends on:

- Congestion control and packet loss.
- Actual TCP/QUIC buffers and OS auto-tuning.
- Receiver reading speed and app memory limits.
- Total concurrent streams sharing one connection window.
- Proxy buffering across hops.
- SETTINGS/update cadence in each direction.

Enlarging windows can boost throughput in some workloads **while increasing potential outstanding/buffered data**, especially with thousands of streams/connections. Do not use BDP math as an excuse to set infinite windows.

### 18.2. A Memory Trade-Off Example

Suppose a server allows 200 concurrent streams and each stream gets a few MiB of receive credit. Total *potentially in-flight* data across streams can be huge, even though the connection window adds an outer bound.

**Do not simply multiply 200 × stream window and assert RAM is definitely pre-allocated for all of it.** That is a **ceiling on permitted data flow**, whereas actual RAM depends on connection window, buffering strategy, body consumption, and stack. Still, raising limits **must be assessed for memory risk**.

## 19. Avoiding Deadlocks and Stalls During Bidirectional Streaming

Suppose a client uploads a large body while awaiting a server response; the server meanwhile waits for the entire upload before replying. If both client and server apps **stop reading incoming data**, fail to free buffers, or fail to advance windows, both can stall at the application layer while TCP/QUIC stays connected.

```mermaid
sequenceDiagram
    participant C as Client app
    participant S as Server app

    C->>S: POST headers + partial request DATA
    Note over C: Waits for response before continuing producer
    Note over S: Waits for complete request body before responding
    Note over C,S: Can stall/deadlock due to read/write policy, windows, and app dependency
```

This is **one risky pattern**, not claiming every full-duplex upload/response deadlocks. Mitigations:

1. Read/consume request bodies per contract before requiring full payload where streaming applies.
2. Let producers respect network/HTTP library backpressure.
3. Avoid holding long business locks while waiting indefinitely on the peer.
4. Enforce deadlines, max body sizes, and cancellation.
5. When protocols allow bidirectional streaming, design explicit state machines.
6. Upon canceling a request, release stream/response body/resources promptly.

### 19.1. Flow Control Protects the Receiver, Not an Unbounded Producer

If a server generates 2 GB into an in-memory queue before feeding the HTTP stack, HTTP flow control only stops excessive wire DATA—**it does not stop the application queue from growing to 2 GB** while the producer keeps running.

You still need **bounded queues**, streaming reads, chunking, and cancellation at the application layer.

## 20. HTTP/1.1: No SETTINGS_MAX_CONCURRENT_STREAMS

HTTP/1.1 has persistent connections, historical request pipelining, and body framing, yet **no HTTP/2 stream IDs**. Concurrency is normally constrained by:

- Client TCP connections per origin.
- Gateway connection pools.
- In-flight requests in the application.
- Worker threads / event-loop scheduling.
- Backend queue/capacity.
- Network TCP flow/congestion control.

### 20.1. HTTP/1.1 Pipelining Is Not Multiplexing

On a pipelined HTTP/1.1 connection, final responses must match request order. If the first request has a large/slow response, subsequent responses suffer **HTTP head-of-line blocking**.

HTTP/2/3 eliminate inter-stream FIFO at the HTTP layer, yet introduce new stream/flow limits. Never claim "switching h1 → h2 automatically increases concurrent requests to infinity".

### 20.2. Multiple h1 Connections vs Multiple h2 Streams

```mermaid
flowchart TB
    C["Client with 3 requests"]
    C --> H1A["H1 TCP connection A"]
    C --> H1B["H1 TCP connection B"]
    C --> H1C["H1 TCP connection C"]
    C --> H2["One H2 TCP connection\nStreams 1,3,5"]
    C --> H3["One H3 QUIC connection\nBidi streams 0,4,8"]
```

This diagram merely compares **possible deployment layouts**. Real HTTP clients may open multiple h2/h3 connections, queue requests, or switch connections as policies, origins, and resource limits dictate.

## 21. Proxy Hops Can Apply Different Limits

An application path may look like:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 / QUIC"| E["CDN Edge"]
    E -->|"HTTP/2 / TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 pool"| O["Java Origin"]
    O --> DB["Database"]
```

Limits per hop:

| Hop | Concurrency/Flow Control | Symptom |
| --- | --- | --- |
| Browser → CDN h3 | QUIC stream credits, flow control, congestion, QPACK | Browser queues, h3 streams stall |
| CDN → Gateway h2 | `MAX_CONCURRENT_STREAMS`, `WINDOW_UPDATE`, TCP | Gateway hasn't received request or response DATA stalls |
| Gateway → Origin h1 | Upstream connection pool, server workers | Requests queue awaiting connections |
| Origin → DB | DB connection pool/locks/queries | Handler waits for resources despite healthy network |

**HTTP/3 in the browser does not prove HTTP/3 to the origin.** A GET can be delayed by the gateway's HTTP/1.1 pool to the origin while the frontend QUIC stream is not flow-control blocked at all.

### 21.1. Versions and Flow Limits Are Per Connection/Hop

- HTTP/2 `WINDOW_UPDATE` applies only to **that HTTP/2 connection**.
- QUIC `MAX_DATA` applies only to **that QUIC connection**.
- Proxies can read frontend DATA, buffer it, or stream it upstream.
- Proxies must propagate **backpressure across both hops** to avoid unbounded buffer growth.
- Stream IDs and flow-control windows **do not pass end-to-end verbatim** across proxy conversion.

### 21.2. A Proxy Waiting on Upstream May Hold the Frontend Stream Open

A gateway waiting on an upstream DB/HTTP connection may already have received **HEADERS** from the browser and kept the frontend request stream open. The client sees an active stream for a long time, yet the real cause is an **upstream queue**, not a per-stream flow window.

Only per-hop tracing separates these.

### 21.3. Gateway-Generated HTTP Codes

A gateway can return `502`, `503`, or `504` when failing to obtain an upstream response. These statuses are **HTTP responses** if the gateway actually generated them; they **are not emitted automatically** just because `MAX_STREAMS`, `WINDOW_UPDATE`, or `MAX_DATA` paused transmission.

## 22. Caching and Conditional Requests Affect Load

HTTP caches can **reduce how many requests flow to the backend**, relieving queue/stream pressure, though caching does not change how a connection's flow control works.

### 22.1. CDN HIT and MISS

```mermaid
sequenceDiagram
    participant C as Client
    participant E as CDN Cache
    participant O as Origin

    C->>E: GET /v1/products/42
    alt Fresh cache HIT
        E-->>C: 200 + cached body
        Note over O: Receives no request this turn
    else Cache MISS
        E->>O: GET /v1/products/42
        O-->>E: 200 + representation
        E-->>C: 200 + body
    end
```

The browser may see `h3` on a cache HIT while the origin **never received a request**. Do not count cache-served requests in upstream active-stream concurrency if they never traversed upstream.

### 22.2. ETag and 304

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "p42-v7"

```

```http
HTTP/1.1 304 Not Modified
ETag: "p42-v7"
Cache-Control: public, max-age=60

```

`304` **carries no response body**, avoiding representation retransmission and reducing bytes subject to flow control. A CDN can use its stored copy to return `200` with body to a client that sent no precondition.

However, `304` is still **a logical HTTP response** with headers/status; it does not release a stream slot before the stream finishes per framing.

### 22.3. Cache Policies and Private Data

- `Cache-Control: private` stops shared caches from serving one user's representation to others.
- `Cache-Control: no-store` instructs HTTP caches not to store per rules.
- `Cache-Control: no-cache` allows storing yet requires revalidation before reuse.
- `ETag`/`If-None-Match` provides representation validators.
- `Vary` shapes cache keys by request fields.
- HPACK/QPACK dynamic tables **are not HTTP caches**.

**Never leak account data via public caching just to cut upstream stream counts.**

## 23. Content Negotiation and Body Size: Indirect Impact on Flow

HTTP method/URI/status keep their semantics even as versions and flow-control policies change.

Example of two requests to the same endpoint:

```text
GET /v1/reports/7
Accept: application/pdf
Accept-Language: vi

GET /v1/reports/7
Accept: application/json
Accept-Language: en
```

A 20 MB PDF response vs a 2 KB JSON response places vastly different demands on **DATA/STREAM bytes**. If large bodies consume connection windows/congestion budgets, small responses can be impacted depending on scheduling and backpressure.

### 23.1. Shrinking Body Bytes Relieves Pressure

- Pagination or valid range requests if supported by the application.
- Field projection where the contract permits.
- Compressing representations via `Content-Encoding: gzip` or `br` when negotiated via `Accept-Encoding`.
- Caching eligible responses.
- Separating streaming vs short-lived traffic via capacity policies.
- Considering scheduling priority without violating flow-control limits.

**`gzip`/`br` compress bodies; HPACK/QPACK compress header fields.** `Content-Type` is media type, whereas `Content-Encoding` is content coding; never swap the two.

### 23.2. Vary Prevents Serving the Wrong Cached Representation

If `Accept-Language` or `Accept` affects the representation, caches may need `Vary: Accept-Language, Accept` to reuse the right variant. Moving from h2 to h3 does not change this rule.

### 23.3. Status Codes Related to HTTP Semantics

`406 Not Acceptable`, `415 Unsupported Media Type`, `206 Partial Content`, and `304 Not Modified` each have HTTP meanings; none are flow-control signals. A `206` response with Range must obey `Content-Range`/representation semantics and must never be emitted simply because a server is low on stream windows.

## 24. Redirects: New Requests May Need New Stream Slots

A server may return:

```http
HTTP/1.1 308 Permanent Redirect
Location: /v2/products/42
Content-Length: 0

```

When the client follows a redirect, it makes a **new HTTP request** to `Location`. Over h2/h3, the new request generally needs a **new stream** or another connection depending on origin/policy.

- `307`/`308` require keeping method/body when client auto-follows.
- `303` typically transitions to GET except HEAD.
- `301`/`302` have historical behaviors for POST across many clients.
- Redirecting to another host requires protecting Authorization/cookie scope.
- Multiple redirects increase request count and add dependencies/waits, yet **do not by themselves prove a flow-control stall**.

`Alt-Svc` advertising HTTP/3 alternative service **is not** a `3xx` redirect, and QUIC Retry during handshakes **is not** an HTTP redirect.

## 25. Do Flow-Control Stalls Return an HTTP Status?

**Not necessarily.** When flow-control credit runs out, standard stacks **wait for more credit**. It does not automatically turn into `429` or `503`. If a timeout/policy triggers, the result depends on client, gateway, and protocol.

| Signal | Is It an HTTP Response Status? | Interpretation |
| --- | --- | --- |
| `:status=200` with complete body | **Yes** | HTTP success per response |
| `:status=429` | **Yes** | Quota/rate limit per API policy |
| `:status=503` | **Yes** | Server/gateway temporarily unavailable |
| `:status=504` | **Yes** | Gateway upstream timeout |
| HTTP/2 `WINDOW_UPDATE` | **No** | Increases DATA flow-control window |
| HTTP/2 `SETTINGS_MAX_CONCURRENT_STREAMS` | **No** | Concurrent stream limit |
| HTTP/2 `RST_STREAM` | **No automatic status** | Stream reset/aborted; may lack HTTP response |
| QUIC `MAX_STREAM_DATA`/`MAX_DATA` | **No** | Increases data limits |
| QUIC `MAX_STREAMS` | **No** | Increases stream-initiation credits |
| QUIC `STREAMS_BLOCKED` | **No** | Sender reports stream-open blocked |
| HTTP/3 QPACK blocked field section | **No** | Decoder awaits dynamic entry |
| QUIC `CONNECTION_CLOSE` | **No automatic status** | Transport connection closed |
| TCP reset / TLS handshake failure | **No automatic status** | Network/security failure |

If a client reports `status=0` in an SDK on network errors, that is an **SDK convention**, not a standard HTTP status code.

### 25.1. Seeing :status=200 Does Not Guarantee a Complete Body

A client can receive response HEADERS `:status=200`, stall due to an exhausted window, and then hit a stream reset or connection close before the full body arrives.

To conclude a response is complete, check:

- Did HTTP/2 end the response with a valid `END_STREAM`?
- Did HTTP/3 end the response direction with a valid QUIC FIN?
- Do body bytes match `Content-Length` if present and applicable?
- Did the application parse/validate the representation through the end?
- Are checksums/integrity requirements satisfied?

A successful HTTP status **cannot rescue a mid-transfer truncated body**.

### 25.2. Severe Errors When Exceeding Windows

A sender violating flow-control limits can trigger a **protocol error**:

- HTTP/2 can report `FLOW_CONTROL_ERROR` at the applicable scope.
- QUIC defines transport `FLOW_CONTROL_ERROR` when a peer exceeds data limits.
- QUIC exceeding stream-count limits can trigger `STREAM_LIMIT_ERROR` per rules.
- HTTP/3 malformed frames/messages can trigger dedicated H3 protocol errors.

**Do not equate protocol error codes with HTTP `500`.** There may be no HTTP response status/body if the decoder/transport rejects before reaching the application.

## 26. Timeouts, Cancellation, and Graceful Shutdown

A request can wait on a **slot**, **window**, **network**, or **backend**. Timeouts must be understood at their exact scope:

| Timer/Deadline | Scope | When Expired |
| --- | --- | --- |
| HTTP client total request deadline | One request | Cancels/fails request; side effects may have happened |
| Pool-acquire timeout | Client/gateway | Request may not have been sent yet |
| Connect/TLS/QUIC handshake timeout | Connection setup | HTTP request unlikely to have reached endpoint |
| Idle timeout | Connection/transport | Connection may close when lacking valid activity |
| Upstream response timeout | Gateway to origin | Gateway may generate `504` |
| Server handler deadline | Business processing | Handler aborts/times out per policy |
| Flow-control progress timeout | Stack/application policy | May reset stream/connection depending on scenario |
| QPACK blocked/decode timeout | HTTP/3 stack policy | May error/cancel; not `504` by default |

### 26.1. Cancellation Must Release Resources

When a user closes a screen loading a report, the client can cancel the request:

- HTTP/2 sends appropriate `RST_STREAM`.
- QUIC/HTTP/3 sends `RESET_STREAM`/`STOP_SENDING` depending on direction and reason.
- The application must abort/release file readers, DB cursors, subscriptions, and buffers.
- Never keep a stream open indefinitely once the application no longer cares about the result.

### 26.2. RST_STREAM Need Not Close the HTTP/2 Connection

A stream reset frees business/stream slots while the connection continues serving other streams. Likewise, a QUIC stream reset does not mean the QUIC connection must close.

`GOAWAY` in HTTP/2 or HTTP/3 is a **drain/graceful shutdown** mechanism, different from `503` and not returning an HTTP status for every running request.

### 26.3. Receiving DATA After Reset Still Requires Accounting

When an HTTP/2 stream resets, DATA frames **already in flight** can still arrive afterward. Implementations must keep updating connection-level flow accounting per rules; never blindly "restore the entire window" in ways that desynchronize in-flight counts.

That is why hand-rolling raw HTTP/2 framing/flow control without a complete state machine risks breaking the connection.

## 27. Retries: Do Not Treat Timeouts as Proof a Request Was Unprocessed

A `POST /v1/orders` may have committed at the origin before the response arrived, while the client timed out due to a flow-control stall, gateway queue, or network reset.

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Write succeeded
    Note over C,G: Response to client delayed/lost
    O-->>G: 201 Created + Location
    Note over C: Uncertain whether operation committed
```

If the client retries `POST` immediately, it can create a **duplicate order**.

### 27.1. Retry Table by Method

| Method | HTTP Semantics | Retry After Timeout/Stream Reset |
| --- | --- | --- |
| `GET`, `HEAD` | Safe/idempotent | Can retry with limits if endpoint follows semantics |
| `PUT` | Idempotent in intended effect | Check conditional requests/ETag and side effects |
| `DELETE` | Idempotent in intended effect | Next attempt's status may differ; check contract |
| `POST` | Not idempotent by default | Requires server-supported idempotency key or reconciliation |
| `PATCH` | Not idempotent by default | Depends on patch semantics and business contract |

`Idempotency-Key` is an **application-contract HTTP header field**, not an HTTP/2 WINDOW_UPDATE, QUIC MAX_STREAMS, or automatic protocol solution.

### 27.2. Enforce Deadlines and Retry Budgets

- Limit retry attempts.
- Use a total deadline instead of infinite retries.
- Apply exponential backoff and jitter.
- Prevent client, gateway, and services from multiplying retries simultaneously.
- Log correlation IDs/idempotency keys safely without exposing credentials.
- For writes, prefer **reconciling state** when outcomes are unknown.

**Changing flow-control windows does not make POST idempotent.**

## 28. Java 17 HttpClient: Observing HTTP/2 and Reading Bodies Properly

JDK 17's `java.net.http.HttpClient` supports HTTP/1.1 and HTTP/2. It **does not provide HTTP/3 in the standard JDK 17 API**. HTTP/2 framing, HPACK, windows, and stream IDs are managed by the HTTP stack, never configured manually via `HttpRequest.header`.

Hostname `api.example.test` in code is **illustrative**; when practicing, use a real HTTPS endpoint you are permitted to test.

### 28.1. Preferring HTTP/2 and Observing Negotiated Version

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class H2VersionProbe {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

        HttpRequest request = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/products/42"))
            .timeout(Duration.ofSeconds(5))
            .header("Accept", "application/json")
            .GET()
            .build();

        HttpResponse<String> response = client.send(
            request,
            HttpResponse.BodyHandlers.ofString()
        );

        System.out.println("Actual version: " + response.version());
        System.out.println("Status: " + response.statusCode());
        System.out.println("Content-Type: " +
            response.headers().firstValue("Content-Type")
                .orElse("(none)"));
        System.out.println("Body: " + response.body());
    }
}
```

**Notes:**

1. `Version.HTTP_2` is the desired/preferred version, **not a guarantee** the peer selected HTTP/2.
2. `response.version()` shows the version the Java client used **on the client hop**, not upstream gateway→origin.
3. `response.statusCode()` is the HTTP status, **not how much stream window remains**.
4. `BodyHandlers.ofString()` is convenient for small bodies; large responses need streaming/bounded memory.
5. Never add custom `WINDOW_UPDATE` to headers; that is a **control frame** managed by the library.
6. Never spoof `Host` to bypass authority/TLS policies; use valid URIs and proper client configuration.

### 28.2. Reading Responses via InputStream to Avoid Buffering Everything in RAM

```java
import java.io.IOException;
import java.io.InputStream;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class StreamingBodyClient {
    public static void main(String[] args)
            throws IOException, InterruptedException {

        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        HttpRequest req = HttpRequest.newBuilder()
            .uri(URI.create(
                "https://api.example.test/v1/reports/7"))
            .timeout(Duration.ofSeconds(30))
            .GET()
            .build();

        HttpResponse<InputStream> res = client.send(
            req, HttpResponse.BodyHandlers.ofInputStream());

        System.out.println(res.version() + " " + res.statusCode());

        // Read body in batches; avoid building giant String/file in memory.
        try (InputStream in = res.body()) {
            byte[] buf = new byte[8192];
            long totalBytes = 0;
            int n;
            while ((n = in.read(buf)) != -1) {
                totalBytes += n;
                // Production: write to file/backpressured consumer,
                // checksum/validate, and enforce size limits.
            }
            System.out.println("Received body bytes=" + totalBytes);
        }
    }
}
```

**Flow-control lesson:** the consumer reads the body in batches instead of holding the full representation in RAM. The HTTP stack can tie reading progress to backpressure/window updates depending on implementation. **Do not assume every `read(8192)` emits an exact `WINDOW_UPDATE(+8192)`**; libraries apply batching/buffering policies.

When you no longer need the body, **close/cancel properly** to free resources. Reading slowly can be intentional, yet understand how it affects stream/connection capacity.

### 28.3. Bounding Application Concurrency with a Semaphore

This snippet caps **4 in-flight HTTP requests** in the application, independent of the server's HTTP/2 SETTINGS.

```java
import java.io.IOException;
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.List;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.CompletionException;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.Semaphore;

public final class BoundedRequestsDemo {
    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_2)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        List<String> paths = List.of(
            "/v1/products/41",
            "/v1/products/42",
            "/v1/products/43",
            "/v1/products/44",
            "/v1/products/45",
            "/v1/products/46"
        );

        Semaphore slots = new Semaphore(4);
        ExecutorService workers = Executors.newFixedThreadPool(6);

        try {
            List<CompletableFuture<String>> results =
                paths.stream().map(path -> CompletableFuture.supplyAsync(() -> {
                    boolean acquired = false;
                    try {
                        slots.acquire();
                        acquired = true;

                        HttpRequest request = HttpRequest.newBuilder()
                            .uri(URI.create(
                                "https://api.example.test" + path))
                            .timeout(Duration.ofSeconds(8))
                            .GET()
                            .build();

                        HttpResponse<String> res = client.send(
                            request,
                            HttpResponse.BodyHandlers.ofString());

                        return path + " -> " + res.statusCode()
                            + " via " + res.version();
                    } catch (InterruptedException ex) {
                        Thread.currentThread().interrupt();
                        throw new CompletionException(ex);
                    } catch (IOException ex) {
                        throw new CompletionException(ex);
                    } finally {
                        if (acquired) slots.release();
                    }
                }, workers)).toList();

            CompletableFuture.allOf(
                results.toArray(new CompletableFuture[0])
            ).join();

            results.forEach(f -> System.out.println(f.join()));
        } finally {
            workers.shutdown();
        }
    }
}
```

Key explanations:

- `Semaphore(4)` caps tasks past the **application** gate; it **does not replace** the server's `SETTINGS_MAX_CONCURRENT_STREAMS`.
- `workers` is a local thread pool; tasks awaiting the semaphore **have not called `client.send` yet**, so those requests have not hit the network.
- `HttpClient` may use one or more connections; it does not prove all 4 requests share one H2 connection.
- `BodyHandlers.ofString()` is for **small bodies** in demos; use streaming or file handlers for large responses.
- `CompletableFuture.allOf` only waits for completion; **the print order afterward is not wire completion order**.
- Production code needs thorough cancellation, overall deadlines, error collection, metrics, and bounded queues.

### 28.4. Can a Semaphore Be Replaced by HTTP/2 SETTINGS?

No. The two limits have different scopes:

- **Client Semaphore:** application policy, applicable across multiple origins, DBs, and services.
- **H2 SETTINGS:** one peer's limit on **a single HTTP/2 connection**, advertised by the endpoint.
- **Server capacity:** separate pool/worker/DB limits.
- **HTTP rate limiter:** quotas per identity/API key/tenant.

You may need **all four** for a resilient system.

## 29. Spring Boot Server: Streaming Bodies Still Require Backpressure

A Spring MVC controller can stream responses via appropriate APIs. Conceptual example using `StreamingResponseBody`:

```java
import java.nio.charset.StandardCharsets;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.servlet.mvc.method.annotation.StreamingResponseBody;

@RestController
class StreamingReportController {

    @GetMapping("/v1/reports/demo-stream")
    ResponseEntity<StreamingResponseBody> report() {
        StreamingResponseBody stream = output -> {
            byte[] part = "row,value\n".getBytes(StandardCharsets.UTF_8);

            for (int i = 0; i < 100; i++) {
                // Do not build the whole body before starting to send.
                output.write(part);
                // Production: apply cancellation, timeouts, auth, file/DB
                // streaming, and proper flush/backpressure policies.
            }
        };

        return ResponseEntity.ok()
            .contentType(MediaType.parseMediaType("text/csv"))
            .body(stream);
    }
}
```

**Things to understand:**

1. The controller handles **HTTP semantics**; the HTTP runtime/connector handles HTTP/1.1/2 framing and flow control.
2. `StreamingResponseBody` writes via an output stream, not guaranteeing end-to-end non-blocking behavior across all deployments.
3. Configure an **async executor**, servlet/container capacity, and timeouts properly; never assume unbounded thread pools.
4. If a reverse proxy serves HTTP/3 and forwards HTTP/2 or HTTP/1.1, backpressure must be propagated across hops by design.
5. To lab-test flow control properly, you need a real HTTP/2-capable endpoint/proxy and metrics; controller annotations **do not enable H2 or H3**.
6. Production must validate and authorize requests; this snippet focuses on streaming mechanics, not a complete report API.

## 30. curl: Checking Actual Version and Concurrency

### 30.1. Check Tool Capabilities

```bash
curl --version
```

Check Features for `HTTP2`/`HTTP3` (as needed). If the binary lacks HTTP/3/QUIC, a `--http3` error is a **tool error**, insufficient to prove the server lacks support.

### 30.2. Verify Protocol on the Client Hop

```bash
# Replace illustrative URL with a real HTTPS endpoint you are allowed to test.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Only when curl build supports HTTP3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

curl --silent --show-error --output /dev/null \
  --write-out 'status=%{http_code} version=%{http_version}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

`--http2` expresses intent to negotiate HTTP/2 on the matching hop; inspect **`%{http_version}` or verbose logs** for actual results. HTTP/3 curl also follows fallback policies per option/stack.

### 30.3. Sending Multiple URLs in Parallel

```bash
# Curl has --parallel in modern versions.
# Two URLs are illustrative; replace with real endpoints.
curl --parallel --parallel-max 2 --http2 \
  --output /dev/null 'https://api.example.test/v1/products/42' \
  --output /dev/null 'https://api.example.test/v1/products/43'
```

This command can perform concurrent transfers **if client/endpoint support it**, yet **does not prove both shared the same H2 connection** or reveal exact window/stream IDs. Check verbose/trace output and server HTTP/2 metrics to confirm.

### 30.4. curl Timing Milestones

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'version=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 'https://api.example.test/v1/reports/7'
```

DNS/connect/TLS/TTFB/total timestamps **are insufficient to blame a slow request on flow control**. You need metrics/logs for stream windows, active streams, pool queues, server processing, cache HIT/MISS, and transport loss.

### 30.5. Never Expose Tokens in Debugging

`curl --verbose`/traces can print Authorization, cookies, and query strings. Use dummy data for labs or redact secrets before sharing. Never turn on raw frame/header logging containing credentials in production without strict controls.

## 31. Browser DevTools: "Queued" and "Stalled" Do Not Pinpoint the Cause

The browser Network panel may show:

- **Protocol:** `h2`, `h3`, or `http/1.1`.
- **Queued/Stalled:** client scheduling, connection/stream slots, or other conditions.
- **Waiting (TTFB):** waiting for response headers/first byte, including network and backend.
- **Content download:** reading body, potentially lengthened by flow, congestion, or body size.
- **Transferred size:** may reflect cache/compression.
- **Initiator:** whether requests started concurrently or awaited sequentially in JS.
- **Cache/Service Worker:** whether the request hit the network.

Never infer **`Stalled = SETTINGS_MAX_CONCURRENT_STREAMS`** or **`long TTFB = MAX_DATA exhausted`**. These are only **diagnostic clues**.

### 31.1. Ask Whether the Request Has Sent HEADERS Yet

If the client queues due to stream slots:

- The request might **not yet have a stream ID**.
- The CDN/origin might **not have seen the request**.
- There is no HTTP `429`, `503`, or handler trace.
- Wait time sits in the **client-side queue**.

If the request already has a stream ID and HEADERS arrived, yet the response body pauses:

- Check DATA flow-control windows.
- Check TCP/QUIC loss/congestion.
- Check body consumer/backpressure.
- Check upstream response/body production.

These are two separate investigation paths.

## 32. Observability: Metrics Worth Having

| Layer | Useful Metric/Log | Clues to Look For |
| --- | --- | --- |
| HTTP client | Requests created/queued/sent, active streams | Waiting for slot or already sent? |
| H2 connection | Peer `SETTINGS_MAX_CONCURRENT_STREAMS`, active streams | Hit concurrency limit? |
| H2 flow | Stream/connection send window, `WINDOW_UPDATE` | Window at 0 for long? |
| H2 frames | DATA bytes, END_STREAM, RST_STREAM | Body complete or reset? |
| TCP | RTT, retransmissions, receive/congestion window | Transport loss/HOL or congestion? |
| H3/QUIC streams | `MAX_STREAMS` bidi/uni, active/started counts | Out of stream-opening credit? |
| H3/QUIC flow | `MAX_STREAM_DATA`, `MAX_DATA`, blocked notifications | Any credit left on stream/connection? |
| QUIC network | Packet loss, RTT, bytes-in-flight | Shared congestion? |
| QPACK | Blocked-stream count, insert/ack progress | HEADERS waiting for dynamic entry? |
| Client consumption | Bytes read, body close/cancel, buffer size | Is receiver actually consuming data? |
| CDN/gateway | Cache status, pool waits, upstream durations | Did it reach origin? |
| Origin | Handler queue time, processing duration, response bytes | Business slow or never received? |
| DB | Pool wait, lock wait, query duration | Backend bottleneck? |
| Error/retry | HTTP status vs stream/connection error, attempts | Retry amplification or duplicates? |

### 32.1. Example Trace Separating Intervals

```text
All timestamps illustrative:

Client:
  t=0 ms     Request B created
  t=100 ms   Request B assigned HTTP/2 stream 5
  t=105 ms   Request B HEADERS sent
  t=150 ms   Response B HEADERS :status=200
  t=180 ms   Response B first DATA
  t=930 ms   Response B END_STREAM

Server:
  t=108 ms   Request B received
  t=130 ms   Handler B started
  t=145 ms   Handler B produced 2 KB body
  t=150 ms   Response headers queued
  t=900 ms   Last body bytes sent

Flow/network:
  t=160 ms   Connection window near 0
  t=880 ms   Connection WINDOW_UPDATE arrived
```

This data **supports a connection-level flow-control stall hypothesis** from t=160 to 880 ms. Yet you must verify whether the window emptied because of slow client reading, proxy buffering, unsent WINDOW_UPDATE, or a runtime bug; never jump to conclusions from one log line.

### 32.2. Traces Must Also Show When No Request Hit the Server

```text
Client:
  request created t=0
  queued waiting for H2 stream slot until t=800
  HEADERS sent t=805

Origin:
  request received t=808
  handler done t=830
```

Here the origin is fast; most wait occurred **before the request was sent**. Enlarging the DB pool is not the direct fix. Inspect client queues, h2 peer concurrency settings, and long-lived streams occupying slots.

## 33. A Step-by-Step Diagnostic Playbook

1. **Confirm symptom:** is the request queued before sending, stalled mid-body, or timing out upstream?
2. **Verify actual protocol:** what do browser/client ↔ CDN use (h1/h2/h3)? Upstream may differ.
3. **Identify connection/stream:** does the request have a stream ID yet, on which connection?
4. **Count concurrency:** did active streams and peer SETTINGS/QUIC stream credits hit limits?
5. **Check credits:** is there remaining per-stream and connection flow-control window/offset quota?
6. **Check direction:** uploading a request or downloading a response?
7. **Inspect body reader:** is the application reading/closing/canceling bodies properly?
8. **Check transport:** TCP retransmissions/HOL, QUIC loss, RTT, congestion window.
9. **Check QPACK/HPACK:** are HTTP/3 HEADERS blocked on dynamic references? Are there HTTP/2 header parser errors?
10. **Check client/gateway pools:** is the request waiting on connections/threads/workers?
11. **Check CDN/cache:** HIT/MISS/revalidation; did the origin even receive the request?
12. **Check content negotiation:** did response body size change due to `Accept`/`Vary`?
13. **Check HTTP status vs errors:** was a real `:status` received or only a stream/connection reset?
14. **Check transaction state:** did POST/PATCH already commit before retrying?
15. **Verify policies:** deadlines, rate limits, backpressure, max body size, and memory.
16. **Re-measure after changes:** p50/p95/p99, throughput, error rate, and buffer footprint.

### 33.1. Symptom Classification Table

| Symptom | Initial Hypothesis | Do Not Immediately "Fix" By |
| --- | --- | --- |
| New GET gets no stream ID for 700 ms | Client queue/stream limit | Increasing flow window |
| H2 stream open, DATA stops when conn window=0 | Connection flow-control stall | Raising concurrent stream count |
| One H2 stream window=0, other streams keep flowing | Per-stream flow control | Replacing entire network protocol |
| Many H2 streams stall alongside packet loss | TCP transport HOL/congestion | Blindly raising `WINDOW_UPDATE` |
| H3 request cannot open because stream credit empty | `MAX_STREAMS`/pool | Raising `MAX_DATA` |
| H3 HEADERS arrived yet waits on QPACK insert | Compression dependency | Raising `MAX_STREAMS` |
| H3 stream bytes wait on `MAX_STREAM_DATA` | Per-stream transport flow control | Raising QPACK table size |
| H3 streams have credits yet network slow/lossy | Congestion/path | Opening unlimited streams |
| Server fast, gateway waits on DB/upstream pool | Resource queue | Simply switching h2 to h3 |
| HTTP `429` | Application quota | Increasing stream window |
| HTTP `504` | Gateway upstream timeout | Concluding QUIC always causes it |
| Client gets `200` then truncated body | Stream/transport failure | Treating request as complete from status alone |

## 34. Tuning Safely Based on the True Bottleneck

### 34.1. When Short on HTTP/2 Concurrent Stream Slots

- Check for streams active too long due to unconsumed downloads/SSE/response bodies.
- Check `SETTINGS_MAX_CONCURRENT_STREAMS` **actually advertised by the peer**.
- Bound application concurrency and request queueing to prevent overload.
- If appropriate, tune server/gateway limits and measure memory/CPU/latency afterward.
- Consider sensible connection pooling strategies if client/server support them; never open unbounded connections.
- Separate long-lived workloads from short-lived APIs when backed by capacity data.

### 34.2. When Short on HTTP/2 DATA Flow Credit

- Inspect both **stream window** and **connection window**.
- Verify the receiver actually consumes the body.
- Check whether `WINDOW_UPDATE` reaches the sender and is applied properly.
- Consider tuning/auto-tuning window sizes based on BDP and memory budget.
- Avoid application producers buffering entire bodies in RAM.
- Never disable flow control or emit DATA past limits.

### 34.3. When Short on QUIC Stream Credits

- Check bidi/uni limits and initiated stream counts.
- Verify the peer sends `MAX_STREAMS` updates when appropriate.
- Ensure uni control/QPACK streams have capacity.
- Inspect client library queues/pools and cancellation.
- Never raise `MAX_DATA` just because stream opening is blocked.

### 34.4. When QUIC DATA Flow Is Blocked

- Inspect `MAX_STREAM_DATA` and `MAX_DATA` separately.
- Check receiver consumption and stream offsets.
- Watch `DATA_BLOCKED`/`STREAM_DATA_BLOCKED` signals if available.
- Measure congestion/packet loss to distinguish flow from network.
- Tune transport parameters to match application buffer budgets.
- Do not double-count retransmitted offsets as new upload bytes against quota.

### 34.5. When Backend Queues Are the Bottleneck

- Measure server worker/DB pool wait times.
- Optimize queries, indices, N+1 calls, and lock contention.
- Add caching/pagination matching semantics.
- Cap concurrency at the source; bound queues.
- Use admission control/circuit breakers appropriately; prevent retry storms.
- Never raise stream/flow limits before verifying the backend can handle extra load.

## 35. Common Misconceptions

- **"Multiplexing means unlimited streams."** False. Protocol and implementation limits apply.
- **"Flow control and max concurrent streams are the same setting."** False. One counts bytes; the other counts streams.
- **"A 64 KiB stream window means files cannot exceed 64 KiB."** False. `WINDOW_UPDATE` lets transmission continue.
- **"`SETTINGS_INITIAL_WINDOW_SIZE` increases the connection window."** Not automatically. Stream and connection windows are adjusted separately.
- **"`WINDOW_UPDATE` is used to open a new stream."** False. It grants DATA byte credit.
- **"`SETTINGS_MAX_CONCURRENT_STREAMS` is requests/second."** False. It is a stream concurrency budget.
- **"`SETTINGS_MAX_FRAME_SIZE` is a response body size limit."** False. It caps single-frame payload.
- **"HTTP/2 flow control applies to HEADERS and DATA equally."** False. HTTP/2 flow-controls DATA frame payloads only.
- **"HTTP/2 DATA padding does not consume window."** False. DATA payload includes padding accounting.
- **"HTTP/2 flow control replaces TCP congestion control."** False. Both coexist.
- **"TCP packet loss proves `WINDOW_UPDATE` is broken."** Insufficient evidence.
- **"Half-closed stream means it cannot be awaiting a response."** False. The other direction may still be open.
- **"Reading the status code releases the stream."** False. Bodies must be consumed/closed/canceled properly.
- **"Each HTTP/2 request has its own TCP socket."** False. Multiple streams share a connection.
- **"HTTP/3 uses HTTP/2's `WINDOW_UPDATE`."** False. QUIC uses `MAX_DATA`/`MAX_STREAM_DATA`.
- **"QUIC flow control counts only HTTP/3 DATA bodies."** False. It counts QUIC STREAM data bytes, including HEADERS/control/QPACK streams.
- **"QUIC MAX_STREAMS is an immutable active stream count."** False. It grants cumulative stream-initiation quota that can grow.
- **"Stream ID 0 in HTTP/3 is reserved for connection control like HTTP/2."** False. QUIC client bidi stream 0 is a valid request stream.
- **"Closing an old QUIC stream automatically increments MAX_STREAMS immediately."** False. The peer must advertise a new limit.
- **"A QUIC connection with enough MAX_DATA needs no MAX_STREAM_DATA."** False. Both limits apply together.
- **"QPACK blocked HEADERS means connection window is empty."** Not necessarily. Waiting for dynamic entries is a different cause.
- **"HTTP/3 skips congestion control because it runs on UDP."** False. QUIC enforces congestion control.
- **"A huge window always lowers p99."** False. It can increase memory/queueing and contention.
- **"Browser showing Stalled proves the server ran out of stream slots."** Insufficient evidence; many queue types exist.
- **"Browser h3 means the origin also uses h3."** False. Proxies can convert h3→h2→h1.
- **"HTTP `429` is a flow-control frame."** False. It is an HTTP quota-policy status.
- **"HTTP `504` proves `WINDOW_UPDATE` was lost."** No. Many upstream timeout causes exist.
- **"`RST_STREAM` automatically generates HTTP 500."** False. Stream resets may lack any HTTP response.
- **"`:status=200` means the entire body arrived."** False. Stream completion is needed.
- **"`gzip` and HPACK/QPACK both compress bodies."** False. Representation vs header compression.
- **"`Cache-Control` automatically expands flow windows."** False. Caching cuts workload on HITs rather than altering protocol windows.
- **"Retrying POST after timeout is safe because HTTP/2/3 are reliable."** False. It may have committed.
- **"Simply raising concurrency fixes a slow backend."** False. It can worsen queueing.
- **"Using Java `sendAsync` proves all requests used one HTTP/2 connection."** False. Actual connection/protocol must be verified.

## 36. Self-Check Exercises

**Scenario A.** An h2 server advertises `SETTINGS_MAX_CONCURRENT_STREAMS=2`, and the client has two open streams. The connection-level window still has 1 MiB. The client wants to send a third GET. Which limit is hit?

**Scenario B.** H2 has 2 open streams, `MAX_CONCURRENT_STREAMS=100`. Stream 1's window has 20 KB left, connection window = 0. Can stream 1 send more DATA?

**Scenario C.** H2 stream 3 window = 0, connection window has 40 KB left. Is `WINDOW_UPDATE stream 0 +60 KB` enough to let stream 3 send DATA?

**Scenario D.** An H2 server sends `WINDOW_UPDATE` on stream 3. Does it grant another concurrency slot, connection credit, or stream-3 DATA credit?

**Scenario E.** An H2 server raises `SETTINGS_INITIAL_WINDOW_SIZE`. Does the connection window automatically increase by the same bytes?

**Scenario F.** A 1 MB HTTP/2 response spans multiple DATA frames with a 65,535-byte initial stream window. Is sending a body larger than 65,535 bytes forbidden?

**Scenario G.** An HTTP/2 DATA frame includes padding. Does flow control count only application JSON bytes or the entire DATA payload?

**Scenario H.** A client received `:status=200` and has not yet read a large download body. Has the stream necessarily been released?

**Scenario I.** An HTTP/2 client opens a GET and sets `END_STREAM` immediately on the request HEADERS. The server is still sending the response. Is the stream completely closed?

**Scenario J.** HTTP/2 experiences surging TCP retransmissions and streams slow down. Can we conclude the slowdown is due to `MAX_CONCURRENT_STREAMS`?

**Scenario K.** A QUIC client exhausted `MAX_STREAMS bidi=2` by opening streams 0 and 4, even though stream 0 is now closed. Can it automatically open stream 8 without a new `MAX_STREAMS`?

**Scenario L.** QUIC `MAX_DATA` has plenty left, yet stream 4 hits `MAX_STREAM_DATA`. Can more STREAM bytes be sent on stream 4 immediately?

**Scenario M.** Each stream has plenty of QUIC `MAX_STREAM_DATA` left, yet connection `MAX_DATA` is empty. Can those streams transmit new data past the connection limit?

**Scenario N.** Are HTTP/3 control and QPACK streams bidi request streams or unidirectional streams? Do they consume QUIC stream credits?

**Scenario O.** HTTP/3 HEADERS is QPACK-decoder-blocked waiting for an insert. Will raising `MAX_STREAMS` fix it automatically?

**Scenario P.** HTTP/3 QUIC packet loss shrinks the congestion window. Is this receiver flow control or transport congestion control?

**Scenario Q.** In h2, a receiver sends `WINDOW_UPDATE` very early without reading/consuming the body. What could happen to buffering/memory?

**Scenario R.** A gateway has h3 frontend, yet h2 upstream hits `MAX_CONCURRENT_STREAMS`. Can the browser stall even though frontend QUIC still has stream credits?

**Scenario S.** A CDN returns a cache HIT for `GET /v1/products/42`. Must it consume an upstream stream slot to the origin for that request?

**Scenario T.** An origin returns `304 Not Modified`. Does the body contain JSON? How does this mechanism help data transfer?

**Scenario U.** A client follows `308` to a new URL. Does it create another HTTP request that may need a stream slot?

**Scenario V.** Two GETs hit the same URL with `Accept-Language` `vi` and `en`. Does flow control automatically select representations, or are HTTP negotiation/`Vary` needed?

**Scenario W.** A gateway returns `429 Too Many Requests`. Can we conclude that is a QUIC `MAX_STREAMS` limit?

**Scenario X.** A client receives `:status=200` and then QUIC stream resets before FIN with an incomplete body. Can the response be treated as complete?

**Scenario Y.** How can Java `BodyHandlers.ofInputStream` avoid loading a huge download into RAM? Does every `read(8192)` definitely produce exactly one `WINDOW_UPDATE`?

**Scenario Z.** A client POSTs an order, the origin commits, and the response is lost due to timeout/network error. May POST be retried merely because flow control was enabled?

**Scenario AA.** A server has plenty of HTTP/2 stream slots, yet the DB pool has only one connection and handlers queue up. Does raising stream slots fix the root cause?

**Scenario AB.** A QUIC connection needs HTTP/3 control/QPACK uni streams, yet `MAX_STREAMS uni` is too low. What can happen?

**Scenario AC.** A server shows fewer active H2 streams than the limit, yet response DATA stalls. List at least four causes besides concurrency slots.

**Scenario AD.** In an environment with 100 Mbit/s bandwidth and 50 ms RTT, BDP is around 625 KB. Should one always set flow-control windows to 625 KB without checking memory?

### Suggested Answers

1. **A:** Shortage of **HTTP/2 concurrent stream slots**, not connection DATA window.
2. **B:** No. Connection window = 0 blocks DATA even when the stream has credit.
3. **C:** Not yet. Stream 3's window is still 0; `WINDOW_UPDATE stream 3` is needed.
4. **D:** Increases **stream-3 flow-control window**, not granting slots or connection credit.
5. **E:** No. Initial stream window settings differ from connection `WINDOW_UPDATE`.
6. **F:** No. Sending continues as the receiver grants more `WINDOW_UPDATE` credits within frame/window limits.
7. **G:** Entire DATA frame payload, including padding per rules, not just JSON bytes.
8. **H:** No. The body has not been consumed/closed; the stream may remain active and flow-blocked.
9. **I:** Not yet. The client half-closed the request direction, while the response direction remains open.
10. **J:** No. TCP loss/HOL, congestion, flow control, or backend can also cause slowness.
11. **K:** No. `MAX_STREAMS` limits initiated stream count; the peer must raise the quota accordingly.
12. **L:** No. The stream-level limit must be raised.
13. **M:** No. The connection-level limit is also mandatory.
14. **N:** Unidirectional streams; they consume QUIC uni stream credits and stream-data flow control.
15. **O:** No. A missing QPACK dynamic insert is a separate cause, not stream-opening credits.
16. **P:** Transport congestion control, not receiver-advertised flow-control limits.
17. **Q:** The receiver can suffer buffer/memory exhaustion because credit was granted before real capacity existed.
18. **R:** Yes. Each hop enforces its own connection/stream limits.
19. **S:** No. A CDN HIT can respond without calling the origin, needing no upstream stream.
20. **T:** `304` has no body; caches reuse stored representations, cutting retransmitted body bytes.
21. **U:** Yes. Redirect creates a new request, potentially needing a new stream/connection per origin/policy.
22. **V:** HTTP semantics of `Accept-Language`/`Vary` select representations/cache variants; flow control does not pick media or languages.
23. **W:** No. `429` is an HTTP quota/rate-limit response, not a QUIC `MAX_STREAMS` frame.
24. **X:** No. Status 200 does not prove a complete body; check FIN/length/integrity.
25. **Y:** Batch reading, bounded memory, and closing the stream when done; the HTTP stack buffers, so there is no 1:1 `read` ↔ `WINDOW_UPDATE` mapping.
26. **Z:** No. POST is not idempotent by default; a server-supported key or transaction reconciliation is needed.
27. **AA:** Not directly. The bottleneck is the DB pool/queue; raising concurrency can worsen queueing.
28. **AB:** Fails to open enough control/QPACK streams, potentially causing an HTTP/3 protocol/connection error.
29. **AC:** Exhausted stream/connection flow windows, TCP loss/HOL, congestion, slow client body reads, gateway queues, or backend still generating body.
30. **AD:** No. BDP is a quantitative hint; measure RTT/loss, actual throughput, memory, stream/connection counts, and auto-tuning.

---

**Remember:** **Concurrent stream limits** answer *"how many streams may be opened/kept active?"*, whereas **flow control** answers *"how many more bytes may an open stream send?"*. In **HTTP/2**, `SETTINGS_MAX_CONCURRENT_STREAMS` caps active streams while **per-stream/connection DATA windows** are adjusted via `SETTINGS_INITIAL_WINDOW_SIZE` and `WINDOW_UPDATE`; flow control **applies only to DATA frames**. In **HTTP/3**, QUIC uses **`MAX_STREAMS` to grant stream-initiation credits** and **`MAX_STREAM_DATA`/`MAX_DATA` for QUIC STREAM bytes**, covering HTTP/3 headers/body/control/QPACK streams; HTTP/2 `WINDOW_UPDATE` is not used. Both remain bound by **congestion control, queueing, backend capacity, and HTTP semantics**. When requests stall, verify **whether a stream opened, whether HEADERS were sent, which credit ran out, which direction stalled, which protocol ran on each hop, whether the body was consumed/completed, and whether business state may have committed** before raising limits or retrying.
