# Writing a Playbook to Isolate an Attack Source

**Chapter:** Network Security Lab Project  
**Lab Exercise:** Writing a playbook to isolate an attack source  
**Scope:** Detecting, verifying, scoping, and isolating malicious sources in an enterprise network, combining firewalls, network segmentation, VPNs, IDS/IPS, DNS, identity systems, EDR, and cloud infrastructure.

## 1. Objectives and Deliverables

In network security operations, when an IDS/IPS or SIEM flags a source scanning, exploiting, or communicating anomalously, responders must decide **what to isolate, where, for how long, what evidence suffices, and how to recover safely**. If the response is simply slamming in an IP block rule, operations may accidentally disconnect customers, proxies, shared infrastructure, or critical management paths while leaving dangerous sessions open via alternate routes.

The goal of this exercise is to write an **executable, auditable, and testable playbook** for isolating an attack source. This is purely defensive work simulated on authorized lab assets; it does not require exploiting vulnerabilities or generating real attack traffic.

Upon completing the lab, learners should produce:

1. A diagram identifying source, victim, trust boundaries, and containment enforcement points.
2. Trigger conditions, confidence classifications, and human-approval thresholds.
3. A step-by-step playbook from alert receipt, verification, control selection, and application to effectiveness validation and rollback.
4. A temporary rule specification with owner, scope, expiration time, justification, and linked evidence.
5. Lab execution logs showing state **before blocking**, **after blocking**, and **after recovery**.
6. Acceptance criteria, failure cases, and a lessons-learned report.

In the `SECURITY_NETWORK_SECURITY` module, this exercise integrates defense layers across segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, and cloud, while building practical traffic analysis, threat modeling, intrusion monitoring, and defensible network architecture skills.

## 2. Understanding “Attack Source” Accurately

The word “source” can refer to many entities, not necessarily an IP address:

| Source Type | Example | Risk of Misidentification |
|---|---|---|
| Public IP seen on firewall/WAF | `198.51.100.25` | May be NAT/CGNAT, reverse proxy, CDN, or VPN gateway serving many users |
| Internal device | `WS-07` on user VLAN | DHCP or NAT can reassign IPs; blocking the whole subnet causes wide outage |
| Account / identity | `lab.suspect` or service account | One account can log in across many hosts; IP blocking leaves tokens valid |
| Workload / container | Pod, VM, instance, or cloud principal | IPs/containers recreate or shift during autoscaling |
| Domain / external destination | C2 server domain, external endpoint | Domains may sit on shared CDNs or rotate IPs; DNS blocking misses existing connections |
| Session / tunnel | VPN session, SSH tunnel, RDP session | Terminating a specific session is often safer than blocking a network |

Addresses in `198.51.100.0/24`, `192.0.2.0/24`, and `203.0.113.0/24` in this lesson are documentation examples; they do not represent real attack sources.

**Important:** “isolating an attack source” covers two distinct situations:

- **External source** sending malicious requests or traffic toward a protected service. Action is usually blocking or rate-limiting at the WAF, edge firewall, DDoS service, or appropriate gateway, scoped to the relevant service.
- **Internal source**—a host, account, or workload suspected compromised and generating anomalous traffic. Action may include EDR host isolation, moving to a quarantine VLAN, isolating a security group, revoking sessions/identities, or restricting egress, while keeping authorized forensic/investigative access per policy.

Picking the wrong scenario can destroy visibility or fail to stop the root cause. For example, blocking a public NAT IP when an internal host has malware may cut off Internet for an entire user group while the infected host communicates via another proxy.

## 3. Distinguishing Detection, Triage, Containment, and Recovery

| Stage | Question to Answer | Output |
|---|---|---|
| Detection | What anomaly was recorded? | Alert and raw data |
| Triage | Is there real potential harm? Who are source and victim? | Confidence, severity, scope |
| Containment | Which interaction paths must be constrained to limit impact? | Scoped isolation measure with owner and TTL |
| Investigation | Which vulnerability, identity, process, or session is involved? | Timeline, IOCs, impact scope |
| Eradication | Have root cause and malicious access/artifacts been removed? | Entry point fixed, credentials revoked if needed |
| Recovery | Can normal access safely reopen? | Cleanliness checks, rollback/unblock, and monitoring |
| Lessons learned | What needs improving in detection, policy, or process? | Drill results and action items |

**Containment does not equal eradication.** A temporary block rule may halt an observed communication channel without removing persistence, patching the vulnerability, or revoking hijacked sessions.

## 4. Defensive Architecture Model for the Lab

The lab simulates three zones: Internet/external sources, service DMZ, and internal user zone. The perimeter firewall and host EDR serve as two distinct enforcement points.

~~~mermaid
flowchart LR
    EXT["EXT-01<br/>Simulated external source"]
    EDGE["WAF / Edge Firewall<br/>Inbound block point"]
    WEB["WEB-01<br/>DMZ / HTTPS"]
    USER["WS-01<br/>User VLAN"]
    INT["Internal Firewall<br/>East-west block point"]
    APP["APP-01<br/>Application zone"]
    EDR["EDR / Host Isolation"]
    LOG["SIEM + Firewall/Flow logs"]

    EXT -->|"Lab HTTPS"| EDGE --> WEB
    USER -->|"Approved HTTPS"| INT --> APP
    EDR -.->|"Isolate WS-01 if compromise confirmed"| USER
    EDGE -. telemetry .-> LOG
    INT -. telemetry .-> LOG
    EDR -. telemetry .-> LOG
~~~

### Illustrative Asset Inventory

| Asset | Location | Example Lab Address | Role |
|---|---|---|---|
| EXT-01 | Simulated external network | `10.77.10.11` | Generates harmless HTTP requests for testing |
| EDGE-01 | Inter-zone gateway | `10.77.20.1` | Firewall/WAF enforcing temporary rules |
| WEB-01 | DMZ | `10.77.20.20` | HTTP/HTTPS test service |
| WS-01 | User VLAN | `10.77.30.11` | Internal device usable for simulated isolation |
| APP-01 | Application VLAN | `10.77.40.20` | Internal lab service |
| ADMIN-01 | Management VLAN | `10.77.50.10` | Approved administration/monitoring host |
| SOC-01 | Monitoring zone | `10.77.60.10` | Log collector and exercise records store |

`10.77.0.0/16` here is an **example for an isolated environment**; replace it to match your real lab network and avoid conflicts. Never run drill actions on addresses, subnets, or devices outside authorized scope.

### Functional Flows That Must Be Preserved

- Authorized test hosts can call `WEB-01` over the approved protocol.
- Legitimate users in relevant zones still reach necessary resources after the suspect source is blocked.
- `ADMIN-01` and `SOC-01` keep required management and telemetry paths.
- After rollback, lab source flows recover per original baseline policy.

**Design criterion:** isolate the exact `source → destination → service` relationship rather than adding broad block rules that sever network connectivity globally.

## 5. When Does the Playbook Trigger?

Input signals should be defined alongside confidence levels and expected impact.

| Alert Source | Indicator | Must Verify |
|---|---|---|
| IDS/IPS/NDR | Scan/exploit pattern or anomalous traffic detected | Signature false positive? Post-NAT IP? Packets already blocked? |
| WAF | Multiple policy-violating requests to an app | CDN/proxy in front? True client IP from trusted proxy? |
| Firewall/flow logs | Unusual connections from one host to many targets/ports | Approved backup, monitoring, or inventory scan job? |
| EDR | Dangerous process, suspicious connection, malware detected | Device/identity verified and agent still connected? |
| SIEM correlation | Multiple behaviors chained in a short window | Duplicate events, clock skew, or wrong source mapping? |
| Identity/VPN logs | Odd login, multiple sessions, or non-compliant device | MFA, session ID, account type, shared egress IP |
| DNS logs | Queries to suspicious targets or anomalous domain encoding | Resolver logs complete? Domain belongs to legitimate service? |

Never build an automated isolation playbook triggered purely by **one low-confidence alert** or a single IP appearing on a threat feed. Require asset context, impact potential, and source classification.

### Illustrative Decision Matrix

| Level | Evidence | Default Decision |
|---|---|---|
| `LOW` | Single signal lacking context, source unconfirmed | Monitor and gather additional data |
| `MEDIUM` | Multiple matching signals, impact unconfirmed | Triage, propose temporary rule for human approval |
| `HIGH` | Clear IOCs, multiple independent sources, verified asset | Isolate per approved playbook, bound blast radius |
| `CRITICAL` | Severe active impact or signs of lateral spread | Engage incident commander, emergency containment per delegated authority |

These levels are **illustrative organizational policy**, not universal thresholds. Emergency actions must stay within granted authority and leave audit trails; when authority is lacking or critical systems risk outage, escalate to the accountable decision-maker.

## 6. Preflight: Verify Source and Authorization to Block

Before modifying policies, the coordinator opens a record:

| Field | Requirement |
|---|---|
| Incident ID | Case ID, alert source, UTC date/time, owner |
| Source identity | IP, host, workload, user, and session ID if available |
| Target | Destination, protocol/port, application, and criticality |
| Evidence | Alert ID, raw records, timestamps, events from appropriate sources |
| Network context | NAT, VPN, proxy/CDN, IPv4/IPv6, routes, segment, firewall path |
| Confidence | LOW/MEDIUM/HIGH/CRITICAL and justification |
| Proposed scope | Exact rule/host/session to constrain; exact source-to-target bounds |
| Owner & approval | Authorized approver, impacted stakeholders, stop contact |
| Temporary duration | Active TTL, monitoring method, and review time |
| Rollback | Original config, reversal steps, verifier |

### 6.1. Attributing Sources Behind NAT, Proxies, and CDNs

The source seen by a server may be a load balancer, proxy, VPN concentrator, or NAT gateway IP. `X-Forwarded-For` can be spoofed by clients if proxies/apps lack a strict trust chain; **never block an entire IP based on an untrusted header value**. Use **trusted proxy** access logs, session records, NAT translations, and time-aligned address mappings to identify the true client.

If thousands of users share a CGNAT or CDN IP, prefer WAF rules by request/signature, account/session, or path-specific rate limits. Blocking shared IPs at the edge risks massive collateral outage.

### 6.2. Blast-Radius Impact Checks

Verify whether the suspect source is:

- A DNS resolver, NTP server, IdP, KMS, proxy, NAT gateway, SIEM collector, or EDR management server?
- A jump host, domain controller, VPN appliance, DR/backup link, or emergency admin host?
- A dynamic IP that may have been reassigned since the alert fired?
- A CDN, load balancer, or partner API shared by many services?

If yes, halt broad IP blocking and pick a narrower control or escalate. If the suspect host is critical infrastructure, containment may require coordinating degraded-mode operations with the system owner.

## 7. Selecting the Right Isolation Measure

| Tool / Layer | Primary Effect | When to Choose | Critical Caveats |
|---|---|---|---|
| WAF | Block/rate-limit requests by source, path, rule, or session | HTTP(S) to apps; must spare customers sharing NAT | Trust client IP behind proxies; handle false positives |
| Edge firewall/ACL | Block flows by IP/CIDR, port, direction, zone | Verified external source, clear network scope | May not kill established sessions; check IPv6 and NAT |
| Internal firewall/segmentation | Block east–west across zones | Internal host attempting unauthorized cross-zone access | Avoid cutting admin/DR/telemetry flows |
| EDR host isolation | Restrict endpoint network connections | Compromised endpoint needing host-level quarantine | Vendor-specific exceptions for EDR/management paths |
| NAC/quarantine VLAN | Move device onto isolated network | LAN/Wi-Fi device authenticated via NAC | New VLAN may change IP; verify DHCP/DNS/agent reachability |
| VPN/session revocation | Terminate remote access session | Suspicious VPN account/session | May also require token revocation or re-authentication |
| IAM/account control | Lock/restrict identity or revoke sessions | Compromised account or token where IP is wrong boundary | Account-wide impact; confirm with owner |
| DNS filtering | Block malicious domain queries on managed resolvers | Domain-based C2/communication | Does not cut open IP connections or unmanaged DoH |
| Cloud SG/NSG/network firewall | Constrain VPC/VNet/instance flows | Verified cloud workload or segment | Inspect ENI/NIC, routes, tags, shared SGs, regions |
| Kubernetes policy/egress gateway | Restrict pod/workload traffic | Identified Pod with CNI policy enforcement | Pod IPs churn; select by label/namespace and check other policies |

Across multiple layers, avoid stacking untracked overlapping blocks. You may apply an immediate WAF rule while preparing firewall/EDR containment, provided the record tracks **each measure** and its removal conditions.

### Decision Flow

~~~mermaid
flowchart TD
    Alert["Alert + raw logs"]
    Valid{"Sufficient evidence?<br/>Source accurately attributed?"}
    Triage["Gather logs, NAT/VPN mapping,<br/>owner, and benign explanations"]
    Type{"Where does source reside?"}
    External["External source:<br/>WAF / Edge firewall / Rate limit"]
    Internal["Internal source:<br/>EDR / NAC / segmentation"]
    Identity["Identity/session source:<br/>IAM / VPN revoke"]
    Gate{"Impact, authority,<br/>and rollback checked?"}
    Hold["Hold + escalate / handle risk"]
    Apply["Apply temporary rule, record change ID & TTL"]
    Verify["Verify source constrained,<br/>valid flows remain healthy"]
    Monitor["Monitor, investigate, decide<br/>extension or removal"]

    Alert --> Valid
    Valid -- "No" --> Triage --> Valid
    Valid -- "Yes" --> Type
    Type -- "External" --> External --> Gate
    Type -- "Internal" --> Internal --> Gate
    Type -- "Session/account" --> Identity --> Gate
    Gate -- "No" --> Hold
    Gate -- "Yes" --> Apply --> Verify --> Monitor
~~~

## 8. Standard Operating Playbook

A playbook should define **executing role, inputs, outputs, and stop conditions** for every step.

### Step 0 — Incident Initialization

**Owner:** SOC analyst / on-call.

**Actions:**

1. Create incident ID, record current UTC time, link original alert.
2. Preserve raw logs/events with collection timestamps; protect sensitive data per access controls.
3. Check whether a related incident/rule already exists to avoid duplicate blocks.
4. Classify impact tier (user services, data, admin rights, network zone scope).

**Output:** incident record with owner, source/target list, and baseline evidence.

### Step 1 — Verify and Classify Source

**Owner:** SOC with Network/Endpoint/Identity teams.

Confirm the alert by:

- Correlating appropriate log pairs: IDS alert + firewall flow, WAF request + app log, or EDR event + host network telemetry.
- Checking timestamps, clock sync, pre/post-NAT IPs, proxy chains, and sessions.
- Reviewing maintenance schedules, authorized vulnerability scans, monitoring jobs, and failover drills.
- Classifying the source as **public IP**, **internal host**, **workload**, or **identity/session**.
- Assessing confidence and severity; if false positive or insufficient data, mark `INSUFFICIENT_EVIDENCE` and return to triage.

**Stop condition:** conflicting evidence, source belongs to critical shared infrastructure, or active enforced policy cannot be determined.

### Step 2 — Choose Narrowest Effective Scope

**Owner:** Network Security / Incident Commander per delegation.

For external sources, prefer blocking exact **IP/identity/request pattern → protected app/target/port**. If abuse targets one API route, a WAF rule by endpoint/behavior disrupts less than blocking an entire IP.

For internal sources, decide between EDR endpoint isolation, NAC quarantine, or inter-zone firewall blocks. Preserve authorized investigative/management connectivity if supported. For compromised accounts, revoking sessions and tokens often matters more than blocking a single host.

**Output:** proposed control specifying target, direction, action, owner, TTL, rollback path, and notes on established connections.

### Step 3 — Approval and Pre-Change Checks

**Owner:** designated approver per incident severity, plus service owner as needed.

- Review rule and enforcement point; ensure no disruption to admin, logging, DNS, NTP, auth, backup, and critical services.
- Snapshot/export running config, recording policy revision, firewall node/region, and rule ID/UUID.
- Confirm monitoring engineer, comms channel, and stop conditions.
- Confirm rollback can be executed using current account/privileges.
- Set explicit rule expiration; never add ownerless exceptions.

Under pre-approved emergency containment authorities, the playbook may allow faster action while still requiring audit trails and post-action impact review.

### Step 4 — Apply Control and Capture Change Evidence

**Owner:** Network/EDR/IAM operator.

1. Record `change_id` and `incident_id` in the ticket/metadata and confirm enforcement point.
2. Add or activate the approved control with agreed scope and TTL.
3. Verify the rule **committed/pushed/applied** on the right device, context, or region.
4. Check policy order, NAT, both IPv4/IPv6 stacks, and HA paths if applicable.
5. Record the live rule ID/UUID and effective timestamp; never treat “API returned HTTP 200” as proof packets are blocked.
6. If dangerous connections already exist, evaluate **session tables/conntrack** and clear active sessions per platform procedure; adding a new rule does not always cut existing sessions.

### Step 5 — Verify Effectiveness and Check Collateral Impact

**Owner:** SOC, Network, and Application owners.

Validate **both sides**:

- **Negative test:** the designated lab source can no longer perform the blocked action; matching deny/rate-limit/isolation logs appear.
- **Positive test:** legitimate clients, management paths, DNS, app services, and monitoring stay healthy; latency and error rates stay within thresholds.

If a probe fails yet policy logs show no hit, never assume the firewall blocked it: DNS, broken backends, or missing routes may be responsible. Cross-check data path and policy logs.

### Step 6 — Monitor, Investigate, and Maintain Containment

**Owner:** Incident Commander, SOC, and service owners.

Watch for:

- Does the source keep sending traffic via other paths (IPv6, VPN, secondary egress, another region)?
- Do requests spike from new sources or related accounts?
- Are legitimate customers failing or EDR agents losing connectivity?
- Is root cause resolved, or must containment stay under review?

Extending a rule requires an owner, reason, new expiry, and impact review; prevent emergency blocks from becoming unreviewed permanent rules.

### Step 7 — Recovery / Rollback and Closure

Remove containment only upon valid authorization: source is no longer a threat or has been remediated, system verified clean to required assurance, compromised accounts/tokens revoked or rotated, and post-reopen monitoring planned.

Remove **only the incident's own rule/control** by exact ID/UUID and policy revision; never delete rules belonging to other incidents. Verify:

1. Policy order/semantics restored and fully applied.
2. Valid flows resume as expected without opening non-baseline paths.
3. Rollback audit logs exist and link to the incident.
4. Stability confirmed across an observation window before closing the ticket and writing the postmortem.

## 9. Playbook Specification in YAML (Implementation Template)

The file below is a **logical design/training specification**, not vendor-ready syntax for a specific SOAR, SIEM, firewall, or EDR. Production automation must use official APIs, proper least-privilege auth, error handling, and workflow approvals:

~~~yaml
playbook:
  id: IR-NET-ISOLATE-001
  name: Isolate verified attack source
  owner: soc-network-security
  version: 1.0
  scope:
    environment: isolated-lab
    allowed_assets: [EXT-01, EDGE-01, WEB-01, WS-01, APP-01]
    excluded_assets: [ADMIN-01, SOC-01]
  triggers:
    - validated_ids_alert
    - verified_waf_abuse
    - confirmed_endpoint_compromise
    - incident_commander_request
  required_evidence:
    - incident_id
    - source_identity_and_attribution_method
    - target_and_service
    - timestamps_utc
    - correlated_log_references
    - asset_owner_and_business_context
  decision_gates:
    source_confidence: high_or_approved_exception
    shared_infrastructure_check: pass
    scope_approval: required
    prechange_backup: required
    rollback_path: verified
    break_glass_authority: documented
  action:
    type: temporary_deny
    source_ip: 10.77.10.11
    destination_ip: 10.77.20.20
    protocol: tcp
    destination_port: 443
    direction: ingress_to_service
    policy_context: edge-lab
    reason: "Lab exercise: approved source isolation"
    incident_id: LAB-IR-012
    rule_owner: network-security-oncall
    expires_after_minutes: 30
    auto_remove: platform_supports_verified_expiry
  validations:
    - blocked_source_cannot_reach_target_service
    - approved_source_still_reaches_target_service
    - deny_audit_event_present
    - admin_and_telemetry_paths_unchanged
  stop_conditions:
    - wrong_asset_or_scope
    - critical_service_impact
    - missing_rollback_access
    - evidence_attribution_conflict
  recovery:
    remove_only_incident_owned_rule: true
    revalidate_service: true
    record_change_and_observations: true
~~~

Keys like `scope_approval`, `auto_remove`, and `verified_expiry` are design requirements **that must be implemented**. If the platform lacks automatic TTL removal, on-call teams need scheduled checks and owned revocation tasks.

### Operational Invariants

- **Idempotency:** the same `incident_id` and source/target never generates endless duplicate rules; re-runs locate the existing rule and decide audited extensions/edits.
- **Least privilege:** automation accounts hold only scoped policy-edit and needed log-read rights.
- **Concurrency control:** prevent two workflows from editing rules/policies simultaneously and overwriting or reordering each other.
- **Audit:** every decision, rule ID, approver, apply timestamp, test, and rollback is logged.
- **Expiry:** workflows include time limits and expiration review.
- **Fail-safe:** if source attribution or rollback is missing, halt automation and escalate; never fall back to blocking a larger subnet.

## 10. State Diagram for an Isolation Case

~~~mermaid
stateDiagram-v2
    [*] --> Alerted
    Alerted --> Triaged: Collect logs and verify
    Triaged --> Rejected: False positive / wrong target
    Triaged --> AwaitApproval: Evidence ready, needs approval
    AwaitApproval --> Contained: Apply temporary policy
    AwaitApproval --> Triaged: Missing details
    Contained --> Verified: Negative + positive tests pass
    Contained --> Rollback: Scope error / collateral impact
    Verified --> Investigating: Monitor and remediate root cause
    Investigating --> Recovered: Criteria met for removal
    Investigating --> Verified: Approved containment extension
    Rollback --> Investigating: Restore and keep investigating
    Recovered --> [*]
    Rejected --> [*]
~~~

Never transition automatically from `Contained` to `Recovered` simply because alerts went quiet: silence may mean the source rotated IPs, logs broke, or the block missed alternate paths.

## 11. Lab Practice: External Source Accessing WEB-01

### 11.1. Objective and Assumptions

**Assume** EDGE-01 sits between EXT-01 and WEB-01, and WEB-01 serves lab HTTPS. Another valid source, say `10.77.10.12`, also needs access to WEB-01. The lab team confirmed configuration rights on EDGE-01, holds a baseline snapshot, and has a backup management path.

**Scenario:** the system emits a **hypothetical** IDS alert for `10.77.10.11` accessing WEB-01. Learners verify logs and apply a time-bound block **strictly** on `10.77.10.11 → 10.77.20.20 TCP/443`, keeping `10.77.10.12` working.

### 11.2. Execution Sequence

| Step | Action | Evidence Saved |
|---|---|---|
| 1 | Confirm hosts in scope and clock sync | Asset inventory, UTC/NTP check |
| 2 | Send one valid test request from both sources to WEB-01 | HTTP/TLS status, timestamps |
| 3 | Read simulated IDS and firewall flow logs; check source NAT | Alert ID, IP mapping, 5-tuple flow |
| 4 | Open ticket `LAB-IR-012` and proposed rule | Ticket, owner, 30-minute TTL |
| 5 | Apply temporary rule on EDGE-01 via approved lab tooling | Rule UUID, policy revision, commit output |
| 6 | Re-test both sources while checking deny/allow logs | Negative and positive outcomes |
| 7 | Confirm ADMIN-01 and SOC-01 unaffected | Monitoring status, admin path check |
| 8 | Remove exact temporary rule and verify recovery | Rollback log, post-change policy |

### 11.3. Read-Only Observation Commands

On a Linux lab host, inspect routes and socket states:

~~~bash
# Run on an authorized lab machine.
ip route get 10.77.20.20
ss -nt

# Capture at most 20 matching packets for host/port in scope.
sudo tcpdump -ni any -c 20 'host 10.77.20.20 and tcp port 443'
~~~

On a Windows lab host:

~~~powershell
# Output reflects TCP reachability only, not policy enforcement proof.
Test-NetConnection -ComputerName 10.77.20.20 -Port 443
Get-Date -Format o
~~~

These commands are for **observation**. Run `tcpdump` only on authorized hosts/networks and avoid capturing sensitive data. Proving the rule blocked traffic still requires **EDGE-01 policy logs** plus a healthy positive control test. Timeout alone can come from a down service, routing, or DNS, so it is insufficient evidence.

### 11.4. Policy-Intent Form for Temporary Rule

~~~yaml
# Policy intent example; not vendor firewall syntax.
rule:
  id: LAB-IR-012-BLOCK-01
  enabled: true
  source: 10.77.10.11/32
  destination: 10.77.20.20/32
  protocol: tcp
  destination_port: 443
  direction: ext_to_dmz
  action: deny
  log: true
  owner: network-security-oncall
  incident: LAB-IR-012
  expires_at_utc: "2026-11-28T08:30:00Z"
  rollback: remove_this_rule_by_exact_id
~~~

The timestamp merely illustrates ISO 8601 formatting, not when the rule must be deployed. Platforms without native `expires_at_utc` require implementing TTL via supported tooling or audited scheduled revocation tasks.

### 11.5. Synthetic Log Dataset for Analysis

~~~json
[
  {
    "time_utc": "2026-11-28T08:00:00Z",
    "device": "EDGE-01",
    "source_ip": "10.77.10.11",
    "destination_ip": "10.77.20.20",
    "destination_port": 443,
    "action": "allow",
    "policy": "baseline-allow-https",
    "incident": "LAB-IR-012"
  },
  {
    "time_utc": "2026-11-28T08:05:00Z",
    "device": "EDGE-01",
    "source_ip": "10.77.10.11",
    "destination_ip": "10.77.20.20",
    "destination_port": 443,
    "action": "deny",
    "policy": "LAB-IR-012-BLOCK-01",
    "incident": "LAB-IR-012"
  },
  {
    "time_utc": "2026-11-28T08:05:10Z",
    "device": "EDGE-01",
    "source_ip": "10.77.10.12",
    "destination_ip": "10.77.20.20",
    "destination_port": 443,
    "action": "allow",
    "policy": "baseline-allow-https",
    "incident": "LAB-IR-012"
  }
]
~~~

This is **normalized synthetic data**, not native logs of a specific firewall vendor. It illustrates the block rule appearing active while the valid source stays allowed. Complete confirmation still requires checking active sessions, committed config, and service health.

## 12. Extension Scenario: Internal Host Suspected Compromised

**Context:** EDR detects an anomalous process on `WS-01` and NDR sees it connecting to multiple administrative services in the application zone. Blocking an Internet IP will not stop internal east–west access.

### Adjusted Playbook

1. Identify the machine via host ID/EDR agent ID and session evidence, not solely DHCP IP.
2. Cross-check legitimate admin tasks, approved security tests, and infrastructure changes.
3. Verify EDR isolation capability and management connectivity the EDR agent needs to keep.
4. With sufficient authority and evidence, trigger tested EDR host isolation or NAC quarantine.
5. At segmentation points, temporarily block unauthorized flows toward application zones while preserving approved evidence collection paths.
6. Audit associated identities/sessions; consider revoking sessions and credentials per IR policy.
7. After containment, determine blast radius and eradicate root cause before un-isolating.

**Mistake example:** locking down all of `10.77.30.0/24` just because WS-01 looks suspicious breaks other users, yet the compromised endpoint may still reach another Wi-Fi network or VPN. Controls anchored to **host identity + network location + identity rights** are far more accurate when supported.

### Preserving Recovery Channels

On critical servers or remote endpoints, verify whether isolation severs management access too. If host isolation cuts EDR cloud connectivity, ensure direct console or an out-of-band management path exists; never isolate blindly without recovery access.

## 13. SOAR: Conditional Automation Preventing Loops and Collateral Blocks

Automation helps for repetitive detections, yet faster action demands tighter **evidence- and impact-based guardrails**. The pseudocode below expresses logic and is not directly runnable:

~~~text
on verified_security_event(event):
    incident = open_or_attach_incident(event)
    source = attribute_source_with_trusted_logs(event)

    if source is UNKNOWN or evidence_is_conflicting(event):
        route_to_analyst("INSUFFICIENT_EVIDENCE")
        return

    if source.is_shared_gateway or source.is_critical_infrastructure:
        require_incident_commander_review()
        return

    proposed = minimal_containment_scope(source, event.target, event.service)
    if not rollback_is_available(proposed):
        require_operator_review("ROLLBACK_UNAVAILABLE")
        return

    if not authorization_is_satisfied(incident, proposed):
        request_scope_approval()
        return

    existing = find_rule_by_incident_and_scope(incident.id, proposed)
    if existing:
        record_idempotent_noop_or_approved_extension(existing)
    else:
        result = apply_temporary_containment(proposed, ttl_minutes=30)
        verify_commit_and_policy_id(result)

    if not negative_test_passes() or not positive_test_passes():
        rollback_exact_incident_rule()
        escalate_to_oncall()
        return

    monitor_effectiveness_and_blast_radius()
    schedule_review_before_expiry()
~~~

### Privilege and Action Tiers

| Confidence / Impact | Appropriate Automated Action | Control Gate |
|---|---|---|
| Low | Enrich IOCs, normalize logs, assign ticket | Read-only |
| Medium | Propose narrow rule and impact forecast | Human approver applies |
| High, lab/small scope | Apply time-bound containment if delegated | Audit, expiry, verification, auto-rollback on failure |
| High yet shared gateway / critical infra | Never auto-block broadly | Incident Commander approval and fallback plan |

SOAR workflows must distinguish **API errors**, **pending policy commits**, and **active enforced changes**. On failure, never escalate privileges or auto-block an entire subnet as a fallback.

## 14. Verifying Across Multiple Data Layers

| Observation Layer | Question | Evidence to Collect |
|---|---|---|
| Edge firewall | Is rule active in exact direction, source/destination, and protocol? | Policy ID/UUID, commit log, deny counter |
| WAF | Are requests actually blocked/rate-limited at the app layer? | WAF action, request ID, route/path, trusted client IP |
| Internal segmentation | Can internal source still reach protected targets? | Inter-zone flows, ACLs, NAT/routes |
| EDR/NAC | Did endpoint enter isolation/quarantine properly? | Agent/device ID, timestamped state |
| VPN/Identity | Were suspicious sessions revoked per scope? | Session/revocation events, sign-in logs |
| DNS | Are target domain queries blocked on managed resolvers? | DNS response/action, resolver, and client |
| Application | Can valid users still complete transactions? | SLIs, synthetic probes, access logs |
| SIEM | Can timeline and containment decisions be reconstructed? | Timeline, log references, analyst notes |

### Special Attention to Active Sessions

Many stateful firewalls let **established connections** continue via the session table. Adding a deny rule affects only new sessions on some products/configs; verify exact platform behavior. If existing sessions must be terminated, use controlled session-clearing procedures scoped strictly to the target session—never flush the entire state table when only one session is suspect.

### Special Attention to Failover and Multi-Region

In active/standby or active/active firewalls, rules may need deployment across multiple nodes; in cloud, workloads may span backup NICs, subnets, or regions. Verify policy and logging across HA failover, asymmetric routes, and IPv6. If a rule exists only on the primary path, the source can continue over backup paths.

## 15. Rollback Conditions and Avoiding Self-Inflicted Outages

Rollback must be designed **before applying a rule**:

| Trigger to Stop / Remove | Impact | Right Response |
|---|---|---|
| Source turns out to be shared proxy/NAT | Blocks many innocent users | Remove broad rule; switch to service/session/behavior control |
| Lost management or EDR telemetry | Cannot control or investigate further | Use approved backup admin path; restore previous policy |
| Legitimate service fails post-change | Availability outage | Roll back exact rule ID; check traffic and app health |
| Rule applied in wrong order/zone/region | Wrong blocks or ineffective rule | Restore policy revision, trace path, redeploy with approval |
| Source IP reassigned or changed | Rule blocks wrong new asset | Re-check host/identity mapping, update scope/revoke rule |
| Investigation proves false positive | Unnecessary ongoing block | Remove rule, tune detector, update triage conditions |
| Incident resolved and owner approves reopen | Must restore normal access | Remove only the incident's control; verify post-reopen |

**Precise rollback** requires knowing rule ID/UUID, policy revision, order, context, owner, and management system location. Never delete a rule merely with a similar name, and never clear blocklists shared across other incidents.

## 16. Incident and Evidence Report Template

~~~text
Incident ID: LAB-IR-012
Playbook version: IR-NET-ISOLATE-001 v1.0
Environment: isolated lab
Window (UTC): [start] - [end]
Incident Commander / SOC / Network owner: [assigned]

Alert:
  Source: [trusted log ID and time]
  Observed behavior: [description]
  Confidence: [LOW / MEDIUM / HIGH / CRITICAL]
  Source attribution: [IP/host/identity + NAT or proxy context]
  Target/service: [destination, protocol, port]
  Scope impact: [affected asset/service]

Containment decision:
  Enforcement point: [edge/WAF/EDR/NAC/IAM/...]
  Rule/operation: [exact approved action]
  Incident and change IDs: [ids]
  Approval: [person, time, authorization]
  Expiry: [UTC]
  Baseline backup/policy revision: [reference]

Validation:
  Source denied/isolated: [PASS/FAIL/NOT_TESTED + evidence]
  Approved clients unaffected: [PASS/FAIL/NOT_TESTED + evidence]
  Existing sessions evaluated: [result]
  Management/logging intact: [result]
  HA/IPv6/alternate route evaluated: [result]

Monitoring and outcome:
  Residual traffic observed: [yes/no/unknown + scope]
  False positives / business impact: [details]
  Root cause handled: [yes/no/in progress]
  Rollback/unblock: [time, exact rule, operator, verification]
  Follow-up owner/date: [person and deadline]
~~~

Attach **references** to raw logs, policy versions, test outcomes, and timeline. Never copy credentials, tokens, or unnecessary private data into reports.

## 17. KPIs and Lab Acceptance Criteria

### 17.1. Useful Metrics

| Metric | Definition | Limitations |
|---|---|---|
| Time to validate | Alert time until source is sufficiently verified | Requires synced timestamps; avoid measuring from late ticket creation |
| Time to contain | Confirmation until control actually takes effect | Do not count “command sent” as complete |
| Containment effectiveness | Target flows intended to be blocked are actually constrained | Verify source/destination/service and backup paths |
| Collateral impact | Number of valid services/sources impacted and outage duration | Never report zero false positives without measuring |
| Rollback time | Removal decision until policy and service recover | May depend on policy push or failover timing |
| Evidence completeness | Share of mandatory fields backed by reliable evidence | Distinguish UNKNOWN from zero events |
| Rule hygiene | Expired temporary rules removed/reviewed on schedule | Track duplicate rules and ownerless rules too |

### 17.2. Grading Checklist Table

| Criterion | Expected Standard |
|---|---|
| Identification | Does not confuse NAT/CDN/proxy IP with originating host or user |
| Decision | States confidence, expected impact, authority, and justification |
| Scope | Rule scoped to source/destination/service; leaves unrelated subnets untouched |
| Control | Verifies apply/commit and evaluates established sessions |
| Negative test | Lab source isolated from selected service |
| Positive test | Valid sources retain access and telemetry remains active |
| Rollback | Removes exact temporary rule and restores baseline behavior |
| Reporting | Includes UTC timeline, evidence references, owner, TTL, conclusion, follow-up |

**Fails** if submission shows only a CLI screenshot of “block IP” without enforcement proof, collateral checks, or removal verification.

## 18. Analytical Questions and Extension Exercises

1. WAF reports many malicious requests from a CDN IP. Why shouldn't you immediately block that IP on the edge firewall? What trusted proxy chain checks and controls should you use?
2. Workstation WS-01 changes IP after DHCP lease renewal. Does an old-IP playbook still isolate the device? Which identifiers are more durable?
3. The firewall confirms the deny rule committed, yet IDS still sees the same flow. How do you check session tables, routing, NAT, HA, and sensor placement?
4. Why might a rule applied only to IPv4 or the primary region let the source keep connecting over another path?
5. If EDR host isolation cuts off the host from SOC and the owner lacks a backup management channel, which decision lowers risk?
6. When can blocking be automated, and when is Incident Commander approval mandatory?
7. If a temporary rule expires before investigation concludes, how should the playbook handle extensions without creating permanent isolation?
8. When the compromised source is a service account, why might IP-only blocking be insufficient?

**Answer hints:** (1) CDN is shared infrastructure; extract true IP via trusted proxies and use endpoint/behavior WAF rules. (2) Dynamic IPs get reassigned; use asset/agent IDs, NAC identities, or time-accurate DHCP mappings. (3) New rules may not drop old sessions, or sensors sit upstream of the block or on secondary paths. (4) IPv6/multi-region/HA have distinct enforcement points. (5) Escalate to pick containment preserving management/forensic paths. (6) Base on confidence, scope, granted authority, and blast radius. (7) Audited extension decision with owner and renewed TTL. (8) Tokens/accounts work from other hosts; coordinate IAM revocation and root-cause remediation.

### Extension Exercise: Shared Infrastructure Source

Suppose an alert fires from public IP `203.0.113.22` belonging to a VPN gateway serving hundreds of employees. Only one session from account `lab.suspect` is calling an internal API against policy. Update the playbook to:

- Identify the exact user/session via VPN and IdP logs.
- Prefer terminating that **specific session** or revoking tokens/resetting rights per procedure.
- Preserve valid gateway access for other employees.
- Capture audit records of actor, revoked session, and post-action verification.

This exemplifies **identity-based containment**, reducing collateral impact compared to blocking a shared IP.

## 19. End-of-Lesson Checklist

- [ ] Scope and authority documented for lab devices/sources.
- [ ] Original alert, UTC timeline, and correlated log evidence present.
- [ ] Distinguished public IPs, internal hosts, NAT/proxies/VPNs, identities, and sessions.
- [ ] Distinguished external attack sources from suspected compromised internal endpoints.
- [ ] Selection matrix covers WAF/firewall/EDR/NAC/IAM/DNS by source type.
- [ ] Rule includes narrow scope, owner, incident ID, TTL, and deduplication safeguards.
- [ ] Policy backup, rollback, approvals, and stop contacts established.
- [ ] Checked routing, NAT, IPv4/IPv6, HA, secondary paths, and active sessions.
- [ ] Executed negative and positive tests, recording enforcement logs and collateral checks.
- [ ] Removed temporary controls accurately and verified service recovery.
- [ ] Documented report, KPIs, visibility gaps, and follow-up actions.

## 20. Key Takeaway

An effective playbook to isolate an attack source goes far beyond issuing “deny IP”. It must answer **who the source really is, which path causes harm, which control point fits, what the minimal scope is, who approves, what evidence proves blocking, and when it can be removed**. Coordinating IDS/IPS, WAF, firewalls, VPNs, segmentation, EDR, IAM, DNS, and monitoring limits incident impact while keeping administrative paths and legitimate services intact. Results must be proven through both **constraining dangerous behavior** and **recovering safely**.
