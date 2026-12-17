# Appetite by unit

## Learning objectives

After completing this lesson, learners can:

- Explain why enterprise-level risk appetite must be operationalized into appetite tailored to each unit.
- Distinguish unit risk appetite from risk limits, alert thresholds, and risk acceptance authority.
- Build risk appetite statements aligned with a unit's objectives, functions, criticality, and obligations.
- Establish indicators, thresholds, and reporting mechanisms to monitor appetite adherence.
- Handle cross-unit risks, conflicting priorities, and threshold breaches.

## 1. Why define risk appetite by unit?

Risk appetite expresses the types and levels of risk an organization is willing to accept in pursuit of its objectives. Appetite defined at the enterprise level helps executive leadership establish overall direction, yet units differ in functions, assets, obligations, and operating models. Therefore, the same overall direction must be translated into concrete expectations for each unit.

For example, an organization may aim to maintain high protection for customer data and critical services while accepting controlled experimentation to improve products. A product development unit may be permitted to pilot features on synthetic data in an isolated environment. A payment operations unit, by contrast, requires a very low appetite for untested changes, unplanned outages, and uncontrolled privileged access.

If there is only a generic statement such as "high risk is unacceptable," staff struggle to know how to act when selecting suppliers, granting permissions, deploying changes, or handling incidents. Unit-level appetite turns direction into decision criteria close to daily work. It helps each unit understand:

- Which objectives and assets must be protected as priorities.
- Which risk types can be accepted under defined conditions.
- Which risk levels must be mitigated, transferred, avoided, or escalated higher.
- Who holds authority to approve exceptions and when to report.
- Which indicators show operations are approaching or exceeding limits.

Unit appetite must remain within the direction and limits set by the organization. A unit cannot unilaterally declare acceptance of risk exceeding risk capacity, legal obligations, customer commitments, or limits approved by executive leadership. Unit-level appetite applies enterprise direction to a specific context while clarifying areas needing coordination and higher-level decisions.

## 2. Concepts to distinguish

In practice, terms around risk appetite and limits are sometimes used interchangeably. Distinguishing them is essential to building clear governance mechanisms.

| Concept | Meaning | Question answered |
|---|---|---|
| Risk appetite | Types and levels of risk a unit is willing to accept when pursuing objectives | What is the unit willing to accept and at what level? |
| Risk capacity | Maximum level of risk a unit or organization can absorb before threatening objectives, resources, obligations, or survival | How much can the unit absorb before consequences become unacceptable? |
| Risk tolerance | Specific margin of variation or bounds around target risk level, measurable and monitorable | How much variation is permitted before action is needed? |
| Risk limit | Approved threshold restricting exposure to a risk type or activity | When must work stop, scale back, or request approval? |
| Alert threshold | Early signal indicating risk is approaching a limit or trending downward | When should review occur before breaching the limit? |
| Risk acceptance | Intentional decision by an authorized person to retain an assessed risk | Who decided to retain this risk, on what basis, and for how long? |

Appetite is typically directional and may combine qualitative and quantitative statements. Tolerance, limits, and alert thresholds translate that direction into monitorable conditions. Risk acceptance decisions apply to a specific risk and must rest on proper authority and adequate information. A unit with low appetite for data breach risk may still need to temporarily accept a residual risk, yet that decision must be assessed, approved, and monitored per process.

Risk capacity is an important practical boundary. Appetite should not be set higher than capacity. For instance, a unit may wish to accept brief outages to deploy enhancements, but if outages exceed the ability to sustain essential services or breach contract commitments, a lower limit must apply.

## 3. Principles for designing unit-level appetite

### 3.1. Start from the unit's objectives and accountabilities

Appetite must reflect why the unit exists and the outcomes it is accountable for. Units handling payments, human resources, or product research and development differ in dependencies, data types, and risk consequences. Do not copy a single statement verbatim across all units.

To establish context, consider:

- The unit's objectives, services, and business processes.
- Information assets, systems, data, and suppliers used by the unit.
- Sensitivity, volume, and lifecycle of data processed.
- Legal obligations, internal regulations, contracts, and service commitments.
- Extent to which other units depend on services or data provided by the unit.
- Resources, control capability, and recovery capability when incidents occur.

### 3.2. Align closely with enterprise appetite

Unit appetite must trace back to principles or limits approved at the enterprise level. If the organization holds a very low appetite for unauthorized access to personal data, a business unit cannot set its own target allowing unsubstantiated data sharing merely to speed up processing.

Where enterprise appetite lacks detail for a specific risk type, the unit may propose an interpretation or concrete thresholds. Proposals should be routed through authorized governance mechanisms for review, especially when affecting multiple units or changing the level of risk the organization accepts.

### 3.3. Differentiate by risk category

One unit may hold different appetites across risk categories. For example, a product development unit may accept higher experimentation risk regarding schedule delays on new features, yet hold a very low appetite for unauthorized use of real data or bypassing security controls prior to release.

Avoid describing appetite solely as one overall tier like "low," "medium," or "high." Specify which risk type that level applies to, under what conditions, and based on which criteria.

### 3.4. Balance measurability and usability

Overly broad metrics are hard to track; overly complex metrics create burden and get ignored. Each indicator should have a definition, formula, data source, owner, measurement frequency, alert threshold, and breach action. For hard-to-quantify risks, qualitative criteria, tiered levels, and evidence requirements can be used.

### 3.5. Define authority and exception mechanisms

An appetite statement is only useful when paired with decision authority. Specify who approves limits, who monitors, who holds authority to accept residual risk, and which cases must escalate to leadership or the board. Units must not self-approve exceptions beyond authority or in violation of mandatory obligations.

## 4. Process for building unit-level appetite

### Step 1: Define scope and stakeholders

Clarify which unit is building appetite, its operational scope, services, and related assets. Identify participants such as unit leadership, process owners, asset owners, risk management, information security, legal, privacy, IT, procurement, and dependent units.

If a unit manages multiple services with widely differing criticality, grouping by process or service may be needed before setting appetite. Avoid fragmenting so finely that each group has separate rules impossible to govern or aggregate.

### Step 2: Understand objectives, assets, and risk context

Connect unit objectives to assets and risks that could obstruct them. Review risk assessment results, past incidents, audit findings, control weaknesses, legal requirements, contracts, and upcoming changes.

A useful approach is building a table by objective:

| Unit objective | Critical asset or service | Risks to examine |
|---|---|---|
| Process transactions accurately and continuously | Transaction system, database, banking connections | Disruption, unauthorized modification, data discrepancy, fraud |
| Develop new products on schedule | Source code, test environments, test data | Code exposure, security flaws, inappropriate data use, release delays |
| Manage HR records | Employee records, HR system, storage service | Unauthorized access, personal data disclosure, record loss |
| Deliver services through suppliers | Contracts, exchanged data, connections, and third-party accounts | Supplier outage, loss of data control, single-source dependency |

### Step 3: Reference enterprise appetite and limits

Cross-check identified risks against enterprise appetite statements, limits, policies, and obligations. Record mandatory requirements the unit cannot relax, prescribed thresholds, and unclear points requiring guidance.

If two objectives conflict—such as deployment speed and security testing requirements—prioritize according to organizational direction and consequences of breach. Do not resolve conflicts by arbitrarily raising appetite for the objective under schedule pressure.

### Step 4: Draft appetite statements

For each major risk category, describe:

1. Risk type and activities within scope.
2. Willingness to accept, in clear language.
3. Accompanying mandatory conditions or control measures.
4. Limits that must not be crossed.
5. Decision authority and reporting escalation level.

Good statements specify context and expected behavior. For example: "The unit accepts piloting new features in an isolated environment using synthetic data and with an approved rollback plan. The unit does not accept placing real customer data into test environments without justification, approval, and appropriate safeguards."

### Step 5: Translate into indicators and limits

Select indicators reflecting risk levels and control effectiveness. Establish target thresholds, alert thresholds, and action limits. Indicators must be defined clearly enough for teams to measure consistently.

For example, a unit may track the rate of privileged accounts reviewed on time, emergency changes lacking post-implementation review, backups tested for recovery, or overdue critical findings. Specific thresholds must derive from approved appetite, baseline data, obligations, and operational capacity; do not copy arbitrary numbers from another unit.

### Step 6: Consult and assess cross-unit impact

One unit's appetite can affect other units. For example, procurement wanting to shorten supplier assessment timelines may increase risk for service operations and data processing teams. Gather input from affected parties, examine dependencies, and assess aggregate risk.

Where units hold differing views, record the disagreement, impact, and authorized level to resolve it. Never treat consensus across several units as a substitute for formal approval.

### Step 7: Approve and communicate

Submit appetite, limits, and monitoring mechanisms to authorized levels per the organization's governance model. Once approved, communicate to staff and stakeholders via guidance applicable to processes, forms, and daily decisions.

Documentation must specify version, approver, effective date, scope, owner, and review timing. When appetite changes, notify active users and update related indicators.

### Step 8: Monitor, review, and adjust

Monitor indicators at a cadence suited to risk levels. Review upon significant changes to objectives, technology, data, suppliers, regulations, incidents, or control capability. Adjusting appetite requires impact analysis, consultation, and approval per authority.

## 5. Examples of unit-level appetite statements

The examples below illustrate phrasing. These are not mandatory thresholds for every organization; each unit must tailor to enterprise appetite, criticality, and actual data.

| Unit | Example appetite statement | Conditions and limits to specify |
|---|---|---|
| Payment operations | Very low appetite for unplanned outages, transaction discrepancies, and uncontrolled privileged access | Changes must be tested and approved; transaction monitoring, separation of duties, and recovery plans in place |
| Product development | Accepts controlled experimentation for new features and architectures | Use isolated environments, synthetic or approved data, pre-release security checks, and rollback plans |
| Human resources | Very low appetite for unsubstantiated access to or disclosure of employee records | Role-based access restriction, logging, periodic access reviews, and retention period management |
| Procurement | Accepts controlled commercial risk to diversify suppliers | Assess supplier risk by criticality; never bypass minimum security, privacy, and service continuity requirements |
| Communications and customer care | Accepts content and interaction channel pilots within controlled scope | Content approval workflow, customer information protection, and communications incident handling mechanisms |

The key point is that appetite may vary across units while remaining consistent with the organization's non-negotiable principles. Flexibility in product piloting does not equate to permission to bypass data protection. Negotiation flexibility in procurement does not permit accepting clauses that strip the organization of control over critical information.

## 6. Translating appetite into monitoring indicators and thresholds

Qualitative appetite must connect to Key Risk Indicators (KRIs) and Key Control Indicators (KCIs) where appropriate. KRIs reflect exposure levels or risk trends; KCIs reflect the degree to which controls are executed. One indicator may serve both purposes, yet interpretation must be clearly defined.

Example for a unit operating a critical service:

| Indicator | Meaning | Illustrative alert threshold and action |
|---|---|---|
| Unplanned outage incident count | Reflects service stability | When trending up or hitting approved threshold, perform root cause analysis and report to service management |
| Percentage of changes assessed and approved pre-deployment | Reflects change management discipline | When below target, pause non-essential changes and remediate process gaps |
| Percentage of privileged accounts reviewed on time | Reflects strong access control | When dropping below limit, prioritize high-privilege account review and report to service owner |
| Percentage of backups successfully tested for recovery | Reflects actual recovery capability | When failing target, investigate cause, schedule retest, and assess remaining risk |
| Overdue critical findings | Reflects unremediated exposure | When exceeding threshold, establish time-bound mitigation plan and escalate if risk acceptance is needed |

Alert thresholds are typically set below limits to provide lead time for action. For example, if the limit is zero overdue critical findings without approved exceptions, alerts can trigger as findings near due dates or remediation velocity slows. Threshold setting must rely on historical data and response capability rather than picking a convenient number.

Each indicator should include at least:

- Name, purpose, and risk type reflected.
- Definition, calculation scope, and formula where applicable.
- Data source, collector, and verifier.
- Measurement frequency, reporting period, and trend to watch.
- Target level, alert threshold, limit, and corresponding action.
- Report recipient, accountable person for handling, and remediation deadline.

Do not use isolated incident counts to conclude appetite was breached without examining severity, trends, exposure, and context. Conversely, zero logged incidents does not prove low risk if detection capability is weak or data sources lack reliability.

## 7. Cross-unit risks and aggregate appetite

A risk may originate in one unit yet impact multiple units or the entire organization. For example, procurement selects a data storage supplier, IT integrates the service, a business unit uses the data, and legal tracks contractual obligations. Each party may assess one slice of risk, yet the organization needs an aggregate view of the entire service and dependency chain.

To manage cross-unit risk:

1. Designate one overall risk owner or accountable focal point.
2. Specify which unit owns the asset, operates controls, provides data, and bears impact.
3. Align indicators and data sharing to avoid monitoring gaps.
4. Assess cumulative impact when multiple units share a supplier, system, or connection.
5. Escalate appetite breaches or authority conflicts to the appropriate governance level.

Do not mechanically add unit risk scores if the assessment methodology does not support addition. Risks may correlate, depend on one another, or stem from a shared root cause. A supplier incident can simultaneously affect multiple services; aggregate evaluation must account for these dependencies.

## 8. When does unit appetite need review?

Appetite should not only be reviewed on a fixed schedule. The following events can invalidate initial assumptions:

- The unit takes on new functions, objectives, services, or data types.
- Systems migrate to new platforms, change architecture, or integrate with partners.
- Critical suppliers change, suffer incidents, or show declining capability.
- New legal, contractual, or standard requirements emerge.
- Major incidents, audit findings, or repeated limit breaches occur.
- Budget, staffing, or control capability drops significantly.
- The organization changes strategy, priorities, or enterprise risk appetite.

During review, distinguish changes in risk level from changes in appetite. A worsening metric may indicate weak controls or rising risk, not automatically that the unit should relax appetite. To change appetite, consequences, bearing capacity, obligations, and stakeholder impact must be assessed and submitted for approval.

## 9. Threshold breaches and exception handling

When an indicator hits an alert threshold, the unit must verify data, analyze trends, and take early action. When a limit is exceeded, the unit must trigger approved reporting and handling workflows. Depending on severity, actions may include reducing operational scope, adding controls, pausing changes, isolating affected components, remediating root causes, or escalating to authorized levels for decision.

An exception handling workflow should record:

| Content | Questions to answer |
|---|---|
| Breach description | Which indicator or limit was breached, when, and for how long? |
| Scope and impact | Which assets, data, services, customers, or units are affected? |
| Root cause | Why did risk increase or controls fail to meet requirements? |
| Immediate measures | What must be done to limit immediate impact? |
| Treatment plan | Who executes, what resources are needed, and what is the deadline? |
| Acceptance decision | If retaining risk, who holds approval authority and how long is it valid? |
| Monitoring | Who checks progress, closure conditions, and next reporting date? |

Exceptions must have expiration dates, review conditions, and compensating controls where required. Renewals must not occur automatically. If risk cannot be brought back within limits, escalate to authorized levels to consider operational changes, resource allocation, or adjusting how objectives are pursued. Legal obligations and mandatory requirements cannot be waived merely via internal risk acceptance decisions.

## 10. Governance accountabilities in unit-level appetite

Role assignment must match the organization's governance structure. A reference model:

| Role | Responsibilities |
|---|---|
| Executive leadership or authorized board | Approve enterprise direction and appetite; decide issues beyond unit authority |
| Unit leadership | Propose, approve within delegated scope, allocate resources, and hold accountability for appetite compliance |
| Risk owner | Monitor risks, propose treatment, report changes, and submit risk acceptance decisions per authority |
| Asset or process owner | Define protection requirements, criticality, and business impact |
| Risk management / information security function | Guide methodology, aggregate information, challenge assumptions, and monitor execution |
| Operations and control teams | Supply data, execute controls, and report deviations |
| Internal audit | Independently assess design and effectiveness of governance mechanisms per audit plan |

Risk management or information security functions may advise and oversee, yet risk management accountability still rests with leadership and owners within delegated scope. Internal audit must preserve independence and not become an appetite approver or directly operate controls it will later assess.

## 11. Practical example: building appetite for a product development unit

A product development unit aims to release new features frequently to meet customer demand. The unit uses source code repositories, test environments, analytics data, and several third-party services. Schedule pressure tempts the team to shorten testing windows and use real data to reproduce bugs.

**Context and risks:** the unit must balance innovation speed against risks of data exposure, introducing product vulnerabilities, source code loss, or service disruption. The organization requires customer data protection and change controls for critical services.

**Proposed appetite statements:**

- Accept piloting new technologies and features in isolated environments with an accountable person and a rollback plan.
- Accept controlled schedule delay risk when needed to complete security testing or remediate critical findings.
- Hold a very low appetite for placing real customer data into test environments without approval and suitable safeguards.
- Do not accept releasing versions with unresolved critical findings or without a valid exception decision from authorized levels.

**Tracking indicators:** percentage of releases completing security checks; open critical findings at release time; percentage of test environments using approved data; number of emergency changes lacking post-implementation review.

**Scenario handling:** if the team needs real data to reproduce a bug, the data owner and privacy team must assess purpose, scope, and safeguards. Without justification and approval, the team uses synthetic data or organization-approved alternatives. If critical findings remain unresolved, an authorized person must assess impact and decide via the exception process; release pressure alone confers no right to bypass limits.

This example shows unit-level appetite does not eliminate risk from innovation. It defines permitted experimentation zones, control conditions, and reporting boundaries so the unit pursues objectives responsibly.

## 12. Common mistakes

- **Copying enterprise appetite verbatim:** failing to clarify differences in unit objectives, data, and criticality.
- **Using one generic level for all risk types:** losing clarity on where the unit can be flexible versus where strict controls apply.
- **Setting thresholds by intuition:** lacking baseline data, bearing capacity, and approval rationale.
- **Confusing indicators with appetite:** having KRIs does not mean the unit has defined what risk level it is willing to accept.
- **Not specifying breach actions:** reporting metrics without assigned handlers, deadlines, or report recipients.
- **Self-relaxing limits to meet targets:** turning business pressure into an excuse to bypass governance direction and authority.
- **Ignoring cross-unit risks:** assessing isolated tasks without examining cumulative impact and shared dependencies.
- **Letting exceptions drag on:** lacking deadlines, remediation plans, or residual risk reassessment.
- **Failing to update when context changes:** continuing to use old appetite despite changed services, data, suppliers, or obligations.

## 13. Self-check

**Scenario:** A customer care unit wants to adopt a new SaaS platform to shorten response times. The platform may store conversation transcripts and customer identification details. Procurement evaluates suppliers primarily on cost and deployment speed; the IT team is concerned about data storage locations and exportability upon contract termination.

Answer for yourself:

1. Which objectives, assets, and obligations must be examined before building appetite for the customer care unit?
2. Which risk types need separate appetite statements rather than one overall tier?
3. Which indicators can track data protection and supplier dependency?
4. Which units must be consulted, and who holds authority to approve the final decision?
5. If the supplier fails to meet a key requirement, how must the unit handle it before putting the service into use?

An appropriate approach must consider customer data, processing purpose, contract clauses, storage locations, access rights, data export and deletion capability, service continuity, and supplier exit plans. Customer care unit appetite must align with enterprise requirements. Gaps exceeding limits must be escalated to authorized levels for decision prior to deployment.

## Conclusion

Unit-level appetite translates enterprise risk governance direction into criteria suited to each unit's objectives, assets, obligations, and operations. To be usable, appetite must be described by risk category, tied to evidence-based indicators and limits, assign clear authority, and establish mechanisms for handling threshold breaches. Consulting dependent units and reviewing when context changes ensures appetite accurately reflects the level of risk the organization truly accepts.
