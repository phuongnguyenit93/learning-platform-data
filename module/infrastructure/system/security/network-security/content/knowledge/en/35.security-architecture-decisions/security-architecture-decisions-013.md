# Architecture Decision Records for Network Security

## 1. Why Must Security Architecture Decisions Be Documented?

When designing a secure network, engineering teams make long-lasting choices: where to place firewalls, how to partition trust zones, how to govern VPN/ZTNA, whether to inspect workload-level east–west traffic, which layer protects DNS, or where to collect logs and detect intrusions. A network diagram shows **what was deployed**, yet rarely explains **why that option was chosen, which alternatives were rejected, and what conditions force a review**.

An **Architecture Decision Record (ADR)** is a concise, structured record capturing **one significant architectural decision** at the time it is made: context, drivers, alternatives, outcome, trade-offs, consequences, and verification criteria. An ADR is not a detailed interface spec, nor does it replace security policies, network diagrams, or change requests. Instead, an ADR keeps those artifacts aligned with the approved **architectural rationale**.

This lesson belongs to the **Network Security Architecture Decisions** chapter of the **SECURITY_NETWORK_SECURITY** module. Writing ADRs is particularly valuable when choosing architectures for segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, Wi-Fi, cloud networks, and monitoring. Every decision simultaneously shapes **prevention, availability, observability, cost, and operations**.

After this lesson, learners can:

1. Distinguish an ADR from threat models, detailed design docs, security policies, and change requests.
2. Identify which decisions warrant an ADR and scope a focused ADR cleanly.
3. Write verifiable context, assumptions, constraints, evaluation criteria, and alternatives.
4. Compare trade-offs across network control models based on system specifics rather than tech preferences.
5. Author a complete ADR for hybrid network segmentation including acceptance criteria and rollback plans.
6. Maintain decision histories, handle shifting assumptions, and link ADRs to deployment, testing, and operations.

> **Principle:** An ADR must explain **why and under what conditions a decision fits**, while specifying **how outcomes are proven**. Saying “pick solution X because it is more secure” is not an adequate architectural argument.

## 2. When Should You Create an ADR?

### 2.1. Situations Warranting an ADR

A decision merits an ADR when it impacts multiple systems, is hard to reverse, requires cross-team coordination, or creates substantial security-versus-operations trade-offs.

| Decision | Architectural question | Why an ADR is needed |
| --- | --- | --- |
| **Network segmentation** | Centralized firewall, distributed firewall, or hybrid? | Impacts east–west paths, policy ops, latency, and verifiability |
| **Remote access governance** | Keep network-level VPN or transition to app-level ZTNA? | Changes trust boundaries, auth, devices, and user experience |
| **Network management plane** | How to isolate VRFs/OOB and bastions? | Determines outage manageability and attack surface |
| **IDS/IPS/NDR** | Observe at edge, inter-zone, or workloads? | Trades off coverage, encrypted traffic, sensor resources, and cost |
| **DNS security** | Centralized internal resolvers, distributed, or managed service? | Sets query controls, availability, split-horizon, and logging |
| **Cloud network security** | How do security groups, NACLs, cloud firewalls, and policy-as-code align? | Involves shared responsibility, dynamic infra, and policy consistency |
| **Partner connectivity** | Private interconnects, VPN, or app proxies for which flows? | Affects trust scope, auth, data, and third-party terms |

You do not need an ADR for **every routine firewall rule addition** inside an already approved architecture. Standard operational edits belong in change tickets, rule requests, or runbooks. However, if an exception establishes a **new precedent** (e.g., letting a low-trust zone connect directly to a database), an ADR or decision update is warranted.

### 2.2. One ADR Should Address One Major Decision

For instance, deciding “traffic segmentation model between on-premises and cloud” fits one ADR. “Replace all VPNs, DNS, firewalls, SIEM, Wi-Fi, and IAM policies” spans multiple distinct decisions and should split into linked ADRs. When one decision depends on another, document explicit *dependencies* rather than cramming everything into one massive file.

Name ADRs after the specific problem or choice—e.g., **“Use Workload Segmentation for East–West Traffic in Hybrid Networks”**—rather than vague titles like “Network Security Upgrade.”

## 3. Minimum Structure of an ADR

Organizations use varying templates. A network security ADR should contain:

| Section | Contents | Verification question |
| --- | --- | --- |
| **ID, title, status, date** | Stable identifier, decision name, state, timestamp | Which decision is this and is it still active? |
| **Owners/decision makers** | Proposer, system owners, approving roles | Who is accountable for review and execution? |
| **Context/problem** | Current architecture, risks, drivers for change | What is the real issue and where are boundaries? |
| **Decision drivers** | Security, ops, compliance, cost, performance requirements | Which criteria are mandatory versus trade-offs? |
| **Assumptions/constraints** | Assumptions, dependencies, product/network/org limits | What could invalidate this choice? |
| **Options considered** | Viable alternatives, including status quo when relevant | Which options were rejected and why? |
| **Decision** | Selected choice, scope, invariants to preserve | What exactly was approved? |
| **Consequences/trade-offs** | Benefits, costs, residual risks, operational impact | Which positives and downsides are accepted? |
| **Validation/acceptance** | Positive/negative tests, telemetry, SLO/SLA, evidence | How do we prove it works as intended? |
| **Rollout/rollback** | Migration phases, stop gates, recovery plan | Can we deploy and revert safely? |
| **Revisit triggers** | Re-evaluation events, assumption-breaking triggers | When must we make a new decision? |
| **References/links** | Threat models, diagrams, risk registers, tickets, evidence | Can supporting claims be traced? |

Common statuses: **Proposed**, **Accepted**, **Rejected**, **Deprecated**, and **Superseded**. Many teams also use **Draft**, **Under review**, or **Implemented**; publish internal definitions. **Accepted does not mean fully deployed**, so track rollout progress separately in change/project trackers.

Never rewrite historical rationale in an accepted ADR solely to match new realities. When circumstances shift substantially, author a **superseding ADR**, link bidirectionally, and record the conditions and date the prior decision was replaced. Typos or broken links may be fixed via doc workflows while preserving substantive history.

## 4. Gathering Context and Evidence Before Deciding

In network security, an option looking clean on a high-level diagram can fail under **actual paths**, **long-lived sessions**, **same-subnet traffic**, **IPv6**, **NAT**, **VPN split tunnels**, or **disconnected management**. ADR context must reflect enough reality to see trust boundaries and service dependencies.

### 4.1. Recommended Inputs

1. **Asset inventory:** routers, switches, firewalls, gateways, APs, VPNs, DNS, workloads, machine accounts, network zones, vendors, and firmware/OS versions where relevant.
2. **Network and data-flow diagrams:** sites, VLANs/VRFs, subnets, routes, interconnects, cloud VPCs/VNets, container overlays, management paths, and backup paths.
3. **Connectivity matrix:** source–destination–protocol/port–application–identity–service owner–criticality; distinguish ingress, egress, east–west, and control/management planes.
4. **Threat model:** assets needing protection, trust boundaries, threat hypotheses, compromise paths, existing controls, and residual risks.
5. **Current defense posture:** firewalls/ACLs, IDS/IPS/NDR, VPN/ZTNA, authentication, DNS, Wi-Fi isolation, cloud protections, SIEM, logging, and incident response readiness.
6. **Non-functional requirements:** throughput, latency, availability, failover, dependent-service RTO/RPO, ops capacity, and budget caps.
7. **Constraints:** unsupported hardware features, maintenance windows, vendor lock-in, data laws, contracts, and migration schedules.

**RTO/RPO** serve as recovery targets for dependent services rather than direct firewall throughput metrics. The **threat model** defines threats, boundaries, and conditions, while the **ADR** selects how to address an architectural choice under those conditions.

### 4.2. Flow and Trust-Boundary Diagram

Example hybrid environment:

~~~mermaid
flowchart LR
    User["USER / VPN zone"] -->|"Required HTTPS"| App["APP zone"]
    App -->|"Required DB traffic"| Db["DATA zone"]
    User -.->|"Direct access forbidden"| Db
    App -->|"Hybrid link"| Cloud["Cloud workloads"]
    Admin["Bastion / MGMT"] -->|"Scoped admin"| App
    Admin -->|"Scoped admin"| Cloud
    Fw["Firewall / Security Groups"] --- App
    Fw --- Cloud
    Logs["Logs + SIEM / NDR"] --- Fw
~~~

This diagram shows **access intent**, not complete paths or enforcement points. An ADR must pin down who **enforces** blocking USER → DATA: zone firewalls, host firewalls, cloud security groups, or layered controls? If two workloads share a subnet without hitting a central firewall, a forbidden line on a diagram remains wide open unless workload controls exist.

### 4.3. Cite Sources and Evidence Quality

Link every decision-shaping claim to evidence: timestamped inventories, live configs, firewall/flow logs, load benchmarks, test runs, threat models, advisories, release notes, SLAs, or owner statements. Clearly separate:

- **Fact:** observed, evidenced reality—e.g., “east–west traffic between two VMs in the same subnet skips the perimeter firewall in the current topology.”
- **Assumption:** unverified premise or temporary truth—e.g., “all upcoming workloads will carry standard zone tags.”
- **Constraint:** mandatory boundary—e.g., “controls must keep operating for 30 minutes if the controller disconnects.”
- **Decision:** approved choice after weighing evidence and trade-offs.

Never present hypothetical numbers as real measurements. Mark gaps as **unknown** paired with a measurement plan before final approval or full rollout.

## 5. Writing Verifiable Decision Criteria

You cannot compare options using vague criteria like “more secure,” “faster,” or “easier to manage.” Translate them into concrete conditions with named verifiers and measurement methods.

### 5.1. Separate Mandatory Constraints from Trade-Off Criteria

| Category | Example mandatory constraint (gating constraint) | Example comparison criterion |
| --- | --- | --- |
| **Segmentation** | Direct USER → DATA blocked by default across all in-scope paths | Ease of modeling and proving east–west policies |
| **Identity** | Admin access uses authenticated, authorized, audited channels; only approved accounts change policy | Depth of IdP/MFA/service-identity integration |
| **Detection** | Critical connections and investigable denies are logged | Telemetry coverage, log cost, correlation effort |
| **Availability** | No unacceptable single points of failure; rescue paths exist | Failover quality, controller/cloud dependence |
| **Performance** | Meets service-owner SLOs under design load | Added latency, throughput, load stability |
| **Operations** | Clear owners, rollback, rule update and exception workflows | Change turnaround time, policy-as-code maturity |
| **Budget** | Total lifecycle spend within approved limits | Licenses, hairpin bandwidth, telemetry, staffing, training |

If an option fails a **mandatory constraint**, do not let high scores elsewhere override it. Any exception requires documented risk, approver sign-off, and compensating controls.

### 5.2. Comparing Options

A **decision matrix** may use qualitative ratings or weighted scores. Numbers clarify viewpoints without replacing technical sign-off.

Illustrative qualitative comparison:

| Criterion | Option A: Centralized firewall | Option B: Distributed controls | Option C: Hybrid |
| --- | --- | --- | --- |
| Protecting same-subnet workload traffic | Requires rerouting or host-level controls | Enforceable at workloads if platform supports | Protected via distributed layer |
| Reliance on central hairpinning | Potentially high | Typically lower for east–west | Per flow; often isolates critical paths |
| Global policy auditing | Centralized if rulebase complete | Requires aggregating multiple points | Needs policy inventory and reconciliation |
| Cross-environment config drift risk | Follows central devices/policies | Varies per workload/team/tag | Needs consistency checks across both layers |
| Deployment complexity | May require route/topology changes | Needs accurate inventories and automation | Requires operating two control layers |
| Visibility of encrypted/east–west traffic | Depends on traffic reaching sensors | Needs telemetry at workloads/vSwitches/cloud | Must design multi-vantage telemetry |
| Platform dependencies | Central appliance capacity/features | Cloud/CNI/agents and policy APIs | Inherits limits of both |

These notes reflect **general trade-offs**, not vendor benchmarks. Real decisions need measured figures, actual architectures, rollout costs, and failover specs per option.

When using weighted scoring, state **weights, scales, scoring rationale, and non-compensable criteria**. For example:

\[
Score(option) = \sum_i w_i \cdot s_i,\qquad \sum_i w_i = 1
\]

Scores **support conversation**. Never select a high-scoring option that breaks a hard-deny requirement or exceeds accepted risk.

## 6. Reusable Markdown ADR Template

The template below keeps a decision in a single file with a stable ID. Mark missing data as **Unverified / TBD** rather than inventing numbers to make tables look complete.

~~~markdown
# ADR-NS-XXX: [Architectural Decision Title]

- **Status:** Proposed | Accepted | Rejected | Deprecated | Superseded
- **Date:** YYYY-MM-DD
- **Owner:** [team or role]
- **Decision makers:** [authorized roles]
- **Scope:** [systems, network zones, applicable environments]
- **Related:** [threat model, dependent ADRs, designs, change tickets]

## Context and problem
[Current architecture, problem, business impact, evidence.]

## Decision drivers
- Must-have: [non-negotiable security/availability/compliance requirements]
- Trade-off criteria: [latency, cost, operability...]
- Assumptions: [assumptions that could be invalidated]
- Constraints: [technology, staffing, timeline, vendor limits]

## Options considered
### Option A: [...]
- Pros: [...]
- Cons/risks: [...]
- Evidence: [...]
### Option B: [...]
...
### Option C: Status quo (if viable)
...

## Decision
[Selected option; scope, conditions, and rationale.]

## Consequences
- Positive: [...]
- Negative: [...]
- Residual risks / compensating controls: [...]
- Responsibilities and operational impact: [...]

## Validation and acceptance criteria
- Positive tests: [...]
- Negative tests: [...]
- Security telemetry and response tests: [...]
- Reliability/performance tests and thresholds: [...]
- Evidence owners: [...]

## Rollout and rollback
[Deployment sequence, dependencies, stop thresholds, safe recovery steps.]

## Revisit triggers
[Events forcing re-evaluation.]

## References
[Links to evidence, diagrams, risk registers, approvals.]
~~~

Store in Git for pull-request reviews or in an architecture repository with version history. **Approvals** must come from authorized decision-makers; merging a doc into Git does not automatically certify risk sign-off unless organizational workflows explicitly define it that way.

## 7. Complete Sample ADR: Hybrid Network Segmentation

### 7.1. Simulated Context and Requirements

An enterprise runs an internal on-premises network, cloud-deployed apps, and private/VPN links connecting both. Today, centralized firewalls filter flows between large VLANs, yet workloads sharing a subnet or cloud security group communicate freely. Security wants **default deny between app groups** without disrupting legitimate business flows.

**Note:** the ADR below is a **simulated training example**. Owners, statuses, metrics, and choices are illustrative and do not reflect any real company's active decision.

### 7.2. ADR-NS-014 Record (Example)

**ADR-NS-014 — Combining Zone Firewalls with Workload-Level Segmentation for Hybrid Networks**

| Attribute | Simulated value |
| --- | --- |
| **Status** | Accepted (assumed approved within scenario) |
| **Date** | 2026-11-28 |
| **Owner** | Network Security Architecture |
| **Decision makers** | Security Architect, Network Operations, Cloud Platform, Application Owner |
| **Scope** | New flows across USER, APP, and DATA zones on-premises and in the cloud |
| **Out of scope** | Full VPN replacement, un-inventoried legacy apps, third-party systems |
| **Related inputs** | Scenario threat model, flow matrix, topology snapshot, risk register, change plan |

#### Context — Problem to Solve

In the current layout, USER reaches APP only via HTTPS; APP reaches DATA via specific database ports; users must not connect directly to DATA. Zone firewalls guard traffic crossing them yet **neither observe nor filter same-segment internal traffic**. If an APP host is compromised, lacking inter-workload boundaries widens lateral spread.

The solution must protect concurrently:

- **North–south** perimeter flows and **east–west** flows across workload groups.
- On-premises network gear and cloud VMs/workloads that scale over time.
- Admin paths from bastions, user VPNs, DNS, NTP, IdP, logging, and core services.
- Runtime verification of deployed policies, including IPv6 where supported.

#### Decision Drivers — Requirements

**Mandatory:**

1. Default-deny connections between workload zones except approved flows; verify both new connections and reply handling.
2. USER cannot reach DATA directly via any in-scope path; APP reaches only required DB targets/ports.
3. Admin paths via bastion/OOB are authorized and logged; zero unlisted bypasses.
4. Positive/negative tests and flow logs/signals suffice to inspect rule hits and debug false blocks.
5. Pilot, rollback, owners, and drift controls between approved configs and runtime.

**Trade-offs:** operational complexity, rule volume, performance, cloud/CNI/host-firewall support, telemetry cost, cross-site impact, and rollout duration.

**Assumptions requiring pre-rollout check:** inventories accurately map workloads to tags/zones; distributed controls work across all in-scope environments; policy controllers and log pipelines meet operational capacity; failover paths are accurately mapped.

#### Options Considered

**A. Centralized firewalls only:** simplifies central policy approval and log aggregation, yet same-subnet or intra-cloud flows skip them without topology redesign. Hauling east–west centrally raises latency, bandwidth costs, and single-appliance dependency.

**B. Distributed workload controls only:** enforces close to hosts/VMs/containers and handles dynamic scaling, yet requires managing workload/tag identity lifecycles, heterogeneous agents/CNIs/clouds, distributed logs, and controller-outage behavior.

**C. Hybrid zone firewalls plus distributed controls:** zone firewalls keep guarding inter-zone and perimeter paths; workload tiers needing east–west isolation add security groups, host firewalls, or network policies per platform capabilities. A central policy inventory holds **flow intent**, compiles to target enforcement configs, and runs reconciliation and runtime checks.

**D. Status quo:** low change cost yet leaves identified segmentation gaps open; fails scenario security goals.

#### Decision — Choice and Bounds

**Select Option C**, conditioned on proving all mandatory requirements in a pilot.

1. Keep zone firewalls for inter-zone and perimeter paths; review default-deny policies at designated boundaries.
2. Apply distributed controls on APP/DATA and cloud workloads needing east–west isolation, anchored to **managed workload groups/asset tags** where supported.
3. Every new allow rule requires **source, destination, service, rationale, owner, approval, and test evidence**. Never add `any/any` rules as quick fixes.
4. Administrative connections come solely from authorized bastions or automation; ship logs and flow metadata to trusted monitoring.
5. Roll out by app/zone wave. Unready legacy groups receive time-bounded exceptions with dedicated safeguards rather than being marked compliant by default.

**Never equate a merged IaC pull request with enforced policy:** prove rules actually apply on live firewalls/hosts/cloud and no uncontrolled path exists.

#### Consequences

| Positive | Downsides/costs and mitigations |
| --- | --- |
| Isolates east–west flows invisible to central firewalls | Multiplies enforcement points; manage via inventory, policy-as-code, drift checks, and named owners |
| Preserves existing perimeter firewalls and zone audits | Risks overlapping rules; maintain source–destination models and real-path tests |
| Enables workload-close policies in the cloud | Bad tags/identities can over-expose or misblock; enforce admission checks, reviews, verification |
| Improves app-boundary telemetry | Distributed logs vary in format; standardize normalized fields, UTC time, correlation IDs, retention |
| Supports phased team migration | Creates hybrid transition states; enforce test plans, exception deadlines, completion criteria |

**Residual risks:** asymmetric routing, overlay bypasses, un-inventoried IPv6, post-failover policy skew, encrypted traffic lacking app detail, blind spots on legacy workloads, and identity-infrastructure dependencies. Every risk needs an owner, monitoring, and review trigger.

#### Validation — Acceptance Criteria

Illustrative test matrix using private addresses:

| ID | Source → destination | Flow | Expected outcome | Evidence |
| --- | --- | --- | --- | --- |
| P1 | USER `10.10.10.21` → APP `10.20.20.10` | TCP/443 | **Allow** with app auth | Host probes, app and firewall logs |
| N1 | USER `10.10.10.21` → DATA `10.30.30.10` | TCP/5432 | **Deny** | Firewall/host deny, verified route and source |
| P2 | APP `10.20.20.10` → DATA `10.30.30.10` | TCP/5432 | **Allow** for valid service identity | Flow logs, DB auth, sample transaction |
| N2 | Unauthorized APP on same subnet → DATA | TCP/5432 | **Deny** | Workload policy hit + test |
| N3 | USER → APP | TCP/22 | **Deny** | Rule/flow evidence |
| P3 | Approved bastion → APP admin endpoint | Required SSH/HTTPS | **Allow**, audited | AAA, login and change logs |
| N4 | Standard USER/VPN → management interface | SSH/HTTPS | **Deny** | ACL/firewall and log verification |
| N5 | Unlisted workload → cloud DATA workload | DATA service | **Deny** | Cloud/host policy and runtime test |

Run tests from **real sources and paths**, including backup routes and IPv6 where used. A lone timeout proves nothing; verify enforcement point and logs. For stateful rules, test **new sessions post-change**, not just pre-existing ones.

Set performance and availability thresholds from **service baselines and SLOs**, measured at representative load and failover; mark unmeasured targets as **pending measurement** rather than inventing figures. Confirm ingress/egress logs and alerts reach SIEM without confusing IDS alerts for firewall blocks.

#### Rollout — Phased Deployment

~~~mermaid
flowchart TD
    A["Inventory, flow matrix, threat model"] --> B["Policy templates and rollback plan"]
    B --> C["Pilot: one vetted APP/DATA group"]
    C --> D["Positive/negative tests + telemetry"]
    D --> E{"Meets criteria?"}
    E -->|"No"| F["Halt rollout, restore safe config"]
    F --> B
    E -->|"Yes"| G["Expand by zone/workload"]
    G --> H["Verify HA, IPv6, drift, and business flows"]
    H --> I["Operational handover and exception tracking"]
~~~

**Stop/rollback triggers** include breaking critical business flows past thresholds, opening out-of-policy paths, losing logs at key boundaries, or losing rescue admin access. Revert to **last verified safe config**; never use `allow any any` as a default rollback.

#### Revisit Triggers — When Must We Re-Decide?

- Major topology shifts: new clouds/regions, partner links, SD-WAN, service mesh, or new identity models.
- Workload/firmware platforms drop support for chosen policies or suffer architectural vulnerabilities.
- Exception counts and drift outgrow governance; verified bypass paths multiply.
- Post-rollout performance, visibility, or cost breaches approved thresholds.
- Incidents, red/purple-team findings, or audits invalidate key assumptions.

**References:** scenario threat model, service inventory, network flow matrix, as-built topology, rulebase snapshots, dashboards, test reports, risk register, and change records. Never fabricate fake URLs or ticket IDs as real evidence in educational materials.

## 8. Linking ADRs to Implementation and Real Verification

An approved ADR sets **architectural direction**, while delivery needs concrete artifacts. Maintain traceability:

~~~mermaid
flowchart LR
    T["Threat model / risks"] --> A["ADR: decision"]
    A --> D["Design & policy matrix"]
    D --> I["IaC / rule changes"]
    I --> R["Runtime state"]
    R --> V["Testing & observation"]
    V --> E["Evidence / acceptance"]
    E --> A
~~~

Example: ADR picks distributed segmentation → design defines APP/DATA zones → policy matrix specifies TCP/5432 from APP group to DATA host → change ticket deploys security groups/host firewalls → negative test confirms an unlisted host **cannot** connect. If the negative test fails, never mark the ADR “successfully implemented” just because code merged.

### 8.1. Separate Four Distinct States

- **Decision accepted:** architecture signed off by authorized decision-makers.
- **Implementation deployed:** configs released/created on enforcement points.
- **Control verified:** positive/negative, ops, and log tests prove controls work within scope.
- **Operations handed over:** owners, runbooks, dashboards, exceptions, rollback, and change processes live.

These four milestones occur at different times and must never collapse into one “done” status.

### 8.2. Technical Evidence to Attach

| Evidence group | Expected artifacts |
| --- | --- |
| **Topology/routing** | Actual path diagrams, VRFs/VLANs, cloud subnets, NAT, and HA paths |
| **Policy** | Rule IDs, security group/ACL/network policy versions, commit/applied status |
| **Functionality** | Permitted connections and business transactions passing criteria |
| **Security** | Negative tests blocking at right points, restricted admin rights, zero in-scope bypasses |
| **Telemetry** | Firewall/VPN/DNS/IDS/IPS/EDR/NDR logs with accurate sources, UTC times, and asset mapping |
| **Availability** | Failover/backup-path recovery results and service metrics |
| **Operations** | Change tickets, owners, exceptions, runbooks, upgrade and rollback plans |

For every metric, record **measurement scope, method, and timestamp**. A chart showing “zero blocked traffic” might mean deny logging is off, not that zero unauthorized attempts occurred.

## 9. ADR Approval, Supersession, and Governance Lifecycle

### 9.1. Typical Lifecycle

~~~mermaid
stateDiagram-v2
    [*] --> Proposed
    Proposed --> Accepted: Review and approval
    Proposed --> Rejected: Not selected
    Accepted --> Deprecated: No longer recommended
    Accepted --> Superseded: Replaced by new ADR
    Rejected --> [*]
    Deprecated --> Superseded: Replacement decision
~~~

This is an **illustrative state model**. Organizations may pick different labels provided definitions and transition authority are agreed.

Practical workflow:

1. **Create Proposed:** author records problem, impact, options, evidence, and unknowns.
2. **Cross-team review:** Network, Security, Cloud, IAM, SRE, service owners, or Risk/Compliance review affected scopes.
3. **Check mandatory gates:** assess risk acceptance, operability, rollback, and missing evidence.
4. **Accepted/Rejected:** authorized approvers log decision, date, and approval conditions.
5. **Deploy and verify:** track via project/change records, linking evidence and exceptions.
6. **Monitor assumptions:** re-assess on architecture shifts, incidents, advisories, or new test data.
7. **Supersede when needed:** write a new ADR naming the replaced ADR, migrate scopes deliberately, and keep history intact.

### 9.2. Review Discipline and Content Protection

Use **consistent templates**, ID conventions, domain-scoped reviewers, links to diagrams and test results, ADR owners, and trigger-based reviews. Managing ADRs in Git exposes diffs and commit trails; store external approval signatures if compliance requires them.

Network security ADRs may mention topologies, management IPs, gaps, or control paths. Store only necessary detail at an appropriate access level; put sensitive artifacts in restricted evidence vaults referenced by ID. **Never embed credentials, secrets, API tokens, or private keys** in an ADR.

### 9.3. Relationship to Other Artifacts

| Artifact | Question answered | Relationship to ADR |
| --- | --- | --- |
| **Security policy/standard** | Which controls are mandatory or preferred? | Acts as a driver/constraint for the ADR |
| **Threat model** | Assets, attack paths, trust boundaries, risk hypotheses? | Supplies context and scenarios to address |
| **ADR** | Which architecture was chosen and why? | Records decision, trade-offs, and conditions |
| **Detailed design/diagram** | Exact connections, IPs/routes/rules? | Translates decision into concrete specs |
| **Change request/RFC** | What changes, when, by whom, and rollback? | Approves and controls live execution |
| **Risk register/exception** | Which residual risks, approvers, expirations? | Tracks waivers tied to the ADR |
| **Test report/runbook** | Do controls work, operate, and recover? | Verifies the decision in practice |

A good ADR **never copies all of those documents verbatim**. It summarizes decision-shaping factors and links to canonical details.

## 10. Common Mistakes When Writing Network Security ADRs

1. **Picking the solution before stating context:** “buy product X” without describing problems, requirements, or viable alternatives. Start with risks, scope, and criteria.
2. **Listing only pros of the winner:** omitting trade-offs and residual risks leaves future teams blind to why compensating controls exist.
3. **Using vague criteria:** “safer” or “faster” cannot pass acceptance. Convert to access checks, log coverage, SLOs, and failover conditions.
4. **Ignoring actual data flows:** centralized firewalls do not filter east–west traffic that never crosses them. Trace paths and test runtime state.
5. **Forgetting IPv6, NAT, VPN, cloud overlays, and HA:** secondary paths bypass boundaries assumed airtight.
6. **Blurring facts with assumptions:** presents choices built on incomplete inventories as proven facts.
7. **Treating Accepted as deployment complete:** skips rollout, testing, logging, and operational handover.
8. **Omitting rollback plans:** security changes can break apps or lock out rescue admin paths.
9. **Omitting owners and revisit triggers:** ADRs decay into stale history nobody maintains when vendors change or new risks emerge.
10. **Editing old ADRs to hide bad calls:** erases history and rationale; create a superseding ADR explaining why and how to transition.
11. **Dumping excessive config detail:** turns ADRs into unreadable 500-page runbooks; keep CLI commands/rules in linked designs or change tickets.
12. **Skipping negative tests:** confirming apps work never proves segmentation blocks what it should.

## 11. Applied Exercise: ADR for Remote Access

**Scenario:** An organization uses a traditional VPN for employee internal access. The new goal is restricting access by application, identity, and device posture while hiding unnecessary subnets.

Draft **ADR-NS-015 (Proposed)** covering:

- **Context:** current VPN, user groups, needed apps, and device/IdP limits.
- **Options:** keep VPN with tighter ACLs; adopt per-app ZTNA; or phased hybrid transition by service tier.
- **Drivers:** default-deny access outside entitled subnets, MFA, device posture, full logging, support for special accounts and legacy services.
- **Validation:** entitled users reach apps; unauthorized users, non-compliant devices, and other-subnet probes are denied; test IdP/controller outages and rescue access.
- **Consequences:** training overhead, app compatibility, policy complexity, ops, and vendor lock-in.
- **Revisit triggers:** adding legacy apps, IdP swaps, discovered bypasses, or degraded access quality.

**Evaluation hint:** never conclude “ZTNA is always safer than VPN” across all architectures. Properly configured ZTNA narrows network exposure, yet relies on app discovery, auth, proxies/connectors, and policies. Well-segmented VPNs with ACLs, MFA, and posture checks can still satisfy specific contexts. Strong ADRs state **conditions that could invalidate the choice**.

## 12. Pre-Approval ADR Checklist

| Question | Evidence attached? |
| --- | --- |
| Does the ADR address **one major decision** with ID, owner, date, and status? | |
| Are problem, scope, assets, zones, traffic, threat model, and constraints described? | |
| Are **facts**, **assumptions**, **constraints**, and **decisions** clearly distinguished? | |
| Are mandatory gates explicit and trade-off criteria measurable? | |
| Are at least two viable options included with pros and cons? | |
| Is it clear why the winner was chosen and why others were rejected? | |
| Are impacts on firewalls, VPN, DNS, IDS/IPS, auth, cloud, and admin covered where relevant? | |
| Were east–west, egress/ingress, IPv4/IPv6, NAT, HA, and bypass paths checked? | |
| Are positive/negative tests, telemetry, performance, failover, and acceptance criteria specified? | |
| Are rollout, owners, stop conditions, rollback, and ops docs addressed? | |
| Are residual risks, exceptions, compensating controls, and review windows captured? | |
| Are threat models, policies, designs, changes, risk registers, and test evidence linked? | |
| Are revisit triggers and supersession procedures defined if assumptions shift? | |

### Self-Check Questions

1. How does an ADR differ from a threat model and a change ticket in the core question it answers?
2. Why is “default deny at the perimeter firewall” insufficient proof that APP and DATA on the same subnet are segmented?
3. Why might the option with the highest weighted score still be rejected?
4. In the hybrid ADR example, which negative tests prove rules do not grant whole-subnet DB access?
5. When one HA node misses a policy update, how do “decision accepted” and “control verified” differ?
6. Why create a superseding ADR instead of rewriting old ones when major assumptions shift?
7. What distinguishes a strong **revisit trigger** from “review later”?
8. If latency and telemetry costs aren't measured yet, how should an ADR author represent them?

**Answer hints:** (1) Threat models analyze threats, ADRs explain architectural choices, change tickets govern deployment edits. (2) Same-subnet traffic can skip perimeter firewalls; identify and test on-path enforcement. (3) It may violate a non-negotiable requirement. (4) Test another APP host on the same subnet or unprivileged users reaching DATA and verify exact block points. (5) Accepted means sign-off on the choice; verified requires runtime proof across every enforcement node. (6) Preserves historical rationale and context over time. (7) Triggers bind to observable events like topology shifts or SLO breaches. (8) Mark as unknown/pending measurement with owner, test method, and acceptance gate.

**Takeaway:** network security ADRs preserve **decision rationale, alternatives, trade-offs, and efficacy proof** in proper context. An ADR's value extends beyond approval: it anchors design, rollout, testing, monitoring, and future evolution in explainable, traceable decisions as risks and network needs change.
