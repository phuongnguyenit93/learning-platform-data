# Expiration and Renewal of Risk Exceptions

A risk exception allows an organization to temporarily not meet an internal requirement within an approved scope, conditions, and validity period. The validity period is a core element of an exception decision: it limits how long the organization accepts a deviated state, creates checkpoints forcing re-evaluation of risk, and drives remediation plans. Renewal is only appropriate when the need for an exception persists, risk is re-assessed, compensating controls remain effective, and an authorized party approves the new duration.

In the **SECURITY_GOVERNANCE_RISK** program, managing expiration and renewal ensures exceptions do not linger indefinitely in the register. Organizations must monitor expiry dates, review points, remediation progress, approval conditions, and residual risk. Once an exception expires, the old decision is no longer grounds to continue deviating. The unit must return the asset to compliance, halt or restrict operations per policy, or finalize a fresh decision under proper authority before the old period ends.

## 1. Why Must Exceptions Have an Expiry Date?

Exceptions are usually granted to bridge a temporary gap: legacy systems do not support a new control, a project is migrating platforms, a vendor needs time for changes, or an alternative measure is being deployed. Without an expiry date, temporary status can turn into standard practice, allowing risk to persist longer than expected and eroding compliance discipline.

An expiry date establishes a governance control gate. Ahead of this milestone, the organization must choose one direction: verify the requirement is met and close the exception; submit a justified renewal; change the solution or operational scope; or revoke the exception and stop the deviation. Recording expiry dates also enables advance alerts, accountability assignment, and reporting of approaching-overdue cases.

### 1.1. Goals of Expiration Management

- Limit how long risk is accepted in a non-compliant state.
- Ensure compensating controls are maintained throughout active validity.
- Establish concrete deadlines for remediation plans and resource allocation.
- Force the risk owner to revisit context, risk severity, and assumptions prior to expiry.
- Give leadership visibility into expiring, overdue, or repeatedly renewed exceptions.
- Reduce the risk of an old exception continuing in use after systems, data, or vendors have changed.
- Produce evidence showing the organization monitors risk acceptance decisions.

### 1.2. Do Not Assume Risk Vanishes on the Expiry Date

When the expiry date arrives, the underlying cause or weakness may still exist. The expiry date only terminates authorization for the deviation. It does not automatically fix configurations, purge data, revoke accounts, or lower risk. If the organization keeps operating non-compliantly without a valid new decision, that becomes an unauthorized deviation requiring handling and escalation.

## 2. Distinguishing Timestamps in Exception Records

A record may contain several critical dates. Never use a single date field to represent them all.

| Timestamp | Meaning | Question Answered |
|---|---|---|
| Request date | Date the unit submits the exception request | When was the need entered into the workflow? |
| Approval date | Date the authorized approver makes a decision | When was the decision approved? |
| Effective date | Date the exception takes effect per decision | From when is the deviation permitted within approved scope? |
| Expiration date | Final date the exception remains valid | When does permission to use the exception end? |
| Review date | Checkpoint for status, risk, and conditions during validity | When must it be re-evaluated before expiry? |
| Remediation milestone | Completion date for a task in the treatment plan | What progress must be achieved prior to closure or renewal? |
| Target closure date | Projected date to finish remediation and close the record | When is compliance expected to be restored? |
| Renewal submission date | Date the renewal package is submitted | Is there enough review time before expiry? |
| Renewal approval date | Date the new renewal decision is approved | When was the new validity officially accepted? |

The review date typically precedes the expiration date. Target closure date may precede expiration to leave a verification buffer. Expiration dates should not change automatically simply because remediation plans updated or a renewal request was submitted.

### 2.1. Defining Exact Expiration Timing

Rules must specify whether the expiry date applies through start-of-day or end-of-day, the applicable time zone, and how holidays or system downtime are handled. For multi-region exceptions, store timestamps in a uniform standard and display consistently in user time zones.

For example, if a decision reads "valid through end of day 30/09," the record must specify the corresponding time zone and cutoff hour. Avoid letting parties interpret local end-of-day differently.

## 3. Principles for Setting Exception Validity

Validity periods must be sufficient to complete necessary work while bounded by risk severity. Avoid picking long durations just to reduce review frequency, and avoid setting durations too short to finish a realistic plan.

### 3.1. Base on Residual Risk Level

The higher the risk, the more sensitive the data, the more critical the service, or the weaker the compensating controls, the shorter the validity period, the more frequent the monitoring, and the higher the approval tier typically needed. Some risk types may not be eligible for exceptions under policy or applicable obligations.

### 3.2. Base on Verifiable Remediation Plans

Validity must tie to concrete tasks, dependencies, and resources. For example, a system upgrade requires milestones for design completion, testing, cutover, and verification. A plan stating only "will upgrade in the future" is insufficient basis for setting validity.

### 3.3. Base on Compensating Control Effectiveness

If compensating controls can only run for a limited window or rely on a vendor, the validity period must account for those limits. If compensating controls cannot be sustained or lack evidence, the organization must shorten validity, add controls, or reject the exception.

### 3.4. Respect External Obligations

Internal exceptions cannot self-waive laws, regulations, contractual obligations, or customer commitments. If compliance deadlines are set externally, internal decisions cannot extend those deadlines. Legal, Compliance, and Privacy must clarify applicable boundaries prior to approval.

### 3.5. Impose Renewal Limits

Organizations should define maximum duration per exception, renewal count caps, or escalation triggers for prolonged exceptions. Limits must align with appetite, tolerance, asset types, and obligations. No single universal number fits every organization or every risk.

### 3.6. Do Not Set Validity Solely on Project Schedules

Project completion dates can slip due to budget, vendor delays, or technical dependencies. Exception validity must be determined based on risk and control capability—not automatically tracking new project dates. If a project slips, the unit must submit a re-assessment before the exception expires.

## 4. Expiration and Renewal Management Lifecycle

Management must begin immediately upon exception approval. Monitoring only in the final week may leave insufficient time to gather evidence, assess risk, and secure approval.

```mermaid
flowchart TD
    A[Approve exception and record expiry date] --> B[Deploy compensating controls]
    B --> C[Monitor metrics and remediation milestones]
    C --> D[Pre-expiry alerts]
    D --> E[Review status and risk]
    E --> F{Requirement met?}
    F -->|Yes| G[Verify evidence and close exception]
    F -->|No| H{Grounds for renewal?}
    H -->|Yes| I[Prepare renewal record and re-assess]
    I --> J[Approve under proper authority]
    J --> K{Approved?}
    K -->|Yes| L[Update new validity and continue monitoring]
    K -->|No| M[Remediate immediately, restrict, or halt operations]
    H -->|No| M
    L --> C
```

### 4.1. Upon Exception Approval

Approvers and GRC must ensure the record contains start date, expiry date, review date, risk owner, control owner, remediation actions, and termination conditions. The system must save the decision and notify accountable parties.

### 4.2. During the Exception Period

The risk owner monitors residual risk and remediation progress. The control owner maintains compensating controls and provides evidence. The action owner updates task milestones. GRC tracks deadlines, alerts, and record completeness.

### 4.3. Before the Expiry Date

The system dispatches alerts per configured schedules. The unit must verify actual status, collect evidence, re-assess risk, and propose closure, renewal, or termination. Allow adequate time for review and approval; submitting last-minute requests confers no right to extend the exception.

### 4.4. On the Expiry Date

If the exception has been validly closed or renewed prior to expiry, update statuses accordingly. Without a new decision and with the original requirement unmet, the exception transitions to Expired. The unit must trigger pre-defined options: restore compliance, suspend or restrict operations, or invoke an emergency mechanism if eligible.

### 4.5. Post-Expiry

GRC must identify overdue exceptions, escalate per timelines, and track remediation actions. Never delete records or alter expiry dates to conceal overdue standing. Retain history for trend analysis and root-cause identification of resolution delays.

## 5. Pre-Expiry Alerts

Alerts give units sufficient lead time to act. Organizations may use multiple reminder milestones depending on risk severity and approval cycle length.

### 5.1. Designing Alert Schedules

Illustrative example:

| Milestone | Recipients | Expected Action |
|---|---|---|
| 60 days prior | Risk owner, action owner, asset/service owner | Confirm remediation progress, dependencies, and completion feasibility |
| 30 days prior | Risk owner, GRC, control owner | Initiate risk review, compensating control effectiveness check, and renewal need |
| 14 days prior | Intended approver, GRC, and unit management | Finalize package, consult relevant functions, and submit for decision |
| 7 days prior | Risk owner and management | Check approval status, prepare fallback if unrenewed |
| Expiry date | Risk owner, GRC, control owner | Verify new decision or execute expiry fallback |
| Post-expiry per threshold | Senior management / escalation point | Handle overdue exception and monitor urgent remediation |

Milestones above are illustrative. Short-term exceptions require tighter alert schedules; high-risk cases or complex approvals may need earlier starts. Configure milestones to match realistic review durations.

### 5.2. Alert Contents

Notifications should state:

- Exception ID, title, and scope.
- Expiry date, time zone, and days remaining.
- Risk owner, action owner, control owner, and approver.
- Residual risk level and critical conditions.
- Open remediation milestones and current progress.
- Compensating control status and latest evidence.
- Required actions, recipients, and response deadline.
- Link to the access-controlled record.

Avoid sending full sensitive exception details via email when recipients do not need them. Notifications can contain a summary and a link to the GRC platform.

### 5.3. Handling Unanswered Alerts

If owners fail to respond by the deadline, the system must resend reminders and escalate per policy. Lack of response never counts as approval for renewal or risk acceptance. GRC must retain alert history, recipients, and outcomes to prove oversight mechanisms operated.

## 6. Conditions for Considering Renewal

Renewal is a fresh decision grounded in current context. Never treat it as simply updating a date in the system.

A renewal request should only be considered when:

- The need for the exception still exists and is backed by concrete rationale.
- The original requirement remains active and continues applying to the asset or activity.
- Full compliance remains infeasible in the remaining time despite evaluating reasonable options.
- Risk is re-assessed and remains within limits an authorized tier can accept.
- Compensating controls remain operational with fresh evidence.
- The remediation plan shows progress, resources, and new verifiable milestones.
- No legal or contractual obligation prohibits extending the deviation.
- The new renewal duration fits policy and delegation matrices.

If any material condition is unmet, consider rejecting renewal, strengthening controls, narrowing scope, or halting related operations.

### 6.1. Acceptable Rationales to Review for Renewal

Examples of rationales requiring assessment:

- The vendor confirmed an upgrade schedule, yet documented technical changes shifted deployment timing.
- System migration requires finishing security and business testing to avoid creating greater risk.
- Third-party dependencies or budget approvals faced unexpected delays alongside suitable handling plans and compensating controls.
- An alternative solution was selected but requires phased rollout time.

Rationales are only inputs for review—they do not automatically grant renewal rights. The unit must substantiate completed actions and explain why completion before expiry was impossible.

### 6.2. Insufficient Rationales

- "No time to address yet" without a concrete plan, resources, or milestones.
- "System is running stably" without assessing risk scenarios.
- "No incidents have occurred" used as sole proof that risk is low.
- "Vendor hasn't replied" without vendor management plans or escalation.
- "Renewal request already submitted" without actual approval.
- "Exception was approved previously" without re-evaluating current context.
- "All units do it this way" without formal decisions or grounds.

## 7. Renewal Request Package Contents

The renewal record must show approvers current standing, what changed, why extra time is needed, and how risk will be managed in the new period.

| Field | Information to Provide |
|---|---|
| Exception ID | Current record ID; never create a fresh record to evade history |
| Original approval | Initial decision, approver, date, and conditions |
| Current expiration date | Currently active expiry date |
| Renewal period requested | Proposed new duration and calculation basis |
| Reason for delay | Cause of incomplete remediation, with evidence |
| Progress to date | Completed work, achieved milestones, and evidence |
| Remaining work | Remaining tasks, dependencies, executors, and resources |
| Updated risk assessment | Likelihood, impact, residual risk, and new assumptions |
| Compensating controls | Status, test results, owners, and latest evidence |
| Scope changes | Changes to assets, data, users, vendors, or environments |
| Incident / finding history | Incidents, alerts, findings, or control failures during the exception |
| Updated treatment plan | New remediation milestones, completion criteria, and contingencies |
| Exit / fallback plan | Steps if denied renewal or if the plan slips further |
| Risk owner recommendation | Recommendation and rationale from the risk owner |
| Required approvals | Approval tier, Legal/Compliance consultation, and conditions |

Records must update from current data—never copy old records verbatim and swap dates. If scope changed, determine whether the old exception still applies or requires a new decision per workflow.

## 8. Renewal Assessment and Approval Process

### 8.1. Step 1 – Initiate Request Before Expiry

The risk owner or requester initiates the request at the alert milestone. The system checks whether the exception remains valid, the requester holds authority, and mandatory fields are complete.

### 8.2. Step 2 – Verify Remediation Progress

The action owner supplies completed deliverables, evidence, remaining tasks, and delay reasons. GRC or the coordinator compares progress against the previously approved plan. Where meaningful progress is lacking, the record must state root causes and management actions.

### 8.3. Step 3 – Re-Assess Risk

The risk owner evaluates likelihood, impact, scope, dependencies, and residual risk. Determine whether incidents or changes to threats, vulnerabilities, data, systems, or vendors occurred during the exception. Risk can rise even while compensating controls are performed.

### 8.4. Step 4 – Check Compensating Controls

The control owner supplies the latest operating evidence. Assessment examines design, deployment scope, cadence, check results, and failures. If controls did not operate as committed, do not keep the old rating by default.

### 8.5. Step 5 – Consult on Obligations and Dependencies

Consult Legal, Compliance, Privacy, Procurement, or Vendor Management where relevant. Check contract clauses, legal duties, mandatory deadlines, customer commitments, and data transfer limits. If non-exemptible limits apply, renewal must be rejected or the approach changed.

### 8.6. Step 6 – Evaluate Alternatives

Before renewing, assess whether scope can narrow, features can be disabled, data migrated, workflows altered, controls added, or systems switched. If only a subset of assets still needs the exception, narrow the renewal scope.

### 8.7. Step 7 – Submit to Proper Approval Tier

Approval tier depends on residual risk, renewal duration, criticality, renewal history, conditions, and authority. Repeated renewals, high risks, or incidents require escalation per the delegation matrix.

### 8.8. Step 8 – Record Decision and Update Record

Decisions must state approved, conditionally approved, more info required, or rejected; new duration; conditions; owners; review milestones; and approver. The system preserves old validity dates and history for traceability. Update the expiry date only after the new decision receives valid approval.

### 8.9. Step 9 – Communicate and Monitor the New Phase

Notify risk owners, control owners, action owners, operations units, and stakeholders. Update alerts, dashboards, and review schedules. If prerequisites remain incomplete, clearly indicate the new duration is not yet active or the exception is not yet cleared for continuation.

## 9. Renewal, Rejection, and Expiration Decisions

Approvers need clear choices so every record is not rubber-stamped for renewal.

| Decision | When Appropriate | Next Action |
|---|---|---|
| Approve renewal | Risk within bounds, compensating controls effective, new plan credible | Update new validity, conditions, and review schedule |
| Conditional approval | Can continue in narrow scope if specific conditions finish | Track prerequisites, suspend if unmet |
| Request more information | Missing evidence or insufficient assessment | Keep pending; do not treat as renewed |
| Reject renewal | Risk exceeds limits, no progress, or lacks valid grounds | Restore compliance, restrict, or halt activity per plan |
| Escalate | Exceeds authority or carries severe impact | Submit to senior tier and enforce permitted temporary measures |
| Revoke | Conditions no longer valid, controls fail, or severe incident occurs | End validity early and trigger handling |

### 9.1. If a Renewal Request Remains Undecided at Expiry

A pending request does not extend an exception's validity. Before expiry, the unit must secure a decision or implement compliant options. If emergencies prevent completion, use only pre-approved policy emergency mechanisms with clear scope, authorizers, timeframes, and retroactive reviews.

### 9.2. If an Exception Expires While the Deviation Persists

The unit must immediately notify the risk owner and management per policy, define the deviation scope, assess risk, and execute immediate actions. Depending on context, actions include revoking privileges, disabling features, isolating systems, restricting users, stopping data processing, or restoring compliant configurations. GRC logs the overdue status and tracks until resolved.

Never change expiry dates retroactively to pretend an exception never expired. If a new decision is needed, it must bear its actual approval date and clearly document the gap without a valid exception.

## 10. Repeated Renewals and Prolonged Exception Signals

Repeated renewals may indicate infeasible remediation plans, unprioritized resources, owners failing accountability, or an original requirement no longer fitting current architecture. This is a governance signal requiring higher-level scrutiny.

### 10.1. Escalation Signals

- Same exception renewed multiple times without hitting key milestones.
- Delay reasons shift constantly without root-cause analysis.
- Compensating controls frequently fail or lack evidence.
- Exception scope expands across multiple systems or units.
- Residual risk rises or breaches appetite/tolerance.
- Linked assets grow more critical or process more sensitive data.
- Remediation lacks budget, resources, or clear ownership.
- Vendors fail commitments without an exit strategy.

### 10.2. Handling Prolonged Exceptions

1. Conduct root-cause analysis on inability to remediate.
2. Identify management accountability, dependencies, and missing resources.
3. Re-evaluate whether the original requirement stays suitable or needs governance revision.
4. Compare alternatives such as replacing systems, switching vendors, limiting features, or decommissioning.
5. Set mandatory remediation milestones and management-level accountability.
6. Increase reporting cadence and control effectiveness checks.
7. Require higher approval tiers to review risk acceptance decisions.

If the original requirement needs long-term change, use the formal policy or standard amendment workflow with impact assessment. Never use consecutive renewals to substitute for a necessary governance decision.

## 11. Early Revocation Prior to Expiry

Exceptions may be revoked before expiry if approval conditions become invalid or risk escalates significantly. Triggers include:

- Compensating controls fail, are disabled, or stop covering scope.
- An incident or near miss reveals worse consequences than expected.
- Scope of assets, data, or users expands beyond the initial decision.
- A severe vulnerability emerges in the vendor or system.
- Legal, contractual, or customer changes render the exception impermissible.
- Initial record information is discovered to be inaccurate or concealed.
- Authorized leadership withdraws the decision due to shifts in appetite or business conditions.

Upon revocation, the authority must record rationale, timestamp, scope, and required actions. The risk owner coordinates with operations to remediate or halt activities; GRC updates status and keeps history. Early revocation does not erase accountability for the period the exception was active.

## 12. Roles and Responsibilities

Managing expiration and renewal requires coordination without blurring individual accountability.

| Role | Responsibility |
|---|---|
| Requester | Initiates renewal requests, supplies rationale and change details |
| Risk owner | Re-assesses risk, confirms need, proposes duration, and holds monitoring accountability |
| Action owner | Updates progress, evidence, and task completion plans |
| Control owner | Confirms compensating controls remain effective, reports deviations, and maintains evidence |
| Asset / service owner | Confirms scope, criticality, business impact, and operational options |
| GRC / Risk management | Manages alert schedules, checks records, tracks overdue items, escalates, and reports trends |
| Information Security | Evaluates threats, vulnerabilities, controls, and technical changes |
| Legal / Compliance / Privacy | Identifies non-exemptible obligations, contract conditions, and notification duties |
| Approver | Decides renewals, conditions, rejections, or revocations within authority |
| Internal Audit / Assurance | Independently evaluates monitoring mechanisms and evidence within assigned scope |

### 12.1. Reference RACI Matrix

| Activity | Risk owner | Action owner | Control owner | GRC | Approver | Legal / Compliance |
|---|---|---|---|---|---|---|
| Set initial expiry date | R | C | C | C | A | C |
| Track remediation milestones | A | R | C | C | I | I |
| Check compensating controls | A | I | R | C | I | I |
| Send expiry alerts | I | I | I | A/R | I | I |
| Prepare renewal package | A/R | R | C | C | I | C |
| Re-assess risk | A/R | C | C | C | I | C |
| Review external obligations | C | I | I | C | I | A/R |
| Approve renewal | R (submit) | I | C | C | A | C |
| Handle rejection or expiry | A | R | R | C | I | C |
| Revoke exception | R (propose) | C | C | C | A | C |

R is Responsible, A is Accountable, C is Consulted, and I is Informed. Adapt the matrix to organizational structure and actual delegation; every activity must have one clear Accountable role.

## 13. Exception Register Data and Statuses

The exception register must support tracking expiry dates and renewal history. Reference fields:

| Field | Description |
|---|---|
| Exception ID | Stable unique identifier |
| Original approval date | Initial decision date |
| Effective date | Date validity starts |
| Current expiration date | Currently approved expiry date |
| Original expiration date | Expiry date from the initial decision |
| Review date | Next review date |
| Renewal count | Number of approved renewals |
| Renewal requested date | Most recent renewal submission date |
| Renewal decision date | Most recent renewal decision date |
| Previous expiration dates | History of prior expiration dates |
| Risk owner / action owner | Parties accountable for risk and actions |
| Residual risk rating | Residual risk at latest review |
| Compensating control status | Status and check results of compensating controls |
| Remediation milestones | Task milestones, due dates, and statuses |
| Approval reference | Approver, decision, and conditions |
| Status | Draft, Pending, Approved, Expiring, Renewal Pending, Expired, Revoked, Closed, or org-defined statuses |
| Change history | Editor, timestamp, before/after values, and reason |

### 13.1. Distinguishing Record Statuses

| Status | Meaning |
|---|---|
| Approved | Exception active per decision and not yet expired |
| Expiring | Exception nearing expiry and needing review or decision |
| Renewal Pending | Renewal package submitted without decision yet; old exception valid only until old expiry date |
| Renewed | Valid renewal decision obtained and new duration recorded |
| Expired | Expired without a valid renewal decision |
| Revoked | Exception withdrawn prior to expiry |
| Closed | Original requirement met or record closed under valid governance decision |
| Rejected | Renewal or exception request denied; treatment plan must execute |

Exact statuses vary across tools. Definitions must be clear, and "Renewal Pending" must never be treated as automatically extending authorization to use the exception.

### 13.2. Never Overwrite Renewal History

When renewing, retain old durations, new durations, renewal counts, rationales, approvers, and conditions. Do not merely replace the current expiry date and delete prior data. History detects prolonged exceptions and verifies decisions were made under proper authority.

## 14. Expiration and Renewal Metrics

Metrics should help leadership spot prolonged risks, remediation plan quality, and alert effectiveness.

| Metric | Interpretation | Governance Meaning |
|---|---|---|
| Expiring exceptions | Exceptions expiring within a defined window | Forecasts review and approval workload |
| Expired exceptions | Expired exceptions whose deviations remain unhandled | Spots issues requiring escalation |
| Renewal rate | Exceptions renewed in period divided by due exceptions | Tracks dependence on renewals; interpret alongside reasons and risk |
| Repeat renewal rate | Exceptions renewed two or more times | Identifies prolonged exceptions |
| On-time closure rate | Exceptions closed on or before due date | Measures remediation completion capability |
| Late submission rate | Renewal packages submitted past internal cutoffs | Evaluates planning discipline |
| Compensating control failure rate | Rate of compensating control failures during exception validity | Detects effectiveness degradation |
| Remediation milestone attainment | Rate of remediation milestones completed on time | Evaluates actual progress |
| Average exception age | Average age of open exceptions | Reveals backlog depth |
| High-risk overdue exceptions | High-risk exceptions expired or past milestones | Prioritizes action and escalation |

Do not chase lower renewal rates at all costs. Some renewals are justified when risk is controlled and new plans are credible. Metrics must be analyzed alongside risk ratings, renewal counts, remediation progress, incidents, and control effectiveness. The governance goal is reducing unnecessary exceptions and resolving on time—not encouraging concealment or premature closure prior to compliance.

## 15. Practical Example: Renewing an MFA Exception for a Legacy System

An organization operates a long-standing inventory system. Standards require MFA for remote access, yet the legacy app lacks direct support. A six-month exception was approved for the organization to upgrade and alter access mechanisms. Compensating controls include access via an MFA-enabled bastion, managed admin devices, individual accounts, and session logging.

### 15.1. Tracking During Initial Period

The risk owner owns account compromise risk; the control owner monitors the bastion and logs; the action owner oversees the upgrade. Milestones include design completion, integration testing, security testing, and cutover. GRC issues pre-expiry alerts and requires owner progress confirmation.

### 15.2. Pre-Renewal Evaluation

At review, the vendor reports the upgrade slipped due to compatibility bugs. The unit supplies evidence of completed tasks, open defects, and a new testing plan. The risk owner re-assesses likelihood and impact; the control owner supplies reports showing the bastion still works, yet logs one session-alert incident handled past SLA. GRC requires root-cause analysis and remediation of the monitoring gap before submitting renewal.

### 15.3. Decision

Approvers review:

- Residual risk after factoring in the alert handling incident.
- Compensating control evidence and remediation of the monitoring gap.
- Actual progress and time needed to finish the upgrade.
- Account scope still requiring the exception.
- Possibility of restricting access or suspending certain functions.
- Policy authority and duration caps.

If renewal is approved, the decision sets a shorter or verified-schedule-aligned duration, mandates fixing monitoring weaknesses, tightens check cadences, and sets test completion gates. If conditions are not met, the exception is rejected and the unit must restrict or halt remote access until compliant options exist.

### 15.4. Closing the Exception

Once the upgrade finishes, the team verifies MFA across all in-scope access paths, checks accounts and devices, reviews logs, updates docs, and stores acceptance evidence. The risk owner confirms the original requirement is met; GRC closes the exception while preserving initial decision and renewal histories.

## 16. Common Mistakes

- **Automatic renewal:** system extends expiry without fresh assessment and approval.
- **Treating pending requests as approved:** continuing deviations past expiry merely because a form was submitted.
- **No advance alerts:** discovering expiration too late to handle properly.
- **Changing only dates in records:** skipping re-assessment of risk, controls, scope, or plans.
- **Dropping history:** deleting prior expiry dates and renewal counts, breaking traceability.
- **Tying renewals to project timelines:** shifting project dates pulling exception dates without risk review.
- **Using vague reasons:** lacking evidence of delay causes and completed work.
- **Ignoring compensating controls:** assuming controls still work without checking.
- **Not escalating repeated renewals:** prolonged issues escaping leadership scrutiny.
- **Backdating updates:** masking windows where the exception had no valid authorization.
- **Confusing expiry with risk closure:** exception ends while root causes and risk remain.
- **Ignoring external obligations:** internal renewals conflicting with legal or contractual deadlines.

## 17. Self-Check on Expiration and Renewal Workflows

When reviewing an expiring exception, ask:

- Are start date, expiry date, time zone, and review dates clearly recorded?
- Are owners and approvers assigned, notified, and confirmed accountable?
- Are alerts early enough to evaluate and decide prior to expiry?
- Does remediation progress have evidence and concrete remaining milestones?
- Have risk and compensating controls been re-assessed against current conditions?
- Have incidents or changes in assets, data, vendors, or obligations occurred?
- Is renewal justification well-founded and have alternatives been reviewed?
- Does the new duration fit risk appetite, tolerance, and authority?
- Are pending requests being mistaken for approved renewals?
- Is there a fallback if renewal is rejected or undecided before expiry?
- Are histories of expiry dates, renewal counts, and approvals preserved?
- Upon expiration, does the unit restore compliance, restrict, or halt operations per policy?

## 18. Applied Exercise

A legacy HR system does not support role-based access control. The organization approved a three-month exception with compensating controls of weekly access reviews and restricting access via the management network. Twenty days before expiry, the replacement system project reports a two-month delay. During the exception, one incident occurred where a transferred employee's account retained payroll data access.

Complete the following:

1. Identify information to verify before considering renewal.
2. Assess how the lingering payroll access incident impacts risk level and compensating control effectiveness.
3. Specify evidence required for project progress and delay rationale.
4. Propose alternatives or ways to narrow exception scope.
5. Identify roles needed, the approver, and escalation conditions.
6. Design an alert schedule and submission cutoffs so a decision arrives before expiry.
7. Describe actions if the renewal request remains undecided when the exception expires.
8. Identify historical fields to retain if renewal is approved.

A strong response must re-assess risk from the lingering account event, verify whether access review controls genuinely operated, evaluate measures restricting payroll data access, and avoid treating project schedule slippage as an automatic basis for renewal.

Managing expiration and renewal ensures exceptions stay bounded, owned, and re-evaluated against reality. When expiry dates are tracked proactively, renewal proposals undergo fresh decision-making, and history is preserved intact, organizations prevent temporary risk acceptance from turning into permanent states while maintaining accountability to leadership and auditors.
