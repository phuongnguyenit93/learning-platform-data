# Isolating 502 or 504 Errors Across Proxies and Backends

An API returns `502 Bad Gateway` when users log in, while the exact same URL occasionally returns `504 Gateway Timeout` after roughly 30 seconds. The network team sees TCP/443 reaching the proxy and suggests raising the timeout. Meanwhile, the application team sees the backend returning HTTP 200 in an isolated test and concludes the proxy is at fault. Both observations **may be factually true yet still insufficient**: a client reaching the **proxy frontend** proves nothing about the proxy reaching the **backend upstream**, and the backend returning 200 on a different request proves nothing about whether the failing request arrived and finished in time.

This lesson belongs to the **Hands-On Troubleshooting** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is practicing the diagnostic sequence **symptom → blast radius → DNS/IP/routing → TCP → TLS → HTTP → proxy/upstream/application**, correlating logs and packets across multiple vantages to isolate root cause rather than guessing config changes. We separate **502, 504, and easily confused status codes**, build a self-contained lab, trace multi-proxy scenarios, walk through a runbook, study 15 cases, and solve exercises.

> **Safety and illustrative data:** Names like `api.lab.test`, `backend.lab.test`, `proxy.lab.test`, addresses `198.51.100.20`, `203.0.113.10`, `2001:db8::10`, and sample logs below are **educational simulations**, not live public endpoints. Only probe authorized services, namespaces, and hosts. HTTP probes generate traffic; obtaining packet captures, internal logs, debug flags, lab deployments, or timeout edits requires authorization and proper protection of secrets/PII. Never deliberately trigger HTTP errors, kill connections, inject load bursts, or alter production firewalls without approval.

## 1. Learning Objectives

Upon completing this lesson, learners will be able to:

1. Distinguish **HTTP 502** from **HTTP 504**, avoiding any assumption that a single status code blames the proxy, network, or backend.
2. Map the full request path **client → DNS → CDN/WAF/LB → proxy/ingress → service mesh → backend → DB/downstream dependency**, distinguishing frontend and upstream connections.
3. Identify **which component emitted the HTTP status** using access logs, request IDs, upstream statuses, response details, and server-side evidence.
4. Correlate **DNS lookups, routing, TCP SYN/SYN-ACK/RST, TLS handshakes/mTLS, HTTP headers/TTFB, and response bodies** within the same request and time window.
5. Apply **curl, getent/dig, ip route, ss, tcpdump, openssl s_client, and proxy logs/metrics** safely while knowing each tool's limits.
6. Interpret NGINX `upstream_connect_time`, `upstream_header_time`, `upstream_response_time`, Envoy response flags, and LB/cloud status fields without mistaking field names for conclusive proof.
7. Separate **connect timeout**, **TLS timeout**, **send/read/response timeout**, **overall request deadline**, **client cancellation**, and **pool wait**.
8. Reproduce **502 caused by upstream socket abort / protocol mismatch** and **504 caused by late response** in an isolated lab without touching production.
9. Detect faults caused by **wrong DNS targets, IPv6-only paths, port/listener mismatches, proxy mTLS, backend queues/DB locks, retries, stale connections, draining, or NAT/return routes**.
10. Design **positive/negative checks**, rollbacks, canaries, success criteria, and evidence-backed reports noting limitations and owners.

## 2. Quick Reading of 502 and 504: Status Codes Are HTTP-Layer Observations

### 2.1. Core Meanings

| HTTP Status | General Meaning | Candidate Mechanisms |
|---|---|---|
| **502 Bad Gateway** | A gateway/proxy acting as upstream client received an **invalid response** from upstream; some implementations also map transport/protocol errors to 502 | Upstream TCP reset/EOF, malformed HTTP headers, HTTP↔HTTPS mismatch, upstream TLS handshake failure, proxy unable to parse response |
| **504 Gateway Timeout** | Gateway/proxy did not receive a timely response from upstream to fulfill its gateway role | Upstream connect timeout, response header/read timeout, backend queue/lock/slow DB, route/drop, expired upstream deadline |
| **503 Service Unavailable** | Service or gateway is currently unable to handle the request | No healthy upstream, overloaded backend, rate/maintenance policy (implementation-dependent) |
| **408 Request Timeout** | Server timed out waiting for the client to finish sending its request | Slow client upload, request-body timeout, policy |
| **429 Too Many Requests** | Rate-limit or quota enforcement response | Request rate/quota exceeded; inspect `Retry-After` if returned |
| **499** (non-standard NGINX code) | In NGINX access logs, typically indicates the client closed the connection before the server sent a response | Client deadline/cancellation, client network drop—not automatically an upstream proxy timeout |
| **Client `SocketTimeoutException`** | Client-side exception, **not an HTTP status** | Read/socket timeout, stalled response; inspect cause chain |

**There is no rule stating "502 = backend bug, 504 = network drop."** Either code can stem from the backend, proxy, TCP/TLS path, or configuration—and sometimes **502/504 originates from an inner backend/gateway itself** and gets forwarded unchanged. Always ask **which component generated the status**.

### 2.2. Who Emits the Error Differs From Root Cause

```text
Client GET /orders
     |
     v
Proxy returns HTTP 504
     |
     +--> Reason A: upstream TCP SYN went unanswered
     +--> Reason B: upstream HTTP request reached backend, DB lock 40s
     +--> Reason C: proxy selected unhealthy backend / short timeout policy
     +--> Reason D: inner proxy #2 timed out, outer proxy #1 forwarded 504
```

Across all four cases, **the client receives the exact same 504**. A status code never tells you whether packets reached the backend; only correlating client request IDs against per-hop logs separates them.

### 2.3. Do Not Assume 502 Means the Proxy Is "Broken"

A healthy proxy returns 502 when an upstream emits malformed HTTP, closes mid-headers, or fails TLS validation. Conversely, a healthy upstream can trigger 502 when the proxy uses the **wrong scheme/port/SNI**, reuses a stale socket, or lacks a truststore. Check **protocol settings on both ends, the selected upstream endpoint, and exact error messages in proxy logs**.

## 3. Mapping the Path: Separate Frontend From Upstream

```text
Client browser / mobile / Java HTTP
   |
   | DNS A/AAAA; route; TCP/TLS to public edge
   v
CDN / WAF / external LB
   |
   | HTTP response may be generated here
   v
Ingress / reverse proxy NGINX or Envoy
   |  frontend conn C1 ends HERE
   |
   |  upstream conn C2: may be HTTP/1.1, HTTP/2 or HTTPS+mTLS
   v
Service mesh sidecar / gateway (optional)
   |  upstream conn C3 (possibly reused)
   v
Backend application: Java/Node/Go etc.
   |
   |  connection pool -> DB / cache / another API
   v
Database or downstream dependency
```

One request can cross **multiple proxies**. An HTTP `504` observed by a browser may be an outer edge **forwarding** a response emitted by an inner proxy; a `502` at the outer edge can stem from an **outer→inner TCP** failure where the inner proxy never saw the request. Separate:

- **Frontend path:** client → proxy; did TCP/TLS establish, and did the proxy log the request?
- **Upstream path:** proxy → selected backend IP:port; did TCP/TLS establish, and do backend logs/captures show arrival?
- **Backend dependencies:** did the handler stall waiting on a DB, remote service, thread pool, or rate limiter?
- **Response return:** did the backend write headers/body to the proxy, and did the proxy deliver them before client timeout/cancel?
- **Retries/hedging:** one logical request may spawn multiple upstream attempts across different backends; track each attempt separately.

### 3.1. "The Right Target" Shifts at Every Layer

| Layer | Actual Host / IP Used | What Must Be Proven |
|---|---|---|
| Client | DNS `api.lab.test` → VIP / CDN edge | IP family, route, proxy settings |
| Edge | Private ingress address or LB target group | Correct origin selection, cache hit/miss |
| Ingress | Kubernetes Service/Endpoint or instance IP | Route rule, Host/path, upstream health |
| Service mesh | Backend Pod IP:port and workload identity | Cluster/route match, mTLS policy, health |
| Backend | DB/API/cache endpoint | Pool occupancy, connect, SQL/app latency |

Running `curl` from an admin bastion when a Java Pod operates under distinct NetworkPolicies serves strictly as a **control check**, never a replacement for probing from the real source.

## 4. Narrow Blast Radius With 12 Questions Before Opening `tcpdump`

1. **Who reports the error?** Browser HTTP status, mobile SDK, Java exception, gateway access log, or synthetic monitor?
2. **Exact URL and method?** Host, path, HTTP method, payload size, and operation—`/health` often passes while `POST /orders` fails.
3. **From which source?** User region, branch VPN, Pod/namespace, IPv4/IPv6, client proxy, and identity.
4. **How widespread?** 100% or 1%? Isolated to one backend, zone, or IP family, or global?
5. **When did it start?** Exact UTC timestamp; correlate rollouts, cert rotations, DNS TTLs, routing/firewall/LB changes.
6. **How fast does it fail?** Immediate 502, steady-timer 504, or delayed response after retries?
7. **Who generated the response?** Edge, proxy, or backend? Can `X-Request-ID`, `traceparent`, and access logs correlate?
8. **Which upstream was chosen?** DNS resolution, LB target, Pod IP:port, and retries/failover.
9. **Did the request reach the backend?** Handler logs/traces, socket capture, or server metrics matching request ID.
10. **Did the backend reach dependencies?** DB pool, HTTP/gRPC client, locks/queues, overload.
11. **Does it trigger on idle, new connections, or bursts?** Stale reuse, pending pools, cold starts, max connection age?
12. **What defines "fixed"?** Status, payload, p99 latency, zero duplicate writes, negative security checks, multi-source checks, and soak window.

**Start with one specific request, time window, and request ID** instead of blindly raising `proxy_read_timeout` or restarting clusters.

## 5. Golden Discipline: Observation, Hypothesis, and Conclusion

| Level | Example |
|---|---|
| **Observation** | "Client received HTTP 504 at 30.02 s; proxy logged upstream IP `10.30.2.25:8080`." |
| **Hypothesis** | "Backend responded slowly or failed to deliver headers within the proxy's read window." |
| **Discriminating data** | "Backend access log shows the request ID at t=0.05 s; DB trace shows a 45 s lock; proxy timed out at 30 s." |
| **Scoped conclusion** | "For this request, 504 resulted from proxy timeout awaiting a backend blocked on a DB lock; TCP connect succeeded." |
| **Invalid leap** | "All 504s are DB issues" or "Raise timeout 30→120 s" without checking SLOs and load. |

Explicitly note **missing telemetry** (proxy log sampling, disabled backend traces, clock skew) rather than claiming "packets never reached the backend" from an empty log.

## 6. Collecting Reproducible Client Evidence

### 6.1. Using `curl` Without Accidentally Changing the Problem

```bash
# All commands below use hypothetical LAB endpoints; substitute authorized targets.
# Single time-bounded read-only GET request.
curl -sS -v --connect-timeout 3 --max-time 40 \
  -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip} local=%{local_ip} dns=%{time_namelookup} tcp=%{time_connect} tls=%{time_appconnect} first_byte=%{time_starttransfer} total=%{time_total}\n' \
  https://api.lab.test/health
```

Record **UTC timestamp, source host/namespace, proxy settings, URL method, HTTP status, remote IP, and request ID**, then match against proxy access logs. Remember `-v` can expose cookies or auth tokens if passed—scrub raw traces before pasting into shared tickets. Never add `-k`/`--insecure` to "clear" certificate errors.

`time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative milestones from transfer start**, so never add them together. Seeing `tcp=0.020`, `tls=0.080`, `first_byte=30.10` points toward an **upstream/application wait** rather than TCP connect—confirm via proxy and backend timelines. Behind a proxy, TCP/TLS milestones may describe the **proxy/tunnel leg** rather than origin.

### 6.2. Confirming Real HTTP Status vs Client-Side Failures

```bash
# Also strictly inside an authorized lab/scope; print headers without big bodies.
curl -sS -D - -o /dev/null \
  --connect-timeout 2 --max-time 10 \
  https://api.lab.test/health

# If a small non-PII synthetic response body is needed:
curl -sS --connect-timeout 2 --max-time 10 \
  https://api.lab.test/health
```

When curl prints `Operation timed out` alongside `http_code=000`, curl **received no valid HTTP status**—there is no HTTP 000 status code. Receiving `HTTP/1.1 504` or `HTTP/2 504` confirms an **HTTP responder**, though whether an edge proxy or inner backend sent that 504 still needs log inspection.

### 6.3. Avoid Probes That Create Side Effects

For control probes, prefer read-only `GET /health`, `GET /version`, or documented read endpoints. Because edges may cache `GET` locally without hitting the backend, pair checks with an authorized non-mutating endpoint that propagates request IDs end-to-end. Never trigger payment POSTs, SQL updates, production payload replays, or restricted admin URLs without permission.

### 6.4. Choosing an Application-Supported Correlation ID

Where systems use W3C `traceparent` or an approved `X-Request-ID`, pass standard IDs cleanly. **Never inject arbitrary tracing headers into production** if routing, signatures, or caching keys depend on headers; use the app's native ID mechanism. Lab example:

```bash
curl -sS -i --connect-timeout 2 --max-time 10 \
  -H 'X-Request-ID: lab-502504-0007' \
  https://api.lab.test/health
```

Proxies may **regenerate, overwrite, or strip** headers; correlate via documented proxy log fields rather than assuming the same header survives every hop. When retries trigger multiple upstream attempts, track `attempt index` and `upstream_host` separately.

## 7. DNS, IPv4/IPv6, and Proxy Settings Before Interpreting 502/504

### 7.1. One URL Can Map to Many Targets

```text
api.lab.test
  A     -> 198.51.100.20 (edge v4)
  AAAA  -> 2001:db8:100::20 (edge v6)

Client may:
  use v6 first; fallback to v4;
  use corporate proxy;
  choose another A address;
  reuse an old connection (no fresh DNS).
```

If default `curl` succeeds while `curl -6` fails, **IPv4 fallback** may be hiding an IPv6 failure. Whenever 504s track a specific zone or IP family, record the exact selected remote address per attempt. IPv6 enforces separate routing, firewalling, and ICMPv6 PMTUD—even a 504 may stem from one IP family's broken backend path.

### 7.2. Read-Only DNS and Route Checks on Linux

```bash
date -u +'%Y-%m-%dT%H:%M:%SZ'
getent ahosts api.lab.test
getent ahostsv4 api.lab.test
getent ahostsv6 api.lab.test
ip -4 route get 198.51.100.20
ip -6 route get 2001:db8:100::20

# Execute direct DNS queries only when authorized:
# dig api.lab.test A
# dig api.lab.test AAAA
```

These inspect resolver/routing from the **current shell's namespace**, which can differ from container Pods, proxies, or JVM DNS caches. Private DNS queries outside a VPN do not reflect cloud Pod resolution. Log exact source, route interface, and resolver vantage rather than declaring global DNS behavior from one `dig`.

### 7.3. Pinning IPv4/IPv6 While Preserving TLS Hostname

```bash
curl -4 -sS -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health

curl -6 -sS -v --connect-timeout 3 --max-time 10 \
  https://api.lab.test/health

# Pin one lab IP while keeping URL, SNI, and Host intact:
curl -4 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:198.51.100.20' \
  https://api.lab.test/health

curl -6 -v --connect-timeout 3 --max-time 10 \
  --resolve 'api.lab.test:443:[2001:db8:100::20]' \
  https://api.lab.test/health
```

`--resolve` **overrides normal DNS for that mapping**—use it strictly to isolate endpoints after inspecting DNS separately. Note that behind HTTP proxies, `--resolve` may not dictate proxy-side upstream resolution; record proxy logs and real remote IP. Never test `https://198.51.100.20` when the cert covers only DNS SANs, as TLS hostname errors obscure the real bug.

### 7.4. Proxy Environment Variables and Intentional Bypass

`HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, and `ALL_PROXY` alter `curl` behavior differently than Java/Go SDKs. Bypassing a production proxy directly can **violate egress policy**. Verify authorization before toggling `--noproxy` to compare paths. A direct `curl 200` while app traffic through ingress+mesh gets 504 proves only that **two different paths behave differently**, not a fix.

## 8. Read TCP Packets Before Blaming the Backend

### 8.1. Proxy→Backend Is a Separate TCP Flow

```text
Client:52344         Proxy:443
    SYN  -------------->
         <-------------- SYN,ACK
    ACK  -------------->
    TLS + HTTP request   -> Proxy receives request

Proxy:51002         Backend:8080
    SYN  -------------->
         <-------------- SYN,ACK
    ACK  -------------->
    HTTP upstream request -> Backend receives request
```

Never cite a client→proxy capture to claim proxy→backend connected. Behind a TLS-terminating proxy, the two legs can span **different networks, ports, network namespaces, and identities**.

### 8.2. Interpreting Transport Signals Carefully

| Proxy→Backend Capture | Careful Reading | Next Step |
|---|---|---|
| No fresh SYN | Proxy reused socket, queued in pool, failed pre-connect, or wrong capture hook | Proxy events, upstream pool, capture filters |
| Repeated SYNs, no SYN-ACK | Route, firewall drop, unreachable backend, return path, SYN backlog | Routing + dual-end captures |
| Quick RST on SYN | No listener, wrong port, active REJECT, process down | `ss -ltn`, `targetPort`, server logs |
| TCP handshake OK, TLS alert | Wrong upstream scheme, SNI, CA, mTLS, or ALPN | Proxy transport failure reason + TLS logs |
| Backend ACKs request, sends no headers | Slow handler/DB, app queue, or proxy misread | Backend traces + response timer |
| Backend sends valid headers/body, proxy emits 502 | Protocol framing mismatch, header limit, proxy bug | Raw response metadata + proxy error logs |
| Response headers arrive, body stalls | Idle read/streaming timeout, flow control, client backpressure | Per-read timestamps, buffer metrics |
| RST/FIN after idle on reused socket | Stale upstream socket / draining race | Socket age, close initiator, retries |

**Never assume an RST carrying the backend's source IP was emitted by the backend process**—load balancers, firewalls, and NAT appliances inject or relay RSTs. Match captures on both sides with middlebox logs.

### 8.3. Bounded and Secure Captures

```bash
# Strictly when authorized; interfaces and IPs are examples.
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 198.51.100.20 and port 443'

# Proxy-side capture if backend uses port 8080:
sudo tcpdump -ni eth0 -tttt -c 120 \
  'tcp and host 10.30.2.25 and port 8080'

# Authorized IPv6 routing and PTB check:
sudo tcpdump -ni eth0 -tttt -c 80 'icmp6'
```

PCAPs capture IPs, SNIs, and potentially plaintext internal bodies between proxy and backend. Enforce tight duration, filters, packet caps, and retention; never post raw PCAPs publicly. Account for TSO/GRO offload, loopback vs overlay hooks, container namespaces, and capture drops. **Encrypted TLS never reveals HTTP headers/status in PCAPs**—use proxy/server logs and traces for L7 semantics.

## 9. TLS/mTLS and HTTP Protocol Mismatches Causing 502

### 9.1. Three Distinct Faults to Separate

- **Wrong upstream scheme:** proxy sends plaintext HTTP to a TLS port; backend resets or returns binary alerts, yielding 502.
- **Wrong SNI/hostname:** proxy dials upstream HTTPS by raw IP or wrong SNI; backend returns the wrong vhost certificate, breaking verification or routing.
- **mTLS identity/trust failure:** backend demands a client certificate or matching CA; proxy lacks the key/cert, holds an expired cert, or misses trust anchors.

In all three, **TCP connect finishes in milliseconds** while HTTP never starts. Raising `proxy_read_timeout` cures neither trust chains nor ALPN mismatches.

### 9.2. Inspecting TLS Chains Without Disabling Verification

```bash
# Example against an authorized endpoint from the actual proxy vantage;
# -servername sends SNI; -verify_hostname enforces hostname checks where supported.
openssl s_client \
  -connect backend.lab.test:443 \
  -servername backend.lab.test \
  -verify_hostname backend.lab.test \
  </dev/null
```

Exact exit and verification flags vary by OpenSSL version; always inspect `Verify return code`, certificate chain, Subject/SAN, negotiated TLS version/ALPN, and trust anchors. Note a shell test does not prove a proxy holds the right **client certificate** for mTLS. Never run `-verify 0` or `curl -k` to call remediation complete.

### 9.3. Where TLS Terminates: Client→Proxy vs Proxy→Backend

```text
Client ----- TLS #1 -----> Edge/Ingress
                                |
                           HTTP plaintext?
                                |
                           TLS #2 (mTLS?)
                                v
                            Backend
```

Edge cert rotation touches TLS #1 only; internal backend policies govern TLS #2. When a proxy emits 502 because TLS #2 failed, browsers still show a green cert for TLS #1. Always inspect the **exact failing TLS leg**, mTLS workload identity, and SNI rather than changing public certs when internal mesh mTLS failed.

## 10. Once HTTP Arrives: Separate TTFB, Body Streaming, and Framing

When TCP/TLS succeed and the backend receives the request, analyze **time-to-first-byte/headers**, backend execution, body streaming, and proxy parsing:

```text
t=0.000  proxy receives client request
t=0.010  proxy connects to backend
t=0.030  backend receives HTTP request
t=0.040  backend enqueues task
t=4.000  backend starts application handler
t=10.000 backend queries DB / acquires pool
t=30.000 proxy upstream response timer expires -> HTTP 504
t=35.000 backend finally generates HTTP 200 (too late for this call)
```

A server log reading "HTTP 200" at t=35 s does not contradict the proxy returning 504 at t=30 s. Verify **when the backend wrote response headers to the proxy** and whether **the proxy socket remained open**. After client/proxy cancellation, orphaned backend jobs often keep burning DB connections and load.

### 10.1. "Invalid Response" Leading to 502

If upstream emits non-HTTP bytes, closes before status/headers, overflows proxy header buffers, or breaks protocol framing, the proxy commonly emits 502. Read the **exact error log details and upstream status** instead of guessing—such as NGINX's `upstream sent too big header`, Envoy protocol errors/reset flags, or HTTP/2 framing errors.

### 10.2. Body Streaming and Idle Read Timeouts

A backend may emit `200` headers swiftly and then **stall mid-body**. Proxy read timeouts typically bound the *gap between consecutive reads* rather than a flat wall-clock total. Crucially, once response headers are flushed to the client, the proxy **often cannot change the committed HTTP status to 504**; the client sees a truncated stream or reset instead of 504. Track *committed status, bytes sent, upstream response time, and client completion* rather than aggregate status dashboards alone.

## 11. NGINX: Pair Access Logs With Error Logs, Never Status Codes Alone

### 11.1. Essential Diagnostic Fields

| Common NGINX Variable | Meaning | Caveat |
|---|---|---|
| `$status` | Final HTTP status NGINX sent downstream | Could be proxy-generated or proxied from upstream |
| `$request_time` | Total NGINX request duration | Includes client/proxy phases, not pure upstream time |
| `$upstream_addr` | Selected upstream IP:port | Can list multiple entries across retries/redirects |
| `$upstream_status` | Upstream attempt status(es); can encode proxy-side failure codes | May contain multiple comma/colon entries |
| `$upstream_connect_time` | Upstream connect time (seconds) per NGINX | Verify TLS/version semantics against NGINX docs |
| `$upstream_header_time` | Time to first byte of upstream response headers | `-` when no valid response header was measured |
| `$upstream_response_time` | Total upstream response duration per attempt | Retries/streaming follow product-specific rules |
| `$request_id` | NGINX-generated correlation ID | Must be forwarded explicitly to appear in backend logs |
| `$host` / `$request_method` / `$uri` | Candidate route and method | Scrub query strings, tokens, and PII |

Illustrative **log format design** (not a live production edit):

```nginx
# Configuration example only; never apply directly to production.
log_format upstream_diag
    'ts=$time_iso8601 reqid=$request_id '
    'method=$request_method host=$host uri=$uri '
    'status=$status req_time=$request_time '
    'upstream=$upstream_addr upstream_status=$upstream_status '
    'conn_time=$upstream_connect_time '
    'header_time=$upstream_header_time '
    'up_time=$upstream_response_time';
```

Changing live log formats requires change approval and volume/PII review. During triage, **inspect existing logs first** rather than reloading NGINX solely to add fields without impact review.

### 11.2. Sample Log: 504 From Slow Backend Response

```text
ts=2026-12-08T03:10:30+00:00 reqid=lab-0007
method=GET host=api.lab.test uri=/orders
status=504 req_time=30.005
upstream=10.30.2.25:8080 upstream_status=504
conn_time=0.003 header_time=-
up_time=30.001
```

*Bounded reading:* upstream TCP connected fast, the exchange spanned ~30 s, NGINX **never measured response headers**, and timed out with 504. Do not conclude "slow DB" from this log alone—correlate backend request IDs/traces, NGINX error logs (`upstream timed out while reading response header`), and effective timeouts.

### 11.3. Sample Log: 502 From Upstream Reset

```text
ts=2026-12-08T03:20:15+00:00 reqid=lab-0008
method=GET host=api.lab.test uri=/health
status=502 req_time=0.021
upstream=10.30.2.25:8080 upstream_status=502
conn_time=0.002 header_time=-
up_time=0.019

error log:
upstream prematurely closed connection while reading
response header from upstream, upstream: http://10.30.2.25:8080/health
```

*Interpretation:* NGINX received no valid headers before the upstream socket closed (crash, protocol error, drain, or reset). Match backend logs and PCAPs to verify **who closed and why**. Remember exact `$upstream_status` formatting varies across versions and internal redirects.

### 11.4. Multiple Upstream Attempts in One Log Line

```text
reqid=lab-0009 status=200
upstream=10.30.2.25:8080, 10.30.2.26:8080
upstream_status=502, 200
up_time=0.005, 0.140
```

A final HTTP 200 **never proves every upstream attempt succeeded**; proxies can fail over after an initial 502. Lists can separate entries with commas and/or colons across `upstream_next` / internal redirects—verify your NGINX version's docs and never assume one request ID means one backend execution.

### 11.5. Error Log Patterns Point to Investigation Branches

| Error Log Pattern (Illustrative) | Investigation Branch |
|---|---|
| `connect() failed (111: Connection refused) while connecting to upstream` | New TCP connect received RST / missing listener / wrong port; check backend sockets |
| `upstream timed out ... while connecting to upstream` | Connect/SYN drop, routing, or firewall |
| `upstream timed out ... while reading response header from upstream` | TCP likely connected; backend failed to emit headers in time |
| `upstream prematurely closed connection while reading response header` | EOF/RST/crash/drain/protocol mismatch |
| `SSL_do_handshake() failed ... upstream` | TLS/mTLS/SNI/trust/protocol on proxy→backend leg |
| `upstream sent too big header` | Oversized response headers / cookies / buffer sizing → 502 |
| `no live upstreams` | Upstream target selection/health, not client DNS |

These phrases are **triage leads**, not rigid 1:1 root causes—verify timestamps, IDs, source paths, and packets.

## 12. NGINX Timeouts: There Is No Single "Proxy Timeout"

### 12.1. Distinct Timers

| NGINX Directive (HTTP Proxy Module) | Phase Governed | Practical Caveat |
|---|---|---|
| `proxy_connect_timeout` | Establishing upstream connection | Covers TCP connect; DNS/target selection varies by config |
| `proxy_send_timeout` | Transmitting request to upstream | Bounds **interval between successive writes**, not total upload time |
| `proxy_read_timeout` | Reading response from upstream | Bounds **interval between successive reads**, not total wall-clock response |
| `send_timeout` | Transmitting response to client | Slow client read, not slow backend |
| `client_header_timeout` / `client_body_timeout` | Reading client request | Yields 408 rather than upstream 504 |
| `keepalive_timeout` | Client idle keep-alive | Not a request processing deadline |
| `proxy_next_upstream` and siblings | Failover/retry across upstreams | Alters attempt counts and final status; evaluate idempotency |

Directives inherit across `http`/`server`/`location`; a `proxy_read_timeout 60s` at `http` can be **overridden** inside `location /orders`. Inspect the **effective loaded configuration** (read-only) rather than assuming committed repo defaults apply, and never reload/restart during read-only triage.

### 12.2. Do Not Blindly Tune From One Measurement

```nginx
# Simulated lab config snippet; do not apply blindly to production.
location /api/ {
    proxy_pass http://backend:8080;
    proxy_connect_timeout 2s;
    proxy_send_timeout 5s;
    proxy_read_timeout 30s;
}
```

If a backend replies in 45 s, bumping `proxy_read_timeout` to 120 s leaves users **still timing out at 20 s** on client deadlines while holding upstream sockets and workers occupied longer. Check **client/edge budgets, backend capacity, DB locks/queues, cancellation, and SLOs** before modifying timers.

## 13. Envoy / Service Mesh: Response Flags and Code Details

### 13.1. Essential Fields

Envoy access logs can capture `%RESPONSE_CODE%`, `%RESPONSE_FLAGS%`, `%RESPONSE_CODE_DETAILS%`, `%UPSTREAM_HOST%`, `%UPSTREAM_CLUSTER%`, `%UPSTREAM_TRANSPORT_FAILURE_REASON%`, `%DURATION%`, and request/trace IDs. **Exact formatters, flag names, and semantics vary by Envoy/Istio version.** Capture:
- **Downstream status:** 502/503/504 or stream reset.
- **Response flags/details:** routing, transport, or timeout indicators.
- **Upstream cluster/host:** exact target selected.
- **Transport failure reason:** TCP reset, TLS/mTLS validation, cert, or protocol cause.
- **Attempt count:** sidecar retries multiplying attempts.
- **Request duration and upstream timings:** aligned on a timeline.

### 13.2. Common Flags (Diagnostic Leads Only)

| Common Flag / Detail | Diagnostic Lead (Not Absolute Proof) |
|---|---|
| `UF` (upstream connection failure) | Upstream TCP/TLS connection establishment failed |
| `UH` (no healthy upstream) | Load balancer had no healthy endpoint |
| `UT` (upstream request timeout) | Upstream interaction hit timeout |
| `NR` (no route) | Route / virtual host / path rule missed |
| `UC` (upstream connection termination) | Upstream connection closed/aborted |
| `UPE` (or matching protocol detail) | Upstream HTTP framing / protocol error |
| `DC` | Downstream connection termination/cancellation (check direction/semantics) |
| `response_code_details` containing `upstream_reset_before_response_started` | Upstream connected then reset before sending response headers |

**Never jump from `UF` to "Service B is down."** Verify selected upstream IP, `UPSTREAM_TRANSPORT_FAILURE_REASON`, TLS policy, and backend listener logs. An `NR` route mismatch never even emits an upstream packet.

### 13.3. Sidecars Can Mask the True Origin of a 504

```text
Client ------ HTTP2/TLS ------> Ingress
                                  |
                                  | gRPC/HTTP upstream
                                  v
                                Envoy sidecar
                                  |
                                  | TCP/mTLS to backend
                                  v
                                Java Pod
```

A client seeing 504 from ingress may actually be receiving a 504 **emitted by the inner sidecar** and forwarded by ingress—or ingress timing out waiting on Envoy. Match the exact request ID across **ingress `upstream_status` and inner Envoy `response_code_details`**; if the inner Envoy never saw the request, inspect outer→inner transport and per-layer retry/status mappings.

## 14. Managed Load Balancers / CDNs: Separate LB-Generated vs Target-Generated Codes

### 14.1. Typical Cloud LB Access Log Fields (AWS ALB-Style Example)

Where supported, fields include `elb_status_code`, `target_status_code`, `request_processing_time`, `target_processing_time`, and `response_processing_time` (sentinels like `-1`/`-` vary by schema). Check:

- **LB status:** HTTP code emitted downstream by the LB.
- **Target status:** HTTP status returned by the backend target when the LB got a valid response.
- **Processing durations:** pinpoint whether the request reached the target and how fast it replied.
- **Health and connection error metrics:** unhealthy targets, TCP/TLS connect errors, target resets, backend latency.
- **Trace/request ID:** tie LB logs directly to ingress/app logs.

If `elb_status_code=502` and `target_status_code=-`, evidence points toward an LB-generated 502 prior to valid HTTP headers—confirm exact LB reason codes and target logs. If *both* LB and target report 502, the target itself may be **an inner proxy** generating 502. Cloud providers (AWS, Azure, GCP, Cloudflare) and LB tiers (ALB/NLB/API Gateway) differ in semantics—verify docs for the exact resource.

### 14.2. Response Headers Alone Never Prove the Origin

Headers like `Server: nginx`, `Via`, or request IDs get rewritten, cached, or stripped at edges. Never rely on `Server` headers as sole proof of who generated 502; check access logs and response details at each hop.

### 14.3. Target Health Transitions

Routing traffic to a booting target before its listener or TLS setup completes yields first-connection 502s; routing to a "healthy" target stalled on a DB lock yields 504s. Inspect **target health timelines, Pod readiness, ports/protocols, server accept logs, and change logs**. "LB reports healthy" never guarantees **all routes, methods, and dependencies** are healthy.

## 15. 502 From Invalid/Malformed Upstream HTTP Is Not a TCP Connect Failure

### 15.1. TCP Port Open, Wrong Protocol Spoken

```text
Proxy expects: HTTP/1.1 response on backend:8080
Backend actually: speaks TLS on :8080
Proxy sends: GET /health HTTP/1.1 (plaintext)
Backend: closes or emits TLS/protocol error
Proxy: receives no valid HTTP headers -> may return 502
```

TCP completes `SYN/SYN-ACK/ACK`, yet the backend speaks the wrong protocol. The inverse fails similarly (`proxy_pass https://...` hitting plaintext HTTP), alongside wrong `Host`/vhosts, HTTP/2 vs HTTP/1.1 mismatches, and wrong target ports.

### 15.2. Oversized Headers or Broken Framing

Backends emitting huge `Set-Cookie` chains, invalid header syntax, mismatched `Content-Length`/chunked encoding, premature stream closes, or invalid HTTP/2 frames trigger proxy errors (`upstream sent too big header`, `invalid header`, `protocol error`) and 502 responses (unless headers already flushed downstream). Check proxy error logs, header sizes, route buffer limits, and backend responses—fix header bloat where possible rather than raising global buffers blindly.

### 15.3. Reverse Proxies Can Return 502 From Their Own DNS Resolution

When upstreams are configured by hostname, failed or stale **proxy-side DNS lookups** can fail upstream connection and yield 502/503/504 depending on proxy behavior—while **client DNS** works fine because clients resolve the proxy VIP only. Check **DNS from the proxy's namespace** and selected upstream IPs instead of blaming public A/AAAA records.

## 16. 504 From Slow Backends: Trace Down to DB and Resource Pools

### 16.1. Common Backend Stall Points

- Database lock contention, slow query plans, or saturated DB connections.
- Hikari/JDBC pool exhaustion, thread/executor queues, synchronous calls to third-party APIs.
- GC stop-the-world pauses, CPU throttling, memory pressure, blocked event loops.
- Autoscaling cold starts or premature readiness before DB pools warm up.
- Proxy upstream connection-pool waits or service-mesh retry/backoff delays.
- Streaming response backpressure or delayed headers before upstream deadline.

### 16.2. Backend Log "Received" Differs From "Processed"

```text
t=00.000  Ingress receives request id=lab-0010
t=00.020  Backend listener accepts request
t=00.030  Application enqueues task
t=25.000  Handler starts after thread pool wait
t=28.000  Hikari borrow blocks on DB pool
t=30.000  Ingress timeout, sends HTTP 504
t=45.000  Backend SQL finishes, application logs "success"
```

Upstream TCP/TLS finished in milliseconds, while the user-facing 504 came from **proxy read deadlines vs backend queue + DB wait**. Tuning `proxy_connect_timeout` fixes nothing. Raising `proxy_read_timeout` from 30→120 s simply piles up held sockets and worker threads while the backend lacks capacity—evaluate SLOs, concurrency, and cancellation first.

### 16.3. Authorized Control Checks

Compare **the same method, path, payload size, source zone, and window** between healthy and failing backends, measuring:
- HTTP/gRPC server spans, queue-to-handler wait, DB acquire vs SQL execution durations;
- Hikari `active/idle/pending/max` and DB lock views;
- Proxy `upstream_header_time`, retry counts, and target hosts;
- Backend `5xx` counts, bytes sent, and cancellation logs;
- Host/Pod CPU throttling, GC, and event-loop queues.

A direct `curl` from an admin host against the backend port serves strictly as a **control**—it differs in DNS, AuthZ, mTLS, NetworkPolicy, and Host headers from the proxy path. Never bypass private access controls to run controls.

## 17. Chains of Timeouts: Which Timer Expires First?

### 17.1. Multiple Independent Timers Per Request

```text
Browser/client overall timeout:   20 seconds
CDN/edge upstream response:       25 seconds
Ingress NGINX read timeout:       30 seconds
Service mesh per-try timeout:     15 seconds
Backend HTTP client timeout:      40 seconds
DB statement timeout:             60 seconds
```

These **hypothetical numbers** are not recommendations. Here, the 15-second mesh per-try timer trips first, causing ingress to **receive and forward 504/503 from the mesh** before its own 30-second timer fires. Or if the client aborts at 20 s first, the client logs a **client-side exception** instead of receiving a proxy 504. Meanwhile, uncancelled backend SQL continues holding pool connections and worsening overload.

### 17.2. Distinguishing Timers Inside a Request

| Timer | Phase | Observable Footprint |
|---|---|---|
| Client connect timeout | Client→proxy new TCP | Client exception before HTTP status |
| Edge origin connect | Edge→ingress TCP/TLS | 502/503/504 depending on edge config |
| NGINX `proxy_connect_timeout` | Ingress→backend TCP connect | Error log: `while connecting to upstream` |
| NGINX `proxy_read_timeout` | Awaiting reads from backend | `while reading response header` or body |
| Envoy per-try / request timeout | Single mesh attempt or route | `UT` / response details per version |
| Backend DB pool borrow | Acquiring connection from Hikari | `SQLTransientConnectionException` / pool wait metrics |
| JDBC statement / query timeout | SQL execution too slow | `SQLSTATE` / driver cancellation |
| Client overall deadline | Entire logical call | Client `TimeoutException` / gRPC `DEADLINE_EXCEEDED` |
| LB / NGINX idle keep-alive | Between idle requests/frames | FIN/RST, stale pool errors after idle |

Never treat `timeout=30s` at client, proxy, and DB as identical clocks. Some read timers reset on each received chunk, whereas total request deadlines bound wall-clock time across retries, backoff, DNS, and queuing.

### 17.3. Designing Budgets Around SLOs

Suppose the external SLO is 2 seconds. An illustrative allocation:

```text
Client deadline                2000ms
Edge/ingress budget            1850ms
Backend processing budget      1500ms
Optional downstream attempt    <= remaining budget
Cleanup / response transport   ~150-350ms reserve
```

Exact numbers depend on workload, cold starts, RTT, payload size, idempotency, and capacity. The principle is ensuring **inner layers fail cleanly and free resources before outer callers give up**, rather than cloning a 2-second timeout everywhere and multiplying by retries. Measure true p95/p99 latency first.

### 17.4. Warning: Raising Timeouts Can Escalate 504s Into Cascading Overload

If a backend serves at most 100 RPS under 300 RPS demand, raising read timeout from 30→120 s stretches queues and held DB locks, slowing healthy callers too. Fewer 504s on a dashboard **means nothing** if p99 climbs, clients cancel early, pending pools explode, or retries duplicate writes. Fix queries/locks, cap concurrency, add proper caching, or scale proven bottlenecks instead of extending timers.

## 18. Retries and Idempotency: 502/504 Never Proves Nothing Committed

### 18.1. Identical 502 Status, Vastly Different Risk

```text
Scenario A: 502 before request reached backend
  Proxy tries TCP to upstream -> connect refused
  Backend never received POST.

Scenario B: 502 after backend committed operation
  Proxy sent POST body.
  Backend committed payment.
  Backend socket closed before valid response headers arrived.
  Proxy returns 502.
```

In Scenario B, retrying **double-charges the payment**. Even Scenario A requires proof: multi-attempt proxy transport, partial writes, and upstream logs determine whether side effects ran. **Never assume a backend skipped execution solely because a proxy returned 502/504 or the client timed out.**

### 18.2. Retry Policy Checklist

- Is the method/operation genuinely **idempotent** per contract (never rely blindly on verb names)?
- Do POST/PUT writes enforce an **idempotency key** scoped cleanly on the server?
- Which layers retry: browser SDK, Java HTTP client, ingress NGINX, Envoy mesh, backend client, or LB?
- Are **total attempts**, exponential backoff, and jitter strictly capped?
- Does a **global deadline** abort retries once remaining budget runs out?
- Does retry behavior throttle on `429`/`503` and honor `Retry-After`?
- Do audit traces link request IDs, attempt IDs, and transaction outcomes while cancelling abandoned work?

### 18.3. Multi-Layer Retry Storms

```text
1 client logical request
  client retries up to 3 attempts
    ingress may retry 2 attempts each
      mesh may retry 2 attempts each

Maximum theoretical upstream attempts:
  3 * 2 * 2 = 12 for one logical request
```

This is an illustrative upper bound (deadlines, circuit breakers, and retry rules reduce it in practice). During a DB pool stall driving 504s, **12× retries** bury the database further. Centralize retry ownership at one layer, measure attempts per logical request, and avoid enabling retries everywhere blindly.

### 18.4. Scoped Semantics of NGINX `proxy_next_upstream` and gRPC/Envoy Retries

NGINX retries next upstreams strictly per `proxy_next_upstream` conditions, **HTTP method, whether body bytes or downstream response headers have already been sent**, and config flags. Envoy/mesh retries track per-route status/transport rules and deadlines differently from NGINX. In gRPC, `UNAVAILABLE` indicates transport failure while `DEADLINE_EXCEEDED` indicates deadline expiry—neither proves whether the backend committed state.

## 19. Client Cancellations, NGINX 499, and "The Server Logged 200"

### 19.1. A Commonly Misunderstood Timeline

```text
t=0     Browser sends GET; NGINX forwards to backend
t=10    Browser timeout / user closes tab
t=10    NGINX sees downstream client closed
t=10    NGINX access log may record 499 (NGINX-specific)
t=40    Backend finishes and logs 200
```

There is zero contradiction: the **backend finished late** after the caller gave up. Backend 200 never proves the user got a 200. Whether a proxy aborts upstream or lets it finish depends on proxy settings and protocol; verify cancellation propagation. Where the proxy times out ahead of the client, logs show proxy 504 and late backend 200.

### 19.2. Why Increasing Client Timeout Is Not Enough

If a backend takes 40 s behind a 2 s SLO, raising client timeout from 10→60 s keeps users waiting longer and pins server capacity without fixing the lock. For writes, client cancellation does not roll back committed server transactions—implement idempotency and reconciliation.

### 19.3. Cross-Layer Correlation Table

| Client Side | Proxy | Backend | Plausible Conclusion |
|---|---|---|---|
| Client timeout at 10 s | 499, upstream still waiting | Completes at 40 s | Caller abandoned; backend slow |
| HTTP 504 at 30 s | `upstream timed out while reading header` | Request accepted, no headers by 30 s | Late upstream response |
| HTTP 502 at 0.02 s | Upstream reset / EOF | Zero request arrival | Transport/protocol fault before app handler |
| HTTP 502 at 0.02 s | Upstream reset | Request arrived and committed | Response loss / ambiguous outcome |
| HTTP 200 | Upstream attempts `502, 200` | Two request IDs/attempts | Hidden retry masked first failure |

## 20. Kubernetes Ingress, Services, EndpointSlices, and Readiness

### 20.1. Service VIP Ready Does Not Mean Every Backend Process Listens

```text
Client -> Ingress -> Service ClusterIP:80 -> PodIP:8080
                                  |
                                  +-- Pod A Ready
                                  +-- Pod B Terminating
                                  +-- Pod C newly Starting
```

Ingress routes can look fine while Pods fail to listen on `:8080`, `targetPort` mismatches, EndpointSlices lack ready endpoints, or proxy upstream clusters lag behind Pod transitions—producing 502, 503, or 504 depending on TCP state and proxy configuration.

### 20.2. Authorized Read-Only Kubernetes Diagnostics

```bash
# Replace namespace, service, and pod names with authorized targets.
kubectl get pods -n shop -o wide
kubectl get svc -n shop
kubectl get endpointslices -n shop
kubectl describe svc orders -n shop
kubectl describe pod orders-abc -n shop
kubectl get events -n shop --sort-by=.metadata.creationTimestamp
kubectl logs -n shop orders-abc --since=15m
```

Outputs expose internal IPs and metadata—operate strictly within authorized RBAC and namespaces while bounding log windows. Never declare a request reached the backend just because Pods show `Ready`; match **request IDs and target Pod IP** in app logs/traces.

### 20.3. Rollouts and Pod Draining Races

Terminating Pods may reject new sockets while finishing in-flight requests. Proxies routing fresh calls to a closing Pod hit TCP RST/EOF (502) or stream aborts (`UNAVAILABLE` on gRPC). Audit readiness transitions, `preStop` hooks, `terminationGracePeriodSeconds`, `maxConnectionAge`/`GOAWAY`, and proxy endpoint sync—never blindly raise liveness timeouts to cure port mismatches.

### 20.4. Checking NetworkPolicy / CNI From the Exact Source

`curl` from an admin debug Pod in another namespace/ServiceAccount may pass while the real ingress Pod is blocked by `NetworkPolicy`. Keep **source identity, network namespace, Pod labels, sidecar, and route** constant—or log that vantage gap explicitly.

## 21. Java / JDBC / gRPC Backends: 504s From Pools and Deadlines

### 21.1. Sample Call Chain

```text
NGINX upstream timeout 30s
  -> Java Spring controller
       -> HikariCP wait for pooled DB connection 20s
       -> SQL query/lock 15s
       -> HTTP response generated after ~35s
  -> NGINX already returned 504 at 30s
```

Hikari's `connectionTimeout` governs **pool borrowing**, not JDBC TCP connect timeouts; PostgreSQL and MySQL drivers also differ in unit/parameter semantics. Spring WebClient Netty `responseTimeout`, `Mono.timeout`, JDK `HttpRequest.timeout`, OkHttp `callTimeout`, and gRPC `withDeadlineAfter` sit at different layers. Check **exact library versions and runtime configs** instead of guessing from parameter names.

### 21.2. gRPC Through HTTP/2 Proxies

gRPC codes do not map 1:1 to HTTP 502/504. Envoy or ingress can translate upstream gRPC transport errors into HTTP 503/504 or gRPC `UNAVAILABLE`/`DEADLINE_EXCEEDED` depending on protocol mediation, retries, and trailers. An HTTP/2 stream reset after initial headers will not show a plain HTTP 504 to `curl` the way HTTP/1.1 does. Probe with an authorized gRPC client targeting the **real service, method, metadata, and deadline**, inspecting status and trailers rather than relying solely on HTTP/1.1 `curl`.

### 21.3. Correlating Proxy Metrics Against Backend Signals

| Proxy Metric | Backend Signal | Direction |
|---|---|---|
| High upstream connect time | No server accept | TCP, LB, route, ACL, return path |
| Fast upstream connect, 30 s header time | Handler logs waiting on Hikari | Pool, DB locks, transactions, queue |
| Immediate upstream TLS error | No Java HTTP handler entry | Cert trust, mTLS, SNI, ALPN |
| Upstream 502/503 from inner gateway | No backend request ID | Inner gateway logs, target health |
| Upstream 200 yet outer 504/499 | Backend finished late or caller cancelled | Timeout budget, streaming, downstream |
| HTTP 200 after retries | More attempts than logical calls | Retry ownership, idempotency, load |

## 22. Time-Aligned Diagnostic Framework

### 22.1. Timeline Table for One Request ID

```text
UTC/time     Component   Event
03:10:00.000 Client      GET /orders reqid=lab-0015
03:10:00.010 Edge        Accepts client TCP/TLS + HTTP request
03:10:00.018 Ingress     Select upstream 10.30.2.25:8080
03:10:00.021 Backend     TCP accepts request
03:10:00.030 Backend     Handler starts; DB pool wait
03:10:30.018 Ingress     Upstream response timeout -> 504
03:10:30.021 Edge        Forwards 504
03:10:45.040 Backend     DB query ends; attempts HTTP 200 too late
```

Align logs using **UTC** while documenting inter-host clock skew. Compute **intra-process durations from monotonic clocks** rather than subtracting unsynchronized cross-host wall clocks (which can yield apparent negative RTTs). Remember log ingestion lag and cloud flow-log aggregation windows hide sub-second packet timing.

### 22.2. Never Treat "~30 Seconds" Alone as Full Proof

A 504 near 30 seconds could stem from edge timeout, ingress read timeout, mesh per-try retries totaling 30 s, or an app deadline mapped to 504 by an inner gateway. Only **correlated error logs / response details matching request ID plus effective timer config** identify which timer tripped.

## 23. Isolated Lab: Reproducing 502 and 504 With NGINX

### 23.1. Goals and Safe Execution Conditions

This lab runs strictly on a **personal machine or isolated dev VM with Docker Compose**, never a production cluster. Two containers communicate over an internal bridge network:
- `proxy`: NGINX listening inside its container on port 80 and published strictly to `127.0.0.1:18080`, with a 2-second upstream read timeout.
- `backend`: an unexposed Python HTTP server in the lab where `/ok` returns 200 immediately, `/slow` sleeps 5 seconds before sending headers, and `/abort` closes the TCP socket before sending HTTP headers.

**Zero authentication and zero TLS** are configured because this strictly isolates **NGINX→backend HTTP transport mechanics**, not production security or architecture. Keep binding restricted to loopback on a dedicated sandbox host/firewall rather than any shared network. The files below are instructions for learners to create inside an **isolated sandbox directory**—do not place lab artifacts outside your sandbox.

### 23.2. `compose.yaml` Inside an Isolated Lab Folder

```yaml
services:
  proxy:
    image: nginx:stable-alpine
    ports:
      - "127.0.0.1:18080:80"
    volumes:
      - ./nginx.conf:/etc/nginx/conf.d/default.conf:ro
    depends_on:
      - backend
    networks:
      - internal_diag

  backend:
    image: python:3.12-alpine
    command: ["python", "-u", "/app/server.py"]
    volumes:
      - ./server.py:/app/server.py:ro
    expose:
      - "8080"
    networks:
      - internal_diag

networks:
  internal_diag:
    driver: bridge
```

Floating `stable` image tags fit temporary labs only; production supply-chain hygiene pins immutable digests from approved registries. Note `depends_on` orders container startup **without verifying backend socket readiness**—if an immediate first probe returns 502 while Python boots, check logs and retry instead of confusing startup race with `/abort`.

### 23.3. `nginx.conf`

```nginx
log_format lab_upstream
  'time=$time_iso8601 reqid=$request_id '
  'method=$request_method uri=$uri '
  'status=$status request_time=$request_time '
  'upstream=$upstream_addr upstream_status=$upstream_status '
  'connect=$upstream_connect_time '
  'header=$upstream_header_time response=$upstream_response_time';

server {
    listen 80;
    access_log /dev/stdout lab_upstream;
    error_log /dev/stderr info;

    location / {
        proxy_pass http://backend:8080;
        proxy_http_version 1.1;
        proxy_set_header Host $host;
        proxy_set_header X-Request-ID $request_id;

        proxy_connect_timeout 2s;
        proxy_send_timeout 2s;
        proxy_read_timeout 2s;
    }
}
```

`proxy_read_timeout 2s` makes lab behavior quick to observe and is **not a recommended production default**. `proxy_http_version 1.1` models HTTP/1.1 upstreams. Real TLS/mTLS paths must be verified separately in authorized environments.

### 23.4. `server.py`

```python
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from time import sleep
import socket

class DemoHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        req_id = self.headers.get("X-Request-ID", "none")
        print(f"backend received path={path} req_id={req_id}", flush=True)

        if path == "/abort":
            # Lab ONLY: close socket before sending HTTP status line.
            try:
                self.connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self.connection.close()
            return

        if path == "/slow":
            # Lab ONLY: slower than proxy_read_timeout=2s.
            sleep(5)

        if path not in ("/ok", "/slow"):
            body = b"not found\n"
            status = 404
        else:
            body = b"backend response ok\n"
            status = 200

        try:
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError, OSError):
            # Proxy timed out / closed socket before backend replied.
            print(f"client/proxy disconnected path={path}", flush=True)

    def log_message(self, fmt, *args):
        print("backend access: " + (fmt % args), flush=True)

ThreadingHTTPServer(("0.0.0.0", 8080), DemoHandler).serve_forever()
```

This server is **deliberately broken** for diagnostics training—never expose it on shared networks or use it for performance testing. It lacks authentication, rate limits, and TLS, and `/abort` performs no business writes so retries remain side-effect-free.

### 23.5. Running Inside the Authorized Lab Folder

```bash
# Inside an ISOLATED directory containing only the three lab files above:
docker compose up -d

# Confirm containers are running and inspect logs
docker compose ps
docker compose logs --tail 30 proxy backend

# Three single probes, no load test:
curl -sS -i --max-time 10 http://127.0.0.1:18080/ok
curl -sS -i --max-time 10 http://127.0.0.1:18080/slow
curl -sS -i --max-time 10 http://127.0.0.1:18080/abort

# Inspect corresponding log entries:
docker compose logs --tail 80 proxy backend

# After capturing evidence and finishing the lab:
docker compose down
```

**Never run `docker compose down` inside production or shared project folders**: it stops whichever Compose stack lives in that directory. Verify project directory and name first, cleaning up strictly your own sandbox without adding `--volumes` or host-wide prunes.

### 23.6. Mechanism-Based Expectations (Not Line-for-Line Guarantees)

| Endpoint | Backend Behavior | Expected NGINX Signals |
|---|---|---|
| `/ok` | Returns HTTP 200 headers/body right away | Client gets HTTP 200; small `upstream_header_time` |
| `/slow` | Delays headers for 5 s | NGINX returns HTTP 504 around ~2 s; error log `upstream timed out while reading response header` |
| `/abort` | Closes TCP before sending HTTP response | NGINX returns HTTP 502; error log `upstream prematurely closed connection` |

Exact logs vary by readiness timing, proxy retry rules, image release, and probe timeouts. When `/slow` finishes sleeping at t=5 s and tries to write, backend logs `disconnected` / broken pipe—demonstrating that **late backend "success" never reverses an already-delivered client 504**. On `/abort`, the client sees HTTP 502 from NGINX even though the backend **never sent 502**—proving generated vs forwarded status.

### 23.7. Lab Recording Sheet

Record:

```text
Request path:
Client HTTP status:
Client total elapsed:
NGINX $status:
NGINX $upstream_status:
NGINX $upstream_connect_time:
NGINX $upstream_header_time:
NGINX $upstream_response_time:
NGINX error log line:
Backend "received path=" timestamp:
Backend HTTP response status (if any):
Hypothesis supported:
What evidence is still missing:
```

**Check questions:** When `/slow` yields 504, did NGINX→backend TCP connect succeed? *Answer:* Yes in this setup, once logs confirm fast `upstream_connect_time` and backend request arrival; the stall sits in **waiting for response headers**. When `/abort` yields 502, did the backend return HTTP 502? *Answer:* No—the backend closed the socket **before** any HTTP status, and NGINX generated 502 locally. Always inspect real logs rather than assuming expected outcomes.

## 24. Decision Flowchart for Authorized Production Triage

```mermaid
flowchart TD
  A["Client sees HTTP 502/504 or timeout"] --> B["Record source, UTC, method/URL, request ID, HTTP status"]
  B --> C{"Was valid HTTP response received?"}
  C -->|"No: client exception"| D["Client DNS, connect, TLS, deadline and proxy path"]
  C -->|"Yes: 502/504"| E["Identify responder edge/ingress/mesh/backend with logs"]
  E --> F{"Did selected proxy receive request?"}
  F -->|"No"| G["DNS/route/firewall/TLS to this proxy, wrong layer"]
  F -->|"Yes"| H{"Was upstream selected and connected?"}
  H -->|"No"| I["No route/healthy target, DNS, SYN/RST, mTLS, connect timeout"]
  H -->|"Yes"| J{"Did backend receive request ID?"}
  J -->|"No"| K["Proxy->backend TCP/TLS/HTTP framing and capture point"]
  J -->|"Yes"| L{"Did backend generate valid response before proxy deadline?"}
  L -->|"No"| M["Backend queue, DB pool/locks, app deadline, streaming"]
  L -->|"Yes"| N["Return path, proxy parsing, response-size/stream and caller cancel"]
  D --> O["Cross-check client/proxy/backend event timeline"]
  G --> O
  I --> O
  K --> O
  M --> O
  N --> O
  O --> P{"Retry-safe and budget left?"}
  P -->|"No or unknown"| Q["Do not replay writes, reconcile business outcome"]
  P -->|"Yes"| R["Bounded retry with jitter and one owner; record attempts"]
  Q --> S["Controlled remediation, positive/negative tests, p99 and rollback"]
  R --> S
```

Treat this diagram strictly as **evidence-gathering order**: an absent proxy access log does not guarantee traffic never reached the proxy (log sampling, mismatched routes, and ingestion lag can hide entries). Check coverage and clocks first.

## 25. 12-Step Runbook: Isolating 502/504 Without Guesswork Edits

1. **Lock down one flow:** request ID, URL/method, source/identity, UTC window, HTTP/2 vs HTTP/1.1, IPv4/IPv6, tripped timer, and redacted headers/body.
2. **Separate HTTP status from exceptions:** did the client actually get 502/504 or a client `SocketTimeoutException`/`DEADLINE_EXCEEDED`?
3. **Identify the responder:** inspect edge, ingress, inner proxy, and backend access logs comparing `status`, `upstream_status`, and request correlation.
4. **Baseline impact:** p50/p95/p99 latency, error rate, selected targets, stage timings, retries per logical request, affected zones, and start UTC.
5. **Check DNS and IP family:** source resolver A/AAAA, selected remote IP, proxy config, and routes—ensure Happy Eyeballs isn't hiding IPv6 faults.
6. **Check routing and TCP:** proxy→upstream IP:port, SYN/SYN-ACK/RST/retransmissions, and return path, separating fresh vs reused sockets.
7. **Check TLS:** scheme, SNI/SAN, mTLS/truststore, ALPN, and workload identity on the proxy leg without disabling verification.
8. **Check HTTP framing/headers:** Host/path, HTTP/1.1↔H2 mismatch, malformed/oversized headers, proxy buffers, and body streaming.
9. **Check backend internals:** handler arrival for that request ID, worker queues, DB pools/locks, GC/CPU, and downstream calls (plus work continuing post-cancel).
10. **Audit timeout and retry budgets:** client/edge/ingress/mesh/app/DB timers, per-try vs total deadlines, attempts, idempotency, and retry amplification.
11. **Validate hypotheses with safe controls:** read-only probes from the real source, healthy vs failing backend parity, dual-vantage captures/logs—one variable at a time.
12. **Close with controlled remediation:** named owner, approved change ID, rollback thresholds; verify status **and** payload, all targets, p99, retry rates, negative security enforcement, zero duplicate writes, and sufficient soak time.

Never cite "restarted proxy/backend and errors stopped" as root cause. Restarts wipe stale pools, DNS caches, NAT/conntrack state, and GC state simultaneously—recovery after restart **never identifies the mechanism**.

## 26. Case Study A — Immediate 502 Post-Deploy From Wrong Upstream Port

**Simulated scenario:** NGINX ingress routes `/orders` to `10.30.2.25:8080`, whereas a newly deployed backend listens on `:9090`. HTTPS clients get 502 in 15 ms.

```text
Client:
  TCP/TLS to ingress :443 OK
  GET /orders -> HTTP 502 in 0.015s

NGINX error:
  connect() failed (111: Connection refused)
  while connecting to upstream 10.30.2.25:8080

Backend:
  process listens on 0.0.0.0:9090
  no listener on :8080
  no request /orders received
```

**Scoped conclusion:** The proxy selected the **wrong port / `targetPort`** or the backend stopped listening on the expected port; proxy→backend TCP returned RST before HTTP or SQL ran. Neither bump `proxy_read_timeout` nor touch edge TLS. Compare Service `targetPort`, Pod `containerPort` (remember `containerPort` is purely informational), active listening sockets, and proxy endpoints—and verify host firewalls aren't emitting active TCP REJECTs.

**Post-fix verification:** Correct upstream port via owner-approved change, confirm fresh TCP connect and handler request ID arrival, verify HTTP 200 business traffic, expose no extra ports publicly, test IPv4/IPv6 if supported, and confirm denied sources stay blocked.

## 27. Case Study B — 504 at 30 Seconds From Backend Waiting on DB Lock

**Scenario:** Report endpoint flows edge→ingress→Java backend. NGINX sets `proxy_read_timeout` 30 s while a SQL query blocks on a row lock for 45 s.

| Vantage | Observation |
|---|---|
| Client | HTTP 504 at 30.04 s |
| Ingress | Upstream connect 3 ms, `upstream_header_time=-`, timed out reading response header |
| Java backend | Request ID entered handler at +20 ms |
| Hikari | 20/20 active connections, rising pending waiters |
| DB | Long-running transaction holding lock for 45 s |
| Backend final log | HTTP 200 at +46 s after proxy already closed |

**Conclusion:** **Not a routing/connect bug:** TCP/TLS and handler arrival succeeded; DB lock/pool waiting delayed response headers past the proxy's read deadline. Engage app/DBA owners on blockers, queries, and transactions—and remember a late backend `200` never delivers a 200 to the user.

**Post-fix verification:** Query/lock latency, pool pending waiters, p99 latency, and proxy 504s drop, cancellations clean up cleanly, and timeouts stay disciplined without inflating 30→120 s.

## 28. Case Study C — 502 From Upstream mTLS After Certificate Rotation

**Scenario:** Browsers show a valid public edge cert, yet Envoy ingress fails mTLS to Java backends with expired client certs or mismatched CA trust after a mesh rotation, spiking 502s immediately.

```text
Browser -> Edge:
  TLS handshake OK, HTTPS request accepted

Envoy -> Backend:
  TCP handshake OK
  TLS client/server auth fails, transport failure reason records TLS
  Backend HTTP handler never receives request

Browser:
  HTTP 502 generated by gateway
```

**Conclusion:** Fault sits in **proxy→backend TLS/mTLS**, unrelated to client→edge public certs. Inspect proxy `UPSTREAM_TRANSPORT_FAILURE_REASON`, SPIFFE/workload identity, SNI/trust anchors, backend TLS handshake logs, and cert expiry—never disable mTLS or switch to trust-all to clear 502s.

**Post-fix verification:** Authorized mTLS identities succeed, unauthorized identities still fail, business HTTP recovers, edge TLS #1 stays intact, and old/new connections behave per contract.

## 29. Case Study D — 504 Strictly Over IPv6 Due to Broken Routing/Return Path

**Scenario:** A dual-stack ingress resolves upstream IPv6 `2001:db8:30::25:8080` from AAAA while IPv4 `10.30.2.25:8080` works cleanly. Proxy IPv6 routes lack a valid next hop or IPv6 firewalls drop replies.

```text
curl -4 -> HTTP 200, selected edge/upstream IPv4
curl -6 -> HTTP 504 after upstream connect timeout
Proxy upstream target: [2001:db8:30::25]:8080
Proxy TCP6: SYN retransmissions, no SYN-ACK in source capture
Backend IPv6 capture: no matching SYN (if coverage verified)
```

**Conclusion:** Fault sits in **proxy→IPv6 upstream TCP, routing, ACLs, or return path**. Do not blame client DNS when the proxy itself selected IPv6; check v6 source IPs, FIBs, firewalls, ND/RA, and two-point captures. Also note client-side `curl -6` does not automatically force proxy-to-upstream IPv6—verify the proxy's actual selected upstream IP.

**Post-fix verification:** Proxy→IPv6 upstream path succeeds where supported, zero IPv4 regressions, ICMPv6 ND and Packet Too Big remain allowed per policy, and AAAA records were not silently deleted.

## 30. Case Study E — Outer CDN Returns 502 While Inner Ingress Sees Zero Requests

**Scenario:** Users hit 502 from a CDN edge, and backend logs show no request ID. Someone blames backend downtime; actually a CDN origin TLS/port edit broke the edge→origin hop.

| Vantage | Observation |
|---|---|
| Client | HTTPS to CDN edge OK, returns HTTP 502 |
| CDN / edge logs | Origin connect/SSL error targeting ingress origin |
| Ingress access log | Zero matching request ID in window (coverage confirmed) |
| Ingress TCP/TLS logs | Failed TLS handshake / SNI mismatch on CDN connection |
| Backend | Healthy via authorized private control check |

**Conclusion:** 502 originated at the **CDN→origin boundary** prior to inner HTTP routing; backend handlers are not the immediate suspect. Still, passing a private backend test **does not validate the CDN path**. Fix origin hostname, TLS SNI, CA/certs, and port/protocol rather than disabling CDN TLS verification.

**Post-fix verification:** CDN→origin HTTPS validates strictly, request IDs propagate cleanly to ingress/backend, caching matches policy, origin firewalling stays locked to the CDN, and client calls return 200.

## 31. Case Study F — Browser Aborts Before Ingress Can Return 504

**Scenario:** Browser SDK sets a 10 s timeout while NGINX ingress sets 30 s read timeout; backend DB work takes 40 s. Browser shows a 10 s "network error"; NGINX logs `499` instead of `504`, and the backend logs `200` at 40 s.

```text
Client:
  t=0 sends GET
  t=10 aborts call due to its own deadline

Ingress:
  receives request at t=0
  sees client connection closed around t=10
  may log 499 depending NGINX behavior/config

Backend:
  continues processing and logs success at t=40
```

**Conclusion:** No evidence the browser received 504. Separate **client exception / NGINX 499** from **proxy-generated 504**, even when both share slow backend roots. Trace exact status codes and timelines via request IDs rather than assuming 504.

**Post-fix verification:** Fix backend latency and cancellation propagation, align end-to-end budgets, eliminate orphaned DB work, and avoid blindly bumping client timeouts from 10→60 s.

## 32. Case Study G — 502 From Upstream HTTP Response Headers Exceeding Buffer Limits

**Scenario:** Login emits bloated cookies/headers after a code push. Backend responds HTTP 200 with oversized headers; NGINX logs `upstream sent too big header while reading response header` and sends 502 downstream.

```text
Backend:
  HTTP/1.1 200 OK
  Set-Cookie: ... huge repeated cookies ...
  Header block size exceeds proxy buffer policy

Proxy:
  upstream sent too big header
  returns HTTP 502

Client:
  502 quickly, even though TCP/TLS upstream works
```

**Conclusion:** **Response header sizing / framing boundary** fault, not upstream TCP timeout. Audit duplicate cookies, session design, header caps, NGINX proxy buffers, and backend metadata. Fix header bloat where possible rather than raising buffers unbounded across every route, and keep cookie/token values out of debug logs.

**Post-fix verification:** Login cookies stay valid and bounded, p99 and browser caps hold cleanly, and logs redact sensitive tokens.

## 33. Case Study H — First Request After Idle Hits 502 From Stale Upstream Socket

**Scenario:** Proxy pool holds upstream TCP socket C1 idle for 20 minutes while the backend/LB closes idle connections at 10 minutes. The first post-idle request on C1 gets EOF/RST and produces 502 (or 200 with tail spike if retried on fresh C2).

```text
t0 backend request 200 on upstream TCP C1
t0+10m backend/LB closes C1 (when verified)
t0+12m proxy reuses old C1
  -> EOF/RST before valid response header
  -> NGINX/Envoy may generate 502
next attempt:
  C2 fresh TCP+HTTP -> 200
```

**Conclusion:** When connection IDs, close logs, C1/C2 captures, and idle thresholds align, this supports **stale connection reuse**. Never assume from "12 minutes" alone—check backend cold starts and DNS too, then align proxy idle eviction with server idle timers and safe retries.

**Post-fix verification:** Test pooled sockets held past the idle threshold alongside fresh C2 checks, monitoring p99 and attempts per logical request without retrying non-idempotent POST/payment writes blindly.

## 34. Case Study I — 504 When Scale-to-Zero Backend Exceeds Ingress Budget During Boot

**Scenario:** A low-traffic service scales to zero. Ingress gives up at 10 s while Pod scheduling, JVM/JIT startup, DB pool init, and EndpointSlice readiness take 15 s. First post-idle call fails 504; the next returns 200 in 50 ms.

| Simulated Timeline | Event |
|---|---|
| t=0 s | Ingress gets request, triggers scale-up |
| t=4 s | Container starts; listener not yet serving |
| t=8 s | App still initializing DB connections |
| t=10 s | Ingress times out and returns 504 |
| t=15 s | Pod Ready, target healthy |
| t=16 s | Next request succeeds 200 |

**Conclusion:** Evidence points to **backend cold start / readiness exceeding ingress deadline**, not TCP firewall drops. Depending on proxy config, missing healthy endpoints may return 503 instead of 504—confirm via autoscaler events, pending targets, Pod startup/readiness logs, proxy queues, and request IDs.

**Post-fix verification:** Balance SLO vs cost of minimum warm replicas/prewarming, verify readiness gates traffic accurately, and avoid running endless synthetic keep-warm pings just to bypass scale-to-zero policies.

## 35. Case Study J — 502 During Rollout While Upstream Target Terminates

**Scenario:** A Java Deployment rolls Pod A→B while ingress pools HTTP sockets to Pod A. Pod A shuts down its listener or drops sockets before ingress drains them, producing intermittent 502s despite Pod B being Ready.

```text
t=00 Pod A Ready, ingress C1 -> Pod A
t=01 Pod A Terminating, process closes upstream C1
t=02 ingress reuses C1 for new GET
t=02 upstream reset before response header -> HTTP 502
t=03 new connection to Pod B -> HTTP 200
```

**Conclusion:** **Lifecycle draining race** once connection IDs, readiness transitions, and termination logs confirm. Distinguish short GET retries from long-lived gRPC/WebSocket streams that abort abruptly even when fresh GETs pass.

**Post-fix verification:** Align endpoint removal, `preStop` sleep, `terminationGracePeriodSeconds`, graceful shutdown/drain, and proxy stale-connection handling, monitoring rollouts and stream continuity without tweaking liveness probes to block deploys.

## 36. Case Study K — Retrying 502/504 Amplifies Backend Overload

**Scenario:** Backend slows down with DB pool max=20. Client retries 3 times, ingress retries twice, and service mesh retries twice. At 200 logical RPS, cascading timeouts explode into massive upstream pressure.

```text
Logical arrivals: 200 requests/s
Client attempts: 3
Ingress attempts per client attempt: 2
Mesh attempts per ingress attempt: 2

Potential attempt multiplier: 3 * 2 * 2 = 12
Theoretical max upstream pressure: up to 2,400 attempts/s
```

**Conclusion:** Multi-tier retries act as a **load amplifier** sustaining 504 outages (this math is an illustrative ceiling reduced by deadlines, throttling, and circuit breakers). Track attempts per logical request, active/pending pools, backoff, and error origins.

**Remediation:** Consolidate retry ownership at one layer with bounded attempts, jitter, global deadlines, backpressure/circuit breakers, and fix the DB bottleneck instead of piling on retries or timers. Verify throughput, tail latency, capacity, and zero duplicate writes.

## 37. Case Study L — Inner Gateway Emits HTTP 502 and Outer Proxy Merely Forwards It

**Scenario:** The "backend" is itself an inner API gateway that receives malformed data from a payment dependency and generates HTTP 502. Outer NGINX sees zero transport faults, receives valid `HTTP/1.1 502`, and relays it downstream.

```text
Client -> NGINX:
  HTTP 502

NGINX:
  upstream=inner-gateway:8080
  upstream_status=502
  upstream_header_time=0.035s
  no TCP/TLS error

Inner gateway:
  generates HTTP 502
  root cause: dependency protocol error

Actual application server:
  dependency may not have valid response
```

**Conclusion:** Outer NGINX **did not fail connecting**—it faithfully forwarded the inner gateway's 502. Trace one hop deeper through the inner gateway's request ID and downstream captures instead of editing outer NGINX read timeouts.

**Post-fix verification:** Confirm inner-gateway→dependency protocol compliance, business 200 flow, zero duplicate retries, intact WAF/auth, and precise reporting naming **which proxy emitted 502**.

## 38. Case Study M — 504 From Proxy→Backend Outbound NAT / Asymmetric Return Path

**Scenario:** Ingress sits in a private subnet dialing a cross-network backend through NAT/transit. DNS selects the right backend IP and outbound SYN traverses NAT A, yet return SYN-ACK takes route B lacking NAT state. NGINX logs `upstream timed out while connecting` and returns 504.

| Hop | Observation |
|---|---|
| Proxy | SYN retransmissions to backend port |
| NAT / transit A | Records original→translated SYN |
| Backend | Receives SYN, sends SYN-ACK to translated source |
| Return route | SYN-ACK arrives at NAT B without matching state |
| Proxy | Never gets SYN-ACK; connect timeout |
| Backend HTTP logs | Empty—TCP never established |

**Conclusion:** Strong candidate for **asymmetric return routing / NAT state mismatch** once bidirectional captures and counters agree—even though backend `ss -ltn` shows healthy listeners. Fix routing symmetry / NAT state with the network owner rather than tuning read timeouts or opening `0.0.0.0/0`.

**Post-fix verification:** Verify SYN/SYN-ACK/ACK, end-to-end HTTPS across active/failover paths, IPv4/IPv6 if applicable, and intact negative source blocks.

## 39. Case Study N — Size-Dependent 504 / Truncated Body From PMTUD / Streaming

**Scenario:** An IPv6 backend answers small `/health` with 200 while large report responses stall over a lower-MTU tunnel. Handshakes pass, yet large responses exceed the proxy's read/streaming window or abort mid-transfer.

```text
Small response:
  TCP6 + TLS + HTTP response 200

Large response:
  Headers may already have been sent
  Large packets retransmit / path MTU exceeded
  ICMPv6 Packet Too Big possibly filtered
  Proxy read/streaming timer expires
  Client sees timeout, truncated 200 or reset;
  HTTP 504 may be emitted only if response status not yet committed.
```

**Conclusion:** Size-dependent stalls point toward **PMTUD / ICMPv6 Packet Too Big, TCP MSS, tunnel overhead, or streaming backpressure**—never proof from payload size alone. Inspect PCAPs, ICMPv6 policy, path MTU, proxy buffers, and backend `Send-Q`. Notice once HTTP 200 headers flush downstream, clients observe truncated bodies or resets rather than 504.

**Post-fix verification:** Validate small/medium/large payloads within rate limits, check TCP retransmissions and response checksums/lengths, keep essential ICMPv6 permitted, and never lower fleet MTU by guesswork.

## 40. Case Study O — Security Regression: 502 Cleared, Yet Unauthorized Sources Gain Access

**Scenario:** After a 502 caused by a tight ingress→backend egress rule, someone opens `0.0.0.0/0` or `::/0` to the backend port to "test." HTTP 200 returns, yet guest subnets and unauthorized Pods can now hit private backend endpoints.

| Test | Post-Change Outcome | Verdict |
|---|---|---|
| Authorized app Pod | HTTP 200 | Positive path PASS |
| Denied IPv4 canary source | HTTP 200 | **Security FAIL** |
| Denied IPv6 canary source | HTTP 200 | **Security FAIL** |
| Backend app logs | Requests arriving from extra sources | Audit identity/policy |
| TLS certificate | Valid | Does not replace network AuthZ |

**Conclusion:** Overall remediation **FAIL** despite clearing 502/504, because trust boundaries widened. The owner must scope exact source CIDRs, ServiceAccounts, ports, routes, and precedence rules—rolling back immediately when security gates fail.

**Post-fix verification:** Legitimate callers pass, **authorized negative canaries** stay rejected, TLS/mTLS/AuthZ stay enforced, and zero broad port scans occur.

## 41. Thirty Misconceptions That Misdirect 502/504 Troubleshooting

1. **"HTTP 502 means the backend returned 502."** Proxies emit 502 on upstream resets, TLS failures, and bad framing.
2. **"HTTP 504 proves packets dropped on the network."** Backend queues and DB locks expire proxy read timers too.
3. **"See 502 → raise proxy timeout."** Waiting longer never fixes TLS mismatches, bad framing, or connection refused.
4. **"504 means clients couldn't reach the proxy."** 504 is an HTTP reply proving client→proxy likely worked.
5. **"Browser 30 s timeout equals HTTP 504."** It may be a client exception with `http_code=000`.
6. **"NGINX 499 is a standard HTTP 499 from backend."** 499 is NGINX's internal convention for downstream client abort.
7. **"Same HTTP code means same root cause."** TCP RST 502 differs completely from mTLS 502 or oversized-header 502.
8. **"`Server: nginx` proves NGINX emitted the error."** Headers can be proxied, cached, or rewritten; check hop logs.
9. **"Edge HTTP 200 proves the backend is healthy."** Cached or edge-local responses never test the backend.
10. **"Absent proxy access log proves packets never hit the proxy."** Sampling, route rules, clock skew, and ingestion lag hide records.
11. **"TCP connect to edge succeeded → edge→backend works."** Those are distinct TCP connections.
12. **"Backend ping passes → port 8080 listens."** ICMP Echo tests L3 reachability, not TCP listeners.
13. **"Backend `ss -ltn` shows 8080 → proxy isn't blocked."** Firewalls, NAT, and return routing still apply.
14. **"SYN/RST from backend IP means the app process sent it."** Middleboxes inject and rewrite RSTs.
15. **"TCP SYN/SYN-ACK/ACK proves HTTPS works."** TLS SNI/CA/mTLS and HTTP routing stay untested.
16. **"Public edge TLS cert works → upstream mTLS works."** Client→edge and proxy→backend maintain independent trust and certs.
17. **"Use `curl -k` to pass TLS errors."** Disabling validation is a security bypass, never a fix.
18. **"NGINX `proxy_read_timeout` caps total request duration."** It normally bounds idle gaps between reads, not wall clock.
19. **"Low `upstream_connect_time` means backend replied."** Connect timing finishes before headers or body arrive.
20. **"One `upstream_response_time` means one attempt."** Retries/internal redirects yield delimited multi-entry fields; check log format.
21. **"504 at 30 s must be NGINX's 30 s read_timeout."** Edges, meshes, and inner gateways enforce independent timers.
22. **"Backend logged 200 at 45 s so user didn't see 504 at 30 s."** Proxy deadlines fire before late backend replies.
23. **"Once HTTP 200 headers flush, proxies can still turn it into 504."** Committed statuses normally cannot change; streams truncate or reset instead.
24. **"Retrying every 502/504 is safe."** Non-idempotent writes may have committed before response failure.
25. **"Client + mesh retries don't multiply load."** Multi-tier retries multiply attempts exponentially.
26. **"One request ID guarantees one backend execution."** Retries and fan-out spawn multiple attempts.
27. **"IPv4 200 proves IPv6 is fine for the same hostname."** Happy Eyeballs hides IPv6 failures via IPv4 fallback.
28. **"Kubernetes Service Ready means all routes/methods pass."** Readiness checks seldom match transactional endpoints or DB pools.
29. **"Restarting backend cleared 502 → backend code was buggy."** Restarts reset socket pools, DNS caches, NAT states, and GC at once.
30. **"Opening `0.0.0.0/0` and `::/0` cleared 504 → remediation PASS."** Security gate failures invalidate functional recovery.

**Core mindset:** HTTP codes are **symptoms**; error details, connection/request timelines, and backend outcomes build evidence. Always identify the **HTTP responder and upstream attempt** per hop.

## 42. Twenty-Five Practice Questions With Answers

**Q1.** Client gets `HTTP/1.1 502 Bad Gateway` after 20 ms. Can you declare the backend server emitted status 502?

*Answer:* No. Proxies or edges generate 502 on upstream resets, TLS failures, or bad framing. Inspect matched access/error logs, `upstream_status`, and backend logs.

**Q2.** NGINX logs `status=504`, `conn_time=0.003`, `header_time=-`, `up_time=30.001`. Where should you look first?

*Answer:* Upstream response headers never arrived before deadline; check NGINX error logs (`while reading response header`), backend arrival/processing/DB queues, and timeout config. A 3 ms connect rules down TCP connect delays on that flow.

**Q3.** Backend accepts a request, blocks 45 s on a SQL lock, and logs `200` at 46 s while NGINX `proxy_read_timeout` is 30 s. Could the client have received 504 at 30 s?

*Answer:* Yes. Late backend completion misses the proxy deadline after NGINX closes upstream. Match request IDs and timestamps.

**Q4.** NGINX logs `connect() failed (111: Connection refused) while connecting to upstream :8080`. Should you raise `proxy_read_timeout`?

*Answer:* No. TCP connect failed before HTTP reads started. Inspect selected backend IP:port, listeners/`targetPort`, and host firewall REJECT rules.

**Q5.** Public frontend HTTPS cert is valid, yet proxy→backend mTLS fails. Do browsers necessarily see `SSLHandshakeException` directly, or can they receive 502?

*Answer:* Browsers typically see 502 from the proxy because browser-facing TLS #1 succeeded while internal TLS #2 failed. Inspect `UPSTREAM_TRANSPORT_FAILURE_REASON`, SNI, and certs.

**Q6.** `curl` outputs `http_code=000` on timeout. Did the backend return HTTP status 000?

*Answer:* No. `000` is curl's sentinel when no valid HTTP status arrived. Check DNS, TCP, TLS, and deadlines rather than calling HTTP 000 a real status code.

**Q7.** Edge logs `502`, ingress access logs show zero entries, and backend TCP port listens fine. Does that prove a backend code bug?

*Answer:* No. Check edge→ingress DNS/TLS/port/path first, while confirming ingress log sampling, coverage, and ingestion lag.

**Q8.** `curl -4` returns 200, `curl -6` times out, and default `curl` returns 200. Is dual-stack verified?

*Answer:* No. Default `curl` fell back to IPv4; inspect IPv6 selected IPs, source routes, ND, firewalls/return paths, listeners, and proxy upstream families.

**Q9.** `curl --resolve 'api.lab.test:443:198.51.100.20'` returns 200. Does that prove normal DNS is fixed?

*Answer:* No. `--resolve` overrides DNS lookup for that call; verify real DNS from the failing source separately while noting `--resolve` keeps SNI/hostname intact.

**Q10.** NGINX records `upstream_status=502, 200` and client `status=200`. How many attempts ran?

*Answer:* Multiple upstream attempts were logged per format rules; check `upstream_addr`, request ID, proxy retry config, and NGINX version docs. Final 200 masked the first 502.

**Q11.** Backend sends 200 headers and stalls the body for 40 s past a 30 s proxy read timeout. Will the client always get HTTP 504?

*Answer:* No. Once 200 headers flush downstream, proxies normally cannot rewrite status to 504; the client sees a truncated stream, reset, or timeout. Track committed bytes and stream logs.

**Q12.** Envoy logs `UF` for proxy→backend and the client sees 502. Does that prove the backend host is down?

*Answer:* Not yet. `UF` covers upstream connection failures including wrong ports, routes, firewalls, TLS/mTLS, missing listeners, or NetworkPolicies. Check transport failure reason and captures.

**Q13.** Java sets Hikari `connectionTimeout=30000ms`, and NGINX returns 504 at 30 s. What must you verify first?

*Answer:* Verify whether Hikari logged **pool acquisition** timeouts matching that exact request ID alongside active/pending counts and DB locks rather than confusing it with JDBC TCP timeouts or raising timers blindly.

**Q14.** Service mesh sets `per-try timeout=5s` with 3 tries while the outer client deadline is 10 s. Will the client definitely wait 15 s?

*Answer:* No. The 10 s global deadline cuts execution early while retries and backoff burn remaining budget. Build an attempt-level timeline against parent deadlines.

**Q15.** NGINX logs `499` while the backend logs `200` at 40 s. Why?

*Answer:* In NGINX, `499` normally records downstream client abort/cancellation prior to proxy response while backend work finishes late. Check client deadlines, cancellation propagation, and request ID.

**Q16.** `curl -w` prints `time_connect=0.05`, `time_appconnect=0.18`, `time_starttransfer=30.1`, and `time_total=30.2`. Can you sum them to 60.53 s?

*Answer:* No. Milestones are cumulative from start; total elapsed is ~30.2 s, with ~29.92 s spent post-TLS awaiting first byte on a direct HTTPS path.

**Q17.** Backend listens with TLS on `:8080` while ingress proxies plaintext HTTP to `:8080`. Closest root cause?

*Answer:* Upstream **scheme/port/protocol mismatch**: TCP opens yet TLS alerts fail proxy HTTP parsing. Fix `proxy_pass` scheme/port per architecture without disabling TLS.

**Q18.** Ingress hits Terminating Pod A `10.30.2.25` (getting 502) and retries Ready Pod B (getting 200). What needs post-fix checks?

*Answer:* Target health/draining, readiness timing, pooled connection eviction/`GOAWAY`, in-flight streams, retry ratios, and business continuity—not just Pod B passing.

**Q19.** A payment POST gets proxy 502 after backend commit yet before headers return. Can the client safely auto-retry?

*Answer:* No without idempotency keys and reconciliation. Status 502 never proves uncommitted state; reconcile using a stable business operation ID.

**Q20.** Proxy gets SYN-ACK from backend yet zero HTTP headers within 30 s. What comes next?

*Answer:* Check whether proxy sent TLS/HTTP bytes, match backend request ID, inspect handler queues, DB locks, header generation, mTLS/protocol alignment, and per-phase timers.

**Q21.** `GET /health` via CDN returns 200 while `/orders` returns 504. Does that prove full backend health?

*Answer:* No. `/health` may be cached at CDN edge or answered locally; test a non-cached read-only backend path tied by request ID and trace.

**Q22.** Cloud ALB logs show `elb_status_code=502` with empty target status. Does that prove target app code threw 502?

*Answer:* Not yet. The LB can generate 502 before receiving valid target HTTP headers; check target connection errors, TLS/ports, logs/captures, and LB schema.

**Q23.** HTTP/3 over UDP/443 fails while HTTP/2 over TCP/443 works. Does `tcpdump 'tcp port 443'` inspect QUIC?

*Answer:* No—`tcp` filters ignore UDP/443 entirely. Inspect UDP/443/QUIC logs, negotiated protocol, UDP NAT state, and fallback.

**Q24.** Opening `0.0.0.0/0` cleared 502s. Can remediation be marked PASS?

*Answer:* No; over-permissive rules violate least privilege. Require passing authorized positive **and** negative canary controls, AuthZ, and TLS verification.

**Q25.** Errors happen solely after 12 minutes idle when reusing pooled socket C1. An immediate fresh `curl` returns 200. Is the fault proven gone?

*Answer:* No. Fresh `curl` uses new socket C2, skipping the idle lifecycle of C1. Verify reused pooled sockets past 12 minutes idle alongside fresh C2 controls and idle timers.

### 42.1. Integrated Exercise: Reading One Request Across Three Hops

```text
Client:
  03:10:00 GET /orders reqid=R123
  03:10:30 HTTP 504

Edge:
  R123 upstream=ingress, status=504
  upstream_status=504, total=30.020s

Ingress NGINX:
  R123 upstream=backend:8080
  status=504
  connect=0.002
  header_time=-
  response_time=30.000

Backend:
  03:10:00.030 received R123
  03:10:01.000 waits DB lock
  03:10:44.000 query finishes
  03:10:45.000 handler logs 200
```

*Questions:* Which proxy generated 504? Was proxy→backend TCP blocked? Should we increase client connect timeout?

*Answer:* In these simulated logs, **ingress** hit upstream response timeout (confirming via error log), while edge **forwarded** ingress's 504. Upstream TCP connect took 2 ms and R123 arrived at backend; investigate the 45 s DB lock/processing rather than TCP connect failures. Raising client connect timeout helps nothing; fix DB blocking, cancellation, and timeout budgets, verifying p99, retry rates, and business state.

### 42.2. Integrated Exercise: 502 Occurs Before Java Sees Any Request

```text
Client:
  POST /checkout returns HTTP 502 at 0.025s

Ingress Envoy:
  upstream cluster=checkout
  upstream host=10.30.2.26:8443
  response flag=UF
  transport failure reason=TLS certificate verify failed

Java backend:
  TLS listener on 8443
  No HTTP handler request ID
  Newly rotated intermediate certificate
```

*Questions:* Did backend SQL cause the 502? Will raising `proxy_read_timeout` fix it? Should verification be turned off?

*Answer:* Neither SQL nor Java handlers executed; failure happened during **upstream TLS verification** between Envoy and backend. Read timeouts will not repair trust validation. Have owners inspect CA/intermediate chains, SNI/SAN, mTLS identities, and cert rollout—**never disable verification**. Verify allowed identities succeed, rejected identities still fail, and traces agree.

### 42.3. Integrated Exercise: Retries Turn an HTTP 502 Into a Business Incident

A payment POST returns proxy 502 when the upstream socket drops **after backend commit**. The Java client retries thrice with no idempotency key, writing two distinct payment IDs for one logical order.

*Answer:* This demonstrates **outcome ambiguity and duplicate side effects**. Halt unguarded replays, reconcile by stable business operation ID, enforce idempotency keys/unique DB constraints/outbox patterns at the transaction boundary, track attempts per logical call, and verify proxy/client retries do not create duplicate writes. Adjusting idle timers reduces triggers without replacing transactional safety.

## 43. Evidence-Backed 502/504 Incident Report Template

All values below are **illustrative templates**, never live operational claims. Structure reports so another engineer can **trace the exact request/attempt** and verify every claim.

### 43.1. Example: 504 From Backend Database Lock

| Field | Illustrative Entry |
|---|---|
| Incident ID | `INC-502504-008` |
| Severity & impact | Checkout `GET /orders` p99 degraded; ~18% HTTP 504 in one zone |
| Start/end UTC | `2026-12-08T03:10:00Z` – `03:45:00Z` |
| Source | Ingress NGINX Pod `ingress-a` / namespace `shop` |
| Client cohort | Authorized IPv4 edge callers; IPv6 checked separately |
| URL/method | `GET https://api.lab.test/orders` (read-only representative probe) |
| Client outcome | HTTP 504, elapsed ~30.04 s |
| Request ID | `lab-R123` propagated edge→ingress→backend |
| Edge log | `status=504, upstream_status=504`, routed to ingress |
| Ingress log | `status=504, upstream=10.30.2.25:8080` |
| NGINX timing | Connect 3 ms, `header_time` absent, upstream time 30 s |
| NGINX error log | `upstream timed out while reading response header` |
| DNS & routing | Correct upstream IP chosen; TCP handshake succeeded |
| Proxy→backend PCAP | HTTP request bytes reached backend and were ACKed |
| Backend app log | Request ID entered handler at +20 ms |
| DB / pool | 20/20 connections active, lock wait 45 s |
| Backend final state | App logged 200 at +46 s after proxy 504 |
| Ruled-out hypotheses | DNS, TCP connect, and upstream TLS failures for measured flow |
| Scoped root cause | Backend lock/pool wait exceeded proxy response deadline |
| Unknowns | Untested zones, IPv6, HTTP/2 streams, SQL cancellation semantics |
| Remediation owner | App/DBA + ingress/network coordination |
| Proposed fix | Resolve lock blocker/transaction + cap concurrency and cancellation under change control |
| Avoid doing | Raising `proxy_read_timeout` 30→120 s without SLO/capacity review |
| Verification | p99, 504 rate, pool pending, DB locks, attempt traces, zero duplicate writes |
| Security checks | Denied sources remain blocked; TLS verification unchanged |
| Rollback | Change ID, stop/rollback thresholds, post-rollback monitoring |

**Proportionate conclusion:**

> For request `lab-R123`, the edge received and forwarded a 504 emitted by ingress. NGINX ingress established upstream TCP in ~3 ms and the request reached the Java handler, yet response headers missed the 30-second deadline. Correlated Java/DB telemetry for the exact request ID confirms a ~45-second lock wait finishing after the proxy timed out. **For this flow, 504 resulted from delayed backend response due to database contention**, not TCP connect failure. Verify remediation across end-to-end latency, proxy 504 rates, DB locks, and retry/cancellation behavior rather than simply raising timeouts.

### 43.2. How to Write an Insufficient-Evidence Report

> Initial observation: users see HTTP 502 on `/checkout` post-rollout. We currently lack proxy upstream target, request ID, error details, selected IP family, and backend arrival logs, and have not yet established whether edge, ingress, or backend emitted the status. **Open hypotheses** include wrong target port, upstream TLS/mTLS mismatch, stale pooled sockets, and backend protocol errors. Next steps: gather client UTC/status, access + error logs per proxy, route/DNS/TCP/TLS state, and backend request IDs; **insufficient basis** to edit `proxy_connect_timeout`, `proxy_read_timeout`, or firewalls yet.

Writing "insufficient evidence" when telemetry is missing is **professional engineering**, avoiding false root causes. Where access boundaries block logs, escalate cleanly to the owning team naming the exact probe required.

### 43.3. Per-Request / Per-Attempt Template

```text
INCIDENT_ID / OWNER:
CHANGE_ID / LAST_KNOWN_GOOD:
EVENT_WINDOW_UTC / CLOCK_SYNC:
CLIENT_SOURCE / IDENTITY / NETWORK_NAMESPACE:
REQUEST_METHOD_PATH (REDACTED):
REQUEST_ID / TRACE_ID:
HTTP_VERSION / PROTOCOL / IP_FAMILY:
CLIENT_REMOTE_IP / PROXY_USED:
CLIENT_STATUS_OR_EXCEPTION:
CLIENT_DNS_CONNECT_TLS_TTFB_TOTAL:
EDGE_RESPONDER / STATUS / UPSTREAM_STATUS:
INGRESS_PROXY_RESPONDER / STATUS / RESPONSE_DETAILS:
PROXY_SELECTED_UPSTREAM_IP_PORT:
PROXY_CONNECT_HEADER_RESPONSE_TIMES:
PROXY_ERROR_LOG_MATCH:
UPSTREAM_ATTEMPT_COUNT / HOSTS:
TCP_SYN_SYNACK_RST_FIN_CAPTURES:
PROXY_TO_BACKEND_TLS_SNI_CERT_MTLS:
BACKEND_REQUEST_ARRIVAL / HANDLER_SPAN:
BACKEND_DEPENDENCY_DB_POOL_LOCK_TRACE:
BACKEND_RESPONSE_GENERATED_AND_DELIVERED:
BUSINESS_OUTCOME / IDEMPOTENCY:
OBSERVED_FACTS:
HYPOTHESES_SUPPORTED:
HYPOTHESES_NOT_YET_TESTED:
REMEDIATION_PROPOSAL / OWNER / APPROVAL:
ROLLBACK_TRIGGER_AND_PLAN:
POST_CHANGE_POSITIVE_NEGATIVE_TESTS:
POST_CHANGE_P95_P99_RETRY_RATIO:
LIMITATIONS_AND_SECURITY_REDACTION:
```

Store only **authorized log/capture references**—never copy `Authorization`/cookies/JWTs, DB passwords, payment bodies, customer SQL data, or private keys into tickets. Redact even client IPs and internal metadata per retention policy.

## 44. Post-Fix Verification Matrix: Status Codes Alone Never Close an Incident

### 44.1. Positive Boundary Tests

| Branch | What to Measure | Expected |
|---|---|---|
| Client→edge DNS/TCP/TLS | Resolved A/AAAA, chosen IP, SYN/TLS, cert trust | Matches IP family, TLS policy, and routing |
| Edge→ingress | Selected origin, TCP/TLS, response details | Zero origin connect/SSL errors |
| Ingress→backend | Upstream IP:port, TCP/TLS/mTLS, HTTP request ID | Backend logs request arrival |
| Backend→DB/dependency | Handler latency, pool depth, SQL/HTTP/gRPC outcome | Finishes within budget without abnormal queues |
| Response return | Backend writes, proxy reads, edge relays, client receives | Valid status and full body without reset/truncation |
| HTTP 502/504 rates | Per proxy, target, route, zone, IP family | Back to SLO baseline without retry masking |
| Idempotent retries | Attempts per logical call, backoff, deadline | Strictly bounded; no retry storms |
| Non-idempotent writes | Business keys and transaction state | Zero duplicate writes or charges |
| Long-lived streams | WebSocket/gRPC streams, idle reuse, draining | Reconnects and drains cleanly per contract |
| Bulk responses | Small, medium, and large authorized payloads | Zero PMTUD/streaming stalls; lengths/checksums match |

Not every architecture uses IPv6, QUIC, or gRPC; mark out-of-scope rows **N/A with justification** rather than faking PASS. Missing monitoring or request IDs remain **UNKNOWN** with release risk flagged.

### 44.2. Negative Security Tests

| Authorized Check | Expected |
|---|---|
| Denied source subnet / canary identity | Private service access denied |
| Missing or invalid mTLS client identity | TLS/mTLS handshake fails per policy |
| Admin endpoint AuthZ | 403/401 enforced; zero edge bypass |
| Invalid Host / SNI in lab | Never routes to wrong tenant or backend |
| Unintended IPv6 exposure | Zero public exposure added by `::/0` fixes |
| Direct backend bypass | Traffic cannot skip edge/WAF/egress proxies |
| Configured rate limits / quotas | Stay active rather than disabled to hide 502s |

Negative checks are **never** open licenses to port-scan or brute-force—use tight canary checks under owner authorization, or verify effective policies read-only where probing is forbidden.

### 44.3. Soak Windows Must Span Original Triggers

If 502s appeared **only on first calls after 12 minutes idle**, an immediate `GET` at t+30 s validates nothing—verify pooled C1 past idle alongside fresh C2. Where 504s struck at 200 RPS bursts, one `GET` measures no concurrency (yet **never fire unapproved bursts against production**—use existing load telemetry, staging load tests, and rate-limited canaries).

### 44.4. Rollbacks Outlive Config Diffs

Rolling back routes, NAT, LBs, or certs leaves lingering **DNS caches, pooled TCP sockets, conntrack state, active retries, TLS sessions, and draining Pods**. Re-measure both existing and new traffic, error rates, security invariants, and business state after every rollback before declaring recovery.

## 45. Evidence-Backed Team Handoffs

| Closest Owning Team | Required Evidence to Attach |
|---|---|
| DNS / Network | Resolved A/AAAA from source, chosen IP, FIB, SYN/return path, flow log IDs |
| Firewall / Security | Matched rule/source identity, drop/reject counters, positive & negative test results |
| Cloud / LB / Ingress | Origin/target selection, LB vs target status, timeout and connection logs |
| Service Mesh | Upstream cluster/host, response flags/details, `UPSTREAM_TRANSPORT_FAILURE_REASON` |
| Backend App | Request ID arrival, handler spans, queues/GC, header/body write timestamps |
| DBA / Platform | Hikari active/pending, DB locks/slow SQL, statement and transaction timeouts |
| Client SDK | Library version, retry counts, connect/read/total timers, socket pooling |
| SRE / Change Owner | Baseline/SLO/error budgets, approved change ID, canary, rollback, security sign-off |

Strong handoffs avoid vague "network issue" or "backend issue" labels—they cite the **last PASSing milestone** and the **exact unverified boundary**. Example:

> Proxy→backend TCP established cleanly; backend handler logged request ID and stalled 25 s waiting on Hikari pool before NGINX emitted 504 at 30 s. App/DBA to inspect DB locks, pool sizing, and cancellation; ingress team to track upstream timers and client budgets. Zero signs of upstream TCP drops on this flow.

Where evidence remains inconclusive, list competing hypotheses with the **exact measurements needed** rather than bouncing tickets aimlessly.

## 46. Final Checklist and Wrap-Up

### 46.1. Incident Response Checklist

- [ ] Recorded source, URL/method, UTC window, impact, protocol, real remote IP/family, and client timeout/status.
- [ ] Confirmed whether the client received **HTTP 502/504** vs a client exception—never calling `http_code=000` an HTTP status.
- [ ] Identified **which layer emitted the status** across CDN/edge, ingress, Envoy/mesh, inner proxy, and backend.
- [ ] Correlated request/trace IDs across every hop, logging separate retries/attempts and checking log completeness.
- [ ] Evaluated **client→proxy frontend** and **proxy→upstream backend** as separate connections.
- [ ] Recorded selected upstream IP:port, source interface, source identity, and effective proxy env vars.
- [ ] Distinguished client DNS vs upstream proxy DNS, A/AAAA/IPv4/IPv6, proxy bypasses, and FQDN/SNI.
- [ ] Where `--resolve` forced IPs, documented DNS overrides while verifying hostname/cert checks remained enabled.
- [ ] Checked TCP SYN/SYN-ACK/RST/retransmissions and return paths at the **exact boundary** rather than guessing drops from one capture.
- [ ] Inspected frontend and upstream TLS/mTLS separately (SNI, SAN, ALPN, truststores, workload identities).
- [ ] Never used `curl -k`, trust-all managers, or disabled mTLS as a PASS check.
- [ ] For NGINX, read `$status`, `$upstream_status`, `$upstream_addr`, connect/header/response timings, and error logs.
- [ ] Checked multi-upstream attempt lists and retries so final HTTP 200 did not mask initial 502s.
- [ ] For Envoy, read upstream cluster/host, response flags/details, and `UPSTREAM_TRANSPORT_FAILURE_REASON` per version.
- [ ] For cloud LBs, separated LB-generated vs target-generated statuses alongside sampling/aggregation limits.
- [ ] Separated connect timeouts, upstream header/read timers, client deadlines, body streaming timeouts, and idle keep-alives.
- [ ] Never treated `proxy_read_timeout` as wall-clock deadline or assumed every 30 s 504 equals an NGINX timer.
- [ ] Verified backend handler arrival before assuming slow app logic; never let late backend 200 erase proxy 504.
- [ ] Inspected worker queues, Hikari/JDBC pools, SQL locks, GC, CPU, and downstream calls once requests hit handlers.
- [ ] For header/protocol 502s, audited Host/port, HTTP/1.1↔H2 mismatch, oversized headers, framing, and buffers.
- [ ] For post-idle 502s, compared reused socket C1 vs fresh C2, FIN/RST, NAT/LB idle state, and server closes.
- [ ] For deploy-window failures, audited Pod/EndpointSlice readiness, health transitions, and draining/`GOAWAY`.
- [ ] Checked HTTP/2, gRPC, WebSocket, and QUIC protocol mechanics directly rather than using HTTP/1.1 `GET` as a proxy.
- [ ] For large-payload 504/resets, checked PMTUD/MSS/ICMPv6 and streaming/body timers rather than guessing DNS.
- [ ] Across proxy chains, distinguished **generated vs forwarded** statuses without trusting `Server` headers blindly.
- [ ] Computed elapsed times cleanly (never summing cumulative `curl` markers) and synchronized logs in UTC.
- [ ] Audited client and proxy retry policies, backoff/jitter, global budgets, cancellation, and attempts per logical request.
- [ ] Never blindly retried non-idempotent POST/commits on 502/504 without business reconciliation.
- [ ] Executed authorized **positive controls** at the real source plus owner-approved **negative security checks**.
- [ ] Never opened `0.0.0.0/0`/`::/0`, exposed public ports, bypassed WAF/NetworkPolicy/AuthZ, or disabled TLS to hide codes.
- [ ] Kept Docker Compose labs inside an isolated sandbox, bound strictly to loopback, and cleaned up only the lab project.
- [ ] Never restarted clusters, flushed conntrack, cleared VPN SAs, injected unauthorized load, or scanned production arbitrarily.
- [ ] Monitored post-change p95/p99 latency, per-hop 502/504, retransmissions/RST, pool/DB load, retries, and security metrics.
- [ ] Extended observation over the **real trigger pattern** (idle gaps, load peaks, rotations, drains) beyond one post-fix `GET`.
- [ ] Attached change owner/approval, rollback triggers, and post-rollback verification.
- [ ] Documented **observations, bounded conclusions, missing data, next checks, and incident closure criteria**.

### 46.2. One-Page Quick Reference

| What You Observe | What Remains Unproven | Next Evidence Needed |
|---|---|---|
| HTTP 502 | Backend emitted 502 | Identify responder, `upstream_status`, and error reason |
| HTTP 504 after 30 s | Firewall drop or NGINX read timeout | Effective timers per hop, upstream header/response timeline |
| Proxy TCP/443 healthy | Backend reachable | Proxy→backend SYN/TLS/HTTP and target mapping |
| Backend logs 200 | Client received 200 | Proxy deadline, write/read timestamps, client status |
| NGINX `status=502, upstream_status=502` | Origin app emitted 502 | Upstream capture/protocol checks and inner proxy logs |
| NGINX connect 2 ms, no header | TCP failed | Backend arrival, DB/queues, header wait |
| Envoy `UF` | Host is dead | Transport failure reason, target IP, listener/route/TLS |
| Client timeout without HTTP reply | Gateway returned 504 | Client/proxy logs, cancellation, whether headers committed |
| Default HTTPS 200 | Both IPv4 and IPv6 healthy | Forced family checks, real IP, check fallback masking |
| Retry succeeded | First attempt was healthy | Attempt metrics, connection IDs, business outcome |
| Widening firewall cleared 200 | Remediation passes | Negative controls and least-privilege policy review |

### 46.3. Conclusion

**502 and 504 are symptoms of multi-component interactions, never single-component locations.** `502` typically directs investigation toward **upstream connectivity, TLS, protocol framing, resets/EOF, and responder identity**; `504` typically directs investigation toward **which timer expired, whether requests reached the backend, and what the backend stalled on**. Still, zero rigid rules exist: an edge can forward an ingress 504, an ingress can forward an inner gateway 502, and a backend can commit and log 200 **after the client already timed out**.

The reliable workflow is: **pin one request ID, source, and time window → identify which proxy emitted vs forwarded the status → layer DNS, IP/routing, TCP, TLS, and HTTP → separate frontend and upstream connections → correlate NGINX/Envoy/LB logs, packet captures, and backend/DB traces → audit timeout/retry budgets and business state → fix strictly the proven component → verify latency, status, data correctness, and security over an adequate soak window**. Never bump timeouts, open firewalls, or toggle retries solely because 502 or 504 appeared.
