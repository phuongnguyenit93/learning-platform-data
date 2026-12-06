# Request buffering, response buffering, and impact on streaming

A client starts uploading a 500 MB file to an API. The browser progress bar shows all data sent to the reverse proxy, yet the backend has not received a single byte. On another API, the server emits one event per second, yet the browser sees every event arrive together after one minute. Neither issue may be a bug in TCP, JavaScript, or the HTTP status: **an intermediary is buffering the request or response**.

HTTP is a request–response protocol capable of transferring content **incrementally**. Clients, CDNs, reverse proxies, API gateways, WAFs, and origins can process a message before the entire body arrives; equally, any layer can **accumulate content in RAM or temporary storage**, waiting on a condition before forwarding. Choosing between those behaviors governs latency, memory pressure, throughput, content inspection, retries, and correctness of streaming/SSE/gRPC.

This lesson belongs to the **HTTP Intermediaries** chapter of the **INTEGRATION_HTTP_REQUEST_RESPONSE_FUNDAMENTALS** module. The module scope covers understanding the HTTP request–response journey across URL, method, status, headers, body, protocol version, and connection, plus reading messages and analyzing caching, redirects, content negotiation, and transport errors. This lesson applies that foundation to answer: **how does a body cross hops, when is it held back, when can it stream right away, and how do you prove where the bottleneck sits?**

After completing this lesson, you will be able to:

- Distinguish **request buffering**, **response buffering**, **streaming**, **flow control/backpressure**, and **HTTP caching**.
- Track body bytes, headers, trailers, `Content-Length`, and `Transfer-Encoding` across HTTP/1.1, HTTP/2, and HTTP/3.
- Explain why a proxy can return an early response or turn a streaming response into an all-at-once wait.
- Identify the impact of buffering on large uploads, SSE, gRPC streaming, WebSocket, long polling, and file downloads.
- Analyze `Expect: 100-continue`, `413 Content Too Large`, timeouts, client disconnects, retries, and idempotency.
- Design memory/disk/concurrency limits and observe **TTFB**, time-to-first-event, flushes, upstream timing, and flow control.
- Decide when intentional buffering is required (WAF, signature verification, body transforms) versus when streaming is required.
- Simulate the difference between full-body buffering and chunk-by-chunk forwarding in Java 11 **without opening network connections**.

## 1. Three concepts often confused: buffering, streaming, and caching

### 1.1. Buffering holds data before using or forwarding it

A **buffer** is a memory region or temporary storage area a component uses to hold data transiently. A proxy may:

1. Receive some bytes from the client.
2. Store them in memory or on disk.
3. Wait until enough data arrives, inspection finishes, a threshold block fills, or the entire body finishes.
4. Only then transmit data to the next hop.

Buffering can be **partial**, **threshold-based**, or **full-body**. Avoid treating it as a binary "buffering on/off" switch; every implementation has its own flush thresholds, memory caps, disk-spooling rules, and error policies.

### 1.2. Streaming processes or forwards parts before receiving the whole

Streaming means a producer generates content in parts and a consumer can receive/process early parts **before the final part exists or arrives**:

~~~text
Producer:
  chunk A → chunk B → chunk C → ... → end

Consumer receives:
  A ... B ... C ... end
~~~

Streaming **does not** mean zero buffers exist anywhere. TCP, QUIC, TLS, HTTP stacks, and applications all use small buffers to pace data. What matters is **not requiring the full body to accumulate before emitting the start**.

### 1.3. Caching retains responses for reuse

An HTTP cache stores responses/representations to serve **subsequent requests** per `Cache-Control`, freshness, `Vary`, validators, authorization, and RFC 9111. By contrast, **response buffering** may hold data **temporarily only for the current request** and discard it immediately.

| Property | Buffering | Streaming | Caching |
|---|---|---|---|
| Primary purpose | Accumulate/pace data during processing | Emit data incrementally | Reuse valid responses |
| Can it hold the whole body? | Yes | Not required | Yes, depending on cache policy |
| Serves future requests? | Not automatically | Not automatically | Yes, if HTTP conditions are met |
| Can it add delay before first byte? | Yes | Usually minimizes this delay | Cache hits can cut latency |
| Toggled by `Cache-Control`? | **Not a general mechanism** | **Not a general mechanism** | Direct standard semantics |
| Can they coexist? | Yes | Yes | Yes |

**Common trap:** Adding `Cache-Control: no-cache` does not tell reverse proxies to stop buffering responses. `no-cache` carries HTTP caching semantics (requiring validation before reusing stored entries), **not a switch disabling socket/output buffering**.

## 2. How HTTP messages traverse intermediaries

~~~mermaid
flowchart LR
    C["Client"] -->|"Incremental request body"| E["Edge / WAF"]
    E -->|"May buffer/forward"| G["API gateway"]
    G -->|"May buffer/forward"| O["Origin"]
    O -->|"Response chunks"| G
    G -->|"May coalesce/forward"| E
    E -->|"Response to client"| C
~~~

At each hop, an HTTP intermediary receives a message, checks headers, routes, updates certain metadata, opens an upstream connection, and forwards content. **Each hop has its own buffering policy**:

~~~text
Client --hop A--> Edge --hop B--> Gateway --hop C--> Origin
       H2/TLS           H1/TLS           H2/mTLS

Request body:  A₁,A₂,A₃...  ──►  ?  ──►  ?  ──► Origin
Response body: Client      ◄──  ?  ◄──  ?  ◄── R₁,R₂,R₃...
~~~

This diagram is an illustrative architecture, not a claim that every gateway translates HTTP versions or uses mTLS. An **intermediary can buffer requests while streaming responses**, or vice versa; never infer one direction's policy from the other.

### 2.1. Clocks can diverge across hops

For a POST request:

| Milestone | Meaning |
|---|---|
| `t0` | Client starts sending request headers/body |
| `t1` | Edge receives first chunk |
| `t2` | Gateway starts sending headers to origin |
| `t3` | Origin starts reading body |
| `t4` | Client finishes sending body to edge |
| `t5` | Origin finishes receiving body |
| `t6` | Client sees response headers or first body byte |

Under **full request buffering** at the edge, `t2`/`t3` may happen after `t4`. Under streaming, `t3` can happen **before** the client finishes uploading. Milestones can overlap; never treat one fixed milestone ordering as a universal HTTP rule.

### 2.2. Do not confuse hop A finishing with the whole journey finishing

The client finishing writing the request body to the edge socket **does not prove** the origin received the data. The edge may be spooling to disk, running antivirus scans, waiting on an upstream connection, rate limiting, or forwarding incrementally. To prove what happened, inspect **timestamps and bytes received/sent at each hop**, not just a client progress bar.

## 3. Request buffering: receiving the full body before sending upstream

### 3.1. Upload through a fully buffering proxy

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant O as Origin
    C->>P: Headers + body chunk 1
    C->>P: Body chunk 2
    C->>P: Body chunk N (end)
    Note over P: Full body held / inspected
    P->>O: Request headers + body
    O-->>P: Response
    P-->>C: Response
~~~

In this model, the origin may **never see the request** until the proxy receives the full body. Teams choose this to:

- Check size limits, checksums, or WAF policies before sending payloads to backends.
- Scan multipart uploads, inspect payloads, or collect data for transformations.
- Keep a stored copy of the body to try another upstream if forwarding has *not* started yet.
- Shield backend connection pools from slow-uploading clients.

However, full buffering increases end-to-end latency, memory/disk I/O, temporary storage needs, and proxy resource retention time. It also sacrifices the benefit of **the origin processing early chunks as they arrive**.

### 3.2. Request streaming: forwarding while data still arrives

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Reverse proxy
    participant O as Origin
    C->>P: Headers + chunk 1
    P->>O: Headers + chunk 1
    C->>P: Chunk 2
    P->>O: Chunk 2
    O-->>P: Can process early
    C->>P: Chunk N (end)
    P->>O: Chunk N (end)
    O-->>P: Final response
    P-->>C: Final response
~~~

In this model the proxy still needs **small buffers and flow control**. It may delay a chunk if the backend slows down. Additionally, when headers, body, and response are forwarded depends on HTTP method, WAF policy, upstream capability, and application constraints.

### 3.3. Trade-off when a WAF must inspect the full body

If policy requires **blocking every malicious payload before the backend receives a single byte**, the proxy must have a way to evaluate sufficient data **before forwarding**. Full-body inspection naturally leads to buffering or an explicit staging/verification gate prior to publishing data.

You cannot simultaneously promise **"the backend gets every byte immediately"** and **"the backend never sees any data before the WAF decides on the full body"** inside one forwarding pipeline lacking isolation/rollback. State the application policy explicitly: buffer first, stream into a quarantine area, or scan line/chunk-wise within bounds while accepting the matching risk.

### 3.4. Where to buffer: RAM or disk?

A proxy may hold small chunks in memory and spill large bodies to temporary files. When designing:

| Resource | When large bodies are buffered | What must be controlled |
|---|---|---|
| RAM | Many concurrent uploads consume memory | Per-request cap, concurrency, backpressure |
| Temporary disk | Heavy I/O, full disk | Capacity, cleanup, quotas, filesystem permissions |
| File descriptors | Many temp files and sockets | Open-file limits, lifecycle |
| Client connections | Held open long on slow uploads | Body-read timeout, idle timeout |
| Upstream connections | Opened late or held long | Pools, connect timeouts, circuit breakers |
| Logs/metrics | Misreporting "upload complete" | Distinguish edge-received vs origin-received |

Never spill bodies holding tokens or passwords to temporary disk without enforcing data-protection policies, access permissions, encryption at rest, and retention cleanup.

## 4. Response buffering: server emits early, client receives late

### 4.1. A response buffered in full

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway
    participant O as Origin
    C->>P: GET /events
    P->>O: GET /events
    O-->>P: Response headers + event A
    O-->>P: Event B
    O-->>P: Event C
    Note over P: Accumulate data; wait for buffer/body completion
    P-->>C: Headers + A + B + C
~~~

The origin may flush after every event, yet an intermediate proxy still holds data on the return hop. Clients experience **"clumped" responses** or apparent hangs even though the origin already did the work.

### 4.2. Streaming responses incrementally

~~~mermaid
sequenceDiagram
    participant C as Client
    participant P as Gateway
    participant O as Origin
    C->>P: GET /events
    P->>O: GET /events
    O-->>P: Headers + event A
    P-->>C: Headers + event A
    O-->>P: Event B
    P-->>C: Event B
    O-->>P: Event C
    P-->>C: Event C
~~~

Here the client can react to A before C is even created. The prerequisite is not just that the origin "flushes" — **every hop** on the response path must support and be configured for low-latency streaming, and the consumer must also read incrementally.

### 4.3. Why does response buffering exist?

- Coalescing tiny chunks to cut write syscall overhead.
- Enabling compression, transforms, or response body editing.
- Completing content inspection (WAF/DLP) before releasing bytes.
- Holding the full response before altering status/headers or applying fallback logic.
- Caching eligible responses for future requests per policy.

Yet those reasons **fit poorly** with SSE, streamed token output, gRPC streaming, and long downloads. Buffering policies should vary by route, content type, and latency targets instead of enforcing one setting across an entire service.

### 4.4. Headers can arrive early while the body still lags

"TTFB" is commonly measured to the **first byte of the response**, which may just be **header bytes**. For streaming, also measure:

- **Time to response headers.**
- **Time to first body chunk/event.**
- **Inter-event delay** or per-chunk latency.
- **Time to complete body.**

If headers arrive immediately yet the first event lags, checking `time_starttransfer` alone misses half the picture. Instrument application, proxy, and client.

## 5. Backpressure and flow control: streaming does not mean unbounded sending

### 5.1. Producer faster than consumer

~~~text
Origin produces 10 MB/s → Proxy can only send 1 MB/s → Slow-reading client
                             ↑
                 Must buffer or slow down producer
~~~

If a producer keeps emitting faster than a consumer reads, unbounded buffering leads to out-of-memory or full disk. **Backpressure** is the mechanism slowing the producer when the receiver cannot keep up.

### 5.2. Types of backpressure

1. **TCP receive/send windows** limit bytes in flight over a TCP connection.
2. **HTTP/2 flow control** governs DATA volume per connection/stream, with receivers granting window updates when ready.
3. **HTTP/3/QUIC flow control** uses QUIC stream and connection flow control.
4. **Application demand** signals producers to emit only when consumers request more.
5. **Gateway queue/buffer limits** pause/slow upstream reads or fail per policy when thresholds hit.

Flow control alone does not guarantee **per-event latency**: a gateway may still coalesce chunks due to flush thresholds even without hitting OOM limits.

### 5.3. What happens when the client disconnects?

A client closes its stream while the origin is still sending data. The gateway may:

- Detect cancellation/reset and stop reading/generating upstream responses.
- Drain the body briefly per drain/cleanup policy.
- Close and release temporary files and connections when permitted.

Never assume **client disconnect == origin rolled back business logic**. If a response belongs to a long operation, the app needs an explicit cancellation contract. A committed POST will not roll back simply because the client disconnected before receiving the response.

## 6. Framing in HTTP/1.1 vs HTTP/2/HTTP/3 — do not confuse with buffering

### 6.1. HTTP/1.1 Content-Length

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Content-Length: 5

hello
~~~

`Content-Length: 5` states the content length under valid message framing here. It **does not prove the server built the entire body before starting to send**. A known-length response can still be produced or forwarded incrementally.

### 6.2. HTTP/1.1 chunked

~~~http
HTTP/1.1 200 OK
Content-Type: text/plain
Transfer-Encoding: chunked

5
hello
0

~~~

This is an **illustrative transcript**; on the H1 wire proper CRLFs are required. `5` and `0` are hex chunk-size markers and the chunked terminator. After dechunking, the real content received is **5 ASCII bytes `hello`**.

**Using chunked does not guarantee realtime streaming.** An origin can emit chunks continuously, yet a proxy can still dechunk and buffer everything before forwarding, or re-emit with different chunk sizes. H1 chunk boundaries are not guaranteed to survive intermediaries.

### 6.3. HTTP/2 and HTTP/3

In HTTP/2, content travels in stream DATA frames without H1 `Transfer-Encoding: chunked`. HTTP/3 uses QUIC streams and H3 frames/field sections, likewise without H1 chunked coding.

~~~text
H1 upstream:
  Transfer-Encoding: chunked
  5 CRLF hello CRLF 0 CRLF CRLF

H2 downstream (logical):
  :status: 200
  content-type: text/plain
  DATA: hello
  END_STREAM
~~~

For H1 → H2, the gateway must **strip H1 chunk framing** and emit valid DATA frames. Deleting `Transfer-Encoding` while passing `5` and `0` inside DATA corrupts the client's content.

### 6.4. Connection-specific fields must not be preserved verbatim

HTTP/2 and HTTP/3 do not use HTTP/1.x-style fields like:

~~~http
Connection: keep-alive
Transfer-Encoding: chunked
~~~

H1 connection-specific fields are forbidden on H2/H3. In H2, `TE` has a limited exception for requests with value `trailers`; do not confuse that exception with permission to send `Transfer-Encoding: chunked`. `Content-Encoding: gzip`, meanwhile, is representation coding valid across all versions.

### 6.5. Content-Length and streams must still agree

When `Content-Length` is sent on protocols that allow it, its value must match the actual content bytes transmitted per message semantics. Sending a wrong length triggers protocol errors or causes recipients to mark the message incomplete. **Using DATA frames does not permit lying about Content-Length.**

### 6.6. Conflicting framing can become request smuggling

~~~http
POST /upload HTTP/1.1
Host: api.example
Transfer-Encoding: chunked
Content-Length: 100

~~~

An HTTP/1.1 sender must never emit a message with both framing indicators above. If proxy and backend parse boundaries differently, HTTP request smuggling risks emerge. Gateways must enforce valid parsers, unified validation, and never forward an ambiguous message as if buffering makes it safe.

## 7. Large request bodies, size limits, and early responses

### 7.1. `413 Content Too Large`

A server or intermediary may reject request bodies exceeding permitted limits:

~~~http
HTTP/1.1 413 Content Too Large
Content-Type: application/problem+json
Content-Length: 0

~~~

An empty body is used here for clarity; real apps may return a Problem Details JSON payload where appropriate. `413` does not mean the full body was received: the receiver may know it is **too large from `Content-Length`**, or detect overflow mid-stream while reading.

A key operational question: **which component enforces the limit?**

~~~text
Client → CDN (limit A) → Gateway (limit B) → Origin (limit C)
~~~

If A is smaller than C, the origin may never see the request; if C is smaller than A, the client uploaded lots of data across the edge before the origin returned `413`. Coordinate policies to avoid wasted traffic and deliver clear client errors.

### 7.2. When Content-Length is absent or unknown ahead of time

A streaming request might not know its total size beforehand. In HTTP/1.1, senders can use valid chunked framing. In H2/H3, streams end via protocol flags without H1 chunking.

When length is unknown, the proxy must **count received bytes** and enforce quotas while reading. Never check only `Content-Length` and wave through requests lacking that header. Conversely, having `Content-Length` does not prove a sender will actually transmit that exact byte count without full parsing and checks.

### 7.3. `Expect: 100-continue` reduces wasted uploads

An HTTP/1.1 client can send headers first:

~~~http
POST /uploads HTTP/1.1
Host: api.example
Content-Type: application/octet-stream
Content-Length: 52428800
Expect: 100-continue

~~~

If permitted to proceed, an appropriate HTTP recipient can return an interim response:

~~~http
HTTP/1.1 100 Continue

~~~

The client then begins sending the body; the server will later return a final response such as `201 Created` or an error. If rejected on headers alone, the receiver can send a final response **before the body arrives**:

~~~http
HTTP/1.1 413 Content Too Large
Content-Length: 0

~~~

**Do not interpret `100 Continue` as "upload fully accepted."** It merely says body transmission may proceed at that moment. Malware scans, body validation, storage, and business logic can still fail afterward.

### 7.4. Realities of Expect across proxies

Proxies may participate in `Expect`/interim responses according to their HTTP role and policy. Clients may also start sending the body after a brief wait even without receiving `100`, depending on implementation. Thus never build a security model assuming **"clients will definitely withhold bodies until the proxy allows them."**

A request-buffering proxy may absorb the body before even opening an upstream connection; a streaming proxy may relay interim responses and bodies across hops. Test the specific HTTP version, route, and product instead of flipping a client flag and assuming uniform behavior.

### 7.5. Chunked upload is not automatically resumable upload

HTTP/1.1 `Transfer-Encoding: chunked` only defines **single-hop message framing**. It provides no resumable uploads, checkpoints, offsets, or business-level part acknowledgments.

Resuming uploads after network drops requires an explicit **application protocol**: upload session ID, offset/chunk identity, integrity checks, expiration, and idempotency. Intermediaries can dechunk/rechunk without altering HTTP semantics; delivering raw bytes properly differs from supporting resume.

## 8. SSE and event-streamed responses

**Server-Sent Events (SSE)** typically use an HTTP response with media type `text/event-stream` and events emitted over time:

~~~http
HTTP/1.1 200 OK
Content-Type: text/event-stream
Cache-Control: no-cache
Transfer-Encoding: chunked

~~~

Above are illustrative H1 response headers; H1 chunked bodies use separate framing and **do not** map each SSE event one-to-one to an H1 chunk. After decoding content, an SSE stream logically contains:

~~~text
event: progress
data: {"percent":10}

event: progress
data: {"percent":20}

: keep-alive

event: complete
data: {"ok":true}

~~~

Blank lines separate event blocks per SSE format. `: keep-alive` is a comment often sent to keep connections active when no business data is ready. **SSE is representation streaming**, not repeating HTTP statuses.

### 8.1. Signs of response buffering

Origin log:

~~~text
00:00 sent event percent=10
00:01 sent event percent=20
00:02 sent comment keep-alive
00:03 sent event complete
~~~

Client log:

~~~text
00:03 received percent=10, percent=20, and complete almost simultaneously
~~~

Buffering between origin and client is a reasonable suspicion, yet do not assert **only the proxy** caused it. Frameworks, output encoding, compression, client parsers, or network appliances can also coalesce data. Measure at each hop.

### 8.2. Prerequisites for low-latency SSE

1. Origin emits valid `text/event-stream` formatting and flushes intentionally.
2. Response is not held completely by middleware before sending.
3. Gateways/edges apply streaming policies without full-body buffering.
4. Compression/buffering does not delay small chunks overly long.
5. Idle timeouts exceed intervals between events; heartbeats do not replace timeout policy.
6. Clients read streams/events incrementally rather than calling APIs waiting for full body EOF.
7. When clients disconnect, origin/proxy cancellation and cleanup run properly.

**`Cache-Control: no-cache` does not replace step 3.** It governs cache semantics, not buffer-flush settings on every reverse proxy.

### 8.3. Timeouts and heartbeats

An SSE connection can stay open a long time. If a gateway's **idle timeout** is shorter than the gap between events, the stream can drop even though the server plans to send more. Sending comment heartbeats can generate activity, yet cannot defeat an **absolute request timeout**, nor guarantee every proxy forwards heartbeats promptly if it is buffering.

### 8.4. SSE compared to polling

Long polling holds a request waiting for **one result**, usually completing the response so the client polls again. SSE keeps one response open to push **multiple events**. A gateway configured for long polling does not automatically deliver low-latency SSE; body handling, flushing, and timeouts differ.

## 9. gRPC and HTTP/2 streaming

Standard gRPC uses HTTP/2 for unary, server-streaming, client-streaming, and bidirectional streaming RPCs. Application-level streaming must be preserved across gateways, not merely seeing an `https://...` URL.

### 9.1. An RPC includes trailers

For a gRPC response:

~~~text
HTTP/2 response field block:
  :status: 200
  content-type: application/grpc

DATA frames:
  framed gRPC message 1
  framed gRPC message 2

Trailing fields:
  grpc-status: 0
~~~

This is a **logical description**, not H1 text wire format. When an application returns a gRPC error, HTTP status `200` may still appear while `grpc-status` in trailers (or an appropriate response) conveys the RPC outcome.

### 9.2. How response buffering breaks server streaming

The origin emits one gRPC message per second, yet the gateway waits for stream end before flushing DATA to the client. The client receives no realtime messages; if the stream runs past the deadline, it can time out despite the origin producing intermediate results.

For bidirectional streaming, the gateway must also allow data to flow **independently in both directions** with proper backpressure and cancellation. Tuning response buffering alone fails if the request body is buffered in full.

### 9.3. Trailers and protocol conversion

If a proxy downgrades H2 gRPC to H1 without a supported compatibility mechanism, it can drop framing, messages, or trailers. Never assume `HTTP/1.1` upstream suffices for gRPC APIs merely because the proxy advertises "HTTP reverse proxy" support.

For gRPC, verify:

- **HTTP/2 support** on required hops.
- Content type and gRPC message framing.
- Trailing metadata (`grpc-status`, `grpc-message` when present).
- Stream cancellation, flow control, deadlines/`grpc-timeout`.
- Message size limits and RPC authorization.

### 9.4. Unary gRPC and streaming gRPC have different latency needs

A unary request/response finishes in one message; small buffering for inspection may barely affect experience. For server/bidi streaming, however, time to the **first message** is often as vital as total call completion time.

## 10. WebSocket: upgraded connections are not ordinary response bodies

WebSocket provides bidirectional message exchange, typically starting with an HTTP handshake, yet **must never be treated as a finite HTTP response to buffer in full**.

### 10.1. HTTP/1.1 Upgrade

An H1 WebSocket handshake can look like:

~~~http
GET /chat HTTP/1.1
Host: chat.example
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Key: dGhlIHNhbXBsZSBub25jZQ==
Sec-WebSocket-Version: 13

~~~

When accepted per standard:

~~~http
HTTP/1.1 101 Switching Protocols
Upgrade: websocket
Connection: Upgrade
Sec-WebSocket-Accept: s3pPLMBiTxaQ9kYGzzhZRbK+xOo=

~~~

After the handshake, WebSocket frames/messages are not an H1 response body delimited by `Content-Length` or `Transfer-Encoding: chunked`. The gateway must support **tunnel/upgrade semantics**, message forwarding, and appropriate connection lifecycles.

### 10.2. HTTP/2 and HTTP/3 WebSocket

HTTP/2 uses **extended CONNECT** when supported per RFC 8441; HTTP/3 uses its counterpart per RFC 9220. Never copy `Connection: Upgrade` from H1 into H2/H3 field blocks, as H1 connection-specific fields are forbidden there.

### 10.3. Buffering and WebSocket latency

A gateway may buffer frames briefly under network backpressure, yet cannot wait for "the entire WebSocket response" before sending because WebSocket connections are long-lived. Verify:

- Handshake/tunnel support at each hop.
- Ping/pong or heartbeats and idle timeouts.
- Backpressure, max frame/message size, and cancellation.
- Load-balancer stickiness/routing if session state lives on one backend.
- Graceful shutdown and client reconnection handling.

**SSE, gRPC streaming, and WebSocket have distinct framing and semantics**; buffering optimization must fit each protocol.

## 11. Response compression, body transformation, and buffering

### 11.1. Content-Encoding and Transfer-Encoding

~~~http
HTTP/1.1 200 OK
Content-Type: application/json
Content-Encoding: gzip
Transfer-Encoding: chunked

~~~

`Content-Encoding: gzip` describes compressed representation content; `Transfer-Encoding: chunked` describes H1 message framing on this hop. A proxy **dechunking** content for H2 can leave gzip bytes untouched, keeping `Content-Encoding` valid.

If the proxy **decompresses**, **modifies the body**, or **recompresses**, it must update related metadata—such as `Content-Encoding`, `Content-Length` if present, validators, byte ranges, and cache rules where applicable. Never send an old `Content-Length` after content bytes changed.

### 11.2. Streaming compression can add or hold latency

A gzip encoder can accept small chunks yet **withhold output temporarily** while accumulating bytes for better compression ratios. If an SSE app needs realtime delivery, verify streaming compression/flush support or consider disabling compression per product policy.

Do not claim "gzip always forbids streaming": compression **can** stream when encoder and gateway support proper flushing. The issue is **the implementation's buffering policy**.

### 11.3. Transforms requiring the entire body

Examples:

- Converting a huge JSON array into another format using a whole-document parser.
- Computing a body signature/checksum and publishing data only after verification passes.
- Performing string substitutions or templating across the whole representation.
- Running DLP/malware inspection where policy mandates a verdict **before releasing any bytes**.

Such tasks can make **end-to-end streaming infeasible** without streaming algorithms or separate staging/commit steps. Document this in the API contract rather than assuming any chunked endpoint is realtime.

### 11.4. `Accept-Encoding`, `Vary`, and caching

~~~http
GET /docs HTTP/1.1
Host: docs.example
Accept-Encoding: gzip

~~~

~~~http
HTTP/1.1 200 OK
Content-Encoding: gzip
Vary: Accept-Encoding
Cache-Control: public, max-age=120

~~~

If a proxy picks different representations by `Accept-Encoding`, caches must obey `Vary` and metadata. **Buffering does not imply caching**, and compressing bodies never grants permission to share another user's response.

## 12. Retries, failover, and correctness when bodies are in flight

A proxy buffering the full request body holds the bytes needed to **resend upstream** when selecting another backend. Yet **having body bytes to replay** does not make a request **safe to re-execute**.

### 12.1. GET differs from side-effectful POST

For `GET`, retries can be valid under appropriate protocol and policy conditions. For:

~~~http
POST /payments HTTP/1.1
Host: api.example
Content-Type: application/json
Content-Length: 17

{"amountCents":1}
~~~

This illustrative JSON payload is 17 ASCII bytes; `Content-Length` must match actual content bytes on the wire.

If a gateway sent the body to backend A and timed out, backend A **may have committed** before the response was lost. The gateway must not blindly replay to B simply because the body sits in its buffer. You need an **idempotency contract**, transaction deduplication, transaction status, and a retry budget.

### 12.2. Retrying before upstream send vs after send

| State | Retry possibility | Considerations |
|---|---|---|
| Proxy has not sent request to any upstream yet | May select another upstream per policy | Deadlines, method, auth, health |
| Proxy already sent part of request body | Risk of side effects / partial handling | Method semantics, idempotency, stream reset |
| Proxy sent full request, no response yet | **Do not assume business failure** | May have committed |
| Proxy already sent response headers/body to client | Cannot arbitrarily change response status | Client already saw status/bytes; handle stream error |
| Client disconnected | Backend may still be running | Cancellation / transaction state |

### 12.3. Response buffering and ability to change status

If a proxy **has not sent any response bytes** to the client yet, it can emit `502`/`504` in place of a failed upstream response per protocol and policy. Once it **commits status/headers** and sends body chunks, however, it generally **cannot go back and turn `200` into `502`** on the same response. At that point it can only close/reset the stream or signal an application-defined error.

### 12.4. Request buffering can mask origin failures

A client finishes uploading a huge file to the edge, only for the edge to discover no healthy upstream exists and return `503`. The client spent upload bandwidth even though the origin saw zero bytes. For long uploads, consider **early upstream availability checks** or resumable upload contracts to save cost—without weakening required body-inspection correctness/limits.

### 12.5. Retry storms and traffic amplification

When client, CDN, and gateway all retry the same operation on timeout, execution traffic can **multiply severalfold**. For streaming and large uploads, retries also burn bandwidth and disk I/O. Coordinate retry counts, timeouts, jitter/backoff, and idempotency across layers; never let a body-buffering proxy retry endlessly.

## 13. Buffer sizes, concurrency, deadlines, and timeouts

### 13.1. A small per-request buffer multiplied by high concurrency still grows huge

Suppose each request may buffer up to **2 MiB in memory**, and a gateway handles **10,000 concurrent requests** hitting that limit. Buffers alone would require roughly **20,000 MiB** (~19.5 GiB), before counting object overhead, TLS buffers, connection pools, caches, and GC.

This is a **capacity estimate for an extreme scenario**, not measurements of a specific proxy product. The point is to manage jointly:

- Per-request body/buffer limit.
- Maximum concurrent requests/streams.
- Process-wide memory budget.
- Disk-spill thresholds and temporary file quotas.
- Backpressure at limits instead of accepting unboundedly.
- Worker pools and event-loop blocking.

### 13.2. Memory buffering versus disk spooling

| Strategy | Benefits | Limitations and risks |
|---|---|---|
| Hold small bodies in RAM | Avoids disk I/O, simple for transforms | High RSS/GC under high concurrency |
| Spill large bodies to disk | Caps peak memory | Disk quota, cleanup, I/O, temp data exposure |
| Stream with bounded queue | Caps memory, low initial latency | Must handle backpressure, errors, cancellation |
| Full-body staging/quarantine | Inspects before publishing | Adds latency, temp storage, retention needs |
| Chunked app upload sessions | Supports business resume/checkpoints | Higher complexity; needs idempotency and integrity |

Systems can combine strategies by size, media type, client identity, and route. **Never rely on a single "buffer on/off" toggle to replace a multi-dimensional resource policy.**

### 13.3. Timeout types that must be separated

| Timeout / deadline | Phase protected | Symptom if too short |
|---|---|---|
| Client header read timeout | Receiving request headers | Client cut off before body |
| Request body idle/read timeout | Receiving body from client | Slow uploads cut off |
| Upstream connect timeout | Opening TCP/QUIC connection | Gateway errors when backend is slow to accept |
| Upstream TLS handshake timeout | Establishing upstream TLS/mTLS | Fails before upstream HTTP response |
| Upstream response-header timeout | Waiting for headers/status | May emit `504` even after upload finished |
| Response body idle timeout | Waiting for next chunk/event | SSE/gRPC stream cut mid-stream |
| Absolute request deadline | Whole request lifecycle | Fails even while data is still flowing |
| Drain/shutdown deadline | Finishing in-flight work | Stream reset or incomplete requests |

A heartbeat can satisfy **idle timeouts** if it genuinely crosses every hop; it **never bypasses an absolute deadline**. Never raise all timeouts endlessly just to keep SSE alive, because leaked connections and held resources still need bounds.

### 13.4. Buffering affects upstream connections

When a proxy buffers requests, it can delay opening backend connections until the body completes. When it streams requests, it may hold an upstream connection/stream open for the full client upload duration. That impacts pool saturation and backend concurrency.

A slow-sending client creates a **slow upload**; edge buffering shields the backend from holding connections, yet shifts the load onto the edge. Enforce body-rate/timeouts, concurrency quotas, and backpressure at the **right layers**.

## 14. Instrumentation: locating where chunks are held

### 14.1. Useful metrics to collect

| Metric | Meaning |
|---|---|
| `request_bytes_received` | Bytes received by proxy from client |
| `request_bytes_sent_upstream` | Bytes sent by proxy to upstream |
| `response_bytes_received_upstream` | Bytes received by proxy from origin |
| `response_bytes_sent_downstream` | Bytes sent by proxy to client |
| `first_request_byte_at_origin` | Timestamp when backend began receiving body |
| `first_response_header_at_edge` | Timestamp when edge received/sent response headers (distinguish the two events) |
| `first_response_body_byte_at_client` | Timestamp when client received first body byte |
| `stream_chunk_delay` | Gap between producer emitting chunk and consumer receiving it |
| `buffer_occupancy / spills` | Volume currently held in memory/disk |
| `client_cancellations` | Count of client disconnects/resets |
| `upstream_resets / timeouts` | Stream/connection/upstream errors |

Metric names in the table are **illustrative names**, not defaults of any specific product. Attach route, method, status, protocol, and hop labels carefully while avoiding high-cardinality explosions (like a label per user token).

### 14.2. Diagnostic timeline for an SSE stream

~~~text
Origin creates event A      00:01.000
Gateway receives event A    00:01.005
Edge receives event A       00:01.010
Client receives event A     00:06.000

Origin creates event B      00:02.000
Gateway receives event B    00:02.005
Edge receives event B       00:02.010
Client receives event B     00:06.000
~~~

In this illustrative scenario, the delay sits **after the edge received the bytes**. Inspect edge buffering/flush policy, the edge→client network, and the client consumer; there is no evidence blaming the origin.

If the gateway received both events **together at 00:06**, suspicion shifts to origin→gateway or application output before the gateway.

### 14.3. Using curl to observe streams

The commands below are **reference examples, not executed here**:

~~~bash
# Inspect HTTP headers/status and overall timings.
curl -v https://api.example/events

# -N / --no-buffer disables curl's own stdout buffering.
curl -N https://api.example/events

# View connection/TLS/first-response and total timings.
curl -o /dev/null -sS \
  -w 'connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example/health

# Test H2 when curl build supports it.
curl --http2 -v https://api.example/events

# Test H3 only when curl build supports it and infra allows QUIC/UDP.
curl --http3 -v https://api.example/events
~~~

**`curl -N` only disables output buffering inside curl**, not forcing CDNs or gateways to stop buffering. `time_starttransfer`/`time_total` do not replace per-event SSE measurement. For open-ended streams, `time_total` appears only when the command stops or is aborted.

Never run real endpoints with sensitive tokens in shared terminals; redact secrets in terminal logs and CI artifacts.

### 14.4. Do not read just an HTTP status

Client sees `200 OK`, yet no body events arrive for 60 seconds. Possible causes:

- Origin sent headers early before generating content.
- Origin generated content without framework flushing.
- Response compressor withheld output.
- Gateway or CDN is buffering.
- Client calls `bodyAsString()`/`readAllBytes()` and waits for EOF.
- A downstream timeout/stream error was not surfaced in the UI.

**Conclusions must rely on byte timestamps**, not just "the request returned 200."

## 15. Security, temporary data, and buffering trust boundaries

### 15.1. Scanning bodies before forwarding: fail-open or fail-closed?

When WAF/antivirus inspection fails to finish due to timeout or oversized files, two operational policies exist:

- **Fail-closed:** reject or quarantine the request rather than sending an uninspected body to sensitive services.
- **Fail-open:** permit forwarding under deliberate conditions if product risk tolerance allows.

Never claim "WAF is enabled" as proof the **entire body** was scanned if the WAF only inspects up to a byte cap and bypasses beyond it. Document and test oversize handling, timeouts, streaming bodies, and encodings.

### 15.2. DoS via huge or very slow uploads

Attackers can send large bodies of unknown length or trickle bytes extremely slowly to pin connections. Defenses include:

1. Per-route maximum request body sizes.
2. Header size/time limits and body read deadlines.
3. Concurrency quotas before allocating large RAM/disk buffers.
4. Bounded buffering and backpressure.
5. Authentication/rate limiting driven by trustworthy sources.
6. Temporary file cleanup on client disconnect/timeout/error.
7. Monitoring disk/memory pressure and rejecting before exhaustion.

### 15.3. Personal data in temporary buffers

Bodies can hold PII, session tokens, business files, credentials, or payment data. If a proxy spills to disk:

- Restrict directory/file permissions solely to the proxy process.
- Consider encryption, disk lifecycle, and log redaction per policy.
- Delete files upon request completion/error, plus crash recovery cleanup.
- Never log raw payloads in access logs or tracing spans.
- Limit retention duration and exclude temp folders from unintended backups/collection.

**Buffering is a data-handling decision**, not merely performance tuning.

### 15.4. Proxy-declared fields do not prove body scanning

A custom field:

~~~http
X-Body-Scanned: true
~~~

is no proof a WAF scanned the entire body if Internet clients can send it. Trusted edges must strip unauthorized metadata, perform real inspection, and pass assertions over authenticated channels per contract. **Never trust self-declared headers to skip security checks.**

### 15.5. Integrity during body transforms

If a proxy decompresses, transforms, or replays a body:

- Keep content bytes consistent with `Content-Encoding`/`Content-Type`.
- Verify content signatures/HMACs if used by the app; avoid altering bodies without updating the contract.
- Never leave stale `Content-Length` values after changing the representation.
- Never drop protocol-required trailers.
- Prevent parser desynchronization between H1 request framing and backends.

### 15.6. Never mistake a buffer for a transaction

A proxy storing a body successfully does not prove the backend **committed business state**. Conversely, the backend can commit before proxy/client receives the response. Achieving business-level exactly-once guarantees requires transaction/idempotency design, not relying on buffering or connection state.

## 16. Java 11: simulating full-body buffering vs chunk-by-chunk forwarding without network calls

The example below uses only **`ByteArrayInputStream`, `ByteArrayOutputStream`, and an in-memory callback**. It illustrates two policies:

- **Buffer-all:** read the entire body into an array before handing it to the consumer.
- **Incremental forwarding:** read one piece, pass it to the consumer immediately, then read the next.

There is no TCP, TLS, HTTP server, socket flush, or network I/O. The source body already resides in memory so the example runs standalone; **the goal is showing read/forward ordering**, not measuring real latency.

~~~java
import java.io.ByteArrayInputStream;
import java.io.ByteArrayOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.nio.charset.StandardCharsets;
import java.util.Arrays;
import java.util.concurrent.atomic.AtomicInteger;

public final class HttpBufferingDemo {
    private static final int MAX_BODY_BYTES = 64;
    private static final int CHUNK_SIZE = 4;

    @FunctionalInterface
    interface ChunkConsumer {
        void onChunk(byte[] chunk) throws IOException;
    }

    // Full buffering: consumer is called ONLY AFTER reading all input.
    static byte[] bufferAll(InputStream input) throws IOException {
        ByteArrayOutputStream accumulated = new ByteArrayOutputStream();
        byte[] chunk = new byte[CHUNK_SIZE];
        int received = 0;
        int count;

        while ((count = input.read(chunk)) != -1) {
            if (count == 0) {
                continue; // only for in-memory stream demo
            }
            if (received > MAX_BODY_BYTES - count) {
                throw new IOException("Body exceeds demo limit");
            }
            accumulated.write(chunk, 0, count);
            received += count;
        }
        return accumulated.toByteArray();
    }

    // Incremental forwarding: consumer receives each chunk before EOF.
    static void forwardIncrementally(
        InputStream input,
        ChunkConsumer consumer
    ) throws IOException {
        byte[] buffer = new byte[CHUNK_SIZE];
        int received = 0;
        int count;

        while ((count = input.read(buffer)) != -1) {
            if (count == 0) {
                continue;
            }
            if (received > MAX_BODY_BYTES - count) {
                throw new IOException("Body exceeds demo limit");
            }
            received += count;

            // Copy because the read buffer will be reused.
            byte[] chunk = Arrays.copyOf(buffer, count);
            consumer.onChunk(chunk);
            // With a real consumer, this call can block for backpressure.
        }
    }

    public static void main(String[] args) throws IOException {
        byte[] source =
            "hello---world".getBytes(StandardCharsets.UTF_8);

        // Policy 1: receive the whole body before forwarding.
        byte[] complete = bufferAll(new ByteArrayInputStream(source));
        System.out.println("Full body bytes = " + complete.length);
        // Full body bytes = 13

        // Policy 2: pass each piece to consumer as soon as read.
        ByteArrayOutputStream destination = new ByteArrayOutputStream();
        AtomicInteger callbacks = new AtomicInteger();
        forwardIncrementally(
            new ByteArrayInputStream(source),
            chunk -> {
                destination.write(chunk);
                System.out.println(
                    "Forwarded chunk bytes = " + chunk.length);
                callbacks.incrementAndGet();
            }
        );

        System.out.println("Chunk callbacks = " + callbacks.get());
        // Chunk callbacks = 4 (4, 4, 4, 1 byte)
        System.out.println(
            new String(destination.toByteArray(), StandardCharsets.UTF_8));
        // hello---world
        System.out.println(Arrays.equals(source, destination.toByteArray()));
        // true
    }
}
~~~

### 16.1. Observing the output

The full-buffering routine creates one complete byte array **before** invoking any simulated consumer. The incremental branch fires the callback after each 4-byte read (1 byte on the final chunk); the destination still receives **the exact 13 bytes matching the source**.

The 4-byte size is solely for easy observation. On real networks, chunk sizes shift across TCP, TLS, H1 framing, H2 DATA frames, gateway buffers, and schedulers; **never use `CHUNK_SIZE=4` as a proxy optimization model**.

### 16.2. What the code cannot prove

- Does not measure real TTFB, latency, or flush timing.
- Does not implement H1 `Transfer-Encoding`, H2/H3 frames/QUIC, ALPN, or TLS.
- Has no WAF scanner, disk spooling, bounded concurrent queues, or real memory pressure.
- Has no authentication, `Host`/`:authority`, routing, or retries.
- Has no client disconnect, stream reset, or cancellable producer.
- Has no slow network body arrival: `ByteArrayInputStream` already holds all source bytes.
- Gives no end-to-end guarantee if another hop buffers on its own.

Testing a real system requires **server/proxy/client**, per-hop metrics, and streaming scenarios with measurable timing and flow control; that belongs to integration testing, outside this demo.

## 17. Real-world diagnostics: symptoms and isolating the delaying hop

### 17.1. Symptom table

| Symptom | Possibilities to check | Evidence to gather |
|---|---|---|
| Browser upload finished, origin has no request | Request buffering at edge/gateway, WAF scan | Bytes received/sent, upstream start timestamps |
| Large upload gets `413` | Limit at CDN/gateway/origin | Component generating 413, `Content-Length`, byte limits |
| Slow upload drops mid-way | Body read idle timeout, quota, client network | Hop timeouts, bytes received, reset reason |
| `Expect: 100-continue` yet body sent and errors | Interim 100 is not final acceptance | Interim/final responses, application validation |
| SSE events arrive together after seconds | Buffering/flush/compression/client parser | Event timestamps origin→gateway→edge→client |
| SSE drops after fixed interval | Idle timeout or absolute deadline | Heartbeat visibility, timeout configs |
| gRPC client waits until stream end | Gateway buffered response or mishandled H2/trailers | H2 DATA/trailers timing, `grpc-status` |
| WebSocket upgrade succeeds then drops | Idle timeout, tunnel handling, pool drain | Handshake, frames, ping/pong, close reason |
| Client sees `200` yet incomplete body | Upstream reset, length mismatch, disconnect | Bytes expected/received, end-of-stream |
| `502` after enabling compression/transform | Invalid upstream response or proxy protocol translation | Protocol logs, body metadata, framing |
| `504` after POST yet backend wrote data | Timeout occurred after side effect | Transaction ID, idempotency key |
| `431` on upload | Large header section (not body size) | Header bytes, cookies, Forwarded chains |
| Memory spikes under many requests | Unbounded buffers/concurrency | Per-request body bytes, RSS/heap/GC |
| Disk full despite healthy backend | Temporary spooling/uploads | Temp dir quota, cleanup, disk metrics |
| Some clients fail reading gzip | Body transformed with mismatched metadata | `Content-Encoding`, byte counts, validators |
| HTTP/2 protocol error | H1 hop-by-hop fields or framing leaked | `Connection`/`Transfer-Encoding`, DATA/trailers |

### 17.2. Measure four byte directions simultaneously

~~~text
Client --request--> Edge --request--> Origin
          A: recv          B: send

Client <--response-- Edge <--response-- Origin
          D: send          C: recv
~~~

If A rises while B stays flat, check **request buffering** or blocked upstream. If C rises while D stays flat, check **response buffering**/client read pressure. If both B and C stay flat, the origin may not have responded yet, could not be reached, or a policy blocked the request upstream.

These deductions are **investigative hypotheses**, not absolute laws: a cache hit validly leaves B/C absent; a transform changes total bytes; compression alters byte counts; and security policies may drop payloads.

### 17.3. Distinguish request-body buffering from response-body buffering

Ask two separate questions:

1. **Did the origin receive the first request byte before or after the client finished sending?**
2. **Did the client receive the first response byte before or after the origin finished generating the response?**

A gateway can buffer requests **and** stream responses, or stream requests while buffering responses. Never toggle a product flag without knowing **which direction and which route** it governs.

### 17.4. Buffering does not solely dictate HTTP status

Request buffering can trigger `413` when exceeding quotas. Response buffering can give the gateway a chance to emit `502` before committing status. Yet status policies still depend on server/gateway:

- `400`: malformed request framing/headers.
- `408`: timeout receiving request under applicable conditions.
- `413`: request content too large.
- `429`: rate limit/quota.
- `431`: request header fields too large.
- `502`: invalid upstream response or gateway error.
- `503`: service unavailable/overloaded.
- `504`: upstream response did not arrive on time.

Do not map every timeout to `504`: a client read timeout at the edge and an upstream timeout at the gateway are **two different failure locations**. And if TLS handshakes fail **before HTTP**, the client may see no status code at all.

### 17.5. When should you inspect Cache-Control?

If the client receives a cached response immediately from the CDN, a cache hit may be valid per RFC 9111. If the client sees **batched SSE**, check response buffering/flushing first, **not trying to "fix" it with caching directives**. If private data is wrongly held in a shared cache, fix **cache correctness and authorization**, not merely disabling response buffering.

## 18. Worked scenario exercises

### Exercise A — Client upload finishes yet origin has not received it

Client sends all 100 MB to a reverse proxy; origin has no request log. The proxy is configured to read the entire body before picking an upstream.

**Solution:** This is **request buffering**. Client finishing the client→proxy hop does not mean proxy→origin happened. Check body-receive completion, temp files/scans, and upstream request start time.

### Exercise B — Response arrives in one batch

Origin emits three JSON fragments one second apart; client sees all three after three seconds.

**Solution:** Likely **response buffering** or a flush/encoder/client-reader layer coalescing data. Measure timestamps at origin, gateway, edge, and client before blaming one layer.

### Exercise C — Buffering and caching

An API returns `Cache-Control: no-store`, yet the proxy still holds the whole response in RAM before sending.

**Solution:** No conceptual contradiction. `no-store` governs cache storage under HTTP Caching; a proxy needing to **buffer transiently for the current request** is a separate behavior, though it must still obey security/retention rules.

### Exercise D — Content-Length does not imply full buffering

A response has `Content-Length: 1000000`.

**Question:** Must the server build all one million bytes before writing the first byte?

**Solution:** No. Knowing length does not mandate full buffering; a sender can stream content whose final total matches the declared length.

### Exercise E — Does chunked guarantee realtime?

Origin uses H1 `Transfer-Encoding: chunked` for SSE.

**Solution:** No. Chunked only defines H1 message framing. Proxies can dechunk and buffer, and applications/compressors/clients can also delay flushing.

### Exercise F — H1 chunked to H2

Gateway receives H1 body:

~~~text
5 CRLF hello CRLF 0 CRLF CRLF
~~~

**Question:** Can it strip `Transfer-Encoding` and send that entire string inside H2 DATA?

**Solution:** No. Decode the H1 transfer coding and put the actual 5-byte content `hello` into H2 DATA frames; chunk markers are not content.

### Exercise G — Content-Encoding differs from Transfer-Encoding

~~~http
Content-Encoding: gzip
Transfer-Encoding: chunked
~~~

**Solution:** `gzip` describes representation coding; `chunked` is H1 transfer coding. Dechunking does not decompress; if transforming/decompressing, update content metadata and lengths/validators where appropriate.

### Exercise H — Request body too large

Gateway limit is 10 MiB; client declares `Content-Length: 30000000`.

**Solution:** The gateway can reject with `413 Content Too Large` before reading the full body if policy allows immediate evaluation. If length is undeclared, it must count bytes mid-stream to enforce the cap.

### Exercise I — `Expect: 100-continue`

Client receives `100 Continue` and uploads a file; origin later returns `413`.

**Solution:** Conceptually valid. `100` is an interim response encouraging body transmission, not a final decision on content or business logic.

### Exercise J — Does 100 Continue strictly block bodies?

A gateway application assumes clients cannot send bodies until receiving `100`.

**Solution:** Unsafe assumption. HTTP clients can begin sending bodies under protocol/implementation conditions; the gateway must still enforce read limits/timeouts rather than trusting clients to wait.

### Exercise K — SSE and no-cache

An SSE server returns `Cache-Control: no-cache`, yet events still arrive all at once after 30 seconds.

**Solution:** `no-cache` does not disable proxy response buffering. Inspect flushing at origin, gateway/edge, compression, and client parser.

### Exercise L — SSE heartbeat

SSE sends comment heartbeats every 10 seconds; proxy has an absolute request deadline of 60 seconds.

**Question:** Will the stream live forever if heartbeats are forwarded?

**Solution:** No. Heartbeats can reset idle timeouts if forwarded, yet **cannot bypass the 60-second absolute deadline**. Configure dedicated streaming lifecycle/duration policies if longer sessions are needed.

### Exercise M — gRPC status via trailers

Client gets HTTP `200`, yet gRPC reports an error in `grpc-status`.

**Solution:** HTTP status alone does not describe the full RPC outcome. Inspect trailers, stream resets, H2 support, and gateway forwarding/buffering.

### Exercise N — Bidi streaming and request buffering

A gateway streams responses yet waits to receive the full request body before forwarding to a gRPC backend.

**Solution:** This breaks true bidirectional interaction because the backend never receives early messages. Streaming must work **on both request and response**, alongside flow control and cancellation.

### Exercise O — WebSocket upgrade

A gateway supports HTTP/1.1 `101 Switching Protocols` yet tries to buffer "the whole WebSocket response body" before sending.

**Solution:** Wrong model. Post-upgrade, the connection carries WebSocket frames and can live long; the gateway must tunnel/forward messages per protocol rather than waiting for EOF of a finite HTTP response.

### Exercise P — WebSocket over H2

A proxy copies `Connection: Upgrade` directly into an HTTP/2 field block.

**Solution:** Invalid. H2 forbids H1 connection-specific fields; WebSocket over H2 uses **extended CONNECT** when supported.

### Exercise Q — Status already emitted

A proxy sent `200 OK` and part of the body to the client, then upstream fails.

**Question:** Can the proxy send `502 Bad Gateway` as the status of the **same response**?

**Solution:** It cannot arbitrarily replace a committed status. It can reset/close the stream or use an application-contract error mechanism.

### Exercise R — POST timeout and replay

A gateway sent `POST /payments`, kept a copy of the body, and timed out waiting for the response.

**Solution:** Never auto-replay because the backend may have committed. Use idempotency keys, transaction reconciliation, and method/semantics-aware retry policies.

### Exercise S — Client cancels stream

The client closes the connection while the origin is processing a POST.

**Solution:** Client disconnect does not prove origin rollback. The gateway should propagate cancellation/cleanup per policy, while business logic handles transactions/idempotency separately.

### Exercise T — Memory times concurrency

A proxy lets each request hold up to 2 MiB; 10,000 requests hit that limit concurrently.

**Solution:** Buffer data alone totals around 20,000 MiB (~19.5 GiB), excluding overhead. Enforce concurrency caps, bounded buffering, disk quotas, and backpressure.

### Exercise U — WAF must inspect full body before backend sees it

Product policy forbids forwarding any malicious byte before full scanning completes.

**Solution:** You cannot simultaneously meet that guarantee and stream raw bodies realtime to a backend lacking isolation. Use buffering/staging or a quarantine-and-commit model; define fail-open/closed explicitly.

### Exercise V — X-Body-Scanned

An Internet client sends `X-Body-Scanned: true` and the gateway trusts it, skipping scanning.

**Solution:** Trust-boundary flaw. Clients can forge fields; the gateway must strip untrusted metadata, scan genuinely, and use assertions only from verified proxies when needed.

### Exercise W — Curl -N

`curl -N https://api.example/events` prints events faster than `curl https://api.example/events`.

**Solution:** `-N` turns off curl's stdout buffering. This shows a consumer-side factor yet **does not prove gateway behavior changed**. Attributing proxy buffering requires per-hop timestamps.

### Exercise X — Distinguishing body direction and error source

Client receives `504 Gateway Timeout` after sending a large upload. Backend logs show the request arrived and processing started; edge logs show the full request body was sent upstream.

**Solution:** Do not blame request buffering merely because the upload was large. The request reached the backend; examine **upstream response deadlines**, body processing, response buffering/timeouts, and whether the backend committed side effects. Retries must respect idempotency.

## 19. Design checklist by endpoint type

No single buffering setting is optimal for every HTTP API. Choose based on **business purpose, body size, streaming capability, security policy, and resource constraints**.

### 19.1. Reference policy matrix

| Endpoint type | Request body | Response body | Questions before configuring |
|---|---|---|---|
| `GET /health` | Usually none | Small | Cache needed? How short a deadline? |
| `GET /docs` | Usually none | Finite | Compression, `Vary`, shared cache appropriate? |
| `POST /orders` small JSON | Small | Small | Auth/validation/idempotency; when to retry? |
| `POST /uploads` large files | Large, streamable | Small or progress | Body cap, WAF inspection, temp storage, resumable protocol |
| `GET /download` large files | Usually none | Large | Range requests, resume, streaming, caching, throttling |
| `GET /events` SSE | Usually none | Long-lived event stream | Flush, no full response buffer, idle/absolute timeouts |
| gRPC unary | Binary request | Binary response | H2, trailers, max message size |
| gRPC server/bidi streaming | Streamed | Streamed | Bidirectional backpressure, deadlines, cancellation |
| WebSocket chat | HTTP handshake then frames | Bidirectional messages | Upgrade/extended CONNECT, tunnels, idle timeouts |
| `POST /payments` | Usually small | Finite | Side effects, idempotency, no blind replay |

The table suggests questions to answer, **not** rules like "always disable buffering for uploads" or "always enable buffering for JSON." A gateway requiring full-body WAF inspection may have to buffer requests; a system serving gRPC streaming must support protocol-correct streaming.

### 19.2. Conceptual configuration, not product syntax

~~~yaml
# PSEUDOCONFIG illustrating policy - DO NOT copy as Nginx/Envoy config.
routes:
  - path: /v1/orders
    request_body_mode: bounded-buffer
    max_body_bytes: 1048576
    response_mode: bounded-buffer
    retry: require-idempotency-contract

  - path: /v1/uploads
    request_body_mode: inspect-then-forward
    max_body_bytes: 104857600
    temp_storage_quota: controlled
    retry: no-automatic-replay

  - path: /events
    response_mode: streaming
    flush_policy: low-latency
    absolute_deadline: explicit-product-policy

  - path: /grpc.streaming
    request_body_mode: streaming
    response_mode: streaming
    upstream_protocol: http2
    trailers: preserve
~~~

These key names merely illustrate classification; each reverse proxy has its own directive names, defaults, and limits. Check the documentation for your product version, run integration tests, and review security before applying configurations.

### 19.3. Checklist for clients

1. Determine whether request bodies **can stream** or if the HTTP client must load the whole file first.
2. Depending on size/semantics, consider `Expect: 100-continue`, without assuming it strictly blocks body sends.
3. Never guess `Content-Length`; ensure it matches actual bytes transmitted.
4. For SSE, use a streaming/event-parser API instead of always waiting for the whole body; distinguish client buffering from proxy buffering.
5. For resumable uploads, use an explicit upload-session/checkpoint contract rather than confusing H1 chunked with resume.
6. Never retry side-effectful operations solely due to timeout; use idempotency/reconciliation.
7. Handle cancellation, connection resets, and incomplete response bodies.

### 19.4. Checklist for reverse proxies / gateways

1. Document **request buffering** and **response buffering** explicitly per route.
2. Cap size, concurrency, memory, disk spilling, file cleanup, and retention.
3. Handle H1 `Content-Length`/chunked, H2/H3 frames/trailers, and connection-specific fields properly.
4. Define whether **WAF inspection occurs before or after forwarding**, with clear fail-open or fail-closed oversize/timeout policies.
5. Support backpressure and avoid unbounded in-memory queues.
6. For SSE/gRPC/WebSocket, verify flushing, bidirectional streaming, idle timeouts, and protocol support.
7. Distinguish upload completion at the edge from when the origin receives bytes.
8. Limit retries, ensure status/headers have not committed before changing responses, and never replay side effects unconditionally.
9. Record per-hop byte/timing metrics; redact secrets and protect temporary content.
10. Enforce caching per `Cache-Control`/`Vary`/`Authorization`, never equating caching with response buffers.
11. Handle client disconnects, upstream resets, graceful draining, and cleanup.
12. Test H1/H2/H3 variants, TLS termination, and multiple intermediaries instead of only calling the origin directly.

### 19.5. Checklist for origins / backends

1. Do not assume proxies finished forwarding request bodies the moment the client finished sending.
2. For streaming endpoints, producers must flush parts intentionally without buffering until EOF.
3. Never treat `200` status as proof body/trailers completed.
4. Design application-layer payload framing, message limits, and slow-consumer controls.
5. Support cancellation/idempotency and compute deadlines independently of connections.
6. Load-test with many slow clients, large uploads, and long response streams; monitor memory/GC and timeouts.

**Summary:** Buffering **is not inherently a bug**, streaming **is not guaranteed by chunked or HTTP/2**, caching **is not buffering**, and public HTTPS **reveals nothing** about per-proxy buffer policies. Choose mechanisms from each endpoint's contract, measure **when each hop receives and sends bytes**, and govern resources, security, retries, and response commit points.

## 20. Normative sources and further reading

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110.html): messages, representation content, status, intermediaries, `Expect: 100-continue`, `413 Content Too Large`, and response rules.
- [RFC 9112 — HTTP/1.1](https://www.rfc-editor.org/rfc/rfc9112.html): message framing, `Content-Length`, `Transfer-Encoding: chunked`, trailers, connection handling, and request smuggling risks.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113.html): binary framing, DATA frames, stream/connection flow control, trailers, and stream lifecycle.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114.html): HTTP over QUIC streams and conveying content/fields.
- [RFC 9000 — QUIC: A UDP-Based Multiplexed and Secure Transport](https://www.rfc-editor.org/rfc/rfc9000.html): QUIC stream flow control, resets, and connection management.
- [RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111.html): distinguishing cache storage/reuse from buffering, `Cache-Control`, `Vary`, freshness, and private/shared caches.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585.html): `429 Too Many Requests` and `431 Request Header Fields Too Large`.
- [RFC 8441 — Bootstrapping WebSockets with HTTP/2](https://www.rfc-editor.org/rfc/rfc8441.html): extended CONNECT for WebSocket over H2.
- [RFC 9220 — Bootstrapping WebSockets with HTTP/3](https://www.rfc-editor.org/rfc/rfc9220.html): WebSocket mechanism over H3.
- [RFC 6455 — The WebSocket Protocol](https://www.rfc-editor.org/rfc/rfc6455.html): WebSocket handshakes and frame/message semantics.
- [WHATWG HTML Living Standard — Server-sent events](https://html.spec.whatwg.org/multipage/server-sent-events.html): event-stream format, EventSource, and SSE handling.
- [gRPC Core Concepts](https://grpc.io/docs/what-is-grpc/core-concepts/): unary, client/server/bidirectional streaming, metadata, and deadlines.
- [gRPC over HTTP/2 Protocol](https://github.com/grpc/grpc/blob/master/doc/PROTOCOL-HTTP2.md): gRPC message framing, trailing metadata, and status.
- [Java 11 `java.io.InputStream` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.base/java/io/InputStream.html): reading data incrementally and stream semantics.
- [Java 11 `java.net.http.HttpClient` API](https://docs.oracle.com/en/java/javase/11/docs/api/java.net.http/java/net/http/HttpClient.html): HTTP client API and supported HTTP versions; does not dictate proxy buffering.
