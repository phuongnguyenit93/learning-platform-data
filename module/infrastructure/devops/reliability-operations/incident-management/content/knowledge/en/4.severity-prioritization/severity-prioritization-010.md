# Mapping Severity to Staffing, Communication, and Escalation

In service incident management, assigning **SEV1**, **SEV2**, or **SEV3** is only half the job. The practical value of severity lies in triggering **the right response staffing, clear decision accountability, appropriate communication cadence, and reliable escalation paths**. A high-consequence incident that gets only a ticket code—without an Incident Commander, mitigation owners, or a communications lead—will keep causing harm. Conversely, paging the entire organization for every minor alert burns out teams, creates noise, and degrades coordination.

This lesson belongs to the **Severity and Prioritization** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module, building capability across detection and impact assessment, Incident Command organization, investigation and mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and drills.

> **Principle:** Severity is an input to the mobilization and communication model—**not a rigid command that "SEV1 = everybody"**. Responders must scale based on *actual impact, required expertise, harm-prevention deadlines, stakeholder scope, and decision authority*, mobilizing **the minimum capable team** and expanding as evidence or need demands.

The `SEV1–SEV4` levels, role titles, example timings, and update cadences below are **a training model**, not SLAs, legal policies, or universal severity scales. When applying them, substitute your organization's definitions, on-call rotations, authority matrices, security policies, and notification duties.

## 1. Why Map Severity to Operational Mechanisms?

### 1.1. Severity Answers "How Bad?", Response Mechanism Answers "What Next?"

A classification label is useful only alongside clear operational decisions:

1. **Who owns overall incident coordination?** Must a dedicated Incident Commander (IC) be appointed, or is the primary on-call capable of coordinating?
2. **Who must actively work the issue?** Service-owning team, platform engineers, database, network, security, business, partners?
3. **Who needs visibility?** Command leadership, product owners, customer support, direct managers, risk-approval owners?
4. **When and via which channels to notify?** Pager for action owners, incident room for participants, briefs for stakeholders, public channels upon approval.
5. **When to escalate?** No acknowledgement, beyond expertise/authority, growing harm, failed mitigation, approaching deadline?
6. **When to scale down or hand off?** Only after business outcomes stabilize, residual risks are managed, and owners are set.

For example, the exact same payment service fault may be coordinated very differently depending on outcome: a few successful retries with negligible harm; checkout unavailable in one region; or duplicate charges occurring. The count of engineers, data specialists, and comms leads needed **does not depend solely on the SEV code**.

### 1.2. Do Not Conflate Severity, Priority, and Incident Lifecycle

| Attribute | Explanation | Example |
|---|---|---|
| **Severity** | Seriousness of realized or assessed consequences per organizational policy | Provisional SEV2 because checkout is significantly disrupted in one region |
| **Action priority** | Which task must run first to reduce harm | P0 halt buggy rollout about to expand from canary to global |
| **State** | Response phase | Investigating → Mitigating → Monitoring → Resolved |
| **Confidence** | Certainty of scope/consequence assessment | Medium because mobile telemetry lags |
| **Peak severity** | Highest recorded level during the incident | Was SEV1; currently in monitoring |

In many organizations, the SEV code is historical and **is not lowered upon recovery**; instead, state and current impact update. Elsewhere, current severity lowers after verification. Both approaches must preserve **peak severity**, decisions, and evidence; never auto-lower simply because rollback ran.

### 1.3. Minimum Model: Impact → Decision → Coordination → Evidence

```mermaid
flowchart LR
    A["User and data impact evidence"] --> B["Assess severity per policy"]
    B --> C["Mobilize appropriate roles and owners"]
    C --> D["Coordinate mitigation and verification"]
    B --> E["Notifications and update cadence"]
    D --> F["New impact / recovery evidence"]
    F --> B
    E --> G["Stakeholders receive verified status"]
    D --> G
```

This is a **feedback loop**. As fresh evidence arrives, changes in severity or impact can alter staffing, update cadence, and escalation paths. Conversely, pulling more people in is not proof the incident got worse.

## 2. Principles for Staffing Response Teams

### 2.1. Separate Roles from Job Titles and Headcount

Incident Command is **a structure of accountabilities**, not a fixed list of titles. A small incident may have one person triaging and updating; complex incidents split duties so decisions do not bottleneck.

| Functional Role | Core Authority & Duties | Expected Deliverables |
|---|---|---|
| **Incident Commander (IC)** | Coordinate priorities, confirm goals, decide/propose severity per authority, call right roles, manage state and update cadence | Decisions, owners, review checkpoints, recovery criteria |
| **Technical Lead / Operations Lead** | Choose technical approach, divide tasks, manage rollback/failover/isolation, verify effectiveness | Owned mitigation plan and verification evidence |
| **Service Owner / On-Call** | Know service, provide deploy info, logs/metrics, and execute authorized actions | Reliable signals, executed changes, remaining risks |
| **Impact / Observability Lead** | Measure user journeys, tenant/region scope, verify numbers and telemetry completeness | Confirmed impact, potential impact, unknowns |
| **Communications Lead** | Draft, align, and send updates to right audiences/channels per approval flow | Timestamped updates with scope, actions, next checkpoint |
| **Scribe / Timeline Keeper** | Log events, decision makers, evidence links, SEV changes, handoffs | Evidenced timeline ready for handoff and postmortem |
| **Subject-Matter Expert (SME)** | Solve deep domain issues: DB, network, payments, security, SRE, data pipelines... | Specialist technical assessment, safe options |
| **Business / Customer Liaison** | Confirm business harm, deadlines, obligations, user acceptance criteria | Impact/success confirmation from business perspective |
| **Security / Privacy / Legal** | Assess and coordinate security/data/legal branches per authority | Specialized decisions and approved messaging |

Do not assume the IC must be the top engineer or highest manager. **The IC needs sufficient authority and coordination skill**, while high-risk technical calls may still need system/data-owner sign-off. If an IC is simultaneously editing production during a multi-team incident, hand off one of those two duties to prevent bottlenecks.

### 2.2. The "Minimum Capable Team" Principle

A good response team is not necessarily the largest one:

- **Page only those with an immediate action**; inform others via less disruptive channels.
- Assign **one Directly Responsible Individual (DRI)** per workstream, with a backup for critical operations.
- State **the goal of the page**: "DBA to confirm migration rollback feasibility" beats "page the whole database group".
- Run workstreams **in parallel under control**: impact reduction, scope measurement, data reconciliation, communications.
- Limit how many people alter production concurrently; **Technical Lead** coordinates order, execution authority, and rollback plans.

If only 2 on-call engineers are available in a major incident, they may temporarily double up roles in the opening minutes. Still, **functional roles must be explicitly tracked** so gaps needing escalation stay visible.

### 2.3. On-Call Coverage and Substitutability

The matrix must reflect operational reality:

- Do service owners run off-hours rotations, with **secondary on-call** or direct management paths?
- Do paging paths hold on holidays, concurrent incidents, unanswered phones, or when on-call is already handling another incident?
- Who holds access to needed environments, secret vaults, dashboards, rollback controls, and vendor portals?
- When an incident runs long, who relieves IC, technical, comms, or customer support roles to avoid burnout?

When a specialist holding privileged access is unreachable, **have an approved escalation path**—never encourage sharing accounts, passwords, or bypassing access controls.

## 3. Illustrative Matrix: SEV → Staffing → Communication → Escalation

The table below is **a starting point for organizational policy**, not mechanical execution. Data sensitivity, security incidents, business deadlines, and handling authority can require **exception mobilization branches** at any SEV level.

| Illustrative Severity | Typical Impact Description | Suggested Minimum Staffing | Communication & Escalation |
|---|---|---|---|
| **SEV1 — Critical** | Broad critical outage or very severe data/safety consequences per policy | Named IC, Technical Lead, owners of involved services, impact verifier, comms, scribe; summon security/data/business specialists for matching impacts | Urgently page action owners; continuous stakeholder updates per approved cadence; escalate immediately to authorized roles when resources/decisions needed |
| **SEV2 — Severe** | Significant degradation of a journey/region/customer group, or multi-team coordination needed | On-call + IC or designated coordinator; service owners and bottleneck specialists; dedicated or shared comms | Targeted mobilization; proactive rhythmic updates; escalate on capacity limits, growing scope, or failed mitigation |
| **SEV3 — Moderate** | Bounded impact, relatively safe workaround exists, no severe consequences | Primary on-call + owner; coordinator can be on-call if policy allows; SME as needed | Ticket/incident channel and relevant stakeholder updates; extra pages if urgent triggers emerge |
| **SEV4 — Low** | Minor bug, no significant impact on critical journeys or safely isolated | Service owner / backlog owner on normal rotation | Log and handle via standard process; do not auto-open emergency bridge; upgrade if real impact emerges |

**Every high SEV does not require exactly N people.** A SEV1 involving sensitive data may need few engineers yet several approval roles; a complex technical SEV2 may need multiple SMEs to diagnose. The matrix aims to **miss no critical accountability** while **avoiding broadcast mobilization**.

### 3.1. Update Cadence: Example, Not a Universal SLA

A **hypothetical training policy** might choose:

| Illustrative Level | Internal Updates | Stakeholder / Customer Updates | Off-Schedule Update Triggers |
|---|---|---|---|
| SEV1 | e.g., **every 15 minutes** or sooner as events evolve | Per service status workflow and approvals; matching cadence where used | Scope spreads, data/safety risk, mitigation fails, fresh recovery news |
| SEV2 | e.g., **every 30 minutes** | Per impact needs and notification policy | Customer deadline, SEV upgrade, usability change |
| SEV3 | e.g., **every 60 minutes while open**, or at key milestones | Affected customer group, if policy requires | No owner, workaround fails, rising impact |
| SEV4 | Per ticket / work item | Usually via support channels if impact warrants | Greater consequences discovered than initial classification |

Numbers like **15/30/60 minutes are training examples only**. Real cadences depend on policy, contracts, regulations, product expectations, and context. Some organizations do not send external notices for every SEV3; conversely, **a security incident involving one data object** can trigger a dedicated workflow despite low user counts.

Update cadence never means waiting out the clock before sharing critical evidence. **Major news goes out immediately**, while cadence prevents prolonged silence for stakeholders.

### 3.2. Do Not Reverse-Assign SEV from the Table

Never reason "because we paged leadership, it's SEV1" or "because only two people are on call, it's SEV3". **Impact** drives classification, and **classification plus context** drives mobilization. Calling a senior specialist for a narrow problem is **functional escalation**, not an automatic severity upgrade.

## 4. Escalation Types to Distinguish

### 4.1. Technical Escalation (Functional / Horizontal Escalation)

When primary on-call lacks domain depth, summon dependent service owners or SMEs capable of acting:

- Checkout API failing on DB pool → invite DBA or connection-pool owner.
- Partner payment timeouts → invite integration owner and vendor liaison.
- DNS/edge partitioning → invite network/CDN owner.
- Suspected corrupt data post-replay → invite data owner and reconciliation business team.

**Escalation criteria:** Specific dependency or technical question, **named owner**, required output, and expected timing. Never "ping every channel" merely because root cause is unclear.

### 4.2. Authority Escalation (Hierarchical / Authority Escalation)

When decisions exceed on-call authority:

- Broadly shifting traffic or disabling a critical function;
- Accepting degraded mode affecting customer commitments;
- Coordinating multiple teams with competing priorities;
- Approving large data repairs, sensitive permission changes, or legally risky steps;
- Deciding customer or regulatory notifications when procedures require.

Escalation **does not mean dumping all ownership onto management**. The IC retains the overall picture; approvers decide within their delegated scope.

### 4.3. Non-Response Escalation (Response Escalation)

A practical chain typically includes:

1. Page **primary** on configured rotation channel.
2. Without **acknowledgement within policy deadline**, page **secondary**.
3. If still unowned, call **backup / on-call manager** or fallback path per runbook.
4. If paging/phone tools fail, use pre-designed **out-of-band communication channels**.
5. Once claimed, transfer **context and DRI** clearly; avoid two people modifying the same resource concurrently.

Ack deadlines must be defined **per rotation and policy**, never assuming identical timings for every service. "Page sent" **differs from** "acknowledged and acting".

### 4.4. Specialized Escalation (Security, Privacy, Legal, Business)

Certain consequences require specialized coordination **regardless of user count or SEV code**:

| Signal | Whom to Invite per Policy | What On-Call Must Not Self-Conclude |
|---|---|---|
| Potential personal/sensitive data exposure | Security incident lead, privacy/legal when required | "Definitely stolen" or "nobody accessed" when logs are missing |
| Monetary transactions or balances wrong | Payment/finance owner, data owner, required approvers | "Safely refunded" merely from code rollback |
| Source data loss / unverified restore | DBA/storage lead, data owner, IC | "Backups exist so 100% recoverable" |
| Business journey nearing cutoff | Business owner, partner/customer liaison | "Missing deadline won't matter" without verifying obligations |
| Physical safety or special operational risk | Safety roles and designated accountable leads | Self-deciding actions beyond technical authority |

This is an **escalation branch**, not automatic proof consequences happened. Protect logs, personal data, and sensitive info when briefing summoned parties.

## 5. Workflow from Alert to Activating Incident Command

### 5.1. Decision Flow

```mermaid
flowchart TD
    A["Alert, synthetic, or customer report"] --> B["Primary on-call verifies signal and journey"]
    B --> C{"Risk of major impact or hard-to-reverse harm?"}
    C -->|"Yes / credible suspicion"| D["Declare incident and assign provisional SEV"]
    C -->|"Unclear"| E["Triage with owner and verification deadline"]
    E --> D
    D --> F["Activate minimum team per severity + exceptions"]
    F --> G{"Required roles ACKed and claimed tasks?"}
    G -->|"No"| H["Escalate to secondary/backup and out-of-band channel"]
    H --> G
    G -->|"Yes"| I["IC sets goals, owners, comms cadence"]
    I --> J["Mitigate + measure impact + check data"]
    J --> K{"New evidence alters situation?"}
    K -->|"Yes"| L["Revisit SEV, staffing, comms, escalation"]
    L --> I
    K -->|"No"| M["Continue response cadence and verify recovery"]
```

Diagram shows logic; during urgent data/safety incidents you may need **immediate runbook containment in parallel with paging**, without waiting for unrelated approvals.

### 5.2. Five Operational Steps in Initial Triage

**Step 1 — Describe impact:** "Users in East cannot complete checkout" helps far more than "payment pod restart". Record source and confidence; if customer count is unclear, put `unknown`.

**Step 2 — Assign provisional severity:** On-call/IC compares against policy criteria, separating **confirmed** from **at risk**. Never wait for root cause to declare.

**Step 3 — Identify decisive tasks:** Halt rollout, preserve data origin, restore serving path, measure affected users, check reconciliation, notify right audiences.

**Step 4 — Mobilize by task:** Find capable executors, assign DRI and backup, confirm acknowledgement; if unclaimed, trigger escalation branch.

**Step 5 — Establish shared rhythm:** One incident room, decision log, update checkpoints, impact aggregator, and state-transition criteria. As the incident grows, split roles so on-call does not overload.

### 5.3. Criteria for Activating a Dedicated IC

Not every incident needs a separate command bridge, yet consider splitting IC from hands-on engineers when:

- **Multiple teams** or vendors must act concurrently;
- Multiple changes/rollbacks contend for resources or risk secondary faults;
- Coordination of **comms, stakeholders, data, security, or business obligations** is needed;
- Tight deadlines prevent hands-on engineers from both coordinating and executing;
- Response spans shifts or requires adding/splitting teams;
- Priority or risk conflicts arise when switching to fallbacks.

When splitting IC, explicitly state who is **current IC**, **Technical Lead**, holds **delegated technical authority**, and updates stakeholders.

## 6. Mapping Severity to Audiences and Communication Channels

### 6.1. One Message Does Not Fit Every Recipient

| Audience | What They Need to Know | Channel / Access Scope |
|---|---|---|
| **Active responders** | Tasks, owners, change state, technical risks, checkpoints, evidence links | Incident channel, paging, bridge; task-scoped access |
| **IC / command & direct managers** | Impact, options, trade-offs, blockers, who is missing, decision deadlines | Periodic brief, direct escalation when approval needed |
| **Business / product owners** | Affected journeys and cohorts, deadlines, workaround validity | Business updates and approval decisions |
| **Customer Support / Account Team** | Which customers may be hit, confirmed facts, safe support guidance | Approved brief, access-controlled lists |
| **Customers / users** | Affected features, timeframe, handling status, next update | Status page, email, in-app per policy |
| **Security / privacy / legal** | Events, evidence, data types, notification risks | Restricted channel, access-controlled evidence |
| **Relevant executives** | Consequence level, decisions needing support, recovery outlook, obligations | Concise executive brief without operational noise |

**Never page executives just to "complete the list".** If leadership needs awareness with no immediate action, send cadence summaries; if permission, risk, or resource decisions are required, escalate directly with clear questions.

### 6.2. Distinguishing Direct Alerts from Periodic Bulletins

- **Urgent page/push:** Requires recipient acknowledgement and action; must state **why paged, what to do, and how to respond**.
- **Incident channel:** Responder coordination, decision tracking, structured conversation.
- **Status update:** Summarizes impact, mitigation, unknowns, and next checkpoint; not a raw log dump.
- **External notice:** Customer/third-party notice tailored to audience, incident type, approval workflow, and applicable obligations.
- **Handoff:** Transfers context and coordination authority across shifts/teams; recipient must confirm understanding and takeover.

Distinguish **sent** from **acknowledged**, and **update published** from **fresh verification achieved**.

### 6.3. Standard Update Structure

A template an update can follow:

> **[Timestamp, timezone] — [Incident ID, state, SEV per policy]**
>
> **Confirmed impact:** Which journey users cannot complete, in which cohort/region, metrics with measurement window if available.
>
> **Risks / unknowns:** Unmeasured scope, data risks, telemetry limits.
>
> **Actions:** Measures applied, how far effectiveness is verified, owners of next steps.
>
> **Decisions:** Any SEV, priority, staffing change, or pending approvals?
>
> **Next update:** Specific timestamp or trigger.

Example:

> **10:18 ICT — INC-CHECKOUT-EXAMPLE — Provisional SEV2, mitigating**
>
> **Confirmed:** 2,100/7,000 eligible checkout attempts in East failed over 10 minutes; several tenants cannot complete orders.
>
> **Unknowns:** Whether 180 pending transactions were charged; mobile telemetry lags 5 minutes.
>
> **Mitigation:** Rollback complete, backend 5xx dropped; end-to-end across all cohorts unverified.
>
> **Staffing:** IC coordinating, payment owner reconciling, mobile owner restoring visibility; comms lead updating.
>
> **Next:** Verify transactions and East journeys, then reassess impact per policy.

Never present "rollback succeeded" as "data recovered". Even without fresh evidence, on-schedule updates can state **unchanged status, continuing steps, and next checkpoint**.

### 6.4. Exception Communication Branch

In suspected exposure, wrong money, sensitive data, or safety incidents, technical updates may hold details unsuitable for broad sharing. The comms lead must:

1. Separate **confirmed facts** from investigative hypotheses.
2. Identify **who is authorized to view** evidence, avoiding raw data copies.
3. Obtain **appropriate approvals** from security/legal/privacy when policy requires.
4. Coordinate customer/partner notification windows per confirmed obligations—never invent legal deadlines.
5. Keep channels consistent: same underlying impact with detail tailored to each audience.

On-call staff must never self-declare "exposed", "nobody accessed", or "definitely zero harm" from incomplete logs.

## 7. Effective Escalation: Sending an Actionable Request

### 7.1. Escalation Request Template

An SME page should contain:

| Field | Content |
|---|---|
| **Context** | Incident ID, SEV, timestamp, contact/IC |
| **Impact** | Affected journey/users/data, or credible suspicion |
| **Why recipient is needed** | Dependency point, specialized authority/skill, needed decision |
| **Specific ask** | "Verify replication lag and safe failover option" |
| **Deadline** | Tied to harm-prevention cutoff or ACK policy; never set arbitrary rush times |
| **Evidence** | Dashboard links, masked trace/transaction IDs, deploy version, timeline |
| **Owner** | Who coordinates and who receives the outcome |
| **Fallback path** | Backup/secondary route if unable to claim |

Short example:

> "INC-DB-042, provisional SEV2. East checkout failing since 14:06; DB write latency spiked post-migration. Need database on-call to confirm within policy ACK window whether writer can pause or migration can roll back safely, and join incident channel. Technical Lead handling traffic; IC coordinating. If primary cannot claim, reply immediately to trigger backup."

"Joined the channel" does not fulfill the ask. You need **an owned decision or action**.

### 7.2. Managing Acknowledgements and Escalation Chains

Incidents worsen when **nobody claims the task**. Runbooks should track states:

```text
PAGE_SENT -> ACKNOWLEDGED -> OWNER_ASSIGNED -> ACTION_IN_PROGRESS
                         \-> DECLINED/UNAVAILABLE -> ESCALATE_TO_BACKUP

ACTION_IN_PROGRESS -> VERIFIED_OUTCOME -> HANDOFF_OR_CLOSE
```

A pager showing "delivered" while a phone is off or the recipient is fighting another incident is not `ACKNOWLEDGED`. Fallback paths must be tested in drills, including holidays and vendor outage scenarios.

### 7.3. Escalating Authority Blockers

When choosing high-impact steps (e.g., turning off regional payments or reverting to backups risking recent data loss), the requester must present **options with consequences**, not merely ask "can we do this?":

- Option A: Keep troubleshooting errors; recovery time unknown, ongoing lost orders.
- Option B: Fail over to backup region; faster recovery possible, yet data consistency needs checking.
- Option C: Throttle writes; lowers corruption risk yet disrupts one journey.

Decision authority rests with **the policy-authorized role**; engineers provide data and verification plans. Log timestamp, decision, approver, and rollback criteria.

## 8. When Severity Changes: Adjust Staffing and Comms Together

### 8.1. Upgrading

When fresh evidence shows heavier impact (regional expansion, critical journey outage, corrupt data, exposure...), do:

1. **IC or authorized role confirms new level** per policy, logging rationale and confidence.
2. **Re-check roles:** Need to add technical lead, comms, scribe, data/security/business specialists?
3. **Adjust escalation paths:** Need direct manager, vendor, partner, or risk approvers?
4. **Adjust cadence and audience:** Brief stakeholders on changed scope/consequences, not just the new SEV label.
5. **Re-check action priority:** Must something halt before harm continues?
6. **Update handoff and timeline:** Old level, new level, timestamp, evidence, peak severity.

Never delay **authorized safe containment** simply because SEV2-to-SEV1 promotion is under discussion.

### 8.2. Downgrading or Scaling Down Staffing

A deployed measure or prettier chart is insufficient to release responders. Verify:

- **User journey:** Users in failing cohorts truly complete journeys per acceptable thresholds.
- **Correctness:** Pending/duplicate/wrong transactions reconciled or under approved remediation.
- **Stability:** Workaround/fallback has capacity, is not about to expire, observed over risk window.
- **Coverage:** Affected regions/tenants/channels have reliable telemetry, unmasked by global averages.
- **Handoff:** Incoming owners understand residual risks, deadlines, re-escalation triggers, and callback paths.

If policy keeps peak SEV, transition `state=monitoring` or `current_impact=reduced` instead of changing historical labels. Where current SEV may drop, log satisfied criteria and keep peak.

### 8.3. Releasing Staffing Does Not Mean Abandoning Ownership

Once stabilized:

- **Stop paging** unneeded people.
- Retain an **active owner** for recurrence triggers and residual data tasks.
- Keep a **callback roster** and re-escalation triggers.
- Hand off context to the incoming shift; receiver confirms.
- Convert long-term work into items with owners, due dates, and acceptance criteria per policy.

Never dismiss IC, technical lead, and scribe altogether while transactions still need reconciliation without naming who owns the final outcome.

## 9. Coordinating Multiple Incidents and Scarce Resources

### 9.1. Two Incidents Request the Same SME

Suppose:

- Incident A: SEV1, transaction service actively miswriting data.
- Incident B: SEV2, reporting system building backlog.
- Both request the exact same DBA.

Do not decide solely from **SEV codes** without inspecting **harm-prevention deadlines, specific skills, and parallelizable steps**. One workable split:

- DBA prioritizes **blocking the active corrupt write path** in A;
- B's owner monitors backlog and executes non-DBA steps;
- Both ICs align on **deadlines and hazard levels**;
- If B nears a critical cutoff, direct management arranges a backup DBA or rebalances tasks;
- Every assigned item has **an owner and update checkpoint**.

Avoid separate ICs paging the entire engineering roster unaware recipients are handling another incident. With centralized coordination, maintain a **cross-incident resource-prioritization process**.

### 9.2. One Root Cause, Multiple Affected Services

If a shared database breaks login, checkout, and notifications, you can:

- Run **one master coordinating incident** with per-service workstreams;
- Share one impact timeline and severity matching the highest substantiated consequence;
- Assign a technical lead for the root-cause group and owners per journey;
- Have one comms lead unify messaging, avoiding three status pages contradicting each other.

Never merge independent incidents into one merely because they happened concurrently or share a host. Require evidence of a shared cause/impact path or appropriate organizational decision.

### 9.3. Fatigue, Rotation, and Night Shifts

High severity does not mean one person stays on call indefinitely. The IC should watch for:

- Limiting parallel duties and rotating shifts per policy;
- Rotating scribe, comms, technical lead, and IC itself during long incidents;
- Logging handoffs with **pending decisions, execution state, and recurrence risks**;
- Confirming incoming owners hold system access, context, and communication channels;
- Applying blameless principles when humans need rest or alerts prove unhelpful.

The aim is **sustaining continuous response capability**, not maximizing headcount on a bridge.

## 10. Runbook Profile: Mapping SEV to Concrete Work

### 10.1. Illustrative Mapping Policy YAML

The example below is a **design-learning template**, not production config or mandatory definitions. Timings are **hypothetical organizational choices** for training:

```yaml
policy_id: severity-response-mapping-example
module: DEVOPS_INCIDENT_MANAGEMENT
version: training-v1

default_response:
  primary_role: service-oncall
  require_acknowledged_owner: true
  record_peak_severity: true
  unknown_scope_is_zero: false
  decisions_require_evidence: true

levels:
  SEV1:
    coordination: dedicated-incident-commander
    roles:
      - technical-lead
      - impact-lead
      - communications-lead
      - scribe
    additional_roles_when_needed:
      - security-privacy
      - data-owner
      - business-liaison
    internal_update_example_minutes: 15
    page_scope: action_owners_only
    escalation: immediate_authorized_route
  SEV2:
    coordination: assigned-incident-commander
    roles:
      - service-oncall
      - impacted-service-owners
      - communications-owner
    internal_update_example_minutes: 30
    page_scope: relevant_responders
    escalation: on_no_ack_or_policy_trigger
  SEV3:
    coordination: oncall_or_assigned-lead
    roles:
      - service-oncall
      - service-owner
    internal_update_example_minutes: 60
    page_scope: limited
    escalation: on_business_or_impact_trigger
  SEV4:
    coordination: service-owner
    roles: [assigned-owner]
    update: via_ticket_or_normal_support
    escalation: when_impact_increases

escalation_triggers:
  - responder_not_acknowledged_by_policy_deadline
  - blast_radius_expands
  - credible_irreversible_data_loss
  - suspected_sensitive_data_exposure
  - business_deadline_at_risk
  - mitigation_fails_or_capacity_exhausts
  - required_decision_outside_current_authority

communications:
  internal: incident_channel_and_stakeholder_brief
  external: approved_customer_process
  security_sensitive: restricted_channel_with_approval
  next_update_required: true
  distinguish_confirmed_suspected_unknown: true

recovery:
  verify_affected_user_journeys: true
  verify_business_and_data_correctness: true
  check_fallback_stability_and_coverage: true
  authorized_state_or_severity_review: true
```

Never turn YAML into automated response without reviewing **permissions, privacy, routing, and deadlines**. In particular, `internal_update_example_minutes` must be replaced by approved cadences; external notice rules cannot be derived solely from SEV.

### 10.2. Coordination Pseudocode on Declaration or Upgrade

```text
impact = assess_confirmed_potential_unknown_impact(signal)
severity = classify_by_approved_policy(impact)
decision_owner = identify_authorized_incident_decider(severity)

incident = create_or_update_incident(
    severity=severity,
    impact=impact,
    owner=decision_owner,
    evidence=evidence_links
)

roles = required_roles_for(severity, impact.special_conditions)
for role in roles:
    owner = find_eligible_oncall(role)
    page_if_action_required(owner)
    if not acknowledged_within_policy:
        escalate_to_secondary_or_backup(role)
    assign_explicit_task_and_success_criteria(owner)

set_communication_owner_and_next_update()
set_trigger_based_escalation_for_new_evidence()
record_peak_severity_and_decision_history()

while incident_is_active:
    verify_mitigation_and_user_outcome()
    reassess_severity_priority_roles_communications()
    handoff_and_rotate_roles_when_appropriate()
```

This is **logic-checking pseudocode**, not a replacement for human judgment or HR/security policies. In particular, never auto-page all executives or send customer notices without impact verification and approval workflows.

## 11. Six Practice Scenarios for Mapping Staffing and Escalation

### Scenario A — Multi-Region Checkout Outage: Full Incident Command Needed

**Data:** Checkout fails on ~35% of eligible attempts across two regions, user count climbing fast, rollback not yet effective.

**Severity:** Likely high tier per policy due to critical journey and wide scope; IC relies on formal criteria rather than treating 35% as a universal rule.

**Staffing:** Dedicated IC, payment Technical Lead, API on-call, impact lead measuring regions/tenants, comms lead, and scribe; add DBA if traces confirm DB on the error path.

**Communication:** Page action responders; update stakeholders at approved SEV cadence; off-schedule when scope expands or mitigation shifts. External notice after scope verification and approval.

**Escalation:** If shifting all payment traffic is needed, invite risk-approval authority; if payment on-call misses ACK, follow backup chain.

**Recovery:** Confirm end-to-end checkout in both regions, pending transactions, and payment accuracy before scaling down staffing.

### Scenario B — One Tenant Suffers Total Outage: Not Diluted by Global Rate

**Data:** 1/700 tenants cannot log in; within this tenant 1,800/1,900 eligible users are blocked; remaining tenants healthy.

**Severity:** Potentially severe due to concentrated impact and business consequences, despite tiny tenant share.

**Staffing:** Owners of login and tenant routing, IC or coordinator assigned per policy tier, impact lead analyzing scope, customer liaison working with tenant representative.

**Communication:** Update affected customer and support/account team; do not claim platform-wide outage. Frequency and channels per actual commitments.

**Escalation:** If tenant faces a critical deadline or needs specialized routing changes, invite business owner / authorized role.

**Recovery:** Verify login succeeds **inside that tenant**, not merely on global login charts.

### Scenario C — Sensitive Data Exposure: Security Branch Regardless of Object Count

**Data:** One file holding sensitive information had public config for 18 minutes. Logs cover the last 11 minutes; unknown if downloaded in the remaining 7 minutes.

**Severity:** Provisionally assess per data tier and security policy—never assume "just one file means low SEV".

**Staffing:** On-call preserves initial evidence, security incident lead, privacy/legal as needed, technical IC assisting isolation; comms per specialized approval.

**Communication:** Restricted investigation channel; general updates state only verified facts and need-to-know impact. Never publish raw data or claim zero access.

**Escalation:** Security workflows may require a separate notification decision group. On-call never self-declares legal conclusions or timelines.

**Recovery / containment:** Close access path, check caches/copies, and continue verifying exposure scope; containment does not auto-resolve prior consequences.

### Scenario D — Canary 1% Failing Yet About to Ramp to 100%: Priority Exceeds Current Scope

**Data:** A new canary causes timeouts for some sessions; controller plans to expand traffic in minutes.

**Severity:** Current scope may not warrant high severity yet, while spread risk is substantiated by rollout plan.

**Staffing:** Release owner and service on-call with authority to stop rollout; IC invited if policy/case requires.

**Communication:** Page whoever can halt rollout now; update stakeholders on current impact and projected risk **separately**.

**Escalation:** If release owner does not respond, call backup per policy; no need to page the entire company.

**Recovery:** Traffic ramp stopped and canary works properly post-rollback; never report "100% of users hit an outage" when that never happened.

### Scenario E — Third-Party Dependency Fails: Partner Coordinator Needed

**Data:** External payment provider times out, hanging internal checkout; internal teams lack access to fix partner infrastructure.

**Severity:** Classify by user impact—do not auto-lower because "vendor's fault".

**Staffing:** Service on-call, integration owner, IC when multiple teams are hit, business/partner liaison, and comms lead if customer impact is significant.

**Communication:** Maintain **one vendor liaison**, preventing engineers from sending duplicate tickets or conflicting messages; update customers based on real impact, not speculative blame.

**Escalation:** Support contract / vendor escalation path, plus authority to trigger fallbacks if business decisions are needed.

**Recovery:** Cross-check transactions on both sides, especially timeouts that may occur after the external party already processed payment.

### Scenario F — Rollback Stable Yet Corrupt Data Remains: Do Not Dismiss Everyone

**Data:** 20-minute outage subsided after rollback; API succeeds, yet 220 pending transactions and suspected double charges remain.

**Severity / state:** Do not downgrade solely for rollback; follow peak-severity policy and transition state upon evidence.

**Staffing:** Unneeded network staff can leave the bridge, yet retain payment/data owners reconciling, IC or coordinator, and comms/handoff until clear decisions are made.

**Communication:** "Reduced new errors, verifying residual transactions" instead of "completely resolved". Update affected users per approved guidance.

**Escalation:** If reconciliation finds data loss or confirmed duplicate charges, summon finance/data specialists and revisit SEV.

**Recovery:** Transaction ID set verified, discrepancies handled or handed off under control; monitor recurrence over runbook window.

## 12. Practice Timeline: Staffing and Comms Evolve with Evidence

Hypothetical organizational scenario using the sample matrix:

| Time ICT | Evidence & Decisions | Staffing / Comms / Escalation |
|---|---|---|
| **09:02** | Synthetic checkout failing, scope unknown. On-call opens provisional incident. | Assign primary owner, seek business sources; set review checkpoint |
| **09:07** | Confirmed ~25% of East checkout attempts failing. IC classifies per policy. | Appoint IC, Technical Lead, and impact owner; notify stakeholders at right level |
| **09:10** | Database on-call missed ACK; need replication check before failover. | Escalate to secondary/backup route; state specific decision needed from DBA |
| **09:15** | Confirmed impact on two critical tenants and pending-transaction risk. | Add payment/data owner, comms/scribe; adjust cadence, open business track |
| **09:23** | Rollback done, 5xx dropped; transaction data unreconciled. | Hold level/coordination per policy; update "mitigation verifying", do not dismiss all |
| **09:45** | Regional checkouts recover, pending transactions triaged with owners and handling. | IC checks monitoring criteria, scales down staffing with handoff and callback triggers |
| **10:20** | Observation window passed; resolution criteria met per runbook. | Send final update, keep peak severity and timeline, schedule postmortem |

At every milestone, ask two independent questions: **has the impact level changed?** and **who needs to do what right now?** Sometimes SEV stays unchanged while an SME is added; other times impact drops while a data-reconciliation specialist stays on.

## 13. Policy Design to Prevent Noise and Mis-Escalation

### 13.1. Common Anti-Patterns

| Anti-Pattern | Consequence | Improvement |
|---|---|---|
| **Page everyone for every alert** | Fatigue, unclear ownership, lost urgency signal | Role-based paging; call only action owners and DRIs |
| **SEV1 without an IC** | Fixing engineers must self-coordinate; missing unified calls | Clear IC appointment and backup mechanisms |
| **Sent page without checking ACK** | Nobody actually claimed the task | Track acknowledgements and secondary routes |
| **10 people on call, no clear owner** | Duplicate actions, competing production changes | Technical Lead and single executor per change |
| **Messaging customers on unverified hypotheses** | Lost trust, privacy/legal risk | Separate confirmed/suspected/unknown; approval workflow |
| **Each team sending different statuses** | Stakeholders unsure which update to trust | Single comms lead, shared incident/timeline source |
| **Calling SMEs solely by SEV code** | Missing needed experts in small-scope incidents | Independent functional, data, security, and business triggers |
| **No fallback when on-call is unreachable** | Lost containment time; confusing delivered with ACK | Secondary, backup, out-of-band channels, and drills |
| **Cutting staffing right after rollback** | Missed corrupt data, backlog, or fallback risk | Verification gates for user journeys, correctness, stability |
| **IC swaps shifts without handoff** | Lost decisions, duplicated work, or dropped alerts | Structured handoff with receiver confirmation |
| **Grading on-call by escalation count** | Encourages hiding risk or delaying calls | Blameless postmortems assessing decision appropriateness |

### 13.2. Verification Metrics for the Response System

Evaluate periodically:

- **Time from detection to true DRI ACK**, separating page sent from claim received.
- **Time until IC / Technical Lead is named** for SEVs needing multi-team coordination.
- **Share of critical actions with owner, deadline, and verification criteria**.
- **Share of updates sent on cadence and to right audiences** per policy.
- **Share of escalation requests answered with outcomes**, not merely messages sent.
- **Count of access gaps or missing on-call backups** slowing containment.
- **Timeline completeness** across SEV changes, staffing shifts, and handoffs.
- **On-call fatigue levels, rotation quality, and post-incident feedback**.

Avoid using goals like "reduce escalation counts" or "minimize SEV1 incidents" in ways that pressure teams to **delay paging the right people or downgrade without evidence**. Measuring coordination quality and user outcomes beats optimizing labels.

## 14. Blameless Postmortems, Drills, and Runbook Refinement

### 14.1. Valuable Postmortem Questions

- Upon assigning severity, did on-call know **which roles were automatically required** and how to summon them?
- Was the incident delayed by **missing ACK**, missing execution rights, paging the wrong group, or lacking a decider?
- Why weren't **people needing to act** separated from **people only needing updates**?
- Was the IC appointed on time, or interrupted by requests to directly edit systems?
- Were exception paths present for **data, security, deadlines, and concentrated tenant outages**?
- Once a message went out, did recipients understand the required action or approval?
- When SEV changed, did the team update **staffing, escalation, cadence, and stakeholders** together?
- When mitigation succeeded, did anyone leave the bridge before **data and users were verified**?
- Were roles and authority handed off during shift changes or concurrent incidents?
- Do channels, rotations, or paging tools need changes to prevent missed alerts during comms outages?

Postmortem outcomes must yield owned improvements with **owners, due dates, and acceptance criteria**. The goal is fixing response structure, not blaming individuals for missing context or permissions the system failed to provide.

### 14.2. Three Drill Exercises

**Drill 1 — Nobody ACKs at high SEV.** Simulate a wide checkout outage; primary misses the phone, secondary is handling another incident. Require participants to follow backup routes, assign DRI, log timeline, and avoid untargeted mass paging.

**Drill 2 — Single-tenant incident with sensitive data.** Only one object has faulty permissions, with no download proof. Require identifying technical, security/privacy, comms, and approval roles. Never self-announce data was stolen.

**Drill 3 — Mitigation cuts failed requests yet consequences remain.** Rollback drops 5xx, 150 pending transactions, backup region nears capacity. Team decides SEV hold/change, who stays, who leaves bridge, re-escalation triggers, and status update text.

Post-drill, review **impact accuracy, time to owner/ACK, role split, communication, escalation conditions, and handoff quality**. Differences across teams provide data to refine runbooks and training, not evidence of personal failure.

## 15. Checklist for Mapping Severity Before and During Incidents

- [ ] Described **user/business/data consequences** and assigned provisional severity per policy, not error codes alone.
- [ ] Kept severity, priority, state, confidence, and peak severity **stored separately with accurate meanings**.
- [ ] Named **IC or clear coordinator** matching scale and participating team count.
- [ ] Named **Technical Lead / action owner**, avoiding concurrent conflicting production edits.
- [ ] Added **impact, comms, scribe, data, security, business** roles per real need.
- [ ] **Paged only immediate action owners**; updated aware-only audiences via appropriate channels.
- [ ] Every paged person receives **specific ask, owner, ACK path, policy deadline, and backup route**.
- [ ] Distinguished **technical, authority, non-response, and specialized escalations**.
- [ ] Internal/external updates have **owner, audience, cadence, and approval authority**.
- [ ] Messages separate **confirmed / suspected / unknown**, stating active steps and next checkpoint.
- [ ] When SEV changes, **staffing, cadence, notices, and escalation** are reviewed simultaneously.
- [ ] When mitigation improves signals, **scale down / downgrade** only after verifying user journeys, data, stability, and residual items.
- [ ] Prolonged incidents use **rotations and confirmed handoffs**.
- [ ] Timeline preserves **evidence, decision makers, escalations, peak level, and check outcomes**.
- [ ] Post-incident, runbooks and rotations are improved from owned postmortem and drill findings.

**Key takeaway:** Effective severity mapping is not just tying headcount to a SEV code. It is **turning consequence assessment into a command system with clear ownership, right-sized staffing, audience-appropriate channels, and unbroken escalation paths**. As evidence shifts, response staffing must adapt under control; during recovery, scaling down must rest on **user experience, data correctness, and remaining risk**—not merely that a mitigation command ran.
