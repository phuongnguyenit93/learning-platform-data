# Evaluating Results and Proposing Improvements

## 1. Objectives of the Post-Lab Evaluation Step

Completing a network security lab is more than standing up firewalls, VPNs, IDS/IPS, or VLAN segmentation. A lab delivers value when learners can **prove controls achieve their intended objectives**, pinpoint gaps, explain residual risks, and produce an improvement plan that is **implementable, measurable, and retestable**.

For example, a user workstation reaching an HTTPS application is a positive signal, yet insufficient to conclude the network is well-segmented. You must also verify that workstation **cannot** connect directly to the database, guest Wi-Fi **cannot** enter the management network, and deny logs are collected for investigation. A configuration that looks right on an admin UI can diverge from actual enforced policy after NAT, routing, failover, or cloud changes.

This lesson belongs to the **Network Security Lab Project** chapter of the **SECURITY_NETWORK_SECURITY** module. Evaluation spans the module's capabilities: network segmentation, firewalls, VPN and connection authentication, IDS/IPS and monitoring, DNS, Wi-Fi, device administration, cloud/hybrid controls, traffic analysis, and threat modeling.

**After this lesson, learners can:**

1. Define evaluation objectives, acceptance criteria, and scope for a lab.
2. Collect evidence from tests, running configurations, logs, flows/PCAPs, and monitoring systems.
3. Distinguish **PASS**, **FAIL**, **INCONCLUSIVE**, **NOT_TESTED**, and partial-pass outcomes.
4. Compute metrics with transparent denominators without hiding failures or missing data.
5. Analyze root causes, score and prioritize risks instead of merely listing technical bugs.
6. Write improvement proposals with owner, action, dependencies, acceptance criteria, rollback, and retest.
7. Present a final lab report that peers can verify and reuse.

> **Critical distinction:** “Configured” is a deployment state; “tested” is a verification state; “accepted” is a decision grounded in results and risk. These three states are not synonymous.

## 2. Defining the Environment and Evaluation Limits

Before grading, explicitly state **what was tested and what was not**. Never extrapolate from a small lab topology to claim a production network is secure.

### 2.1. Reference Lab Topology

Assume the lab runs in an isolated environment using virtual appliances or hosts/devices learners are authorized to manage:

- **USER:** internal user workstations.
- **APP:** HTTPS application servers.
- **DATA:** database service restricted to approved backends.
- **MGMT:** management interfaces of switches, routers, and firewalls, accessed from a bastion.
- **GUEST:** guest Wi-Fi, barred from internal or management zones.
- **VPN:** remote users granted role/identity-based access.
- **CLOUD:** cloud workloads in an isolated zone protected by security groups/cloud firewalls.
- **SECURITY:** internal DNS resolver, IDS/IPS/NDR sensors, and test log collector/SIEM.

~~~mermaid
flowchart LR
    User["USER"] -->|"Approved HTTPS"| FW["Firewall / segmentation"]
    VPN["VPN + Identity"] --> FW
    Guest["GUEST Wi-Fi"] -.->|"Default deny"| MGMT["MGMT / network devices"]
    FW --> APP["APP / HTTPS"]
    APP -->|"Valid DB port"| DATA["DATA / Database"]
    User -.->|"Default deny"| DATA
    B["Bastion"] -->|"Authorized SSH/HTTPS"| MGMT
    APP -->|"Approved connections"| CLOUD["CLOUD workloads"]
    DNS["Internal DNS Resolver"] --- FW
    FW -->|"Flow / audit logs"| SIEM["Collector / SIEM"]
    IDS["IDS/IPS/NDR"] -->|"Telemetry"| SIEM
~~~

The diagram illustrates **security intent**, without assuming every packet traverses the same firewall. Actual flows may cross multiple controls: router ACLs, host firewalls, NAT, Wi-Fi client isolation, ZTNA policies, security groups, or container NetworkPolicies. Evaluation must record **actual enforcement points** and live paths rather than relying solely on diagram arrows.

### 2.2. Safety Boundaries and Limits

Test only **authorized** assets within agreed IP/domain ranges, accounts, windows, and techniques. Use synthetic data, test endpoints, read-only status checks, and bounded traffic. Never harvest real passwords, extract business data, or disrupt availability to “prove” a weakness.

Required fields in a *lab charter*:

| Field | Required Content |
| --- | --- |
| Lab ID, version | Exercise code, diagram revision, policy version, and run timestamp |
| Scope | Permitted hosts, zones, interfaces, cloud accounts/namespaces, accounts, and services |
| Out of scope | Production assets, third-party systems, real data, and unauthorized behaviors |
| Accountable roles | Lab owner, practitioner, reviewer, and emergency stop contact |
| Success criteria | Flows to allow/block, log quality, and baseline performance |
| Tools and limits | Probing tools, collectors, timeouts, traffic caps, and account rights |
| Stop conditions | Out-of-scope impact, visibility loss, wrong target, or infrastructure faults |
| Rollback | Config snapshots, console/OOB paths, and recovery procedure |

A configuration change pushed yet uncommitted or unsynced to standby nodes **does not count as deployed**.

## 3. Building Acceptance Criteria from the Threat Model

A solid evaluation report starts from **what needs protecting**, then selects metrics.

### 3.1. From Assets to Tests

| Asset / Objective | Risk Scenario | Expected Control | Acceptance Evidence |
| --- | --- | --- | --- |
| DATA | User/guest accesses database without authorization | Firewall/host/cloud default deny | Negative test from unauthorized source, rule/flow evidence |
| APP | Legitimate users cannot use the application | Allow exact port, DNS, VPN/identity, TLS | End-to-end positive test to application |
| MGMT | Unauthorized person connects to admin services | Management isolation, bastion, AAA, ACL | Tests from allowed and disallowed sources |
| VPN | Unauthorized account or non-compliant device enters app | Auth, MFA/posture per design, authorization | IdP/VPN logs and valid/invalid access tests |
| DNS | Clients use unmanaged resolution paths | Resolver policy and egress control | Tests of approved resolver and out-of-policy paths |
| IDS/IPS | Authorized test behavior goes unrecorded | Sensor coverage, event pipeline, correlation rules | Event time, ingest time, alert/case logs, test proof |
| GUEST Wi-Fi | Guests reach internal networks | Guest isolation, ACLs, policy routing | Negative test from authorized guest device |
| CLOUD | Workloads outside allowed group reach sensitive service | Security groups/cloud firewall/network policy | Tests from allowed and denied workloads |

To tie back to the threat model, trace **asset → trust boundary → risk scenario → control → test → evidence → conclusion**. Harmful exploit simulations are unnecessary; a controlled TCP probe plus enforcement deny logs suffices for many segmentation tests.

### 3.2. Three Criteria Evaluated Together

1. **Functionality:** do legitimate connections and services work properly?
2. **Security effectiveness:** are invalid paths genuinely blocked and privileges minimal?
3. **Observability & response:** are signals sufficient to detect, explain, and act on deviations?

Measuring functionality without security effectiveness can reward an `allow any any` config. Counting blocked packets without testing valid transactions can mistake an overly restrictive broken firewall for success. Checking alerts without verifying log quality and triage workflows fails to prove response readiness.

## 4. Collecting and Preserving Evidence

### 4.1. Appropriate Data Sources

| Source | Can Prove | Cannot Prove Alone |
| --- | --- | --- |
| **Running config / runtime policy** | Rules and interfaces currently active on a specific device | Whether traffic uses that path or apps work |
| **Firewall rule hit / flow log** | Action, source/destination, zone, rule ID, timestamp at PEP | System-wide impact if paths remain unverified |
| **Lab packet capture** | Packets, handshakes, replies, partial path | Policies across every network device |
| **Synthetic application probe** | Whether a test user transaction succeeded | Whether unauthorized sources are properly blocked |
| **VPN / IdP / AAA logs** | Auth, authorization, sessions, and admin events | All app traffic post-authentication |
| **DNS logs** | Queries/responses reaching observed resolver | Out-of-resolver DNS paths or downstream reachability |
| **IDS/IPS/NDR and SIEM** | Sensor saw and shipped events; alerts/cases generated | Whether passive sensors blocked anything |
| **Cloud audit / policy readback** | Changes and states of security groups/network policies | Multi-cloud traffic without checking specific paths |
| **Tickets / change / risk records** | Requests and approvers | Whether changes took effect on live devices |

Always distinguish **event time**, **collector receive time**, and **analyst observation time**. Sync clocks or note timezones and estimated skew. When log sources drop data, mark **unobservable**; never write “zero events” when visibility was missing.

### 4.2. Traceability of a Test

~~~mermaid
flowchart TD
    OBJ["Requirement / threat scenario"] --> T["Test case with ID"]
    T --> P["Source and test conditions"]
    P --> O["Observed outcome"]
    O --> E["Evidence ID + time + policy version"]
    E --> C["PASS / FAIL / INCONCLUSIVE"]
    C --> R["Finding / improvement"]
    R --> RT["Retest and close finding"]
~~~

Sample test record:

~~~yaml
lab_id: NETSEC-LAB-014
test_id: N02
objective: "Guest cannot reach management service"
owner: network-security-lab
scope:
  source_zone: GUEST
  source_host: "192.0.2.21"
  destination_zone: MGMT
  destination_host: "198.51.100.10"
  protocol: tcp
  destination_port: 22
expected: deny_new_connection
observed: tcp_handshake_completed
result: FAIL
time_utc: "2026-11-28T03:15:00Z"
policy_version: "lab-policy-v1"
evidence_ids:
  - "FLOW-N02-001"
  - "HOST-N02-001"
notes: "Checked TCP connect only; did not attempt login or privilege escalation"
~~~

This is a **synthetic sample record**, not output from a real system. `192.0.2.0/24` and `198.51.100.0/24` are documentation ranges; replace them with authorized lab network details when running practically.

### 4.3. Evidence Quality and Integrity

Each evidence ID should link to source, timestamp, environment, permissions, filters, config version, and collector. Never include tokens, secrets, private keys, or personal data inside reports. When retaining sensitive PCAPs/logs, restrict access and set retention limits per policy.

Standalone GUI screenshots lack context: rules might be uncommitted, screens may show candidate configs, or dashboards may cache stale data. Pair them with **running-state readbacks** and traffic evidence.

## 5. Rules for Concluding Test Outcomes

### 5.1. Confidence-Based Classification

| Status | Definition | Example |
| --- | --- | --- |
| **PASS** | Matches expectation with sufficient evidence per acceptance criteria | Wrong source blocked by exact rule; flow log shows deny |
| **FAIL** | Reliable evidence contradicts expectations | Guest completes TCP handshake to an admin port that must be blocked |
| **PARTIAL** | Only part of criteria passed; list sub-criteria explicitly | SSH source-restricted properly yet login auditing is missing |
| **INCONCLUSIVE** | Attempted yet evidence is missing or conditions invalid; cannot conclude | No alert seen because collector stopped; unknown if sensor saw packets |
| **NOT_TESTED** | Observable test not yet executed | Failover backup path post-HA failover not yet tested |

Never flip **INCONCLUSIVE** to PASS just because nothing obviously broke. Missing IDS/IPS alerts can stem from sensor blind spots, mismatched signatures, pipeline lag, or faulty test generation; inspect each hop before concluding.

**PARTIAL** requires verdicts **per sub-criterion**. If a mandatory security requirement fails, the overall verdict must state **unacceptable for sign-off**, rather than averaging it away with minor passing checks.

### 5.2. Validity of Negative Tests

A client seeing “timeout” or “connection refused” **is not automatically a PASS**:

- **Timeout:** could be firewall drop, bad route, powered-off host, or dropped replies.
- **Connection refused:** target or middlebox sent RST, not necessarily a firewall deny.
- **DNS resolution error:** failed name lookup, not proof an ACL blocked the connection.
- **No alert received:** does not prove IDS missed it without confirming the sensor saw events.

For negative tests, confirm **exact source**, **exact path**, **exact destination/port**, **new session**, **enforcement point**, and **block evidence**. For positive tests, verify app functionality and authorization, not merely TCP handshakes.

## 6. End-of-Lab Verification Matrix

The matrix below is a **consistent synthetic dataset** for practicing result analysis. It is not logs from another file, not output from a learner's environment, and not a production security certification.

| Test ID | Objective / Tested Behavior | Expected | Simulated Observation | Result |
| --- | --- | --- | --- | --- |
| **P01** | USER → APP over TCP/443 | Allow with valid app/TLS | Valid HTTPS transaction succeeded | **PASS** |
| **N01** | USER → DATA over TCP/5432 | Deny | Firewall logged deny at DATA zone | **PASS** |
| **P02** | APP backend → DATA over TCP/5432 | Allow exact backend | Test database transaction succeeded | **PASS** |
| **N02** | GUEST Wi-Fi → MGMT over TCP/22 | Deny | TCP handshake completed unexpectedly | **FAIL** |
| **P03** | Bastion → MGMT over SSH | Allow + audit | SSH with valid test account succeeded, full audit | **PASS** |
| **P04** | Entitled VPN user → APP over HTTPS | Allow by identity | MFA/authz passed, app responded properly | **PASS** |
| **N03** | Unentitled VPN user → APP | Deny at identity layer | ZTNA/VPN policy rejected, logged | **PASS** |
| **P05** | Client → approved DNS resolver | Allow and resolve cleanly | Test domain lookup succeeded | **PASS** |
| **N04** | Client → out-of-policy DNS resolver over UDP/53 | Deny per egress policy | External resolver query still received answer | **FAIL** |
| **P06** | Cloud APP → approved API | Allow per policy | Test API query succeeded | **PASS** |
| **N05** | Unapproved cloud workload → DATA | Deny | Security group/flow log recorded block | **PASS** |
| **T01** | Simulate benign event to test IDS/NDR → SIEM | Telemetry/test alert per criteria | No alert seen; sensor → collector path unverified | **INCONCLUSIVE** |

**Bounded scope of tests:** N02 probed only TCP reachability to the target port, **without attempting unauthorized login**. N04 tested only an organization-authorized test resolver, never scanning or flooding. T01 used only benign test events and sensor-safe test triggers.

### 6.1. Direct Conclusions from the Matrix

- **9 PASS**: key authorized flows and several forbidden boundaries confirmed.
- **2 FAIL**: GUEST → MGMT boundary and DNS egress policy failed requirements.
- **1 INCONCLUSIVE**: insufficient evidence to judge the IDS/NDR → SIEM visibility chain.
- Result is **insufficient to accept the security architecture** when N02 is mandatory, even though most tests passed.
- Flows/assets **absent from the matrix** (such as HA paths, IPv6, or other workloads) remain unproven by this suite.

An evaluation must never end at “9/12 passed”. State **the impact of the 2 failures**, **how the 1 inconclusive case reduces confidence**, and what must happen before sign-off.

## 7. Selecting Metrics with Clear Denominators

### 7.1. Ratios That Must Never Be Conflated

Let:

- \(P\): count of PASS tests.
- \(F\): count of FAIL tests.
- \(I\): count of INCONCLUSIVE tests.
- \(N\): count of NOT_TESTED tests.
- \(R\): count of PARTIAL tests (if any), adjudicated per sub-criterion before scoring.

For a set **without PARTIAL** as in the example:

\[
PlannedTests = P+F+I+N.
\]

\[
ConclusiveRate = \frac{P+F}{PlannedTests}\times100\%.
\]

\[
PassRateOnConclusive = \frac{P}{P+F}\times100\%.
\]

Whenever a denominator is 0, display **N/A** rather than 100%.

From the matrix:

\[
PlannedTests=9+2+1+0=12.
\]

\[
ConclusiveRate=\frac{11}{12}\times100\%\approx91.67\%.
\]

\[
PassRateOnConclusive=\frac{9}{11}\times100\%\approx81.82\%.
\]

The two ratios mean different things. **91.67%** is the share of tests yielding a conclusive verdict; **81.82%** is the pass rate among conclusive tests. Never write **9/12 = 75%** and label it “pass rate” without explaining how INCONCLUSIVE cases are treated. For risk management, always display **both FAIL and INCONCLUSIVE counts** so aggregate percentages never mask critical flaws.

### 7.2. Control-Group Metrics

| Group | Suggested Metric | Interpretation Conditions |
|---|---|---|
| **Network policy** | Share of accurate allow/deny tests | Evaluate positive and negative separately; require PEP evidence |
| **Identity/VPN** | Share of valid users permitted and invalid users rejected | Check MFA/posture/roles per system capability |
| **Telemetry** | Test cases arriving at collector with full fields / eligible cases | “Log exists” does not equal accurate alerting or triage |
| **IDS/IPS** | Detection tests with valid input conditions / target tests | Separate sensor visibility, rule execution, and alert triage |
| **DNS** | Approved resolver works; bypass paths blocked | Account for UDP/TCP 53, DoH/DoT where policy applies |
| **Cloud** | Policy deploy/readback + per-workload positive/negative tests | Inspect tags, account/region, routes, and security groups |
| **Operations** | Changes with post-deploy testing / changes needing tests | Review rollback, logging, HA, and drift |
| **Coverage** | Critical boundaries/assets tested / total needing tests | Ground in reliable inventory, not just open hosts |

Requirements like “all GUEST → MGMT flows must be blocked” can be **mandatory gates**, never reduced to an allowable error percentage. Summary metrics support governance without overriding core requirements.

### 7.3. Timing and Performance

When measuring VPN, DNS, or application latency, record a baseline before policy changes and re-measure under comparable load. Use p50/p95/p99, error rate, packet loss, and concurrent connections as appropriate. Never claim “the new firewall slowed the app” without isolating DNS delay, TLS, database, routing, host CPU, and test load.

Acceptance limits and thresholds must come from **agreed lab objectives** or service SLOs. Without a baseline, record **PENDING BASELINE**; never invent arbitrary cutoffs like “must be under 10 ms” to grade ad hoc.

## 8. Finding Analysis and Root Causes

Never jump straight from a failed test to adding another rule without finding the root cause. For each finding, separate four layers: **observation → execution conditions → root-cause hypothesis → hypothesis verification test**.

### 8.1. Finding F-01: GUEST Connects to MGMT

| Item | Investigation Content |
| --- | --- |
| Observation | N02 saw a successful TCP handshake to TCP/22 on the management IP |
| Risk | Exposes network path to management plane from low-trust zone; does not yet prove admin compromise |
| Hypotheses | Faulty ACL on guest VLAN, unexpected routing, broad NAT/any rule, IPv6, or overly broad management listening interface |
| Required evidence | Actual source IP, zone/interface, routes, NAT, rule hits, SSH listening interfaces, running policy, logs |
| Immediate lab action | Halt using improper path, isolate zone properly, identify actual filtering point |
| Proof of fix | Guest cannot open TCP sessions to MGMT, backed by deny evidence; bastion SSH and auditing still work |

Never declare **SSH was cracked** when evidence shows only a TCP handshake. Describe the exact proven exposure: **management surface exposed in violation of segmentation requirements**.

### 8.2. Finding F-02: Out-of-Policy DNS Egress Path

| Item | Investigation Content |
| --- | --- |
| Observation | N04 received a DNS reply from an unapproved resolver |
| Risk | Clients may bypass DNS policy or lose telemetry when bypassing managed resolvers |
| Hypotheses | Missing egress filter rule, overly broad cloud security group, NAT bypass path, or rule checking only TCP and missing UDP |
| Verification | Path to resolver, UDP/TCP 53, rule/flow logs, DoH/DoT policy if required by design |
| Action | Define approved resolvers, tighten egress, confirm valid apps still resolve names |
| Retest | Clients succeed via internal resolver; paths to external resolvers blocked with evidence |

Never blindly block all HTTPS just to stop DNS-over-HTTPS. Policies must weigh endpoint management, proxies, domain/application controls, and valid dependencies before deployment.

### 8.3. Finding F-03: Missing IDS/NDR → SIEM Evidence

| Item | Investigation Content |
| --- | --- |
| Observation | T01 produced no observable alert; unclear whether the sensor even received packets |
| Status | **INCONCLUSIVE**; cannot conclude IDS failed to detect |
| Hypotheses | Misrouted SPAN/TAP, passive sensor mode, disabled rule, filtered telemetry, ingest delay, or bad dashboard/query |
| Required evidence | Packet/sensor receive counters, event time, collector ingest, rule ID, alert/case |
| Action | Check each stage: sensor → event → collector → detection → case |
| Retest | Scoped test event generated, reaches collector with full fields, produces expected result |

If investigation proves **logs were mandatory yet the source failed to emit**, open a **separate telemetry health finding** at appropriate priority. Never mask visibility failures by leaving T01 stuck in INCONCLUSIVE forever.

### 8.4. Root-Cause Techniques

A straightforward technique is **5 Whys**: why did the test fail? Why did config diverge from intent? Why didn't review/deploy catch it? Why was the negative test missing from checklists? Why were ownership or sources of truth unclear?

Classify findings into categories:

- **Design:** trust boundaries/permitted flows unclear or model incomplete.
- **Configuration:** wrong rule, object, interface, route, NAT, or identity mapping.
- **Deployment:** uncommitted policy, HA out of sync, controller/cloud apply incomplete.
- **Observability:** missing logs, dropped fields, sensor off-path, clock skew.
- **Process:** missing change review, negative tests, owner, expiry, or retest.

Never assert root cause from a single probe. Each hypothesis requires **confirming or refuting evidence**.

## 9. Prioritizing Findings by Risk, Not Count

One weakness on the management plane can outweigh ten dashboard formatting bugs despite counting as only one finding. Prioritize using:

- **Reachability:** exposed from Internet, guest, regular VPN user, low-trust workload, or only bastion.
- **Potential impact:** data exposure, device control, lateral spread, availability, and detection loss.
- **Existing compensating controls:** AAA/MFA, secondary ACLs, logging, host firewalls, network segmentation.
- **Assets and dependencies:** business value, user blast radius, production vs. isolated lab.
- **Confidence:** verified, limited evidence, or missing data.
- **Remediability:** whether a safe fix, owner, retest method, and rollback exist.

### 9.1. Illustrative Risk Matrix

If using a 1–5 scale for likelihood and impact:

\[
RiskScore = Likelihood \times Impact.
\]

This is a **relative prioritization aid**, not a quantitative attack-probability or financial-loss model. Scales and thresholds must be agreed upon by the organization before use.

| Finding | Likelihood (Simulated) | Impact (Simulated) | Score | Handling Decision |
| --- | ---: | ---: | ---: | --- |
| **F-01: Out-of-policy GUEST → MGMT** | 4 | 5 | **20/25** | **Highest priority**; reject management boundary sign-off |
| **F-02: DNS egress bypass** | 3 | 4 | **12/25** | **High priority**; clarify paths and enforce egress control |
| **F-03: Inconclusive IDS/NDR test** | Insufficient data | Insufficient data | **N/A** | Investigate coverage and open telemetry finding if fault confirmed |

Never score F-03 as 0 just because “no flaw was proven”. **Unknown does not mean low risk.** In environments holding sensitive data or strict monitoring requirements, missing telemetry may demand urgent priority even before root cause is known.

### 9.2. Acceptance-Blocking Gates

Define **mandatory gates** before testing begins. For our example:

- Zero out-of-policy paths from **GUEST/USER to MGMT**.
- Forbidden **USER to DATA** flows blocked across all in-scope paths.
- Legitimate access to APP, DNS, VPN, and backend/database remains unbroken.
- Mandatory log/sensor sources have collected and verified evidence.
- Recovery/rollback paths exist for firewall or management ACL changes.

If gate F-01 fails, the verdict is **NOT ACCEPTED / FIX REQUIRED**, regardless of how high the aggregate pass rate looks. For F-03, it may be **PENDING EVIDENCE**, not yet confirmed as meeting monitoring standards.

## 10. Writing Actionable Improvement Proposals

A useful recommendation never stops at “improve security”, “tighten firewall”, or “increase monitoring”. It must specify **exact change, scope, owner, closure evidence, and operational impact**.

### 10.1. Improvement Action Template

| Field | Content |
| --- | --- |
| **Action ID** | Identifier linking finding, ticket, change, and retest |
| **Finding / risk** | Observed outcome, impact level, assets, and conditions |
| **Proposed change** | Configuration, design, or process requiring modification |
| **Owner / approver** | Implementing role, risk evaluator, and acceptance approver |
| **Priority / due** | Priority tier and committed date post-approval |
| **Dependencies** | Inventory, app owners, routing/NAT, platform/cloud, AAA, collectors |
| **Acceptance criteria** | Positive/negative results and evidence required after fix |
| **Risk / rollback** | Collateral block risk, stop triggers, and safe recovery steps |
| **Evidence** | Policy version, runtime readback, flow logs, Test IDs, verifier |

### 10.2. Suggested Improvement Backlog from the Example

| Action | Priority | Proposed Change | Role Owner | Closure Evidence |
| --- | --- | --- | --- | --- |
| **A-01** | P0 in lab if MGMT must be strictly isolated | Trace GUEST → MGMT path; fix ACL/guest isolation or management binding at exact point | Network Security / NetOps | N02 **PASS** with deny evidence; P03 still PASS |
| **A-02** | P1 | Narrow DNS egress to approved resolvers, also controlling backup paths | Firewall / DNS Operations | N04 **PASS**, P05 still PASS |
| **A-03** | P1 to enable evaluation | Restore or verify sensor → collector → SIEM; clarify detection rules and event fields | SOC / Detection Engineering | T01 reaches evidenced verdict via valid logs/sensor/case |
| **A-04** | P1/P2 per scope | Cover untested paths: IPv6, HA, cloud regions/namespaces, VPN split tunnels | Test Owner + Platform Owners | Updated coverage matrix and approved executed gate tests |
| **A-05** | P2 | Embed negative tests into post-change workflows and assign owners to exception rules | Network Security Architecture | Every major change saves test cases, evidence, and results |

P0/P1/P2 here are **illustrative priority labels**, not real SLAs. Target dates must be set by accountable owners and approvers after weighing severity, scope, and workload.

### 10.3. Choosing Targeted Controls Instead of “Open or Block Everything”

**For F-01**, fix the exact layer: guest VLAN isolation, SVI ACLs, route/firewall zones, blocking management from untrusted sources, or binding SSH strictly to management interfaces. Also check IPv6 and separate OOB paths. Never cut guest Internet access if the goal is merely blocking MGMT.

**For F-02**, review resolver policy, firewall egress, endpoint DNS settings, DoH/DoT, and cloud/proxy paths. Never blindly block all TCP/443 over DoH fears if that breaks business apps without actually proving DNS control.

**For F-03**, check sensor packet receipt, event generation, log shipping, collector parsing, correlation rules, and alerting paths. Never simply “crank up IDS sensitivity” when the real problem is a mirror port not forwarding traffic to the sensor.

## 11. Iterative Improvement Roadmap

### 11.1. Stages

~~~mermaid
flowchart TD
    A["Evaluate results / classify findings"] --> B["Prioritize by risk + gate conditions"]
    B --> C["Analyze root cause and choose fix"]
    C --> D["Owner + change approval + rollback"]
    D --> E["Roll out by scope"]
    E --> F["Positive, negative, and telemetry retests"]
    F --> G{"Meets criteria?"}
    G -->|"Not yet"| H["Halt / adjust / safe rollback"]
    H --> C
    G -->|"Yes"| I["Record evidence, update baseline, close finding"]
    I --> J["Regression testing and drift monitoring"]
~~~

Recommended sequence:

1. **Stabilize evidence:** lock down topology, test sources, accounts, time windows, runtime snapshots, and inconclusive items.
2. **Resolve failed gates:** prioritize unauthorized paths into MGMT/DATA, preserve emergency admin paths, and re-verify positive tests after tightening.
3. **Restore visibility:** avoid operating long periods blind to whether IDS/NDR sees critical flows.
4. **Pay down design debt:** establish sources of truth for flow matrices, object groups, IAM, exceptions, rule ownership, and TTL/reviews.
5. **Expand coverage:** IPv6, HA nodes, cloud segmentation, VPN split tunneling, Wi-Fi, and special egress flows.
6. **Controlled retest automation:** prefer bounded probes and policy-as-code with logging/rollback and zero impact on other systems.
7. **Operational handoff:** dashboards, checklists, runbooks, owners, alert thresholds, and change-driven review schedules.

### 11.2. Progress Governance Rules

Never close an action simply because a ticket says “Done” or a controller pushed a rule. Closure requires **verified live runtime change, passing before–after tests, dispositioned residual risk, and traceable evidence**.

A finding lifecycle might track:

~~~text
OPEN
  -> TRIAGED
  -> ROOT_CAUSE_VERIFIED
  -> CHANGE_APPROVED
  -> IMPLEMENTED
  -> RETESTED_PASS
  -> CLOSED

If retest fails:
  IMPLEMENTED -> RETEST_FAILED -> REWORK_OR_ROLLBACK

If evidence is insufficient:
  TRIAGED -> PENDING_EVIDENCE -> REASSESS
~~~

This workflow is an example, not binding on every ticketing tool. Any risk acceptance must record **approver, rationale, compensating controls, and re-evaluation date**—never relabel FAIL as PASS.

## 12. Designing Retests and Regression Testing

### 12.1. Retesting a Change Must Verify Both Function and Security

For **A-01** (GUEST → MGMT):

1. Confirm policy version and where the change applied at runtime.
2. From the approved guest source, initiate a new TCP connection to the test management port; expect denial at the enforcement point.
3. From the bastion, verify valid SSH still connects with working AAA/auditing.
4. Check sibling sources in the guest segment, IPv6, and HA paths if in scope.
5. Correlate flow logs with Test ID, timestamp, and rule ID.
6. If it fails or breaks legitimate admin access, stop and roll back per change record.

For **A-02** (DNS egress):

1. Clients still resolve valid names through the approved resolver.
2. Clients cannot query unapproved resolvers directly over UDP/TCP 53.
3. Evaluate DoH/DoT within defined scope; never claim all DNS bypasses are blocked from one UDP/53 test.
4. DNS logs capture needed source/query context per policy without leaking out-of-scope data.

For **A-03** (IDS/NDR telemetry):

1. Did the sensor observe the authorized test event?
2. Did the event reach the collector with timestamp, sensor ID, Test ID, and required fields?
3. Did the detection rule fire if required by the test case?
4. Did the alert/case reach the responder or workflow properly?
5. Were *event generated*, *event ingested*, *alert fired*, and *triaged correctly* distinguished?

### 12.2. Regression Testing

Fixing one finding can break **seemingly unrelated** tests. For example, tightening guest ACLs might break captive portal DNS/DHCP, or blocking DNS egress might stop cloud workloads from resolving APIs. A minimal regression suite covers:

| Regression Group | What Must Be Proven |
|---|---|
| Permitted flows | APP, VPN, and DB workflows keep running post-change |
| Default deny | Forbidden flows stay blocked without new broad allows |
| Admin / recovery | Bastion, OOB, AAA, and logging remain operational |
| DNS / NTP / PKI | Foundational services not accidentally blocked |
| Telemetry | Logs, events, and alerts stay intact after route/rule edits |
| HA / cloud | Peer nodes or redundant enforcement points remain consistent |
| Performance | Latency, error rates, and CPU/packet drops stay within agreed limits |

On stateful firewalls, rule changes may **leave established sessions open**. If the goal is “block new connections”, test with a new session; if the goal is “terminate all existing access”, plan controlled session-state clearing per device capabilities.

### 12.3. Final Acceptance Conditions

Example lab sign-off conditions:

- Every **mandatory gate** tested and passing, or covered by authorized risk acceptance stating scope and limits.
- Zero FAIL items without an owner, remediation plan, and evaluated risk.
- Zero INCONCLUSIVE items marked PASS; either resolved with evidence or paired with a plan closing the visibility gap.
- Critical positive and business regression tests remain green.
- Active enforcement points, backup paths, and logs have evidence matching declared scope.
- Documentation states **evaluation limits** honestly; never claims “the entire network is completely secure”.

## 13. Final Lab Summary Report Template

A strong report reads on two levels: an **executive decision summary for leads** and an **evidence appendix for reviewing engineers**.

### 13.1. Suggested Structure

~~~markdown
# Network Security Lab Evaluation Report

## General Information
- Lab ID / Topology version / Timestamp:
- Practitioner / Reviewer:
- Scope, out-of-scope systems, and technical limits:
- Mandatory gates:

## Results Summary
- Verdict: ACCEPTED / NOT_ACCEPTED / PENDING_EVIDENCE
- Test totals: PASS, FAIL, PARTIAL, INCONCLUSIVE, NOT_TESTED
- Conclusive rate; pass rate on conclusive tests
- Unresolved risks and business impact

## Evidence and Traceability
- Flow matrix / Threat model / Intended policies:
- Rule IDs / Config versions / Test IDs:
- Logs, PCAPs, SIEM events, contextualized screenshots:
- Timing notes, measurement methods, and missing data:

## Findings
- Finding ID, confidence, observation
- Asset, trust boundary, impact
- Proven root causes / open hypotheses
- Recommendations, owner, priority, acceptance criteria

## Improvement Plan
- Change ID, rollout sequence, dependencies
- Approved due date, stop criteria, rollback
- Positive/negative/regression retests and evidence

## Conclusion and Handover
- Acceptance decision and approver
- Residual risks and review date
- Lessons learned and process changes needed
~~~

### 13.2. Executive Summary Example

> **Simulated summary:** The lab executed 12 test cases: 9 PASS, 2 FAIL, and 1 INCONCLUSIVE. Conclusive rate is 91.67%; pass rate on conclusive tests is 81.82%. Acceptance is blocked because GUEST→MGMT remains reachable against requirements and DNS egress has a bypass path. The IDS/NDR-to-SIEM chain lacks sufficient evidence to conclude. Immediate priorities are verifying/fixing the GUEST–MGMT path, tightening DNS egress, and clarifying telemetry health; retest after each change alongside valid business flows.

Summaries should be concise yet must never hide **critical findings** behind an attractive percentage. Whenever status is not accepted, state the **exact conditions required to change the verdict**.

### 13.3. Findings Handover Table

| ID | Current State | Risk | Role Owner | Next Step | Required Passing Retest |
| --- | --- | --- | --- | --- | --- |
| F-01 | FAIL | Guest path to management | NetOps / Network Security | Identify path, tighten ACL/isolation | N02 PASS and P03 stays PASS |
| F-02 | FAIL | Out-of-policy DNS bypass | Firewall / DNS Ops | Design egress control | N04 PASS and P05 stays PASS |
| F-03 | INCONCLUSIVE | Insufficient IDS/NDR evidence | SOC / Detection Eng. | Inspect sensors and log pipeline | T01 reaches evidenced conclusion |
| COV-01 | NOT_TESTED | Unknown IPv6/HA status if in scope | Lab Owner | Add test cases | Approved coverage matrix and test run |

Never fill in **hard due dates** on behalf of an accountable authority when unagreed. Use “pending scheduling” and name the decision-maker who will set the deadline.

## 14. Appendix: Sample Data and Read-Only Result Aggregation

### 14.1. Illustrative Test Results CSV

~~~csv
test_id,category,result,evidence_id
P01,functional,PASS,EV-P01
N01,segmentation,PASS,EV-N01
P02,functional,PASS,EV-P02
N02,segmentation,FAIL,EV-N02
P03,management,PASS,EV-P03
P04,identity,PASS,EV-P04
N03,identity,PASS,EV-N03
P05,dns,PASS,EV-P05
N04,dns,FAIL,EV-N04
P06,cloud,PASS,EV-P06
N05,cloud,PASS,EV-N05
T01,telemetry,INCONCLUSIVE,EV-T01
~~~

In real systems, each row also needs test metadata, source/destination, policy, time window, operator, and a link to **verified evidence**. A string `EV-P01` in CSV is only an ID and does not prove the log file exists.

### 14.2. Python Example Aggregating Results from CSV

The snippet below **only reads a CSV file** to compute counts and the two ratios. It generates no traffic, runs no scanners, touches no network devices, and never auto-approves acceptance:

~~~python
import csv
from collections import Counter

VALID = {"PASS", "FAIL", "PARTIAL", "INCONCLUSIVE", "NOT_TESTED"}

def summarize(path):
    counts = Counter()
    test_ids = set()

    with open(path, newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        required = {"test_id", "category", "result", "evidence_id"}
        if not required.issubset(set(reader.fieldnames or [])):
            raise ValueError("Missing required CSV columns")

        for row in reader:
            test_id = (row["test_id"] or "").strip()
            result = (row["result"] or "").strip().upper()
            evidence = (row["evidence_id"] or "").strip()

            if not test_id or test_id in test_ids:
                raise ValueError("Missing or duplicate test ID")
            test_ids.add(test_id)

            if result not in VALID:
                raise ValueError(f"Unsupported result for {test_id}: {result}")
            if result in {"PASS", "FAIL"} and not evidence:
                raise ValueError(f"Conclusive test has no evidence ID: {test_id}")
            counts[result] += 1

    total = sum(counts.values())
    conclusive = counts["PASS"] + counts["FAIL"]
    conclusive_rate = 100 * conclusive / total if total else None
    pass_rate = 100 * counts["PASS"] / conclusive if conclusive else None

    print("Total tests:", total)
    for status in sorted(VALID):
        print(status, counts[status])

    if counts["PARTIAL"]:
        print("WARNING: PARTIAL results need per-criterion adjudication")
    print("Conclusive rate:", f"{conclusive_rate:.2f}%" if total else "N/A")
    print("Pass rate on conclusive:", f"{pass_rate:.2f}%" if conclusive else "N/A")
    return counts

summarize("network_lab_results.csv")
~~~

With the illustrative CSV, the program prints total **12**, **9 PASS**, **2 FAIL**, **1 INCONCLUSIVE**, *conclusive rate* approximately **91.67%**, and *pass rate on conclusive* approximately **81.82%**. The function **does not** validate evidence contents, evaluate mandatory gates, or replace reviewers; choosing **ACCEPTED/NOT ACCEPTED/PENDING EVIDENCE** still depends on risk and defined criteria.

## 15. Common Mistakes When Wrapping Up a Lab

1. **Grading by services turned on:** having VPN/firewall/IDS running without checking live enforcement or bypasses.
2. **Testing only allowed flows:** an `allow any any` rule passes every functional check while destroying default deny.
3. **Using timeouts as proof of blocking:** overlooking routes, DNS, host firewalls, and service states.
4. **Recording PASS despite missing logs:** missing telemetry does not mean nothing happened.
5. **Masking critical flaws behind an overall percentage:** a 90% pass rate cannot excuse a guest path to the management plane.
6. **Exaggerating impact:** a TCP handshake does not prove login or administrative takeover.
7. **Mixing results across policy versions:** tie tests to exact config versions and time windows.
8. **Skipping IPv6, cloud, or HA while calling the whole network safe:** explicitly document untested scope.
9. **Vague recommendations:** “update firewall” or “increase security” without owner, change, closure criteria, and rollback.
10. **Fixing one bug and breaking legitimate flows:** skipping positive/regression retests.
11. **Recording test IDs without checking evidence:** stale screenshots, uncommitted rules, or delayed collectors cause false verdicts.
12. **Closing tickets before retesting:** “deployed” differs from “verified effective”.
13. **Scoring unknown risks as low:** missing visibility requires investigation, not assuming safety.
14. **Ignoring operational impact:** security edits can break DNS, NTP, AAA, VPN, apps, or emergency access.
15. **Skipping process lessons:** recurring ownerless exceptions, missing negative tests, or lost logs demand process fixes, not just one more rule.

## 16. Acceptance Checklist and Self-Check Questions

| Item | Pass / Incomplete / N/A |
| --- | --- |
| Lab charter defines scope, execution rights, owners, and safety limits? | |
| Every requirement has a Test ID and pre-defined PASS/FAIL criteria? | |
| Both **positive tests and negative tests** exist for key boundaries? | |
| Tests bind to exact source, destination, zone, identity, port, config, and timestamp? | |
| Live evidence (logs/counters/flows/readback) collected rather than guessing from timeouts? | |
| Clear separation of PASS, FAIL, PARTIAL, INCONCLUSIVE, and NOT_TESTED? | |
| Ratios include clear denominators, measurement windows, and transparent handling of missing data? | |
| Mandatory gates evaluated separately rather than diluted into overall scores? | |
| Each finding states asset, risk, root-cause hypotheses, and needed evidence? | |
| Improvement proposals name owner, scope, priority, dependencies, retest, and rollback? | |
| Regression tests executed on valid flows post-change? | |
| Documented limits for IPv6, HA, cloud, VPN, Wi-Fi, and telemetry when untested? | |
| Recorded verdict, evaluator, residual risks, and prerequisites for acceptance? | |
| Created post-lab plan for drift monitoring, exception expiry, and regression tests? | |

### Review Questions

1. Why is an applied firewall configuration insufficient to prove segmentation meets requirements?
2. A test suite has 9 PASS, 2 FAIL, and 1 INCONCLUSIVE. What are the conclusive rate and pass rate on conclusive tests?
3. A guest machine opens TCP/22 to a management interface. What can be concluded, and what **cannot** yet be concluded?
4. If the IDS fails to raise an alert, which stages must be checked before concluding detection failed?
5. Why test valid flows after fixing a GUEST → MGMT bug?
6. Two findings share the same overall score, yet one exposes DATA assets while the other is missing report metadata. Should they get identical priority?
7. Why do IPv4 policy results fail to guarantee IPv6 is controlled?
8. Distinguish an action being “IMPLEMENTED” from “RETESTED_PASS”.
9. In the final lab report, how do you represent an untested requirement versus one tested with insufficient evidence?
10. Which fields turn a vague “improve security” suggestion into an assignable, verifiable action item?

**Answer hints:** (1) Requires live-path flow tests and runtime evidence, not just intended config. (2) 11/12 ≈ 91.67%; 9/11 ≈ 81.82%. (3) An out-of-policy TCP path exists; login or takeover is not yet proven. (4) Sensor packet capture, event generation, log transport, ingest, detection, and case/triage. (5) Avoid locking out bastion/legitimate admin paths, preserving both availability and security. (6) No; weigh asset sensitivity, exposure, impact, and evidence. (7) IPv6 policies, routes, and enforcement points may differ from IPv4. (8) Implemented means deployed; retested pass means verified with evidence. (9) `NOT_TESTED` and `INCONCLUSIVE`, never relabeled as PASS. (10) Finding ID, exact change, owner/approver, priority/due date, dependencies, acceptance criteria, rollback, and evidence.

### Capstone Exercise

Using the 12 simulated tests in Section 6, write a concise report containing **(a)** status summary counts, **(b)** three findings/unknowns to address, **(c)** justified priority ordering, **(d)** retests for each action, and **(e)** acceptance conclusion. Only mark **ACCEPTED** if every mandatory gate passed and no un-dispositioned risks remain under process.

**Takeaway:** evaluating a network security lab means **turning observations into evidenced decisions**. A strong wrap-up proves both **permitted connections work** and **invalid paths are blocked**, states **observation levels and confidence honestly**, and turns gaps into **concrete improvements with owners, acceptance criteria, and retests**. The ultimate goal is not a pretty score, but a network defense that is **verifiable, operable, and continuously improved**.
