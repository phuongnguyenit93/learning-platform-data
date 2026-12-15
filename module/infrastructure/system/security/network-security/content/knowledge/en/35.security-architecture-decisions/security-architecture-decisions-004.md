# Centralized Control vs. Distributed Control in Network Security Architecture

## 1. Why Is This a Critical Architectural Decision?

An organization operating multiple branches, data centers, and cloud accounts must decide **who decides security policies** and **which devices enforce those decisions**. For example, a rule stating “non-compliant devices cannot access the management network” may be authored in a central system, enforced at every VPN gateway, firewall, or agent, and must continue operating during WAN outages.

Two common design models are:

- **Centralized control:** an orchestrator or central suite of services holds authority to define, distribute, or approve state/policies across multiple components. “Centralized” can mean **logically centralized** even when the service runs across multiple nodes and redundant regions.
- **Distributed control:** multiple independent or semi-independent components participate in making decisions, computing, or managing state across network domains; they may synchronize information, coordinate via protocols, or follow a shared set of principles.

Neither model is universally more secure. **Centralized** unifies policy and visibility, yet increases dependency and the damage if the central control point is hijacked. **Distributed** continues operating locally if central links drop, yet creates challenges in policy consistency, versioning, privilege separation, and investigation.

This lesson belongs to the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module. Centralized/distributed control decisions arise in network segmentation, firewalls, VPNs, IDS/IPS, DNS, connection authentication, zero trust, wireless networking, cloud networking, and threat modeling.

### 1.1. Learning Objectives

After this lesson, you can:

1. Distinguish the **control plane, management plane, data plane**, and the **policy decision/policy enforcement** model.
2. Explain the difference between logically centralized control and a single-machine system; and between distributed control and distributed enforcement.
3. Analyze trade-offs across consistency, latency, availability, blast radius, complexity, and regional autonomy.
4. Design a **hybrid** architecture with shared policies, local enforcement, redundancy, and offline behavior.
5. Build a decision matrix, ADR record, rollout plan, failure-mode tests, and effectiveness metrics.
6. Identify risks from privileged control accounts, policy propagation, drift, stale policies, and split-brain.
7. Set appropriate verification criteria for firewalls, VPN/ZTNA, IDS/IPS, cloud, Kubernetes, and DNS systems.

> **Key point:** Distinguish **where a decision is authored** from **where the final decision for each request is evaluated** and **where traffic is blocked/permitted**. Centralizing policy management does not require routing every packet through a central choke point.

## 2. Terminology: Control, Management, Data, and Policy

### 2.1. Three Planes in Networking

| Plane | Role | Examples |
|---|---|---|
| **Data plane (forwarding plane)** | Forwards, blocks, routes, or processes live traffic based on existing state | Switch ASIC, firewall packet engine, proxy, eBPF datapath |
| **Control plane** | Computes and updates network control state: routes, adjacencies, policy decisions, or forwarding config | BGP/OSPF, SDN controller, network policy controller |
| **Management plane** | Administers devices, accounts, configuration, monitoring, and lifecycle orchestration | CLI/API, controller UI, GitOps, inventory, AAA, telemetry |

Depending on the platform, a function may straddle plane boundaries. For instance, a controller manages policies via API (management), computes and distributes rules (control), and a firewall applies rules when processing flows (data).

**Do not equate centralized control with hairpinning traffic through a central hub.** You can have one place defining policy while hundreds of edge nodes enforce locally. Conversely, a central firewall gateway may concentrate traffic paths while configuration decisions remain distributed across teams.

### 2.2. Policy Administration, Decision, Enforcement, and Information

In access-control architecture, functions can be assigned as:

- **Policy Administration Point (PAP):** where authors and administrators create, edit, and approve policies.
- **Policy Decision Point (PDP):** component that evaluates attributes/requests and decides permit, deny, or additional conditions.
- **Policy Enforcement Point (PEP):** component that enforces decisions: firewall, reverse proxy, VPN gateway, service-mesh proxy, or workload agent.
- **Policy Information Point (PIP):** attribute sources supporting decisions: identity, device posture, asset labels, location, risk signals.

These functions may be co-located or separated. They are **logical roles**, not necessarily one-to-one with specific processes or machines.

Example: a centralized PAP stores the policy “only admin groups enter the management subnet”; PDPs run on the controller or per gateway; PEPs are branch firewalls. Running PDPs locally does not imply the PAP must also be distributed.

### 2.3. Different Dimensions of “Centralized/Distributed”

A system can simultaneously:

- Centralize **policy authoring/approval**.
- Distribute **where PDPs run**.
- Distribute **where PEPs run**.
- Centralize **audit/telemetry ingestion**, with local log buffering.
- Centralize **identity management**, with short-lived caches/credentials at sites.
- Distribute **redundant systems** while allowing only one valid leader at a time.

When describing an option, specify **what is being centralized**; stating “the architecture uses a centralized model” without naming the functions is insufficient for an Architecture Decision Record (ADR).

## 3. Three Common Placement Models

### 3.1. Centralized Control: Single Logical Orchestration Authority

~~~mermaid
flowchart TD
    A["Policy authors / Security governance"] --> P["PAP + Controller logic"]
    P --> R["Policy version, approval, audit"]
    P --> E1["PEP: Firewall site A"]
    P --> E2["PEP: Cloud gateway site B"]
    P --> E3["PEP: Workload agent site C"]
    E1 --> D1["Traffic A processed at A"]
    E2 --> D2["Traffic B processed at B"]
    E3 --> D3["Traffic C processed at C"]
~~~

A central controller can push policies to distributed nodes. **There is no need to send every packet to the controller**: nodes enforce rules in the data plane. Controllers should be deployed with HA, version control, and strict access separation.

**Pros:** provides a single source of policy truth, reduces standard drift, simplifies auditing, and pushes synchronized changes across many locations.

**Risks:** controller account compromise affects many sites; control-plane or WAN outages block policy updates/onboarding; a flawed mass rollout creates a large blast radius.

### 3.2. Distributed Control: Domains with Decision Authority

~~~mermaid
flowchart LR
    G["Shared Principles / Governance"] --> A["Local controller A"]
    G --> B["Local controller B"]
    G --> C["Local controller C"]
    A <--> B
    B <--> C
    A --> EA["PEP site A"]
    B --> EB["PEP site B"]
    C --> EC["PEP site C"]
~~~

Each site or domain maintains policy/decision state, decides within delegated bounds, and synchronizes via protocols or governance mechanisms.

**Pros:** regional autonomy, fast local response, fault isolation to a single controller when properly designed.

**Risks:** drift, version conflicts, hard-to-verify consistency, difficulty revoking privileges instantaneously across all domains, and more management paths to defend.

### 3.3. Hybrid: Shared Governance, Local Decisions or Enforcement

~~~mermaid
flowchart TD
    GOV["Central governance / PAP / IAM"] --> V["Signed versioned policy release"]
    V --> C1["Local PDP site A"]
    V --> C2["Local PDP site B"]
    V --> C3["Local PDP cloud region C"]
    C1 --> P1["PEP A"]
    C2 --> P2["PEP B"]
    C3 --> P3["PEP C"]
    P1 --> L1["Local audit buffer"]
    P2 --> L2["Local audit buffer"]
    P3 --> L3["Local audit buffer"]
    L1 --> SIEM["Central SIEM / analytics"]
    L2 --> SIEM
    L3 --> SIEM
~~~

This is often worth considering for multi-branch/cloud networks: **policy intent** has a shared owner, while attribute evaluation or enforcement sits near services, backed by freshness checks, synchronization, versioning, and explicit exception authority.

Hybrid does not eliminate all risk: if a flawed global policy distributes widely, many sites are still impacted. Canary rollouts, emergency stops, validation, and rollback remain essential.

## 4. Comparing Trade-offs Across System Characteristics

| Criterion | Centralized control | Distributed control | Decision question |
|---|---|---|---|
| Policy consistency | Easier to govern a canonical source; PEP state still has propagation delay | Harder when local owners modify independently | Must changes take effect simultaneously everywhere? |
| Decision latency | Can be high if every request queries a remote PDP | Local PDP near users/workloads can be faster | Is the PDP on the request's critical path? |
| Survivability during WAN loss | Depends on local cache and fail behavior | Local controllers can continue within bounds | How long must a site run autonomously? |
| Misconfiguration blast radius | Potentially huge if bad policy pushes widely | Often isolatable per domain; sync bugs still spread | How many sites can one bad decision impact? |
| Compromise blast radius | Central controller/credentials are high-value targets | More controllers/keys, more entry points | Who holds rights to alter network-wide policy? |
| Audit and compliance | Easy to aggregate approvals; must verify per-site enforcement | Distributed evidence; must normalize collectors/timestamps | Can you prove which rules every PEP actually runs? |
| Scalability | Needs sharding/HA to avoid controller bottlenecks | Scales per domain; adds sync overhead | Node count, update rate, and event rate? |
| Operations and cost | Fewer logical admin planes, but controller needs protection/HA | Coordination, standardization, and regional expertise costs | How many domains can ops realistically manage? |
| Regional autonomy | Requires designing exceptions/delegation | Fits when regions have distinct requirements | What local compliance rights do sites hold? |
| Incident remediation | Fast network-wide changes if controller works | Affected regions can be handled independently | What are emergency rights and rollback procedures? |

**There are no absolute scores.** Measure/estimate on your actual environment: a logically centralized architecture can be physically distributed for HA; a distributed architecture may still rely on a shared IAM or DNS source.

## 5. Control Is Not Equivalent to Enforcement

This is the most critical boundary in making the decision.

Suppose a rule states: *Payments workloads may only connect to the database over TLS from authorized identities.*

There are at least three ways:

1. **Central per-request decision:** PEP queries a remote PDP as needed; decisions reflect freshest attributes yet add latency and failure risk if the PDP/WAN is unreachable.
2. **Central rule distribution, local PEP decision:** rule sets or policy snapshots push to sidecars/firewalls; low latency, but requires managing **freshness** and handling expired rules.
3. **Local authority builds rules within delegated limits:** suits autonomous zones, but must prevent local exceptions from bypassing mandatory org-wide guardrails.

Separate three questions:

- **Who is the source of truth for intent?**
- **Who computes the decision from intent and current attributes?**
- **Who blocks traffic if the decision is deny?**

Failing to separate them can cause a design doc to accidentally place a central service on every hot request path, creating a bottleneck/SPOF when periodic policy sync would suffice.

### 5.1. Decision Timing and Consistency

A local PDP may use caching. When a user's privileges are centrally revoked, offline PDPs may not learn the update immediately. Therefore:

- For **privileged configuration commands** or high-risk rights, require online checks or very short-lived credentials.
- For **already permitted connections** in systems requiring autonomous operation, allow last-known-good for a strictly bounded period if the risk is accepted.
- For **highly sensitive assets**, missing verification data or invalid policies may require default deny.
- For **operational safety systems**, dropping all connections when a controller disconnects can cause major harm. Design safe states per flow class rather than one fail-open/fail-closed formula across the whole network.

Explicitly document **validity duration, versioning, clocks, revocation mechanisms, and emergency overrides**. Saying “caching helps HA” is incomplete without specifying how long stale policy is tolerated.

## 6. Failure Modes: What Happens When the Control Plane Fails?

### 6.1. Failures to Model

| Failure | Centralized control | Distributed/hybrid | Accompanying measures |
|---|---|---|---|
| WAN to controller severed | PEPs may keep old rules or stop requesting new decisions | Local PDPs continue within bounds | LKG, TTL, health checks, fail behavior rules |
| Controller/leader down | Updates/authorizations risk disruption | Other domains continue if truly independent | HA, quorum, backups, multi-zone |
| Central controller hijacked | Malicious policy can reach every site | Compromise impact potentially bounded per domain | Least privilege, policy signing/approval, canary, separated audit |
| Site controller hijacked | No local copy if purely centralized | Affects one region, or spreads via federation | Privilege boundaries, key scoping, cross-domain checks |
| Slow sync or dropped events | PEPs lack newly approved rules | Regions diverge in policy | Version/ack, convergence SLO, drift monitoring |
| Split-brain, concurrent writes | Multiple leaders issue conflicting commands if HA flawed | Multi-writer produces incompatible rules | Consensus/lease/fencing, conflict policy |
| Stale identity metadata | PDP lacks attributes to decide | Sites hold differing identity caches | Freshness, revoke/lease, fail-behavior evaluation |
| Flawed policy release | Mass rollout causes widespread outage | Site-local choices isolate impact but hinder detection | Staging, diff, canary, rollback |
| Loss of logging/SIEM | Hard to investigate globally | Local queues curb log loss yet consume resources | Buffers, integrity, retention, backpressure |

In every scenario, clarify **what the data plane is still doing**. A switch may keep forwarding via its forwarding table when the controller drops, while new route changes or new authorizations stall. Never infer generic behavior solely from labels like “SDN” or “distributed.”

### 6.2. Fail-Open, Fail-Closed, and Fail-Static

- **Fail-open:** when no decision arrives, allow certain traffic to proceed. Boosts availability yet can relax access control.
- **Fail-closed:** when verification/decision conditions are missing, deny. Cuts unauthorized access risk yet can disrupt service.
- **Fail-static / last-known-good (LKG):** retain verified rules for a defined duration. Preserves services yet introduces **stale policy** risk and delayed revocation.

Terms vary by product. In an ADR, describe **concrete behavior**, such as:

> When connectivity to the central PDP is lost for 10 minutes, established flows in service group A continue under verified rules; new administrative connections requiring online checks are denied; after TTL expires, policy B takes effect per approved emergency state.

The 10-minute figure is **purely illustrative**, not a universal security standard. Final behavior must reflect service needs, sensitivity, applicable regulations, and technical PEP capabilities.

### 6.3. Distinguish Availability Failures from Integrity Failures

An unreachable controller is one failure mode; an **operational controller serving bad or hijacked policy** is usually far more dangerous. HA redundancy addresses availability only; if all HA nodes share compromised credentials or release pipelines, they will faithfully distribute malicious rules together.

Separate controls across dimensions:

- **Availability:** HA, redundant zones, queues and local rule survivability, capacity planning.
- **Integrity:** policy reviews, privilege separation, release signing/verification where feasible, auditing, drift detection, and rollback.
- **Confidentiality:** securing APIs/secrets and state, protecting the management plane, encrypting control channels.
- **Accountability:** authenticating authors/deployers, preserving approval history, and investigating changes.

## 7. Policy Consistency and Convergence Time

In distributed systems, the question is not just whether a policy is approved, but **how many locations have applied that exact version**, when, and how it is confirmed.

Suppose policy `P42` releases at 09:00 UTC to 300 firewalls/agents. Some nodes may apply it at 09:00:02, others at 09:00:12, and an offline node at 10:00. During that window, a connection might be allowed at site A while denied at site B.

### 7.1. Desired State and Observed State

~~~mermaid
flowchart TD
    A["Author & approve policy version P42"] --> B["Publish signed/validated release"]
    B --> C["Distribute to PEPs / local PDPs"]
    C --> D["Validate syntax, dependency, signature"]
    D --> E{"Can apply safely?"}
    E -->|"Yes"| F["Atomically activate compatible snapshot"]
    E -->|"No"| G["Reject, keep approved LKG, alert"]
    F --> H["Report applied version / result"]
    G --> H
    H --> I["Reconcile desired vs observed"]
    I --> J{"All required nodes within SLO?"}
    J -->|"No"| K["Investigate gaps; pause rollout / rollback"]
    J -->|"Yes"| L["Close change with evidence"]
~~~

Systems implement atomic rule application differently; **never assume** a device guarantees all-or-nothing updates across bulk rule changes. Before deciding on an architecture, verify product execution semantics and connection-preservation requirements.

### 7.2. Design Aspects That Must Be Documented

- **Versioning:** policy ID/hash, author, approver, release timestamp, effective-from, TTL.
- **Acknowledgement:** receiving a bundle differs from *successfully activating* it. Verify actual applied version/health.
- **Convergence:** delay between publish time and when critical PEPs enforce the new rule.
- **Reconciliation:** automatically detect desired vs. observed discrepancies, especially after network outages/restarts.
- **Conflict resolution:** global guardrails vs. local exceptions; which rule wins when overlapping?
- **Rollback:** revert to a compatible snapshot without accidentally restoring a rule revoked for a vulnerability.
- **Audit:** change records not just on the controller but on PEPs too, with timestamps and outcomes.
- **Time sync:** NTP/PTP and clock uncertainty when policies carry effective dates or cert/token TTLs.

Define consistency levels by **decision class**, rather than forcing every network element onto one tier. Revoking a compromised admin's access differs from updating a telemetry classification rule.

### 7.3. Consistency and Availability During Network Partitions

When controllers/sites are split by a network partition, a system cannot automatically guarantee both unrestricted access to the latest state and full decision responses in every case. Designs must state priorities:

- Retain **locally verified decisions**, accepting potentially stale state.
- Deny **new decisions** requiring unsynchronized central info.
- Permit **approved emergency operating modes** for selected essential flows.
- Reconcile per policy/version precedence once communication restores.

Avoid oversimplifying to “distributed always has availability” or “centralized is always consistent.” HA, quorums, leases, network quality, and data-access patterns dictate real behavior.

## 8. Control-Plane Trust Boundaries and Threat Model

The control plane is a **high-value target**: hijacking policy-write authority can open access to many assets simultaneously.

### 8.1. Assets to Protect

- Policy repositories, approval records, and release workflows.
- Controller APIs, service accounts, authentication tokens, signing keys, and mTLS certificates.
- Rule distribution channels to firewalls, SDN switches, agents, or proxies.
- State and credentials from IAM/IdP, device posture, CMDB, and cloud metadata.
- Local caches, bootstrap configs, and emergency overrides.
- Audit logs/config diffs/telemetry supporting detection and investigation.

### 8.2. Attack Vectors to Analyze

| Threat scenario | Potential weakness | Appropriate controls |
|---|---|---|
| Controller credentials exposed | Shared admin, long-lived tokens, no MFA | SSO/MFA, scoped service identities, JIT/PAM, rotate/revoke |
| Attacker injects malicious policy | Overly broad write APIs, no review | RBAC, approval, schema validation, policy tests, audit |
| Spoofed policy-receiving node | Lack of mutual authentication | mTLS/host identity, device attestation where supported |
| Policy bundle tampered in transit | Weak transport or signing | Verified TLS, checksums/signatures, version binding |
| Local site bypasses guardrails | Overly broad exception rights | Global invariants, policy hierarchy, restricted write scopes |
| Replay old policy | No anti-rollback/version gate | Monotonic revisions/leases, expiry, revocation channels |
| Controller overload/DoS | PDP on every request, missing limits | Caching, capacity, rate limits, HA, circuit breakers |
| Logs altered or dropped | Same admin controls both policy and logs | Remote audit, separation of duties, integrity, local buffers |
| Federation trust abused | Controller A trusted unconditionally by B | Trust boundaries, scoped identities and policies |
| Weak default bootstrap | Shared bootstrap secret, unrotated | Safe onboarding, short-lived enrollment, secret vaults |

**Zero trust** does not require a central PDP to inspect every packet. The philosophy emphasizes verifying identity/context, limiting privilege, never trusting implicitly by network location, and continuously monitoring within technical capabilities. PDP/PEP placement can blend centralized and distributed elements.

### 8.3. Separation of Duties Between Policy Authors and Operators

Some changes require independent authors and approvers; emergency changes follow separate procedures with post-hoc audits. Rules should clarify:

- Who proposes rules, who approves them, and who releases them network-wide?
- Who edits local-only exceptions, and what are the exception bounds?
- Who creates service accounts/controller keys, and who can revoke them?
- Can central, site, application, tenant, and read-only auditor roles be separated?
- If the identity provider goes down, what can devices still do and for how long?

This is an **organizational design** challenge as much as a protocol/software challenge.

## 9. Practical Applications in Network Security

### 9.1. Firewall Policy and Segmentation

**Centralized:** define network policy intent and manage via a firewall manager with review workflows, baseline exports, and group-based publishing.

**Distributed:** site firewalls enforce locally; sites may apply local emergency rules within permitted bounds.

**Hard decisions:** do global policies override local exceptions? How do you prevent a broad central rule from opening unauthorized VLAN/VRF access? If a firewall goes offline, which policy version does it retain?

**Must test:** user→management paths denied; app→DB restricted to exact ports; IPv4 and IPv6; NAT/routing/overlays; allow/deny tests across multiple source zones.

### 9.2. SDN and Controllers

In many SDN architectures, network programming is orchestrated by a logically centralized control plane, yet controller clusters can be physically distributed and forwarding devices still process packets locally.

Design checklist:

- HA clusters, leader/quorum, failure domains, and recovery times.
- Southbound API security, TLS/mTLS, and flow-table modification privileges.
- Blast-radius limits if a controller is compromised or policy is wrong.
- Controller-loss behavior: existing forwarding state, flow expirations, fail-safe rules, and new connections.
- Flow-table monitoring and drift between desired/applied states.

Do not assume “controller dies so the network stops” or “everything keeps running” without inspecting product design, flow TTLs, and local capabilities.

### 9.3. Identity, VPN, and ZTNA

A **centralized PAP/identity** store can hold org roles, user groups, trusted devices, and per-app policies. **Distributed PEPs** sit at VPN concentrators/ZTNA connectors near sites.

Privileged access usually demands rapid revocation and online checks or short-lived tokens. Certain high-availability traffic may keep already-issued sessions under bounded monitoring during IdP outages per approved risk policy.

Distinguish:

- Does losing the **IdP/PDP** block new sessions, existing sessions, or both?
- How fast does offboarding revoke a user across every site?
- Are credential caches bounded, encrypted, and audited?
- Does VPN/ZTNA grant access to all segments post-authentication by default? (It should not.)

### 9.4. IDS/IPS and NDR

**Centralized detection:** SIEM/analytics ingest alerts from multiple sensors and apply cross-region context, aiding correlation and threat hunting.

**Distributed detection/prevention:** IPS/NDR sensors at sites/segments inspect traffic locally without hauling full PCAPs across the WAN. Signatures and rules can still be shared via a central manager.

Decisions to separate:

- Sending alerts/logs centrally is **different** from forcing all traffic through one sensor.
- One bad signature pushed globally can block valid traffic across many sites.
- Sites losing WAN need to keep blocking via local rules, though IOC updates pause.
- Require log buffering, integrity checks, retention, and telemetry-loss alerts.
- Signature distribution needs canary/rollback and pruning of stale exceptions.

### 9.5. DNS Security

An organization may maintain **centralized DNS filtering policies** (domains/categories/threat feeds) while resolvers enforce at each site or cloud region.

Key trade-offs: DNS latency, caching, DNSSEC validation where applicable, split-horizon, stale blocklists, DoH/DoT outside managed resolvers, and WAN-outage operation. When blocklists go stale, define local rules, validity caps, and accepted risk. Forcing all queries through a distant resolver raises latency and creates bottlenecks.

### 9.6. Wi-Fi, NAC, and Connection Access Control

Central wireless controllers/NACs assign SSID/VLAN/role policies, while APs/switches enforce 802.1X, dynamic VLANs, or ACLs depending on platform.

Evaluate:

- When controllers or RADIUS/AAA are unreachable, can new clients authenticate?
- How long do connected clients stay active? Are there safe fallbacks for specialized devices?
- Do sites require offline survivability, local authentication, or cached authorization?
- Can a role-mapping change cause widespread disruption?

Do not assume all APs behave identically; behavior depends on controller mode, firmware, and AAA implementation.

### 9.7. Cloud Networking and Kubernetes

In the cloud, policy intent can be managed centrally via IaC/GitOps and organization guardrails, while enforced across VPCs/VNets, security groups, gateways, and workloads.

In Kubernetes, a control plane distributes **NetworkPolicies** to nodes; enforcement depends on the CNI plugin and platform capabilities. Identical NetworkPolicy names do not guarantee identical handling of all traffic types or egress if plugins, routes, or host networking differ.

Questions to answer: which policy version is applied on which nodes, how dynamic labels update, how service mesh and network policies overlap, what state a cluster holds if disconnected from GitOps/controllers, and who can edit namespace exceptions?

## 10. Deciding via Non-Functional Requirements and Risk

Do not start with “which technology is popular,” but rather: **what must remain true when the system works and when it fails?**

### 10.1. Dimensions to Measure

| Criterion | Verifiable definition |
|---|---|
| **Decision latency** | p95/p99 time to permit/deny requests with PDP online/offline |
| **Policy propagation SLO** | Percentage of PEPs applying target policy within a time window |
| **Availability** | Ability to sustain permitted flows and block invalid ones when controller/WAN fails |
| **RTO** | Time to restore policy control/distribution after an incident |
| **RPO** | Acceptable loss of state/admin changes during recovery, if any |
| **Revocation delay** | Maximum time from revocation decision until relevant PEPs stop permitting |
| **Blast radius** | Sites/assets/flows potentially affected by one flawed policy/config/credential |
| **Audit completeness** | Percentage of nodes reporting applied version, change actor, outcome, and timestamp |
| **Operational autonomy** | How long a site must continue critical duties if WAN/central fails |
| **Complexity/cost** | Costs of HA, controllers, domain operations, training, and drift control |

Never write `five nines` or “policy converges in 1 second” into a design without ways to measure and verify it. SLOs must specify workloads, node counts, network zones, measurement points, and failure conditions.

### 10.2. Sample Weighted Evaluation Matrix

Example **solely to illustrate methodology**, not empirical results:

| Criterion | Example weight | Centralized | Distributed | Hybrid |
|---|---:|---:|---:|---:|
| Unified governance | 25% | 5 | 2 | 4 |
| Site survivability on WAN loss | 25% | 2 | 5 | 4 |
| Misconfiguration isolation | 20% | 2 | 4 | 4 |
| Fast privilege revocation | 15% | 4 | 2 | 4 |
| Low operational complexity | 15% | 4 | 2 | 3 |

Example scale from **1 (poor fit) to 5 (good fit)**. Scores are debated by the design team and must rest on **real data**; never treat table numbers as universal truths across products. Notably, an HA central controller with local caching can achieve higher survivability than an online-only central PDP; hybrid can be more complex than some distributed models.

Example formula (once ratings and weights are agreed):

\[
\text{Weighted score} = \sum_i \text{Weight}_i \times \text{Rating}_i
\]

Scoring only structures discussion. For **mandatory** requirements like maintaining network access safely or protecting data, options failing to comply must be disqualified regardless of total score.

### 10.3. Real-Time Decision Questions

An application serving 100,000 requests/second should not automatically call a PDP hundreds of milliseconds away on *every packet* simply because policy is centrally governed. Yet that does not mean a local PDP suits every decision: a privileged firewall configuration command can tolerate waiting for online verification.

Separate:

- **Per-packet enforcement:** close to the data plane, ultra-latency-sensitive.
- **Per-session/per-request authorization:** can use local PDP/caching or online checks per risk and latency budget.
- **Policy deployment:** event-driven or orchestration cycles requiring consistency, approval, and rollback controls.
- **Emergency revocation:** may require priority alert/revocation channels and very short leases.

Each class has distinct failure modes and SLOs.

## 11. Designing Hybrid Models with Guardrails and Local Autonomy

A frequently useful pattern: **central intent + local execution + bounded autonomy**.

### 11.1. Proposed Components

1. **Central PAP/policy repository:** versioned, code-reviewed, separated approvers/publishers, audited; defines org-wide guardrails.
2. **Release controller:** validates schemas, compatibility, precedence rules; deploys via canary with rollback.
3. **Local PDP or rule compiler:** receives policy versions, verifies source, applies site constraints, rejects malformed or stale bundles when needed.
4. **Local PEP:** firewall, sidecar, gateway, agent; independent of network RTT for per-packet processing.
5. **Identity/attribute sources:** trusted, TTL-bounded, cache-limited; receives revocations over defined channels.
6. **Telemetry and reconciliation:** applied versions, policy hashes, drift, denied/allowed flows, latency, health.
7. **Emergency channel:** OOB management path, time-limited break-glass access, audited and scope-constrained.

### 11.2. Policy Hierarchy

A design can layer:

- **Global mandatory guardrails:** forbid certain flows, always encrypt admin traffic, expose no sensitive ports to the Internet.
- **Regional policies:** adapt to data regulations, ISP/site topologies, and local needs without weakening guardrails.
- **Application/team policies:** permit workload access within approved boundaries.
- **Emergency exceptions:** include owner, justification, narrow scope, expiration, approval, and post-audit.

Precedence rules must be explicit. For example, **mandatory guardrail denies always override local policy allows**; yet test interactions across layers—including active exceptions, rule ordering, and how devices compile policies.

### 11.3. Conceptual Policy Descriptor Example (Not Directly Executable)

~~~yaml
policy_release:
  id: "network-security-P42"
  created_at_utc: "2026-11-28T09:00:00Z"
  approved_by_role: "security-architecture"
  global_guardrails:
    - "deny direct user-zone to management-zone"
    - "require encrypted administrative channels"
  local_delegation:
    allowed:
      - "allow app-to-db on approved ports within owned site"
    forbidden:
      - "override global mandatory guardrails"
  delivery:
    rollout: "canary-then-waves"
    require_approved_source: true
    verify_release_signature: true
  local_runtime:
    keep_last_verified_snapshot: true
    # Value below is a learning assumption, not a general recommendation.
    max_stale_minutes: 15
    deny_new_privileged_sessions_when_stale: true
  assurance:
    report_applied_version: true
    report_policy_hash: true
    alert_on_drift: true
    protect_audit_log: true
~~~

This is an illustrative **logical model**, not syntax for any specific firewall, CNI, or controller. Policy signing, TTLs, rollback, atomic apply, and local override permissions must be confirmed against actual products before entering an ADR.

Never assume “15-minute staleness” is universally safe. Certain dangerous privileges demand much shorter windows; critical sites require bespoke offline scenarios and compensating controls.

## 12. HA Architecture and Handling Split-Brain

**Logically centralized** does not mean one server. Multiple controller/API replicas can span availability zones. Still, HA must clarify:

- Can multiple replicas **read/write concurrently**, or does only one leader write?
- How do nodes know the current leader? Are quorum/lease/fencing mechanisms preventing split-brain?
- When the network splits in two, can either side accept new policy changes?
- How are half-rolled-out changes handled?
- How do certificate/secret rotations work if replicas lose contact?
- Which audit log is authoritative if events duplicate or arrive out of order?
- How do rollback policies prevent replaying a security-revoked version?

**Quorums** prevent two node groups from both thinking they can write, yet lacking quorum means part of the system cannot accept new changes. Reflect this in availability criteria: *change control may pause while PEPs keep enforcing existing verified rules*.

### 12.1. Disaster Recovery Goes Beyond Restoring the Controller

Recovery also depends on:

- Backups of policy repositories, secrets/CA, schemas, and proper access rights.
- Whether PEPs can verify policy bundles and trust new certificates post-DR.
- Whether DNS, NTP, IAM, VPN, management networks, and controller routes recover in the right order.
- Distinguishing the RTO/RPO of **publishing new policies** from **protected live traffic**.
- Whether failing over to a standby controller pushes untested policies everywhere at once.

DR drills should test data-plane traffic, audit logs, and admin privileges—not just whether the controller UI loads.

## 13. Phased Rollout to Shrink Blast Radius

Even a sound diagram can trigger outages through poor rollout practices. Rollout processes should:

~~~mermaid
flowchart TD
    A["Define requirements, threat model, ADR"] --> B["Inventory PEP, identities, policy dependencies"]
    B --> C["Lab: validate precedence + failure behavior"]
    C --> D["Canary low-risk site"]
    D --> E{"Health, deny/allow, audit meet thresholds?"}
    E -->|"No"| F["Pause, rollback, investigate"]
    F --> C
    E -->|"Yes"| G["Wave rollout by failure domain"]
    G --> H["Check applied version + drift"]
    H --> I{"All critical paths pass?"}
    I -->|"No"| F
    I -->|"Yes"| J["Operational handover + continuous monitoring"]
~~~

### 13.1. Before Rollout

- Inventory controllers, PEPs, service owners, sites, network paths, and out-of-band management paths.
- Capture config baselines and test legitimate traffic across zones: VPN→app, app→DB, user→management (deny), DNS resolvers, cloud egress, IDS/IPS telemetry.
- Define guardrails that must never be relaxed, even during rollback.
- Verify controller HA, IAM, certificates, policy signing/validation, and offline modes.
- Set SLOs for propagation, revocation, and logging efficacy.
- Prepare change approvals, contacts, windows, stop conditions, rollback plans, and recovery permissions.

### 13.2. During Rollout

- Roll out via canary/waves aligned to **failure domains**: per site, region, tenant, or workload group; never deploy everywhere simultaneously just because the controller allows it.
- Watch allow/deny counts, error rates, firewall/agent CPU, latency, session drops, propagation lag, applied policy versions, and drift.
- Test from multiple sources: management VLAN, user VLAN, VPN, cloud VPC, IPv4/IPv6.
- If a PEP acknowledges receipt but fails to activate or partially rolls back, do not mark the rollout complete.
- Halt immediately if legitimate traffic breaks, admin access locks out, out-of-policy permits appear, or auditing fails.

### 13.3. After Rollout

- Collect config diffs, hashes/versions, approval/release history, and asset owner sign-off.
- Exercise controlled WAN partition/IdP outage drills as planned.
- Clean up temporary exceptions, unneeded tokens/controller credentials, and risky old versions.
- Review drift regularly and triage findings by impact.

## 14. Failure-Mode Testing and Observability Methods

Fault tests must run in lab/staging or **approved** production windows with stop and recovery plans. Never shut down live controllers or sever real WAN links to prove a design without authorization.

| Test case | Objective | Evidence to collect |
|---|---|---|
| Sever site→controller link | Verify local decisions, TTLs, and data-plane survival | Policy versions, connection outcomes, logs, time to recovery |
| Stop one replica/controller | Evaluate HA/leader election | Failover duration, API errors, split-brain alerts |
| Bad policy on canary | Verify rollback and blast radius | Affected PEP count, detection, rollback time |
| Revoke user/token | Measure revocation propagation | Revocation timestamp, PDP/PEP outcomes, clock skew |
| Reboot PEP while offline | Test bootstrap/last-known-good and trust | Loaded rule version, verification success/failure |
| Local policy conflicts with global deny | Check precedence order | Allow/deny outcomes, applied configuration |
| Simulated controller key/account compromise | Test identity/secret recovery | Revocation, rotation, logs, rejection of forged policies |
| SIEM collector unreachable | Test local buffering and integrity | Queue depth, log loss, clean restore/replay |
| NTP or certificate failure | Verify fail behavior and alarms | Notifications, allow/deny outcomes, recovery |
| Site pushes stale policy | Test anti-rollback and stale handling | Rejection logs, release version, safe operation |

**Results from one source are insufficient** to claim “all sites enforce properly.” Combine live PEP state, logs, config hashes, and end-to-end test traffic. Record sensor locations, UTC timestamps, network topology, and any data gaps.

### 14.1. Metrics Worth Tracking

~~~text
Policy propagation lag:
  applied_at_utc(PEP) - published_at_utc(release)

Convergence coverage:
  required PEPs applying exact target version / total required PEPs

Policy drift rate:
  PEPs where actual config differs from desired / total PEPs checked

Revocation latency:
  time from logged revocation -> confirmed deny at PEP

Control-plane availability:
  percentage of time API/PDP responds within defined SLO

Protected service availability:
  percentage of time valid services maintain connectivity within separate SLO
~~~

Do not merge the last two availability metrics. 100% controller availability does not guarantee valid services aren't misblocked; a brief controller pause does not drop all sessions if PEPs retain verified rules.

Beyond averages, track p95/p99 propagation and break out by region/site/firmware/plugin version—especially for distant sites or poor links.

## 15. ADR Example: Network Policy for a Multi-Branch Organization

### 15.1. Context

Suppose an organization has 30 branches, two cloud regions, and a suite of critical apps. Each site has its own firewall, admin VPN, and local DNS resolver. The company needs consistent access control and fast incident response, yet several branches experience brief WAN drops.

Options considered by the design team:

- **A — Fully centralized PDP:** all critical decisions depend on reaching a central service.
- **B — Independent per-site control:** each branch manages rules independently, syncing manually or via federation.
- **C — Central policy intent + local PDP/PEP:** shared policy versioning, local enforcement with bounded exceptions, centralized audit with local buffering.

Example figures are educational assumptions, not descriptions of a real production system.

### 15.2. Requirements and Constraints

- Forbid direct access from user zones to management zones at all branches.
- Admin VPNs require strong authentication, with revocations enforced per org policy.
- WAN outages must not break essential authorized internal traffic, nor turn into default access widening.
- Global policies require approval, versioning/rollback, and verifiable applied state.
- High-blast-radius changes must roll out in waves.
- Logs must support network incident forensics with UTC timestamps and appropriate retention.

### 15.3. Rationale for Selection

**A** favors governance, yet every remote online decision faces latency/WAN exposure; adding local caches effectively pushes part of the decision down to sites anyway.

**B** grants local autonomy, yet drifts easily and struggles to revoke access or enforce uniform approvals when site staff and firmware vary.

**C** centralizes intent governance, keeps **PEPs per site** without hairpinning traffic, and lets local PDPs rely on verified policies offline—with TTL caps and denials for new privileged access lacking proper verification.

**Illustrative decision:** choose **C**, conditioned on verifying convergence, emergency revocation, global deny precedence, auditing, and WAN failure behavior. This is not a universal default for every network.

### 15.4. Accepted Trade-offs

- Accept **complexity** of caching, reconciliation, and rollback to gain site survivability.
- Accept a **bounded stale-policy window** for non-privileged flows, without extending the same tolerance to admin privileges.
- Allow local exceptions **only within delegated scope**, with TTLs and reviews.
- Protect policy publishers, signing keys, and central IAM as tier-0 privileged assets.
- Require HA/quorum and proof that two valid writers cannot coexist during partitions.

### 15.5. Pre-Approval Verification Gates

1. Canary applies P42, PEPs accurately report applied versions; valid/denied traffic matches expectations.
2. Simulate site offline in lab: permitted flows survive within chosen threshold; new admin sessions requiring verification obey policy.
3. Revoke test user: measure time until all relevant PEPs actually deny within target bounds.
4. Local overrides cannot permit traffic denied by global guardrails.
5. A faulty policy at canary triggers stop/rollback before spreading.
6. Standby controller recovery neither loses audits nor pushes invalid policies.
7. Every site has an owner, runbook, OOB path, and recovery evidence.

## 16. Reusable Architecture Decision Record (ADR) Template

~~~markdown
# ADR-SEC-NET-004 — Centralized vs Distributed Control

## Status
Proposed / Accepted / Superseded
Date and approvers:

## Context / Problem
- Security objectives and business needs:
- Failure domains, sites, cloud regions:
- Current data plane, control plane, management plane:
- Issues: drift / outages / latency / privilege concentration:
- Assumptions and missing data:

## Decision Drivers
- Mandatory policies / compliance:
- SLOs: policy propagation, revocation, availability, RTO:
- Local autonomy bounds and offline behavior:
- Operability, cost, blast radius:

## Options Considered
1. Central PDP / controller:
2. Distributed local controllers:
3. Hybrid global intent + local PDP/PEP:

## Decision
- Selected option:
- Where do PAP/PDP/PIP/PEP reside?
- Authority hierarchy and local exceptions:
- Fail-open/fail-closed/LKG by request type:
- Policy versioning, TTL, rollout/rollback, HA, and audit:
- Global/local policy owners:

## Consequences
- Benefits:
- New risks and compensating conditions:
- Special privileges / key management:
- Limits during partitions, identity outages, or stale policies:

## Validation
- Canary and acceptance criteria:
- Approved fault injection / DR tests:
- Required evidence to collect:
- Go/no-go approvers and review schedule:

## Follow-up Action Items
- Action, owner, deadline, verification, evidence link:
~~~

Fill this template using actual organizational state; never treat it as an approved document if privilege, SLO, risk, and stop-condition fields remain blank.

## 17. Governance, Audit, and Division of Responsibilities

Whether control is centralized or distributed, **policy ownership** must be unambiguous:

| Activity | Primary responsible role | Control |
|---|---|---|
| Global policy intent | Security architecture / governance | Versioning, review, approval, mandatory guardrails |
| Site operational policy | Site/network operations | Scoped rights, local audits, exception expiration |
| Release and distribution | Platform/controller operations | Signed releases where available, canary, health, rollback |
| Identity/privilege revocation | IAM/security identity owner | MFA, scoped credentials, revocation, audit |
| PEPs and local PDPs | Workload/site owner | Applied versions, device health, drift, logs |
| SOC/Incident Response | Detection/response team | Monitor, correlate, triage, and coordinate containment |
| Risk acceptance | Authorized risk owner | Time-bound decisions, rationale, and re-reviews |
| Internal audit | Independent policy auditor | Verify approved sources against observed state |

### 17.1. Exceptions and Residual Risk

If a branch needs an exceptional access path for one week, record:

- Business justification, owner, specific source/destination/port.
- Why global policy cannot meet it; were lesser-privilege alternatives evaluated?
- Authorized approval, effective window, auto-expiration, and revocation conditions.
- Extra monitoring and traffic verification evidence.
- Confirmation on PEPs that the exception actually expired.

**Indefinite exceptions** rapidly decay into policy drift or “secret rules.” Central governance fails if local overrides go unaudited, and distributed models never mean every zone can freely break shared guardrails.

## 18. Common Misconceptions and Pitfalls

1. **“Centralized control forces all packets through the hub.”** False: data-plane enforcement can be distributed.
2. **“An HA controller cluster means zero SPOFs.”** False: nodes may share dependencies on IAM, DNS, signing keys, or policy publishers.
3. **“Distributed means natural consistency.”** False: requires sync protocols, conflict rules, and drift checks.
4. **“Local caching always increases security.”** Caching boosts survivability yet can continue honoring revoked rights.
5. **“Losing the controller stops PEPs from blocking.”** Depends on product, leases, and local state.
6. **“Fail-closed everywhere is always best.”** Can severely disrupt critical services; classify by risk and conditions.
7. **“Fail-open prevents outages so use it everywhere.”** Can open unauthorized paths, especially on the management plane.
8. **“Identical policy files mean identical enforcement at sites.”** Verify applied versions, rule compilers, plugins/firmware, and sources.
9. **“All policy changes must converge simultaneously.”** Many devices lack network-wide atomic rollouts; use canaries and explicit consistency models.
10. **“Distributing controllers automatically isolates compromises.”** Federation trusts or shared keys can still propagate compromises.
11. **“Signing policies is enough.”** Compromised signing keys, weak review/enforcement checks, or tampered logs still pose risks.
12. **“Centralized alerts equal centralized control.”** Centralized analytics does not imply PDPs or PEPs are centralized.
13. **“One test from a bastion proves all segmentation.”** Test from actual source zones, IPv4/IPv6, and cloud paths.
14. **“High controller availability means traffic is secure.”** Measure enforcement correctness separately from service availability.
15. **“Policy rollbacks are always harmless.”** Can reactivate rules revoked for vulnerabilities; enforce safe bounds and version gates.
16. **“Allowing local exceptions covers regional autonomy.”** Requires delegation, TTLs, mandatory guardrails, and risk owners.

## 19. Decision and Operations Checklist

### Pre-Architecture Selection Analysis

- [ ] Defined **exactly** which functions are centralized/distributed: PAP, PDP, PEP, IAM, telemetry, management.
- [ ] Mapped boundaries across data/control/management planes and trust boundary locations.
- [ ] Described critical access sources and requirements for segmentation, firewalls, VPN, DNS, IDS/IPS, cloud, and Wi-Fi.
- [ ] Documented requirements for availability, latency, propagation, revocation, RTO/RPO, compliance, and autonomy.
- [ ] Identified failure domains (WAN, controllers, IAM, DNS, NTP, certs/keys, regional outages).
- [ ] Assessed blast radius of flawed policies, compromised accounts/controllers, and local exceptions.
- [ ] Created an ADR with multiple options, trade-offs, decisions, and go/no-go criteria.

### Design and Implementation

- [ ] Established global policy guardrails and precedence over local exceptions.
- [ ] Enforced RBAC/MFA, separation of author/approver/publisher roles, key management, and auditing.
- [ ] Secured controller→PEP channels and policy origin verification.
- [ ] Implemented policy versioning/hashes, TTLs where needed, observed applied versions, reconciliation, and drift alerts.
- [ ] Defined fail behavior **per request class**, not one global default.
- [ ] Configured HA/fencing/quorum for controller clusters, DR, and trustworthy bootstrapping.
- [ ] Provided local log buffering, OOB paths, controlled break-glass, and rollback.
- [ ] Planned canary/wave rollouts by failure domain with explicit stop conditions and owners.

### Testing and Post-Verification

- [ ] Tested allowed and policy-denied traffic across multiple source zones, IPv4/IPv6.
- [ ] Measured propagation lag, revocation delay, drift, and enforcement correctness.
- [ ] Simulated controller/WAN/IdP disconnects in authorized environments.
- [ ] Verified bad-policy handling, rollback, anti-rollback, and global/local override bounds.
- [ ] Confirmed applied versions directly on PEPs rather than relying solely on controller success flags.
- [ ] Protected logs, recorded UTC/clock uncertainty, and distinguished missing telemetry from missing events.
- [ ] Assigned action owners for exceptions, residual risks, and architecture review schedules.

## 20. Self-Check Questions

**1. A central orchestrator pushes policies to 200 branch firewalls, yet firewalls process packets locally. Is this centralized or distributed?**

**Both across different functions:** policy authoring/distribution is logically centralized, enforcement is distributed. Verify whether the PDP requires online access and how firewalls behave if the controller disconnects.

**2. Why doesn't a three-node HA controller automatically eliminate centralized architecture risks?**

All three can still share dependencies on IAM, policy sources, signing keys, bad input data, or shared admin credentials. HA mainly improves controller availability; it does not automatically solve integrity or blast radius during misconfigurations or compromises.

**3. When the WAN drops, a local PDP lets a revoked admin continue logging in. What is the issue?**

Local state may be **stale** and unaware of the revocation. Enforce TTL/lease rules and fail behaviors for privileged access: online checks or short-lived credentials scaled to risk, alongside offline incident procedures.

**4. Why doesn't a “distributed” policy version guarantee the policy is “in effect”?**

Devices may not have received it, may reject it due to syntax/dependencies, may not have activated it, or may have rolled back. Verify **observed applied version**, hashes/config diffs, status acks, and live test traffic.

**5. How can hybrid models lower latency while preserving unified governance?**

Keep PAP/policy intent and approvals centralized; place PDPs/PEPs regionally to evaluate/enforce near traffic using versioned policies, guardrails, freshness checks, and reconciliation. Policies still require testing and auditing.

**6. If a local exception lets the user zone into the management zone while a global guardrail forbids it, which rule should win?**

Per this lesson's example, **mandatory deny** wins; local exceptions must never override org-wide guardrails. Precedence must be explicitly documented and tested on actual products.

**7. Why might fail-closed everywhere be inappropriate?**

Essential services can suffer severe outages during WAN/IdP/controller disruptions. Separate new/high-risk privileges from already verified flows and choose safe behavior by workload, authority, and approved risk.

**8. When SIEM stops receiving logs from a branch, can you conclude the IPS there stopped blocking traffic?**

No. Only the telemetry path or collector might be broken. Check local IPS counters, applied policies, packet/flow evidence, and pipeline health before concluding.

**9. When might a purely distributed control model be considered?**

When domains have clear autonomy, strict offline demands, tight trust boundaries, and strong capacity to manage conflicts/drift/audits. It never means sites may arbitrarily alter mandatory guardrails.

---

**Takeaway:** deciding between **centralized control** and **distributed control** is fundamentally deciding **authority sources, decision placement, enforcement placement, policy freshness, and failure behavior**. Sound architectures prove who can change what, how far changes reach, how systems behave when disconnected, and how damage is contained if policies or controllers fail.
