# Application-layer denial of service: protecting applications against Layer 7 DoS/DDoS

**Application-layer denial of service (L7 DoS)** occurs when incoming requests degrade an application's serving capacity so severely that it can no longer satisfy legitimate demand. When multiple sources coordinate to generate this adverse load, the event becomes a **Distributed Denial of Service (DDoS)**. Adversaries can target HTTP/HTTPS, APIs, login flows, search, data queries, or resource-heavy business operations—without needing to saturate Internet bandwidth.

Within the **DDoS** chapter of the **SECURITY_NETWORK_SECURITY** module, this lesson focuses on understanding **why a syntactically valid request can still cause overload**, how to measure impact on real users, and how to build layered defenses spanning CDNs/WAFs, rate limiting, authorization, caching, backend resource management, monitoring, and incident response. This topic connects directly to network segmentation, firewalls, VPNs, IDS/IPS, DNS protection, connection authentication, and cloud infrastructure.

The lesson emphasizes **design, observability, and defense**. Examples use synthetic telemetry or read-only inspection commands in authorized environments and do not generate attack traffic.

## 1. Distinguishing DoS, DDoS, and affected layers

**Denial of service** is the degradation of availability when resources or processing capacity are exhausted, congested, or unable to serve legitimate requests. A single source can cause DoS; **distributed** in DDoS highlights that many sources contribute simultaneously.

| Aspect | Volumetric or network/transport-layer attacks | Application-layer DoS/DDoS |
|---|---|---|
| Primary targets | Links, network devices, state tables, packet forwarding capacity | Web servers, workers, runtimes, APIs, DBs, caches, queues, auth services |
| Typical units analyzed | bit/s, packet/s, connection setup rate, state tables | requests/s per endpoint, request cost, processing time, worker count, latency |
| Symptoms | Link/uplink saturation, packet loss, failed connection setups | Request timeouts, rising API 5xx/429s, exhausted CPU/DB pools, higher p95/p99 |
| Primary defense layers | ISPs, DDoS scrubbing, edge filtering, network firewalls | CDN/WAF, API gateways, auth, rate/concurrency limits, caching, backend resilience |
| Detection difficulty | Some packets and transport patterns stand out at L3/L4 | Traffic may look syntactically identical to legitimate web/API requests |
| What needs protection | Network path to the system | The entire business processing pipeline from edge to data plane |

Load types **frequently overlap**: an incident may begin as excessive TCP/TLS connections and escalate into requests overloading the backend. Never classify solely by port number; TCP/443 traffic involves multiple layers, including TLS termination, HTTP parsing, and application data processing.

### 1.1. Availability differs from confidentiality and integrity

TLS/mTLS protects payload confidentiality and authenticates endpoints within configured boundaries, yet **a properly encrypted HTTPS session can still consume server resources**. A firewall permitting TCP/443 for business needs does not guarantee the backend can handle unexpected request volumes.

DDoS primarily degrades **availability**; an attack may neither read nor alter data. Still, an overloaded system is prone to cascading failures, telemetry loss, or degraded security controls, so all three CIA pillars (Confidentiality, Integrity, Availability) must be managed in system design.

## 2. Why the application layer is vulnerable to resource exhaustion

A short HTTP request can trigger substantial downstream work:

~~~text
Client
   |
   v
HTTPS/TLS termination
   |
   v
WAF / API Gateway
   |
   v
Authentication / Session lookup
   |
   v
Application worker
   |------> Cache
   |------> Database queries
   |------> Search index
   |------> Third-party service
   |------> Queue / Background task
   |
   v
Response to client
~~~

A request accepted at the edge does not equal one trivial operation. A single endpoint might execute multiple database queries, scan large datasets, run heavy computations, call external APIs, or wait on a queue. Once in-flight work exceeds the capacity of the **tightest bottleneck**, latency climbs before outright errors appear.

### 2.1. Asymmetry between request cost and processing cost

For a sender, issuing a request can be cheap; for a server, handling it may consume CPU, memory, database connections, or waiting time. This is **resource asymmetry**.

Business examples:

- A well-cached static page is far cheaper than generating an ad-hoc analytical report.
- A search API lacking complexity bounds can consume substantial CPU and DB resources.
- A login endpoint may have to run password hashing and fraud-detection checks.
- Unbounded pagination on listing endpoints can force huge dataset scans.
- Triggering a background job may return quickly at the API tier while creating prolonged worker load.
- Concurrent legitimate requests waiting on a slow external service can exhaust thread or connection pools.

Measure **per-request cost by operation**, not merely site-wide requests per second. Calling an expensive operation requires different controls than fetching a favicon or static asset.

### 2.2. Resources can bottleneck at any layer

| Resource | Exhaustion symptoms | Telemetry to inspect |
|---|---|---|
| CDN/edge | Rising edge errors, fluctuating cache hit ratio | Edge request rate, status codes, challenges/blocks, origin fetches |
| TLS/reverse proxy | Queued connections, handshake timeouts | Active connections, handshake latency, CPU, open file descriptors |
| API gateway | Growing queues, rejected requests, rate limits firing | Per-route concurrency, 429s, latency, rejected counts |
| Application pool | Busy workers, thread starvation, timeouts | In-flight requests, event loop lag, CPU/memory, saturation |
| Database | Exhausted connection pools, slow queries, lock contention | Pool wait time, active connections, slow queries, query latency |
| Cache | Rising cache misses, overloaded backend | Hit ratio, miss rate, evictions, backend fetches |
| Message queue | Growing job backlogs, delayed processing | Queue depth, enqueue/dequeue rates, oldest-message age |
| External services | Cascading timeouts, retry storms | Downstream latency, circuit breakers, retry rates |
| Cloud infrastructure | Slow autoscaling, quota/cost spikes | Scaling events, resource quotas, error budgets, billing alerts |

**Operational takeaway:** adding frontend VMs when the database or a downstream dependency is the bottleneck will leave the system failing despite greater edge capacity.

## 3. Commonly discussed L7 DoS load patterns

This taxonomy helps defenders identify **surfaces requiring protection**, not instructions for launching attacks.

### 3.1. HTTP/API request floods

High volumes of requests target web/API endpoints so gateways and backends must continuously process them. They may use ordinary GET or POST methods and appear valid at the protocol level.

Signals to check: request rate by route, distinct source counts, 2xx/4xx/5xx ratios, p95/p99 latency, and changes in in-flight requests. Legitimate traffic spikes can look similar, so context is essential.

### 3.2. Load targeting resource-intensive endpoints

High-cost endpoints (reporting, search, exports, authentication steps, or bulk data operations) become bottlenecks far faster than static resources.

**Appropriate controls:** per-user/tenant and per-request-type work caps, pagination, query depth/complexity limits, permission-aware caching, offloading heavy jobs to quota-bound queues, timeouts, and concurrency limits.

### 3.3. Load holding connections or resources open

Some DoS scenarios rely on keeping many connections or requests open long enough to tie up server sockets, buffers, or workers. This can stem from slow clients, poor networks, heavy load, or deliberate behavior.

**Controls:** stage-appropriate timeouts, connection and concurrency limits, buffer management, request/header/body size caps, and policy-based resource allocation. Distinguish **legitimate clients on slow networks** from abusive behavior to avoid locking out users on weak connections.

### 3.4. Cache misses and origin saturation

When cache hit ratios drop, most requests hit the origin server. Causes include dynamic content, poorly scoped cache keys, unnormalized query parameters, or legitimate content campaigns.

**Controls:** careful cache-key design, caching appropriate public responses, policy-compliant stale serving, request coalescing, origin shielding, and per-route miss-rate alerts. Never inadvertently cache personal data or authorization-scoped content.

### 3.5. Complex APIs, GraphQL, and nested queries

APIs supporting nested queries or flexible operations can incur costs that scale non-linearly with request size. For GraphQL or similar APIs, enforce **query depth, complexity, pagination, and total workload per identity**.

A uniform requests-per-second cap is often insufficient when request costs vary widely; **cost-based quotas** or application-level resource budgets are needed.

### 3.6. Distributed load across many sources

In DDoS, individual sources may send modest rates while aggregate load overwhelms the target. Blocking single IPs rarely resolves the issue. Conversely, many legitimate users share a single public IP behind carrier NATs or mobile networks, meaning broad IP blocks harm innocent users.

Defense should combine **identity, session, endpoint type, device, network origin, behavioral signals, and edge/upstream capacity**, rather than trusting a single address field.

## 4. Distinguishing attack events from legitimate traffic spikes

A website can experience sudden traffic growth from sales events, exam results, product launches, software updates, or client retry bugs. Request-rate charts alone rarely tell the story.

| Question | Legitimate spike may show | Suspected DoS/DDoS may show |
|---|---|---|
| Event origin | Known campaigns, announcements, peak hours | No clear business driver or anomalous indicators |
| User behavior | Sensible browsing flows and task completion | Repetitive non-progressing requests or focus on expensive endpoints |
| Auth/session | Sessions/roles aligned with business usage | Elevated auth failures or shifted behavior profiles, depending on case |
| Endpoints | Balanced growth across user journeys | Disproportionate load concentrated on specific endpoints |
| Backend metrics | Load scales proportionally with demand | Unusual cost per request, retries, or concurrency |
| Operational changes | Correlated deployment or campaign | Can coincide with deployments; verify instead of guessing |

No single row in this table proves intent. Teams should record **confidence levels**, open hypotheses, and corroborating evidence from multiple telemetry sources.

### 4.1. Avoiding self-inflicted retry storms

When backends return errors or timeouts, clients or microservices may retry simultaneously. If multiple layers retry aggressively, load multiplies even without an attacker.

Use **retry budgets, exponential backoff with jitter, consistent timeouts, idempotency, and circuit breakers**. When shedding load, appropriate responses and bounded retry guidance help prevent clients from hammering the service immediately.

## 5. Threat modeling L7 risks by asset and user journey

For application-layer DoS, clearly specify **which capabilities must stay available** and **under what conditions an adversary can generate load**.

| Component | Threat modeling question | Example |
|---|---|---|
| Asset | Which functions must survive an incident? | Login, checkout, order lookup |
| Adversary | Where can requests come from, and with what identity? | Unauthenticated Internet sources; low-quota API accounts |
| Surface | Which endpoints are actually reachable? | Public APIs, CDN origins, exposed admin ports |
| Cost | How much CPU/DB/queue does each request consume? | Synchronous reports tying up DB connections |
| Boundaries | Where do edge, API gateway, auth, and DB enforce limits? | WAF at edge, per-tenant quotas at API gateway |
| Preconditions | Is login, captcha, or token required? Can it be bypassed? | Public endpoints required for onboarding new users |
| Impact | Which availability SLOs are degraded? | Legitimate users unable to complete checkout |
| Observability | Which logs/metrics prove scope, source, and action? | CDN logs, APM, DB metrics, WAF decisions |
| Response | Who holds authority to enable mitigations, roll back, and communicate? | On-call SRE alongside Security Operations |

**Constrain adversary capabilities by evidence:** ability to send requests does not grant account access; reaching port 443 does not let an attacker read others' HTTPS traffic. Conversely, an actor holding a valid token can generate load against endpoints authorized for that token.

### 5.1. North-south vs. east-west traffic

- **North-south:** Internet → CDN/WAF → application; resilience depends on ISPs, CDNs, load balancers, and origins.
- **East-west:** service → service and workload → DB/cache/queue; internal overloads or retry storms occur inside without passing through an Internet WAF.
- **Control plane:** IAM, management APIs, rate-limit configuration systems, and cloud autoscaling; unauthorized policy changes can disable defenses.

Deploying only a perimeter WAF is insufficient if direct paths reach the origin or internal services remain unconstrained.

## 6. Multi-layered L7 defense architecture

~~~mermaid
flowchart TD
    C[Internet users and clients] --> U[Upstream network DDoS protection]
    U --> CDN[CDN / Edge cache]
    CDN --> WAF[WAF / Bot management]
    WAF --> GW[API Gateway / Auth / Rate limits]
    GW --> LB[Load balancer]
    LB --> APP[Application workers]
    APP --> CACHE[Cache]
    APP --> DB[(Database)]
    APP --> Q[Queue / Background workers]
    APP --> EXT[Downstream service]
    CDN -.Telemetry.-> OBS[Logs / Metrics / Tracing / SIEM]
    WAF -.Policy decisions.-> OBS
    GW -.Request outcomes.-> OBS
    APP -.Saturation / SLO.-> OBS
    DB -.Pool / query latency.-> OBS
~~~

**Design principle:** each layer addresses a specific constraint.

| Layer | Function | Limitations to keep in mind |
|---|---|---|
| Upstream / ISP / scrubbing | Mitigates link congestion and high-volume network traffic | Cannot fully distinguish subtle application operations |
| CDN | Serves cacheable content near users; absorbs common requests | Personalized content, dynamic APIs, and cache misses still reach origin |
| WAF / bot management | Evaluates HTTP rules, behavioral signals, and challenges where suited | False positives, sophisticated bots, non-browser APIs |
| API gateway | Enforces client/tenant/route quotas, auth, and request limits | Does not reduce backend cost if quotas remain too generous |
| Load balancer | Distributes requests to healthy backends | Cannot expand DB, cache, or external service capacity |
| Application | Bounds concurrency, input sizes, workloads, and retries | Requires business-logic optimization and resource budgeting |
| Database/cache/queue | Pool isolation, query quotas, caching, and backpressure | A shared backend can still become a single bottleneck |
| Observability/SOC | Detection, verification, mitigation assessment | Blind spots occur if log/metrics pipelines saturate |

**Core rule:** controls must sit on the **mandatory traffic path**. If DNS points to a CDN while the origin still accepts direct Internet connections outside authorized CDN sources, edge policies can be bypassed. When restricting origins by source, authenticate edge connections cleanly and manage provider IP updates carefully.

## 7. Measuring availability and detecting service degradation

L7 DoS should be evaluated through **legitimate user experience**, not solely suspicious request counts.

### 7.1. Metric groups

| Group | Metrics | Purpose |
|---|---|---|
| Load | Requests/s by route, tenant, client type | Identify where traffic growth occurs |
| Latency | p50, p95, p99 by endpoint and component | Detect slowing requests |
| Quality | Success rate, 5xx, timeouts, 429s, business outcomes | Assess task completion capability |
| Saturation | In-flight requests, busy workers, queue depth, CPU, DB pool waits | Locate constrained resources |
| Cache | Hit ratio, miss rate, origin fetches | Spot load shifting onto the backend |
| Edge enforcement | Allow/challenge/block/rate-limited counts | Evaluate policies and unintended side effects |
| Availability | SLIs/SLOs, synthetic transactions from controlled vantage points | Verify real users can still use the service |
| Operational health | Telemetry loss, collector lag, log sampling | Gauge confidence in conclusions |

**p95/p99** must be computed over consistent time windows, request sets, and endpoint groups. Median (p50) latency may look normal while p99 climbs sharply as requests stall behind DB locks or full pools.

### 7.2. Request rate does not equal offered load

Intuitively:

\[
\text{Workload} \approx \sum_{i=1}^{n} \text{count of request type } i \times \text{processing cost of type } i
\]

This is a conceptual model, not an exact capacity formula for every system. **Cost** may represent CPU time, database query cost, memory, worker hold time, or total downstream load. Two endpoints receiving identical requests/s can consume vastly different resources.

Queuing components relate arrival rates, service times, and concurrency (e.g., Little's law in steady state). Once arrival rates exceed sustainable service capacity, queues grow and latency escalates rapidly.

### 7.3. SLIs and SLOs

- **SLI (Service Level Indicator):** a measurement such as successful checkout rate or legitimate requests served under a latency threshold.
- **SLO (Service Level Objective):** the target for an SLI over a defined window.
- **Error budget:** allowable deviation from the target, guiding incident response and change prioritization.

Policy example: product/SRE teams define checkout completion latency and success targets. During an incident, defenders prioritize keeping checkout healthy over non-critical endpoints like analytics exports.

No single SLO fits every application; banking, gaming, informational portals, and content sites have different tolerances.

## 8. Rate limiting and quotas: controlling admitted work

**Rate limiting** caps request frequencies or resource consumption per identity key, route, or policy. It is an essential defensive layer, yet must be carefully designed to avoid blocking legitimate traffic.

### 8.1. Common algorithms

| Method | Mechanism | Strengths | Cautions |
|---|---|---|---|
| Fixed window | Counts requests per discrete interval | Simple | Can allow double bursts across window boundaries |
| Sliding window | Tracks requests across a rolling interval | Smoother load representation | Higher state storage and precision tradeoffs |
| Token bucket | Tokens refill at steady rate; requests spend tokens | Permits bounded bursts cleanly | Bucket size/rate must align with backend capacity |
| Leaky bucket / queue | Smooths output processing pace | Levels out spiky load | Long queues still add latency and consume memory |
| Concurrency limit | Caps simultaneous in-flight requests | Directly shields workers and pools | Requires timeouts and early rejection at saturation |
| Cost-based quota | Requests draw from a budget by estimated cost | Ideal for heavy APIs/GraphQL/reports | Requires measuring and maintaining cost models |

### 8.2. Conceptual token bucket flow

Suppose policy generates tokens at a configured rate and each request consumes one token. A finite bucket accommodates brief legitimate bursts while keeping sustained request acceptance bounded by the refill rate.

~~~text
Bucket has tokens?
    |
    +-- Yes --> Deduct token --> Request proceeds to subsequent rules
    |
    +-- No --> Return 429 / brief queue / challenge / other policy action
~~~

Depending on the app, **queuing** increases latency and memory pressure; when queues grow long, failing fast often preserves overall availability better. Policies must distinguish **admitted to the next tier** from **completed by the application**.

### 8.3. Selecting rate-limit keys

Avoid keying solely on source IP across all scenarios:

- Users behind **carrier-grade NAT**, corporate proxies, or busy Wi-Fi share one public IP.
- IPv6 grants multiple addresses per device; choose prefixes or identities aligned with privacy and operational norms.
- Distributed sources may keep per-IP rates low while overwhelming the aggregate backend.
- Accounts/tokens can be shared or leaked; account quotas need abuse detection alongside them.
- Gateways behind a CDN may see the **proxy IP** instead of the client IP unless trust headers are configured securely.

Keys typically combine **authenticated user/tenant/API key + endpoint/operation + privileges and resource budget**, supplemented by network signals where helpful. Client-IP headers may only be trusted when set by verified proxies along a properly configured proxy chain; never blindly trust arbitrary client-supplied headers.

### 8.4. Rate limiting by route and sensitivity

A **conceptual** matrix, not vendor configuration:

| Endpoint group | Load profile | Primary controls |
|---|---|---|
| Public static content | Cacheable, low origin cost | CDN cache, edge anti-burst policies |
| Lightweight read APIs | High legitimate volume | Per-client/tenant quotas + bounded concurrency |
| Advanced search | Variable cost | Cost budgets, query complexity and pagination limits |
| Login/password reset | Sensitive to abuse and real users | Account/network-signal quotas, auth protections, suited anti-automation |
| Exports/reports | Heavy DB/CPU cost | Async jobs, per-user/tenant quotas, queues, and deadlines |
| Internal APIs | Workload identities, downstream SLOs | Service-level quotas, mTLS, circuit breakers |
| Health checks | Must remain stable during incidents | Dedicated policies, trusted sources/identities, without stripping all safety |

A single global requests/s limit is simultaneously **too tight** for lightweight APIs and **too loose** for expensive operations.

### 8.5. Responses when limiting

HTTP applications typically return **429 Too Many Requests** for policy-based rate limits; **503 Service Unavailable** suits temporary capacity exhaustion. Adding **Retry-After** when recovery intervals are known can help, though not all clients honor it.

Never let clients retry endlessly upon receiving 429/503. Clients need backoff, jitter, and retry budgets. Sensitive operations (such as payments) require **idempotency keys** so retries after timeouts do not duplicate execution.

## 9. WAF and bot management

A **Web Application Firewall (WAF)** inspects HTTP attributes, request shapes, exploit signatures, reputation, behavior, and application policies. Depending on the vendor, WAFs integrate rate limiting, bot classification, or challenges.

### 9.1. Available enforcement actions

- **Observe/log only:** gather telemetry before enforcing rules, ideal for learning baselines.
- **Rate limit:** throttle subsets of requests matching specific criteria.
- **Challenge:** test client interactivity using provider mechanisms, weighing user friction carefully.
- **Block/deny:** reject requests matching high-confidence malicious signals.
- **Route/tier:** steer selected requests to lower-quota pools or cached static responses.
- **Controlled allowlists:** scoped exemptions for verified monitoring and partner integrations.

**A WAF cannot always inspect traffic after it leaves the TLS termination point**, and an Internet-facing WAF does not automatically inspect internal APIs or east-west flows bypassing it.

### 9.2. Avoiding harm to legitimate users

Browser/CAPTCHA challenges can break **mobile apps, API clients, accessibility tools, and headless integrations**. Provide separate authenticated flows via API keys, mTLS, or policy-backed tokens for programmatic clients. Shared public IPs can also produce false positives under overly strict thresholds.

Test rules using **real telemetry and authorized traffic**, backed by instant rollback switches, clear owners, and tracking of legitimate user business completion rates.

### 9.3. WAF signatures differ from overload protection

A WAF signature blocking known exploit payloads does not stop syntactically valid request floods. Conversely, quotas and concurrency controls reduce L7 load even when requests contain no known exploit. Pair **request-risk filtering** with **backend resource budgeting**.

## 10. CDN, caching, and origin shielding

CDNs serve cacheable content from the edge, reducing requests reaching origin servers. For applications with substantial public content, this is a major buffer against traffic surges.

### 10.1. Questions to resolve before caching

- Is the response truly public, or does it contain user, token, cart, or session data?
- Which path, query, header, and cookie components are required in the cache key?
- Does cache TTL match data freshness requirements?
- During backend outages, can policy-approved stale content be served?
- Is request coalescing enabled to prevent simultaneous cache misses on the same object?
- Can the origin be reached directly bypassing the CDN?
- Are per-route cache hit/miss metrics monitored and alerted on sudden miss spikes?

**Never accidentally cache personalized data across users.** A misconfigured cache rule can leak sensitive data, trading confidentiality for availability.

### 10.2. Protecting the origin

Target architecture:

~~~text
Internet Client --> CDN/WAF --> Origin
                        [Only authorized edge-to-origin paths]
Internet Client ----X------> Direct to Origin (where unrequired)
~~~

Point **X** is a policy goal enforced via trusted edge source restrictions, authenticated origin pulls, or private origin integrations. Update origin firewall rules safely whenever CDN IP ranges change. Simply keeping origin hostnames/IPs undocumented does not replace ACLs/firewalls.

### 10.3. Not every API can be cached

Endpoints handling orders, accounts, payments, real-time data, or authorization-specific responses generally require origin processing. For these, **rate limits, authentication, idempotency, circuit breakers, queues, and cost controls** matter more than caching.

## 11. Protecting backend resources and preventing cascading failures

Once traffic passes the edge, backend services still require internal safeguards against overload.

### 11.1. Bounded concurrency

Cap concurrent requests or jobs per workload class, especially around DB connection pools, search engines, and heavy endpoints. Once saturated, use **short queues, fail-fast rejection, or controlled degradation**. Unbounded queues simply convert CPU saturation into memory exhaustion and severe latency.

### 11.2. Timeouts, circuit breakers, and retry budgets

- **Timeouts:** avoid holding workers indefinitely on unresponsive dependencies.
- **Circuit breakers:** temporarily stop calling persistently failing dependencies per application logic.
- **Retry budgets:** cap retries across all tiers to prevent internal amplification.
- **Jitter:** randomize retry delays across clients to avoid synchronized spikes.
- **Deadline propagation:** pass remaining request time budgets downstream across service calls.
- **Bulkheads:** isolate resource pools across functions so a failing feature cannot starve unrelated critical pools.

For instance, if reporting becomes saturated, **bulkheads** preserve workers for login and checkout. This prioritizes **availability of critical business journeys** over keeping aggregate CPU below an arbitrary number.

### 11.3. Async jobs and work distribution

For exports, image processing, large reports, or long-running tasks, instead of holding an HTTP connection open until completion, enqueue jobs and return a status-tracking ID.

Queues themselves require **per-user/tenant quotas, pending job caps, max TTLs, idempotency, and cancellation paths**. Unbounded enqueuing merely shifts exhaustion onto workers and queue storage.

### 11.4. Databases and data services

- Cap connection pools and query timeouts aligned with business needs.
- Monitor slow queries, lock contention, and read/write hotspots.
- Enforce sensible pagination and record-count limits.
- Evaluate precomputation, proper indexing, caching, and read replicas where warranted.
- Separate DB permissions and workload classes so one backend cannot starve all shared resources.
- Track **query cost per route**, not merely frontend requests/s.

Scaling stateless app tiers horizontally does not fix a database bottleneck. Autoscaling must respect capacity limits across the entire call chain.

## 12. Combining L3/L4 DDoS protection with L7 defenses

An L7 DDoS event can simultaneously generate connection storms, TLS handshake load, or network congestion. If the uplink saturates, a WAF behind it never sees enough packets to act; **ISP, CDN, or upstream DDoS mitigation** is required.

| Dominant symptom | Defense point nearest bottleneck | Subsequent layers |
|---|---|---|
| Link nearing saturation | ISP/upstream, scrubbing, CDN ingress | Edge firewalls once volume is reduced |
| SYN/connection saturation | L3/L4 DDoS infrastructure and connection management | TLS termination, WAF |
| Heavy syntactically valid HTTPS requests | CDN/WAF, bot management, request quotas | API gateway, app concurrency |
| Database overloaded | App cost/quotas, caching, queues, DB pools | Query optimization, bounded autoscaling |
| Authoritative DNS overloaded | Distributed/Anycast DNS provider with rate protections | Health checks, authoritative architecture |
| Internal retry storm | Client retry controls, circuit breakers, service quotas | Bulkheads, admission control, telemetry |

**Each layer has distinct response latencies and owners.** Network carriers handle upstream congestion; security tunes edge/WAF controls; app teams govern endpoint costs; SREs safeguard SLOs and recovery.

### 12.1. IP allowlists and bypass risks

Allowlisting specific IP ranges works well between CDNs and origins or for private services, provided client-supplied HTTP headers are never trusted as source proof. Origin controls must authenticate real connections from trusted proxies and use **inter-component authentication** where appropriate.

In cloud/Kubernetes environments, audit public LBs, private LBs, Ingresses, NodePorts, security groups, network ACLs, host firewalls, service meshes, and peering links for unintended edge bypasses.

## 13. Protecting sensitive endpoints

### 13.1. Login, OTP, and account recovery

These endpoints carry high processing costs and specialized security requirements:

- Defend against brute-force guessing, credential stuffing, and OTP abuse keyed by identity/account.
- Calibrate rate limits by account, device, tenant, and network signals without enabling attackers to lock out legitimate users en masse.
- Preserve legitimate user access even while under heavy load.
- Enforce MFA and authorization independently of rate limiting.
- Protect credentials and never log passwords or tokens in access logs.

**Note:** serving repeated 429s to real users can itself become a self-inflicted denial of service. Evaluate policies by user segment and confidence in bot signals.

### 13.2. Public and customer-facing APIs

Allocate **quotas by plan, tenant, or client identity**, separate read/write budgets, and cap concurrent connections or in-flight requests. One high-load tenant should not starve other tenants—this is the problem of **fairness and noisy-neighbor isolation**.

If tokens leak, support rapid revocation, key rotation, anomaly alerting, and scoped permissions. An API key is not merely a quota bucket; it is sensitive credential material.

### 13.3. GraphQL and search

Rather than counting raw requests, enforce **depth/complexity limits**, pagination, query cost budgets, and execution timeouts. Identify legitimate high-cost queries and optimize or offload them so essential search remains usable.

### 13.4. Webhooks and third-party APIs

Webhooks come from external providers that may share or rotate IPs. Verify partner request signatures, cap payload sizes and concurrency, enforce idempotency, and buffer with queues. Treat IP allowlists only as supplementary controls when partner egress ranges are well managed.

Legitimate integrations retry on failure; return clear status codes and handle retries cleanly to avoid triggering retry storms.

## 14. Monitoring, detection, and L7 alert triage

Strong detection correlates **edge logs + access logs + APM + backend metrics + firewall/IDS/IPS + DNS + cloud audit logs**.

### 14.1. Signals worth correlating

| Signal | Potential meaning | Follow-up verification |
|---|---|---|
| Sharp RPS jump on one route | High usage surge or focused abuse | Campaigns, asset owner, traffic source, SLO |
| Rising p99 and worker saturation | Bottleneck inside processing chain | CPU, DB pools, queues, downstream services |
| Rising WAF challenges/blocks | Edge actively enforcing defenses | Legitimate client impact rate, rule version |
| Rising 429s | Quotas/rate limits engaging | Rate-limit keys, bot signals, legitimate journeys |
| Rising 503s | Capacity exhausted or failed dependency | Health checks, LB, app/DB metrics |
| Sudden drop in cache hits | Load surging onto origin | Deployments, cache keys, TTLs, request mix |
| Rising retry counts | Potential internal amplification | Client behavior, backoff, timeouts |
| Many source IPs, low RPS per IP | Distributed flood or organic user growth | Identity, geography, network diversity, behavior |
| Flat L3/L4 flow rates with high latency | Compute bottleneck or DB lock contention | APM traces, slow queries, job queues |

### 14.2. Illustrative synthetic log summary

~~~json
{
  "timestamp": "2026-11-28T05:00:00Z",
  "service": "order-api",
  "route": "/api/orders/search",
  "edge_request_count": 2400,
  "origin_request_count": 1850,
  "cache_hit_ratio": 0.23,
  "p95_latency_ms": 2100,
  "response_429_count": 410,
  "response_5xx_count": 175,
  "db_pool_utilization_ratio": 0.96,
  "classification": "needs-investigation"
}
~~~

This is an **illustrative example** without historical baselines or SLO thresholds, so it does not prove an active attack by itself. However, elevated requests paired with low cache hits, high p95 latency, nearly full DB pools, and error spikes warrants immediate investigation.

### 14.3. Principles for reducing false positives

1. Compare by **route, tenant, client type, and time of day/week**, never a single site-wide threshold.
2. Check **recent deployments**, marketing campaigns, and scheduled batch jobs.
3. Separate traffic from **health checks, monitoring, and approved crawlers**.
4. Verify real-user impact via synthetic transactions and business outcomes.
5. Check whether logs are sampled/aggregated or whether collectors are dropping events.
6. Separate **verified facts**, **hypotheses**, and **unknowns** in incident summaries.

NIDS/IPS can assist with traffic anomaly detection, but **L7 DoS over valid encrypted HTTPS** often lacks clear packet signatures. APM, WAF, and backend telemetry are usually required to see true resource costs.

## 15. Application-layer DDoS incident response runbook

An effective runbook defines ownership, decision rules, and reversal criteria. The phases below apply to organization-owned or authorized systems.

### Phase A — Pre-incident

1. **Define SLOs and critical journeys:** login, checkout, status lookup, customer APIs.
2. **Map network paths:** ISP, DNS, CDN, WAF, LB, origin, DB, cache, queues, and potential bypass routes.
3. **Identify bottlenecks:** peak capacity, scaling lead times, DB pools, expensive endpoints.
4. **Prepare telemetry:** dashboards for latency, errors, RPS, 429s, pools, cache misses, WAF decisions, and business outcomes.
5. **Prepare policies:** rate-limit templates, emergency controls, trusted client lists, and secondary-feature degradation plans.
6. **Confirm contacts:** on-call SRE, Security Operations, CDN/DDoS providers, app, DB, and comms/support teams.
7. **Drill:** run approved capacity drills in staging or lab environments without generating uncontrolled production load.

### Phase B — Detection and triage

1. Verify whether real users are failing or only a single dashboard looks anomalous.
2. Pinpoint the **congested path**: network, edge, TLS, gateway, app, DB, cache, queue, or downstream.
3. Gather time-aligned log/metric samples; record recent changes and assessment confidence.
4. Distinguish **legitimate surge, deployment regression, retry storm, provider outage, and suspected DoS**.
5. Estimate impact across SLOs, user segments, regions, and critical assets.

### Phase C — Mitigation

Select measures matching the **verified bottleneck**:

- **Internet link congestion:** engage upstream/CDN/DDoS provider; origin policies act too late if the uplink is full.
- **Edge load:** tune targeted WAF/rate-limit rules; avoid broad IP blocks across CGNAT traffic.
- **Heavy cache misses:** inspect cache keys, TTLs, stale policies, origin shielding, and cacheable content correctness.
- **Backend overload:** concurrency caps, request shedding, timeouts, circuit breakers, temporary degradation of non-essential features.
- **DB saturation:** restrict heavy queries, engage/tune queues, lower parallelism, and scale carefully respecting data-tier limits.
- **Retry storms:** throttle retries, enforce backoff/jitter, and curb amplifying services.

**Never flip all switches blindly at once.** Simultaneous changes obscure what worked, risk breaking business journeys, and shift pressure onto secondary services. Record rule version, timestamp, scope, and approver.

### Phase D — Mitigation verification

Monitor simultaneously:

- p95/p99 latency and success rates for critical request groups.
- Error rates, timeouts, 429s, 5xx, and business completions.
- Cache hit ratios, origin RPS, and worker/DB pool saturation.
- WAF blocks/challenges and **false positives affecting legitimate users**.
- Queue/backpressure state and downstream health.
- Whether throttling one route pushed load onto another route.

A drop in requests/s after turning on blocks **does not prove success** if legitimate users are blocked too. Success means **restoring legitimate availability**.

### Phase E — Recovery and post-incident review

1. Step down emergency mitigations gradually while watching telemetry.
2. Restore temporarily degraded features as resource budgets recover.
3. Reconcile timelines and evidence; strip out unverified speculation.
4. Audit cloud spend, autoscaling state, caches, and remaining queue backlogs.
5. Publish a postmortem detailing root causes, bottlenecks, impact scope, what worked/failed, and action owners.
6. Update SLOs, dashboards, runbooks, rules, origin architecture, and defensive tests.

## 16. Validating defenses in lab and production

Availability testing requires controlled methodology. **Never run unauthorized stress tests or traffic floods against the Internet, third-party systems, or production**, as testing can trigger real outages.

### 16.1. Non-intrusive inspection checks

You can verify basic behavior against endpoints **you administer** using single requests:

~~~bash
# Inspect response headers of a local service
curl -I --max-time 5 http://127.0.0.1:8080/

# Check listener states on an authorized Linux host
ss -lnt

# Inspect interface statistics within system privileges
ip -s link
~~~

A local service must already be listening on port 8080 to respond. These commands do not measure DDoS resilience; they illustrate **inspecting the request path** without generating heavy traffic.

### 16.2. What to validate in staging/lab

- Are quotas enforced accurately per user, tenant, and route?
- Under simulated quota breach, do error responses and `Retry-After` match client expectations?
- Do legitimate API calls below thresholds succeed with accurate results?
- Do workers, DB pools, and queues enforce bounded concurrency and timeouts?
- Do retry/backoff mechanisms prevent cumulative load buildup?
- Does the system prioritize core journeys when secondary features overload?
- Do edge/WAF actions and app logs clearly explain policy decisions?
- Can mobile/API clients and accessibility tools pass legitimate flows without breaking on challenges?
- When disabling an emergency policy, is rollback rapid and verifiable?

In production, rely on **observability, canary releases, low-rate synthetic transactions, and controlled policy rollouts**. High-intensity capacity tests require dedicated plans specifying load ceilings, windows, approvals, and live observers.

## 17. Example role-based defensive policy

This is a **conceptual** template, not vendor-specific CDN/WAF/API gateway syntax:

~~~yaml
policy_id: "orders-search-protection"
owner: "application-team"
purpose: "Maintain availability for the order search API"
scope:
  service: "order-api"
  route: "/api/orders/search"
  methods:
    - "GET"
identity:
  primary_key: "authenticated-tenant-and-user"
  fallback: "trusted-edge-client-signals"
admission:
  strategy: "cost-and-concurrency-budget"
  max_query_complexity: "calibrated-from-staging"
  burst_policy: "bounded"
failure_behavior:
  when_over_budget: "respond-429-or-degrade"
  retry_guidance: "bounded-backoff"
monitoring:
  - "p95_and_p99_latency"
  - "successful_search_completion"
  - "rejected_requests_by_reason"
  - "database_pool_wait"
  - "false_positive_review"
change_control:
  approval: "security-and-sre"
  rollback: "documented"
~~~

In production, populate **measured thresholds, vendor-specific schemas, trusted identities, and distributed counter stores**. Writing a conceptual policy alone does not instantiate a working rate limiter.

### 17.1. Key design tradeoffs requiring review

**Rate-limit state storage:** across multiple gateway instances, should per-user counters synchronize? Choosing local vs. centralized rate limiting trades consistency against latency and fault tolerance.

**When the rate-limit service fails:** fail-open risks overloading the backend; fail-closed risks blocking legitimate users. Decide per endpoint criticality and failure mode rather than enforcing one blanket choice.

**Rule administration privileges:** anyone able to edit WAF rules, bypass lists, or quotas can alter defensive posture. Cloud IAM, MFA, change auditing, and guardrails are integral parts of security design, not merely operations.

**Auditing:** record actions with rule ID, policy version, verified source identity, route, timestamp, and outcome, avoiding secrets, tokens, or unnecessary personal data.

## 18. Practice scenarios and suggested answers

### Scenario A — High traffic to static pages

Public traffic spikes to images and CSS; the CDN maintains a high cache hit ratio, the origin stays steady, and users complete tasks normally.

**Question:** should this be declared an L7 DDoS outage?

**Guidance:** no. High request counts causing no origin availability degradation may be legitimate demand or edge-absorbed events. Monitor CDN, bandwidth, and security signals, but evaluate impact via SLOs/SLIs rather than RPS alone.

### Scenario B — Search page exhausting the DB pool

Search p95 rises and the DB connection pool nears saturation while overall Internet bandwidth remains low. Other pages continue working normally.

**Question:** which layer should be prioritized?

**Guidance:** investigate **cost per search request, query plans, concurrency, pagination, and timeouts**, then apply per-route/identity quotas, appropriate caching, and backend offloading. Filtering L3/L4 at the uplink will not fix an internal DB bottleneck.

### Scenario C — IP blocking locks out real users

Per-source-IP rate limiting prevents many mobile users from logging in; traffic originates from a large NAT range.

**Question:** where is the design flaw?

**Guidance:** one IP can represent many users behind CGNAT. Combine account/session/tenant identities, behavioral signals, and trusted edge indicators, enforce business-aligned caps, and monitor false positives. Never discard all defenses simply because one key was poorly chosen.

### Scenario D — Website stays slow after scaling the DB

SREs add DB read replicas, yet latency stays high; dashboards show full API worker pools and climbing retry counts.

**Question:** why wasn't scaling the DB enough?

**Guidance:** the bottleneck may lie in application concurrency, connection handling, or a retry storm. Locate the true bottleneck and tune admission controls, timeouts, queues, retries, and bulkheads from telemetry.

### Scenario E — CDN enabled, yet origin remains heavily loaded

The origin receives high volumes of direct requests bypassing the CDN path; the edge WAF logs no matching surge.

**Question:** which protective layer is missing?

**Guidance:** edge controls do not sit on every path to the origin. Audit DNS/public exposure, firewalls/security groups, LBs, peering paths, and origin rules restricting access strictly to trusted CDN/proxy sources and authenticated connections.

### Scenario F — Mobile API breaks on bot challenges

After enabling bot challenges across all HTTP requests, web browsers work fine while mobile apps and legitimate webhooks fail validation.

**Question:** how should this be adjusted?

**Guidance:** segment clients by identity and endpoint type; use tokens, mTLS, webhook signatures, and quotas for non-browser APIs. Apply interactive challenges only where clients can complete them; test accessibility and business completion.

### Scenario G — Cloud autoscales uncontrollably, driving up costs

Autoscaling spins up instances as traffic rises, yet reporting stays slow and cloud bills surge.

**Question:** should autoscaling limits simply be raised higher?

**Guidance:** no. Inspect workload costs, DB bottlenecks, queues, caching, per-tenant quotas, and unit economics. Autoscaling adds compute capacity but does not prevent runaway costs or heavy-endpoint abuse.

### Scenario H — WAF logs show rising blocks while SLO keeps dropping

After enabling a new blocking rule, origin requests fall, yet checkout completion drops alongside them.

**Question:** is the rule effective?

**Guidance:** inspect false positives across business journeys, client types, geographies, user identities, and challenge behavior. Mitigation succeeds only when legitimate users stay served; narrow or roll back the rule and apply more accurate route-level controls.

## 19. Common mistakes

1. **Equating DoS strictly with massive bandwidth.** L7 can saturate DBs, workers, or queues at low Mbps.
2. **Believing a TCP/443 firewall suffices.** Allowing business traffic through a port does not bound API compute costs.
3. **Watching only total RPS.** Endpoints vary drastically in resource cost.
4. **Labeling every spike an attack.** Flash crowds, deployments, retry storms, and business events look similar.
5. **Over-broad IP blocking.** Mobile CGNATs, enterprise gateways, and shared proxies affect many innocent users.
6. **Filtering only at the origin when the uplink is full.** Remediate upstream if congestion occurs ahead of the origin.
7. **Forcing WAF challenges onto APIs.** Non-browser clients cannot solve interactive challenges.
8. **Caching authorization-scoped content.** Leaks data across users, breaking confidentiality.
9. **Autoscaling without budgets.** Adding compute does not fix asymmetric workloads or downstream bottlenecks.
10. **Unbounded queues.** Defer immediate failures while piling up latency and memory exhaustion.
11. **Unbounded retries.** Clients amplify outages into self-inflicted floods.
12. **Forgetting direct-to-origin paths.** WAFs/CDNs only protect traffic flowing through them.
13. **Ignoring east-west traffic.** Internal services can overload backends outside Internet WAF visibility.
14. **Ignoring business completion metrics.** Fewer requests mean nothing if real users are blocked.
15. **Failing to monitor logging pipelines.** Dropped logs under load distort incident conclusions.
16. **Weak control over mitigation permissions.** One IAM/rule change can disable defenses or open bypasses.
17. **Untested rollbacks.** Stale emergency policies linger after incidents and break users.
18. **Treating 429s as pure failure.** Used properly, controlled shedding preserves priority SLOs and shields backends.

## 20. L7 DoS/DDoS defense design and operations checklist

- [ ] Define SLOs/SLIs for critical business journeys.
- [ ] Diagram Internet/ISP/CDN/WAF/API gateway/origin/cache/DB/queue paths.
- [ ] Verify the origin accepts no unauthorized direct-access bypass paths.
- [ ] Profile request cost and authentication requirements per endpoint.
- [ ] Establish baselines for RPS, p95/p99, success/429/5xx, backend saturation, and cache hit ratios.
- [ ] Apply rate limits/quotas keyed appropriately by identity, tenant, route, or cost.
- [ ] Account for source-IP filtering limits under NAT and IPv6.
- [ ] Enforce concurrency caps, timeouts, bounded queues, circuit breakers, and retry budgets.
- [ ] Design CDN caching, stale policies, and safeguards against caching private data.
- [ ] Protect login, OTP, search, GraphQL, reporting, and webhook endpoints according to their functions.
- [ ] Separate handling for web browsers, mobile apps, and machine-to-machine APIs.
- [ ] Provision upstream mitigation if links or perimeter devices risk saturation.
- [ ] Monitor WAF decisions, false positives, and business transaction completions.
- [ ] Integrate firewalls/IDS/IPS, DNS, VPN/NAC, and cloud audit trails per the threat model.
- [ ] Lock down and audit permissions to modify WAF/rate-limit/CDN/security group policies.
- [ ] Maintain dashboards, alerts, owners, and runbooks for each primary bottleneck.
- [ ] Reconstruct incident timelines with documented change and rollback evidence.
- [ ] Run bounded lab/staging tests verifying both allow and reject behaviors.
- [ ] Maintain plans for queue backlogs, cloud cost spikes, and post-incident recovery.
- [ ] Periodically review rules, quotas, dependencies, and SLOs as architecture or traffic evolves.

## 21. Summary

**Application-layer denial of service** exploits the gap between request-generation effort and actual application serving capacity. L7 DDoS can span many sources using syntactically normal HTTP/API requests, so **conclusions cannot rely solely on IP counts, raw RPS, or single signatures**. Monitor overall load, per-endpoint cost, backend bottlenecks, and legitimate user impact together.

Sustainable defense combines **upstream/CDN protection, WAFs, identity- and function-aware rate limiting, origin shielding, safe caching, concurrency and backpressure controls, bounded DB/queue architectures, observability, and runbooks**. Within SECURITY_NETWORK_SECURITY, firewalls, VPN/NAC, IDS/IPS, DNS, and cloud controls define paths, restrict access, and detect anomalies. When designs anchor on **business availability SLOs**, operations teams can blunt adverse load while keeping services accessible to authorized users.
