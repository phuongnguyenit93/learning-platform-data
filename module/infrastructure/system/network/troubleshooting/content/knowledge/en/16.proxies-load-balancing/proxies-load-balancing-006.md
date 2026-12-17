# Detecting Mismatched Keepalives or Reuse of Closed Connections

## Lesson Objectives

In the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module, this lesson focuses on a particularly misleading failure pattern: **the first request after an idle period returns an error, yet an immediate retry succeeds**. A proxy may keep a TCP connection in its upstream pool while the backend, load balancer, or firewall/NAT along that hop has already closed or forgotten the connection state. When the proxy reuses the connection, the error can surface as HTTP 502/503/504, EOF, reset, or timeout.

The goal is not "whenever an error appears, increase keepalive timeout". Learners must reconstruct **each distinct connection across client, proxy, LB, and backend**, verify where the connection closed, separate transport errors from HTTP/TLS/gRPC, and test across idle intervals to justify remediation with evidence.

After this lesson, you can:

- Distinguish **HTTP persistent connections**, **connection pooling**, **TCP keepalive**, **HTTP/2 PING**, and **application heartbeats**.
- Diagram **downstream connections** (client → proxy) separately from **upstream connections** (proxy → backend), identifying independent timeouts.
- Analyze **FIN**, **RST**, **TCP retransmissions**, **silent state expiry**, and race conditions during socket reuse.
- Read proxy metrics and logs: downstream/upstream status, connect/read times, upstream resets, connection reuse, pending requests, retries, and drain/GOAWAY.
- Run tests within **the same process/pool** across varied idle intervals alongside packet captures and fresh-connection controls, without confusing two independent `curl` invocations with socket reuse.
- Propose adjustments to **pool idle eviction**, keepalive timers, connection max-age, or draining once backed by evidence, evaluating effects on latency, resources, ports, and retry safety.

**Remember:** A socket in `ESTABLISHED` state or sitting inside a pool **does not guarantee** that intermediate hops still retain session state or that the next request will work.

## 1. Starting Scenario: First Request After Idle Returns 502

Suppose a client speaks HTTPS to a gateway, and the gateway terminates TLS and maintains HTTP/1.1 upstream keepalive connections to a backend:

```text
          TCP/TLS A                          TCP B
Client ------------------> Reverse proxy ------------------> Backend
        HTTPS :443                         HTTP :8080
                                 |                         |
                  proxy upstream pool     backend keepalive timer
```

Over time:

1. Client sends `GET /health`; proxy already has TCP connection B working and receives a 200 response from the backend.
2. Proxy returns 200 to the client and places connection B into its **upstream connection pool**.
3. After an idle interval, the backend or a middlebox along hop B closes or expires state.
4. Proxy pops connection B from the pool for the next request, even though that connection is no longer usable.
5. Proxy encounters EOF, RST, or missing ACK/response; depending on circumstances, the proxy may retry another upstream or return an error such as 502/503/504.
6. The next request opened on **a fresh TCP connection** succeeds.

This is **a realistic hypothesis**, not an absolute rule that "every first error after N seconds is caused by keepalive". Always verify new TCP establishment, upstream TLS, backend health, load balancing, DNS/IP, and logs before concluding.

### 1.1. A 502 Response Does Not Yet Show Which Side Broke

If the client receives HTTP 502 from the proxy, the client→proxy connection was usually **working well enough to deliver that 502 response**. The fault may lie in proxy→backend failing to connect, backend reset, invalid upstream response, or proxy-side handling. Do not immediately conclude "client TLS broke" or "backend definitely closed due to idle".

### 1.2. Clues That Make Stale Connection a Strong Candidate

- Only the first request after **an inactivity gap** fails; the second request succeeds.
- Errors cluster around a specific idle threshold, e.g., 55–70 seconds, rather than occurring randomly.
- A test opening **a fresh TCP connection** succeeds while requests reusing pooled sockets fail.
- Logs show phrases equivalent to "upstream connection closed/reset before response"; captures show FIN/RST or data retransmissions on the old socket.
- Failures concentrate on one proxy instance, one backend, one NAT path, or only when the pool sits idle long enough.

A single clue yields only a **hypothesis**; corroborate with packets, logs, and actual request state.

## 2. Right Diagram: Each Proxy Can Hold Multiple Independent Connections

A reverse proxy typically maintains at least two connection segments:

```mermaid
flowchart LR
    C["Client"] -->|"TCP A / TLS A / HTTP"| P["Reverse proxy"]
    P -->|"TCP B1 / HTTP or TLS B1"| B1["Backend 1"]
    P -->|"TCP B2 / HTTP or TLS B2"| B2["Backend 2"]
    P -.->|"Session/NAT state"| F["Intermediate firewall or LB"]
```

Here the dashed link to the firewall denotes a **role/potential observation point**, not that packets travel from proxy to backend **by branching off separately** in physical topology. In real incidents, place the firewall **on the TCP B1/B2 path** per your verified topology.

### 2.1. Entities Not to Confuse

| Entity | Responsibility | Related Idle Failure |
| --- | --- | --- |
| **Client HTTP pool** | Keeps TCP A to proxy for subsequent requests | Client picks a downstream socket already closed by proxy |
| **Proxy downstream listener** | Accepts TCP/TLS from clients, manages connections and HTTP streams | Proxy closes idle connections; client hits EOF/race |
| **Proxy upstream pool** | Keeps TCP B to one or more backends to reduce connect/TLS cost | Proxy picks a stale upstream socket, potentially returning 502 |
| **Backend server** | Enforces keepalive, max requests/age policies and serves requests | Backend sends FIN/RST/close before proxy evicts socket |
| **L4 LB** | Selects backends and manages TCP flows or proxies TCP per mode | Idle timeout, reset, flow-table expiry, failover |
| **Stateful firewall/NAT** | Enforces policy and tracks session mappings | Session state expires while both TCP endpoints stay ESTABLISHED |
| **TLS endpoint** | Handshakes, authenticates, and encrypts | Proxy TLS termination differs from upstream TLS to backend |

When TLS terminates at the gateway, an error from the proxy **reusing TCP B** does not mean the client undergoes **a new TLS handshake**. In HTTP/2, many concurrent requests can share TCP A, while upstream may use HTTP/1.1 or separate HTTP/2.

### 2.2. Check 5-Tuple and Timestamps

Each TCP connection is identified on the network by protocol and two address/port pairs:

```text
TCP A:
  client 10.10.1.15:51432 -> proxy 203.0.113.20:443

TCP B:
  proxy 10.20.0.10:42115 -> backend 10.30.0.25:8080
```

The two connections **do not share a TCP sequence space**. A FIN on TCP B is not a FIN on TCP A. NAT can rewrite source IP/port, making the 5-tuple observed at the backend differ from the proxy's view. Later OS reuse of a local port **does not prove** it is the same old TCP connection; inspect TCP SYN, sequence numbers, timestamps, and streams.

## 3. "Keepalive" Has Multiple Distinct Meanings

The option name "keepalive" appears across many products yet does not always refer to the same mechanism.

| Mechanism | Layer | Purpose | Evidence to Observe |
| --- | --- | --- | --- |
| **HTTP/1.1 persistent connection** | HTTP | Allows multiple sequential requests on one TCP socket | Connection reuse, no new TCP SYN between requests |
| **HTTP connection pool** | Client/proxy | Reuses sockets and bounds connection counts | Pool idle count, reused connection ID, eviction logs |
| **HTTP keep-alive idle timeout** | HTTP endpoint/proxy | Closes socket after period without HTTP activity | Timestamped FIN/close event |
| **TCP `SO_KEEPALIVE`** | Kernel TCP | Sends probes when idle to detect unreachable peer | Keepalive probes/ACKs, socket options and timers |
| **HTTP/2 PING** | HTTP/2 | Checks connection health and can keep activity if implemented | HTTP/2 PING/ACK, connection-level logs |
| **WebSocket ping/pong** | WebSocket | Protocol-level heartbeat | Control frames and replies |
| **Application heartbeat** | Application | Detects liveness and generates traffic by design | Heartbeat request/payload/ACK |
| **TLS session resumption** | TLS | Shortens TLS handshake for a new connection | New TCP SYN and TLS resumption; not an old socket |

**TCP keepalive is not `Connection: keep-alive`.** HTTP/1.1 supports persistent connections at the protocol layer, yet **does not automatically** force the TCP stack to emit keepalive probes between requests. For TCP keepalive, the socket itself must enable it; kernel sysctl defaults alone do not prove every socket uses it.

### 3.1. HTTP/1.1 and the `Connection` Header

In HTTP/1.1, connections typically persist when framing allows and closure is not requested. `Connection: close` signals the sender wants to close once the current exchange finishes, per protocol behavior. A response carrying `Connection: keep-alive` or `Keep-Alive: timeout=...` in some implementations **is not a guarantee** the connection will survive exactly that many seconds; peers, LBs, firewalls, or other policies can end it earlier.

Do not manually inject `Connection: keep-alive` as a "fix" when a proxy's upstream pool goes stale. Determine who manages the socket, which HTTP version the proxy speaks, whether response framing is valid, and whether the other side sent `Connection: close`.

### 3.2. `Connection` Is a Hop-by-Hop Header

In HTTP/1.1, `Connection` is a **hop-by-hop** header and should not be assumed to forward end-to-end across proxies. HTTP/2 **disallows connection-specific header fields** like `Connection` from HTTP/1.1, except for protocol-specific rules. Never inject HTTP/1.1 connection headers into HTTP/2 streams to keep connections alive; that can cause protocol errors.

### 3.3. HTTP/2, gRPC, and HTTP/3 Use Different Mechanisms

- **HTTP/2** multiplexes multiple streams over one connection, with PING and GOAWAY. One failed stream does not necessarily mean the TCP connection died, and GOAWAY can signal orderly draining.
- **Native gRPC over HTTP/2** has deadlines, stream resets, and final `grpc-status`. HTTP `:status 200` at stream start **does not prove the RPC finished**.
- **HTTP/3** runs over QUIC/UDP, so TCP keepalive/FIN/RST do not apply directly. QUIC has its own connection idle timeout and keepalive; measure with the right protocol tools.

In this lesson, TCP checks apply to **HTTP/1.1 or HTTP/2 over TCP**. For HTTP/3, switch to QUIC/UDP observation tools and logs.

## 4. Timers That Commonly Mismatch

There is no single system-wide "keepalive timeout". Each device measures **idle** differently and also enforces non-idle timers.

| Timer/Setting | Location | Typically Counted From | Investigation Question |
| --- | --- | --- | --- |
| **Client pool idle eviction** | HTTP client | When socket returns to pool and remains unborrowed | Does client retain socket after proxy closes? |
| **Proxy downstream idle timeout** | Proxy listener | Lack of client or stream activity per policy | Does client keep TCP A after proxy closes? |
| **Proxy upstream idle timeout** | Proxy upstream pool | Backend connection lacking request/bytes per policy | Does proxy retire sockets before backend/LB? |
| **Backend HTTP keepalive timeout** | Backend HTTP server | Wait for next request on a connection | Did backend send FIN? Did proxy receive FIN? |
| **L4 LB TCP idle timeout** | Intermediate LB | Lack of traffic refreshing flow state per policy | Does LB send FIN/RST or silently drop state? |
| **NAT/firewall session timeout** | Firewall/NAT | Unrefreshed session per device policy | Are packets on old flows dropped or reset? |
| **Connection maximum lifetime/age** | Client/proxy/LB/server | Connection age, potentially **independent of idle** | Does it drain/close after N minutes despite active traffic? |
| **Maximum requests/streams** | Proxy/server | Total requests or streams served on connection | Was connection retired after hitting limit? |
| **Read/request/stream idle timeout** | Client/proxy/backend | Wait for data within one request/stream | Is this truly idle between two requests? |
| **TCP keepalive timers** | Kernel when socket enables | TCP idle followed by probes at intervals | Are probes actually sent and treated as activity by LB? |
| **TLS handshake timeout** | TLS endpoint | Handshake started without finishing | Did failure happen on fresh TCP, not socket reuse? |

**Which value should be "shortest"?** A common heuristic is **retiring idle pooled sockets before any intermediate hop or server expires**, with a safety margin. Yet you cannot merely pick the smallest number from docs: timers start at different moments, reset conditionally, and coexist with max-age limits or independent drains. Always **measure the timestamp of the last packet in the real flow**.

### 4.1. Hypothetical Example: Three Mismatched Timers

```text
Proxy upstream pool eviction   : 120 s
Backend HTTP keepalive close   : 75 s
Stateful LB idle state expiry  : 60 s
TCP SO_KEEPALIVE on proxy      : disabled
```

If the proxy tries reusing TCP B after 68 seconds **with zero packets**:

- Backend may still hold the socket because 75s has not elapsed.
- Proxy may still hold the socket because 120s has not elapsed.
- LB may have purged flow state at 60s.
- Request packets after idle may be dropped or reset depending on LB policy; HTTP 502 is not automatically guaranteed.

If the backend sends FIN at 75s and the proxy receives it cleanly, a good proxy drops the connection from its pool. **Mismatched timeouts alone do not inevitably cause errors.** Failures depend on whether FIN reaches the proxy, when the proxy pops the socket, TCP races, and pool handling.

### 4.2. Absolute Timers Differ from Idle Timers

Some LBs/proxies enforce **maximum connection duration**, **maximum requests**, **max stream duration**, or **connection drain grace periods**. A connection carrying continuous traffic can still be retired due to **absolute age**. If errors occur consistently 30 minutes after TCP open regardless of the most recent idle gap, inspect max-age rather than only `idle_timeout`.

### 4.3. No Application Data Does Not Mean Network-Idle

TCP keepalive probes, HTTP/2 PINGs, other streams on the same HTTP/2 connection, or WebSocket pings may still be flowing. Such traffic can refresh some middleboxes' timers yet **does not guarantee** refreshing every HTTP idle timeout. Verify what counts as "idle" per hop config and packet traces.

## 5. FIN, RST, and Silent Drops During Socket Reuse

### 5.1. Backend Proactively Closes with FIN

```text
Proxy upstream pool                         Backend
      | ---- HTTP request #1 ----------------> |
      | <---------------- HTTP 200 ------------ |
      |         idle                           |
      | <---------------- FIN,ACK ------------- |  backend closes send direction
      | ---- ACK ----------------------------> |
      | [proxy detects close and drops socket] |
      | ---- fresh SYN (request #2) ----------> |
```

This can be **normal behavior**. If the proxy receives FIN and opens a fresh TCP connection for the next request, users need not see any error. If FIN arrives **concurrently** with the proxy picking the old socket to send a request, a **race** happens: one side is closing while the other just committed to reuse.

FIN is TCP's orderly one-way close mechanism. After FIN, the receiver should not continue treating that socket as a normal read/write channel for a new HTTP request. Exact ACK/FIN sequences can vary and TCP half-close can exist.

### 5.2. Backend or Middlebox Sends RST

```text
Proxy                                      LB/Firewall/Backend
  | ----- data on old TCP B ----------------------> |
  | <----------------- RST ----------------------- |
  |  upstream reset; may produce HTTP 502 to client |
```

RST is a **TCP reset**, distinct from TLS alerts and HTTP statuses. An RST bearing the backend's source IP **does not by itself prove** the backend host sent it: an intermediary can forge resets on behalf of the flow. Use two-sided captures and device logs to pinpoint origin.

A TCP RST can arise for many reasons besides idle timeout: writing bytes after peer close, application abort, firewall reject, or session state mismatch.

### 5.3. Middlebox Silently Purges State

```text
Proxy                         Stateful NAT/LB                Backend
  | --- request #1 ---------------->| -------------------------> |
  | <------------------------------ |<---------------- response |
  |                 idle            |
  |                         [flow state expires]
  | --- old TCP B data ------------> | X  (drop)
  | --- retransmission ------------> | X
  |                 timeout/502/504 depending on proxy behavior
```

When state expires **without FIN/RST**, both proxy and backend may keep `ESTABLISHED` in their kernels. This is why **reading `ss` on the proxy alone does not prove a TCP connection is still usable**. When the proxy sends data after idle, retransmissions and missing ACKs can raise latency or trigger HTTP 504 at the proxy layer.

### 5.4. Race on HTTP/1.1 Persistent Connections

A subtle bug:

```text
t=0.000  Backend returns HTTP 200 for request #1
t=59.900 Proxy returns socket to idle pool
t=60.000 Backend idle timer decides to send FIN
t=60.001 Proxy pops old socket for request #2
t=60.002 Proxy sends request #2 bytes
t=60.003 Both sides process competing close/data; request may fail
```

Timestamps are hypothetical. You cannot diagnose a race merely from "server and proxy both have 60s timeout"; you need **FIN packets, ACKs, request bytes, timestamps, and connection IDs**. Conversely, if the server sent FIN 40 seconds ago and the proxy properly ACKed and evicted the socket, the stale-pool hypothesis does not fit that connection.

## 6. Reading HTTP, TLS, gRPC, and Transport Symptoms at the Right Layer

| Client Observation | Existing Evidence | Hypothesis to Test | Cannot Yet Assert |
| --- | --- | --- | --- |
| **HTTP 502** after idle | Client received 502 from gateway/proxy | Upstream reset/EOF, bad response, upstream TLS error | Backend definitely closed while idle |
| **HTTP 503** | Received 503 from some hop | No healthy backend, circuit breaker, overload, local reply | 503 always means stale socket |
| **HTTP 504** | Gateway waited past upstream deadline | Silent drop, upstream read timeout, slow backend | Upstream never received or committed request |
| **HTTP 499** in some nginx logs | Client closed before proxy replied | Client deadline/cancel, broken downstream connection | Client actually received HTTP 499 |
| **EOF / unexpected EOF** | Stream closed before client got full data | FIN close, bad HTTP framing, upstream premature close | Always an LB timeout |
| **ECONNRESET** | TCP reset reported to process | Peer/middlebox RST, reuse race | RST source IP proves which box sent RST |
| **ETIMEDOUT** | Operation exceeded time limit | TCP retransmission, proxy deadline, slow upstream | Definitely idle; stage unknown |
| **gRPC UNAVAILABLE** | RPC failed per client status | HTTP/2 GOAWAY/`RST_STREAM`, upstream connection error, backend | Backend returned HTTP 503 |
| **gRPC DEADLINE_EXCEEDED** | RPC deadline expired | Slow upstream, network, proxy timeout | Backend never processed/committed |
| **HTTP 200 then truncated body** | Headers sent, transfer unfinished | Stream reset, premature close, network | "HTTP 200" proves request succeeded |
| **TLS handshake failure on new TCP B** | Proxy→backend fresh TCP, TLS incomplete | SNI, trust, cert, mTLS, version/policy | Caused by reusing an old TCP connection |

**Crucial point:** the first request after idle **does not always trigger a new TCP/TLS handshake**. If the proxy uses an already-`ESTABLISHED` upstream socket, inspect **data packets** on the old socket. If the proxy sends a fresh SYN, investigate TCP connect, TLS handshake, backend availability, and routing instead of immediately labeling it stale reuse.

### 6.1. Correlating Proxy-Generated Errors with Upstream Logs

A proxy can turn multiple failures into 502. Illustrative log content:

```text
2026-12-08T09:02:11+07:00 req_id=req-17
  downstream_status=502
  upstream_addr=10.30.0.25:8080
  upstream_connection_reused=true
  upstream_error="connection reset before response headers"

2026-12-08T09:02:12+07:00 req_id=req-18
  downstream_status=200
  upstream_addr=10.30.0.25:8080
  upstream_connection_reused=false
```

This is a **hypothetical log**, not a default schema for nginx, Envoy, or HAProxy. It suggests a stale connection yet does not determine whether the backend or a middlebox sent RST. If your product lacks `upstream_connection_reused`, use debug logs, connection IDs, traces, or captures to prove reuse.

### 6.2. Distinguishing Upstream Response Timeout from Upstream Connect Timeout

- **Upstream connect timeout:** proxy is trying to open **a new connection** to the backend and TCP connect fails to complete in time.
- **Upstream TLS handshake timeout:** TCP connected yet TLS to the backend did not finish.
- **Upstream response header/read timeout:** HTTP request may already have been sent and proxy awaits response; backend may be processing.
- **Connection pool idle timeout:** closes/retires sockets **between requests**, distinct from in-flight request timeouts.

If logs state `upstream connect timeout` and captures show repeated SYNs without SYN-ACK, lowering upstream pool idle lifetime will not solve fresh TCP connection failures.

## 7. Proxy Connection Reuse Mechanics

### 7.1. HTTP/1.1 Upstream Pools

A proxy may hold TCP connections per worker/instance to each backend; each connection serves multiple sequential requests. Once a response finishes, the connection returns to the idle pool if:

- Response framing was valid and fully consumed.
- Both sides allow persistent connections.
- The socket is not marked closed or broken.
- Max requests, max age, pool capacity, or eviction policies were not exceeded.
- The backend has not sent a close that the proxy already observed/processed.

**Reuse is not guaranteed.** A proxy may open a new connection due to an empty pool, connection draining, backend health, route/cluster change, HTTP protocol, TLS client config, or policy.

### 7.2. Per-Backend Connection Pooling

A proxy may maintain pools by **origin/upstream cluster, backend address, or internal key**. If only **one backend replica** has a shorter keepalive timeout than others, failures concentrate on requests routed to that replica, not across the entire service.

Example:

```text
Proxy upstream pool:
  backend A 10.30.0.25:8080 -> idle sockets: 12
  backend B 10.30.0.26:8080 -> idle sockets: 14

Backend A policy: close idle after 30 s
Backend B policy: close idle after 90 s
Proxy pool policy: retire after 120 s
```

If failures appear only when A is picked after 35–60s idle, verify A's logs/captures before adjusting every replica. A frontend load balancer may also route via sticky sessions, consistent hashing, or health state, making failure rates uneven.

### 7.3. Connection Draining During Deploys or Failover

During proxy/backend rolling restarts, endpoint changes, or LB route shifts, older connections may be intentionally closed. Clues:

- Failures cluster around deploy, scale-down, or LB failover timestamps.
- FIN/RST appears as pods/instances leave the pool.
- In-flight requests are cut, or HTTP/2 emits GOAWAY.
- Backend health checks flip, or connection max-age / drain timeouts hit limits.

This is a **lifecycle/draining** issue, not necessarily "idle timeout too short". Correlate deployment timestamps, pod termination, drain grace periods, readiness, and error rates. Proper draining stops new requests, lets in-flight work finish where appropriate, and closes connections cleanly per policy.

### 7.4. Forward Proxies and CONNECT Tunnels

For HTTPS via an explicit forward proxy:

```text
Client --TCP to forward proxy:3128--> Proxy --TCP to origin:443--> Origin
            CONNECT origin:443
            TLS inside tunnel unless intercepted
```

If the proxy opens a dedicated TCP tunnel to the origin, idle timeouts may belong to **downstream client↔proxy** or **upstream proxy↔origin**. If the proxy performs TLS interception, **two independent TLS sessions** exist. Do not confuse the HTTPS hostname with the client's first TCP destination IP. When diagramming, mark who DNS-resolves the origin and who terminates TLS.

## 8. HTTP/2 and gRPC: Multiplexing and GOAWAY Change Interpretation

### 8.1. One TCP Connection Carries Multiple HTTP/2 Streams

```text
Client ---- TCP/TLS/HTTP2 connection ---- Proxy
                 | Stream 1: GET A
                 | Stream 3: GET B
                 | Stream 5: gRPC call C
```

Streams can run concurrently on one TCP/TLS connection. An HTTP/2 stream receiving `RST_STREAM` **does not mean** the TCP connection closed; conversely, a TCP RST tears down all streams simultaneously. An active stream can also keep an L4 timer from treating the connection as idle even while another stream has waited silently for a long time.

### 8.2. GOAWAY Differs from RST

**GOAWAY** tells an HTTP/2 peer it will accept no new streams on that connection beyond a specified last stream ID; the client/proxy can open a new connection for future streams. GOAWAY is commonly used in graceful shutdown/draining and does not prove packet loss.

**`RST_STREAM`** ends a specific stream with an HTTP/2 error code. gRPC clients may map this to statuses such as `UNAVAILABLE` depending on context; read the final `grpc-status` if present, stream error, and logs. Never assume `HTTP :status 200` means the RPC succeeded.

### 8.3. HTTP/2 PING and Keepalive Enforcement

An HTTP/2 PING generates connection-level traffic and helps detect unresponsive peers. However:

- PING is not an HTTP request or proof the backend business handler is healthy.
- Some servers/proxies rate-limit **PING frequency**, especially with no active streams; excessive PINGs can trigger GOAWAY or connection closure.
- Connection-level idle timeout, **stream idle timeout**, and **max connection duration** are separate timers.
- A proxy terminating HTTP/2 and speaking HTTP/1.1 upstream does not automatically translate client PINGs into TCP keepalives upstream.

Do not solve every failure by turning on 1-second PINGs. Inspect both sides' policies and logs.

### 8.4. HTTP/3/QUIC

HTTP/3 uses QUIC/UDP; idle timeouts, PING, and connection migration belong to QUIC. If client and LB speak HTTP/3, capturing `tcp port 443` is insufficient. Observe UDP/443, QUIC connection IDs, negotiated transport parameters, HTTP/3 logs, and fallback behavior; do not project TCP FIN/RST onto QUIC.

## 9. Client-Side Checks: TCP/TLS Success Does Not Mean Upstream Is Healthy

### 9.1. Verify Endpoint and Active Proxy

On Linux:

```bash
# Confirm DNS via appropriate system resolver.
getent ahosts api.example.com

# Check destination IP and route if app uses no explicit proxy.
ip -4 route get 203.0.113.20

# Inspect proxy env vars if permitted and secrets are masked.
env | grep -i '_proxy'

# Fresh TCP connect to frontend.
nc -vz -w 3 203.0.113.20 443

# Observe HTTPS connection and frontend status.
curl -v --connect-timeout 3 --max-time 15 \
  https://api.example.com/health
```

These checks verify whether **client→proxy/LB** works. If the fault sits in **proxy→backend**, running `nc` from a laptop to the frontend can still pass completely.

### 9.2. Pin IP While Preserving SNI and Host

```bash
# Test same TLS/HTTP hostname while connecting to one specific frontend IP.
curl -v --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:203.0.113.20 \
  https://api.example.com/health
```

Helps avoid mixing results across multiple VIPs/CDNs. However, if the client uses an **HTTP proxy**, `--resolve` may not force the connection straight to an origin IP; inspect `curl -v` and proxy policy. Never use `-k`/`--insecure` as a TLS workaround.

### 9.3. Measure DNS/TCP/TLS/HTTP with curl

```bash
curl -sS -o /dev/null \
  --connect-timeout 3 --max-time 15 \
  -w 'http=%{http_code} remote_ip=%{remote_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.example.com/health
```

Timestamps are **cumulative**, not additive. A proxied request returning 502/504 after waiting on upstream can still show fast client TCP connect and TLS times. If a TCP connection is reused, connect/TLS timings will not reflect a fresh handshake.

**Note:** Two `curl` invocations from **two separate processes** normally do not share an HTTP connection pool. That **cannot properly test client/proxy reuse faults** when the bug appears only when one process holds sockets long-term.

## 10. Observing TCP Sockets and Packets at the Right Hop

### 10.1. Read Socket States Without Over-Concluding

```bash
# Inspect TCP connections on the proxy host/netns, if authorized.
ss -tan

# ESTABLISHED with timers, process, and TCP details when permitted.
ss -tinop state established

# View sockets to a known backend and port.
ss -tn 'dst 10.30.0.25 and dport = :8080'

# States indicating close lifecycles.
ss -tan state close-wait
ss -tan state time-wait
```

If the proxy runs in a container/pod, inspect from the right **network namespace**. `ESTAB` on the proxy does not prove the LB/NAT still retains session state; persistent `CLOSE_WAIT` can suggest the app has not closed after receiving peer FIN; many `TIME_WAIT` sockets can be normal under high connection churn. Never forcibly kill sockets before collecting evidence.

### 10.2. Capture Upstream and Downstream TCP Separately

Suppose the proxy has interface `eth0`, backend IP `10.30.0.25:8080`, and frontend VIP `203.0.113.20:443`. Capture on **the exact interface/namespace and actual flow**:

```bash
# Upstream capture between proxy and backend: start before first request.
sudo tcpdump -ni eth0 -s 0 -w proxy-upstream.pcap \
  'host 10.30.0.25 and tcp port 8080'

# Client-facing HTTPS capture where observable.
sudo tcpdump -ni eth0 -s 0 -w proxy-downstream.pcap \
  'host 203.0.113.20 and tcp port 443'

# Filter FIN/RST on upstream connections.
tcpdump -nn -tttt -r proxy-upstream.pcap \
  'tcp[tcpflags] & (tcp-fin|tcp-rst) != 0'

# Filter TCP SYN to see when proxy opens fresh connections.
tcpdump -nn -tttt -r proxy-upstream.pcap \
  'tcp[tcpflags] & tcp-syn != 0'
```

**Adjust filters to reality:** if the VIP lives directly on the proxy, filtering `host VIP` at the proxy may not capture downstream peers as expected; determine source/destination addresses from `ss` and routes, then filter on actual client/peer addresses. With NAT or sidecars, the upstream hop may use different IPs/ports. Capturing on the proxy alone cannot determine which middlebox generated RST/drops; capture at the backend and collect flow logs when authorized.

### 10.3. Key Wireshark Signals

```text
tcp.flags.syn == 1 && tcp.flags.ack == 0
tcp.flags.syn == 1 && tcp.flags.ack == 1
tcp.flags.fin == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
tcp.analysis.keep_alive
tcp.stream == 5
```

For a given stream:

1. Find SYN/SYN-ACK/ACK, record 4-tuple and `tcp.stream` ID.
2. Identify the last response before idle and timestamp of the actual last byte/ACK.
3. Inspect FIN/RST during idle, direction, and corresponding ACKs.
4. Observe the **first request after idle**: does it traverse the old stream or open a fresh SYN?
5. If data retransmits, check whether ACKs arrive and whether the flow crosses NAT/LB.
6. Correlate request timestamps/connection IDs with proxy and backend logs.

Several TCP analysis filters are **heuristics**: packet drops in capture, TCP segmentation offload, and retransmissions/reordering can cause incomplete Wireshark flags. Never treat an analysis tag alone as root-cause proof.

### 10.4. Capturing Through Middleboxes: Watch for Router ICMP

When suspecting PMTUD, path shifts, or router errors, capture both TCP and relevant ICMP briefly:

```bash
sudo tcpdump -ni eth0 -s 0 -w upstream-path.pcap \
  '(host 10.30.0.25 and tcp port 8080) or icmp'
```

Reason for keeping `icmp` broad: ICMP errors from **intermediate routers** carry a source IP different from the backend's. Filtering `host backend and icmp` would miss essential ICMP messages. For IPv6 include `icmp6` and inspect ICMPv6 Packet Too Big; never conflate IPv4 and IPv6.

### 10.5. Correlating Two-Sided Captures

```text
Proxy capture P               LB/Firewall                 Backend capture B
     | old TCP data ------------->|                              |
     |                            | ---- forwarded? -----------> |
     |                            | <--------- ACK/FIN/RST? -----|
     | <----- what arrives? ------|                              |
```

Examples:

- **P sees outbound data, B sees nothing:** bisect proxy→backend; inspect firewall/NAT/route/filter.
- **B sees data and sends RST:** backend likely reset; check app/listener logs and socket state.
- **B sent FIN during idle, P never saw FIN:** check middlebox/return path/capture.
- **P saw FIN and ACKed properly before new request:** check whether proxy evicted the socket; the next request may use a different connection.
- **P sent new SYN, SYN went un-ACKed:** suspect upstream connect/path, not reuse of an old socket on that attempt.

Synchronize clocks and record NAT tuples between both points. **Packets reaching an endpoint do not prove the application processed the payload**; check HTTP/gRPC/backend logs as well.

## 11. Reading Proxy Logs Without Guessing from Product Names

Proxies/ingresses/LBs provide access logs, error logs, metrics, and connection debug logs. Field names and contents vary by **deployment, version, and config**, so the table below is a **search framework**, not a fixed schema.

| Information Needed | Why It Matters | Evidence to Correlate |
| --- | --- | --- |
| Downstream status, response flags | Did client get 200/502/503/504 or a connection reset? | Client `curl`/HTTP logs and request ID |
| Upstream address / cluster / backend instance | Which backend received the request? | DNS/LB mapping, backend logs |
| Upstream connect time | Did it spend time opening fresh TCP/TLS? | SYN/SYN-ACK and TLS handshake at proxy |
| Upstream response/header time | Did backend respond within deadline? | Backend processing trace |
| Upstream connect/reset/EOF reason | Failed before response or mid-stream? | FIN/RST/ACK/retransmission PCAP |
| Connection ID / reused flag | Was an old socket borrowed from the pool? | TCP stream / fresh SYN |
| Retry count / attempts | Did gateway retry to another backend? | Trace IDs, each upstream address/status |
| Pending pool requests / active connections | Pool exhausted, deep queue, or circuit breaker tripped? | Proxy metrics, concurrency |
| Drain/GOAWAY/deploy events | Did backend/ingress undergo lifecycle changes? | Release/controller logs |
| Effective timeout settings | Upstream idle, downstream idle, max age, request/read time | Config of the exact instance and version |

### 11.1. Helpful Error Message Families

Real logs may contain equivalents of:

- "upstream prematurely closed connection"
- "upstream reset before response headers"
- "connection reset by peer"
- "upstream connect error"
- "read timeout waiting for response headers"
- "no healthy upstream"
- "upstream TLS handshake failure"

These are **illustrative phrasings**, not guaranteed exact strings for any given product. "Prematurely closed" can also stem from backend crashes, graceful shutdown, invalid response framing, or in-request app closures—not solely idle mismatches.

### 11.2. NGINX, Envoy, and HAProxy Specifics

- **NGINX:** commonly includes upstream keepalive connections, request-count/time retention limits, and separate read/write timeouts; logs can record upstream address/status/timings when configured. Never confuse `proxy_read_timeout` with keeping **an idle socket open between two requests**.
- **Envoy:** commonly separates downstream/upstream connection pools, connection idle, stream idle, max connection duration, circuit breakers, and HTTP/2 GOAWAY; read the **effective** config for your listener/cluster/route.
- **HAProxy:** timeout configs distinguish client/server/connect and HTTP keepalive; termination states, backend/server fields, and log timers help classify failures. Exact parameter meaning varies by TCP/HTTP mode and version.

Never copy an option name from one product to another without checking version and mode. This lesson uses **behavior-based classification**, without assuming vendor defaults.

## 12. Reproduction Experiments: You Must Keep the Same Connection Pool

### 12.1. Two Separate curl Commands Do Not Test Socket Reuse

```bash
curl -v https://api.example.com/health
# wait 70 seconds
curl -v https://api.example.com/health
```

Two ordinary `curl` processes **do not share a TCP pool**. Even if both succeed, you cannot rule out stale client/proxy sockets. Likewise, a **proxy upstream pool** fault can still reproduce even if the client opens fresh TCP each time, because the proxy's pool is **independent**.

### 12.2. Two URLs in One curl Process Test Immediate Reuse

```bash
# Within a single curl process, frontend connection reuse can occur.
curl --http1.1 -v \
  https://api.example.com/health \
  https://api.example.com/status
```

Verbose logs may show frontend connection reuse depending on curl version and server response; yet two back-to-back calls **do not test a 60-second idle threshold**. Moreover, **frontend** reuse does not prove the proxy reused **upstream**. Collect proxy→backend logs/captures.

### 12.3. Node.js Example Testing Client-Side Keepalive in a Lab

The illustrative snippet below issues sequential GETs via a single `https.Agent`, waiting specific intervals between requests. **This is an example for learners to run against authorized endpoints; workers do not execute code.**

```javascript
const https = require('https');

const agent = new https.Agent({
  keepAlive: true,
  maxSockets: 1,
  maxFreeSockets: 1
});
const url = 'https://api.example.com/health';

const delay = ms => new Promise(resolve => setTimeout(resolve, ms));

function getOnce() {
  return new Promise(resolve => {
    const started = Date.now();
    const req = https.get(url, { agent, timeout: 8000 }, res => {
      const localPort = req.socket && req.socket.localPort;
      res.resume(); // Drain body so socket can return to pool.
      res.on('end', () => resolve({
        httpStatus: res.statusCode,
        reusedSocket: req.reusedSocket,
        localPort,
        elapsedMs: Date.now() - started
      }));
      res.on('error', error => resolve({ error: error.code || error.message }));
    });
    req.on('timeout', () => req.destroy(new Error('client timeout')));
    req.on('error', error => resolve({
      error: error.code || error.message,
      reusedSocket: req.reusedSocket,
      elapsedMs: Date.now() - started
    }));
  });
}

(async () => {
  for (const idleMs of [0, 5000, 30000, 55000, 70000]) {
    if (idleMs > 0) await delay(idleMs);
    const result = await getOnce();
    console.log({ idleMs, at: new Date().toISOString(), ...result });
  }
})().catch(console.error).finally(() => agent.destroy());
```

**Correct interpretation:**

- `req.reusedSocket` shows whether Node considers the socket reused; it does not replace packet capture for stream identification.
- `localPort` helps correlate sockets, though ports can be reused later; also verify SYN/TCP sequence numbers.
- If the server sends FIN and the agent drops the socket cleanly, it may open a fresh TCP connection with **zero errors** after idle. That is normal behavior.
- If the socket went stale due to a middlebox silently purging state, the failure may be a timeout/retransmission or reset.
- `idleMs` in the example is the **wait before the next call**, not measured from the last packet timestamp in the real flow.
- Behavior depends on Node version, Agent options, HTTP version, TLS, and pool policy. If Node itself retires sockets early, the test will not prove an upstream pool bug.
- Use read-only endpoints and cap QPS; **never auto-retry mutating POSTs**.

### 12.4. Testing Both Sides of a Reverse Proxy

To test stale **upstream** sockets, use a client emitting requests at controlled intervals while:

1. Recording client request/trace IDs.
2. On the proxy, enabling/collecting approved log fields for upstream connection ID, backend, reuse/connection creation, and errors.
3. Capturing packets on the proxy→backend leg from **before request #1**, across idle, through request #2.
4. Verifying whether request #2 reused **the same TCP B** or sent a fresh SYN.
5. Comparing against **the proxy actively opening a new upstream connection** where permitted in a lab, without editing production config prematurely.
6. Repeating across multiple intervals (e.g., 5, 30, 55, 65, 90 seconds) and multiple attempts per level.
7. Recording **p50/p95/p99 latency, HTTP status, packet loss, retries, and backend instance**, not a single success.

If proxy auto-retries mask errors so the client sees 200, **upstream failures can stay hidden**. Per-attempt logs are required to detect stale connections despite low user-facing error rates.

### 12.5. Checking Thresholds via Hypothesis-Discriminating Tests

Suppose we observe:

```text
Idle 5s   : 0/20 errors, reuse=yes
Idle 30s  : 0/20 errors, reuse=yes
Idle 55s  : 0/20 errors, reuse=yes
Idle 65s  : 12/20 errors, reuse=yes
Idle 90s  : 14/20 errors, reuse=yes
Fresh TCP : 0/20 errors, reuse=no
```

Hypothetical data strongly suggests a ~60s timer affecting **reused connections**. Yet logs/captures are still needed to distinguish:

- LB/NAT flow state expiry.
- Server keepalive FIN missed or mishandled by proxy.
- Connection max-age or draining coinciding with that window.
- Proxy upstream pool keeping a stale socket due to a race.
- App background jobs/heartbeats giving connections uneven true idle ages.

## 13. Classifying Failures from Post-Idle Packet Traces

### 13.1. Pattern A: FIN Before Request and Proxy Opens New TCP

```text
09:00:00  TCP B: HTTP 200 complete
09:01:00  TCP B: backend -> proxy FIN,ACK
09:01:00  TCP B: proxy -> backend ACK
09:01:05  Proxy -> backend SYN (new TCP B2)
09:01:05  TCP B2: SYN,ACK, ACK
09:01:06  HTTP response 200
```

**Conclusion:** Backend closed the idle connection cleanly; proxy did not reuse it on the next request. No evidence of stale reuse causing errors in this run. If users still hit errors, inspect another connection or layer.

### 13.2. Pattern B: Post-Idle Request on Old Stream Hits RST

```text
09:00:00  TCP B: HTTP 200 complete
09:01:05  TCP B: proxy -> backend application bytes
09:01:05  TCP B: proxy <- RST (source IP appears backend)
09:01:05  Proxy -> client HTTP 502
09:01:06  New TCP B2 -> backend; request returns HTTP 200
```

**Conclusion:** Evidence shows the request reusing old TCP B received a reset, while a fresh connection succeeded. Not yet proven whether **backend or middlebox** emitted RST; check backend-side capture, firewall/NAT session logs, and proxy behavior.

### 13.3. Pattern C: Silent Drop, Retransmissions, Proxy Timeout

```text
09:00:00  TCP B: HTTP 200 complete
09:01:06  TCP B: proxy -> backend application bytes
09:01:07  TCP B: retransmission
09:01:09  TCP B: retransmission
09:01:16  Proxy -> client HTTP 504
```

**Conclusion:** Data on old connection B **was not ACKed in time** at the proxy, potentially due to middlebox silent drop, route/return-path error, packet loss, or unresponsive backend. Do not label "idle timeout" without timing and session state evidence.

### 13.4. Pattern D: Fresh SYN Fails

```text
09:01:05  Proxy -> backend SYN
09:01:06  SYN retransmission
09:01:08  SYN retransmission
09:01:10  Proxy reports upstream connect timeout
```

**Conclusion:** This attempt is not **reusing old TCP B** because the proxy opened a new connection. Check route/firewall/listener/LB health/return path, which can also coincide with failover or backend draining.

### 13.5. Pattern E: Upstream TLS Failure on New Connection

```text
TCP B2: SYN -> SYN,ACK -> ACK
TLS B2: ClientHello -> TLS alert / handshake timeout
Proxy -> client HTTP 502
```

**Conclusion:** Fresh TCP connected, and failure occurred in TLS B2 or handshake packet delivery—not a stale HTTP/1.1 upstream socket. Inspect SNI, cert/trust, mTLS, TLS version/cipher, packet loss, and proxy TLS config.

## 14. Remediation Approaches and Trade-Offs to Weigh

Do not change keepalive thresholds merely because two numbers differ. Choice depends on **confirmed root cause**, load profile, and architecture.

### 14.1. Retire Pooled Sockets Earlier Than Lowest Effective Timer

If proven that LB/NAT drops flows at 60s while the proxy reuses at 70s, one option is **evicting upstream idle connections before 60s with a safety margin**, so subsequent requests open fresh TCP instead of hitting stale flows.

Verify:

- Which packet resets the LB/NAT timer?
- Are TCP keepalives/heartbeats resetting timers?
- Does the proxy run multiple workers with separate pools?
- Does the backend enforce different max-age/request-count or drain policies?
- Are you editing **upstream idle pool** rather than mistakenly editing **request/read timeout**?

Shortening pool lifetime can increase **TCP SYN rate, TLS handshakes, CPU, file descriptors, NAT entries, `TIME_WAIT`, and ephemeral port exhaustion risk**. Measure before and after.

### 14.2. Synchronize Proxy and Backend Lifecycles

If the backend sends FIN before proxy eviction, proper FIN handling by the proxy is normally benign. When FIN races cause failures, inspect:

- Proxy/client library version and socket-close handling.
- Whether stale-connection validation occurs on pool checkout.
- Whether backend and proxy keepalive request/age limits align.
- Whether connection draining runs properly during deploys/failover.

A sound fix **prevents the proxy from dispatching new requests onto draining/closed connections**, rather than forcing every tier to hold sockets forever.

### 14.3. TCP Keepalive, HTTP/2 PING, and Heartbeats

If middleboxes refresh state on traffic and the system requires long-lived connections, consider TCP keepalive or heartbeats **on the exact socket/connection**. Caveats:

- Kernel defaults may be much longer than LB idle timers.
- Not every socket enables `SO_KEEPALIVE`.
- An LB/firewall may not treat keepalive probes as refreshing HTTP idle timeouts.
- Overly frequent HTTP/2 PINGs can be rejected by peers per policy.
- Heartbeats add QPS/load and do not represent business readiness.

Use only when **path and policy permit**, with verifying metrics.

### 14.4. Retries Are a Conditional Mitigation

A proxy can automatically retry on upstream reset before receiving a response. Yet **never treat retries as universally safe**:

- For GET/read-only requests, bounded retries are generally more acceptable if system policy allows.
- For POST/PUT or mutating RPCs, a timeout does not prove the backend failed to receive or commit. Require idempotency keys, transaction IDs, deduplication, or semantic retry policy.
- If the proxy already forwarded the request body without knowing how far the backend processed, retrying risks **double execution**.
- For streaming/WebSocket/bidi gRPC, some messages may already have crossed; retrying the whole stream may make no sense and duplicate effects.

Log **attempt IDs**, upstream address per attempt, and final business outcome to evaluate.

### 14.5. Increasing Timeouts Is Not Free

Raising idle timeouts across proxy/LB/backend holds more file descriptors, connection states, memory, and NAT entries—costly under high load. Raising read timeouts can mask slow apps and lengthen user latency. Lowering timeouts too aggressively causes connection churn and high TCP/TLS overhead. Base design on **SLOs, traffic profile, capacity, and draining mechanics**, not a single universal "best value".

## 15. Standard Diagnostic Workflow

### Step 1 — Pin Down One Concrete Symptom

State e.g. "first request after 60–90s idle occasionally returns 502; immediate retry succeeds", including client, URL/method, HTTP version, request ID, actual idle interval, and failure rate. Never just say "network is slow".

### Step 2 — Diagram Each Connection and Termination Point

Identify downstream TCP/TLS A, upstream TCP/TLS B, intermediate LBs/firewalls/NATs on each leg, and backends. If forward proxies, service mesh sidecars, ingress, or mTLS exist, mark each new connection. Never treat a route from a laptop as proxy→backend.

### Step 3 — Collect Effective Timeouts and Lifecycles

Record client pool eviction, proxy downstream/upstream idle, backend keepalive, LB/NAT state expiry, max-age, max requests, drain grace period, and request/read deadlines. Include **units**, timer reset conditions, and config sources; leave blank if unknown.

### Step 4 — Confirm Whether Requests Actually Reused Sockets

Collect proxy connection IDs/reused flags, `ss`, and PCAPs. Check whether post-idle requests went on the same TCP stream B or sent a new SYN. **Only with proof of reuse** should stale pooled connections be prioritized for that attempt.

### Step 5 — Find FIN/RST/Drops Within the Exact Idle Window

Capture from before the first request until after the failing request. Identify last packet, FIN/RST, direction, retransmissions, connection state, and ACKs. Inspect both ends and NAT mappings if needed to isolate the failing hop.

### Step 6 — Compare with Fresh Connections and Other Backends

From the same client/source/network, matching IP/backend/HTTP version/TLS profile where possible, compare fresh TCP and varied idle gaps. If failures affect only backend A, check A's policies/timeouts; if across all backends, check LB/proxy/egress.

### Step 7 — Check HTTP/gRPC and Business Outcome

Did the client receive HTTP 502/503/504? What is final `grpc-status`, and were there HTTP/2 stream resets/GOAWAY? Did the backend receive or commit the request? Separate transport, protocol, and domain outcomes.

### Step 8 — Form a Falsifiable Hypothesis

Example: "LB purges flow B at 60s; proxy pool retains B for 120s; after 65s, packets on stream B are dropped, while fresh TCP B2 succeeds." **Testable prediction:** LB session logs show expiry, backend captures show no packets on the old flow, and lowering pool idle below 60s in a lab switches subsequent requests to fresh SYNs and eliminates errors.

### Step 9 — Test a Single Variable Change in Lab/Canary

Apply one owner-approved change; record baseline, rollback, and monitoring metrics. Never change backend keepalive, proxy timeouts, and firewall policies simultaneously, or you lose root-cause attribution.

### Step 10 — Re-Measure Both Benefits and Side Effects

Measure first-request-after-idle error rate, reused/fresh connections, SYN/TLS handshake rate, p95/p99 latency, proxy CPU/memory/FDs, NAT table usage, `TIME_WAIT`, gRPC stream errors, and duplicate operations. A fix that eliminates 502s yet triggers port exhaustion is incomplete.

## 16. Six Practice Scenarios

### Scenario A — Backend FINs Earlier Than Proxy Upstream Idle Timeout

**Hypothetical data:**

```text
Proxy upstream pool: 120s
Backend keepalive:    60s
Attempt 1: HTTP 200
After 60s: backend sends FIN, proxy ACKs and drops connection
After 70s: proxy opens new TCP, HTTP 200
```

**Question:** Can we conclude the two mismatched timeouts caused a bug?

**Analysis:** Not yet. Although thresholds differ, the proxy received FIN and handled closure properly. Zero errors occurred in this run. A "backend idle close" log **can be expected behavior**, not an incident. If another request fails right during a FIN race, capture that exact request and TCP stream.

### Scenario B — LB Silent Expiry Causes First Failure After Idle

**Hypothetical data:** LB state expiry 60s, proxy upstream pool 120s; request after 65s reuses B and data retransmits. Backend capture sees no new packets; request on fresh TCP B2 succeeds.

**Method:** compare pre/post-NAT 5-tuples, last packet timestamps, LB state logs, proxy/endpoint captures, and test 55/65/90s gaps. If LB logs confirm expiry and old packets dropped, the cause is evidenced. Consider retiring upstream pool connections before LB expiry with a safety margin; re-verify QPS and reconnect cost.

### Scenario C — Only One Backend Replica Causes HTTP 502

**Symptom:** Gateway has three upstream replicas; 502s cluster when selecting `10.30.0.25` after idle, while the other two backends remain stable.

**Hypothesis:** One replica has different keepalive/drain/lifecycle config or health mismatch.

**Tests:**

1. Log request ID and actual selected backend IP per call.
2. Compare keepalive/max connection age/request limits and server version of replica A against the others (via system owner).
3. Capture TCP proxy↔A, looking for FIN/RST and new requests on old sockets.
4. Test fresh connections vs reuse with the same idle gap against A.
5. If tied to rolling deploys, correlate pod termination/health/drain events.

**Conclusion:** Blame replica A only once data ties connections to A's state; do not alter global DNS/LB from coarse aggregate stats.

### Scenario D — HTTP/2 GOAWAY During Backend Deploy

**Symptom:** gRPC clients intermittently receive `UNAVAILABLE` during backend rolling restarts; proxy logs `GOAWAY` and stream resets. TCP sockets may persist briefly during transition.

**Analysis:** GOAWAY can be part of graceful connection draining; inspect last stream ID, already-started requests/streams, deadlines, and retry policy. Never automatically call it "TCP idle timeout" merely because connections retired. Verify readiness, drain grace, proxy cluster updates, streaming semantics, and business results.

**Remediation:** ensure orchestration/proxy/backend coordinate draining properly; retry **only eligible safe RPCs**, never blindly replaying side-effecting streams.

### Scenario E — Downstream Socket Stale, Upstream Backend Healthy

**Symptom:** Client HTTP/1.1 connection pool keeps TCP A long-term; proxy downstream idle timeout is shorter. Backend and proxy upstream respond cleanly whenever requests hit the proxy over fresh connections.

**Analysis:** The fault is on **client→proxy connection A**, not upstream B. Inspect FIN/RST on A, client pool eviction, and post-idle requests; proxy logs may **have no request entry** for the failing call if packets were dropped/reset before HTTP parsing. A request over fresh TCP A succeeding is a vital control.

**Remediation:** tune client pool socket lifecycle or downstream keepalive per evidence; do not edit backend keepalive just because it shares the word "keepalive".

### Scenario F — POST Retried After Timeout and Executed Twice

**Symptom:** Proxy tries sending an order-creation POST on an old upstream socket; client times out, proxy or client retries on fresh TCP, and the backend records two transactions.

**Analysis:** On the first try, the request may have reached the backend even though the response was lost. Missing HTTP response **does not prove the server failed to commit**. Correlate connection/request/attempt IDs, DB transaction IDs, and backend logs, then implement proper idempotency keys/deduplication.

**Remediation:** address both stale connection lifecycles and semantic retry controls; never put infinite retries on 502/504 or gRPC `UNAVAILABLE`.

## 17. Incident Checklist and Report Template

### 17.1. Evidence Checklist

| Question | Information Source |
| --- | --- |
| Does only the first request after idle fail? | Client logs with idle durations, sample counts, per-attempt statuses |
| Is the failure downstream or upstream? | TCP A / TCP B diagram, proxy access/error logs |
| Was TCP B reused or opened fresh? | Connection ID, `reused` flag, SYN and TCP stream in PCAP |
| Who closed the connection? | FIN/RST, two-sided captures, LB/backend logs |
| Was there silent expiry? | Retransmissions/no ACK, middlebox session expiry, NAT table |
| From when is the timer counted? | Effective config + timestamp of last packet or last request |
| Which HTTP/gRPC status was returned? | Client status, proxy upstream status, gRPC trailers |
| Did the backend process/commit? | Request ID, backend trace, transaction/audit log |
| Were auto-retries triggered? | Attempt IDs, selected backends, client/proxy retry policy |
| Did the fix raise reconnect cost? | TCP SYN/TLS rate, CPU, FDs, `TIME_WAIT`, latency |

### 17.2. Pre-Filled Report Template with Hypothetical Numbers

```text
Incident            : HTTP 502 on first request after ~60s idle via reverse proxy
Time                : 2026-12-08 09:00–09:20 ICT (UTC+07:00)
Source              : Orders client app, IP/namespace stored in ticket
Frontend            : api.example.com -> 203.0.113.20:443
Downstream          : Client -> proxy, TCP/TLS A, HTTP/1.1
Upstream            : Proxy -> 10.30.0.25:8080, TCP B, HTTP/1.1
Idle samples        : 5s 0/20; 30s 0/20; 55s 0/20;
                      65s 12/20; 90s 14/20 errors
Fresh TCP control   : 0/20 errors
Proxy log           : 502, upstream reset before response headers
Proxy capture       : post-idle request on old TCP B, received RST
Backend capture     : Not yet collected
LB/NAT logs         : Not yet collected — cannot confirm RST sender yet
Recorded timers     : Proxy pool 120s; backend 90s; LB unverified
Hypothesis          : Stale upstream flow reused after idle
Unverified          : Whether backend or middlebox emitted reset; hidden retries
Next tests          : Backend capture and LB session expiry correlation;
                      test proxy idle eviction in lab/canary
Remediation scope   : Specific upstream cluster and affected clients
Post-fix metrics    : 502/504 by idle bucket, SYN/TLS rate, CPU/FD,
                      p95 latency, retries, and duplicate business ops
```

**Confidence level:** The figures strongly suggest reuse of stale TCP B, yet **cannot name the LB as the culprit** without backend captures/logs. Do not alter unrelated timers or disable TLS verification just to make errors vanish.

Logs and PCAPs may contain internal addresses, `Authorization`, cookies, sensitive hostnames, and session info. Capture minimally for exact duration/target, redact data, and store under granted permissions.

## 18. Common Mistakes

- **Seeing 502 and concluding the backend is "down".** Read upstream error reasons and connection state.
- **Treating TCP keepalive and HTTP keepalive as one.** They operate at different layers and are enabled differently.
- **Assuming unequal proxy/backend timeouts automatically cause errors.** If FIN is handled cleanly, no failure need occur.
- **Failing to separate connections A and B.** Client→proxy TLS OK does not guarantee proxy→backend TCP/TLS OK.
- **Testing only two independent `curl` commands.** Does not prove client socket reuse; proxy upstream reuse is separate too.
- **Treating `ESTABLISHED` as proof the network path works.** Middleboxes can purge state silently.
- **Ignoring packets during idle.** FIN/RST before the request distinguishes closed sockets from silent drops.
- **Using RST source IP alone to blame a device.** NAT/LB/middleboxes can emit resets; capture both sides.
- **Confusing read timeout with idle timeout.** An active request awaiting a response differs from a socket sitting idle between requests.
- **Capturing only client TCP 443 when the fault is on upstream 8080.** Capture the right connection/hop.
- **Using HTTP/2 PING to keep an HTTP/1.1 upstream socket alive.** PING runs only on the HTTP/2 connection where it is sent.
- **Mistaking GOAWAY for a routing failure.** It may be graceful draining; check stream state and deploy timestamps.
- **Conflating request ID with attempt ID.** One request can retry across multiple backends.
- **Auto-retrying non-idempotent POSTs.** Timeout does not prove no commit occurred.
- **Maxing out idle timeouts everywhere.** Increases FDs, NAT state, memory, and port pressure.
- **Measuring only error rate without reconnect rate.** Fixes can spike CPU/TLS handshakes.
- **Changing multiple timers at once.** Loses attribution of which change worked.
- **Ignoring upstream TLS.** Fresh TCP hitting cert/mTLS failures differs from stale TCP sockets.

## 19. Self-Assessment Exercises

### Exercise 1 — Do Mismatched Timeouts Necessarily Cause Errors?

Proxy pool holds 120s; backend proactively sends FIN after 60s; proxy receives FIN and drops the socket immediately. After 70s, the next request opens fresh TCP and returns 200. Is there a keepalive mismatch failure?

**Answer:** No evidence of failure in this run. The two timers differ yet the proxy handled FIN properly, so the old socket was not reused. Investigate stale connections only when subsequent requests actually reuse closed/expired sockets or a race is proven.

### Exercise 2 — Silent Drop Signs

After 65s idle, proxy sends data over old TCP B, retransmits several times, and sees no ACK/RST/FIN. Backend capture sees no new packets, while fresh TCP on the same path works. Priority hypothesis?

**Answer:** A middlebox such as an LB/firewall/NAT may have expired state or hit a path fault affecting only the old flow. Check session logs, pre/post-NAT 5-tuples, two-sided captures, and route state; do not assume backend closure without FIN/RST.

### Exercise 3 — Upstream or Downstream HTTP 502?

Client gets HTTP 502 after frontend TLS handshake succeeds. Proxy logs "upstream connection reset before response headers". Conclusion?

**Answer:** Downstream worked well enough for the client to receive 502; focus on proxy→backend. Not yet known whether backend, LB, or middlebox sent the reset, nor proven idle-related without evidence of connection reuse and timing.

### Exercise 4 — Fresh TCP Hits Connect Timeout

Proxy sends a fresh SYN to the backend yet receives no SYN-ACK. Can this be called "reusing a closed socket"?

**Answer:** No. The proxy is opening a new connection; inspect routing, firewalls, LB backend health, listener, and return path. A system can suffer both idle issues and connect timeouts, yet classify each attempt individually.

### Exercise 5 — Two curl Commands Succeed

Two `curl` commands run from a shell 90 seconds apart both return 200. Has this ruled out stale client pools and proxy upstream pools?

**Answer:** No. Two separate processes share no client TCP pool; the proxy might reuse or open fresh upstream connections differently. You need a single-process client and **upstream TCP B** logs/PCAPs to test the hypothesis.

### Exercise 6 — HTTP/2 PING and Upstream HTTP/1.1

Client uses HTTP/2 and sends frequent PINGs to ingress. Ingress terminates HTTP/2 and speaks HTTP/1.1 to backend. Do PINGs keep the backend upstream socket from going idle?

**Answer:** No. PING stays on the client→ingress HTTP/2 connection; the proxy does not turn PING into HTTP requests or TCP keepalives on HTTP/1.1 upstream. The backend pool has its own timer.

### Exercise 7 — GOAWAY During New Deploy

During a rolling deployment, proxy receives GOAWAY and several streaming RPCs fail. Is this NAT idle timeout?

**Answer:** Unlikely. GOAWAY usually relates to HTTP/2 lifecycle/draining. Inspect deploy timestamps, last stream ID, GOAWAY reason, drain grace, streaming requests, deadlines, and retry policy. Do not apply an idle hypothesis without evidence.

### Exercise 8 — Estimating Timer and Verifying

Observed 0/20 errors at 55s idle, 12/20 at 65s, 14/20 at 90s, fresh TCP 0/20. What should you do before lowering pool idle to 50s?

**Answer:** Capture timestamp of last packet/FIN/RST on upstream B, confirm failing requests **reused** old sockets, check LB/NAT session expiry and backend timeout; test one change in lab/canary across the same idle intervals and measure reconnect overhead before rollout.

### Exercise 9 — Retrying POST Causes Duplicates

Client POST creating an order hits a timeout via proxy, retries, and the backend records two orders. Can timeout be used to prove the first request failed?

**Answer:** No. The backend may have committed while the response was lost. Inspect attempt IDs, transaction IDs, idempotency keys, or deduplication; retry only per API semantics and verify final business state.

### Exercise 10 — Separating Read Timeout from Idle Timeout

Proxy receives and forwards a request to the backend; backend processes for 90s without sending response headers. Proxy has a 30s read timeout and returns 504. The socket had not previously sat idle. Is this stale keepalive?

**Answer:** Insufficient evidence. This is a **timeout waiting for an upstream response** on an active request; inspect backend latency, request deadline, and dependencies. Do not adjust upstream pool idle eviction to fix an overly slow backend operation.

---

**Key takeaway:** To diagnose **mismatched keepalives or reuse of closed connections** in proxying/load balancing, answer in order: **(1) did the request use TCP connection A or B, (2) was the upstream socket actually reused, (3) during idle was there FIN/RST or middlebox state expiry, (4) did the first packet post-idle get ACK/response or retransmissions, (5) what status/retry did the proxy emit and did the backend process it, and (6) which timer adjustment resolves the error without causing connection churn or unsafe retries?** Only with this chain of evidence should configuration change, rather than guessing from one HTTP 502 or two differing timeout values.
