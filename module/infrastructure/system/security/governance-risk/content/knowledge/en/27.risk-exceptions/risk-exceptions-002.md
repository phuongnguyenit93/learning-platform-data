# Exception Request Justification

## 1. What Is an Exception Request Justification?

In information security risk management, a **risk exception** is a bounded approval allowing an activity, system, asset, or business unit to temporarily not meet an issued control or policy requirement. Submitting an exception request requires stating why the organization cannot yet or cannot meet the requirement within the proposed scope, the benefit being protected, the resulting risk, and how risk will be managed while the exception is active.

The exception request justification is the rationale supporting that request. It must help the authorized approver answer: why the exception is needed, why other compliance options are not feasible, what happens if denied, what risk is created or retained, and why the proposed duration and compensating measures are reasonable.

For example, a legacy system controlling manufacturing equipment cannot immediately upgrade to a version supporting MFA because the control software is incompatible and replacement requires halting the production line during peak season. The operations unit may request a time-bound exception, attaching compatibility evidence, access restriction via an intermediary server, session monitoring, an accountable owner, and an upgrade plan. This justification can be considered because it presents concrete technical and operational constraints, mitigation options, and an exit roadmap.

A statement like "deploying MFA is inconvenient" or "the unit lacks budget" is insufficient to prove an exception is necessary. The requester must present facts, evaluate alternatives, and pinpoint the risk the authorized approver needs to accept.

In the **SECURITY_GOVERNANCE_RISK** module, developing an exception justification connects to risk appetite, governance accountability, treatment plans, and evidence for decision-making and audit. Exceptions must have a clear scope, accountable owner, control conditions, validity period, and review mechanism.

## 2. Distinguishing Exceptions from Related Decisions

The following concepts often appear together but carry distinct meanings:

| Concept | Meaning | Example |
|---|---|---|
| Risk exception | Allowing a bounded deviation from an internal control or policy requirement under delegated authority | Temporarily using a compensating authentication workflow for a legacy system |
| Risk acceptance | An authorized decision-maker agreeing to retain residual risk after understanding its basis and consequences | Accepting a service's residual risk level after controls are deployed |
| Policy waiver | Waiving application of a policy clause under a defined mechanism | Allowing a team to follow a different process for a specific period |
| Control deviation | Implementing or operating a control differently from its standard design | A log source not yet sent to the SIEM during a migration window |
| Compensating control | Supplementary measures used to reduce risk when the primary control cannot yet be fully applied | Restricting access via a jump server, session recording, and manual review |
| Non-compliance | Failure to meet applicable legal, contractual, regulatory, or policy requirements | Failing to perform mandatory notification within the required deadline |

An exception typically accompanies a risk acceptance decision, though the two are not identical. The exception defines which requirement may deviate, in what scope, and for how long; risk acceptance identifies who agrees to retain the risk and under what conditions.

An internal decision cannot waive legal obligations, mandatory regulations, or contractual commitments that the organization has no authority to alter. If a requirement is mandatory, a compliant solution or appropriate legal guidance must be sought; an exception form must not be used to legitimize a violation.

## 3. When Might an Exception Request Be Needed?

An exception may be considered when the organization has a legitimate rationale and can demonstrate that the standard requirement cannot yet be met within a defined scope. Common justification categories include:

### 3.1. Technical or Compatibility Constraints

Legacy systems, specialized equipment, or vendor applications may not support new control mechanisms. Immediate changes could break functionality, void support, or cause unacceptable disruption.

The justification must specify versions, configurations, test results, vendor limitations, upgrade options, and expected timelines. Consider whether an intermediary control layer can be deployed instead of waiving the entire requirement.

### 3.2. Business Continuity or Critical Service Availability

Applying a control immediately might require system downtime, altering operational schedules, or disrupting essential services. For instance, an authentication change could disrupt a manufacturing line or transaction processing during peak periods.

The justification must describe the impact of downtime, safe change windows, service continuity plans, and when full compliance can be achieved. "Critical service" must be substantiated by criticality tier, service commitments, and business continuity plans.

### 3.3. Transition Periods or Project Dependencies

The organization may be migrating platforms, changing vendors, or deploying a new architecture. During transition, some requirements may not yet be fully met in the legacy environment.

The justification must specify project milestones, dependencies, legacy decommissioning plans, and measures applied during transition. The exception should expire once the transition milestone is reached or underlying assumptions no longer hold.

### 3.4. Short-Term Capability or Resource Constraints

The organization may lack specialized staff, deployment time, or approved budget. This is a relevant factor to consider, but not automatically a strong enough justification on its own.

The requesting unit must present alternatives considered, such as phased deployment, external support, alternative services, scope reduction, or prioritizing critical assets. If only lack of budget is cited without options or a roadmap, approvers cannot tell whether this is a real constraint or governance procrastination.

### 3.5. Specialized Business Requirements

A process may have characteristics different from standard control models—such as specialized medical devices, isolated research environments, or emergency response workflows. The unit must substantiate the unique requirement, affected targets, and how alternative controls still protect the objective.

### 3.6. Incidents or Emergency Situations

During incident response, the organization may need to temporarily open access, isolate a control, or use emergency accounts to restore service. This requires a separate emergency workflow, time limits, full logging, and post-event review.

Do not use the standard exception process to delay handling an ongoing incident. Once stabilized, temporary privileges must be re-evaluated, unnecessary access revoked, and post-incident review records preserved.

### 3.7. Third-Party Dependencies

A vendor may not yet support a control requirement or may have it on their product roadmap. The justification must include vendor confirmation, contract clauses, dependency level, compensating options, and replacement choices.

A vendor's refusal to change does not remove the organization's risk management accountability. Consider restricting shared data, connectivity, access rights, monitoring, and service termination or replacement conditions.

## 4. Criteria for a Compelling Exception Justification

A strong justification should include the following components:

1. **Specific requirement:** state the exact policy, clause, or control being excepted; avoid vague phrasing like "requesting security exemption."
2. **Precise scope:** identify relevant systems, assets, data, users, locations, environments, and processes.
3. **Verifiable constraints:** describe what prevents meeting the requirement and supply evidence.
4. **Necessity:** explain why the exception is needed to preserve business objectives or avoid specific impacts.
5. **Alternatives analysis:** list options evaluated and why they are infeasible or insufficient.
6. **Impact if rejected:** present realistic consequences of stopping, altering, or delaying the activity.
7. **Resulting risk:** describe likelihood, impact, affected parties, and added risk caused by the deviation.
8. **Compensating controls:** list supplementary controls, coverage, and verification methods.
9. **Duration and exit roadmap:** define expiry date, remediation milestones, and exception closure criteria.
10. **Accountability and approval:** identify requester, risk owner, control owner, and authorized approver.

A justification need not be lengthy if the facts are clear. However, it must be concrete enough for someone not directly operating the system to understand the decision and evaluate whether the proposed scope is proportionate to the benefit.

## 5. Justification Presentation Structure

The following structure can be used:

> Because **[specific constraint or condition]** exists on **[system/scope]**, the unit cannot yet meet **[control requirement]** before **[target date]**. Immediate enforcement could lead to **[substantiated impact]**. The unit has evaluated **[alternative options]**, but **[why infeasible]**. Therefore, the unit requests an exception within **[targets and boundaries]** until **[expiry date]**, applying **[compensating controls]**, with **[accountable owners]** and a roadmap for **[remediation/full compliance]**.

Follow the summary with supporting data and evidence. The template is only a framing guide; do not enter unverified assumptions as established facts.

### 5.1. Examples of Weak vs. Improved Justifications

| Weak Justification | Problem | Better Justification |
|---|---|---|
| "Insufficient budget to deploy MFA." | Lacks scope, data, options, or timeline | "Control application version X does not support MFA per vendor confirmation. Upgrading requires replacing gateway hardware and is scheduled for the March maintenance window. The unit requests an exception for 6 technical accounts until the specific date, restricting access via jump server, per-session approval, and logging." |
| "Legacy system cannot be changed." | Absolute claim without verification | "Testing in the staging environment showed enabling the new authentication breaks connectivity between the controller and software version Y. Test report and vendor confirmation are attached; an upgrade plan is underway." |
| "Need exception due to urgent work." | Gives no event, duration, or impact | "To restore service after an incident, the team needs emergency admin access for up to 4 hours. Access is granted per ticket, session-logged, alerted to on-call staff, and automatically revoked upon expiration." |

## 6. Analyzing Alternatives Before Requesting an Exception

The requesting unit must prove it considered ways to meet the requirement. Options to evaluate include:

- Deploying the full control per standard design.
- Phased deployment, prioritizing critical assets and accounts.
- Adjusting processes or configurations to satisfy the requirement without major investment.
- Using an alternative control providing equivalent or risk-commensurate protection.
- Narrowing the scope of activities, data, or users requiring the exception.
- Replacing the system, vendor, or technology.
- Halting the risk-creating activity if no acceptably safe option exists.

For each option, document cost, timeline, operational impact, risk reduction, and rationale for selection or rejection. If an alternative can satisfy the requirement within a reasonable timeframe, evaluate that option before seeking an exemption.

### 6.1. Distinguishing Infeasibility from Inconvenience

Infeasibility is typically backed by evidence of technical, contractual, operational safety, or unchangeable short-term dependency limits. Inconvenience usually involves extra steps, habit changes, training time, or routine costs. Inconvenience may call for change management, user support, or phased rollout; it should not by default justify an exception.

High cost can be a valid factor when quantified and weighed against risk severity, though it is not automatically decisive. Consider criticality, consequences, obligations, and prioritized investment choices.

## 7. Assessing Risk Created by the Exception

An exception can reduce the effectiveness of one or more controls, so risk must be assessed within that exception's exact scope. The assessment should clarify:

- Assets, data, services, and objectives potentially affected.
- Root causes or risk pathways emerging when the requirement is unmet.
- Likelihood and impact during the exception validity period.
- Existing controls still operating and controls that are missing.
- Which portion of risk the compensating controls mitigate.
- Residual risk after applying compensating controls.
- Whether the risk falls within appetite and acceptance authority.

Do not evaluate an exception solely on business justification. A highly legitimate rationale can still carry high risk; in that case, stronger measures, narrower scope, shorter duration, or rejection may be needed if risk cannot be managed.

## 8. Compensating Controls and Exception Conditions

Compensating controls are supplementary measures aimed at reducing risk while the standard control cannot yet be applied. They must be selected according to scenario, scope, and root cause.

Examples:

| Unmet Requirement | Compensating Controls to Consider | Required Evidence |
|---|---|---|
| Cannot enable MFA on legacy app | Allow access only via MFA-enabled jump server; restrict source and device; monitor sessions | Jump server config, account list, session logs, access audit results |
| Cannot patch system during operation window | Network isolation, disable unnecessary services, traffic filtering, monitor exploit indicators | Scan results, network rules, monitoring records, patch schedule |
| Cannot automate access review | Manual review on shorter cycle, data owner attestation | Entitlement list, sign-off minutes, access revocation logs |
| Vendor does not support full logging | Restrict functionality and privileges, require periodic reports, monitor connection from org side | Service terms, vendor reports, gateway logs |

Compensating controls must have an owner, frequency, scope, verification method, and duration. Do not merely name a tool without describing its actual configuration and operation. If compensating controls cannot demonstrate effectiveness, assess risk conservatively.

### 8.1. Minimum Conditions Attached to an Exception

An approved exception typically must specify:

1. Scope of covered assets, systems, accounts, data, and environments.
2. Requirement or control being exempted, modified, or deferred.
3. Start date and expiry date.
4. Compensating controls and verification frequency.
5. Risk owner and control owner.
6. Remediation roadmap and intermediate milestones.
7. Thresholds or events mandating exception revocation.
8. Approver and risk acceptance conditions.

## 9. Practical Examples of Exception Justifications

### 9.1. Legacy System Not Supporting MFA

**Context:** A manufacturing control system runs an older software version. The vendor confirms this version does not support MFA for the admin interface. Upgrading requires replacing the controller and halting the production line during a planned maintenance window.

**Request justification:** Operations cannot enable MFA directly on the system before the maintenance window without risking control connection loss. Hot upgrading was evaluated, but testing showed incompatibility; immediate hardware replacement would disrupt production before a safe cutover option exists.

**Scope and controls:** Requesting exception for 4 admin accounts in production until the upgrade window ends. All sessions must traverse an MFA-enabled jump server, be pre-approved, restricted by network address, logged, and reviewed post-session. Unused accounts must be locked.

**Evidence:** Vendor confirmation, compatibility test results, account list, network diagram, jump server logs, approval tickets, and upgrade plan.

**Review conditions:** Exception expires once MFA is deployed directly or system version changes. If login outside the jump server or log interruption is detected, access must be locked and the exception re-evaluated immediately.

### 9.2. Deferring Patching During Peak Season

**Context:** A transaction-processing server requires patching, but the patch may alter libraries connecting to payment terminals. Peak season is approaching and the vendor has not finished compatibility testing.

**Request justification:** The unit proposes deferring patch deployment briefly to complete testing and avoid transaction disruption. The justification must include vulnerability severity, exploitability, exposure level, and impact if service goes down.

**Compensating controls:** Restrict admin access, isolate unnecessary services, increase monitoring, apply appropriate filtering rules, and prepare a rollback plan. If the vulnerability is actively exploited or poses severe consequences, prioritize immediate patching or isolation rather than relying solely on peak-season justification.

### 9.3. Vendor Not Yet Supporting a Logging Requirement

**Context:** A critical SaaS service does not yet provide granular logs for certain admin actions. The current contract has 8 months remaining, and the vendor confirms extended logging is on their product roadmap.

**Request justification:** The organization cannot obtain granular platform logs within the current timeframe due to service-tier functional limits. Switching vendors immediately would disrupt workflows and incur data migration costs.

**Controls and boundaries:** Reduce admin privileges, require periodic vendor activity reports, monitor logins at the SSO gateway, log actions observable from the organization's side, and schedule contract re-evaluation. Explicitly record actions remaining unobservable so leadership understands detection limits.

## 10. Insufficient or Rejectable Justifications

Not every request should be approved. Signs that a justification lacks sufficient basis include:

- Citing only inconvenience or lack of time without impact analysis.
- Failing to specify which requirement is excepted and the scope of application.
- Lacking evidence for cited technical or contractual constraints.
- Failing to evaluate alternatives or compensating controls.
- Requesting an indefinite exemption or lacking an exit plan.
- Failing to identify risk owner, control owner, or authorized approver.
- Risk exceeding appetite without mitigation options or escalation.
- Requesting an exception to bypass legal obligations or non-waivable mandatory clauses.
- Conflict of interest or requester self-approving contrary to segregation of duties.

Reviewers may request additional information, narrow scope, shorten duration, require extra controls, or reject. Decisions must state rationale and next steps so the requesting unit knows how to proceed.

## 11. Exception Review and Approval Process

The process can be implemented in the following steps:

### Step 1. Identify Requirement and Requesting Entity

The unit specifies the policy or control requiring exception, assets, scope, duration, and accountable owners. Check whether the requirement falls under internal exception authority or mandatory obligation.

### Step 2. Write Justification and Gather Evidence

Present constraints, necessity, impact if rejected, alternatives evaluated, and supporting evidence. Explicitly state assumptions or unverified details.

### Step 3. Assess Risk

The risk owner and information security team evaluate likelihood, impact, current risk, and risk arising from the exception. Determine appetite breach and affected stakeholders.

### Step 4. Define Compensating Controls and Validity Period

Select supplementary controls, operators, frequency, evidence, and expiry date. Develop a remediation plan to achieve full compliance.

### Step 5. Independent Review and Authority Check

Risk management, information security, legal, or compliance review per function. Identify the appropriate approver based on risk severity and delegation matrix.

### Step 6. Decision

The authorized approver may approve, conditionally approve, request revisions, request additional evidence, or reject. Decisions must be recorded and communicated to relevant parties via internal workflow.

### Step 7. Monitor and Review

The control owner operates compensating controls; the risk owner monitors KRIs, conditions, and remediation progress. Review prior to expiry or immediately upon trigger events.

### Step 8. Close or Renew

Once the standard requirement is met, verify evidence and close the exception. If renewal is needed, re-assess justification, risk, controls, and authority; do not auto-renew merely because the plan is incomplete.

```mermaid
flowchart TD
    A[Unit identifies requirement needing exception] --> B[Write justification and gather evidence]
    B --> C[Assess risk and obligations]
    C --> D[Propose compensating controls and validity period]
    D --> E[Review and verify authority]
    E --> F{Decision}
    F -- Conditional approval --> G[Monitor exception and remediation plan]
    F -- More information needed --> B
    F -- Reject --> H[Enforce standard requirement or alternative]
    G --> I{Requirement met?}
    I -- Yes --> J[Verify and close exception]
    I -- No --> K{Exception still needed?}
    K -- Yes --> C
    K -- No --> J
```

## 12. Roles and Responsibilities

- **Requester:** describes the need, scope, justification, alternatives, and provides truthful evidence.
- **Risk owner:** accountable for risk assessment, management controls, and monitoring exception conditions.
- **Control owner:** confirms current control status, operates compensating controls, and supplies evidence.
- **Information security team:** assesses technical impact, vulnerabilities, exploitability, and suitability of compensating controls.
- **Risk management function:** verifies methodology, appetite, threshold breaches, and decision records.
- **Legal or compliance:** identifies applicable legal, contractual, and mandatory obligations.
- **Approver:** decides within delegated authority and clearly understands residual risk.
- **Internal audit:** independently assesses the process and decision trail within assigned scope.

Requesters should not self-approve their own exceptions where prohibited by segregation of duties. Approvers must hold sufficient authority for the stated risk level, assets, and impact.

## 13. Monitoring, Renewal, and Revocation

Exceptions must be managed throughout their active lifecycle. Early review triggers include:

- Changes to asset scope, data, users, or access rights.
- Incidents, signs of exploitation, or new alerts.
- Compensating controls losing effectiveness or not operating.
- Risk exceeding approved thresholds or appetite.
- Remediation project falling behind schedule or initial assumptions becoming invalid.
- Vendor changes to service, contract, or support status.
- Updates to legal, contractual, or policy requirements.

Renewals require new or updated justification, risk re-assessment, and confirmation that compensating controls remain suitable. Record the approver, new expiry date, and concrete exit plan.

Revoking an exception may be necessary when approval conditions are violated, compensating controls fail, risk exceeds thresholds, or mandatory requirements arise. Upon revocation, the unit must enforce the standard requirement, isolate the activity, or execute a pre-approved fallback option.

## 14. Exception Request Record Template

The template below illustrates how to structure a request. Details, dates, and statuses must be replaced with actual data; the example is not an approved decision.

```yaml
exception_id: EXC-EXAMPLE-01
title: Direct MFA exception for legacy control system
requester: Production Operations Unit
risk_id: RSK-OT-ACCESS-01
policy_or_control:
  reference: Multi-factor authentication requirement for administrative access
  requirement: MFA for all administrative accounts accessing critical systems
scope:
  systems:
    - Legacy production control system
  accounts:
    - 4 technical accounts listed in the control appendix
  environment: Production
reason_category: Technical compatibility and operational continuity
reason_summary: >-
  Current version does not support direct MFA per vendor confirmation.
  Testing indicates authentication changes may disrupt control connectivity.
  Upgrade requires an approved maintenance window.
evidence:
  - Vendor compatibility limitation confirmation
  - Staging environment test report
  - Upgrade plan and maintenance window
alternatives_considered:
  - Immediate upgrade: Infeasible due to incomplete testing and transition prep
  - System replacement: Requires long-term replacement project
  - MFA-enabled jump server: Can be deployed as compensating control
impact_if_rejected: Risk of production line disruption from incompatible authentication changes
risk_assessment:
  likelihood: To be assessed using evidence and internal scale
  impact: To be assessed per line criticality
  residual_risk: Pending review
compensating_controls:
  - Access restricted via MFA-enabled jump server
  - Per-session approval and source connection restriction
  - Session logging and post-session review
  - Lock unused accounts
risk_owner: Production System Owner
control_owner: Privileged Access Management Team
requested_start: 2026-12-10
requested_expiry: 2027-03-31
remediation_plan:
  action: Upgrade system and deploy direct MFA
  milestone: Complete compatibility testing before maintenance window
  owner: System Owner and Vendor
approval:
  status: Pending
  approver: Authorized tier per delegation matrix
  decision_date: null
review_triggers:
  - Access detected outside jump server
  - Session logging interrupted
  - Change in system criticality or scope
```

Official records should link to evidence stored in a controlled repository; do not embed passwords, secret keys, or unnecessary sensitive data in the form. The expiry date must align with the remediation roadmap and be confirmed by the approver.

## 15. Audit Evidence

To demonstrate proper exception management, organizations should retain:

- Exception request and justification provided by the requesting unit.
- Policy, control, or clause proposed for deviation.
- Scope of assets, data, systems, and users.
- Evidence supporting technical, business, contractual, or timeline constraints.
- Analysis of alternatives and impact if rejected.
- Risk assessment, appetite check, and residual risk.
- Compensating controls, owners, frequency, and verification results.
- Decision, approver, date, conditions, and duration.
- Records of monitoring, alerts, renewals, changes, or revocation.
- Evidence of remediation completion and exception closure.

Each record should carry a unique ID, version, update timestamp, and decision history. Access controls and retention periods should follow the organization's records management policy.

## 16. Common Mistakes When Writing Exception Justifications

| Mistake | Consequence | How to Improve |
|---|---|---|
| Citing only lack of budget or staff | Fails to prove necessity and constraint severity | Compare alternatives, costs, timelines, and risk levels |
| Failing to specify the control to exempt | Approver does not know the decision boundary | Record exact clause, control ID, and specific requirement |
| Requesting exception for entire system or unit | Overly broad scope, hard to control | Narrow to specific assets, accounts, data, and environments |
| Providing no evidence | Justification becomes subjective claim | Attach test reports, vendor confirmations, logs, or plans |
| Skipping alternatives analysis | Misses lower-risk compliance paths | Document evaluated options and rejection rationale |
| Omitting impact if rejected | Decision consequences remain unclear | Describe operational, service, and obligation impacts |
| Lacking compensating controls | Risk increases unmanaged | Define compensating controls, owners, and evidence |
| Requesting indefinite exemption | Exception becomes permanent state | Set expiry date, remediation milestones, and closure criteria |
| Treating approval as absolving accountability | Nobody monitors residual risk | Assign risk owner and review cadence |
| Using exceptions to bypass mandatory requirements | Creates severe legal and governance risk | Verify obligations and find compliant alternatives |

## 17. Practice Exercise

A warehouse operations unit uses a legacy warehouse management system deployed years ago. The system only supports a shared account for a technical function and does not fully log individual actions. The vendor confirms architectural changes are needed to support individual accounts; the project is expected to take four months. The unit requests an exception allowing continued use of the shared account during transition.

Build the justification and request record by answering:

1. Which control requirement is unmet and what account scope is involved?
2. What evidence substantiates the technical constraint and transition timeline?
3. What happens if the exception is rejected immediately?
4. What alternative options could be considered?
5. What risks arise from a shared account and who is affected?
6. What compensating controls can reduce risk over the four months?
7. What are the expiry date, remediation milestones, and revocation conditions?
8. Who are the appropriate risk owner, control owner, and approver?

**Analysis hint:** The justification must state the system version, vendor confirmation, and test results showing individual accounts cannot yet be created. Impact if rejected may be warehouse inbound/outbound disruption from untested changes; substantiate with operational plans. Alternatives include early upgrade, using a proxy or gateway with individual identity, shift-based credential issuance, device restrictions, and per-session ticketing. Compensating controls may include restricting login to fixed admin workstations, pre-shift approval, session recording, action monitoring, and activity reconciliation against on-duty personnel. The exception must be scoped strictly to the specific accounts, environment, and four months; set testing milestones, expiry date, monitor, and revocation triggers if logs break or abuse is detected. If sufficiently effective controls are unavailable, the approver may require restricting operations or reject.

## 18. Pre-Submission Checklist

- [ ] The requirement or control needing an exception is clearly stated.
- [ ] Scope of assets, systems, data, accounts, and environments is tightly bounded.
- [ ] Justification describes constraints and necessity using verifiable facts.
- [ ] Alternative options have been evaluated and explained.
- [ ] Impact if rejected is described.
- [ ] Resulting risk and residual risk level are assessed.
- [ ] Legal, contractual, and mandatory obligations have been checked.
- [ ] Compensating controls have owners, scope, frequency, and evidence.
- [ ] Expiry date, remediation milestones, and closure conditions are defined.
- [ ] Risk owner, control owner, and properly authorized approver are clearly identified.
- [ ] Mechanisms for monitoring, early review, renewal, and revocation are defined.
- [ ] Records and evidence are stored in an access-controlled location.

## 19. Conclusion

An exception request justification must explain concrete constraints, necessity, evaluated alternatives, impact if rejected, and the risk generated while the requirement remains unmet. A well-founded request needs bounded scope and duration, compensating controls, accountable owners, a remediation roadmap, and verifiable evidence. When exceptions are reviewed under proper authority, monitored throughout their validity, and closed once standard requirements are met, the organization can manage deviations in a controlled manner and defend its decisions to leadership and auditors.
