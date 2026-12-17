# Analyzing Upstream Connect Timeout, Read Timeout, and Idle Timeout

## Learning Objectives

In the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module, messages such as `upstream timed out`, `connection timeout`, `upstream prematurely closed connection`, HTTP 502/504, or gRPC `DEADLINE_EXCEEDED` are frequently lumped together as "slow backend". In reality, **upstream connect timeout**, **upstream read timeout**, and **idle timeout** measure different things. They can occur on **different connections** along a multi-proxy path.

This lesson trains a workflow to determine **which timer expired, at which hop, and after which last completed action**, then verify using timings, logs, TCP/TLS traces, and pool/queue metrics. The goal is not raising timeouts across the board, but isolating from DNS, IP, routing, TCP, and TLS up to HTTP/gRPC with low-impact tests.

After this lesson, you can:

1. Distinguish the three timeout types by **start event, refresh condition, applied limit, and symptoms**.
2. Separate the **client → proxy** connection from **proxy → upstream**, as well as across multiple LB/CDN/service mesh hops.
3. Read **DNS lookup, connection pool wait, TCP connect, upstream TLS handshake, request write, response headers, response body, and idle reuse** milestones.
4. Understand why time **waiting for the next byte** differs from **total request duration** and from **gRPC deadline**.
5. Distinguish timeouts from TCP RSTs, proxy-generated HTTP statuses, real upstream HTTP statuses, DNS failures, and TLS certificate errors.
6. Use cURL/OpenSSL, `ss`, `tcpdump`, Windows PowerShell, access/error logs, and pool/stream metrics to cross-check both sides.
7. Write a verifiable conclusion proposing safe remediation with success and rollback criteria.

> **Principle:** "504 Gateway Timeout" is an outcome at an HTTP layer, **not** the exact name of the timer that expired. To tell connect, read, and idle apart, you need evidence of the **last completed phase** and the **effective timeout configuration applied**.

## 1. Read the Proxy Topology Before Analyzing Timeouts

A request to an internal service may cross multiple TCP and TLS termination points:

~~~text
User / client
     |
     | Connection A: TCP/TLS, HTTP/1.1 or HTTP/2
     v
CDN / Edge LB
     |
     | Connection B: new HTTP/TLS per design
     v
Reverse proxy / API gateway
     |
     | Connection C: HTTP/1.1 keepalive, HTTP/2, gRPC, or another TLS
     v
Service mesh sidecar / Ingress
     |
     | Connection D: backend IP:port
     v
Application / database dependency (separate application hop)
~~~

A proxy can **terminate connections**, pick a backend, maintain pools, and issue a new request on a different connection. Therefore:

- A client seeing HTTP 504 **does not mean** the client itself hit a TCP connect timeout to the backend; the client may have completed TCP/TLS with the edge proxy cleanly.
- An `upstream connect timeout` at proxy P describes **P → the peer P calls upstream**. That peer may be the next proxy, not the final application.
- An `upstream read timeout` at P can occur **after upstream TCP/TLS succeeded**, while P waits for response headers, body, or frames on a stream.
- **Idle timeouts** can occur on A, B, C, or D at different moments; a connection closed while idle can cause a failure on the **next request** when popped from a pool.

**Names/IPs in examples are illustrative:** `api.example.test`, `backend.example.test`, and `192.0.2.0/24` are documentation values. In practice, test authorized endpoints and do not infer real infrastructure from these names.

### 1.1. Naming Hops in Investigation Reports

| Hop | Connection Initiator | Entity Called Upstream | Data to Record |
| --- | --- | --- | --- |
| A: client → edge | Client | Edge/CDN | Actual IP, SNI, TCP/TLS, client deadline |
| B: edge → gateway | Edge | Gateway | Backend IP/port chosen by edge, retries, timeouts |
| C: gateway → service | Gateway | Service or sidecar | Pool state, connect/read/idle, stream ID |
| D: service → dependency | Service | DB/external API | App handler time, dependency deadline, connection pool |

Different systems refer to the same hop as **upstream**, **target**, **cluster host**, **origin**, **backend server**, or **destination**. Never read "upstream" as always meaning the final application service.

## 2. How Do the Three Timeout Types Differ?

| Type | Monitored Event | Expiration Condition | First Question |
| --- | --- | --- | --- |
| **Upstream connect timeout** | Establishing a new connection from proxy to upstream | Connection establishment fails to finish within applied limit | Did TCP SYN/SYN-ACK reach the peer? Does TLS handshake fit in this budget? |
| **Upstream read timeout** | Waiting on upstream to deliver data/response during a read phase | Required data does not arrive within applied wait window | Was the request sent? Waiting on response headers or next byte/chunk? |
| **Idle timeout** | Connection or stream lacking qualifying activity | No qualifying activity during configured idle interval | Which connection/stream was idle? Active request or sitting in a pool? |

**There is no single timer definition shared across all products.** For example, in NGINX, `proxy_read_timeout` usually applies to the **interval between two successive read operations** from upstream, not total response download time. Other proxies have **overall request/route timeouts**, **per-try timeouts**, **stream idle timeouts**, **upstream response timeouts**, and **idle connection timeouts** with distinct start/stop rules. Check active configuration and software version before comparing numbers.

### 2.1. Timeouts Commonly Confused as One

- **DNS resolution timeout:** proxy/client failed to obtain a valid IP; TCP SYN may never have been sent.
- **Pool acquisition timeout:** request waiting for a connection/stream slot; upstream TCP connect may not have started.
- **TLS handshake timeout:** TCP is up yet TLS incomplete; some products include it in connect budget, others track it separately.
- **Upstream send/write timeout:** proxy could not write the request to the peer in time; may be due to TCP backpressure or upstream not reading.
- **Response header / first-byte timeout:** waiting for the first valid response headers after sending the request.
- **Response body / read gap timeout:** headers arrived, yet the gap before subsequent data is too long.
- **Overall request timeout / deadline:** total tracking time for a request/RPC; can expire even when every individual read makes progress.
- **Idle keepalive timeout:** an idle connection between two requests closes—usually normal operation.
- **Stream idle timeout:** an HTTP/2/gRPC stream lacks qualifying frame/data progress for the configured window.

**Ask yourself:** is the timer **a clock counting from a fixed T0** or **a clock reset on every qualifying activity**? This is the key to distinguishing a healthy long-running streaming response from a hung response.

## 3. Upstream Connect Timeout: Failed to Establish Path to Peer

### 3.1. Timeline of a New Upstream Connection

~~~text
Gateway P                                      Upstream S
   |  select S address/IP:port                     |
   |  pop connection from pool?                    |
   |--- TCP SYN ----------------------------------->|
   |        (wait SYN-ACK; retransmit if needed)    |
   |<------------------------------- TCP SYN-ACK ---|
   |--- TCP ACK ----------------------------------->|
   |  if upstream TLS: ClientHello ... Finished    |
   |--- send HTTP request ------------------------->|
~~~

A literal **TCP connect timeout** occurs when the TCP handshake fails to finish within the applied limit. However, an **upstream connect timeout** message in a specific proxy can also depend on how the proxy budgets DNS lookup, TLS handshake, connection setup, or pool acquisition. Do not lump everything into TCP when logs or product docs separate another timer.

If TCP SYN receives no SYN-ACK at the **proxy vantage**:

- Route/VPN/VRF may pick the wrong path, upstream IP may be wrong, or firewall/NAT silently drops packets.
- Upstream host may be unreachable or fail to reply SYN-ACK due to network/listener state.
- SYN/accept backlog, queues, connection limits, or packet loss may be overloaded.
- TCP SYN-ACK may be sent yet dropped on the return path, or captures are incomplete.
- An upstream LB/proxy tier may connect to a **stale backend IP** due to service discovery/cached DNS lag.

**Never conclude:** "service code is slow processing requests" without evidence the HTTP request even reached the service.

### 3.2. Timeout vs Connection Refused vs Reset

| Observation at Proxy | Initial Interpretation | What Must Not Be Assumed |
| --- | --- | --- |
| Repeated SYNs, no SYN-ACK before limit | TCP connect failed to complete at measurement point | Firewall definitely drops; server definitely down |
| SYN → RST | A side rejected/reset the TCP connection | This is a TCP timeout |
| TCP established, then TLS incomplete | TLS handshake/policy/peer or path issue | HTTP read timeout from backend processing |
| TCP connect succeeds, request write hangs | Possible TCP send buffer/backpressure, upstream not reading | Connect timeout |
| Request waits on pool slot, no SYN sent | Suspect pool/resource queue or limit | TCP connect to backend timed out |

If TCP fails to connect, HTTP proxies may map that to 502, 503, 504, or a product-specific code/detail depending on config. **There is no universal rule that "connect timeout always equals HTTP 504".**

### 3.3. Proving from Both Sides

A capture at the gateway sees outbound TCP SYNs without SYN-ACK. That is evidence at the **gateway**, not proof of whether the backend received SYN. To pinpoint accurately:

1. Record the upstream IP/port selected by the gateway from logs and the UTC timestamp.
2. Correlate gateway egress capture/logs with backend ingress (or intermediate network) over the same window.
3. Check firewall/ACL counters, routes, NAT translations, and host TCP metrics.
4. Inspect server listener, backlog, and connection limits if SYN arrives at the host.
5. Check capture drop counters and clock synchronization before concluding where packets vanish.

**Manual tests from a laptop do not always replicate the proxy's path:** source IP/VLAN/VRF/NAT/security groups can differ. Run tests from **the gateway's logical vantage** when authorized.

## 4. Upstream Read Timeout: Connected, Yet No Read Progress

Reading from upstream usually starts after the proxy has connected and sent enough of the request. Depending on software, the timer may guard **waiting for response headers**, **waiting for the next DATA/body chunk**, or another read interval.

### 4.1. Waiting for First Byte Differs from Waiting for Next Byte

~~~text
P -> S: HTTP GET /report
          |
          | backend processes for 4s before sending response
          v
S -> P: HTTP/1.1 200 OK + headers
          |
          | emit body chunk #1
          | 0.5 seconds
          | emit body chunk #2
          | 10 seconds silence
          | emit body chunk #3
~~~

Distinguish:

- **First-byte/header wait:** can expire before the backend returns headers.
- **Inter-read timeout:** can expire due to the **10-second silence between chunks**, even though the response already started.
- **Overall request deadline:** can expire even when the backend emits chunks steadily if total duration exceeds the overall budget.

Example with an **inter-read timeout = 5 seconds**:

~~~text
T0: proxy sends request
T4: upstream returns response headers
T4.5: chunk #1
T5.0: chunk #2
T11.0: chunk #3

Gap T5.0 -> T11.0 = 6 seconds.
If the proxy receives new bytes only at T11.0 and read timer is 5s,
it can close around T10.0, before chunk #3 arrives.
~~~

If another proxy enforces **total upstream response timeout = 5 seconds from T0**, the request may terminate near T5 even while chunks arrive. **Verify the exact product's timer definition**, rather than guessing from the name `read_timeout`.

### 4.2. Why Do Read Timeouts Happen?

| Observation | Hypothesis | Evidence to Cross-Check |
| --- | --- | --- |
| Proxy sent HEADERS, backend logs handler start, no response headers yet | Slow backend processing / waiting on dependency / lock / thread pool | Request ID, handler stages, dependency latency |
| Backend logs early response, proxy receives late or never | Transport/queue/TCP flow-control/packet loss | Two-sided captures, TCP retransmissions, send/receive queues |
| Headers arrived, body stream silent for long gap | App streaming pause, inter-read timeout, buffering | Chunk timestamps, logs, stream heartbeat policy |
| Backend hits GC pause or CPU scheduling delay | Service temporarily stops emitting data | Runtime GC/CPU metrics at matching timestamp |
| Proxy waits in connection pool/queue yet logs generic upstream timeout | Pre-request queuing | Pool pending, upstream request dispatch timestamp |
| Upstream TLS fails and connection closes | TLS failure, not a true "read timeout" | TLS logs/alerts, SNI, cert verify |

A **gateway read timeout** does not prove backend code executed slowly. The request might not have been delivered completely, data may hit TCP backpressure, upstream mTLS may fail, responses may drop on the network, or the proxy may delay forwarding. Place the request ID on a timeline.

### 4.3. HTTP/1.1 Chunked, SSE, and Streaming

With **Server-Sent Events (SSE)** or chunked HTTP responses, an app can hold a connection open long-term and send periodic data. An **inter-read** timeout may **refresh when chunks arrive**, whereas a **total request timeout** still expires after a fixed duration.

An SSE comment heartbeat/keepalive can keep the read timer alive depending on proxy rules, yet **does not guarantee** final application messages arrive on time. Never add heartbeats merely to mask a backend failing to produce required events; verify end-to-end function and policy.

### 4.4. Read Timeout Does Not Automatically Equal HTTP 504

A gateway **may** return HTTP 504 when upstream read expires, yet:

- If **response headers have not been sent to the client**, the proxy can generate an error response such as 504.
- If **headers/body already started flowing to the client**, the proxy usually cannot change the HTTP status of an already-started response; it may close/truncate the stream or reset the HTTP/2 stream.
- A client can cancel before the gateway writes an error response.
- Product/config can map timeouts to 502/503/504 or other errors depending on hop and protocol.

Therefore, analyze **which status the client got, whether full body/trailers arrived, and who closed**. Never take the absence of 504 as proof no upstream read timeout occurred.

## 5. Idle Timeout: Connection or Stream Lacks Qualifying Activity

**Idle timeout** measures inactivity, yet you must pinpoint **where it is idle**:

1. **Downstream HTTP keepalive connection idle:** client received the last response; TCP remains open for reuse, then the proxy closes it after idle duration.
2. **Upstream keepalive pool idle:** gateway retains an old backend connection after a prior request, closing it when idle; the next request may need a new connection.
3. **HTTP/2 connection idle:** a connection with no active streams or qualifying traffic per implementation.
4. **HTTP/2/gRPC stream idle:** a stream is **open** yet has no qualifying data/progress frames for a long time.
5. **L4 TCP idle timeout:** load balancer/NAT/firewall drops/evicts a connection when no qualifying packets arrive.
6. **Application session idle:** login or session logic timeout; not a TCP/HTTP idle timer.

### 5.1. Idle Between Two Requests Is Usually Normal

~~~text
T0 Client->Proxy: GET /health
T1 Proxy->Client: HTTP 200, response complete
T1...T61 Connection has no HTTP traffic
T61 Proxy closes keepalive connection (FIN)
T62 Client opens another connection, new request succeeds
~~~

This can be a **valid keepalive lifecycle**, not an outage. Check whether the client reconnects cleanly, whether any requests are lost/duplicated, and whether abnormal latency occurs.

### 5.2. Stale Pooled Connection: Reuse Race

Suppose a gateway pool holds an upstream connection while the backend/LB closes it for idle:

~~~text
T0 Proxy->Backend: request #1 succeeds
T1 Connection enters upstream keepalive pool
T61 Backend/LB closes connection due to idle
T61.001 Proxy pops old connection from pool (unaware it closed)
T61.002 Proxy sends request #2 -> hits FIN/RST or write/read failure
T61.003 Proxy may retry or return error, depending on config/request type
~~~

Clues:

- Errors appear **on the first request after an idle gap**, rarely under continuous traffic.
- Logs show upstream closed/reset, connection reuse failure, or retry on a new connection.
- TCP FIN/RST near close/reuse; not necessarily a true connect timeout or read timeout.

**Do not assert:** "lowering `keepalive_timeout` will fix it immediately" without knowing which layer actively closed and the FIN/RST arrival race. You may need aligned per-hop timeouts, connection pool validation, max-age eviction, or appropriate retry policies.

### 5.3. TCP Keepalive, HTTP/2 PING, WebSocket Ping, and App Heartbeats

These are **different mechanisms**:

| Mechanism | Layer | What It Helps Check | What It Does Not Guarantee |
| --- | --- | --- | --- |
| TCP keepalive | TCP/OS | Peer/connection still answers TCP probes per OS policy | App is processing requests or proxy won't reset idle streams |
| HTTP/2 PING | HTTP/2 connection | Connection-level round-trip/keepalive | A gRPC stream is emitting data or keeping `stream_idle_timeout` alive |
| WebSocket ping/pong | WebSocket | Upgraded app-layer connection still alive | Backend business events progressing |
| SSE comment heartbeat | HTTP response body | Periodic bytes/chunks arrive if proxy forwards | Overall request deadline never expires |
| gRPC keepalive PING | HTTP/2 connection | Transport-level liveness per policy | Server accepts overly frequent PINGs |
| App event/message heartbeat | App/stream | Business stream still emits messages | Every LB/NAT layer counts heartbeats identically |

An open gRPC stream without DATA **can** hit **stream idle timeout** even while regular HTTP/2 PINGs traverse the connection, depending on how the proxy defines "stream progress". Conversely, overly frequent PINGs can be rejected with `GOAWAY`/`ENHANCE_YOUR_CALM` in some implementations.

**Never turn on aggressive keepalives merely to fight idle resets.** Review client/proxy/server policies, resources, and business requirements.

## 6. Total Time and Timeout Ordering: Which Expires First?

One request may be subject to multiple timers:

~~~text
Client deadline / HTTP request timeout = 4 seconds
Edge route total timeout               = 6 seconds
Gateway upstream connect timeout       = 1 second
Gateway upstream read gap timeout      = 3 seconds
Gateway overall route timeout          = 5 seconds
Backend handler budget                 = 10 seconds
~~~

For instance, if the backend has not replied within 4 seconds of the client starting the request, **the client may give up first**, before the gateway route timeout or backend deadline expires. The gateway then logs `client closed request` or stream cancel. Increasing gateway read timeout from 3s to 10s **will not help** if the client deadline remains shorter.

### 6.1. Distinguishing Absolute Deadlines from Sliding/Inactivity Timers

| Timer | Illustrative Type | Can Data Refresh It? |
| --- | --- | --- |
| Client absolute deadline | From RPC start to fixed cutoff | No; only setting a new deadline per app policy |
| Route/request timeout | Total duration per proxy definition | Usually not by individual bytes; verify product |
| Upstream read gap timeout | Interval between valid reads | Potentially, depending on implementation |
| Stream idle timeout | Interval lacking qualifying stream activity | Can be reset by qualifying frames per product |
| Connection idle timeout | Interval lacking qualifying connection activity | Can be reset by qualifying traffic |
| Connect timeout | From start of establishment to connected | Not reset simply because app sends a response later |

**Caution:** timeouts may not start from the same T0. One proxy starts the route timer upon receiving headers; another starts upon upstream dispatch. Connection pool queuing or DNS resolution may consume one budget yet not another. Compare configured values only when **start time and scope** match.

### 6.2. Retries and Per-Try Timeouts Complicate Timelines

~~~text
Request arrives at gateway at 02:00:00
Attempt #1 to backend A:
  connect_timeout 1s -> times out at 02:00:01
Attempt #2 to backend B:
  TCP connected 0.1s
  read gap timeout 2s -> times out at 02:00:03.1
Gateway total route budget 4s
  -> little time left for attempt #3 or budget exhausted
~~~

An HTTP 504 after ~3 seconds may be the **sum of multiple attempts**, not a single backend hanging for 3 seconds. Read **attempt count, chosen upstream per attempt, response code, connect/header/response times, and retry reason**.

Never enable automatic retries on side-effecting POST/PUT, non-idempotent RPCs, or streaming. Retries can duplicate effects, amplify load, and worsen backend overload. Base retry policies on idempotency, deadlines, retry budgets, and whether requests may already have executed.

## 7. HTTP Statuses, gRPC Statuses, and TCP Events Are Not Timeout Types

| Client-Visible Symptom | Likely Related To | Does Not Alone Prove |
| --- | --- | --- |
| HTTP **504 Gateway Timeout** | A gateway/proxy missed upstream response within budget | Specifically `connect_timeout` vs `read_timeout` |
| HTTP **502 Bad Gateway** | Upstream connection/reset, invalid response, TLS, or other gateway failure | Always TCP connect timeout |
| HTTP **503 Service Unavailable** | No healthy upstream, resource/overload, maintenance, or policy | Read timeout occurred |
| HTTP **408 Request Timeout** | Server/gateway timed out waiting on client request | Backend upstream read timeout |
| **499** in some NGINX access logs | Client closed connection before server finished; non-standard log code | Client is root cause; client may have timed out due to slow upstream |
| TCP **RST** | Peer/middlebox reset connection | A TLS alert or HTTP 504 was returned |
| gRPC **DEADLINE_EXCEEDED (4)** | RPC deadline expired | Gateway connect timeout definitely occurred |
| gRPC **UNAVAILABLE (14)** | Transport/service unavailable per library mapping | Backend host is definitely down |
| HTTP/2 **RST_STREAM** | One stream closed with HTTP/2 error code | TCP connection was reset |
| HTTP/2 **GOAWAY** | Connection no longer accepts new streams, may be draining | Every RPC on the connection failed |

**HTTP 499 is not a standard HTTP status code**; it is typically an internal status logged by certain proxies. When clients cancel due to deadlines, gateway logs may show 499 even though the underlying cause is a slow upstream or connection pool queue. Cross-check **who closed first** and **why**.

If HTTP response headers were already flushed to the client before a body read timeout occurred, the gateway **cannot retroactively turn HTTP 200 into 504**; it may close the connection or reset the HTTP/2 stream. Check **response completeness** and application outcome.

## 8. Building a Minimal Log Timeline Instead of Guessing from Status

Define milestones:

~~~text
T0  Client starts request / RPC
T1  Edge receives request
T2  Gateway receives request
T3  Gateway selects backend and gets connection/stream slot
T4  Upstream TCP connect starts (if new connection)
T5  TCP connected; upstream TLS if any
T6  Gateway finishes sending request headers/body
T7  Upstream returns response headers / first byte
T8  Upstream returns body chunk #1
T9  Upstream returns chunk #2 / END_STREAM
T10 Gateway completes downstream response to client
~~~

| Interval | Preliminary Meaning | Evidence Source |
| --- | --- | --- |
| T0→T1 | Client→edge: DNS/TCP/TLS/network/app scheduling | Client metrics, edge access logs |
| T1→T2 | Edge routing/gateway hop | Edge request ID, gateway arrival time |
| T2→T3 | Proxy queue/pool/target selection | Pool pending, cluster selection, logs |
| T4→T5 | TCP connect and possibly upstream TLS phase (depends on product) | TCP SYN/SYN-ACK, TLS logs, upstream connect metric |
| T6→T7 | Waiting for first response header/byte | Header time, handler queue/dependency logs |
| T7→T9 | Response body streaming / waiting for chunks | Read gap, upstream response time, application logs |
| T9→T10 | Downstream write / client receive | Client flow control, TCP send queue, slow consumer |

**Do not call all of T2→T7 "upstream read time"**: T2→T3 may be pool queuing and T4→T5 connect, before the backend handler even ran. A single request can lose time across multiple phases.

### 8.1. Reading Proxy Access Logs

**Hypothetical** log examples, not representing every product's default format:

~~~text
timestamp=2026-12-08T02:10:00Z
request_id=req-001 method=GET path=/reports/42
downstream_status=504
upstream_addr=192.0.2.20:8443
upstream_attempts=1
upstream_connect_ms=1000
upstream_header_ms=-
upstream_response_ms=-
error="upstream connection timeout"
~~~

From this data we can state **the proxy logged a connect timeout to the chosen backend** on that request. Yet why TCP/TLS establishment failed to complete remains unknown without network logs/captures. `-` means the metric **is absent or not applicable in this example format**, not zero duration.

Another example:

~~~text
request_id=req-002
upstream_addr=192.0.2.21:8080
upstream_connect_ms=12
upstream_header_ms=2810
downstream_status=504
error="upstream response header timeout"
backend_handler_started=true
backend_handler_completed=false
~~~

This supports the hypothesis **waiting for response headers exceeded budget**, not connect timeout. Inspect backend queue/handler/dependencies and metric sources before concluding the app is deadlocked.

### 8.2. Common NGINX Variables

For NGINX HTTP proxy, commonly used log variables include:

- `$request_time`: request duration reported by NGINX, not identical to backend processing time.
- `$upstream_connect_time`: time to establish the upstream connection per NGINX semantics.
- `$upstream_header_time`: time until receiving upstream response headers.
- `$upstream_response_time`: upstream response handling time per NGINX semantics.
- `$upstream_addr`, `$upstream_status`: peer/status of upstream attempts when present.
- `$request_id` or an organization-injected trace/request ID to correlate logs.

**Warning:** with retries or multiple upstream attempts, upstream variables can contain **multiple values**; they are not always a single scalar. Do not average them and assign to one backend. Verify your exact NGINX version docs and log format, buffering, caching, upstream TLS, and retry settings. A metric showing `-` does not always mean zero.

Do not enable access logs recording tokens, cookies, request bodies, or personal data to obtain these metrics. Prefer existing logs or approved fields bounded in scope and duration.

## 9. Timeout Semantics Depend on NGINX, Envoy, and HAProxy

Products share similar setting names that are not strictly equivalent. This table is a **reading guide**, not copy-paste config:

| Product Group | Common Names/Groups | What to Verify on Deployed Version |
| --- | --- | --- |
| **NGINX HTTP proxy** | `proxy_connect_timeout`, `proxy_read_timeout`, `proxy_send_timeout`, `keepalive_timeout` | Connect to upstream; read between reads; send between writes; downstream/upstream keepalives in context |
| **NGINX gRPC** | `grpc_connect_timeout`, `grpc_read_timeout`, `grpc_send_timeout` | Upstream gRPC/h2, read/write intervals, stream state, and proxy buffering |
| **Envoy** | Cluster `connect_timeout`, route `timeout`, `idle_timeout`, `stream_idle_timeout`, `per_try_timeout` | Connection setup, total route/request budget, stream inactivity, retries, and HTTP/2 pool settings |
| **HAProxy** | `timeout connect`, `timeout server`, `timeout client`, `timeout http-keep-alive`, `timeout tunnel` | Connect phase, inactivity during client/server data exchange, keepalive between requests, and tunnel/websocket |
| **Cloud LB/CDN** | Origin connect/read/response timeout, backend idle timeout, request timeout | Product-specific policy, proxy/L4 mode, response streaming, and retries |

**Never assume setting name = identical behavior.** For example:

- NGINX `proxy_read_timeout` is documented around intervals between successive read operations, **not by default** total response time; a stream sending periodic bytes can outlive it.
- An Envoy **route timeout** can bound total response duration, while **stream idle timeout** measures lack of stream progress under its own rules.
- HAProxy `timeout server` measures server-side inactivity in applicable states and should not be mechanically translated as a "backend total response timeout".
- An LB's TCP/L4 idle timeout may apply to the **connection**, whereas an HTTP/2 stream idle timeout applies to **one RPC** even while the connection remains busy.

Before proposing changes, inspect the **effective config for that exact listener/route/upstream pool**, overrides, precedence, and product version docs. This lesson does not ask learners to edit config files directly.

## 10. gRPC, HTTP/2, and Streaming: One Connection, Multiple Idle Types

HTTP/2 multiplexes many streams onto one TCP/TLS connection. gRPC runs RPCs on HTTP/2 streams; a stream can remain open long-term without continuously sending data.

~~~text
One HTTP/2 connection C1
  Stream 1: unary RPC GET_INFO, completes in 100 ms
  Stream 3: bidi streaming, stays open 30 minutes
  Stream 5: server streaming, 20 seconds without messages
  HTTP/2 PINGs continue running on the connection
~~~

Ask which level timed out:

- **Connection idle:** may not expire because the connection has active streams/PINGs, depending on proxy.
- **Stream idle:** stream 5 may expire after 20s without qualifying DATA/progress.
- **gRPC deadline:** an RPC may expire on schedule even if the server just sent a message or PING, if the deadline is absolute.
- **HTTP/2 flow-control stall:** receiver stops issuing `WINDOW_UPDATE`, halting DATA; proxy may observe this as lack of stream progress.
- **Backend handler/dependency timeout:** RPC cancelled by the app or a downstream service hop.

**`RST_STREAM`** terminates a single stream, unlike **TCP RST** which tears down the connection. **`GOAWAY`** can be normal draining during proxy deployment, not necessarily an idle timeout. When streaming timeouts occur, record **stream ID, gRPC method, deadline, last DATA/trailers, reset reason, and who sent `RST_STREAM`**.

### 10.1. Is a Silent Server Stream a Bug?

Not necessarily. An event stream may legitimately have no new events for minutes **by business design**. If a proxy configures `stream_idle_timeout` shorter than valid silence gaps, streams get reset. Solutions must weigh:

- Business requirements for message/heartbeat cadence.
- Max stream lifetime and total timeout per load policy.
- Memory/slot costs of holding many long-lived streams.
- Whether server/LB permits keepalives.
- Client ability to reconnect/resume without replaying side effects.

Never add 100 ms heartbeats or disable idle timeouts everywhere; that can spike load and hide truly hung upstreams.

### 10.2. HTTP/2 Flow Control, TCP Backpressure, and Read Timeouts

A server may produce response DATA yet the proxy **cannot accept more** because HTTP/2 flow-control windows ran out of credit or the TCP connection hit backpressure. Upstream read timeout can then be a **symptom**, not a backend logic root cause.

Inspect **HTTP/2 stream/connection `WINDOW_UPDATE`**, active streams, TCP send/receive queues, client slow-consumer metrics, and server write-blocked time. Never blame every read timeout on "slow backend processing".

## 11. Connection Pools, Upstream Queues, and Concurrency Limits

### 11.1. Waiting on a Connection Pool Differs from Connect Timeout

Suppose a gateway has an upstream pool:

~~~text
Requests R1..R100 occupy all 100 slots
R101 arrives at gateway and enters pending queue
R101 has not yet sent TCP SYN to backend
R101 waits 3 seconds and hits request deadline
~~~

This is a **pool/connection/stream slot wait timeout or request deadline**, not a backend TCP connect timeout if no SYN was sent. Access logs may report only a generic upstream timeout; combine **pending queue length, available connections, HTTP/2 max concurrent streams, and per-route connection limits**.

Holding 100 long-lived gRPC streams on one HTTP/2 connection can stall new RPCs waiting for slots even when backend CPU is idle; adding TCP connections or partitioning stream pools by design may be more appropriate than raising read timeouts—but prove it with metrics first.

### 11.2. Difference Between Pending Queues and Backend Queues

- **Pending at proxy/client:** request has not yet been dispatched upstream; backend may log no receipt.
- **Accepted at backend yet waiting on workers:** upstream TCP/HTTP headers arrived; backend handler started late.
- **Backend waiting on dependency:** handler started yet blocks on DB/API; gateway read timeout is just the outward effect.
- **Response ready yet downstream slow:** backend writes to socket, yet proxy or client reads slowly; TCP/HTTP flow control dominates.

Low backend CPU alone **does not rule out queues** at the gateway or thread pools. High backend CPU alone **does not prove** timeouts come from CPU if routes/NAT are still dropping packets.

## 12. Hands-On Linux: Verifying Each Phase with Low-Impact Tools

The commands below are examples for an authorized vantage point. Do not scan IP/port ranges, run load tests on production, or change network configuration during observation.

### 12.1. Read Timestamps and Route to Upstream

~~~bash
date -u '+UTC %Y-%m-%dT%H:%M:%SZ'

# Illustrative documentation IP; replace with verified backend IP.
ip route get 192.0.2.20

# TCP connection states on the host under investigation.
ss -tan 'dst 192.0.2.20'

# If supported by kernel and ss, inspect RTT/RTO/retrans/send queue.
ss -tin 'dst 192.0.2.20'

# Inspect interface counters on the right interface, read-only.
ip -s link show dev enp3s0
~~~

**Limitation:** `ss` shows connections only on **the host running the command**. Running it on a laptop instead of the gateway does not represent the proxy's upstream connections. Metrics like retransmissions/RTT are socket states or cumulative counters, insufficient alone to establish root cause from one snapshot.

### 12.2. Bounded TCP Connect Test

~~~bash
# Only to authorized destinations with an expected listener on that port.
nc -vz -w 3 192.0.2.20 8443
~~~

`nc` shows whether TCP connect succeeds, is refused, or times out under test conditions. **It checks neither HTTP responses nor TLS certificates.** If upstream uses mTLS, SNI, or HTTP/2, `nc` success does not prove the gateway will establish a valid upstream connection.

`nc` flags vary across OpenBSD/GNU/macOS/netcat builds. Record tool version and use the timeout flag for the installed variant.

### 12.3. Checking Upstream TLS/SNI Separately

~~~bash
# If upstream actually speaks TLS, preserve SNI and hostname verification.
# 192.0.2.20 is a documentation IP, not a real target.
openssl s_client \
  -connect 192.0.2.20:8443 \
  -servername backend.example.test \
  -verify_hostname backend.example.test \
  -verify_return_error \
  -brief < /dev/null
~~~

If the TLS handshake or certificate verification fails, that is **not by default** a TCP connect timeout or HTTP read timeout. Read TLS alerts/local verify errors and backend TLS logs, matching the proxy's trust store/SNI/ALPN. Manual OpenSSL runs may differ from the gateway in client certificates or trust stores, so document conditions.

### 12.4. cURL Measuring Full Request to a Safe Read Endpoint

~~~bash
# Safe GET to URL; disable retries for a clean single-attempt measurement.
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s pretransfer=%{time_pretransfer}s ttfb=%{time_starttransfer}s total=%{time_total}s\n' \
  'https://api.example.test/health'
printf 'curl_exit=%s\n' "$?"
~~~

**Reading cURL properly:**

- `time_namelookup`, `time_connect`, `time_appconnect`, `time_starttransfer`, `time_total` are usually **cumulative timestamps** from request start; **do not add them together** to get total.
- `--connect-timeout` bounds cURL's connection establishment phase; `--max-time` bounds the entire command. **These are cURL's timers**, not the proxy timeouts under investigation.
- `http=000` can mean no HTTP response status was received; this **is not** a real HTTP status.
- Client cURL usually connects only to the **frontend hostname**, not directly measuring Gateway→Backend; cURL's `time_connect` **is not** the proxy's `upstream_connect_time`.
- If the URL goes via an HTTP proxy, VPN, or multi-IP DNS, inspect `remote_ip`/proxy config and actual path.

**Distinguishing example:** client cURL reports connect 40 ms, TTFB 3.5 s, and HTTP 504. That shows **client→frontend connect was fast**, while the remaining 3.5 s occurred at a proxy hop or backend; check gateway logs to classify.

### 12.5. Testing One Backend IP While Preserving Hostname If Authorized

~~~bash
# Pin IP for cURL while preserving URL hostname and TLS verification.
curl --silent --show-error --output /dev/null \
  --resolve api.example.test:443:192.0.2.20 \
  --connect-timeout 3 --max-time 12 --retry 0 \
  --write-out 'remote_ip=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  'https://api.example.test/health'
~~~

`--resolve` pins the IP only for **this cURL test**, without changing production DNS. It preserves hostname/SNI/HTTP Host from the URL on direct connections. When a forward proxy is active, routing and `--resolve` behavior may differ; document explicitly. Never use `--insecure` to bypass certificate errors, as doing so changes measurement conditions.

## 13. Packet Capture: Locating SYN, ACK, Request, and Response

When logs are insufficient, run bounded captures on **the gateway's actual interface** or both ends of the upstream hop, if authorized:

~~~bash
# Max 15 seconds or 200 packets to one upstream IP/port.
# Verify actual interface enp3s0 and real endpoint.
sudo timeout 15 tcpdump -ni enp3s0 -c 200 -s 160 \
  'host 192.0.2.20 and tcp port 8443'
~~~

**Do not issue side-effecting requests** merely to generate capture traffic; if testing is needed, use only authorized GET/health, disable retries, and record the request ID.

### 13.1. Common Capture Patterns

~~~text
A. Connect incomplete at gateway:
02:10:00.000 P -> S SYN
02:10:01.020 P -> S SYN retransmission
02:10:02.100 P logs upstream connect timeout
=> No SYN-ACK seen at P; need capture/logs at S to pinpoint.

B. TCP and TLS succeed, waiting for response:
02:11:00.000 TCP established
02:11:00.030 TLS upstream completed
02:11:00.034 HTTP request sent
02:11:03.100 P logs upstream header timeout
=> Suspect response wait / upstream processing; need backend logs.

C. Idle pool reuse hits reset:
02:12:00.000 Previous request completed
02:13:00.000 LB sends FIN due to idle keepalive
02:13:00.010 Proxy reuses old socket
02:13:00.011 Proxy logs upstream reset/closed
=> Suspect stale pooled connection; not necessarily connect timeout.
~~~

**Note on TLS/HTTP/2:** undecrypted pcaps usually **do not show HTTP request contents, response headers, or stream IDs**. Use proxy HTTP logs/telemetry; never infer "the request was not sent" merely because Wireshark displays `TLS Application Data`. In TLS 1.3, handshake messages/alerts after ServerHello can also be encrypted.

### 13.2. Correlating Two-Sided Captures

| Gateway Egress | Backend Ingress | Supported Interpretation |
| --- | --- | --- |
| SYN sent, no SYN-ACK back | No SYN seen | Suspect path or capture point |
| SYN sent, no SYN-ACK back | SYN arrived, SYN-ACK sent | Suspect return path, NAT/ACL, or incomplete capture |
| TCP established, request written | Backend sees no request | Suspect path/proxy/flow or wrong capture/decryption |
| Gateway waits for headers | Backend received request, no response yet | Inspect queues/handlers/dependencies |
| Backend writes response to socket | Gateway receives late or never | Inspect TCP retransmissions, backpressure, firewall, capture quality |
| FIN after idle | Pooled connection reused right at close | Suspect keepalive timeout race between sides |

Both captures must record **UTC, clock offset, pre/post-NAT source/destination IP/port, and tool packet drops**. Skewed clocks or overloaded SPAN ports lead to false inferences. Never use a single client-side capture to blame a specific intermediate device for dropping packets.

## 14. Diagnosing on Windows and Without Command Access on the Proxy

PowerShell can inspect DNS/IP config and TCP socket states on **the host running the command**:

~~~powershell
[DateTime]::UtcNow.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")

Resolve-DnsName -Name "api.example.test" -Type A

Test-NetConnection -ComputerName "api.example.test" -Port 443 -InformationLevel Detailed

Get-NetTCPConnection -RemotePort 443 |
  Select-Object LocalAddress, LocalPort, RemoteAddress, RemotePort, State

curl.exe --version

curl.exe --silent --show-error --output NUL --connect-timeout 3 --max-time 12 --retry 0 --write-out "http=%{http_code} remote_ip=%{remote_ip} total=%{time_total}s" "https://api.example.test/health"
~~~

`Test-NetConnection` is a **TCP connectivity test**; it checks neither gateway upstream connect, TLS certificates, HTTP responses, nor backend read timeouts. In some Windows PowerShell versions, `curl` is an alias for `Invoke-WebRequest`; use `curl.exe` to invoke the cURL binary.

If another team manages the gateway, request **specific evidence** rather than asking for root access: request ID/timestamp, `upstream_addr`, connect/header/response timings, retry attempts, reset reasons, pool pending, connection/stream idle timers, and backend receive timestamps. Do not install extra tools or enable system-wide debug logs without authorization.

## 15. Isolation Workflow Across the Three Timeout Branches

### Step 1 — Establish Subject and Scope

Record verbatim client error, HTTP/gRPC status, UTC time, URL/RPC, client deadline, actual IP, proxy chain, selected upstream backend, error rate, request ID, and scope (one node, one AZ, one client cohort, after idle, or only under high load).

### Step 2 — Read Logs at the Error-Emitting Hop

Identify **which proxy actually emitted the HTTP status or reset**, connection/stream ID, and **timer/reason** in logs. Distinguish a proxy generating 504 locally from an upstream **actually returning HTTP 504** that the proxy merely forwarded. Record `upstream_addr` and attempt count.

### Step 3 — Branch by Last Completed Milestone

~~~text
Did client get an error response from proxy?
    |
    v
Did gateway pick an upstream peer and send TCP SYN?
    |
    +-- No -> DNS/service discovery, pool queue, target selection,
    |         route budget, or circuit breaker.
    |
    +-- Yes, TCP/TLS establishment incomplete
    |         -> connect timeout / TLS handshake timeout / route/ACL.
    |
    +-- Yes, connected and request sent
                |
                +-- No response headers yet
                |       -> header/first-byte read timeout, backend queue,
                |          dependency, request not fully delivered.
                |
                +-- Headers arrived, body/stream stalled
                        -> inter-read/stream idle/flow-control,
                           slow-consuming client, overall deadline.
    |
    v
If failures occur only after an idle gap before the next request:
    -> idle keepalive/pool reuse/NAT timeout race.
~~~

This diagram is a **decision aid**, not a replacement for understanding overlapping product timers. If an overall timer expires before a phase timer, logs may show only route timeout even when connect or read was also slow; compare budgets.

### Step 4 — Choose Low-Impact Tests

- **Suspect connect:** read upstream IP/port from logs, route/ACL/listener, SYN/SYN-ACK at gateway and backend when needed.
- **Suspect read/header:** correlate request ID, backend receive time and handler/dependency stages, response first byte.
- **Suspect idle:** measure inactivity gap before close, FIN/RST sender, pool reuse, and keepalive/NAT/LB timeouts.
- **Suspect queue:** check pool pending, active upstream connections/streams, admission/circuit-breaker metrics.
- **Suspect client deadline:** check client cancel timestamp, gRPC deadline, and status at proxy.
- **Suspect streaming:** check DATA/trailers/heartbeats, HTTP/2 stream idle, and overall deadline separately.

### Step 5 — Write a Falsifiable Hypothesis

Example: "The proxy pool is reusing an upstream socket that the LB closed after 60s idle." This predicts **errors cluster on the first request after ~60s idle**, FIN/RST appears near that mark, and subsequent requests on fresh connections succeed. If errors occur even under continuous traffic without FIN/RST, revise the hypothesis.

### Step 6 — Change Only Under Controlled Governance

Do not multiply system-wide timers by 10× because of one failure. When changing **idle timeout, connection pool lifetime, response/read timeout, gRPC deadline, backend worker capacity, or retries**, require:

1. Previous effective config, owner, scope, and SLA constraints.
2. Evidence showing which timer expired first and why.
3. Testing on one approved route/node/canary.
4. Before–after metrics: error rate, p50/p95/p99 latency, memory/CPU, active/pending connections/streams, client cancellations, retry amplification.
5. Rollback criteria, especially if raising timeouts holds connections/resources longer.

## 16. Nine Practice Scenarios

### Scenario A — Connect Timeout Due to Broken Route to One Backend

**Illustrative facts:**

~~~text
Gateway P receives GET /health at 02:10 UTC.
P selects backend 192.0.2.20:8443.
P sends SYN, sees no SYN-ACK within 1 second.
Gateway log: upstream connect timeout.
Other backend B 192.0.2.21:8443 returns 200.
~~~

**Observation:** one attempt failed establishment to backend A from gateway P. **Hypothesis:** backend IP/route/ACL, listener, or return path; B working is insufficient to conclude host A is down. **Test:** compare routes/security policies and two-sided SYN/SYN-ACK captures between A and P. Do not raise read timeout because the request was never sent.

### Scenario B — Slow Backend Processing, Proxy Hits Header Read Timeout

~~~text
Gateway P -> Backend S TCP/TLS connect: 15 ms
P sends full request headers at T0
S logs handler started: T0 + 10 ms
S logs dependency DB query duration: 4.5 s
Gateway header/read timeout: 3 s
Client receives HTTP 504 at T0 + 3 s
~~~

**Interpretation:** evidence shows the gateway sent the request, and backend processing + dependency exceeded budget before response headers. **Do not conclude** the root cause is a timer that is too small; inspect DB latency, locks/thread pools, and required deadlines. Raising timeouts may reduce 504s while making clients wait longer and tying up resources without fixing the DB bottleneck.

### Scenario C — Streaming Response Sends Data Yet Hits Overall Request Timeout

Backend emits one chunk every 2 seconds; `read gap timeout=5 s`, yet `overall route timeout=20 s`. Stream runs 30 seconds.

**Conclusion:** each 2-second read gap **does not exceed** the 5s read gap; however, the 20s total route budget expires before the stream finishes. Distinguish total timer from inter-read timer, and check stream policy. Do not conclude "read timeout was ignored" simply because the stream ran past 5 seconds.

### Scenario D — First Request After 60s Idle Gets Reset

Gateway pool retains backend connections. Upstream LB closes idle around 60s; gateway reuses a stale socket on the next request, logs `upstream connection reset`, and the next request on a new connection succeeds.

**Hypothesis:** mismatched keepalive idle timeout / pool reuse race. **Evidence:** FIN/RST, connection reuse counter, idle duration, and upstream selected host. Review pool lifetime/idle policy/idempotent retries before altering timers. Do not call this reset a TCP connect timeout unless logs specifically show establishment timeout.

### Scenario E — gRPC Streaming Cut Despite Regular PINGs

Client holds a bidirectional RPC; the app sends no messages for 40 seconds. HTTP/2 PINGs work, yet the proxy logs **stream idle timeout=30 s** and sends `RST_STREAM`.

**Interpretation:** connection-level liveness does not guarantee **stream-level progress**. Check the proxy's stream idle definition, valid silent-stream needs, deadlines, app heartbeat policy, and resources. Do not increase PING rate; servers may even reject excessive PINGs.

### Scenario F — Client Deadline Expires Before Gateway Read Timeout

~~~text
Client gRPC deadline: 2 s
Gateway upstream read timeout: 10 s
Backend response: 4 s

T+2: client cancels RPC, may send RST_STREAM CANCEL
T+4: backend finishes yet client already left
Gateway may log downstream remote close/cancel.
~~~

**Observation:** the client deadline cuts off first. Do not raise gateway read timeout from 10s to 30s to "save" a 2s RPC. Optimize backend/dependencies, queues, and SLAs, or align deadlines if longer waits are genuinely required.

### Scenario G — Pool Queue Causes Timeout While Backend CPU Is Low

Gateway caps upstream connections/HTTP/2 stream slots. Many long-lived streaming RPCs occupy slots; new unary RPCs wait 5 seconds before dispatching. Backend CPU is low, with no corresponding request IDs.

**Hypothesis:** admission/connection pool congestion **before the backend**. Inspect pending queues, active streams, max concurrent limits, connection counts, and time-to-open-stream. Never call it a TCP connect timeout if no SYN or stream open occurred.

### Scenario H — HTTP 200 Headers Sent, Body Closed by Read Timeout

Upstream sends HTTP 200 and part of the body, then pauses 8 seconds with no data; proxy read gap is 5 seconds. Client sees a response starting with 200, then truncated body / HTTP/2 `RST_STREAM`.

**Interpretation:** the gateway cannot change status to 504 after response headers are sent. Record **incomplete response**, missing `END_STREAM` or TCP close/reset, bytes received by app, and proxy error logs; HTTP 200 headers **do not mean** the request completed.

### Scenario I — HTTP 504 at Edge, Real Failure at Second Proxy

Edge E calls Gateway P; P calls Backend S. P connects to S cleanly yet hits a read timeout at 3s and returns 504 to E; E forwards 504 to the client. E's access log shows only `upstream_status=504` from P.

**Inference:** E **received HTTP 504 from upstream P**; insufficient to claim E hit a connect timeout. Trace the request ID into P to see the read timeout on P→S. Always identify **which proxy emitted the error first**.

## 17. Common Mistakes When Handling Timeouts

### 17.1. "Increasing Every Timeout Will Fix It"

Raising timeouts merely makes everyone **wait longer**. If the backend is truly deadlocked, queue-saturated, or stuck on an unresponsive dependency, longer-lived connections consume more workers, connections, and memory, raising load. Find the root cause and measure p95/p99, queues, and retry amplification.

### 17.2. "504 Means the User's Internet Link Is Broken"

Not necessarily. The client may reach the edge fast while the edge/gateway waits on upstream. Inspect client connect/TLS times and per-hop proxy logs before blaming the user's network.

### 17.3. "Connect Timeout and Read Timeout Both Mean a Slow Server"

Connect timeouts can stem from network/ACLs/routes/listeners/backlog or connection setup; read timeouts happen **after partial establishment** and can stem from backend processing, transport, or flow control. The two require different measurement points.

### 17.4. "Read Timeout = Total Response Duration"

Not always true. NGINX `proxy_read_timeout` is an example of an inter-read timer; overall route/request deadlines have different semantics. Verify **the exact setting and version**.

### 17.5. "A 200 Response Means No Timeout Occurred"

If body/trailers remain incomplete and the downstream stream resets, an initial HTTP 200 **does not prove** the transaction succeeded. Especially in gRPC, HTTP 200 can arrive with an error `grpc-status` in trailers.

### 17.6. "Pinging the Backend Means Upstream TCP/TLS Is Healthy"

ICMP Echo, TCP connect, TLS handshake, and HTTP/gRPC responses are distinct layers. Ping may be allowed while the TCP port is blocked, or blocked while the application works fine.

### 17.7. "Idle Timeout Means the Proxy Has a Bug"

Closing idle connections after an expected window can be **normal behavior**. The incident is when requests suffer from reuse races, poor reconnects, mismatched timeouts, or streams closed earlier than business requirements allow.

### 17.8. "Retrying Every Request Is Safe"

Retries can duplicate non-idempotent POST/PUT actions, side-effecting RPCs, or trigger a **retry storm** against an overloaded upstream. Retry only under policy with bounded attempts/budgets and proper request IDs/idempotency keys.

## 18. Proxy/Upstream Timeout Incident Report Template

~~~text
Incident ID / recorder:
UTC timestamp and affected window:
Client/app, URL or gRPC service/method, verbatim error:
HTTP status / gRPC status / TCP FIN/RST / HTTP/2 reset:
Client deadline and cURL timings (if any):
Proxy chain A→B→C, first error-emitting hop:
Frontend SNI/ALPN, upstream IP:port, upstream TLS:
Request ID / trace ID / connection ID / stream ID:
Backend/upstream chosen via discovery/DNS:
Active/pending connection/stream counts and pool reuse:
Attempt count, retry reason, per-try/total budget:
Timer that **actually** expired: connect/read/header/idle/route/deadline:
Effective setting name, value, and product version:
T0 client request; T1 proxy ingress; T2 upstream selection:
T3 TCP SYN; T4 connected/TLS; T5 request forwarded:
T6 response header; T7 body chunk; T8 stream closed:
Upstream connect/header/response times per attempt:
Proxy error log and separate downstream/upstream statuses:
Backend received time, handler/dependency time, response time:
TCP retransmissions/send queue, TLS errors, route/ACL counters:
Idle duration and FIN/RST sender, if applicable:
Capture points, interface, drop stats, clock/UTC offset:
Observations E1/E2/E3; hypotheses H1/H2 and falsification criteria:
Next low-impact test, authorized operator:
Change, prior config, canary, rollback, and impact:
Before–after comparison results; conclusion scope:
~~~

**Example rigorous conclusion:**

> At 02:10 UTC, gateway P logged `upstream connect timeout` for an attempt to backend IP S:8443 after ~1 second, while available logs show no HTTP request reaching S. Captures at P show outbound SYNs without SYN-ACKs; this currently confirms P→S establishment did not complete at P, **without yet determining** whether SYN was lost in transit, S failed to respond, or return packets missed P. Next step is correlating S-side captures/logs and ACL/routing in the same window, without raising `read_timeout`.

This conclusion states only what is **proven**, separates it from hypotheses and next tests, and avoids guessing routing/firewall edits.

## 19. Self-Assessment Exercises and Answers

### Exercise 1 — Connect or Read?

Gateway cannot connect to backend; capture at P shows SYN retransmissions without SYN-ACK. Logs show upstream connect timeout. Should you raise upstream read timeout first?

**Answer:** no. A read timer will not solve an incomplete TCP establishment. Inspect backend IP/port, routes, security policy, listener, backlog, SYN/SYN-ACK path, and logs on both sides.

### Exercise 2 — Response Longer Than Read Timeout

NGINX `proxy_read_timeout` is 5 seconds. Backend streams a body for 30 seconds sending a chunk every 1 second, with no shorter overall timeout. Must NGINX time out at second 5?

**Answer:** no. Under `proxy_read_timeout`'s inter-read semantics, continuous data arriving before each 5s gap expires can keep the response alive. Verify effective config, buffering, and other timers.

### Exercise 3 — Normal Idle

A keepalive connection closes via FIN after 60 seconds with no requests; the next request opens a new connection and returns 200. Is this an incident?

**Answer:** not yet. Idle closure is valid behavior per policy. It becomes an incident only if requests fail, reconnects are slow/broken, or the timeout violates requirements.

### Exercise 4 — Client Deadline Shorter Than Gateway

Client sets a 2s deadline; gateway read timeout is 10s; backend responds after 4s. Which side is likely to cancel first?

**Answer:** the client can hit its deadline first and cancel the request. Raising gateway read timeout from 10s to 20s will not help a request with a 2s deadline.

### Exercise 5 — HTTP 200 Sent, Body Cut Off

Proxy already forwarded 200 response headers to the client, then the body pauses past read gap timeout. Client receives a truncated body. Should this be reported as an HTTP 200 success?

**Answer:** no. 200 headers were sent, yet the response did not complete validly. Record stream truncated/RST/FIN, bytes received, and proxy error logs; the proxy may be unable to change status to 504 after headers leave.

### Exercise 6 — Pool Wait Differs from TCP Connect

Gateway pending queue grows, and requests time out before opening a TCP connection or HTTP/2 stream. Can you call this an upstream TCP connect timeout?

**Answer:** no. If no SYN was sent, requests waited on a **pool/admission/stream slot** or hit overall budget. Check queue length, connection pool, max streams, and time-to-dispatch.

### Exercise 7 — gRPC Stream Idle While HTTP/2 PINGs Still Run

A bidi RPC has no new messages for 40 seconds. Proxy stream idle timer of 30s resets the stream; HTTP/2 PINGs continue normally. Is this contradictory?

**Answer:** no. Connection-level PINGs do not necessarily refresh stream idle timers. Review stream-progress definitions, deadlines, and valid application heartbeats.

### Exercise 8 — Which Proxy Generated HTTP 504?

Client receives 504 from Edge E. E logs show P returned `upstream_status=504`. P logs show read timeout to S. Who originated the timeout per evidence?

**Answer:** proxy P logged a read timeout talking to S, while E likely just forwarded HTTP 504. Verify per-hop request IDs and P logs so you do not blame connect timeout on E.

### Exercise 9 — Is cURL Connect Time the Upstream Connect Time?

Client cURL reports `time_connect=0.02s` and HTTP 504 after 3 seconds. Can you say gateway→backend connect took 20 ms?

**Answer:** no. cURL measures the connection from **client to cURL's peer**, usually edge/frontend. Gateway upstream connect must come from gateway logs/telemetry or P→S captures.

### Exercise 10 — Retries Amplifying Pressure

A payment-creation endpoint hits read timeouts. A colleague wants to retry every failure 3 times immediately. What prerequisites come first?

**Answer:** verify whether the backend may already have processed the request, idempotency keys, retry policy, timeout budgets, and load. Uncontrolled retries risk duplicate payments or retry storms.

### Exercise 11 — Upstream TLS Failure Is Not a Read Timeout

Gateway TCP connect to S succeeds, yet TLS client certificate is rejected by the server, which sends a TLS alert and closes. What is the accurate conclusion?

**Answer:** upstream TLS handshake/authentication failure per evidence; do not call it an HTTP read timeout or TCP connect timeout when TCP is up and a TLS alert is clear. Inspect mTLS, trust chain, SNI, and logs.

### Exercise 12 — Low CPU Yet High Timeouts

Backend CPU has ample headroom, while the gateway reports 40 RPCs waiting for slots before sending HEADERS; gRPC deadline is 1 second. Is adding backend worker threads appropriate?

**Answer:** insufficient evidence. Prioritize inspecting upstream connection/HTTP/2 stream pools, max concurrency, long-lived streams, pending queues, and time-to-open-stream; the backend may not even be receiving the requests.

## 20. Checklist Before Concluding the Timeout Type

- [ ] Recorded **exact client, proxy chain, upstream IP:port, UTC timestamp, and request ID**.
- [ ] Distinguished the first hop emitting the HTTP error from hops merely forwarding the status.
- [ ] Separated **DNS/pool wait/TCP connect/TLS** from **upstream read** and **idle**.
- [ ] Verified whether connect/handshake completed before labeling a read timeout.
- [ ] Separated **waiting for response headers**, **body chunk gaps**, and **overall deadline**.
- [ ] For streaming/SSE/gRPC, checked deadlines, heartbeats, stream idle, connection idle, and flow control.
- [ ] For post-idle failures, checked pool reuse, keepalive policy, NAT/LB timeouts, and FIN/RST direction.
- [ ] Read effective timeout settings and exact product/version definitions rather than assuming from generic names.
- [ ] Recorded retry count and per-attempt timings; did not blend multiple backends into one duration.
- [ ] Checked connection/stream pending queues, active counts, and concurrency limits.
- [ ] Distinguished HTTP 502/503/504, 499 logs, gRPC statuses, TCP RSTs, and HTTP/2 `RST_STREAM`.
- [ ] Correlated client, proxy, and backend logs to build the T0→T10 timeline.
- [ ] When capturing packets, captured at **both ends**, bounded packets/duration, and checked drop stats and clock offset.
- [ ] Protected tokens/cookies, internal hostnames, and TLS data when storing logs/pcaps.
- [ ] Avoided raising all timeouts, weakening TLS, or enabling blanket retries without evidence.
- [ ] If fixing, prepared baseline, owner, canary, aligned SLA/deadlines, load monitoring, and rollback.
- [ ] Conclusion states **which timer expired, at which hop, after which milestone, and what evidence is still missing**.

**Lesson takeaway:** **Upstream connect timeout** indicates an upstream connection establishment phase failed within its budget; **upstream read timeout** relates to failing to receive peer responses/data during a read phase; **idle timeout** relates to inactivity on a connection or stream. Because timer names and reset conditions depend on product, **HTTP 504, TCP RST, or gRPC deadline alone cannot identify the timeout type**. Effective diagnosis follows the DNS → TCP/TLS → request → response timeline, proxy/backend logs, connection pools, idle lifecycles, and packet evidence before changing deadlines or configuration with rollback readiness.
