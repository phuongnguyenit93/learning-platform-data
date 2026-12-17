# Approving Risk Exceptions

In practice, there are times when a unit cannot fully meet a security requirement within current timelines or conditions. For example, a legacy system may not support multi-factor authentication, a vendor may need more time to remediate a vulnerability, or a project may require a temporary workaround during a transition phase. If the unit ignores the requirement unilaterally, the organization loses control over risk and struggles to explain decisions during an incident. If every case is rejected without considering context, operations may stall or workarounds outside governance may emerge.

**Risk exception approval** is a controlled process to review and authorize a bounded deviation from policy, standards, or internal control requirements after assessing risk, compensating controls, validity period, and authority. An exception must have a specific scope, legitimate justification, accountable owner, application conditions, and expiration date.

In information security risk governance, exception approval enables transparent decisions when a requirement cannot yet be met. Approval does not eliminate risk and does not automatically waive statutory, regulatory, or contractual obligations. The organization must still assess residual risk, monitor approved conditions, and close the exception upon expiry or when conditions are no longer appropriate.

## 1. What Is a Risk Exception?

A **risk exception** is a time-bound and scope-bound authorization allowing an activity, system, asset, or unit to temporarily not meet a prescribed control or internal requirement. Exceptions typically arise when operational, technical, business, or transition reasons make immediate compliance infeasible.

Examples:

- A legacy application does not yet support MFA and needs time for replacement; meanwhile, the organization restricts access via the management network, uses a jump host, and monitors sessions.
- A vendor needs extra time to deploy encryption meeting the organization's standards; the organization evaluates the data, access scope, and temporary measures before considering approval.
- A server needs to remain on an unsupported software version briefly to finish migration; the exception requires network isolation, heightened monitoring, and a decommissioning plan.
- A business process requires broader temporary access during incident resolution; privileges must be limited by person, purpose, and duration.

An exception must clearly describe which requirement is unmet, which targets are affected, why the deviation is needed, and for how long. Vague phrasing like "requesting security exemption for the system" is insufficient for assessment or approval.

## 2. Distinguishing Exception, Risk Acceptance, and Waiver

These concepts are related but not synonymous. Clear distinction prevents a single approval signature from being misunderstood as resolving all obligations.

| Concept | Meaning | Example |
|---|---|---|
| Exception | Permitting a bounded deviation from an internal requirement or control within a defined scope and duration | Allowing a legacy system without MFA for 60 days with compensating controls |
| Risk acceptance | An authorized decision-maker accepting residual risk after reviewing impact and options | Risk owner accepts residual risk at a delegated tier, with conditions and review date |
| Waiver | A term for a decision not to apply a requirement within a certain scope; must be defined in internal policy | Waiving application of an internal clause for an asset class if authorized |
| Non-compliance | State where a requirement is unmet, possibly occurring without prior approval | System has MFA disabled with no valid exception |
| Remediation | Actions bringing operations back into compliance with the requirement | Upgrading the application to support MFA and testing prior to closing the exception |

An exception may require an accompanying risk acceptance decision, yet both decisions must be reviewed under proper authority. Someone authorized to permit deviation from an internal standard may not necessarily hold authority to accept every level of risk or decide on legal obligations.

### Exceptions Do Not Replace Mandatory Obligations

Internal workflows cannot be used to self-exempt from laws, mandatory regulations, license conditions, or contractual commitments that the organization must obey. If a requirement involves mandatory obligations, consult Legal/Compliance and identify a lawful course of action. When an obligation cannot be met, handle it via appropriate legal or governance channels—never log it simply as an internal exception.

## 3. When Is an Exception Request Needed?

An exception may be considered when there is a concrete rationale, bounded duration, and feasible risk management plan. Common situations include:

- **Technology limitations:** legacy systems or specialized devices do not yet support controls meeting current standards.
- **Vendor dependencies:** a vendor cannot immediately satisfy a contractual or internal standard requirement.
- **System transitions:** a transition phase is needed during data migration, architectural changes, or platform consolidation.
- **Special operational needs:** emergencies or essential processes require temporary execution differing from standard rules.
- **Compatibility:** applying a control immediately would break specialized equipment, applications, or processes.
- **Planned resource gaps:** the organization needs time to allocate budget or capacity while keeping temporary mitigations active.

Do not use exceptions merely because a unit prefers not to execute a control, failed to plan ahead, wants to avoid costs, or seeks to legitimize prolonged non-compliance. Before requesting an exception, the unit must evaluate alternatives and prove why compliance is not yet possible.

## 4. Principles of Exception Approval

An effective exception program adheres to the following principles:

- **Justified:** requests must state rationale, deviated requirement, scope, and supporting evidence.
- **Scope-bounded:** applies only to specified assets, systems, users, processes, or vendors.
- **Time-bound:** every exception requires a start date, expiry date, and review milestones.
- **Risk-assessed prior to decision:** evaluate likelihood, impact, residual risk, and appetite.
- **Prioritize alternatives:** verify whether a lower-risk compliance path exists.
- **Compensating controls:** where appropriate, deploy measures reducing likelihood or impact during the exception.
- **Proper authority:** approvers must hold authority matching the risk severity and requirement type.
- **Segregation of duties:** requesters must not self-approve their own exceptions without proper independent review.
- **Traceable:** retain decisions, conditions, evidence, approvers, and change history.
- **Monitored:** check conditions, KRIs, incidents, context changes, and remediation progress.
- **Clear termination:** close, renew, or revoke per workflow; never allow exceptions to extend automatically.

Exception approval is a conditional governance decision, not a rubber-stamp signature. Approvers must understand the risk being accepted, limits of compensating controls, and consequences if conditions are not maintained.

## 5. Information Required in an Exception Request

An exception request must contain sufficient detail for reviewers to assess and authorities to decide. A form or record in a GRC system can be used.

| Field | Information to Provide | Example |
|---|---|---|
| Exception ID | Unique identifier | EXC-2026-014 |
| Requester | Submitter and business unit | CRM Application Manager |
| Requirement reference | Policy, standard, or control needing exception | Standard IAM-STD-04, MFA requirement |
| Reason/business justification | Rationale and business need | Legacy app lacks MFA protocol support; replacement planned |
| Scope | Systems, assets, data, users, locations, or vendors | Two legacy CRM servers in production |
| Deviation | Exact description of unmet requirement | Cannot enforce MFA directly on service accounts |
| Start/end date | Effective start date and expiry date | 10/12/2026 to 08/02/2027 |
| Alternatives considered | Evaluated options and why unselected | Immediate upgrade infeasible due to vendor dependency |
| Risk scenario | Cause, event, and potential impact | Service account compromise leading to unauthorized access |
| Risk assessment | Likelihood, impact, inherent and residual risk | High residual risk prior to compensating controls |
| Compensating controls | Mitigations during the exception period | IP restriction, secret vault management, session monitoring |
| Remediation plan | Plan to bring system back to compliance | Upgrade app, test, and deploy MFA |
| Owner and resources | Accountable owners, staffing, and budget | CRM owner, IAM team, and vendor |
| Monitoring | Indicators, check cadence, and escalation triggers | Daily log review, alerts on logins outside IP range |
| Approval | Reviewers and approvers per authority matrix | Risk owner and delegated management |
| Evidence | Documents, test results, and record links | Architecture diagram, IAM report, upgrade plan |

Requests lacking critical details should be returned for completion or moved to a clarification-needed state. Never approve based on a generic description without knowing assets, scope, duration, and impact.

## 6. Pre-Approval Risk Assessment

Before considering an exception, assess scenarios arising from the deviation using the organization's approved risk methodology.

### Define the Scenario

Structure as:

**Because [cause/condition], [event] could occur to [asset/service], leading to [impact].**

Example: "Because the legacy system does not support MFA and admin accounts are accessible remotely, accounts could be compromised, leading to unauthorized access to customer data and service disruption."

### Consider Impact Dimensions

- Confidentiality, integrity, and availability of information.
- Affected services, processes, and customers.
- Financial, contractual, legal, and compliance impacts.
- Reputation, trust, and strategic objectives.
- Potential propagation to other systems or third parties.
- Difficulty of detection, response, and recovery.

### Determine Inherent and Residual Risk

Inherent risk reflects risk before considering control effectiveness. Residual risk reflects what remains after considering existing controls and planned or deployed compensating controls. Distinguish between:

- **Current residual risk:** risk level based on controls genuinely operating at assessment time.
- **Projected residual risk during exception:** risk level once compensating controls are deployed and verified.
- **Target residual risk post-remediation:** target level when the original requirement is met or the system is replaced.

Do not treat undeployed compensating controls as existing controls. If a plan states a control will be turned on next week, current actual residual risk must still reflect conditions before that control operates.

### Compare Against Appetite and Limits

If projected residual risk exceeds appetite or acceptance thresholds, escalate per authority. An exception may be rejected even with valid operational rationale if potential impact is too severe, no sufficiently reliable compensating controls exist, or no authorized party can accept that risk level.

## 7. Compensating Controls

**Compensating controls** are alternative or supplementary measures deployed to reduce risk while the original requirement cannot yet be met. Compensating controls must address the scenario's root cause or impact, and include scope, owners, and operating evidence.

Examples when a system lacks MFA support:

- Permit access only via a controlled management network or jump server.
- Restrict allowed source IPs and devices.
- Store and rotate credentials using a secrets vault.
- Reduce privileged account count and enforce least privilege.
- Log sessions, monitor anomalies, and alert on appropriate timelines.
- Conduct more frequent access reviews during the exception period.
- Maintain emergency account locking procedures and on-call responders.

### Compensating Control Evaluation Criteria

| Criterion | Question to Verify |
|---|---|
| Scenario fit | Does the control address the root cause or reduce risk impact? |
| Scope coverage | Are all assets, accounts, users, and environments in the exception covered? |
| Design effectiveness | Is the measure strong enough and independent of the excepted weakness? |
| Operating effectiveness | Is there evidence the measure runs properly and continuously? |
| Monitorability | Are there monitors, alert thresholds, and handling procedures? |
| Recoverability | If an event occurs, can the org contain impact and recover? |
| Sustainability | Can the measure be maintained for the entire exception duration? |
| Dependencies | Does the measure rely on the same system or vendor creating the risk? |

Compensating controls need not be strictly equivalent to the original requirement. Assessors must explain expected risk reduction and remaining limitations. If no feasible compensating controls exist, consider rejecting the exception, narrowing scope, or halting the risky activity.

## 8. Exception Approval Workflow

A standard workflow may include these steps:

### Step 1: Submit Request

The requester creates a request stating the deviated requirement, justification, scope, duration, assets, risk scenario, and remediation plan. Requests must be submitted before starting the deviation, except in separately defined emergency cases.

### Step 2: Check Validity and Scope

GRC coordination or intake checks information and determines whether the requirement falls under internal policy or mandatory obligations. If law, contracts, or sector rules apply, route to Legal/Compliance for review before proceeding.

### Step 3: Assess Risk

The risk owner and relevant specialists analyze scenarios, likelihood, impact, current and projected residual risk, compare against appetite, and review secondary impacts.

### Step 4: Propose Compensating Controls and Remediation Plan

Define alternative measures, owners, implementation deadlines, testing methods, and evidence. The remediation plan must state milestones bringing the system or activity back into compliance.

### Step 5: Independent Review and Authority Determination

Information security, GRC, compliance, legal, or control owners review within their domain. Determine the approval tier based on residual risk, requirement type, and delegation rules.

### Step 6: Make Decision

The authorized approver may approve, conditionally approve, request more information, return for redesign, or reject. Decisions must record scope, conditions, duration, and rationale.

### Step 7: Register and Communicate

Log the exception in the tracking register, linking to the risk register, assets, controls, and action items. Notify stakeholders of conditions, responsibilities, expiry date, and reporting procedures.

### Step 8: Monitor and Review

Owners execute compensating controls, update indicators, report incidents, and track remediation progress. Monitors inspect evidence per agreed cadence or triggers.

### Step 9: Close, Renew, or Revoke

Before expiry, verify whether remediation completed. Close the exception when the original requirement is met or the deviation no longer applies. If renewal is needed, re-assess and re-approve. If conditions are violated or risk exceeds limits, revoke the exception and halt related activities.

```mermaid
flowchart TD
    A[Unit submits exception request] --> B[Check scope and validity]
    B --> C{Mandatory obligation affected?}
    C -- Yes --> D[Legal/Compliance evaluates lawful option]
    D --> E{Lawful option exists?}
    E -- No --> X[Reject or halt activity]
    E -- Yes --> F[Assess scenario and residual risk]
    C -- No --> F
    F --> G[Propose compensating controls and remediation]
    G --> H[Specialist review and determine authority]
    H --> I{Decision}
    I -- Reject --> X
    I -- Clarify --> G
    I -- Approve --> J[Register exception and implement conditions]
    J --> K[Periodic monitoring and review]
    K --> L{Due date or trigger?}
    L -- Not yet --> K
    L -- Yes --> M{Remediated?}
    M -- Yes --> N[Close exception]
    M -- No --> O[Re-assess: renew, revoke, or escalate]
    O --> K
```

## 9. Approval Authority

Authority must reflect risk severity, requirement type, impact scope, and delegation limits. Never let one person approve every exception or allow requesters to decide unilaterally.

A reference matrix:

| Exception Level/Type | Specialist Review | Suggested Approval Tier |
|---|---|---|
| Low risk, small scope, short duration | Control owner and GRC | Delegated unit manager or risk owner per policy |
| Medium risk or multi-system impact | InfoSec, GRC, and asset owner | Unit leadership or appropriate delegated authority |
| High risk, sensitive data, or critical services | CISO, GRC, Legal/Compliance, and business owner | Executive leadership or committee authorized per delegation matrix |
| Above appetite or strategic impact | Specialist functions and risk committee | Highest governance body delegated acceptance authority |
| Involves mandatory legal/contractual obligations | Legal/Compliance review | Do not use internal exception approval to waive obligations; handle via lawful mechanisms |

This is only a reference structure. Organizations must define exact authority in policy and actual delegation matrices. When an approver has a conflict of interest or is the requester, an independent substitute mechanism is required.

## 10. What Must an Approval Decision Record?

A clear decision helps stakeholders know precisely what is permitted and what remains prohibited.

Decisions should contain:

- Exception ID and request version.
- Policy/standard/control permitted to deviate.
- Specific systems, assets, users, data, locations, and scope.
- Approval rationale and alternatives evaluated.
- Accepted residual risk level or acceptance conditions.
- Mandatory compensating controls, owners, and required evidence.
- Start date, expiry date, and review milestones.
- Final remediation plan and deadline to restore compliance.
- Approver, role, decision date, and basis of authority.
- Escalation, revocation, or early termination conditions.

### Decision Types

| Decision | When Used | Items to Record |
|---|---|---|
| Approved | Record complete, risk within accepted limits, and conditions clear | Scope, validity, controls, and owners |
| Approved with conditions | Permissible if conditions complete before or within a set deadline | Prerequisites, deadline, verifier, and consequences if unmet |
| Pending information | Missing data for evaluation | Needed details, provider, and response deadline |
| Returned for redesign | Current approach insufficiently reduces risk | Redesign requirement or alternative approach |
| Rejected | Unacceptable risk, insufficient authority, or no valid option | Rejection reason and compliance requirement |
| Revoked | Approval conditions violated or risk changed significantly | Revocation timestamp, immediate actions, and accountable owner |

Conditional approvals must state which conditions must finish before the exception becomes active. If prerequisites remain incomplete, requesters must not assume the exception is authorized for use.

## 11. Validity Period and Expiration Management

Exceptions require a validity period commensurate with justification and remediation plans. Durations should not be set arbitrarily or extended merely because work is unfinished.

When setting validity, consider:

- Risk level and impact of continued deviation.
- Realistic time to upgrade, replace, or deploy controls.
- Vendor, budget, staffing, and change-window dependencies.
- Ability to sustain compensating controls throughout the period.
- Required review frequency prior to expiry.
- Shorter obligations or commitments.

Systems should issue pre-expiry reminders at organization-defined milestones. Owners must begin re-assessment early enough to remediate or request renewal before expiration.

When an exception expires without a valid renewal decision, approval status ends. The organization must execute pre-defined actions—such as halting access, isolating systems, enforcing mandatory controls, or triggering emergency escalation. Never auto-renew merely because the requester failed to respond.

## 12. Renewing Exceptions

Renewal is a fresh decision based on current conditions, not a routine action to extend an expiry date. Each renewal request must state:

1. Reason the deviation remains un-remediated.
2. Actual progress compared to the prior plan.
3. Current residual risk and changes since prior approval.
4. Operating status and evidence of compensating controls.
5. Incidents, alerts, child exceptions, or newly emerged changes.
6. Updated remediation plan, owners, resources, and completion milestones.
7. Proposed renewal duration and rationale for choosing it.
8. Re-approval per proper authority.

Repeated renewals signal a need to investigate root causes. Replacement plans may be infeasible, resources unallocated, architectures misaligned, or the exception may have become standard practice. In those cases, decide on system changes, workflow updates, decommissioning, or formal risk acceptance at an appropriate tier rather than pro-forma renewals.

## 13. Monitoring During the Exception Period

Once approved, exceptions must be tracked against established conditions. Monitoring confirms compensating controls keep operating and risk stays within limits.

Monitoring items may include:

- Implementation status and scope of compensating controls.
- KRIs or early warning indicators linked to the scenario.
- Logs, alerts, incidents, and near misses.
- In-scope accounts, users, devices, or vendors.
- Remediation progress and project milestones.
- Changes in architecture, data, config, or exposure level.
- Next review date and approval standing.

### Escalation or Revocation Conditions

Exceptions require immediate re-evaluation when:

- An incident or indicator shows the scenario is occurring.
- Compensating controls stop working or fail criteria.
- Usage exceeds approved assets or users.
- Risk rises above appetite or allowed limits.
- Legal, contractual, or internal requirements change.
- An owner leaves their role or can no longer sustain conditions.
- The exception expires or remediation suffers severe delays.

If safe conditions are no longer maintained, accountable parties must trigger pre-defined measures, including revoking privileges, isolating assets, or halting operations when necessary.

## 14. Risk Exception Register

Organizations should maintain a centralized exception register, possibly within a GRC platform or linked to the risk register. The register shows which exceptions are active, who is accountable, when they expire, and how many repeat cases exist.

| Field | Meaning |
|---|---|
| Exception ID | Unique identifier |
| Requirement reference | Deviated requirement |
| Scope | Assets, systems, data, units, and users |
| Requester / owner | Requester and accountable maintenance owner |
| Risk ID | Link to risk record |
| Inherent/residual risk | Risk levels and assessment basis |
| Compensating controls | Compensating controls and status |
| Decision / approver | Decision and approver |
| Start / expiry date | Effective start and expiration date |
| Review date | Next review date |
| Remediation action | Action to restore compliance |
| Status | Draft, Pending, Approved, Expiring, Expired, Revoked, Closed |
| Evidence | Links to records and evidence |
| Renewal history | Renewal history and reasons |

The register requires rules for updates and reconciliation against the risk register, action tracker, asset inventory, and control management systems. Avoid creating scattered exception records in emails without an official tracking repository.

## 15. Example: MFA Exception for a Legacy Application

An organization operates a legacy CRM application serving a customer segment. The application does not support MFA for admin accounts. The vendor confirms roughly two months are needed for an upgrade. The business unit wants to continue operating during transition.

### Exception Request

The unit submits a request allowing two admin accounts to bypass MFA for up to 60 days. Scope includes only the production CRM servers listed in the record. The unit supplies an upgrade plan, testing schedule, and accountable owner.

### Assessment and Conditions

| Item | Illustrative Assessment |
|---|---|
| Deviated requirement | Mandatory MFA for admin accounts |
| Justification | App lacks MFA support; vendor is developing upgrade |
| Scenario | Admin account compromise leads to unauthorized access and tampering with customer data |
| Inherent risk | High under assumed internal matrix |
| Current residual risk | High prior to compensating controls |
| Compensating controls | Access solely via jump host, IP restriction, secrets stored in vault, session logging, and weekly access reviews |
| Conditions | No new accounts created; every admin session requires a ticket and monitoring; anomalous alerts handled per SLA |
| Duration | 60 days, no automatic renewal |
| Remediation plan | Upgrade application, test MFA, deploy, and verify all in-scope accounts |

### Decision and Monitoring

Information security inspects the compensating control design; GRC verifies risk level and authority; Legal/Compliance confirms no mandatory obligations are waived. The authorized approver grants conditional approval, requiring jump host and vault deployment before the exception takes effect.

During the exception, the owner submits weekly reports on accounts, sessions, alerts, and upgrade progress. If logins outside the IP range occur or monitoring controls stop working, the exception is escalated and may be revoked.

Before expiry, the organization tests MFA on the upgraded version. If all in-scope accounts meet the requirement and evidence is verified, the exception is closed. If incomplete, the requester must submit a renewal request with fresh assessment; renewal is never implicitly granted.

## 16. Emergency Cases

Some emergencies may not allow completing the normal workflow before acting—for example, restoring an essential service or handling an active incident. Organizations may design a separate emergency exception process, but must pre-define:

- Which situations qualify as emergencies and who has authority to activate them.
- Scope of temporary actions permitted.
- Minimum controls that may never be bypassed.
- Who must be notified immediately and escalation channels.
- Emergency approval validity period and post-action review timing.
- Evidence capture and post-event risk assessment requirements.
- Conditions for halting or restoring normal state.

After resolving the situation, finalize documentation and review the decision within policy deadlines. Never use the "emergency" label to legitimize prolonged exceptions or bypass standard approval.

## 17. Closing or Revoking Exceptions

An exception may conclude in one of the following ways:

- **Closed upon remediation:** original requirement met with verification evidence.
- **Closed as no longer applicable:** asset or activity retired, safely removed, or shifted to another scope.
- **Revoked:** approval conditions violated, risk increased, or events render continuation inappropriate.
- **Expired:** validity ended without approved renewal; status transitions per workflow and pre-defined actions execute.
- **Superseded:** old exception replaced by a new decision with clear scope and cross-reference ID.

Upon closure, retain closure date, reason, verifier, remediation evidence, and status of the linked risk record. If risk persists after the exception ends, the risk register must continue tracking it under the appropriate status.

## 18. Exception Program Monitoring Metrics

Metrics help GRC and leadership assess exception management quality. Define calculation methods, data sources, frequencies, and owners.

| Metric | Calculation / Perspective | Meaning |
|---|---|---|
| Active exceptions | Count of approved exceptions not closed/expired | Scale of deviations currently permitted |
| Expiring soon | Exceptions expiring within an upcoming window | Supports proactive remediation or renewal review |
| Overdue exceptions | Exceptions expired without closure or new decision | Detects deviations no longer authorized |
| Renewal rate | Renewed exceptions divided by exceptions reaching due date | May indicate unrealistic remediation plans |
| Average renewal count | Renewals per exception or group | Identifies exceptions turning into permanent state |
| Exceptions by risk level | Grouped by residual risk and appetite | Focuses monitoring on critical cases |
| Compensating control pass rate | Passed control checks divided by total checks | Evaluates maintenance of approval conditions |
| Request turnaround time | Time from submission to decision | Evaluates workflow efficiency and bottlenecks |
| Exceptions by requirement/unit | Grouped by policy, system, and unit | Reveals systemic issues |
| Incidents during exception | Incidents/near misses tied to active exceptions | Evaluates trends and control suitability |

Do not set a simplistic target of reducing exception counts by rejecting every request or failing to record deviations. The goal is ensuring exceptions are controlled, transparent, time-bound, and properly remediated.

## 19. Evidence and Records to Retain

A complete exception record should enable reviewers to reconstruct the request, assessment, decision, and post-approval standing.

Evidence may include:

- Submitted exception request and scope details.
- Deviated policy, standard, or control.
- Business/technical rationale and alternatives evaluated.
- Inherent and residual risk assessment records.
- Review comments from InfoSec, GRC, Legal/Compliance, and relevant owners.
- Approval decision, conditions, approver, and expiry date.
- Compensating control deployment and testing evidence.
- KRIs, monitoring reports, incidents, and escalations.
- Remediation plan, action items, progress milestones, and closure evidence.
- Records of renewal, revocation, or termination.
- Change history, editor, and rationale.

Records may contain vulnerability details, architecture, customer data, or vendor information. Classify appropriately, restrict access, protect integrity, and retain per legal, contractual, and organizational retention policies.

## 20. Roles and Responsibilities

| Role | Typical Responsibility |
|---|---|
| Requester | Describes need, scope, justification, and supplies accurate info |
| Business/asset owner | Confirms business impact, assets, scope, and need to continue operations |
| Risk owner | Assesses scenarios, residual risk, proposes treatment, and holds monitoring accountability |
| Control owner | Explains requirement, designs controls, and evaluates compensating controls |
| Information Security | Reviews threats, vulnerabilities, technical measures, and security evidence |
| GRC/Risk function | Coordinates workflow, methodology, exception register, authority, and expiry tracking |
| Legal/Compliance | Identifies mandatory obligations, contracts, and internal exception limits |
| Procurement/Vendor management | Coordinates when exceptions involve vendors and service terms |
| Approver/risk authority | Decides within authority, reviews conditions, and accepts risk within delegated limits |
| Exception owner | Maintains compensating controls, remediation progress, and in-period reporting |
| Internal Audit | Independently evaluates suitability and effectiveness of the exception program |

In small organizations, one person may hold multiple roles, yet avoid allowing someone to request, assess, and approve a significant-risk exception without appropriate independent review.

## 21. Common Pitfalls

- **Approvals without expiry dates:** exceptions become permanent and hard to control.
- **Vague scope:** unclear which systems, accounts, or data are permitted to deviate.
- **Skipping residual risk assessment:** decisions rest solely on operational reasons without understanding consequences.
- **Treating planned controls as existing:** approving before compensating controls are deployed or verified.
- **Lacking accountable owners:** nobody tracks conditions, expiry dates, or remediation plans.
- **Requester self-approval:** lacks independent review and creates conflicts of interest.
- **Using exceptions to waive mandatory obligations:** creates severe legal and compliance risk.
- **Automatic renewals:** bypasses re-assessing current context and risk.
- **Failing to monitor compensating controls:** controls lose effectiveness while the exception stays deemed valid.
- **Unlinked risk register:** impact on risk posture and appetite goes unseen.
- **Failing to close or revoke:** exceptions expire while assets keep operating unchanged.
- **Storing only in email:** lacks an official tracking register and traceable decision history.

## 22. Alignment with Frameworks and Standards

Frameworks and standards provide guidance on managing risk, controls, accountability, and evidence. How an organization approves exceptions specifically must be designed in internal policy and delegation matrices.

- **ISO/IEC 27001** requires organizations to assess and treat information security risks per defined criteria while retaining documented information on results. Exceptions must be evaluated in connection with risk treatment processes and applicable controls.
- **ISO/IEC 27005** provides guidance on information security risk management, supporting assessment, treatment, acceptance, and monitoring. Exception records must link to corresponding risk assessments and decisions.
- **NIST Cybersecurity Framework 2.0** supports cybersecurity risk governance and management, including policies, roles, responsibilities, and outcome monitoring. Exception programs can manage deviations and track treatment actions.
- **NIST SP 800-30** guides risk assessment based on threats, vulnerabilities, likelihood, and impact; these factors are useful when evaluating exception requests.
- **COBIT** helps establish accountability, decision-making, and oversight in IT governance, helping organizations define exception authority and tracking mechanisms.

Reference frameworks do not replace delegation matrices, statutory regulations, or applicable contract clauses. Organizations must clearly define which requirements qualify for internal exceptions, who holds authority, and what evidence must be preserved.

## Conclusion

Approving risk exceptions allows organizations to responsibly manage situations where security requirements cannot yet be met immediately. A sound decision must clearly identify the deviated requirement, justification, scope, risk scenario, residual risk, compensating controls, accountable owners, authority, and expiration date.

The process must cover pre-approval assessment, mandatory obligation checks, conditional decisions, centralized registration, monitoring, renewal, and termination. Exceptions must never extend automatically or serve to conceal non-compliance. When governed with clear evidence and accountability, an exception program helps organizations balance operational needs with information protection while maintaining accountability to leadership and auditors.
