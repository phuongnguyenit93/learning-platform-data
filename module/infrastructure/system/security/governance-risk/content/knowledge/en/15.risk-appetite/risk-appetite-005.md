# Appetite by risk type

Risk appetite is the type and level of risk an enterprise is willing to accept or retain in pursuit of its objectives. Risk appetite helps leadership determine what level of uncertainty the enterprise can accept, which areas require caution, which limits must not be crossed, and when decisions must be escalated to authorized levels.

Appetite does not have to be uniform across all risk types. An enterprise may accept higher risk for product experimentation within controlled bounds, while maintaining a very low appetite for loss of customer data confidentiality, critical service disruption, or breaches of mandatory obligations. Therefore, an organization must express appetite by risk category, aligned with objectives, criticality, control capability, and bearing capacity.

In the **SECURITY_GOVERNANCE_RISK** module, defining appetite by risk type connects strategy, assets, impact assessment, response selection, and residual risk monitoring. A useful appetite must be clear enough for owners to make decisions, for the CISO and risk management function to monitor, and for leadership to know when to intervene.

## 1. Why define appetite by risk type?

A single appetite figure for the entire enterprise is usually too coarse. Different risk types vary in nature, impact, and measurement. Strategic risk involves investment and innovation choices; information security risk involves unauthorized access, data loss, or disruption; compliance risk involves legal and contractual obligations; third-party risk involves supplier dependency and control capability.

Without differentiation by type, an organization may:

- apply the same threshold to objectives of differing criticality;
- accept risk in one area without recognizing cascading impacts on other areas;
- use unsuitable metrics, such as treating incident counts as the sole proxy for security risk;
- not know who holds decision authority when a specific risk type exceeds limits;
- prioritize resources by composite scores while overlooking obligations or severe impacts;
- fail to explain why the enterprise accepts certain risks yet enforces strict controls on others.

Appetite by risk type makes trade-offs explicit. For example, an enterprise may accept piloting emerging technology with synthetic data in an isolated environment in exchange for innovation speed. Yet when a pilot processes real personal data or connects to payment systems, conditions and acceptance levels must be much stricter.

## 2. Distinguishing appetite, capacity, tolerance, and limit

These concepts are related but not synonymous. Using terminology accurately avoids turning appetite into an operationally meaningless score.

| Concept | Meaning | Governance question |
|---|---|---|
| Risk capacity | Maximum level of risk an enterprise can absorb before threatening viability, liquidity, obligations, or critical objectives | How much can the enterprise bear while sustaining operations and meeting obligations? |
| Risk appetite | Type and level of risk an enterprise is willing to accept to pursue objectives | What level of risk does the enterprise proactively accept? |
| Risk tolerance | Level of variation around a set objective or acceptable threshold within a defined scope | How much can outcomes deviate from the objective before action is required? |
| Risk limit | Specific operational threshold used to control and trigger action or escalation | At what metric level must risk be reduced or escalated? |

Capacity can be viewed as the upper ceiling, appetite as the proactively selected risk level, and tolerance and limits as specifying variation bounds and action thresholds. Organizations may use terminology slightly differently; definitions must be established within internal governance frameworks.

For example, an enterprise may state a very low appetite for disruption of customer authentication services. Service objectives may set permitted outage durations; limits may establish early alert thresholds before reaching the objective; tolerance may define acceptable variation within a measurement period. Specific values must be grounded in business impact analysis, recovery capability, contracts, and obligations.

## 3. Structure of a risk appetite statement

A good appetite statement expresses governance posture and application rules. Depending on the risk type, content may include:

1. **Risk type:** affected risk category or objective.
2. **Acceptance posture:** very low, low, medium, high, or equivalent qualitative description.
3. **Scope:** covered assets, data, services, units, locations, and third parties.
4. **Conditions:** context or mandatory controls required to accept the risk.
5. **Indicators and limits:** how exposure is tracked, alert thresholds, and escalation thresholds.
6. **Exceptions:** cases requiring separate approval, authorized level, and timeframe.
7. **Accountabilities:** risk owner, monitor, and decision authority.
8. **Review:** cadence and trigger events requiring appetite reassessment.

A statement reading only "low appetite for information security risk" is insufficient to guide action. It must explain what low means in the specific context, what information measures it, and when escalation is required.

### 3.1. Qualitative rating scale

An enterprise can use a qualitative scale such as:

| Level | Reference interpretation | Governance approach |
|---|---|---|
| Very low | Accepts only very limited residual risk; requires strong controls, tight monitoring, and senior approval for exceptions | Prioritize prevention, independent verification, and early escalation |
| Low | Accepts only risks with limited, well-understood impact and reliable mitigation measures | Require clear owner and treatment plan |
| Medium | May accept controlled risk to achieve objectives if within limits and monitored | Balance benefits, costs, and control measures |
| High | May accept significant uncertainty within a defined scope in exchange for innovation or opportunity | Limit scope, pilot, monitor, and maintain a stop plan |
| Very high | Organization proactively accepts major uncertainty in permitted areas | Suitable only for selected strategic activities with clear bounds; never invalidates mandatory obligations |

This scale is meaningful only when each tier is backed by criteria and examples. Do not apply it mechanically across every risk type. For instance, high may fit bounded product experimentation, yet it does not fit intentionally violating data protection obligations.

### 3.2. Qualitative and quantitative expression

Appetite may be expressed qualitatively, via quantitative thresholds, or both. Qualitative suits areas where historical data is lacking or impacts are hard to monetize. Quantitative helps when reliable data exists on outage duration, losses, record counts, exposure levels, or remediation timelines.

Avoid creating false precision with unfounded numbers. Where figures are estimates, record assumptions, confidence ranges, data sources, and accountable persons. A single metric rarely captures the appetite for an entire risk category.

## 4. Appetite across risk categories

An enterprise needs a taxonomy aligned with its business model. The table below is a reference structure for an information security risk governance program.

| Risk category | Example appetite posture | What to monitor |
|---|---|---|
| Strategy and innovation | May accept limited risk when piloting new technologies or models | Pilot scope, approval gates, stop criteria, and emerging risks |
| Information security and cybersecurity | Low or very low for unauthorized access to critical assets | Exposure, critical vulnerabilities, anomalous access, control effectiveness |
| Data confidentiality and privacy | Very low for unauthorized disclosure of sensitive or personal data | Classification, access rights, sharing, encryption, incidents, and notification obligations |
| Data and transaction integrity | Very low for unauthorized changes or data discrepancies affecting decisions/transactions | Change control, reconciliation, logs, and data discrepancies |
| Availability and resilience | Low for disruption of critical services; potentially higher for supporting services | Outage duration, recoverability, drills, and dependencies |
| Compliance and obligations | Unacceptable to intentionally violate obligations; all deviations handled per rules | Obligations due, findings, notifications, exceptions, and remediation |
| Third parties and supply chain | Low for unsubstitutable dependencies on critical services | Concentration, access rights, supplier assurance, and exit plans |
| People and behavior | Low for privilege abuse or intentional control bypass; accepts learning from good-faith reported errors | Privileged rights, training, incident reporting, violations, and separation of duties |
| Technology and architecture | Accepts controlled piloting; low for untested changes in critical environments | Change management, configurations, tech debt, single points of failure, supportability |
| Reputation and trust | Low for events likely to erode customer or partner trust | Complaints, public incidents, service commitments, and stakeholder feedback |

Categories can overlap. A cybersecurity incident may simultaneously create confidentiality, integrity, availability, privacy, compliance, and reputational risks. All relevant impact dimensions must be recorded rather than classifying into one category and ignoring the rest.

## 5. Appetite by information security risk type

### 5.1. Information confidentiality risk

Confidentiality concerns ensuring only authorized people or systems can access information. Risks may arise from compromised accounts, overly broad permissions, misconfigured storage, accidental sharing, inappropriate supplier access, or lost devices.

For sensitive data, personal data, trade secrets, and credentials, enterprises typically set a very low appetite. This can be operationalized via data classification, least privilege, strong authentication, encryption, access monitoring, and sharing controls.

Indicators should examine both exposure and control quality: number of sensitive data stores without owners, percentage of access rights reviewed, privileged accounts lacking strong authentication, unauthorized sharing events, and access revocation time. Confirmed incident count is an outcome metric, yet insufficient alone to reflect all threats.

### 5.2. Information integrity risk

Integrity relates to the accuracy, completeness, and trustworthiness of information. Discrepancies can stem from unauthorized modification, processing errors, manual mistakes, improper data synchronization, or lack of reconciliation.

For decision-making data, customer records, financial transactions, or critical security configurations, appetite is typically very low for unapproved changes and undetected discrepancies. Controls may include separation of duties, change approval, input validation, reconciliation, integrity checks, logging, and recovery procedures.

Indicators may include percentage of approved changes, reconciliation discrepancies, records modified without audit trails, time to detect discrepancies, and verified data recovery rates.

### 5.3. Availability and resilience risk

Availability relates to accessing services and information when needed. Appetite must distinguish critical services from supporting services. An enterprise may tolerate brief outages in a low-criticality internal tool, yet hold low appetite for outages in authentication, payment, customer support, or core operating platforms.

Acceptance levels must be grounded in business impact analysis, service obligations, recovery capability, and technical dependencies. Indicators may include outage duration, actual recovery time, drill pass rates, availability of dependent components, and breaches of recovery targets.

### 5.4. Cybersecurity risk

Cybersecurity risk covers the likelihood of attackers exploiting weaknesses to intrude, gain privileges, disrupt services, or steal data. Appetite is typically low for leaving critical assets exposed to known threats without treatment measures.

Enterprises must track vulnerabilities by severity and exploitability, Internet exposure, patching status, endpoint protection, monitoring, detection time, and response time. A vulnerability with a high technical score that is unexploitable in a specific context may be prioritized differently from an easily exploitable weakness on a critical system. Mandatory remediation obligations must still be respected.

### 5.5. Privacy and personal data risk

Privacy risk can stem from excessive collection, off-purpose use, inappropriate sharing, over-retention, unauthorized access, or failure to fulfill data subject rights. Appetite is typically very low for intentionally processing data outside purpose or violating mandatory obligations.

Indicators may include unassessed processing activities, percentage of data with clear purpose and retention period, overdue data subject requests, suppliers with unassessed data access, and privacy incidents. Coordinate with legal or data protection functions to define specific obligations.

### 5.6. Compliance and contractual risk

Appetite for intentionally violating laws, mandatory regulations, or contractual commitments is typically very low. However, unintentional errors may still occur. Mechanisms are needed for detection, reporting, severity assessment, remediation, and required notifications.

Indicators should track upcoming obligations, unremediated findings, delayed reporting requirements, invalid exceptions, unmet contract clauses, and repeat violations. An organization should not use a "zero appetite" statement to assume violations will never happen; it must define how to react when deviations occur.

### 5.7. Third-party and supplier concentration risk

An enterprise may accept using suppliers to expand capability or reduce cost, yet appetite for unmanaged dependencies in critical services is typically low. Risk rises when multiple services depend on one supplier, one infrastructure region, one identity platform, or one subcontractor.

Indicators may include share of critical services reliant on one supplier, percentage of critical suppliers assessed, overdue third-party access rights, exit-test completion, and supplier replacement lead times. Consider data portability, compatibility, audit rights, and service continuity when relationships end.

### 5.8. People and organizational risk

People risk includes errors, capability gaps, privilege abuse, insider fraud, or process non-compliance. Appetite must distinguish good-faith errors reported early from intentional control circumvention. If every mistake is treated as intentional misconduct, staff may hesitate to report issues and the organization loses learning opportunities.

Enterprises typically set low appetite for privilege abuse, fraud, and intentional control bypass, while encouraging reporting of errors and near misses to improve processes. Indicators may include unowned privileged rights, role-based training rates, near-miss reports, recurring deviations, and permission revocation time upon staff changes.

## 6. Risk appetite matrix by risk type

A matrix helps leadership express enterprise posture and link to indicators. The table below is illustrative, not a universal standard for all organizations.

| Risk type | Reference appetite level | Acceptance conditions | Escalation signals |
|---|---|---|---|
| Strategic/technology experimentation | Medium to high within bounded scope | Isolated environment, appropriate data, approval gates, stop criteria, and clear owner | Pilot exceeds scope, processes unapproved real data, or affects critical services |
| Sensitive data confidentiality | Very low | Least privilege, encryption, authentication, monitoring, and recipient assessment | Unauthorized access, mis-sharing, missing critical controls, or suspected data exposure |
| Critical transaction/data integrity | Very low | Change approval, reconciliation, logs, and verified recovery | Unexplained discrepancies, untraceable data edits, or impacted decisions |
| Critical service disruption | Low | Recovery targets, redundancy, drills, and suitable fallback plans | Exceeds time thresholds, failed drills, or unaddressed single points of failure |
| Mandatory compliance | Very low for intentional violations | Identified obligations, owners, controls, and notification processes | Risk of missing deadlines, confirmed violations, or unmet obligations |
| Critical suppliers | Low for uncontrolled dependencies | Due diligence, contract clauses, monitoring, exit plan, and redundancy | Supplier loses assurance, major incident, or concentration exceeds limits |
| Good-faith operational errors | Medium within monitored bounds | Early reporting, root cause analysis, and improvement actions | Repeat errors, concealment, lack of remediation, or severe impact |

The matrix should be supplemented with quantitative thresholds or concrete criteria per indicator. Do not treat appetite levels as risk scoring outcomes. They represent governance posture against which assessed risk is compared.

## 7. Translating appetite into operational thresholds and indicators

Appetite works only when converted into monitorable limits. For each risk category, define leading indicators, lagging indicators, alert thresholds, escalation thresholds, and corresponding actions.

| Component | Role | Example for availability risk |
|---|---|---|
| Appetite statement | States risk level enterprise is willing to accept | Low appetite for customer authentication service disruption |
| Objective | Defines outcome to protect | Sustain authentication capability within committed service levels |
| Indicator | Tracks exposure or outcomes | Outage duration, authentication errors, supplier availability |
| Early warning threshold | Warns early before breaching limits | Rising error trend or degraded redundancy |
| Limit/tolerance | Approved operational threshold | Maximum outage level per impact analysis and commitments |
| Escalation trigger | Condition requiring higher-level escalation | Risk of breaching recovery targets or supplier losing support capability |
| Response | Action when threshold is hit | Activate failover, coordinate incident, notify leadership, and update customers per procedure |

### 7.1. Combining leading and lagging indicators

Leading indicators reveal conditions that may raise future risk, such as overdue critical vulnerabilities, percentage of unreviewed privileged accounts, or critical suppliers lacking exit plans.

Lagging indicators record events that have already occurred, such as data breach incidents, outage durations, losses, or obligation breaches. Lagging indicators evaluate consequences and program effectiveness, yet typically appear after risk materializes.

Relying solely on lagging indicators causes late reaction. Relying solely on leading indicators may generate excessive alerts without proving actual impact. Combine both and explain their relationship.

### 7.2. Setting thresholds by context

Thresholds must be calibrated to scale, industry, service, data type, obligations, recovery capability, and data quality. Avoid copying thresholds from other enterprises or picking metrics merely because they are easy to measure.

For critical services, thresholds may cover outage duration, recovery time, affected transactions, or loss amount. For data confidentiality, track record scope, data types, accessing parties, detection time, and notification obligations. For suppliers, track dependency share, substitutability, and exit lead time.

Where data is insufficient to set thresholds, use conservative interim thresholds, document assumptions, and set a calibration deadline. Do not delay controls merely for lack of perfect figures.

## 8. Aggregate risk and conflicts across appetite types

A decision may reduce one risk type while increasing another. For example, migrating data to a cloud provider may improve resilience and deployment speed, yet increase dependency, third-party access, and data residency risks. Enabling additional authentication controls may reduce account takeover risk, yet if designed without recovery paths, can increase outage risk.

Therefore, do not evaluate categories independently and conclude overall posture simply by adding scores. Examine:

- interconnected impacts across confidentiality, integrity, availability, privacy, and compliance;
- concentration risk in suppliers, platforms, infrastructure regions, or staff groups;
- likelihood of a single event causing simultaneous consequences;
- shared controls relied upon by multiple services;
- recovery capability and fallback options;
- uncertainty levels and assessment data quality.

When appetites appear to conflict, identify priority objectives and non-negotiable obligations. Leadership may need to accept a trade-off within permitted bounds, documenting rationale, accountable person, conditions, and monitoring methods.

## 9. Process for establishing appetite by risk type

A process can involve eight steps:

~~~mermaid
flowchart TD
    A[Define objectives and context] --> B[Categorize risks]
    B --> C[Assess capacity and obligations]
    C --> D[Propose appetite per category]
    D --> E[Select indicators, tolerance, and limits]
    E --> F[Consult owners and check feasibility]
    F --> G[Approve per authority]
    G --> H[Communicate, monitor, and review]
    H --> B
~~~

### Step 1. Define objectives and context

Clarify strategic objectives, critical services, customers, data, obligations, operating model, and planned changes. Appetite must reflect what the enterprise strives to achieve and what could cause objectives to fail.

### Step 2. Categorize risks

Build a taxonomy suited to the organization. Start with strategic, operational, technology, cybersecurity, data, privacy, compliance, third-party, people, and reputational risks. Avoid creating too many tiny groups that become unmanageable, yet do not merge risks requiring different controls into one bucket.

### Step 3. Determine capacity and obligations

Assess bearable losses, outages, or impacts; review resources, liquidity, recovery capability, customer commitments, and legal obligations. Mandatory obligations must be established as binding constraints that cannot be overridden simply by setting a high appetite.

### Step 4. Propose appetite by category

Risk owners collaborate with the CISO, risk management, and relevant units to propose appetite levels, rationale, conditions, and unacceptable cases. Differentiate clearly between critical and less critical activities.

### Step 5. Select indicators, tolerance, and limits

Define measurement indicators, data sources, alert thresholds, escalation thresholds, and actions. Check whether indicators accurately measure what the appetite describes. Where data is missing, state collection plans and interim measures.

### Step 6. Consult and verify feasibility

Consult business, data, system, legal, compliance, technology, HR, procurement owners, and relevant stakeholders. Verify whether appetite aligns with control capability, resources, and operations. Record disagreements and assumptions.

### Step 7. Approve per authority

Submit appetite statements, limits, and reporting mechanisms to authorized levels. The board or delegated committee typically oversees enterprise-level appetite; executive management translates it into objectives and resources; risk owners apply it operationally.

### Step 8. Communicate, monitor, and review

Communicate appetite to decision-makers and control owners. Monitor indicators, alerts, and risks exceeding limits. Review periodically or when strategy, technology, obligations, incidents, or exposure levels change.

## 10. Roles and responsibilities

| Role | Responsibilities regarding appetite |
|---|---|
| Board of directors/risk committee | Oversee enterprise appetite, review alignment with strategy, and require adjustments when needed |
| Executive management | Propose appetite, convert into priorities and resources, ensure units operate within limits |
| CRO/risk management function | Maintain methodology, taxonomy, aggregate exposure, and monitor thresholds |
| CISO | Advise on appetite for information security risks, propose metrics and controls, report trends and breaches |
| Business/service owner | Determine business impact, propose acceptance within scope, and hold accountability for operational risks |
| System/data owner | Provide asset information, criticality, controls, and exposure levels |
| Legal/compliance | Clarify obligations and non-negotiable limits |
| Internal audit | Independently evaluate design and operation of appetite governance mechanisms |

The CISO does not automatically hold authority to accept every information security risk. The CISO's role typically involves providing specialist perspective, proposing controls, monitoring, and escalation. The authority to accept risk should belong to the person accountable for the affected objective or operation, per the delegation matrix.

## 11. Linking appetite to risk treatment decisions

When evaluating a risk, owners must compare residual risk against corresponding appetite, tolerance, and limits.

| Comparison outcome | Typical treatment path |
|---|---|
| Risk within appetite and conditions met | Maintain controls, monitor indicators, and review on schedule |
| Risk within appetite but trending up or near threshold | Increase monitoring, prepare measures, and notify owner |
| Risk exceeds tolerance or limit | Establish treatment plan, apply interim controls, and escalate per authority |
| Risk exceeds appetite but remains below capacity | Do not accept automatically; mitigate, avoid, share, or submit to authorized level if allowed |
| Risk may exceed capacity or threaten survival objectives | Activate crisis management, senior decisions, and continuity/recovery plans |
| Risk involves mandatory obligations | Handle per obligations and legal/compliance workflow; appetite grants no exemption |

Risk acceptance is a specific decision regarding residual risk, with scope, approver, rationale, timeframe, and conditions. Appetite is an overarching governance posture; it does not replace case-by-case risk acceptance records.

## 12. Example: establishing appetite for an online service platform

An enterprise provides an online service portal for customers. The platform processes personal data, authenticates users, receives requests, and integrates with cloud providers. Leadership wants to accelerate feature launches while maintaining customer trust and service delivery capability.

### 12.1. Context and objectives

Primary objectives include protecting customer data, sustaining authentication and support services, ensuring record accuracy, meeting obligations, and enabling controlled innovation. Critical assets include customer data, identity systems, service portals, logs, and supplier integrations.

### 12.2. Proposed appetite

| Risk category | Proposed appetite | Conditions and application |
|---|---|---|
| Product innovation | Medium | Bounded pilots, security testing, data assessment, and stop criteria before broad rollout |
| Customer data confidentiality | Very low | Least privilege, encryption, access monitoring, and recipient assessment |
| Customer record integrity | Very low | Change approval, logs, reconciliation, and recovery capability |
| Authentication availability | Low | Redundancy, recovery targets, drills, and dependency monitoring |
| Personal data compliance | Very low for intentional violations | Defined purpose, legal basis, retention periods, and rights fulfillment workflow |
| Cloud providers | Low for concentration without fallback | Periodic assessment, contract clauses, backup/exit plans, and resilience checks |
| Good-faith operational errors | Medium in controlled environment | Encourage reporting, root cause analysis, and remediation; zero tolerance for concealment or abuse |

### 12.3. Translating into indicators and limits

The enterprise selects indicators per category: percentage of privileged accounts meeting authentication standards, unowned sensitive data stores, authentication outage duration, recovery test target achievement, overdue supplier exceptions, and unassessed data processing activities.

Specific thresholds are derived from business impact analysis, operational data, obligations, and control capability. When an indicator reaches an alert threshold, the owner increases monitoring and prepares plans. When limits are breached or major events occur, the CISO and risk owner escalate to executive management per procedure. If decisions impact enterprise-level appetite or fall under board authority, the issue is submitted to the governing body.

### 12.4. Trade-offs when launching a new feature

A new feature requires access to customer data to personalize experiences. Innovation appetite permits bounded experimentation, yet confidentiality and privacy appetites remain very low. Therefore, the enterprise may permit testing with synthetic or appropriately anonymized data, assessing access rights and purpose before scaling. If real data is needed, assessments and approvals must be completed per applicable requirements.

This example shows appetite is not one uniform level for every decision. An organization can accept rapid experimentation in one dimension while enforcing tight controls on another dimension of the same activity.

## 13. Reviewing and adjusting appetite

Approved appetite should not remain static if context has changed. Periodic reviews and reviews triggered by significant events are needed:

- strategy, business model, or growth rates change;
- the enterprise launches services, processes new data types, or deploys new technologies;
- major incidents occur or the threat landscape shifts significantly;
- legal, contractual, or customer requirements change;
- control capability, budget, or recovery capability declines;
- concentration risk in suppliers or shared components grows;
- multiple limits are hit, exceptions persist, or deviations recur;
- drill results show recovery targets are unfeasible.

When adjusting appetite, document new data and assumptions, impacts on limits, indicators, policies, treatment plans, and active risk acceptance decisions. Appetite changes must follow proper authority approval; owners must not raise thresholds merely to legitimize limit breaches.

## 14. Reporting appetite to leadership

Appetite reporting must help leadership answer three questions: what level of risk is the enterprise accepting, where does actual risk stand, and what decisions are needed.

A useful report may include:

- appetite statements by risk category and changes from the prior period;
- current risk levels vs. appetite, tolerance, and limits;
- leading indicators, lagging indicators, and trends;
- risks exceeding thresholds, exceptions, overdue items, and owners;
- concentration risks or cross-category correlations;
- incidents, audit findings, and impact on objectives;
- decisions, resources, or escalations needed from leadership;
- assumptions, data limitations, and review plans.

The board typically needs summarized insight on critical risks and appetite alignment. Executive management needs finer detail on resources, owners, and treatment plans. Risk owners need granular data to manage controls and daily actions.

Do not report only green, yellow, or red statuses without stating root causes, confidence levels, and required decisions. A green indicator may mask incomplete data; a red indicator may represent an early alert already well controlled. Context must be explained.

## 15. Common mistakes when defining appetite by risk type

- **Using one generic appetite enterprise-wide:** fails to distinguish sensitive data, critical services, and pilots. Categorize by nature and objective.
- **Confusing appetite with risk scores:** treating current assessment scores as what the organization is willing to accept. Separate governance posture from assessment outcomes.
- **Failing to distinguish capacity, tolerance, and limits:** levels do not know which threshold is an alert and which requires escalation. Define each concept clearly.
- **Using qualitative terms without criteria:** "low" or "high" gets interpreted differently across units. Provide descriptions, indicators, and examples.
- **Setting high appetite to legitimize current risk:** shifting posture simply because controls are insufficient. Conduct independent assessment and seek proper authority approval.
- **Ignoring mandatory obligations:** assuming appetite can permit failing legal or contractual requirements. Obligations must be treated as binding constraints.
- **Overlooking interconnected risks:** optimizing individual categories while ignoring shared dependencies or cascading impacts. Aggregate by service and enterprise.
- **Using only lagging indicators:** reacting only after incidents occur. Supplement with leading indicators.
- **Not tying appetite to action:** thresholds exist without defining alert recipients, timelines, or measures. Link to workflows and authority matrices.
- **Failing to review when context changes:** appetite becomes outdated. Establish review triggers and preserve decision history.

## 16. Questions to test an appetite statement

Before approving or reviewing appetite by risk type, leadership and owners can check:

1. Is the risk category clearly linked to business objectives and context?
2. Does appetite differentiate among assets, data, and services of varying criticality?
3. Are capacity, appetite, tolerance, and limits defined consistently?
4. Does the appetite level align with legal, contractual, and customer commitments?
5. Are acceptance conditions and prohibited cases clear?
6. Do indicators accurately measure the right risk type with reliable data sources?
7. Do alert thresholds, limits, and escalations have designated recipients and concrete actions?
8. Have aggregate, concentration, and shared dependency risks been examined?
9. Are owners, monitors, and acceptance authorities identified?
10. Are review schedules and adjustment triggers defined?

If these questions cannot be answered, the appetite statement may lack clarity for practical decisions. Supplement definitions, data, thresholds, or accountabilities before rollout.

## Conclusion

Appetite by risk type helps an enterprise clearly articulate which areas permit greater uncertainty, which require strict control, and which conditions trigger action or escalation. To hold operational value, appetite must tie to objectives, risk taxonomy, capacity, tolerance, limits, indicators, accountabilities, and mandatory obligations. When approved under proper authority, communicated to owners, and reviewed upon changes, appetite becomes a consistent basis for decisions, resource allocation, and residual risk tracking.
