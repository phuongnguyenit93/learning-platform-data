# Risk acceptance duration

When an organization decides to accept a residual risk, that decision must clearly define the timeframe during which the organization permits continued operation with the known risk level. A risk may sit within appetite at the time of approval yet become unacceptable when threats shift, controls weaken, data volume grows, or business conditions change. Therefore, acceptance duration is a vital element of governance decision-making.

**Risk acceptance duration** is the period during which a residual risk acceptance decision remains valid within approved scope and conditions. Duration must align with the risk level, control stability, uncertainty, obligations, treatment plan, and monitoring capability. Upon expiration, the organization must reassess and make a subsequent decision under proper authority.

Acceptance duration is not a guarantee that the risk will remain unchanged throughout that period. It establishes the time boundary of a conditional decision. If events occur that alter the original basis, the organization must review immediately, even before the expiration date arrives.

## Learning objectives

After this lesson, learners can:

- Explain the role of duration in residual risk acceptance decisions.
- Distinguish validity period, review cycle, remediation milestones, and expiration conditions.
- Identify factors influencing appropriate acceptance duration for the risk level.
- Design acceptance decisions with start date, expiration date, conditions, and accountable parties.
- Manage reminders, reassessment, renewal, revocation, and expiration handling.
- Distinguish temporary acceptance from long-term acceptance or open-ended acceptance without a set end date.
- Document records and evidence for monitoring, accountability, and audit.

## 1. Why must acceptance decisions have a duration?

Residual risk is assessed based on point-in-time information. Controls, assets, threat landscapes, and operating conditions can change. A decision lacking a time limit or review mechanism may continue to be relied upon after underlying assumptions no longer hold.

### Keeping decisions aligned with reality

An unpatchable vulnerability may be temporarily accepted when the system has compensating measures and controlled exposure. Once a patch is released or the system changes, the decision’s basis may no longer be valid. Duration creates a mandatory checkpoint for reassessment.

### Creating momentum to complete treatment

If an organization accepts risk while awaiting control deployment, the decision must link to a plan, progress milestones, and accountable owners. An expiration date helps prevent indefinite delays.

### Protecting risk appetite and limits

Duration ensures risk is not retained beyond the horizon reviewed by the authorized level. When a risk persists, the organization must reassess cumulative exposure, likelihood of incidents, and impact on objectives.

### Clarifying accountability

Approvers know how long their decision holds; risk owners know when they must report; operations teams know which conditions must be maintained; risk management knows when to return the issue to the authorized level.

### Supporting planning and resource allocation

Duration can align with release cycles, system replacements, contract renewals, or control project completion. This helps coordinate resources and track related commitments.

## 2. Distinguishing dates and milestones in a decision

An acceptance record may contain multiple dates. A single date should not replace all of them.

| Milestone / Date | Meaning | Governance question |
|---|---|---|
| Approval date | Date the authorized party made the decision | Who approved and when? |
| Effective start date | Point when the decision begins permitting continued operation under stated conditions | From when does the decision apply? |
| Expiration date | Point when the acceptance decision ceases to be valid unless reassessed and re-approved | Until when can this decision be relied upon? |
| Periodic review date | Checkpoint to inspect risk, controls, assumptions, and progress prior to expiration | When must it be reviewed? |
| Remediation milestone | Target time to complete a specific action or control | What progress must treatment achieve? |
| Reassessment date | Scheduled date to conduct a new risk assessment or control verification | When must residual risk be re-measured? |
| Closure date | Date the decision ends because risk is treated, activity stopped, or other reason | When is the record closed and what evidence proves it? |

For example, a decision is approved on March 1, takes effect on March 5, and expires on June 30. The owner must review monthly, complete compensating controls by April 15, and re-test by June 15. These milestones serve distinct purposes and must be recorded separately.

### Validity period and review cycle

The validity period is the outer bound of the decision. The review cycle is the interval between condition checks. A three-month decision may still require weekly reviews if risk is high or the environment changes rapidly.

### Duration and remediation milestones

The acceptance expiration date does not replace the remediation plan. If an organization must complete multiple controls, each control may have its own milestone. Remediation milestones should occur early enough to allow testing and fixing defects before the decision expires.

## 3. Temporary acceptance versus long-term acceptance

### Temporary acceptance

Temporary acceptance is used when an organization needs time to reduce risk, replace assets, complete projects, or resolve a dependency. The decision must clearly state an expiration date and interim conditions.

Examples:

- A legacy system cannot be patched immediately due to compatibility testing needs.
- A vendor requires time to deploy a contractual control.
- An automated control is under development while a manual check operates in the interim.
- A service must be sustained during migration to a new platform.

Temporary acceptance must link to a treatment plan with owners, budget or resources, interim milestones, and completion criteria.

### Long-term acceptance

Long-term acceptance may fit when residual risk lies within appetite, controls are stable, no obligations are violated, and additional treatment options are unreasonable or do not yield commensurate benefit. Organizations may omit a fixed expiration date if policy permits, yet must still mandate a review cycle and reassessment triggers.

Not setting an expiration date does not equate to permanent acceptance. The decision remains subject to approved conditions and may be revoked when context changes.

### Not every risk defaults to temporary acceptance

Some risks may not be permitted to continue if they violate mandatory obligations, exceed capacity, or cause unacceptable impact. Setting a future expiration date does not make a non-compliant current activity valid. In such cases, the organization must implement measures to meet obligations, restrict, or stop operations under proper authority.

## 4. Factors determining acceptance duration

No single duration applies universally to all risks. Duration must reflect multiple factors with rationale recorded in the file.

### Residual risk level

Risks with severe impact, high likelihood, or affecting critical services typically require shorter durations and more frequent reviews. Lower risk levels may be reviewed over longer cycles if controls are stable and data quality is good.

### Speed of threat evolution

Actively exploited vulnerabilities, targeted attack campaigns, or rapid environmental shifts can make assessment baselines obsolete quickly. Duration must reflect that pace of change.

### Control effectiveness and stability

If controls rely on manual steps, a single individual, or one vendor, risk can rise rapidly upon errors or staffing changes. Automated, monitored, and periodically tested controls can support longer review cycles, yet do not remove the need for review.

### Uncertainty and evidence quality

Missing data, unverified assumptions, or limited testing scope increase uncertainty. In such cases, set shorter durations or require evidence collection before continuing acceptance.

### Time required for treatment

Duration may reflect realistic time to deploy treatment, yet must not rely solely on project schedules. Consider the risk level during the interim, feasibility of compensating measures, and impact if an incident occurs prior to completion.

### Legal and contractual obligations

Obligations, notification deadlines, service commitments, licensing terms, and industry rules may impose mandatory limits. An internal decision cannot extend duration beyond applicable obligations or waive obligations.

### Asset criticality and stakeholders

Risks involving sensitive data, essential services, customer interests, or multiple units typically require tighter oversight. Cumulative impact and inter-system dependencies must be factored in.

### Monitoring capability

If the organization can continuously track key indicators, detect shifts, and escalate rapidly, it can better govern risk within the approved duration. Where monitoring is weak, exercise caution with long durations.

## 5. Process for determining acceptance duration

A process can be executed in nine steps.

### Step 1: Confirm residual risk

Review the scenario, assets, impact, likelihood, existing controls, and evidence. Do not set duration based on an unassessed risk level.

### Step 2: Compare against criteria

Compare residual risk against appetite, tolerance, limits, capacity, and obligations. Determine whether the risk qualifies for acceptance review or requires treatment or escalation.

### Step 3: Define purpose of duration

Clarify whether the decision sustains operations pending treatment, accepts stable long-term risk, or permits a bounded exception. Different purposes drive different duration and monitoring demands.

### Step 4: Determine exposure window

Estimate how long the organization will continue bearing the risk, including deployment, testing, and transition to the new control state. Do not count only the vendor’s or project team’s estimated build time.

### Step 5: Set time limit

Select an expiration date or review cycle based on risk level, rate of change, evidence, and obligations. Document the rationale for choosing that timeframe.

### Step 6: Set interim milestones and conditions

Break the plan into verifiable milestones, such as design completion, deployment, testing, finding remediation, and effectiveness verification. Mandate early reporting if schedule slips.

### Step 7: Determine authority

Check whether the approver has authority to accept the proposed risk level and duration. If exceeding authority, escalate to the designated level.

### Step 8: Establish tracking and reminders

Assign monitoring owners, reporting frequency, alert thresholds, notification channels, and when the re-approval workflow begins.

### Step 9: Record and publish conditions

Save the decision in the risk register or exception management system. Communicate conditions to owners, operations, information security, and relevant stakeholders.

## 6. Selecting duration and review cycles by risk level

Duration and review cycles must derive from internal policy and case-by-case evaluation. The table below illustrates the thought process, not a universal schedule for every organization.

| Risk characteristics | Duration consideration | Review approach |
|---|---|---|
| High risk, active exploitation signs, or major impact | Consider only very short duration if still eligible; prioritize immediate treatment | Continuous or very frequent tracking; escalate upon changes |
| Medium risk with clear remediation plan | Tie duration to verifiable treatment and testing milestones | Review at project milestones and before expiration date |
| Low risk, stable controls, within appetite | May consider longer cycles per policy | Periodic review and upon trigger events |
| Risk with uncertainty or missing evidence | Set short duration to verify assumptions and collect evidence | Review immediately once verification results arrive |
| Vendor- or contract-dependent risk | Synchronize with service milestones, contract changes, and obligations | Review when vendor changes or incidents occur |

Do not rely solely on composite risk scores to determine duration. A medium-scored risk involving sensitive data or tight compliance deadlines may require a shorter duration.

## 7. Specifying conditions during the acceptance duration

Duration is meaningful only when the organization defines conditions that must be maintained throughout the decision’s validity.

### Control conditions

Specify which controls must continue operating, who operates them, what evidence must be retained, and how control failures are handled. For example, while awaiting patching, the organization may require network isolation, access restriction, increased monitoring, and checks for signs of exploitation.

### Scope conditions

Bound the systems, data, users, functions, environments, or vendors permitted to continue operating. If scope expands, reassess before applying the decision to the new portion.

### Treatment plan conditions

Record design, procurement, deployment, testing, acceptance, and finding-closure milestones. Each milestone requires an accountable owner and completion evidence.

### Reporting conditions

Define reporting frequency, tracking metrics, alert thresholds, and events requiring immediate reporting. For example, asset incidents, configuration changes, exploitation alerts, or control failures may trigger escalation.

### Expiration conditions

State clearly what happens when the expiration date arrives without a new decision. This may require disabling features, revoking privileges, restricting access, switching to a safe fallback, or escalating to an authorized level. Decisions should not remain active merely because no one processed the renewal file.

## 8. Tracking duration and managing reminders

Organizations need centralized tracking to identify decisions nearing expiration, already expired, or no longer meeting conditions.

### Recommended data fields to manage

- Decision ID and Risk ID.
- Risk owner and approver.
- Approval date and effective start date.
- Expiration date and next review date.
- Remediation milestones and status of each action.
- Control conditions that must be maintained.
- Metrics, alert thresholds, and monitoring owner.
- Decision status: active, expiring soon, pending re-approval, expired, revoked, or closed.
- Links to records and evidence.

### Multi-stage reminders

Reminders can be configured ahead of expiration based on risk level and time needed for approval. For instance, the system sends notices at 30 days, 14 days, and 3 days remaining. This is merely a configuration example; reminder windows must give owners time to prepare assessments and approvers time to review.

### Assigning accountability

The risk owner is accountable for initiating reviews. Risk management or governance tracks the overall list and reminds units. Approvers review fresh submissions. A secretary or system admin may operate reminders, yet does not replace owner accountability.

### Governance reporting

The Board or executive management may receive summary reports on active decisions, expiring items, overdue items, repeated renewals, risks above appetite, and delayed remediation actions. Reports must highlight materiality and impact, not merely count items.

## 9. Reviewing before expiration

Reassessment should begin early enough to avoid a gap between expiration and a new decision.

### Review checklist

1. Do the risk scenario and scope remain accurate?
2. Has residual risk changed in likelihood or impact?
3. Were committed controls deployed and operated?
4. Is current evidence sufficient and up to date?
5. Have incidents, signs of exploitation, vendor changes, or obligation shifts occurred?
6. Did the treatment plan meet milestones? If delayed, what are the causes and revised plan?
7. Does the risk still sit within appetite and limits?
8. Is a new duration reasonable given risk level and monitoring capability?
9. Do the proposer and approver still hold appropriate authority?
10. Do scope, conditions, compensating measures, or decision revocation need changes?

### Possible outcomes

- Close decision because risk is treated and verified.
- Re-accept for a new duration with updated conditions.
- Long-term acceptance if criteria are met and approved by proper authority.
- Require further treatment or modify operational scope.
- Reject renewal and apply operational restriction or shutdown plan.
- Escalate because risk exceeds appetite, capacity, or authority.

Review must not merely extend the old expiration date. Re-evaluate the risk basis and document rationale for the new outcome.

## 10. Renewing acceptance duration

Renewal is a new decision or formal re-approval under established procedures. Renewal must be reviewed prior to expiration with sufficient time for assessment and approval.

### When can renewal be considered?

- The treatment plan remains viable yet needs justified additional time.
- Compensating controls are operating with evidence.
- Residual risk remains within reviewable appetite and authority bounds.
- No mandatory obligations are violated.
- Impact of continued acceptance has been reassessed.
- New completion milestones, resources, and clear owners exist.

### Renewal record contents

- Reasons for failing to complete within prior duration.
- Actual progress versus plan.
- Evidence of compensating controls.
- Updated residual risk assessment.
- Incidents or changes during the period.
- Alternative options considered.
- New duration and selection rationale.
- Interim milestones, accountable owners, and resources.
- Rejection or revocation conditions if further delays occur.
- Approver with proper authority.

### No automatic renewal

Submitting a renewal request by the owner does not automatically extend the old decision. If process requires approval prior to expiration, the decision must finish on time. Organizations must define a default action when no new approval exists, such as restricting functionality or halting the risky activity.

### Repeated renewals

Repeated renewals are a signal requiring investigation. Root causes may include poor time estimation, lack of budget, lack of staff, vendor dependency, infeasible solutions, or underestimating risk. When renewal counts exceed internal thresholds, escalate to reconsider treatment strategy and management accountability.

## 11. Handling expired decisions

When expiration arrives, the organization needs clear statuses and actions. Overdue decisions must not continue to be treated as accepted.

### Risk has been treated

Verify deployed measures, test effectiveness, and update residual risk. If risk has dropped to an acceptable level per process, close the old decision and record the new state.

### Risk persists and is re-approved

Record a new decision with updated scope, duration, conditions, and approver. Do not overwrite history to make it appear the old decision never expired.

### Renewal is not approved

Execute the plan defined in the record: restrict access, disable features, isolate systems, stop data processing, or switch to an alternative. Notify affected units and document execution evidence.

### No new decision yet

If a file remains pending when the old duration ends, apply the approved expiration rule. Do not treat silence as consent. If an emergency decision is needed to sustain operations, use the dedicated emergency mechanism and document fully.

## 12. Emergency acceptance and short durations

During certain incidents or urgent business situations, an organization may need a rapid decision on continuing an activity before normal workflows can finish. This mechanism must be pre-defined.

### Conditions for use

- Essential need to maintain service or protect vital interests.
- Rapid assessment of scenario, impact, and feasible options completed.
- Decision-maker holds emergency authority per charter.
- Scope and duration are clearly bounded.
- Compensating controls and heightened monitoring exist.
- Plan exists to complete documentation and post-decision review.

### Limits of the emergency mechanism

Emergency processes do not allow bypassing mandatory obligations or exceeding authority. Do not use this mechanism to legitimize a pre-known prolonged exception. If no safe and compliant option exists, restrict or halt operations.

### Post-decision review

Once stabilized, complete the record, verify applied measures, reassess residual risk, and decide to continue, treat, or revoke. Retain both the rationale for rapid action and information constraints at that moment.

## 13. Events invalidating a decision before expiration

Expiration is not the sole condition for review. A decision must be assessed early or revoked when events arise that materially alter the approval basis.

Triggers may include:

- Discovery of a severe vulnerability or new exploitation evidence.
- An information security incident or signs of intrusion.
- Compensating controls fail, are disabled, or no longer cover scope.
- Data scope, user count, or service criticality increases.
- Vendor, contract, architecture, or data processing location changes.
- New regulations, obligations, or commitments emerge.
- Residual risk exceeds appetite, limit, or approaches capacity.
- Key assumptions are proven false.
- Remediation plan misses a critical milestone or resources become unavailable.
- Authority or risk owner changes.

When an event occurs, the owner must notify per escalation thresholds and assess whether to suspend the decision during reassessment.

## 14. Roles and responsibilities

| Role | Responsibility regarding acceptance duration |
|---|---|
| Risk owner | Proposes duration, monitors conditions, initiates reviews, and submits renewals or closures |
| Asset / service owner | Provides scope, impact, operational plan, and expiration condition details |
| CISO / information security | Monitors controls, threats, incidents, and alerts when acceptance basis shifts |
| Risk management / GRC | Maintains central records, verifies criteria, issues reminders, and summarizes overdue decisions |
| Executive management | Approves within delegated scope, resolves resources, and escalates material risks |
| Board / delegated committee | Oversees appetite, material risks, prolonged exceptions, and decisions within authority |
| Legal / compliance | Confirms obligations, contract terms, and mandatory time limits |
| Technology / operations | Executes compensating controls, remediation milestones, and restrictions or shutdowns upon expiration |
| Internal audit | Independently assesses records, authority, monitoring, and evidence within audit scope |

One person may hold multiple roles depending on organizational structure, yet conflicts among proposer, control operator, and approver must be avoided. The authority matrix must specify who may accept which risk types and for what maximum duration.

## 15. Records and evidence on duration

Records must enable traceability from risk assessment to decision, monitoring, and final outcome.

### Minimum information

- Risk ID, scenario description, and scope.
- Inherent risk, residual risk, and assessment method.
- Existing controls, compensating controls, and effectiveness evidence.
- Comparison with appetite, tolerance, limits, capacity, and obligations.
- Rationale for chosen duration and review cycle.
- Approval date, start date, and expiration date.
- Review dates, remediation milestones, and accountable owners.
- Maintenance conditions, escalation conditions, and expiration conditions.
- Proposer, reviewer, approver, and authority basis.
- Reviews, renewals, modifications, revocations, and closures.
- Evidence of notifications and actions taken at expiration.

### Sample duration tracking record

| Field | Illustrative example |
|---|---|
| Risk ID | RA-2026-014 |
| Scenario | Vulnerability on legacy application server could be exploited to access data |
| Residual risk | Conditional high per internal method |
| Decision | Temporary acceptance with compensating measures |
| Approval date | 05/03/2026 |
| Effective start | 06/03/2026 |
| Expiration date | 30/04/2026 |
| Review | Weekly and upon exploitation alerts |
| Remediation milestone | Complete patch testing by 20/04/2026 |
| Owner | Service owner |
| Approver | Authorized party per delegation matrix |
| Conditions | Network segment isolation, access restriction, heightened monitoring |
| Action on expiration | Halt external access if no new approval exists |

Dates in the table only illustrate record structure. Actual durations must be set by risk level, obligations, and organizational rules.

### Record retention and protection

Acceptance records may contain sensitive information on weaknesses, architecture, and controls. Restrict access, protect integrity, retain version history, and comply with applicable retention periods. Avoid recording sensitive details beyond accountability and governance needs.

## 16. Metrics for managing acceptance duration

Metrics help leadership determine whether the organization controls acceptance decisions effectively.

| Metric | Meaning | Usage |
|---|---|---|
| Decisions expiring soon | Volume needing review in the coming period | Plan treatment and approvals |
| On-time review rate | Compliance with review cycles | Identify units frequently missing checkpoints |
| Overdue decisions | Cases no longer valid per record | Escalate and execute expiration plans |
| Renewal rate | Dependence on extending acceptances | Analyze root causes and treatment feasibility |
| Average renewal count | Persistence of retained risks | Identify risks retained long-term |
| Remediation milestone completion rate | Progress on committed conditions | Evaluate accountability and resources |
| Early revoked decisions | Frequency initial conditions cease to hold | Check monitoring quality and assumptions |
| Risks exceeding appetite during duration | Degree of risk shift or deviation | Review decision effectiveness and escalation mechanisms |

Governance quality should not be judged solely by reducing overdue decisions. An organization could lower that count by formally closing records prematurely or setting overly long durations. Examine evidence quality, treatment outcomes, risk levels, and renewal causes.

## 17. Example: acceptance duration for a cloud vendor risk

An enterprise uses a cloud service to run its CRM. The vendor holds on-demand support access. Inspection shows post-session privilege revocation is not automated; logs are stored but not yet ingested into centralized monitoring.

### Initial assessment

The assessment team identifies residual risk related to lingering access and delayed detection. Existing controls include dedicated accounts, MFA, per-session approval, and time limits. Risk is reviewed within conditional appetite, and no mandatory obligations are found violated at assessment time.

### Selecting duration

The risk owner proposes temporary acceptance for the duration needed to deploy automated revocation and integrate monitoring. Duration is set based on the deployment plan, testing capacity, exposure level, and review schedule. The decision has a mid-term progress check and an expiration date prior to contract review.

### Interim conditions

- Each support session must be approved and scoped to the request.
- Monitors review logs after each session.
- Access privileges are reviewed weekly.
- Anomalous events must be reported immediately.
- Vendor must notify of changes in support personnel or accounts.
- Owner must report deployment progress per agreed milestones.

### Review and decision

Prior to expiration, the team verifies automated revocation is deployed, tests access sessions, checks alerts, and confirms logs are monitored. If controls meet requirements, residual risk is reassessed and the temporary decision is closed or replaced appropriately. If unmet, the organization reassesses risk, considers additional measures, and renews only with rationale, proper authority, and updated conditions.

### If expired without approval

Under approved conditions, remote support access is suspended until a new decision exists. Operations retains evidence of privilege revocation and notifies the service owner. This prevents situations where a decision expires while access remains active out of control.

## 18. Common mistakes

**Recording only an expiration date without a review cycle.** Risks can shift before expiration; appropriate check-in points are required.

**Setting duration by project schedule without examining risk.** The time a vendor needs to finish work is not automatically the duration the organization can accept the risk.

**Letting decisions auto-renew.** Renewals require assessment and approval under proper authority; silence is not consent.

**Omitting expiration conditions.** Without defining actions when validity ends, operations may continue out of habit.

**Using one cycle for all risks.** Different risks, controls, and rates of change need tailored review cadences.

**Failing to link duration to remediation milestones.** Decisions may drag on without substantive progress.

**Repeated renewals without root-cause analysis.** This can mask resource shortages, unfeasible plans, or acceptance becoming a default state.

**Ignoring early invalidation triggers.** An incident or control failure may invalidate a decision prior to expiration.

**Failing to retain decision history.** Modifying expiration dates without saving old versions destroys traceability and accountability.

**Equating acceptance duration with obligation waiver duration.** Internal decisions cannot alter legal or contractual obligations.

## 19. Acceptance duration review checklist

Before approving, reviewers may ask:

1. Are residual risk and accepted scope clearly described?
2. Does the risk level qualify for acceptance consideration?
3. Does the rationale for duration tie to risk level, controls, and obligations?
4. Are approval date, effective date, expiration date, and review date distinguished?
5. Do remediation milestones have accountable owners and completion evidence?
6. Are control conditions and scope limits during the duration clear?
7. Are metrics, warning thresholds, and reassessment triggers defined?
8. Is there a concrete plan if renewal is denied or the decision expires?
9. Does the approver hold proper authority and understand the impact?
10. Do reminder and review workflows start early enough?
11. Does renewal require reassessment and fresh approval?
12. Are records and decision history traceable and auditable?

If critical conditions are missing, records must be supplemented before approval. For risks violating mandatory obligations or capacity, shift to meeting obligations, reducing risk, or halting operations under proper authority.

## Self-check

**Scenario:** An enterprise temporarily accepts risk for a legacy server that cannot be patched because the application relies on an end-of-support library version. The decision is valid for 60 days, requiring network isolation and enhanced monitoring. After 45 days, the server replacement project slips; an emergency patch is released by the vendor; operations has not tested compatibility. The risk owner requests a 60-day renewal via email because “compensating controls are in place.”

Determine:

- Which factors must be reassessed before renewal?
- Should the same 60-day duration be kept for the next renewal?
- What evidence is needed regarding compensating controls and the new patch?
- Who must review and approve the renewal?
- Which conditions must apply if no approval exists before expiration?
- Which interim milestones help prevent continued renewals without progress?

**Suggested answers:** Reassess exploitability, exposure, isolation status, monitoring quality, incidents during the period, replacement progress, and patch testing feasibility. The new duration must reflect risk level and a verifiable plan, not default back to 60 days. Evidence must include isolation configurations, monitoring logs, intrusion check results, compatibility analysis, and deployment plan. The risk owner submits the file; CISO and service owner provide assessment; approval level is set by risk level and authority matrix. If no new approval exists at expiration, apply pre-defined rules, such as restricting access or halting the risky service. Interim milestones may include completing testing, deciding upgrade/replacement approach, deployment, verification, and risk closure.

## Conclusion

Acceptance duration defines the timeframe during which a residual risk acceptance decision holds within specific scope and conditions. Organizations must distinguish effective date, expiration date, review cycle, and remediation milestones; choosing duration based on risk level, uncertainty, control effectiveness, obligations, and monitoring capability. Decisions must have owners, conditions, reminders, expiration actions, and approved renewal processes. When events alter the original basis, reassess immediately. A decision with a clear duration enables the organization to preserve accountability and prevent accepted risks from persisting beyond governance intent.
