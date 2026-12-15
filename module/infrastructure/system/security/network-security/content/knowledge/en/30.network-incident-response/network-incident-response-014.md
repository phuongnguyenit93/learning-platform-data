# Criteria for Escalating an Incident to a Security Incident

## 1. Why Are Clear Classification Criteria Needed?

In network operations, an IDS alert, a firewall-blocked connection, or an unresponsive service all warrant attention. However, not every alert is a **security incident**. Conversely, an anomalous connection that causes no outage may still be the first sign of data theft, remote compromise, or lateral movement inside the network.

This lesson focuses on when to **escalate a network anomaly or operational outage into a matter requiring security incident response**: based on what evidence, who decides, how confidence is recorded, and how to act when information is still incomplete. It links traffic monitoring, network segmentation, firewalls, VPNs, DNS, IDS/IPS, and cloud infrastructure with post-compromise investigation, containment, and recovery workflows.

Learning objectives:

- Distinguish network events, alerts, operational incidents, suspected cases, and security incidents.
- Apply criteria based on **behavior, evidence, affected assets, and potential consequences**.
- Separate **assessment confidence** from **impact severity**.
- Execute timely handoffs from NOC/operations to SOC/incident response while preserving evidence.
- Avoid both extremes: escalating every alert, or waiting until confirmed damage occurs before acting.

## 2. Identifying the Exact Object Being Classified

| Concept | Practical Meaning | Network Example |
|---|---|---|
| **Event** | A logged action or state; does not yet imply a problem | Firewall logs a TCP connection to a server |
| **Alert** | Rule or tool detects a notable signal; may be a false positive | IDS fires a port-scan alert |
| **Operational / network incident** | Service degradation or outage without evidence of a security cause | Connectivity loss due to routing misconfiguration |
| **Security triage / case** | Credible signal needing inspection to determine whether an attack occurred | Unusual VPN login coinciding with a surge in outbound traffic |
| **Suspected security incident** | Reasonable basis to believe systems, data, or security policy are/were threatened; requires triggering response before full confirmation | Admin account logs in from an unusual source, then accesses multiple segments out of norm |
| **Confirmed security incident** | Sufficient evidence of intrusion, unauthorized action, impactful attack, or security policy breach | Logs confirm a compromised account accessed unauthorized data |

One incident can belong to both categories simultaneously: a DDoS rendering a service unavailable is both an operational issue and a security incident. Opening a security response workflow **does not require** proving the attacker's identity or full damages first; a *suspected* classification enables timely investigation. Official naming and thresholds must follow organizational policy.

### Two Decision Questions

1. **Are there credible signs of unauthorized, malicious, or security-control-violating behavior?** Examples: unauthorized authentication success, malware outbound communication, unauthorized DNS edits, an attack disrupting systems.
2. **Has that behavior affected—or is it likely to significantly affect—Confidentiality, Integrity, Availability, or system/data protection policies?**

If both questions have reasonable grounding, **escalate for security team intake**. When potential impact is very high and initial evidence is credible enough, trigger response under the *suspected security incident* label even before conclusive proof exists.

## 3. Trigger Criteria for Escalating to a Security Incident

The groups below are **escalation triggers**. Priority depends on confidence, scope, asset class, whether the attack is active, and projected impact.

| Criteria Group | Evidence or Behavior Pattern to Watch | Response Direction |
|---|---|---|
| **Unauthorized access or control** | Successful login using exposed credentials; privilege abuse; ACL, firewall, route, VPN, or IAM changes outside approved workflow | Open security incident once unauthorized nature is confirmed; open *suspected* immediately on strong signal chains |
| **Loss of confidentiality / suspected leak** | Sensitive data sent to unapproved destination; anomalous downloads after unauthorized access; suspicious DNS/HTTPS channels backed by host evidence | Escalate urgently if critical data is leaving the environment; assess scope and preserve evidence |
| **Loss of integrity** | Unauthorized modification of DNS records, routes/BGP, security configs, logs, or app code; poisoned resolution results | Investigate change audit trails, identify scope and source of modification |
| **Availability attack** | Traffic floods matching DDoS patterns, data wiping, ransomware, network or cloud resource destruction | Activate joint coordination between security response and operations to protect services |
| **Active exploitation** | Evidence of payload execution, successful exploit, web shell, C2 beacon, lateral movement, or privilege escalation | Escalate even if no data theft is observed yet |
| **Disabling protective controls** | Unauthorized disabling of EDR/IDS, log deletion, MFA bypass/removal, opening allow-all rules, disabling segmentation within suspicious activity | Treat as high-weight compromise indicator; verify whether change was approved |
| **Critical assets or privileges** | Domain controllers, identity systems, core DNS, gateways, VPNs, PKI, cloud platforms, or sensitive data stores showing compromise signs | Lower the escalation threshold due to high blast radius and rapid spread potential |
| **Evidenced security policy breach** | Device or user intentionally bypassing restricted segmentation; transferring secrets via unapproved channels; verified insider abuse | Trigger security workflow per internal policy and investigative permissions |

**Key principle:** Higher traffic numbers, a blocked port scan, or a single IDS signature hit **are not enough to conclude** compromise has occurred. They may justify opening a *triage case*. Conversely, evidence of ransomware encrypting data or a hijacked account making unauthorized changes justifies opening an incident without waiting for multi-source correlation.

### Criteria to *Not* Yet Open a Security Incident

The following generally warrant operational handling or continued monitoring unless attack evidence emerges:

- Link outage due to hardware failure; rising 5xx errors traced to a verified software bug in a release.
- Firewall blocking high volumes of unauthorized connections with **zero signs of bypassing controls**; log and continue trend monitoring.
- Repeated failed logins caused by an expired application password; inspect source to rule out brute forcing.
- Approved vulnerability scanners triggering many alerts; verify scan schedule and source IPs.
- Critical vulnerability disclosed with **no signs of exploitation**: handle via vulnerability management while raising monitoring and potentially opening triage in high-threat contexts.

Do not treat these as absolute exclusions. A DDoS can resemble a spike in legitimate user traffic; a network outage can result from unauthorized route changes.

## 4. Two Independent Axes: Confidence and Impact

**Confidence** answers "how much basis do we have to judge this as security behavior?" **Impact** answers "if true, how severely will systems and data be affected?" Never substitute a single IDS signature's severity label for organizational damage severity.

| Confidence | Characteristic Signals | How to Record |
|---|---|---|
| **Low** | Single unverified alert; traffic pattern explainable by normal activity | Event/alert; continue gathering context |
| **Medium** | Multi-signal correlation, behavior outside baseline, legitimate cause unverified | Security triage, or *suspected incident* if risk is high |
| **High** | Authentication, endpoint, application, traffic, or config traces reinforcing attack hypothesis | *Suspected incident* and notify response leads |
| **Confirmed** | Sufficiently clear evidence of unauthorized/malicious activity or policy breach | *Confirmed incident* |

Impact must weigh jointly: data sensitivity; production/identity/core infrastructure criticality; affected host and user counts; potential cross-zone spread; outage severity; recoverability; notification duties; and risk of prolonged loss of control.

Use the following guidance matrix, then cross-check against internal policy:

| Evidence & Impact | Limited Impact | Significant Impact | Severe / Spreading Potential |
|---|---|---|---|
| **Weak signal, uncorrelated** | Log event and monitor | Open triage | Open urgent triage, alert security lead |
| **Reasonable suspicion** | Time-boxed triage | Open suspected incident | Open urgent suspected incident |
| **Confirmed unauthorized behavior** | Open incident | Open incident, coordinate multiple teams | Open critical incident and activate Incident Commander |

**Example:** Strange egress flows from a test VM with no sensitive data might start as triage. The exact same signal from an identity management server right after an unauthorized login demands an urgent suspected incident. Identical confidence paired with different potential consequences drives different responses.

### Sample Priority Tiers (Not Mandatory Thresholds)

| Sample Tier | Typical Situation | Initial Coordination |
|---|---|---|
| **P0 – Crisis** | Ransomware spreading across segments; large-scale active sensitive data theft; loss of control over core identity systems | Immediately activate IC, SOC/IR, operations, system owners, and legal counsel where relevant |
| **P1 – High** | Successful compromise of critical system; active C2; major outage from DDoS | Response team takes urgent intake; isolate based on risk assessment |
| **P2 – Medium** | Confirmed compromise limited in scope, no spread or critical data impact seen | Assign owner, investigate scope, contain under control |
| **P3 – Low** | Bounded security breach, prevented and low impact | Log incident, remediate, monitor improvement |

Actual tier codes and SLAs must be set by organizational policy; this table illustrates decision logic. **Priority may increase or decrease** as newly affected assets, fresh evidence, or disproven initial hypotheses emerge. Record reasons for changes.

## 5. Decision Workflow at Handoff

~~~mermaid
flowchart TD
    A["Receive event, alert, or network incident"] --> B["Verify source, time, and legitimate change context"]
    B --> C{"Credible signs of unauthorized activity or attack?"}
    C -->|No| D["Handle operationally / log alert / monitor"]
    C -->|Yes or unclear| E["Correlate logs, assess assets and impact"]
    E --> F{"Unauthorized behavior confirmed?"}
    F -->|Yes| G["Open confirmed security incident"]
    F -->|No| H{"Reasonable suspicion and significant impact?"}
    H -->|Yes| I["Open suspected security incident"]
    H -->|No| J["Open security triage with owner and check deadline"]
    G --> K["Notify, preserve evidence, respond"]
    I --> K
    J --> L["Gather more evidence, re-evaluate"]
    L --> E
    K --> M["Update severity, scope, response decisions"]
~~~

Follow in sequence:

1. **Collect signal:** record detection time, alert source, IP/hostname, account, asset, scope, service type, and reporter. Separate observations from inference.
2. **Check legitimate context:** check approved changes, security testing schedules, maintenance, routine scans, routing/VPN edits, and monitoring systems. Never auto-close an alert just because a seemingly related change ticket exists.
3. **Minimum correlation:** combine firewall, IDS/IPS, VPN/IdP, DNS, proxy, NetFlow/Zeek, EDR, application, and cloud audit logs as available in your environment. Rely only on genuinely available sources.
4. **Evaluate trigger criteria:** assess unauthorized behavior, exploit chain, C/I/A risk, asset sensitivity, and spread potential. Distinguish "completely blocked" from "succeeded."
5. **Open/update record:** select *triage*, *suspected*, or *confirmed*; assign priority, accountable owner, and re-evaluation time. If imminent danger exists, notify and apply protective measures within authority even before investigation finishes.
6. **Hand off and update:** SOC/IR drives investigation and response actions; NOC/SRE provides live network state, routing/firewall edits, and service recovery. Log decisions, evidence, approvers, and execution times.

If facts are still missing for a final conclusion, **never leave cases dangling indefinitely**. Assign an owner, next check-in time, and explicit upgrade/downgrade conditions.

## 6. Network Evidence to Collect and Its Limits

| Source | What It Answers | What It Cannot Prove Alone |
|---|---|---|
| **Firewall / NAT / flow logs** | Who connected where, which port, allowed or blocked, byte counts, timestamps, unusual egress | Application payload, intent, or specific stolen data |
| **IDS/IPS** | Which signature or behavior matched, related packets, which rule blocked | Successful compromise from a single signature hit |
| **DNS resolver logs** | Domain queries, frequency, rare domains, or unusually structured query strings | Definitive DNS tunneling without further correlation |
| **VPN / IAM / IdP** | Login origin, MFA outcome, account, device, session, assigned privileges | Who physically held the device if credentials were stolen |
| **PCAP / TLS metadata** | Session details, protocol traits, handshake, payload indicators when authorized to inspect | Full encrypted session payload from TLS handshake alone |
| **Endpoint / EDR / server logs** | Process initiating connections, code execution, file edits, data access, accounts | Network-wide picture if host logs are missing or tampered with |
| **Cloud audit / VPC flow / control plane** | Changes to security groups, IAM, routes, public resources, API calls | Application content inside sessions from VPC flows alone |

When correlating multiple sources, pay close attention to:

- **Time:** record timezones, clock sync, timestamp skew, search window, and start/end boundaries.
- **Identity:** NAT, proxies, dynamic IPs, DHCP leases, VPN pools, containers/pods, and host swaps can break 1-to-1 IP-to-user/host mappings.
- **Traffic direction:** distinguish inbound, east–west, and outbound; identify observation points and TLS, overlay, or cloud blind spots.
- **Log semantics:** HTTP 200 or TCP established proves the connection/operation occurred—it **does not prove** sensitive data leaked. Large byte transfers are likewise only a lead.
- **Integrity:** preserve originals or exports with metadata, collection timestamps, and collector identity; avoid actions that overwrite log rotation or destroy evidence.

Example log entry for opening triage (IP belongs to documentation-reserved space, not a real IOC):

~~~json
{
  "observed_at": "2026-11-28T09:14:30+07:00",
  "source": "vpn-auth",
  "account": "ops-admin",
  "remote_ip": "203.0.113.24",
  "result": "success",
  "mfa_result": "success",
  "asset_role": "network-admin",
  "anomaly": "new_device_and_unusual_location"
}
~~~

This record **does not yet prove account compromise**: it could be business travel or a newly issued device. If unapproved firewall edits and unauthorized access into sensitive segments follow that login, the evidence chain suffices to open a *suspected incident* and verify the operator behind those actions. Passing MFA does not rule out session hijacking or compromised accounts.

## 7. Practical Scenarios: When to Escalate?

### Scenario A — Port Scan Blocked at Perimeter

The firewall logs thousands of packets hitting closed ports from multiple Internet IPs. IDS fires port-scan alerts. No successful connections, service modifications, or target exploitation traces appear.

- **Initial classification:** alert / security triage per internal threshold; not yet a confirmed security incident.
- **Escalate if:** traffic bypasses controls, exploitation succeeds, correlated target host signals appear, or traffic volume exhausts resources into a DDoS.
- **Next steps:** confirm active firewall rules, audit permitted paths, and monitor targeted sources/destinations.

### Scenario B — Suspicious VPN Account and Lateral Movement

An admin VPN account logs in from an unrecognized device. During the same window, the account accesses several machines in the management VLAN never accessed before; two hosts log remote-control sessions outside maintenance hours. The account owner confirms they did not perform the activity.

- **Classification:** immediate *suspected security incident*; elevate to *confirmed* once unauthorized actions are verified.
- **Rationale:** correlated evidence across identity, internal network, and owner confirmation; high risk of spread and loss of control.
- **Next steps:** preserve VPN/IdP logs, NAT/DHCP data, east–west firewall logs, and EDR; coordinate response to revoke sessions/access and restrict lateral movement per runbook.

### Scenario C — Suspected Data Exfiltration Over DNS

DNS logs show an application server continuously querying long, cyclically changing subdomains under an unfamiliar domain. Flow logs show rising outbound volume; the server stores sensitive data. The originating process and true destination are not yet verified.

- **Classification:** urgent security triage, or *suspected incident* if additional credible C2/exfiltration indicators appear alongside high potential impact.
- **Rationale:** suspicious DNS patterns are strong investigative leads but do not independently prove data exfiltration.
- **Next steps:** check resolver, domain registration/legitimacy, host process, payload if authorized to inspect, and data access trails; preserve evidence before blocking per procedure.

### Scenario D — DDoS or Legitimate Traffic Spike?

An application gateway sees connections multiply, with rising latency and 503 errors. A major ad campaign is running concurrently. Flow and reverse proxy logs reveal a set of sources repeating resource-exhausting requests independent of normal user journeys.

- **Classification:** open an operational incident to restore service immediately; once attack traffic is substantiated, also open a security incident.
- **Rationale:** **loss of availability** can stem from capacity flaws or attack behavior; inspect behaviors, sources, request patterns, anti-bot challenges, and config changes.
- **Next steps:** NOC/SRE coordinates with SOC on DDoS mitigation, rate limiting, and WAF/CDN; measure user impact and document risky changes.

### Scenario E — Unapproved Cloud Configuration Change

Cloud audit logs show an access key modifying a security group to expose an administrative port to the Internet and disabling logging. No matching change ticket exists. Shortly after, an administrative login occurs from a previously unseen source.

- **Classification:** high-priority *suspected incident*; confirm upon verifying actor and unauthorized nature.
- **Rationale:** chaining control weakening with access via the newly opened path strongly indicates compromise even without service disruption.
- **Next steps:** preserve cloud audit/control-plane logs, key history, before/after configs, and admin sessions; coordinate revoking exposed credentials and restoring controls in a safe order.

### Scenario F — Critical Vulnerability Disclosed

A critical vulnerability is disclosed for the VPN server. Internal scanning confirms the running version is vulnerable; no logs show exploitation or unusual logins yet.

- **Classification:** high-priority vulnerability management, heightened monitoring, and mitigation rollout; do not automatically label as a confirmed security incident.
- **Escalate if:** credible exploit attempts need investigation, execution indicators appear, accounts/sessions are hijacked, or control bypass evidence emerges.
- **Note:** organizational policy may require opening an early *suspected incident* for ultra-critical assets even when confirmation is difficult.

## 8. Minimum Details When Opening or Escalating a Case

A handoff record should enable immediate action while clearly distinguishing facts from hypotheses.

~~~yaml
incident_id: SEC-EXAMPLE-014
detected_at: "2026-11-28T09:14:30+07:00"
reported_at: "2026-11-28T09:21:00+07:00"
state: suspected                # triage | suspected | confirmed | closed
priority: P1                    # illustrative tier; follow internal standard
confidence: high                # low | medium | high | confirmed
affected_assets:
  - "vpn-gateway-prod"
  - "management-vlan"
impact_hypothesis: "Risk of administrative account takeover and lateral movement"
observed_facts:
  - "Successful VPN login from unrecognized device"
  - "Cross-host access sessions to multiple management machines"
  - "Account owner denies activity during this timeframe"
evidence_refs:
  - "SIEM case 12345; original logs in evidence repository"
open_questions:
  - "How was the account or session compromised?"
  - "Were any unauthorized config edits or data accesses performed?"
decision: "Open suspected security incident and notify SOC/IR"
decision_owner: "Incident commander or delegated security on-call lead"
next_review_at: "Per internal response SLA"
~~~

The decision log must specify **who** escalated, **when**, **based on what evidence**, **who was notified**, **what urgent actions were taken**, and **rationale for severity adjustments**. Link evidence to an access-controlled repository; in widely shared records, include references rather than pasting tokens, secrets, or personal data.

### Role Assignments at Escalation

- **NOC / SRE / Operations:** detect outages, supply topology and network changes, assist impact mitigation and recovery.
- **SOC / Security Analysis:** validate signals, correlate IOCs/TTPs, recommend opening *suspected/confirmed* incidents and priority tiers.
- **Incident Response / Incident Commander:** own response coordination, approve isolation, investigation, recovery, and closure within authority.
- **System Owners, IAM, Cloud, Legal / Data Protection:** engage appropriately when access rights, critical systems, data, or reporting obligations are affected.

Changes that sever connectivity or destroy evidence (deleting VMs, wiping/resetting hosts, disabling logs, broad revocations) must weigh production impact and follow response authority. During active attacks causing immediate harm, trigger emergency mitigations per approved runbooks, logging exact timestamps and operators.

## 9. Common Classification Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating every IDS alert as a confirmed incident | Alert fatigue, loss of prioritization | Separate alert, triage, suspected, and confirmed; verify success indicators |
| Reporting incidents only after data-loss proof | Missing the window to stop an active attack | Use *suspected* when justified and potential impact is high |
| Equating tool severity with response priority | Low-value assets overshadow critical systems | Weigh asset value, consequences, scope, confidence, and spread speed |
| Assuming firewall blocks or MFA success guarantee safety | Missing alternate paths, hijacked sessions, or abused legitimate access | Correlate multiple sources and inspect activity chains |
| Skipping legitimate change or clock-drift checks | False positives, misattributed IPs/users | Cross-check change tickets, NAT/DHCP, timestamps, timezones |
| Waiting for full proof before alerting security | Lost chance for early containment | Notify upon credible suspicion paired with severe potential impact |
| Closing cases for lacking logs with no owner | Threatening conditions forgotten while still active | Assign owner, evidence-gathering deadline, and review date |

## 10. On-Call Shift Checklist

Before deciding to keep an item as an alert or escalate it to a security incident, ask:

- [ ] Have alert source, timestamp, and legitimate config/maintenance context been verified?
- [ ] Are there indicators of unauthorized access, successful exploitation, malware, leaks, sabotage, or control tampering?
- [ ] Have **blocked** attempts been separated from **successful** activity?
- [ ] Are critical assets, sensitive data, privileged accounts, or multiple segments involved?
- [ ] Have assessment confidence and impact severity been evaluated separately?
- [ ] If suspicion is grounded and impact is high, has the response lead been notified to open a *suspected incident*?
- [ ] Have original logs/evidence refs, timelines, decision makers, and ongoing actions been logged?
- [ ] Are an accountable owner, next review timestamp, and upgrade/downgrade conditions assigned?

**Practical rule:** Escalate to a security incident when evidence shows unauthorized/malicious security behavior, or when credible suspicion paired with significant potential impact requires triggering immediate response. Keep items in triage when evidence is insufficient, but always with an accountable owner and review deadline. Decision quality lies in **documented evidence, risk assessment, and willingness to adapt to new information**—not alert volume.

## 11. Knowledge Check

1. An IDS flags a critical exploit attempt, yet the firewall logs every connection as blocked. What additional evidence is needed before classifying it as a *confirmed incident*?
2. Does a successful VPN login with MFA from an unfamiliar device suffice to prove account compromise? Which signals justify opening a *suspected incident* immediately?
3. Why might two events with identical confidence receive different priorities such as P1 and P3?
4. When anomalous DNS flows emerge from a server holding sensitive data, why can't you conclude "data exfiltration occurred" from flow logs alone?
5. A routing failure causes a 40-minute service outage. What evidence justifies escalating from an operational incident to a security incident?
