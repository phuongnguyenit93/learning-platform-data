# Separating DNS, TCP, TLS, First-Byte Wait, and Content Download Time

## 1. HTTP Takes 2 Seconds: Is It Really the Network?

A user reports that a request to `https://api.example.test/orders` takes nearly 2 seconds. One engineer runs `ping`, sees an RTT of only 12 ms, and concludes “the backend is slow.” Another sees DNS taking 200 ms to respond and concludes “DNS is the cause.” Both conclusions lack sufficient evidence: **the completion time of an HTTP(S) request consists of multiple phases, which may be independent or overlapping**.

In the **NETWORK_TROUBLESHOOTING** module, the goal is to diagnose from symptoms and scope down to DNS, IP/routing, TCP, TLS, HTTP, and gRPC based on measurements, logs, and packet captures rather than changing configurations by guesswork. This lesson in the **HTTP and gRPC** chapter focuses on six questions:

1. How long did **DNS** take to resolve the hostname into an address?
2. How long did **TCP** take to establish a new connection to the right endpoint?
3. How long did **TLS** take to complete the handshake and security negotiation?
4. When was the client **ready to send the request** after preparation steps?
5. How long did the client **wait for the first response byte** afterward—due to the network, proxy, or server?
6. Once the first byte arrived, how long did **the rest of the content** take to finish downloading?

### Learning Objectives

After this lesson, you can read curl’s `time_namelookup`, `time_connect`, `time_appconnect`, `time_pretransfer`, `time_starttransfer`, and `time_total` milestones; calculate per-interval durations; explain TTFB, throughput, and the differences between HTTP/2, HTTP/3, and unary/streaming gRPC; choose discriminating tests; and write a handoff-ready report.

> **Convention:** The names `api.example.test`, `grpc.example.test` and IPs in `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are illustrative only. Replace them with systems you are authorized to test. Choose read-only GET/health checks that do not mutate data where appropriate, and do not generate excessive test load on production.

## 2. Timeline of a New HTTPS/TCP Transfer

An HTTPS request over a **new TCP connection, with no redirects and no complex proxy** typically goes through these steps:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant R as DNS resolver
    participant E as HTTPS endpoint
    participant B as Backend
    C->>R: DNS A/AAAA (if needed)
    R-->>C: IP address
    C->>E: TCP SYN
    E-->>C: TCP SYN-ACK
    C->>E: TCP ACK
    C->>E: TLS ClientHello
    E-->>C: TLS handshake
    C->>E: TLS finished
    C->>E: HTTP request headers/body
    E->>B: Process or access dependency
    B-->>E: Result
    E-->>C: First response byte
    E-->>C: Remaining response bytes
~~~

**Important:** curl primarily provides **cumulative timestamps measured from the start of the transfer**, not six separate per-phase durations. To isolate each phase, you must take the **difference between two consecutive milestones**.

### 2.1. The Six Cumulative Milestones and Their Meaning

| curl milestone | What does it measure from and to? | Notes |
| --- | --- | --- |
| `time_namelookup` | From the start until name resolution completes | May use cache, DNS/hosts, or library-specific DNS |
| `time_connect` | From the start until the connection is established at the connection layer | For new HTTPS/TCP, close to TCP connect; for proxy/QUIC it must be interpreted differently |
| `time_appconnect` | From the start until TLS/SSL or related security protocol handshake completes | Does not equal standalone TLS time; may be 0 when not applicable/reused |
| `time_pretransfer` | From the start until the client is ready to begin data transfer | May include post-TLS preparation; not a network layer on its own |
| `time_starttransfer` | From the start until just before the first response byte is received | Close to **cumulative TTFB**, including DNS/connect/TLS |
| `time_total` | From the start until the transfer finishes according to the tool | Includes downloaded content and related operations |

All `time_*` fields are in **seconds** and are usually decimal numbers. `0.200` means 200 ms. Never add these fields directly together, as that double-counts elapsed time.

### 2.2. Per-Phase Calculation Formulas

For **a new HTTPS/TCP connection with valid milestones**, denote:

- `D` = `time_namelookup`
- `C` = `time_connect`
- `S` = `time_appconnect`
- `P` = `time_pretransfer`
- `F` = `time_starttransfer`
- `T` = `time_total`

The estimated intervals are:

\[
\begin{aligned}
\mathrm{DNS} &= D,\\
\mathrm{TCP} &= C-D,\\
\mathrm{TLS} &= S-C,\\
\mathrm{Prep} &= P-S,\\
\mathrm{WaitFirst} &= F-P,\\
\mathrm{AfterFirst} &\approx T-F.
\end{aligned}
\]

**Prep** may include protocol/tunnel/transfer setup. **WaitFirst** is not “server CPU processing time”: it includes request upload time, outbound request transit, proxy queuing, waiting for the backend, and the return of the response packet. **AfterFirst** is not necessarily just wire download: it also includes server pacing, streaming, buffering, client I/O, or flow control.

### 2.3. Complete Calculation Example

Suppose curl outputs the following for a new HTTPS/TCP GET:

~~~text
time_namelookup     = 0.018 s
time_connect        = 0.063 s
time_appconnect     = 0.142 s
time_pretransfer    = 0.151 s
time_starttransfer  = 0.591 s
time_total          = 0.958 s
~~~

| Phase | Subtraction | Result |
| --- | --- | ---: |
| DNS | `0.018` | **18 ms** |
| TCP | `0.063 - 0.018` | **45 ms** |
| TLS | `0.142 - 0.063` | **79 ms** |
| Prep | `0.151 - 0.142` | **9 ms** |
| Wait for first byte after ready | `0.591 - 0.151` | **440 ms** |
| First byte to completion | `0.958 - 0.591` | **367 ms** |
| **Total** | `18 + 45 + 79 + 9 + 440 + 367` | **958 ms** |

~~~mermaid
flowchart LR
    A["Start: 0 ms"] --> B["DNS: 18"]
    B --> C["TCP: 63"]
    C --> D["TLS: 142"]
    D --> E["Ready: 151"]
    E --> F["First byte: 591"]
    F --> G["Complete: 958"]
~~~

Arrow lengths are not to scale. The numbers show that **waiting for the first byte (440 ms)** and **the post-first-byte phase (367 ms)** account for the majority; investigating the 18 ms DNS phase first would be inefficient unless other symptoms point there.

## 3. Using curl to Capture the Right Measurements

### 3.1. Linux/macOS: Single GET Without Following Redirects

~~~bash
curl --noproxy '*' --connect-timeout 5 --max-time 20 \
  -sS -o /dev/null \
  -w 'remote=%{remote_ip} status=%{response_code} http=%{http_version}\nDNS=%{time_namelookup}s TCP_end=%{time_connect}s TLS_end=%{time_appconnect}s Ready=%{time_pretransfer}s First=%{time_starttransfer}s Total=%{time_total}s\nbytes=%{size_download} speed=%{speed_download}B/s redirects=%{num_redirects}\n' \
  https://api.example.test/health
~~~

Explanation:

- `-sS` hides the progress meter while still showing errors; `-o /dev/null` discards **displaying** the response body, yet **still downloads** the body over the network.
- `-w` prints statistics after the transfer. Also record the exit code/stderr when a request fails, because status `000` can result from multiple errors.
- `--connect-timeout 5` limits the connection phase per curl’s semantics, **not just the SYN timeout alone**.
- `--max-time 20` bounds the entire test; if this timeout hits, later milestones may **never occur**.
- `--noproxy '*'` **intentionally bypasses the HTTP proxy**. When real traffic uses a proxy, you must also measure the proxied path; never treat a bypass test as representative of user experience.
- Omit `-L` in the baseline test: keep it to a single exchange so redirects are not mixed together.

`http_code` may be used instead of `response_code` across different curl builds; check `curl --version` if the tool does not recognize a field. Do not assume a `/health` endpoint exercises all application functionality.

### 3.2. Windows: Call curl.exe, Not the PowerShell Alias

You can run it on PowerShell as a **single line** without line-continuation characters:

~~~powershell
curl.exe --noproxy "*" --connect-timeout 5 --max-time 20 -sS -o NUL -w "remote=%{remote_ip} status=%{response_code} http=%{http_version} dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ready=%{time_pretransfer}s first=%{time_starttransfer}s total=%{time_total}s" https://api.example.test/health
~~~

`NUL` replaces `/dev/null`. On older Windows PowerShell versions, `curl` may be an alias for another cmdlet; `curl.exe` invokes the actual executable. Pay attention to `%{...}` percent syntax and quoting; in some shells or batch files, different escaping rules are required.

### 3.3. Recording a Trace to See Actual Connect/TLS/Status

~~~bash
curl --noproxy '*' --trace-time -v \
  --connect-timeout 5 --max-time 20 \
  -o /dev/null https://api.example.test/health
~~~

Verbose output can show the selected IP, TCP connection, TLS, ALPN, status, redirects, and headers. **Do not push full logs containing cookies, Authorization headers, or tokens into uncontrolled reports**; redact sensitive data before saving.

### 3.4. When a Connection Fails, Check Exit Status

| Symptom | What to check | Disallowed conclusion |
| --- | --- | --- |
| Could not resolve host | DNS client/resolver/hosts/cache/proxy | Do not assume the authoritative DNS server is broken |
| Connection refused | No matching listener or network/firewall actively rejecting | Not necessarily wrong DNS |
| Connection timed out | SYN/reply did not complete, ACL/route/NAT/drop | Cannot yet tell which hop caused the failure |
| TLS certificate/handshake error | SNI, trust, mTLS, TLS policy, network handshake | Do not call this an HTTP backend error |
| HTTP 503 | A component returned HTTP; check proxy/backend | Do not claim TCP failed to connect |
| `--max-time` expired | Later milestones do not exist or are incomplete | Do not assign 0 to phases that did not occur |

For `response_code=000` results, keep the **exit code, stderr, and timestamps**. Do not mix failed requests with successful ones in a single average latency without stating how it was computed.

## 4. DNS: When the First Phase Dominates Elapsed Time

### 4.1. time_namelookup Is Not Identical to dig Query Time

`time_namelookup` measures the time curl takes to obtain an address for the transfer. It is affected by the resolver/hosts/cache and A/AAAA selection according to the build and OS. `dig @server` measures **one specific DNS query** from `dig` itself, which may not follow the same path as curl.

Verification examples:

~~~bash
dig @192.0.2.53 api.example.test. A
dig @192.0.2.53 api.example.test. AAAA

# Linux with glibc/NSS
getent ahosts api.example.test

# Observe the actual URL and connected IP
curl --noproxy '*' -v -o /dev/null https://api.example.test/health
~~~

If curl reports 900 ms for DNS while `dig` reports only 8 ms, ask: are they using the same DNS server, FQDN, A/AAAA records, search suffix, and source? Is there a VPN, DNS-over-HTTPS, cache, timeout/retry, or IPv6? Do not change DNS immediately.

### 4.2. Cache and Multi-Address Domains

A transfer connecting to an IP literal may not require a DNS lookup. An application with a DNS cache or connection reuse also does not necessarily query DNS every time. **0 ms DNS does not mean the resolver is infinitely fast**.

CDN DNS often returns multiple A/AAAA records. When comparing two tests, record `remote_ip` and `http_version`: if run A goes to IPv4 edge 1 and run B goes to IPv6 edge 2, different TCP/TTFB times may result from **different endpoints** rather than DNS alone.

### 4.3. When Should DNS Be Prioritized?

A result such as:

~~~text
DNS 0.950 s
TCP alone 0.045 s
TLS alone 0.055 s
WaitFirst 0.070 s
AfterFirst 0.015 s
~~~

shows that DNS accounts for the majority. Prioritize investigating the actual resolver, cache miss/timeout, split VPN, and A/AAAA records. Do not start by increasing HTTP handler timeouts.

## 5. TCP Connect: Separating the Handshake from Later Phases

For HTTPS over new TCP, `time_connect - time_namelookup` estimates the connection setup interval after resolution. A typical TCP handshake:

~~~mermaid
sequenceDiagram
    participant C as TCP client
    participant S as TCP endpoint
    C->>S: SYN
    S-->>C: SYN,ACK
    C->>S: ACK
    Note over C,S: TCP connection established
~~~

If the TCP interval spikes, check:

1. Actual target: IP/IPv4 or IPv6 family, port, and source interface.
2. Did the SYN leave the client? Did the server/LB receive it? Did SYN-ACK return?
3. Firewall, NAT, VPN/route, port ACL, TCP listener/backlog, and ECMP.
4. TCP retransmissions, packet loss, and state at both ends.

A successful `ping` does not prove TCP/443 is healthy because ICMP and TCP may be subject to different policies, paths, or endpoints.

### 5.1. Example Where TCP Takes Most of the Time

~~~text
time_namelookup: 0.015 s
time_connect:    1.115 s
time_appconnect: 1.190 s
time_starttransfer: 1.250 s
~~~

TCP alone is **1.100 s**, and TLS alone is **75 ms**. Calling the entire 1.190 s “slow TLS” is wrong because cumulative TLS time includes TCP time. Capturing SYN/retries and checking firewall logs is more valuable than scaling up backend resources at this step.

### 5.2. The TCP Endpoint May Be a Proxy

Through an HTTP proxy or load balancer, the client may open a TCP connection to the **proxy/edge**, not the origin. With a CONNECT tunnel there is an extra tunnel setup step. When analyzing `time_connect`, identify the actual TCP peer via verbose trace, `remote_ip`, and termination architecture. Do not interpret this as “TCP to backend is 50 ms” when you only measured client → proxy.

## 6. TLS: Distinguishing Handshake, Validation, and Session Resumption

For **new** HTTPS/TCP, `time_appconnect - time_connect` approximates the TLS handshake portion. Cost depends on round trips, TLS version, session resumption, client/server crypto, certificate verification, mTLS, and packet loss conditions.

| Symptom | Evidence-based investigation direction |
| --- | --- |
| Fast TCP, slow TLS handshake | TLS endpoint, RTT, handshake packet loss, mTLS/chain verification |
| TCP connects, but TLS fails | SNI, hostname/certificate, trust store, ALPN, TLS policy |
| Second TLS connection is faster | Possibly session resumption or a different path/edge |
| `time_appconnect=0` | Handshake may not apply, was not performed, connection reused, or test failed; check trace |

**SNI** is the server name in the TLS mechanism, and **ALPN** negotiates h2/http1.1 when applicable. Measuring with an IP literal instead of a hostname can alter SNI, certificate selection, and virtual host; therefore, TLS comparisons must preserve the hostname and endpoint.

### 6.1. Do Not Treat 300 ms TLS as 300 ms of Server CPU

TLS time observed from the client includes packet round-trip time, scheduling, and potential middlebox inspection. To distinguish server load from packet loss/RTT, use TLS terminator traces, TLS handshake captures, backend metrics, and a comparison test from another source network in the same time window.

### 6.2. TLS Resumption and 0-RTT

Some TLS 1.3 connections can resume sessions; early data (0-RTT) conditions may exist for certain applications. Two connections do not necessarily perform the same handshake. When comparing “full TLS” vs. “warm TLS,” record session state and security settings; do not disable TLS resumption in production just to take a measurement.

## 7. Waiting for the First Byte: TTFB Is Not Server Processing Time

`time_starttransfer` is the milestone closest to **TTFB from the start of the curl transfer**, including DNS, TCP, TLS, and pre-response activities. A better quantity for examining latency **after the client is ready to send the request** is:

\[
T_{\mathrm{wait\ first}} =
\text{time_starttransfer} - \text{time_pretransfer}
\]

This value **still does not equal server CPU time**. It can include request upload, outbound network transit, proxy queuing, backend processing, DB, caching, buffering, and inbound network transit.

~~~mermaid
flowchart LR
    C["Client sends request"] --> U["Request upload / outbound path"]
    U --> P["Proxy / LB / cache / queue"]
    P --> A["Backend handler"]
    A --> D["Database / service"]
    D --> R["Response headers / first byte"]
    R --> C2["Client receives first byte"]
~~~

### 7.1. Comparing Client Timing Against Proxy and Backend Logs

Suppose:

~~~text
Client:
  ready=0.140 s
  first=1.340 s
  wait-first=1.200 s

Proxy, same request ID:
  upstream_header_time≈1.120 s

Backend trace, same request ID:
  db_wait≈0.900 s
~~~

This evidence makes **waiting on upstream/backend/DB** a strong hypothesis. Verify proxy and trace field definitions: `upstream_header_time` may include queuing/network differently depending on the platform. Do not add overlapping spans together.

### 7.2. The Server-Timing Header and Its Limits

An HTTP response may carry:

~~~http
HTTP/2 200
server-timing: app;dur=180, db;dur=75, cache;desc="MISS"
content-type: application/json
~~~

These `dur` numbers are self-reported by the component emitting the header and are not independently verified by the browser. Ask where each span starts/ends, whether `app` includes `db`, whether the header was written by the edge or the backend, and whether it corresponds to the exact request.

### 7.3. HTTP 503 Can Return Extremely Fast

If the edge returns 503 after 20 ms, a short TTFB **does not mean the application is healthy**. If HTTP 200 returns a wrong or incomplete body, good total timing does not prove business correctness either. Every measurement must include **response_code, request ID, endpoint, and payload expectation**.

## 8. Content Download: From First Byte to End of Transfer

For a finite response, compute:

\[
T_{\mathrm{after\ first}} \approx
\text{time_total} - \text{time_starttransfer}
\]

This interval can include server-emitted chunks over time, network transmission, TCP retransmissions, flow control, client data processing/disk writes, and some transfer overhead. **No subtraction alone proves “slow download due to the network.”**

### 8.1. Measuring Size and Speed

~~~bash
curl --noproxy '*' --max-time 30 -sS -o /dev/null \
  -w 'status=%{response_code} ip=%{remote_ip} bytes=%{size_download} speed=%{speed_download}B/s first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api.example.test/download-test
~~~

`size_download` and `speed_download` are libcurl-level statistics and **do not necessarily match actual bytes on the Ethernet/TLS wire**. Compression, HTTP/2 framing, headers, caching, chunking, and decoded content can alter these figures. When exact bandwidth analysis is needed, collect pcap/interface counters as authorized.

### 8.2. High Total Time Can Have Different Meanings

| Sample | Body bytes | First | Total | After first byte |
| --- | ---: | ---: | ---: | ---: |
| A | 1 KiB | 1.200 s | 1.220 s | **20 ms** |
| B | 80 MiB | 0.150 s | 5.650 s | **5.500 s** |
| C | 1 KiB | 0.080 s | 2.400 s | **2.320 s** |
| D | HTTP 304, 0 bytes | 0.040 s | 0.040 s | near 0 |

- **A:** slow before first byte; prioritize queue/proxy/backend.
- **B:** large body, requires comparing throughput/size; you cannot conclude a network fault from 5.5 s alone.
- **C:** very small body yet transfer drags after the first byte; check server streaming/pacing, buffering, flow control, client, and network.
- **D:** response has no body; do not compare it as a full file download.

### 8.3. Mechanisms That Prolong the Post-First-Byte Phase

- Server data generation speed; database cursor, object storage, stream producer;
- Link bandwidth, shaping, queue congestion, packet loss/TCP retransmissions;
- Receive window, HTTP/2 flow control, multiple streams sharing one connection;
- Proxy/CDN buffering and cache behavior;
- Client reading data too slowly, decompression, disk writes, or blocked callbacks.

To separate “server sending slowly” from “network transporting slowly,” compare **bytes over time** from server/edge/client and TCP metrics rather than relying solely on `time_total`.

### 8.4. Streaming Has No Fixed Total

SSE, HTTP streaming, and gRPC server-streaming can keep connections open for a long time. `time_total` only finishes when the stream completes or the client stops; a stream open for 30 minutes is not “30 minutes of latency.” Useful metrics are **time-to-headers, time-to-first-message, inter-message gap, time-to-completion if defined, messages/sec, and stalling**.

## 9. When Should the Six-Phase Model Not Be Applied Mechanically?

### 9.1. TCP/TLS Connection Reuse

Persistent HTTP connections can serve multiple requests. Subsequent requests do not need new DNS/TCP/TLS handshakes. Curl or an application maintaining a connection pool may report connect/TLS milestones as 0 or values incomparable to a cold test.

**Do not infer “TCP RTT is 0” from `time_connect=0` on a reused connection.** Record connection ID, warm/cold state, `num_connects` when supported by the tool, and pool logs, and run controlled comparisons.

### 9.2. HTTP/2 Multiplexing

Multiple request streams share a single TCP/TLS connection. A request may incur no new DNS/TCP/TLS handshake yet still wait on **stream limits, queuing, HTTP/2 flow control, or server scheduling**. A single curl run does not simulate a browser loading 40 resources concurrently.

### 9.3. Redirects

With `-L`, curl may follow multiple redirects across different hostnames. `time_total` reflects the transfer journey and may include multiple DNS/TCP/TLS phases. Do not treat an entire redirect chain as one simple request.

~~~bash
curl --noproxy '*' -L --max-redirs 5 -sS -o /dev/null \
  -w 'redirects=%{num_redirects} redirect_time=%{time_redirect}s final=%{url_effective} first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api.example.test/legacy
~~~

`time_redirect` is the time spent on redirect steps prior to the final transaction according to curl’s semantics. Measure **each hop/Location** when hunting a slow redirect instead of merely subtracting overall milestones.

### 9.4. Proxy/CDN/Load Balancer

The path may look like:

~~~text
Client -> Corporate proxy -> CDN edge -> Ingress -> Backend -> Database
~~~

The DNS/connect/TLS seen by curl may terminate at the **proxy or edge**, not the backend. The first response may come from CDN cache; a 502 code may be generated by a gateway itself. To compare direct vs. proxied paths, measure both while recording **source, destination, VIP, termination point, remote_ip, and request ID**.

### 9.5. HTTP/3/QUIC Has No TCP Handshake

HTTP/3 uses QUIC over UDP; **there is no TCP SYN/SYN-ACK/ACK**. Curl’s `time_connect`/`time_appconnect` milestones for h3 depend on the libcurl/QUIC backend, and `time_connect - time_namelookup` cannot be called “TCP connect.”

~~~bash
# Only available if curl is built with HTTP/3 support
curl --version
curl --http3-only --noproxy '*' --max-time 20 -sS -o /dev/null \
  -w 'proto=%{http_version} ip=%{remote_ip} ready=%{time_pretransfer}s first=%{time_starttransfer}s total=%{time_total}s\n' \
  https://api.example.test/health
~~~

If the tool lacks HTTP/3 support, that is a **tool limitation**, not proof that UDP is blocked. When comparing h3 against HTTP/2, record the IP/address family, edge, cache, backend, and actual negotiated protocol; use QUIC handshake/transport logs if you want to isolate the TLS/connection equivalent.

### 9.6. Caching, HTTP Compression, Request Body, and Timeouts

- Cache hits/304s typically transfer less data and have different timing than cache misses.
- Compressed responses have a different wire size than the decompressed document size.
- Large POST/uploads can lengthen the **pre-first-byte phase**; `WaitFirst` is not automatically backend time.
- `--max-time` or deadlines interrupting a stream make `time_total` the time until failure, not successful completion time.
- Application retries and backoff may sit **outside a single curl transfer** or inside app logic; measure individual attempts as well as total user-visible latency.

## 10. gRPC: Do Not Confuse HTTP/2 Status with RPC Outcome

gRPC commonly runs over HTTP/2, which may sit on TLS/TCP. However, a gRPC request also involves **channel resolution, LB/subchannel selection, HTTP/2 streams, metadata, serialized messages, application handlers, trailers, and deadlines**. A gRPC client does not necessarily pay TCP/TLS setup cost on every RPC once the channel is warm.

### 10.1. Unary RPC and grpc-status

A unary RPC sends one request message and typically receives one response message on success. gRPC errors can appear in trailers, for example:

~~~text
HTTP/2 :status = 200
content-type = application/grpc
grpc-status = 14
grpc-message = upstream unavailable
~~~

In this example, `:status=200` **does not mean the RPC succeeded**; `grpc-status=14` is gRPC status `UNAVAILABLE`. Log HTTP/2 status, grpc-status, deadline, and request/trace ID together. Some errors intercepted by infrastructure before gRPC framing may return a different HTTP status; interpret according to the client library.

### 10.2. Timeline of a Unary RPC

~~~mermaid
sequenceDiagram
    participant C as gRPC client
    participant P as L7 proxy
    participant S as gRPC service
    participant D as DB
    Note over C,S: Channel may already hold a TCP/TLS connection
    C->>P: Headers + request message
    P->>S: Forward
    S->>D: Query
    D-->>S: Data
    S-->>P: Headers + response message
    P-->>C: First metadata/message
    S-->>P: Trailers grpc-status
    P-->>C: Trailers, RPC completes
~~~

Isolate phases by evidence source:

| gRPC phase | Appropriate observation method |
| --- | --- |
| Resolver, endpoint selection | Client resolver/channel/LB logs |
| New TCP/TLS | Transport logs, pcap, connect spans |
| Client queuing/waiting for channel READY | Client instrumentation/interceptor |
| Request message upload | Message size, send timestamp, stream flow control |
| Server handler/dependency | Server interceptor, distributed tracing |
| Initial metadata and first message | Timestamps from client observer |
| Trailers/completion/deadline | `grpc-status`, completion callback, cancellation logs |

### 10.3. gRPC Streaming Must Measure First Message and Inter-Message Gaps

For server-streaming/bidirectional streaming:

- **Time to initial metadata/headers** is not necessarily time-to-first-message.
- The first message may be sent seconds later even if headers return early.
- Inter-message latency, stream rate, and completion reflect business expectations.
- Long-lived open streams may be **by design**, not a “download timeout.”

Some servers wait until data is available before sending headers; TTFB measurements must be interpreted per implementation. For gRPC, prefer client/server metrics tagged with request/stream ID rather than using an HTTP curl command to infer the first protobuf message.

### 10.4. Deadline, Retry, and Queuing

`DEADLINE_EXCEEDED` can occur even when TCP/TLS is healthy. A request can spend time waiting on a channel, retry/backoff, server queues, or dependencies. Record where the deadline is measured from, attempt count, wait time, and cancellation effects. Do not blindly raise deadlines to several minutes to mask an unexplained 1-second failure.

### 10.5. Using grpcurl Within Scope

If the system **allows server reflection** and implements the standard gRPC Health Checking Protocol:

~~~bash
grpcurl -vv -d '{"service": ""}' grpc.example.test:443 \
  grpc.health.v1.Health/Check
~~~

If reflection is disabled, you need the proper proto/protoset, credentials, and authorized tooling. `-vv` is helpful for inspecting RPC/metadata details, but **does not automatically provide a full DNS/TCP/TLS/first-message timeline**; interceptors/traces are needed for deep breakdown. Do not use `-plaintext` to probe a server designed to require TLS.

## 11. Phase-by-Phase Isolation Workflow

~~~mermaid
flowchart TD
    A["Record URL/RPC, source, target, timestamp, user outcome"] --> B["Normalize IP, VPN/proxy, protocol, cache, and connection state"]
    B --> C["Measure DNS/connect/TLS/pretransfer/first/total and status/size"]
    C --> D{"New HTTPS/TCP, single transfer, valid milestones?"}
    D -->|Yes| E["Subtract consecutive milestones"]
    D -->|No| F["Adjust for reuse, redirects, proxy, h2/h3, and gRPC"]
    E --> G{"Anomalous interval?"}
    F --> G
    G -->|DNS| H["Resolver/cache/A/AAAA/VPN"]
    G -->|TCP/TLS| I["Handshake, route/ACL, TLS logs, packet capture"]
    G -->|First-byte wait| J["Proxy queue, backend/dependency trace, upload"]
    G -->|Body/stream| K["Bytes, throughput, flow control, server pacing"]
    H --> L["Compare under same conditions and time window"]
    I --> L
    J --> L
    K --> L
    L --> M["Verify root cause, re-measure after approved change"]
~~~

### Step 1 — Categorize Symptoms

Record: source/VPN, URL/method/path, status, timestamp with timezone, response size, HTTP version, proxy, CDN/edge, authentication, connection reuse/cold state. For gRPC, add service/method, unary/streaming, grpc-status, deadline, and attempt count.

### Step 2 — Measure a Business-Relevant Endpoint

A healthy `/health` only proves that endpoint works. If users see failures on `/orders`, test an equivalent **authorized GET or side-effect-free operation** with proper access and matching cache/auth where possible. Record actual remote IP and exit status.

### Step 3 — Separate the Two Major Stages First

If **DNS/TCP/TLS** dominates, prioritize network/handshake paths. If **WaitFirst** is high, prioritize proxy/backend/queue/dependency and request upload. If **AfterFirst** is high, inspect payload size, producer throughput, flow control, and loss/congestion. Do not apply this table mechanically under reuse, streaming, or multi-layer proxies.

### Step 4 — Verify with at Least One Independent Source

- Client curl + proxy ingress log with the same request ID;
- Client TCP capture + firewall flow + server accept log;
- Client first-byte + backend tracing/spans;
- Download bytes timeline + server send counters and TCP retransmissions;
- gRPC client completion + server interceptor/trailers.

If logs are missing on one side, explicitly state **unobserved** rather than inferring from silence.

### Step 5 — Collect Controlled Samples

A single test cannot produce reliable percentiles. Gather a few lightweight samples without adding load:

~~~bash
# Each iteration starts a new curl process: DOES NOT simulate app connection pool reuse
for i in 1 2 3 4 5; do
  curl --noproxy '*' --max-time 20 -sS -o /dev/null \
    -w 'status=%{response_code} ip=%{remote_ip} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} first=%{time_starttransfer} total=%{time_total}\n' \
    https://api.example.test/health
  sleep 1
done
~~~

Record how many runs **succeeded/failed**, never dropping timeout samples when reporting error rates; record method, body size, and time window. If testing in production, stay strictly within authorized thresholds.

## 12. Six Real-World Diagnostic Scenarios

### Scenario A — Slow DNS Only Over VPN

**Symptom:** Machines over VPN open the app roughly 1.5 s slower; LAN machines are normal.

**Simulated measurements:** VPN client shows DNS 1.100 s; TCP 45 ms, TLS 70 ms, WaitFirst 180 ms, AfterFirst 20 ms. VPN resolver exhibits sporadic timeouts/retries; LAN DNS is 20 ms.

**Inference:** DNS/VPN is the strong investigation domain. Check policy-assigned resolvers, A/AAAA records, caching, query/response packets, and the actual DNS server. Do not scale backend resources just because users perceive the web app as slow.

### Scenario B — TCP SYN Retries Before the Request Reaches the Server

**Measurements:** DNS 10 ms, TCP alone 1.050 s, TLS 70 ms, WaitFirst 60 ms. Client capture shows the first SYN gets no reply and a retransmission receives SYN-ACK; firewall counters show drops at the same timestamp.

**Inference:** The issue is in **TCP connect / network path**, not “backend took 1.19 s to process.” Compare captures at both ends, NAT, routes, firewalls, and the return path to pinpoint the boundary.

### Scenario C — TLS/mTLS Accounts for Most of the Duration

**Measurements:** TCP alone 45 ms, TLS alone 450 ms, WaitFirst 40 ms. TLS terminator logs show client certificate verification and full handshakes dominate; resumed sessions are faster.

**Inference:** Investigate TLS/mTLS, trust stores, RTT, ciphers, client certificate validation, and endpoint load. Do not conclude server CPU is the cause from a single number without comparing pcaps/logs.

### Scenario D — High TTFB Caused by DB Wait

**Measurements:** DNS 15 ms, TCP 45 ms, TLS 65 ms, wait-first 1.250 s, after-first 12 ms. Proxy log for the same request ID shows upstream header time 1.210 s; backend trace shows 1.050 s DB wait.

**Inference:** Prioritize backend DB/queue. TCP/TLS completed quickly; there is no evidence supporting DNS or routing changes.

### Scenario E — Large Body, Long Download

**Measurements:** first 150 ms, total 9.150 s, response 120 MiB. Packet capture shows TCP retransmissions under bulk transfer; the server streams data continuously.

**Inference:** Investigate throughput, congestion, receiver window, packet loss, and server/client limits. Nine seconds for 120 MiB must be evaluated against expected bandwidth; there is insufficient data to declare the network broken.

### Scenario F — gRPC HTTP/2 200 Yet RPC Deadline Exceeded

**Symptom:** Dashboard logs HTTP 200 and “connection reused” so it stays green, yet the client gets `DEADLINE_EXCEEDED`.

**Measurements:** Initial metadata arrives quickly, no response message arrives before the 2 s deadline; `grpc-status=4`; backend trace shows waiting on a dependency. The channel was already warm and incurred no new DNS/TCP/TLS for this RPC.

**Inference:** You must measure **messages/completion and gRPC status**, not only HTTP codes/TTFB. Inspect deadlines, traces, queues, and dependencies rather than increasing TCP timeouts first.

## 13. Misconceptions to Avoid

| Hasty conclusion | Why it is wrong | How to verify |
| --- | --- | --- |
| Adding all `time_*` values gives total | Fields are cumulative milestones | Subtract consecutive milestones |
| `time_starttransfer` = server CPU | Includes DNS/TCP/TLS/queue/network | Subtract pretransfer, compare traces |
| `time_total - first` is only network bandwidth | Includes producer/chunking/client I/O | Compare size, bytes over time, server send |
| DNS 0 ms means DNS is super fast | Cache/reuse/IP literal may skip DNS | Record resolver/connection state |
| TCP connect 0 ms means RTT is 0 | Connection may be reused | Distinguish cold vs. warm |
| TLS 0 ms means TLS is free | No new handshake or metric not applicable | Inspect socket/trace |
| `--http2` guarantees server uses h2 | May fall back to h1 | Read `http_version` and ALPN |
| HTTP/3 has a TCP handshake | HTTP/3 runs over QUIC/UDP | Use QUIC metrics |
| HTTP 200 means gRPC is OK | `grpc-status` can be nonzero | Read trailers/RPC completion |
| Fast gRPC headers = fast first message | Headers and first message differ | Timestamp at client interceptor |
| `-L` is still a single exchange | Multiple redirects/hosts | Record chain and measure per hop |
| One GET suffices to infer p95/p99 | Sample size is far too small | Measure multiple samples, report stats |
| Proxy does not matter for the same URL | TLS/DNS endpoints may differ | Map every termination point |
| Longer timeouts fix the bug | Masks symptoms, worsens tail latency | Find slow phase and root cause |

## 14. Exercises with Guided Answers

### Exercise 1 — Compute All Six Intervals

Given a new HTTPS/TCP connection:

~~~text
time_namelookup      0.030 s
time_connect         0.090 s
time_appconnect      0.230 s
time_pretransfer     0.250 s
time_starttransfer   1.050 s
time_total           1.450 s
HTTP 200, finite response
~~~

**Answer:** DNS 30 ms; TCP 60 ms; TLS 140 ms; Prep 20 ms; WaitFirst 800 ms; AfterFirst 400 ms. Total 1,450 ms. The initial wait phase is largest, though you cannot yet blame all 800 ms on the backend.

### Exercise 2 — TCP or TLS?

Two samples to the same IP:

~~~text
A: DNS 0.015, connect 1.015, TLS milestone 1.090, first 1.160
B: DNS 0.012, connect 0.052, TLS milestone 0.520, first 0.580
~~~

**Guided answer:** A has standalone TCP 1.000 s—check SYN/retransmissions/routes/firewalls. B has standalone TCP 40 ms and standalone TLS 468 ms—check TLS/handshake logs. Do not call A’s TLS = 1.090 s since that is a cumulative milestone.

### Exercise 3 — HTTP/2 Connection Reuse

A gRPC request goes over a warm channel: request-level DNS/TCP/TLS metrics are 0, RPC completion is 900 ms, and `grpc-status=4`.

**Question:** Can we conclude network = 0 ms and the RPC is slow due to the app?

**Hint:** No; this request did not establish a new connection, yet the network still carried frames. Check client/server spans, queues, first message, deadlines, flow control, and dependencies; code 4 is deadline exceeded.

### Exercise 4 — TTFB or Download?

| Endpoint | First | Total | Body |
| --- | ---: | ---: | ---: |
| `/small` | 1.200 s | 1.220 s | 1 KiB |
| `/export` | 0.150 s | 5.650 s | 80 MiB |

**Hint:** For `/small`, the initial wait dominates; for `/export`, post-first-byte is 5.5 s, but the body is large—measure throughput and how the server generates data. There is insufficient data to label one “slow CPU” and the other “slow network.”

### Exercise 5 — Redirect

`curl -L` takes 1.8 s total, `time_redirect` is 1.2 s, and the final URL is fast. Should you increase CPU on the final URL’s backend?

**Hint:** Not yet. Inspect the redirect chain, Location headers, hosts/IPs, and per-hop timings. Do not apply a single-request formula to a chain of requests.

### Exercise 6 — gRPC Streaming

The client receives initial metadata after 80 ms, the first message after 2.4 s, the last message after 8 s, and `grpc-status=0`.

**Hint:** Early headers do not prove the first message is fast. The stream may be working as designed or the server may be waiting for data; inspect producer spans, time-to-first-message, inter-message gaps, and SLAs. `grpc-status=0` only states the RPC finished cleanly at the gRPC layer, not that latency meets requirements.

### Exercise 7 — Comparing HTTP/3 and HTTP/2

`curl --http3-only` to the same URL succeeds in 250 ms, `curl --http2` succeeds in 180 ms; only total time is recorded for both.

**Hint:** Do not say “TCP handshake is 70 ms faster than QUIC handshake.” That is a **total transfer** difference, which may stem from handshakes, backend, cache, IP, congestion, or state. H3 has no TCP handshake; you need QUIC/HTTP metrics and matching target/actual protocol.

### Exercise 8 — Planning for VPN Users

An API is slow only over VPN; currently only total 2.5 s is known.

**Approach:** Record hostname/IP/URL/method/size/source/VPN/proxy; measure all six milestones from VPN with exit code/status; run a LAN control test targeting the same IP/family/edge in the same window; pick the slow phase to inspect resolver/SYN/TLS/proxy/traces; collect logs and packet evidence; state competing hypotheses. Do not change DNS or timeouts before collecting results.

## 15. Handoff-Ready Report Template

~~~text
Incident ID, symptoms, user impact:
Timestamps, timezone, sample count, success/failure:
Source IP, network/VLAN/VPN, proxy, DNS resolver:
URL, method, endpoint, payload size, cache status:
Hostname, remote IP, IPv4/IPv6, CDN/edge/backend ID:
Negotiated protocol: HTTP/1.1 / HTTP/2 / HTTP/3 / gRPC:
Connection cold/warm, TLS full/resumed, redirects:
curl version/build, flags, and exit code:
time_namelookup:
time_connect:
time_appconnect:
time_pretransfer:
time_starttransfer:
time_total:
Milestone differences: DNS/TCP/TLS/Prep/WaitFirst/AfterFirst:
HTTP status, response bytes, download speed:
gRPC service/method, unary/streaming, grpc-status, deadline:
gRPC time to headers, first message, completion:
Request ID, trace ID, proxy upstream timing, backend spans:
Capture point: SYN/TLS, retransmissions, flow/drops, and timestamps:
Control test with same source/target/method/body or single variable changed:
Verified observations, hypotheses, and evidence:
Unknowns and next discriminating test:
Approved change, rollback plan, re-measurement:
~~~

If any field is 0, explain: **was it reused, was a new handshake measured, does the tool support it, or did the request fail before that phase?** Never write “TLS 0 ms so TLS is unrelated” from a single transfer.

## 16. Key Takeaways for On-Call Troubleshooting

- **DNS → TCP → TLS → ready → first byte → completion** is a useful model for a new HTTPS/TCP connection. Curl’s `time_*` fields are **cumulative milestones**: subtract consecutive milestones to get phase durations.
- **Total TTFB** corresponds closely to `time_starttransfer`, whereas waiting after being ready to send corresponds closely to `time_starttransfer − time_pretransfer`. Neither equals **server CPU**.
- **Download time** approximates `time_total − time_starttransfer` for finite responses; consider body size, data generation speed, throughput, and flow control.
- **Reuse, HTTP/2 multiplexing, redirects, proxy/CDN, TLS resumption, and HTTP/3/QUIC** alter the meaning of milestones relative to a new TCP connection.
- **gRPC** requires measuring first metadata, first message, completion, deadline, and `grpc-status`. **HTTP/2 200 does not prove RPC success**.
- Collect **logs/traces/captures at the proper boundaries with the same request ID**, run control tests with matching source/hostname/IP/endpoint and time window, and propose changes only once backed by solid root-cause evidence.

**Diagnostic principle:** never answer “the web is slow” with a single `time_total` number or a `ping`. **Break down the timings, identify which phase actually dominates, corroborate with independent metrics, and re-measure after remediation.**
