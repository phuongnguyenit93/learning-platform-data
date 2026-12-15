# Shared Network Controls and Ownership

## 1. Why Must Ownership Be Defined for Shared Network Controls?

In the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module, this topic examines how to design, authorize, and operate **shared network security controls**. This is a core problem whenever an organization runs multiple application teams, cloud environments, data centers, branch offices, and remote users.

Network security is not merely picking firewalls, VPNs, IDS/IPS, DNS security, or network segmentation. You must know **who decides policy, who implements, who monitors, who remediates incidents, and who accepts risk**. A single firewall can serve hundreds of applications; one flawed rule change can block multiple services or open unintended access paths. When responsibilities are divided ambiguously, incidents repeatedly happen at the seams between teams.

**Practical example:** an enterprise operates a centralized DNS resolver for the entire internal network. The platform team owns the resolver, the security team owns the blocked-domain list, application teams request exceptions, and the SOC monitors anomalous queries. If the resolver goes down, you cannot simply say “this is a security service” and leave recovery unassigned. If an app needs a domain unblocked, server operators cannot unilaterally decide business risk either.

### Learning Outcomes

After this lesson, learners can:

1. Distinguish shared controls, workload-specific controls, and inherited controls; identify each control's true boundary.
2. Establish ownership across dimensions: policy, platform, change, operations, evidence, and risk.
3. Design centralized, decentralized, or federated models suited to firewalls, DNS, VPN/ZTNA, IDS/IPS, cloud networking, and Kubernetes.
4. Build RACI matrices, inventories, control contracts, exception workflows, and incident handling processes.
5. Evaluate effectiveness, availability, and auditability of shared controls via concrete evidence and metrics.

## 2. Foundational Concepts

### 2.1. What Is a Network Control?

A **network control** is a technical mechanism or process that decides, restricts, detects, or records network interactions. It may serve one or more functions:

- **Prevent:** block access, rate-limit traffic, authenticate connections; e.g., ACLs, firewalls, security groups, NAC, ZTNA.
- **Detect:** identify suspicious signals; e.g., IDS, NDR, anomalous alerts from DNS or flow logs.
- **Observe:** generate logs, flow records, packet metadata, telemetry, and verification evidence.
- **Recover/contain:** isolate segments, withdraw routes or active sessions, return configs to safe states during incidents.

A **shared control** is a control consumed by multiple applications, networks, cloud accounts, infrastructure clusters, or teams under a common service-delivery and governance model. Being “shared” describes the relationship between provider and multiple consumers, not necessarily one physical centralized appliance.

A **dedicated control** is a mechanism tailored to a single workload or asset group—such as a NetworkPolicy in one Kubernetes namespace or an extra firewall policy for one sensitive app.

An **inherited control** is a control a workload benefits from by residing within a platform's protective scope. “Inheritance” is meaningful only when backed by evidence of applicability scope, active enforcement config, operational health, and the workload's remaining responsibilities.

### 2.2. Ownership Does Not Mean Total Execution Power

The word “owner” is often overloaded across distinct roles:

| Role | Question to answer | Example |
| --- | --- | --- |
| **Control owner** | Who is ultimately accountable for the control's objective and efficacy? | Network Security Lead |
| **Platform/service owner** | Who owns the platform delivering the control, its lifecycle, capacity, and availability? | Network Platform Team |
| **Policy owner** | Who defines allow/deny policies, exceptions, and security standards? | Security Architecture Team |
| **Operational owner** | Who monitors service health, executes changes, and handles on-call incidents? | Network Operations/SRE |
| **Application/resource owner** | Who knows connection needs and controls app dependencies? | Application or product team |
| **Risk owner** | Who holds authority to accept residual risk for the asset or business line? | Business service owner per delegation hierarchy |
| **Detection/response owner** | Who triages alerts, investigates, and coordinates response? | SOC/Incident Response |

One individual or team may hold multiple roles. However, **authority to decide policy changes, execute changes, and accept risk must be clearly separated**. App owners do not inherently hold authority to waive shared security baselines; ops teams do not inherently accept risk on behalf of business executives.

### 2.3. Units of Ownership Must Be Specified Precisely

Never assign one generic owner field for “company network security” and assume everything is covered. Define scope per layer:

- **Service:** the shared service, e.g., DNS resolver service or VPN gateway.
- **Control:** the specific objective, e.g., domain-based egress filtering or mandatory device authentication.
- **Policy:** the rule set and standards defining permitted behavior.
- **Instance/segment/tenant:** where the control applies, e.g., a VPC, site, or cluster.
- **Exception:** an approved waiver for a specific asset or connection.
- **Incident:** incident coordinator by impact type and severity.

When each unit has clear scope, accountable owners, and evidence sources, the control system becomes operable and auditable.

## 3. Commonly Shared Network Controls

| Control | Shared delivery form | Dependencies and boundaries to watch |
| --- | --- | --- |
| Firewall/segmentation | Firewall hub, default inter-zone policies, security group baselines | Blind to east–west traffic bypassing it; routes can detour around |
| Internet egress | Secure web gateway, proxies, NAT gateways, egress firewalls | DNS, proxy bypass, direct Internet access, availability and bandwidth |
| DNS security | Central resolvers, logging, RPZ, private zone resolution | Split-horizon DNS, caching, DoH/DoT, privacy and continuity |
| VPN/ZTNA | Remote access gateways, identity and device posture checks | IdP, MFA, resource-level authz, session and device lifecycles |
| NAC/Wi-Fi | 802.1X, posture, VLAN assignment, guest isolation | Devices lacking 802.1X, roaming, certificates, IoT assets |
| IDS/IPS/NDR | Sensors or centralized detection platform | Sensor placement, encrypted traffic, rule update cadence |
| TLS/PKI | CA, cert issuance/renewal, mTLS trust anchors | Issuance rights, private keys, rotation, revocation, expiration |
| DDoS/WAF/API gateway | Edge defense layer serving multiple services | Per-app configs, API schemas, false positives, routing |
| Cloud network guardrails | SCPs/org policies, network policy baselines, routing hubs | Cloud provider responsibility, un-onboarded accounts/regions |
| Kubernetes/service mesh | Default NetworkPolicies, egress gateways, mTLS | Namespace/service policies, CNI/mesh coverage, non-mesh traffic |
| Telemetry pipeline | Flow logs, syslog, collectors, SIEM, NDR | Field completeness, log access rights, data loss, and retention |

This table lists **candidates** for sharing, not a mandate to cram every function into one appliance. Some controls should deploy regionally to cut latency and blast radius while keeping governance and policy baselines shared.

## 4. Choosing an Ownership Model: Central, Local, or Federated?

Three common architectural models:

| Model | How it operates | Pros | Cons |
| --- | --- | --- | --- |
| **Centralized** | One team designs, operates, and edits controls for many units | Consistent, easy evidence collection, avoids duplicated effort | Request bottlenecks, broad impact from shared faults |
| **Decentralized** | Each team/app implements most controls independently | Flexible, close to workloads, fast decisions | Easy baseline drift, hard to verify coverage and ownership |
| **Federated** | Platform provides baselines, guardrails, APIs; workload teams own detailed rules within bounds | Balances self-service with shared standards; scales well | Needs clear contracts, tight RBAC, drift checks, conflict resolution |

No single model wins for every layer. Typical choices:

- **Centralized** for shared trust infrastructure: core resolvers, foundational PKI, transit gateways, logging standards, site-to-site circuits.
- **Federated** for app-varying policies: firewall allow rules, WAF tuning, Kubernetes network policies, egress exceptions.
- **Local** for controls tied tightly to business context and specific risk: inter-microservice rules, app database access, workload-specific response logic.

### 4.1. Decision Questions

Before choosing a model, evaluate:

1. **Blast radius:** how many users, sites, or workloads can one control error impact?
2. **Uniformity:** can policies be standardized, or do they vary heavily per application?
3. **Latency and traffic paths:** does a centralized datapath create hairpins, fees, or bottlenecks?
4. **Risk level:** which controls demand central approval, separation of duties, or audit evidence?
5. **Self-service:** can app teams author rules inside guardrails without opening cross-zone holes?
6. **Availability and recovery:** are redundancy, failover, break-glass, and rollback clear?
7. **Provider limits:** what do cloud or SaaS vendors handle, and what must customers still configure?
8. **Visibility and metrics:** can every unit pull logs, owners, and policy states during investigations?

**Principle:** centralizing **standards and evidence** does not require centralizing **every packet**. For instance, policy baselines can distribute across VPCs/clusters and enforce locally to avoid relying on one shared gateway.

## 5. Reference Architecture: Separating the Policy Plane and Enforcement Plane

A secure shared system separates where policies are designed/governed from where connections are enforced.

~~~mermaid
flowchart TB
    G["Security Architecture\nBaseline / guardrail / risk policy"] --> P["Policy repository\nversion, review, approval"]
    A["Application owner\nConnectivity request / context"] --> P
    P --> C["Validation + CI checks\nscope, owner, expiry, conflicts"]
    C --> O["Platform automation\nApply, reconcile, audit"]
    O --> F1["Firewall / cloud controls\nZone and VPC"]
    O --> F2["DNS / egress / proxy\nSite or region"]
    O --> F3["Kubernetes / service mesh\nCluster or namespace"]
    U["Users / workloads\nTraffic"] --> F1
    U --> F2
    U --> F3
    F1 --> T["Central telemetry\nLogs, health, coverage"]
    F2 --> T
    F3 --> T
    T --> S["SOC / operations\nMonitoring and incident handling"]
    S --> R["Issue / exception / remediation"]
    R --> P
~~~

- **Policy/control plane:** defines access intent, baselines, detects changes, and distributes configurations.
- **Enforcement/data plane:** actually permits, denies, throttles, or monitors concrete connections.
- **Telemetry/assurance plane:** reconciles configured state against reality, tracking control availability and efficacy.

If a policy is approved yet undeployed to a VPC, you cannot claim that VPC is protected. If the datapath enforces rules yet logs never reach the SOC, a monitoring gap persists. Measure **desired state**, **deployed state**, and **observed state** together.

### 5.1. Trust Boundaries in a Shared Model

Identify and verify key boundaries:

- **Between tenants:** app team A must not read/edit team B's policies or sensitive logs without authorization.
- **Between control plane and data plane:** a compromised config repo must not push unverified changes across all environments automatically.
- **Between network zones:** sharing a common gateway must never create default paths between sensitive and low-trust zones.
- **Between identification layers:** DNS, NAT, dynamic IPs, identities, and workload IDs must map cleanly during enforcement and investigation.
- **Between environments:** dev/test must never inherit production access merely by sharing deployment tooling.

Secure policies generally rest on **default deny at sensitive boundaries**, least-privilege grants, verifiable identities, and time-limited exceptions. “Already inside the internal network” never suffices to implicitly trust another workload.

## 6. Ownership Matrix and RACI

RACI clarifies who executes, who is ultimately accountable, who is consulted, and who is informed:

- **R — Responsible:** executes the work directly.
- **A — Accountable:** holds ultimate accountability for the decision or outcome.
- **C — Consulted:** provides input prior to execution.
- **I — Informed:** notified of status or outcome.

For **each activity/deliverable**, assign **one clear A** in the organizational chart; multiple R and C roles may exist. RACI does not replace formal risk-approval rules or change-control authority.

### 6.1. Sample RACI for a Shared Egress Firewall

Assume roles: **SecArch** (Security Architecture), **NetPlat** (Network Platform), **App** (Application), **SOC** (Monitoring), **BizRisk** (Business Risk Owner).

| Activity | SecArch | NetPlat | App | SOC | BizRisk |
| --- | :---: | :---: | :---: | :---: | :---: |
| Define deny/allow baselines and guardrails | **A/R** | C | C | C | I |
| Design HA, capacity, and deploy gateway platform | C | **A/R** | I | C | I |
| Declare application connectivity needs | C | C | **A/R** | I | I |
| Deploy approved rules | C | **A/R** | C | I | I |
| Analyze anomalous egress alerts | C | C | C | **A/R** | I |
| Approve risk acceptance for baseline exceptions | C | C | R | I | **A** |
| Recover platform after gateway outage | C | **A/R** | C | C | I |
| Periodically assess baseline effectiveness | **A** | R | C | R | I |

**Note:** this is illustrative, not mandatory structure. Organizations may assign baselines to CISO, ops to SRE, or exception approvals to risk boards. Formal RACIs must be ratified by participating teams with designated backups when owners are away.

### 6.2. Separate Easily Confused Questions

**Who can submit requests?** App teams and operators may propose; proposing does not equal approval.

**Who decides to allow traffic?** Depends on connection type and risk. Policy owners set guardrails; resource owners justify business needs; authorized approvers sign off on exceptions beyond baseline.

**Who presses the deploy button?** Authorized platform service accounts or ops teams, with change logs and access controls.

**Who decides to close an exception?** Policy owners coordinating with risk bearers under pre-defined expiration rules; impacted apps must be identified beforehand.

**Who handles incidents?** Incident commanders designated by IR procedures, while platform engineers execute technical actions. Decision-making and keyboard execution are distinct duties.

## 7. Inventory: Mapping Which Controls Protect Which Assets

Ownership requires a traceable inventory. Every shared control needs at least these fields:

| Field | Meaning |
| --- | --- |
| `control_id` / `service_id` | Immutable identifier for the control and service |
| `purpose` / `threat_scenario` | Defensive goal and addressed threat behaviors |
| `policy_owner` / `platform_owner` | Policy decision owner and platform operator |
| `risk_owner` / `incident_contact` | Risk acceptor and emergency contact |
| `coverage_scope` | Sites, zones, VPCs, clusters, subnets, or workload groups covered |
| `enforcement_point` | Actual device/service enforcing policy |
| `dependencies` | IdP, DNS, PKI, routing, cloud APIs, logging, and other dependencies |
| `policy_source` / `version` | Canonical config source and deployed version |
| `exceptions` / `expiry` | Active waivers, approvers, and expiration dates |
| `telemetry` / `evidence` | Log store, health metrics, efficacy proof |
| `SLO` / `recovery` | Availability targets, recovery time, and failover strategy |
| `last_review` / `next_review` | Review dates and re-verification owner |

**Illustrative** metadata example, not executable config for a specific product:

~~~yaml
control_id: NET-CTRL-014
name: shared-egress-policy
purpose: Restrict outbound connectivity from production workloads
scope:
  environment: production
  regions:
    - region-a
    - region-b
  network_zones:
    - app-prod
policy_owner: security-architecture
platform_owner: network-platform
risk_owner: business-service-owner
incident_contact: network-operations-oncall
enforcement:
  type: regional-egress-firewall
  reference: gateway-inventory
policy:
  source: security-policy-repository
  baseline_version: v3
observability:
  source: centralized-network-logs
  required_fields:
    - timestamp_utc
    - source_workload
    - destination
    - action
    - policy_id
dependencies:
  - regional-routing
  - identity-service
  - log-collector
availability:
  target_slo: organization-defined
  failover: regional-redundancy
review:
  last_reviewed: 2026-11-01
  next_review_due: 2027-02-01
~~~

Never put secrets, tokens, private keys, or sensitive admin addresses into open inventories. Link to access-controlled config and evidence repositories rather than copying sensitive details everywhere.

### 7.1. Relationship Between Asset Owners and Control Owners

A single workload is often protected by multiple controls. Model the chain as **asset → zone → enforcement point → policy version → control owner**. If a workload migrates from VPC A to VPC B or to another cluster, onboarding must re-verify the entire chain.

**Example:** an app behind a shared WAF still needs its app team to manage app-layer authentication and authorization. The WAF service does not “own” business logic nor guarantee preventing every API flaw. Sharing controls must come with explicit protection-boundary statements.

## 8. Control Contracts: Agreements Between Platform and Consumers

A shared control runs sustainably only with an explicit **service contract**—expressed as architecture docs, API contracts, or policy-as-code, not necessarily legal contracts.

The contract should specify:

1. **Protection scope:** which environments, protocols, and sources/destinations are controlled, and what lies out of scope.
2. **Defaults and guardrails:** default-deny mechanics, rule precedence, allowed ports/resources, identity standards.
3. **Request interface:** required onboarding or access-request schema: workload, source, destination, protocol, port, purpose, owner.
4. **Approvals and caps:** which requests auto-approve versus require review; maximum exception duration.
5. **SLOs/SLAs:** operational availability, change turnaround, telemetry lag, incident response times.
6. **Observability:** where consumers view apply outcomes, config errors, allow/deny logs, and support paths.
7. **Failure behavior:** whether failed controls block, permit per fallback policy, or shift to backup paths—and who decides.
8. **Lifecycle:** onboarding, changes, revocation, stale-rule cleanup, and migration planning.

Never assume a service is always **fail-open** or always **fail-closed**. Payment connections may prioritize blocking if auth fails; emergency services carry different availability needs. Architectures must analyze business impact, build redundancy, bound degraded modes, and test realistically.

### 8.1. Change Flow for a Shared Policy

~~~mermaid
sequenceDiagram
    participant App as Application owner
    participant Policy as Security policy owner
    participant Repo as Policy repo & checks
    participant Ops as Network platform
    participant SOC as SOC
    App->>Repo: Submit change request (asset, flow, reason, expiry)
    Repo->>Repo: Validate schema, scope, duplicates, guardrails
    alt Complies with baseline
        Repo->>Ops: Request passes automated checks
    else Exceeds guardrails
        Repo->>Policy: Request exception review & approval
        Policy-->>Repo: Decision with documented risk
        Repo->>Ops: Valid approved request
    end
    Ops->>Ops: Assess impact, deploy under change control
    Ops->>SOC: Notify changes affecting monitoring
    Ops-->>App: Apply outcome + evidence link
    App->>App: Test connectivity and app behavior
    SOC->>SOC: Monitor logs, alerts, and anomaly indicators
~~~

Denied requests must return clear reasons and escalation paths—never pushing app teams to spin up shadow Internet paths to “route around” controls.

## 9. Shared Policies, Self-Service, and Guardrails

Federated models need bounded self-service space to prevent bottlenecking platform teams.

**Example policy tiering:**

| Tier | Owner | Scope | Example |
| --- | --- | --- | --- |
| Organization baseline | Security Architecture | Org-wide | Forbid administrative access from public Internet |
| Platform baseline | Network/Cloud Platform | Site, VPC, cluster | Enable flow logs, default deny between zones |
| Workload policy | Application team | App, namespace, service | Allow backend to reach DB only on exact port |
| Exception | Risk owner + policy owner per process | Single asset, flow, duration | Temporary connection to approved partner |
| Emergency override | Delegated incident authority | Bounded isolation/recovery scope | Temporarily restrict egress during response |

**Precedence rules** must be explicit and tested. Firewalls/ACLs differ in evaluation order and deny semantics. Never assume “higher-layer deny always wins” unless confirmed on the actual engine. Designs should define *effective policy* and test it on target environments.

### 9.1. Self-Service Connectivity Request Example

An app team needs its frontend to call an internal API over HTTPS. A structured request might look like:

~~~yaml
request_id: NET-REQ-204
requester_team: customer-portal
source:
  workload: frontend
  environment: production
  zone: web
destination:
  service: internal-api
  environment: production
  zone: application
protocol: TCP
destination_port: 443
business_reason: Frontend communicates with internal API
data_classification: internal
risk_class: standard
requested_valid_until: 2027-01-31
application_owner: customer-portal-lead
~~~

Validation tooling must verify more than port 443. It needs to know **what the real destination is**, whether policy allows paths between those two zones, whether mTLS or identity is required, whether logging suffices, and whether the connection breaks network segmentation intent. Even if port 443 is valid, targeting a forbidden asset must be blocked by guardrails.

Pseudo-policy example:

~~~text
allow_request(request) IF
    source and destination exist in approved inventory
    AND both owners are active and identifiable
    AND destination is within permitted zone-to-zone flows
    AND requested service/protocol is explicitly approved
    AND requested validity is within policy limit
    AND required telemetry and enforcement points are present

otherwise:
    route request to policy review or reject with reason
~~~

This is **process-validation pseudocode**, not firewall or cloud provider syntax. Actual deployed policies must be tested on the exact tool and version in use.

### 9.2. Protecting Administrative Privileges

- Enforce RBAC by role, environment, and control type; separate read, request, approve, deploy, and emergency override rights.
- Favor individual identities, MFA, short-lived automation credentials, action logs, and periodic entitlement reviews.
- Never grant a service account org-wide write permissions if its scope belongs to one tenant.
- Require independent peer review and impact assessment for high-risk changes.
- Break-glass modes require activation criteria, time bounds, dedicated alerting, and post-event review.

## 10. Managing Exceptions and Network Control Debt

Exceptions are sometimes necessary in real architectures, yet must never become permanent, ownerless policy.

Example: a legacy system lacks mTLS support or a partner supports only a fixed IP range. Before approval, document impact, compensating controls, expiration date, and long-term remediation plan.

| Exception field | Example |
| --- | --- |
| ID, affected control | EX-NET-019 / egress allowlist |
| Business reason | Partner integration during migration phase |
| Asset/flow | Workload X to endpoint Y on TCP 443 |
| Requested by | Application owner |
| Approved by | Authorized risk owner, reviewed by policy owner |
| Compensating controls | Enhanced logging, source restriction, app-layer auth |
| Validity | Approved start date through fixed expiration date |
| Closure criteria | Cut over to standard connection, verify old path removed |
| Evidence | Change ID, logs, test outputs, ticket |

**Standard lifecycle:** create exception → risk review → time-bounded approval → scoped deployment → monitor → pre-expiry alert → revoke or re-evaluate renewal → verify rule deletion.

An expiration date in a CMDB unlinked to actual revocation logic is insufficient. If an exception expires while the rule stays active, that is **control drift** requiring remediation.

### 10.1. Curbing Risk from Stale Rules

Signs of policy debt:

- Unjustified `any-to-any` rules or overly broad CIDRs.
- Rules pointing to decommissioned assets still lingering.
- Exceptions missing expiration dates or identifiable approvers.
- Duplicate paths permitted across multiple firewalls without knowing which is authoritative.
- IP trails unmappable to workloads/owners; NAT masking actual subjects.
- Emergency incident rules still active months after closure.

Use hit counts, inventories, flow maps, and review schedules to propose cleanups. **Never delete a rule solely because short-term traffic looks zero**: monthly batch jobs, DR paths, or rare connections may depend on it. Confirm with asset owners, inspect sufficient observation windows, and keep rollback ready.

## 11. Shared Responsibility in Hybrid Cloud and Kubernetes

### 11.1. Provider vs. Customer Responsibilities

With cloud or managed services, providers generally handle physical infrastructure, underlying platforms, and portions of operations. Customers usually remain responsible for connectivity policies, identities, network addressing, log retention, and monitoring requirements—exact splits vary by service tier and contract.

**Example:** a cloud provider may patch the core software of a managed firewall, yet the organization must decide who writes rules, who catches overly broad configs, who enables logging, who verifies new VPCs are protected, and who owns bypass risks if routes skip the firewall.

### 11.2. Hub-and-Spoke Architecture Pattern

An organization runs a shared-services hub (DNS, egress inspection, VPN) connected to multiple workload spoke VPCs.

~~~mermaid
flowchart TB
    R["Remote users\nVPN / ZTNA"] --> H["Shared services hub"]
    S1["Spoke A\nApplication VPC"] --> H
    S2["Spoke B\nData VPC"] --> H
    S3["Spoke C\nPlatform VPC"] --> H
    H --> D["DNS / Egress / Inspection"]
    D --> I["External services"]
    S1 -. "Flow logs / audit" .-> L["Telemetry and SOC"]
    S2 -. "Flow logs / audit" .-> L
    S3 -. "Flow logs / audit" .-> L
    H -. "Gateway logs" .-> L
~~~

This diagram is conceptual and does not guarantee **every** spoke-to-spoke path is inspected. Inspect every route table, attachment, peering link, private endpoint, direct connect, firewall policy, and security group; some links can bypass the hub. Centralizing at a hub boosts standardization yet introduces bottleneck risks, transfer fees, and broad fault impact.

Suggested responsibility split:

- **Cloud/network platform:** topology, routing, service attachments, gateway availability, logging pipelines.
- **Security Architecture:** segmentation standards, inspection requirements, and baseline rules.
- **Application/asset owners:** valid flow lists, workload identities, post-change testing.
- **SOC:** monitor and investigate hub signals, correlate against spoke telemetry.
- **Risk owner:** approve exception risk when flows cannot meet baseline requirements.

### 11.3. Shared Controls in Kubernetes

Multiple teams sharing one cluster does not automatically isolate namespaces securely. Outcomes depend on CNI, NetworkPolicies, RBAC, ingress/egress policies, and external connectivity.

Practical split:

- **Platform:** deploy policy-capable CNI, default isolation policies, cluster RBAC, logging, and change monitoring.
- **Workload team:** declare valid service sources/destinations; test apps when policies change.
- **Security:** set guardrails (no unauthenticated admin paths, mTLS standards where used, egress logging).
- **SOC:** monitor network flows or relevant audits; investigate anomalous connections.

Illustrative NetworkPolicy showing default-deny ingress for pods in a namespace (applicability must be verified against your CNI):

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: default-deny-ingress
  namespace: application-prod
spec:
  podSelector: {}
  policyTypes:
    - Ingress
~~~

This policy selects **Ingress** only. It does **not** set default-deny egress. Before applying, workload teams and platform owners must define additional allow rules for legitimate traffic, DNS, health checks, and service dependencies. Test connectivity from distinct namespaces/accounts after applying; never infer isolation merely because a YAML manifest exists.

## 12. Reliability, Incidents, and Takeover Mechanisms

A shared network control can become a **shared failure domain**: one fault disrupts many systems simultaneously. Ownership must therefore pair with fault tolerance.

### 12.1. Failure Modes to Model

| Failure mode | Potential impact | Mitigations and owner |
| --- | --- | --- |
| Shared DNS resolver down | Multiple apps fail name resolution | Multi-zone redundancy, health checks, failover runbooks – Platform |
| Egress firewall overloaded | High latency, connection timeouts | Capacity planning, autoscaling if supported, traffic caps – Network Platform |
| Bad rule pushed across zones | Blocks valid services or opens unintended access | Canary rollouts, policy tests, approvals, rollback – Platform + Policy owner |
| Policy repo/automation hijacked | Unauthorized widespread changes | Separation of duties, signed/approved changes, immutable audits – Platform/Security |
| Log collector stops ingesting | Loss of visibility and forensic evidence | Pipeline monitoring, buffering, replay if supported – Operations/SOC |
| IdP/ZTNA failure | Users cannot reach resources | Resilient design and bounded emergency procedures – IAM + Platform |
| Unrevoked exceptions | Access stays open longer than needed | Expiry enforcement and drift detection – Policy/Platform |
| Asset owner leaves team | “Orphan” rules with nobody accountable | Automated owner mapping and handover workflows – Asset inventory owner |

An incident workflow must specify:

1. **Detection:** health checks, SLO breaches, telemetry drops, anomaly alerts, or app reports.
2. **Triage:** platform fault, policy error, out-of-scope connection, or security incident.
3. **Coordination:** assign incident commander and technical executors per system.
4. **Containment:** block dangerous flows or steer traffic to tested backup paths.
5. **Recovery:** rollback, restore configs/routes, verify logs and business functions.
6. **Postmortem:** root cause, timeline, impact, ownership gaps, and owned action items.

### 12.2. Fail-Open, Fail-Closed, and Degraded Modes

- **Fail-closed:** deny connections when permissions cannot be verified. Cuts unauthorized access risk yet can disrupt service.
- **Fail-open:** permit connections when controls fail. Aids availability yet opens exposures; never pick by default just to “avoid downtime.”
- **Controlled degraded mode:** rely on cached policies, backup paths, isolated zones, or time-bounded auditable emergency access.

Decisions must stem from threat models, availability targets, data classification, and operational duties. Operations must run periodic game days or drills; an HA diagram never proves failover works.

## 13. Measuring Effectiveness and Collecting Ownership Evidence

A “deployed” control does not mean “effectively protecting.” Assess four dimensions: **coverage**, **configuration**, **runtime health**, and **operational accountability**.

| Metric | Interpretation | Evidence |
| --- | --- | --- |
| Asset coverage | % of target assets actually traversing enforcement or governed by policy | Asset inventory and control-mapping results |
| Policy compliance | % of policies/instances conforming to baseline | Compliance scans, policy-as-code tests, audit records |
| Exception hygiene | Active waivers having valid owners and expiry dates | Exception register, approvals, auto-expiry |
| Owner completeness | % of controls/policies with valid owners and backups | CMDB/service catalog, on-call schedules |
| Telemetry completeness | % of controls emitting required logs/fields | Log ingest, parser health, event reconciliation |
| Detection effectiveness | % of simulated attack scenarios accurately detected | Purple-team/red-team tests and ground truth |
| Availability/SLO | Uptime, latency, packet drops, or service SLAs | Metrics, synthetic checks, incident reports |
| Change quality | Change success rate, rollbacks, change-induced incidents | Change records, CI/CD logs, postmortems |
| Recovery readiness | Feasible RTO/RPO, drill completion rate | DR reports, game-day evidence, backup restores |

**Example:** an organization has 120 VPCs in mandatory inspection scope, yet only 108 VPCs have proper routing and full logs. End-to-end coverage = 108/120 = **90%**. Never quietly exclude the 12 un-onboarded VPCs from the denominator to report 100%.

**Owner completeness** can be measured as: shared controls having complete policy owner, platform owner, and incident contact / total in-scope shared controls. Report numerator, denominator, and snapshot date; an unstaffed team alias or unmonitored mailbox is not real ownership.

### 13.1. How to Verify Inherited Controls

An app owner claiming protection from a shared firewall needs at least:

1. **Scope:** confirm subnets, zones, routes, or workloads genuinely lie within enforcement scope.
2. **Policy:** confirm baseline version is deployed without uncontrolled broad waivers.
3. **Runtime:** run authorized allow/deny tests, including alternate paths.
4. **Telemetry:** prove test events appear in log/monitoring stores with required fields.
5. **Ownership:** confirm contacts for changes and incidents, verification date, and escalation paths.

If any step is missing, document an evidence gap rather than claiming the control does not exist or definitely works.

## 14. Complete Design Scenario: Multiple Apps Sharing Egress Security

### 14.1. Problem Statement

An organization has three teams:

- **Payments:** connects to payment partner APIs over TLS.
- **Analytics:** pulls metadata from approved cloud services.
- **Internal tools:** accesses software update repositories.

All share a common egress security service. Requirements: restrict outbound destinations, log activity, cut direct Internet paths, and clearly assign owners for changes and incidents.

### 14.2. Two Architectural Options

**Option A — Single Org-Wide Egress Gateway.**

Pros: single enforcement point, easy rule and monitoring standardization. Cons: huge fault domain, added latency and data-transfer cost, hard to scale multi-region; demands strict routing and redundancy.

**Option B — Regional Egress Gateways, Centralized Policy and Telemetry.**

Pros: cuts cross-region datapath dependency; flexible scaling and failover; shared policies stay versioned. Cons: more instances needing drift checks, coverage mapping, and log normalization.

Assuming multi-region workloads and high availability targets, choose **B** provided the platform supports policy sync and verification. This decision matches the example's assumptions, not a universal template.

### 14.3. Ownership Breakdown

| Work item | Owner | Definition of done |
| --- | --- | --- |
| Default outbound baseline | Security Architecture | Approved, tested baseline |
| Regional gateway HA and routing | Network Platform | Synthetic checks, failover tests, on-call |
| Business domain/API list | Each Application owner | Destinations have business rationale and named assets |
| Approve exceptions beyond baseline | Authorized Risk owner per policy | Rationale, evidence, compensating controls, expiry |
| Logs/alerts and handling procedures | SOC with Network Platform | Events trace source workload, rule, action |
| Coverage and drift reporting | Control owner with Platform | Every target VPC shows status and owner |

### 14.4. A Concrete Change

The Payments team requests `payments-worker` to reach a partner endpoint on TCP 443.

1. App owner declares source workload, named destination, business reason, duration, and dependencies.
2. Policy pipeline checks source zone, data classification, destination allowlist, TLS standards, change scope, and requester role.
3. If within baseline, NetPlat applies the rule via approved pipeline. If outside baseline, the request routes to policy/risk review.
4. Regional gateway updates via controlled rollout; records change ID, policy version, and apply result.
5. App owner verifies valid connection; testers confirm an unapproved destination remains blocked.
6. SOC confirms allow/deny logs hold proper identities without unexpected false alerts.
7. Decommission schedule for expired rules is logged with an owner.

### 14.5. An Incident

Following a policy update, Payments reports timeouts while Analytics keeps working.

- **NetPlat** inspects health, regional routing, deny logs, policy versions, and rollback candidates.
- **Payments** provides failure timestamps, source identity, destination, and business impact.
- **Security Architecture** checks whether policy tweaks weaken protection goals.
- **SOC** correlates alerts and threat intel for anomalous indicators.
- **Incident commander** coordinates per severity level; execution belongs to runbook-authorized engineers.

Post-recovery, teams log root cause, update canary checks, and add negative/positive regression tests to catch unintended blocks before region-wide rollout.

## 15. ADR Document for Ownership Decisions

An **Architecture Decision Record (ADR)** captures why a model was chosen, which assumptions can shift, and concrete responsibilities. An ADR for a shared network control might follow:

~~~text
ADR-008: Ownership of Shared Egress Security Service

Status: Accepted
Date: YYYY-MM-DD
Decision owners: Security Architecture + Network Platform
Context:
  - Multiple workloads across regions need uniform egress protection
  - Requires HA and cross-region telemetry
  - App teams need self-service connectivity requests
Options:
  A. Single org-wide central gateway
  B. Regional gateways, centralized policy
Decision:
  - Select B; policy-as-code enforces baselines and guardrails
  - App teams own flow requests; Platform deploys; Security approves baselines
  - Exceptions beyond baseline require risk-owner sign-off per process
Consequences:
  - Adds cross-gateway drift monitoring requirements
  - Reduces reliance on one shared datapath
Validation:
  - Route coverage, allow/deny tests, log quality, failover drills
Rollback:
  - Revert to last verified policy version and tested backup paths
Review triggers:
  - New regions added, vendor changes, SLO breaches, major incidents
~~~

ADRs should link to service catalogs, RACI tables, threat models, operational requirements, and test evidence. When core assumptions shift—such as outbound volume jumping tenfold or moving multi-cloud—owners must re-evaluate rather than running old models by inertia.

## 16. Anti-Patterns and Fixes

### 16.1. “Controls Belong to Security, So Security Does Everything”

Consequence: Security bottlenecks requests and lacks 24/7 operational capacity across every platform. Fix: separate **policy ownership** from **platform operations**, defining deployment rights, SLOs, and escalations.

### 16.2. “We Have a Shared Firewall, So Apps Are Automatically Safe”

Consequence: app teams skip granular policies, data flows, identities, service-to-service controls, and bypass tests. Fix: define **control-inheritance conditions** and remaining workload duties.

### 16.3. “Every Team Opens Their Own Rules for Speed”

Consequence: inspection-bypassing paths, config drift, and forensic chaos. Fix: offer self-service APIs constrained by guardrails, drift detection, and automated onboarding.

### 16.4. “Owner Is One Individual Listed in an Old Spreadsheet”

Consequence: when staff leave or switch teams, alerts, change requests, and exception reviews vanish. Fix: map ownership to maintained groups, on-call rotations, and backups; reconcile periodically with inventories.

### 16.5. “For High Availability, Just Fail Open”

Consequence: control outages let dangerous traffic pass unchecked. Fix: run risk analyses, design HA, degraded modes, and outage drills with formal risk sign-off.

### 16.6. “Config Compliance Reports Are Enough”

Consequence: rules exist while routes bypass them, logs drop, parsers break, or VPCs remain un-onboarded. Fix: verify configs, datapaths, telemetry, and incident readiness with empirical evidence.

## 17. Architecture Practice Exercise

**Prompt:** A company operates two cloud regions, one data center, and 12 app teams sharing DNS security, VPN/ZTNA, egress firewalls, IDS/NDR, and logging. Ops frequently receives urgent access requests, several rules are overdue, and nobody knows who handles dropped log collectors.

**Required outputs:**

1. List shared controls, consumers, enforcement points, and coverage limits.
2. Pick centralized, decentralized, or federated per control; justify via risk, latency, and availability.
3. Build a minimal RACI for baseline policies, access requests, deployment, monitoring, incidents, exception sign-off, and retests.
4. Write inventory metadata for one control covering `control_id`, scope, `policy_owner`, `platform_owner`, `risk_owner`, telemetry, and SLO.
5. Design a request → validation → approval → deployment → evidence → expiry flow, including an out-of-guardrail case.
6. Propose three practical tests: one allow, one deny, and one telemetry/failover fault scenario.
7. Describe consequences if a new VPC is not routed through inspection and how a coverage scan catches it.
8. Write a short ADR for the decision with the largest blast-radius impact.

**Grading criteria:** clear decision vs. execution roles; defined access boundaries; anti-bypass controls; time-bounded exceptions; operational continuity; measurable evidence. A neat diagram without clear incident accountability fails.

## 18. Review Questions

**1. A VPC has standard security groups, yet outbound Internet traffic flows directly without crossing the shared egress gateway. Can that VPC count as fully protected by the gateway?**

No. Verify actual enforcement paths. Security groups are dedicated controls, not proof that traffic traverses egress inspection.

**2. An app team asks for permanent access to the management subnet to speed up debugging a deployment bug. Who should approve?**

Never approve solely for “fast deployment.” Review against baselines, least privilege, asset scope, and time limits; deviations require authorized policy/risk-owner sign-off or safer technical alternatives.

**3. SOC spots suspicious DNS queries yet cannot identify the source IP's owner. Is this solely SOC's fault?**

No. IP, identity, asset, and owner mapping spans platform and asset-management teams. Set RACI for enrichment and inventory hygiene to improve SOC traceability.

**4. Why does a federated model still need central guardrails?**

Because self-service must never erode minimum baselines or open bypass paths across zones/tenants. Guardrails set bounds while app teams tune policies safely inside them.

**5. Does a shared control hitting 99.9% uptime prove network security efficacy?**

No. Uptime does not prove accurate policies, full coverage, zero bypasses, alert quality, or timely exception cleanup. Pair operational metrics with security efficacy testing.

---

## 19. Pre-Operations Checklist for Shared Network Controls

- [ ] Control objectives and threat scenarios are documented.
- [ ] Applicability scope, enforcement points, and potential bypass paths are verified.
- [ ] Assigned control/policy owner, platform owner, risk owner, and incident contacts with backups.
- [ ] RACI for changes, exceptions, incident response, and recovery is ratified.
- [ ] Baselines, policy precedence, self-service bounds, and admin rights are defined.
- [ ] Request, review, apply, rollback, and rule-revocation workflows exist.
- [ ] Exceptions have expiration dates, approval evidence, and post-expiry verification.
- [ ] Logs and telemetry are complete with alerts for dropped log sources.
- [ ] Failover, degraded modes, and blast-radius impacts are tested.
- [ ] Asset inventory links to control inventory and deployment state.
- [ ] KPIs cover coverage, drift, compliance, detection, and operational accountability.
- [ ] ADRs, service catalogs, runbooks, and next review dates are ready.

**Takeaway:** shared network controls succeed when an organization can pinpoint **which control protects which connection, which policy is active, who holds change authority, who operates during faults, and what evidence proves efficacy**. Clear ownership turns defensive architecture into an operable, auditable, and continuously improving system.
