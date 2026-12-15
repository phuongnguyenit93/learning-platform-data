# When to Use Managed Services in Network Security Architecture?

## 1. Architectural Question: Buy Operational Capability or Own Everything?

An enterprise must protect Internet-facing services, internal networks, DNS, VPNs, connection identities, IDS/IPS, and cloud workloads. Teams can **self-deploy and operate** firewalls, WAFs, DNS, PKI, SIEM, and VPN concentrators, or rent a **managed service** from a provider. The right question is not “is a managed service more secure?”, but rather: **in this specific context, which option achieves our risk-control, availability, verifiability, and total-cost objectives at an acceptable level?**

Managed services offload portions of work such as provisioning, patching, capacity management, scaling, monitoring, incident response, upgrades, or backups. Yet outsourcing management **does not transfer full accountability**: the organization still must decide who gets access, which data is protected, which rules apply, how failures are detected, who may alter policies, and what happens during a provider outage.

Conversely, self-managing grants deep control over systems, data placement, and workflows, yet demands engineering skill, on-call staffing, security patching, change rigor, and incident response capacity. An appliance bought outright **does not automatically become a security solution** without operators watching alerts or maintaining proper configurations.

### 1.1. Questions This Lesson Must Answer

1. **Which capabilities are core differentiators?** Does the organization need direct ownership of policies/telemetry/crypto keys, or only verifiable protection outcomes?
2. **What are the top risks?** Volumetric DDoS, bot/HTTP abuse, lateral movement, DNS poisoning, CA/key compromise, identity misuse, telemetry loss, or provider outages?
3. **What are technical requirements?** Latency, throughput, rule/policy counts, multi-region, IPv6, traffic inspection, certificates/mTLS, NAT, VPN, failover, data retention?
4. **Who truly runs operations?** Are 24/7 specialists available for triage, tuning, patching, rotation, incident response, and change reviews?
5. **Where do trust boundaries lie?** Can the provider read plaintext, metadata, private keys, logs, identities, or manage network routes?
6. **Can we prove the system works properly?** Are audit trails, log exports, synthetic checks, negative tests, SLA/SLOs, and failover drills available?
7. **What if the vendor hikes prices, changes policies, or suffers an outage?** Can we migrate, shut off the service, recover configs/evidence, and restore policies?

### 1.2. Learning Objectives

After this lesson, learners can:

- Distinguish **self-managed, cloud-managed, managed platform, MSP/MSSP, SaaS security service, co-managed, and outsourced operations**.
- Apply **shared responsibility**, identifying primary accountable owners, executors, and verification methods for every security control.
- Evaluate managed firewalls/WAFs, DDoS protection, DNS, PKI, VPN/ZTNA, IDS/IPS, telemetry/SIEM, cloud networking, and Kubernetes/mesh.
- Compare **TCO, pricing units, SLAs, SLOs, RTO/RPO, blast radius, latency, and service limits** quantitatively under explicit conditions.
- Combine **hard gates + weighted matrices + risk scenarios + exit-criteria pilots** to make decisions.
- Design observability, incident response, vendor access governance, private connectivity, key custody, and an **exit strategy** before signing contracts.
- Author an **Architecture Decision Record (ADR)** clarifying selected options, assumptions, trade-offs, evidence, residual risks, and review triggers.

This lesson belongs to the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module, tying defensive layers—segmentation, firewalls, VPNs, IDS/IPS, DNS, wireless, cloud networking, and traffic analysis—into real architectural decisions.

> **Principle:** configurations, pricing tables, SLOs, and examples in this lesson are educational models, **not active vendor commitments or real price quotes**. Prior to deployment, check current contracts, service tiers, regions, policies, and documentation from relevant vendors. Never run scanning/stress tests, network blocks, or routing changes in production without formal approval.

## 2. What Managed Service Means—and Does Not Mean

### 2.1. Operational Models

| Model | Who operates infra/platform? | Who defines security policy? | Conceptual examples |
|---|---|---|---|
| **Self-managed** | Internal team manages most of lifecycle | Internal team | Self-hosted firewall/Suricata, DNS resolver, VPN gateway |
| **Managed infrastructure** | Provider operates underlying infra | Customer and provider depending on control | Cloud networking, managed load balancer |
| **Managed security platform** | Provider updates/scales platform | Customer configures policy/intent | Managed WAF, DDoS edge, cloud firewall |
| **MSP — Managed Service Provider** | Third party operates IT systems under contract | May be shared | Network operations, VPN infra administration |
| **MSSP — Managed Security Service Provider** | Third party monitors/operates security functions | Splits detection, escalation, and response roles | Managed SOC, alert triage, IDS/IPS monitoring |
| **Co-managed** | Internal team and provider execute together | Must specify granular role split | Provider runs sensors; internal SOC approves containment |
| **SaaS control** | Provider manages app stack and platform | Customer manages tenant, identity, policy, data | SaaS DNS security, cloud SWG, managed telemetry |

**Cloud-hosted does not automatically mean managed**: a VM running self-installed OpenVPN or a firewall remains a **self-managed workload**, even though the cloud provider manages physical servers. Subscription software likewise does not guarantee 24/7 incident responders.

### 2.2. Distinguish Product, Platform, and Staffed Operations

A managed WAF may auto-update signature/rule sets and scale edge capacity, yet **does not automatically include a 24/7 SOC analyzing false positives** or staff enacting emergency exceptions for customers. An MSSP may receive alerts yet **lacks authority to isolate hosts** unless the contract explicitly grants that permission.

Never write vague ADRs stating “vendor owns security.” Separate:

- **Ownership:** who is accountable for business risk?
- **Implementation:** who configures rules, certificates, service accounts, and access policies?
- **Operations:** who patches, scales, staffs on-call, backs up, rotates, and runs routine checks?
- **Evidence:** who catches misconfigurations, exports logs, provides audit trails, and verifies controls?
- **Escalation:** who approves emergency changes, contact paths, and time-to-acknowledge?
- **Recovery:** who restores services, rolls back, notifies customers, and preserves evidence?

### 2.3. “Managed” Does Not Equal “Zero Configuration”

Providers may run the platform while customers still configure **DNS delegation, firewall rules, WAF policies, CA trust, OAuth/SSO, private routes, resource permissions, SIEM exports, app onboarding, and failover**. Tenant misconfiguration can nullify the value of a managed service.

## 3. Shared Responsibility: Boundaries Cannot Be Ambiguous

### 3.1. Illustrative Responsibility Table

| Work / control | Provider commonly handles | Customer must still control/verify |
|---|---|---|
| Datacenter/physical network | Physical access, underlying hardware | Region/availability choices, dependency assessment |
| Managed firewall platform | Service lifecycle, appliance patching, scaling per tier | Policies, rule reviews, subnet zones, risk acceptance |
| WAF threat-intel rules | Managed rule feeds/update pipelines | Tuning, exceptions, app-specific rules, false-positive tests |
| DDoS edge mitigation | Detection/filtering/capacity per contract | Origin-bypass defenses, incident workflows, service health SLOs |
| Authoritative DNS availability | Cluster/anycast/zone serving | Records/TTLs/delegation/DNSSEC/key ownership/zone edits |
| VPN/ZTNA platform | Gateway updates, uptime/availability | IdP, user/device access, conditional access, resource authz |
| Managed PKI | Cert issuance/renewal per product | Domain validation/auth, private-key custody, SANs/usage, deployment |
| Managed IDS/IPS/SOC | Sensor platform, detection content, scoped monitoring | Asset inventory, ground truth, severity, containment approvals |
| Telemetry/SIEM backend | Ingestion/indexing/query platform | Log sources, retention, access, detection quality, evidence preservation |
| Compliance attestations | Provider attests controls within their boundary | Organization proves end-to-end controls and proper data handling |

**This is a conceptual sample, not a universal contract.** Specifics flip across products: a provider might hold managed cert keys, whereas compliance may force customers to **hold keys in dedicated HSMs**. Inspect exact service docs, tiers, add-ons, and incident clauses.

### 3.2. Where Do Trust Boundaries Run?

~~~mermaid
flowchart LR
    U["Users / endpoints"] --> D["DNS, Internet, provider edge"]
    D --> P["Managed security control"]
    P --> O["Customer origin / private service"]
    O --> DB["Data + identities"]
    C["Customer SOC / platform team"] -. "Policy, identity, audit, approvals" .-> P
    V["Provider operations"] -. "Platform patching / scaling" .-> P
    L["Logs and evidence"] -. "Export and monitoring" .-> C
    P --> L
~~~

Key planes to inspect:

1. **Data plane:** where do packets/HTTP payloads flow; who terminates TLS or reads plaintext?
2. **Control plane:** who holds rights to edit DNS records, WAF rules, routing, TLS certs, or keys?
3. **Management plane:** who accesses dashboards/APIs, and via what SSO/MFA/PAM?
4. **Observability plane:** where are raw logs/flows stored; do they suffice for IR and who accesses them?
5. **Key plane:** who holds TLS private keys, DNSSEC keys, API tokens, and VPN credentials?

### 3.3. Provider Compromise Is Also a Threat Scenario

Every right a provider holds—editing rules, shifting routes, updating policies, reading logs, terminating TLS, deploying code, or accessing keys—creates **supply-chain and privileged-access exposure**. Appropriate controls include least privilege, SSO/MFA, scoped service accounts, approval flows, immutable audits, dual control, separated key custody, and ability to sever provider access.

Even a certified provider can suffer outages or breaches; customers must **architect for unavailable providers or unexpected control-plane changes**.

## 4. When Are Managed Services Typically a Strong Option?

The signs below justify **shortlisting a managed option**, not buying immediately.

### 4.1. Rapidly Shifting, Large-Scale Infrastructure Needs

- Internet services face sharp hourly/event traffic spikes needing edge scale or multi-region reach.
- Numerous endpoints/regions would force self-hosted appliances into heavy capacity planning, HA clustering, and 24/7 ops.
- WAF/DDoS/DNS require **global placement, low-latency routing, and threat feeds** difficult for small teams to build.
- Onboarding hundreds or thousands of workloads demands automation, APIs, IAM, and fleet cert rotation.

Never assume “managed always means unlimited capacity”: services enforce **quotas, rate limits, supported regions, bandwidth tiers, fair-use clauses, packet-inspection caps**, and out-of-scope attack types.

### 4.2. Teams Lack Specialized 24/7 Operational Capacity

Internal teams may excel at designing rules yet lack bandwidth for **24/7 shifts, detector tuning, immediate response, or firewall upgrades**. Managed operations bridge that gap if backed by real **runbooks, service commitments, and escalations**.

Still retain an **internal owner who understands the system and holds audit rights**. If nobody inside understands how policies operate, outsourcing creates total helplessness during provider failures.

### 4.3. High Standardization and Clean Technical Interfaces

Managed fits best where controls follow **clear technical contracts**: authoritative DNS availability, cert issuance/rotation, common WAF patterns, DDoS mitigation, or metrics ingestion. Where business logic is highly bespoke, closed managed products may fail required conditions.

### 4.4. Independently Verifiable Outcomes

The organization can run **synthetic user journeys, allow/deny flow tests, config exports, rule diffs, audit trails, control-plane checks, and DR drills**. Buying a convenient service whose outcomes cannot be measured creates a **black box** failing architectural goals.

### 4.5. Lower Total Cost and Better Risk Profile Than Self-Hosting

Managed makes sense when subscriptions + integration + traffic/log fees + retained staff + vendor risk are **lower or more controllable** than self-managed deployment/ops costs for equivalent security outcomes.

A free/open-source tool **never equals zero TCO**: staffing, patching, HA, storage, threat intel, observability, incident response, audits, and downtime still cost real money.

## 5. When Should You Avoid or Delay Managed Services?

### 5.1. Failing Hard Requirements

A service with attractive uptime and features **must not be selected** if it violates mandatory constraints:

- Data or traffic cannot **leave a specific jurisdiction, trust zone, or isolated system**.
- The provider forbids the organization from retaining required **encryption key custody**.
- Fails **audit authority, forensic exports, evidence retention, or legal hold**.
- Controls must run **offline/air-gapped** and survive lost Internet or provider control planes.
- Specialized protocols/devices break under proxies, TLS inspection, or cloud routing.
- Lacks approved SLAs, support, access rights, or incident clauses.
- Partner/regulatory contracts bar third-party access to system metadata or plaintext.

**Hard gates are not scores.** A managed option failing mandatory legal or safety conditions cannot be chosen merely for low price or high feature ratings.

### 5.2. Latency and Specialized Connectivity

A managed secure web gateway/proxy placed far from users/servers adds **round-trip time, jitter, TLS handshake overhead, or traffic hairpins**. For industrial network controls, real-time media, ultra-low-latency systems, or flaky uplinks, local/hybrid controls often fit better.

Never judge by map distance alone: real latency depends on peering, routing, congestion, CDN PoPs, protocols, and client behavior. **Measure from user vantage points under representative load and paths**, never treating marketing latency as production truth.

### 5.3. Insufficient Customizability or Explainability

An organization may need:

- Deep protocol or industrial rules unavailable in managed products.
- Raw PCAPs or inline packet context for testing/investigation.
- Custom detector/IPS signatures or safety-aligned inline fail-open/fail-closed tuning.
- Specific policy-as-code integrations, approvals, and promotion workflows.
- OS/network agents or cryptographic primitives unsupported by the vendor.

If a managed platform **reports only “blocked” without rule IDs, reasons, source identities, or usable exports**, proving control effectiveness becomes difficult.

### 5.4. Vendor Concentration Risk

When one vendor supplies **DNS, CDN/WAF, DDoS mitigation, IAM, cert issuance, and log storage**, a single outage or control-plane breach strikes multiple defensive layers at once. Buying several product names backed by **the same infrastructure/control plane** does not create true independence.

Analyze **correlated failure domains**, shared dependencies, regional footprints, IAM/root credentials, and recovery paths. Multi-provider designs sometimes add cost/ops load and policy skew, so multi-vendor is not automatically safer either.

### 5.5. Strong Internal Teams with Stable Infrastructure

If internal teams already run a 24/7 firewall/SOC group, automated HA platforms, timely patching, tested DR, and clean policies, **self-managed can win** on control and cost. Never switch to managed solely for the “cloud-native” label.

### 5.6. Inability to Execute an Exit

If systems depend on **proprietary APIs, untranslatable rule DSLs, custom identity formats, unexportable logs, or undeletable/immovable data**, the org loses leverage and recovery options if the vendor shifts terms. If **exit cost/timeline exceeds risk appetite**, build adapters, standardized exports, and early exit drills—or choose another option.

## 6. Turning Security Needs into Measurable Decision Criteria

### 6.1. Translating Vague Wishes into Verifiable Criteria

| Vague wish | Specific criteria to evaluate |
|---|---|
| “Strong DDoS defense” | Defined traffic scenarios, L3/L4/L7 scope, origin-bypass controls, detection/mitigation visibility, authorized testing |
| “Smart WAF” | Route coverage, rule IDs, false-positive reviews, exception TTLs, synthetic positive/negative tests |
| “Reliable DNS” | Multi-region availability SLIs, query accuracy, delegation/DNSSEC, control-plane outage procedures |
| “Secure VPN” | MFA/device posture, least privilege, session revocation, split-tunnel/IPv6 policies, auth and app tests |
| “Compliant” | Data classification, jurisdiction, sub-processors, access/audit/retention mapped to controls |
| “Fast SOC” | 24/7 coverage, measurable triage/notification/escalation times, verified incident drills |
| “Low cost” | 3-year TCO across peak traffic, log growth, IR, egress, support, and exit |
| “Switchable provider” | Config/policy/log exports, portability proof, cutover/rollback drills, contractual deletion |

### 6.2. Prioritize by Business Risk

For each use case, state **assets, threat actors, attack paths, impact, and risk acceptance**. DDoS on a public API can halt revenue, whereas lab-network IDS tolerates log lag and longer downtime.

Never assign identical weights/SLAs merely because both share the label “network security.”

### 6.3. Make Testing an Approval Gate

A security architecture option passes pilot review only when backed by:

1. **Pass/fail criteria** tied to business/applications.
2. **Positive controls:** permitted traffic still runs cleanly.
3. **Negative controls:** out-of-policy traffic blocks at the exact PEP.
4. **Measurement validity:** logs/metrics hold reliable denominators, timestamps, and vantage points.
5. **Change/rollback plans:** safe recovery if rules cause outages.
6. **Data handling:** where plaintext, metadata, and keys sit and who accesses them.
7. **Ownership:** RACI, on-call/escalation, and documented risk acceptance.

## 7. Hard Gates: Filtering Before Scoring

### 7.1. Evaluation Gate Template

| Gate | Question | If failed |
|---|---|---|
| **G1 — Legal/data residency** | Do data/logs, keys, and third-party access meet rules? | Disqualify for that workload |
| **G2 — Security ownership** | Can we audit, export, review policies, and prove controls? | Disqualify if mandatory |
| **G3 — Network compatibility** | Are protocols, IPv6, VPN/PKI, latency, and paths supported? | Redesign/hybrid or disqualify |
| **G4 — Availability/failover** | Do dependencies, fail modes, SLO/RTO/RPO fit critical systems? | Disqualify or add independent controls |
| **G5 — Incident operations** | Are incident alerts, log retention, support, and 24/7 contacts adequate? | Disqualify or buy matching tier |
| **G6 — Identity/key governance** | Are SSO/MFA/PAM/SCIM, key custody, break-glass, and offboarding feasible? | Disqualify unless risk mitigated |
| **G7 — Budget/exit viability** | Do worst-case TCO and exit/rollback stay within bounds? | Pick another option or narrow scope |

Each gate needs an **owner, evidence reference, PASS/FAIL/UNKNOWN status, and expiration date**. `UNKNOWN` never defaults to PASS; demand demos, contracts, or pilots for missing proof. If a gate genuinely does not apply, record **N/A with rationale** rather than silently dropping it.

### 7.2. Policy-as-Intent Example

~~~yaml
# DECISION TEMPLATE, not a deployment manifest.
use_case: public-api-waf
criticality: high
hard_gates:
  data_processing_locations:
    requirement: approved-regions-only
    status: pending-evidence
  strict_origin_tls_validation:
    requirement: must-support
    status: pending-demo
  logs_and_rule_ids:
    requirement: export-within-incident-window
    status: pending-pilot
  origin_bypass_protection:
    requirement: documented-and-testable
    status: pending-review
  exit:
    requirement: policy-export-and-safe-cutover
    status: pending-plan
decision: do-not-approve-until-required-gates-pass
~~~

## 8. Weighted Scoring Matrix: Use Only After Hard Gates

### 8.1. Formula

Once candidates **pass all hard gates**, score across weighted criteria:

\[
S(o)=\sum_{i=1}^{n} w_i\,r_i(o),
\qquad \sum_{i=1}^{n}w_i=1
\]

Where \(o\) is the option, \(w_i\) is the weight, and \(r_i\) is the **normalized rating** (e.g., 1–5, higher is better). Scores provide **structured comparison**, never replacing risk acceptance or engineering evidence.

### 8.2. Reference Criteria Set

| Criterion | Illustrative weight | 5-point definition |
|---|---:|---|
| Security coverage & auditability | 25% | Controls match threat model, measurable, backed by evidence and tuning |
| Availability & resilience | 20% | SLO/DR/bypass/incident behavior proven in pilot |
| Operations capability | 15% | Clear staffing, patching/scaling/on-call, escalation, and privileges |
| Performance & compatibility | 15% | Latency/pps/throughput/protocols meet peak requirements |
| TCO & predictability | 15% | Validated forecasts, worst-case margins, clear exit cost |
| Portability & control | 10% | Policy/log exports, open interfaces, reversible cutover |
| **Total** | **100%** | |

### 8.3. Hypothetical Score Example After Passing All Gates

| Criterion | Weight | Self-managed | Managed A | Hybrid |
|---|---:|---:|---:|---:|
| Security coverage | 0.25 | 3 | 4 | 4 |
| Availability | 0.20 | 3 | 5 | 4 |
| Operations | 0.15 | 2 | 4 | 4 |
| Performance | 0.15 | 5 | 3 | 4 |
| TCO | 0.15 | 3 | 4 | 3 |
| Portability | 0.10 | 5 | 2 | 4 |
| **Weighted score (1–5)** | **1.00** | **3.35** | **3.85** | **3.85** |

Numbers are **invented solely to illustrate arithmetic**, representing no real vendor. Self-managed example:

\[
0.25(3)+0.20(3)+0.15(2)+0.15(5)+0.15(3)+0.10(5)=3.35.
\]

Under these hypothetical inputs, **Managed A and Hybrid tie at 3.85** with distinct strengths; equal totals never imply equal risk profiles. Run sensitivity analysis on uncertain weights and risk appetite.

### 8.4. Never Let High Scores Mask Failed Hard Gates

If Managed A **blocks log exports within mandatory investigation windows**, it **fails G2/G5** even if it scores 4.7/5 everywhere else. Disqualify it or build a compliant compensating architecture before scoring.

### 8.5. Sensitivity Analysis

Try shifting availability weight from 20% to 35% (reducing others proportionally), or raising TCO under traffic/log growth scenarios. If the winning option keeps flipping under plausible shifts, **the ADR must mark the decision conditional and require further measurement**.

Never treat two-decimal scores as physical precision: **data confidence and rating rigor** matter far more than arithmetic.

## 9. Total Cost of Ownership: Comparing Operational Costs Fairly

### 9.1. Cost Categories Never to Omit

| Category | Self-managed typically incurs | Managed service typically incurs |
|---|---|---|
| Initial implementation | Hardware, licenses, HA setup, CI/CD, hardening, integration | Onboarding, DNS/routing edits, migration, identity/agent setup |
| Infrastructure | Servers/VMs, racks, circuits, storage, hardware refresh | Platform subscriptions, traffic/request/seat/event billing |
| Operations | FTEs, 24/7 on-call, patching, rules, capacity, renewals | Retained FTEs, vendor management, change reviews, incident coordination |
| Telemetry | SIEM/log pipelines, PCAPs, storage, backups, retention | Ingest/export, query, log storage, egress, data-processing fees |
| Resilience | Secondary sites, HA, DR drills, overprovisioning | Higher service tiers, multi-region/vendor, failover orchestration |
| Security compliance | Audits, pen tests, rule reviews, vuln management | Vendor due diligence, audit artifacts, DPAs, compliance gap controls |
| Incident response | Forensics staff/tools, downtime, external IR | Retainers, premium response, support tiers, customer-owned recovery |
| Change/exit | Hardware refreshes, automation/SOP migration | Policy exports, data retrieval, DNS/cert migration, lock-in, deletion proof |

### 9.2. Multi-Year Comparison Model

\[
\begin{aligned}
TCO_{\mathrm{self}} &= CapEx_{\mathrm{amortized}} + Staff + Infra + Licenses + HA/DR\\
&\quad + Monitoring + IR + Audit + ExpectedOutageImpact,\\
TCO_{\mathrm{managed}} &= Subscription + Usage + Integration + RetainedStaff\\
&\quad + NetworkEgress + Logs + PremiumSupport + ExitReserve\\
&\quad + ExpectedOutageImpact.
\end{aligned}
\]

**Never double-count line items:** if `Infra` already covers HA, omit separate `HA/DR`; if `Subscription` includes SOC response, omit redundant `PremiumSupport`. Use a **3–5 year horizon** matching asset/contract lifecycles, applying NPV discounting when long cash flows and discount rates matter.

### 9.3. Hypothetical Numeric Example (Units: Million VND/Year)

| Line item | Self-managed | Managed |
|---|---:|---:|
| Setup/capex amortized over 3 years | 120 | 40 |
| Retained direct staff | 360 | 120 |
| Infrastructure + HA/DR | 180 | 0 (assumed inside subscription) |
| Licenses/subscription | 75 | 350 |
| Usage-based traffic/logging/egress | 50 | 180 |
| Security audit/support/IR reserve | 65 | 70 |
| **Estimated annual total** | **850** | **760** |

In the base scenario, managed is **90 million VND/year** cheaper. Yet if peak traffic/log exports push usage fees up by **150 million VND/year**, managed climbs to **910 million VND/year**—**60 million** above self-managed. In exchange, it may offer stronger DDoS/availability capacity; weigh **residual risk and outcomes**, not cost alone.

These numbers are **not price quotes**, omitting taxes, FX, cost of capital, intangibles, NPV, and unmodeled outage expectations. Never use them as real budgets.

### 9.4. Forecasting Variance and “Bill Shock”

Services may meter by:

- **Requests / WAF inspections:** bot/attack spikes can inflate billable requests depending on contract terms.
- **Bandwidth / egress:** GB through CDNs/proxies/tunnels and inter-region routing.
- **Log ingest / retention / query:** verbosity, security floods during attacks, IR retention holds.
- **Endpoints/users/seats:** device growth, MDM/EDR links, contractor accounts.
- **Keys/certificates:** issued/renewed certs, HSM ops, CA signings.
- **Protected IPs / rules / private tunnels:** scaling with topology.
- **Premium support/response:** severity tiers, 24/7 analyst coverage.

Check **pricing units, minimum commitments, burst tiers, included quotas, overage alerts, data-export charges, and renewal terms**. Never assume DDoS mitigation waives all attack traffic or bills blocked requests identically.

### 9.5. Probabilistic Incident Cost

Expected disruption loss can be roughly framed as:

\[
E[\mathrm{loss}]=\sum_j P(\mathrm{incident}_j)\times Impact_j.
\]

This aids structured thinking—it is **not reliable probability without historical data**. Build low/base/upper bounds, stating assumptions and confidence. Managed options may cost more regularly while curbing catastrophic outage losses, yet can also introduce new correlated vendor-failure risk.

## 10. SLA, SLO, RTO, RPO: Contracts Never Replace Measurement

### 10.1. Accurate Definitions

| Concept | Question | Practical use |
|---|---|---|
| **SLA** | What does the provider promise and what remedies apply on breach? | Contractual terms, exclusions, support credits |
| **SLI** | How do we measure actual user/business success? | Synthetic and live traffic, eligibility/time windows |
| **SLO** | What internal target applies to user journeys? | Error budgets, incident priorities, release gates |
| **RTO** | How fast must functionality restore after disruption? | DR plans, cutover/rollback deadlines |
| **RPO** | How much saved data/state can be lost? | Backup/config/log replication, data recovery |
| **MTTR** | Mean time to repair/restore under which exact definition? | Operational metric; specify sample population/window |
| **MTTD/MTTA** | How long to detect and acknowledge/assign? | SOC escalation and response workflows |

**SLA credits never reimburse full business losses.** A provider may hit 99.95% edge SLA while users still cannot hit your API due to bad DNS delegation or a dead origin. User SLIs can fail while the vendor contractually meets its SLA.

### 10.2. Availability and Error Budget Example

For a **99.9% time-based SLO** over 30 days (43,200 minutes), allowed downtime budget is:

\[
(1-0.999)\times 43{,}200=43.2\ \text{minutes}.
\]

Never apply 43.2 minutes blindly to a **request-based SLO** or monthly billing SLAs carrying distinct exclusions. Read exact definitions of planned maintenance, partial outages, dependencies, minimum volume, no-data gaps, and service credits.

### 10.3. Fail-Open or Fail-Closed?

A managed security outage forces a choice:

| Component | Fail-open: traffic continues | Fail-closed: traffic blocks |
|---|---|---|
| Secure web gateway/SWG | Users hit Internet directly, **losing inspection** | Cuts bypass risk yet disrupts work |
| WAF/edge proxy | Bypass WAF to origin if reachable | Blocks access, risks full site outage |
| Identity-aware proxy | Skipping checks breaks Zero Trust | Denies when identity cannot verify |
| Private PKI/OCSP | Soft-fail when revocation is unreachable may pass some clients | Hard-fail denies many clients |
| DNS security | Unfiltered fallback resolvers weaken protection | Breaks resolution/apps without resolvers |

**These are trade-offs, not universal defaults.** For sensitive transactions, fail-open violates hard gates; for safety-critical systems, gateway fail-closed can create physical hazards. Decide by **threat model, safety, business criticality, and policy**, then drill real consequences.

### 10.4. Contract Details Worth Demanding

Look beyond “99.9% uptime?” and ask:

1. **Measurement boundary:** measured at provider edge, customer tenant, or end-to-end?
2. **Coverage:** are all regions, IPv4/IPv6, DNS/API/control plane/data plane covered?
3. **Exclusions:** attack traffic, customer misconfigs, maintenance, third-party dependencies?
4. **Remedies:** service credits, escalations, exit rights, data return, incident notices?
5. **Support:** response targets and authority to trigger emergency actions mid-attack?
6. **Resilience:** multi-AZ/region, control-plane outage behavior, key/cert renewals?
7. **Evidence:** audit/log exports, retention, forensic holds, data deletion?

## 11. New Dependencies: Provider Control Plane, Connectivity, and Identity

### 11.1. Managed Solutions Must Survive Control-Plane Outages

Evaluate separately:

- **Data plane failure:** traffic drops or inspection halts.
- **Control plane failure:** cannot update rules/DNS/certs/identities, though existing data planes may keep running.
- **Management plane failure:** dashboards/APIs/SSO unreachable; cannot inspect or intervene.
- **Logging/telemetry failure:** traffic runs while SOC goes blind.
- **Billing/quota suspension:** resources throttled or policies altered per contract terms.

A “multi-region” service claim does not guarantee **control planes, audit exports, and identity providers** are equally multi-region or independent.

### 11.2. Dependency Map

~~~mermaid
flowchart TD
    USER["Clients"] --> DNS["Authoritative DNS"]
    DNS --> EDGE["Managed edge / WAF / DDoS"]
    EDGE --> ORIGIN["Customer origin"]
    OPS["Customer security team"] --> SSO["SSO/MFA"]
    SSO --> CP["Provider control plane"]
    CP -. "Rules and cert changes" .-> EDGE
    EDGE -. "Telemetry" .-> LOG["Managed log platform"]
    LOG --> SOC["SOC / incident response"]
    ORIGIN --> DB["Backend and data"]
~~~

If your Identity Provider fails and ops cannot log into the vendor console right when an emergency WAF rule is needed, outages compound. Design **break-glass access** that both exists and stays locked down (hardware MFA, scoped approvals, immutable audits)—never an unmonitored shared-admin password.

### 11.3. Failure-Mode Matrix

| Failure | Possible impact | Required evidence/tests |
|---|---|---|
| Provider edge region down | Route failover, latency/outage | Multi-vantage synthetic probes, region cutover tabletop |
| Control plane/API down | Rules frozen, cert rotations stall | Read-only status + change-freeze runbooks |
| SSO federation down | Team locked out of console | Audited break-glass drills |
| Log export pipeline down | Blind forensics/compliance gap | Freshness/no-data alerts and buffering plans |
| Managed CA renewal fails | Expired certs trigger TLS outages | Served-cert expiry & renewal-failure alerts |
| Quota/rate limit hit | Requests/detections/logs drop or incur overages | Controlled capacity estimates, overage alarms |
| Regional data-residency drift | Compliance breach | Contracts, region configs, data-location proof |
| Provider config compromise | Overbroad rules, altered routes/certs | IaC drift detection, immutable audits, scoped roles |
| Wrong DNS delegation | Users fail resolution despite healthy edge | DNS integrity monitoring, rollback procedures |
| Provider termination/term change | Insufficient migration runway | Tested export/exit plans, notice periods |

**Never blame the entire provider from one client timeout.** Check DNS, proxies, firewalls, origins, identities, routes, and independent probes to isolate the fault domain.

## 12. Observability and Audit Rights as Selection Criteria

### 12.1. Minimum Signals Needed

For WAFs/firewalls:

- Source/destination zones or identities where available, ALLOW/DENY actions, rule IDs, policy versions, UTC timestamps.
- Traffic counts/bytes/requests, blocked vs. allowed, false-positive signals, config-change audits.
- Session/NAT/flow mappings if tracing endpoints over time.

For DNS:

- Query health/latency/rcodes, zone/delegation changes, DNSSEC validation/serving context.
- Tenant/purpose-scoped logs, masking raw query names if they carry personal data.

For ZTNA/VPN:

- User/device identities, connection/session IDs, policy decisions, accessed resources.
- MFA/device posture evidence and revocation outcomes.

For IDS/IPS/SOC:

- Detection provenance, sensor modes, confidence, rule/signature versions, actual enforcement actions.
- Triage/escalation timestamps, ticket owners, incident dispositions, evidence retention.

### 12.2. Telemetry Often Drops Right When Attacks Hit

During DDoS/HTTP floods or provider outages, logs face **sampling, rate limits, ingest lag, or dropped events**. Never read “0 alerts” as clean traffic if collectors died. Require:

1. Dedicated **no-data/heartbeat** alerts.
2. Explicit **sampling semantics** and pre-sampling totals.
3. **Raw exports or forensics access** during incident windows.
4. **UTC timestamps, timezones, request IDs, and control versions**.
5. IR-aligned retention and restricted access for sensitive fields.

### 12.3. Controlling Plaintext Exposure

A managed WAF/SWG/TLS inspection service terminates TLS and views HTTP headers/bodies—creating a **new trust boundary** exposed to logging cookies, bearer tokens, and PII. During evaluation:

- Specify exactly which data gets inspected, logged, sampled, and shared with sub-processors.
- Verify **encryption at rest/in transit, key custody, RBAC, and tenant isolation**.
- Define **redaction, data minimization, retention, and legal holds**.
- Never perform unauthorized interception, strip certificate pinning, or skip server identity checks.
- Where plaintext is unneeded, favor metadata/endpoint telemetry and privacy-preserving policies.

### 12.4. Verify Controls Independently from Both Sides

Suppose a managed WAF boasts 1,000 blocked requests while valid users cannot check out. SOC must cross-check **synthetic client success, WAF rule IDs, origin app errors, and sampled requests**—never treating high block counts as automatic success.

On out-of-band IDS, `alert count` **does not mean packets dropped**. In DDoS mitigation, `clean traffic passed` does not prove frontend TLS certs or backend apps remain responsive.

## 13. Managed Firewalls and Segmentation: When to Rent?

### 13.1. Options

- **Self-managed virtual/physical firewalls:** internal team installs, patches, scales, and manages rules.
- **Cloud-native managed firewalls:** cloud runs enforcement service; customer writes policies/rules/routes.
- **Provider-managed appliances:** MSP/MSSP operates firewall appliances under contract.
- **Distributed host/CNI policies:** per-workload/Pod policies, optionally aided by managed orchestration.

### 13.2. Where Managed Excels

Managed firewalls shine for **cloud-network autoscaling, appliance-free patching, centralized inspection, multi-AZ deployment, and API/IaC integration**. Yet verify:

1. **Topology/route insertion:** do all required paths genuinely traverse the firewall?
2. **East–west vs. north–south:** does it observe lateral traffic or only Internet egress?
3. **Stateful semantics:** do already-established sessions obey updated rules?
4. **NAT/routing:** are source identity/port mappings obscured or logged separately?
5. **IPv6, UDP/QUIC, VPN, private links:** is coverage equal to IPv4/TCP?
6. **PPS/conntrack/throughput:** limits often hit before raw bps capacity.
7. **Failover/fail-open/closed:** how does traffic behave if managed enforcement drops?
8. **Rule-change rollback:** who deploys emergency fixes, with diffs/audits?

### 13.3. Where Self-Managed/Hybrid Wins

Environments with **niche OT protocols, air-gapped internal networks, mandatory taps/PCAPs, deterministic low-latency paths, or deep in-house firewall teams** often gain greater control self-managed or hybrid.

**Never replace full segmentation design with a single managed firewall.** If subnets/Pods inside a trust zone talk freely, a perimeter firewall will not stop lateral movement.

### 13.4. Decision Tests

| Test | Authorized source → target | Expected |
|---|---|---|
| Positive user path | Approved client → API | ALLOW, TLS and app success |
| Negative lateral path | Unauthorized workload → DB | DENY at exact policy point |
| IPv6 parity | Unauthorized IPv6 client → protected service | DENY per intent |
| Egress restriction | Restricted subnet → unapproved target | DENY with rule/flow evidence |
| Failure mode | Tabletop/sandbox provider edge down | Behavior/rollback matches requirements |
| Auditability | Policy edit → event/log export | Complete operator, policy version, timestamp |

Run tests in lab/canary/approved maintenance—never trigger production outages just to prove a test case.

## 14. Managed WAF, Bot Protection, and API Security

### 14.1. Why Many Teams Pick Managed WAF

WAFs need **rapid tuning around app routes, updated signature sets, surge scaling, and false-positive management**. Managed WAF fits when:

- Public apps span frequent releases/frameworks with complex traffic.
- Teams lack 24/7 WAF rule tuning and L7 DDoS triage staff.
- Edge/CDN PoPs deliver measurable latency/availability wins.
- API policies, JWT checks, rate limits, or bot signals match **exact requirements**.

Never assume a WAF fixes broken authorization, insecure deserialization, business-logic abuse, or insider misuse. WAFs are **supplemental controls**, never substitutes for secure code/APIs, identity, and least privilege.

### 14.2. Analyzing Trust Boundaries at TLS Termination

~~~mermaid
flowchart LR
    CLIENT["Public client"] -->|"HTTPS session A"| WAF["Managed WAF / CDN"]
    WAF -->|"Origin TLS session B"| API["Customer ingress and API"]
    API --> APP["Application authentication/authorization"]
    AUTH["Customer IAM"] -. "Scoped admin and service tokens" .-> WAF
    SOC["Customer SOC"] -. "Rules, logs and exception review" .-> WAF
~~~

Inspect **edge plaintext reading**, logged secrets/headers, PII handling, TLS cert/private-key custody, inspection exclusions, and strict **edge → origin** validation. If a WAF is pristine yet the origin remains publicly reachable directly, attackers bypass the WAF effortlessly.

### 14.3. Managed Rule Tuning Belongs in Workflows

- Every rule/exception needs an **owner, scope, rationale, test evidence, and expiry/TTL**.
- Roll out in canary or monitor-only before blocking whenever feasible.
- Run positive tests for valid users and negative tests for bad request samples in lab.
- Track 403/429s, block actions, and **user impact**—never treat block counts as the sole KPI.
- Alert if **origin request rates diverge from edge rates** or direct-origin hits appear.

### 14.4. When Self-Managed Is Better

For private-network apps, low volume, highly bespoke API rules, strong AppSec teams, or steep per-request/log fees without global edge needs, self-managed reverse proxies/WAFs can win—provided you sustain **patching, rule feeds, HA, ownership, and emergency response**.

### 14.5. Specific Takeaway for WAFs

Pick managed when it cuts **ops/tuning/scaling risk** with **proven end-to-end effectiveness**—not just “AI-powered” branding. Make vendors prove real app scenarios rather than cherry-picked demo traffic.

## 15. Managed DDoS Mitigation: Capacity Advantages Do Not Erase Design Risks

### 15.1. DDoS Requires Multi-Layer Thinking

- **L3/L4 volumetric:** bandwidth/pps, reflection/amplification, SYN/UDP floods.
- **L7:** HTTP/API floods, expensive routes, bots, cache-busting.
- **Control-plane/identity exhaustion:** logins, rate limiters, session creation, backend dependencies.

Large DDoS vendors absorb floods better than small sites, yet check **coverage, upstream paths, integration, activation times, mitigation behavior, and app false positives**.

### 15.2. When Managed DDoS Usually Takes Priority

For public Internet services, once a flood saturates a site's ingress circuit, **an on-prem appliance behind that link cannot save a clogged pipe**. Upstream/edge mitigation belongs in the design, often via a provider-managed service.

Verify whether traffic **truly routes through the mitigation network** or attackers can hit origin IPs/alternate ISPs directly. Bypass routes render edge scrubbing useless even while vendor dashboards look healthy.

### 15.3. Design Pattern to Verify

~~~text
Internet
  |
  v
Provider edge mitigation
  |
  +--> Clean traffic via approved connection
             |
             v
      Customer origin (protected ingress)
             |
             +--> App / API / dependency

Unprotected direct-to-origin path:
  MUST be blocked unless explicitly approved
~~~

Key decision factors:

1. **Traffic steering:** DNS, BGP, tunnels, or cloud integration depending on service.
2. **Time to mitigate:** detection, escalation, always-on vs. on-demand routing.
3. **False positives:** do legitimate clients stay served?
4. **Capacity and quotas:** contract limits, overages, protected IPs, network caps.
5. **App health:** edge mitigation green does not prove APIs/business flows work.
6. **Incident support:** who toggles modes, injects IOCs/rules, and rolls back?
7. **Visibility:** offered upstream traffic, dropped/allowed splits, clean throughput, attack timelines.

### 15.4. Never Run DIY Stress Tests Over the Public Internet

DDoS tests generally require **provider-sanctioned exercises** or scoped lab traffic generators—never unapproved floods against production, public IPs, or third parties. ADRs can rely on **capacity proof, contracts, vendor exercise reports, and controlled functional checks** without staging live public floods.

### 15.5. Managed or Hybrid?

A common pattern is **upstream managed volumetric scrubbing + customer-owned app rate limiting/WAF + origin access controls**. It splits layers cleanly: providers supply capacity while the org supplies business context and authorization. Manage rule conflicts and ensure cross-layer log correlation.

## 16. Managed DNS and DNS Security: Separate Authoritative, Recursive, and Filtering

### 16.1. Three Distinct Services

| Type | Function | Managed decision drivers |
|---|---|---|
| **Authoritative DNS** | Serves records for corporate zones | Global availability, anycast, DNSSEC, automation, delegation |
| **Recursive resolver** | Resolves queries for clients | Privacy, caching, validation, resolver placement |
| **DNS security/filtering** | Policies to block/sinkhole/monitor domains | Device/user identity, policy controls, threat intel, logs |

These are **different trust boundaries**. Managed authoritative DNS never stops employees from visiting phishing sites; DNS filtering never guarantees public zone delegation works.

### 16.2. When Managed Authoritative DNS Fits

Multiple zones/regions, high availability, API/IaC integration, cert challenges, and geo/health routing favor managed DNS. Yet verify:

- **Registrar/account takeover defenses**, domain locks, MFA, change approvals, DNSSEC lifecycles.
- **Zone export** rights, record portability, TTL edits/negative caching, rollback.
- SOA/NS/delegation drift and recovery when control planes drop.
- Multi-provider DNS if chosen needs **record sync, DNSSEC signing consistency, and testing**—never assume two vendors hold identical zones automatically.

### 16.3. When Managed Recursive/Filtering Fits

Organizations with distributed endpoints, remote work, diverse devices, and **device/user/identity** policy needs benefit from managed DNS security. Verify:

- Are endpoints using the resolver, or bypassing via external browser/OS DoH/DoT?
- Do split-horizon/private domains and VPN routing resolve accurately?
- Do IPv4/IPv6 resolver paths, failover, and captive portals work?
- Do false positives break apps, updaters, or medical/OT devices?
- Where are sensitive query logs stored and who views them?
- Can apps bypass DNS blocks via IP literals, cached entries, or non-DNS channels?

### 16.4. When Self-Managed Warrants Consideration

**Air-gapped/OT** internals, complex private split-horizon setups, custom DNS policies, strict data residency, or seasoned DNS ops teams. Self-managed still requires **DNSSEC validation, patching, logging, capacity, cache-poisoning defenses, and HA**; a single DNS VM is a glaring SPOF.

### 16.5. Test Beyond NXDOMAIN

**Valid queries** must resolve accurately per TTL and DNSSEC policy; **blocked domains** must return product-expected verdicts (NXDOMAIN, REFUSED, sinkhole/block page, etc.). Never treat every `NXDOMAIN` as a policy block—the domain might genuinely not exist.

## 17. Managed PKI and Certificate Lifecycles

### 17.1. PKI Layers

- **Public cert issuance/renewal:** public CAs, ACME/cert managers.
- **Private CA:** issuing certs to workloads, devices, mTLS identities.
- **Key management/HSM:** generating/storing private keys, signing, rotation.
- **Certificate deployment:** LBs/ingresses, service meshes, VPN appliances, endpoints.
- **Trust distribution:** browser/OS/Java/IoT root stores, policies, revocation.

Managed issuance **cuts renewal outages**, yet never replaces **SAN/hostname validation, origin TLS verification, client truststores, key custody, or CA trust governance**.

### 17.2. When to Pick Managed PKI

Shortlist when managing many certs/short-lived workload identities requiring rotation automation, issuance audits, CA availability, and fleet tracking. Even with a managed private CA, the org must:

1. Define **who gets certificates for which names/identities**.
2. Control enrollment auth, templates/EKUs, SANs, issuance approvals.
3. Govern **client CA root trust**—never blindly trust every cert from a shared CA for every service.
4. Confirm **private-key exportability**, provider access, HSM boundaries, backups/DR.
5. Prepare revocation/expiry/issuer-rotation and OCSP/CRL availability.
6. Maintain logs and key-compromise incident playbooks.

### 17.3. When Self-Managed PKI or Hybrid Fits

If mandates require **offline root CAs, sovereign key custody, dedicated HSMs, or specialized cert profiles**, keep offline/self-managed roots while using managed intermediates/issuance for workloads. Remember trust splits add complexity: who signs, revokes, backs up keys, and manages trust overlaps on root rotation?

**Never hand all CA private keys to a vendor purely for API convenience** without checking legal, key-custody, and exit-revocation impacts.

### 17.4. Operational Tests

- Issuance succeeds solely for vetted identities; unauthorized CSRs fail.
- Correct `SAN`, `EKU`, validity periods, and certificate policies.
- TLS endpoints **actually serve the new cert**, not just hold it in a vault.
- Client truststores/Java/mesh identities validate chains properly.
- Pilot rotations incur zero SLO-breaching downtime.
- Renewal/control-plane outages have **expiry/continuity fallbacks**.
- Revocation/retire/IR flows stop old credentials from exceeding policy.

## 18. Managed VPN, ZTNA, and SASE/SSE

### 18.1. Distinguish Network Access from Application Access

**VPNs** typically build network tunnels or IP paths. **ZTNA** binds app access to identity, device posture, and policy context rather than dropping users onto broad networks. **SSE/SASE** bundles multiple access/security tools; **marketing labels never guarantee** individual controls are configured safely.

### 18.2. Where Managed Access Services Help

- Distributed remote workforces across countries, managed/unmanaged gear, and contractors.
- Internal teams prefer not running 24/7 VPN gateways/PoPs, patching, licensing, and capacity.
- Need centralized IdP, MFA, device posture, conditional access, and per-app policies.
- Private apps span multi-cloud, branches, and on-prem needing uniform access controls.

Still evaluate **network paths, last-mile latency, tunnel overhead, split/always-on rules, DNS routing, IPv6, client compatibility, and agent update lifecycles**.

### 18.3. What Managed Access Does Not Solve Automatically

| Risk | Action required |
|---|---|
| Stolen identity/session | MFA, phishing-resistant factors where appropriate, session revocation, detection |
| Overbroad app policy | Resource/action least privilege; entitlement reviews |
| Compromised device | Device posture/EDR, managed vs. unmanaged policies |
| Alternate direct path | Firewalls/segmentation preventing VPN/ZTNA bypass |
| Broken split-horizon DNS | Resolver routing, private names, DoH/IPv6 coverage |
| Control-plane outage | Session continuity behavior, break-glass, recovery plans |
| Privacy/location data | Data minimization, log access controls, data-residency terms |
| Legacy OT/industrial protocols | Vendor support, latency, protocol and safety assessments |

### 18.4. Test Matrix

1. Authorized user + compliant device → **only entitled app**: ALLOW.
2. Same user → unentitled app: DENY.
3. Revoked user/device credential → loses access per session policy, including active sessions if required.
4. Direct-to-app IP skipping access broker → DENY outside approved bypasses.
5. IPv6/secondary NIC/split tunnel opens no out-of-policy private network path.
6. IdP/control-plane outage → behaves per fail-closed or continuity policy.
7. Real-location latency/time-to-connect meets SLOs.

**VPN tunnel up does not mean apps work.** Monitor identity-aware synthetic journeys, not just gateway heartbeats.

### 18.5. When Self-Managed VPN Fits

With stable user bases, fixed sites, experienced ops staff, and strict network isolation/sovereign key needs, self-managed VPNs can excel—provided you sustain **key lifecycles, MFA, patching, HA, client rollouts, tunnel routes, and on-call**. Never leave an unpatched legacy VPN concentrator running just because it sits “on-prem.”

## 19. Managed IDS/IPS, SOC, and Telemetry/SIEM

### 19.1. Detection vs. Prevention

- **Out-of-band IDS** detects and alerts; it never blocks packets on its own.
- **Inline IPS** can block/drop/reject per policy and mode.
- **SOC/MSSP** analyzes, correlates, escalates, and occasionally contains if delegated authority.
- **SIEM/log platforms** ingest/search/correlate events; alerts fail if log sources go missing.

An MSSP running a 24/7 SOC without firewall write access **cannot promise 5-minute attack blocking** without pre-built integrations, approved runbooks, and responsive internal approvers.

### 19.2. When Managed SOC/IDS Appeals

- High alert volumes without 24/7 internal analysts.
- Need threat intel, detection engineering, and triage expertise.
- Diverse telemetry across cloud, endpoints, firewalls, DNS, IAM, and VPNs.
- Need standardized incident handling, severity tiers, and escalation.

Demand **exact service definitions**: use-case counts, covered assets/log sources, shift hours, detection engineering, triage, proactive hunting, IR support, raw evidence access, and data storage locations.

### 19.3. Incident RACI

| Activity | Outsourced MSSP/SOC | Internal team/owner |
|---|---|---|
| Receive/deduplicate events | May hold primary execution | Verifies source/log coverage |
| Triage and severity | Can execute | Supplies business context; accepts severity/escalation |
| Containment proposal | Recommends actions and IOCs | Approves risk and production impact |
| Execute firewall/EDR action | Only if explicitly authorized | Owns efficacy verification and rollback |
| Preserve forensic evidence | Per contract/scope | Governs privacy/legal hold, chain of custody |
| Recovery/rebuild | May assist | System/app owner decides and executes |
| Post-incident improvements | Suggests detection updates | Finalizes risk treatment, owners, and budgets |

This illustrates one split; contracts must pin down **named duty roles, escalation timers, and emergency interaction rights**.

### 19.4. Rarely Asked Technical Questions

1. Does the provider ingest **raw logs** or only vendor-normalized events? Are key fields like NAT ports, process IDs, or rule IDs dropped?
2. Can detection logic be **reviewed/exported/tested**, or is it a black box?
3. Does data retention cover typical incident dwell times? Are there sampling/ingest lags?
4. Does alert “resolved” mean the threat was remediated or merely the ticket closed?
5. Are drills run to measure **TTD/notification/escalation/containment**?
6. How does the vendor protect **customer logs holding PII/secrets** and enforce tenant isolation?
7. On exit, do we receive **full log exports, detection rules, and playbooks** needed to keep running?

### 19.5. Never Judge a SOC by Alert Volume Alone

Floods of alerts aren't good; alert fatigue and false positives slow real response. Measure **coverage, actionable detections, time-to-detect, response outcomes, false-negative gaps, business impact, and missing telemetry**. The organization always owns its threat model and asset priorities.

## 20. Cloud Networks, Kubernetes, Service Mesh, and Wireless: Hybrid Is Often Practical

### 20.1. Cloud Networking and Managed Kubernetes

Cloud providers typically run physical fabrics and offer VPCs/VNets, managed LBs/NATs, DNS, or Kubernetes control planes. Yet customers still own **subnets, routes, network ACLs/security groups, identities, endpoint configs, NetworkPolicy semantics, and workloads** per service.

**A managed Kubernetes control plane does not make the cluster secure by default**: node images, CNIs, Pod identities, admission controls, service mesh mTLS, secrets, ingresses, and logging often remain customer-managed or require add-ons.

### 20.2. When to Favor Managed Controls

Managed controls work well when **declarative APIs, autoscaling, regional availability, platform identity integration, supported CNI/mesh capabilities, and upgrade tooling** demonstrably cut operational load. Conversely, custom dataplane kernel modules, nonstandard CNIs, offline root CAs, deterministic latency, or node-level packet captures may warrant self-managed or tailored hybrid models.

### 20.3. Service Mesh mTLS

A managed service mesh automates **workload cert rotation, proxy lifecycles, mTLS policies, and telemetry**. Still:

- Pods may fall back to **plaintext** under permissive modes; verify live behavior.
- `NetworkPolicy` **allow rules union additively**, so one narrow deny never overrides another allow.
- Valid workload identity **does not authorize every operation**; app-level authorization remains essential.
- Sidecars/ambient dataplanes add CPU/memory/latency costs, failure domains, and version skew.
- Providers run control planes while customers may still patch ingress gateways, proxies, or nodes.

### 20.4. Managed Wireless Security

Managed WLAN/controllers ease AP firmware, RF tuning, RADIUS hooks, and fleet inventories. Yet organizations must still govern:

- WPA2/3-Enterprise/802.1X, credential/cert lifecycles, and NAC policies.
- Guest/corporate/IoT segmentation, VLANs, mDNS/Bonjour exceptions.
- Rogue AP detection and site-specific RF/coverage gaps.
- Cloud controller outages, local survivability, captive portal behavior.
- Location/privacy telemetry and admin roles.

Cloud-managed APs still open **guest-to-corporate lateral paths** if VLAN/firewall rules are wrong. Physical RF coverage/safety and endpoint trust cannot be fully outsourced.

### 20.5. OT/Air-Gapped Systems

In OT/critical infrastructure, safety mandates, deterministic timing, proprietary vendor protocols, and strict outage windows often favor **local self-managed enforcement or hybrid** over cloud-only inline paths. For managed monitoring, prefer **passive sensors, local buffering, one-way transfers/controlled boundaries, and vendor safety playbooks**—never insert inline proxies into control loops without safety sign-off.

Never equate **“air-gapped”** with zero risk: removable media, maintenance laptops, vendor remote paths, and config drift remain vectors. Still, offline requirements act as hard gates disqualifying most cloud-reliant SaaS tools.

## 21. Governance, Compliance, and Cross-Border Data

### 21.1. Data Residency Is More Than Picking One Region

With managed services, data can surface across:

- **Data plane:** HTTP bodies/headers, packet metadata, DNS queries, VPN flows.
- **Logs/telemetry:** request IDs, user IDs, IPs, URLs, error payloads.
- **Backups/DR:** replicas, cold archives, snapshots, DR sites.
- **Support/ticketing:** diagnostic bundles sent to vendor support in other regions.
- **Control plane/analytics:** configs, metadata, metrics, threat-intel processing.
- **Sub-processors:** downstream vendors contracted by the provider.

Selecting `Region A` for the data plane **never proves all logs, backups, and support sessions stay in Region A**. Map full data flows, contracts, vendor disclosures, and evidence. **Legal compliance always depends on jurisdiction, data class, and current law**; legal/compliance teams must validate active rules rather than applying generic boilerplate.

### 21.2. Due Diligence Evidence

| Topic | Question | Evidence to review |
|---|---|---|
| Shared responsibility | Who configures, patches, monitors, responds? | Service scope/RACI |
| Audits and certifications | Which controls were audited and for what period? | SOC reports/ISO certs matching exact scope |
| Data access | Can vendor staff view tenants/logs/keys? | RBAC/PAM/support access policies |
| Encryption and keys | Who holds/rotates/revokes private keys and backup keys? | Architecture/key-custody docs |
| Data processing | Where are logs/packets stored and for how long? | DPA, retention schedules, sub-processor lists |
| Incident notification | Timelines and channels for breach/incident notices? | Contract clauses, escalation paths |
| DR/security testing | Are failovers and vuln management proven? | Redacted audit/exercise reports, test evidence |
| Export/exit | How are policies/logs/configs exported and data wiped? | Export APIs/docs, deletion attestations |

A provider's general compliance certificate **never proves your tenant enabled logging, MFA, encryption, least privilege, or segmentation properly**. Collect **customer-side control evidence**.

### 21.3. Governing Metadata and Plaintext Access

Even without HTTP decryption, DNS queries, flow records, connection timing, and IPs can be sensitive in context. Define:

- Collection purpose, data minimization, masking/pseudonymization.
- Access policies, log reviews, retention, incident holds.
- User/tenant rights and lawful data-request handling.
- Encrypted transport and key management.
- Vendor support access limits, approvals, and audit trails.

Never accept “our service stores no data” without checking **default logs, abuse detection, analytics, and support diagnostics**.

### 21.4. Approving Residual Risk

Zero-risk options do not exist. ADRs should state **residual risks, likelihood/impact per org methodology, owners, mitigations, and review dates**. Risk acceptance must be signed by **authorized business-risk bearers**, not solely engineers drawing diagrams.

## 22. Contracts and Operations: Demand Testable Terms

### 22.1. Contracts Must Match Operating Models

A “24/7 managed security” contract invites confusion unless it specifies:

- Who receives an alert at 02:00, and response time **in exact units**?
- Who calls/escalates when severity rises?
- Who edits firewall/WAF rules, revokes certs, or isolates endpoints?
- If the vendor proposes a breaking change, who approves and rolls back?
- If SIEM logs drop, who restores chain of custody?
- If a vendor account is breached, who cuts access and notifies?
- If one vendor region drops, is there a traffic-steering runbook?

### 22.2. Activity-Level RACI

In RACI, **R** = Responsible, **A** = Accountable, **C** = Consulted, **I** = Informed. Each activity needs **one unambiguous A** so teams don't assume the other side owns it.

| Activity | Customer security | Customer platform/app | Provider |
|---|---|---|---|
| Define security goals/risk acceptance | **A** | C | C |
| Configure app-specific WAF policies | A | **R** | C/R per contract |
| Patch managed WAF infrastructure | I | I | **A/R** |
| Monitor user-visible app SLIs | A | **R** | C |
| Respond to provider platform incidents | C | I | **A/R** |
| Approve production firewall exceptions | **A** | C | R if delegated |
| Preserve managed logs for IR | **A** | I | R per agreement |
| Certificate issuance/rotation | A | R | R for managed portions |
| Verify end-to-end authorization | A | **R** | C |
| Plan/test vendor exit | **A** | **R** | C/R for exports |

This table is a study model: prior to signing, **tailor duties and permissions**. A third party cannot execute changes without granted roles/permissions.

### 22.3. Clauses Worth Requesting

1. **Detailed scope:** regions, devices, protected endpoints, protocols/versions, performance caps.
2. **SLA definitions:** data/control planes, measurement rules, exclusions, service credits.
3. **Incident notices:** categories, deadlines, escalation, breach obligations.
4. **Data ownership/access:** raw logs, policy configs, evidence exports, retention/legal holds.
5. **Security commitments:** vuln handling, patch SLAs, sub-processors, secure access.
6. **Change management:** planned maintenance, emergency update rights, rollback duties.
7. **Cost protections:** quota visibility, burst/overage caps, renewal terms.
8. **Exit rights:** export formats, transition support, deletion, key destruction, notice windows.
9. **Dispute/review:** audit rights, service reviews, modifiable controls.

Never assume a vendor accepts every clause: engage **legal/procurement reviews** and weigh trade-offs if terms are non-negotiable.

## 23. Lock-In and Exit Strategy: Design Before You Need to Leave

### 23.1. Types of Lock-In

| Type | Example | Mitigation |
|---|---|---|
| **Policy language** | WAF rules/detections locked in proprietary DSLs | Standardize policy intent, independent test suites |
| **Control-plane API** | IaC resources unmappable to other vendors | Abstraction/adapters and versioned IaC |
| **Data/logging** | Restricted exports, proprietary field schemas | Normalize logs in customer-owned pipelines |
| **Identity** | User/device/service IDs understood only by vendor | Federation, standard identity mapping, exports |
| **Network routing** | Proprietary tunnels, vendor-specific DNS steering | Document failover and alternate links |
| **PKI/keys** | Non-exportable keys or private CA trust | Explicit key-custody choices, planned reissuance/overlaps |
| **Operational knowledge** | SOPs/change runbooks live solely with vendor | Customer-owned runbooks, drills, joint reviews |
| **Commercial** | Minimum commits/multi-year lock/exit penalties | Contract negotiation and reserve budgets |

Lock-in isn't inherently evil: tight integration boosts reliability and security. Yet **integration value must outweigh lost switching agility**, documented clearly in the ADR.

### 23.2. Minimum Exit Plan

~~~mermaid
flowchart TD
    A["Define policy and data portability requirements"] --> B["Keep tested exports / normalized schema"]
    B --> C["Build target provider or self-managed equivalent"]
    C --> D["Pilot parallel route and compare decisions"]
    D --> E{"Security and SLO equivalence?"}
    E -- "No" --> FIX["Fix policy/telemetry/identity gaps"]
    FIX --> D
    E -- "Yes" --> F["Approved cutover with rollback"]
    F --> G["Revoke vendor access, rotate credentials"]
    G --> H["Confirm data deletion, retention and evidence custody"]
~~~

### 23.3. Answer “What Exactly Moves?”

For managed WAFs:

- Domain/DNS delegation, certs/CAs, edge-to-origin trust, routes/allowlists.
- Rules, exceptions, rate limits, bot policies, false-positive regressions.
- Logs/indicators, incident history, alert hooks, billing/cutover.

For managed SOC/SIEM:

- Log sources/collectors, normalization, detection rules, dashboards/playbooks.
- Case records, chain of custody, legal holds, retention, query/export APIs.
- Analyst escalation contacts, service roles, SSO.

For managed PKI:

- Root/intermediate trust, issuance policies, key custody, certificate inventories.
- Client truststore migrations, revocation, trust-overlap windows, reissuance plans.
- TLS/mTLS app reconfigs, cert expirations, rollback.

### 23.4. Risks of “Dual Run”

Running two WAF/DNS/identity systems concurrently risks **policy divergence, double logging/billing, cert mismatches, and race conditions**. Dual runs require clear **scope, decision authority, and cutover criteria**; never let two policy engines mutate the same route simultaneously.

### 23.5. Exit Rehearsal

To prove real portability, test in a lab:

1. Export an authorized policy bundle.
2. Deploy to an alternate target **without production secrets**.
3. Compare ALLOW/DENY results against regression suites.
4. Reconstruct log schemas/correlation IDs.
5. Verify DNS/TLS/app success and rollback.
6. Log time/cost/data gaps and assign gap owners.

If migration fails even on one sample app, **“having an export API” is not proof you can leave the vendor**.

## 24. Architecture Decision Record (ADR) Template

An ADR is an auditable record explaining **why an option was chosen**, never a vendor sales brochure.

### 24.1. Suggested Structure

~~~markdown
# ADR-NETSEC-009: Managed WAF for Public API (Example)

## Status
PROPOSED — unapproved, not a production decision.

## Context
- Service: public API, multi-region, strict user-facing SLOs.
- Risks: HTTP abuse, false-positive blocks, L7 DDoS, origin bypass.
- Constraints: latency, privacy, authorized regions, incident logging.

## Options
1. Self-managed ingress WAF + internal on-call.
2. Managed edge WAF + private origin protections.
3. Hybrid edge WAF + app authorization/rate-limit controls.

## Hard Gates
- Data/location/access policy: PENDING.
- Origin TLS identity and bypass prevention: PENDING.
- Audit logs with rule IDs and export: PENDING.
- Rollback/DR and service continuity: PENDING.

## Evidence
- Pilot test IDs and positive/negative outcomes: PENDING.
- 3-year TCO sensitivity: PENDING.
- Vendor contract/RACI review: PENDING.

## Proposed Decision
Conditional shortlist; do not go live until hard gates PASS.

## Consequences
- Gains: edge capacity, managed rule feed, simpler patching.
- Costs/risks: TLS termination at provider, per-request pricing,
  correlated provider outage, false positives, API and policy lock-in.

## Owners / Review
- Security owner, application owner, platform owner.
- Review post-pilot, at renewal, and after material incidents.
~~~

### 24.2. Five Things an ADR Must Clarify

1. **Which assumptions could break?** E.g., traffic growth, latency, vendor visibility.
2. **Which evidence would reverse the decision?** Gate fails, TCO overruns, missing log exports.
3. **Which options were rejected and why?** No strawmen.
4. **Who bears residual risk?** Named approvers, review dates, mitigations.
5. **How do we reverse the decision?** Explicit rollback and exit paths.

### 24.3. Update Rules

An ADR is never permanent when:

- Services add regions, sensitive data, or new customer tiers.
- Threat landscapes or risk appetites shift.
- Providers change scope, ownership, pricing, or policies.
- An outage/incident invalidates assumptions.
- New managed capabilities emerge or internal teams mature.

Instead of overwriting history, write a **revision/superseding ADR** linking evidence so auditors understand choices at each point in time.

## 25. Case Study 1 — Public Commerce API: Managed WAF/DDoS or Self-Managed?

### 25.1. Hypothetical Context

A commerce platform runs a multi-region public API. Traffic spikes sharply during promos; internal ops has two infra engineers and lacks dedicated WAF rule maintainers or DDoS responders. Prior incidents saturated the origin uplink. The company needs login, checkout, and API defenses alongside **privacy and strict TLS verification**.

**Illustrative** specs:

~~~text
Service: commerce-api.example.test (simulated)
Traffic profile: highly variable, major seasonal peaks
Threat concerns: volumetric DDoS + L7 abuse + checkout bot traffic
Business SLI: eligible checkout success and p99 latency
Current on-call: limited, no dedicated DDoS upstream capacity
Origin: cloud private subnet with public ingress to be restricted
Compliance: logs must be restricted and exportable
Decision deadline: after controlled pilot, not today
~~~

### 25.2. Comparing Options

| Option | Pros | Risks |
|---|---|---|
| Self-managed WAF at origin | App-specific tuning/control; potential lower per-req fees | Cannot save saturated uplink under volumetric DDoS; heavy ops burden |
| Managed edge WAF/DDoS | Upstream capacity, edge PoPs, vendor patching/feeds | TLS termination trust, false positives, origin bypass, usage fees |
| Hybrid: managed edge + private origin/app controls | Provider absorbs edge floods; customer retains authz/business rules | Must coordinate two control planes, log correlation, policy tests |

### 25.3. Pre-Pilot Hard Gates

1. Allowed data regions / log retention / vendor support access meet privacy mandates.
2. Edge→origin **strict cert and hostname validation**—never disabled for private CAs.
3. Origin accepts traffic solely via **approved paths**, blocking public direct bypasses.
4. WAF rules and blocks record **rule IDs, UTC times, and export/APIs** for forensics.
5. Emergency rule disable/rollback workflow includes **owner + audit + TTL**.
6. Contractual cost ceilings/overage visibility and peak capacity terms exist.
7. Service SLOs measure **end-to-end**, not vendor edge status alone.

If any mandatory hard gate FAILS, never approve managed edge by **padding throughput points**.

### 25.4. Pilot Architecture

~~~mermaid
flowchart LR
    USER["Approved clients / synthetic probes"] --> EDGE["Managed DDoS + WAF edge"]
    EDGE --> ORIGIN["Restricted origin ingress"]
    ORIGIN --> APP["App authn/authz + rate limits"]
    EDGE -. "Rule IDs + clean/blocked metrics" .-> SOC["Customer SOC"]
    APP -. "Success/error/latency" .-> SOC
    DNS["Managed DNS or current resolver"] --> EDGE
~~~

Measurements needed:

- **Positive:** valid checkout/login/API across regions, IPv4/IPv6, client runtimes.
- **Negative:** unauthorized direct-to-origin, denied admin routes, lab bot/rate-limit samples.
- **TLS:** independent client→edge and edge→origin verification; look past the browser padlock.
- **Performance:** client p95/p99, error/availability rates, origin load under identical valid traffic.
- **Operations:** simulate false-positive blocks, approval/rollback/audit, and vendor escalation.
- **Cost:** requests/log ingest/egress at base + peak—never assume attack traffic is free.

### 25.5. Conditional Decision

If the pilot passes hard gates, managed edge + hybrid controls can be a **sound option** given limited upstream/24×7 internal capacity. Still record:

~~~text
Decision: CONDITIONAL HYBRID (training scenario)
Provider scope: DDoS edge + managed WAF operation
Customer scope: origin protections, app authz, identity, monitoring
Unresolved: contract cost cap and support escalation evidence
Go-live gate: positive/negative TLS+policy tests, log export, rollback drill
Review trigger: major traffic change, false-positive incident, renewal
~~~

**Takeaway:** managed shines when supplying capabilities hard to replicate internally, yet **security outcomes depend on origins, apps, and independent verification**.

## 26. Case Study 2 — OT Plant: Does Managed Cloud Inspection Make Sense?

### 26.1. Hypothetical Context

A factory operates a 24/7 control zone where PLCs/gateways use specialized protocols under tight maintenance windows. A vendor proposes routing **all OT traffic through a cloud security inspection proxy** to raise visibility. OT teams worry about deterministic latency, protocol fidelity, and Internet dependency.

### 26.2. Hard Gates Trump Marketing Features

| Gate | Requirement | Hypothetical outcome for cloud-only inline |
|---|---|---|
| Safety | Zero disruption to control loops | **UNKNOWN/hard to prove** |
| Offline survivability | Keep controlling when Internet drops | **FAIL** if all traffic detours through cloud |
| Protocol fidelity | No mangling industrial traffic | **UNKNOWN** |
| Low latency/jitter | Meet worst-case deterministic bounds | **UNKNOWN** |
| Evidence/privacy | Logs stay inside required zones | **UNKNOWN** |
| OT owner sign-off | Hazard assessment and vendor support | **PENDING** |

Under these conditions, **never choose cloud-only inline** just for high SOC feature scores. Redesign or supply fresh evidence clearing every hard gate.

### 26.3. Viable Hybrid Pattern to Test

~~~mermaid
flowchart LR
    OT["OT devices / PLCs"] --> LOCAL["Local segmentation / OT firewall"]
    LOCAL --> CTRL["Local control servers"]
    LOCAL -. "Passive SPAN/TAP" .-> SEN["Local passive sensor"]
    SEN --> BUF["Approved on-site buffer"]
    BUF -. "Scoped telemetry through approved boundary" .-> SOC["Managed SOC analytics"]
    OTO["OT owner / safety lead"] -. "Approvals and safety review" .-> LOCAL
~~~

Here, **critical control traffic never depends on live cloud inspection**. Local passive sensors or approved OT stacks ship **metadata/event summaries** across a controlled boundary to a managed SOC, verifying isolation, sensitivity, buffering, and failover.

### 26.4. Required Tests

- Control loops gain zero unintended inline dependencies.
- During Internet/SOC outages, devices meet safety rules; local logs buffer within capacity.
- Monitoring **triggers zero active scans** or out-of-scope payloads.
- Out-of-band IDS alerts remain distinct from local firewall enforcement.
- Sensor/service updates require OT safety-lead approval and rollback.
- Management-link data leaks and supply-chain risks stay controlled.

### 26.5. Hypothetical Conclusion

**Self-managed local enforcement + managed SOC for selective telemetry** may fit far better than cloud inline—*if* all hard gates pass. Never treat this as a universal OT template; every plant carries unique hazard analyses, vendor limits, and architectures.

**Lesson:** for safety-critical systems, **offline survivability and physical impact** outweigh subscription cost or signature counts.

## 27. Case Study 3 — SaaS SOC/SIEM with Data Residency and Hard Exit

### 27.1. Hypothetical Context

An organization runs several hundred endpoints, network firewalls, VPNs, and cloud workloads with an internal SOC staffing business hours only. A managed SOC/SIEM is proposed for 24/7 coverage. Logs hold **user identifiers, DNS queries, VPN source IPs, and incident artifacts**; internal rules mandate certain data stay inside approved jurisdictions.

Provider A offers strong detection content without full raw event exports; Provider B supports exports yet routes analytics through unclear regions. Self-managed SIEM gives strong log control yet overwhelms staff.

### 27.2. Evidence Matrix

| Requirement | Provider A | Provider B | Self-managed |
|---|---|---|---|
| 24/7 triage | Proposed, needs verification | Proposed | Currently understaffed |
| Residency/processor map | Needs explicit DPA | **UNKNOWN** for analytics path | Internal control easier |
| Raw log/evidence export | **Insufficient** per premise | Available, needs pilot | Internally owned |
| Rule/detection portability | Proprietary/unknown | Partial mapping | Self-versioned |
| Incident escalations | Undrilled | Undrilled | Clear owners, lacks on-call |
| 3-year worst-case TCO | Uncalculated | Uncalculated | Uncalculated staff growth |

Neither “buy Provider A” nor “self-host is cheaper” is substantiated yet.

### 27.3. Path Forward

1. **Close hard gates:** confirm legal/jurisdiction/processor paths for logs, audits, exports, and retention.
2. Test **minimization/pseudonymization** on customer collectors if lawful and forensically sound.
3. Require **raw exports, detection provenance, case retention/chain of custody**.
4. Maintain a **customer-owned canonical log pipeline** or durable copy per data policy—never let the vendor hold the sole copy.
5. Drill **alert triage → customer notice → authorization → containment → evidence hold**.
6. Model **log growth/egress/retention fees**, retained SOC FTEs, and exit costs.
7. If data cannot leave approved zones, consider **local SIEM + scoped remote MSSP analysis** or regional platforms with proven residency.

### 27.4. Detection Exit Test

~~~text
Input:
  Synthetic lab firewall deny, VPN auth, endpoint process event.

Provider SOC:
  Creates incident alert with severity and evidence refs.

Export:
  Download normalized + raw events and rule/detection definitions if allowed.

Customer copy:
  Reproduce correlation using customer-owned test pipeline.

Validation:
  Same relevant time range/asset mapping and investigation outcome.

If export insufficient:
  Portability gate remains FAIL/UNKNOWN; do not approve until resolved.
~~~

### 27.5. Hypothetical Conclusion

A **hybrid SOC** pairing 24/7 managed analysts with a **customer-owned log/evidence boundary** works if data flows and rights align. If evidence exports fail requirements, disqualify the provider regardless of detection marketing.

**Lesson:** never buy managed SOCs by signature counts or “AI SOC” slogans. Choose by **detection coverage, incident outcomes, data ownership, and ability to keep investigating after contracts end**.

## 28. 10-Step Runbook to Decide and Deploy Managed Services

This runbook governs **managed/self-managed/hybrid** network security choices. Never execute production changes as market research; follow organizational approvals and change control.

### Step 1 — Define Business Outcomes and Boundaries

~~~text
Decision ID: ADR-NETSEC-009
Service: e.g., public API / private network / OT site
Owner: application + security + platform accountable persons
Threat model: attacks, assets, expected blast radius
User SLI/SLO: defined and measurable
Data classifications: metadata / payload / credentials / keys
Required regions: documented
Dependencies: DNS, IAM, VPN, TLS, cloud, monitoring, support
Risk acceptance authority: documented
~~~

Decisions lacking **business context** easily buy powerful platforms placed at the wrong enforcement point.

### Step 2 — List Genuinely Viable Options

At minimum:

1. **Self-managed:** existing tools + required staffing/infra investments.
2. **Managed A:** specific service tier and deployment regions.
3. **Hybrid/co-managed:** managed capacity/platform with customer-owned policy/telemetry or vice versa.
4. **Status quo:** baseline, documenting **risk of doing nothing**.

Never compare a full-featured managed tier against a bare-bones self-managed setup lacking HA/24×7 if business needs demand HA/24×7 from both.

### Step 3 — Diagram Trust, Control, and Data Flows

~~~mermaid
flowchart TD
    CLIENT["Client or workload"] --> NET["Network boundary / DNS / identity"]
    NET --> PEP["Managed or self-managed enforcement"]
    PEP --> APP["Application / protected service"]
    POLICY["Customer security owner"] -. "Policy and risk decisions" .-> PEP
    VENDOR["Provider ops if managed"] -. "Service lifecycle" .-> PEP
    PEP -. "Flow/decision/audit telemetry" .-> EVID["Customer evidence and monitoring"]
    EVID --> SOC["SOC and incident commander"]
~~~

At every hop, mark:

- Is traffic plaintext; who can read it?
- Are TLS termination/re-encryption and strict hostname/CA validation enforced?
- Who edits rules, DNS records, identity entitlements, routes, and certs?
- If control planes fail, does the data plane obey policy?
- Where do logs live, for how long, and can IR pull them immediately?

### Step 4 — Apply Hard Gates

Mark each option `PASS`, `FAIL`, `PENDING`, or `N/A + reason` across legal/data, trust/keys, coverage, availability, observability, response, and exit. Any mandatory gate left `PENDING` **blocks production approval**.

### Step 5 — Calculate Risk-Aware TCO

Model at least:

- **Base:** normal traffic/log/seat volume.
- **Peak:** seasonal surges and attack/incident data volumes per contract.
- **Failure:** outages, premium response, failover, retained on-call, IR.
- **Exit:** exports/rule translation/cert rotations/cutover/retention.

Keep currency, horizons, unit prices, rate assumptions, and tax/discount rules uniform. Where real quotes/contracts lack figures, write **estimate/unknown** instead of inventing numbers.

### Step 6 — Score and Sensitivity-Test

Set weights by business criticality, citing score sources (vendor demos/independent tests/internal runs). If one candidate leads solely on shaky assumptions, run a **pilot to shrink uncertainty**.

### Step 7 — Scoped Pilot with Positive/Negative Tests

Example:

~~~yaml
# Sample test plan; do not apply blindly to production.
pilot:
  allowed_assets:
    - application-lab
    - identity-lab
  traffic:
    production_load_testing: prohibited-without-separate-approval
    rate: low-volume
  measurements:
    - eligible-user-success
    - latency-p95-p99
    - actual-allowed-and-denied-network-flows
    - tls-identity-and-origin-verification
    - management-api-audit-trail
    - telemetry-completeness-and-export
    - estimated-billing-units
  exercises:
    - false-positive-rule-rollback
    - control-plane-unavailable-tabletop
    - alert-triage-escalation
    - evidence-export-and-vendor-exit
  result: pending-execution
~~~

**Never generate DDoS floods or intentional production outages.** Network-altering tests belong in sandboxes/canaries under maintenance windows and approvals. Use **contract evidence, architecture reviews, and DR tabletops** instead of risky live fault injection.

### Step 8 — Finalize RACI, Contracts, and SOPs

Before go-live, lock down:

- Rule owners, security accountable owners, app owners.
- Provider patch/scale/monitoring duties and support tiers.
- On-call paging/escalation for vendor security incidents or false positives.
- IAM/SSO/MFA/PAM, service accounts, break-glass.
- Audit/log retention, raw exports, chain of custody, privacy reviews.
- Policy-as-code/versioning/change approvals, TTL exceptions, rollbacks.
- Cost/quotas/renewals, exit notices, data deletion clauses.

### Step 9 — Canary Rollout and Independent Verification

~~~mermaid
flowchart TD
    G["Gates approved + pilot passed"] --> CAN["Canary rollout limited routes/users"]
    CAN --> TEST["Positive/negative tests + user-visible SLI"]
    TEST --> Q{"Healthy and policy correct?"}
    Q -- "No" --> RB["Approved rollback or safe bypass per policy"]
    Q -- "Yes" --> SCALE["Expand to approved traffic segments"]
    SCALE --> OBS["Monitor control/data/logging planes"]
    OBS --> RET["Periodic drift, TCO, contract and exit review"]
~~~

Never flip on **unrestricted bypasses** when managed controls fail unless the threat model permits it with compensating controls. Pre-design rollbacks rather than improvising mid-outage.

### Step 10 — Periodic and Trigger-Driven Reviews

Re-evaluate ADRs upon:

- New regulatory/data-classification rules.
- Major traffic/region/protocol growth.
- Provider outages, breaches, deprecations, or price hikes.
- Material false positives or detection gaps.
- Changes in internal skills or system architecture.
- Contract renewals, DR tests, or failed exit drills.

Preserve **decision history, changed assumptions, and fresh evidence**—never assume “bought once, right forever.”

## 29. Matrix of 50 Test Cases for Selecting Managed Services

These tests form a **verification plan**, not empirical results. Run positive/negative network flows in authorized labs/canaries; assess outages/DDoS/breaches via **tabletops, config reviews, contracts, or vendor-sanctioned drills** rather than harming production.

| ID | Test / objective | Evidence or method | PASS criteria |
|---|---|---|---|
| **GATE-01** | Valid data residency | Data-flow maps, DPAs, region/sub-processor scope | Zero paths violate hard requirements |
| **GATE-02** | Key custody meets mandates | HSM/KMS/CA access & export models | No out-of-policy key rights |
| **GATE-03** | Audit/forensic export supported | Demo evidence export within IR window | Required source fields/timestamps intact |
| **GATE-04** | Network/protocol compatibility | API/IPv6/UDP/OT/mesh matrix | All mandatory scopes supported |
| **GATE-05** | Availability/fail mode fits | Architecture review/DR tabletop | RTO/SLO/fail modes comply with policy |
| **GATE-06** | Adequate support/escalation | Contracts, contact drills | Clear owners, severities, response scopes |
| **GATE-07** | Identity governance/SSO/PAM | Tenant role & break-glass reviews | Least privilege/MFA/auditing enforced |
| **GATE-08** | Exit practically feasible | Test export/cutover/retention | Zero blockers on mandatory needs |
| **SEC-01** | Permitted network flow | Approved client → app/API | ALLOW + TLS/app success |
| **SEC-02** | Unauthorized lateral flow | Lab unentitled identity → service | DENY at exact PEP |
| **SEC-03** | WAF false-positive protection | Benign test transactions + policy edits | Legitimate traffic succeeds |
| **SEC-04** | WAF/APIs reject disallowed actions | Safe lab negative inputs + audits | DENY by right rule, not server crash |
| **SEC-05** | Direct-origin bypass blocked | Authorized lab hit to origin path | DENY outside approved edge route |
| **SEC-06** | Strict TLS identity across legs | Client→edge and edge→origin checks | SAN/CA/trust chains pass on both |
| **SEC-07** | IPv6/route parity | IPv4/IPv6 tests from valid vantages | No unprotected side paths |
| **SEC-08** | mTLS/workload authz bounds | Approved vs. unapproved test principals | Valid identity still role-constrained |
| **SEC-09** | DNS coverage & bypass checks | Resolver/DoH/IPv6 config audits | DNS policies enforce on modeled paths |
| **SEC-10** | Vendor privileged access monitored | Scoped role edit, audit trail | Approvals, MFA, logs, revocation work |
| **OPS-01** | Patch lifecycle clear | Vendor/customer RACI and patch logs | Zero critical ownership gaps |
| **OPS-02** | 24/7 support responsive | Off-hours escalation tabletop | Contacts/acks/escalations meet contract |
| **OPS-03** | Policy-change reproducibility | IaC/API config diffs and rollbacks | Versioned, attributed, approved |
| **OPS-04** | False-positive rule rollback | Simulated block on legitimate request | Restores within RBAC/time targets |
| **OPS-05** | Quality incident triage | Synthetic multi-source events | Uses asset context, not raw alert count |
| **OPS-06** | IPS detection vs. blocking clear | Sensor modes and PEP logs | Distinguishes detect-only from enforce |
| **OPS-07** | Containment authority clear | Host/flow isolation request tabletop | Zero actions outside delegated rights |
| **OPS-08** | Cert/PKI renewal continuity | Controlled renewal and served-cert probes | New cert served & trusted pre-expiry |
| **OPS-09** | Provider control plane down | Blocked management API tabletop | Continuity/response plans exist |
| **OPS-10** | IdP outage recovery | Audited break-glass drill | Emergency access remains least privilege |
| **TCO-01** | Complete baseline costing | 3-year self/managed/hybrid models | Staff/infra/support/logs/integration included |
| **TCO-02** | Peak traffic scenario | Cost sheet with peak assumptions | Overage/rate units defined |
| **TCO-03** | Log storage/egress growth | Retention/incident spike forecasts | Alerts/caps or risk reserves exist |
| **TCO-04** | SLA exclusion impact | Contract review vs. business SLOs | SLA vs. user-SLI gaps understood |
| **TCO-05** | Weighted-score sensitivity | Vary weights/uncertain scores | Decisions do not hinge on false precision |
| **TCO-06** | Failure and exit costing | DR/IR/contract/transition estimates | Residual cost risks have owners |
| **EXIT-01** | Policy/rule export format | Export lab rules to neutral schema | Retains conditions/actions/versions |
| **EXIT-02** | Logs/evidence export | Pull sample raw+normalized records | Preserves IR identifiers/UTC |
| **EXIT-03** | Identity federation portability | Move approved test identity to alternate | Roles/policies mapped and verified |
| **EXIT-04** | DNS/cert cutover readiness | Lab route and TLS regressions | Hostnames/CAs/TTLs/rollbacks clean |
| **EXIT-05** | Key-management separation | KMS/HSM/CA exit plan tabletop | No orphaned trust/secrets; new keys ready |
| **EXIT-06** | Dual-run consistency | Compare identical allow/deny test sets | Zero unexplained policy divergence |
| **EXIT-07** | Post-exit data deletion/retention | Contract/audit deletion process | Confirmations and legal-hold exceptions |
| **OBS-01** | End-to-end synthetic coverage | Multi-region/identity client probes | Measures business flows, not just edge UP |
| **OBS-02** | No-data health | Simulate missing telemetry in lab | UNKNOWN/coverage alert, no false green |
| **OBS-03** | WAF/firewall rule evidence | Inspect allow/deny events | Rule ID, action, actor, UTC, source present |
| **OBS-04** | NAT/VPN/source attribution | Sample mappings and timestamps | Traces back to exact asset in window |
| **OBS-05** | Logging privacy | Redaction/retention/access review | No raw tokens/PII leaked out of scope |
| **OBS-06** | Independent validation | Compare vendor vs. customer telemetry | Spots false positives/dropped requests |
| **OBS-07** | Outage blast radius | Fault-tree/tabletop provider dependency | Shared control-plane risks mitigated |
| **OBS-08** | Capacity limits & sampling | Load profiles, vendor metrics | Knows pps/bps/conntrack/log-drop caps |
| **OBS-09** | ADR evidence handoff | Independent security/owner review | Decision, alternatives, risks, owners clear |

### 29.1. PASS, FAIL, INCONCLUSIVE, and N/A

**PASS**: executed in scope, sufficient evidence from exact enforcement/observation point, behavior matches policy, verified by accountable owner.

**FAIL**: mandatory hard gate missed, unauthorized path ALLOWed, valid endpoint misblocked, required evidence unexportable, cost/DR/exit exceeds tolerance, or essential control lacks permissions.

**INCONCLUSIVE**: insufficient logs, target down, traffic missed route, unverified vendor claim, missing contract terms, or unknown sampling/clock skew. Never promote `UNKNOWN` to PASS.

**N/A**: only when genuinely inapplicable with **owner-approved rationale**—e.g., HTTP/3 tests do not apply to an MQTT/TCP-only service, though IPv6 may still matter.

### 29.2. Distinguish Technical Evidence from Contractual Evidence

A pilot proving **TLS and apps work** never proves contractual **service credits, breach notices, or data deletion**. Conversely, a contract promising log exports never proves the export API returns **all required fields**. Verify both independently.

### 29.3. Sample Test Result Template

~~~yaml
test_id: EXIT-02
decision_id: ADR-NETSEC-009
environment: authorized-sandbox
provider_option: managed-option-A
status: pending-execution
owner: security-architecture-team
time_utc: pending
preconditions:
  - approved-test-dataset
  - restricted-evidence-repository
  - provider-export-api-access-approved
expected:
  raw_events_available: true
  normalized_fields_with_action_and-rule_id: true
  original_utc_timestamps_preserved: true
  no_unapproved_personal_data_export: true
evidence_required:
  - export-request-id-and-version
  - data-schema-mapping
  - sample-event-integrity-check
  - ownership-and-permissions-review
result: INCONCLUSIVE_UNTIL_TESTED
~~~

Never mark PASS on an unexecuted template. Never paste raw logs holding credentials or HR data into public lessons/ADRs.

## 30. Applied Exercises and Suggested Answers

### Exercise 1 — Is Cloud-Hosted Always Managed?

An enterprise installs and patches its own firewall on a cloud VM while the provider runs the physical datacenter. Is this a full managed firewall?

**Answer:** no. This is a **self-managed firewall workload on cloud infrastructure**. The vendor manages underlying hardware; the customer still owns patching, configs, HA, monitoring, and rules.

### Exercise 2 — Can an MSSP Isolate Endpoints Autonomously?

The contract covers “24/7 SOC monitoring” without delegated containment rights. The MSSP spots a suspicious host. May they isolate the production host automatically?

**Answer:** no. Explicit **execution and approval authority**, escalation channels, and emergency runbooks are required. SOC monitoring does not imply containment rights.

### Exercise 3 — SLA vs. User SLO

The provider edge hits a 99.95% SLA while the origin API fails due to a down DB, leaving users at 96% API availability. Did the provider breach its edge SLA?

**Answer:** no. Check SLA boundaries/terms; **user SLIs** can fail from dependencies outside provider scope.

### Exercise 4 — Time-Based Budget

Under a simple model, how many minutes of outage does a 99.9% time-based SLO permit over 30 days (43,200 minutes)?

**Answer:** \((1-0.999)\times 43{,}200=43.2\) minutes. Do not confuse with request-based error budgets.

### Exercise 5 — Hard Gates

Provider A scores 4.8/5 overall yet cannot export logs during a mandatory legal hold. Provider B scores 3.9/5 and clears the gate. Can you pick A for its higher score?

**Answer:** no, if log export is a **hard gate**. Provider A must fix its terms/design to pass the gate before entering scoring.

### Exercise 6 — Weighted Score

With weights security 50%, availability 30%, TCO 20%, an option scores 4, 5, and 3 on a 1–5 scale. What is the weighted total?

**Answer:** \(0.5(4)+0.3(5)+0.2(3)=4.1\). Note that weights and ratings come from decision owners, not empirical proof.

### Exercise 7 — Sudden TCO Spike

Managed A estimates 760M/year versus self-managed 850M. Peak usage/egress pushes managed up by 150M. Re-compare.

**Answer:** managed becomes **910M/year**, costing **60M more** than self-managed in this scenario. Final choice still depends on security outcomes and expected losses.

### Exercise 8 — Volumetric DDoS On-Prem

An on-prem firewall has ample CPU/pps, yet its 1 Gbit/s Internet link is flooded past capacity. Will adding firewall CPU cores fix it?

**Hint:** no. The link saturates **ahead of the firewall**; evaluate upstream/cloud/ISP scrubbing and origin route protection.

### Exercise 9 — Managed WAF Protects Domain While Origin Stays Open

A public site's WAF reports 100% filtered traffic, yet attackers hit the origin's public IP directly. What architectural flaw exists?

**Answer:** a **direct-to-origin bypass** exists; enforce origin acceptance solely from approved paths and verify routing/TLS rather than trusting edge dashboards alone.

### Exercise 10 — False Positives

A managed WAF blocks 10,000 bot requests while 5% of valid shoppers fail checkout. Can the WAF be declared successful based on large block counts?

**Answer:** no. Measure eligible-user success, rule IDs, and false-positive impact, then tune or roll back narrowly.

### Exercise 11 — Authoritative DNS vs. DNS Security

A company buys managed authoritative DNS. Does that automatically stop employee laptops from visiting phishing domains?

**Answer:** no. Authoritative hosting differs from **recursive DNS filtering**; design endpoint/resolver security separately.

### Exercise 12 — DoH

Network teams deploy DNS filtering while browsers use external DoH. Filter logs show very few queries. Can you conclude users aren't querying domains?

**Hint:** no. Inspect managed browser/resolver policies, encrypted DNS paths, caches, and logging coverage.

### Exercise 13 — Managed PKI

The provider auto-renews a cert, yet the load balancer keeps serving the expired cert. Does managed issuance prove mTLS/HTTPS is healthy?

**Answer:** no. Probe the **served certificate** and verify trust/rotation/reloads at the actual TLS termination point.

### Exercise 14 — Client Certificates and Authorization

Two microservices hold client certs from the same CA. May Service A invoke every API on Service B merely because mTLS passes?

**Answer:** no. Verified identity does not replace business authorization; enforce resource/action policies.

### Exercise 15 — Managed VPN

VPN tunnels look healthy yet private apps fail due to wrong routes/ACLs. Can you report 100% private-access SLI?

**Answer:** no. Run synthetic **application journeys** from approved identities checking DNS, routes, firewalls, and app outcomes.

### Exercise 16 — SOC Sends Alerts Without Blocking

An MSSP runs passive IDS and sends 200 alerts. Can you conclude 200 malicious packets were blocked?

**Answer:** no. Detect-only IDS differs from inline IPS. Check sensor modes and independent PEP actions.

### Exercise 17 — Data Residency

A provider offers “store data in Region X,” yet support tickets carrying unredacted customer logs get handled in another region. Does residency pass?

**Hint:** not yet. Evaluate **all data flows, support access, backups, sub-processors, and contracts** against applicable mandates.

### Exercise 18 — Control-Plane Outage

The edge WAF keeps serving traffic while the provider API goes down, blocking SOC from deploying an emergency rule. Which capability failed?

**Hint:** **control-plane/change management** failed even while the data plane stayed up; prepare continuity, escalations, and risk acceptance.

### Exercise 19 — Fail-Open

When a cloud SWG fails, clients fall back directly to the Internet to stay online. Is this always desirable?

**Answer:** no. It can bypass inspection and Zero Trust; align fail-open/closed choices to threat models and business/safety mandates.

### Exercise 20 — Vendor Concentration

DNS, WAF, DDoS, logging, and identity consoles all share one provider control plane. Are these five independent layers?

**Answer:** no. They share a **correlated failure domain**; analyze fault trees, exit/failover, and common dependencies.

### Exercise 21 — Multi-Provider DNS

Two DNS vendors serve the same zone while automation updates only one. Is this solid high availability?

**Hint:** not yet. Record divergence, DNSSEC signing/delegation consistency, and stale routes can cause outages; sync and test both.

### Exercise 22 — OT Offline Hard Gate

A managed proxy forces all PLC traffic through the cloud while the plant must keep running if Internet drops. Should you accept it for its rich signatures?

**Answer:** no if offline survivability is a hard gate; use local enforcement/passive sensors and approved hybrid telemetry.

### Exercise 23 — Real Exit

A managed WAF exports rules as JSON using a proprietary DSL unimportable elsewhere and lacking regression tests. Can you label it “portable”?

**Answer:** not yet. Require policy-intent mapping, lab imports, ALLOW/DENY comparisons, and cutover/rollback tests.

### Exercise 24 — No-Data

A provider SOC dashboard shows zero incidents while the log forwarder died three days ago. Is the system safe?

**Answer:** no. Demand telemetry coverage/heartbeats, `UNKNOWN` states, data-loss alerts, and blind-spot investigations.

### Exercise 25 — Comprehensive Architecture

An enterprise operates a **public API**, **remote staff**, **factory OT**, and **cloud/Kubernetes microservices**. Draft an ADR across managed vs. self-managed vs. hybrid featuring:

- At least **7 hard gates**.
- **6 scoring criteria** and evidence sources.
- 3-year TCO across base/peak/outage scenarios.
- **4 positive flows and 6 negative flows**.
- RACI and on-call/escalation.
- An **exit drill** covering logs/rules/trust and security regressions.

**Hint:** the public API can shortlist managed edge DDoS/WAF; remote access can weigh managed ZTNA tied to customer IdP/least privilege; OT favors local safety controls; cloud workloads can use cloud-managed infra while controlling internal NetworkPolicy/mTLS/app authz. Every choice must **PASS hard gates and be verified per workload**—never assume one provider fits all.

## 31. Decision Checklist: Managed vs. Self-Managed vs. Hybrid

### 31.1. Context and Threat Model

- [ ] Named **business service owner, security accountable owner, criticality, scope, and ADR ID**.
- [ ] Identified **assets, user journeys, threats, data sensitivity, network trust zones, and attack paths**.
- [ ] Modeled **east–west, north–south, edge, VPN, DNS, IPv4/IPv6, and cloud/OT paths**.
- [ ] Defined **SLI/SLO/RTO/RPO** or availability/safety mandates suited to the service.
- [ ] Distinguished **managed infra, managed security platform, MSSP, SaaS, and co-managed**.
- [ ] Clarified who **owns policy, approves risk acceptance, grants rights, deploys, and rolls back**.

### 31.2. Hard Gates

- [ ] Data residency, contracts, privacy, sub-processors, and support access meet **applicable regulations**.
- [ ] Protocol/traffic/throughput/pps/latency/IPv6 requirements are supported.
- [ ] Verified whether **offline survivability/safety** mandates are met where required.
- [ ] Key/cert custody, CA trust, SSO/MFA/PAM, and break-glass fit needs.
- [ ] Raw audit/flow logs, source IDs, rule IDs, and forensic exports meet investigation windows.
- [ ] Analyzed provider data/control/management-plane outage behaviors.
- [ ] Incident escalation, evidence preservation, and breach-notice terms meet requirements.
- [ ] Audit rights and certification scope cover **the exact product/region**, not merely the vendor org.
- [ ] TCO/contracts/exit fit risk appetite or carry formal risk acceptance.
- [ ] Mandatory gates marked `PENDING/UNKNOWN` are never treated as `PASS`.

### 31.3. Technical Coverage and Operational Security

- [ ] Firewall/IPS/WAF enforcement verified at **exact PEPs**, not just UI configs.
- [ ] Permitted traffic **works** while out-of-policy flows are **genuinely denied** with evidence.
- [ ] Guarded against **direct-to-origin bypasses, alternate routes, IPv6, and VPN/DoH/QUIC paths** per threat model.
- [ ] TLS, cert SAN/CA, edge→origin validation, and mTLS identities match every segment.
- [ ] App authorization is never conflated with network reachability or mTLS authentication.
- [ ] Detect-only IDS is never reported as blocking; WAF block counts never substitute for business outcomes.
- [ ] Separated authoritative/recursive/filtering DNS with trust, logging, and false-positive checks.
- [ ] Managed PKI tracks **issued vs. served certs, expiry, rotation, and client truststores**.
- [ ] Cloud/Kubernetes/mesh coverage verified live, not merely via existing YAML files.
- [ ] Vendor privileges and tenant support sessions obey least privilege.

### 31.4. Performance, Resilience, and Monitoring

- [ ] Baselined **p95/p99 latency, goodput, errors, and user-visible availability**.
- [ ] Measured packet rates/connection rates/conntrack/queues and capacity—not bps alone.
- [ ] Defined fail-open/closed and bypass rules upfront, adding compensating controls where needed.
- [ ] Multi-region/failover vendor claims backed by safe evidence/testing.
- [ ] Analyzed **common dependencies/correlated failure domains** and vendor concentration.
- [ ] Alerted on **no-data/telemetry gaps** to prevent false-green dashboards when logs drop.
- [ ] Audit/incident events carry UTC timestamps, sources/identities, policy revisions, and correlation IDs.
- [ ] Exported logs enable **independent internal SOC verification**, beyond vendor summaries.
- [ ] Planned continuity when SSO/control planes/log planes or cert renewals fail.

### 31.5. TCO and Commercial Risk

- [ ] Compared equal-scope **self-managed, managed, hybrid, and status-quo baselines**.
- [ ] 3–5 year forecasts include staff, patching/HA/DR, licenses, support, integration, telemetry, and IR.
- [ ] Verified managed billing units/quotas/overages, log exports, and network egress fees in contracts.
- [ ] Modeled **base/peak/incident/failure/exit** scenarios rather than single averages.
- [ ] Stated assumptions, currency, inflation/tax/NPV where relevant, avoiding double-counting.
- [ ] Scored only **after hard gates**, paired with sensitivity analysis.
- [ ] Clarified SLA/SLO and credit boundaries/exclusions without assuming credits cover outages.

### 31.6. Vendor Governance, Portability, and IR

- [ ] Contracts establish RACI/SLAs with **incident severity, notices, triage, remediation, escalation**.
- [ ] Enforced RBAC and audits on rule edits, cert/key actions, routing, and DNS.
- [ ] Policy-as-code or config exports are **versioned and reviewed** with approvals/rollbacks.
- [ ] Exceptions and emergency edits carry TTLs/owners—no indefinite bypasses.
- [ ] Prepared **vendor compromise** plans: revoke support access, rotate credentials, audit rules/routes.
- [ ] Prepared **exit plans** for DNS, WAF rules, security policies, logs, identities, certs, and monitoring.
- [ ] Rehearsed **policy/log export → target import → regression tests**.
- [ ] Defined post-contract retention, key/data destruction, and legal holds.
- [ ] Set ADR review dates, triggers, and residual-risk owners.

### 31.7. Red Flags Blocking Go-Live

An option is **unfit for production rollout** whenever:

- No lawful basis exists for required data processing/transfers.
- Nobody owns fixing a bad firewall rule during peak traffic.
- The vendor offers only a “green dashboard” without IR-usable logs.
- Critical systems lack recovery when control planes/SSO fail.
- Going live requires **disabling TLS certificate validation** or exposing origins directly.
- Billing units under attack-traffic surges remain unknown.
- No mechanism exists to revoke vendor access or restore policies post-breach.
- Required configs/identities/evidence cannot be exported.
- Positive and negative flows from real users/routes/identities remain untested.

**Conclusion:** choose managed services **when they deliver security and operational capabilities difficult or uneconomical to build internally**, while **hard gates, control quality, observability, cost, and exit rights** are proven with evidence. Self-managed fits best when deep control, offline operation, niche protocols, and strong internal staffing exist; hybrid pairs provider capacity/automation with **customer-held policies, data, identities, and risk ownership**. No “managed” label ever replaces **threat models, shared responsibility, ALLOW/DENY testing, and owned ADRs**.

## 32. Reference Standards and Further Reading

The following documents serve as **methodological references**; they do not substitute for contracts, current product documentation, or local legal assessments. Providers vary in scope and duties.

### 32.1. Risk Governance, Zero Trust, and Shared Responsibility

- [NIST Cybersecurity Framework (CSF) 2.0](https://www.nist.gov/cyberframework): risk governance, identify, protect, detect, respond, and recover.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): technical and procedural controls for information systems.
- [NIST SP 800-207 — Zero Trust Architecture](https://csrc.nist.gov/pubs/sp/800/207/final): policy decision/enforcement, identity, and least privilege.
- [NIST SP 800-30 Rev. 1 — Guide for Conducting Risk Assessments](https://csrc.nist.gov/pubs/sp/800/30/r1/final): evaluating threats/likelihood/impact and assessment limits.
- [Cloud Security Alliance — Cloud Controls Matrix](https://cloudsecurityalliance.org/research/cloud-controls-matrix): mapping cloud controls and shared responsibility.
- [AWS — Shared Responsibility Model](https://aws.amazon.com/compliance/shared-responsibility-model/): example cloud division of duties by service.
- [Microsoft Azure — Shared responsibility in the cloud](https://learn.microsoft.com/en-us/azure/security/fundamentals/shared-responsibility): varying controls and responsibilities across cloud models.
- [Google Cloud — Shared responsibility and shared fate](https://cloud.google.com/architecture/framework/security/shared-responsibility-shared-fate): cloud security responsibility and execution models.

### 32.2. Networking, DDoS, DNS, Certificates, and Telemetry

- [NIST SP 800-41 Rev. 1 — Guidelines on Firewalls and Firewall Policy](https://csrc.nist.gov/pubs/sp/800/41/r1/final): firewall policy and ops principles; read alongside current guidance.
- [NIST SP 800-52 Rev. 2 — Guidelines for TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final): TLS configuration and policy checks.
- [NIST SP 800-81 Rev. 2 — Secure Domain Name System (DNS) Deployment Guide](https://csrc.nist.gov/pubs/sp/800/81/r2/final): DNS deployment, trust, and operations.
- [RFC 8446 — TLS 1.3](https://www.rfc-editor.org/rfc/rfc8446): TLS handshakes, peer authentication, protected transport.
- [RFC 9525 — Service Identity in TLS](https://www.rfc-editor.org/rfc/rfc9525): hostname/certificate identity validation.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/): CNI/NetworkPolicy enforcement and limits.
- [OWASP — Web Application Firewall](https://owasp.org/www-community/Web_Application_Firewall): role of WAFs in defense-in-depth.
- [Prometheus — Monitoring Distributed Systems / SRE](https://sre.google/sre-book/monitoring-distributed-systems/): availability, latency, traffic, errors, and monitoring quality.

### 32.3. Operations, Incidents, Cost, Contracts, and Portability

- [NIST SP 800-61 Rev. 3 — Incident Response Recommendations](https://csrc.nist.gov/pubs/sp/800/61/r3/final): incident coordination and recovery planning.
- [NIST SP 800-137 — Information Security Continuous Monitoring](https://csrc.nist.gov/pubs/sp/800/137/final): measuring and monitoring security controls.
- [NIST SP 800-86 — Integrating Forensic Techniques into Incident Response](https://csrc.nist.gov/pubs/sp/800/86/final): evidence collection/verification and chain of custody.
- [FinOps Foundation — Framework](https://www.finops.org/framework/): cloud/usage cost governance, ownership, and goal-aligned optimization.
- [OpenTelemetry — Concepts](https://opentelemetry.io/docs/concepts/): telemetry portability and observability data structures.
- [CISA — Zero Trust Maturity Model](https://www.cisa.gov/zero-trust-maturity-model): enterprise guidance across identity, networks, workloads, and data.
- [OWASP — Logging Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Logging_Cheat_Sheet.html): structured evidence, data protection, and logging security.
- [OWASP — Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): securing and rotating keys/tokens/credentials.
