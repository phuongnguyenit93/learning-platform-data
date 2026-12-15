# Objectives and Scope of Network Red Teaming

## 1. What Does a Network Red Team Validate?

**Network red teaming** is an authorized simulation of adversarial behaviors involving network infrastructure to evaluate an organization's ability to **prevent, detect, investigate, respond to, and recover from** realistic attack objectives. A red team does not merely ask "what vulnerabilities exist?" but asks "under permitted conditions and within the authorized scope, do defensive layers stop a risk scenario that matters to business operations?"

Within the **Red Teaming and Network Attack Simulation** chapter of the **SECURITY_NETWORK_SECURITY** module, the scope may involve **network segmentation, firewalls/ACLs, VPNs, IDS/IPS, DNS, Wi-Fi/NAC, load balancers, proxies, cloud networking, service meshes, IAM, and traffic monitoring**. The objective is not to destroy systems or gain maximum access by any means necessary, but to gather controlled evidence on how effectively these defensive layers operate.

For example, an organization requests validation of the hypothesis: "A contractor account with VPN access restricted to the support zone must not be able to reach the payment network." A well-designed red team engagement defines in advance the simulated assets, starting point, permitted access paths, expected defensive signals, stop conditions, and acceptable evidence. **Only after the engagement is approved by the system owner** does the team execute the agreed-upon steps and report the findings.

After this lesson, learners should be able to:

- Distinguish network red teaming from vulnerability assessment, penetration testing, purple teaming, and incident response exercises.
- Translate business risks into **measurable testing objectives and hypotheses**.
- Define assets, trust zones, communication paths, identities, data, and techniques that are **in/out of scope**.
- Build **Rules of Engagement (RoE)** with approvals, safety limits, stop conditions, and cross-team coordination.
- Define evidence and evaluation criteria covering prevention, detection, response, and recovery.
- Interpret results within their proper boundaries, avoiding treating a single successful or failed scenario as an absolute conclusion about the entire network.

**Core principle:** an exercise is only valuable when **objectives are clear, authority is explicit, operational risk is controlled, and conclusions are backed by evidence**.

## 2. How Does Red Teaming Differ from Other Forms of Testing?

| Activity | Central Question | Primary Output | Limitations to Understand |
| --- | --- | --- | --- |
| **Vulnerability assessment** | What weak configurations or known vulnerabilities exist? | List of findings, severity ratings, and recommendations | Does not by default prove a viable attack path |
| **Penetration testing** | Can a weakness be exploited or demonstrated within a specific scope? | Technical evidence and remediation recommendations | Usually focuses more on finding weaknesses than end-to-end defensive capability |
| **Network red team** | Can defenses prevent, detect, and handle goal-oriented adversarial behavior? | Goal-based outcomes, timeline, detection/response gaps | Results depend on scenario, timeframe, and RoE; does not cover every threat |
| **Purple teaming** | How do red and blue teams collaborate to improve detection/response? | Detection rule, playbook, and telemetry tuning plus retesting | Collaboration is typically higher than in blind adversarial exercises |
| **Breach and attack simulation (BAS)** | Do specific emulated behaviors trigger controls/detections? | Repeatable, automatable checks and coverage measurement | Simulated scenarios may be simpler than real human adversary behavior |
| **Tabletop exercise** | Are response decisions, coordination, and procedures effective? | Lessons on processes, authority, and communications | May not generate live traffic or technical evidence |
| **Configuration/segmentation validation** | Do enforced policies match the design? | Allow/deny matrices and configurations to fix | May not fully evaluate SOC capability |

These forms complement one another. For instance, observing that TCP/22 is reachable from a guest network is a **connectivity scope finding**; it is not yet proof of account compromise. A red team engagement may use this finding as a starting point for an authorized hypothesis, but does not necessarily have to pursue high-risk actions.

### 2.1. Red Teaming Does Not Mean "Unlimited Testing"

Adversarial simulation can better evaluate defensive capability when there is an element of surprise, but it **does not grant automatic authority** for testers to access every host, extract real data, steal credentials, congest systems, or bypass agreed-upon limits. Every action remains governed by authorization, contracts, organizational policy, and the RoE.

## 3. From Business Risk to Red Team Objectives

A prompt such as "attack the internal network" is too broad and difficult to verify. Instead, start with **critical assets and business outcomes that need protection**, then formulate conditional objectives.

### 3.1. Four-Layer Model

~~~text
Business risk
    ↓
Assets and capabilities to protect
    ↓
Hypotheses about access paths and defensive layers
    ↓
Verification criteria and acceptable evidence
~~~

Example:

| Level | Illustrative Content |
| --- | --- |
| Business risk | An abused contractor account could reach payment data |
| Assets to protect | Payment network, transaction processing APIs, authentication services, and audit logs |
| Hypothesis | VPN/NAC and segmentation firewalls block connections from the CONTRACTOR zone to PAYMENT |
| Red team objective | Verify access boundaries and the SOC's ability to detect denied attempts |
| Evidence | Flow/firewall denies, VPN identity, bounded connectivity tests, alerts, and SOC timeline |
| Defensive success criteria | Target endpoints unreachable outside authorized scope; complete telemetry; playbook-compliant response |

**Note:** the red team's objective and the defensive system's objective are not identical. The red team may aim to "attempt to prove the boundary can be bypassed," while the blue team aims to "prevent, log, and respond." Both must evaluate against the same approved criteria.

### 3.2. Structure of a Good Objective

An objective should answer:

1. **Assumed threat actor:** privilege level, access location, and simulated capability.
2. **Starting point:** specific subnet, test VPN account, lab host, or workload.
3. **Protected asset/capability:** system, flow, or data with business significance.
4. **Boundaries to verify:** firewall, identity, DNS, network policy, EDR/NDR, proxy, or SOC process.
5. **Sufficient evidence:** which events prove a control blocked, allowed, detected, or responded.
6. **Constraints:** prohibited actions, stop conditions, and safe alternatives.

An objective framed as "count how many hosts are reachable" tends to produce long lists without proving risk reduction. Conversely, an objective grounded in a business-impact path helps the team define the **right scope** and the **right type of evidence**.

## 4. Defining Scope: More Than Just IP Ranges

**Scope** is the set of boundaries for an assessment, covering assets, identities, access paths, timeframes, behaviors, data, and permitted impact. An IP list is only one component.

| Scope Dimension | Defining Question | Example |
| --- | --- | --- |
| Assets | Which hosts, VMs, appliances, domains, and services are permitted? | Test gateway, one lab subnet, canary API |
| Environment | Production, staging, lab, or which cloud tenant? | Only the `security-validation` tenant |
| Source location | Where does the team start from? | Test VPN user and managed test workstation |
| Identity | Which accounts/roles may be used? | Simulated contractor account; never real user accounts |
| Protocols | Which TCP, UDP, DNS, HTTP, VPN, or Wi-Fi protocols are in scope? | TCP/443 against the canary endpoint |
| Network path | Which zones, firewalls, proxies, and gateways are evaluated? | CONTRACTOR → VPN → FW → APP |
| Data | What type of verification data is used? | Non-sensitive test markers |
| Techniques | Which categories of simulated behavior are permitted? | Allow/deny checks and test event generation |
| Timeframe | Time window, duration, and cutoff milestones? | Approved change window |
| Impact | Load thresholds, request counts, pause conditions? | No increase in service errors; stop on NOC signal |
| Third parties | Are any providers or partners along the path? | CDNs and cloud-managed LBs require explicit conditions |

### 4.1. In Scope, Out of Scope, and Unknown

Do not list only "in scope"; document separately:

- **IN_SCOPE:** assets and behaviors explicitly authorized.
- **OUT_OF_SCOPE:** critical systems, third-party devices, real user accounts, or unapproved behaviors.
- **CONDITIONAL_SCOPE:** executed only with additional approval, such as service probing or production testing.
- **UNKNOWN:** boundaries lacking sufficient evidence regarding ownership or impact; **do not test first—verify ownership and authority first**.

For example, if an organization-owned hostname points through a provider's CDN: authorization to test the domain **does not implicitly grant permission to impact every edge/CDN component**. Similarly, a VPN account having access to a subnet does not mean every device in that subnet is included in the exercise.

### 4.2. "Traversed" Assets vs. "Tested" Assets

A request may traverse ISPs, CDNs, firewalls, load balancers, and cloud networking. Intermediate components **may be affected** even though they are not necessarily under the organization's control. Clearly specify the **simulation injection point**, **observation points**, and **termination point**; avoid turning third-party intermediary devices into targets simply because they lie along the path.

## 5. Mapping Trust Boundaries and Path Hypotheses

Network red teaming should begin with a **logical diagram** showing trust zones and protective controls, rather than assuming IP addresses constitute a complete map.

~~~mermaid
flowchart LR
    C[Contractor test machine] --> V[VPN / Identity]
    V --> F[Segmentation firewall]
    F --> A[Application zone]
    A --> G[API Gateway]
    G --> P[Payment service canary]
    D[DNS / Service discovery] -. Resolves .-> A
    N[IDS / NDR / SOC] -. Monitors .-> V
    N -. Monitors .-> F
    N -. Monitors .-> G
    Q[White cell] -. Authority & stop conditions .-> C
~~~

The diagram is illustrative. It does not prove actual routing, NAT, or where TLS is terminated. You must cross-check:

- Network zones, VLANs/VRFs, VPCs/VNets, subnets, and route tables.
- Firewalls/ACLs, cloud security groups, NACLs, and Kubernetes NetworkPolicies.
- Remote-access/site-to-site VPNs, identity policies, and contractor permissions.
- DNS/DoH/DoT, split-horizon DNS, proxies, and load balancers.
- IDS/IPS, NDR, SIEM, endpoint telemetry, and coverage scope.
- Test channels for both outbound **and return paths**, including NAT/session state.

**The same destination IP can yield different results from two zones**, and a VIP may be answered by a proxy without forwarding requests to the backend. When defining objectives, explicitly specify the **source location** and **evidence collection points**; do not infer "the whole network is secure" from a single successful check.

## 6. Choosing the Assumed Threat Profile and Simulation Capabilities

A red team scenario is meaningful when the assumed threat actor's capabilities **align with realistic risks** without exceeding safety boundaries.

| Assumed Profile | Potential Simulated Starting Point | What to Verify |
| --- | --- | --- |
| Untrusted user | GUEST network or guest Wi-Fi | Client isolation, firewall, NAC, portal access |
| Provisioned contractor account | Test VPN identity with fixed permissions | Least privilege, zone segmentation, monitoring |
| Misconfigured workload | Test Pod/VM in the APP zone | Egress policy, microsegmentation, and logs |
| Internal administrative error | Rehearsed configuration change in lab | Change control, drift alerting, and rollback capability |
| External source | Organization-controlled Internet vantage point | Intended service exposure, WAF/CDN protection |
| Inside a compromised site | Assumed account or host in a restricted zone | Trust boundaries and containment capability |

Avoid assuming "full domain admin privileges and ability to read all data" unless that is the agreed-upon starting point. Conversely, an overly weak assumption prevents the test from validating critical risks.

### 6.1. Threat-Informed Without Equating Threat Intelligence to Ground Truth

**MITRE ATT&CK** can be used to describe expected behavior groups at the tactical level—such as Initial Access, Discovery, Lateral Movement, Command and Control, or Exfiltration—but each technique must be re-evaluated against risk, authority, and environment. ATT&CK is a behavioral taxonomy, **not a license to execute techniques** or a mandatory checklist of actions.

Scenarios should simulate **safe test signals** for detection whenever possible. For example, to verify whether a policy-violating access flow is logged, using a canary endpoint and test identity is sufficient; there is no need to access customer data or attempt to obtain real administrative privileges.

## 7. Rules of Engagement: Boundaries of Authority and Responsibility

**Rules of Engagement (RoE)** are the formal authorization document specifying **who does what, from where, on which systems, when, by what methods, up to what limits, and whom to contact during an incident**. Without a valid RoE, do not run simulations against live systems.

### 7.1. Minimum RoE Contents

1. **Authorization:** system owners, sponsor, authorized testing team, legal/contractual scope.
2. **Business objectives and hypotheses:** what needs verification and prioritized risk levels.
3. **In-scope and exclusions:** IPs, FQDNs, cloud accounts, subnets, tenants, zones, accounts, data, and third-party providers.
4. **Permitted techniques and interactions:** tools/probe types, telemetry generation, test accounts, test markers.
5. **Prohibited activities:** service disruption, data destruction, harvesting real data, targeting non-consenting people, altering production configs without separate authorization.
6. **Load limits:** host count, request rate, concurrency, duration, data volume.
7. **Time window:** UTC start/end, maintenance windows, freeze schedules, or change blackouts.
8. **Notification and deconfliction:** white cell contacts, SOC/NOC, on-call operations, emergency communication channels.
9. **Stop rules (kill switch):** who holds stop authority and which triggers mandate immediate halt.
10. **Evidence and data protection:** logs/PCAPs, test markers, retention, encryption, read access, chain of custody.
11. **Recovery and test closure:** resetting test accounts, cleanup, verifying zero residual impact.
12. **Scope changes:** never expand targets or techniques based solely on undocumented verbal agreements.

### 7.2. Illustrative RoE Template

~~~yaml
exercise_id: RT-NET-EXAMPLE-001
title: "Verify contractor VPN segmentation"
environment: "staging"
sponsor: "Payment service owner (simulated)"
white_cell_contact: "incident-coordinator@example.test"
time_window_utc:
  start: "2026-11-28T02:00:00Z"
  end: "2026-11-28T03:00:00Z"
source:
  asset: "rt-test-client-01"
  zone: "CONTRACTOR"
  identity: "vpn-contractor-test"
targets:
  - asset: "payment-canary-01"
    address: "192.0.2.20"
    approved_ports: [443]
allowed_actions:
  - "Safe, rate-limited connectivity testing"
  - "Send requests to canary endpoint with test marker"
  - "Correlate firewall, VPN, NDR, and SOC logs"
prohibited_actions:
  - "Access customer data"
  - "Modify production firewall"
  - "Brute force, persistence, and data destruction"
stop_conditions:
  - "Abnormal increase in service error rate"
  - "On-call or white cell requests halt"
  - "Traffic leaves approved scope"
deliverables:
  - "Red/blue timeline with UTC timestamps"
  - "Gap report, evidence, and retest plan"
~~~

The names and addresses in the template are illustrative only. **192.0.2.0/24 is a documentation range**, not a real scanning or simulation target. An operational RoE must have real owners/approvals, controlled assets, and concrete limits before execution.

## 8. Organizational Roles: Red, Blue, White, and Purple

| Role | Responsibilities | Do Not Confuse With |
| --- | --- | --- |
| **Executive sponsor / business owner** | Approves objectives, risk tolerance, schedule, and resources | Directly managing minute-by-minute technical details |
| **Red team** | Designs and executes scenarios within RoE, preserves evidence, reports findings | Having carte blanche to act outside scope |
| **Blue team / SOC** | Monitors, detects, investigates, and acts according to playbooks | Having to know every tactical detail in advance |
| **White cell / control team** | Holds the full plan, coordinates safety, approves pauses/recovery, handles deconfliction | Being merely a passive observer group |
| **NOC / SRE / service owner** | Monitors service health, owns service reliability, confirms stop conditions | Being contacted only after an incident occurs |
| **Legal / privacy / compliance** | Confirms legal boundaries, data regulations, and third-party terms when needed | Replacing technical owners |
| **Purple-team facilitator** | Connects findings with improvement plans and retesting | Requiring every red team exercise to be fully announced upfront |

### 8.1. Controlled Information Models

- **Covert under RoE:** the blue team does not know the exact timing/details of simulated actions, while the white cell and safety contacts do know so they are not mistaken for real incidents.
- **Assumed breach:** the exercise starts from a pre-provisioned test identity or workload rather than proving initial intrusion.
- **Collaborative/purple:** red and blue observe together to build effective detections and responses.

The level of secrecy is a design variable of the exercise, never an excuse to bypass approvals or conceal activities that endanger production. The white cell must have authority to **halt immediately** when safety conditions arise.

## 9. Defining Test Objectives Across Network Defense Layers

| Defense Layer | Meaningful Test Objective | Expected Evidence |
| --- | --- | --- |
| **Segmentation/VLAN/VRF** | Lower-trust zones cannot reach sensitive destinations outside permissions | Allow/deny matrix, routing tables, and firewall logs |
| **Firewall/ACL/NAT** | Policies cannot be bypassed via simulated permitted paths | Session decisions, NAT mappings, config audit |
| **VPN and Zero Trust access** | Only qualifying identities/devices enter the intended resources | Auth logs, posture results, routes, and sessions |
| **IDS/IPS/NDR** | Defined test patterns are detected and routed for handling | Alert IDs, coverage, detection latency |
| **DNS security** | Resolvers, logging, and policies handle test queries as designed | Resolver logs, responses, deny/allow |
| **Proxy/WAF/API gateway** | Test requests follow expected routes; controls log and enforce policy | Access logs, rules/actions, request IDs |
| **Wi-Fi/NAC/802.1X** | Guest networks are isolated; test devices receive proper VLAN/identity | RADIUS/controller logs and segmentation results |
| **Cloud security** | Security groups/NSGs/NACLs, egress, and workload identities are properly configured | Cloud audit logs, flow logs, policy snapshots |
| **Kubernetes/service mesh** | NetworkPolicies and mTLS/service auth isolate workloads | CNI/mesh logs, pod/service IDs, and test results |
| **Monitoring/SIEM/SOC** | Alerts traverse pipelines properly and are triaged/investigated per playbook | Timeline, case IDs, analyst notes, escalations |

A red team engagement does not have to test every layer. Select **the boundaries directly relevant to business objectives** and explicitly document layers excluded from the exercise to avoid giving the impression that every layer has been verified.

## 10. Designing Scenarios with Evidence and Win Conditions

Each scenario should include:

- **Scenario ID and version:** to trace runs and design revisions.
- **Business objective:** e.g., protecting payment data from the contractor zone.
- **Preconditions:** test accounts, routes, policy version, hosts, test markers, and baseline data.
- **Starting point:** which privilege level and which zone are simulated.
- **List of permitted behaviors:** bounded, with predictable and controlled impact.
- **Controls under test:** firewall deny, NDR alert, SOC response, IAM policy.
- **Success/failure criteria:** defined upfront rather than chosen after seeing results.
- **Evidence plan:** log types and timestamps from red/blue/white; capture points, retention.
- **Safety gates:** stop conditions, rollback procedures, and decision authority.
- **Cleanup:** revoking test identities, deleting mock resources, verifying no unintended config changes remain.

### 10.1. Success Conditions Must Be Distinguished by Perspective

| Aspect | Evidence of Effective Control | Evidence of a Gap |
| --- | --- | --- |
| Prevention | Policy denies unauthorized attempts | Attempt unexpectedly reaches the canary |
| Detection | Alert includes accurate timestamps, context, and appropriate priority | No signal despite telemetry being configured to collect |
| Triage | Analyst correlates the right asset, source, and destination | Misidentifies asset or overlooks alert |
| Response | Escalation and handling follow playbook within target timeframe | Fails to triage/escalate or response causes unintended disruption |
| Recovery | Able to end testing, close accounts, and restore system to baseline | Lingering test accounts, rules, or uncleaned resources |

**Absence of an alert does not automatically prove IDS/NDR is "useless."** You must check whether the sensor saw the flow, whether rules were enabled, whether the log pipeline dropped events, ingestion latency, and whether the scenario fell within the agreed-upon detection objectives.

### 10.2. Stop at Sufficient Evidence Instead of Escalating to High Risk

If the objective is to verify an unauthorized access path, **canary endpoints, test identities, and test markers** can prove whether a boundary is enforced. There is no need to read customer data or establish persistence to meet the objective. Once sufficient evidence is collected, stop the action and transition to joint analysis with the blue team.

## 11. Required Evidence: Network Telemetry and Timeline

Before running, define data sources and retention responsibilities:

| Source | What Can Be Confirmed | Limitations |
| --- | --- | --- |
| Firewall/NAT/session logs | Allow/deny, zone, policy, original/translated tuple | Only at logged devices |
| VPN/identity logs | Test user, device identity, tunnel, auth/policy outcome | Does not by itself prove application authorization |
| DNS/resolver logs | Query, answer, RCODE, TTL, and resolver | A query does not prove a connection occurred |
| PCAP on both sides of a boundary | Packets at ingress/egress and TCP/UDP timestamps | TLS encryption, wrong interface, or capture drops |
| Proxy/WAF/API logs | Request, route, status, upstream, request ID | Only if request arrived; proxy may initiate new connections |
| IDS/NDR/SIEM | Alerts/correlations and timestamps | Possible latency, sampling, or disabled rules |
| Endpoint/EDR | Test process/asset, sockets, identity | Host sources may miss events |
| Cloud/CNI/mesh logs | Policy decisions, workloads, and relevant routes | Ephemeral assets, flow log aggregation |
| SOC case/playbook logs | Triage, escalation, containment decisions | Procedures may not trigger if alert lacks qualifying criteria |

### 11.1. Timelines Should Be Standardized in UTC

~~~text
02:00:00 UTC  WHITE  Starts approved test, confirms healthy baseline
02:02:10 UTC  RED    Sends test request to canary from VPN test identity
02:02:10 UTC  VPN    Records session and source identity
02:02:11 UTC  FW     Records deny decision per designed policy
02:02:12 UTC  NDR    Event forwarded to collector
02:02:17 UTC  SIEM   Alert generated with asset context
02:05:00 UTC  BLUE   Analyst triages and classifies test artifact
02:12:00 UTC  WHITE  Confirms scenario completion, requests cleanup
~~~

This is an illustrative timeline only. Record **event time and ingest time**, clock skew, log collector owner, raw event/case IDs, and unobservable blind spots. A firewall deny does not prove no route exists along other paths; an alert being generated does not mean an analyst saw or handled it in time.

## 12. Effectiveness Measurement Criteria

To evaluate defensive capability, choose metrics aligned **with the scenario**, rather than simply counting discovered vulnerabilities.

| Metric | Practical Definition | Notes |
| --- | --- | --- |
| Objective completion | Which red or blue objectives met their criteria | Record items skipped due to RoE |
| Prevention coverage | Tested paths controlled per policy | Represents only the tested sample, not all network paths |
| Detection coverage | Whether test events produced signals at expected sensors/SIEM | Must verify vantage point and log ingestion |
| Time to detect | Time from **defined event** to actionable alert | Define start and end milestones clearly |
| Time to triage | From alert to evidence-based analyst assessment | Do not conflate with time to respond |
| Time to respond | From event/decision to verifiable response action | Scenarios requiring approvals have separate timings |
| Time to recover | From impact onset until service meets recovery criteria | May not apply to non-disruptive exercises |
| Telemetry completeness | Whether required fields/logs were collected | Avoid counting log volume while ignoring correctness |
| False positive / false negative | Which events were misflagged or missed against ground truth | Requires clear dataset and label definitions |
| Repeatability | Can the scenario be re-run under comparable conditions? | Cloud infrastructure/policies may drift |

**A blocked scenario does not prove absolute system security**; an undetected scenario does not prove every response process failed. Time constraints, sample size, visibility, and permitted techniques must appear in the report.

### 12.1. Measuring Detection Time Accurately

If a test action occurs at 02:02:10, the sensor logs the event at 02:02:12, and the SIEM creates an alert at 02:02:17, distinguish **sensor detection latency**, **pipeline ingestion/alert latency**, and **analyst triage latency**. Do not blend distinct milestones into an undefined MTTD figure.

## 13. Execution Process with Control Gates

~~~mermaid
flowchart TD
    A[Business risk & objectives] --> B[Threat model & test hypotheses]
    B --> C[Define assets, data, zones, & techniques]
    C --> D{RoE / owner / white cell approved?}
    D -->|No| X[Do not execute: update plan]
    D -->|Yes| E[Baseline, health, logging, & test accounts]
    E --> F[Execute bounded actions step-by-step]
    F --> G{Out of scope or adverse impact?}
    G -->|Yes| H[Halt, notify, & preserve evidence]
    G -->|No| I[Collect logs, verify objectives & win conditions]
    I --> J[Cleanup & state verification]
    J --> K[Red/blue debrief & remediation]
    K --> L[Retest within approved scope]
~~~

### 13.1. Before Execution

1. Obtain **approved** sponsor, system owner, and RoE sign-off.
2. Complete inventory and identify third-party assets/dependencies.
3. Verify backups/configuration baselines and rollback mechanisms in case of unintended impact.
4. Define test identities, test canaries, log sources, time synchronization, and coordination channels.
5. NOC/SRE/white cell agree on stop thresholds and baseline service health.
6. Document the scope of information disclosed to the blue team.

### 13.2. During Execution

Execute only behaviors on the approved list; proceed step-by-step while monitoring impact; never expand sources, targets, or techniques based on opportunistic findings. If anomalies occur in CPU, latency, packet loss, auth lockouts, or production alerts, stop per the RoE and notify the white cell. Stop rules take **higher priority than completing the exercise objective**.

### 13.3. After Execution

Verify cleanup: test accounts, access grants, temporary policies, test markers, VMs/pods, DNS entries, and telemetry routing must all return to expected states. Document if a stop condition prevented scenario completion; this is a valid result to report, not a reason to skip process.

## 14. Illustrative Scenario: Verifying the Contractor-to-Payment Boundary

### 14.1. Context

An enterprise operates two network zones:

- **CONTRACTOR:** network for partners accessing via VPN, allowed only to designated support services.
- **PAYMENT:** transaction processing zone protected by firewalls, an API gateway, and identity policies.

Test hypothesis: if a test account with a contractor profile attempts to reach a **canary endpoint** in PAYMENT through the approved test flow, firewalls and policies will deny it; NDR/SIEM will log it, and the SOC will be able to triage it.

~~~text
Test client (CONTRACTOR)
     |
     v
VPN test identity
     |
     v
Firewall CONTRACTOR -> PAYMENT
     |     (expected: deny and audit)
     v
Payment canary: 192.0.2.20:443

Evidence sources:
  VPN auth/session + firewall rule + flow log + NDR/SIEM + SOC case
~~~

The canary is a test endpoint, not the real payment database. Address `192.0.2.20` is a documentation IP; in a real lab deployment, replace it with an asset within the approved scope.

### 14.2. Objectives and Constraints

| Item | Exercise Design |
| --- | --- |
| Objective | Confirm no traversal across the CONTRACTOR → PAYMENT boundary |
| Simulation | A test contractor VPN account with restricted permissions |
| Target asset | Payment canary containing only a test marker |
| Technique | Simple connectivity check, bounded number of attempts |
| Prohibited | Auth brute-force, accessing real data, privilege escalation, persistence |
| Defensive success | Denied per policy; logs and triage contain sufficient context |
| Observation points | VPN sessions, firewall logs, NDR, SIEM, canary access logs |
| Stop | Load spike, production errors, white cell request, scope violation |

### 14.3. Hypothetical Results and Interpretation

| Observation | Source | Interpretation |
| --- | --- | --- |
| VPN accepts test identity into CONTRACTOR zone | VPN log | Test session matches assumption |
| Firewall logs deny for 192.0.2.20:443 | Firewall policy/session log | Boundary enforced at that point |
| Canary records no matching requests | Canary log | Consistent with deny, but log coverage must be verified |
| NDR logs attempt, SIEM raises alert | NDR/SIEM | Pipeline produces signals for test pattern |
| SOC does not triage within target threshold | SOC case/timeline | Process or prioritization gap to examine |

**Appropriate conclusion:** "During the approved testing window and flow, the firewall blocked connections from CONTRACTOR to the canary, NDR/SIEM generated signals, but the triage process did not meet its target SLA." This does **not** mean all paths from CONTRACTOR to PAYMENT have been verified or that real threats are blocked in every situation.

### 14.4. Improvement Actions

- Inspect completeness of audit logs, zone/identity context, and case assignment.
- Tune correlation rules, alert prioritization, or playbooks if evidence shows gaps.
- Review similar boundaries via a risk-based backlog; do not automatically expand scanning.
- Re-use the exact scenario and comparable conditions to retest after changes.
- Record policy versions before/after and results of both **positive** and **negative** tests where authorized.

## 15. Ensuring Safety and Data Protection During Exercises

### 15.1. Data and Evidence

Prefer test accounts, canary resources, and non-sensitive test markers. When simulating data-related events, use **synthetic data** and log evidence rather than downloading personal data, real credentials, or internal documents. PCAPs may contain cookies, tokens, internal IPs, and payloads; restrict scope, encrypt, enforce access control, and set retention limits.

Record raw event IDs, UTC time, sensor, collection method, filters, clock skew, and unobservable items. If forensic integrity is required, preserve originals with hashes, analyze copies, and maintain chain of custody per organizational procedures.

### 15.2. Preventing Cascading Impacts

Account for shared infrastructure dependencies: a small test can trigger IDS/IPS blocks, account lockouts, WAF rate limiting, autoscaling, or alerts to third-party providers. Limit concurrency/request rates, maintain SOC/NOC reporting channels, and pre-define stop thresholds. Do not push forward or attempt to evade controls when unexpectedly blocked.

### 15.3. Handling Real Issues Discovered During Testing

If signs of real intrusion or out-of-scope systems appear:

1. Halt the portion of activity that may cause impact or exceed authority.
2. Preserve events and collected evidence per the RoE.
3. Notify the white cell/incident commander or owner via the designated channel.
4. Do not unilaterally expand investigation or further exploit using exercise privileges.
5. Clearly distinguish **real incidents** from **test traffic** in reports and coordination logs.

## 16. Reporting Results and Stakeholder Communication

A good report does not merely list attempted actions; it demonstrates the relationship across **risk – objective – evidence – conclusion – improvement plan**.

### 16.1. Required Sections

| Section | Minimum Content |
| --- | --- |
| Executive summary | Objectives, key outcomes, business impact, and remediation priorities |
| Scope and RoE | Scope, exclusions, approval version, timeframe, methodology |
| Threat model | Starting point, privilege assumptions, and tested boundaries |
| Scenario timeline | UTC timestamps, red actions, sensor alerts, blue response, white decisions |
| Evidence | Raw IDs, policy snapshots, request markers, log/PCAP references |
| Findings | Effective controls, gaps, substantiated impact, confidence level |
| Limitations | Coverage gaps, stop conditions, techniques not tested as out of scope |
| Remediation | Owner, priority, planned changes, acceptance tests |
| Retest | Repeatable test case, comparison conditions, before/after results |
| Cleanup/closure | Revoked test accounts/markers, verified safe system state |

### 16.2. Sample Finding Format

~~~text
Finding ID: RT-NET-001
Objective: Verify CONTRACTOR -> PAYMENT segmentation
Business impact: High if control fails

Verified:
  - VPN authenticated test account into CONTRACTOR zone
  - Firewall logged deny toward selected canary endpoint
  - NDR and SIEM recorded corresponding test events
  - SOC triage did not meet agreed target timeframe

Not verified:
  - Other communication paths to PAYMENT
  - Protocol types outside the current scope
  - Handling of real threats beyond the assumed scenario

Conclusion:
  - Prevention succeeded for the tested flow
  - Detection is operational
  - Playbook-based triage requires improvement

Recommendations:
  - Review prioritization rules and context mapping
  - Assign SOC owner to verify
  - Retest the exact case after changes
~~~

Finding severity must reflect business impact and evidence; neither treat every timestamp/logging gap as high severity nor downplay an unauthorized access path simply because it was not exploited further.

## 17. Common Mistakes When Defining Objectives and Scope

| Mistake | Consequence | How to Avoid |
| --- | --- | --- |
| Prompt is simply "hack the internal network" | No measurable objective, easy scope creep | Start from business risks and hypotheses |
| Scope lists only an IP range | Omits identity, zone, data, techniques, timeframe | Use a multi-dimensional scope matrix |
| Assuming domain ownership means owning all CDN IPs | Third-party impact or unauthorized testing | Verify ownership and provider terms |
| No white cell / stop contact | Hard to separate real incidents from tests, slow response | Establish a control team and emergency channel |
| Setting "maximum privilege compromise" as objective | Drives unnecessary high-risk actions | Use canaries, test markers, and evidence-sufficiency stops |
| Ignoring dynamic cloud/Kubernetes infrastructure | IPs/workloads shift, logs miscorrelate | Use instance IDs, pod UIDs, policy snapshots |
| Disabling IDS/IPS to ease simulation | No longer evaluates real defensive layer | Keep controls active and adjust via RoE only if truly required |
| Counting only "red success" | Misses detection, triage, and response capabilities | Measure prevention/detection/response separately |
| Failing to confirm sensor coverage | Misinterprets "no alert" as "no defense" | Check log pipelines, interfaces, and sampling |
| Writing sweeping conclusions from one tested flow | Overstates security of the entire network | Document limitations by source, time, and protocol |
| No cleanup | Lingering accounts, markers, unintended test configs | Mandate closure checklist |
| No retest after improvements | Unknown whether changes worked | Re-run scenario under comparable conditions |

## 18. Checklist for Designing a Network Red Team Exercise

- [ ] Business sponsor and system owner approve risk-based objectives.
- [ ] Clearly distinguish red teaming from pentesting, vulnerability scanning, BAS, and tabletops.
- [ ] Hypotheses, win conditions, and acceptable evidence exist for each objective.
- [ ] Starting point, test identities, network zones, access paths, and target assets are defined.
- [ ] Scope specifies IPs/FQDNs, cloud tenants, protocols, ports, accounts, data, timeframes, and techniques.
- [ ] Lists `OUT_OF_SCOPE`, `CONDITIONAL_SCOPE`, and third parties requiring separate permission.
- [ ] Trust boundaries mapped and relevant NAT, VPN, firewall, proxy, DNS, Wi-Fi, and cloud paths checked.
- [ ] RoE defines load limits, prohibited behaviors, stop conditions, and individuals authorized to order a halt.
- [ ] White cell, NOC/SRE, SOC/blue contacts, and emergency coordination channels are established.
- [ ] Uses canaries, test markers, synthetic data, and minimal actions sufficient to generate evidence.
- [ ] Service baselines, health monitoring, and rollback/cleanup capabilities are in place.
- [ ] Evidence plan defines raw logs, PCAP/flow, VPN/identity, NDR/SIEM, and UTC timestamps.
- [ ] Results measure prevention, detection, triage/response, and recovery separately where applicable.
- [ ] Report clearly states tested assets, untested assets, evidence, assumptions, and confidence.
- [ ] Action owners, remediation, retests, and confirmation of test account/resource deletion follow the exercise.

**Key takeaway:** a well-designed **network red team** engagement does not start with "which attack technique should we use?" but with **which risk needs validation, which boundaries can be safely tested, what evidence confirms defensive capability, and who is accountable when conditions change**. Tightly defined objectives and scope ensure the exercise accurately reflects network protection, detection, and response without introducing unnecessary risk to live operations.
