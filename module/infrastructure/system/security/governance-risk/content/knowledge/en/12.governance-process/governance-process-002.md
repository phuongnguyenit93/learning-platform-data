# Risk Assessment Process

An organization cannot manage risk effectively merely by listing threats or logging technical weaknesses. A useful assessment must clarify which objectives could be affected, which scenarios could occur, what their likelihood and consequences are, how current controls affect them, and who must decide on the next actions. The **risk assessment process** provides a structured approach to turn that information into a basis for prioritization and decision-making.

In information security, risk assessment helps an organization understand the likelihood that information, systems, services, or operations could be affected by incidents such as unauthorized access, data loss, improper modification, or disruption. Results support selecting protective measures, allocating resources, accepting residual risk, and demonstrating accountability to leadership, customers, partners, or auditors.

In the **SECURITY_GOVERNANCE_RISK** module, this process connects asset identification, risk appetite definition, impact assessment, response selection, and residual risk tracking. A sound assessment requires a clear scope, consistent criteria, verifiable evidence, accountable owners, and a review schedule.

## 1. What is risk assessment?

**Risk** is the effect of uncertainty on objectives. In information security governance, organizations typically focus on adverse effects such as information disclosure, unauthorized data modification, service unavailability, loss of traceability, or breaches of legal and contractual obligations.

**Risk assessment** is the overall process comprising risk identification, risk analysis, and risk evaluation against defined criteria. This process helps the organization understand what might happen, why, what the consequences could be, how significant the risk is, and how treatment should be prioritized.

The three core activities are sequential and interconnected:

| Activity | Core question | Output |
|---|---|---|
| Risk identification | What could happen, to which asset or objective, and from what cause? | A clearly described list of risk scenarios |
| Risk analysis | What are the likelihood, consequences, and effectiveness of current controls? | An understanding of risk level and uncertainty |
| Risk evaluation | Is the risk level acceptable, and how should it be prioritized or escalated? | Decision to retain, treat, escalate, or analyze further |

In practice, the phrase "risk assessment" is sometimes used to refer strictly to the three activities above, and sometimes used more broadly to mean the entire risk management process. To avoid confusion, this lesson uses "risk assessment" for identification, analysis, and evaluation, and "risk treatment" for subsequent decisions and control implementation. Both parts are tightly linked within the governance cycle.

Risk assessment does not aim to predict every incident with precision. Its goal is to produce judgements reliable enough to select actions aligned with the organization's objectives, risk appetite, and resources.

## 2. Distinguishing risk assessment from related activities

Several activities provide inputs to risk assessment but do not replace the full process:

- **Vulnerability scanning:** detects technical weaknesses in scanned assets. Findings must be placed in the context of the asset, exploitability, controls, and consequences to become meaningful risk scenarios.
- **Penetration testing:** tests the exploitability of specific weaknesses within a defined scope and point in time. Results do not represent all threats or all operating conditions.
- **Business impact analysis (BIA):** focuses on the consequences of operational disruption over time and the dependencies that must be maintained. BIA is a critical input for assessing availability and recovery risks.
- **Compliance assessment:** determines the degree of adherence to legal, contractual, or policy requirements. A non-compliance finding may be a cause, condition, or consequence of risk, but requires further analysis to understand its effect on objectives.
- **Incident management:** focuses on detecting, responding to, and recovering from events that have already occurred. Incident information is vital data for updating risk assessments.

For example, a scan report shows a server has a critical vulnerability. That information alone does not tell the organization's risk level. One must determine what data the server holds, whether it connects to external networks, whether the vulnerability can be exploited under actual conditions, which controls protect the system, and the consequences if compromised.

## 3. Principles of a sound assessment process

The process must be designed to support decisions, not merely generate scores or paperwork. The following principles help keep results useful and defensible upon review:

- **Tied to objectives:** every risk must point to the objective, service, asset, or obligation that could be affected.
- **Context-appropriate:** methodology and level of detail must be commensurate with scale, criticality, data types, and operating environment.
- **Involves the right roles:** asset owners, risk owners, operators, information security specialists, and stakeholders contribute relevant information.
- **Evidence-based:** uses data, records, observations, and expert judgement with clear provenance; distinguishes facts from assumptions.
- **Consistent yet not mechanical:** criteria must be defined for comparison while allowing scenario-specific nuances to be captured.
- **Considers uncertainty:** explicitly states data limitations, assumptions, scope, and confidence level in results.
- **Actionable:** outputs must lead to decisions, accountable owners, deadlines, and tracking methods.
- **Kept current:** re-assessed when assets, systems, vendors, threats, or objectives change.

Scores must not create an illusion of false precision. A result of "12/25" means little if the organization has not defined scoring criteria, reference timeframes, impacts, and underlying assumptions.

## 4. Establishing context, scope, and criteria

Before identifying scenarios, clearly define which decision the assessment supports and where its boundaries lie. If scope is unclear, the assessment team may miss critical dependencies or expand until completion becomes impossible.

### Defining assessment purpose and rationale

Reasons may include:

- Onboarding a new system, application, or service into operation.
- Major architectural changes, system integrations, or cloud data migrations.
- Periodic review of a critical asset or process.
- Evaluating vendors, partners, or outsourcing activities.
- Responding to an incident, audit finding, or newly discovered vulnerability.
- Meeting legal, contractual, or executive requirements.
- Reviewing an exception or residual risk acceptance.

The objective should describe the decision to be supported. For example: "Assess the information security risks of the payment gateway prior to expanding into a new market, in order to identify measures that must be completed before launch."

### Defining scope

Scope must specify:

- Business units, services, processes, or projects under assessment.
- Relevant assets, data, systems, and environments.
- Locations, infrastructure regions, vendors, and external connections.
- Timeframe and operating states considered.
- Boundaries of responsibility between the organization and third parties.
- Out-of-scope items and rationale for exclusion.

Scope is more than a list of servers. It must consider people, processes, identities, endpoints, data, networks, cloud services, vendors, and supporting components. An application may depend on an identity service, payment gateway, logging platform, or backup system; omitting these dependencies leaves the assessment lacking context.

### Understanding internal and external context

Internal context includes objectives, governance structure, culture, policies, workforce capabilities, processes, technology, budget, and risk tolerance. External context includes legal requirements, contracts, customers, competitors, threat landscape, vendors, economic conditions, and technological shifts.

These factors influence both likelihood and impact. A system processing sensitive data may carry high impact even with a small record count; a service unlikely to be targeted directly may still carry significant risk due to reliance on a single vendor.

### Defining risk criteria

**Risk criteria** are the terms of reference used to evaluate risk significance and decide treatment actions. Criteria must be agreed upon prior to scoring and may include:

- Likelihood scales and reference time horizons.
- Impact scales across relevant dimensions.
- Rules for determining risk ratings and priority levels.
- Acceptance thresholds, approval thresholds, or escalation triggers.
- Mandatory requirements from laws, contracts, and policies.
- Level of evidence required to conclude a control is effective.

Criteria must reflect the **risk appetite** and **risk tolerance** established by authorized leadership. For instance, an organization might tolerate limited disruption to an internal tool but have zero tolerance for unauthorized access to sensitive personal data. Interpretation rules and decision authorities must be stated clearly for each decision type.

## 5. Identifying assets and protection objectives

Assets are anything of value or necessary for the organization's operations and objectives. In information security, assets may include:

- Customer data, HR data, financial records, intellectual property, and credentials.
- Applications, databases, servers, endpoints, and network infrastructure.
- Accounts, encryption keys, certificates, tokens, and identity management systems.
- Business processes, digital services, payment capabilities, and support channels.
- Key personnel, operational knowledge, and vendor relationships.

Each critical asset should have an assigned owner or custodian, intended purpose, classification level, storage location, users, dependencies, and protection requirements. Asset identification clarifies the consequences if an asset is disclosed, altered, lost, or unavailable.

Not all assets require the same level of protection. The organization should prioritize based on value to objectives, sensitivity, obligations, replaceability, and disruption impact. Dependent assets must also be considered: a service might not store sensitive data itself, yet serve as the access control point for multiple critical systems.

## 6. Identifying risk scenarios

Risk identification determines what can happen, why, where, to which asset, and affecting which objective. Scenarios must be specific enough for analysis without turning into a granular vulnerability investigation report.

### Components of a risk scenario

An information security scenario typically examines:

1. **Asset or objective:** information, system, service, or operation requiring protection.
2. **Threat:** actor or event capable of causing harm, such as an attacker, malware, human error, natural disaster, or vendor outage.
3. **Vulnerability or exposure condition:** technical flaw, overly broad privileges, missing process check, single point of failure, or insufficient recovery capability.
4. **Risk event:** what may occur, such as account compromise, unauthorized data exfiltration, transaction tampering, or service outage.
5. **Consequence:** impact on confidentiality, integrity, availability, legal standing, finances, customers, reputation, or other objectives.

A statement template can be used:

> Due to **[actor or condition]**, **[event]** may occur to **[asset/process]**, resulting in **[consequence to objective]**.

Example: "Because vendor administrative accounts are not protected with strong authentication and access is not time-bound, an account may be compromised to access the customer management system, resulting in unauthorized viewing or export of personal data."

This statement helps the assessment team identify conditions enabling the event, impacted assets, and consequences to evaluate. The team can then analyze exploitability, existing controls, and impact severity.

### Sources for risk identification

Information may come from:

- Asset inventories, architecture diagrams, data flows, and dependency maps.
- Interviews with asset owners, operators, users, and subject-matter experts.
- Vulnerability scan reports, penetration tests, and configuration reviews.
- Logs, alerts, incidents, complaints, and post-incident lessons learned.
- Audit findings, self-assessments, vendor assessments, and compliance checks.
- Changes in technology, processes, staffing, markets, and the threat landscape.
- Hypothetical scenarios or tabletop exercises such as power loss, ransomware, data breach, and vendor disruption.

Both top-down and bottom-up perspectives should be combined. The top-down view starts from business objectives and consequences; the bottom-up view examines assets, weaknesses, configurations, and technical events. Combining both prevents missing business risks or generating lists of vulnerabilities detached from objectives.

## 7. Analyzing likelihood and impact

Once scenarios are identified, the team determines the risk level. Analysis must examine the likelihood of the event occurring within a specific timeframe and the consequences if it does.

### Assessing likelihood

Likelihood can be evaluated based on:

- Prevalence and capability of threat actors.
- Asset exposure and accessibility.
- Practical exploitability of the weakness under real conditions.
- Incident history, industry data, and relevant threat intelligence.
- Effectiveness of preventive controls and detection capabilities.
- Operational frequency, user count, and rate of system change.

Qualitative scales may use levels such as rare, unlikely, possible, likely, and almost certain. Each level needs a concrete description and reference timeframe. "Possible within one year" and "possible within ten years" should not receive the same score.

Where reliable data exists, organizations may use historical frequencies or quantitative models. However, rare events, rapidly changing environments, or events never previously experienced in the organization often have limited data. Having no past incidents does not prove that likelihood is zero.

### Assessing impact

Impact must be evaluated across multiple dimensions depending on context:

- **Operational:** outage duration, processing capacity, service degradation, and recovery capability.
- **Financial:** direct losses, investigation costs, remediation, compensation, and lost revenue.
- **Legal and compliance:** breaches of data protection, incident reporting, contractual, or industry obligations.
- **Customers and partners:** harm to rights, transactions, service quality, and trust.
- **Reputation:** degree of public exposure, breadth of impact, and time needed to rebuild trust.
- **People:** safety, privacy, and ability to perform work.
- **Strategic:** effects on long-term goals, expansion plans, or competitiveness.

Analysis must not count only system repair costs. An incident can cause severe impact due to sensitive data exposure even when technical recovery is fast. Conversely, a prolonged technical outage can cause severe operational losses even if no data is disclosed.

### Reviewing current controls

Analysis must identify existing controls and how much they alter likelihood or impact. Controls may include policies, processes, technical configurations, segregation of duties, training, monitoring, backups, or vendor agreements.

One must not assume that a control documented on paper is actually operating. Distinguish among:

- **Design:** is the control suitable to address the scenario?
- **Implementation:** has the control been applied across the full intended scope?
- **Operation:** does the control operate consistently and undergo monitoring?
- **Evidence:** is there data or records proving its effectiveness?

If a control lacks evidence or covers only part of the assets, assumptions and limitations must be explicitly noted. A well-designed control that is not operated may fail to reduce risk as expected.

## 8. Inherent risk, current risk, and residual risk

These terms clarify risk levels before and after considering controls. Organizations must define their usage consistently within their methodology.

- **Inherent risk:** the risk level of a scenario before accounting for the mitigating effect of controls.
- **Current risk:** the risk level under current operating conditions, considering controls that actually exist and operate. Some organizations use this term interchangeably with residual risk at the time of assessment.
- **Residual risk:** the risk level remaining after implemented controls or treatment measures have been accounted for.

For example, the inherent risk of an administrative account takeover may be high due to broad privileges and severe impact. MFA, session management, least privilege, and monitoring may reduce likelihood or impact. The risk that remains after these controls is assessed as residual risk.

Control points should not be arbitrarily subtracted from risk scores. The assessment must explain which component of the scenario the control addresses, what evidence supports its effectiveness, and what uncontrolled conditions remain.

## 9. Qualitative, semi-quantitative, and quantitative methods

Organizations may select methods based on criticality, complexity, and data availability.

| Method | Execution | Advantages | Limitations |
|---|---|---|---|
| Qualitative | Uses descriptors such as low, medium, high or rare, possible, likely | Easy to communicate; suited when data is limited | Relies on judgement; requires clear scale definitions |
| Semi-quantitative | Assigns scores to likelihood and impact using matrices or ranking rules | Supports comparing and prioritizing multiple scenarios | Scores may imply greater precision than underlying data supports |
| Quantitative | Estimates frequency and loss using metrics, models, or probabilistic analysis | Supports cost-benefit and resource allocation decisions | Requires data, assumptions, and modeling capability; outputs can be highly sensitive to inputs |

### Likelihood and impact matrix

A 5 × 5 matrix can support ranking. The illustrative example below uses scores 1 to 5 for likelihood and impact; the organization must define its own criteria, thresholds, and handling rules.

| Likelihood \ Impact | 1 – Negligible | 2 – Minor | 3 – Moderate | 4 – Major | 5 – Severe |
|---|---:|---:|---:|---:|---:|
| 5 – Almost certain | 5 | 10 | 15 | 20 | 25 |
| 4 – Likely | 4 | 8 | 12 | 16 | 20 |
| 3 – Possible | 3 | 6 | 9 | 12 | 15 |
| 2 – Unlikely | 2 | 4 | 6 | 8 | 10 |
| 1 – Rare | 1 | 2 | 3 | 4 | 5 |

When multiplying scores, the organization can define low, medium, high, and critical bands. However, identical scores can result from very different combinations. A risk with severe impact but low likelihood may still require senior reporting due to legal obligations or unacceptable consequences. Therefore, a matrix is a discussion aid, not an automated decision-maker.

### Quantitative approach

Where data is available, a simple model can estimate expected loss:

\[
\text{Expected Loss} = \text{Expected Event Frequency} \times \text{Average Loss per Event}
\]

For example, if an organization estimates a certain incident type could occur on average 0.2 times per year with an average loss of 500 million VND per event, the modeled expected loss is 100 million VND per year. This is an expected value based on assumptions, not a forecast that exactly that amount will be lost every year. Models must state data sources, scope, variance, and hard-to-quantify losses such as reputation or customer harm.

## 10. Evaluating risk against criteria and prioritizing treatment

After analysis, the team compares the risk level against agreed criteria. The objective is to determine which risks can be retained, which require treatment, which must be escalated, and which require further information.

Evaluation must consider:

- Current or residual risk relative to risk appetite and tolerance thresholds.
- Applicable legal, contractual, or mandatory requirements.
- Urgency and how soon impact could materialize.
- Uncertainty level and quality of evidence.
- Interrelationships or dependencies among risks.
- Practical feasibility of accepting, mitigating, or transferring the risk.

A medium-scored risk may still require priority if it affects a strict legal obligation or essential service. A high-scored risk with treatment measures already underway must still be tracked until evidence confirms the risk has decreased.

Evaluation outputs must record decisions and rationale. If data is insufficient, additional analysis, technical testing, or specialist input may be requested. Risks must not be automatically rated low merely because information is lacking.

## 11. Risk treatment after assessment

Assessment provides the basis for treatment decisions. Typical options include:

- **Risk avoidance:** stopping or changing the risk-creating activity when the risk cannot be brought to an acceptable level or benefits do not justify it.
- **Risk mitigation:** implementing or improving controls to reduce likelihood, impact, or both.
- **Risk sharing/transfer:** allocating part of the loss or responsibility through contracts, insurance, or agreements with another party. This does not automatically remove the organization's own accountability.
- **Risk acceptance:** retaining the risk after an authorized role understands the residual risk level, rationale, and monitoring conditions.

A treatment plan must contain:

1. The risk and target objective.
2. Selected measures or changes.
3. Accountable owner and approver.
4. Resources, dependencies, and deadlines.
5. Completion criteria and evidence to be collected.
6. Expected post-treatment risk level and re-assessment approach.

Not all risks are reduced through technology. Some cases require changing processes, contracts, permissions, data retention practices, operational workflows, or discontinuing an activity. Measures must address the root cause and be sustainable.

### Risk acceptance

Risk acceptance must be executed by an authorized role according to approved appetite, thresholds, and delegation. The acceptance record must specify the scenario, residual risk level, rationale, alternatives considered, approver, duration, and re-evaluation conditions. The risk owner must monitor conditions and report when context changes.

Information security or risk management functions can advise, challenge assumptions, and monitor, but do not inherently make acceptance decisions on behalf of authorized leadership. Internal audit independently evaluates the process and evidence and does not assume risk management responsibility for executive management.

## 12. Communication, consultation, and recording results

Risk assessment requires participation from those who understand operations and those with technical expertise. Asset owners understand value, data, and dependencies; technical teams understand architecture and controls; legal understands obligations; risk management supports methodology; leadership decides priorities and acceptance within delegated authority.

Consultation should occur throughout the process, especially when defining scope, criteria, scenarios, and impacts. When stakeholders hold differing assessments, record the rationale, evidence, and the person accountable for the final decision. Disagreements should not be masked by averaging scores.

### Risk assessment record

A risk record or risk register may contain the following fields:

| Field | Content |
|---|---|
| Risk ID | Unique identifier for tracking |
| Objective/asset | Affected operation, data, system, or obligation |
| Risk statement | Cause/condition, event, and consequence |
| Threat and vulnerability | Actor, event source, and exposed condition |
| Current controls | Existing measures, scope, and evidence of effectiveness |
| Likelihood and impact | Rating, timeframe, and rationale |
| Risk level | Analysis result per agreed methodology |
| Inherent/residual risk | Levels before and after accounting for controls or treatment |
| Risk owner | Person accountable for tracking and proposing treatment |
| Decision and actions | Avoid, mitigate, share, or accept; corresponding plan |
| Approver | Authorized role for the decision or exception |
| Deadline and status | Completion milestones, treatment status, and review date |
| Evidence and assumptions | Data sources, limitations, confidence level, and supporting documents |

The record must be clear enough for others to understand why the risk received that rating and what decision was made. Scores alone should not be stored without scenarios, impacts, controls, owners, and evidence.

## 13. Monitoring and reviewing assessments

Risks evolve over time. An assessment can become outdated when assets change, new data is collected, access expands, vendors change, new vulnerabilities emerge, or controls stop operating.

The organization must define review frequency based on criticality and pace of change. Beyond periodic reviews, re-assessment must occur upon trigger events such as:

- A new system, application, or service entering operation.
- Major changes to architecture, connectivity, data, or access rights.
- Discovery of critical vulnerabilities or shifts in the threat landscape.
- Incidents, signs of compromise, or control failures.
- Critical vendors changing, experiencing incidents, or altering service terms.
- Changes in legal requirements, contracts, or risk appetite.
- Completion of treatment actions requiring verification of residual risk.

Risk owners track indicators, events, and actions. The risk management function aggregates trends, threshold breaches, and overdue exceptions. Leadership reviews the information to adjust priorities, budgets, or acceptance decisions. Internal audit may independently evaluate process suitability and record reliability.

## 14. Overall risk assessment process

The process can be organized into interconnected steps as follows:

```mermaid
flowchart TD
    A[Establish objectives, context, scope, and criteria] --> B[Identify assets and dependencies]
    B --> C[Identify risk scenarios]
    C --> D[Analyze likelihood, impact, and controls]
    D --> E[Evaluate against appetite and thresholds]
    E --> F{Is the risk level acceptable?}
    F -->|Yes| G[Record decision and monitoring conditions]
    F -->|No| H[Create and approve treatment plan]
    H --> I[Implement measures]
    I --> J[Assess residual risk]
    J --> G
    G --> K[Monitor, consult, and review]
    K --> C
```

Communication, consultation, and evidence recording occur continuously, not only at the final step. When new information alters assumptions, the assessment team can return to identification or analysis. If risk exceeds thresholds, the issue must be escalated to the proper authority rather than waiting for the next scheduled cycle.

## 15. Practical example: assessing customer data leakage risk

Suppose an online service provider stores customer identifiers, contact addresses, and transaction histories. A technical support vendor is granted remote access to the operational environment.

### Step 1: Establish context and scope

The objective is to determine whether the vendor's access conditions are appropriate prior to contract renewal. Scope includes the customer management system, support accounts, remote connectivity, access logs, contract clauses, and access provisioning/revocation processes.

Criteria are defined based on data sensitivity, information protection obligations, risk appetite, and the organization's access control requirements. Unauthorized access to customer data is treated as a risk requiring escalation if it exceeds approved thresholds.

### Step 2: Identify scenarios

The scenario is described as: "Because vendor support accounts have broad access privileges, use insufficiently protected credentials, and lack clear time limits, an account could be compromised or misused, leading to unauthorized viewing or export of customer data."

Relevant assets are customer data, the customer management system, and service delivery capability. Exposure conditions include broad privileges, weak authentication, and incomplete monitoring.

### Step 3: Analyze

The assessment team examines account exposure, authentication methods, access history, privilege scope, monitoring mechanisms, contractual terms, and detection capability. Impact is assessed by data volume and sensitivity, notification obligations, investigation costs, customer impact, and reputation.

Suppose the organization uses its agreed qualitative scale and rates likelihood as "possible" and impact as "severe." Current controls consist only of account approval and basic login logs; MFA is not enforced, privileges are not time-bound, and alerts are not consistently monitored. The team records its rationale and data limitations to avoid treating this judgement as an exact measurement.

### Step 4: Evaluate and decide

The risk level is compared against approved thresholds. Because impact could be severe and current controls are insufficient, the risk owner recommends against maintaining broad access under the current configuration. The organization requires strong authentication, named individual accounts, least privilege, per-ticket support approval, and time limits.

### Step 5: Treat and re-assess

The vendor and operations team implement the changes; the asset owner confirms privilege scope; information security verifies configurations and monitoring. After implementation, the team re-assesses likelihood and impact using new evidence. Residual risk is recorded and submitted to the authorized level for acceptance if within limits.

### Step 6: Monitor

The organization tracks the count of third-party accounts, MFA adoption rate, overdue privileges, revocation time after support completion, anomalous access alerts, and review results. When the contract changes or an incident occurs, the assessment is reopened.

This example shows that risk assessment connects assets, scenarios, evidence, and decisions. Implementing controls completes only part of the work; the organization must still verify effectiveness and monitor residual risk.

## 16. Common mistakes

- **Listing threats only:** labels like "malware," "hackers," or "user error" do not describe the asset, event, and consequence. Specific scenarios must be built.
- **Equating vulnerabilities with risks:** a vulnerability is an exploitable condition; risk level also depends on exposure, controls, and impact.
- **Assessing without objectives:** scores disconnected from operations or obligations make it hard to determine true priority.
- **Using the same scale for all assets:** impacts on personal data, payment services, and internal tools can vary drastically.
- **Scoring purely by gut feel:** evidence, assumptions, participants, and uncertainty levels must be explicitly documented.
- **Assuming paper controls are operating:** design, implementation, operation, and evidence must all be verified.
- **Ignoring external dependencies:** vendors, identity services, networks, and shared platforms can create concentration risk.
- **Treating total scores as automated decisions:** mandatory obligations, severe impacts, or risk appetite may require escalation even when scores are moderate.
- **Accepting risk without proper authority:** risk owners and approval levels must align with thresholds.
- **Failing to update after changes:** stale assessments may no longer reflect current architecture, data, controls, or threat landscape.

## 17. Roles and responsibilities in the process

The process must clarify who provides information, who assesses, who decides, and who monitors. A common assignment structure includes:

| Role | Responsibility in risk assessment |
|---|---|
| Asset owner | Determines asset value, classification, protection requirements, and impact if affected |
| Risk owner | Accountable for risk scenarios, assessment, treatment proposals, and monitoring residual risk |
| Operations unit | Provides system details, controls, incidents, and operational evidence |
| Information security function | Supports methodology, technical analysis, control advice, and assumption challenging |
| Risk management function | Maintains criteria, guidance, aggregation, and risk register reporting |
| Legal/compliance/privacy | Clarifies obligations, legal impacts, and notification requirements |
| Leadership or authorized level | Approves risk appetite, prioritizes resources, and accepts risk within delegated scope |
| Internal audit | Independently assesses the design and effectiveness of the risk governance process |

One person may hold multiple roles in smaller organizations, but conflicts must be avoided where a proposer both self-approves and self-verifies control effectiveness. Decisions exceeding authority must be escalated. Internal audit does not perform assessments or manage actions on behalf of risk owners.

## 18. Evidence and process monitoring metrics

To keep the process auditable, the organization must retain records of scope, criteria, participants, scenarios, analysis, decisions, and actions. Evidence may include:

- Documentation establishing context, scope, objectives, and assessment criteria.
- Asset inventories, data flow diagrams, and dependency maps.
- Risk statements, assumptions, data sources, and analysis results.
- Evidence of current controls such as configurations, logs, test results, and procedures.
- Consultation minutes, dissenting views, and approvals.
- Risk register, treatment decisions, and risk acceptance records.
- Action plans, accountable owners, deadlines, and completion evidence.
- Re-assessment results, residual risk, and change history.

Metrics supporting oversight include:

| Metric | Meaning |
|---|---|
| Percentage of critical assets with valid risk assessments | Assessment coverage across critical assets |
| Percentage of risks with assigned owners | Clarity of accountability |
| Percentage of assessments with complete scope, criteria, and evidence | Record quality and auditability |
| Number of risks exceeding thresholds without treatment plans | Gaps requiring escalation and prioritization |
| Number of overdue risk acceptance reviews | Risks potentially retained without current justification |
| Percentage of treatment actions completed on time | Progress in addressing approved gaps |
| Percentage of assessments updated after trigger events | Responsiveness to environmental changes |
| Number of repeat audit findings related to risk assessment | Indicator of unaddressed root causes in the process |

Each metric needs a definition, data source, frequency, owner, and action threshold. A high assessment completion rate does not prove risks are well managed; scenario quality, evidence reliability, and handling of above-threshold risks must also be examined.

## 19. Applying the process in practice

When the organization needs to assess a system, service, or activity, the following practical sequence can be used:

1. **Define the decision to support:** state the assessment rationale and required output.
2. **Lock scope and criteria:** establish objectives, assets, systems, timeframes, risk appetite, and risk thresholds.
3. **Gather context and evidence:** interview appropriate roles and inspect records, technical data, and dependencies.
4. **Write risk scenarios:** describe conditions, events, assets, and consequences.
5. **Analyze likelihood, impact, and controls:** document scales, reference timeframes, assumptions, and confidence levels.
6. **Evaluate and prioritize:** compare against criteria, identify threshold breaches, and determine escalation needs.
7. **Decide treatment:** choose response option, accountable owner, resources, and deadlines.
8. **Record and communicate:** update the risk register, decisions, evidence, and stakeholder views.
9. **Assess residual risk:** verify post-treatment controls and submit for authorized acceptance where appropriate.
10. **Monitor and review:** track indicators, trigger events, and changes in objectives or environment.

A risk assessment process adds value when decision-makers clearly understand what could happen, how severe the impact is, the basis for judgements, and available action choices. When criteria are consistent, accountability is clear, and evidence is maintained, the organization can prioritize resources by risk, monitor residual risk, and demonstrate governance decisions transparently.
