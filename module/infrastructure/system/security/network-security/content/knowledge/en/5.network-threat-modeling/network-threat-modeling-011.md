# Abuse Cases and Misuse Cases in Network Threat Modeling

**Abuse cases** and **misuse cases** help network design teams view a system from the standpoint of potentially harmful behaviors rather than solely proper operation. For example, the business requirement "employees connect over VPN to access internal applications" describes intended behavior. The security question is: *If a VPN account is hijacked, or a legitimate user tries to reach the management network outside their duties, what happens?*

In secure network architecture, these scenarios expose weaknesses in VLAN segmentation, ACLs/firewalls, VPNs, DNS, DHCP, Wi-Fi, IDS/IPS, and cloud connectivity paths. The most valuable outcome is not a story about an attack, but **verifiable protection requirements**: who can do what, across which boundary, what gets denied, which signals are monitored, and how the system must respond.

## 1. From Normal Use Cases to Unwanted Behaviors

### 1.1. Use Case, Misuse Case, and Abuse Case

| Concept | Core question | Network-related example |
| --- | --- | --- |
| **Use case** | What does a legitimate user or component need to accomplish? | Employee logs into VPN to access HR app per assigned permissions. |
| **Misuse case** | How might a permitted function, privilege, or flow be misused? | Legitimate VPN user attempts to access management range unneeded for their job. |
| **Abuse case** | How might a malicious actor exploit the system for harm? | Attacker controlling a guest-VLAN device emits rogue DHCP replies steering others to attacker-controlled DNS. |

In security literature and practitioner teams, **misuse case** and **abuse case** are sometimes used almost interchangeably. A helpful working convention for this lesson is:

- *Misuse case* emphasizes **how a legitimate feature or privilege is used improperly**, whether deliberately, negligently, or via a compromised account.
- *Abuse case* emphasizes **harmful objectives and adversarial behavior**, typically framed from an attacker's perspective.

This is a **working convention**, not a terminology boundary enforced uniformly across all organizations. An event can be described either way; pick the framing that clarifies security requirements. Do not treat every user mistake as an attack, and do not infer malicious intent from a single network alert alone.

### 1.2. Why Add "Bad Flows"?

Functional design documents typically state "VPN enables remote access," "DHCP auto-assigns IPs," "DNS resolves names," and "firewalls control flows." Those statements leave key questions unanswered:

- Who is barred from using the function, and how does the system recognize them?
- Do granted privileges exceed required job scope, network scope, or time windows?
- If inputs are malformed, identities stolen, or network components spoofed, how does the system reject them?
- Will IDS/IPS, logs, and operations detect noteworthy events?
- Does a single control failure lead straight to critical assets, or do additional defense layers remain?

Misuse/abuse cases expose **paths from behavior to impact**, guiding defense in depth rather than placing one security appliance and assuming everything is safe.

## 2. Modeling Context: Sample Enterprise Network

Suppose an enterprise has office employees, guest Wi-Fi, remote administrators, and cloud-hosted application services.

```mermaid
flowchart LR
    Guest["Guest devices\nWi-Fi / VLAN 30"]
    Staff["Employee machines\nVLAN 10"]
    VPN["Remote users\nVPN"]
    FW["Firewall / ACL\nFlow control"]
    App["Internal apps\nVLAN 20"]
    Mgmt["Management net\nVLAN 99"]
    DNS["Internal\nDNS / DHCP"]
    Cloud["Cloud apps\nover protected link"]
    Monitor["Logs, NetFlow,\nIDS/IPS, SIEM"]
    Guest --> FW
    Staff --> FW
    VPN --> FW
    FW --> App
    FW --> Mgmt
    FW --> DNS
    FW --> Cloud
    FW -. events .-> Monitor
    DNS -. events .-> Monitor
    VPN -. events .-> Monitor
```

*This diagram is a logical model. Actual placement of DHCP relays, APs, L2/L3 switches, VPN appliances, and IDS depends on infrastructure; not all intra-VLAN traffic necessarily traverses a firewall.*

Assume the following intended policies:

| Flow | Intended policy |
| --- | --- |
| Employees → internal apps | Permit required application services after authentication and authorization. |
| VPN users → work apps | Permit only role-aligned networks and ports, with strong authentication. |
| Guest Wi-Fi → Internet | Permit per policy; isolate from employee, server, and management networks. |
| IoT devices → control servers | Permit only essential flows; block unapproved lateral access. |
| Administrators → VLAN 99 | Only from approved admin sources, with authentication and logging. |
| Clients → valid DNS/DHCP | Use designated infrastructure; detect unauthorized reply sources. |
| Internal network → cloud services | Enforce routing controls, service identity, encryption, and monitoring. |

**Trust boundaries** mark where trust levels shift: Internet → VPN gateway, guest Wi-Fi → internal network, workstation port → DHCP infrastructure, application network → management network, corporate network → cloud resources. A boundary is not merely a line on a drawing; it is where authentication, authorization, traffic filtering, and visibility rules must apply.

To start, list assets to protect: credentials, application servers, management systems, configuration secrets, DNS/DHCP, customer data, routing tables, and service availability. Identify each asset's owner, valid flows, and impact if confidentiality, integrity, or availability is violated.

## 3. How to Build a Misuse/Abuse Case

A strong scenario must be **specific, traceable on the network diagram, and convertible into tests**. Each case should cover these fields:

| Field | What to answer |
| --- | --- |
| **ID and name** | Case identifier and title of the unwanted behavior? |
| **Related use case** | Which legitimate function or flow is being misused/abused? |
| **Actor and capability** | Insider, guest device, hijacked account, or third party? What privileges do they hold? |
| **Target asset / goal** | What outcome does the actor seek; which asset is impacted? |
| **Preconditions** | Which VLAN, account, or network connectivity is required? |
| **Entry point and trust boundary** | Which protocol/port/path is used; which trust zones are crossed? |
| **Main flow and variants** | High-level event sequence to impact; where does the chain stop if controls work? |
| **Impact** | Confidentiality loss, data corruption, disruption, takeover, or segmentation breach? |
| **Preventive controls** | Which access policy, MFA, segmentation, filter, or protocol safeguard cuts the path? |
| **Detection signals** | Which logs, flows, alerts, metrics, or correlations can be observed? |
| **Response and recovery** | Who handles it, what gets isolated, and how is service restored? |
| **Acceptance test** | What must be measured or observed to confirm controls meet requirements? |
| **Assumptions, owner, residual risk** | Model scope, accountable owner, and unresolved gaps. |

A concise pattern for writing a case:

> **When** [actor with specific capability/precondition] **attempts** [action via entry point], **then** [one or more trust boundaries risk being crossed], **leading to** [impact on asset]. **The system must** [block/limit behavior], **record** [evidence], **and enable testing** [observable outcome].

Avoid vague statements like "hacker breaks into network," "network gets attacked," or "use firewall to stay safe." Those lack conditions, flows, assets, and verification criteria.

### 3.1. Team Workflow

1. **Pick a normal use case.** E.g., "employee connects over VPN to internal apps."
2. **Trace data flows.** Record client location, gateways, VPN concentrators, firewalls, apps, DNS, and log sources.
3. **Mark trust boundaries.** Pay special attention to VPN termination, inter-VLAN paths, and cloud links.
4. **Define actors and assumptions.** Assign only evidence-backed capabilities: valid account, device on guest Wi-Fi, granted admin rights, etc.
5. **State the unwanted goal.** E.g., "reach management network from user VPN."
6. **Describe the behavioral path.** Identify mechanisms/weaknesses, actor's desired outcome, and controls along the path.
7. **Propose controls + detection signals.** Link requirements to enforceable points and observation sources.
8. **Prioritize, write tests, and assign owners.** Record assumptions/residual risk; review whenever designs change.

### 3.2. A Bad Flow Has Multiple Stop Points

```mermaid
flowchart TD
    A["Actor with valid VPN account"]
    B["Logs in via VPN gateway"]
    C{"Auth and MFA valid?"}
    D["Deny, log event"]
    E["Holds VPN session"]
    F{"Role-based ACL permits\nmanagement network access?"}
    G["Block at VLAN/zone boundary\nand write deny log"]
    H["Access management system\nif authorized"]
    I["Monitor and correlate\nsource, identity, timestamp"]
    A --> B --> C
    C -- No --> D
    C -- Yes --> E --> F
    F -- No --> G --> I
    F -- Yes --> H --> I
```

A successful account login **does not** prove every post-login flow is permitted. The critical gate lies in **role-based authorization and segmentation at access boundaries**, paired with logs proving denies/allows.

## 4. Sample Misuse Case: VPN Privileges Used Beyond Scope

### MC-01 — VPN User Accesses Management Network Outside Role

**Legitimate use case:** customer support staff connect to VPN to use the support system in VLAN 20.

**Actor:** user with valid credentials and MFA; could also be a session hijacked post-authentication. **Do not assume** a valid login implies malicious user intent.

**Preconditions:** VPN is established; firewall has overly broad rules or VPN pushes routes to VLAN 99; target devices have management services listening.

**Unwanted flow:**

1. User establishes a VPN session normally to reach work systems.
2. User or software on the device uses available network routes to contact management services in VLAN 99.
3. If ACLs allow all VPN traffic into internal networks, the session reaches management endpoints outside the user's role.
4. If the target endpoint also has weak authorization, risk escalates to configuration tampering or sensitive data access.

**Impact:** bypasses network privilege boundaries, expands attack surface, risks config alteration on critical gear.

**Security requirements:**

- Enforce VPN access by role group, device identity, and permitted applications; default **deny** policy between user VPN zone and VLAN 99.
- Only approved jump hosts/bastions or dedicated management networks may reach management services.
- Management systems enforce independent authentication and log accounts and actions; never rely on ACLs as the sole layer.
- Firewall/VPN logs must correlate session source, timestamp, destination, and allow/deny decisions; SIEM detects unexpected access attempts.

**Acceptance test:** using a standard-employee test account, log into VPN and run an **authorized** connectivity check to a test management port. Expected outcome is **deny with log**, while work app access succeeds. Using a test admin account from an approved admin source, confirm authorized paths remain unaffected.

**Residual risk:** malware on endpoints, misconfigured in-app privileges, or stolen admin accounts still require separate controls (endpoint management, PAM, session monitoring).

## 5. Sample Abuse Case: Spoofing DHCP and DNS Sources

### AC-01 — Device on Guest VLAN Attempts Unauthorized Network Parameter Injection

**Legitimate use case:** guest devices join Wi-Fi, receive IP/DNS/gateway settings from enterprise-managed DHCP, and reach the Internet inside an isolated zone.

**Actor:** an untrusted device sharing the relevant broadcast domain with clients. **Explicit assumption:** the device can emit Layer 2 DHCP traffic; if client isolation and switch policies already separate hosts, this path may be blocked early.

**Preconditions:** access switch/AP allows DHCP server replies from client ports or lacks appropriate trust enforcement; new hosts join or renew leases.

**Conceptual adversarial flow:**

1. Client device broadcasts a DHCP configuration request.
2. An unauthorized device attempts to inject a reply carrying bogus DNS or gateway parameters.
3. If the client accepts the untrusted configuration, name resolution or portions of traffic can flow through unapproved infrastructure.
4. Users experience errors, land on fake services, or risk traffic observation/redirection depending on end-to-end encryption and authentication.

**Impact:** violates network configuration integrity, disrupts access, risks DNS/traffic redirection.

**Preventive and mitigating controls:**

- Enable **DHCP snooping** on supporting infrastructure; client ports are *untrusted*, allowing server replies only from approved ports/paths.
- Properly configure trusted ports for DHCP servers/relays; verify Option 82 handling and DHCP relay behavior per product.
- Enable client isolation, isolate guest VLANs, and add ACLs blocking unneeded internal access; govern allowed devices.
- Monitor DHCP server identifiers, client-received IP/DNS/gateway parameters, and detect unlisted responders.
- For DNS, use trusted resolvers and app-appropriate protections; protect endpoints with certificate-validating TLS wherever possible.

**Detection:** multiple DHCP offers from unfamiliar sources, clients receiving unusual DNS/gateways, DHCP snooping alerts, unexpected DHCP options, spikes in resolution errors, or connections to off-policy resolvers.

**Acceptance test:** in an isolated lab VLAN, run an **authorized** test DHCP responder on an untrusted port to verify rogue replies are dropped and logged while legitimate DHCP continues leasing correctly. Do not test on production segments without defined test scope and rollback plans.

**Residual risk:** switches/APs lacking DHCP snooping, wrong trust configs, hosts using static IP/DNS, or non-DHCP attack vectors require complementary controls.

## 6. Sample Abuse Case: Abusing VPN Login

### AC-02 — Account Brute-Force or Reused Leaked Credentials

**Legitimate use case:** remote users authenticate to VPN to access role-appropriate apps.

**Actor:** external Internet actor with no initial access; may hold username lists, passwords leaked from other services, or public identity data.

**Preconditions:** VPN gateway exposes login publicly; brute-force controls, anomaly detection, or MFA are ineffective.

**Adversarial flow:** actor attempts authentication using unauthorized credentials; if login succeeds, the session accesses networks allowed by VPN policy. Risk grows if accounts hold broad rights and device posture is unchecked.

**Impact:** unauthorized remote portal entry, data exposure risk, and lateral movement to internal systems.

**Protection requirements:**

- Enforce risk-appropriate MFA, preferring phishing-resistant methods where feasible; protect keys/sessions and account recovery flows.
- Rate-limit and mitigate bulk login attempts; avoid lockout policies that disrupt masses of legitimate accounts.
- Separate VPN zone from management network; enforce least privilege per role/device, timeouts, and session controls.
- Correlate VPN/IdP logs: failure counts, account spread, access sources, time/device/geo anomalies, and success following failure bursts.
- Maintain procedures to lock sessions, revoke tokens, verify users, and investigate endpoints on takeover indicators.

**Acceptance test:** use test accounts to confirm brute-force throttling, rejection when missing MFA, session revocation, and alert generation. Bound test rates/windows to avoid affecting real users. Record evidence: logs, timestamps, access statuses, and alert IDs.

## 7. Extended Misuse/Abuse Cases in Network Defense

These scenarios can enter the analysis backlog, tailored to your actual diagram:

| ID | Case | Asset and boundary | Priority controls | Measurable indicators |
| --- | --- | --- | --- | --- |
| MC-02 | Admin alters firewall rule beyond approved change scope | Policy integrity, management net → app zone | RBAC, change approval, config-as-code, audit logs, drift detection | Rule edit without ticket, policy drift, unusual destination/port widening |
| AC-03 | Guest network device tries reaching internal services | Guest Wi-Fi → app/management VLANs | Client isolation, deny ACLs, zone segmentation, NAC where feasible | Blocked flows, cross-VLAN access outside baseline |
| AC-04 | Compromised device uses DNS for off-policy exchanges | Endpoint → external resolver/DNS | DNS egress policy, internal resolvers, query analytics, endpoint least privilege | Unusual domains, off-baseline query cadence, NXDOMAIN spikes; investigate before concluding |
| AC-05 | Rogue Wi-Fi AP lures users into connecting | User device → untrusted network | WPA2/3-Enterprise where suitable, RADIUS cert verification, MDM, network guidance | Unlisted BSSID/SSID, network switch events, cert validation failures |
| AC-06 | Cloud resource accidentally opens admin port to Internet | Internet → cloud VM/bastion/service | Minimal security groups/NSGs, CSPM, IaC review, private endpoints, periodic checks | Public rule detected, cloud configuration drift, cloud flow logs |
| AC-07 | VLAN device floods DHCP requests to exhaust pool | Access port → DHCP infrastructure | DHCP snooping rate limits if supported, pool monitoring, NAC, sensible subnetting | Sudden pool utilization spike, per-port request surge, many new client identifiers |

**Log evaluation note:** an indicator like rising NXDOMAIN or failed logins can stem from operational bugs. Confirm a case only after corroborating additional sources, identities, timing, and context.

## 8. Connecting to STRIDE, Attack Trees, and Defense Layers

Misuse/abuse cases tell **concrete scenarios**. STRIDE provides prompting questions to discover threat categories; attack trees map conditions or paths toward an objective. The three tools complement rather than replace each other.

| STRIDE | Network environment question | Related cases |
| --- | --- | --- |
| **S — Spoofing** | Can an endpoint, DHCP/DNS, AP, or VPN identity be impersonated? | AC-01, AC-02, AC-05 |
| **T — Tampering** | Can ACLs, routes, or server configs be modified without authorization? | MC-02, AC-01 |
| **R — Repudiation** | Can the actor and changes be traced during an incident? | MC-02, MC-01 |
| **I — Information Disclosure** | Which flows cross trust zones or leak data? | MC-01, AC-03, AC-04 |
| **D — Denial of Service** | Can pools be exhausted, VPNs overloaded, or service paths severed? | AC-07 |
| **E — Elevation of Privilege** | Can network or system privileges expand beyond role? | MC-01, MC-02 |

Example goal-oriented attack tree:

```mermaid
flowchart TD
    G["Undesired goal:\nReach management net from untrusted zone"]
    A["Path A: overly broad VPN rights"]
    B["Path B: wrong inter-VLAN ACL"]
    C["Path C: exposed cloud admin path"]
    A1["VPN account/session reachable"]
    A2["VPN → management rule permits"]
    B1["Client on untrusted VLAN"]
    B2["Missing deny at boundary"]
    C1["Management endpoint exposed"]
    C2["Weak identity/source policy"]
    G --> A
    G --> B
    G --> C
    A --> A1
    A --> A2
    B --> B1
    B --> B2
    C --> C1
    C --> C2
```

These branches denote **potential paths**, and conditions within each branch must be evaluated together. More complete trees can represent AND/OR gates, probabilities, dependencies, and corresponding controls. When logging a case, always state **preconditions** and avoid claiming a path is feasible without verifying infrastructure.

From STRIDE and attack trees, designers must move to enforceable defense layers: segmentation and least privilege, firewalls/ACLs, VPN/IdP, DNS/DHCP/Wi-Fi protection, IDS/IPS, flow/log observability, configuration governance, and incident response.

## 9. Prioritizing Cases by Risk, Not Story Appeal

Not every imaginable scenario warrants simultaneous engineering work. Simple scoring helps **order discussions**, without treating scores as absolute attack probabilities.

| Factor | Low (1) | Medium (3) | High (5) |
| --- | --- | --- | --- |
| **Likelihood (L)** | Preconditions hard to meet; multiple verified controls | Some feasible paths, though uncommon | Exposed entry point, easy conditions, weak/missing controls |
| **Impact (I)** | Localized impact, simple recovery | Disrupts one service or user group | Critical system, sensitive data, widespread/hard recovery |

Example convention **R = L × I**, from 1 to 25:

- **1–5:** low; log and review periodically.
- **6–12:** medium; schedule remediation with an owner.
- **13–25:** high; prioritize early remediation and verification.

These thresholds are **illustrative examples**. Organizations may use custom risk matrices, different scales, or mandatory compliance rules regardless of low scores.

| Sample case | L | I | R | Supporting assumptions |
| --- | ---: | ---: | ---: | --- |
| MC-01: User VPN to VLAN 99 | 3 | 5 | **15** | Broad rules seen, though target management still requires auth |
| AC-01: Rogue DHCP in guest VLAN | 3 | 4 | **12** | Some switches lack DHCP snooping enabled |
| AC-02: VPN login abuse | 4 | 5 | **20** | Public VPN portal; some accounts lack strong MFA |
| AC-06: Public cloud admin port | 2 | 5 | **10** | Periodic config scans; no current exposure observed |

These scores **do not reflect any real enterprise**. They show how to bind assumptions to ratings so peers can challenge them. After deploying controls, re-assess **residual risk** with config/test evidence.

## 10. Turning Cases into Security Requirements and Tests

A case only delivers value when tied to design changes and acceptance outcomes. Track **prevention**, **detection**, and **response**:

| Case | Security requirement | Acceptance test / pass criterion | Operational evidence |
| --- | --- | --- | --- |
| MC-01 | User VPN cannot reach management VLAN; only admin group via bastion authorized | Regular test account denied at admin target; dedicated admin via bastion works | Rule version, VPN session, firewall deny/allow logs |
| AC-01 | Drop DHCP replies from untrusted ports | Rogue DHCP from lab untrusted port blocked; client still leases from valid server | DHCP snooping counters/logs, client lease details |
| AC-02 | MFA and anomalous auth attempt throttling | Session lacking MFA denied; controlled test triggers monitoring signal; revoked session invalidated | IdP/VPN auth logs, alert ID, session audit |
| AC-03 | Guest Wi-Fi cannot reach internal systems | Guest client reaches only policy-approved targets; denied on internal VLANs | ACL/firewall logs, reachability results |
| AC-06 | No public cloud admin ports outside exception list | Policy scan catches non-compliant rule; fix config and re-verify | IaC diff, CSPM finding, cloud audit/flow logs |

**Sound verification sequence:**

1. Confirm **design and test scope**: subnets, test accounts, target assets, timing, approver.
2. Verify **proper blocking**: prohibited actions fail.
3. Verify **proper allowing**: normal use cases still work; avoid declaring safety when everything was accidentally severed.
4. Verify **proper detection**: signals appear in logs within acceptable latency and carry sufficient investigative detail.
5. Verify **handling and recovery**: on-call staff know what to do, with runbooks and rollback capability.
6. Archive **evidence and residual risk**: policy version, test results, owner, next re-test date.

You do not need disruptive acts or unauthorized access to verify scenarios. Use isolated labs, test accounts/devices, rule/config checks, or authorized SIEM event simulations.

### 10.1. Structured Case Record Example

This structure fits backlogs or control docs; **it is not directly runnable network device configuration**.

```yaml
id: MC-01
title: "VPN user accesses management network outside role"
type: misuse_case
related_use_case: "Employee accesses internal apps over VPN"
actor: "Valid VPN user or hijacked session"
entry_point: "VPN gateway"
trust_boundary: "User-VPN zone -> Management VLAN"
target_asset: "Network device management interface"
preconditions:
  - "Authenticated VPN session"
  - "Missing or misconfigured role-based ACL"
undesired_outcome: "Unauthorized access to management service"
controls:
  preventive:
    - "Default-deny ACL between user VPN and management VLAN"
    - "Bastion and separate authentication for management"
  detective:
    - "Firewall deny logs with VPN session identity"
  response:
    - "Review permissions, isolate session on abuse indicators"
acceptance_test:
  input: "Test VPN account without management role"
  expected: "Denied with audit log; authorized apps remain reachable"
owner: "Network and security team"
status: "Needs verification in test environment"
```

Records should link to **risk IDs**, design requirements, firewall/IaC changes, tests, results, and alerts. In ticketing systems, store only necessary details—never paste passwords, tokens, or infrastructure secrets into docs.

## 11. Scenario-Based Design Practice

**Scenario:** An enterprise adds an IoT network for cameras and sensors on VLAN 50. These devices need to send data to a processing server in VLAN 20, while admins configure them via a bastion. Guest Wi-Fi is on VLAN 30, and standard VPN users do not need direct access to IoT.

The design team can create three cases:

**Case A — Misuse:** an operator account authorized to configure cameras uses its rights to change parameters outside approved process. Risk originates from **privilege scope and action traceability**. Controls include RBAC, change approval, baseline configs, admin audit logs, and periodic reconciliation.

**Case B — Abuse:** an untrusted device on the guest VLAN tries contacting cameras or IoT management ports directly. Primary boundary is **VLAN 30 → VLAN 50**. Requirements are default deny and logging attempts to prohibited services; tests use a test client and a simulated IoT target.

**Case C — Abuse:** a compromised camera tries using its own network privileges to contact services off the approved list. Boundary is **IoT → other internal networks/Internet**. Controls should include egress allowlists, policy-enforced DNS, firmware governance, segmentation, flow monitoring, and device isolation plans.

**Key point:** "Blocking guest Wi-Fi from IoT" is insufficient when IoT devices themselves are compromised or admin accounts are misused. A useful threat model spans multiple actors and traffic directions, mapping defense layers to each.

## 12. Common Mistakes When Writing Misuse/Abuse Cases

| Mistake | Why it hinders protection | How to fix |
| --- | --- | --- |
| Writing vague "hacked by attacker" | Fails to specify asset, entry point, or conditions | State actor, capability, protocol/zone, and unwanted outcome |
| Treating every misuse as malicious | Easily mislabels operator errors as attacks | Distinguish behavior, impact, and certainty about intent |
| Modeling only Internet → internal | Misses same-VLAN devices, admins, and VPN/cloud paths | Examine internal, north–south, east–west, and cloud boundaries |
| Specifying blocks without detection | When controls fail, investigation signals are missing | Specify logs, flows, metrics, alert conditions, and owners |
| Testing only blocked flows | Risks breaking legitimate use cases unnoticed | Include positive tests for authorized functionality |
| Treating IDS/IPS as sufficient proof | IDS can miss, false-alarm, or fail to inspect encrypted traffic | Corroborate with identity, endpoint, firewall, DNS, and flow logs |
| Writing dozens of cases unprioritized | Operations struggles to decide what to fix first | Assess risk, lock scope, assign owners, and set due dates |
| Failing to update on architecture shifts | Old cases miss new links, cloud services, or permission edits | Tie reviews to VPN, firewall, VLAN, DNS, and SaaS/IaC changes |

## 13. Checklist for Marking a Case Ready for Implementation

Before closing a case during design, reviewers should be able to confirm:

- [ ] Asset, legitimate use case, actor, and unwanted goal are clear.
- [ ] Preconditions and assumptions are documented without asserting unverified capabilities.
- [ ] Entry points, VLANs/zones, and trust boundaries appear on the diagram.
- [ ] Impacts on **confidentiality, integrity, and availability** are evaluated.
- [ ] At least one preventive control and a feasible detection method exist.
- [ ] Enforcing devices/systems and corroborating log sources are identified.
- [ ] Tests cover both prohibited and legitimate flows with concrete measurement criteria.
- [ ] Owner, assumption-based priority, residual risk, and review trigger/date are assigned.
- [ ] Testing is bounded to authorized environments and operational scopes.

## 14. Summary

**Use cases** state what the system must permit; **misuse/abuse cases** expose behaviors needing prevention or containment. In network threat modeling, each scenario should connect **actor → entry point → trust boundary → asset → impact → controls → acceptance tests**.

While distinguishing the two labels helps structure writing, precision around preconditions, network flows, and evidence matters far more than terminology. When a case yields clear ACL/VPN/DNS/DHCP/Wi-Fi policies, monitorable signals, and verifiable acceptance criteria, it becomes practical input for building secure network architecture.
