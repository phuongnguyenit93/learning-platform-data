# Testing Distribution Algorithms, Session Affinity, and Localized Backend Failures

A load balancer has three **healthy** backends, yet a subset of users continuously receives HTTP `503` while most other users work normally. One backend may be misconfigured; or **session affinity** may keep those failing sessions pinned to that exact backend. Conversely, if traffic does not split evenly across three nodes, that is not automatically an algorithm bug: the load balancer may distribute by **TCP connection**, weights, active connection count, hash key, zone, or backend eligibility. You cannot conclude "the LB is splitting wrongly" from a few `curl` requests.

This lesson belongs to the **Proxies and Load Balancing** chapter of the **NETWORK_TROUBLESHOOTING** module. The goal is evidence-based network troubleshooting, tracing from failure scope across DNS, IP/routing, TCP, and TLS to HTTP/gRPC, combining upstream logs, packet captures, and per-session data. Only modify algorithms, weights, health checks, or affinity after pinpointing where the fault occurs.

## 1. Learning Objectives

After this lesson, you can:

1. Distinguish **TCP connection/flow balancing** from **HTTP request/stream balancing**, understanding the effects of HTTP/1.1 keep-alive, HTTP/2 multiplexing, gRPC, and HTTP/3.
2. Explain round robin, weighted round robin, least connections/least requests, random/power-of-two choices, hash/consistent hashing, and locality/priority.
3. Distinguish session affinity via cookies, source IP, session keys, and connections; identify hotspots and remapping when backends change.
4. Correlate every request with **the actual selected backend**, retries, health state, and backend/app outcomes.
5. Measure **selection share**, **upstream attempt error rate**, and **end-user error rate** separately using the right denominators.
6. Diagnose failures appearing on only one node, one route, one tenant, or one canary version.
7. Run safe tests via VIP and individual backends preserving Host/SNI, TLS verification, auth context, and payloads when comparing.
8. Propose controlled remediation and rollback, then verify distribution and business outcomes under comparable load.

Hostnames `app.example.com`, `api.example.com` and IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, `2001:db8::/32` are documentation examples. Private IPs `10.20.0.11–10.20.0.13` illustrate internal backends. Do not treat example IPs as production endpoints; test only where authorized.

## 2. What Is the Load Balancer Selecting?

### 2.1. L4 Connection vs L7 Request

A typical L4 load balancer picks a backend when a new TCP connection or UDP flow starts. One HTTP client can send many requests over a single connection. HTTP/2 and gRPC can also carry many concurrent streams/RPCs over **one** TCP/TLS connection.

An HTTP-aware L7 reverse proxy can route **per request**, depending on architecture and upstream connection pooling. Therefore three quantities differ:

| Quantity | Example | What You Cannot Infer |
| --- | --- | --- |
| Client TCP connections | 40 connections to VIP | There are 40 HTTP requests. |
| HTTP requests / gRPC RPCs | 4,000 calls across 40 connections | There were 4,000 independent backend selections. |
| Proxy upstream connections | 12 connections held to backend pool | There are only 12 requests or 12 users. |

If a client holds a long-lived connection and L4 pinned that connection to backend B, hundreds of requests on that connection can **all go to B**. Round robin may balance **new connections** evenly while splitting HTTP request counts unevenly.

### 2.2. Multiple Backend-Selection Layers May Exist

~~~mermaid
flowchart LR
    C["Browser / gRPC client"] -->|"DNS + TLS"| E["Edge / CDN"]
    E -->|"Gateway selection"| G["API gateway"]
    G -->|"Application upstream selection"| B["Backend pool A/B/C"]
    B --> D["DB / Cache / Queue"]
~~~

An IP seen in `curl %{remote_ip}` may be just the CDN/VIP. The gateway then selects a backend, and a service mesh inside the pod may select another endpoint. If the proxy retries, **a single HTTP request can touch multiple backends** before returning the final response.

Reconstruct:

~~~text
Hostname -> DNS A/AAAA -> connected edge IP
        -> TLS SNI/Host/route -> target group/cluster
        -> eligible backends + algorithm/affinity
        -> backend attempt(s) -> application response
~~~

Never use `dig` or `remote_ip` as direct proof of which backend served a request.

## 3. Distribution Algorithms and Realistic Expectations

### 3.1. Round Robin

With A, B, and C having equal weight, eligibility, and round robin operating on equivalent **selection events**:

~~~text
Selection 1: A
Selection 2: B
Selection 3: C
Selection 4: A
Selection 5: B
Selection 6: C
~~~

This is an illustrative sequence. In distributed systems, each LB node may keep its own counter; concurrent scheduling, health-state shifts, retries, or connection reuse prevent the global sequence from showing a rigid ABC pattern.

### 3.2. Weighted Round Robin

If A has weight 5, B weight 3, and C weight 2, nominal shares across a homogeneous set of selection events are:

\[
P(A)=5/10=50\%,\qquad P(B)=3/10=30\%,\qquad P(C)=2/10=20\%.
\]

Measuring 1,000 selection events in steady state yields roughly 500/300/200; **not an exact per-minute guarantee**, because implementation details, membership/slow-start, stickiness, and traffic sources vary.

If B has 30% weight yet fails on only one API route, the **service-wide** error rate is not necessarily 30%: it depends on method, path, tenant, and retry distributions.

### 3.3. Least Connections and Least Requests

**Least connections** prefers backends with fewer open connections per product definition; **least requests** uses active in-flight requests or another load estimate. Variants include weighting and random sampling.

A long-lived gRPC connection can carry many RPCs; counting TCP connections alone may misstate true load. A slow backend holding many active requests gets picked less often under least requests; actual share diverges from weights because the algorithm is working properly.

### 3.4. Random, Power-of-Two Choices

Picking randomly or sampling two nodes and choosing the less loaded one helps avoid local overload. Across 30 selections, not seeing backend C in the first few calls **is not** proof of a bug under random policies. Know the algorithm, sample sufficiently, and verify the true eligible set.

### 3.5. Hash and Consistent Hashing

Some LBs hash a key such as source IP, sticky cookie, or tenant/session ID to select a backend:

~~~text
hash("test-session-17") -> B
hash("test-session-18") -> A
hash("test-session-19") -> B
~~~

A heavily repeated key can funnel thousands of requests onto **the same backend**. Consistent hashing and rendezvous hashing minimize how many keys move when membership changes, yet **do not guarantee zero remapping**, do not eliminate hotspots, and do not synchronize state across backends.

Adding node D moves some keys; changing hash seeds or virtual node counts affects cache/session locality. Assess impact before editing.

### 3.6. Zone, Locality, and Eligibility

Algorithms can also constrain backends by zone, priority, cluster, route, canary version, mTLS policy, health, circuit breakers, or draining. A node marked healthy is not automatically **eligible for every client group**.

If zone X restricts selection to A/B, do not cite C's weight in zone Y to demand C receive 20% of zone X traffic. Compare shares against **the set of backends actually eligible at selection time**.

## 4. Session Affinity and Why It Hides Failing Backends

**Session affinity** (*stickiness*) pins requests sharing a session/key to a given backend. It helps applications relying on local session state, WebSockets, or cache locality, yet easily concentrates load and traps users on a failing backend.

| Mechanism | Key Used | Strength | Risk |
| --- | --- | --- | --- |
| Source-IP affinity | IP seen by LB | Needs no cookies | CGNAT/proxies collapse many users; mobile networks switch IPs |
| LB-generated cookie | Routing cookie issued by LB | Stable when browser sends cookie back | TTL, Path/Domain/SameSite/Secure, lost cookies, or remapping |
| Application session cookie | App-issued key/ID | Tied to login session | Token security; app needs state consistency |
| Trusted header/tenant key | Verified value | Cache locality, per-tenant routing | Hot tenants, spoofing if trust is wrong, remap on scaling |
| TCP connection affinity | Flow selected at L4 | Transport stability | HTTP/2/gRPC can pack massive request volume onto one flow |
| Consistent hash ring | Key→backend via hash | Limits remapping when pool changes | Does not guarantee even RPS distribution |

### 4.1. Cookie Affinity Requires Checking the Full Lifecycle

Ask: when is the cookie issued via `Set-Cookie`? Does the browser send `Cookie` back for the right hostname/path? Are `Secure`/`SameSite`/`HttpOnly`, expiration, and domain appropriate? Does a proxy/WAF strip or rewrite it? When a node leaves the pool, is the cookie remapped, kept stale, or forced to re-issue? Do old connections remain on the old backend while draining?

An existing cookie **does not prove** the LB still selects the prior backend. Inspect selected upstream in logs for that specific request.

### 4.2. Source IP Does Not Equal One User

Thousands of users behind CGNAT can appear to the LB under one public IP. If the LB hashes by source IP, they pile onto B and create a hotspot even while the LB executes its algorithm properly.

Never trust client-supplied `X-Forwarded-For` as the source key. Recover identity only via a **trusted proxy chain, allowlist, and header normalization**; otherwise clients can spoof headers to manipulate routing and security.

### 4.3. Stickiness Does Not Synchronize Session State

When B dies, affinity may fail over sessions to A; if session state lived only in B's RAM, users lose carts or logins. That is an application/session architecture issue, unfixable merely by changing LB algorithms. Fault-tolerant designs may require shared session stores or contractual state recovery.

## 5. "Localized Backend Failure" Must Be Proven per Route and Node

A backend can be healthy on `GET /healthz` yet fail `POST /api/order` due to missing DB permissions, secrets, worker capacity, or wrong version. Example:

| Backend | `GET /healthz` | `GET /api/catalog` | `POST /api/order` |
| --- | --- | --- | --- |
| A | 200 | 200 | Succeeds |
| B | 200 | 200 | 500 or timeout |
| C | 200 | 200 | Succeeds |

A `curl` to `/healthz` does not clear B. One request from user X landing on B and failing also does not prove B is broken if session X has unique data or permissions. Compare **same method, path, headers, test account/tenant, and safe payload**, correlating selected backend with app logs.

Localized causes can include:

- Canary/version skew, feature flags, schema migrations, different route configs;
- Inconsistent secrets/certificates/mTLS;
- Differing DB/cache/queue connectivity per node/zone, ACLs, or DNS;
- Exhausted CPU/memory/FDs/DB pool on B alone while light probes still return 200;
- Skewed cookie/session state or hot tenant hitting B;
- HTTP/2/gRPC streaming timeouts on B while short GETs pass;
- Unwarmed node or draining node;
- Different source route/return path in one network zone.

Do not conclude "localized backend bug" solely from HTTP 403 or 429: that may be intended authorization or rate limiting. Identify **the first failing layer** and who emitted the HTTP status.

## 6. Health, Retries, and Traffic State Are Distinct

### 6.1. Health Probes Have Their Own Contract

Active health checkers may send `GET /healthz` every 10s with no auth, body, or DB access. Real requests are gRPC/HTTP/2 or POSTs with DB dependencies and high concurrency. Passing probes do not prove real requests succeed.

Record probe TCP/TLS/HTTP/gRPC type, source IP, target port, Host/SNI, path, status matcher, timeout/interval, and success/failure thresholds. Do not tweak health to turn "red on demand" if it already serves its liveness goal; add separate readiness or synthetic checks.

### 6.2. Passive Outliers and Retries

Proxies can track real-traffic errors to eject B temporarily; some use circuit breakers/concurrency limits even while active health passes. Retrying from B to A can give end users 200 while B suffered a failed attempt and added latency.

One client request can spawn multiple upstream attempts, so count **requests**, **attempts**, **errors**, and **final responses** separately. With hedging, two concurrent attempts may run; an attempt cancelled when the sibling succeeds does not necessarily mean the backend failed.

### 6.3. Draining and Fail-Open

An unhealthy/draining backend can keep serving **existing connections** for a while. When all nodes are unhealthy, some LBs fail open and keep picking backends while others return 503; behavior depends on actual policy. Never assume a dashboard is broken merely because requests reach an unhealthy node.

## 7. Mapping the Request Path by Request ID

~~~mermaid
flowchart TD
    U["URL + session/cookie"] --> D["DNS -> edge/VIP"]
    D --> P["TCP/TLS/QUIC, Host/SNI, route"]
    P --> E["Pool & eligible backends"]
    E --> S["Algorithm + weights + locality"]
    S --> F["Affinity mapping per policy"]
    F --> A["Upstream attempt to backend"]
    A --> R{"Success or error?"}
    R -->|"Retry permitted"| S
    R -->|"Final response"| O["Client status + latency"]
~~~

Real implementations may evaluate affinity before algorithm or combine both; this diagram guides questions rather than prescribing one order for all products.

For each request, capture:

1. Client hostname/URL, source network, TCP/TLS/QUIC peer;
2. Route/cluster/target group after Host/`:authority`, path, and auth policy;
3. Algorithm, weights, and eligible nodes at that exact timestamp;
4. Applied affinity type/key/TTL, if any;
5. **All selected upstream attempts**, retries/ejections/timeouts, statuses;
6. Backend logs and dependency traces by request ID;
7. Client final status, `grpc-status`, latency, and business outcome.

**Security note:** never place raw JWTs, session cookies, or user data into public reports; use test cohorts or hashed IDs where permitted.

## 8. Metrics That Must Be Measured Separately

| Metric | Question It Answers | Common Misconception |
| --- | --- | --- |
| Backend selection events | How often did the algorithm pick each backend? | Identical to HTTP requests. |
| Upstream attempts | How many times was each backend tried, including retries? | Always equal to selection events. |
| Attempt failures | How often did the backend/path to it fail? | Equal to final user 5xxs. |
| Final end-user errors | How many real requests failed user criteria? | Reflects failures masked by retries. |
| Connection count | Open/active TCP/QUIC flows | Equal to request load, especially with h2/gRPC. |
| Distinct affinity keys | How many sessions/tenants map to each node? | Keys carry equal traffic volume. |
| Health/eligibility timeline | Which nodes were eligible to take traffic then? | One dashboard snapshot represents the whole hour. |
| p95/p99 latency | Are there slow errors or retry penalties? | HTTP 200 means latency is fine. |

Within the same route/zone/cluster and stable eligible set:

\[
\text{SelectionShare}(B)=
\frac{\text{selection events to } B}{\text{total pool selection events}}.
\]

\[
\text{AttemptErrorRate}(B)=
\frac{\text{failed attempts at } B}{\text{total attempts to } B}.
\]

\[
\text{FinalUserErrorRate}=
\frac{\text{final requests failing criteria}}{\text{total end-user requests}}.
\]

**Three distinct denominators.** If a request fails on B and retries to A successfully, it increments B's attempt failures without incrementing final 5xxs.

Selection shares diverging from weights can come from stickiness, zones, membership, slow-start, outlier detection, or least-request algorithms. Rule those out before blaming the LB.

## 9. Reading Upstream Logs: Knowing Which Backend Was Actually Selected

### 9.1. Sample Log Including Retries

~~~json
{
  "ts": "2026-12-08T03:20:15Z",
  "request_id": "req-0217",
  "route": "GET /api/catalog",
  "pool": "catalog-v2",
  "backend_attempts": [
    {"addr": "10.20.0.12:8080", "status": 502, "reason": "upstream_reset"},
    {"addr": "10.20.0.11:8080", "status": 200, "reason": "retry_success"}
  ],
  "client_status": 200,
  "duration_ms": 183
}
~~~

This is an **illustrative schema**, not a default format for any specific product. The client saw 200, yet backend B caused a failed upstream attempt and higher latency. One request ID corresponds to **two upstream attempts**.

### 9.2. Useful Log Fields

| Field | Purpose |
| --- | --- |
| UTC timestamp and request/trace ID | Correlates all hops/attempts. |
| Host, path, method, safe auth/tenant group | Identifies route and cohort. |
| Target group/cluster, algorithm, policy version | Captures node set and active config. |
| Selected upstream address, server ID, zone, version | Identifies which backend actually received the request. |
| Upstream status/response flags/reset reason | Separates timeouts, TCP resets, TLS, HTTP errors. |
| Retry/hedge count and attempt sequence | Prevents final 200 from hiding failing nodes. |
| Upstream connect/header/response timings | Pinpoints which hop added latency. |
| Client status, HTTP version, and `grpc-status` | Verifies application outcome. |
| Health/ejection/drain events | Explains eligibility shifts. |
| Affinity hit/miss or key group | Spots stickiness/hot keys without leaking secrets. |

In NGINX, variables like `$request_id`, `$status`, `$upstream_addr`, `$upstream_status`, `$upstream_connect_time`, and `$upstream_response_time` help when configured. On a retried request across upstreams, several values become **lists**. Envoy, HAProxy, and cloud LBs use distinct field names/response flags; read exact product/version semantics rather than treating examples as copy-paste config.

Never use `X-Forwarded-For` as a backend ID; it holds client IP chains in HTTP headers and is trustworthy only when normalized by trusted proxies. Never rely on client-spoofable diagnostic headers to deduce targets.

### 9.3. Log Conclusions Must Be Bounded

If the gateway logs selecting B yet backend B lacks the request ID, a TCP/TLS error may have occurred **before the app received the request**. Check upstream connect errors, route/NAT, TLS mTLS/SNI, backlogs, and packet captures. Do not claim "B's code returned an error" when B never saw HTTP.

Conversely, if backend B logged returning 200 yet the gateway/client got 502, separate upstream connections cut after headers, invalid response framing, timeouts, or proxy/return-path faults. Logs saying "200" and "502" can both be true at different observation points.

## 10. Controlled Selection-Share Analysis

### 10.1. Segment Windows by Eligibility

A 50/30/20 ratio applies only while A/B/C are all eligible with those weights, on the same route/zone/priority and selection type. When B is outlier-ejected or C is in slow-start, split those windows.

Example:

~~~text
10:00–10:05: A/B/C eligible, weights 5/3/2
10:05–10:15: B ejected, A/C eligible
10:15–10:20: B reintroduced under recovery policy
~~~

This is a **hypothetical** timeline, not a universal algorithm of every LB. Never apply 10:00's expected share across the entire 20 minutes.

### 10.2. Small Samples Cannot Prove Randomness Is "Broken"

Suppose an LB chooses independently with probability `p` for backend B. Over `n` selections, the count of selections to B has approximate standard deviation:

\[
\sigma \approx \sqrt{np(1-p)}.
\]

With `p=0.2` and `n=25`, expectation is 5, yet differing by a few hits is completely normal. The formula **does not apply mechanically** when requests are correlated by sticky keys, connection reuse, deterministic RR, locality, or membership shifts.

If 100 requests come from **one session** with a cookie pinned to B, those are not 100 independent selections. Analyze **distinct sessions/keys** and per-key request volume, not just total RPS.

### 10.3. Per-Backend Error Rate Differs from End-User Error Rate

Hypothetical data:

| Backend | Attempts | Failed Attempts | Attempt Error Rate |
| --- | ---: | ---: | ---: |
| A | 520 | 3 | 0.58% |
| B | 330 | 90 | 27.27% |
| C | 210 | 4 | 1.90% |

Even with B failing 27.27% of attempts, the gateway may retry GETs to A/C, keeping final user 5xxs much lower. Report **attempt errors, final errors, retry rate, and p95/p99 together**. Never count retries as new client requests; never use low final 5xxs to claim B is healthy.

## 11. Client Tools: Identifying VIP, Protocol, and Outcome

### 11.1. DNS and Remote Peer of Test Requests

~~~bash
dig app.example.com A
dig app.example.com AAAA
dig app.example.com CNAME

# Read-only GET route authorized by the organization, illustrative example.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'code=%{http_code} ver=%{http_version} remote=%{remote_ip}:%{remote_port} total=%{time_total}s\n' \
  https://app.example.com/api/catalog
printf 'curl_exit=%s\n' "$?"
~~~

`remote_ip` is cURL's remote peer—likely **VIP, CDN, or forward proxy**, not necessarily the backend. One `dig` in a terminal does not prove the app/browser used the same resolver or DNS cache. Combine gateway logs and request IDs to identify the true upstream.

Note: cURL exits 0 even on HTTP 503 by default, so check `http_code`; `http_code=000` requires checking stderr and exit code for pre-response errors.

### 11.2. Preserve Hostname/SNI When Testing Individual Edges

~~~bash
curl --resolve app.example.com:443:192.0.2.40 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/api/catalog

curl --resolve app.example.com:443:192.0.2.41 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/api/catalog
~~~

`--resolve` pins **client→edge** IP for direct cURL connections while preserving URL hostname for SNI, TLS certificate verification, and HTTP Host. It **does not** pin backends behind the edge. Forward proxies may resolve origins themselves, so inspect `curl -v` and proxy logs, and never bypass mandatory proxies.

### 11.3. HTTP/1.1, HTTP/2, and gRPC Change the Selection Unit

~~~bash
curl --http1.1 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null -w 'ver=%{http_version} code=%{http_code}\n' \
  https://app.example.com/api/catalog

curl --http2 --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null -w 'ver=%{http_version} code=%{http_code}\n' \
  https://app.example.com/api/catalog
~~~

`curl --http2` may fall back to HTTP/1.1 depending on build/policy, so inspect `http_version`. With L4 LBs, a single HTTP/2/gRPC connection can pin to one backend long-term; 100 fresh cURL processes do not simulate 100 RPCs over one gRPC channel. HTTP/3 uses QUIC/UDP with its own routing/connection ID mechanics; do not extrapolate from TCP/443 tests.

## 12. Testing Individual Backends Without Diverging from Real Requests

### 12.1. Internal Plain HTTP Backends

Suppose LB→backend truly speaks plain HTTP on port 8080. From an authorized diagnostic host on the same network segment as the LB:

~~~bash
curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: app.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.11:8080/api/catalog

curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: app.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.12:8080/api/catalog

curl --http1.1 --retry 0 --connect-timeout 2 --max-time 10 \
  -H 'Host: app.example.com' \
  -sS -D - -o /dev/null \
  http://10.20.0.13:8080/api/catalog
~~~

These commands apply only if the backend actually serves **plain HTTP on port 8080**. Wrong-protocol tests create artificial errors. If the backend requires service mesh identity/mTLS or the gateway's source IP, direct tests from a laptop may not represent real traffic.

### 12.2. HTTPS Backends Preserving SNI and Original Hostname

If backend B serves TLS at `10.20.0.12:8443` with hostname `app.example.com`:

~~~bash
curl --connect-to app.example.com:443:10.20.0.12:8443 \
  --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -D - -o /dev/null \
  -w 'code=%{http_code} remote=%{remote_ip}\n' \
  https://app.example.com/api/catalog
~~~

`--connect-to` changes the TCP endpoint while preserving the URL hostname so TLS/HTTP use logical identity on direct connections. Check proxies/redirects and cURL version; never use `-k` to skip certificate checks and declare the backend healthy. If the backend speaks plain HTTP only, HTTPS tests fail by design.

### 12.3. Comparing VIP vs Direct Backend Under the Same Contract

Keep method, path, Host/`:authority`, TLS SNI, auth/tenant, payload, source network, and load consistent. Never send order/payment-creation POSTs on production just to test. For side-effecting routes, use staging/test tenants and authorized idempotency, or analyze logs of real existing requests.

If direct B passes yet VIP routing to B fails, check gateway routes, mTLS/upstream TLS, header rewrites, keep-alive, timeouts, WAF, and return paths. **Do not conclude an LB bug** merely because two tests accidentally differed in source IP or protocol.

## 13. Testing Cookie Session Affinity in a Lab

### 13.1. Maintaining One Cookie Jar for the Same Test Session

~~~bash
# Only on authorized endpoints/test accounts; jars may hold session secrets.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -c sticky-test.cookies -b sticky-test.cookies \
  -o /dev/null -w 'code=%{http_code}\n' \
  https://app.example.com/api/catalog

curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -c sticky-test.cookies -b sticky-test.cookies \
  -o /dev/null -w 'code=%{http_code}\n' \
  https://app.example.com/api/catalog
~~~

cURL creates a cookie jar via `-c`; this is a **lab command pattern**, not a file created while reading this lesson. Manage files and credentials per policy; never commit or attach real cookies to tickets.

**Important:** both `remote_ip` values may simply be the VIP. Only gateway upstream logs/traces or a trusted test-only backend marker prove both requests hit B.

### 13.2. Comparing Multiple Independent Sessions

| Synthetic Session | Log Mapping | API Results | Interpretation |
| --- | --- | --- | --- |
| S1 | A, A, A | 200, 200, 200 | Affinity likely pins to A. |
| S2 | B, B, B | 503, 503, 503 | Failure tied to B or S2's state/tenant. |
| S3 | C, C, C | 200, 200, 200 | Control C. |
| S4, no cookie | A, C, B | 200, 200, 503 | Inspect non-sticky policy. |

This is **hypothetical data**. To prove B is broken, keep the exact same account role and test payload across nodes rather than conflating S2's session fault with backend B. Once mapping is confirmed, inspect B's app logs, version, dependencies, and routes.

### 13.3. Source-IP Affinity Must Measure the IP the LB Actually Sees

One reused source IP does not test fairness across users. With CGNAT, many users share one public IP and land on one node; one user switching Wi-Fi/4G can switch backends. Use authorized test sources and trusted metadata; never forge `X-Forwarded-For` to influence production distribution.

## 14. HTTP/2, gRPC, and Connection Draining

### 14.1. Long-Lived Connections Can Pin Errors per User

A gRPC client opens an HTTP/2 connection at 09:00 to B and sends 900 RPCs over that channel. A new connection at 09:15 gets assigned to A by the L4 LB. 900 failing RPCs on B do not prove the LB picked B **900 times**: it may have picked B **once at TCP establishment**.

Record connection ID, open timestamp, selected upstream, stream/RPC method, `grpc-status`, HTTP/2 protocol, and retries. `grpc-status: 0` indicates RPC success at the gRPC layer; HTTP/2 status 200 alone is insufficient.

### 14.2. Draining Nodes and Open Connections

When B is unhealthy or draining, new connections may stop selecting B, while existing HTTP/2/gRPC streams continue for a window per policy. HTTP/2 `GOAWAY` and client reconnect logic may be involved.

If only older sessions fail after B is drained, check connection IDs/timestamps and drain grace periods instead of immediately changing cookies. Never unconditionally kill all in-flight requests if writes or long streams are running.

### 14.3. QUIC/HTTP/3 Differs from TCP

QUIC over UDP uses connection IDs and can support migration across IP changes per implementation. Some LBs implement affinity by QUIC connection ID; do not assume TCP source-IP hashing applies to HTTP/3. Collect dedicated protocol/version/transport telemetry and exact LB policies.

## 15. Measure at Exact Timestamps to Avoid Missing Ejection and Retries

Hypothetical event sequence:

~~~text
10:00:00 A/B/C active, weights 5/3/2
10:01:10 Req R1 -> B -> 502, retry -> A -> 200
10:02:00 B attempt error rate rises; probe still healthy
10:05:00 Passive outlier policy ejects B
10:05:10 New requests pick only A/C
10:10:00 B trial recovery, takes partial traffic
~~~

Taking a 10-minute average share without splitting the timeline misjudges the algorithm. Retries can mask B's failures inside final 200s; ejection lowers B's share even while configured weights stay constant.

With hedging, one client request spawns two concurrent attempts; cancelling the losing attempt does not prove that backend failed. Evaluate gRPC stream retries/cancellations alongside deadlines, idempotency, and application semantics.

## 16. Observing Network and Per-Layer Behavior When a Backend Fails

### 16.1. TCP Path / Return Path

If the LB logs picking B yet hits connect timeouts, capture from proxy and B:

~~~bash
# Only when authorized on the appropriate host/interface.
sudo tcpdump -ni eth0 -tttt \
  'tcp and host 10.20.0.12 and port 8080'
~~~

Track 5-tuple, timestamps, SYN/SYN-ACK/ACK, and retransmissions/RSTs. If the proxy sends SYN yet B sees nothing, check forward route/ACL/NAT; if B sends SYN-ACK yet the proxy receives nothing, check the return path. Never blame the backend process from a one-sided capture.

### 16.2. TLS/HTTP/gRPC Errors Are Not Uniform

- TCP OK, TLS fails to B: inspect SNI, SAN/cert chain, client trust, mTLS, ALPN.
- TLS h2 OK yet gRPC `UNAVAILABLE`: inspect `grpc-status`, method, backend handler, proxy upstream protocol/trailers.
- HTTP 403 for only one tenant: may be intended authorization, not wrong LB selection.
- HTTP 502 from invalid upstream response differs from HTTP 504 gateway timeout; check logs of the **status-emitting component**.
- HTTP 200 on health path does not prove DB/queue-backed POST/gRPC streaming works.

Undecrypted TLS PCAPs typically hide plaintext HTTP request IDs; use gateway/backend logs and traces. When decryption is strictly required, use only authorized tools/keys and minimize secret/payload exposure.

### 16.3. SNAT Changes Client Addresses Seen by Backends

The backend may see only proxy IP `10.20.0.5` or an SNAT IP, with end-user IPs in trusted forward headers. For source-IP affinity, verify **which address the LB hashes at which hop**. Never treat one backend TCP peer line or client-supplied `X-Forwarded-For` as global ground truth.

## 17. Scenario A — One Backend Fails, ~25% Error Rate

**Hypothetical context:** L7 LB has four equal-weight backends A/B/C/D with no stickiness on `GET /api/catalog`. Health `/healthz` on all four returns 200, yet users see ~25% HTTP 500s.

| Backend | Selected Requests | HTTP 200 | HTTP 500 |
| --- | ---: | ---: | ---: |
| A | 250 | 250 | 0 |
| B | 250 | 0 | 250 |
| C | 250 | 250 | 0 |
| D | 250 | 250 | 0 |
| **Total** | **1,000** | **750** | **250** |

**Analysis:** assuming no retries, the app route fails 100% on B and B gets 25% of selections, yielding 25% total errors. In reality stickiness, retries, and route mix alter that ratio. Inspect gateway selected upstream by request ID and B's app logs.

**Remediation:** if B has a wrong config/secret/dependency, fix B or drain/roll back B per change process, checking A/C/D capacity and draining. Never alter DNS/RR merely to hide B's errors.

**Verification:** under the same traffic mix/load, B serves the API cleanly, per-backend error rate drops, and end-user errors, retries, p95, and health stabilize.

## 18. Scenario B — Cookie Stickiness Pins a User Group to a Failing Backend

**Hypothetical context:** A/B/C are healthy, sticky cookie TTL 30 minutes. Synthetic session S1 always gets 503; S2 always gets 200.

~~~text
S1 -> affinity cookie C1 -> B
   req-301 -> B -> 503
   req-302 -> B -> 503
S2 -> affinity cookie C2 -> A
   req-401 -> A -> 200
   req-402 -> A -> 200
~~~

**Evidence:** logs prove mapping; each session's cookie is stored/sent back properly; testing the exact same method/payload/role on A and B shows B fails due to DB config. Seeing only S1 fail is insufficient to prove B is buggy if S1 differs in data or permissions.

**Remediation:** fix B's config or drain the node under approval, reviewing session remapping when B becomes unhealthy. Clearing user cookies only shifts nodes temporarily, can break sessions, and is not a root fix. Never put real cookie values in public tickets.

**Verification:** both S1/S2 work and backend mapping/failover follow contract; users never have to clear cookies to avoid errors.

## 19. Scenario C — CGNAT and Source-IP Hashing Create a Hotspot

**Hypothetical context:** An ISP puts 8,000 users behind CGNAT, so the LB sees only a few source IPs. Source-IP hashing routes most traffic to C, pushing C CPU to 95%, growing queues, p99, and HTTP 503s while A/B have spare headroom.

**Investigation:** identify the actual source IP hashed by the LB (never trusting self-declared headers), count distinct source keys and distinct sessions, RPS/active requests per backend, and cross-check locality/health/weights/versions. One hot key can overload a backend even while the hash works as designed.

**Remediation:** consider authenticated affinity keys, shared session store/stateless architecture, or changing distribution policy as required. Never switch to untrusted headers or blindly add nodes without realizing a single hot key still lands on one backend.

**Verification:** better load balance across sessions/requests, hot user cohort stops failing, and session consistency and security remain intact.

## 20. Scenario D — One gRPC Channel Pins to Backend B

**Hypothetical context:** L4 LB selects targets at TCP creation. A gRPC client opens one HTTP/2 channel at 09:00 to B and sends 900 RPCs, mostly failing `UNAVAILABLE`; a fresh channel at 09:15 hits A and succeeds.

~~~text
CH1 opened 09:00 -> B -> 900 RPCs (mostly UNAVAILABLE)
CH2 opened 09:15 -> A -> RPC success, grpc-status: 0
~~~

**Reasoning:** there may have been **only one L4 selection** for CH1, not 900 selections to B. Passing TCP health does not check gRPC methods. Inspect connection ID/open time, selected backend, HTTP/2 ALPN `h2` if TLS, `grpc-status` trailers, and app logs.

**Remediation:** fix B's method/dependency, evaluate service-aware health, draining, and client-side channel balancing if architecture requires. Avoid abruptly killing long-lived streams with side effects.

**Verification:** real RPCs succeed through B, channel reconnect/failover follows policy, and no retry storm occurs.

## 21. Scenario E — Retries Mask Backend B's Localized Failures

**Hypothetical context:** B hits upstream TLS resets on 40% of attempts; the gateway retries GETs to A/C. Final user 5xx is only 0.2%, yet p95 rose 180 ms and retries occur on 12% of requests. B's health stays 200.

**Analysis:** low end-user 5xx does not mean B is healthy. One request can fail on B then succeed on A; separate upstream attempts, retry reasons, and final outcomes in statistics. Distinguish cancelled hedges from true errors.

**Diagnosis:** gateway attempt logs, B's TLS certificate/SNI/mTLS/ALPN, reset source, and B's resource metrics. If only B fails certificates, it is an endpoint B issue rather than weight distribution.

**Remediation:** fix B, and consider temporary ejection under approved policy and A/C capacity. Never enable retries for non-idempotent POSTs outside contract.

**Verification:** upstream attempt error rate and retries drop, p95/p99 recover, and TLS/HTTP/gRPC through B pass.

## 22. Scenario F — Weight Skew from Zones and Slow-Start

**Hypothetical context:** weights A/B/C=5/3/2; over a 15-minute window C gets only 3%. Yet C recently deployed, was in warm-up, is ineligible in zone X, and suffered temporary outlier ejection.

**Analysis:** C's 20% weight is not the expected share across a window spanning multiple eligibility states. Segment by when C registered, passed health, exited slow-start, and experienced ejection/recovery, plus zone, route, stickiness, L4/L7, and retries.

**Remediation:** if after warm-up C still gets abnormally low traffic within **a stable eligible set**, inspect counters/algorithm/config for the cause. Never tweak weights to compensate for an active, legitimate ejection.

**Verification:** per-zone/per-route selection shares and app outcomes align with policy without overloading A/B.

## 23. Scenario G — POST Fails Only on Canary B

**Hypothetical context:** B runs a new version; `GET /healthz` and `/api/catalog` both return 200, yet `POST /api/order` returns 500 while A/C succeed. Gateway request IDs show failing POSTs hit B, and B logs DB write permission denied because its service account lacks privileges.

**Investigation:** versions, feature flags, secrets/configs, database ACLs, and app error paths. GET/health do not exercise write dependencies. Do not blame RR for selecting B per policy.

**Safe testing:** use sandbox/test tenants with idempotency/cleanup or logs of real requests; never create production orders with real tokens just to reproduce.

**Remediation and verification:** fix identity/permissions or perform a controlled rollback of B; B handles test POSTs cleanly, user requests succeed, and routing remains valid.

## 24. Scenario H — Drained Backend Still Emits Errors on Old Sessions

**Hypothetical context:** B is marked unhealthy at 10:05, yet some HTTP/2/gRPC clients still report errors from B until 10:08. New connection counters no longer pick B.

**Explanation:** existing TCP connections can remain attached to B during connection draining or before GOAWAY/reconnect, distinct from sticky cookies for new requests. Some policies also fail open or suffer stale state propagation.

**Evidence:** connection IDs created prior to 10:05, per-stream selected upstream, health transitions, drain grace, and backend logs. Never rely solely on a dashboard screenshot.

**Remediation:** tune graceful draining/readiness/channel lifecycles per contract while avoiding interrupting in-flight writes/streams; if fail-open exists, evaluate product policy and impact.

**Verification:** new connections stop reaching B once ineligible per policy; old sessions finish or reconnect cleanly without state loss or excessive truncated responses.

## 25. Common Reasoning Errors

| Hasty Judgment | Why It Is Wrong or Insufficient | Evidence Required |
| --- | --- | --- |
| "Three backends means three requests must split evenly." | Random/hash/least/weighted and L4 connection selection behave differently. | Algorithm and selection unit. |
| "Weights 5/3/2 must yield exact 50/30/20 in one minute." | Small samples, stickiness, zones, slow-start, ejection. | Stable policy/membership window. |
| "cURL's remote IP is the backend." | Usually VIP/CDN/forward proxy. | Gateway selected upstream by request ID. |
| "100 gRPC RPCs mean 100 LB selections." | May share one HTTP/2 channel/TCP connection. | Connection ID and L4/L7 policy. |
| "Sticky cookies guarantee session state." | Cookies steer routing, not state replication. | Session store and failover tests. |
| "Source IP represents one user." | CGNAT/proxies aggregate many users onto one IP. | Trusted source identity and distinct sessions. |
| "Any `X-Forwarded-For` header is trustworthy." | Can be spoofed without a trusted proxy chain. | Proxy normalization and security policy. |
| "Health 200 means every method/route works." | Probes rarely check POST/DB/gRPC. | Per-route, per-backend app logs. |
| "Users getting 200 means upstream has no errors." | Retries mask failed attempts and raise latency. | Upstream attempts, retry rate, p95/p99. |
| "One session always failing proves node B has a bug." | Tenant/session data may differ. | Same payload/role across nodes. |
| "Unhealthy backend gets zero requests." | Existing connections, draining, fail-open, stale config. | Connection ID/timeline and LB policy. |
| "Direct backend passes, so the LB is broken." | Source/Host/SNI/mTLS/headers differ from real path. | Compare same request contract per hop. |
| "Changing DNS or clearing cookies is a root fix." | Only shifts sessions off a bad node temporarily. | Fix node/app and verify broadly. |
| "HTTP 200 proves gRPC succeeded." | Need `grpc-status`/trailers and outcome. | gRPC method logs. |
| "One TCP timeout proves the backend app hung." | Could be route/ACL/NAT or return path. | Two-sided SYN/SYN-ACK PCAP. |
| "C gets little traffic so the algorithm is broken." | C may be ineligible or lower priority. | Eligibility/weights over time. |

## 26. Self-Check Exercises and Answers

### Exercise 1 — L4 Per-Connection Selection

L4 round robin selects backends per TCP connection. An HTTP/2 client sends 100 requests over one TCP connection. Must those 100 requests split evenly?

**Answer:** No. L4 pinned the single connection to B; multiple HTTP/2 streams share the same peer. Measure connection counts and selected backends rather than equating them with request counts.

### Exercise 2 — Weighted Distribution

A/B/C have weights 5/3/2, all eligible, same zone, no stickiness. Over 1,000 uniform selection events, what are the target shares?

**Answer:** A 50% (~500), B 30% (300), C 20% (200). These are nominal ratios, not exact guarantees in very short windows.

### Exercise 3 — Least Connections

A has 20 TCP connections, B has 5, C has 8. Can you guarantee the next request goes to B?

**Answer:** No. Eligibility, weights, locality, session affinity, concurrency, and product connection definitions still apply; you can only expect B to be favored under the pure algorithm at a qualifying moment.

### Exercise 4 — Cookie Affinity

Session S1 always hits B and gets 503; S2 always hits A and gets 200. Is this enough to prove B is broken?

**Answer:** Not yet. Compare the same method, role, and tenant/test payload and inspect gateway/app logs; S1 could carry specific failing data distinct from backend config.

### Exercise 5 — CGNAT Source IP

5,000 users behind one public CGNAT IP hit a hotspot when the LB hashes by source IP. Why?

**Answer:** Many users share one hash key and land on one backend despite being independent users. Analyze the actual source IP seen by the LB and per-key load; consider alternative affinity with proper trust/security.

### Exercise 6 — Retries and Denominators

One request tries B and gets 502, retries A and gets 200. How do you count final user errors and attempt errors?

**Answer:** By final HTTP response, the request succeeded, yet there were two upstream attempts and one failed attempt on B. Do not count that as two end-user requests.

### Exercise 7 — GET Health Passes, POST Fails

B returns `GET /healthz` 200 yet `POST /api/order` 500; A/C are normal. Should you change the RR algorithm immediately?

**Answer:** No. Investigate B's app route, DB write access, version/secrets, and logs. You may temporarily drain B under incident authority, yet the root fix lies in B's underlying cause once proven.

### Exercise 8 — Remote IP

cURL reports `remote_ip=203.0.113.80` while backend pool IPs are internal. Do you know which backend handled the request?

**Answer:** No. Remote IP may be VIP/CDN/proxy. Check upstream address by request ID or backend traces.

### Exercise 9 — Small Sample

A random LB is expected to pick B 20% of the time; over 10 requests B never appears. Is that enough evidence of a broken algorithm?

**Answer:** No. Sample size is too small, and requests might be correlated via cookies or connections; verify policy and measure across a proper sample of independent selections/keys.

### Exercise 10 — Unhealthy Backend Still Logs Requests

B is marked unhealthy yet still logs requests. Is the LB definitely buggy?

**Answer:** No. Existing connections/draining, fail-open, stale state, or bypass routes explain it; verify timestamps, IDs, and policy.

### Exercise 11 — gRPC Channel

Channel CH1 to B opened before B was drained, yet RPCs still fail on B afterward. Reasonable explanation?

**Answer:** The older L4/HTTP/2 connection is still draining or has not reconnected. Check connection ID, GOAWAY, upstream, and client reconnects.

### Exercise 12 — Zone Locality

C has 20% weight globally yet is ineligible in zone X. Should C receive 20% of zone X traffic?

**Answer:** No. Compute expected share over eligible targets per zone/route, not the global pool.

### Exercise 13 — Consistent Hashing

Does adding backend D keep every session key on its old node?

**Answer:** No. Consistent/rendezvous hashing minimizes remapping, yet still moves a fraction of keys. Plan for state/cache migration.

### Exercise 14 — Differing Error Rates

B had 50 errors out of 100 attempts, yet only 2 final client requests failed due to retries. How do you report accurately?

**Answer:** B's attempt error rate = 50%. Final user error rate = 2 divided by **total client requests**, not divided by 100 attempts if that is not the user request denominator.

### Exercise 15 — Direct Test Differs from VIP

Direct B returns 200; via VIP routed to B returns 502. Can you confirm an LB bug?

**Answer:** Not yet. Compare source, Host/SNI, mTLS, auth, headers, protocol, and timeouts; the fault may lie on the proxy→B leg rather than the distribution algorithm.

### Exercise 16 — Spoofed `X-Forwarded-For`

Is it safe to hash on client-sent `X-Forwarded-For` without checking trusted proxies?

**Answer:** No. The header can be spoofed, affecting routing and security. Use only values normalized across a trusted proxy chain.

### Exercise 17 — Ejected Mid-Window

B was outlier-ejected for 10 minutes and then re-entered in slow-start. Is it valid to compare the whole hour's traffic share against static weights?

**Answer:** No. Split into intervals of stable eligibility/weights on the same route/zone, accounting for stickiness and retries.

### Exercise 18 — gRPC Health vs Real Method

B returns `SERVING` for `grpc.health.v1.Health/Check` yet `Order/Create` returns `UNAVAILABLE`. Contradiction?

**Answer:** No. The health API tests a different contract; check method logs, dependencies, deadlines, streams, and `grpc-status` of the real RPC.

## 27. Investigation Report Template

~~~text
INCIDENT:
Ticket, UTC timestamp, window, and load level:
URL/hostname, source network, method/path, HTTP/gRPC status:
Client remote VIP/proxy, DNS A/AAAA, TLS SNI/ALPN:
Request/trace ID and client/session cohort (no secrets):

LB/ROUTE:
Product/version, L4 or L7 layer, target group/cluster:
Algorithm, weights, priority/locality/zone, config version:
Eligible backend set and membership timeline:
Cookie/source-IP/hash affinity, TTL/remap policy:
Slow-start, active health/passive ejection, drain/fail-open:
HTTP/2/gRPC/QUIC connection reuse, retry/hedge policy:
Selected upstream(s) by request ID, attempt sequence:

METRICS:
Requests by route/tenant/zone/version:
Selection events / upstream attempts per backend:
Attempt failures vs final client failures:
Expected distribution for exact eligibility and window:
Distinct session keys and load per key if available/authorized:
p50/p95/p99, CPU/FDs/DB pool, active requests:

BACKEND:
Deploy/config/secret revision and per-node dependencies:
Per-node app route results with same method/Host/SNI/role:
TCP SYN/SYN-ACK, path/return path, NAT if relevant:
TLS/mTLS, HTTP headers, gRPC status/trailers:
Gateway vs backend logs correlated by request ID:
Per-backend direct tests and differences from VIP path:

CONCLUSION / CHANGE:
First failing layer with evidence:
Proven root cause; missing data:
Mitigation vs root fix, remaining capacity, rollback:
Post-fix verification with same source/session/route/load:
Health, distribution, retries, latency, business outcome:
Monitor across peak hours and failure cycle:
~~~

**Evidenced conclusion template:** "During 10:00–10:20 UTC, the L7 LB distributed traffic per policy, yet backend B suffered 82/310 upstream attempts returning 502 while A/C stayed under 1%. Gateway and B logs correlated by request ID show B workers restarting on OOM limits. Cookie affinity pinned a cohort of sessions continuously to B; retries masked many errors from final HTTP status. There is no evidence of a misbehaving distribution algorithm. Fix memory/process lifecycle on B, verify session failover, and monitor attempt errors and p95 post-remediation."

## 28. Acceptance Checklist

- [ ] Confirmed exact URL/route/target group/VIP, source network, and HTTP/gRPC protocol.
- [ ] Separated L4 per-connection selection from L7 per-request/stream selection; accounted for HTTP/2/gRPC/QUIC reuse.
- [ ] Recorded algorithm, weights, locality/priority, eligible backends, and membership change timestamps.
- [ ] Verified cookie/source-IP/hash key, TTL, stickiness remapping, without logging secrets.
- [ ] Avoided trusting client-declared forwarded IPs without trusted proxy normalization.
- [ ] Correlated request IDs to real backends and all upstream attempts/retries, rather than inferring from cURL remote IP.
- [ ] Counted selection share, attempt error rate, and final user error rate with separate denominators.
- [ ] Segmented metrics by route/method, tenant/session, source/zone, version/canary, and time.
- [ ] Cross-checked health checker and app route; health 200 does not prove POST/gRPC works.
- [ ] Collected specific backend failure evidence from logs/configs/dependencies/resources or the path to the backend.
- [ ] Kept Host/SNI/auth/role/payload/source equivalent across per-backend and VIP tests without unauthorized side effects.
- [ ] Checked TCP SYN/SYN-ACK, return path, NAT, TLS/mTLS, and HTTP/gRPC on the right hop when needed.
- [ ] Accounted for retries, hedging, ejection, draining, fail-open, and connection reuse before altering algorithms.
- [ ] Planned changes with canary, rollback, remaining-node capacity assessment, and session consistency.
- [ ] Verified app success, error rate, p95/p99, retries, and distribution over an adequate window post-change.
- [ ] Report clearly states evidence, remaining uncertainties, and conclusions free of guesswork.

**Core principle:** **Distribution algorithms select backends using a defined unit and eligible set; affinity holds related requests on one backend; localized failures affect only requests/attempts actually traversing the faulty route or node.** Finding the true cause requires correlating **algorithm, eligibility, affinity keys, connection/request semantics, upstream attempts, and application outcomes** along one timeline. Only then should you decide with evidence—not guesses—whether to fix a backend, route, session policy, health check, or weight.
