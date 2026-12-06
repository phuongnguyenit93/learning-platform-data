# Incident Recurs Immediately After Closure

An incident was just marked Resolved. The Incident Commander announces closing the bridge, responders hand off their shifts, and Support prepares to send the final update. Minutes later, the same type of alert fires again. Checkout success drops, queue oldest age rises, and customers continue reporting pending transactions. Some say this is a new incident because the old ticket is closed; others want to reopen the old incident to preserve history. The service owner suspects the prior mitigation only had temporary effect. Leadership asks why the team declared recovery too early.

This is a difficult coordination scenario because the organization must handle two things concurrently: **restoring the degraded service again and accurately defining the relationship between the recurrence and the prior incident**. If the team only debates which ticket to open, response slows down. If every incident with the same symptom gets lumped into one record, timelines and ownership get muddled. If the old incident is closed and a new unlinked record is created, the organization can lose visibility into recurrence and repeat the investigation.

There is no single rule fitting every system for deciding whether to reopen or create a new incident. The decision must rest on impact continuity, failure mechanism, service scope, sustained recovery duration, incident record policy, and the ability to preserve audit history. Either way, **response must activate immediately based on current impact; record classification can be finalized once containment has begun**.

This lesson belongs to the **Coordination Scenarios** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capability from detection, impact classification, and Incident Command organization through investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills.

**After this lesson, you will be able to:**

- Recognize recurrence and activate response without delaying over ticket debates.
- Distinguish reopened incident, new incident, and linked recurrence.
- Preserve timelines, closure events, impact intervals, and metric semantics.
- Re-establish Incident Command, severity, and roles when an incident recurs.
- Coordinate service, SRE, data, security, support, vendor, and leadership.
- Inspect why prior recovery/closure criteria fell short.
- Communicate transparently about recurrence, uncertainty, and residual impact.
- Run a tabletop with injects, decision points, and debriefs.

## 1. Why Is Recurrence Immediately After Closure Especially Hard?

When an incident recurs, organizations often face multiple pressures at once:

- **Operational:** user impact has returned and needs containment.
- **Coordination:** prior responders may have left the bridge, shifts may have rotated, or owners are occupied elsewhere.
- **Information:** the prior incident record may contain hypotheses, workarounds, and residual risks not yet fully understood.
- **Governance:** Resolved/Closed status has already been communicated to leadership or customers.
- **Trust:** recipients may suspect the team declared recovery prematurely.
- **Metrics:** reopening can affect MTTR, incident counts, and recurrence rates.

### 1.1. Do Not Let Record Classification Block Response

If current impact meets severity thresholds, trigger response per policy immediately. Meanwhile:

1. Page on-call/service owners.
2. Verify current signals and scope.
3. Preserve new evidence.
4. Assign an IC or confirm the prior IC continues.
5. Provisionally mark it recurrence suspected without needing to finalize record strategy yet.

### 1.2. Recurrence Is a Signal About Recovery Confidence

An incident returning shortly after closure may indicate:

- Observation window was too short.
- Recovery criteria did not cover the affected cohort.
- Mitigation only masked symptoms.
- Backlog/data state had not recovered.
- Dependency was unstable.
- Alert/synthetic coverage was lacking.
- Closure decision lacked owner confirmation.

These are hypotheses to test, not automatic proof that the person who closed the incident made a mistake.

### 1.3. Two Questions Must Be Handled in Parallel

- **Response question:** What do we do to protect users and restore the service right now?
- **Record question:** Is this recurrence continuous with the old incident, or a new related incident?

Never let the second question delay the first.

## 2. Distinguishing Reopen, New Incident, and Linked Recurrence

Three common approaches:

| Classification | When Appropriate | Record/History |
|---|---|---|
| **Reopen existing incident** | Impact never truly ended or recovery was only a brief green gap/flapping per policy; same ongoing incident response. | Keep one canonical incident, log reopened event and impact intervals. |
| **Create new incident** | Service achieved sustained recovery per criteria; afterward a new event/impact emerges needing independent response. | Create new incident ID and link to prior incident if related. |
| **New linked recurrence** | New operational incident record, yet same failure mechanism, mitigation gap, deployment, or dependency. | Two separate records, linked via recurrence/cause/related change. |

### 2.1. Signs Leaning Toward Reopen

- Impact never genuinely stopped; metrics only returned within threshold briefly.
- Service did not complete the defined observation window.
- Same symptom and same impact interval split by alert flapping.
- Incident response had not been handed off/ended per policy.
- Closure record was created due to status error or administrative action.

### 2.2. Signs Leaning Toward New Incident

- Service met recovery criteria and held through the full observation window.
- A new trigger occurred after confirmed recovery.
- Scope or failure mechanism differs significantly.
- Independent Incident Command/response is needed.
- Prior incident already handed off residual actions per policy.

### 2.3. Signs Requiring a Recurrence Link

- Same code/config change or mitigation.
- Same dependency/failure mode.
- Same customer journey/cohort.
- Prior corrective action had not yet been verified effective.
- New incident exposes a systemic condition first surfaced in the prior incident.

### 2.4. Do Not Use Fixed Time Windows as Universal Law

Some organizations set a 30-minute, 1-hour, or 24-hour reopen window. That is a policy choice, not a physical law. Windows should reflect:

- SLO/recovery observation windows.
- Retry/backoff horizons.
- Cache TTLs and propagation.
- Queue drain/batch/settlement cycles.
- Traffic seasonality.
- Service-specific failure dynamics.

If a recurrence appears outside the window, it can still be linked to the prior incident when evidence shows a relationship.

## 3. Deciding Classification Using Evidence

Do not classify solely based on a closed ticket or identical alert names.

### 3.1. Evidence to Compare

- Affected services/user journeys and cohorts.
- Impact onset, recovery time, and stable duration.
- SLIs/SLI coverage, synthetics, and telemetry freshness.
- Error signatures, trace patterns, and dependency states.
- Deployment/config/feature flag changes.
- Applied mitigations and expiry/rollback state.
- Backlog, pending/unknown operations, and data reconciliation.
- Confirmed or hypothesized root causes/contributing mechanisms.

### 3.2. Decision Table

| Impact Continuity | Mechanism Relation | Suggested Handling |
|---|---|---|
| No sustained recovery | Same/unknown | Reopen or continue incident per policy; respond immediately. |
| Sustained recovery unverified | Same symptom | Provisionally treat as recurrence suspected; IC decides reopen/linked after checking. |
| Sustained recovery achieved | Same mechanism | New incident linked as recurrence. |
| Sustained recovery achieved | Independent mechanism | New incident; link only if governance needs the relationship. |
| Insufficient evidence | Unknown | Pick provisional record per policy, preserve uncertainty, and keep investigating. |

### 3.3. Classification Can Be Updated

Initial classification may be recurrence suspected. Once evidence suffices:

- Reopen existing.
- New linked recurrence.
- New unrelated incident.

Record who changed it, when, and based on what evidence. Do not silently edit records.

## 4. Preserving History When Reopening or Creating a New Incident

Incident records are audit history and learning artifacts. Never delete closure events or rewrite timelines to make metrics look cleaner.

### 4.1. When Reopening

Preserve:

- Original impact start.
- Original contained/mitigated/restore events.
- Original resolved/closed event.
- Reopened timestamp and reason.
- New impact interval.
- Severity history.
- Decision/owner history.

Depending on tooling, transition incident state back to Active while keeping prior resolved/closed events in event history.

### 4.2. When Creating a New Incident

Record:

- New incident ID.
- Previous incident ID.
- Relationship type: recurrence, same change, same dependency, suspected common cause.
- Evidence links.
- New impact start/scope.
- Current severity/IC.

### 4.3. Do Not Merge Two Impact Intervals If Real Recovery Occurred

If a service recovered for 2 hours and then failed again, total downtime may be the sum of the two intervals. First impact to final recovery is a different elapsed span. Both metrics can be useful, yet they are not identical.

### 4.4. Keep Prior Records Traceable

Do not delete old incidents, duplicate tickets, or decision logs. Merge/alias onto a canonical ID if tooling supports it while keeping historical mappings.

## 5. Reactivating Incident Command

When a recurrence causes significant user impact, response needs a clear command structure even if the previous incident just closed.

### 5.1. Who Acts as IC?

- If the prior IC is still on shift with context and capacity, they may continue or resume the role.
- If shifts rotated, appoint the new IC and perform a brief handoff.
- If the prior IC is unavailable, do not wait for them to return before declaring.
- The Incident Commander must be announced clearly in the incident channel/record.

### 5.2. Re-Establishing Roles

| Role | Duties on Recurrence |
|---|---|
| **IC** | Declare/reassess severity, set priorities, coordinate response, decide record linkage per policy. |
| **Technical lead** | Compare current evidence with prior incident; propose investigation/mitigation. |
| **Scribe** | Log recurrence timestamp, decisions, impact intervals, and changes since prior incident. |
| **Communications lead** | Update recurrence status for internal/support/leadership audiences. |
| **Service owner** | Confirm service recovery criteria, residual risks, and rollback/mitigation choices. |
| **Data/security liaison** | Inspect residual data/security exposure if relevant. |
| **Previous incident owner** | Provide context/handoff; not automatically the new IC. |

### 5.3. Do Not Assume All Prior Responders Are Still Available

Page the right people per the current on-call schedule. Prior responders can offer context asynchronously if off-shift. Avoid indiscriminately paging the whole prior team and creating overload.

## 6. Severity and Response Priority on Recurrence

Severity must reflect current and potential impact per policy, not mechanically copy the old severity.

### 6.1. Reassess Severity

Check:

- User/customer counts and critical journeys.
- Region/tenant scope.
- Error/latency/availability.
- Data correctness and financial/security impact.
- Duration and spread rate.
- Mitigation effectiveness.

### 6.2. Recurrence Can Be More Severe Than Before

A mitigation may have expired or triggered a new failure mode. Recurrence may:

- Spread to more regions.
- Accumulate backlog from the prior event.
- Undermine confidence in fallbacks.
- Create duplicate/missing data effects.
- Reveal a continuously recurring failure mode.

### 6.3. Do Not Keep Severity Low to Defend a Closure Decision

Severity is a current operational decision. If impact hits SEV-1, upgrade per policy even if the prior incident closed at SEV-2.

## 7. Rebuilding Situational Awareness from the Prior Incident

The incoming team should not read hundreds of messages before acting. They need a concise recurrence brief.

### 7.1. Recurrence Brief

Include:

- Previous incident ID/state.
- Closure time and recovery criteria used.
- Last known service state.
- Still-active mitigations/configs.
- Open risks/residual work.
- Known root causes/contributing factors.
- Unconfirmed hypotheses.
- Current impact/scope.
- New evidence differing from before.
- Next decision/owner.

### 7.2. Current State Matters More Than Long History

Start with current facts and current impact. Then link to the prior timeline, postmortem, and action records. Do not let responders spend time reading full history while impact grows.

### 7.3. Handoff from the Old Incident

If the prior incident left residual actions:

- Completed actions and evidence.
- Incomplete/blocked actions.
- Temporary mitigations and expiries.
- Accepted risks and decision owners.
- Triggers to reopen/escalate.

If this information is missing, log that as a finding after containment.

## 8. Auditing the Prior Incident's Closure Criteria

Recurrence right after closure is an opportunity to examine whether the service genuinely met recovery criteria.

### 8.1. Review the Recovery Criteria Used

- Which SLIs were used?
- How long was the observation window?
- Which cohorts/regions/clients were checked?
- Did sample sizes and telemetry freshness pass?
- Had queues/backlogs returned to threshold?
- Were pending/unknown data operations remaining?
- Was the dependency stable or had it just barely recovered?
- Did temporary mitigations have expiries?
- Who confirmed service restored and incident resolved?

### 8.2. Distinguish Recovery Signals from Closure Signals

A green dashboard can be a recovery signal. Closure additionally requires:

- Scope confirmed.
- Observation window met.
- Residual risks recorded and accepted by owners.
- Follow-ups have owners/due dates.
- Support/customer communications updated.
- IC/service owner confirmed per policy.

### 8.3. Check No-Data and Partial Coverage

If telemetry in region B is stale, you cannot use region A's dashboard to conclude the whole service is healthy. If mobile samples are insufficient, note explicitly which cohort remains unverified.

### 8.4. Check Whether Mitigations Remain Active

Temporary concurrency caps, feature flags, traffic shifts, or circuit breaker overrides can:

- Expire automatically.
- Be overwritten by another rollout.
- Apply to only one cohort.
- Be rolled back after closure.
- Accumulate capacity/data debt.

Compare expected state against actual runtime state.

### 8.5. Closure Review Must Not Become a Blame Review

Ask "which criteria failed to catch the recurrence?" instead of "who closed too early?" The goal is improving policies, telemetry, handoffs, and decision support.

## 9. Analyzing the Recurrence Failure Mechanism

Same symptoms do not prove the same root cause. Compare failure mechanisms with evidence.

### 9.1. Comparing the Two Incidents

| Dimension | Prior Incident | Current Recurrence |
|---|---|---|
| Trigger | Provider latency? | Same dependency signal? |
| Service/cohort | Region A web | Region A web + mobile? |
| Error signature | Timeout | Same error code/trace path? |
| Deployment/config | Prior version/config | Any changes after closure? |
| Mitigation | Concurrency cap | Is cap still active? |
| Backlog/data | Unknown operations | Residual unknowns from before? |
| Detection | CPU alert | Detected by SLI/synthetic? |
| Recovery | Checkout SLI green | Was there a sustained window? |

### 9.2. Common Hypotheses

- Mitigation only suppressed symptoms without removing the trigger.
- Rollback did not apply across all regions/instances.
- Feature flag or config propagation was uneven.
- Dependency recovery was only temporary.
- Queue backlog overloaded the system again as traffic returned.
- Retry/backoff policies caused oscillation.
- Cache/TTL caused errors to return after an interval.
- Data reconciliation or replay created extra load.
- Alerting tracked only resource metrics, missing user journeys.

### 9.3. Using a Hypothesis Register

| Hypothesis | Supporting Evidence | Contradicting Evidence | Next Test | Owner |
|---|---|---|---|---|
| Temporary cap was overwritten | Runtime config differs from incident note | Some pods still hold old cap | Compare config by pod/region | Service owner |
| Provider latency spiked again | Provider p95 rose at same time | No official status update yet | Compare traces and provider telemetry | Dependency owner |
| Old backlog triggered retry burst | Oldest age rose before error spike | Some new partitions have no backlog | Segment by partition/time | Queue owner |

### 9.4. Do Not Lock Onto the Old Root Cause

The prior root cause may still hold yet not explain the full recurrence. Keep prior hypotheses in confirmed/unconfirmed status based on fresh evidence; never copy conclusions blindly.

### 9.5. Check Change History

Inspect:

- Deployments/rollbacks after closure.
- Config/feature flag changes.
- Autoscaling events.
- Credential/secret rotations.
- Dependency/vendor status.
- Traffic/routing changes.
- Data replay/reconciliation jobs.

Do not assume the most recent change is the cause solely due to proximity in time.

## 10. Coordinating Response in the First 15 Minutes

The goal of the first 15 minutes is establishing command, impact, safety, and next actions. Timings are illustrative; severity/policy may require faster response.

### 10.1. Minutes 0–3: Acknowledge and Declare

- On-call acknowledges alert.
- Check current impact and scope.
- Declare/reopen per policy or log recurrence suspected.
- Assign IC and scribe.
- Open incident channel/bridge if needed.
- Link the prior incident.

### 10.2. Minutes 3–7: Restore Context

- Read the concise recurrence brief.
- Verify which mitigations remain active.
- Check prior closure criteria.
- Assign technical lead and service owner.
- Record current knowns/unknowns.

### 10.3. Minutes 7–12: Containment Decision

- Identify current failing path.
- Verify preconditions and impact bounds.
- Pick the lowest-risk containment.
- Record stop/rollback criteria.
- Confirm data/security constraints.

### 10.4. Minutes 12–15: Communicate and Checkpoint

- Update status/scope.
- Assign action owners and due times.
- Notify support/leadership per audience.
- Set next update.
- Set a checkpoint to finalize reopen vs. new linked record if still pending.

### 10.5. Do Not Treat 15 Minutes as a Universal SLA

This is a suggested tabletop cadence. Severity, service criticality, incident policy, and impact velocity govern actual cadence.

## 11. Dividing Work and Avoiding Duplicate Investigation

Recurrence often pulls many prior responders back in. Without clear tasking, everyone inspects the same dashboard while other risks go unwatched.

### 11.1. Workstreams

- **Current impact:** determine services, regions, cohorts, and user journeys.
- **Previous incident context:** synthesize timeline, decisions, mitigations, and residual risks.
- **Technical investigation:** compare traces, configs, deployments, and dependencies.
- **Data/business state:** check pending/unknowns, duplicate/missing effects.
- **Mitigation:** propose containment and check guardrails.
- **Communications:** internal, support, and leadership updates.
- **Incident record:** reopen/new/link decision, timestamps, and evidence.

### 11.2. Each Workstream Has One Owner

One owner is accountable for reporting outcomes, though multiple people may execute. Specify:

- Owner.
- Task.
- Expected output.
- Due/checkpoint.
- Dependencies.
- Escalation conditions.

### 11.3. Do Not Let the Previous Incident Owner Become a Bottleneck

Prior responders hold valuable context, yet not every decision should wait for them. Appoint current personnel to be accountable and use prior owners as advisors if needed.

### 11.4. Maintain One Shared Decision Log

Record decisions, authority, timestamps, evidence, options, risks, and review conditions. Do not leave important decisions buried in DMs or side calls.

## 12. Communicating Right After Recurrence

The first message must acknowledge current impact, state the link to the prior incident at the right certainty level, and show that response is active.

### 12.1. Internal Update Template

~~~text
RECURRENCE UPDATE — [current timestamp UTC]

Current status:
[Investigating / Mitigating / Monitoring]

Previous incident:
[Previous ID and closure time]

Current impact:
[Service, region, cohort, user journey, start estimate]

What is confirmed:
- [Current fact + source]

What is not yet confirmed:
- [Whether this is continuous impact or a new recurrence]
- [Whether the previous failure mechanism is involved]

Response:
- IC: [name/role]
- Technical lead: [name/role]
- Current containment: [action/owner]

Record handling:
[Reopened / new linked incident / recurrence suspected]

Next update:
[Time + timezone]
~~~

### 12.2. Do Not Declare "The Old Bug Came Back" Without Evidence

Appropriate wording:

> A similar degradation has been detected after incident INC-123 was closed. The team is verifying whether this is continuous impact or a new recurrence and comparing failure mechanisms. Response has been activated per current severity.

### 12.3. Corrections If Prior Closure Messaging Is No Longer Accurate

If an earlier notice stated "fully recovered" while a cohort had not been checked:

- Cite the prior claim and timestamp.
- Cite the new evidence.
- State the current scope.
- Explain what remains unverified.
- State actions and next update.

Do not delete or silently alter history.

## 13. Coordinating with Support and Customer Success

Support is often first to hear from users seeing recurring impact. They need clear guidance to avoid unsafe promises or actions.

### 13.1. What Support Needs to Know

- Whether new incident or recurrence is under verification.
- Affected user cohorts/regions.
- What users should/should not do.
- Undetermined payment/order/data states.
- Escalation route.
- Next update time.

### 13.2. Sample Support Update

> We are investigating a checkout degradation re-detected following the earlier recovery. Some transactions may remain in processing; please do not advise customers to resubmit pending/unknown transactions before checking state per the payment support procedure. We will update once scope and transaction statuses are verified.

### 13.3. Do Not Blame Customers

Do not say "customer error" when the system has not confirmed transaction state. Use stable references and escalation runbooks.

### 13.4. Keep Messaging Aligned with Facts

Support may receive a shorter version than engineering, yet scope, uncertainty, recovery status, and next update must align.

## 14. Coordinating with Leadership

Leadership needs to understand recurrence severity, remaining risks, and required decisions.

### 14.1. Executive Brief

~~~text
Incident:
Previous incident / closure:
Current severity / status:
Current confirmed impact:
What changed since previous closure:
Residual risk from previous incident:
Containment and expected effect:
Decision/resource needed:
Next checkpoint:
~~~

### 14.2. Questions Leadership May Ask

- Why was the incident closed?
- Is it the same root cause?
- Is there new data/customer impact?
- Do customers/regulators need notification?
- Is vendor escalation or extra capacity required?
- When can restored be declared again?

### 14.3. Answer Using Evidence and Uncertainty

Do not guess causes to sound decisive. Separate:

- What is known.
- What is under check.
- Decisions already made.
- Remaining risks.
- Next update time.

### 14.4. Do Not Turn "Why Was It Closed?" Into Blame

Examine recovery criteria, evidence coverage, decision rights, and handoffs. If a process flaw exists, log it as a system improvement.

## 15. Data, Security, and Privacy on Recurrence

A recurrence can uncover residual impact from the prior incident that went undetected.

### 15.1. Data Liaison Checks

- Are pending/unknown operations from the prior incident still present?
- Are there duplicate/missing effects?
- Did replay/reconciliation jobs re-run?
- Are stable references and audit records complete?
- Have data invariants been verified?

### 15.2. Security Liaison Checks

- Did prior mitigations alter access controls?
- Have temporary credentials/permissions expired?
- Does security monitoring have telemetry gaps?
- Could recurrence involve the same attack path?
- Was evidence preservation impacted?

### 15.3. Do Not Collapse Data/Security Status Into Service Health

A green checkout SLI does not prove the ledger is right or that no security exposure exists. Report separate workstreams and owners.

### 15.4. Protect Evidence

Preserve incident IDs, audit logs, event timestamps, and access-controlled evidence links. Do not copy secrets/PII into broad channels.

## 16. Coordinating Vendors and Dependency Owners

If the prior incident involved a provider, recurrence requires verifying current dependency state and the status of prior actions.

### 16.1. Vendor Escalation Package

- Previous/current incident references.
- UTC time windows.
- Shareable request/trace correlation IDs.
- Error/latency/throttle metrics.
- Expected vs. actual behavior.
- Questions for the vendor to answer.
- Business/customer impact.
- Next checkpoint.

### 16.2. Do Not Wait for the Vendor to Contain

Meanwhile, inspect safe local controls: concurrency caps, queue admission, fallbacks, or degraded mode per policy.

### 16.3. Dependency Owner

Appoint one internal owner to track:

- Vendor responses.
- Quotas/statuses.
- Contract/timeout semantics.
- Mitigation recommendations.
- Evidence and decision implications.

## 17. Mitigation Decisions After Recurrence

Do not automatically repeat the exact prior mitigation. Before applying it, verify why it failed to hold.

### 17.1. Questions Before Acting

- Is the old mitigation still active?
- Did it genuinely stop propagation?
- Was there expiry/automation overwrite?
- Did it create side effects or capacity debt?
- Is this trigger identical to before?
- Is there unreconciled data state?
- Are target/scope/preconditions right?
- What are stop/rollback and verification criteria?

### 17.2. Pick Actions by Failure Mechanism

Examples:

- If a temporary cap was overwritten: fix source of truth/config ownership before reapplying.
- If provider is throttling: avoid blind concurrency scaling.
- If old queue backlog exists: bounded drain/reconciliation by rate.
- If alert coverage lacks: add synthetic/SLI coverage alongside containment.
- If failover is unsafe: hold state and escalate to database owner.

### 17.3. Start with the Smallest Safe Step

Choose a narrow scope, measure outcomes, and expand only after verification passes. Recurrence is no excuse to skip preconditions or approvals.

### 17.4. Separate Containment from Permanent Fix

Containment protects users right now. A permanent fix may require design changes, testing, and post-incident rollout. Record owners and residual risks explicitly.

## 18. Shift Handoff When an Incident Just Recurred

Recurrence often hits after prior responders went off shift. Handoffs must supply current state and required context without forcing recipients to read the full history.

### 18.1. Handoff Package

- Current incident ID/state and previous incident link.
- Current severity and impact scope.
- Current IC, technical lead, scribe, and communications owner.
- Prior recovery criteria and evidence used.
- Current knowns/unknowns.
- Active mitigations/configs and expiries.
- Hypotheses under test.
- Data/security residual risks.
- Actions, owners, due times, and stop conditions.
- Next update/checkpoint.

### 18.2. Read-Back

The recipient summarizes back:

- Current impact.
- Why the incident is considered a recurrence.
- What is confirmed vs. unconfirmed.
- Which actions are running.
- Which decisions are pending.
- Escalation/rollback conditions.

### 18.3. No Implicit Transfer of Authority

The outgoing IC must confirm the incoming role holder and handoff time. Never assume someone knows they became IC just from being added to a channel.

### 18.4. Handoff If Resolved While Follow-Ups Remain Open

If active response ends and residual actions transition to normal work:

- Create clear owners/tickets.
- State risks if actions slip.
- Define triggers to reactivate the incident.
- Maintain an escalation route.
- Link to the canonical incident.

## 19. Timeline Case Study: Post-Closure Recurrence

### 19.1. Initial Incident

Payment provider latency degraded checkout in region A. The team lowered outbound concurrency and rolled back a config. Checkout SLI returned within threshold in 5 minutes; the incident closed after 10 minutes of monitoring. Some payment operations remained pending and were assigned to a reconciliation queue.

**Fictional timeline:**

| Time UTC | Event |
|---|---|
| 09:00 | Impact begins in checkout region A. |
| 09:04 | Alert fires. |
| 09:08 | Incident declared SEV-2. |
| 09:20 | Concurrency cap applied. |
| 09:28 | Checkout SLI returns to target. |
| 09:38 | Incident marked Resolved after 10 minutes of monitoring. |
| 09:42 | IC closes bridge; residual reconciliation continues under separate owner. |

### 19.2. Recurrence

At 09:47, checkout errors spike again. Alerts for the same dependency fire; queue oldest age climbs. Runtime config reveals an autoscaling controller overwrote the concurrency cap on a subset of workers. The mobile cohort also begins seeing impact.

| Time UTC | Event |
|---|---|
| 09:47 | Recurrence alert fires. |
| 09:49 | On-call acknowledges and verifies impact. |
| 09:52 | IC assigned; prior incident linked. |
| 09:55 | Current scope confirmed: region A web + mobile. |
| 10:02 | Config drift detected in worker subset. |
| 10:08 | Bounded cap applied after fixing source of truth. |
| 10:18 | Checkout SLI returns to target; monitoring continues. |
| 10:45 | Observation window met; response moves to recovery verification. |
| 11:30 | Reconciliation complete for affected cohort. |

### 19.3. Record Classification

Did evidence show the service met its policy observation window the first time? Verify whether 10 minutes matched policy. If policy requires 15 minutes, the prior incident may not have met recovery criteria; reopening may fit. If 10 minutes met policy and recurrence began after closure, creating a new linked recurrence incident may fit better.

In either case:

- Preserve the original timeline.
- Record the recurrence timestamp.
- Link the previous incident.
- Update current severity/scope.
- Log the finding on autoscaling overwrite.

### 19.4. Why Not Just Roll Back Again?

Rolling back config without fixing the source of truth may only create a brief green gap. Service owner/platform owner must coordinate to:

- Identify which controller overwrote it.
- Designate authoritative config.
- Prevent drift during rollouts.
- Check all replicas/regions.
- Add detection for config mismatches.
- Drill the recurrence scenario.

## 20. Decision Flow for Recurrence Classification and Response

~~~mermaid
flowchart TD
    A["New alert / user report after closure"] --> B["Validate current impact and scope"]
    B --> C{"Impact meets response threshold?"}
    C -->|Yes| D["Activate IC and current response"]
    C -->|No| E["Monitor / investigate under normal process"]
    D --> F["Link previous incident and build recurrence brief"]
    F --> G{"Was sustained recovery criteria met before? "}
    G -->|No / unknown| H["Reopen or keep same response per policy"]
    G -->|Yes| I{"Same failure mechanism or related change?"}
    I -->|Yes| J["Create new linked recurrence"]
    I -->|No| K["Create new incident; link only if useful"]
    H --> L["Preserve original events and add recurrence interval"]
    J --> M["Preserve both records and relationship"]
    K --> M
    L --> N["Contain, verify recovery, assign residual actions"]
    M --> N
    E --> O["Record evidence and escalation trigger"]
~~~

### 20.1. Decision Flow Does Not Replace Policy

The diagram helps structure discussion. Your organization's incident tooling, severity policy, and audit requirements govern formal representation.

### 20.2. Response Can Proceed Before Classification Finishes

If current impact needs containment, execute response within current authority. Update classification once evidence on recovery intervals and mechanisms is available.

## 21. Tabletop Exercise: Coordinating Recurrence

### 21.1. Objectives

- Activate rapid response after closure.
- Distinguish reopen/new/linked.
- Restore situational awareness.
- Assign workstreams.
- Audit closure criteria.
- Communicate transparently.

### 21.2. Participants

- Incident Commander.
- On-call responder.
- Service owner.
- Platform/config owner.
- Data liaison.
- Support liaison.
- Scribe.
- Facilitator/controller.

### 21.3. Initial Brief

Incident INC-204 closed 8 minutes ago after checkout SLI stabilized. A similar alert fires again. 3% of checkout attempts fail in region A. Unclear whether this is continuous impact or a new event.

### 21.4. Inject 1 — Prior IC Is Offline

Facilitator informs the team the prior IC finished their shift and does not respond immediately.

**Decision:** appoint current IC per on-call policy; do not wait for the old IC. Assign someone to pull a recurrence brief.

### 21.5. Inject 2 — Mitigation Was Overwritten

Runtime config differs from the value logged in the incident record.

**Decision:** identify source of truth, owner, and scope of config drift; do not merely reapply config manually as a temporary fix.

### 21.6. Inject 3 — Scope Expands

Mobile cohort and region B have stale telemetry.

**Decision:** update confirmed scope; mark region B unknown until evidence arrives; assign a regional owner.

### 21.7. Inject 4 — Payment Unknown

Support reports 80 pending transactions; some customers ask whether to resubmit.

**Decision:** do not advise blind retries; assign reconciliation to payment/data owner and issue approved support wording.

### 21.8. Inject 5 — Leadership Asks Why the Incident Was Closed

**Decision:** present prior closure criteria/evidence, explain what is under verification and current actions; avoid blame or editing history.

### 21.9. Inject 6 — Recurrence Contained

Checkout SLI improves after fixing config source of truth, while queue/data recovery remains pending.

**Decision:** separate service restore from data recovery; keep monitoring/reconciliation owners and explicit closure criteria.

## 22. Facilitating the Tabletop: Observer Checklist

Facilitator observes:

- Was response delayed by debating reopen vs. new?
- Was the current IC designated clearly?
- Was severity reassessed per current impact?
- Was prior incident context concisely summarized?
- Were current facts separated from hypotheses?
- Were old mitigations and expiries checked?
- Did workstreams have separate owners?
- Were data/support/security engaged on time?
- Were unknown/no-data scopes explicitly stated?
- Were prior closure criteria reviewed?
- Did the decision log include authority/rationale?
- Were next update/checkpoints clear?

### 22.1. Failure Signals in the Exercise

- Waiting for the old IC to come online before acting.
- Closing/opening tickets before containment.
- Assuming same alert means same root cause.
- Reusing prior mitigation without checking preconditions.
- Failing to link the previous incident.
- Failing to preserve original closure timestamps.
- Declaring full recovery when a cohort lacks telemetry.
- Instructing customers to retry unknown payments.

### 22.2. Do Not Score Solely on Speed

Evaluate response quality, safety, role clarity, evidence, communication, and audit. A team that pauses rightly over a missing precondition may outperform one that acts fast and expands the blast radius.

## 23. Recurrence Metrics and How to Read Them

Recurrence should be measured to uncover systemic weaknesses, though metrics require clear definitions.

### 23.1. Reopen Rate

Proportion of resolved incidents reopened per policy within a reporting cohort:

\[
\text{Reopen rate} =
\frac{\text{Resolved incidents reopened}}
{\text{Resolved incidents eligible for observation}}
\]

The denominator requires a full observation window. Recently closed incidents lacking full observation time must not be counted automatically as non-reopened.

### 23.2. Recurrence Rate

Proportion of new incidents linked as recurrences of prior incidents within a defined window. This differs from reopen rate.

### 23.3. Time to Recurrence

Elapsed time from service restore/incident resolution to first recurrence. Specify start event and recurrence definition.

### 23.4. Repeat Failure Mechanism

Count recurrences by failure category, service, dependency, mitigation, or action type. Avoid grouping solely by alert title since one alert can reflect multiple mechanisms.

### 23.5. Closure Quality Signals

- Recovery criteria completeness.
- Observation window adherence.
- Residual risk ownership.
- Reopen/recurrence within defined window.
- Data recovery completion.
- Temporary mitigation expiry compliance.

### 23.6. Do Not Use Reopen Rate as an Individual KPI

Reopens can reflect complex services, hard-to-detect failures, or conservative policies. Use them to find systemic gaps, not to hold incident closers personally liable.

## 24. Metric Semantics When Reopening Incidents

Reopening can distort MTTR and incident counts if tooling overwrites timestamps.

### 24.1. Preserve Multiple Intervals

Example:

- Impact interval 1: 09:00–09:28.
- Recovery gap: 09:28–09:47.
- Impact interval 2: 09:47–10:18.

Different metrics:

- Total impacted time: 28 + 31 = 59 minutes.
- First impact to final recovery elapsed: 78 minutes.
- Time to first restore: 28 minutes.
- Time to final sustained restore: 78 minutes from initial impact.

Explicitly state which metric is being reported.

### 24.2. Reopen Events

Do not delete the old `resolved_at`. Append `reopened_at` and recurrence intervals; `service_restored_at` may have multiple events or versioned restore events.

### 24.3. Incident Count

Reopening the same record does not increase incident count while increasing reopen count. Creating a new linked incident increases incident count while logging the recurrence relationship. Dashboards should surface both.

### 24.4. Do Not Compare MTTR Across Semantics Changes

Before/after changing reopen policy, reports must annotate the definition change and recalculate history if possible.

## 25. Preventing Recurrence: Closure Gates and Monitoring Handoff

You cannot guarantee an incident will never recur. You can lower the probability with evidence-based closure gates and owners.

### 25.1. Closure Gate

Before moving to Resolved:

- Service recovery criteria met.
- Observation window appropriate.
- Cohort/region scope verified.
- Telemetry freshness/coverage met.
- Mitigation/config state recorded.
- Backlog/data unknowns have owners and statuses.
- Residual risks accepted by appropriate authorities.
- Monitoring owner and escalation triggers clear.
- Support/leadership updates aligned.

### 25.2. Monitoring Owner After Closure

Specify:

- Who monitors which metrics?
- For how long?
- Which thresholds trigger reopen/escalation?
- Who receives the page?
- Who owns temporary mitigation expiries?

### 25.3. Monitoring Is Not Ownerless Work

Do not write "the team will monitor." Specify owner/role, signals, time window, and actions if thresholds breach.

### 25.4. Residual Actions Do Not Block Closure If Properly Handed Off

Not every postmortem action must finish before closing an incident. However, residual risks must be logged with owners, due dates, priorities, and escalation triggers.

## 26. Quick Runbook When an Incident Recurs After Closure

~~~text
1. RESPOND TO CURRENT IMPACT
   Acknowledge, validate scope, reassess severity and appoint current IC.

2. LINK PREVIOUS CONTEXT
   Capture previous ID, closure time, recovery criteria and mitigations.

3. PRESERVE HISTORY
   Do not erase resolved/closed events or original impact timestamps.

4. CLASSIFY PROVISIONALLY
   Reopen, new linked recurrence or suspected recurrence per policy.

5. CHECK CURRENT STATE
   Verify SLI, cohorts, telemetry freshness, queue and data outcomes.

6. REVIEW PREVIOUS CLOSURE
   Observation window, residual risk, temporary changes and owners.

7. COMPARE FAILURE MECHANISM
   Trigger, traces, config, deployment, dependency and mitigation behavior.

8. ASSIGN WORKSTREAMS
   Impact, technical investigation, data/security, mitigation, communications.

9. CONTAIN SAFELY
   Verify preconditions, authority, blast radius, stop and rollback.

10. COMMUNICATE
    State recurrence status, facts, unknowns, actions and next update.

11. VERIFY RECOVERY
    Service, backlog, data/business state and sustained observation.

12. CLOSE OR HAND OFF
    Preserve links, recurrence metrics, residual owners and monitoring triggers.
~~~

### 26.1. Decision Record Template

~~~text
Previous incident:
Current incident:
Classification:
Decision owner:
Decision timestamp:
Impact continuity evidence:
Recovery criteria previously met?:
Failure mechanism relationship:
Record linkage:
Current response owner:
Next review checkpoint:
~~~

### 26.2. Closure/Monitoring Handoff Template

~~~text
Service recovery evidence:
Observation window:
Scope/cohorts verified:
Data/business recovery:
Residual risks:
Temporary mitigations and expiry:
Monitoring owner:
Signals and thresholds:
Escalation/reopen trigger:
Next review:
~~~

## 27. Anti-Patterns When an Incident Recurs

| Anti-Pattern | Consequence | Fix |
|---|---|---|
| Debating reopen vs. new before responding | Impact keeps growing. | Activate response first, classify in parallel. |
| Deleting closure history | Loss of audit and metric integrity. | Append reopened/recurrence events. |
| Same alert = same root cause | Investigation locked on wrong track. | Compare evidence and change history. |
| Waiting for prior IC | Response delay. | Assign current IC per policy. |
| Paging all prior responders | Creates noise/overload. | Page right owners per current on-call. |
| Repeating old mitigation | May be overwritten or cause side effects. | Verify source of truth and preconditions. |
| Ignoring data backlog | User service green yet business state wrong. | Separate data recovery workstream. |
| Blaming who closed the incident | Erodes psychological safety. | Review criteria, evidence, and process. |
| Reopen rate as individual KPI | Incentivizes avoiding reopens. | Use metrics to improve systems. |
| Closing a second time as soon as metrics turn green | Repeated recurrence. | Sustained window and closure gates. |
| Not linking incidents | Lost recurrence patterns. | Canonical IDs and relationship types. |
| No monitoring owner | Temporary state drifts, alerts unowned. | Named owner, thresholds, and expiry. |

## 28. Checklist for the Incident Commander

### Activation

- [ ] Current impact verified?
- [ ] Severity reassessed per policy?
- [ ] Current IC/response roles announced?
- [ ] Previous incident linked?
- [ ] Record classification not delaying containment?

### Context and Investigation

- [ ] Recurrence brief has current facts/unknowns?
- [ ] Prior closure criteria audited?
- [ ] Mitigations/configs/expiries verified?
- [ ] Failure mechanism tested with fresh evidence?
- [ ] Workstreams have owners and checkpoints?

### Coordination and Communication

- [ ] Service/data/security/support owners engaged on time?
- [ ] Decision log includes authority/rationale?
- [ ] Support/leadership receive matching facts and uncertainty?
- [ ] Next update time clear?
- [ ] Handoff/read-back complete on shift change?

### Recovery and Closure

- [ ] Service recovery criteria met over observation window?
- [ ] Cohorts/regions and telemetry coverage verified?
- [ ] Data/business recovery checked separately?
- [ ] Residual risks have owners/expiries/escalations?
- [ ] Recurrence relationship and impact intervals logged?
- [ ] Monitoring owner accepted handoff?

## 29. Self-Check Exercises and Answers

### Exercise 1 — Reopen or New?

An incident closed, yet SLI stayed green only 2 minutes before errors returned. Policy requires 15 minutes of sustained recovery. What should be done?

**Answer:** Activate response and treat as impact not yet meeting recovery criteria; reopen/continue the incident per policy, preserve the closure event, and log the recurrence interval.

### Exercise 2 — New Linked Recurrence

The service met recovery criteria 2 hours ago. The same dependency and failure mechanism cause impact again. Appropriate record?

**Answer:** Typically create a new linked recurrence incident, if policy separates new events after sustained recovery.

### Exercise 3 — Same Alert, Different Cause

Checkout latency alert matches before, yet traces show a database lock instead of provider timeouts. Merge root cause?

**Answer:** No. Use current evidence; it may be a new incident or linked by service/impact with a different mechanism.

### Exercise 4 — Prior IC Offline

The prior IC does not respond. Wait?

**Answer:** No. Appoint the current IC per on-call policy and gather context from the incident record/prior owner asynchronously.

### Exercise 5 — Severity

Prior incident was SEV-2; recurrence affects an additional region and leaves payment states unknown. Keep SEV-2?

**Answer:** Reassess per current impact and severity policy; upgrade severity if criteria are met.

### Exercise 6 — Closure Criteria

Checkout SLI is green, yet the mobile cohort has zero samples. Declare full service restored?

**Answer:** No. State the coverage gap, verify the mobile cohort, or restrict claims to the verified scope.

### Exercise 7 — Mitigation Overwritten

A concurrency cap was applied, yet an autoscaling controller overwrote it after closure. What action is needed?

**Answer:** Identify the source of truth/controller, fix ownership/config policy, check rollout scope, and add drift detection; do not just reapply the cap manually.

### Exercise 8 — Data Backlog

Service restored, yet 80 payment operations remain unknown. Who must participate?

**Answer:** Payment/data owner alongside support liaison; keep data recovery separate and do not advise blind retries.

### Exercise 9 — Handoff

The new shift received only a ticket ID and "reopened" status. What info is missing?

**Answer:** Current impact, prior closure/recovery criteria, mitigations, unknowns, owners, actions, data/security risks, and next checkpoint.

### Exercise 10 — Metrics

Reopening the same incident record keeps incident count unchanged. What additional metrics help?

**Answer:** Reopen rate/count, recurrence intervals, and time-to-recurrence; keep incident counts aligned with canonical record semantics.

### Exercise 11 — No Evidence Yet

The team does not yet know if the recurrence shares the same root cause. How to communicate?

**Answer:** Call it a suspected recurrence/similar degradation; state explicitly that mechanisms are being compared without concluding cause.

### Exercise 12 — Support Guidance

A customer asks whether to resubmit a pending payment. How to guide them?

**Answer:** Do not blind-retry; check stable references/provider status per the payment support runbook.

### Exercise 13 — Leadership

Leadership asks "Who closed the incident too early?" How should the IC respond?

**Answer:** Present the recovery criteria/evidence used, the new evidence, the gaps under investigation, and current actions; avoid blame conclusions prior to analysis.

### Exercise 14 — Incident Relationship

A recurrence happens 24 hours later from the same config change, while policy reopen window is 1 hour. Link them?

**Answer:** Create a new linked recurrence incident. A reopen window does not forbid linking systemic mechanisms outside that window.

### Exercise 15 — Record History

Should the old `resolved_at` be replaced with the second recovery timestamp?

**Answer:** No. Preserve old events and append reopened/recurrence and new restore events.

### Exercise 16 — Temporary Mitigation

A traffic shift remains active with no expiry/owner. What must coordination do?

**Answer:** Verify actual state, assign an owner, set expiry/review and rollback/exit criteria; assess risks of keeping it.

### Exercise 17 — Observation Window Met?

Service meets SLIs for 15 minutes, while queue drain needs 45 minutes. Close?

**Answer:** Service restore may be noted if criteria are separated and backlog no longer causes user impact; data/queue recovery must have an owner and separate status. Closure policy governs whether incident response ends or stays in monitoring.

### Exercise 18 — Tabletop Stop

During an exercise, the team debates record classification for 10 minutes while injects show spreading impact. What should the facilitator note?

**Answer:** Response delayed by process. Coach the team to activate IC/containment first and classify in parallel.

### Exercise 19 — Reopen Rate

Team A has a higher reopen rate than Team B. Conclude Team A operates poorly?

**Answer:** No. Account for severity/service complexity, policy, observation windows, reporting populations, and willingness to reopen safely.

### Exercise 20 — Synthesis Decision

Old incident closed 5 minutes ago; SLI was green only 3 minutes; config cap overwritten by autoscaling; mobile cohort starts failing. First coordination steps?

**Answer:** Activate response per impact, assign current IC, verify scope/severity, link prior incident, and assign an owner to inspect config drift. Policy likely calls for reopening/continuing since sustained recovery was not met; do not wait for ticket debates before containment.

## 30. Conclusion

When an incident recurs right after closure, organizations must prioritize responding to current impact while preserving the link and history of the prior incident. Reopening, creating a new incident, and linked recurrence are record-management choices grounded in impact continuity, sustained recovery, failure mechanism, and policy; they must never delay containment.

The Incident Commander must rapidly re-establish roles, severity, workstreams, and situational awareness. Service, platform, data, security, support, vendors, and leadership must receive consistent facts, unknowns, owners, and next checkpoints. Prior mitigations must be verified for runtime state, expiry, source of truth, and side effects before reapplying.

Preserve closure events, append recurrence/reopen events and impact intervals, and measure reopen rate, recurrence rate, and time-to-recurrence with clear denominators. Before the next closure, verify sustained recovery, cohort coverage, data/business state, residual risks, and monitoring ownership. The goal is not avoiding reopens; the goal is **responding on time, classifying honestly, maintaining trustworthy history, and stopping the failure mechanism from repeating**.
