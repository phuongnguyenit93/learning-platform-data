# Grouping Failures by Backend, Region, IP Address, and Address Family

## Learning Objectives

After completing this lesson, you will be able to:

- Turn the vague observation "the network works sometimes and fails sometimes" into **comparable observation groups** by actual handling backend, region/zone, source/destination IP, and IPv4/IPv6 address family.
- Distinguish **logical requests, upstream attempts, TCP connections, HTTP/2 streams, and unique users**, calculating error rates with consistent units, definitions, and time windows.
- Design a **backend × region × source/destination IP × address family** matrix with failure counts, total samples, blast radius, and controls.
- Detect confusion caused by DNS A/AAAA, CDN/anycast, load balancers, NAT/CGNAT, Happy Eyeballs, TCP keepalive, HTTP/2 pooling, and retries masking failures.
- Separate failures across client→CDN, CDN→LB, LB→backend, and backend→dependency; understand that a single request can have different IPs/families on each leg.
- Read logs, metrics, and packet captures to verify whether errors occur only on one backend, one region, one egress IP, or one family instead of relying on aggregate dashboards.
- Use authorized Linux, Windows, Kubernetes, and HTTP/TLS probes where you **pin the destination IP while preserving the URL hostname/SNI and certificate verification**.
- Recognize statistical traps from **small denominators, sampling, retries, timing, traffic skew, Simpson's paradox, and confounders**.
- Report **observed / hypothesis / not proven** clearly with confidence level, what was checked, next steps, owner, and rollback; never alter DNS, delete AAAA records, change routing/LB, or restart production by guesswork.

This lesson belongs to the **Intermittent Failures** chapter of the **NETWORK_TROUBLESHOOTING** module, focusing on scoping failures across DNS/IP/routing/TCP/TLS/HTTP through measurements, packet captures, and logs.

> **Safety scope:** All IPs `192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`, IPv6 `2001:db8::/32`, and hostname `api.example.test` are hypothetical documentation examples. Probe only authorized endpoints at low rates; `curl`, `ping`, `traceroute`, and packet captures carry impact or may collect sensitive data. Do not run floods, scan multiple IPs, remove AAAA/disable IPv6, modify NAT/firewall/routes/LB, force backend shifts, or disable TLS certificate verification just to produce passing results.

## 1. Intermittent Failure Is an Observation Pattern, Not a Single Cause

### 1.1. Why Does a Subset of Users Fail While Most Succeed?

~~~text
User device
  ├─ DNS/cache -> A or AAAA
  ├─ IPv4/IPv6 selection / Happy Eyeballs
  ├─ ISP, corporate proxy, VPN, source NAT
  └─ TCP/TLS, HTTP/2/gRPC or QUIC/HTTP3 client
                         |
                         v
           CDN / anycast / edge PoP
                         |
              Regional load balancer
                   /     |     \
                  v      v      v
                 AZ-A   AZ-B   AZ-C
                 app-1  app-2  app-3
                   \     |     /
                    Database, cache
                         |
                       Reply
~~~

An incident may affect only **IPv6 clients reaching one AAAA address at PoP A**, or **requests hitting backend app-2 in AZ-B**, or **a public source IP in a NAT pool blocked by a partner**. If a dashboard displays only the global HTTP success rate, that failing slice can stay hidden.

You must answer at minimum: **Who is failing? From where? When? Calling which FQDN/IP? Which app/port/method? Over which IP family? Did it reach a backend? Which backend? Was there a reply?**

### 1.2. Common Intermittent Patterns

| Phenomenon Group | Example | Opening Hypothesis, Not Yet Conclusion |
| --- | --- | --- |
| By time | Errors from 10:00 to 10:05 | Deployment, routing change, traffic burst, autoscaling |
| By backend | app-2 times out, app-1/3 succeed | Revision, health, CPU, DB pool, node network |
| By region | Only East edge fails | CDN PoP, cloud route, DNS, AZ dependency |
| By destination IP | `203.0.113.21` fails, `.20` succeeds | Edge config, TLS chain, listener, firewall |
| By source IP | Only SNAT IP `198.51.100.44` gets 403 | WAF/allowlist, quota, NAT identity |
| By IP family | IPv6 times out, IPv4 succeeds | AAAA, IPv6 route, firewall, ICMPv6 PMTU |
| By protocol | HTTP/1.1 succeeds, gRPC/HTTP2 fails | ALPN, stream reset, proxy routing |
| By size/load | Small payloads succeed, large ones stall | MTU/MSS, PMTUD, proxy/body limits |
| By connection | Request after idle fails, retry succeeds | Stale keepalive, LB idle timeout |
| By tenant/method | Tenant X/POST fails | Rate limiting, shard, policy, authorization |

A single request can belong to multiple groups simultaneously. **Do not blame every IPv6 error on IPv6** if IPv6 requests were mostly routed to a mis-deployed backend.

### 1.3. Three Information Layers That Must Be Separated

1. **Client outcome:** DNS/connect/TLS timeout, HTTP code, gRPC status, latency, or retry/reconnect.
2. **Observed conditions:** Backend ID, AZ/region, post-NAT source IP, destination IP/port, IPv4/IPv6, connection reuse, client version.
3. **Mechanism evidence:** Route missing return path, packet drop verdict, server missing intermediate certificate, target unhealthy, backend DB timeout, firewall ACL hit, or TCP reset.

Strong correlation with a label only helps **prioritize which test to run**—it does not by itself prove that label caused the failure.

## 2. Measurement Units and Denominators Determine the Conclusion

### 2.1. One Logical Request Can Have Multiple Network Attempts

~~~text
User action R-42
  Client SDK attempt 1 -> LB -> backend B -> 503
  Client SDK attempt 2 -> LB -> backend A -> 200
  User-facing final response: 200, 1.3 s
~~~

How to count:

- User-facing: **0 errors / 1 logical request**.
- Backend upstream attempts: **1 error / 2 attempts**.
- Backend B: **1 error / 1 attempt**.
- Backend A: **0 errors / 1 attempt**.

None of these numbers is automatically wrong, yet each answers a different question. Never sum retry attempts and call them real user requests; and never use a final 200 rate to claim upstreams are completely healthy.

### 2.2. A Reusable Definition Table

| Metric | Denominator | Meaning |
| --- | --- | --- |
| Logical requests | User operations | Did the end user experience failure? |
| SDK attempts | Client tries, including retries | Is the client amplifying load? |
| Proxy upstream attempts | Proxy sends to targets | Where is the backend/route failing? |
| TCP connections | 5-tuples and connection generations | Connect/reset/keepalive/reuse |
| HTTP/2 streams | Stream IDs | Multiple RPCs over one TCP session |
| QUIC connections/paths | Connection IDs/path events | UDP/QUIC migration/reachability |
| Unique affected users | Users/sessions (privacy-protected) | Blast radius |
| Packets/bytes | Same interface, time window, direction | Network loss/capacity/MTU |

One logical request may be logged by CDN, gateway, outbound sidecar, inbound sidecar, and application. **Do not add reporters together into a single denominator.**

### 2.3. Error Rate Formula and Undefined Cases

\[
p_{g,t} = \frac{\operatorname{failed}_{g,t}}{\operatorname{eligible}_{g,t}}
\]

Here `g` is the group (backend/region/IP/family), `t` is the time window, and `eligible` represents requests or attempts under the same definition.

~~~text
Backend A: 0 failed / 0 requests    -> N/A, NOT 0%.
Backend B: 6 failed / 40 requests   -> 15%.
Backend C: 3 failed / 3000 requests -> 0.1%.
~~~

Backend A might have been ejected by the LB and thus **received no traffic**. A group with zero samples must be reported as `N/A`/`unknown`; never call it "completely healthy."

### 2.4. Pre-HTTP Failures Must Also Be Counted

If you only check HTTP access logs, you can miss:

- `UnknownHostException`/DNS failures.
- TCP connect timeout/refused.
- TLS handshake/certificate validation errors.
- HTTP/2 stream resets before a response arrives.
- Client cancellations or deadline exceeded.
- Load balancer drops before reaching the backend.

In gRPC, an HTTP/2 status 200 can still carry an error `grpc-status`. With retries, backend 5xxs can be hidden behind final 200s. Always publish the **error definition** and data source.

### 2.5. Compare the Same Time Window and Same Scope

Hypothetical example:

~~~text
10:00–10:01: IPv4 1/2000; IPv6 300/500
10:01–10:02: IPv4 2/2000; IPv6 290/500
10:02–10:03: IPv4 1/2000; IPv6 10/500
~~~

A 1-hour aggregate dashboard can conceal a severe two-minute window. Align 1m/5m buckets (where traffic allows), incident windows, pre/post baselines, UTC/timezones, clock skew, log ingestion lag, and counter resets.

Report **rate + absolute failures + total requests + blast radius**. An 80% failure rate in a 1% global slice is still a serious incident for that slice.

### 2.6. Sample Size and Confidence

| Group | Errors | Total | Rate | Meaning |
| --- | ---: | ---: | ---: | --- |
| East/IPv6/B | 9 | 12 | 75% | Signal worth checking, small sample size |
| East/IPv6/A | 0 | 4 | 0% | Not enough to prove A always succeeds |
| West/IPv6/B | 10 | 5000 | 0.2% | More stable estimate |
| East/IPv4/B | 20 | 10000 | 0.2% | Large-sample control |
| West/IPv4/A | 0 | 0 | N/A | No traffic or missing telemetry |

Zero errors in four tries does not prove failure probability is 0. When quantifying confidence, Wilson intervals can be used, though requests in bursts/retries/shared failures are not strictly independent; watch for clustering, timing, and shared causes.

## 3. Four Primary Axes of the Grouping Matrix

### 3.1. Backend Means Actual Instance, Not Just Service Name

Fields to capture:

- Logical service, target group, or upstream cluster.
- **Instance/Pod UID/VM ID**, backend address:port, and revision/build/config version.
- Backend zone/region, node identity, and health status.
- Request/trace ID to identify the exact instance handling an attempt.
- Application errors, CPU/GC/DB pool/queue, restart/readiness events.

A backend Pod IP can be reused after a rollout; a service name can point to hundreds of instances. Use stable identities within the incident window mapped by timestamps rather than relying on IP or service name alone.

### 3.2. Region: Specify Which Kind of Region

| Label | Meaning | Common Mistake |
| --- | --- | --- |
| User origin region | Device/user location, if genuinely known | Treating VPN egress GeoIP as user location |
| Client egress region | Proxy/NAT/ISP gateway location | Merging with backend region |
| CDN edge/PoP | Where edge terminates TLS/HTTP | Confusing with cloud LB |
| LB region | Regional LB location | Assuming all downstreams sit in that exact region |
| Backend region/AZ | Where application instance runs | Confusing with DB dependency region |
| Database/dependency region | Where downstream calls run | Forgetting cross-region DB traffic |
| Synthetic probe region | Location of monitoring agent | Assuming it matches real users |

VPNs, CGNAT, anycast, mobile ISPs, corporate proxies, and inaccurate GeoIP can make an IP-derived location completely different from the client's true location. Record data provenance and collect only necessary regional granularity.

### 3.3. IP Addresses Play Multiple Roles

| IP Role | Example | When Needed |
| --- | --- | --- |
| Client local source | `192.0.2.10` | OS socket/route, network namespace |
| Client public egress/SNAT | `198.51.100.44` | Partner ACL/WAF/quota/ISP |
| DNS A/AAAA candidates | `203.0.113.20`, `2001:db8:40::20` | Split DNS, GeoDNS, cache, family |
| TCP destination VIP | `203.0.113.20` | Actual socket target IP |
| CDN anycast VIP | `203.0.113.20` | Same VIP can route to different PoPs |
| LB target IP | `10.40.5.20` | Selected backend target |
| Post-DNAT IP | `10.40.5.20` | Route/firewall after translation |
| Post-SNAT IP at server | `10.42.0.7` | Who the server sees as client |
| Reverse-path destination | Post-NAT source | Checking reply route/conntrack |

Some IPs belong only to a single connection leg. Always record **source, destination, NAT stage, observation point, and direction** rather than isolating a single "bad" IP.

### 3.4. IPv4/IPv6 Is Orthogonal to TCP/UDP/HTTP

Address family `IPv4/IPv6` governs DNS A/AAAA, source address, route/FIB, firewall, NAT/NAT64, ICMP/PMTU, and LB listeners. Transport protocol `TCP/UDP/QUIC` and application protocol `HTTP/1.1/HTTP/2/HTTP/3/gRPC` are **separate axes**.

For example, a Java client uses IPv6/TCP/HTTP2 to a CDN; the CDN uses IPv4/TCP to the backend. Record `client_to_edge_family=IPv6` and `edge_to_origin_family=IPv4`—do not assume the backend receives IPv6.

### 3.5. Multi-Dimensional Grouping

Purely hypothetical example:

| Backend | Backend region | IPv4 failed/total | IPv6 failed/total |
| --- | --- | --- | --- |
| A | East | 1/1000 = 0.1% | 2/980 ≈ 0.2% |
| B | East | 3/1030 ≈ 0.3% | 105/600 = 17.5% |
| A | West | 2/990 ≈ 0.2% | 1/1020 ≈ 0.1% |
| B | West | 1/1050 ≈ 0.1% | 3/970 ≈ 0.3% |

The standout cell is **B × East × IPv6**, though you must still check revision, source IP pool, method, client version, and time window. An aggregate "backend B errors" metric would hide this interaction.

### 3.6. Multi-Dimensional Correlation Is Only the Starting Point

Suppose in East all IPv6 requests route to backend B, while West routes to backend A. The two variables `family` and `backend` are no longer independent. Isolating the cause requires **a different family control on the same B**, or **the same family on backend A** (if supported by the topology), in addition to comparing East vs. West.

Never "tweak the load balancer" in production just to create a control group. Use existing logs or owner-approved synthetic/canary routes.

## 4. Capturing Enough Data Fields to Group Properly

### 4.1. Example Observation Record

~~~json
{
  "timestamp": "2026-12-08T10:20:01.420+07:00",
  "observer": "edge-gateway",
  "logical_request_id": "action-129",
  "request_id": "req-0042",
  "attempt_index": 2,
  "outcome": "http_503",
  "response_origin": "proxy-local",
  "duration_ms": 802,
  "route_id": "orders-read",
  "client_egress_region": "region-east",
  "edge_pop": "pop-east-1",
  "backend_region": "region-east",
  "backend_zone": "az-b",
  "backend_service": "orders-api",
  "backend_instance": "pod-uid-abc",
  "backend_revision": "rev-42",
  "client_source_public_ip": "198.51.100.44",
  "client_to_edge_family": "IPv6",
  "destination_vip": "2001:db8:40::20",
  "edge_to_origin_family": "IPv4",
  "upstream_target_ip": "10.40.5.20",
  "transport": "TCP",
  "http_protocol": "HTTP/2",
  "tls_sni": "api.example.test",
  "trace_id": "trace-0042",
  "sampled": true
}
~~~

This is an **illustrative schema**, not a standard product log format. Record `unknown` when data is unavailable; do not infer backend from region or VIP. A gateway may know only the client family while the backend sees IPv4 from the proxy.

### 4.2. Joining Multiple Observation Sources

| Data Source | Join Key | Key Fields |
| --- | --- | --- |
| Client/SDK | Logical request ID | Final outcome, retries, chosen IP |
| CDN edge | Edge request ID | PoP, client source/family, error details |
| Regional LB | Request/connection ID | Selected target, target status, region |
| Sidecar/proxy | Trace ID/attempt | Upstream cluster/IP, flags, retries |
| Backend | Request ID/Pod UID | Revision, application status, latency |
| DNS/resolver | Name/client/time | A/AAAA, TTL, split horizon |
| Flow/NAT | Original/transformed 5-tuple | Accept/drop, source/dest after NAT |
| PCAP | Interface/5-tuple/timestamp | SYN/RST/retransmits/ICMP |
| Rollout/alerts | Component/time | Config revision, health, restarts |

Some failures **never reach the backend**: DNS timeouts, TCP connect failures, TLS errors, and LB local replies. These must sit in `backend=not_selected/unknown` when analyzing client/edge logs; if you inner-join on backend access logs, those failures disappear from the sample.

### 4.3. IDs, Timestamps, and Reliability

Request IDs can be rewritten by CDNs/gateways, SDK retries may reuse or regenerate IDs, traces may be sampled, and HTTP/2 multiplexes many streams onto one TCP connection. Without an end-to-end correlation ID, join cautiously using 5-tuples, synced timestamps, upstream targets, trace parent/span, and attempt order, documenting confidence. Never declare two lines with the same IP and second to be the same request without proof.

### 4.4. Record IPv4/IPv6 Separately per Leg

~~~text
Client IPv6 ─────► CDN IPv6 VIP
                      |
                      +──── IPv4 to origin LB
                                  |
                                  +──── IPv4 to app Pod
client_to_edge_family = IPv6
edge_to_lb_family     = IPv4
lb_to_app_family      = IPv4
~~~

Here the backend app sees only IPv4, yet the incident could lie on the IPv6 client→CDN leg. Know where TLS/HTTP/TCP terminate so you group on the right leg.

### 4.5. Privacy, Completeness, and Cardinality

Source IPs, tenant/user IDs, URL paths, and traces can be sensitive. Aggregate metrics over bounded dimensions like region, pool, IP family, status class, and backend instance; avoid turning raw IPs or user IDs into high-cardinality Prometheus labels that explode time series and leak data. Query logs under RBAC and retention controls, using egress pools/ASNs/CIDRs where appropriate. Verify log ingestion lag, sampling, and dropped records before calculating error rates.

## 5. Statistical Traps When Grouping

### 5.1. Do Not Take an Unweighted Average of Percentages

~~~text
Backend A:
  East: 2 failures / 100 requests = 2%
  West: 3 failures / 900 requests = 0.333%
  Total: 5 failures / 1000 requests = 0.5%

Wrong average: (2% + 0.333%) / 2 = 1.1665%
Correct rate:  (2 + 3) / (100 + 900) = 0.5%
~~~

Combine groups only when **there are no duplicate records** and groups share the exact same numerator/denominator definitions. Never add two reporters logging the same logical request.

### 5.2. Simpson's Paradox Can Invert Conclusions

| Region | Backend A | Backend B |
| --- | --- | --- |
| Easy | 1/100 = 1% errors | 8/400 = 2% errors |
| Hard | 90/900 = 10% errors | 11/100 = 11% errors |
| **Combined** | **91/1000 = 9.1%** | **19/500 = 3.8%** |

In both Easy and Hard, A has **fewer errors than B**, yet overall A shows a **higher error rate** because A receives far more traffic from the Hard region. Therefore, if overall A looks worse than B, compare within the same region/time/method/source/family before blaming the backend.

### 5.3. Retries and Fallbacks Can Hide a Failing Branch

~~~text
IPv6 first connect attempt -> timeout
IPv4 fallback attempt      -> success
Final application status   -> HTTP 200
~~~

Users may see only increased latency. Measuring final status misses the IPv6 attempt failures. Measuring per-attempt must not mistake attempt counts for user request counts. Capture first-choice family, fallback family, duration, and final outcome.

### 5.4. Sampling Can Skew Rates Multiple-Fold

If access logs keep 100% of errors but only 1% of successes, `failures / log_lines` is not the traffic error rate. Trace sampling may skew toward slow requests. Prefer unsampled counters/histograms with properly scoped labels; if only sampled data exists, report the observed sample rate rather than calling it the population rate.

### 5.5. Groups Too Small or With Zero Traffic

`0 errors / 0 requests` is `N/A`, not 0%. `0/4` does not prove healthy; `9/10` demands noting sample size. Wilson confidence intervals help when quantifying, though requests in bursts or retry storms are not independent. Compare across multiple time windows and connections/clients.

### 5.6. Multiple Comparisons and Confounders

Slicing across thousands of backend×region×IP×family×method combinations will surface "terrible" cells purely by chance. Document minimum counts, hypotheses, baselines, and fresh controls. Common confounders: a backend revision deployed to only one AZ, one family hitting a single CDN PoP, one source IP serving a heavy tenant, different HTTP/2 app versions, time-of-day, or different methods.

### 5.7. Local Impact vs. Global Rate

~~~text
All traffic:      1,000,000 requests / 5 min
Affected subset:     10,000 requests
Subset errors:         8,000
Subset error rate:       80%
Global error rate:      0.8%
~~~

Report global and subset rates side by side, along with absolute failures and customer impact. A green global dashboard can hide a critically broken payment path or region.

### 5.8. Distinguishing Association from Causation

Suppose all IPv6 traffic goes through PoP East while IPv4 goes through PoP West. Observing IPv6 errors cannot separate **family** from **PoP**. You need IPv4 at East or IPv6 at West as a control if the architecture permits; otherwise report `not proven`. Never toggle production routes without approval just to create a control.

## 6. DNS, Destination IP, and IPv4/IPv6: Why Does the Same FQDN Behave Differently?

### 6.1. DNS Answer Differs from Socket Remote IP

~~~text
api.example.test. 60 IN A    203.0.113.20
api.example.test. 60 IN A    203.0.113.21
api.example.test. 60 IN AAAA 2001:db8:40::20
~~~

A client may connect to a different IP than what `dig` returns after the incident due to stub resolvers, split-horizon DNS, browser/JVM/app caches, GeoDNS/EDNS Client Subnet, HTTP CONNECT proxies, Happy Eyeballs, CDN/anycast, or connection reuse. Collect **DNS candidates, actual remote IP, timestamp, and network namespace** rather than a single post-hoc hostname lookup.

### 6.2. Both Address Families Have Separate Paths and Policies

| Component | IPv4 | IPv6 |
| --- | --- | --- |
| DNS | A | AAAA |
| Source | Local IPv4, common NAT/CGNAT | Global/ULA IPv6 or NAT64 |
| Route | IPv4 FIB/default route | Separate IPv6 FIB/default route |
| Firewall | IPv4 ACL/NAT | IPv6 ACL/ICMPv6 policies |
| PMTU | DF and ICMP Fragmentation Needed | No router fragmentation, ICMPv6 Packet Too Big |
| LB | IPv4 VIP/target | IPv6 listener, possibly IPv4 backend |
| Protocol | TCP/UDP/TLS/HTTP | Corresponding TCP/UDP/TLS/HTTP |

IPv4 PASS does not prove IPv6 routes/firewalls/PMTU are right. Conversely, IPv6 FAIL does not prove the entire family is broken if only one VIP or PoP is affected.

### 6.3. Happy Eyeballs and Fallbacks

~~~text
Client IPv6 first attempt -> slow or timeout
Client IPv4 fallback       -> TCP/TLS/HTTP 200
User final status          -> 200 with increased latency
~~~

Attempt order and fallback delay vary by implementation/OS; never assume v6 is always tried first. To see the failure, record first-attempt choice, per-attempt outcome, final socket IP/family, latency, and retries. A dashboard showing only final 200s misses the v6 failure.

### 6.4. An Anycast IP Does Not Represent a Single PoP

The same anycast VIP `203.0.113.20` can be served by two different CDN PoPs depending on source ASN, BGP, and time. If two tests hit the same VIP yet one fails, fetch edge/PoP IDs from provider logs or authoritative telemetry; never conclude "same backend" solely from matching VIPs.

### 6.5. NAT, CGNAT, SNAT, and Source Identity

A client with local `192.0.2.10` may egress via `198.51.100.44`; switching WAN/gateway/region to `198.51.100.45` can trigger a partner allowlist or WAF block. Capture NAT translations and partner-observed source IPs for the exact request/time; a generic public website PASS does not prove a partner allowlist PASS.

One public source IP may represent thousands of users behind CGNAT or a proxy; correlate tenant/method/route/rate-limit keys when authorized instead of assuming 1 IP = 1 user.

### 6.6. NAT64/DNS64 and IPv6-Only Networks

~~~text
IPv6-only client
    -> DNS64 synthesized AAAA (if applicable)
    -> NAT64 gateway
    -> IPv4-only service
~~~

If errors hit only mobile IPv6-only users, distinguish native AAAA from DNS64 synthetic responses, NAT64 session capacity, return routing, IPv4 literals/464XLAT, and proxy policies. Do not assume every IPv6 request travels IPv6 end-to-end.

### 6.7. MTU and ICMPv6

If small SYN/TLS handshakes succeed yet large IPv6 responses stall, check PMTU/MSS, ICMPv6 Packet Too Big, encapsulation overhead, and retransmissions. For IPv4, check DF/ICMP fragmentation-needed analogously. Rule out application body-size limits, server latency, or HTTP/2 flow control before lowering interface MTU; never disable IPv6 to mask the bug.

### 6.8. IP Family Must Be Tied to Each Network Leg

~~~text
Client IPv6 -> CDN IPv6 VIP
                  |
                  +-- IPv4 TCP to origin LB
                         |
                         +-- IPv4 TCP to backend Pod
client_to_edge_family = IPv6
edge_to_origin_family = IPv4
origin_to_app_family  = IPv4
~~~

The backend Pod seeing only IPv4 does not rule out an issue on the **IPv6 client→CDN leg**. When grouping by family, record the hop/observer and TCP termination boundary.

## 7. Backend, Load Balancing, and Connection Reuse

### 7.1. One Service Can Have Many Targets

Distinguish logical service `orders-api`, LB target group `orders-east`, backend instance/Pod UID `pod-B-42`, actual upstream target `10.40.5.20:8080`, and deployment revision `rev42`.

A DNS lookup returning a VIP does not show which instance handled the request. Use LB/sidecar upstream target logs, tracing, or backend request IDs. A gateway-local 503 reply may have no target selected at all; label backend `not_selected` rather than attributing it to a nearby instance in time.

### 7.2. Why Does Backend B Look Like a 10% Error Rate?

~~~text
Target group:
  app-A: weight 45%, healthy
  app-B: weight 10%, almost all requests fail
  app-C: weight 45%, healthy

Global observed failure rate ≈ 10%, IF distribution as expected.
~~~

This is a **hypothesis**, not a conclusion. LB weights diverge from actual traffic due to retries, stickiness, health ejection, queues, and connection-level routing. Inspect per-target attempts, error origin, and backend logs.

### 7.3. Instance Identity Must Include Time

Kubernetes Pod IPs can be reused after rollouts, Service ClusterIPs are not PodIPs, and app revisions can change even with similar Pod names. Group logs by **Pod UID/instance ID + revision + time interval** rather than treating one IP across a whole week as a single immutable server.

### 7.4. Connection Reuse Makes New-Flow Probes Non-Representative of Existing Flows

~~~text
T0: HTTP/2 TCP connection C1 -> backend B, several gRPC streams
T1: B becomes unhealthy, new LB selection excludes B
T2: New TCP C2 -> backend A -> success
T3: Existing C1 continues to B -> streams fail until reconnect
~~~

If `curl` opens C2 and passes while the app still fails on C1, there is no contradiction. Record connection generation, 5-tuple, HTTP/2 streams, GOAWAY/RST_STREAM, idle timeouts, LB draining, and SDK retries.

### 7.5. Backend Health Checks Represent Only the Health Endpoint

A backend returning `GET /health = 200` does not prove `POST /v1/payments`, DB, cache, or authorization works. Group by method/route/tenant when relevant, while preserving a consistent SLO definition for comparisons. An ejected backend may log `0 app errors` because it gets no traffic: `0/0 = N/A`.

### 7.6. AZ/Node/Dependency Can Be a Hidden Root Cause

If `app-B` and `app-D` in AZ-B fail while `app-A/C` in AZ-A pass, the shared cause could be CNI/node networking, AZ NAT gateway, DB replica, resolver, storage, or the same revision. Build a **backend × AZ × revision × route × time** table; do not declare AZ networking broken if B/D are also the only Pods on a buggy revision.

### 7.7. Return Path and Stateful Firewalls

SYNs may reach the backend while SYN-ACKs traverse a different firewall/NAT lacking state or asymmetric routing, causing timeouts. Record post-NAT source, exact destination/port, return FIB, and flow logs. A healthy forward path alone does not establish a full connection; a client capture showing outbound SYNs does not prove the backend replied.

### 7.8. Backend-Level Conclusions Require Data

Example of a supported statement:

> "During 10:20–10:25 UTC, 145/800 upstream attempts to Pod UID B (rev42, AZ-B) timed out or returned 503; on the same route Pod UID A (rev42, AZ-A) had 4/770. LB logs confirm selected targets; proxy-generated 503s were separated. Hypothesis: node/AZ-B path or Pod B dependency. Full AZ-B network failure is not proven."

Never cite "backend has issues" to justify unapproved restarts or reroutes.

## 8. Distinguishing Region/Zone, PoP, Egress, and Backend Region

### 8.1. Multiple Meanings of "Region"

~~~text
User origin U
    -> corporate VPN egress E
    -> CDN PoP C
    -> regional ingress I
    -> application backend region B / AZ-b
    -> database region D
~~~

User region, VPN egress, CDN PoP, ingress region, backend region/AZ, database region, and synthetic probe region **are not equivalent**. GeoIP can be wrong due to VPN, CGNAT, mobile ISP, satellite, or anycast. Record `region_type`, data source, and observation point; do not infer personal locations unnecessarily.

### 8.2. Regional Correlation Can Stem from Revision or Dependency

If revision r42 is deployed only in AZ-B, an "AZ-B" error might actually be an r42 release bug. If Pods in AZ-B all time out calling DB replica D, the root cause may lie in dependency region D rather than the client→AZ-B network. Compare **backend × AZ × revision × route × window** and trace spans to dependencies.

### 8.3. Cross-Zone, Locality, and LB Health

Check LB target health/ejection, cross-zone balancing, locality routing, weighted targets, endpoint traffic allocation, and return routes. When one AZ is ejected by health probes, traffic shifts to another AZ and may drive up its error rate; that does not prove the new AZ originated the outage.

### 8.4. Anycast/ASN Creates "One IP, Many Paths"

The same VIP `203.0.113.20` can be announced from PoP East and West. Source ASN-A reaching East passes, ASN-B reaching East fails due to peering/return path, and ASN-B via West passes. Obtain PoP ID and source network from edge logs/provider rather than assuming same VIP = same physical backend.

### 8.5. Regional Failover Is Not Only DNS

DNS/GSLB/anycast can shift the remote edge/backend region. Existing TCP connections may stick to the old edge via keepalive while new sessions land in the new region. Cloud failover can also alter NAT source IPs/partner ACLs, return routes, TLS certificates, DB replica consistency, and firewall policies. Group new and reused connections separately, and do not assume all users shift regions at the same instant.

## 9. Metrics and Logs: Grouping with Denominators and Provenance

### 9.1. Example Metrics Must Be Schema-Checked First

The PromQL example below is **illustrative only**; metric names and labels must be verified in the live system:

~~~promql
sum by (backend_region, backend_zone, backend, ip_family) (
  rate(http_requests_total{reporter="gateway",outcome="error"}[5m])
)
/
sum by (backend_region, backend_zone, backend, ip_family) (
  rate(http_requests_total{reporter="gateway"}[5m])
)
~~~

Apply only when the numerator is a subset of the denominator, labels/counter units match, and the chosen reporter emits exactly one observation unit per record. `http_requests_total` and these labels may **not exist** in a specific environment.

### 9.2. Record Failed, Total, Observer, and Window Together

~~~text
Group: B / East / IPv6
Window: 10:20–10:25 UTC
Reporter: edge
Unit: upstream attempt
Failures: 105
Total: 600
Error rate: 17.5%
Data completeness: must verify log sampling and counter resets
~~~

Never treat a missing metric as 0. If no backend target was chosen due to a proxy 503 local reply, preserve `backend=unknown/not_selected` so errors are not dropped.

### 9.3. SQL Grouping by the Same Attempt Unit

Assuming table `gateway_upstream_attempts` has **one row per upstream attempt**, is unsampled, and `request_outcome` is only `success`/`error`:

~~~sql
SELECT
    backend_region,
    backend_zone,
    backend_instance,
    client_ip_family,
    COUNT(*) AS total_attempts,
    SUM(CASE WHEN request_outcome = 'error' THEN 1 ELSE 0 END)
       AS failed_attempts,
    100.0 * SUM(CASE WHEN request_outcome = 'error' THEN 1 ELSE 0 END)
      / NULLIF(COUNT(*), 0) AS error_pct
FROM gateway_upstream_attempts
WHERE event_time >= TIMESTAMP '2026-12-08 03:20:00'
  AND event_time <  TIMESTAMP '2026-12-08 03:25:00'
  AND route_id = 'orders-read'
GROUP BY backend_region, backend_zone, backend_instance, client_ip_family
ORDER BY failed_attempts DESC;
~~~

In this example, UTC 03:20 corresponds to +07:00 10:20. With `timestamp with time zone` types and session timezone settings, verify parsing behavior first; this query is not universal across all databases. If logs contain duplicate reporters or attempts, deduplicate first.

### 9.4. Separate Final Requests and Retry Attempts

~~~text
User final_error_rate = final_errors / logical_requests
Upstream_error_rate   = failed_attempts / all_attempts
Retry amplification   = all_attempts / logical_requests
~~~

A final HTTP 200 can conceal two failed attempts. As retry amplification grows, offered load on backends rises and can trigger overload; track p99, queues, and error budgets rather than blindly increasing retries.

### 9.5. An HTTP Status Does Not Identify Who Generated the Error

| Outcome | Must Distinguish |
| --- | --- |
| HTTP 429 | CDN/gateway/app rate limit, IP/tenant quota |
| HTTP 502 | Proxy-local reset/TLS/protocol error vs. upstream app |
| HTTP 503 | No healthy upstream/overflow vs. app maintenance |
| HTTP 504 | Gateway/route deadline vs. slow backend processing |
| HTTP 403 | WAF/allowlist/auth/identity policy |
| gRPC UNAVAILABLE | Stream/transport/route/backend |
| gRPC DEADLINE_EXCEEDED | Client deadline, proxy timeout, app wait |
| No HTTP status | DNS/TCP/TLS failure before HTTP response |

Inspect response source, gateway/Envoy flags/details, and app logs; do not blame a proxy-local 503 on whichever backend happened to have errors nearby in time.

### 9.6. From Single Request to Population Grouping

1. Take one failing request and one succeeding request on the same route/time; verify flows and hops.
2. Collect client final status, per-attempt IP/family, proxy upstream target, and backend ID.
3. Compare DNS/SNI, source NAT, return path, and response origin.
4. Only then compute grouped rates using verified labels.
5. Check baselines, sample counts, revisions, client versions, and routes.
6. If a group stands out, confirm with an independent request/trace under the same conditions.

### 9.7. Drill Down Gradually Without High Cardinality

Group by region and family to spot trends, narrow by VIP/PoP/target pool, then examine backend instance/revision or source NAT pool when investigating. Raw client IPs and tenant IDs in logs require RBAC/retention—**never turn every raw IP into metric labels**, which explodes time series and leaks sensitive information.

## 10. Linux: Testing with Matching Source, Hostname, IP, and Family

### 10.1. Record Context Before Probing

~~~text
Timestamp/timezone:
Source host, Pod, namespace, VRF, interface:
Destination FQDN, port, HTTP method:
Actual remote IP / IP family:
Client local source IP / egress NAT IP:
Proxy, VPN, mesh and DNS resolver:
TLS SNI and HTTP Host:
Client final outcome, retries and duration:
~~~

Testing from a laptop outside the production VPC can hit a different CDN PoP, DNS resolver, CA store, and NAT. Run from **the exact failing network context** or label the test as an out-of-context control. Probe only owner-approved read-only endpoints.

### 10.2. Inspecting A/AAAA and NSS

~~~bash
date --iso-8601=seconds
dig +short api.example.test A
dig +short api.example.test AAAA
getent ahostsv4 api.example.test
getent ahostsv6 api.example.test
~~~

`dig` uses its own resolver/config; `getent` goes through NSS; browsers/JVMs/HTTP proxies maintain separate DNS caches. Commands run **after the error** do not prove the client got that same IP during the error. Obtain the actual peer IP from sockets/logs/PCAP.

### 10.3. Inspecting IPv4 and IPv6 Routes

~~~bash
ip -br addr
ip -4 rule show
ip -6 rule show
ip -4 route get 203.0.113.20
ip -6 route get 2001:db8:40::20
ip -4 route show table all
ip -6 route show table all
~~~

Run inside the exact network namespace/VRF. `ip route get` is a local route lookup—**it does not prove the return path**, NAT/PBR/flow hashing, or end-to-end packet delivery. With a valid source address on the host:

~~~bash
ip -4 route get 203.0.113.20 from 192.0.2.10
~~~

Note that `ip rule`, fwmark, and policy routing can steer app flows via another routing table.

### 10.4. Comparing IPv4 and IPv6 HTTPS Independently

~~~bash
curl -4 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'

curl -6 -sS --connect-timeout 3 --max-time 10 \
  -o /dev/null \
  -w 'remote=%{remote_ip} code=%{http_code} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer} total=%{time_total}\n' \
  'https://api.example.test/health'
~~~

`time_*` are cumulative timestamps from transfer start, not independent phase durations. `http_code=000` generally means no valid HTTP response was received. Curl may use a different HTTP proxy and TLS backend than the app; inspect verbose output/headers/remote IP. **A single PASS does not prove the error rate is 0.**

### 10.5. Pinning an IPv4 IP While Keeping URL Host/SNI

~~~bash
curl -v --resolve 'api.example.test:443:203.0.113.20' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null

curl -v --resolve 'api.example.test:443:203.0.113.21' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

`--resolve` selects the IP for host:port in the test while keeping the URL hostname for SNI, HTTP Host, and certificate verification; if an HTTP CONNECT proxy is active, the proxy may control routing/DNS, so verify actual behavior. Because the IP is pinned, this test **does not prove the production DNS resolver is healthy**.

Do not use `https://203.0.113.20` with just an HTTP `Host: api.example.test` header: Host is sent after TLS, so SNI and hostname verification are not equivalent.

### 10.6. Pinning an IPv6 IP with the Same FQDN

~~~bash
curl -v --resolve 'api.example.test:443:[2001:db8:40::20]' \
  --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Bracketed IPv6 syntax is supported by many libcurl versions; log version/proxy path and actual remote IP. If connection fails before TLS, do not blame SAN/CA. Never bypass certificate checks with `-k`.

### 10.7. Distinguishing HTTP/1.1 and HTTP/2

~~~bash
curl --http1.1 -v --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null

curl --http2 -v --connect-timeout 3 --max-time 10 \
  'https://api.example.test/health' -o /dev/null
~~~

Requires a curl build supporting HTTP/2 and server/proxy ALPN negotiation. Confirm the negotiated protocol from output. If `--http2` fails, do not blame IPv6 if the two runs selected different IPs/families; pin variables as needed.

### 10.8. Existing TCP Connections Differ from New Ones

~~~bash
ss -tn
ss -tin
ss -s
~~~

`ss -tin` on the client shows local TCP sockets/timers/retransmissions per kernel support; forwarded flows on a gateway are not local sockets, requiring conntrack/NAT logs on the actual device. An HTTP/2 connection pool can keep an old TCP connection pinned to a bad backend; a fresh `curl` passing does not refute app errors.

### 10.9. Route/Path Probes Are Secondary Signals Only

~~~bash
tracepath -4 203.0.113.20
tracepath -6 2001:db8:40::20
~~~

Option support varies by version. ICMP hop responses are often filtered, and ECMP hashing differs from TCP/443, so missing hops in traceroute do not prove app packets are dropped. Do not run continuous or high-rate probes that add load.

### 10.10. Verifying TLS with Selected IP and SNI

~~~bash
openssl s_client \
  -connect 203.0.113.20:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
~~~

OpenSSL uses its own CA store/provider, which does not automatically match Java/Windows/browsers. Without `-servername`, the server may send a default certificate; without `-verify_hostname`, `CONNECTED` does not prove SANs match. Compare leaf/intermediate fingerprints across IPs when suspecting LB rollout drift.

### 10.11. Permission and Context Limits

Do not install tools or spawn privileged debug Pods in production without approval. When you cannot run inside the failing namespace, rely on logs/metrics/flow logs and ask an authorized operator to run the equivalent check. Record `not verified` for unmeasured variables.

## 11. Windows: Controls for DNS, Routes, TCP, and HTTPS

### 11.1. Reading Interfaces and Family Routes

PowerShell on an authorized Windows host:

~~~powershell
Get-Date -Format o
Get-NetIPConfiguration -All
Get-NetIPAddress | Select-Object InterfaceAlias,IPAddress,AddressFamily,PrefixLength
Get-NetRoute -AddressFamily IPv4 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetRoute -AddressFamily IPv6 | Select-Object DestinationPrefix,NextHop,InterfaceAlias,RouteMetric
Get-NetIPInterface | Select-Object InterfaceAlias,AddressFamily,InterfaceMetric,AutomaticMetric
~~~

These inspect the Windows host; WSL/Hyper-V/Docker, enterprise VPN drivers, and per-app proxies may follow different paths. Do not assume the real client app shares the PowerShell shell's route.

### 11.2. Specific A/AAAA and Route Lookup

~~~powershell
Resolve-DnsName -Name api.example.test -Type A
Resolve-DnsName -Name api.example.test -Type AAAA
Get-DnsClientServerAddress
Find-NetRoute -RemoteIPAddress 203.0.113.20
Find-NetRoute -RemoteIPAddress 2001:db8:40::20
~~~

If a browser uses DoH or an app maintains its own DNS cache, `Resolve-DnsName` does not represent the failing request. Record remote socket IP, interface/source address, and timestamp.

### 11.3. TCP Connect and Existing Sockets

~~~powershell
Test-NetConnection -ComputerName 203.0.113.20 -Port 443 -InformationLevel Detailed
Get-NetTCPConnection -State Established | Select-Object LocalAddress,LocalPort,RemoteAddress,RemotePort,OwningProcess
~~~

`Test-NetConnection` opens a **new** TCP connection; it does not verify TLS SNI/SAN or HTTP. `Get-NetTCPConnection` snapshots can miss rapid reconnects; apps using HTTP/2/gRPC also require inspecting client stream/connection generation.

### 11.4. Use `curl.exe` Instead of the PowerShell Alias

In Windows PowerShell 5.1, `curl` may alias `Invoke-WebRequest`; for libcurl, invoke `curl.exe` explicitly where present:

~~~powershell
curl.exe -4 -v --connect-timeout 3 --max-time 10 --resolve "api.example.test:443:203.0.113.20" -o NUL "https://api.example.test/health"
curl.exe -6 -v --connect-timeout 3 --max-time 10 --resolve "api.example.test:443:[2001:db8:40::20]" -o NUL "https://api.example.test/health"
curl.exe -V
~~~

Check the curl build's TLS backend (Schannel/OpenSSL, etc.) and proxy settings; CA trust can differ from Java, browsers, and Linux. `-4`/`-6` guide family choice, yet **under proxy mode**, actual connection paths can differ; check verbose remote IP output.

### 11.5. Concluding on Windows Cohorts

Failures isolated to Windows can stem from VPN/NRPT/split DNS, proxy PAC, IPv6 routes, certificate trust store, OS/client version, or HTTP/2 connection pooling. Group by **client OS/version × family × proxy/egress × remote IP** instead of concluding "Windows doesn't support the backend" without same-network/target tests.

## 12. Kubernetes, Service Mesh, Cloud LB, and CDN: Real Backend Evidence

### 12.1. Inspecting Workloads in the Exact Context/Namespace

With read-only Kubernetes RBAC:

~~~bash
kubectl config current-context
kubectl get pods -n shop -o wide
kubectl get services -n shop
kubectl get endpointslices -n shop
kubectl get deployments -n shop
~~~

Check:

- Pod UID, Pod IP, node, labels, revision, readiness.
- Service targetPort/port, EndpointSlice addressType IPv4/IPv6.
- Pod restarts, recent deployments, node/AZ topology labels.
- Selected LB target and proxy route, not just Service ClusterIP.
- Namespace, service account, NetworkPolicy, and source IP family.

`kubectl get endpointslices` requires appropriate Kubernetes API resource/RBAC permissions; if missing, log the restriction rather than requesting cluster-admin. A Ready Pod does not mean all HTTP methods or dependencies work.

### 12.2. Identifying Pod UID and Revision, Not Just Pod IP

~~~bash
kubectl get pods -n shop -o wide --show-labels
kubectl describe pod -n shop orders-abc-example
kubectl get endpointslices -n shop -o wide
~~~

`orders-abc-example` is a placeholder. `kubectl describe` and `-o yaml` may expose internal metadata, config, and topology; extract only what is needed for the incident and protect logs. Pod IPs can be reused after rollouts; Pod UID and creation timestamps anchor joins across time.

### 12.3. If Using Mesh/Envoy, Read the Actual Outbound Target

Istio sidecar deployments may allow (depending on `istioctl` permissions/version):

~~~bash
istioctl proxy-status
istioctl proxy-config routes frontend-abc-example -n shop
istioctl proxy-config clusters frontend-abc-example -n shop
istioctl proxy-config endpoints frontend-abc-example -n shop
~~~

Check effective routes by Host/URI/port, clusters, actual endpoints, locality/health, outlier ejection, and retries. Exact syntax varies by version. `SYNCED` does not prove a request picked the right backend; in ambient/waypoint modes, observability models differ from sidecars.

### 12.4. Combining Gateway Logs with Backend App Logs

~~~text
Gateway access log:
  request_id=r-42, client_family=IPv6, upstream_target=10.40.5.20
  final_status=503, response_flag=UO

Backend B app log:
  no request with r-42
~~~

`UO` typically suggests proxy upstream overflow; confirm against exact Envoy version/response details and pool counters. A gateway-local 503 reply **does not prove backend B emitted 503**, even if the upstream target/cluster label is logged. If the client sees 504 while the app logs a late 200, gateway deadline and app completion diverged.

### 12.5. Regional/AZ Labels Can Be Confounders

Before blaming AZ-B, check whether all AZ-B Pods share a revision, node pool, DB replica, CNI config, or autoscaling epoch. Compare cross-AZ with matching revision, route, method, and time. Never restart an entire AZ or shift production traffic just to verify statistics.

### 12.6. AWS, Azure, and GCP: Generic Signals, Never Assume Routing Policy

Cloud LBs/CDNs/managed gateways vary in access/flow logs and target health metrics. Depending on architecture:

- AWS: Application/Network Load Balancer target health/logs, VPC Flow Logs, CloudFront/Route 53/TGW where relevant.
- Azure: Application Gateway/Front Door/LB diagnostic logs, effective routes, NSG flow logs depending on version/availability.
- Google Cloud: Cloud Load Balancing/CDN logs, VPC Flow Logs, Cloud DNS/Cloud Router where relevant.

Feature names and retention of source IP/backend ID vary. Inspect the **actual cloud account/project/subscription and live config** with the owner rather than assuming every log contains every field.

### 12.7. CDN and Cache Hit/Miss

A CDN edge can return a cache `HIT` without **touching the backend**, while a cache MISS goes to the origin and receives 502/504. If you group using only backend logs, HIT successes disappear and denominators skew. Record edge cache status, origin fetch status, PoP, client IP family, and response source.

For instance, errors only on cache MISS from PoP East do not prove backend East is broken; it could be the PoP East→origin path or an origin shield policy. Compare the same object/cache policy at the same time with permission, without purging the entire CDN cache for testing.

### 12.8. With Multiple LB Hops, Choose Which Hop to Group

~~~text
Client (IPv6)
    -> CDN PoP East (HTTP 200/502)
    -> Global LB (origin fetch)
    -> Regional LB East
    -> Pod B (IPv4)
    -> DB West
~~~

"Backend" in a CDN log might refer to the **regional LB**, whereas "backend" in app telemetry means Pod B. Label `backend_level`: origin cluster, target group, Pod, downstream dependency. Never merge two differently scoped fields named "backend" into one grouping.

### 12.9. Canary Controls with Preserved Identity, Without Forcing Production Routes

If an approved lab/canary exists, test the same Host/route/method against a specific backend target, region, or family at very low rate. Never bypass auth/mTLS to call a PodIP directly and claim the Service path is broken; direct testing measures a different path. In production, prefer existing logs/metrics/traces over mutating LB weights/health targets.

## 13. Packet Captures and Flow Logs: Finding the First Non-Forwarding Hop

### 13.1. Mapping Observation Points Across Each Connection Leg

~~~text
C1 client socket/network namespace
  -> C2 enterprise egress NAT/proxy
  -> C3 CDN/edge VIP
  -> C4 regional LB/ingress
  -> C5 backend Pod/node
  -> C6 backend dependency
  -> return path may follow a different route
~~~

When a CDN/LB terminates TLS/TCP and opens a new upstream connection, the 5-tuple, TCP sequence numbers, and IP family **change per leg**. Use request IDs/traces/spans to stitch the logical request, and 5-tuples to inspect each TCP leg. Never match C1's TCP sequence numbers against C5 across a reverse proxy.

### 13.2. Small, Authorized Captures on the Right Interface

On an authorized Linux endpoint:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 100 '((host 203.0.113.20 and tcp port 443) or (host 2001:db8:40::20 and tcp port 443))'
~~~

If ICMP/path MTU is suspected:

~~~bash
sudo tcpdump -i eth0 -nn -tttt -s 96 -c 100 'icmp or icmp6'
~~~

`-c 100` caps packet count **but not duration** when traffic is sparse; apply runbook stop limits. Even small snaplen captures reveal topology and sensitive metadata. Never move raw PCAPs outside RBAC/retention controls. SPAN captures and cloud flow logs can experience sampling/drops, and NIC offloads can make captured packet sizes differ from wire frames.

### 13.3. Signal Table and Required Corroboration

| Pattern at Exact Hop | Branch to Inspect | Cannot Yet Assert |
| --- | --- | --- |
| Client SYN, no SYN-ACK | Forward/return route, firewall, listener | Backend received the SYN |
| Backend gets SYN and sends SYN-ACK, client sees none | Return path, NAT, stateful firewall | DNS is wrong |
| Server sends RST after SYN | Listener/app/LB rejection, stale state | Network drops all packets |
| ClientHello sent, TLS certificate never arrives | TLS server/edge/PMTU/packet loss | Truststore missing CA |
| TLS alert after certificate | PKIX/SNI/mTLS/algorithm | Single TLS root cause |
| TLS completes, HTTP 503 | Gateway local reply vs. backend response | Backend always emits 503 |
| Retransmissions on large payloads | PMTU/MSS/congestion or slow app | Confirmed PMTU blackhole |
| Old C1 stale fails, new C2 PASS | Connection reuse/NAT/route state | Backend is completely healthy |
| IPv6 Packet Too Big filtered | Possible PMTUD blackhole | All IPv6 flows fail |

Not seeing a packet at one capture point **is insufficient** to prove a drop: wrong interface/VRF, NAT tuple rewrite, IPsec inner encryption, alternate ECMP path, filter/capture loss, or clock skew can all hide it.

### 13.4. Pre-NAT and Post-NAT Source IP

~~~text
C1: 192.0.2.10:50123 -> 203.0.113.20:443
C2: 198.51.100.44:62011 -> 203.0.113.20:443
C2 return: 203.0.113.20:443 -> 198.51.100.44:62011
C1 return: 203.0.113.20:443 -> 192.0.2.10:50123
~~~

NAT gateway logs and partner-observed IPs prove the public egress source; the client socket's local IP alone does not tell you what the partner sees. For intermittent failures tied to source IP, verify NAT mappings, firewall sessions, and the return path.

### 13.5. Encrypted TLS/HTTP and QUIC

PCAP does not automatically decrypt HTTP requests/responses inside TLS/QUIC. TLS 1.3 encrypts most handshake messages after ServerHello; SNI may be hidden if ECH is used. QUIC/HTTP3 over UDP does not use TCP SYN/RST semantics. Read structured edge/app/client logs for HTTP/gRPC status and request IDs, and use PCAP for timing/transport mechanics. Never enable TLS session-key logging in production outside security policy.

## 14. Controlled Group Experiments Without Breaking Paths

### 14.1. One Variable at a Time

If a single IPv4 destination IP is suspect, use `curl --resolve` from an authorized source:

| Variable | Test A | Test B |
| --- | --- | --- |
| Source/egress | Same Pod/VPN | Same |
| FQDN/Host/SNI | `api.example.test` | `api.example.test` |
| Target IP | `203.0.113.20` | `203.0.113.21` |
| Port/method | TCP 443, GET health | Same |
| TLS CA/proxy | Same | Same |
| Time/load | Adjacent windows | Same |
| Outcome | Code/error + phase times | Code/error + phase times |

`--resolve` pins the VIP IP, **not** necessarily the backend behind a CDN/LB. If a proxy resolves independently, verify the actual path. Never equate a direct PodIP test (which bypasses mTLS/NetworkPolicy) with the Service path.

### 14.2. Factorial Matrix Only for Real Combinations

For example, comparing two A-record IPs, one AAAA-record IP, and two source egress regions: each IP is already bound to its family. Do not invent an "IPv4 IP with IPv6 family" cell to artificially balance a matrix. Group over **valid combinations** and record `N/A` where traffic does not exist instead of filling zeros.

### 14.3. Reducing Temporal Noise

Do not run 100 Test A calls at 10:00 and 100 Test B calls at 11:00 and blame all differences on IP; deploys or load may have changed. In an approved canary, interleave low-rate A/B calls in the same window while monitoring external events. When testing long-lived app connections, split new vs. reused connections.

### 14.4. Read-Only Probes Still Generate Traffic

Health GET/HEAD probes add logs, consume worker/DB cycles, and count against quotas. Use only owner-approved endpoints with bounded sample counts and rates; never send real payment POSTs or floods to establish an intermittent rate. A CDN cache HIT never reaches the backend and thus does not test cache MISS paths; record cache status.

### 14.5. Never Bypass Security to Manufacture a False PASS

`curl -k`, disabling hostname verification, dropping mTLS, or hitting PodIP directly alters TLS identity and security policy. To compare IPs faithfully over HTTPS, preserve URL hostname, SNI, and CA verification. If production requires a proxy/VPN, controls should traverse the same path or explicitly document the difference.

### 14.6. When Controls Are Insufficient

If only East has IPv6 traffic and West has none, family cannot be separated from region. Substitute passive logs pre/post rollout, alternate egress sources, the same backend over another family if available, CDN PoP telemetry, or an approved lab canary. State `not proven` rather than altering routing/AAAA by guesswork.

## 15. 14-Step Scoping Workflow

1. **Define symptom:** DNS/TCP/TLS/HTTP/gRPC error, route/method, UTC window, and business impact.
2. **Choose unit:** logical requests, upstream attempts, or connections; never mix denominators.
3. **Capture baseline:** final errors, per-attempt errors, latency, relevant deployments, and route changes.
4. **Pick pair samples:** one failing request and one succeeding request on the same route/time if possible.
5. **Map hops:** client, DNS/NAT/proxy, CDN/PoP, LB, backend, dependency, and return path.
6. **Record actual IPs/families:** A/AAAA, chosen socket IP, post-NAT source, family on every leg.
7. **Attach backend identity:** target pool, Pod UID/instance, revision, region/AZ, and response source.
8. **Build groups:** backend × region × source/dest IP × family with counts and time buckets.
9. **Guard statistics:** sampling, retries, zero denominators, double-counting, small samples, confounders.
10. **Inspect control plane:** DNS, LB target health, route/FIB, firewall policies, endpoint discovery.
11. **Inspect data plane:** TCP/TLS/HTTP logs and bidirectional flow/packet evidence.
12. **Run safe controls:** change one variable, pin IP keeping SNI where valid, low rate, real auth/proxy.
13. **State bounded conclusions:** observed, hypothesis, not proven, owner, and next evidence needed.
14. **Narrow fix with rollback:** once root cause is proven, canary and re-measure the exact affected subset, global health, and security.

Two failures can coexist—for instance, one misrouted IPv6 VIP/PoP and one Pod suffering DB timeouts. Do not force all errors under one root cause when subgroups exhibit distinct signatures.

## 16. Scenario A — Only East IPv6 Hitting Backend B Shows High 503 Rate

**Hypothetical context:** Gateway reports B-East-IPv6 with 105 errors / 600 attempts, whereas A-East-IPv6 has 2/980 and B-East-IPv4 has 3/1030.

**Evidence to join:**

1. Separate `client_to_edge_family` from `edge_to_backend_family`. The backend may receive IPv4 only.
2. Confirm LB logs picked backend B, and whether 503 came from the backend or a gateway local reply.
3. Compare Pod UID/revision/AZ, load, backend DB pool, and gateway routes/timeouts.
4. Check if IPv6 clients hit a distinct PoP/VIP/egress IP that routes preferentially to B.
5. Did the same backend B receive IPv4 concurrently, and did A receive IPv6 from that same PoP?

**Conclusion:** the anomaly sits in a **three-way combination**, insufficient to blame either IPv6 or backend B alone. Prioritize splitting by PoP/revision and response origin.

## 17. Scenario B — One A-Record IP Serves the Wrong Certificate Chain

**Context:** `api.example.test` returns `203.0.113.20` and `203.0.113.21`. Java/curl from some clients report TLS errors connecting to `.21`, while `.20` passes.

**Verification:**

- Capture actual remote IPs of failing sockets rather than relying on a DNS lookup at another time.
- Run `curl --resolve` against each IP with the **exact same FQDN, SNI, Host, and TLS verification**.
- Run `openssl s_client -servername api.example.test -verify_hostname api.example.test -verify_return_error` against the failing IP.
- Compare server leaf/intermediate fingerprints/SANs and CDN edge deployment timestamps.
- Rule out proxy interception or a different anycast PoP.

**Conclusion:** if `.21`'s chain differs and is invalid, likely **LB/CDN edge certificate rollout drift**. Do not delete the A record prematurely without owner, TTL/cache, and failover planning.

## 18. Scenario C — IPv6 Connect Timeout Masked by IPv4 Fallback

**Context:** User-facing dashboard shows 99.9% success; Java/browser clients from one ISP show +800ms latency; client telemetry reveals IPv6 connect timeouts followed by IPv4 success.

**Grouping:** `source_ASN × client_to_edge_family × destination_AAAA × PoP × time`. Compare IPv6/IPv4 attempts from the same source, route/FIB, firewall, and edge listener; run limited `curl -4`/`-6` from that exact network.

**Conclusion:** final HTTP 200 does not prove IPv6 is healthy. Prove first-attempt failures, fallback, and latency impact; do not remove AAAA globally before identifying which VIP/path failed.

## 19. Scenario D — Large IPv6 Payloads Stall While Small Ones Pass

**Context:** TCP handshake, HEAD, and small GETs over IPv6 pass. Large HTTPS responses show repeated retransmissions after switching VPN/overlay.

**Evidence:** actual IPv6 remote IP, payload-size correlation, SYN MSS, ICMPv6 Packet Too Big, bidirectional captures, encapsulation overhead, and app response timings. Compare IPv4 with identical method/payload and varying IPv6 sizes from the same source.

**Conclusion:** PMTU blackhole is a strong hypothesis **if** loss correlates with size and PTBs fail to arrive. Do not lower MTU or remove AAAA before ruling out app body limits / HTTP/2 flow control and drafting a change plan.

## 20. Scenario E — One SNAT Public IP Blocked by Partner WAF

**Context:** Partner API returns 403 or TCP timeout from egress `198.51.100.45`; egress `198.51.100.44` passes for the same backend/URL.

**Checks:**

- Client→NAT pool mapping, WAN/region switch timestamps, and partner-observed source IP.
- Partner WAF/firewall/allowlist/rate-limit logs and response origin.
- Does a proxy/CDN rewrite source identity?
- Were tenant/method/auth/target held constant across tests?
- Public Internet HTTPS PASS may not reflect partner API rules.

**Conclusion:** likely an **egress identity/policy** issue, not a dead backend app. Do not open broad allowlists or alter production NAT before approval.

## 21. Scenario F — One CDN PoP Fails for a Specific ASN Despite the Same Anycast IP

**Context:** Two sources both connect to VIP `203.0.113.20`. ASN-X passes; ASN-Y times out only when routed to PoP East; ASN-Y via PoP West succeeds.

**Proof:** edge PoP ID and request ID in CDN logs, source ASN/ISP, BGP/peering/return-route evidence, connection attempts, and paths; do not rely solely on missing traceroute hops. Backend logs may show zero requests from the failing PoP.

**Conclusion:** likely CDN/ISP peering or edge-specific policy. Identical VIPs do not guarantee identical physical edges.

## 22. Scenario G — AZ-B App Times Out Due to DB Replica, Not Ingress Network

**Context:** Pods in AZ-B return 504 when calling DB replica D; Pods in AZ-A using another replica succeed. All Pods receive TCP/HTTP traffic from the LB normally.

**Evidence:** traces/DB connection pools, app dependency endpoints, AZ-to-DB route, node CPU, and DB replica health. Compare same revision/method/time, ruling out AZ-B simply running an older revision.

**Conclusion:** AZ grouping surfaced the cluster, yet **the cause lies in the dependency path / app DB**, not the client→AZ-B network.

## 23. Scenario H — Only Old Connections to Backend B Fail

**Context:** LB ejected B; new `curl` calls to A get 200, while a gRPC service keeps an HTTP/2 TCP connection C1 to B and sees UNAVAILABLE/stream resets.

**Analysis:**

- Record C1 local/remote 5-tuple, connection age/generation, and active HTTP/2 streams.
- Check LB connection draining/idle timers and client pool reuse.
- Compare a fresh TCP C2 with the same client/route/credentials and selected backend.
- Inspect GOAWAY, RST_STREAM, TCP RST, and SDK reconnect logic.
- Do not lump attempts on C1 and C2 into the same traffic path.

**Conclusion:** connection reuse causes failures to cluster by **connection generation**. New-flow PASS does not prove existing flows are healthy; tuning keepalive/draining requires owner and SLA alignment.

## 24. Scenario I — Revision Differences Create Spurious Regional Correlation

**Context:** East just rolled out revision r43 while West still runs r42. Dashboards imply an East network outage, yet all r43 requests log the same application exception.

**Controls:** cross-tabulate `backend_region × app_revision × method × time`; check deploy timeline, app errors, and per-revision rates. If an r43 canary in West also fails, a revision bug is far more likely. Never call a software rollout a "region outage."

**Conclusion:** region is merely a **proxy variable** for revision; canary/rollback belongs with app and change owners.

## 25. Scenario J — Simpson's Paradox Hides the Better Backend

**Context:** Backend A handles most traffic in a harder region, while backend B handles most traffic in an easier region. Overall A has 9.1% errors and B has 3.8%, yet within each region A has fewer errors than B.

**Explanation:** based on Section 5.2's matrix, do not rank B higher from overall percentages alone. Normalize by region mix or compare within identical region/time/route. If traffic mix shifted due to LB weights, record before/after weights.

**Conclusion:** stratification can **reverse the conclusion**, demonstrating why denominators and confounders matter.

## 26. Scenario K — HTTP 503 from Proxy Overflow, Not Backend B

**Context:** Gateway logs `503/UO`, upstream pending overflow spikes, and backend app B has no matching request ID. Logs still carry `upstream_cluster=orders-B`.

**Measurements:** proxy response flags/details, circuit-breaker pending/active/connection counters, backend CPU/DB queues, and retry attempts. When queues saturate, proxies can emit local 503s before dispatching to the backend.

**Conclusion:** grouping failures by `backend_response=503` based solely on cluster label is wrong. Group as `response_source=proxy-local` and separate pool overload from app errors.

## 27. Scenario L — LB Health Passes While Business POST Fails

**Context:** `/health` returns 200 across all backends, while `POST /v1/orders` fails only on app-C due to DB pool, downstream mTLS, or tenant-specific policy.

**Checks:** per-method/route, body size, auth/tenant, backend revision, DB dependency spans. LB health exercises one endpoint; default `curl` GET is not equivalent to a write POST. Do not send real order-creating POSTs to test; use read-only sandbox/canary checks or app logs.

**Conclusion:** this is a **request-class/backend** failure, not automatically packet loss.

## 28. Scenario M — Split-Horizon DNS Returns Region-Specific Answers

**Context:** On-prem DNS returns a private IP/route over VPN; cloud resolvers return a public VIP; clients using one resolver fail only during policy transitions.

**Evidence:** resolver identity, DNS A/AAAA answers and TTLs at the exact time, Java/browser DNS caches, actual socket IPs, routes/FIBs, and proxies. A post-incident `dig` may show new records while active clients still use cached old IPs.

**Conclusion:** split DNS/caching and IP routing must be separated. Never flush DNS org-wide or edit global records when only one resolver policy is misconfigured.

## 29. Scenario N — NAT64 Fails Only on IPv6-Only Mobile Networks

**Context:** IPv4 desktops pass; mobile IPv6-only networks using DNS64/NAT64 suffer connection failures to a legacy IPv4 server.

**Analysis:** synthetic AAAA vs. native AAAA, NAT64 gateway routing/capacity, IPv4 literals in the app, DNS resolver, proxy, actual remote v6 IP, and translated v4 backend. Compare with native IPv6 from another network; avoid blaming IPv6 origin failures when traffic actually traverses NAT64.

**Conclusion:** family grouping is only the entry point; root cause may sit in the translation gateway or client behavior.

## 30. Scenario O — CDN Cache HIT Masks Origin Failures

**Context:** Users on PoP West get cache HIT HTTP 200; PoP East gets MISS and origin fetches fail with 502/504. Backend app logs show far fewer requests than edge metrics.

**Evidence:** per-request cache status, PoP, origin target, edge error details, and backend receipts. Do not include CDN HITs in the backend denominator and claim low backend error rates—those requests never reached the app.

**Conclusion:** separating cache HIT/MISS and selected origin is mandatory; never purge global CDN caches just to reproduce.

## 31. Scenario P — HTTP/3/QUIC Differs from HTTP/2/TCP

**Context:** Mobile clients using QUIC/UDP 443 to the edge hit timeouts, while HTTPS HTTP/2/TCP 443 succeeds.

**Checks:** negotiated application protocol, UDP/TCP transport, IP family, client/edge PoP, UDP firewall/ISP filtering, QUIC connection IDs/path validation, and edge logs. Never use TCP SYN captures to look for QUIC connect refusals; QUIC has no TCP SYN/RST.

**Conclusion:** group `family` and `transport`/`http_protocol` separately; protocol differences do not prove IPv6 is the cause.

## 32. Scenario Q — Biased Log Sampling Skews Error Rates

**Context:** A log-based dashboard shows 40% errors on backend B, because access logging captures 100% of 5xxs and 1% of 2xxs; unsampled Prometheus counters show 0.6%.

**Analysis:** verify sampling policies by outcome/region, drops/ingest lag, reporter duplicates, counter resets, time alignment, and metric scope. Without reliable sampling correction, report only the rate within the **log sample**, not as a population error rate.

**Conclusion:** before hunting the root cause of "40% errors," audit **how data was collected**. Wrong denominators create phantom incidents.

## 33. Scenario R — Retries Keep Global Success Green While Backend Degrades

**Context:** User request R-42 first hits backend B (503), then the SDK retries to A (200). User sees 200, yet retry attempts and backend B errors climb.

**Report in parallel:** final logical request success, upstream attempts/failed attempts per backend, retry amplification, p99 latency, backend saturation, and method idempotency. Retrying after a POST timeout can duplicate side effects if the backend already committed.

**Conclusion:** final success does not negate upstream instability; never raise retries blindly to "improve success rate."

## 34. Symptom → Control Matrix

| Observation with Denominator and Timestamp | Verification Branch | Must Not Conclude |
| --- | --- | --- |
| B-East-IPv6 17.5%, other groups ~0.2% | PoP/family/backend/revision confounders | Global IPv6 is broken |
| Only dest IP `.21` TLS FAIL | SNI/cert chain/LB edge/remote IP | Java/curl CA is always wrong |
| IPv6 first attempts fail, IPv4 final 200 | Happy Eyeballs/fallback latency | Users are unaffected |
| Small payload PASS, large v6 FAIL | PMTU/MSS/ICMPv6/size policy | All TCP v6 is healthy |
| Only egress NAT `.45` gets 403 | Partner WAF/allowlist/quota/identity | Backend B is dead |
| ASN-Y to PoP East times out | Peering/return path/edge policy | Anycast VIP broken everywhere |
| AZ-B app 504 calling DB | App dependency/replica/zone path | IPv4 ingress is broken |
| New C2 PASS, old C1 fails | Connection reuse/draining/NAT state | All LB targets are healthy |
| East r43 fails, West r42 passes | Deployment revision vs. region | East routing is broken |
| Overall A > B error rate, per-region A < B | Simpson's paradox/traffic weighting | A is definitely worse than B |
| 503/UO proxy-local | Pending/active/connection overflow | Backend app returned 503 |
| Health PASS, POST fails | Business method/dependency | L4 needs no checks |
| Different resolvers return different IPs | Split DNS/cache/actual socket IP | Global DNS is broken |
| Mobile IPv6-only/NAT64 fails | DNS64/NAT64/IP literal/route | Native IPv6 origin is broken |
| CDN HIT 200, MISS 504 | PoP→origin path, cache status | Backend rate equals all traffic |
| HTTP3 FAIL, HTTP2 PASS | UDP path/QUIC/ALPN family | IPv6 is the root cause |
| 40% errors from sampled logs only | Sampling/denominator/reporter | Backend is 40% failing |
| Final 200, 503 attempts rising | Retry masking/load/idempotency | Upstream has no incident |

## 35. Multi-Dimensional Grouping Incident Record Template

This template uses **hypothetical addresses and numbers**, not live data. `UNKNOWN` fields are intentionally left to remind investigators never to turn hypotheses into facts.

~~~yaml
incident_id: NET-INTERMITTENT-20261208-002
lesson: "Grouping failures by backend, region, IP address, and address family"
status: investigating
window:
  start_utc: "2026-12-08T03:20:00Z"
  end_utc: "2026-12-08T03:25:00Z"
  timezone_display: "Asia/Ho_Chi_Minh, UTC+07:00"
  clock_sync_between_hops: "unverified"
scope:
  service: orders-api
  endpoint_fqdn: api.example.test
  route_id: orders-read
  method: GET
  path_redacted: "/v1/orders/health"
  impact_type: "HTTP 503 / timeout"
  affected_user_count: "UNKNOWN"
  user_facing_error_rate: "UNKNOWN"
  affected_regions: ["region-east"]
  source_networks: ["ASN/source egress unknown"]
  service_slo: "owner to provide"
observations:
  observer: "ingress gateway (hypothetical)"
  event_unit: upstream_attempt
  sample_policy: "unsampled? unverified"
  retries_counted_separately: true
  reporter_deduplicated: "unverified"
  backend_selection_recorded: "unverified"
  response_source_recorded: "unverified"
  log_ingest_delay: "unmeasured"
  counter_resets: "unchecked"
  grouping_dimensions:
    - backend_instance
    - backend_region
    - backend_zone
    - source_egress_ip
    - destination_vip
    - client_to_edge_family
    - edge_to_origin_family
  groups:
    - backend: "B"
      backend_instance_id: "pod-uid-abc (example)"
      backend_revision: "r42 (example)"
      backend_region: region-east
      backend_zone: az-b
      client_ip_family: IPv6
      egress_ip: "198.51.100.44 (example)"
      destination_vip: "2001:db8:40::20 (example)"
      failed_attempts: 105
      total_attempts: 600
      error_pct: 17.5
    - backend: "A"
      backend_instance_id: "pod-uid-def (example)"
      backend_revision: "r42 (example)"
      backend_region: region-east
      backend_zone: az-a
      client_ip_family: IPv6
      egress_ip: "same pool? needs verification"
      destination_vip: "2001:db8:40::20 (example)"
      failed_attempts: 2
      total_attempts: 980
      error_pct: 0.204
    - backend: "B"
      backend_instance_id: "pod-uid-abc (example)"
      backend_revision: "r42 (example)"
      backend_region: region-east
      backend_zone: az-b
      client_ip_family: IPv4
      egress_ip: "198.51.100.44 (example)"
      destination_vip: "203.0.113.20 (example)"
      failed_attempts: 3
      total_attempts: 1030
      error_pct: 0.291
path:
  client_real_location: "UNKNOWN; do not infer from GeoIP"
  client_egress_region: region-east
  cdn_pop: "unverified"
  cdn_anycast_or_dns_geo: "unverified"
  dns_candidates_a: ["203.0.113.20", "203.0.113.21"]
  dns_candidates_aaaa: ["2001:db8:40::20"]
  actual_remote_ip_of_failing_request: "UNKNOWN"
  client_local_source_ip: "UNKNOWN"
  source_ip_after_snat: "UNKNOWN"
  edge_to_lb_family: "UNKNOWN"
  lb_to_app_family: "UNKNOWN"
  lb_selected_target: "UNKNOWN"
  reverse_path: "NOT VERIFIED"
  tls_sni_and_certificate: "NOT VERIFIED"
  http_protocol_and_transport: "HTTP/2 over TCP; assumed"
  connection_reused_or_new: "UNKNOWN"
  retry_fallback_behavior: "UNKNOWN"
backend:
  target_health_and_outlier_ejection: "UNKNOWN"
  pod_uid_and_revision_at_time: "UNKNOWN"
  node_zone_dependency: "UNKNOWN"
  cpu_gc_db_pool_and_queue: "UNKNOWN"
  application_received_request: "UNKNOWN"
  proxy_local_response_flag: "UNKNOWN"
  app_or_gateway_response_origin: "UNKNOWN"
evidence:
  - "Gateway per-attempt aggregated table (example, unconfirmed)"
  - "Need LB target selection logs matched by request ID"
  - "Need client first-attempt/fallback and actual IP"
  - "Need hop-specific PCAP or flow logs if transport failure"
hypotheses:
  - "An IP/PoP/IPv6 client leg fails only when routed to B"
  - "Node/AZ-B or revision B has a dependency issue"
  - "Proxy-local 503/timeout misattributed as backend 503"
not_proven:
  - "IP family not yet separated from PoP/target revision"
  - "Backend B actually emitting errors not yet proven"
  - "Post-NAT source route/return evidence missing"
next_safe_actions:
  - "Compare one failing and one passing request for same method/time"
  - "Collect LB targets, proxy response flags, and Pod UID"
  - "Run controlled FQDN/SNI test with curl --resolve from an authorized source"
  - "Recompute logical request vs. upstream attempt error rates"
  - "Inspect app CPU/DB, source NAT, and return path if relevant"
change_control:
  proposed_change: "NONE until evidence"
  owner: "networking, edge/CDN, SRE, backend service"
  approval: "NOT REQUIRED for read-only; probes need owner approval"
  canary: "apply only when approved"
  rollback: "prepare before any change"
security:
  personal_ip_retention: "restricted"
  raw_pcap_access: "restricted"
  token_or_private_key_in_ticket: false
~~~

Populate real data **only from verified sources**: metrics/structured logs/traces, route/health snapshots, probe results, and authorized packet captures. Denominators must state reporter, unit, window, sampling, and source/destination/region meanings. Never post full public client IPs, tokens, certificate private keys, auth headers, or raw PCAPs to unauthorized systems.

## 36. Incident Responder Presentation Table Template

| Group | Failures / total | Error rate | Correlation | Missing Evidence |
| --- | --- | --- | --- | --- |
| B-East-IPv6 | 105/600 | 17.5% | Standout | Backend revision, edge PoP, response source |
| A-East-IPv6 | 2/980 | ~0.2% | Control | Same route/method/source? |
| B-East-IPv4 | 3/1030 | ~0.3% | Control | Same PoP/source/connection reuse? |
| B-West-IPv6 | 3/970 | ~0.3% | Control | Same backend version? |
| Unknown backend, East-IPv6 | 90/400 | 22.5% | Possible pre-backend error | Proxy-local, DNS/TCP/TLS logs |
| A-West-IPv4 | 0/0 | N/A | Receiving no traffic | Ejection/health or missing logs |

When reporting to app/network teams: **provide absolute failures and denominators alongside percentages, specify observation unit and timeline**, and recommend "verify selected backend + PoP" rather than "restart backend B" without root-cause evidence.

### 36.1. Investigation Status Labels

- **OBSERVED:** backed by logs/counters/packets/request IDs with verified timestamps and scope.
- **HYPOTHESIS:** testable explanation tied to a next measurement and owner.
- **NOT PROVEN:** data missing, low confidence, or confounders unseparated.
- **REJECTED:** hypothesis refuted by control data, with rationale noted.
- **VERIFIED:** failure mechanism observed/confirmed within defined scope and time; does not automatically mean production-wide remediation.

This manages conclusion rigor without manufacturing a false "PASS" from a handful of successful probes.

## 37. Practice Exercises and Guided Answers

### Exercise A — Computing a Group Error Rate

**Prompt:** Backend X has 12 failed upstream attempts out of 300 attempts in 5 minutes. Error rate?

**Answer:** `12/300 = 4%` in **upstream attempts**; user-facing logical request error rate is still unknown.

### Exercise B — Zero Requests

**Prompt:** Backend Y shows 0 errors and 0 requests because the LB ejected it. Can you report a 0% error rate?

**Answer:** No. `0/0` is undefined (`N/A`); check health/ejection and why it received no requests.

### Exercise C — Weighted Average

**Prompt:** Region East has 2 errors/100 requests, West has 3 errors/900 requests. What is the combined rate?

**Answer:** `(2+3)/(100+900) = 5/1000 = 0.5%`, not the unweighted average of 2% and 0.333%.

### Exercise D — Logical Requests vs. Upstream Attempts

**Prompt:** 100 logical requests, 130 upstream attempts, 25 failed attempts, and 5 final failed requests. Compute both rates and amplification.

**Answer:** Final user-facing error `5/100 = 5%`; upstream attempt error `25/130 ≈ 19.23%`; retry amplification `130/100 = 1.3x`. Never report 19.23% as the percentage of users failing.

### Exercise E — Simpson's Paradox

**Prompt:** A has fewer errors than B in every region, yet overall A has a higher error rate. Is that a contradiction?

**Answer:** No. Unequal traffic distributions across regions can invert the aggregate; compare within identical region/time/method and compute weighted rates.

### Exercise F — B-East-IPv6 Stands Out

**Prompt:** B-East-IPv6 fails 105/600, B-East-IPv4 fails 3/1030, A-East-IPv6 fails 2/980. Have you proven IPv6 is broken globally?

**Answer:** Not yet. Only **B×East×IPv6** is anomalous; check PoP, backend revision, source egress, response origin, and hop-specific family.

### Exercise G — Backend Never Received Request

**Prompt:** Client sees HTTP 503, backend logs lack the request ID. Can you assign the error to backend app B?

**Answer:** Not yet. It could be a proxy-local reply, no healthy upstream, or overflow before target selection; group as `backend=unknown/not_selected` and inspect gateway flags and LB target selection.

### Exercise H — DNS AAAA and Actual IP

**Prompt:** `dig AAAA` currently returns `2001:db8:40::20`; the app failed earlier. Does this prove the app connected to this IP?

**Answer:** No. You need resolver/cache state, connection peer IP, and timestamps from the client. A standalone DNS answer does not show which socket opened.

### Exercise I — Client IPv6 vs. Backend IPv4

**Prompt:** Client enters CDN via IPv6; CDN calls app via IPv4. The app lacks an IPv6 interface. Does that rule out a client IPv6 issue?

**Answer:** No. Group family separately for the **client→CDN leg** and origin leg; the backend may only ever see IPv4.

### Exercise J — Pinning IP with Proper SNI

**Prompt:** You need to test IP `203.0.113.21` for `api.example.test` with proper TLS verification. Which command?

**Answer:** `curl --resolve 'api.example.test:443:203.0.113.21' https://api.example.test/health` from an authorized source. Check proxy path, keep certificate verification enabled, and verify remote IP.

### Exercise K — IP Literal URL and Host Header

**Prompt:** Does `curl https://203.0.113.21 -H 'Host: api.example.test'` test TLS identically to `https://api.example.test`?

**Answer:** No. TLS SNI and hostname verification can differ; the Host header is sent after TLS. Prefer the FQDN URL + `--resolve`.

### Exercise L — One Egress NAT IP Blocked

**Prompt:** Partner blocks only source `198.51.100.45`, while `.44` passes. What must you check?

**Answer:** NAT translation, partner-observed source, WAF/allowlist/quota, proxy identity, and identical tenant/method/time. Never open an allow-all firewall rule.

### Exercise M — Anycast VIP Across PoPs

**Prompt:** Two clients both connect to VIP `203.0.113.20`, yet one hits PoP East and one hits PoP West. Same physical edge?

**Answer:** No. Anycast IPs map to multiple PoPs; get provider PoP/edge IDs and source ASN/route evidence.

### Exercise N — Pod IP Reuse

**Prompt:** Pod IP `10.40.5.20` passed yesterday and fails today. Is it definitely the same backend instance?

**Answer:** No. IPs get reused; use Pod UID, start/end times, instance ID, and revision.

### Exercise O — New Connection Passes, C1 Fails

**Prompt:** App holds an old HTTP/2 connection to backend B; a fresh `curl` to A passes. Does that refute app errors?

**Answer:** No. Check connection generation, C1/C2 5-tuples, LB draining/idle, HTTP/2 GOAWAY/RST_STREAM, and client retry behavior.

### Exercise P — Health Endpoint vs. Business Method

**Prompt:** `GET /health` always returns 200, yet `POST /payments` fails on app-B. Is LB networking guaranteed healthy for all requests?

**Answer:** No. Health paths do not exercise DB/auth/business code; compare route/method/tenant/dependency. Never send live transaction-creating POSTs as tests.

### Exercise Q — QUIC vs. TCP

**Prompt:** HTTP/3/QUIC UDP 443 fails while HTTP/2/TCP 443 passes, both possibly over IPv6. Why not conclude IPv6 family is broken?

**Answer:** Transport, edge, and protocol differ. Compare `family × transport × IP/PoP` and UDP firewall/QUIC logs; TCP SYN does not test QUIC.

### Exercise R — Biased Sampling

**Prompt:** Logs capture 100% of 5xxs but 1% of 2xxs. Can population error rate be computed as `5xx_lines/all_lines`?

**Answer:** No. Use unsampled counters or calibrated sampling weights; otherwise report only the rate within the sample.

### Exercise S — Time Synchronization

**Prompt:** Client log in +07:00 reads 10:20, backend log in UTC reads 03:20. Could these be the same instant?

**Answer:** Yes. Convert UTC/+07:00; still check NTP clock skew, request IDs, and durations. Never join blindly on unsynchronized clocks.

### Exercise T — HTTP 503/UO

**Prompt:** Gateway returns HTTP 503 with Envoy flag `UO`, and backend shows no request. Top suspect?

**Answer:** Proxy upstream overflow/circuit-breaking; inspect pending/active/connection thresholds and backend saturation; 503 wasn't necessarily emitted by the backend app.

### Exercise U — IPv6 PMTU

**Prompt:** IPv6 SYN/small TLS pass yet large payloads stall, with no ICMPv6 PTB reaching the sender. What should you do?

**Answer:** Compare PMTU/MSS, packet sizes, capture completeness, ICMPv6 routing/firewalls, and app limits; do not disable IPv6 before proving a path MTU blackhole.

### Exercise V — IPv6-Only / NAT64

**Prompt:** Only mobile IPv6-only networks fail calling an IPv4 origin. Is the origin's native AAAA definitely broken?

**Answer:** No. Check DNS64 synthetic AAAA, NAT64 gateway, IPv4 literals, and reverse routes; there might not even be a native IPv6 origin.

### Exercise W — Backend AZ vs. Software Revision

**Prompt:** Every Pod in AZ-B fails, yet AZ-B is the only zone running revision r43. Can you conclude AZ-B routing is broken?

**Answer:** Not yet. Compare the same revision in another AZ or r42/r43 in AZ-B (if available), app logs, dependencies, and recent rollouts. Zone and revision are confounded.

### Exercise X — Deciding on Changes Without Sufficient Evidence

**Prompt:** A small cell shows 3/4 errors on IPv6-East; an operator wants to delete the AAAA record globally. Reasonable decision?

**Answer:** Do not change yet. Check IP/PoP/region/backend/revision, gather passive evidence and an approved canary; note high uncertainty at N=4, assess blast radius, approvals, and rollback before any DNS change.

## End-of-Lesson Checklist

1. Recorded **source, FQDN/port, request method, UTC timestamp, and exact symptom**?
2. Separated DNS/TCP/TLS/HTTP/gRPC phases and response origin?
3. Chosen the right statistical unit—**logical request, attempt, or connection**?
4. Reported numerator, denominator, window, and `N/A` when `total=0`?
5. Separated final response from retries and client fallback latency?
6. Checked whether logs/counters are **sampled or unsampled**, deduplicated reporters, and accounted for resets?
7. Assigned **`backend=unknown/not_selected`** for errors occurring before target selection?
8. Captured backend **Pod UID/instance/revision/AZ** rather than just service name/IP?
9. Distinguished user origin, egress, CDN PoP, LB, and backend **region types separately**?
10. Recorded local source IP, post-NAT egress, destination VIP, and backend target IP?
11. Distinguished client-to-edge, edge-to-LB, and LB-to-backend **IP family**?
12. Cross-checked DNS A/AAAA, TTL/cache against actual socket remote IP?
13. Accounted for CDN anycast/PoP/ASN and GeoIP inaccuracies?
14. Compared IPv4/IPv6 from the exact source/host/proxy using permitted probes?
15. When pinning IP, preserved URL hostname/SNI and **TLS certificate verification**?
16. Checked NAT/partner allowlists, source IPs, and bidirectional reply routes?
17. Accounted for LB target health, outlier ejection, and retry redistribution effects?
18. Distinguished old connection C1 from new connection C2, HTTP/2 multiplexing, and QUIC?
19. Checked method/tenant/revision/DB dependencies to avoid misdiagnosing app bugs as network loss?
20. Checked MTU/MSS/ICMPv6 PTB when small payloads pass and large ones fail?
21. Verified whether cache HIT/MISS reached the backend before comparing denominators?
22. Avoided Simpson's paradox and compared within **the same region, time, route, and revision**?
23. Flagged small groups, confidence bounds, and multiple-comparisons traps?
24. Used read-only flow logs/PCAPs from the right interface/namespace with limits and RBAC?
25. Followed security/privacy policy before collecting IPs, traces, payloads, or credentials?
26. Built controls changing **one variable** while holding others fixed?
27. Bounded synthetic probes without creating DDoS/rate-limit spikes or live writes?
28. Documented **observed / hypothesis / not proven** and proposed the next measurement?
29. Secured owner, impact assessment, approval, canary, and rollback before modifying DNS/LB/routes/IPv6?
30. Post-approved-change, re-measured **both the affected subset and global SLO**, checking for regressions elsewhere?

## Key Takeaways

**Intermittent failures must be grouped by the actual conditions of each request, never dismissed as "the network is flaky."** Use the exact logical request or upstream attempt as your unit; compute failed/total within the same window; join backend instance/revision, region type and observation point, post-NAT source/actual destination IP, and **per-leg IPv4/IPv6 family**. Verify DNS, CDN/anycast, LB selection, connection reuse, return routing, TLS/SNI, and application dependencies before assigning cause. A low global error rate, a single passing `curl`, or a passing backend health check **does not disprove** a severely failing subgroup. The strongest conclusion rests on clear evidence, denominators, controls, and stated limits—modify configuration only after the hypothesis is verified and backed by owner, canary, and rollback.
