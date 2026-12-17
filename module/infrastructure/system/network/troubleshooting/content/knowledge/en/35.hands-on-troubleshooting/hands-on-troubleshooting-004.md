# Analyzing TCP Handshake Success When the Application Does Not Respond

A user calls **https://api.example.test/orders/42**, waits 30 seconds, and receives a **read timeout**. A TCP/443 check reports the port is open, and a packet capture shows **SYN → SYN/ACK → ACK** completing in 8 ms. One operator concludes "the network is fine, the application is definitely broken." Another sees a few TCP retransmissions and concludes "the network path is dropping packets." Both conclusions lack evidence: it could be that **the TLS handshake never completed**, **the client never sent the HTTP request**, **the proxy has no upstream connection**, **the server has not accepted/read the socket**, **the backend is waiting on the database**, or **the response was generated but blocked on the return path**.

The three connection-opening TCP packets only prove that the two endpoints completed the **TCP state setup** on a **specific connection leg**. They do **not** prove that TLS was authenticated, the request reached the right service, an application thread read the bytes, business logic executed, or a response can make it back to the client. In networks with reverse proxies, service meshes, NAT, load balancers, or HTTP/2, a single logical request can traverse **multiple distinct TCP connections**.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module: it trains a systematic diagnostic workflow from symptom and blast radius to DNS, IP, routing, TCP, TLS, and HTTP/gRPC using measurements, packet captures, metrics, and logs—**without changing configuration by guesswork**. The IPs **192.0.2.10**, **198.51.100.20**, **203.0.113.80**, the FQDN **api.example.test**, and the paths and figures below are illustrative only. Only run tests on authorized systems or lab environments.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish between **TCP connected**, **TLS established**, **HTTP request received**, **handler executed**, and **response delivered**.
2. Use **curl, ss, tcpdump/tshark, openssl s_client, and PowerShell Test-NetConnection** to identify the last proven event.
3. Explain why a **TCP ACK is not an HTTP 200** and **PSH/ACK does not guarantee an application read**.
4. Read **sequence/ACK, retransmission, RST/FIN, receive window/ZeroWindow**, separating packet loss, flow control, and application processing wait.
5. Correlate **client → proxy → backend → dependency**, distinguishing each TCP leg, NAT mapping, and request ID.
6. Read **DNS/connect/TLS/TTFB/total** in curl and avoid the mistake of adding cumulative milestones together.
7. Locate wait points across the **proxy connection pool, HTTP/2 stream, backend accept queue/worker, GC, database pool, I/O, and external dependencies**.
8. Run an **isolated localhost lab** simulating a successful handshake with a slow handler, correlate captures/logs, and write a conclusion.
9. Present **findings, disconfirming evidence, observation limits, controlled remediation**, and acceptance verification.

## 2. Diagnostic Mindset: Follow State, Not Error Names

~~~mermaid
flowchart LR
    A["DNS FQDN → actual IP"] --> B["Route / proxy / NAT"]
    B --> C["TCP SYN, SYN-ACK, ACK"]
    C --> D["TLS handshake if HTTPS"]
    D --> E["HTTP/2, HTTP/1.1, or gRPC request"]
    E --> F["Proxy upstream route / queue"]
    F --> G["Backend accept + read + handler"]
    G --> H["DB/cache/remote dependency"]
    H --> I["Response from backend"]
    I --> J["Proxy/return TCP path"]
    J --> K["Client receives, decrypts, and reads body"]
~~~

This diagram is **a way of asking questions**, not a promise that every architecture flows linearly: DNS may be resolved by a proxy; TLS may be terminated multiple times; HTTP/2 streams coexist on one connection; the backend may respond from cache without calling the DB; streaming can read and write concurrently. Even so, identifying the **last observed event** at each hop usually narrows down the cause quickly.

| Observation Milestone | Proven | Not Proven |
| --- | --- | --- |
| DNS returns A/AAAA | Resolver provided an address in that context | App actually uses that IP or can reach it |
| SYN, SYN/ACK, ACK | TCP 3-way handshake completed on that flow | TLS/HTTP/application responds |
| TCP state ESTABLISHED | Kernel maintains an established TCP connection | Server process has accepted/read the request |
| TLS Finished + cert/hostname verified | TLS negotiation on that leg is valid | HTTP request reached backend or authorization succeeded |
| HTTP request bytes ACKed | Peer TCP kernel ACKed the corresponding bytes | Application parsed/handled the request |
| Proxy reports upstream request sent | Proxy created/sent an attempt per log semantics | Backend received everything and processed it |
| Backend handler span started | App entered the corresponding handler | Handler will finish before the deadline |
| Backend sends HTTP headers/body | Backend produced a response at the write point | Client properly received the response downstream |
| Client receives HTTP status | Application response received from endpoint/proxy | Business operation succeeded or body is complete |

**Do not "layer-jump"**: a TCP socket in ESTABLISHED state is not enough to propose fixing the DB, just as an HTTP 503 is not enough to propose increasing the MTU.

## 3. First Step: Define What "Not Responding" Actually Means

| User Symptom | Needs Classification |
| --- | --- |
| **Connect timed out** | TCP not established to the actual target; different from this lesson |
| **TLS handshake timeout** | TCP may be established, but TLS is missing a peer flight |
| **Read timed out** | Could be waiting on TLS, HTTP headers, a body chunk, or a response from the proxy |
| **HTTP 504 Gateway Timeout** | Proxy/gateway returned a response; upstream may not have completed |
| **HTTP 503 Service Unavailable** | Proxy or backend responded; check response origin |
| **HTTP 200 headers, body hangs** | Application already sent headers; could be streaming/backpressure/client read |
| **gRPC DEADLINE_EXCEEDED** | Deadline expired at the RPC layer; does not prove a TCP timeout |
| **Connection reset by peer** | RST appeared or stack reported reset; check who sent it and on which leg |
| **Browser spinner while curl works** | Proxy, DNS, TLS, HTTP/2, cookies/auth, and request semantics differ |

Record the **full exception and deepest cause**, API/method/path, request size, response size, start/timeout timestamps, configured timeout budgets, and retry policy. From a **read timeout** alone, you cannot tell whether the server never sent a packet or the client stopped reading.

## 4. A Request Through a Proxy Actually Spans Multiple Connections

~~~text
Client 192.0.2.10:53120 → Ingress 203.0.113.80:443  (TCP leg A)
Ingress 10.0.1.10:43188  → Backend 10.0.2.20:8080  (TCP leg B)
Backend 10.0.2.20:44732 → Database 10.0.3.30:5432 (TCP leg C)
~~~

Leg A can be TCP/TLS established while leg B has not opened yet, or leg B has already sent the request and leg C is waiting on a connection pool. The proxy can **return a 504 directly on leg A** without the backend ever receiving the request. NAT, mTLS service meshes, or load balancers can introduce multiple IP/port translations.

**Never compare TCP SEQ/ACK of leg A against leg B**: sequence numbers are generated independently by different TCP endpoints. Correlate the logical request using **request ID/trace ID, upstream_host, proxy attempt index, and timestamps**, and correlate each individual leg using the **TCP 5-tuple** at two capture points along that exact leg.

## 5. Minimum Collection: Request, Flow, Time, and Control Baseline

~~~text
Incident ID: EXAMPLE-042
Client/request: GET https://api.example.test/orders/42
UTC started: 2026-12-08T10:01:00.000Z
Outcome: client read timeout at +30s
Affected: one backend version / one AZ? not yet verified
DNS A/AAAA actually chosen: 203.0.113.80 / none
Proxy: ingress-a, backend chosen: backend-b
TLS: client ↔ ingress; backend leg plaintext HTTP/1.1?
Request ID: R-042; retry count: 0
Baseline: same route from healthy client: 120ms p95
Capture point: source/proxy/backend + packet drop stats
~~~

Collect only the fields needed for diagnosis. **Do not record JWTs, API tokens, cookies, passwords, customer bodies, or private keys** in incident documentation. If you must take a PCAP, obtain authorization, constrain BPF/snaplen/time window, protect raw files, and record capture loss.

## 6. Distinguish Timeout Mechanisms Commonly Lumped Together as "Network Timeout"

| Timeout Mechanism | Where It Starts and Stops | Signs |
| --- | --- | --- |
| **DNS lookup timeout** | Resolver/name service | No address to open TCP, or resolver retries |
| **TCP connect timeout** | Client TCP stack/socket | SYN retransmissions, never established |
| **TLS handshake timeout** | TLS client/server/proxy | TCP OK, ClientHello/ServerHello/alert slow or missing |
| **Connection pool acquisition timeout** | HTTP/DB client library | May not have created a new TCP socket yet |
| **HTTP request/response read timeout** | HTTP client/stream | Waiting for headers/body from peer; TCP may be ESTAB |
| **Proxy upstream connect timeout** | Proxy to backend | Client→proxy healthy; leg B TCP not opened |
| **Proxy upstream response timeout** | Proxy waiting on backend | Leg B may be TCP established; backend slow |
| **gRPC deadline** | RPC budget | May include DNS/connect/TLS/queue/handler/retries |
| **Server handler deadline** | App/framework | App may cancel task even while TCP remains established |

A **timeout budget** may cover multiple phases. Never add durations together or blame a layer solely from an exception name without confirming **which timer expired**; a request with multiple attempts/retries can exhaust the total deadline even when each individual TCP connect is fast.

## 7. Using curl to Break Down Timing, While Understanding Cumulative Milestones

An authorized small GET probe:

~~~bash
curl --silent --show-error --output /dev/null \
  --connect-timeout 3 --max-time 15 \
  --write-out 'dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total} code=%{http_code}\n' \
  https://api.example.test/health
~~~

With curl, **time_namelookup, time_connect, time_appconnect, time_starttransfer, and time_total** are typically **cumulative milestones from the start of the transfer**, not five independent durations to be summed. On a direct HTTPS path without reuse or proxy:

\[
\text{DNS approx.} \approx t_{\rm namelookup}
\]
\[
\text{TCP connect approx.} \approx t_{\rm connect}-t_{\rm namelookup}
\]
\[
\text{TLS approx.} \approx t_{\rm appconnect}-t_{\rm connect}
\]
\[
\text{Wait from TLS complete to first byte} \approx t_{\rm starttransfer}-t_{\rm appconnect}
\]

**These are approximations for asking questions**, not an exact tracing system: proxy CONNECT, connection reuse, redirects, DNS cache, HTTP/2, upload bodies, and retries can make `time_appconnect=0` or shift what the milestones mean. An **HTTP 200 from /health does not prove /orders/42 is healthy**; keep source, route, proxy, auth, and size consistent when using a control check.

### Two Hypothetical Results

~~~text
Case A (TCP good, TLS issue)
dns=0.010 tcp=0.018 tls=0.000 ttfb=0.000 total=5.000 code=000

Case B (TCP + TLS fast, waiting response)
dns=0.008 tcp=0.016 tls=0.051 ttfb=8.900 total=8.900 code=200
~~~

**Case A**: a zero value alone does not prove an SSL failure; check verbose/error traces and whether connection reuse occurred. **Case B**: first byte is slow after TLS; the backend, proxy queue, application request send, or return path are all still candidates, so inspect the data path. A curl result of **code=000** usually means no HTTP status was received, **not an HTTP 000 response code**.

## 8. Adding curl -v: HTTP and TLS Milestones

~~~bash
curl --verbose --trace-time \
  --connect-timeout 3 --max-time 10 \
  https://api.example.test/health \
  --output /dev/null
~~~

Key lines to read in the output:

- **Trying IP...**: the destination address curl selected based on proxy/DNS.
- **Connected to...**: TCP connect completed; not enough to prove TLS/HTTP.
- **ALPN** and SSL connection details: TLS/HTTP protocol negotiation.
- **HTTP/1.1 GET ...** or **HTTP/2 stream**: client attempted to send the request over the negotiated protocol.
- **Request completely sent off** (if shown): curl handed the request to the transport; does not prove backend parsing.
- **HTTP/1.1 200/503** or HTTP/2 status: response received from endpoint/proxy.
- **Operation timed out ... bytes received**: check whether the timeout occurred before headers or mid-body.

**Verbose output can contain URLs, credentials, cookies, headers, and certificate metadata**. Use synthetic requests and do not paste raw traces into public tickets. Never add **-k/--insecure** to mask TLS errors: doing so alters test conditions and weakens security.

## 9. Linux: Confirming TCP Sockets and Data Direction

**Read-only** commands (substitute the exact IP/port):

~~~bash
ss -tn
ss -tin
ss -tino
ss -lnt
ss -s
~~~

Depending on kernel/iproute2, **ss -tin** may print **rtt, rto, cwnd, ssthresh, retrans, bytes_acked, bytes_received, delivery_rate, pacing_rate, rwnd_limited, snd_wnd**. Not every field appears on every system. Focus on a **specific TCP 5-tuple at the exact time** rather than drawing conclusions from aggregate socket stats.

| Socket Observation | Hypothesis to Check |
| --- | --- |
| ESTAB, small Send-Q, small Recv-Q | App may be waiting on logic/peer; insufficient alone |
| ESTAB, Send-Q growing, retrans increasing | Data not ACKed in time; path/receiver/ACK loss |
| ESTAB, large Recv-Q on server | Server app not reading bytes from socket fast enough |
| Server LISTEN Recv-Q near Send-Q | Accept queue pressure; kernel/app scheduling |
| CLOSE-WAIT growing over time | Local app not closing after FIN; check socket lifecycle |
| Client Recv-Q high | Client application may not be reading the response |
| TCP rwnd 0 advertised by server | **Server receiver** cannot accept more bytes; app must read |

**ACKing a TCP segment only means the peer TCP stack acknowledged receiving bytes in sequence space**; it does **not** prove the application called recv/read, parsed HTTP, wrote to the DB, or returned a response.

## 10. Windows: A TCP Test Is Not an Application Test

~~~powershell
Resolve-DnsName api.example.test
Test-NetConnection api.example.test -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established
Get-NetTCPConnection -LocalPort 443
~~~

**Test-NetConnection -Port 443** primarily tests whether TCP can open; it does not verify certificates, TLS, HTTP, or the backend. **Get-NetTCPConnection** only shows sockets within that host/context and must be correlated by **local/remote address, ports, and owning process**; for an HTTPS client socket, the local port is typically ephemeral rather than 443. Filtering **-LocalPort 443** is usually useful for a local server listener, not representative of an outbound HTTPS client.

In PowerShell, **Invoke-WebRequest** tests HTTP/TLS, but its proxy behavior, redirects, certificate validation, and versions differ from curl, so record the tool/runtime version. On Windows, **Wireshark/Npcap, pktmon, or ETW/netsh trace** may be used per policy; each tool has its own format and overhead, so do not capture packet payloads by default without authorization.

## 11. Identify the Exact Target IP and Proxy Before Analyzing TCP

A hostname can return multiple **A/AAAA** records and shift by DNS cache, TTL, CDN, split-horizon, or location. Browsers may use **DoH** instead of OS DNS; Java or containers may maintain separate resolvers/caches. With an explicit proxy, the actual TCP socket opens to the **proxy IP:port**, not the origin.

~~~text
Logical URL: https://api.example.test/orders/42
DNS answer A: 203.0.113.80
Browser uses HTTPS_PROXY=10.40.5.10:3128
Client TCP socket: 192.0.2.10:53120 → 10.40.5.10:3128
Proxy CONNECT target: api.example.test:443
~~~

Checking the route to **203.0.113.80 on the client** does not describe the route to proxy **10.40.5.10**. Conversely, the proxy may resolve the origin to a different IP/backend. When correlating PCAPs and logs, record **actual destination TCP, proxy mode, SNI/Host, and upstream address**.

~~~bash
# Linux: check route and DNS from the shell's context
ip route get 203.0.113.80
getent ahosts api.example.test
~~~

Do not strip PAC/HTTPS_PROXY/NO_PROXY or bypass egress inspection to run a "direct test" without authorization. Direct path and proxy path results represent **two experiments with different topologies**.

## 12. Controlled Packet Capture Before Inferring Cause

Only on an authorized interface/host, with an appropriate BPF and snaplen:

~~~bash
# Linux example: capture 150 packets for one TCP peer then stop automatically
sudo tcpdump -i ens5 -nn -s 192 -c 150 \
  'tcp and host 198.51.100.20 and port 8080'

# When offline analysis is needed: use -w within a bounded window
sudo tcpdump -i ens5 -nn -s 192 -c 300 \
  -w /approved/capture/one-flow.pcap \
  'tcp and host 198.51.100.20 and port 8080'
~~~

**ens5, the path, and the IP are all illustrative**. The output directory must exist, have restricted permissions, and have free space. BPF captures only matching traffic; a wrong filter, NAT, or namespace can produce an "empty" PCAP even when requests occur. For intermittent faults, consider an approved **bounded ring capture** rather than an unbounded continuous file, and freeze it before history overwrites.

In PCAP records, clearly note **interface, link type, filter, snaplen, timestamp/clock, packet drop count, TSO/GSO/GRO offload**, and whether the capture point sits before or after proxy/NAT. Packets truncated at **192 B** may retain TCP flags/options while cutting off full HTTP headers or TLS ClientHello; never treat missing data caused by snaplen as proof that the application did not send it.

## 13. Reading a TCP Timeline on the Same 5-Tuple

A healthy example up to a plaintext HTTP backend:

~~~text
10:00:00.000000  C:53120 → S:8080   SYN      seq=1000
10:00:00.005000  S:8080  → C:53120  SYN,ACK  seq=7000 ack=1001
10:00:00.005200  C:53120 → S:8080   ACK      ack=7001
10:00:00.010000  C:53120 → S:8080   PSH,ACK  seq=1001 len=70
10:00:00.010500  S:8080  → C:53120  ACK      ack=1071
10:00:05.000000  C:53120 → S:8080   FIN,ACK  (client deadline)
~~~

If the capture is valid and the peer kernel ACKs up to **ack=1071**, those 70 TCP payload bytes were likely received in sequence space by the **TCP stack**. However, **whether the server parsed HTTP** still requires access logs or handler traces. Between **10:00:00.0105 and 10:00:05**, no HTTP response appears on this leg; the next question is **whether the server generated/sent a response or the proxy held it**.

**Do not infer cause from FIN alone**: FIN is a half-close of the TCP connection, not necessarily a timeout; correlate it with client deadline logs. The seq/ack numbers are **illustrative examples**; real TCP traffic may show relative sequence numbers depending on Wireshark display settings, TCP Timestamps/SACK/options, segmentation, and offload.

## 14. ACK/PSH Are TCP Semantics Only; They Do Not Prove HTTP Processing

**ACK** confirms bytes were received at the TCP layer; **PSH** is a flag related to pushing buffered data toward the receiver, **not** a callback indicating the application handler finished processing. The OS may:

1. Receive the payload into the **socket receive buffer**.
2. Send an ACK from the kernel.
3. Hold the bytes in **Recv-Q** because application threads are busy.
4. Only later have the application **accept/read/parse** them.
5. Still wait for a **Content-Length body** or the end-of-headers line.
6. Have the handler wait on a DB or remote service before constructing an HTTP response.

For example, if **ss -tin** on the server shows a **high Recv-Q** and TCP already ACKed the bytes while the app event loop is blocked, that is candidate evidence that the **application is not draining the socket**, not that "the network delivered the request to business code."

**An ACK knows nothing about HTTP Host, Authorization, JSON bodies, or transaction outcomes.** To confirm application parsing, check proxy/backend access logs, tracing instrumentation, or app request counters for that exact request ID.

## 15. TLS Is a Separate Stage: Good TCP Is Not Enough

For HTTPS:

~~~mermaid
sequenceDiagram
    participant C as TLS client
    participant S as TLS server / ingress
    C->>S: TCP SYN
    S-->>C: TCP SYN-ACK
    C->>S: TCP ACK
    C->>S: TLS ClientHello (SNI, versions, ALPN)
    S-->>C: TLS ServerHello + handshake messages
    C->>C: Verify peer certificate and hostname
    C->>S: TLS Finished
    C->>S: HTTP request encrypted within TLS records
    S-->>C: HTTP response encrypted within TLS records
~~~

This diagram is simplified; ordering in **TLS 1.2/1.3**, session resumption, and mTLS can differ. A **TLS ClientHello logged on the client** does not guarantee the server received the bytes. TLS 1.3 encrypts many handshake messages after ServerHello; an undecrypted PCAP cannot inspect every certificate or HTTP payload.

If a Java application uses **JSSE** and fails during the TLS handshake, diagnostic flag **-Djavax.net.debug=ssl:handshake** on a canary JVM can help, though it is **not** a packet capture; Netty native OpenSSL or an Envoy sidecar will not necessarily log TLS through JSSE. Never enable full plaintext/data debugging cluster-wide, and never expose truststores or private keys.

## 16. openssl s_client: Separating TLS Negotiation from HTTP

In a lab or against an authorized target:

~~~bash
openssl s_client -connect 203.0.113.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -brief
~~~

**-servername** sends SNI; **-verify_hostname** requests hostname verification according to your OpenSSL version's capabilities. Read the **verify return code and exit behavior**, and do not assume that **seeing a TLS cipher or CONNECTED in the output** means the CA or hostname is valid; depending on the version, verification may report an error while the tool still completes the connection. For a fail-fast check, consult `-verify_return_error` in your installed version's help along with the appropriate trust anchors.

**OpenSSL on a laptop will likely not use the same truststore, proxy, SNI, or client certificate as a Java application.** It serves as a control check for a TLS leg, not a replacement for production app evidence. Never pass options that skip certificate validation and treat the result as a pass.

## 17. TLS and HTTP Milestones Must Match the Right Peer

| Observed in TLS Log/PCAP | Next Question |
| --- | --- |
| TCP OK, no ClientHello | App hasn't started TLS, proxy CONNECT, connection reuse, or wrong capture |
| ClientHello sent, no ServerHello | Server/proxy policy, remote reset, transport of TLS bytes, capture gap |
| ServerHello present, alert handshake_failure | Protocol/cipher/SNI/mTLS/CA; inspect logs on both sides |
| PKIX path building failed | Client JVM truststore/chain/CA/constraints |
| Hostname mismatch | SAN/SNI/endpoint identification, verify target URL/backend |
| mTLS CertificateRequest but no alias | KeyManager/keystore/client identity or server policy |
| TLS Finished, no HTTP headers | Client hasn't sent yet, HTTP pool/stream, proxy route, or backend |
| TLS Finished, HTTP 503/504 | HTTP response received from proxy/backend; locate response origin |

An **HTTP response can be returned by ingress without the backend ever seeing the request**, so a successful TLS connection to ingress only proves leg A. Before blaming the DB as root cause, first prove the request crossed leg B and reached the handler.

## 18. HTTP/1.1: Was the Full Request Actually Sent?

HTTP/1.1 consists of a **start line, headers, a blank line**, and then an optional body depending on method:

~~~text
POST /orders HTTP/1.1
Host: api.example.test
Content-Length: 1024
Content-Type: application/json

<1024 bytes of body sent afterward>
~~~

The example above **contains no real transaction data**. If a client sends **headers with Content-Length: 1024** but only transmits **600 bytes**, the server may keep waiting for the **remaining 424 bytes** until timeout. Both the TCP handshake and the ACKs for those 600 bytes still succeed. Candidate causes include:

- Client upload stalled due to process/thread/cancellation.
- TCP sender/receiver flow control or path loss in the request-body direction.
- Reverse proxy buffering the full body before forwarding.
- Application/server waiting for **chunked body termination**.
- Broken HTTP framing (Content-Length mismatch with actual body) or a client bug.

Do not call it **hung server business logic** if the HTTP parser **has not received the complete request body**. Check **actual bytes sent**, request Content-Length/Transfer-Encoding, upload timing, proxy request buffering, and the application's request-start milestone.

## 19. Expect: 100-continue and Mutual Client-Server Waiting

An HTTP/1.1 client may send:

~~~text
POST /upload HTTP/1.1
Host: api.example.test
Expect: 100-continue
Content-Length: 1048576
~~~

The client may **wait for 100 Continue or its timer** before sending the body. Proxies/servers may reject early with a final status, pass it through, or behave differently depending on the stack. Misconfigured intermediaries can deliver headers to the server while the body is withheld, making both sides look like they are **waiting on each other**.

**Never strip 100-continue unconditionally** in production. Inspect the timing between headers, 100/417/final status, body bytes, HTTP client behavior, and proxy logs; under HTTPS you cannot directly infer content from encrypted PCAPs without proper endpoint telemetry.

## 20. HTTP Keep-Alive and Reused Connections: No New SYN Is Normal

A single HTTP/1.1 keep-alive or HTTP/2 connection can serve many requests. When a new request times out, a PCAP will not necessarily contain a SYN/SYN-ACK near the failure time because the **TCP connection was already established earlier**.

~~~text
10:00:00  TCP+TLS handshake once
10:00:01  GET /health succeeds
10:02:00  GET /orders sent on reused connection
10:02:30  client read timeout, no new TCP handshake
~~~

Therefore, failing to find a SYN in the **10:02:00** window is not evidence that the client never connected. Check connection reuse, the pre-existing TCP 5-tuple, HTTP/2 stream IDs, proxy idle timeouts, and gateway state. A NAT/LB may evict state for an **idle connection** while the client pool still assumes it is valid; the first request after idle may reset or time out.

**Do not tune TCP keepalive or idle timeouts by intuition**: prove that connection reuse hit stale state and inspect timeouts across the client, proxy, NAT, and ingress.

## 21. HTTP/2: TCP Established, Yet a Single Stream Can Stall

HTTP/2 multiplexes many streams over **one TCP/TLS connection**. **TCP ESTAB**, low RTT, and even healthy HTTP/2 PING frames do not guarantee an individual stream receives its response before the deadline.

Where progress can stop:

- Client waiting for a **stream concurrency slot** or connection-pool capacity.
- Peer advertised a **SETTINGS_MAX_CONCURRENT_STREAMS** lower than the client expected.
- **HTTP/2 stream flow-control window** exhausted because the receiver is not consuming DATA.
- **Connection-level HTTP/2 window** exhausted even though the TCP advertised window remains open.
- Stream terminated by **RST_STREAM** or **GOAWAY**, rather than TCP RST.
- Proxy routed to a different backend; a separate upstream connection/stream is waiting.
- Server sent **headers** but delayed DATA or trailers.

**TCP ZeroWindow ≠ HTTP/2 WINDOW_UPDATE/flow control**. TCP flow control applies to the entire TCP byte stream; HTTP/2 maintains additional connection- and stream-level windows. TLS-encrypted packet captures normally hide HTTP/2 frames, so use authorized HTTP client, Envoy, nghttp2, or gRPC metrics.

## 22. gRPC: Status, Trailers, and Deadlines Differ from TCP Resets

A gRPC request might look like:

~~~text
TCP handshake: 8 ms
TLS+ALPN h2: 40 ms
gRPC request headers sent
Proxy upstream attempt: 28 seconds
Client deadline: 30 seconds
grpc-status: 4 DEADLINE_EXCEEDED
~~~

**grpc-status 4** means the gRPC deadline expired; it does not pinpoint the network path as the cause. **grpc-status 14 UNAVAILABLE** can relate to an upstream reset, no healthy backend, or another layer—inspect status details and server logs. Even an HTTP/2 status of **200** **does not prove gRPC succeeded**, because `grpc-status` can arrive in trailing headers.

Inspect **deadline propagation**: if the client sets a 30-second deadline, the proxy has a 10-second per-try timeout with two retries, and a backend handler takes 15 seconds, one business request can generate multiple attempts. Correlate **trace ID, RPC method, upstream attempt index, deadlines, HTTP/2 stream ID, and actual backend instance**, rather than looking at a single TCP SYN.

## 23. L4 and L7 Load Balancers Can Produce Different Observations

| Intermediary Type | How Far Does the TCP Handshake Reach? | What Can Still Fail |
| --- | --- | --- |
| L4 TCP pass-through | Client TCP to VIP or forwarded flow | Backend mapping, pool/SNAT, TLS, app |
| L4 proxy/terminating TCP | Client→LB TCP leg completes | LB→backend TCP leg not created or failing |
| L7 reverse proxy | Client→proxy TCP/TLS completes | Route, auth, upstream pool, backend read/process |
| Service mesh sidecar | App→sidecar socket completes | Sidecar→upstream mTLS, policy, endpoints |
| HTTP forward proxy | Client→proxy TCP completes | CONNECT/proxy auth, origin TCP/TLS |

An **open TCP port on a VIP** does not prove the backend application port is listening across all targets. When a proxy terminates TCP, a successful SYN/ACK confirms only the **front-end leg**, not the backend leg.

Record the **VIP address, proxy listener, selected upstream, post-NAT source, target health status, and failover time** before asking to open firewalls to the backend.

## 24. Proxy Pending Queue: The Request May Never Have Reached the Backend

A proxy accepts the request, then has to **wait for upstream connection/stream capacity**:

~~~text
T0: client TCP+TLS completes
T1: proxy parses HTTP request
T2: route selected
T3: upstream connection pool is full, pending begins
T4: pool slot becomes available
T5: proxy sends request to backend
T6: backend returns headers
~~~

If **T3→T4 = 8 seconds** and **T5→T6 = 50 ms**, the backend handles requests quickly yet the client still waits a long time. Conversely, if a slow backend DB or worker causes **upstream sockets to stay held**, rising proxy pending queues may be a **symptom** rather than an original proxy limit.

In Envoy, relevant metrics may include **upstream_rq_pending_active, upstream_rq_pending_overflow, upstream_cx_active, upstream_cx_connect_fail, upstream_rq_timeout, upstream_rq_retry**; exact names and scopes vary by version and cluster. Compare **per-route/cluster/backend**, not just ingress-wide totals. NGINX exposes **$request_time, $upstream_connect_time, $upstream_header_time, $upstream_response_time, $upstream_addr/status** if configured in the access-log format; retries can produce multiple values.

**Do not raise pool limits indefinitely**: that can push overload straight into the backend or DB. First compare **proxy active/pending/overflow**, backend accepted/in-flight/queued work, and upstream response duration.

## 25. Distinguishing a Proxy 504 from a Backend 504

Example:

~~~text
Client: HTTP/1.1 504 Gateway Timeout
Ingress access log: response_code_details=upstream_response_timeout
Backend access log: request R-042 received, no response before deadline
DB trace: connection acquisition waited 29s
~~~

Here the **proxy actually returned an HTTP response**, so calling it "the application gave zero response" needs precision: the **backend application** failed to respond in time, not that the client received zero bytes. A proxy **local reply 504** can also happen **when the backend never received the request at all** (e.g., upstream connect failure or pending queue deadline), so check **response origin and upstream_host/attempt**.

Proxy fields such as **response_flags** and **response_code_details** depend on version and configuration. Do not treat an abbreviated flag alone as root cause. Correlate proxy and handler **request IDs**, client deadline, proxy timeout, and backend completion/cancellation timestamps.

## 26. Server TCP Accept Queue: Completed Handshakes Can Still Wait for accept()

On Linux, the kernel can complete the TCP handshake before the process calls **accept()** to dequeue the established socket. If the application accept loop is blocked or concurrency spikes, the **accept queue** can fill up.

~~~bash
ss -lnt
ss -lnt sport = :8080
nstat -az
~~~

In standard Linux **ss -lnt** output, **Recv-Q** on a LISTEN socket generally reflects connections waiting to be accepted, and **Send-Q** reflects the backlog limit; verify exact semantics for your kernel/iproute2 version. Counters such as **TcpExtListenOverflows / TcpExtListenDrops**, if exported, provide additional signals of queue pressure, but must be matched to the right process, port, and time window.

The **SYN backlog (half-open)** and the **accept queue (completed connections awaiting accept)** are two distinct queues. With SYN cookies enabled, kernel behavior can change. Do not bump **somaxconn** or tweak SYN cookies just to make graphs look cleaner—if the app is not draining the queue, latency will continue to climb.

## 27. Server Receives Bytes Without Reading Them: Recv-Q and ZeroWindow

Suppose the backend is blocked on a lock inside an event loop. The TCP stack receives the HTTP request, ACKs the bytes, and places them into the **socket receive buffer**, yet the application never calls read:

~~~text
Client → Backend: HTTP request body chunks
Backend TCP: ACK chunks; recv buffer grows
Backend → Client: advertised receive window shrinks
Backend → Client: window=0 (ZeroWindow)
Client: persist probes / blocked sending more request body
~~~

**The TCP endpoint advertising window=0 is the one with no buffer space left to receive further data on that direction**. If the backend advertises window 0, the client cannot send more request body; the response direction from the backend remains a separate flow-control path. Wireshark labels such as **ZeroWindow, ZeroWindowProbe, WindowUpdate** are heuristics; verify **raw window vs window scaling** negotiated in SYN along with **ACK/SEQ** to avoid misreading.

If **high backend Recv-Q** and **app event-loop lag/blocked threads** occur in the same window, suspect the backend is not reading. **ZeroWindow is not proof of network congestion or packet loss**, though earlier loss can contribute to unusual receive buffering. Do not upgrade WAN bandwidth to fix a blocked receiver application.

## 28. TCP Retransmissions After Handshake: Data Loss or ACK Loss?

A successful TCP 3-way handshake does not guarantee **all subsequent application data packets** reach the peer. For example, if a client sends a large payload and retransmits the same byte range, possible causes include:

- Data segments dropped on the forward path.
- ACK segments dropped on the return path.
- Packet reordering causing early retransmission by the sender.
- Congestion, Wi-Fi link loss, cloud traffic shaping, or qdisc drops.
- Duplicate capture artifacts or NIC offload causing inaccurate retransmission heuristics.

Investigation requires **source + destination captures on the same TCP leg** when authorized. If the client capture shows retransmissions while the server capture shows the data arrived and was ACKed, inspect the **ACK return path**; if the server never sees the data that left the client interface, inspect the forward path and check for capture gaps.

Additional read-only commands:

~~~bash
ss -tin
nstat -az
ip -s link show dev ens5
tc -s qdisc show dev ens5
~~~

**TcpRetransSegs** and NIC drops are cumulative counters; compute **deltas/rates over the incident window** instead of citing since-boot totals for a current incident. **Do not change MTU/MSS, tc queues, or TCP congestion control by guesswork.**

## 29. Did the Server Send a Response That the Client Never Received?

One scenario:

~~~text
Client capture: request sent and ACKed, no response data
Server capture: request received; response data transmitted
Proxy capture: response entered upstream interface, not sent downstream
~~~

If the server genuinely **wrote the response** yet the client never sees it, investigate the **return direction, proxy response buffering, downstream rwnd, NAT/firewall state, server send-q, and capture correctness**. A successful **write() syscall** usually only proves bytes were copied to the OS socket buffer, **not** that they hit the wire or reached the client.

If the **server PCAP shows outbound response bytes** that the proxy never sees, check packet loss/ACLs between them; if the **proxy upstream side sees the response while downstream does not emit it**, suspect proxy scheduling, buffering, client receive window, or policy. If the client capture shows the response bytes yet the app still times out, check **TLS decryption/HTTP framing, client read loop, body length, request ID, and connection reuse**.

**Do not blame the backend when the response is already on the backend wire**, and do not immediately blame the network when app logs report write completion while kernel send-q has not drained yet.

## 30. NIC Queues, PPS, and Softirq CPU Can Bottleneck Even When Link Utilization Is Low

If a 10 Gbit/s link averages only 1 Gbit/s but 100,000 small packets/s land on a single RX queue, **per-core softirq and NAPI/ring processing** can cap packet rate. As a result, TCP RTT and retransmissions climb after handshake and some requests time out.

~~~bash
ip -s link show dev ens5
ethtool -S ens5
tc -s qdisc show dev ens5
cat /proc/softirqs
cat /proc/net/softnet_stat
~~~

**ethtool** may not be installed, and **ethtool -S** counters are driver-dependent. **/proc/net/softnet_stat** prints per-CPU hex values whose column semantics vary by kernel; do not assume column positions without verifying for your kernel. Track **per-core CPU/softirq, RX/TX PPS, drops/overruns/qdisc backlog, and TCP counters over time**.

**Low NIC utilization does not prove the TCP application data path is healthy.** Conversely, elevated CPU/IRQ does not prove it caused a specific request blocked in a proxy queue. Tie observations to the specific flow and incident window.

## 31. Backend Thread Pools, Event Loops, and Processing Queues

A TCP request may reach the application process yet wait inside an executor for a **worker slot**:

~~~text
Backend accepted/s: 500
HTTP worker busy: 100/100
Executor queue: 2500 pending
Backend request processing p95 (after worker starts): 40 ms
Client total p95: 4 seconds
~~~

A **40 ms handler duration** excludes **pre-handler queuing**, so it does not contradict a 4-second client delay. In event-loop frameworks, **blocking filesystem or DB calls on the event loop** can simultaneously drive up socket receive buffers and trigger proxy upstream timeouts.

Check **worker active/queue depth, queue wait duration, event-loop lag, admission rate, completions, thread contention**, and **per-core/cgroup CPU**, not just node average CPU. If thread dumps or JFR recordings are available, collect them over a tight window per security policy; thread dumps may contain identifiers, paths, and request metadata.

Do not multiply the thread pool by ten before checking downstream dependency capacity: that often moves the queue straight into the **DB pool or lock contention**, making the outage worse.

## 32. Database Pools, GC, and External Dependencies

A request enters its handler and then waits on the DB:

~~~text
HTTP handler starts       T+0ms
DB connection acquire    T+5ms → T+2800ms
DB query executes        T+2800ms → T+2820ms
HTTP handler completes   T+2850ms
Proxy upstream deadline  T+3000ms
~~~

The DB query itself took only **20 ms**, yet **pool acquire wait took nearly 2.8 seconds**. Check **active/pending/max pool counts, timeouts, transaction hold time, and lock/query latency**, not just DB CPU. Pools like HikariCP expose active/pending/wait metrics when instrumented; exact metric names depend on the framework.

Another scenario: an **800 ms JVM GC stop-the-world pause** (or 700 ms pause) briefly stops the app from reading sockets, causing the backend receive window to shrink and HTTP p99 to spike. However, a 700 ms GC pause alone does not explain a 30-second timeout without compounding queue buildup or retries; use traces and time-series data to verify the causal chain.

External dependencies (cache, disk, object storage, SMTP, DNS, remote APIs) can equally stall a handler; a **healthy client→backend network leg** does not rule out network issues on the **backend→dependency leg**. Each dependency connection must be analyzed separately when evidence points there.

## 33. HTTP Headers Received, Body Missing: Separate First Byte from Last Byte

Example streaming API response:

~~~text
HTTP/1.1 200 OK
Content-Type: application/octet-stream
Content-Length: 10485760

<first 1024 bytes>
<no further data for 15 seconds>
~~~

This is **not a "server never responded" case**: status and initial body bytes arrived. Separate:

- **TTFB**: when the first response byte arrives.
- **Time to last byte**: when the full body finishes / stream closes per protocol.
- **Server producer**: is file reading or DB generation slow?
- **Proxy buffering/downstream transfer**: did upstream finish sending while the proxy held it?
- **TCP flow control**: is the client's **receive window** small or zero because the app stopped reading?
- **Content-Length/chunked framing**: did the server send all expected bytes or the terminator?
- **Client deadline/read timeout**: is the timeout *per-read* or for the *entire operation*?

A successful server `write()` does not prove the client received the full body; correlate `bytes_acked`/send-q on the exact socket and take captures on both sides if feasible. **Do not raise HTTP read timeouts indefinitely** to hide a slow producer or application deadlock.

## 34. Return Path, NAT, and Firewalls: Established Handshakes Can Still Break Later

Not every firewall permits a flow forever based purely on the initial SYN. **Stateful NAT/session idle timeouts**, asymmetric routing, topology failovers, firewall revalidation, or appliance bugs can disrupt payload or response traffic after a connection is established.

Example:

~~~text
Before NAT:
client 192.0.2.10:53120 → service 198.51.100.20:443
After SNAT:
gw 203.0.113.80:62001 → service 198.51.100.20:443

Server sees 203.0.113.80:62001, not original client tuple.
~~~

**Do not filter for host 192.0.2.10 on the server and conclude no flow exists.** Check **NAT mappings/state, firewall logs, effective bidirectional routes, cloud SG/NACL rules, and captures on the same leg before/after NAT**. A successful TCP handshake followed by dropped request data after minutes of idle hints at **state expiration**, which must be confirmed against **connection reuse + firewall/NAT state** rather than blindly changing conntrack timeouts.

**Never flush conntrack or open Any/Any rules**, as doing so can drop active sessions and create a security policy bypass.

## 35. Isolated Lab Practice: Three Outcomes Sharing the Same TCP Handshake

We build a lab **binding strictly to 127.0.0.1:18080** to distinguish three scenarios:

1. **/fast**: TCP established, HTTP request read, and 200 response returned immediately.
2. **/slow**: TCP established, request parsed, but the handler sleeps **8 seconds** before sending headers; a client with a **3-second** deadline times out.
3. **/headers-first**: server sends HTTP 200 headers first, waits **8 seconds**, and only then writes the body; the client sees status 200 but cannot complete reading the body before the deadline.

This lab is **plaintext HTTP over loopback**, deliberately omitting TLS, proxies, and NAT. That isolation is **intentional**: it isolates an **application stall after TCP** before comparing against complex production paths. Do not bind 0.0.0.0, and never run the lab on a production host or production port.

Diagram:

~~~mermaid
sequenceDiagram
    participant C as curl localhost
    participant K as Kernel TCP
    participant A as Demo HTTP handler
    C->>K: TCP SYN
    K-->>C: SYN-ACK
    C->>K: TCP ACK + GET /slow
    K->>A: Socket accepted/read
    A->>A: Sleep 8 seconds (deliberate lab delay)
    C->>C: Deadline 3 seconds; timeout
    A-->>K: Tries to send HTTP 200 after deadline
    Note over C,A: TCP connection setup was successful
~~~

Do not mistake the lab's `sleep` for every real-world wait: in production, the stall may be **DB pool acquire, DNS, locks, GC, or a proxy queue**; the lab demonstrates the proof methodology.

## 36. Lab HTTP Server Using the Python Standard Library

Create **slow_http_lab.py in your isolated lab directory**, not inside any production module directory:

~~~python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import time

HOST = "127.0.0.1"
PORT = 18080

class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        start = time.monotonic()
        self.log_message("handler start path=%s", self.path)

        if self.path == "/slow":
            time.sleep(8)
            body = b"slow done\n"
        elif self.path == "/headers-first":
            body = b"hello"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.flush()
            time.sleep(8)
            try:
                self.wfile.write(body)
            except (BrokenPipeError, ConnectionResetError):
                self.log_message("client closed before body")
            return
        elif self.path == "/fast":
            body = b"fast done\n"
        else:
            self.send_error(404, "Lab path not found")
            return

        self.send_response(200)
        self.send_header("Content-Type", "text/plain")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
            self.wfile.flush()
            self.log_message(
                "handler finished in %.3f s",
                time.monotonic() - start
            )
        except (BrokenPipeError, ConnectionResetError):
            self.log_message("client closed before response")

if __name__ == "__main__":
    server = ThreadingHTTPServer((HOST, PORT), Handler)
    print(f"Lab HTTP server listening on {HOST}:{PORT}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
~~~

**Note:** `ThreadingHTTPServer` serves concurrent requests on separate threads; `/slow` simulates a slow handler, **not** a full accept queue or blocked event loop. A timed-out client closes the connection before the server writes, producing the **BrokenPipeError** already caught in the lab. This demo lacks TLS, auth, production logging, and security hardening; run it only on isolated loopback.

## 37. Run Two GET Tests Sharing the Same Successful TCP Connect

In the first lab terminal:

~~~bash
python3 slow_http_lab.py
~~~

In the second lab terminal, bypassing proxies strictly for loopback:

~~~bash
# Fast control: normal TCP + HTTP 200
curl --noproxy '*' --http1.1 -v \
  --connect-timeout 2 --max-time 3 \
  http://127.0.0.1:18080/fast

# Slow: handler waits 8 seconds, client deadline 3 seconds
curl --noproxy '*' --http1.1 -v \
  --connect-timeout 2 --max-time 3 \
  http://127.0.0.1:18080/slow
~~~

Expected results:

| Scenario | TCP Connection | Server Handler | Client |
| --- | --- | --- | --- |
| /fast | Established fast | Reads request, returns body immediately | HTTP 200 + body |
| /slow | Established fast | Starts, waits 8 seconds | Times out after ~3 seconds, no response yet |
| /headers-first | Established fast | Sends headers then waits 8 seconds for body | Sees HTTP 200, body incomplete before deadline |

These are **expected outcomes** that can vary slightly with OS scheduler, curl version, and lab environment. Do not run stress loops or expose the server on all interfaces; one request per endpoint suffices.

## 38. Loopback Capture to Prove the Request Reached the TCP Stack

In a lab terminal with capture privileges, capture **localhost port 18080 traffic** with a bounded packet count:

~~~bash
sudo tcpdump -i lo -nn -tttt -s 256 -c 100 \
  'tcp and host 127.0.0.1 and port 18080'
~~~

Run **/fast** then **/slow** from the second terminal. To save a PCAP for offline lab analysis (into an already prepared directory):

~~~bash
sudo tcpdump -i lo -nn -s 256 -c 120 \
  -w /approved/lab/slow-http.pcap \
  'tcp and host 127.0.0.1 and port 18080'
~~~

**lo** is loopback on Linux; Windows/macOS use different capture interfaces and tools. Some OSes apply TCP offload or cooked capture headers that cause unexpected checksums or packet sizes in PCAPs, so **never diagnose root cause from a single bad-checksum flag**. If packets are missing in a PCAP, check **capture loss, interface/namespace, BPF, snaplen, and timestamps**.

With **-s 256**, long headers or bodies may be truncated; this lab uses tiny payloads and plaintext HTTP to keep observation clear. On encrypted production HTTPS, ciphertext must not be interpreted as HTTP plaintext.

## 39. Analyzing Lab Results and Framing an Accurate Conclusion

A matching observation sequence:

~~~text
t0       C → S: SYN
t0+1ms   S → C: SYN,ACK
t0+1ms   C → S: ACK
t0+2ms   C → S: HTTP GET /slow
t0+3ms   S → C: ACK request bytes
t0+3s    Client logs operation timeout
t0+8s    Handler attempts response, connection may already be closed
~~~

**Evidence-backed inference:** the TCP handshake completed, the request bytes were ACKed by the server TCP stack, the backend app logged entering the handler, the handler deliberately slept for 8 seconds, and the client deadline was 3 seconds. **The direct mechanism in the lab is handler execution exceeding the client deadline.** This is not evidence of TCP packet loss.

If you do not observe the app log starting or the PCAP showing the GET, **do not** copy the conclusion above; verify the actual server process, BPF, app request, HTTP proxy, socket state, and capture drops. When `/headers-first` returns status early while the body lags, **distinguish header-arrival time from full-body completion time**.

## 40. Controlled Counterfactuals: Move the Wait Location While Keeping TCP Handshake Intact

Alternative hypotheses can be reproduced **by design in an authorized lab** by shifting where delay is injected:

| Delay Location | TCP 3-Way Handshake | Distinguishing Trace |
| --- | --- | --- |
| Inside handler before response | Usually OK | Server handler starts; high TTFB |
| After sending headers | OK | Client gets status; body incomplete |
| Before app accept/read | Handshake can succeed | Accept/Recv-Q rises; handler never starts |
| Inside proxy upstream queue | Client→proxy OK | High proxy pending; backend never sees request |
| Inside DB connection pool | Client→backend OK | Handler span shows high DB acquire wait |
| During TLS handshake | TCP OK | ClientHello/ServerHello/alert/timing anomalies |
| On response network path | Initial TCP OK | Server sends data; client misses/doesn't ACK or retransmits |

Never induce **packet drops, firewall rejects, thread pauses, or container kills in production** to test a hypothesis. Use test environments and synthetic traffic, changing **one variable at a time** with before/during/after measurements and abort criteria.

## 41. Combining Multiple Measurement Sources on the Same Request

A practical runbook correlates:

| Source | Example Evidence | What Layer It Constrains |
| --- | --- | --- |
| Client exception | Read timeout at 30 s, R-042 | Client failed to finish request before deadline |
| curl timing | TCP 15 ms, TLS 40 ms, TTFB 30 s | Long wait after TLS; leg still unknown |
| Client-leg PCAP | 3-way handshake + request bytes + ACK | Peer TCP stack ACKed bytes |
| Proxy access log | Route matched, upstream_host backend-b | Proxy selected a target |
| Proxy metrics | Upstream pending 0, TTFB 29 s | Proxy queue less likely, though check exact semantics |
| Proxy→backend PCAP | Request bytes ACKed by backend | Bytes reached backend TCP stack |
| Backend request trace | Handler started R-042; DB wait 28 s | Points to dependency on the critical path |
| DB pool metrics | Active=max, pending spikes | Resource bottleneck to investigate |
| Server response capture | Response sent before/after client deadline | Separates app stall from return path |

Crucially, correlate **the same request, same target/backend, and same time window**. If client request R-042 went to backend-b while you inspect traces on backend-a, concluding "backend never received the request" is false. Across captures on different hosts, account for clock skew, timezone, sampling, and packet drops; never subtract cross-host timestamps directly to claim one-way network delay unless NTP accuracy is verified.

## 42. Ask Falsifying Questions Rather Than Confirmation-Bias Searching

A hypothesis of **"network congestion between proxy and backend"** predicts observations such as:

- Elevated TCP RTT, retransmissions, or ACK delays on the proxy→backend leg during the window.
- One capture shows data transmitted while the peer capture misses it or sees anomalous delay.
- NIC, qdisc, CNI, route, or firewall metrics showing drops or queueing.

**Strong disconfirming evidence:** both capture points prove request and response data crossed that leg promptly with normal TCP ACKs, while the application trace shows the handler waited 20 seconds on the DB before generating a response. At that point, **proposing NIC or MTU changes makes no sense**.

Conversely, the hypothesis **"backend handler is slow"** is weakened if the backend **never received the request bytes** and the proxy reports upstream pending pool overflow. Pivot the line of inquiry rather than clinging to an assumption simply because you invested time pulling logs.

## 43. Breakdown Template for Timestamps Within One Operation

For a non-retried request with sequential spans, you can construct:

~~~text
T0  client starts HTTP operation
T1  DNS complete
T2  TCP connect complete
T3  TLS established
T4  request fully sent (client-side)
T5  proxy forwards upstream (backend leg)
T6  backend handler starts
T7  dependency completes
T8  backend response starts
T9  proxy sends downstream response
T10 client has complete body
~~~

**Do not assume every milestone exists cleanly**: streaming overlaps upload, handler, and response; HTTP/2 multiplexing interleaves timestamps; retries create multiple T5–T9 cycles; proxy buffering reorders stages. On real traces, inspect the **critical path** of a single operation rather than subtracting aggregated p99 quantiles.

| Interval | Diagnostic Question |
| --- | --- |
| T0→T2 | DNS, route/proxy choice, TCP connect |
| T2→T3 | TLS handshake, cert/SNI/ALPN |
| T3→T4 | Client scheduling, body upload, HTTP framing |
| T4→T5 | Proxy parsing, routing, pending queue, connection pool |
| T5→T6 | Backend TCP delivery, accept, parsing, worker queue |
| T6→T8 | Handler, DB, GC, locks, external dependencies |
| T8→T10 | Proxy/client receive, TCP response path, body streaming |

For milestones measured on **different hosts**, cross-host intervals suffer from clock skew. Intervals measured **inside the same host/span** are far more trustworthy for duration math. Label every milestone as **directly observed** versus **inferred**.

## 44. Compare Healthy and Failing Cohorts to Avoid Misconfiguration Blame

When an incident hits only certain clients or Pods, compare against a control cohort:

~~~text
Failing:
  Source: zone-a
  TCP: Client→Ingress established 12 ms
  TLS: Finished 52 ms
  Proxy backend: backend-v2-pod-3
  App: no response in 15 s

Healthy:
  Source: zone-a
  TCP: Client→Ingress established 13 ms
  TLS: Finished 53 ms
  Proxy backend: backend-v1-pod-2
  App: response in 120 ms
~~~

A difference in **backend version/Pod** yields a sharper hypothesis than "the whole WAN is slow," yet it **still does not prove a code bug**: host node, CNI route, DB pool, or backend target policies may also differ.

A comparison is valid only when controlling for **method/path, request body size, authorized auth identity type, DNS/IP family, proxy path, region, and comparable load**. Never use a synthetic `GET /health` to dismiss failures on a large-upload or transactional `POST /orders`.

## 45. Case A — TCP to HTTPS Succeeds, TLS PKIX Fails

**Context:** A Java client makes an HTTPS call to ingress. Client PCAP shows SYN/SYN-ACK/ACK in 5 ms plus ClientHello and ServerHello. Java throws **SSLHandshakeException: PKIX path building failed**; backend HTTP access logs show no request.

**Analysis:** TCP established proves only the client→ingress leg. Failure occurred in the **client TrustManager** while validating the certificate chain, **before an HTTP request could ever be sent**. Absence of backend handler logs is expected.

**What to prove:** Which JVM, TLS provider, effective truststore/CA, SNI, certificate chain/expiry, actual endpoint IP, and client TLS alert. Another browser succeeding does not prove the JVM uses the same truststore or proxy.

**Do not:** widen TCP/443 firewall rules, install a trust-all manager, pass insecure flags, or import an unapproved leaf cert. **Proper fix:** correct the CA/chain/truststore or SNI/hostname binding via the security owner.

## 46. Case B — TCP Connection Already Exists, Client Never Sends Request

**Context:** A Java HTTP client pool holds an established socket. A user calls `/checkout` and times out after 2 seconds; client→proxy PCAP over that window shows no HTTP application bytes, and the proxy has no request ID. Client runtime logs show the request waiting on **HTTP connection pool / executor scheduling**.

**Strong hypothesis:** The request never left for the TCP leg; the bottleneck is **client-side queueing, pooling, or concurrency**, not an unresponsive backend. Because TLS encryption and HTTP/2 multiplexing hide plaintext, absence of plaintext HTTP in PCAP alone is insufficient—correlate client metrics and traces.

**Verification:** Pool active/idle/pending/acquire latency, client event loop or worker queue, request ID emission, and TCP send bytes. If the client never emitted an attempt, the backend cannot log it.

**Do not:** raise server read timeouts or disable TLS to test; fix pool leaks, scheduling, and stream/connection caps matched to capacity.

## 47. Case C — Incomplete POST Content-Length, Server Waits for Body

**Context:** A `POST /upload` specifies Content-Length **1,048,576 bytes**. The client transmits **262,144 bytes** and stalls because the upload producer blocked; the server TCP stack ACKs what arrived. No handler completion occurs, and the client reports a timeout.

**Mechanism:** The HTTP parser or proxy request buffer is **waiting for the missing body**, even though both the TCP handshake and partial data ACKs succeeded. Application business logic **may not have started yet**.

**Inspect:** Content framing (Content-Length/chunked), bytes the client actually sent vs bytes the proxy forwarded, client upload/body producer, **Expect: 100-continue**, and server parse/body-read logs.

**Do not conclude:** the server database is slow when the request body is incomplete, or alter TCP window scaling before checking the sender/client upload context.

## 48. Case D — Ingress Upstream Pool Full, Backend Never Sees Request

**Context:** Client→ingress TCP/TLS establishes in 20 ms; ingress parses `GET /orders`, **upstream_rq_pending_active** spikes, and **pending overflow** climbs. The backend service is idle with no matching handler logs; the proxy returns HTTP 503/504.

**Candidate mechanism:** Requests are held or rejected inside the **proxy connection/stream pool or circuit breaker** without being dispatched to the backend. Note that upstream pools can also fill up *because* **a slow backend holds connections open**; establish which came first.

**Verification:** Pending time, active connections/streams, configured limits, selected `upstream_host`/cluster, backend admitted/in-flight/completed counts, retries, and per-try timeout.

**Do not:** raise pool caps endlessly before verifying backend capacity and HTTP/2 stream limits; doing so risks secondary overload.

## 49. Case E — TCP Established, Accept Queue Waiting on Application

**Context:** A Linux HTTP server receives connection bursts. Many clients record TCP connect success and then receive no HTTP response; **LISTEN Recv-Q** sits near the backlog limit, **ListenOverflows/ListenDrops** climb, and the app accept loop stalls periodically.

**Explanation:** The kernel completes handshakes and queues connections **before the process calls accept()**. Connections/requests wait past the client deadline; exact details vary with OS and SYN cookie policy.

**Verification:** `ss -lnt` on the exact port/namespace, accept rate/latency, SYN rate, process thread scheduling, kernel TCP counters, and post-accept request logs. Never rely on a single `ESTAB` snapshot to claim handlers executed.

**Do not:** merely bump `somaxconn` or threads when downstream resources are congested; fix accept loop blocking and apply load shedding with the service owner.

## 50. Case F — Receiver ZeroWindow Because Backend Stopped Reading Socket

**Context:** A proxy sends a POST body over proxy→backend. The backend advertises **TCP Window=0**, causing the proxy sender to halt new payload and emit window probes; backend Recv-Q grows while a Java event loop blocks on slow I/O. No abnormal NIC drops appear.

**Candidate mechanism:** **Application receive backpressure**, not network congestion in transit. TCP flow control prevents the sender from overrunning the receive buffer while the HTTP request goes unread.

**Evidence:** Who sent the window-zero ACK, negotiated window scaling, ZeroWindowProbe/WindowUpdate frames, recv queue, application thread/I/O spans, proxy upstream write duration, and response timeout.

**Do not:** buy more link bandwidth or force the sender to ignore TCP flow control. Fix blocking reads or worker scheduling, and check client timeout behavior after backend recovery.

## 51. Case G — Good TCP Handshake, Request Payload Lost

**Context:** Client→backend TCP handshake succeeds. The client transmits a 16 KiB request body, **retransmissions of the same byte range** climb, and an HTTP read timeout occurs. The receiving server capture misses several segments and the backend never receives the full body.

**Hypothesis:** Data loss or queue drops on the forward path **after TCP establishment**. Keep in mind that server ACKs could also drop on the return path, or captures could drop packets or misinterpret offload—never rely on a single Wireshark retransmission heuristic.

**Verification:** Two-point captures on the **same TCP leg** matching SEQ/ACK/SACK, source/target NIC/qdisc counters, BPF filters and capture drop statistics, retransmission timers, cwnd/rwnd, routes, and firewalls.

**Do not:** raise HTTP timeouts as a permanent fix or tune the DB when the app has not received the full request.

## 52. Case H — Backend Sends Response, Return Path Loses It

**Context:** The backend handler finishes in 30 ms; backend PCAP confirms TCP response data left the interface. Client PCAP shows no response, and the client times out at 5 seconds. Both captures have synchronized clocks on the same leg (or confirmed proxy/NAT mappings).

**Candidate mechanism:** Response packet loss, ACLs, return routing, NAT translation error, or proxy buffering/drop between observation points. **Backend code is not the primary suspect** once the response appears cleanly on the appropriate egress capture.

**Verification:** Response SEQ and client ACK, server send-q/retransmits, proxy upstream receive/downstream transmit, NAT state, effective return route, firewall/SG/NACL/CNI counters, and capture drops.

**Do not:** restart the JVM or enlarge the DB pool simply because the client saw no response; isolate the response hop first.

## 53. Case I — Backend DB Pool Exhausted, Proxy Is Only the Victim

**Context:** Proxy waits 3 seconds for upstream headers and returns 504. Backend traces for the same request ID show the handler started and spent **2.9 seconds** waiting to acquire a DB connection; the DB pool sits at active=max with rising pending waiters while the query executes in 6 ms. Proxy→backend TCP RTT is steady at 7 ms.

**Direct mechanism:** The request stalled **waiting for a DB pool resource**, leaving the handler unable to reply before the proxy deadline. Proxy pending connections may rise secondarily because upstream connections stay tied up longer.

**What to measure:** DB pool acquire wait/timeouts, transaction connection hold time, active DB sessions/locks, backend in-flight requests/threads, retry rate, and true client operation volume.

**Do not:** raise proxy timeouts and retry counts arbitrarily, which amplifies DB load. Have the owners fix transaction lifecycle and pool sizing, and verify both p99 and timeout rates.

## 54. Case J — JVM GC or Event-Loop Lag Delays the Response

**Context:** A backend Pod experiences 800 ms Java GC stop-the-world pauses, or a blocked event loop on filesystem calls; TCP is established and the request is ACKed, yet the backend emits no response during those windows. Both p99 latency and 504s spike precisely during the pauses.

**Candidate mechanism:** The app is unscheduled or cannot process work in time, potentially compounded by queue buildup and retries that extend the outage longer than the pause itself. **Low node-average CPU** does not rule out a saturated single-core event loop or cgroup CPU throttling.

**Evidence:** Authorized Java GC/safepoint events or event-loop lag metrics, per-Pod CPU/throttling, thread/worker queues, request trace spans, proxy upstream timing, and TCP recv/send queues.

**Do not:** disable GC, blindly enlarge heap, or restart the whole cluster without separating memory pressure, blocking calls, and downstream dependencies.

## 55. Case K — HTTP 200 Headers Arrive First, Body Stalls

**Context:** The client gets HTTP 200 status in 100 ms, then downloading the 10 MiB response stalls at byte 4096 until the 30-second deadline. The backend already sent headers, while either a storage file reader slowed down or the client advertised a tiny/zero receive window.

**Avoid calling it:** "the server gave zero response" in an absolute sense; **headers and part of the body arrived**. Isolate missing **time to last byte**, factoring in streaming, Content-Length, and chunked framing.

**Verification:** Server file-read spans and write pacing, proxy upstream/downstream byte counters, client TCP advertised rwnd, NIC retransmissions, content body length, and client read loop. If server TCP transmitted all bytes and the client stopped ACKing, pivot to return path/receiver; if the server has not produced bytes to write, investigate the producer/storage.

**Do not:** change DNS TTL or add TCP routes when TCP/TLS/HTTP already succeeded initially.

## 56. Case L — HTTP/2 Streams Congested Over Healthy TCP

**Context:** A proxy uses HTTP/2 to the backend: only **two TCP connections are ESTAB**, TCP RTT is 5 ms with zero retransmissions, yet **800 active streams** and 300 pending streams hit the max concurrent stream cap. A POST stream receives no timely `WINDOW_UPDATE`, and gRPC deadlines expire.

**Candidate mechanism:** HTTP/2 **stream concurrency, flow control, or scheduling**, not TCP path congestion. A single TCP connection carries many streams, so low socket counts easily mislead operators.

**What to measure:** HTTP/2 SETTINGS, active/pending streams, connection/stream flow-control windows, RST_STREAM/GOAWAY frames, gRPC deadlines, proxy queues, and backend read behavior.

**Do not adjust:** TCP socket backlogs or MTU before ruling out L7 stream flow control. Inspect provider HTTP/2 logs rather than expecting TLS-encrypted PCAPs to show plaintext frames.

## 57. Case M — gRPC Retries Burn the Entire Deadline Despite Fast TCP

**Context:** Client RPC deadline is 15 seconds. Proxy per-try timeout is 5 seconds with two retries; all three upstream attempts complete TCP connect quickly, yet backend responses are slow. The client eventually receives **DEADLINE_EXCEEDED**, while some backend tasks keep running after client cancellation.

**Mechanism:** The total RPC budget is consumed by multiple attempts, backend work, and queueing—not a 15-second TCP connect timeout. **Retry amplification** generates extra load, holding backend requests longer and triggering secondary 503/504 errors.

**What to measure:** Logical operation ID vs individual attempts, retry policy, per-try timeout, backend execution/cancellation propagation, grpc-status/trailers, HTTP/2 stream resets, and idempotency. Fast TCP establishment on one attempt does not validate other attempts.

**Do not:** increase retries on non-idempotent POST/payment calls or raise deadlines blindly; fix the underlying bottleneck and retry budget.

## 58. Case N — Idle TCP Connection Evicted by NAT/LB

**Context:** A client HTTP connection pool holds an ESTAB TCP socket idle for 20 minutes while NAT/LB session state expires. The first request after idle fails with RST or timeout; the second request opens a fresh connection and succeeds.

**Candidate mechanism:** **Stale pooled connection after idle**. The TCP 3-way handshake **succeeded 20 minutes earlier** and will not appear in a PCAP captured around the failing request. Separate stale pool state and session TTLs from the active data path.

**Verification:** Idle duration, NAT/LB session timeout/state logs, keepalive/pool eviction settings, pre/post TCP 5-tuple, RST source/timestamp, and success on a new connection.

**Do not:** tweak system-wide TCP keepalives or flush conntrack arbitrarily; align pool idle eviction with NAT/proxy timeouts through approved change control.

## 59. Case O — Service Mesh Sidecar Cannot Reach Upstream

**Context:** A Java app connects to its localhost sidecar over HTTP/TCP and succeeds. The sidecar returns 503 **no healthy upstream**, while Java logs show only that TCP was available. The backend sees no request.

**Direct mechanism:** The sidecar/ingress **has no eligible upstream endpoint** or rejected the route/subset/mTLS policy—not a client→sidecar TCP handshake fault. A downstream L7 hop failed despite a healthy local socket.

**What to measure:** Envoy `response_code_details`/flags, xDS/EndpointSlice readiness, Service DNS, subset labels, selected cluster, mTLS certificates/identity/authorization, and sidecar→backend upstream connections.

**Do not:** delete NetworkPolicies or disable mesh mTLS to "test"; fix endpoint discovery or policy via the owning team.

## 60. Case P — Backend Fails Only When One TLS Terminator Is Picked

**Context:** An HTTPS FQDN maps to two ingress targets. Client TCP handshakes succeed to both, yet one target carries an incorrect certificate SAN/SNI binding or lacks ALPN h2 support; requests intermittently fail before HTTP/2 handling.

**Candidate mechanism:** **TLS termination configuration drift**, not TCP connectivity. Looking solely at TCP SYN/ACK cannot distinguish the two targets.

**Verification:** Actual backend/VIP IP hit, SNI/ALPN offers and selection, peer certificate chain/hostname validation, per-target ingress logs, and certificate rollout history. Under TLS 1.3, PCAPs often hide plaintext certificates.

**Do not:** disable hostname verification or enable weak ciphers; fix the misconfigured target's certificate/config and validate fresh TLS connections.

## 61. Case Q — IPv4 and IPv6 Behave Differently After Handshake

**Context:** An FQDN publishes both A and AAAA records. Over IPv4, HTTP completes; over IPv6, the TCP 3-way handshake to the LB completes, yet the IPv6 backend route or TLS/SNI target mapping is misconfigured and requests time out.

**Hypothesis:** Dual-stack endpoint mapping, return routing, IPv6 firewalling, PMTU, or backend target selection differs. **An IPv6 TCP handshake established on the LB does not prove the backend received the request.**

**Verification:** Actual address family/IP selected by the app, per-leg IPv4/IPv6 captures, DNS cache, LB listener/route/target group, ICMPv6 Packet Too Big, and HTTP status. Do not test only IPv4 and declare the service healthy.

**Do not:** disable IPv6 node-wide, delete AAAA records, or alter default routes to mask the issue; fix the dual-stack configuration properly.

## 62. Case R — Application Deadlock After Request Bytes Are ACKed

**Context:** Proxy→backend TCP is established, the backend ACKs a small GET in full, and **handler logs start**, yet no response follows. Thread dumps show two threads deadlocked on locks in a cycle; app metrics show rising active requests, low CPU, and a healthy DB pool.

**Candidate mechanism:** **Application deadlock or lock contention**, not packet loss or accept failures. The TCP stack has no visibility into locks held between application threads.

**Verification:** Authorized thread dumps at matching timestamps, lock graph and blocked durations, handler request ID, proxy timeout, absence of NIC retransmissions, and healthy control requests to another Pod. One snapshot thread dump might catch normal transient blocking; look for **progression over time or confirmed deadlock cycles**.

**Do not:** open firewalls, raise MTU, or reboot the entire cluster before capturing diagnostics and obtaining approval. Fix lock ordering/concurrency or roll back the offending release with regression verification.

## 63. Decision Tree: TCP Handshake Succeeded—Where Did It Stop?

~~~mermaid
flowchart TD
    A["Client timeout / no response received"] --> B["Record request ID, t0, exception, actual IP/proxy"]
    B --> C{"TCP handshake proven on the actual leg?"}
    C -->|Not yet| D["DNS, route, SYN/SYN-ACK, NAT, capture quality"]
    C -->|Yes| E{"HTTPS: TLS complete and peer verified?"}
    E -->|No| F["ClientHello/ServerHello, PKIX/SNI/ALPN, mTLS"]
    E -->|Yes or plaintext HTTP| G{"Client sent full request bytes?"}
    G -->|No| H["Client queue/pool, body upload, Expect 100, HTTP/2 streams"]
    G -->|Yes| I{"Proxy forwarded upstream attempt?"}
    I -->|No| J["Proxy pending, route, no healthy backend, local reply"]
    I -->|Yes| K{"Backend received and read request?"}
    K -->|No| L["TCP data/ACK, accept queue, Recv-Q, window, CNI"]
    K -->|Yes| M{"Backend handler built/sent response?"}
    M -->|No| N["Worker/event loop, DB pool, GC, locks, dependencies"]
    M -->|Yes| O{"Client received full response?"}
    O -->|No| P["Return route, NAT, proxy buffering, response TCP rwnd"]
    O -->|Yes| Q["HTTP/gRPC status, body framing, business outcome"]
    D --> R["Compare two capture points + counters in same time window"]
    F --> R
    H --> R
    J --> R
    L --> R
    N --> R
    P --> R
    Q --> R
    R --> S["Proven mechanism / gaps / owner / rollback"]
~~~

The **TCP handshake OK** branch may refer only to a **front-facing load balancer**, while the backend leg never established TCP at all. Apply this tree to the **specific leg under inspection**. Missing logs at a layer may reflect **logging gaps or sampling**, not proof that traffic never arrived.

## 64. 24-Step Practical Runbook: Client to Database

1. **Record the user-visible symptom**: timeout before headers, stalled body, HTTP 503/504, reset, gRPC deadline, or application error.
2. **Record t0/t_end, configured deadline**, method/path, request/response size, user cohort, DNS IP family, and request ID.
3. **Pick an equivalent control case**: same source, FQDN/actual IP, proxy, route, auth scope, and request size.
4. **Draw the real topology**: DNS, client, VIP/LB, proxy/sidecar, backend, DB/remote service, and return path.
5. **Determine the client's actual socket destination**: direct to origin, HTTP proxy, or sidecar.
6. **Check DNS and routing** from the source namespace/host; note A/AAAA records, caches, or proxy-side resolution differences.
7. **Verify TCP connect with proper tools**: `ss`/`Test-NetConnection` and PCAP showing SYN/SYN-ACK/ACK for new connections.
8. **Note connection reuse**: did this request emit a new SYN or reuse HTTP/1.1 keep-alive / HTTP/2?
9. **If HTTPS, verify TLS**: ClientHello/ServerHello, SNI, certificate, ALPN, mTLS, and alerts.
10. **Measure curl stage timings**: remember DNS/connect/TLS/TTFB/total are cumulative; note proxy, redirects, pooling, and tool version.
11. **Prove the client sent the request**: app logs, HTTP tracing, and TCP/TLS record timing; never equate an ACK with handler execution.
12. **For POST/streaming**, inspect Content-Length/Transfer-Encoding, bytes sent, `Expect: 100-continue`, and per-stream flow control.
13. **Check proxy response origin**: local 503/504 reply vs backend status, selected `upstream_host`, route, and retry attempt index.
14. **Check proxy pool metrics**: connection/stream concurrency, pending/overflow, upstream connect timeout, response timeout, and retry budget.
15. **Isolate the exact proxy→backend TCP leg**: pre/post-NAT 5-tuples, Pod/node, CNI interface; run bounded captures if needed.
16. **Inspect SEQ/ACK/SACK and TCP states**: retransmissions/RTO, cwnd/rwnd, ZeroWindow, send-q/recv-q; check capture drops and clock skew.
17. **Inspect backend listener/accept**: listening port, LISTEN Recv-Q, ListenDrops/Overflows, process CPU, and accept latency.
18. **Prove backend app read the request**: handler start / request ID, HTTP parser/body completeness, queue wait, and event-loop lag.
19. **Inspect backend worker limits**: active/total threads, queue/in-flight depth, per-core CPU and cgroup throttling, lock contention, and GC.
20. **Inspect dependency spans**: DB acquire vs query, cache, disk I/O, remote HTTP/gRPC, DNS, and service discovery.
21. **If the backend sent a response, trace it across hops**: backend TCP egress, proxy upstream receive, proxy downstream send, client receive, and body completeness.
22. **Align cohorts and time windows**: client outcomes, proxy attempts, backend completions, retries, TCP counters, and latency histograms with clear denominators.
23. **Write an evidence- and counterfactual-backed conclusion**: separate direct mechanism, root cause, amplifiers, gaps, and limitations.
24. **Propose approved remediation with rollback**, verify with the exact failing request from the affected source, then stop debugging/captures and retain/purge data per policy.

**Not every step is needed every time**: once you prove a request never left the client pool, stop investigating network/server branches and focus on the client; if TLS PKIX failed, do not collect full payload PCAPs. A good runbook **minimizes intrusive probes** while proving the mechanism cleanly.

## 65. Evidence Matrix: Where Is the Wait?

| Co-Occurring Observations (Same Request) | Primary Candidate | Disconfirming Evidence to Check |
| --- | --- | --- |
| TCP established, TLS ClientHello then alert | TLS negotiation/trust/identity | TLS logs/proxy cert/SNI, not the DB |
| Client pool pending, no new attempt | Client-side connection/stream queue | Pool acquire metrics, app logs |
| Partial POST body ACKed, bytes still missing | Upload/frame/body producer/flow control | Actual body length, Expect/100, proxy buffering |
| High proxy pending, backend sees no request | Proxy pool/route/endpoint | Backend capacity, upstream attempts, local reply |
| High LISTEN accept queue | Server accept/scheduling | App accept loop, connection churn, SYN counters |
| High backend Recv-Q, rwnd zero | Server not reading socket | Event loop/worker/I/O; flow-control direction |
| TCP retransmissions after handshake | Loss/delay/reorder/ACK path | Two-point captures, offload, drop stats |
| High backend handler DB acquire wait | DB pool / transaction holding | DB active/pending, query vs acquire timing |
| GC pause coincides with p99 spike | JVM scheduling | GC and worker traces, queue wait |
| Backend sends response, proxy misses it | Return path, proxy transport, capture gap | Response SEQ/ACK on both sides |
| Proxy gets response, client body stalls | Downstream transfer / client flow control | Client rwnd, proxy buffering, body length |
| Healthy TCP, gRPC deadline expires | L7 RPC/stream/queue/backend | HTTP/2 ALPN/stream status, RPC spans |

**A single metric does not equal root cause.** For example, rising proxy pending requests could come from an undersized pool limit **or** a slow backend DB holding active connections open; determine **which rose first and where limits sit**. Likewise, zero NIC drops on one server does not rule out CNI or policy drops in another namespace.

## 66. Misconceptions That Misdirect Diagnosis Across Layers

| Hasty Conclusion | Distinction Needed |
| --- | --- |
| "TCP port open means the HTTP endpoint is healthy." | TCP connect does not verify TLS/HTTP/handlers |
| "SYN/SYN-ACK/ACK proves the app accepted and read." | Kernel handshake differs from app accept/read |
| "ACKing the request means the server finished handling it." | ACK confirms only TCP byte sequence receipt |
| "PSH means the application had to read immediately." | TCP PSH carries no application callback guarantee |
| "`ss ESTAB` means a new request was sent." | Connection pooling / HTTP/2 reuse |
| "No SYN near timeout means client never connected." | Reused TCP connections had their SYN earlier |
| "Client got HTTP 504 means nobody responded." | Proxy already returned an HTTP response |
| "HTTP 200 headers means the body completed." | Body streaming/framing can still stall |
| "Read timeout means firewall blocked TCP connect." | May be waiting on TLS/headers/body after TCP |
| "TLS ClientHello in PCAP means server verified." | ServerHello/cert/alerts may still fail |
| "Browser opens HTTPS so JVM must trust the CA." | Truststores, providers, proxies, and SNI differ |
| "`curl -k` succeeding proves TLS is fixable." | It disables validation and changes security semantics |
| "HTTP/2 has two TCP sockets so the server is idle." | Many streams share one connection |
| "TCP ZeroWindow means the network is dropping packets." | Receiver app is not draining the socket |
| "Wireshark retransmission shows which router dropped." | It is an annotation heuristic; two captures needed |
| "Server `write()` succeeded means client received it." | Bytes may sit in kernel/proxy/NAT buffers |
| "Node CPU 40% means backend isn't saturated." | Single core, cgroup throttling, thread/DB queues |
| "10 ms DB query means DB isn't involved." | Acquire wait, locks, transaction hold time |
| "High proxy pending means proxy is misconfigured." | Slow backend may be holding connections open |
| "HTTP retry equals TCP retransmission." | Request retry vs TCP segment retransmission |
| "Client p99 minus backend p99 equals network p99." | Quantiles cannot be subtracted across different cohorts |
| "No backend logs means zero TCP packets arrived." | Request may have stopped at proxy, or logs sampled |
| "A silent PCAP proves zero traffic occurred." | Filter, namespace, snaplen, capture drops, clock |
| "HTTPS requires full payload capture to debug." | Metadata plus endpoint traces/logs usually suffice |
| "Raising timeouts fixes the problem." | Often only hides queues and prolongs resource holds |
| "Disabling mTLS/EDR/firewall is a harmless test." | Security bypass with wide blast radius |
| "A 200 on `GET /health` proves real POSTs are fine." | Auth, body, and dependencies differ |
| "Increasing retries cuts errors with no downside." | Causes retry amplification and duplicate side effects |

## 67. Investigation Report Template: Separate Observed, Inferred, Unknown

~~~text
Incident ID / UTC window / analyst / approved scope:
Application, environment, method/path, request ID:
User symptom: timeout before headers / partial body / HTTP error:
Client cohort/source IP:port, app/runtime/version:
Hostname, actual DNS A/AAAA, IPv4/IPv6 and SNI:
Explicit proxy/PAC/sidecar, actual TCP destination:
TCP leg A client→proxy: 5-tuple, SYN/ACK, state:
TCP leg B proxy→backend: 5-tuple, NAT translation:
TCP leg C backend→dependency, if relevant:
Client timing DNS/connect/TLS/TTFB/total and tool version:
TLS established? Cert/hostname/ALPN/mTLS status:
HTTP framing/body size/request fully sent?
HTTP/2 stream/connection flow control and gRPC status:
Proxy listener, route, selected upstream_host, attempt:
Proxy local reply? HTTP 503/504 origin and reason:
Proxy pending/active/overflow/connect/response timings:
Backend LISTEN/accept queue/Recv-Q/Send-Q:
Backend handler-started? Matching request ID, trace ID:
Worker/event-loop/CPU per core/GC/locks:
DB connection acquire/query durations and pool occupancy:
External dependency/IO and critical path spans:
Server response write event and packet evidence:
Response path proxy→client: ACK/retrans/rwnd/reset:
Packet capture interface/filter/snaplen/clock/dropped:
Relevant firewall/NAT/route/CNI counters and state:
Healthy cohort comparison and changed variables:
What was observed directly at each hop?
What hypotheses remain inferred or unobserved?
Direct mechanism, possible root cause and amplification:
Minimal approved remediation / rollback / owner:
Post-change same-cohort request result and SLO:
Security: no trust bypass, capture/log retention and redaction:
~~~

### Example Insufficient-Evidence Conclusion

> "Client→ingress TCP 3-way handshake completed and TLS 1.3 established, yet the client received no HTTP response before the 10-second deadline. Proxy access logs recorded `upstream_host backend-b`; currently we lack a proxy→backend packet capture, backend handler trace, or response origin. **There is insufficient evidence to blame either packet loss or an application deadlock.** We need to establish whether the proxy upstream attempt was sent, whether the backend read the request, and whether it generated a response under the same request ID."

### Example Application-Stalled-Handler Conclusion

> "For request R-042, proxy→backend TCP established, the server ACKed all request bytes, and the backend handler started with the same request ID. Application tracing shows a 9.1-second wait to acquire a DB connection, while TCP RTT stayed steady with no abnormal retransmissions at the inspected capture points. The proxy's 10-second upstream response deadline expired and the proxy returned HTTP 504. **The direct mechanism is backend DB-pool wait**, not TCP connect failure. The root cause of holding DB connections remains under investigation."

### Example Post-Backend Disrupted-Response Conclusion

> "The backend handler completed and backend PCAP shows outbound response bytes; the proxy upstream capture never observed those bytes, with filters, clocks, and drops verified within observation scope. **The anomaly is isolated between backend egress and proxy upstream ingress.** Without intermediate counters, we cannot pinpoint which firewall or routing hop dropped them; cross-check ACLs, return routes, NAT, and add approved intermediate captures."

## 68. Layer-Accurate Remediation and Acceptance Without Shifting the Bottleneck

| Evidence-Backed Mechanism | Owner-Led Fix Direction | What to Avoid |
| --- | --- | --- |
| TLS PKIX/SNI/mTLS failure | Fix chain, truststore, cert binding/identity | Trust-all, insecure TLS, disabling mTLS |
| Client never sent request | Fix client pool/executor/queueing | Only restarting backend |
| Missing HTTP body | Fix upload producer/framing/proxy buffering | Lowering timeouts to hide bug |
| Proxy pending/overflow | Tune pool/streams/retries/concurrency limits | Unlimited pools into overloaded backend |
| Backend accept queue | Fix accept loop, scheduling/churn, backlog after measuring | Blindly bumping all TCP sysctls |
| Server ZeroWindow | Fix application reads/worker/I/O | Buying more bandwidth |
| TCP data/ACK loss | Fix path/NIC/qdisc/ACL per two-point captures | Diagnosing from one Wireshark heuristic |
| Return path/NAT state | Fix exact route/ACL/state mapping | Opening Any/Any, flushing conntrack |
| DB pool acquisition wait | Fix transaction lifecycle/pool/DB limits | Raising threads/retries and piling on load |
| GC/event loop/locks | Profile and optimize code/runtime per evidence | Disabling GC, restarting whole fleet |
| HTTP/2 stream flow control | Fix stream concurrency/consumer pacing | Tweaking TCP congestion control first |
| gRPC deadline/retry amplification | Fix critical path/retry budget/idempotency | Unbounded retry increases |
| Slow downstream body | Fix streaming/backpressure/client read | Claiming backend never responded |
| Stale pooled connection | Align pool idle eviction/keepalive and NAT policy | Disabling stateful firewall |
| Sidecar no healthy upstream | Fix endpoint discovery/health/policy | Disabling NetworkPolicy/service mesh |

### Post-Fix Acceptance

1. **The exact previously failing cohort** replays the exact method/path, body size, auth scope, FQDN/proxy/TLS, and IP family.
2. Observe **request bytes sent/read, handler completed, and full body delivered to client**, not just TCP SYN/ACK.
3. Compare **client error/timeout rate, p95/p99 latency, TTFB, and total duration** against a properly denominator-matched baseline.
4. Confirm **proxy pending/retries** did not quietly absorb or mask the error, and backend admission, DB pool, and GC remain stable.
5. Verify **TCP RTT/retransmissions/windows, NIC/qdisc** over the same window if network changes were made.
6. Check **IPv4/IPv6, backend versions, large-payload requests, connection reuse, and failover** where applicable.
7. Ensure **TLS hostname/cert/mTLS, segmentation, firewalls, and audit logs** were never bypassed.
8. Confirm a **rollback plan and owner** in case error rates climb or bottlenecks shift to the DB, CPU, or another proxy.
9. Stop debug/synthetic captures and delete or restrict retention of PCAPs/raw logs per policy.
10. Update the incident report: observed mechanism, proven root cause (if proven), and any remaining UNKNOWN hypotheses.

## 69. Self-Check Exercises and Suggested Answers

### Exercise 1 — Is TCP Success Enough?

Wireshark shows SYN, SYN/ACK, ACK between client and ingress :443 all within 10 ms. The client still hits a read timeout after 15 seconds. What are you allowed to conclude with certainty?

**Hint:** Only that the **TCP 3-way handshake on the client→ingress leg completed**. It does not prove TLS, HTTP, proxy upstream, backend, or the return path. Next step: locate ClientHello, TLS, and HTTP request milestones.

### Exercise 2 — Is HTTP 504 "No Response"?

A client gets HTTP 504 after 10 seconds. Why is saying "there was no HTTP response" inaccurate?

**Hint:** **504 itself is an HTTP response** from a gateway/proxy or backend; determine the **response origin** and upstream timeout cause instead of equating it with a TCP connect failure.

### Exercise 3 — ACK of Request Payload

A PCAP records client payload `seq=1001 len=70`; the server responds `ACK=1071`. Does this prove the `/orders` handler completed?

**Hint:** No. The TCP stack **ACKed bytes up to sequence 1071**, while the app may not have accepted, read, parsed, or handled it yet. Check server request ID / handler logs.

### Exercise 4 — curl Timing Is Cumulative

A direct, non-reused HTTPS curl reports `dns=0.02, tcp=0.05, tls=0.15, ttfb=2.15, total=2.20` seconds. Estimate the wait from TLS completion to first byte?

**Hint:** **2.15 − 0.15 = 2.00 seconds**. Do not sum `0.02 + 0.05 + 0.15 + 2.15`, as curl timings are cumulative and carry caveats around proxies and redirects.

### Exercise 5 — Connect Success vs TLS Failed

`Test-NetConnection :443` succeeds, while Java throws `PKIX path building failed`. Are these results consistent?

**Hint:** Yes. **TCP connect is OK**; **TLS trust validation failed** afterward. Inspect the CA chain, truststore, JDK, and SNI rather than opening firewall rules wider.

### Exercise 6 — No SYN for a New Request

An HTTP/2 client hits `DEADLINE_EXCEEDED` on a request at 10:02, yet the PCAP shows no SYN near that time. Does that prove the client never connected?

**Hint:** No. **HTTP/2 multiplexes over an already-open TCP/TLS connection**; check connection reuse, stream IDs, application request events, and session timestamps.

### Exercise 7 — Client Still Waiting to Send POST Body

Headers with `Content-Length=8192` were ACKed, yet only 4096 body bytes were actually transmitted and the server returned nothing. Which layer do you suspect first?

**Hint:** **HTTP request body producer, framing, Expect: 100, proxy buffering, or TCP flow control**. The server is likely still waiting for the complete body before running business logic.

### Exercise 8 — Expect: 100-continue

A client sends `Expect: 100-continue` followed by no body; proxy logs show 417 or a waiting request. What should you investigate?

**Hint:** The semantics of **100 Continue, proxy/server handling, client wait timer, and final status**; do not blame the TCP handshake or DB before body bytes are even sent.

### Exercise 9 — Proxy and Backend Are Two Separate TCP Legs

`Client:53120→ingress:443` succeeds; `ingress:43188→backend:8080` stays in `SYN-SENT`. May you claim "the backend application couldn't keep up"?

**Hint:** Not yet. The **upstream TCP connect has not completed**, so the backend may never have received any request. Check routes, ACLs, SYN/ACK, return path, and proxy connect timeouts.

### Exercise 10 — Proxy Pending Queue vs Backend Throughput

Ingress pending requests spike while backend handlers take only 20 ms and CPU/DB are idle. Where might the bottleneck sit?

**Hint:** **Proxy upstream pool, concurrency, stream limits, or routing** are strong candidates; compare pending/overflow/active counts, endpoint counts, and admission. Do not raise limits endlessly.

### Exercise 11 — Accept Queue Pressure Despite Healthy TCP

Server LISTEN `Recv-Q` sits near `Send-Q` and `ListenOverflows` climbs; client TCP connects repeatedly succeed yet the app logs no handler entry. What mechanism fits?

**Hint:** The **accept queue or app accept loop** is stalled or overflowing. Check listening port, SYN rate, accept rate/latency, and worker scheduling without confusing the SYN backlog and accept queue.

### Exercise 12 — TCP ZeroWindow

The backend emits `ACK Window=0` as `Recv-Q` grows and its event loop is blocked; the proxy stops sending more POST data. Is WAN TCP congestion proven?

**Hint:** Not at all; **receiver flow control** because the backend stopped draining the socket is the primary candidate. Verify window scaling, ZeroWindowProbes, app reads/worker/I/O, and window direction.

### Exercise 13 — TCP Retransmissions After Handshake

The client connected, sent request bytes, and started retransmitting; server PCAP sees the initial data and ACK, yet the client capture never sees the ACK. Which direction do you suspect, and can you state a final conclusion yet?

**Hint:** Suspect the **ACK return path or a capture gap**, requiring two captures on the same leg, NAT mappings, clock/capture drop checks, and TCP seq/ack inspection; never conclude forward-path data loss solely from client retransmissions.

### Exercise 14 — Backend write() Succeeded

Application logs say writing the response succeeded, yet the client never got the body. Can you assert the response left the server NIC?

**Hint:** No. `write()` may only have copied bytes into the kernel buffer; check **server send-q/`bytes_acked`, packet egress, proxy receive/downstream send, and client rwnd/ACK**.

### Exercise 15 — Database Connection Pool

The backend handler started under the right request ID, DB acquire wait was 2.8 seconds, query execution took 10 ms, and the proxy upstream deadline was 3 seconds. What is the plausible direct mechanism?

**Hint:** The **backend waiting on the DB pool** consumed nearly the entire deadline—not a 2.8-second SQL query. Inspect connection hold times, pending/max pool stats, and proxy timeout/cancellation behavior.

### Exercise 16 — GC Pause and App Timeout

A JVM experienced a 700 ms GC pause right when responses slowed down. Is that sufficient to declare GC caused a 30-second read timeout?

**Hint:** Not yet. A **GC pause could trigger queue or retry backlogs**, but you must measure worker queues, retries, request traces, and timelines; 700 ms does not directly explain 30 seconds.

### Exercise 17 — HTTP 200 Received, Body Incomplete

HTTP 200 headers with `Content-Length=5 MiB` arrive in 80 ms, then downloads stop at 1 KiB for 10 seconds. Which two timing milestones should you inspect?

**Hint:** **Time to first byte** and **time to last byte / body completion**; compare the server producer, proxy buffering, client TCP advertised rwnd, bytes sent/ACKed, and disk/I/O.

### Exercise 18 — HTTP/2 Flow Control vs TCP

The TCP connection is healthy and the TCP advertised window stays open, yet an HTTP/2 stream waits for `WINDOW_UPDATE`. Is raising the TCP socket receive buffer a guaranteed fix?

**Hint:** No. **HTTP/2 flow control** operates independently at the stream and connection levels; investigate consumer reads/pacing, `MAX_CONCURRENT_STREAMS`, and endpoint logs.

### Exercise 19 — gRPC Deadline

An RPC has a 15-second total deadline across 3 attempts of up to 5 seconds each. TCP connect for each attempt takes 10 ms. Is slow TCP connect the root cause?

**Hint:** No; the total deadline was burned by **attempt processing, queueing, and retries**. Measure per-attempt upstream latency, backend work, and grpc-status/trailers.

### Exercise 20 — Stale Connection After Idle

The first request after 20 minutes idle times out consistently; the second request on a fresh connection succeeds quickly. Does the successful TCP handshake 20 minutes earlier prove the idle connection still has valid NAT state?

**Hint:** No. A NAT or LB may **expire idle mappings**; check pool idle age, TCP RST/retransmissions, NAT timeouts, and keepalive/eviction settings.

### Exercise 21 — No Healthy Upstream

A Java app holds an established TCP socket to its local sidecar; Envoy returns `503 No Healthy Upstream`, and the backend logs no request. Which layer should you investigate?

**Hint:** **Sidecar cluster endpoint discovery, health, routes, or subset policy**—not Java TCP connectivity. Inspect xDS/EndpointSlice, `response_code_details`, and upstream attempts.

### Exercise 22 — Unsynchronized TLS Terminators

Two ingress IPs both complete TCP handshakes cleanly, yet only one carries the matching SAN certificate and `h2` ALPN. What should you measure for this intermittent failure?

**Hint:** The actual selected IP/terminator, TLS SNI/ALPN/certificate validation per target, server logs, and certificate deployment state; never disable validation.

### Exercise 23 — IPv6 TCP Works, Yet HTTP Fails

IPv4 HTTP succeeds; IPv6 TCP handshake to the VIP succeeds, yet requests time out because the backend IPv6 route differs. Should you inspect IP families and backend routing separately?

**Hint:** Yes. **IPv6 VIP TCP establishment does not prove a healthy IPv6 backend leg**; compare LB mappings, return routes, ICMPv6 PTB, and upstream targets.

### Exercise 24 — Practicing /slow

In the localhost lab, `curl --max-time 3` requests **/slow** while the handler sleeps 8 seconds. The client hits a read timeout even though TCP established. Write a one-sentence direct mechanism.

**Hint:** "Both TCP handshake and request delivery succeeded in the lab; **the handler slept 8 seconds past the 3-second deadline**, causing the client to abort before any response was produced." Do not blame packet loss.

### Exercise 25 — Practicing /headers-first

The client observes HTTP 200 status yet `curl` still times out fetching the body. What claim does this refute?

**Hint:** It refutes "the server returned zero bytes." **Headers arrived**, shifting the issue to **body completion**; inspect Content-Length, timing, and producer/read behavior.

### Exercise 26 — Comparing Two TCP Legs

Client→proxy retransmission rate is 0, proxy→backend retransmission rate is high, and the proxy returns 504. Which leg should you diagnose first at the network layer?

**Hint:** **Proxy→backend** (or its ACK return path) is the prime suspect. The two legs have independent TCP seq numbers, RTTs, and policies; correlate exact 5-tuples and dual-side captures.

### Exercise 27 — Do Not Subtract p99s

Client p99=3.0 s, backend p99=2.0 s, proxy p99=2.5 s. Can you calculate network p99 = 3 − 2 − 2.5?

**Hint:** No. Percentiles can represent completely different requests, retries, overlapping spans, and denominators. Trace the **critical path using the same trace/request ID** and denominator-aligned histograms.

### Exercise 28 — Writing a Disciplined Conclusion

Client reports a 10-second timeout; front-end PCAP shows TCP handshake and TLS ClientHello, server-side/backend traces are missing, proxy pending metrics are unavailable, and captures lack dropped-packet counters. Write a careful conclusion.

**Hint:** "We observed the front-end TCP handshake and ClientHello, yet **have neither proven TLS Finished, proxy request forwarding, nor backend handler execution**. Current evidence is insufficient to blame network packet loss or an app deadlock. Establish ServerHello/TLS alerts, proxy routing/pending metrics, and upstream leg/handler evidence while checking capture quality before making any configuration changes."

## 70. Key Takeaways

**SYN → SYN/ACK → ACK marks the beginning of a TCP connection, not the answer to whether the application processed the request.** Start diagnosis from the **actual peer IP/proxy**, marking **TCP connect → TLS handshake → HTTP request sent/parsed → proxy upstream forwarded → backend accept/read/handler → dependency completed → response produced → client received full body**. Identify the last milestone **directly observed** and call out everything still UNKNOWN.

**ACKing request bytes does not prove a handler read them**, TCP ESTAB does not mean `accept()` completed, TLS Finished does not mean gRPC succeeded, and HTTP 200 headers do not guarantee the body finished. A single logical request can span multiple TCP legs, multiple HTTP/2 streams, and multiple retries. Match **TCP SEQ/ACK on the exact leg, request ID/trace ID across proxies, and timestamps/latencies with proper semantics**, cross-checking **NIC/TCP counters, proxy pools, backend queues, GC, DB pools, dependencies, and the response return path**. An empty PCAP can stem from BPF filters, snaplen, capture drops, offload, or the wrong capture point; an error status may come locally from a proxy.

**Practicing layered separation** via a safe localhost lab clarifies how the exact same TCP handshake accompanies fast, slow, or headers-first handlers. In production, never alter firewalls, TLS trust, MTU, TCP buffers, retries, DB pools, or process lifecycle by guesswork. Propose only **minimal, owner-approved changes with rollback and exact-cohort acceptance testing**, then protect and purge logs/PCAPs per policy. **Documentation writing and file verification conclude at STEP_4; deep academic review is reserved for STEP_6.**
