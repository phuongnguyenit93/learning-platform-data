# Classifying Gaps by Impact and Likelihood

During an operational readiness assessment, teams often uncover gaps: an alert not yet routed to on-call, a backup whose restore has not been tested, an unclear provider quota, a dependency without a fallback plan, or a critical test that could not be run. These findings do not carry the same level of danger. A minor omission may have a clear workaround; another omission may have a low probability but, if it occurs, will cause data loss or halt a core business flow.

To make the right decision, each gap must be classified based on **its impact if it occurs and its likelihood of occurring within a defined time horizon**. Classification must consider blast radius, velocity of spread, detectability, effectiveness of existing controls, degree of uncertainty, and recoverability. Scores support comparison and prioritization; they do not replace expert judgment or the decision authority of the accountable owner.

In an Operational Readiness Review (ORR), classification results help determine which findings are blockers, which findings must be remediated before production, and which findings can be mitigated or accepted on a time-bound basis. Every decision must have evidence, an owner, a deadline, and review conditions.

## 1. Distinguishing Gaps, Active Issues, and Risks

Before scoring, the exact nature of the finding must be identified:

| Concept | Meaning | Example |
|---|---|---|
| Gap | A requirement or control that has not been fully met | No evidence of a restore drill |
| Nonconformity | Actual state fails to meet a defined requirement or criterion | The on-call roster lacks a backup as required by policy |
| Issue | A problem that has already occurred or is actively causing impact | A P1 alert failed to page the on-call responder |
| Risk | The likelihood that a future event will cause consequences | The next P1 incident may not be acknowledged on time |
| Assumption | Something treated as true without sufficiently strong evidence | The provider will maintain current quotas during peak season |
| Limitation | A condition that reduces the ability to verify or control | Restore was only tested on a small dataset |

An active issue must be handled immediately through the incident or defect process. At the same time, an issue may indicate a broader risk. For example, a single failed page is an issue; the possibility that any after-hours P1 fails to reach the right person is a risk that must be assessed.

Do not assign a probability to an incident that has already occurred as though it could only happen in the future. Record the issue and separately assess the risk of recurrence, spread, or further consequences.

## 2. Writing Findings as Clear Risk Statements

A risk statement should state the cause, the event that could occur, and the consequence:

**Because of [cause/condition], [event] may occur, leading to [consequence].**

Examples:

- Because backups have never been restore-tested, the database may not recover within RTO, leading to order processing disruption beyond commitments.
- Because the provider quota is shared with batch jobs, the payment flow may be throttled during peak hours, leading to failed transactions.
- Because the alert lacks a backup route, a P1 incident may go unacknowledged when the primary on-call does not respond, leading to prolonged recovery time.

Avoid overly generic descriptions such as "there is a database risk" or "monitoring is not good." A good statement helps reviewers understand what could happen, under what conditions, and who is affected.

## 3. Identifying Scope and Impacted Parties

Impact is not just the number of servers or components. Consider:

- Affected services, functions, and business workflows.
- Customers, tenants, users, or geographic regions.
- Data, transactions, assets, or sensitive information.
- Dependencies and downstream services.
- Contractual obligations, SLA/SLOs, and legal/regulatory requirements.
- Operations teams, support desk, and vendors.
- Potential to cascade from a single component to the entire system.
- Timing of occurrence, such as peak hours or financial close periods.

A defect affecting only one tenant can still have severe impact if that tenant processes critical transactions. Conversely, an inaccurate dashboard alert may affect many viewers without directly disrupting the service.

Known scope must be distinguished from undetermined scope. If blast radius cannot yet be determined, explicitly record the uncertainty and avoid scoring impact low merely because evidence of wide scope is lacking.

## 4. Assessing Impact Across Multiple Dimensions

Impact is the consequence if the risk materializes. Assess across multiple dimensions rather than relying on a single metric such as downtime.

| Impact Dimension | Assessment Question |
|---|---|
| Availability | How long and how broadly is the service or function unavailable? |
| Data integrity | Is data lost, duplicated, corrupted, or irreconcilable? |
| Confidentiality/security | Is data exposed, control lost, or unauthorized access possible? |
| Financial | Is there revenue loss, incurred cost, or erroneous transactions? |
| Customer/business | Can customers continue their work, or is there a workaround? |
| Compliance/legal | Does it violate contractual obligations, regulations, or reporting deadlines? |
| Safety | Is there a risk of harm to people or property? |
| Reputation | Could it erode trust or cause public impact? |
| Recovery | Can recovery occur within RTO/RPO and existing resources? |
| Operational load | Does the operations team have capacity to handle it and sustain workarounds? |

Select the impact level based on the most severe substantiated dimension, or according to an organization-approved aggregation rule. Do not average dimensions to dilute a severe consequence such as data loss or a safety violation.

## 5. Defining the Impact Scale

A five-level scale can be used as a starting point:

| Level | Name | Reference Description |
|---|---|---|
| 1 | Negligible | Very minor effect; does not disrupt critical workflows; handled in day-to-day operations |
| 2 | Low | Limited impact; clear workaround; does not breach critical commitments |
| 3 | Moderate | A function or user group is degraded; requires coordinated handling and may affect SLOs |
| 4 | High | Multiple customers or critical flows affected; risk of breaching SLA/RTO or recoverable data loss |
| 5 | Critical | Core service down broadly, unrecoverable data loss, safety impact, or severe breach |

Time thresholds, customer counts, and financial values must be defined per organization and service tier. Do not apply this generic description as a mandatory policy for every system.

If a risk can cause Level 5 impact even at low probability, keep the impact rating high. Low probability does not change the severity of the consequence if the event actually occurs.

## 6. Assessing Likelihood Within a Time Horizon

Likelihood is the probability that a risk occurs within a defined time period or set of conditions. Do not rate something as "possible" without stating a time horizon.

Example five-level scale:

| Level | Name | Reference Description |
|---|---|---|
| 1 | Rare | Occurs only under exceptional conditions; no recent signs and controls are proven |
| 2 | Unlikely | Could occur but infrequently; requires multiple conditions to coincide |
| 3 | Possible | Precedent exists or triggering conditions may occur during normal operations |
| 4 | Likely | Repeated signs observed, weak controls, or frequent triggering conditions |
| 5 | Almost certain | Triggering conditions appear frequently or the event has recurred multiple times within the assessment time horizon |

This scale must be tied to a time horizon, such as the next 12 months or one operational cycle. For release readiness, likelihood can be assessed during rollout and the initial operating period.

Do not treat "never happened before" as sufficient evidence to score Rare. The organization may not have observed it due to weak monitoring, short operating history, or untested conditions.

## 7. Using Evidence to Estimate Likelihood

Possible sources of evidence include:

- Incident and problem history.
- Alerts, metrics, logs, and traces.
- Dependency/provider failure frequency.
- Results of load, resilience, failover, and restore tests.
- Quota or capacity consumption rates.
- Manual operation error rates.
- Audit and access review findings.
- Change failure rate and rollback history.
- Count of SLO or error budget breaches.
- Environmental conditions, seasonality, and the business calendar.

Record the data time window, completeness, and source. If logs are retained for only 7 days, do not conclude there were no incidents for the entire year.

For new systems without history, use threat/failure analysis, data from similar dependencies, controlled testing, and expert judgment. Mark confidence as low if the estimate relies heavily on assumptions.

## 8. Distinguishing Likelihood from Detectability and Velocity

Likelihood answers how probable it is that an event occurs. Detectability answers whether the team will detect it in time. Velocity describes how quickly impact spreads or escalates in severity.

The three factors are related but should not be collapsed into a single concept:

- A low-probability defect that is hard to detect may persist for a long time before causing consequences.
- A frequent defect that is detected and self-heals quickly may have lower residual impact.
- A defect that spreads within seconds requires faster containment than one that grows gradually over several days.

If detectability or velocity is used to adjust priority, record the scores and aggregation rules separately. Do not quietly inflate likelihood just because consequences are hard to detect.

## 9. Distinguishing Inherent Risk and Residual Risk

Assessments should account for existing controls:

- **Inherent risk:** the level of risk before accounting for controls.
- **Control effectiveness:** the degree to which a control can prevent, detect, or reduce impact.
- **Residual risk:** the level of risk remaining after accounting for controls that are operating and evidenced.

For example, a database faces a risk of data loss from storage failure. Replication and backups can reduce the likelihood of permanent data loss; however, if backups have never been restore-tested, the control cannot be considered to have proven full effectiveness.

Do not lower the residual risk score simply because a control is documented. Evidence is required that the control is properly implemented, has an owner, is monitored, and has been tested under representative conditions.

## 10. Assessing Control Quality

For each control, examine:

- Does the design address the exact failure mode?
- Is the control deployed across all required scope?
- Can it be bypassed or disabled?
- Are there logs/metrics proving it operates?
- Does someone receive an alert when the control fails?
- Has it been tested in a representative environment and under representative conditions?
- Does it share the same failure domain as the component it protects?
- Does it have a review schedule, maintenance plan, and owner?

Controls can be classified as Effective, Partially effective, Ineffective, or Not verified. If unverified, do not treat a control as Effective.

A control may reduce likelihood without reducing impact. For example, backups can improve recoverability after data corruption but do not prevent corruption from occurring. The analysis must specify which part of the risk the control affects.

## 11. Impact and Likelihood Matrix

A 5x5 matrix helps teams sort risks along two dimensions. A simple calculation multiplies the impact score by the likelihood score:

\[
Risk\ Score = Impact \times Likelihood
\]

Example banding:

| Score | Reference Band |
|---:|---|
| 1–4 | Low |
| 5–9 | Medium |
| 10–16 | High |
| 17–25 | Critical |

The thresholds above are examples only. The organization must approve the scoring scale, color bands, override rules, and risk appetite. Do not treat multiplication as exact statistical probability; it is a qualitative ranking tool.

### Reference Matrix

| Likelihood ↓ / Impact → | 1 Negligible | 2 Low | 3 Moderate | 4 High | 5 Critical |
|---|---:|---:|---:|---:|---:|
| 5 Almost certain | 5 | 10 | 15 | 20 | 25 |
| 4 Likely | 4 | 8 | 12 | 16 | 20 |
| 3 Possible | 3 | 6 | 9 | 12 | 15 |
| 2 Unlikely | 2 | 4 | 6 | 8 | 10 |
| 1 Rare | 1 | 2 | 3 | 4 | 5 |

The matrix must not be used to downplay risks with unacceptable consequences. For instance, a Level 5 impact risk may require mandatory escalation even when likelihood is Level 1.

## 12. Override Rules and Unacceptable Conditions

Certain findings must be handled under mandatory thresholds regardless of total score:

- Material legal or contractual violations.
- Risk of harm to people or property.
- Loss of critical data with no proven recovery method.
- Uncontrolled production access.
- Inability to detect or respond to critical incidents.
- Failure to meet mandatory service-tier or customer requirements.
- No accountable owner for a service or critical risk.

Override rules must be documented in policy. When applied, state clearly which criterion was triggered and who has decision authority.

Do not use average scores to offset a critical failure with many passing low-importance criteria.

## 13. Prioritizing Remediation Across Multiple Gaps

When there are multiple findings, prioritize based on:

- Residual risk and the extent to which it exceeds risk appetite.
- Impact on critical workflows and customers.
- Time remaining before production or a business event.
- Velocity at which the risk could become an incident.
- Detectability and containment capability.
- Common dependencies that could trigger multiple findings simultaneously.
- Remediation cost and duration.
- Certainty/confidence of evidence.

A finding with a moderate score that is a prerequisite for other components may need to be addressed first. For example, missing break-glass access can render all other DR plans unexecutable.

Action priority should be distinguished from risk rating. Risk rating describes the level of risk; priority describes the execution order of work. A high risk may require urgent action, yet that action may need to be split into immediate containment first and a permanent fix afterward.

## 14. Risk Treatment Options

After assessment, the organization may choose one or a combination of options:

| Treatment | Meaning | Example |
|---|---|---|
| Avoid | Change plans to eliminate the risk-creating activity | Do not enable a feature that lacks data controls |
| Mitigate / Reduce | Reduce likelihood or impact | Add alerts, rate limits, backups, or failover |
| Transfer / Share | Shift or share part of the consequence via contract/insurance | Support contract with a provider |
| Accept | Accept residual risk within delegated authority | Accept a non-critical suboptimal function for a limited term |
| Defer | Postpone activity or decision until further evidence is obtained | Delay new region rollout until quota testing is complete |

Transfer does not eliminate operational accountability. Contracting a provider or buying insurance does not remove customer impact or the service owner's obligations.

Acceptance must have a rationale and an expiration date. Deferral must have conditions for re-deciding so findings do not stay open indefinitely.

## 15. Creating a Verifiable Remediation Plan

A remediation plan should specify:

- Risk/finding ID.
- Selected treatment.
- Specific actions and scope.
- Owner and contributors.
- Priority and deadline.
- Dependencies and prerequisites.
- Expected risk reduction.
- Acceptance criteria.
- Evidence to be provided.
- Retest plan.
- Expected residual risk after completion.

Examples:

| Finding | Action | Closure Evidence |
|---|---|---|
| Backup not restore-tested | Conduct restore rehearsal with a representative dataset | Restore report, integrity check, and measured RTO/RPO |
| P1 alert missing backup route | Configure escalation to backup on-call | Test page acknowledged by primary/backup |
| Unclear provider quota | Confirm quota scope/reset and test throttling | Provider confirmation, 429 test, and dashboard |
| No rollback boundary for migration | Rehearse migration and identify point of no return | Migration plan, decision gate, and recovery test |

Do not close a finding simply because an action was assigned or code was merged. Acceptance criteria must be verified and residual risk updated with new evidence.

## 16. Conditional Risk Acceptance

Risk acceptance is a deliberate decision by an authorized party that residual risk is permitted to exist within a defined scope and timeframe.

An acceptance record requires:

- Risk ID and description.
- Impact, likelihood, rating, and confidence level.
- Existing controls and residual risk.
- Reason it is not resolved prior to production.
- Workarounds/mitigations and their limitations.
- Accountable person for the risk (risk owner).
- Authorized approver.
- Scope across service, tenant, region, or release.
- Start date, expiration date, and review date.
- Triggers that invalidate the acceptance.
- Long-term remediation plan and budget/resources, if applicable.

Acceptance must never be assumed to be permanent approval. Upon expiration, architectural changes, traffic increases, or related incidents, it must be reassessed.

## 17. Distinguishing Risk Owner and Action Owner

These two roles may differ:

- **Risk owner:** accountable for tracking the risk, selecting treatment, and ensuring the risk stays within tolerance.
- **Action owner:** executes specific tasks to address or reduce the risk.

For example, the Service Owner may be the risk owner for the risk of missing RTO; the Platform Team is the action owner implementing backup/restore automation. The Service Owner remains accountable for confirming residual risk after the action is completed.

Do not shift full risk accountability onto an engineering team merely because that team is implementing the remediation.

## 18. Risk-Based Escalation

A risk must be escalated when:

- The rating exceeds allowed thresholds.
- Impact may exceed risk appetite.
- There is no owner, or the owner lacks authority to address it.
- Remediation deadlines slip.
- Residual risk increases due to changes in load, architecture, or dependencies.
- An incident or near miss shows likelihood is higher than expected.
- New evidence alters the assessment.
- The risk spans multiple services or organizational units.

Escalation paths may include the Service Owner, Engineering Manager, Security/Compliance, Business Owner, Risk Committee, or release approver. Role titles depend on organizational structure; responsibilities and response SLAs must be clear.

Critical risks should not wait for a scheduled ORR meeting if immediate action is needed. An urgent escalation can be opened and the record updated once impact is under control.

## 19. Linking Risk to the Readiness Decision

Risk ratings support, but do not automatically determine, Go/No-go. The decision must consider:

- Are mandatory requirements met?
- Is residual risk within tolerance?
- Are mitigations sufficiently effective and tested?
- Can the team detect and contain the risk if it occurs?
- Does the acceptor hold appropriate authority?
- Is acceptance bounded in scope and time?
- Are pre-release conditions verifiable?

A reference decision classification:

| Decision | Conditions |
|---|---|
| Go | Mandatory gates pass; residual risk is within tolerance and has an owner |
| Conditional Go | Remaining risks are accepted by proper authority, with clear mitigations, deadlines, and triggers |
| Hold | More evidence or action completion is needed before deciding |
| No-go | Mandatory blocker exists, risk exceeds tolerance, or no safe measure is available |

Conditional Go is not a rebranding of No-go. Conditions must be specific, measurable, owned, and must not violate a mandatory requirement.

## 20. Managing the Risk Register

The risk register is the central tracking source for risks and decisions. A record should include:

| Field | Content |
|---|---|
| Risk ID | Stable identifier |
| Title/statement | Description of cause, event, and consequence |
| Service/scope | Service, region, tenant, or workflow |
| Category | Availability, data, security, dependency, capacity, operations, etc. |
| Impact | Level and impact dimension |
| Likelihood | Level, time horizon, and basis |
| Inherent rating | Assessment prior to controls |
| Controls | Existing controls and evidence |
| Residual rating | Assessment after controls |
| Confidence/uncertainty | Confidence level and unknowns |
| Treatment | Avoid, mitigate, transfer, accept, or defer |
| Risk owner | Accountable owner for the risk |
| Action owner | Assignee for each action |
| Due/review/expiry | Key milestone dates |
| Status | Open, treating, accepted, monitoring, closed, or expired |
| Decision/evidence | Decision and evidence links |

Do not delete closed risks if history is needed. Transition the status and record closure evidence so changes can be traced over time.

## 21. Tracking Risk Changes Over Time

Risk ratings can change when:

- Traffic or customer count grows.
- SLOs, RTO, RPO, or contracts change.
- Providers reduce quotas or change support tiers.
- Dependencies or regions are added.
- Alerts, backups, or controls fail.
- New incidents, near misses, or audit findings occur.
- Remediation actions are delayed or fail.
- A control expires or loses its owner.

Event-based review triggers and periodic cadences should be defined. Accepted risks must be reviewed before expiration rather than waiting for an incident.

Trend tracking helps detect rising risks even before the current rating crosses a threshold. For example, 40% remaining quota with a tripled consumption rate can exhaust the quota before reset.

## 22. Recording Uncertainty and Data Quality

Scores can create an illusion of greater precision than reality warrants. Record the confidence level:

- **High confidence:** complete data, tested controls, and relatively stable conditions.
- **Medium confidence:** evidence exists, but some assumptions remain or coverage is incomplete.
- **Low confidence:** data is missing, the environment is non-representative, or controls are unverified.

With low confidence, do not automatically raise or lower likelihood. Explicitly document the unknowns, use conservative scenarios for planning if needed, add tests/data, and keep status as inconclusive until an evidentiary basis exists.

Record who performed the assessment, when, data sources, and assumptions. If multiple experts provide differing ratings, retain the dissenting views and their rationale instead of keeping only an average score.

## 23. Examples of Classifying Gaps

### Example A: Secondary Dashboard Missing a Chart

- Impact: low; does not affect incident detection because primary alerts and metrics still work.
- Likelihood: chart is frequently missing during certain views.
- Treatment: fix dashboard via backlog; may not be a blocker if alternative ways exist to view the metric.
- Decision: time-bound acceptance with an owner and deadline.

### Example B: Backup Lacks Restore Evidence

- Impact: critical if the database is lost and RTO/RPO are missed.
- Likelihood: unclear; no evidence of corruption/restore failure yet, but the procedure has not been verified either.
- Confidence: low due to lack of rehearsal.
- Treatment: restore rehearsal with representative data, integrity checks, and measured RTO/RPO.
- Decision: typically Hold/No-go for services with critical data until evidence is obtained or appropriate-level risk acceptance is granted.

### Example C: Provider Quota Shared Between Batch and Transactions

- Impact: high if the transaction flow is throttled.
- Likelihood: possible/high if batch runs during peak hours.
- Controls: no reservation or distributed limiter yet.
- Treatment: separate quota pools if possible, throttle batch, add limiter and usage alerts.
- Decision: Conditional Go only once mitigations are tested and the owner accepts residual risk.

### Example D: Primary On-Call Lacks Backup

- Impact: high or critical for a 24x7 service.
- Likelihood: depends on time off, connectivity loss probability, and page frequency.
- Treatment: add backup rotation, test paging, and update escalation.
- Decision: fails mandatory coverage requirement unless an approved alternative exists.

These examples illustrate the line of reasoning. Final ratings must be based on service tier, actual data, and risk policy.

## 24. Example Risk Register

~~~yaml
risks:
  - id: RISK-OPS-021
    statement: "Because restore has not been tested, the database may not recover within RTO, leading to transaction disruption."
    scope: "orders-production"
    category: data-recovery
    assessment:
      impact: 5
      likelihood: 3
      inherent_score: 15
      confidence: low
    controls:
      - name: daily-backup
        effectiveness: partially-verified
        evidence: "backup-job-report"
    residual:
      impact: 5
      likelihood: 3
      score: 15
    treatment: mitigate
    risk_owner: service-owner
    actions:
      - id: ACT-OPS-088
        owner: database-team
        due: "2026-12-10"
        acceptance: "Restore rehearsal meets approved RTO/RPO"
    decision:
      status: hold
      approver: service-readiness-owner
~~~

This is a structural example, not a mandatory schema. Scores and owner names are illustrative placeholders; real records must use actual IDs, evidence references, and authorized individuals.

## 25. Common Mistakes in Risk Classification

- **Scoring likelihood only:** overlooks severe consequences if the event occurs.
- **Scoring impact only:** fails to distinguish frequent risks from very rare ones.
- **Omitting the time horizon:** likelihood scores become non-comparable.
- **Using averages to mask severe consequences:** a Level 5 impact dimension gets watered down.
- **Treating "never occurred" as Rare:** weak monitoring may simply fail to record events.
- **Lowering scores based on documentation alone:** controls are not deployed or tested.
- **Confusing an issue with a risk:** an ongoing problem is not handled as an incident.
- **Omitting uncertainty:** scores appear certain despite missing data.
- **Failing to separate risk owner and action owner:** no one is accountable for residual risk.
- **Indefinite acceptance:** exceptions lack expiry or review triggers.
- **Using risk scores as automatic decisions:** ignores policy, risk appetite, and approval authority.
- **Failing to update after changes:** stale ratings no longer reflect current load and dependencies.

## 26. Integrating Risk Classification into Operational Readiness Review

The ORR must confirm that gaps have been described, assessed, and decided according to their level of impact.

| Review Domain | Question to Answer | Appropriate Evidence |
|---|---|---|
| Finding quality | Are gaps, issues, nonconformities, and risks distinguished? | Finding register and risk statements |
| Impact | What is the impact on customers, data, SLAs, safety, and business flows? | BIA, impact assessment, and service tier |
| Likelihood | Are there a time horizon and historical/test evidence? | Incident history, telemetry, and test results |
| Controls | Are controls effective and verified? | Control evidence, audits, and exercise reports |
| Residual risk | Is post-control risk within tolerance? | Risk matrix and residual assessment |
| Uncertainty | Are assumptions and unknowns disclosed? | Limitation/assumption register |
| Treatment | Is there a plan to avoid, mitigate, transfer, or accept? | Remediation plan and mitigation evidence |
| Ownership | Are the risk owner and action owner assigned? | RACI and action tracker |
| Acceptance | Is the acceptor authorized, and are scope and expiry clear? | Risk acceptance record |
| Escalation | Are risks exceeding thresholds escalated to the right level? | Escalation record and decision log |
| Readiness | Which gates drive Go/Conditional/Hold/No-go? | ORR decision record |
| Review | Does the risk have update triggers and a review date? | Risk register and review schedule |

Before the review meeting, the Service Owner should prepare the finding register, impact/likelihood rationale, control evidence, residual risk, remediation plan, acceptance records, and recommended decision. Findings with critical impact, low confidence, or mandatory requirements must be highlighted for decision makers.

If evidence is insufficient to estimate likelihood, do not arbitrarily fill in a low score. Record the uncertainty, identify needed data/tests, and decide whether Hold or escalation is required.

## 27. Gap Classification Checklist

1. Findings are distinguished as gap, nonconformity, issue, risk, assumption, or limitation.
2. Risk statements specify cause, event, and consequence.
3. Affected services, workflows, customers, data, and dependencies are identified.
4. Impact is evaluated across availability, integrity, security, financial, compliance, and operational dimensions.
5. Likelihood has a clear time horizon.
6. Likelihood is grounded in incident history, telemetry, tests, or documented assumptions.
7. Detectability, velocity, and blast radius are considered separately.
8. Inherent risk and residual risk are distinguished.
9. Control effectiveness has evidence, not just documentation.
10. Risk matrix, score bands, and override rules follow approved policy.
11. Risks exceeding appetite or mandatory thresholds are escalated.
12. Treatments specify goals, owner, deadline, and acceptance criteria.
13. Risk owner and action owner are assigned separately when needed.
14. Risk acceptance has an authorized acceptor, scope, expiry, and review trigger.
15. Confidence, uncertainty, and assumptions are disclosed.
16. Go/Conditional Go/Hold/No-go ties to readiness gates and evidence.
17. The risk register preserves history and is updated when load, architecture, or dependencies change.
18. Findings are closed only with evidence and re-evaluated residual risk.

Classifying gaps by impact and likelihood helps teams focus on risks that could prevent the service from meeting operational commitments. When assessments rely on scope, data, control effectiveness, and uncertainty—while tying every decision to an owner, deadline, and evidence—the ORR can produce clear and accountable deployment decisions.
