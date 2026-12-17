# Post-Incident Risk Register

A post-incident risk register is a governance record documenting risks discovered, confirmed, or reassessed following an information security incident. It converts response and investigation outcomes into actionable governance information: which assets remain exposed, which events could recur, what root causes and contributing factors exist, which controls need modification, who is accountable, and whether residual risk sits within approved appetite.

In the **SECURITY_GOVERNANCE_RISK** module, the post-incident risk register connects incident governance with asset identification, risk analysis, treatment selection, residual risk acceptance, and evidence tracking. An incident may be contained while underlying risk persists. For example, a compromised account may be locked, yet the root cause was overly broad provisioning and missing reviews; unless addressed, the same scenario can recur with another account.

The risk register is not a copy of the incident log. An incident record describes an event that happened and how the organization responded. A risk register describes scenarios that could occur in the future, enabling conditions, consequences, controls, risk levels, and treatment decisions. Both records must be linked to maintain traceability from real events to long-term governance changes.

## 1. Role of the Post-Incident Risk Register

Incidents provide real-world evidence of how a threat, weakness, or control failure can impact the organization. Merely restoring services and closing an incident misses the opportunity to address root causes and recurrence risk.

The post-incident risk register helps:

- Record risk scenarios confirmed or discovered through incidents.
- Reassess likelihood and impact based on new evidence.
- Identify affected assets, data, processes, and stakeholders.
- Pinpoint failed, missing, or non-operating controls.
- Distinguish root causes, contributing factors, and surface symptoms.
- Assign risk owners and remediation action owners.
- Select treatments aligned with risk appetite.
- Record residual risk and acceptance decisions per proper authority.
- Track actions, deadlines, and post-remediation effectiveness.
- Aggregate trends and report to governance tiers.
- Feed lessons into policies, processes, architecture, and Secure SDLC.

Records should be created or updated once enough info exists to describe the risk. You need not wait for full investigation completion to log an urgent risk; create an initial record, tag confidence levels, and update as new evidence arrives.

## 2. Distinguishing Incident Record, Finding, Problem, and Risk

These record types are interrelated yet answer distinct questions.

| Record | Primary Question | Typical Content |
|---|---|---|
| Incident record | What happened and how did the organization respond? | Timestamps, scope, impact, detection, response, recovery |
| Finding | Which control or requirement was unmet? | Criteria, evidence, deviation, severity, and recommendations |
| Problem / root cause record | Why did the incident or finding occur? | Root causes, contributing factors, systemic flaws, and lessons |
| Risk register | What could happen next and how will the organization manage it? | Scenario, assets, likelihood, impact, controls, owner, treatment, residual risk |
| Action / remediation record | What must be done to change the condition? | Action, executor, deadline, completion evidence |
| Exception / risk acceptance | Which risk is permitted to persist under what conditions? | Rationale, scope, compensating controls, approver, expiry |

One incident may generate multiple findings, problems, risks, and actions. Conversely, one risk may link to multiple incidents if the same scenario recurs. Do not lump everything into one single ticket, as that obscures relationships and distinct accountabilities across records.

## 3. When to Create or Update the Risk Register?

Create or update risk records when:

- An incident confirms a risk scenario occurred.
- Investigation uncovers a weakness potentially affecting multiple assets.
- Root cause reveals a systemic control failure.
- A minor incident shows potential for recurrence or spread.
- A near miss proves the organization came close to serious consequences.
- A vendor or subcontractor causes an incident affecting multiple services.
- A control was disabled for a significant period.
- Data, systems, or processes change in ways that increase exposure.
- Post-incident testing shows remediation measures are insufficient.
- An existing risk in the register changes in severity, scope, or controls.

Not every incident warrants a separate risk record. If an event does not alter existing risk assessments and already links to an appropriate record, update the existing risk record. Decisions to create vs. update should consider scenario, cause, scope, and avoiding governance duplication.

## 4. Process for Converting Incident Outcomes into Risks

A consistent workflow ensures investigation outcomes become governance decisions.

1. Intake the incident record and determine investigation completeness.
2. Identify affected assets, data, services, and processes.
3. Separate the past event from plausible recurring future scenarios.
4. Determine threats, vulnerabilities, causes, and contributing factors.
5. Evaluate existing controls and failure points.
6. Draft a structured risk statement.
7. Assess likelihood, impact, and risk rating.
8. Compare against risk appetite and tolerance thresholds.
9. Select treatment options and assign owners.
10. Determine residual risk, evidence, and review dates.
11. Link incident, finding, problem, and action records.
12. Track remediation, verify effectiveness, and update records.

If investigation is incomplete, mark provisional status and assessment certainty. Never present hypotheses as verified root causes.

~~~mermaid
flowchart TD
    A[Incident logged] --> B[Respond and preserve evidence]
    B --> C[Investigate and determine scope]
    C --> D[Analyze root causes and controls]
    D --> E[Write risk scenario]
    E --> F[Assess likelihood and impact]
    F --> G[Compare with risk appetite]
    G --> H[Select treatment and owner]
    H --> I[Track actions and evidence]
    I --> J[Verify effectiveness]
    J --> K[Assess residual risk]
    K --> L[Update register and report]
~~~

## 5. Identifying Scope and Affected Assets

Before logging risks, determine actual assets and scope. An incident may directly affect one system while creating indirect risks for other data, customers, processes, and vendors.

Categories to examine:

- Applications, APIs, servers, cloud accounts, and containers.
- Databases, repositories, backups, and logs.
- User identities, privileged accounts, and workload identities.
- Networks, endpoints, devices, and remote connections.
- Personal data, customer data, and trade secrets.
- Business processes and dependent services.
- Vendors, subcontractors, and shared platforms.
- Source code, CI/CD pipelines, and software components.
- Records, evidence, and physical assets.

Clearly document asset ownership, criticality, business owner, and technical custodian. If scope is incomplete, record unverified areas and ongoing investigative plans.

## 6. Distinguishing Event, Threat, Weakness, and Consequence

A strong risk statement clearly describes relationships among components.

- **Threat / event source:** actor or source capable of triggering an event, such as an attacker, human error, system fault, or vendor.
- **Vulnerability / weakness:** flaw or condition enabling the event or increasing impact.
- **Event:** event that could happen, such as unauthorized access, data loss, or disruption.
- **Asset / process:** asset or process impacted.
- **Consequence / impact:** fallout for the organization, customers, or obligations.

Example:

- Threat: third-party support account compromised.
- Weakness: account holds broad privileges, MFA is not enforced, and sessions lack adequate monitoring.
- Event: attacker uses account to access customer data.
- Asset: CRM and customer data repository.
- Consequence: data leakage, service disruption, investigation costs, and notification obligations.

Never write a risk merely as a weakness name, such as "missing MFA." Missing MFA is a weakness; state the event and consequence that weakness could enable.

## 7. Writing Structured Risk Statements

A practical template:

**Due to [cause or condition], [event] may occur to [asset/process], resulting in [consequence].**

Example:

> Due to unrestricted lifetime and lack of session monitoring on vendor administrative accounts, accounts may be used without authorization to modify customer system configurations, resulting in unauthorized data access and service disruption.

A risk statement should:

- Describe a governance-meaningful scenario.
- State critical causes or conditions.
- Identify affected assets or objectives.
- State concrete consequences.
- Link to evidence and controls.
- Avoid prejudging treatment measures.
- Not bundle multiple unrelated scenarios into one sentence.

If one incident has multiple consequences stemming from the same scenario, capture them under impact. If events involve distinct causes, controls, or owners, split into linked risk records.

## 8. Analyzing Root Causes and Contributing Factors

Root cause analysis uncovers underlying conditions enabling the incident or worsening impact. Do not stop at an individual's final action if processes, design, or controls permitted that error.

Cause layers may include:

- People: lack of training, operational error, confusion, or overload.
- Process: missing approval steps, unclear accountability, skipped reviews.
- Technology: design flaws, weak configurations, missing logging or testing.
- Data: inaccurate, missing, stale, or non-authoritative data.
- Vendors: inadequate controls, unannounced changes, or shared dependencies.
- Governance: unclear risk appetite, weak oversight, or expired exceptions.
- Environment: regulatory shifts, operating conditions, or emerging threats.

Techniques like 5 Whys, fishbone diagrams, or fault trees help structure investigations. These tools aid reasoning but do not prove causes by themselves. Conclusions must rest on logs, records, interviews, reproduction, or suitable evidence.

Separate verified root causes from hypotheses under investigation. Where multiple contributing factors exist, state impact magnitude and supporting evidence.

## 9. Analyzing Failed Controls

Incidents can occur because controls were poorly designed, not deployed, not operating, or failed to detect promptly.

Analyze across three dimensions:

- **Design:** is the control capable of addressing the risk?
- **Implementation:** was the control deployed across the right assets and scope?
- **Operating effectiveness:** did the control operate consistently during the relevant period?

For example, policy mandates MFA for privileged accounts, yet a legacy system lacks MFA integration. Policy design may be sound, while implementation is incomplete. If MFA is enabled yet anomalous login alerts go uninvestigated, the issue may lie in operations and monitoring.

Identify which controls prevented, detected, contained, or recovered the incident. A control may operate as intended yet not be designed to stop the specific event that occurred; evaluate whether a risk design gap exists.

## 10. Distinguishing Incident Severity from Risk Rating

Incident severity describes the consequences of a past event per response criteria. Risk rating assesses the likelihood of a future scenario occurring and its impact if it occurs, accounting for controls.

| Aspect | Incident Severity | Risk Rating |
|---|---|---|
| Subject | Past/actual event | Potential future scenario |
| Timing | During response and recovery | In continuous governance |
| Basis | Observed impact, scope, duration, obligations | Likelihood, impact, controls, and context |
| Goal | Coordinate response and prioritize resources | Decide risk treatment and acceptance |
| Changes | May rise/fall as incident facts emerge | May change as threats, exposure, or controls evolve |

A high-severity incident does not automatically make every associated risk top-rated long term. Conversely, a near miss with low actual impact can reveal a scenario with massive potential consequences deserving high priority.

Record incident severity and risk rating in separate fields with their assessment rationale.

## 11. Assessing Post-Incident Likelihood

A past incident provides fresh evidence on exploitability or control failure. However, a single occurrence cannot dictate exact probabilities for all future periods.

Factors to consider:

- Can the event repeat under current conditions?
- Do the vulnerabilities or causes still exist on other systems?
- Do threat actors retain capability and motivation?
- Are exploits or attack techniques easily accessible?
- Which controls were improved post-incident?
- Has exposure scope changed?
- Are there historical trends or comparable incidents?
- Are there vendor dependencies or shared components?
- Are detection and response fast enough?

If using qualitative scales, define criteria per tier and apply consistently. If using quantitative data, state samples, timeframes, assumptions, and limits. Do not take incident counts in a short window as probability without considering exposure levels and control changes.

## 12. Assessing Impact and Materiality

Impact must reflect multiple consequence categories, not direct costs alone.

Impact dimensions:

- Confidentiality, integrity, and availability of information.
- Safety of customers, employees, or users.
- Disruption of critical processes and services.
- Financial loss and recovery expenses.
- Legal, contractual, and regulatory obligations.
- Privacy and data subject rights.
- Reputation, trust, and customer relationships.
- Impact on vendors and partners.
- Potential propagation to other systems.
- Recoverability and outage duration.

An incident may affect few records yet be material if sensitive groups or privileged accounts are involved. Consider both scale and nature of impact.

Impact ratings in the risk register must reflect the potential consequences of future scenarios. Actual incident consequences are key evidence, yet not the upper bound of plausible harm.

## 13. Inherent Risk, Current Risk, and Residual Risk

Clearly define risk states to avoid invalid comparisons.

- **Inherent risk:** risk level assuming no control effectiveness.
- **Current risk:** current risk level factoring in existing, verified controls.
- **Residual risk:** risk remaining after planned or deployed treatment measures are assessed per organizational convention.

Some organizations use residual risk for risk after existing controls; others use it for risk remaining post-treatment. Define terminology clearly in the assessment methodology and apply consistently across records.

For example, before an incident, an application carried unauthorized access risk due to broad privileges. Post-incident, the organization revoked compromised accounts and enabled extra monitoring—changing current risk. Once least-privilege re-provisioning, MFA, access reviews, and testing complete, residual risk may drop further if evidence confirms measures work.

Never reduce risk scores merely because an action is marked complete. Verify actual status and control effectiveness.

## 14. Identifying Existing Controls and Compensating Measures

Risk records must document existing controls and evidence proving they work. Do not merely list policy or tool names.

Each control should specify:

- Control objective.
- Asset and user scope.
- Owner.
- Frequency or trigger conditions.
- Execution method.
- Operational evidence.
- Latest test results.
- Exceptions and limitations.
- Relationship to the risk scenario.

Compensating measures can partly reduce likelihood or impact while long-term solutions remain underway. For instance, if a legacy system cannot yet be patched, the organization can segment networks, restrict access, increase monitoring, and set a replacement deadline. Evaluate whether compensating measures actually reduce risk exposure or merely shift risk to another process.

## 15. Comparing Against Risk Appetite and Tolerance

Risk appetite expresses the level and type of risk the organization is willing to pursue or retain to achieve objectives. Risk tolerance describes acceptable limits or variance within a specific scope.

Post-incident, examine:

- Does current risk exceed appetite?
- Are mandatory thresholds or legal limits involved?
- Can the organization sustain services under current controls?
- Must scope be reduced, features paused, or services halted?
- Who holds authority to accept residual risk?
- Does the acceptance carry a deadline and review conditions?

If risk exceeds appetite, mitigation actions or escalation decisions are required. Never lower risk scores on paper just to fit under thresholds. Risk acceptance likewise does not waive legal, contractual, or mandatory obligations.

## 16. Selecting Risk Treatment Options

Common options include:

| Option | Objective | Post-Incident Example |
|---|---|---|
| Mitigate | Reduce likelihood or impact | Add MFA, segment networks, patch, increase monitoring |
| Avoid | Eliminate risk-creating activity | Decommission unnecessary APIs or features |
| Transfer / share | Share portion of consequences or liability | Update contract clauses and appropriate insurance |
| Accept | Accept residual risk per authority | Time-bound acceptance with compensating controls |
| Contain | Limit scope during investigation or remediation | Isolate systems or revoke access |

One risk record may combine multiple actions. For example, an organization may patch a flaw, improve monitoring, and amend vendor clauses simultaneously. Clarify which actions lower likelihood, which reduce impact, and which improve detection or recovery.

## 17. Assigning Risk Owners and Action Owners

The risk owner is accountable for ensuring the risk is assessed and managed per authority. The action owner is accountable for executing a specific task. These roles may sit with different individuals or units.

The risk owner must:

- Understand affected objectives and assets.
- Confirm the scenario and risk level.
- Select or propose treatment options.
- Track actions and residual risk.
- Escalate for approval when exceeding authority.
- Ensure records remain updated.

The action owner must:

- Determine implementation methods and resources.
- Complete within deadlines.
- Supply evidence.
- Escalate blockers.
- Support testing and effectiveness verification.

Never assign a risk to a generic group like "IT" without a named accountable individual. Approvers of risk acceptance must hold proper authority and should not automatically be the action owner.

## 18. Planning Remediation Actions

Actions must link to root causes and control objectives. A to-do list failing to explain why actions reduce risk makes effectiveness hard to assess.

Each action should include:

- Action ID and Risk ID.
- Related finding or incident.
- Description of the problem addressed.
- Expected outcome.
- Asset scope.
- Owner and approver.
- Deadline and interim milestones.
- Resources and dependencies.
- Interim controls.
- Completion evidence.
- Verification method.
- Closure criteria and review date.

For instance, "retrain staff" may fall short if root cause is an approval workflow lacking independent verification. Actions must address process design, tooling, and accountability, alongside ways to verify adoption.

## 19. Distinguishing Containment, Corrective Action, and Preventive Action

Three action types commonly appear post-incident:

- **Containment:** immediate action limiting an active incident or preventing spread.
- **Corrective action:** action addressing root cause of an occurred deviation or incident.
- **Preventive action:** action reducing likelihood of a similar scenario across other scopes.

For example, locking a compromised account is containment. Fixing provisioning workflows and enforcing strong authentication is corrective action. Auditing all privileged accounts across other systems for the same weakness is preventive action.

One action can serve multiple purposes, yet records must clearly state intent and evidence. Never equate completed containment with resolved root cause.

## 20. Linking Incident, Risk, Finding, and Action

Records should use stable identifiers for bidirectional traceability.

Relationship example:

~~~text
INC-2026-014
  ├── FIND-2026-031: Overly broad support access permissions
  ├── FIND-2026-032: Missing administrative session verification
  ├── RISK-2026-018: Unauthorized access via third-party account
  │     ├── ACT-2026-081: Time-bound access restriction
  │     ├── ACT-2026-082: Enforce MFA and session monitoring
  │     └── ACT-2026-083: Audit other support accounts
  └── PROB-2026-009: Vendor access workflow missing re-verification step
~~~

An incident may link to an existing risk record. In that case, update evidence, likelihood, impact, controls, and actions of the existing risk rather than creating duplicate records. If a materially distinct new scenario emerges, create a new risk record and link it to the incident.

Do not copy full investigative details into every record. Store references, essential summaries, and access controls pointing to the authoritative source to prevent version drift.

## 21. Avoiding Duplication and Managing Risk Aggregation

One incident can spawn near-duplicate risk records across different teams or systems. Duplication skews metrics, fragments accountability, and complicates aggregation.

Before creating a new record, check:

- Does the scenario share the same cause and consequence?
- Do assets and scope overlap?
- Does a suitable existing risk ID exist?
- Can owner and treatment be managed together?
- Is this one systemic risk or multiple distinct risks?
- Are there shared dependencies or common causes?

Risk aggregation provides visibility into cumulative impact when multiple risks affect a shared objective. Do not mechanically sum risk scores if the scale does not support addition. Consider correlation, dependencies, common scenarios, and potential single events causing multiple consequences.

Asset-level risk records may remain separate while linking upward to a risk theme or enterprise risk for organizational reporting.

## 22. Assessing Post-Incident Cross-System Exposure

An incident on one asset may signal a widespread weakness. Determine whether the root cause exists on other systems.

Examples:

- An unpatched server may indicate incomplete patch management coverage.
- An over-privileged vendor account may point to non-standard vendor access governance.
- A public bucket may signal weak policy-as-code or cloud guardrails.
- An API missing authorization may indicate a flawed shared design pattern or library.
- An exposed encryption key may affect multiple services sharing a secret store.

Determine the potentially affected population, inspection method, findings, exceptions, and unverified areas. Never generalize one finding across the entire enterprise without evidence; equally, never treat an incident as isolated before checking comparable scopes.

## 23. Updating Risk Register Statuses

A risk record needs clear status tracking so users understand its current stage.

Suggested statuses:

| Status | Meaning |
|---|---|
| Identified | Newly logged risk, under verification |
| Assessed | Scenario defined and initial assessment completed |
| Treatment planned | Treatment option and actions established |
| In progress | Actions currently underway |
| Pending validation | Actions reported complete, awaiting effectiveness verification |
| Accepted | Residual risk accepted per proper authority and conditions |
| Monitored | Controls and risk actively monitored |
| Closed | Eligible for closure per defined criteria |
| Reopened | New evidence or control degradation requires reassessment |

Status must reflect reality. "Closed" must never mean merely that an action ticket finished. If risk persists yet is accepted, use an appropriate status and maintain expiry dates and review conditions.

## 24. Verifying Action Effectiveness and Closure Criteria

After the action owner reports completion, the risk owner or an appropriate verifier must test results.

Verification methods:

- Inspect actual configurations or versions.
- Test controls using scenarios.
- Compare pre- and post-change logs.
- Sample accounts or transactions.
- Re-scan vulnerabilities.
- Test recovery or failover.
- Verify access permissions and approvals.
- Review documentation and operational records.
- Monitor over time to confirm stable control operation.

Closure criteria should be predefined. For example, verify not only "MFA enabled," but also account scope, exceptions, session revocation, and configuration reports.

If an action proves ineffective, keep the risk record open, update residual risk, and create supplemental actions. Never reduce risk ratings based solely on commitments or a single configuration screenshot if continuous operation must be demonstrated.

## 25. Accepting Residual Risk Post-Incident

After treatment, some risk may remain due to technical constraints, vendor dependencies, costs, or transition timelines. Acceptance requires rationale, authority, and time limits.

Acceptance records should capture:

- Risk ID and scenario.
- Current risk and residual risk levels.
- Reasons full mitigation is not currently feasible.
- Options considered.
- Compensating controls and evidence.
- Impact if the event recurs.
- Accountable owner.
- Approver and authority basis.
- Expiry or review date.
- Triggers forcing reconsideration.

Action owners should not self-approve exceptions exceeding their authority. If risk exceeds appetite, escalate to reduce scope, pause features, or decide via appropriate governance mechanisms.

## 26. Tracking Overdue Actions and Exceptions

Overdue actions can leave residual risk higher than initially assessed, especially when interim controls degrade or context shifts.

Track:

- Action owner and risk owner.
- Due date and days overdue.
- Reasons for delay.
- Dependencies and missing resources.
- Effectiveness of interim controls.
- Impact if incomplete.
- Extension approval date.
- Escalation tier and decision.

Extensions require risk reassessment, not merely updating a date. If an action slips repeatedly, re-evaluate whether the plan is feasible, the owner has sufficient resources, or the treatment strategy must change.

Expired exceptions must automatically or manually enter a review queue. Never assume an exception remains valid without fresh approval.

## 27. Integrating with Incident Governance and Problem Management

The risk register should sit within governance workflows rather than functioning as an isolated data silo.

Integrations may include:

- Incident management creating references to risk records.
- Problem management tracking root causes and recurring errors.
- Vulnerability management tracking weaknesses and patches.
- Change management controlling risk-mitigating changes.
- IAM recording incident-related privileges.
- Vendor management tracking third-party commitments and risks.
- Business continuity managing continuity and recovery capabilities.
- Compliance tracking obligations and deadlines.
- Audit tracking findings and evidence.
- SDLC feeding lessons into requirements, design, and testing.

Standardize identifiers and minimum fields so systems can exchange records. Integration need not require a single monolithic platform; links and synchronization rules work provided owners and data quality controls exist.

## 28. Reporting to Leadership and the Board of Directors

Reporting should focus on decisions, trends, and remaining risk levels rather than merely listing incident counts.

Content should include:

- New or escalated risks post-incident.
- Risks exceeding appetite or thresholds.
- Scenarios capable of impacting multiple services.
- Systemic root causes.
- Critical actions and progress.
- Overdue actions and reasons.
- Exceptions and accepted residual risks.
- Unverified controls.
- Recurring incidents and trends.
- Decisions, resources, or support needed from leadership.

Reports must separate past events from forward-looking assessments. Never treat incident counts as the sole proxy for risk level; rising incident counts may reflect better detection, whereas falling counts may stem from blind spots.

## 29. Post-Incident Metrics and KRIs

Metrics should measure the quality of converting incidents into risk governance and remediation effectiveness.

| Metric | Meaning | Notes |
|---|---|---|
| Incident-to-risk linkage rate | Percentage of material incidents with linked risk assessments | Define in-scope incidents |
| Post-incident risk review time | Time from incident to risk assessment | Segment by severity and complexity |
| Root cause action completion | Percentage of cause-remediating actions completed | Requires effectiveness verification |
| Recurrence rate | Percentage of incidents repeating same scenario or cause | Requires consistent taxonomy |
| Overdue risk actions | Count of overdue risk actions | Track severity and backlog age |
| Residual risk above appetite | Count of risk records exceeding appetite | Track decisions and escalations |
| Risk acceptance expiry | Count of exceptions nearing or past expiry | Never auto-renew |
| Remediation validation pass rate | Percentage of actions passing verification tests | State scope and methodology |
| Cross-system exposure coverage | Percentage of comparable systems reviewed | Reflects breadth of exposure |
| Evidence completeness | Percentage of records with full links and evidence | Define mandatory fields |

Each metric needs a formula, data source, owner, frequency, threshold, and breach action. Do not game metrics by logging fewer risk records or closing records faster without improving remediation quality.

## 30. Roles and Responsibilities

Governing the post-incident risk register requires cross-functional coordination.

| Role | Responsibility |
|---|---|
| Incident manager | Coordinates response and ensures complete incident records |
| Investigation / forensics lead | Analyzes scope, evidence, and root causes |
| Risk owner | Accountable for assessing and managing the risk scenario |
| Action owner | Executes assigned tasks |
| Asset / service owner | Confirms assets, criticality, and impact |
| Control owner | Confirms control design and operation |
| Security governance / risk team | Assessment methodology, taxonomy, appetite, and aggregation |
| Legal / privacy / compliance | Assesses obligations and notification/retention duties |
| Vendor owner | Coordinates vendors and tracks commitments |
| Business owner | Assesses business impact and priorities |
| Approver | Approves treatment or risk acceptance per authority |
| Internal audit | Conducts independent evaluation per plan and scope |

Separate the incident investigator from the long-term risk owner. Investigators supply facts; risk owners manage the scenario and tracking. The same unit may participate in both, yet roles must be clearly defined.

## 31. Risk Record Structure Template

A post-incident risk record may follow this structure:

~~~yaml
risk_id: RISK-2026-018
title: Unauthorized access via third-party support account
source:
  incident_id: INC-2026-014
  finding_ids:
    - FIND-2026-031
  problem_id: PROB-2026-009
scenario:
  cause: Support account holds broad privileges and lacks session controls
  event: Account used without authorization to access CRM
  consequence: Customer data exposure and service disruption
assets:
  - CRM
  - customer-data
risk_owner: crm_service_owner
inherent_risk:
  likelihood: High
  impact: High
current_controls:
  - MFA
  - session_logging
treatment:
  strategy: Mitigate
  actions:
    - ACT-2026-081
    - ACT-2026-082
residual_risk:
  likelihood: Medium
  impact: High
  status: Pending validation
acceptance:
  approver: null
  expiry_date: null
review_date: 2027-01-15
~~~

This illustrates content only, not a mandatory schema. Organizations must standardize fields, allowed values, risk rating representations, and missing-data rules. Do not put sensitive investigative details into open fields if the risk register has a broader readership than incident records.

## 32. Protecting Evidence and Sensitive Information

Risk registers may hold details on vulnerabilities, control weaknesses, critical assets, and exploitability. Classify and enforce access controls.

Principles:

- Store only essential summaries in the risk record.
- Link to incident evidence held in a protected repository.
- Restrict viewing of technical details and personal data.
- Record source, timestamp, and evidence provider.
- Protect the audit trail against unauthorized alteration.
- Retain per retention schedules and legal holds where applicable.
- Clearly record assessment versions and change history.
- Exclude secrets, credentials, or unnecessary investigative data from broad reports.

When updating risk scores or statuses, log modifier, timestamp, rationale, and evidence. History lets reviewers see how assessments evolved over time.

## 33. Practical Example: Risk After an Account Takeover Incident

An organization detects that a support staff account was used without authorization to access the CRM. The account was locked and login sessions revoked. Investigation reveals the account had access across multiple customer groups, MFA was not enforced on a legacy access path, and session logs were incomplete.

**Incident record:** captures detection time, access scope, involved data, isolation actions, and investigative results.

**Findings:** documents overly broad access permissions, missing MFA on the legacy access path, and lacking session monitoring.

**Risk statement:** due to broad support privileges and incomplete authentication/monitoring, support accounts may continue to be used without authorization to access customer data, resulting in data exposure and service impact.

**Assessment:** identify similar support accounts, exposure levels, data, and related systems. Assess likelihood after locking the compromised account yet prior to fixing other accounts.

**Treatment:** narrow privileges to job duties, enforce MFA, use time-bound access, monitor sessions, and audit all support accounts.

**Validation:** check account scope, configurations, logs, and test provisioning/revocation workflows. Post-verification, update current risk and residual risk.

**Linkage:** the risk record references the incident, findings, problem, and actions without copying full investigative evidence into the register.

## 34. Practical Example: Cloud Configuration Risk After a Data Exposure Incident

A data storage bucket is discovered with unintended public access. The organization reverts the bucket to private and inspects logs, yet investigation shows multiple project teams hold permissions to alter configurations without automated checks.

The risk record must reflect a scenario broader than that single bucket: due to broad configuration permissions and lacking guardrails, other storage resources may be opened publicly, resulting in sensitive data exposure.

Actions may include:

- Audit all storage resources in scope.
- Standardize baselines and policy-as-code.
- Restrict configuration change privileges.
- Alert when resources transition to public.
- Reconcile logs and change evidence.
- Test guardrails in pipelines.
- Verify effectiveness across environments.

The risk owner must evaluate audited scope, remaining exceptions, and recurrence likelihood. Only once guardrails are deployed and verified across proper scope is there basis to lower residual risk.

## 35. Common Pitfalls

- Copying an incident report verbatim into the risk register.
- Confusing incident severity with risk rating.
- Logging only weaknesses without describing events and consequences.
- Treating containment as resolving the root cause.
- Attributing causes to individuals without analyzing processes and design.
- Creating duplicate risk records for the same scenario.
- Failing to inspect similar systems after discovering one weakness.
- Lowering risk scores when actions are merely planned.
- Failing to distinguish current risk from residual risk.
- Failing to assign clear risk owners and action owners.
- Accepting exceptions without expiry dates or proper authority.
- Closing risk records before verifying effectiveness.
- Failing to link incidents, findings, problems, and actions.
- Storing excessive sensitive data in the register.
- Reporting incident counts without highlighting risks and needed decisions.

## 36. Post-Incident Risk Register Self-Review Checklist

| Question | Required Evidence or Action |
|---|---|
| Are the incident and investigation scope defined? | Incident ID, timeline, and scope |
| Are affected assets, data, and processes clear? | Asset inventory, data flows, and service owner |
| Is the past event separated from future scenarios? | Separate incident facts and risk statement |
| Do root causes and contributing factors have evidence? | RCA, logs, interviews, and checks |
| Were controls assessed across design/implementation/operation? | Control evidence and failure analysis |
| Does the risk statement cover cause-event-consequence? | Scenario and affected assets |
| Are likelihood and impact substantiated? | Scales, data, assumptions, and rationale |
| Is incident severity stored separately? | Incident classification and risk rating |
| Are current and residual risk clearly defined? | Methodology and control status |
| Were risk appetite and tolerance compared? | Thresholds, escalation, and approvals |
| Are risk owner and action owner assigned? | Ownership record |
| Do actions address root causes? | Treatment plan, due date, and acceptance criteria |
| Were comparable systems reviewed? | Scope review and results |
| Are incident, finding, problem, and action linked? | ID references and traceability |
| Were actions verified for effectiveness? | Retests, logs, config checks, and sign-off |
| Was residual risk accepted per proper authority? | Approval, expiry, and review date |
| Is evidence protected and traceable? | Evidence ID, access control, and audit trail |
| Do reports show trends and needed decisions? | KRIs, overdue actions, and management reports |

## 37. Learning Outcomes Self-Check

After completing this lesson, learners should be able to:

1. Explain the role of the post-incident risk register in incident governance.
2. Distinguish incident records, findings, problems, risks, actions, and risk acceptance.
3. Convert real events into risk scenarios with causes, events, and consequences.
4. Analyze root causes, contributing factors, and control effectiveness.
5. Distinguish incident severity from likelihood, impact, and risk rating.
6. Assess inherent, current, and residual risk per a defined methodology.
7. Compare risks against risk appetite and tolerance.
8. Select treatments, assign owners, and define verification evidence.
9. Link records and avoid duplication when aggregating risks.
10. Track overdue actions, exceptions, and risk acceptance.
11. Report trends, systemic risks, and decisions needed from leadership.

The post-incident risk register turns lessons learned from real events into trackable governance accountability. When risk scenarios are clearly described, causes and controls are evaluated with evidence, actions have owners and verification criteria, and residual risk is accepted under proper authority, organizations reduce recurrence likelihood and strengthen accountability across the entire risk governance system.
