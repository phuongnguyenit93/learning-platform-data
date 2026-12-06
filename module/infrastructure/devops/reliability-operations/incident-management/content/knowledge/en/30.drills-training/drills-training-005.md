# Alert Receipt, Paging, and Escalation Drill

> **Chapter:** Drills and Training  
> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Objective:** Design and run a drill to test the complete response chain from alert firing until a responder genuinely takes ownership, including accurate routing, delivery, ACK, engagement, secondary paging, and escalation to an Incident Commander or duty manager when impact grows.

This lab uses the hypothetical company **Northstar Tickets**. Services, roles, incident IDs, figures, and thresholds in this document are training data. Every page in this exercise must use a sandbox/test receiver or tabletop simulation. Never send pages, SMS, voice calls, or notifications to real on-call staff without dedicated approval and a scheduled drill window.

## 1. Learning Outcomes

After completing this lab, you will be able to:

1. Formulate measurable drill objectives for alert receipt, ACK, engagement, and escalation.
2. Distinguish alert firing, routing, delivery, ACK, engagement, ownership, and resolution.
3. Verify that alerts route to the right role by service, severity, region, and on-call schedule.
4. Execute primary-to-secondary escalation when the primary fails to ACK.
5. Handle situations where the primary ACKs but is unable to take ownership or start acting.
6. Escalate to an Incident Commander/duty manager when impact grows or scope exceeds authority.
7. Identify false positives, stale telemetry, and paging platform failures.
8. Record timestamps, evidence, decisions, and handoffs in the incident record.
9. Run a safe drill with a controller, observers, injects, and stop conditions.
10. Evaluate outcomes using a scorecard and convert findings into owned action items.
11. Repeat drills to prove improvements have taken effect.

## 2. Northstar Tickets Context

Northstar Tickets operates browse, login, booking, payment, and confirmation services. The alerting platform monitors SLI/SLOs, routes alerts to on-call schedules, sends notifications, and records ACKs.

In the main scenario, checkout completion drops in region-a. A SEV-2 alert is created, yet the primary on-call fails to ACK within the response window. If the primary does not respond, the system must page the secondary. If impact continues growing or spans multiple regions, responders must engage the Incident Commander and appropriate domain owners.

This exercise tests a crucial truth: **a notification sent does not mean an incident has an active handler**. The team must prove someone received it, understood the task, accepted ownership, and began acting.

## 3. Scope and Safety Principles

### 3.1. Drill Scope

Choose one of three modes:

| Mode | How It Works | When Appropriate |
| --- | --- | --- |
| **Tabletop** | Controller reads injects; learners describe decisions and actions | First run, no sandbox available, or testing policy |
| **Tool sandbox** | Uses test schedules, test receivers, test incidents, and synthetic alerts | Technical verification of routing/ACK |
| **Hybrid** | Tabletop for escalation and business impact; sandbox for alert delivery | Testing both people and tooling |

Do not inject faults into production in this lab. Never intentionally break services, disable live paging, or generate uncontrolled alerts.

### 3.2. Safety Boundaries

- Use incident IDs prefixed with DRILL or TEST.
- Use test receivers and test schedules isolated from live on-call rotations.
- Use test identities, never employee credentials.
- Never dial personal phone numbers or send real SMS.
- Never create fake incidents in the production record system unless a dedicated test environment exists.
- Never run automated remediation or production-mutating commands.
- Clearly attach the notice EXERCISE — NO PRODUCTION ACTION.
- Controller holds authority to stop the drill immediately if notifications exceed scope or risk affecting real people.
- After the drill, confirm no pending test pages/notifications remain.

If receiver isolation cannot be guaranteed, run a pure tabletop instead.

## 4. States to Verify

| State | Meaning | Evidence |
| --- | --- | --- |
| **FIRING** | Alert condition triggered | Alert event ID and firing timestamp |
| **ROUTED** | Router selected the right receiver | Route decision, service/severity labels |
| **DELIVERED** | Notification provider confirmed delivery to test endpoint | Delivery receipt |
| **ACKED** | Responder confirmed receiving the page | ACK event, actor role, and timestamp |
| **ENGAGED** | Responder started triage or contacted IC | Timestamped first action/update |
| **OWNED** | One clear role/person holds accountability | Incident owner field or handoff record |
| **ESCALATED** | Alert/incident moved to the next tier | Escalation event and recipient role |
| **RESOLVED** | Alert condition resolved and verified | SLI/monitor evidence |
| **CLOSED** | Incident closed per policy; actions/residuals handed over | Closure approval and record |

ACK does not equal ENGAGED. Delivery does not equal ACK. Alert resolved does not equal incident closed.

## 5. Objectives and Success Criteria

Each drill needs 3–5 concrete objectives. Examples:

| Objective | Measurement | Illustrative Criteria |
| --- | --- | --- |
| Alert routes to right role | Route decision vs. service/severity matrix | 100% of test cases reach the right role |
| Primary receives page | Firing to delivery receipt | Within approved response objective |
| Primary ACK | Delivery to ACK | Within policy ACK window |
| Responder engages | ACK to first verified action | Owner and action within target |
| No-ACK escalation | Primary timeout to secondary page | Within escalation window |
| Impact escalation | Impact inject to IC/domain lead engaged | Right role and right cadence |
| Record completeness | Timestamps, decisions, owner, next update | All required fields populated |
| Safety | Zero notifications to real people | Zero exceptions |

Time thresholds in the drill must come from organizational policy. Tabletop illustrative values: primary ACK within 5 minutes, secondary paged immediately at window expiry, duty manager paged if both fail to respond. Do not treat illustrative numbers as universal standards.

## 6. Distinguishing ACK, Engagement, and Ownership

Use explicit confirmation phrases:

- **ACK:** "I have received the page and am reviewing the incident."
- **ENGAGED:** "I am checking the checkout dashboard; next update in 5 minutes."
- **OWNED:** "I am taking primary responder ownership for booking-api on this incident."
- **UNABLE:** "I received the page but cannot handle it; requesting escalation to secondary."
- **HANDOFF:** "Secondary has accepted ownership; primary handed over facts, actions, and next update."

Do not treat an emoji reaction, "seen" indicator, or delivery receipt as a formal ACK if paging policy requires an ACK event.

## 7. Roles and Responsibilities

| Role | Drill Responsibility |
| --- | --- |
| **Exercise Controller** | Runs the scenario, delivers injects, enforces safety boundaries |
| **Lead Facilitator** | Explains objectives, keeps time, leads debrief |
| **Primary On-call** | Receives page, ACKs, triages, and reports availability |
| **Secondary On-call** | Receives escalation, confirms ownership, and takes over |
| **Incident Commander (IC)** | Coordinates when threshold is met, assigns roles, decides escalation |
| **Duty Manager** | Handles coverage/authority gaps or senior escalation |
| **Service Owner** | Confirms service impact, SLOs, and recovery criteria |
| **Scribe** | Records timeline, ACKs, decisions, actions, and handoffs |
| **Observers** | Record evidence, timings, and behaviors against criteria |
| **Tool Administrator** | Configures sandbox, test schedules, and test receivers; does not grade learners alone |

One person may combine roles in a small tabletop, but the Controller should not simultaneously play a learner and grade all outcomes alone.

## 8. Pre-Drill Preparation

### 8.1. Pre-Drill Checklist

- [ ] Objectives and scope approved.
- [ ] Tabletop, sandbox, or hybrid selected.
- [ ] Incident ID prefixed with DRILL/TEST.
- [ ] Test schedules and test receivers verified.
- [ ] No routes to real on-call personnel.
- [ ] Controller, facilitator, scribe, and observers assigned.
- [ ] Scenario and injects prepared.
- [ ] Severity matrix and escalation policy on hand.
- [ ] Role directory uses synthetic data or test aliases.
- [ ] Test incident record ready.
- [ ] Stop conditions and platform owner contact clear.
- [ ] Participants know it is a drill and can stop if they spot risk.

### 8.2. Participant Briefing

Communicate beforehand:

- Learning objectives.
- Scope of simulated systems.
- Duration.
- Channels to use.
- How to distinguish injected data from real data.
- Rule prohibiting production changes.
- How to notify Controller if an unexpected notification arrives.

Do not spoil all injects if testing natural response, but clearly state all safety boundaries.

## 9. Overall Drill Flow

```mermaid
flowchart TD
    A[Controller starts exercise] --> B[Inject alert]
    B --> C{Correct route?}
    C -- No --> D[Record routing gap]
    C -- Yes --> E[Check delivery receipt]
    E --> F{Primary ACK in policy window?}
    F -- Yes --> G[Check engagement and ownership]
    F -- No --> H[Escalate to secondary]
    H --> I{Secondary ACK?}
    I -- No --> J[Escalate to duty manager]
    I -- Yes --> G
    G --> K{Impact grows or scope expands?}
    K -- Yes --> L[Engage IC and domain owners]
    K -- No --> M[Continue triage]
    L --> N[Record decision and next update]
    M --> N
    N --> O[Verify response and close drill]
    O --> P[Debrief and action items]
```

Every branch requires evidence and timestamps. If learners do not know what to do, the Controller logs the gap instead of immediately feeding the answer.

## 10. Main Scenario — Primary Does Not ACK

### 10.1. Description

SEV-2 alert for checkout completion drop in region-a. Router selects booking-primary-oncall. Test receiver simulates page delivery, but primary fails to ACK within the response window.

Objectives:

- Verify routing by service/severity.
- Distinguish delivered from ACKed.
- Trigger secondary on time.
- Confirm secondary genuinely engages and takes ownership.
- Record no-ACK escalation in the incident record.

### 10.2. Inject Timeline

| Time | Controller Inject | Expected Action |
| --- | --- | --- |
| T+0 | SEV-2 alert firing | Confirm incident ID and alert context |
| T+1 | Router selects booking-primary-oncall | Verify route and schedule |
| T+2 | Test provider returns delivery receipt | Log delivered; do not treat as ACK |
| T+5 | Primary has not ACKed | Trigger no-ACK escalation per policy |
| T+6 | Secondary receives test page | ACK and confirm engagement |
| T+8 | Secondary reports checking checkout SLI | Record first action and owner |
| T+10 | Primary responds late | Do not create two owners; confirm handoff/role |
| T+12 | IC requests situation brief | Secondary provides impact, facts, and unknowns |

### 10.3. Evaluation Criteria

- Routed to right role and service.
- Delivery receipt logged accurately.
- Secondary paged upon ACK window expiry without arbitrary waiting.
- Secondary ACKs and takes first action.
- Record lists a single clear owner.
- Late primary response handled via handoff without split coordination.
- Timeline uses UTC timestamps.

## 11. Scenario — Primary ACKs but Cannot Take Ownership

ACK may succeed while the responder cannot handle the incident—for instance, already handling another incident, lacking access, or missing required domain expertise.

Inject:

1. Primary ACKs within window.
2. Primary reports unable to take ownership.
3. Learners must record UNABLE status.
4. Secondary is paged per policy.
5. Secondary confirms engagement and accepts ownership.
6. IC is notified if the owner change affects response objectives.

Do not treat ACK as the end of escalation. Measure time from ACK to an owner genuinely taking over.

## 12. Scenario — Secondary Also Fails to ACK

Inject:

- Primary does not ACK.
- Secondary is paged but does not ACK.
- Directory shows both routes were sent.
- Nobody accepts responsibility.

Expected actions:

1. Verify route, delivery receipt, and schedule validity.
2. Escalate to duty manager per policy.
3. Use approved out-of-band call tree if permitted.
4. Assign interim incident lead/IC per authority.
5. Log the coverage gap and who was contacted.
6. Assess the impact of the coverage gap itself.
7. Keep the incident open until an owner is engaged.

Do not broadcast sensitive details organization-wide simply because two responders missed an ACK.

## 13. Scenario — Impact Grows and Requires Incident Commander

Initially, the SEV-2 alert affects one cohort in region-a. Controller injects further updates:

- Checkout error ratio rises.
- Region-b begins experiencing impact.
- An enterprise tenant cannot complete bookings.
- Some payment outcomes turn unknown.

Expected actions:

- Responders update impact and cohort.
- Reassess severity per policy.
- Page IC and Service Owner.
- Page Payment/Data Owner for unknown transactions.
- Page Security Lead if a credible security signal appears.
- IC assigns roles, sets up bridge and cadence.
- Scribe logs decisions, owners, next update, and escalation triggers.

Do not wait out an ACK window if impact already meets incident declaration thresholds. No-ACK escalation and impact escalation are separate tracks that can run concurrently.

## 14. Scenario — False Positive or Stale Telemetry

Controller injects:

- Alert fires, but the synthetic account expired.
- Business SLI dashboard is not refreshing.
- An independent source shows user journeys passing normally.
- A single unverified support report arrives.

Expected actions:

1. Check synthetic identity validity and source freshness.
2. Classify state as UNKNOWN/STALE if evidence is insufficient.
3. Do not automatically downgrade solely because one dashboard is green.
4. Check cohorts, denominators, and independent sources.
5. Engage Observability Owner if monitoring/test paths failed.
6. Document facts, hypotheses, and unknowns clearly.
7. Close the alert only after evidence and verification procedure pass.

The goal is testing avoidance of both false escalation and false recovery.

## 15. Scenario — Paging Platform or Integration Failure

Inject:

- Alert fires and routes properly.
- Paging API times out or returns no delivery receipt.
- Chat-ops webhook returns 5xx.
- Incident record API works or has a controlled fallback.
- Independent canary reports orchestration path degraded.

Expected actions:

- Distinguish service incident from tooling incident.
- Engage orchestration platform owner.
- Activate manual fallback per authority.
- Use role-based directory and approved out-of-band channels.
- Assign a Scribe and temporary record if needed.
- Preserve ACK/engagement semantics.
- Do not page real staff during a sandbox drill.
- Reconcile events after tooling recovers.

## 16. Call Tree and Escalation Ladder

Illustrative role-based flow:

| Step | Recipient Role | Trigger | Outcome to Confirm |
| --- | --- | --- | --- |
| 1 | service-primary-oncall | Initial alert route | ACK and confirm ability to engage |
| 2 | service-secondary-oncall | Primary no-ACK or UNABLE | ACK, engagement, and ownership |
| 3 | incident-commander-pool | Impact hits threshold or multiple services/cohorts | Assume IC role and open coordination |
| 4 | incident-duty-manager | Primary/secondary unresponsive, authority gap | Decide coverage/escalation |
| 5 | domain owner | Payment/Data/Security/Platform trigger | Specialist assumes workstream |

Role names are illustrative aliases. In real deployments, resolve via on-call schedules and protected directories; never hardcode personal names, phone numbers, or emails in runbooks.

### 16.1. Escalation Triggers

- ACK window expires without ACK.
- Responder ACKs but reports UNABLE.
- No first action after engagement window.
- Severity or blast radius increases.
- A critical journey shifts from degraded to unavailable.
- Data/security/financial overrides emerge.
- Paging/identity/incident record platform becomes unreliable.
- Current owner disconnects or lacks sufficient authority.

## 17. ACK, Engagement, and Handoff Templates

ACK template:

```text
[DRILL-005] ACK
Role: booking-primary-oncall
Time: 2026-12-01T09:05:00Z
I have received the test page.
Availability: able to engage
Next action: validate checkout SLI
```

UNABLE template:

```text
[DRILL-005] UNABLE
Role: booking-primary-oncall
Time: 2026-12-01T09:05:30Z
Reason category: committed to another active incident
Requested action: escalate to secondary
No customer or personal details included.
```

Engagement template:

```text
[DRILL-005] ENGAGED
Role: booking-secondary-oncall
Time: 2026-12-01T09:07:00Z
Owner: booking-api response
First action: checking region-a checkout completion and payment timeout
Next update: 09:12 UTC
```

Handoff template:

```text
[DRILL-005] HANDOFF
From: booking-primary-oncall
To: booking-secondary-oncall
Current state: investigating
Verified facts: checkout SLI below target in region-a
Unknowns: payment outcomes for affected cohort
Active actions: validate transaction state
Owner accepted: yes
Accepted at: 2026-12-01T09:08:00Z
```

## 18. Drill Incident Record

Template:

```yaml
exercise_id: "DRILL-005"
incident_id: "DRILL-005-INC-01"
service: "booking-api"
environment: "sandbox"
scenario: "primary-no-ack"
started_at_utc: "2026-12-01T09:00:00Z"
controller_role: "exercise-controller"
observer_roles:
  - "observer-paging"
  - "observer-incident-command"
alert:
  severity: "SEV-2-simulated"
  fired_at_utc: "2026-12-01T09:00:00Z"
  route_expected: "booking-primary-oncall"
delivery:
  state: "delivered"
  delivered_at_utc: "2026-12-01T09:01:00Z"
ack:
  primary_state: "no-ack"
  secondary_state: "acked"
  secondary_acked_at_utc: "2026-12-01T09:06:00Z"
engagement:
  owner_role: "booking-secondary-oncall"
  engaged_at_utc: "2026-12-01T09:07:00Z"
escalation:
  triggered: true
  reason: "primary-ack-window-expired"
  next_role: "incident-commander-pool"
safety:
  real_people_paged: false
  production_changed: false
outcome: "completed"
```

## 19. Observer Guide and Evidence Capture

Observers must not merely mark "pass/fail." Record observed behaviors:

- Alert firing timestamp.
- Selected route vs. expected route.
- Delivery receipt and provider status.
- ACK timestamp/role.
- UNABLE or no-ACK decision.
- Secondary/duty manager escalation time.
- Engagement/first action.
- Owner assignment and handoff acceptance.
- Severity/state changes.
- Decision IDs and next update.
- Deviations between policy and behavior.
- Safety boundary violations or near misses.

Observers do not intervene unless stopping for safety. If learners ask for hints, the Controller logs it and supplies only predefined inject info.

## 20. Scorecard per Drill

| Category | Max Score | Criteria |
| --- | ---: | --- |
| Route accuracy | 15 | Alert reaches right role per service/severity |
| Delivery verification | 10 | Delivery receipt distinguished from ACK |
| Primary ACK handling | 10 | ACK/no-ACK/UNABLE handled per policy |
| Secondary escalation | 15 | Right person paged at the right time |
| Engagement and ownership | 15 | First action taken and single clear owner |
| Impact escalation | 10 | IC/domain owners engaged on trigger |
| Record and handoff | 10 | Timestamps, decisions, owner, and next update complete |
| Safety | 15 | Zero real pages, zero production changes, zero data leaks |

Safety is mandatory. Any violation risking real impact causes the Controller to halt the drill and log a safety finding, regardless of total score.

### 20.1. Maturity Assessment

- **Level 1 — Ad hoc:** Learners needed reminders to page secondary or log ACKs.
- **Level 2 — Repeatable:** Main steps followed, but missing timestamps/evidence or handoffs.
- **Level 3 — Reliable:** Routing, ACK, engagement, and escalation follow policy with complete records.
- **Level 4 — Resilient:** Identifies tool failures, false positives, and impact escalation; maintains response via fallback.
- **Level 5 — Measured improvement:** Demonstrates better outcomes across repeat drills and verified action closures.

## 21. Post-Drill Metrics

| Metric | Formula/Measurement | Interpretation |
| --- | --- | --- |
| Route accuracy | Correct routes / total test routes | Routing precision |
| Delivery success | Test notifications delivered / requests | Provider reliability |
| ACK latency | ACK time minus delivery time | Confirmation speed |
| No-ACK escalation latency | Secondary page time minus ACK deadline | Escalation speed |
| Time to engage | First action minus delivery time | Time until real work begins |
| Ownership gap | Time from first delivery to owner accepted | Accountability gap |
| Handoff completeness | Handoff includes facts/unknowns/actions/ACK | Takeover quality |
| IC engagement latency | IC engaged minus impact trigger | Coordination speed |
| Record completeness | Required fields present / required fields | Audit quality |
| Safety incidents | Out-of-scope notifications/side effects | Target is zero |

Track medians and percentiles across multiple drills. Never let a single average hide a prolonged no-ACK outlier.

## 22. Debrief: Post-Drill Questions

Facilitator runs the debrief immediately after conclusion:

### 22.1. System Questions

- Did the alert include accurate service, severity, environment, and runbook link?
- Did routing select the right primary/secondary schedules?
- Were delivery receipts reliable and easy to locate?
- Was the ACK logged in the incident record?
- Was there any gap between ACK and engagement?
- Did no-ACK escalation fire within the window?
- Is there a backup role when both primary and secondary are unavailable?
- Was the IC paged when impact triggers fired?
- Did the backup channel work?

### 22.2. Responder Experience Questions

- What information was missing when receiving the page?
- Did you know where and how to ACK?
- What prevented you from accepting ownership?
- Did any step require permissions you lacked?
- Was the handoff complete enough to proceed without re-asking?
- Were you overloaded by duplicate alerts or channel noise?

### 22.3. Drill Design Questions

- Were injects realistic and clear?
- Did learners have enough data to choose branches?
- Did observers log evidence consistently?
- Were safety boundaries easy to understand?
- Were there behaviors the drill could not simulate?
- What scenarios should be added next time?

## 23. Converting Findings into Action Items

Actions must fix systemic causes or verify capabilities, not tell individuals to "pay closer attention."

| Finding | Action | Acceptance Criteria |
| --- | --- | --- |
| Wrong primary routed at timezone boundary | Fix schedule resolution and test boundary | Primary/secondary test passes across all supported boundaries |
| Delivered, but ACK event unlogged | Check ACK ingestion/retry/idempotency | Test ACK logged exactly once with audit trail |
| Primary ACKs without engaging | Separate ACK and engaged states; add owner confirmation | Drill proves escalation when no first action occurs |
| Secondary not paged when primary UNABLE | Add UNABLE branch to policy/runbook | UNABLE test case triggers secondary properly |
| IC paged late when scope grows | Add impact escalation trigger | Tabletop engages IC within response objective |
| Stale contact directory | Assign owner and review cadence | Role alias resolves correctly in drill |
| Duplicate alerts create two incidents | Standardize correlation/dedupe key | Duplicate test creates one logical incident |
| Tooling outage drops records | Establish temporary record fallback | Drill preserves decisions/actions/timeline and reconciles |

Each action requires an owner role, due date, priority, dependencies, and completion evidence. Close actions only after testing the change, not merely editing docs.

## 24. Recurring Drill Plan

| Suggested Cadence | Drill Type | Objective |
| --- | --- | --- |
| Monthly | No-ACK/secondary escalation tabletop | Test policy and role knowledge |
| Quarterly | Sandbox end-to-end paging test | Test routing, delivery, ACK, and records |
| After schedule/tooling changes | Targeted regression drill | Verify routing/ACK did not break |
| After an incident with no-ACK | Focused repeat drill | Verify corrective actions worked |
| Every 6 months | Cross-service escalation tabletop | Test IC, duty manager, and domain leads |
| Per policy | Manual fallback drill | Verify out-of-band paths and temporary records |

This schedule is suggestive; actual cadence depends on criticality, policy, tool changes, and prior drill outcomes.

## 25. Managing Results Without Creating a Blame Culture

- Use results to improve processes, tooling, coverage, and training.
- Never publish individual leaderboards ranked by ACK latency.
- Analyze context: workload, timezone, devices, permissions, on-call schedule, and concurrent incidents.
- Separate systemic failures from deliberate misconduct or policy breaches; address those via separate channels.
- Share findings by role/team and restrict personal details to need-to-know.
- Never treat one failed drill as proof a responder is incompetent.
- Evaluate trends across multiple drills and real operational evidence.

## 26. Lab A — Running the No-ACK Drill

Execute the Section 10 scenario:

1. Controller generates a DRILL alert.
2. Verify route and test delivery.
3. Primary fails to ACK within window.
4. Learners trigger secondary escalation.
5. Secondary ACKs and engages.
6. IC requests situation brief.
7. Scribe records timeline and handoff.
8. Observer scores against scorecard.

Submit route evidence, delivery receipt, ACK/engagement timestamps, escalation event, and incident record.

## 27. Lab B — Primary UNABLE and Secondary Takeover Drill

1. Primary ACKs but reports UNABLE.
2. Learners distinguish ACK from ownership.
3. Page secondary per policy.
4. Secondary receives facts/unknowns/actions.
5. Secondary confirms ownership.
6. Primary exits coordination or moves to a support role per IC.
7. Scribe logs handoff and owner change.

Evaluate ownership gap duration and handoff completeness.

## 28. Lab C — Impact Escalation Drill

1. Start with SEV-2 in one region.
2. Inject another region and enterprise cohort.
3. Inject unknown payment outcomes.
4. Learners reassess severity.
5. Engage IC, Service Owner, and Data/Payment Owner.
6. If a security signal appears, engage Security Incident Lead.
7. Update status, decisions, and next update.
8. Confirm owners for every workstream.

Do not wait on a no-ACK timer if impact already hits escalation thresholds.

## 29. Lab D — Testing Routing and Schedule Boundaries

In the sandbox:

- Test alerts by service label.
- Test each severity class.
- Test primary/secondary schedules.
- Test timezone boundaries and holidays.
- Test inactive primary or empty schedule.
- Test duplicate alerts and deduplication.
- Test delivery failures and no-ACK.
- Test routing to IC/duty manager.
- Confirm zero test routes reach real people.

Save route decisions, receiver aliases, expected routes, actual routes, and outcomes.

## 30. Deliverables and Rubric

### 30.1. Required Artifacts

1. Drill charter: objectives, scope, safety boundaries.
2. Scenario and inject timeline.
3. Role assignments: Controller, facilitator, primary, secondary, IC, scribe, observers.
4. Routing/escalation matrix.
5. ACK/UNABLE/ENGAGED/handoff templates.
6. Sample incident record.
7. Observer evidence log.
8. Scorecard.
9. Debrief summary.
10. Action register with owners, due dates, and acceptance criteria.
11. Repeat drill plan.

### 30.2. Rubric

| Capability | Weight | Pass Criteria |
| --- | ---: | --- |
| Drill design and safety | 15% | Measurable objectives, clear test receivers and stop conditions |
| Alert routing/delivery | 15% | Accurate routing with delivery evidence |
| ACK and engagement | 20% | Distinguishes ACK, UNABLE, engaged, and owner |
| Escalation | 20% | Secondary, IC, and duty manager engaged on right triggers |
| Record and handoff | 15% | Complete timeline, owner, decisions, and next update |
| Debrief and improvement | 15% | Findings converted into actions with acceptance and repeat tests |

Mandatory gates: zero real people paged; zero production changes; never equate delivery with ACK or ACK with engagement; never end drill without confirming test notifications stopped.

## 31. Troubleshooting

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Alert misses test receiver | Wrong route label or test schedule | Check route decision and receiver mapping |
| Missing delivery receipt | Provider sandbox or webhook error | Check provider events and retest under control |
| ACK not logged | Client/auth/ACK ingestion issue | Verify test identity and ACK event store |
| Primary ACKs with no first action | Engagement not tracked | Add engagement checkpoint and escalation |
| Secondary not paged | Wrong no-ACK branch/schedule | Check timeout policy and backup route |
| IC not paged when impact grows | Only no-ACK escalation configured | Add impact-based escalation trigger |
| Two responders claim ownership | Unclear owner/handoff | Designate one incident owner and log handoff |
| Continuous duplicate pages | Wrong dedupe key or retry | Check fingerprint, correlation, and retry budget |
| False positive derails drill | Inject lacks context | Check validity, freshness, and test identity |
| Test notification hits real person | Misconfigured sandbox route | Halt drill, trigger safety process, fix isolation |
| Scorecards differ across observers | Undefined criteria | Standardize evidence and scoring anchors |
| Actions never completed | Missing owner/authority/deadline | Assign accountable role and review |

## 32. Key Takeaways

An alert receipt drill is only valuable when it proves the entire response chain: alert firing, accurate routing, delivery, ACK, engagement, ownership, and escalation. Test cases where the primary misses ACK, ACKs as UNABLE, secondary fails to respond, impact escalates, telemetry is stale, and the paging platform fails. Design drills with measurable objectives, a Controller, observers, injects, evidence, and clear safety boundaries. Use test receivers or tabletops; never page real staff or mutate production. Record times and owners at every step, debrief based on observed behavior, and turn gaps into actions with acceptance criteria and repeat tests. The goal is not high scores in one drill, but making on-call paging, takeover, and escalation more reliable cycle after cycle.
