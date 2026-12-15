# Anycast and scrubbing services in DDoS defense

Suppose a ticketing application hosts its origin server in a data center with a 5 Gbit/s Internet link. On launch day, the system receives an abnormal traffic surge far exceeding that link's capacity. Even with perfectly accurate drop rules, a firewall at the origin **cannot rescue a link that saturates before packets ever reach the firewall**. An **upstream** absorption and filtering layer ahead of the bottleneck is required.

Two foundational components in DDoS defense architectures are **Anycast** and **scrubbing services**. Anycast allows a single IP address or prefix to be advertised and served from multiple geographic locations, routing traffic to one of those sites. A scrubbing service leverages high-capacity networks and specialized filters to separate suspected attack traffic from legitimate traffic, forwarding only clean traffic to the protected system.

This lesson belongs to the **DDoS** chapter of **SECURITY_NETWORK_SECURITY**. Its connections to firewalls, network segmentation, VPNs, IDS/IPS, connection authentication, DNS protection, cloud security, and threat modeling are particularly clear: maintaining availability under attack depends not just on packet filters, but on **network paths, authn/authz, capacity, observability, and incident response processes**.

## 1. Root problem: which resources does DDoS exhaust?

**Distributed Denial of Service (DDoS)** uses multiple sources or distributed emitters to degrade service availability. Targets can include link bandwidth, packet-processing capacity, connection state tables, or application capacity.

| Pressure category | Commonly observed metrics | Typical bottleneck | Appropriate defense layers |
|---|---|---|---|
| **Volumetric L3/L4** | Gbit/s, packets/s, interface utilization | Internet link, uplink, router, DC port | Upstream mitigation, Anycast capacity, scrubbing, ISP coordination |
| **Packet-rate / forwarding exhaustion** | Packets/s, network-device CPU, dropped packets | Routers, firewalls, flow processors | Early filtering, high-capacity forwarding, scrubbing |
| **State/connection exhaustion** | New connections/s, concurrent sessions, SYN backlog, state table | Stateful firewalls, load balancers, hosts | Connection protections, state-aware mitigation, rate controls |
| **Application-layer L7** | Requests/s, p95/p99 latency, CPU/DB pools, error rates | APIs, auth, search, databases | WAFs, bot controls, caching, quotas, auth, backend safeguards |
| **Shared dependencies** | DNS errors, gateway 5xxs, auth failures | DNS, IdP, API gateways, logging, cloud control planes | Distributed dependencies, least-privilege controls, monitoring, fallbacks |

A single attack often pressures multiple layers simultaneously. Thus **large bandwidth alone does not stop L7 DDoS**, and clever WAF rules cannot help when packets drop on a saturated link ahead of the WAF.

### 1.1. Three metrics frequently confused

- **bps (bits per second):** data rate across a link; gauges bandwidth saturation risk.
- **pps (packets per second):** packet count devices must forward or classify; small packets can generate huge pps even at modest bps.
- **rps (requests per second):** application-layer request rate; one heavy reporting request can outweigh hundreds of cached static page fetches.

Never infer DDoS resilience from one headline number like "up to 100 Gbit/s": check **measurement point, actual available capacity, regional distribution, pps, session capacity, clean-traffic return throughput, and contractual limits**.

## 2. What is Anycast?

**Anycast** is an addressing and routing technique where multiple locations announce and serve the same IP address or network prefix. Internet routing—typically via **Border Gateway Protocol (BGP)** at inter-domain scale—selects a path delivering packets to one of the announcing locations.

Consider a service network operating three Points of Presence (PoPs) across three regions. All three stand ready to accept traffic destined for the same Anycast service. External networks route traffic toward whichever PoP BGP selects based on routing attributes and policy.

~~~mermaid
flowchart TB
    U1["User source A / network A"] --> R1["Internet / BGP decision"]
    U2["User source B / network B"] --> R2["Internet / BGP decision"]
    U3["User source C / network C"] --> R3["Internet / BGP decision"]
    R1 --> P1["PoP 1: Anycast service"]
    R2 --> P2["PoP 2: Anycast service"]
    R3 --> P3["PoP 3: Anycast service"]
    P1 --> S["Regional service or processing tier"]
    P2 --> S
    P3 --> S
~~~

**This diagram shows one routing snapshot**, not a promise that each source stays pinned to a fixed PoP. BGP shifts paths whenever topology or policy changes. Each PoP processes traffic per its deployed role: DNS, CDN, reverse proxy, DDoS filtering, or another network service.

### 2.1. Anycast does not guarantee "geographically nearest"

Selected paths depend on routing policy, local preference, AS path length, peering agreements, ISP rules, and link states. The chosen PoP may **not be closest in kilometers**, nor always yield the lowest latency.

Key facts to remember:

1. **BGP picks paths based on network policy**, with no direct awareness of server CPU, app bandwidth, or database utilization.
2. One PoP may draw a disproportionate traffic share even while peer PoPs sit lightly loaded.
3. Withdrawing a route or tuning announcements shifts traffic elsewhere, yet convergence speed and session impact depend on network conditions.
4. Anycast is a **distribution and steering mechanism**, not a filter deciding whether packets are malicious.

### 2.2. Anycast vs. Unicast and DNS traffic steering

| Mechanism | Selection granularity | Strengths | Limitations |
|---|---|---|---|
| **Unicast** | Single target IP bound to one routed endpoint | Simple to reason about; fits single-origin setups | A single uplink or site becomes a single bottleneck |
| **Anycast** | Multiple sites announce the same IP/prefix; BGP selects path | Disperses traffic topologically and eases site failover | Load imbalance, route convergence, session stability |
| **DNS geo/latency steering** | DNS returns different IPs per policy/resolver visibility | Steers by domain name and DNS logic | Caching/TTLs, resolver placement, cannot steer hardcoded IP traffic |
| **Application global load balancing** | Proxies/gateways choose backends by health, latency, identity, or policy | Incorporates real service health | Must protect the proxy tier itself and paths into it |

These techniques **combine cleanly**: DNS steers users to a CDN's Anycast range; Anycast PoPs terminate HTTPS and load-balance to regional backends; scrubbing drops abnormal traffic before it hits the origin.

### 2.3. Anycast and stateful connections

For brief UDP request/response exchanges, shifting across PoPs may be manageable depending on the app. For stateful TCP, QUIC, TLS sessions, or PoP-resident state, mid-session path shifts can send packets to a PoP lacking matching session state.

Never assume **Anycast automatically preserves every active session when a PoP fails**. Designs rely on proxy architectures, distributed state, stable routing, or client reconnect handling—requiring validation against real workloads including WebSocket, HTTP/2, HTTP/3, and long-lived connections.

## 3. How Anycast helps defend against DDoS

Anycast can **spread load across multiple high-capacity sites** instead of funneling everything through one small Internet pipe. Sources across different networks naturally land at different PoPs, letting providers inspect and filter close to ingress.

However:

- A large source network or concentrated botnet can still overwhelm a single PoP.
- A sufficiently massive attack can exhaust one PoP, peering link, or transit carrier despite huge global aggregate capacity.
- Flows already dropped upstream ahead of the service will not benefit from adding origin CPU.
- L7 attacks hitting CPU-heavy APIs sail right past BGP distribution and exhaust the shared backend.
- Routing shifts can dump traffic onto adjacent regions, causing cascading overload if capacity planning fell short.

**Anycast is not a standalone "DDoS shield."** It works best paired with scrubbing/edge enforcement, ample network headroom, and incident coordination.

## 4. What is a scrubbing service?

**Scrubbing** processes traffic inside high-capacity DDoS mitigation infrastructure to detect and drop or throttle unwanted traffic per policy while forwarding legitimate traffic onward to the protected service.

A **scrubbing service** may be operated by an ISP, specialized DDoS vendor, cloud provider, or self-hosted enterprise infrastructure. It typically provides:

- High-capacity upstream network connectivity and processing pipelines.
- Filtering using protocols, packet/flow statistics, reputation signals, challenges, or L7 WAF policies where HTTP is terminated.
- Anomaly monitoring, activation triggers, and operator coordination portals.
- A **clean-traffic** delivery path back to the origin post-filtering.
- Redundancy, latency/loss tracking, and mitigation decision audit logs.

**Scrubbing never guarantees 100% bad traffic dropped and 100% good traffic passed.** Accuracy depends on placement, inspection depth, available signals, encryption, rule design, capacity limits, and tuning quality.

### 4.1. Always-on vs. on-demand models

| Model | Normal traffic path | Strengths | Tradeoffs |
|---|---|---|---|
| **Always-on** | Traffic continuously traverses edge/scrubbing | Continuous visibility; zero route-activation delay when attacks start | Permanent reliance on provider paths; potential baseline latency and cost |
| **On-demand** | Traffic uses normal paths until an incident triggers diversion | Avoids permanent path changes; can optimize normal-state cost | Detection/activation/BGP convergence delay; route shifts can disrupt sessions |
| **Hybrid** | HTTP stays always-on at edge; other IP/UDP services use on-demand scrubbing | Matches protection to traffic type and criticality | Multiple policy planes; easy to miss endpoints or misread coverage |

Never choose solely on price. Weigh RTO/RPO needs, service sensitivity, **time from detection to active mitigation**, traffic shapes, failover testability, and operational responsibilities.

## 5. How traffic is diverted and scrubbed

Two architectures dominate, depending on service protocol and provider.

### 5.1. Reverse proxy / CDN for HTTP(S)

Clients connect to the provider's edge endpoint. The edge filters traffic using network and HTTP policies before forwarding permitted requests to the origin:

~~~mermaid
flowchart LR
    C["Client / Internet source"] --> E["Anycast PoP / CDN / WAF"]
    E --> D{"Classify traffic"}
    D -->|"Legitimate or policy-compliant"| G["Protected connection to origin"]
    D -->|"Restricted"| B["Drop / Rate limit / Challenge"]
    G --> O["Origin / API backend"]
    E -.->|"Logs / metrics"| M["Monitoring and coordination"]
    B -.->|"Action / reason"| M
~~~

Depending on the product, the edge handles TLS termination, caching, quotas, WAF rules, and bot controls. **If traffic uses TLS pass-through**, the provider cannot inspect HTTP URIs or bodies to enforce L7 rules requiring payload visibility; verify TLS termination points and provider visibility scope.

For HTTP, serving cache hits directly from edge PoPs sharply cuts clean requests forwarded to the origin. Still, caching is unsafe for arbitrary payloads: cookies, personal data, tenant/user-scoped views, and write requests require strict cache policies.

### 5.2. BGP diversion to scrubbing centers for IP services

For services needing native IP preservation or non-HTTP protocols unsuited to reverse proxies, infrastructure relies on routing diversion:

~~~mermaid
flowchart TB
    I["Internet: traffic to protected prefix"] --> B["Authorized BGP diversion point"]
    B --> S1["Scrubbing center / PoP A"]
    B --> S2["Scrubbing center / PoP B"]
    S1 --> F1{"Mitigation policy"}
    S2 --> F2{"Mitigation policy"}
    F1 -->|"Clean traffic"| T["GRE / IPsec / Private interconnect / clean path"]
    F2 -->|"Clean traffic"| T
    F1 -->|"Dropped traffic"| X["Dropped / limited"]
    F2 -->|"Dropped traffic"| X
    T --> O["Origin / customer network"]
    O -.->|"Designed return path"| I
~~~

This diagram is **conceptual**, not instructions for manipulating public BGP routing. Providers may announce prefixes on a customer's behalf under explicit authorization or use provider-specific triggers. Transports like **GRE, IPsec, and private interconnects** represent clean-traffic options varying by architecture; no deployment uses all of them simultaneously.

Logical sequence:

1. **Normal state:** traffic reaches the prefix/service along baseline paths under continuous baseline monitoring.
2. **Anomaly detection:** bps/pps, session, app, flow metrics, and upstream alerts signal mitigation is needed.
3. **Authorized mitigation activation:** traffic diverts through scrubbing per contract and routing workflow.
4. **Classification and filtering:** network, transport, and app policies apply within technical visibility limits.
5. **Clean-traffic delivery:** permitted traffic travels over a secure, adequately sized path to the backend, which still enforces authentication and authorization.
6. **Post-incident review:** assess effectiveness, false positives, response lessons, and transition back to steady state.

### 5.3. Never confuse tunneling with encryption

**GRE** is an IP encapsulation protocol; by itself it **neither encrypts nor authenticates** payloads. If transit paths and threat models require payload confidentiality or link authentication, wrap or replace it with IPsec, TLS, or verified private interconnects. Never assume "it traveled over a GRE tunnel" means data stayed confidential.

**MTU and encapsulation overhead** also matter: adding tunnel headers can push packets past path MTU, triggering fragmentation or silent black-holes if Path MTU Discovery / ICMP is blocked. When preparing scrubbing, test packet sizes, TCP MSS clamping, both IPv4/IPv6, and failover behavior.

### 5.4. Return paths and asymmetric routing

In some designs, inbound requests arrive via scrubbing while outbound replies return to clients along a direct ISP path (*asymmetric routing*). Routing allows this, yet stateful firewalls, NAT gateways, and anti-spoofing checks may drop flows when they miss one direction.

Therefore verify:

- Inbound/outbound paths during **normal state** and **active mitigation**.
- Whether stateful firewalls, NAT, tunnels, or policy devices require seeing **both directions**.
- How source IPs are preserved, NATted, or proxied, and which trusted mechanism supplies real client IPs to backends.
- Impact on DNS, TLS certificates, QUIC, WebSockets, load balancers, idle timeouts, and long-lived sessions.
- How active sessions transition when reverting from scrubbing back to normal paths.

Never conclude traffic is safe simply because clean-traffic bandwidth rose; confirm at the destination that applications function properly and unauthorized traffic stays blocked.

## 6. BGP, announcement authorization, and routing integrity

Anycast and scrubbing architectures depend heavily on **route announcement authority and routing correctness**. Customers and providers must explicitly define prefix diversion permissions, change authority, authorized origin ASNs, and incident workflows.

Key concepts:

| Concept | Role in design | Risk if misconfigured |
|---|---|---|
| **AS / ASN** | Routing domain governed by BGP policy | Misidentifying prefix owners or authorized announcers |
| **Prefix** | IP block routed and protected | Protecting only partial assets while leaving secondary IPs exposed |
| **BGP advertisement/withdrawal** | Announcing or withdrawing prefix reachability per workflow | Total reachability loss or unexpected traffic shifts |
| **RPKI / ROA** | Supports origin-AS authorization validation for prefixes | Misconfigured ROAs can mark legitimate announcements invalid |
| **IRR and route filters** | Registry records carriers use to build route filters | Stale records or flawed filters block reachability |
| **Peering/transit** | Traffic exchange paths and routing reach | Bottlenecked PoPs or upstream transit links |
| **Route convergence** | Process as networks recalculate best paths | Transient jitter, packet loss, and session resets |

**RPKI origin validation does not validate full AS paths or replace comprehensive routing policy.** For on-demand scrubbing, review provider announcement authorization against ISP route-filtering checks; never announce or withdraw live BGP prefixes merely for learning exercises.

Operational defense rule: **routing changes can impact global Internet reachability**—require an owner, approval, rollback plan, multi-region monitoring, and coordination with NOC/ISP/provider teams.

## 7. Layered filtering inside a scrubbing service

DDoS filtering is far more than a blunt "deny all suspicious" ACL. Combine layers matching traffic and service types:

| Layer | Defensive control examples | Limitations |
|---|---|---|
| **L3/L4 network filtering** | Anti-spoofing where possible, protocol sanity checks, dropping clearly invalid policy violations | Avoid dropping valid protocols or shared NAT traffic |
| **Flow/connection protection** | Packet/session rate limits, state-exhaustion shields, connection proxies where suited | Poor thresholds block legitimate peak surges |
| **UDP/protocol-specific** | Allowlisting permitted UDP services, dropping malformed packets, app quotas | Valid UDP apps rarely fit TCP-oriented policies |
| **HTTP(S) WAF/bot control** | Per-identity/route rate limits, selective challenges, caching, costly-endpoint shields | Unsuitable for many mobile/webhook APIs; false positives |
| **DNS protection** | DNS Anycast, query-type controls, anti-abuse on owned DNS servers | If authoritative DNS goes down, all dependent layers go unreachable |
| **Application/backend protection** | AuthN/AuthZ, tenant quotas, concurrency caps, queues, circuit breakers | Cannot fix upstream saturation without early network layers |

Providers employ specialized mitigation techniques; always verify **exact product capabilities and limits**, never assuming every scrubber decrypts HTTPS or shares identical rate-limiting semantics.

### 7.1. Why IP-only filtering falls short

An entire office may sit behind one NAT IP; mobile carriers and VPNs rotate IPs constantly. Conversely, malicious events spread across thousands of IPs and ASNs. Classification should weigh **multi-dimensional context**: protocol state, flow history, workload identity when available, application routes, regional baselines, and transaction outcomes.

IP reputation and geography are merely signals, **not conclusive proof of identity or intent**. Build mechanisms to handle false positives and tightly scoped exemptions for real customers, partners, and monitors.

### 7.2. Blackholing and target protection

Under extreme conditions, networks may invoke **blackholing** or priority-drop policies to safeguard shared infrastructure. This carries a severe tradeoff: legitimate traffic to the blackholed target drops too.

Never equate blackholing with service-preserving scrubbing. Activation requires explicit justification, minimal prefix scope, expiration TTL, senior authorization, and recovery procedures. It may save surrounding infrastructure while knowingly taking the targeted service offline temporarily.

## 8. Reference architecture for SaaS and cloud services

Assume an enterprise operates:

- Public websites and APIs across multiple regions.
- Origins inside private cloud networks accepting traffic only from proxy/scrubbing tiers and controlled operational paths.
- Administrative tools accessed via VPN/ZTNA, never exposed to the public Internet.
- Data stores and DNS as critical dependencies.

### 8.1. Segmentation principles

~~~mermaid
flowchart LR
    C["Internet client"] --> E["Anycast edge / Scrubbing / WAF"]
    E --> G["Source-restricted origin ingress"]
    G --> A["Web / API with authz"]
    A --> D[("Data zone / DB")]
    O["Operator via ZTNA"] --> M["Management entry point"]
    M --> A
    M --> G
    E -.-> SIEM["Metrics / SIEM / SOC"]
    G -.-> SIEM
    A -.-> SIEM
~~~

Defenses split across zones:

1. **Edge:** ingests traffic globally, enforces policies, preserves upstream capacity.
2. **Origin ingress:** accepts only approved paths from scrubbing/edge and management channels; enforces upstream authentication where supported.
3. **Application:** validates tokens, resource permissions, per-account/tenant rate limits, and business logic.
4. **Data zone:** blocks direct Internet access to databases; allows only specific application connections.
5. **Management zone:** restricted to authenticated staff and automation with MFA and audit trails, honoring segmentation.

### 8.2. Blocking direct-to-origin access

If origin IPs leak or secondary endpoints remain exposed, traffic can **bypass Anycast and scrubbing completely**. Evaluate controls:

- Origin security groups/firewalls/ACLs allowing solely **current, authorized provider ranges** or private interconnects.
- For HTTP, validate upstream/tunnel auth, hostnames/TLS, and proxy rules rather than trusting client-forgeable headers alone.
- Audit legacy public IPs, secondary subdomains, debug endpoints, IPv6 addresses, staging environments, backup gateways, and partner links.
- Shield SSH/RDP and control planes behind dedicated management paths, strong identity, and source limits.
- Monitor DNS, IP, routing, firewall, and cloud resource changes for accidental origin exposure.

If an API requires direct non-proxied client access, implement **network-level scrubbing/tunneling** or approved compensating controls; never call a service "protected" while uncontrolled bypass paths remain open.

### 8.3. Clean traffic still requires authorization

Scrubbing inspects only visible signals and coarse policies. **"Clean traffic" does not mean the caller is authorized to read data.** Origins must still enforce:

- User/workload authentication and object/tenant authorization.
- Caps on costly endpoints, concurrency, job queues, and DB connections.
- WAF/API input validation and business-logic safeguards.
- Audit logging with correlation IDs while protecting sensitive fields.

Especially in multi-tenant SaaS, clean traffic from Tenant A must never touch Tenant B's data merely because both entered through the same edge.

## 9. Capacity planning: sizing the true bottleneck

Evaluate defensive architectures end-to-end along the **entire path**, not just advertised scrubbing capacity.

| Measurement point | Question |
|---|---|
| PoP transit/peering | Is regional capacity sufficient if BGP concentrates traffic at one PoP? |
| Scrubbing pipeline | Can devices sustain required pps, flow/session tables, and L7 inspection? |
| Clean tunnel/interconnect | Could permitted traffic exceed return-tunnel or interconnect capacity? |
| Origin firewall/NAT | Will clean traffic surges exhaust state tables or CPU? |
| Load balancer/ingress | What are connection caps, TLS handshake limits, and retry impacts? |
| Backend/DB/queues | Can heavy legitimate requests saturate the backend? |
| DNS/IdP/monitoring | Do dependencies contain single points of failure? |

### 9.1. Illustrative link capacity example

Suppose at a given moment:

- Traffic heading toward the service: **40 Gbit/s** (without assuming all of it is malicious).
- The scrubbing tier has sufficient capacity to absorb and process that load.
- Post-filtering permitted traffic forwarded to origin: **3 Gbit/s**.
- Return path to origin: **5 Gbit/s**, measured at the same layer including encapsulation overhead.

From these numbers, **3 Gbit/s sits below 5 Gbit/s**, so **average bandwidth** appears within limits. Yet safety is still unproven: inspect **packets/sec, microbursts, tunnel overhead, competing traffic sharing that uplink, TLS handshakes, session tables, and application load**.

Slamming tight UDP/TCP caps to force clean traffic down to 1 Gbit/s can break real users. The objective is not "lowest possible bandwidth," but **sustaining business operations with risk-calibrated controls**.

### 9.2. Evaluating redundancy and load distribution

Anycast never splits traffic evenly across PoPs. Test failure scenarios: **a PoP going offline**, routing shifts dumping load onto an adjacent PoP, clean-tunnel failures, or provider maintenance. Tests must be realistic enough to validate SLOs and convergence while **never flooding public infrastructure to simulate DDoS**.

Coordinate drills with providers via **authorized tests, bounded synthetic loads, or replay/path simulations on existing telemetry**—never launching unapproved Internet floods.

## 10. Incident detection and measuring mitigation efficacy

### 10.1. Minimum telemetry sources

| Source | Fields/metrics to inspect | Purpose |
|---|---|---|
| Router/ISP | Bps, pps, interface drops, routes, peering states | Spot link saturation and routing shifts |
| Anycast/PoP | Regional traffic, per-PoP health and availability | Detect skewed concentration or regional loss |
| Scrubbing service | Ingress volume, filtered/allowed rates, mitigation type, activation time | Evaluate filters and residual origin volume |
| Tunnel/clean path | Loss, RTT, throughput, MTU/fragmentation, tunnel status | Ensure clean traffic reliably reaches origin |
| Firewall/NGFW | Accepted/denied flows, session tables, connection drops | Protect ingress and spot traffic drift |
| WAF/API | RPS, 403/429/5xxs, bot signals, challenges, auth failures | Separate L7 abuse from false positives |
| Application | P95/p99 latency, error rates, capacity, transaction completions | Confirm legitimate users still succeed |
| SOC/audit | Rule versions, change tickets, timelines, telemetry sources | Investigate and account for actions |

Reporting **"filtered 95% of traffic" fails** if the remaining 5% topples the database, or if real customers made up a large chunk of the dropped 95%. Measure **end-to-end availability and user experience**, transaction completions, dropped traffic profiles, error rates, and operational cost.

### 10.2. Incident timeline

Illustrative **synthetic** incident log:

~~~text
09:00  Baseline: steady service, 1.2 Gbit/s across edge.
09:03  Telemetry detects bps/pps rising sharply past baseline.
09:05  SOC confirms user impact and classifies L3/L4 vs. L7.
09:07  Provider confirms mitigation engaged per runbook.
09:10  Clean traffic to origin within capacity; API p95 drops.
09:20  Legitimate user cohort hit false-positive rate limits; narrow exception reviewed.
09:40  Routing and rules stabilize; ongoing monitoring continues.
10:30  Timeline, policy changes, impact, and lessons documented.
~~~

**Never mistake sample timestamps for provider SLA guarantees.** During real incidents, correlate clocks across routers, scrubbers, DNS, gateways, and apps, normalizing time zones and clock skew.

### 10.3. Contextual alerts and false positives

Users sharing NATs, authorized crawlers, backup jobs, and partner batch APIs create legitimate traffic bursts. Per-IP filters block real users, while distributed threats slip past. Assess **traffic shapes, identities, transaction validity, backend load, error rates, and operational calendars**.

When investigating false positives, record **which rule, match condition, client cohort, impact, and proposed scoped, time-bound exemption**. Never open network-wide allowlists merely to silence tickets.

## 11. Verifiable DDoS deployment and response workflow

### Step 1 — Inventory services and dependencies

Document IPs/prefixes, hostnames, origins, ports/protocols, client flows, partner APIs, DNS, admin paths, tunnels, and cloud regions. Classify which services work behind reverse proxies vs. requiring IP-level scrubbing. Record owners and bypass paths to close.

### Step 2 — Choose the protection model

Pick always-on, on-demand, or hybrid based on outage impact, traffic profiles, and provider capabilities. Review BGP diversion requirements, provider Letters of Authorization, RPKI/IRR records, and **exact protected prefixes** with network/ISP teams.

### Step 3 — Engineer the clean path

Select appropriate tunnels, interconnects, or proxies. Test MTU, latency, return paths, NAT/client-IP preservation, TLS/mTLS, firewall statefulness, HA, and backup paths. Close origin exposure with tight ingress rules and authentication.

### Step 4 — Define filtering policies and baselines

Profile normal traffic by bps/pps/rps, protocols, regions, peaks, partners, backups, and transaction volumes. Start with minimal rules in observe mode, avoiding ungrounded static thresholds.

### Step 5 — Conduct safe diversion drills

Inside authorized windows with provider support, verify activation triggers, route convergence, bidirectional flows, loss/latency, session continuity, DNS, caching, and rollback. Operate under approved change control—**never hijacking live BGP announcements or flooding out-of-scope links**.

### Step 6 — Execute during incidents

Follow runbooks with clear escalation triggers: who staffs NOC/SOC, who contacts ISP/provider, who approves policy edits, what signals confirm incidents, and how service owners are updated. Log every mitigation and verify clean traffic against user outcomes.

### Step 7 — Postmortem and continuous improvement

Document timelines, route/policy diffs, per-tier performance, impacted customers, false positives, recovery durations, and lessons learned. Refresh baselines, capacity, emergency contacts, provider contracts, and test plans whenever adding regions or tenants.

## 12. Fail-open, fail-closed, and tradeoffs

When scrubbing centers or tunnels fail, systems face a choice:

- **Fail-open / bypass mitigation:** preserves partial direct connectivity over normal routes while exposing origins to unfiltered traffic.
- **Fail-closed:** preserves security boundaries while risking total user disconnection if no protected alternate path exists.
- **Failover to alternate PoP/tunnel/provider:** sustains service if backup capacity suffices, though active sessions may reset.

There is no universal answer. For sensitive services, weigh **business impact, origin-exposure risk, failover mechanics, compliance mandates, and session semantics** before selecting failure modes. Network failover and application failover are not interchangeable actions.

## 13. Common design risks

| ID | Pitfall / scenario | Consequence | Control and evidence |
|---|---|---|---|
| D01 | Treating Anycast as a complete DDoS filter | Does not separate good from bad traffic; PoPs can saturate | Pair with scrubbing/WAF and capacity monitoring |
| D02 | Sizing only off global aggregate capacity | Small peering links or regional PoPs still choke | Measure per PoP, ISP, packet rate, and return paths |
| D03 | Leaving public origin endpoints exposed | Traffic hits origin directly, bypassing scrubbing | Lock down unauthorized sources; audit DNS/IPs/IPv6 |
| D04 | Treating GRE tunnels as encrypted | Traffic lacks assumed confidentiality and authenticity | Use IPsec/TLS or verified private links per threat model |
| D05 | Skipping MTU and return-path testing | Flaky connections, packet loss, session resets | Test encapsulation, PMTU, firewall state, routing |
| D06 | Ambiguous prefix announcement authority | Routes flagged invalid or lose reachability | Formal ISP/provider workflows; audit RPKI/ROA/IRR |
| D07 | Slow on-demand activation | Origin collapses before filtering engages | Early alerts, crisp runbooks, clear activation SLAs |
| D08 | Overly broad per-IP rate limits | Blocks NAT, mobile, and partner APIs | Route/identity thresholds and false-positive reviews |
| D09 | Filtering only volumetric floods, ignoring L7 | Valid-looking requests still crush APIs/DBs | WAF, quotas, concurrency caps, backend protection |
| D10 | Defaulting to blackholes | Cuts off legitimate users completely | Senior approval, tight scope, TTLs, rollback |
| D11 | Missing PoP/tunnel redundancy | Single path fault becomes full regional outage | Rehearse failover and verify surviving capacity |
| D12 | Measuring dropped traffic instead of business outcomes | Claims "mitigation worked" while users fail | End-to-end SLOs, transaction success, p95/p99 |
| D13 | Unaudited route or policy changes | Obscures root causes and breaks rollbacks | Change tickets, owners, versions, timelines, rollbacks |
| D14 | Treating clean traffic as authorized | Data leaks and cross-tenant breaches | AuthN/AuthZ, segmentation, origin data protections |

### 13.1. Risk assessment framing

For every weakness, record **asset**, **exploitation/failure path**, **root cause**, **exposure**, **SLO and data impact**, **existing controls**, **test evidence**, **owner**, and **next action**. Never slap bare "high/low" labels based solely on technology names.

## 14. Case exercise: selecting a DDoS defense architecture

**Hypothetical scenario:** an e-commerce company runs a storefront and payment API. The site serves HTTPS, the API supports mobile apps and OAuth partners, and the origin sits in one cloud region. The origin link supports 5 Gbit/s, and testing caps a complex search endpoint at 2,000 requests/second. The company plans to deploy an Anycast edge with optional on-demand scrubbing for a separate TCP service.

During an event, operators observe:

| Metric | Observation | Questions to resolve |
|---|---|---|
| Ingress at protective edge | 35 Gbit/s | Which PoPs carry the load? Are PoP bandwidth/pps caps breached? |
| Clean traffic to origin | 3.5 Gbit/s | Do tunnels, return paths, and overhead fit comfortably? |
| HTTP requests to search | 4,000 requests/s | Should backend apply quotas, caching, or isolated queues? |
| Edge 429 rate | Climbing on certain NAT IPs | Are legitimate users or partners being blocked? |
| Mobile clients | Cannot solve JavaScript challenges | Which auth/quota mechanism fits instead? |
| Legacy origin | Still holds a public IP in secondary config | Is traffic bypassing the edge? |
| TLS/WAF | HTTPS terminates at the website edge | What data can be inspected, and who manages certificates? |

**Questions:**

1. Why does "global Anycast service" alone fail to prove the app survives 35 Gbit/s?
2. If scrubbing drops vast attack volume, why can `/search` still overload?
3. Which defensive layers fit the website, mobile API, separate TCP service, and origin?
4. What risks arise if on-demand diversion shifts routes mid-way through long-lived connections?
5. How do you prove mitigation **kept the service working**, not merely reduced traffic?

**Suggested solutions:**

- Check **per-PoP/peering load, bps and pps, scrubbing capacity, clean-traffic paths, failover, and SLOs**. BGP concentrates traffic rather than dividing it evenly geographically.
- 3.5 Gbit/s sitting under a 5 Gbit/s uplink **does not prove** the backend handles 4,000 requests/s; `/search` exceeds tested capacity. Apply caching/pagination, identity/route quotas, concurrency caps, and bounded autoscaling.
- Website HTTPS fits Anycast CDN/WAF with bot management; mobile/partner APIs need OAuth/mTLS, client/tenant quotas rather than forced CAPTCHAs; the separate TCP service needs network scrubbing with verified tunnels/return paths; origins must block bypass paths.
- Verify BGP route shifts, TCP/QUIC session state, MTU, NAT, asymmetric firewalls, and long-lived sockets via approved failover tests and rollbacks.
- Track transaction completions, p95/p99, 5xx/429s, false blocks, impacted user counts, drops, activation latency, and per-PoP health. Reporting only "X Gbit/s scrubbed" **is insufficient**.

## 15. Anycast and scrubbing deployment checklist

- [ ] Document assets, IPs/prefixes, domains, protocols, and criticality tiers per service.
- [ ] Separate DDoS risks across bandwidth, pps, session state, and L7 resources.
- [ ] Treat Anycast as routing distribution; never assume nearest-location or even load splits.
- [ ] Map every PoP/ISP bottleneck capacity and failover distribution behavior.
- [ ] Select always-on, on-demand, or hybrid with matching response SLAs and drills.
- [ ] Maintain clear prefix announcement authorizations and audit RPKI/ROA/IRR records.
- [ ] Test clean-traffic paths, proxies/tunnels, MTU, encryption, bidirectional routing, NAT, and stateful firewalls.
- [ ] Never mistake GRE for encryption; secure links appropriately per threat model.
- [ ] Close all unauthorized origin bypass paths across public IPs, IPv6, subdomains, and admin channels.
- [ ] Enforce firewalls, IAM/authentication, API/DB authorization, and tenant isolation on scrubbed traffic.
- [ ] Ensure rate limits/challenges do not break mobile apps, partner APIs, valid crawlers, or shared-NAT users.
- [ ] Plan capacity across tunnels, PoPs, firewalls, WAFs, load balancers, DNS, IdPs, and backends.
- [ ] Monitor per-PoP bps/pps/rps, filtered/allowed rates, tunnel health, p95/p99, and business transactions.
- [ ] Maintain NOC/SOC/ISP/provider runbooks, rule-change authority, rollbacks, and fail-open/closed policies.
- [ ] Rehearse diversion/failover safely inside approved scopes without generating unauthorized floods.
- [ ] Archive timelines, config diffs, false positives, and lessons learned to continuously harden architecture.

**Key takeaway:** **Anycast distributes network paths; scrubbing filters traffic; applications must still protect their own authorization and processing budgets.** Effective DDoS defense unites ample network capacity, well-placed filtering, authorized routing, reliable clean paths, segmentation and authentication, user-centric telemetry, and rehearsed response procedures.
