# Request and Approval Process

In the **Governance Process** chapter, the *request and approval* process defines how a request is initiated, checked, assessed, approved or rejected, implemented, and evidenced. The process ensures that decisions are made by the right people, based on complete information, and within the authority limits defined by the organization.

In the **SECURITY_GOVERNANCE_RISK** module, this process supports information security risk governance from asset identification, risk appetite definition, and impact assessment to response selection and residual risk tracking. Requests such as risk acceptance, policy exceptions, control changes, treatment plan approvals, or resource allocation require an owner, rationale, approver, and evidence to support both decision-making and audits.

## 1. What are request and approval?

A **request** is a formal submission asking the organization to review or authorize an action, change, or decision. An **approval** is a decision of consent by an authorized role after reviewing the relevant information, risks, impacts, and conditions.

A request and approval process typically answers the following questions:

- Who is authorized to submit a request, and what information must the request contain?
- Who checks completeness and determines the correct request type?
- Who assesses impact, risk, and compliance obligations?
- Who has the authority to approve, reject, request additional information, or escalate?
- What conditions must be met before implementation?
- How is the request tracked, expired, and closed?
- What evidence must be retained to demonstrate the decision and its execution?

The process can apply to many request types, but not every request requires the same approval level. The depth of review and level of authority must be commensurate with the impact, risk level, scope, and obligations of the organization.

## 2. Common request types in security governance

The organization should define a request catalog so requesters select the right type and the system can route it through the appropriate workflow.

| Request type | Purpose | Required information or output |
|---|---|---|
| Risk acceptance | Propose accepting residual risk within a defined scope and timeframe | Risk profile, impact, alternatives considered, rationale, accountable owner, and review date |
| Policy or standard exception | Request temporary permission not to meet an established requirement | Clause, rationale, scope, compensating controls, expiration date, and remediation plan |
| Control change | Propose implementing, replacing, or adjusting a control | Control objective, design, impact, owner, and test plan |
| Risk treatment plan | Request approval for a plan to mitigate, avoid, transfer, or treat risk | Options, cost, benefit, resources, milestones, and residual risk |
| Security resource allocation | Request budget, staffing, tools, or services to address risk | Business justification, risk level, alternatives, lifecycle cost, and expected outcomes |
| Vendor assessment | Request approval to onboard or continue using a vendor involving data or systems | Service scope, data, due diligence results, contract clauses, and monitoring measures |
| Asset classification or change | Propose confirming ownership, classification level, or protection requirements | Asset description, data, purpose, dependencies, and impact |
| Sensitive access change | Request granting, modifying, or extending access with significant impact | Identity, purpose, permission scope, duration, and owner approval |

The catalog must be clear enough to distinguish routine operational requests from requests that may alter the risk posture. For example, standardized role-based access requests can follow an operational workflow; requests for broad administrative privileges or extensions beyond standard durations must be assessed and approved at the appropriate level.

## 3. Process design principles

A reliable request and approval process should adhere to the following principles:

1. **One request, one identifier:** all related communications, documents, and decisions can be traced back to the same record.
2. **Sufficient information for decision-making:** the request clearly states the purpose, scope, assets, impact, duration, and accountable person.
3. **Proper authority:** the approver is determined based on request type, risk level, thresholds, and delegation of authority documents.
4. **Appropriate segregation:** the requester does not self-approve their own request when independent control is required.
5. **Risk-based evaluation:** high-impact requests must undergo deeper review and proper escalation.
6. **Decisions with explicit conditions:** approvals must specify scope, duration, conditions, and completion criteria where applicable.
7. **No implementation before authorization:** actions requiring approval must wait for a valid decision, except under defined emergency authorities.
8. **Auditable:** every critical step leaves an audit trail showing who acted, when, what was reviewed, and the outcome.
9. **Tracked until closure:** approval does not end accountability; implementation and residual risk must be verified and monitored.
10. **Reviewed when context changes:** requests, exceptions, and time-bound decisions must be revisited when initial assumptions no longer hold.

## 4. Roles and responsibilities

Job titles may vary across organizations. What matters is clearly defining the roles responsible for proposing, assessing, deciding, implementing, and monitoring.

| Role | Responsibility in the process |
|---|---|
| Requester | States the need, purpose, scope, duration, and provides accurate information |
| Line manager or business owner | Confirms the business need, necessity, and operational impact |
| Asset or data owner | Confirms asset value, classification, protection requirements, and usage scope |
| Risk owner | Assesses the risk, proposes treatment options, and is accountable for residual risk within assigned scope |
| Control owner | Assesses impact on controls, confirms operability, and provides evidence |
| Information security / risk management | Advises on methodology, performs technical assessment, checks criteria, and tracks risk |
| Legal / compliance / privacy | Assesses legal, contractual, regulatory, and data protection obligations |
| Approver | Makes decisions within delegated authority and specifies conditions |
| Implementer | Executes the approved decision and provides completion evidence |
| Process or request system administrator | Checks completeness, routes requests, tracks SLAs, and maintains records |
| Internal audit | Independently assesses the design and operation of the process within audit scope |

One person may hold multiple roles in a small organization, but for high-risk requests, separation between requester, reviewer, and approver should be considered. Subject-matter advisors do not automatically hold authority to accept business risk. Technical implementers do not automatically hold authority to approve the change they implement.

## 5. Minimum information for a request

An intake form or system should require fields sufficient to classify, assess, and decide. It should not ask for unnecessary information that makes the process burdensome, but critical fields must not be omitted.

| Field | Required content |
|---|---|
| Request ID | Unique identifier assigned by the system |
| Request type | Risk acceptance, exception, control change, resource allocation, or other type |
| Requester | Name, department, role, and contact information |
| Purpose | Problem to be solved and desired outcome |
| Scope | Related assets, data, systems, processes, units, or vendors |
| Rationale | Risk record, incident, audit finding, business requirement, or applicable obligation |
| Impact | Impact on confidentiality, integrity, availability, customers, operations, finance, and compliance |
| Timeframe | Start date, end date, or decision deadline |
| Options | Alternatives considered and the proposed option |
| Safeguards | Existing controls, compensating measures, and monitoring approach |
| Owner | Person accountable for the risk or post-decision outcome |
| Attachments | Risk assessment, diagrams, reports, contracts, or supporting evidence |

For exception or risk acceptance requests, the submission must include the reason standard requirements cannot be met, exact scope, residual risk, alternatives, duration, and remediation plan. A phrase such as "needed for business" is insufficient as justification for approval.

## 6. End-to-end request and approval process

### Step 1: Request initiation

The requester selects the appropriate request type and provides the minimum required information. The system assigns an ID, records the timestamp, and confirms receipt.

The request should describe the desired outcome rather than merely proposing a pre-selected solution. For example, instead of writing "allow disabling MFA", the requester should describe that the legacy system does not yet support MFA, the affected accounts, operational need, duration, and alternatives considered.

### Step 2: Completeness and validity check

The intake point checks required fields, scope, requester, and attachments. If information is missing, the request is returned for supplementation with clear reasons.

At this step, it must also be determined whether the request belongs to this process or should be routed to another process, such as emergency incident handling or change management.

### Step 3: Classification and routing

The request is classified by risk level, urgency, affected assets, and decision type. The system or coordinator identifies the parties to be consulted and the approval level based on the authority matrix.

Requests affecting sensitive data, critical systems, legal obligations, or risk appetite must be escalated appropriately.

### Step 4: Technical and impact assessment

Owners and specialists review:

- Business objectives and necessity.
- Related assets, data, systems, and dependencies.
- Likelihood and impact of the risk.
- Inherent risk and expected residual risk.
- Alignment with risk appetite and mandatory requirements.
- Feasibility, cost, and operational impact.
- Alternatives and compensating controls.
- Ability to monitor, verify, and revoke the decision.

Assessment results must clearly record facts, assumptions, and uncertainties. When information is insufficient to assess a material risk, the reviewer must request additional details or escalate to an authorized role to decide whether to proceed.

### Step 5: Decision recommendation

The reviewer synthesizes the options and provides a recommendation: approve, approve with conditions, reject, request more information, or escalate. The recommendation must state the rationale and consequences of each option.

### Step 6: Approval according to authority

The approver reviews the record and makes a decision. Possible decisions include:

- **Approved:** consented within a defined scope and timeframe.
- **Approved with conditions:** consented subject to meeting specific conditions.
- **Rejected:** denied, accompanied by rationale and next steps if applicable.
- **More information required:** additional details requested before making a decision.
- **Escalated:** forwarded to a higher authority because it exceeds authority limits or requires governance decision.

Approvals must be recorded in the system or formal record. Unauthenticated chat messages or verbal exchanges should not be treated as formal approval evidence, unless policy explicitly defines an emergency mechanism and post-action documentation procedure.

### Step 7: Decision implementation

Once approved, the implementer executes within the authorized scope. If prerequisite conditions have not been met, execution of the corresponding step must not proceed.

All changes must follow the relevant change management process. The implementer records the timestamp, system, configuration or action taken, and test results.

### Step 8: Verification and monitoring

The control owner or an independent verifier confirms the results against established criteria. For exceptions, compensating controls, expiration dates, and remediation plans must be monitored. For risk acceptances, assumptions, changes, and review dates must be tracked.

### Step 9: Request closure and evidence retention

A request may only be closed when there is a decision, implementation evidence, verification of conditions, and an assigned owner for ongoing tracking. If a request is rejected or cancelled, the record must still retain the rationale and final status.

Overall flow:

~~~mermaid
flowchart TD
    A["Initiate request"] --> B["Check completeness"]
    B -->|Missing information| C["Return for supplementation"]
    C --> A
    B -->|Valid| D["Classify and route"]
    D --> E["Assess risk and impact"]
    E --> F["Recommend decision"]
    F --> G{"Within authority?"}
    G -->|No| H["Escalate approval level"]
    H --> I["Make decision"]
    G -->|Yes| I
    I -->|Rejected| J["Record rationale and close"]
    I -->|More information required| C
    I -->|Approved| K["Implement conditions and actions"]
    K --> L["Verify and monitor"]
    L --> M["Close and retain evidence"]
~~~

## 7. Risk assessment prior to approval

Approval decisions should be based on the risk level and objective of the request. An assessment framework may include:

### 7.1. Asset and scope identification

Record the affected systems, data, services, processes, users, and vendors. Identify the owner and criticality level of each asset.

### 7.2. Impact assessment

Evaluate impacts if the request is approved and if it is rejected or delayed. Impact dimensions may include:

- Confidentiality: could data be viewed or disclosed without authorization?
- Integrity: could data or configurations be altered improperly?
- Availability: could services be disrupted or fail to meet recovery objectives?
- Compliance: are any legal, contractual, or regulatory obligations affected?
- Business: what impacts could revenue, customers, operations, and reputation suffer?

### 7.3. Risk and treatment identification

Record threats, vulnerabilities, likelihood, impact, and existing controls. Consider options to avoid, mitigate, transfer, or accept risk.

A request should not be approved merely because the requester proposed a technical measure. It is necessary to verify whether that measure actually addresses the root cause and reduces risk to an acceptable level.

### 7.4. Comparison with appetite and thresholds

If residual risk exceeds risk appetite or delegation limits, the request must be escalated. The approver must hold authority for that risk type and impact level.

### 7.5. Setting conditions and timeframes

The decision must specify mandatory conditions, owner, completion deadline, monitoring measures, and trigger events that require re-evaluation of the decision.

## 8. Approval authority matrix

An approval matrix helps determine the appropriate decision level. The following table is a reference example; organizations must tailor it to their charter, risk appetite, and delegation of authority policy.

| Request type | Review or consultation | Reference approval level | Key conditions to note |
|---|---|---|---|
| Standard operational request within an approved process | Line manager, asset owner, or system owner | Delegated manager or owner | Matches standard catalog, scope, and criteria |
| Limited-impact control change | Control owner, information security, change management | Control owner or management per delegation | Impact assessment and testing completed |
| Narrow-scope standard exception | Asset owner, information security, risk owner | Authority delegated under exception policy | Compensating controls, expiration date, and remediation plan |
| Low or medium risk acceptance | Risk owner and risk management | Risk owner or delegated manager | Within published appetite and limits |
| High risk acceptance or above threshold | Executive management, risk committee, legal as needed | Governance level defined in delegation matrix | Options analysis and clear rationale documented |
| Material risk exceeding organizational appetite | Executive management and risk management function | Board or authorized level per charter | Formal decision, conditions, and monitoring |
| Security investment exceeding allocated budget | Program owner, finance, CISO | Executive level or board per threshold | Lifecycle cost, benefit, and risk of delay |

The matrix should also specify:

- Financial limits or risk levels permitted for approval.
- Alternate approver authority when the primary approver is absent.
- Co-approval mechanisms when multiple functions hold mandatory sign-off rights.
- Handling of disagreements between reviewers and approvers.
- Mandatory consultation cases for legal or privacy.
- Escalation conditions when a request spans multiple units or affects multiple assets.

## 9. Processing timeframes and status management

The process should establish SLAs by request type and risk level. The same SLA should not be used for routine operational requests and critical risk acceptance requests.

Example statuses:

| Status | Meaning | Transition condition |
|---|---|---|
| Draft | Requester is preparing the submission | Submit request |
| Submitted | Submitted and logged | Intake review starts |
| Needs information | Missing information or evidence | Requester supplements |
| Under review | Currently being assessed | Assessment completed |
| Pending approval | Recommendation ready, awaiting decision | Authorized role decides |
| Approved | Consented | Pre-implementation conditions met |
| Approved with conditions | Consented with specific conditions | Conditions confirmed and executed |
| Rejected | Denied | Rationale recorded and notified |
| In implementation | Being executed | Completion evidence submitted |
| Monitoring | Tracking conditions or residual risk | Re-evaluated or expired |
| Closed | Completed or validly terminated | Record archived |

SLAs must define when the clock starts, when it pauses while awaiting supplementation, working calendars, accountable owners, and overdue escalation rules. For emergency requests, dedicated response times and backup communication channels are required.

The system should not automatically transition a request to Approved merely because a timeout expired. Silence is not approval, unless a mechanism is explicitly defined and permitted for that specific request type.

## 10. Exceptions and emergency requests

Some situations require rapid action, such as an actively exploited vulnerability, a compromised account, or an outage of a critical service. An emergency process may shorten steps while still preserving authority and decision trails.

An emergency process must specify:

- Criteria for classifying a request as an emergency.
- Roles authorized to activate it and designated alternates.
- Which actions are permitted immediately.
- Scope and duration limits of emergency authority.
- How rationale, risk assessment, and the decision-maker are recorded.
- When the risk owner and governance body must be notified.
- Timeframes for post-action documentation completion and retrospective review.

An emergency action must not become an indefinite exception. Once the situation stabilizes, the record must be completed, impact assessed, residual risk confirmed, and supplementary approval obtained if required by policy.

## 11. Distinguishing approval, risk acceptance, and exception

These three concepts are related but cannot be used interchangeably.

- **Approval:** consenting to a specific request or action within defined scope, conditions, and authority.
- **Risk acceptance:** deciding to retain a level of residual risk after evaluating treatment options. The decision must belong to a party authorized to be accountable for the risk.
- **Exception:** permitting a controlled deviation from a policy or standard requirement within a defined scope and timeframe.

An exception may require approval and may give rise to risk acceptance, but approving an exception does not automatically prove that the risk was assessed or accepted at the right authority level.

For example, an organization allows a legacy system not yet meeting MFA requirements to operate for 60 days. The exception decision must specify the affected system and accounts, technical rationale, compensating controls, owner, duration, and MFA deployment plan. The risk owner must review the residual risk, and the authorized level must accept it per the delegation matrix.

## 12. Evidence and audit trail

A process can produce fast decisions yet remain untrustworthy if it fails to retain evidence. Records must allow reconstructing who requested, who reviewed, who decided, what actions were taken, and what the outcomes were.

| Stage | Evidence to retain | What to verify |
|---|---|---|
| Initiation | Request ID, form, requester, timestamp, and attachments | Does the request have clear purpose, scope, and owner? |
| Screening | Checklist of valid fields, supplementation requests, and responses | Was screening applied using consistent criteria? |
| Assessment | Risk record, impact, specialist opinions, and options | Were assets, appetite, and obligations considered? |
| Approval | Decision, approver, timestamp, conditions, and rationale | Did the approver hold proper authority? |
| Implementation | Change ticket, operation logs, test results | Did actions stay within the approved scope? |
| Monitoring | Condition reports, compensating controls, review dates | Are residual risks and exceptions being tracked? |
| Closure | Completion confirmation, closure rationale, final record | Were conditions met and sufficient evidence archived? |

Evidence must include provenance, timestamp, creator or approver, scope, and traceability. Permissions to edit or delete records must be controlled. For sensitive decisions, change history and access logs should be maintained.

## 13. Post-approval monitoring and lifecycle management

Approval only authorizes action under the stated conditions. The owner must ensure conditions are fulfilled and risks are monitored.

For each approved request, define:

- Person responsible for implementation.
- Person verifying outcomes and acceptance criteria.
- Implementation deadline and effective date.
- Prerequisites required prior to implementation.
- Monitoring measures and required evidence.
- Expiration date or next review date.
- Trigger events for re-evaluation, such as system or risk level changes.
- Procedures to renew, revoke, or close the decision.

For exceptions, the system should alert before the expiration date. Renewal requires a new assessment and re-approval. For risk acceptance, the owner must monitor whether assumptions remain valid and whether risk levels have changed. If risk exceeds thresholds, escalate immediately rather than waiting for the periodic review date.

## 14. Example: MFA exception request for a legacy system

A business unit operates a legacy system used to process a critical business workflow. The system does not yet support multi-factor authentication (MFA) for administrative accounts. The unit wants to continue using the system for three months before completing an upgrade.

**Request submitted**

The requester specifies the system, administrative accounts, usage purpose, reason MFA cannot yet be deployed, number of users, requested duration, and upgrade plan.

**Assessment**

- The system owner confirms technical scope and dependencies.
- The business owner assesses the impact if the system is paused.
- Information security evaluates account takeover risk and recommends compensating controls.
- The risk owner determines the residual risk level and treatment options.
- Legal or compliance is consulted if the system processes data or activities subject to specific obligations.

**Decision**

The authorized approver may grant conditional approval, for example:

1. Allow only a designated group of administrative accounts.
2. Require access through a bastion/jump host with strong authentication at the access layer.
3. Restrict allowed network sources, time windows, and devices.
4. Log all sessions comprehensively and review administrative activity regularly.
5. Prohibit creating new administrative accounts without separate approval.
6. Complete the upgrade plan before the exception expiration date.
7. Report immediately if anomalies appear or compensating controls fail.

**Implementation and monitoring**

The technical team executes only after the decision takes effect. The control owner verifies compensating controls; the risk owner monitors residual risk; the request system sends alerts ahead of expiration. If the upgrade plan is delayed, risk must be re-assessed and a renewal requested under proper authority.

The record must retain the initial request, assessments, decision, implementation evidence, monitoring results, and closure or renewal decision. Exception expiration does not automatically mean the system meets MFA requirements; the exception privilege must be closed and compliance status verified separately.

## 15. Metrics for evaluating the request and approval process

Metrics should reflect speed, decision quality, authority compliance, and post-approval outcomes.

| Category | Reference metric | Meaning |
|---|---|---|
| Volume | Number of requests by type and risk level | Understand demand and processing load |
| Speed | Average time from submission to decision; SLA compliance rate | Evaluate process efficiency |
| Quality | Rate of requests returned for missing info; rate of decisions requiring revision | Evaluate input and assessment quality |
| Authority | Rate of approvals at proper level; count of unauthorized approvals | Evaluate delegation compliance |
| Risk | Number of requests increasing residual risk; count of open high-risk exceptions | Track exposure level |
| Conditions | Rate of approval conditions completed on time | Evaluate decision execution |
| Exceptions | Number of expired, renewed, or unremediated exceptions | Identify lingering risks |
| Evidence | Rate of records containing complete assessment, decision, and execution evidence | Evaluate auditability |
| Effectiveness | Rate of requests resulting in target risk reduction | Evaluate actual value delivered |

Each metric needs a definition, formula, data source, owner, frequency, and action threshold. Short processing times are not always positive if assessment quality degrades. High approval rates also do not prove process effectiveness; rejected requests, unfulfilled conditions, and post-implementation risks must also be examined.

## 16. Common mistakes

- **Incomplete requests:** approvers do not understand scope, purpose, or impact.
- **No risk owner:** no one is accountable for monitoring residual risk after the decision.
- **Unauthorized approvals:** the approver lacks authority for that request type or risk level.
- **Requester self-approval:** undermines independence and conflict-of-interest controls.
- **Equating approval with risk acceptance:** a request is consented to, yet the risk has not been assessed or accepted at the right level.
- **Approvals without conditions or expiration:** exceptions persist without ever being re-evaluated.
- **Implementing prior to approval:** creates a changed state without valid authorization.
- **Failure to track conditions:** conditional decisions exist with no one verifying completion.
- **Using silent approval:** requests are automatically treated as approved when the approver does not respond.
- **Missing evidence:** impossible to determine who decided and what actions were performed.
- **Premature closure:** requests are marked complete immediately upon approval before implementation or verification.
- **Repeated exception renewals:** temporary workarounds become permanent states without proper investment or risk treatment decisions.

## 17. Process self-check

Before putting the process into operation or evaluating a request, verify:

1. Are the request type and purpose clearly defined?
2. Does the record include assets, scope, impact, duration, and an owner?
3. Are risks and related obligations assessed before making a decision?
4. Do reviewers and approvers hold the proper role, authority, and level of independence?
5. Does the approval matrix define clear thresholds, limits, and escalation paths?
6. Does the decision document rationale, conditions, duration, and accountable persons?
7. Do actions wait for valid approval and follow related change management processes?
8. Is evidence sufficient to reconstruct the request, assessment, decision, and implementation?
9. Do exceptions and residual risks have review dates, expiration alerts, and renewal mechanisms?
10. Do metrics measure speed, quality, authority compliance, and risk reduction effectiveness?

A strong request and approval process enables the organization to make consistent, properly authorized, risk-based decisions. When requests contain complete information, approvers have clear boundaries, actions are verified, and records are maintained end-to-end, the organization can account for how it manages risk and demonstrate that security decisions were executed under control.
