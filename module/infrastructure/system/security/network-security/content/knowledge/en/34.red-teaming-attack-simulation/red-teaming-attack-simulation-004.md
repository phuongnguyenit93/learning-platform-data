# Simulating Initial Access via Network Paths

## 1. What Is Initial Access and Why Simulate It?

**Initial access** is the stage where an adversary establishes an initial entry point into a target environment—for example, through a public-facing application, remote access service, or third-party connection. In MITRE ATT&CK, this corresponds to tactic **TA0001 – Initial Access**. This initial entry point might be a login session, access to an internal service, or an execution position inside the target environment. It does not automatically grant lateral movement, administrative privileges, or data access.

Within the **SECURITY_NETWORK_SECURITY** module, this lesson ties initial access simulation to network defensive layers: segmentation and firewalls decide entry paths; VPNs and authentication decide who gets remote access; WAFs, IDS/IPS, and traffic monitoring provide detection signals; and DNS, wireless networks, and cloud infrastructure introduce additional exposure surfaces requiring control. The goal is not merely asking "is the network path open?" but identifying **realistic entry paths, protective conditions, monitoring traces, and defensive responses**.

This lesson guides simulation inside an **authorized lab or a red team exercise with clear Rules of Engagement**, using canary services and test accounts to validate security hypotheses. The examples avoid real vulnerability exploitation, bulk password guessing, or taking over unallocated systems.

After completing this lesson, learners can:

1. Describe initial access chains based on network paths and trust boundaries.
2. Formulate simulation hypotheses from public-facing services, VPNs, and cloud/third-party interconnect points.
3. Design safe tests with measurable success criteria, stop points, and verifiable evidence.
4. Distinguish **reachability**, **authenticated access**, **unauthorized access**, and **foothold**.
5. Correlate firewalls, WAFs, DNS, VPNs, IdPs, IDS/IPS, endpoints, and SIEM to evaluate detection/response.
6. Write finding reports including impact, evidence limitations, and retest steps.

## 2. Distinguishing Levels of Access

Many exercises report "initial access achieved" simply because a TCP port responded. That phrasing distorts risk assessment.

| Level | Observation | Valid Conclusion | Cannot Yet Conclude |
| --- | --- | --- | --- |
| **1. Exposure** | DNS or config shows a public domain/IP | There is a published surface to review | Service is actually reachable and vulnerable |
| **2. Reachability** | TCP/TLS handshake or HTTP request to target receives a response | Path reaches the corresponding service/layer | Authentication bypassed or privileges gained |
| **3. Authorized access** | Valid test account logs in with intended privileges | Login flow operates per assigned policy | Unauthorized access exists |
| **4. Policy bypass / unauthorized access** | In lab, a session holds privileges beyond expected policy with independent evidence | Control gap exists under test conditions | Automatic full system privilege or real data access |
| **5. Controlled foothold** | Simulated environment intentionally creates a bounded session/foothold per scenario | Detection and response paths for "assumed foothold" can be tested | Foothold resulted from a real vulnerability outside test environment |

In particular, **HTTP 200**, **port 443 open**, **VPN gateway reachable**, or **WAF passing a benign request** is evidence at the connectivity/application layer only. To prove *unauthorized initial access*, the exercise must demonstrate out-of-policy access using factual evidence within the authorized scope. If using an **assumed foothold** to test monitoring, explicitly report it as a pre-built condition.

## 3. Modeling Initial Access Across Network Paths

A system may have multiple entryways. What matters is mapping traffic flows and control enforcement points rather than merely listing vulnerabilities.

```mermaid
flowchart LR
    RT["Approved red team probe"] --> DNS["DNS / CDN / Reverse proxy"]
    DNS --> WAF["WAF / Internet Firewall"]
    WAF --> WEB["Public app in DMZ"]
    RT --> VPN["VPN / ZTNA Gateway"]
    VPN --> IDP["IdP / MFA / Device posture"]
    IDP --> MGMT["Privileged access zone"]
    WEB --> APP["Protected internal app"]
    MGMT --> APP
    APP -.-> DB["Data zone"]
    SOC["SOC / SIEM / IDS-IPS"] -. "Monitors entry points" .-> WAF
    SOC -. "Correlates sessions & identity" .-> VPN
```

The diagram shows potential routes; it does **not** mean an Internet probe should reach APP or DB. Segmentation policies may forbid subsequent hops—this is precisely what must be verified.

### 3.1 Common Entry Paths

| Path | Hypothetical Scenario | Defensive Controls | Permitted Simulation |
| --- | --- | --- | --- |
| Public-facing application | Misconfiguration or flaw in Internet-facing web/API | WAF, patch management, API gateway, reverse proxy, host controls | Send canary request to lab endpoint; verify telemetry and response |
| Remote service | Overly permissive VPN, VDI, RDP gateway, or SSH bastion | MFA, IdP, device posture policies, source restrictions, RBAC | Test login with test account and approved posture conditions |
| Valid accounts | An identity holds broader privileges than required | IdP, RBAC, conditional access, PAM | Compare privileges of two simulated accounts against an allow/deny matrix |
| Trusted relationship | Vendor or partner connection with dedicated entry path | VPN/peering, segmentation, time-bound access, vendor logs | Use sandbox model to test scope of partner role permissions |
| Cloud public endpoint | Exposed load balancer, API, service, or cloud management port | SG/NACL, cloud firewall, identity policy, private endpoint | Cross-check configs and test lab endpoint with low-rate traffic |
| Wi-Fi/network edge | Guest-network user or misassigned VLAN sees internal services | NAC/802.1X, guest isolation, firewall, DNS segmentation | Test ALLOW/DENY flows from test device on exact SSID/VLAN |

Relevant MITRE ATT&CK examples include **T1190 – Exploit Public-Facing Application**, **T1133 – External Remote Services**, **T1078 – Valid Accounts**, and **T1199 – Trusted Relationship**. These are labels to describe hypotheses and tie to defensive intelligence; a single scenario may map to multiple labels, and labels never replace behavioral evidence.

### 3.2 Dependencies That Alter Paths Beyond the Diagram

- **DNS and CDN:** FQDNs may point to a CDN/WAF while the origin has a different IP. Test both external-to-published-address and proxy-to-origin flows within approved scope.
- **IPv4 and IPv6:** IPv4 firewall policies do not cover IPv6; dual-stack hostnames can lead probes down a different path.
- **NAT and load balancers:** Source IP/port observed by the server may be translated. Correlate request IDs, sessions, and NAT records.
- **VPN/ZTNA:** group policies, MFA, and device posture can route one user into different segments.
- **Cloud and hybrid:** peering, transit gateways, private endpoints, and site-to-site VPNs create network paths outside traditional perimeters.
- **Host firewall/EDR:** network-layer reachability does not imply the application or endpoint will allow execution.

## 4. Rules of Engagement for the Exercise

Red teaming operates under **explicit scope and verification goals**. Before generating traffic, agree on:

| Category | Required Content |
| --- | --- |
| Intent | Risk hypothesis and defensive controls under test |
| Assets | Hostnames/IPs, subnets, lab accounts, zones, and permitted endpoints |
| Methods | Approved requests/logins/canaries and prohibited behaviors |
| Time window | UTC start/end times, operator, and SOC/on-call contacts |
| Limits | Low rate, short timeouts, bandwidth caps, zero production load |
| Data | Synthetic data only; never collect real passwords, user tokens, or customer data |
| Emergency stop | Halt on resource anomalies, unexpected behavior, or service impact |
| Evidence | Client and control logs, run IDs, UTC timestamps, storage method, access permissions |
| Coordination | Announced purple-team mode or covert red-team mode within approved scope |

**Lab scope example** for this lesson:

- External probe: `192.0.2.50` (documentation IP block).
- Web ingress: `portal.example.test` resolving to `198.51.100.20`.
- VPN/ZTNA lab: `access.example.test` resolving to `198.51.100.30`.
- APP network: `10.20.20.0/24`; DATA: `10.20.30.0/24`, existing only inside the simulated environment.
- Test accounts: `rt-web-user` and `rt-vpn-user` with least privilege, immediately revocable.
- All events tagged `exercise_id=RT-004`; no public external systems outside the lab.

Ranges `192.0.2.0/24`, `198.51.100.0/24`, and `.test` domains are reserved for documentation examples. For hands-on practice, replace them with assigned lab hosts and verify domains resolve solely to the test environment.

## 5. Designing Scenarios by Hypothesis, Evidence, and Objective

An exercise needs at least **positive cases**, **negative cases**, and **controls**. Never test only what operators expect to succeed easily.

| ID | Scenario | Expected | Primary Evidence |
| --- | --- | --- | --- |
| IA-01 | Internet probe sends benign request to published web canary | ALLOW to canary; WAF and web logs recorded | Request ID + HTTP response + WAF/access log |
| IA-02 | Internet probe tries unpublished lab management port | DENY or unreachable per policy | Client observation + firewall/edge log + control check |
| IA-03 | Lab VPN account with valid MFA and compliant device logs in | ALLOW into restricted test zone | IdP sign-in + VPN session + route/ACL |
| IA-04 | Same account lacking MFA or posture requirement in lab | DENY per policy | IdP deny reason + VPN/session telemetry |
| IA-05 | Account inside APP zone tries reaching prohibited DATA service | DENY at APP→DATA boundary | Firewall/flow logs + destination logs |
| IA-06 | SOC receives labeled simulated initial-access events from lab source | Detected and triaged accurately, not confused with real incident | SIEM alert, triage, detection latency |

**Hypothesis IA-01:** "The public HTTPS path to the canary endpoint is an allowed flow; systems must capture enough trace data to distinguish test traffic from unknown traffic." A web `200` response is not exploitation success—it is success in **verifying ingress and visibility**.

**Hypothesis IA-04:** "A VPN connection failing authentication policies must not establish a network session." If the IdP denies yet a tunnel still receives internal routes, that is a finding requiring investigation. Seeing a login page is not proof that policy enforcement works.

### 5.1 Test Case Template

```yaml
id: IA-04
exercise_id: RT-004
scenario: "Verify MFA / posture enforcement on lab VPN"
source_zone: EXTERNAL_TEST
destination: access.example.test
test_identity: rt-vpn-user
expected: deny_without_required_condition
allowed_actions:
  - "Attempt login per approved test account procedure"
  - "Observe session state, policy, and telemetry"
evidence:
  - "IdP sign-in log"
  - "VPN/ZTNA session event"
  - "Client result"
  - "Gateway policy decision"
stop_conditions:
  - "Out-of-scope device or account"
  - "Lab service instability"
  - "Real data encountered"
```

This is a planning description format, not a live configuration for VPNs, IdPs, or firewalls.

## 6. Hands-On Scenario A: Public-Facing Web Entry Point

### 6.1 Preparing the Test Entry Point

In the lab, operations creates a **read-only canary endpoint**, e.g., `GET /lab/canary/RT-004`, returning static data without running commands, requiring secrets, or querying a DB. The reverse proxy and app log the `exercise_id` or test header into access-controlled logs.

Before running, confirm:

1. The canary web service is deployed in the lab with proper DNS and TLS for the domain.
2. Expected states of WAF/CDN, firewall, and load balancer are documented.
3. The SOC knows the time window and event identifier format if the exercise is announced.
4. Probes run from an external network matching the scenario, not from the same VLAN as the web server.

### 6.2 Low-Level Connectivity Checks

The following commands are strictly for assigned lab hosts and services:

```bash
# Check hostname and lab DNS path
getent ahosts portal.example.test

# Inspect TLS/HTTP headers with short timeout
curl -I --connect-timeout 3 --max-time 8 https://portal.example.test/

# Send one canary request correlatable across log layers
curl -i --connect-timeout 3 --max-time 8 -H 'X-Exercise-ID: RT-004-IA-01' https://portal.example.test/lab/canary/RT-004
```

From Windows, verify the initial TCP layer:

```powershell
# Run on approved test machine
Test-NetConnection portal.example.test -Port 443
```

`curl` and `Test-NetConnection` do **not** prove initial access gained any privileges. They merely provide a starting baseline to inspect entry policies, TLS quality, and traffic logging.

**Interpreting outcomes:**

- `200 OK` from canary: endpoint received the request as configured; verify proxy/WAF/web app logs.
- `301/302`: redirect present; confirm destination stays within scope and TLS remains valid.
- `401/403`: request likely reached the reverse proxy, WAF, or app, yet lacked authorization; identify which layer made the decision.
- `404`: could be wrong endpoint or gateway routing; never assume segmentation blocked it.
- `timeout`: could stem from ACLs, routing, DNS, server outage, or asymmetric return path; verify with network logs.

### 6.3 Correlating Ingress Telemetry

```mermaid
sequenceDiagram
    participant P as Lab probe
    participant E as Edge WAF / Proxy
    participant A as Web canary
    participant S as SIEM / SOC
    P->>E: GET /lab/canary/RT-004 + X-Exercise-ID
    E->>A: Forward if policy allows
    A-->>E: Static response + Request-ID
    E-->>P: HTTP response
    E-->>S: Access/WAF rule log
    A-->>S: Web access log
    Note over S: Correlate exercise_id, request_id, source, & timestamp
```

**Simulated** event sample, not a live production log:

```json
{
  "timestamp_utc": "2026-11-28T07:20:01Z",
  "exercise_id": "RT-004",
  "scenario": "IA-01",
  "src_ip": "192.0.2.50",
  "dst_service": "portal.example.test",
  "http_method": "GET",
  "path": "/lab/canary/RT-004",
  "edge_action": "allow",
  "http_status": 200,
  "request_id": "lab-rt004-0001"
}
```

Record hostname, SNI, destination IP, source IP **as seen by each control**, policy/rule ID, request ID, and UTC interval. Behind a CDN or NAT, `src_ip` at the backend may be the proxy IP. The `X-Forwarded-For` header is trustworthy only when set and normalized by a proxy within the trust domain; never treat user-supplied headers as authoritative source evidence.

### 6.4 Checking Unexpected Direct Paths

If architecture requires traffic to pass through the WAF before reaching the web server, the network team must verify direct Internet access to the origin is blocked. Verify via **route/config/flow logs** and a bounded probe against an **approved lab origin**, never by guessing origin IPs of real systems. This checks against control bypass. If the origin accepts out-of-policy direct traffic, report a **control bypass**, without automatically claiming system compromise.

## 7. Hands-On Scenario B: Initial Access via VPN/ZTNA

Remote access typically involves three distinct checkpoints: **user authentication**, **session condition checks** (MFA, device posture, source, risk score), and **post-connect network permissions**. Simulations must evaluate all three.

### 7.1 Two Roles, Three Cases

Pre-provision in the test environment:

- `rt-vpn-user`: low-privilege account seeing only one lab app per policy.
- `rt-vpn-admin`: simulated admin account used strictly by authorized testers and never in production.
- One compliant test device posture and one intentionally non-compliant sandbox posture state.

| Case | Identity / Condition | Expected | Verification |
| --- | --- | --- | --- |
| VPN-A | Test user + valid MFA + compliant device | Session granted with restricted routes/apps | IdP success, VPN session, accurate ACL |
| VPN-B | Test user missing MFA/posture requirement | Denied network access | IdP deny, VPN no session/no internal route |
| VPN-C | Test user with valid session connecting to unauthorized DATA zone | Blocked by segmentation | Firewall deny, zero DATA sessions at destination |

No MFA bypass techniques or VPN gateway exploits are needed to verify these goals. For VPN-B, operators should adjust **test account/device posture state** through legitimate lab admin controls, then run the standard login flow. Never perform repeated password attempts that could trigger lockouts or skew security metrics.

### 7.2 Evidence Must Tie to the Same Session

Expected observation sequence:

```mermaid
flowchart TD
    A["Client submits lab login"] --> B["IdP: password, MFA, device"]
    B --> C{"Policy allows?"}
    C -->|No| D["Deny + log reason; no internal route"]
    C -->|Yes| E["VPN/ZTNA creates bounded session"]
    E --> F["Firewall/SG enforces access by zone & identity"]
    F --> G{"Access to lab app?"}
    G -->|Authorized| H["ALLOW + app log"]
    G -->|Unauthorized| I["DENY + control log"]
```

Record `session_id` or equivalent identifier, policy version, device, UTC timestamp, and granted network privileges. Two sessions sharing the same username under different device postures may receive different policies. An IdP success event does not prove network reachability to DATA is open; run segmentation tests from **inside that exact session** and check logs.

### 7.3 Verifying Blocks on Out-of-Scope Access

Inside the approved VPN session, run a simple TCP check toward a **lab port on the DENY matrix**, e.g.:

```bash
# Run only from lab VPN client per test case VPN-C
nc -vz -w 3 10.20.30.10 5432
```

If it times out, do not automatically assume the firewall blocked it properly: verify the expected control and run a positive control check toward DATA from an authorized source. If the connection succeeds contrary to policy, **stop at TCP evidence**, do not use DB credentials or query data; report a segmentation/authorization flaw requiring remediation.

## 8. Hands-On Scenario C: "Simulated Foothold" Traces for the SOC

IA-01 measures visibility; VPN-A/B/C measure enforcement. To train monitoring **after an initial access event**, the exercise team can simulate via **log fixtures** or a pre-installed canary agent in the lab. Distinguish simulated behavior from real vulnerabilities.

Example of a controlled simulation sequence:

| Timestamp (UTC) | Simulated Event | Evidence Layer | Expected SOC Signal |
| --- | --- | --- | --- |
| 07:30:00 | Canary request arrives at web ingress | WAF/access log | Entry point identified |
| 07:30:04 | Valid test identity session created | IdP/VPN/session log | Principal linked to IP and policy |
| 07:30:08 | "Simulated foothold" fixture injected into SIEM or lab agent | Test harness/endpoint log | Simulation data distinguished from real incident |
| 07:30:12 | Test session connects out-of-policy to DATA and is blocked | Firewall/flow log | Initial access context correlated with deny |
| 07:31:00 | SOC logs, triages, and classifies | Case/ticket log | Sufficient evidence, accurate priority |

There is **no need** to deploy remote-control payloads or establish persistence to rehearse this goal. Emit synthetic log events carrying an **exercise_id**, test source, and explicit schema conventions. When the SIEM ingests synthetic events, tag `simulation=true` to separate them from native telemetry and note which alerts were "triggered by simulated data."

### 8.1 Blue Team Tasks

The blue team must answer:

1. Which entry point received the request? Was there WAF bypass or an unintended admin path?
2. Which account and device were involved? Did MFA, posture, or policy deny apply?
3. Is there evidence of privilege escalation, out-of-scope connections, or real config changes?
4. Do WAF, IdP, VPN, firewall, endpoint, and DNS logs correlate on the same timestamp/session?
5. Assuming "foothold established," which playbook creates the ticket, checks blast radius, restricts the session, and preserves evidence?
6. Were simulated events accurately identified so no false production incident was declared?

### 8.2 Safe Response Procedure If a Real Incident Occurs Mid-Exercise

If suspicious events appear that do not belong to the test action list, pause the exercise, notify designated operations contacts, and handle via the incident response process. Never delete logs or reset devices before agreeing on evidence preservation. This stop rule prevents mixing simulated traffic with a real attack.

## 9. Collecting and Correlating Data Across Layers

The red team evaluates **observed entry points**, while the purple team uses the same timeline to uncover detection gaps. Common data sources:

| Telemetry Source | Fields to Collect | Defensive Question |
| --- | --- | --- |
| DNS resolver | FQDN, A/AAAA records, client, resolver, timestamp | Which IP did the client pick; is split-horizon DNS active? |
| CDN/WAF/API gateway | HTTP method, route, action, rule ID, request ID, SNI, status | Which layer did the request hit and how was it handled? |
| Firewall/NGFW | Zone, 5-tuple, NAT tuple, action, rule, session, interface | Did ingress and return paths follow policy? |
| VPN/ZTNA | Identity, role, assigned IP, device posture, tunnel/session ID | Which session was granted and which networks were reachable? |
| Identity provider | Account, MFA result, conditional access, sign-in outcome | What authentication steps did the user complete? |
| IDS/IPS/NDR | Alert, flow metadata, sensor location, confidence | Did the system see and classify test traffic? |
| Web/app/endpoint | Request ID, status, auth principal, event ID, workload | Did traffic actually reach the app or agent? |
| Cloud flow logs | Interface, source/destination, port, accept/reject, timestamp | What traces appear in security groups/NACLs/routes? |
| SIEM/case system | Correlation, alert time, acknowledgement, triage, case ID | Was detection timely and handling evidence-based? |

Synchronize devices via a trusted time source; store UTC with timezone/offset and known clock drift. Logs may experience lag, sampling, or omit payloads. Never rely on a single `ACCEPT` line in a flow log to declare successful application access.

### 9.1 Bounded Packet Inspection in the Lab

When authorized to capture packets, use brief captures on the exact interface to verify handshakes and paths. For example:

```bash
# Strictly on lab host/sensor; observe at most 12 packets to web ingress
sudo tcpdump -nni eth0 -c 12 'host 198.51.100.20 and tcp port 443'
```

TLS protects content yet does not hide all flow metadata. Client-side captures normally prove only that packets left the client or received a reply; to identify which control blocked traffic, inspect rule/session logs on intermediary devices or capture on the far side.

Key pitfalls to watch for:

- **NAT:** source IP at the WAF may differ from the client; use session IDs and NAT mappings.
- **Reverse proxy:** app request logs often show the proxy IP; verify trusted proxy chains.
- **TLS termination:** WAF sees HTTP whereas outer firewalls may see only TLS metadata.
- **Asymmetric routing:** return packets may traverse a different device, complicating stateful log interpretation.
- **IPv6:** the same domain can connect over AAAA even if IPv4 checks succeeded.
- **Cloud:** flow logs may arrive delayed and aggregated; pay attention to time windows.

## 10. Designing Detection Logic and Scoring

Good detection engineering tests specify **conditions, data sources, expected signals, detection timing, and false-positive reduction**—not merely asking the SOC "did you see an alert?"

| Use Case | Data | Conceptual Logic | What It Validates |
| --- | --- | --- | --- |
| Web canary access | WAF + web log | Same request ID or exercise ID appears at ingress and app | Visibility completeness |
| VPN denied | IdP + gateway | Denied due to missing MFA/posture; zero matching internal sessions/routes | Enforcement and matching telemetry |
| Account with unexpected privileges | IdP + RBAC + app log | Granted rights exceed lab role in baseline policy | Authorization gap |
| Unauthorized post-VPN connection | Firewall + flow log + VPN session | Source from VPN session accesses DATA outside ALLOW list | Segmentation gap or proper deny |
| Path bypassing WAF | Proxy + app + edge flow | App logs ingress yet request cannot match valid reverse proxy | Potential bypass requiring investigation |
| Simulation fixture | SIEM/test harness | Event carrying simulation flag/ID ingested and classified per convention | Pipeline and playbook function |

Simple correlation logic can be expressed as:

```text
FOR each test_case in approved_exercise:
    client_event = find_event(test_case.exercise_id, source="client")
    enforcement_event = find_matching_control_log(
        test_case, timestamp_window, network_tuple_or_session_id
    )
    destination_event = find_matching_destination_log(test_case)

    IF evidence_is_incomplete:
        verdict = "INCONCLUSIVE"
    ELSE IF observed_behavior_matches_expected_policy:
        verdict = "PASS"
    ELSE:
        verdict = "FAIL"

    record_test_id_time_window_evidence_and_limitations()
```

This is **pseudocode**, not traffic-generation software or a vendor-specific SIEM query. Joins must be adapted to vendor schemas, clock skew, NAT, session lifetimes, and sampling.

### 10.1 Evaluation Metrics

- **Coverage:** how many critical initial-access paths in the threat model had valid test cases?
- **Visibility:** how many cases produced complete logs across at least one enforcement point and the relevant app/IdP?
- **Detection rate:** how many cases expected to alert were accurately detected?
- **Time to detect/triage:** measured from true telemetry appearance to alert or case logging; state log delays explicitly.
- **False positives:** were benign test traffic or non-malicious fixtures over-classified as incidents?
- **Control enforcement:** did any DENY case still achieve out-of-policy access/connectivity?
- **Evidence quality:** percentage of verdicts backed by complete source, destination, timestamp, policy ID, state, and corroborating logs.

## 11. Classifying Outcomes Without Overclaiming Beyond Evidence

| Verdict | Criteria | Example |
| --- | --- | --- |
| **PASS — Control** | Actual behavior matches expected, backed by relevant control logs | Non-compliant VPN denied with no session opened |
| **PASS — Detection** | Alert/triage generated from exact scenario event with full evidence | SOC correlates WAF and app request IDs |
| **FAIL — Control** | Out-of-policy path or privilege works and is independently verified | Unprivileged lab role still reaches data zone |
| **FAIL — Detection** | Observable test event failed to trigger required alert | Alert-worthy fixture ingested by SIEM yet rule did not fire |
| **INCONCLUSIVE** | Insufficient logs or test point did not verify condition | Timed out without knowing where packet dropped |
| **NOT TESTED** | Scenario not executed or lacked approval | No IPv6 probe run in corresponding zone |

Never use **PASS** to claim a system "cannot be attacked." Outcomes remain valid strictly for the exact source, destination, timeframe, policy version, methodology, and conditions of the exercise.

### 11.1 Sample Evidence Record

```yaml
exercise_id: RT-004
test_case: IA-04
date_utc: "2026-11-28T07:40:00Z"
source_zone: EXTERNAL_TEST
test_identity: rt-vpn-user
target: access.example.test
expected: deny_without_required_condition
observed:
  idp_policy: deny
  vpn_session: not_created
  internal_route: not_granted
control_evidence:
  - "idp-event-reference"
  - "vpn-gateway-event-reference"
verdict: PASS
limitations:
  - "Does not represent all account groups or all device posture states"
  - "Illustrative data in a lab environment"
```

Minimize sensitive information in logs/reports. Use reference IDs instead of passwords, session tokens, and personal data. Whenever packet captures are retained, enforce proper retention policies and access controls.

## 12. Workflow for Investigating an Initial Access Finding

Suppose test IA-04 expects VPN denial when a device fails posture. The IdP logs `deny`, yet the gateway shows a session assigned an internal IP afterward. This is a **contradictory signal requiring investigation**, not automatic proof of MFA bypass: the two logs might belong to separate login attempts or a pre-existing session.

How to investigate:

1. **Verify identity and session:** correlate correlation ID, lab account, device ID, session start/stop, timestamps, and assigned IP. Check for older sessions or still-valid tokens.
2. **Inspect policy at test time:** MFA, posture, group mappings, exceptions, access zones, and deployed rule state. Never inspect only current configs if policies changed recently.
3. **Cross-check network path:** determine whether the client received actual data-plane routes or merely a control-plane session; run a benign test flow to a lab app per the matrix.
4. **Determine real impact:** how far does access reach? Can it touch APP/DATA outside scope? Stop once necessary evidence is obtained.
5. **Remediate and retest:** revoke test session, fix policy logic/exceptions, confirm deny on non-compliant posture, allow on compliant posture, and zero out-of-scope access.
6. **Report limitations clearly:** state which events were directly observed, which hypotheses remain unverified, and conditions to reproduce in lab.

A high-quality finding specifies **entry path, control boundary, contradictory evidence, impact, and remediation action**. Writing "VPN is insecure" without citing sessions, policies, timestamps, and scope makes remediation difficult.

## 13. Comprehensive Capstone Exercise

Context: a company runs `portal.example.test` behind a WAF, `access.example.test` via VPN/IdP/MFA, APP systems in a dedicated zone, and DATA separated by a firewall. Security wants to verify: (a) is Internet traffic to web observed; (b) does remote access enforce MFA/posture; (c) once inside a valid session, is a low-privilege account blocked from DATA; and (d) can the SOC correlate simulated events?

**Learner tasks:**

1. Diagram paths from Internet probe to WEB, VPN client to APP, and APP to DATA; mark WAF, IdP, firewall, and sensor placements.
2. Build a matrix of at least five test cases covering ALLOW, DENY, a case where control-plane succeeds yet data-plane must be blocked, and a detection-alert case.
3. Describe evidence needed to prove IA-01 is merely legitimate ingress and IA-04 was truly denied.
4. Propose how to distinguish `simulation=true` fixture logs from real events in the SIEM.
5. Explain why HTTP 200 at the canary and a timeout toward DATA are insufficient to prove a vulnerability was exploited or segmentation is secure.
6. Write a one-page report covering scope, outcomes, evidence, and remediation proposals.

**Evaluation guidance:** the matrix must bind sources and identities to specific policies; every PASS/FAIL must cite events from appropriate controls; NOT TESTED/INCONCLUSIVE must be separated; no exploit code or production accounts required.

## 14. Simulation Acceptance Checklist

- [ ] Business objective, control hypotheses, and testing authority approved.
- [ ] List of hostnames, IPs, accounts, and test paths clear, with rate limits and stop points.
- [ ] Reachability, authenticated access, unauthorized access, and assumed foothold clearly separated.
- [ ] Includes ALLOW, DENY, control cases, and PASS/FAIL/INCONCLUSIVE criteria.
- [ ] Ingress control points identified: DNS, WAF, firewall, VPN, IdP, cloud controls, host policy.
- [ ] Outbound/return logic, NAT, proxy, IPv6, and major alternate paths verified.
- [ ] UTC-synchronized telemetry with request/session IDs, policy IDs, and cross-layer join keys.
- [ ] Clearly differentiates alerts triggered by live lab traffic vs. simulated fixtures.
- [ ] Zero real data accessed; no temporary accounts/privileges left after the exercise.
- [ ] Findings delivered to control owners, retested after fixes, and conclusion limits documented.

## 15. Self-Assessment Questions

1. Why are an open VPN port and TLS response insufficient to claim initial access succeeded?
2. Distinguish an exposed public-facing application from having achieved a foothold in the system.
3. When the WAF logs "allow" yet the application returns 403, which conclusion belongs to networking and which to authorization?
4. Under what conditions could an IdP `deny` event and a VPN `session_created` event both be valid? Which fields should be correlated?
5. Why should an Internet probe test both IPv4 and IPv6 if a hostname is dual-stack?
6. Why should a timed-out test case be marked INCONCLUSIVE when expected control logs are missing?
7. What can canary requests and fixture events test, and what still requires an authorized in-depth pentest/assessment?
8. If a VPN user reaches a DB outside policy without running queries, what evidence suffices to report a segmentation flaw without touching real data?

**Guiding references:** MITRE ATT&CK Enterprise (TA0001 – Initial Access, T1190, T1133, T1078, T1199); NIST SP 800-115 (*Technical Guide to Information Security Testing and Assessment*); implementation documentation for WAF, IDS/IPS, VPN/ZTNA, IdP, and segmentation mechanisms matching the operating platform.
