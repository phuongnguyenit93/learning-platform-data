# Assurance scope

An assurance report is only valuable when readers understand precisely what the organization assessed, where, over what time period, and against what criteria. If the scope is too broad, the assessment team may lack sufficient time and evidence to reach reliable conclusions. If the scope is too narrow, critical systems, units, or dependencies may be missed, causing conclusions not to reflect the full risk the organization needs to manage.

**Assurance scope** defines the boundaries and content of an assurance engagement. Scope specifies the subject matter under evaluation, the requirements or criteria used, the relevant organizational units and systems, the evaluation period, locations, activities, controls, and defined limitations or exclusions. Scope is the foundation for planning, evidence collection, evaluating findings, and phrasing conclusions.

In information security risk governance, assurance scope connects assets, control objectives, responsibilities, and evidence. An appropriate scope must focus on risks and objectives requiring assurance while being clear enough for leadership, risk owners, operational units, and assessors to share the same understanding.

## 1. What is assurance scope?

Assurance is the activity of evaluating information, processes, systems, or controls against suitable criteria and forming a conclusion to increase the confidence of intended users. Assurance scope describes precisely the portion of work covered by that activity.

For example, an organization may request an independent assessment of customer data protection on an e-commerce platform. The scope must define:

- Which systems and environments are examined.
- Which data and business processes are in scope.
- Which controls require evaluation, such as access management, encryption, logging, backups, and incident response.
- Which criteria are used to conclude whether controls are adequate.
- Which internal units and vendors are involved.
- Which operating period is reviewed.
- Which items are excluded and why.
- Which limitations may affect the level of confidence in the conclusion.

Assurance scope is not merely a list of servers or applications. It must indicate **which subject matter is evaluated against which criteria, within which boundaries, and to answer which assurance question**.

A clear scope prevents the misunderstanding that assessment results for one system mean the entire organization is assured. For example, a conclusion regarding one application's configuration does not automatically prove that vendor management, HR processes, or enterprise-wide resilience are also effective.

## 2. Distinguishing assurance scope from related scopes

In a governance program, multiple types of scope may coexist while answering different questions.

| Concept | Content | Primary question |
|---|---|---|
| Assurance scope | Boundaries of the assurance engagement | What content will the assessment provide assurance on? |
| Audit scope | Boundaries of an audit per audit objectives and procedures | What will the audit examine? |
| Risk assessment scope | Scope of assets, activities, and scenarios analyzed for risk | Which risks and for which subjects are evaluated? |
| Control scope | Scope of systems, processes, or activities to which a control applies | Which parts is the control designed to cover? |
| Compliance scope | Scope of subjects and requirements reviewed for compliance | Which units, systems, and obligations must meet requirements? |
| Project scope | Scope of work, deliverables, and boundaries of a project | What will the project execute and deliver? |

These scopes may overlap. For instance, an audit may be a type of assurance activity; a risk assessment may provide inputs to select assurance scope; a control may apply to only part of a system, requiring that part to be identified during planning.

However, the terms should not be used interchangeably. Conducting a risk assessment across an entire platform does not mean an assurance activity examined every control. Likewise, checking compliance with a specific requirement does not automatically yield a conclusion on overall risk governance effectiveness.

## 3. Components of an assurance scope

A sufficiently clear scope typically includes the following components:

| Component | Content to define | Example |
|---|---|---|
| Assurance objective | Question or outcome the assessment needs to support | Assess whether access to customer data is appropriately controlled |
| Subject matter | System, process, information, service, or control reviewed | Customer management platform and access provisioning process |
| Evaluation criteria | Policies, standards, obligations, or benchmarks used for comparison | Internal access control policy and approved requirements |
| Organizational boundary | Units, departments, legal entities, or roles in scope | Platform operations division and IAM team |
| Technical boundary | Applications, infrastructure, environments, interfaces, and dependencies | Production applications, databases, and identity services |
| Data boundary | Data types, classification, flows, and storage locations | Identity data and customer transaction history |
| Geographic boundary | Locations, data centers, regions, or countries involved | Data centers and cloud regions used |
| Evaluation period | Operating timeframe reviewed | From January 1 to December 31 of the assessment year |
| Relevant controls | Controls or processes to evaluate | Provisioning, access review, monitoring, and revocation |
| Third parties | Vendors, subcontractors, or dependent services | Identity and hosting service providers |
| Exclusions and limitations | Uncovered areas and their impact | Source code of a vendor-managed component is not assessed |

Not every assurance engagement needs to describe each component to the same depth. However, if a component could alter scope, evidence collection methods, or conclusion meaning, it must be defined.

## 4. Starting from assurance objectives and questions

Scope should begin by clarifying what the requester needs to know and why the result matters. If the objective is merely written as "assess information security," the team will struggle to determine depth, criteria, and priority subjects.

Objectives can be expressed as questions:

- Are access rights to sensitive data provisioned, reviewed, and revoked per policy?
- Do backup controls enable recovery of critical systems within approved limits?
- Do vendors with access to customer data meet committed security conditions?
- Are production system changes approved, tested, and traceable?
- Is the incident handling process executed within defined timeframes and responsibilities?

Objectives must tie to the decision the result user will make. For example, leadership may need to know whether to continue using a critical vendor, whether a system is ready for production launch, or whether a control requires additional investment.

Once the objective is clear, the team can determine the subject matter, criteria, and necessary evidence. If the assurance question changes mid-engagement, scope must also be reviewed and approved under change management mechanisms.

## 5. Defining the subject matter and assessment boundaries

The assurance subject matter may be a control, process, system, service, unit, or set of interconnected components. Boundaries must be described in a way others can recognize and verify.

### 5.1. Organizational boundary

Identify participating or accountable units and roles:

- Business owning unit.
- Asset and data owners.
- Risk owners.
- Control owners and operators.
- Information security, GRC, and compliance teams.
- Vendors or operational support units.

Clarify whether scope covers the entire unit or only a department, legal entity, or service group. If a process is shared across multiple units, define which part is examined and which part serves as a dependency.

### 5.2. Technical boundary

The system inventory should be specific enough to avoid omitting necessary components. It may include:

- Applications and services.
- Servers, databases, and storage.
- Networks, gateways, and security appliances.
- Identities, service accounts, and authentication systems.
- Development, testing, pre-production, and production environments.
- Integration interfaces and data flows.
- Cloud platforms, containers, or managed services.

Not every environment needs to be in scope. However, if a development environment has access to production data or can deploy changes to production, it may be a material dependency requiring examination.

### 5.3. Data boundary

Identify which data is processed, stored, or transmitted through the subject matter. Data classification helps determine criticality and protection criteria.

For example, assessing a customer platform may require distinguishing identity data, contact details, transaction history, authentication credentials, and de-identified analytics data. Data flows between internal systems and vendors must also be examined if they affect the assurance objective.

### 5.4. Geographic and legal boundaries

Operating or storage locations may affect legal obligations, contracts, privacy, and access to evidence. Relevant countries, regions, data centers, or processing locations must be identified when significant to the objective.

One should not infer that a service operates only in one country based on the vendor's headquarters address. Scope must be based on verified architecture, contracts, and information.

## 6. Selecting evaluation criteria and benchmarks

An assurance activity needs suitable criteria so assessors can compare actual state against requirements or desired outcomes. Criteria may come from:

- Internal policies and standards.
- Approved procedures, guidelines, and configuration baselines.
- Applicable legal and regulatory obligations.
- Contractual terms and service commitments.
- Professional frameworks or standards selected by the organization.
- Approved control objectives and risk thresholds.

Criteria must fit the subject matter and objective. For example, when assessing recoverability, simply checking for backup existence is insufficient; criteria are needed for coverage, integrity, recovery time, recovery point, and test results.

Good criteria should be clear, consistently understood, testable, and consistently applied. If criteria are ambiguous, the team must clarify them before gathering evidence. New criteria should not be invented after seeing results to force conclusions to fit expectations.

### Distinguishing criteria from testing methods

- **Criteria:** conditions or requirements used for evaluation.
- **Method:** way of collecting and analyzing evidence.
- **Procedure:** specific work step performed.
- **Result:** what is verified through evidence.

Example:

| Element | Example |
|---|---|
| Criteria | Privileged accounts must be approved and reviewed periodically |
| Method | Reconcile account list with approval records and review results |
| Procedure | Sample accounts, inspect approver, grant date, and review confirmation |
| Result | Three accounts lack approval evidence in the period |

## 7. Defining the evaluation period and conclusion type

Scope must specify the timeframe to which the conclusion applies. Assessments can be conducted:

- **At a point in time:** verifying configuration or control state on a specific date.
- **Over a period:** examining operation across a span of time.
- **Event-based:** assessing a specific change, incident, transaction, or decision.
- **Phase-based:** assessing a project phase, rollout wave, or transition stage.

This distinction matters because point-in-time evidence does not necessarily prove controls operated effectively all year. For example, today's MFA configuration snapshot only shows current state; concluding on a six-month period requires historical evidence or suitable procedures.

Scope should also clarify the required conclusion type and intended assurance level if the engagement differentiates assurance levels. Conclusions based on limited procedures or small samples should not be phrased as if a comprehensive examination occurred. Users need to understand the extent of work and conclusion limitations.

## 8. Identifying dependent systems and controls

A subject matter may depend on systems or processes outside its direct boundary. If material dependencies are overlooked, conclusions may not reflect how the service actually operates.

For example, an application's access provisioning control may depend on:

- Centralized identity management system.
- HR data on employment status and roles.
- Unit manager approval workflows.
- Logging and alerting platforms.
- Authentication providers or cloud services.

Identify which dependencies directly affect the assurance objective. It is not necessary to bring every related system into detailed testing scope, but enough assessment is needed to understand dependency risks.

Dependencies can be categorized:

| Dependency type | Example | Handling in scope |
|---|---|---|
| Direct | Database used by the application | Include in scope or examine relevant interface controls |
| Shared | IAM service serving multiple applications | Examine shared controls and how the application inherits them |
| Third-party | Hosting or data processing vendor | Define responsibilities, reports, and alternative evidence |
| Business process | Access approval management or transaction confirmation | Examine process parts affecting controls |
| Infrastructure | Network, backup, monitoring, and operating platforms | Identify foundational controls relied upon |

If a shared control is evaluated in another assurance report, the team may consider using those results when scope, period, criteria, and evidence quality match. Applicability conditions, exceptions, and user entity responsibilities must be verified; external reports should not be assumed to cover all internal controls.

## 9. Identifying third parties in assurance scope

Vendors may operate infrastructure, process data, supply software, or execute part of controls. Scope must clarify responsibilities of the organization and the vendor.

Identify:

- Which services are provided and relevant to the assurance objective.
- Which data the vendor receives or processes.
- Primary vendors and material subcontractors.
- Which controls are the vendor's responsibility.
- Which controls the organization must still execute itself.
- Contractual access rights to records, reports, and evidence.
- Scope and period of external assurance reports.
- Relevant exceptions, findings, and remediation actions.

For example, a cloud provider is responsible for data center security, while the customer may still be responsible for access configuration, data classification, key management, and account activity monitoring. Assessing only the vendor without examining customer-side controls can miss critical responsibilities.

If direct examination of the vendor is not possible, clearly state the limitation and identify alternative evidence such as independent assurance reports, certifications, assessment results, contractual terms, or verifiable confirmations. Alternative evidence must be evaluated for scope, period, and reliability.

## 10. Defining exclusions and limitations

A clear scope states both what is covered and what is not covered. Exclusions may arise from objectives, materiality, time constraints, accessibility, contractual rights, or service boundaries.

Examples:

- Not assessing source code of a vendor-managed product.
- Excluding test environments that do not process real data and lack production deployment rights.
- Not assessing physical infrastructure because it is outside direct control, while using appropriate vendor assurance reports.
- Excluding units outside the legal entity stated in the objective.
- Excluding the period prior to system go-live.

Each exclusion must state the rationale, approver, and impact on conclusions. If excluded parts could materially affect the objective, consider adjusting scope or clearly presenting limitations.

Distinguish between:

- **Intentional exclusions:** parts outside the agreed objective or boundary.
- **Access limitations:** parts within the objective where the team cannot access evidence or systems.
- **Method limitations:** parts examined only via specific samples or procedures.
- **Data gaps:** missing data reducing the ability to draw conclusions.

Do not label an in-scope item that could not be examined as "out of scope" merely to avoid recording a limitation. Describe its true nature so users understand coverage.

## 11. Risk-based scoping

Assurance resources are usually limited. Therefore, scope should be prioritized based on risk and importance to decisions.

Factors to consider:

| Factor | Guiding question |
|---|---|
| Asset criticality | If an incident occurs, which activities or objectives are impacted? |
| Current risk level | Is risk high, exceeding appetite, or trending upward? |
| Recent changes | Have systems, vendors, personnel, or architecture changed significantly? |
| Incident history | Have incidents, findings, or control failures occurred? |
| Obligations | Are there mandatory legal, contractual, or reporting deadlines? |
| Dependency level | Does the subject depend on shared services or critical vendors? |
| Prior results | Are there unresolved findings or prolonged exceptions? |
| Required assurance level | What level of conclusion do users need to make decisions? |

A risk-based approach helps focus work on areas with high potential impact. However, do not select only the highest risk scores while ignoring mandatory obligations or approved minimum assurance requirements.

### Prioritization example

An organization has three systems:

| System | Characteristics | Illustrative assurance priority |
|---|---|---|
| Payment platform | Processes critical transactions, holds sensitive data, high availability requirement | High |
| Internal portal | Contains internal documents, low dependency on revenue operations | Medium |
| Test environment | Uses synthetic data, disconnected from production, limited access rights | Lower, unless dependencies or changes increase risk |

This order is only a starting point. If the test environment contains production credentials or direct deployment rights, priority may change. Final scope must be based on evidence and the assurance objective.

## 12. Process for defining and approving assurance scope

This can be executed in eight steps.

### Step 1 – Identify intended users and objectives

Clarify who will use the results, what decisions need to be made, and what assurance questions must be answered. Record requirements from leadership, risk owners, compliance, or stakeholders.

### Step 2 – Gather context

Review information on assets, processes, architecture, risks, incidents, controls, vendors, changes, and prior assessment results. Gather only information relevant to the objective and anticipated scope.

### Step 3 – Define subject matter and boundaries

List units, systems, data, locations, environments, processes, and dependencies. Clearly record organizational, technical, and temporal scope.

### Step 4 – Select criteria

Identify policies, standards, obligations, control objectives, and criteria used for evaluation. Clarify interpretations and required evidence.

### Step 5 – Analyze risk and feasibility

Review criticality, changes, dependencies, access limitations, resources, and timeline. Identify priority areas, exclusions, and risks from scope limits.

### Step 6 – Develop preliminary plan and procedures

Determine how to gather evidence, sample, interview, inspect configurations, test, or use third-party reports. Estimate required resources and skills.

### Step 7 – Independent review and approval

Discuss with subject matter owners, requesters, and stakeholders. Resolve scope conflicts, confirm access rights, and obtain approval from competent authority. Assurance performers must review independence and appropriate competence.

### Step 8 – Communicate and manage changes

Record the approved scope version, notify parties, and establish a change mechanism. When new findings or unexpected limitations emerge, assess impact and request adjustment approval if needed.

## 13. Roles and responsibilities in defining scope

Scoping requires coordination, but accountability must be clear.

| Role | Responsibility |
|---|---|
| Assurance requester | States objectives, assurance questions, users, and decision needs |
| Assurance lead | Develops scope, methodology, resources, and work plan |
| Execution team | Assesses feasibility, collects evidence, and reports limitations |
| Risk owner | Provides risk context and explains objectives and impacts |
| Control owner | Describes control design, operation, scope, and evidence |
| Asset/process owner | Confirms assets, processes, units, and dependencies |
| Legal/compliance | Clarifies legal, contractual obligations, and information-sharing limits |
| Vendor management | Defines services, responsibilities, and access rights to third-party evidence |
| Approver | Approves objectives, scope, exclusions, and material changes |
| Internal audit or independent assurance function | Maintains independence and evaluates per assigned mandate |

System owners can confirm technical component lists, but should not unilaterally exclude a critical component simply because it is hard to access. The assurance lead must evaluate the impact of exclusions on objectives and conclusions.

## 14. Assurance scope description template

A scope description should be concise yet sufficient for readers to understand boundaries and expectations. The following structure can be used:

| Field | Content to record |
|---|---|
| Activity name | Program or assessment name |
| Assurance objective | Assurance question and decision to support |
| Subject matter | System, process, service, information, or control |
| Organizational scope | Units, legal entities, roles, and stakeholders |
| Technical scope | Applications, infrastructure, environments, interfaces, and dependencies |
| Data scope | Data types, classification, and data flows |
| Locations | Relevant locations or regions |
| Criteria | Policies, standards, obligations, and control objectives |
| Evaluation period | Timeframe or point in time reviewed |
| Focus controls | Controls to be evaluated |
| Third parties | Vendors, services, and related responsibilities |
| Exclusions | Uncovered areas and rationale |
| Expected limitations | Access, data, methodology, or resource constraints |
| Deliverables | Reports, findings, recommendations, and conclusion limitations |
| Approval | Approver, date, and scope version |

### Example scope description

> The assurance activity examines access management for the Company's customer management platform in the production environment, covering request, approval, provisioning, review, and revocation processes; the related IAM system; access logs; and identity service provider responsibilities. Evaluation criteria include internal access control policy, authorization standards, and applicable contractual obligations. The evaluation period is six months ending on the approved cut-off date. Scope covers the platform operations division, the IAM team, and unit managers responsible for access attestation. Source code of the vendor-managed platform is excluded from direct testing; this dependency is examined through service documentation and vendor assurance evidence where appropriate. Any access limitations or missing evidence that could affect conclusions will be recorded in the report.

Examples must be tailored to actual systems, criteria, timeframes, access rights, and objectives. Do not copy verbatim without verifying boundaries.

## 15. Managing scope changes during assurance

Approved scope may require adjustment when new information emerges. Common situations:

- Discovering unlisted systems or data flows.
- A subcontractor or shared service having material impact.
- An incident occurring that changes priorities and objectives.
- Inability to access planned evidence or environments.
- Evaluation period or applicable criteria changing.
- Initial findings indicating a need to expand testing.
- Result users changing the question requiring assurance.

When changes occur, clearly record:

1. Old and new scope content.
2. Rationale for change and supporting evidence.
3. Impact on objectives, timeline, resources, and conclusions.
4. Parties to be consulted.
5. Competent approver.
6. Effective date and new version.

Do not silently expand or narrow scope without notification. Expansion can increase time and resources; narrowing can reduce coverage. Users need to know how changes affect the final conclusion.

If an initially out-of-scope area is found to pose severe risk, the team must notify via escalation mechanisms. Urgent remediation may need to occur immediately per incident or risk management procedures, even if the assurance scope has not yet been fully updated.

## 16. Scope limitations and impact on conclusions

An assurance activity can only conclude within the limits of objectives, criteria, and collected evidence. Common limitations:

- Lack of access to necessary systems or data.
- Missing, incomplete, or unverifiable logs.
- Evaluation period too short to assess periodic activities.
- Sampling scope insufficient to support desired conclusions.
- Vendor failing to provide necessary evidence.
- Newly deployed controls lacking sufficient operating time.
- Exclusions having major impact on the assurance objective.

When facing limitations, the team must assess whether alternative procedures can be used. For example, if a vendor service cannot be tested directly, independent reports, contract terms, test results, or other operating evidence may be reviewed. However, alternative procedures are only useful if they support the assurance question and possess appropriate reliability.

If sufficient evidence cannot be gathered, clearly state the limitation and its impact on the conclusion. Do not phrase "no deviations detected" as "no deviations exist" when scope or evidence is insufficient.

## 17. Linking assurance scope to evidence and reporting

Scope is the foundation for evidence planning. Each item in scope must be linked to criteria, procedures, and results.

A traceability matrix can be used:

| Scope / subject | Criteria | Planned procedure | Evidence | Result |
|---|---|---|---|---|
| Access provisioning | Access must be approved before grant | Sample requests and check grant timestamps | Request tickets, approvals, IAM logs | Met / Not met / Limited |
| Access review | Access must be reviewed periodically | Reconcile schedule, lists, and attestations | Review reports and actions | Met / Not met / Limited |
| Access revocation | Unneeded access must be revoked | Reconcile HR data and accounts | Termination records, tickets, revocation logs | Met / Not met / Limited |
| Access monitoring | Critical events must be logged and handled | Check configuration, logs, and alert samples | Configs, logs, handling records | Met / Not met / Limited |
| Identity provider | Responsibilities and commitments must be tracked | Review contracts and assurance reports | Contracts, reports, exceptions | Met / Not met / Limited |

The matrix helps detect in-scope items lacking planned procedures or evidence. It also helps reviewers determine whether a conclusion exceeds the scope of work performed.

The final report should state:

- Objectives and executed scope.
- Criteria and evaluation period.
- Methodology and primary evidence types.
- Findings, deviations, and limitations.
- Exclusions or scope changes.
- Conclusions within defined boundaries.
- Recommendations, action owners, and target dates if within reporting objectives.

## 18. Common mistakes in defining assurance scope

**Describing scope by project name or system name alone.** Related units, environments, data, controls, criteria, and evaluation period must be stated.

**Not defining the assurance question.** Without knowing what decision users need to make, scope easily becomes too broad or lacks focus.

**Selecting systems only while ignoring dependencies.** Identity services, HR, vendors, or logging platforms can directly affect controls.

**Omitting evaluation criteria.** When criteria are unclear, parties may interpret pass or fail differently.

**Using point-in-time evidence to conclude on an entire period.** Point-in-time state assessment must be distinguished from period operation assessment.

**Excluding material items without explanation.** Exclusions can reduce the meaning of conclusions and must be explicitly disclosed.

**Treating vendor reports as covering all responsibilities.** Report scope, period, exceptions, and controls the organization must still operate itself must be checked.

**Failing to manage scope changes.** Unrecorded expansions or reductions can distort expectations and conclusions.

**Equating lack of evidence with non-functioning controls.** Missing evidence is a limitation or finding needing analysis; cause and impact must be determined before concluding on actual effectiveness.

**Drawing conclusions broader than scope.** Conclusions must be commensurate with subject matter, criteria, period, and procedures performed.

## 19. Case study exercise

A financial institution wants to conduct assurance on its digital banking platform after migrating part of its infrastructure to the cloud. The platform consists of a mobile app, APIs, transaction database, IAM system, monitoring service, and an operational support vendor. The objective is to assess whether controls protecting transactions and customer data are appropriately designed and operating.

### Tasks

1. Identify the primary assurance questions and intended users of results.
2. List the organizational, technical, data, and evaluation period boundaries to define.
3. Define suitable criteria for access management, change management, monitoring, and recovery.
4. Point out dependencies and vendor responsibilities.
5. Propose potential exclusions and how to present limitations.
6. Build a matrix connecting subject matter, criteria, procedures, and evidence.
7. State conditions requiring scope change when an unlisted data flow or subservice is discovered.

### Analysis guidance

Result users may include risk leadership, platform owners, compliance, and the board of directors. Assurance questions must focus on the ability to protect transactions and data within the defined scope.

Technical boundaries may cover the mobile app, APIs, database, IAM, monitoring platform, and relevant cloud components. Organizational boundaries should define product, operations, IAM, SOC, vendor management, and business units. Data boundaries must distinguish identity data, authentication credentials, transaction data, and logs. The evaluation period must be long enough to examine periodic controls, not merely configuration on the inspection date.

Criteria may come from internal policies, configuration standards, change management procedures, contractual requirements, and applicable obligations. For the vendor, identify controls they operate, accessible evidence, and the organization's remaining responsibilities.

If application source code is managed by the vendor and cannot be inspected directly, scope must explicitly record the limitation, rationale, and expected alternative evidence. If a new API service processing transaction data is discovered unlisted, the team must assess materiality, impact on objectives, resources, and procedures; then propose a scope change through the approval mechanism.

## 20. Self-check quiz

**Question 1.** What does assurance scope primarily define?

- A. List of project personnel.
- B. Subject matter, criteria, boundaries, and period of the assurance activity.
- C. Budget for purchasing security tools.
- D. All organizational risks without boundaries.

Answer: **B**. Scope indicates what the assurance activity covers and within what boundaries conclusions apply.

**Question 2.** Why must criteria be defined before collecting evidence?

Suggested answer: Criteria provide a consistent basis for evaluating actual state. If criteria are unclear, the team cannot determine what evidence is relevant and conclusions may lack consistency.

**Question 3.** An assessment only checks MFA configuration on the last day of the period. Can it conclude that MFA operated continuously all year?

Answer: **No**. Point-in-time evidence only supports a conclusion about state at that point in time. Concluding on the full period requires historical evidence and appropriate procedures.

**Question 4.** When direct access to a vendor's systems is unavailable, what should the assurance team do?

Suggested answer: Review suitable alternative evidence such as independent assurance reports, contracts, test results, or operational records; evaluate scope and reliability; and clearly state limitations if evidence is insufficient.

**Question 5.** Why must exclusions be disclosed?

Suggested answer: Because exclusions can affect coverage and conclusion meaning. Users need to know what was not evaluated and why.

**Question 6.** When a subservice with material impact is discovered outside the approved scope, how should it be handled?

Suggested answer: Assess impact on objectives and risks, determine required procedures and resources, notify parties, and propose a scope change under proper authority. If urgent risk exists, escalate per the corresponding procedure.

---

A good assurance scope helps performers focus on important risks and helps users understand precisely what conclusions cover. When objectives, subjects, criteria, evaluation period, dependencies, exclusions, and limitations are clearly defined, assurance can collect appropriate evidence, reach well-founded conclusions, and help the organization improve information security risk governance.
