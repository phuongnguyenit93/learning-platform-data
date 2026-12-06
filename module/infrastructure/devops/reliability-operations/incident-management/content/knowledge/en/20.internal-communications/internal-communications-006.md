# Updating Severity, Impact Scope, and Active Mitigations

During an incident, conditions change continuously: the number of affected users may rise or fall, severity may be upgraded or downgraded, a mitigation measure may be tested without yet proving effective, and new data may refute initial hypotheses. Recipients need to know exactly what is confirmed at the time of the update, what remains unclear, what the team is doing, how well that measure is working, and when the next update will arrive.

This lesson belongs to the **Internal Communications** chapter of the **DEVOPS_INCIDENT_MANAGEMENT** module. It guides learners in building structured status updates that accurately reflect three axes: **severity**, **impact scope**, and **active mitigations**. Topics include distinguishing severity from impact and incident state; measuring scope by service, journey, region, tenant, and user group; describing technical/business/data impacts; reporting mitigations with evidence; managing known facts, unknowns, and confidence; synchronizing timestamps and data sources; selecting audiences, cadence, approvals, and corrections; along with update templates and practice exercises.

> **Principle:** Every status update is a timestamped snapshot of what the team knows and is doing. Clearly state current severity, verified scope, measures applied/tested, observed results, remaining risks, accountable owners, and next update milestone. Do not use a single phrase “investigating” in place of actionable information.

Severity levels, thresholds, times, and figures in this lesson are training examples. They do not replace your organization's severity matrix, SLOs, communication policies, customer/legal obligations, or approval authorities. Use data from the incident record, monitoring, and authorized owners; if evidence is missing, state clearly that it is unverified.

## 1. Three Information Axes Must Be Updated Separately

| Axis | Question to Answer | Example |
|---|---|---|
| **Severity** | How serious is the incident under policy? | SEV2, being confirmed by IC |
| **Impact scope** | Who/what is affected, where, and over what window? | Checkout in one region, subset of traffic |
| **Mitigation/status** | What is the team doing, what is the result, what is next? | Traffic capped; error rate dropping but not yet stable |

The three axes are related, yet none replaces the others. High severity alone does not tell how many customers are affected. Narrow impact does not prove low severity if payments, safety, security, or critical data are involved. An applied mitigation does not mean the service has recovered.

Every update should address all three axes, even when one axis has not changed. If severity stays the same, state “severity unchanged”; if scope is being verified, state what is known and unknown; if mitigation has no outcome yet, state it is being tested.

## 2. Distinguishing Severity, Impact, Priority, and Incident State

### 2.1. Severity

Severity is a policy classification of seriousness, typically considering disruption level, critical journeys, user count/scope, financial, data, security, safety impact, and recoverability. The Incident Commander or delegated role confirms severity.

### 2.2. Impact

Impact is a factual or clearly labeled estimated description of consequences: which service, which journey, which region/tenant, which users, when, and which functionality is affected. Impact can evolve as investigation uncovers more data.

### 2.3. Priority

Priority helps sequence work or backlogs. It does not replace severity. A remediation task may be high priority even after an incident is resolved; a high-severity incident does not mean every related task carries the same priority.

### 2.4. Incident State

State describes the response phase, such as investigating, mitigating, monitoring, resolved, or reopened. State is not a measure of severity. An incident can remain SEV1 during monitoring if major risk persists or recovery verification is incomplete under policy.

### 2.5. Phrasing to Avoid Confusion

| Misleading Phrasing | Clearer Phrasing |
|---|---|
| “SEV2 because 2 services are failing” | “SEV2 per impact on checkout journey; currently two services show symptoms” |
| “Lowered severity because traffic is low” | “Scope is currently smaller; IC is reassessing severity under policy” |
| “Mitigation done so incident resolved” | “Mitigation deployed; monitoring SLIs and verifying journeys before transitioning state” |
| “High priority so this is SEV1” | “Work item priority is high; incident severity is assessed separately” |

## 3. Determining Impact Scope Across Multiple Dimensions

A single aggregate number does not capture blast radius. Analyze at least these dimensions:

| Dimension | Question | Evidence |
|---|---|---|
| **Service/component** | Which component is failing or degraded? | Service map, alerts, logs, traces |
| **User journey** | Which user action cannot complete? | Synthetic tests, funnels, support |
| **Region/zone** | Which geographic area is affected? | Regional SLIs, routing, provider status |
| **Tenant/customer segment** | Which customer group is impacted? | Tenant metrics, entitlements, account signals |
| **Traffic share** | How many requests or sessions fail? | Request denominator, error ratio |
| **Time window** | Since when, and for how long? | Source timestamps, timeline |
| **Data domain** | Orders, payments, identity, files, or analytics affected? | Reconciliation, ledger, audit |
| **Functionality** | Read, write, search, login, or payment? | End-to-end journey tests |

Scope should be expressed across dimensions rather than just saying “some users.” Example: “Checkout writes are failing in region A; login and order history remain available; exact tenant count not yet determined.”

## 4. Measuring Scope with Meaningful Denominators

### 4.1. Always State Numerator and Denominator

“5,000 failed requests” does not convey impact without total requests. “10% failing traffic” needs time window, journey, and region. Include ratios alongside absolute numbers whenever possible.

Examples:

- 1,200 failed checkout requests out of 20,000 requests in 10 minutes;
- 6% of requests affected in region A;
- 2 of 5 regions showing symptoms;
- 34 tenants confirmed experiencing errors; full tenant list still being reconciled.

Do not add mismatched denominators or compare ratios across journeys of very different volumes without explanation.

### 4.2. Distinguish Requests from Users

One user can generate many requests; retries can push failed request counts above affected session or user counts. Do not call request counts “customer counts.” Without valid, safe identity-level aggregation, say “requests/transactions” instead of “customers.”

### 4.3. Distinguish Affected, Degraded, and Potentially Affected

- **Affected:** evidence that a journey or transaction is failing;
- **Degraded:** journey works, but latency/errors/features are constrained;
- **Potentially affected:** inside the plausible blast radius, unverified;
- **Not observed affected:** no impact seen in checked scope, which does not guarantee unaffected.

Include definitions in status updates when teams risk confusing them.

## 5. Describing Technical and Business Impact

### 5.1. Technical Impact

May include availability, latency, error rate, saturation, queue age, replication lag, dependency failures, data mismatch, and degraded mode. Pick metrics directly reflecting symptoms and journeys; avoid dumping dozens of indicators that obscure the picture.

### 5.2. Business Impact

State which user actions cannot complete, which transactions are slow or uncertain, pending orders, payments needing reconciliation, stale reports, or manual procedures in use. Do not convert impact into lost revenue without an approved method and reliable source.

### 5.3. Data Impact

Distinguish data unavailable, stale, missing, duplicate, inconsistent, and unknown. If the service returns while data reconciliation remains open, the status must report both states explicitly. Never use green health checks as proof of data completeness.

### 5.4. Security/Privacy Impact

If data exposure, unauthorized access, or tenant isolation issues are possible, communicate per security/privacy incident policy. Restrict detail by audience; do not put sensitive indicators or personal data in broad channels.

## 6. Certainty Levels of Information

### 6.1. Fact Classification

| Label | Meaning | Usage |
|---|---|---|
| **Confirmed** | Backed by evidence and owner/source verification | Can be stated as fact |
| **Observed** | Telemetry recorded, cause/coverage not yet confirmed | Describe exact source and timestamp |
| **Estimated** | Methodical estimate with error margin | Explicitly label as estimate |
| **Suspected** | Hypothesis under investigation | Do not write as conclusion |
| **Unknown** | Insufficient data | State method and owner verifying |
| **Rejected** | Hypothesis refuted by evidence | Record to avoid duplicate investigation |

### 6.2. Confidence Is Not Severity

Low confidence does not automatically raise or lower severity. However, uncertainty about data loss, security exposure, or blast radius can itself factor into severity under policy. State what is unknown and how uncertainty is being reduced.

### 6.3. Sample Phrasing

- “Confirmed…” only with source and verifier;
- “Monitoring shows…” when reporting observations;
- “Estimated…” when backed by a method;
- “Testing hypothesis…” when unconcluded;
- “Undetermined…” when evidence is missing;
- “Within checked scope, not observed…” instead of “no impact.”

## 7. Justified Severity Updates

### 7.1. When to Re-Evaluate

Re-evaluate when blast radius grows, a critical journey is affected, data/security impact emerges, a workaround stops working, service recovery lags behind expectations, or new evidence shifts risk.

### 7.2. Upgrading Severity

The status update must state:

- Previous and new severity;
- Time of change;
- New evidence or impact;
- Confirming person/role;
- Implications for response staffing, bridge, and cadence;
- Additional decisions or resources needed.

Do not merely flip the label from SEV2 to SEV1 without explaining why.

### 7.3. Downgrading Severity

Downgrading severity requires evidence of sustained impact reduction, verified critical journeys, assessed residual risk, and authorized approval per policy. A brief dip in error rate or a newly issued mitigation command is insufficient.

### 7.4. Do Not Rewrite History

Keep severity history in the timeline: value, timestamp, actor, reason, and evidence. Current status can state “currently SEV2, previously SEV1 from 10:14 to 10:42 UTC” so readers understand progression.

## 8. Reporting Active Mitigations

### 8.1. Every Mitigation Needs a Status

| Status | Meaning |
|---|---|
| **Proposed** | Under consideration, not yet approved/executed |
| **Approved** | Authorized for execution |
| **In progress** | Currently being deployed |
| **Applied** | Action has been executed |
| **Validating** | Measuring outcome and risk |
| **Effective** | Evidence shows goal achieved within defined scope |
| **Ineffective** | Did not achieve goal or worsened symptoms |
| **Rolled back** | Reverted |
| **Superseded** | Replaced by another measure |

Do not use “applied” as a synonym for “effective.” Finishing a command or deployment only proves the action was executed.

### 8.2. Structured Mitigation Description

Each mitigation entry should include:

- **Goal:** which symptom it reduces or impact it blocks;
- **Scope:** which service/region/tenant/journey;
- **Action:** what was or is being done;
- **Owner:** who is accountable;
- **Timing:** when started/completed;
- **Result:** which metrics/journeys changed;
- **Risk:** side effects or limitations;
- **Next step:** hold, expand, roll back, or try another option.

### 8.3. Distinguish Containment, Mitigation, Remediation, and Recovery

- **Containment:** limits blast radius or stops impact from spreading;
- **Mitigation:** reduces impact while the underlying cause may remain unresolved;
- **Remediation:** fixes the root cause or system weakness;
- **Recovery:** verifies journeys/data have returned to defined criteria.

A workaround may restore usability without eliminating the cause. Status updates should make clear which step is underway.

## 9. Reporting Outcomes with Evidence

Do not write “things are better” when metrics and scope can be stated:

- Error rate dropped from 18% to 3% over 10 minutes in region A;
- Checkout synthetic passes on canary, not yet opened to full traffic;
- Queue age dropped from 22 minutes to 8 minutes, backlog remains;
- Uncertain payments down to 7 transactions needing reconciliation;
- Latency p95 back within threshold, p99 still elevated;
- Support contacts falling in observation window, though data lags.

Always include measurement time, dashboard/query reference, scope, denominator, and sampling limits. If telemetry is stale or lacks coverage, state it explicitly.

## 10. Report Service State and Data State Separately

A service can recover while data recovery continues. Examples:

| Service State | Data State | Phrasing |
|---|---|---|
| Degraded | Recovering | Journey works with limits; data reconciliation continues |
| Restored with guardrails | Partially verified | Service open via canary; certain domains verified |
| Stable | Residual reconciliation | SLIs stable; remaining transactions/tenants need processing |
| Restored | Verified for defined scope | Service and data scope met defined criteria |
| Restored | Unknown/accepted risk | Service operating; unclear data subset managed separately |

Do not say “fully recovered” while data state remains unknown or residuals lack an owner/acceptance.

## 11. Identifying Internal Audiences

Internal groups need different levels of detail:

| Audience | Needs to Know | Avoid |
|---|---|---|
| Responders | Metrics, hypotheses, actions, owners, evidence, next decision | Generic status statements |
| Incident leadership | Severity, impact, business risk, resource/decision needs | Raw logs and unneeded details |
| Service/business owners | Journey, tenant/region scope, workarounds, residual risks | Unconfirmed speculation |
| Support/customer operations | What users see, approved guidance, escalation path | Internal speculation |
| Security/privacy/legal | Data exposure, access scope, evidence preservation, notification triggers | Spreading details to wrong audience |
| Executives | Business impact, status, mitigation, risks, requested decisions | Technical dump |

The same fact can be framed differently without changing its meaning. Responders need error rates and traces; leadership needs affected journeys and needed decisions.

## 12. Scannable, Concise Status Update Structure

An internal status update should typically order sections as:

1. **Header:** incident ID, severity, state, timestamp/timezone;
2. **Impact:** confirmed scope, estimates, and unknowns;
3. **Mitigation:** applied/in progress/validating and outcome;
4. **Risk:** residual impact, data/security concerns, workaround limits;
5. **Next actions:** action, owner, due/next checkpoint;
6. **Next update:** expected time and channel.

Put the latest changes first. If readers need the full timeline, link to the incident record instead of copying full history into every update.

## 13. Internal Status Update Template

```text
[10:45 UTC] INC-2026-042 | SEV2 | MITIGATING

Severity:
- Current: SEV2, unchanged since 10:32 UTC.
- IC review: no severity change at this update.

Impact:
- Confirmed: checkout requests in ap-southeast are degraded.
- Observed: 1,200 failures from 20,000 requests in the last 10 minutes.
- Not yet confirmed: exact affected tenant and customer count.
- Login and order history remain available in the tested scope.

Mitigation:
- Applied: traffic limited to the stable pool at 10:38 UTC.
- Validating: canary synthetic checkout and p95/p99 latency.
- Outcome: error ratio decreased from 18% to 3%; stability window is still running.

Risks / unknowns:
- Seven payment intents remain uncertain and are being reconciled.
- The latest deployment is a hypothesis, not a confirmed cause.

Next actions:
- Service lead: complete canary validation.
- Payments owner: reconcile uncertain intents.
- IC: reassess severity and scope at 11:00 UTC.

Next update: 11:00 UTC in the incident channel.
```

Numbers and timestamps in the template are fictional. In real incidents, replace them with verified evidence references and sources.

## 14. Leadership Update Template

```text
INC-2026-042 | SEV2 | 10:45 UTC

Business impact:
Checkout is degraded for a subset of traffic in one region. Other tested journeys remain available. The exact affected customer count is still being confirmed.

Response:
The team has limited traffic to a stable pool. Error ratio has decreased, and canary validation is ongoing.

Residual risk:
Seven payment intents remain under reconciliation. No conclusion about final payment outcomes has been made.

Decision needed:
No additional executive decision is requested at this time.

Next update: 11:00 UTC.
```

Leadership updates should state clearly when decisions, resources, or risk acceptance are needed. If no support is needed, state so explicitly to avoid leaving the impression that approval is pending.

## 15. Update Template for Support/Customer Operations

```text
[10:45 UTC] Checkout service update

Some checkout attempts in one region may fail or take longer than usual. Login and order history are currently available.

If a payment attempt timed out, please check its transaction status using the approved support procedure before asking the customer to retry.

The response team is applying a traffic mitigation and validating payment outcomes. The next internal update is scheduled for 11:00 UTC.
```

Support-facing text needs approved safe operational steps. Never ask customers to retry payments, resubmit forms, or perform actions with side effects when transaction status is unclear.

## 16. Cadence and Event-Driven Updates

### 16.1. Cadence by Severity and Audience

Organizations should define separate cadences by severity, incident type, and audience. For illustration: severe incidents have shorter update cycles than contained ones; leadership may receive milestone summaries; support/customer notices follow approved triggers.

Do not force a single interval for all incidents. Factor in rate of change, telemetry certainty, impact level, and ability to produce useful information.

### 16.2. Immediate Update Triggers

Send an update when:

- Severity increases/decreases;
- Blast radius expands/narrows significantly;
- A critical journey breaks or recovers;
- Mitigation is applied, fails, or is rolled back;
- Data/security impact is confirmed;
- Residual risk or workaround changes;
- Leadership decision/resources are needed;
- Incident moves to monitoring, resolved, or reopened.

### 16.3. When Nothing Changed

If a scheduled update arrives without major changes, still confirm current status, what is being checked, owners, and next update time. Avoid resending the exact previous text; state what additional verification occurred.

## 17. Approvals, Corrections, and Version History

### 17.1. Approval Rights

The Incident Commander confirms severity/state within delegated authority. Technical/service/data owners confirm evidence within their scope. Communications, support, legal, security, or business approvers review content by audience and policy.

Not every internal responder update needs senior approval; not every external statement can be published automatically.

### 17.2. Transparent Corrections

If a previous status update contained wrong numbers, scope, or mitigation status:

1. Issue a clear correction;
2. State which prior statement is superseded;
3. Provide verified values and sources;
4. Record timestamp, verifier, and impact on prior decisions;
5. Update the incident record/timeline.

Do not silently edit published updates if recipients may have acted on the old text.

### 17.3. Versioning

Every update should carry sequence/version, as-of time, author/automation identity, audience, approval state, and a reference to the facts snapshot. Preserve history so the postmortem can reconstruct what the team knew at each point.

## 18. Language and Formatting

- Write short sentences with concrete verbs;
- Put impact and status up front;
- Use numbers with units, denominators, and time windows;
- Distinguish confirmed, estimated, suspected, and unknown;
- Use UTC or explicitly labeled timezones;
- Avoid “fixed” when only a workaround was applied;
- Avoid “no impact” when coverage is insufficient;
- Avoid blame, speculating on causes, or ungrounded recovery promises;
- Explain acronyms for non-specialist audiences;
- Link dashboards/runbooks/evidence instead of pasting sensitive logs into chat.

## 19. Common Communication Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Reporting severity only, no impact | Readers don't know who is affected | Add service/journey/region/tenant and time window |
| Reporting impact without uncertainty | Estimates are taken as facts | Label confirmed/estimated/unknown |
| Reporting mitigation as recovery | False expectations and premature closure | Separate applied, validating, and effective |
| Using request count as customer count | Exaggerates/misjudges impact | State exact units and denominators |
| Not updating when severity changes | Leadership and responders use two levels | Record severity history and actor |
| Using stale dashboards | False recovery reporting | State last sample and telemetry freshness |
| Sending raw technical details only | Audience doesn't know what to do | Translate into impact, risk, decisions, and next steps |
| Missing next update time | Recipients keep asking for status | State next update milestone |
| Silently editing old status | Loss of audit trail and trust | Send versioned correction |
| Missing owners | No one accountable for verifying | Attach role/team and checkpoint |

## 20. Cross-Team Information Management

### 20.1. One Source of Truth

The incident record is the authoritative source for severity history, state, timeline, and decision log. Dashboards/telemetry are the source for metrics; business/data owners verify business state; the work management system tracks remediation progress. Status updates synthesize these sources without replacing them.

### 20.2. Shift Handoff

At shift change, summarize:

- Severity/state and rationale;
- Verified impact and unknowns;
- Running mitigations, results, and stop conditions;
- Approved decisions;
- Actions, owners, deadlines;
- Next update due;
- Evidence links and dashboard freshness;
- Escalation/reopen conditions.

Incoming recipients must confirm ownership. Never just drop a channel link and treat handoff as complete.

### 20.3. When Team Figures Differ

If dashboards, support, and business owners report different numbers, record sources, time windows, methods, and confidence. Merge only when definitions match. Escalate data discrepancies affecting decisions; do not mechanically pick the largest or newest figure.

## 21. Pseudocode for Controlled Status Update Generation

```text
incident = load_authoritative_incident(incident_id)

severity = read_confirmed_severity_and_history(incident)
impact = collect_scoped_impact_by_service_region_journey(incident)
mitigation = collect_actions_and_validation_results(incident)

facts = attach_source_timestamp_and_confidence(
    severity,
    impact,
    mitigation
)

unknowns = identify_unverified_scope_and_outcomes(facts)
audience = resolve_audience_policy(incident.classification)

draft = render_status_template(
    incident,
    facts,
    unknowns,
    audience
)

validate_no_unsupported_claims(draft)
validate_redaction_and_audience(draft)
validate_next_update_and_owners(draft)

if audience.requires_approval:
    save_as_pending_approval(draft)
else:
    publish_under_authorized_role(draft)

append_update_version_and_evidence_reference(incident, draft)
```

Pseudocode illustrates logic, not production code. Real implementations require timeouts, retries, idempotency, approval enforcement, auditing, and handling unavailable fact sources.

## 22. Metrics for Status Communication Quality

| Metric | Meaning | Interpretation |
|---|---|---|
| **Update timeliness** | Proportion of updates meeting cadence | Separate useful updates from noise |
| **Impact coverage** | Proportion of updates with required scope dimensions | By service tier/journey |
| **Evidence traceability** | Proportion of facts with source/time/reference | Exclude generic out-of-scope links |
| **Severity change latency** | Time to reflect confirmed severity change | Measure from decision to notice |
| **Mitigation outcome coverage** | Proportion of mitigations with status and outcome | Separate applied/effective |
| **Unknown ownership coverage** | Proportion of unknowns with owner and next checkpoint | Reduce investigation gaps |
| **Correction rate** | Proportion of updates needing factual correction | Classify root causes |
| **Audience appropriateness** | Proportion of updates matching audience/classification | Watch for oversharing |
| **Next-update adherence** | Proportion meeting next-update deadline | Discourage unrealistic promises |
| **Reader actionability** | Whether recipients understood needed decisions/actions | Gather post-incident feedback |

Do not optimize by sending more updates. The goal is accurate, timely, audience-fit information that enables action.

## 23. Eight Practice Scenarios

### Scenario A — Severity Unchanged While Impact Expands

**Observation:** SEV2 unchanged, yet an additional region shows checkout degradation.

**Update:** Keep current severity until IC assesses; state new region, traffic share, timestamp, and verifying owner. Do not infer severity automatically from region count.

### Scenario B — Severity Upgraded

**Observation:** Uncertain payment intents are growing with duplicate capture risk.

**Update:** Record before/after severity, evidence, IC approver, financial/data impact, additional roles paged, and new cadence.

### Scenario C — Mitigation Applied but Not Yet Effective

**Observation:** Traffic shifted to stable pool; error ratio dropped, yet synthetic journey still fails.

**Update:** Mitigation status is validating; report improved metric and failing journey; do not call service recovered.

### Scenario D — Failed Request Count Mistaken for Customer Count

**Observation:** Dashboard shows 8,000 failed requests; leadership draft wrote 8,000 customers.

**Update:** Issue correction stating request count and denominator; customer count remains unknown until valid aggregation is available.

### Scenario E — Data Recovery Incomplete

**Observation:** API is green, yet 12 payment transactions need reconciliation.

**Update:** Separate service state and data state; report transaction count, owner, next checkpoint, and approved support guidance.

### Scenario F — Dashboard Stale

**Observation:** Error graph is flat, but last sample is old.

**Update:** Mark telemetry stale, use alternative sources to verify; do not use a flat graph as proof of recovery.

### Scenario G — Deployment Hypothesis Rejected

**Observation:** Rollout occurred near incident onset, yet traces show dependency DNS is the symptom path.

**Update:** Mark deployment hypothesis rejected with evidence; continue checking dependency; do not blame the release team.

### Scenario H — Cadence Reached with No Change

**Observation:** 15 minutes passed; mitigation is still running with no new results.

**Update:** State current status, what is being verified, owner, why no result yet, and next update time. Do not reuse old text without updating as-of time.

## 24. Drills and Postmortems

### 24.1. Six Tabletop Exercises

**Exercise A — Scope expands by region.** Team updates impact dimensions and decides whether severity review is needed.

**Exercise B — Ineffective mitigation.** Team distinguishes applied from effective, states stop conditions and next options.

**Exercise C — Unknown payment outcomes.** Team reports data risk, owner, and safe support guidance.

**Exercise D — Severity downgrade.** Team determines evidence, stability window, approver, and preserving severity history.

**Exercise E — Leadership and responders need different detail.** Team writes two updates from the same facts without changing meaning.

**Exercise F — Stale dashboard.** Team corrects status, states telemetry gap, and picks substitute evidence.

### 24.2. Postmortem Questions

- Was severity confirmed under policy with preserved history?
- Did impact include numerator/denominator, time window, and scope dimensions?
- Were requests, transactions, sessions, and customers confused?
- Were known facts, estimates, hypotheses, and unknowns separated?
- Did mitigations show applied/validating/effective states with evidence?
- Was service recovery confused with data recovery?
- Did status updates have next actions, owners, and next update times?
- Were audiences and approvals appropriate for classification?
- Were corrections transparent and versioned?
- Were dashboard freshness and telemetry gaps disclosed?
- Did handoffs have explicit receiver confirmation?
- Were update quality, traceability, and actionability measured?

Improvement actions should have owners, deadlines, and acceptance criteria: severity communication policy, impact taxonomy, metric definitions, status templates, source-of-truth mapping, mitigation state model, approval workflow, correction process, and regular tabletops. Focus on improving communication and data systems, not blaming individuals.

## 25. Checklist for Every Status Update

- [ ] Incident ID, severity, state, and as-of timestamp/timezone present.
- [ ] Current severity confirmed; changes include reason, actor, and evidence.
- [ ] Impact states service, journey, region, tenant/segment, and time window as appropriate.
- [ ] Figures include numerator/denominator, unit, and source.
- [ ] Requests, transactions, sessions, and customers are distinguished.
- [ ] Confirmed, observed, estimated, suspected, and unknown are labeled.
- [ ] Unknowns have owners and checkpoints.
- [ ] Mitigation states goal, scope, owner, and status.
- [ ] Applied is separated from validating and effective.
- [ ] Results include metric/journey evidence and freshness.
- [ ] Service state and data state are reported separately when needed.
- [ ] Residual risks, workaround limits, and stop conditions are stated.
- [ ] Next actions have owners and due/checkpoints.
- [ ] Next update time is recorded.
- [ ] Audience/classification and approvals are appropriate.
- [ ] No unverified claims of recovery/root cause/customer impact.
- [ ] Dashboard/evidence links match scope and access controls.
- [ ] Corrections are sent when old info was wrong or changed materially.
- [ ] Timeline and severity history are stored in the incident record.
- [ ] Handoffs have receivers and clear ownership.

**Key Takeaway:** A good status update answers three questions at the same timestamp: **how severe the incident is, what scope is affected, and what measures the team is applying with what outcome**. Cite evidence, separate facts from unknowns, attach owners and next steps, and adjust detail to the audience. Accurate communication enables the organization to coordinate and decide without exaggerating, concealing, or turning hypotheses into truth.
