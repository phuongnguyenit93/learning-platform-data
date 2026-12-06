# Running Review Meetings with Open Findings and Conditional Decisions

An Operational Readiness Review (ORR) is not merely a meeting to read through a checklist. It is a structured review where teams present evidence of service operability, surface unmet requirements, assess residual risks, and issue go-live decisions under proper authority. When open findings remain, the ORR must help decision-makers understand precisely what failed or remains unproven, potential consequences, existing controls, and what conditions permit a bounded deployment.

A quality ORR starts before the meeting: scope is locked, the evidence pack is prepared, owners verify data, reviewers read ahead, and the decision authority is designated. During the session, the facilitator guides discussion by capability and risk, probes evidence, separates facts from assumptions, resolves disagreements, and logs decisions. Afterward, actions receive owners, deadlines, acceptance criteria, verification, and escalation; conditional go decisions specify guardrails, stop triggers, rollout scope, and expiration dates.

In the DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS module, the ORR governs production launch decisions and operational handovers. The service owner owns overall readiness; technical owners supply evidence; operations/SRE validate operability and recovery; security/data/business owners assess their domains; and the decision authority decides within organizationally approved risk tolerances. A meeting cannot turn an unproven capability into a pass merely through consensus.

## 1. Outcomes Required from an ORR Meeting

By the end of the review, the group needs concrete outputs:

- Confirmed service, release, environment, region, tenant, and capability scope.
- Readiness criteria evaluated against available evidence.
- Verified, classified findings mapped to affected requirements/controls.
- Clearly stated residual risks, uncertainties, assumptions, and exceptions.
- Pre-go-live actions separated cleanly from post-go-live actions.
- Conditional-go guardrails, rollout scope, stop triggers, and stop authorities defined where applicable.
- Decision authority issues GO, CONDITIONAL GO, NO-GO, or DEFER/HOLD per policy.
- Decision rationale, evidence references, dissents, and conditions logged.
- Owners, deadlines, verification methods, and checkpoints assigned.
- Post-decision handover and communication owners named.

Never set "close every ticket during the meeting" as the goal. The goal is an honest, defensible, auditable decision.

## 2. Distinguishing ORR from Status and Approval Meetings

| Meeting type | Core question | Output |
|---|---|---|
| Status meeting | Where is the work and is it late? | Progress and blockers |
| Design review | Does the design meet requirements? | Feedback and design decisions |
| Test review | Did test results meet criteria? | Test outcomes and defects |
| Change approval | Is the change permitted within this window? | Change authorization |
| ORR | Can the service operate safely with sufficient evidence to go live? | Readiness recommendation, risk decision, go/no-go |
| Handover review | Can the receiving team operate and take accountability? | Acceptance and ownership transfer |

An approved change ticket does not prove service readiness. Passing test suites do not prove on-call, vendor escalation, restore, and incident response are ready. The ORR integrates those views to assess end-to-end operational capability.

## 3. Defining Review Scope and Conditions

Before sending calendar invites, document:

- Service name and service ID.
- Release/version or artifact digest.
- Environment, region, cluster, and tenant.
- Capabilities/business journeys entering production.
- Upstream/downstream dependencies.
- Deployment/cutover strategy.
- Target go-live time and maintenance windows.
- Service tier/criticality and business impact.
- Applicable readiness criteria.
- Excluded items and rationale.

### Avoiding Vague Scope

"Platform ORR" can span multiple services and disparate owners. Scope reviews by service/capability and combine them only when dependencies, evidence, and decision authority genuinely align.

For phased rollouts, state which phase the ORR covers. A conditional go for internal tenants never automatically authorizes launching to all customers or additional regions.

## 4. Assigning Roles in the Review Meeting

Effective ORRs require preparers, evaluators, facilitators, and decision-makers. Roles may overlap on smaller services, provided accountabilities stay clear.

| Role | Pre-meeting responsibility | In-meeting responsibility |
|---|---|---|
| ORR Chair | Confirm scope, agenda, and authority | Drive review and ensure criteria-based decisions |
| Facilitator | Prepare probing questions and review flow | Keep focus on topic and clarify findings |
| Service Owner | Assemble readiness and risk summary | Present status, proposals, and own follow-ups |
| Technical Lead | Prepare architecture/test/deployment evidence | Explain technical behaviors and mitigations |
| SRE/Operations Lead | Prepare SLI/SLO, monitoring, runbook, on-call, and recovery evidence | Confirm operability, response, and handover |
| Security/IAM | Prepare access, threat/control, and security evidence | Assess security risks and mandatory requirements |
| Data/Database Owner | Prepare backup, restore, migration, and integrity evidence | Confirm data correctness and recovery |
| Business Owner/SME | Identify critical journeys and business acceptance | Assess impact and accept business changes |
| Vendor Coordinator | Prepare entitlements, support contacts, and dependency evidence | Confirm support paths and external obligations |
| Independent Reviewer | Pre-read evidence and note questions | Challenge assumptions and test completeness |
| Scribe | Prepare decision/action log | Record findings, decisions, rationale, owners, deadlines |
| Decision Authority | Read risk summary and policy thresholds | Issue decision within authorized scope |

The person implementing remediation should not be the sole verifier for critical actions. For high risks, separate verification owners from implementers.

### Pre-Define Decision Authority

The Service Owner can recommend a path, yet is not automatically authorized to accept all residual risks. Security, privacy, data, legal, or executive authorities may hold sign-off power depending on risk type and severity. If the authorized decision-maker is absent without a valid delegate, never treat the facilitator as the decision-maker.

## 5. Preparing the Evidence Pack

An evidence pack gives reviewers the documents and links needed to understand the service and verify claims without wasting meeting time on basic facts.

### Recommended Components

| Group | Typical evidence |
|---|---|
| Service ownership | Service profile, owners, support hours, escalations |
| Architecture/dependencies | Architecture diagrams, data flows, dependency inventory |
| Quality objectives | SLIs/SLOs, error budgets, service tier, RTO/RPO |
| Capacity/performance | Load tests, traffic forecasts, headroom, quotas |
| Deployment/release | Release plans, artifacts/versions, change records |
| Data | Data classification, migration/reconciliation, backup/restore |
| Security/access | Threat/control reviews, IAM evidence, secret/certificate handling |
| Observability | Dashboards, metrics, logs/traces, alert tests and routing |
| Incident readiness | On-call schedules, incident roles, exercises, communications |
| Runbooks | Operational, troubleshooting, failover, rollback procedures |
| Vendor/integrations | Support entitlements, contacts, SLA/contract dependencies |
| E2E validation | Startup/shutdown/restart/network failure tests and business flows |
| Risks/actions | Finding register, residual risks, exceptions, remediation plans |
| Handover | Receiving owners, training, access, open action acceptance |

### Evidence Index

Each artifact needs:
- Evidence ID.
- Name and description.
- Related readiness/control domain.
- Service/version/environment/region.
- Timestamp and timezone.
- Owner/source.
- Access-controlled link.
- Status: current, superseded, draft, or pending.
- Limitations/assumptions if any.

Exclude secrets, tokens, private keys, raw customer payloads, and unnecessary sensitive data. Link to controlled repositories and verify reviewer access ahead of time.

## 6. Pre-Read Requirements and Lead Time

Distribute the evidence pack early enough for reviewers to inspect materials thoroughly. Exact lead times vary with complexity, yet critical documents should never drop right before the meeting alongside demands for an immediate go decision.

### Questions the Pre-Read Must Answer

- What does the service do and who owns it?
- What release scope is under review?
- Which critical journeys must work?
- What are the SLIs/SLOs and service tier?
- What are the main dependencies and failure modes?
- What evidence proves each capability?
- What open findings/risks remain?
- What exceptions or assumptions exist?
- What decision is requested?
- What conditions are mandatory before go-live?

### Handling Missing Pre-Read Materials

If critical evidence is absent:
- Record missing artifacts and owners.
- Decide whether remaining domains can still be assessed independently.
- Issue DEFER/HOLD for missing items impacting the decision.
- Never let verbal claims substitute for missing evidence.
- Schedule a follow-up session once evidence arrives.

Never drag out the meeting to compensate for missing prep if reviewers lack time to inspect evidence properly.

## 7. Designing Time-Boxed Agendas with Clear Outputs

Agendas must preserve time for evidence, findings, and decisions. Example 90-minute ORR:

| Duration | Topic | Lead | Output |
|---|---|---|---|
| 0–5 min | Objectives, scope, decision authority, ground rules | Chair | Confirmed scope/authority |
| 5–15 min | Service profile, architecture, critical journeys | Service Owner/Technical Lead | Shared context |
| 15–30 min | SLIs/SLOs, capacity, monitoring, alerting | SRE/Operations | Quality/observability assessment |
| 30–45 min | Security, data, backup/restore, dependencies | Security/Data/Platform | Control/recovery assessment |
| 45–60 min | Incident readiness, on-call, runbooks, handover | Operations/Support | Operational capability assessment |
| 60–75 min | Findings, residual risks, exceptions, actions | Facilitator/Owners | Risk/action disposition |
| 75–85 min | Recommendation and go-live conditions | Service Owner/Chair | Decision proposal |
| 85–90 min | Decision, owners, deadlines, next checkpoint | Decision Authority/Scribe | Complete decision log |

Critical or dependency-heavy services need longer sessions or prior domain pre-reviews. Never cram everything into 90 minutes at the cost of skipping proper evidence checks.

## 8. Facilitation Rules and Probing Questions

Facilitators anchor discussion in evidence and criteria using concrete questions:

- Which requirement is being proven?
- Which artifact shows the result?
- Which version/environment produced this evidence?
- Does it represent production workloads adequately?
- Who verified the result?
- If this control fails, what does the operator do?
- What is the user/business impact?
- Is there a verified workaround?
- What remains unknown?
- Who holds authority to accept the residual risk?
- What criteria permit proceeding or force stopping?

### Separating Facts, Assumptions, and Opinions

- **Fact:** backed by evidence.
- **Assumption:** presumed true but unverified.
- **Opinion:** personal judgment or past intuition.
- **Decision:** formal conclusion by an authorized role against criteria.

A specialist claiming "we have never seen this fail" does not prove a failure mode cannot happen. Ten green minutes on a dashboard do not prove long-term SLO compliance. Facilitators must demand evidence or log uncertainty explicitly.

### Resolving Disagreements

When teams disagree:
1. State the exact question and criterion in dispute.
2. Place relevant evidence under the same scope, version, and time window.
3. Separate facts from interpretation.
4. Identify what extra test, reviewer, or authority is needed.
5. Record dissent if disagreement persists.
6. Hold the decision if evidence or approval authority is missing.

Never substitute majority voting for policy or risk authority.

## 9. Assessing Capability Instead of Documentation Alone

Documentation can look complete while operational capability fails. For every critical capability, the ORR must inspect execution evidence.

| Capability | Assessment question | Strong evidence |
|---|---|---|
| Ownership | Are primary and backup owners clear? | Service catalog, accepted RACI, on-call roster |
| Monitoring | Does it detect symptoms and impact? | Alert tests, dashboards, synthetic results |
| Incident response | Can teams intake, command, and resolve? | Tabletops/game days, paging delivery, incident logs |
| Recovery | Can restore/failover hit targets? | Restore drills, measured RTO/RPO |
| Capacity | Can it handle traffic and failure modes? | Load tests, headroom, quota checks |
| Security | Are access and controls enforced? | IAM audits, negative tests, security reviews |
| Data integrity | Does data stay right across migrations/retries? | Reconciliation, invariant tests, audits |
| Release/rollback | Can teams deploy and stop safely? | Rehearsals, rollback evidence, decision gates |
| Support/vendor | Can teams escalate when needed? | Verified contacts, entitlements, case drills |
| Handover | Can operations run independently? | Walkthroughs, access tests, receiver acceptance |

For critical capabilities, policies or runbooks alone are never enough; require tests, drills, audits, or equivalent verification.

## 10. Classifying Findings During the Review

Use a consistent taxonomy so every participant shares the same understanding.

| Category | Meaning | What to record |
|---|---|---|
| Finding/observation | Observed discrepancy from evidence or review | Expected, observed, source |
| Gap/nonconformity | Criterion unmet | Requirement/control and deviation |
| Issue/defect | Active or historical fault | Symptom, impact, status |
| Risk | Potential consequence if conditions materialize | Cause–event–impact |
| Residual risk | Risk remaining after controls | Controls, remaining exposure |
| Assumption | Unproven premise | Owner, verification method |
| Exception/waiver | Requested deviation approval | Scope, rationale, expiry, approver |
| Blocker/dependency | Condition preventing readiness or verification | Dependency owner and deadline |
| Accepted risk | Validly approved residual risk | Approval, guardrails, expiry |

One finding can spawn multiple actions and risks. Never lump distinct root causes into one vague ticket lacking acceptance criteria.

### Finding Structure

- ID and title.
- Requirement/control.
- Expected state.
- Observed state.
- Evidence reference.
- Service/version/environment/scope.
- Impact and risk statement.
- Severity/priority and rationale.
- Owner.
- Action, deadline, and dependencies.
- Acceptance criteria.
- Verification owner.
- Status and linked risks/exceptions.

## 11. Assessing Severity and Readiness Impact

Base severity on consequences, never on ease of fix or launch schedule pressure.

Evaluate:
- Availability and business continuity.
- Data integrity, loss, and duplicate side effects.
- Security/privacy and privileged access.
- RTO/RPO and recovery capability.
- Blast radius across tenants/regions/services.
- Detectability and response latency.
- Verified workarounds.
- Dependency concentration.
- Uncertainty and evidence quality.
- Post-go-live exposure duration.

### Reference Severities

| Level | Interpretation | Examples |
|---|---|---|
| Critical | Risks compromise, severe data loss, wide outage, or unrecoverability | No way to restore vital data; exposed production credentials |
| High | Impacts core capabilities, prolongs incidents, or breaches recovery targets | No paging fallback; unverified critical rollback |
| Medium | Bounded scope with verified safe workaround | Dashboard missing a dimension while an alternate query works |
| Low | Minor impact; does not corrupt critical operations | Inconsistent doc labels |

Follow organizational risk taxonomies where defined. Never downgrade severity just to secure a GO.

## 12. Four-State Readiness Scoring

A clear four-state scale keeps reviews consistent:

- **PASS:** criterion met with sufficient evidence.
- **PARTIAL:** partially met with specific gaps remaining.
- **FAIL:** criterion unmet or risk breaches tolerance.
- **NOT VERIFIED:** insufficient evidence to conclude.

Never equate `NOT VERIFIED` with `PASS`. Unproven capabilities represent major risks—especially around backup/restore, incident paging, rollback, data integrity, and security.

`NOT APPLICABLE` may be added with documented rationale and reviewer approval; never abuse N/A to skip hard-to-test capabilities.

## 13. Handling Findings Live in the Meeting

Not every finding gets fixed in the room. The goal is classifying it and deciding the next step.

### Live ORR Triage

1. Confirm the finding has evidence and matches scope.
2. Link the affected requirement/control.
3. Classify as gap, issue, risk, assumption, or blocker.
4. Assess severity and readiness impact.
5. Determine whether it can close before the gate.
6. If not, define risk treatment or acceptance path.
7. Assign an owner and verification owner.
8. Set a deadline and checkpoint.
9. Record disposition: open, hold, accepted, deferred, or closed post-verification.

### When Further Investigation Is Required

Log unanswered questions, required evidence, investigative owners, and due dates. If questions touch critical capabilities, the disposition must remain `NOT VERIFIED` or `HOLD` until evidence arrives. Never turn "we'll check later" into an open-ended go-live condition without a deadline.

## 14. Distinguishing Remediation, Mitigation, and Risk Acceptance

| Treatment | Meaning | Example |
|---|---|---|
| Remediation | Eliminate the gap or root cause | Fix alert routing and retest paging |
| Mitigation | Reduce likelihood/impact while gap remains | Limit rollout cohort and boost on-call staffing |
| Compensating control | Verified substitute control | Manual reconciliation every 30 min with owner and threshold |
| Risk acceptance | Authorized acceptance of residual risk | Accept missing secondary dashboard for a bounded term |
| Defer/hold | Pause decision or launch | Wait for restore drill before opening gate |

A workaround qualifies as a compensating control only with evidence that it meaningfully cuts risk, plus an owner, cadence, limits, and expiry. Risk acceptance never overrides legal mandates or non-waivable security controls.

## 15. Conditions for Issuing CONDITIONAL GO

Conditional go fits only when critical capabilities pass, residual risks sit within tolerance, and deployment bounds are enforceable. It is never a trick to rename NO-GO and protect a launch date.

### Minimum Criteria

- Zero unresolved Critical risks lacking authorized acceptance.
- Zero bypassed mandatory security/privacy/legal controls.
- Critical journeys verified.
- Incident ownership, paging, and escalation working.
- Monitoring/SLIs adequate to detect stop conditions.
- Backup/restore or recovery satisfies service tier demands.
- Data integrity and rollback boundaries understood.
- Workarounds/compensating controls tested and owned.
- Rollout can be bounded or halted safely.
- Decision authority explicitly approves scope, conditions, and duration.

If a mandatory capability is missing or blast radius cannot be bounded, conditional go is inappropriate.

### Required Contents of a Conditional Go

A conditional go decision must state:

1. Permitted service, version, environment, and scope.
2. Permitted tenants/regions/features/traffic cohorts.
3. Features or workflows disabled/restricted.
4. Residual risks and linked findings.
5. Guardrail metrics and thresholds.
6. Observation windows and sample minimums.
7. Primary/secondary on-call and decision authority.
8. Stop/rollback triggers.
9. Actions, owners, deadlines, and acceptance criteria.
10. Review/expiry dates.
11. Conditions to expand scope.
12. Conditions causing automatic expiration or reversion to HOLD.

Never write "conditional go, keep watching" without these fields.

## 16. When to Decide NO-GO or DEFER/HOLD

### NO-GO

Applies when evidence shows unsafe conditions or risk past tolerance, such as:
- Broken data migration/reconciliation.
- Uncontained credential or access compromise.
- Critical dependency lacking fallbacks and missing availability needs.
- Broken incident paging.
- Failing mandatory restore capability.
- Unsafe rollback once new writes land.
- Insufficient capacity without traffic-capping ability.
- Unmet mandatory security/privacy controls.

### DEFER/HOLD

Applies when insufficient basis exists to decide:
- Critical evidence missing.
- Required owners/decision authority absent.
- Test results mismatch target version/environment.
- Scope or dependencies unclear.
- Reviewers lack artifact access.
- Key assumptions unverified.

NO-GO states current readiness fails. DEFER/HOLD states information or authority is insufficient to decide. Both halt go-live until resolved.

## 17. Building Guardrails and Stop Triggers

Guardrails turn conditional-go rules into observable runtime signals.

Every guardrail requires:
- Metric/SLI or business signal.
- Query/source and owner.
- Threshold or burn-rate limit.
- Evaluation window and sample size.
- Baseline comparison.
- Alert route and severity.
- Action upon breach.
- Person authorized to stop rollout.
- Resume criteria.
- Evidence and review cadence.

Examples:
- Payment success rate stays above approved threshold across two consecutive windows.
- p95 latency stays inside limits under representative load.
- Queue oldest age does not climb past thresholds.
- Zero duplicate transactions or reconciliation mismatches.
- Paging tests and on-call acknowledgements pass.
- Zero mandatory hold-level security alerts.

Thresholds must reflect SLOs, business requirements, and baselines. Never copy example values to production without assessing traffic and tier.

### Stop Triggers Demand Concrete Actions

When guardrails breach:
1. Halt traffic/rollout expansion.
2. Notify stop authority.
3. Hold or shrink scope per plan.
4. Trigger incident/rollback/contingencies if needed.
5. Capture evidence and notify stakeholders.
6. Resume only after verifying criteria and securing authority approval.

## 18. Decision Logs and ORR Minutes

Minutes must let non-attendees understand exactly why the decision was made.

### Required Fields

- Meeting ID, date, time, and timezone.
- Chair, facilitator, scribe, and attendees.
- Service/release/scope.
- Evidence pack version.
- Readiness criteria and statuses.
- Findings/risks/exceptions discussed.
- Notable opinions/dissents.
- Recommendations from Service Owner and reviewers.
- Decision: GO, CONDITIONAL GO, NO-GO, or DEFER/HOLD.
- Decision authority and rationale.
- Guardrails/conditions/expiry.
- Action owners, deadlines, acceptance criteria.
- Next checkpoint and communications.
- Evidence links and approval records.

### Recording Dissent

If a reviewer objects over an unproven control, document their objection, cited evidence, and official response. Never scrub dissent just because the decision authority went another way; post-incident reviews and audits need that context.

### Decision Record Template

~~~yaml
orr_decision:
  id: ORR-ORDER-2026-004
  service: order-service
  release: "2026.12.1"
  scope:
    environment: production
    rollout: internal-and-5-percent-tenant-cohort
  meeting_at: "2026-12-01T10:00:00+07:00"
  recommendation: conditional-go
  decision: conditional-go
  authority: production-readiness-board
  rationale: "Critical capabilities pass; one medium observability gap is controlled by a verified manual check."
  open_findings:
    - id: ORR-F-017
      severity: medium
      owner: sre-owner
      due_date: "2026-12-08"
  guardrails:
    - metric: order_success_rate
      threshold: "meets approved SLO"
      owner: primary-oncall
    - metric: reconciliation_mismatch
      threshold: "0 unexplained mismatch"
      owner: data-oncall
  stop_triggers:
    - "Any unexplained duplicate or missing order"
    - "Critical paging failure"
    - "Approved SLI guardrail breached"
  expiry_at: "2026-12-08T18:00:00+07:00"
  next_review: "2026-12-05T10:00:00+07:00"
  evidence:
    - "evidence://orr/order-service/2026-12-01"
~~~

This structure is illustrative. Pull thresholds, authorities, IDs, and links from real systems. Never include secrets or personal data in decision records.

## 19. Post-ORR Action Register

Every finding needs an actionable, verifiable follow-up item.

| Field | Requirement |
|---|---|
| Action ID | Unique and linked to finding/risk |
| Description | Verb + object + outcome |
| Accountable owner | Single responsible person/role |
| Contributors | Supporting teams |
| Due date | Completion date |
| Milestones | Intermediate dates and dependencies |
| Acceptance criteria | Measurable pass conditions |
| Verification owner | Independent checker |
| Evidence required | Tests, logs, approvals, or reports |
| Risk treatment | Remediate, mitigate, accept |
| Status | Planned, in progress, blocked, ready for verification, verified |
| Escalation | Recipient on delay or failure |
| Expiry/review | Where risk acceptance/exception applies |

### Definition of Done

- Ticket implementation Done does not mean action Verified.
- Updated docs do not mean operators can execute them.
- Configured alerts do not mean paging delivery works.
- Successful backup jobs do not mean restores pass.
- Healthy service pods do not mean business reconciliation is accurate.

Close actions only after acceptance criteria pass and evidence is reviewed.

## 20. Coordinating Follow-Up and Escalation

Post-ORR, the Service Owner maintains the action register and reports status regularly.

Escalate when:
- Owners decline or ignore accountability.
- Critical/High actions slip.
- Guardrails lack active monitors.
- Risk acceptances near expiry.
- Workarounds lose effectiveness.
- Retest evidence fails.
- Scope or dependencies shift.
- Live incidents alter risk profiles.
- Conditional-go terms are breached.

### Checkpoints

Conditional go often requires checkpoints:
- Before expanding to the next cohort.
- After a set observation window.
- After enough sample business transactions finish.
- Upon completing key actions.
- Before condition expiry.
- Final acceptance entering steady-state operations.

Never auto-expand scope by calendar timer alone without verifying guardrail criteria.

## 21. Practice Scenario: ORR for Order Service with Open Findings

Order Service plans to launch for its first tenant cohort. It spans an API, background workers, database, and payment provider integration. Most readiness items pass, yet pre-ORR uncovers three issues:

1. Dashboards lack `oldest-message-age` on a low-traffic queue.
2. Restore drills pass data integrity yet exceed approved RTO.
3. Secondary on-call missed paging when primary failed to acknowledge in a drill.

### Supplied Evidence

- Load and smoke tests pass on the release candidate.
- Synthetic order transactions succeed.
- Payment provider testing and vendor contacts verified.
- Backups restore cleanly; measured recovery time breaches RTO.
- Pager drill logs show secondary never received alerts.
- Queue dashboard lacks oldest-message-age; raw broker metrics exist without alerts.
- Business owner presses for launch this week.

### How the ORR Handles Each

**Finding 1 – Observability gap**

Facilitator confirms the queue can accumulate work without age visibility. Team checks raw broker metrics and confirms alerts can be added quickly. Conditional go may be considered if:
- A manual query is verified.
- Named operators check on a defined cadence.
- Backlog/age thresholds and stop triggers are clear.
- Action to add the metric/alert has an owner, deadline, and retest.
- Rollout scope stays restricted.

**Finding 2 – Missed RTO**

Restore succeeded yet breached approved targets. This is a recovery capability gap, not mere missing paperwork. Clarify whether the tier mandates that RTO, what caused the delay, whether workarounds meet continuity needs, and who holds authority to adjust risk. If RTO is a mandatory gate or continuity lacks safe coverage, conditional go cannot waive it—issue hold/no-go or obtain formal policy-backed risk authority approval.

**Finding 3 – Secondary paging failure**

Incident response risks stalling if primary is unavailable. Fix escalation policies and re-drill before go-live. Where critical, never waive this merely because primary works business hours.

### Sample Decision Outcome

The ORR may conclude DEFER/HOLD until the RTO gap and secondary paging resolve per policy. Post-retest:
- Secondary receives pages reliably.
- Restore meets RTO or holds valid risk/target adjustments.
- Queue metric uses verified workaround while alert action proceeds.
- Service Owner resubmits evidence.
- Decision authority re-evaluates conditional go with small cohort, expiry, and stop triggers.

Launch calendars never override readiness gates. Without evidence or authority, holding go-live is the right decision.

## 22. Example Conditional Go for a Non-Critical Gap

An internal service lacks per-tenant latency breakdowns for one minor tenant on its dashboard. Service-level SLIs, alerts, and synthetic checks all work; log queries can isolate that tenant during triage. The gap does not affect security, data integrity, or critical journeys.

Conditional go may be considered if policy permits:
- Launch limited to internal users and a small cohort.
- On-call SRE monitors service-level SLIs.
- Substitute log queries walked through with confirmed access.
- Stop rollout if error/latency breaches guardrails or impact cannot be scoped.
- Dashboard enhancement action carries owner, deadline, and acceptance criteria.
- Short review window with zero automatic scope expansion.

If substitute queries remain untested or unowned, controls do not exist and conditional go lacks justification.

## 23. Agenda, Evidence Tracker, and Action Register Templates

### Sample Agenda

~~~text
ORR: [Service / Release]
Date/time/timezone:
Chair:
Decision authority:
Scribe:
Scope:
Decision required:

1. Scope, service profile and critical journey
2. Architecture and dependency
3. SLI/SLO, capacity and observability
4. Security, data and recovery
5. Incident readiness, on-call and runbooks
6. Findings, residual risks and exceptions
7. Recommendation and conditional controls
8. Decision, actions and next checkpoint
~~~

### Evidence Tracker

| Evidence ID | Capability | Owner | Version/environment | Status | Reviewer note |
|---|---|---|---|---|---|
| EV-OWN-01 | Ownership | Service Owner | Production scope | Current | Backup owner confirmed |
| EV-SLO-02 | SLI/SLO | SRE | Release candidate | Current | Threshold reviewed |
| EV-REC-03 | Restore | Data Owner | Staging drill | Gap | RTO exceeded |
| EV-INC-04 | Paging | Operations | Exercise | Failed | Secondary delivery absent |
| EV-OBS-05 | Queue alert | SRE | Production config | Pending | Age signal not routed |

### Action Register

| Action | Finding | Owner | Due | Acceptance criteria | Verification |
|---|---|---|---|---|---|
| Add queue age alert | ORR-F-017 | SRE Owner | 08 Dec | Alert fires and routes to on-call | Synthetic backlog test |
| Fix secondary paging | ORR-F-018 | On-call Owner | Before go-live | Secondary receives page after timeout | Repeat primary-unavailable exercise |
| Restore within approved RTO | ORR-F-019 | Data Owner | Before gate | Measured restore meets RTO and integrity checks | Independent restore drill |

Dates and IDs are illustrative. Every action needs real deadlines, authorized owners, and linked evidence.

## 24. Common ORR Facilitation Mistakes

- **Reading checklists mechanically:** skipping real evidence and runtime behavior.
- **Sending pre-reads too late:** leaving reviewers zero time to verify.
- **Failing to lock scope:** letting discussion drift across unrelated services or releases.
- **Lacking decision authority:** ending meetings with unenforceable decisions.
- **Letting owners self-grade PASS:** removing independent challenge.
- **Treating NOT VERIFIED as PASS:** mistaking absent proof for readiness.
- **Downgrading severity for schedule:** burying real risk.
- **Accepting workarounds blindly:** skipping effectiveness checks and owners.
- **Issuing unbounded conditional go:** letting risks spill past reviewed scope.
- **Omitting expiry:** letting temporary conditions live forever.
- **Omitting stop triggers:** leaving responders unsure when to halt rollouts.
- **Omitting dissent:** erasing audit context for future reviews.
- **Closing actions at code merge:** skipping runtime verification.
- **Dropping post-meeting tracking:** failing to enforce go-live conditions.
- **Trading governance for consensus:** overriding policy via informal agreement.

## 25. Evidence Needed Within the ORR Process

The ORR itself must generate auditable evidence of how assessments and decisions occurred.

| Evidence group | Contents | Audit question |
|---|---|---|
| Scope/agenda | Service, release, environment, capability, agenda | Was the review properly scoped? |
| Attendance/authority | Roles, delegates, decision rights | Did attendees hold needed expertise and authority? |
| Pre-read/evidence index | Artifacts, owners, versions, sources, access | Could reviewers inspect evidence before and during review? |
| Readiness assessment | PASS/PARTIAL/FAIL/NOT VERIFIED per capability | Were conclusions grounded in evidence? |
| Finding register | Expected/observed, impact, severity, sources | Were gaps accurately described and classified? |
| Risks/exceptions | Inherent/residual risks, controls, approvals, expiry | Were risks within tolerance and properly approved? |
| Conditional-go controls | Scope, guardrails, stop triggers, owners, expiry | Are conditions measurable and enforceable? |
| Decision record | Recommendations, decision, rationale, authority, dissent | Can decisions be explained later? |
| Action register | Owners, deadlines, acceptance criteria, verification | Do findings have clear closure paths? |
| Handover acceptance | Operations owner, access, runbooks, open actions | Can the receiving team operate? |
| Follow-up | Checkpoints, statuses, retests, escalations | Were post-meeting conditions tracked? |

### Questions Before Closing the ORR

- Are scope, version, and rollout phase confirmed?
- Do critical capabilities hold sufficient, environment-matched evidence?
- Do findings distinguish facts, assumptions, and unknowns?
- Do severity/risk rationales reflect impact and uncertainty?
- Which mandatory controls remain FAIL or NOT VERIFIED?
- Were workarounds/compensating controls tested and owned?
- Does conditional go define scope, thresholds, observation windows, and stop authority?
- Do any risks need security/data/legal/executive approval?
- Did the decision authority issue a clear decision and rationale?
- Do actions carry owners, deadlines, acceptance criteria, and verifiers?
- Are handover/on-call/support confirmed?
- Are decision logs, evidence, and dissents archived?
- Are next checkpoints and expiry scheduled?

## 26. Checklist for Running an ORR with Open Findings

1. Are objectives, service scope, version, environment, and rollout phase clear?
2. Were the decision authority and alternates confirmed before the meeting?
3. Are chair, facilitator, service owner, technical owners, operations, security, data, business, and scribe present?
4. Was the evidence pack sent ahead with accessible links?
5. Does each capability have readiness criteria and an evidence owner?
6. Does the agenda protect time for risks, findings, and decisions?
7. Does the facilitator separate facts, assumptions, opinions, and decisions?
8. Do findings include expected/observed/evidence/scope/impact?
9. Do risks capture severity, likelihood, uncertainty, and rationale?
10. Have mandatory controls and critical capabilities passed?
11. Is `NOT VERIFIED` treated as inconclusive rather than passed?
12. Are remediation, mitigation, compensating controls, and risk acceptance separated?
13. Does conditional go satisfy minimum criteria and proper authority?
14. Do guardrails specify metrics, thresholds, windows, owners, and actions?
15. Are stop triggers and rollback/incident paths clear?
16. Are conditional-go scope, tenants, regions, features, and duration bounded?
17. Does the decision log capture recommendations, decision, rationale, authority, and dissent?
18. Does each action have an accountable owner, due date, acceptance criteria, and verifier?
19. Do handover and communications have owners?
20. Are checkpoints, expiry, escalation, and final acceptance scheduled?

Running review meetings with open findings and conditional decisions grounds the ORR in operational reality rather than checkbox theater. When scope and authority are locked, evidence is pre-read, findings are judged by impact, conditional go decisions carry tight guardrails and expiry, and actions track through verified closure, organizations control deployment risk and explain every go-live decision clearly.
