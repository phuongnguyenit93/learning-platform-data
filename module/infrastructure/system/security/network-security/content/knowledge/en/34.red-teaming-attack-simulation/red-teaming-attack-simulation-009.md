# Distinguishing Red Team, Penetration Test, and Purple Team

## 1. Three Testing Approaches Sharing Security Goals Yet Asking Different Questions

An organization with firewalls, VPNs, network segmentation, IDS/IPS, and comprehensive monitoring may still not know whether defensive layers **work together when a multi-step attack sequence unfolds**. To evaluate systematically, security practitioners use **penetration testing**, **red teaming**, and **purple teaming**.

These three terms are related, yet **not synonymous**:

- **Penetration test:** *Within the authorized scope, what exploitable weaknesses exist, what is their concrete impact, and what must be fixed?*
- **Red team:** *How far can an adversary with modeled capabilities and objectives progress across multiple defensive layers, and does the organization detect, block, and respond in time?*
- **Purple team:** *When simulators and defenders collaborate actively, which signals must be detected, which rules are missing, and which improvements have been proven to work?*

This lesson belongs to the **Red Teaming and Network Attack Simulation** chapter of the **SECURITY_NETWORK_SECURITY** module. Examples connect directly to network segmentation, firewalls, VPNs, identity controls, IDS/IPS, DNS, Wi-Fi, and cloud infrastructure. Discussion covers **authorized activities** aimed at learning, validating defenses, and improving resilience.

### Learning Objectives

After this lesson, learners can:

1. Explain the objectives, scope, methods, evidence, and outputs of each format.
2. Distinguish **testing individual weaknesses** from **validating attack chains and response capability**.
3. Design a network test scenario from all three perspectives.
4. Draft **Rules of Engagement (ROE)** and stop criteria so testing causes no unintended impact.
5. Interpret outcome metrics such as impact severity, detection rate, detection latency, and post-improvement effectiveness.
6. Decide whether to choose penetration testing, red teaming, purple teaming, or a combination based on the question that needs answering.

## 2. Overview Comparison Table

| Dimension | Penetration Test | Red Team | Purple Team |
|---|---|---|---|
| **Primary question** | Where can weaknesses be exploited? | What objectives can an adversary achieve across multiple defensive layers? | What do defenses see, what is missing, how do we fix and verify? |
| **Evaluation unit** | Assigned applications, hosts, devices, services, segments, or surfaces | Goal-driven behavior chains and adversary hypotheses | Individual test behaviors, telemetry, detections, triage, and response |
| **Scope** | Typically tightly bound by asset list and methodology | May span multiple systems/people/processes, yet still bounded by ROE | Scoped to a set of behaviors, defensive use cases, or event chains needing improvement |
| **Initial knowledge** | May be black-box, gray-box, or white-box | Based on threat scenario and stipulated knowledge level | Both sides share enough info to test and tune |
| **Blue team coordination** | Usually announced ahead and coordinated within scope | May limit detail disclosure to SOC if ROE permits; white cell manages safety | Active collaboration, rapid testing and feedback |
| **Priority** | Discovering and validating vulnerabilities, impact levels, remediation | Evaluating protection of a target, detection, and response | Increasing detection/response coverage and quality |
| **Duration** | Often relatively short, depending on scope | May run longer to evaluate multiple stages | Can run as sessions, sprints, or recurring programs |
| **Tools** | Manual checks, scanners, config reviews, scripted tests | Adversary emulation techniques, control-chain assessments, coordination tools | Controlled simulation tasks, SIEM/EDR/NDR, detection engineering |
| **Key metrics** | Confirmed weaknesses, impact ratings, remediation pass rate on retest | Objective achieved/blocked, time to detect/respond, and defensive chain breaks | Share of tests generating signals, accurate detections, accurate triage, verified improvements |
| **Deliverables** | Vulnerability report with evidence and fix guidance | Narrative/timeline, people–process–tech findings, objective evaluation | Detection gap register, improved rules/playbooks, before–after evidence |
| **Limitations** | Can miss chained weaknesses and SOC response readiness | Does not prove every surface is clean; outcomes depend on scenario | Does not by itself replace broad vulnerability discovery or independent validation |

**Exploitation depth is not the sole classification criterion.** A penetration test can be deeply technical; a red team engagement may use minimally invasive simulation to verify detection and response. Nor is a purple team necessarily a standalone department—it is commonly a **collaborative operating model** between simulators and defenders.

## 3. Penetration Test: Finding and Proving Weaknesses

### 3.1. Objectives and Mindset

**Penetration testing** is an authorized activity aimed at identifying and validating security weaknesses that could be abused within an **agreed asset scope**. Testers evaluate vulnerabilities, misconfigurations, weak auth/authz, flawed network segmentation, application logic flaws, or outdated components; when necessary, they demonstrate impact safely and under control.

Example questions within network security scope:

- Does the firewall allow workstations to reach the database VLAN directly outside the policy matrix?
- Is a VPN gateway management interface exposed to unauthorized zones?
- Can guest Wi-Fi reach internal systems meant to be isolated?
- Do network devices still run firmware carrying vulnerabilities per vendor advisories?
- Does a test user account hold overly broad privileges in the cloud firewall configuration console?

### 3.2. Typical Workflow

~~~mermaid
flowchart LR
    A["Agree scope & ROE"] --> B["Catalog exposed surfaces"]
    B --> C["Evaluate configs & weaknesses"]
    C --> D["Safely validate impact"]
    D --> E["Analyze risk & root cause"]
    E --> F["Report, remediate, retest"]
~~~

A typical cycle includes:

1. **Scoping:** define IPs/FQDNs, network zones, apps, test accounts, permitted test types, schedules, and off-limits systems.
2. **Bounded reconnaissance:** gather test-relevant info, prioritizing provided inventories and approved sources.
3. **Assessment:** review configurations, protocols, patches, authentication, and connection flows item by item.
4. **Validation:** confirm flaws with minimal-impact evidence. No need to extract real data or seize full system admin rights just to prove misconfigured permissions.
5. **Risk analysis:** describe exploitation preconditions, CIA (confidentiality, integrity, availability) impact, difficulty, and existing mitigations.
6. **Remediation and retest:** propose fixes, verify proper implementation without breaking required functionality.

The key output is an **actionable findings list**: asset, weakness, preconditions, evidence, impact, remediation, owner, and retest result.

### 3.3. What a Penetration Test Does Not Automatically Prove

Even when critical flaws are found, a penetration test **does not automatically tell you** whether the SOC would detect a real attack chain, whether responders coordinate well, or whether a specific adversary could reach business goals under live operations. Conversely, a clean pentest with zero findings is no absolute guarantee that infrastructure cannot be breached: outcomes depend on time, scope, permitted techniques, and unobservable areas.

**Black-box, gray-box, and white-box** describe how much info/access testers receive—**they are not synonyms for pentest, red team, and purple team**. For example, both pentests and red teams can start with limited information.

## 4. Red Team: Validating Defensive Chains Against a Simulated Adversary

### 4.1. How Is Red Teaming Different?

**Red teaming** simulates adversary behavior with **selected threat hypotheses and objectives**. Rather than asking "how many vulnerabilities exist?", an engagement asks:

> If a restricted VPN account is assumed compromised in a test scenario, does the organization detect and stop an access chain toward the segmented finance zone?

Red teaming focuses on:

- **Agreed business objectives:** e.g., verifying reachability to a critical asset without executing truly harmful acts.
- **Adversary model:** motivation, initial conditions, capabilities, and TTPs (tactics, techniques, and procedures) aligned with threat intelligence.
- **Multi-layer chaining:** identity/VPN → network access → segmentation/firewall → services → monitoring → response.
- **Detection and response capability:** did the SOC spot the behavior? Who claimed it? Did they investigate accurately? Did they stop the objective chain in time?
- **Safety conditions:** simulating via approved accounts and systems, fake data, markers, or non-disruptive evidence.

A red team does not have to exploit a brand-new vulnerability. It may start from an **assumed breach**: assuming an adversary already holds coordinator-granted initial access to focus on evaluating internal controls and detection rather than spending time bypassing an out-of-scope perimeter door.

### 4.2. Typical Red Team Workflow

1. **Select objectives and adversary:** driven by business risk, critical assets/services, and threat models.
2. **Design scenario:** state initial assumptions, plausible progression paths, expected TTPs, required evidence, and win conditions.
3. **Issue ROE:** agree on permitted systems, prohibited techniques, schedules, traffic limits, synthetic data, white cell, emergency stop channels, and SOC coordination rules.
4. **Execute per approved scenario:** simulate each behavior under impact limits; maintain timestamps and evidence logs.
5. **Observe blue team:** did alerts fire, were they triaged accurately, and did response occur within acceptable bounds?
6. **Debrief:** merge timelines from both sides to spot signal drops or coordination bottlenecks; produce improvement plans and retests.

Not every engagement tests human-element techniques (phishing, vishing, physical access). Those require **separate authorization, target exclusions, and safeguards** if included in the ROE; never add them unilaterally just because an engagement is called a red team.

### 4.3. Win Conditions and Interpretation Limits

A scenario might record **simulated objective achieved** while the blue team also detected it early and responded properly—or conversely, the red team might miss an objective due to time limits while a major detection gap persists. Therefore report **objectives, tested paths, what was simulated, what was omitted, observed events, and organizational response**. Never use "red won / blue lost" as the sole takeaway.

Each exercise observes only **a specific set of hypotheses, assets, and points in time**; it never replaces enterprise-wide vulnerability management or routine compliance testing.

## 5. Purple Team: Turning Test Behaviors into Verified Improvements

### 5.1. Purple Teaming as a Collaborative Method

In **purple teaming**, adversary simulators and defenders **share scenarios, signals, and outcomes**, typically in tight feedback loops. The main goal is elevating **telemetry, detection logic, triage, investigation, containment, and playbooks**.

For example, simulators run a login sequence using a **test account** over VPN from an authorized environment, then attempt connecting to a test target in another zone. The blue team inspects VPN logs, IdP, firewall flow logs, and SIEM:

- Did expected login and device/location-change events appear?
- Did a firewall-denied flow reach the SIEM pipeline?
- Did the alert attach the right user, IP, device, zone, and timestamp?
- Did investigators get enough evidence to separate tests from real incidents?
- After tuning logs/rules/playbooks, did **re-running the same check** yield better results?

### 5.2. Verification Loop

~~~mermaid
flowchart TD
    A["Select TTP/use case & detection criteria"] --> B["Confirm required telemetry"]
    B --> C["Simulate approved behavior"]
    C --> D["Blue team observes, investigates, responds"]
    D --> E{"Meets criteria?"}
    E -->|"Not yet"| F["Fix log collection, detections, playbooks"]
    F --> C
    E -->|"Met"| G["Store evidence & close test case"]
    G --> H["Add to regression testing"]
~~~

A purple team **does not have to exist as a separate department**. Programs can organize joint sessions across red team, SOC, network security, IAM, cloud security, and developers. The distinction is **transferring knowledge and verifying improvements inline**, rather than handing over a static report only at the end.

### 5.3. Useful Outputs

- Matrix mapping test cases/TTPs → telemetry sources → detection rules → playbooks → outcomes.
- **Gap register:** missing logs, missing fields, noisy rules, missing enrichment, unclear ownership, or slow response.
- **Before/after** analysis post-change, including test pass rates and side effects on legitimate operations.
- Regression conditions to include in **regression testing** whenever firmware, firewall rules, VPNs, SIEM, or identity systems change.

Purple teaming can also uncover vulnerabilities, yet its primary output is **empirically verified defensive improvement**.

## 6. Viewing All Three Approaches on the Same Network Scenario

### 6.1. Shared Problem

An enterprise grants users access to internal applications over VPN/ZTNA. The **USER/VPN** zone is permitted HTTPS to apps; the **DATABASE** zone accepts connections only from approved backends. The SOC collects logs from VPN, IdP, firewall, IDS/IPS, and EDR.

~~~mermaid
flowchart LR
    U["Test account/device"] --> V["VPN / ZTNA"]
    V --> F["Segmentation firewall"]
    F --> A["Internal HTTPS app"]
    A --> D["Database"]
    F -.->|"Default deny"| D
    V --> L["VPN + IdP logs"]
    F --> N["Firewall / IDS logs"]
    L --> S["SIEM / SOC"]
    N --> S
~~~

### 6.2. Three Approaches

| Format | Question in Same Scenario | Approved Activity | Final Evidence |
|---|---|---|---|
| **Penetration test** | Are there ACL/segmentation or privilege errors letting VPN users hit the database directly? | Test approved source–dest–port pairs, inspect rules and configs, validate minimal impact | Flawed/valid rules, actual routes, positive/negative tests, impact, fix advice |
| **Red team** | Can an adversary starting from test VPN rights reach the target, and does the SOC detect/respond? | Simulate behavior chain within scope using test hosts/data, track timeline; blue handles per ROE | Red–blue timeline, checkpoints achieved/missed, detect/respond times, chain breaks |
| **Purple team** | Does the SOC accurately observe and alert on anomalous VPN logins, segmentation blocks, and app access? | Execute test cases one by one, inspect logs jointly with blue, tune rules/playbooks, re-run | Detection matrix, missing fields/logs, before–after results, regression tests |

**The same firewall default-deny rule** can be examined by all three: pentest checks **prohibited access paths**, red team evaluates **attack progression and holistic response**, and purple team verifies **logs/alerts and handling workflows** when behaviors are blocked or look anomalous.

### 6.3. Examples of Distinct Result Records

**Penetration test:** "From a test account in group `VPN-USER`, TCP connections to the database were blocked on firewall `F-01` under policy `P-12`. Switching to another approved test source IP revealed a legacy exception allowing a broader range than intended; confirmed rule hits via logs and recommended narrowing the exception."

**Red team:** "Under an assumed-breach scenario, simulated cross-VLAN movement was blocked at the DATABASE boundary. The firewall logged the event, yet the SOC failed to open a case due to missing rule mappings and asset criticality. The final objective failed; a gap in event detection/prioritization remains."

**Purple team:** "After adding asset enrichment, fixing the correlation rule, and adjusting the playbook, re-running the test case fired an alert containing account, source IP, zone, policy ID, and asset owner. Investigators identified root cause within target SLAs; evidence and regression test saved."

These outcomes are **simulated scenarios** illustrating report writing, not real findings on any actual system.

## 7. Scoping, ROE, and Safety Controls

Both red teaming and penetration testing are technical activities **capable of impacting systems**, so they require **explicit authorization**. Purple teaming also needs scope boundaries because even controlled simulations increase log volume, alter endpoint state, or trigger operational alerts.

### 7.1. What an ROE Must Clarify

| Component | Questions to Answer |
|---|---|
| **Authority** | Who owns the assets, who approves, when does validity start/end? Do third parties require separate consent? |
| **Objectives & scope** | Which IPs, FQDNs, tenants, VLANs, accounts, devices, and systems are permitted; which are **out of scope**? |
| **Technical depth** | Observation only, config tests, behavior simulation, or what level of impact validation? Which techniques are banned? |
| **Accounts/data** | Are lab accounts and canary/mock data used? How is real data protected if encountered accidentally? |
| **Safety limits** | Max traffic, schedule, sensitive systems, backups, availability requirements, cutoff points? |
| **Notification** | Who knows everything, who knows only high-level goals, is the blue team notified before each test? |
| **White cell** | Who is the neutral control team enforcing ROE, tracking risk, and holding stop authority? |
| **Communication** | Emergency escalation channels for real incidents, unexpected alerts, or user-impact risk? |
| **Evidence preservation** | Time sync, source logs, evidence storage, access rights, and confidentiality rules? |
| **Cleanup** | Revoking test users/tokens, deleting temp rules/assets, restoring configs, confirming zero side effects? |
| **Stop conditions** | When to halt immediately: outage, monitoring loss, scope breach, sensitive data exposure? |
| **Change approval** | If scope or techniques must change, who decides and how is it documented? |

**For red teams:** keeping the scenario secret from part of the SOC **does not mean** nobody knows. The white cell and authorized owners must hold full details, rescue channels, and stop authority. If the SOC responds as to a real incident, safety must be managed to prevent unscripted disruption.

### 7.2. Condensed ROE Template

~~~yaml
exercise_id: NT-EXERCISE-009
exercise_type: purple_team
objective: "Verify detection of VPN logins and unauthorized cross-zone access"
owner: network-security
approval_status: approved
scope:
  test_sources:
    - "10.10.10.21"    # Organization-owned test host
  test_destinations:
    - "10.20.20.10"    # Simulated endpoint
  test_accounts:
    - "exercise-user"
  excluded:
    - "production-database"
    - "third-party-systems"
allowed_actions:
  - "controlled test login"
  - "limited benign connection attempts to approved endpoints"
  - "read-only review of approved firewall and VPN logs"
prohibited_actions:
  - "service disruption or load testing"
  - "real credential harvesting"
  - "modification or extraction of real business data"
  - "persistence outside approved test infrastructure"
control:
  white_cell: "exercise-coordinator"
  stop_condition: "production impact, unexpected scope, loss of monitoring"
  evidence_storage: "approved-evidence-repository"
  cleanup_required: true
  retest_after_improvement: true
~~~

This is an **illustrative schema**, insufficient on its own to authorize deployment. A formal ROE still requires approver names, execution schedule, emergency contacts, and incident procedures. IPs shown are private documentation examples.

### 7.3. Safe Simulation Practices

**Prefer simulating impact over causing real impact:** for instance, use canary/test records to prove access to a protected zone instead of copying real data; use benign test actions to produce investigation signals rather than destructive or disruptive code. Keep simulation fidelity sufficient to test target controls and document fidelity explicitly in reports.

Upon unexpectedly encountering signs of real intrusion, out-of-scope sensitive data, or degraded production systems, operators must **halt per the ROE, preserve evidence, and notify designated channels**. Never expand tasks unilaterally to investigate unauthorized systems.

## 8. Test Design and ATT&CK Mapping

**MITRE ATT&CK** is a public knowledge base of real-world adversary tactics and techniques. It can describe **target behaviors, prerequisites, and needed telemetry** for red/purple teams. ATT&CK is a **common vocabulary**, not a mandatory test checklist or proof that every adversary has been emulated.

### 8.1. Sample Observation Matrix

| Approved Behavior / Scenario | Expected Signal Sources | What Should Blue Team Do? | Verification Method |
|---|---|---|---|
| Test VPN login from new device | VPN gateway, IdP, device posture, MFA logs | Link user, device, auth state, and risk level | Match test time against logs and case |
| Connection from USER VLAN to DATABASE blocked | Firewall allow/deny, flow logs, NDR | Identify exact source, dest, zone, policy, and priority | Verify packet path and rule ID |
| DNS query to organization-managed test domain | DNS resolver, proxy, EDR/DNS telemetry | Identify originating host, domain, and policy | Inspect DNS logs and enrichment |
| Access to a canary HTTPS endpoint | Proxy/WAF, flow logs, server access logs | Distinguish test transactions from unauthorized access | Match request ID, test account, and logs |
| Unscheduled admin API call from test service account | API audit, IAM, SIEM | Detect schedule/privilege anomaly, trace source and auth | Verify token identity and audit trail |
| Firewall rule change **in lab** via approved workflow | Config audit, controller, change management | Alert on changes lacking valid tickets | Diff before–after configs, tickets, and alerts |

In red teaming, this matrix may stay hidden from parts of the blue team to test organic response. In purple teaming, it usually serves as a **shared input** for tuning telemetry and retesting. In pentesting, it can complement config findings without replacing vulnerability validation.

### 8.2. Defining Repeatable Test Cases

A strong test case includes:

- **ID and objective:** e.g., `PT-SEG-004`: detect test flows from VPN USER to DATA zone.
- **Preconditions:** test accounts, network paths, policy version, and approved environment.
- **Trigger behavior:** minimal, repeatable, safe simulation action.
- **Required signals:** log sources, key fields, timestamps, correlation IDs, storage locations.
- **Acceptance outcome:** alert fires, entity labeled accurately, triage and action follow runbook.
- **Failure conditions:** missing logs, dropped fields, wrong asset attribution, or latency exceeding thresholds.
- **Cleanup and retest:** how to reset to baseline and when to retest.

Never equate **event generated**, **event ingested**, **alert fired**, **triaged correctly**, and **response executed**. They are distinct stages; purple teams typically measure and refine each stage.

## 9. Measuring Outcomes Aligned to Objectives

### 9.1. Penetration Test

Useful metrics:

- **Confirmed findings count**, with impact ratings and full evidence.
- **Tested assets/surfaces** relative to authorized scope.
- **Remediation and retest pass rate:** percentage of findings fixed and confirmed fixed among retestable items.
- **Time to remediate** by risk severity and owner.

Avoid ranking testers solely by "CVEs found." A segmentation flaw exposing sensitive data can drive far higher security improvement than dozens of low-severity config issues. Conversely, a "0 findings" report must specify scope and methodology so it is not misread as absolute security.

### 9.2. Red Team

Focus on:

- **Objective attainment:** simulated objectives achieved, blocked, unattempted, or inconclusive.
- **Time to detect:** from marker event to qualifying detection per ROE definition.
- **Time to triage / time to contain:** time to classify, verify, and apply appropriate containment.
- **Detection/response gaps:** where signals dropped or coordination faltered.
- **Control effectiveness:** where along the chain actions were blocked, whether blocks worked cleanly or caused disruption.

For instance, **time to detect** can be calculated as:

\[
TTD = t_{\mathrm{detection}} - t_{\mathrm{emulation\ event}}
\]

This metric is meaningful only with synchronized clocks, clear definitions of "detection" (alert creation vs. human confirmation), and accurate linking to test events. Across multiple runs, report medians, distributions, and missed cases rather than hiding behind simple averages.

### 9.3. Purple Team

Focus on **verifiable improvement outcomes**:

| Metric | Suggested Measurement | Avoid |
|---|---|---|
| Telemetry coverage | Test cases with complete required logs and fields / eligible test cases | Treating any random log as sufficient analytical telemetry |
| Detection coverage | Test cases firing accurate alerts / test cases with defined alert criteria | Counting noisy or misattributed alerts as passes |
| Triage correctness | Cases accurately classified with right asset/context / inspected cases | Measuring rule firing while skipping investigation |
| Detection latency | Delay distribution from event to alert/triage per definition | Comparing metrics when clocks/collectors drift |
| Retest pass rate | Post-improvement use cases passing criteria / retested use cases | Marking "fixed" solely from ticket comments |
| Operational cost | Impact on false positives, log load, analyst time, service stability | Boosting alert counts at all costs |

A detection rule catching 100% of test cases yet flooding thousands of false positives daily degrades defense. Evaluate **sensitivity, precision, noise, and operational sustainability** together.

## 10. Choosing an Approach by Maturity and Purpose

| Situation | Priority | Rationale |
|---|---|---|
| Firewall/VPN just upgraded; need to spot config and privilege flaws | Tightly scoped **Penetration test** | Verifies technical issues and impact before/after fixes |
| Need to know if SOC detects anomalous identity/network behavior | **Purple team** | Supports repeatable tests, checks log pipelines, detections, and runbooks |
| Leadership wants to evaluate readiness against a specific threat targeting sensitive data | Threat-scenario **Red team** | Validates tech–people–process chains and live response |
| Organization lacks stable inventory or logging | **Foundational hygiene + targeted pentest first** | Missing scope and telemetry make red team outputs hard to interpret and riskier |
| Multiple pentests confirmed flaws yet detection remains weak | **Purple team**, then red team when ready | Turns findings into verifiable signals and responses |
| Seeking comprehensive long-term evaluation | **Phased combination** | Pentest finds weaknesses, purple strengthens defenses, red tests holistic resilience |

A practical rollout sequence is: **inventory/threat model → pentest critical surfaces → remediate → purple team validates telemetry → goal-driven red team → debrief → improve → retest**. This is a reference model, not a rigid order. Organizations with mature SOCs may run continuous purple teaming and periodic red teaming, while running pentests upon major system changes.

**Do not treat the three labels as a strict hierarchy.** Each method carries its own assumptions, budgets, success criteria, and limits. Choose based on **the decision needed after testing**, not the trendiness of the term.

## 11. Coordinating Red, Blue, and White Cell

| Role | Responsibilities | Evidence to Retain |
|---|---|---|
| **Red / simulator** | Executes authorized actions; logs timestamps, test IDs, outcomes, state changes | Test ledger, sources/targets, sample data, simulation fidelity |
| **Blue / SOC/IR/operations** | Collects logs, detects, triages, investigates, responds, records decisions | Alert IDs, cases, queries, incident timelines, and actions |
| **Purple facilitator** | Bridges both teams, explains gaps, leads retests, measures before–after | Detection gap matrix, retest results |
| **White cell / control team** | Enforces ROE, monitors risk, handles exceptions, holds stop authority | Approvals, scope, changes, emergency stops, notifications |
| **Service/asset owner** | Confirms business value, test windows, and acceptable impact thresholds | Dependency maps, ownership, acceptance sign-offs |

In practice, one person may wear multiple hats, yet **approval and stop authority** must remain unambiguous. Whenever a red team limits scenario disclosure to the SOC, the white cell still needs coordination channels to prevent real defensive actions from disrupting operations or colliding with real incidents.

### 11.1. Timelines Must Be Synchronized

Sample correlation table:

| Illustrative Time | Red Log | Blue Log | Notes |
|---|---|---|---|
| 09:00 | Starts VPN test case with test account | IdP receives login event | Event recorded |
| 09:03 | Attempts TCP connection to disallowed endpoint | Firewall denies; flow log shows policy ID | Segmentation control working |
| 09:05 | Sends request to HTTPS canary | WAF/proxy receives request | L7 telemetry present |
| 09:10 | Concludes approved sequence | SOC has events yet no case opened | Correlation or priority-threshold gap |
| 10:20 | Re-runs check after purple tuning | SOC claims case with asset context | Improvement evidenced; monitor noise |

All timestamps in the table are **simulated**. Official reports must include timezone-aware timestamps, explain clock skew, and trace evidence back to sources. When logs arrive delayed, separate **event time**, **SIEM ingest time**, and **analyst recognition time**.

## 12. Common Misconceptions

1. **"Red team is just a harder pentest."** Pentests prioritize validating scoped weaknesses; red teams prioritize adversary goals and defensive chains, sometimes using simple techniques to test response.
2. **"Purple team is a third attack team."** Purple is typically a collaborative model between simulators and defenders; its core output is improved telemetry, detections, and playbooks.
3. **"Red teams must be secret from everyone."** Operations still require owners, white cells, ROEs, safety controls, and stop authority.
4. **"A red team failing its objective means every control is solid."** Outcomes cover only the chosen scenario, timeframe, data, and constraints; severe untested gaps may remain.
5. **"A pentest finding no exploits means zero risk."** Conditions may not have aligned, time may have been short, scope narrow, or another control blocked the probe.
6. **"An alert firing equals successful detection."** Un-ingested events, ignored alerts, or misattributed assets fail to demonstrate operational detection/response capability.
7. **"More alerts are always better."** High-FP rules overwhelm the SOC; measure precision, operational cost, and triage quality.
8. **"Purple teams must run dangerous live behaviors for realism."** Benign simulations and controlled fixtures often suffice to verify telemetry; document fidelity explicitly.
9. **"Finding one critical CVE evaluates the whole SOC."** CVEs impact vulnerability management; SOC capability spans logs, correlation, playbooks, coordination, and containment.
10. **"Testing the perimeter firewall is enough."** VPNs, east–west paths, guest Wi-Fi, DNS, management networks, and cloud create alternative paths; scope via threat models.

## 13. Output Templates per Engagement Type

### 13.1. Penetration Test Finding

~~~text
Finding ID: PT-NET-014
Title: Overly broad firewall exception between VPN-USER and DATA
Scope: Firewall F-01, rule P-120, authorized test subnets and hosts
Description: Connection from non-allowlisted test host passed policy
Evidence: timestamps, source/destination, rule hit, logs, and test ID
Conditions & impact: access privileges exceed baseline
Limitations: did not evaluate real data or out-of-scope subnets
Recommendation: narrow rule, confirm owner and expiry
Remediation owner: Network Security
Retest: pending / pass / fail, with supporting evidence
~~~

### 13.2. Red Team Objective Report

~~~text
Scenario ID: RT-NET-006
Objective: verify segmentation and detection on VPN -> DATA path
Initial assumption: test VPN rights granted by white cell
Scope: accounts, hosts, IPs, and time window per ROE
TTP/method: approved benign behavior sequence
Timeline: simulated actions, log traces, SOC events, and response
Objective: blocked / achieved in simulation / not attempted
Control findings: policy enforcement, detection, triage, response
Limitations: which steps were simulated; which data excluded
Recommendations: policy, monitoring, and playbook improvements
Revalidation owner & deadline: [...]
~~~

### 13.3. Purple Team Detection Report

~~~text
Test case: PUR-NET-022
Behavior: test VPN source connects to disallowed zone
Expected telemetry: VPN log + firewall deny + asset context
Expected detection: SOC case with accurate user/host/zone/policy
Before: event present yet lacked asset mapping; no alert
Change: added enrichment and reviewed correlation rule
After: accurate alert; analyst verified within approved SLA
Side effects: checked false positives and pipeline performance
Regression schedule: after related firewall/VPN/SIEM changes
Evidence: test ID, log query, rule version, case ID
~~~

All three templates require **data protection, restricted distribution, asset-owner sign-off, and follow-up owners**. Testing evidence must never include real passwords, active tokens, or out-of-scope customer data.

## 14. Self-Check Questions and Mini Exercise

### 14.1. Questions

1. What is the core difference between the objective of a penetration test and a red team?
2. Why can a red team use an **assumed breach** and still validate defensive value?
3. A firewall blocks an unauthorized connection yet the SOC generates no alert. How do pentest, red team, and purple team interpret this outcome?
4. When is **purple teaming** a better fit than a long, covert engagement?
5. Why can a "no alerts" outcome never prove the red team bypassed every defensive layer?
6. What limits must an ROE state when simulating traffic across VPNs, firewalls, and cloud gateways?
7. Name at least three meaningful purple-team metrics and how to avoid misreporting results.
8. What should an organization lacking asset inventory and missing many firewall logs prepare before running a large-scale red team?

### 14.2. Mini Exercise

Suppose you oversee an environment with VLAN USER, VLAN APP, and VLAN DATA; employee-only VPN; IDS/IPS inspecting USER-to-APP traffic; and centralized SIEM logging. Create:

1. **Two pentest test cases** verifying ACL/firewall rules and device management permissions.
2. **One red team objective** tied to a business asset and a safe simulation scenario.
3. **One purple team iteration** specifying trigger event, expected log sources, alert criteria, and retest conditions.
4. **One concise ROE** defining test hosts, accounts, schedule, off-limits systems, synthetic data, and stop plan.

Guiding answer key: pentest checks USER cannot reach DATA on non-policy ports and management interfaces are unreachable from USER; red team verifies whether the SOC detects a test VPN account performing out-of-segment access sequences; purple team simulates blocked connection → verifies firewall log ingestion → opens case with source/dest/zone → tunes if missing → re-runs; ROE restricts to test hosts/ports, uses test accounts and mock data only, includes white cell and emergency stop command.

**Takeaway:** **Penetration testing** validates *specific weaknesses*; **red teaming** evaluates *protection, detection, and response against a simulated adversary goal*; **purple teaming** *turns simulated behaviors into verified defensive improvements*. These three approaches complement one another; real value lies in clear scope, controlled testing, traceable evidence, and retested changes.
