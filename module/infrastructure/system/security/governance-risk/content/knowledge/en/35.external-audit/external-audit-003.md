# Audit Scope and Criteria

In the **External audit** chapter, audit scope and criteria define what an external assessment will examine, where, during which timeframe, and against which requirements conclusions will be drawn. Scope describes the boundaries of the subject matter under evaluation; criteria establish the benchmarks or requirements used to compare evidence and actual outcomes.

In the **SECURITY_GOVERNANCE_RISK** module, accurately defining audit scope and criteria helps organizations demonstrate information security risk governance, accountability, policies, controls, and operational execution. An overly narrow scope risks omitting critical systems, sites, or dependencies; an overly broad scope without adequate resources degrades evaluation quality. Unclear or unsuitable criteria produce inconsistent, indefensible conclusions. Therefore, both elements must be agreed upon early among the auditee, audit client, and independent audit team, and must be documented and controlled whenever changes occur.

## 1. What is an external audit?

An **external audit** is an evaluation conducted by an independent organization or specialist external to the audited entity. In information security and risk governance, an external audit may examine an information security management system, control design and operation, compliance with legal or contractual obligations, and the level of assurance an organization provides to customers and stakeholders.

Depending on purpose, an external audit may be:
- A certification assessment of a management system against a standard.
- An independent assurance engagement over controls or services.
- An audit mandated by a regulator or competent authority.
- An audit conducted by a customer or partner under contract.
- A supplier audit within the supply chain or prior to contracting.
- An assessment under a specific industry program or mandate.

External audits provide an independent perspective on the subject matter. Outcomes can support certification decisions, vendor selection, contract governance, compliance oversight, or control enhancement. The value of outcomes depends on independence, assessor competence, suitable criteria, clear scope, and sufficiently reliable evidence.

An external audit does not automatically prove an organization has zero risk or cannot suffer an incident. Conclusions apply strictly to the defined objective, criteria, scope, period, and procedures. Readers must recognize these boundaries when using reports.

## 2. Distinguishing types of external assessments

Not every activity conducted by an external party carries the same objective or degree of independence.

| Form | Primary objective | Example | Key considerations |
|---|---|---|---|
| Certification audit | Assess conformity with a certification standard | Evaluating an ISMS against ISO/IEC 27001 | Governed by scheme, criteria, scope, and certification rules |
| Independent assurance | Issue a conclusion on a subject matter against agreed criteria | Assurance report on a service's controls | Must define report type, period, and intended users |
| Regulatory audit | Assess fulfillment of statutory or regulatory mandates | Sector-specific information security compliance inspection | Must confirm legal basis, authority, and applicable procedures |
| Customer audit | Inspect a supplier per contract or procurement requirements | Customer reviewing controls of a data-processing vendor | Scope depends on audit rights and contractual clauses |
| Supplier assessment | Evaluate risk and capability prior to or during engagement | Cloud vendor security assessment | May be questionnaires, remote reviews, or on-site checks; not necessarily an independent audit |
| Consulting assessment | Identify gaps and recommend improvements | Security program maturity assessment | Typically advisory; must not be presented as an independent audit conclusion unless conditions are met |

A questionnaire-based vendor assessment can be useful, yet it is not equivalent to an independent audit without appropriate testing procedures, evidence, and assurance. Similarly, a management system certification report does not prove every product or site of the organization falls within the certified scope.

Upon receiving an audit request, clarify the exact form, purpose, and intended report users. This shapes criteria, scope, methodology, evidence depth, and conclusion wording.

## 3. Independence and stakeholder roles

Independence enables assessors to reach objective judgments grounded in evidence. The degree of independence must match the audit type, assessment program, and applicable requirements.

Typical participants include:

| Participant | Role |
|---|---|
| Auditee | Provide information, designate points of contact, facilitate scoped access, and respond to findings |
| Audit client | Define needs, objectives, report recipients, and contractual terms |
| Audit organization | Plan, execute procedures, evaluate evidence, and report |
| Lead auditor | Coordinate the team, confirm plans, manage communications, and oversee conclusions within assigned scope |
| Auditor | Conduct interviews, observations, document inspections, sampling, and record results |
| Technical specialist | Support specialized domains such as cloud, networking, cryptography, or incident response |
| Auditee audit coordinator | Coordinate internal requests, schedules, documents, and responses |
| Process / control owner | Explain design, operation, scope, and evidence |

The auditee is responsible for providing truthful information and agreed support. The organization may clarify facts, supply supplemental evidence, and comment on finding accuracy. However, it must not intervene to predetermine independent conclusions or apply pressure to alter unsupported findings.

The audit organization must disclose or manage conflicts of interest as required, protect received information, and issue conclusions strictly within its competence, procedures, and evidence.

## 4. Core components of an audit

Before defining detailed scope, it helps to understand the building blocks of an audit.

| Component | Question to answer | Example |
|---|---|---|
| Audit objective | What conclusion is the audit aiming to reach? | Assess whether the ISMS meets selected criteria |
| Subject matter | What content or activity is being evaluated? | ISMS, access controls, data center operations |
| Criteria | Which requirements serve as benchmarks? | Standards, policies, regulations, contracts |
| Scope | Where, over what timeframe, and within what boundaries is the subject bounded? | Units, sites, services, systems, and audit period |
| Evidence | What information supports the conclusion? | Policies, configurations, logs, tickets, test results |
| Audit procedures | How will the auditor test? | Interviews, observation, record inspection, sampling, testing |
| Responsible party | Who is accountable for the evaluated subject matter or information? | Executive management, ISMS owner, service owner |
| Intended users | Who will rely on the report? | Board of directors, customers, regulators, service buyers |
| Conclusion or report | How will results be phrased and issued? | Findings report, conformity conclusion, or assurance report |

When objectives are unclear, scope and criteria easily expand or contract arbitrarily. When intended users are unclear, teams may collect excessive data or omit details needed for decision-making.

## 5. What does audit scope encompass?

Scope defines the practical boundaries of the evaluation. In information security audits, scope typically combines multiple dimensions.

### 5.1. Organizational scope

Defines legal entities, units, departments, business lines, or responsible teams. Clarify which units are included, which are excluded, and relationships between them.

For example, scope may include the technology center, security operations, risk management, and customer support handling data for the evaluated service.

### 5.2. Geographic and physical scope

Defines offices, data centers, backup sites, operational facilities, and relevant supplier locations. In cloud environments, clarify service regions, tenants, accounts, or data processing zones where they impact criteria.

### 5.3. Service and process scope

Defines services, products, business processes, and supporting operations under evaluation—for instance, payment platforms, order processing, customer record storage, identity management, or security monitoring services.

### 5.4. System and technology scope

May include:
- Applications, APIs, and integration platforms.
- Servers, endpoints, and network devices.
- Databases, data warehouses, and storage systems.
- Cloud infrastructure, containers, and virtualization platforms.
- IAM, MFA, PAM, and key management systems.
- SIEM, EDR, monitoring tools, and response platforms.
- Backup, recovery, and redundancy systems.

Describe production, non-production, and any environments holding live data. Avoid vague phrases like "all IT systems" without verifiable inventories and boundaries.

### 5.5. Data scope

Identify data types processed, stored, or transmitted within scope: personal data, customer data, payment data, credentials, trade secrets, or internal data. Data scope governs protection requirements, access rights, retention, incident handling, and legal duties.

### 5.6. Control scope

Specify controls and activities to be assessed, such as access management, change management, vulnerability management, backups, incident response, supplier management, risk governance, and compliance monitoring.

### 5.7. Temporal scope

Define the audit period, data cut-off date, on-site testing dates, and timeframe evidence must span. A design audit may examine point-in-time status; an operating effectiveness audit must examine a period aligned with control frequency and evaluation goals.

## 6. Defining scope boundaries and interfaces

Boundaries must clearly distinguish what is in scope, what is out of scope, and how interfaces are handled.

A solid scope description should answer:
- Which unit or legal entity is accountable?
- Which services are delivered and to which customer segments?
- Which processes fall in scope end-to-end?
- Which systems support the service?
- Which systems and parties handle data flows?
- Which locations or environments are included?
- Which activities are executed by suppliers?
- How are interfaces with out-of-scope systems controlled?

For example, in a payment service audit, the payment application is in scope while the HR system may not be directly in scope. Still, HR data triggers access provisioning and revocation, so the HR–IAM interface may still need review to evaluate access controls.

An out-of-scope system does not mean all its dependencies can be ignored. If an external system significantly impacts the security or availability of the audited subject matter, interfaces, responsibilities, and related evidence must be evaluated.

## 7. Scope and shared responsibility with third parties

Modern services frequently rely on cloud providers, outsourced SOCs, payment processors, development contractors, or data centers. Audit scope must delineate responsibilities between the organization and third parties.

| Component | Example vendor responsibility | Example customer organization responsibility |
|---|---|---|
| Cloud infrastructure | Protect data centers, physical layer, and platform services per delivery model | Configure tenants, identities, data, permissions, and deployed workloads |
| SaaS application | Operate platform, patch underlying stack, and maintain infrastructure controls per contract | Manage users, configurations, authorization, and uploaded data |
| Outsourced SOC | Monitor agreed log sources per SLA | Define log sources, handle alerts, execute response decisions, and oversee SLA |
| Software developer | Execute development and testing per contract | Approve requirements, control changes, accept deliverables, and manage releases |
| Data center | Protect physical facility and site access controls | Manage organizational equipment, data, configurations, and operational access |

Shared responsibility models must be defined per specific service and contract. Never assume a vendor bears full security responsibility merely because a service is outsourced.

When auditing a third-party-dependent service, inputs may include:
- Contracts and security addenda.
- Responsibility boundary descriptions.
- Vendor assurance reports.
- Relevant assessment results or certifications.
- SLAs, incident reports, and exercise outcomes.
- Configuration and operational evidence controlled by the organization.
- Vendor oversight and finding remediation records.

Verify reporting periods, services, locations, exceptions, and scope of third-party reports. A vendor report supports evaluation but does not automatically substitute for all audit procedures over the organization's own obligations.

## 8. Defining the audit period and milestones

The audit period must match objectives, control frequencies, and expected conclusion types.

Typical milestones defined:
- Start and end dates of the evaluated period.
- Cut-off date for asset and system inventories.
- Data and log extraction dates.
- Document inspection, interview, and observation dates.
- Sampling period.
- Follow-up request handling dates.
- Closing meeting and expected report issuance dates.

Distinguish the **audit period** from the **audit execution dates**. For instance, an audit conducted in May may evaluate control operations from January through April. May evidence does not automatically prove controls operated fully over the preceding four months.

If criteria require quarterly controls, specify which quarters fall in scope and how incomplete periods are handled. For newly launched systems, state actual operational dates to prevent extrapolating conclusions into periods lacking data.

## 9. What are audit criteria?

**Audit criteria** are the set of requirements or benchmarks used to compare evidence and evaluate conformity of the subject matter.

Criteria may derive from:
- Laws, decrees, regulations, and competent authority mandates.
- Selected standards or practice frameworks.
- Internal organizational policies, standards, and procedures.
- Contractual clauses, SLAs, and customer requirements.
- Certification or assurance program rules.
- Approved control objectives and measurement criteria.

Criteria must be stated specifically enough for assessors and the organization to interpret identically. For example, "good data protection" is too broad. A verifiable criterion is: "Access to customer data is provisioned upon approval, reviewed on a defined schedule, and revoked when no longer needed."

## 10. What makes criteria suitable?

Criteria should possess the following attributes:

| Attribute | Meaning | Verification question |
|---|---|---|
| Relevant | Aligned with audit objective and subject matter | Do the criteria measure what actually needs evaluation? |
| Complete | Cover critical dimensions of the subject matter | Are material requirements or critical interfaces omitted? |
| Reliable | Consistently applicable and supporting repeatable conclusions | Would two auditors interpret and apply the criteria equivalently? |
| Neutral | Not designed to bias outcomes in one direction | Are criteria skewed or creating unfair advantages? |
| Understandable | Clearly phrased with definitions and boundaries | Do readers understand the exact conditions for compliance? |
| Accessible | Stakeholders can know which criteria apply | Were criteria provided and explained prior to evaluation? |
| Verifiable | Evidence can be gathered to evaluate | Do suitable data or procedures exist to determine fulfillment? |

Ambiguous criteria invite disputes over conclusions during the audit. Before starting, clarify terminology, interpretations, measurement units, applicability boundaries, and exception handling.

## 11. Common criteria sources in information security audits

An audit may draw on one or multiple criteria sources. Versions and applicable sections must be explicitly recorded.

| Criteria source | Commonly examined content | Usage notes |
|---|---|---|
| ISO/IEC 27001 | Requirements for an Information Security Management System (ISMS) | Identify exact version and certification scope |
| ISO/IEC 27002 | Guidance on information security controls | Control guidance; define how it translates into specific audit criteria |
| ISO/IEC 27005 | Guidance on information security risk management | Supports evaluating risk processes; specify explicit audit criteria |
| NIST Cybersecurity Framework | Outcomes and capabilities across govern, identify, protect, detect, respond, and recover | Reference framework; select version and expected outcomes |
| NIST SP 800-53 | Catalog of security and privacy controls | Define baseline, tailoring, and control scope |
| SOC 2 Trust Services Criteria | Criteria for security, availability, processing integrity, confidentiality, and privacy within scope | Distinguish report type, period, and covered systems/services |
| PCI DSS | Requirements protecting payment card data environments | Applicable only where the organization and environment fall within scope |
| Internal policies | Requirements issued by the organization | Check version, approval, effective date, and communication |
| Contracts / SLAs | Commitments to customers or vendors | Identify obligations, exceptions, deadlines, and execution evidence |
| Legal regulations | Mandatory duties under applicable law | Confirm legal entity scope, activities, and effective dates |

Do not list multiple standards in a plan merely to convey broad coverage. Each criterion needs a rationale, version, specific clause or requirement, and linkage to the audit subject matter.

A reference framework does not automatically become a legal mandate. Conversely, a legal or contractual requirement may be mandatory even if excluded from the standard selected for certification.

## 12. Distinguishing criteria, controls, and evidence

Three concepts are frequently conflated:

- **Criteria** describe the condition or requirement to be met.
- **Controls** are the mechanisms, activities, or processes the organization uses to meet the requirement.
- **Evidence** is the information demonstrating how the control is designed, implemented, and operated.

Example:

| Component | Access review example |
|---|---|
| Criteria | Access permissions must be periodically reviewed and inappropriate permissions addressed |
| Control | System owners review permission lists quarterly, approving retention or revocation |
| Evidence | Account population, owner confirmations, revocation tickets, IAM logs, and check records |

One criterion may be satisfied by multiple controls. One control may also support multiple criteria. Evidence must link clearly to both the requirement and actual operations to prevent conclusions based on mismatched documents.

## 13. Building a criteria-to-control matrix

A matrix translates criteria into testable items and assigns ownership.

| Field | Description |
|---|---|
| Criteria ID | Criterion identifier |
| Source | Source: standard, law, contract, or policy |
| Version / effective date | Version or effective date |
| Requirement | Specific requirement |
| Scope reference | System, service, data, or unit scope |
| Control ID | Control ID satisfying the requirement |
| Control owner | Control owner |
| Expected evidence | Expected evidence |
| Audit procedure | Testing procedure |
| Sampling approach | Sampling method if applicable |
| Result | Pass, fail, partial, insufficient evidence, or justified not applicable |
| Finding reference | Finding ID if applicable |
| Rationale | Explanation of interpretation or limitations |

Abbreviated example:

| Criteria ID | Requirement | Control | Evidence |
|---|---|---|---|
| CR-01 | Privileged access granted only with approval | Provisioning workflow and IAM | Tickets, approvals, provisioning logs |
| CR-02 | Access reviewed periodically | Access review | Population, confirmations, revocation logs |
| CR-03 | Vulnerabilities assessed and remediated | Vulnerability management | Scan reports, SLAs, tickets, and re-scan results |
| CR-04 | Data recoverable per targets | Backup and recovery | Backup reports, restore tests, RTO/RPO |
| CR-05 | Changes controlled | Change management | Requests, impact assessments, approvals, testing |

Review the matrix to uncover unaddressed requirements, controls lacking evidence, or evidence not supporting criteria. Gaps must be documented and handled before or during the audit as agreed.

## 14. Applying a risk-based and materiality approach

Not all assets or controls carry equal importance. Audit scope and procedures should concentrate where impacts on organizational objectives, data, customers, and obligations could be significant.

Materiality assessment factors:
- Data sensitivity and value.
- Impact of service disruption.
- Threat exposure.
- Access permissions and privilege levels.
- Transaction volume or customer count.
- Legal and contractual obligations.
- Supplier dependency level.
- History of incidents, findings, and control failures.
- Pace of technological and process change.
- Detection and recovery capabilities during incidents.

A risk-based approach supports prioritizing resources and sample selection. However, mandatory requirements or agreed-in-scope audit clauses must never be skipped merely because internal assessments rate the risk low.

## 15. Materiality and impact thresholds in audits

**Materiality** is the degree to which a deviation, omission, or piece of information could influence the judgment or decisions of report users. Determining materiality depends on the audit type, criteria, subject matter, and applicable program.

In information security audits, materiality is not purely financial. An issue may be material if it:
- Affects sensitive data or privacy.
- Disrupts critical services.
- Creates potential for unauthorized privileged access.
- Breaches legal or contractual obligations.
- Disables a key control.
- Indicates a systemic or recurring issue.
- Undermines report independence or reliability.

Distinguish materiality thresholds from internal risk thresholds. Risk thresholds guide organizational governance decisions; audit materiality anchors how significant deviations are evaluated relative to objectives and report users. The two concepts relate but are not necessarily identical.

## 16. Risk-based scoping methodology

A practical workflow may include:

1. Define objectives and report users.
2. Inventory services, processes, assets, data, and relevant units.
3. Identify legal, contractual, and certification program obligations.
4. Analyze risks and materiality of each component.
5. Identify external dependencies and interfaces.
6. Select targets for deep testing and sampling approaches.
7. Define exclusions and rationale.
8. Assess feasibility regarding timeline, staffing, and access rights.
9. Agree on scope with authorized parties.
10. Document scope version and change control mechanisms.

Never rely on a single risk score to dictate the entire scope. Mandatory obligations, system interconnections, non-financial impacts, and third-party dependencies must also be weighed.

## 17. Defining inclusions and exclusions

Scope must explicitly state what is included and excluded. Every exclusion requires a rationale, approver, and impact assessment on conclusions.

Example:

| Component | Decision | Rationale / handling |
|---|---|---|
| Online payment service | Included | Primary audit subject matter |
| Shared IAM | Included via relevant interfaces | Provisioning and authentication directly affect the service |
| Outsourced data center | Evaluated via vendor controls and suitable reports | Organization does not directly operate physical facilities |
| HR system | Not fully evaluated; HR–IAM data interface tested | Only the portion triggering provisioning/revocation falls in scope |
| Test environments without live data | May be excluded with justification | Must verify no direct impact on production or criteria |
| Backup systems | Included if supporting critical services | Must test recoverability and relevant configurations |

Exclusions must never be used to conceal problem areas. If exclusions constrain the ability to conclude, document this clearly in plans and reports. Certain certification schemes or regulations impose strict rules on scope and exclusion eligibility; follow applicable program rules.

## 18. Defining populations and sampling

Auditors typically cannot inspect every transaction or execution. Sampling focuses procedures yet requires valid populations and transparent selection.

A **population** is the complete set of items eligible for selection within the defined scope and period. Examples:
- All privileged access requests within the quarter.
- All production changes across six months.
- All access reviews executed during the period.
- All suppliers processing in-scope customer data.

A sampling plan must define:
- Source and completeness of the population.
- Period and scope.
- Sampling methodology.
- Sample size and rationale.
- Risk cohorts requiring representation.
- Criteria for exclusion or replacement.
- How deviations and sample expansion are evaluated.

Never pick convenient or pre-passed items. When the auditee compiles sample records, supply the complete population so the auditor can make independent selections per plan.

Sample outcomes do not automatically generalize to the entire population in every case. Reports must describe methodology and appropriate extrapolation limits.

## 19. Defining criteria for special scenarios

Certain contexts require tailored criteria or supplemental interpretation.

### 19.1. Cloud and outsourced services

Clarify service models, data regions, responsibility boundaries, dependent services, subcontractors, and available assurance reports. Criteria must cover parts directly controlled by the organization and parts verified through providers.

### 19.2. Legacy systems

Identify requirements that cannot be met immediately, compensating measures, exception scope, and expiration dates. The audit must verify both exception decisions and evidence that risks remain monitored.

### 19.3. Personal data

Define data processing roles, purposes, data categories, access permissions, retention, sharing, and applicable obligations. Criteria must align with operations and relevant privacy laws.

### 19.4. High-criticality services

Evaluate availability, RTO/RPO, recovery capacity, dependencies, and exercises. Do not merely verify documented plans; assess actual test results.

### 19.5. Suppliers and supply chain

Identify critical suppliers, dependent services, subcontractors, notification clauses, and monitoring evidence. Criteria must clarify cross-party responsibilities and limits of third-party reports.

## 20. Conducting a scoping meeting

A scoping meeting aligns objectives, scope, criteria, schedules, and points of contact before detailed procedures begin.

Discussion agenda:
- Purpose and intended report users.
- Audit type and required independence level.
- Subject matter and expected deliverables.
- Criteria, versions, and interpretations.
- Units, sites, services, systems, and data.
- Audit period and milestones.
- Third-party dependencies and access rights.
- Methodology, sampling, and evidence expectations.
- Rules for handling sensitive information.
- Points of contact, interview schedules, and response responsibilities.
- Mechanisms for handling findings, disagreements, and scope changes.
- Report format, result classifications, and target issuance date.

Meeting minutes must record decisions, open items, owners, and deadlines. Never treat simply sending an audit schedule as proof that parties fully agreed on scope.

## 21. Audit plan and testing procedures

Once scope and criteria are set, the audit team builds an appropriate plan. Plans typically describe:
- Objectives and criteria.
- Scope and exclusions.
- Team members, roles, and required expertise.
- Methodology and procedures.
- Work, interview, and observation schedule.
- Required documents and data.
- Sampling methodology.
- Finding documentation methods.
- Issue communication and escalation mechanisms.
- Confidentiality and record retention requirements.

Procedures may include:
- Interviewing responsible personnel.
- Inspecting documents and records.
- Observing activities.
- Inspecting configurations or logs.
- Reconciling data across sources.
- Sampling transactions or executions.
- Technical testing within authorized boundaries.
- Third-party confirmations where appropriate.

Technical testing scope must be pre-approved, specifying target systems, timing, impact limits, emergency contacts, and stop conditions. Never assume every audit authorizes active scanning or penetration testing.

## 22. Managing changes to scope and criteria

During an audit, teams may uncover new systems, organizational shifts, missing access, or criteria ill-suited to actual subjects. All material changes must be evaluated and documented.

A change workflow should include:
1. Describe the change request or rationale.
2. Assess impact on objectives, timeline, resources, and conclusions.
3. Evaluate impact on independence and feasibility.
4. Check contracts, certification schemes, or applicable mandates.
5. Agree with authorized parties.
6. Update versioned scope, criteria, or plans.
7. Notify participants and relevant owners.
8. Archive decisions and rationale.

Never quietly add or drop systems from scope while procedures are underway. If a change prevents achieving audit objectives, report the limitation or agree on a separate engagement.

## 23. Scope limitations and evidence limitations

An audit may encounter limitations due to missing data, inaccessible sites, supplier inspection bans, purged logs, or changed systems. Distinguish:
- **Agreed scope exclusion:** items excluded from scope at the outset.
- **Access limitation:** in-scope items that the auditor cannot fully inspect.
- **Missing evidence:** the organization fails to supply required evidence.
- **Procedural limitation:** planned testing methods cannot be executed.
- **Period limitation:** data does not span the full period under evaluation.

Document each limitation with its cause, impact, and alternative measures considered. Never state a control passed without sufficient evidence to evaluate it. Reports must explain inconclusive areas and their impact on overall results per audit program rules.

## 24. Linking scope, criteria, and the Risk Register

The Risk Register helps organizations pinpoint focus areas and explain why a system or control carries high priority. However, the Risk Register does not replace audit criteria.

Linkage approach:

| Risk information | Scoping implication | Impact on criteria and procedures |
|---|---|---|
| Critical assets | May require inclusion or deeper testing | Inspect protection controls and recoverability |
| Above-appetite risks | Prioritize evaluation and governance review | Inspect approvals, actions, and monitoring |
| High-risk suppliers | Review third-party interfaces and obligations | Inspect due diligence, contracts, and monitoring |
| Prolonged exceptions | May signal compliance or control gaps | Inspect expiration, approvals, compensating controls, and closure |
| Repeated control failures | May require larger samples or root cause checks | Inspect corrective actions and effectiveness |
| Major incidents | May impact period, scope, or procedures | Inspect response, evidence, and post-incident changes |

Audit criteria must be established independently based on objectives and applicable requirements. Internal risk informs prioritization and procedure design; it must never be used to bypass mandatory criteria.

## 25. Reporting results against scope and criteria

Reports must enable readers to see clearly what conclusions apply to and what they exclude.

A report typically describes:
- Audit objectives.
- Subject matter and scope.
- Criteria and versions.
- Period and execution dates.
- Methodology and sampling limits.
- Examined systems, locations, or processes.
- Scope exclusions or limitations.
- Summary of evidence and findings.
- Conclusions against criteria.
- Corrective actions or management responses if applicable to the report type.
- Issuer, issue date, and intended users.

Conclusions must remain bounded to procedures actually executed. If an audit tested only selected systems and transaction samples, do not state the entire organization underwent comprehensive verification. If a report covers a past period, do not cite it to assert current status after major unevaluated changes.

## 26. Roles and responsibilities in defining scope

| Role | Responsibilities |
|---|---|
| Audit client | Define objectives, users, and assurance needs |
| Lead auditor | Coordinate scope, criteria, planning, and procedures |
| Auditor | Propose procedures, assess accessibility, and gather evidence |
| Auditee audit coordinator | Coordinate contacts, schedules, documents, and minutes |
| ISMS owner / GRC | Provide ISMS scope, risks, internal criteria, and governance records |
| Risk owner | Explain risks, critical assets, and treatment decisions |
| Control owner | Describe controls, operational scope, and evidence |
| Asset / service owner | Confirm systems, data, locations, and dependencies |
| Legal / Compliance | Clarify legal, contractual obligations, and sharing restrictions |
| Procurement / Vendor management | Provide contracts and vendor information |
| Authorized management | Approve resources, access rights, and organizational scope changes |

Final authority must follow organizational governance and audit terms. An audit coordinator must never unilaterally exclude systems or accept risks on behalf of owners and authorized leadership.

## 27. Example: defining scope and criteria for a payment service ISMS audit

An enterprise operating an online payment platform seeks an independent assessment of its service's information security management system. The service processes customer data, integrates with banks, and runs on cloud infrastructure.

### 27.1. Objective

Evaluate whether the management system and controls supporting the payment service met selected criteria during the audit period; identify nonconformities and improvement opportunities per the assessment program.

### 27.2. Subject matter and scope

| Component | Planned scope | Rationale |
|---|---|---|
| Units | Payment service operations, information security, risk management, and customer support | Units operating and governing the service |
| Services | Online payment platform and integration APIs | Primary subject matter |
| Systems | Production apps, IAM, SIEM, databases, backups, and change management | Support security and operations |
| Data | In-scope customer and transaction data | Subject to protection and access controls |
| Locations | Operational offices and cloud environments utilized | Where service governance and processing occur |
| Third parties | Cloud provider and SOC vendor | Affect infrastructure and monitoring |
| Period | 12 months preceding the audit date, as agreed | Sufficient to inspect periodic activities within the term |

### 27.3. Criteria

Criteria may include:
- Requirements of the ISO/IEC 27001 version selected by the certification or audit program.
- Internal information security policies and standards effective during the period.
- Security clauses and SLAs in customer, banking, and vendor contracts.
- Legal obligations governing in-scope operations and data.
- Additional control criteria agreed with the audit client.

Each criterion must specify source, version, exact clause or requirement, applicability scope, and expected evidence. Avoid blanket claims like "compliant with ISO, NIST, and law" without detailing what is assessed.

### 27.4. Exclusions and interfaces

Test environments holding no live data may be excluded with justification and no impact on production. The HR system lies outside direct scope, yet the HR-to-IAM provisioning and revocation interface remains tested. The cloud provider's physical infrastructure is assessed via appropriate vendor reports and evidence; tenant configurations and access managed by the enterprise stay directly in scope.

### 27.5. Procedures and evidence

| Topic | Planned procedures | Evidence |
|---|---|---|
| ISMS governance | Interviews, policy and minute inspection | Policies, objectives, management review minutes |
| Risk management | Record inspection and decision sampling | Risk Register, assessments, treatment plans, approvals |
| Access management | Sample provisioning and periodic reviews | Tickets, approvals, population, IAM logs |
| Vulnerability management | Reconcile scan reports with remediation tickets | Scanner reports, SLAs, re-scan results |
| Backup and recovery | Inspect jobs and restore test results | Backup logs, restore tests, drill records |
| Incident response | Inspect incident records and drills | Incident records, timelines, lessons learned |
| Suppliers | Inspect contracts and oversight | Due diligence, SLAs, assurance reports, periodic reviews |

### 27.6. Managing limitations

If a supplier denies direct auditor access, identify alternative evidence such as independent assurance reports, contract clauses, confirmations, and internal monitoring outcomes. If alternative evidence cannot satisfy criteria, document the limitation in the conclusion.

This example shows scope must encompass systems, processes, and interfaces genuinely impacting the service. Criteria must be specific and testable; reports must state areas evaluated via third-party evidence and remaining limitations.

## 28. Common mistakes

- **Overly broad scope:** writing "all IT" without inventories of systems, services, and locations.
- **Scoping solely by org chart:** overlooking suppliers, shared systems, or outsourced processes.
- **Omitting audit periods:** using current evidence to conclude across a full year.
- **Vague criteria:** using phrases like "good security" without testable requirements.
- **Conflating criteria with controls:** failing to identify which benchmark evaluates conformity.
- **Listing unapplied standards:** dropping frameworks into plans without choosing versions or clauses.
- **Ignoring legal and contractual duties:** focusing solely on voluntary standards.
- **Unjustified exclusion of critical systems:** leaving coverage gaps in conclusions.
- **Overlooking third-party interfaces:** assuming vendors hold total accountability.
- **Undefined populations:** sampling from incomplete or unverified lists.
- **Uncontrolled scope changes:** discovering additional systems without updating plans.
- **Omitting limitations:** creating the impression that every area was inspected.
- **Confusing audit with consulting:** letting the auditee predetermine independent conclusions.
- **Unlinked criteria and evidence:** collecting bulky documentation that fails to prove specific requirements.

## 29. Self-check before starting an external audit

Before finalizing an audit plan, verify:

1. Are objectives, audit type, and report users clearly defined?
2. Are the subject matter and responsible party identified?
3. Are organizational, location, service, system, data, and period scopes specific?
4. Are boundaries with suppliers, cloud providers, and shared systems documented?
5. Do inclusions and exclusions carry rationale, approvers, and impact assessments?
6. Do criteria include sources, versions, effective dates, and explicit requirements?
7. Are criteria relevant, complete, neutral, understandable, and verifiable?
8. Have legal, contractual, and certification scheme requirements been addressed?
9. Is every criterion mapped to controls, procedures, and expected evidence?
10. Are populations, sampling methods, and extrapolation limits clear?
11. Are access rights, data security, and testing conditions agreed upon?
12. Is there a change control process for scope and criteria?
13. Are limitations and inconclusive items documented?
14. Are roles, contacts, schedules, and response responsibilities assigned?

Audit scope and criteria form the foundation for meaningful external assessment conclusions. When objectives, boundaries, periods, criteria sources, responsibilities, and procedures are clearly aligned, organizations can prepare focused evidence, protect sensitive information, manage limitations transparently, and leverage audit results to strengthen information security risk governance.
