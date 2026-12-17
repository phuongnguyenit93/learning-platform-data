# Correlating gRPC Status, Deadlines, and HTTP/2 Errors

A gRPC API returns HTTP `200` at a reverse proxy, yet the client receives `UNAVAILABLE`. Another call fails with `DEADLINE_EXCEEDED` while server logs indicate the business operation succeeded. Inspecting a capture, an operator spots HTTP/2 `RST_STREAM` and assumes it is a gRPC status emitted by the application. These three phenomena can be related, yet **they are not synonymous**: HTTP status, gRPC status, deadlines, and HTTP/2 stream/connection errors operate at different layers.

This lesson belongs to the **HTTP and gRPC** chapter of the **NETWORK_TROUBLESHOOTING** module. It walks through tracing an RPC from DNS, IP, TCP/TLS, and HTTP/2 up to gRPC messages; checking statuses in headers/trailers, deadline budgets, stream resets, and server-side outcomes. Learners combine measurement tools, logs, and packet captures to isolate root causes **instead of guessing timeout, route, or proxy adjustments**.

> **All examples are simulated.** `api.example.test` is a documentation hostname, and `10.20.30.40` is an illustrative internal IP. Service names, RPC paths, timestamps, and statuses in this lesson are not live system measurements. Run commands only against authorized services, and never paste tokens, security metadata, or sensitive payloads into public logs.

## 1. Reading an RPC Layer by Layer

In standard deployments, native gRPC runs over **HTTP/2**, usually protected by **TLS**. A request like `example.orders.v1.OrderService/GetOrder` crosses components with distinct responsibilities:

~~~mermaid
flowchart LR
    C["gRPC client"] --> D["DNS / target address"]
    D --> T["TCP and TLS + ALPN h2"]
    T --> H["HTTP/2 stream"]
    H --> P["Gateway / proxy / LB"]
    P --> S["gRPC server handler"]
    S -. "gRPC trailers / response" .-> P
    P -. "HTTP/2 frames" .-> C
~~~

| Layer | Data to observe | What can it prove? | Does not prove on its own |
| --- | --- | --- | --- |
| **DNS** | QNAME, A/AAAA, resolver, chosen IP | Name resolved per current view | TCP/HTTP/2/gRPC work |
| **IP / TCP** | Next hop, SYN/SYN-ACK/ACK, RST, retransmissions | TCP reachability to IP:port and connection state | Valid TLS or service method exists |
| **TLS / ALPN** | SNI, certificate, TLS alerts, ALPN `h2` | TLS to endpoint and HTTP/2 negotiated on success | RPC returned `OK` |
| **HTTP/2** | `HEADERS`, `DATA`, trailers, `RST_STREAM`, `GOAWAY` | How the stream/connection opened, carried data, and closed | Business payload succeeded |
| **gRPC** | `grpc-status`, `grpc-message`, application messages | RPC result per gRPC model | DB commit succeeded unless guaranteed by logic |
| **Application/DB** | Request ID, method, logs, transaction ID, side effects | What the handler executed and whether it committed | Response definitely reached the client |

An HTTP/2 stream can terminate **before the server emits gRPC trailers**. The client still surfaces an RPC error to its caller, yet that code may be **synthesized by the client library from a transport error**, rather than a `grpc-status` emitted by the application server. This is one of the most important distinctions in gRPC troubleshooting.

### What Does a Native gRPC Request Look Like?

Illustrative view at the HTTP/2 layer:

~~~text
Client -> Server: HTTP/2 HEADERS
  :method: POST
  :scheme: https
  :authority: api.example.test
  :path: /example.orders.v1.OrderService/GetOrder
  content-type: application/grpc
  te: trailers
  grpc-timeout: 2S                       (if sent by client)

Client -> Server: HTTP/2 DATA
  gRPC message framing + protobuf payload (illustrative)
Client -> Server: END_STREAM after request finishes

Server -> Client: HTTP/2 HEADERS
  :status: 200
  content-type: application/grpc
Server -> Client: HTTP/2 DATA
  gRPC message framing + response
Server -> Client: HTTP/2 trailing HEADERS, END_STREAM
  grpc-status: 0
~~~

Typical gRPC `DATA` payloads carry message framing consisting of a 1-byte compression flag, a 4-byte message length (network byte order), and payload bytes. It is **not** an ordinary HTTP JSON body even though HTTP tools observe port 443. In streaming RPCs, one HTTP/2 stream carries **multiple gRPC messages** and outlives a single unary request/response.

## 2. Why Can HTTP 200 Still Be a Failed RPC?

In standard gRPC, HTTP **`:status: 200`** typically indicates the HTTP/2 layer served a gRPC response. The **application-level outcome of the RPC** must be read from `grpc-status`, usually in HTTP/2 **trailers**.

~~~text
HTTP/2 HEADERS
  :status: 200
  content-type: application/grpc
HTTP/2 trailing HEADERS + END_STREAM
  grpc-status: 14
  grpc-message: dependency%20unavailable
~~~

The outcome above is **gRPC `UNAVAILABLE`**, **not a successful RPC**, despite HTTP code 200.

### Two Common gRPC Response Forms

1. **Headers + DATA + trailers:** the server sends initial headers, optionally zero or more gRPC messages, and ends with trailing headers containing `grpc-status`. Even failing RPCs can emit `DATA` before failing, especially when streaming.
2. **Trailers-only response:** the server returns a single header block carrying gRPC error metadata and immediately closes the stream **with no `DATA` messages**. Tools may show the error code in that sole header block rather than separate trailers. Do not assume every RPC must have two header blocks.

Properly interpreting a gRPC response requires checking **`:status`, `content-type`, `grpc-status`, error message, and whether the stream closed cleanly**.

| Observation | Valid interpretation | Premature claim to avoid |
| --- | --- | --- |
| HTTP/2 `200`, `grpc-status: 0`, stream finished | RPC succeeded per protocol at measured endpoint | DB definitely committed if business logic doesn’t guarantee it |
| HTTP/2 `200`, `grpc-status: 14` | Endpoint emitted `UNAVAILABLE`, or an intermediate gRPC layer generated it | TCP definitely failed |
| HTTP/2 `200`, `grpc-status: 4` | RPC reported `DEADLINE_EXCEEDED` | Server definitely did no work or wrote no data |
| HTTP/2 `200`, **missing** `grpc-status`, abnormal stream end | Response likely incomplete per gRPC spec | Server actually returned `OK` |
| HTTP `502/503/504` from proxy, no trailers | HTTP/proxy/transport error needing investigation; client library may map to a gRPC code | Application server explicitly returned that gRPC status |
| HTTP/2 `RST_STREAM` before trailers | Stream was reset, possibly by client, server, or proxy | HTTP/2 reset code equals gRPC status code |
| TCP connection closed or HTTP/2 `GOAWAY` | Connection impacted; affected streams depend on timing and ID | Every RPC on the connection failed identically |

If HTTP status is **not 200**, gRPC clients may apply **fallback mapping rules** from HTTP status to gRPC status when `grpc-status` is absent. Those rules support graceful intermediary error handling, **not** an equivalence saying `HTTP 503 = all gRPC UNAVAILABLE` or `HTTP 504 = all DEADLINE_EXCEEDED`. The code surfaced to the client also depends on the library, timing, and error type.

### Why Are `curl -I` or `GET /` Invalid gRPC Tests?

Native gRPC uses `POST` to `/package.Service/Method` with `content-type: application/grpc`, length-prefixed framing, and HTTP/2 trailers. `curl -I` sends HEAD and `curl https://host/` sends GET without gRPC framing; getting `HTTP 404` or `405` from those probes **does not prove** the gRPC method is broken. Use a **real gRPC client**, `grpcurl` with schema/reflection, or real RPC telemetry.

## 3. Reading the gRPC Status Table Accurately

gRPC statuses have numeric codes and names. Below are **gRPC status codes**, distinct from HTTP status codes and HTTP/2 error codes.

| Code | gRPC Name | Meaning and investigation path |
| ---: | --- | --- |
| **0** | `OK` | RPC reported successful |
| **1** | `CANCELLED` | RPC cancelled; client aborted, context cancelled, or upstream disconnected |
| **2** | `UNKNOWN` | Unclassified error; possibly exception or transport error conversion |
| **3** | `INVALID_ARGUMENT` | Invalid input independent of current system state |
| **4** | `DEADLINE_EXCEEDED` | Call deadline expired before client received a successful outcome |
| **5** | `NOT_FOUND` | Requested entity does not exist per API semantics |
| **6** | `ALREADY_EXISTS` | Entity being created already exists |
| **7** | `PERMISSION_DENIED` | Caller authenticated yet lacks policy permission for operation |
| **8** | `RESOURCE_EXHAUSTED` | Quota, memory, resource limit, or rate limit exhausted per implementation |
| **9** | `FAILED_PRECONDITION` | System state does not satisfy precondition for operation |
| **10** | `ABORTED` | Transaction aborted due to concurrency/conflict; handle at transaction level |
| **11** | `OUT_OF_RANGE` | Operation exceeded valid input range |
| **12** | `UNIMPLEMENTED` | Method, service, or behavior unsupported |
| **13** | `INTERNAL` | System invariant violation or internal protocol handling error |
| **14** | `UNAVAILABLE` | Service temporarily unavailable; possibly upstream/network/endpoint |
| **15** | `DATA_LOSS` | Unrecoverable data loss or corruption per system semantics |
| **16** | `UNAUTHENTICATED` | Missing or invalid authentication credentials |

Do not conflate commonly confused pairs:

- **`UNAUTHENTICATED` (16) vs. `PERMISSION_DENIED` (7):** one concerns **identity authentication**, the other **authorization**; HTTP 401/403 are related signals only when a gateway is involved.
- **`INVALID_ARGUMENT` (3) vs. `FAILED_PRECONDITION` (9):** inherently invalid input differs from unmet system state preconditions.
- **`CANCELLED` (1) vs. `DEADLINE_EXCEEDED` (4):** explicit client/context cancellation differs from deadline budget exhaustion; server logs may record `CANCELLED` when the client disconnects upon deadline expiry.
- **`UNAVAILABLE` (14) vs. `RESOURCE_EXHAUSTED` (8):** temporary service unavailability differs from resource/quota exhaustion; both can traverse proxies yet require proper logs and metadata.
- **`DEADLINE_EXCEEDED` (4) vs. `HTTP 504 Gateway Timeout`:** one is a gRPC status, the other an HTTP response emitted by an HTTP/gateway layer. They can co-occur yet are not necessarily the same event.

A gRPC code returned by the **application server** differs from one **synthesized by the client library** after a timeout or connection reset. Attributing responsibility requires logs from **both client and server**, plus proxy or load balancer state if present.

## 4. Deadlines, Timeouts, and Cancellation

A **deadline** is the time limit a client allows for an RPC to finish. Some SDKs accept relative timeouts and convert them locally into an absolute deadline; across call chains, deadline/remaining-time budgets can propagate downstream.

Example of a client configured with a **500 ms** deadline:

~~~text
T=0 ms    Client starts RPC
T=25 ms   Client resolves DNS, picks existing or opens new connection
T=50 ms   Request reaches gateway
T=100 ms  Upstream receives request, waits in queue
T=450 ms  Handler still processing
T=500 ms  Client hits deadline, returns DEADLINE_EXCEEDED
T=540 ms  Server finishes operation and logs OK
~~~

Key takeaway: **client deadline expiry does not prove the server produced no side effects**. The server may finish after the client stops waiting, or commit before a slow/lost response arrives. Therefore, retrying a write call without an **idempotency key** or deduplication mechanism can create duplicates.

### What Does `grpc-timeout` Mean on HTTP/2?

Native gRPC can send the header:

~~~text
grpc-timeout: 2S
grpc-timeout: 500m
grpc-timeout: 150u
~~~

Format consists of **1–8 decimal digits** followed by a unit:

| Unit | Meaning | Example |
| --- | --- | --- |
| `H` | Hours | `1H` = 1 hour |
| `M` | Minutes | `2M` = 2 minutes |
| `S` | Seconds | `2S` = 2 seconds |
| `m` | Milliseconds | `500m` = 500 ms |
| `u` | Microseconds | `150u` = 150 µs |
| `n` | Nanoseconds | `1000n` = 1 µs |

Distinguish **`M` (minutes)** from **`m` (milliseconds)**. This is a **relative wire timeout**, not an absolute timestamp. When propagating deadlines across hops, gRPC frameworks typically subtract elapsed time and forward remaining timeout. This helps avoid clock skew if done properly, yet requires verifying **library, proxy, and propagation settings**; never assume every intermediary preserves the header and budget.

### Deadlines Differ from Other Timeouts

| Limit | Where applied | What to observe |
| --- | --- | --- |
| **gRPC deadline** | Client RPC and propagated context | Deadline/remaining budget, client status, context cancellation |
| **Connection timeout** | DNS/TCP/TLS during setup | Did TCP/TLS finish? Is the client reusing connections? |
| **Proxy request timeout** | Gateway calling upstream or waiting for full response | HTTP 504/503, `upstream_reset_reason`, request duration, proxy logs |
| **Idle timeout** | Connection or stream idle too long | HTTP/2 `GOAWAY`, `RST_STREAM`, TCP FIN/RST, proxy timers |
| **Server handler timeout** | App logic, DB, downstream APIs | Handler logs, DB timeouts, resource queues |
| **Keepalive / HTTP/2 PING policy** | Idle connections or excessive pings | `GOAWAY`/debug data, keepalive policy, transport logs |

A failure happening consistently around **30 seconds** does not automatically prove a 30-second gRPC deadline: it could equally be a proxy route timeout, idle timeout, DB statement timeout, or client LB timeout. Record **both duration and the component emitting the failure**.

### Cancellation When the Client Gives Up

When a client cancels or its deadline expires, the gRPC runtime can signal cancellation to the server via HTTP/2 stream reset and server context cancellation. Handlers should check cancellation and abort unnecessary work where safe, yet an in-flight DB write or external system call **does not automatically roll back** just because the client stopped waiting. In streaming, a cancellation terminates the whole RPC stream even if earlier messages succeeded.

## 5. Examples Comparing the Three Status Spaces

### Case 1: HTTP 200 and gRPC UNAVAILABLE

~~~text
Gateway access log:
  :status = 200, content-type = application/grpc
  grpc-status = 14, stream completed normally
Client log:
  code = UNAVAILABLE, method = GetOrder, elapsed_ms = 85
Server gRPC log:
  service dependency unavailable
~~~

**Interpretation:** HTTP/2 delivered a gRPC response, yet the RPC returned `UNAVAILABLE`. Looking only at HTTP 200 misses the outage. Determine whether `grpc-status: 14` originated at the application server or a gRPC proxy, correlating request ID and dependency logs. Do not blame DNS/TCP when those layers succeeded for this exact session.

### Case 2: Gateway HTTP 504 Without gRPC Trailers

~~~text
Gateway:
  response_code=504, response_flags=upstream_timeout
  grpc-status trailer: absent
Client:
  status=UNAVAILABLE or another library-derived status
Server:
  no completed response observed at gateway
~~~

**Interpretation:** The gateway timed out at its layer and emitted HTTP 504 before receiving gRPC trailers. Do not record “server returned gRPC `DEADLINE_EXCEEDED`” without seeing `grpc-status: 4` from the server. Specific log flags vary by proxy; inspect the **actual reason** at the proxy, timeout thresholds, and when `HEADERS`/`RST` were sent.

### Case 3: Client DEADLINE_EXCEEDED While Server Logs OK

~~~text
Client: deadline=300 ms, status=DEADLINE_EXCEEDED, duration=301 ms
Gateway: queue=140 ms, upstream=170 ms
Server: handler duration=170 ms, status=OK
~~~

**Interpretation:** End-to-end duration from the client’s view can exceed the deadline even when the handler runs in under 300 ms. Compare timestamps, queuing, connect times, retries, backpressure, and overhead. Server logging `OK` **does not guarantee the client received the response**. For side-effecting RPCs, check transaction state/idempotency before retrying.

### Case 4: HTTP/2 RST_STREAM Without Server gRPC Status

~~~text
Client -> Proxy: gRPC request sent on stream 17
Proxy -> Client: HTTP/2 RST_STREAM, error = CANCEL
Client runtime: RPC aborted / CANCELLED / UNAVAILABLE (context-dependent)
Server gRPC trailers: absent in this observed stream
~~~

**Interpretation:** `CANCEL` is an **HTTP/2 error code**, not proof the server emitted `grpc-status: 1`. Identify **who sent the reset, why, and when**; also check whether the reset came from the client itself due to deadline/cancel or from the proxy when upstream closed.

## 6. HTTP/2 RST_STREAM, GOAWAY, and HTTP Status: Never Mix Error Codes

HTTP/2 multiplexes multiple **streams** on one **connection**. One stream maps to one gRPC RPC in standard native gRPC. HTTP/2 frames have distinct scopes:

| Frame / event | Scope | Key point |
| --- | --- | --- |
| `HEADERS` | Stream | Carries request/response headers or trailers; may close stream with `END_STREAM` |
| `DATA` | Stream | Carries gRPC message framing/bytes; multiple `DATA` frames can hold one or multiple messages |
| `RST_STREAM` | **Single stream** | Abnormally ends or actively cancels a stream, carrying an HTTP/2 error code |
| `GOAWAY` | **Connection** | Signals no new streams accepted on connection; carries `last-stream-ID` and error code |
| `WINDOW_UPDATE` | Stream or connection | Grants send credit per HTTP/2 flow-control window |
| `PING` | Connection | Monitors/maintains liveness at the HTTP/2 layer |
| TCP FIN/RST | TCP connection | Closes or resets underlying transport connection, affecting all active HTTP/2 streams on it |

**`RST_STREAM` does not automatically disrupt sibling RPCs on the same HTTP/2 connection.** It affects only that stream. Conversely, a TCP RST or fatal `GOAWAY` affects multiple RPCs or prevents opening new streams.

### 6.1. HTTP/2 Error Codes Are Not gRPC Status Codes

| HTTP/2 error code | Hex value | Typical context |
| --- | --- | --- |
| `NO_ERROR` | `0x0` | Clean protocol/control termination; not automatically gRPC OK |
| `PROTOCOL_ERROR` | `0x1` | HTTP/2 rule, frame, or protocol handling violation |
| `INTERNAL_ERROR` | `0x2` | Unspecified HTTP/2 implementation failure |
| `FLOW_CONTROL_ERROR` | `0x3` | HTTP/2 flow-control rule violation |
| `REFUSED_STREAM` | `0x7` | Stream refused before processing per HTTP/2 semantics; check node/proxy |
| `CANCEL` | `0x8` | Stream cancelled, by client, proxy, or server depending on packet direction |
| `ENHANCE_YOUR_CALM` | `0xb` | Peer signals excessive behavior/load, e.g., pings/quotas/policy |

These are **HTTP/2 codes**—never map `0x8` straight to gRPC `RESOURCE_EXHAUSTED (8)` or `0x1` to gRPC `CANCELLED (1)`. HTTP/2 `CANCEL` and gRPC `CANCELLED` share general meaning yet **are not identical in origin or error mapping**.

When analyzing a reset:

1. Record **stream ID**, connection/5-tuple, timestamp, and direction of `RST_STREAM`.
2. Determine **reset originator**: client, proxy, or server; intermediaries may translate one reset into a new reset on the adjacent connection.
3. Read the HTTP/2 error code in its proper code space and check if a complete `grpc-status` arrived **beforehand**.
4. Correlate client deadline/cancellation, proxy timeouts, server logs, keepalive, flow control, and network events.

### 6.2. GOAWAY and Last-Stream-ID

When a peer sends `GOAWAY`, it informs the counterpart to stop creating new streams on that connection, accompanied by **`Last-Stream-ID`**, the highest stream ID the peer may have processed per HTTP/2 rules. Example:

~~~text
Server -> Client: GOAWAY
  last_stream_id = 31
  error_code = NO_ERROR
~~~

This can simply be part of **graceful shutdown / connection draining**, not an outage. Client-initiated streams with ID **greater than 31** in that context were not processed per `GOAWAY` semantics and may be retried on a fresh connection per policy. For streams with ID **less than or equal to 31**, `GOAWAY` **does not** confirm they succeeded; inspect each stream’s outcome/trailers. Before retrying side-effecting RPCs, assess whether execution happened, idempotency, and application retry policies.

If a gateway sends `GOAWAY` with `ENHANCE_YOUR_CALM` and debug data like `too_many_pings` (implementation-specific), inspect client/server **keepalive/`PING` intervals**, quotas, or abuse limits. Never raise ping frequency to “fix idle connections” when the peer is actively rejecting excessive pings.

### 6.3. HTTP/2 Flow Control Can Also Slow Down RPCs

HTTP/2 uses **per-stream and connection-level flow control** via `WINDOW_UPDATE`, distinct from:

- **TCP receive window:** TCP socket buffering capacity;
- **TCP congestion window:** congestion-control limits;
- **gRPC/app:** handler speed, message reading pace, queues, and deadlines.

If the HTTP/2 window stays closed because the receiver/app isn’t reading data, `DATA` pauses even while TCP stays healthy. On large streaming RPCs, backpressure drives up elapsed time until **deadlines expire**. Never conclude cause solely from `WINDOW_UPDATE` presence/absence; inspect stream and connection window states, `Recv-Q`, app read rates, and sender/receiver metrics.

## 7. gRPC Status in Streaming: Succeeding Messages Do Not Mean RPC Success

Unary RPCs have one request message and one response message. In **server streaming**, **client streaming**, or **bidirectional streaming**, one stream transfers multiple messages before a final outcome:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    C->>S: HEADERS + request
    S-->>C: Response message 1
    S-->>C: Response message 2
    S-->>C: Response message 3
    Note over C,S: Data source read error or deadline expired
    S-->>C: Trailers grpc-status=13 (INTERNAL)
~~~

Receiving three messages **does not mean the RPC finished `OK`**. The final outcome here is `INTERNAL`. Depending on the API, the app may already have processed or displayed partial data before the error; if atomicity is required, business logic must define how partial results are handled.

When a stream is cancelled:

- The client may send `RST_STREAM CANCEL` instead of waiting for server trailers.
- The server observes context cancellation and stops generating subsequent messages, yet earlier messages may already have reached the client.
- Long-lived streaming RPCs must balance **overall RPC deadline**, heartbeats/keepalive, whether data is actually being read, and proxy idle timeouts. Do not merely bump deadlines while ignoring stuck readers/producers.

In **gRPC-Web**, browsers do not consume native HTTP/2 trailers the exact same way native gRPC clients do; some responses encode trailer info inside the gRPC-Web protocol payload. **Do not apply native gRPC-over-HTTP/2 diagrams mechanically** to gRPC-Web, REST transcoding, or HTTP/1.1 gateways.

## 8. Diagnostic Toolkit: Right Probe, Right Layer

### 8.1. Verify DNS, TCP, TLS, and ALPN Before Blaming gRPC

On Linux or systems with corresponding tools:

~~~bash
# Query actual endpoint address; use an authorized hostname.
dig api.example.test A
dig api.example.test AAAA

# Inspect expected route to an authorized internal IP:
ip route get 10.20.30.40

# Check TCP only; never conclude HTTP/2/gRPC from nc:
nc -vz -w 3 10.20.30.40 443

# Check TLS, SNI, and ALPN h2; output varies by OpenSSL version:
openssl s_client -connect 10.20.30.40:443 \
  -servername api.example.test -alpn h2 -brief < /dev/null
~~~

**ALPN `h2`** shows HTTP/2 was negotiated over TLS on the test connection; it does **not** prove the gRPC method exists or `grpc-status=0`. If an internal environment uses `h2c` (HTTP/2 cleartext), that is a different design from TLS/`h2`; never switch production connections to plaintext for diagnostics. If `curl`/SDKs use a proxy or pick a different IPv6/CDN IP, an `openssl` test to an illustrative IP is not fully representative; record actual IP/hostname/SNI/connection.

### 8.2. Using `grpcurl` to Inspect Status, Headers, and Trailers

`grpcurl` is a gRPC client tool that uses **server reflection** or `.proto`/protoset files to discover schemas and methods. Examples using reflection when the server **allows it**:

~~~bash
# List services advertised by server reflection (if enabled).
grpcurl -v -max-time 5 api.example.test:443 list

# Example method call with an available schema; orders.proto must be
# a proto you own/are authorized to use, matching endpoint package/service.
grpcurl -v -max-time 5 \
  -import-path ./protos -proto orders.proto \
  -d '{"order_id":"demo-123"}' \
  api.example.test:443 example.orders.v1.OrderService/GetOrder
~~~

`-v` displays headers, trailers, timings, and errors depending on tool version. `-max-time 5` bounds the probe duration and **does not replace** verifying the application’s actual deadline. `orders.proto` and method names are **illustrative**; do not create or read repo files outside this task’s scope. If server reflection is disabled and `list` fails with `UNIMPLEMENTED`, **that does not mean the business API does not exist**; obtain schemas provided by the service owner.

If the server uses an enterprise CA, pass the **approved** public CA certificate via the proper flag, e.g.:

~~~bash
# CA file is the trusted CA certificate, NOT a private key.
grpcurl -v -cacert /path/to/approved-ca.pem \
  -max-time 5 api.example.test:443 list
~~~

Use `-plaintext` strictly against endpoints **intentionally deployed as h2c in trusted environments** with owner approval; never use `-insecure` or skip hostname verification to claim the system works securely. If the RPC requires an auth token, obtain it via approved security procedures and avoid pasting tokens into docs, screenshots, or shared shell histories.

### 8.3. Test with the Real Client and Trace by Request ID

A passing `grpcurl` test does not guarantee the production app succeeds if settings differ in:

- Deadlines, retries, backoff, connection pooling, keepalive, and max concurrent streams.
- SNI/`:authority`, service mesh, mTLS, and CA trust stores.
- DNS resolvers, load balancing, proxies, source IP, or routes.
- Metadata/call credentials, compression, message-size limits, and schemas.
- Streaming read/write pacing, flow control, and server interceptors.

When a specific RPC fails, prioritize **real RPC logs** capturing method, peer, elapsed time, deadline, gRPC code, HTTP/2/transport info, and client-emitted trace/request IDs. Control tests should vary **one variable at a time**.

### 8.4. Windows: Verify Transport Layer Without Confusing It with gRPC

~~~powershell
# DNS and port are two separate measurements:
Resolve-DnsName -Name api.example.test -Type A
Test-NetConnection -ComputerName api.example.test -Port 443 -InformationLevel Detailed

# If curl.exe supports HTTP/2, inspects TLS/HTTP2 only, not gRPC:
curl.exe --http2 -v --connect-timeout 5 --max-time 15 https://api.example.test/
~~~

On Windows PowerShell 5.1, `curl` may alias `Invoke-WebRequest`; `curl.exe` invokes the curl binary. Negotiating HTTP/2 does not mean `/` is a gRPC method. To read gRPC status, use `grpcurl` with schemas or instrument the client SDK. If a gateway serves only native gRPC and `GET /` returns `404`/`405`, that is insufficient to prove gRPC RPCs are failing.

## 9. Reading HTTP/2 Packet Captures and TLS Limitations

On a host authorized for packet capture:

~~~bash
# Bounded capture to correlate SYN, FIN/RST, and TCP/TLS timing.
sudo tcpdump -ni eth0 -c 120 \
  'host 10.20.30.40 and tcp port 443'
~~~

In Wireshark, when inspecting **legitimately decrypted** HTTP/2 data or an `h2c` connection:

~~~text
http2
http2.streamid == 17
http2.type == 3
http2.type == 7
tcp.analysis.retransmission
tcp.flags.reset == 1
~~~

These reference filters match HTTP/2, a specific stream ID, `RST_STREAM` (3), `GOAWAY` (7), TCP retransmissions, and TCP RST respectively. Exact field names and dissector capabilities vary by Wireshark version and capture type. **Never** confuse TCP RST with HTTP/2 `RST_STREAM`; they live at different layers.

**TLS makes HTTP/2 headers, DATA, and trailers unreadable in standard passive pcaps.** A trace showing only TCP/TLS records cannot prove whether the server emitted `grpc-status: 14` or sent `RST_STREAM`. Gather events from client/server HTTP/2 stacks, logs at the TLS termination point, or **authorized** decryption mechanisms. On QUIC/HTTP/3 connections, do not apply HTTP/2 filters to UDP/443.

When reading decrypted frames, track:

1. **Connection/stream ID:** HTTP/2 multiplexes many RPCs on one TCP connection; isolate the exact stream.
2. **Initial HEADERS:** `:status`, `content-type`, `:path`, `:authority`, and request `grpc-timeout`.
3. **DATA:** send/receive timestamps, flow-control stalls or resets; protobuf bytes do not always need decoding to isolate transport issues.
4. **Trailing HEADERS:** `grpc-status`, `grpc-message`, `END_STREAM`; missing trailers are key evidence when streams cut off.
5. **RST_STREAM/GOAWAY:** error code, direction, timestamp, last-stream-ID, connection shutdown, and matching logs.
6. **TCP/TLS faults:** retransmissions, FIN/RST, TLS alerts, ALPN `h2`, and endpoint IP changes.

Never capture private keys or enable `SSLKEYLOGFILE` in sensitive environments just to “let Wireshark see gRPC.” Traces and logs can leak hostnames, metadata, session identifiers, tokens, or protobuf payloads; restrict permissions, retention, and protect data.

## 10. Joining Three-Way Logs to Identify the Error Emitter

Collect at minimum **client, proxy/gateway, and server** logs (including every hop if multiple proxies exist). Each layer has its own codes, so correlate via **request/trace ID**, service/method, peer address, stream/connection ID if available, and timezone-aligned timestamps.

| Point | Key fields | Question answered |
| --- | --- | --- |
| **Client SDK** | Method, start/end time, deadline, status code, elapsed, peer, retry attempt, trace ID | When did the client decide completion or deadline expiry? |
| **Edge proxy/ingress** | HTTP status, gRPC status if visible, upstream host, response flags, reset reason, total/upstream duration | Did the proxy emit HTTP 504, reset the stream, or merely forward a gRPC error? |
| **gRPC Service** | Method, handler start/end, server gRPC status, context cancelled, queue latency, messages sent | How far did the handler run and finish? |
| **Downstream/DB** | Query timeout, queue, resource limit, transaction commit/rollback, correlation ID | Were there side effects or downstream bottlenecks? |
| **Network/TLS** | Source/dest IP, TCP reset/retransmissions, ALPN `h2`, connection lifetime | Transport-path failure or application-level? |

Log fields like `response_flags`, `upstream_reset_reason`, or `grpc_status` **depend on product and configuration**; never assume every proxy logs them. Each hop can create an independent HTTP/2 stream, stream ID, and upstream connection. **Never correlate two streams across a proxy by stream ID alone.**

### Comparing Timings and Deadlines Properly

~~~text
Client:   request start T0, deadline T0+800 ms, end T0+801 ms
Proxy:    queue 350 ms, upstream latency 420 ms, partial response
Server:   handler 400 ms, returns OK at server's clock
~~~

Compare **relative durations** before subtracting timestamps across hosts with unverified clock sync. Client logs can include queue wait, DNS, connection setup, TLS, retries, or interceptors; server handler duration **does not** measure full client-perceived lifecycle. For deadline propagation, check remaining budget at each hop if telemetry provides it. If the server logs `CANCELLED` in its context while the client reports `DEADLINE_EXCEEDED`, both statuses **can be simultaneously true**: client deadline expiry cancelled the in-flight RPC at the server.

### Deceptive Observation Triples

| Client | Proxy | Server | First investigation direction |
| --- | --- | --- | --- |
| `UNAVAILABLE` | HTTP `200`, `grpc-status 14` | Handler `UNAVAILABLE` | gRPC business/dependency failure; do not blame broken network yet |
| `DEADLINE_EXCEEDED` | Proxy not timed out | Handler `OK` yet finished late | Client deadline, queuing, propagation, late response/side effects |
| `UNAVAILABLE` | HTTP `503`, no gRPC trailers | No request seen | Routing endpoint, connection pool, gateway/upstream transport |
| `CANCELLED` | `RST_STREAM CANCEL` from client | Context cancelled | Explicit client cancellation, deadline, or interceptor |
| `INTERNAL` | Abnormal stream/connection reset | Handler emitted no trailers | Transport/proxy/HTTP2 framing before blaming app logic |
| `RESOURCE_EXHAUSTED` | HTTP 200, gRPC trailer code 8 | Quota/memory limit log | Quotas, message-size limits, queues, or server resources |

**Absence of server request logs** does not prove the server never received packets: logging may sample, occur in another interceptor, time out before reaching the handler, or drop trace IDs. When critical, cross-check ingress/egress counters and captures on that exact node.

## 11. Decision Tree Separating gRPC Status, Deadlines, and HTTP/2

~~~mermaid
flowchart TD
    A["Record method, hostname/IP, client status, deadline, and timestamp"] --> B{"DNS, TCP/TLS, and ALPN h2 valid?"}
    B -- "No" --> C["Investigate DNS, routes, firewall, certs, SNI, ALPN"]
    B -- "Yes" --> D{"Complete HTTP/2 response with grpc-status?"}
    D -- "Yes" --> E{"Does grpc-status equal 0?"}
    E -- "Yes" --> F["Confirm RPC OK; check business requirements if error persists"]
    E -- "No" --> G["Classify gRPC code; inspect server/interceptor/dependency logs"]
    D -- "No" --> H{"HTTP 502/503/504, RST_STREAM, GOAWAY, or TCP reset?"}
    H -- "Yes" --> I["Record frame/error code, direction, proxy reason, connection/stream"]
    H -- "No" --> J["Check stream missing END_STREAM, missing trailers, timeout/flow control"]
    G --> K{"Did client hit deadline or cancel?"}
    I --> K
    J --> K
    K -- "Yes" --> L["Correlate deadline, queue, upstream time, side effects, and retries"]
    K -- "No" --> M["Keep isolating transport, upstream, and application"]
    C --> N["Reproduce safely and correlate logs/captures"]
    L --> N
    M --> N
~~~

Follow in order:

1. **Identify the exact RPC:** service/method, unary vs. streaming, approximate payload size, non-sensitive metadata, URL/authority, and actual client deadline.
2. **Verify addressing and connectivity:** DNS A/AAAA, source IP, proxy, TCP/TLS, SNI/ALPN `h2`; failures here must not be mislabeled as server `grpc-status` errors.
3. **Inspect HTTP/2 termination:** are `:status`, `content-type: application/grpc`, trailing `grpc-status`, and `END_STREAM` present? Were there stream/connection resets?
4. **Separate code spaces:** HTTP `:status`, numeric `grpc-status`, HTTP/2 error code/`GOAWAY`, client SDK status, and app log code—**record each field separately**.
5. **Compare deadline milestones:** start time, remaining budget, queue/proxy/backend duration, client end; if cancelled, identify who cancelled first.
6. **Trace dependencies:** if the handler ran, inspect downstream DB/API/cache, resource queues, and side effects; if the handler never ran, inspect ingress/proxy/routing/streams.
7. **Run a control test:** same method and request with an approved appropriate deadline on the same route; if changing deadline, attribute timeout only after measuring the slow leg—never treat raising timeouts as a root fix.
8. **Verify post-change:** intact HTTP/2 trailers, expected gRPC status, latency percentiles, error rate, connection resets/`GOAWAY`, retry behavior, and side effects.

## 12. Seven Real-World Scenarios and How to Reason

### Case A — Edge HTTP 200, Client Reports gRPC UNAVAILABLE

**Symptom:** Ingress HTTP dashboard shows mostly `200`, yet gRPC clients report rising `UNAVAILABLE`.

**Simulated evidence:** Logs show `:status: 200`, `grpc-status: 14`, `END_STREAM`, and a server interceptor logs a downstream dependency error. Client also received code 14 for that exact request ID.

**Assessment:** HTTP/2 transport can complete normally while the server or gRPC proxy explicitly emits **gRPC `UNAVAILABLE`**. Pivot investigation to dependencies or RPC processing rather than using HTTP 200 as proof of business success. Monitoring must track **gRPC status** alongside HTTP status.

### Case B — Gateway HTTP 504 Timeout While Client Sees Only a gRPC Error

**Symptom:** Client calling `GetOrder` fails after ~15 seconds; gateway logs HTTP `504` with no `grpc-status` in its emitted response.

**Simulated evidence:** Proxy logs an upstream request timeout at exactly 15 seconds while the server handler sometimes keeps running; the client library surfaces a synthesized gRPC status that disagrees with server logs.

**Assessment:** Check **gateway timeouts and upstream duration** first rather than assuming the server returned `DEADLINE_EXCEEDED`. Inspect gateway timeout settings, queue/connection pools, and slow server behavior. Explicitly document the client’s gRPC code as a **derived error interpretation**, not necessarily a backend-emitted `grpc-status`.

### Case C — Client Deadline Expires While Write Request Commits

**Symptom:** Client calls `CreatePayment` with a 300 ms deadline, receives `DEADLINE_EXCEEDED`, and auto-retries; backend records two payments.

**Simulated evidence:** First attempt with transaction ID X commits just before or right after client expiry while the response arrives too late; the retry generates a new request ID and creates transaction Y.

**Assessment:** A timeout means **unknown outcome from the client’s perspective**, never a guarantee that side effects rolled back. Fixes include **idempotency keys**, checking transaction state before retrying, and propagating cancellations aligned with downstream rollback capability. Never simply raise timeouts to dodge duplicates; ensure operational semantics are safe.

### Case D — Client-Side RST_STREAM CANCEL When User Closes Screen

**Symptom:** Server logs `CANCELLED` and gateway logs HTTP/2 `RST_STREAM CANCEL`. One team immediately suspects a firewall is cutting connections.

**Simulated evidence:** Frontend navigates away, client SDK cancels context prior to server log timestamp, transport shows a **client-initiated** reset on that stream, and sibling RPCs on the same connection succeed.

**Assessment:** Matches **client-initiated cancellation**. Inspect UI/SDK lifecycle and cancel events instead of touching firewalls. If cancellation is expected user behavior, do not lump every `CANCELLED` status into service failure metrics.

### Case E — GOAWAY During Gateway Redeploy

**Symptom:** gRPC clients occasionally log `GOAWAY` during gateway rollouts; some RPCs retry and succeed.

**Simulated evidence:** The draining gateway connection sends `GOAWAY NO_ERROR`, and clients open new connections. Streams above `Last-Stream-ID` were not processed on the old connection, while in-flight streams carry individual outcomes.

**Assessment:** Likely **normal graceful draining**, not an outage. Check actual failing RPC counts, trailer states, new-connection setup latency, and retry safety. Do not label every `GOAWAY` an error; nor treat `GOAWAY NO_ERROR` as proof all RPCs succeeded.

### Case F — Streaming RPC Hangs Due to HTTP/2 Flow Control

**Symptom:** A stream delivers initial messages and then stalls; after a long deadline the client reports `DEADLINE_EXCEEDED`. TCP stays `ESTABLISHED` with negligible retransmissions.

**Simulated evidence:** Receiver fails to read messages fast enough; the HTTP/2 stream window empties and the downstream app queue blocks. Once the reader resumes, `WINDOW_UPDATE` fires and `DATA` continues if the deadline hasn’t expired.

**Assessment:** Inspect **HTTP/2 flow-control windows and application backpressure**, rather than guessing TCP packet loss. Separate HTTP/2 `WINDOW_UPDATE` from TCP receive windows and log queue/read rates. Raising deadlines only hides the bottleneck while the consumer still falls behind.

### Case G — gRPC-Web Works in Browser, Native gRPC Fails Through Proxy

**Symptom:** A web app using gRPC-Web succeeds through the gateway, whereas native gRPC clients hitting the same hostname get `UNAVAILABLE` or protocol errors.

**Simulated evidence:** Gateway has gRPC-Web rules over HTTP/1.1/HTTP/2, yet the native gRPC route fails to preserve HTTP/2 and trailers upstream; ALPN or `:authority` mapping differs.

**Assessment:** **gRPC-Web is not equivalent to native gRPC.** Inspect protocol per hop, TLS ALPN, end-to-end HTTP/2 (or `h2c` if designed), content-type, native gRPC framing, and trailers. Never use a passing browser call to claim the native gRPC path is healthy.

## 13. Self-Assessment Exercises with Answers

| Observation | Question | Evidence-backed answer |
| --- | --- | --- |
| HTTP `:status=200`, `grpc-status=14` | Did the RPC succeed? | **No**. `14 = UNAVAILABLE`; HTTP 200 is only an HTTP transport signal |
| HTTP `:status=200`, `grpc-status=0`, complete trailers | Can we record gRPC OK? | **Yes** at the gRPC layer of the measured endpoint; business validation may still apply |
| Proxy HTTP `503`, no gRPC trailers | Did the server definitely emit gRPC `UNAVAILABLE`? | **No**; inspect proxy/upstream logs and fallback mapping if any |
| `RST_STREAM error=0x8` | Is that gRPC code 8 `RESOURCE_EXHAUSTED`? | **No**; HTTP/2 `0x8 = CANCEL` |
| `GOAWAY NO_ERROR` with `last-stream-ID 31` | Did all streams ≤ 31 succeed? | **No**; verify each stream and final status individually |
| Client `DEADLINE_EXCEEDED`, server logs `OK` | Do the logs contradict? | Not necessarily. Response may have arrived too late; server finished after client timed out |
| Client sends `grpc-timeout: 500m` | 500 minutes? | **No**; `m = milliseconds`, i.e., 500 ms |
| Client sends `grpc-timeout: 2M` | 2 milliseconds? | **No**; `M = minutes`, i.e., 2 minutes |
| Server streaming sends 3 messages then `grpc-status=13` | Did RPC succeed since data arrived? | **No**; final status is `INTERNAL`, with partial messages delivered |
| Browser gRPC-Web succeeds yet native `grpcurl` fails | Proves gRPC server broken? | **Not yet**; could be gRPC-Web translation, HTTP/2 path, auth, or ALPN |
| TCP handshake and ALPN `h2` succeed | Can we conclude `GetOrder` returns OK? | **No**; only verified up to transport/protocol layers |
| gRPC `RESOURCE_EXHAUSTED` with quota logs | Should we increase TCP receive buffers? | **Unsupported**; investigate quotas/limits and rate policies |
| Proxy sends `RST_STREAM CANCEL` toward client | Did client definitely cancel? | **No**; check reset direction and reasons at proxy, upstream, and client |
| Write RPC timed out and client retry caused duplicate | What should be fixed? | Review idempotency, transaction state, safe retries, and deadlines |
| Stream lacks `grpc-status` yet HTTP 200 | Can it be treated as OK? | **No**; missing valid gRPC terminating status requires investigation |

### Log Analysis Exercises

**Exercise A — Divergent Status Pair.** Client reports `UNAVAILABLE`; proxy returns HTTP 503; server logs show zero handler invocations. What are three hypotheses to verify?

**Hint:** Proxy cannot reach upstream due to service discovery/routing; connection pool exhausted or upstream reset; proxy policy/quota rejected the call. Inspect upstream peer, response flags, routes, TCP/TLS/HTTP2, and counters. Do not assume the server generated `grpc-status: 14`.

**Exercise B — Two Clocks.** Client starts at 10:00:00.000 with an 800 ms deadline and expires at 800 ms. Server logs handler ran 550 ms and returned `OK`, yet clocks across machines are unsynchronized. Does this prove packet loss?

**Hint:** Not yet. Compare relative durations, proxy queuing, connection setup, response send time, clock skew, and client end; read transport logs to confirm the return path. Total deadline covers more legs than handler execution alone.

**Exercise C — Two Types of Reset.** One capture shows TCP `RST`, and HTTP/2 logs show `RST_STREAM CANCEL` on another RPC. Can both events be merged as the same error?

**Hint:** No. TCP RST terminates a connection; HTTP/2 `RST_STREAM` affects a single stream. Correlate TCP 5-tuple/connection, stream ID, timestamps, and direction of each event before asserting a relationship.

## 14. Evidence-Chain gRPC Investigation Report Template

~~~text
Timestamp and timezone; whether clocks are synchronized across hosts:
Client, SDK/TLS backend/version, service/method, unary or streaming:
Hostname/SNI/:authority, A/AAAA, source IP and actual destination IP:
Transport: TCP/TLS/ALPN h2 or designed h2c, proxy/LB:
Client deadline, wire grpc-timeout, remaining budget per hop:
Request/trace ID; retry attempt, idempotency key (no secrets exposed):
Client gRPC status, message, elapsed time, and library error class:
HTTP/2 :status, content-type, grpc-status trailers (if present):
HTTP/2 stream ID, RST_STREAM error/direction, GOAWAY last-stream-ID:
Proxy HTTP status, response flags, upstream reset reason, duration:
Server handler start/end, server gRPC status, context cancellation:
Downstream timeouts, DB/queue/commit or side effects:
Authorized packet captures/logs: TLS/TCP, direction, timestamps:
Proven facts:
Unproven hypotheses and next measurement:
Approved change, rollback plan, post-change verification test:
~~~

## 15. Key Takeaways

**HTTP status, gRPC status, and HTTP/2 error codes are three distinct code systems.** HTTP `200` does not prove RPC `OK`; read `grpc-status` from trailers or trailers-only responses. `RST_STREAM` and `GOAWAY` describe stream/connection state at the HTTP/2 layer, not gRPC business notifications. When a stream ends before trailers, the status shown to the client may be **an error synthesized by the library from transport**, whose source must be traced in logs.

**A deadline is a time budget from the caller’s perspective, not a guarantee the server stopped working.** `DEADLINE_EXCEEDED` does not preclude side effects; retries require idempotency and transaction-state checks. To resolve issues, link **client status → HTTP/2 headers/trailers/frames → gateway timeout/reset → server handler/dependencies → DNS/TCP/TLS** via request IDs, aligned timestamps, and proper vantage points. Adjust timeouts, retries, proxies, buffers, or network configs only after confirming the failure mechanism, then re-verify **final gRPC status and business outcomes**.
