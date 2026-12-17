# Audit Risk Assessment

## Introduction: internal audit must choose the right areas to create value

An organization is expanding digital services, migrating multiple systems to the cloud, and onboarding additional vendors to process customer data. The internal audit department only has resources to perform a limited number of audits per year. If planning simply repeats last year's list or divides audits evenly across units, changes that heavily affect organizational objectives may not be examined in time. Conversely, if planning only chases high-visibility issues, it may miss quiet risks with severe impacts such as privileged access, resilience, vendor dependencies, or data quality.

**Audit risk assessment** is the process by which internal audit gathers and analyzes information about the organization's objectives, activities, risks, controls, and changes to determine where to prioritize assurance and advisory activities. The results help build a risk-based audit plan, define individual engagement scopes, select objectives, and allocate resources appropriately.

In the **SECURITY_GOVERNANCE_RISK** module, internal audit risk assessment enables independent evaluation of how the organization governs information security risk: from asset identification, risk appetite, policies, controls, and exception management to evidence and oversight. Internal audit must understand risks that could affect organizational objectives, evaluate their significance, and examine existing assurance activities to identify gaps requiring audit.

Audit risk assessment is not auditors managing risks on behalf of executive management. Management is responsible for identifying and treating risks; internal audit independently evaluates how those responsibilities are fulfilled. Auditors use risk assessment to decide priorities, scope, and audit methods, while maintaining professional skepticism when information supplied by the auditee is incomplete or unverified.

## 1. What is audit risk assessment?

Audit risk assessment is a systematic process to understand context, identify auditable objects, evaluate associated risks, and establish priorities for internal audit activities. The process can be performed at two interconnected levels:

1. **Enterprise or audit universe risk assessment:** determining which areas, processes, units, systems, and topics belong in the audit plan.
2. **Engagement-level risk assessment (engagement risk assessment):** once an audit is selected, identifying specific risks, objectives, scope, criteria, and procedures to perform.

For example, an enterprise-level assessment might classify privileged access management as high priority because systems hold sensitive data and undergo frequent changes. When executing the access management audit, the engagement team evaluates detailed risks such as unapproved access provisioning, unrevoked terminated accounts, incomplete access reviews, and insufficient logs to detect abuse.

### 1.1. Distinguishing organizational risk and audit risk

The two concepts are related but not synonymous:

| Concept | Meaning | Example |
| --- | --- | --- |
| Organizational risk | Risk that may affect organizational objectives, operations, assets, or obligations | Compromised privileged account leads to customer data exposure |
| Audit universe risk assessment | Assessing which areas carry high exposure or importance to prioritize audits | Identity management is rated high priority in the annual plan |
| Engagement risk assessment | Assessing specific risks to examine within an audit engagement | Provisioning process may lack approvals and timely reviews |
| Audit engagement risk | Risk that the engagement fails to meet objectives, reaches an improper conclusion, or misses a material issue | Sampling scope omits high-privilege service accounts |

When discussing audit risk assessment in internal audit planning, the focus is typically on assessing the risk of the audit universe to decide priorities. When preparing an engagement, auditors continue assessing specific engagement risks and the risk that audit procedures may fail to provide sufficient evidence.

### 1.2. Assessment objectives

Audit risk assessment should help answer:

- Which objectives and activities matter most to the organization?
- Which risks could hinder objective achievement or cause significant loss?
- Which changes increase exposure?
- Are existing controls and assurance activities reliable?
- Which areas have not been audited within an appropriate timeframe?
- Which audits should be prioritized and why?
- What skills, time, and resources are needed to execute?
- Are there issues requiring immediate reporting to leadership or the audit committee?

## 2. Role of risk assessment in internal audit

**Directing resources to critical issues.** Internal audit typically has finite resources. Risk assessment helps prioritize areas capable of major impact on objectives, customers, data, operations, or obligations.

**Maintaining plan relevance.** Technology, strategy, personnel, vendors, and threats change continuously. Risk assessment keeps the plan aligned with current context.

**Providing rationale for audit selection.** The Chief Audit Executive can explain why one topic was selected, another deferred, and which risks remain uncovered.

**Identifying assurance gaps.** The organization may already have risk management, compliance, quality control, or external audit. Risk assessment identifies where independent evaluation is missing.

**Supporting scope and objective definition.** Engagement-level assessment focuses procedures on risks most likely to undermine audit objectives.

**Improving leadership communication.** Results facilitate discussions on risk appetite, emerging issues, acceptance levels, investment priorities, and assurance needs.

Risk assessment is not a calculation yielding an absolute ranking. It is a foundation for professional judgment, must be updated when new information emerges, and must clearly explain assumptions or limitations.

## 3. Audit universe — scope of auditable objects

The audit universe is the collection of units, processes, programs, systems, activities, locations, themes, or relationships that internal audit may examine. A useful audit universe reflects how the organization creates value and manages risk, not merely a departmental org chart.

### 3.1. Ways to structure the audit universe

Organizations may group by:

- **Organizational unit:** departments, subsidiaries, branches, or business units.
- **Process:** access management, procurement, software development, operations, data processing, and vendor management.
- **Systems and technology:** identity platforms, cloud infrastructure, networks, databases, applications, and backup systems.
- **Risk theme:** cybersecurity, privacy, fraud, business continuity, compliance, and change management.
- **Program or project:** digital transformation, ERP rollout, cloud migration, or M&A.
- **Third-party relationships:** service providers, data processing partners, and outsourcing entities.
- **Location or legal entity:** countries, regions, data centers, and member companies.

An object may appear across multiple views. For example, identity management is simultaneously a process, a cybersecurity theme, and a shared technology service. Clear naming and linking are required to prevent duplicate assessments or omissions.

### 3.2. Building the audit universe

A practical approach:

1. Gather strategy, objectives, operating model, and org charts.
2. Identify critical processes, systems, programs, assets, and vendors.
3. Reconcile against the risk register, asset inventory, process maps, and compliance records.
4. Interview leadership, process owners, CISO, GRC, and assurance functions.
5. Define auditable objects and interrelationships.
6. Assign IDs, descriptions, owners, and preliminary scope.
7. Confirm completeness with stakeholders.
8. Establish update mechanisms when the organization changes.

### 3.3. The audit universe is not the risk register

The risk register records risks identified and managed by the organization. The audit universe describes objects or themes that internal audit may review. One audit universe object may contain multiple risks; one risk may span multiple objects. Internal audit should not rely solely on the risk register because the register may be incomplete, outdated, or reflect unverified management perceptions.

## 4. Gathering information for audit risk assessment

Assessment must combine quantitative data, qualitative information, and stakeholder engagement.

### 4.1. Internal information sources

- Strategy, objectives, and business plans.
- Risk register, risk appetite, and risk reports.
- Incident, near-miss, and loss reports.
- Prior audit results, open findings, and remediation plans.
- Compliance, legal, and quality management reports.
- Asset, data, application, and vendor inventories.
- Penetration testing, vulnerability scanning, and security assessment results.
- Operational metrics, SLAs, downtime, and recovery results.
- Organizational changes, key personnel changes, and role assignments.
- SOC, incident response, and threat intelligence reports.
- Customer complaints, employee reports, and investigation outcomes.
- Project plans, budgets, and transformation initiatives.

### 4.2. External information sources

- Changes in laws, regulations, and industry mandates.
- Attack trends and threat intelligence.
- Public incidents at comparable organizations.
- Technology shifts and vendor dependencies.
- Relevant supply chain and geopolitical risks.
- Industry reports and information from professional associations.
- Observations or findings from regulators and partners.

External information must be checked for source, timing, and relevance. An incident at another organization does not automatically prove the organization faces the same risk level, but it may suggest scenarios worth evaluating.

### 4.3. Interviews and management discussions

Discussions help clarify objectives, changes, bottlenecks, and risk perceptions. Questions should cover what is working well, what could fail, unreported issues, and planned changes.

Opinions from leadership or risk owners should not serve as sole evidence. They should be corroborated against data, records, observations, and independent sources where appropriate.

### 4.4. Assessing information quality

When using data, examine:

- Source and accountable owner.
- Data period and currency.
- Coverage scope and excluded records.
- Metric definitions and calculation methods.
- Consistency across sources.
- Potential distortion or bias.
- Degree of independent verification.

If data is missing or unreliable, document limitations and adjust confidence levels. Do not create rankings that look precise solely from incomplete data.

## 5. Risk assessment factors

An assessment model typically considers impact, likelihood, control quality, rate of change, and other governance factors. Weights and criteria must be tailored to context.

### 5.1. Impact

Potential impact may be evaluated across:

- Direct and indirect financial loss.
- Disruption to critical services or processes.
- Information confidentiality, integrity, and availability.
- Privacy and impact on customers and employees.
- Legal, regulatory, and contractual obligations.
- Reputation, trust, and partner relationships.
- Strategic objectives and competitiveness.
- Human safety or environmental impact where applicable.

Financial value should not be the sole criterion. A personal data incident can trigger legal, trust, and operational consequences even before direct financial loss is quantified.

### 5.2. Likelihood

Factors may include:

- Historical frequency of events or losses.
- Exposure level and operational scale.
- Ease of exploiting weaknesses.
- Threat actor activity and capability.
- Dependency on technology or third parties.
- Pace of change and complexity.
- Control effectiveness and detection capability.

Absence of recorded incidents does not imply low likelihood. The organization may simply have failed to detect or fully report them.

### 5.3. Rate of change

Major changes typically increase the need for audit:

- Deploying new systems or technologies.
- Mergers, acquisitions, or restructuring.
- Changing vendors or outsourcing models.
- Changing processes and authorities.
- Rapid growth or geographic expansion.
- Turnover in leadership and specialist teams.
- Changes in regulations or strategy.

An area with a previously low risk score can become high priority after significant change.

### 5.4. Control effectiveness and maturity

Internal audit may consider control design, implementation, and operation, while avoiding blind reliance on management self-assessment scores. Factors to review:

- Is the control relevant to the scenario?
- Is coverage complete?
- Is there operating evidence within the period?
- Are exceptions handled?
- Have prior findings recurred?
- Is management oversight effective?

Weak controls can elevate audit priority. However, controls rated strong do not automatically eliminate the need for audit if potential impact is very high, change is rapid, or independent assurance is lacking.

### 5.5. Audit results and backlog issues

Important factors:

- Unremediated severe findings.
- Overdue or repeatedly extended actions.
- Issues recurring across multiple periods.
- Management accepting risks beyond appetite.
- Missing owners or closure evidence for actions.
- Disagreements regarding severity or scope.

### 5.6. Strategic importance

A process may have low transaction volume yet support strategic objectives or house critical assets. Priority should reflect its role in sustaining operations, trust, and strategic execution.

## 6. Audit risk scoring models

Organizations may use qualitative, semi-quantitative, or quantitative models. The goal is a consistent, explainable evaluation—not turning professional judgment into an absolute number.

### 6.1. Illustrative scoring scale

Example using a 1–5 scale:

| Score | Impact | Likelihood |
| --- | --- | --- |
| 1 - Very low | Minor impact, limited scope | Rarely occurs |
| 2 - Low | Impact manageable within normal operations | Unlikely |
| 3 - Medium | Significant impact on a process or customer group | Possible |
| 4 - High | Major impact on services, data, or obligations | Highly likely |
| 5 - Very high | Threatens critical objectives or causes severe harm | Very likely or strong indicators present |

Criteria must be concretized with thresholds suited to the organization. For instance, financial impact levels can tie to budget thresholds; service impact to outage duration; data impact to record type and volume.

### 6.2. Inherent risk score

A simple screening approach:

\[
\text{Inherent risk score} = \text{Impact} \times \text{Likelihood}
\]

For example, impact 5 and likelihood 4 yield a score of 20 out of 25. This score reflects exposure prior to considering control effectiveness under the chosen model.

### 6.3. Considering controls and residual risk

Controls may be rated using tiers such as strong, adequate, partial, or weak. If numerical scores are used, clear criteria and evidence are required. Do not subtract a control score directly from the inherent risk score if the model has not been calibrated.

One approach is to re-evaluate likelihood and impact after considering controls to determine residual risk. In audit planning, residual risk can be a key factor, alongside inherent impact, uncertainty, and the need for independent assurance.

### 6.4. Additional factors and weights

The model may add:

- Degree of change.
- Prior audit findings.
- Strategic importance.
- Third-party dependency level.
- Data and reporting quality.
- Governance maturity.
- Time since last audit.
- Coverage by other assurance functions.

If weights are used, explain why certain factors carry more weight and test whether the model yields reasonable outcomes. Weights should not be tweaked merely to force a desired topic to rank higher.

### 6.5. Do not let composite scores mask critical factors

An area with a moderate composite score that involves non-waivable obligations, sensitive data, or human safety risk may require dedicated priority. Priority triggers or mandatory review rules should exist outside the composite score.

## 7. Example audit universe ranking model

Suppose an organization evaluates three areas: access management, backups, and vendor management. The table below illustrates application only:

| Area | Impact | Likelihood | Change / findings | Control level | Priority judgment |
| --- | ---: | ---: | --- | --- | --- |
| Privileged access management | 5 | 4 | Major platform changes, prior findings | Partial | Very high |
| Backup and recovery | 5 | 2 | No major changes, lacks recent recovery testing | Partial | High |
| Vendor management | 4 | 3 | Expanding outsourcing, new vendors | Adequate | High |

Access management holds top priority due to high impact, significant likelihood, and open findings. Backup has lower likelihood but high potential impact and lacks recovery test evidence. Vendor management rises in priority because outsourcing scope is expanding.

Results should not be treated as automated decisions. The Chief Audit Executive must review data, scope, reliability, strategy, leadership requests, and resources before approving the plan.

## 8. From risk assessment to risk-based audit plan

A risk-based audit plan identifies engagements and assurance activities to execute during a period, grounded in risk assessment and organizational objectives.

### 8.1. Identifying priority topics

Priority topics may include:

- Very high risks or risks exceeding appetite.
- Major changes or critical projects.
- Recurring issues or open findings.
- Areas unaudited for an extended period.
- Areas with significant obligations or regulatory requirements.
- Areas lacking independent assurance activities.
- Topics requested by leadership or the audit committee.

Leadership requests must be considered, yet the plan must remain anchored in internal audit's independent assessment. Material risks should not be skipped simply because a unit prefers not to be audited.

### 8.2. Considering resources and capabilities

Risk assessment sets priorities; planning must also evaluate:

- Auditor headcount and capabilities.
- Expertise in technology, data, cybersecurity, legal, and operations.
- Ability to engage specialists or external providers.
- Time allocated per engagement.
- Budget, tools, and access rights.
- Capacity reserved for investigations, advisory work, and unscheduled requests.

If specialist skills are missing for a material topic, plan for capability building or engaging appropriate specialists. Priority should not be downgraded solely because the team currently lacks a skill.

### 8.3. Considering other assurance activities

Before finalizing the plan, understand the work of:

- Risk management and GRC.
- Compliance and legal.
- Information security and SOC.
- Quality management.
- External audit.
- Regulators or independent assessors.
- Third-party assessments and certifications.

Work by other parties may be relied upon when competence, objectivity, scope, and quality are evaluated. Final responsibility for internal audit conclusions remains with the internal audit function when using that work.

### 8.4. Balancing the plan

The plan should balance:

- Strategic risks and operational risks.
- Technology and business processes.
- Recurring audits and emerging topics.
- Unit-level assurance and cross-cutting thematic assurance.
- Planned engagements and reserve capacity.
- Comprehensive audits and targeted audits.

## 9. Engagement-level risk assessment

Once a topic enters the plan, the audit team must perform a detailed assessment to establish engagement objectives and scope.

### 9.1. Understanding objectives and processes

Auditors must understand:

- Objectives of the process or system.
- Participating parties and responsibilities.
- Inputs, outputs, and dependencies.
- Related assets, data, and systems.
- Legal, policy, and standard requirements.
- Recent changes.
- Success metrics and criteria.

### 9.2. Identifying specific risks

Risks should be described in terms of cause, event, and impact. For example:

> Because the privileged access provisioning process does not require independent confirmation and is not regularly reconciled against HR records, accounts no longer needed may retain access to critical systems, leading to unauthorized changes or data exposure.

Specific descriptions help auditors identify controls to test and evidence to gather.

### 9.3. Defining audit objectives

Audit objectives describe what the engagement needs to conclude. Examples:

- Evaluate whether privileged access is granted, modified, and revoked in accordance with authority.
- Evaluate whether access reviews cover all accounts and are performed on schedule.
- Evaluate whether logs and alerts support detection of privilege abuse.
- Evaluate whether exceptions are approved, time-bound, and tracked.

Audit objectives must be clear, feasible, and linked to identified risks.

### 9.4. Defining scope

Scope must specify:

- Units, systems, processes, and locations.
- Period under examination.
- Account, data, or transaction types.
- Relevant controls and activities.
- Exclusions and rationale.
- Dependencies on third parties or shared systems.

If scope is restricted, evaluate the impact on achieving objectives and communicate appropriately. Conclusions should not extend beyond what supporting evidence covers.

## 10. Risks of the audit engagement itself

Beyond risks in the audited domain, the audit team must consider the risk that the audit fails to detect significant issues or reaches an improper conclusion.

Contributing factors may include:

- Overly narrow scope or incomplete criteria.
- Incomplete or inaccurate data populations.
- Inappropriate sampling.
- Lack of specialist skills.
- Over-reliance on auditee explanations.
- Unreliable or out-of-period evidence.
- Lack of access rights or restricted information.
- Conflicts of interest or impaired independence.
- Insufficient time and resources.
- Conclusions distorted by confirmation bias.

The audit team must design procedures to mitigate these risks—such as verifying source data, expanding samples, consulting specialists, using independent methods, and escalating scope limitations to the CAE.

### 10.1. Distinguishing audit risk in internal audit from the financial statement audit model

In financial statement auditing, "audit risk" typically refers to the risk of issuing an inappropriate opinion when financial statements contain material misstatements. That model commonly considers inherent risk, control risk, and detection risk.

In internal audit planning, audit risk assessment is usually broader: it evaluates risks of the organization and audit universe objects to set priorities. During an engagement, teams still manage their own audit engagement risk, but should not mechanically apply the financial audit model to every internal audit. Methods must fit the objectives, criteria, and nature of the activity audited.

## 11. Practical example: audit risk assessment in GRC and information security

A digital services enterprise is growing its customer base, migrating its CRM to the cloud, and engaging vendors to support operations. Internal audit is building next year's plan.

### 11.1. Defining the audit universe

The team compiles a list of topics:

- Information security governance and risk appetite.
- Identity and privileged access management.
- Vulnerability and configuration management.
- Detection, incident response, and threat intelligence.
- Customer data protection and privacy.
- Backup, recovery, and business continuity.
- Vendor and cloud service management.
- Policy, exception, and control evidence management.

### 11.2. Gathering data

The team reviews the risk register, incident reports, system catalog, access review results, prior audit findings, SOC reports, project plans, and vendor lists. Interviews are held with the CISO, CRM owner, GRC, operations managers, and procurement.

### 11.3. Evaluation and ranking

Preliminary results show:

| Topic | Impact | Likelihood | Change / issues | Priority assessment |
| --- | --- | --- | --- | --- |
| Privileged access management | Very high | High | Exception accounts and prior findings present | Very high |
| CRM data protection | Very high | Medium | Cloud migration and data flow changes | Very high |
| Vendor management | High | Medium | Growing dependency and new vendors | High |
| Backup and recovery | Very high | Low to medium | Lacks recent recovery testing | High |
| Policy management | Medium | Medium | Several policies due for review | Medium |

### 11.4. Incorporating into the plan

The team proposes auditing privileged access management and CRM data protection in the first half of the year, and vendor management and resilience in the second half. Policy management may be reviewed within an integrated audit or through follow-up activities, depending on resources and existing assurance.

### 11.5. Engagement assessment for privileged access

Objective: assess whether privileged access is provisioned, reviewed, monitored, and revoked as required.

Key risks:

- Unapproved access provisioning.
- Shared accounts eliminating accountability.
- Terminated or transferred accounts not revoked.
- Periodic reviews omitting service accounts.
- Privilege abuse alerts not handled on time.
- Exceptions lacking expiration dates or compensating controls.

Procedures may include reconciling account lists from source systems against HR rosters, inspecting sample provisioning requests, reviewing change history, sampling PAM sessions, testing alerts, and verifying exceptions.

### 11.6. Assessment outcome and plan updates

If during the audit the team discovers unmanaged privileged accounts on a newly deployed system, the team must assess impact, discuss with management, and evaluate whether the finding alters priorities of other audits. The CAE may need to adjust the plan and inform leadership or the audit committee per governance mechanisms.

## 12. Integrating risk assessment with other assurance activities

Multiple functions across the organization provide risk information or assurance:

- Enterprise risk management.
- GRC and compliance.
- Information security.
- Quality management.
- Vendor management.
- External audit.
- Independent certification assessments.

Internal audit must understand the scope, methodology, competence, and objectivity of these activities to determine where existing work can be relied upon and where gaps remain.

### 12.1. Assurance mapping

An assurance map displays material risks, the parties providing monitoring or assurance, scope, and frequency. It helps uncover:

- Risks checked by multiple parties but with unclear accountability.
- Material risks lacking appropriate assurance activity.
- Duplicated work across functions.
- Over-reliance on management self-assessments.
- Gaps between first-line controls and independent evaluation.

Assurance mapping does not alter executive management's risk management accountability or internal audit's independent responsibility.

### 12.2. Evaluating work of other parties

Before relying on another party's results, internal audit must examine:

- Are the performers competent and objective?
- Does the scope cover the risk under review?
- Are criteria and methodology appropriate?
- Is evidence sufficient and reliable?
- Are findings and limitations disclosed?
- Can workpapers be accessed or discussed to understand the work?

If quality cannot be adequately evaluated, internal audit must perform additional procedures or refrain from relying on those results.

## 13. Updating assessments and managing plan changes

Audit risk assessment should not be performed just once at the start of the year. It must be revisited when context or information changes.

### 13.1. Triggers for reassessment

- Severe incidents or significant losses.
- Changes in strategy, structure, or leadership.
- Launch of new systems, products, or services.
- Mergers, acquisitions, or geographic expansion.
- Changes in critical vendors.
- Widespread vulnerabilities or attack campaigns.
- Changes in laws or contractual obligations.
- Severe or recurring audit findings.
- Risks breaching appetite or changing acceptance decisions.
- Changes in audit resources or specialist competence.

### 13.2. Adjusting the plan

When new information emerges, the CAE must evaluate impacts on the plan, resources, schedule, and assurance level. Material adjustments must be submitted to the authorized body per governance rules with clear rationale communicated.

The plan must retain versions and change history: items added, deferred, or dropped; rationale; risk assessment; approver; and impact on uncovered risks.

### 13.3. Recording unaudited risks

Not every risk can be audited within a single period. Document:

- Unaudited risks or topics.
- Priority level and rationale for deferral.
- Other assurance activities providing coverage.
- Interim monitoring measures, if any.
- Planned date for re-evaluation.
- Stakeholders informed of the assurance gap.

Transparency on uncovered risks helps leadership understand plan limitations.

## 14. Independence, objectivity, and role boundaries

Audit risk assessment must safeguard internal audit's independence and objectivity.

### 14.1. Management is accountable for risk

Executive management and process owners are responsible for identifying, assessing, and treating risks. Internal audit may discuss, advise, and recommend, but should not assume decision-making authority on behalf of management regarding accepted risk levels or control design/operation.

### 14.2. Do not let auditees dictate full scope

Auditee input is valuable. However, internal audit must independently assess risks and define appropriate objectives and scope. If a unit requests excluding a material area, evaluate the rationale and handle the scope limitation per procedure.

### 14.3. Identifying conflicts of interest

Auditors must avoid assessing work they were personally responsible for managing or operating within a timeframe that could impair objectivity. If a threat to independence or objectivity exists, disclose it and apply appropriate safeguards, such as assigning another person or using an independent review.

### 14.4. Reporting limitations

If lack of access, data, resources, or expertise affects evaluation capability, the team must document and escalate to the CAE. Material limitations must be reported per governance mechanisms, never concealed by narrowing conclusions without explanation.

## 15. Roles and responsibilities in audit risk assessment

| Role | Responsibility |
| --- | --- |
| Board / Audit Committee | Oversee internal audit function, review the plan and material issues per authority |
| Chief Audit Executive | Accountable for assessment methodology, risk-based plan, resources, and reporting outcomes |
| Audit team lead | Organize engagement assessments, define objectives, scope, and procedures |
| Auditors | Collect information, analyze risks, test evidence, and document conclusions |
| Executive management | Provide information on objectives, changes, risks, and control activities |
| Risk owners | Explain assessments, controls, residual risk levels, and treatment plans |
| CISO / GRC | Provide security info, risk register, controls, and assurance activities |
| Compliance / Legal | Provide requirements, obligations, and regulatory changes |
| Supporting specialists | Provide specialist knowledge within assigned scope |

Responsibilities must be clearly delineated so data providers do not simultaneously control audit conclusions. The CAE is accountable for maintaining an independent approach and presenting impactful limitations.

## 16. Evidence supporting audit risk assessment

To justify why a topic was prioritized, internal audit should retain:

- Audit universe and update rules.
- Organizational strategy, objectives, and changes.
- Risk register and relevant versions.
- Assessment criteria, scales, weights, and assumptions.
- Incident, loss, and prior finding data.
- Interview notes and meeting minutes.
- Data quality assessments and limitations.
- Assurance map and evaluations of other assurance activities.
- Ranking results, sensitivity analyses, and professional overrides.
- Plan review/approval minutes and change history.
- List of uncovered risks and communication records.
- Engagement assessment records, objectives, scope, and audit programs.

Each record needs source, timestamp, scope, creator or confirmer, and links to decisions. When using data from the risk register, specify version and extraction date so others can reproduce the assessment.

### 16.1. Example ranking record

A record for the vendor management topic may include:

- Description of in-scope services and vendors.
- Criticality of data and services.
- Related Risk IDs.
- Incidents and findings during the period.
- Control assessment results and existing assurance activities.
- Impact, likelihood, and additional factor scores.
- Confidence level and information limitations.
- Priority conclusion and rationale for inclusion or deferral from the plan.

## 17. Metrics for evaluating planning process quality

Metrics can help track plan relevance and execution feasibility:

| Metric | Meaning | Governance question |
| --- | --- | --- |
| High-risk coverage | Percentage of high-risk areas audited or adequately assured | Which material risks remain uncovered? |
| Audit plan completion | Percentage of work completed versus the adjusted plan | Are resources sufficient to execute priorities? |
| Plan change rate | Percentage of engagements added, deferred, or dropped | Is context shifting rapidly or was initial assessment weak? |
| Overdue remediation | Number of material findings not remediated on time | Which issues continue to elevate risk? |
| Repeat findings | Number of recurring findings | Are controls or remediation actions weak? |
| Assurance gap count | Number of material risks lacking appropriate assurance | Where are assurance gaps concentrated? |
| Stakeholder feedback | Feedback on audit relevance and usefulness | Does the work support decision-making? |
| Specialist coverage | Fulfillment of required specialist skills | Are capabilities lacking for material topics? |
| Risk reassessment timeliness | Time to update the plan after a material trigger | How quickly does the plan respond to change? |

Audit quality should not be judged solely by completed audit count or on-time rate. Examine evidence quality, finding significance, improvement impact, and communication of assurance limitations.

## 18. Common pitfalls

- **Using only management's risk register.** The register may miss risks, be outdated, or reflect unverified views.
- **Equating the audit universe with the org chart.** Cross-system, vendor, and process risks may be missed.
- **Scoring without defining criteria.** Units may interpret impact and likelihood differently.
- **Relying on a single composite score.** Mandatory obligations or severe impacts may be masked.
- **Ignoring recent changes.** The plan fails to reflect recently altered systems, vendors, or strategies.
- **Trusting control self-assessments unconditionally.** Control scores must be examined against evidence and scope.
- **Prioritizing only areas with recent incidents.** Unprecedented risks can still carry massive impact.
- **Ignoring other assurance activities.** May cause duplication or miss assurance gaps.
- **Letting auditees dictate scope.** Independence and audit objectives may be compromised.
- **Ignoring resources and skills.** The plan may be unfeasible or lack needed expertise.
- **Failing to update the plan upon triggers.** Emerging risks may not be audited in time.
- **Failing to document deferral or exclusion rationale.** Leadership cannot see uncovered risks.
- **Confusing organizational risk with engagement risk.** Objectives and procedures may become misaligned.
- **Failing to document data limitations.** Rankings appear more precise than underlying facts support.

## 19. Self-check on audit risk assessment

When reviewing the audit risk assessment process, ask:

1. Does the audit universe cover critical units, processes, systems, programs, and third parties?
2. Is the assessment linked to organizational strategy and objectives?
3. Are data sources current, complete, and verifiable?
4. Have incidents, prior findings, changes, and obligations been considered?
5. Are criteria for impact, likelihood, and additional factors defined?
6. Are scores explained by evidence and assumptions?
7. Are severe factors considered outside the composite score?
8. Are inherent risk, residual risk, and control reliability distinguished?
9. Have other assurance activities been evaluated for scope and quality?
10. Does the plan prioritize the right risks and match available resources?
11. Does each engagement have specific objectives, scope, and risks?
12. Are internal audit independence and objectivity safeguarded?
13. Is there a mechanism to update the plan when material events occur?
14. Are unaudited risks documented and communicated?
15. Are records sufficient to explain and reconstruct planning decisions?

If any cannot be answered clearly, document limitations, gather additional information, or adjust confidence levels before approving the plan.

## Conclusion

Audit risk assessment helps internal audit identify areas requiring priority review to deliver assurance aligned with organizational objectives and risks. The process begins by building the audit universe, gathering reliable information, and evaluating impact, likelihood, change, control effectiveness, and existing assurance activities. Results are used to establish a risk-based audit plan and allocate resources.

When executing each engagement, the team continues defining specific risks, objectives, scope, and required procedures while managing the risk of the audit itself. Assessments must be updated when major changes or events occur, clearly recording assumptions, limitations, and uncovered risks. Maintaining independence, using verifiable evidence, and explaining decisions keep internal audit focused on critical matters, supporting governance and strengthening risk control capability.
