# Checking When Health Checks Differ from Real Application Requests

A load-balancer dashboard reports **100% healthy backends**, yet users still receive `502 Bad Gateway`, `503 Service Unavailable`, `504 Gateway Timeout`, TLS errors, or gRPC `UNAVAILABLE`. This is not a contradiction: **a health check measures only one specific check contract**, from one specific source, at specific intervals. It does not prove every business request traversing different network paths, hostnames, protocols, routes, permissions, load, or dependencies will succeed.

For example, the load balancer sends `GET /healthz` over HTTP to `10.20.0.15:8080` and receives `200 OK`. Users, however, send `POST /api/orders` over HTTPS with `Host: shop.example.com`, a JWT, a JSON body, HTTP/2, and database access. The probe proves only that the HTTP port and a single handler returned 200 from the load balancer's vantage point; it **has not verified** client-facing TLS, the `/api/orders` route, authentication, database connectivity, or behavior under load.

This lesson belongs to the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module. The method is to establish symptoms and scope, reconstruct the DNS → IP/routing → TCP → TLS → HTTP/gRPC path, compare health checks against real requests on **each hop**, and read logs and packet captures to isolate the root cause before changing configuration.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **active vs passive health checks**, L4 TCP vs L7 HTTP/gRPC probes, and liveness, readiness, and startup; state what a `healthy` result **actually verifies**.
2. Build a comparison matrix between health checks and real application requests across source IP, destination, hostname/SNI, protocol, method, path, headers, authentication, body, expected status, and timing/load.
3. Separate **client → proxy/load balancer** and **proxy → backend** hops; locate the exact component generating `502/503/504` or gRPC errors via request IDs and upstream logs.
4. Use `curl`, `openssl s_client`, DNS/TCP observation tools, and gRPC health probes (when available) to run controlled tests without mutating production data.
5. Analyze false-healthy, false-unhealthy, per-node/per-zone skew, HTTP/1.1–HTTP/2 differences, sticky sessions, and dependency overload.
6. Interpret thresholds, intervals, timeouts, transient states, connection draining, and recovery mechanisms without mistaking dashboard health state for the fate of every live request.
7. Write an evidenced report identifying the first failing layer, risks of proposed changes, and post-change verification.

In examples, hostnames `shop.example.com`, `api.example.com` and addresses `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are for **documentation**, not real Internet test endpoints. Private IPs like `10.20.0.15` illustrate internal networks. Replace them with authorized addresses and system names.

## 2. First Identify Which Layer the Health Check Tests

### 2.1. Probe Types Are Not Equivalent

| Type | Illustrative Check | What Passing Proves | What Passing Does Not Prove |
| --- | --- | --- | --- |
| **L3/ICMP** if enabled | ICMP echo to host | ICMP reply along probe path. | TCP port, HTTP, TLS, app, or DB. |
| **L4/TCP** | TCP connect to `10.20.0.15:8080` | TCP handshake completed from probe source in window. | Valid HTTP response, auth, TLS certificate, gRPC. |
| **TLS handshake** | TLS connect to `app.example.com:443` | TLS handshake completed under test client/policy. | Certificate hostname verification or right ALPN unless checked; business HTTP. |
| **L7 HTTP** | `GET /healthz`, expected status `200` | Probe handler met configured HTTP criteria. | Other routes, bodies, JWT, database, high load. |
| **gRPC health** | Call `grpc.health.v1.Health/Check` | Health service returned expected status for queried service name. | All gRPC methods, dependencies, or user permissions succeed. |
| **Synthetic transaction** | Controlled read workflow using test data | One near-business flow works from the synthetic source. | Every payload variant, user, region, or peak load moment. |

Distinguish **TCP connect success** from **receiving HTTP 200**, and HTTP 200 from **business success**. A backend can accept TCP even while its application thread pool is deadlocked; the health endpoint might run on a separate executor and still return 200.

### 2.2. Active and Passive

- **Active health check:** proxy/load balancer sends periodic probes and updates backend status based on status codes, timeouts, and success/failure counts.
- **Passive health / outlier detection:** proxy observes errors from **real traffic**, such as TCP connect failures, resets, or HTTP/gRPC upstream failure rates, and may eject or deprioritize targets per policy.
- **Combined health state:** a product may combine both or use its own model. Do not assume all load balancers support passive outlier detection or use identical HTTP status codes.

Passive health has the advantage of seeing real request failures, yet also limitations: low traffic yields small samples, errors may be client/payload-driven, and ejecting too many nodes can starve capacity. Active health runs on a steady cadence yet is often overly simplistic. Inspect configuration/metrics for **the exact device in use**.

### 2.3. Liveness, Readiness, and Startup

In application/container architectures, these serve distinct purposes:

- **Liveness:** does the process need a restart because it is no longer operating as expected? Liveness failures may trigger orchestrator restarts.
- **Readiness:** is the instance ready to receive traffic along the serving path? Readiness failures typically remove it from selected endpoints once configuration/endpoint updates propagate.
- **Startup:** has the instance finished slow initialization before other probes apply, depending on platform?

In Kubernetes, liveness/readiness/startup probes have their own mechanics; readiness **does not guarantee** the entire database or every user request succeeds, and EndpointSlice/routing propagation is not instantaneous in wall-clock time. Do not treat a `/live` returning 200 as sufficient for `/ready` when the service must bootstrap, register handlers, or load configuration.

**Avoid cascading failures:** liveness depending on an external database can restart the entire cluster during DB blips; readiness depending on too many shared services can pull every backend out of the pool at once. Choose dependencies per probe by design and risk, not simply "the more a health check checks, the better".

## 3. An Application Has Multiple Connection Paths

### 3.1. Frontend and Upstream Are Two Independent Hops

~~~mermaid
flowchart LR
    U["User / client"] -->|"DNS, TCP/TLS, HTTP/2"| L["LB / reverse proxy"]
    H["Health checker"] -->|"GET /healthz HTTP/1.1"| B1["Backend A"]
    H -->|"GET /healthz HTTP/1.1"| B2["Backend B"]
    L -->|"HTTP/1.1 or h2/gRPC upstream"| B1
    L -->|"HTTP/1.1 or h2/gRPC upstream"| B2
    B1 --> D["Database / cache / queue"]
    B2 --> D
~~~

This is a **conceptual** diagram. The health checker may live inside the LB, a sidecar, or another control plane; it may use a separate management network. Some LBs do TLS passthrough, others terminate TLS and open new upstream connections, and others use QUIC/HTTP/3 at the frontend. Record the **actual structure of each request**.

### 3.2. Healthy Probes and Failing Requests Can Both Be True

Example:

~~~text
Probe:
  10.20.0.10 -> 10.20.0.15:8080
  HTTP/1.1 GET /healthz
  Host: 10.20.0.15
  No authorization, no body
  200 OK in 4 ms

Real request:
  Client -> shop.example.com:443 -> LB
  TLS SNI: shop.example.com, ALPN: h2
  POST /api/orders (JWT, JSON, content-type application/json)
  LB -> 10.20.0.15:8080 or 10.20.0.16:8080
  Handler requires DB and queue
  503/504 or timeout on one hop
~~~

The probe may evaluate **accurately** under its contract while real requests fail. The investigation's job is finding **which difference is causally linked to the failure**, not tweaking the probe to turn it "red" to match intuition.

## 4. Building a Comparison Matrix: Health Check vs Real Request

This is the most important tool of this lesson.

| Attribute | Health Check | Real Request | Risk When Different |
| --- | --- | --- | --- |
| **Source** | LB or probe node IP/subnet | Client via Internet/VPN or a proxy | ACL/routing allows probe yet blocks users; asymmetric path/return path |
| **Destination** | Direct target IP, port `8080` | VIP `443` and specific upstream backend | Different TLS/frontend/port/protocol |
| **DNS** | Static IP/target registry | Hostname with A/AAAA, split DNS | Client picks different IP/edge |
| **SNI** | No SNI or internal health name | `shop.example.com` | Different TLS virtual host/certificate/routing |
| **ALPN/HTTP version** | HTTP/1.1 | HTTP/2 or gRPC over h2 | Frontend/upstream protocol errors, h2 streams |
| **Method** | GET | POST/PUT/PATCH | Different handler, idempotency/side effects, WAF rules |
| **Path** | `/healthz` | `/api/orders` | Routing rule or API handler fails |
| **Host/`:authority`** | Internal backend IP/hostname | Customer-facing public hostname | Different virtual host/multi-tenant route |
| **Headers** | Probe User-Agent, no token | Authorization, Origin, Content-Type, cookies | Auth, CORS, WAF, routing, session affinity |
| **Request body** | Empty | JSON/protobuf or large upload | Size limits, parser, storage, stream timeouts |
| **Dependencies** | No DB needed | Reads/writes DB, queue, cache, object store | Probe 200 while business calls 5xx |
| **Timing/load** | Every 10–30 s, tiny body | Bursts of req/s, peak hours | Exhausted worker pools, slow queries, saturation |
| **Expected status** | Usually a single code/range | HTTP status + JSON schema or `grpc-status` | HTTP 200 still fails business logic |
| **Connection reuse** | Fresh connections or separate health pool | Keep-alive, HTTP/2 multiplex, upstream pool | Stale sockets, max connections, idle timeouts |
| **Client identity** | Intentionally exempt from auth/WAF | Specific user/role/tenant | Only one cohort of customers fails |
| **TLS trust/mTLS** | TLS disabled or separate trust | Hostname cert/mTLS policy | Probe healthy while client handshake fails |

**You do not need to make probes identical to real requests.** A readiness probe must be cheap, fast, side-effect-free, and operationally meaningful. To catch deep business failures, add separate **synthetic transactions** or real-traffic metrics; never turn a probe called dozens of times per minute into a production POST creating orders.

## 5. Reading Health Check Design as a Contract

### 5.1. Questions to Answer from Configuration

Before running tools, document:

1. Which **target group/pool**? Which IPs/ports, nodes, zones, versions, and weights are registered?
2. Is the probe **TCP**, **TLS**, **HTTP/HTTPS**, or gRPC? Which IPv4/IPv6 family and port?
3. Which method/path/Host header/SNI? Any authorization, client cert, or ALPN?
4. Which status counts as healthy? Does it inspect response body or only headers/code?
5. What are the interval, timeout, success/failure thresholds, and warm-up/startup/grace periods?
6. How long is healthy state cached, and who updates it? Is passive health/ejection enabled?
7. When a node goes unhealthy, how are **new connections** vs **existing connections** handled?
8. When all backends are unhealthy, does the device return 503, fail-open, or follow another policy?
9. Are there deregistration delays, connection draining, and sticky sessions?
10. Are there multiple distinct health checks across CDN, API gateway, service mesh, LB, and orchestrator?

Do not assume default thresholds/intervals from generic docs because each product and version has its own behavior. Nor assume a node shown healthy on one dashboard implies **every LB instance** in every zone shares that state.

### 5.2. Thresholds and Observation Windows

Suppose a **hypothetical** configuration:

~~~text
interval = 10 s
timeout = 2 s
unhealthy_threshold = 3 consecutive failures
healthy_threshold = 2 consecutive successes
~~~

If an instance starts failing right after a passing probe, it may continue receiving selections until three failures accrue, plus timeout, scheduling, propagation, and state update delays. **Never say it always takes exactly 30 seconds** to mark unhealthy; actual timing depends on probe schedule and LB internals.

Conversely, a newly recovered backend may return 200 to direct tests yet remain below its success threshold to rejoin the pool. Compare state transition timestamps, probe logs, and request errors on the same UTC timeline.

### 5.3. Health State Differs from Traffic State

A backend can be:

- **Healthy + receiving traffic**: normal.
- **Healthy + receiving no traffic**: weight 0, unmatched route, sticky sessions, zone policy, or unselected.
- **Unhealthy + still holding old connections**: connection draining / in-flight requests not yet finished.
- **Unhealthy + still receiving new requests**: special policy, stale state, all targets unhealthy with fail-open, or LB-bypassing path.
- **Not registered + receiving traffic**: direct path traffic, stale cache/config, or another mesh/LB.
- **App recovered yet LB still unhealthy**: waiting on threshold, probe route mismatch, or state propagation.

Do not assign cause from dashboard labels alone; correlate **target selection logs and actual traffic paths**.

## 6. L4/TLS Differences That Let Probes Pass While Users Fail

### 6.1. Passing TCP Health Does Not Guarantee a Healthy HTTP Service

A successful TCP connect proves only that at probe time a TCP path reached the listener; it does not guarantee:

- Handlers route the HTTP path properly;
- Thread/worker pools have capacity for requests;
- HTTP responses complete within SLA;
- Backend reaches DB/cache/queue;
- TLS certificates are valid or HTTP/2 is supported;
- Large request bodies are accepted and completed.

Systems whose network listener is decoupled from business worker threads can keep accepting TCP connects while real requests hang or fail.

### 6.2. TLS Handshakes Can Differ by SNI and Trust

Probes may use plain HTTP to backend port 8080, while clients hit HTTPS port 443 at the edge. If the edge certificate has the wrong hostname, **the backend remains healthy**. A TLS backend hosting multiple virtual hosts can also:

- Return a default certificate to probes lacking SNI;
- Return a valid cert for the probe's SNI yet wrong cert for another tenant hostname;
- Require mTLS for real upstreams while probes omit client certs;
- Negotiate ALPN `http/1.1` when gRPC upstreams require `h2`.

Prove via TLS handshakes to the **exact peer, port, and SNI** of the failing hop. Do not use direct `openssl s_client` to the backend as a substitute for browser→edge tests when TLS terminates at the edge.

### 6.3. IPv4/IPv6 and Return Paths

An LB probe may use IPv4 from an internal subnet while clients pick AAAA/IPv6 on the VIP. Passing IPv4 health checks does not test IPv6 routing/ACLs/ND or user connectivity. Inbound SYN to the backend may succeed from the LB while return SYN-ACK to a direct test client is asymmetric and blocked.

Record **source IP, destination IP, and 5-tuple** at each hop, including SNAT/PROXY protocol/`X-Forwarded-For` if present. Distinguish addresses **logged in HTTP headers** from actual TCP peer IPs; `X-Forwarded-For` is trustworthy only when set across a controlled, trusted proxy chain.

## 7. L7 Differences Often Matter More Than Healthy Counts

### 7.1. Host and Path Routing

In reverse proxies using virtual hosts, HTTP/1.1 `Host` or HTTP/2 `:authority` can drive routing:

~~~text
Probe:       GET /healthz
Host:        10.20.0.15
Route:       default health handler -> 200

User:        POST /api/orders
Host:        shop.example.com
Route:       application v2 -> DB -> timeout / 503
~~~

Changing path, method, and Host together makes it impossible to isolate the failing variable. A solid comparison checks the same path via original hostname and backend IP using `curl --resolve`, preserving SNI/Host; use only **side-effect-free** methods in production, or authorized test payloads.

### 7.2. Methods and Bodies

`GET /healthz` does not measure:

- Whether `POST /api/orders` can write data;
- How the backend parses JSON/protobuf, validates schemas, or handles file uploads;
- Whether request body/chunked transfer/HTTP/2 streams are truncated by proxy size/timeout limits;
- Transactions touching DB, queue, or payment providers;
- Idempotency keys, auth scopes, or per-user session state.

Testing side-effect routes requires sandboxes, test tenants, idempotency/cleanup, rate caps, and approval. Never fire real order-creation POSTs just to prove health.

### 7.3. Authorization and WAF

Health checkers typically hit a public/allowlisted path, whereas users traverse JWTs, API keys, CSRF/CORS, WAF, rate limiting, or geo/IP policies. Health 200 with user 401/403/429 **does not necessarily mean an unhealthy backend**. Identify who emitted the status:

- 401: missing/invalid authentication, from proxy or app.
- 403: authorization/WAF/policy rejection.
- 429: rate limiting or quota.
- 404: path/virtual-host route missing or not yet deployed.
- 500: internal failure in a processing component.
- 502: gateway received no valid upstream response in context.
- 503: unavailable capacity or service/gateway actively reporting unavailable.
- 504: gateway waited on upstream beyond configured deadline.

Status codes **suggest the layer**, not an absolute root-cause mapping. Cross-check response headers, server/gateway logs, and request IDs to confirm who generated the code.

### 7.4. HTTP/2, gRPC, and WebSocket

L7 health checks may use HTTP/1.1 GET while real requests use:

- HTTP/2 over TLS with ALPN `h2`;
- Native gRPC over HTTP/2, requiring compatible upstream protocol and `grpc-status` trailers;
- WebSocket `Upgrade` handshakes or long-lived streams;
- Frontend HTTP/3 over QUIC/UDP, proxied to the backend over HTTP/2 or HTTP/1.1.

If gRPC client→gateway uses h2 yet gateway→backend speaks only h1, an HTTP GET 200 health check **does not prove the gRPC upstream contract is met**. Verify gRPC health/methods on the exact hop, not just an HTTP GET health endpoint.

## 8. Load, Dependencies, and Timing: False Healthy Is Not Always a Bad Probe Config

### 8.1. Health Endpoints May Be Decoupled from Dependencies

A `/healthz` returning `ok` from memory can stay up while the DB is unreachable, cache cluster is broken, or message queue is down. That may be a **valid liveness design**, yet insufficient as readiness for a request-serving DB-dependent workload.

There is no one-size-fits-all choice:

- Liveness should avoid fragile dependencies that trigger cascading restarts.
- Readiness can verify **basic serving capability** and essential local conditions, while weighing whether a shared dependency outage should drain all nodes simultaneously.
- Out-of-pool synthetic probes track business flows without ejecting individual nodes.
- Real-traffic metrics/errors expose failure modes simple probes miss.

### 8.2. Light Health Probes vs Heavily Loaded Real Requests

A probe every 10 seconds can return 200 even when the backend:

- Has only one idle worker left while real requests queue;
- Suffers slow DB queries on a single API route;
- Exhausts FDs/connection pools on outbound calls;
- Hits GC pauses/CPU throttling under load;
- Hits per-tenant rate limits or cache miss storms.

To prove load-dependent failure, compare **p50/p95/p99 latency, error rate, active requests, queue depth, CPU, memory, FDs, connection pools, and DB latency** over the same window. Do not use average `/healthz` latency to represent `POST /api/orders` p99.

### 8.3. Data Source and Zone Skew

A node in zone A reaches zone A's DB fine, while a node in zone B fails DB connectivity or secret rotation, yet both return `/healthz` 200. Or probes travel from an admin network on a private path while user traffic traverses WAF/CDN with different policies.

Group metrics by **region/AZ, zone, backend ID, deploy version, client source, and endpoint**. A 5% aggregate error rate can hide that backend B is failing 100% while receiving 5% of traffic.

## 9. Operational LB Signals That Must Be Read Together

| Metric | Question It Helps Answer | Trap |
| --- | --- | --- |
| Target healthy/unhealthy count | Which nodes does the pool currently deem available? | Does not show which node each request hit. |
| Health check success/failure + reason | Did the probe fail at TCP, TLS, status, or timeout? | Detailed reasons may not be logged at default verbosity. |
| Target selection / upstream IP | Which backend did the LB choose for request ID? | One request may retry across multiple upstreams. |
| Frontend response status | What did the client receive from the edge? | Not the backend's true status if the proxy generated the error. |
| Upstream status/connect/header/response time | Which proxy→backend phase failed? | Metric semantics vary by LB/context. |
| Retry count / passive ejection | Did the LB retry or avoid unhealthy nodes? | Retries can mask errors, raise load, and skew stats. |
| Request/connection rate | Real traffic vs probe load? | Requests/s does not equal new connections/s. |
| Queue depth / saturation | Is there worker/pool congestion? | Separate frontend queues from backend queues. |
| TLS errors, SNI, ALPN | Which TLS failed before HTTP? | Frontend and upstream TLS are separate handshakes. |
| HTTP/gRPC status and app request ID | Did business logic actually complete? | HTTP 200 does not guarantee gRPC `grpc-status: 0` or valid JSON. |

Record **probe state at the exact time of failing requests**, not just dashboard screenshots taken post-incident. Account for UI/metrics pipeline lag and aggregated counters.

## 10. Baseline Tools: DNS and TCP Before Checking HTTP Health

### 10.1. Verify Hostname Resolution and Selected IP

~~~bash
# On systems with dig: inspect A/AAAA and CNAME, including RCODE/TTL.
dig app.example.com A
dig app.example.com AAAA
dig app.example.com CNAME

# Test application path via same URL; remote_ip may be VIP/proxy.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://shop.example.com/healthz
~~~

cURL timing fields are generally **cumulative timestamps** from transfer start; do not sum `dns + tcp + tls` for total. `remote_ip` is the peer cURL connected to—potentially a VIP, CDN, or forward proxy, not necessarily the backend.

A single `dig` from a terminal does not prove the app/browser used the same resolver, DoH, or cache; record client, timestamp, and real resolver.

### 10.2. Verify TCP/TLS Per Hop

If TCP connect to a backend fails, L7 health may still appear green on **another port** or hop. On Linux:

~~~bash
# Live serving sockets.
ss -tnp state established
ss -lntp

# Route to illustrative IP; substitute verified real IP.
ip route get 10.20.0.15
~~~

For HTTPS and TLS virtual hosts, test with exact SNI:

~~~bash
openssl s_client \
  -connect 192.0.2.40:443 \
  -servername shop.example.com \
  -verify_hostname shop.example.com \
  -verify_return_error \
  -alpn h2,http/1.1 -brief </dev/null
~~~

This tests **the connected TLS peer**, without sending an HTTP request or gRPC method. If the LB terminates TLS and calls the backend over plain HTTP, running OpenSSL against the plain backend will fail **by design**; verify the hop's actual protocol first.

## 11. Using cURL to Compare Probes and Real Requests Safely

### 11.1. First Step: Run the Equivalent Probe Check

Suppose the health checker sends HTTP GET to an internal backend:

~~~bash
# Simulated command run from an authorized source toward the backend.
curl --http1.1 --retry 0 --connect-timeout 2 --max-time 5 \
  -sS -D - -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  http://10.20.0.15:8080/healthz
~~~

Yet this **is not necessarily the exact health check** if the LB sends a different `Host` header, custom headers, uses another proxy/network namespace, or performs a TCP/TLS check at another layer. Never say "emulated exact LB probe" without matching request format and source vantage.

### 11.2. Preserve the Right Host for Virtual Hosts

If the backend routes by `Host: shop.example.com` over plain HTTP:

~~~bash
curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: shop.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.15:8080/healthz
~~~

With HTTPS, setting only the `Host` header **does not ensure SNI and certificate verification use that hostname**. Keep the hostname in the URL or use `--resolve` to pin the IP while retaining TLS identity.

### 11.3. Pin Backend HTTPS IP While Keeping Original Hostname

~~~bash
# Only when backend itself terminates TLS/HTTPS on :443.
curl --resolve shop.example.com:443:192.0.2.40 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} tls=%{time_appconnect}s total=%{time_total}s\n' \
  https://shop.example.com/healthz
~~~

`--resolve` keeps URL `shop.example.com`, so SNI and hostname verification on direct HTTPS connections use that name. It helps compare IPs, yet **does not guarantee bypassing a forward proxy**: when cURL traverses a proxy, the proxy may resolve the origin. Inspect `curl -v` and proxy config; do not bypass mandatory organizational proxies.

If the backend listens on another port, use `--connect-to` and document the tested hop:

~~~bash
curl --connect-to shop.example.com:443:10.20.0.15:8443 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://shop.example.com/healthz
~~~

This command **only makes sense** if backend port 8443 serves TLS for that SNI/hostname. If upstream is plain HTTP, test plain HTTP rather than forcing TLS against architecture.

### 11.4. Compare the Real User Route Against the Probe

Suppose the API exposes an authorized **read-only, side-effect-free** endpoint:

~~~bash
# A. Probe path (no auth required).
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'probe http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://shop.example.com/healthz

# B. Business read route; use only authorized endpoint/test account.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -H 'Accept: application/json' \
  -w 'app http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://shop.example.com/api/catalog
~~~

If the app route requires authorization, supply test credentials issued via approved security mechanisms; **never embed real bearer tokens in docs, public scripts, or verbose logs**. `GET /api/catalog` is an illustrative path; select an existing read-only route.

A probe returning 200 while the app route returns 503 shows only that **the two code paths behave differently**; finding the root cause still requires upstream/app logs and dependency telemetry.

### 11.5. Do Not Let Retries Hide Failures

To observe a real failing request, pass `--retry 0` and record the exit code:

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'http=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
  https://shop.example.com/api/catalog
printf 'curl_exit=%s\n' "$?"
~~~

`curl` can exit 0 even on HTTP 503 unless configured to fail on HTTP errors; always inspect `http_code`. Proxies or SDKs may still retry internally, so a single cURL call may not replicate browser/SDK behavior completely.

## 12. Testing a Real Request from the LB's Vantage Point

### 12.1. Same Source Makes a Fair Comparison

If the LB's health check originates from `10.20.0.10` while the engineer tests from a laptop on the Internet, source IP, firewall ACLs, routes, and proxies have changed. Any claim of "backend health OK" or "backend network broken" from a different source must state **limitations**.

Where operationally authorized, prefer:

- A diagnostic shell/sidecar in the same segment/namespace as the proxy, if permitted;
- Upstream request metrics/logs of the LB itself;
- Synthetic probes deployed along the user's ingress path;
- Packet captures by 5-tuple at proxy/backend when suspecting network issues.

Do not SSH into devices or modify firewall rules beyond authorization. Never run high-rate active probes against production; keep frequency low and duration bounded.

### 12.2. Comparing Local vs External Responses

Example:

| Measurement Point | Request | Illustrative Result | Inference |
| --- | --- | --- | --- |
| LB health checker | `GET /healthz` to `10.20.0.15:8080` | 200, 5 ms | Probe endpoint responds. |
| Diagnostic shell same segment | `GET /api/catalog` to backend | 503, 130 ms | App route fails even bypassing edge. |
| User via VIP | `GET /api/catalog` | 503, 145 ms | Error surfaces via LB, likely tied to app path. |
| User via VIP | `GET /healthz` | 200, 20 ms | Edge/front-end route to health path works. |

If the probe path passes both directly and via VIP while the app route fails **directly from the same vantage**, handler/dependency failure is more likely than DNS or client-facing TLS. Still cross-check logs and all backends because a direct test might pick a different instance than the LB.

## 13. Using Request IDs and Logs to Locate Where 502/503/504 Originates

### 13.1. One Request Can Traverse Multiple Apps

~~~text
Client
  |  request-id: req-0187
  v
CDN/WAF  -- frontend status 503?
  |
  v
Reverse proxy / gateway
  |  upstream: 10.20.0.16:8080
  |  upstream_status: 504?
  v
Backend B
  |  DB query timeout?
  v
Database / external dependency
~~~

If the client receives 504, ask: **who emitted 504?** CDN can time out calling gateway; gateway can time out calling backend; backend itself can return 504 in app logic. Client status alone cannot pinpoint the hop.

### 13.2. Log Fields Needed

Suggested minimal fields (exact names depend on product):

| Log Field | Investigative Value |
| --- | --- |
| UTC timestamp, trace/request ID | Correlates all hops of the same request. |
| Host/`:authority`, method, path | Distinguishes probes from app routes. |
| Source/client IP, trusted forwarded chain | Identifies actual vantage, ACL/WAF policy. |
| Frontend protocol, TLS SNI/ALPN | Spots HTTP/1.1/h2/gRPC and virtual host differences. |
| Selected backend/upstream address | Identifies real target, not just overall healthy count. |
| Upstream connect/header/response time | Separates connect, header wait, and body transfer. |
| Frontend status and upstream status | Shows who emitted the status and whether retries ran. |
| Retry attempts, response flags, reset reason | Separates one request across multiple upstreams. |
| Application error/DB/queue metrics | Pinpoints dependencies and saturation. |
| Health probe type/state/time | Compares probe state to failing requests in the same window. |

On common proxies, corresponding fields include `$upstream_addr`, `$upstream_status`, `$request_time` in NGINX or upstream cluster/response flags in Envoy; do not assume every product shares exact field names. Access logs may omit bodies or sensitive headers for security.

### 13.3. Example Evidence Synthesis

~~~text
10:00:00 LB health probe target=B GET /healthz -> 200 (3 ms)
10:00:01 client req-0187 GET /api/catalog -> edge 504
10:00:01 gateway req-0187 upstream=B (10.20.0.16:8080)
10:00:06 gateway req-0187 upstream_timeout after 5 s
10:00:06 backend B req-0187 DB pool acquisition timeout
10:00:07 LB health probe target=B GET /healthz -> 200 (4 ms)
~~~

This is **hypothetical data**. Evidence shows the health handler does not touch the DB connection pool, while the app route times out acquiring a DB connection. There is no basis to "lower LB thresholds" as a root fix. Address DB pool saturation or adjust readiness/synthetic monitoring per appropriate review.

## 14. gRPC Health Checks vs Real gRPC Methods

### 14.1. Standard Health Service Checks a Service Identity

In gRPC, the standard health check API `grpc.health.v1.Health/Check` can return `SERVING`, `NOT_SERVING`, or related statuses for a queried service name. A server may report `SERVING` for the empty service string (overall), while a specific service is not ready or a method fails due to a dependency.

If an appropriate tool like `grpc_health_probe` is installed, illustrative syntax:

~~~bash
# Use only if installed and the real backend implements the gRPC health service.
grpc_health_probe -addr=10.20.0.15:50051 -service=inventory.v1.Inventory
~~~

If the backend uses TLS/SNI/mTLS, add the transport/trust/certificate flags for your tool version. **Do not run plaintext gRPC** against a TLS-only port and conclude the service is unhealthy. Note that the health service is a separate API; if unimplemented by the backend, the probe returns `UNIMPLEMENTED` even when business methods work.

### 14.2. HTTP/2 ALPN and gRPC Backends

An HTTP/1.1 `GET /healthz` probe on port 8080 can pass while gRPC listener port 50051 is not listening, TLS `h2` handshake fails, or the proxy downgrades upstream to incompatible HTTP/1.1. Check:

- Exact port and protocol of the gRPC backend;
- TLS/mTLS, SNI, and ALPN `h2` for standard gRPC over TLS/TCP;
- Route `/package.Service/Method`, content type, and deadline;
- gRPC `grpc-status` in trailers; HTTP/2 `:status 200` **is insufficient** to prove RPC success;
- Upstream resets/cancellations and streaming flow control.

If client→gateway is h2 yet gateway→backend is h1, this matters when the backend/app requires native gRPC and the proxy does not translate validly. Do not use `curl --http2` against an HTTP health path to claim all RPCs work.

### 14.3. gRPC Streaming and Idle Timeouts

gRPC health is typically a short unary call, while the real method is a multi-minute server stream. A proxy with a 30-second idle timeout can tear down the stream between messages while unary health probes continue passing. Inspect streaming deadlines/heartbeats, Envoy/NGINX timeout semantics, `grpc-status`, and `RST_STREAM`/transport resets by request ID.

Do not turn health probes into infinite streams just to "catch the bug"; use dedicated, resource-bounded synthetic streaming with cleanup.

## 15. Sticky Sessions, Load Distribution, and Canaries

### 15.1. Healthy Does Not Mean Every Selected Backend Is Healthy on the App Path

Suppose a pool has three backends A/B/C all passing health 200. Route `/api/catalog` on B fails due to missing config. If the LB splits new requests evenly, the error rate might be near 1/3; in practice sticky sessions, weights, and client distribution can skew it.

| Backend | Probe `/healthz` | App Route `/api/catalog` | Note |
| --- | --- | --- | --- |
| A | 200 | 200 | Healthy for this test. |
| B | 200 | 500 | App-path failure specific to B. |
| C | 200 | 200 | Healthy for this test. |

A `curl` from a client with session affinity may always land on A and miss B's failure. Group by **backend ID / upstream address** instead of counting total 200/500s.

### 15.2. Canary and Version Skew

Node B runs a new version whose health path still returns 200 while the new API has a bug. To isolate, compare:

- Version/build/deploy hash and feature flags;
- Specific Host/path/method/payload;
- Backend selection and sticky key;
- New traffic vs existing connections;
- Cache/versioned APIs, DB schema migration state.

Rolling back the canary may restore service during an incident under operational authority, yet **the report needs evidence** that failing requests concentrated on version B, not just "errors started after deploy".

### 15.3. Do Not Judge Intermittent Failures with Too Few Samples

For intermittent errors, one passing `curl` does not refute the bug. Record for every attempt: timestamp, remote IP/VIP, backend/zone (from logs if available), status, latency, and request ID. Do not generate high production load; use low rate, approved sample counts, and real-traffic metrics.

If one of three backends fails 100%, total error rate depends on weights and stickiness; do not assume 33.3%. Calculate over **actual requests routed to each backend**, accounting for retries and ejection.

## 16. Transient Health States: Startup, Deploy, Drain, and Flapping

### 16.1. Fast Startup Before the App Is Ready

A container opens its port and `/healthz` returns 200 before loading config, warming caches, or registering routes. The LB may admit it to the pool too early; early requests fail with 404/503. Check:

1. Timeline: process start → bind port → liveness OK → readiness OK → target registered → first real request;
2. App logs for bootstrap, migrations, secret fetches, dependency connections;
3. Whether the health path truly measures readiness or only liveness;
4. Whether configured startup/warm-up/grace periods match needs.

Do not merely lengthen health intervals to "dodge" errors if readiness misdefines traffic readiness.

### 16.2. Draining and Existing Connections

A backend marked unhealthy may stop receiving **new flows**, while existing TCP/HTTP/2 connections still finish in-flight requests per draining policy. If the app shuts down before streams complete, clients see resets or truncated responses even when the health dashboard looks right.

Inspect:

- Deregistration, drain, SIGTERM, and grace period durations;
- Does it stop accepting new requests before killing workers?
- HTTP/2 GOAWAY, gRPC stream termination, TCP FIN/RST, and proxy retries;
- In-flight request counts and valid max request duration;
- Do stale routes/configs still send traffic?

Do not expect all connections to vanish instantaneously upon marking unhealthy—or vice versa.

### 16.3. Probe Flapping

If probe timeout is too short relative to tail latency or GC pauses, state can oscillate healthy↔unhealthy. This shrinks the pool, overloading remaining backends and creating cascading degradation. Plot probe latency, CPU, GC, timeouts, error rate, and target state transitions. Raising timeouts is not a fix if nodes genuinely miss SLAs; weigh false positives against false negatives.

## 17. Scenario A — TCP Health Passes, HTTP Route Hangs

**Hypothetical context:** LB probes TCP connect on `10.20.0.15:8080` and marks healthy. Users call `GET /api/catalog` through VIP and get 504. Errors appear only on backend A as load rises.

**Evidence:**

~~~text
10:00:00 TCP probe to A: connect success in 2 ms
10:00:01 Client req-301: GET /api/catalog -> edge 504
10:00:01 Edge req-301: selected upstream A
10:00:06 Edge req-301: upstream response timeout
10:00:06 App A req-301: DB pool wait exceeded deadline
10:00:10 TCP probe to A: connect success in 2 ms
~~~

**Analysis:** TCP connect succeeds because the listener accepts connections; the route handler needs the exhausted DB pool. L4 probes do not represent business logic. There is no basis to blame DNS or routing to the VIP when frontend and upstream connects work.

**Remediation:** investigate DB pool/slow queries/worker saturation and retry storms; evaluate separate readiness/synthetic checks without turning liveness into a heavy test that restarts the cluster.

**Verification:** under equivalent load, the business endpoint meets success rate/SLO, DB pool has headroom, and probe and app logs agree.

## 18. Scenario B — Health Path Works, Virtual Host Differs

**Hypothetical context:** `GET /healthz` without a public Host hits the default vhost and returns 200, while clients with `Host: shop.example.com` get 404/503. Only one edge or canary is affected.

**Safe comparison:**

~~~bash
# Query HTTPS preserving original hostname/SNI, pinned to example edge.
curl --resolve shop.example.com:443:192.0.2.41 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  https://shop.example.com/api/catalog

# Against plain HTTP backend on authorized network, compare different Hosts.
curl -sS -D - -o /dev/null \
  http://10.20.0.15:8080/healthz

curl -sS -D - -o /dev/null \
  -H 'Host: shop.example.com' \
  http://10.20.0.15:8080/api/catalog
~~~

**Analysis:** if `/api/catalog` fails only with the public Host, check ingress route/virtual host/multi-tenant config and backend routes. Do not call the health checker wrong; it may be designed to check the default handler rather than business routes.

**Remediation:** fix route/vhost/config on the node or proxy per evidence. If per-vhost readiness is needed, consider Host-aware probes while avoiding overly complex multi-case probes.

**Verification:** original hostname, SNI, certificate, Host/`:authority`, path, and business response all succeed across every relevant edge and backend.

## 19. Scenario C — TLS and ALPN h2 Fail While HTTP/1.1 Health Stays Green

**Hypothetical context:** health checker sends plain HTTP/1.1 `GET /healthz` to port 8080 and gets 200. gRPC clients call HTTPS on the gateway and handshake or RPC fails on one upstream.

**Evidence needed:**

1. Client→gateway: TLS SNI, hostname certificate, negotiated ALPN `h2` or not?
2. Gateway→backend: TCP/TLS or cleartext, h2 or h1, port and SNI?
3. Gateway errors: upstream protocol mismatch, stream reset, TLS certificate, mTLS/ALPN error?
4. Does backend gRPC health service report `SERVING` for the real service name?
5. Does the gRPC method have `grpc-status` and request ID?

**Conclusion:** an HTTP/1.1 `GET /healthz` does not check gRPC upstream, so green health does not refute ALPN/gRPC errors. Yet it is also insufficient to say "wrong ALPN": verify which hop actually failed.

**Remediation:** if upstream requires h2 while gateway sends h1, fix gRPC/h2 upstream config under control; if cert/mTLS is wrong, fix TLS identity. Do not alter DNS when IPs and routing are already right.

**Verification:** gRPC health and real RPC method with right TLS/SNI/ALPN, status/trailers, and payload succeed on the previously failing hop.

## 20. Scenario D — New Node Healthy Before Warm-Up

**Hypothetical context:** after deploy, version B binds its port in 3 seconds and `/healthz` returns 200, yet loading config and initializing connection pools takes 40 seconds. LB starts routing traffic after a few passing probes; users hit 503s for the first 30 seconds.

**Hypothetical timeline:**

~~~text
10:00:00 process B starts
10:00:03 TCP listener ready
10:00:05 GET /healthz -> 200
10:00:15 LB marks B healthy; begins sending new requests
10:00:17 POST/GET app route -> 503 (config/DB pool not ready)
10:00:40 app bootstrap complete; app routes start serving normally
~~~

**Analysis:** "listening + health handler" does not mean "ready for business traffic". Review startup/readiness policy, config state, and when real traffic arrives, rather than assuming the LB misconfigured timers.

**Remediation:** design readiness to reflect minimal conditions to serve requests, aligned with graceful startup; configure appropriate platform grace periods to avoid admitting instances prematurely. Probes do not need to create real transactions to verify readiness.

**Verification:** new canary deploys receive no business traffic before readiness, liveness causes no restart loops, and post-startup traffic meets SLO.

## 21. Scenario E — Health and App Route Use Different Dependencies

**Hypothetical context:** backends A/B both return `/healthz` 200. `GET /api/catalog` returns 200 from A, yet 500 from B because B cannot read its zone's cache/DB. Aggregate error rate is only a few percent because B has low weight.

| Target | Health HTTP | Catalog HTTP | DB/Cache Logs |
| --- | --- | --- | --- |
| A | 200 | 200 | Normal connections |
| B | 200 | 500 | Connections from B refused |
| C | 200 | 200 | Normal connections |

**Investigation:** match request ID to target B, dependency logs, firewall source IP, and deployment config. If B lacks DB access due to a security-group route difference, a health path that skips the DB keeps passing.

**Remediation:** fix dependency route/ACL/config once confirmed; evaluate whether readiness should report unready when essential dependency pools fail, weighing shared-outage risk of draining all nodes.

**Verification:** B serves the business route, dependency errors drop, per-node/per-region success stabilizes, and abnormal passive ejections cease.

## 22. Scenario F — All Nodes Unhealthy, Yet LB Still Sends Traffic

**Hypothetical context:** dashboard shows 0 healthy targets, yet some requests still reach backends and return responses while others get 503. An engineer suspects the dashboard is wrong.

**Explanations to distinguish:**

- **Fail-open** policy in some LBs when all targets are unhealthy, still distributing traffic to avoid total outage.
- **Connection draining/existing connections** continuing even though targets receive no new selections.
- **Multiple LB layers/regions:** one target group's dashboard does not represent the full ingress path.
- **Stale metrics/UI:** state update lag, LB nodes not yet converged.
- **Bypass path:** clients or internal services calling backends directly.

**Evidence:** actual target group/LB version, per-node state at the same timestamp, selected target logs, connection IDs, in-flight sessions, DNS/VIP, and fail-open policy. Never assume every device fails open.

**Remediation:** if fail-open causes failures, weigh the trade-off between returning immediate 503 vs forwarding to failing backends; adjust only under approved policy. Do not change thresholds emotionally.

**Verification:** traffic behavior matches policy in healthy, partial-unhealthy, and all-unhealthy states, and user errors/metrics are consistent.

## 23. Scenario G — Sticky Sessions Hide a Failing Node

**Hypothetical context:** two users on two networks behave differently. User A always hits node A and succeeds; user B via cookie/sticky key hits node B and `/checkout` fails. Both A and B return `/healthz` 200.

**Analysis:** a `curl` test without cookies/session may hit only A and miss B's fault; an older client browser holding a cookie may hit only B. Collect target selection logs, session affinity key, target version, and route. Never put real cookies/tokens into public tickets.

**Comparison:** using authorized test accounts/synthetic sessions, compare related read-only routes across failing/succeeding cohorts and log backend IDs. If testing POST/checkout is necessary, use sandbox and non-financial test data.

**Conclusion:** the health check measures a generic endpoint, not specific routes/tenants/sessions. Root cause may be version/config on B; stickiness merely narrows visibility of the scope.

**Verification:** both A and B serve the route properly, session traffic succeeds post-remediation, without abusing user cookie deletion as a "fix".

## 24. Small-Sample Method That Still Discriminates

For intermittent failures, collect multiple timestamped requests without automatic retries. Use an **authorized read-only** endpoint, e.g.:

~~~bash
for i in $(seq 1 12); do
  printf 'ts=%s n=%02d ' "$(date -u +%FT%TZ)" "$i"
  curl --retry 0 --connect-timeout 3 --max-time 10 \
    -sS -o /dev/null \
    -w 'code=%{http_code} remote=%{remote_ip} total=%{time_total}s\n' \
    https://shop.example.com/api/catalog
  printf 'curl_exit=%s\n' "$?"
  sleep 3
done
~~~

Key points:

- Each fresh cURL invocation opens a **new connection**, unlike browsers/SDKs using connection pools; OS/cache/proxies may still cache data.
- One request can retry **inside the LB**, and client `remote_ip` is only the VIP/proxy. Correlate request ID/upstream logs to identify the backend.
- Compute error rates over **real requests**, noting one request may have multiple upstream attempts.
- Do not count only `200`s and drop timeouts/resets because they lack a backend in logs.
- Rate/sample count must suit the environment and be approved; never run test loops hammering an impaired production backend.

A good analysis table:

| Timestamp | Request ID | Client Path | Selected Target | Health State Then | App Result | Notes |
| --- | --- | --- | --- | --- | --- | --- |
| 10:00:01 | R01 | `GET /api/catalog` | A | Healthy | 200 | Baseline |
| 10:00:03 | R02 | `GET /api/catalog` | B | Healthy | 503 | DB pool timeout |
| 10:00:05 | R03 | `GET /healthz` | B | Healthy | 200 | Handler skips DB |
| 10:00:08 | R04 | `GET /api/catalog` | B | Healthy | 503 | Same route/dependency |
| 10:00:12 | R05 | `GET /api/catalog` | A | Healthy | 200 | Selective by target |

Figures are illustrative. Valid conclusion: **health 200 does not refute app-path failure on B**; DB pool exhaustion must be verified via logs/counters and controlled comparisons, not status alone.

## 25. Self-Check Exercises and Answers

### Exercise 1 — Does Passing TCP Health Prove HTTP?

LB completes TCP connect to port 8080, while `GET /api` returns 504. Is this contradictory?

**Answer:** No. TCP health tests only the handshake. Failures can lie in HTTP handlers, dependencies, proxy timeouts, or load; inspect upstream logs and request IDs.

### Exercise 2 — Liveness and Readiness

An app opens its port and `/live` returns 200 before loading route configuration. Should user traffic be routed immediately?

**Answer:** No. Liveness may pass while readiness is unmet. Require readiness reflecting ability to serve essential requests, plus suitable startup/grace periods.

### Exercise 3 — Differing Host Headers

Probe sends `GET /healthz` with `Host` set to backend IP, while users send `Host: shop.example.com` to `/api`. What should you compare?

**Answer:** Virtual host/route, HTTP version, method/path, and source network. Over HTTPS, also preserve SNI/hostname verification rather than editing only the Host header.

### Exercise 4 — Methods and Side Effects

Should you replace a GET probe with `POST /checkout` every 10 seconds in production to "check full business logic"?

**Answer:** Not by default. POST has side effects and high cost; use lightweight readiness probes and controlled synthetic transactions in sandbox/test tenants for business monitoring.

### Exercise 5 — Proxy 504 and Backend Health 200

App route gets 504 while backend `/healthz` returns 200. Which evidence identifies who emitted 504?

**Answer:** Request ID, frontend status, upstream status/latency, selected backend, backend logs, and dependency timeouts. Do not infer from client status alone.

### Exercise 6 — h1 Health, h2 gRPC

Backend returns 200 for `GET /healthz` over HTTP/1.1, while a gRPC method via gateway returns `UNAVAILABLE`. Enough to conclude backend is healthy for gRPC?

**Answer:** No. Test actual gRPC health/methods, TLS/ALPN h2 per hop, upstream proxy protocol, and `grpc-status`.

### Exercise 7 — Healthy Threshold

Probe every 10 seconds, unhealthy threshold 3. After the app breaks at 10:00:01, is the node guaranteed to turn unhealthy at exactly 10:00:31?

**Answer:** No. Probe schedule, timeouts, when the failure streak starts, propagation, and product policy determine exact timing; record actual state transitions.

### Exercise 8 — Unhealthy Backend Still Gets Requests

LB marks a node unhealthy yet node logs still show HTTP requests. Is this necessarily a bug?

**Answer:** No. Could be in-flight connections/draining, fail-open, stale state, or a bypass path. Inspect selection logs, connection IDs, and that LB's policy.

### Exercise 9 — 401/403 While Health Is 200

Health check 200, user gets 403. Should you mark the backend unhealthy?

**Answer:** Not yet. 403 may reflect intended authorization/WAF/policy; check auth context and which component returned the status before declaring the node unready.

### Exercise 10 — Failing on Only One Backend

Three nodes healthy yet node B returns 500 on `/api`. What should you do first?

**Answer:** Group requests by selected upstream/version/zone, compare B against A/C, and read app/dependency logs; do not alter cluster-wide DNS/LB by guesswork.

### Exercise 11 — Health from a Different Source

Probe runs from an admin subnet to the backend, while users come from the Internet through a WAF. Does passing probe verify the user-facing WAF/firewall?

**Answer:** No. Paths, ACLs, NAT, SNI, policies, and proxies differ; use synthetics from client vantage and per-hop logs.

### Exercise 12 — Two HTTP Protocols

Health `GET /healthz` over HTTP/1.1 passes, while browser HTTP/2 hits protocol errors. Could it only be DNS?

**Answer:** No. Inspect ALPN, HTTP/2 frames, gateway virtual hosts/routes, and upstreams; h1 health does not test h2.

### Exercise 13 — Overly Heavy Probe

A liveness probe hits DB and queue; when DB blips, all replicas restart. What is wrong with this design?

**Answer:** Liveness depends too heavily on a shared dependency, causing a restart cascade. Separate liveness from readiness/synthetic checks and review policies so shared dependency outages do not take down every node.

### Exercise 14 — Sticky Sessions

User A always succeeds, user B always fails despite same URL and healthy pool. Which signals must be correlated?

**Answer:** Session affinity/target selection, non-sensitive cookie/tenant ID, backend/version, request ID, and error route; do not rule out node B from one non-sticky probe.

### Exercise 15 — Health 200 Under High Load

`/healthz` p95=3ms, `/api` p95=5s and HTTP 503s spike. Can `/healthz` p95 be used to conclude service latency is good?

**Answer:** No. The two handlers have different costs and dependencies. Inspect per-route latency, worker/DB pools, queues, saturation, and error rates over the same window.

### Exercise 16 — Multiple LB Tiers

CDN health shows healthy, gateway health shows healthy, yet backend returns 503. Why might both health checks miss it?

**Answer:** Each probe tests a specific path/endpoint and may bypass the failing route or backend dependency. Trace real requests across every tier and verify probe semantics.

## 26. Investigation Report Template

~~~text
INCIDENT:
Ticket, UTC timestamp, user/region scope:
Hostname, URL, method, path, source network:
HTTP/gRPC error, request/trace ID:
DNS/actual remote IP, which TCP/TLS/QUIC steps passed?
Any recent deploy/config/timeout/LB changes near failure onset?

HEALTH CHECK:
LB/target group/pool, product/version, zone:
L4 TCP, TLS, HTTP, or gRPC health?
Source IP/namespace, target IP:port, IPv4/IPv6:
Method, Host, SNI, ALPN, path, headers, body:
Expected status/body/service name and timeout:
Interval, healthy/unhealthy thresholds:
Active/passive health, target state, timestamp:
Fail-open, draining, warm-up/startup, sticky sessions:
Probe success/failure data and exact reasons:

REAL REQUEST:
Client source, URL, Host/:authority, method/path:
TLS SNI, certificate validation, HTTP version:
Authorization/role/tenant (no secrets):
Payload type/size, streaming, required dependencies:
Frontend response status, proxy status:
Selected upstream IP:port, retries, latency/error:
Backend app logs/DB/cache/queue state and IDs:
How does it differ from probe in source, route, auth, protocol, load?

CONTROL COMPARISON:
Mimicked probe result from same vantage:
Read-only app test result from same vantage:
Per-backend/per-zone/version/error rate:
Direct backend vs VIP behavior:
TCP SYN-SYNACK/TLS/HTTP logs/captures if relevant:
Evidence isolating the first failing hop:

CONCLUSION AND CHANGES:
What is proven, what is missing:
Is the health check fit for purpose?
Approved change, canary, rollback:
Verify both health state and application requests:
Monitor under load/failure cycle and affected sources:
~~~

An evidenced conclusion: **"During 10:00–10:15 UTC, backend B was marked healthy by the LB because `GET /healthz` from the probe subnet returned 200 in under 5ms. `GET /api/catalog` requests with `Host: shop.example.com` routed by the gateway to B received 503, while B logged DB pool connection acquisition timeouts. Backend A served the same route normally. The divergence lies in the business handler's dependency rather than the TCP/health probe; remediate DB pool exhaustion and evaluate separate readiness/synthetic monitoring."**

## 27. Acceptance Checklist

- [ ] Confirmed **health check type**, source, target, port, path/method, expected status, and timing intervals.
- [ ] Separated **health state** from **traffic state**, accounting for thresholds, propagation, draining, fail-open, and retries.
- [ ] Compared probe against real requests across Host/SNI/ALPN, HTTP/gRPC protocol, auth, headers, body, and dependencies.
- [ ] Documented that client→LB and LB→backend are distinct connections/protocols that may differ.
- [ ] Did not treat TCP connect success as proof of healthy HTTP/gRPC routes.
- [ ] Did not treat `/healthz` HTTP 200 as proof all APIs/tenants or DBs work.
- [ ] For gRPC, verified health service, HTTP/2 `h2`, real methods, and `grpc-status`, avoiding equating with HTTP 200.
- [ ] Collected upstream backend ID, request ID, status, latency, retries, and app logs for the same failing request.
- [ ] Grouped by node/zone/version/canary/sticky so aggregate rates do not mask localized failures.
- [ ] For streaming or uploads, checked timeouts, body limits, draining, and stream resets; small probes do not replace those tests.
- [ ] Avoided side-effect probes or real credentials in scripts/logs; synthetics are authorized and rate-bounded.
- [ ] When altering readiness/liveness, weighed shared-dependency outages and cluster-wide restart/ejection risks.
- [ ] Changed only one controlled factor with rollback, and re-verified from the failing source/load/route.
- [ ] Conclusion states the first failing layer, unproven gaps, and post-fix business outcomes.

**Core principle:** **"Healthy" does not mean "every request succeeds"; it means only that the health checker's own criteria passed in the recent window.** Accurate diagnosis reconstructs **what the probe checks**, **where real requests differ from the probe**, and **which proxy/backend hop actually served them**, then correlates DNS → IP → TCP → TLS → HTTP/gRPC with timestamped logs and packet captures. Only from that evidence should you decide whether to adjust readiness, routing, TLS, dependencies, timeouts, or load-balancing policy.
