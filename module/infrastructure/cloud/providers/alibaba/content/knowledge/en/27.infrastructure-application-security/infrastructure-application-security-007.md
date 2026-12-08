# Anti-DDoS and Attack Response Preparation

> **Chapter:** Infrastructure and Application Protection  
> **Module:** CLOUD_PROVIDERS_ALIBABA  
> **Learning Context:** Designing, deploying, and operating applications on Alibaba Cloud with VPC, ECS, ALB/SLB, OSS, RDS, containers, networking, and monitoring services; prioritizing security, scalability, and cost control.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Identify differences among network-layer, transport-layer, and application-layer DDoS; distinguish attacks from legitimate traffic growth or operational bugs.
2. Explain **traffic scrubbing**, **blackhole filtering**, and the limits of DDoS mitigation controls.
3. Compare Alibaba Cloud **Anti-DDoS Basic**, **Anti-DDoS Native**, and **Anti-DDoS Proxy**, and identify the complementary roles of **WAF**, **CloudMonitor**, and **SLS**.
4. Design public application access paths that protect origin servers from direct access bypassing the scrubbing layer.
5. Build anomaly detection metrics, alerts, incident severity tiers, responsibilities, and pre-, mid-, and post-attack response procedures.
6. Run a **tabletop exercise** and verify defense configurations without generating real attack traffic.

**Running scenario:** An online store runs Spring Boot on ECS or ACK behind an Application Load Balancer (ALB). Its database runs on ApsaraDB RDS and product images reside in OSS. The site runs promotional sales and requires continuous availability. During peak hours, latency spikes and some customers fail to load pages; operations must determine whether it is a DDoS attack, legitimate flash-crowd traffic, or an application bug, then mitigate without causing further outage.

## 2. How Does DDoS Impact Systems?

**Distributed Denial of Service (DDoS)** is an attempt to degrade or exhaust service availability by generating abnormal traffic or requests from many sources. Targets can be **public bandwidth**, **packet/connection processing capacity**, or **application request-handling capacity**.

### 2.1. Common Attack Layers

| Category | Resources Vulnerable to Exhaustion | Observable Signals | Defense Direction |
| --- | --- | --- | --- |
| **Volumetric / L3** | Network links, ingress bandwidth capacity | Sharp rise in inbound bps; packet loss, timeouts | Provider-side DDoS scrubbing, protective network capacity |
| **Transport / L4** | TCP handshakes, connection tables, packet forwarding | Spikes in pps, connection counts, resets/timeouts | Network/transport Anti-DDoS; proper service configuration |
| **HTTP(S) flood / L7 (CC)** | Thread pools, app CPU, DB pools, expensive APIs | Rising RPS, p95/p99 latency, and HTTP 5xx; sometimes modest bps | Anti-DDoS Proxy for CC, WAF, rate limiting, endpoint protection |
| **Business abuse** | Login, search, checkout, OTP | Single endpoint hammered, high failures or costly operations | Auth, app quotas, anti-automation, context-aware WAF/rate limits |

These layers often combine within a single incident. Alibaba Cloud frequently uses **CC attack** for high-volume HTTP(S) floods exhausting application resources. Not every CPU spike or traffic surge is a DDoS attack.

### 2.2. How Do DDoS, Flash Crowds, and Deployment Bugs Differ?

- **Legitimate flash crowd:** sales campaigns or broadcasts bring real users. Most requests are valid and convert into purchases.
- **DDoS:** traffic profiles, source distributions, success rates, or DDoS-service telemetry indicate resource-exhaustion behavior.
- **Application bug:** after a release, a slow DB query or memory leak raises error rates even at constant traffic.
- **Network/path outage:** DNS, TLS certificates, upstreams, or routing issues block customers while the origin remains healthy.

Metrics **bps (bits/sec)**, **pps (packets/sec)**, and **rps/qps (requests/queries/sec)** are not equivalent. An L7 attack may consume low bps while firing many costly backend queries. A massive network-layer flood may prevent requests from ever reaching the app, causing **application logs to drop below normal**.

## 3. Anti-DDoS Layers on Alibaba Cloud

Alibaba Cloud offers three service tiers to distinguish when designing protection:

| Product | How Traffic Enters Protection | Primary Focus | Best Suited When |
| --- | --- | --- | --- |
| **Anti-DDoS Basic** | Automatically applied to eligible cloud resources with supported public IPs | Basic network/transport DDoS; scrubs traffic within baseline limits | Test apps or services tolerant of bounded disruption |
| **Anti-DDoS Native** (older docs may call it Anti-DDoS Origin) | Directly binds eligible public IP assets to protection packages, generally without changing app IPs | Boosts direct L3/L4 DDoS mitigation on Alibaba Cloud resources | Need to keep existing architecture/IPs while raising network mitigation capacity |
| **Anti-DDoS Proxy** (formerly Anti-DDoS Pro/Premium) | Routes traffic through scrubbing proxy centers; sites usually point DNS to a provided CNAME | Deep L3/L4 and HTTP(S) CC/L7 defense; can mask origin server IPs | Critical sites/APIs facing large or multi-layer attack risk |

**Anti-DDoS Basic**, per documentation updated October 2026, provides free **500 Mbit/s to 5 Gbit/s** protection for certain supported services. Exact thresholds depend on region, resource type, and instance specs; **it is not a flat 5 Gbit/s guarantee for every EIP or ECS**. It is enabled by default for eligible assets without separate purchase. Basic **does not provide deep L7/CC HTTP flood mitigation**.

**Anti-DDoS Native** raises mitigation capacity directly on eligible public IPs without shifting all DNS onto proxies. Confirm actual limits, supported regions, asset types, editions, and pricing at purchase time.

**Anti-DDoS Proxy** places a scrubbing proxy layer in front of the origin. For websites, it provides a **CNAME** to divert traffic through the scrubbing network; protocol, domain, port, TLS, and **back-to-origin** settings must match the app. It hides the origin IP **only if no public access path bypasses the proxy**.

### 3.1. Complementary Services That Do Not Replace Anti-DDoS

- **Web Application Firewall (WAF):** mitigates HTTP(S) threats, app rules, request controls, and certain L7 attacks. WAF is not built to absorb massive volumetric bandwidth floods.
- **ALB/SLB:** distributes traffic across backends, runs health checks, and improves availability; does not replace dedicated DDoS scrubbing.
- **ECS Security Groups and VPC ACLs:** restrict allowed sources/ports to protect origins and internal flows; host/VPC filters cannot rescue an Internet link already saturated before packets arrive.
- **CloudMonitor:** tracks CPU, connections, traffic, latency, and resource alarms.
- **Simple Log Service (SLS):** centralizes access logs, WAF logs, ALB logs, and app logs to inspect request patterns.
- **ARMS / Synthetic Monitoring:** measures end-user experience and external availability to determine whether the service is truly impaired.

**Select controls based on assets and risk**, not solely on advertised Gbps numbers.

## 4. Traffic Scrubbing and Blackhole Filtering

### 4.1. Traffic Scrubbing

When anomalous traffic reaches the protection trigger, the system **classifies and drops attack traffic**, forwarding legitimate traffic to the service.

~~~mermaid
flowchart LR
    A["Internet: legitimate and attack traffic"] --> B["Detection / scrubbing layer"]
    B --> C["Traffic assessed as legitimate"]
    C --> D["EIP / ALB / origin"]
    B --> E["Dropped packets"]
    D --> F["ECS / ACK / application"]
~~~

In Anti-DDoS Basic, scrubbing triggers may rely on **bps/pps** thresholds and anomaly detection. **Scrubbing threshold** (when filtering activates) differs from **blackhole threshold** (when all inbound traffic to the IP is dropped). Lowering the scrubbing threshold does not raise maximum mitigation capacity.

### 4.2. Blackhole Filtering

When an attack exceeds the asset's protection capacity, Alibaba Cloud may **blackhole** the public IP: dropping **all inbound Internet traffic to that IP**, including legitimate requests, to protect network stability. A website can become unreachable even though ECS instances inside remain healthy and running.

Key points:

1. This is an **emergency network-layer safeguard**, not high ECS CPU.
2. Duration, release conditions, and early-unblock eligibility depend on the **product/plan**. With **free Basic protection alone**, Alibaba Cloud documentation states blackholes cannot be manually lifted early; the system releases them automatically per policy.
3. During an outage, check **scrubbing/blackhole status in the Traffic Security console** for the exact resource and region. Never guess based on ping.
4. Never attempt to evade blackhole policies by repeatedly swapping/detaching EIPs, rotating IPs, maintaining IP pools, or routing traffic through services not designed as DDoS scrubbing layers.

If current protection is repeatedly overwhelmed, **upgrade your defense architecture before the next attack** (e.g., an appropriate Native/Proxy plan) instead of hoping scaling ECS absorbs floods.

## 5. Designing a Website Protection Architecture

An illustrative multi-layer protection path for an e-commerce site:

~~~mermaid
flowchart TB
    U["Internet users"] --> DNS["DNS: shop.example.com"]
    DNS --> P["Anti-DDoS Proxy: L3/L4 and CC scrubbing"]
    P --> W["WAF: HTTP(S) rules, if deployed"]
    W --> L["Public ALB / origin entry point"]
    L --> E1["ECS / ACK app A"]
    L --> E2["ECS / ACK app B"]
    E1 --> R["RDS in private network"]
    E2 --> R
    E1 --> O["OSS via proper permissions and endpoints"]
    E2 --> O
    P --> M["Traffic Security: attack events and metrics"]
    L --> C["CloudMonitor + logs + APM"]
    E1 --> C
    E2 --> C
~~~

This is a **conceptual diagram**. WAF/CDN placement and Proxy–WAF–ALB integration depend on supported integration modes, regions, protocols, and onboarding order; do not treat the arrows as a fixed recipe for every combination.

### 5.1. Protecting the Origin Server IP

If you deploy a proxy while the origin still accepts direct Internet traffic from anywhere, attackers can bypass scrubbing by hitting the **origin IP**. Therefore:

- Inventory which public IPs truly serve as **origin** (ALB/SLB/EIP/ECS) and which domains are in scope.
- Retrieve the exact **back-to-origin CIDR blocks** from your Anti-DDoS Proxy instance in the console.
- Allow those CIDR ranges on required back-to-origin ports in **Security Groups, ALB ACLs, firewalls**, or equivalent layers.
- Once proxy routing is verified, block direct access from unlisted sources. Preserve admin paths via VPN/bastion and authorized health checks.
- Verify the origin IP is not leaked via stale DNS records, unprotected subdomains, debug info pages, or secondary endpoints.

**Important:** mistakenly blocking back-to-origin IPs causes HTTP 502/504 errors immediately after DNS cutover. Conversely, adding proxy IPs to an allowlist while still permitting all other IPs does not prevent bypasses.

### 5.2. Other Flows Requiring Evaluation

- **Mobile app APIs:** identify all hostnames, ports, and protocols; do not protect only the homepage.
- **Login and checkout:** note resource-heavy endpoints; authentication services or CAPTCHAs may face amplified load.
- **OSS:** enforce proper access policies and consider CDN/ESA for static assets when appropriate; never rely on OSS/CDN as a substitute for protecting origins against volumetric floods.
- **RDS:** keep inside private networks allowing only required app sources; databases should not have unnecessary public exposure.
- **ACK ingress:** for containers, inspect how Ingresses/Services expose SLB/ALB and all associated public IPs.

## 6. Choosing Solutions by Real-World Scenario

| Scenario | Starting Choice | What to Verify |
| --- | --- | --- |
| Internal/test site, single ECS public IP | Default Anti-DDoS Basic plus port minimization | Whether Basic supports the IP, spec/region thresholds, and acceptable downtime |
| API on ALB needing to keep existing DNS/IP | Evaluate Anti-DDoS Native for public assets | Plan capacity, supported assets, fees, and blackhole threshold |
| Site facing L3/L4 floods plus HTTP(S) CC | Anti-DDoS Proxy paired with WAF/rate limits | Protocol/CC coverage, clean bandwidth fees, region, DNS, and origin hardening |
| Multiple services across many public IPs | Asset inventory and Native/Proxy shared-package options | IP limits, priorities, applicability rules, and cost breakdown |
| Cross-border or multi-region traffic | Evaluate Proxy plan / scrubbing POPs and latency | Connectivity rules, traffic sources, back-to-origin path, real-user testing |

Never claim a service "stops every attack": actual capacity, legitimate-traffic prioritization, **clean bandwidth** limits, and application design all shape outcomes.

## 7. Pre-Attack Preparation: Asset Profiles and Baselines

Operations should maintain a one-page profile **for each critical application**, updated on architectural changes:

| Field | Example Information to Store |
| --- | --- |
| Application / owner | `checkout-prod`; payments team; primary/secondary on-call |
| Public scope | `shop.example.com`, `api.example.com`, associated ALB/EIPs |
| Region, account, resource ID | ALB region, instances, Anti-DDoS subscription ID |
| Current protection | Basic, Native, or Proxy; WAF; mode and covered scope |
| Dependencies | ECS/ACK, RDS, Redis, OSS, ports, and protocols |
| Thresholds and capacity | Scrubbing/blackhole thresholds **verified from console**; baseline bps/pps/rps |
| Observability points | Traffic Security console, CloudMonitor, ALB access logs, SLS, ARMS, synthetic probes |
| Contacts | Ops on-call, security, product owner, Alibaba Cloud support contacts |
| Fallbacks | Tested DNS configs, backend scale-out capacity, rollback runbook |
| Service targets | SLO/SLA, target MTTD/MTTR, feature-degradation priorities |

### 7.1. Establishing Normal Load Baselines

Track **normal cycles alongside peak events**. Record weekdays, promotions, and batch jobs separately. A useful baseline captures:

- **Inbound bps/pps** on public IPs, ALB/SLB/EIP with explicit timestamps and intervals.
- **Requests per second** and HTTP 4xx/5xx rates at ALB/WAF/application.
- **p95/p99 latency**, login/checkout failures, and transaction conversion rates.
- **Active/new connections**, healthy/unhealthy backend counts, CPU, and DB connection pools.
- **External availability** via multi-region synthetic probes or site monitoring.
- **Scrubbing/blackhole/CC** event history and recent configuration changes.

A 3x bps jump during a sale can be legitimate; accurate classification requires correlating **availability, traffic sources, request distributions, and business metrics**.

### 7.2. Preparing Emergency Deployment Readiness

If you plan to rely on **Anti-DDoS Proxy** yet wait until an attack hits to buy it, provisioning, domain validation, TLS certificates, firewall updates, and DNS cutover can severely delay mitigation. For critical apps, prepare in advance:

1. RAM permissions to view events, adjust policies, edit DNS, and open support tickets.
2. Contract/plan details, support contacts, and pre-approved budget limits.
3. Current DNS records and **TTLs**; cutover plan and rollback plan.
4. TLS certificates, ports, hostnames, origin addresses, back-to-origin CIDRs, and health checks.
5. Non-production environment to verify **forwarding**, cookies/sessions, and client IP chains before shifting live traffic.
6. Incident communication templates and change approvers to prevent conflicting edits to DNS/Security Groups.

## 8. Onboarding a Website to Anti-DDoS Proxy

Alibaba Cloud's recommended preparation and cutover steps (**menu labels vary by console version**):

1. **Select an appropriate plan and region.** Confirm protocols, coverage region, capacity, clean bandwidth, fees, and rule limits.
2. In **Anti-DDoS Proxy console → Onboarding → Website Config**, add the domain and configure **server protocol/port, TLS, and origin address** per architecture.
3. Obtain the **back-to-origin CIDR blocks** assigned to your instance. Allowlist them on origin/ALB firewalls or Security Groups before switching traffic.
4. Verify **HTTPS across client → Proxy** and **Proxy → Origin**. Ensure certificates and Host headers match without accidentally downgrading required TLS segments to HTTP.
5. **Verify local forwarding before changing DNS** using documented methods (local hosts file or proxy endpoint tests). Test homepage, login, APIs, cookies, redirects, file downloads, and health checks.
6. Once PASS, point DNS to the **Proxy-provided CNAME** (preferred for websites) or A record if specifically required. Verify DNS resolution across regions/networks and live availability.
7. Lock down direct origin access and monitor **502/504** rates, 5xx, latency, Proxy/WAF logs, and alerts during the first hour.
8. Record previous DNS records, cutover timestamp, tests run, approver, and verified rollback instructions.

**Configuration warning:** wrong back-to-origin IP, port, protocol, Host, or firewall rules trigger HTTP 502/504 errors even with zero attack traffic. When recovering from config errors, never skip HTTPS and origin access checks.

**When using Native:** configuration differs from Proxy. Purchase/initialize an eligible instance, **bind target public assets**, and confirm protection status instead of switching DNS CNAMEs.

## 9. Setting Up DDoS Observability and Alerting

### 9.1. Dashboard Signals

| Source | Signals | Questions Answered |
| --- | --- | --- |
| **Traffic Security / Anti-DDoS** | Traffic peaks, attack types, scrubbing and blackhole events | Is the network detecting, scrubbing, or blocking an attack? |
| **CloudMonitor** | EIP/ALB bps/pps, connections, ECS CPU, DB resources | Which resources show saturation? |
| **ALB/WAF access logs** | RPS, HTTP statuses, paths, user agents, rule matches | Which endpoints carry load; are patterns abnormal? |
| **SLS / application logs** | Errors, timeouts, backend and dependency call counts | How is backend behavior shifting? |
| **ARMS/APM** | p95/p99 latency, traces, slow dependencies | Which span slows valid requests? |
| **Synthetic monitoring** | HTTP availability and checkout journeys | Can real users load the site and check out? |

Traffic Security console provides **Event Center** for attack events. Per documentation, Anti-DDoS Native can send alerts via **Message Center, CloudMonitor, or SLS** depending on scope and settings; Basic uses different contact methods. Verify **Alert Contacts / Message Center** and delivery channels in your live account rather than assuming all events automatically page on-call.

### 9.2. Designing Low-Noise Alerts

Avoid naive rules like `bps > X`: effective alerting pairs **user impact**, **security signal**, **sustained duration**, **notification routing**, and a **runbook**.

| Tier | Illustrative Condition (Team-Defined) | Action |
| --- | --- | --- |
| Notice | Bps/pps above seasonal baseline without user impact | Check campaign calendar and trend |
| Warning | Scrubbing event plus multi-interval p95 latency rise | Open investigation, check regional health |
| Critical | Blackhole event or widespread real/synthetic failures | Activate incident response, assign incident commander |
| Critical L7 | Suspected CC/HTTP flood with clear checkout error spike | Inspect Proxy/WAF rules and backend; prioritize checkout path |
| Observability gap | Monitoring data or alert delivery drops while serving traffic | Check telemetry pipeline, permissions, and notification routes |

These are **illustrative policies**, not universal Alibaba Cloud thresholds. Check whether your alerting tool supports compound conditions or requires external correlation. Define explicit **no-data handling**: empty charts do not mean an attack ended.

### 9.3. Alert Readiness Checklist

- Verify exact scope: **IPs, regions, domains, and instances**.
- Assign **primary/backup on-call** and test delivery to a real person.
- Include **impact, dashboard link, owner, and runbook** in alert payloads.
- Distinguish **brief spikes** from **sustained incidents**.
- Define recovery verification so incidents are not closed merely because attack traffic subsided.
- Check incremental costs of enabling logs or higher-tier DDoS protection.

## 10. DDoS Incident Response Playbook

The workflow covers **preparation → verification → mitigation → communication → recovery → improvement**. In small teams one person may wear multiple hats, yet accountability must remain clear.

~~~mermaid
flowchart TD
    A["Alert: network anomaly or user errors"] --> B{"Service impact?"}
    B -->|"Unknown"| C["Cross-check Traffic Security / CloudMonitor / synthetic"]
    C --> B
    B -->|"Yes"| D["Open incident, assess severity and scope"]
    D --> E{"Scrubbing / blackhole / L7 flood?"}
    E -->|"L3/L4"| F["Check Anti-DDoS plan and blackhole status"]
    E -->|"L7"| G["Check Proxy/WAF/ALB and targeted endpoints"]
    E -->|"Unclear"| H["Inspect events, logs, releases, and promo traffic"]
    F --> I["Apply authorized defenses; engage support if needed"]
    G --> I
    H --> I
    I --> J["Verify legitimate user access recovered"]
    J --> K["Monitor stability, update incident and postmortem"]
~~~

### Phase 0 — Activation and Role Assignment

**Example triggers:** active blackhole, widespread public outage, or attack events coinciding with sharp error/latency spikes on critical flows.

- **Incident commander:** coordinates decisions, timestamps, and communications.
- **Security/on-call:** analyzes events, verifies regions/IPs and Anti-DDoS policies.
- **Platform/SRE:** checks ALB, ECS/ACK, EIP, DNS, firewalls, and recovery options.
- **Application owner:** assesses impact on API/login/checkout and recent releases.
- **Communications:** updates customer support and stakeholders if required.

### Phase 1 — Verification and Classification

1. Record **start time, region, public IP, domain, service, and customer symptoms**.
2. Check **Event Center** to distinguish traffic scrubbing, blackhole, or Proxy/Native signals.
3. Compare bps/pps with baseline alongside **RPS, 5xx, p95 latency, and backend health**.
4. Run **a single safe read probe** from valid locations; do not generate heavy load during an incident.
5. Cross-check release schedules, DNS changes, WAF policies, sales events, and upstream dependencies.
6. Label hypothesis confidence (confirmed / likely / insufficient data) to avoid knee-jerk config edits.

**Never conclude from one metric alone:** if only 5xx spiked right after a deploy, treat it as an application incident unless security telemetry indicates otherwise.

### Phase 2 — Layered Mitigation

**If L3/L4 volumetric suspected:**

- Check **scrubbing** or **blackhole** status by IP in the Traffic Security console.
- Confirm active plan capacity. If Basic thresholds are exceeded, act through prepared Anti-DDoS Native/Proxy plans or support channels rather than rotating IPs.
- Monitor public reachability once defenses take effect.
- Never expect adding ECS instances to clear **public network congestion ahead of ALB**.

**If HTTP(S) CC/L7 suspected:**

- Identify high-load endpoints and inspect active WAF/Proxy rules; analyze source groups and request patterns in logs.
- Apply **rate limits, challenges, or conditional rules** on supported protection tools while ensuring valid accounts and critical API integrations are not mass-blocked.
- Preserve paths for valid bots, health checks, payment webhooks, and real users via **narrowly scoped, time-bound exceptions** only when verified.
- Tune app-layer quotas, caching, circuit breakers, and autoscaling if legitimate load remains high. These help backend stability, though they cannot replace scrubbing when links saturate.

**If Blackhole is active:**

- Record exact **public IP, start time, peak, trigger mechanism, and protection limit**.
- On Basic, follow automatic release policy; check supported upgrade/support options. **Do not repeatedly swap/rebind EIPs.**
- Update customer channels with observed outage status and mitigation progress; avoid promising unverified recovery times.

### Phase 3 — Monitoring Outcomes and Avoiding False Positives

After every defensive change:

- Re-measure external **availability**, p95 latency, and checkout success rate.
- Watch for spikes in **HTTP 403/429**, which may indicate WAF/rate limits blocking valid customers.
- Monitor bps/pps, RPS, error rates, and scrubbing/blackhole state across multiple intervals.
- Compare multiple geographic probes and check mobile/API impact.
- Log who changed each rule, before/after state, rollback steps, and review schedule.

### Phase 4 — Communication and Recovery

- Send concise internal updates covering **scope, severity, impact, and active mitigations**.
- Inform customers which **features may be degraded**, support contacts, and update cadence; withhold origin IPs, secrets, or speculation on threat actors.
- Once traffic stabilizes, revert temporary rules under change control. Never leave broad blocklists or allowlists permanently enabled.
- Preserve artifacts for **post-incident review**: timeline, events, dashboards, config snapshots, and evidence-backed findings.

## 11. Incident Record Template and Escalation Tiers

A concise handoff template for on-call transitions:

~~~yaml
incident_id: "INC-2026-EXAMPLE"
service: "shop-checkout-prod"
severity: "SEV-1"
started_at_utc: "2026-11-29T03:15:00Z"
status: "investigating"
affected_domains:
  - "shop.example.com"
observed_impact:
  - "Checkout availability dropped at external probes"
traffic_signals:
  bps: "higher than normal baseline; capture exact observation"
  pps: "unknown until Traffic Security inspection"
  http_5xx: "increased"
anti_ddos_status: "scrubbing / blackhole / neither / unknown"
current_owner: "on-call platform"
next_action: "verify protected IP and back-to-origin route"
rollback_reference: "approved infrastructure runbook"
evidence_links:
  - "internal dashboard or incident log URL"
next_update_utc: "record actual scheduled update"
~~~

This file is an **incident record template**, not an Alibaba Cloud configuration.

Example internal severity tiers:

| Tier | Indicators | Escalation Timing |
| --- | --- | --- |
| SEV-1 | Public checkout/login broadly down or critical IP blackholed | Engage incident commander and security immediately upon confirmation |
| SEV-2 | Single region or critical API persistently slow/failing | On-call coordinates with owner and monitors blast radius |
| SEV-3 | Increased scrubbing or anomalous traffic without user impact | Investigate and tune alerts during business operations |

Response SLAs, approvers, on-call rotations, and channels are **internal policies to confirm beforehand**, not default Alibaba Cloud SLAs.

## 12. Real-World Scenario: Flash Sale Mistaken for an Attack

**Architecture:** DNS → Anti-DDoS Proxy → WAF → ALB → Spring Boot ECS → RDS.

**Scenario:** Sale opens at 20:00; bps jumps ~2.5x and RPS ~4x. CloudMonitor shows ECS CPU at 85% and p95 latency at 3 seconds. Some requests receive HTTP 429.

**Analysis:**

1. The bps/RPS jump **aligns exactly with sale launch**; insufficient evidence for DDoS alone.
2. Traffic Security shows no blackhole, while WAF reveals a rate-limit rule firing on **/api/cart**.
3. Access logs confirm authenticated shoppers are hitting 429 on add-to-cart, depressing checkout conversion.
4. Security and app owners cross-check the campaign, confirm traffic legitimacy, and tune **only the affected rule and endpoint** to acceptable capacity without dropping all protection.
5. Platform caches catalog reads, optimizes costly queries, scales ECS/RDS if capacity evidence warrants, and verifies synthetic checkout across probes.
6. Document the sale baseline, 429 impact, and decision to prevent repeat false alarms.

**Lesson:** Traffic peaks and high CPU are investigation triggers. A misconfigured defense rule can inflict outage just like an attack if real-user impact is ignored.

## 13. Real-World Scenario: Blackhole on a Public IP

**Context:** An API runs on ECS with an EIP protected only by Anti-DDoS Basic. Users across regions simultaneously time out while the ECS console shows the VM Running.

**Investigation and Response:**

1. On-call records domain, IP, region, and timestamp, confirming external probes time out.
2. **Traffic Security → Event Center** confirms a blackhole event matching the timestamp and traffic spike.
3. Check the EIP's actual Basic threshold, attack telemetry, and notify on-call leads.
4. On Basic, do not expect an instant unblock button. Contact support and evaluate authorized protection upgrades; never rotate IPs to evade policy.
5. Once the blackhole expires per policy or upgraded protection takes over, verify DNS, HTTPS, API health, checkout, 5xx rates, and background jobs.
6. Post-incident, update the risk register, budget for **Native/Proxy**, and refine runbooks and alerts.

Distinguish recovery: a service may **come back when attack traffic subsides** without the underlying risk being fixed. Capture full incident records and implement adequate protection before the next event.

## 14. Safe Practice: Tabletop Exercise and Configuration Verification

**Goal:** Practice DDoS response on a test system **without launching real attacks** or disrupting shared services.

### Part A — Prepare the Protection Profile

1. Pick a **dev/staging** app on ECS or ALB with a public endpoint; record resources, region, and traffic path.
2. Identify whether **Anti-DDoS Basic** or another plan applies. Record thresholds and status **per exact asset** in the console.
3. Diagram the path from DNS to ALB/ECS/ACK, marking public vs. private segments.
4. Record where to view attack events, bps/pps metrics, and an availability dashboard.
5. Verify alert recipients and contacts; omit private access data from reports.

### Part B — Safe Read-Only Checks

Using authorized networks and endpoints, run **a few normal health probes**, never high-rate loops:

~~~bash
nslookup shop.example.com
curl --head --max-time 10 https://shop.example.com/
curl --max-time 10 https://shop.example.com/health
~~~

Domains, paths, and health endpoints above are **hypothetical examples**; substitute your authorized environment. If the server allows GET rather than HEAD, test with GET. Record HTTP status, timing, domain, and environment. Never run stress tools, flooders, or botnet simulators.

### Part C — Tabletop Drill

Instructor provides three simulated telemetry snippets:

- **Sample A:** sharp bps and pps rise, Traffic Security shows scrubbing, yet synthetic probes still PASS.
- **Sample B:** blackhole event on checkout EIP, all synthetic probes fail, ECS remains RUNNING.
- **Sample C:** slight bps rise, HTTP RPS concentrated on one endpoint, high DB CPU and failing checkout; WAF/Proxy flags suspected CC requests.

For each sample, learners must:

1. Classify **active user impact**, severity tier, and missing information.
2. Identify next verification sources and the **accountable owner**.
3. Choose an **authorized, observable, reversible** defensive action and explain why.
4. Write a 3–5 sentence internal update stating impact, mitigation, next update time, and evidence.
5. State two recovery-verification criteria and one post-incident improvement.

### Part D — Evaluation Criteria

Learners pass when they:

- Distinguish **scrubbing** from **blackhole**, and know Anti-DDoS Basic's limits.
- Correctly compare when to choose **Native** vs. **Proxy**, and explain WAF/ALB's role.
- Explain **back-to-origin allowlists** and origin IP exposure risks.
- Avoid declaring an attack solely from high CPU or bps.
- Include real-user verification after rule changes.
- Deliver an incident record, on-call owner, contact channels, and improvement items.

## 15. Risk and Cost Control

### 15.1. Costs Go Beyond Buying Anti-DDoS

- **Anti-DDoS Basic** carries no separate Anti-DDoS fee for basic protection on eligible assets; underlying infra, egress, and related services still bill per plan.
- **Native and Proxy** charge based on packages, mitigation capacity, clean bandwidth, throughput, and plan terms. Select plans from **risk data and acceptable downtime**, not merely the highest Gbps tier.
- **Traffic logs**, SLS, WAF, analytics queries, synthetic probes, and alert channels can incur separate charges.
- Outage costs include lost revenue, SLA penalties, engineering effort, and brand impact—essential inputs when justifying paid tiers.

### 15.2. Securing Emergency Changes

- **RAM / least privilege:** who may modify DNS, Security Groups, Proxy policies vs. who may only view events?
- **MFA and audit:** govern sensitive permissions and log changes via ActionTrail or equivalent auditing.
- **Evidence:** retain incident-window events and charts, restricting access to logs containing user IPs.
- **Change management:** designate one lead and use pre/post checklists; prevent parallel conflicting edits.
- **Out-of-band contact:** maintain Alibaba Cloud support access independent of the website under attack.
- **Response commitments:** never promise an RTO without tested protection plans, DNS/proxy procedures, and verified staffing.

## 16. Common Pitfalls

| Pitfall | Consequence | Improvement |
| --- | --- | --- |
| Assuming Basic on ECS/ALB stops all DDoS | Blackholed when capacity exceeded | Verify per-asset thresholds; pick plan matching risk |
| Scaling ECS count to survive a volumetric flood | Public network link still saturates | Use network-layer scrubbing built for DDoS |
| Relying on WAF alone during huge volumetric attacks | Links saturate before traffic reaches WAF | Add appropriate L3/L4 Anti-DDoS protection |
| Switching DNS to Proxy before verifying origin | 502/504 errors, broken login, cert failures | Allowlist CIDRs; test forwarding, certs, and cookies first |
| Proxy enabled yet origin IP stays directly reachable | Scrubbing bypassed; origin still hit | Tighten firewalls/ACLs and audit leaked IPs |
| Broad country/IP blocks during CC attacks | Blocks valid shoppers and partner APIs | Use narrow, expiring rules; track 403/429 and recovery |
| Treating a sale traffic surge as DDoS | Wrong response, lost revenue | Cross-check business calendar and conversion rates |
| Believing every blackhole can be lifted immediately | False recovery commitments | Check release policies across Basic/Native/Proxy |
| Repeatedly swapping/detaching EIPs to dodge blackholes | Violates policy and prolongs outage | Follow Anti-DDoS controls and engage support |
| Untested alert contacts and routing | Nobody notified during outage | Test alerts and on-call workflows periodically |
| Lack of external Internet probing | Origin stays RUNNING while site is unreachable | Add synthetic probes covering critical journeys |

## 17. Self-Check Questions

1. Why can ECS instances appear Running with low CPU while customers cannot reach the website at all during a DDoS incident?
2. How does a **scrubbing threshold** differ from a **blackhole threshold**?
3. If an attack targets HTTP(S) endpoints and exhausts the RDS connection pool, is Anti-DDoS Basic sufficient? What else must be evaluated?
4. How does traffic routing differ between **Native** and **Proxy**?
5. Why must **back-to-origin CIDRs** be allowlisted before pointing DNS to Proxy?
6. Why must direct Internet access to the origin still be restricted after Proxy is enabled?
7. A promotional sale triples bps and spikes HTTP 429s. What data separates an attack from blocking legitimate customers?
8. Which channels notify on-call of a **blackhole event**, and what other sources confirm user impact?
9. Why should you not repeatedly rotate EIPs or use multiple IPs to evade blackholes?
10. What actions should a safe DDoS drill validate without generating live attack traffic?

**Answer hints:** (1) Public IP may be blackholed while the VM stays up. (2) One triggers scrubbing; the other marks capacity exceeded and drops all inbound traffic. (3) Basic does not specialize in L7 CC; need Proxy/WAF and app quotas. (4) Native protects assets directly; Proxy intercepts and forwards traffic. (5) Avoids origin dropping Proxy-forwarded connections. (6) Prevents bypassing the scrubbing layer. (7) Sale schedule, conversion, per-path RPS, WAF rules, traffic sources, synthetic/RUM. (8) Traffic Security Event Center and alerts; cross-check synthetic/ALB. (9) Not a valid defense and worsens instability. (10) Verify configs, logs/alerts, DNS/HTTPS, permissions, runbooks, and tabletop drills.

## 18. Official References

The resources below belong to the **Alibaba Cloud Documentation Center**. Service names, UI, blackhole release rules, regional limits, and pricing may change; reconcile against your active account console.

1. [What is Anti-DDoS Basic?](https://www.alibabacloud.com/help/en/anti-ddos/basic-ddos-protection/what-is-anti-ddos-basic) — scope, default capacity, scrubbing, and HTTP flood limits.
2. [What is Anti-DDoS Native?](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-origin/what-is-anti-ddos-origin) — public asset protection and traffic scrubbing.
3. [How to select an Anti-DDoS product](https://www.alibabacloud.com/help/en/anti-ddos/product-overview/scenario-specific-anti-ddos-solutions) — choosing among Basic, Native, and Proxy by scenario.
4. [What are Anti-DDoS Proxy services?](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/what-are-anti-ddos-pro-and-anti-ddos-premium) — proxy-based DDoS scrubbing and CC/L7 defense.
5. [Alibaba Cloud blackhole policy](https://www.alibabacloud.com/help/en/anti-ddos/product-overview/blackhole-filtering-policy-of-alibaba-cloud) — blackhole mechanics and release limits.
6. [View blackhole event details](https://www.alibabacloud.com/help/en/anti-ddos/basic-ddos-protection/user-guide/view-the-time-when-blackhole-filtering-is-triggered-and-the-reason-why-it-is-triggered) — inspecting timestamps and traffic in Event Center.
7. [Set up alerts for Anti-DDoS Basic and Native](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-origin/use-cases/configure-alert-notifications-for-ddos-attack-events) — alert methods and channels.
8. [CloudMonitor alerts for Anti-DDoS Native](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-origin/user-guide/cloud-monitoring-alarm) — metric and event types.
9. [Protect websites with Anti-DDoS Proxy](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/add-websites) — website onboarding and activation checklist.
10. [Point a domain name to Anti-DDoS Proxy](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/change-dns-records-to-protect-website-services) — DNS cutover via CNAME/A record.
11. [Allow back-to-origin IP addresses](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/allow-back-to-origin-ip-addresses-to-access-the-origin-server) — configuring CIDR allowlists.
12. [Configure ACLs for the origin server](https://www.alibabacloud.com/help/en/anti-ddos/anti-ddos-pro-and-premium/use-cases/configure-acls-for-the-origin-server) — blocking bypass access around the scrubbing layer.
13. [Best practices for mitigating DDoS attacks](https://www.alibabacloud.com/help/en/anti-ddos/product-overview/best-practices-for-mitigating-ddos-attacks) — monitoring, response, and pitfalls to avoid.

---

**Remember:** Anti-DDoS is the capability to **keep legitimate users reaching your application** while harmful traffic arrives. An effective plan pairs the right defense tier, locked-down origin access, actionable alerts, rehearsed response playbooks, and recovery verified from the outside.
