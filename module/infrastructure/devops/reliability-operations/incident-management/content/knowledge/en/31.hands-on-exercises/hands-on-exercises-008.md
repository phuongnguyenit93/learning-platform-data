# Draft Internal and User Communications Across Incident States

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Hands-on Exercises

During an incident, information changes continuously. Initially, the team may only know an alert is firing; minutes later, partial service degradation is confirmed; next, another region or user cohort may show impact; once mitigation begins, impact may decline without enough evidence to declare recovery. If communications do not accurately reflect the current state, internal teams can miscoordinate and users may act on outdated information.

This exercise builds the skill of drafting two communication streams from the same set of facts:

- **Internal updates:** help incident participants understand the situation, assignments, risks, decisions, open tasks, and next update time.
- **User communications:** help customers understand which service or journey is affected, what symptoms they may encounter, what the organization is doing, and when the next update will arrive.

Both streams must stay consistent on confirmed facts while differing in purpose, detail level, and language. Internal updates may mention investigation hypotheses, owners, and dependencies; user notices focus on confirmed impact, safe guidance, and update commitments. Both must separate facts from unknowns, avoid speculating on causes, and never promise a recovery time without solid backing.

This lesson supports service incident management capabilities: detection, impact triage, Incident Command, investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and response drills.

## 1. Learning Outcomes

After this exercise, learners will be able to:

1. Identify the audience, purpose, channel, and approver for each type of communication.
2. Translate a shared set of facts into appropriate internal updates and user notices.
3. Draft updates across incident states: detecting/validating, confirmed incident, investigating, mitigating, monitoring, recovery verified, and post-incident closure.
4. Clearly state known impact, unknowns, and active actions.
5. Maintain an update cadence and record the next update timestamp.
6. Revise communications when scope or impact shifts without erasing prior history.
7. Avoid publishing unverified hypotheses, sensitive data, internal details, or unapproved commitments.
8. Perform review, approval, simulated publishing, and communication history logging.
9. Evaluate message quality on accuracy, clarity, timeliness, consistency, and actionability.

## 2. General Principles Before Drafting

### 2.1. Start from Confirmed Facts

Before writing, assemble a concise situation brief containing:

- Incident ID and current status.
- Detection time, time zone, and when data was verified.
- Affected service, journey, region, or user cohort.
- Symptoms observable by users.
- Supporting metrics or evidence, along with data limitations.
- Mitigations applied and observed results.
- Unknowns and how they are being verified.
- Who owns the next update.
- Next update timestamp and channel.

Do not copy raw incident channel chatter verbatim into updates. First classify each piece of content as a fact, hypothesis, decision, action, or unknown.

### 2.2. Distinguish Technical State from Communication State

An incident may internally be in `Investigating`, while the status page simply states that partial checkout errors are occurring and the team is investigating. Communication statuses must accurately reflect reality without exposing every internal label or nuance.

Status page platforms often use labels like `Investigating`, `Identified`, `Monitoring`, and `Resolved`. Organizations must define how those labels map to their incident process. Never pick `Resolved` simply because a mitigation was applied.

### 2.3. State Unknowns Explicitly

Good phrasing:

- "We have confirmed that some payment requests in region A are timing out."
- "Potential impact in other regions is currently being checked."
- "We have not yet confirmed the root cause."
- "The next update will be provided at 10:30 UTC."

Phrasing to avoid:

- "The entire system is down" when only one region has data.
- "The payment provider caused the outage" when only a timeout trace exists.
- "Service will be restored in 15 minutes" without an approved estimate.
- "No transactions were lost" before data reconciliation completes.

### 2.4. Every Message Needs a Clear Action or Expectation

Recipients need to know what to do or expect next. Internal teams need owners, actions, and escalations. Users need to know which journeys may fail, whether to retry, whether to avoid duplicate submissions, and when the next update arrives.

## 3. Identify Audiences and Communication Responsibilities

Never send the exact same message to every audience. One incident may require distinct versions:

| Audience | Goal | Must Include | Usually Omit |
|---|---|---|---|
| Incident team | Coordinate response | Facts, hypotheses, unknowns, owners, decisions, risks, next checkpoint | Marketing phrasing |
| Engineering / service owners | Investigate and mitigate | Metrics, trace references, dependencies, changes, runbooks, actions | Unnecessary customer data |
| Support / customer success | Answer users | Symptoms, scope, approved guidance, reply templates, cadence | Unverified technical hypotheses |
| Leadership / business owner | Understand impact and decisions | Impact, severity, risks, mitigations, business consequences, resource requests | Detailed logs/traces |
| Users / customers | Understand impact and what to do | Affected service/journey, start time, status, guidance, next update | Internal hostnames, stack traces, unverified vendor details |
| Public / external stakeholders | Approved public facts | Approved facts, public scope, support channels | Security or internal operational details |

### Roles in the Workflow

| Role | Responsibility |
|---|---|
| **Incident Commander (IC)** | Confirm priorities, incident status, scope, and coordination decisions |
| **Communications Lead** | Draft, manage cadence, tailor to audiences, maintain cross-channel consistency |
| **Technical Lead / Service Owner** | Verify technical facts, scope, and mitigation results |
| **Support Lead** | Prepare frontline support materials and aggregate user feedback |
| **Approver** | Approve messages per policy and sensitivity level |
| **Scribe** | Log timestamps, content, versions, approvers, and publishing channels |

In small incidents, one person may hold multiple roles. Even then, make clear who drafts and who holds approval authority. Authors must never assume publishing rights merely because they have access to the incident channel.

## 4. Comparing Internal Updates and User Communications

### 4.1. Internal Updates

An internal update should answer:

1. What happened and what is the current status?
2. Which services, regions, and user cohorts are affected?
3. Which facts are confirmed and where is the evidence?
4. Which hypotheses or unknowns are being checked?
5. Which mitigations and decisions have been made?
6. Which risks, dependencies, or stop conditions require attention?
7. Who owns each action?
8. When is the next checkpoint and update?

Internal updates may reference service names, metrics, dashboards, and incident roles. Share only necessary data within appropriately restricted channels.

### 4.2. User Communications

A user communication should answer:

1. Which service or feature is experiencing issues?
2. What symptoms might users see?
3. What scope has been confirmed?
4. What is the organization doing to address it?
5. What should users do or avoid doing?
6. When will the next update arrive?
7. Which support channel should users contact for specific issues?

Never instruct users to follow untested workarounds or actions that risk duplicate transactions. If no safe guidance exists yet, state that the team is verifying and provide a support channel.

### 4.3. Content Translation Table

| Source Fact | Internal Version | User Version |
|---|---|---|
| Checkout error rate up in region A | Metric, query, window, baseline, and verifying owner | Some customers in region A may experience errors during payment |
| Trace timeout at payment adapter | Trace reference, dependency, hypothesis to verify | Omit adapter name and vendor speculation |
| Checking retry behavior | Assign payment owner to check retries and transaction states | We are investigating the cause and checking transaction statuses |
| Concurrency limit applied | Change ID, scope, before/after results, stop conditions | We have applied a measure to reduce errors and are monitoring |
| Backlog not fully verified | Record backlog numbers, owner, and checkpoint | Some transactions may take longer to process (only if verified) |

## 5. End-to-End Exercise Scenario

Use one simulated scenario to draft updates across multiple incident states.

**Context:** An e-commerce checkout service processes payments via a payment adapter. At 10:02 UTC, a 5xx alert fires in region A. Synthetic checkout in region A fails three times. Several failed traces show a downstream timeout span. There is no independent evidence confirming the provider is the root cause.

Initial details:

| Item | Simulated Fact |
|---|---|
| Incident ID | INC-DRILL-008 |
| Service | checkout |
| Detected | 10:02 UTC |
| Initial confirmed scope | Region A |
| Symptoms | Some checkout/payment requests failing or timing out |
| Evidence | Alert, synthetic results, and sample traces |
| Root cause | Unknown |
| Coordinator | IC assigned in exercise |
| Communications Lead | Assigned in exercise |
| User channel | Simulated status page and support response template |
| Initial cadence | Next update at 10:30 UTC unless material change occurs earlier |

All data in this lesson is simulated. When applying this exercise internally, substitute approved service names, scopes, channels, and cadences.

## 6. State 1 — Detecting and Validating

Early on, a single alert may not prove user-facing impact. Internal updates should state which signals appeared and who is checking. If policy requires early user warning for high-risk signals, use cautious wording noting unconfirmed scope.

### Internal Update Template

~~~text
[INC-DRILL-008] Checkout anomaly — validating

Detected at: 10:02 UTC
Status: Validating

Observed signals:
- Checkout 5xx alert firing in region A.
- Synthetic checkout in region A failed 3 times.
- Several sample traces show a downstream timeout.

Scope:
- Signal confirmed in region A.
- Tenant scope and other regions not yet established.

In progress:
- On-call verifying error rate and request volume.
- Checkout owner inspecting traces/logs for the time window.
- IC confirming impact level and next coordination steps.

Unknowns:
- Cause of timeouts.
- Number of affected transactions/users.

Communications Lead: preparing draft update if impact is confirmed.
Next internal update: 10:15 UTC or earlier if material change occurs.
~~~

### Early User Notice Template (When Required)

~~~text
We are checking signs of a disruption affecting payment functionality in one region.

At this time, we have not confirmed the full scope of impact. If you encounter an error while completing payment, please check your order status before retrying to avoid creating duplicate requests.

We will share another update once verified information is available.
~~~

Do not send a user notice solely over an internal alert unless policy requires it and impact evidence exists. When issuing an early warning, state clearly that the signs are still under verification.

## 7. State 2 — Incident Confirmed and Scope Clarified

Once evidence confirms impact, update the status and describe scope clearly. Stop saying "checking signs" once an incident has been declared.

### Internal Update Template

~~~text
[INC-DRILL-008] Checkout incident confirmed — Region A

Confirmed at: 10:12 UTC
Status: Investigating
Severity: Per current exercise classification

Facts:
- Checkout 5xx elevated vs. baseline in the recorded window.
- Synthetic checkout in region A continues to fail.
- Sample traces show timeouts on downstream payment adapter calls.

Scope:
- Region A confirmed impacted.
- No conclusion yet on region B or tenants outside test samples.

Hypotheses:
- Timeouts may involve the adapter or downstream dependency.
- Insufficient evidence to confirm root cause.

Coordination:
- IC: coordinating incident and escalation decisions.
- Technical Lead: isolating dependency and inspecting telemetry.
- Payment owner: verifying outbound timing and transaction states.
- Communications Lead: managing support/status page updates.

Key risks:
- Do not instruct users to retry payments before verifying transaction state.
- Do not declare the provider as root cause at this stage.

Next checkpoint: 10:30 UTC.
~~~

### User Notice Template

~~~text
We are experiencing an issue affecting some payment requests in region A.

You may encounter errors or delays when completing checkout. Our engineering team is investigating and working to restore service.

If a transaction shows an unclear status, please check your order status or contact Support before attempting payment again.

Our next update will be posted at 10:30 UTC.
~~~

Mention only region A because that is the confirmed scope. Never say "all customers" or "all transactions" when data does not support it.

## 8. State 3 — Investigating with New Evidence

As new evidence arrives, update facts and hypotheses. Never rewrite history in a way that suggests the team knew the cause from the beginning.

Suppose the exercise adds these facts: region B has a normal error rate; outbound requests from the adapter were sent but responses arrived slowly; provider status has no independent confirmation yet.

### Internal Update Template

~~~text
[INC-DRILL-008] Investigation update — 10:30 UTC

Status: Investigating

New information:
- Region B shows no anomalies in checks run so far.
- Some requests from payment adapter were sent and received responses after timeout.
- Provider status has no independent confirmation of an outage.

Current assessment:
- Confirmed scope remains region A.
- Hypothesis regarding downstream dependency latency is under test.
- Insufficient evidence to conclude the provider is the root cause.

Active work:
- Payment owner matching request IDs and outbound timings.
- Data owner checking transaction states for pending or authorized entries.
- Technical Lead continuing analysis of adapter metrics.

Risks:
- Some transactions may need reconciliation before advising users to retry.
- If inconsistent transaction states emerge, escalate per payment/data process.

Next update: 11:00 UTC or upon any decision-changing shift.
~~~

### User Notice Template

~~~text
Update 10:30 UTC — Payment issue in region A

We are continuing to investigate errors affecting some checkout completions in region A. Current checks have not shown the same signs in region B.

The cause remains under investigation. We are also reviewing transaction processing to help prevent duplicate payment submissions.

If your transaction shows an unclear status, please contact Support before trying again.

The next update will be posted at 11:00 UTC.
~~~

Include region B in user notices only if it helps users understand scope and the data is reliable. Never turn a limited check into an absolute guarantee that region B is unaffected.

## 9. State 4 — Mitigating

Once mitigation begins, updates must distinguish actions taken from observed results. "Mitigation applied" does not mean "recovered".

Suppose the exercise adds these facts: the team capped concurrency on a worker group per an approved runbook; error rate is dropping but not back to baseline; backlog is still under observation.

### Internal Update Template

~~~text
[INC-DRILL-008] Mitigation applied — 10:45 UTC

Status: Mitigating

Action:
- Applied concurrency limit to the relevant worker group per approved change record.
- Change scope and executor recorded in the incident log.

Observed results:
- Error rate in region A is declining from peak levels.
- Metrics have not yet returned to baseline.
- Backlog and transaction states remain under inspection.

Guardrails:
- Monitor error rate, latency, queue age, and transaction outcomes.
- Stop/roll back per runbook stop conditions if dependency or backlog worsens.
- Do not expand change scope without IC/owner confirmation per policy.

Owners:
- Technical Lead: monitor SLIs and side effects.
- Payment/data owner: reconcile transaction states.
- Communications Lead: publish status update.

Checkpoint: 11:00 UTC.
~~~

### User Notice Template

~~~text
Update 10:45 UTC — Mitigation applied

Our engineering team has applied a measure to reduce payment errors in region A. We are observing signs of improvement, though full service recovery is not yet confirmed.

If your transaction has an unclear status, please check with Support before resubmitting payment.

We continue monitoring and will update at 11:00 UTC.
~~~

Never state "all transactions are safe" prior to reconciliation. Omit internal worker names, topology, or configuration details users do not need.

## 10. State 5 — Monitoring After Mitigation

Monitoring verifies whether improvements hold steadily without side effects. Updates should clarify that the service is under observation, which criteria remain open, and when the next decision occurs.

Suppose the exercise adds these facts: error rate held near baseline for 10 minutes; synthetic checkout in region A succeeded twice consecutively; the data owner is still verifying a batch of pending transactions.

### Internal Update Template

~~~text
[INC-DRILL-008] Post-mitigation monitoring — 11:00 UTC

Status: Monitoring

Evidence of improvement:
- Region A error rate near baseline across the 10-minute observation window.
- Region A synthetic checkout succeeded twice consecutively.
- Region B remains free of anomalies in current checks.

Still open:
- Data owner reconciling the pending transaction cohort.
- Ongoing monitoring of backlog and dependency latency.
- Incident remains open.

Decisions:
- Keep current mitigation in place during the runbook monitoring window.
- Do not fail back or lift limits before safety criteria pass.
- IC will reassess at the next checkpoint.

Next update: 11:20 UTC.
~~~

### User Notice Template

~~~text
Update 11:00 UTC — Signs of service recovery

Recent checks indicate checkout functionality in region A is operating more stably. We continue monitoring and verifying a subset of transactions with unclear status.

If you experienced a payment error, please check your order status or contact Support before retrying.

We will provide our next update at 11:20 UTC.
~~~

Never switch to `Resolved` based on a couple of passing checks. Agreed recovery criteria—covering scope, business data, and stability duration—must be satisfied.

## 11. State 6 — Verified Recovery

Once criteria pass, communications may transition from `Monitoring` to `Resolved` or the organizational equivalent. State the timestamp, verified scope, and what users should do if issues persist.

Suppose the exercise confirms: SLIs stayed stable over the required window; synthetic checkout passed across scoped regions; pending transactions were reconciled per procedure; IC approved closing the incident.

### Internal Update Template

~~~text
[INC-DRILL-008] Recovery verified — 11:20 UTC

Status: Resolved per exercise criteria

Evidence:
- Error rate and latency remained stable through the verification window.
- Synthetic checkout succeeded across scoped regions.
- Backlog returned within defined operational thresholds.
- Data owner confirmed pending transactions were processed/reconciled per procedure.

Decisions:
- IC confirmed incident closure criteria are met.
- Mitigation retained or reverted per approved change/runbook.
- Follow-up actions moved to post-incident tracking.

Ongoing tracking:
- Recurrence of the failure mode.
- Effectiveness of actions and runbook updates.
- Support feedback for any remaining user cases.

Communications Lead to publish resolved notice and archive all versions.
~~~

### User Notice Template

~~~text
Resolved — Payment issue in region A

The issue affecting some payment requests in region A has been resolved. Current checks confirm checkout functionality is operating steadily within monitored scope.

If you still experience issues or have a transaction with an unclear status, please contact Support for assistance.

We apologize for the disruption and thank you for your patience.
~~~

Use "resolved" only after the IC and service owner confirm recovery criteria. If any cohorts or transactions remain unverified, state limitations or remain in monitoring.

## 12. State 7 — Post-Incident Follow-Up

Closing an incident does not mean all impacts are settled. Follow-up updates may be needed if customers need transaction checks, Support needs guidance, or the organization committed to a report.

### Post-Incident Internal Template

~~~text
[INC-DRILL-008] Transition to post-incident follow-up

Incident closed per recovery criteria.

Next steps:
- Finalize timeline and evidence index.
- Review actions covering alerting, dependency timeouts, and transaction reconciliation.
- Assign owners and deadlines to each action.
- Verify mitigation effectiveness and conditions for lifting guardrails.
- Prepare post-incident review per procedure.

Communications:
- Support uses approved responses for remaining cases.
- If scope shifts or new impact surfaces, Communications Lead updates per escalation path.
~~~

### Post-Incident User Template

~~~text
Post-incident notice regarding payment disruption

The issue affecting some payment requests in region A has been resolved. We continue reviewing cases with unclear transaction status and will reach out through appropriate support channels if further information is needed.

If your transaction still appears un-updated or shows signs of multiple entries, please contact Support with your transaction reference number. Never send card details or passwords over support channels.

We apologize for the inconvenience caused.
~~~

Do not promise to contact every customer individually unless processes and data support doing so. Never ask users to send sensitive payment details over unapproved email or chat.

## 13. Update Cadence and Handling No-News Checkpoints

Good communication still goes out on cadence even when no new conclusions exist. Recipients need confirmation that the team is actively working and when the next update arrives.

### Cadence Principles

- Include a next update timestamp in every message.
- Use an explicit time zone, preferably UTC or organizational standard.
- Update ahead of cadence if a material shift occurs.
- If no progress occurred, state what is being checked and when the next update arrives.
- If an update must slip, notify before the promised deadline when possible.
- Avoid spamming frequent micro-updates with no new information; stick to one cadence.
- Never let internal and user streams publish conflicting statuses.

### Template When Nothing Changed

~~~text
Update 11:20 UTC — Investigation continues

There is no significant change to the confirmed impact scope at this time. The team continues checking transaction statuses and monitoring stability metrics following mitigation.

We do not have a final recovery time to share yet. The next update will be posted at 11:40 UTC, or sooner if an important change occurs.
~~~

### Template When Delaying an Update

~~~text
Update 11:40 UTC — Additional verification time needed

We need additional time to inspect a subset of transactions with unclear status. There is currently no change to the previously communicated impact scope.

We will share our next update at 12:00 UTC. Thank you for your patience.
~~~

Never go silent past a promised deadline. When new facts are unavailable, still publish on time stating what is being verified and the next checkpoint.

## 14. Adjusting Messages When Scope Shifts

Incidents can expand or contract. Update wording based on new evidence while keeping history intact.

### When Scope Expands

- State what was newly confirmed.
- Record when the newly affected scope was detected.
- Never edit old notices silently to erase history.
- Reassess severity and audiences.
- Notify newly affected user groups.
- Update support scripts and internal ownership.

### When Scope Contracts

- Cite which checks support the narrower conclusion.
- Use phrasing like "current checks have not detected..." if coverage is still limited.
- Never declare remaining groups completely unaffected without sufficient data.
- Keep prior notices visible so readers do not assume earlier alerts never existed.

### When New Business Impact Surfaces

If pending, duplicate, or inconsistent transactions emerge, reassess user guidance and escalations. New notices must tell users what to do—but only after guidance is verified by the data/payment owner and approver.

## 15. Approval, Publishing, and History Logging

Before publishing, verify:

1. Facts and scope verified by Technical Lead / Service Owner.
2. Incident status and coordination decisions confirmed by IC.
3. User guidance confirmed by Support / Business Owner.
4. Sensitive content reviewed per policy.
5. Next update timestamp has an owner.
6. Channel and audience are correct.
7. Version and timestamp recorded.

### Suggested Approval Matrix

| Message Type | Drafter | Reviewer | Approver |
|---|---|---|---|
| Incident channel update | Scribe / Comms Lead | Technical Lead or IC | IC per policy |
| Leadership update | Comms Lead | IC and business owner | Policy-authorized approver |
| Support macro | Support Lead | Service owner / Comms Lead | Support manager or approver |
| Status page | Communications Lead | Technical owner | Policy-designated incident approver |
| Security/privacy notice | Assigned drafter | Security / Privacy / Legal | Dedicated specialist approver |

Not every organization requires multi-layer approvals for every update. Keep a fast path for critical incidents while preserving accountability and an audit trail.

### Communication Log

Record at minimum:

- Incident ID.
- Message ID / version.
- Incident state at publishing time.
- Audience and channel.
- Content or link to archived copy.
- Drafter, reviewer, and approver.
- Approval and publication timestamps.
- Next update time.
- Reason for any revision or retraction.

Never edit a published message in place to wipe out prior text. If a correction is needed, publish a new update explaining what changed.

## 16. What Must Stay Out of User Communications

Avoid publishing:

- Unverified root-cause hypotheses.
- Hostnames, IPs, internal endpoints, stack traces, or configs that pose security risks.
- Credentials, tokens, session IDs, or personal data.
- Undisclosed vendor or partner details.
- Information about other customers.
- Unconfirmed recovery time promises.
- Retry instructions that could cause duplicate transactions.
- Claims of "no data loss" prior to reconciliation.
- Language blaming individuals or teams.

If users ask for the cause, state that the organization is investigating and will share verified details when appropriate. Honesty about unknowns beats an appealing but wrong explanation.

## 17. Guided Practice Exercises

### Exercise A — Draft the First Internal Update

**Facts:**

- 10:02 UTC: checkout 5xx alert firing in region A.
- Synthetic checkout failed three times.
- No confirmation yet regarding other regions.
- No confirmed cause yet.

**Requirements:**

1. Write a header with incident ID and status.
2. Separate facts, unknowns, and actions.
3. Assign owners for impact verification and investigation.
4. State the next checkpoint.
5. Do not assert root cause or severity without policy grounds.

**Self-check criteria:** Readers know what happened, which scope is confirmed, who is doing what, and when the next update arrives.

### Exercise B — Translate into a User Notice

Use the same facts from Exercise A.

**Requirements:**

1. Describe the feature and symptom in user-friendly language.
2. State only confirmed scope without overclaiming.
3. Provide safe guidance or state clearly that no workaround is confirmed yet.
4. Include the next update timestamp.
5. Omit metric names, traces, provider hypotheses, and internal details.

**Self-check criteria:** Users understand what they might experience, what to do, and when new info arrives.

### Exercise C — Update During Partial Mitigation

**New facts:**

- Concurrency limit applied.
- Error rate decreased but remains above baseline.
- Backlog is under inspection.
- Transaction reconciliation is incomplete.

**Requirement:** Write one internal update and one user notice. Both must clarify the mitigation applied, observed results, and remaining open items. Do not declare `resolved`.

### Exercise D — Draft a Resolved Notice

**New facts:**

- SLIs stable over the policy window.
- Synthetics pass across scoped regions.
- Backlog back within operating thresholds.
- Data owner confirms transactions needing reconciliation were handled per procedure.
- IC approves closing the incident.

**Requirement:** Draft both internal and user versions stating recovery time/scope and the support channel for lingering issues.

## 18. Communication Evaluation Rubric

Use this four-level rubric to review each draft:

| Criterion | 0 — Missing | 1 — Partial | 2 — Proficient | 3 — Exemplary |
|---|---|---|---|---|
| **Accuracy** | False fact or unsupported claim | True facts, lacks scope/time | Accurate facts and scope | Clear sources/limits; zero speculation |
| **Audience fit** | Wrong audience or confusing | Mostly fitting, mixed detail level | Appropriate language and detail | Prioritized specifically for recipient needs |
| **State clarity** | State unclear | Label without explanation | Clear status and progression | Clearly distinguishes action, improvement, monitoring, and recovery |
| **Unknowns** | Presents hypothesis as fact | Vague mention of uncertainty | Clearly states unknowns | States verification method or limits |
| **Actionability** | No guidance/owner | Unclear guidance | Recipients know what to do | Clear owners, dependencies, or safe user guidance |
| **Cadence** | No next update | Time without time zone/owner | Clear next checkpoint | Consistent cadence with delay-handling plan |
| **Safety/privacy** | Leaks data or unsafe advice | Extra detail needing trim | No unnecessary sensitive data | Verified audience, access, and retry/data safety |
| **Consistency** | Internal and user contradict | Unexplained discrepancy | Shared facts and status | Versioned and synced in communication log |

Never average scores to overlook severe flaws involving security leaks, retry advice causing duplicate charges, or false scope claims. Those are critical gaps that must be fixed before publishing.

## 19. Sample Communication Record

The YAML below illustrates how to store a message. Replace values with exercise or live system data.

~~~yaml
incident_id: INC-DRILL-008
message_id: MSG-INC-DRILL-008-04
version: 1
incident_state: mitigating
audience: users
channel: simulated_status_page
language: en
facts:
  - "Some checkout requests in region A timed out"
  - "Mitigation applied and error rate is decreasing"
unknowns:
  - "Transaction reconciliation is not yet complete"
message:
  subject: "Update on payment issue in region A"
  body: "We have applied a measure to reduce impact and are continuing to monitor..."
next_update_at: "2026-12-01T11:00:00Z"
owner: "Communications Lead"
reviewed_by:
  - "Technical Lead"
approved_by: "Incident Commander"
published_at: null
status: draft
correction_of: null
~~~

### Sample Communication Log

~~~yaml
incident_id: INC-DRILL-008
messages:
  - message_id: MSG-001
    state: validating
    audience: internal
    channel: incident_channel
    version: 1
    published_at: "2026-12-01T10:08:00Z"
    owner: "Scribe"
  - message_id: MSG-002
    state: investigating
    audience: users
    channel: simulated_status_page
    version: 1
    published_at: "2026-12-01T10:15:00Z"
    owner: "Communications Lead"
  - message_id: MSG-003
    state: mitigating
    audience: users
    channel: simulated_status_page
    version: 1
    published_at: "2026-12-01T10:45:00Z"
    owner: "Communications Lead"
~~~

Timestamps and IDs are simulated data. In production, the communication log must use a standard time source and an organization-approved store.

## 20. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Sending identical text to all audiences | Internal lacks coordination detail; users overwhelmed | Split by audience from shared facts |
| Stating a cause from a mere hypothesis | Causes confusion and erodes trust | State clearly that investigation is ongoing |
| Omitting scope | Users assume all or none are affected | Name service, region, and limits |
| Calling mitigation recovery | Users return too early; team stops watching | Separate `Mitigating`, `Monitoring`, and `Resolved` |
| Missing next update | Recipients do not know when to expect news | Include timestamp and owner |
| Promising ungrounded ETAs | Creates broken commitments requiring retractions | State no confirmed ETA exists |
| Advising retries too early | Risks duplicate transactions | Verify transaction state and safe guidance |
| Sharing internal traces/logs | Leaks system details or data | Share only audience-approved info |
| Editing/deleting old notices | Breaks history and masks progression | Publish a new correction/update |
| Support and status page out of sync | Users receive conflicting answers | Use one source of truth and comms log |

## 21. Pre-Publish Checklist

- [ ] Incident ID, state, and timestamp are accurate.
- [ ] Audience, channel, and purpose are defined.
- [ ] Facts verified by appropriate owners.
- [ ] Scope does not exceed supporting evidence.
- [ ] Hypotheses and unknowns are not stated as conclusions.
- [ ] Mitigation is distinguished from recovery.
- [ ] User instructions checked for safety.
- [ ] No credentials, personal data, or unnecessary sensitive details.
- [ ] No unapproved ETAs or commitments.
- [ ] Next update time includes time zone and owner.
- [ ] Internal, Support, and status page align.
- [ ] Reviewers/approvers match policy.
- [ ] Version, message ID, and communication log saved.
- [ ] Correction workflow exists if facts change.

## 22. Self-Check Exercises

**Q1.** A trace shows a timeout at the payment adapter. Can we tell users the payment provider is having an outage?

**Hint:** No. One trace is evidence about a single request/span, not proof of provider status. You can say the team is investigating payment processing errors once impact is confirmed.

**Q2.** Mitigation lowered the error rate, though it is not back to baseline. Should we publish `Resolved`?

**Hint:** No. Use `mitigating` or `monitoring`, report observed results, and state remaining open conditions.

**Q3.** The scheduled update time arrived with no new progress. Should we wait until we find the root cause?

**Hint:** No. Publish a brief update on cadence noting no significant change, what is being verified, and the next update time.

**Q4.** Some transactions are `pending`. Should we advise customers to pay again?

**Hint:** Not until the payment/data owner verifies transaction states and approves guidance. Advise checking order status or contacting Support through official channels.

**Q5.** Region B had zero errors in one synthetic check. Can we write "Region B is completely unaffected"?

**Hint:** No. State the exact check scope—for example, "current checks in region B have not detected similar signs"—if helpful to recipients.

## 23. Exercise Completion Checklist

- [ ] Identified audiences and communication owners.
- [ ] Drafted internal updates for key incident states.
- [ ] Drafted corresponding user notices.
- [ ] Kept both streams consistent on facts, timestamps, and scope.
- [ ] Stated unknowns and avoided speculating on causes.
- [ ] Distinguished `investigating`, `mitigating`, `monitoring`, and `resolved`.
- [ ] Included cadence and next update in every message.
- [ ] Verified user instructions for safety.
- [ ] Checked privacy/security and approvals.
- [ ] Recorded versions, owners, approvers, and communication log entries.
- [ ] Graded drafts with the rubric and fixed critical gaps.
- [ ] Updated drafts when new injects changed scope or status.

**The exercise deliverable** is an end-to-end set of traceable communications across the incident lifecycle: internal teams get enough context to coordinate and decide; users understand impact, safe actions, and next update times; and every shift remains grounded in facts, clearly owned, and archived in communication history.
