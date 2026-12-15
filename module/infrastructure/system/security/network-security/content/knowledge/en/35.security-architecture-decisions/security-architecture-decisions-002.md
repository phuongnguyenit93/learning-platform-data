# Trade-offs Between Security and Latency

In the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module, designers must simultaneously satisfy two requirements: **protecting the system against threats** and **maintaining sufficient user experience, availability, and performance for the business**. Firewalls, VPNs, IDS/IPS, WAFs, Zero Trust access controls, DNS protection, intrusion monitoring, and cloud control layers can all affect traffic processing time. This impact varies with implementation, load, device placement, and traffic type.

The trade-off between security and latency (*security–latency trade-off*) is not an arbitrary choice between “enable security” or “enable performance.” It is an **evidence-based architectural decision**: understanding risks, defining minimum protection levels, measuring costs on actual paths, testing alternatives, and formally accepting residual risks.

**Opening scenario:** An internal transaction application must have identity authentication, encryption, segmentation controls, and malicious traffic detection. Placing all inspection components on a single synchronous path can make the system feel slower to users, especially during peak traffic or when an inspection service experiences an outage. Yet removing controls to shave off a few milliseconds can open unauthorized access paths or eliminate attack detection. Architects must find the **control configuration and placement** that meets security objectives while keeping latency within budget.

## 1. Learning Outcomes

After this lesson, learners can:

1. Distinguish **latency**, **throughput**, **jitter**, **availability**, and **error rate** to avoid optimizing the wrong metric.
2. Explain the mechanisms by which TLS/mTLS, VPN, stateful firewalls, WAF, IPS, proxies, DNS, and Zero Trust policies can impact latency.
3. Build a **latency budget** based on SLOs and the **critical path**.
4. Analyze how p50/p95/p99 behave under load, particularly as queues and synchronous call chains grow.
5. Compare architectural options across **security risk, latency, availability, cost, and operability**.
6. Design controlled A/B or before–after experiments to measure the added overhead of a security control.
7. Document decisions as an **Architecture Decision Record (ADR)** with assumptions, evidence, alternatives, compensating controls, and review triggers.

## 2. Defining Performance Metrics Accurately

| Metric | Interpretation | Notes when trading off with security |
|---|---|---|
| **Latency / response time** | Time required for a request to receive a result across a measured boundary | Must specify whether measured from client, gateway, or backend |
| **RTT** | Round-trip time between two points | Affects TLS handshake rounds, authentication, and remote service calls |
| **Throughput** | Requests/packets/bits processed per unit of time | High bandwidth does not guarantee good p99 latency |
| **Jitter** | Variation in arrival time/delay between packets or requests | Critical for voice, video, and interactive connections |
| **p50/p95/p99** | Latency thresholds not exceeded by 50%/95%/99% of samples | Tail latency often exposes bottlenecks in inspection components |
| **Error rate** | Rate of errors such as 5xx, timeouts, dropped connections | Legitimate blocks may return 403/429; must be classified separately |
| **Availability** | Percentage of time/requests meeting defined criteria | Failures of inline security components can disrupt the main path |

**Measurement boundaries:** “HTTP latency” may mean the time from sending a request to full response completion, or just *time to first byte (TTFB)*. “Handshake time” may include DNS lookup, TCP connect, TLS, and application authentication. These values must not be compared against each other if measurement methodologies differ.

For example: p95 of 250 ms means that within the measured sample set, roughly 95% of requests completed within 250 ms, while roughly 5% took longer. It **does not** mean every request took 250 ms or that security added 250 ms to the system.

### 2.1. Latency Is Not Simply the Sum of p95s

For a specific request traversing components sequentially:

\[
T_{\text{request}} \approx T_{\text{network}} + T_{\text{handshake}} +
T_{\text{security}} + T_{\text{application}} + T_{\text{dependencies}} + T_{\text{queue}}
\]

This is a useful decomposition for measurement, but **the p95 of the sum does not equal the sum of the p95s** in general, because samples are correlated and component peaks do not necessarily coincide. For parallel execution branches, request duration depends on the slowest branch and synchronization points; summing every branch's duration exaggerates actual latency.

Use distributed tracing or logs with correlation IDs to measure the **exact critical path** of the same request. Aggregate statistics show trends, while tracing identifies which component slows down a specific request.

### 2.2. Latency Grows Nonlinearly Near Capacity Limits

An inspection gateway may add only a few milliseconds at low traffic, yet spike sharply when CPU, memory, workers, or queues approach saturation. Under an illustrative M/M/1 queueing model:

\[
W = \frac{1}{\mu-\lambda}
\]

Where `λ` is the arrival rate and `μ` is the service rate, assuming `λ < μ` and simplified M/M/1 assumptions hold. As `λ` approaches `μ`, time in the system rises steeply. **Do not** use this formula to precisely forecast a real-world multithreaded/buffered/hardware-accelerated appliance, yet it explains why high CPU utilization can produce severe tail latency.

Illustrative example: an inspection unit has a theoretical capacity of 100 requests/second. Under the M/M/1 model, at 50 RPS, `W = 1/(100-50) = 0.02 s`; at 90 RPS, `W = 1/(100-90) = 0.10 s`. Load increased 1.8× while system time increased 5×. The key takeaway is to **reserve capacity headroom** and measure across multiple load levels, especially peak load.

## 3. Where Do Security Components Introduce Latency?

### 3.1. TLS/mTLS Encryption

TLS protects confidentiality, integrity, and server authentication; mTLS adds client-side certificate authentication. Latency impact can arise from:

- **Handshakes** on new sessions: message exchanges, certificate verification, and potential extra RTTs.
- **Cryptographic computation:** encryption/decryption, signature and certificate verification; usually small on appropriately supported hardware, but increases at very high new-connection rates.
- **Policy/certificate lookups:** status checks, calling an IdP or access decision system if placed on the synchronous path.
- **Multiple TLS terminations and re-establishments:** when CDN, WAF, service mesh proxies, and backends each establish separate connections.

Disabling TLS should not be used as a default “optimization.” Instead, consider **connection reuse, session resumption, TLS 1.3, keep-alive, pooling**, appropriate cipher suites/certificates, and reducing redundant proxy re-handshakes. Adhere to supported security configurations and verify compatibility.

**Warning on TLS 1.3 0-RTT:** sending early data can reduce latency in certain reconnection scenarios, but carries *replay* risks. Do not use 0-RTT for state-changing operations, financial transactions, or APIs lacking replay protection without appropriate controls. A reused mTLS connection with consistent identity is usually a better lever than stripping authentication.

### 3.2. VPNs and Tunnel Encryption

VPNs (IPsec/WireGuard/TLS VPN depending on design) can alter:

- **Routing paths:** traffic detouring through a remote concentrator introduces hairpins or extra hops.
- **Encapsulation:** tunnel headers increase packet size, reducing effective MTU.
- **Cryptography and forwarding:** encryption, decryption, session handling, and NAT processing.
- **Backup/failover paths:** an overloaded tunnel or gateway slows down applications.
- **TCP-over-TCP:** certain TCP-based tunnel models can create adverse recovery interactions during packet loss, depending on protocol and configuration.

If physical path RTT is low but a distant VPN increases RTT, relocating concentrators or routing access regionally near users can lower latency **while preserving encryption**.

**MTU/PMTUD:** tunnel overhead can cause fragmentation or dropped large packets if Path MTU Discovery fails. Symptoms typically appear as slow/hanging applications on large payloads while small pings succeed. Check PMTUD, platform-appropriate MSS clamping, MTU settings, and required ICMP; avoid arbitrarily blocking mandatory control messages.

### 3.3. Stateful Firewalls and Network Segmentation

Stateful firewalls evaluate rules, track sessions, perform NAT, and sometimes identify applications. Impact depends on:

- Position in the path and how many times the same flow traverses a firewall.
- Rule configuration, NAT combinations, zones, deep inspection, and session load.
- Hardware limits: PPS, CPS, total sessions, offloading, and software paths.
- Routing design: a segmentation policy can create long detours if inter-subnet flows must traverse a distant centralized choke point.

**Segmentation does not inherently make applications slow.** Placing controls at sensible boundaries can introduce minimal overhead. High latency usually stems from routing flows through multiple choke points, under-provisioned appliances, or configurations requiring heavy deep inspection.

### 3.4. IDS/IPS, WAF, and Content Inspection

| Control | Common placement | Latency impact | Functional limits |
|---|---|---|---|
| **Passive IDS** | Tap/SPAN receiving traffic copies | Not directly on the normal data forwarding path; has separate collection/monitoring cost | Detection/alerting; cannot block on its own without coordinating another mechanism |
| **Inline IPS** | Between zones or at ingress/egress | Packet/session analysis, can add processing, queueing, or drops under overload | Effectiveness depends on policy, signatures, decryption capability, and placement |
| **WAF/reverse proxy** | In front of HTTP/HTTPS apps/APIs | TLS termination, request parsing, rule evaluation, bot detection, and occasional external calls | Primarily protects web applications within engine capabilities |
| **DPI** | Edge/NGFW/secure web gateway | Protocol and payload analysis, decryption when permitted; can raise CPU/latency | Cannot fully inspect encrypted payloads without authorized decryption |
| **DLP/file-scanning proxy** | Web/email/download path | Content or large-file scanning; can increase TTFB/total time | Subject to specific privacy and sensitive-data regulations |

An IDS receiving mirrored traffic off the main path does not insert a mandatory synchronous wait into every request. However, **logging systems, traffic mirroring, or shared-resource appliances** can still cause indirect effects if under-provisioned. Never claim a solution has “zero overhead” without checking the topology.

TLS inspection policies must weigh protection requirements, privacy, certificate management, and compatibility; decrypting traffic for inspection can increase data concentration risks or break end-to-end trust if misimplemented.

### 3.5. Zero Trust, IAM, and Policy Evaluation

The Zero Trust model places identity, device, context, and access verification at the center of decisions. Costs may arise in:

- Initial authentication exchanges with the IdP, MFA, and session establishment.
- Policy Decision Point (PDP) when a request requires looking up permission/device state.
- Policy Enforcement Point (PEP) on the data path—such as a proxy, sidecar, agent, or gateway.
- Token/certificate validation and backend authorization checks.

An architecture must **distinguish session-level controls from per-request controls**. Making a network call to the IdP on every request creates a synchronous dependency and inflates p99. Often token signatures can be verified locally or decisions cached for a bounded period, provided **revocation requirements, device state changes, and token theft risks** are evaluated before choosing a TTL.

For instance: a 60-second decision cache reduces PDP calls, yet may allow revoked permissions to remain usable within the cache window if the architecture lacks another invalidation mechanism. Lower latency trades off against **revocation effective delay**; this must be clearly documented and accepted according to operation sensitivity.

### 3.6. DNS Security and Network Observability

DNS filtering, RPZ, DNSSEC validation, encrypted DNS, or query proxies can add processing and external lookups, particularly on cache misses. Placing resolvers close to applications, caching appropriately, optimizing upstream routes, and setting sensible timeouts can curb latency. TTL/caching must balance performance against record freshness and **DNS policy change propagation time**.

Monitoring/logging pipelines typically run asynchronously to avoid blocking request paths. However, unbounded log queues can exhaust memory or drop events, while certain audit logs must be confirmed before a sensitive operation is considered successful. Classify which events are **mandatorily synchronous** and which may enter an asynchronous pipeline with guaranteed durability.

## 4. Path Diagram and Overhead Generation Points

```mermaid
flowchart LR
    U["User"] --> D["Policy-enforced DNS"]
    D --> V["VPN / ZTNA edge"]
    V --> W["WAF / API gateway"]
    W --> F["Firewall / segmentation"]
    F --> A["Application"]
    A --> B["Database / dependent services"]
    W -.-> L["SIEM / telemetry"]
    A -.-> L
    V -.-> P["IdP / Policy Decision"]
    W -.-> P
```

**Reading the diagram:** solid lines depict an example data path; dashed lines represent policy/telemetry integrations that may occur synchronously **or** asynchronously depending on design. DNS resolution typically happens prior to connection establishment, not necessarily on every HTTP request. Only measuring the actual topology determines which components sit on the critical path.

A backend query may not traverse every block in the diagram. When a protective layer sits at both the edge and between services, avoid duplicating checks for the exact same risk without a distinct purpose; conversely, each layer protecting different trust boundaries may still be warranted.

## 5. Define Security Objectives Before Choosing Options

Optimizing latency without knowing what must be protected invites poor decisions. Before comparing architectures, define:

1. **Assets and data:** e.g., public lookup API, transaction API, firewall admin accounts, DNS servers, or VPNs.
2. **Adversaries/attack vectors:** credential stuffing, HTTP exploitation, session hijacking, lateral movement, DNS abuse, DDoS, or transit interception.
3. **Trust boundaries:** Internet–DMZ, employee–management network, application–database zone, cloud–on-prem.
4. **Non-negotiable control requirements:** encryption of data needing protection, authentication, authorization, segmentation, forensic logging, and applicable legal/contractual obligations.
5. **Acceptable residual risk:** remaining exposure after controls are deployed, authorizing owners, and supporting evidence.

| Scenario | Controls to preserve | Priority optimization lever |
|---|---|---|
| Router/firewall admin API | Management network, strong auth, RBAC, audit, and allowed sources | Access via bastion near devices, session reuse, fewer policy round-trips |
| Public API against web exploits | TLS, risk-based WAF, rate limits, backend authorization | Rule tuning, appropriate caching, placing edge near clients |
| Sensitive service-to-service traffic | mTLS, service identity, segmentation/authorization | Pooling, session resumption, controlled local policy checks |
| Multi-site DNS resolver | Query controls, DNSSEC validation when required, abuse detection | Regional internal resolvers, caching, and solid upstreams |
| Volumetric DDoS | ISP/CDN/scrubbing protection ahead of bottlenecks | Upstream filtering, avoid hauling all traffic back to a distant hub |
| IDS/IPS monitoring | Visibility, detection quality, and response mechanisms | Match passive/inline to risk, increase capacity, tune rules |

**Principle:** separate security requirements into *objectives to achieve*, then find the mechanism that slows traffic down the least while still meeting those objectives. Do not equate “fewer devices” with “less risk.”

## 6. Building a Latency Budget

### 6.1. From SLO Down to Each Segment on the Critical Path

Suppose an internal service has these targets:

- **SLO:** end-to-end p95 ≤ **300 ms** at a defined load level.
- **Alert threshold:** p99 must not exceed **600 ms** in the applicable region.
- **Availability:** governed by a separate SLO; response time does not substitute for success rate.
- **Load volume:** measured in real RPS/concurrency, with defined API routes and user counts.

An **illustrative** reference budget for a typical request's average time:

| Time segment | Illustrative target budget |
|---|---:|
| Network RTT and transport | 45 ms |
| Amortized handshake/session setup across workload | 20 ms |
| Gateway/WAF + policy/security checks | 30 ms |
| Application and API logic | 80 ms |
| Database/service dependencies | 70 ms |
| Buffer for variance/queueing | 55 ms |
| **Total planned** | **300 ms** |

This table is **budget engineering**, not a p95 equation: you cannot sum the p95 of each row and claim that is the end-to-end p95. To verify the p95 SLO, measure the **end-to-end time distribution across the same set of requests**. The budget guides root-cause investigation and determines how much overhead can be allocated to protective layers.

### 6.2. Budgets Must Account for Peak Load and User Distribution

p95 in a region near the data center may pass, while users in distant geographies breach the SLO. A CDN placed close to users can cut RTT for public APIs, though it does not replace backend authentication policies. For corporate VPN applications, measure from multiple user locations and compare split-tunnel vs. full-tunnel paths against data security requirements.

SLOs should be defined by appropriate transaction classes: cold logins, authenticated requests over persistent connections, standard queries, heavy queries, and administrative operations. Do not mix a large volume of ultra-fast cache-hit requests with critical business requests to mask the p99 of sensitive flows.

### 6.3. Reserve Headroom for Peak Protection

A gateway running at 95% capacity under normal conditions leaves little room for bursts or failover. Capacity headroom must be evaluated by **CPS/PPS, TLS handshakes/s, session counts, inspection throughput, and real-world rule performance**, not just Gbps figures on a datasheet. When an IPS enables TLS decryption or complex signature sets, measured throughput can differ substantially from raw packet-forwarding ratings.

## 7. Comparing Architectural Options

For a protected API, there are multiple ways to place controls while aiming to curb exploitation and manage identities.

| Option | Description | Protection | Latency/complexity | Acceptance conditions |
|---|---|---|---|---|
| **A. Single remote centralized WAF/IdP** | Requests traverse a single shared gateway | Centralized management, unified observation point | Higher RTT/hairpin; potential bottleneck | Sufficient capacity, HA, and meets SLOs across all regions |
| **B. Regional edge WAF + backend controls** | Distributed WAF near clients, authorization remains at services | Early filtering, offloads origin, data permissions still verified | Complex policy consistency management; CDN/edge dependency | Centralized config, logs, parity tests, and locked-down origin path |
| **C. ZTNA + service authorization** | Verify identity/context at entry; backend enforces granular rights | Suited for internal/administrative access | May increase initial login time, low cost on subsequent requests if well designed | Session controls, revocation, proxy bypass checks |
| **D. Inline IPS across all segments** | Multiple synchronous inspection points | Boundary detection/blocking given sufficient visibility | Added hops, processing, bottleneck risk, and complex HA | Threat model warrants inline inspection at each boundary; clear capacity and bypass/failover policies |
| **E. Passive IDS + edge blocking** | Sensors receive mirrored copies, blocking occurs elsewhere | Visibility/detection; edge performs enforcement | Reduces synchronous inspection on certain paths | Accepts detection/response lag, paired with effective containment mechanisms |

These options are not purely mutually exclusive: WAF, IPS, Zero Trust, and firewalls address different risk layers. Sound architectures typically **combine** them while eliminating long detours, unnecessary proxies, and redundant checks that add no defensive value.

### 7.1. Decisions Are Not Based on Milliseconds Alone

An option that saves 15 ms but drops administrative access control, or extends privilege revocation to 30 minutes instead of near real time, may be unacceptable for the risk level. Conversely, adding another proxy layer that fails to meaningfully reduce attack paths introduces needless operational overhead.

Evaluations must document **verifiable protection benefits**, latency measurements, operational cost, availability, and failure risks of the security component.

## 8. Levers to Reduce Latency While Preserving Security Objectives

### 8.1. Optimize Network Architecture and Control Placement

- **Place gateways/PoPs close to user sources** to cut RTT and hairpinning, while ensuring sensitive traffic still crosses intended control boundaries.
- **Eliminate detours:** ensure VPN concentrators, WAFs, service meshes, and firewalls have sensible regional paths rather than hauling traffic back to a distant data center.
- **Load-balance and deploy HA per region:** run multiple instances/clusters with adequate capacity, synchronized policies, and failover monitoring.
- **Eliminate duplicate checks:** remove repeated processing that adds no defensive value, while keeping controls at each necessary boundary.
- **Separate management and data flows:** route network control channels via bastions/management zones; avoid dragging the data plane through inspection services meant only for administration.

### 8.2. Optimize Connections and Cryptography

- Reuse valid TLS/HTTP connections to minimize fresh handshakes.
- Use supported secure protocol versions, configure clean certificate chains, and avoid superfluous chain certs or unnecessary remote validation steps.
- Adopt HTTP/2 or HTTP/3 where infrastructure fits, checking head-of-line blocking, proxy/CDN behavior, and observability. Never assume a newer protocol is faster on every network.
- Place mTLS policies at real trust boundaries; measure sidecar and connection-pooling impact.
- Handle MTU/MSS/PMTUD properly for VPNs to prevent fragmentation or black-holing.

### 8.3. Optimize Security Decisions

- **Local policy evaluation:** properly verify token signatures at gateways/services, caching JWKS and policies for bounded periods when permitted.
- **Bounded policy caching:** base TTL on sensitivity, revocation mechanisms, and update requirements; document the window during which stale permissions may persist.
- **Tiered inspection:** perform lightweight structural/rate-limit checks at the edge first, heavy inspection only for requests requiring it, while retaining mandatory backend authorization.
- **Evidence-driven WAF/IPS tuning:** optimize rules causing false positives or high CPU, update signatures, deduplicate rules, and monitor impact.
- **Guaranteed asynchronous telemetry:** send non-blocking logs to bounded durable queues; keep mandatory checks on the synchronous path.

**Never turn “authorization caching” into permanent privilege.** When tokens expire, users are locked out, or policies change, systems must enforce expiration/revocation aligned with acceptable risk windows.

### 8.4. Protect Backends Under Overload

Adding rate limits, concurrency limits, timeouts, circuit breakers, and retry budgets at appropriate points can **lower** p99 under heavy load by preventing unbounded queue growth. However, throttling leaves some requests unserved; separate **latency SLOs** from **valid-request success rates** so you do not claim “latency improved” merely because 429/503 errors returned fast.

## 9. Analyzing Fail-Open, Fail-Closed, and Availability

When a security control component becomes unavailable, there are at least two broad classes of choices:

- **Fail-closed:** deny operations if security conditions cannot be verified. Preserves protection goals, may cause service disruption.
- **Fail-open:** allow operations to proceed when inspection fails. Can preserve immediate availability but increases unauthorized access risk.

No single choice fits every traffic type. For firewall configuration commands or sensitive transactions, failing to verify identity/authorization generally requires **safe denial**. For passive telemetry, the dataplane may continue while raising visibility-degradation alerts, using bounded buffering, and triggering incident procedures. Some IPS appliances offer physical bypass modes, which must be designed around the threat model and operational policies.

| Scenario | Strategy to consider | Impact to measure |
|---|---|---|
| IdP unavailable during new admin session creation | Deny new sessions or use separately controlled emergency path | Login success, recovery time, traceability |
| Policy decision service slow | Cache valid decisions briefly if policy allows; strict timeouts | Authz p99, revocation delay, cache hit rate |
| Regional WAF loses connectivity | Fail over to another WAF edge/region with equivalent policy | Failover time, latency, false-block rate |
| Passive IDS loses telemetry | Maintain forwarding if risk permits, alert and address blind spot | Visibility gap, recovery time |
| Inline IPS fails/exhausts capacity | HA or backup path under an approved security plan | Drops, packet loss, bypass state, and security coverage |
| Log/SIEM service slow | Bounded buffering/backpressure, classify mandatory audits | Queue length, event loss, per-request cost |

**Low latency does not imply a reliable system** if protective layers are frequently bypassed due to timeouts or silent fail-open states. Dashboards must surface whenever controls are disabled, switch modes, or lose visibility.

## 10. Measurement Methodology and Isolating Security Overhead

### 10.1. Designing Comparative Experiments

To estimate the impact of a protective layer, choose a **baseline** and a **candidate** with transactions, load volume, connection types, network regions, and backend configurations matched as closely as possible. Preferably test in production-like staging and change **one variable** per measurement run.

A minimal runbook:

1. Record SLOs, threat model, enabled policies, path diagram, and configuration versions.
2. Select representative transactions (cold login, warm request, heavy query, VPN request, remote-region request).
3. Fix load parameters: RPS, VU count, route mix, payload, test duration, and load generator location.
4. Log configuration, version, UTC timestamps, baseline CPU/RTT, and total errors.
5. Measure with the security layer active in baseline; measure candidate after tuning or relocating.
6. Repeat measurements at multiple times to reduce random variance and warm-up bias.
7. Analyze **end-to-end** p50/p95/p99, isolating errors/throttling, traces, and per-component metrics.
8. Verify **security efficacy** as well (rule matches, blocked test cases, authz, alerts) before concluding.

Never alter live production protections to “measure without security” if doing so creates unapproved risk. Compare against an **isolated lab environment** or use controlled observability data, stating comparison limits explicitly.

### 10.2. Simple Observation Command with curl

The following command measures timing milestones for **a single request** to an endpoint the operator is authorized to test:

```bash
curl --silent --show-error --output /dev/null \
  --write-out 'dns=%{time_namelookup}s connect=%{time_connect}s tls=%{time_appconnect}s ttfb=%{time_starttransfer}s total=%{time_total}s http=%{http_code}\n' \
  --max-time 10 \
  https://example.internal/health
```

The metrics `time_namelookup`, `time_connect`, `time_appconnect`, and `time_starttransfer` are **cumulative timestamps from the start of the measurement**, not independent intervals to add together. For example, on a new HTTPS TCP connection, you can estimate TCP post-DNS via `time_connect - time_namelookup` and TLS post-TCP via `time_appconnect - time_connect`, though you must verify how curl handles proxies, connection reuse, HTTP/3, and specific protocol cases. On reused connections, several timing fields may be zero or carry different meanings.

A single curl run is only exploratory; p95/p99 cannot be inferred from one sample. To evaluate tail latency, use a multi-sample load tool under steady traffic and trusted telemetry.

### 10.3. Small Load Test in an Authorized Environment

Example k6 script for a **read-only** staging endpoint, generating up to roughly 300 scheduled requests over 30 seconds at 10 RPS if the load generator keeps up; reduce parameters if the target system is smaller or adjust to authorized scope:

```javascript
import http from 'k6/http';
import { check } from 'k6';

export const options = {
  scenarios: {
    steady: {
      executor: 'constant-arrival-rate',
      rate: 10,
      timeUnit: '1s',
      duration: '30s',
      preAllocatedVUs: 5,
      maxVUs: 10,
      gracefulStop: '2s'
    }
  },
  thresholds: {
    http_req_duration: ['p(95)<300', 'p(99)<600'],
    http_req_failed: ['rate<0.01']
  }
};

export default function () {
  const target = __ENV.TARGET_URL || 'http://127.0.0.1:8080/health';
  const response = http.get(target, {
    timeout: '5s',
    tags: { group: 'security-latency-lab' }
  });

  check(response, {
    'status 200': (r) => r.status === 200
  });
}
```

Run in the lab:

```bash
k6 run security-latency-lab.js
```

**Explanation:** the 300/600 ms and 1% thresholds illustrate SLOs, not universal standards. Record `dropped_iterations`, **actually sent** requests, 5xx, 401/403/429, timeouts, and client-side errors to verify whether threshold compliance resulted from lower-than-intended actual load. If policy intentionally blocks certain requests, separate valid blocks from system errors; do not let aggregate stats hide false positives.

### 10.4. Server-Side Observability Is Mandatory

| Component | Required metrics to collect | Usage |
|---|---|---|
| Client/load generator | RTT, DNS/TCP/TLS, TTFB/total, actual requests, errors | Measure end-to-end experience and load-tool health |
| VPN/edge | Tunnel RTT, crypto CPU, interface drops, PMTU, CPS | Identify tunnel and edge appliance overhead |
| Firewall/IPS | Session/conntrack, policy hits, PPS, CPU, packet drops | Distinguish network congestion from inspection load |
| WAF/gateway | Upstream request count, authz time, queues, 403/429/5xx | Isolate latency occurring before/to the backend |
| IdP/PDP | Policy evaluation time, cache hit/miss, timeouts | Diagnose authorization lookup delays |
| Application | Tracing, worker queues, CPU, GC, DB latency | Separate application costs from security components |
| SIEM/telemetry | Log ingest delay, buffer depth, event loss | Detect delayed or dropped visibility under load |

Claiming “adding a WAF increased p95 by 20 ms” is only substantiated when traffic, backend, test window, regional mix, and measurements are genuinely comparable. If backend CPU spiked due to an unrelated batch job at the same time, repeat the test or mark results inconclusive.

## 11. Quantitative Scenario: WAF and Authorization Policy

An internal transaction application runs in the cloud. The entry gateway enforces TLS, WAF, and token verification; backend services enforce per-transaction authorization. The architecture team is evaluating where to place the WAF and policy decisions to meet SLOs.

**Simulated targets:**

- Valid request p95 ≤ **300 ms**; p99 ≤ **600 ms** under standard operating load.
- Data access permissions must be verified at the backend.
- WAF must block a controlled test suite and log sufficient traceability data.
- No administrative endpoints exposed directly to the Internet.
- Permission freshness and token revocation policies must meet security requirements.

### 11.1. Illustrative Test Data

These numbers are simulated to teach decision methodology and do not represent any real product's performance. Each option uses identical transactions, request counts, and controlled load:

| Metric | P0: current architecture | P1: add distant centralized WAF | P2: edge WAF + controlled local policy |
|---|---:|---:|---:|
| End-to-end p50 (ms) | 105 | 142 | 117 |
| End-to-end p95 (ms) | 210 | 325 | 238 |
| End-to-end p99 (ms) | 420 | 680 | 470 |
| 5xx/timeout errors (%) | 0.2 | 0.4 | 0.2 |
| False-block rate on valid test suite (%) | No new WAF | 0.5 | 0.1 |
| WAF blocks malicious test suite | Not controlled per reqs | Passes suite | Passes suite |
| Admin path / backend authz | Separate policy | Policy kept | Policy kept |

Looking at p95, P1 increased by **115 ms** over P0; P2 increased by **28 ms**. These are **differences between observed percentiles**, not a claim that every request in P1 added exactly 115 ms. P1 breached both the 300 ms p95 and 600 ms p99 thresholds, failing targets under test conditions. P2 met the illustrative latency thresholds and showed a lower false-block rate than P1 on the sample set. However, adopting P2 still requires verifying **equivalent protection efficacy**, rule management across edge nodes, logging capability, availability, and origin-bypass risks.

### 11.2. Analyze Root Causes Rather Than Picking the Smallest Number

Simulated tracing in P1 showed most of the delta came from **detouring through a centralized region**, plus time spent by the gateway calling a PDP in another region. Improvements in P2 include:

1. Place edge WAFs close to request sources while keeping mandatory backend authorization.
2. Restrict direct origin access so policies cannot be bypassed via another hostname/IP.
3. Use local token verification where appropriate, with JWKS caching and risk-aligned expiration/revocation.
4. Centralize rule management and logging without adding a synchronous round-trip to every request.
5. Add failover, CDN cache miss, alternate-route, and sensitive-endpoint tests.

Lower p95 alone is insufficient if test rules are skipped, if the PEP fails to block invalid access, or if permission revocation takes too long.

### 11.3. Decision Criteria

P2 can be proposed if:

- Security tests pass and false positives remain within acceptable bounds.
- Both p95/p99 and valid-request success rates meet SLOs across multiple meaningful test runs.
- Disabling an edge node does not break coverage or create an unmonitored bypass path.
- Origin access is restricted by policy and all separate management paths are protected.
- Rollback procedures, policy versioning, and accountable owners are in place.

If these conditions are not yet proven, record the result as **INCONCLUSIVE** for further testing instead of approving based solely on a latency table.

## 12. Trade-offs by Application Type and Sensitivity Level

Never apply the same performance policy across every connection type:

| Application type | Primary performance goal | Dominant risk | Balanced design |
|---|---|---|---|
| Banking/transaction API | Consistent latency, correctness, success rate | Fraud, improper authorization, replay | Explicit authz, TLS, replay protection, suitable WAF; never skip transaction checks |
| Network/security admin UI | Safety and auditability; interactive latency tolerable | Unauthorized config changes, device takeover | Bastion/ZTNA, MFA, source ACLs; optimize jump-host placement |
| Real-time VoIP/video | Jitter, packet loss, RTT | Eavesdropping, session hijacking, service degradation | Media encryption, QoS, optimal routing; avoid unsuitable inline deep inspection on media |
| Public lookup API | TTFB, cache hits, scale | DDoS, bots, HTTP exploits | Edge CDN/WAF/rate limits, protect origin |
| Inter-datacenter data sync | Throughput and integrity | Leakage/tampering/connection disruption | VPN/mTLS, efficient routing, bounded parallelism, MTU checks |
| Infrastructure DNS | QPS and lookup latency | Abuse, cache poisoning, spoofing | Resolvers near clients, DNSSEC validation as needed, caching and query limits |

For VoIP, an IPS deep-scanning every media packet may add less value than proper segmentation, encryption, signaling controls, and anomaly detection. For a device-configuration API, a few tens of milliseconds of added access time matter far less than preserving strong authentication and auditing. These choices must follow specific business needs and threat models rather than automated rules.

## 13. Multi-Criteria Evaluation Model

A decision table should evaluate both quantitative and qualitative factors:

| Criterion | Evaluation question | Evidence source |
|---|---|---|
| **Risk reduction** | Which attack paths are blocked, at what confidence level? | Threat model, security tests, rule coverage |
| **Latency & tail latency** | How do p95/p99 behave at real loads and regions? | Load tests, synthetic monitoring, traces |
| **Availability** | Does failure of a protective component disrupt the entire path? | HA/failover tests, error budgets |
| **Scalability** | How high can RPS, CPS, PPS, and TLS handshakes/s scale? | Real benchmarks with policies enabled |
| **Cost** | What are infrastructure, egress, licensing, ops, and on-call costs? | TCO, financial/engineering reports |
| **Operability** | Can rules be updated, rolled back, and incidents investigated? | Runbooks, logs, config management |
| **Compliance and data** | Do TLS inspection and log retention meet data requirements? | Legal/internal security reviews |
| **Flexibility** | Can it deploy selectively by region, environment, and asset class? | Architecture, deployment tests |

If using weighted scoring, define **mandatory thresholds** beforehand. For example, an option violating administrative access controls cannot be “compensated” by a high latency score. Scores facilitate discussion; they do not replace risk assessment and approval.

### 13.1. Using the Pareto Frontier

Two options A and B may trade off differently: A cuts latency with lower defense coverage; B protects better but runs slower. The **Pareto frontier** consists of options where no other option is at least as good on all criteria and strictly better on one. Identifying this frontier focuses discussion; the final choice still depends on mandatory thresholds and business priorities.

For example, optimizing edge WAF placement may both **reduce latency** and **preserve coverage** compared to placing the WAF far away: a clear improvement. Not every problem is limited to two extremes of “secure but slow” versus “fast but insecure.”

## 14. Documenting Decisions as an ADR

The brief Architecture Decision Record template below captures a simulated decision:

```markdown
# ADR-NS-002: Place WAF Near Users, Keep Authorization at Backend

- Status: Proposed
- Date: 2026-11-28
- Context:
  Internal API has SLOs p95 <= 300 ms and p99 <= 600 ms
  under defined load; requires TLS, WAF, authz, and audit.
- Decision:
  Use regional edge WAF; origin accepts traffic only
  via controlled paths; verify data permissions at backend.
  Cache policy/token validation with appropriate TTL and revocation.
- Alternatives:
  (1) Centralized WAF in a single region;
  (2) Inline IPS on every segment;
  (3) Edge WAF with uniform policy.
- Evidence:
  Tests P0/P1/P2; p95 was 210/325/238 ms respectively;
  p99 was 420/680/470 ms;
  security tests and false-positive tests per test report.
- Security constraints:
  No open origin bypass; always enforce TLS and backend authz;
  monitor rule parity, edge incidents, and revocation authority.
- Consequences:
  Reduces RTT/hairpin; increases policy distribution/coordination cost.
- Verification:
  Multi-region load tests, HA tests, policy parity, blocked cases,
  log evidence, and route-bypass checks.
- Rollback:
  Revert to approved WAF config; preserve TLS,
  authz, and management paths; trigger per stop conditions.
- Owners:
  Network Security + Platform + Application Owner
- Review triggers:
  SLO breach, architecture change, bypass discovered,
  revocation requirement change, or significant operational cost.
```

ADRs can use Markdown/YAML per project conventions, provided content explains to future readers **why this option was chosen and when it must be revisited**. Any p95/p99 numbers in an ADR must reference specific test results alongside load conditions, regions, and measurement dates; in the example above, they are simulated data.

## 15. Post-Deployment Testing and Long-Term Operations

A security–latency decision does not end when configuration merges. Latency and risk evolve as traffic grows, new payloads appear, IPS upgrades roll out, regions change, IdP policies shift, or service mesh hops are added.

### 15.1. Continuous Monitoring

- **By experience:** p50/p95/p99, TTFB, TLS handshakes, errors/timeouts by region, route, and user segment.
- **By security component:** WAF/IPS block rates, false positives, policy eval p95/p99, cache hit/miss, fail-open/bypass state, signature versions.
- **By capacity:** dataplane/crypto CPU, TPS/CPS/PPS, active sessions, queue lengths, dropped packets, egress throughput.
- **By availability:** failover time, valid-request success rate, rollback triggers, status of management/emergency paths.
- **By security:** authz denials, privilege changes, direct origin hits, invalid sources, log quality.

Never judge a security control safe merely because average CPU is low; it could still spike p99 due to rare remote policy lookups. Conversely, do not conclude a WAF is “useless” because few rules trigger on a normal day; combine threat modeling with controlled malicious sample testing.

### 15.2. Alerts and Review Triggers

Useful triggers include:

1. p95/p99 breaches SLOs over a statistically meaningful measurement window with stable request mix.
2. Gateway CPU/queue/session usage approaches safe limits, even before SLOs break.
3. 403/429 responses on legitimate requests rise following a new rule or user-group change.
4. Fail-open/bypass policies activate or inspection components stop receiving telemetry.
5. Changes to IdP, TLS/certs, VPN routes, CDN/regions, or security tools alter the critical path.
6. Newly discovered vulnerabilities or attack patterns raise protection requirements.
7. SLOs shift by transaction class or traffic scale, requiring updates to latency budgets and capacity plans.

After a performance incident, build a timeline capturing rule changes, deployments, load, VPN links, security logs, and backend metrics. Synchronize clocks and distinguish event time from ingest time to avoid misattributing root causes.

## 16. Common Pitfalls

| Pitfall | Why it is dangerous | Mitigation |
|---|---|---|
| Disabling TLS/mTLS to cut latency | Loses transit confidentiality/authentication | Reuse connections, optimize handshakes and crypto |
| Summing per-hop p95s as end-to-end p95 | Percentiles of sums do not add directly | Measure end-to-end requests and critical paths with traces |
| Measuring only p50 at zero load | Misses queueing and peak-hour p99 | Measure across load levels and user distributions |
| Putting all policies in a distant gateway | Hairpins, higher RTT, centralized dependency | Move appropriate controls to edges/regions near clients |
| Disabling IPS or WAF solely due to overhead | Unassessed loss of risk mitigation | Tune, scale capacity, adjust placement, verify security coverage |
| Measuring only during normal gateway operation | Unknown if failover false-blocks or opens bypasses | Test HA, timeouts, and approved degradation modes |
| Caching authz indefinitely | Revoked permissions stay usable | Bounded TTL, invalidation/revocation, auditing |
| Treating all 403/429s as application errors | Distorts latency and protection metrics | Separate valid blocks, false positives, and 5xx errors |
| Blaming the firewall for every delay | Could be DNS, TCP, backend, DB, or network | Use tracing, packet metrics, and controlled experiments |
| Inferring latency from datasheet throughput | Ignores TLS inspection, signatures, payload, CPS | Benchmark with real policies and workloads |
| Measuring before–after while also changing backend | Cannot isolate causal factor | Hold environment steady, change one factor at a time |
| Not documenting decisions/residual risks | Future teams struggle to maintain and revisit | Maintain ADRs with owners, measurements, and review triggers |

## 17. Applied Exercises

### Exercise 1 — Calculate a Latency Budget

An application targets **end-to-end p95 ≤ 250 ms**. Engineering allocates an illustrative budget by typical timings: network 35 ms, gateway 25 ms, app 85 ms, DB 70 ms, buffer 35 ms.

1. Does the total budget equal exactly 250 ms?
2. If the gateway is estimated to add 15 ms to a typical request, which adjustment would you make first?
3. Why can't you sum each component's p95 to prove SLO compliance?

*Hint:* Total 35 + 25 + 85 + 70 + 35 = **250 ms**. You could cut hairpinning, reuse TLS, optimize policy checks, increase capacity, reduce app queries, or reallocate buffer; choose based on profiling and protection level. p95 must be measured on the end-to-end distribution of the same request set.

### Exercise 2 — Impact of a Gateway

Simulated experiment:

| Metric | Before optimization | After optimization |
|---|---:|---:|
| p50 | 100 ms | 106 ms |
| p95 | 260 ms | 225 ms |
| p99 | 750 ms | 470 ms |
| Error rate | 0.5% | 0.3% |

1. Why did p50 increase while p95/p99 decreased?
2. Could rate limiting/concurrency caps protecting the backend explain this?
3. What metrics do you need to rule out that the post-optimization run simply had fewer heavy requests?

*Hint:* An inspection/control layer can add minor overhead to every request while reducing queueing/timeouts at peak, improving tail latency. Compare RPS, route mix, payload, concurrency, successful requests, 429/403s, and backend metrics before and after.

### Exercise 3 — Permission Caching and Revocation Time

A gateway calls a PDP taking 12 ms on average, 90 ms at p99. The team proposes caching decisions for 5 minutes to reduce PDP calls on regular requests.

1. Where might latency improve?
2. What is the risk if an account is locked immediately after a cache entry is created?
3. Propose suitable TTLs and invalidation mechanisms for standard read APIs versus firewall configuration change APIs.

*Hint:* TTL cannot be picked purely on latency gains. Sensitive admin APIs may require fresh checks or event-driven revocation; less sensitive read APIs may use bounded caching if approved. Measure PDP p99, cache hits, actual revocation enforcement delay, and PDP failure behavior.

### Exercise 4 — Distant VPN Path

Employees in Region A access an application in Region A, yet the VPN concentrator sits in Region B, forcing all traffic along A → B → A. Propose improvements to cut RTT while preserving security requirements; describe a comparative measurement plan accounting for TLS, DNS, MTU, routing, and sessions.

*Hint:* Consider regional VPN/secure edges or approved routing, uniform authentication, origin protection, and centralized logs. Measure from user vantage points and verify trust boundaries and policies before/after the change.

### Exercise 5 — Draft an ADR

Choose one of three scenarios: protecting a public API with WAF, protecting router management via ZTNA/bastion, or controlling internal services with mTLS and IPS. Write an ADR covering context, threat model, two alternative options, security pass/fail criteria, latency budget, metrics to collect, residual risks, rollback, and review triggers.

## 18. Self-Check Questions

1. Why can a firewall with high throughput still degrade p99 latency?
2. How does TLS latency differ between new connections and resumed sessions?
3. Why does a passive IDS normally not add a synchronous check to the dataplane?
4. Beyond rule-evaluation time, what other sources of overhead can a distant WAF introduce?
5. When is per-request authorization necessary, and what risks does decision caching introduce?
6. Why can't component p95s be summed directly into request p95?
7. When is fail-closed necessary, and what operational measures reduce availability impact?
8. How can you confirm an observed latency increase comes from the IPS rather than the backend or traffic mix?
9. What signals indicate that rate limiting is improving p99 while wrongly blocking legitimate users?
10. What evidence should a security–latency ADR record so it can be revisited after six months?

**Lesson takeaway:** network security architecture decisions must start from risks and measurable SLOs, then select appropriate placement, algorithms, capacity, and redundancy for each control. Sustainable latency improvements come from understanding the critical path and eliminating overhead that adds no defensive value; protective efficacy, access control, and forensic capability must always be verified with evidence.
