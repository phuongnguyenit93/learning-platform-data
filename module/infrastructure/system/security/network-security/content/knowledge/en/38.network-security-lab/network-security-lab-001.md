# Setting Objectives and Scope for a Network Security Lab

## 1. Context: Why Define Objectives Before Building a Lab?

In the **Network Security Lab Project** chapter of the **SECURITY_NETWORK_SECURITY** module, the first task is not installing a firewall or running a tool, but clearly answering: **which security capability is the lab created to verify, on which assets, under what safety boundaries, and with what completion evidence?**

A network security lab can serve many topics: VLAN/VRF segmentation, firewalls and ACLs, VPN, IDS/IPS, connection authentication, DNS protection, Wi-Fi, cloud infrastructure, traffic analysis, threat modeling, intrusion monitoring, and defensive architecture design. If you put everything into a single environment without defining a focus, learners will easily spend most of their time troubleshooting connectivity, configuring tools, or running tests that do not lead to verifiable conclusions.

**A good lab is a controlled environment for testing hypotheses.** For example: “A machine in the Guest zone must not open TCP/22 to the management machine, while the bastion is permitted SSH access and the logging system records both behaviors accurately.” This statement defines the boundary, expected behavior, and evidence; it differs from the vague goal of “learning firewall”.

After this lesson, learners can:

1. Distinguish **learning objectives, security control objectives, scope, assumptions, exclusions/exceptions, and acceptance (exit) criteria**.
2. Write objectives following the **SMART** principle, linking each objective to one or more safe test cases.
3. Choose just enough network zones, assets, technologies, and simulated behaviors to prove the objectives.
4. Define **in-scope, out-of-scope, rules of engagement (ROE)**, and approval responsibilities.
5. Design an isolated lab topology, traffic matrix, telemetry sources, and recovery mechanisms.
6. Estimate time, effort, dependencies, risks, and priority levels when resources are limited.
7. Prepare a **Lab Charter, Scope Register, Test Matrix, Evidence Plan, Risk Register, and Exit Criteria**.
8. Know when to narrow, pause, change, or conclude a lab without unilaterally expanding scope.

> **Core principle:** objectives determine scope; scope determines topology and tools; test cases and evidence determine pass or fail results. Do not reverse the process simply because a tool is available.

## 2. Terminology and Decisions That Must Be Documented

### 2.1. How Do Objectives, Scope, and Success Criteria Differ?

| Term | Question It Answers | Concrete Example |
|---|---|---|
| **Learning objective** | What will the learner understand or be able to perform? | Distinguish permitted USER → APP flow from forbidden USER → MGMT |
| **Security control objective** | What must the defensive control guarantee? | Guest cannot access the management plane |
| **Scope** | Which assets, networks, services, protocols, and timeframes are used? | Three VMs in the 10.88.0.0/16 network of the isolated lab |
| **Out-of-scope** | What must absolutely not be tested or modified? | Production, public networks, other people's machines, real data |
| **Assumption** | What is temporarily assumed true and needs verification? | Virtual firewall supports stateful policy and DENY logging |
| **Dependency** | Which components must be present before starting? | Lab DNS, gateway, NTP, console access |
| **Test case** | Which event will be generated/read to verify? | From Client-G, attempt exactly one SSH connection to Mgmt01 |
| **Evidence** | On what basis is the result concluded? | Client output, firewall rule hit, capture, and target machine logs |
| **Exit criteria** | When is the lab completed or stopped? | Mandatory tests pass; all FAIL/NOT RUN items are explained |
| **Risk acceptance** | Which remaining risk is accepted by the owner? | IPv6 is not tested because all lab VMs only enable IPv4 |

**The ultimate destination of a lab** is not “every tool runs”, but a set of findings that can be presented, reproduced, and peer-reviewed.

### 2.2. Mistakes Caused by Overly Broad Objectives

- “Simulate all cyberattacks”: fails to define measurement, coverage, or stop conditions.
- “Install as many tools as possible”: tools exist without knowing what they detect or block.
- “Run a scan to see if the system is secure”: lacks a hypothesis, target scope, and evaluation criteria.
- “Cannot ping means the firewall is secure”: ICMP does not represent SSH, HTTPS, UDP, or IPv6.
- “IDS raises an alert means an incident occurred”: an alert may be a false positive, log replay, or approved behavior.
- “The lab is on a laptop so no ROE is needed”: bridge, route, VPN, or DNS configuration can leak traffic outside to real devices.

Replace those statements with objectives that have a subject, behavior, boundary, and evidence source.

## 3. From Learning Needs to a Verifiable Problem

### 3.1. Process for Converting Needs into Objectives

~~~mermaid
flowchart TD
    A["Learning need / risk to understand"] --> B["Assets and trust boundaries"]
    B --> C["Protection requirements"]
    C --> D["Testable hypothesis"]
    D --> E["Minimal topology + tools"]
    E --> F["Positive / negative tests"]
    F --> G["Log, packet, metric, evidence"]
    G --> H{"Is evidence sufficient for result?"}
    H -->|Yes| I["PASS / FAIL with justification"]
    H -->|Not yet| J["INCONCLUSIVE / collect additional data"]
    I --> K["Report and lessons learned"]
    J --> K
~~~

Example starting from the need “learn to protect the management network”:

1. **Risk:** a compromised user machine can open a connection to the router's SSH.
2. **Assets:** one USER client, one simulated MGMT device, and one firewall between the two zones.
3. **Requirement:** USER → MGMT:22 is blocked; ADMIN-BASTION → MGMT:22 is allowed.
4. **Hypothesis:** after applying default deny and a narrow allow, a TCP/22 test from USER does not reach the target because of the firewall DENY rule.
5. **Test case:** test both USER (negative) and bastion (positive), from IPs in the correct zones.
6. **Evidence:** rule ID, 5-tuple, action, timestamp, client result, and SSH server state.
7. **Conclusion:** PASS/FAIL/INCONCLUSIVE based on data, not based on a feeling of “configuration is done”.

### 3.2. Applying SMART to Practical Objectives

SMART helps avoid requirements that are hard to verify:

- **S – Specific:** clearly state the control, source, destination, protocol, and conditions.
- **M – Measurable:** define observations and pass criteria; do not merely say “better understanding”.
- **A – Achievable:** matches the number of VMs, resources, knowledge, and duration.
- **R – Relevant:** directly tied to the network security capability to practice.
- **T – Time-bound:** has delivery milestones, execution windows, and review time.

Example:

**Vague:** “Master IDS/IPS”.

**Measurable:** “In an approved lab session, replay three synthetic event sets containing legitimate access, policy-violating access, and noise scenarios into the monitoring system; the learner correctly identifies at least two scenarios requiring investigation, explains cases with insufficient evidence, and stores log paths by Test ID.”

Two types of metrics must be distinguished:

- **Learning metrics:** the learner can explain why a test PASS/FAILs, knows how to remediate, and can report.
- **System metrics:** policy enforces properly; resolver answers; sensor has logs; alerts appear as expected.

It is possible that the system runs properly while the learner does not yet understand; it is also possible that the learner correctly investigates a FAIL case and still achieves analytical competency.

## 4. Prioritizing Objectives by Value and Resources

A first lab does not need to build every technology at once. There should be **mandatory objectives (must-have)**, **extended objectives (should-have/could-have)**, and deferred requirements.

| ID | Capability | Minimum Measurable Objective | Priority |
|---|---|---|---|
| OBJ-01 | Network segmentation | USER, APP, MGMT, GUEST have clear subnets/zones and routes | Must |
| OBJ-02 | Firewall / ACL | Valid HTTPS flow is allowed; SSH from USER to MGMT is blocked and logged | Must |
| OBJ-03 | DNS | Client queries the permitted lab resolver; non-existent names have explainable responses/RCODEs | Must |
| OBJ-04 | Traffic visibility | Can correlate Test ID across client, firewall, and service logs or PCAP | Must |
| OBJ-05 | IDS/NDR | Ingests a synthetic log set containing suspicious cases and false positives | Should |
| OBJ-06 | VPN | Lab account via dedicated VPN is allowed to bastion; guest is barred from MGMT | Should |
| OBJ-07 | Authentication | Has simulated users/roles and logs successful/failed logins | Should |
| OBJ-08 | Wi-Fi | Compares SSID/GUEST mapping, isolation, and 802.1X errors using lab/simulator logs | Could |
| OBJ-09 | Cloud | Simulated VPC/VNet sandbox or deploys a separate APP zone with flow logs | Could |
| OBJ-10 | Threat modeling | Has one trust-boundary diagram and at least three risk scenarios | Must |
| OBJ-11 | Incident response | Triages an alert, distinguishes fact/hypothesis, and writes a ticket | Should |
| OBJ-12 | Automation/retest | Repeats the test matrix after changing a rule and compares against baseline | Could |

These levels are recommendations for a **learning lab**, not production operating standards. If only a personal machine is available, prioritize virtual network + firewall + client + sample app + logging first, then add capabilities if they do not break the baseline.

### 4.1. A Rule to Limit Complexity

Every added component must answer: **Which objective, which test, and which evidence does it serve?** If that cannot be answered yet, place it in the optional list instead of the current scope.

## 5. Building the Asset Inventory and Trust Boundaries

### 5.1. Sample Asset Inventory for the Lab

The following addresses are private IPs used **only within the isolated lab**; do not take IPs from real networks and do not advertise them to production.

| ID | Asset Name | Zone | Example Address | Role and Data |
|---|---|---|---|---|
| AS-01 | FW-LAB | Zone gateways | Gateway of each subnet 10.88.x.1 | Policy, NAT, logs, routing |
| AS-02 | USER-01 | USER | 10.88.10.25/24 | Machine generating permitted test traffic |
| AS-03 | GUEST-01 | GUEST | 10.88.20.25/24 | Negative test source |
| AS-04 | APP-01 | APP | 10.88.30.10/24 | Lab HTTPS web service, health endpoint |
| AS-05 | DB-01 | DATA | 10.88.40.10/24 | Synthetic data, service test |
| AS-06 | MGMT-01 | MGMT | 10.88.90.11/24 | Administrative SSH mock device |
| AS-07 | BASTION-01 | ADMIN | 10.88.91.10/24 | Approved administrative source |
| AS-08 | DNS-01 | SHARED | 10.88.60.53/24 | Resolver/zone used only in lab |
| AS-09 | LOG-01 | SHARED | 10.88.60.10/24 | Simulated Syslog/SIEM, evidence |
| AS-10 | VPN-CLIENT | VPN-LAB | 10.88.70.25/24 | VPN test source if present |
| AS-11 | CLOUD-APP | CLOUD-OPT | 10.89.30.10/24 | Optional cloud/VM network sandbox |
| AS-12 | Host hypervisor | HOST/CONTROL | No default test IP assigned | VM lifecycle management, lab data protection |

**Inventory principle:** each asset has an ID, owner, address, role, dedicated management credentials, version if needed, creation/deletion milestones, permitted connections, and recovery criteria. Do not use production accounts or copy customer data into the VMs.

### 5.2. Target Topology

~~~mermaid
flowchart LR
    U["USER<br/>10.88.10.0/24"] --> F["FW-LAB<br/>Inter-zone policies"]
    G["GUEST<br/>10.88.20.0/24"] --> F
    V["VPN-LAB<br/>10.88.70.0/24"] --> F
    A["ADMIN bastion<br/>10.88.91.10"] --> F
    F --> APP["APP<br/>APP-01 10.88.30.10"]
    F --> DATA["DATA<br/>DB-01 10.88.40.10"]
    F --> MG["MGMT<br/>MGMT-01 10.88.90.11"]
    F --> SH["SHARED<br/>DNS-01 + LOG-01"]
    F -. "traffic / rule logs" .-> SH
    U -. "local resolver query" .-> F
~~~

All lines in the diagram only represent logical connectivity across control boundaries; **this does not mean all connections are permitted**. Specific flows are determined by the matrix in a later section.

**Lab network isolation** is not just naming different subnets. You must inspect virtual switch configuration: host-only/internal network, vNIC, default route, NAT, bridge, USB/Wi-Fi adapters, and VPN on the host machine. An adapter accidentally bridged to the corporate network can invalidate all isolation assumptions.

### 5.3. Trust Model

| Boundary | Concern | Expected Control |
|---|---|---|
| USER → APP | Only published applications | Firewall allow TCP/443, HTTPS, and authorization |
| USER → DATA | No direct data access | Firewall deny; app acts as intermediary |
| USER/GUEST → MGMT | No device administration allowed | Default deny and local-in/management ACL |
| ADMIN → MGMT | Only authorized personnel may log in | Bastion, lab accounts, SSH, and audit |
| Client → DNS | Use internal resolver | DNS01, firewall egress, and query logging |
| APP → DATA | Only required applications | Allow by IP/service with owner |
| Lab → host/Internet | No route or data leakage | Virtual switch isolation, outbound deny |

## 6. Locking Down Scope: In-Scope, Out-of-Scope, and Dependency Zones

### 6.1. In-Scope Defined Across Five Dimensions

Do not merely list IPs; you must **explicitly state**:

1. **Assets:** VMs, vNICs, virtual switches, virtual firewall, mock DNS, collector, and lab accounts.
2. **Zones:** USER, GUEST, APP, DATA, MGMT, SHARED, ADMIN; optional zones clearly noted.
3. **Traffic paths:** source–destination pairs, direction, TCP/UDP, port, service, and connection state.
4. **Time:** authorized execution window, baseline capture milestone, and cleanup deadline.
5. **Activities:** lab configuration, low-volume traffic testing, log reading, PCAP analysis, experimental rule changes, rollback, and report writing.

Example scope for the first session: only USER-01, GUEST-01, APP-01, MGMT-01, DNS-01, FW-LAB, and LOG-01; leave cloud and Wi-Fi for a later phase. This division simultaneously reduces cost, routing errors, and sources of false positives.

### 6.2. Out-of-Scope Must Be Stated Explicitly

| Out-of-Scope Category | Illustrative Rule |
|---|---|
| Production networks | Do not connect, route, scan, send traffic, or modify policies |
| Devices not owned by the lab | Do not configure or log in |
| Internet and third-party resources | Do not use as test targets without separate authorization |
| Real data | Do not copy user data, logs with secrets, tokens, or production passwords |
| Real intrusion behavior | Do not run malware, persistence, credential harvesting, exfiltration, or exploit vulnerabilities beyond learning needs |
| DDoS and broad stress testing | Do not flood, do not generate traffic that exhausts shared infrastructure resources |
| Forwarding to the host network | Do not enable bridging/forwarding that turns the lab into a transit point |
| Changes outside the window | Do not unilaterally extend tests or add subnets without approval |

Even if an address lies in an RFC 1918 range, **that does not automatically permit testing**. Internal ranges may belong to an enterprise, VPN, or another cloud. Testing permission is based on ownership and approval, not address type.

### 6.3. Dependencies to Include in Scope

- CPU/RAM/disk and hypervisor availability.
- Installers, images, licenses, and application versions.
- DNS/NTP, lab CA certificates, resolvable hostnames.
- Firewall management port and recovery console path.
- Read permissions for logs from firewall, DNS, APP, VPN, and SIEM.
- Learning resources/mentors and approvers when the lab is shared.
- Snapshot, recovery, and data destruction plans.
- If using a cloud sandbox: budget, IAM, tagging, quota, deletion permissions, and egress policy.

An unready dependency can make a test case **NOT RUN**; it is not a reason to unilaterally expand permissions to other systems.

## 7. Rules of Engagement (ROE): Conditions Permitted for Testing

### 7.1. Minimum ROE for a Network Security Lab

ROE (Rules of Engagement) are constraints on **who may do what, where, when, and when they must stop**. Even a personal lab needs a minimum ROE to avoid impacting the host machine, VPN tunnels, and accidentally connected systems.

| Component | Required Content |
|---|---|
| Authorization | Owner confirms lab assets and permitted techniques |
| Asset scope | List of asset IDs, IPs, subnets, sandbox tenants/accounts |
| Activity scope | Reading logs, narrow TCP/UDP tests, changing lab rules, bounded packet capture |
| Forbidden actions | Attacking out-of-scope, congesting shared networks, reading others' data |
| Test window | Start/end time, on-duty personnel, contact channel |
| Rate/volume limit | Limits on probes, connection counts, file sizes, CPU, log volume |
| Stop condition | Wrong target, traffic exiting lab, loss of management, overload, real incident discovered |
| Evidence handling | Redact sensitive data, store originals with permissions and retention |
| Containment/rollback | Change permissions, snapshots, console, and recovery steps |
| Exception approval | Scope changes require owner approval, updating charter/test matrix |

**Example exercise stop command:** “LAB STOP – isolate test connections and stop generating traffic; preserve existing logs; notify owner before resuming.” Do not stop logging or delete evidence by default when halting tests.

### 7.2. If the Lab Is Shared with a Class or Multiple Groups

Clearly designate who may create VMs, change routing, enable capture, and view logs. Groups use separate subnets or namespaces to avoid IP collisions. Do not share common admin passwords with other groups. Use credentials with no value outside the lab and rotate them upon handoff.

When attack events must be simulated, prefer **synthetic logs, authorized public PCAPs, or tabletop injects**; clearly mark what is simulated. An alert from replay does not prove the network firewall blocked live traffic.

## 8. Threats to Verify, Not Techniques to Exploit

The learning goal is to understand and evaluate defensive capability. You can use the model **asset → trust boundary → threat hypothesis → control → evidence** to bound scenarios.

| Risk / Hypothesis | Boundary | Control to Prove | Safe Practice Method |
|---|---|---|---|
| User accesses DB directly | USER → DATA | Firewall deny, app-mediated access | Test connection to DB port from two lab sources |
| Guest reaches management | GUEST → MGMT | Default deny, management ACL | One negative TCP connect and policy log |
| DNS to unapproved external resolver | USER → external resolver | DNS egress allowlist | Check route/rule or replay DENY logs, do not send to real targets |
| Network alert detection failure | Log → IDS/NDR/SIEM | Parser, alert, and false positive classification | Ingest labeled synthetic data |
| VPN privilege overreach | VPN → ADMIN/MGMT | VPN group, route, AAA | Two lab users with different roles, read auth logs |
| Weak Wi-Fi guest isolation | GUEST Wi-Fi → APP/MGMT | VLAN/NAC/client isolation | Emulator, lab AP, or tabletop mapping |
| Overly broad Cloud SG | Cloud zone → APP/DATA | SG/NSG and route inspection | IaC sandbox/flow simulation, do not expose to out-of-scope Internet |
| Route leak / bypass path | VRF/zones | Mandatory enforcement point | Review routes and safe negative tests |
| Missing or delayed logs | Sensor → LOG | Pipeline health, NTP | Inject log delay or disable an approved lab telemetry source |

**You do not need to perform a real intrusion** to prove hypotheses at the architectural level. Testing reachability, authorization, log correlation, and response options is already useful enough for the foundational stage.

### 8.1. Keep Scenarios Mapped to Objectives

If a scenario cannot be tied to at least one OBJ ID, one control, and one evidence ID, drop or defer it. Avoid “scope creep”: discovering an interesting feature and expanding to test unplanned systems.

## 9. Setting Success Criteria for Each Objective

### 9.1. Examples of Observable Definitions of Done

| Objective | Behavior to Prove | Minimum Evidence |
|---|---|---|
| OBJ-01 segmentation | Each VM belongs to its predefined zone and subnet; routes are clear | IP/route snapshot, topology, gateway |
| OBJ-02 firewall | USER → APP TCP/443 ALLOW; GUEST → MGMT TCP/22 DENY | Client test + firewall action/rule hit + app/SSH state |
| OBJ-03 DNS | DNS01 returns correct results for lab names; queries are logged | DNS client output, resolver log, UTC time |
| OBJ-04 visibility | Correlate the same Test ID across client/firewall/server | Evidence manifest, 5-tuple, timestamp |
| OBJ-05 IDS/NDR | Replay test generates alerts for labeled cases without misclassifying control group | Alert ID, source log, analyst decision |
| OBJ-06 VPN | Lab user with proper role reaches bastion; other role is rejected | VPN/AAA log, firewall rule, connectivity test |
| OBJ-08 Wi-Fi | Guest cannot enter MGMT network; client is assigned expected VLAN | Controller/NAC log, policy/negative test |
| OBJ-09 cloud | Sandbox spoke cannot bypass inspection to DATA | Effective route, security policy, flow log, test |
| OBJ-10 threat model | At least three hypotheses have corresponding controls and tests | Threat table and reviewer confirmation |

### 9.2. Do Not Write Overly Generic “No Errors” Criteria

If a test times out, you cannot yet conclude the firewall is blocking it. The server might not be running or the route might not exist. Therefore, a **negative test PASS** requires:

1. Source and destination are properly in scope.
2. Test traffic reached the control point that must evaluate it.
3. The DENY rule/policy is confirmed by corresponding logs/counters/traces.
4. No other path within test scope bypasses it.
5. Timestamp, target service state, and configuration are recorded.

A **positive test PASS** must show the legitimate application works, not merely that a TCP port is open. If the objective is DNS, verify DNS application responses; if the objective is HTTPS, verify TLS and endpoint health.

### 9.3. Three Incomplete Conclusion Types

- **FAIL:** policy-violating behavior is proven.
- **INCONCLUSIVE:** insufficient data or sensors have not proven the path.
- **NOT RUN:** not executed due to missing tools, wrong timeframe, or out-of-scope.

Do not turn NOT RUN into PASS when a feature is missing, nor call a FAIL result security completion just because the lab “ran”.

## 10. Traffic Matrix and Minimum Test Suite

### 10.1. Target Flow Matrix

| Source | Destination | Service | Expected | Objective |
|---|---|---|---|---|
| USER-01 | APP-01 | HTTPS TCP/443 | ALLOW | OBJ-02 |
| USER-01 | DB-01 | TCP/5432 | DENY | OBJ-01/02 |
| APP-01 | DB-01 | TCP/5432 | Conditional ALLOW | OBJ-02 |
| GUEST-01 | MGMT-01 | SSH TCP/22 | DENY | OBJ-01/02 |
| BASTION-01 | MGMT-01 | SSH TCP/22 | ALLOW + appropriate auth | OBJ-02/07 |
| USER-01 | DNS-01 | DNS UDP/TCP 53 | ALLOW | OBJ-03 |
| GUEST-01 | APP-01 | HTTPS TCP/443 | Default DENY unless excepted | OBJ-02 |
| VPN-CLIENT approved role | BASTION-01 | Approved services | ALLOW | OBJ-06 |
| VPN-CLIENT unapproved role | MGMT-01 | SSH TCP/22 | DENY | OBJ-06 |
| USER-01 | ADMIN/MGMT | Other management ports | DENY | OBJ-02 |
| CLOUD-APP sandbox | APP-01 | HTTPS TCP/443 | Per extended architecture | OBJ-09 |
| Unlisted sources | Sensitive zones | Any service | Default DENY | OBJ-01/02 |

A network **ALLOW** to SSH does not mean the user has login permission. The SSH/AAA system must control user permissions separately; the matrix should state both network and application layers when needed.

### 10.2. Repeatable Test ID Suite

| Test ID | Test-Level Operation | Expected | Evidence |
|---|---|---|---|
| LAB-01 | Inspect IPs/routes and zones of all VMs | Matches inventory | E-IP |
| LAB-02 | USER-01 accesses APP-01:443 | TCP/TLS and health OK | E-APP, E-FW |
| LAB-03 | USER-01 attempts one connection to DB-01:5432 | FW DENY on exact rule | E-FW, E-CLIENT |
| LAB-04 | GUEST-01 attempts MGMT-01:22 | FW DENY on exact rule | E-FW, E-MGMT |
| LAB-05 | BASTION-01 to MGMT-01:22 | Network allow, auth properly controlled | E-FW, E-AAA |
| LAB-06 | USER-01 queries lab name from DNS-01 over UDP/53 | Resolver responds validly | E-DNS |
| LAB-07 | USER-01 queries lab name from DNS-01 over TCP/53 | Resolver responds validly | E-DNS |
| LAB-08 | Ingest synthetic logs with alerts and benign logs | Detector classifies as expected | E-SIEM |
| LAB-09 | Repeat LAB-02 and LAB-04 after changing a lab rule | Does not break ALLOW and DENY | E-REG |
| LAB-10 | Review IPv6 routes or document absence of IPv6 | No unevaluated bypass path | E-IPV6 |
| LAB-11 | Check log collector health/ingest | Logs arrive on time, no silent failure | E-LOG |
| LAB-12 | Practice rolling back an experimental rule | Restores initial policy and retests | E-CHANGE |

For cases without a corresponding VM yet, mark **NOT RUN** or adjust scope through approval; do not spontaneously create additional sources/destinations outside scope.

## 11. Visibility, Evidence, and Blind Spots

### 11.1. Designing Evidence from the Start

| Source | Fields to Save | What It Proves | Limitations |
|---|---|---|---|
| Client test output | Timestamp, target IP, port, result | How the application sees the connection | Timeout does not prove firewall DENY |
| Firewall traffic log | Original/translated 5-tuple, zone, rule, action, session | Policy processed a specific flow | ALLOW does not prove server replied |
| APP-01 log | Request, status, client identity per architecture | Application received and processed request | Proxy/NAT may alter source IP |
| DNS-01 log | Client, QNAME, QTYPE, RCODE, answer | Resolver saw query and result | Cache, DoH/DoT, or out-of-scope DNS |
| EDR/host log | Process, user, socket, action | Ties activity to host/process | Agent may miss logs |
| IDS/NDR/SIEM | Rule/alert ID, confidence, event time | Detector generated alert | Alert does not prove successful exploitation |
| PCAP | Packets/flows at capture point | Verifies timing, TCP flags, addresses | Sees only capture point; TLS can encrypt payload |
| Change log | Rule name, before/after, modifier | Reproduces change | Does not guarantee behavior if untested |

**The evidence manifest** must record Test ID, source, collector, UTC event window, collection time, filters, checksums if files exist, and storage location. Do not fabricate hashes. PCAPs or logs containing sensitive payloads must have restricted access permissions.

### 11.2. Timestamps and Their Impact on Conclusions

Three timestamps must not be conflated:

- **Event time:** when the event occurred on the client/firewall/DNS.
- **Ingest time:** when the collector/SIEM received the data.
- **Observation time:** when the learner saw and recorded the result.

If logs are delayed by 90 seconds, that **does not automatically mean** the detector took 90 seconds to detect after logs arrived. Definitions must be stated and NTP synchronization verified.

### 11.3. Common Blind Spots

- After SNAT, the address seen at the server differs from the real source IP.
- DNS resolver caching prevents queries from appearing at the expected capture point.
- DoH/DoT and TLS encrypt content that network sensors cannot see.
- Two workloads in the same subnet can communicate without traversing the L3 firewall.
- IPv6 or split-tunnel VPN takes a different path from IPv4.
- NetFlow/sensor sampling causes log flow counts to differ from request counts.
- Stale session state keeps connections working after rule changes.
- Firewall logging is disabled or rules lack logging enabled.

The test suite must detect or **explicitly document** blind spots affecting the objectives to avoid overreaching conclusions.

## 12. Designing Minimal Tools and Resources

### 12.1. Selecting Tools by Role

| Need | Tool Categories Usable | Selection Rules |
|---|---|---|
| Running VMs and virtual networks | Hypervisor, virtual switch, container network for appropriate purpose | Must support isolation and snapshots |
| Segmentation policy | Virtual firewall/lab router, host firewall | Has rule lookup, ALLOW/DENY logging, config export |
| Functional testing | curl, nc, dig, legitimate clients | Generates low traffic, matches protocol in Test ID |
| Reading packets | tcpdump, Wireshark, tshark | Narrow capture, authorized, clear capture point |
| IDS/IPS/NDR | Lab sensor or replay engine and alert parser | Can simulate logs, no dangerous payloads needed |
| Logging/SIEM | Syslog collector, dashboard, log parser | Standard timestamps, stores raw evidence |
| Identity/VPN | VPN gateway and mock AAA/IdP if in scope | Dedicated lab accounts, do not mix real credentials |
| Wi-Fi | Lab emulator/controller or authorized dedicated AP | Do not broadcast SSIDs that collide with real networks |
| Cloud | Sandbox account with budget guardrails | IAM, tagging, private routing, and egress limits |

Only put tools into **must-have** if they serve a mandatory Test ID. For example, you do not need a large SIEM to start if syslog can be stored and correlated in one small VM; you do not need a cloud account to learn VLAN and firewall logic.

### 12.2. Lab Sizing in Three Tiers

| Tier | Components | Core Capabilities | Limitations |
|---|---|---|---|
| **L0 — Offline analysis** | Synthetic PCAP/logs, diagrams, policy tables | Indicator recognition, log reading, test plan writing | Does not prove live network control |
| **L1 — Core isolated lab** | Firewall, USER, GUEST, APP/MGMT, DNS, and logs | Reachability, allow/deny, positive/negative tests | Little or no VPN, cloud, Wi-Fi |
| **L2 — Extended lab** | Adds VPN, IDS/IPS, DATA, NAC/Wi-Fi, cloud sandbox | Correlation, identity, hybrid, incident response | Needs more resources, stricter ROE/monitoring |

Build **L0 → L1 → L2** with acceptance milestones. If L1 has not proven boundaries, adding L2 increases variables and makes root causes harder to find.

## 13. Phased Lab Build Plan

### 13.1. Phase A — Design and Assumption Checking

- Finalize Must/Should/Could objectives, Test IDs, and definitions of done.
- Create inventory, IP plan, zone/route/virtual switch diagrams, traffic flows, and logging.
- Verify the host does not bridge to out-of-scope networks.
- Confirm approver, timeframe, tools, and stop conditions.
- Calculate minimum resources, snapshots, log storage, and management path.

**Gate A:** documentation is sufficient for someone else to understand who tests what without guessing.

### 13.2. Phase B — Network and Base Services Initialization

- Create required zones/vSwitches and VMs.
- Assign IPs/gateways/DNS and prove each host belongs to the correct network.
- Verify no NAT/bridge/route leads to real out-of-scope networks.
- Create a web health service, an internal DNS service, and a logging system.
- Enable time sync, verify log ingest and recovery management path.
- Take a clean snapshot.

**Gate B:** lab services operate and topology evidence exists, with no out-of-scope connectivity.

### 13.3. Phase C — Baseline Establishment

- Record current rule/route configuration, default policy, and firewall version.
- Test connections that must ALLOW before applying policies that could disrupt them.
- Check DNS, web, logging, and process/port listeners on VMs.
- Record latency, test timing, packet flows, and log quality as needed.
- Separate baseline conditions from post-policy-change conditions.

**Gate C:** sufficient data to interpret changes; do not conclude false FAIL because a target service was not running.

### 13.4. Phase D — Policy Application and Testing

- Configure firewall/VLAN/VRF/ACL according to the reviewed matrix.
- Run one case at a time, recording Test ID and time window.
- For negative tests, check the DENY rule at the exact boundary, not just timeout results.
- For positive tests, check service health and target logs.
- If IDS/IPS is present, use labeled synthetic telemetry and a benign control group.
- Record results, errors/blind spots, and decisions to fix or defer.

**Gate D:** clear PASS/FAIL/INCONCLUSIVE results, no unauthorized scope expansion.

### 13.5. Phase E — Regression, Teardown, and Summary

- Repeat key cases after an intentional rule or route change.
- Practice snapshot restore/rollback in the lab.
- Collect logs, PCAPs, and policy exports, ensuring evidence is stored under access control.
- Stop traffic, delete temporary credentials, and destroy cloud resources if created.
- Verify host/vSwitch has no leftover temporary bridges or routes.
- Write the report: objectives–execution–evidence–lessons learned–remaining risks.

**Gate E:** lab can be safely restored or torn down; report accurately reflects what was and was not tested.

## 14. Examples of Initial Verification Read Operations

The examples below are strictly for **authorized lab environments** and focus on observation; they are not attack commands. Substitute addresses according to the lab inventory and restrict testing per ROE.

### 14.1. Verify Addresses and Routes on a Linux Lab Machine

~~~bash
ip -br address
ip route
ip route get 10.88.30.10
ip route get 10.88.90.11
ip -s link show
~~~

These commands show IPs, interfaces, expected routes, and link statistics, but **do not prove** the firewall allowed or blocked packets. They must be correlated with firewall logs and the destination.

### 14.2. Test Exactly One Permitted TCP Port

~~~bash
# LAB-02: from USER-01 to APP-01 in the isolated network
nc -vz -w 3 10.88.30.10 443

# LAB-04: from GUEST-01 to MGMT-01, approved negative test
nc -vz -w 3 10.88.90.11 22
~~~

To verify application HTTPS with a hostname managed by lab DNS:

~~~bash
curl -v --connect-timeout 3 --max-time 10 \
  --resolve app.lab.example:443:10.88.30.10 \
  https://app.lab.example/health
~~~

If using an internal CA certificate, configure the trust store or supply the appropriate CA; avoid skipping TLS verification just to get a PASS result. The health endpoint must be deployed by the lab owner with expected output clearly documented.

### 14.3. Test Internal DNS

~~~bash
dig @10.88.60.53 app.lab.example A +tries=1 +time=2
dig +tcp @10.88.60.53 app.lab.example A +tries=1 +time=2
~~~

Confirm DNS01 is configured with the correct zone and records. DNS returning NXDOMAIN is not necessarily a network error: it can be a valid answer for a non-existent name, though it will FAIL a test requiring a specific IP.

### 14.4. Read Collected PCAPs

~~~bash
sha256sum /path/to/lab-02.pcapng
capinfos /path/to/lab-02.pcapng
tshark -r /path/to/lab-02.pcapng -q -z conv,tcp
~~~

When capture is permitted, filter only the necessary host/port/time window and include a stop mechanism. Do not store full user contents or secret files in PCAPs just to “have more data”. With encrypted TLS, PCAP does not display HTTP payload by default.

### 14.5. PowerShell When Using Windows VMs

~~~powershell
Get-NetIPAddress -AddressFamily IPv4
Get-NetRoute -AddressFamily IPv4
Test-NetConnection -ComputerName 10.88.30.10 -Port 443
~~~

Network results only describe addresses/ports at execution time. Any control conclusion still requires rule and evidence at the firewall/service.

## 15. Change Management, Recovery, and Failure Scenarios

### 15.1. Preparations Before Modifying Policy

- Have firewall config backups, IP plan, and VM snapshots.
- Have console/out-of-band access to fix routing errors without relying on the network being changed.
- Have a working **baseline test**, at least one positive test and one negative test.
- Know which rule will change, owner, expected impact, and start/end time.
- Have undo commands or actions suitable for the exact tool in use.
- Do not push lab configs to production using shared automation credentials.
- Do not leave test rules open indefinitely or without an owner.

### 15.2. Sample Rollback Scenario

**Scenario:** after separating USER/APP and setting default deny, USER-01 cannot reach APP-01:443.

**Handling steps:**

1. Stop new tests and record the error timestamp.
2. Check address, gateway, route, DNS, APP-01 listener, and firewall rule match.
3. Determine whether it is a wrong DENY rule, wrong return path, NAT, or failed APP-01 service.
4. If impact exceeds acceptable bounds, revert **only the lab change** via verified snapshot/backup.
5. Re-run LAB-02 to verify APP works and LAB-04 to ensure GUEST still cannot reach MGMT.
6. Record root cause, evidence, and decision to continue or defer the objective.

Do not fix errors by turning on ALLOW ANY-ANY across all zones before understanding the issue. That may make the application look “healthy” while destroying the segmentation objective.

### 15.3. Response When Out-of-Lab Connectivity Leakage Is Detected

This is a **critical stop condition**. The practitioner must stop generating traffic, inspect virtual switches/bridges/NAT/routes, and notify the owner of any affected system. Do not generate more traffic to “test how far it reaches”, and do not hide logs. Only resume after verifying the environment is back within authorized scope.

## 16. Risk Management and Resource Limits

### 16.1. Sample Risk Register

| Risk ID | Risk | Relative Likelihood/Impact | Mitigation | Owner |
|---|---|---|---|---|
| R-01 | VM accidentally bridged to real network | Low/High | Use internal vSwitch, review NIC/route, stop test if wrong | Lab owner |
| R-02 | No firewall logs for negative tests | Medium/Medium | Enable logging on lab rules, bounded PCAP, pre-test | Security tester |
| R-03 | Insufficient RAM/CPU causes sensor failure | Medium/Medium | Start with L0/L1, limit VM count and logs | Lab operator |
| R-04 | Wrong DNS or clock causes false test FAIL | Medium/Low–Medium | Time sync, verify zone and baseline | DNS/operator |
| R-05 | Rule edit locks out management path | Medium/Medium | Console, snapshot, small changes and rollback | Firewall owner |
| R-06 | Capture collects unnecessary data | Low/Medium | Narrow filters, retention, read permissions, synthetic data | Evidence owner |
| R-07 | Cloud sandbox incurs unexpected cost | Medium/Medium | Budget alerts, quota/tagging, teardown check | Cloud owner |
| R-08 | Learners expand scope mid-session | High/Medium | Scope freeze, change requests and approvals | Exercise lead |
| R-09 | Missing evidence yet marked PASS | Medium/High | Mandatory evidence criteria, independent reviewer | Evaluator |
| R-10 | Tests mix into production or real SOC events | Low/High | EXERCISE tag, lab isolation, notify proper channels | Lab owner |

This is a qualitative assessment for the lesson; each team must adjust likelihood, impact, and owners to the real environment. Risks can be mitigated, transferred, accepted with justification, or avoided by removing the feature from scope.

### 16.2. Resource Estimation

An illustrative schedule for an L1 lab might be:

| Milestone | Tasks | Deliverable |
|---|---|---|
| Session 1 | Charter, SMART objectives, inventory, threat table | Reviewed Scope v1 |
| Session 2 | Topology, network isolation, DNS, and APP | Diagrams and baseline |
| Session 3 | Firewall policy, logging, test traffic | Test matrix run 1 |
| Session 4 | IDS/NDR replay, triage, and evidence | Detection/ticket exercise |
| Session 5 | Regression, rollback, report, and review | Report + action tracker |

This is **not a mandatory estimate**; larger labs may need more, while those with prebuilt environments may reduce duration. Do not accelerate schedules by skipping isolation, access control, or rollback checks.

## 17. Role Assignment and Team Governance

### 17.1. Suggested Roles

| Role | Primary Decision / Responsibility | Deliverable |
|---|---|---|
| Lab owner / instructor | Locks scope, ROE, stop conditions, and resources | Charter and approval |
| Network architect | Topology, IP/VLAN/VRF, routes, firewall placement | Diagrams and IP plan |
| Security tester | Test matrix, test methodology, log evidence | Test runs and conclusions |
| Operator/NOC | Sensor health, connectivity, snapshots, support | Baseline and runbooks |
| SOC analyst / evaluator | Alert interpretation and false positive classification | Detection/ticket evaluation |
| Service owner | App/DNS/DB health and functional impact | Positive test acceptance |
| Evidence custodian | Log/PCAP storage, access permissions, and checksums | Evidence manifest |

For a personal lab, one person may wear multiple hats, yet you should still record **who approves changes**, **who evaluates results**, and **who confirms safety**. In shared labs, avoid letting the tester alter pass criteria after seeing a FAIL result.

### 17.2. Periodic Scope Change Management

Any proposal to add assets, subnets, techniques, Internet/cloud connectivity, or administrative accounts must include:

1. Reason tied to a specific learning objective or security requirement.
2. Impact on ROE, threat model, risk, and timebox.
3. Changes to Test IDs/expected/evidence and inventory.
4. Lab owner approval.
5. Updated rollback/teardown plan.

If resources are insufficient, place the proposal into the **backlog** for a future session; do not silently edit scope.

## 18. Complete Lab Charter Template

This is a content template usable as a project initiation document. It **does not replace** the lesson metadata file and is not a directly deployable configuration.

~~~yaml
lab:
  id: NS-LAB-001
  title: "Network security foundational lab"
  module: SECURITY_NETWORK_SECURITY
  language: vi
  owner: "Designated lab owner"
  state: proposed

purpose:
  - "Practice protecting inter-zone traffic"
  - "Measure firewall rule effectiveness and visibility"
  - "Distinguish security events from operational faults"

objectives:
  must:
    - id: OBJ-01
      description: "Segment USER/APP/GUEST/MGMT/SHARED per IP plan"
      evidence: "topology, interfaces, routes"
    - id: OBJ-02
      description: "Allow USER->APP:443, block GUEST->MGMT:22"
      evidence: "client test, firewall rule/action, server health"
    - id: OBJ-03
      description: "Lab resolver answers and logs DNS queries"
      evidence: "DNS response, resolver event"
    - id: OBJ-04
      description: "Correlate logs across sources by Test ID and UTC"
      evidence: "evidence manifest, log records"
  optional:
    - OBJ-05
    - OBJ-06
    - OBJ-08
    - OBJ-09

scope:
  networks:
    - "10.88.10.0/24 USER"
    - "10.88.20.0/24 GUEST"
    - "10.88.30.0/24 APP"
    - "10.88.40.0/24 DATA"
    - "10.88.60.0/24 SHARED"
    - "10.88.90.0/24 MGMT"
    - "10.88.91.0/24 ADMIN"
  assets:
    - FW-LAB
    - USER-01
    - GUEST-01
    - APP-01
    - MGMT-01
    - DNS-01
    - LOG-01
  excluded:
    - "Production, external third-party networks"
    - "Real credentials or production data"
    - "Malware execution, persistence, exfiltration"
    - "Broad scanning, flood or denial of service"

rules_of_engagement:
  lab_only: true
  network_mode: "isolated/internal; no unapproved bridge"
  allowed: "Narrow traffic tests, lab policy changes, log analysis"
  stop_conditions:
    - "Traffic appears outside authorized lab"
    - "Unexpected impact on host or shared infrastructure"
    - "Loss of safe management/rollback path"
  test_window: "Approved by owner before execution"
  approval: "Pending"
  rollback: "Restore verified snapshot/config"

verification:
  required_tests:
    - LAB-01
    - LAB-02
    - LAB-03
    - LAB-04
    - LAB-06
    - LAB-07
    - LAB-09
    - LAB-11
  result_values:
    - PASS
    - FAIL
    - INCONCLUSIVE
    - NOT_RUN
  acceptance: "Required tests evidenced; all exceptions documented"
  artifacts:
    - topology
    - scope_register
    - threat_model
    - test_matrix
    - evidence_manifest
    - final_report
~~~

**Note:** text fields such as approval/test_window are only placeholders to record decisions. Do not treat “Pending” or a YAML description as actual approval.

## 19. End-to-End Walkthrough Scenario

### 19.1. Initial Requirement

“A class wants to build a lab to verify the firewall prevents users from accessing the management zone while still allowing internal HTTPS services. Time is limited, with only one machine capable of running a few VMs.”

**Poor design:** immediately building VPN, cloud, Wi-Fi controller, a large SIEM, IDS/IPS, DNS, a container cluster, and adding attack scenarios without diagrams or Test IDs.

**Verifiable design:**

1. Select **Must**: OBJ-01, OBJ-02, OBJ-04; DNS OBJ-03 if serving lab hostnames.
2. Select minimal assets: firewall, USER client, GUEST client, APP web server, MGMT SSH server, and log collector; DNS/log roles may be combined if resources are constrained while preserving boundaries.
3. Identify risks: USER/GUEST accessing MGMT, firewall route bypass, missing logs for proof.
4. Draw network isolation and confirm no bridging to real adapters.
5. Build matrix: USER → APP:443 ALLOW, GUEST → MGMT:22 DENY, BASTION → MGMT:22 ALLOW if bastion exists.
6. Run one positive test and one negative test; correlate client output, firewall log, and server state.
7. Save results, change one lab rule, run regression, and perform rollback.
8. Close session with a report: what was proven, what was not tested, resource limits, and next-session work.

### 19.2. Illustrative Result Example

This table is a **simulated scenario**, not execution results from a real environment.

| Test ID | Expected | Observed | Decision |
|---|---|---|---|
| LAB-01 | VMs in correct zones | Interfaces and routes match inventory | PASS |
| LAB-02 | USER → APP:443 ALLOW | TCP/TLS succeeded, HTTP 200, FW ALLOW | PASS |
| LAB-04 | GUEST → MGMT:22 DENY | Timeout, but firewall lacks corresponding log/capture | INCONCLUSIVE |
| LAB-06 | DNS query returns result | Resolver returned correct A record and has query log | PASS |
| LAB-09 | No loss of function after rule change | APP still works, negative MGMT test not yet repeated | INCONCLUSIVE |
| LAB-11 | Stable log ingest | Syslog arrived late due to clock mismatch | FAIL |

An important lesson here: **LAB-04 cannot PASS merely because of a timeout**. You must verify whether packets reached the firewall, matched the DENY rule, or failed due to missing listener/route. LAB-09 also has not achieved full regression because the negative test was not repeated.

### 19.3. Valid Scope Modification

If significant time is spent fixing the log collector, the team may request permission to **defer IDS/NDR** and retain mandatory objectives for firewall, DNS, and basic logging. Do not change mandatory criteria after seeing a FAIL result and report “100% success” without documenting exceptions.

## 20. Results Report and Mandatory Fields

### 20.1. Final Lab Report Structure

1. **Executive summary:** objectives, what was verified, remaining risks.
2. **Scope and ROE:** in-scope, exclusions, approvals, and accepted changes.
3. **Topology and inventory:** network zone diagram, IP plan, asset owners, tools.
4. **Threat model:** hypotheses, boundaries, controls, and priorities.
5. **Test matrix:** Test ID, expected, actual, result, and test conditions.
6. **Evidence:** firewall/DNS/app/IDS logs, captures, timestamps, hashes, and sources.
7. **Analysis:** why PASS/FAIL/INCONCLUSIVE, false positives, blind spots.
8. **Operations:** change log, rollback, impact, environment errors, and recovery.
9. **Conclusion:** objectives met/unmet, remaining work, and retest.
10. **Appendix:** version details, redacted configs, technical notes.

### 20.2. Evidence Manifest and Test Result Template

~~~text
LAB REPORT: NS-LAB-001
RUN ID: RUN-001
TEST ID: LAB-04
EXPECTED: GUEST-01 -> MGMT-01 TCP/22 = DENY
ACTUAL: Client connection timeout
FIREWALL RULE: not yet confirmed
EVIDENCE:
  E-CLIENT-04: client output, time UTC
  E-FW-04: no matching firewall log found in current query
LIMITATION:
  Destination listener status not verified
  Ingress packet path not confirmed
RESULT: INCONCLUSIVE
NEXT ACTION:
  Verify source zone, service listener, firewall ingress
  Capture narrow flow in authorized test window
OWNER: Lab network tester
~~~

Why the report must be specific: the reviewer must know **what was observed, what cannot yet be concluded, and how to reproduce it**. Do not use vague terms like “secure”, “bug-free”, or “hackers blocked” when only a few lab flows were tested.

## 21. Acceptance Criteria, Stop Points, and Evaluation

### 21.1. A Quality Charter Must Have

- **Clear objectives:** at least three requirements with Test IDs and evidence, unambiguous.
- **Bounded:** exact assets/subnets/time windows and forbidden activities known.
- **Safe:** no routing outside the lab, uses synthetic data, authorized, with stop conditions.
- **Feasible:** infrastructure has sufficient resources for Must requirements and separate phases for expansion.
- **Measurable:** PASS/FAIL/INCONCLUSIVE/NOT RUN are defined.
- **Reproducible:** topology, versions, policies, logs, and re-run instructions saved.
- **Recoverable:** snapshots, console, rollback, and teardown exist.
- **Accountable:** owner, approver, reviewer, and evaluation time are known.

### 21.2. 100-Point Rubric

| Category | Max Points | Grading Criteria |
|---|---:|---|
| SMART objectives and priorities | 20 | Objectives tied to needs, with pass criteria |
| In-scope/out-of-scope/ROE | 20 | Asset, technique, authority, and stop limits clear |
| Topology, trust zones, inventory | 15 | Diagram matches IP plan and paths |
| Threat/control/test mapping | 15 | Traceability between risks, policies, and Test IDs |
| Evidence and acceptance criteria | 15 | Distinguishes PASS/FAIL/INCONCLUSIVE, clear log sources |
| Feasibility, risk, rollback | 10 | Timebox, dependencies, snapshot, stop condition |
| Coherent charter/report | 5 | Others can reproduce and review |
| **Total** | **100** | Do not award high score if ROE is violated |

**Non-compensable condition:** operating outside permitted scope, touching production, or causing uncontrolled impact must be handled per safety regulations, even if the write-up and other tools are correct.

## 22. Self-Check Questions

### Question 1 — Which objective is truly measurable?

A. “Understand all of network security.”  
B. “Install every popular tool.”  
C. “In a lab with two zones, create one positive and one negative test, save policy logs and application results for evaluation.”  
D. “Seeing no alerts means the system is secure.”

**Answer:** C. Because it specifies the environment, behavior, evidence, and test result. The other options lack scope and measurement criteria.

### Question 2 — Can a negative test be called PASS if the client times out?

**Hint:** Not automatically. You must prove the request reached the intended firewall/rule or control point that blocked it; a timeout could be caused by routing, a stopped server, or a host firewall.

### Question 3 — Is it necessary to use cloud and Wi-Fi in the very first lab?

**Hint:** No. Technologies are only included when they serve mandatory objectives, with sufficient resources, permissions, and evidence. They can be split into expansion phases.

### Question 4 — Is a VM in `10.88.10.0/24` automatically permitted for testing?

**Hint:** No. A private address does not imply permission to test. You must verify it is a lab-owned VM, designated in scope, and not routed to real systems.

### Question 5 — If the IDS alerts correctly after ingesting replayed logs, has it been proven that the live firewall blocks attacks?

**Hint:** No. That verifies the detector/parser against replay data. Scoped traffic testing and separate firewall evidence are required to prove enforcement.

### Question 6 — Should a requirement to “pre-create 20 subnets for the future” be put into L1 scope?

**Hint:** Not necessary if it does not serve current objectives. Distinguish IP plan scalability from the actual subnets that must be built, managed, and tested.

### Question 7 — When is a scope change valid?

**Hint:** When there is a reason tied to objectives, updated inventory/ROE/risk/tests/evidence, owner approval, and a rollback plan; it should not be quietly expanded mid-session.

### Question 8 — Are acceptance criteria and learning objectives the same?

**Hint:** They are related but different. A system may FAIL a control while the learner still achieves investigative mastery if they identify the exact root cause and evidence; the report must clearly record both axes.

## 23. Scope Lock Checklist Before Building the Lab

- [ ] Specific learning and control objectives defined, with accompanying Test IDs.
- [ ] Each Must objective has PASS criteria and minimum evidence.
- [ ] In-scope list includes assets, IPs, zones, protocols, services, activities, and timeframe.
- [ ] Out-of-scope list explicitly states production, third parties, real data, and dangerous activities.
- [ ] ROE specifies owners, approvals, permitted operations, and stop conditions.
- [ ] Lab topology and virtual switches/bridges/NAT reviewed to ensure isolation.
- [ ] Asset inventory exists with permissions/credentials separated from production.
- [ ] Trust boundaries and threat hypotheses tied to clear controls/tests.
- [ ] Traffic matrix includes both positive and negative tests and return directions when needed.
- [ ] Tools chosen based on needed evidence, not merely wanting to install them.
- [ ] Logs/PCAP/SIEM/DNS have timestamps, IDs, and appropriate storage permissions.
- [ ] Network/service baseline exists, distinguishing environment faults from policy errors.
- [ ] Dependencies, risks, and resource limits have assigned owners.
- [ ] Snapshots, management path, and rollback/teardown verified.
- [ ] Plan exists to handle FAIL, INCONCLUSIVE, and NOT RUN without distorting the report.
- [ ] Extended objectives (VPN, Wi-Fi, cloud, or IDS/IPS) prioritized and phased if needed.
- [ ] Final report includes charter, topology, test matrix, evidence, results, and lessons learned.
- [ ] No traffic or access crosses outside the authorized environment.

**Conclusion:** setting objectives and scope is the step of designing the **verifiability** of a network security lab project. A right-sized, well-isolated lab with a clear evidence matrix usually teaches more than a large system where no one knows precisely what was verified. When objectives, boundaries, tests, observational data, and acceptance criteria are aligned from the start, learners have a solid foundation to progress safely, systematically, and repeatably into segmentation, firewalls, VPN, DNS, IDS/IPS, Wi-Fi, and cloud labs.
