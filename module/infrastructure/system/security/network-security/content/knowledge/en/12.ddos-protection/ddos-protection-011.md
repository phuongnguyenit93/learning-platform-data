# DDoS runbook: preparation, response, mitigation, and service recovery

## 1. What is a DDoS runbook and when is it used?

A **DDoS runbook** is an operational guide specifying **who does what, based on which signals, in what order, and what must be verified** when systems show signs of a **Distributed Denial of Service (DDoS)** attack. The goal is not merely dropping abnormal packets, but **keeping legitimate services running**, protecting data, limiting user impact, avoiding self-inflicted outages from response actions, and verifying recovery with evidence.

DDoS occurs when multiple sources or distributed infrastructure emit traffic or requests exhausting **bandwidth, connection-state capacity, application capacity, or critical dependencies**. A sharp traffic surge is not automatically DDoS: marketing campaigns, product launches, authorized search bots, and internal retry bugs produce similar symptoms.

This runbook serves as a **vendor-neutral learning template** for **SECURITY_NETWORK_SECURITY** learners. It ties together **segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS protection, wireless networks, and cloud controls**, alongside traffic analysis, threat modeling, monitoring, and resilient network architecture.

**Safety rule:** Execute response actions strictly on authorized assets, services, and devices; disruptive actions such as blackholing, BGP route changes, broad blocks, endpoint shutdowns, or DNS edits require proper authority, impact checks, and clear rollback mechanisms.

### Learning outcomes

After this lesson, you should be able to:

1. Write a runbook spanning **prepare → detect → triage → activate → mitigate → verify → recover → postmortem**.
2. Distinguish link-saturation, L3/L4 resource exhaustion, and L7 resource exhaustion, and spot multi-vector incidents.
3. Select meaningful **SLIs/SLOs, baselines, symptoms, and thresholds**, avoiding mistaking normal surges for attacks.
4. Assign clear authority across **Incident Commander, Network/SRE, Security/SOC, App, CDN/ISP, and Comms**.
5. Build a DDoS control decision matrix and verify mitigations do not unduly harm legitimate users.
6. Plan drills, post-incident reviews, and long-term architectural hardening.

## 2. Distinguishing DDoS types to pick the right mitigation point

| Type / layer | Impacted resources | Common indicators | Appropriate mitigation points |
| --- | --- | --- | --- |
| **Volumetric (L3/L4)** | WAN bandwidth, uplinks, carrier capacity | Sharp bps/pps spikes, link saturation, pre-firewall packet loss | ISP, cloud DDoS provider, scrubbing/Anycast, upstream filtering |
| **Protocol/state exhaustion** | Connection tables, SYN backlog, session/NAT tables, appliance CPU | Abnormal SYN rates, connections, state allocations, timeouts | SYN protection, scoped rate/connection limits, upstream L4 defense, capacity |
| **Application-layer (L7)** | HTTP/API workers, DB pools, app CPU, caches, queues | Elevated RPS/RPM or modest volume with spiking p95/5xx/DB waits | CDN, WAF/bot management, API gateway, per-identity quotas, caching, circuit breakers |
| **DNS-targeted** | Authoritative DNS/resolvers, UDP/TCP bandwidth, DNS backends | DNS QPS jumps, timeouts, odd RCODE distributions, cache misses | Anycast authoritative DNS, tuned DNS rate limits, upstream protection |
| **Reflection/amplification** | Victim infrastructure receiving reflected traffic | Heavy UDP packets from third-party services; abnormal size/distribution | Source-network anti-spoofing (BCP 38), upstream scrubbing, conditional filtering |
| **Multi-vector** | Multiple layers concurrently | Both bps/pps and app load anomalous, shifting over time | Coordinated ISP/CDN/WAF/on-prem actions, multi-layer visibility |
| **Resource/cost exhaustion** | Cloud quotas, autoscaling limits, metered egress | Requests inflate autoscaling, billing, or egress without full outage | Budget alerts, quotas, bot/rate policies, origin shielding, resource guardrails |

**Note:** "L3/L4" and "L7" classify **impact points**, meaning traffic patterns rarely align neatly with one layer. Syntactically valid HTTP requests can drain DB pools without high bandwidth. Conversely, a saturated WAN link can starve firewalls, IDS sensors, and apps of traffic visibility altogether.

### 2.1. Quick symptom-based reasoning

- **Ingress WAN at 100% + high packet loss:** Prioritize **carrier/upstream filtering**, as firewalls behind a saturated pipe cannot reopen consumed bandwidth.
- **WAN clear, yet firewall session/NAT tables near full:** Inspect state-exhaustion defenses, timeout tuning, and network connection admission rules.
- **WAN healthy, yet HTTP 5xx/latency climbs and DB pools fill:** Inspect traffic by URL, identity, cache hit ratio, and request cost; prioritize **L7 controls** and backend dependency protection.
- **Only DNS is failing:** Separate authoritative DNS from recursive resolvers, inspect QPS, timeouts, and provider health before altering broad firewall policies.
- **Both real users and monitors fail:** Do not jump to DDoS; check app deployments, certs/TLS, DNS, routing, databases, and provider outages.

## 3. Roles, decision authority, and communication channels

A runbook lacking clear owners breaks down the moment emergency edits are needed.

| Role | Incident responsibilities | Decisions / artifacts |
| --- | --- | --- |
| **Incident Commander (IC)** | Leads response, sets severity, update cadence, priorities, and incident closure | Maintains timeline, approves phase transitions per policy |
| **SOC/Security Analyst** | Analyzes attack signals, threat intel, false positives; recommends mitigations | Triage report, sourced IOCs, confidence levels |
| **Network/Firewall Engineer** | Routing, ISP, firewalls/ACLs, VPNs, NAT, traffic paths, upstream escalation | Pre/post configs, routes, counters, rollback |
| **SRE/Platform/Cloud** | Infrastructure, load balancers, CDN/WAF, autoscaling, capacity, monitoring | SLIs, error budgets, dashboards, regional health |
| **Application/DB Owner** | APIs, caches, DBs, queues, business impact, fallback modes | Legitimate request rates, errors, dependency health |
| **ISP/CDN/DDoS Provider** | Filters/scrubs traffic per contract and authorized scope | Tickets, protection posture, activation times, impact |
| **Communications/Support** | Updates users, leadership, and partners | Verified facts, next scheduled update timestamp |
| **Scribe/Incident Recorder** | Logs timestamps, decisions, and test outcomes | Incident log for handoffs and postmortems |

In smaller teams one person may wear multiple hats, yet keep **proposer**, **executor**, and **verifier** separate for high-impact changes risking broad outages.

### 3.1. Pre-prepared response contact directory

Operational runbooks must maintain up-to-date references for: on-call staff, ISP/CDN emergency hotlines, provider account/ticket IDs, protected domains/IPs/prefixes, admin access paths, escalation trees, backup circuits, and out-of-band comms when primary chat fails.

**Never store API tokens, private keys, passwords, or personal phone numbers directly in shared training docs or broad runbooks.** Link strictly to authorized secrets vaults and contact systems.

## 4. Pre-incident risk analysis and service mapping

Maintain a **service card** for each service so the IC never has to reverse-engineer architecture mid-attack.

~~~yaml
# Documentation template, not executable configuration.
service_id: public-api
environment: production
business_owner: team-api
security_owner: soc
entrypoints:
  - api.example.org
dependencies:
  - authoritative-dns
  - edge-cdn-or-lb
  - api-gateway
  - application
  - database
  - external-authentication
critical_paths:
  - login
  - order-read
  - checkout
network_zones:
  - internet
  - edge
  - app
  - data
upstream_protection:
  - isp
  - ddos-provider
emergency_changes:
  allowed_by: approved-incident-policy
  rollback_owner: network-oncall
  change_record: required
~~~

`example.org` and the fields above are illustrative. Production records must link **IPs/prefixes, regional traffic, application tiers, origin backends, ingress/egress policies, and TLS termination points** under appropriate access controls.

### 4.1. Diagramming traffic paths and bottlenecks

~~~mermaid
flowchart LR
    U["Users / Internet"] --> ISP["ISP / Upstream"]
    ISP --> CDN["CDN / DDoS edge"]
    CDN --> FW["Firewall / Load balancer"]
    FW --> API["API / App"]
    API --> DB[("Database")]
    DNS["Authoritative DNS"] -. "Hostname resolution" .-> U
    CDN --> M["Edge telemetry"]
    FW --> N["Network telemetry"]
    API --> A["Application telemetry"]
~~~

Conceptual diagram: components may sit in different orders or be provider-managed. Know **bandwidth caps**, **where pre-bottleneck filtering exists**, **where TLS/session state terminates**, **direct CDN-bypass paths to origin**, and **critical dependencies users rely on to finish transactions**.

### 4.2. Defining user-meaningful SLIs/SLOs

Example for an API:

| SLI | Unit | Why it matters |
| --- | --- | --- |
| Request success on critical endpoints | % over defined window | Separates real business health from "device UP" status |
| Legitimate user HTTP 5xx / timeouts | % / count | Reveals impact even while other requests succeed |
| Latency p95/p99 | ms | Flags processing saturation before total failure |
| TCP/TLS handshake failures | % | Separates transport/link faults from app bugs |
| DNS availability + resolution latency | % / ms | Users cannot connect if name resolution fails |
| Origin errors / cache hit ratio | % | Shows whether the CDN is actually shielding the backend |
| Link utilization / bps / pps | % capacity, bps, pps | Separates bandwidth saturation from state exhaustion |
| Concurrent sessions / SYN backlog / CPU | count / % | Exposes firewall/LB pressure at moderate bandwidth |
| DB connection pool / queue depth | % / count | Spots DDoS exhausting downstream dependencies |

**Baselines** must segment by hour, day, region, endpoint type, business campaign, and release time. Site-wide averages easily hide an overloaded critical API.

## 5. Pre-incident preparation (PREPARE)

### 5.1. Mitigation capability catalog

Know **exactly what each platform can do** before DDoS strikes:

- **ISP / upstream scrubbing:** Absorbs massive traffic ahead of enterprise uplinks.
- **CDN, Anycast, DDoS provider:** Absorbs/disperses load, caches, filters bots, and runs partial L7 checks.
- **WAF/API gateway:** Filters by route, method, header, session, identity, and app constraints.
- **Firewalls/IPS:** Blocks L3/L4 flows when links still carry headroom; preserves safe policies post-failover.
- **Identity/token rate limiting:** Protects backends alongside product quotas and plans.
- **Application controls:** Caching, circuit breakers, queues, graceful degradation, timeout/retry budgets, priority lanes.
- **DNS provider:** Redundant Anycast authoritative DNS with DDoS resilience.
- **Observability:** Network flows, firewall logs, IDS/IPS, DNS, CDN/WAF, app metrics, synthetic checks, cloud audit logs.

Verify **contracted capacity, activation workflows, prerequisites (prefixes/RPKI/routes/credentials), disruption risks, and change policies**. Never wait until an outage to confirm whether a provider is authorized to protect your prefix.

### 5.2. Guardrails against self-inflicted outages

1. Require an **approver** and tight scope limits for every mitigation action.
2. Attach **automatic expirations (TTLs)** or review schedules to emergency rules.
3. Maintain **tightly scoped allowlists** for health checks, partners, and service-to-service paths when genuinely needed; never turn allowlists into blanket security bypasses.
4. Run **canary/synthetic probes** across diverse ISPs, regions, and user journeys.
5. Maintain **rollback** steps, before/after configs, and full audit trails.
6. Vet **geo, ASN, IP, User-Agent, or fingerprint** blocks for false positives harming real users.
7. Never disable TLS, API auth, certificate checks, or production segmentation to "shed load" without formal risk sign-off.

### 5.3. Out-of-band communication plans

If corporate DNS, SSO, VPN, or email goes down, responders need **backup channels** independent of failing infrastructure. Pre-verify provider portal access, emergency conference bridges, contact rosters, and status-page publishing workflows.

## 6. Detection and confirmation (DETECT)

**One high-traffic alert never proves DDoS.** Combine at least **user availability**, **infrastructure pressure**, and **traffic anomalies**.

### 6.1. Signal groups

| Group | Indicators | Questions to clarify |
| --- | --- | --- |
| **Availability** | Health check fails, HTTP 5xx/429, DNS timeouts, handshake errors | Which services are failing real users? |
| **Volume** | Bps, pps, RPS/QPS spikes, upstream drops | Where is bandwidth or processing saturating? |
| **Connections** | Shifted SYN/ACK ratios, half-open states, conntrack pressure | Is firewall/LB state exhausted, or is it a retry storm? |
| **Application** | Single URL/op hogging CPU/DB pools, rising cache misses | Are expensive calls or dependencies bottlenecked? |
| **Distribution** | Many sources/ASNs/regions, repetitive patterns | Real users, authorized crawlers, or anomalous sources? |
| **Security** | IDS/IPS/WAF events, bot scores, challenge pass rates | Strong technical signals or noisy weak indicators? |
| **Operations** | Deploys, campaigns, DNS edits, autoscale failures, provider outages | Could a non-attack fault explain this? |

**NAT/CDN note:** Many real users share one public IP; conversely, many source IPs can be proxies or botnets. Never classify strictly by IP count.

### 6.2. Sanity checks against misdiagnosis

Before firing broad mitigations, verify:

- Did any **deploy, route, firewall, DNS, cert, or backend capacity** change just before errors jumped?
- Is a **sale/event** driving genuine user growth?
- Are clients **retrying aggressively** on slow APIs or 429/503s—forming a self-inflicted **retry storm**?
- Does the provider edge see elevated traffic, or only the **origin**? Origin-only spikes point to CDN bypasses, cache misses, or routing shifts.
- Do independent vantage points reproduce the outage? One failing probe never proves a global DDoS.

### 6.3. Illustrative activation criteria

Thresholds below are **discussion examples**, not production rules:

~~~text
Suspicion criteria:
  - Traffic or resource usage > matched baseline across multiple windows;
  - Simultaneously availability degrades on at least one business flow; OR
  - Provider/IDS/Network confirms credible attack indicators.

Incident declaration criteria:
  - Confirmed user impact, clear resource exhaustion risk,
    or high-confidence threat signal;
  - On-call assesses and IC logs the declaration.

Never apply:
  - One static bps/rps cutoff across all endpoints, seasons, and regions.
~~~

## 7. Severity classification (SEVERITY) and command activation

Define severity by **business impact, urgency, blast radius, and outage risk**, not raw packet counts.

| Example level | Illustrative impact criteria | Actions |
| --- | --- | --- |
| **SEV-3 / Suspected** | Traffic anomalies without major service degradation | Open event, gather metrics, verify root cause, monitor closely |
| **SEV-2 / Degraded** | Critical endpoints see rising errors/latency; burning major headroom | Appoint IC, mobilize Network/SRE/SOC, notify stakeholders |
| **SEV-1 / Critical** | Core transactions broadly down, or upstream at/near saturation with cascading risk | Open war room, authorize formal escalations, engage providers |

**Example:** 5 Gbps saturates a 1 Gbps circuit while barely registering on a 100 Gbps backbone. Never tie universal severity levels to static traffic numbers.

### 7.1. Incident mobilization sequence

1. **On-call verifies** alerts, impact, and recency.
2. **IC assumes command**, opens incident ID/timeline, and sets service priorities and scope.
3. **Scribe logs** onset time, signal origins, recent changes, and current posture.
4. **Network/SRE/SOC** divide tracks: links/upstream; cloud/CDN/WAF; app/data; cross-verification.
5. **Comms** prepares internal briefs and external status updates once user impact is confirmed.
6. **Clean handoffs** during prolonged events; never leave major changes unowned.

## 8. First 15-minute runbook: triage and stabilization

Timings below are **coordination reference milestones**, not promises every DDoS resolves in 15 minutes.

| Milestone | Key question | Actions | Evidence to record |
| --- | --- | --- | --- |
| **0–5 min** | Are real users failing? | Check synthetic monitors/SLIs, open incident ID, scope services | Errors/latency, affected regions, timestamps |
| **5–10 min** | Is the bottleneck link, state, or app? | Compare WAN/CDN/LB/firewall/API/DB; check deploys and DNS | Bps/pps/rps, top endpoints, route/provider status |
| **10–15 min** | Which point blocks ahead of the bottleneck? | Propose scoped action or provider escalation; obtain IC approval per playbook | Plan, expected effect, risk, rollback |
| **Continuous** | Is mitigation hurting real users? | Watch health probes, allow/deny ratios, log each change | Synthetic pass rate, error rates, block metrics |

**Rule under pressure:** avoid changing multiple layers simultaneously whenever stepped measurement is possible. When parallel edits are unavoidable, log order, executor, and timestamps to attribute effects cleanly.

### 8.1. Initial evidence checklist

- UTC time, incident ID, owners, impacted services/regions/endpoints.
- **Ingress/egress bps, pps**, upstream drops, link utilization vs. real capacity.
- **HTTP rps, status codes, p95/p99 latency**, requests by endpoint/method.
- **TCP states / SYN backlog / conntrack / NAT capacity**, firewall/LB CPU.
- **DNS QPS, timeouts, resolver/authoritative health**, TLS handshake health.
- Traffic breakdown by ASN/region/source **where collection is authorized**, without equating IPs to verified identity.
- Status of **CDN/WAF/ISP protections**, routes, and health-check frequency.
- Deployment/configuration changes prior to onset.
- Real-user or core-transaction SLIs—these decide ultimate response success.

## 9. Mitigation decision tree

~~~mermaid
flowchart TD
    A["Confirmed availability incident"] --> B{"Link/uplink saturated?"}
    B -- "Yes" --> C["Engage ISP / scrubbing / upstream provider"]
    B -- "No" --> D{"Firewall/LB state table pressured?"}
    D -- "Yes" --> E["Scoped L4 protections and connection controls"]
    D -- "No" --> F{"App/DB/API resources exhausted?"}
    F -- "Yes" --> G["WAF / API quotas / CDN cache / app guardrails"]
    F -- "No" --> H["Check DNS, TLS, deploys, routing, dependencies"]
    C --> I["Canary + SLI + false-positive checks"]
    E --> I
    G --> I
    H --> I
    I --> J{"Impact reduced, real users recovered?"}
    J -- "No" --> K["Evaluate next layer and escalate"]
    J -- "Yes" --> L["Stabilize, monitor, prepare recovery"]
    K --> B
~~~

**Core rule:** enforce mitigations **ahead of the bottleneck**, or directly shielding it. If a 1 Gbps pipe takes a 10 Gbps flood, adding firewall drops **behind** the WAN link only offloads downstream gear without fixing uplink saturation.

## 10. Volumetric and L3/L4 DDoS controls

### 10.1. Coordinating ISPs, scrubbing, and Anycast

During upstream saturation, network teams contact **contracted ISPs/DDoS providers** to activate or verify mitigation. Depending on architecture, traffic diverts through **scrubbing** before clean traffic returns to origin.

**Evidence to verify:**

- Correct prefixes/IPs and services are **in scope**.
- Filtering is actively running **ahead of the bottleneck**.
- Clean-traffic return paths maintain **compatible route symmetry** without breaking business connections.
- Diversion impact checked for **IPsec VPNs, NAT, BGP policies, MTU, geolocation, and firewall rules**.
- Provider telemetry confirms dropped volume, forwarded volume, false positives, and health checks.

**Anycast** helps spread traffic across edges, yet never guarantees automatic absorption. Regional capacity, routing stability, and abuse controls remain decisive.

### 10.2. BGP FlowSpec, filtering, and RTBH: high-risk options

Some networks deploy **BGP Flow Specification (FlowSpec)** to distribute network-layer filter/rate-limit rules; **Remotely Triggered Black Hole (RTBH)** drops all traffic to a target range to shield the broader network.

**RTBH carries a severe availability tradeoff:** legitimate traffic to the blackholed target drops too. Use it solely for emergency containment under approved policies, with strict prefix scope, an owner, a TTL, and a withdrawal plan. Never propose blackholing an entire production subnet just because one API is under attack.

FlowSpec likewise requires strict governance over **trusted announcers, prefix scope, match criteria, activation authority, expiration, monitoring, and rollback**. Misconfigurations can disrupt wide swaths of legitimate traffic.

### 10.3. SYN / state exhaustion

When conntrack, SYN backlogs, or session tables bottleneck, **platform-supported, pre-tested** controls include:

- SYN cookies/SYN proxies or suitable TCP handshake shields.
- Connection limits per endpoint/zone/source accounting for shared CGNAT/proxies.
- Carefully tuned timeouts/state allocations that preserve valid long-lived sessions.
- Dropping malformed packets per network standards and active policy.
- Minimizing public surface—exposing only required protocols and ports.
- Adding headroom if budget and timelines allow.

**Never impose one rigid per-IP cap globally** when real users share NATs/CDNs. For long-lived connections (WebSockets, streaming, VPNs), aggressive timeouts or caps trigger widespread outages.

### 10.4. Reflection/amplification and anti-spoofing

Reflection/amplification relies on responders sending large replies to spoofed sources. Long-term defenses include:

- **Source address validation** per BCP 38/BCP 84 (filtering spoofed egress at originating networks).
- Eliminating unnecessary open UDP reflectors and locking down DNS/NTP services.
- Anycast authoritative DNS, tuned rate limits, and provider anti-abuse controls.
- **Upstream** coordination to scrub reflected traffic before victim links saturate.

**uRPF** aids anti-spoofing in certain designs, yet strict uRPF causes false drops under **asymmetric routing**; validate routing topologies and select the right mode.

## 11. HTTP/API and L7 dependency controls

### 11.1. Selecting the right limiting unit

L7 DDoS hinges not only on **requests/second**, but on **cost per request**:

- Uncached search endpoints consume far more CPU/DB than cached static reads.
- Low RPS can still spawn heavy DB queries, background jobs, or third-party calls.
- Syntactically valid requests exhaust backends whenever quotas, timeouts, circuit breakers, or auth are missing.

Track **RPS by route/method/identity**, cache hits, backend latency, DB connections, CPU time, and error rates—never just aggregate CDN hits.

### 11.2. Reference control sequence

1. **Caching and edge offload:** Cache public/eligible responses safely to shield origin; guard cache keys and personal data.
2. **Scoped rate limits:** Prefer **token/user/API-key/session + endpoint**, adding IP only where network context suits.
3. **WAF/bot mitigation:** Pattern, behavioral, reputation, and selective challenge rules where clients support them; check accessibility and API clients.
4. **Prioritize critical paths:** Protect login, checkout, or core endpoints per business priority; isolate secondary features from shared pools.
5. **Circuit breakers/bulkheads:** Stop cascading DB/queue/API collapse using concurrency caps and strict timeouts.
6. **Graceful degradation:** Shed heavy secondary features via approved feature flags to save core transactions.
7. **Guarded autoscaling:** Scale capacity safely without treating it as the sole defense; guard against **cost exhaustion** and downstream limits.

### 11.3. HTTP 429, Retry-After, and retry storms

When rate-limiting, servers return **HTTP 429 Too Many Requests** with retry guidance per API contracts. Clients must implement **exponential backoff with jitter, max retries, and idempotency** on writes to avoid amplifying load.

**429s do not prove DDoS**: they also reflect normal quota enforcement. Correlate 429 spikes with legitimate failure rates, backend saturation, and traffic anomalies. Never let a WAF auto-block partners solely because backends returned 429s.

### 11.4. Preventing origin bypass

If CDN/WAF filters at the edge while clients can still hit **public origin IPs directly**, traffic bypasses controls. Enforce:

- Origins accept traffic strictly via authorized edge paths/identities or private links.
- Verify **true connection origin**, never trusting raw client-supplied HTTP headers.
- Audit DNS, historical IPs, certificates, service discovery, secondary ports, and IPv6.
- Preserve health checks, admin paths, and failovers when locking down origin ingress.

**Never lock origins to stale static CDN IP lists without update automation**, as provider IP rotations will break production availability.

## 12. Service-specific runbooks: DNS, VPN, cloud, and network gear

### 12.1. When authoritative DNS is attacked

If domains fail to resolve, healthy backend apps go unreachable. Distinguish carefully:

| Component | Symptoms | What to inspect |
| --- | --- | --- |
| **Authoritative DNS** | External resolvers fail to resolve your domain | Anycast DNS, provider availability, authoritative QPS, timeouts, DNSSEC, delegation |
| **Recursive resolver** | Only specific client/network groups fail resolution | Resolver health, cache, upstream, rate limits, DoT/DoH policies |
| **App/LB** | DNS resolves cleanly while HTTPS fails | TLS, CDN, routing, firewalls, origin, application |
| **DNS configuration** | Wrong records, bad TTLs, NS/DS edits | Change audit, zone serials, policies, live records |

Mitigations include Anycast DNS providers, distributed authoritative nameservers, provider overload protections, and resolver hardening. **Never disable DNSSEC, wipe records, or alter delegation hastily mid-incident** without evaluating propagation delays, security impact, and authority.

### 12.2. When VPN endpoints or remote access saturate

If a VPN gateway sits behind a flooded WAN link, prioritize **uplink/ISP defense**; concentrator rules act too late. Monitor **new VPN setups, active sessions, auth overload, IKE/handshake errors, client reconnect storms, MFA/IdP capacity**, and backup paths.

Controls like initiation/source limits, multi-region VPN gateways, pre-endpoint DDoS shielding, client pacing, and quotas must preserve **strong authentication and least privilege**. Never disable MFA or expose management subnets broadly just to boost connection counts.

### 12.3. When cloud resources hit load or quota limits

Cloud autoscaling sustains availability up to **instance quotas, LB throughput, API limits, DB connections, and budgets**. Runbooks should track:

- Regional and resource quotas—can they scale or do they require provider tickets?
- Are LB/Anycast/CDN/DDoS services active across the exact accounts, regions, and endpoints?
- Do firewalls, security groups, or network policies bottleneck after scaling out?
- Are egress, WAF evaluation, or compute bills climbing dangerously?
- Are **cloud control-plane permissions** locked down and audited for every route/policy change?

Before failing traffic over to another region, verify **data residency, DNS, certificates, DB replication, service permissions, RTO/RPO**, and cross-region costs. Regional failover never cures DDoS if the backup region lacks live data or readiness.

### 12.4. When firewalls or IPS become the bottleneck

During DDoS, firewalls can saturate CPU, **session tables**, logging pipelines, or inspection engines. Never assume disabling IPS helps if the **upstream link is already full**. Pinpoint the true layer, separate **data plane** from **control plane**, and monitor rule hits alongside packet drops.

**Fail-open/fail-closed** behaviors must align with risk policy; never strip security controls protecting sensitive data without executive sign-off. During HA failovers, verify **route convergence, NAT state, VPN reconnects, and DENY rule enforcement**.

## 13. Mitigation selection and side-effect matrix

| Control | When most useful | Collateral risk to legitimate users | Pre/post checks |
| --- | --- | --- | --- |
| **Upstream scrubbing** | Link saturation, broad floods | Bad routing, MTU issues, false drops, higher latency | Clean bps, routes, multi-region synthetic probes |
| **Anycast/CDN** | Public sites/static assets, edge spread | Cache leaks, origin bypasses, edge outages | Cache hits, origin RPS, HTTPS/TLS health |
| **WAF URL/method rules** | Clear HTTP patterns with app scope | Blocking valid APIs/endpoints, false matches | Valid requests, WAF decisions, HTTP 4xx/5xx |
| **Challenges/bot defense** | Browser flows needing bot separation | Breaks APIs, accessibility, weak networks | Challenge pass rates, conversions, cohort drops |
| **Per-user/API-key quotas** | Authenticated APIs with clear identities | Heavy legitimate users throttled | Per-tenant SLIs, 429 rates, support tickets |
| **IP-based rate limits** | Limited sources with confirmed abuse | CGNAT, proxies, VPNs, shared CDNs | Source/ASN false positives, scope/TTL |
| **SYN protections/conn limits** | L4 state exhaustion with high new connections | Handshake issues, long-lived sockets, NATs | SYN backlog, app success, session drops |
| **DNS protection** | Authoritative/resolver QPS overload | Legitimate DNS timeouts, shared resolvers | Resolution latency, RCODEs, regional health |
| **Caching, bulkheads, circuit breakers** | L7 draining backend/DB | Stale data, degraded secondary features | Business SLIs, data correctness, backend load |
| **RTBH / blackhole** | Emergency isolation to save shared infra | **Drops all legitimate traffic to target** | Senior sign-off, target, scope, TTL, rollback |
| **Geo/ASN restrictions** | Only with strong signals and accepted risk | Blocks travelers, valid CDNs/proxies, partners | Business geography, allowlists, impact review |

**Every action requires:** *owner, rationale, exact scope, trigger criteria, timestamp, expected impact, verification metric, expiration, approval, and rollback*. Never equate "mitigation enabled" with success if real users remain locked out.

## 14. Monitoring during mitigation (MITIGATE & VERIFY)

### 14.1. Two mandatory questions after every change

**Q1 – Did unwanted traffic pressure drop?** For example, congestion ahead of the bottleneck eased, firewall state stabilized, origin requests fell, and DB pools recovered.

**Q2 – Are legitimate users faring better without false blocks?** Check synthetic checkout/login probes, multi-carrier/regional flows, error rates, API clients, and partner webhooks. **Lower total traffic proves nothing** if legitimate traffic was dropped alongside it.

### 14.2. Per-change decision log

~~~text
INCIDENT: INC-EXAMPLE-2026
UTC_TIME: 2026-01-10T10:30:00Z
SERVICE: public-api
OWNER: network-oncall / incident-commander
HYPOTHESIS: upstream link saturation is dominant
CHANGE: enable provider mitigation for approved service scope
EXPECTED: reduce WAN loss without denying legitimate checkout flows
RISKS: route changes, false-positive filtering, increased RTT
VALIDATION: edge bps/pps, origin requests, checkout synthetic success
ROLLBACK_TRIGGER: legitimate success rate falls or routing deviates
APPROVAL: recorded in authorized incident channel
EXPIRY_OR_REVIEW: defined by incident lead
RESULT: pending verification
~~~

This is a **logging template**, not an operational command. Timestamps and IDs are illustrative and represent no real incident.

### 14.3. Aligning timestamps and vantage points

ISP, CDN, firewall, DNS, and app logs vary in **time zones, ingestion lag, sampling, and request definitions**. Normalize to UTC and record timestamp semantics and window sizes. If overload drops telemetry, log explicit **data gaps** instead of assuming traffic vanished.

Seeing 100,000 RPS at the CDN edge while the origin logs 2,000 RPS may reflect caching or filtering—never assume the remaining 98,000 RPS were malicious. Inspect **cache hits, challenges, edge actions, and error distributions**.

## 15. Incident communications

Clear communication cuts noise for engineers and guides user behavior (e.g., discouraging frantic manual retries on uncertain transactions).

### 15.1. Internal update template

~~~text
INCIDENT ID: <id>
STATUS: Investigating / Mitigating / Monitoring / Resolved
SEVERITY: <IC-confirmed level>
UTC: <update timestamp>
IMPACT: <affected services, regions, user journeys>
EVIDENCE: <SLIs, telemetry sources; note unverified items>
MITIGATION: <approved actions currently active>
CURRENT RESULT: <measured impact; false positives if any>
RISKS: <residual constraints / dependent paths>
NEXT UPDATE: <scheduled cadence>
OWNER: <role and authorized contact channel>
~~~

### 15.2. External user notice template

> "We are investigating slow access or intermittent errors affecting [service] in [scope]. Our operations team is actively applying recovery measures and monitoring closely. We will share further updates once verified."

Until DDoS is confirmed, **never declare an attack**, data breach, or specific attribution publicly. Never expose confidential origin IPs, filter internals, bypass lists, or details that aid adversaries mid-incident.

### 15.3. Preventing conflicting actions

All upstream/CDN/firewall edits must flow through a **single shared decision log**. Never allow two teams to tweak DNS TTLs, BGP routes, WAF rulesets, and firewall filters simultaneously without sequencing, verification, and rollback plans. Across domains, the IC confirms **which actions keep traffic flowing and which risk disruption**.

## 16. Controlled recovery (RECOVER)

Once flood volume drops, **snapping off all mitigations at once** invites immediate rebound. Recovery demands explicit steps and criteria:

1. **Stabilize:** Verify critical-journey SLIs stay healthy over sustained windows, not one lucky probe.
2. **Clear residual backlogs:** Check DB queues/backlogs, connection pools, rate-limit states, caches, retries, and queued jobs.
3. **Classify mitigations:** Separate temporary emergency rules from permanent security improvements worth retaining post-review.
4. **Step down temporary changes gradually:** Withdraw broad blocks, tight limits, or route diversions in **approved sequence**, checking SLIs at every step.
5. **Validate legitimate users:** Test partner APIs, login, checkout, low-traffic regions, IPv6, DNS, and VPNs where relevant.
6. **Close temporary bypasses:** Ensure emergency exemptions for health checks, support, or partners leave no unintended access behind.
7. **Archive evidence:** Incident timelines, before/after configs, provider tickets, metrics, and decisions/exemptions.
8. **Handoff:** Transition from war room back to steady-state operations with clear owners and review dates.

### 16.1. Sample incident closure criteria

| Criterion | How to verify |
| --- | --- |
| Core business flows meet SLOs over defined observation window | Synthetic and application telemetry |
| WAN/CDN/firewall/origin headroom restored | Network/provider dashboards and capacity metrics |
| DNS/TLS/VPN and related endpoints operate cleanly | Probes and logs from appropriate vantage points |
| False blocks reduced to acceptable bounds | WAF/IPS false-positive reviews and business metrics |
| Emergency routes/rules have owners, expirations, or rollbacks | IaC diffs, change logs, provider tickets |
| Logging, backups, audits, and IAM remain policy-compliant | Post-response control checks |
| Rebound monitoring and postmortem scheduled | Incident handoff, on-call notes, action items |

**Resolved** does not require identifying the attacker. It means services recovered per criteria and remaining investigative/hardening tasks are tracked.

## 17. Post-incident review and architectural hardening

Postmortems must examine **events and systems**, avoiding blame without verified evidence.

### 17.1. Key questions to answer

- When did telemetry first show anomalies, and when did **real-user impact begin**?
- Did congestion strike **uplinks, firewall state, DNS, origins, DBs, or dependencies**—and how many layers overlapped?
- What were **detection delay, escalation delay, mitigation activation delay, and application recovery time**?
- Why was legitimate traffic affected—did false positives or challenge failures occur?
- How did upstream/CDN providers perform? Were contracts and activation rights fit for purpose?
- Were there **origin bypasses**, asymmetric routes, unprotected subnets, cloud quota walls, or single points of failure?
- Do any emergency rules, IAM privileges, or temporary bypasses remain active?
- Which steps, permissions, tools, owners, or dashboards were missing from the runbook?

### 17.2. Improvement metrics to track

| Metric | Definition | Purpose |
| --- | --- | --- |
| **Time to detect** | From chosen impact/signal onset to valid detection | Shrink detection lag |
| **Time to engage** | From detection to IC/provider engagement | Validate escalation and permissions |
| **Time to mitigate** | From decision to measurable impact reduction | Gauge technical response effectiveness |
| **Time to recover** | From incident onset to stable user-journey recovery | Measure end-to-end outcome |
| **False positive impact** | Legitimate users/transactions falsely blocked | Prevent "defense becoming the outage" |
| **Repeat attack resilience** | Performance when similar patterns recur in drills | Verify lessons translated into capability |

Lock down **timestamp definitions upfront**; comparing MTTR across incidents using inconsistent start definitions is meaningless.

### 17.3. Improvement backlog

Minimum action-item tracking table:

| Issue | Action | Owner | Verification method |
| --- | --- | --- | --- |
| ISP link congested ahead of firewall | Contract and test upstream protection / redundant circuits | Network | Provider-approved drill, synthetic checks |
| Public origin bypassing CDN | Restrict origin ingress to authorized edge paths/identities | Platform | Unauthorized bypass reachability test fails |
| Search API exhausting DB pool | Per-route/user quotas, caching, bulkheads | Application | Controlled lab load test and SLIs |
| Traffic invisible after path failover | Add flow/sensor coverage across both HA legs | SOC/Network | Verify coverage post-failover |
| Emergency rules lack expiration | Policy-as-code, mandatory tickets, TTL/reviews | Security | Post-drill and post-incident audits |
| Unreachable ISP on-call | Audit contracts and rehearse escalation path | IC/Procurement | Provider acknowledgment during drill |

## 18. Offline practice: classifying signals and suspicion levels

The Python script below uses **simulated data** solely to illustrate multi-signal correlation. It **sends zero traffic**, performs no scanning, alters no policies, and triggers no mitigations. Its rules emit **`needs_triage`**, never declaring a confirmed attack.

~~~python
from dataclasses import dataclass


@dataclass(frozen=True)
class TrafficWindow:
    name: str
    observed_mbps: float
    baseline_mbps: float
    link_capacity_mbps: float
    error_rate: float
    baseline_error_rate: float
    app_latency_p95_ms: float
    baseline_latency_p95_ms: float
    deploy_in_window: bool


def triage(window: TrafficWindow) -> dict:
    """Classify signals for investigation; NEVER decides to block traffic."""
    if window.baseline_mbps <= 0 or window.link_capacity_mbps <= 0:
        raise ValueError("Baseline and capacity must be positive")
    if not 0 <= window.error_rate <= 1:
        raise ValueError("Error rate must be between 0 and 1")

    traffic_ratio = window.observed_mbps / window.baseline_mbps
    link_utilization = window.observed_mbps / window.link_capacity_mbps
    errors_increased = window.error_rate > max(
        0.05, window.baseline_error_rate + 0.03
    )
    latency_increased = (
        window.app_latency_p95_ms
        > 2 * window.baseline_latency_p95_ms
    )
    infrastructure_pressure = link_utilization >= 0.85
    user_impact = errors_increased or latency_increased

    return {
        "name": window.name,
        "needs_triage": user_impact and (
            traffic_ratio >= 3 or infrastructure_pressure
        ),
        "potential_link_pressure": infrastructure_pressure,
        "user_impact": user_impact,
        "deployment_is_alternative_explanation": window.deploy_in_window,
    }


windows = [
    TrafficWindow("normal", 100, 100, 1000, 0.001, 0.001,
                  80, 80, False),
    TrafficWindow("campaign", 500, 100, 1000, 0.002, 0.001,
                  90, 80, False),
    TrafficWindow("suspected_saturation", 920, 100, 1000,
                  0.15, 0.001, 450, 80, False),
    TrafficWindow("deploy_related", 120, 100, 1000,
                  0.20, 0.001, 400, 80, True),
]

for item in windows:
    result = triage(item)
    print(
        result["name"],
        "needs_triage=", result["needs_triage"],
        "user_impact=", result["user_impact"],
        "link_pressure=", result["potential_link_pressure"],
    )
~~~

Expected output:

~~~text
normal needs_triage= False user_impact= False link_pressure= False
campaign needs_triage= False user_impact= False link_pressure= False
suspected_saturation needs_triage= True user_impact= True link_pressure= True
deploy_related needs_triage= False user_impact= True link_pressure= False
~~~

**How to read this:** "campaign" shows a 5x traffic jump with zero user impact—insufficient to declare an incident. "suspected_saturation" warrants triage due to combined link load and errors. "deploy_related" shows user impact without link surges—pointing toward **inspecting deployments, apps, and dependencies** rather than blindly engaging DDoS filters.

**Strict caveat:** Thresholds like **3x baseline, 85% link, 5% error, and 2x latency** exist **solely to teach multi-signal correlation**, not as production recommendations. Low-bandwidth L7 DDoS slips past this logic, while mitigated volumetric DDoS may show zero impact thanks to upstream scrubbing. Without ground truth, sample data cannot measure production precision/recall.

### Extension exercises

1. Add **API request rate, DB pool usage, and CDN blocked/request ratio** to catch L7 DDoS when Mbps stays flat.
2. Add a window with **upstream mitigation active**, low origin traffic, yet massive provider-side volume; explain why origin-only detectors miss it.
3. Vary baselines by hour/day and add a **`region`** field; analyze the risks of one global threshold.
4. Write a function emitting only a **triage ticket** with metrics and rationale, strictly never invoking blocking APIs.
5. Define **false positive / false negative** test cases once labeled test datasets exist.

## 19. Tabletop exercises and non-disruptive testing

DDoS drills **never require generating live attack floods**. Almost every workflow step can be verified via **tabletop exercises**, simulated logs, configuration audits, authorized synthetic probes, and **lawful, bounded** load tests in suitable environments.

### 19.1. Tabletop scenario A – Web/API bottleneck

**Context:** Monitoring flags rising p95 and HTTP 5xx; CDN shows climbing RPS and origin DB pools are full, while WAN links remain lightly loaded.

**Questions for responders:**

1. Who verifies impact, appoints the IC, and contacts the application owner?
2. Which metrics prove L7 overload rather than volumetric saturation?
3. In what order do you apply caching, API quotas, bulkheads, and circuit breakers?
4. How do you check for false positives affecting real shoppers and partners?
5. What criteria trigger rolling back a WAF rule if legitimate conversions drop?

### 19.2. Tabletop scenario B – Saturated WAN link

**Context:** The ISP reports massive bps exceeding the uplink, while behind-the-link firewalls/IPS see modest traffic due to upstream drops.

**Questions:** Who holds authority to call provider scrubbing? Which prefixes are authorized? How will routing, MTU, VPNs, and service health be verified? When must RTBH be strictly avoided because it blacks out the very service you aim to protect?

### 19.3. Tabletop scenario C – False positive from emergency limits

**Context:** Per-IP rate limiting triggers widespread 429s for partners sharing one NAT IP.

**Questions:** Can limits key on tenant/API key, route, or session instead? Were thresholds calibrated? How do you roll back **that specific rule** while keeping other defenses intact and explaining impact in status updates?

### 19.4. Comprehensive validation matrix

| Test ID | Safe test scenario | Expected outcome |
| --- | --- | --- |
| DD-01 | Traffic alert fires while synthetic health stays green | Do not auto-declare DDoS; open evidence-based triage |
| DD-02 | User errors jump post-deploy with normal WAN | Investigate release/app faults before broad filtering |
| DD-03 | ISP reports upstream saturation | Escalate cleanly to provider and retrieve scope/ticket |
| DD-04 | CDN drops heavy requests while origin SLIs stay healthy | Measure legitimate success too, not just block counts |
| DD-05 | New WAF rule runs in log-only mode on test data | Zero disruption to valid transactions |
| DD-06 | Partner APIs share one NAT IP | Quota policy avoids broad per-IP blocks |
| DD-07 | Authorized reachability probe tests origin bypass | Direct path fails to bypass CDN/origin access controls |
| DD-08 | DNS provider degrades | Telemetry separates authoritative, resolver, and app |
| DD-09 | VPN gateway saturates while MFA stays healthy | Apply upstream/capacity fixes without disabling MFA |
| DD-10 | Firewall cluster fails over in lab | Telemetry and DENY rules remain intact |
| DD-11 | Provider diversion shifts routes in lab/staging | Return path, NAT, MTU, and legitimate health verified |
| DD-12 | New filter triggers false positives | Authorized rollback executes, logs, and restores service |
| DD-13 | Simulated flood subsides in replay | Ordered mitigation step-down after stability window |
| DD-14 | Internal SSO/email fails in tabletop | Team uses out-of-band comms and provider portals |
| DD-15 | Cloud costs/quotas climb rapidly | Cost guardrails and accountable owner intervene |
| DD-16 | Post-drill wrap-up | Timeline, owners, SLIs, improvements, and retest date recorded |

Every test touching real systems requires **scope, authorization, load limits, and live monitors**. Never run unapproved flood tests across the Internet or external services.

## 20. Case study: traffic dropped yet customers still cannot check out

**Synthetic scenario:** An e-commerce site uses CDN/WAF ahead of its origin. When traffic surges abruptly, operators apply a site-wide **100 requests/minute per IP** limit. WAF dashboards celebrate plummeting origin requests, yet checkout completions drop too.

### 20.1. Root-cause analysis

| Observation | Likely inference | What to verify |
| --- | --- | --- |
| Origin RPS dropped 70% | Origin load decreased | How many legitimate requests got blocked or 429'd? |
| Checkout conversion fell | Real-user experience degraded | Error rates by API, tenant/region, and NAT networks |
| Certain IPs emit high request counts | Concentrated IP traffic | Are IPs CGNATs, ISP proxies, partners, or automated abuse? |
| WAF block rate rose | Rules are firing | Are rules hitting true abuse or overly broad patterns? |
| DB load fell yet 5xxs stayed high | Bottleneck lingers elsewhere | Retry storms, caching, dependencies, app health |

### 20.2. Runbook remediation path

1. IC confirms **business outcomes are degraded**, refusing to declare success off raw RPS drops.
2. SOC/SRE inspects **per-endpoint** metrics, request types, tokens/tenants, challenges, and success ratios.
3. Replace the blanket site-wide per-IP cap with **per-identity and per-endpoint quotas** or approved targeted rules while keeping L7 visibility.
4. Enable **caching** on low-churn content to offload the DB without caching sensitive user data.
5. Verify real-user cohorts including NAT-hosted partners, mobile users, and checkout flows.
6. Monitor canary/rollback behavior and log updated scope and expiration times.

### 20.3. Target outcome

**Success** is measured by **restored checkout conversions**, healthy backend headroom, and bounded unwanted load—not merely "how many IPs got blocked."

## 21. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Any unusual traffic spike is DDoS." | Could be campaigns, valid crawlers, releases, or retry storms; require multi-source evidence. |
| "Adding firewall deny rules stops all floods." | When uplinks saturate ahead of the firewall, shed load upstream. |
| "DDoS always means huge bandwidth." | L7 floods exhaust DB/CPU at modest RPS/bps. |
| "Using a CDN guarantees full origin safety." | Origins may be bypassed directly or overloaded by syntactically valid expensive requests. |
| "Autoscaling is always the best defense." | Quotas, budgets, DB bottlenecks, and cost exhaustion constrain scaling. |
| "More blocked traffic means better mitigation." | Measure impact on **legitimate users and core transactions**. |
| "Blocking one IP only affects one user." | CGNATs, proxies, and CDNs multiplex many users per IP. |
| "Geo-blocking never hurts business." | Legitimate users and partners travel or route through VPNs/proxies globally. |
| "RTBH keeps the attacked service running normally." | Blackholing usually drops legitimate traffic to the target too; use with care. |
| "A high-volume IP/ASN is a confirmed attacker." | Account for spoofing, NATs, valid bots, and carrier data; IP ≠ identity. |
| "Once bps drops, the incident is over." | Verify SLI recovery, DNS/TLS/APIs, low false positives, and emergency-rule cleanup. |
| "A DDoS runbook is just firewall CLI commands." | Requires ISP, app, cloud, security, comms, governance, and rollback coordination. |
| "Fail-open IPS always preserves uptime." | Risks bypassing security checks; weigh per zone and risk appetite. |
| "DDoS protection replaces API auth and segmentation." | DDoS controls guard availability; auth, authz, and segmentation guard confidentiality and integrity. |

## 22. One-page drill runbook template

~~~text
INCIDENT TITLE: DDoS / Availability Degradation
INCIDENT ID: ___________________________
UTC START: _____________________________
IC / SCRIBE: ___________________________
ON-CALL: Network ____ SOC ____ SRE ____ App ____
PROVIDER CONTACT/TICKET: _______________

SERVICE/REGION/CRITICAL USER JOURNEY:
  ______________________________________

1. VERIFY
  [ ] Impact verified from independent user/application signals
  [ ] DNS/TLS/deploy/routing/maintenance checked as alternatives
  [ ] Business SLI and baseline recorded

2. CLASSIFY
  [ ] Upstream bandwidth / pps
  [ ] Firewall/LB connection or state exhaustion
  [ ] HTTP/API/DB resource pressure
  [ ] DNS/VPN/cloud quota or other dependency
  [ ] Severity and confidence recorded

3. MITIGATE
  [ ] Approved owner and change/rollback record
  [ ] Control placed before the actual bottleneck
  [ ] Scope constrained; no unnecessary production bypass
  [ ] ISP/CDN/WAF/Firewall/App owner informed

4. VERIFY
  [ ] Legitimate user transactions restored
  [ ] False positive/blocked customers measured
  [ ] Network/edge/origin/DB resource pressure reduced
  [ ] Deny/authentication/security controls remain effective

5. RECOVER
  [ ] SLI stable for required observation window
  [ ] Temporary rules/routes reviewed or rolled back
  [ ] Monitoring owner assigned
  [ ] Incident timeline and provider tickets archived
  [ ] Postmortem and improvement tasks scheduled

NEXT UPDATE UTC: ________   OWNER: ________
~~~

**Note:** This is a **mental checklist for drills**, not a substitute for your organization's approved incident procedures. Whenever conflicts arise, follow **local authorization, policies, and live provider guidance**.

## 23. Self-check questions

1. **Why can't a firewall behind a saturated uplink solve volumetric DDoS on its own?** Packets already filled the wire ahead of the firewall; upstream mitigation is needed.
2. **How does L7 DDoS differ from bandwidth floods?** It exhausts application or DB resources without needing high bps or pps.
3. **Does a 5x RPS jump with unchanged latency and errors prove DDoS?** No. Check context, threat signals, and real impact.
4. **What is the IC responsible for?** Coordinating severity, staffing, authorized decisions, update cadence, and closure criteria.
5. **Why avoid blocking all requests from an IP behind NAT?** One IP can represent many legitimate users or partners.
6. **What caution applies to RTBH?** It can drop all legitimate traffic to the target; requires approval, strict scope, TTL, and rollback.
7. **Why doesn't CDN mitigation always shield the origin?** Origins may be reachable directly via bypasses or overloaded by syntactically valid expensive calls.
8. **How do you separate a DNS outage from an API outage?** Test authoritative/recursive resolution from multiple vantage points, then test TLS/API/backends.
9. **Which metrics prove final mitigation effectiveness?** Legitimate transaction success, latency, errors, and false-positive impact alongside infrastructure health.
10. **Why not shut off all mitigations immediately once traffic subsides?** Attacks often rebound; watch stability and step down rules gradually.
11. **Which changes require updating the DDoS runbook?** WAN/CDN/ISP architecture, services/dependencies, routes, IPs, cloud accounts, TLS termination, authorization workflows, or postmortem findings.
12. **What roles do segmentation, IDS/IPS, firewalls, and VPNs play in the runbook?** They constrain access paths, emit signals, or apply scoped mitigations; none replaces upstream DDoS absorption or application resilience alone.

### End-of-chapter capstone exercise

An organization runs a production API, a CDN-fronted website, an IPsec employee VPN, and third-party authoritative DNS. Simultaneously, API p95 spikes, firewall session tables near capacity, DNS QPS climbs, and mobile users report HTTP 429s—while a marketing campaign is live.

Prepare:

1. **Incident brief** listing competing hypotheses alongside DDoS, confidence levels, and missing telemetry.
2. **Data-flow diagram** across ISP/CDN/firewall/API/DB/DNS/VPN marking bottlenecks and failure domains.
3. **Action table** separating upstream L3/L4, firewall state, L7 quotas, and DNS controls with owners, risks, and rollbacks.
4. **At least eight verification checks** covering legitimate mobile/NAT users, partner APIs, DNS resolution, VPN auth, and payment transactions.
5. **Communications and recovery plan**, including criteria to retire temporary rate limits and evidence required to declare resolved.

**Conclusion:** A strong DDoS runbook unites **threat models, network capacity, app telemetry, decision authority, upstream/L3/L4/L7 controls, communications, and verification** into a drillable workflow. The ultimate goal is never dropping packets at all costs, but **sustaining and restoring legitimate transactions with security boundaries intact**, strengthening the system after every event.
