# Evaluating Load Balancers, Health Checks, and Multi-Zone Distribution

## Lesson Objectives

This lesson belongs to the **Cloud Networking** chapter of the **NETWORK_TROUBLESHOOTING** module. Its focus is **evaluating the actual state and behavior of load balancers (LBs), health checks, traffic distribution across availability zones/regions, and failover mechanisms**, isolating failure points from evidence. An HTTP 503, a target reporting `Unhealthy`, or uneven traffic across zones is insufficient on its own to declare a root cause.

The **NETWORK_TROUBLESHOOTING** module builds a workflow moving from symptoms and blast radius to DNS, IP, routing, TCP, TLS, and HTTP/gRPC—using measurements, logs, and packet captures to isolate causes instead of modifying infrastructure by guesswork. Examples use general terms alongside observation commands for **AWS, Google Cloud, and Azure**; exact balancing algorithms, zone policies, status codes, probe source IPs, log schemas, and fail-open behaviors **depend on LB type, tier, version, and provider**. Never treat examples as universal cloud defaults.

After this lesson, you will be able to:

- Distinguish **L4 TCP/UDP** from **L7 HTTP/HTTPS/gRPC** LBs, frontend listeners, routing rules, backend pools/target groups, target health, and connection legs.
- Trace DNS/GSLB/CDN/WAF → frontend LB → backend across VPC/VNet/subnets/routes/security policies, pinpointing a timeout or response code to the exact hop.
- Separate **LB health checks** from application readiness/liveness, synthetic user probes, monitoring/canaries, and actual request handling.
- Read `protocol/port/path/Host/SNI/expected status`, healthy/unhealthy thresholds, probe intervals, timeouts, grace/draining, and target registration.
- Evaluate **intra-region cross-zone distribution** separately from **cross-region steering**, cross-zone balancing, zonal endpoints, region evacuation, and DNS TTLs.
- Understand weighted routing, affinity/stickiness, connection pooling, HTTP/2 multiplexing, long-lived connections, slow start, and how capacity changes shift traffic shares.
- Estimate **unhealthy detection times, single-zone-loss resilience, shifted load on surviving zones, and expected variance under weighted routing**.
- Compare metrics/logs across **LB, listener/rule, target/backend, availability zone, region, HTTP status emitter, and time window**.
- Use read-only observation CLIs alongside `dig`/`curl --resolve`/`openssl s_client`/`tcpdump` when authorized, without equating probe behavior with client datapaths.
- Distinguish issues caused by Security Groups/NSGs/NACLs, NAT, WAF, routing, frontend/upstream TLS, backend readiness, and return paths.
- Write reports separating **Observed / Inferred / Unknown**, with discriminating tests, change owners, rollbacks, and positive/negative verification.

> **Principle:** A target reporting Healthy **does not mean every user request succeeds**; an Unhealthy target **does not prove the application is dead**; one region returning 200 OK **does not prove failover works with adequate capacity**.

## 1. Opening Scenario: Same DNS, Different Results for Users in Two Areas

`api.example.test` runs behind a public load balancer fronted across three availability zones in one cloud region. Near a new release deployment:

- Clients in network A get HTTPS 200 with 80 ms latency.
- Clients in network B intermittently get 502/503 or timeouts.
- The overall cloud console shows the LB active; 2/3 of target groups are Healthy.
- In `az-b`, most targets are Unhealthy because health checks return 404.
- Region-wide dashboards still show high 200 counts, yet backends in `az-a` are overloaded.
- An engineer sees `az-c` handling more requests than `az-a` and concludes the LB is "balancing unevenly."

Multiple phenomena may be happening at once:

1. The LB has distinct listeners/health checks per target group/rule.
2. Probes hit `/healthz`, removed after deployment, while the app still serves `/v1` normally.
3. Backend targets are healthy, yet health checks use the wrong port, HTTP Host, or TLS SNI.
4. Client DNS/IPv6/edge routes to a **different LB or region**.
5. Cross-zone routing is restricted or one zone is excluded from serving.
6. Some targets are deregistering/draining, autoscaling, or not yet ready.
7. Balancing algorithms and keepalive distribute **connections** differently from **HTTP requests**.
8. Session affinity or HTTP/2 streams concentrate traffic onto a subset of targets.
9. One zone goes unhealthy and the remaining two lack capacity; 5xx reflects spillover overload.
10. HTTP 502/503 can originate from the LB, reverse proxy, or app—status codes alone don't distinguish them.
11. The LB is regional, while app dependencies (DB/global DNS) sit in another region.
12. Security rules allow client traffic yet **block health-check sources**, causing false unhealthiness.

**Investigation goal:** identify **which client → which frontend/VIP → which listener/rule → which target/backend/zone → which real protocol/port → where response/timeout occurs**, plus health state at that exact moment.

## 2. LB Architecture: L4, L7, Control State, and Datapath

### 2.1. Concepts and Terminology

| Concept | Practical definition | Key reminder |
|---|---|---|
| **Frontend** | VIP/hostname/anycast endpoint and listener port/protocol clients call | DNS returning hostname/IP does not prove TCP/TLS listener is serving |
| **L4 LB** | Forwards by TCP/UDP/flow and network attributes | Typically cannot inspect HTTP Host/path/status; source-IP handling varies by mode |
| **L7 LB** | Reverse proxy speaking HTTP/HTTPS; routes by Host/path/headers, TLS, HTTP/2/gRPC | Client→LB and LB→backend are usually **two connections** |
| **Target group / backend pool / backend service** | Set of addresses/instances/Pod endpoints the LB may pick | Registered backend does not equal Healthy/eligible |
| **Health check / probe** | Periodic check from provider-managed locations to target/endpoint | Not identical to a real customer request |
| **Routing rule** | Selects backend pool by port/host/path/method/header or supported conditions | Before checking target health, verify **which rule matched** |
| **Control state** | Config/status from APIs, controllers, and policies | "Object exists in console" doesn't prove dataplane synced |
| **Data path** | Live packets/client requests traversing the system | Needs logs/flows/packets to confirm actual path |

Common examples: **AWS Application Load Balancer (ALB)** is L7, **AWS Network Load Balancer (NLB)** is L4; **Google Cloud Application Load Balancer** and **Network Load Balancer** offer multiple deployment modes; **Azure Standard Load Balancer** is L4, **Azure Application Gateway** is L7, and **Azure Front Door** provides edge/global routing. Sharing the label "LB" never guarantees identical health-check, cross-zone, NAT, TLS, or affinity behavior.

### 2.2. Conceptual Path Diagram

```mermaid
flowchart LR
    C["Client<br/>DNS / IPv4-IPv6 / SNI"] --> G["DNS / Global traffic steering<br/>CDN / WAF if present"]
    G --> F["LB frontend / VIP<br/>Listener TCP / TLS / HTTP"]
    F --> R["Listener rule / routing<br/>Target group / backend pool"]
    R --> B1["Backend AZ-a<br/>Service / Pod / VM"]
    R --> B2["Backend AZ-b<br/>Service / Pod / VM"]
    R --> B3["Backend AZ-c<br/>Service / Pod / VM"]
    H["LB health-check agents"] -. "Independent probes" .-> B1
    H -. "Independent probes" .-> B2
    H -. "Independent probes" .-> B3
    M["Control API / Monitoring"] -. "State & logs" .-> F
```

This diagram shows logical relationships only. LBs can run multi-node per zone, managed proxy pools, anycast edges, software dataplanes, or direct server return—never assume every request traverses a single proxy instance. Health checkers may run from distributed locations, and LB behavior when zero targets are Healthy **depends on the provider**.

### 2.3. Three Questions Never to Merge

- **Is configuration active?** Have LB listener/rule/backend associations, target registrations, zone settings, and policies reconciled?
- **What does the health checker see?** Which address/port does it probe, what does it receive, when, and with what status reason?
- **What does the client request experience?** DNS/VIP, TCP/TLS/HTTP, target selection, upstream outcome, request ID, and return path.

An `Active` LB API state and Healthy targets do not prove all three hold.

## 3. Two Connections, Four Addresses, and Source-IP Differences

### 3.1. An L7 Reverse Proxy Has Two Legs

```text
Client 10.10.1.15:51500 -> LB VIP 198.51.100.80:443
                            [frontend TCP/TLS/HTTP]
                       LB -> Backend 10.30.2.15:8080
                            [upstream TCP or TLS/HTTP]
```

At an L7 LB, TCP sequence numbers, source IPs/ports, TLS SNI/trust, and timeouts can differ between the two legs. Client `TcpTestSucceeded=True` or TLS handshake success proves only the frontend leg **in that test**; the backend can still be blocked by NetworkPolicies/NSGs/SGs, lack a listener, or return 503.

### 3.2. L4 May Preserve Source or Perform SNAT

An L4 LB may forward flows while **preserving original client source IPs** or applying source translation depending on product/configuration, backend type, protocol, and path. Never classify all L4 LBs as "two-leg TCP proxies" or "always source-preserving"; dataplanes vary across flow forwarding, kernel/network virtualization, and proxy modes.

**Data to record at each point:**

```text
Client seen : clientIP:ephemeral -> frontendIP:443
LB front    : clientIP:ephemeral -> VIP:443
LB back L7  : proxySourceIP:ephemeral -> backendIP:8080
LB back L4  : clientIP or translatedIP -> backendIP:port
Target log  : actual TCP peer IP, XFF/Forwarded if trusted
```

`X-Forwarded-For`, `Forwarded`, and PROXY protocol (where supported and configured on LB and backend) carry original client info, **yet are not the actual socket peer IP**. Backends should trust headers only from trusted proxies; clients can spoof headers if trust chains are unguarded.

### 3.3. NAT, Ports, and Stateful Return Paths

NLB/VIPs, reverse proxies, NAT Gateways, inter-zone firewalls, and return routing can alter source/destination tuples. When capturing on both ends, never apply a single BPF filter using the raw client IP/port everywhere. With stateful firewalls/conntrack, replies returning on a path without matching state can drop even though forward SYN reached the target.

### 3.4. Do Not Conflate Client-IP Metrics with Backend Target Counts

"RequestCount by client source" and "backend request count" can diverge due to retries, WAFs, edge-generated 4xx, or response caching. An HTTP 200 served by a CDN **may never reach the LB/backend**. One client request may trigger multiple upstream retries while the client sees one final status.

## 4. Distinguishing Availability Zones, Regions, and Global Edge

### 4.1. Distinct Failure Domains

- **Availability Zone (AZ/zone):** a relatively independent deployment domain inside a cloud region. Zone counts and name-to-physical mappings vary by cloud and account.
- **Region:** a broader geographical area containing zones. A regional LB spans zones, yet does not automatically fail over **between regions**.
- **Global/edge LB, CDN, or DNS steering:** routes users across multiple regions/backends by health, policy, geography, or latency depending on service.
- **Node/instance/Pod:** a narrower failure domain inside a zone that can knock out one target while the zone stays healthy.

Never write "region/zone" loosely as "area" in reports: specify **zone loss** vs. **region loss**, and whether the LB is regional or global.

### 4.2. Region vs. Zone

```text
Region R1:
  Regional LB
    Zone R1-A: targets A1, A2
    Zone R1-B: targets B1, B2
    Zone R1-C: targets C1, C2

Region R2:
  Separate regional LB + separate targets

Global DNS/edge traffic steering (if present):
  selects R1 or R2 by policy/health
```

A healthy regional LB in R1 does not ensure R2 works or that global DNS steered traffic. A single zone outage requires LB rerouting inside R1; an entire region outage requires updating DNS/edge steering, data, and capacity in R2.

### 4.3. One Hostname Can Route Along Multiple Paths

Geo-DNS, anycast, regional edges, IPv4/IPv6, recursive resolver caches, and CDNs can give two clients different IPs/backends. Whenever reporting "I tried the hostname and got 200," record the **actual resolved IP, IP family, client region/network, and timestamp**.

### 4.4. Zone Names Are Not Universal Across Providers or Accounts

Labels like `us-east-1a`, `europe-west1-b`, and `zone 1` are provider labels; never infer shared topology or ordering. Even identical AZ labels can map to different physical AZs across AWS accounts. Use **provider-reported region IDs, zone IDs, and target IDs** for correlation rather than inferring physical co-location from strings.

## 5. Health Checks: The LB's Probe, Not a User Request

### 5.1. Active vs. Passive Health

**Active health checks:** the LB/probe service periodically probes targets per protocol/port/path and compares results against thresholds. Some systems also use **passive/outlier detection** on live traffic errors. Mechanisms can combine or differ by provider/LB type.

A target marked Healthy by active probes does not guarantee every user request succeeds, because the health endpoint may return 200 without testing databases, authorization, downstream TLS, or real payloads. Conversely, a target marked Unhealthy can stem from a wrong **probe path, Host, TLS, SG/firewall, or threshold** while the app still serves live traffic.

### 5.2. Fields to Inspect on Health Probes

| Field | Illustrative example | If wrong, can cause |
|---|---|---|
| Protocol | TCP, HTTP, HTTPS, gRPC | TCP OK while HTTPS handshake/HTTP endpoint fails |
| Destination IP/port | target IP:8080, host listener:443 | Probe hits port with no listener |
| Request path | `/ready` or `/healthz` | HTTP 404 instead of 200 after deploy |
| Method | GET/HEAD per provider/tool | Endpoint allows only GET; HEAD gets 405 |
| HTTP Host/:authority | expected hostname or IP | Virtual host returns 404/421; app rejects |
| TLS SNI | backend hostname | Wrong cert/vhost if SNI absent/mismatched |
| Certificate validation | Trust/SAN per provider feature | Don't assume probe validates certs like a browser |
| Expected matcher | 200 or permitted range | App returns 204 while matcher expects 200 |
| Interval/timeout | 10 s / 3 s | Too short during startup/GC/queues |
| Healthy/unhealthy thresholds | 2 successes / 3 consecutive failures | Flapping, slow detection, or slow recovery |
| Probe source/network | Provider probe IP ranges/security tags | SG/NSG/NACL/firewall allows clients yet blocks probes |
| Draining/registration | New target, deregistering | Traffic behavior differs by lifecycle state |

**Note:** Not all LBs expose every field above. A TCP-only check verifies only TCP connection establishment (per provider semantics), not API routes, TLS, or app health. HTTP/HTTPS probes may handle Host, SNI, or certificate trust differently from real clients. Inspect **live probe requests or product/version docs** if a mismatch is suspected.

### 5.3. What Makes a Good Health Endpoint?

A health endpoint controlling **traffic eligibility** should reflect essential readiness while staying fast and lightweight, avoiding heavy DB queries on every probe:

- **Liveness:** should the process be restarted (in platforms supporting liveness probes)?
- **Readiness:** is the instance able to serve requests per design?
- **Deep/synthetic check:** exercises business paths end-to-end; run at suitable cadence and permissions.
- **LB health check:** needs a target the LB can reach matching readiness semantics, not necessarily identical to liveness or full business checks.

Database dependency pitfall: checking every downstream dependency inside `/ready` can eject the entire fleet from the LB during a single dependency blip, widening the outage. Only the app/availability owner should decide readiness depth and degradation behavior.

### 5.4. Do Not Expose Health Endpoints Publicly Just for LB Probes

Probes may originate from provider IP ranges, service tags, or internal health-checker nodes distinct from clients. Security Groups/NSGs/firewalls should allow only **trusted probe sources** per service and current guidance—never open `0.0.0.0/0` or bypass WAF across the entire listener just to make health checks pass.

### 5.5. Probe Results Need Both Reason and Timeline

```text
target              = 10.30.2.15:8080
zone                = az-b
probe_protocol      = HTTP
probe_path          = /healthz
probe_host          = 10.30.2.15:8080 (illustrative)
expected_status     = 200
observed            = 404
status              = Unhealthy
reason              = HealthCheckResponseCodeMismatch (illustrative)
last_transition     = 09:10:35 ICT
deployment_version  = api-v2
```

Do not treat illustrative reason codes as a shared schema across AWS/GCP/Azure. Probe status updates can lag behind requests; record **status timestamp**, rollout time, and interval/timeout.

## 6. Health Thresholds, Intervals, and Failure Detection Time

### 6.1. Definitions

- **Interval `I`:** scheduled spacing between probes per implementation.
- **Timeout `T`:** wait limit for a single probe to finish.
- **Unhealthy threshold `U`:** failed checks required under provider counting before ejecting a target.
- **Healthy threshold `H`:** successful checks required to restore a target to service.
- **Propagation lag:** non-fixed time for LB control/data planes to apply and distribute state changes.
- **Initial state/warm-up:** newly registered targets may follow distinct evaluation rules rather than waiting `H` recovery cycles.

### 6.2. Approximate Calculation Example

Suppose:

```text
Probe interval:  I = 10 seconds
Timeout:         T = 3 seconds
Unhealthy count: U = 3 consecutive failed checks
Healthy count:   H = 2 consecutive successful checks
```

Under a uniform schedule without parallel probes where failures register at the next probe, three failed results span roughly **two intervals between the first and third failure**. From actual failure onset, detection time is approximately **20–30 seconds plus probe completion time and propagation**, depending on initial phase, timeout counting, and scheduling.

Never treat a fixed formula `I × U` as a hard SLA. Probes can run from multiple nodes concurrently with varying timeout accounting, initial states, interval jitter, and control-plane lag; providers do not guarantee ejection at an exact hand-calculated second.

### 6.3. Threshold Trade-Offs

| Configuration | Advantage | Risk |
|---|---|---|
| Short interval, low `U` | Detects failing backends fast | Flapping from GC/latency spikes/transients |
| Long interval, high `U` | Tolerates brief blips | LB keeps routing to broken backends longer |
| Low `H` | Restores recovered backends fast | Traffic returns before warm-up completes |
| High `H` | Avoids admitting unstable targets | Prolongs reduced-capacity window |
| Short timeout | Reacts fast to hung endpoints | False unhealthy under brief load spikes |
| Long timeout | Absorbs transient latency | Slow detection of partial failures |

Tuning intervals/thresholds across thousands of targets can significantly raise probe request volume. Never tweak production settings solely because a dashboard looks "flappy" without inspecting actual latency/error distributions.

### 6.4. Multiple LB Nodes Can Observe Health Differently

Health checkers distributed across zones/nodes may reach backends via different network paths. A target might be reachable from probe A yet unreachable from probe B; aggregate healthy counts and target statuses can reflect provider-specific rules. Check **probe sources/locations, failure reasons, and backend logs** where supported rather than relying on a single `curl` from a bastion.

## 7. "Healthy," "Unhealthy," "Draining," "Unused": Understanding Lifecycle States

### 7.1. States Are Not Identical Across Providers

| State group | Typical meaning | Do not infer |
|---|---|---|
| **Healthy/Available** | Probe/policy passes per LB to receive traffic | Every app path/identity is healthy |
| **Unhealthy** | Failure threshold/matcher condition tripped | VM/Pod is dead or DNS is broken |
| **Initial/Registering** | Target registering/warming up/awaiting probes | Target will definitely turn Healthy soon |
| **Draining/Deregistering** | LB pulling target out of rotation or finishing old flows | Zero active connections remain |
| **Unused/Disabled/Not in use** | Target group/zone/listener registration not eligible | Backend is unhealthy |
| **Unknown** | Insufficient state/visibility or different resource mode | Cannot tell healthy vs. unhealthy |

Providers use distinct status codes and may merge or differentiate states. Always separate **registered target**, **eligible target**, **healthy target**, and **target chosen by the active rule**.

### 7.2. Newly Added Targets Are Not Immediately Ready for Full Load

A scaled-out instance may register before finishing config bootstrap, cache warm-up, or health probes (`Initial`). Becoming ready before warm-up can trigger latency/5xx spikes under sudden traffic. Some LBs offer **slow start/ramp-up** or equivalents; options and algorithms depend on product and target type.

### 7.3. Draining Is Not "Instant Cutoff"

During deployments/cutovers, a deregistered backend may keep serving **in-flight requests/long-lived connections** until the drain timeout expires, depending on LB features. Never equate the moment a target turns Unhealthy with zero packets reaching it. Terminating targets before draining finishes causes client resets/502s. Inspect `deregistration delay` / connection-draining behavior and time-aligned logs.

### 7.4. Fail-Open and Fallback When All Targets Are Unhealthy

Critical pitfall: **not every LB returns 503 when 0 targets are healthy**. Some LB types/implementations support **fail-open**: when all targets in the evaluation scope turn unhealthy, the LB may still forward traffic to them. Others return 503, select a fallback pool, use healthy targets in another zone, or close connections.

Therefore:

- "0 healthy targets yet the backend still gets requests" **does not prove the cloud console is wrong**.
- "No healthy targets" alone does not prove the LB will emit one fixed status code.
- Consult docs for the **exact provider/product, enabled zones, target groups, and failover policies**.
- Never intentionally break all targets in production to test fail-open behavior.

## 8. Backend Registration, Service Readiness, Deployment, and Auto Scaling

### 8.1. Registration Does Not Equal Readiness

A VM/Pod/instance may be registered in a backend pool while:

- The process isn't listening on the right IP/port.
- The health endpoint/Host or TLS SNI mismatches.
- DB migrations, startup tasks, or cache warm-up haven't finished.
- Security rules block only probes or the upstream leg.
- Targets are disabled by zone/rule/feature.
- Scale sets / Auto Scaling Groups launched instances whose bootstrap failed.
- Pod readiness diverges from LB health checks.

Identify **who registers backends**: instance group, target group, NEG, Kubernetes cloud controller/Ingress, container platform, or manual scripts. Never alter LB health checks if the root issue is an app binding only loopback.

### 8.2. Named Ports and `targetPort` in Containers/Kubernetes

A backend service may map node/instance ports or direct Pod `IP:port` endpoints. If Service port `8080` forwards to container port `9000`, LB health checks must target the **actual receiving port** per deployed config—never assume probes hit public port `443`.

In Kubernetes, inspect:

```bash
# Read-only if cluster and namespace are authorized.
kubectl -n shop get service orders-api -o yaml
kubectl -n shop get endpointslice \
  -l kubernetes.io/service-name=orders-api -o yaml
kubectl -n shop get pods -l app=orders-api -o wide
```

`shop` and `orders-api` are illustrative. Cloud LB health checks may evaluate nodes/Pods differently from cluster liveness/readiness; never treat `kubectl get pods Ready` as proof the cloud LB marks the target Healthy.

### 8.3. Rollout and Deregistration on One Timeline

```text
T0 Deployment adds new backends
T1 Targets registered (Initial)
T2 App begins listening on /ready
T3 Health checker passes H/initial criteria
T4 LB admits targets to traffic; ramp-up needed
T5 Old backends begin Draining
T6 Existing connections/requests drain down
T7 Old backends terminated
```

This ordering is an **ideal template**, not an orchestrator guarantee. Terminating at T5 before long-lived connections drain produces 502/RST even while post-T7 backend health looks green. Correlate events across deployment, controller, LB, and targets.

### 8.4. Graceful Shutdown Must Align with Timeouts

Compare app shutdown grace period, LB deregistration delay, reverse proxy upstream idle timeout, HTTP keepalive, and gRPC stream lifetimes. Killing the app faster than LB drain drops in-flight requests. Setting drain excessively long delays capacity release; measure rather than setting "as long as possible."

## 9. L4: TCP/UDP Flow Balancing and Health-Check Limits

### 9.1. Flow-Based Distribution

Many L4 load balancers balance by **connection/flow** using the 5-tuple (source/dest IPs, ports, protocol) or another hash/policy; one gRPC/TCP connection can carry thousands of calls while L4 sticks it to one backend. Uneven request counts per backend **do not prove L4 LB misbalancing** if connections or bytes per connection differ.

```text
Client A -> 1 TCP connection -> 10,000 HTTP/2 RPCs -> Backend B1
Client B -> 500 TCP connections -> 500 short requests -> Backends B2/B3
```

A "50/50 connection split" does not produce a "50/50 request split" here. Track **connections, active flows, bytes, requests, and duration** together.

### 9.2. UDP Differs from TCP

UDP lacks SYN/SYN-ACK handshakes; an L4 LB's health check may use a different protocol from real backend traffic (depending on feature), and UDP flow tracking/timeouts differ from TCP. Never use `Test-NetConnection TCP/443` to claim QUIC/UDP/443 is healthy.

### 9.3. Source IP and PROXY Protocol

Some NLB modes preserve client source IPs; others apply SNAT or PROXY protocol. PROXY protocol prepends metadata to the connection when both LB and backend support and enable it, yet an app unaware of PROXY headers will parse the prefix bytes as invalid HTTP/TLS → resets, 400s, or handshake errors. Never turn on Proxy Protocol in production just to "see client IP" without verifying backend listener support.

### 9.4. TCP Health Checks Verify Only Connectivity

If a target accepts TCP/443 yet:

- serves an expired TLS certificate,
- requires mTLS that LB probes do not supply,
- returns HTTP 500 on the main API, or
- returns gRPC `UNAVAILABLE` due to a dependency,

the **TCP check can still report Healthy**. That is no contradiction—the probe checks a lower layer.

### 9.5. NLB Passthrough vs. TLS Termination

L4-oriented LBs may support TCP passthrough, TLS listener termination, or proxy protocols depending on type. If clients complete TLS directly with the backend via passthrough, the presented cert is the backend's; if the LB terminates TLS, the upstream leg may use separate TLS or plaintext per config. Do not project L7 ALB TLS assumptions onto every NLB.

## 10. L7: Host/Path Rules, TLS, Upstream Protocol, and HTTP/gRPC

### 10.1. One Hostname Is Not Enough to Identify the Backend

```text
https://api.example.test/v1/orders -> orders-target-group
https://api.example.test/v1/admin  -> admin-target-group
https://api.example.test/health    -> edge-generated 200 (service-dependent)
```

These paths are illustrative. A `/health` endpoint may hit a default backend rather than the `/v1/orders` target group, giving 200 on probes while the real API returns 503. Check **matched listener rule/priority, host/path/header conditions, and selected target group**.

### 10.2. Frontend TLS and Backend TLS Are Two Separate Legs

```text
Client --TLS (SNI api.example.test)--> LB:443
LB --HTTP:8080 or TLS:8443--> Backend
```

Frontend trust chain/SAN/expiry/ALPN differ from backend SNI/CA/mTLS. Client handshake success does not rule out upstream TLS errors. Backend HTTPS health checks may also be configured by providers **not to validate certs like production browsers**, depending on product; green health does not prove a valid backend trust chain.

### 10.3. Verifying Exact SNI and Host While Pinning an IP

```bash
# VIP is documentation-only; replace with an authorized IP.
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/orders

openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
```

`--resolve` overrides DNS only for this test while preserving the **URL hostname** for Host/SNI and hostname verification. `curl -H "Host: api.example.test" https://198.51.100.80` **is not equivalent** when TLS SNI/validation relies on the URL hostname. `openssl -verify_hostname`/trust behavior depends on OpenSSL version and trust store; note tool version and error details rather than bypassing with `curl -k`.

### 10.4. HTTP Status Codes and Their Emitters

- **404:** LB default rule, WAF/routing, backend app, or path rewrite.
- **421:** Misdirected Request when authority/SNI/connection context mismatch.
- **429:** Rate limit at edge/WAF/app.
- **502:** Usually LB/proxy hitting upstream reset, TLS/protocol error, or invalid response.
- **503:** No eligible healthy targets in some implementations, overload, or backend returning 503 itself.
- **504:** Proxy/backend timeout at some leg; TCP may connect while responses lag.

Never assign root cause from the HTTP status code alone. Inspect **LB-generated vs. target-generated status metrics**, matched rule/target group, upstream target status, access/error logs, and request IDs where supported.

### 10.5. HTTP/2, gRPC, and Idle Timeouts

HTTP/2 multiplexes many requests onto one connection; routing may occur per request or per connection depending on LB/proxy. gRPC statuses sit in trailers (e.g., `grpc-status=14`) and deadline metadata; **HTTP/2 status 200 does not guarantee RPC success**. Failures after idle gaps may reflect LB/backend keepalive timeouts or expired NAT state rather than health-check thresholds. A backend returning HTTP 200 on health checks might still lack gRPC/h2c/ALPN support.

## 11. Distribution Algorithms and Counting Differences

### 11.1. Common Distribution Algorithms

- **Round robin:** cycles across eligible targets per LB rules, affected by connection reuse, retries, and target changes.
- **Least outstanding requests/connections:** picks targets with fewer pending/active units per provider definition.
- **Weighted round robin / weighted target groups:** directs approximate shares rather than strict per-request ratios.
- **Random / consistent hash:** hashes or randomizes; affected by stickiness, keys, and target membership.
- **Latency / locality-based:** prefers closer/lower-latency endpoints per policy and region/zone awareness.
- **Affinity / stickiness:** pins a client/session to a backend, skewing request counts when client traffic varies.

Never assume a single algorithm across all AWS ALB/NLB/GCP/Azure SKUs; inspect **effective algorithm, stickiness state, cross-zone policy, and health eligibility**.

### 11.2. Is 0% Canary Hits in 20 Requests Abnormal?

Suppose a router independently picks `v2` with probability 10% for requests matching the rule:

```text
p(v2) = 0.10
n = 20 independent requests
P(no request to v2) = 0.90 ^ 20 ≈ 0.1216 = 12.16%
```

Seeing zero `v2` hits across 20 requests has ~12% probability—**insufficient proof** canary weights are broken. Note that this math assumes independent trials with `p=0.1`; session stickiness, connection-pool routing, retries, sticky cookies, or a different rule matching break independence.

### 11.3. Do Not Equate Requests, Connections, and Bytes

| Metric | If skewed, possible reasons |
|---|---|
| `RequestCount` | One client generates heavy requests; retries |
| `ActiveConnections` | HTTP/2/gRPC stream reuse, long-lived TCP |
| `NewConnections` | Keepalive, NAT flows, sticky clients |
| `ProcessedBytes` | Large streaming/downloads, video/files |
| `TargetResponseTime` | Backend saturation/cache warm-up |
| `HealthyTargetCount` | Target lifecycle/zone/probe, not traffic weight |
| `4xx`/`5xx` count | LB/WAF-generated vs. target-generated, retries |
| `SelectedTarget`/`UpstreamAddr` | Routing rules, affinity, health-eligible targets |

Compare over the **same time window**, same listener/target group, same **eligible pool**, and **actual eligible requests**. Never use total LB requests as the denominator for a target group serving only `/v1/orders`.

### 11.4. Weighted Target Groups Can Skew Zone Splits

An LB may balance across listener rules and target-group weights first, then pick targets inside each group. If target groups differ in zonal distribution, **aggregate zonal traffic** will not be 1/3 per zone even when group weights work accurately. Separate **rule → group → target → zone**.

## 12. Evaluating Distribution Across Availability Zones

### 12.1. Measure Eligible Capacity Before Judging Traffic Ratios

A three-zone LB does not automatically have equal backends per zone:

```text
AZ-a: 3 targets; 500 RPS/target at SLO -> 1500 RPS
AZ-b: 2 targets; 500 RPS/target at SLO -> 1000 RPS
AZ-c: 1 target ; 500 RPS/target at SLO ->  500 RPS
```

Total illustrative capacity is 3,000 RPS, yet zonal capacity is **1,500 / 1,000 / 500**. Splitting requests 1/3 per zone without cross-zone forwarding overloads `az-c` even though traffic looks "balanced." Balancing evenly across equal-capacity targets yields roughly **50% / 33% / 17%** per zone, which fits better.

In reality, factor in per-request cost, latency, CPU/concurrency, retries, cache locality, quotas, and bandwidth. "500 RPS/target" is only a sample SLO-sustainable rate, not a fixed guarantee for any VM/Pod.

### 12.2. Verify Cross-Zone Load Balancing Per Product

- **Cross-zone enabled:** LB frontends/nodes in zone A can select eligible targets in zones B/C within datapath/config limits.
- **Cross-zone disabled/restricted:** may route only to local-zone targets or prefer the local zone per implementation.
- **Skew even when enabled:** sticky affinity, weighted pools, locality routing, backend health, capacity, and HTTP/2 connection reuse.
- **Cross-zone may add latency and data-transfer fees** depending on cloud, pricing, and config; never assume zero cost or fixed overhead.

Never infer "cross-zone on" from `HealthyTargetCount` or "cross-zone off" from a request chart. Read **effective load-balancer attributes**, target group/backend selection, and where traffic is actually served.

### 12.3. Frontend Zone Is Not Backend Zone

A request hitting an `az-a` LB node can be forwarded to an `az-c` backend. "Requests on frontend zone A" and "requests served by backends in zone A" have different denominators.

```text
frontend_zone | selected_backend_zone | listener/rule
target_group  | target_id/IP          | request_count
connections   | bytes                 | healthy_eligible_capacity
time_window   | response_source       | backend_latency
```

If provider access logs omit backend zone, join target ID/IP with time-aligned inventory. Never infer a backend's zone from its IP prefix unless network addressing strictly guarantees it.

### 12.4. Cross-Zone Requires Both Forward and Return Paths

Allowing zone-B target selection does not guarantee TCP connects succeed. Check route tables/peering/firewalls along the datapath, SG/NSG/NACL/NetworkPolicy, actual LB source IP, NAT/conntrack, and return path. Health probes may run from different locations than client-facing LB nodes; a Healthy probe does not prove every cross-zone client path to that endpoint works.

## 13. Calculating Resilience When One Zone Fails

### 13.1. Three Balanced Zones at 3,000 RPS

```text
Normal:
  AZ-a: 1000 RPS
  AZ-b: 1000 RPS
  AZ-c: 1000 RPS
  Total: 3000 RPS

AZ-b lost, unchanged demand, steering succeeds:
  AZ-a: 1500 RPS
  AZ-b:    0 RPS
  AZ-c: 1500 RPS
```

Each surviving zone must absorb **50% more load** than normal. If per-zone capacity equals 1,500 RPS with no other bottlenecks, in a balanced setup the system tolerates losing one zone only if normal per-zone utilization stays at or below **2/3 capacity**.

### 13.2. Necessary Condition Formula

Let `L` be total peak load and `C_i` be per-zone SLO capacity. To survive the loss of **any** zone `k`, the necessary condition in an additive capacity model is:

```text
For every zone k:
    SUM(C_i for i != k) >= L

Example:
  L=3000 RPS
  C_a=C_b=C_c=1500 RPS
  Remaining after any one-zone loss = 3000 RPS
```

This is **not a sufficient condition**: the LB must actually steer traffic, dependencies/databases must scale accordingly, app replicas must be distributed, and caches/identity/storage/quotas/networks must hold. If cross-zone forwarding is restricted, surviving capacity cannot automatically serve all frontend zones.

### 13.3. Example: Health Green Yet Capacity Short

If per-zone capacity is only **1,200 RPS**, losing AZ-b leaves:

```text
Remaining capacity = 1,200 + 1,200 = 2,400 RPS
Incoming demand    = 3,000 RPS
Deficit            = 600 RPS (20% of requested capacity)
```

Lightweight health endpoints can stay 200 while real app requests queue, time out, or return 5xx under overload. **Two Healthy zones do not mean failover meets SLO.**

### 13.4. Autoscaling Is Not Instantaneous

Adding targets requires load detection, provisioning, startup, image pulls, cache warming, readiness/health probes, and LB registration. Sudden traffic shifts after a zone loss can overwhelm backends before scale-out completes. Check pre-warmed headroom, scaling quotas, remaining provisionable zones, and bootstrap latency.

### 13.5. Uneven Distribution Can Be Intentional

If zones use differing instance sizes, weighted groups, session affinity, or zone-aware caches, a non-1/3 split is not a bug. Evaluate **eligible capacity × load × latency/errors** for the same listener/rule rather than judging "fairness" by chart shape alone.

## 14. Zone Loss and Zone Evacuation: Avoid Changing the Wrong Layer

### 14.1. Three Types of "One Zone Failing"

1. **Backend application failure:** targets in one zone return 500/timeouts while host/network in that zone stay healthy.
2. **Backend path failure:** probes/LB nodes cannot reach targets even though the app is listening.
3. **Frontend zone/network failure:** clients steer to an LB endpoint/node in an impaired zone, even while targets in other zones remain healthy.

Each requires its own test. A direct `curl` from a bastion to a Pod is not equivalent to an LB active health check from another location.

### 14.2. Per-Zone Snapshot

```text
LB enabled AZs          : az-a, az-b, az-c
Registered targets      : 2, 2, 2
Healthy eligible        : 2, 0, 2
Frontend request split  : 30%, 40%, 30%  (if reported)
Backend request split   : 50%,  0%, 50%  (if steering works)
Backend p95             : 90ms, N/A, 150ms
Error rate              : 0.2%, N/A, 2.5%
```

These numbers are hypothetical. If backend requests shifted 50/0/50 while p95 and error rates climb in surviving zones, **traffic steering worked yet N-1 capacity is insufficient**. Do not mark "failover OK" simply because traffic to the failed zone dropped to 0.

### 14.3. Evacuation Requires Owners and Negative Tests

Some platforms support zone shifts/evacuation, target disabling, or LB AZ enablement toggles. Before invoking them:

- Confirm the zone fault via backend health, traffic success, and network paths.
- Verify N-1 capacity, caches, databases, and cross-zone dependencies.
- Understand effects on frontend DNS, in-flight connections, and LB cross-zone behavior.
- Define schedule, blast radius, approval/rollback, and re-introduction plan.
- Measure user success, p95/p99, 5xx, and surviving-zone health.

Never disable AZs/target groups solely because a dashboard turns red; a fleet-wide bad health-check path can masquerade as a zone outage.

### 14.4. Return Paths and Flow State

Targets in zone C may receive SYN yet fail to return SYN-ACK/HTTP responses along a stateful path. When probes and user traffic use different source IPs/paths, Healthy targets can still serve requests flakily. Inspect NAT, routing, stateful firewalls, and asymmetric paths with packet/flow logs before tuning health thresholds.

## 15. Multi-Region Differs from Cross-Zone Failover

### 15.1. Regional vs. Global

- **Regional LB:** serves targets/zones within one region per service type; does not automatically fail over across regions.
- **Global anycast/edge LB, DNS traffic manager, or CDN:** steers clients across multiple regions/backends by policy, health, location, or latency/weights.
- **Having two regional LBs** does not mean global failover exists if DNS/edge steering is unconfigured or the standby region lacks app/data readiness.

### 15.2. Losing a Whole Region Is a Different Problem

```text
api.example.test
      |
Global steering (DNS or global proxy)
      +---- Region R1: regional LB + API + primary database
      |
      +---- Region R2: regional LB + API + standby/replica database
```

Shifting HTTPS requests to R2 does not mean R2 can write data, validate sessions/auth, or reach external dependencies. Check RPO/RTO, replication, primary election, data consistency, secrets/CAs, quotas, and app behavior. Networking confirms the **path to R2**, not business recovery.

### 15.3. DNS TTL Is Not RTO

During DNS-based failover:

- Authoritative TTL is a caching hint, while recursive resolvers, OSes, and apps enforce their own policies.
- Existing TCP/HTTP/2/gRPC connections can stay pinned to the old R1 endpoint.
- Multiple A/AAAA records, split DNS, geo-DNS, negative caching, and IPv6 affect client subsets differently.
- Short TTLs help some clients switch faster, **without guaranteeing all new connections switch within one TTL**.

Anycast/global proxies follow different failover semantics from DNS; never apply one TTL formula across every service.

### 15.4. Recovery Measurement Timeline

```text
T_failure  : Region R1 stops meeting requirements
T_detect   : Health/global traffic manager detects fault
T_steer    : Backend/region routing policy updates
T_client   : Real client cohorts connect to R2
T_tls      : TLS/HTTP/gRPC succeeds in R2
T_business : Auth/session/data/transactions meet requirements
T_recover  : R1 verified ready before receiving traffic again
```

**Business RTO** must be measured to `T_business` per SLO, not stopped at `T_detect`. Track the fraction of clients still hitting R1 and failback behavior when R1 recovers.

### 15.5. Checking Region Health Meaningfully Without Overloading It

TCP/443 accepting in R2 is insufficient if the API cannot talk to the database writer. Conversely, health checks polling every dependency every 2 seconds from hundreds of nodes can cause self-inflicted load or cascades. Design owner-approved health contracts paired with independent synthetic E2E checks and clear degradation rules.

### 15.6. Never Shut Down Production R1 to "Test Failover"

Global traffic steering, DNS records, regional target membership, and app/data failovers carry huge blast radii. Run tests only in approved labs/game-days with capacity pre-checks, rollback, and data-consistency/negative-client checks.

## 16. Multi-Dimensional Metrics to Avoid Being Misled by Aggregate Charts

### 16.1. Signal Groups to Correlate

| Group | Typical signals | Question |
|---|---|---|
| Frontend | TCP errors, rejected connections, TLS errors | Can clients reach the VIP/listener? |
| Request/flow | Requests, new/active connections, processed bytes | What unit measures the load? |
| Health | Healthy/Unhealthy eligible targets, reasons | Which endpoints did probes eject? |
| HTTP status | LB-generated vs. target-generated 4xx/5xx | Who emitted the status? |
| Upstream | Connection errors, resets, target response time | Is LB→backend healthy? |
| Performance | Client latency, p95/p99, backend latency | Which hop is slow? |
| Capacity | CPU/queue/concurrency, autoscale capacity | Can surviving zones hold the load? |
| Routing | Listener rule/group/target/backend zone | Which route handled which requests? |
| Health probe | RTT, code, source, transition time | Why were targets marked unhealthy? |
| Global | Regional selection, edge traffic/DNS steering | Did clients actually switch regions? |

Metric names, scope, availability, sampling, and dimensions **depend on provider/tier**. A 1-minute aggregate metric is not a snapshot of one target at the exact second a request failed.

### 16.2. Low Aggregate 5xx Can Hide a Severely Broken Zone

```text
AZ-a: 2,000 requests,  2 failures -> 0.1%
AZ-b:   100 requests, 20 failures -> 20.0%
Total: 2,100 requests, 22 failures -> ~1.05%
```

A 1% region-wide error rate does not mean all zones are healthy: `az-b` is failing 20%. Slice by **zone × target group × listener rule × response source × client network × IPv4/IPv6** over the exact same time window.

### 16.3. Denominators and Retries

A frontend request may be blocked by WAF before reaching backends, served from CDN cache, or retried by the LB across targets. Hence backend attempts and frontend request counts do not always match. Measure SLO error rates over **user-visible requests**, while inspecting upstream attempts for diagnosis—never pick an arbitrary denominator.

### 16.4. Metric Lag and Timestamps

Health counts and 5xx metrics incur lag, sampling, and aggregation (min/max/avg/sum). `HealthyTargetCount=2` in a 1-minute bucket does not prove a specific target was healthy at the second a request failed. Combine raw target-health transition timestamps, LB access logs, and deploy events, verifying timezones/clocks.

### 16.5. Target Latency Differs from End-to-End Latency

L7 total latency includes DNS/client TCP/TLS, edge/WAF, LB routing, backend connect/response, and client transfer. Provider `TargetResponseTime` or equivalent usually measures **one segment**, not the whole chain. Never sum overlapping metrics; pair client-side timings with LB logs and target traces.

## 17. Access Logs, Flow Logs, and Correlation: Finding Who Emitted 503

### 17.1. Two Lines with the Same Status, Two Different Fault Sources

```text
2026-12-08T09:10:05+07:00 request_id=abc1
 host=api.example.test rule=orders target_group=orders-v2
 selected_target=- lb_status=503 target_status=-
 reason=no_eligible_targets

2026-12-08T09:10:06+07:00 request_id=abc2
 host=api.example.test rule=orders target_group=orders-v1
 selected_target=10.30.2.15:8080 lb_status=503 target_status=503
 reason=upstream_application_response
```

This is a **simulated format**, not an official AWS/GCP/Azure schema. The first line points to the LB generating 503 because no target could be chosen; the second points to the backend returning 503. Check actual response flags, selected upstream, and app logs/request IDs to confirm; a product may omit some fields.

### 17.2. Metadata to Record for Reproducibility

- Timestamp with timezone and request/correlation ID.
- Actual client IP/port, resolved IP, IPv4/IPv6, source region/network.
- Host/path/method, frontend listener/rule, TLS SNI/ALPN.
- Target group/backend service, selected target ID/IP:port/zone.
- Health status and last transition, registration/draining.
- LB-generated vs. target-generated status, reset/retry reason.
- Backend connect/handshake/response timings and app latency.
- WAF/security deny reasons if any, at the same timestamp.

Logs may contain client IPs, cookies, Authorization headers, query tokens, account metadata, or PII. Retain only fields needed for the incident under approved ACLs/retention—never post raw access logs to public channels.

### 17.3. VPC/VNet Flow Logs Do Not Prove HTTP Success

Flow logs record IP:port/protocol/bytes/action/time window, potentially aggregated or sampled. `ACCEPT` does not prove TCP handshake, TLS, HTTP, or gRPC succeeded. `REJECT` must be checked against policies at the measurement point—never invent rule IDs if the provider omits them. A TCP flow with `ACCEPT` to a non-listening port can still get `RST`.

### 17.4. Managed LBs May Not Allow Direct Packet Captures

When you cannot run PCAP on a managed LB, combine **client PCAP + LB access/flow logs + backend PCAP/logs**:

```text
Client:  SYN to VIP? SYN-ACK? TLS ClientHello/SNI?
LB:      Listener/rule match? Selected target? Source of 5xx?
Backend: SYN from LB/client translated source? SYN-ACK?
App:     Request ID and status/timing?
Reply:   Did backend response reach LB and client?
```

Never claim "packets didn't reach the LB" just because a managed service disallows `tcpdump`. At L7, frontend and upstream are two connections and may retry; correlate using request IDs + target/time/tracing rather than expecting identical TCP sequence numbers on both sides.

### 17.5. Packet Capture Scope

When authorized to capture on client/backend, filter by the **tuple visible at that point**, rather than copying the frontend VIP onto the backend when SNAT/proxying rewrote the source. Bound packet count and time window, note dropped packets and offloads, and limit payload length to protect data.

## 18. Network Controls, Probe Sources, and Return Paths

### 18.1. Health Probe Paths Differ from User Traffic Paths

```text
External client -> Public LB frontend:443 -> Private backend:8080
Provider probe ------------------------> Private backend:/ready
Internal client -> Private LB ----------> Private backend:8080
```

Health checks can originate from provider source ranges, service tags, or network nodes distinct from client/LB proxy traffic depending on product. If SG/NSG/NACL allows client traffic yet blocks probes, targets go Unhealthy even while serving direct requests. Conversely, passing probes does not prove WAF/auth/app paths work for real requests.

### 18.2. Stateful and Stateless Firewalls

- **AWS Security Groups:** normally stateful; **Network ACLs:** stateless, requiring both directions with exact ephemeral return ports.
- **Azure NSGs:** stateful flow semantics; UDRs/Azure Firewall/other devices can make reply paths asymmetric.
- **Google Cloud VPC firewalls:** policy/state depend on firewall/LB type; health-checker/proxy source ranges depend on LB mode.

Never open `0.0.0.0/0` to backends just to turn health green. Verify health-checker IP/source tags for the **exact product/version**, LB data-plane source IPs, and security owner. A health probe may need network access on the probe port while application ports/routing enforce separate policies.

### 18.3. WAF/CDN, LB, Backend, and Security Groups Emit Different Errors

HTTP 403/429 can be generated by a CDN, WAF, API gateway, or app. SGs/NACLs act primarily on packets rather than emitting Host/path-dependent HTTP 403s. A WAF denying a request per policy leaves backend logs empty—do not blame "DNS or dead targets." Identify the response emitter via LB/WAF logs.

### 18.4. Auth and Virtual Hosts on Health Checks

If a probe calls `/v1/orders` without a bearer token and gets HTTP 401, the backend is not necessarily down. Health endpoints need dedicated contracts restricted to trusted probe sources; never strip authentication from business APIs because health checks fail.

If the health checker sends an `IP:port` HTTP Host header while the app expects a specific hostname, targets may return 404. Not every product lets you customize Host/SNI freely; inspect real probe requests or product semantics rather than altering default vhosts broadly for one target health mismatch.

### 18.5. Distinguish L7 Routing Rules from Network Routes

An LB can accept TCP/443 yet return default 404 without picking a target if Host `admin.example.test` fails to match the API Host rule. Conversely, the listener rule may match while SG/NSG blocks LB→backend TCP/8080, causing connect timeouts/resets/5xx depending on the LB. Never edit firewalls for an unmatched-rule 404, nor edit HTTP paths when TCP SYNs are blocked before the backend.

## 19. Cross-Provider Terminology Comparison

### 19.1. Directional Map (Not Default Config)

| Scope | AWS (example) | Google Cloud (example) | Azure (example) |
|---|---|---|---|
| HTTP(S) L7 routing | Application Load Balancer | Application Load Balancer + URL map | Application Gateway; Front Door for edge/global |
| TCP/UDP L4 | Network Load Balancer | Network Load Balancer variants | Standard Load Balancer |
| Backend pool | Target group | Backend service + instance group/NEG | Backend pool |
| Health | Target health/health checks | Health checks/backend health | LB probes / App Gateway backend health |
| Global steering | Route 53 policies, Global Accelerator | Global LB, DNS steering per product | Front Door, Traffic Manager |
| Zone behavior | Depends on LB type/target group/attributes | Depends on global/regional scheme/backend placement | Depends on SKU, zone redundancy, frontend/backend scope |
| Network control | SG, NACL, route tables | VPC firewall/policies/routes | NSG, UDR, Azure Firewall |
| Telemetry | CloudWatch/ELB access logs/flow logs | Cloud Monitoring/Logging/VPC Flow Logs | Azure Monitor/diagnostics/flow telemetry |

This is a **conceptual translation table**. Standard L4 LB lacks URL host/path routing like App Gateway; regional Application Gateway does not become global active-active on its own; L4 NLB does not interpret HTTP URL rules. Product/tier/version changes defaults and health checks.

### 19.2. Product-Specific Attributes to Verify

- **AWS ALB/NLB:** enabled AZs, cross-zone and target-group attributes, health-check matchers, target types, source IP preservation, fail-open/fallback, draining/slow-start, and stickiness.
- **Google Cloud:** external/internal, proxy/passthrough, global/regional backend services, instance groups/NEGs, and health-check source ranges; serverless backends have distinct health semantics compared to VM targets.
- **Azure:** Standard LB probes/rules differ from Application Gateway HTTP settings, Host/SNI, and custom probes; Azure Front Door origin health and Traffic Manager DNS steering are distinct systems.

Never assert "all unhealthy targets always make the LB return 503," "every health checker validates TLS CAs like a browser," or "all cloud LBs are always cross-zone." Base conclusions on **effective configuration and current product/version documentation**.

### 19.3. Even Read-Only Metadata Carries Exposure Risk

Read-only commands still reveal VPCs/subnets/IPs, account IDs, certificate metadata, and backend names. Use owner-granted credentials in the right cloud account/project/subscription/region, limit fields/log scope, and never leak secrets or full inventories unnecessarily.

## 20. Tools to Inspect Cloud State and TCP/TLS/HTTP

### 20.1. AWS ELBv2: LBs, Listeners, Target Groups, and Health

```bash
# Names/ARNs are illustrative: substitute real owner-verified resources.
# Account/profile/region must match authorized scope.
aws elbv2 describe-load-balancers \
  --names "orders-public-lb" --region "ap-southeast-1"

aws elbv2 describe-target-groups \
  --load-balancer-arn "$LB_ARN" --region "ap-southeast-1"

aws elbv2 describe-listeners \
  --load-balancer-arn "$LB_ARN" --region "ap-southeast-1"

aws elbv2 describe-rules \
  --listener-arn "$LISTENER_ARN" --region "ap-southeast-1"

aws elbv2 describe-target-health \
  --target-group-arn "$TG_ARN" --region "ap-southeast-1"

aws elbv2 describe-load-balancer-attributes \
  --load-balancer-arn "$LB_ARN" --region "ap-southeast-1"

aws elbv2 describe-target-group-attributes \
  --target-group-arn "$TG_ARN" --region "ap-southeast-1"
```

`describe-*` commands are read-only AWS API operations; IAM may deny them. `describe-rules` applies to supported listener types; `unsupported` does not mean the target group doesn't exist. Interpret health reasons/statuses alongside enabled AZs, target type, and LB type.

To inspect exact network policy IDs:

```bash
aws ec2 describe-security-groups \
  --group-ids "$SG_ID" --region "ap-southeast-1"

aws ec2 describe-route-tables \
  --route-table-ids "$ROUTE_TABLE_ID" --region "ap-southeast-1"

aws ec2 describe-network-acls \
  --network-acl-ids "$NACL_ID" --region "ap-southeast-1"
```

### 20.2. Google Cloud: Match Global vs. Regional Scope

```bash
# Example for a global backend service; resource names are placeholders.
gcloud compute backend-services describe "$BACKEND_SERVICE" \
  --global --project="$PROJECT_ID"

gcloud compute backend-services get-health "$BACKEND_SERVICE" \
  --global --project="$PROJECT_ID"

gcloud compute health-checks describe "$HEALTH_CHECK" \
  --global --project="$PROJECT_ID"

gcloud compute forwarding-rules list --project="$PROJECT_ID"
```

If the backend service is **regional**, pass `--region="$REGION"` per resource/CLI; getting `Not Found` from `--global` does not prove the backend doesn't exist. `get-health` support varies by backend type (e.g., serverless)—never assume "missing health" means unhealthy when unsupported. Investigating Host/path routing also requires checking forwarding rules, target proxies, and URL maps, not just backend health.

### 20.3. Azure: Standard Load Balancer Differs from Application Gateway

```bash
az network lb show \
  --resource-group "$RG" --name "$LB_NAME"

az network lb probe list \
  --resource-group "$RG" --lb-name "$LB_NAME"

az network lb rule list \
  --resource-group "$RG" --lb-name "$LB_NAME"

az network application-gateway show-backend-health \
  --resource-group "$RG" --name "$APP_GATEWAY_NAME"
```

L7 Application Gateway has probes, Host, certs, SNI, and backend HTTP settings distinct from L4 Standard LB. Front Door and Traffic Manager use their own commands/telemetry—never run `az network lb probe list` to judge Front Door origins. RBAC and subscription/resource-group scopes may restrict reads; note `Forbidden` explicitly.

### 20.4. Frontend DNS and TLS/HTTP Against a Single VIP

```bash
# Check DNS from the failing client vantage; test both A and AAAA.
dig +short A api.example.test
dig +short AAAA api.example.test

# Test exact SNI and HTTP Host pinned to a specific VIP without skipping TLS verify.
curl -v --max-time 10 \
  --resolve api.example.test:443:198.51.100.80 \
  https://api.example.test/v1/orders

openssl s_client \
  -connect 198.51.100.80:443 \
  -servername api.example.test \
  -verify_hostname api.example.test \
  -verify_return_error </dev/null
```

`--resolve` bypasses DNS for that probe, so **it does not validate public DNS**. Use approved synthetic URLs/accounts and bounded probe durations; avoid leaking secrets in shell history or raw outputs. Account for IPv4/IPv6 and the real client's trust store.

### 20.5. Packet Capture Only When Authorized

```bash
# Only on an authorized client VM or backend VM.
# IP is illustrative; adjust filter to actual 5-tuple.
tcpdump -ni eth0 -p -s 128 -c 50 \
  'host 198.51.100.80 and tcp port 443'
```

Managed LBs typically do not allow raw dataplane PCAPs. An L7 backend sees the proxy IP as source and target `IP:port` as destination, so **change the filter at the backend** instead of copying the frontend VIP. Even `-s 128` can capture sensitive metadata; note dropped packets, clocks, and vantage when saving files.

## 21. 16-Step Runbook: LB, Health Checks, and Zone Distribution

### Step 1 — Define the Symptom by One Flow

Record client location/network, time window/timezone, hostname, resolved IP, IPv4/IPv6, TCP/UDP, Host/path/method, observed TLS/HTTP/gRPC error, and request ID. "Cloud LB is flaky" is too vague.

### Step 2 — Lock Down the Actual Deployment Topology

L4 or L7? Public or internal? Regional or global? Is CDN/WAF/DNS steering/Gateway in front of the LB? Which regions/zones are active? Never impose an assumed topology across every cloud.

### Step 3 — Verify DNS and Frontend Endpoint

Client-vantage DNS A/AAAA, TTL/resolver cache, LB VIP/certificate, TLS SNI, listener health, and public/private path. If TCP SYN never reaches the endpoint, don't start at target `/ready`.

### Step 4 — Separate Frontend TCP/TLS/HTTP

TCP connect timeout/refused, TLS handshake/verify error, HTTP response, or gRPC trailer? Use `curl --resolve` keeping SNI/Host to compare individual VIPs; never use `--insecure` to claim TLS works.

### Step 5 — Identify the Actual Request's Listener/Rule/Target Group

HTTP Host/path/method, listener port/protocol, priority, WAF/policy, default rule. Never use target group A's health to conclude the pool matched by the request (target group B) is healthy.

### Step 6 — Check Registration, Eligibility, and Health Reason

Target group/backend service, `IP:port`/instance ID/zone, Healthy/Unhealthy/Initial/Draining/Unused, last transition, and probe matcher. On code mismatch, record actual HTTP status/Host/path/protocol.

### Step 7 — Inspect Probes from the LB's Perspective

Source ranges/tags, routes/security policies, probe protocol/port/path, SNI/Host, expected status, interval/timeout/`U`/`H`. A bastion `curl` does not replace LB probes. With distributed health checkers, verify reachability per zone/location.

### Step 8 — Cross-Check Backend Actual Readiness

Process listener, Pod readiness/EndpointSlice or VM process health, app logs, deploy version, service dependencies, and graceful shutdown. Healthy never proves every API/mTLS/gRPC method works.

### Step 9 — Compare Client→LB vs. LB→Backend

L7 usually has two TCP/TLS legs; L4 source-IP preservation/SNAT depends on mode. Use actual tuples, cloud flow logs, target TCP logs, and authorized packet captures. Check routes, firewalls, and return paths.

### Step 10 — Check Cross-Zone Policy and Backend Zone Membership

Enabled AZs, cross-zone attributes, eligible target counts, and per-zone backend capacity. Never confuse frontend zone metrics with backend zone metrics.

### Step 11 — Measure Traffic Distribution with the Right Denominator

Compare requests/connections/bytes per rule/target group/zone at the same timestamp, accounting for eligibility, stickiness, weights, HTTP/2 pooling, and retries. Never declare the LB broken just because traffic isn't 1/3 per AZ.

### Step 12 — Check N-1 Zone Capacity

Compare peak load, sustainable per-zone capacity, autoscaling warm-up, quotas, and DB/queue/network dependencies. If one zone fails, can the remaining two meet latency/error SLOs?

### Step 13 — If Multi-Region, Inspect Global Steering Separately

Global LB/anycast/DNS records/routing policies, region health, active sessions, IPv4/IPv6, and RPO/RTO dependencies. DNS TTL is not RTO; verify real clients connecting to R2 and succeeding.

### Step 14 — Correlate LB Access Logs, Target App Logs, and Monitoring

Match request ID, listener rule, target, timestamp, LB vs. target 5xx, upstream connect/response times, health transitions, and deploy events. One aggregate metric cannot prove root cause.

### Step 15 — Form a Falsifiable Hypothesis

For example: "Zone B targets were ejected due to a wrong HTTP probe path": predicts 404 probes in B aligned to deployment timestamp, code-mismatch health reason, while business endpoint still returns 200 when called with the right Host/path from an authorized vantage. If probes return 200 yet Unhealthy reports TCP timeout, revisit the hypothesis.

### Step 16 — Propose Changes to the Right Owner and Re-Verify Everything

Update health path/expected codes, app readiness, backend port, SG/NSG, LB rules, cross-zone settings, capacity, or global failover only after approval, blast-radius review, and rollback planning. Re-verify TCP/TLS/HTTP/gRPC, target healthy transitions, error rates/p95, N-1 capacity, and security negative tests.

## 22. Twelve Diagnostic Scenarios with Falsification Checks

### Scenario A — Health Check Returns 404 After Deployment

**Symptom:** Backend instances in AZ-b deploy v2. LB console marks them Unhealthy and clients get 503; direct `GET /v1/orders` from an authorized debug host still returns 200.

**Evidence:** LB HTTP probe hits `/healthz` port 8080 expecting 200; post-deploy backend logs record `GET /healthz -> 404`. Version v2 moved the route to `/ready`.

**Hypothesis:** Health-check path no longer matches the application contract; LB ejected targets still serving the API.

**Falsification check:** If the backend weren't listening on port 8080 or SG denied probe SYNs before HTTP, no 404 would appear in app logs; check listener/firewalls first.

**Action:** App/health-policy owner aligns the readiness endpoint and updates via change control, confirming targets turn Healthy and real requests pass. Never widen the matcher to accept all 4xx just to turn green.

### Scenario B — Probe Sources Blocked by Firewall While App Is Healthy

**Symptom:** After an SG/NSG update, targets go Unhealthy on the LB even though `curl` from a VPC bastion returns 200.

**Evidence:** Provider health probes time out; cloud flow/firewall logs show health-check network sources denied on the probe port while the bastion IP is allowed.

**Hypothesis:** Policy blocks health checkers; the bastion took an allowed path.

**Falsification check:** If probe packets reached the backend and the app returned HTTP 404/500, network denial isn't the sole cause.

**Action:** Network/security owner verifies trusted probe source ranges/service tags and grants least-privilege access to the probe port/path—never open all sources to backends.

### Scenario C — L4 TCP Health Green, Live HTTPS/gRPC Fails

**Symptom:** L4 backend shows `Healthy` on TCP/443 checks, yet clients get certificate hostname mismatches or gRPC `UNAVAILABLE`.

**Evidence:** TCP connects cleanly, while the TLS cert lacks the right SAN or the backend lacks ALPN/HTTP2 support. The probe checked only TCP.

**Hypothesis:** Health checks test a lower layer than the app, proving socket reachability without guaranteeing TLS/HTTP/gRPC.

**Falsification check:** If clients fail TCP SYN/SYN-ACK, pivot to routing/firewalls/LB listeners.

**Action:** Fix TLS endpoint/cert/SNI/protocol/backend contract; review health strategy within LB capabilities rather than tweaking thresholds to hide errors.

### Scenario D — Surviving Two Zones Healthy, Yet 5xx Spikes After Third Zone Loss

**Symptom:** AZ-b goes unavailable; LB steers traffic to AZ-a/AZ-c, both staying Healthy. 5xx and p99 surge over 10 minutes.

**Evidence:** Normally each AZ handles 1,000 RPS; now surviving zones get 1,500 RPS each despite sustainable capacity of 1,200 RPS/zone.

**Hypothesis:** Zonal failover steered traffic cleanly, yet N-1 capacity fell short, driving queues and latency up.

**Falsification check:** If surviving zones had ample headroom, normal CPU/concurrency, and errors tied to a single backend version, capacity is not the primary explanation.

**Action:** Capacity/autoscaling owners address pre-warming, provisioning, or controlled load shedding—don't just tweak health intervals.

### Scenario E — Cross-Zone Routing Differs from Operator Expectations

**Symptom:** Zone A LB nodes fail to serve zone A clients once local-zone targets go unhealthy, even though zone B has plenty of healthy targets.

**Evidence:** Effective LB/target-group settings disable or lack cross-zone target selection per product; access/network logs show `no eligible local targets` or non-selection of other zones.

**Hypothesis:** Frontend A is restricted to local-zone targets; region-wide healthy totals masked the zone-A deficit.

**Falsification check:** If zone-A LB selected zone-B targets yet SYN timed out, the issue is cross-zone reachability/network paths rather than selection rules.

**Action:** LB architecture owner evaluates enabling cross-zone routing, capacity, latency, cost, and security before changing.

### Scenario F — Request Skew from HTTP/2 Connection Reuse

**Symptom:** L4 LB distributes 100 connections evenly across two targets, yet backend A receives 95% of requests and backend B receives 5%.

**Evidence:** One client holds a long-lived HTTP/2/gRPC TCP connection to backend A sending thousands of RPCs, while other connections send only a few.

**Hypothesis:** The LB balances flows/connections rather than individual RPCs; request counts do not mirror connection counts.

**Falsification check:** If the LB actually routes per HTTP request without affinity, inspect active algorithm, readiness, weights, or telemetry labels.

**Action:** Review product behavior, pooling, and client fan-out rather than blindly altering hashes/weights in production.

### Scenario G — 10% Weighted Canary Missing in 20 Samples

**Symptom:** Canary v2 weight is 10%; 20 requests from one client hit zero v2 instances, and an engineer claims LB config is stale.

**Evidence:** Independent trials with `p=0.1` yield `0.9^20 ≈ 12.16%` chance of zero v2 hits; session cookies/stickiness reduce independence even further.

**Hypothesis:** Small sample size/affinity explains the result; insufficient proof config is stale.

**Falsification check:** If the active rule routes 100% to v1 or v2's target group is ineligible, weights aren't taking effect—inspect attributes and logs.

**Action:** Run approved bounded synthetic sampling per rule/cohort and inspect selected targets without generating heavy load.

### Scenario H — Multi-Region Failover Active, DNS Cache Pins Old Region

**Symptom:** Region R1 fails and the global traffic manager shifts to R2; one cohort of clients still times out in R1 while another works in R2.

**Evidence:** Failing clients' recursive/OS/app DNS caches still hold R1's IP, or existing connections stay pinned to R1; authoritative DNS switched, yet resolver behaviors differ.

**Hypothesis:** Client traffic shifts per cache and connection lifecycles rather than instantaneously with steering policy.

**Falsification check:** If clients already resolved R2 and sent SYNs to R2 yet hit TLS/HTTP errors, investigate R2 backend/data/TLS rather than blaming TTL.

**Action:** DNS/edge owners measure per-client resolved IPs and reconnect behavior, tuning caches/reconnections appropriately without claiming RTO equals TTL.

### Scenario I — Health Green, Yet Wrong Listener Rule / Target Group

**Symptom:** `orders-v1` health dashboard is all green, yet client calls to `/v2/orders` return 503.

**Evidence:** L7 route `/v2/*` points to target group `orders-v2`, which has zero eligible targets; the screenshot came solely from `orders-v1`.

**Hypothesis:** Investigator checked the wrong group/rule; real requests route to a different pool.

**Falsification check:** If access logs prove requests hit `orders-v1` and targets emitted 503, missing endpoints in v2 aren't the cause.

**Action:** Match exact Host/path/rule/group and target health without touching unrelated health checkers.

### Scenario J — Backend Cert Valid, Upstream TLS Uses Wrong SNI

**Symptom:** Frontend client TLS works, yet L7 LB returns 502 proxying HTTPS to the backend; backend TCP health checks pass.

**Evidence:** Proxy logs upstream TLS handshake errors; backend virtual host requires SNI `backend.internal.test`, whereas upstream settings send a different hostname/IP or don't trust the backend CA.

**Hypothesis:** Frontend and upstream TLS legs have separate trust/SNI, and upstream failed.

**Falsification check:** If upstream TLS succeeded and backend app logs received the request and returned 502, check app/downstream dependencies.

**Action:** TLS/backend owner verifies SNI, trust chain, and mTLS identity—never replace a valid public frontend cert.

### Scenario K — Slow Draining and Premature Backend Termination

**Symptom:** During deployments, TCP resets/502s spike briefly before all targets turn Healthy, hitting long-lived streams on old versions.

**Evidence:** Old backends deregister, yet the app process gets killed before in-flight requests/streams drain; LB draining and app termination grace periods mismatch.

**Hypothesis:** Lifecycle/connection-draining race rather than an overall health-check fault.

**Falsification check:** If resets happen on fresh connections to new targets unrelated to deployments, inspect LB→backend networking or TLS.

**Action:** Deployment/platform owners align graceful shutdown, deregistration, and connection lifecycles for real load, verifying matching request IDs.

### Scenario L — All Targets Unhealthy Yet Backend Still Receives Requests

**Symptom:** Console shows all targets Unhealthy, yet backend access logs still record traffic sent by the LB.

**Evidence:** The product/target group uses documented **fail-open/fallback** when no healthy targets remain in scope; packets/logs show selected targets despite red health status.

**Hypothesis:** Intended implementation behavior rather than broken monitoring.

**Falsification check:** If target logs show draining old requests or non-LB sources, fail-open isn't proven; verify source, timestamp, and product semantics.

**Action:** Check exact LB/product docs and ensure runbooks never say "0 Healthy guarantees zero requests." Never break production to test fail-open.

## 23. Three Evidence-Analysis Exercises Without Touching Infrastructure

### 23.1. Exercise A — From 503 to the Exact Target Group

**Prompt:** Support reports 503 for `https://api.example.test/v2/orders`. Inventory shows an L7 LB with two rules:

```text
Rule 10: Host=api.example.test, Path=/v1/* -> TG-ORDERS-V1
Rule 20: Host=api.example.test, Path=/v2/* -> TG-ORDERS-V2

TG-ORDERS-V1: 6/6 Healthy
TG-ORDERS-V2: 0/4 Healthy
Backend /v2/ready: returns 200 from bastion
LB probe for TG-ORDERS-V2: HTTP GET /healthz -> 404
```

**Analysis approach:**

1. Confirm actual requests match Rule 20 instead of reading `v1` dashboards.
2. Inspect `v2` health reason: HTTP code mismatch or TCP timeout?
3. Check backend logs for `/healthz` and confirm whether this app version exposes `/v2/ready`.
4. Compare probe source vs. bastion source; direct 200 doesn't prove LB probes match.
5. Frame hypothesis: wrong health path ejected all of `v2`.
6. State **falsifying check**: if probes still return 404 after testing `/healthz` in a test environment, inspect Host/SNI/route matchers.

**Expected conclusion:** Evidence currently supports **`v2` target-group health-check mismatch**; do not assert the LB always returns 503 when all targets are unhealthy without checking fail-open behavior. Remediation requires owner approval and verification of `/v2/orders`, health states, and negative out-of-path requests.

### 23.2. Exercise B — Zone Failover Routes Properly Yet Lacks Capacity

**Hypothetical data:**

```text
Total demand:             3600 RPS
Three zones:              A, B, C
Normal per-zone load:     1200 RPS
Sustainable capacity/AZ:  1500 RPS
Zone B fails completely.
```

**Question:** Can the remaining two zones serve 3,600 RPS at SLO if re-routed evenly?

**Calculation:** Each surviving zone must absorb 1,800 RPS, exceeding its 1,500 capacity by **20% per zone** (total 3,000 RPS vs. 3,600 needed, a 600 RPS or **16.7% total shortfall**). Fast health checks can stay green while latency/5xx predictably surge.

**Discriminating evidence:** If metrics show A/C taking ~1,800 RPS each with saturated CPU/concurrency/queues, that is post-steering overload. If A/C remain at 1,200 RPS while clients keep hitting B, global steering/frontend reachability failed. If A/C have headroom yet 503s hit only a new TG, check routes/health instead of capacity.

**Conclusion:** Never substitute `HealthyTargetCount` for an N-1 capacity model. Propose pre-warmed capacity/autoscaling and throttling through owners rather than exceeding quotas or triggering zone shifts on your own.

### 23.3. Exercise C — Separating DNS Region Failover from Standby-Region TLS Errors

**Hypothetical data:**

```text
Authoritative DNS: api.example.test -> R2 VIP
Client X resolver:                   -> R1 VIP (cached)
Client Y resolver:                   -> R2 VIP
R2 TCP connect:                      OK
R2 TLS:                              certificate SAN missing api.example.test
R1 TCP connect:                      timeout
```

**Analysis:**

- Client X is still hitting the old R1 endpoint; check TTL, caches, and connection lifecycles.
- Client Y **already reached R2**, ruling out R1 caching; R2's frontend TLS is clearly misconfigured.
- Editing DNS again will not fix R2's certificate SAN.
- Lowering TTL does not move all clients instantly; test SNI/Host with `--resolve`.

**Tests:** Compare DNS A/AAAA per client resolver, `curl` pinned to R2 VIP keeping URL hostname, OpenSSL `-servername`, certificate SAN/trust, and LB logs. Use synthetic endpoints—never disable cert verification and call failover healthy.

**Conclusion:** A "multi-region outage" can have **two distinct faults at two layers**: DNS caching for client X and TLS binding for R2. Escalate to DNS/edge and PKI owners separately along the timeline.

## 24. Cloud LB Troubleshooting Report Template

Data below is **for study only**, not real telemetry:

```text
INCIDENT ID            : CLOUD-LB-DEMO-009
Service                : orders API / HTTPS
Time window            : 2026-12-08 09:10-09:40 ICT (UTC+07)
Client symptom         : GET /v2/orders -> HTTP 503
Client network         : corporate VPN, client region/ISP verified
DNS result             : api.example.test -> 198.51.100.80 (IPv4)
Client 5-tuple         : 10.10.1.15:51500 -> 198.51.100.80:443
Cloud/provider         : actual provider/SKU must be filled
LB scope               : Regional L7, region R1, AZ-a/b/c
Frontend               : HTTPS:443, SNI api.example.test
Listener rule          : Host api.example.test + Path /v2/* -> TG-V2
Target group           : TG-V2, port 8080, HTTP probe
LB health config       : GET /healthz, expect HTTP 200
Health summary         : az-a 2/2, az-b 0/2, az-c 2/2 Healthy
Health reason az-b     : HTTP code mismatch, actual 404 (illustrative)
Target registration    : 6 targets, 2 Unhealthy, 0 Draining
Target lifecycle       : v2 deployed 09:09 ICT, start/ready timings
Cross-zone attribute   : Unverified / owner to check
Backend source-IP view : LB proxy private IP, not client original
LB status source       : LB-generated 503 or backend 503 -> check logs
Frontend TLS           : Cert SAN/chain OK for test client
Upstream TLS           : None; HTTP:8080 (illustrative)
LB logs                : req-id abc1, selected_target -, error 503
App logs               : health /healthz returns 404 on az-b
Network check          : Probe source SG/NSG shows no deny in window
User load              : 3000 RPS peak, per-zone capacity being measured
Observed               : az-b targets fail HTTP probe, other AZs eligible
Inferred               : Health path/version mismatch may have ejected az-b
Unknown                : Cross-zone backend selection, retry/fail-open semantics
Next discriminator     : Probe request logs and target group attributes
Change owner           : App + cloud LB team
Not performed          : No health check/SG edits, no DNS/zone edits
Proposed action        : Verify readiness contract, update via change control
Post-fix positive      : Probe Healthy; real HTTPS /v2/orders 200
Post-fix negative      : Unallowed source/Host/path still denied properly
SLO verification       : Error rate, p95/p99, N-1 capacity, region steering
Data handling          : Scoped logs/flows/PCAPs, approved ACL/retention
```

### 24.1. Stating the Right Certainty Level

| Level | Example | Do not say |
|---|---|---|
| **Observed** | "LB health checker received HTTP 404 on `/healthz` for both az-b targets." | "LB balancing algorithm is broken." |
| **Inferred** | "Post-deploy probe path mismatch may make az-b targets ineligible." | "All 503 requests are definitely caused by 404 health." |
| **Confirmed** | "Target logs and probe logs/time/rules align; targets ejected for exact health reason; approved fix restored traffic/SLO." | "No need to check zone capacity or backend business paths." |

### 24.2. Handoff Checklist

```text
[ ] Client DNS, resolved VIP, IPv4/IPv6, Host/SNI/path/port/time
[ ] LB product/SKU/regional-or-global scope, listener/protocol/rule
[ ] Target group/backend service, eligible target IDs/IP:port/zones
[ ] Health probe: protocol/port/path/Host/SNI/matcher/timeout/I/U/H
[ ] Health reason/last transition, backend logs, deployment timeline
[ ] Source ranges/tags, SG/NSG/NACL/routing/NAT/return path
[ ] LB vs target 4xx/5xx, selected upstream, request ID, retries
[ ] Cross-zone attributes, enabled zones, frontend vs backend zone
[ ] Request/connection/bytes distribution, affinity/weights, per-AZ capacity
[ ] N-1 capacity, scaling warm-up, target draining
[ ] If multi-region: edge/DNS steering, TTL/caches, RPO/RTO dependencies
[ ] User-centric TCP/TLS/HTTP/gRPC success + latency and error rate
[ ] Observed/Inferred/Unknown and next discriminating experiment
[ ] Change owner, approval, rollback, positive and negative checks
[ ] Logs/PCAP/flow metadata privacy, access controls and retention
```

## 25. Pitfalls to Avoid

- **"LB status `Active` means the API is healthy."** Control-plane state doesn't guarantee listeners, routes, or backend traffic.
- **"Healthy target means every HTTP request returns 200."** Probes may test only TCP or `/ready`, unlike real workloads.
- **"Unhealthy target means the VM/Pod died."** Probe path, port, matcher, source firewall, Host, or SNI may be wrong.
- **"Direct app `curl` works so health checkers also pass."** Source IP, Host, TLS, and network path differ.
- **"Green TCP/443 health check means HTTPS certificate is valid."** TCP connect never verifies SAN/CA/gRPC.
- **"HTTP 200 health means the database writer is healthy."** Health contracts may skip database/identity checks.
- **"Probes must exercise all real business transactions every second."** Can cause self-inflicted load/cascades and leak secrets.
- **"Just set matcher to accept 200–499 so targets turn healthy."** Masks 401/403/404 failures on the health endpoint.
- **"Raising unhealthy threshold fixes routing errors."** Only delays detection without fixing backends or paths.
- **"Timeout=3s, I=10s, U=3 means detection always takes exactly 30s."** Scheduling, propagation, and timeouts vary.
- **"0 healthy definitely stops LB forwarding."** Some products support fail-open/fallback.
- **"0 healthy yet requests arrive means the console is wrong."** Could be fail-open, draining, or non-LB traffic.
- **"Draining targets carry zero connections."** In-flight/keepalive/gRPC streams can remain active.
- **"Target group has 6 targets so all 6 are eligible."** Registration differs from health/usability and zone enablement.
- **"Client frontend TLS works so backend TLS works."** L7 has a separate upstream TLS leg.
- **"L4 always preserves client source IP."** Depends on product/mode/NAT/PROXY protocol.
- **"`X-Forwarded-For` is the TCP source IP and always trustworthy."** Headers can be spoofed without strict proxy trust.
- **"Fix only inbound SG; no return check needed."** Stateless NACLs, NAT/routes/conntrack, and proxy sources require checks.
- **"A 3-AZ LB must split requests 1/3 per AZ."** Capacity, weights, affinity, and zone policies shift shares.
- **"Cross-zone enabled guarantees all AZs are reachable."** Network/firewall/return paths can still fail.
- **"Frontend zone traffic equals backend zone traffic."** Cross-zone selection creates differences.
- **"Two surviving Healthy zones will automatically carry one lost zone."** N-1 capacity and dependencies may fall short.
- **"Autoscaling adds capacity instantly."** Provisioning/startup/warm-up/probes take time.
- **"L4 LBs rebalance every HTTP request."** Long-lived TCP/HTTP2/gRPC pin to one backend.
- **"20 requests hitting 0% of a 10% canary means stale LB config."** Random variance and stickiness explain it.
- **"More backend requests prove more connections."** HTTP/2 streams and retries alter ratios.
- **"Same hostname means all clients hit the same LB."** Geo-DNS, CDN, A/AAAA, and caches vary paths.
- **"A regional LB automatically fails over across regions."** Requires configured global steering and data readiness.
- **"DNS TTL=30s means RTO=30s."** Caches and persistent connections prevent simultaneous switching.
- **"Reaching R2 over HTTPS means business recovery is done."** Database consistency/identity/state may still be broken.
- **"HTTP 404 always means a backend route bug."** Could be listener default rule/CDN/WAF.
- **"HTTP 503 always means no targets."** Applications can emit 503 too.
- **"HTTP 504 always means high server CPU."** Upstream connect, response, and network timeouts differ.
- **"HTTP/2 200 means gRPC succeeded."** Check `grpc-status` trailers.
- **"WAF 403 means SG dropped TCP."** L7 denial differs from network drops.
- **"Flow log `ACCEPT` means TLS/HTTP succeeded."** Only confirms flow allowance at the logging point.
- **"LB 5xx and backend 5xx share the same denominator."** Retries, caching, and edge rejects skew counts.
- **"Provider health metrics are strictly real-time."** Subject to sampling, aggregation, and lag.
- **"You can run packet captures on a managed LB anytime."** Often unsupported; rely on logs and endpoint captures.
- **"Edit LB health, AZ membership, or DNS right away to test."** Production edits carry blast radius and erase evidence.
- **"Sharing raw LB logs and PCAPs externally is harmless."** Can expose tokens, IPs, topology, and customer data.

## 26. Self-Check Exercises with Answers

### Exercise 1 — Distinguishing L4 and L7

A system needs to route by HTTP Host and path `/v1/orders`. Can a pure TCP/UDP L4 load balancer read the path to select targets?

**Answer:** Not via pure L4 functionality. An L7 proxy/HTTP routing component or routing at another layer is required. Never assign HTTP Host/path rules to L4 flow hashing.

### Exercise 2 — Green TCP Health, Invalid TLS

Target TCP/443 is Healthy, yet browsers show a certificate SAN mismatch. Health-status bug or TLS bug?

**Answer:** TCP probes verify only that TCP connects for the probe. Investigate the presented certificate/SNI/SAN/CA at the exact TLS termination point—never adjust probe thresholds to hide TLS errors.

### Exercise 3 — Probe 404, API 200

LB health probe `GET /healthz` gets 404, while direct `GET /v1/orders` returns 200. First hypothesis?

**Answer:** Probe path/Host/version contract mismatch. Check live probe logs, target health reasons, and security/path/scheme before declaring the app down; direct tests use a different source and provide only partial comparison.

### Exercise 4 — HTTP 401 on Probe

The endpoint called by health checkers requires `Authorization` and returns 401. Is the fix removing auth from all business APIs?

**Answer:** No. Expose a safe readiness endpoint limited to trusted probe sources reflecting true service readiness, coordinating with the app/health owner.

### Exercise 5 — 3 Failed Health Checks

`Interval=10s`, `Unhealthy threshold=3`, `timeout=3s`. Can you guarantee the LB ejects a target at exactly 30 seconds after failure?

**Answer:** No. Under uniform schedules, three failures span roughly two intervals from the first failure; wall-clock time from failure onset also depends on probe phase, timeout handling, and propagation. Use provider health events/timestamps rather than treating formulas as SLAs.

### Exercise 6 — 0 Healthy Yet Receiving Requests

LB console reports 0 Healthy targets, yet app logs still see requests from the LB. Is the console definitely wrong?

**Answer:** No. Some LBs use fail-open/fallback when all targets go unhealthy; draining or non-LB traffic can also explain it. Verify product behavior, log sources, and timestamps.

### Exercise 7 — Registered ≠ Eligible

A target group has 8 instances: 5 Healthy, 2 Unhealthy, 1 Draining. Can you assume 8 units of serving capacity right away?

**Answer:** No. Identify eligible targets and how the LB handles Draining/fail-open. Effective capacity depends on state, zone, per-target capacity, and active policy.

### Exercise 8 — Two TLS Legs

Client TLS to LB succeeds, yet L7 LB returns 502 due to upstream HTTPS handshake failure. Should you replace the public certificate first?

**Answer:** Not if the frontend cert verified cleanly. Inspect backend TLS SNI/trust/CA/mTLS/port/protocol, LB error logs, and target listeners.

### Exercise 9 — Wrong Denominator by Rule

`TG-orders-v1` is Healthy while clients hitting `/v2/orders` see 503. First check?

**Answer:** Verify which target group the Host/path listener rule actually selects. Inspect `TG-orders-v2` health and upstream logs rather than taking `v1` as representative.

### Exercise 10 — Is Cross-Zone Always Free?

An org plans to enable cross-zone routing when local AZ targets run low. Can you guarantee zero impact on latency or cost?

**Answer:** No. Depending on cloud/product/billing, inter-zone paths and distance can add both. Check routing feasibility, data-transfer pricing, latency, and N-1 capacity with the owner.

### Exercise 11 — N-1 Capacity Across Three Zones

Total peak load is 3,000 RPS across three zones at 1,000 RPS/zone. When one zone fails and traffic balances evenly, what load hits each surviving zone?

**Answer:** 1,500 RPS/zone, a **50% increase** over normal. Corresponding capacity and steering must exist.

### Exercise 12 — Is 1,200 RPS per Zone Enough?

Continuing Exercise 11, each zone's sustainable capacity is 1,200 RPS. Does the system have N-1 capacity?

**Answer:** No. Two surviving zones hold at most 2,400 RPS—600 RPS short of 3,000 (20% of demand). Health checks may stay green during overload.

### Exercise 13 — Frontend Zone Differs from Backend Zone

Cloud metrics show frontend `az-a` receiving 70% of requests, while `az-a` target logs show only 35%. Always a bug?

**Answer:** No. Cross-zone selection can forward requests to backends in other AZs. Check metric dimensions, log sources, and backend zone mappings before concluding.

### Exercise 14 — Balanced Connections, Skewed Requests

An L4 LB has two targets, each holding 50 TCP connections; backend A handles 10,000 gRPC requests while B handles 200. Contradiction?

**Answer:** No. One TCP/HTTP2 connection can carry many RPCs; L4 flow-level balancing makes no request-level distribution promise. Compare active connections, bytes, lifetimes, and request counts.

### Exercise 15 — 10% Canary

If each request independently picks `v2` with probability 0.1, what is the chance 20 consecutive requests all miss `v2`?

**Answer:** `0.9^20 ≈ 0.1216`, or roughly **12.16%**. Stickiness or pooling invalidates independence, so never apply this formula blindly across all LBs.

### Exercise 16 — Client Source Behind LB

Backend logs show the LB proxy IP as peer while `X-Forwarded-For` carries another IP. Which is the TCP socket source?

**Answer:** The peer IP seen by the backend TCP socket is the upstream socket source (usually the LB proxy). `XFF` is client metadata trusted only when proxy chains are verified—never confuse them.

### Exercise 17 — Stateless NACL

LB→backend TCP SYN reaches the target, yet SYN-ACK fails to return across a subnet NACL. Is checking inbound 8080 enough?

**Answer:** No. Stateless NACLs require checking outbound/return source-dest/ephemeral ports, routes/NAT/stateful devices, and exact 5-tuples alongside stateful SGs.

### Exercise 18 — HTTP 503: LB or App?

LB access log shows `selected_target=-`, `lb_status=503`, and empty `target_status`. What is more likely?

**Answer:** The LB/proxy generated 503 itself because no target was selected due to rules, health, or policy. Still confirm the exact log schema and cross-check target health/routes and backend logs before asserting.

### Exercise 19 — Target Returns 503

LB log shows target `10.30.2.15:8080` with `target_status=503`; app logs with the same request ID confirm 503. Should you call this "LB has no healthy targets"?

**Answer:** No. Evidence proves the backend received the request and emitted HTTP 503; investigate app/dependencies/saturation rather than tweaking DNS or health matchers.

### Exercise 20 — DNS TTL vs. RTO

Authoritative DNS fails over to R2 with a 30s TTL, yet some clients still hit R1 after 2 minutes. Impossible?

**Answer:** No. Recursive/OS/app caches, persistent connections, and client implementations can retain R1; measure actual resolved IPs and connection lifecycles rather than treating TTL as a guaranteed RTO.

### Exercise 21 — Standby Region TLS Failure

After failover, a client reaches R2's VIP and connects TCP, yet the certificate SAN lacks `api.example.test`. Should you keep adjusting DNS routing?

**Answer:** First confirm R2's SNI/certificate. Routing to R2 already worked in that test; the wrong frontend TLS requires PKI/LB owner action. Also verify other clients that haven't shifted yet.

### Exercise 22 — gRPC Status

A gRPC response carries HTTP/2 200 and trailer `grpc-status=14`. Did the request succeed?

**Answer:** No; gRPC 14 = `UNAVAILABLE`. Inspect routing/protocol/upstream/backend and deadlines rather than checking only the HTTP status code.

### Exercise 23 — Flow Log `ACCEPT`

VPC Flow Logs show `ACCEPT` for the LB→backend TCP flow. Does that prove the app sent an HTTP response?

**Answer:** No. `ACCEPT` only indicates one network-filtering/flow-telemetry layer permitted the flow, not SYN/SYN-ACK, TLS, or HTTP. Inspect proxy/backend logs and packet/path evidence.

### Exercise 24 — Proposing Changes When Probes Turn Red

An engineer suggests opening backend SG inbound `0.0.0.0/0`, widening the matcher to `200–499`, and disabling zone B simultaneously to "see if errors stop." Should you approve?

**Answer:** No. Three simultaneous changes heighten security risk and erase root-cause attribution. Measure probe source/path/status, network policies, health reasons, and zone capacity first; if a fix is needed, apply **one narrow change** with owner/approval/rollback and positive/negative checks.

## 27. Summary Layered Decision Diagram

```mermaid
flowchart TD
  A["Client sees timeout / 5xx"] --> B{"DNS/VIP valid?"}
  B -->|No| C["Check DNS cache, IPv4/IPv6, global steering"]
  B -->|Yes| D{"Frontend TCP/TLS OK?"}
  D -->|No| E["Check listener, route/firewall, SNI/cert"]
  D -->|Yes| F{"Right listener rule/target group?"}
  F -->|No| G["Check Host/path/default routing, WAF"]
  F -->|Yes| H{"Targets eligible and health reason?"}
  H -->|No| I["Probe path/port/Host, source, U/H, registration"]
  H -->|Yes| J{"Upstream TCP/TLS/HTTP OK?"}
  J -->|No| K["Backend listener, network path, TLS, app logs"]
  J -->|Yes| L{"Zone/region distribution & SLO OK?"}
  L -->|No| M["Cross-zone, affinity, N-1 capacity, global DNS"]
  L -->|Yes| N["Confirm user outcome and monitor continuously"]
```

**Five field principles to take away:**

1. **Verify the exact flow and exact target group.** LB names, `Active` status, or another group's health reveal nothing certain about the failing Host/path.
2. **A health check is only a configured probe.** Record protocol, port, path, Host/SNI, matcher, probe source, thresholds, status, and timestamp—never equate it with readiness or business success.
3. **Evaluate zonal balancing alongside capacity.** Cross-zone policies and metric dimensions matter; losing one zone can overwhelm two remaining Healthy zones.
4. **Cross-region failover needs both steering and app/data readiness.** DNS TTL is not RTO; verify TLS, auth, sessions, RPO/RTO, and dependencies in the standby region.
5. **Correlate multi-layer logs and metrics in conclusions.** Pair client TCP/TLS, LB listeners/rules/target health, backend request IDs/statuses, selected targets/zones, and return paths—separating Observed, Inferred, and Unknown.

**Conclusion:** To **evaluate load balancers, health checks, and multi-zone distribution**, work sequentially from **client and real DNS/VIP → frontend TCP/TLS → listener/rule → backend eligibility/health probes → upstream TCP/TLS/HTTP/gRPC → target zone/capacity → regional/global steering**, combining health reasons, access/flow logs, and bidirectional verification. Propose changes only after locking down layer, owner, impact, approval, and rollback—**never alter network configurations by guesswork**.
