# Denial of Service (DoS): Threat Modeling and Protecting Network Availability

## 1. What Is Denial of Service?

**Denial of Service (DoS)** is a condition where a system, service, or network resource is rendered **unable to serve** legitimate users, or serves with quality degraded to the point it no longer meets demand. Affected targets can include websites, APIs, DNS servers, network devices, VPN gateways, Internet links, databases, or downstream dependencies.

Within the **CIA (Confidentiality – Integrity – Availability)** triad, DoS primarily threatens **Availability**. A DoS attack does not need to steal data, compromise server control, or alter content; preventing users from accessing the service is already sufficient to cause harm.

Example: an online store encrypts HTTPS properly, yet its checkout API repeatedly returns errors or times out because one component is overloaded. Data may remain confidential, yet customers cannot place orders. This is an availability failure.

| Concept | Meaning | Example |
|---|---|---|
| **DoS** | Service denied or degraded by traffic/behavior exhausting resources; may originate from one or few sources | A public entry point exhausts its permitted connection limit |
| **DDoS** (*Distributed DoS*) | Many sources simultaneously cause overload; hard to block by a single IP | High-volume traffic from diverse networks aimed at the same website |
| **Application-layer DoS** | Exploits the processing cost of an application-layer feature | Report requests triggering extremely expensive database queries |
| **EDoS** (*Economic Denial of Sustainability*) | Abuses metered resources, driving operational costs sharply higher | Abnormal traffic spikes API calls and metered cloud resources |
| **DoS-like incidents** | Service outage caused by misconfiguration, retry loops, legitimate traffic surges, or infra failure | Clients retrying together during a backend blip overload the system further |

Not every overload incident is an attack. In **threat modeling**, distinguish **deliberate disruption actors**, **legitimate traffic spikes**, and **self-inflicted failures**. They can share identical symptoms yet call for very different responses.

## 2. Which Resources and Bottlenecks Does DoS Target?

A service works only while all supporting resources retain spare capacity. Assets needing protection include not just server CPU, but also links, edge devices, memory, connection tables, queues, DNS services, and internal dependencies.

### 2.1. Common Categories

| Category | General mechanism | Vulnerable resources | Observable signals |
|---|---|---|---|
| **Volumetric / bandwidth** | Traffic exceeds link or perimeter network capacity | Uplink bandwidth, upstream DDoS gear and services | Unusual bps spikes, packet loss, link congestion |
| **Protocol / state exhaustion** | Pressures connection state tracking or packet handling | Firewall/NAT state tables, TCP connection queues, memory | Many half-open connections, state tables near cap, connection failures |
| **Application / Layer 7** | Sends relatively few bytes with high processing cost | CPU, workers, threads, connection pools, DBs, caches | Requests/sec, p95/p99 latency, slow queries, queue buildup |
| **Dependency exhaustion** | Congests shared downstream components | DNS resolvers, identity services, DBs, queues, third parties | Cascading timeouts, upstream errors, growing backlogs |
| **Resource/cost exhaustion** | Exhausts quotas or elastic resource budgets | Cloud limits, service sessions, API costs, worker counts | Autoscaling spikes, quota ceilings hit, abnormal spend |

Commonly cited illustrative examples:

- **TCP SYN flood:** pressures TCP connection state or listen queues. Mechanisms like SYN cookies can mitigate some forms of state exhaustion; they cannot substitute for link protection.
- **UDP reflection/amplification:** exploits intermediary services able to send replies to a spoofed source address, concentrating heavy traffic on a victim. Filtering spoofed source addresses at originating networks is an important safeguard.
- **HTTP/HTTPS flood:** concentrates requests on the application. Because HTTPS is encrypted, network-only devices cannot tell which requests overload the backend; metrics are needed from CDNs/WAFs, TLS termination points, and the application.
- **Slow connection / slow request:** holds connection or worker resources unusually long rather than raising packet counts. Defenses typically involve sensible timeouts, connection limits, and asynchronous processing architectures.
- **DNS DoS:** degrades name resolution or authoritative DNS infrastructure. When DNS stops answering, web servers may still be running yet users struggle to reach them.

Key takeaway: **high data volume is not a prerequisite** for causing DoS. A small request forcing expensive queries can consume vast CPU, memory, or database lock time.

### 2.2. Links, Operating Systems, and Applications Have Different Thresholds

For example, an API may have ample Internet bandwidth while its database handles only a fixed number of concurrent queries. Adding bandwidth will not revive the API if the bottleneck is the DB connection pool. Conversely, adding application servers will not save connectivity if the data center's ingress link saturates before packets even reach the firewall.

Think of end-to-end capacity as a dependency chain:

```text
Users
  ↓
DNS → ISP/link → CDN/WAF → Load balancer
                               ↓
                         API Gateway
                               ↓
                      Application worker
                               ↓
                   Cache / Database / Queue
```

Each link in the chain has its own ceiling. A threat model must identify **which link exhausts first, who controls traffic entering it, and how the system degrades**.

## 3. Why Is DoS a Threat in the STRIDE Model?

**STRIDE** is a threat classification framework: *Spoofing, Tampering, Repudiation, Information Disclosure, Denial of Service, Elevation of Privilege*. **D – Denial of Service** prompts analysts to ask: "Which actor can prevent the system from delivering its committed function to legitimate users?"

In network analysis, questions must go deeper than "can we be DDoSed?":

1. **Which assets must stay available?** Login, checkout, DNS, partner APIs, VPN, databases, perimeter gear?
2. **Who is permitted to send traffic to the asset?** The entire Internet, logged-in customers, internal networks, partners over VPN?
3. **Where are the trust boundaries?** Internet → CDN, CDN → load balancer, DMZ → application, application → DB, cloud → third-party services?
4. **Which operations are expensive?** Generating reports, uncached searches, large file transfers, password hashing, complex queries?
5. **Are explicit resource limits enforced?** Request rates, CPU, connection counts, timeouts, queue depths, cloud quotas?
6. **When one dependency fails, does failure cascade?** Retry storms, cache stampedes, exhausted connection pools, unbounded queue growth?
7. **How is business impact measured?** Checkout success rate, downtime minutes, response latency, affected customers, overrun costs?

Threat modeling captures both **deliberate attack paths** and **resilience weaknesses**. The goal is knowing where to invest controls, not merely listing DDoS attack names.

## 4. Building a Threat Model for an Online Service

Suppose an e-commerce platform has a website, product search API, checkout, database, and internal network zone. Most customers connect over the Internet; the system sits behind an edge CDN/WAF with the backend in a private network.

### 4.1. Data Flow and Trust Boundary Diagram

```mermaid
flowchart LR
    subgraph INTERNET["External zone — untrusted"]
        U[Internet users / devices]
        R[DNS resolver]
    end
    subgraph EDGE["Edge zone — access policy"]
        D[Authoritative DNS]
        C[CDN / WAF]
        L[Load balancer / TLS termination]
    end
    subgraph APP["Internal application network"]
        A[API / web service]
        K[(Cache)]
        Q[(Job queue)]
        B[(Database)]
    end
    U -. "Name lookup" .-> R
    R -. "DNS query" .-> D
    U -->|"HTTPS"| C
    C --> L
    L -->|"Internal HTTP or TLS"| A
    A --> K
    A --> Q
    A --> B
```

The diagram is a simplified reasoning model, not a replacement for live deployment drawings. Notice **DNS resolution is a separate flow**, and TLS may terminate at the load balancer before requests reach the backend. DoS can strike DNS, CDN, links, TLS termination, APIs, or any internal dependency.

**Example assets and business requirements:**

- Legitimate users must be able to browse products and submit orders during peak hours.
- Checkout APIs and order data take priority over non-essential analytics/reporting tasks.
- The system must contain blast radius on other services if one API is abused.
- Operations must see which component is bottlenecked and hold authority to apply load shedding.

**Entry points** include public endpoints, DNS domains, TLS ports, partner webhooks, and protected admin interfaces. **Abusable surfaces** go beyond directly callable endpoints: a public endpoint can fill queues or tie up backend DB resources.

### 4.2. Writing Concrete Threat Scenarios

Each scenario should specify **source/entry point → bottleneck → impact → indicators → controls**.

| Scenario | Risk-creating condition | Consequence | Signals to monitor | Priority defenses |
|---|---|---|---|---|
| High traffic into perimeter | Uplink or ingress appliances have finite capacity | Users cannot reach any endpoint | bps/pps, packet loss, uplink saturation | ISP/CDN DDoS mitigation, Anycast, upstream coordination |
| TCP connections exhaust state | State table capacity/timeouts poorly tuned | New connections fail | SYN backlog, TCP states, connection error rate | SYN cookies where suitable, connection timeouts/limits, edge filtering |
| Expensive search/report calls | Public endpoint triggers heavy DB queries without quotas | p99 spikes; checkout slows down too | DB CPU, slow queries, active queries, pool waiting | Query cost limits, caching, quotas, resource isolation |
| Burst on login API | Auth consumes CPU/workers without per-account limits | Login disrupted; other APIs suffer | Request rate, CPU, errors/timeouts, queue depth | WAF/bot management, multi-dimensional rate limits, auth quotas |
| DNS service outage | Single point of service or missing redundancy | Users cannot resolve service names | Queries/sec, DNS timeouts, regional resolution latency | Redundant DNS providers, distributed PoPs, external monitoring |
| Cascading retries on backend error | Clients/workers retry immediately without backoff | Small blip turns into total overload | Retry rate, queues, upstream errors, saturation | Exponential backoff + jitter, retry budgets, circuit breakers |
| Uncontrolled cloud autoscaling | Scaling up capacity without cost caps or traffic filtering | High bills; potential quota exhaustion | Instance counts, spend, quotas, anomalous requests | Budgets, quotas, edge filtering before scaling, cost alerts |

Real impacts can cascade: DNS failure stops users from finding IPs; API congestion causes clients to retry; retries add further load to the DB; even after blocking malicious traffic at the edge, internal queues may take time to drain.

### 4.3. Prioritizing Risks Without Treating All Scenarios Equally

A preliminary triage scores **likelihood (L)** and **impact (I)** from 1 to 3 and uses `R = L × I` to order reviews. This is an **internal illustrative scale**, not measured probability or a standard substituting for real risk assessment.

| Illustrative scenario | L | I | R | Rationale |
|---|---:|---:|---:|---|
| Public search API exhausts DB | 3 | 3 | 9 | Easy to reach; affects checkout if sharing the same DB |
| Authoritative DNS outage | 2 | 3 | 6 | Less frequent in assumptions, yet broad impact |
| Internal report fills isolated queue | 2 | 1 | 2 | User-restricted and isolated from checkout path |

**Validate L/I scores with metrics, real design, and relevant threats.** Do not treat `R = 9` as 4.5 times riskier than `R = 2`: ordinal scores only convey relative work ordering. Final priority should account for business loss, blast radius, exploitability, recovery time, and active control effectiveness.

## 5. Quantifying Overload: Capacity, Queues, and Response Time

Core concepts turn vague DoS descriptions into measurable hypotheses:

- **Throughput:** completed requests per second, typically requests/sec (RPS), or network rate in bits/sec (bps).
- **Packet rate:** packets/sec (pps), crucial because network devices may exhaust packet-processing capacity before bps bandwidth fills.
- **Concurrency:** simultaneous active requests or connections; not synonymous with RPS.
- **Latency:** request processing delay; p95/p99 capture the slow tail experienced by users.
- **Saturation:** utilization of a resource nearing its ceiling, such as CPU, pools, queues, or state tables.
- **Error rate:** share of failed or timed-out requests; distinguish intentional blocks from backend failures.

By **Little's Law**, in a stable system under consistent measurement scope:

```text
L ≈ λ × W

L: average number of items currently inside the system
λ: average arrival/completion rate (requests/second)
W: average time an item spends in the system (seconds)
```

**Example:** State A handles 700 requests/sec and each request stays in the system 0.1 seconds on average, giving roughly `L = 700 × 0.1 = 70` concurrent in-flight/queued requests. In State B, if the system remains stable at 2,000 requests/sec while average residence time climbs to 0.4 seconds, then `L = 2,000 × 0.4 = 800`, representing far higher concurrency. This illustrates why rising latency under load makes resource demand balloon rapidly.

**Important caveat:** once a system collapses, queues grow without bound, or requests are dropped, do not blindly apply the example above to predict capacity. Capacity and protection thresholds must be **measured via authorized load tests, historical metrics, and per-component limits**.

Good designs predefine degradation rules—for example, when queues exceed a threshold, **reject early** certain high-cost requests to protect checkout rather than keeping all connections open until everything times out together.

## 6. Monitoring to Detect DoS and Distinguish Legitimate Growth

A single "CPU 100%" chart is insufficient. DoS can saturate links before CPU rises; conversely, many app failures appear only in DB connection pools, lock contention, or queues.

| Observation layer | Useful metrics | Interpretation |
|---|---|---|
| **Network / ISP / edge** | bps, pps, packet drops, per protocol/destination, uplink utilization | Spot bandwidth or packet-rate pressure before entering systems |
| **TCP / firewall / load balancer** | active connections, SYN backlog, connection errors, resets/timeouts, state table | Separate connection-state exhaustion from app errors |
| **CDN / WAF** | HTTP RPS by path/host, status codes, challenge/block rate, source distribution | Identify pressured endpoints and edge policy impact |
| **Application** | p50/p95/p99 latency, successful RPS, 429/503/504, worker utilization | Assess degradation for legitimate users |
| **Dependencies** | DB connections, slow queries, pool wait, cache hit ratio, queue depth, retry rate | Catch secondary bottlenecks and cascading failures |
| **Business / cloud** | completed transactions, payment rate, spend, quotas, autoscaling | Evaluate real impact and budget-burn risk |

The best signal is usually a **combination** of metrics. For instance, rising RPS without matching growth in revenue or valid transactions, combined with a maxed DB and surging p99, can suggest non-productive traffic; still, avoid concluding from one indicator alone, since marketing campaigns can produce similar bursts.

### 6.1. Distinguishing Flash Crowds from DDoS

A flash sale can bring tens of thousands of real users concurrently (**flash crowd**). DDoS can also drive high RPS, yet behavioral signatures and outcomes differ. Analysis requires multiple clues:

- Timing: did traffic jump after a marketing announcement, DNS change, or without a clear business driver?
- Behavioral diversity: browsing varied product pages and realistic checkout journeys, or abnormally hammering expensive endpoints?
- Funnel completion: do login, add-to-cart, and checkout follow realistic user patterns?
- Location and origin: how did network, ASN, and geographic distributions shift? One IP may represent thousands behind NAT; blocking by IP alone causes collateral damage.
- Metric integrity: are benign bots (search engines, monitors) or internal traffic whose original IPs were masked at a reverse proxy involved?

**No single metric conclusively proves DDoS.** In particular, User-Agent strings, IP counts, or countries are only hints; many legitimate users share IPs, and malicious actors can mimic human-like traffic.

### 6.2. Analyzing Encrypted Traffic

TLS protects application data confidentiality and integrity; it **does not prevent DoS**. Network devices observing HTTPS from the outside see IPs, ports, sizes, timing, and connection metadata, **not encrypted URL paths or HTTP payloads**. Fine-grained Layer 7 monitoring and filtering require telemetry from authorized TLS termination points (CDN/WAF, reverse proxies, applications).

If the system uses **HTTP/3 over QUIC**, observe **UDP** as well instead of assuming all HTTPS uses TCP/443. In multi-provider or multi-region cloud environments, align metrics from ISPs, edge, and applications on a shared timeline to pinpoint where congestion appeared first.

### 6.3. Baseline-Driven Thresholds

A useful alert combines **traffic exceeding baselines across multiple intervals** with **rising latency/error rates** or **component saturation**. Maintain separate baselines for peak hours, holidays, marketing events, individual endpoints, and regions; static thresholds alone generate heavy alert noise.

Also measure **how many legitimate users continue being served** after controls engage. A blocking policy that cuts RPS by 90% while breaking most legitimate checkouts fails business requirements.

## 7. Layered DoS/DDoS Defenses

No single firewall or WAF rule stops every DoS type. Effective defenses depend on **the bottleneck and protected boundary**.

### 7.1. At the ISP, DNS, and Perimeter

**For bandwidth saturation:** use ISP/provider DDoS mitigation services, distributed CDNs, Anycast where appropriate, and upstream coordination. Once ingress links saturate, dropping packets **after** the link with an on-prem firewall comes too late. Some carriers offer controlled routing/filtering such as RTBH or BGP FlowSpec; understand collateral blocking or target-blackholing risks before using them.

**For reflection/source address spoofing:** networks must enforce source address validation at originating edges in the spirit of **BCP 38 / ingress filtering**. Target service operators still need upstream mitigation; no single organization can fix source spoofing across the entire Internet alone.

**For DNS:** use DNS providers with sufficient capacity and redundancy, avoid single points of failure, and monitor resolution latency/status from external vantage points. **DNSSEC** authenticates DNS record integrity/origin within its design scope; it does not inherently prevent DNS congestion or DDoS.

### 7.2. At Firewalls, Load Balancers, and TCP

- Minimize exposed services/ports and segment networks to shrink blast radius.
- Monitor **connection tables**, backlogs, and timeouts; tune limits to match legitimate traffic and memory capacity.
- Use appropriate TCP defenses such as **SYN cookies** to curb certain state-exhaustion vectors; test performance and connection-feature side effects.
- Enforce timeouts for idle connections, incomplete requests, and read/write phases to avoid holding resources indefinitely.
- Maintain health checks and drain unhealthy instances; do not treat adding instances as a cure for an already-congested network link.

### 7.3. At CDN/WAF and API Gateways

Controls should bind to **identity and work cost**, not merely raw requests per IP:

- **Rate limiting** by IP, API key, authenticated user, tenant, and endpoint; favor policies configurable specifically for expensive operations.
- **Quotas** per user/tenant over a window so one customer cannot consume the resource budget of others.
- **Bot management / challenges / WAF rules** where appropriate; always measure false positives and impact on assistive devices, automated clients, and NATed users.
- **Caching** for safely cacheable data to reduce backend load on repeated read requests. Never arbitrarily cache private data or rapidly mutating responses.
- **Origin protection:** restrict direct Internet access to origins when CDN/WAF is a mandatory gate; keep allowed edge source ranges aligned with provider and real design.

**Pseudocode** example of a resource-admission policy:

```text
function handle(request):
    identity = authenticate_if_required(request)
    key = choose_key(identity, request.ip, request.tenant)
    policy = policy_for(request.route)

    if not token_bucket(key, policy).allow(cost_of(request)):
        return HTTP 429 with appropriate Retry-After

    if active_work(request.route) >= policy.max_concurrency:
        return HTTP 503 with bounded retry guidance

    return execute_with_deadline_and_resource_budget(request)
```

Note: this is a **policy model**, not a ready-to-run library. `cost_of(request)` should reflect actual measured cost—such as endpoint type, input size, query complexity, and tenant limits. Never blindly trust client-supplied headers for original IP; behind proxies, configure a **trusted proxy list** before using forwarded IP info.

**HTTP 429** typically signals the client exceeded a rate/quota limit; **HTTP 503** typically signals the service is temporarily unable to handle work. Retry guidance must be bounded with backoff; immediate synchronized retries worsen overload.

### 7.4. At Applications and Dependencies

**Bound work:** enforce concurrency caps, deadlines, request/body size limits, pagination limits, row read caps, and query timeouts; prioritize protecting critical APIs. Use bounded queues and early rejection under overload (**backpressure / load shedding**).

**Isolate resources:** separate worker pools, DB pools, or quotas for reporting tasks from checkout paths; apply the **bulkhead** pattern so one bottlenecked feature cannot sink the entire app.

**Prevent cascading failures:** use **circuit breakers** to pause calls to failing dependencies, bounded retries with **exponential backoff and jitter**, and consistent timeouts across tiers. For order/payment writes, design idempotency so retries do not create duplicate side effects.

**Graceful degradation:** during peak load, pause heavy reports, trim secondary features, serve valid stale cache, or switch to read-only modes. Always communicate temporary data honestly and never display falsified transaction states.

**Resilience:** multi-region or multi-provider redundancy improves availability if failure domains are independent and data/routing are managed properly. **DNS failover is not instantaneous** for all clients due to caches, TTLs, and failure-detection delays. Autoscaling also needs budget caps, quota limits, and load filtering to prevent EDoS.

## 8. Designing Protection Around Operational Goals

A pragmatic threat model turns "DDoS protection" into testable requirements with clear ownership:

| Goal | Example requirement / metric | Responsible owner |
|---|---|---|
| Service access | SLO on valid request success rate; track p95/p99 latency | Application and SRE teams |
| Perimeter congestion defense | Playbooks and DDoS provider contacts ready; monitor bps/pps | Network / Security |
| API resource exhaustion defense | Quotas, concurrency caps, timeouts, guards on costly endpoints | Backend / API gateway |
| Failure isolation | Non-essential jobs cannot starve checkout resources | Architects and platform team |
| False-positive control | Track valid-request block rate and exception handling | Security operations |
| Cost control | Monitor cloud budgets/quotas alongside autoscaling | Cloud / FinOps |
| Recovery and forensics | Logs of timeline, config changes, approvers, and outcomes | Incident commander / SOC |

An **SLO** (*Service Level Objective*) is a measurable target for service quality, such as the percentage of valid requests served within a defined window. Choose SLOs aligned with business functions rather than "server responds to ping." A system returning HTTP 200 static error pages still **fails checkout goals**.

Identify **crown-jewel functions** and prioritize them when shedding load. In retail, prioritize catalog browsing, login, and checkout; background analytics can be safely deferred. In hospitals or critical infrastructure, priorities must follow real safety requirements and approved operational procedures.

## 9. Incident Response Workflow When DoS/DDoS Strikes

Response aims to **restore service for legitimate users**, shrink the blast radius, and preserve data for post-incident investigation.

### Phase A — Confirm and Scope

1. Confirm impact via **external synthetic monitoring**, transaction success rates, latency, and app errors; check whether impact is global or confined to one endpoint/region.
2. Align **ISP/edge → load balancer → API → DB/queue** metrics on a single timeline. Locate the first point showing saturation or packet drops.
3. Check recent legitimate changes: marketing campaigns, new releases, DNS edits, autoscaling, provider incidents, retry storms.
4. Form initial hypotheses: link congestion, state exhaustion, Layer 7 overload, dependency shortage, or internal bug.

### Phase B — Mitigate Impact

1. For bandwidth or widely distributed floods, **engage ISP/CDN/DDoS mitigation providers** to scrub or absorb traffic before it hits congested links.
2. On the application side, prioritize **throttling heavy endpoints**, freezing non-essential background jobs, enabling safe caching, and applying prepared load shedding.
3. Adjust firewall/WAF/rate limits using verified signals; apply incremental changes and **measure collateral false positives**. Blocking entire regions or ASNs risks locking out real customers.
4. Protect shared dependencies: curb retries, cap concurrency, and drain queues within true capacity to avoid triggering a fresh overload loop.
5. Monitor impact after every change. If service quality for legitimate users worsens, roll back per playbook.

### Phase C — Recover and Learn

- Confirm valid-request success rates, latency, queues, DB pools, and error counts return to acceptable ranges.
- Gradually re-enable throttled tasks; watch for recurrence and lingering backlog issues.
- Preserve timelines, privacy-compliant metrics/logs, applied decisions, and provider reports.
- Run a postmortem: **true bottleneck**, Mean Time to Detect (MTTD), Mean Time to Recover (MTTR), user impact, spend, false positives, and controls to improve.

Depending on the organization, the **incident commander** sets priorities; network engineers coordinate with upstream; SOC analyzes indicators; SRE/backend protect functions and dependencies; support communicates service status. Separating roles prevents teams from making conflicting firewall or scaling changes.

## 10. Safe Defense Testing and Hypothesis Verification

You cannot declare a system "DDoS-resilient" solely because it has a WAF or autoscaling. Verify with **authorized testing** in permitted environments under clear scope and load limits:

- **Legitimate load testing:** ramp simulated users to target thresholds; observe throughput, latency, saturation, and error rates; locate breaking points.
- **Limit verification:** confirm endpoints return 429 on quota breaches and 503 when capacity saturates, with proper retry guidance and without exhausting all workers.
- **Dependency failure testing:** simulate slow DB/cache or an unavailable dependency in staging to test circuit breakers, backoff, backpressure, and recovery.
- **Isolation testing:** verify heavy reporting does not starve checkout; confirm one high-volume tenant cannot deny service to other customers.
- **False-positive testing:** test scenarios with many legitimate users behind NAT/proxies, mobile clients, and registered automated clients to validate rate limit/WAF rules.
- **Operational drills:** responders practice playbooks, policy change permissions, CDN/ISP contacts, and pinpointing bottlenecks from metrics.

Never generate disruptive traffic against external systems or production without explicit authorization. Large-scale network capacity tests require coordinated drills with appropriate providers; staging app load tests **do not prove** Internet-scale DDoS absorption.

## 11. Complete Example: Protecting Search API to Keep Checkout Alive

**Context:** `GET /products/search` queries the DB while checkout shares the same DB pool. High concurrent search traffic can cause checkout timeouts even while frontend CPU remains low.

**Asset to protect:** purchase journey and order state. **Threat:** external actor sends enough requests to exhaust the DB pool, or real users surge during a sales event. **Trust boundaries:** Internet → CDN/WAF → API → internal DB.

**Signals:** search RPS climbs, both search and checkout p95/p99 spike, DB pool waits rise, slow queries pile up. These metrics suggest **the bottleneck likely sits at the DB**, without automatically proving an attack.

**Priority measures:**

1. Enforce separate quotas and concurrency caps for search; bound page size, filter complexity, and query execution time.
2. Optimize queries, add proper indexes, and safely cache popular queries; use bounded queues for tasks not needing instant responses.
3. Isolate high-cost read queries from critical transactions where architecture permits (separate pools, appropriate read replicas, job queues).
4. Configure early rejection of over-budget searches while reserving capacity for checkout; monitor order completion rates.
5. At WAF/CDN, watch sources and behavior to shed extra load if needed while verifying valid customers are not blocked.

**Illustrative success criterion:** when search traffic surges in an authorized test, checkout continues meeting its SLO; search may cleanly return 429/503 per policy, while the DB and checkout remain standing. This targets **fault tolerance and controlled degradation**, rather than simply chasing higher peak request counts.

## 12. Misconceptions to Avoid

1. **"Enabling HTTPS prevents DDoS."** TLS protects data exchange; TLS handshakes and HTTPS handling themselves consume resources.
2. **"Just buy more bandwidth."** Added bandwidth does not cure DB bottlenecks, connection pools, TLS termination CPU, or queues.
3. **"A WAF stops every DoS."** WAFs help in many HTTP/HTTPS scenarios; link saturation upstream of the WAF needs upstream controls.
4. **"DDoS always has massive RPS."** Some vectors rely on long-lived connections or low-rate expensive tasks.
5. **"Any high-request IP is safe to block."** NAT, proxies, and shared networks mean one IP can represent many real users.
6. **"Autoscaling always saves the service."** Autoscaling is bounded by quotas, dependency capacity, and spin-up time, and risks runaway costs.
7. **"An overall CPU dashboard is enough."** Availability must be measured from user perspective, links, dependencies, and transaction SLOs.
8. **"Blocking traffic ends the incident."** Verify queues, backends, load balancers, and legitimate user recovery after shedding load.

## 13. Self-Practice Questions and Discussion Scenarios

**Question 1.** An HTTPS website goes down. The ISP reports 100% uplink utilization while app CPU sits at 20%. Why won't scaling up API pods necessarily fix it? What should be checked first?

**Question 2.** An enterprise customer operates thousands of devices behind one NAT IP. What problem can a `100 requests/minute/IP` rule cause? Propose combining quotas by account, tenant, endpoint, and IP.

**Question 3.** After a downstream service slows down, retry rates multiply and all requests time out. Is this necessarily DDoS? Which controls reduce cascading congestion?

**Question 4.** A CDN/WAF sits in front of an origin server, yet the origin still permits direct Internet access. Why is this a gap in an application-layer DoS defense plan?

**Question 5.** Enabling a WAF rule cuts traffic sharply, yet checkout success also drops. Which metrics guide your decision to keep, tune, or roll back the rule?

**Threat modeling exercise:** pick a system with DNS, a gateway, an API, a database, and one third-party service. Map data flows and trust boundaries; build at least three DoS scenarios covering **links**, **connection state**, and **application dependencies**. For each scenario, specify monitoring signals, defensive controls, legitimate-user success criteria, and residual risk.

## 14. Summary

In network threat modeling, **Denial of Service** directly threatens **timely, quality service availability**. DoS/DDoS can target bandwidth, connection state, compute resources, DNS, databases, dependencies, or cloud budgets. Reliable defense starts by identifying assets, data flows, and trust boundaries; finding bottlenecks with data; deploying controls **from ISP/CDN through firewalls, gateways, applications, and backends**; and rehearsing graceful degradation, recovery, and avoiding blocking legitimate users.

**Further reading:** RFC 4732 (*Internet Denial-of-Service Considerations*), RFC 4987 (*TCP SYN Flooding Attacks and Common Mitigations*), BCP 38 / RFC 2827 (*Network Ingress Filtering*), OWASP Denial of Service guidance, and STRIDE threat modeling guides.
