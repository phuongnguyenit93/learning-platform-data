# Post-Incident Review and Action Items in Network Incident Response

## 1. Overview: Resolving the Incident Is Not the Finish Line

An operations team can restore a VPN, fix a firewall rule, or block an attack source within minutes. However, simply writing "service restored" and closing the ticket leaves the organization blind to why alerts were missed, which coordination workflows failed, whether the fix introduced new risks, and what must change so the incident does not recur.

A **post-incident review (PIR)** is a structured evaluation conducted **after an incident is under control**, grounded in evidence and the experiences of participants. A PIR turns lessons learned into verifiable improvement decisions. An **action item** is a concrete piece of work arising from the PIR, with an owner, due date, completion criteria, and a method to verify effectiveness.

In the **SECURITY_NETWORK_SECURITY** module, PIR applies to incidents involving network segmentation, firewalls, VPNs, IDS/IPS, connection authentication, DNS, wireless networks, cloud infrastructure, intrusion detection, and traffic analysis. The same process works for outages, outage-causing misconfigurations, attack traffic, DNS hijacking, anomalous links, or access-policy violations.

After this lesson, learners will be able to:

- Explain the purpose, timing, and outputs of a PIR.
- Prepare evidence, construct a timeline, and distinguish verified facts from hypotheses.
- Analyze direct causes, contributing causes, and systemic weaknesses.
- Facilitate a review focused on learning, systemic accountability, and improvement decisions.
- Write clear action items with an owner, deadline, priority, verification evidence, and closure criteria.
- Measure the effectiveness of changes with data: impact scope, detection, remediation, recurrence, and side effects.
- Handle data-protection, legal, and evidence-integrity requirements throughout the review.

> **Distinction:** *Incident response* aims to minimize impact and recover safely; *post-incident review* aims to understand the incident, find gaps in defenses, and improve the system. A PIR does not replace forensic investigation, legal review, or disciplinary processes when those are required.

## 2. When Should a PIR Be Held?

Not every alert requires a lengthy meeting. Establish **trigger thresholds** based on severity, impact, and opportunity for significant learning.

| Situation | Suggested Review Level | Rationale |
|---|---|---|
| Confirmed security incident affecting data, access rights, or integrity | Full PIR, coordinated with security and data owners | Scope of consequences, control gaps, and notification obligations |
| Critical service outage exceeding defined error budget or SLO | Full PIR | Improve architecture, detection, and recovery |
| Firewall/IDS/IPS change blocking legitimate traffic broadly | Full or lightweight PIR depending on impact | Change control, testing, rollback, monitoring |
| DNS, VPN, or cloud routing incident causing localized disruption | Lightweight or full PIR depending on scope | Lessons on dependencies and separation of duties |
| Alert noise, near miss, or attack prevented before user impact | Short review capturing useful findings | Fix weaknesses before real impact occurs |
| Known issue, low impact, nothing new discovered | Update incident and trend tracking | Avoid repetitive meetings while still tracking recurrence count |

Internal policy sets mandatory thresholds. A practical approach is to trigger a PIR when an incident has **high severity**, **significant business impact**, **cross-team coordination**, **recurrence likelihood**, or **uncovered an important gap**; use a lighter template for remaining cases.

**Timing:** hold it once immediate danger is controlled and initial facts are gathered, before participants' memories fade. An early debrief can be held with the report updated later if awaiting forensics, vendor findings, or additional analysis. Missing evidence must be marked **unverified**—never fill gaps with guesswork.

### 2.1. Minimum Prerequisites Before Convening the Review

- The incident has a clear **incident ID**, classification, and facilitator.
- Current status is known: recovered, under monitoring, or risk still active.
- Required records have been collected before retention expiry: firewall, DNS, VPN, proxy, NetFlow/IPFIX, IDS/IPS, cloud audit, SIEM, and scoped PCAPs.
- A preliminary timeline and open questions are ready.
- Involved stakeholders have the opportunity to contribute context on decisions, actions, and impact.
- Appropriate access controls are applied to evidence containing sensitive data.

Do not delay recovery solely to capture perfect evidence for a PIR; prioritize safety, containment, and impact reduction. Whenever changing live state, record the timestamp and rationale.

## 3. Required Outputs of a Useful PIR

A PIR report should be concise enough for management to grasp the risk while specific enough for engineers to re-verify. Minimum outputs:

1. **Executive summary:** what happened, who was affected, final state, confidence level of conclusions.
2. **Impact scope:** confidentiality, integrity, availability; affected services, users, regions, duration, and involved data.
3. **UTC timeline:** milestones of progression, detection, coordination, containment, recovery, monitoring; evidence sources.
4. **Root/contributing analysis:** triggering event, direct failure mechanism, contributing conditions, controls that did not perform as expected.
5. **Response evaluation:** what sped up resolution, what slowed it down, which decisions were made with incomplete information.
6. **Action item list:** owner, priority, deadline, completion criteria, independent verification, and status.
7. **Residual risk and unknowns:** unverified hypotheses, external dependencies, risk-acceptance rationale if any.
8. **Post-PIR follow-up:** progress reviewer, re-measurement date, and PIR closure criteria.

A PIR that merely "held a meeting" without assigned work items and verification methods is just note-taking and leaves the learning loop incomplete.

## 4. Collecting and Protecting Evidence

Network incidents can scatter traces across many layers and systems. Anything not captured promptly may vanish due to log rotation, short retention, auto-scaling, device reboots, or DNS cache TTL expiration.

### 4.1. Evidence by Component

| Component | Useful Evidence | Typical Questions |
|---|---|---|
| Firewall, ACL, security group | Config diff, rule version, policy hit/drop, change record | Which rule blocked/allowed traffic? Who approved, deployed, and rolled back? |
| Router, switch, SD-WAN | Routing events, BGP/OSPF changes, interface errors, queue drops | When did the path change? Which hop dropped connectivity? |
| VPN/ZTNA, IAM | Auth success/failure, policy decisions, tunnel health, session logs | Who lost access—authentication failure or transport failure? |
| DNS | Query/response logs, SERVFAIL/NXDOMAIN, TTL, resolver health | Was there misresolution, resolver overload, or DNS poisoning? |
| IDS/IPS/NDR/SIEM | Alerts, signature IDs, rule deployment, blocked sessions, triage notes | Were alerts accurate—any false positives or missed detections? |
| Reverse proxy, LB, WAF | Request IDs, status codes, upstream latency, backend health, WAF decisions | Did the fault come from client, proxy, backend, or WAF policy? |
| PCAP/flow telemetry | Timestamps, 5-tuple, RTT, retransmissions, RSTs, NetFlow/IPFIX | Which packets were observed, on which sensor, was there packet loss? |
| Cloud/Kubernetes | Audit trail, route tables, network policies, workload events, control-plane logs | Were resources, policies, or active regions modified? |
| Host/application | Kernel/network counters, app traces, error logs, resource metrics | Did the backend receive requests, read sockets, and respond? |
| Process and communication | Incident channel, tickets, approvals, decisions, handover | Which actions occurred based on what information? |

**Record confidence per source:** whether clocks were synced; whether sensors sit before or after NAT; whether PCAP dropped packets; whether logs were sampled or redacted; whether configuration snapshots from the incident window were preserved.

### 4.2. Preservation and Access Control

- Link evidence to the **incident ID**, source, collection time, collector, classification level, scope, storage identifier, and checksum where appropriate.
- Use a protected repository with encryption in transit and at rest, least-privilege IAM, and access logging. Avoid pasting raw PCAPs, credentials, cookies, bearer tokens, customer data, or sensitive server details into meeting notes or public tickets.
- If chain of custody is required, record hashes of original files, timestamps, tools, custodians, and transfer/access history. A hash verifies integrity against a trusted reference value; it does not by itself prove origin.
- Keep **originals** strictly controlled; use **data-minimized extracts** for discussion. Retention periods, legal holds, and deletion rules must follow policy; a PIR does not automatically authorize indefinite evidence retention.
- Separate widely shared reports from restricted appendices. If an active investigation or notification obligation is underway, coordinate with the responsible teams before broad distribution.

Discussions should capture **system behavior** without exposing secrets or unnecessary personal data. Reference original evidence IDs in the repository instead of copying sensitive content into reports.

## 5. Building an Evidence-Based Timeline

A timeline turns vague accounts like "the network started failing in the afternoon" into a verifiable sequence of events.

### 5.1. Milestones to Separate Clearly

| Symbol | Meaning | Example Determination |
|---|---|---|
| `T_start` | Earliest confirmed symptom/impact timestamp | Synthetic probe failed or first request dropped |
| `T_detect` | When the system or operator detected it | Alert generated or first user ticket opened |
| `T_ack` | When someone took coordination ownership | Incident commander accepted the case |
| `T_contain` | When spread was halted or impact bounded | Segment isolated, rule rolled back, verified IOC blocked |
| `T_recover` | When service/controls met recovery criteria | Health checks and test traffic passed criteria |
| `T_close` | When emergency response formally ended | Response phase closed; post-incident monitoring continues |

**Do not treat these milestones as interchangeable.** Isolating a machine may reduce risk before the service recovers; service recovery may happen before root cause is identified. `T_start` usually marks "earliest timestamp with evidence," not necessarily when the initial cause arose.

Metrics computable from agreed definitions:

~~~text
Time to detect          = T_detect  - T_start
Time to acknowledge     = T_ack     - T_detect
Time to contain         = T_contain - T_start
Time to recover         = T_recover - T_start
Post-recovery follow-up = T_close   - T_recover
~~~

Do not subtract timestamps blindly when sources are unsynchronized. Align precision, timezone (prefer UTC), missing data intervals, and rules for multi-wave incidents. When reporting MTTD/MTTR across multiple incidents, state explicitly whether MTTR means **mean time to recover**, **mean time to resolve**, or another definition.

### 5.2. Example Timeline

Hypothetical scenario: after an IDS/IPS policy change, legitimate API traffic from the VPN zone was dropped. All timestamps below are **illustrative data**, not a real incident.

| UTC | Event | Evidence | Conclusion Status |
|---|---|---|---|
| 09:00 | New IDS/IPS rule applied to VPN ingress | Change ticket and policy version | Confirmed |
| 09:03 | First API calls from VPN range had sessions dropped | Policy hit/drop logs | Confirmed |
| 09:07 | VPN synthetic test alerted on rising errors | Monitoring alert | Confirmed |
| 09:10 | On-call acknowledged incident and triaged severity | On-call ack/ticket | Confirmed |
| 09:16 | Team diffed pre/post-deployment policies | Config diff | Confirmed |
| 09:21 | Decision made with authorized approver to roll back change | Incident channel/change log | Confirmed |
| 09:24 | Rollback completed; drops matching new rule stopped | Config audit and IDS/IPS metrics | Confirmed |
| 09:28 | Synthetic tests, error rates, and user traffic returned to baseline | Dashboard and VPN tests | Confirmed |
| 10:00 | Response phase ended; PIR opened | Incident record | Confirmed |

By the definitions above: detection took 4 minutes from first drop (09:03→09:07), acknowledgment took 3 minutes (09:07→09:10), containment at 09:24 after 21 minutes, and recovery at 09:28 after 25 minutes. **These numbers hold only for the stated timestamps** and cannot be extrapolated to individual user impact duration.

~~~mermaid
flowchart LR
    A["09:00 Policy change"] --> B["09:03 API drops"]
    B --> C["09:07 Alert"]
    C --> D["09:10 On-call ACK"]
    D --> E["09:21 Rollback approved"]
    E --> F["09:24 Rollback"]
    F --> G["09:28 Recovery verified"]
    G --> H["PIR and action items"]
~~~

Explicitly distinguish "what is verified" from "what is inferred." For example, without client-side PCAP, one cannot claim every user request was dropped—only the sessions recorded in logs can be confirmed.

## 6. Cause Analysis: Multiple Layers Instead of One Individual

A good PIR separates at least four layers:

1. **Symptom/impact:** VPN users received timeouts reaching the API.
2. **Direct failure mechanism:** IDS/IPS dropped sessions matching a specific signature/rule.
3. **Triggering event:** deploying the new policy at 09:00.
4. **Contributing systemic conditions:** overly broad rule scope, lack of testing with legitimate VPN traffic, all-at-once rollout, and alerts not segmented by user group.

Simply writing "engineer misconfigured rule" does not explain why such a change passed validation or why the system failed to detect and limit the blast radius. A **blameless** approach examines the information, tools, processes, and working conditions present when participants made decisions. It does not mean ignoring security obligations or defined accountability.

### 6.1. Evidence-Backed Five Whys

Hypothetical example:

| Question | Evidence-Based Answer |
|---|---|
| Why couldn't VPN users call the API? | IPS dropped sessions under rule X, observed in policy hit logs |
| Why did rule X drop legitimate traffic? | Match condition covered normal request patterns, reproduced in test environment |
| Why was that match condition deployed broadly? | Rollout applied directly across all VPN ingress without canarying |
| Why was there no canary? | Policy pipeline lacked canary-group support or mandatory validation gate |
| Why wasn't user impact caught beforehand? | Regression suite lacked VPN scenarios and alerts aggregated by API without splitting VPN source |

**Five Whys is not a machine for finding "one absolute root cause."** Multiple parallel causal chains can exist: faulty policy, unsafe rollout, lacking monitoring dimensions, slow rollback, insufficient training. If an answer lacks evidence, tag it `hypothesis` and create a verification task.

### 6.2. Event-Tree and Defense-Layer Analysis

~~~mermaid
flowchart TD
    U["Impact: API timeouts over VPN"]
    U --> M["IPS drops legitimate sessions"]
    M --> R["Overly broad signature/policy match"]
    M --> L["Unphased rollout"]
    U --> D["Slow detection"]
    D --> T["No pre-deploy synthetic test from VPN"]
    D --> O["Dashboard lacks VPN dimension"]
    U --> C["Prolonged recovery"]
    C --> P["Rollback requires multi-step manual approvals"]
~~~

Questions specific to **security** incidents:

- Which defense layers should have prevented or limited the incident? E.g., segmentation, MFA, DNS filtering, IDS/IPS, egress control, cloud security groups.
- Which detection points should have fired sooner? Which logs/alerts were missed due to retention, queries, thresholds, or missing ownership?
- Once detected, what hindered containment? Missing permissions, unclear playbooks, vendor dependencies, or incomplete asset inventory?
- During recovery, were attacker paths reopened or critical controls bypassed? Are temporary workarounds documented with deadlines and tracking owners?
- Is there evidence of unauthorized access or impacted data? If not, record "unverified"—never equate absence of alerts with "no intrusion occurred."

### 6.3. Evaluating Boundaries of Responsibility

The component throwing an error message is not always where the fault originated. For example, a `504` from a reverse proxy could stem from an app waiting on a database, packet loss between proxy and backend, connection pool exhaustion, or upstream DNS. The PIR must correlate PCAPs, server logs, proxy timings, firewall decisions, and traces to distinguish them.

Similarly, a network configuration patch may restore connectivity while leaving a control gap behind. Declare "fixed" only when both **functionality** and **relevant security requirements** are verified.

## 7. Evaluating Response Quality

Do not limit a PIR to technical causes. How an incident unfolds also depends on observability, information, and operational decisions.

| Phase | Review Questions | Improvement Opportunities |
|---|---|---|
| Preparation | Were path diagrams, inventory, owners, config backups, playbooks, and tests ready? | Standardize inventory, drills, baselines |
| Detection | Could on-call act on alerts? Were there false positives or false negatives? | Reduce noise, tune rules, improve triage |
| Triage | Were scope, severity, and evidence preservation handled correctly? | Triage checklists, log correlation, severity guide |
| Coordination | Who was incident commander? Were tasks delegated and stakeholders updated? | Role clarity, escalation, fallback comms |
| Containment | Was impact bounded without destroying evidence or causing unintended outages? | Safe blocking methods, runbooks, streamlined approvals |
| Eradication | Were persistent causes/compromises removed and credentials revoked appropriately? | Persistence checks, rules, IOCs, hygiene |
| Recovery | Were there verification criteria for connectivity, security, and business logic? | Synthetic tests, canary, rollback and rollback verification |
| Post-incident | Was evidence sufficient? Do action items have owners and impact metrics? | Track MTTD/MTTR, review cadence, centralized tracking |

Also record **what went well**: dashboards that sped up scoping, on-call having right-sized permissions, app and network teams coordinating through one incident commander, or canarying that limited blast radius. Good practices should be preserved and scaled when supported by evidence.

When communication issues occur, describe observable behavior and contributing conditions—for example, "during the first 12 minutes no owner confirmed checking VPN ingress"—rather than personal judgment. The goal is to improve decision speed and accuracy.

## 8. Writing Actionable and Verifiable Action Items

"Improve monitoring" is not a good action item. An action item must be a concrete change that can be assigned, reviewed, and verified against completion conditions.

### 8.1. Action Item Template

| Field | Required Content |
|---|---|
| ID and links | `AI-INC-042-01`, linked to incident/PIR and evidence |
| Problem and evidence | Observed failure mode or vulnerability; specific logs/traces/configs |
| Desired outcome | What must change to prevent, detect, or reduce impact |
| Concrete measure | Policy change, added tests, alerts, runbook, access controls, etc. |
| Owner | **One** person accountable through closure; contributors may assist |
| Priority | Based on risk, impact, recurrence likelihood, and implementation speed |
| Due date | Committed date; if blocked/dependent, record dependencies and review milestones |
| Acceptance criteria | Independently verifiable conditions before marking Done |
| Validation / rollout | Tests, environment, pre/post monitoring, rollback plan |
| Status and closure evidence | Open/In progress/Blocked/Done/Verified/Risk accepted; link to results |

Having **one accountable owner** does not mean one person builds everything alone. For cross-team changes, assign a coordinator with priority authority; split into smaller action items with explicit dependencies.

### 8.2. From Vague Promises to Closable Actions

| Vague | Better Action Item |
|---|---|
| "Fix IPS rule" | "Narrow rule X so it does not match legitimate API requests from VPN per confirmed traffic samples; add replay test; deploy canary; compare pre/post policy hits" |
| "Add monitoring" | "Add synthetic API probes from VPN A/B every 1 minute; alert after N consecutive failures; verify alerting and escalation to on-call" |
| "Enable fast rollback" | "Create versioned IDS/IPS rollback playbook executable within 5 minutes when triggers cross threshold; drill with on-call, capture audit logs, and test post-rollback traffic" |
| "Update documentation" | "Diagram client VPN→firewall→IPS→LB→app request path and owner table; verify accuracy with network/app representatives; link in incident runbook" |
| "Prevent recurrence" | "Add mandatory pre-deploy policy test gate; track test pass rate and regression catches across the next three rollout cycles" |

**Acceptance criteria** focus on verified outcomes, not merely "PR merged" or "document published." For example, an alert is only complete when it fires accurately on test data, reaches the on-call responder, and produces the expected action under defined conditions.

### 8.3. Example Action Backlog After the IPS Incident

The owners and deadlines below are illustrative examples; do not assign to real personnel.

| ID | Action Item | Owner Role | Example Priority | Done When |
|---|---|---|---|---|
| AI-01 | Narrow IPS rule X, add regression tests for VPN→API | Network Security | P0 | Valid traffic replay passes; attack test samples still blocked; canary succeeds |
| AI-02 | Implement 5% canary policy rollout before expansion | Network Platform | P1 | Process runs end-to-end, rollout halts when metrics exceed threshold, rollback verified |
| AI-03 | Add synthetic monitor from VPN with regional alerting | SRE/Monitoring | P1 | Controlled fault injection pages correct on-call; recovery clears without false alerts |
| AI-04 | Streamline pre-approved rollback procedure | Incident Management | P1 | Drill generates audit logs and on-call executes within agreed time target |
| AI-05 | Review temporary policy exceptions after rollback | Security Governance | P2 | No overdue exceptions remain or valid risk owner/approval documented |
| AI-06 | Add traffic path diagram and two-sided check runbook | Network + App | P2 | Runbook used successfully in drill and signed off by both teams |

*P0/P1/P2 are internal tier examples only*; follow the organization's actual priority system. A "P0" action in one organization may demand immediate work; if no standard scale exists, define the scale before assigning tiers.

## 9. Prioritizing by Risk and Impact Reduction

Do not prioritize solely by how prominent an issue felt in the meeting. Evaluate based on:

- **Impact if it recurs:** user count, critical services, data scope, access privileges, and availability.
- **Likelihood of recurrence / exposure:** where similar configs exist, how many routes/segments share the policy, and whether current controls are effective.
- **Detectability before harm:** alerts, canaries, logs, redundancy, and containment capability.
- **Risk-reduction leverage:** whether the action prevents the cause, reduces blast radius, speeds detection, or only speeds response.
- **Cost, dependencies, and implementation risk:** rollback, test requirements, operational burden, and reliability of the new control.

An organizational **impact × likelihood** matrix may be used. Scores guide discussion—they **do not replace security judgment**: an authentication flaw carries critical weight even without prior recurrence statistics.

### 9.1. Grouping Actions by Defense Layer

To avoid PIRs stopping at surface patches, generate actions across layers:

| Layer | Goal | Examples |
|---|---|---|
| Prevent | Reduce probability of occurrence | CI policy tests, firewall diff reviews, change-permission controls |
| Limit blast radius | Contain potential impact scope | Segmentation, canary, rate limits, regional rollout |
| Detect | Catch the right issue early | Synthetic probes from VPN, per-policy drop-rate alerts |
| Respond | Reduce containment and recovery time | Playbooks, audited break-glass access, drilled rollbacks |
| Learn | Improve future analysis capability | Log standardization, timestamp sync, NAT and request-ID mapping |

A single PIR does not have to produce actions in every category. However, if all actions are just "increase timeout" or "restart device," check whether prevention and detection gaps are being overlooked.

## 10. Managing the Action Item Lifecycle

~~~mermaid
flowchart LR
    A["PIR finding"] --> B["Write action with measurable criteria"]
    B --> C["Prioritize, assign owner and due date"]
    C --> D["Implement, review change"]
    D --> E["Test and safe rollout"]
    E --> F{"Meets acceptance criteria?"}
    F -->|"No"| G["Refine/fix and re-test"]
    G --> D
    F -->|"Yes"| H["Verified and evidence recorded"]
    H --> I["Monitor effectiveness and recurrence trends"]
~~~

Workflow states must have clear meanings:

- **Open:** complete details, owner, and criteria; work not yet started.
- **In progress:** actively being implemented per plan, with progress updates.
- **Blocked:** unable to proceed due to dependency/approval/missing data; record unblocker and review date.
- **Done:** implementer confirms deployment/completion.
- **Verified/Closed:** reviewer checks acceptance criteria, test results, and required effectiveness evidence.
- **Risk accepted / Won't do:** authorized decision not to implement, accompanied by risk analysis and re-evaluation date; never used to quietly discard overdue items.

Exact tool states may vary, but **"Done" and "Verified" must not be conflated** for items affecting security or availability.

### 10.1. Example Action Item Representation in YAML

~~~yaml
id: AI-INC-042-01
incident_id: INC-042
title: "Add IPS policy regression tests for VPN-to-API traffic flow"
problem: "Policy X blocked legitimate requests observed during the investigation"
owner_role: "network-security"
reviewer_role: "sre-security-review"
priority: P1
created_at_utc: "2026-11-28T10:00:00Z"
due_at_utc: "2026-12-05T10:00:00Z"
status: in_progress
dependencies:
  - "Sanitized and approved traffic sample set for testing"
acceptance_criteria:
  - "Legitimate VPN traffic passes through new policy without drops"
  - "Simulated detection samples still trigger expected controls"
  - "Tests run mandatorily before policy deployment"
validation:
  environment: "staging-and-limited-canary"
  evidence_ref: "evidence/INC-042/AI-01"
  independent_review_required: true
monitoring:
  metric: "ips_policy_drop_rate_for_allowlisted_vpn_test"
  review_window: "3 deployment cycles"
fallback: "Roll back policy to verified version"
~~~

This is an **illustrative example**, not a directly executable configuration file. Evidence locations and sensitive details must be accessed through a secure repository; never embed credentials, raw PCAP files, or usernames in public action items.

### 10.2. Handling Overdue Action Items

1. Owners update progress, evidence, and blockers prior to the due date.
2. The PIR facilitator reviews P0/P1 items on an agreed cadence and flags deadlines at risk early.
3. Any scope or due-date change must record the **reason**, residual risk, and approver—never silently rewrite history.
4. When deferral is necessary, require **interim mitigations**: heightened monitoring, canarying, rollout restrictions, access reviews, or rollback readiness.
5. If an action was deployed but failed criteria, reopen it or open a linked remediation issue—do not close the PIR item simply because code merged.

Dependent action items should be tracked in clear order. For example, "implement test gate" depends on having a reviewed traffic sample set; creating the safe dataset can be split into its own action item.

## 11. Measuring Effectiveness: Did the Action Item Actually Reduce Risk?

Once an action reaches Verified status, plan to verify **real-world effectiveness**, not just task completion.

| Objective | Example Metrics | Interpretation |
|---|---|---|
| Early detection | `time_to_detect`, actionable alert ratio, alert precision | Compare same incident type/zone; reduce time without excessive noise |
| Fast containment | `time_to_contain`, affected segments/users | Account for differing severity and blast radius |
| Safe recovery | `time_to_recover`, rollback success, SLO burn rate | Faster recovery must not trade away security controls |
| Prevent recurrence | Regression test pass rate, policy diff violations, same-mechanism incidents | Zero recurrences over a few weeks does not prove zero risk |
| Improve review quality | % actions with owner/criteria, % Verified on time | Inspect test/closure **quality**, avoid gaming percentages |
| Data protection | % evidence meeting retention/ACL, access audits | Do not retain excess data solely to boost debugging |

Example: after adding canarying and regression testing, **three consecutive rollouts** ran the VPN→API test suite, canary showed zero anomalous drops, alerts fired during drills, and rollback met time targets. This is positive evidence of action effectiveness, though longer observation and test coverage reviews remain necessary.

Avoid relying on a single system-wide average to declare health. Break metrics down by site, ISP, VPN concentrator, policy version, device, and user cohort; a small subset may still suffer severe impact.

### 11.1. Leading and Lagging Indicators

- **Leading indicators:** % of tested changes, canary coverage, config drift detections, overdue P1 actions, playbook quality, log completeness.
- **Lagging indicators:** recurring incident count, downtime duration, impacted data, emergency rollback count, MTTD/MTTR of occurred incidents.

Both are needed. Fewer recorded incidents may reflect fewer changes or under-reporting; more alerts may mean better detection or noisier rules. Use broader context to interpret trends.

## 12. Facilitating an Effective PIR Meeting

A review meeting should include a facilitator, incident commander/coordinator, network/security representatives, app/SRE, and service owners. Privacy/legal/forensics join when sensitive data, attacks, or reporting duties are involved. Invite only roles needed to contribute or decide; do not turn the meeting into individual performance evaluation.

Suggested 60-minute agenda for a moderate-impact incident; adjust for complexity:

| Example Duration | Activity | Output |
|---|---|---|
| 5 min | Goals, ground rules, and scope | Agreement on evidence usage |
| 10 min | Impact summary across services and customers | Verified impact statement |
| 15 min | Timeline walkthrough and open uncertainties | Timeline and follow-up investigation questions |
| 15 min | Mechanism, contributing conditions, defense-layer analysis | Findings list with confidence levels |
| 10 min | Propose and prioritize action items | Owners, deadlines, acceptance criteria |
| 5 min | Check risk owners, trackers, and review schedule | Post-meeting decisions and accountability |

The **facilitator** should ask:

- Before the incident, how did we expect the system and alerts to behave?
- What actually happened, and which evidence confirms it?
- At decision points, what did participants **know**, **not know**, and **have access/tools for**?
- Which controls failed? Which controls limited the impact?
- If a similar incident occurred tonight, what would make detection and containment faster?
- Which action items yield the greatest risk reduction and can be verified upon completion?

Avoid leading questions like "Who caused it?" or "Why didn't you just do X?", which ignore what responders actually saw under pressure.

## 13. Case Study: PIR After an IPS Rule Fault Affecting VPN

### 13.1. Context and Initial Data

An organization segments user networks through VPN, IDS/IPS, firewalls, and load balancers to internal APIs. Following an IPS signature update, VPN users hit timeouts while most non-VPN users retained normal access.

**Assumed available evidence:**

- Config audit confirmed a new policy version was applied at 09:00 UTC.
- IPS logs showed rising dropped sessions matching rule X from certain VPN address ranges.
- Errors on VPN synthetic probes rose starting at 09:07; non-VPN synthetics remained stable.
- Rollback completed at 09:24; dashboards and tests confirmed recovery at 09:28.
- Within the investigation scope, no evidence showed unauthorized data access. This does **not equate** to asserting zero risk in unmonitored areas.

### 13.2. Causal Analysis

**Trigger:** policy change at 09:00.

**Direct mechanism:** IPS blocked legitimate API flows because rule X's match condition was broader than intended, confirmed via policy hit logs and allowed-traffic testing.

**Contributing conditions:** no canary for VPN ingress; regression tests did not cover VPN group request behavior; aggregated alerts masked per-access-group errors; rollback required multi-step approvals.

**What helped:** preserved policy version history and audit trail enabled configuration comparison; responders had VPN synthetic tests to verify recovery.

**Items requiring further investigation:** why initial test samples failed to represent real traffic, share of affected VPN users, whether similar policies exist on other segments, or whether another change process already has stronger controls worth adopting.

### 13.3. Actions and Verification

Actions AI-01 through AI-06 in Section 8 serve as the example backlog for this case. After implementation:

1. Run regression tests with valid request samples and designed-to-block attack samples; tie results to policy version.
2. Deploy canary on a limited scope; check drop rate, synthetic probes, alert latency, and impact on legitimate users.
3. Expand in rings only as criteria are met; roll back if agreed triggers fire.
4. Drill a new incident from detection → policy identification → rollback approval → recovery; verify log completeness.
5. Record owners and verification evidence per action; re-evaluate across several subsequent rollouts.

**Key takeaway:** A "root cause" stating "wrong rule match" is insufficient if the pipeline still permits broad deployment without tests, canarying, or rapid detection. Improvement must combine policy correctness, rollout safety, observability, and incident response.

## 14. Fillable PIR Report Template

~~~markdown
# PIR — <incident_id> — <short_title>

## A. Metadata
- Incident ID:
- Severity and scope:
- Status: recovered / monitoring / open
- Incident commander:
- PIR facilitator:
- Review date/time (UTC):
- Report classification and authorized audience:

## B. Summary and Impact
- Observed symptoms and system behavior:
- Affected services, segments/zones/user groups:
- Confidentiality/integrity/availability impact:
- Duration, metric confidence, and unverified scope:
- Recovery method and criteria met:

## C. Timeline
| UTC | Event | Evidence source | Confirmed/hypothesis |
|---|---|---|---|
| ... | ... | ... | ... |

## D. Analysis
- Trigger:
- Direct mechanism:
- Contributing conditions:
- Detection/containment/recovery controls:
- What worked well:
- Items needing clarification, evidence limitations:
- Residual risks:

## E. Action Backlog
| ID | Action | Owner | Priority | Due | Acceptance criteria | Evidence | Status |
|---|---|---|---|---|---|---|---|
| ... | ... | ... | ... | ... | ... | ... | ... |

## F. Follow-up
- Backlog tracker owner:
- Action and effectiveness review date:
- Risk acceptance approver (if applicable):
- Access-controlled evidence appendix:
~~~

This template is for content reviewed for distribution according to classification. If the incident contains sensitive IOCs, keys, PII, or full PCAP files, include only reference pointers to the appropriate evidence repository; keep confidential details in a restricted-access appendix.

## 15. Common Pitfalls When Conducting a PIR

1. **Stopping at "recovered."** No causal hypotheses, lessons, or ways to reduce recurrence.
2. **Concluding it was caused by carelessness.** Ignores missing tests, missing permissions, time pressure, awkward tools, and blast radius.
3. **Declaring a "root cause" before gathering evidence.** Leads to cherry-picking supporting logs; always record confidence and counter-evidence.
4. **Blaming the network from one HTTP status or RST.** The component reporting the error is not necessarily where the fault occurred.
5. **Using inconsistent timelines.** Server, cloud, and chat logs in different timezones, NTP drift, or unanchored relative timestamps.
6. **Putting sensitive data into overly accessible documents.** PIRs exist for learning, not duplicating PCAPs or tokens.
7. **Creating "improve monitoring" actions.** Without owners, acceptance criteria, and check dates, they cannot be closed or measured.
8. **Closing on PR merge.** Changes may not be deployed yet, tested on real traffic paths, or free of false positives.
9. **Omitting residual risks.** Disabling IPS or opening firewalls to recover without an owner/schedule to re-tighten policy.
10. **Failing to track post-meeting actions.** Stale backlogs cause repeated incidents and erode trust in PIRs.
11. **Chasing low MTTR at any cost.** Cutting resolution time while sacrificing containment, security, or recovery durability.
12. **Deleting evidence too soon or keeping it indefinitely.** Retention, legal holds, and access controls must follow defined policy.

## 16. End-to-End Execution Checklist

### Before the Review

- [ ] PIR level chosen commensurate with severity, impact, and learning value.
- [ ] Incident ID, owner, response status, and PIR facilitator recorded.
- [ ] Required log/metric/PCAP sources identified and UTC timestamp accuracy verified.
- [ ] Evidence protected, classified, originals preserved, and sharing controlled.
- [ ] Preliminary timeline drafted, separating facts, hypotheses, and unknowns.
- [ ] Appropriate roles invited and impact statement prepared.

### During the Review

- [ ] Impact scope and detection/recovery determination criteria agreed.
- [ ] Evidence verified for key milestones and gaps noted.
- [ ] Trigger, direct mechanism, systemic conditions, and control failures distinguished.
- [ ] Strengths and gaps in detection, triage, containment, and recovery recorded.
- [ ] Action items created with owner, priority, due date, acceptance criteria, and tests.
- [ ] Owners assigned for residual risks and unverified questions.

### After the Review

- [ ] PIR report published per classification; sensitive appendices restricted.
- [ ] Actions entered into tracking system and linked to the incident.
- [ ] Blockers reviewed and deadline changes documented with rationale/approval.
- [ ] Deployment, effectiveness, side effects, and rollback plan verified.
- [ ] Reviewer confirmed Verified status and closure evidence.
- [ ] Dates scheduled to review metrics, lessons learned, and recurrence risk.
- [ ] Evidence retention/deletion schedule and legal hold requirements (if any) followed.

## 17. Knowledge Check Questions

**1. After recovering a service, operations writes "cause: misconfiguration" with no action items. What is the PIR missing?**

It lacks analysis of conditions that allowed the misconfiguration to reach production, failed controls, owners, deadlines, acceptance criteria, and verification of reduced recurrence likelihood.

**2. Why is an action item like "create DNS alert" insufficient?**

It lacks detection criteria, thresholds, resolver scope, alert destination, recipient, false-positive handling, and end-to-end testing. You must define what signal proves the alert is actually useful.

**3. In a timeline, an alert fired at 09:07 while the first failed request happened at 09:03. Can 09:07 be called the incident start?**

No. Based on available evidence, 09:03 is the earliest confirmed impact timestamp; 09:07 is detection. Document measurement rules and the possibility of unobserved impact before 09:03.

**4. If an action has been deployed and its PR merged, but no test proves canary/rollback works, should it be closed as Verified?**

No. Acceptance criteria must be met, target-environment deployment confirmed, and test evidence recorded, unless a formal risk acceptance decision is documented per policy.

**5. If investigation finds no IOCs in logs, can you assert no compromise occurred?**

No. Conclusions must be bounded by the scope, retention, and quality of inspected sources. State "no evidence found in currently available data" and define additional investigation steps if risk is significant.

**6. Why should a PIR include Network, Security, and Application representatives when APIs time out after an IPS change?**

To correlate behavior across client/VPN/IPS/LB/app, pinpoint which component dropped traffic and business impact, and assign accurate action owners across policy, testing, monitoring, rollback, and recovery verification.

---

**Takeaway:** A PIR delivers value when it connects **evidence → timeline → mechanism and contributing conditions → accountable action items → effectiveness verification**. The goal is not proving who was wrong, but making network architecture, security operations, and response processes progressively less likely to repeat the same class of failure.
