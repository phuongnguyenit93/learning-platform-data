# Testing Emergency Call Paths and Fallback Channels

## Learning Objectives

After this lesson, learners will be able to:

- Describe the entire **emergency paging/call path** from monitoring signal to a **capable human confirming intake**, distinguishing `fired`, `routed`, `sent`, `delivered`, and `acknowledged`.
- Identify **common-mode failures** that break both primary and fallback paths simultaneously, especially shared providers, networks, identity systems, or schedule data sources.
- Design and test **fallback channels**, **call trees**, primary/backup tiers, final escalation, and manual activation when the paging platform fails.
- Build tests spanning **simulation, controlled end-to-end tests, and outage tabletops** with clear participants, safety bounds, expected outcomes, and objective evidence.
- Respond when responders miss calls, ACKs fail to sync back, schedules break, SSO/MFA goes down, or the incident bridge fails.
- Analyze test results, fix runbooks/directories/routing, and use blameless postmortems to sustain continuous readiness.

This lesson belongs to the **On-Call Operations** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. Across this module, learners practice **detection, impact severity classification, Incident Command, investigation, mitigation, and recovery verification**, followed by **emergency communications, blameless postmortems, runbook improvements, and response drills**. If the emergency call path fails, even an accurate technical alert may never reach someone who can act. Reachability must therefore be **tested like any other component of service reliability**, not merely documented on paper.

> **Principle:** "Tooling reports notification sent" does not mean "a responder accepted accountability." A fallback path only matters if it activates **while the primary path is failing**, reaches a real person, enables triage to start, and does not share every failure mode with the primary path.

## 1. What Is an Emergency Call Path and Why Test It?

**An emergency call path** is the chain of systems, policies, and people that mobilizes responders when signals indicate a potentially major incident. Minimum chain:

1. **Detection source:** SLI/alert rule, synthetic monitoring, customer or support escalation.
2. **Routing:** selects owner, severity, paging policy, and active on-call schedule.
3. **Delivery:** emits push, voice call, SMS, or alternate emergency channel per policy.
4. **Intake:** right person ACKs, identifies the affected service, and starts acting.
5. **Escalation:** if unacknowledged, calls backup/final tier, or activates fallback procedure.
6. **Coordination:** when incident criteria are met, invites IC and relevant teams; maintains comms and decision logs.
7. **Maintaining and restoring comms:** if primary tooling fails, operates via alternate path and reconciles after recovery.

### 1.1. States That Must Never Be Conflated

| State | Known for certain | Not yet proven |
| --- | --- | --- |
| **Alert fired** | Signal met rule criteria | Whether right team was chosen |
| **Routed** | Routing engine picked a target per rules | Whether schedule is staffed or contacts work |
| **Sent / accepted by provider** | Sending service accepted the API call | Whether responder's phone received anything |
| **Delivered** | Provider reports channel delivery per its semantics | Whether responder saw/heard it and took ownership |
| **Read / opened** | Signal user viewed notification, if supported | Whether they accepted the task or can act |
| **Valid ACK** | Eligible responder accepted initial intake responsibility | Whether investigation/mitigation/recovery succeeded |
| **Engaged / active** | Evidence responder is triaging, updating, or mobilizing help | Whether incident has recovered |
| **Mitigated / recovered** | Impact reduced / recovery criteria met | Whether all data, backlog, and post-incident obligations finished |

The end goal of a **call-path test** is not `sent=true`; it must prove **the right accountable person received intake and can enter the response workflow**. If a test only verifies that a sending API returns HTTP 200, label it accurately as a **delivery integration test**, never an end-to-end test.

### 1.2. End-to-End Picture

~~~mermaid
flowchart LR
    A["Alert source / independent detection"] --> B["Alert router + service catalog"]
    B --> C["Resolve primary/backup schedule"]
    C --> D["Primary paging platform"]
    D --> E["Push / voice / SMS"]
    E --> F{"Valid human ACK?"}
    F -- "Yes" --> G["Triage + IC when needed"]
    F -- "No" --> H["Backup / escalation"]
    H --> G
    B -. "Primary path unavailable" .-> I["Emergency fallback route"]
    I --> J["Protected directory / call tree"]
    J --> K["Independent channel + human confirmation"]
    K --> G
    G --> L["Timeline / comms / recovery verification"]
~~~

**Note:** the fallback dashed arrow only works if a mechanism **detects the primary path is broken** and an authorized person/team **activates fallback**. If alerts sit trapped inside a broken router and nobody notices, paper diagrams will not save response.

## 2. Identifying Potential Failure Points

Redundancy is frequently overestimated when operators change only the **display channel** while keeping the **underlying dependency that failed**.

### 2.1. Failure Map by Hop

| Hop | Typical failure | Detection signal | Fallback or investigation path |
| --- | --- | --- | --- |
| **Alert source** | Monitoring/collector drops data, rule stops evaluating | Missing heartbeat, independent synthetic fails | Synthetic check outside fault zone, manual report via support |
| **Alert router** | Bad rule, backed-up queue, webhook/API error | Routing errors, latency, test event never hits provider | Manual intake per runbook, independent alert source |
| **Catalog / schedule** | Missing owner, empty schedule, stale override/cached roster | Resolver fails to return primary/backup | Staffed fallback tier with own schedule and valid responders |
| **Paging provider** | API failure, false success status, service outage | Independent health check, missing canary ACK | Comms tool/channel independent of that provider |
| **Carrier / device** | Dead battery, DND, bad SIM, roaming, dead zone | No ACK despite delivery; channel test fails | Backup on different device/carrier if available; call tree |
| **Identity / SSO / MFA** | Cannot sign in to view or ACK | Login failures, revoked rights, identity outage | Approved manual contact and manual ACK logging procedure |
| **Human** | Sudden leave, primary equals backup, overload | No-ACK, zero updates, coverage gap | Escalate to backup staff and redistribute load |
| **Incident bridge** | Chat/video/bridge shares a failing dependency | Cannot join, missing updates | Alternate emergency voice/chat channel and temporary log |
| **Offline directory** | Stale copy, unreadable, unclear access rights | Drill fails to open directory, departed names remain | Maintain, test access, and keep protected backup copy |

### 2.2. Common-Mode Failures

Suppose primary sends **push** and backup sends **SMS**, yet both originate from the **same paging provider**. If the phone app breaks, SMS helps. If the paging provider's API or tenant goes down, push and SMS fail together.

Similarly:

- Two chat workspaces behind the same **SSO** lose independence when the identity provider fails.
- Two phone numbers on the **same carrier** can fail together in a regional carrier outage.
- An "offline" directory stored on a cloud drive requiring **that same broken SSO** is not offline-ready.
- Two paging apps reading the **same schedule database** both pick the wrong responder if the schedule is misconfigured.
- Paging a backup who is the **same person as primary** adds zero resilience.

**Independence is relative to specific failure scenarios**; no path is immune to everything. The goal is ensuring no single failure wipes out every path to a responder.

### 2.3. Independence Check Matrix

| Dependency | Primary path (example) | Weak fallback | Stronger fallback for that failure |
| --- | --- | --- | --- |
| Paging platform | Provider A push | SMS also from Provider A | Call tree / channel whose transport does not depend on Provider A |
| Device network | Phone on Carrier X | Another app on same phone/Carrier X | Backup responder on different carrier/device/location where feasible |
| Identity | Sign in via primary SSO | Emergency link also requires primary SSO | Approved emergency-access procedure tested independently |
| Schedule | Schedule inside Provider A | Month-old screenshot | Maintained backup roster with owner, version, review expiry, and verification |
| Incident chat | Main chat workspace | Another channel in same workspace | Voice bridge/channel outside that workspace's failure domain |
| Responder | An primary | An also backup | Chi or another qualified consenting backup |

**Never claim two paths are independent based solely on vendor names.** Audit shared components: Internet, DNS, SSO, power, devices, owners, webhooks, schedules, and credentials.

## 3. Classifying Primary, Backup, and Final Fallback Paths

### 3.1. Three Distinct Layers

- **Primary path:** everyday path for emitting alerts and capturing ACKs per escalation policy.
- **First-tier backup path:** alternate responder/channel when primary misses ACK or one delivery mode fails; may share provider if risk policy accepts that trade-off.
- **Independent emergency path:** manual call tree or alternate platform usable when **the entire primary paging provider, SSO, or router fails**.

For example, push followed by voice call from the same provider is **multi-channel notification**, not proof of provider-independent fallback. State precisely **which failure scenario each fallback covers**.

### 3.2. No-ACK Escalation vs. Provider Outage

| State | Required action | Why |
| --- | --- | --- |
| Primary misses ACK while provider is healthy | Page backup then final tier per timer | Likely one person or device unavailable |
| Provider reports send errors or verified outage | Activate independent path immediately per policy; do not wait out all timers | Retries on the same broken provider will likely fail |
| Provider reports sent yet zero ACKs arrive | Continue backup/final tier; check delivery and channel health in parallel | `sent` never guarantees human receipt |
| Schedule unqueryable | Use owned intake/call tree and maintained roster | Missing responder data, not just transport |
| Alert rule fails to fire events | Trigger from synthetic check / alternate report via manual path | Healthy paging provider has nothing to send |
| ACKed yet responder cannot act | Functional escalation to authorized operator/SME | Beyond notification delivery now |

**The goal is not calling as many people as possible.** One announced owner must hold accountability, supporting teams take clear roles, and responders avoid conflicting production edits caused by fragmented channels.

## 4. Prerequisites Before Claiming a Fallback Path Exists

A fallback path is incomplete if it is just a few phone numbers in a spreadsheet.

### 4.1. Minimum Capabilities of a Fallback Path

1. **Activator:** who detects primary path failure and holds authority to initiate fallback? Is that role staffed?
2. **Activation criteria:** which timeout or signal triggers switching channels, and when does immediate activation bypass timers?
3. **Contact source:** official maintained roster/call tree kept current.
4. **Alternate transport:** voice, another platform, authorized direct contacts; verify it avoids the broken component.
5. **Recipient:** qualified, authorized primary/backup/incident intake able to triage.
6. **Intake confirmation:** verbal or surviving-tool ACK rule; ringing alone is never acceptance.
7. **Non-response escalation:** sensible step cap, deadlines, and explicit final tier.
8. **Coordination venue:** backup incident bridge and temporary timeline location if main chat/ticketing is down.
9. **Failback criteria:** how to verify primary provider recovery, reconcile events, and prevent duplicate pages.
10. **Information protection:** sensitive contact data stored/accessed per policy, with access control, backups, and tested access when SSO is down.

### 4.2. Invariants That Must Hold

- Every critical service has **at least one reachable accountable contact during committed hours**; backup and escalation stay valid.
- Fallback **avoids re-calling the known unavailable person** where possible; never relies solely on one device.
- Each call hop defines **caller, expected recipient, deadline, confirmation method, and next step**.
- While no responder confirms, status remains **critical unowned**—never mark "handled" just because the list was dialed.
- Fallback users **never exceed production privileges**, borrow accounts/OTPs, or push customer data onto insecure channels.
- Once triggered, there must be a path to **reconcile status and ownership** back into main incident systems upon recovery.

## 5. Designing an Emergency Call Tree

**A call tree** is an ordered or branching contact procedure to find an accountable responder and expand capacity when needed. It can run manually, automatically, or both.

### 5.1. Sample Call Tree for a Critical Service

Suppose production Payment API is owned by Core Payment with an independent incident intake path.

~~~mermaid
flowchart TD
    S["Primary paging path unavailable detected"] --> A["Emergency activator / intake"]
    A --> B["Contact active primary"]
    B --> C{"Primary confirms intake?"}
    C -- "Yes" --> R["Triage + log responder"]
    C -- "No / timeout" --> D["Contact scheduled backup from roster"]
    D --> E{"Backup confirms intake?"}
    E -- "Yes" --> R
    E -- "No / timeout" --> F["Final tier / emergency response team"]
    F --> G{"Someone takes accountability?"}
    G -- "Yes" --> R
    G -- "Not yet" --> H["Continue emergency protocol; flag critical unowned"]
    R --> I["Activate IC/SMEs if severity requires"]
    I --> J["Fallback comms + temporary timeline"]
~~~

The "critical unowned" branch must be an **active continuation state**, not a dead end. When a real shift has zero responders, escalate immediately to authorized coordination leadership to mobilize staff.

### 5.2. Sample Call-Tree Role Table

| Tier | Where resolved from | Role | When to advance to next tier |
| --- | --- | --- | --- |
| **Tier 0 – Activator** | Incident intake or primary-path watcher | Detects outage, opens procedure, logs timeline | If unable to reach responders directly |
| **Tier 1 – Primary** | Active schedule/roster | ACK, service triage | No ACK / unavailable by deadline |
| **Tier 2 – Backup** | Verified backup schedule | Take ownership or primary support | No ACK, missing rights, or overloaded |
| **Tier 3 – Final tier** | Authorized emergency response contact | Mobilize capable staff, coordinate fallback | Still no owner → critical unowned emergency |
| **IC / specialists** | IC rota and catalog SMEs | Coordinate incident, resolve dependencies | Triggered by severity/capability, not strictly sequential |

These tiers are **design examples**, not an actual org chart. Never place real phone numbers in training docs; resolve contact methods via access-controlled stores with tested emergency retrieval if primary identity fails.

### 5.3. Rules for an Effective Emergency Call

The caller must state at minimum:

> "This is an emergency test/response for **production Payment API**, event ID **INC-EXAMPLE-77**. Primary paging is down; verified impact is payment success rate dropping sharply since **02:10 ICT**. Can you **accept the responder role** and confirm joining the fallback coordination channel? If not, tell me immediately so I can call the next person."

If it is a **drill**, open immediately with "DRILL, NO CUSTOMER INCIDENT" and call only scheduled participants.

**Valid confirmation** includes: recipient identity, service/incident, accepted role, timestamp, and next contact path. Use **read-back**: the recipient repeats back the task and update time to prevent mishearing under stress.

### 5.4. Recording Manual ACKs

When paging/SSO is down, responders cannot click ACK. Per policy, log in the temporary timeline:

~~~text
2026-12-01 02:15:30 +07:00
Event: EMERGENCY_MANUAL_ACK
Alert/Incident: INC-EXAMPLE-77
Service/Severity: payment-api / Sev1 (temporary classification)
Activated_by_role: incident-intake
Primary_delivery_state: paging-provider-unavailable
Responder_role: core-payment-backup
Responder_acknowledged: yes (voice confirmation with read-back)
Scope_accepted: initial triage and technical response
Coordination_channel: approved-secondary-bridge
Next_update: 02:25 +07:00
Evidence_location: restricted-emergency-log
~~~

This is **synthetic data**, free of real names/phone numbers. Distinguish **caller claims they dialed** from **recipient confirmed accountability**. Once primary tooling recovers, backfill into official incident audit logs without faking timestamps or rewriting history.

## 6. Ensuring Fallback Paths Are Truly Independent

### 6.1. Failure-Domain Analysis Before Choosing Channels

A practical approach is building a matrix of "which failure breaks which channel."

| Simulated failure | Push via Provider A | Voice via Provider A | Direct call from protected roster via Channel B | Fallback incident channel |
| --- | --- | --- | --- | --- |
| Primary push app broken | May fail | May work | May work | Depends on person/device |
| Provider A API outage | **Unreliable** | **Unreliable** | Works if independent of A | Works if independent |
| Primary SSO outage | May block login/ACK | May ring, hard to ACK in app | Works with proper emergency access | Check if sharing same SSO |
| Primary carrier dead zone | May fail | Fails on same carrier | Test alternate person/carrier | Can use alternate network |
| Schedule misconfigured | Calls wrong person | Calls wrong person | Works only if backup roster verified independently | Does not auto-pick person |
| Regional power/net outage | May fail | May fail | Needs out-of-region responder/channel | Depends on region, devices, connectivity |
| Both responders unavailable | No ACK | No ACK | Needs capable final tier | Healthy chat still creates zero staff |

**"May work" is not verified.** Tests must prove exact scenarios with evidence. Never assume voice, SMS, PSTN, or two carriers are automatically independent; services can share upstream providers or physical infrastructure.

### 6.2. Keeping Fallback Ready Yet Secure

- Define who may read the **emergency roster** and who triggers the call tree; enforce least privilege.
- Design **emergency access** for primary SSO outages with approval, audit trails, and post-use review.
- Maintain responder info across shift swaps, leave, device changes, and onboarding/offboarding.
- Never put personal directories, phone numbers, OTPs, recovery codes, tokens, or passwords into repos or broad runbooks.
- Stamp versions or verification dates on approved offline rosters; verify access when primary network/identity fails.
- Plan for when the directory maintainer is the person unreachable.
- Separate **contact data** from **sensitive technical details**: on less-secure fallback channels, exchange only incident ID, scope, and how to enter the official approved channel.

If policy prohibits offline copies of certain contact details, design an equivalent **approved emergency-access method** and test it under simulated primary-system outage. Never keep unsanctioned personal contact spreadsheets.

## 7. Levels of Testing Primary and Fallback Paths

A single API ping cannot replace end-to-end verification. Use four levels:

| Level | Goal | Example | Limitation |
| --- | --- | --- | --- |
| **L1 – Config check** | Rules, schedules, contacts, backup, access all valid | Inspect primary/backup resolver at timestamps | Does not prove notifications deliver |
| **L2 – Flow simulation (dry-run)** | Escalation/fallback logic picks right roles and channels | Mock primary no-ACK, provider outage | Does not prove devices or humans respond |
| **L3 – Controlled end-to-end test** | From test event to right recipient and ACK | TEST-labeled page to consenting responder | Testing only healthy conditions leaves fallback unproven |
| **L4 – Component-outage drill (tabletop / controlled chaos)** | Fallback works while a dependency is simulated down | Simulate Provider A down, run Call Tree B, log manual ACK | Must avoid user impact or masking real incidents |

Each level yields distinct evidence. Combine **levels by risk**, avoiding breaking production just to prove fallback works.

### 7.1. What Not to Do During Tests

- Never inject fake Sev1s into real customer streams causing alarm fatigue or false incidents without approval.
- Never intentionally break the production paging provider just to see if responders "figure it out."
- Never call public emergency services to test internal call paths.
- Never notify unbriefed, non-consenting people except under policy-approved operational audits.
- Never flood SMS/voice, reset production schedules/SSO, or leak phone numbers or secrets.
- Never accept "saw the message" as proof of accountability when the test target is ACK.

## 8. Preparing an Emergency Call-Path Drill

### 8.1. Defining Scope and Success Criteria

Before testing, document:

1. **Scenario:** push-only failure, full paging provider outage, SSO outage, schedule failure, or unreachable primary?
2. **Target:** selected service/team/schedule, region, and support window.
3. **Participants:** primary, backup, activator, timekeeper, observer, mock IC or facilitator.
4. **Test signal:** uniquely identified event tagged `exercise=true`, isolated from live alerts.
5. **Channels used:** primary, fallback, coordination venue; who may unlock the roster.
6. **Safety bounds:** zero production impact, stop authority, no out-of-scope calls.
7. **Timing assumptions:** drill-approved ACK/escalation thresholds, not implying universal SLAs.
8. **Pass criteria:** right recipient, verbal/tool ACK, timing and trace, fallback bridge opened.
9. **Abort conditions:** real customer alert arrives, participant pulled into live response, data leak, mispage risk, or out-of-bounds error.
10. **Evidence store:** access-controlled drill log, fix tickets, and owners.

### 8.2. Example Test Contract

~~~yaml
# PSEUDO-DATA: drill plan example, not live tool syntax.
exercise_id: "DRILL-CALLPATH-009"
service_id: payment-api
environment: simulated
scope: "paging provider primary unavailable"
time_zone: Asia/Ho_Chi_Minh
participants:
  initiator_role: incident-intake-exercise
  primary_role: core-payment-primary-test
  backup_role: core-payment-backup-test
  observer_role: reliability-facilitator
expected:
  primary_path_unavailable_detected: true
  independent_fallback_activated: true
  backup_contact_resolved_from_approved_roster: true
  qualified_responder_voice_ack: true
  incident_bridge_secondary_available: true
  timeline_recorded_without_sensitive_contacts: true
safety:
  use_test_labels: true
  no_customer_impact: true
  no_unsolicited_pages: true
  abort_on_real_sev1: true
  avoid_disabling_production_provider: true
evidence:
  record_start_and_ack_with_timezone: true
  record_delivery_vs_human_ack_separately: true
  record_route_version_and_failure_injected: true
  create_corrective_ticket_on_failure: true
~~~

Names in YAML are hypothetical. Use real sandboxes when tools provide them. When touching primary systems, obtain approval and design tests so **live incident paths remain intact**.

### 8.3. Preflight Steps

- [ ] Participant list and permitted call scope confirmed.
- [ ] Checked active schedule/handover times; no clash with open Sev1/Sev2.
- [ ] Primary and fallback channels passed access checks.
- [ ] Activator knows how to unlock roster/call tree **while Provider A and SSO A are considered down** per scenario.
- [ ] Observer has synchronized clock, log template, and abort criteria.
- [ ] Agreed opening phrase "DRILL – NO REAL INCIDENT."
- [ ] Recovery plan ready if test accidentally emits real pages or disrupts primary channels.

## 9. End-to-End Verification Procedure

### 9.1. Phase A – Schedule Routing Check

Pick test timestamps **before, at, and after shift handover**, verifying primary/backup resolve accurately. Overrides, leave, time zones, ownership changes, and special shifts must all reflect properly.

**Pass criteria:** zero gaps, no single person holding both primary and backup outside approved rules, valid contact channels on resolved responders.

### 9.2. Phase B – Primary Path Test

Emit a clearly labeled test notification within permitted scope. Trace:

1. Alert router accepts event and picks right service/team.
2. Resolver selects right active responder.
3. Paging provider accepts request and sends over expected channel.
4. Responder's device/account confirms receipt **under test conditions**.
5. Responder ACKs officially and confirms ability to start triage.
6. Audit log retains ID, timestamps, rule, and recipient.

If any hop fails, **mark FAIL at that exact hop** rather than blurring it into "paging tested."

### 9.3. Phase C – No-ACK and Backup Test

In a drill where primary intentionally **does not ACK**, observer verifies backup is paged at threshold. Retries never reset the timer. Backup confirms via test channel and holds clear initial ownership.

At the late-ACK boundary, log both the backup page and primary reappearing; coordinator assigns clear roles to prevent conflicting production changes.

### 9.4. Phase D – Provider Outage and Independent Channel Test

**Never turn off Provider A in production.** Simulate failure at control/sandbox layer or tabletop:

- Declare "Provider A unavailable," banning any tool depending on A during the scenario.
- Activator retrieves approved backup roster without querying Provider A.
- Calls backup via Channel B per test policy.
- Recipient confirms **via read-back**: incident ID, role, initial step, and update time.
- Moves to fallback bridge; observer verifies shared dependencies were truly bypassed.
- Records temporary timeline, activation time, time to ACK, failures, and fixes.

**Pass criteria:** scenario proves a working path from **detecting primary-path outage** to **a real responder accepting accountability**. One successful call from a manager's phone when nobody knows when to initiate it is **insufficient**.

### 9.5. Phase E – Post-Recovery Reconciliation Check

- Record manual pages, ACKs, and assigned tasks.
- Match event IDs to main alerts/incidents without spawning duplicate incidents for the same impact.
- Confirm single coordinator or clear owners for open streams.
- Avoid replaying a flood of stale pages without dedup and live-impact checks.
- Restore primary schedules, policies, bridges, and monitoring; verify with a test event.
- Retain outage start, fallback activation, recovery time, and fix tickets.
- Close test only once both **call path** and **accountability records** are verified.

## 10. Mandatory Test Suite by Failure Mode

| ID | Test scenario | Observable expectation |
| --- | --- | --- |
| **CP01** | Urgent test event during normal shift | Right scheduled primary, valid ACK, complete audit |
| **CP02** | Primary misses ACK | Backup paged per policy, task owner clear |
| **CP03** | Both primary and backup miss ACK | Final tier triggered; unowned state not masked |
| **CP04** | Push blocked on primary device | Alternate channel/backup works with human ACK |
| **CP05** | Provider A API unavailable (simulated) | Outage detected and independent channel activated |
| **CP06** | Provider A reports sent yet zero ACK | Escalation does not halt on `sent` or `delivered` |
| **CP07** | Primary SSO/MFA unreachable | Approved manual contact/ACK path works without sharing credentials |
| **CP08** | Schedule unqueryable | Versioned fallback roster has qualified staff, no stale names |
| **CP09** | Call tree depends on same failing provider | Test catches common-mode failure; **does not** pass independent fallback |
| **CP10** | Primary's carrier/device unreachable | Sufficiently independent person/channel works per scenario |
| **CP11** | Shift change occurs mid-test | New event hits incoming person; open incident keeps handed-over owner |
| **CP12** | Person in roster left team | Not paged; roster fixed and contacts verified |
| **CP13** | ACK arrives right as backup gets paged | Logs record both, clear owner announced, no duplicate actions |
| **CP14** | Provider recovers and replays old events | Dedup/reconciliation prevents duplicate false incidents |
| **CP15** | Main chat/bridge also goes down | Temporary bridge/channel works, coordinator clear |
| **CP16** | Real Sev1 hits during drill | Drill aborts, live response prioritized, no message confusion |
| **CP17** | Two concurrent Sev1s with tight staffing | IC/backup split load without dropping new alerts |
| **CP18** | Fallback channel contains sensitive contacts | Proper access control; no sensitive leaks in test logs |
| **CP19** | Trigger fallback when primary monitoring dies | Independent signal/contact detects and calls right person |
| **CP20** | Channel B recipient ACKs without triage rights | Functional escalation triggers; not marked full end-to-end pass |
| **CP21** | Offline directory fails to open when SSO breaks | Failure caught; requires approved emergency access fix |
| **CP22** | Alert silenced yet new critical signal arrives | Mobilization path preserved per policy; real impact checked |
| **CP23** | Voice channel rings with no answer | No ACK yet; advances to backup/final tier |
| **CP24** | Failover routes right yet audit fails to save | Test flagged missing evidence; use temp log and fix logging |
| **CP25** | Responder relies on one phone for two apps | Limited redundancy noted; add staffing/channel fallback if needed |

**"Fail" results are valuable data**, never something to hide. Each missing capability/fallback gets a fix owner, risk rating, deadline, and retest result. Never mark "pass" if the test skipped the exact component claimed as backup.

## 11. Call-Path Fallback Runbook Template

An operational runbook needs a **short entry point** usable even under poor network or time pressure. Template below is illustrative; real contact details belong in access-controlled tools.

~~~markdown
# Emergency call-path fallback — <service / policy>

## 1. When to activate
- Service / environment and severity conditions:
- Signals of provider/alert router/schedule/SSO unavailability:
- Roles authorized to activate:
- Emergency log location if incident system is down:

## 2. Retrieving approved contact roster
- Primary source:
- Emergency-access source when primary is unavailable:
- Maintainer / last verified date:
- How to confirm roster is not expired:
- Do not copy personal phone numbers / tokens here.

## 3. Contact order
| Step | Role | Independent channel | Confirmation deadline | If unresponsive |
| --- | --- | --- | --- | --- |
| 1 | Active primary | <approved channel> | <per policy> | Call backup |
| 2 | Active backup | <approved channel> | <per policy> | Call final tier |
| 3 | Incident intake / last resort | <approved channel> | <per policy> | Flag critical unowned and continue emergency path |

## 4. ACK / read-back
- Recipient, role, service, incident ID:
- Task and impact owner:
- Update deadline, comms channel:
- Accountability timestamp with time zone:
- Where to log while primary tools are down:

## 5. Coordination
- Activate IC per severity:
- Fallback voice bridge / chat channel:
- Dependency specialists and escalation paths:
- Rule against unauthorized production changes:
- Communications lead and scribe:

## 6. Returning to normal operations
- Criteria proving primary paging recovered:
- Syncing ACKs/timelines, deduplicating:
- Checking schedules/policies and test event:
- Who approves closing fallback, close timestamp:
- Follow-up tickets for runbook/directory/channel fixes:
~~~

### 11.1. Sample Drill Dispatch Prompt

> **DRILL – no real incident.** Simulating primary paging provider outage from 14:00 ICT. Activator uses approved backup roster and contacts backup on Channel B. Recipient confirms verbally: "I accept responder duty for drill event DRILL-CALLPATH-009, ready to open test dashboard, next update at 14:10." Observer logs timestamp, channel, confirmation, and injected failure point.

Long runbooks are hard to scan under stress, so place a **5–8 step quick-start** at the top or link straight to emergency activation. Detailed fields serve coordinators and post-incident review without burying the first step.

## 12. Observing and Detecting Call-Path Failures

If **nobody knows the call path is broken**, even a well-built fallback stays unused. This is an observability problem for the response system itself.

### 12.1. Monitoring Signals to Have

| Signal | Meaning | Response |
| --- | --- | --- |
| **Paging API errors** | Provider returns auth errors, 5xx, or send failures | Check scope, switch to fallback if critical alerts affected |
| **Queue delivery lag** | Notifications piling up or abnormally delayed | Check router, provider, and notify via independent channel |
| **Unacknowledged critical** | Critical alert lacks human ACK | Page backup/final tier, confirm real intake |
| **Schedule coverage gap** | Schedule missing valid primary/backup during support hours | Assign interim owner and fix schedule |
| **Unexpected fallback volume** | Spike in events hitting fallback path | Investigate metadata, owner, provider, integrations |
| **Contact test failing** | Responder push/voice/SMS channel fails | Swap person/channel, fix profile, retest |
| **Dead-man / heartbeat missing** | Monitoring component stops emitting periodic signal | Investigate whether monitoring/routing went blind |
| **Independent canary missed** | Periodic end-to-end test fails to get valid ACK as expected | Treat as call-path outage; trigger remediation |
| **Fallback roster stale** | Directory unverified or lists departed staff | Refresh roster, test emergency access |

**Never send "paging provider is down" alerts solely through that paging provider.** Use **independent monitoring outside critical dependencies** routed via an alternate path. Where full independence does not yet exist, document residual risk and establish manual reporting from operations/support.

### 12.2. Separating Detection Latency from Call Latency

To avoid masking a failing hop:

~~~text
T_detect_alert       = when monitoring creates the alert
T_route              = when router selects team/schedule
T_first_page_attempt = when first notification attempt starts
T_primary_ack        = when primary validly ACKs (if any)
T_fallback_trigger   = when fallback need is confirmed
T_fallback_ack       = when responder confirms via fallback

Alert-to-human-ACK   = T_first_valid_ACK - T_detect_alert
Fallback-activation  = T_fallback_trigger - T_first_page_attempt
Fallback-to-ACK      = T_fallback_ack - T_fallback_trigger
~~~

These milestone names are **illustrative**, not a universal standard. When no ACK arrives, **never assign time = 0**; report unowned/no-ACK rates or censored wait times separately. When testing dead alert sources, measure from when the **independent check or outage was detected**, not assuming primary alerts existed.

## 13. Evidence, Audits, and Pass Criteria

### 13.1. Minimum Test Record

| Field | Content |
| --- | --- |
| **Exercise ID / incident ID** | Single identifier spanning all channels |
| **Scope and failure assumption** | Service, simulated severity, components treated as down |
| **Rule/schedule/roster versions** | Exact sources used to resolve contacts |
| **Timestamps with time zone** | Start, failure detection, primary/backup calls, fallback activation, ACK, end |
| **Channels and failure domains** | Providers/shared components noted enough to assess independence |
| **Delivery vs. ACK separated** | Send, delivered, confirmer, confirmation method |
| **Resources / tasks** | People/teams holding ownership, IC/SMEs if needed |
| **Safety checks** | Zero user impact, zero unintended calls, zero data leaks |
| **Result** | PASS / FAIL / BLOCKED with rationale and objective criteria |
| **Follow-up** | Ticket, fix owner, deadline, retest date and outcome |

Avoid storing raw phone numbers or call recordings holding sensitive PII broadly as "test proof." Store **role identifiers, event IDs, timestamps, channels, and audited confirmations** per policy.

### 13.2. Tiered Outcome Grading

- **PASS end-to-end:** test alert → right responder → human ACK → able to start workflow under documented test conditions; complete timeline and safety.
- **PASS fallback per scenario:** primary path simulated down, detection/activation worked, Channel B reached real human with ACK and coordination; shared zero failure domain with tested outage.
- **PARTIAL:** channel opened without ACK, or ACKed while only able to read messages without triage ability; note what passed and failed.
- **FAIL:** no responder, couldn't open roster, called wrong person, breached safety limits, or missing alternate path in committed scenario.
- **BLOCKED:** drill halted by real Sev1, missing participant consent, or unsafe conditions. Never convert BLOCKED into PASS.

Honest reporting beats inflated pass rates. Partial results drive architecture upgrades and retesting.

## 14. Case Study: Paging Provider Outage Concurrent with SSO Outage

**Hypothetical context:** Production Payment API shows rising payment failures. Simultaneously, Paging Provider A drops API requests and corporate SSO goes down. Team maintains an emergency roster with approved emergency access, Channel B, and an incident bridge independent of main chat workspace.

### 14.1. Illustrative Timeline

| Time (ICT) | Event | What must be verified |
| --- | --- | --- |
| **02:10** | Independent synthetic check detects sharp drop in transaction success | Signal reaches intake even when primary router/paging fails |
| **02:11** | Independent health check reports Provider A API down | Do not wait endlessly retrying Provider A |
| **02:12** | Activator confirms engaging emergency protocol | Accountable role kicks off call tree |
| **02:13** | Opens fallback roster via approved non-SSO procedure | Roster current, right primary/backup, access works |
| **02:14** | Primary unreachable on fallback path | Log no-ACK event and escalate per policy |
| **02:16** | Backup answers Channel B call, reads back event, accepts responder role | Counts as **human ACK**; ownership logged |
| **02:18** | Backup joins Bridge B, checks SLIs and impact | Can begin triage despite broken main chat/pager |
| **02:20** | Confirms Sev1; summons IC and SMEs over surviving channels | IC assumes coordination, tech roles clear |
| **02:29** | Approved mitigation starts cutting errors | Continue watching SLIs, data, backlog, risks |
| **02:45** | Paging A shows recovery signs while SSO stays unstable | Do not drop fallback prematurely without full check |
| **03:05** | Pager/SSO meet defined recovery criteria, test event passes end-to-end | Reconcile timeline, owners, retries, and notices before exiting fallback |

**All times, systems, and mitigation results are hypothetical.** The goal is proving **intake and response coordination**; it never guarantees every service outage fixes within that duration.

### 14.2. Decision Points to Evaluate

**Point 1 – What if the synthetic check also depends on the failing region?** Need an out-of-region detector or approved manual reporting flow. Tests must prove an independent **detection channel** actually exists.

**Point 2 – What if the offline roster opens yet is outdated?** Cannot mark pass. Need an updated intake/final tier, roster maintenance, and swap-sync rules. A stale roster can be worse than none by creating false confidence.

**Point 3 – What if backup answers yet lacks production rights?** Initial ACK occurred yet execution capacity is missing. Backup summons an authorized operator/SME per policy, retains tracking, and never borrows credentials.

**Point 4 – What if Provider A recovers and replays old pages?** IC/coordinator anchors one main incident/owner, marks duplicates, and checks which alerts remain active. Never let replays trigger dozens of responders making conflicting edits.

**Point 5 – What if SSO stays broken while paging looks healthy?** Primary path may still lack full **ACK and incident response** capability. Keep fallback active until sign-in, schedule lookup, delivery, and human intake all meet criteria.

## 15. Recovery and Failback from Fallback to Primary Path

**Failback** is more than flipping a switch. Returning too soon can leave an active incident unowned or split timelines across two venues.

### 15.1. Failback Criteria to Verify

- Primary provider publishes recovery and independent tests confirm API/notifications work.
- Active routing policies and primary/backup schedules resolve accurately.
- Active responder contact methods receive test notifications and ACK per approved criteria.
- SSO/MFA and incident/runbook access meet minimum needs; otherwise keep fallback active.
- Alert queues/retries controlled to avoid duplicate pages waking the wrong people.
- Open incidents keep unified IC, responders, specialists, and update cadence.
- Emergency logs are **reconciled** without distorting real event timestamps.
- Authorized role announces **fallback close time**, who monitors initial period, and re-activation triggers if errors return.

### 15.2. Audit Recovery Principles

Keep distinct records of:

1. **Actual event timestamp** (per caller/observer clock).
2. **Backfill entry timestamp** once primary systems recover.
3. **Verification source** for manual ACK and who entered it.
4. **Open statuses** and changes executed during fallback.

Never rewrite a manual event as "app ACK at 02:16" if the app was down. Postmortems need to see **what the system failed to do** in order to fix root causes.

## 16. Maintenance Cadence and Quality Metrics

### 16.1. When Must Re-Testing Occur?

No single cadence fits every organization. Match frequency to **risk, impact, and rate of change**:

- When adding/removing rotation members or changing final-tier contacts.
- When changing phone numbers, devices, SSO, providers, or fallback channels.
- When transferring service ownership or changing Sev1/Sev2 policies.
- Before major releases, peak retail events, or major incident exercises.
- After a no-ACK failure, misroute, provider outage, or failed test.
- On an organization-approved periodic drill schedule paced to avoid excessive on-call fatigue.

For critical paths, frequent config checks make sense; **live voice/page tests** should run under control without disrupting sleep unnecessarily.

### 16.2. Illustrative Metrics

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| **Primary path success** | In-scope tests ACKed via primary path | Does not represent provider-outage fallback |
| **Fallback activation success** | Scenarios needing fallback that triggered properly | Must account for undetected provider outages |
| **Fallback-to-human-ACK latency** | From fallback activation to real human confirmation | Separate from failure detection and routing time |
| **Unowned critical duration** | Time critical alerts lacked an eligible responder | High-risk metric; never hide never-ACKed alerts |
| **Independent-path coverage** | Critical services with passing test for defined failure mode | Name exact scenario; never claim absolute independence |
| **Stale contact/roster rate** | Share of outdated contacts or unstaffed routes | Fix swap and offboarding workflows |
| **Call tree hop success** | Share of contact attempts yielding valid confirmation | Check deadlines and overly deep hop chains |
| **Exercise pass by failure mode** | Test pass rate segmented by failure type | Report provider, SSO, schedule, device, network separately |
| **Audit completeness** | Tests preserving full ID, timestamps, ACK, route, owner | Missing audit hinders investigation and fixes |
| **Corrective-action closure** | Post-test fixes backed by passing retests | Closing a ticket alone does not retire risk |

~~~text
Fallback activation success (%) =
    Scenarios requiring fallback where system/on-call activated properly
    ------------------------------------------------------------------- × 100
                 Total fallback-required scenarios tested

End-to-end human ACK success (%) =
    Valid tests reaching an eligible responder with confirmed ACK
    ------------------------------------------------------------- × 100
                       Total valid tests run
~~~

**Keep denominators transparent.** Testing only while the provider is healthy yields 100% pass rates without proving fallback. When reporting TTA, report unACKed alerts separately rather than silently excluding them.

### 16.3. Blameless Postmortems

If an incident slowed down because responders could not be reached, analyze:

- Which hop broke: detection, routing, schedule, provider, carrier, device, identity, or ACK?
- Did the fallback share a failure mode with the primary path?
- Who owned activation and did they know the trigger conditions?
- Was the roster current and accessible without primary identity?
- Were primary/backup available, authorized, and not overloaded?
- Were test, acceptance, and ACK measurement rules clear?
- How long did fallback run, and did failback spawn duplicates?
- What test or monitoring signal could have caught the flaw beforehand?
- Do fixes have owners, due dates, and **retest criteria**?

The goal is **improving communication architecture, on-call workflows, observability, and runbooks**—never blaming someone for a broken device or undelivered system alert.

## 17. Practice Exercise: Designing Two Fallback Paths

### 17.1. Prompt

Core Payment covers production Payment API 24×7. An is primary, Chi is backup. Setup:

- Monitoring and alert router send pages via **Provider A**.
- Provider A is configured for **push then SMS**; both use Provider A's API.
- On-call schedule lives in Provider A; a roster snapshot sits in cloud drive behind **shared SSO**.
- Responders carry one phone for both push and SMS.
- Main incident bridge runs on the same SSO system.
- Separate incident intake contact exists with Channel B, lacking automated triggers or clear docs.
- Team must prepare for **Provider A and SSO failing simultaneously** during peak hours.

### 17.2. Questions

1. In this setup, **do push and SMS genuinely back up a Provider A outage**? Why?
2. Does the cloud-drive roster work when SSO is down?
3. Who must detect Provider A is down and **activate Channel B**? What if primary monitoring is also down?
4. Which call-tree roles ensure no critical alert drops?
5. If An does not answer yet Chi confirms via phone call, what evidence must be logged?
6. If Chi lacks production log access, is response "complete"?
7. How do you test Channel B independence **without breaking Provider A in production**?
8. When Provider A recovers and replays 20 pages, how do you avoid reopening duplicate incidents?
9. State three PASS criteria and two FAIL cases for this drill.
10. Create a post-test update checklist for roster, emergency access, and runbooks.

### 17.3. Suggested Answers

**1.** No. Push and SMS cover app crashes or single-device data drops, yet both depend on Provider A's API and fail together when A goes down.

**2.** Unlikely; if opening it requires broken SSO, it cannot be relied upon. Establish an approved emergency-access/roster method independent of primary SSO.

**3.** Intake contact or an **independent monitoring check** must own detection and activation. If monitoring shares the failure domain, add out-of-band synthetic checks or approved manual reporting.

**4.** Activator, active primary/backup, final tier, IC/intake as needed, and impact SMEs; each hop has deadlines and confirmation. Do not blast everyone on the first ring if criteria are unmet.

**5.** Log event ID, timestamp with time zone, caller/receiver by role ID, Channel B, read-back confirmation, Chi's accepted task, temp timeline location, and next update time.

**6.** No. Initial ACK occurred, yet **functional escalation** to an authorized operator is required while preserving ownership and assessing triage ability.

**7.** Use sandbox or tabletop assuming A unavailable; bar activator from any tool tied to A; reach consenting test responders via Channel B, log outcomes, and audit shared dependencies.

**8.** Reconcile event IDs against the open incident, deduplicate, and update timeline; IC confirms single owner so replays do not spawn competing change streams.

**9.** Example PASS: A outage caught, independent roster opened, human ACKs, Bridge B started. FAIL: roster blocked by SSO; or calls placed with nobody confirming ownership.

**10.** Roster owner, review expiry, policy-compliant emergency access check, Channel B reachability, concise activation runbook, and tickets fixing discovered common-mode flaws.

### 17.4. Evaluation Criteria

Passing submissions prove the learner **does not confuse "multiple channels" with "multiple failure domains"**, clarifies who detects and activates fallback, routes a test alert to **an eligible real responder accepting the task**, protects contact privacy, and captures evidence plus post-outage reconciliation—without needing personal phone numbers or live production impact.

## 18. Pre-Readiness Checklist for Emergency Call Paths

### Architecture and Coverage

- [ ] Mapped detection → routing → schedule → provider → device → ACK → responder.
- [ ] Identified shared failure domains: provider, network, DNS, SSO, schedule, devices, humans, and bridge.
- [ ] Primary/backup/final tier staffed with qualified, authorized people during committed hours.
- [ ] Independent detection exists to spot **primary-path failure** and trigger fallback.
- [ ] Fallback covers **committed failure scenarios** with documented limits.

### Call Tree and Security

- [ ] Call tree defines activator, call order, confirmation deadlines, and next step on no-ACK.
- [ ] Approved emergency access to roster exists and passed testing with primary SSO simulated down.
- [ ] Directory has owner, version, refresh schedule, and offboarding process.
- [ ] Zero personal phone numbers, OTPs, tokens, or passwords in unapproved channels.
- [ ] Manual ACK records identity, timestamp, read-back, and temp log venue.
- [ ] Alternate incident bridge and clear IC/comms roles exist for major outages.

### Drills and Evidence

- [ ] Tested schedule/route config and controlled end-to-end TEST-labeled events.
- [ ] Drilled no-ACK, simulated provider outage, broken SSO, broken roster, empty schedule, and late ACK.
- [ ] Avoided disrupting live response paths or paging unbriefed people without permission.
- [ ] Results separate sent/delivered/human ACK; graded PASS/FAIL/BLOCKED objectively.
- [ ] Logs preserve ID, policy/roster versions, timestamps, and accountable owners.
- [ ] Failed tests have tickets, fix owners, and retest plans.

### Recovery and Improvement

- [ ] Failback criteria from fallback to primary path and verification test defined.
- [ ] Reconciliation workflow exists for ACKs/timelines, dedup/replays, owners, and open tasks.
- [ ] Track unowned critical duration, fallback latency, contact freshness, and failure-mode pass rates.
- [ ] Updated runbooks, schedules, routing, directories, and exercises from findings.
- [ ] All post-incident analysis targets systemic causes and **blameless postmortems**.

## Summary

A trustworthy emergency call path is judged not by channel count or vendor promises, but by **its ability to reach the right real person, secure confirmed accountability, and start response even when a core dependency fails**.

To achieve that, on-call teams must **map and verify dependencies, maintain primary/backup and call trees, design fallbacks outside key shared failure domains, define who activates fallback, drill end-to-end safely, record ACKs/timelines honestly, and test failback**. This evidence strengthens Incident Command, escalations, crisis communications, and runbook/postmortem improvements—cutting the risk of a major incident sitting unowned because nobody received the call.
