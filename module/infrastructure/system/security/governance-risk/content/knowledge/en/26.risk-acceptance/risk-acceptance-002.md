# Acceptance authority

## Lesson objectives

After this lesson, learners can:

- Explain risk acceptance authority and the role of this decision in information security risk governance.
- Distinguish between risk owner, risk assessor, control owner, and the party with acceptance authority.
- Determine the appropriate approval level based on risk level, impact scope, risk appetite, and organizational obligations.
- Design principles for delegation of authority, empowerment, and escalation so decisions are made at the proper authority level.
- Prepare risk acceptance records with rationale, conditions, duration, and monitoring responsibilities.
- Recognize when an acceptance decision needs to be reviewed, renewed, or revoked.

## 1. What is risk acceptance authority?

**Risk acceptance authority is the power granted by an organization to an individual or governance level to decide to retain a level of residual risk within defined limits.** The authorized party must understand the affected objectives, risk level, related obligations, and consequences of the decision. They must also be accountable for the decision within their delegated authority.

In information security risk governance, an organization cannot eliminate every risk. After evaluating treatment options, the organization sometimes decides to retain residual risk because mitigation costs are excessive, measures are not yet feasible, operational benefits must be maintained, or the risk level lies within approved limits. That decision must be made by the appropriate authority level.

Acceptance authority answers the questions:

- Who has the right to accept this type of risk?
- Up to what level and within what scope may that person accept?
- Does the risk exceed approved appetite or limits?
- Are there legal, contractual, or mandatory requirements constraining the decision?
- Who needs to be consulted, who must be informed, and who has the right to require escalation?
- How long is the decision valid and what conditions trigger review?

Risk acceptance is an intentional governance decision. Failing to respond, ignoring alerts, delaying treatment, or letting an exception persist does not automatically constitute a valid acceptance decision.

## 2. Risk acceptance differs from risk ownership and risk assessment

Multiple roles participate in risk governance, but not every role has the authority to accept risk. Responsibilities must be separated to avoid situations where information providers self-approve risk or no one is accountable for the decision.

| Role | Primary responsibility | Example |
|---|---|---|
| Risk owner | Accountable for managing risk in assigned activities; proposes treatment or acceptance and monitors risk. | Payment service owner accountable for service disruption risk. |
| Risk assessor | Gathers information, analyzes likelihood, impact, and controls, and makes recommendations. | Information security team works with operations to assess account takeover scenario. |
| Control owner | Designs, deploys, operates, and provides evidence of control effectiveness. | Infrastructure team operates MFA and patch management. |
| Party/level with acceptance authority | Reviews residual risk and decides within assigned limits. | Business unit director or executive management accepts risk within approval thresholds. |
| Risk governance / information security function | Guides methodology, challenges assumptions, checks process compliance, and consolidates reporting. | Risk governance team reviews records prior to submitting to the approval level. |
| Legal / compliance and subject-matter experts | Advises on obligations, legal/contractual limits, and specialized impacts. | Legal department determines notification requirements when personal data is affected. |

The risk owner usually proposes the decision and is accountable for monitoring. The party with acceptance authority may be the risk owner themselves if delegation rules allow and the risk level is within limits. For major, cross-unit, or out-of-limits risks, the decision must be escalated to a higher level.

Assessors provide analysis and recommendations; they do not inherently hold risk acceptance authority. Control owners confirm control status and provide evidence; implementing a measure does not automatically grant them authority to accept the remaining risk.

## 3. Principles for establishing authority

A sound authority model balances decision rights with the impact level of the risk. The following principles may be applied.

### Authority commensurate with impact level

The broader the impact scope, the more severe the consequences, or the more critical the affected objectives, the higher the responsibility and broader the perspective required of the decision-maker. A small team manager should not independently accept a risk that could impact the entire enterprise if their authority covers only that team.

### Aligned with risk appetite and tolerance

The organization must define which types and levels of risk may be accepted at each level. If a risk exceeds approved appetite or tolerance, the proposer must escalate per process. A manager cannot unilaterally expand acceptance limits merely by signing a record.

### Respect mandatory obligations

Internal acceptance authority does not grant the right to waive legal, regulatory, contractual, or mandatory obligations. If a scenario could lead to violating a non-waivable obligation, the organization must address that obligation through the appropriate process; an internal risk acceptance decision does not replace compliance.

### Sufficient information and evidence

Decision-makers must receive scenario descriptions, residual risk levels, existing controls, alternative options, costs, assumptions, limits, and recommendations. Records missing material information must be supplemented before a decision is made, except in emergencies handled under pre-defined temporary mechanisms.

### Time-bound with review conditions

Risk acceptance should specify an effective date, expiration date, or review date, along with conditions requiring early reassessment. Open-ended acceptance easily allows old exceptions to persist even when systems, threat levels, or operations have changed.

### Traceable and accountable

Decisions must be recorded in writing or in a risk management system, linked to the approver, owner, rationale, conditions, and change history. Traceability enables audit, management, and stakeholders to understand who decided what and under what circumstances.

## 4. Building an authority matrix

An authority matrix describes which level is empowered to review and accept risks by severity, impact type, or scope. The matrix must fit the organization’s structure, financial delegation, risk governance, and obligations.

Illustrative example:

| Residual risk level | Reference review/acceptance level | Conditions |
|---|---|---|
| Low | Team lead or authorized process manager | Within operating scope and assigned limits; no escalation conditions triggered. |
| Medium | Department head or service owner | Has analysis and monitoring plan; consult information security when critical systems or data are involved. |
| High | Business unit director or delegated functional executive | Has input from risk governance, information security, and legal/compliance as needed; must state rationale and duration. |
| Critical | Executive management, risk committee, or governance body designated by charter | Reviewed at enterprise level; may require immediate measures, operational restrictions, or higher escalation. |

Levels in the table are examples only. Organizations must specify actual job titles, permitted limits, delegation conditions, and handling when an authorized person is absent. Do not copy the table verbatim without aligning with organizational structure and risk appetite.

Beyond aggregate scores, the matrix must consider factors that elevate the approval level:

- Sensitive data, personal data, or specially protected data.
- Critical services, activities with continuity requirements, or potential impact to human safety.
- Risks involving multiple business units, customers, partners, or vendors.
- Potential violation of legal obligations, industry regulations, or contracts.
- Cumulative risk from multiple small exceptions that could create significant combined impact.
- Risks exceeding approved appetite, tolerance thresholds, or escalation conditions.

If a mandatory condition requires reporting or approval at a senior level, that condition takes precedence even if the aggregate risk score is low.

## 5. Delegation and limits of delegation

Delegation enables timely decisions close to operations. However, delegation must be clearly defined and must not erode accountability.

A delegation charter or rule should specify:

- The delegate person or title and the delegator.
- Scope of systems, processes, units, or risk types covered.
- Maximum risk level and conditions excluded from independent acceptance.
- Duration of delegation and termination conditions.
- Consultation, reporting, record-keeping, and escalation obligations.
- Backup delegate when the primary delegate is absent.

Delegation should not be interpreted as an unlimited right to further sub-delegate. If a delegate lacks authority over the affected objective or lacks sufficient information, they must escalate the record to the appropriate level. The delegator remains accountable for overseeing execution under organizational governance mechanisms.

Common limits that typically need to be defined:

- No delegation for accepting risks exceeding assigned thresholds.
- No independent acceptance of risks that may violate mandatory obligations or exceed legal authority.
- No acceptance on behalf of another unit without a cross-unit approval mechanism.
- No use of delegation to legitimize pre-existing exceptions without documentation and assessment.
- No self-approval when a material conflict of interest exists without disclosure and independent review.

## 6. Segregation of duties and managing conflicts of interest

Risk acceptance decisions can create tension between operational objectives and control requirements. Segregation of roles helps ensure decision-makers receive an independent perspective and do not self-validate every aspect of the decision.

For example, a project team wants to launch an application on schedule and proposes accepting risk because some controls are incomplete. The information security team evaluates exposure; the control owner confirms technical status; legal reviews obligations; the service owner proposes options; authorized management decides.

Not every decision requires a large committee. For low risks, the process can be leaner. However, key functions must still be defined: proposer, independent assessor or challenger, decision-maker, and monitor.

When one individual is both the risk owner and the party with acceptance authority, the organization must define permitted conditions, risk level limits, and review mechanisms. For high risks or conflicts of interest, an independent approval level or appropriate oversight mechanism is required.

## 7. Risk acceptance request workflow

The workflow may be implemented through the following steps:

```mermaid
flowchart TD
    A[Risk owner prepares proposal] --> B[Complete description and residual risk assessment]
    B --> C[Review controls, alternatives, and obligations]
    C --> D[Check authority matrix and escalation conditions]
    D --> E{Proper authority and sufficient info?}
    E -->|No| F[Supplement record or escalate]
    F --> D
    E -->|Yes| G[Authorized party reviews]
    G --> H{Decision}
    H -->|Conditional acceptance| I[Record conditions, duration, and monitor]
    H -->|Reject| J[Create or adjust treatment plan]
    H -->|Request more info| B
    I --> K[Monitor and review periodically/by event]
    J --> K
```

### Step 1: Risk owner prepares proposal

The proposal must clearly state the scenario, assets, affected objectives, causes, likelihood, impact, and residual risk level. The proposer explains why retaining the risk is requested, operational benefits, treatment costs or difficulties, and options considered.

### Step 2: Verify controls and alternatives

Review operating controls, effectiveness evidence, exceptions, and missing actions. Consider options such as mitigation, activity avoidance, transferring part of the risk, or changing processes. Purchasing insurance or outsourcing a service to a vendor does not automatically eliminate the organization’s responsibility and risk.

### Step 3: Check obligations and escalation conditions

Determine whether the risk involves sensitive data, critical services, legal obligations, contracts, or risk appetite. Consult legal, compliance, information security, privacy, or specialized teams according to the nature of the scenario.

### Step 4: Identify the proper approval level

Cross-check the risk level and special conditions against the authority matrix. If exceeding the proposer’s limits or having cross-unit impact, escalate the record to the authorized decision level. Do not downgrade a rating to fit available authority.

### Step 5: Authorized party reviews and decides

Decision-makers must examine the risk level, assessment confidence, options, costs, obligations, impact on objectives, and capacity to accept. They may accept, conditionally accept, reject, or request additional information.

### Step 6: Record and communicate the decision

Save the decision with the approver, effective date, duration, conditions, accountable owners, and evidence. Notify the risk owner, control owners, and relevant parties to implement monitoring.

### Step 7: Monitor and reassess

Monitor conditions, warning indicators, expiration dates, and changes in context. When a trigger occurs or the decision expires, reassess the risk and request new approval if needed.

## 8. Types of acceptance decisions

Organizations can distinguish decision types to manage duration and conditions clearly.

| Decision type | Meaning | Example |
|---|---|---|
| Acceptance within limits | Retaining residual risk because its level is within thresholds and proper authority | Accepting low risk of an internal system with periodic monitoring. |
| Conditional acceptance | Temporary acceptance or accompanied by mandatory actions, tracking metrics, and duration | Allowing operation while completing MFA for remaining accounts within 30 days. |
| Emergency / temporary acceptance | Short-term decision to sustain operations during an emergency under defined mechanisms | Maintaining an essential service during a vendor incident with compensating measures and post-event review. |
| Rejection of acceptance | Not accepting the proposed risk level; requiring treatment, restriction, or shutdown per authority | Prohibiting launch of a system containing sensitive data while mandatory controls are missing. |

Conditional acceptance must specify verifiable conditions. Phrases like “will improve soon” are not specific enough. State the action, owner, deadline, completion evidence, and consequences if not met.

Emergency decisions require short duration, limited scope, and pre-designated approvers. Once the situation stabilizes, the record must be reviewed under the normal process. Never let an emergency exception become a permanent state.

## 9. What must a risk acceptance record contain?

The record serves as evidence that the decision was informed and made with proper authority. A reference template includes:

| Information field | Required content |
|---|---|
| Risk ID | Unique ID linked to the risk register. |
| Scenario description | Source, event, asset, vulnerability, and potential consequences. |
| Scope and objectives | Affected services, systems, units, data, and objectives. |
| Current assessment | Likelihood, impact, risk level, and confidence level. |
| Existing controls | Controls, effectiveness, exceptions, and evidence. |
| Options considered | Mitigation, avoidance, transfer, or acceptance; rationale for selection. |
| Proposal rationale | Benefits, costs, technical constraints, or operational reasons. |
| Obligations and conditions | Related legal requirements, contracts, appetite, and escalation conditions. |
| Risk owner | Person accountable for monitoring and fulfilling conditions. |
| Approver | Name/title, authority basis, and decision date. |
| Decision scope | Risk level, systems, units, and time period accepted. |
| Conditions and duration | Mandatory actions, tracking metrics, expiration date, or review date. |
| Communication and storage | Parties notified, record repository, and version history. |

Records must be sufficient for a future reviewer to reconstruct the context and rationale of the decision. If the decision relies on assumptions, state those assumptions and how they are verified. If significant dissenting opinions exist, record those opinions and how the authorized party addressed them.

## 10. Example: accepting risk for administrative accounts pending MFA completion

An enterprise is preparing to upgrade its HR portal to a new version. Most administrative accounts have MFA enabled, but two legacy service accounts cannot be integrated immediately. These accounts have access to HR data and are used in several automated jobs. The project team proposes operating for 45 days to complete replacing the accounts.

### Assessment and options

The scenario is that credentials of the service accounts could be compromised or misused, leading to unauthorized HR data access. The assessment team determines residual risk is high under hypothetical internal criteria. Options considered include immediate account replacement, restricting permissions and access origins, adding monitoring, pausing jobs, or conditional short-term acceptance.

The team confirms the accounts can be restricted solely to the job server, passwords are stored in a controlled secrets vault, permissions can be narrowed, and logs are forwarded to central monitoring. These measures must be verified via actual configurations and logs. If a mandatory obligation requires MFA for these accounts, an internal decision cannot override that obligation; the organization must find a compliant option.

### Determining authority

Because the risk level is high and HR data is sensitive, the project manager may not self-approve if the matrix only permits them to propose. The service owner prepares the record; the information security team reviews controls; legal/compliance reviews obligations; the unit director or charter-delegated level reviews the decision. If the risk exceeds this level’s limits or has cross-unit impact, the record must be escalated higher.

### Illustrative conditional decision

The authorized party may accept for 45 days under the following conditions:

1. Narrow permissions of both accounts to exact required tasks within two business days.
2. Allow access only from managed job servers; block interactive logins if supported by the system.
3. Place account activity under monitoring and assign an on-call responder for alerts.
4. Complete replacement or integrate an appropriate authentication mechanism before the expiration date.
5. Report immediately if out-of-scope logins, permission changes, or signs of credential compromise occur.

The decision must record expiration date, owner, approver, evidence for each condition, and action if the deadline is missed. If not completed before expiration, the risk must be re-submitted to decide on renewal, modified measures, or halting related jobs. Continuing operations past expiration is not automatically considered a renewal of acceptance.

## 11. Monitoring, review, and revocation of decisions

Risk acceptance does not end governance responsibility. The risk owner must monitor risk levels, conditions, and contextual changes throughout the decision’s validity period.

### Items to monitor

- Progress on conditions and compensating actions.
- Key Risk Indicators (KRIs), alerts, and events indicating increased risk.
- Control status, exceptions, and effectiveness evidence.
- Changes in assets, data, vendors, users, and architecture.
- Approval expiration, review dates, and renewal status.
- Aggregate risk level when multiple accepted risks coexist.

### Reassessment triggers

Decisions must be reviewed early when:

- An incident or near miss related to the scenario occurs.
- New vulnerabilities, attack methods, or intelligence alter likelihood.
- Compensating controls fail, are disabled, or no longer cover the scope.
- Potential impact increases due to changes in data, user count, or service criticality.
- Legal obligations, contracts, risk appetite, or tolerance change.
- Risk owner, approver, or vendor changes.
- Acceptance conditions or deadlines are missed.

When the basis of a decision is no longer valid, the owner must request reassessment. The authorized level may continue acceptance, impose new conditions, require treatment, or revoke the decision. Revocation must be communicated to stakeholders and linked to a specific action plan.

## 12. Cumulative risk and cross-unit decisions

An individual risk may fall within a single unit’s limits, yet multiple similar risks can create major exposure at the enterprise level. For instance, individual departments may each accept using the same single vendor for separate applications. If multiple critical services depend on that vendor, a shared incident could cause widespread disruption.

Therefore, the process needs mechanisms to aggregate accepted risks, identify common dependencies, and assess correlated impacts. Cross-unit risks or those affecting enterprise-wide objectives must be escalated to a level with an organization-wide view.

Regarding vendors, a business unit may own risks arising from using a service, yet must coordinate with third-party management, information security, legal, and contract owners. A vendor’s contractual commitment of liability does not automatically remove risk governance accountability from the using organization.

## 13. Common mistakes in determining authority

- **Proposer self-approving beyond limits:** the decision lacks governance validity if the signatory lacks delegated authority. Check the matrix and delegation records.
- **Selecting authority by title rather than scope:** a senior title does not automatically confer authority over all risk types; verify charter and assigned scope.
- **Failing to distinguish owner and approver:** the person monitoring a risk may lack authority to accept that risk level.
- **Downgrading risk level to avoid escalation:** distorts assessment and breaks control mechanisms. Maintain criteria integrity and escalate when exceeding thresholds.
- **Open-ended acceptance:** allows exceptions to persist without review. Set expiration dates or review cycles.
- **Recording only a signature:** a signature lacking rationale, scope, conditions, and monitoring owner fails to create an auditable record.
- **Treating silence as approval:** non-response is not a decision unless charter explicitly establishes a valid mechanism; default should require explicit approval.
- **Ignoring mandatory obligations:** internal decisions cannot waive legal or contractual duties.
- **Failing to aggregate risks:** multiple small decisions can create concentration risk or shared dependencies at the enterprise level.
- **Not monitoring conditions:** conditional acceptance loses meaning without someone checking progress and handling overdue items.

## 14. Applied exercise

An e-commerce company prepares to scale its payment system for peak season. An external vendor-operated fraud monitoring service has not completed integration with the centralized logging system. The business team wants to proceed with launch because delay would affect revenue targets. Information security assesses that lacking centralized monitoring could slow detection of anomalous transactions and increase incident response time. Transaction data and customer information could be impacted.

**Requirements:**

1. Write a scenario description and determine residual risk level under hypothetical criteria.
2. Identify the risk owner, assessor, control owner, and authorized decision level.
3. Propose conditions to verify prior to risk acceptance.
4. Build an illustrative authority matrix and identify escalation conditions.
5. Compare at least two options: delaying launch to complete integration versus conditional launch with compensating controls.
6. Draft key fields of a time-bound acceptance decision, including approver, owner, conditions, monitoring metrics, and expiration date.
7. List events that require the decision to be reviewed or revoked.

**Analysis hints:**

- The service or business owner may propose since they are accountable for operational objectives; information security provides analysis and challenges assumptions.
- Approval level must be determined from the internal matrix based on risk level, data, and impact scope. The business team does not automatically hold acceptance authority merely due to revenue pressure.
- Compensating controls may include direct monitoring on the vendor’s platform, alerts routed to on-call contacts, transaction limits, or manual review workflows. Feasibility and evidence must be verified.
- Records must clarify obligations to customers, vendors, and applicable regulations; internal decisions do not waive mandatory obligations.
- Conditional acceptance requires duration, integration owner, alert metrics, reporting schedule, and action if integration fails to complete.

## Key takeaways

- Acceptance authority is the right to decide to retain residual risk within organizationally delegated scope.
- Risk owner, risk assessor, control owner, and approver hold distinct responsibilities.
- Approval level must be commensurate with risk level, impact scope, appetite, and organizational obligations.
- Authority matrices and delegations must clearly specify limits, escalation conditions, duration, and accountability.
- Acceptance requires rationale, approver, scope, conditions, duration, and a monitoring owner.
- Internal acceptance does not waive legal, regulatory, or contractual obligations.
- Accepted risks must be monitored; decisions must be reviewed, renewed, or revoked when conditions change.

Clear authority ensures an organization brings risk acceptance decisions to the right person, at the right level, and with adequate evidence. This forms the foundation for maintaining accountability, protecting business objectives, and governing residual risk within the information security risk governance program.
