# Reviewing Early-Life Post-Release Incidents and Escaped Causes

A service can pass an Operational Readiness Review (ORR), deploy to production successfully, and still suffer an incident in its first days of operation. Live traffic may differ from load tests; a large tenant may generate a workload canary did not represent; a data migration may fail in a rare state; an alert may fire yet route to the wrong responder; or a runbook step may fail under Operations' actual permissions. When this happens, the team must restore service while investigating why the risk was not detected or addressed before release.

**Reviewing early-life post-release incidents and escaped causes** is the systematic examination of incidents, near misses, and degradation signals during the initial post-go-live period. The team reconstructs events using evidence, determines impact, analyzes technical and organizational contributing conditions, and examines why gates, tests, monitoring, or readiness decisions did not catch the risk. Results must lead to owned actions with deadlines, verification criteria, and updates to subsequent release processes.

Within **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, this activity closes the feedback loop between ORR and production operations. The module focuses on ownership, SLIs/SLOs, system capacity, alerting, runbooks, and incident response; therefore reviews must examine both service defects and the quality of readiness evidence, go/no-go decisions, risk acceptances, handovers, and response capability. The goal is to improve systems and processes to lower recurrence, not to single out an individual to blame.

## 1. Objectives and Scope of Post-Release Review

Early post-release reviews answer four major questions:

1. **What happened?** The event, impact, timeline, affected services/tenants/regions, and recovery status.
2. **Why did it happen or escape?** Failure mode, contributing conditions, and controls that failed or lacked coverage.
3. **Why did the readiness review not prevent or detect it?** Gaps in criteria, scope, evidence, testing, monitoring, ownership, or decisions.
4. **What needs to change?** Containment, corrective actions, preventive controls, detection, runbooks, ORR, and governance.

Reviews may cover:

- Incidents, degradations, data issues, or security events occurring in the early-life phase.
- Near misses: situations that could have caused impact but were caught or prevented in time.
- Rollbacks, rollout pauses, or emergency changes caused by regressions.
- Unfired alerts, missed pages, or delayed escalations.
- Data reconciliation mismatches, duplicates, or unknown transactions.
- Capacity/dependency behavior diverging from readiness evidence assumptions.
- Unusable runbooks, missing permissions, or missing owners.
- Expired or untracked risk acceptances/exceptions, or ineffective guardrails.

Do not review only major incidents. A near miss or a manual save of a single transaction can reveal that a control relies on luck or individual heroics.

### 1.1. Distinguish event types

| Type | Meaning | Review approach |
|---|---|---|
| Incident | Service interruption, degradation, or breach of defined targets | Incident process and post-incident review by severity |
| Early-life incident | Incident occurring within the defined post-go-live/hypercare window | Review the incident alongside release/readiness context |
| Near miss | Hazardous condition emerged without causing significant impact | Review which barrier prevented consequences and why that barrier is fragile |
| Defect | Flaw in code/config/schema or artifact | Link the defect to the incident and examine release/test controls |
| Readiness escape | Risk or gap that should have been detectable via ORR/testing yet passed the gate | Analyze controls, evidence, scope, and readiness decisions |
| Operational gap | Procedures, permissions, owners, alerts, or runbooks fail to support operations as required | Assign actions to service/operations/control owners |

A single incident can simultaneously be a defect, a readiness escape, and an operational gap. Do not force each event into one label when multiple perspectives add value.

### 1.2. Define the "early-life post-release" window

The organization must define the early-life window by service tier and workload cycle. It may use days after go-live, number of batch cycles, hypercare duration, or traffic/cohort completion milestones. For services with payroll, billing, month-end, or scheduled processing, the window must be long enough to observe critical business cycles.

Do not use one uniform timeframe to declare all services past post-release risk. Document the release, go-live date, traffic scope, and observed cycles.

## 2. When to Hold a Review

Reviews should scale proportionately with impact and learning potential.

### 2.1. Mandatory or recommended triggers

- High-severity incident or customer impact exceeding policy thresholds.
- Data loss, corruption, duplication, or unknown transaction states.
- Security/privacy event or suspected unauthorized access.
- Unplanned rollback, emergency change, or rollout pause.
- Significant SLO/error budget impact during the early-life window.
- Alerts/pages/runbooks/on-call failing to perform as designed.
- Near miss with potential for major consequences.
- Multiple minor incidents sharing the same failure mode post-release.
- Violation of risk acceptance conditions or go-live guardrails.

### 2.2. Review timing

Separate two activities:

- **Early operational debrief:** immediately after service restoration or while evidence is fresh, to lock in timeline, impact, workarounds, and immediate tasks.
- **Causal review:** once sufficient logs, metrics, change records, test results, and participants are available for deeper analysis. Additional time may be needed to verify hypotheses.

Do not wait until the review meeting to preserve evidence. Timelines, alert events, deployment metadata, and data snapshots can be lost to retention or rotation.

### 2.3. Scope by severity level

| Review level | When to use | Participants |
|---|---|---|
| Lightweight review | Near miss or minor, narrow-scope issue | Service/Operations owner and responders |
| Focused incident review | Single failure mode with clear impact | Incident lead, engineering, SRE/Operations, domain owner |
| Cross-team review | Shared dependency, multiple services, or vendor | Service owners, platform, data/security/vendor, and incident management |
| Formal post-incident review | Severe incident, data/security impact, or policy-mandated | Incident leadership, risk/security/business owners, and independent reviewer |

## 3. Blameless Review Principles

Reviews should create an environment where people share what they knew at decision time. Focusing only on who made a mistake misses design flaws, incentives, missing information, hard-to-follow procedures, and systemic conditions.

Working principles:

- Base findings on evidence; distinguish confirmed facts from hypotheses.
- Ask why an action that seemed reasonable at the time led to an unintended outcome.
- Examine system-wide conditions and controls, not only the final action.
- Do not stop at "human error" as a conclusion; understand why the error was possible and went undetected.
- Do not rewrite timelines retroactively to make decisions look cleaner.
- Record what went well and which barriers prevented greater impact.
- Never delay containment or reporting obligations while waiting for causal review.
- Protect sensitive data and follow security/legal procedures where applicable.

Blameless does not mean abandoning accountability. Action, approval, and control owners must still be identified; the goal is to understand the system and improve conditions for better outcomes.

## 4. Preserve Evidence Before Analysis

A credible review requires enough evidence to reconstruct what happened. Immediately after the incident, assign someone to collect data and record sources.

### 4.1. Technical evidence

- Application logs, structured events, and error/exception details.
- Metrics/SLI/SLO, dashboard snapshots, and alert state transitions.
- Distributed traces, request/correlation IDs, and dependency timings.
- Deployment, configuration, schema, and feature-flag changes.
- Infrastructure events, autoscaling, node/pod restarts, and network/DNS/TLS events.
- Database queries/locks/replication lag, backup/restore logs, and transaction records.
- Queue depth, consumer lag, DLQ, offsets, and retry history.
- Vendor status, quotas, support cases, and API responses.
- Monitoring pipeline health, ingest lag, dropped samples, and silence states.

### 4.2. Operational and governance evidence

- Change/approval records and release manifests.
- ORR checklists, readiness evidence, and sign-offs.
- Risk acceptances/waivers with expiries, conditions, and approvers.
- Test plans, test results, load tests, and end-to-end exercises.
- Runbook versions and actual steps executed.
- Paging, acknowledgements, escalations, and shift handoffs.
- Incident timelines, bridge notes, and stakeholder updates.
- Handoff/hypercare plans, ownership matrices, and action logs.

### 4.3. Record provenance

Each evidence reference needs:

- Source/system and ID or link.
- Timestamp and timezone.
- Query, filter, time range, or version.
- Collector person/role and collection timestamp.
- Scope covered by the evidence.
- Limitations, sampling, or missing data.

Do not copy secrets, tokens, private keys, raw personal data, or sensitive payloads into review documents. Use RBAC-protected references, mask data, and follow retention policies. For security incidents, maintain chain of custody per dedicated procedures.

## 5. Reconstruct the Timeline and Determine Impact

Timelines must rely on timestamps across systems, not solely on participant memory.

### 5.1. Milestones to reconstruct

1. Release/deployment or config change started.
2. Traffic/cohort/feature flag changed.
3. First symptom appeared.
4. SLI/metric began diverging from baseline.
5. Alert condition was met or should have been met.
6. Alert fired, grouped, and routed.
7. Notification sent, delivered, and acknowledged.
8. Incident declared and severity assigned.
9. Triage, escalation, and initial hypotheses.
10. Mitigation/rollback/roll-forward decided and executed.
11. Service/data/business workflow recovered.
12. Incident closed and stakeholders updated.

### 5.2. Distinguish time markers

- Fault start time.
- First user impact.
- First observable signal.
- Alert firing time.
- Notification delivery/receipt.
- Human acknowledgement.
- Triage start and impact identified.
- Mitigation start/end.
- Recovery verified time.

If clocks are skewed or timestamps experience ingest lag, note the uncertainty explicitly. Do not infer that an alert was slow solely because a dashboard timestamp differs from a paging system timestamp without checking clock skew.

### 5.3. Impact assessment

Record:

- Affected services, operations, regions, tenants/cohorts, and versions.
- Number of impacted users/requests/transactions where measurable.
- Availability, latency, success/completion, and SLO/error budget impact.
- Data loss, corruption, duplication, or reconciliation backlog.
- Security/privacy exposure or notification obligations.
- Duration, workarounds, and degree of recovery.
- Customer/business impact and support volume.

Distinguish observed impact from worst credible impact. If metrics are insufficient to measure impact, document the limitation and open an observability improvement action.

## 6. Analyze What Happened

Do not stop at "deploying the new version broke it." Distinguish triggers, failure modes, contributing conditions, and failed barriers.

### 6.1. Layers in the causal chain

- **Trigger:** the initiating event, such as a traffic spike, config change, or dependency timeout.
- **Failure mode:** how the component misbehaved, such as connection pool exhaustion or duplicate message processing by a consumer.
- **Contributing conditions:** factors making the fault more likely or severe, such as unrepresentative canary samples, low headroom, or unbounded retries.
- **Control/barrier failure:** controls meant to prevent, detect, or limit impact that proved ineffective.
- **Impact amplifier:** conditions widening the blast radius, such as missing isolation, faulty alert grouping, or lack of a kill switch.
- **Recovery factor:** conditions aiding fast recovery, such as a tested rollback path or responders having useful dashboards.

### 6.2. Do not assume a single root cause

An incident typically emerges from multiple interacting factors. For example, an incompatible schema change is the failure mode; rolling deployment creates mixed versions; tests only ran the new version against the new schema; ORR did not require compatibility evidence; and alerts only monitored process health. Concluding only "developer wrote a bad migration" leaves the remaining factors intact.

### 6.3. Ask system-focused questions

- What had to be true for this failure mode to occur?
- Which conditions kept it from being detected earlier?
- Which controls were designed, deployed, and verified?
- Did operators have the necessary information and permissions at the time?
- What decisions were made given the information available then?
- If a given barrier had worked, would impact have been smaller?
- Why did that barrier fail to operate or cover the scope?
- Do similar conditions exist in other services?

## 7. Analyze Why Risks Escaped ORR/Readiness Assessment

A post-go-live incident does not automatically prove ORR failed. A new risk may have emerged out of scope or under unforeseeable conditions. Reviews must check exactly which controls were expected to detect it and what evidence was used.

### 7.1. Common escape categories

| Category | Diagnostic question | Example |
|---|---|---|
| Criterion gap | Did the checklist require an appropriate control? | No criterion for data reconciliation after CDC cutover |
| Scope gap | Did the review cover the right workload/tenant/region? | Evaluated only small tenants, skipping high-traffic tenants |
| Evidence gap | Was evidence sufficiently recent, direct, and representative? | Used an outdated staging dashboard screenshot |
| Test coverage gap | Was the failure mode tested? | Never tested notifications when primary on-call fails to acknowledge |
| Test realism gap | Did tests reflect live traffic/data/dependencies? | Load test used tiny payloads and a warm cache |
| Monitoring gap | Were there signals for user symptoms and missing telemetry? | Alerts watched CPU only, lacking user-facing SLIs |
| Routing/ownership gap | Did alerts reach the right person with permissions? | Service owner changed teams without updating on-call routing |
| Runbook gap | Did guidance include prerequisites, permissions, and recovery verification? | Runbook only said "restart" without checking transaction state |
| Dependency gap | Were shared/vendor dependencies assessed? | Provider quotas omitted from the capacity plan |
| Change drift | Did production differ from the reviewed configuration? | Feature flag or network policy changed after sign-off |
| Risk governance gap | Did exceptions have proper authority and guardrails? | Risk acceptance expired with no alert |
| Handoff gap | Could the receiving team operate independently? | Documentation existed, but Operations had not reverse-shadowed |

### 7.2. Trace from incident back to readiness criteria

For each failure mode, build the chain:

`Incident symptom -> failure mode -> expected control -> ORR criterion -> evidence/test -> reviewer/owner -> decision -> production outcome`.

This chain distinguishes:

- Criterion did not exist.
- Criterion existed but was not applied to the right scope.
- Evidence existed but was wrong, stale, or lacked coverage.
- Tests ran without creating necessary conditions.
- Reviewer detected the gap and accepted the risk.
- Production changed after review, invalidating evidence.

Do not label something "ORR missed it" if the criterion was never designed to cover that failure mode. In that case, the action may be improving criteria or risk modeling rather than telling reviewers to be more careful.

### 7.3. Audit readiness decision quality

Cross-check:

- ORR version and checklist at sign-off time.
- Evidence references, revisions, timestamps, and scope.
- PASS/FAIL/N/A/NOT_TESTED/WAIVED semantics.
- Whether assessors and approvers held appropriate authority.
- Whether risk acceptances had scope, expiry, guardrails, and owners.
- Whether any conditions were marked "complete post-release" without tracking.
- Whether actual deployment/config matched the reviewed state.

### 7.4. Distinguish escaped risk from emergent risk

- **Escaped risk:** conditions existed or were reasonably testable pre-release, yet controls/evidence/review failed to detect or address them.
- **Emergent risk:** new conditions or interactions that could not reasonably be known within pre-release evidence scope; risk models and monitoring must be updated upon discovery.

The boundary may not be clear immediately. Record hypotheses and evidence rather than rushing to defend past decisions or blame individuals.

## 8. Root-Cause Analysis Methods

Choose methods suited to complexity. Multiple methods can be combined rather than applied mechanically.

### 8.1. Five Whys

Ask "why" repeatedly to move from symptom to systemic conditions. Do not stop at the first answer and do not force every chain to exactly five questions.

Example:

1. Why did requests time out? The database connection pool exhausted.
2. Why did the pool exhaust? Backfill held connections open during peak traffic.
3. Why did backfill run concurrently? The job had no rate limit tied to production load.
4. Why was there no rate limit? The go-live plan only checked job completion, setting no capacity gate.
5. Why was the gate missing? The checklist did not require a backfill contention test or owner confirmation.

The conclusion is not "operator ran the job wrong"; examine job design, rollout plan, and readiness criteria.

### 8.2. Timeline analysis

Order events, changes, signals, and actions chronologically to surface correlations. Useful when multiple teams and log systems are involved.

### 8.3. Fault tree or causal graph

Represent how multiple conditions combine to cause failure. Used when incidents span multiple dependencies, controls, or failure domains.

### 8.4. Barrier analysis

List barriers meant to:

- Prevent faults.
- Detect faults early.
- Limit blast radius.
- Support recovery.

For each barrier, record its design, owner, state, evidence, and why it failed or lacked coverage. A barrier can exist on paper yet fail to operate in production.

### 8.5. Counterfactual questions

Ask: "If control X had worked as intended, would the outcome have changed?" If yes, that control may be a key factor. If no, look for other factors. Counterfactuals prevent adding actions irrelevant to the outcome.

### 8.6. Causal factors instead of a single root-cause label

Document multiple factors with supporting evidence and relationships. Tag factors as confirmed, hypothesized, or lacking data. Never turn temporal correlation into causation without basis.

## 9. Evaluate Detection and Response

Incident reviews should inspect both pre-alert and post-alert intervals.

### 9.1. Detection

- When did the first symptom appear?
- Which SLI reflected impact?
- Did alert rules fire properly?
- Was telemetry missing or stale?
- Were alerts mis-silenced, inhibited, or misgrouped?
- Did synthetic or user signals detect it before internal metrics?

### 9.2. Notification and acknowledgement

- Which team did alerts route to?
- Was the on-call schedule accurate at that time?
- Did the notification provider send/deliver successfully?
- Did primary acknowledge within target?
- Did secondary escalation fire?
- Could recipients open dashboards/runbooks with their current permissions?

### 9.3. Triage and mitigation

- Did the alert include enough context to identify service/operation/region?
- Did runbooks have safe steps and expected results?
- Did responders hold the right scoped permissions?
- Did they wait for specialists due to missing knowledge or access?
- Did mitigation reduce impact without creating data inconsistency?
- Were rollback/roll-forward decisions grounded in the point of no return?

### 9.4. Recovery verification

Do not mark an incident recovered solely because alerts resolved or pods turned healthy. Check SLIs, critical workflows, data reconciliation, backlogs, unknown transactions, and dependencies. Record clearly when the service was deemed recovered and whether follow-up data correction remains open.

## 10. From Findings to Corrective Actions

Reviews only create improvement when findings translate into completable, verifiable actions.

### 10.1. Action categories

- **Containment:** limit ongoing impact, disable features, throttle traffic, or isolate dependencies.
- **Correction:** fix specific bugs in code, config, schema, or data.
- **Prevention:** change design, guardrails, compatibility, or capacity to lower recurrence likelihood.
- **Detection:** add/improve SLIs, alerts, synthetic checks, and missing-telemetry detection.
- **Response:** improve runbooks, paging, escalations, access, and incident roles.
- **Readiness/governance:** add ORR criteria, evidence standards, approval gates, or risk acceptance tracking.
- **Learning:** training, knowledge transfer, and documentation updates.

### 10.2. Writing verifiable actions

Good actions need:

- Specific description of the change.
- Link to a causal factor or control gap.
- Owner with authority to execute.
- Risk-based due date and priority.
- Measurable acceptance criteria.
- Required evidence to submit.
- Retest method and effectiveness verifier.
- Dependencies or risk if delayed.

Avoid vague actions like "improve monitoring," "remind developers to be careful," or "review process." Write concrete steps, e.g., "add an oldest-message-age alert aligned with SLO, route to messaging on-call, rehearse non-ack escalation, and attach evidence before critical-tier release."

### 10.3. Prioritizing actions

Prioritize by impact, recurrence likelihood, number of other services affected, remediation effort, and dependency criticality. Actions eliminating common failure modes or fixing platform controls may outweigh isolated workarounds.

Do not close an action solely because code merged. Verify deployment, production behavior, alert/test evidence, and owner acceptance.

### 10.4. Temporary mitigation

If a permanent fix is not yet feasible, record the workaround, risk owner, expiry, monitoring, and stop triggers. Workarounds must be checked to avoid side effects or added security/data risks.

## 11. Closing the Feedback Loop into ORR and Release Processes

Every lesson must feed back to where it can prevent or detect issues in the next release.

| Lesson from incident | Where to update | Effectiveness evidence |
|---|---|---|
| Capacity test did not represent large tenants | Load test profile, capacity plan, and ORR capacity gate | Test with representative workload meeting headroom |
| Alerts checked CPU only, missing user impact | SLI/alert catalog and monitoring checklist | Fault exercise triggers alert and routes properly |
| CDC lag went undetected | Data migration plan and reconciliation gate | Lag, missing data, and recovery tests pass |
| Runbook lacked permissions/steps | Runbook, access model, and reverse-shadowing | Operator executes successfully in appropriate environment |
| Vendor quota omitted from dependency review | Dependency inventory and capacity/contract checklist | Quota test and escalation evidence |
| N/A used without evidence | N/A policy and ORR evidence standard | Reviewer verifies scope, source, and reassessment trigger |
| Expired risk acceptance went untracked | Risk register, expiry alerts, and release gate | Alerts and escalations rehearsed |
| Mixed-version not tested | Compatibility matrix and release test suite | Old/new version tests with schema/events |

### 11.1. Update criteria with applicability conditions

If an incident exposes missing conditions in an ORR criterion, revise the criterion to state applicability, evidence, and N/A/NOT_TESTED/WAIVED semantics clearly. Do not just add a checkbox without defining who verifies it and what evidence is acceptable.

### 11.2. Update test strategy

Add the failure mode to the appropriate test plan, integration test, load test, fault injection, synthetic check, or end-to-end exercise. New tests need an owner, environment, expected result, and maintenance plan.

### 11.3. Update monitoring and runbooks

Alerts must specify signal, threshold, owner, route, and runbook. Runbooks need preconditions, permissions, expected results, stop conditions, and recovery verification. After updates, rehearse them to verify usability.

### 11.4. Update the risk register and service catalog

Link the incident to risk IDs, dependencies, service tier, and open exceptions. If a risk spans multiple services, create platform/portfolio-level actions rather than patching only the service that just failed.

## 12. Post-Release Quality Tracking Metrics

Metrics should reveal both service stability and readiness-escape detection/control capability.

| Group | Metric | Interpretation |
|---|---|---|
| Early-life reliability | Incident count/severity in post-release window | Track by service tier and exposure/traffic |
| Regression | SLI deviation and error budget burn post-deploy | Link to version/cohort/change |
| Detection | Time to detect and missed-alert rate | Evaluate signals and alert coverage |
| Response | Acknowledgement, triage, and mitigation latency | Separate phases rather than relying solely on aggregate MTTR |
| Recovery | Time to verified recovery and data reconciliation time | Distinguish service health from business/data recovery |
| Readiness escape | Incidents linked to gaps ORR/tests should have caught | Classify escaped risk vs. emergent risk |
| Evidence quality | Percentage of criteria with valid, fresh, properly scoped evidence | Evaluate assessment quality |
| Action effectiveness | Actions completed with passing retests | Do not count closed actions alone |
| Recurrence | Recurring incidents by causal factor | Detect ineffective remediations |
| Handoff | Frequency Operations needs specialists for routine tasks | Measure self-sufficiency post-handover |

Do not optimize by suppressing incident logging. A team reporting near misses thoroughly may show higher event counts while actually improving detection. Review trends, severity, exposure, and reporting quality together.

### 12.1. Distinguish operational metrics from learning metrics

Operational metrics describe how the service runs; learning metrics describe whether the organization detects and eliminates failure-inducing conditions. For instance, availability returning to 99.99% does not prove an alert-routing action worked. Routing and non-ack escalation must be retested.

### 12.2. Avoid using closed action count as the sole measure

Actions can close rapidly without reducing risk. Track action effectiveness, recurrence, and evidence. Overdue actions need risk-based escalation, not just more reminder notifications.

## 13. Early-Life Incident Review Process

A practical process can follow these steps:

1. **Trigger:** confirm the incident/near miss falls within review scope.
2. **Contain:** ensure service, data, and customer impact are controlled.
3. **Preserve:** secure logs, metrics, alerts, changes, approvals, and evidence.
4. **Scope:** identify release, service, cohort, region, and timeframe.
5. **Timeline:** build timestamped events and note uncertainties.
6. **Impact:** quantify customer, SLI, data, and business consequences.
7. **Causal analysis:** identify triggers, failure modes, contributing factors, and barriers.
8. **Escape analysis:** trace the failure mode through ORR, tests, evidence, sign-off, and handoff.
9. **Decision review:** inspect risk acceptances, authority, and approved conditions.
10. **Actions:** create containment/correction/prevention/detection/response/governance actions.
11. **Assign:** set owner, priority, due date, and acceptance criteria.
12. **Verify:** retest controls and confirm action effectiveness.
13. **Feed back:** update ORR, tests, monitoring, runbooks, risk register, and training.
14. **Close:** reviewer verifies evidence, residual risk, and lesson communication.

```mermaid
flowchart TD
    A[Early-life incident or near miss] --> B[Contain impact and preserve evidence]
    B --> C[Define release scope and reconstruct timeline]
    C --> D[Measure service, customer and data impact]
    D --> E[Analyze failure mode and contributing factors]
    E --> F[Trace controls through ORR, tests and sign-off]
    F --> G[Review risk decisions and handoff]
    G --> H[Create owned corrective actions]
    H --> I[Retest control effectiveness]
    I --> J[Update ORR, tests, alerts, runbooks and risk register]
    J --> K[Close review with evidence]
```

## 14. Roles and Responsibilities in the Review

| Role | Responsibility |
|---|---|
| Review facilitator | Keep scope, guide questions, record hypotheses and decisions |
| Incident Commander | Provide timeline, severity, response, and recovery context |
| Service Owner | Accountable for service, SLI/SLO, and related actions |
| Engineering/Technical Lead | Analyze code/config/schema and failure modes |
| SRE/Operations | Analyze monitoring, alerts, capacity, runbooks, and on-call |
| Data Owner/DBA | Verify data impact, consistency, recovery, and reconciliation |
| Security/Privacy/Legal | Participate based on event type and mandatory obligations |
| Release/ORR reviewer | Cross-check readiness criteria, evidence, and sign-off |
| Risk owner/authority | Review residual risk and acceptance decisions |
| Action owner | Execute remediation and supply evidence |
| Independent reviewer | Verify completeness and effectiveness of critical actions |

The facilitator does not have to be the direct manager of the team involved. For major incidents or conflicts of interest, pick an appropriate independent facilitator.

## 15. Sample Post-Release Review Record

```yaml
post_release_review:
  review_id: PIR-[identifier]
  service: "[service name]"
  release: "[version/change ID]"
  go_live_at: "[UTC timestamp]"
  event:
    incident_id: "[incident reference]"
    type: incident  # incident | near_miss | rollback | readiness_escape
    severity: "[policy severity]"
    first_impact_at: "[UTC timestamp]"
    recovered_at: "[UTC timestamp]"
    affected_scope:
      regions: ["[regions]"]
      tenants: ["[cohorts] "]
      operations: ["[critical workflows]"]
  impact:
    user_impact: "[measured impact]"
    sli_slo_impact: "[references and values]"
    data_impact: "[loss/duplicate/mismatch/none confirmed]"
    business_impact: "[impact]"
  timeline_evidence:
    - at: "[UTC timestamp]"
      event: "[observed event]"
      source: "[log/metric/change/page reference]"
      confidence: confirmed
  causal_factors:
    - factor: "[condition or failure mode]"
      status: confirmed  # confirmed | hypothesis | unknown
      evidence: "[reference]"
  readiness_escape:
    escaped: true
    orr_criterion: "[criterion ID or missing criterion]"
    gap_type: "[scope/evidence/test/monitoring/ownership/decision/handoff]"
    explanation: "[why the control did not prevent or detect it]"
  decisions:
    risk_acceptance: "[risk ID or none]"
    authority_reference: "[approval reference]"
  actions:
    - id: ACT-[identifier]
      type: prevention
      description: "[specific change]"
      owner: "[role/team]"
      due_at: "[UTC timestamp]"
      acceptance_criteria: "[measurable result]"
      retest_evidence: "[required reference]"
      status: open
  review:
    facilitator: "[role/identity]"
    participants: ["[roles/teams]"]
    completed_at: "[UTC timestamp]"
```

This is a reference template. Use your organization's severity, incident, risk, and approval taxonomies; never write sensitive data directly into records. Set `escaped` to `true` only when evidence shows a reasonable control/readiness opportunity failed to detect or handle the risk.

## 16. Sample Readiness Escape Analysis

| Failure mode/impact | Expected control | ORR criterion/evidence | What happened | Gap type | Action and owner |
|---|---|---|---|---|---|
| [failure mode] | [prevent/detect/contain/recover] | [criterion, test, evidence] | [observed outcome] | [criterion/scope/evidence/test/monitoring/ownership/decision/handoff] | [action, owner, due date] |

When completing the table, avoid concluding "reviewer missed it" without verifying criteria and evidence at sign-off time. Separate what reviewers could have known then from information that emerged only after the incident.

## 17. Practical Example: Capacity Regression After Canary

A service processes requests per tenant. A 5% canary looks normal, yet expanding to 40% causes p99 latency to spike and the database connection pool to saturate.

### 17.1. Timeline and impact

- New version deployment completes; smoke tests pass.
- The 5% canary contains small tenants; latency and error rates stay within guardrails.
- Expansion to 40% includes tenants with large payloads and different query patterns.
- Database connection waits climb, p99 breaches SLO, and request timeouts occur.
- Alerts fire, though dashboards lack segmentation by tenant/workload class.
- Team pauses rollout and shifts traffic back; service recovers as load drops.

### 17.2. Causal factors

- New query holds connections longer on large payloads.
- Load tests lacked representative tenants/workloads.
- Canary cohorts were chosen by tenant count rather than traffic or workload distribution.
- Capacity gates inspected only CPU and average latency, not pool wait/p99.
- Runbooks instructed scaling the app without stating database connection limits.

### 17.3. Readiness escape

ORR included load test and capacity dashboard criteria, yet did not require proving cohort representativeness, connection pool headroom, or tail latency per critical operation. Canary evidence covered only small tenants. This is a traceable scope/test/evidence gap.

### 17.4. Actions

- Fix the query and bound connection concurrency.
- Add workload profiles by tenant size and payload distribution.
- Select canaries by traffic/workload class, not tenant count alone.
- Add alerts for connection wait and per-operation p99.
- Update ORR capacity criteria and evidence requirements.
- Rehearse rollout against a representative cohort before the next release.

## 18. Practical Example: Data Mismatch After Migration

After migrating a group of tenants to a new database, some orders show `pending` on target while `completed` on source. No obvious API errors appear because requests still return success.

The review must verify:

- Were snapshot times and CDC watermarks consistent?
- Were late or out-of-order events applied properly?
- Did backfills overwrite newer states?
- Do consumers have idempotency/deduplication?
- Did reconciliation compare record counts only or check business invariants?
- Did ORR require Data Owner sign-off and transaction-level reconciliation?
- Was the cutover gate verified by evidence or only job success?

Actions can include fixing ordering/versioning logic, adding state-transition reconciliation, updating migration runbooks, and blocking cutover if unresolved mismatches exceed thresholds. For unknown transactions, reconcile against the source of truth before retrying or patching data.

## 19. Common Mistakes During Reviews

| Mistake | Consequence | Remedy |
|---|---|---|
| Hunting for an individual at fault | Misses systemic conditions and control gaps | Use blameless inquiry, causal factors, and barrier analysis |
| Locking in cause too early | Actions treat symptoms; incidents recur | Separate confirmed from hypothesized and collect evidence |
| Failing to preserve evidence | Initial timelines and states vanish | Assign an evidence owner as soon as the incident is contained |
| Checking application logs only | Misses routing, change, data, and decision context | Combine technical and governance evidence |
| Assuming every incident is a readiness escape | Misattribution and bloated ORR | Distinguish escaped risk from emergent risk |
| Checking only ticked checklists | Unclear if evidence had valid scope and freshness | Trace criterion -> evidence -> decision -> outcome |
| Ignoring risk acceptances | Unclear why the gap was allowed | Review authority, conditions, expiry, and monitoring |
| Vague actions | Impossible to verify effectiveness | Write acceptance criteria and retest evidence |
| Closing actions on code merge | Controls may not be deployed or active | Verify production behavior and control effectiveness |
| Skipping test/ORR updates | Lessons do not protect future releases | Tie actions to artifact/checklist/test owners |
| Not tracking recurrence | Unknown whether remediation worked | Review across causal factors and service portfolios |
| Treating low incident counts as success | Can discourage near-miss reporting | Measure reporting quality, exposure, and learning actions |

## 20. Reviewer Checklist for Early-Life Incident Reviews

Reviewers must verify:

1. Trigger, scope, and review objectives are defined.
2. Incident/near miss is classified properly and linked to release/change.
3. Technical, operational, and governance evidence is preserved.
4. Timeline includes timestamps/timezones, sources, and uncertainties.
5. Impact covers users, SLI/SLO, data, business, and dependencies.
6. Triggers, failure modes, contributing conditions, and impact amplifiers are distinguished.
7. Review does not stop at "human error" or a single root cause.
8. Detection, notification, acknowledgement, triage, mitigation, and recovery are evaluated separately.
9. Failure modes trace back to ORR criteria, tests, evidence, sign-off, and handoff.
10. Escaped risks are distinguished from emergent risks using evidence.
11. Risk acceptances, authorities, expiries, and conditions are examined.
12. Corrective actions have category, owner, priority, due date, and acceptance criteria.
13. Critical actions have retest/effectiveness evidence and a reviewer.
14. ORR, test plans, alerts, runbooks, risk registers, and training are updated where needed.
15. Recurrence and cumulative risk across other services/platforms are examined.
16. Lessons and decisions are communicated to relevant teams.

## 21. Review Completion Criteria

A review can close when:

- Timeline and impact are verified sufficiently to explain the event.
- Key causal factors have evidence or are explicitly marked as open hypotheses.
- Failed, missing, or uncovered controls are identified.
- Readiness escape analysis identifies relevant criteria/evidence/tests/decisions or explains why it was emergent risk.
- Risk owners and authorities have reviewed residual risk.
- Containment and corrective actions have owners/deadlines.
- Important actions have acceptance criteria and retest plans.
- Needed changes to ORR/tests/monitoring/runbooks have owners.
- Evidence and decision logs are stored under access control.
- Follow-up dates for effectiveness and recurrence are set.

Do not close a review merely because a meeting occurred or a report was written. If actions remain open, transition the review to tracking status with clear owners, deadlines, and risk escalations.

## 22. Completion Criteria

An organization learns from early-life post-release incidents when it can answer and prove:

- In what sequence did the incident occur and what was the actual impact?
- Which conditions triggered the failure mode and what amplified impact?
- Which barriers prevented, detected, limited, or aided recovery?
- Why did ORR/tests/evidence fail to catch or resolve the risk before go-live?
- Was it an escaped risk or an emergent risk, and what evidence supports that?
- Who owns corrective actions, deadlines, and verification criteria?
- Have new controls been retested and proven effective?
- Have lessons fed back into ORR, test plans, monitoring, runbooks, and the risk register?
- Are other services/dependencies exposed to the same risk?
- When will recurrence and improvement effectiveness be re-reviewed?

Early post-release reviews connect what happened in production with pre-go-live decisions and evidence. When reviews are evidence-based, analyze both failure modes and readiness escape causes, and verify improvement actions, every incident becomes concrete input to raise ORR quality and reduce risk for subsequent releases.
