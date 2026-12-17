# Correlating Incidents with TTL, DNS Changes, and Endpoint Redistribution

A service calling `https://api.example.com` fails only about 10–15% of requests during the 20 minutes following a deployment. The DNS team confirms the A record has been switched to a healthy IP with a TTL of just 60 seconds, yet several Java processes keep connecting to the old IP. Meanwhile, a 90/10 weighted traffic shift to the new version concentrates errors on one endpoint. Looking at an aggregate dashboard, engineers see "random" errors—whereas breaking down by **destination IP, resolver, socket, and timestamp** reveals a crystal-clear pattern.

In troubleshooting intermittent network failures, the question is never merely "which IP does DNS return right now?" Rather: **what did DNS return to whom, at what time, where was it cached, which IP did the application actually choose, how long does that connection stay alive, and which endpoint actually handled the request?** Changing a DNS record or tuning TTL rarely takes immediate effect on existing TCP/TLS/HTTP/2/gRPC connections; load balancers, service discovery, and health checks can also distribute requests differently from expected ratios over short windows.

This lesson belongs to the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module, training the workflow from identifying symptoms/blast radius to inspecting DNS, IP, routing, TCP, TLS, and HTTP via measurements, logs, and packet captures to **isolate the cause instead of changing configuration by guesswork**.

The domain names `api.example.com`, `old.api.example.com`, `new.api.example.com` and addresses `192.0.2.10`, `192.0.2.20`, `198.51.100.40`, `203.0.113.80`, `2001:db8::10` are documentation examples only (never targets for live traffic). Experiments should use zones, resolvers, and test applications you are authorized to manage; do not flush DNS caches, adjust weighted routing, or shift production traffic without a plan and approval.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish the TTL on a DNS answer from **how long an application uses an IP** and **the lifetime of TCP/HTTP/2/gRPC connections**.
2. Trace caching layers: authoritative DNS → recursive resolver → OS stub/browser/runtime/application cache; identify which mechanism is holding the old address.
3. Understand A/AAAA TTLs, CNAMEs, negative caching (`NXDOMAIN`/NODATA), and resolvers serving stale data; never equate "TTL 60s" with "every client switches IP after 60s."
4. Gather evidence for authoritative answers, recursive answers, effective DNS answers, and **remote socket IPs** at the exact client, region, namespace, IP family, and timestamp.
5. Correlate failures with record changes, canary weights, DNS routing policies, load balancer target registration, readiness/health, and draining/connection reuse.
6. Analyze divergence between expected and observed traffic ratios caused by DNS caching, resolver aggregation, keep-alive, session affinity, and multiple requests per connection.
7. Design safe experiments using `dig`/`Resolve-DnsName`/`resolvectl`/`curl --resolve`, request ID logging, flow logs, and TCP captures.
8. Recognize when DNS is merely the endpoint-selection factor while the immediate cause lies in IPv6 routing/TLS/SNI/firewall/backend—or when DNS lookup/caching itself causes the error.
9. Build a timeline correlating TTL, change events, selected IP, socket age, HTTP status, and network/TLS errors, with negative controls to falsify hypotheses.
10. Write an incident report stating confidence levels, proposing a narrow fix, and validating forward path, return path, and business outcomes.

## 2. Separating Three Layers of "Endpoint Change"

### 2.1. Changing the DNS Answer

Authoritative DNS updates an RRset, e.g., from `192.0.2.10` to `192.0.2.20`, or adds A/AAAA records. Recursive resolvers can keep returning old data until their cached remaining TTL expires. Answers can vary by resolver, geography, ECS, routing policy, and query time.

### 2.2. Changing the Target of a New TCP/TLS Connection

The application must perform **a fresh DNS resolution or read an updated cache**, pick an address, and initiate a **new connection** to that endpoint. A new DNS answer never forces an already `ESTABLISHED` socket to `192.0.2.10:443` to migrate mid-flight to `192.0.2.20:443`. A TCP 5-tuple does not change endpoints mid-connection.

### 2.3. Changing Where a Request Is Handled Behind a VIP/Load Balancer

Even if a client always dials a single VIP `203.0.113.80:443`, the target group can shift backends A→B based on health, readiness, weights, or session affinity. In an L7 reverse proxy, client→VIP and proxy→backend are **two separate connection legs** with different policies and lifetimes. An incident may have nothing to do with public DNS changes even as backend distribution shifts.

~~~mermaid
flowchart LR
  APP["Client application"] --> CACHE["Resolver/cache"]
  CACHE --> DNS["DNS answer: IP A or IP B"]
  APP --> TCP["TCP/TLS connection to selected IP"]
  TCP --> VIP["VIP / Load balancer if present"]
  VIP --> BE1["Backend v1"]
  VIP --> BE2["Backend v2"]
  LOG["Request ID / upstream logs"] -.-> BE1
  LOG -.-> BE2
~~~

**Distinguish on the incident table:** `DNS answered A`, `socket connected A`, and `request served by backend A` are **three different fields**. When logs show only the hostname, you do not yet know which endpoint actually handled the traffic.

## 3. What TTL Is—and What It Is Not

### 3.1. TTL Belongs to the DNS Resource Record

In DNS, TTL (time to live) accompanies resource records; a recursive caching resolver may hold an RRset up to the duration returned by authoritative DNS (subject to resolver policy/implementation). When querying a recursive resolver, the TTL in the reply is typically the **remaining cache lifetime**, counting down toward 0. Querying authoritative vs. recursive directly can show different TTLs **without any conflict**.

~~~text
t=00s  Authoritative A api.example.com = 192.0.2.10, TTL=120s
t=10s  Resolver R1 queries and caches A/TTL~120s
t=50s  Client X asks R1, receives A=192.0.2.10, remaining TTL~80s
t=60s  Authoritative updates A to 192.0.2.20, TTL=60s
t=65s  Client X asks R1, can still receive cached A=192.0.2.10
t=130s R1 old cache expires; re-queries and can receive A=192.0.2.20
~~~

This timeline is simplified, **assuming no serve-stale/prefetch, resolver policy overrides, or client-side caches**. Never assume all resolvers expire on the exact same second—each queried authoritative DNS at a different time.

### 3.2. TTL Is Not a Socket Expiration Timer

DNS cache expiration affects only the **next resolution**. An HTTP/1.1 keep-alive connection or HTTP/2/gRPC channel can live for minutes or hours if kept open and reused; the client may not even invoke DNS while reusing that socket/channel. Applications with manual IP caches or custom connection pools can also pin endpoints under separate policies.

### 3.3. TTL Is Not an Absolute Rollout Deadline

Lower TTLs let compliant resolvers re-query sooner, at the cost of higher DNS query rates, yet still do not guarantee every client switches on schedule due to cache hierarchies, DNS failures/serve-stale, local overrides, client libraries, sticky connections, DNS rebinding protections, and already-connected traffic. High TTLs reduce query rates but slow down draining an endpoint.

### 3.4. TTL vs. Time Elapsed Since the Change

If you try to speed up a migration from TTL 3600 to 60 **at the exact moment you swap the IP**, resolvers still hold the **old RRset with TTL 3600** until it expires. Lowering TTL must happen **well before** a planned change so high-TTL caches expire beforehand. Do not apply that rule mechanically in an emergency: during an active outage, protect the old endpoint/drain and shift traffic quickly at the LB when possible.

## 4. A/AAAA, CNAME, and Multi-Level TTL Chains

### 4.1. A Hostname Can Traverse a CNAME

~~~text
api.example.com.      CNAME  edge.example.net.    TTL 300
edge.example.net.     A      192.0.2.10           TTL 60
edge.example.net.     AAAA   2001:db8::10         TTL 60
~~~

CNAME and A/AAAA records have **independent TTLs**; resolvers can cache each component separately. Changing the A record of `edge.example.net` lets clients holding the cached CNAME pick up the new IP when A expires; changing the **CNAME target** leaves cached CNAMEs pointing to the old target even if the A TTL is short. Never apply the A record's TTL to every link in the chain.

### 4.2. A and AAAA Can Take Different Paths

Dual-stack clients can receive both A and AAAA records. The OS/library uses address selection policies, Happy Eyeballs, or family preference to pick an IP; DNS logs show both records but **do not tell you which IP was dialed**. A broken IPv6 path can cause slowness or flakiness while IPv4 stays healthy; tests must separate `curl -4`/`curl -6` and capture the effective remote IP.

### 4.3. Multi-Address RRsets Do Not Guarantee Even Request Splits

~~~text
api.example.com  60  IN  A  192.0.2.10
api.example.com  60  IN  A  192.0.2.20
~~~

Resolvers can return and reorder the whole RRset. Clients do not necessarily round-robin 50/50: one process picks the first address, a pool holds long-lived sockets, a caching resolver serves a fixed order, or Happy Eyeballs prefers one path. "DNS has two A records" is not a promise that 50% of HTTP requests reach each backend.

### 4.4. DNS Aliases, CNAME Flattening, and Provider-Managed Endpoints

Some DNS providers offer alias/ANAME/flattening features that return A/AAAA directly without exposing a CNAME to clients, with custom TTL/health/georouting behavior. A managed load balancer hostname can resolve to changing sets of IPs controlled by the provider. Read **effective authoritative and recursive answers** rather than inferring behavior from UI object types.

## 5. Where Is Cache Held? Mapping Layer by Layer

~~~mermaid
flowchart LR
  AUTH["Authoritative DNS"] --> REC["Recursive resolver R1/R2"]
  REC --> OS["OS stub / local forwarder"]
  OS --> RUN["Runtime: JVM/Netty/browser/app cache"]
  RUN --> CHAN["Client connection pool / HTTP2 channel"]
  CHAN --> EP["Remote socket / backend"]
~~~

Not every client passes through all layers or in one rigid order. A JVM may use a name-service provider, OS APIs, or a library DNS resolver; browsers may use DNS-over-HTTPS (DoH); containers often use a DNS forwarder/CoreDNS. Once one layer caches an old answer, downstream layers can preserve it independently.

### 5.1. Authoritative DNS

Returns RRsets per config, health policy, geo, or ECS; TTL is an attribute of the returned record. If different authoritative nameservers return inconsistent answers after a change, suspect replication/control-plane lag or split-DNS config; query **each authoritative NS** if authorized. Never dismiss this vaguely as "Internet DNS propagation" without checking where divergence lies.

### 5.2. Recursive Resolver

Caches positive answers, negative answers, and may apply serve-stale, prefetch, or TTL clamping. Two recursive resolvers can return different addresses in the same minute. Querying a public resolver via `@1.1.1.1` **does not prove** the application uses that resolver.

### 5.3. OS Stub / Local Cache

Windows DNS Client, `systemd-resolved`, `nscd`, `dnsmasq`, or container-local resolvers can cache or forward queries. Do not assume every Linux host runs `systemd-resolved` or `nscd`; `getent hosts` may read NSS, `/etc/hosts`, mDNS, and other sources, not just DNS. That is why `dig` and application API calls can diverge.

### 5.4. Runtime / Application Cache

Java `InetAddress`, Netty DNS resolver, OkHttp/JDK HttpClient, browser caches, or custom service discovery maintain their own caches and selection logic depending on version and configuration. A JVM sticking to an old IP does not prove the recursive resolver returned stale data: Java may have cached it, the pool may be reusing sockets, the app may hold `InetSocketAddress`, or the client never re-resolved.

### 5.5. Connection Pools Extend Endpoint Lifetime

Even after every DNS cache expires, a pool holding open sockets to the old IP keeps serving requests over them. Compare **DNS TTL histograms and active connection age** side by side. If restarting an app temporarily makes the error vanish, the restart cleared runtime caches *and* closed old sockets simultaneously; it **does not** prove DNS caching alone was at fault.

## 6. Negative Caching: NXDOMAIN and NODATA Have Their Own TTL

### 6.1. Negative Results Can Also Be Cached

If `api.example.com` briefly does not exist during a rollout, a recursive resolver can cache **NXDOMAIN** (name does not exist) or **NODATA** (name exists, no record of requested type) per the SOA record / negative caching policy. After the record is created, some clients continue seeing failures until the negative cache expires.

~~~text
t=00s  Client R queries new-api.example.com A, authoritative returns NXDOMAIN
t=02s  R caches negative response per negative TTL
t=30s  Team creates new A record at authoritative DNS
t=35s  R still returns NXDOMAIN from negative cache
t=??   Negative cache expires; R re-queries and gets the new A record
~~~

Negative TTL is not the TTL of the not-yet-existing A record; its semantics follow DNS protocol/SOA rules and resolver implementation. Never guess a fixed 30s or 60s.

### 6.2. Distinguishing NXDOMAIN, NODATA, and SERVFAIL

| Response | Basic Meaning | What to Check |
| --- | --- | --- |
| `NXDOMAIN` | QNAME evaluated as non-existent | Zone config, authoritative state, negative cache |
| `NOERROR` without matching A/AAAA | Name may exist, queried record type absent | A vs. AAAA, CNAME chain, NODATA handling |
| `SERVFAIL` | Resolver/server failed to process | DNSSEC, authoritative reachability, resolver health, recursion |
| `REFUSED` | Resolver/server rejected query | ACL/policy, recursion restrictions |
| Timeout | No DNS response within deadline | UDP/TCP 53, DoH/DoT, resolver loss/overload |
| Unexpected A/AAAA returned | Could be valid per policy/region/cache | Actual resolver, ECS, TTL, split horizon |

Never call `SERVFAIL` an `NXDOMAIN`: negative caching and retry semantics differ. Creating a record won't fix an unreachable resolver. An A query succeeding does not prove AAAA or DNSSEC are healthy.

### 6.3. Caution Before "Clearing Cache" to Test

Flushing caches system-wide or restarting production DNS resolvers can cause sudden query spikes, shift traffic abruptly, and destroy forensic evidence. First compare authoritative vs. recursive answers, remaining TTL, and application logs/traces; use a dedicated test resolver/namespace when needed. Flush caches only on an approved single client with clear canary/rollback criteria.

## 7. Serve-Stale, Prefetch, and TTL Overrides

### 7.1. Serve-Stale Can Return Expired Records

Some recursive resolvers return expired records when authoritative/forwarders are unreachable or per policy. Thus even when remaining TTL appears to hit 0, an old answer can still appear to preserve availability. Check resolver config/metrics and upstream DNS health; **never** assert every resolver obeys a "hard TTL cutoff."

### 7.2. Resolvers Can Raise Minimum or Lower Maximum TTL

DNS forwarders and caching providers can clamp min/max TTLs, negative TTLs, or prefetch depending on policy. If authoritative TTL is 30s yet a resolver/Java keeps an answer for minutes, distinguish resolver TTL overrides from runtime cache TTL, socket reuse, and log timestamps. Do not accuse a DNS provider of ignoring TTL when the app simply never re-queried.

### 7.3. Split-Horizon and Policy-Based Answers

Internally the same hostname may resolve to a private IP, while externally it returns a public IP. Corporate/VPN split DNS, Kubernetes namespace search suffixes, geo/ECS routing, and CDN health policies cause one name to return multiple answers that are **each valid in their context**. To compare fairly, record resolver IP, source network/region, client subnet if EDNS Client Subnet is used, DNS query type, and timestamp.

### 7.4. Low Authoritative TTL Does Not Prove Clients Re-Resolve

Seeing authoritative query metrics rise after lowering TTL does not prove individual Java processes switched IPs; recursive resolvers may be querying on behalf of thousands of clients while pooled sockets stay pinned to the old endpoint. Measuring **actual remote IP distribution** on new requests is the decisive check.

## 8. DNS Answer vs. Actual Socket Peer IP

### 8.1. Four Questions, Four Measurement Points

~~~text
Q1: What does authoritative DNS return?       A/AAAA/CNAME, TTL, policy
Q2: What does the app's resolver return?      Cache, remaining TTL, DNS error
Q3: Which address did the process select?     OS/JVM resolver, address family, proxy
Q4: Who is the TCP/TLS socket peered with?    Remote IP:port, connection age, LB backend
~~~

Only after answering Q4 can you claim "10% of requests to endpoint B failed." Running `dig api.example.com` from a jumpbox does not substitute for Q2/Q3 on a Java process or Pod with its own resolver.

### 8.2. The Socket Peer Is Not Always the Origin IP

If the app uses an HTTP CONNECT proxy or service mesh egress gateway, the app's TCP peer is the **proxy**, and the proxy resolves the origin and opens a second connection. With an L7 proxy, there are at least two legs: client→proxy and proxy→origin. If app logs show only `remote=10.42.0.20` (the proxy), get the selected upstream destination from proxy logs/traces instead of labeling 10.42.0.20 as origin v1/v2.

### 8.3. Remote IP Changes Without Backend Changing—or Vice Versa

A VIP/CDN/anycast layer may expose multiple IPs fronting the same backend pool; conversely, an unchanged VIP can be rebalanced by an LB to different backends. Log DNS answered IP, TCP remote IP, and selected backend ID separately.

| Observation | What It Proves | What It Does Not Prove |
| --- | --- | --- |
| `dig A` returns IP B | The queried resolver returned B | The app dialed B |
| Java DNS lookup shows B | Java resolver returned/cached B | The HTTP pool opened a socket to B |
| Client socket remote IP is B | TCP connection is peered with B | The LB selected backend B |
| LB log `upstream=B` | Request/flow went to backend B per log | Backend processed business logic cleanly |
| HTTP 503 + request ID | An L7 responder emitted 503 | DNS was wrong or B caused the error |

### 8.4. Don't Forget Source IP and Address Family

Two clients hitting the same remote IP may use different source IPs/NICs/subnets and encounter different firewalls/NATs/routes; one may use IPv6 and the other IPv4. Record source process/Pod/node, actual remote tuple, DNS answer, IP family, UTC time, and request ID when investigating intermittent failures.

## 9. Java, Netty, and Runtime DNS Caching

### 9.1. Java `InetAddress` and Cache TTL

Java enforces DNS caching policies via security properties (such as `networkaddress.cache.ttl` and `networkaddress.cache.negative.ttl`). Effective behavior depends on JDK/version, legacy security manager settings, security policy, name-service providers, and app/framework DNS implementations; **never assume Java caches forever by default or always honors authoritative TTL**.

An app caching `InetAddress` itself or configured with a long cache TTL can keep using an old IP even after recursive resolvers update. Conversely, a runtime returning the new IP does not force an HTTP pool to drop existing sockets.

### 9.2. Inspecting Configuration of a Running JVM

~~~bash
# In an authorized environment, identify the PID and command line of the exact JVM process.
jcmd -l
jcmd PID VM.system_properties
jcmd PID VM.command_line
~~~

These commands are **read-only diagnostics**, though they may expose sensitive environment/system properties; never share raw output containing secrets. Some security properties do not appear in `VM.system_properties` because they are read from `java.security` or provider runtime configs; **their absence in output does not prove default values**. Never edit `java.security` in production or restart JVMs purely on a hunch.

To verify effective cache policy, use source/config inspection and controlled app-level instrumentation logging DNS lookup timings/answers, JDK version, and client DNS resolver. Avoid private JDK APIs or production reflection just to inspect caches.

### 9.3. Netty/Reactor DNS Resolvers Have Their Own Policies

Netty's `DnsNameResolver` and client frameworks can use cache TTLs, min/max/negative TTLs, and channel pooling independent of Java `InetAddress`. With Reactor Netty/Netty, do not infer from JVM `networkaddress.cache.ttl` that the event-loop resolver shares the same cache. Check the resolver implementation, active configuration, connection provider metrics, and client logs.

### 9.4. JDK HttpClient, Apache, OkHttp, and gRPC

Each HTTP/RPC client resolves, connects, and pools differently. JDK HttpClient reuses connections per protocol rules; Apache HttpClient uses route pools with connection TTL/idle eviction; OkHttp has its own connection pool and `Dns` interface; gRPC Java channels hold persistent HTTP/2 transports with independent name-resolution and load-balancing policies. There is no universal "set JVM TTL=30" fix for all HTTP/gRPC clients.

### 9.5. Separating DNS Cache Lifetime from Socket Lifetime

~~~text
t0:  Java resolve api.example.com -> 192.0.2.10
t1:  Java HTTP client connects to 192.0.2.10
t2:  DNS cache record expires; resolver now returns 192.0.2.20
t3:  Existing keep-alive socket to 192.0.2.10 is reused
t4:  A new connection may choose 192.0.2.20 if client resolves again
~~~

If Java logs show the new DNS answer while socket peers remain the old IP, increasing DNS refresh frequency **will not help**: examine connection drain/lifetime, connection pool behavior, and HTTP/2/gRPC channel refresh. Conversely, if new connections still select the old IP, inspect runtime cache/resolver/OS/authoritative DNS.

## 10. Keep-Alive, HTTP/2, gRPC, and Connection Pinning

### 10.1. HTTP/1.1 Persistent Sockets

After an HTTP response, a client may keep the TCP/TLS connection idle for reuse. Lowering DNS TTL to 30s does not alter the remote IP of an established socket. Idle/max lifetimes and server/LB close policies govern how long it remains open. A pool holding sockets to both old and new IPs can produce interleaved errors until old sockets close.

### 10.2. HTTP/2 and gRPC Multiplexed Channels

A single HTTP/2 connection carries many streams; a gRPC channel can hold a transport open long-term and dispatch many RPCs to one chosen backend/endpoint. HTTP/2 `SETTINGS`, `GOAWAY`, max concurrent streams, keepalive, and resolver re-resolution/LB policies govern traffic steering. Never assume "TTL is 60s, so all gRPC calls after 60s switch IPs."

Some clients support DNS re-resolution and LB policies like `pick_first` or `round_robin` across multiple subchannels, with semantics varying by client/version/config. Inspect actual channel state and selected subchannel addresses rather than just DNS answers.

### 10.3. HTTP/2 Connection Coalescing and CDN

Clients may reuse a single HTTP/2 connection across multiple origins when certificate, DNS/IP, connection policy, and implementation conditions permit. This further breaks any 1:1 mapping between hostname and TCP socket. When investigating SNI/Host/authority, record the request hostname alongside remote IP/port, TLS ALPN, chosen server certificate, and relevant CDN/proxy logs.

### 10.4. What Does "Restarting the App Fixed It" Actually Prove?

A restart closes sockets, clears runtime DNS caches, triggers fresh handshakes, picks new endpoints, and may reschedule the instance/node. That changes **multiple variables at once**; errors stopping after a restart does not prove DNS TTL was the sole cause. Separate before/after using **new vs. reused sockets**, resolver answers, backend health, route/NAT, and deploy timestamps. Use an approved canary instead of restarting an entire fleet.

### 10.5. Request Convergence vs. Connection Convergence

While persistent sockets to an old IP stay healthy, request share can remain "stuck" on the old endpoint even after the DNS RRset drops it. Conversely, an old endpoint abruptly closing sockets produces transient errors while clients still hold cached IPs. Measure both **new connections per IP** and **requests per IP/backend**.

## 11. Endpoint Redistribution: DNS, LB, and Service Discovery

### 11.1. Three Common Distribution Mechanisms

| Mechanism | Decision Point | Primary Effect |
| --- | --- | --- |
| Multiple DNS A/AAAA | Resolver/client picks IP at resolve/connect | New connections may hit other IPs; existing sockets stay put |
| DNS weighted/latency/geo routing | Authoritative policy returns different RRsets per query context | Resolver caching and query volume create skew vs. request rate |
| L4/L7 load balancer | LB selects target per flow or per request depending on mode | Backend can shift while client keeps dialing the same VIP |
| Kubernetes Service/EndpointSlice | Proxy/eBPF/iptables/mesh/channels depending on dataplane | Pod IP targets change while Service DNS stays at ClusterIP |
| gRPC service discovery | Resolver/LB policy chooses subchannel/address | HTTP/2 connection pinning/health governs distribution |
| CDN/Anycast/edge | Network edge/PoP and DNS/anycast policy | Same hostname/IP can land in different physical locations |

Never call every backend shift "DNS round-robin" if the client dials a static VIP. Identify **which component owns endpoint selection** and log request-to-target at that exact layer.

### 11.2. DNS Weights Do Not Equal Percentage of HTTP Traffic

If a DNS provider gives endpoint A weight 90 and B weight 10, that ratio applies to **authoritative query-level answers** per policy, not a guarantee of a 90/10 split of HTTP requests. One recursive resolver serving 10,000 clients may cache one answer and send many requests to the same endpoint; connection pooling, source geolocation, health/canary policies, and cache timing add further skew.

### 11.3. Weighted LB vs. Weighted DNS

An LB distributes individual connections or requests according to weights (with exceptions like sticky sessions, slow start, zone affinity, backend health, and HTTP/2 streams), whereas weighted DNS sits behind resolver caching/aggregation before clients even connect. When measuring true canary exposure, take **server-side request shares** tagged by version/endpoint rather than using DNS query counts as a proxy.

### 11.4. Removing Endpoints and Scaling Down

Marking a target unhealthy or removing it from DNS does not safely terminate active connections. Account for LB/proxy draining and connection termination semantics, app SIGTERM readiness, Kubernetes preStop/termination grace periods, client retries, and long-lived streams. Never delete an old endpoint the moment authoritative DNS updates if resolver caches and live sockets still depend on it.

### 11.5. DNS Failover Does Not Automatically Fix Backend-Layer Errors

When DNS health checks pull an unreachable IP, clients can still hold cached IPs or reuse open sockets. Conversely, if a VIP routes to an unhealthy backend whose health check misses the failing business path, public DNS can look completely accurate while users see HTTP 503. Check root cause at the **exact distribution layer**.

## 12. Error Rates and Endpoint Selection: Statistical Measurement

### 12.1. Two-Endpoint Mixture Model

Suppose endpoint A is healthy with a 0.2% failure rate, endpoint B fails at 80%, and in reality 12% of requests reach B (measured at the backend):

\[
P(\text{fail}) \approx 0.88 \times 0.002 + 0.12 \times 0.80
  = 0.09776 \approx 9.8\%.
\]

This is a weighted average assuming each group's rate is stable in that window; it does not mean requests are independent. Use **actual request share**, never substituting a 12% DNS weight when caching skews traffic.

### 12.2. Why Can Intermittent Failures Hit Only Certain Clients?

- One cohort of users queries recursive resolver R1 (old IP); another queries R2 (new IP).
- Certain Java processes hold pinned gRPC channels to the failing backend.
- One Availability Zone/PoP has differing routing/NAT/TLS behavior.
- Weighted DNS/canary sends only a slice of new connections to buggy v2.
- Session affinity pins a user to a bad backend.
- IPv6-capable clients pick AAAA toward an endpoint with broken firewall/routing; IPv4-only clients are unaffected.
- Negative `NXDOMAIN` caching affects only clients that queried the new name too early.

A "10% global error rate" does not mean every user fails 1 in 10 requests; it may mean **10% of users fail 100%**. Measure **per-client/per-resolver/per-endpoint rates** so two distinct distributions are not merged.

### 12.3. Denominator Discipline

~~~text
Window: 09:00–09:10 UTC
Backend A: 36,000 requests, 72 failures   -> 0.2%
Backend B: 4,000 requests, 3,200 failures  -> 80%
Total:     40,000 requests, 3,272 failures -> 8.18%
~~~

Always state whether requests/flows are counted before or after retries. Measuring user-facing failures post-retry can show lower error rates than backend attempt error rates; raising retries can push backend QPS above original user demand. Separate user requests, network attempts, and selected targets to avoid double-counting.

### 12.4. Confidence and Sample Size

A 1% canary over 100 requests expects only ~1 request to B; a couple of successes cannot prove B is healthy. Even a 90/10 split fluctuates randomly over short windows and skews under sticky caches. Use adequate sample sizes, confidence intervals/stratification, and do not declare DNS weighting "broken" just because 100 requests split 85/15.

### 12.5. Choosing the Right Observation Unit

- DNS query-level: what authoritative policy answered.
- Resolver-level: what each cache returned.
- Connection-level: which remote IP was dialed, how many TCP/TLS sessions opened.
- Request-level: how many HTTP/gRPC calls each backend/version processed.
- User-level: which users fail persistently, which sessions are pinned.
- Business-level: transaction success rate after retries.

Never replace these dimensions with a single dimensionless "DNS errors total" chart.

## 13. Endpoint Health, Readiness, Draining, and Rolling Changes

### 13.1. An Open Port Does Not Guarantee Business Readiness

An L4/TCP health check can pass while `POST /checkout` fails due to a database dependency or uninitialized app state. DNS failover or LB health policies can misreport an endpoint as "healthy." When errors follow a rollout, compare **health-check path/method/Host/auth/dependencies** against real traffic rather than looking only at routes and TTLs.

### 13.2. During a 90/10 Shift to v2

~~~text
09:00  Weighted DNS: v1 100%, v2 0%
09:10  Change policy to v1 90%, v2 10%
09:10  Resolver R1 cached answer v1 until 09:12
09:11  Resolver R2 selects v2, many clients behind R2 reuse it
09:12  R1 refresh; new connections may choose v2
09:15  v2 error rate rises on certain API path
09:20  Policy restored v1 100%
09:30  Some pooled sockets still point to v2, or stale cached answers remain
~~~

Timestamps are illustrative. Rolling back DNS policy **does not immediately pull all traffic off v2** because caches and long-lived sockets remain. Monitor actual backend version traffic before declaring rollback complete.

### 13.3. Safe Draining Requires Multi-Layer Coordination

- Stop admitting **new requests/new connections** to the endpoint at the LB/discovery layer.
- Allow enough time for in-flight requests/streams to finish where feasible.
- Bounded client retries for safe/idempotent requests.
- Health/readiness and target deregistration reflecting real business readiness.
- Client DNS caching and connection lifetimes factored into the schedule.
- Rollback ready if the new endpoint is unhealthy, without killing the old path before clients migrate.

### 13.4. Low DNS TTL Does Not Replace LB Draining

An old endpoint removed from authoritative DNS may still hold active gRPC streams requiring graceful per-stream draining; forcibly closing sockets fails in-flight requests immediately. Conversely, keeping an old endpoint forever causes unmanaged residual traffic. Choose deadlines/drain windows from **measured connection ages, cache behavior, and business SLOs**, not TTL alone.

### 13.5. Health Transitions Have Lag and Flapping

LB health thresholds, probe intervals, readiness propagation, DNS failover decisions, and client caching create cumulative lag. When an endpoint flaps healthy/unhealthy, weighted selection shifts continually while different resolvers/connections see different states. Correlate **health transition logs** with DNS answers/remote IPs and request IDs in UTC; avoid rapid back-to-back reconfigurations that obscure observation.

## 14. Timeline: Planned Changes, Cache Windows, and Rollback

### 14.1. Preparing Before a Planned Change

For an A→B migration with an existing 3600s TTL, operations typically lowers TTL **before the change**, verifies authoritative/recursive remaining TTLs have decayed, and then swaps records. Sample timeline:

~~~text
T-2h:  Reduce old RRset TTL (and relevant CNAME TTL) with approval
T-1h:  Observe recursors refreshing with new TTL
T0:    Switch/weight answers toward B
T+5m:  Measure requests actually reaching B, errors by endpoint
T+10m: If failures exceed stop criteria, restore DNS weights
T+...: Keep A/B safe during observed cache + connection drain window
~~~

No single `T-1h` fits every system: account for the **largest active old TTL**, cache overrides, resolver lag, and actual connection lifetimes. DNS convergence never flips all clients at the exact same instant.

### 14.2. Emergency Mitigation Differs from Planned Migration

When B causes severe failures, you do not have to wait for TTL expiry before reducing DNS weight or deregistering the target. However, know **which component actually picks backends**: an LB/VIP can pull a target for new connections faster than authoritative DNS, while existing pooled TCP/gRPC streams persist. Execute per owner-approved stop criteria while keeping the old path safe during draining.

### 14.3. Reading Graphs After Rollback

After rollback, DNS query share to B typically drops first; new TCP connections to B drop next; requests to B taper off slower due to keep-alive and gRPC streams. Some recursive resolvers still hold cached B answers. Do not declare rollback failed simply because residual drain traffic hits B—yet if B is actively destructive, apply target-level mitigation instead of waiting out caches.

### 14.4. Logging Each Configuration Version

| UTC | Authoritative RRset | Recursive R1/R2 | New connections | Requests A/B | Error |
| --- | --- | --- | --- | --- | --- |
| 09:00 | A TTL300 | R1=A, R2=A | A | A 100% | 0.2% |
| 09:05 | A/B weighted | R1=A, R2=B | A/B | B 15% | 12% |
| 09:10 | A/B weighted | Varying TTLs | mixed | B 25% | 20% |
| 09:15 | A only | B still cached | mixed | B 8% | 6% |
| 09:25 | A only | mostly A | mostly A | B 1% | 1% |

Hypothetical example. Measure with **consistent time buckets, attempt counting rules, and source cohorts**; DNS query ratios do not necessarily match HTTP request shares.

## 15. Dual-Stack, Happy Eyeballs, and IPv6 "Failing Only on Some Hosts"

### 15.1. Simultaneous A and AAAA

~~~text
api.example.com A     192.0.2.20
api.example.com AAAA  2001:db8::20

Client IPv4-only:
  TCP -> 192.0.2.20:443 -> HTTP 200

Client dual-stack:
  Try/choose 2001:db8::20:443 -> timeout due to IPv6 route/ACL
  May fall back to IPv4, depending on implementation and timers
~~~

Some runtimes/browsers use Happy Eyeballs to race families and pick a working socket, though fallback timers vary. Failures appearing only on dual-stack clients do not prove TTL is wrong: IPv6 routing, NSGs/NACLs, TLS, or backends may be out of sync with IPv4.

### 15.2. Testing IP Families Separately from the Real Source

~~~bash
# Run only against hostnames and endpoints you are authorized to test.
dig api.example.com A
dig api.example.com AAAA

curl -4 --retry 0 --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'IPv4 remote=%{remote_ip} code=%{http_code} connect=%{time_connect}s\n' \
  https://api.example.com/health

curl -6 --retry 0 --connect-timeout 3 --max-time 10 \
  -sS -o /dev/null \
  -w 'IPv6 remote=%{remote_ip} code=%{http_code} connect=%{time_connect}s\n' \
  https://api.example.com/health
~~~

If no IPv6 address/route is assigned, `curl -6` failing does not mean the authoritative AAAA record is wrong. Check architecture and dual-stack expectations. On IPv6, ICMPv6 Packet Too Big drives PMTUD; blocking all ICMPv6 can stall large payloads even when TCP connect passes.

### 15.3. New Address Correct, TLS Misconfigured

DNS returns IP B and TCP connect to B passes, yet TLS fails with certificate mismatch, wrong SNI, or ALPN mismatch. That is a TLS/virtual-host/endpoint B error, **not** DNS propagation. Only clients/resolvers selecting B hit the error, producing an intermittent pattern. Keep hostname/Host/SNI intact when pinning IPs to isolate this cleanly.

## 16. Measuring Authoritative and Recursive DNS with `dig`

### 16.1. Reading Answers and Remaining TTL

~~~bash
# Documentation names; replace with names in an authorized zone.
dig api.example.com A +noall +answer +ttlid
dig api.example.com AAAA +noall +answer +ttlid
dig api.example.com CNAME +noall +answer +ttlid

# Query specific resolvers (example addresses are placeholders).
dig @192.0.2.53 api.example.com A +noall +answer +ttlid
dig @192.0.2.54 api.example.com A +noall +answer +ttlid

# View response status, authority, and DNS timing.
dig @192.0.2.53 api.example.com A
~~~

`192.0.2.53`/`192.0.2.54` are documentation addresses, **not** live resolvers. Do not run tight query loops against public nameservers; DNS providers and recursors may rate-limit.

### 16.2. Querying Individual Authoritative NS When Authorized

~~~bash
# Only when ns1 is truly authoritative for the zone and you have test permission.
dig @ns1.example.com api.example.com A +norecurse +noall +answer +ttlid
dig @ns1.example.com api.example.com AAAA +norecurse +noall +answer +ttlid
~~~

If authoritative nameservers disagree after a change, check config replication, version, zone serial, health/geo policies, and timestamps before blaming client caches. Directly querying one NS also may not reproduce another resolver's geo/ECS policy.

### 16.3. Observing Remaining TTL on a Recursive Resolver

~~~text
R1 query at 09:00:
api.example.com. 55 IN A 192.0.2.10

Same R1 15 seconds later:
api.example.com. 40 IN A 192.0.2.10

After refresh:
api.example.com. 60 IN A 192.0.2.20
~~~

Decreasing from 55 to 40 fits cached remaining TTL, though it does not fully reveal prefetch, serve-stale, minimum TTL clamping, or anycast resolver instances. Log resolver IP/identity and timestamp alongside every DNS result, and never quote one tool's TTL as Java's internal cache TTL.

### 16.4. Separating Negative DNS Responses

~~~bash
dig @192.0.2.53 new-api.example.com A
dig @192.0.2.53 new-api.example.com AAAA
~~~

Read `status: NXDOMAIN`, `NOERROR` with empty answer / SOA authority, `SERVFAIL`, `REFUSED`, and timeout separately. `NXDOMAIN`/NODATA may be negatively cached under negative-caching semantics rather than any missing A-record TTL; `SERVFAIL` can stem from DNSSEC or unreachable authoritative servers, not non-existence.

### 16.5. Limitations of `dig`

`dig` queries DNS directly and bypasses `/etc/hosts` and the NSS name-service path. Browser DoH, custom Netty resolvers, JVM/app caches, and proxy DNS can all behave differently. Hence `dig` returning the new IP **does not rule out** the app still using the old IP.

## 17. OS Resolvers, Windows, and Container Runtimes

### 17.1. Linux Name-Service Path

~~~bash
# Lookup path closer to applications using NSS.
getent ahosts api.example.com

# If systemd-resolved is present:
resolvectl status
resolvectl query api.example.com

# Inspect the current namespace's resolver config.
cat /etc/resolv.conf
cat /etc/nsswitch.conf
~~~

Do not assume `systemd-resolved`, `nscd`, or `dnsmasq` exists on every distro. `getent` can read `/etc/hosts`, DNS, and NSS plugins, differing from `dig`. None of these **necessarily inspect JVM/browser private caches**. Inside containers, `/etc/resolv.conf` often differs from the host.

### 17.2. Windows DNS Client

~~~powershell
Resolve-DnsName -Name api.example.com -Type A
Resolve-DnsName -Name api.example.com -Type AAAA
Resolve-DnsName -Name api.example.com -Type A -Server 192.0.2.53

# Inspect cache without flushing as a first step.
ipconfig /displaydns
Get-DnsClientServerAddress
Get-NetIPConfiguration
~~~

`ipconfig /flushdns` mutates cache state and can shift traffic endpoints; avoid running it casually in production. If approved for a canary client, record before/after alongside socket reuse and selected remote IPs so multiple simultaneous changes aren't misread as "fixed by cache."

### 17.3. Kubernetes Pods and Service DNS

Identify `dnsPolicy`, search domains, CoreDNS/NodeLocal DNSCache if used, actual Pod namespace, resolver, and Service type. External FQDNs travel via CoreDNS forwarders; `service.namespace.svc` pointing to a ClusterIP **can keep the exact same ClusterIP while EndpointSlices swap PodIPs**. Never blame public DNS changes for Pod rescheduling behind a ClusterIP.

~~~bash
# Use only on authorized namespaces/pods; resource names are placeholders.
kubectl -n LAB_NAMESPACE get pod CLIENT_POD -o wide
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- cat /etc/resolv.conf
kubectl -n LAB_NAMESPACE exec CLIENT_POD -- getent ahosts api.example.com
~~~

If the container lacks `getent` or `exec` is restricted, use valid instrumentation/measurement points; if a debug Pod has a different resolver or policy identity, document that rather than treating it as the same client.

### 17.4. Browsers, VPNs, and DNS-over-HTTPS

Browsers may maintain private caches and DoH independent of system resolvers, while VPNs/PAC files apply split DNS and HTTP proxies. When failures occur only in browsers, log browser profile, network/VPN state, selected resolver path, and actual remote IP from developer tools/network logs; terminal `dig` does not represent browsers.

## 18. Pinning Endpoints with cURL to Separate DNS from TCP/TLS/HTTP

### 18.1. `--resolve` Preserves Hostname

~~~bash
# Use actual IPs/hostnames of an authorized test environment.
curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:192.0.2.10 \
  -sS -o /dev/null \
  -w 'old remote=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health

curl --retry 0 --connect-timeout 3 --max-time 15 \
  --resolve api.example.com:443:192.0.2.20 \
  -sS -o /dev/null \
  -w 'new remote=%{remote_ip} http=%{http_code} total=%{time_total}s\n' \
  https://api.example.com/health
~~~

`--resolve` maps `hostname:port` to an IP inside cURL's internal cache for that call while keeping the URL hostname intact for HTTP `Host`, TLS SNI, and certificate verification. Never use `-k`/`--insecure` to make a broken TLS endpoint look healthy. Choose an authorized read-only GET/health endpoint and limit rate.

### 18.2. IP Literals Are a Different HTTPS Test

~~~text
Error-prone:
  curl https://192.0.2.20/health

Keeps Host/SNI intact:
  curl --resolve api.example.com:443:192.0.2.20 \
    https://api.example.com/health
~~~

Calling an IP literal can fail certificate hostname checks or virtual-host routing, making endpoint B look unreachable over the network. Behind reverse proxies/CDNs, Host/SNI can also select a different upstream.

### 18.3. `--connect-to` and Proxy Exceptions

`curl --connect-to api.example.com:443:192.0.2.20:443 https://api.example.com/health` overrides the TCP connect target while preserving URL/Host/SNI per cURL semantics. However, if `HTTPS_PROXY` or a service mesh is active, the client dials the proxy first and the proxy resolves the origin; `--resolve`/`--connect-to` may not pin the leg you think. Inspect verbose output, actual socket peer, `CONNECT` tunnel, and proxy config.

### 18.4. New Connections vs. Pooled Reuse

Separate cURL invocations typically open new TCP/TLS connections, whereas Java HTTP/2/gRPC keeps sockets open for minutes. "10 cURLs to B passed" does not prove old Java sockets drained. Check app **new vs. reused** connection telemetry, pool age, and backend request distribution.

### 18.5. Breaking Down DNS/TCP/TLS/HTTP Timings

~~~bash
curl --retry 0 --connect-timeout 3 --max-time 15 \
  -sS -o /dev/null \
  -w 'ip=%{remote_ip} dns=%{time_namelookup}s tcp=%{time_connect}s tls=%{time_appconnect}s first=%{time_starttransfer}s total=%{time_total}s status=%{http_code}\n' \
  https://api.example.com/health
~~~

cURL timing fields are typically **cumulative timestamps**, so never sum them directly. `status=000` requires reading exit code/stderr to separate DNS, connect, TLS, read, and timeouts. When a proxy is present, milestones reflect legs handled by cURL, not the full proxy→origin leg.

## 19. Packet Capture: DNS Queries and TCP Requests Do Not Always Co-Occur

### 19.1. Capturing the Actual Endpoint's TCP Flow

~~~bash
# Only in a lab or production with capture approval.
sudo tcpdump -ni any 'host 192.0.2.20 and tcp port 443'
~~~

Inspect SYN/SYN-ACK/ACK, FIN/RST, retransmissions, 5-tuple, and connection age. If TCP was established **before the DNS change** and reused, you may see no DNS query or new SYN when HTTP requests fail. That proves the flow kept using an old socket from that vantage—**it does not automatically prove runtime DNS caching is wrong**.

### 19.2. Capturing DNS Requires Knowing the Real Resolver

~~~bash
# BPF filter for traditional UDP/TCP port 53 DNS.
sudo tcpdump -ni any 'port 53'
~~~

Seeing no port 53 packets **does not** prove the client didn't resolve names: it could use a local/JVM cache, DNS-over-TLS (port 853), DNS-over-HTTPS (port 443), or proxy-side resolution. DoH/DoT encrypt DNS payloads, so external PCAPs cannot show QNAME/answers. Use resolver telemetry and app logs where permitted.

### 19.3. Wireshark Display Filters

~~~text
dns.qry.name == "api.example.com"
dns.flags.response == 1
dns.resp.ttl
tcp.flags.syn == 1
tcp.flags.reset == 1
tcp.analysis.retransmission
ip.addr == 192.0.2.20 && tcp.port == 443
~~~

These are **display filters**, not `tcpdump` BPF capture filters. Missing packets can also result from wrong interface, too-short window, capture drops, tunnels/sidecars, offloads, or encrypted resolvers. Never infer "zero traffic" without confirming capture coverage.

### 19.4. Packet Path and Return Path

Client PCAP showing outbound SYNs without SYN-ACKs can stem from either forward path **or return path** issues. Check captures/logs at the destination, LB/NAT, or firewall to see if IP B received the SYN or sent RST/FIN/TLS alerts. A TLS alert after TCP handshake points to SNI/cert/ALPN/backend rather than TTL.

## 20. Logs and Metrics: Building a Timeline by Actual Endpoint

### 20.1. Always Log "Who Selected Whom"

To investigate DNS migrations or weighted rollouts, produce sanitized per-request/connection records:

| Field | Example | Purpose |
| --- | --- | --- |
| UTC/request ID | 2026-12-08T09:10Z, req-001 | Joins across log systems |
| Client instance/Pod | api-worker-7 | Groups cache/socket cohorts |
| Resolver/lookup source | R1 / JVM / proxy | Identifies IP selection layer |
| DNS result/TTL | A=192.0.2.20, remaining TTL 40s | Answer at lookup time |
| Selected destination IP/family | 192.0.2.20 / IPv4 | Error breakdown by IP |
| TCP peer/port | 192.0.2.20:443 | Actual remote socket |
| Connection age/reuse | age 600s, reused | Separates fresh DNS vs. old socket |
| SNI/Host/ALPN | api.example.com, h2 | TLS/virtual-host errors |
| LB selected backend/version | backend-b/v2 | Actual request share |
| Phase/error | connect timeout, TLS alert, HTTP 503 | Failure layer |
| Retry attempt/outcome | attempt 1/2 | Prevents double-counting attempts |
| Source region/AZ/namespace | zone-b, prod | Geo/zone/identity differences |

Not every library exposes every field. Never fabricate `connection age` if uninstrumented; record `unknown` and note the limit, or add client event hooks/JFR/connection manager logs in a canary.

### 20.2. Never Log Secrets or PII

DNS names, remote IPs, and TLS SNIs can be sensitive internal metadata; request headers/Cookies/Authorization, raw URLs with tokens, and per-user DNS logs can contain PII. Never place raw request IDs, source ports, emails, or user IDs into high-cardinality metric labels. Use sanitized trace IDs in logs, hashed identifiers when needed, and enforce retention/access policies.

### 20.3. Measure in Small Buckets with Sample Counts

- Failure rate **per remote IP**, per backend version, per resolver, region/AZ, and address family.
- Queries per resolver, positive/negative hit rates, `SERVFAIL`/`NXDOMAIN`, and remaining TTL if available.
- New TCP connections vs. reused connections, socket age, resets, and errors by TCP/TLS/HTTP phase.
- LB health transitions, target deregistration/drain state, retries, and selected backends.
- User-facing error rate separately from **attempt-level** error rate when retries occur.
- Aligned on the same UTC timeline as change events and route/firewall/endpoint deployments.

If endpoint B gets 0 requests in a window, "B error rate 0%" means **no samples**, not proof B is healthy. When DNS caches refresh minute-by-minute, overly wide buckets mask endpoint shifts while tiny buckets add noise; track both 1m and 5–15m views with counts.

### 20.4. Never Mix Event Timestamps with Ingestion Timestamps

Cloud DNS/LB/flow logs can take minutes to reach storage. A record ingested at 09:20 may describe a 09:05 request. Join on **event UTC** and config change audits, record clock skew, and never infer "failures happened after rollback" from log arrival time.

### 20.5. Example Conclusion: IP B Is a Strong Explanatory Factor

~~~text
Window 09:00–09:15 UTC, same client service + HTTP GET /health:
  Remote 192.0.2.10: 18,000 requests; 36 errors (0.2%)
  Remote 192.0.2.20:  2,000 requests; 1,600 errors (80%)

DNS weighted policy switched at 08:58.
Request ID correlation: errors observed on B, not A.
Selected-IP measured at client; B receives failing requests.
~~~

Strong evidence that failures **cluster on endpoint B**, though B's specific root cause still needs backend logs, TLS, route, or firewall checks. Do not just tweak TTL when B itself is broken; TTL/weights govern exposure, not why B fails.

## 21. Designing Controls: Change Only One Variable per Turn

### 21.1. Matrix to Run

Suppose errors follow a DNS shift from A to B. Build a 2×2 matrix across source and destination, holding URL/Host/SNI/protocol/port constant:

| Source | Forced Target via `--resolve` | Question |
| --- | --- | --- |
| Client X, resolver R1 | Old IP A | Is the old endpoint still healthy? |
| Client X, resolver R1 | New IP B | Does the new endpoint fail independently of DNS cache? |
| Client Y, resolver R2 | Old IP A | Are there source/route/geo policy differences? |
| Client Y, resolver R2 | New IP B | Does B fail for all sources or only a subset? |

Next test **without pinning IPs** from those same clients, recording actual DNS answers and selected remote IPs. If pinned IP B fails from both X and Y while A passes, errors follow B; if B fails only from Y, check Y's route/firewall/NAT/IPv6/PoP before blaming B globally.

### 21.2. Keep Protocol/Host and Workload Consistent

An HTTPS GET with proper Host/SNI **is not equivalent** to a raw TCP connect to an IP literal or a ping. `/health` does not match `/api/orders` when auth, dependencies, or payload sizes differ. Test a safe representative read-only endpoint with client-like timeouts; never send side-effecting production POSTs just to reproduce.

### 21.3. Enough Repetitions to Observe Safely

With a 1% intermittent failure on IP B, 3 requests cannot prove B is healthy. Yet never blast 10,000 RPS at production for "statistical power." Use existing logs for per-endpoint counts; if active probing is needed, cap attempts, rate, and concurrency with stop criteria. Report confidence intervals/bounds honestly instead of extrapolating from a few passes.

### 21.4. Measure Both Caches and Sockets

Two test modes:
1. **New connection:** every attempt opens a fresh TCP connection, resolving via a specified resolver or pinned IP. Log connect/TLS/status.
2. **Pooled connection:** use the same client type as the app, holding sockets across idle intervals; record actual remote IP, reuse, connection age, and request outcome.

If new connections to B succeed while old pooled connections to A fail, the root cause may be premature draining/shutdown of A; merely "increasing DNS lookups" won't necessarily solve it.

### 21.5. Isolate One Factor at a Time

Factors to hold constant or stratify: source client/zone, resolver, DNS record type (A/AAAA), target IP, Host/SNI, protocol (h1/h2/gRPC), method/path/payload, timeout, connection reuse, auth identity, and backend version. Changing DNS resolver, client process, source zone, and endpoint IP simultaneously makes attribution impossible.

## 22. Safe Lab: Low DNS TTL, Two HTTP Endpoints, and Connection Reuse

### 22.1. Prerequisites

Use a **test zone** owned by the learner, a lab resolver with observable cache metrics, two authorized HTTP/TLS endpoints A/B, and an HTTP client with connection logging. Never alter public production DNS, route real users, or run heavy load tests. Commands below are operational guides; substitute your own valid lab hostnames, IPs, and TLS certificates.

~~~text
lab-api.example.com
  A = 192.0.2.10 (endpoint A, HTTP /health => body version=A)
  B = 192.0.2.20 (endpoint B, HTTP /health => body version=B)
  test TTL = 30s (configuration choice in lab)

Resolvers:
  R1 and R2, with cache counters/TTL logs
Client:
  C1 (fresh cURL), C2 (persistent HTTP client)
~~~

Documentation addresses are **not live test endpoints**. In a real lab, use internal test ranges assigned by your organization or an isolated local network.

### 22.2. Phase 1 — Baseline

- Configure A only; record authoritative TTL and remaining TTL on R1/R2.
- From C1 run cURL to the hostname, logging remote IP, TLS, HTTP 200, and body `version=A`.
- From C2 open a persistent HTTP keep-alive/gRPC channel to A, logging socket remote IP, session age, and requests served.
- Confirm A's health check, UTC clock sync, and complete endpoint logs.

### 22.3. Phase 2 — Switch A to B

- Update the RRset from A→B per lab change process, logging the exact change timestamp.
- Every 10–30 seconds, check authoritative DNS, R1/R2 cache TTL, C1's new connection peer, and C2's existing connection peer.
- **Do not flush caches** during this phase; the goal is to observe natural convergence.
- Compare HTTP body version, request ID, and backend received counts.

One possible expected outcome **(not mandatory in every stack)**:

~~~text
09:00 Authoritative A=192.0.2.20, TTL=30
09:00 R1 cache still A=192.0.2.10, remaining 18s
09:01 R1 refresh to B
09:01 C1 new TCP connects B, HTTP body version=B
09:01 C2 pooled socket still connects A, HTTP body version=A
09:02 C2 old socket drains, new TCP connects B, HTTP body version=B
~~~

Key lesson: TTL and connection lifetime are two separate clocks. If C2 has a short `maxAge`, it shifts earlier; if A closes proactively, you may observe RST/EOF and retries instead of a graceful transition.

### 22.4. Phase 3 — 90/10 Weighted Split and Failing Endpoint

In the **lab**, configure weighted policy on the DNS provider if supported, or weighted LB targets transparently without conflating the two mechanisms. Make endpoint B intentionally return HTTP 503 on lab path `/test-readonly`, with zero external impact.

For every request log: authoritative/recursive answer if a lookup ran, client selected IP, connection reused/new, backend version, and response status. Compute actual **request share** A/B and failure rate per endpoint. Compare against configured weights, documenting causes of skew: resolver caching, connection reuse, LB affinity, and sample size.

### 22.5. Phase 4 — Rollback and Draining

Restore DNS weights to A-only or remove backend B at the LB **at whichever layer is distributing traffic**. Keep watching requests to B until caches/sockets expire or the drain window closes. If B still receives traffic, check whether it stems from stale DNS answers or long-lived sockets. Never kill B while in-flight requests remain if graceful handling is required.

### 22.6. Lab Pass Criteria

Learners must demonstrate:
- Authoritative vs. recursive TTL timeline, tracking **remaining TTL**.
- OS/runtime DNS answers do not automatically equal the peer IP of pooled sockets.
- DNS answer ratios, new TCP connection ratios, and HTTP request ratios are **three distinct distributions**.
- B's HTTP 503s cannot be "fixed" by raising TTL if B has an application error.
- Rollback is complete only when actual request paths and business SLOs recover per criteria—not merely when authoritative DNS shows A-only.
- Explicit test limitations, no unauthorized flushes/restarts, no load overruns, and no sensitive captures.

## 23. 12-Step Evidence-Backed Investigation Workflow

1. **Lock symptom and UTC window:** DNS error, connect timeout, TLS alert, HTTP 502/503, or gRPC error; percentages, regions/clients, deploy/change times, and intermittency frequency.
2. **Lock FQDN and real client path:** app process/Pod, resolver, proxy/mesh, URL/method/path, Host/SNI, protocol (h1/h2/gRPC), selected IPv4/IPv6.
3. **Inspect authoritative DNS RRset:** A/AAAA/CNAME, TTL, health/routing/weighted policies, and config revisions across relevant authoritative NSs.
4. **Inspect recursive/OS/runtime answers:** query the exact resolvers R1/R2 and app lookup behavior, remaining TTL/negative cache/serve-stale; never substitute an admin's public `dig`.
5. **Capture remote socket IP and age:** new vs. reused, connection pool, client route, TCP peer, gRPC subchannel, proxy legs; mandatory to identify the real endpoint.
6. **Inspect backend distribution:** LB/upstream logs, selected target/version, health readiness/draining, session affinity, retries, and request IDs; separate DNS selection from LB selection.
7. **Measure failures per endpoint:** error rates with request denominators by client/resolver/region/IP family/time bucket; distinguish 10% of users failing 100% vs. all users failing 10%.
8. **Isolate the failing layer:** DNS rcode/latency, TCP SYN/SYN-ACK/RST, TLS SNI/cert/ALPN, HTTP status/body, backend app/dependency; never call every 503 a DNS timeout.
9. **Run narrow controls:** pinned old/new IP with same Host/SNI, new vs. pooled sockets, A vs. AAAA, R1 vs. R2, same source/zone; keep concurrency/rate low.
10. **Build unified timeline:** authoritative change, resolver cache expiry, JVM cache, LB target health, endpoint deregistration, socket drain, flow logs/event time.
11. **Pick the smallest change with an owner:** fix endpoint B/health, pull bad target, roll back weights, protect old endpoint, adjust TTL/cache/lifetime if evidenced; use canary/stop/rollback.
12. **Validate post-change:** DNS/connection/backend distributions converge as intended, business success, p95/error rates, positive/negative controls, no query storm/retry storm, no dropped in-flight sessions.

### 23.1. Decision Flow

~~~mermaid
flowchart TD
  A["Is selected remote IP known?"] -->|No| B["Application/PCAP/proxy logs"]
  A -->|Yes| C{"Do errors cluster by IP?"}
  C -->|Yes| D["Probe old/new IP with same Host/SNI"]
  D --> E["Check TCP/TLS/HTTP/backend health per IP"]
  C -->|No| F["Compare resolver/client/region/time/protocol"]
  B --> G["Compare authoritative, recursive, OS/JVM caches"]
  E --> H{"App still using old IP?"}
  H -->|Yes| I["TTL/connection reuse/draining evidence"]
  H -->|No| J["Backend/route/TLS and request layer"]
  F --> J
  G --> I
  I --> K["Narrow fix, canary + post-change check"]
  J --> K
~~~

This flowchart is not an automated remediation sequence. Promote a hypothesis to root cause only when matched evidence confirms it. An app continuing to use an old IP may be **correct connection reuse by design**, whereas shutting down the old endpoint too early was the direct failure trigger.

## 24. Symptom Matrix and Discriminating Checks

| Symptom | Top Hypothesis | Discriminating Evidence |
| --- | --- | --- |
| Minutes after A swap, a cohort still hits old IP | Recursive/JVM cache or pooled sockets | Remaining TTL, app lookup, remote socket IP/age |
| `dig` returns B yet app calls A | Runtime cache, socket reuse, proxy resolution | JVM DNS config, connection pool, proxy upstream logs |
| 10% requests 503 after 90/10 canary | B business bug or bad LB health check | Request share and errors by backend, health/logs |
| DNS queries 90/10 yet HTTP traffic 70/30 | Resolver aggregation, keepalive, affinity | New TCP rate, client/resolver grouping, backend request counts |
| Old IP dropped from DNS yet still receives requests | Pooled connections, stale cache, late clients | Socket age, cache TTL, access logs, drain state |
| Same hostname, R1 and R2 return different answers | Cached answer, geo/ECS policy, split-horizon | Query each resolver, remaining TTL, source network |
| Only dual-stack users are slow | AAAA/IPv6 route/TLS path | `curl -4/-6`, selected peer, SYN/TLS |
| New name added yet `NXDOMAIN` persists | Negative cache | SOA/negative TTL, rcode, recursive cache |
| Intermittent DNS `SERVFAIL` | Resolver/upstream DNSSEC/authoritative reachability | Rcode per resolver, TCP/UDP 53, DNSSEC errors |
| Browser fails, CLI succeeds | DoH/proxy/browser cache/H3 | Browser DNS/network logs, actual socket/IP/protocol |
| First request after idle fails, retry passes | Stale TCP connection/LB/NAT timeout | FIN/RST, socket age, new vs. reused |
| gRPC requests still hit old endpoint after rollback | HTTP/2 channel/subchannel pinning | gRPC LB policy/connection IDs, backend logs |
| Endpoint B TCP passes yet TLS fails | SNI/cert/ALPN/virtual host | `curl --resolve` with TLS verification, cert logs |
| Endpoint B HTTP 503, A 200 | Backend readiness/dependency | Exact Host/path, request IDs, target health |
| Failures in one zone/PoP only | Geo DNS, regional path, different endpoint/ACL | Resolver/source/PoP mapping, route/flow logs |
| Same VIP, backends shift | LB/Service discovery, not public DNS | Target selection, EndpointSlice/health logs |
| New TCP B passes, pooled A fails | Old target/drain mismatch | Socket age, A readiness/FIN/RST |
| Traffic shift takes longer than TTL | Existing sockets/cache overrides | Connection/request distribution timeline |
| Flapping distribution | Health thresholds or endpoint flapping | Health transitions, RRset changes, and request logs |
| Errors rise under load, not at TTL boundaries | Capacity/connection saturation | Pool/NAT/LB metrics, retries, backend CPU |

Use this table to guide tests, never to jump to conclusions from surface patterns alone. Multiple issues can co-occur (e.g., a resolver selects B and B has a misconfigured IPv6 firewall).

## 25. Scenario A — Lowering TTL at Swap Time Does Not Clear Old Caches

**Hypothetical context:** `api.example.com` initially points to IP A `192.0.2.10` with TTL 3600s. At 09:00, operations simultaneously changes A to B `192.0.2.20` and lowers TTL to 60s. Ten minutes later, 15% of users still connect to A; A is already being shut down, causing connection refused.

**Simulated evidence:**

~~~text
08:55 UTC  Recursive R1 cache A=192.0.2.10, TTL remaining ~3300s
09:00 UTC  Authoritative changes A=192.0.2.20 TTL60
09:01 UTC  Direct authoritative query returns B TTL60
09:05 UTC  Recursive R1 still returns A with remaining TTL >3000s
09:05 UTC  Recursive R2 (cache miss) returns B TTL60
09:10 UTC  Client behind R1 new TCP -> A; TCP refused/timeout
09:10 UTC  Client behind R2 new TCP -> B; HTTP 200
~~~

**Analysis:** authoritative DNS updated cleanly; resolver R1 is entitled to keep serving the cached old RRset until its original TTL expires. **Lowering TTL at the same instant as changing A does not retroactively shorten already-cached TTLs.** Clients with open sockets to A can keep using A even longer than cache TTL.

**Checks:** query **the exact R1/R2** for remaining TTL, inspect authoritative NS answers and timestamps, measure client selected IPs/socket ages, and confirm whether A was still listening during shutdown. Never blame vague "unpredictable Internet propagation" when explicit cache TTL evidence exists.

**Remediation:** for planned migrations, lower TTL early enough beforehand and keep A active through a reasonable cache/connection drain window. In emergencies where A is unsafe, mitigate at the LB/endpoint routing layer with owner/canary approval rather than flushing caches globally.

**Post-change check:** new connections to A drop after cache expiry, requests to A drop after draining, TCP/TLS/HTTP on B pass, no DNS `SERVFAIL`/`NXDOMAIN` storm occurs, and old endpoint shutdown drops zero transactions.

## 26. Scenario B — Java JVM and HTTP/2 Channel Keep Using Old IP

**Hypothetical context:** a long-running Java service calls `catalog.example.com`. Authoritative A changed from `192.0.2.10` to `192.0.2.20`, and recursive resolvers switched to B after 60s. Shell `dig` on the host returns B, yet application logs from one Pod show calls hitting A for 30 minutes.

~~~text
DNS tests from host at 10:05:
  authoritative -> B, TTL60
  recursive R1  -> B, TTL remaining 38

Application pod:
  JVM/custom client cached resolution at startup -> A
  gRPC/HTTP2 transport peer -> A:443
  Connection age -> 1,800s
  Requests keep arriving at A and some fail

Restart one canary client:
  new channel -> B, requests pass
~~~

**Analysis:** at least two possibilities must be separated: the runtime/custom resolver cached A, or the client resolved B yet an **HTTP/2 connection/channel to A stays open**. Host `dig` cannot distinguish these. Restarting the canary reset **both caches and sockets**, so "restart fixed it" does not isolate the cause.

**Verification:** check JVM/client resolver config and version-specific cache policy, app-level DNS lookup logs, connection peer/age, gRPC resolver policy/subchannel states, actual selected remote IPs, and pool/channel lifecycle—sampled inside the Pod, not the host.

**Remediation:** configure runtime resolver refresh/TTL properly if lookups are stale; if old connection pinning is the issue, configure safe connection max lifetime, graceful draining, and channel reconnection allowing in-flight streams to finish with idempotent `GOAWAY`/retry handling. Avoid fleet-wide restarts without evidence.

**Post-change check:** new channels select B per policy, request share to A tapers over the drain window, no `GOAWAY`-induced retry storms or dropped streams occur, and latency/error rates match business expectations.

## 27. Scenario C — Weighted DNS 90/10 Causes 10% Errors from Canary Backend B

**Hypothetical context:** deployment applies weighted DNS to shift a slice of traffic from A to version B. B passes TCP health checks, yet `/checkout` returns HTTP 503 due to a missing dependency config; only some resolvers/clients select B.

**Hypothetical 10-minute logs:**

~~~text
Configured authoritative routing policy:
  A weight=90, B weight=10

Actual request logs:
  A -> 36,000 requests, 72 failed (0.2%)
  B -> 4,000 requests, 3,200 failed (80%)
  Total 40,000 requests, 3,272 failed (8.18%)

Independent direct-IP HTTPS tests with correct Host/SNI:
  A /checkout -> 200
  B /checkout -> 503
  B /health TCP connect -> success

Backend B logs:
  missing checkout dependency, request IDs match failures
~~~

**Analysis:** the failure follows **B's business path**, not DNS resolution failure. Weighted policy simply exposed a slice of clients to B. The 10% actual request share here happens to match the weight; in reality, resolver caching and keep-alive can skew actual request share significantly away from query weights.

**Controls:** compare old/new IPs from the same client/source, same Host/SNI/auth/path, backend logs, DNS answers/TTLs, and request IDs. Audit whether health checks test real business readiness; TCP health alone is insufficient.

**Remediation:** halt/remove B from routing/target groups at the active distribution layer and fix B's dependency and readiness check before re-rolling out. On DNS rollback, account for clients caching B or holding open sockets; drain gracefully where safe.

**Post-change check:** B receives zero new transactions beyond approved canaries, user-facing error rates return to baseline, request shares match policy, and retries/timeouts/latency show no regression.

## 28. Scenario D — NXDOMAIN Negative Cache After Creating a New Name

**Hypothetical context:** a new microservice deploys before its DNS record exists. At 09:00 the app queries `new-api.example.com` and authoritative DNS returns `NXDOMAIN`. At 09:02 the DNS team creates the A record, yet some clients keep logging `UnknownHostException` until 09:07.

~~~text
09:00 R1 queries new-api.example.com A -> NXDOMAIN
09:00 R1 caches negative result under SOA/negative TTL policy
09:02 Authoritative now has A=192.0.2.20, TTL60
09:03 Direct authoritative query -> A, correct
09:03 R1 recursive query -> NXDOMAIN from negative cache
09:03 JVM process -> UnknownHostException (could cache negative separately)
09:07 R1 negative cache expires, resolves A; JVM may need own refresh
~~~

**Analysis:** distinguish **recursive negative cache** from **JVM negative cache**; both can preserve lookup failures under separate policies. Adding a positive A record does not instantly flush negative caches. Never call `UnknownHostException` a TCP timeout: the app may never have sent a SYN.

**Controls:** DNS rcode/SOA negative TTL from authoritative/recursive, DNS server identity, local Java cache policy, and attempt timestamps; check `NXDOMAIN` vs. `SERVFAIL` and A vs. AAAA separately. If resolvers still return `SERVFAIL` due to DNSSEC, that is a different hypothesis.

**Remediation:** for planned rollouts, create and verify DNS before clients start querying, testing across resolver views and negative-caching timers. During an incident, perform an approved canary refresh or wait out the measured TTL rather than flushing resolvers fleet-wide.

**Post-change check:** authoritative and target resolvers return expected A/AAAA, the Java app resolves cleanly, TCP/TLS/HTTP endpoints pass, and errors no longer cluster on one DNS client cohort.

## 29. Scenario E — Old CNAME TTL Holds Alias Even After Target A Updates

**Hypothetical context:** public domain `api.example.com` uses a CNAME to `edge-old.example.net` with TTL 900s. The DNS team wants to cut over to `edge-new.example.net`, but only lowers the A-record TTLs and swaps the CNAME at 14:00. A group of users keeps hitting `edge-old`.

~~~text
13:58 Resolver R1:
  api.example.com CNAME edge-old.example.net TTL remaining 850s
  edge-old.example.net A 192.0.2.10 TTL remaining 40s

14:00 Authoritative:
  api.example.com CNAME edge-new.example.net TTL60
  edge-new.example.net A 192.0.2.20 TTL60

14:02 Resolver R1:
  CNAME still edge-old.example.net (cache)
  A for edge-old refreshed -> 192.0.2.10

14:02 Resolver R2:
  CNAME edge-new.example.net
  A for edge-new -> 192.0.2.20
~~~

**Analysis:** lowering `edge-new`'s A TTL does not expire the old **cached CNAME** on R1. Each link has its own TTL. A recursive resolver can refresh `edge-old`'s A record while the cached CNAME still points there; diverging answers across resolvers align with their cache timelines.

**Verification:** `dig CNAME` and `dig A/AAAA` against each resolver, authoritative NS record chain, remaining TTL per RRset, actual client remote IP, and TLS SNI/Host. With provider alias/flattening, clients may not see a CNAME; check control-plane policy and effective answers rather than assuming no chain exists.

**Remediation:** for planned migrations, lower the **TTL of whichever link will change** early enough, and keep the old endpoint alive through the cache+connection drain window. In emergencies, shift traffic at the LB/target layer rather than tweaking unrelated A records.

**Post-change check:** resolver answers follow the new CNAME chain, new connections hit `edge-new`, HTTPS certs/trust validate, and `edge-old` sees only expected drain traffic.

## 30. Scenario F — AAAA Points to a Broken IPv6 Path While IPv4 Stays Healthy

**Hypothetical context:** a rollout adds an AAAA record for `api.example.com` alongside A. IPv4 backends return HTTP 200. The IPv6 endpoint is missing a route/ACL in one Availability Zone. Once AAAA is published, some dual-stack clients hit connection timeouts while IPv4-only clients stay normal.

~~~text
DNS:
  A    192.0.2.20
  AAAA 2001:db8::20

Client C1 (IPv4):
  selected remote=192.0.2.20:443 -> TCP/TLS/HTTP 200

Client C2 (dual stack):
  selected remote=2001:db8::20:443
  TCP SYN sent; no SYN-ACK in failing zone
  fallback to IPv4 may be delayed or absent in given client

Analyzer:
  IPv4 route healthy
  IPv6 route/ACL missing or return path invalid
~~~

**Analysis:** DNS returning AAAA is valid per dual-stack intent, yet the **IPv6 data path is incomplete**. When clients fail to fall back cleanly, failures become intermittent by client family. A passing `dig A` does not prove the AAAA path; likewise, an IPv4 route `0.0.0.0/0` does not create an IPv6 `::/0`.

**Verification:** `curl -4`/`curl -6` from the exact source, remote IP, IPv6 TCP SYN/SYN-ACK, cloud IPv6 routes/ACLs/security groups, listener bind `::`, TLS SNI/certificate, and ICMPv6/PMTUD. If only large payloads fail, check Packet Too Big rather than just TCP handshake.

**Remediation:** fix IPv6 routing/firewalls/listeners/PMTUD, or perform an owner-approved controlled rollback of AAAA if IPv6 is not ready; never disable IPv6 org-wide. **Post-change check:** business HTTPS meets SLOs on both IPv4 and IPv6, cache TTL/connection distribution behaves properly, and timeouts do not rise.

## 31. Scenario G — DNS Rolled Back Yet gRPC/HTTP2 Channels Still Hit Endpoint B

**Hypothetical context:** rolling out endpoint B triggers gRPC `UNAVAILABLE` on some RPCs. At 10:00 the team rolls weighted DNS back to A-only. By 10:10 both authoritative and recursive DNS return A, yet backend B still receives RPCs from several client services.

~~~text
09:45 Weighted DNS A=90%, B=10%
09:50 Client grpc-7 resolves B and opens HTTP/2 channel to B
09:55 B begins returning UNAVAILABLE on /OrderService/Create
10:00 DNS rollback A-only
10:02 New resolver lookups return A
10:10 Client grpc-7 still has established HTTP/2 transport to B
10:10 RPC attempts continue on B until channel rebalances/drains
10:12 Client channel transitions / new connection to A -> success
~~~

**Analysis:** DNS rollback does not alter the remote peer of an **established TCP/HTTP2 connection**. A gRPC client may not re-resolve immediately or may use a `pick_first`/channel policy pinning endpoint B; check exact library version and policy instead of assuming uniform gRPC behavior.

**Verification:** inspect gRPC client channel/LB policy, name-resolver events, selected subchannel/server peer, connection age, backend B request IDs, HTTP/2 `GOAWAY`/draining, keepalive, and retry behavior. If `UNAVAILABLE` comes from server B lacking the RPC method, DNS only controlled exposure, not the underlying bug.

**Remediation:** roll back or pull B at the appropriate layer, apply graceful drain/`GOAWAY`, and let clients reconnect/re-resolve safely per architecture. Require idempotency/reconciliation for side-effectful RPCs; never retry indefinitely. In emergencies, perform an approved canary channel recycle rather than restarting all clients.

**Post-change check:** B gets no RPCs beyond drain allowance, A returns valid gRPC status/payloads, zero duplicate writes occur, and client/server p95 and error rates return to SLO.

## 32. Scenario H — Geo DNS/ECS, Resolver Aggregation, and Single-Region Errors

**Hypothetical context:** a CDN/API uses Geo DNS to return nearby edges. Branch users behind corporate resolver R2 experience intermittent errors; users elsewhere behind R1 are fine. Authoritative dashboards see heavy queries from R2 and assume the whole region is stably hitting B, while real traffic shifts via proxies/anycast/PoPs.

~~~text
Resolver R1 (region X):
  api.example.com -> 192.0.2.10 (edge X)
  HTTP errors: 0.1%

Resolver R2 (corporate network, many clients):
  api.example.com -> 192.0.2.20 (edge Y)
  HTTP errors: 35%

App/edge request logs:
  selected remote IP 192.0.2.20
  client route via corporate proxy in region Y
  some requests hit edge Y backend pool with unhealthy target

Authoritative health:
  edge Y DNS policy healthy (network-level probe only)
~~~

**Analysis:** resolver location, EDNS Client Subnet (ECS), and routing policy can make DNS return a different edge per query source—**not necessarily matching the region authoritative DNS infers for the end client**. A corporate resolver caches answers for many users, so authoritative query counts do not reflect regional HTTP request counts. Moreover, errors may stem from proxy or edge backend health rather than Geo DNS itself.

**Controls:** test identical URL/Host/SNI from clients in both regions, capturing actual resolvers, ECS if used, answers, remote socket IPs, proxy `CONNECT` logs, selected edge/PoP servers, and backend health; test B via `--resolve` from the exact client and compare TCP/TLS/HTTP directly. Never treat `dig @publicresolver` as equivalent to a corporate proxy path.

**Remediation:** fix edge Y's backend/health/route or DNS routing policy based on evidence; change geo weights only after verifying path/PoP and rollback. Never broaden network access or disable CDN geo routing by guesswork. **Post-change check:** region Y errors drop under the same workload, backend versions are healthy, actual request shares align, and region X shows no regression.

## 33. Thirty Self-Check Exercises with Answers

### Exercise 1 — Recursive vs. Authoritative TTL

Authoritative returns A TTL=300; recursive R1 returns the same IP with TTL=45. Is R1 broken?

**Answer:** Not necessarily. The recursive resolver likely cached the record and is returning the **remaining TTL** of 45 seconds. Check the same resolver/time, TTL policies, and cache state before calling it broken. Some resolvers also use prefetch or serve-stale, so never judge from one number alone.

### Exercise 2 — Changing TTL and IP Simultaneously

At 09:00 you change A from old to new and lower TTL 3600→60. Resolver R1 cached old at 08:59 with TTL near 3600. Can R1 still return old at 09:10?

**Answer:** Yes. Changing TTL on authoritative DNS does not rewrite the TTL of an RRset **already sitting in cache**. For planned changes, lower TTL far enough ahead; keep the old endpoint alive during the cache/drain window.

### Exercise 3 — 60s TTL and 30-Minute TCP Connection

A Java client has held an HTTP/2 channel to the old IP since 09:00; authoritative switches to new at 09:05 with TTL60. At 09:15 RPCs still hit the old IP. Contradiction?

**Answer:** No. DNS TTL governs cached answers, not established TCP sockets switching remote endpoints. Inspect gRPC channel/subchannel/connection lifetimes and resolver refresh settings.

### Exercise 4 — DNS Answer Differs from Selected Peer

`dig` at 10:00 returns `192.0.2.20`, yet app logs show remote `192.0.2.10`. Name three possible causes.

**Answer:** Runtime/JVM cache differs from `dig`'s resolver; an existing HTTP pool/gRPC socket is being reused; or a proxy/mesh resolves/selects the origin elsewhere. Also possible `dig` queried a different resolver or the app uses a statically configured IP.

### Exercise 5 — CNAME and A TTL

`api.example.com CNAME edge-old` has TTL 900; `edge-old A` has TTL 30. You change the CNAME to `edge-new`, having lowered only A TTLs. Two minutes later R1 still routes to `edge-old`. Why?

**Answer:** The CNAME RRset has its own TTL and R1 cached the old mapping. A low A TTL does not expire a cached CNAME early.

### Exercise 6 — NXDOMAIN Negative Caching

An app queries a not-yet-created name and gets `NXDOMAIN`; 1 minute later the A record is created, yet the same client still throws `UnknownHostException`. What should you check?

**Answer:** Recursive negative cache per SOA/negative TTL and local/JVM negative cache; inspect rcode, authority SOA, resolver identity, and runtime settings. Do not call `UnknownHostException` a TCP timeout.

### Exercise 7 — NXDOMAIN vs. SERVFAIL

`dig` returns `SERVFAIL` instead of `NXDOMAIN`. Can you conclude the name doesn't exist and wait out negative TTL?

**Answer:** No. `SERVFAIL` indicates resolver/server processing failure (e.g., DNSSEC, upstream reachability, recursion); investigate resolver/authoritative paths. `NXDOMAIN` asserts non-existence per DNS response semantics.

### Exercise 8 — A and AAAA Take Different Paths

IPv4 `curl -4` returns HTTP 200, IPv6 `curl -6` times out, and DNS returns both A and AAAA. Top hypothesis?

**Answer:** IPv6 route/security/listener/PMTUD/return path or server family configuration. Never treat A passing as proof AAAA works; verify the selected IPv6 socket peer first.

### Exercise 9 — TCP Health Check Passes

Backend B accepts TCP/443 yet `GET /checkout` returns HTTP 503. Weighted DNS 90/10 causes ~10% overall errors. Is DNS the sole cause?

**Answer:** No. DNS policy sends a slice of traffic to B, while **B's business endpoint** generates the HTTP failure. Inspect health-check mismatch, dependencies/routes, and logs for the selected backend.

### Exercise 10 — Computing Combined Failure Rate

A gets 90% of requests with 0.1% errors; B gets 10% with 50% errors. Estimated overall failure rate?

**Answer:** \(0.9 \times 0.001 + 0.1 \times 0.5 = 0.0509\), or **5.09%**, assuming shares and error rates were measured in the same window. Use actual request shares, not configured DNS weights.

### Exercise 11 — DNS Weights 90/10, Actual Requests 70/30

Can you claim the DNS provider misimplemented policy from a 100-request window?

**Answer:** No. Weighted DNS governs query-level answers; recursive cache aggregation, connection reuse, session affinity, and small sample size cause skew. Measure authoritative answer shares, resolver/client IP selection, and actual backend request shares separately.

### Exercise 12 — 10% of Users Failing 100% vs. All Users Failing 10%

Two systems both show a 10% overall error rate. Are they equivalent in investigation?

**Answer:** No. A fixed resolver/region cohort failing 100% points to cohort-specific endpoint/policy selection; random 10% per-request errors suggest backend/LB distribution. Stratify by client/resolver/endpoint.

### Exercise 13 — `dig` on Host vs. Inside Pod

The host VM resolves the new IP; an app Pod still resolves the old IP. What should you compare?

**Answer:** Pod `/etc/resolv.conf`, `dnsPolicy`, CoreDNS/NodeLocal cache, Java/Netty resolver, Pod actual remote peer, and socket age. Host namespace does not equal Pod namespace.

### Exercise 14 — Browser DoH

Browsers fail while terminal `dig` always passes. Does that rule out DNS?

**Answer:** No. Browsers can use DoH, private caches, or proxy/VPN PAC rules. Check browser network logs, resolver/selected IP, and TLS/HTTP outcome.

### Exercise 15 — Querying Authoritative Directly

You run `dig @ns1.example.com api.example.com A +norecurse` and see the new IP. Have you proven all clients receive the new IP?

**Answer:** No. Recursive/OS/JVM caches can still hold old records, multiple authoritative NSs/policies can return different answers, and existing sockets stay pinned to the old IP. Check each layer and actual remote peers.

### Exercise 16 — No UDP/53 in PCAP

Client calls the API successfully yet `tcpdump port 53` shows zero DNS packets. Have you proven the client doesn't use DNS?

**Answer:** No. It could be hitting OS/runtime cache, DoH/DoT, a local resolver, proxy DNS, or have resolved before the capture began. Gather telemetry at the appropriate layer.

### Exercise 17 — `curl --resolve`

Why prefer `curl --resolve api.example.com:443:192.0.2.20 https://api.example.com/health` over `curl https://192.0.2.20/health`?

**Answer:** It keeps the URL hostname intact for HTTP `Host`, TLS SNI, and certificate verification, avoiding virtual-host/identity mismatches when pinning an IP. Never add `-k` to hide TLS errors.

### Exercise 18 — Corporate HTTPS Proxy

`curl --resolve` succeeds, yet the real client uses a proxy and still fails. Why?

**Answer:** cURL may dial the proxy/tunnel rather than the origin directly, with the proxy selecting the IP/route. Check `-v`, proxy variables, `CONNECT`, and proxy upstream logs to see which leg `--resolve` actually tested.

### Exercise 19 — IP Literal and TLS Cert

Calling `https://192.0.2.20` fails with hostname mismatch. Can you conclude endpoint B has a DNS error?

**Answer:** Not yet. Calling a literal IP changes SNI, certificate match, and `Host` compared to `api.example.com`. Test with the hostname preserved and `--resolve`, with TLS verification enabled.

### Exercise 20 — DNS Rolled Back, Old Endpoint Still Gets Requests

After rolling DNS back to A-only, B still receives 5% of requests for 10 minutes. Did rollback fail?

**Answer:** Not necessarily. Cached B answers and pooled HTTP/2/gRPC sockets to B can persist. Check remaining TTL, socket age, new connection rate, LB target draining, and request share over time. If B is dangerous, mitigate directly at B's layer.

### Exercise 21 — Source Port and Connection Reuse

50 HTTP requests from a client share the exact same TCP 5-tuple to the old IP even after DNS updated. What does this suggest?

**Answer:** A persistent HTTP or multiplexed HTTP/2 connection is being reused; no new TCP connect occurred to pick up the new DNS answer. Check protocol/connection lifetimes and draining instead of just editing TTL.

### Exercise 22 — gRPC `pick_first`

A gRPC client picks one backend at channel startup and keeps sending RPCs there even after DNS A/AAAA updates. Which layer should you inspect?

**Answer:** gRPC resolver/LB policy, subchannel/channel state, HTTP/2 transport lifetime/`GOAWAY`, selected backend, and retry semantics. Never assume every RPC triggers fresh DNS resolution.

### Exercise 23 — DNS Query-Level vs. Request-Level

R1 serves 20,000 clients and queries authoritative DNS only when TTL expires. Do DNS query counts represent per-endpoint HTTP request counts?

**Answer:** No. One cached answer can drive thousands of connections/requests, and each long-lived connection carries many HTTP/2 streams. Always use backend/request telemetry.

### Exercise 24 — Same VIP, Changing Backend

Clients always dial VIP `203.0.113.80` with no DNS changes, yet 503s start when the LB adds target v2. Should you tune public DNS TTL?

**Answer:** No, unless evidence implicates DNS. Investigate LB target selection, readiness/health, backend app, and LB→backend routing/security.

### Exercise 25 — Negative TTL in SOA

A resolver caching `NXDOMAIN` can keep returning errors after the A record is created. Which TTL governs that?

**Answer:** The negative caching TTL per DNS/SOA and recursive policy, plus any local/JVM negative cache—not the TTL of the newly created A record.

### Exercise 26 — Is Lower TTL Always Better?

Does dropping TTL to 1 second guarantee instant failover with zero tradeoffs?

**Answer:** No. It increases DNS query load/cost, resolver policies still vary, pooled sockets don't migrate, and active connections persist. Choose TTL based on SLOs, resolver behavior, and drain plans.

### Exercise 27 — Stale After-Idle vs. Cached IP

First request after 90s idle gets RST; retry on a new TCP connection to the same IP succeeds. Enough to blame stale DNS cache?

**Answer:** Not yet. The pattern matches a stale idle TCP/socket closed by an LB/NAT; if attempts 1 and 2 used the same IP, inspect FIN/RST and connection age rather than DNS changes. Also check backend deployments.

### Exercise 28 — TCP Timeout to B

Pinning connection to B from client X times out while A succeeds. Can you state DNS's B record is wrong?

**Answer:** No. The B record may be right while B's route/firewall/return path/listener is broken. Capture SYN/SYN-ACK, cloud flow logs, and B app health; DNS merely selected B.

### Exercise 29 — Failure After DNS Failover in One Region Only

R1 in region X picks A and passes; R2 in region Y picks B and fails. Three areas to check?

**Answer:** Geo/ECS/split DNS answers and caches; region/PoP route/firewall/TLS path to B; backend B/edge health and LB selection. Test identical Host/SNI/port/protocol and capture actual remote IPs from both regions.

### Exercise 30 — When Can an Incident Be Declared Resolved?

Authoritative DNS returns A-only, yet a JVM holds an old channel to B and 3% of business calls still fail. Can you close the incident because DNS is fixed?

**Answer:** No. Verify actual request shares, socket draining, backend/gRPC/HTTP success, p95/error rates across affected cohorts, TTL/cache convergence, retries, and negative security controls. "DNS control plane is right" does not equal business restoration.

## 34. Incident Template for Correlating Incidents with TTL, DNS, and Endpoints

This template prevents vague reports like "We updated DNS—why hasn't the Internet updated yet?" without documenting resolvers, caches, client IP selection, and long-lived connections. When multiple legs exist (client→proxy→backend), record **each TCP leg** and join with request IDs, traces, and connection identifiers.

~~~text
INCIDENT:
Ticket, UTC start/end, owner, impact/SLO:
Actual application URL/Host/SNI, method/path/protocol:
Symptoms exact: DNS rcode, UnknownHost, TCP timeout/RST, TLS, HTTP, gRPC:
Failure rate/concurrency/latency per time window and retry behavior:
First symptom relative to record change/deploy/health/failover:
Affected clients/users/source regions/AZ/PoPs/ISP/resolver groups:
Is failure persistent per user or random per request?

DNS CHANGE:
FQDN, zone authoritative, nameserver list:
Old RRset A/AAAA/CNAME + old TTLs:
New RRset A/AAAA/CNAME + new TTLs:
Change timestamp and revision/approval:
Weighted/geo/latency/failover policy and health criteria:
Which record actually changed: CNAME alias or target A/AAAA?
TTL pre-lowering time vs old TTL:
Propagation/config replication across authoritative NS:
SOA/negative caching response if new name previously absent:
Authoritative current answers from relevant viewpoints:

RESOLVER CACHE:
Client instance -> resolver(s)/forwarders/DoH/DoT/proxy DNS:
R1 answer at UTC, remaining TTL, DNS rcode:
R2 answer at UTC, remaining TTL, DNS rcode:
OS stub/Linux NSS/Windows cache or container/Pod DNS:
Java InetAddress/Netty/browser/custom cache configuration:
Positive/negative/serve-stale/prefetch/TTL clamp evidence:
Split DNS/private DNS/ECS/geo policy context:
Effective DNS lookup made by actual app, not jumpbox:
Does cache result differ from authoritative? Why and for how long?

REAL CLIENT PATH:
Source app process/Pod/VM, source IP/NIC/network namespace:
Selected remote IP:port + address family from actual socket:
Was request on newly created or reused TCP/TLS connection?
Connection creation timestamp, current age, last idle time:
HTTP/1.1 or HTTP/2, gRPC channel/subchannel/load-balancing policy:
Proxy/service mesh/VPN/LB/anycast: who actually opens TCP to origin?
Client TLS Host/SNI/ALPN/certificate verify outcome:
TCP SYN/SYN-ACK/RST/retransmission, first failure phase:
If proxy: client->proxy tuple and proxy->origin tuple:
Old vs new IP request counts and error rates:
Backend version/selected LB target, health/readiness, drain state:
Backend request ID/trace ID and actual business result:

TEMPORAL CORRELATION:
Authoritative update UTC:
Recursive cache expiry/refresh UTC:
OS/JVM cache refresh if observed:
First new connection to B UTC:
First request served by B UTC:
Endpoint B health changes/deploy UTC:
Rollback/target deregistration UTC:
Last request to B UTC and last old socket close UTC:
Log event time vs ingestion time, NTP/clock skew:
Is sample size sufficient for weighted/geo conclusion?

CONTROLLED TESTS:
Client X, fixed IP A, same Host/SNI/path, result:
Client X, fixed IP B, same Host/SNI/path, result:
Client Y/region, fixed IP A/B, results:
IPv4/IPv6 separately, if dual-stack:
New connection vs pooled connection, request outcomes:
Resolver R1 vs R2, authoritative vs recursive answer:
Low-volume authorized probe rate/timeout/stop criteria:
Health/body/result on actual business route, not TCP only:
Negative controls and security segmentation:
Any missing vantage or unsupported telemetry?

HYPOTHESES:
1. Cached old DNS? Evidence and falsification:
2. JVM/browser resolver cache? Evidence and falsification:
3. Old TCP/gRPC connection still reused? Evidence:
4. B backend/TLS/route faulty? Evidence:
5. LB target distribution vs DNS distribution? Evidence:
6. IPv6/region/ECS/proxy path? Evidence:
Which failure point is observed, which is inferred?
Root cause confidence, limitations and unknowns:

CHANGE:
What to fix: backend B health/TLS, DNS policy/TTL,
runtime cache, connection drain, gRPC channel, LB target?
Why this change addresses observed failure:
Owner/security approval, blast radius and affected cohorts:
Canary/stop criteria/rollback and old endpoint protection:
Avoid clearing all DNS caches or restarting entire fleet without plan:
Avoid retry non-idempotent requests blindly:
Impact on DNS query rate, connection churn, NAT/LB capacity:

POST-CHANGE:
Authoritative + relevant resolvers answers and TTL:
Selected client remote IP distribution and connection age:
Request share/errors per endpoint/version/source/region:
No unexpected traffic to removed endpoint after drain:
TCP/TLS/HTTP/gRPC business response and SLO:
Negative controls remain denied, no new sensitive exposure:
Rollback and in-flight requests handled without loss:
Monitoring duration covering prior TTL/longest connections:
UTC owner confirmation and unresolved follow-up:
~~~

### 34.1. Weak Conclusion Example

"Changed DNS at 09:00 with 60s TTL; at 09:02 still seeing 503s so the DNS provider is broken. Recommend flushing DNS on all servers and restarting all Java services."

**Missing evidence:** the old RRset TTL could be high, recursive caches refresh at staggered times, JVM/gRPC maintain separate caches/sockets, and 503s could come from backend B errors. Both flushing and restarting change **many variables simultaneously**, risking a DNS query surge and dropped in-flight traffic without proving root cause.

### 34.2. Well-Supported Conclusion Example: Old TTL and Source Cohorts

"At 09:00 UTC authoritative DNS switched `api.example.com` from A=`192.0.2.10` to B=`192.0.2.20` and lowered TTL from 3600 to 60. Recursive R1 had cached the old A at 08:55 and at 09:05 still returned it with ~3,000s remaining TTL; R2 refreshed and returned B. App logs across two client cohorts show R1 clients connecting to the old IP and R2 clients connecting to B; pinned-IP checks show the old endpoint stopped listening while B returned HTTPS 200. Evidence supports **shutting down the old endpoint before the old cache/connection drain window closed** as the cause of resolver-cohort errors. Recommend restoring/protecting the old path temporarily or draining targets safely, while establishing a pre-lower TTL procedure and drain-window retention. Post-change validation must measure actual remote IPs and request errors per cohort, not just authoritative RRsets."

This is a **hypothetical example**; state such conclusions only when backed by real DNS TTLs, selected peers, endpoint checks, and change timelines.

### 34.3. Scoped Conclusion Example: Error Isolated to Backend B

"During 09:10–09:20 UTC, B received 4,000/40,000 requests with 3,200 HTTP 503s, while A received 36,000 requests with only 72 errors. Pinned-IP checks with identical Host/SNI from two source zones showed B's `/checkout` returning 503 while TCP/443 health passed. No evidence of DNS lookup failures; weighted DNS merely exposed traffic to B. Backend B requires readiness/dependency and target-log inspection. Recommend halting B's rollout per stop criteria, checking draining, fixing B, and re-canarying. Root cause inside B still awaits app log and DB trace confirmation."

The core distinction is **separating symptom location from underlying cause**: DNS selecting B does not mean the DNS provider caused B to return 503.

## 35. Verification Checklist

- [ ] Verified lesson scope: **Correlating incidents with TTL, DNS changes, and endpoint redistribution**.
- [ ] Defined intermittent failure by client/cohort/time rather than a single average rate.
- [ ] Recorded FQDN, QTYPE (A/AAAA/CNAME), DNS rcode, authoritative RRset, and exact TTL.
- [ ] Recorded old TTL/record, new TTL/record, update timestamp, and config revision.
- [ ] Distinguished authoritative TTL from recursive **remaining TTL**.
- [ ] Did not assume lowering TTL at change time clears previously cached RRset TTLs.
- [ ] For planned migrations, planned pre-lowering TTL early enough and protecting the old endpoint.
- [ ] Inspected every CNAME/A/AAAA link with its own TTL; never substituted A TTL for CNAME TTL.
- [ ] When a new name previously returned `NXDOMAIN`, checked negative cache/SOA and JVM local negative cache.
- [ ] Distinguished `NXDOMAIN`/`NODATA` from `SERVFAIL`, `REFUSED`, and DNS timeouts.
- [ ] Checked resolver serve-stale, prefetch, and min/max TTL overrides when cache persistence looked anomalous.
- [ ] Did not assume all recursive resolvers update in the same second.
- [ ] Recorded the exact resolver **the application actually uses**, not just an admin's public resolver.
- [ ] Accounted for OS NSS/hosts, browser DoH, VPN split DNS, and JVM/Netty/custom caches.
- [ ] In Kubernetes, checked Pod `dnsPolicy`, search domains, CoreDNS/NodeLocal, and actual namespace.
- [ ] Separated **DNS answer**, **selected remote socket IP**, and **backend selected by LB**.
- [ ] Logged source process/Pod/NIC/IP, destination IP/port/protocol, IPv4/IPv6, and UTC.
- [ ] Captured actual remote IP from client connections/PCAP, not just hostname in app logs.
- [ ] Distinguished new connections from pooled connections, recording socket age and last idle where possible.
- [ ] For HTTP/2/gRPC, inspected persistent channels, resolver/LB policies, subchannels, and `GOAWAY`/draining.
- [ ] Did not assume TTL expiry forces open HTTP keep-alive/TCP sockets to change IP.
- [ ] For reverse proxies/LBs, separated client→VIP and proxy→backend flows.
- [ ] With a static VIP, checked LB target health/readiness/deregistration instead of blaming public DNS.
- [ ] With weighted DNS, did not equate configured weights with HTTP request shares.
- [ ] Computed failures using **actual request counts/endpoints**, not just DNS query counts.
- [ ] Confirmed adequate denominators and stratified per-client/per-resolver/per-region/backend version.
- [ ] Accounted for geo DNS/ECS/anycast/CDN policies and corporate resolver aggregation.
- [ ] Tested A vs. AAAA separately and checked IPv6 route/firewall/TLS/PMTUD when failures hit dual-stack clients.
- [ ] Preserved Host/SNI/cert verification in pinned-IP cURL tests without using `-k` to hide TLS errors.
- [ ] When behind proxy/mesh, confirmed which leg cURL/app actually dialed.
- [ ] Recognized DNS queries can travel via DoH/DoT/cache, so missing UDP/53 does not prove DNS wasn't used.
- [ ] Captured SYN/SYN-ACK/RST/FIN/retrans packet evidence on exact 5-tuples and vantage points when needed.
- [ ] Did not call a TCP timeout "broken DNS" when DNS returned the IP and packets dropped on the path/return path.
- [ ] Did not equate TCP connect/health check PASS with business API HTTP/gRPC success.
- [ ] Joined selected endpoint/backend request IDs, health/readiness, and transaction status.
- [ ] Built unified UTC timeline: authoritative change, recursive refresh, socket creation, request routing, rollback, and draining.
- [ ] Separated log event time from ingestion time, recording clock skew and coverage limits.
- [ ] On DNS rollback, confirmed **actual requests/connection distribution** converged rather than stopping at authoritative A-only.
- [ ] Did not shut down old endpoints while cache/connection drain was active without SLO/mitigation checks.
- [ ] Avoided fleet-wide DNS flushes, service restarts, or rapid weight toggling without approval/evidence.
- [ ] Kept tests read-only on authorized endpoints/zones with timeout/rate/concurrency/stop criteria.
- [ ] Avoided logging credentials, cookies, sensitive headers, or user identifiers as metric labels.
- [ ] Targeted fixes at the proven layer: RRset/TTL, runtime cache, connection lifetime, health, backend, LB/drain, TLS, or IPv6 path.
- [ ] Prepared owner, impact/security review, canary, rollback, and negative controls.
- [ ] Validated post-change across authoritative/recursive answers, actual socket peers, backend request share, errors, p95, and business outcomes.
- [ ] Confirmed the app did not trigger a retry storm or DNS query burst after the change.
- [ ] Stated **observed facts**, **conditional inferences**, and **gaps lacking evidence** clearly in the report.

**Core principle:** **TTL governs how long a DNS answer may be cached per policy; it never dictates when an already-open TCP/HTTP/2/gRPC connection must switch endpoints.** When intermittent errors emerge around DNS changes or traffic shifts, trace from **authoritative RRset/TTL → recursive/OS/runtime answer → selected remote IP and socket age → actual handling LB/backend → TCP/TLS/HTTP/gRPC outcome**. Measure error rates **per endpoint and per client cohort** in the same window, verify old vs. new IPs while preserving Host/SNI, and drain old endpoints safely. Modify TTL, DNS weights, client caches, connection lifetimes, or backend policies only with layer-specific evidence—never change configuration by guesswork.
