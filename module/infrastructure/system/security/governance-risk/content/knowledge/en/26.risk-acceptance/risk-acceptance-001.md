# Risk acceptance criteria

## Risk acceptance criteria in information security governance

**Risk acceptance criteria** are the set of conditions, thresholds, and principles an organization uses to determine when a residual risk may be retained through an informed and properly authorized decision. These criteria help assessors and approvers understand what level of risk may be accepted, which cases require further treatment, which cases must be escalated, and which cases cannot be accepted due to mandatory obligations.

Within the `SECURITY_GOVERNANCE_RISK` module, risk acceptance criteria connect risk appetite, assessment results, treatment options, and decision-maker accountability. An organization needs to establish criteria prior to assessment or apply them consistently throughout the process. Without clear criteria, two teams may make conflicting decisions for similar risks; an exception may persist without an accountable owner; or a risk exceeding limits may simply be recorded as “accepted.”

Acceptance criteria do not automatically approve a risk. They support decision-making by indicating the conditions that must be met; the final decision still belongs to the authorized individual or level. A risk may fall within quantitative thresholds and still be unacceptable if it violates legal, contractual, mandatory policy, or non-waivable safety conditions.

## 1. What is risk acceptance?

Risk acceptance is the decision to retain a risk after reviewing relevant information and treatment options. In risk governance terminology, this action is often associated with the option to retain the risk: the organization continues operations and keeps the residual risk within permitted bounds.

Accepting a risk does not mean the risk is zero, requires no controls, or requires no monitoring. The decision demonstrates that the authorized party understands the scenario, risk level, limits, benefits, and potential consequences; while approving continued operation under the recorded conditions.

For example, an organization uses a legacy internal application to process a small-scope workflow. The application does not yet support a new authentication mechanism, but it can be temporarily protected through network segmentation, user restrictions, access monitoring, and a time-bound replacement plan. The risk owner may propose accepting the residual risk for a short period. The acceptance is valid only if no mandatory requirements are violated, compensating controls are effective, and the approver holds proper authority.

### Distinguishing acceptance criteria and acceptance decision

The two concepts are related but serve different roles:

| Concept | Meaning | Example |
|---|---|---|
| Risk acceptance criteria | Conditions and thresholds used to determine whether a risk can be considered for acceptance | Residual risk is low, no obligations are violated, and an owner and monitoring plan exist |
| Risk acceptance decision | A specific decision made by an authorized party for a risk record | The service director approves retaining the risk for 60 days subject to completing additional controls |

Criteria provide the common baseline. A decision applies those criteria to a specific scenario, scope, point in time, and accountable owner.

## 2. Why does an organization need acceptance criteria?

It is impossible to eliminate every risk in every activity. Some risks may be retained because their level is low, treatment costs are disproportionate, operations must continue, or alternative measures are not yet ready. However, decisions must be consistent and defensible.

Acceptance criteria help:

- Align understanding across units regarding the level of risk that may be retained.
- Translate risk appetite into actionable thresholds and conditions.
- Distinguish risks that may be accepted from those requiring treatment or escalation.
- Ensure approvers hold authority commensurate with the risk level.
- Prevent risk acceptance from being used to bypass mandatory obligations.
- Define conditions, validity periods, compensating controls, and review dates.
- Support budget allocation and prioritization of treatment plans.
- Generate evidence for management, audit, and stakeholders.

Criteria also help reduce personal bias. One individual may rate a risk as low because they are familiar with the system; another may rate it high because a similar incident just occurred. Applying agreed-upon criteria requires all parties to examine the same types of evidence and the same limits.

## 3. Relationship among risk appetite, tolerance, limit, and acceptance criteria

These terms are related but should not be used interchangeably.

| Concept | Meaning | Usage |
|---|---|---|
| Risk appetite | The level and type of risk an organization is willing to pursue or retain to achieve its objectives | Provides overall direction for decisions and investment |
| Risk tolerance | The degree of variation or deviation an organization can withstand around an objective or defined risk level | Sets specific margins by objective, service, or risk type |
| Risk limit | A specific threshold that an activity or exposure level must not exceed without a valid escalation process | Monitors, alerts, and triggers action |
| Risk acceptance criteria | Conditions for determining whether a risk has sufficient basis to be proposed and considered for acceptance | Guides assessment, documentation, and authority |
| Risk acceptance authority | The person or level authorized to decide on acceptance under delegation policy | Approves or rejects a specific case |

For example, an organization may have a low appetite for personal data exposure risk. Tolerance may define limited exposure margins per service. Limits may set thresholds on the number of records or the number of systems with access. Acceptance criteria may require that residual risk stay within thresholds, have compensating controls, violate no obligations, and obtain approval from the proper level.

Relationships and definitions of terms may vary across governance frameworks. The organization must state definitions clearly in policy and apply them consistently.

## 4. Design principles for acceptance criteria

Criteria must be clear enough to apply, flexible enough to reflect context, and strict enough not to weaken obligations or protection objectives.

### 4.1. Tied to objectives and context

Criteria should reflect strategy, service type, customers, data, operating environment, and dependencies. A risk acceptable in a testing environment is not necessarily acceptable in production. A system containing no sensitive data may have different thresholds than one processing health records or financial transactions.

### 4.2. Actionable and verifiable

Avoid phrases such as “risk at a reasonable level” without defining what reasonable means. Criteria should specify qualitative levels, quantitative thresholds, evidence, conditions, and exception handling.

### 4.3. Multi-dimensional impact assessment

Do not consider financial loss alone. Account for customers, privacy, continuity, human safety, legal, contractual, reputational, and strategic dimensions. A severe impact in a single dimension may require escalation even if the aggregate score is not high.

### 4.4. Do not replace mandatory obligations

Internal criteria cannot legitimize violations of laws, licenses, contracts, or mandatory requirements. If non-waivable conditions exist, the organization must meet them or modify the activity.

### 4.5. Separation of assessment and approval

Assessors provide analysis and recommendations. Authorized parties decide based on their assigned role and limits. Control operators should not self-approve the acceptance of a risk that their control fails to address.

### 4.6. Time-bound with review conditions

Risk changes with assets, threats, vendors, processes, and control effectiveness. Criteria should require specifying a review date and events that invalidate the decision.

## 5. Components of risk acceptance criteria

A set of criteria may be organized into the following groups.

### 5.1. Residual risk level thresholds

The organization defines the levels of residual risk that may be considered for acceptance under the approved rating scale. For example:

| Residual risk level | Illustrative handling under criteria |
|---|---|
| Low | May be proposed for acceptance at an authorized owner level if all other conditions are met |
| Medium | Requires justification, verification of compensating controls, and approval at the designated level |
| High | Normally requires additional treatment or escalation; considered for exception only if policy and obligations permit |
| Very high / out of bounds | Not accepted under standard process; must stop, avoid, or treat to bring risk within limits |

This is a structural example, not universal thresholds. The organization must define its matrix, thresholds, and approval levels based on its appetite and governance model.

### 5.2. Mandatory conditions

Before considering acceptance, confirm that:

- No legal, licensing, or contractual obligations are violated.
- No mandatory security requirements are bypassed or waived without authority.
- Affected assets and scope are sufficiently identified to make a decision.
- Residual risk has been assessed using an approved methodology.
- Existing controls have appropriate design and operating evidence.
- A risk owner and approver have been identified.
- Monitoring and response measures during the acceptance period are in place.
- Validity period and reassessment triggers are recorded.

### 5.3. Compensating control conditions

If primary controls cannot yet be deployed, compensating measures may be considered when they genuinely reduce likelihood or consequences. For example, an inability to upgrade an application immediately may be compensated by network isolation, access restrictions, reduced functionality, enhanced monitoring, and integrity checks.

Compensating measures need an owner, scope, measurement method, evidence, expiration date, and stop conditions. A procedural step or generic commitment should not be treated as a compensating control if its effectiveness cannot be demonstrated.

### 5.4. Resource and handling capability conditions

The decision must examine whether the organization has adequate personnel, tools, budget, and response capability if the risk materializes. Without detection or recovery capability, the same scenario can have greater consequences and fail to meet criteria.

### 5.5. Scope and exposure conditions

Criteria may set limits for:

- Number of records or data categories processed.
- Number of accounts or roles granted access.
- Permitted systems, environments, and geographic regions.
- Transaction value or volume.
- Duration a service may remain in an exception state.
- Number of unassessed vendors or dependencies.

If limits are exceeded, the acceptance decision must be reviewed or automatically escalated per policy.

## 6. Qualitative and quantitative criteria

Organizations may combine qualitative scales with quantitative thresholds. Qualitative criteria help evaluate impacts hard to express in monetary terms; quantitative criteria clarify measurable scope, frequency, or loss levels.

### 6.1. Qualitative criteria

Examples of qualitative criteria:

- No severe impact on human safety or essential services.
- Does not impair the ability to fulfill material legal or contractual obligations.
- Does not compromise the integrity of transaction records or critical audit evidence.
- Does not create uncontrolled access to sensitive data.
- Events can be detected and contained within a timeframe aligned with service objectives.
- A tested recovery plan and independent data sources exist.
- Accountable owners and resources exist to execute the treatment plan.

These criteria must be made specific to the context. For example, “no severe customer impact” must be linked to specific customer segments, services, timeframes, and consequences.

### 6.2. Quantitative criteria

Organizations may use:

- Expected loss or loss range over a period.
- Number of customers, records, or transactions potentially affected.
- Duration of disruption or duration inaccurate data persists.
- Percentage of privileged accounts not meeting control requirements.
- Number of critical systems or dependent data zones.
- Warning thresholds and exposure limits.
- Treatment cost and residual loss after controls.

For example, a unit may set an internal limit that an access exception applies to at most two service accounts, in a system not processing sensitive data, for a maximum of 30 days, with independent monitoring. These numbers are illustrative only; the organization must establish thresholds based on context and authority.

### 6.3. Avoiding a single composite score that masks severe impact

A risk matrix may combine likelihood and impact into an aggregate rating. However, if a single impact dimension is very severe, averaging or simple multiplication should not obscure that signal. Criteria must include hard stops or escalation rules for impacts such as:

- Risk of injury or impact to human safety.
- Loss of integrity of critical transactions, records, or evidence.
- Violation of legal obligations or mandatory requirements.
- Large-scale exposure of sensitive data.
- Inability to sustain essential services.
- Inability to recover data or prove accurate state.

## 7. Unacceptable conditions or mandatory escalation

Criteria must clearly state cases that cannot be handled as routine acceptance decisions. For example:

- Risk violates legal obligations, licenses, or mandatory contract terms.
- Policy-mandated baseline controls are not implemented and no valid waiver mechanism exists.
- No owner or authorized approver can be identified.
- Scope of assets, data, or impact remains too unclear to make an informed decision.
- Risk exceeds approved limits or could affect multiple business units.
- An active incident exists or evidence shows a critical control has failed.
- Commensurate detection, response, or recovery capability is lacking.
- Acceptance depends on unverified assumptions while potential consequences are severe.

In these cases, the organization must treat, restrict operations, suspend, avoid the risk, or escalate. Escalation does not automatically mean the risk will be accepted; it simply brings the decision to the appropriate review level.

## 8. Risk acceptance authority

Authority must be commensurate with risk level, impact scope, and role accountability. An illustrative model:

| Residual risk level | Reference review/approval level | Additional conditions |
|---|---|---|
| Low | Authorized service owner or risk owner | Documented with periodic monitoring |
| Medium | Unit head or designated risk committee | Requires justification, compensating controls, and time limit |
| High | Senior executive or mandated risk committee | Considered only if policy and obligations permit; requires treatment/operational limits |
| Very high / out of appetite | Highest governance authority empowered to review strategic options | Normally must avoid or reduce before proceeding; do not use approval to waive mandatory obligations |

This is an illustrative hierarchy, not a mandatory structure. The organization must explicitly define which level may accept which types of risk, within what limits, and whether consultation with legal, privacy, information security, or service owners is required.

### Separation of roles

- **Risk owner:** accountable for monitoring and proposing how to treat the risk.
- **Control owner:** accountable for designing or operating controls.
- **Action owner:** executes specific treatment actions.
- **Risk approver:** authorized to approve acceptance under delegation policy.
- **Security/risk function:** advises, checks consistency, and challenges assessment basis.
- **Legal/compliance/privacy:** identifies obligations and non-waivable limits.

One individual may hold multiple roles in a small organization, but conflicts of interest must be controlled. Someone who directly benefits from accepting a risk should not be the sole party assessing and approving that decision.

## 9. Temporary and conditional risk acceptance

Some decisions may only be accepted during a transition period, such as while replacing a legacy system or waiting for a vendor fix. In such cases, the decision needs a start date, expiration date, conditions, and closure criteria.

### Temporary acceptance

Temporary acceptance may be appropriate when:

- An approved treatment plan exists with realistic progress.
- Risk during the interim period is constrained by compensating measures.
- No mandatory obligations are violated.
- The approver holds authority for that duration.
- An expiration date exists with no automatic renewal.
- Escalation triggers exist if conditions deteriorate.

For example, a legacy application requires 45 days to replace. The organization restricts access to an administrative network, permits only a small user group, enables enhanced monitoring, and requires daily data reconciliation. The decision is valid for at most 45 days and expires when the system is replaced or when an early review trigger occurs.

### Conditional acceptance

A conditional decision takes effect only when conditions are met. For example:

- The vendor must provide an audit report within a specified deadline.
- Privileged accounts must be migrated to MFA before a set date.
- Data scope must be restricted and verified.
- Alerts must be tested before placing the exception into operation.

If conditions are not met on time, the decision must expire or escalate per policy. Conditional acceptance should not be recorded without specifying who verifies the conditions and how failure is handled.

## 10. Risk acceptance decision record

Every decision must leave a record sufficient for others to understand what was accepted, why, and under what conditions.

The record should contain:

1. Risk ID and scenario description.
2. Affected assets, services, data, units, and scope.
3. Likelihood, impact, residual risk level, and confidence level.
4. Applied criteria, appetite, tolerance, limits, and related obligations.
5. Treatment options considered.
6. Rationale for proposing acceptance and business benefit.
7. Existing controls, compensating measures, and effectiveness evidence.
8. Acceptance scope, limits, conditions, and duration.
9. Risk owner, consulted parties, and approver.
10. Authority basis and decision date.
11. Monitoring plan, metrics, and reassessment triggers.
12. Expiration date, closure criteria, and link to treatment plan if any.

### Sample acceptance record

| Field | Illustrative content |
|---|---|
| Risk ID | IAM-RA-014 |
| Risk scenario | Legacy service account not supporting standard authentication could be abused to access internal APIs |
| Residual risk | Medium per internal assessment methodology |
| Criteria result | Conditionally met; scope restricted and no sensitive data processed |
| Mandatory obligations | No mandatory obligations violated; Legal/Compliance confirmed scope |
| Compensating controls | Source access restrictions, secret rotation, log monitoring, and transaction review |
| Business rationale | Need transition time for integration without disrupting service |
| Risk owner | API service owner |
| Approver | Authorized party within medium-risk threshold |
| Validity | Maximum 30 days, no automatic renewal |
| Conditions | Complete identity integration and revoke old credentials before expiration date |
| Monitoring | Daily log review; alerts on out-of-scope access |
| Reassessment trigger | Anomalous access detected, data changes, or control condition failure |

Information in the table is an illustrative example, not an actual decision. Real records must use the organization’s identifiers, authorities, thresholds, and evidence.

## 11. Evaluation process using acceptance criteria

A process may be implemented in the following steps:

1. **Receive proposal:** risk owner submits acceptance request with risk ID, rationale, and duration.
2. **Verify record:** confirm scenario, scope, assets, likelihood, impact, and residual risk.
3. **Identify criteria:** apply appetite, tolerance, limits, mandatory conditions, and escalation rules.
4. **Verify obligations:** confirm legal, contractual, policy, and customer requirements.
5. **Review alternatives:** evaluate avoidance, likelihood reduction, impact reduction, sharing, or continued treatment.
6. **Verify evidence:** verify controls, compensating measures, detection, and recovery capabilities.
7. **Evaluate conditions:** determine scope, limits, duration, triggers, and secondary risks.
8. **Route to proper level:** identify approver based on residual risk level and mandate.
9. **Record decision:** approve, reject, or request additions; save rationale and conditions.
10. **Monitor:** track conditions, exceptions, metrics, and expiration dates.
11. **Reassess:** perform controlled renewal, close decision, or open new treatment as needed.

The process can be visualized as a sequence: risk owner proposes → verify record and residual risk → apply acceptance criteria → verify mandatory obligations → determine authority → approve or reject → record conditions and duration → monitor → reassess or close.

## 12. Post-acceptance monitoring

Accepting a risk does not end governance responsibility. The organization must monitor whether conditions remain valid and whether the risk level changes.

Monitoring activities may include:

- Periodic verification of compensating controls.
- Monitoring incidents, alerts, and signs of exploitation.
- Checking changes in assets, data, vendors, and architecture.
- Tracking progress of long-term treatment plans.
- Reviewing expiration dates and exception status.
- Confirming owner and approver remain appropriate.
- Reviewing when appetite, limits, or obligations change.

### Reassessment triggers

A decision must be reviewed early when:

- A related incident or near miss occurs.
- A compensating control fails, is disabled, or no longer covers the scope.
- Data scope, user count, or access privileges increase.
- Vendor, subcontractor, or data processing location changes.
- A relevant vulnerability or new exploitation method emerges.
- Risk exceeds thresholds or tolerance.
- Legal, contractual, or policy changes occur.
- The treatment plan is delayed or no longer feasible.
- Expiration date or committed review date arrives.

Decisions should not be automatically renewed simply because no incident occurred. Absence of recorded incidents does not prove the risk did not materialize; monitoring quality and approved conditions must be verified.

## 13. Acceptance criteria by risk category

Different risk types may require different criteria. A common criteria set should have a core section and domain-specific supplements.

| Risk category | Conditions to examine before acceptance |
|---|---|
| Identity and access | Account scope, least privilege, MFA, logging, owner, duration, and revocation capability |
| Data and privacy | Data type, purpose, processing scope, location, retention period, obligations, and safeguards |
| Availability | Service level, RTO/RPO, dependencies, fallback options, and tested recovery capability |
| Integrity | Traceability, reconciliation, change control, independent data sources, and restoration |
| Vendors | Criticality, due diligence, subcontractors, contract terms, monitoring, and exit plan |
| Software and change | Deployment scope, testing, vulnerabilities, rollback, dependencies, and owner |
| Compliance | Mandatory obligations, evidence, reporting deadlines, and accountable parties |

For example, a risk involving a service account may be temporarily accepted if access restrictions and monitoring exist. A risk of processing personal data for an unauthorized purpose cannot be accepted solely with technical compensating measures because the issue lies in legal basis and processing purpose.

## 14. Roles and responsibilities

Criteria are effective only when the organization knows who establishes, who applies, who challenges, and who makes decisions.

| Role | Responsibility |
|---|---|
| Board / Executive leadership | Approves organization-wide appetite and acceptance principles; oversees material risks |
| Risk committee | Reviews escalations, exceptions, and risk acceptance trends |
| Risk owner | Proposes decisions, provides justification, and monitors the risk |
| Business / service owner | Confirms business needs, impacts, and operating conditions |
| Security / risk function | Maintains methodology, checks criteria, and provides appropriate independent assessment |
| Control owner | Provides control evidence and exception information |
| Legal / compliance / privacy | Identifies obligation limits and non-waivable cases |
| Risk approver | Decides within delegated authority and specifies conditions clearly |
| Internal audit | Independently evaluates process compliance and evidence quality per mandate |

### Reference RACI

| Activity | Risk owner | Security/risk | Legal/compliance | Business owner | Approver |
|---|---|---|---|---|---|
| Establish criteria | C | R | C | C | A |
| Propose acceptance | A/R | C | C | C | I |
| Assess residual risk | A/R | C/challenge | C | C | I |
| Verify obligations | C | C | A/R | C | I |
| Verify compensating controls | A | R/C | C | C | I |
| Approve acceptance | R/propose | C | C | C | A |
| Monitor conditions | A | C | C | R/C | I |
| Reassess or close | A/R | C | C | C | A by threshold |

RACI must be tailored to actual delegation policy. Approvers cannot transfer day-to-day monitoring responsibility to risk or audit teams if the business unit remains the risk owner.

## 15. Metrics for tracking acceptance decision quality

Organizations may track:

| Metric | Meaning |
|---|---|
| Active acceptance decisions | Scale of risk currently retained under decision |
| Rate of decisions with valid owner and approver | Level of delegation compliance |
| Rate of decisions with expiration dates | Ability to control temporary acceptances |
| Overdue acceptances | Exceptions not yet reviewed or closed |
| Rate of conditions met on time | Effectiveness of conditional acceptances |
| Decisions exceeding thresholds or with hard stops | Quality of criteria application and escalation capability |
| Rate of records with control evidence | Defensibility of decisions |
| Incidents linked to accepted risks | Adequacy of assessment and monitoring |
| Rate of decisions reassessed on time | Review discipline |

Metrics require definitions, data sources, owners, frequency, and alert thresholds. A high number of acceptances does not automatically mean poor governance; severity, duration, conditions, and outcomes must be examined. Conversely, a low number of acceptances does not prove good risk management if decisions go unrecorded.

## 16. Practical scenario: temporary acceptance of an MFA exception

An internal records management system has a legacy service account that does not support MFA. The account is used for automated integration and has read access to a set of business data. Replacing the authentication mechanism requires development and testing time.

### Initial assessment

The risk owner describes the scenario: if the service account secret is exposed, an actor could use the API to read data beyond intended purpose. Likelihood is assessed based on exposure, secret storage, access permissions, and logging. Impact is assessed based on data type, record count, and business consequences.

### Applying acceptance criteria

- Confirm the account does not access prohibited data categories or data more sensitive than declared scope.
- Confirm no mandatory requirement mandates MFA for this identity type in this specific context; if required, acceptance cannot be used for exemption.
- Restrict API call sources and read permissions to minimum necessary.
- Store the secret in a secrets vault, rotate it, and restrict retrieval access.
- Enable independent logging and anomalous access alerts.
- Have a replacement plan within a defined timeframe.
- Assign risk owner, approver, and expiration date.

### Decision

If residual risk meets permitted thresholds, violates no obligations, and compensating measures are verified, the authorized party may accept for a short period. If any mandatory condition fails, the proposal must be rejected or the activity modified.

### Monitoring and closure

The operations team reviews logs on schedule, checks permissions, and confirms secret rotation. The development team completes the new authentication mechanism, tests, and migrates. After verifying the old account is revoked and the new integration operates, the acceptance decision is closed; the risk owner updates the risk record.

If out-of-scope access or secret exposure occurs during the acceptance period, triggers activate incident response and immediate reassessment. An acceptance decision does not prevent the organization from taking emergency action.

## 17. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Treating criteria as a single score threshold | Ignores obligations, scope, confidence, and severe impacts | Combine thresholds, hard stops, and evidence conditions |
| Confusing acceptance criteria with acceptance decision | Unclear who has authority to approve specific cases | Separate general criteria from decision records |
| Assuming risk below threshold is auto-accepted | Bypasses obligations and authority | Verify all conditions before approval |
| Using acceptance to waive mandatory requirements | Creates violations and non-transferable liability | Define hard stops and shift to treatment/activity change |
| Accepting without an expiration date | Exceptions persist indefinitely | Record expiration date, triggers, and owner |
| Auto-renewing because no incident occurred | Ignores changes and monitoring quality | Reassess with fresh evidence before renewal |
| Operators self-approving their own risks | Conflict of interest and lack of challenge | Separate risk owner, reviewer, and approver |
| Failing to verify compensating conditions | Decisions rely on ineffective controls | Verify design, scope, and operation |
| Stating only “high cost” as rationale | Fails to demonstrate alternatives were considered | Document option analysis, benefits, costs, and residual risk |
| Not monitoring after approval | Risk changes while decision remains treated as valid | Set metrics, review schedule, and triggers |

## 18. Sample checklist for evaluating acceptance proposals

Before forwarding a proposal to the approver, reviewers may use this checklist:

- Risk scenario, assets, scope, and owner are clear.
- Likelihood, impact, residual risk, and confidence are recorded.
- Applicable criteria and thresholds are identified.
- Relevant appetite, tolerance, and limits have been checked.
- Legal, contractual, and mandatory policy obligations have been verified.
- Other treatment options have been considered with rationale for choice.
- Existing controls and compensating measures have appropriate evidence.
- Acceptance scope, conditions, limits, and duration are clear.
- Risk owner, consulted parties, and approver hold proper authority.
- Monitoring plan, metrics, and reassessment triggers are defined.
- Expiration date and closure or renewal conditions exist.
- Record links to related evidence and decisions.

If any mandatory condition fails, the reviewer must state the reason clearly and route the proposal to treatment or the appropriate decision level. A record should not be marked “accepted” simply upon receipt of a proposal.

## Self-check

Answer for yourself:

1. How do acceptance criteria differ from an acceptance decision?
2. Why might a low residual risk still be unacceptable?
3. When should hard stops be used instead of a composite score?
4. Who proposes, who evaluates, and who holds approval authority?
5. Why does temporary acceptance require an expiration date and triggers?
6. What evidence shows that compensating measures are operating?
7. When must acceptance be rejected in favor of avoiding or changing the activity?
8. What must happen when acceptance conditions no longer hold?

If these cannot be answered clearly, the record lacks sufficient basis for a decision. An informed decision must reflect the risk level, acceptance conditions, limits, accountable parties, and how changes in risk are detected.

## Conclusion

Risk acceptance criteria are the conditions and thresholds that help an organization determine whether residual risk may be considered for retention or requires treatment or escalation. Criteria must align with appetite, tolerance, limits, objectives, obligations, and context; combining qualitative and quantitative evaluation, mandatory conditions, and control evidence.

A valid acceptance decision requires proper authority, rationale, scope, conditions, duration, an owner, and a monitoring plan. Risk exceeding limits or violating obligations cannot be legitimized merely by a signature. When conditions change, incidents occur, or expiration arrives, the organization must reassess, continue treatment, or close the decision. This approach keeps risk acceptance transparent, consistent, and accountable.
