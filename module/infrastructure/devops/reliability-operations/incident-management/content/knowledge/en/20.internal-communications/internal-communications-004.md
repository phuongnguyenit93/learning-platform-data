# Communicating Unknowns Without Creating False Certainty

When a service suffers an incident, the greatest pressure on communicators is usually not a lack of words. It is the pressure to immediately answer questions for which the engineering team does not yet have sufficient evidence: what the cause is, how many users are affected, whether data was lost, when recovery will finish, and whether the incident will recur.

An overly certain answer can lead the organization to make wrong decisions. “Only one region is affected” can cause other teams to stop checking even while telemetry in the remaining region is missing. “Data is safe” can cause the team to overlook transactions stuck in an undetermined state. “Will recover in 15 minutes” can set baseless expectations and erode trust when that time passes.

Conversely, simply saying “we don't know” does not help recipients act either. They need to know **what has been confirmed, what remains unclear, which scope is being checked, what the team is doing, what recipients should do, and when the next update will arrive**.

The core principle is: **be honest about certainty, specific about actions, and clear about update times**. You do not need to know the entire root cause to communicate what is happening. However, every claim must be anchored to its evidence, timestamp, and limits.

This lesson belongs to the **Internal Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. The module builds service incident management capabilities from detection, impact severity classification, and Incident Command organization to investigation, mitigation, recovery verification, emergency communications, blameless postmortems, runbook improvement, and response drills.

**After this lesson, you will be able to:**

- Distinguish fact, inference, hypothesis, assumption, and unknown.
- Clearly state what is known, unknown, being checked, and what evidence is missing.
- Express confidence without using numbers or wording that creates false precision.
- Update impact scope and ETAs conditionally, without promising arbitrary times.
- Handle conflicting information, correct prior notices, and maintain one unified status source.
- Write communications suited for engineering, management, customer support, and other internal groups.

## 1. Why Is Communicating Unknowns Difficult?

During an incident, information often arrives from multiple sources at different speeds and levels of reliability:

- An alert indicates an SLI breached a threshold but does not show the cause.
- One team reports request timeouts in one region.
- Support receives multiple reports from a group of customers.
- A dashboard shows error rate dropping while synthetic checks still fail.
- An engineer suspects a recent deployment, though correlation is unclear.
- A vendor has not confirmed dependency status.
- Logs/traces are missing right when the system became unstable.

These facts do not necessarily contradict one another. They may measure different layers, use different sampling, or have different latencies.

### 1.1. Pressure Drives Certainty Inflation

Certainty inflation happens when a writer phrases a statement with higher certainty than the evidence allows.

| Actual Evidence | Inflated Statement | Grounded Phrasing |
|---|---|---|
| Alert only observed in region A. | “Only region A is affected.” | “Error signals are currently confirmed in region A; scope in other regions is being checked.” |
| CPU dropped after rollback. | “Rollback resolved the incident.” | “CPU dropped after rollback; checkout success and backlog are still being verified.” |
| No duplicates seen in dashboard. | “No duplicate transactions.” | “No duplicates observed in available telemetry; reconciliation is incomplete so full transaction state cannot yet be concluded.” |
| An engineer suspects cache. | “Cache is the cause.” | “Cache invalidation is a hypothesis under investigation.” |
| One dashboard shows zero errors. | “Service is healthy.” | “This dashboard shows no errors; synthetic and user journey metrics are still being cross-checked.” |

### 1.2. Uncertainty Is Not Incompetence

An incident team can be performing well even when root cause is unknown. What matters is that they:

- State the limits of telemetry.
- Separate symptoms from causes.
- Have hypotheses and ways to test them.
- Put safe containment measures in place.
- Update as evidence changes.
- Do not turn hypotheses into conclusions just to answer quickly.

### 1.3. Recipients Need Information to Make Decisions

Engineers need to know which subsystem/cohort to investigate. Support needs to know how to answer customers and what not to promise. Management needs to understand impact, risk, and decisions needing approval. Dependent teams need to know whether to pause workloads or shift traffic.

Good communication does not have to answer every question. It must help recipients **make safe decisions with the information currently available**.

## 2. Five Information Types: Fact, Inference, Hypothesis, Assumption, and Unknown

A simple way to avoid confusion is to label each type of information.

| Type | Meaning | Example |
|---|---|---|
| **Fact** | Observed/verified from a checkable source. | Checkout success in region A dropped from 99.8% to 91% in the last 5 minutes. |
| **Inference** | Reasonable conclusion drawn from multiple facts, though still possibly wrong. | The incident is likely concentrated on the payment provider call path. |
| **Hypothesis** | An explanation currently being tested. | Retry amplification may be exhausting the outbound connection pool. |
| **Assumption** | Something temporarily used for planning while unverified. | Provisionally assuming operations before 10:00 UTC are outside the affected cohort. |
| **Unknown** | Insufficient evidence to conclude. | Undetermined whether any transactions were captured while responses timed out. |

### 2.1. Facts Must Have Source and Timestamp

A fact in an incident update should be traceable:

- Metric/log/trace/ticket or confirming person.
- Related service, region, tenant/cohort.
- Time window and timezone.
- Measurement method and sample coverage.
- Time data was last updated.

Example:

> From 09:42 to 09:48 UTC, checkout logical success in region A dropped to 91% across 12,400 eligible operations. Source: checkout SLI dashboard, updated 09:49 UTC.

This is more specific than “checkout is failing a lot,” yet it still does not explain the cause by itself.

### 2.2. Inferences Must State Their Basis

Example:

> Payment provider latency increased at the same time outbound pool pending rose. This suggests the dependency path may be contributing to checkout degradation; the team is checking correlation at the gateway and worker.

This states the basis for inference and the next verification step. It does not claim the provider is the root cause.

### 2.3. Hypotheses Must Have a Test Method

A useful hypothesis has:

- What it explains.
- Supporting evidence.
- Inconsistent or missing evidence.
- Next test/observation.
- Owner responsible for testing.

Example:

| Hypothesis | Supporting Evidence | Missing Evidence | How to Test |
|---|---|---|---|
| Retry amplification | Attempts/logical operation rose, pool pending rose. | No end-to-end trace from client through gateway yet. | Correlate operation IDs and analyze attempts per layer. |
| DB lock contention | Lock wait increased on one shard. | Have not proved lock wait caused checkout latency. | Compare transaction timelines and isolate workload. |
| Cache stampede | Origin fetches spiked after expiry. | Unknown if same cohort as user failures. | Segment hot keys and inject expiry in staging. |

### 2.4. Assumptions Must Have an Owner and Expiry

Assumptions are often necessary to keep responding, but they must be managed:

- Which assumption is being used?
- Why is the assumption needed?
- Who is responsible for verifying it?
- Verification deadline?
- If the assumption is false, which decisions must change?

Do not let a temporary assumption persist across multiple updates as if it had been confirmed.

### 2.5. Unknowns Must Be Phrased as Specific Questions

“Situation unclear” is too broad. Break it down into:

- Unknown whether region B is affected.
- Unknown how many logical operations are pending.
- Unknown whether the provider captured the timed-out requests.
- Unknown whether rollback reduced user impact or only CPU.
- Unknown whether backlog can drain before the deadline.

Each specific unknown can be assigned an owner and a verification method.

## 3. Building a Known / Unknown / Action Table

A short table helps the Incident Commander, technical lead, and communications lead synchronize the state of knowledge.

| Topic | Known | Unknown | Current Action |
|---|---|---|---|
| User impact | Checkout success dropped in region A. | Whether region B and mobile cohort are affected. | Segment SLI by region/client. |
| Dependency | Provider latency elevated. | Whether provider captured timed-out requests. | Cross-check provider status and operation references. |
| Data integrity | Some operations are in pending state. | Whether duplicate/missing effects exist. | Run controlled reconciliation. |
| Cause | Retry attempts rose alongside pool pending. | Whether retries are primary cause or symptom of provider latency. | Correlate traces by logical operation. |
| Recovery | Concurrency has been reduced. | Backlog drain time and user recovery. | Monitor oldest age, goodput, and checkout SLI. |

### 3.1. Update the Table Over Time

Each row should include:

- Last verified at.
- Source/evidence.
- Verifying owner.
- Next check.
- Status: confirmed, investigating, unresolved, superseded.

When an unknown is resolved, move it to fact/inference with evidence. If an old fact is replaced, record why.

### 3.2. Do Not Turn the Table into a Massive Data Dump

The table only needs items affecting current response, decisions, and messaging. Link to dashboards, incident logs, or evidence stores for details. Do not copy hundreds of log lines into channel updates.

### 3.3. Separate Unknowns Affecting Immediate Action from Those That Can Wait

Examples:

- Not knowing whether duplicate payments exist: must keep reconciliation/communication guards active immediately.
- Not knowing the ultimate root cause: investigation can continue after containment.
- Not knowing the exact count of affected users: can publish a range/known cohort and keep measuring.

Prioritize unknowns capable of causing recipients to take dangerous actions or miss obligations.

## 4. Calibrating Certainty

Writers do not need to put percentage probabilities on every statement. In many incidents, data is insufficient to compute reliable probabilities. Use language describing evidence strength and limits.

### 4.1. Verbal Confidence Scale

| Phrasing | Intended Use | Condition |
|---|---|---|
| **Confirmed** | Fact verified by an authoritative source within stated scope. | Has evidence and timestamp. |
| **Strong evidence indicates** | Multiple independent signals support it. | Still state limits if coverage gaps remain. |
| **Initial signs indicate** | Early signal exists but is insufficient to conclude. | State source and verification step. |
| **Investigating hypothesis** | A testable explanation exists. | State test/owner. |
| **Undetermined** | Insufficient evidence. | State question and next update time. |
| **Cannot verify with current data** | Telemetry/sources are insufficient or lost. | State gap and alternative plan. |

### 4.2. Avoid Absolute Words

Words like “definitely,” “completely,” “only,” “none,” and “permanently fixed” require very strong evidence and clear scope.

Instead of:

> No data was affected.

Write:

> No data loss has been recorded in checked sources. Reconciliation of pending operations is still running; we will confirm again once complete.

### 4.3. Do Not Attach Arbitrary Confidence Percentages

“90% sure it's cache” sounds scientific without any model or calibration. Use probabilities only when:

- An agreed quantitative method exists.
- Representative data exists.
- Event/time horizon definitions are clear.
- Someone is accountable for the model/assumptions.

Otherwise, describe the evidence and certainty level in words.

### 4.4. Confidence Must Attach to Each Claim

Do not say “We are fairly confident the incident is resolved” if:

- Error rate dropped,
- But queue backlog has not drained,
- Data reconciliation is unfinished,
- One region lacks telemetry.

Instead:

> Checkout error rate returned to baseline in region A over the last 10 minutes. Backlog and pending payments are still being reconciled; full recovery across all regions is not yet confirmed.

## 5. State Timestamp and Scope of Every Piece of Information

A sentence can be true at 09:45 and false at 10:00. Every update must state what time its data reflects.

### 5.1. Use Absolute Timestamps and Timezones

Prefer:

> Updated 10:15 UTC (17:15 ICT), Dec 01.

Avoid writing only “just now,” “this morning,” or “latest” in multi-timezone channels.

### 5.2. Scope Must Be Explicit

- Service/API/user journey.
- Region/zone.
- Tenant/customer cohort.
- Client/app version.
- Dependency/provider.
- Time window.

Example:

> Checkout degradation is currently confirmed on web clients in region A since 09:42 UTC. Mobile cohort and region B are being checked; region C telemetry is lagging so no conclusion yet.

### 5.3. Distinguish “Not Observed” from “Did Not Occur”

“No duplicates seen in dashboard” could happen because:

- The metric is not instrumented yet.
- Events arrive late.
- Labels changed.
- Collectors dropped data.
- The dashboard only covers one region.

Therefore, say:

> No duplicates observed in the current ledger view; cross-checking against provider settlement is not yet complete.

### 5.4. State Source and Freshness

Example:

> Error rate: 8.2%, source checkout SLI, updated 10:12 UTC. Provider status: no new confirmation from vendor since 10:05 UTC.

Readers can tell which data is fresh and which has lag.

## 6. Expressing Impact Scope When Incomplete

Early on, numbers can shift. Do not wait for absolute precision before communicating, but do not treat a sample as the entire population either.

### 6.1. State the Confirmed Cohort

Example:

> Errors are confirmed on web checkout in region A. We are checking mobile, region B, and transactions routed via the backup provider.

### 6.2. Use Methodical Ranges

If an estimate is needed:

- State it is a preliminary range.
- State source and timestamp.
- Explain how it was derived.
- State uncovered cohorts.
- Commit to when it will be updated.

Example:

> Preliminary estimate of 500–700 logical operations may be pending or have undetermined outcomes, based on the payment event stream through 10:10 UTC. This excludes late callbacks; reconciliation is running.

Do not pick a range just to feel reassuring. If there is no basis, say “cannot yet reliably estimate.”

### 6.3. Avoid Using Request Counts as User Counts

One user can generate many requests; one logical operation can have multiple attempts. Use exact units:

- Requests/attempts.
- Logical operations.
- Unique users/accounts/tenants.
- Transactions/orders.
- Sessions.

Do not convert “12,000 failed requests” into “12,000 affected users.”

### 6.4. Impact Can Change as Investigation Progresses

When scope grows/shrinks, state:

- Previous estimate.
- New estimate.
- Reason for change.
- New evidence.
- Implications for users/response teams.

Do not silently edit old numbers in an already-sent post.

## 7. ETA When Recovery Time Is Unknown

ETA is one of the highest-pressure questions. An ungrounded timestamp can cause teams to delay fallback plans or give customers wrong information.

### 7.1. Distinguish Four Types of Time

| Type | Meaning | Example |
|---|---|---|
| **Next update time** | When the next information will be provided. | Next update at 10:30 UTC. |
| **Next decision checkpoint** | When the team will re-evaluate options. | After provider status and reconciliation results arrive. |
| **Estimated recovery time** | Estimate of when service returns. | No reliable ETA yet. |
| **Target/plan time** | Internal target to execute a step. | Complete canary rollback within 10 minutes. |

Do not substitute next update time for recovery ETA. Even when recovery time is unknown, you can still commit to the next update time.

### 7.2. When There Is No ETA

Good message:

> Currently there is no reliable recovery ETA. The team is capping outbound concurrency and checking the status of undetermined payment operations. We will update again at 10:30 UTC, or earlier if a change affects operational decisions.

This delivers actions and an update milestone without inventing a recovery time.

### 7.3. When an Estimated Range Exists

Provide a range only with basis:

> Based on backlog drain rate over the last 15 minutes, the team estimates the queue may return within operational thresholds in 20–35 minutes if the provider remains stable. This is a conditional estimate; we will re-evaluate in 10 minutes.

State clearly:

- Data used for the estimate.
- Assumptions that must continue holding.
- Conditions that invalidate the ETA.
- Re-evaluation time.

### 7.4. Do Not Turn Internal Targets into Commitments

“We aim to finish rollback in 10 minutes” differs from “service will recover in 10 minutes.” Rollback is one step; verifying user journeys, backlog, and data correctness takes additional time.

### 7.5. When ETA Changes

Communicate:

1. Previous ETA and when it was given.
2. New evidence that changed the estimate.
3. New ETA/range or undetermined status.
4. Actions underway.
5. Next update time.

Do not delete the old ETA or just edit the incident title; recipients need to understand why the plan changed.

## 8. Phrasing Cause When Investigation Is Incomplete

Root cause is usually confirmed only after containment and evidence collection. Meanwhile, distinguish:

- **Symptom:** observed manifestation.
- **Trigger:** most recent initiating event.
- **Contributing condition:** condition making the incident more likely or severe.
- **Propagation path:** how impact spreads to other components.
- **Root cause:** underlying mechanism established with sufficient evidence.

### 8.1. Appropriate Phrasing by Phase

| Phase | Phrasing |
|---|---|
| Initial triage | “Checkout latency rose at the same time provider timeouts increased.” |
| Hypothesis formed | “Retry amplification is a hypothesis being tested via operation traces.” |
| Strong evidence | “Traces show multiple retry layers increasing outbound attempts; verifying roles of provider latency and pool limits.” |
| Confirmed root cause | “Trace analysis and fault tests confirmed gateway and worker retries do not share a deadline budget, amplifying attempts when the provider slows.” |

### 8.2. Do Not Declare Root Cause from Correlation

Two metrics rising together does not prove one caused the other. Examine:

- Temporal ordering.
- Logical operation correlation.
- Confounders.
- Controlled testing.
- Evidence ruling out alternative hypotheses.

### 8.3. Avoid Blame in Updates

Avoid:

> Gateway team misconfigured settings causing the system to crash.

Replace with:

> Retry policies at the gateway and worker do not currently share an end-to-end deadline budget. The team is examining how this policy amplifies outbound traffic when the provider slows.

Updates focus on mechanisms and evidence, not attributing motives or personal fault while investigation is incomplete.

## 9. Updating on a Clear Cadence

Recipients need to know when the next update will arrive, even when there is no major change.

### 9.1. Choose Cadence by Severity and Rate of Change

Illustrative reference policy:

| Situation | Suggested Update Cadence |
|---|---|
| Major incident actively expanding | 10–15 minutes or upon decision change. |
| Severe incident post-containment | 20–30 minutes. |
| Investigation after user impact stabilized | 30–60 minutes or by checkpoint. |
| Monitoring recovery/backlog/reconciliation | Tied to metric milestones and business cycles. |
| Post-incident follow-up | Per action item review schedule. |

These timings are not universal SLAs. The Incident Commander/communications lead adjusts them by impact, rate of change, and recipient needs.

### 9.2. Every Update Must Add Value

If nothing changed, do not create the impression of new discoveries. You can say:

> No confirmed changes since the 10:00 UTC update. Checkout in region A remains within baseline; reconciliation for pending payments is still running. Next update at 10:30 UTC.

### 9.3. Do Not Go Silent Because Root Cause Is Unknown

You can still update:

- User impact.
- Containment status.
- Data safety checks.
- Scope still under investigation.
- Next decision checkpoint.
- Actions recipients need to take.

Unknown root cause does not mean all information is unknown.

### 9.4. When Is an Immediate Update Required?

- Scope grows or a new cohort is affected.
- A data/security/safety risk is discovered.
- Containment fails or causes side effects.
- ETA/plan changes significantly.
- Recipients must stop, switch, or take an action.
- Previous information is determined to be wrong.

Do not wait for the next scheduled update when new information changes decisions.

## 10. Managing Conflicting Information

During an incident, sources may disagree because they observe different layers.

Examples:

- API dashboard shows 99% success.
- RUM shows checkout completion dropping.
- Provider dashboard reports normal.
- Support receives many reports of pending payments.

Do not pick one source and ignore the others.

### 10.1. Check Definitions and Scope

Compare:

- Request-level or logical-operation-level?
- Client-side or server-side?
- Which region/cohort?
- Time window and timezone?
- Sample count?
- Any sampling/dropped events?
- Event-time or ingestion-time?
- Does the metric include pending/unknown?

### 10.2. Reconciliation Table for Conflicting Signals

| Source | What It Measures | Possible Limitations |
|---|---|---|
| API gateway | HTTP response success | Does not prove final business outcome. |
| RUM/synthetic | User journey | Coverage depends on client/region/sample. |
| Provider dashboard | Provider-side status | May have ingestion delay or different definitions. |
| Support tickets | User reports | Not representative of entire population. |
| Ledger/reconciliation | Final transaction state | Can arrive late. |

### 10.3. Communicate Conflicts Without Taking Sides

> API response metrics are returning to baseline, while RUM checkout completion and support reports still indicate pending transactions. The two sources measure different steps of the journey. The team is reconciling logical operation references before confirming user recovery.

### 10.4. When a Conflict Cannot Yet Be Explained

State clearly:

- Where the two sources differ.
- That the cause of the discrepancy is undetermined.
- Which source interim decisions rely on and why.
- Next verification step.
- Next update time.

Do not force incompatible metrics into a single aggregate figure.

## 11. Issuing Corrections for Sent Information

Quick, clear corrections preserve trust. Do not wait for a complete explanation before fixing a wrong claim.

### 11.1. Correction Structure

1. **State clearly that this is a correction.**
2. Briefly quote the prior claim and identify what is inaccurate.
3. Provide the currently verified information.
4. Explain new evidence or measurement error.
5. State impact on decisions/actions.
6. Record timestamp and next update.

Example:

> **Correction — 10:22 UTC:** The 10:00 update stated only region A was affected. New synthetic and checkout trace analysis confirms region B also has degradation in the mobile cohort. Confirmed scope now includes web in region A and mobile in region B. The team is checking remaining cohorts; earlier data lacked coverage to conclude all other regions were unaffected.

### 11.2. Do Not Silently Edit History

If using an incident channel or status thread:

- Post a new correction in the same thread.
- Link to the old message if needed.
- Preserve timestamps and audit trail.
- Update the pinned summary/current status.
- Directly notify teams that acted on the wrong info.

### 11.3. If Wrong Information Led to Action

Prioritize:

- Identifying who received the info.
- Stopping or reversing unsafe actions.
- Checking side effects.
- Sending the correction to the exact audience.
- Recording the decision and impact.

Do not merely edit text and assume everyone re-read it.

## 12. Distinguishing “Investigating,” “Confirmed,” and “Recovered”

These states are often mixed up.

| State | Means | Does Not Mean |
|---|---|---|
| **Investigating** | Collecting/cross-checking evidence. | Cause is identified. |
| **Mitigated** | A measure reduced or stopped impact. | All user journeys recovered. |
| **Monitoring recovery** | Metrics being watched post-mitigation. | Backlog/data reconciled. |
| **Service recovered** | User-facing service meets recovery criteria in scope. | Root cause permanently fixed. |
| **Incident resolved** | Policy conditions to end response are met. | No follow-up actions remain. |
| **Postmortem complete** | Analysis and actions recorded. | All actions are Done. |

### 12.1. Recovery Requires Multiple Signals

Do not look only at CPU/error rate. Check:

- User journey SLI.
- Logical operation outcomes.
- Queue/backlog oldest age.
- Pending/unknown data states.
- Dependency health.
- Telemetry freshness.
- Region/tenant/client coverage.
- Side effects and reconciliation.

### 12.2. Use “Mitigated” When Appropriate

If concurrency was reduced and checkout stabilized, yet reconciliation is unfinished:

> Checkout impact has been significantly reduced; the service is in recovery monitoring. Pending payment operations are still being reconciled, so the incident is not yet declared resolved.

### 12.3. Root Cause May Remain Unknown After Service Recovers

Rollback/failover can restore service before the mechanism is fully understood. State clearly:

> User-facing service has returned within operational thresholds across checked scope. Root cause remains under investigation and will be covered in the post-incident review.

## 13. Writing Updates for Each Audience's Needs

Not everyone needs the same level of detail. Yet every audience must receive the same factual state, the same uncertainty level, and the same next update time.

| Internal Audience | Needs to Know | Should Not Send |
|---|---|---|
| **Incident responders** | Facts, hypotheses, scope, tests, owners, decisions, blockers. | Vague summaries lacking evidence. |
| **Engineering/service teams** | Dependency impact, actions to coordinate, rollout/rollback guards. | Unconfirmed root cause stated as fact. |
| **Support/customer success** | Affected cohort, what can be said, what cannot be promised, escalation route. | Raw speculation or ungrounded ETA. |
| **Product/business** | User/business impact, options, risks, decisions needed, next checkpoint. | Log details unrelated to decisions. |
| **Leadership** | Severity, scope, confidence, mitigation, remaining risks, resource/decision needs. | Isolated numbers without context. |
| **Security/data/legal** | Data/access exposure, evidence gaps, preservation and notification decisions. | Claiming “no breach/loss” before adequate investigation. |
| **Next on-call shift** | Current knowns/unknowns, action status, handoff, next checks. | Long timeline lacking current state. |

### 13.1. Engineering Needs Details; Leadership Needs Decisions

A technical update might say:

> Attempts/logical operation rose from 1.1 to 3.8 on provider A; outbound pool pending rose in payment workers. Trace coverage is currently 72%, insufficient to capture all client-layer retries.

Leadership update:

> Checkout degradation is confirmed in region A. The team capped outbound concurrency to limit propagation; final status of some payment operations remains undetermined. Reconciliation must continue and zero data impact cannot yet be confirmed. The decision needed now is retaining capacity for the payment/data team until reconciliation completes.

### 13.2. Support Needs Actionable Answers

Example:

> Some customers may see payments taking longer than normal. Final state for all timed-out transactions is not yet confirmed. Please do not advise customers to resubmit payments before prior transactions are checked; escalate pending cases past deadline per the payment escalation runbook.

### 13.3. Do Not Give Audiences Different Versions of the Truth

Depth and wording may vary, but never alter:

- Confirmed scope.
- Certainty level.
- ETA/recovery status.
- Data/security caveats.
- Permitted actions.
- Next update time.

If the technical team learns of a new risk unknown to Support, notify Support promptly before they continue giving outdated guidance.

## 14. Structure of a Clear Incident Update

A short update can follow this structure:

1. **Status:** what state the incident is in.
2. **Impact:** who/what is affected, in what scope.
3. **Known facts:** confirmed items, source, and timestamp.
4. **Unknowns:** open questions and evidence gaps.
5. **Actions:** containment/investigation underway, owner if needed.
6. **Ask/decision:** what recipients need to do or decide.
7. **Next update:** next update milestone.

### 14.1. Short Template

~~~text
[INCIDENT ID] — [STATUS] — Updated [UTC timestamp]

Impact:
[Confirmed user/service impact and scope]

Known:
- [Fact + source/time]

Unknown:
- [Question + evidence gap]

Actions:
- [Containment/investigation + owner]

Decision / ask:
- [What the recipient needs to do, if anything]

Next update:
[Absolute time and timezone]
~~~

### 14.2. Template When There Is No ETA

~~~text
Status: Investigating / Mitigated / Monitoring recovery

What we know:
[Facts and scope]

What we do not know yet:
[Cause, full impact, data outcome or ETA]

What we are doing:
[Specific checks and containment]

ETA:
No reliable recovery ETA yet.

Next update:
[Time + timezone]
~~~

### 14.3. Template When New Info Changes Scope

~~~text
Scope update — [timestamp]

Previous understanding:
[Earlier confirmed scope]

New evidence:
[Source, time window, sample]

Current confirmed scope:
[Updated cohorts/regions/services]

Still unknown:
[Uncovered cohorts]

Response change:
[New actions/owners/decisions]

Next update:
[Time + timezone]
~~~

### 14.4. Keep a Summary at the Top of the Thread

In long channels, newcomers should not have to read hundreds of messages to learn current state. Maintain a pinned/current summary containing:

- Status and last updated.
- Confirmed impact.
- Current containment.
- Main unknowns.
- Owners/next actions.
- Next update time.
- Link to timeline/evidence.

Do not delete historical updates; the summary is only the current snapshot.

## 15. Communication Roles in Incident Command

Inconsistent information often appears when multiple people post updates without someone maintaining the shared state.

| Role | Communication Responsibility |
|---|---|
| **Incident Commander (IC)** | Finalize response priorities, decisions, and shared status messaging. |
| **Communications lead** | Draft/post updates, manage cadence, audiences, and corrections. |
| **Technical lead** | Supply facts/hypotheses, evidence, confidence, and next tests. |
| **Scribe** | Record timeline, decisions, assumptions, owners, and timestamps. |
| **Service owner** | Confirm service scope, SLIs, and recovery criteria. |
| **Support liaison** | Relay questions/impact from support and distribute approved wording. |
| **Security/data liaison** | Validate phrasing related to security/privacy/data. |

### 15.1. The IC Does Not Have to Write Every Notice

The communications lead can draft and coordinate, while critical status changes must be confirmed by the IC or appropriate decision owner per policy. The technical lead owns technical accuracy of facts; writers must not extrapolate a metric into a root cause conclusion.

### 15.2. One Shared Source of Status

An incident channel, incident doc, or status record can serve as the source of truth. Other channels should link to this source and include the snapshot time. When writing tailored updates for leadership/support, draw from the same confirmed facts.

### 15.3. Record Decisions Separately from Messages

Communication messages can be brief; the decision log must store:

- Decision.
- Decision maker.
- Timestamp.
- Evidence/assumptions.
- Alternatives considered.
- Risk/trade-off.
- Re-evaluation conditions.

This distinguishes “communicated” from “decided.”

## 16. Language to Use and Language to Avoid

| Avoid | Why | Use Instead |
|---|---|---|
| “Everything is fine.” | No scope/criteria. | “Checkout in region A met SLO for 15 minutes; other regions are being verified.” |
| “Definitely vendor's fault.” | Premature conclusion. | “Provider latency rose simultaneously with errors; provider path is under investigation.” |
| “No data was lost.” | Reconciliation may be unfinished. | “No data loss recorded in checked sources; reconciliation remains running.” |
| “Just a few customers.” | No denominator/cohort. | “Confirmed some tenants in region A; full scope not yet finalized.” |
| “Fixed in 10 minutes.” | ETA may lack basis. | “Rollback is planned to take 10 minutes; recovery will be verified separately after checking user journeys.” |
| “Nothing new.” | Does not tell what is being watched. | “No change in checkout SLI; backlog and unknown payments continue to be checked.” |
| “Team X messed up.” | Blame and insufficient evidence. | “Current policy lacks a shared deadline budget across retry layers.” |
| “No errors seen.” | Coverage unclear. | “No errors on dashboard X up to 10:15 UTC; region B synthetics lack samples.” |
| “Fixed.” | Fix/rollout/verification unclear. | “Mitigation deployed; verifying recovery and data state.” |

### 16.1. Use Precise Verbs

- “Observed” for telemetry.
- “Confirmed” when supported by evidence/authority.
- “Estimated” for derived numbers/ranges.
- “Hypothesized” for untested explanations.
- “Checking/investigating” for active investigation.
- “Deployed/applied” for implementation.
- “Reduced impact” for mitigation.
- “Recovered” only when recovery criteria are met.

### 16.2. Avoid Absolutes If Scope Is Unclear

Do not use “all,” “nobody,” “never,” or “completely” if evidence covers only one cohort/time window. Put the scope right inside the sentence.

### 16.3. Do Not Use Jargon to Mask Uncertainty

“Transient infra blip” or “eventual consistency issue” does not help recipients understand impact. Use words describing what happened and the consequence:

> Some payment confirmations are arriving late; operations without a final state are held in pending and currently undergoing reconciliation.

## 17. Managing Questions That Cannot Yet Be Answered

An unanswered question still needs to be logged and assigned an owner.

### 17.1. Question Register

| Question | Why It Matters | Owner | How to Answer | Next Check |
|---|---|---|---|---|
| Are there duplicate payments? | Data/financial impact. | Payment data owner | Ledger/provider reconciliation. | 10:30 UTC |
| Is region B affected? | Scope and customer comms. | Regional service owner | Segment RUM/SLI. | 10:20 UTC |
| Did provider capture timed-out requests? | Must not advise user retries. | Provider integration lead | Status lookup by stable reference. | 10:25 UTC |
| When will backlog drain? | Business deadline. | Queue owner | Throughput/oldest age trend. | 10:30 UTC |

### 17.2. Classifying Questions

- **Decision-critical:** must be answered before an action.
- **Impact-critical:** affects scope/communication.
- **Safety/data-critical:** requires immediate check, may require containment.
- **Root-cause investigation:** important, can wait until after containment.
- **Post-incident:** needs follow-up without blocking current response.

### 17.3. Do Not Repeat Questions Across Channels

Keep one register / source of truth. When an answer arrives, update the register and link it in relevant threads. If a question evolves, keep history and clearly note the updated scope.

## 18. When Evidence Changes or Is Refuted

During investigation, a hypothesis may be strengthened or eliminated. Changing one's view is normal when updates are communicated transparently.

### 18.1. Turning a Hypothesis into a Conclusion

**Before:**

> Retry amplification may be contributing to outbound pool exhaustion; team is checking attempts per logical operation.

**After verification:**

> Trace correlation shows gateway and worker both retry a single logical operation without sharing a deadline budget. Fault testing reproduced elevated attempts and pool pending. This is a confirmed contributing mechanism; provider latency was the trigger in this incident.

### 18.2. Eliminating a Hypothesis

> The DB lock contention hypothesis is currently not supported by evidence: lock wait did not increase in the affected cohort and query traces do not correlate with the latency spike. The team is shifting focus to the payment dependency path.

### 18.3. Do Not Hide Wrong Hypotheses

No apology is needed for a properly labeled hypothesis that was tested. However, if it was communicated as fact, issue a clear correction and record the impact of the inaccurate claim.

## 19. Communicating When Teams Disagree

Teams may view the same incident through different priorities:

- SRE prioritizes containment and blast radius.
- Product prioritizes user journeys/business commitments.
- Data team prioritizes consistency and auditability.
- Security prioritizes exposure and evidence preservation.
- Support prioritizes answers for customers.

### 19.1. Separate Fact Disagreements from Risk-Tolerance Disagreements

**Fact disagreement:** data or definitions do not align. Check sources, scope, semantics, and timestamps.

**Risk-tolerance disagreement:** everyone agrees on facts but differs on acceptable risk. Needs an authorized decision owner.

Do not use priority arguments as a substitute for resolving fact disagreements.

### 19.2. Disagreement Record Template

~~~text
Question:
[Decision or claim under discussion]

Shared facts:
[Facts both groups agree on]

Unresolved evidence:
[What is still unknown]

Different interpretations:
[Interpretation A / Interpretation B]

Risk of each option:
[Impact, reversibility, residual risk]

Decision owner:
[Role/person authorized]

Next checkpoint:
[Time + evidence expected]
~~~

### 19.3. Do Not Manufacture False Consensus

If consensus is absent, state who decided and on what basis. Do not write “teams agreed” when only one person decided or a group was not consulted.

## 20. Protecting Sensitive Information When Discussing Unknowns

Uncertainty communication is not an excuse to share every technical detail. An incident update must give enough information to coordinate without leaking secrets, PII, or exploitable details.

### 20.1. Content to Restrict

- API keys, tokens, passwords, and credentials.
- Raw customer identifiers/PII.
- Payment details or sensitive transaction references.
- Security exploit details before an appropriate handling channel exists.
- Internal hostnames/network paths if the audience does not need them.
- Logs/traces containing sensitive payloads.
- Vendor confidential information outside permitted audiences.

### 20.2. Use Aggregates and Safe References

Instead of pasting raw payloads:

- Record permitted incident/trace IDs.
- Use aggregate counts/ranges.
- Link to an access-controlled evidence store.
- Mask/tokenize identifiers.
- Spin up a restricted security channel when audience must be limited.

### 20.3. Unknown Security/Data Impact

Do not claim “no breach” or “no data exposure” before the security/data owner finishes assessment. Phrasing:

> Currently no evidence confirms unauthorized access in inspected telemetry. The Security team is reviewing access logs and data scope; no final conclusion has been reached yet.

### 20.4. Preserve Evidence Intact

Do not edit/delete logs or evidence to make an update tidier. Keep access-controlled sources, timestamps, retention, and chain of custody per policy. Notices should only point to safe references.

## 21. Reporting to Leadership When Uncertainty Is High

Leadership usually needs answers to three questions:

1. What is the current impact level and confirmed scope?
2. What is the biggest unresolved risk?
3. What decisions or resources are needed?

Do not put the entire hypothesis list in an executive update. However, never omit unknowns that could change decisions.

### 21.1. Leadership Brief Structure

~~~text
Incident:
Severity / status:
Last updated:

Confirmed impact:
[Service, region, user/business outcome, time window]

Confidence / unknowns:
[What is confirmed, what remains unverified]

Containment:
[What has changed and observed result]

Residual risk:
[Data, security, customer, recurrence or recovery risk]

Decision needed:
[Option, decision owner, deadline]

Next checkpoint:
[Time + timezone]
~~~

### 21.2. Present Options Instead of Forcing Certainty

Example:

> Provider status lookup is unavailable. Two options: hold unknown operations in quarantine for controlled manual reconciliation; or continue inquiry retries within an approved budget. The second option depends on provider quota and may prolong pending duration. Payment/Data owners are reviewing contracts; decision needed before 11:00 UTC to preserve the settlement window.

### 21.3. Surface Unknowns That Affect Decisions

Do not list every unknown. Pick unknowns that could change:

- Whether to continue or halt a rollout.
- Whether to shift traffic/fail over.
- Whether users can be advised to retry.
- Whether security/legal notification is needed.
- Whether to keep incident response active.
- Whether capacity/vendor escalation is needed.

## 22. Communicating When Immediate Action Is Required

When recipients must execute an action, uncertainty must come with safe instructions.

### 22.1. Action Message

An operational directive should state:

- Who must act?
- What to do?
- What scope?
- When?
- Stop conditions?
- Approver/escalation path?
- How completion is confirmed?

Example:

> Payment on-call: hold manual retries for logical operations in unknown state on provider A. Do not create new operations without verifying stable references. Scope: region A, operations from 09:42 UTC onward. Payment service owner to confirm the list before reconciliation. If duplicate effects are detected, notify IC and Data owner immediately.

### 22.2. Do Not Let Uncertainty Make Directives Vague

“Provider might be broken, everyone be careful” is not an action. Write explicit guards/behaviors while the cause remains unknown.

### 22.3. Distinguish Precaution from Conclusion

Example:

> Because final outcomes for some payment requests are undetermined, the team is temporarily not instructing customers to resubmit those transactions. This is a precaution during reconciliation, not a conclusion that duplicate charges occurred.

This helps recipients understand why the precaution exists without inferring an unconfirmed fact.

## 23. Maintaining Consistency Across Internal Channels

An incident may span a technical channel, bridge, support channel, leadership thread, and ticketing system. Information easily drifts when copied manually.

### 23.1. Defining Channel Roles

| Channel | Used For | Linked Source |
|---|---|---|
| **Incident command channel** | Decisions, coordination, owners, current status. | Incident record. |
| **Technical investigation thread** | Traces, hypotheses, test details. | Evidence store/dashboard. |
| **Leadership channel** | Impact, risk, options, decisions needed. | Current incident summary. |
| **Support liaison channel** | Approved customer wording, known impact, escalation. | Approved comms snapshot. |
| **On-call handoff** | Current state, next checks, risks, actions. | Incident timeline/runbook. |
| **Action tracker** | Follow-up owners, due dates, acceptance, status. | Incident/finding links. |

### 23.2. Every Channel Needs an Owner

Designate someone to maintain:

- Current status / pinned summary.
- Technical hypothesis register.
- Approved wording for support.
- Leadership brief.
- Post-incident action register.

One person does not need to write everything, but someone must be accountable for keeping them aligned.

### 23.3. Copy Information with Timestamp and Link

When posting a snapshot to another channel, include:

- Source link.
- Snapshot time.
- Scope.
- Confirming person.
- Next update.

If a snapshot is stale, do not forward it as current state.

### 23.4. Do Not Use Private DMs as a Source of Truth

Decisions or information affecting response must be recorded in the proper incident record/channel. DMs can be used for urgent outreach, but afterward record the decision, owner, and timestamp.

## 24. Shift Handoff When Many Unknowns Remain

Incidents can span multiple shifts. Poor handoffs cause the incoming team to repeat investigations or rely on stale assumptions.

### 24.1. Required Handoff Elements

- Current status/severity.
- Confirmed impact and time window.
- Known facts with sources.
- Active unknowns/hypotheses/assumptions.
- Rejected hypotheses and why.
- Applied mitigations and side effects.
- Running actions, owners, state, and due time.
- Decisions and authorities.
- ETA/next update time.
- Data/security caveats.
- Escalation/abort/rollback conditions.

### 24.2. Handoff Template

~~~text
Incident ID / Severity:
Current status:
Updated at:

Confirmed facts:
- [Fact, source, time]

Unknowns:
- [Question, owner, next check]

Active hypotheses:
- [Hypothesis, evidence, next test]

Rejected hypotheses:
- [Hypothesis and reason]

Mitigation / side effects:
- [Change, scope, result, rollback]

Pending decisions:
- [Decision owner and deadline]

Next actions:
- [Action, owner, due time]

Next update:
- [Time + timezone]
~~~

### 24.3. Handoffs Must Include Read-Back

The receiver summarizes back:

- What is confirmed.
- What is unknown.
- Which actions/decisions are pending.
- When to update/escalate.

Read-back catches misunderstandings before the outgoing shift leaves.

### 24.4. Do Not Promote Assumptions into Facts During Handoff

Keep labels explicit. If an assumption expired or remains unverified, state clearly that the incoming shift must re-check it.

## 25. When Many Hypotheses Exist: Avoiding Hypothesis Overload

A team may generate dozens of hypotheses. Announcing all of them makes it hard for readers to see what is prioritized.

### 25.1. Rank Hypotheses by Evidence and Decision Value

Evaluate:

- Supporting evidence.
- Refuting evidence.
- Scope explained.
- Speed of testing.
- Risk if true.
- Which decisions depend on the outcome.

### 25.2. Do Not Use Ordinal Numbers as Probabilities

“Hypothesis 1” should only denote investigation order, not highest likelihood unless a clear rubric exists. You can group as:

- Active investigation.
- Pending evidence.
- Deprioritized.
- Rejected.
- Confirmed contributing mechanism.

### 25.3. Hypothesis Summary Update

Example:

> The team is prioritizing retry amplification because attempts/logical operation and pool pending are both rising. DB contention currently has weak evidence support as lock wait did not rise in the affected cohort. Provider latency has not been confirmed as the sole trigger; status inquiries and client traces are being cross-checked.

This explains the focus without turning investigation order into false certainty.

## 26. Anti-Patterns in Communicating Uncertainty

| Anti-Pattern | Consequence | Replacement |
|---|---|---|
| **Certainty inflation** | Recipients believe claims stronger than evidence. | Attach scope, source, confidence, and timestamp. |
| **Premature root cause** | Investigation locks onto one hypothesis. | Separate symptom, trigger, contributing condition, and cause. |
| **False reassurance** | Recipients stop checking data/security. | State what was checked and what remains uncovered. |
| **Vague uncertainty** | “Unclear” prevents action. | State specific unknown, owner, and next check. |
| **ETA guessing** | Sets false expectations and wrong decisions. | Commit to next update; estimate recovery only with basis. |
| **Metric without denominator** | Figures are misunderstood. | Record unit, cohort, sample, and denominator. |
| **Aggregate masking** | Small affected cohorts/regions get hidden. | Segment by risk scope. |
| **No-data as healthy** | Telemetry gaps get treated as recovery. | Flag unknown/coverage warning. |
| **Silent correction** | Recipients keep acting on stale info. | Clear correction in same thread and direct notice. |
| **Channel drift** | Teams hold conflicting statuses. | One source of truth and channel owners. |
| **Hypothesis dump** | Too many possibilities, unclear priority. | Group into active/deprioritized/rejected and next test. |
| **Blame language** | Triggers defensiveness, degrades evidence quality. | Describe system conditions and behavior. |
| **No next update time** | Recipients repeatedly ask for status. | Commit to next checkpoint. |
| **Over-sharing sensitive data** | Creates privacy/security exposure. | Aggregate, mask, and use access-controlled links. |
| **Status equals recovery** | Mitigation gets mistaken for resolved. | Distinguish mitigated, monitoring, and recovered. |

## 27. Case Study: Communicating When Payment Outcomes Are Unclear

### 27.1. Context

Payment provider latency spiked for 12 minutes. Both gateway and worker retried. Checkout success dropped in region A; outbound pool pending rose. Some provider requests may have been captured while responses timed out. API success dashboard began returning to baseline after reducing concurrency, but reconciliation is unfinished.

**Fictional signals at 10:00 UTC:**

| Signal | Value | Limitation |
|---|---:|---|
| Checkout logical success, region A | 82% | Sufficient web sample; mobile checking. |
| Provider attempts/logical operation | 4.0 | 72% trace coverage. |
| Unknown payment operations | 640 | Event stream has ingestion delay. |
| Outbound pool pending | 180 | Payment worker only. |
| API response success | 98% | Does not represent final payment outcome. |

### 27.2. Initial Update

~~~text
INC-PAY-184 — Investigating — 10:00 UTC

Impact:
Checkout logical success dropped in region A. Mobile and other regions
are being checked.

Known:
- Provider latency and outbound pool pending rose together.
- 640 payment operations are currently pending/unknown in the event stream.
- API response success improved after reducing outbound concurrency.

Unknown:
- Undetermined how many timed-out requests the provider captured.
- Duplicate/missing payment effects not yet confirmed.
- No reliable recovery ETA yet.

Actions:
- Payment team cross-checking stable operation references with provider status.
- SRE monitoring checkout SLI, pool pending, and attempts/logical operation.
- Support temporarily not advising retries for unknown transactions.

Next update:
10:20 UTC or earlier if scope/data risk changes.
~~~

### 27.3. Why Is This Update Credible?

- Uses exact unit: logical operations, not 640 users.
- States confirmed region/cohort and uncovered portions.
- Does not infer payment success from API success.
- Surfaces unknowns that affect support actions.
- Includes owners and next update time.

### 27.4. Update When Scope Expands

At 10:12 UTC, synthetics and RUM detect mobile cohort in region B is also degraded:

~~~text
Scope update — 10:12 UTC

New evidence:
RUM and synthetic checkout checks confirm degradation in mobile cohort
in region B since 09:55 UTC.

Current confirmed scope:
Web checkout in region A and mobile checkout in region B.

Still unknown:
Region C telemetry is lagging; cannot yet confirm region C is healthy.

Response:
Regional owners checking client/version breakdown. Support wording
updated so information is not limited to region A.

Next update:
10:25 UTC.
~~~

### 27.5. Update When Mitigation Works but Data Is Still Unclear

At 10:25 UTC, checkout SLI recovers, yet reconciliation has 420 unknowns left:

~~~text
Status: Monitoring recovery — 10:25 UTC

Confirmed:
Checkout SLI returned to target thresholds in regions A and B for 10 minutes.
Outbound pool pending dropped from 180 to 24.

Not yet confirmed:
420 logical payment operations remain pending/unknown and are being reconciled.
Cannot yet conclude zero duplicate effects.

Action:
Payment/Data teams continuing status inquiries and reconciliation by stable reference.

ETA:
No reliable ETA yet for full reconciliation.

Next update:
10:45 UTC.
~~~

### 27.6. Update When Recovery Is Confirmed

Only after user journey, backlog, and reconciliation pass approved criteria:

> **Resolved — 11:10 UTC:** Checkout meets SLO across checked regions/cohorts; backlog drained and all logical operations in the incident cohort have reconciled final states. No duplicate effects observed in the provider ledger and internal ledger for this cohort. Root cause and corrective actions will be presented in the postmortem.

If a cohort was not checked or a ledger is incomplete, state that limit instead of saying “all.”

## 28. Evaluating Communication Quality Under High Uncertainty

Do not measure communication quality by message count or update length. Evaluate whether recipients accurately understand the state and safe actions.

### 28.1. Metrics and Qualitative Signals

| Signal | Question | How to Use |
|---|---|---|
| **Update cadence adherence** | Were updates or checkpoints sent at promised times? | Detect information gaps. |
| **Correction latency** | How long from spotting a wrong claim to sending a correction? | Assess speed of fixing info. |
| **Audience consistency** | Do teams share the same scope/status/unknowns? | Check channel drift. |
| **Source traceability** | Do key claims include source/time/scope? | Review evidence quality. |
| **Decision clarity** | Do recipients know who decides and what to do? | Assess actionability. |
| **Unknown ownership** | Do key unknowns have owners/next checks? | Prevent forgotten questions. |
| **Stale-message rate** | How many old updates still get forwarded as current status? | Improve pinned summary and snapshot timestamps. |
| **Rework from misunderstanding** | Were wrong actions taken due to vague notices? | Analyze impact and fix templates/processes. |

### 28.2. Do Not Optimize Cadence for Message Volume

Too-frequent updates with nothing new create noise. Too-sparse updates leave recipients in the dark. Choose cadence by:

- Severity/impact.
- Rate of change.
- Decisions needed.
- Audience and timezones.
- Stability of mitigation.

### 28.3. Post-Incident Review

Ask:

- Were any claims stronger than the evidence?
- Were any unknowns missed or unowned?
- Did any audience receive information late?
- Were ETAs properly framed as estimates vs commitments?
- Did corrections reach everyone who read the old claim?
- Were any decisions delayed by vague statuses?
- Was any sensitive data over-shared?

Do not use reviews to blame writers. Examine whether templates, tooling, approval paths, and source-of-truth design supported communicators.

## 29. Quick Runbook for Communicating Unknowns

~~~mermaid
flowchart TD
    A[New information received] --> B{Clear source and scope?}
    B -->|No| C[Label unknown, assign owner to verify]
    B -->|Yes| D{Fact or inference?}
    D -->|Fact| E[State source, timestamp, and cohort]
    D -->|Inference / hypothesis| F[State basis and verification step]
    C --> G[Assess impact and safe actions]
    E --> G
    F --> G
    G --> H[Draft update by audience]
    H --> I[IC / owner confirms]
    I --> J[Post to source of truth and set next update]
    J --> K{Evidence changed?}
    K -->|Yes| L[Correct and update summary]
    K -->|No| M[Monitor next checkpoint]
    L --> M
~~~

~~~text
1. PAUSE THE CLAIM
   Before sending, identify whether each sentence is fact, inference, hypothesis,
   assumption, or unknown.

2. VERIFY THE SOURCE
   Check metric/log/trace/owner, scope, timestamp, and freshness.

3. STATE THE SCOPE
   Specify service, region, cohort, time window, and coverage gaps.

4. SEPARATE KNOWN FROM UNKNOWN
   Do not conflate symptom, trigger, cause, impact, and recovery.

5. EXPLAIN WHAT IS BEING DONE
   State containment, investigation, owner, and next check.

6. HANDLE ETA HONESTLY
   If no ETA exists, say so; always give next update time.

7. ADAPT TO AUDIENCE
   Keep facts/confidence identical; adjust depth and needed actions.

8. PUBLISH TO SOURCE OF TRUTH
   Attach timestamp, source link, and update owner.

9. CORRECT QUICKLY
   If evidence changes, post a clear correction in the same channel/thread.

10. HAND OFF
    Transfer knowns, unknowns, assumptions, decisions, and next checks
    to the next shift.
~~~

### Pre-Send Checklist

- [ ] Does every key claim have a source and timestamp?
- [ ] Are facts separated from inferences/hypotheses?
- [ ] Do assumptions have owners and verification times?
- [ ] Are unknowns phrased as specific questions?
- [ ] Are scope/cohort/time window clear?
- [ ] Are request/attempt/logical operation/user distinguished?
- [ ] Are denominator/sample/coverage stated when using figures?
- [ ] Is no-data prevented from being treated as healthy?
- [ ] Are ETAs grounded; if none, is next update time still clear?
- [ ] Are mitigated/monitoring/recovered/resolved used accurately?
- [ ] Do recipients know what to do or avoid doing?
- [ ] Are sensitive data/secrets removed or protected?
- [ ] Does info match the source of truth?
- [ ] Is there a correction path if claims change?

### Post-Send Checklist

- [ ] Has the pinned/current summary been updated?
- [ ] Do support/leadership/technical audiences share the same facts?
- [ ] Do key unknowns have owners and next checks?
- [ ] Are decisions/approvals recorded in the decision log?
- [ ] Have recipients acknowledged actions where needed?
- [ ] Was the next update sent on time or rescheduled transparently?

## 30. Self-Check Exercises and Answers

### Exercise 1 — Fact or Hypothesis?

Dashboard shows provider latency rose at the same time checkout error rate rose. What type of information is “Provider is the cause”?

**Answer:** Hypothesis or preliminary inference, not a causal fact. Requires trace correlation, timing, and tests to verify.

### Exercise 2 — Rewrite an Absolute Claim

“No data was lost” while reconciliation is still incomplete. Rewrite.

**Sample Answer:** “No data loss recorded in checked sources; reconciliation for pending operations is still running so a final conclusion cannot yet be reached.”

### Exercise 3 — Specific Unknowns

“We don't know what is happening” is too broad. Name three specific unknowns for payment timeouts.

**Answer:** Whether provider captured timed-out requests; how many logical operations are pending/unknown; whether duplicate/missing payment effects exist.

### Exercise 4 — Assumption

The team provisionally assumes region B is unaffected because the dashboard has no alerts. What must be done?

**Answer:** Label it as an assumption, state the telemetry coverage gap, assign regional owner to check synthetics/RUM/SLIs, and set next check. Do not announce region B is healthy.

### Exercise 5 — Confidence

Should you write “90% sure it's cache” without a quantitative model?

**Answer:** No. State supporting evidence, limits, and next test using qualitative wording.

### Exercise 6 — Scope

Do 12,000 failed HTTP requests mean 12,000 users are affected?

**Answer:** No. One user can generate many requests; unique user/account or logical operation data is needed.

### Exercise 7 — ETA

The team knows rollback takes about 10 minutes, but recovery verification time is unknown. Can you say “service recovers in 10 minutes”?

**Answer:** No. Say rollback is expected to take 10 minutes; recovery needs separate verification and give next update time.

### Exercise 8 — No ETA

Write one update sentence when there is no recovery ETA.

**Sample Answer:** “No reliable recovery ETA yet. The team is capping outbound concurrency and reconciling pending payment operations. Next update at 10:30 UTC.”

### Exercise 9 — Conflicting Metrics

API success is 99% while RUM checkout completion drops. Which source should be trusted?

**Answer:** Do not immediately pick one. Check semantics, cohort, time window, and final business outcome; communicate that the two sources measure different steps.

### Exercise 10 — Correction

An earlier notice said only region A was affected; later region B is confirmed failing too. How to fix?

**Answer:** Post a clear correction stating the old claim, new evidence, current scope, unknowns, impact, and next update; notify teams that acted on the old claim.

### Exercise 11 — Mitigated or Recovered?

CPU returned to normal, yet backlog and unknown payments remain unreconciled. Appropriate status?

**Answer:** Mitigated or monitoring recovery, depending on user impact. Do not declare incident resolved yet.

### Exercise 12 — Root Cause

Rollback lowered error rate. Can you say rollback confirmed the root cause?

**Answer:** No. Rollback may simply be mitigation. Evidence of the fault mechanism and confirmatory tests are needed.

### Exercise 13 — Audience

Leadership needs a decision summary; engineers need trace details. Can two different messages be sent?

**Answer:** Depth can differ, but scope, facts, confidence, recovery status, and next update must stay consistent.

### Exercise 14 — Safe Action

Payment outcome is undetermined. Support asks whether to tell customers to pay again. How to reply?

**Answer:** Do not advise resubmitting before checking prior operations. Escalate pending/unknown cases per reconciliation runbook and explain this is a precaution, not a conclusion of duplicates.

### Exercise 15 — Hypothesis Dump

The team has 12 hypotheses. Send all 12 to the leadership channel?

**Answer:** No need. Summarize prioritized hypotheses, evidence, unknowns, and related decisions; keep details in the technical register.

### Exercise 16 — No-Data

Metrics have no samples in region C. Can you announce region C has no errors?

**Answer:** No. State telemetry is missing and region C is unverified.

### Exercise 17 — Assumption in Handoff

Outgoing shift assumed the provider did not capture timed-out requests. How should incoming shift receive this?

**Answer:** Preserve the assumption label, source, owner, verification time, and actions barred until concluded.

### Exercise 18 — Disagreement

SRE and Product agree on the numbers but disagree on whether to fail over. Is this a fact disagreement or risk-tolerance disagreement?

**Answer:** Risk-tolerance/decision disagreement. Compare options, residual risks, and involve the authorized decision owner.

### Exercise 19 — Security Uncertainty

No unauthorized access seen in current logs. Can you declare no breach?

**Answer:** No. State telemetry checked, coverage gaps, and ongoing security investigation.

### Exercise 20 — Updating Without Progress

Next update time arrives with no new root cause. Stay silent?

**Answer:** No. Update that no confirmed changes occurred, state current mitigation/impact, open unknowns, and next update time.

## 31. Conclusion

**Good communication of unknowns clearly distinguishes facts, inferences, hypotheses, assumptions, and open questions.** Every significant claim needs a source, timestamp, scope, and limits. Even without root cause or recovery ETA, you can clearly communicate user impact, containment, ongoing actions, owners, and the next update time.

Do not turn correlation into cause, requests into users, API success into business success, or mitigation into recovery. Use calibrated confidence language; manage assumptions/unknowns with owners and next checks; update as evidence evolves and publicly correct false prior claims. Different audiences may receive tailored detail, yet must share one source of truth and one state of certainty.

The goal is not to make the organization feel everything is understood. The goal is to help everyone **make sound decisions while unknowns remain**, keeping users and data safe while sustaining trust through honest, actionable, verifiable information.
