# HTTP flood: Detecting and protecting web services against application-layer DDoS

## 1. What is an HTTP flood?

An **HTTP flood** is a form of **application-layer (Layer 7) denial-of-service attack using HTTP traffic**, in which large volumes of requests are sent to a website, API, or web service to exhaust resources or prevent legitimate users from using the service normally. Impacted targets can include reverse proxies, application servers, caches, databases, authentication systems, task queues, or downstream dependencies.

An HTTP flood does not necessarily involve high bandwidth. **A tiny HTTP request can trigger heavy processing** if it forces the backend to run complex queries, multi-step authentication, or fan-out calls to multiple downstream services. Consequently, a system with ample remaining link bandwidth can still exhaust CPU, connection pools, databases, or request workers.

In the **DDoS** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic connects directly to defense-in-depth architecture: **firewalls, network segmentation, DNS, VPNs, IDS/IPS, traffic monitoring, WAFs, CDNs, connection authentication, and cloud security**. A firewall blocking unauthorized network access is necessary, yet rarely sufficient to decide whether a syntactically valid HTTPS request should consume application resources.

**Learning objectives:**

1. Distinguish HTTP floods from bandwidth-saturating attacks, application faults, and legitimate user surges (*flash crowds*).
2. Understand the defensive implications of HTTP GET/POST, HTTP/1.1, HTTP/2, and HTTP/3.
3. Analyze edge, WAF, load balancer, origin, and database metrics to identify the root cause of service degradation.
4. Design layered protection: CDNs, caching, rate limits, bot management, challenges, admission control, and backend resource caps.
5. Write an **illustrative** rate-limiting policy and understand the risks of falsely blocking legitimate users.
6. Build an incident response playbook, safe test plan, and recovery criteria.

> **Safe practice:** examples use synthetic metrics, sample configs, and **analysis of collected logs**. Never build tools to send HTTP floods or run load tests against systems outside your management authority. Load testing requires isolated environments or approved testing programs with explicit load ceilings, stop switches, and accountable owners.

## 2. Application-layer mechanics of HTTP floods

### 2.1. Why small requests create massive impact

A web request traverses multiple processing stages:

~~~mermaid
flowchart LR
    C["Client / browser"] --> E["DNS + CDN / Edge"]
    E --> W["WAF + bot / rate policy"]
    W --> L["Load balancer"]
    L --> A["Web / API origin"]
    A --> D["Database / cache"]
    A --> I["Identity / external API"]
    W -. "Logs / signals" .-> S["SIEM / monitoring"]
    A -. "APM / metrics" .-> S
~~~

A request served directly from a CDN cache consumes minimal origin resources. By contrast, a request hitting a dynamic endpoint may require authentication, authorization, database queries, response rendering, object storage reads, and external service calls. If syntactically valid requests surge, a **bottleneck** can form at any component.

Not every expensive request is an attack. Legitimate business operations like search, report exports, and checkout genuinely require significant resources. Good defense identifies and prioritizes traffic in context instead of applying one uniform threshold site-wide.

### 2.2. Cost asymmetry concept

Let:

- \(R\): request arrival rate at a component, measured in **requests/second (RPS)**.
- \(C\): average processing work per request, such as CPU time, database operations, or dependency calls.
- \(K\): effective processing capacity of the component under defined operating conditions.

A **qualitative** model can be written:

\[
\text{Resource pressure} \propto R \times C
\]

When generated work exceeds the bottleneck's sustainable capacity, queues and latency typically climb first, followed by timeouts, rejections, or 5xx errors. This is **not** a precise formula for predicting safe RPS: real systems involve multiple queues, caches, concurrency limits, request variance, and autoscaling mechanics.

For example, two endpoints may both receive 200 RPS, yet one returns static cached data while the other queries a database and calls third-party APIs. Their origin impact differs dramatically.

### 2.3. Assets requiring protection

| Asset | Degradation pattern under overload | Data to monitor |
|---|---|---|
| Edge/CDN/WAF | Elevated request handling, unusual rule/challenge activity | Edge RPS, actions, cache hits, errors, and latency |
| Load balancer/reverse proxy | Exhausted connections, queues, workers, or upstream connection limits | Active connections, upstream errors, queues, p95/p99 |
| Web/API workers | CPU/heap/threads/event-loop saturation | Saturation, request queues, timeouts, RPS per route |
| Database | Exhausted connection pools, slow queries, lock contention | Connections, query latency, CPU/IO, pool wait times |
| Cache/session store | Hot keys, rising misses, connection pool or memory pressure | Hit/miss rates, evictions, latency, errors |
| IdP/auth service | Login or token verification overload | Authentication rate, 429s, errors, downstream dependencies |
| Third-party services | API quotas or high latency causing cascading slowdowns | Dependency failures, retry volumes, circuit-breaker states |
| Telemetry | Excessive logs, pipeline lag, or dropped events | Ingestion lag, dropped logs, sampling, cost |

The goal of DDoS defense is **maintaining critical functionality for legitimate users**, not merely driving incoming request counts down as low as possible.

## 3. HTTP flood pressure patterns defenders must recognize

### 3.1. Traffic surges targeting a single endpoint

When heavy requests focus on one path, its backing component becomes the bottleneck. Static endpoints generally cache well; endpoints performing queries or authentication consume far more resources. Defenders need **RPS broken down by route/endpoint group**, not only site-wide totals.

### 3.2. Traffic hitting dynamic or uncacheable APIs

Endpoints returning user-specific data, requiring authentication, performing writes, or generating real-time reports generally cannot be cached broadly. Under rising load, apps may also increase database connections, IdP calls, or queue pressure. Policies should apply **resource/identity-aware limits reflecting actual cost**, rather than sharing a single rate limit with static images.

### 3.3. Distributed sources

DDoS commonly involves many traffic sources, so **any single IP may exhibit low RPS**. Per-IP rate limits remain useful in certain scenarios yet miss distributed floods. Defense must combine **contextual IP/ASN/geo signals, sessions, tokens, cookies, endpoints, access behavior, bot scores, and application telemetry**. Conversely, one high-volume IP may represent a NAT gateway serving many real users.

### 3.4. Traffic closely resembling legitimate users

HTTP floods can issue requests that are completely valid in method, headers, and URLs. Differences appear in **volume, cadence, session-to-behavior coherence, resource consumption, business-journey completion rates, and temporal context**. You cannot reliably declare an attack solely from HTTP 200 status codes or User-Agent strings.

### 3.5. Distinguishing from related phenomena

| Phenomenon | Primary impact mechanism | Difference from HTTP flood |
|---|---|---|
| **Volumetric DDoS** | Saturates network bandwidth or infrastructure with massive traffic | HTTP floods can succeed without filling bandwidth |
| **SYN flood** | Pressures TCP connection state and listener acceptance | HTTP floods operate at the request layer after transport succeeds |
| **Slow HTTP / slow connections** | Holds connections and worker slots open over long periods | Exhausts connections over time; still L7 DoS, distinct from burst HTTP floods |
| **Flash crowd** | Genuine user surge driven by events, campaigns, or news | Technical symptoms look similar, yet legitimate traffic must be prioritized |
| **Legitimate bots** | Crawlers, automated integrations, health checks, authorized tests | Manage via identity/quotas and schedules rather than treating all bots as hostile |
| **Application outages** | Bad deploys, slow queries, dependency outages | Can trigger 5xx spikes and retry storms without incoming traffic growth |

Elevated traffic and 5xx errors alone do not confirm **DDoS**. Analyze progression, behavioral signals, system impact, and recent operational events.

## 4. What HTTP/1.1, HTTP/2, and HTTP/3 mean for defense

| Version | Key characteristics | Implications for monitoring and control |
|---|---|---|
| **HTTP/1.1** | Uses keep-alive; connections reuse across sequential requests | Counting new TCP connections does not reflect request volume |
| **HTTP/2** | Multiplexes many concurrent streams/requests over one TCP connection | Measure requests, streams, and concurrency—not just TCP connections |
| **HTTP/3** | Runs HTTP over QUIC, typically on UDP/443 | TCP/443-only filters miss HTTP/3 traffic paths |

**Never substitute connection counts for RPS.** A handful of connections can emit thousands of requests; conversely, many idle connections do not prove matching application request volume.

Limits on **max concurrent streams, request body size, header size, handshake rate, idle timeouts, request timeouts, and upstream concurrency** provide platform-dependent protection. Tune them to capacity and application behavior, as overly tight bounds break legitimate mobile apps and HTTP/2/3 browsers.

**TLS** is a critical factor: while traffic remains encrypted, network devices outside TLS termination only see IPs, ports, and limited metadata—not paths, cookies, or HTTP payloads. To enforce L7 rules, place visibility and enforcement at **CDNs, WAFs, reverse proxies, or authorized decryption points**. Never assume perimeter IDS/IPS appliances can inspect HTTPS payloads.

## 5. Where HTTP floods appear in the architecture

~~~mermaid
flowchart TD
    A["Real users and unwanted traffic"] --> B["DNS / CDN / Anycast edge"]
    B --> C["Bot protection / WAF / L7 rate limiting"]
    C --> D{"Edge decision"}
    D -- "Block / challenge / throttle" --> X["Dropped or verification required"]
    D -- "Allow" --> E["Load balancer / reverse proxy"]
    E --> F["Origin / API"]
    F --> G["Cache / Database / IdP"]
    B -. "Edge metrics" .-> M["Monitoring / SOC"]
    C -. "Action logs" .-> M
    F -. "APM + 5xx + saturation" .-> M
    G -. "Dependency metrics" .-> M
~~~

The **edge** defends close to traffic origins; the **origin** runs the core application. Effective strategy not only filters anomalous requests at the edge, but also builds an origin that **tolerates faults, bounds resources, and recovers quickly** when partial flood load slips through or legitimate demand surges.

### 5.1. When a CDN helps

For properly cached content, CDNs answer vast numbers of requests without hitting the origin each time. However, enabling a CDN **does not automatically solve** floods hitting dynamic or authenticated endpoints. Evaluate cache eligibility and hit ratios per route group.

### 5.2. When WAF/bot management helps

WAFs and bot-management layers evaluate requests using rules, behavioral signals, sessions, origins, and tailored challenges. Depending on policy, they can block, challenge, throttle, or log only. Enabling a WAF rule **does not guarantee** all HTTP floods are stopped: traffic may evade rule patterns or reach the origin directly if bypass paths remain open.

### 5.3. When upstream protection is required

If upstream links or perimeter appliances saturate, origin-side rate limits act **too late** because traffic has already consumed upstream capacity. Engage ISPs, CDNs, or DDoS mitigation providers ahead of the link. Conversely, when bandwidth is healthy yet the database is overloaded, focus on **L7 protections and origin/dependency capacity**.

## 6. Signals for detecting HTTP floods

### 6.1. Multi-layer observation

| Metric group | Examples to monitor | Questions answered |
|---|---|---|
| **Edge traffic** | RPS, peak bursts, sources, network groups, paths, HTTP versions | Where is traffic surging and which endpoints are hit? |
| **WAF/bot** | ALLOW/BLOCK/CHALLENGE actions, rule IDs, challenge pass rates, bot signals | How many requests are stopped before reaching origin? |
| **Cache** | Hit ratios, origin fetch rates, bytes served at edge vs. origin | Is the edge absorbing load or spilling it to origin? |
| **Application** | p50/p95/p99 latency, 5xxs, request concurrency, queues, timeouts | Are legitimate users experiencing degradation? |
| **Infrastructure** | CPU, RAM, connection pools, worker/event-loop saturation | Is the bottleneck at the reverse proxy or app server? |
| **Database/IdP** | Query latency, DB pool waits, locks, downstream rate limits/quotas | Is work amplifying into backend dependencies? |
| **User experience** | Login/checkout success rates, completed business transactions | Are critical journeys still functioning? |
| **Operations** | Deployments, campaigns, maintenance, pre/post origin errors | Could this be a flash crowd or non-DDoS fault? |

**RPS** tracks request rate; **p95** is the threshold below which roughly 95% of measured samples respond within the window. Never rely solely on averages: one user cohort may hit severe latency while averages stay low.

### 6.2. Patterns worth investigating

- Unusually high RPS on specific endpoints without matching growth in completed business transactions.
- Origin RPS and database operations surging even though cacheable traffic or legitimate user counts stay flat.
- Abnormally high cache miss rates on normally well-cached routes after ruling out releases and cache-policy edits.
- p95/p99 latency, request queues, or connection pools climbing alongside traffic.
- Surging challenges/blocks or shifted session behavior flagged by bot-management telemetry.
- Rising 429/503 or 5xx responses somewhere in the chain—pinpoint **which layer emitted the status code**.

Every signal is merely a **hypothesis**. Promotions, ticket drops, app launches, or cache-invalidating deployments can produce nearly identical graphs.

### 6.3. Separating edge metrics from origin metrics

If the edge absorbs 50,000 RPS while the origin handles 500 RPS smoothly, defenses may be **absorbing load cleanly**. Conversely, 3,000 edge RPS hitting a heavy database-backed search API can topple the origin. Always measure **request rates at each hop in the chain**, rather than treating total edge RPS as backend load.

## 7. Analyzing a synthetic metric set

Assume an e-commerce platform shows the following dashboard figures across two 5-minute windows:

| Metric | Normal | Anomalous | Initial observation |
|---|---:|---:|---|
| Edge requests/s | 800 | 12,000 | 15x increase |
| Origin requests/s | 450 | 8,500 | Origin bearing most of the surge |
| Cache hit ratio on cacheable routes | 82% | 28% | Check route mix and cache changes |
| API p95 latency | 140 ms | 1,900 ms | Severe API degradation |
| Origin 5xx rate | 0.2% | 11% | Rising app or upstream errors |
| Database pool wait p95 | 8 ms | 740 ms | Likely downstream bottleneck |
| Purchase completion rate | 94% | 61% | Direct real-user impact |

**All figures are synthetic.** The **15x edge jump** is simply 12,000 / 800, **not** a universal DDoS threshold. The cache hit ratio applies solely to **cache-eligible requests** and does not mean every edge request is cached.

### 7.1. Sound reasoning chain

1. Edge RPS jumped, so examine **routes, sessions, sources, and timing** against marketing schedules and legitimate activity.
2. Origin RPS climbed sharply, showing the edge is not shedding enough load; inspect WAF/CDN rules and caching behavior.
3. API p95 and DB pool waits rose together; the API/DB may be the bottleneck. Inspect CPU, queues, queries, and downstream dependencies.
4. Purchase completion dropped: **operational objectives are degraded**, so prioritize protecting legitimate checkout paths over cutting raw RPS.
5. Declare "DDoS" only after corroborating request behavior, logs, and ruling out alternatives (deployments, flash crowds, database faults).

### 7.2. Avoiding premature conclusions

**High p95 latency does not automatically prove an attack.** An unindexed query, cache misconfiguration, or IdP outage can also spike 5xx rates. **Many source IPs do not prove a botnet**, nor do high requests from one IP prove malice given shared NATs or legitimate integrations.

## 8. Designing telemetry for HTTP flood investigation

### 8.1. Essential log fields

An ideal edge or reverse-proxy request record captures:

| Field | Purpose |
|---|---|
| UTC timestamp | Correlate across edge, WAF, origin, and dependencies |
| Request ID / trace ID | Follow a single transaction across systems |
| Host and normalized route | Pinpoint stressed applications and endpoints |
| HTTP method/version | Distinguish GET/POST and HTTP/2/3 |
| Response status and status emitter | Did 429/403/503 come from edge or origin? |
| Latency and upstream time | Locate where delays accumulate |
| Cache status | HIT, MISS, BYPASS, or equivalent |
| WAF action / rule ID | Which rule blocked, challenged, or allowed? |
| Client identity/segment (where appropriate) | Session, token, API consumer, user tier |
| Source IP and trusted proxy chain | Trace real origin with NAT/CDN context |
| Bytes sent/received, request size | Analyze bandwidth and cost |
| Origin status, upstream server | Trace backend bottlenecks and faults |

**Protect log data:** query strings, headers, cookies, tokens, emails, and user payloads can contain sensitive data. Never log raw credentials or secrets; minimize stored fields, enforce access controls, and set retention aligned with policy.

### 8.2. Sanitized JSON log example

~~~json
{
  "time": "2026-11-28T06:00:00Z",
  "request_id": "lab-req-0001",
  "route": "/api/search",
  "method": "GET",
  "http_version": "2",
  "response_status": 429,
  "response_source": "edge_rate_limit",
  "edge_action": "throttle",
  "cache_status": "BYPASS",
  "latency_ms": 12,
  "upstream_time_ms": null,
  "client_class": "anonymous",
  "origin_reached": false
}
~~~

This is an **illustrative schema**, not a mandatory vendor format. In real investigations, know which fields exist only at the edge, which exist at the origin, and which are sampled.

### 8.3. Passive analysis of collected logs

If a lab provides `sample-edge-access.jsonl` matching the schema above, use a **read-only file inspection command** to tally top routes:

~~~bash
# Read authorized local logs only; generates zero HTTP traffic.
jq -r 'select(.route != null) | .route' sample-edge-access.jsonl \
  | sort \
  | uniq -c \
  | sort -nr \
  | head
~~~

This output reflects only **log lines per route** in that file; if logs are sampled or dropped, line counts do not equal true request totals. Furthermore, raw route counts reveal nothing about processing cost without latency, cache status, and dependency telemetry.

## 9. Multi-layered defense against HTTP floods

### 9.1. Edge/CDN layer: absorb and offload

- Cache public, static, or eligible responses to reduce origin fetches.
- Place WAFs and rate limiting ahead of the origin so backends avoid unnecessary request processing.
- Leverage distributed/Anycast edge capacity or DDoS mitigation providers where architecture and risk warrant.
- Lock down the origin to accept connections solely through authorized paths (e.g., CDN/load balancer/private connectivity) **where appropriate**, closing public origin hostnames/IPs that bypass the WAF.
- Keep monitoring edge health and logs, as a calm origin dashboard can mask heavy abnormal load battering the edge.

**Never blindly cache personalized or authenticated content.** Cache rules must respect `Cache-Control`, cookies, `Authorization`, `Vary`, cache keys, and user isolation. A flawed cache rule can cause a data leak far worse than the performance issue it tried to fix.

### 9.2. WAF/bot layer: contextual enforcement

Depending on platform, controls may include:

- Rate limits keyed by route, session, API key, user identity, or meaningful combinations.
- Request-shape validation, protocol anomaly checks, and application policies.
- Bot reputation or behavioral scoring aligned with security and privacy goals.
- Selective challenges for low-trust traffic, with clean exemptions for machine-to-machine APIs and assistive technologies.
- Rule progression from **log-only → challenge/throttle → block** while monitoring false positives.

Never treat **User-Agent, a single IP, country, or ASN** as sole proof for blocking. Those attributes overlap between legitimate users and unwanted sources, and shift across proxies/NATs.

### 9.3. Load balancer/reverse proxy layer: bound consumption

- Cap concurrent connections/requests, header/body sizes, and stage timeouts sensibly.
- Enforce tighter rate or concurrency caps on expensive endpoints.
- Keep queues **bounded** so infinite waiting does not exhaust memory.
- Configure health checks, retry limits, and circuit breakers to prevent incident amplification.
- Separate control/management paths from public traffic to preserve operational access under load.

### 9.4. Application and data layer: preserve stability

- Cache safe results under strict data and authorization rules.
- Isolate worker pools or quotas separating sensitive endpoints from expensive ones where architecture permits.
- Optimize queries, indexes, connection pools, and bound downstream fan-out.
- Implement **admission control / load shedding**: drop low-priority work early when saturated rather than letting everything time out.
- Enforce **idempotency** and safe retry handling on writes to prevent duplicate transactions when clients retry.
- Use explicit circuit breakers and timeouts so one failing dependency cannot take down the whole API.

**Autoscaling is not a substitute for DDoS controls.** It incurs startup lag, quota caps, and cost spikes; in many architectures, spinning up more web pods simply pushes heavier load onto the same shared database.

## 10. Rate limiting: sound design over blind blocking

### 10.1. Choosing limiting keys

| Key | Strengths | Risks/limitations |
|---|---|---|
| **Client IP** | Simple; works prior to login | NAT/CGNAT groups many users under one IP; distributed IPs reduce impact |
| **User/session** | Fairer once authenticated | Requires trusted identity; consider multi-device and multi-session usage |
| **API key/tenant** | Suits machine-to-machine APIs and customer quotas | One tenant may span many users; leaked keys need protection |
| **Route/operation** | Matches per-endpoint cost and criticality | Requires normalized route management as APIs evolve |
| **Composite keys** | Caps both global load and per-user/endpoint usage | Higher complexity and state tracking cost |

**Never blindly trust client-supplied headers** such as `X-Forwarded-For` without defining trusted reverse proxies and normalizing proxy chains. Otherwise, attackers can spoof identities in logs/limiters, or else every client gets lumped under the CDN/edge IP.

### 10.2. Two foundational models

**Fixed window:** counts requests per discrete interval. Easy to implement, yet permits bursts at window boundaries.

**Token bucket:** each entity holds up to \(B\) tokens; tokens refill at rate \(r\) tokens/second. Each eligible request spends a token; when empty, requests are throttled, delayed, or rejected per policy.

~~~text
Illustrative token bucket for a hypothetical client group:

Capacity B      = 20 tokens
Refill rate r   = 5 tokens / second
Request cost    = 1 token / request

Full bucket state: absorbs a short burst.
Sustained acceptance is then capped by the refill rate.
~~~

The numbers **20 and 5** are **illustrative math examples**, not recommended production limits. Real thresholds must come from legitimate traffic distributions, variance, endpoint criticality, backend capacity, and user experience.

### 10.3. Illustrative Nginx rate-limit snippet

~~~nginx
# LEARNING EXAMPLE - do not deploy directly without review.
# Place inside a valid nginx config and verify contexts and request paths.
http {
    limit_req_zone $binary_remote_addr zone=login_per_ip:10m rate=5r/s;

    upstream app_backend {
        server 127.0.0.1:8080;
    }

    server {
        listen 8081;

        location = /api/login {
            limit_req zone=login_per_ip burst=10 nodelay;
            limit_req_status 429;
            proxy_pass http://app_backend;
        }
    }
}
~~~

In this illustrative config:

- `limit_req_zone` defines a state zone and an average rate of **5 requests/second per IP key**.
- `burst=10` allows short bursts per the module's queuing mechanics before rejecting excess requests; `nodelay` controls how burst requests are dispatched.
- `limit_req_status 429` returns **HTTP 429 Too Many Requests** when throttled; verify your Nginx version's behavior and ensure clients handle the response gracefully.
- Listening on **8081** simply demonstrates structure, not production HTTPS or WAF setup.

**Critical caveat:** if Nginx sits behind a CDN/load balancer without proper real-client-IP configuration and trusted-proxy lists, `$binary_remote_addr` resolves to the proxy's IP. All real users would then share one bucket. Moreover, protecting `/api/login` leaves other endpoints uncovered unless configured separately. Never copy `5r/s` blindly just because it appears here.

### 10.4. 429, Retry-After, and client retries

HTTP **429 Too Many Requests** indicates rate limiting. Servers can include **Retry-After** when appropriate to guide retries; clients should apply backoff and jitter per API contracts. If clients retry every 429/503 immediately, they create a **retry storm**, worsening the outage.

**403** typically signals policy/access denial; **429** signals rate limiting; **503** signals temporary unavailability. Because edges/WAFs vary in status mapping, record **which layer returned the status** rather than guessing from the code alone.

## 11. Protecting origins and dependencies

### 11.1. Locking down origin ingress by design

If an app should only be reached via CDN/WAF, restrict direct origin access **using provider- and architecture-appropriate mechanisms**: edge source allowlists, edge-to-origin authentication, private endpoints, network policies, or supported tunnels. Relying solely on obscure hostnames or static IP allowlists risks gaps when edge IPs rotate or alternate routes exist.

### 11.2. Protecting databases and authentication services

Cap concurrent work according to backend cost:

- Database-heavy search APIs: enforce concurrency caps, query optimization, and caching.
- IdP-dependent logins: enforce identity/route quotas and shedding safeguards.
- Data export/reporting endpoints: offload to async queues with resource throttling.
- APP–DATA access: enforce default-deny networking, opening only required ports alongside IAM/RBAC and DB authentication.

When backends saturate, **fail fast or bound queues** rather than accumulating endless requests and retries. Resource isolation prevents low-priority jobs from starving login, checkout, or core APIs.

### 11.3. Maintaining operational readiness during incidents

Keeping monitoring, management paths, DNS, IdP, and policy-management consoles reachable is vital during HTTP floods. Network segmentation, scoped permissions for WAF/DNS edits, and MFA-protected admin accounts prevent mistakes or abuse while responders work under pressure.

## 12. Distinguishing HTTP floods from flash crowds

Ticket sales or promotions can drive traffic several times above normal with zero malicious intent. **Blocking real customers** causes serious business harm, so weigh multiple evidence streams:

| Indicator | Can appear in HTTP flood | Can appear in flash crowd |
|---|---|---|
| Sharp RPS jump | Yes | Yes |
| Traffic from many regions/IPs | Yes | Yes |
| Cache and DB overload | Yes | Yes |
| Gap between requests and completed transactions | Possible | Possible, if overload breaks the app |
| Challenge response behavior | May be low or anomalous | Generally high for real browsers, though device-dependent |
| Correlation with campaigns/events | Not necessarily | Usually backed by clear business evidence |
| Session/behavioral patterns | Often anomalous | Generally aligns with expected business journeys |

No single row is an absolute rule. Coordinate **Security, SRE/Operations, Product, Marketing, and app owners** to classify events and choose load-shedding strategies. Under uncertainty, favor **low-collateral actions** with close monitoring and fast rollback.

### 12.1. Protecting legitimate users

- Account for users behind NAT/CGNAT, corporate proxies, mobile carriers, and authorized integrations.
- Avoid interactive challenges on machine-to-machine APIs or barriers harming assistive-tech users.
- Apply tenant/API-key quotas where feasible with clear budgets and alerts.
- Provide clear error messages, bounded retries, and predictable queuing.
- Attach **expiration times and step-down criteria** to any broad emergency rules so they retire once load normalizes.

## 13. HTTP flood incident response playbook

### Phase A — Detection and impact validation

1. Receive alerts on RPS, origin saturation, latency, 5xx spikes, or failing user transactions.
2. Confirm impact on **critical** endpoints: login, checkout, core business APIs, and DNS/IdP dependencies.
3. Record UTC timestamp, app name, routes, edge/origin RPS, status codes, and recent changes.
4. Distinguish deployment/dependency faults, flash crowds, automated abuse, and suspected HTTP floods; log hypothesis confidence.

### Phase B — Triage and scoping

1. Pinpoint which endpoints or apps are pressured; compare edge vs. origin to see where load is absorbed.
2. Inspect WAF actions, bot signals, cache hits, sessions/tenants, arrival rates, and time trends.
3. Trace from load balancer to API and database: pool waits, queues, CPU, dependency errors.
4. Determine whether impact is L7, L3/L4, or hybrid; if upstream bandwidth saturates, engage network/CDN providers early.

### Phase C — Risk-calibrated mitigation

1. Enforce rules at the **earliest layer possessing sufficient context**, typically WAF/CDN/reverse proxy.
2. Favor **per-route/identity rate limits**, selective challenges, and targeted caching; avoid sweeping blocks off one metric.
3. Shield the origin via admission controls, connection/concurrency caps, and dependency load shedding.
4. Keep critical paths flowing; never alter DNS, firewalls, or routes without a tested rollback plan.
5. Watch rule effects immediately: legitimate users, 429/403s, origin errors, latency, CPU/DB, and business conversions.

### Phase D — Recovery and post-incident review

1. Once load stabilizes, step down emergency rules carefully; never leave temporary blocks unowned forever.
2. Re-verify CDN/WAF health, origin health, and business SLOs.
3. Archive timelines, evidence, rule IDs, config diffs, provider tickets, and key decisions.
4. Capture lessons learned: costly endpoints, blind spots, false positives, caching, plan limits, redundancy, and cross-team coordination.

~~~mermaid
flowchart TD
    A["Traffic or SLO degradation alert"] --> B["Verify real-user impact"]
    B --> C["Compare edge - WAF - origin - dependencies"]
    C --> D{"Root cause sufficiently clear?"}
    D -- "No" --> E["Investigate deploys, flash crowds, dependency faults"]
    E --> C
    D -- "Abnormal traffic confirmed" --> F["Apply selective L7 mitigations"]
    F --> G["Measure 429/403, 5xx, p95, conversion rate"]
    G --> H{"SLOs restored with acceptable false positives?"}
    H -- "No" --> I["Tune rules / protect origin / coordinate provider"]
    I --> G
    H -- "Yes" --> J["Stabilize, retire temp rules, run postmortem"]
~~~

### 13.1. Role assignments

| Team | Primary responsibilities |
|---|---|
| Security/SOC | Investigate indicators, tune WAF/bot/IDS rules, watch blocks, preserve evidence |
| SRE/NOC | Assess latency/5xx, capacity, routing, CDN, load balancers, recovery |
| App/DB team | Identify costly endpoints, dependency bottlenecks, implement load shedding |
| Product/Support | Assess customer impact, verify legitimate events, manage user comms |
| CDN/ISP provider | Coordinate when edge capacity is exceeded, upstream congests, or managed scrubbing is needed |

Follow your organization's governance; never let multiple teams push conflicting rule edits to the same service during an incident.

## 14. Safely testing HTTP flood protections

### 14.1. What needs to be proven

| Test ID | Objective | Acceptance criterion |
|---|---|---|
| **OBS-01** | Sufficient edge/origin telemetry | RPS, routes, actions, latency, and statuses align chronologically |
| **RATE-01** | Rate-limit rules fire accurately | **Approved lab test requests** exceeding thresholds trigger policy; rule ID logged |
| **ALLOW-01** | Legitimate access unblocked | Test users complete scripted business journeys cleanly |
| **NAT-01** | Multiple users behind shared proxy/NAT | Rules avoid collapsing unrelated users under one unintended identity |
| **CACHE-01** | Cacheable content served at edge | Cache hits logged with zero personal data leakage |
| **ORIGIN-01** | No unintended origin bypasses | Origin ingress strictly obeys approved architecture |
| **APP-01** | Critical endpoints prioritized | Under small controlled load, critical paths hold expected SLOs |
| **RECOV-01** | Emergency rule rollback | Baseline posture and legitimate access restore cleanly |

Tests require defined **inputs, rate/concurrency caps, duration, stop triggers, owners, logging, and expected impact**. Never run real floods or attack public systems to prove defenses work.

### 14.2. Observing a single legitimate request

~~~bash
# One HEAD request to an authorized lab endpoint;
# this command does not generate flood traffic.
curl -I --connect-timeout 3 --max-time 10 \
  https://web.lab.example.test/health
~~~

In a lab, configure DNS and TLS certificates for the illustrative hostname; otherwise the connection fails. A **single request** verifies path and response at that moment, not rate-limit behavior under load. Testing rate limits requires calibrated tools in a **load-capped lab**, never unrestrained request loops.

### 14.3. Approved load-testing environments

When load testing is genuinely needed, ensure:

- A representative staging/lab environment using non-sensitive test data.
- Pre-approved RPS, concurrency, duration, budget limits, and a **kill switch**; ramp load sequentially inside bounds.
- Independent monitoring capturing edge, WAF, origin, database, and SLOs.
- Test scenarios covering both legitimate flows and flows **intended** to trigger throttles/challenges.
- Sign-off from app owners, ops, and CDN/ISP providers if tests touch shared infrastructure.
- Abort and recovery procedures if latency, errors, or saturation cross safety thresholds.

Always report exact **environment and tested configuration**; never extrapolate production capacity straight from a tiny lab test.

## 15. Case study: search API overloaded under surging traffic

### 15.1. Hypothetical architecture and event

A retailer runs CDN/WAF, load balancers, an API cluster, and a database. Static assets cache well, yet the search API serves real-time inventory requiring multi-table queries per call. Edge RPS jumps, with roughly 70% of new traffic hitting search endpoints.

SREs observe climbing API p95 and high DB pool waits while Internet links remain unsaturated. Security sees high-frequency sessions, yet Product is concurrently running an ad campaign.

**Key insight:** neither the 70% share nor the traffic spike alone proves DDoS. Responders must untangle genuine new shoppers, session habits, and unwanted automated traffic—which often overlap.

### 15.2. Multi-layer analysis

| Observation | Meaning | Investigative step |
|---|---|---|
| High CDN cache hit for images, low for search API | Cache shields media, yet search hits origin | Split dashboards by route and cache eligibility |
| High API p95, rising DB pool waits | Downstream dependency bottleneck | Check slow queries, pools, result caching, fan-out |
| 429/403 jump after WAF rule activation | Rule is firing, potentially hitting real shoppers | Check rule IDs, challenge pass rates, support tickets |
| Revenue/completed purchases drop | Business impact underway | Prioritize keeping checkout alive |
| Concurrent marketing campaign | Likely flash crowd or mixed traffic | Cross-check campaign timing, referrals, valid sessions |

### 15.3. Mitigation plan

1. Separate **search**, **product detail**, and **checkout** across dashboards and policies.
2. Apply **cost-calibrated** edge limits on search using session/identity/tenant and NAT awareness to curb false positives.
3. Cache eligible public search responses safely, keeping personal data out of shared caches.
4. Cap concurrent DB queries, tune queries, and enforce admission control to protect checkout.
5. Roll out new rules in observe mode or scoped canary; watch status codes, p95, DB load, and conversion rates.
6. Once stabilized, review emergency rules, assign owners, and set step-down criteria.

**Case conclusion:** effective defense is not merely "blocking more requests," but **relieving pressure on the bottleneck while preserving core functionality for legitimate users**.

## 16. Common mistakes

| Misconception | Why it is wrong | Improvement |
|---|---|---|
| "HTTP floods always require massive bandwidth." | L7 can stall CPU/DB at modest RPS | Monitor processing cost and origin/dependencies |
| "Blocking any high-RPS IP suffices." | NATs hold real users; DDoS can distribute widely | Combine IP with identity/session/route and behavior |
| "Using a CDN eliminates HTTP flood risk." | Dynamic endpoints still traverse to origin | Pair WAF/rate limits with origin shielding |
| "An L3/L4 firewall alone is enough." | Syntactically valid HTTP requests still overload apps | Enforce L7 policies and resource budgets |
| "High CPU always means an attack." | Bad deploys, cache misses, and retry storms spike CPU too | Correlate telemetry and recent changes |
| "More 429s always means better defense." | May lock out real users and hurt conversions | Track false positives and business outcomes |
| "Use one uniform rate limit for every route." | Costs differ wildly across static, search, login, checkout | Tune by endpoint, identity, and baseline |
| "The first IP in `X-Forwarded-For` is always real." | Clients can spoof headers unless proxy chains are trusted | Trust only verified proxies and normalize real IPs |
| "Adding web pods solves everything." | DBs, quotas, or dependencies may be the true bottleneck | Enforce admission control and downstream budgets |
| "New WAF rules don't need rollback plans." | False positives can trigger severe outages | Canary rollouts, logs, and instant rollback plans |
| "No IDS alerts means no HTTP flood." | TLS, routing paths, and signature gaps create blind spots | Fuse edge, WAF, app, and DB telemetry |
| "HTTP 403 proves a network-level block." | 403 is an HTTP response; TCP/TLS already succeeded | Distinguish network, WAF, and application tiers |

## 17. Self-check exercises

### Exercise 1 — Pinpointing the bottleneck

A system receives 5,000 RPS at 30% link bandwidth, yet API p95 jumps 10x and the database pool fills up. Could this be an HTTP flood? What is missing to conclude?

*Hint:* it could be L7 overload, a flash crowd, a slow query, cache changes, or a retry storm. Check route breakdown, session behavior, recent deploys, WAF/edge logs, traffic origins, and business outcomes.

### Exercise 2 — Choosing rate-limit keys

An API serves hundreds of users behind a shared proxy/NAT IP. A low per-IP cap triggers 429s for real users. What alternatives should you evaluate?

*Hint:* key by user, session, tenant, or API key where available; separate anonymous vs. authenticated tiers, tune bursts, configure trusted proxies, and verify false positives prior to enforcement.

### Exercise 3 — HTTP/2

Why is limiting **new TCP connections** insufficient to bound workload on an HTTP/2 application?

*Hint:* many streams and requests multiplex over one TCP connection; measure requests, concurrent streams, CPU, and processing duration.

### Exercise 4 — Caching

A CDN caches static images well, while `/api/account` carries `Authorization` headers and personal data. Should public caching be turned on for `/api/account` to stop a flood?

*Hint:* never carelessly. Data-leak risks from shared caching far outweigh benefits; use identity-scoped policies, private caching only where valid, rate limits, and backend optimization.

### Exercise 5 — Interpreting 429/503 signals

After enabling a WAF rate limit, 429 counts climb while origin p95 drops sharply and legitimate conversions remain steady. How should you interpret this?

*Hint:* likely effective mitigation. Still verify 429s by user/tenant, sources, support tickets, and false positives before signing off.

### Exercise 6 — Flash crowd

A ticketing site sees RPS surge over 10 minutes alongside rising valid sessions and completed orders. Should the highest-volume IPs simply be blocked?

*Hint:* no. Verify real users and NATs, manage queues/capacity, prioritize critical flows, and shed load selectively. Broad blocks cause severe collateral damage.

### Exercise 7 — Origin bypass

The edge WAF logs heavy blocks, yet the origin still takes substantial traffic via another entry point. What architectural questions must be asked?

*Hint:* are direct IPs, alternate load balancers, or private paths bypassing the WAF? Do routes, ACLs, and origin auth restrict ingress strictly to approved edge sources? Fix the ingress boundary rather than stacking more signatures.

### Exercise 8 — Test plan

Design a non-disruptive lab test verifying API rate limiting. What mandatory guardrails are required?

*Hint:* set low lab-appropriate thresholds, cap request counts and test windows, assign owners and SLOs, define stop triggers, specify expected allow/429 results, inspect WAF logs, verify legitimate flow completion, and prepare rollback.

## 18. HTTP flood readiness checklist

- Maintain a full path diagram **edge → WAF → load balancer → origin → dependencies**, including secondary entry points.
- Identify **critical endpoints and expensive endpoints** with time-matched baselines.
- Log/monitor **RPS, routes, HTTP versions, cache status, WAF actions, origin latency, 5xx, 429, and DB pools**.
- Distinguish **edge-generated status codes** from origin/app-generated status codes.
- Enforce **route- and identity-aware rate limiting** accounting for NATs, API clients, and false positives.
- Configure caching respecting **privacy and data boundaries**, never caching personal data into shared pools.
- Enforce architectural origin shielding rather than relying on security-by-obscurity DNS names.
- Implement **admission control, bounded queues, concurrency caps, and timeouts/circuit breakers** suited to the app.
- Cover **HTTP/1.1, HTTP/2, and HTTP/3** consistently across edge and service scope.
- Align scaling/shedding plans with cloud quotas and database/IdP bottlenecks.
- Maintain an **incident playbook**, clear owners across WAF/CDN, NOC/SRE, app/DB, and ISP/provider contacts.
- Run **approved lab tests** with safety bounds, stop triggers, and rollback plans—never flooding out-of-scope targets.
- Review **emergency rules, false positives, costs, and recovery times** after every incident.

**Key takeaway:** HTTP floods are an **application-layer availability challenge**, not merely a bandwidth problem. Effective defense combines **context-rich request observability, edge offloading, resource-aware limits, origin and dependency protection, and verification of legitimate user journeys**. The ultimate objective remains preserving core business flows even under abnormal traffic.

### References

- [NIST SP 800-61 Rev. 2 — Computer Security Incident Handling Guide](https://csrc.nist.gov/pubs/sp/800/61/r2/final): security incident response phases and playbook design principles.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): communications protection, availability, monitoring, and change management controls.
- [OWASP — Denial of Service Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Denial_of_Service_Cheat_Sheet.html): DoS defense principles and application resource controls.
- [RFC 6585 — Additional HTTP Status Codes](https://www.rfc-editor.org/rfc/rfc6585): definition of HTTP 429 Too Many Requests.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP semantics, status codes, and related headers.
- [RFC 9113 — HTTP/2](https://www.rfc-editor.org/rfc/rfc9113): how HTTP/2 handles connections and streams.
- [RFC 9114 — HTTP/3](https://www.rfc-editor.org/rfc/rfc9114): HTTP over QUIC.
- [NGINX — ngx_http_limit_req_module](https://nginx.org/en/docs/http/ngx_http_limit_req_module.html): configuration and mechanics of HTTP request rate limiting.
