# Diagnosing HTTP/2: Negotiation, Stream Resets, and Concurrency Limits

## Learning Objectives

In the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module, a service may complete TCP connection setup and valid TLS authentication yet still fail because **HTTP/2 was not negotiated**, a **stream was reset**, or new requests **had to wait for a concurrency slot** on a connection. Symptoms such as HTTP 502/503/504, gRPC `UNAVAILABLE`, `RESOURCE_EXHAUSTED`, `DEADLINE_EXCEEDED`, and timeouts can stem from distinct layers.

This lesson trains an observation workflow from **DNS/IP/TCP → TLS/ALPN → HTTP/2 connection → stream → HTTP/gRPC**, using measurement tools, frame-level logs, packet captures, and telemetry to isolate causes. The goal is never to adjust limits, restart proxies, downgrade TLS, or turn on retries by guesswork.

After completing this lesson, you can:

1. Distinguish ALPN `h2` over TLS from `h2c` over cleartext, and read the connection preface and `SETTINGS`.
2. Recognize stream IDs, `HEADERS`, `DATA`, `END_STREAM`, `RST_STREAM`, `GOAWAY`, and `WINDOW_UPDATE`.
3. Distinguish **TCP RST**, **HTTP/2 `RST_STREAM`**, **HTTP/2 `GOAWAY`**, **HTTP status**, and **gRPC status**.
4. Explain `SETTINGS_MAX_CONCURRENT_STREAMS` **per HTTP/2 connection**, slot queuing, and the impact of long-lived gRPC streams.
5. Separate stream concurrency bottlenecks from flow-control stalls, TCP retransmissions, and backend queues.
6. Use cURL, OpenSSL, nghttp, grpcurl, Windows/PowerShell, and two-sided logs to test a hypothesis with minimal impact.

> **Principle:** record exact **endpoint, connection, stream ID, frame direction, timestamp, error code, and proxy/backend leg**. ALPN selecting `h2` does not prove a request succeeded; one reset stream does not prove the entire connection failed.

## 1. Path Model: One Request Can Traverse Multiple HTTP Sessions

~~~text
gRPC or HTTP/2 client
       |
       | DNS -> IPv4/IPv6 -> TCP/443 -> TLS/ALPN h2
       v
Connection C1: Client <-> Frontend load balancer / reverse proxy
       |
       +--- Stream 1: GET /health
       +--- Stream 3: RPC /Service/Call
       +--- Stream 5: Another RPC
       |
       v
Proxy to backend over Connection C2
       |  may be HTTP/2, HTTP/1.1, TLS, or plaintext per design
       v
Service/backend
~~~

Connections C1 and C2 **do not necessarily share the same protocol, stream IDs, or TLS policy**. A proxy may terminate client TLS and open a fresh upstream HTTP/2 connection. A log line reading `upstream stream reset` does not by itself tell whether `RST_STREAM` occurred on C1, C2, or another hop.

| Layer | Evidence to collect | Cannot conclude |
| --- | --- | --- |
| DNS | QNAME, resolver, RCODE, selected IP | Stream limits or gRPC handler failed |
| TCP | SYN/SYN-ACK, connect time, RST/FIN, retransmissions | ALPN h2 works |
| TLS | TLS version, cert verify, SNI, negotiated ALPN | `SETTINGS` or a stream succeeded |
| HTTP/2 connection | Preface, `SETTINGS`/ACK, `GOAWAY`, TCP connection ID | Backend processed all RPCs |
| HTTP/2 stream | Stream ID, `HEADERS`/`DATA`, `END_STREAM`, `RST_STREAM` | Entire connection must close |
| HTTP/gRPC | HTTP status, gRPC trailers, deadline, request ID | Transport error is the sole cause |

In this lesson, `api.example.test` and `192.0.2.20` are **documentation data only**. Replace them with authorized endpoints and safe read-only requests during practice.

## 2. Negotiating HTTP/2 Over TLS and ALPN

For HTTP/2 over TLS on TCP, clients typically advertise protocol identifiers such as `h2` and `http/1.1` in the `ClientHello` ALPN extension. The server picks a matching protocol. A TLS handshake succeeding with ALPN selecting `http/1.1` may be a valid fallback for a web browser, yet **will not satisfy a standard gRPC client requiring HTTP/2**.

~~~text
Client                                  Server
  |---- TCP SYN ----------------------->|
  |<---------------------- SYN-ACK -----|
  |---- TCP ACK ----------------------->|
  |---- TLS ClientHello --------------->|
  |     ALPN: h2, http/1.1             |
  |<--- TLS handshake -----------------|
  |     ALPN chosen: h2                 |
  |==== HTTP/2 preface/SETTINGS =======>|
  |<=== HTTP/2 SETTINGS/ACK ============|
  |==== stream HEADERS/DATA ==========>|
~~~

**Independent milestones:**

- TCP succeeding does not prove TLS succeeded.
- TLS succeeding does not prove ALPN selected `h2`.
- ALPN selecting `h2` does not prove HTTP/2 preface/`SETTINGS` succeeded.
- Exchanging `SETTINGS` does not prove a stream completed.
- HTTP status 200 does not prove gRPC status is OK.

**Especially with TLS 1.3:** the server’s chosen ALPN typically sits inside `EncryptedExtensions`, encrypted after `ServerHello`. An undecrypted packet capture sees the client’s **offered** ALPNs in `ClientHello`, yet cannot read the **selected** ALPN. Use endpoint TLS logs, OpenSSL/cURL, or authorized telemetry when needed.

### 2.1. `h2` and `h2c` Are Different

- **`h2`:** HTTP/2 over TLS, protocol negotiated via ALPN.
- **`h2c`:** cleartext HTTP/2, initiated via HTTP/1.1 Upgrade or prior knowledge between client and server.
- HTTP/1.1 `Upgrade: h2c` is not TLS ALPN and is not supported by every proxy or client.
- **Prior knowledge** means the client starts HTTP/2 immediately on a cleartext connection known to support it.

Never send a cleartext HTTP/2 preface to TCP/443 expecting TLS and call the resulting error “HTTP/2 incompatibility.” Never propose dropping TLS in production to fix an `h2` issue.

## 3. HTTP/2 Connection Preface, SETTINGS, and ACK

In HTTP/2, the client connection preface begins with a 24-byte magic string:

~~~text
PRI * HTTP/2.0\r\n\r\nSM\r\n\r\n
~~~

This sequence is purely an HTTP/2 identifier, **not an ordinary HTTP/1.1 request**. Following the preface, the client sends `SETTINGS`; the server also sends its `SETTINGS`. Upon receiving `SETTINGS` from the peer, each side sends a **`SETTINGS` frame with ACK** per HTTP/2 rules.

~~~text
Client                                  Server
  |---- connection preface ------------->|
  |---- SETTINGS (client values) -------->|
  |<--- SETTINGS (server values) ---------|
  |---- SETTINGS ACK -------------------->|
  |<--- SETTINGS ACK ---------------------|
  |---- HEADERS stream=1 ---------------->|
  |<--- HEADERS/DATA stream=1 ------------|
~~~

This diagram shows an **illustrative sequence**, not a rule that every request must wait for both ACKs to finish; implementations may transmit frames while settings take effect per protocol.

A `SETTINGS` frame carrying the **ACK flag** must have an empty payload. If a peer fails to ACK `SETTINGS` within the implementation’s timeout, HTTP/2 defines error code **`SETTINGS_TIMEOUT`**; this is **not** gRPC `DEADLINE_EXCEEDED`.

Questions to check in logs:

- Did client and server actually exchange HTTP/2 `SETTINGS`?
- What values did each side advertise, and did they change across sessions?
- Was the ACK observed on that exact connection?
- Was the frame error at connection level or stream level?
- Did the client speak the wrong protocol because the endpoint actually runs HTTP/1.1 or lacks TLS?

## 4. Multiplexing, Stream IDs, and Stream States

HTTP/2 multiplexes multiple streams over a single TCP/TLS connection; `HEADERS` and `DATA` frames across streams can **interleave**.

~~~text
Connection C1
  HEADERS      stream 1  GET /a
  HEADERS      stream 3  POST /rpc.Service/Method
  DATA         stream 3
  DATA         stream 1
  RST_STREAM   stream 3  CANCEL
  DATA         stream 1  END_STREAM
  HEADERS      stream 5  GET /health
~~~

- **Stream 0** is reserved for connection-level frames, never an HTTP request stream.
- Client-initiated streams use **odd** IDs such as 1, 3, 5; server-initiated streams (where applicable) use **even** IDs.
- Stream IDs increase monotonically per initiator and are **never reused** within a connection.
- States include **idle, open, half-closed (local/remote), closed**, plus reserved states where applicable.
- **`END_STREAM`** indicates the sender finished transmitting on that stream; the opposite direction may remain open.
- In gRPC bidirectional streaming, a single stream can remain open for a long time, holding a concurrency slot.

**Never match stream ID 1 on Connection C1 with stream ID 1 on Connection C2.** Each HTTP/2 connection has its own stream ID space, and proxies renumber/allocate new IDs when forwarding.

### 4.1. HEADERS, DATA, and Trailers

| Frame / Flag | Purpose | Common misconception |
| --- | --- | --- |
| `HEADERS` | Carries HTTP headers or trailers | Not plaintext HTTP/1.1 lines |
| `CONTINUATION` | Continues a split header block across frames | Missing/out-of-order causes protocol error |
| `END_HEADERS` | Ends a header block | Different from `END_STREAM` |
| `DATA` | Carries body or RPC payload bytes | Requires flow-control credit |
| `END_STREAM` | Ends sender’s direction of stream | Does not by itself prove HTTP/gRPC success |
| `RST_STREAM` | Terminates a single stream with an HTTP/2 error code | Not a TCP RST |
| `GOAWAY` | Signals no new streams will be accepted on connection | May be graceful draining |
| `WINDOW_UPDATE` | Grants additional flow-control credit | Does not raise stream concurrency limits |
| `PING` | Connection-level health/keepalive check | May be rate-limited by policy |

HTTP/2 uses **HPACK** for header compression. Decoder or compression-state errors can trigger **`COMPRESSION_ERROR`**; packet captures missing packets or lacking TLS decryption cannot prove the real server had an HPACK bug.

### 4.2. HTTP/2 Pseudo-Headers

HTTP/2 requests carry pseudo-headers like `:method`, `:scheme`, `:authority`, and `:path`. They are not regular HTTP/1.1 header lines and must obey framing/ordering rules. Proxying an h2 request can alter routing based on `:authority` or equivalent configuration.

In standard gRPC, requests normally use HTTP/2 POST to the RPC path with `content-type: application/grpc` or a matching variant. Receiving valid `HEADERS` does not prove the protobuf message succeeded in the backend.

## 5. RST_STREAM, TCP RST, and Normal Stream Closure

**`RST_STREAM`** is HTTP/2 frame **type 0x3**, carrying a non-zero stream ID and an **HTTP/2 error code**. It closes a single stream without closing the entire connection by default.

**TCP RST** resets the entire TCP connection; when it occurs, all active HTTP/2 streams sharing that connection can fail simultaneously.

~~~text
A. RST_STREAM on a single request
Client --HEADERS stream 1---> Server
Client <--RST_STREAM 1 CANCEL-- Server
Client --HEADERS stream 3---> Server
Client <--HTTP 200 stream 3--- Server
Connection stays alive.

B. TCP reset
Client --HEADERS streams 1,3,5 --> Server
Client <--TCP RST---------------- Server
All streams on that TCP connection can be disrupted.

C. Graceful GOAWAY
Client <--GOAWAY last-stream-id=5 NO_ERROR-- Server
Valid in-flight streams can finish;
new requests open a new connection.
~~~

**Frame origin determines the valid inference.** If the client sends `RST_STREAM CANCEL` right as its RPC deadline expires, that reflects **client-side cancellation**, not a server crash. If a proxy sends `RST_STREAM` downstream when upstream fails, inspect proxy logs to see which leg errored.

A stream can receive `HEADERS` with `:status=200` and then receive `RST_STREAM` before complete `DATA`/`END_STREAM`. **Never record a request as successful** merely because response headers showed HTTP 200.

### 5.1. END_STREAM and RST_STREAM Are Not the Same

`END_STREAM` signals the sender completed its data/headers normally per HTTP/2 semantics. `RST_STREAM` signals abrupt stream termination via reset. Frames already in flight can still arrive around reset time; do not treat a `DATA` frame arriving after reset in a capture as automatic proof of a broken peer without checking timestamps and state.

## 6. Common HTTP/2 Error Codes

| HTTP/2 error code | Hex | Investigation direction | What cannot be concluded from code alone |
| --- | --- | --- | --- |
| `NO_ERROR` | 0x0 | Common in `GOAWAY` for graceful drain | All RPCs completed |
| `PROTOCOL_ERROR` | 0x1 | Framing/state violation | Exact device or frame that caused the bug |
| `INTERNAL_ERROR` | 0x2 | Endpoint internal error | Backend CPU is the cause |
| `FLOW_CONTROL_ERROR` | 0x3 | HTTP/2 flow-control violation | Merely TCP congestion |
| `SETTINGS_TIMEOUT` | 0x4 | Timed out waiting for `SETTINGS` ACK | gRPC deadline |
| `STREAM_CLOSED` | 0x5 | Invalid frame on closed stream | Router packet loss |
| `FRAME_SIZE_ERROR` | 0x6 | Invalid frame payload size | Necessarily MTU |
| `REFUSED_STREAM` | 0x7 | Stream refused prior to app processing per protocol | HTTP 503 or request is safe to retry blindly |
| `CANCEL` | 0x8 | Stream no longer needed / cancelled | Definitely sent by server or server error |
| `COMPRESSION_ERROR` | 0x9 | HPACK/header compression failure | Corrupted compressed response body |
| `CONNECT_ERROR` | 0xA | Connection error in CONNECT context | Client initial TCP connect always fails |
| `ENHANCE_YOUR_CALM` | 0xB | Peer deems behavior excessive/abusive | Always too many HTTP requests |
| `INADEQUATE_SECURITY` | 0xC | Security level below peer requirements | Disable TLS validation |
| `HTTP_1_1_REQUIRED` | 0xD | Peer requires HTTP/1.1 in that context | HTTP status 505 |

### 6.1. REFUSED_STREAM and Retries

`REFUSED_STREAM` indicates **the stream was refused prior to application processing** at the emitting endpoint per protocol, so clients may consider retrying. Yet in architectures with **proxies, upstreams, side-effecting requests, and automatic retries**, check how far the RPC traveled and whether the operation is idempotent.

**Never immediately retry a payment or write POST 10 times** without clear idempotency keys/semantics, even if traces show `REFUSED_STREAM`. Inspect request IDs and backend logs to prevent duplicate execution.

### 6.2. ENHANCE_YOUR_CALM and gRPC Keepalive

HTTP/2 **`PING`** is a connection-level frame. Many gRPC systems use `PING` for keepalive; sending pings too aggressively can prompt servers to emit **`GOAWAY ENHANCE_YOUR_CALM`** with debug data such as `too_many_pings` depending on implementation.

There is no single universal ping interval valid for every server. Check **keepalive configs on both sides, idle policy, allow-ping-without-calls, connection age**, and server logs before modifying parameters.

## 7. GOAWAY and Last-Stream-ID

`GOAWAY` is HTTP/2 frame **type 0x7**, announcing that the connection will accept no more new streams beyond the advertised limit. It carries **`Last-Stream-ID`, an error code**, and optional debug data.

~~~text
Client                                   Server
  |---- stream 1: GET /a ---------------->|
  |---- stream 3: GET /b ---------------->|
  |<--- GOAWAY last-stream-id=3 NO_ERROR --|
  |<--- response stream 1 ---------------|
  |<--- response stream 3 ---------------|
  |---- new requests on new connection -->|
~~~

- **`Last-Stream-ID` is not a stream count**; it is the highest stream ID that may have been processed per `GOAWAY` semantics.
- For streams with IDs strictly greater than `Last-Stream-ID`, the client has grounds to retry because the peer did not process them, though **topology and side effects** still require checking.
- `GOAWAY` **does not necessarily close TCP immediately**; the connection can drain active streams.
- `GOAWAY NO_ERROR` during rolling deploys, connection rotation, or graceful shutdowns can be **normal**.
- `GOAWAY` carrying protocol/resource errors differs from a `NO_ERROR` drain; inspect error code, debug data, and stream outcomes.

If logs show frequent `GOAWAY`s while clients reconnect cleanly with zero RPC errors, there is no proof of an outage. If clients repeatedly reconnect/`GOAWAY` and RPC deadlines climb, inspect **keepalive, shutdown/drain timeouts, LB configs, and connection reuse**.

## 8. Concurrency Limits: SETTINGS_MAX_CONCURRENT_STREAMS

**`SETTINGS_MAX_CONCURRENT_STREAMS`** is an HTTP/2 setting advertising how many **concurrent streams** a peer permits its counterpart to initiate on **one HTTP/2 connection**.

This is **not equivalent to**:

- Total TCP connections across the service.
- Backend worker thread count.
- Requests/second across the cluster.
- Open OS file descriptors/sockets.
- Bytes transferable through flow-control windows.
- Per-RPC deadline limits.

### 8.1. Example with a 2-Stream Limit

~~~text
Server SETTINGS_MAX_CONCURRENT_STREAMS = 2

Connection C1:
  Stream 1  OPEN          [slot 1]
  Stream 3  HALF-CLOSED   [slot 2]
  Request wanting Stream 5: waits for a slot or picks another connection
  Stream 1 CLOSED
  Stream 5 OPEN           [slot 1 freed]
~~~

Both **open** and **half-closed** streams count toward the active concurrency limit per protocol. If the server advertises 2, compliant clients track active streams and avoid opening more on that connection. Library behavior upon exhaustion varies: **queue requests, open another connection if supported, or fail fast**.

If an initiator exceeds the peer’s advertised limit anyway, the peer handles it as a protocol/implementation error. **There is no rule requiring servers to return HTTP 503** when HTTP/2 stream slots fill up.

### 8.2. Who Sets the Limit and in What Scope?

Servers send `SETTINGS` bounding **client-initiated streams** on that connection. Clients can likewise send `SETTINGS` bounding server-initiated streams where applicable. When the setting is omitted, no explicit HTTP/2 stream cap is imposed by that setting, which **does not mean backend resources are infinite**.

Limits can be **updated mid-connection**; inspect live `SETTINGS` over time rather than relying solely on static config files. Across multiple connections, each connection has its own scope and active stream count.

### 8.3. Long-Lived gRPC Streaming Consumes Slots

A fast unary RPC releases its slot quickly; a **server-streaming, client-streaming, or bidirectional-streaming RPC** can hold a stream open for minutes or hours.

Example:

~~~text
One gRPC HTTP/2 connection:
  MAX_CONCURRENT_STREAMS = 100
  80 bidirectional streams active
  20 unary RPCs in flight
  50 new unary RPCs pending at client

Backend CPU still has headroom,
yet new RPCs can hit deadlines before sending HEADERS.
~~~

Investigate by measuring: **active streams per connection, pending RPC count, time-to-open-stream, RPC deadline, connection pool size, and time backend receives HEADERS**. Raising the limit can simply push queuing onto the backend and spike memory/CPU. Never raise it blindly without a baseline.

### 8.4. Concurrency Differs from Rate Limit

A single connection capped at 20 concurrent streams can still drive thousands of requests/sec if streams finish rapidly. Conversely, 100 long-lived idle streams may consume minimal CPU while exhausting every slot. **Rate limits** typically count requests/time, tokens, tenants, or service policies—not `MAX_CONCURRENT_STREAMS`.

## 9. HTTP/2 Flow Control: Exhausting Windows Differs from Exhausting Stream Slots

HTTP/2 enforces flow control for **`DATA` frames** at two levels:

1. **Per-stream window.**
2. **Connection-wide window.**

Sending `DATA` requires available credit at both levels. The receiver replenishes credit via **`WINDOW_UPDATE`**. This mechanism is separate from TCP receive windows and congestion control.

~~~text
Client                                  Server
  |---- HEADERS stream 1 ---------------->|
  |---- DATA (consumes window) ---------->|
  |---- DATA (consumes window) ---------->|
  |      stream window reaches 0          |
  |      sender pauses sending DATA       |
  |<--- WINDOW_UPDATE stream 1 -----------|
  |---- DATA resumes -------------------->|
~~~

**Accurate interpretation:**

- `SETTINGS_INITIAL_WINDOW_SIZE` adjusts the initial **per-stream** flow-control window, not directly the connection window.
- `WINDOW_UPDATE` on **stream ID 0** updates the **connection window**; on a non-zero stream ID it updates that specific stream’s window.
- The default initial window under HTTP/2 defaults to **65,535 octets**. This is not a cap on total request size; windows advance continuously via updates.
- `SETTINGS_MAX_FRAME_SIZE` bounds maximum accepted frame payload size, distinct from flow-control windows.
- `HEADERS` are not governed by the **`DATA` flow-control window** in the same way, though they remain subject to header/compression/resource limits.
- **`FLOW_CONTROL_ERROR`** is a protocol rule violation, not merely a sender waiting politely for a valid `WINDOW_UPDATE`.

If `DATA` stalls without `RST_STREAM`/`GOAWAY`, inspect **window credit, server body-reading speed, socket receive queues, CPU, TCP receive window, and packet loss**. Raising `MAX_CONCURRENT_STREAMS` will never unblock a receiver that isn’t consuming `DATA`.

### 9.1. HTTP/2 Still Rides on a Single TCP Byte Stream

All HTTP/2 streams share **one TCP connection**. If TCP stalls waiting for retransmission of a lost segment, multiple HTTP/2 streams can suffer head-of-line blocking because TCP enforces in-order byte delivery. Still, seeing TCP retransmissions alone **is not enough to prove** they caused an HTTP timeout: correlate TCP timelines, RTT, flow control, and request deadlines.

## 10. gRPC: HTTP Status, Trailers, and Resets Are Not Synonymous

A standard gRPC RPC runs over HTTP/2, typically using **POST**, headers like `content-type: application/grpc`, and **trailers** carrying the RPC result. In trailers-only responses, no `DATA` message is sent yet a valid RPC outcome exists.

Example:

~~~text
HTTP/2 HEADERS:
  :status: 200
  content-type: application/grpc

HTTP/2 DATA:
  [gRPC message bytes]

HTTP/2 trailing HEADERS + END_STREAM:
  grpc-status: 14
  grpc-message: unavailable
~~~

**HTTP 200 does not mean gRPC OK.** Here, HTTP/2 delivered a response, yet `grpc-status: 14` means **UNAVAILABLE**.

| gRPC status | Code | Diagnostic questions |
| --- | ---: | --- |
| `OK` | 0 | Did the RPC complete per app semantics? |
| `CANCELLED` | 1 | Did client/user/app cancel intentionally? |
| `DEADLINE_EXCEEDED` | 4 | Did deadline expire while queued, on the wire, or in backend? |
| `RESOURCE_EXHAUSTED` | 8 | Which quota, memory limit, pending queue, or server limit triggered? |
| `INTERNAL` | 13 | What errors did backend and library log? |
| `UNAVAILABLE` | 14 | Upstream health, route, transport, or shutdown? |

**Three code sets to report separately:**

- HTTP status, e.g., **200**, **429**, **503**.
- HTTP/2 error code, e.g., **CANCEL**, **REFUSED_STREAM**, **ENHANCE_YOUR_CALM**.
- gRPC status, e.g., **CANCELLED=1**, **DEADLINE_EXCEEDED=4**, **UNAVAILABLE=14**.

A client with a 500 ms deadline might **wait 450 ms for a stream slot**, fail to send `HEADERS` to the server in time, expire, and report `DEADLINE_EXCEEDED`. Another RPC might reach the backend and stall in slow business logic; both yield the same gRPC status yet require entirely different fixes. Measure **RPC created → stream opened → HEADERS sent → backend received → response/trailers**.

## 11. Linux/macOS Diagnostic Commands: Verifying Real h2

Examples use documentation hostnames/IPs only; substitute authorized endpoints. Never run load tests or side-effecting methods solely to gather evidence.

### 11.1. cURL: Verifying Actual HTTP Version

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'
curl --version

# Safe read-only GET, bounded timeouts, no retries.
curl --http2 --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http_version=%{http_version} http=%{http_code} tcp=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

**Important:** `curl --http2` **can fall back to HTTP/1.1** if the server declines `h2`; always inspect `http_version`. A cURL build lacking HTTP/2 support does not prove the endpoint is broken. `http_code=000` is not a real HTTP status—it means no response status arrived during the probe. cURL timings are **cumulative milestones**, not isolated phase durations.

A single GET **cannot test max concurrent streams under load**. To evaluate concurrency limits, inspect `SETTINGS` and active/pending stream telemetry instead of firing bursts at production.

### 11.2. OpenSSL: Confirming ALPN

~~~bash
openssl version

# Preserve SNI and hostname verification on an authorized endpoint.
timeout 12 openssl s_client \
  -connect api.example.test:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error \
  -alpn h2,http/1.1 \
  -brief < /dev/null
~~~

The `timeout` command syntax shown applies to Linux with GNU coreutils; macOS may lack an identical built-in flag. Inspect chosen ALPN, TLS version, and verification result. **`openssl s_client` verifies only TLS/ALPN**—it does not validate HTTP/2 `SETTINGS`, `RST_STREAM`, or RPC outcomes.

### 11.3. Comparing a Single LB Node by IP While Keeping Hostname

~~~bash
# 192.0.2.20 is documentation data only.
curl --http2 --silent --show-error --output /dev/null \
  --resolve api.example.test:443:192.0.2.20 \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http_version=%{http_version} code=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

`--resolve` sets the target TCP IP inside cURL while preserving URL hostname/SNI/`:authority` context. With an HTTP proxy, paths may differ; document it explicitly. Never pass `--insecure` to bypass certificate checks.

### 11.4. TCP Connect Is Insufficient

~~~bash
# Tests TCP/443 only; does not test h2.
nc -vz -w 3 192.0.2.20 443
~~~

If TCP times out, check routes/ACLs/listeners. If TCP succeeds yet cURL fails to negotiate `h2`, move on to ALPN/SNI/proxies.

## 12. Inspecting Frames with nghttp and gRPC Status with grpcurl

When installed and authorized, **`nghttp`** from the `nghttp2` suite prints a frame-level trace of a safe read-only GET:

~~~bash
nghttp -nv https://api.example.test/health
~~~

Illustrative logical output:

~~~text
[send] SETTINGS stream_id=0
[recv] SETTINGS stream_id=0
       SETTINGS_MAX_CONCURRENT_STREAMS = 100
[send] SETTINGS flags=ACK stream_id=0
[send] HEADERS stream_id=1
[recv] HEADERS stream_id=1 :status=200
[recv] DATA stream_id=1 END_STREAM
~~~

This is illustrative data; real formatting varies by version. Missing `nghttp` on a host is purely a missing tool. If the server rejects GET because it needs auth or another path, a request error **does not automatically mean** HTTP/2 negotiation failed.

When authorized to run **`grpcurl`** and server reflection is enabled:

~~~bash
# Only in authorized environments where reflection is enabled.
grpcurl -max-time 5 -vv api.example.test:443 list
~~~

Disabled reflection is normal on many servers; `list` failing **does not prove gRPC transport failed**. For real RPC checks, use a verified read-only method with proper credentials; never run side-effecting calls or write tokens/mTLS private keys into shared logs.

### 12.1. Why a Single GET Misses Concurrency Bottlenecks

A single GET opens just one stream. `SETTINGS_MAX_CONCURRENT_STREAMS` might be 100, and faults appear only when 100 long-lived streams occupy every slot. Single-shot tools continue returning HTTP 200 while production clients queue. Evaluate saturation using **existing telemetry** or **bounded authorized concurrency tests**—never flood production.

## 13. Windows: Separating TCP, TLS, and HTTP/2

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

# TCP connect, not HTTP/2.
Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed

# Use curl.exe instead of PowerShell's curl alias.
curl.exe --version

# Single line to avoid line-continuation errors when copying.
curl.exe --http2 --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --retry 0 --write-out "http_version=%{http_version} code=%{http_code} total=%{time_total}s" "https://api.example.test/health"

Get-NetTCPConnection -RemotePort 443 | Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State
~~~

`Get-NetTCPConnection` lists TCP sockets, **not stream IDs**. Windows `curl.exe` may use Schannel or another TLS backend depending on build; if Linux and Windows differ, compare trust stores, ALPN, proxies, selected IPs, TLS versions, and backend nodes. If `curl.exe --version` lacks HTTP/2 support, `--http2` tests are invalid indicators of server capability.

## 14. Packet Capture and Wireshark: Limits Under TLS Encryption

HTTP/2 usually runs inside TLS, especially TLS 1.3. Network switch/router pcaps reveal TCP/TLS records and timing yet **cannot read `SETTINGS`, `RST_STREAM`, `GOAWAY`, or gRPC trailers** without authorized decryption.

### 14.1. Short Capture on the Right Path

~~~bash
# IP is illustrative only. Cap at 15 seconds or 200 packets.
sudo timeout 15 tcpdump -ni enp3s0 -c 200 -s 256 \
  'tcp and host 192.0.2.20 and port 443'
~~~

Record interface, TCP connection, UTC timestamps, NAT/proxies, packet drops, and snaplen. Captures can expose hostnames, internal IPs, and partial payloads; protect them per organizational policy. **Never export `SSLKEYLOGFILE`/TLS traffic secrets or private keys in production** for ad-hoc decryption.

### 14.2. Wireshark Filters Once HTTP/2 Is Decrypted

~~~text
http2
http2.type == 3
http2.type == 4
http2.type == 7
http2.streamid == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tls
~~~

- `http2.type == 3` matches **`RST_STREAM`**.
- `http2.type == 4` matches **`SETTINGS`**.
- `http2.type == 7` matches **`GOAWAY`**.
- `http2.streamid == 1` is meaningful only when filtered to **a single TCP connection**.
- `tcp.flags.reset == 1` is TCP reset, not `RST_STREAM`.
- `tcp.analysis.retransmission` is a TCP heuristic; it does not by itself pinpoint where packets dropped.
- `tls` shows TLS records only; it does not decrypt HTTP/2 frames.

If captures are undecrypted, seeing no `RST_STREAM` **does not prove no `RST_STREAM` occurred**. Prefer endpoint-level HTTP/2 debug logs/telemetry; any decryption requires formal approval and scope limits.

### 14.3. One-Sided Captures Miss Half the Picture

Client sees `HEADERS` sent yet sees no response. Packets could be lost, proxy queuing, backend slow, flow-control stalled, stream reset, or capture truncated. Cross-check **client/proxy/backend logs**, stream IDs, request IDs, and UTC timestamps; if capturing at both ends, verify capture completeness and NAT/proxy paths.

## 15. Minimum Logs and Timeline to Isolate the Cause

| Measurement point | Fields to collect | Meaning |
| --- | --- | --- |
| Client | ALPN, endpoint, connection/channel ID, stream ID, deadline, queue wait, error | Separates pre-stream vs. post-stream failures |
| Proxy downstream | Connection ID, stream ID, `HEADERS` received time, status, reset source | Confirms request reached the proxy |
| Proxy upstream | Target backend, separate protocol/connection, retry/reset reason, upstream time | Confirms failure sits on proxy→backend leg |
| Backend | Request ID, received time, handler duration, gRPC status, cancel event | Separates slow processing from transport |
| HTTP/2 telemetry | `SETTINGS`, active/pending streams, `GOAWAY` counts, flow-control windows | Pinpoints concurrency or flow-control issues |
| Network | TCP RST/retransmissions, RTT, interface errors, firewall/NAT drops | Checks lower transport layers |

gRPC, Envoy, NGINX, and service meshes use **different metric names**. Match metrics by semantic meaning; never assume “no error” simply because one product lacks another product’s log field.

Example timeline:

~~~text
T0  Client creates RPC
T1  Stream slot available, HEADERS leave client
T2  Proxy receives HEADERS
T3  Backend receives request
T4  Backend produces response
T5  Client receives END_STREAM/trailers

T0→T1: client/connection queuing
T1→T2: transit to proxy
T2→T3: proxy queue/upstream
T3→T4: backend processing
T4→T5: response/flow control/TCP
~~~

If an RPC takes 2 seconds while backend processing took 50 ms, do not assume the backend is slow; check `T0→T1`, `T2→T3`, or `T4→T5`. If backend logs have no matching request, check **whether the client even opened a stream or the proxy forwarded it**, rather than restarting the backend immediately.

## 16. Low-Impact Diagnostic Workflow

### Step 1 — Lock Down Context and Root Symptom

Record hostname, DNS IP, port, proxy, TLS/ALPN, client version, request/RPC method, UTC time, HTTP status, gRPC status, `RST_STREAM`/`GOAWAY` if any, and blast radius. Separate single-request failures from multi-stream connection failures or service-wide outages.

### Step 2 — Verify Connectivity Up to `h2`

Check DNS, IP routes, TCP connect, TLS cert/SNI, and ALPN. If the server chose HTTP/1.1, investigate negotiation first. Once `h2` is negotiated, verify preface/`SETTINGS`/ACK via authorized endpoint logs/traces.

### Step 3 — Separate Connection Failures from Stream Failures

Record TCP RST/FIN, `GOAWAY` `Last-Stream-ID`/error code, and `RST_STREAM` ID/error code/**emitter**. Check whether sibling streams succeed. If only one stream reset, there is no basis to call the connection down.

### Step 4 — Read Stream State and Application Outcome

Did `HEADERS`, `DATA`, `END_STREAM`, and trailers all arrive? How does HTTP status differ from gRPC status? Did the client cancel due to deadline or did the server refuse? Were HTTP 200 response headers followed by an incomplete body?

### Step 5 — Inspect Concurrency and Queues

Check actual advertised `MAX_CONCURRENT_STREAMS`, active streams, pending RPCs, long-lived streaming connections, and connection pools. If requests never sent `HEADERS`, measure `T0→T1` instead of blaming slow backend processing.

### Step 6 — Inspect Flow Control and TCP

If `DATA` stalls without a stream reset, inspect stream/connection `WINDOW_UPDATE`, receive windows, app read pace, TCP loss/retransmissions/RTT, and queues. Never raise stream limits to fix a flow-control stall.

### Step 7 — Intervene Only After a Verified Hypothesis

If adjusting ALPN, max streams, pooling, keepalive, drain policy, proxy upstream, gRPC deadlines, or flow-control windows, save old configs, scope, canary plan, before/after metrics, and rollback. Avoid enabling bulk retries or firing thousands of streams in production.

## 17. Nine Practical Scenarios

### Scenario A — Healthy TLS, Yet ALPN Picks HTTP/1.1

~~~text
TCP connect: succeeded
TLS verify: OK
ALPN client offered: h2, http/1.1
ALPN selected: http/1.1
Browser GET: HTTP 200
gRPC native client: HTTP/2 required
~~~

**Observation:** TLS works, yet this connection **is not using `h2`**. **Hypotheses:** LB/vhost lacks `h2` support, proxy routed to wrong node, client ALPN policy, or different route. Inspect endpoint logs, SNI, ALPN, and target IP. Do not tune max streams when no HTTP/2 connection exists.

### Scenario B — One Stream Receives Client-Initiated CANCEL

~~~text
Connection C7: ALPN=h2, TLS OK
stream 41: RST_STREAM CANCEL from client at T+500ms
stream 43: HTTP 200 and END_STREAM normally
RPC deadline: 500ms
~~~

**Interpretation:** The connection remains healthy; the client likely cancelled stream 41 upon deadline expiry. Compare queue wait, server receipt timestamp, and client cancellation logs. Never write “server crashed” from one `RST_STREAM`.

### Scenario C — REFUSED_STREAM Under Load

Server returns `RST_STREAM REFUSED_STREAM` for some new streams while older streams finish. **Hypotheses:** capacity, protocol policy, or concurrency limits. Check live `SETTINGS`, active/half-closed streams, connection counts, and server logs. Never retry side-effecting RPCs blindly without idempotency and proof the request never reached upstream.

### Scenario D — 100 Streaming RPCs Occupy All Slots

Server advertises `MAX_CONCURRENT_STREAMS=100`. 100 bidirectional streams stay open while 40 new unary RPCs wait at the client, and backend CPU remains low.

**Interpretation:** Strong basis for **concurrency saturation/queuing**, though it does not automatically mean the max limit is misconfigured. Measure pending-to-open time, client pooling, deadlines, and backend receipt times; isolating long-lived streams or controlled pooling may be needed.

### Scenario E — DATA Stalls Due to Flow Control

An upload stream stays open with no `RST_STREAM`/`GOAWAY`; telemetry shows stream window at 0, slow receiver reads, and stalled `WINDOW_UPDATE`s.

**Interpretation:** Suspected **flow-control stall**. Inspect receive buffers, app read loops, and connection windows. Raising `MAX_CONCURRENT_STREAMS` cannot help a stream out of window credit.

### Scenario F — GOAWAY NO_ERROR During Deployment

Server sends `GOAWAY NO_ERROR last-stream-id=87`, in-flight streams finish cleanly, client opens a new connection, and RPC failures do not spike.

**Interpretation:** Matches **graceful drain**. Monitor stream outcomes and reconnects; do not declare an outage without user-facing impact.

### Scenario G — ENHANCE_YOUR_CALM from `too_many_pings`

Proxy/server logs debug info `too_many_pings` and `GOAWAY ENHANCE_YOUR_CALM`. gRPC clients send `PING` even when idle, getting repeatedly disconnected and reconnecting.

**Hypothesis:** Keepalive configuration violates peer policy. Compare ping intervals, permit-without-calls, minimum receive intervals, connection age, and LB idle settings. Do not increase `PING` frequency to fix it.

### Scenario H — HTTP 200, gRPC UNAVAILABLE

Response headers carry `:status=200`, trailers carry `grpc-status: 14`. Proxy upstream logs show backend unavailable.

**Interpretation:** HTTP/2 delivered the response, yet the RPC failed. Investigate upstream connectivity, backend health, retries, deadlines, and request IDs instead of treating HTTP 200 as success.

### Scenario I — TCP Reset Fails Multiple Streams

A connection carrying streams 1, 3, and 5 receives a TCP RST; no decrypted `GOAWAY`/`RST_STREAM` is observed. All three RPCs fail with transport errors.

**Bounded conclusion:** Failure occurred at the TCP connection level; there is no evidence to claim HTTP/2 `PROTOCOL_ERROR` or that the server sent three `RST_STREAM` frames. Find the reset source, proxy/NAT policies, dual-ended TCP captures, and endpoint logs.

## 18. Handoff-Ready Log Template

~~~text
Incident ID / recorder:
UTC time / failure window / impact scope:
Client runtime/TLS library, proxy/VPN:
Hostname, SNI, resolved DNS IP, TCP source/destination:
Frontend connection C1; backend connection C2 (if applicable):
TLS version, actual negotiated ALPN:
HTTP/2 preface/SETTINGS/ACK verified?
Peer-advertised MAX_CONCURRENT_STREAMS, timestamp:
Active streams / pending RPCs / connection pool:
Stream IDs per connection, open/half-closed/closed:
HEADERS/DATA/END_STREAM and trailers:
RST_STREAM: code, emitter, timestamp:
GOAWAY: Last-Stream-ID, error code, debug info:
TCP FIN/RST/retransmissions, source, timestamps:
Connection/stream flow-control windows and WINDOW_UPDATE:
Separate HTTP status, gRPC status, and messages:
RPC deadline, client cancellation, retry policy:
Backend received time / processing / proxy upstream error:
Capture/log location, capture quality, UTC offset:
Observations E1/E2/E3, hypotheses H1/H2:
Low-impact test and control results:
Approved change, previous config, rollback plan:
Bounded conclusion and next steps:
~~~

**Example verifiable conclusion:**

> From 02:10–02:15 UTC, client A negotiated ALPN `h2` with proxy P. P advertised `MAX_CONCURRENT_STREAMS=100`; client telemetry shows 100 active long-lived streams and 37 pending unary RPCs. Those RPCs expired on deadline before P received `HEADERS`. Evidence supports slot queuing/saturation on connection A→P, without proving slow backend processing. Inspect connection pooling and streaming RPC distribution before altering limits.

Never write “HTTP/2 broken system-wide” from a single `GOAWAY` or HTTP 503. Tie every conclusion to connection, stream, timestamp, and metrics.

## 19. Self-Assessment Exercises and Answers

### Exercise 1 — Does ALPN Mean HTTP/2 Works?

TLS verification passes, ALPN picks `http/1.1`; gRPC client reports HTTP/2 required. Next step?

**Answer:** Check SNI/ALPN, HTTP/2 config on listener/proxy, target IP/LB node, and client support. TLS success does not prove `h2`.

### Exercise 2 — Does RST_STREAM Close TCP?

Stream 11 receives `RST_STREAM CANCEL`, while stream 13 still receives a complete HTTP 200 on the same connection. Conclusion?

**Answer:** Evidence shows only stream 11 reset; the connection stays active. Investigate why the emitter cancelled.

### Exercise 3 — Does Exhausting Two Slots Always Return HTTP 503?

Server sets `MAX_CONCURRENT_STREAMS=2`; streams 1 and 3 are open when a third request arrives. Must the server return HTTP 503?

**Answer:** No. The client may queue or open another connection per design. HTTP 503 is not a mandatory protocol behavior for this setting.

### Exercise 4 — Does HTTP 200 Mean gRPC OK?

RPC returns HTTP `:status=200` yet `grpc-status: 8`.

**Answer:** RPC failed with gRPC **`RESOURCE_EXHAUSTED`**; HTTP status and gRPC status are separate code spaces.

### Exercise 5 — How Do Long-Lived Streams Impact Unary Calls?

100 long-lived streams occupy a connection capped at 100, and new unary RPCs time out on deadline before the backend receives `HEADERS`.

**Answer:** Consistent with client/connection slot saturation/queuing; measure stream-slot wait, pending RPCs, pooling, and deadlines. Do not conclude backend CPU is saturated.

### Exercise 6 — Flow Control or Packet Loss?

Stream stays open with window 0, no `WINDOW_UPDATE` arriving, and TCP remains connected.

**Answer:** Prioritize HTTP/2 flow control and receiver DATA consumption speed; there is no evidence of network packet loss yet.

### Exercise 7 — Is GOAWAY During Rollout an Error?

Server emits `GOAWAY NO_ERROR`, clients reconnect, and all RPCs finish cleanly.

**Answer:** Consistent with graceful draining; monitor `Last-Stream-ID`, reconnects, and error rates rather than declaring an outage solely from `GOAWAY`.

### Exercise 8 — REFUSED_STREAM and Retrying Payment Calls

Proxy emits `REFUSED_STREAM`; the request is a side-effecting POST. Should you retry multiple times immediately?

**Answer:** Not yet. Verify whether the request reached the backend, idempotency guarantees, retry policy, and hop semantics. Never amplify load or duplicate writes on guesswork.

### Exercise 9 — Wireshark Sees No RST_STREAM

A TLS 1.3 pcap shows only Application Data with no HTTP/2 decode. Does that prove no `RST_STREAM` occurred?

**Answer:** No. HTTP/2 frames are encrypted; inspect endpoint logs/traces or authorized decrypted captures.

### Exercise 10 — TCP RST vs. GOAWAY

A TCP connection resets and three streams fail; no decrypted `GOAWAY` is seen. Can you log `GOAWAY PROTOCOL_ERROR`?

**Answer:** No. Evidence only shows a TCP reset, not `GOAWAY` or an HTTP/2 error code. Obtain logs and dual-ended captures.

### Exercise 11 — SETTINGS_TIMEOUT vs. DEADLINE_EXCEEDED

Server waits too long for `SETTINGS` ACK and reports `SETTINGS_TIMEOUT` on the connection. Does that equal an RPC returning gRPC `DEADLINE_EXCEEDED`?

**Answer:** No. `SETTINGS_TIMEOUT` is an HTTP/2 connection error; `DEADLINE_EXCEEDED` is a per-RPC gRPC status. They may interact via library error mapping, yet are not synonymous.

### Exercise 12 — HTTP 200 Followed by RST_STREAM

Client receives `HEADERS` HTTP 200 and then `RST_STREAM INTERNAL_ERROR` before `END_STREAM`. Did the request succeed?

**Answer:** No. The response did not terminate properly; inspect `DATA`/trailers, reset source, backend/proxy logs, and application state.

## 20. Pre-Conclusion and Pre-Change Checklist

- [ ] Recorded specific endpoint/SNI/ALPN/IP, UTC timestamp, connection, and stream.
- [ ] Separated DNS/IP/TCP/TLS from HTTP/2 framing and gRPC application logic.
- [ ] Verified **actually negotiated** ALPN, not just cURL `--http2`.
- [ ] Distinguished `h2`/TLS from `h2c`/cleartext and avoided sending mismatched protocols.
- [ ] Checked preface/`SETTINGS`/ACK when authorized endpoint traces exist.
- [ ] Separated stream ID, `HEADERS`/`DATA`/`END_STREAM`, `RST_STREAM`, and `GOAWAY`.
- [ ] Separated stream-level `RST_STREAM` from connection-level TCP RST.
- [ ] For `GOAWAY`, recorded `Last-Stream-ID`, error code, drain policy, and RPC outcomes.
- [ ] For concurrency issues, checked `MAX_CONCURRENT_STREAMS` **per connection**, active/pending counts, and long-lived streams.
- [ ] Did not confuse stream slots with `DATA` flow-control windows or TCP receive windows.
- [ ] When `DATA` stalled, checked `WINDOW_UPDATE`, readers, queues, and packet loss.
- [ ] For gRPC, recorded HTTP status, gRPC status/trailers, deadlines, and cancellations separately.
- [ ] Separated frontend vs. backend connections and proxy reset reasons.
- [ ] Kept in mind TLS 1.3 encrypts HTTP/2 frames; raw pcaps cannot prove frame presence or absence.
- [ ] Did not enable bulk retries, raise max streams, tune keepalive PING, or disable TLS verification by guesswork.
- [ ] Bounded captures/logs, protected metadata/tokens, and chose low-impact probes.
- [ ] For any change, prepared baseline, canary, success criteria, and rollback.

**Lesson conclusion:** diagnosing HTTP/2 requires separating **`h2` negotiation**, **connection-wide state**, **per-stream state**, **concurrency limits**, and **HTTP/gRPC outcomes**. One `RST_STREAM` does not reset TCP; `GOAWAY NO_ERROR` may simply be normal draining; `MAX_CONCURRENT_STREAMS` caps active streams **per connection**, distinct from flow control and backend capacity. Reading frame-level logs, queue/flow-control metrics, request timelines, and proxy/backend legs pinpoints the exact cause without guessing config changes.
