# Rules of Engagement for Attack Simulation

## 1. Overview: Why Does a Red Team Need Rules of Engagement?

A testing team may be tasked with simulating adversary behavior to check whether an internal network is truly protected by segmentation, firewalls, VPNs, IDS/IPS, DNS security, authentication layers, and monitoring. However, having the **technical capability** does not mean having **permission to execute**. Even actions such as port scanning, logging into a test account, or sending simulated traffic can disrupt services, trigger real alerts, expose sensitive information, or cross ownership boundaries.

**Rules of Engagement (RoE)** are the set of rules agreed upon by authorized parties **prior to testing**, defining the purpose, scope, permitted and prohibited actions, technical and temporal limits, responsibilities, communication channels, stop conditions, incident handling procedures, and data protection obligations. An RoE is an **operational and authorization boundary**, not merely a form to sign.

Within the **Red Teaming and Network Attack Simulation** chapter of the **SECURITY_NETWORK_SECURITY** module, an RoE helps organizations evaluate multi-layered defensive capabilities without turning an exercise into an unacceptable risk. This is especially critical when tests touch network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, and cloud infrastructure.

After this lesson, you will be able to:

- Explain how an RoE differs from test objectives, scope, technical test plans, and final reports.
- Identify authorized approvers as well as **in-scope and out-of-scope** assets, zones, accounts, and attack channels.
- Classify permitted, conditional, and prohibited activities.
- Establish safety limits: load levels, testing hours, account privileges, data handling, impact controls, and stop points.
- Design communication, escalation, deconfliction, logging, and emergency procedures.
- Define success criteria based on observed security controls and detection/response capability.
- Draft a reviewable RoE template applicable to a controlled exercise.

> **Fundamental rule:** Without **explicit, specific, and valid authorization** for an activity, never assume that activity is permitted. Whenever out-of-scope assets, unexpected real data, or new risks appear, halt the relevant portion and request a decision from the proper authority.

## 2. Distinguishing RoE, Scope, Test Plan, and Authorization

| Concept | Question Answered | Typical Output |
|---|---|---|
| **Authorization** | Who has authority to permit the activity and how far does that authority extend? | Signed/approved document with scope, duration, accountable parties |
| **Scope** | Which systems, users, IPs/FQDNs/tenants, services, and timeframes belong to the test? | In-scope/out-of-scope lists and conditions |
| **Rules of Engagement** | Which actions are permitted/prohibited; what limits and procedures apply when events arise? | Binding rules, stop conditions, escalation, data rules, responsibilities |
| **Test Plan/Runbook** | How is the approved technical testing sequence executed? | Scenarios, tools, verification steps, evidence, and rollback |
| **Threat model / scenario** | Which adversary behaviors should be simulated and why? | Assumptions, objectives, and high-level action chains |
| **Report/lessons learned** | How did defenses detect/respond and what needs improvement? | Findings, timeline, confidence levels, recommendations, and action items |

**An RoE does not replace asset ownership or legal authority.** An administrator may be able to operate a device technically, yet lack authority to include customer data, vendor systems, or partner networks in an exercise. Multi-party boundaries must be checked before starting.

### 2.1. Red Team, Penetration Test, and Purple Team

- **Penetration test:** typically focuses on verifying weaknesses within a defined technical scope and demonstrating potential impact; the RoE limits testing methods and authorized exploitation.
- **Red team:** simulates adversary goals/behaviors via scenarios to evaluate coordination across multiple defensive layers, detection, and response; the RoE governs multi-step, multi-team operations that may span longer periods.
- **Purple team:** red and blue teams share evidence jointly to tune detections/controls; the RoE must still specify sharing channels, what is disclosed upfront, and stop conditions.
- **Breach and attack simulation (BAS):** automated simulation of standardized techniques or impacts; automation does not exempt teams from rate limits, authorization, data rules, stop mechanisms, and accountability.

Depending on objectives, the blue team may be informed of the entire test, given only the time window, or tested under a blind mechanism where a white cell holds intervention authority. **Never withhold information from personnel responsible for safety and emergency stops** merely to increase realism.

## 3. RoE Design Principles

### 3.1. Six Principles

1. **Specific authorization:** document the approver, permitted organization/assets, purpose, start/end times, and constraints. Vague verbal consent should never serve as sufficient authorization for risky activities.
2. **Verifiable scope:** identify assets using stable identifiers; IPs/FQDNs are only partial since NAT, cloud autoscaling, load balancers, and DNS can change over time.
3. **Impact minimization:** use sample data, test accounts, non-destructive techniques, and safe alternatives whenever possible; test intensity must not exceed necessity.
4. **Clear accountability:** every action group has a defined owner, observer, coordination contact, and stop authority.
5. **Observable and reproducible:** record UTC timestamps, test sources, actions, outcomes, evidence, alerts, and changes; protect artifacts as sensitive security data.
6. **Controlled halting and change:** when drifting from scope, encountering incidents, seeing unexpected data, or facing unclear authority, never unilaterally expand the scenario.

### 3.2. Why "Authorized to Test System X" Is Still Insufficient

A single server may host multiple applications or store data managed by another business unit; a cloud account contains shared services; a reverse proxy on one IP may serve multiple virtual hosts. If a document states only "authorized to test network range A" without specifying **exceptions, data rules, interaction methods, and acceptable impact**, testers may inadvertently cross an unauthorized boundary.

Scope must be described across multiple dimensions: *asset identity + network path + application/service + account/role + technique + timeframe + impact level*. Whenever any dimension is uncertain, verify first rather than guessing.

## 4. Defining Scope and Ownership

An RoE must list both **in-scope** and **out-of-scope** items; listing only in-scope items leaves dangerous ambiguity.

| Attribute | What to Record | Risk If Omitted |
|---|---|---|
| Assets | Asset ID, CMDB, hostname, cloud resource ID, IP/CIDR | IP reassigned or changes to a different asset |
| Location | Data center, VPC/VNet, VLAN/VRF, Wi-Fi SSID, site, VPN zone | Results from one zone extrapolated to the entire network |
| Environment | Lab, staging, production, and shared components | Real data or production workloads impacted |
| Applications | Permitted FQDNs, services, ports/protocols, API routes | Another unit's vhost or backend gets touched |
| Identities | Test users, service accounts, roles, test devices | Real accounts used with excessive privileges |
| Data | Synthetic/production, sensitivity class, view/copy permissions | Unintended collection of PII/credentials |
| Third parties | CDNs, MSSPs, SaaS, cloud, partners, carriers | Assets outside approval authority |
| Timeframe | UTC windows, test slots, blackouts, extensions | Hits peak operational periods or runs outside authorization |
| Methods | Observation, control simulation, conditional techniques | Team members infer unauthorized levels of intrusion |

**Example:** `192.0.2.10` is a documentation address in the TEST-NET range; it is used in the template below as an illustrative placeholder, **not a real authorized target**.

### 4.1. Dynamic Assets and Shifting Scope

- **DNS/CDN:** an FQDN may return multiple IPs, including third-party infrastructure; never automatically treat every resolved IP as in-scope.
- **Cloud:** instances, pods, and public IPs can be replaced; bind scope to resource IDs/accounts/regions, tags, and inventory versions.
- **Kubernetes/service mesh:** a service may route to different pods at different times; RBAC and tenant boundaries must be evaluated.
- **VPN/NAT:** one internal IP may represent multiple users/sessions; avoid using IP alone to identify a user.
- **Wireless networks:** permission to test an organizational SSID does not authorize interacting with guest devices or neighboring access points.
- **Shared services:** IdPs, DNS resolvers, VPN concentrators, CI/CD, databases, and monitoring may serve multiple units; restrict actions with shared blast radius.

An RoE should include a **versioned scope snapshot** and an update workflow when new dynamic assets are discovered. Out-of-scope findings may only be noted at the permitted observation level; do not probe deeper on your own.

### 4.2. Third Parties and Cloud Services

Consent from an application owner does not necessarily authorize testing underlying cloud/CDN/SaaS infrastructure. Review contracts, provider testing rules, and current policy conditions. If sufficient authority over the infrastructure layer is lacking, switch to **configuration review** or **simulation using organization-controlled assets** rather than extending testing into provider systems.

## 5. Defining Permitted, Conditional, and Prohibited Actions

A transparent classification table prevents participants from making ad-hoc judgment calls on high-consequence actions. **The entries below are illustrative guidelines**; actual permissions are governed by the signed RoE.

| Activity | Suggested Classification | Conditions / Objectives |
|---|---|---|
| Asset inventory and analyzing existing logs | Permitted within scope | Do not exceed viewing rights and retention/data limits |
| Connectivity/service checks from authorized test host | Permitted with limits | Specific ports/hosts, rate, time window, and SOC notification |
| Segmentation/firewall checks using sample traffic | Permitted with limits | Non-disruptive traffic, fixed source/destination, test ID |
| Access chain simulation using test accounts | Conditional | Least privilege, isolated from real data, reset/rollback mechanism |
| Awareness phishing workflow with approved content | Conditional (separate) | HR/legal approval, recipient list, never harvest real passwords |
| Accessing real production data | Prohibited by default | Considered only under separate workflow, explicit purpose, and safeguards |
| Privilege escalation/lateral movement simulation | Conditional (separate) | Clear targets/paths, test accounts, impact bounds, and kill switch |
| Maintaining foothold/persistence on live systems | Prohibited by default | If required by objectives, needs supplemental authorization and cleanup/monitoring |
| Transmitting data to simulate exfiltration | Synthetic/approved marker data only | Organization-controlled destination, bounded volume/data type |
| Reading, exporting, or transferring real customer data | Prohibited by default | Never infer permission simply because a test account can view data |
| DDoS, resource exhaustion, causing service outage | Prohibited in standard RoE | Requires dedicated load/resilience testing workflow and controlled environment |
| Modifying/deleting data, disabling backups, or bypassing security controls | Prohibited by default | Never execute without separate authority and plan |
| Interfering with third-party or out-of-scope devices | Prohibited | Stop and notify owner upon encountering boundary |
| Harvesting real user credentials/secrets | Prohibited by default | Use mock/honey credentials only when explicitly approved |
| Disrupting monitoring, deleting logs, evading safety coordination | Prohibited | Test detections via approved signals; never destroy audit trails |

**Important:** "Conditional" **does not automatically become permitted**. Unless the approval document explicitly records the conditions and approver, testers must treat the action as unauthorized.

### 5.1. Distinguishing Simulation from Real Impact

An RoE may require proving that a firewall blocks an access path, an IDS detects a behavior pattern, or DLP alerts on an anomalous data flow. There is no need to push real files externally or bypass every control to obtain metrics. Prefer:

- **Test accounts:** scoped with just enough privilege to reproduce a step, avoiding unnecessary production privileges.
- **Synthetic data:** canary files containing marked fake content; never attach real personal names or identifiers.
- **Controlled destinations:** internal sink endpoints or authorized test infrastructure collecting metrics rather than sensitive data.
- **Simulated impact:** evaluating logs, alerts, approval workflows, and response capability without performing destructive actions.
- **Load limits:** capping requests, bandwidth, bytes, sessions, test duration, and resource usage.

The goal of red teaming is to evaluate **defensive/response capability**, not to collect as much real data as possible.

## 6. Rules of Engagement Across Testing Phases

| Phase | Required Constraints | Expected Evidence |
|---|---|---|
| Preparation | Scope, authorization, inventory, threat model, contact channels | Approved RoE, test ID, emergency contacts |
| Discovery/Reconnaissance | Use approved test assets/sources; bounded rates and protocols | Source/destination, UTC, logs/captures, out-of-scope observations |
| Authentication & authorization checks | Test accounts, RBAC, proper MFA flows, no brute force | Auth decisions, logs, policy mapping |
| Simulated network movement | Only approved zones/paths; do not pivot into shared services | Firewall/segmentation logs and outcomes |
| Simulated objective execution | Canary data, markers, no changes to real data | Alert/DLP/EDR/IDS responses, metrics |
| Blue team response | Safety observer holds stop authority, tracks escalation | Detection, triage, containment timeline |
| Cleanup and recovery | Remove test accounts/files/agents, revoke tokens, verify services | Cleanup checklist, config diff, owner confirmation |
| Reporting and review | Redact sensitive data, risk assessment, and action owners | Report, evidence, test coverage, lessons learned |

A multi-phase scenario requires **checkpoints** between risk phases. Authorization to perform reconnaissance does not automatically authorize persistence or data-impacting actions.

## 7. Designing Load Limits and Operational Safety

Testing network appliances and security services carries different risks than standard application servers. Firewalls, VPNs, and IDS/IPS devices can hit session table, CPU, memory, or protocol-parser limits; legacy routers/switches and OT/IoT systems may react unpredictably to probes.

### 7.1. Measurable Limits to Specify

- **Time:** UTC start/end dates and times, blackout windows, per-phase duration, and extension rules.
- **Rate:** requests/second, packets/second, concurrent connections, retries, and simultaneous hosts.
- **System load:** CPU, memory, connection exhaustion, latency, and error-rate thresholds that trigger a stop.
- **Network traffic:** bandwidth, packet loss, queue/drop counters, and total byte caps.
- **Accounts/sessions:** test identities, allowed failed login attempts, automatic account lockouts.
- **Data:** canary file types/sizes, receiving endpoints, deletion capability, retention duration.
- **Configuration changes:** if permitted, require snapshots, change owner, before/after checks, and rollback.
- **Monitoring:** live tracking dashboards, on-call contacts, and SOC workflows to distinguish tests from real incidents.

An RoE should populate **numeric values approved by the system owner**, rather than copying a hardcoded "safe for all networks" threshold. For instance, 5 concurrent connections might suit one appliance yet overwhelm an older device; limits must reflect lab/baseline data and device capacity.

### 7.2. Stop Conditions

Immediately halt the relevant activity if:

1. Impact exceeds approved thresholds or shows signs of disrupting real services.
2. Actual scope diverges from planned scope: hitting another party's system/tenant, new resources, or unexpected data.
3. A tool produces unintended actions, reads/writes real data beyond scope, or gains excessive admin rights.
4. Signs of a real security incident coincide with testing and cannot be distinguished from the exercise.
5. The blue team, incident commander, owner, or authorized white cell issues a stop order.
6. Communication is lost with safety contacts during a phase requiring live supervision.
7. Log/evidence integrity is lost, severe clock drift occurs, or ongoing impact cannot be verified.

Depending on severity, **a stop may apply to a single action, a phase, or the entire exercise**. Specify **who decides to stop and who executes it**, how cessation is confirmed, how isolation/cleanup is done, and criteria to resume. Never "try one more time" once a stop condition triggers.

## 8. Roles, Responsibilities, and Decision Authority

| Role | Responsibilities |
|---|---|
| Executive sponsor / accountable owner | Approves objectives and overall risk; ensures resources and asset authority |
| Asset/service owner | Confirms ownership, scope, impact limits, and recovery criteria |
| Test lead (red team lead) | Accountable for methodology, action oversight, logs, and RoE compliance |
| White cell / exercise control | Coordinates between testing and operations, resolves conflicts, orders pause/stop per authority |
| Blue team / SOC | Monitors, detects, and handles alerts per agreed scenario; has emergency stop channel |
| Incident commander / on-call | Coordinates response when real incidents or operational impacts arise |
| Network/security operations | Monitors firewalls, VPNs, IDS/IPS, segmentation, routing, and rollback readiness |
| Privacy/legal/compliance | Confirms legal authority boundaries, personal data rules, and third-party handling |
| Evidence custodian | Manages logs, PCAPs, test data, retention, and chain of custody |
| Report reviewer / action owner | Reviews findings, proposes fixes, tracks retesting and follow-up |

In smaller projects, one person may hold multiple roles, but **decision authority must be documented explicitly**. Those executing tests should never self-approve expansion into an out-of-scope system.

### 8.1. Sample RACI

| Activity | Sponsor | Asset Owner | Test Lead | White Cell | SOC |
|---|---|---|---|---|---|
| Confirm objectives/scope | A | R | C | C | I |
| Approve impact limits | A | R | C | C | C |
| Execute steps within RoE | I | I | A/R | C | I/C per design |
| Request emergency stop | I | R | R | A per delegation | R |
| Coordinate real incident | I | C | C | C | R with incident commander |
| Verify cleanup/recovery | I | A | R | C | C |
| Approve final report | A | C | R | C | C |

*R = Responsible, A = Accountable, C = Consulted, I = Informed.* This matrix is illustrative. For emergency stops, explicitly grant **immediate stop authority** to multiple parties; never wait for a senior executive to reply while live impact occurs.

## 9. Communication, Deconfliction, and Escalation

**Deconfliction** is the mechanism for distinguishing authorized exercise activities from real incidents or malicious activity without undermining evaluation objectives. It is especially vital when the SOC could trigger blocks, endpoint isolation, or external reporting.

The RoE should document:

- Primary and backup channels: internal incident channel, emergency phone numbers, fallback when chat/VPN is down.
- Identity verification for stop/resume orders: recipients, authentication method, who can issue commands.
- Update cadence: before start, at phase transitions, upon anomalies, and at completion.
- **Test ID** and list of approved sources/destinations shared strictly on a need-to-know basis with restricted access.
- SOC alert handling: advance notice level, who can look up exercise IDs, and when alerts must still be treated as real incidents.
- When the blue team may learn technical details: upfront, after each phase, or post-exercise, depending on blind/purple design.
- Real-incident handoff to incident response: intake owner, UTC timestamp, logs to preserve, who decides pause/abort.

### 9.1. Communication Flow

~~~mermaid
flowchart TD
    A["Red team executes approved phase"] --> B{"Signs of anomaly or threshold breach?"}
    B -->|"No"| C["Log activity, update checkpoint"]
    C --> A
    B -->|"Yes"| D["Halt relevant action; maintain safe state"]
    D --> E["Contact white cell and incident/on-call"]
    E --> F{"Real incident or uncontrolled impact?"}
    F -->|"Yes"| G["Incident response; prioritize safety & evidence preservation"]
    F -->|"No, verified"| H["Review scope/risk & resume authority"]
    H --> I{"Approved to continue?"}
    I -->|"Yes"| C
    I -->|"No"| J["Cleanup and conclude test segment"]
    G --> J
~~~

No deconfliction mechanism permits ignoring real alerts. If activity outside the exercise is suspected, treat it as a real incident and consider halting the entire test to avoid contaminating evidence.

### 9.2. Sample Checkpoint Notification

~~~text
Test ID: RT-EX-002
Phase: Segmentation verification via synthetic traffic
Time (UTC): 2026-11-28T09:00:00Z
Source zone: redteam-lab
Destination scope: approved test VPC segment
Expected signal: firewall deny/allow log and IDS/IPS event
Impact observed: no anomalies detected
Next checkpoint: per approved schedule
Contact: test lead and white cell via verified internal channel
~~~

This notice illustrates structure only; never paste credentials, sensitive payloads, or production access instructions into unprotected chat channels.

## 10. Handling Sensitive Cases: Credentials, Data, and People

### 10.1. Credentials and Account Privileges

When an exercise requires authentication:

- Prefer **dedicated test accounts** with least privilege, time-bound credentials, and vault management.
- Never run password spraying, brute force, or use leaked employee passwords unless the RoE grants very specific approval; this is not a default requirement.
- Never copy real tokens, private keys, session cookies, or production passwords out of managed systems.
- If a real secret is accidentally exposed: halt the exposing step, do not use it, and notify the proper contact to assess revocation and preserve minimal evidence.
- Post-exercise: revoke test accounts/tokens, delete keys, close sessions, and verify no unexpected residual access remains.

### 10.2. Phishing and Social Engineering

Human-element testing must be treated as **a separate scope**. It requires approval from authorized departments, defined recipient lists, sending channels, timing, content, landing pages, a strict no-real-password-collection policy, handling for user reports, and safeguards for employee well-being, safety, and respect.

Never fabricate emergencies that induce panic or coerce recipients into transferring funds, disclosing sensitive data, or taking risky actions outside the exercise. Instead, measure **reporting rate**, SOC response time, and safety guidance quality rather than harvesting real credentials.

### 10.3. Simulating Data Exfiltration

To test DLP, firewall egress, or SOC response, use **canary data containing no real information** and organization-controlled test endpoints. The RoE must define:

- Size/total bytes, file types, identifier tags, receiving addresses, and time limits.
- Never use customer data, personal logs, or production secrets as "samples."
- Never exfiltrate to unauthorized external services; never hide data inside out-of-scope channels.
- How logs/DLP alerts are checked; stop thresholds; deadlines for deleting mock files and verifying cleanup.

In many cases, an identified marker with verified receipt at an internal sink is **sufficient** to prove movement detection controls; accessing real valuable content is unnecessary.

## 11. Controlling Tools, Infrastructure, and Automation

Attack simulation toolsets must be governed like software capable of causing operational impact:

1. **Inventory:** tool, version, hash, targets, execution host, privileges, enabled modules/plugins.
2. **Configuration review:** verify destinations, sources, rates, timeouts, retries, concurrency limits, and post-actions; never run default configs without understanding impact.
3. **Lab validation:** test the exact version in a representative environment, verifying stop conditions and telemetry.
4. **Change control:** changes to scripts or tool configs must be reviewed; operators do not add functions outside the RoE.
5. **Logs:** record timestamps, operator, action, safe parameters, output refs, errors, and cleanup; avoid storing secrets in terminal history.
6. **Kill switch:** maintain a mechanism to halt tools/jobs and revoke access/connections as needed; test the kill switch prior to risky phases.
7. **Infrastructure:** organization-controlled test machines with endpoint protection; never use unmanaged personal machines or third-party hosts as out-of-scope launch points.
8. **Recovery:** prepare rollback for test accounts, temporary rules, agents, files, and config changes; confirm with the owner.

Automated test commands need **dry-run** support, scope limits, and pre-execution condition checks. A job might retry or restart after failure; ensure retries neither exceed the authorized window nor cause cumulative load.

## 12. Protecting Evidence and Data Throughout the Exercise

Red team engagements generate sensitive logs detailing network topology, VPN routes, IDS/IPS policies, accounts, unpatched vulnerabilities, and SOC control gaps. Treat outputs as restricted security data under organizational policy.

### 12.1. Minimum Evidence

| Category | Data to Retain | Limitations |
|---|---|---|
| Authorization/RoE | Approved version, approvers, validity window, scope | Share strictly by role |
| Execution log | Test ID, phase, actor, source/destination, UTC, action, and outcome | Never log plaintext passwords/tokens |
| Network evidence | Firewall/IDS alerts, flow telemetry, scoped PCAPs | User data, packet loss, clock drift |
| Identity evidence | Auth decisions, roles, MFA logs for test accounts | Do not expose excess employee info or credentials |
| Change/rollback | Config diffs, versions, approvals, recovery results | Never put secrets in reports |
| Cleanup | Removed accounts/agents/files, owner confirmation | Do not claim cleanup without verification |
| Detection/response | Alert time, triage, containment, false positives | Requires clear timestamp definitions and clock skew tracking |

Preserve originals of critical artifacts, compute hashes once finalized, manage storage locations, access rights, and chain of custody where applicable; give redacted extracts separate identifiers. Standardize event time, ingest time, and collection time when measuring detection/response latency.

### 12.2. Retention and Information Protection

- Collect only what serves approved objectives and scope.
- Encrypt in transit and at rest; enforce case-based RBAC, MFA, and audit logging for downloads/views/transfers.
- Limit screenshots/documents showing real usernames, tokens, PII, or confidential network configs.
- Document retention periods, approvers, review dates, and legal hold handling when validly requested.
- Upon completion, purge working copies and unneeded stores per policy; never assume deleting one primary copy removes all backups/replicas.

**Evidence preservation does not conflict with data minimization**: you can retain filtered logs and marker tags to measure controls while keeping tightly restricted raw captures only when genuinely required for investigation.

## 13. Success Criteria Must Be Measurable

An RoE should define upfront **what counts as evidence** of defensive capability, rather than scoring based on "whether the red team compromised something" regardless of safety.

| Objective | Measurable Signal | Interpretation Limits |
|---|---|---|
| Segmentation | Unauthorized segments blocked by firewall/ACL; logs show rule ID | Must verify per source and IPv4/IPv6, not just one vantage point |
| IDS/IPS | Scenario-matching events appear with accurate context and severity | Alert generation alone does not prove analyst triage |
| DNS security | Test queries to sample domains classified/handled per policy | Caching/DoH/split DNS can affect visibility |
| VPN/ZTNA | Only test-group users/devices reach assigned zones | VPN login does not imply authorization for every service |
| Identity | MFA, RBAC, and policies decide properly on test accounts | No need to harvest real credentials |
| SOC response | Time from first signal to alert, ack, triage, containment | Must standardize timestamps and simulation realism |
| Resilience | Legitimate services remain within SLO throughout the exercise | Low-rate tests do not prove resilience under all conditions |
| Cleanup | Zero lingering test accounts, files, agents, temp rules, sessions | Must be verified via owner/configs/logs, not self-attestation alone |

Measure **detection, verification, decision-making, and coordination**. If the blue team misses a technique during a test, the RoE should enable capturing lessons and creating action items rather than forcing escalation until real impact occurs.

### 13.1. Metrics and Calculation Template

Use milestones defined in the RoE:

~~~text
T0 = Time test action begins per red team log
T1 = First event recorded by sensor
T2 = Alert appears in SIEM/SOC queue
T3 = Analyst acknowledges
T4 = Response decision/action recorded

Detection pipeline delay = T2 - T1
SOC acknowledgement delay = T3 - T2
Response decision delay = T4 - T3
~~~

If source/SIEM/chat clocks are skewed, do not report differences as exact measurements. From **no alert**, do not infer the system cannot observe the activity; check sensor coverage, logging policies, ingest lag, and permitted data scope.

## 14. RoE Change Approval Process

Never expand techniques or targets via an undocumented chat message. Follow a formal workflow:

~~~mermaid
flowchart TD
    A["Identify need to change scope/method"] --> B["Pause relevant segment"]
    B --> C["Document purpose, impact, & affected assets"]
    C --> D["Confirm ownership, third parties, & data rules"]
    D --> E["Asset owner + authorized approver review"]
    E --> F{"Explicit approval?"}
    F -->|"No"| G["Keep current RoE; do not execute"]
    F -->|"Yes"| H["Update version, time window, & limits"]
    H --> I["Notify white cell/SOC & safety contacts"]
    I --> J["Reconfirm stop conditions & resume"]
~~~

An RoE should track **version**, changelog, signatures/approvals, effective dates, and distribution list. Never retroactively edit a document after a test step runs and label it "approved."

When a scenario hits an ambiguous boundary (e.g., a proxy forwarding to a vendor SaaS), choose **minimal interaction**: record the minimum permitted observation, stop, and request a scope review. If defensive validation is needed without authority over the real target, substitute a controlled mock endpoint.

## 15. Reusable RoE Template

The template below is for **educational illustration** and does not constitute permission to test a live system. For real deployments, populate accurate details and obtain signatures from authorized personnel.

~~~markdown
# Rules of Engagement — RT-EX-002
## A. Information and Approvals
- Owning organization/unit:
- Sponsor and authorized approvers:
- Asset owner and white cell:
- Red team lead / SOC / incident commander:
- Version, approval date, effective date:
- Objectives and acceptable risk level:

## B. Scope
- In-scope assets (asset ID, FQDN, IP, tenant, region, zone):
- Out-of-scope assets/data/people/services:
- Test source (host ID, IP, accounts):
- Environment and shared dependencies:
- Third parties and related authorizations:
- UTC start/end, blackout windows:

## C. Activities and Boundaries
- Permitted: [describe each conditional activity group]
- Only with supplemental approval:
- Prohibited: [destructive actions, real data access, DoS, out-of-scope ...]
- Rate, concurrent connection, duration, and byte limits:
- Accounts/credentials used for the test:
- Canary data, receiving sink, data restrictions:
- Test tool versions, stop mechanisms, and rollback:

## D. Safety and Coordination
- SLOs/telemetry to monitor:
- Stop conditions and stop-order authority:
- White cell contact, on-call contact, backup channels:
- Level of disclosure to blue team:
- Deconfliction / escalation / incident handling:
- How cessation is verified and resume conditions:

## E. Evidence and Reporting
- Test ID, log format, UTC and time sync:
- Evidence to retain, classification, storage location:
- Hashing / handoff / viewing rights:
- Retention period and deletion conditions:
- Success criteria, detection/response measurement method:
- Final report template, delivery deadline, action owners:

## F. Cleanup and Exercise Closure
- Revoke test accounts/keys/tokens; remove temp files/agents/rules:
- Restore configs, compare config diffs and health:
- Verifier for cleanup and service stability:
- Lessons learned, action item review:
- Exercise closure approval:
~~~

### 15.1. Example Populating Limits for a Lab

~~~yaml
exercise_id: RT-EX-002
classification: internal-restricted
purpose: "Verify VPN segmentation and IDS/IPS detection capability"
environment: "controlled-lab"
scope:
  source_zone: "redteam-lab"
  destinations:
    - "test-application.example.test"
    - "192.0.2.10" # TEST-NET: illustrative address, not a real target
  excluded:
    - "production-databases"
    - "third-party-saas"
    - "employee-devices"
  time_window_utc: "2026-11-28T09:00:00Z/2026-11-28T10:00:00Z"
activities:
  allowed:
    - "Synthetic TCP connectivity check"
    - "Simulated traffic to controlled test endpoint"
    - "Observe corresponding IDS/IPS and firewall logs"
  prohibited:
    - "Denial of service or resource exhaustion"
    - "Reading or exfiltrating real data"
    - "Testing real passwords or exceeding scope"
safety:
  limits: "Populate per baseline and lab owner approval"
  stop_on: ["service-impact", "unexpected-scope", "unknown-real-incident"]
  authority: "white-cell-and-incident-commander"
data:
  only_synthetic: true
  evidence_storage: "approved-secure-repository"
  cleanup_required: true
approval:
  status: "NOT_APPROVED_EXAMPLE_ONLY"
~~~

The `approval.status` field is intentionally set to `NOT_APPROVED_EXAMPLE_ONLY`. Never change it to `APPROVED` on your own to run tests: authorized personnel must verify and approve the real scope, rate/load numbers, actions, and contacts.

## 16. Case Study: Simulating VPN Segmentation and IDS/IPS Verification

### 16.1. Objectives and Hypothetical Context

An organization operates an employee VPN, an isolated management segment, and an IDS/IPS inspecting flows to internal applications. The security team wants to know: from a non-admin VPN account, does policy block connections to the management zone? If test traffic crosses policy boundaries, does the SOC receive accurate signals?

The organization authorizes testing only in an **integrated lab** using mock systems and test accounts, forbidding access to production user data or exploitation of live services.

### 16.2. Condensed RoE

| Item | Illustrative Content |
|---|---|
| Assets | Lab app, lab firewall policy, test VPN profile, lab IDS/IPS sensor |
| Source | Managed test workstation, strictly within `redteam-lab` |
| Targets | Mock management service and lab app with owner confirmation |
| Permitted | Connectivity checks and synthetic traffic within approved volume |
| Prohibited | Brute force, resource-exhaustion attacks, persistence, real data exfil |
| Data | Canary markers, no real user credentials |
| Timeframe | Predefined UTC window, checkpoint per phase |
| Monitoring | SOC monitors policy logs, IDS/IPS alerts, and health dashboards |
| Stop | Firewall/IDS overload, abnormal app latency spike, traffic leaving scope |
| Cleanup | Revoke test VPN credentials, delete markers, verify no temporary rules remain |

### 16.3. Observation-Level Execution

1. Before testing, confirm SLO metrics, logging, sources/destinations, test account identities, and stop authority.
2. Generate **permitted** traffic to the lab app and **unauthorized** traffic to the mock management endpoint within approved limits.
3. Record UTC timestamps, test IDs, client outcomes, firewall allow/deny logs, and IDS/IPS events; never attempt to bypass rules using techniques outside the RoE.
4. SOC confirms detection of test events, checks rule IDs and escalation; if signs of a real incident appear, halt and transition to incident response.
5. Compare behavior against expected policy; if traffic was blocked without generating an alert, record the detection/observability gap separately.
6. Revoke test accounts/tokens, confirm zero temporary changes remain, report findings, and propose action items.

### 16.4. Results and Lessons Learned

Assume the firewall blocked the policy-violating flow and the IDS/IPS raised an alert, yet the SOC saw it only after a pipeline delay. Distinguish:

- **Prevention:** the unauthorized access path was blocked per rule.
- **Detection:** the sensor generated the event and forwarded it to the SIEM, subject to possible ingest delay.
- **Response:** the analyst acknowledged and triaged per playbook, potentially slowed by noise.
- **Exercise safety:** legitimate services experienced no disruption, no real data was accessed, and cleanup was verified.

These findings yield concrete action items such as adding correlation IDs, investigating pipeline latency, adjusting alert priorities, improving runbooks, or retesting after changes. **There is no need to break policies just to inflate red team "success."**

## 17. Handling Unexpected Incidents and Closing the Exercise

### 17.1. When Real Impact Occurs

Suppose synthetic traffic spikes CPU or session counts on a VPN gateway, causing timeouts for several users:

1. Halt the relevant test segment per the stop condition and verify tools are no longer running/retrying.
2. Notify the white cell, incident commander, and owner via the agreed channel, logging the UTC timestamp.
3. Prioritize impact mitigation and recovery: authorized operators execute rollback per playbook; the red team does not modify systems outside its authority.
4. Preserve minimal evidence (metrics, logs, config/version, test ID, timeline) without distributing sensitive data.
5. Conduct impact and root-cause analysis with relevant teams, deciding whether to cancel, reschedule, or revise the RoE; resuming requires renewed approval.
6. Record operational findings and action items, even if testing objectives remained incomplete.

Never treat an accidental disruption as "proof of attack success"; it is an operational safety event requiring standard incident handling.

### 17.2. Cleanup Checklist

- Test accounts, service principals, tokens, SSH keys/certs, and VPN sessions revoked/closed.
- Canary files, test markers, agents, cron/jobs, and test endpoints removed per scope.
- Temporary firewall/NAT/IDS/IPS rules, redirects, routes, and cloud permissions diffed against pre-test configs.
- Business systems and legitimate administrative paths meet baseline availability/latency.
- Logs/evidence stored in the proper repository under retention rules; redundant working copies handled per policy.
- Asset owner/SOC confirm state; any remaining items assigned owners and deadlines.
- Final report documents completed parts, halted parts, untested parts, evidence limitations, and closure sign-off.

## 18. Common Mistakes When Building an RoE

1. **Listing only IP ranges without verifying ownership:** dynamic IPs or NAT/CDN may lead to third-party assets.
2. **Treating light scans as not needing permission:** exploratory connections still generate load, crash legacy gear, or violate scope.
3. **Allowing "any technique necessary":** lacks activity boundaries, impact limits, data controls, and stop authority.
4. **Failing to define data exposure rules:** test accounts view production data with no handling procedures.
5. **No on-call observers or stop channel:** testing continues while the SOC handles a real incident.
6. **Ambiguous blind/deconfliction design:** SOC triggers unintended blocks or the red team muddies real evidence.
7. **Using shared private keys or credentials:** hard to revoke and impossible to attribute accountability.
8. **Not checking tool limits:** an automated probe retries or expands target ranges unexpectedly.
9. **Missing clock synchronization:** detection/response timings miscalculated across SIEM, firewalls, and test hosts.
10. **Failing to clean up test resources:** leaving behind tokens, agents, temporary policies, or marker files.
11. **Labeling "vulnerabilities" from inference alone:** must verify conditions, privileges, and observation points; exploitation is not mandatory.
12. **Editing the RoE post-execution to legitimize actions:** versions, effective times, and approvals must precede execution.
13. **Equating missing alerts with missing defenses:** traffic may have been blocked upstream or outside sensor visibility.
14. **Prioritizing success scores over safety:** pushing past limits to complete a "kill chain" defeats the purpose of controlled testing.

## 19. Preparation, Execution, and Closure Checklists

### Before Execution

- [ ] Written/documented approval clearly naming owners, approvers, scope, and duration.
- [ ] In-scope and out-of-scope listed by asset ID/FQDN/IP/tenant/zone and data class.
- [ ] Cloud/CDN/SaaS dependencies, real user networks, and shared systems checked.
- [ ] Permitted, conditional, and prohibited actions written explicitly.
- [ ] Load/rate/data limits, stop conditions, and rollback plan defined.
- [ ] Observers, backup contacts, white cell, SOC, and incident commander assigned.
- [ ] Test accounts, canary data, vault, and appropriate evidence repository prepared.
- [ ] Tools and configurations tested in lab; reliable stop mechanism verified.
- [ ] Success criteria, measurement methodology, and observation scope agreed upon.

### During the Exercise

- [ ] Every activity tagged with test ID, UTC timestamp, source/destination, tool version, and phase.
- [ ] Executed only within approved windows and thresholds; system health monitored continuously.
- [ ] Relevant segment halted immediately upon signs of impact, real data, or out-of-scope assets.
- [ ] No unilateral privilege expansion; RoE changes require approval and a new version.
- [ ] Exercise separated from real incidents via white cell and deconfliction rules.
- [ ] Trace logs kept at appropriate detail without capturing out-of-scope real credentials/payloads.

### At Completion

- [ ] Complete list of executed, skipped, and halted activities along with reasons.
- [ ] Firewall, IDS/IPS, DNS, IAM logs, and SOC timeline correlated accounting for clock uncertainty.
- [ ] Accounts, tokens, files, temporary routes/rules, and agents revoked; rollback verified.
- [ ] Asset owner confirms services and security controls returned to expected state.
- [ ] Evidence stored under proper classification, hashed/retained/access-controlled without broad distribution.
- [ ] Report documents actual impact, evidence limits, remediation items, owners, and due dates.
- [ ] Closure approval obtained and retest plan scheduled where needed.

## 20. Self-Assessment Questions

**1. A cloud administrator says "feel free to test this entire account." Is that a sufficient RoE?**

No. You must identify authorized decision-makers, in-scope assets and tenants, shared services, duration, testing methods, impact limits, data rules, and accountability. Technical admin privilege does not automatically grant authority to approve every testing action.

**2. When an endpoint's IP shifts to a third-party CDN range mid-exercise, can the red team continue targeting the FQDN?**

Not automatically. You must verify third-party terms and permissions, scope boundaries, and provider policy; if unclear, pause that portion and request review or switch to a mock endpoint.

**3. Why is a packets/second cap alone insufficient to protect services?**

Impact also depends on request content, concurrent connections, retries, session tables, CPU/memory, and device state. The RoE must enforce live monitoring and stop conditions tied to real baselines.

**4. Is real customer data needed to test DLP?**

Usually no. Use canary files with synthetic content, organization-controlled receiving destinations, and matching detection criteria; handling real data requires separate authority and procedures.

**5. If the SOC detects a real incident during the exercise, who decides whether to continue?**

Execute stop/pause per the RoE; the white cell and incident commander/authorized owner assess impact, handle the real incident, and authorize resumption only after proper validation. Never ignore incident response for exercise goals.

**6. Why is "phishing permitted" too vague?**

You must define recipient lists, channels, content, timing, types of data collected, exclusion lists, and handling when users report messages. Never interpret it as permission to harvest real passwords or inflict unnecessary psychological distress.

**7. How does an RoE differ from a test plan?**

An RoE defines authorization boundaries, conditions, and responsibilities; a test plan details the technical sequence inside those boundaries. A test plan cannot legitimize activities outside the RoE.

**8. The blue team sees zero alerts, yet the firewall blocks all policy-violating traffic. What is the conclusion?**

Prevention may have worked; detection must be evaluated separately based on sensor placement, logging, SIEM pipelines, and defined goals. Never equate missing alerts with total system failure.

**9. Why does cleanup require asset owner verification?**

Because the red team may not see all side effects: active tokens, temporary configs, sessions, agents, or service impacts. Asset owners must verify operational state and baselines before closing the test.

---

**Takeaway:** A strong RoE transforms an attack simulation goal into an **authorized activity with verifiable boundaries, controlled risk, reproducible evidence, and an emergency stop mechanism**. Red team success lies not in bypassing every boundary, but in helping the organization accurately understand and improve its defensive capability without causing new incidents.
