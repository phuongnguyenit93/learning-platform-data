# Head-of-Line Blocking at the HTTP Layer and Transport Layer

An e-commerce page needs to load a product list, thumbnail images, and notifications simultaneously. The endpoint `GET /v1/recommendations` takes around 800 ms to query data; `GET /v1/notifications/count` needs only around 20 ms. If the fast request **is ready yet still forced to wait for the slow request ahead of it**, people commonly refer to **head-of-line blocking (HOL)**.

However, that phrase is only accurate and useful when specifying **which queue exists, which ordering must be preserved, and which resource is shared**. HTTP/1.1 pipelining suffers HOL due to **final response ordering at the HTTP layer**. HTTP/2 allows multiplexing and removes that inter-stream constraint, yet all HTTP/2 streams travel over **one ordered TCP byte stream**; losing TCP data can delay multiple streams. HTTP/3 uses QUIC with **independent per-stream data reassembly**, reducing cross-stream HOL caused by TCP byte ordering, yet **does not eliminate** waiting due to congestion, flow control, QPACK, connection pools, or backends.

This lesson belongs to the **Connections and Versions** chapter of the **HTTP request–response fundamentals** module. We will trace the client → proxy → origin journey, connecting URLs, methods, status codes, headers, bodies, caching, redirects, content negotiation, and transport errors to distinguish **protocol errors**, **slow responses**, **packet loss**, **timeouts**, and **business side effects**.

> **Guiding Question:** "Is response B slow because it **is not allowed to overtake A**, because **its bytes have not yet been delivered up by transport**, or because **the backend has not finished processing B**?" Three answers lead to three very different fixes.

## 1. Learning Objectives

After completing this lesson, you can:

1. Define HOL with the elements **queue**, **head element**, **ordering/dependency**, and **impact on trailing elements**.
2. Distinguish **HTTP/1.1 sequential reuse**, **HTTP/1.1 pipelining**, and **multiple parallel HTTP/1.1 connections**.
3. Explain why HTTP/1.1 pipelining requires **final responses in request order** on the same connection.
4. Distinguish HTTP/2 **stream multiplexing** from **TCP in-order byte delivery**; describe how packet loss stalls multiple streams.
5. Explain how QUIC/HTTP/3 **avoids inter-stream blocking due to TCP byte order**, while remaining subject to shared limits.
6. Recognize **QPACK blocked-stream dependencies**, **HTTP/2/QUIC flow control**, congestion, and application queueing.
7. Analyze timeouts, resets, retries, and idempotency across **stream, connection, and transaction scopes**.
8. Evaluate the effects of **CDN, proxy, gateway, origin, cache HIT/MISS, redirects, and content negotiation**.
9. Build slow/fast endpoints in Java 17 to compare sequential vs concurrent calls without mistaking `sendAsync` for pipelining.
10. Read DevTools, `curl`, and logs/traces to diagnose using **timing/ordering evidence**, rather than blaming every slowdown on HOL.

## 2. What Is HOL? You Must Pinpoint the Layer

Picture a line of people waiting to pass through a narrow gate. The first person undergoes a long check; the people behind are completely ready yet **cannot pass**, even though their check would be quick. That is the intuitive illustration of HOL.

In computer networking, the "line" can be:

- **HTTP responses** on the same HTTP/1.1 pipelined connection: final responses must match request order.
- **Bytes** in a TCP receive stream: bytes behind an ordering gap typically cannot be delivered up to the application on a normal TCP byte stream.
- **HTTP/2 streams** sharing one TCP connection: HTTP frame data of stream B may sit behind missing TCP bytes belonging to stream A.
- **HTTP/3 field sections** depending on a **QPACK dynamic entry** not yet received by the decoder.
- **Application tasks** queued in a thread pool, database connection pool, API gateway queue, or rate limiter.
- **Requests** waiting on an earlier business transaction to obtain valid input data.

### 2.1. Operational Definition

A phenomenon can be called HOL when:

1. There exist **tasks/messages/data chunks sharing a queue or ordering rule**.
2. An element **ahead** is slow, lost data, unprocessed, or undecoded.
3. Trailing elements **could otherwise progress** without that ordering/resource constraint.
4. The system forces trailing elements **to wait for the head event**.

**Not every slow request is HOL.** If `GET /slow` runs an 800 ms SQL query while `GET /fast` finishes in 20 ms on another stream, the slow request is simply slow **on its own**; there is no evidence the fast request was blocked.

### 2.2. Distinguishing Three Observations

| Observation | Enough to Call It HOL? | What Evidence Is Needed? |
| --- | --- | --- |
| "Request A took 800 ms." | **Not yet** | Was any request forced to wait on A? |
| "Request B only processed 20 ms, yet the client waited for A to finish before seeing B." | **Possibly** | Did B wait due to HTTP FIFO, TCP bytes, pools, or app logic? |
| "A TCP segment was lost; multiple HTTP/2 streams slowed together." | **Likely at transport**, not conclusive alone | Retransmissions, missing offsets, timings, and stalls |
| "Browser loaded many URLs, one file was huge." | **Not yet** | Waterfall, version, connection/stream IDs, and scheduling |
| "HTTP/3 also had a 504." | **No** | `504` comes from gateway; find which hop timed out |

### 2.3. Same "Waiting", Different Fixes

```mermaid
flowchart TD
    A["Fast response appears slow"] --> B{"What is waiting?"}
    B -->|"HTTP/1.1 final response order"| C["FIFO in HTTP/1.1 pipeline"]
    B -->|"TCP missing ordered bytes"| D["Transport HOL in HTTP/2/TCP"]
    B -->|"QPACK dynamic entry missing"| E["Header-decompression blocking in HTTP/3"]
    B -->|"Connection/thread/DB pool"| F["Application / resource queueing"]
    B -->|"Waiting on business dependency"| G["Business dependency"]
    C --> H["Consider h2/h3, extra h1 connections, avoid pipelining"]
    D --> I["Assess loss, RTT, h3/QUIC, network"]
    E --> J["Inspect QPACK settings, encoder-stream progress"]
    F --> K["Measure queue/pool, fix capacity and workload"]
    G --> L["Design business flow and proper timeout/retry"]
```

This diagram is a **hypothesis map**, not an automatic diagnosis from a single symptom.

## 3. A Fixed Example to Compare Versions

We use two **independent** requests, assuming the server has enough workers to process concurrently:

```http
GET /slow HTTP/1.1
Host: api.example.test

```

```http
GET /fast HTTP/1.1
Host: api.example.test

```

Suppose in a lab:

- `/slow` takes **800 ms** to compute its response.
- `/fast` takes **20 ms**.
- Both response bodies are small enough that body transmission time in the example is negligible.
- Both requests can run independently, with no auth or transaction dependencies.
- All timings in this lesson are **illustrative numbers**, not published benchmarks.

If both start processing on the server nearly simultaneously, `/fast` becomes ready earlier than `/slow`. **Yet does the client see `/fast` early?** The answer depends on connection layout, HTTP version, framing, transport, and intermediaries.

### 3.1. Two Important Timing Concepts

- **Server processing completion:** when the handler/upstream can produce the final response.
- **Client response completion:** when the client has received complete response headers/body per framing and considers the request finished.

These two milestones are not always close together: a response can be **buffered at a proxy**, **stuck behind a prior message**, **stalled by TCP retransmission**, **stalled by flow control**, or **streaming slowly**.

To locate HOL, **measure both** instead of measuring only client-side duration.

## 4. HTTP/1.1 Sequential Reuse: Waiting Exists, Yet Not Pipelining

In HTTP/1.1, one TCP connection can be **reused** across multiple request–responses after the previous message finishes (persistent connection).

```mermaid
sequenceDiagram
    autonumber
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server

    Note over C,S: One TCP connection A
    C->>S: GET /slow
    Note over S: Process /slow for 800 ms
    S-->>C: 200 + complete /slow body
    Note over C: Only now sends next request
    C->>S: GET /fast
    Note over S: Process /fast for 20 ms
    S-->>C: 200 + complete /fast body
```

This is **sequential reuse**: request B **has not been sent yet** while request A awaits its response. The client creates the serialization, perhaps because code invokes blocking `send()` in sequence or the HTTP client allows only one outstanding request per connection.

**Do not mislabel this as HTTP/1.1 pipelining.** Pipelining is when the client sends the second request **before receiving the first final response** on the same connection.

### 4.1. Keep-Alive Differs from Pipelining

```http
GET /slow HTTP/1.1
Host: api.example.test

```

By default HTTP/1.1 can keep a connection open after a properly framed response. Reusing a socket **does not prove pipelining**.

- **Persistent connection:** one connection serves multiple request–response exchanges.
- **Sequential reuse:** the next exchange waits for the previous one to complete.
- **Pipelining:** **multiple requests are outstanding** on a single HTTP/1.1 connection.
- **Multiplexing:** separate streams progress and interleave more independently at the HTTP/2/HTTP/3 layer.

### 4.2. Client Code Queuing Itself Also Causes Delays

Suppose:

```java
fetch("/slow");
fetch("/fast");
```

If `fetch` is a **synchronous function waiting for the full response**, the programmer explicitly pushed `/fast` behind `/slow`. Changing HTTP versions may help nothing if the application still insists on sequential calls.

Therefore, the first question when analyzing HOL is: **was request B actually sent early?**

## 5. HTTP/1.1 Pipelining: HOL at the HTTP Layer

**Pipelining** allows a client to send multiple HTTP/1.1 requests on the same persistent connection **without waiting for the previous request's final response**.

```text
One TCP connection from client to server:

GET /slow HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n
GET /fast HTTP/1.1\r\n
Host: api.example.test\r\n
\r\n

Client sends both requests before reading the first final response.
```

`\r\n` represents HTTP/1.1 CRLF. This is **one byte stream on one connection**, not two TCP connections.

### 5.1. Core Rule: Final Responses in Order

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as HTTP/1.1 Server
    participant A as Handler /slow
    participant B as Handler /fast

    C->>S: GET /slow (request 1)
    C->>S: GET /fast (request 2)
    S->>A: Process /slow
    S->>B: Process /fast
    B-->>S: /fast ready after 20 ms
    Note over S: Not allowed to send /fast final response before /slow
    A-->>S: /slow ready after 800 ms
    S-->>C: Final response /slow
    S-->>C: Final response /fast
```

The server **may** execute both handlers in parallel if implementation permits, yet **final responses on the same pipelined HTTP/1.1 connection must be sent in the corresponding request order**. The server cannot insert part of response B's body inside A's body and hope the client guesses.

This is **application-protocol-level HOL**: request B already has its result, yet **final response B is blocked by final response A at the head**.

### 5.2. Why Is FIFO Mandatory?

HTTP/1.1 lacks independent **stream IDs** attached to each final response. The client matches request ↔ response by **message ordering** on the connection.

```text
Request order:
  1. GET /slow
  2. GET /fast

Valid on connection:
  Response #1 for /slow
  Response #2 for /fast

Invalid:
  Response #2 for /fast
  Response #1 for /slow
```

If the server inverted order, the client would assign responses to the wrong requests. The limitation is not because `Content-Length` cannot be parsed, but because **there is no stream ID mechanism to pair out-of-order responses**.

### 5.3. An Illustrative Timeline

| Relative Milestone (Hypothetical) | `/slow` | `/fast` |
| --- | --- | --- |
| 0 ms | Request reached server | Request reached server |
| 20 ms | Still processing | Handler finished processing |
| 800 ms | Handler finished processing | Still waiting for permission to send final response |
| After 800 ms | Complete final response A sent | Response B can finally be sent next |

This ignores RTT, scheduling, and body transfer time. Actual wait can be much longer if response A also **streams large data**.

### 5.4. Large Responses Also Block Trailing Responses

Even when handler A is CPU-cheap, if it returns a huge file:

```text
/large: final response headers then 100 MB body
/small: 30-byte JSON response already ready

On one HTTP/1.1 pipelined connection:
  Must complete sending /large response per framing
  before starting /small final response.
```

Hence, **HOL does not happen only with slow handlers**; a long/streaming response or slow-reading client can also occupy the response path.

### 5.5. Informational Responses and No-Body Responses

A pipelining parser must understand:

- `100 Continue` and `103 Early Hints` are **informational responses**, not final responses.
- `HEAD` responses have no body, even if metadata includes `Content-Length`.
- `204 No Content` and `304 Not Modified` have no body.
- Bodies with `Content-Length` must read the exact **byte** count.
- HTTP/1.1 `Transfer-Encoding: chunked` must be parsed through the final chunk and trailers per rules.

Example:

```http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Length: 11

{"ok":true}
```

The ASCII body `{"ok":true}` is 11 bytes. Only after reading all 11 bytes can the parser treat subsequent bytes as the next response. **Proper framing identifies boundaries**, yet **does not remove the response-order requirement**.

### 5.6. Close-Delimited Bodies and Pipelining

An HTTP/1.x response whose body end is delimited **by closing the connection** leaves that connection **with no chance to carry subsequent final responses**. Unanswered pipelined requests can fall into an uncertain state.

This is one reason pipelining is hard to implement robustly across mixed servers/proxies and connection closures.

## 6. Multiple Parallel HTTP/1.1 Connections: Avoiding Local FIFO

HTTP/1.1 can open **multiple TCP connections** to the same endpoint to handle concurrent requests. Response ordering on one pipelined connection **creates no global ordering requirement across separate connections**.

```mermaid
sequenceDiagram
    participant C as HTTP/1.1 Client
    participant S as Server

    Note over C,S: TCP connection A
    C->>S: A: GET /slow
    Note over C,S: TCP connection B
    C->>S: B: GET /fast
    S-->>C: B: /fast 200 finishes first
    S-->>C: A: /slow 200 finishes later
```

This **is not pipelining**. Each connection has its own request–response sequence; response B can overtake A because B sits on **a different connection**.

### 6.1. Trade-offs of Multiple TCP Connections

- Increases socket/file descriptor, buffer, and TLS handshake costs when needed.
- Can increase overall congestion/connection overhead and server load.
- Load balancers may send each connection to a different backend.
- Browsers/HTTP clients enforce per-origin/endpoint connection limits.
- If the backend shares one queue, multiple connections **can still wait inside the application**.
- Excessive connections cause contention and drive up p95/p99 latency.

**Do not treat "more connections is always better" as an optimization rule.** Tuning requires measuring real workloads and resource limits.

### 6.2. Three Ways to Send Fast and Slow GETs

| Approach | Can Request B Be Sent Before A Finishes? | Can Final Response B Finish Before A? | Bottleneck |
| --- | --- | --- | --- |
| H1 sequential reuse, 1 connection | No | No in that sequential code | Client/app serialization |
| H1 pipelining, 1 connection | Yes | **No** per HTTP/1.1 FIFO | HTTP-level HOL |
| H1 with 2 connections | Yes | **Yes** | Cost of multiple TCP connections and backend |

This distinction is essential before discussing HTTP/2 and HTTP/3.

## 7. HTTP/2: Streams, Frames, and Multiplexing Remove HTTP-Layer FIFO

HTTP/2 carries requests/responses on **streams with distinct IDs**, using **binary HEADERS/DATA frames**. Frames from multiple streams can interleave per rules, so stream B's final response **does not have to wait** for stream A's final response.

### 7.1. One Connection, Multiple Streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 Client
    participant S as HTTP/2 Server

    Note over C,S: One TCP/TLS connection
    C->>S: Stream 1: HEADERS GET /slow
    C->>S: Stream 3: HEADERS GET /fast
    S-->>C: Stream 3: HEADERS :status=200
    S-->>C: Stream 3: DATA JSON + END_STREAM
    S-->>C: Stream 1: HEADERS :status=200
    S-->>C: Stream 1: DATA JSON + END_STREAM
```

On the same connection, `/fast` on stream 3 can **complete before** `/slow` on stream 1 without violating the protocol.

### 7.2. HTTP/2 Frame Header and Stream ID

HTTP/2 frames carry a **9-byte frame header** containing length, type, flags, and stream identifier. One HTTP message can span multiple frames:

```text
TCP connection A:
  HEADERS(stream 1, GET /slow)
  HEADERS(stream 3, GET /fast)
  HEADERS(stream 3, :status=200)
  DATA(stream 3, JSON, END_STREAM)
  HEADERS(stream 1, :status=200)
  DATA(stream 1, JSON, END_STREAM)
```

Stream IDs let the client match responses to the right requests **without relying on final-response order** like HTTP/1.1.

### 7.3. What Multiplexing Can and Cannot Do

Can do:

- Send multiple requests over **one HTTP/2 connection**.
- Interleave frames across streams per rules.
- Allow a short response to finish before a long response even if requested later.
- Use **HPACK** to shrink header field section overhead.

Cannot automatically do:

- Guarantee every request has a fast backend.
- Prevent TCP packet loss from affecting multiple streams.
- Create bandwidth beyond network limits.
- Bypass connection/stream flow control.
- Turn `POST` into safe/idempotent.
- Automatically tell an HTTP cache which user responses may be shared.

### 7.4. Do Not Confuse END_HEADERS with END_STREAM

- `END_HEADERS`: the HTTP/2 header block is complete.
- `END_STREAM`: the sending direction on the stream ended per framing.
- A response can carry `:status=200` in HEADERS while still **streaming its body**.
- A response body can still be reset/truncated before `END_STREAM`.

An HTTP/2 stream operating independently at the **HTTP layer** does not prove transport always delivers bytes promptly for that stream to advance.

## 8. TCP Head-of-Line Blocking: HTTP/2's Limitation

HTTP/2 normally runs over **one TCP byte stream** (usually through TLS for HTTPS). TCP delivers **one ordered byte sequence** to the application.

Suppose an HTTP/2 connection carries frames:

```text
Logical byte stream over TCP:
  [HEADERS stream 1]
  [DATA stream 1 part A]
  [DATA stream 3 part A]
  [DATA stream 1 part B]
  [DATA stream 3 part B]
```

If a TCP segment containing earlier bytes is lost, TCP can still receive and buffer segments with later bytes, yet **normally will not pass bytes behind that gap in order to TLS/HTTP/2**. Thus stream 3's DATA, even though already arrived at the network stack, **can be blocked** until the missing TCP data is retransmitted and recovered.

### 8.1. Illustrating Packet Loss Stalling Multiple Streams

```mermaid
sequenceDiagram
    participant C as HTTP/2 Sender
    participant N as Network / TCP
    participant R as HTTP/2 Receiver

    C->>N: TCP segment S1 carrying stream 1 bytes
    Note over N: S1 is lost
    C->>N: TCP segment S2 carrying stream 3 bytes
    N-->>R: S2 arrives at TCP receiver with an earlier gap
    Note over R: TCP withholds S2 bytes from HTTP/2 parser until contiguous
    C->>N: Retransmission of S1 data
    N-->>R: S1 recovered
    Note over R: TCP delivers contiguous ordered byte stream
    R-->>R: HTTP/2 processes stream 1 and stream 3 per received frames
```

This is a conceptual diagram omitting ACK/SACK, TLS records, and TCP stack nuances. Not every packet loss causes identical delay; it depends on loss detection, RTT, congestion, and buffer state.

### 8.2. Why Doesn't Stream ID Solve This?

HTTP/2 stream IDs live inside **HTTP/2 frames**, whereas the TCP receiver must provide a **contiguous byte stream** to the upper layer. Until the missing bytes are delivered, the HTTP/2 parser might **not even see** the frame headers/stream IDs of trailing data.

The root lies in **transport in-order delivery**, not HTTP/2 demanding response FIFO.

### 8.3. Distinguishing Transport HOL from Slow Backends

| Observation | Suggests Transport HOL | Suggests Slow Backend |
| --- | --- | --- |
| TCP retransmissions/loss spike alongside stalls | Yes | Insufficient |
| Multiple HTTP/2 streams stall nearly simultaneously | Possibly | Also possible from shared backend/pool |
| Server handler logs finished early yet client receives late | Possibly | Could also be proxy buffer/flow control |
| Server SQL query still running | Not evidence of transport HOL | Yes |
| Switching h2 to h3 on same workload cuts stalls under high loss | Supports hypothesis | Must control comparison variables |
| Cache HIT skips origin yet response is still slow | Check edge/client/network | Origin handler uninvolved this turn |

**Multiple streams slowing together is not enough to prove TCP HOL.** Combine timestamps, retransmission/RTT metrics, and per-hop traces.

### 8.4. TCP Delivers Reliable Data Yet Enforces Ordering

A wrong inference is "TCP retransmits so HTTP/2 will lose requests or corrupt JSON". TCP usually recovers data and delivers bytes **in order** while the connection survives. It is precisely **enforcing that order** that makes other streams wait.

If the connection actually resets or hits a deadline, the outcome differs: there may be **no complete HTTP final response**, requiring transport error handling and considering retry/idempotency.

## 9. How Does TCP HOL Differ from HTTP/1.1 Pipeline HOL?

| Criterion | HTTP/1.1 Pipelining HOL | HTTP/2 over TCP HOL |
| --- | --- | --- |
| Layer causing wait | **HTTP message ordering** | **TCP byte ordering** |
| Can client send multiple requests before response? | Yes (pipelining) | Yes (multiplexing) |
| Can responses finish out of request order on same connection? | **No** | **Yes**, once data reaches HTTP/2 stack |
| Is packet loss required to trigger HOL? | **No** | Typical case involves packet loss/missing bytes; other transport delays exist |
| Blocked by slow/large first response? | Yes, due to FIFO on wire | Not due to HTTP FIFO; possibly due to shared resources/transport |
| Primary mitigation | Avoid pipelining, use multiple connections or h2/h3 | Optimize network/RTT, consider h3/QUIC, limit shared stalls |
| Does the fault automatically generate an HTTP status? | No | No |
| Ordering based on | Request ordinal on connection | TCP sequence/byte position |

**Message:** HTTP/2 resolved **one kind of HOL**; saying "HTTP/2 has no HOL left" is inaccurate, and saying "HTTP/2 must still return responses FIFO" is also wrong.

## 10. HTTP/3 and QUIC: Removing Shared Byte-Order Constraints Across Streams

HTTP/3 uses **QUIC over UDP**, with **QUIC streams having independent offsets and reassembly**. An ordinary HTTP/3 request–response travels on a **client-initiated bidirectional QUIC stream**; the server returns the response in the reverse direction of the same stream.

### 10.1. QUIC Stream IDs Differ from HTTP/2

```text
HTTP/2 client-initiated streams on one TCP connection:
  1, 3, 5, 7, ...

QUIC client-initiated bidirectional streams on one connection:
  0, 4, 8, 12, ...

HTTP/3 request:
  request headers/body on client→server direction of one QUIC bidi stream
  response headers/body on server→client direction of same bidi stream
```

Never treat stream IDs as user IDs, trace IDs, or proof a request committed.

### 10.2. QUIC Retransmits Stream Data by Offset

Suppose:

- One QUIC packet carrying a slice of stream 0's STREAM data is lost.
- Another packet carrying enough STREAM data to complete stream 4 arrives safely.

The QUIC receiver can **deliver stream 4's complete bytes** to the HTTP/3 decoder, even while stream 0 is still missing data at another offset.

```mermaid
sequenceDiagram
    participant S as QUIC Sender
    participant N as Network
    participant R as QUIC Receiver

    S->>N: Packet P1: STREAM stream 0, initial offset
    N-->>R: P1 received
    S->>N: Packet P2: STREAM stream 0, next offset
    Note over N: P2 lost
    S->>N: Packet P3: STREAM stream 4, complete bytes for HEADERS/DATA
    N-->>R: P3 received
    Note over R: Stream 4 can progress independently of stream 0's gap
    R-->>R: Deliver stream 4 bytes to HTTP/3
    S->>N: New packet retransmitting missing stream 0 bytes
    N-->>R: Stream 0 completes later
```

This is a **major transport difference between HTTP/2/TCP and HTTP/3/QUIC**.

### 10.3. QUIC Does Not Mean "Packet Loss Cannot Affect Other Streams"

- One QUIC packet **can carry STREAM data from multiple streams**; losing that packet leaves **both streams missing their own data**.
- Streams share **connection-level congestion control**; loss can reduce total send rate.
- Streams can share the **connection flow-control limit**.
- The HTTP/3/QPACK layer can have header-decode dependencies.
- The server may have a shared queue, shared DB pool, or saturated CPU.

So state accurately: **QUIC avoids cross-stream HOL caused by forcing TCP's single shared byte stream reconstruction**, not "HTTP/3 streams never affect one another".

### 10.4. HTTP/3 Does Not Use HTTP/2's END_STREAM Bit

In HTTP/3, bodies travel in HTTP/3 `DATA` frames on a QUIC stream; when a sender finishes its stream direction, QUIC uses **FIN** per transport framing. Never analyze HTTP/3 by searching for HTTP/2's `END_STREAM` bit.

HTTP/3 uses **QPACK** for header field sections, not **HPACK**. These details matter when locating whether a slowdown is in **header decoding** or **transport reassembly**.

## 11. QPACK Introduces a New Wait at the Header Decoding Layer

In HTTP/3, **QPACK** compresses header fields via static/dynamic tables. Because data across QUIC streams can arrive out of order, a field section on a request stream can **reference a dynamic table entry not yet received by the decoder on the encoder stream**.

```mermaid
sequenceDiagram
    participant E as QPACK Encoder
    participant ES as Encoder Uni Stream
    participant RS as HTTP/3 Request Stream
    participant D as QPACK Decoder

    E->>ES: INSERT entry A
    E->>RS: HEADERS referencing A
    RS->>D: HEADERS arrives before INSERT A instruction
    Note over D: Cannot decode field section yet → blocked
    ES->>D: INSERT A arrives later
    Note over D: Has entry A → continues decoding HEADERS
```

Here **the delay stems from decoding dependency**, not TCP byte-order HOL (HTTP/3 uses no TCP) and not necessarily the database.

### 11.1. SETTINGS_QPACK_BLOCKED_STREAMS

QPACK defines `SETTINGS_QPACK_BLOCKED_STREAMS` to limit how many streams may block waiting on dynamic table references unknown to the decoder.

- Encoders can choose static references or literals to reduce blocking risk.
- Decoders may need to wait for valid encoder-stream instructions.
- Blocked-stream limits and dynamic-table capacity per SETTINGS must be respected.
- **A temporarily blocked field section is not automatically HTTP `504`.**

### 11.2. Static/Literal Encoding Is a Reasonable Trade-off

Using fewer unacknowledged dynamic references costs extra header bytes, yet trims tail latency from waiting for dynamic entries on certain network paths.

That is a classic **compression ratio ↔ forward progress** trade-off. Enabling HTTP/3 does not mean QPACK always maximizes compression.

### 11.3. Do Not Confuse QPACK with HTTP Cache

| QPACK Table | HTTP Cache |
| --- | --- |
| Stores field entries to **compress metadata** | Stores response representations |
| Lives in per-connection/direction compression context | Lives by cache policy, key, TTL/validators |
| Can make HEADERS wait for dynamic inserts | Cache HIT can **skip the origin request altogether** |
| Does not decide `304` | `ETag`/`If-None-Match` handles revalidation |
| Does not authenticate users | Private/public caching and auth need separate policies |

## 12. Flow Control and Congestion Control: Another Form of Sharing

Even though HTTP/2 has streams and HTTP/3 has QUIC streams, they **still share connection resources**.

### 12.1. HTTP/2 Stream and Connection Windows

HTTP/2 uses:

- **Stream-level flow control** for each stream's DATA.
- **Connection-level flow control** for the connection's total DATA.
- **`WINDOW_UPDATE`** to increase windows.
- **`SETTINGS_INITIAL_WINDOW_SIZE`** to configure initial stream windows per protocol.

If a client **fails to read the body** of stream A, stream A's window can exhaust; if the connection window is not replenished either, **stream B can be impacted**.

```mermaid
flowchart TD
    C["HTTP/2 connection window"] --> A["Stream 1 window\n/large-download"]
    C --> B["Stream 3 window\n/fast"]
    C --> D["Stream 5 window\n/notifications"]
    A --> X["Application reads body slowly"]
    X --> Y["If window does not advance,\nDATA may be blocked"]
```

**Never call every flow-control stall TCP HOL.** This is a receiver-enforced limit in HTTP/2, distinct from TCP in-order byte delivery during packet loss.

### 12.2. QUIC Stream and Connection Flow Control

QUIC uses signals such as:

- `MAX_STREAM_DATA`: per-stream data limit.
- `MAX_DATA`: connection-wide data limit.
- `MAX_STREAMS`: limit on openable streams.
- `DATA_BLOCKED`/`STREAM_DATA_BLOCKED`: indicators of being blocked by flow-control limits per rules.

Independence across streams in **reassembly** does not mean streams have unlimited connection quotas.

### 12.3. Congestion Control

Both HTTP/2/TCP and HTTP/3/QUIC require **congestion control**. When packet loss/RTT signals congestion, transport throttles or adapts the amount of data in flight across the network.

One QUIC connection carries many streams yet still shares a **single congestion budget** per implementation design. A small stream can be slowed by shared congestion, even without being blocked by a large stream's missing bytes.

### 12.4. When Is "One Connection Syndrome" Actually a Problem?

| Constraint | H2/TCP | H3/QUIC | Clue |
| --- | --- | --- | --- |
| Missing earlier bytes in shared ordered byte stream | Yes | Avoids this cross-stream HOL form | TCP retransmissions matching stalls |
| Stream flow control | Yes | Yes | Window exhausted, receiver not consuming |
| Connection flow control | Yes | Yes | Multiple streams simultaneously stop sending DATA |
| Connection congestion | TCP | QUIC | RTT/loss and bytes-in-flight limits |
| HTTP-layer response FIFO | No across h2 streams | No across h3 request streams | Should not happen from request order alone |
| Header compression dependency | HPACK ordered header context | Bounded QPACK blocked dynamic entries | HEADERS decoding waits |
| Shared backend queue | Possible | Possible | Handler hasn't started; DB/thread pool full |

**The same symptom can have causes at multiple layers**; layer-accurate metrics are needed.

## 13. Prioritization and Scheduling: Who Gets Sent First?

HTTP/2 and HTTP/3 have mechanisms to express priority/transmission scheduling; depending on version and implementation, applications can use **Priority** hints to signal urgency. Yet priority **is not a guarantee** that every frame of a higher-priority request always goes out first.

### 13.1. Priority Does Not Erase Underlying Ordering Constraints

- **HTTP/1.1 pipelining:** the server must not reorder final responses on the connection simply because B has higher priority than A.
- **HTTP/2:** can schedule frames across streams, yet TCP packet loss can still stall trailing bytes.
- **HTTP/3:** can prioritize streams, yet shared congestion/flow limits and QPACK dependencies still apply.
- **Gateway/application:** priority only helps if schedulers/rate limiters/pools actually honor it per policy.

### 13.2. Example Resource Grouping

A page may want:

- Critical HTML/CSS rendered first.
- Off-screen images loaded later.
- Video streaming not starving shared bandwidth.
- Interactive user APIs meeting tight deadlines.
- Telemetry sent at low priority.

Before tuning priorities, usually focus on avoiding **loading unnecessary payloads**, using caching, and bounding concurrency. A priority field will not fix N+1 SQL queries or slow dependencies.

### 13.3. Be Careful with "HTTP/2 Priority Trees"

HTTP/2 had an original priority model, yet the ecosystem moved toward **extensible priorities** in newer specifications. Never assert every modern browser/server uses the old priority tree or schedules identically.

When measuring, verify which priority signals **actual clients/gateways** emit and honor.

## 14. Application Queueing: HOL Even When HTTP/3 Is Healthy

An HTTP/3 connection can be completely healthy while all requests get forwarded to **a single backend worker or DB connection** busy running a long query.

```mermaid
sequenceDiagram
    participant C as HTTP/3 Client
    participant G as Gateway
    participant P as Backend worker pool (1 slot)
    participant D as Database

    C->>G: Stream 0 GET /slow
    C->>G: Stream 4 GET /fast
    G->>P: Dispatch /slow
    G->>P: Queue /fast
    P->>D: SQL query /slow
    Note over P: Only slot is busy
    D-->>P: /slow complete
    P-->>G: /slow response
    P->>D: Query /fast
    D-->>P: /fast complete
    P-->>G: /fast response
    G-->>C: Responses per application progress
```

Here `/fast`'s delay comes from the **worker pool**. Switching HTTP/2 to HTTP/3 **solves nothing** if the pool still has only one slot.

### 14.1. Queues That Should Be Measured Separately

1. **Client-side queue:** request waiting for a connection/stream slot in client pool.
2. **CDN/gateway queue:** waiting for upstream connection, route limit, rate limit, or circuit breaker.
3. **Server accept/worker queue:** waiting for thread/event loop/worker capacity.
4. **DB connection pool:** waiting for a database connection.
5. **DB lock/query queue:** waiting for a transaction lock or query execution.
6. **External API queue:** waiting on a rate-limited downstream service.
7. **Application dependency:** needing result A before knowing how to construct request B.

Lumping all of these into "network latency" points optimization in the wrong direction.

### 14.2. Amdahl and Shifting Bottlenecks

When transport or header compression overhead drops, the bottleneck can **shift to the backend**. For example, network speed improves while the DB connection pool still has 10 slots; raising client concurrency can enlarge queues and worsen p99.

Do not optimize HTTP version in isolation while ignoring end-to-end service capacity.

## 15. Proxies, CDNs, and Load Balancers: HOL Can Appear on Each Hop

In practice, clients rarely talk directly to origins. A system may look like:

```mermaid
flowchart LR
    B["Browser"] -->|"HTTP/3 over QUIC"| E["CDN Edge"]
    E -->|"HTTP/2 over TCP"| G["API Gateway"]
    G -->|"HTTP/1.1 pool"| O["Java Origin"]
    O --> DB["Database"]
```

A browser seeing `h3` **does not mean the origin uses h3**. In this example:

- **B → E:** no TCP HOL; may still see QUIC congestion/QPACK/application delays.
- **E → G:** HTTP/2 multiplexing can hit TCP HOL on packet loss on that hop.
- **G → O:** if the gateway uses HTTP/1.1 connections with request ordering or pool caps, serialization/queueing can happen.
- **O → DB:** lock/query/pool bottlenecks are completely independent of HTTP version.

### 15.1. Blocked on One Hop, Not Another

```mermaid
sequenceDiagram
    participant B as Browser (h3)
    participant E as CDN (h3 client)
    participant G as Gateway (h2 upstream)
    participant O as Origin

    B->>E: Stream 0: GET /slow
    B->>E: Stream 4: GET /fast
    E->>G: HTTP/2 stream 1: GET /slow
    E->>G: HTTP/2 stream 3: GET /fast
    Note over E,G: Upstream TCP loses data segment
    G-->>E: Data delayed by TCP retransmission
    Note over E: Browser uses no TCP yet still waits on CDN upstream
    E-->>B: Responses once upstream data is complete
```

This explains why **HTTP/3 at the browser does not guarantee zero TCP HOL end-to-end**: internal hops of CDNs/gateways may still run over TCP.

### 15.2. L4 and L7 Load Balancing

- **L4 load balancer:** routes by flow/socket/transport without necessarily inspecting URL, method, or HTTP stream IDs.
- **L7 proxy/gateway:** understands HTTP requests, can route individually by method/authority/path, serve cached responses, or limit per request.
- An upstream HTTP/1.1 connection can be reused across multiple users' requests; never bind one connection to one user session.
- If an L7 gateway sends many requests to the same overloaded backend, performance can still suffer backend HOL despite frontend multiplexing.

### 15.3. Translating HTTP Version at Proxies Must Preserve Semantics

When a proxy converts h3 ↔ h2 ↔ h1:

| Information | Must Preserve/Transform Properly |
| --- | --- |
| Method/URI/authority | `:method`, `:scheme`, `:authority`, `:path` ↔ request line/Host |
| Response status | `:status` ↔ HTTP/1.1 status line |
| Body | H3 DATA/QUIC stream ↔ H2 DATA/END_STREAM ↔ h1 Content-Length/chunked |
| Headers | QPACK/HPACK decode and encode per hop |
| Hop-by-hop fields | Do not copy `Connection`/`Transfer-Encoding: chunked` into h2/h3 |
| Caching/redirects | Follow HTTP semantics; unchanged by wire framing |
| Retries/errors | Never assume stream reset = HTTP 500; apply policy and idempotency |

**There is no shared end-to-end stream ID or compression table** across proxies. Use `traceparent`/request IDs when correlation is needed.

## 16. Caching: Cache HITs Can Eliminate Upstream Queues Completely

Connection HOL affects only **requests that actually traverse that connection/hop**. Caching can eliminate requests from reaching upstream altogether.

### 16.1. Browser, CDN, and Application Caches

| Cache | Where It Lives | HOL-Related Benefit |
| --- | --- | --- |
| Browser HTTP cache | Client | Fresh HIT can skip network requests |
| Service Worker Cache Storage | Client per app logic | Can return responses without waiting on network, though freshness must be managed |
| CDN/reverse proxy shared HTTP cache | Edge | HIT reduces requests to gateway/origin |
| Application/Redis data cache | Origin or backend | Cuts DB/processing time on hit |
| HPACK/QPACK table | Protocol encoder/decoder | **Does not cache responses**; compresses header fields only |

If `GET /fast` is a CDN HIT, it can finish early independently of an origin `/slow` query. Yet if the edge itself hits CPU/connection saturation or browser-hop congestion, **even a HIT can be slow**.

### 16.2. ETag/304 and Avoiding Body Retransmission

```http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
If-None-Match: "v7"

```

If the representation has not changed, the origin can return:

```http
HTTP/1.1 304 Not Modified
ETag: "v7"
Cache-Control: public, max-age=60

```

`304` **has no body**. The cache can serve its stored representation. This reduces body bytes transmitted and network contention, though **it does not turn HTTP/1.1 pipelining into multiplexing**.

### 16.3. Cache Keys and Content Negotiation

An API may return Vietnamese or English depending on `Accept-Language`:

```http
GET /v1/help HTTP/1.1
Host: api.example.test
Accept-Language: vi

```

If the response carries `Vary: Accept-Language`, caches must distinguish relevant variants. A wrong cache key can serve another language and get misdiagnosed as an "HTTP/3 bug".

**Never use `Cache-Control: public` on private responses just to reduce HOL.** Semantic correctness and data safety outweigh a few milliseconds.

## 17. Redirects: Creating New Requests and Potentially Switching Connections

A redirect is an **HTTP `3xx` response with `Location`**, not transport packet retransmission.

```http
HTTP/1.1 308 Permanent Redirect
Location: https://static.example.test/v2/product/42
Content-Length: 0

```

If the client follows the redirect:

1. Finish handling the current redirect response.
2. Create a **new HTTP request** to `Location`.
3. Evaluate method/body semantics of the redirect status.
4. Check origin/credential scope and pick an eligible connection/version.
5. May use a different connection because authority/endpoint changed.

### 17.1. Redirects Differ from HOL

If request B waits on redirect A because **B can only be created after learning A's Location**, that is an **application/protocol-flow dependency**, not necessarily TCP or HTTP pipeline HOL.

A waterfall showing sequential requests after `301`/`302` does not by itself prove HTTP/1.1 FIFO HOL.

### 17.2. Method Retention

- `307`/`308`: when auto-following, keep method and body.
- `303`: usually converts to GET except HEAD.
- `301`/`302`: historical compatibility behaviors with some POSTs.
- When moving to a different authority, avoid leaking inappropriate bearer tokens/cookies.

HTTP/2/3 stream multiplexing does not allow skipping these method/credential rules.

## 18. Content Negotiation: Multiple Representations, Different Body Sizes

Two requests to the same URL can choose different representations:

```text
Request A:
  GET /v1/reports/7
  Accept: application/pdf
  Accept-Language: vi

Request B:
  GET /v1/reports/7
  Accept: application/json
  Accept-Language: en
```

Response A might be a huge PDF, while response B is a tiny JSON payload. In HTTP/1.1 **pipelining on one connection**, if A goes first and the PDF body takes long to transmit, B's JSON response must wait. With separate HTTP/2/3 streams, **schedulers can interleave/prioritize** B's bytes, subject to transport and pool limits.

### 18.1. Content Coding Differs from HTTP Version

`Accept-Encoding: gzip, br`/`Content-Encoding: gzip` or `br` deals with **compressing representation bodies**. It shrinks transmitted bytes, indirectly shortening large responses and reducing contention.

- **HTTP/2 HPACK:** compresses header field sections.
- **HTTP/3 QPACK:** compresses header field sections.
- **gzip/br:** compresses bodies.
- **HTTP cache:** stores representations.
- **Flow control:** caps sent/received bytes.

They are not the same feature.

### 18.2. Selecting the Right Media Type

`Accept: application/pdf` does not make an endpoint HTTP/2 or HTTP/3. `Content-Type: application/pdf` describes the representation; `406 Not Acceptable` and `415 Unsupported Media Type` are HTTP semantic statuses.

If an API returns overly large/slow responses, pagination, field projection, streaming, caching, or proper compression often matter far more than changing transport.

## 19. Transport Timeouts and HTTP Statuses: Distinguish Before Diagnosing

Sometimes clients say "request timeout", yet **there may be no HTTP response at all**.

| Observed Signal | Necessarily an HTTP Response? | Meaning |
| --- | --- | --- |
| `200 OK`/`:status=200` and complete body | Yes | Response succeeded |
| `408 Request Timeout` | Yes, if server sent it | Server timeout per HTTP semantics |
| `425 Too Early` | Yes | Handling early data exposed to replay risk |
| `429 Too Many Requests` | Yes | Quota/rate limiting |
| `502 Bad Gateway` | Yes if gateway sent it | Gateway hit invalid upstream response |
| `503 Service Unavailable` | Yes if server/gateway sent it | Temporarily unavailable per policy |
| `504 Gateway Timeout` | Yes if gateway sent it | Gateway did not get upstream response in time |
| TCP retransmission | **No** | Transport recovering bytes |
| TCP RST/EOF before complete response | **Not necessarily** | Connection cut/terminated |
| HTTP/2 `RST_STREAM` | **Not necessarily** | Stream canceled/errored per protocol |
| HTTP/2 `GOAWAY` | **No** | Connection drain/lifecycle signal |
| HTTP/3 QUIC `RESET_STREAM` | **Not necessarily** | One QUIC stream reset |
| HTTP/3 `GOAWAY` | **No** | Graceful drain in HTTP/3 |
| QUIC `CONNECTION_CLOSE` | **Not necessarily** | Transport connection closed |
| QPACK blocked field section | **Indeterminate yet** | HEADERS waiting on dynamic insert |
| TLS handshake failure | **No** | Failed before HTTP response |

**A response with status `200` yet incomplete body** can still fail if the stream resets mid-way. HTTP success must be evaluated by **complete response** and application integrity requirements.

### 19.1. "HTTP Status 0" Is Not Standard

Some SDKs use `status=0` to represent a network failure. That is an internal convention; **HTTP defines no status code 0**. When analyzing HOL or timeouts, separate **no response** from an actual **`504`**.

### 19.2. A Transport Error Is Not Necessarily HOL

A TCP reset can terminate all HTTP/2 streams on a connection. That is a **connection failure**, not a head item making trailing items wait. Conversely, a lost TCP segment recovered successfully can cause **temporary transport HOL** without failing requests.

Separate two event types: **recoverable stalls** and **failures lacking complete responses**.

## 20. Retries, Idempotency, and Side Effects When Responses Are Lost

HOL can push requests past timeout deadlines. Yet retrying without knowing how far the server processed can cause serious business bugs.

### 20.1. A POST Commits, Then the Connection Fails

```mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway
    participant O as Order Service
    participant D as Database

    C->>G: POST /v1/orders
    G->>O: Forward POST
    O->>D: COMMIT order #123
    D-->>O: Committed
    Note over C,G: TCP/QUIC connection fails or deadline expires
    O-->>G: 201 Created + Location
    Note over C: Transaction outcome uncertain
```

The client **not receiving `201`** does not prove the order was **not** created. Whether the connection failed from HOL, packet loss, or proxy timeout, retry logic must stay sound.

### 20.2. Method Semantics

| Method | Core HTTP Property | Retry Considerations |
| --- | --- | --- |
| `GET`/`HEAD` | Safe, idempotent | Usually safe to retry in controlled way on transient errors if app obeys semantics |
| `PUT` | Idempotent in intended effect | Weigh preconditions, resource version, and side effects |
| `DELETE` | Idempotent in intended effect | Retries may yield different status, not necessarily wrong |
| `POST` | Not idempotent by default | Needs server-supported idempotency key or reconciliation |
| `PATCH` | Not idempotent by default | Depends on patch semantics and contract |

Do not think HTTP/2/3 makes `POST` safe just because streams have IDs or QUIC supports loss recovery.

### 20.3. Idempotency-Key

```http
POST /v1/orders HTTP/1.1
Host: api.example.test
Content-Type: application/json
Idempotency-Key: order-req-abc123

{"productId":42,"quantity":1}
```

HTTP/2/3 can carry this field in their header field sections too. However:

- `Idempotency-Key` works only when **the server actually implements** the contract.
- The server must bind the key to payload/operation, store the outcome, and handle concurrent duplicates.
- The client must still enforce timeouts, retry budgets, and backoff.
- A gateway-generated `504` can happen **after the origin committed**.

### 20.4. Retry Amplification

If the client retries 3 times, the gateway retries 3 times, and the backend adapter retries 3 times, one failure can multiply load rapidly, worsening queues and latency. Pick one retry layer, total deadline, jitter, and attempt caps.

**Reducing HOL does not replace transaction safety requirements.**

## 21. When Does HTTP/3 Improve on HTTP/2?

HTTP/3 is typically worth evaluating when:

- Clients issue many concurrent HTTP requests to the same origin.
- Networks suffer packet loss/jitter making **TCP transport HOL** significant.
- Infrastructure/CDNs support QUIC well with stable UDP paths.
- Connections are reused long enough for gains to outweigh setup cost.
- Servers/edges have sufficient capacity, not dominated by DB/worker queues.
- QPACK and flow-control settings are tuned cleanly without creating new stalls.

Conversely, HTTP/3 **is not automatically better** when:

- Network loss is low and HTTP/2/TCP is already healthy.
- Backend processing dominates latency.
- UDP 443 is blocked or middleboxes trigger fallback.
- Connections are short-lived, lacking handshake/resumption advantage.
- Workloads issue single small requests with little concurrency.
- Header fields trigger frequent QPACK blocked references.
- H3 implementation/config is untuned or lacks observability.
- Caching, routing, or auth dominates cost regardless of protocol.

### 21.1. Controlled Comparisons Must Hold Variables Constant

To conclude h3 outperforms h2 on HOL, comparisons must hold equal:

1. URL/method/request body and response sizes.
2. Cache state (HIT/MISS, warm/cold), content negotiation, and compression.
3. Network RTT/loss/bandwidth.
4. Backend workload, DB/query state, and worker pools.
5. Keep-alive/warm connections vs cold handshakes.
6. Number of concurrent requests and deadlines.
7. Percentiles (p50/p95/p99), not averages alone.
8. Actual protocol per hop; browser h3 does not prove upstream uses no TCP.
9. Retry/fallback attempts and incomplete requests.

Without controls, a faster `/fast` in testing could simply be a **cache HIT**, not QUIC.

## 22. Java 17 Practice: Building Slow/Fast Servers to Observe Queueing

This lab uses **JDK 17** and the `jdk.httpserver` module to run two local HTTP/1.1 endpoints. It helps distinguish **sequential client calls** from **concurrent calls across multiple connections**. It **is not itself an HTTP/2/HTTP/3 server** and **does not demonstrate pipelining**.

**No code needs to be executed while authoring this material.** Learners can run it locally in a Java 17 environment after reading and understanding its scope.

### 22.1. Local HTTP/1.1 Server with Two Handlers

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.Executors;

public final class LocalHolLabServer {
    static void handle(HttpExchange exchange, long millis) throws IOException {
        try {
            // Lab restricted to GET, no real auth/transactions.
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                exchange.sendResponseHeaders(405, -1);
                return;
            }

            try {
                Thread.sleep(millis);
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                exchange.sendResponseHeaders(503, -1);
                return;
            }

            String json = "{\"path\":\"" +
                exchange.getRequestURI().getPath() +
                "\",\"delayMs\":" + millis + "}";
            byte[] body = json.getBytes(StandardCharsets.UTF_8);

            exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
            exchange.getResponseHeaders().set(
                "Cache-Control", "no-store");
            exchange.sendResponseHeaders(200, body.length);

            try (OutputStream out = exchange.getResponseBody()) {
                out.write(body);
            }
        } finally {
            exchange.close();
        }
    }

    public static void main(String[] args) throws IOException {
        HttpServer server = HttpServer.create(
            new InetSocketAddress("127.0.0.1", 8080), 0);

        server.createContext("/slow",
            exchange -> handle(exchange, 800));
        server.createContext("/fast",
            exchange -> handle(exchange, 20));

        // Multiple workers so both handlers can execute concurrently.
        server.setExecutor(Executors.newFixedThreadPool(8));
        server.start();
        System.out.println("Lab: http://127.0.0.1:8080");
    }
}
```

Explanation:

- `/slow` and `/fast` **simulate** processing time via `Thread.sleep`.
- The server uses a thread pool so all handlers are not forced onto a single worker.
- `Cache-Control: no-store` prevents confusing browser/client HTTP cache HITs with server processing times.
- `Content-Length` is set by the server from `body.length`, **not `String.length()`**.
- Bind only `127.0.0.1`; never expose lab endpoints to public networks.
- JDK's `HttpServer` illustrates local HTTP/1.x; do not use it to measure HTTP/2/TCP HOL or QUIC.

### 22.2. Compiling and Running in a Lab Directory

```bash
# In a directory containing only the lab's LocalHolLabServer.java:
javac --add-modules jdk.httpserver LocalHolLabServer.java
java --add-modules jdk.httpserver LocalHolLabServer
```

If port 8080 is taken by another application, change the port consistently in server and client. This is an example **for learners' environments**, not commands to execute in the repository.

### 22.3. Sequential Calls with Java HttpClient

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;

public final class SequentialHolDemo {
    static final HttpClient CLIENT = HttpClient.newBuilder()
        .version(HttpClient.Version.HTTP_1_1)
        .connectTimeout(Duration.ofSeconds(3))
        .build();

    static void get(String path) throws Exception {
        long start = System.nanoTime();
        var request = HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();

        var response = CLIENT.send(
            request, HttpResponse.BodyHandlers.ofString());

        long ms = (System.nanoTime() - start) / 1_000_000;
        System.out.println(path + " status=" + response.statusCode()
            + " elapsedMs=" + ms
            + " version=" + response.version());
    }

    public static void main(String[] args) throws Exception {
        get("/slow");
        get("/fast");
    }
}
```

When run, the **combined** duration of both requests is around `800 + 20 ms` plus overhead. This demonstrates **client serialization**; it does not show server pipelining or transport HOL.

### 22.4. Concurrent Calls with sendAsync

```java
import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;

public final class ConcurrentHolDemo {
    static HttpRequest request(String path) {
        return HttpRequest.newBuilder()
            .uri(URI.create("http://127.0.0.1:8080" + path))
            .timeout(Duration.ofSeconds(5))
            .GET()
            .build();
    }

    public static void main(String[] args) {
        HttpClient client = HttpClient.newBuilder()
            .version(HttpClient.Version.HTTP_1_1)
            .connectTimeout(Duration.ofSeconds(3))
            .build();

        long start = System.nanoTime();
        CompletableFuture<HttpResponse<String>> slow =
            client.sendAsync(request("/slow"),
                HttpResponse.BodyHandlers.ofString());

        CompletableFuture<HttpResponse<String>> fast =
            client.sendAsync(request("/fast"),
                HttpResponse.BodyHandlers.ofString());

        slow.whenComplete((res, err) -> System.out.println(
            "slow completed after " +
            ((System.nanoTime() - start) / 1_000_000) + " ms"));
        fast.whenComplete((res, err) -> System.out.println(
            "fast completed after " +
            ((System.nanoTime() - start) / 1_000_000) + " ms"));

        CompletableFuture.allOf(slow, fast).join();
        System.out.println("slow status=" + slow.join().statusCode());
        System.out.println("fast status=" + fast.join().statusCode());
    }
}
```

Observations to make:

1. Both `sendAsync` calls launch before awaiting `allOf`.
2. `fast` **can finish before** `slow` when the server has enough workers.
3. With HTTP/1.1, the client **can open two TCP connections** for concurrent requests.
4. **`sendAsync` does not prove HTTP/1.1 pipelining** or HTTP/2 multiplexing.
5. Measured times include Java scheduling, connection setup, and local runtime overhead.
6. `allOf` awaits both; printing results after `allOf` in code order **is not wire order**.
7. `whenComplete` shows relative completion, though printing from different threads does not guarantee nanosecond-precise print ordering.

### 22.5. How Would You Actually Prove Real Pipelining?

You must prove on **one HTTP/1.1 TCP connection** that:

```text
t0: GET /slow sent
t1: GET /fast sent
t2: Final response /slow starts/completes
t3: Final response /fast starts/completes

Pipeline condition:
  t1 < time final response /slow is received.
```

A raw-socket client can write two GETs before reading responses, provided the server/proxy handles that case properly. Never use `sendAsync` output, "connection reused", or two `CompletableFuture`s as proof of pipelining.

**In production-like labs, measure against a real HTTP/2 or HTTP/3 server**, never trying to "trick" the JDK local `HttpServer` into h2/h3 by adding headers.

## 23. curl: Observing Version and Timing, Not Treating Flags as Outcomes

### 23.1. Check Tool Capabilities

```bash
curl --version
```

`curl` builds vary in HTTP2/HTTP3 support. If the binary lacks HTTP/3/QUIC, `--http3` or `--http3-only` errors cannot conclude the endpoint lacks support.

### 23.2. Measuring the HTTP/1.1 Lab Endpoint

```bash
# Local server from the lab:
curl --verbose --http1.1 \
  http://127.0.0.1:8080/slow

curl --verbose --http1.1 \
  http://127.0.0.1:8080/fast

# Two URLs in one curl session may execute sequentially
# and reuse the TCP connection; DOES NOT prove pipelining.
curl --verbose --http1.1 \
  http://127.0.0.1:8080/slow \
  http://127.0.0.1:8080/fast
```

To determine accurately whether request B was sent before or after receiving response A, examine **when request bytes were written on the same socket**. Verbose logs about reuse show **connection reuse**, insufficient to prove pipelining.

### 23.3. Observing HTTP/2/3 on Supporting Endpoints

```bash
# Example host: replace with a real HTTPS endpoint you are permitted to test.
curl --verbose --http1.1 \
  'https://api.example.test/v1/products/42'

curl --verbose --http2 \
  'https://api.example.test/v1/products/42'

# Only if curl build supports HTTP/3/QUIC:
curl --verbose --http3 \
  'https://api.example.test/v1/products/42'

# Require HTTP/3, no fallback per tool option:
curl --verbose --http3-only \
  'https://api.example.test/v1/products/42'
```

- `--http2` may negotiate h2 via ALPN over HTTPS yet does not guarantee the server selects h2.
- `--http3` can use curl's fallback mechanics; `--http3-only` is stricter.
- **Inspect the actual negotiated version**, not just command-line flags.
- One isolated request does not prove reduced HOL across concurrent streams.

### 23.4. Splitting Timings in curl

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'version=%{http_version} status=%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  --http2 'https://api.example.test/v1/products/42'
```

The line above is wrapped for readability. Metrics like `time_starttransfer` reflect **curl's perspective**, unable on a single request to separate queueing, backend time, and TCP HOL. For concurrent requests, pair timestamps with connection/stream metadata.

**Never build a "benchmark" from one ad-hoc curl run.** Multiple runs, identical conditions, percentiles, and cache controls are needed.

### 23.5. `--compressed` Does Not Enable HPACK

```bash
curl --include --compressed --http2 \
  'https://api.example.test/v1/products/42'
```

`--compressed` controls response **content encoding**. HPACK comes with HTTP/2 framing; QPACK comes with HTTP/3. Shrinking body size with gzip/br can improve latency, yet proves nothing about which type of HOL exists.

## 24. Browser Network Waterfall: How to Read Without Wrong Conclusions

A waterfall can show requests waiting across different stages. Column/phase names depend on browser and version; never deduce a single diagnosis from bar colors alone.

### 24.1. What to Inspect in DevTools

- **Protocol:** `http/1.1`, `h2`, `h3` if shown in the UI.
- **Initiator / dependency:** was the request triggered by JavaScript after an earlier response or created concurrently?
- **Queued/Stalled:** client-side scheduler/pool/priority.
- **DNS/Connect/SSL:** connection establishment overhead if any.
- **Waiting (TTFB):** waiting for first byte; encompasses multiple factors.
- **Content download:** reading the body.
- **Transferred / cache / Service Worker:** whether the request actually hit the network.
- **Size, Content-Length, Content-Encoding:** whether the response is large or streaming.
- **Waterfall timestamps:** request start/end and overlapping intervals.

### 24.2. Why "Stalled" Does Not Equal TCP HOL

A browser can display "Stalled/Queued" when:

- Waiting for an HTTP/1.1 connection slot.
- Waiting on scheduling/priority.
- Waiting on HTTP/2 max concurrent streams.
- Resource affected by cache/Service Worker/extensions.
- Client app has not really dispatched the request yet.
- Network stack awaits another condition.

**TCP HOL is a specific hypothesis**; confirming it requires signs of missing TCP bytes/retransmissions at the same timestamp, not merely a UI label.

### 24.3. HTTP/3 in Browser Applies Only to the Browser Hop

A request labeled `h3` may be served via a CDN using `h2`/TCP to the origin. If the origin stalls due to upstream TCP packet loss, the browser still experiences a delayed response even though **it used no TCP on the first hop**.

## 25. Distributed Tracing: Separating "Reaching Server", "Processing", and "Returning"

A useful trace should capture stages:

```text
Client:
  request_created
  connection_or_stream_acquired
  request_sent
  first_response_headers
  response_body_complete / failed

Gateway:
  request_received
  cache_lookup
  upstream_wait
  upstream_request_sent
  upstream_headers_received
  response_forward_complete

Origin:
  handler_queued
  handler_started
  db_connection_wait
  db_query_start/end
  response_headers_written
  response_body_complete
```

Not every infrastructure captures all timestamps. Yet if **the `/fast` handler finished in 20 ms and the gateway received the response while the client waited 800 ms**, inspect **outbound queues/framing/TCP/flow-control**. If `/fast` **never started executing** until `/slow` finished, inspect **workers/pools/application queues**.

### 25.1. Record Connection IDs and Stream IDs Within Scope

- **TCP connection ID**: meaningful only on one hop/implementation.
- **HTTP/2 stream ID**: meaningful only on one HTTP/2 connection.
- **QUIC stream ID**: meaningful only on that QUIC connection.
- **QUIC connection ID**: transport identifier, not user identity.
- **Request trace ID**: used for cross-hop correlation under appropriate trust and privacy policies.

A proxy converting h3 → h2 → h1 changes stream IDs; never try matching them as one end-to-end ID.

### 25.2. Example Investigation of Two Requests

```text
Client:
  t=0 ms    /slow request sent
  t=1 ms    /fast request sent
  t=850 ms  /slow response complete
  t=860 ms  /fast response complete

Server:
  t=0 ms    /slow handler start
  t=1 ms    /fast handler start
  t=21 ms   /fast handler done
  t=800 ms  /slow handler done
```

This hypothetical data **is consistent with a post-handler constraint**, yet **insufficient to prove HTTP/1.1 pipeline FIFO** without knowing version, connection mapping, gateway buffering, and transport state.

Good diagnostics **propose hypotheses + needed evidence**, rather than leaping from two timestamps to a single conclusion.

## 26. Situations Often Confused with HOL

| Situation | Is It HOL in Any Specific Sense? | How to Distinguish |
| --- | --- | --- |
| One GET runs a 5s SQL query, others unaffected | Not necessarily | Check whether another request was forced to wait |
| GET B sent after JS awaits GET A | App sequencing/dependency | Inspect request creation time |
| HTTP/1.1 pipelining A before B; B ready yet withheld | **HTTP protocol-level HOL** | Same TCP connection, B sent early, final response B waits for A |
| H1 A/B travel on two TCP connections | No shared HTTP FIFO | Connection IDs |
| HTTP/2 B slows during TCP retransmission | Possible **transport HOL** | TCP loss/sequence, frame timing |
| H2 DATA stalls due to exhausted WINDOW_UPDATE | Flow-control blocking | Flow-control counters |
| H3 B waits on QPACK insert | Header-decompression dependency | Encoder stream and blocked counters |
| H3 many streams slow as RTT rises | Shared congestion or backend | Loss/RTT, queue metrics |
| Gateway upstream pool out of slots | Resource queueing/pool HOL | Wait time, active connections |
| CDN returns fast cache HIT | No origin queue needed | HIT/MISS logs |
| 308 → new request to another host | Redirect dependency | Location and request chain |
| 504 from gateway | HTTP timeout response | Upstream logs, deadlines; do not assume transport HOL |
| 200 headers yet body reset | Transfer failure | Content framing, stream reset |
| POST retry creates two orders | Idempotency/business bug | Transaction and idempotency logs |

## 27. Improving Based on Root Cause

### 27.1. If HTTP/1.1 Pipelining FIFO

- Avoid deep pipelines when response latencies/sizes vary widely.
- If clients still use HTTP/1.1, consider concurrency via a **reasonable number of connections** instead of relying on pipelining.
- When supported, prefer HTTP/2/HTTP/3 for **multiplexing**.
- Avoid sharing pipelines between long streaming responses and latency-sensitive interactive requests.
- Bound outstanding requests and handle close/retries safely.

### 27.2. If HTTP/2 TCP Loss HOL

- Inspect packet loss/retransmissions, RTT, MTU, middleboxes, and connection health.
- Evaluate HTTP/3/QUIC when clients/edges/networks support it reliably.
- Re-measure p95/p99 under real loss and concurrency.
- Review congestion/bandwidth alongside CPU/flow-control metrics.
- Avoid raising TCP connection counts blindly; that can create new load.

### 27.3. If QPACK Blocking in HTTP/3

- Monitor QPACK encoder/decoder stream health and blocked-stream budget.
- Consider static/literal encoding or avoiding unacknowledged dynamic refs where appropriate.
- Bound dynamic table size/field list size per needs and resources.
- Never put secrets into shared compression state carelessly.
- Separate HEADERS decoder waiting from requests that reached business handlers.

### 27.4. If Connection/Stream Flow Control

- Ensure applications **consume/close response bodies** properly.
- Inspect stream/connection windows and WINDOW_UPDATE/MAX_DATA behavior.
- Cap concurrent streaming responses.
- Enforce backpressure, bounded buffers, and cancellation.
- Never allow one client to hold unbounded in-memory requests/bodies.

### 27.5. If Backend Queueing

- Optimize queries, indices, N+1 calls, and long lock holds.
- Measure worker/thread pool, DB pool, and upstream pool **wait times**.
- Enforce sensible concurrency limits and admission control.
- Cache per semantics, batch, or paginate when contract allows.
- Add request budgets and graceful degradation; avoid retry floods.
- Isolate large vs small workloads into separate services/schedules when backed by evidence.

### 27.6. Never "Optimize" by Violating Correctness

- Never change `POST` to GET to gain caching or 0-RTT.
- Never publicly cache private account responses.
- Never disable TLS certificate validation to shave handshake time.
- Never strip auth or rate limits because they take processing time.
- Never disable TCP/QUIC congestion control.
- Never treat connection/stream IDs as proof a user is authenticated.

**The goal is cutting unnecessary waiting while keeping semantics and system safety intact.**

## 28. A Repeatable Measurement Plan

**Hypothesis:** on lossy networks, HTTP/2/TCP introduces cross-stream HOL delaying small requests; HTTP/3/QUIC can reduce tail latency.

### 28.1. Setup

- Two independent HTTP endpoints: `/slow` and `/fast`.
- Server/proxy genuinely supporting h2 and h3 (never use JDK local HttpServer pretending to be h3).
- A lab network environment where **RTT/loss/bandwidth** can be controlled safely.
- Ability to read actual negotiated versions, connection/stream IDs, and loss/retransmission metrics.
- Bypass/fix cache state; identical representation sizes and server workloads.

### 28.2. Scenarios to Run

| Scenario | Purpose |
| --- | --- |
| Sequential H1 | Baseline for client serialization |
| Two H1 connections | Illustrate H1 concurrency without global FIFO |
| True H1 pipelining if stack supports | Observe HTTP-level FIFO HOL |
| H2 concurrent streams on one connection, low loss | Baseline h2 multiplexing |
| H2 concurrent streams, controlled synthetic loss | Observe TCP loss and stalls |
| H3 concurrent streams, identical loss conditions | Observe QUIC stream reassembly and shared congestion |
| H3 with QPACK dynamic refs/blocked case if tooling exists | Separate QPACK delay from transport |
| Backend pool 1 vs ample workers | Separate app queueing from protocol |

### 28.3. Metrics to Collect

- Client request start, headers received, body complete.
- Handler queued/start/complete at origin.
- Cache HIT/MISS and proxy path.
- Actual version per hop.
- TCP retransmissions/RTT or QUIC packet loss/RTT.
- Connection/stream flow-control stalls.
- QPACK blocked stream metrics.
- Completed HTTP response counts, resets/timeouts.
- p50/p95/p99 latency of `/fast` across concurrency levels.
- Retry attempts and duplicate business operations (must be 0 in properly designed tests).

### 28.4. Interpretation

If h3 shows lower p99 than h2 **specifically as loss increases**, and h2 metrics confirm TCP retransmissions + cross-stream stalls, the transport HOL hypothesis gains support. Yet if both h3 and h2 stall when the DB pool has 1 connection, **fixing pools/queries** takes priority.

**Never make production architecture shifts from a single run.** Separate warm/cold connections and test across varied network conditions.

## 29. Common Conceptual Mistakes

- **"HOL simply means a request is slow."** False. HOL requires a constraint forcing a trailing item to wait for a head item.
- **"HTTP/1.1 keep-alive is pipelining."** False. Sequential reuse may only send request B after response A finishes.
- **"H1 pipelining returns responses when handlers finish."** False. Final responses must follow request order on the same connection.
- **"Two H1 TCP connections still share a mandatory global FIFO."** False. Each connection orders responses independently.
- **"HTTP/2 cannot return response B before A."** False. HTTP/2 has stream IDs and multiplexing.
- **"HTTP/2 eliminated all HOL."** False. TCP byte-order HOL and shared queues remain.
- **"TCP packet loss means HTTP/2 responses arrive out of order."** False. TCP preserves ordered bytes upon recovery, causing waits.
- **"Every HTTP/2 stream is a TCP connection."** False. Many streams share one connection.
- **"H2 HEADERS with END_HEADERS means the body is done."** False. END_STREAM closes the stream direction.
- **"HTTP/3 uses TCP so it waits on the same TCP byte stream."** False. H3 uses QUIC over UDP.
- **"HTTP/3 is unreliable because of UDP."** False. QUIC provides stream reliability and loss recovery.
- **"QUIC packet loss never affects any other stream."** False. Shared congestion/flow control and multi-stream packets still interact.
- **"HTTP/3 cannot have HOL."** False. QPACK dependencies, application queues, and shared limits can still cause waiting.
- **"A QPACK blocked stream is HTTP 504."** False. One is header decode waiting; the other is an HTTP gateway timeout status.
- **"HPACK is gzip for bodies."** False. HPACK compresses HTTP/2 header fields; gzip/br compresses bodies.
- **"The QPACK table is an ETag cache."** False. The QPACK table is metadata compression state.
- **"Using HTTP/3 turns an 800 ms database query into 20 ms."** False. Transport does not change business logic.
- **"Increasing connections indefinitely reduces latency."** False. It can worsen contention.
- **"DevTools showing Stalled means TCP HOL exists."** Insufficient evidence. Could be client queue/pool/priority.
- **"Browser h3 means the origin also uses h3."** False. CDNs/gateways can use h2/h1 upstream.
- **"Slowness from a redirect is transport HOL."** Not necessarily. Redirects create new requests and dependencies.
- **"With Cache-Control max-age, every response is shared across users."** False. Cacheability depends on policy/private/auth.
- **"ETag is a stream ID."** False. ETag is a representation validator.
- **"200 OK in headers proves the response body is complete."** False. Bodies can be truncated/reset.
- **"TCP RST always returns status 500."** False. Transport errors may lack any HTTP status.
- **"504 means QUIC broke."** False. Gateway timeouts have many causes.
- **"Java sendAsync with HTTP_1_1 proves pipelining."** False. It may use multiple TCP connections.
- **"Whatever order allOf prints in is wire completion order."** False. Code print loops do not prove wire order.
- **"HTTP/3 is always faster than h2 on every network."** False. Benchmark across network, workload, and fallbacks.
- **"One stream reset forces canceling all other streams."** Not necessarily. Stream reset and connection error scopes differ.
- **"If no POST response arrived, the server definitely didn't commit."** False. Idempotency and reconciliation are needed.

## 30. Self-Check Exercises

**Scenario A.** A client sends `GET /slow`, waits for its complete response, and only then sends `GET /fast` on the same TCP connection. Is this pipelining or sequential reuse? Can we conclude the server has HTTP-level HOL?

**Scenario B.** Two GETs are sent consecutively on **the same HTTP/1.1 connection before receiving the first response**. Handler B finishes before A. Can final response B be emitted before response A?

**Scenario C.** Two HTTP/1.1 GETs are sent over **two TCP connections**. Response B arrives before A. Does this violate pipelining FIFO rules?

**Scenario D.** HTTP/2 uses streams 1 and 3. Stream 3 receives `200` and complete body before stream 1. Does this violate HTTP/2?

**Scenario E.** An HTTP/2 frame of stream 3 sits in TCP bytes after a lost segment containing stream 1 data. Why might stream 3 wait even though HTTP/2 supports multiplexing?

**Scenario F.** The server finished processing both HTTP/2 requests, yet the client waited while retransmissions spiked. Can we suspect transport HOL? What additional evidence is needed?

**Scenario G.** HTTP/3 stream 0 loses STREAM bytes at offset 1000, while stream 4 has all valid bytes. Must stream 4 wait for stream 0 recovery?

**Scenario H.** A QUIC packet carrying data for both stream 0 and stream 4 is lost. Can one say stream 4 is completely unaffected?

**Scenario I.** HTTP/3 HEADERS of stream 4 reference a QPACK dynamic entry not yet received by the decoder. Is this TCP HOL or QPACK dependency blocking?

**Scenario J.** H2 DATA stops sending because the connection-level flow-control window is empty. Is this TCP byte-order HOL from packet loss?

**Scenario K.** A browser uses h3 to a CDN; the CDN uses h2 over TCP to a gateway. The browser sees several responses slow down during upstream packet loss. Does this contradict QUIC's advantages?

**Scenario L.** A Java app uses `HttpClient.Version.HTTP_1_1` and `sendAsync` to send two concurrent requests. Can we conclude the app used pipelining on one connection?

**Scenario M.** An HTTP/1.1 response A returns a 100 MB PDF, response B returns 30-byte JSON, and B is pipelined after A. Can B complete before A's body finishes on the same connection?

**Scenario N.** A client sees response header `:status=200` and receives part of the body before the stream resets. Did the request succeed completely?

**Scenario O.** A client encounters TCP RST before a final response. Is this necessarily HTTP status `500` or `504`?

**Scenario P.** A `GET /v1/products/42` hits the CDN cache. Must the request travel over a congested origin connection?

**Scenario Q.** An origin returns `304 Not Modified` on revalidation. Does it carry a JSON body? How does caching reduce transmission volume?

**Scenario R.** A client receives `308 Location: /v2/items/42` and performs a GET on the new URL. Is that new call caused by TCP retransmission?

**Scenario S.** Two requests hit the same URL with `Accept-Language` `vi` and `en`. Which field should a shared cache use to pick the right representation?

**Scenario T.** `/fast` handler takes only 20 ms, yet waited 800 ms in the DB connection pool before running its query. Which layer is that HOL at?

**Scenario U.** An HTTP/3 connection suffers severe shared congestion; all streams slow despite having no shared TCP byte stream. Does this contradict QUIC?

**Scenario V.** A gateway returns HTTP `504` to a browser using h3. Why can't we claim QUIC had transport HOL?

**Scenario W.** An order-creation POST API commits successfully, yet the client times out before receiving `201`. What risk does an immediate retry create?

**Scenario X.** A set of HTTP/2 responses shows rising p99 under high loss. HTTP/3 might help, yet the backend still has a 1-worker pool. What should be measured to separate causes?

**Scenario Y.** A client encounters HTTP/3 `GOAWAY`. Have all requests received status `503`?

**Scenario Z.** A developer explains: "HTTP/2 still has HOL, so it must still return responses strictly in request order." Which part is right and which is wrong?

### Suggested Answers

1. **A:** Sequential reuse, not pipelining. The code waited for A before sending B; no server HTTP pipeline FIFO HOL is proven.
2. **B:** No. HTTP/1.1 pipelining requires final responses in request order on the same connection.
3. **C:** No. Two connections have independent response ordering; there is no global FIFO constraint.
4. **D:** No. HTTP/2 streams are paired via stream IDs and can complete out of order.
5. **E:** TCP delivers ordered bytes; bytes after the gap are withheld from TLS/HTTP/2 frame parsing, so multiple streams can wait.
6. **F:** Possibly; TCP sequence/retransmissions aligned with timestamps, connection mapping, client/server spans, and ruling out flow-control/proxy buffering are needed.
7. **G:** Not necessarily. QUIC reassembles per stream, so stream 4 can progress once it has its own complete data.
8. **H:** No. If a packet carrying data for both streams is lost, each stream can lack its own bytes; plus shared congestion applies.
9. **I:** QPACK header-decompression dependency blocking, not TCP HOL.
10. **J:** No. This is an HTTP/2 flow-control stall; causes may be the receiver not consuming/granting window, requiring no packet loss.
11. **K:** No. HTTP/3 covers only browser → CDN; CDN → gateway still runs h2/TCP and can experience TCP HOL.
12. **L:** No. `sendAsync` expresses client-side concurrency; the HTTP/1.1 stack may use multiple sockets.
13. **M:** No. Response A must finish per framing before final response B can be sent on the same pipelined connection.
14. **N:** No. Having a status does not prove a complete body; stream completion and integrity checks are needed.
15. **O:** No. TCP RST is a transport error that can occur prior to any HTTP status.
16. **P:** No. A CDN cache HIT can return the response without sending an upstream request to the origin.
17. **Q:** `304` has no response body; the cache can reuse its stored representation after revalidation, cutting transmitted bytes.
18. **R:** No. Redirect is HTTP semantics; the client creates a new request to Location.
19. **S:** `Vary: Accept-Language` when content differs by language.
20. **T:** Application/backend resource queueing, specifically DB connection pool wait.
21. **U:** No. QUIC avoids TCP byte-order cross-stream HOL, yet streams still share congestion and connection flow limits.
22. **V:** `504` is an HTTP gateway timeout response; upstream traces are needed to pinpoint DB/queue/network/transport.
23. **W:** Can create duplicate orders; requires idempotency keys/transaction reconciliation and a safe retry policy.
24. **X:** Measure h2 retransmissions, h3 loss/RTT, worker queue time, handler duration, DB pool wait, actual protocol per hop, client p95/p99, and cache state.
25. **Y:** No. `GOAWAY` signals draining state rather than generating HTTP `503` for all requests.
26. **Z:** True that HTTP/2 can experience TCP transport-level HOL; false that HTTP/2 must maintain final-response FIFO across streams. Multiplexing lets response B finish before A.

---

**Remember:** **Head-of-line blocking is not a synonym for "a slow request"**. In **HTTP/1.1 pipelining**, a later final response must **wait for an earlier final response due to HTTP FIFO rules**, even if its handler finished early. **HTTP/2** uses stream IDs/multiplexing to remove FIFO **across HTTP streams**, yet runs on **one ordered TCP byte stream**, so packet loss can induce **transport-level HOL** across multiple streams. **HTTP/3/QUIC** reassembles data per stream, reducing HOL from missing bytes of another stream, yet does not eliminate **QPACK header blocking, shared congestion/flow control, connection/pool queueing, or backend dependencies**. When investigating, verify **whether requests were sent early, which connection/protocol was used, which responses completed, which bytes are waiting at which layer, and whether business state may have committed** before changing HTTP version, raising concurrency, or retrying.
