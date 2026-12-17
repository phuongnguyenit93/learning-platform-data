# Establishing Context in Risk Assessment

Information security risk assessment is meaningful only when practitioners clearly understand what the organization is assessing, within what boundaries, for what objective, and against what criteria. The same threat can produce vastly different risk levels depending on data type, service role, legal obligations, recovery capability, and organizational dependencies. Therefore, before identifying risks, it is necessary to establish context—the background and scope of the assessment activity.

**Establishing context** is the process of clarifying objectives, scope, internal and external context, stakeholders, assumptions, constraints, risk criteria, and the assessment methodology to be used. The result helps participants reach a shared understanding of how to assess, how to interpret risk levels, and how to decide which risks require treatment or escalation.

In information security governance, context connects risk assessment with business objectives, risk appetite, obligations, and management accountability. If context is unclear, the organization may omit assets, misjudge impact, use unsuitable rating scales, or produce conclusions that cannot be compared across units.

## Learning Objectives

After this lesson, learners can:

- Explain the role of context in the information security risk assessment process.
- Define the objectives, scope, and boundaries of an assessment activity.
- Analyze internal context, external context, and stakeholders.
- Identify assumptions, dependencies, constraints, and information sources requiring verification.
- Establish risk criteria aligned with objectives and risk appetite.
- Select consistent methods, rating scales, and evaluation rules.
- Produce context outputs clear enough to serve as the basis for risk identification, analysis, and evaluation.

## 1. What is context and why must it be established first?

Context is the set of conditions, objectives, boundaries, and relationships that influence how an organization identifies and evaluates risk. In a risk assessment, context answers fundamental questions:

- **Why assess?** Is the objective to support an investment decision, system approval, vendor assessment, finding remediation, or an enterprise-wide risk review?
- **What is being assessed?** Is the subject a service, process, system, asset, project, change, or specific risk group?
- **Where are the boundaries?** Which units, locations, data, systems, vendors, and lifecycle phases fall within scope?
- **Who cares or is affected?** Which stakeholders have requirements, interests, or responsibilities?
- **What counts as a significant risk?** How are impact, likelihood, acceptability, and escalation thresholds defined?
- **How will the assessment be performed?** Which methodology, scales, data sources, and rules will be used?

Context prevents assessing against a generic threat list untethered from actual operations. For instance, a vulnerability on a test server does not necessarily carry the same impact as a vulnerability on a production payment system. Comparing the two requires understanding each system's purpose, data, connections, users, and potential impact.

### Context is not a pro-forma description

An organizational introduction or system diagram alone is insufficient to establish context. Context must guide subsequent steps and support decisions. If recorded information does not influence scope, criteria, or assessment approach, one should reconsider whether that information is necessary.

## 2. Relationship between context and the risk management process

Establishing context typically takes place before risk identification and is updated when new information emerges. It is not a one-time task to be done and forgotten. When objectives, scope, architecture, obligations, or operating conditions change, context may need adjustment.

General cycle:

1. Define assessment objectives and scope.
2. Understand internal context, external context, and stakeholders.
3. Identify assumptions, dependencies, and constraints.
4. Establish risk criteria and decision-making rules.
5. Select methodology, scales, and data sources.
6. Identify risks within the defined scope.
7. Analyze and evaluate risks against criteria.
8. Decide to treat, accept, or escalate.
9. Monitor and update context when changes occur.

Context shapes how risk is understood; assessment results can also uncover missing context information. For instance, during analysis, the assessment team may discover a vendor has access to data but was left out of scope. In that case, boundaries, stakeholders, and dependencies must be updated before concluding.

## 3. Defining assessment objectives

Objectives must clearly state the decision or outcome the assessment activity supports. An overly broad objective makes scope hard to control; an overly narrow objective may miss critical dependencies.

### Organizational-level objectives

Examples:

- Identify material information security risks that could affect strategic objectives.
- Review current risk levels against approved risk appetite.
- Determine investment priorities for protection and recovery capabilities.
- Assess risk exposure from vendors and technology supply chains.

### Program- or service-level objectives

Examples:

- Identify risks before putting a new payment platform into production.
- Assess the impact of migrating customer data to a cloud service.
- Review risks when changing an identity management provider.
- Assess whether a service can meet post-incident recovery objectives.

### Asset- or change-level objectives

Examples:

- Identify risks when enabling remote administrative access.
- Assess the impact of integrating an internal system with a partner API.
- Review risks when deploying new endpoints or new software.

### Writing sufficiently clear objectives

A good objective should state:

- The subject or activity under review.
- The reason for the assessment.
- The intended decision to be supported.
- The intended audience or users of the results.
- The timing or lifecycle phase of the assessment.

For example, "assess system security" is too vague. One can write: "Assess information security risks of the CRM platform before migrating customer data to the cloud environment, to determine control conditions that must be completed prior to production go-live approval."

## 4. Defining scope and boundaries

Scope specifies exactly what is included in the assessment and what lies outside. Scope must be broad enough to cover dependencies that affect objectives, yet clear enough for the assessment team to gather information and reach conclusions.

### Elements to consider

| Element | Scoping Questions |
|---|---|
| Units and processes | Which unit owns or operates the activity? Which processes are reviewed? |
| Services and applications | Which services are in scope? Production, test, or contingency environments? |
| Data | What types of data are created, processed, stored, or transmitted? |
| Infrastructure and devices | Which servers, networks, endpoints, and cloud platforms support the service? |
| Identities and permissions | Which users, privileged accounts, service accounts, and third parties have access? |
| Locations | Which data centers, offices, cloud regions, or operating sites are involved? |
| Vendors | Which vendors, partners, and outsourced services can affect objectives? |
| Timeframe | Does the assessment cover design, deployment, operations, or the entire lifecycle? |
| Interfaces and dependencies | Which systems exchange data with or depend on items in scope? |

### Boundaries and interfaces

Boundaries must indicate start points, end points, and interfaces between the assessment scope and external environments. For example, when assessing an e-commerce application, scope may include the application, database, identity platform, and operational procedures. A partner payment gateway may sit outside direct control yet remain a dependency requiring assessment.

"Outside the scope of control" does not mean "unrelated to risk." Interfaces, exchanged data, contractual responsibilities, monitoring mechanisms, and response plans when external parties experience incidents must be documented.

### Explicitly documenting exclusions

If a system or unit is excluded from scope, the rationale, effect, and manner of handling related risks must be recorded. Items should not be excluded merely due to lack of data or difficulty of access. If a critical part cannot be assessed, the limitation and its effect on confidence in the conclusions must be stated.

### Scope example

A CRM platform risk assessment might specify:

- Included: CRM application, customer database, login integration, connecting APIs, operations team, permission management, and backup procedures.
- Dependencies to examine: cloud provider, email service, enterprise identity system, and support vendor.
- Outside direct testing scope: physical infrastructure managed by the provider, though assurance reports, contract terms, and incident notification mechanisms are still reviewed.
- Phases: design, data migration, testing, and initial operations.

## 5. Analyzing external context

External context comprises factors outside the organization's direct control that can affect objectives, obligations, and risk levels.

### Laws and regulations

Identify regulations concerning data protection, information security, retention, incident notification, industry operations, licensing, and data transfers. It is necessary to clarify which regulations apply, who bears the obligation, and the verification source. One should not merely list statute names without determining their impact on the activity being assessed.

### Contracts and commitments

Contracts with customers, vendors, partners, and data processors may establish requirements for security, availability, incident notification, audit rights, retention, and data return. These commitments can create specific risk limits.

### Threats and attack landscape

Consider attack trends, threat actor groups, exploitation techniques, common vulnerabilities, targeted campaigns, and industry conditions. Information must fit the asset type and operating model, avoiding bringing every market threat into scope if unrelated.

### Market and external dependencies

Assess vendor concentration, technology substitutability, service changes, supply chain risks, and product support status. An end-of-support platform can significantly alter exposure levels.

### Customers and stakeholders

Identify customer expectations regarding security, privacy, availability, and transparency during incidents. Partners, regulators, investors, and the community may also hold differing requirements or concerns.

### Geographic and environmental factors

For distributed systems, consider data storage and processing locations, regional disruption risks, connectivity conditions, natural disasters, and territorial requirements. These factors can affect resilience and obligations.

## 6. Analyzing internal context

Internal context reflects how the organization operates, governs, and uses technology. It is the basis for determining control execution capability and impact absorption capacity.

### Strategy, objectives, and business model

Identify value-creating services, growth targets, degree of reliance on data and technology, availability requirements, and strategic changes. Risks must be examined in relation to actual objectives.

### Governance structure and accountability

Clarify the roles of the Board, executive management, CISO, risk management, asset owners, risk owners, operations units, and internal audit. Define approval authority, escalation thresholds, and reporting channels.

### Policies, standards, and procedures

Gather relevant policies, standards, baselines, procedures, guidelines, and internal rules. Determine which documents are in force, who owns them, and whether requirements conflict.

### Assets, data, and architecture

Identify information assets, systems, applications, infrastructure, identities, devices, and data flows. Understanding how components connect helps identify single points of failure, trust boundaries, and data paths.

### Resources and capabilities

Assess staffing, budget, tools, skills, response capability, resilience, and unit readiness. A control may be well designed yet ineffective if operators are lacking or maintenance budget is unavailable.

### Culture and behavior

Examine how employees report incidents, compliance levels, data awareness, attitudes toward exceptions, and how leadership reacts when issues arise. A culture that conceals mistakes can reduce early detection capability.

### Past performance and results

Review incidents, weaknesses, audit findings, test results, exceptions, corrective actions, and lessons learned. Recurring issues may point to systemic root causes that belong in context.

## 7. Identifying stakeholders and their needs

Stakeholders are individuals, groups, or organizations that can affect, be affected by, or perceive themselves to be affected by the decision or activity under assessment. Properly identifying stakeholders avoids overlooking requirements and impacts.

### Common groups

- Leadership and Board: need information on material risks, risk appetite, and decisions requiring approval.
- Business owners: care about objectives, service quality, costs, and customer impact.
- Data owners: care about classification, access rights, sharing, retention, and protection obligations.
- CISO and information security team: care about threats, controls, monitoring, and response capability.
- Technology and operations: care about architecture, feasibility, changes, and resources.
- Legal and compliance: identify obligations and mandatory limits.
- Employees and users: affected by procedures, access rights, and usage requirements.
- Customers and partners: have expectations regarding security, availability, privacy, and notification.
- Vendors: bear contractual responsibilities and have the potential to affect the service.
- Internal audit: need to understand criteria, records, and responsibilities for independent evaluation.

### Recording needs and expectations

Not every expectation is a mandatory requirement. Distinguish among:

- Legal or contractual obligations that must be met.
- Approved internal requirements.
- Service commitments or business objectives.
- Expectations or concerns to be weighed.
- Stakeholder proposals that need evaluation before acceptance.

For instance, a customer may request notification within a shorter timeframe than the regulatory minimum. Contractual commitments can become organizational obligations. Context must specify the source and applicability so the assessment is not based on assumptions.

## 8. Identifying assumptions, constraints, and dependencies

### Assumptions

An assumption is something temporarily taken as true to proceed with the assessment but not yet fully verified. Examples:

- The vendor can restore the service within the committed timeframe.
- Backups are isolated from the production environment.
- The account list accurately reflects all current users.
- The monitoring system receives logs from all servers within scope.

Each significant assumption requires a source, confirming party, confidence level, and verification method. If an assumption is wrong, assessment results may change substantially.

### Constraints

A constraint is a condition limiting how the assessment is conducted or which treatment options are available. Constraints may include budget, schedule, legacy technology, staffing, access permissions, legal obligations, security requirements, and operational limits.

Constraints do not automatically justify ignoring a risk. Their effect on completeness, reliability, and control feasibility must be documented.

### Dependencies

Dependencies are other components or parties required for the activity in scope to achieve its objectives. Examples include identity services, networks, cloud providers, partner APIs, payment systems, data sources, and support teams.

Dependencies can create concentration risk or single points of failure. A backup system may still not be independent if it shares administrative accounts, network, or provider with the primary system.

### Registering and tracking

| Information Type | Content to Record |
|---|---|
| Assumptions | Content, rationale, source, confirming party, verification method, and verification deadline |
| Constraints | Condition, affected scope, owner, and handling plan |
| Dependencies | Component/party involved, dependent service, interface, criticality, and fallback option |
| Assessment limitations | Inaccessible portion, reason, effect on conclusions, and notified authority level |

## 9. Establishing risk criteria

Risk criteria are the conditions used to assess risk significance and decide on treatment. Criteria must align with the organization's objectives, obligations, risk appetite, and tolerance capacity.

### Impact criteria

Define the impact dimensions to consider, which may include:

- Financial and direct/indirect losses.
- Operational and service disruption.
- Confidentiality, integrity, and availability of information.
- Privacy and effects on individuals.
- Legal, contractual, and compliance matters.
- Reputation, trust, and customer relationships.
- Human safety or essential services, where applicable.

Impact should not be measured solely in money. An incident may carry low initial financial loss yet violate obligations or severely harm individuals.

### Likelihood criteria

Define how likelihood or frequency is interpreted over a timeframe. This may rely on incident data, threat intelligence, exposure levels, history, control conditions, and expert judgment. If a qualitative scale is used, each level needs clear descriptions and reference timeframes.

### Risk level criteria

Define how likelihood and impact are combined to rate risk levels. If using a matrix, state the calculation or mapping rule, how multi-dimensional impacts are handled, and how disagreements between assessors are resolved.

### Risk acceptance criteria

Define what risk levels can be accepted, who holds acceptance authority, and what conditions must accompany acceptance. Risks may require treatment or escalation when exceeding appetite, limits, mandatory obligations, or capacity boundaries.

### Alert and escalation thresholds

Define when management, the CISO, executive leadership, or the Board must be notified. Thresholds may be based on severity, critical assets, data volume, downtime duration, obligations, or risk trends.

### Treatment prioritization criteria

Set prioritization principles based on risk level, exposure duration, exploitability, cascading impact, obligations, and treatment cost/effectiveness. Prioritization should not rely solely on composite scores when hard limits or mandatory obligations apply.

## 10. Linking criteria with risk appetite and risk capacity

Risk appetite describes the level and type of risk the organization is willing to accept in pursuit of its objectives. Risk capacity is the maximum limit the organization can bear before losing the ability to sustain critical objectives or obligations. Assessment criteria must reflect both.

A commonly used structure:

1. Determine capacity and hard limits.
2. Set appetite below capacity, maintaining a buffer.
3. Translate appetite into tolerance and limits for each activity.
4. Define alert and escalation thresholds.
5. Specify the authority level empowered to accept residual risk.

For example, an organization may set an objective for continuous payment service availability and define downtime limits based on customer commitments, obligations, and recovery capability. Appetite may be set lower than that limit to preserve a buffer. If projected downtime approaches the limit, response teams must trigger action and report to the appropriate authority.

Numbers and thresholds must be determined from actual data, impact analysis, and organizational capability. A sample threshold should not be adopted as a universal standard.

## 11. Selecting the assessment methodology

Context must specify the methodology used so that results can be understood and compared.

### Qualitative

Qualitative methods use descriptions or rating scales to assess likelihood and impact. Suitable when quantitative data is limited, rapid screening is needed, or discussion across multiple teams is required. Scales must have definitions, examples, and reference timeframes.

### Semi-quantitative

Semi-quantitative methods use scores or weights to support comparison and prioritization. It is necessary to explain score meanings, aggregation rules, calculation limitations, and how impacts that cannot be converted to a common unit are handled.

### Quantitative

Quantitative methods use numerical data to estimate frequencies, probabilities, losses, or impact distributions. Data sources, assumptions, uncertainty ranges, and confidence levels must be stated. A false sense of precision must not be created when data is insufficient.

### Scenario analysis

Scenario analysis describes a plausible chain of events and its impact on objectives. This method is useful for ransomware, data leakage, vendor outages, account takeover, or widespread misconfiguration.

### Combining methods

An organization may use qualitative screening to identify material risks, followed by deeper quantitative or scenario analysis. Specify which methodology applies to which risk group and why.

## 12. Identifying information sources and data quality

Risk assessment requires information sources appropriate to the scope. Sources may include:

- System architecture, network diagrams, data flows, and asset inventories.
- Policies, standards, procedures, and responsibility matrices.
- Risk registers, prior assessment reports, and exception records.
- Logs, alerts, monitoring reports, and incident data.
- Vulnerability scan results, penetration tests, and configuration reviews.
- Audit, compliance, and independent inspection reports.
- Contracts, service level agreements, vendor profiles, and assurance reports.
- Drill, backup test, and recovery test results.
- Interviews with asset owners, managers, users, and subject matter experts.
- Threat intelligence relevant to the industry and technology.

### Assessing source quality

For each key source, examine:

- Completeness: does the data cover the entire scope?
- Accuracy: has the data been verified?
- Currency: when was the data generated and is it still relevant?
- Representativeness: does the data sample reflect actual operating conditions?
- Traceability: can the source, creator, and timestamp be identified?
- Independence: does the source rely on someone self-assessing their own work?

If data is missing or unreliable, record limitations, uncertainty levels, and the effect on conclusions. Absence of evidence should not be treated as evidence of absence of risk.

## 13. Defining roles and responsibilities in the assessment

Before starting, agree on who coordinates, who provides information, who assesses, and who holds decision-making authority.

| Role | Responsibilities in Establishing Context |
|---|---|
| Sponsor / Executive Leadership | Confirm objectives, scope, resources, and decisions to be supported |
| Risk Owner | Provide operational context, confirm objectives, and hold accountability for risks in scope |
| Asset / Service Owner | Confirm assets, data, criticality, dependencies, and boundaries |
| CISO / Information Security | Propose technical scope, threats, criteria, and methodology |
| Risk Management | Coordinate methodology, criteria, consistency, and result aggregation |
| Legal / Compliance | Identify obligations, contracts, licensing conditions, and mandatory limits |
| Technology / Operations | Provide architecture, configurations, procedures, resources, and technical constraints |
| Vendors / Partners | Provide information within contractual scope and relevant dependencies |
| Assessor | Collect, verify, document assumptions, analyze, and report limitations |
| Internal Audit | Independently evaluate governance mechanisms and evidence when within audit scope |

The assessor may coordinate and propose criteria, but does not automatically hold authority to accept risk on behalf of the owner or delegated authority. Approval authority must be defined before drawing conclusions.

## 14. Outputs of establishing context

Context results should be documented in a record clear enough for others to understand and continue the assessment. A record set may include:

| Output | Content |
|---|---|
| Assessment objectives | Rationale, decisions to support, intended users of results |
| Scope | Units, services, assets, data, systems, locations, and phases |
| Boundaries and interfaces | In-scope/out-of-scope components, connections, and dependencies |
| External context | Laws, contracts, threats, market, customers, and vendors |
| Internal context | Strategy, structure, policies, assets, capabilities, and past results |
| Stakeholders | List, needs, expectations, and related obligations |
| Assumptions and constraints | Content, source, confirming party, effect, and verification method |
| Risk criteria | Impact, likelihood, acceptance levels, limits, and escalation thresholds |
| Methodology | Scales, rules, data sources, and uncertainty handling |
| Roles | Coordinator, information providers, owners, and approvers |
| Limitations | Data gaps, inaccessible areas, and effect on conclusions |
| Approval | Context confirmer, effective date, and review schedule |

### Context summary template

| Field | Sample Content |
|---|---|
| Assessment name | Information security risks of the cloud-based CRM platform |
| Objective | Determine control conditions before migrating customer data |
| Scope | CRM, database, identity integration, APIs, and operational procedures |
| Dependencies | Cloud provider, identity service, email, and support partner |
| Data | Contact information, transaction history, and customer support records |
| Stakeholders | Business, customer care, technology, information security, legal, and vendors |
| Criteria | Data impact, service disruption, obligations, likelihood, and risk appetite |
| Methodology | Qualitative assessment combined with scenario analysis for material risks |
| Approver | Service owner and delegated executive level |
| Limitations | Vendor assurance report does not yet cover a new integration; supplemental verification needed |

This is a structural example. Actual information must be confirmed with owners and stakeholders.

## 15. Practical example: establishing context for a payment service

An enterprise is preparing to extend its online payment service to a mobile application. The service processes customer information and transaction data, and connects with partner banks, a cloud provider, and an authentication service.

### Defining objectives

The objective is to assess risks before releasing the new payment feature, identify control conditions to complete, and support the deployment approval decision.

### Defining scope

Scope includes the mobile application, APIs, transaction platform, database, identity service, release procedures, monitoring, and response. Partner banks and the cloud provider fall outside direct operational control yet are dependencies that must be examined.

### Analyzing external context

The assessment team collects data and transaction protection obligations, service commitments, partner bank terms, incident notification requirements, and threat intelligence relevant to mobile applications. The team identifies legal verification sources and contract managers.

### Analyzing internal context

The team reviews business objectives, architecture diagrams, data flows, asset inventories, data classification, permission matrices, encryption policies, release procedures, and response capabilities. Recent test results show that monitoring of partner APIs is incomplete.

### Stakeholders and dependencies

Parties include product leadership, service owner, technology, information security, operations, legal, customer support, partner banks, and the cloud provider. Critical dependencies include the identity service, API connectivity, transaction processing system, and customer notification channels.

### Risk criteria

The organization defines impact in terms of transaction data confidentiality and integrity, disruption potential, customer impact, obligations, and reputation. Likelihood is assessed based on exposure, test results, incident data, and threat intelligence. Risks exceeding appetite or involving mandatory obligations must be escalated.

### Assumptions and limitations

The team currently assumes the cloud provider meets contractual recovery targets. Existing assurance reports do not yet cover the new API integration, so verification via supplemental documentation or testing is needed. This assumption is assigned to the vendor owner to confirm prior to conclusion.

### Results

Context is documented and confirmed by the service owner, information security, risk management, and accountable parties. The assessment team has a basis to identify risks of data leakage, transaction tampering, API abuse, account takeover, and service disruption within the proper scope.

The example shows that context does not merely describe a system; it establishes objectives, dependencies, obligations, criteria, and assumptions to guide subsequent assessment steps.

## 16. Reviewing and updating context

Context must be revisited when changes could invalidate assessment results. Triggering events may include:

- Changes to business objectives, service scope, or processes.
- Changes to systems, data, architecture, or deployment environments.
- Adding or replacing vendors, partners, or cloud services.
- Emergence of new legal, contractual, or compliance obligations.
- Incidents, audit findings, or vulnerabilities that alter assumptions.
- Updates to risk appetite, capacity, limits, or decision-making authority.
- Test results showing control or recovery capabilities differ from expectations.
- Scope expansion or previously omitted components coming to light.

When updating, record the version, reason, changes made, effect on ongoing assessments, and approver. If changes affect criteria or boundaries, previously identified risks may need to be reassessed.

## 17. Common mistakes

**Starting risk identification before agreeing on objectives.** Teams may evaluate different issues and results fail to support the original decision.

**Scope listing only primary systems.** Data flows, identities, vendors, APIs, and supporting processes can be missed even though they directly affect risk.

**Treating external components as irrelevant.** Vendors may sit outside direct control yet remain sources of dependency and impact.

**Describing only internal or only external context.** Assessments require both because risks frequently arise from interactions between internal conditions and external factors.

**Failing to identify stakeholders.** Critical obligations or expectations can be missed if the right people are not consulted.

**Failing to record assumptions.** Conclusions may rest on unverified premises, causing risk levels to be underestimated.

**Using undefined criteria.** Terms like "high," "low," "frequent," or "severe" may be interpreted differently across units.

**Setting criteria detached from risk appetite.** Assessment scores do not support decisions if acceptable levels and approval authorities are unknown.

**Failing to record data limitations.** Readers may misinterpret results as complete even though a vital area could not be examined.

**Failing to update context after changes.** Outdated assessments may no longer reflect current architecture, vendors, or obligations.

## 18. How to check context quality before assessing

Before moving to risk identification, the coordinator can use the following questions:

1. Are assessment objectives and the decisions to support clearly described?
2. Does scope specify units, services, assets, data, systems, and timeframe?
3. Have boundaries, interfaces, and external dependencies been documented?
4. Have internal and external factors directly linked to objectives been examined?
5. Have stakeholders and their obligations been identified?
6. Do assumptions, constraints, and limitations have accountable parties for verification?
7. Are criteria for impact, likelihood, acceptance, and escalation clearly defined?
8. Are the methodology and data sources appropriate to the risk level?
9. Are roles for providing information, assessing, approving, and treating clear?
10. Is there a confirmed context record and a mechanism to update it upon change?

If an important answer is "unclear," the assessment team must resolve the gap or explicitly record the limitation before drawing conclusions.

## Self-Check

**Scenario:** A team is tasked with assessing risks for a new human resources management system. The team only examines the application and servers managed by the IT department. During interviews, they discover the system exchanges payroll data with a payroll service provider, uses a centralized identity platform, and stores employee records on a cloud service. The team has not yet identified personal data obligations, has not consulted HR regarding employee onboarding/offboarding processes, and has not agreed on impact criteria.

Determine:

- What needs further clarification in the objectives and scope?
- Which dependencies and stakeholders need to be brought into context?
- What external and internal context is currently missing?
- What assumptions or constraints need verification?
- Which risk criteria need agreement before identification and analysis?
- Which records need confirmation before continuing the assessment?

**Suggested answer:** The team needs to define the decision the assessment supports, such as go-live approval conditions for the HR system. Scope must include payroll data flows, employee records, the identity platform, the cloud service, the payroll provider, and relevant HR processes. Stakeholders include HR, technology, information security, legal/compliance, finance, vendors, and employees. External context must consider data protection obligations, contracts, and service terms; internal context must consider classification policies, access rights, hiring/termination processes, backups, and monitoring. It is necessary to verify data locations and handling, vendor access scope, ability to revoke permissions, and recovery assumptions. Criteria must define impact on personal data, payroll accuracy, HR process disruption, obligations, and reputation, while also stating likelihood scales, acceptance thresholds, and escalation rules. The context record must document objectives, scope, dependencies, stakeholders, assumptions, criteria, methodology, limitations, and approvers.

## Conclusion

Establishing context creates the foundation for targeted, properly scoped, and consistent risk assessment. Organizations must clarify objectives, boundaries, internal and external context, stakeholders, assumptions, constraints, dependencies, criteria, and assessment methodology. This information must align with the decisions to be supported, risk appetite, and the authority of accountable individuals. Context must be documented, confirmed, and updated when conditions change. When this foundation is clear, the results of risk identification, analysis, and evaluation will be far more meaningful for governance and information security risk treatment decisions.
