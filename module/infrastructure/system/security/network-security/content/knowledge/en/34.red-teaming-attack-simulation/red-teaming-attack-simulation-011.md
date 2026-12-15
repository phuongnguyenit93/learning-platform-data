# Required Deliverables After a Network Attack Simulation

A **red team / network attack simulation** exercise generates lasting value only when observations become **verifiable evidence, bounded conclusions, explicit remediation ownership, and a retest plan**. Saying "attack succeeded" or handing over a raw vulnerability list is insufficient for managers, the SOC, network engineers, and application owners to decide what to fix.

Within the `SECURITY_NETWORK_SECURITY` module, deliverables must describe the effectiveness of defensive layers—**network segmentation, firewalls, VPNs, AAA, IDS/IPS, DNS protection, wireless networks, and cloud controls**—while showing clearly how detection, monitoring, and response performed. This lesson focuses on **post-simulation outputs**; all scenarios are assumed authorized and executed within scope and Rules of Engagement (RoE).

After completing this lesson, you can identify minimum components of a handover package, read and verify evidence chains, distinguish objective attainment from finding severity, measure detection/response capability, and build remediation plans with clear owners.

## 1. Purpose of Handover: Turning Events into Decisions

Handover is the process of turning simulator observations into **actionable information** for stakeholders:

- **Leadership / risk owners:** Which risks were proven? To what extent were exercise objectives reached? What are the potential impacts and priority decisions?
- **System owners / network team:** Which flows crossed segmentation, firewalls, VPNs, or cloud policies? Which configs, trust assumptions, or exceptions need fixing?
- **SOC / Blue Team / IR:** Which signals appeared? When did alerts, triage, and containment happen? Which links were missed?
- **App / identity owners:** Which privileges or configs allowed the action chain to continue? Who owns remediation?
- **Audit / acceptance teams:** Does data have clear provenance, timestamps, custodians, and conclusion boundaries?

A good outcome does not necessarily mean "the red team achieved every goal." A simulation **blocked cleanly at the right firewall**, paired with timely alerting and solid response coordination, still produces high-value evidence. Conversely, if the red team failed due to test-environment errors, missing permissions, insufficient time, or target downtime, never infer that defenses passed.

### 1.1. Distinguishing Four Types of Outcomes

| Category | Question Answered | Example |
|---|---|---|
| **Scenario outcome** | Was the objective achieved, partially achieved, blocked, or inconclusive? | Could not reach management services from the user zone during the exercise window. |
| **Security finding** | Which weakness, control deviation, or operational gap was proven? | A firewall rule allowed a broader source range than policy intended. |
| **Defensive effectiveness** | How did monitoring, alerting, triage, containment, and comms perform? | SOC received the event yet failed to correlate it with the VPN session. |
| **Recommendations & verification** | Who must fix what, by when, and which test confirms it is fixed? | Narrow the rule, add logging, then re-run one controlled test case. |

One finding may explain multiple scenario steps. One step may trigger multiple IDS, firewall, and EDR events. Avoid counting each alert as a separate vulnerability or lumping everything under a generic "system compromised" label.

## 2. Minimum Deliverable Package

Deliverables can be organized as linked documents and evidence vaults; everything does not have to sit in a single file. Every document needs a **version, author, freeze date, information classification, and controlled storage location**.

| Component | Primary Audience | Required Content |
|---|---|---|
| **01. Executive summary** | Leadership, risk owners | Objectives, high-level outcomes, hypothetical/observed business impact, key risks, decisions required. |
| **02. Scope & RoE recap** | System owners, coordinators, audit | In/out-of-scope assets, timeframes, test accounts, methods, exceptions, approved changes. |
| **03. Attack narrative / timeline** | Network team, SOC/IR | Step-by-step progression, sources/targets, start/stop conditions, observations, and causal links across steps. |
| **04. Findings register** | Control owners, remediation teams | Finding IDs, conditions, root causes, evidence, impact, priority, owners, and verification method. |
| **05. Evidence inventory & preservation** | Forensics, audit, system owners | Catalog of PCAPs/logs/screenshots/configs, hashes, timestamps, sources, permissions, chain of custody, redacted copies. |
| **06. Detection/response assessment** | SOC, detection engineering, IR | Events seen/missed, alert paths, handling timestamps, coverage, containment outcomes, telemetry gaps. |
| **07. Remediation plan** | Network, IAM, cloud, apps | Actions, priorities, owners, dependencies, target due dates, rollout risks, and acceptance criteria. |
| **08. Cleanup & residual-risk record** | Operations, security owners | Cleaned test accounts/agents/data, restored configs, lingering exceptions, accountability sign-off. |
| **09. Retest plan & closure** | Project owners, blue/purple teams | Retest scenarios, pass/fail criteria, fresh evidence, residual-risk acceptance workflow. |
| **10. Technical appendix / handover manifest** | Implementers & auditors | Substantiated ATT&CK mappings, tool list at needed detail, ticket/correlation IDs, environment versions, references. |

A narrow-scope exercise may merge items 03–06 into a single technical report while preserving full traceability. When handing over to multiple teams, issue a **sanitized executive edition** alongside a **restricted-access technical appendix**.

## 3. Locking Down Scope and Exercise Conditions

A report is meaningful only when readers know precisely what was tested and what was not. The closing record must reconcile against pre-exercise approvals, noting any mid-exercise approved changes.

| Field | Required Content |
|---|---|
| `exercise_id`, title, version | Consistent identifier across timelines, evidence, findings, and tickets. |
| Approvers, asset owners | Testing authority and risk-accepting parties. |
| Objectives, success criteria | E.g., verify blocking management-plane access from a specific VLAN. |
| Assets/zones | IPs/prefixes, FQDNs, VLANs/VRFs, VPN groups, cloud accounts/VPCs, DNS, sensors, or systems in scope. |
| Starting points | Test host, subnet, test identity, routes, and VPN path; aligned with objectives. |
| Timeframe | UTC start/end; passive/active windows, halt or pause milestones. |
| Techniques and limits | Permitted checks, load levels, test data types, banned actions, stop conditions, NOC/SOC contacts. |
| Exceptions | Excluded devices, features toggled with approval, altered or incomplete scopes. |
| Coverage | List of scenarios executed, skipped, halted, or lacking sufficient evidence. |

**Conclusion-boundary example:** If only connections from `VLAN-USER` to `MGMT-01:22/TCP` were tested, never report "all management segmentation is secure." Conclusions apply strictly to the **path, source, destination, protocol, and time** actually observed.

### 3.1. Final Status for Each Objective

Avoid forcing every objective into binary "success/fail" labels. A practical status set is:

- **ACHIEVED:** met agreed criteria with in-scope evidence.
- **PREVENTED:** defensive controls blocked the tested step/objective with corroborating evidence.
- **PARTIALLY ACHIEVED:** only part of the success criteria was satisfied.
- **NOT ACHIEVED:** valid scenario executed yet failed criteria; requires root-cause analysis.
- **INCONCLUSIVE:** missing evidence, unsuitable environment conditions, or conflicting signals.
- **NOT RUN:** skipped due to out-of-scope, dependencies, time limits, or stop requests.

`NOT RUN` and `INCONCLUSIVE` must never be counted as `PREVENTED`. Defenses blocking one step do not prove all variants of similar techniques are blocked.

## 4. Writing an Executive Summary for Decision-Makers

The executive summary should stand alone and take only minutes to read. Omit payloads, commands, or raw dumps; focus on evidence-backed conclusions and required decisions.

Recommended structure:

1. **Context:** business objective and control layers evaluated.
2. **Scope:** test vantage points, involved networks/apps, and major limitations.
3. **Outcomes:** which objectives were achieved/blocked/inconclusive, with appropriate confidence.
4. **Impact:** potential access paths or impact vs. impact **that actually occurred**.
5. **Defensive capability:** which detections, responses, and controls worked or failed.
6. **Priorities and decisions:** 2–5 key actions, owners, and confirmation dates.
7. **Residual risk:** unassessed areas or items awaiting approval/remediation.

Sample phrasing in a **simulated exercise**:

> Within the approved window, the exercise team tested the boundary between the user network and the management network. A TCP flow to the management port of a test appliance was allowed by the firewall contrary to expected policy; evidence includes policy logs and matching session IDs. The team performed zero device configuration changes. The SOC logged the allowed connection yet did not raise a high-priority alert. Results prove **one out-of-policy access path** and a monitoring gap on that path; they do not prove external compromise or access to production data. Recommended narrowing the ACL, adding detection, and retesting from the same test source.

Reports must never say "compromised the entire network" when observations only prove connectivity to one service. Adjectives like "critical" or "undetectable" must be substantiated by evidence, scope, and actual scenario conditions.

## 5. Attack Narrative: Action Chain and Network Paths

An **attack narrative** explains *why each step was chosen and how one step enabled the next* in enough detail for defenders to understand, retest, and improve controls. Reports focus on **observations and decision points** without supplying dangerous exploit instructions or real credentials.

Each event should document:

- Step ID and mapped objective;
- UTC timestamp, timezone, and any clock skew;
- source, destination, network zone/VRF, test account, or workload identity;
- authorized testing action executed;
- observed outcome and control allow/deny verdict;
- evidence sources, log/event IDs, confidence notes;
- impact on the next step or reason for stopping.

### 5.1. Sample Timeline of a Controlled Simulation

Illustrative scenario: verifying access restrictions from `VLAN-USER 10.10.10.0/24` to management network `10.10.30.0/24` across firewall `FW-SEG-01`. All data is **simulated**; test targets are authorized and accounts are lab identities.

| UTC | Step | Observation | Supported Conclusion | Evidence |
|---|---|---|---|---|
| `2026-11-20T02:00:00Z` | `S01` — Start & source verification | Test host sits in `VLAN-USER`; routed via `FW-SEG-01`. | Confirmed approved starting point. | `EV-001` |
| `02:03:12Z` | `S02` — Check one admin port | TCP connection from test client to `MGMT-01:22` established. | Reachability to management service exists under tested conditions. | `EV-002`, `EV-003` |
| `02:03:13Z` | `S03` — Rule correlation | Firewall log shows policy `USER-TO-MGMT-EXCEPTION` allowed the session. | Rule creates an exception; source scope of rule needs review. | `EV-004` |
| `02:05:00Z` | `S04` — Telemetry check | SIEM ingested allow log without firing matching alert; SOC confirms no case. | Detection gap for the verified scenario event. | `EV-005`, `EV-006` |
| `02:06:00Z` | `S05` — Stop at proof threshold | No login to appliance or config modification attempted. | Simulation halted before higher-impact actions. | `EV-007` |
| `02:15:00Z` | `S06` — Hot handover | Network/SOC contacts receive finding and remediation ticket. | Notified; remediation status tracked separately. | `EV-008` |

**Proper interpretation:** an established TCP session does not prove SSH login rights, command execution, or appliance takeover. Missing SIEM alerts during the test window do not prove the system "never detects"; verify rules, telemetry routing, trigger conditions, latency handling, and RoE constraints.

### 5.2. Illustrating Links Between Observations and Controls

```mermaid
flowchart LR
    U["Test machine in VLAN-USER"] -->|S02: TCP connect| F["FW-SEG-01"]
    F -->|Unexpected Allow| M["MGMT-01:22"]
    F -->|EV-004: rule log| S["SIEM / SOC"]
    S -->|EV-005: log ingested| A["Check detection"]
    A -->|No matching case| G["Finding: monitoring gap"]
    M -->|No login attempted| X["Halt per RoE"]
```

Diagrams must match reality: if paths traverse NAT, VPN, proxies, or asymmetric routing, include those points. Draw "success" arrows only where backed by matching evidence.

### 5.3. Bounded ATT&CK Mapping

**Observed** behaviors can be tagged with MITRE ATT&CK tactics/techniques to help detection teams share terminology. Mappings must distinguish:

- `attempted` — tested without proving success;
- `observed` — logged by systems or testers;
- `confirmed` — backed by sufficient evidence of step conditions/objectives;
- `not tested` — merely a threat-model hypothesis or possibility.

For example, having a route to SSH **does not automatically** prove Valid Accounts or Lateral Movement occurred. Future hypothetical steps must never be recorded as "executed." Whenever reports cite ATT&CK IDs/names, state the version and mapping rationale; ATT&CK is a behavioral vocabulary, **not a severity scoring method**.

## 6. Evidence Pack: Preservation and Traceability

An **evidence pack** is a verifiable collection of artifacts proving events, defining boundaries, and supporting retests. Tag artifacts with stable IDs like `EV-004` and cross-reference them from timelines, findings, and recommendations.

| Evidence Type | Potentially Useful Content | Limitations / Conditions |
|---|---|---|
| PCAP or flow exports | 5-tuples, timestamps, direction, observation point | TLS/QUIC encrypts content; PCAPs may contain PII, secrets, or out-of-scope traffic. |
| Firewall/IPS/syslog | Rule IDs, actions, zones, NAT, alert/deny reasons | May log only initial packets, one direction, or aggregated events; understand exact semantics. |
| VPN/AAA/IdP audits | Test identities, sessions, privilege levels, timestamps | Account name shows login identity, not necessarily the live human operator. |
| SIEM/EDR/SOAR | Event IDs, rules, cases/tickets, analyst actions, containment | Subject to log lag, deduplication, suppression, or maintenance schedules. |
| Config snapshots | Policy at test time, rule ordering, ACLs, security groups, routes | Strip secrets; record version/commit/change ID; separate intended vs. running state. |
| Screenshots | Config UI, error notices, alert graphs | Must include timestamps and context; standalone screenshots lack rigor. |
| Ops tickets/chats | Approval timestamps, notices, stop orders, fix decisions | Distinguish "notified" from "resolved"; respect recipient access rights. |
| Synthetic canary data | Proves a test flow reached a checkpoint | Avoid real/sensitive data whenever unnecessary. |

### 6.1. Minimum Metadata for an Evidence Item

```json
{
  "exercise_id": "RT-NET-LAB-2026-01",
  "evidence_id": "EV-004",
  "related_step_ids": ["S03"],
  "related_finding_ids": ["F-01"],
  "captured_at_utc": "2026-11-20T02:03:13Z",
  "collector_role": "authorized-test-observer",
  "source_system": "FW-SEG-01",
  "source_type": "firewall-log",
  "observation_point": "USER-to-MGMT policy boundary",
  "original_timestamp": "2026-11-20T02:03:13Z",
  "time_accuracy_note": "checked with infrastructure time source",
  "artifact_uri": "restricted://evidence/EV-004",
  "sha256": "CALCULATE_FROM_THE_ACTUAL_ARTIFACT",
  "redaction": "sensitive identifiers redacted in report copy",
  "custody_note": "original retained read-only; access logged"
}
```

This is an **illustrative structure**, not real evidence. The `sha256` value must be computed from the **exact bytes of the real file**, never copied as a fake string or substituted from a redacted copy in place of the original. When extracting and redacting data, store originals under strict protection and record separate checksums for extracts/redactions.

Record who collected it, with which tool, from which system, and when; log all transfers, receipts, decryptions, or format conversions; enforce storage rules and retention periods. Never claim complete chain of custody if steps or handoff records are missing.

### 6.2. Handling Sensitive Information

- Classify documents: broader access for executive summary; restricted vault for logs, detailed network diagrams, configs, and canary contents.
- Redact passwords, private keys, bearer tokens, session cookies, unnecessary PII, and customer data.
- If out-of-scope real data is accidentally observed, halt related activity, notify RoE contacts, and minimize retention.
- Keep only minimum fields needed for re-verification: session IDs, UTC timestamps, approved test IPs/ports or mock tokens, and evidence hashes.
- Avoid putting reusable exploit payloads or real auth secrets into broadly distributed reports; store controlled technical copies separately if genuinely needed for remediation and authorized.

### 6.3. What Evidence Does Not Prove on Its Own

An `ALLOW` line does not mean the target app received data. A TCP connection to port 22 does not prove an authenticated SSH session. Absence of PCAPs does not mean absence of traffic. An account name in logs does not confirm a real human sat at the keyboard. **Report certainty must match actual observation bounds**.

## 7. Handing Over Detection & Response Results Separately

Red team reviews deliver high value when measuring **detection – triage – response** on simulated activity, even if an early layer blocked the path. Never merely report "SOC detected / missed" without defining timestamps, log sources, rules, and visibility limits.

### 7.1. Detection Scorecard

| Component | Question / Output |
|---|---|
| **Sensor placement** | Did packets/events cross where IDS/IPS, firewalls, DNS monitors, EDR, VPNs, or cloud flow logs could observe? |
| **Telemetry arrival** | Were logs generated and delivered to the SIEM? If delayed or dropped, at which layer? |
| **Detection rule** | Did a relevant rule exist, stay enabled during the test window, and avoid suppression/dedup drops? |
| **Alert** | Did an appropriate alert fire? What are its priority, timestamp, and event ID? |
| **Triage** | Did an analyst claim, classify, and link asset/identity context? |
| **Escalation / containment** | Was notice/blocking/session-lock executed per runbook, who approved, and when? |
| **Recovery / learning** | Were root causes found, detections fixed, playbooks updated, and retests run? |

**Note:** sharing full timestamps, traffic patterns, or test account names with the red/blue teams upfront shifts detection measurements relative to daily operations. State the exercise type explicitly—*blind*, *assumed breach*, *purple team*, or *known test*—and when details were shared with the blue team.

### 7.2. Formulas and Milestones

Let:

- `t0`: time the **detectable target behavior** actually occurred at the observation point;
- `t1`: time the first meaningful alert was generated;
- `t2`: time an analyst claimed/acknowledged handling;
- `t3`: time containment was verified complete.

With consistent milestone definitions:

```text
Detection latency  = t1 - t0
Acknowledgment lag = t2 - t1
Containment time   = t3 - t0
```

In a simulated exercise, `t0=02:03:12Z`, `t1=02:04:00Z`, `t2=02:05:30Z`, and `t3=02:09:00Z` yield:

| Metric for **Example Event** | Result |
|---|---|
| Behavior to alert | 48 seconds |
| Alert to analyst claim | 90 seconds |
| Behavior to verified containment | 5 minutes 48 seconds |

These measure **a single event**, not enterprise Mean Time to Detect (MTTD) or Mean Time to Respond (MTTR). Computing averages requires agreed sample sets, denominators, milestone definitions, and rules for undetected events. Never write "MTTD = 0" when no alert fired; detection time was simply **unobserved** within the window.

If containment happened solely via coordinator directive or tester halt, note clearly **response was exercise-driven**, rather than counting it as independent SOC containment.

### 7.3. Reusable Evaluation States

| Status | Meaning |
|---|---|
| **Observed & alerted** | Signal reached monitoring and triggered a matching alert with traceable IDs. |
| **Observed but not alerted** | Logs/telemetry exist, yet no matching alert fired during observation. |
| **Alerted but not triaged** | Alert fired, yet no verified analyst response occurred. |
| **Triaged but not contained** | Analyst reviewed it, yet containment did not finish within scope/window. |
| **Prevented at enforcement point** | Firewall/IPS/IAM blocked the action with verified logs, not necessarily requiring SOC action. |
| **No observability / inconclusive** | Insufficient collection points to confirm whether it was detected or missed. |

Correlate records across **multiple layers**. For example, an IDS lacking an alert because an upstream firewall already dropped the packet differs fundamentally from a sensor seeing traffic yet failing to trigger its detection rule.

## 8. Findings Register: Writing Remediable Findings

Each finding needs **a concrete, evidence-backed control statement**, explaining safe reproduction preconditions and impact within scope. Key fields:

| Field | Required Content |
|---|---|
| `finding_id`, title, status | Concise, unique, open/mitigating/resolved/accepted. |
| Objective & step links | `exercise_id`, `step_ids`, tactics/techniques if backed by evidence. |
| Assets/network path | Source, destination, zone, policy enforcement point, config version. |
| Preconditions & observations | What must hold to reproduce and what the test observed. |
| Expected vs. actual | How desired policy differs from actual behavior. |
| Evidence | `evidence_ids`, logs/events/tickets, or config snapshots. |
| Root cause | Overly broad rule, misrouting, missing logging, wrong role, etc., with confidence level. |
| Impact | Potential Confidentiality/Integrity/Availability effect; clearly mark hypothetical parts. |
| Priority | Risk level, scope, exploitability, system criticality, compensating controls, certainty. |
| Owner & recommendations | Concrete actions, owner, deadline, and dependencies. |
| Re-verification | Test case, pass/fail criteria, required logs, finding closure criteria. |

### 8.1. Complete Finding Example at Appropriate Detail

**`F-01 — Rule Permits Management Access Broader Than Policy`**

- **Objective:** verify isolation between `VLAN-USER` and `MGMT`.
- **Expected:** management connections to `MGMT-01:22/TCP` from `VLAN-USER` must be blocked.
- **Observed:** at `S02`, test client `10.10.10.25` established TCP connectivity to `10.10.30.10:22`; firewall `FW-SEG-01` logged `ALLOW` under `USER-TO-MGMT-EXCEPTION`. Evidence `EV-002`–`EV-004`.
- **Limitations:** team did not attempt SSH login or modify appliances. Finding proves only **connectivity path and matching rule**; it does not conclude command execution or data access rights.
- **Preliminary root cause:** source condition on an exception rule is overly broad; confirm with rule owner and change history before locking final root cause.
- **Risk:** expands reachability to management interfaces from a lower-trust zone. Priority depends on device sensitivity, authentication controls, and compensating layers.
- **Remediation:** narrow rule source to approved jump hosts, review exception necessity, and ensure default-deny under current policy.
- **Retest:** verify test client is denied on TCP/22, approved jump hosts still administer successfully, and both emit logs/rule IDs; watch for disruption to legitimate admin tasks.
- **Owner:** network control owner; SOC receives a separate detection finding if alerting was absent.

### 8.2. Consistent Priority Assessment

Apply organizational matrices factoring **critical assets, exploitation preconditions, required privileges, exposure from lower-trust zones, observability/response capability, blast radius, and operational risk of fixing**.

Example:

| Priority Tier | Qualitative Interpretation | Expected Response |
|---|---|---|
| **P0 / Critical per internal policy** | Urgent business-impact path with sufficient evidence; requires response escalation per organizational thresholds | Escalate directly via incident workflow and handle at top priority. |
| **P1 / High** | Significant control deviation likely enabling unauthorized access under realistic conditions | System owner establishes mitigations and near-term retest milestone. |
| **P2 / Medium** | Confirmed risk requiring secondary conditions or mitigated by substantial compensating controls | Enter backlog with owner, target date, and verification test. |
| **P3 / Low / Improvement** | Bounded issue or observability/operability enhancement | Handle per cycle and risk-acceptance criteria. |

Never assign P0/P1 merely because a simulated chain "could" hypothetically reach something without realistic preconditions. **CVSS** applies when scoring suitable vulnerabilities; it does not capture attack-path risk, detection latency, or operational impact on its own.

### 8.3. Avoiding Duplicate Findings

If three test steps expose the same overly broad rule, file **one primary finding** citing three supporting paths/evidences. Conversely, firewall logs failing to reach the SIEM and an overly broad firewall rule are **two independent issues** with different owners, fixes, and retests.

## 9. Handing Over Defensive Gaps by Layer

In network security, tie remediation directly to the relevant enforcement point so recipients can execute.

| Layer | What to Verify from Simulation | Handover Guidance |
|---|---|---|
| **Segmentation / VLAN / VRF** | Did east–west and admin flows cross forbidden zones? | Before/after diagrams, offending rules, tests from exact sources/targets. |
| **Firewall / NAT / egress** | Are default-deny, zone policies, NAT, and outbound allowlists enforced? | Policy IDs, 5-tuples, routes, allow/deny logs, exception owners. |
| **VPN / remote access** | Is remote access constrained by identity, group, and device posture? | Group mappings, IP pools, routes, permission checks, and login audits. |
| **AAA / Management plane** | Who logs in, is MFA enforced, are commands restricted, accounting & break-glass compliant? | Role tables, test sessions, AAA logs, emergency account privileges/status. |
| **DNS** | Do resolvers, domain policies, DNS logs, and DoH/DoT controls match objectives? | Query/response logs, policies, encrypted-traffic visibility limits. |
| **Wireless / NAC** | Do guest/employee SSIDs isolate VLANs, identities, and access as designed? | SSID/VLAN mappings, NAC verdicts, and controlled connection results. |
| **IDS/IPS / NDR** | Did sensors see traffic, rules fire, alerts reach SOC, and analysts triage? | Sensor placement, rule IDs, event IDs, detection and handling times. |
| **Cloud / hybrid** | Do security groups/NACLs/cloud firewalls, routes, and peerings constrain workloads properly? | Config state, route tables, flow logs, asset owners, policy versions. |
| **Logging / SIEM** | Are sources, timestamps, rules, identities, and context sufficient for correlation? | Telemetry mappings, retention, parser/detection gaps, and retest plans. |

Recommendations must weigh operational cost: narrowing a firewall rule may break valid dependencies; deploying MFA/AAA out of order may lock admins out of gear. Pair proposals with **rollback plans, change owners, maintenance windows, and positive controls** to keep business operations healthy.

## 10. Remediation Plan and Acceptance Criteria

A generic list saying "improve security" cannot be verified. Every item needs **quantifiable or testable** actions, assigned owners, priorities, dependencies, and status.

| ID | Action | Owner | Acceptance Evidence | Dependencies |
|---|---|---|---|---|
| `R-01` | Narrow `USER-TO-MGMT-EXCEPTION` to approved jump-host sources | Network | Negative test result from user VLAN and positive test from jump host; matching rule logs | Confirmed list of valid admin hosts, change ticket, rollback. |
| `R-02` | Build/tune detection for cross-zone management-plane access | SOC / detection engineering | Test event matches rule, alert includes context, analyst claims in right queue | Parsers, MGMT asset list, zone mappings, log read rights. |
| `R-03` | Add `src_zone`, `dst_zone`, `policy_id` fields to SIEM pipeline if logs support | Logging / SIEM | End-to-end events carry complete fields and consistent UTC timestamps | Log source configs, schemas, retention. |
| `R-04` | Audit all exception rules sharing the same purpose | Network control owner | Rule inventory with owners, business justifications, expiry dates, breadth review | Inventory and change history. |
| `R-05` | Add segmentation test case to post-change checks | Network QA / security | Repeatable test saving pass/fail evidence | Test harness, authorized test endpoints. |

Operational trackers should also include `priority`, `target_date`, `ticket_id`, `risk_acceptance`, and `retest_status`. When one finding spans multiple actions, define **finding closure criteria**; closing an engineering ticket alone does not prove the control works.

### 10.1. Phased Action Plan

- **Immediate incident-process action:** for active risks or signs outside simulation, hand to system owners/IR; record what was mitigated and what remains.
- **Short-term:** remove erroneous exception rules, disable uncleaned test identities, fill missing logs, verify post-change availability.
- **Medium-term:** strengthen segmentation, RBAC/AAA, IDS/IPS rulesets, DNS/egress controls, and SOC playbook tuning.
- **Long-term:** build automated regression checks, periodic policy reviews, coordination drills, and follow-up exercises to measure progress.

Concrete deadlines must be approved by risk owners and implementation teams based on live environments—never assume "every P1 must finish in X days" unless organizational policy states it.

## 11. Cleanup and Recovery: Mandatory Deliverables

An exercise is not operationally over when the red team stops testing. Accounts, keys, agents, routes, rules, test files, or mock data may remain. The **cleanup report** must list every item and its verified status.

| Item | What to Confirm | Handover Evidence |
|---|---|---|
| Test accounts/credentials | Disable or revoke issued accounts, tokens, SSH/API keys; rotate secrets if ROE requires | IAM/AAA/IdP audit logs or change tickets. |
| Test software/agents | Remove in-scope test tools/agents deployed by testers; confirm zero lingering test services/tasks | Installed-software list and endpoint-owner confirmation. |
| Temporary config changes | Revert rules, routes, proxy exceptions, tunnels, and logging tweaks made for testing | Before/after config diffs and rollback approvals. |
| Canary data | Delete/revoke markers, mock files, authorized copies; verify real data untouched | Data-owner confirmation record. |
| Logs and evidence | Retain audit-required evidence with restricted access and retention; purge uncontrolled copies | Manifest, retention policy, handover log. |
| Services and alerts | Verify health, alert/suppression rule states, and normal connectivity post-test | Monitoring snapshot, NOC/SOC confirmation. |
| Sessions and comms channels | Close test sessions, update incident/change tickets, announce window closure | Ticket closures, coordinator confirmation. |

If an item cannot be completely removed or an exception remains, log a **residual item** with owner, rationale, deadline, and risk. Never declare "100% clean" without logs or asset-owner verification.

Whenever exercise behavior touches out-of-scope systems or causes disruption, follow the agreed reporting and recovery workflow; handover documentation must preserve exact timestamps and actual decisions.

## 12. Retest: Proving Improvements Actually Work

Retesting is not merely repeating the initial simulation step. Measure **both directions**:

1. **Negative control:** previously out-of-policy flows/actions are now blocked.
2. **Positive control:** legitimate operations continue working, avoiding fixing security by breaking services.
3. **Detection/response:** telemetry fires contextualized alerts and the SOC claims/handles per runbook when detection is part of the objective.
4. **Regression:** changes do not open equivalent gaps or bypasses via IPv6, VPNs, cloud gateways, APIs, or fallback rules where relevant.

Each retest must lock the **policy version and environment** alongside new evidence IDs. When a finding cannot yet be fixed, its status remains **open**, **mitigated with compensating control**, or **risk accepted** by proper authority—never flip to `resolved` simply because a plan was written.

### Example Closure Criteria for `F-01`

| Case | Objective | Required Evidence |
|---|---|---|
| From `VLAN-USER` → `MGMT-01:22` | TCP fails to establish; firewall blocks per expected rule | Client output, deny log, matching source/destination/timestamp. |
| From approved jump host → `MGMT-01:22` | Connectivity and auth succeed per role | Allow + AAA logs, valid operational confirmation. |
| Cross-zone test session generated | SOC receives alert if policy requires | Alert/case ID, timestamp, asset/zone context, triage outcome. |
| Alternate paths if in scope | No bypass via VPN/IPv6/secondary route | Routes, policies, and test logs for every approved path. |

If a target endpoint is simply down, a failed connection is **insufficient** to prove a deny rule works. Similarly, deny logs from an old session or different flow do not suffice.

## 13. Handover and Acceptance Workflow

### 13.1. Recommended Sequence

1. **Close exercise window:** confirm stop conditions, verify operations halted, preserve test data, confirm zero unintended operational impact.
2. **Internal quality check:** reconcile timelines, evidence IDs, red/blue logs, test targets, NAT records, and system states; separate observations from inferences.
3. **Technical review with control owners:** verify config versions, fix owners, dependencies, and unverified hypotheses.
4. **Hot handover for urgent risks:** escalate immediately via incident workflow if intervention is needed; log ticket.
5. **Finalize executive report and appendices:** check confidence ratings, exclusions, redactions, and distribution limits.
6. **Deliver remediation register:** owners, milestones, risk acceptances, acceptance test cases, and ticket trackers.
7. **Confirm cleanup:** asset owners confirm accounts, temp rules, and evidence vaults—or sign off on open residual items.
8. **Lessons learned / purple-team debrief:** review misses, communication workflows, triage, and recovery; agree on new detection tests.
9. **Retest and close findings:** use fresh evidence confirming both blocks and legitimate operations; update final status.

Hold **two tailored briefings**: a brief session for risk decision-makers and a technical session for network/SOC/IR/app owners. Both reference the exact same `exercise_id`, `finding_id`, and verified figures to prevent conflicting interpretations.

### 13.2. Acceptance Criteria for the Handover Package

A deliverable package is **ready for acceptance** when:

- Every ROE objective has a final status or documented reason for not running.
- Every major conclusion points to evidence with source, timestamp, and storage location.
- No phrasing exaggerates impact beyond observed facts.
- Findings have owners (or clear assignment queues) and verification steps, not just symptom descriptions.
- Detection results explicitly state telemetry presence/absence, timing milestones, and limits.
- All authorized actions are closed, cleanup completed, or residual items recorded.
- File catalog, classification, recipient permissions, and version are confirmed.
- Disagreements among red team, networking, and SOC are recorded rather than editing narratives to "match" without evidence.

**Document acceptance** does not equal **accepting security risk**, nor does it mean **all findings are fixed**. These three decisions belong to distinct processes and authorities.

## 14. Structured Handover Sample

Below is a **purely descriptive** YAML template. Device names, IDs, and timestamps are entirely fictional. Protect real data and use an appropriate evidence management system.

```yaml
exercise:
  id: "RT-NET-LAB-2026-01"
  title: "Simulation of USER-to-MGMT segmentation"
  status: "completed"
  scenario_type: "authorized-red-team-simulation"
  report_version: "1.0"
  finalized_at_utc: "2026-11-20T09:00:00Z"
  scope:
    source_zone: "VLAN-USER"
    target_asset: "MGMT-01"
    enforcement_point: "FW-SEG-01"
    approved_window_utc: "2026-11-20T02:00:00Z/2026-11-20T03:00:00Z"
    excluded_actions: ["device-login", "configuration-change"]
  objectives:
    - id: "OBJ-01"
      description: "Check management-plane segmentation"
      outcome: "achieved"
      outcome_note: "TCP access path observed; no SSH login attempted"
      evidence: ["EV-002", "EV-003", "EV-004"]
  steps:
    - id: "S02"
      timestamp_utc: "2026-11-20T02:03:12Z"
      action: "bounded-connectivity-check"
      observation: "tcp-connection-established"
      evidence: ["EV-002", "EV-003"]
  findings:
    - id: "F-01"
      title: "Overly broad USER-to-MGMT firewall exception"
      status: "open"
      observation: "Unexpected allow at firewall policy boundary"
      evidence: ["EV-002", "EV-003", "EV-004"]
      owner: "network-policy-owner"
      remediation: "Restrict source to approved management hosts"
      retest_case: "RT-F01-VERIFY"
  defensive_observations:
    - id: "D-01"
      result: "observed-but-not-alerted"
      evidence: ["EV-005", "EV-006"]
      improvement_owner: "soc-detection-owner"
  cleanup:
    status: "verified-with-exceptions"
    pending_items: ["Confirm retention expiry of redacted test export"]
    responsible_owner: "exercise-coordinator"
  limitations:
    - "One approved source, destination and TCP port"
    - "No authentication or command execution tested"
    - "No inference about untested network paths"
```

**Semantic note:** `outcome: achieved` here states only that the objective of **proving a connectivity path per scenario** was met. It does not imply appliance admin takeover. `completed` marks exercise status; findings may stay `open` and cleanup may retain pending items.

### 14.1. Deliverable File Manifest (Suggested Logical Naming)

```text
RT-NET-LAB-2026-01/
  README-HANDOVER.md
  01-EXECUTIVE-SUMMARY.pdf
  02-SCOPE-AND-ROE.pdf
  03-TECHNICAL-TIMELINE.md
  04-FINDINGS-REGISTER.csv
  05-DETECTION-RESPONSE-SCORECARD.csv
  06-REMEDIATION-AND-RETEST.csv
  07-CLEANUP-AND-RESIDUAL-RISK.md
  EVIDENCE-MANIFEST.csv
  evidence-restricted/   # Access-controlled original artifacts
```

This is an **illustrative layout**, not a requirement to generate these exact files in this lesson. The manifest must map `EV-xxx` entries to URIs, hashes, sources, and permissions. Never dump raw logs or sensitive data into the executive file merely to make recipients feel "everything is documented."

## 15. Common Handover Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Writing only "red team succeeded" | Managers cannot tell what broke or what was proven | State objectives, steps, evidence, and true scope. |
| Attaching screenshots alone | Hard to verify sources, timestamps, and sessions | Include evidence manifest, event IDs, logs, and checksums. |
| Mixing hypothetical events with real actions | Inflates conclusions, risks bad decisions | Tag `attempted/observed/confirmed/not tested`. |
| Reporting only exploits while ignoring defense | Unknown how monitoring/response performed | Include a detection scorecard and defined timing milestones. |
| Saying "no alert" instead of "no logs" | Misdiagnoses the missing component | Check sensor placement, pipeline, rules, and triage. |
| Vague recommendations | No testable remediation work | Specify action, owner, target, dependencies, and retest case. |
| Omitting cleanup | Lingering test accounts, exceptions, or agents | Require asset-owner checks and residual-risk records. |
| Using CVSS as the sole campaign metric | Misprioritizes and ignores defense/business factors | Assess risk by context, real outcomes, and compensating controls. |
| Failing to classify/restrict recipients | Leaks network maps, credentials, or sensitive evidence | Separate executive and technical annexes; redact and enforce RBAC. |
| Closing findings on ticket "Done" | Fix effectiveness and service safety remain unproven | Run negative/positive retests, verify logs, record versions. |

## 16. Final Pre-Release Checklist

- [ ] Includes `exercise_id`, version, freeze date, document owner, classification, and recipient permissions.
- [ ] Scope, RoE, test window, sources/targets, accounts, and exceptions locked.
- [ ] Every objective carries `ACHIEVED/PREVENTED/PARTIALLY ACHIEVED/NOT ACHIEVED/INCONCLUSIVE/NOT RUN` with rationale.
- [ ] Timeline contains UTC timestamps, sources/targets, preconditions, outcomes, event IDs, and evidence links.
- [ ] Attack narrative lists only executed actions, separating hypotheses or RoE halts.
- [ ] Evidence pack includes provenance, hashes where applicable, custody, storage location, and redacted copies.
- [ ] SOC scorecard records observation, alerting, triage, response, and timing-metric limits.
- [ ] Findings specify expected/actual, root cause at reasonable confidence, impact, priority, and owner.
- [ ] Recommendations pinpoint config/policy/process changes, rollbacks, and acceptance criteria.
- [ ] Cleanup confirmed by asset owners or tracked as residual items with accountable owners.
- [ ] Retest includes test cases, environment, positive/negative controls, expected logs, and final status.
- [ ] Executive summary omits secrets, unnecessary PII, and exaggerated wording.
- [ ] Stakeholders received the exact version; risk-acceptance decisions documented separately.

**Core principle:** The value of a network attack simulation lies in linking **objectives → observations → evidence → control gaps → decisions → re-verification**. A successful handover empowers the organization to strengthen **prevention**, **detection**, and **response** within the exact bounds proven by the exercise.

## References

- [NIST SP 800-115 — Technical Guide to Information Security Testing and Assessment](https://csrc.nist.gov/pubs/sp/800/115/final): guidance on planning, executing, and reporting security assessments.
- [MITRE ATT&CK — Enterprise Matrix](https://attack.mitre.org/matrices/enterprise/): tactic/technique vocabulary for interpreting observed behaviors.
- [MITRE ATT&CK — Data Sources](https://attack.mitre.org/datasources/): maps behaviors to telemetry types needed for detection.
- [NIST Cybersecurity Framework 2.0](https://www.nist.gov/cyberframework): govern, identify, protect, detect, respond, and recover functions.
- [NIST SP 800-53 Rev. 5 — Security and Privacy Controls](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final): AC, AU, CA, IR, RA, SC, and SI control families for mapping findings to mitigations.
- [PTES — Reporting](http://www.pentest-standard.org/index.php/Reporting): reporting structure and communicating findings in security testing.
