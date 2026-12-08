# Distinguishing HTTP/2 from HTTP/3 Over QUIC

## 1. Same HTTP Semantics, Different Transport Foundations

Both HTTP/2 and HTTP/3 are designed to transmit HTTP messages—such as `GET`, `POST`, status codes, headers, and bodies—more efficiently than the traditional HTTP/1.1 model. However, they differ by far more than just a version number.

**HTTP/2 uses a single TCP connection** to carry HTTP streams packaged into frames. When running over HTTPS, TLS sits between HTTP/2 and TCP. **HTTP/3 runs on QUIC**, a transport layered over UDP that provides streams, TLS 1.3-based encryption, flow control, acknowledgments, and retransmission inside QUIC itself.

~~~text
            HTTP/2                              HTTP/3
  +---------------------------+      +---------------------------+
  | HTTP methods, status, ... |      | HTTP methods, status, ... |
  +---------------------------+      +---------------------------+
  | HTTP/2: frames, streams   |      | HTTP/3: frames, streams   |
  | HPACK headers             |      | QPACK headers             |
  +---------------------------+      +---------------------------+
  | TLS (typically HTTPS)     |      | QUIC streams + TLS 1.3    |
  +---------------------------+      | Loss recovery, congestion |
  | TCP byte stream           |      | Connection IDs            |
  +---------------------------+      +---------------------------+
  | IP                        |      | UDP                       |
  +---------------------------+      +---------------------------+
                                      | IP                       |
                                      +--------------------------+
~~~

In the **HTTP/2 and Extensions** chapter of module **RUNTIME_NETWORK_ENGINE_NETTY**, this distinction ties directly into `EventLoop`, `ChannelPipeline`, TCP/UDP sockets, TLS, codecs, stream lifecycle, `ByteBuf` reference counting, backpressure, and asynchronous testing.

**Lesson objective:** understand why HTTP/3 is built on QUIC, when it reduces packet-loss impact, what remains unchanged from HTTP/2, and how to select/configure Netty pipelines without mixing codecs between the two protocols.

## 2. Quick Comparison Table

| Aspect | HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Protocol standard | RFC 9113 | RFC 9114 |
| Transport | TCP | QUIC over UDP (QUIC v1: RFC 9000) |
| Encryption | Typically TLS 1.2+ via HTTPS; h2c can be cleartext in supported contexts | QUIC integrates TLS 1.3 to protect the connection |
| Multiplexing | Multiple HTTP streams within one TCP connection | Multiple HTTP streams over QUIC streams |
| Packet loss | Missing TCP byte blocks delivering subsequent bytes to **every** HTTP stream on that connection | Per-QUIC-stream retransmission/ordering, reducing cross-stream transport blocking |
| Header compression | HPACK | QPACK |
| HTTP data units | HEADERS, DATA, and other HTTP/2 frames | HTTP/3 HEADERS, DATA on QUIC streams; separate control streams |
| Flow control | HTTP/2 stream-level and connection-level windows | QUIC stream-level and connection-level flow control |
| Congestion control | TCP | QUIC |
| Connections and network mobility | Bound to TCP 4-tuple; path changes typically need a new connection | Connection IDs support connection migration when conditions and policy permit |
| Handshake | TCP handshake then TLS handshake (optimizable via resumption) | Combined QUIC/TLS 1.3 transport + security setup; conditional 0-RTT |
| TLS version identification | ALPN `h2` | ALPN `h3` |
| Standard HTTPS port | TCP/443 | UDP/443 |
| Netty implementation | HTTP/2 codecs and stream frame handlers | Separate QUIC/HTTP3 stack; never reuse `Http2FrameCodec` on UDP |
| Fallback | Can step down from HTTP/3 to h2/h1 when client supports | Needs discovery and fallback because UDP/QUIC can be blocked |

The table outlines general architecture, not asserting every client/server supports identical features. HTTP/2 does not universally mandate TLS in all environments, though on public browsers it is nearly always deployed as HTTPS; HTTP/3 cannot simply strip TLS out of QUIC to get "cleartext h3."

## 3. What Stays the Same When Moving from HTTP/2 to HTTP/3?

HTTP remains the application layer: users still call the same URLs and rely on the same methods/statuses, caching semantics, content negotiation, and many header rules.

Business semantics example:

~~~http
GET /v1/products/42 HTTP/1.1
Host: api.example.test
Accept: application/json

~~~

In HTTP/2 and HTTP/3, the request can be represented via pseudo-headers:

~~~text
:method     GET
:scheme     https
:authority  api.example.test
:path       /v1/products/42
accept      application/json
~~~

The response still carries status code and headers:

~~~text
:status       200
content-type  application/json
content-length  16

{"id":42,"ok":1}
~~~

**Pseudo-headers are not HTTP/1.1 wire text lines.** They are special header fields in HTTP/2/3 representations. Field names in HTTP/2/3 use lowercase per protocol rules; do not arbitrarily send HTTP/1.1 connection-specific headers such as `Connection: keep-alive`.

### Content-Length and Framing Must Still Be Exact

`Content-Length` still states the **byte count of the HTTP message content** where permitted, not Java character count and not QUIC packet size. For example, the JSON above is 16 UTF-8 bytes. When declared on a normal body-bearing message, that length must match actual payload bytes; cases like HEAD and certain status codes have specific rules.

HTTP/2 and HTTP/3 **do not use `Transfer-Encoding: chunked` to delimit bodies** like HTTP/1.1. HTTP/2 uses DATA frames and the stream end flag; HTTP/3 uses DATA frames on a QUIC request stream and QUIC stream termination. Never blindly copy `Transfer-Encoding: chunked` from HTTP/1.1 to HTTP/2/3.

### Do Not "Redesign the REST API" Just Because the Protocol Changed

Application handlers still require:

- Authentication, authorization, and schema validation.
- Body/header size bounds.
- Request timeouts and cancellation.
- Idempotency for retries.
- Response status and error mapping.
- `ByteBuf` ownership control when retaining payloads across callbacks.
- Metrics, tracing, and overload protection.

HTTP/3 improves parts of transport delivery; it **does not** automatically fix business bugs, database bottlenecks, poor API design, or client retries causing duplicate side effects.

## 4. Multiplexing: What Did HTTP/2 Solve?

HTTP/1.1 often needed multiple TCP connections to mitigate sequential request queuing. HTTP/2 lets multiple HTTP streams coexist within one connection using frames carrying stream identifiers:

~~~text
                 ONE TCP CONNECTION
                          |
               HTTP/2 framed data
             +------------+------------+
             |            |            |
           Stream 1     Stream 3     Stream 5
          GET /users   GET /items   POST /events
             |            |            |
          HEADERS       HEADERS       HEADERS
            DATA          DATA          DATA
             +------------+------------+
                          |
                  Same TCP byte stream
~~~

The HTTP/2 layer can interleave DATA frames belonging to different streams. Thus you do not have to wait for the first request's entire response to finish before sending frames for the next request, utilizing a single connection better.

However, **HTTP/2 multiplexing does not turn TCP into multiple independent byte streams**. The transport must still deliver bytes to the application in strict byte order across the entire TCP connection.

### Why Is This the Starting Point for HTTP/3?

When HTTP/2 carries streams A, B, and C, a lost TCP segment might hold bytes belonging to A. TCP must preserve byte order for **the entire connection** before passing later bytes up to the application, even if subsequent bytes belong to B or C and have already arrived.

This phenomenon is **transport-level head-of-line blocking** (HoL blocking).

## 5. Head-of-Line Blocking: The Most Important Difference

Suppose HTTP/2 multiplexes three HTTP streams onto one TCP connection:

~~~text
HTTP/2 over TCP:

Wire order:
  [A1][B1][A2][C1][B2][C2]
            X
         A2 lost

Receiver:
  has A1, B1, C1, B2, C2 across packets
  yet TCP cannot deliver bytes AFTER A2 to the HTTP decoder
         |
         v
  Streams B/C may also stall at the transport layer

Once A2 is successfully retransmitted:
  TCP resumes delivering the contiguous byte stream
~~~

HTTP/3 replaces a single shared TCP byte stream with multiple QUIC streams that manage ordering and retransmission per stream:

~~~text
HTTP/3 over QUIC:

QUIC Stream A: [A1] -- [A2 lost] -- [A3]
QUIC Stream B: [B1] -- [B2] -------> app processes B
QUIC Stream C: [C1] -- [C2] -------> app processes C

Packet loss in A:
  A waits for its missing piece to restore A's own order
  B, C can continue receiving their complete data
~~~

**Key point:** this reduces blocking **at the transport layer**, rather than eliminating every kind of HoL blocking.

### HTTP/3 Can Still Slow Down on Packet Loss

Both HTTP/2 and HTTP/3 still share the underlying network path and congestion control. Under packet loss:

- QUIC may reduce sending rates due to congestion control.
- Connection bandwidth is shared across streams.
- Requests with application-layer dependencies still wait on each other.
- Header compression with QPACK can introduce stream blocking when dynamic table updates are missing.
- Server CPU, database, disk, or queues can still bottleneck.

Hence the claim **"HTTP/3 never suffers head-of-line blocking"** is false. More accurately: HTTP/3/QUIC **avoids TCP-level HoL blocking across independent QUIC streams**.

### When Does This Difference Help?

Mobile networks with varying quality, jitter, or packet loss often benefit. Yet HTTP/3 is not automatically faster than HTTP/2 in every scenario: TLS setup, server implementation, network path, congestion algorithms, packet processing, and UDP policies can all shift the outcome.

## 6. What Is QUIC and What Is It Not?

QUIC is a transport protocol running over UDP. QUIC is not merely "HTTP/2 stripped of TCP and dropped onto UDP." It provides mechanisms raw UDP lacks:

| QUIC provides | Effect |
| --- | --- |
| Connection establishment | Sets up a session between two endpoints |
| QUIC streams | Independent ordered byte streams at the transport layer |
| ACK / loss detection | Tracks received data and retransmits when needed |
| Congestion control | Paces transmission to match network conditions |
| Stream/connection flow control | Limits how much data a peer can send before the receiver consumes |
| TLS 1.3 integration | Encrypts, authenticates keys, and protects most of the connection |
| Connection ID | Decouples connection identity from network addresses under protocol rules |
| Path validation | Verifies reachability when the network path changes |
| Connection-level close | Controlled termination of the transport session |

UDP itself provides no delivery, ordering, or retransmission guarantees. QUIC implements the required reliability mechanisms above UDP.

### How Does HTTP/3 Use QUIC?

HTTP/3 maps each HTTP request/response exchange onto a **bidirectional QUIC stream**. Alongside request streams, HTTP/3 uses **unidirectional streams** for control and QPACK encoder/decoder traffic.

~~~text
UDP socket
  |
  v
QUIC connection
  |
  +-- Bidirectional stream #0    HTTP request/response A
  +-- Bidirectional stream #4    HTTP request/response B
  +-- Bidirectional stream #8    HTTP request/response C
  |
  +-- Unidirectional control     HTTP/3 SETTINGS, GOAWAY...
  +-- QPACK encoder stream       Dynamic table updates
  +-- QPACK decoder stream       Feedback/ack
~~~

Stream ID numbers in the diagram illustrate valid client-initiated bidirectional QUIC stream IDs; actual assignment is handled by the QUIC implementation. Do not assume HTTP/2 stream IDs share the same semantics or ID space as QUIC.

**HTTP/3 frames** like HEADERS/DATA are payloads carried inside QUIC streams. **QUIC packets/frames** handle transport, ACKs, stream data, and loss recovery. These two framing layers are distinct.

## 7. TLS: h2 Over TCP Differs from h3 Over QUIC

Two typical HTTPS stacks:

~~~text
HTTPS + HTTP/2:
 TCP connect
    -> TLS handshake with ALPN "h2"
       -> HTTP/2 connection preface / SETTINGS
          -> HTTP/2 frames and requests

HTTPS + HTTP/3:
 UDP + QUIC Initial
    -> TLS 1.3 handshake integrated into QUIC
       -> ALPN "h3"
          -> HTTP/3 control streams / SETTINGS
             -> HTTP/3 request streams
~~~

### Does HTTP/2 Mandate TLS?

HTTP/2 itself has a cleartext mode in certain contexts (commonly called `h2c`), using prior knowledge or appropriate upgrades. However, browsers and almost all public Internet services deploy HTTP/2 over HTTPS. Do not equate "HTTP/2 = TLS 1.3 exclusively."

### Can HTTP/3 Run Directly Over TCP?

No. HTTP/3 is specified over **QUIC**; QUIC v1 uses UDP with integrated TLS 1.3. Merely changing ALPN on a TCP connection using `Http2FrameCodec` does not produce HTTP/3.

### What Is ALPN?

**Application-Layer Protocol Negotiation** lets two TLS peers agree on the application protocol, such as:

| ALPN | Meaning |
| --- | --- |
| `http/1.1` | HTTP/1.1 over TLS |
| `h2` | HTTP/2 over TLS/TCP |
| `h3` | HTTP/3 over QUIC/TLS |

ALPN helps select the right pipeline. **HTTP/3 uses a TLS handshake integrated with QUIC**, not a TCP-style Netty `SslHandler` bolted onto UDP alongside `HttpClientCodec`.

## 8. Discovery: How Do Browsers/Clients Learn a Server Supports HTTP/3?

A client can reach an origin over HTTPS/TCP HTTP/2 and discover that the origin offers HTTP/3 via an alternative-service advertisement, such as:

~~~http
HTTP/2 200
alt-svc: h3=":443"; ma=3600

~~~

`Alt-Svc` advertises an alternative service supporting ALPN `h3` on port 443, valid for a max-age of 3,600 seconds in this example. The client **may** attempt QUIC/UDP and, if successful, shift subsequent requests to HTTP/3.

Another discovery option is **DNS HTTPS/SVCB resource records** carrying service hints and supported ALPNs when supported by client/resolver. These mechanisms complement each other and no single header is universally mandatory.

### Alt-Svc Does Not Grant Permission to Bypass Origin Security

Clients must apply alternative-service security rules:

- Verify origin identity via valid TLS/certificates.
- Never turn an alternative endpoint into a bypass for authorization or hostname verification.
- Cache alternative services per origin/policy with expiration.
- Handle unreachable endpoints, UDP failures, or timeouts.
- Be ready to fall back to HTTP/2 or HTTP/1.1 per negotiation and configuration.

**Seeing `Alt-Svc` does not guarantee the client uses HTTP/3.** The client might lack QUIC support, face blocked UDP, be restricted by proxy policies, or stick with HTTP/2 based on heuristics.

### Fallback When UDP Fails

~~~text
Client wants HTTPS API
         |
         v
Has h3 info and client supports it?
         |
        Yes
         |
         v
Try QUIC/UDP -> TLS/ALPN h3?
         |
      +--+------------------+
      |                     |
   Success               Failed / unavailable
      |                     |
      v                     v
  HTTP/3 request      Fallback TCP/TLS
                       ALPN h2 / http/1.1
                             |
                             v
                       HTTP/2 or HTTP/1.1
~~~

Parallel racing, caching, retries, and timeout behavior depend on the HTTP client implementation. Never write a client that blindly retries across transports when a request has side effects.

## 9. HPACK and QPACK: Why Did Header Compression Have to Change?

HTTP/2 uses **HPACK** (RFC 7541) to compress header fields. HPACK uses a static table and dynamic table to avoid resending identical headers across requests/responses.

~~~text
HTTP/2 HPACK:
  Stream A HEADERS -> dynamic table update
  Stream B HEADERS -> references dynamic table
  Stream C HEADERS -> references dynamic table
                  |
              Same TCP ordering
~~~

Moving to independent QUIC streams, HPACK's strict delivery-ordering assumptions no longer hold: a header block on stream B could arrive before the table update sent on stream A.

HTTP/3 uses **QPACK** (RFC 9204), designed to compress headers over QUIC while limiting unnecessary cross-stream blocking:

- QPACK has a static table and a dynamic table.
- Dynamic table updates travel on a dedicated QPACK encoder stream.
- The decoder sends feedback/acks on a QPACK decoder stream.
- Header blocks can reference known entries or entries expected to arrive soon.
- If the decoder lacks a required entry yet, that stream **can block**; the number of blocked streams must be bounded per config/protocol.

| Aspect | HPACK in HTTP/2 | QPACK in HTTP/3 |
| --- | --- | --- |
| Dynamic table update channel | Embedded inline in ordered HTTP/2 header block stream | Dedicated encoder/decoder streams |
| Dependency across header blocks | Relies on HTTP/2/TCP ordering | Must tolerate QUIC streams arriving out of order |
| Stream blocking | Affected by transport/TCP ordering | Can block on missing dynamic entries; explicitly bounded |
| Goal | Reduce repeated header bandwidth | Reduce bandwidth cleanly across multi-stream QUIC |

**Do not conclude "HTTP/3 has zero head-of-line blocking in header compression."** QPACK reduces coupling yet still requires bounded blocked-stream limits and error handling.

### Security Notes on Header Compression

Headers like Authorization or Cookie hold sensitive data. Never log them while debugging QPACK/HPACK, never share compression contexts casually across distinct security boundaries, and configure proper header-list and dynamic-table bounds to prevent excessive memory use.

## 10. Frames: Two Incompatible Wire Protocols

Sharing HTTP request concepts does not make HTTP/2 and HTTP/3 frames interchangeable.

### HTTP/2

HTTP/2 defines a frame header over a **TCP byte stream**, including length/type/flags/stream identifier. Important frame types:

| HTTP/2 frame | Role |
| --- | --- |
| HEADERS | Carries an initial or continuing header block per HTTP/2 rules |
| DATA | Carries a chunk of message body |
| SETTINGS | Negotiates connection parameters |
| WINDOW_UPDATE | Updates HTTP/2 flow-control windows |
| RST_STREAM | Resets one stream |
| GOAWAY | Signals stopping new streams |
| PING | Connection probe |
| CONTINUATION | Continues a header block when needed |

An HTTP/2 connection mixes connection-wide control frames with stream-specific frames.

### HTTP/3

HTTP/3 HEADERS and DATA are HTTP frames placed **inside QUIC streams**. Control frames like SETTINGS/GOAWAY travel on the HTTP/3 control stream. ACKs, retransmissions, congestion control, max-data, stream resets, and transport pings are handled by **QUIC**.

~~~text
HTTP/3 application:
  [HEADERS][DATA][DATA] -> QUIC request stream
                            |
                            v
QUIC STREAM frames in QUIC packets
  ACK / RESET_STREAM / STOP_SENDING / MAX_DATA...
                            |
                            v
                         UDP datagrams
~~~

Key differences to remember:

- HTTP/3 uses neither HTTP/2's frame header nor its stream identifier encoding.
- HTTP/3 has no HTTP/2 `WINDOW_UPDATE` at the HTTP layer; QUIC handles flow control.
- HTTP/3 does not use HTTP/2's `RST_STREAM` frame; cancellation relies on QUIC stream reset/stop mechanisms.
- Never feed HTTP/3 UDP bytes into `Http2FrameCodec` or `HttpServerCodec` expecting handlers to parse them.

### Is HttpObject the Same?

Netty provides adapters converting HTTP/2 stream frames into `HttpObject`-style abstractions for familiar business handlers. That is purely **post-decode API adaptation**, not proof that HTTP/3 shares a wire format with HTTP/2 or HTTP/1.1.

To share one business layer between HTTP/2 and HTTP/3, translate both into a **shared business DTO** after each protocol-specific codec, instead of forcing every transport through `HttpServerCodec`.

## 11. Flow Control and Backpressure: Not Exclusive to HTTP/3

Both HTTP/2 and HTTP/3 implement flow control so a receiver can prevent a peer from sending more data than it can consume.

### HTTP/2 Flow Control

HTTP/2 maintains windows at two levels:

- Stream-level flow control: a stream cannot send beyond its unreplenished quota.
- Connection-level flow control: total DATA on the connection stays within the shared quota.

Window updates are HTTP/2 frames, and the application must consume/forward data so the stack can grant more capacity per implementation policy.

~~~text
H2:
Stream A WINDOW=64 KiB --+
Stream B WINDOW=64 KiB --+--> Finite Connection WINDOW
Stream C WINDOW=64 KiB --+
~~~

### HTTP/3 / QUIC Flow Control

QUIC enforces stream and connection limits via transport parameters/frames such as `MAX_STREAM_DATA`/`MAX_DATA`. When an app reads slowly:

- Individual streams hit capacity caps.
- Connection-level max data can also bottleneck.
- Congestion control further limits bytes in flight on the wire.

~~~text
H3:
QUIC stream A --> MAX_STREAM_DATA A --+
QUIC stream B --> MAX_STREAM_DATA B --+--> MAX_DATA connection
QUIC stream C --> MAX_STREAM_DATA C --+
                                            |
                                       Congestion control
~~~

### Do Not Assume HTTP/3 Solves Application Backpressure

QUIC mitigates TCP-level HoL between streams, yet does not make memory infinite. If an application fails to consume a large body or bound a worker queue, it can still accumulate:

- Pending response/request objects.
- Decoded but unprocessed buffers.
- Retained `ByteBuf`s in queues.
- Response bytes awaiting write.
- Memory for header compression state.

In Netty, `Channel.isWritable()` and high/low watermarks must be understood per **specific Channel/transport type**. Never assume a QUIC stream channel and a TCP `SocketChannel` share identical watermark semantics or flow-control APIs. Enforce per-stream byte quotas, per-connection quotas, deadlines, and bounded queues at the application layer.

### Never Block the EventLoop Waiting for a Window

Never write a loop like:

~~~java
// Wrong: blocks I/O EventLoop waiting for network state to change.
while (!channel.isWritable()) {
    Thread.sleep(1);
}
~~~

Use callbacks/write futures, `channelWritabilityChanged` where supported, and your transport's producer-resume hooks. Enforce hard caps on in-flight requests and worker queues independently of transport flow control.

## 12. Connection and Stream Lifecycle: GOAWAY, Reset, Shutdown

An HTTP connection typically carries many concurrent streams. Closing one stream differs from closing the entire connection.

| Action | HTTP/2 | HTTP/3 |
| --- | --- | --- |
| Cancel a single request/stream | `RST_STREAM` per HTTP/2 rules | QUIC `RESET_STREAM` / `STOP_SENDING` per HTTP/3/QUIC semantics |
| Stop accepting new streams gracefully | HTTP/2 `GOAWAY` | HTTP/3 `GOAWAY` on control stream |
| Tear down whole connection | HTTP/2/TCP/TLS close per policy | QUIC connection close |
| Flow-control updates | HTTP/2 `WINDOW_UPDATE` | QUIC transport frames/limits |
| Retaining in-flight messages | App must retain/clean references | App must still retain/clean references |

### Never Treat Stream Reset as Business Rollback

If a client cancels a stream after the server receives a POST:

- The server may already have read the full body.
- Backend tasks may already have been dispatched.
- Database transactions may already have committed.
- The response may simply be discarded after side effects occurred.

Thus stream reset/cancel, whether on H2 or H3, never replaces idempotency keys, request deadlines, and deduplication policies.

### Graceful Shutdown

A server typically needs to:

1. Stop accepting/creating new connections.
2. Announce draining via an appropriate GOAWAY.
3. Reject new streams beyond the announced boundary.
4. Wait for active streams within a finite deadline.
5. Fail/cancel leftovers per policy.
6. Close the transport, then shut down executors.

Exact GOAWAY identifiers, repetition rules, and stream semantics **differ between HTTP/2 and HTTP/3**. Do not copy HTTP/2 GOAWAY control code verbatim into HTTP/3.

## 13. QUIC Connection Migration and Real-World Conditions

A TCP connection is identified by the 4-tuple of local/remote IP and port. When a client switches from Wi-Fi to cellular or NAT mappings shift, a TCP connection normally cannot continue on the new 4-tuple.

QUIC uses **Connection IDs** to support continuing the same logical connection across network path changes:

~~~text
          Client                         Server
          Wi-Fi path ------- QUIC CID -----|
                 |
          switches to cellular
                 |
          Mobile path ------ QUIC CID -----|
                            + path validation
                            + policy checks
~~~

Nevertheless, **not every HTTP/3 connection migrates seamlessly**:

- The QUIC transport must implement connection migration and path validation.
- Connection IDs must be designed accordingly; zero-length CIDs have limitations.
- Servers/load balancers must route CIDs and connection state consistently.
- UDP can be blocked or NATs can behave unpredictably.
- Security policies may restrict migration.
- Application deadlines and backend sessions can still expire.

**Migration differs from reconnect.** Successful migration preserves the QUIC connection/streams; reconnecting opens a fresh connection and requires resolving the status of any unanswered requests.

### Session and Authorization Responsibility

Even after successful connection migration, application sessions must still validate authorization and expiry independently. A change in client IP should neither automatically force a fresh login nor serve as proof of identity on its own. Conversely, keying sessions strictly to client IP breaks legitimate mobile migration.

## 14. 0-RTT: Fast Startup Benefit and Replay Risk

HTTP/3/QUIC can leverage **TLS 1.3 early data (0-RTT)** on eligible reconnects. The client uses cached session state to send application data earlier, before the new handshake finishes completely.

~~~text
Initial visit:
Client -> QUIC/TLS handshake -> Server
                       |
                session established
                       |
                    HTTP/3

Eligible reconnect:
Client -- early data / 0-RTT --> Server
       -- QUIC/TLS handshake -> ...
~~~

Key conditions:

- Not every connection is eligible for 0-RTT.
- Resumption support and explicit client/server policies are required.
- Servers may reject early data; clients must handle retries with proper semantics.
- Early data carries **replay risk**; never send non-idempotent side-effecting operations carelessly.

Example:

| Request | Send via 0-RTT? |
| --- | --- |
| Read-only GET with no side effects, per policy | Can be considered |
| POST creating an order without idempotency key | Should not |
| POST payment | Only with explicit replay/idempotency protection and strict policy |
| Login / credential-changing operations | Requires dedicated security review; typically disallowed early |

**0-RTT does not mean zero latency.** It optimizes when data can first be transmitted on a reconnect; network propagation, server validation, and application processing still take time.

### Why Not Compare 0-RTT Only Against TCP Fast Open?

HTTP/2/TCP has optimizations such as TLS 1.3 resumption and, in some environments, TCP Fast Open. Still, you cannot universally claim H2/TCP always takes two RTTs while H3/QUIC takes 0 RTT; actual numbers depend on negotiation, resumption, caches, networks, and deployment topology.

## 15. Performance: Measure More Than Page Load Time

Comparing H2 and H3 requires specific workloads and network conditions.

| Metric | What to understand |
| --- | --- |
| Time to first byte (TTFB) | Includes handshake, queuing, and backend time |
| End-to-end latency p50/p95/p99 | Evaluates tail latency, not just averages |
| Connection establishment time | QUIC/TLS vs TCP/TLS, resumption, and 0-RTT |
| Packet loss / reordering | Evaluates transport HoL and loss recovery |
| Throughput | Congestion/flow control and server capacity |
| CPU per request | QUIC packet processing, TLS, HPACK/QPACK |
| Open connections/streams | Multiplexing degree and resource pressure |
| Memory per connection | HTTP buffers, QUIC state, flow-control windows |
| Fallback rate | How often h3 fails and drops back to h2 |
| Connection migrations | Success/failure rates when changing paths |
| UDP blocked/timeout cases | How network policies affect h3 |
| Error rate/request retry count | Whether errors or duplicate side effects rise |

Test at minimum under: clean low-RTT networks, high RTT, packet loss, reordering, high stream concurrency, large bodies, slow-reading clients, overloaded servers, and network path switches.

### Avoiding Flawed Benchmarks

- Never compare a warm H2 connection against a cold H3 handshake and declare one "slower."
- Never measure one tiny request and assume HTTP/3 is always faster across hundreds of concurrent streams.
- Never run `curl --http3` without verifying it actually negotiated `h3`.
- Never count fallback completions as "h3 success."
- Never ignore UDP/CPU ingress costs, proxies/load balancers, or QUIC idle timeouts.
- Never ignore HTTP caching, TLS resumption, or backend variance.

When benchmarking, record the actual negotiated transport, ALPN, connection counts, network profile, and HTTP client/server build/config.

## 16. Netty: Differences Must Show at Transport and Pipeline Layers

In Netty 4.x, HTTP/2 typically uses components from `io.netty.handler.codec.http2`, such as:

| Netty component | Role |
| --- | --- |
| `Http2FrameCodec` / `Http2FrameCodecBuilder` | Connection-level HTTP/2 framing and state |
| `Http2MultiplexHandler` | Creates/manages child channels for HTTP/2 streams |
| `Http2StreamFrameToHttpObjectCodec` | Bridges stream frames ↔ familiar HttpObject types |
| `HttpObjectAggregator` | Buffers small HTTP request/response bodies after adapter |
| `ApplicationProtocolNegotiationHandler` | Chooses pipeline after TLS/ALPN |
| `SslHandler` | TLS over TCP, before HTTP/2 codec |
| `EmbeddedChannel` | In-memory unit testing of handlers/codecs |

H2 server diagram:

~~~text
TCP SocketChannel
    |
    v
SslHandler (TLS, ALPN = h2)
    |
    v
Http2FrameCodec
    |
    v
Http2MultiplexHandler
    |
    +-- Http2StreamChannel A
    |       |
    |       v
    |   Http2StreamFrameToHttpObjectCodec
    |       |
    |       v
    |   HttpObjectAggregator
    |       |
    |       v
    |   ApplicationHandler
    |
    +-- Http2StreamChannel B  (independent pipeline)
    +-- Http2StreamChannel C  (independent pipeline)
~~~

**Crucial point:** putting an application handler on each **HTTP/2 stream channel** does not give each request its own TCP `SocketChannel`. Child stream channels share the parent TCP connection and congestion transport.

### HTTP/3 in Netty Cannot Reuse the Parent H2 Pipeline

An HTTP/3 design must begin with UDP/QUIC transport:

~~~text
UDP datagrams
    |
    v
QUIC transport codec + TLS 1.3
    |
    v
QUIC connection abstraction
    |
    +-- QUIC request stream A
    |     |
    |     v
    |   HTTP/3 frame codec + QPACK integration
    |     |
    |     v
    |   ApplicationAdapter / Handler
    |
    +-- QUIC request stream B
    +-- HTTP/3 control/QPACK streams
~~~

In certain Netty 4.x releases or setups, QUIC/HTTP3 is provided via incubator modules such as `netty-incubator-codec-quic` and `netty-incubator-codec-http3`. **Artifact names, APIs, native transport requirements, and stability must be verified against your exact Netty release**, rather than mechanically copying HTTP/2 code onto HTTP/3.

Even if final business APIs look alike, `Http2FrameCodec` does not decode QUIC packets, `HttpServerCodec` is strictly HTTP/1.x, and TCP `SslHandler` does not replace QUIC/TLS integration.

## 17. Netty HTTP/2 Server Example: TLS + ALPN + Stream Channels

The snippet below illustrates a server accepting both HTTP/2 (ALPN `h2`) and HTTP/1.1 (ALPN `http/1.1`) over TCP/TLS. Its purpose is highlighting pipeline differences, not replacing a full production HTTP server with routing and security.

### Bootstrap and ALPN Dispatch

~~~java
import io.netty.bootstrap.ServerBootstrap;
import io.netty.channel.Channel;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.ChannelInitializer;
import io.netty.channel.ChannelOption;
import io.netty.channel.ChannelPipeline;
import io.netty.channel.EventLoopGroup;
import io.netty.channel.nio.NioEventLoopGroup;
import io.netty.channel.socket.SocketChannel;
import io.netty.channel.socket.nio.NioServerSocketChannel;
import io.netty.handler.codec.http.HttpObjectAggregator;
import io.netty.handler.codec.http.HttpServerCodec;
import io.netty.handler.codec.http2.Http2FrameCodecBuilder;
import io.netty.handler.codec.http2.Http2MultiplexHandler;
import io.netty.handler.codec.http2.Http2StreamFrameToHttpObjectCodec;
import io.netty.handler.ssl.ApplicationProtocolConfig;
import io.netty.handler.ssl.ApplicationProtocolNames;
import io.netty.handler.ssl.ApplicationProtocolNegotiationHandler;
import io.netty.handler.ssl.SslContext;
import io.netty.handler.ssl.SslContextBuilder;

import java.io.File;

public final class AlpnHttpServer {

    private static SslContext newTlsContext(
            File certificatePem, File privateKeyPem) throws Exception {

        ApplicationProtocolConfig alpn =
            new ApplicationProtocolConfig(
                ApplicationProtocolConfig.Protocol.ALPN,
                ApplicationProtocolConfig.SelectorFailureBehavior.NO_ADVERTISE,
                ApplicationProtocolConfig.SelectedListenerFailureBehavior.ACCEPT,
                ApplicationProtocolNames.HTTP_2,
                ApplicationProtocolNames.HTTP_1_1);

        return SslContextBuilder
            .forServer(certificatePem, privateKeyPem)
            .applicationProtocolConfig(alpn)
            .build();
    }

    private static final class AlpnDispatchHandler
            extends ApplicationProtocolNegotiationHandler {

        AlpnDispatchHandler() {
            super(ApplicationProtocolNames.HTTP_1_1);
        }

        @Override
        protected void configurePipeline(
                ChannelHandlerContext ctx, String protocol) {

            ChannelPipeline pipeline = ctx.pipeline();

            if (ApplicationProtocolNames.HTTP_2.equals(protocol)) {
                pipeline.addLast(
                    "h2-frames",
                    Http2FrameCodecBuilder.forServer().build());

                pipeline.addLast(
                    "h2-multiplex",
                    new Http2MultiplexHandler(
                        new ChannelInitializer<Channel>() {
                            @Override
                            protected void initChannel(Channel stream) {
                                // Each HTTP/2 stream has its own pipeline.
                                stream.pipeline()
                                    .addLast("h2-to-http",
                                        new Http2StreamFrameToHttpObjectCodec(
                                            true))
                                    .addLast("aggregate",
                                        new HttpObjectAggregator(8192))
                                    .addLast("health",
                                        new HealthRequestHandler(true));
                            }
                        }));
                return;
            }

            if (ApplicationProtocolNames.HTTP_1_1.equals(protocol)) {
                pipeline.addLast("h1", new HttpServerCodec());
                pipeline.addLast("aggregate",
                    new HttpObjectAggregator(8192));
                pipeline.addLast("health",
                    new HealthRequestHandler(false));
                return;
            }

            // Never let unsupported protocols enter the pipeline.
            ctx.close();
        }
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2) {
            throw new IllegalArgumentException(
                "Usage: AlpnHttpServer <cert.pem> <key.pem>");
        }

        SslContext tls = newTlsContext(
            new File(args[0]), new File(args[1]));

        EventLoopGroup boss = new NioEventLoopGroup(1);
        EventLoopGroup workers = new NioEventLoopGroup();

        try {
            ServerBootstrap bootstrap = new ServerBootstrap()
                .group(boss, workers)
                .channel(NioServerSocketChannel.class)
                .option(ChannelOption.SO_BACKLOG, 128)
                .childOption(ChannelOption.TCP_NODELAY, true)
                .childHandler(
                    new ChannelInitializer<SocketChannel>() {
                        @Override
                        protected void initChannel(SocketChannel ch) {
                            ch.pipeline().addLast(
                                "tls", tls.newHandler(ch.alloc()));
                            ch.pipeline().addLast(
                                "alpn", new AlpnDispatchHandler());
                        }
                    });

            Channel server =
                bootstrap.bind(8443).sync().channel();

            System.out.println("HTTPS H2/H1 listening on TCP 8443");

            // Blocking only on main/lifecycle thread.
            server.closeFuture().sync();
        } finally {
            boss.shutdownGracefully().syncUninterruptibly();
            workers.shutdownGracefully().syncUninterruptibly();
        }
    }
}
~~~

For a given Netty 4.x release, verify the `netty-codec-http2` module and imported APIs. This example takes real operator-supplied certificate PEM/key PEM files; never use self-signed/trust-all in production. ALPN support also depends on the TLS provider and runtime environment.

### Why Not Place HttpServerCodec Before Http2FrameCodec?

When ALPN chooses `h2`, the parent TCP connection needs `Http2FrameCodec` and `Http2MultiplexHandler`. `HttpServerCodec` understands only HTTP/1.x text protocol; putting it ahead of the HTTP/2 frame decoder misparses the HTTP/2 connection preface and binary frames.

Only when ALPN selects `http/1.1` do you place `HttpServerCodec` and aggregator directly on the `SocketChannel`.

### Child Stream Handler Differs from Parent Connection Handler

- Parent `SocketChannel`: TLS, connection-level HTTP/2 frames/settings, multiplexing.
- Child stream `Channel`: HTTP/2 stream frames, conversion to request/response DTOs, per-stream business logic.
- Many child streams may share one EventLoop, while each stream keeps its own lifecycle and outbound stream state.
- An HTTP/2 stream channel does not open a new TCP connection per request.

## 18. Business Handler Reused Across HTTP/2 and HTTP/1.1

Once the HTTP/2 stream adapter or HTTP/1.1 aggregator emits `FullHttpRequest`, a handler can share small business logic. Yet **connection-specific headers must differ**.

~~~java
import io.netty.buffer.ByteBuf;
import io.netty.buffer.Unpooled;
import io.netty.channel.ChannelFuture;
import io.netty.channel.ChannelFutureListener;
import io.netty.channel.ChannelHandlerContext;
import io.netty.channel.SimpleChannelInboundHandler;
import io.netty.handler.codec.http.*;

import java.nio.charset.StandardCharsets;

public final class HealthRequestHandler
        extends SimpleChannelInboundHandler<FullHttpRequest> {

    private final boolean http2Stream;

    public HealthRequestHandler(boolean http2Stream) {
        this.http2Stream = http2Stream;
    }

    @Override
    protected void channelRead0(
            ChannelHandlerContext ctx, FullHttpRequest request) {

        if (!request.decoderResult().isSuccess()) {
            writeResponse(ctx, HttpResponseStatus.BAD_REQUEST,
                "Bad request", false);
            return;
        }

        boolean ok =
            request.method().equals(HttpMethod.GET) &&
            "/health".equals(request.uri());

        boolean keepAlive =
            http2Stream || HttpUtil.isKeepAlive(request);

        writeResponse(
            ctx,
            ok ? HttpResponseStatus.OK
               : HttpResponseStatus.NOT_FOUND,
            ok ? "OK" : "Not found",
            keepAlive);
    }

    private void writeResponse(
            ChannelHandlerContext ctx,
            HttpResponseStatus status,
            String text,
            boolean keepAlive) {

        ByteBuf body =
            Unpooled.copiedBuffer(text, StandardCharsets.UTF_8);

        FullHttpResponse response = new DefaultFullHttpResponse(
            HttpVersion.HTTP_1_1, status, body);

        response.headers().set(
            HttpHeaderNames.CONTENT_TYPE,
            "text/plain; charset=utf-8");

        HttpUtil.setContentLength(response, body.readableBytes());

        if (!http2Stream) {
            // Connection header belongs to HTTP/1.x; omit in HTTP/2.
            HttpUtil.setKeepAlive(response, keepAlive);
        }

        ChannelFuture written = ctx.writeAndFlush(response);

        if (!http2Stream && !keepAlive) {
            written.addListener(ChannelFutureListener.CLOSE);
        } else {
            written.addListener(ChannelFutureListener.CLOSE_ON_FAILURE);
        }

        // Do not call response.release(): outbound pipeline owns it.
    }

    @Override
    public void exceptionCaught(
            ChannelHandlerContext ctx, Throwable cause) {
        // Production: controlled logging, distinguish stream/connection.
        ctx.close();
    }
}
~~~

This is a demo endpoint returning 404 for anything besides `GET /health` rather than a full HTTP router. Real systems need 405/Allow, HEAD semantics, auth, rate limits, and quotas.

**Why can `new DefaultFullHttpResponse(HTTP_1_1, ...)` still work with the HTTP/2 stream adapter?** Because `Http2StreamFrameToHttpObjectCodec` is an **API adapter**: it converts between Netty's familiar HTTP/1-style objects and HTTP/2 stream frames. `HTTP_1_1` on the converted object does not make the wire protocol HTTP/1.1. It is purely a way to reuse business/aggregator layers; on the parent connection, traffic remains HTTP/2 binary frames.

### Do Not Reuse One Mutable Handler Instance Across Streams

`HealthRequestHandler` above holds only immutable `http2Stream`, whereas real handlers often carry per-request/stream state. If there are mutable fields such as accumulated bodies, pending Futures, or timeouts, create a separate instance per stream/Channel; never mark it `@Sharable` carelessly.

### Ownership and Backpressure

`SimpleChannelInboundHandler<FullHttpRequest>` auto-releases inbound requests when the callback returns. If keeping request content for a worker, copy/retain before returning. After `ctx.writeAndFlush(response)`, the outbound pipeline owns the response. Large pending responses must also coordinate with writability/flow control on the corresponding stream and connection.

## 19. Why Does HTTP/3 Require a Different Netty Stack?

For HTTP/3, the entry point is a UDP socket and QUIC codec, not `ServerBootstrap(NioServerSocketChannel)`.

~~~text
H2 Server:
ServerBootstrap
  -> NioServerSocketChannel
  -> SocketChannel
  -> SslHandler
  -> Http2FrameCodec + Http2MultiplexHandler
  -> child HTTP/2 stream channels

H3 Server:
UDP datagram channel
  -> QUIC packet processing + TLS 1.3
  -> QUIC connection abstraction
  -> QUIC request stream channels
  -> HTTP/3 frames + QPACK
  -> application handler
~~~

Below is **architectural pseudocode**, not directly compilable Netty API code. Actual class/callback names come from your chosen QUIC/HTTP3 stack version:

~~~text
startUdpListener(address, port = 443)
  .withQuicTls13(serverCertificate, alpn = "h3")
  .onQuicConnection(connection):
      initializeHttp3ControlAndQpack(connection)

      onBidirectionalRequestStream(stream):
          decodeHttp3HeadersAndData(stream)
          validateHeadersBodyAndLimits(stream)
          request = toApplicationRequest(stream)

          dispatchAsync(request, boundedExecutor)
              .onResult(response):
                  if streamIsWritableAndOpen(stream):
                      writeHttp3HeadersAndData(stream, response)
                  else:
                      cleanupOwnedResources(response)

      onConnectionClose(connection):
          failAllPendingApplicationTasks(connection)
          cancelTimersAndReleaseRetainedBuffers(connection)
~~~

Mandatory responsibilities:

1. QUIC/TLS 1.3 handshake, ALPN `h3`, trust/certificates.
2. HTTP/3 control stream and QPACK state.
3. Limits on QUIC stream counts, request bodies, header lists, worker queues, and memory.
4. Per-stream cancellation/reset and pending application state cleanup.
5. Flow control at both stream and connection levels; never block the UDP EventLoop.
6. Graceful GOAWAY/close, path validation, and idle timeouts.
7. Client metrics/fallback and UDP/network policy checks.

**Never use `Http2StreamFrameToHttpObjectCodec` with a QUIC request stream**: it is built specifically for HTTP/2 stream frames. HTTP/3 needs an HTTP/3-specific frame codec/adapter, even if the final business handler consumes the same DTO type.

### HTTP/3 Relies on UDP, Not "UDP Emitting Raw HTTP Bytes"

A `DatagramPacket` containing raw HTTP/3 HEADERS bytes does not make HTTP/3: it lacks QUIC packet numbers, keys, stream semantics, flow control, and TLS state. Never place an `HttpServerCodec` or `Http2FrameCodec` behind a UDP `DatagramChannel`.

## 20. Client Choosing HTTP/3 or HTTP/2: Where Does the Decision Live?

Modern HTTP clients generally follow this structure:

~~~text
Application
    |
    +-- Request model (method, URI, headers, body)
    |
    +-- Origin policy / connection manager
           |
           +-- discovery: ALPN, Alt-Svc, HTTPS RR, cache
           |
           +-- choose transport:
           |       +-- HTTP/3: QUIC/UDP connection
           |       +-- HTTP/2: TLS/TCP connection
           |       +-- HTTP/1.1 fallback if supported
           |
           +-- Protocol-specific encoder/stream handler
           |
           +-- Response model -> Application
~~~

**Applications should not choose codecs by inspecting `String.startsWith("HTTP/")` on raw bytes.** HTTP/2 and HTTP/3 are binary protocols; selection occurs before application requests are decoded.

### Retry/Fallback Is Business Logic, Not Blind Auto-Resend

If the UDP/QUIC handshake fails **before sending application data**, falling back to `h2` is straightforward. However, once a request has been sent and the connection vanishes:

- The client may not know whether the server processed the operation.
- Retrying a non-idempotent POST can create duplicate side effects.
- 0-RTT data introduces replay concerns.
- Application timeouts may already have expired even if transport fallback succeeds.

Use idempotency keys, overall deadlines, and per-method/operation policies instead of arbitrary retries.

### Clients Do Not Always Need to Hand-Build Every Codec

If a project merely needs to make REST calls without tuning a low-level Netty stack, use an HTTP client library supporting h2/h3 and let it manage connections, stream ordering, and fallback. Build custom QUIC/HTTP3 pipelines only when you need transport control, proxy/server roles, protocol extensions, or specialized performance.

## 21. EmbeddedChannel: Test Business Logic, Never Pretend It Tests QUIC

`EmbeddedChannel` is great for testing Netty handlers without opening sockets. However, it **does not simulate QUIC transport**, packet loss, real TLS handshakes, connection migration, or HTTP/3 QPACK synchronization.

A test can reuse `HealthRequestHandler` from section 18 to test business logic once `FullHttpRequest` is produced (under HTTP/1.1 behind an aggregator or HTTP/2 behind the stream adapter):

~~~java
import io.netty.channel.embedded.EmbeddedChannel;
import io.netty.handler.codec.http.*;
import java.nio.charset.StandardCharsets;

public final class HttpBusinessHandlerCheck {

    private static void check(boolean ok, String detail) {
        if (!ok) {
            throw new AssertionError(detail);
        }
    }

    private static void checkHealth(boolean h2Stream) {
        EmbeddedChannel stream = new EmbeddedChannel(
            new HealthRequestHandler(h2Stream));

        try {
            FullHttpRequest request = new DefaultFullHttpRequest(
                HttpVersion.HTTP_1_1,
                HttpMethod.GET,
                "/health");

            request.headers().set(
                HttpHeaderNames.HOST, "example.test");
            HttpUtil.setContentLength(request, 0);

            stream.writeInbound(request);

            FullHttpResponse response = stream.readOutbound();
            check(response != null, "Missing response");

            try {
                check(response.status().equals(
                        HttpResponseStatus.OK),
                    "Wrong HTTP status");

                check("OK".equals(
                        response.content().toString(
                            StandardCharsets.US_ASCII)),
                    "Wrong body");

                check(!h2Stream || !response.headers().contains(
                        HttpHeaderNames.CONNECTION),
                    "H2 response must not carry Connection header");
            } finally {
                response.release(); // Test owns outbound message.
            }
        } finally {
            stream.finishAndReleaseAll();
        }
    }

    public static void main(String[] args) {
        checkHealth(false); // HTTP/1.1 business branch
        checkHealth(true);  // HTTP/2 stream-adapter business branch
        System.out.println("PASS: HTTP business handler branches");
    }
}
~~~

This test verifies `FullHttpRequest` handling, responses, and ownership at the business layer. It does **not** prove `Http2FrameCodec` decodes HTTP/2 wire bytes correctly, nor does it test HTTP/3.

### Test at the Right Protocol Boundary

| Test layer | Tool/approach | What it asserts |
| --- | --- | --- |
| Business handler | EmbeddedChannel with DTO/FullHttpRequest | Status, body, release |
| HTTP/2 stream adapter | EmbeddedChannel with stream-level codec | Header/data conversion and ref ownership |
| HTTP/2 parent connection | Netty HTTP/2 integration test with TLS/ALPN | Preface, SETTINGS, multiplexing, resets |
| HTTP/3 QUIC transport | QUIC-enabled client/server integration test | UDP, TLS1.3/ALPN h3, streams/QPACK |
| Impairment test | Network emulator/proxy | Packet loss, reordering, jitter, migration |
| Load test | Real H2 and H3 clients/servers | Throughput, latency, memory, CPU, fallbacks |

An error in a parent QUIC connection does not mean every stream fails identically. Tests must distinguish stream resets, connection close, and application cancellation, while confirming buffer/timer cleanup.

## 22. Testing HTTP/2 vs HTTP/3 Distinction on the Wire

When managing your own HTTPS endpoint, use a client supporting both versions to verify negotiation. Example manual commands:

~~~bash
# Check whether your curl build supports HTTP/3.
curl --version

# Request HTTP/2; inspect verbose output carefully.
curl --http2 --verbose https://example.test/health

# Force HTTP/3 only; curl build must support HTTP/3.
curl --http3-only --verbose https://example.test/health
~~~

These are example commands, **not execution results**. If your `curl` build lacks HTTP/3, the flag will not work; substitute a supporting client/browser and verify the negotiated protocol in logs/DevTools. Use a real hostname/endpoint you are authorized to test instead of the placeholder domain.

### Functional Matrix to Run

| Scenario | Expected HTTP/2 | Expected HTTP/3 |
| --- | --- | --- |
| Successful negotiation | TCP + TLS ALPN `h2` | UDP + QUIC/TLS ALPN `h3` |
| Client sends parallel requests | Multiple HTTP/2 streams on one TCP connection | Multiple QUIC request streams |
| One stream canceled | RST_STREAM and isolated cleanup | QUIC stream reset/stop and isolated cleanup |
| Single packet lost on network | TCP byte ordering can stall frames across streams | Independent QUIC streams can keep receiving |
| Blocked backend | Still slow | Still slow |
| Large body, slow consumer | HTTP/2 flow-control/backpressure | QUIC flow-control/backpressure |
| Header compression state | HPACK | QPACK |
| Graceful server shutdown | HTTP/2 GOAWAY | HTTP/3 GOAWAY |
| Outbound UDP blocked | H2/TCP still runs | H3 fails/times out; client falls back |
| Switch Wi-Fi to cellular | TCP normally requires new connection | QUIC can migrate if conditions permit |
| 0-RTT | Not applicable like QUIC 0-RTT | Usable with resumption and anti-replay policy |

**Inspect the protocol actually negotiated.** A site displaying "HTTP/3 supported" does not prove every request used `h3`; a proxy/CDN may terminate `h3` at the edge and speak HTTP/2 or H1 to the origin.

### Observing TLS and UDP

- `openssl s_client -alpn h2` tests ALPN of **TLS over TCP**; it does not verify HTTP/3.
- HTTP/3 requires inspecting QUIC packets/connection logs or clients reporting ALPN `h3`.
- Networks blocking UDP cause HTTP/3 timeouts; h3-only clients will fail instead of falling back.
- When testing behind a CDN, separate client ↔ edge from edge ↔ origin protocols.

## 23. Common Mistakes Moving from Netty HTTP/2 to HTTP/3

| Mistake | Consequence | Right approach |
| --- | --- | --- |
| Thinking HTTP/3 = HTTP/2 frame codec over UDP | Lacks QUIC/TLS/stream semantics | Use QUIC and HTTP/3-specific codecs |
| Installing `HttpServerCodec` for HTTP/2/HTTP/3 | Parser expects HTTP/1.x text | Pick codec by ALPN/protocol |
| Placing TCP `SslHandler` on `DatagramChannel` as h3 | Broken TLS integration | QUIC handles TLS 1.3 inside transport |
| Claiming HTTP/3 "never suffers HoL" | Overestimates performance | Separate TCP HoL from congestion/app/QPACK blocking |
| Using HPACK to decode HTTP/3 headers | Wrong dynamic table protocol | Use QPACK |
| Using HTTP/2 stream IDs as QUIC stream IDs | Wrong namespace/semantics | Use each protocol's own abstraction |
| Copying H2 `WINDOW_UPDATE` into H3 | Emits non-existent HTTP/3 frame | Use QUIC flow-control signals |
| Using H2 `RST_STREAM` as H3 cancel | Wrong transport layer | QUIC stream reset/stop |
| Enabling 0-RTT for every POST | Replay and duplicate side effects | Idempotency/replay-safe policy |
| Assuming connection migration always succeeds | Sessions drop on network switches | Path validation, CIDs, fallback |
| Reading `ByteBuf` after auto-release | Use-after-release | Copy/retain and clear owner release |
| Blocking EventLoop waiting for backend | Stalls all streams on that executor | Async workers/non-blocking I/O |
| Missing per-stream/connection quotas | Memory/queues grow with load | Bounded queues, flow control, deadlines |
| Sharing one stateful handler across streams | Races/corrupted state across requests | Per-stream handlers or explicit concurrent state |
| Retrying requests after fallback regardless of side effects | Duplicate writes/payments | Deadlines, idempotency keys, deduplication |
| Benchmarking cold HTTP/3 vs warm HTTP/2 | Skewed benchmark | Match warmup and handshake conditions |
| Thinking `Alt-Svc` forces client to choose h3 | Actual protocol differs from expectation | Check ALPN, network, client support |
| Ignoring UDP in firewalls/load balancers | H3 unreachable | Verified UDP ingress/routing/policy |
| Confusing client-edge and edge-origin | Falsely reporting "origin supports h3" | Observe each hop separately |

## 24. Design Scenario: Netty API Gateway for Mobile Networks

**Context:** you operate a gateway serving thousands of mobile clients with parallel read requests, image uploads, side-effecting POSTs, and frequent Wi-Fi to 4G/5G handoffs.

### Public Edge Layer

- Maintain HTTP/2/TLS over TCP as a reliable fallback path.
- Offer HTTP/3 over QUIC/UDP where clients and infrastructure support it.
- Advertise alternative services or discovery matching deployment topology.
- Keep TLS certificates and hostname verification consistent with origin policy.
- Ensure UDP load balancers/ingress route QUIC Connection IDs and connection state properly.
- Cap QUIC connections, streams, and resource budgets.

### Application Layer

- Share one request model and authorization policy behind protocol adapters.
- For large request bodies: streaming, per-stream byte quotas, and deadlines.
- For continuous downloads: response scheduling, backpressure, and slow-consumer policies.
- For side-effecting POSTs: idempotency keys; never enable 0-RTT indiscriminately.
- For cancellations: stream resets do not substitute for business rollbacks.
- For reconnects/migration: distinguish logical sessions, connection generations, and pending requests.

### Realistic Expectations

HTTP/3 can improve responsiveness when a stream drops packets, yet the gateway must still handle backend bottlenecks, memory, certificate policy, QPACK state, load balancers, and fallback. "HTTP/3 is faster" must be proven by measurements on your specific workload, never assumed at deployment.

## 25. Knowledge Check Exercises

1. **Do HTTP/2 and HTTP/3 differ on GET/POST methods?** No. Same HTTP semantics; different transport, framing, and header compression.
2. **If HTTP/2 already multiplexes, why is HTTP/3 needed?** HTTP/2 still shares one TCP byte stream; packet loss can stall delivery to every HTTP stream behind the lost byte.
3. **Does QUIC using UDP mean data delivery is unreliable?** No. QUIC implements reliability, ordering, and loss recovery for streams over UDP.
4. **Does HTTP/3 eliminate all HoL blocking?** No. Congestion, QPACK blocking, and application dependencies remain.
5. **Does HTTP/3 use HPACK or QPACK?** QPACK; HTTP/2 uses HPACK.
6. **Can the QPACK dynamic table block a stream?** Yes, if the decoder lacks a referenced entry yet; blocked streams must be bounded.
7. **Does HTTP/3 use TCP 443?** QUIC v1 uses UDP, typically UDP/443 for HTTPS; TCP/443 typically serves H2/H1 fallback.
8. **Is TLS in H3 a TCP `SslHandler` placed before `Http2FrameCodec`?** No. QUIC integrates TLS 1.3.
9. **Does HTTP/2 h2c mean H2 always requires TLS?** No. h2c is cleartext in supported contexts; on the Internet HTTPS dominates.
10. **Can QUIC keep a connection alive across network switches?** Yes via Connection IDs/path validation if implementation, network, and policy allow; never guaranteed in every case.
11. **Should a payment POST be sent using 0-RTT?** No, unless explicit replay/idempotency protections and policy permit it.
12. **Does `Alt-Svc` guarantee every client uses h3?** No. Client support, UDP networks, and heuristics influence selection.
13. **Can a slow-reading QUIC stream impact connection-level flow control?** Yes, because stream-level and connection-level quotas coexist.
14. **Does Netty `Http2MultiplexHandler` replace a QUIC connection?** No. It multiplexes HTTP/2 streams on a parent HTTP/2 connection.
15. **Can `EmbeddedChannel` prove QUIC connection migration?** No. Real integration/network tests are needed.
16. **Does an HTTP/3 stream reset roll back a database?** No. It is a transport/application cancellation signal, not a transaction rollback.
17. **If HTTP/3 fails after sending a request, should it always retry over H2?** No. Evaluate side effects, idempotency, and deadlines first.
18. **If a CDN advertises h3, does that mean the backend origin speaks h3?** No. Edge and origin can run different protocols.

### HTTP/2 and HTTP/3 Design Checklist in Netty

- [ ] Understand HTTP/2 uses TCP (usually TLS); HTTP/3 uses QUIC/UDP + TLS 1.3.
- [ ] Never mix `HttpServerCodec`, `Http2FrameCodec`, and HTTP/3 codecs.
- [ ] Select pipelines after ALPN/transport negotiation.
- [ ] Separate connection/stream lifecycles and per-stream handler state.
- [ ] Distinguish HTTP frames, QUIC stream frames, and UDP packets.
- [ ] HPACK for HTTP/2; QPACK for HTTP/3.
- [ ] Explain accurately the scope of reducing TCP-level HoL blocking.
- [ ] Bound streams, header lists, body bytes, pending queues, and direct memory.
- [ ] Never block Netty EventLoops; apply backpressure at the right layers.
- [ ] Manage `ByteBuf` ownership during decode, offload, cancel, and close.
- [ ] Handle TLS/ALPN, certificate verification, and QUIC path validation.
- [ ] Enable 0-RTT only for requests meeting replay policy.
- [ ] Implement verified `Alt-Svc`/HTTPS RR discovery and fallback policies.
- [ ] Retries use idempotency keys and overall deadlines rather than transport errors alone.
- [ ] Coordinate stream and connection closures; protocol-compliant GOAWAY.
- [ ] Unit test with `EmbeddedChannel`; wire-test H2/H3 with real integration clients.
- [ ] Measure p95/p99, packet loss, CPU, throughput, fallbacks, and migrations.
- [ ] Verify versions/APIs and native dependencies when using Netty's QUIC/HTTP3 stack.

## 26. Reference Standards and Summary

Foundational standards to consult when implementing or testing:

| Standard | Scope |
| --- | --- |
| RFC 9113 | HTTP/2 |
| RFC 9114 | HTTP/3 |
| RFC 9000 | QUIC transport |
| RFC 9001 | Using TLS to secure QUIC |
| RFC 9002 | QUIC loss detection and congestion control |
| RFC 7541 | HPACK |
| RFC 9204 | QPACK |
| RFC 7838 | HTTP Alternative Services |
| RFC 9460 | DNS SVCB/HTTPS resource records |

Note: building real systems requires checking not only standards but also the capabilities and APIs of **your Netty version, TLS provider, QUIC codec, OS, proxies, and clients**. This lesson does not assume every Netty release shares identical HTTP/3 APIs or that every UDP network passes QUIC traffic.

**Remember:** **HTTP/2 = HTTP multiplexing over TCP; HTTP/3 = HTTP over QUIC/UDP with more independent streams at the transport layer.** HTTP/3 reduces TCP head-of-line blocking impacts, yet does not eliminate congestion, backend delays, QPACK blocking, or resource management requirements. In Netty, implement each transport with its matching codec/pipeline, share the business layer where practical, and enforce TLS, flow control, ByteBuf ownership, fallback, idempotency, and end-to-end testing before claiming performance gains.
