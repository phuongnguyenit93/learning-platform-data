# Requesting a Recovery Time Estimate Without Sufficient Evidence

> **Module:** DEVOPS_INCIDENT_MANAGEMENT  
> **Chapter:** Coordination Scenarios

During an incident, users, support teams, leadership, or partners frequently ask: "When will the service return to normal?" This is a reasonable question because they need to decide whether to continue transactions, switch to backup procedures, notify customers, or adjust business operations. However, in the early stage, the response team may only have confirmed symptoms and initial scope; the cause, mitigation approach, or dependency resolution time may remain unclear.

Giving an exact timestamp without evidence can create a false commitment, causing recipients to delay backup plans or lose trust when that mark slips. Refusing to answer altogether does not help recipients plan either. Sound coordination means **clearly stating what is known, what is unknown, the estimate's confidence level, the conditions that could shift timing, and the next update time**. When recovery time cannot yet be estimated, the team can still commit to an information checkpoint or a next decision point.

This lesson belongs to service incident management capabilities: detection, impact classification, Incident Command organization, investigation, mitigation, recovery verification, emergency communication, blameless postmortems, runbook improvement, and response drills.

## 1. Learning Outcomes

After this lesson, learners will be able to:

1. Distinguish estimated recovery time, next update time, and service commitments.
2. Recognize when evidence is insufficient to give a responsible ETA.
3. Gather data on impact scope, remaining work, dependencies, mitigation options, and recovery criteria.
4. Provide a conditional time range with confidence levels when data supports it.
5. Explain clearly why an ETA cannot yet be given while still helping recipients plan.
6. Coordinate ETA requests across multiple audiences without creating conflicting timestamps.
7. Update or withdraw an estimate when assumptions change.
8. Record the source, assumptions, confirmer, timestamp, and change history of an estimate.
9. Use practice scenarios and a rubric to evaluate coordination quality.

## 2. Distinguishing Types of Timestamps

Many discussions get muddled because speakers use "ETA" for different milestones. Align on definitions before answering.

| Concept | Meaning | Example |
|---|---|---|
| **Time to next update** | When the team will provide the next update | Next update at 10:45 UTC |
| **Next decision checkpoint** | Time or condition to review the next decision | Once payment owner reconciles transaction states |
| **Estimated time to mitigation** | Expected window to apply an impact-reducing measure | Estimated 20–40 minutes if the change is approved |
| **Estimated time to recovery** | Expected window for service to meet recovery criteria | Cannot estimate yet before failure mode is identified |
| **Service restoration target** | Internal target or plan/agreement target | Recovery target per business continuity plan |
| **SLA/SLO commitment** | Commitment or target defined in contracts/policies | Availability level under active agreement |

An update mark at 10:45 does not mean the service will recover at 10:45. Nor does a mitigation estimate equal a recovery estimate. Drafters must state explicitly which milestone they are referencing.

### Clear Phrasing

- "We will provide the next status update at 10:45 UTC" is an information commitment.
- "If checks confirm rollback is safe, applying the mitigation is expected to take 20–40 minutes" is a conditional mitigation estimate.
- "There is currently insufficient data to estimate full recovery time" is an estimate status.
- "The current internal recovery target is..." may only be used when an approved target exists and must not be presented as a firm forecast.

## 3. Why Are Early Estimates Often Unreliable?

Early in an incident, the team may not yet know:

- Whether symptoms span one service, one region, or multiple components.
- Whether errors stem from a deploy, dependency, capacity, data, or another change.
- Which mitigation can be applied safely.
- Whether approvals, vendor replies, or change windows are required.
- Whether mitigation introduces side effects or requires rollback.
- How long backlogs, pending transactions, or queued data will take to drain.
- Which criteria must pass before declaring recovery.

An estimate based purely on intuition or a past incident may ignore differences in architecture, load, dependencies, and current conditions. Without stating assumptions, recipients may hear the estimate as a promise.

### Signs Evidence Is Insufficient

- Failure mode or impact scope not yet determined.
- Unclear whether a mitigation option is viable.
- No owner confirming remaining work.
- External dependency response times unknown.
- Telemetry stale, missing, or unrepresentative.
- Data/transaction states unclear.
- Recovery criteria and required monitoring duration unknown.
- Estimates from different teams conflict and are unreconciled.

When one or more of these signs exist, avoid giving a single precise recovery timestamp. Shift to describing current state, unknowns, what is under verification, and the next checkpoint.

## 4. Principles for Answering ETA Requests

### 4.1. Answer the Question Directly

Do not evade with generic statements like "the team is trying its best." State clearly whether an estimate can or cannot be given yet, and briefly explain why based on evidence.

### 4.2. Separate Facts, Estimates, and Assumptions

- **Fact:** confirmed by data or an accountable owner.
- **Estimate:** expected timeframe grounded in remaining work and current data.
- **Assumption:** condition that must hold for the estimate to remain valid.
- **Unknown:** unverified factor.
- **Commitment:** what the organization actually commits to deliver, such as the next update mark.

Do not present assumptions as facts. Do not turn an internal target into a customer ETA without approval.

### 4.3. Use Ranges When Grounded

If estimating is possible yet variability remains, give a range rather than an exact minute. Record conditions and confidence. Ranges must be built from remaining work and valid data—not an arbitrary number chosen to calm the requester.

### 4.4. Even Without an Estimate, Provide the Next Step

If an ETA cannot yet be given, state which data is being gathered, who is accountable, and when it will be reassessed. A concrete information checkpoint helps recipients plan far better than an ungrounded promise.

### 4.5. Update Early When an Estimate Invalidates

If a key assumption fails, a dependency stops responding, or a mitigation fails, mark the old estimate invalid and communicate early. Never wait until the promised timestamp expires to explain that the estimate shifted earlier.

## 5. Evaluation Process Before Giving an Estimate

Before replying, the IC and owners must align on a brief summary.

### Step 1 — Confirm Incident State

- Is the incident confirmed or still an unverified signal?
- What are current severity and impact scope?
- Which services/regions/tenants have been checked?
- Any major changes since the last update?

### Step 2 — Identify the Milestone Being Estimated

What does the requester want to know:

- When is the next update?
- When can mitigation be applied?
- When can core functionality operate again?
- When will backlogs or pending transactions clear?
- When can the incident close?

Do not answer a different milestone than the requester asked about without explaining.

### Step 3 — Break Remaining Work Into Pieces

Example:

1. Verify cause or failure mode.
2. Select and review mitigation option.
3. Obtain approvals or coordinate dependencies.
4. Execute the change.
5. Verify impact and rollback conditions.
6. Monitor stability.
7. Verify data, backlogs, or transactions.
8. Meet recovery criteria and close the incident.

Each piece needs an owner and status. If remaining steps or key dependencies are unknown, estimate confidence is low.

### Step 4 — Gather Timing Basis

Sources may include:

- Actual durations from prior executions of the same operation under similar conditions.
- Estimates from the owner executing the work.
- Known approval or dependency response times.
- Rollout, validation, and monitoring times per runbook.
- Backlog size and measured throughput.
- Verified data processing or reconciliation durations.

Do not use another incident's timing as the sole basis if conditions differ.

### Step 5 — Record Assumptions and Delay Factors

Example:

- Approval granted at the next checkpoint.
- Target region holds sufficient capacity.
- Provider responds within the agreed window.
- Backlog keeps draining at current throughput.
- No new data inconsistencies emerge.

If an assumption is unconfirmed, state it explicitly.

### Step 6 — Choose the Right Response Type

- Insufficient data: no recovery ETA yet; provide next checkpoint.
- Data exists with variability: provide range, confidence, and conditions.
- Technical estimate awaiting approval: label as tentative technical estimate, not a commitment.
- Recovery criteria met: announce confirmed recovery; stop calling it an estimate.

## 6. Estimate Confidence Levels

Qualitative labels help recipients understand certainty. Organizations must standardize definitions; never treat labels as statistical probabilities without supporting data models.

| Level | When Used | Phrasing |
|---|---|---|
| **Not estimable** | Failure mode, approach, or key dependency unknown | Insufficient evidence to provide a recovery time |
| **Low** | Direction exists yet many assumptions unverified | Preliminary window, subject to significant change |
| **Medium** | Scope and main work clear, some dependencies remain | Expected timeframe under specified conditions |
| **High** | Remaining work verified, owners and dependencies confirmed | Relatively stable estimate, updated if conditions change |

### Avoid False Precision Percentages

Do not say "90% chance of recovery in 30 minutes" without historical data and a calibrated model backing that forecast. Even a "high confidence" label requires grounding—such as rehearsed procedures, measured processing times, and no unconfirmed dependencies.

If your organization lacks standard confidence labels, describe in plain words: "preliminary estimate," "pending approval," or "remaining steps confirmed."

## 7. Providing a Conditional Range

When grounded, an estimate should follow this structure:

1. Milestone being estimated: mitigation or recovery.
2. Time range.
3. Start reference point.
4. Data or work basis.
5. Assumptions.
6. Confidence level.
7. Conditions that would alter the estimate.
8. Reassessment time.

### Example Conditional Estimate

"Once the change is approved, applying the mitigation is expected to take 20–40 minutes. This estimate is based on rollout and validation times measured in a similar environment. It assumes the target region has sufficient capacity and no new errors arise. The team will re-confirm after the pre-check at 11:00 UTC. This estimates mitigation only, not full recovery."

### Avoid Artificial Ranges

An overly broad range like "10 minutes to several days" rarely aids decisions. If you cannot narrow a range yet, explain what blocks estimating and when more data will arrive. Never pick a narrow range merely to satisfy pressure from a requester.

## 8. When an ETA Cannot Be Given: Helpful Response Pattern

A strong reply has four parts:

- Acknowledge understanding of the requester's need.
- State clearly there is not yet a reliable basis to estimate recovery time.
- Explain what is being verified and why it governs timing.
- Commit to the next update mark or decision checkpoint.

### Short Template

"We do not currently have enough evidence to provide a reliable recovery time. The team is determining impact scope and verifying a safe remediation path. We will update again at 11:00 UTC, even if no new ETA is available."

### Template with Additional Context

"We have confirmed checkout is experiencing timeouts in region A. The cause and status of several transactions are still under inspection, so a grounded recovery ETA cannot yet be provided. The Payment owner is reconciling transaction states and the Technical Lead is evaluating safe mitigation options. We will reassess after the 11:00 UTC checkpoint and provide our next update at 11:15 UTC."

### What to Avoid

- "Almost done" when remaining work is unknown.
- "Probably 15 minutes" just because the requester wants a number.
- "No ETA" and ending with no next update.
- "Working on it" without stating what is being verified.
- Promising an update at a given time without an accountable owner.

## 9. Distinguishing Technical, Mitigation, and Recovery ETAs

One incident can have multiple distinct timing milestones. Track them separately to avoid conflating them.

| Milestone | Completion Condition | Typical Confirmer |
|---|---|---|
| **Diagnosis checkpoint** | Enough evidence to pick or rule out a hypothesis | Technical Lead / SME |
| **Mitigation start** | Approvals and preconditions met; action begins | Action owner / IC |
| **Mitigation applied** | Change executed and state confirmed | Technical owner |
| **Service recovery** | SLIs, synthetics, and required scope pass criteria | Service owner / IC |
| **Backlog/data recovery** | Queues, transactions, or backlog processed/reconciled | Data/business owner |
| **Incident closure** | Closure criteria per policy met; follow-ups assigned | IC |

For example, an API may recover before a queue backlog finishes draining. Updates must clarify that functionality resumed while a subset of transactions undergoes reconciliation, if confirmed.

## 10. Coordinating When Multiple Parties Request an ETA

During severe incidents, different groups have distinct needs:

- Leadership needs business impact and decisions required.
- Support needs answers to handle tickets.
- Customers need to know whether they can keep using the service or need a workaround.
- Engineering needs time to investigate and verify.
- Partners need coordination milestones or dependency details.

The Communications Lead should maintain one canonical information source confirmed by the IC. Never let each team issue its own ETA.

### Coordination Matrix

| Audience | What They Need | How to Respond |
|---|---|---|
| IC / incident team | Technical estimates, assumptions, blockers, and next decisions | Detailed, with owners and evidence |
| Leadership | Impact, confidence, options, and decisions needing support | Risk summary, range if grounded |
| Support | Approved content and user guidance | Standardized answers, next update |
| Customer/user | Impact, safe workarounds, next information time | Clear wording, avoid internal details |
| Vendor/partner | Data needed for reply, dependencies, coordination marks | Specific questions, agreed response deadlines |

### One Canonical Estimate Source

The incident log should record:

- Current estimate and milestone type.
- Confidence level.
- Assumptions.
- Estimate provider.
- Confirmer or approver.
- Creation and update timestamps.
- Conditions invalidating the estimate.
- Next update time.

Messages across audiences may differ in phrasing, yet must never contradict facts or state conflicting timestamps.

## 11. When Leadership Demands a Number Immediately

Pressure for a number does not improve data quality. The IC or Communications Lead must respond concisely, directly, and offer useful options.

### How to Handle

1. Ask whether leadership needs a mitigation milestone, recovery milestone, or decision milestone.
2. State known facts and unknowns.
3. If a preliminary estimate exists, present range, confidence, and assumptions.
4. If no estimate exists, explain why and when it can be reassessed.
5. State decisions or support needed from leadership, such as resource approval or escalation.
6. Log the estimate and discussion so all teams use the same source.

### Internal Response Template

"There is currently no basis to commit to a recovery time. We confirmed impact in region A, while transaction states and mitigation options remain under review. The Technical Lead will deliver an assessment after pre-checks finish; the next decision checkpoint is 11:00 UTC. If needed, we recommend engaging an additional payment/data owner to shorten reconciliation."

Never use "leadership needs a number" as justification to turn an assumption into a commitment.

## 12. When Customers Request an ETA or Have an SLA

Distinguish technical forecasts from contractual obligations or service targets. Where SLAs, BCPs, or approved notification policies exist, accountable owners must approve phrasing.

- Do not interpret SLAs on the fly from one dashboard or SLO target.
- Do not promise compensation, service credits, or legal outcomes without authority.
- Do not turn internal recovery targets into customer commitments.
- If no ETA exists, provide current status and next update time.
- If a tested, approved workaround exists, clearly describe conditions for use.
- If users have undetermined transactions, route them through approved support channels and warn against actions that could cause duplicates.

### Customer Response Template

"We cannot currently provide an exact recovery time because our engineering team is verifying the cause and transaction processing status. We are prioritizing safe restoration of payment functionality and will update again at 11:15 UTC. If your transaction is in an undetermined state, please contact support before retrying payment."

## 13. Updating Estimates as New Evidence Arrives

An estimate is a point-in-time assessment, not an immutable promise. Update explicitly when evidence changes.

### When an Estimate Narrows

- State the new evidence enabling a narrower range.
- State remaining work.
- Retain unverified conditions.
- Do not raise confidence merely because time has passed.

### When an Estimate Lengthens

- Notify early once an assumption proves wrong.
- State new blockers or dependencies.
- Reassess impact and temporary mitigations.
- Give a new range if grounded; otherwise provide the next checkpoint.
- Mark the old estimate superseded or no longer valid in the incident log.

### When an ETA Is No Longer Needed

Once recovery is confirmed, shift messaging to resolved status. If part of the service recovered while backlogs remain, specify what is operational and what is still processing.

### Never Silently Change an Estimate

Keep history:

- Old estimate.
- Timestamp and reason for change.
- New evidence.
- Updater and confirmer.
- New estimate or not-estimable status.
- Audiences notified.

## 14. Scenario Planning When One Timestamp Cannot Be Forecast

When multiple paths are plausible, describe scenarios rather than picking a single ETA.

| Scenario | Condition | Path Forward | How to Communicate |
|---|---|---|---|
| **Best supported path** | Current mitigation works and dependency responds | Continue validation and monitoring | Share conditional expected range |
| **Dependency delay** | Waiting on provider or another team confirmation | Escalate, apply safe temporary mitigation | State dependency and checkpoint |
| **Mitigation ineffective** | SLIs do not improve or side effects appear | Halt, return to investigation or pick alternate path | Withdraw old estimate and note reassessment |
| **Impact expands** | Another region/tenant found affected | Upgrade coordination, add owners and capacity | Update scope, drop old estimate |
| **Data recovery required** | Service runs yet transactions/backlog unstable | Reconcile and process per data procedure | Separate service restoration from data recovery completion |

You do not need to publish every internal scenario publicly. Share information that helps the audience plan while avoiding speculation.

## 15. End-to-End Practice Scenario: Checkout Timeouts

### Initial Data

At 10:02 UTC, checkout 5xx alerts fire in region A. Synthetic checkouts fail three times. Sample traces show downstream timeouts. Unclear whether provider or adapter is the cause. Several transactions have unclear states.

Leadership asks the IC: "When will checkout recover? I need a number to update the business unit."

### Inappropriate Response

"Done in about 15 minutes."

Problems:

- Cause or remediation not yet identified.
- Unclear whether transaction reconciliation is needed.
- No owner confirming the timing.
- No confidence or assumptions stated.
- Listeners may hear it as a commitment.

### Appropriate Initial Response

"We do not currently have enough evidence to give a reliable recovery ETA. Checkout impact is confirmed in region A; cause and the state of several transactions are under inspection. The Payment owner will reconcile transaction states while the Technical Lead evaluates safe mitigation options. We will reassess at the 10:30 UTC checkpoint and provide our next update at 10:45 UTC."

This reply satisfies the need for status and states clearly when reassessment happens.

### New Data at 10:30 UTC

- Region B shows no similar signs in current checks.
- Payment owner confirms a group of transactions requires continued reconciliation.
- Technical Lead confirms a concurrency limit can be applied per runbook, requiring a capacity pre-check first.
- Pre-check is expected to take 10–15 minutes; execution and validation times are not yet confirmed.

At this point, an estimate can be given for the pre-check step, not recovery.

**Internal update:**

"Capacity pre-check is expected to take 10–15 minutes per owner. If capacity passes and approval is granted, mitigation can begin afterward. No recovery ETA yet as it depends on mitigation outcomes and transaction reconciliation. Next checkpoint is 10:45 UTC."

**User update:**

"Our team is verifying a measure to reduce impact on payment functionality in region A. We cannot yet confirm recovery time, and will provide our next update at 10:45 UTC."

### New Data at 10:45 UTC

Pre-check passes, approval is granted, and the concurrency limit is applied. Error rate drops though not yet to baseline; backlog remains under inspection.

You can state mitigation was applied and note improvement. Do not call this recovery. Without sufficient data on throughput and backlog, do not forecast full recovery time yet.

### New Data at 11:15 UTC

Error rate and latency stabilize over the confirmation window; synthetic checkouts succeed across in-scope regions; payment/data owner confirms the reconciliation transaction group was processed per procedure. IC confirms recovery criteria are met.

At this point, no further recovery ETA is needed. Announce recovered status, specify scope, and note any remaining follow-ups.

## 16. Internal and User Update Templates

### Internal Template When Evidence Is Insufficient

~~~text
[INCIDENT-ID] ETA Request — insufficient basis to estimate recovery

Current status:
- Incident state:
- Severity:
- Confirmed impact:
- Unverified scope:

Estimate:
- Recovery ETA: Cannot yet estimate reliably.
- Reason: [failure mode / dependency / transaction state / approach unverified]
- Reassessment mark: [checkpoint]
- Next update: [time + timezone]

Work underway:
- [Action] — Owner — status
- [Action] — Owner — status

Conditions affecting estimate:
- [Assumption/dependency]
- [Stop condition or risk]

Confirmers:
- Technical Lead:
- IC:
- Communications Lead:
~~~

### Internal Template with a Conditional Range

~~~text
[INCIDENT-ID] Mitigation Estimate — preliminary

Milestone estimated: Mitigation applied
Expected range: [range]
Starting from: [time + timezone]
Basis: [owner estimate / measured rollout / runbook]
Confidence: [low / medium / high]
Assumptions:
- [Assumption 1]
- [Assumption 2]

Exclusions:
- Post-mitigation monitoring
- Data reconciliation or backlog recovery if outside estimate

Conditions triggering update:
- [Trigger]
Next checkpoint: [time]
Estimate owner: [role]
~~~

### User Template When No ETA Can Be Given

~~~text
Incident Update [service/feature]

We have confirmed [confirmed impact] and continue investigating.

There is currently insufficient information to provide a reliable recovery time. Our team is [brief description of active work or applied measure].

We will update again at [time + timezone], even if no new ETA is available.

If you encounter [symptom], please [approved guidance].
~~~

### User Template When an Expected Range Exists

~~~text
Incident Update [service/feature]

Our team has identified a remediation approach and is deploying it. Provided current checks pass, we expect to complete impact-mitigation measures within [range].

This is an expected window for [mitigation/validation], not confirmation that the service has fully recovered. We will update again at [time + timezone] or earlier if significant changes occur.
~~~

Do not use the range template without an owner, estimate basis, and proper approval.

## 17. Template for Recording Estimates and Change History

~~~yaml
incident_id: INC-EXAMPLE-010
estimate_record:
  estimate_id: EST-001
  requested_by: "Business lead"
  requested_at: "2026-12-01T10:20:00Z"
  milestone: "service_recovery"
  status: "not_estimable"
  range:
    earliest: null
    latest: null
    unit: "minutes"
  confidence: "not_assessed"
  reason:
    - "Failure mode not yet confirmed"
    - "Transaction state under reconciliation"
  assumptions: []
  dependencies:
    - owner: "Payment owner"
      item: "Transaction reconciliation"
      status: "in_progress"
  next_assessment:
    at: "2026-12-01T10:45:00Z"
    owner: "Incident Commander"
  next_communication:
    at: "2026-12-01T10:45:00Z"
    owner: "Communications Lead"
  supplied_by: "Technical Lead"
  approved_by: "Incident Commander"
history:
  - at: "2026-12-01T10:20:00Z"
    status: "not_estimable"
    reason: "Insufficient evidence"
  - at: "2026-12-01T10:45:00Z"
    status: "reassess"
    reason: "Pre-check completed; mitigation estimate under review"
~~~

Timestamps are fictional data. In real systems, use standard schemas and time zones. Do not record null as a zero ETA; `not_estimable` status must be represented explicitly.

## 18. Common Mistakes When Handling ETA Requests

| Mistake | Consequence | Better Practice |
|---|---|---|
| Giving a number just to reassure the requester | Creates false commitments and erodes trust | State insufficient evidence and checkpoint |
| Confusing mitigation with recovery | Users assume service operates normally | Separate each milestone |
| Confusing next update with ETA | Recipients misunderstand the commitment | Clearly label milestone type and timezone |
| Giving an ungrounded range | Creates false precision | State owner, data, assumptions, and confidence |
| Omitting why an estimate cannot be given | Recipients think team is evading | State unknowns blocking the estimate |
| Each team giving its own ETA | Conflicting information | Maintain one canonical estimate record |
| Keeping an old estimate after assumptions fail | Recipients keep planning on bad data | Withdraw estimate and update early |
| Promising times from SLA/SLO wrongly | Misstates obligations or misleads | Have authorized owners verify |
| No owner for the checkpoint | Update mark gets missed | Assign Communications Lead and estimate owner |
| Continuing to give ETAs after resolved | Unclear communication state | Switch to recovery and follow-up updates |

## 19. Self-Check Exercises

**Question 1.** An incident was just detected with one alert and unconfirmed impact. Leadership asks for an ETA. How should you reply?

**Hint:** State insufficient evidence to estimate recovery, explain impact and data sources currently under verification, assign an owner, and provide a reassessment checkpoint. Do not give an arbitrary number.

**Question 2.** The Technical Lead estimates rollback takes 15 minutes without counting validation and monitoring time. Can a 15-minute recovery ETA be announced?

**Hint:** No. That estimates only the rollback execution. Separate execution, validation, monitoring, and remaining data steps.

**Question 3.** The provider has not replied, yet internal steps finished. Can the old estimate remain?

**Hint:** Only if the provider response is no longer an assumption or dependency for that milestone. If it affects recovery, mark the old estimate ungrounded and update the checkpoint.

**Question 4.** A customer demands a specific hour to decide whether to switch to backup procedures. The team has no ETA. What should be provided?

**Hint:** State clearly a reliable ETA cannot yet be given, provide confirmed impact, approved workarounds if any, next update time, and support channels. Never make a promise just to satisfy the demand.

**Question 5.** Mitigation was applied and error rates dropped. Can you announce the service will recover in 10 minutes?

**Hint:** Only with measurable basis for remaining steps and owner confirmation. Otherwise, announce mitigation shows improvement, continue monitoring, and provide the next checkpoint.

## 20. Coordination Checklist When Asked for an ETA

- [ ] Identify whether the requester needs mitigation, recovery, backlog, or next update timing.
- [ ] Confirm current incident state, severity, and impact.
- [ ] Separate facts, estimates, assumptions, and unknowns.
- [ ] Break remaining work into owner-assigned milestones.
- [ ] Check dependencies, approvals, and safety conditions.
- [ ] Use valid data or relevant experience to build ranges.
- [ ] Record confidence and estimate limitations.
- [ ] If not yet estimable, state why and give the next checkpoint.
- [ ] Distinguish next update time from recovery ETA.
- [ ] Maintain one canonical estimate source across audiences.
- [ ] Have an explicit confirmer and communications owner.
- [ ] Update early when assumptions change or estimates expire.
- [ ] Preserve estimate history and published versions.
- [ ] Do not let estimates pressure skipping safety, validation, or data recovery.
- [ ] Transition to recovery notices once recovery criteria are confirmed.

**The output of a responsible ETA response** is that recipients clearly understand current status, level of certainty, remaining dependent conditions, and when the next information arrives. Without sufficient evidence, teams do not need to invent false precision; they need an owner-backed reassessment plan and consistent communication throughout the incident.
