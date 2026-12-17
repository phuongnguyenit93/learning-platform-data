# Capstone: Defining Governance Scope

An information security risk governance program can only operate effectively when the organization clearly knows what it is governing, which objectives it serves, which units and activities it applies to, and what resources and authorities it relies upon. If the scope is too narrow, critical risks may fall out of sight; if the scope is too broad or lacks boundaries, accountability becomes fragmented, data is difficult to collect, and decisions cannot be executed consistently.

**Defining governance scope** is the process of determining the context, objectives, boundaries, entities, stakeholders, obligations, dependencies, decision-making rights, and expected outcomes of information security risk governance activities. Scope establishes the basis for the organization to design its governance structure, assign roles, define risk appetite and risk criteria, establish policies, select controls, monitor residual risk, and provide evidence to leadership or auditors.

In this capstone, learners take the role of a GRC team tasked with establishing governance scope for a business service. The team must gather information, define boundaries, clarify what is in scope and out of scope, map dependencies, identify stakeholders and obligations, propose decision-making mechanisms, and present a scope record that leadership can review and approve.

Governance scope is not merely a list of IT systems. It encompasses business objectives, processes, people, data, technology, locations, suppliers, obligations, decisions, and relationships among parties. A boundary is only valuable when the organization can explain why it was chosen, who is accountable, and how interfaces with out-of-scope components are handled.

## Learning Objectives

After completing this lesson and practice exercise, learners can:

- Explain the role of governance scope in information security risk governance.
- Distinguish governance scope from ISMS scope, audit scope, project scope, and technical scope.
- Analyze internal and external context as well as business objectives to determine an appropriate scope.
- Identify the entities, processes, organizational units, assets, data, technologies, locations, and suppliers that must be covered.
- Identify stakeholders, obligations, interfaces, dependencies, and risks arising from components outside the boundary.
- Establish criteria for including entities in scope or excluding them from scope.
- Record assumptions, limitations, exclusions, and corresponding governance measures.
- Propose roles, decision-making authority, oversight mechanisms, and reporting flows.
- Prepare a scope record that can be traced, verified, approved, and updated.
- Present and defend scope choices using risk-based reasoning.

## 1. Capstone Context and Requirements

Assume the organization assigns the GRC team the task of establishing governance scope for a critical business service. Leadership wants a consistent mechanism to:

- Identify assets and activities that need protection.
- Define risk appetite and escalation thresholds.
- Assess risks and impacts.
- Decide whether to treat, accept, transfer, or avoid risks.
- Monitor residual risk and control effectiveness.
- Develop policies, delineate responsibilities, and provide evidence.
- Report risk status to authorized decision-makers.

The GRC team cannot start by picking a list of controls and assigning them to organizational units. First, the team must understand what objectives the organization is trying to achieve, which services are critical, what could disrupt or cause harm, who holds decision-making authority, and which dependencies may lie outside direct control.

### Mandatory Deliverables

The capstone record must include:

1. Statement of governance purpose and objectives.
2. Internal and external context.
3. Scoping criteria and principles.
4. Organizational, functional, process, data, technology, location, and supplier boundaries.
5. List of in-scope entities.
6. List of excluded entities and rationale.
7. Stakeholders and relevant obligations.
8. Map of interfaces, dependencies, and information flows.
9. Governance structure, roles, and decision-making authority.
10. Assumptions, limitations, exceptions, and residual risks created by the scope.
11. Mechanisms for approval, monitoring, reporting, and scope change management.
12. Evidence and verification plan.

## 2. What Is Governance Scope?

Governance scope describes the part of the organization and its activities that the risk governance mechanism will cover. It answers fundamental questions:

- Which objectives is governance established to support?
- Who is accountable and who holds decision-making authority?
- Which activities, assets, organizational units, and relationships need to be governed?
- Which risks need to be examined and against what criteria?
- Which obligations need to be met?
- Which dependencies lie outside direct control?
- What information needs to be reported and to whom?
- How are boundaries approved, maintained, and changed?

### Scope Is a Governance Decision

Scope determines where governance accountability begins, where it ends, and how interfaces are handled. This is a decision that affects resources, authority, level of oversight, auditability, and residual risk.

For example, if a business service uses a cloud platform operated by a provider, the physical infrastructure may lie outside the organization's direct operational control. However, the cloud service remains a critical dependency that must be brought into governance scope through supplier selection, contracts, assurance reviews, SLA monitoring, configuration management, access rights, data governance, and an exit plan.

### Scope Must Align with Objectives

There is no single right scope for every organization. Scope must align with objectives, risk level, business model, legal and contractual requirements, resources, and execution capability. A small organization may start with critical services and assets, then expand according to an approved roadmap.

## 3. Distinguishing Types of Scope

Different types of scope may overlap, but they serve different purposes.

| Scope Type | Key Question | Example |
|---|---|---|
| Governance scope | Which organizational units, decisions, and activities does the risk governance mechanism cover? | Payment service, business groups, data, platforms, suppliers, and oversight mechanisms |
| ISMS scope | Which organizational units, locations, activities, and interfaces does the information security management system apply to? | The ISMS of the unit operating the service and supporting activities |
| Audit scope | Which targets, period, criteria, and controls will the audit evaluate? | Audit of access management over a specific period |
| Project scope | Which deliverables, outcomes, and work packages will the project produce? | Deploying an IAM platform for three applications |
| Technical scope | Which systems, networks, environments, accounts, and technical components are examined? | Server clusters, APIs, databases, and cloud environments |
| Regulatory scope | Which legal or regulatory obligations apply to operations and data? | Personal data protection, payment, and record retention requirements |
| Supplier scope | Which suppliers, outsourced services, and dependency chains require governance? | Cloud provider, payment gateway, SMS service, and support center |

### Why Governance Scope Should Not Be Equated with Technical Scope

A technical scope may list servers, networks, APIs, and databases, but it does not indicate who accepts risk, who approves exceptions, who is accountable to customers, or who ensures contractual obligations are met. Governance must cover both decision-making authority and accountability.

### Why Governance Scope Should Not Be Equated with Audit Scope

An audit typically has defined objectives, criteria, and a specific period. Governance is an ongoing operating mechanism encompassing multiple processes and many types of decisions. Audit results are inputs to governance, not the entirety of governance scope.

## 4. Starting from Business Objectives

Scope should begin by identifying the business service or outcome that needs protection. Without knowing which activities create value, the team will struggle to assess materiality and dependencies.

### Identifying Objectives

Objectives may include:

- Maintaining services and committed service levels.
- Protecting the confidentiality, integrity, and availability of information.
- Meeting legal, contractual, and industry regulatory obligations.
- Limiting fraud, abuse, and unauthorized access.
- Ensuring recovery capability after incidents.
- Supporting investment decisions and resource allocation.
- Providing reliable evidence to leadership, customers, and auditors.

### Distinguishing Business Objectives and Governance Objectives

Business objectives describe the outcomes a service must achieve, such as processing transactions accurately and on time. Governance objectives describe how the organization directs, oversees, and makes decisions regarding risks affecting those outcomes.

| Business Objective | Governance Implication |
|---|---|
| Continuous service operation | Define criticality levels, RTO/RPO, who decides to activate BCP, and recovery oversight mechanisms |
| Accurate transactions | Govern data integrity, reconciliation, segregation of duties, and change management |
| Protecting customer data | Identify data owners, obligations, access rights, retention, and incident handling |
| Meeting partner commitments | Govern contracts, SLAs, subprocessors, and breach reporting |
| Service expansion | Manage scope changes and conduct risk assessments before launching new features into production |

### Defining Measurable Outcomes

Each objective needs indicators for evaluation. Examples include: percentage of services meeting SLA, actual recovery time, number of unresolved access exceptions, on-time remediation action rate, or number of critical suppliers with valid assessments.

## 5. Analyzing Internal and External Context

Context reveals which factors affect the ability to achieve objectives and which constraints must be reflected in scope.

### Internal Context

Consider:

- Strategy, objectives, and business model.
- Organizational structure, units, and reporting lines.
- Culture, risk acceptance levels, and decision-making style.
- Business processes and supporting processes.
- Assets, data, and technology architecture.
- Resources, skills, and operational capacity.
- Existing policies, standards, and controls.
- Ongoing change programs and projects.
- History of incidents, audits, and findings.
- Capability to collect data and provide evidence.

### External Context

Consider:

- Applicable laws, industry regulations, and regulatory guidance.
- Contracts, service commitments, and customer requirements.
- Market conditions, competitors, and user expectations.
- Information security threats and technology trends.
- Suppliers, partners, and the supply chain.
- Geographic conditions, natural disasters, power, telecommunications, and infrastructure.
- Relevant political, economic, and social risks.
- Standards or reference frameworks the organization chooses to adopt.

### Information Gathering Techniques

The team may use interviews, workshops, process reviews, contract analysis, architecture diagrams, BIAs, existing risk registers, asset inventories, and incident reports. Each source must record the provider, date, reliability, and limitations.

### Do Not Turn Assumptions into Facts

If a dependency has not been verified, it must be recorded explicitly as an assumption or data gap. Do not put it in the record as a verified conclusion.

## 6. Scoping Principles

The GRC team should agree on principles before compiling detailed lists.

### Risk-Based

Prioritize activities, assets, and dependencies that could significantly affect objectives, customers, obligations, or resilience.

### End-to-End Coverage

Examine the entire chain of creating and delivering the service: request initiation, processing, storage, transmission, support, reconciliation, reporting, and service retirement.

### Governable

Every in-scope entity must have an owner, a monitoring method, evaluation criteria, and an escalation path.

### Clear and Verifiable

Boundaries must be expressed specifically enough for two independent groups to determine whether the same entity falls within scope.

### Account for Interfaces

An entity outside direct control can still create risk for the scope. Interfaces, dependencies, obligations, and governance approaches must be documented.

### Proportionate to Resources

Scope must provide adequate coverage while having a feasible roadmap. If resources are insufficient, leadership must approve priorities, expansion timelines, and interim risks.

### Subject to Controlled Change

Scope must be reviewed when changes occur in services, organization, data, technology, suppliers, obligations, or risks.

## 7. Defining Organizational Boundaries

Organizational boundaries determine which units, legal entities, departments, and teams participate in governance.

### Questions to Answer

- Does the scope apply to the entire enterprise or a specific legal entity?
- Which unit owns the service?
- Which unit operates the technology?
- Which unit owns the data?
- Which department handles customers and transactions?
- Which department manages suppliers?
- How do legal, compliance, HR, finance, and communications functions provide support?
- Are there shared units or shared service centers?

### Distinguishing Owner and Participant

A unit may participate in operations without being the risk owner. For example, the infrastructure team operates the platform, while the business service owner is accountable for service objectives. The record must distinguish the outcome owner, the executor, and the overseer.

### Legal Entities and Affiliates

If a service is delivered across multiple legal entities or affiliates, identify the contracting party, the data processor, the operator, and the party bearing obligations. Do not assume that legal entities share a single authority structure.

### Outsourced Personnel

Outsourced personnel may perform in-scope activities, but governance accountability remains with the organization under contracts and role assignments. Access rights, training, oversight, and access revocation mechanisms must be defined.

## 8. Defining Functional and Process Boundaries

Functional boundaries describe which activities are governed and the handoff points between them.

### Listing End-to-End Processes

For example, with a payment service:

1. Receiving the transaction request.
2. Authenticating the customer and checking authorization.
3. Checking limits and risk rules.
4. Sending the request to the payment gateway.
5. Receiving the response and updating status.
6. Recording the transaction and retaining evidence.
7. Reconciling with partners.
8. Handling complaints and refunds.
9. Customer support.
10. Reporting and record archiving.

### Categorizing Activities

- Activities that directly deliver the service.
- Supporting activities required to sustain the service.
- Governance and oversight activities.
- Outsourced activities.
- Contingency and recovery activities.
- Service retirement or transition activities.

### Defining Start and End Points

For example, scope may begin when the system receives a valid payment request and end when the transaction status is recorded, reconciled, and notified. However, dispute handling, refunds, and record retention may continue after the transaction; if they affect obligations or data, they must be addressed within scope or interfaces.

### Do Not Miss Supporting Activities

A process may depend on IAM, DNS, networking, monitoring, backups, user support, change management, and suppliers. Although they do not directly generate the service, these activities can cause service outage or security compromise.

## 9. Defining Asset and Data Boundaries

Assets must be identified based on their value and role relative to objectives, not merely by hardware devices.

### Asset Groups

- Information and data.
- Applications, services, and APIs.
- Infrastructure, networks, and devices.
- Accounts, identities, and access rights.
- Encryption keys, certificates, and authentication secrets.
- Processes, documentation, and records.
- Personnel, skills, and knowledge.
- Physical facilities and communication means.
- Brand, customer relationships, and intellectual property.
- Services and resources provided by suppliers.

### Assigning Ownership

Each asset or asset group must have an owner with authority to determine criticality, protection requirements, access rights, retention, and incident handling.

### Data Classification

Classification is based on sensitivity, impact if disclosed, modified, or rendered unavailable, applicable obligations, and retention period. Distinguish customer data, transaction data, authentication data, logs, HR data, and public data.

### Data Flows

Identify where data is created, which components it traverses, where it is stored, who accesses it, which suppliers process it, where it is backed up, and when it is deleted or returned.

### Data Outside Primary Systems

Exports, local copies, backups, emails, logs, reports, test environments, and support tools may contain critical data. Scope must account for these copies and derived flows.

## 10. Defining Technology Boundaries

Technology boundaries identify the systems and components that must be considered in governance.

### Technology Layers

- Business applications and user interfaces.
- APIs, integrations, and message brokers.
- Databases and data warehouses.
- Servers, containers, virtualization platforms, and cloud.
- Networks, DNS, VPNs, firewalls, and partner connections.
- IAM, MFA, directories, PKI, and key management.
- Logging, monitoring, SIEM, and alerting tools.
- Backup, recovery, and archiving.
- Development tools, CI/CD, and source code repositories.
- Endpoints and collaboration tools.

### Environments

Distinguish production, staging, development, test, disaster recovery, and sandbox. Non-production environments can still fall within scope if they contain real data, secrets, privileged permissions, or connectivity paths to production.

### Non-Human Accounts and Identities

Service accounts, API keys, workload identities, tokens, certificates, and automated administrative accounts must be examined. These are often dependencies that are hard to see in application diagrams.

### Shared Components

A service may depend on shared enterprise systems such as IAM, DNS, email, endpoint protection, network, logging, or backup. Document the owner of shared components, internal service agreements, and how outages in those components are handled.

### Cloud and the Shared Responsibility Model

For cloud, distinguish provider and customer responsibilities by service model. Physical infrastructure may be managed by the provider; the organization must still govern identities, configurations, data, applications, logging, contracts, and deployment region selection according to applicable responsibilities.

## 11. Defining Location and Physical Environment Boundaries

Locations can affect data, personnel, resilience, and obligations.

### Locations to Consider

- Offices and operations centers.
- Organization-managed data centers.
- Alternate/backup sites.
- Remote work locations.
- Supplier facilities.
- Record or equipment storage sites.
- Geographic regions for storing and processing data in the cloud.

### Factors to Verify

- Physical access controls and surveillance.
- Power, cooling, networking, and redundancy options.
- Natural disaster risks and shared impact zones.
- Accessibility for key personnel.
- Regulations on data residency or data transfers.
- Site resilience and failover capability.

### Clarifying Physical Boundaries and Accountability

If a data center belongs to a supplier, the organization does not directly control physical protection. However, it must evaluate assurance evidence, compliance certifications, contract terms, incident notifications, and audit rights as agreed.

## 12. Identifying Suppliers and External Dependencies

Suppliers may sit outside the organizational structure yet directly affect outcomes and risks.

### Supplier Tiering

Assess criticality based on:

- Does the service support priority activities?
- Does it process or store sensitive data?
- Does it have access to internal systems or networks?
- Can it be replaced within an acceptable timeframe?
- Does it depend on subprocessors or shared platforms?
- Would a disruption affect multiple services?
- Are there specific legal or contractual obligations?

### Types of Dependencies

- Cloud, hosting, and data centers.
- Telecommunications, DNS, and connectivity.
- Payments, identity, and authentication.
- Email, SMS, and notifications.
- SaaS software and collaboration tools.
- Logistics, customer support, and outsourced operations.
- Monitoring, SOC, and incident response services.
- Development and maintenance contractors.

### Multi-Tier Supply Chains

Do not record only direct suppliers. If a critical service depends on subcontractors, platforms, or other infrastructure regions, determine the level of transparency and evaluation method. When full information cannot be accessed, record that as a limitation and define governance measures.

### Governing Supplier Interfaces

Specify what data is shared, connection channels, access rights, SLAs, notification obligations, assurance evidence, audit rights, incident handling, and exit plans.

## 13. Stakeholders and Interested Party Requirements

A stakeholder is an individual or organization that can affect, be affected by, or perceive themselves to be affected by a governance decision.

### Internal Stakeholders

- Board of directors or equivalent oversight body.
- Executive management.
- Risk committee or security steering committee.
- Service and process owners.
- Risk and control owners.
- IT, information security, and operations.
- Legal, compliance, privacy, and HR.
- Finance, procurement, and vendor management.
- Communications and customer care.
- Internal audit.

### External Stakeholders

- Customers and users.
- Business partners.
- Suppliers and subcontractors.
- Regulators and law enforcement authorities where relevant.
- Data processing partners.
- Audit or certification bodies.
- Community and other affected parties.

### Analyzing Requirements

For each stakeholder, record:

- Concerns or expectations.
- Relevant legal, contractual, or policy requirements.
- Information they need to receive.
- Decision-making or consultation rights.
- Communication channels and frequency.
- Person accountable for maintaining the relationship.

### Not Every Expectation Is an Obligation

Distinguish mandatory obligations, contractual commitments, internal policies, and voluntary expectations. Record the source and verifier to avoid turning an unverified perception into an official requirement.

## 14. Identifying Obligations and Applicability Criteria

Governance needs to know which obligations may affect scope.

### Sources of Obligations

- Applicable laws and regulatory instruments.
- Industry regulations and regulatory body requirements.
- Contracts, SLAs, and data processing agreements.
- Internal policies and standards.
- Customer or partner requirements.
- Certification standards or control frameworks the organization voluntarily adopts.

### Building an Obligations Register

| Field | Content |
|---|---|
| Requirement ID | Obligation identifier |
| Source | Law, contract, policy, or standard |
| Requirement | Verifiable description of the obligation |
| Applicability Scope | Relevant legal entity, service, data, or process |
| Owner | Person accountable for interpretation and execution |
| Evidence | Records demonstrating fulfillment |
| Frequency | Timing or cycle required for execution |
| Status | Compliant, partial, non-compliant, or needs verification |
| Risk Link | Risk if not fulfilled |

### Verifying Applicability Scope

Do not conclude that a regulation applies solely because an industry name or data type sounds relevant. Verify the legal entity, processing role, territory, service type, applicability conditions, and effective version with appropriately qualified specialists.

### Obligations and Boundaries

If an obligation involves a supplier or partner outside direct operational control, the organization still needs to govern its own share of responsibility, contract clauses, due diligence, monitoring, and breach handling.

## 15. Interfaces, Dependencies, and Accountability Boundaries

An interface is where organizational units, systems, or organizations exchange information, services, data, or permissions. Many risks emerge at interfaces because accountability may be unclear or information is not handed over completely.

### Interface Examples

- Business sends requests to an application.
- Application calls a payment provider's API.
- IAM provisions permissions for employees and service accounts.
- Cloud provider operates infrastructure for workloads.
- SOC receives logs from systems, while operations is accountable for remediation.
- Customer care handles inquiries after an incident.
- Legal advises on notification and communication obligations.

### What Each Interface Must Clarify

- Sending and receiving parties.
- Data or service exchanged.
- Channel and protection mechanisms.
- Owners on both sides.
- Obligations and SLAs.
- Controls at the handoff point.
- How errors or breaches are detected.
- How issues are escalated and handled when one party fails to deliver.

### Accountability Boundaries

A governance boundary does not mean one party can ignore risks on the other side. If a supplier manages infrastructure, the organization must still define requirements, monitoring, access rights, incident notification, and contingency alternatives.

## 16. Identifying In-Scope Entities

An entity should be brought into scope when one or more of the following apply:

- Necessary to achieve service objectives.
- Processes, stores, or transmits relevant data.
- Has access to critical assets or systems.
- Could disrupt operations or impact customers.
- Creates or bears accountability for risk.
- Executes controls or makes decisions.
- Serves as a source of obligations or evidence.
- Is a critical dependency or common point of failure.
- Must be monitored to evaluate residual risk.

### Categorizing Entities

| Category | Example | Rationale for Inclusion |
|---|---|---|
| Service | Online payment service | Business entity requiring protection |
| Process | Processing, reconciliation, refunds | Direct impact on customers and transactions |
| Organizational Unit | Business, IT, information security | Has operational or oversight responsibility |
| Data | Customer data, transactions, logs | Has protection and retention requirements |
| Technology | APIs, IAM, databases, cloud | Necessary for the service and carries technical risk |
| Location | Operations center, cloud region | Affects operability and data residency |
| Supplier | Payment gateway, cloud, SMS | External dependency |
| Governance | Risk committee, risk owner, control owner | Decision-making and oversight |

### Documenting Rationale

A list of entity names alone is insufficient. State the rationale, owner, link to objectives, and governance approach. This helps verify completeness and explain choices when scope is reviewed.

## 17. Identifying Excluded Entities

Exclusion is a deliberate decision that an entity does not sit within direct scope. Every exclusion requires justification and an impact assessment.

### Valid Reasons for Exclusion

- Does not support in-scope objectives or services.
- Does not process relevant data or assets.
- Has no significant connectivity, access rights, or dependency.
- Is governed by another scope with clear interface mechanisms.
- Is not in the first implementation phase and has an approved roadmap.

### Mandatory Information

- Excluded entity.
- Reason and justification.
- Proposer and approver.
- Risks arising from exclusion.
- Interfaces with current scope.
- Alternative controls or monitoring mechanisms.
- Conditions for future reconsideration for inclusion.

### Exclusion Does Not Eliminate Obligations

If a system sits outside direct scope yet processes service data, the organization must still govern interfaces, contracts, access rights, data transfers, and dependency risks. Do not use the label "out of scope" to ignore risk.

## 18. Assessing the Impact of Boundaries

After compiling in-scope and out-of-scope lists, the team must check whether boundaries create gaps.

### Verification Questions

- Is any end-to-end activity missing an owner?
- Does any data pass through an ungoverned system?
- Does any critical supplier lack an oversight mechanism?
- Are any shared components omitted?
- Is any obligation unlinked from an owner and evidence?
- Does any risk exceed the authority of the governance group?
- Are there single dependencies or common points of failure?
- Is any contingency process uncovered?
- Does any excluded entity still hold access rights or process data?

### Assessing Risks of Exclusion

The likelihood and impact of emerging risks can be assessed, but methodology and limitations must be documented. An exclusion may be accepted if interfaces are controlled and residual risk remains within approved thresholds.

### Distinguishing Boundaries from Accountability

An entity lying outside operational control does not mean governance accountability disappears. The organization can govern via contracts, supplier selection, assurance reviews, monitoring, audits, notification clauses, and exit plans.

## 19. Defining Governance Structure for Scope

Once what is in scope is known, the team must define who directs, who executes, who oversees, and who approves.

### Governance Tiers

- Executive tier: approves objectives, risk appetite, resources, and major exceptions.
- Committee tier: reviews critical risks, trends, conflicts, and decisions exceeding unit authority.
- Management tier: allocates resources and is accountable for operations and controls.
- Execution tier: operates controls, treats risks, and provides evidence.
- Independent assurance tier: evaluates effectiveness, data quality, and compliance within authority.

### Roles to Define

| Role | Primary Responsibility |
|---|---|
| Executive sponsor | Sponsors the program, approves scope, and secures resources |
| Governance committee | Directs, oversees, and decides issues exceeding unit authority |
| Risk owner | Accountable for the risk and treatment decisions within authority |
| Asset/data owner | Defines value, protection requirements, and usage rights |
| Process/service owner | Accountable for end-to-end objectives and operations |
| Control owner | Designs, operates, and provides control evidence |
| GRC coordinator | Coordinates methodology, records, reporting, and action tracking |
| Security function | Provides specialist advice, monitoring, and response support |
| Legal/Compliance/Privacy | Interprets obligations and advises on accountability |
| Internal Audit | Conducts independent assessments per plan and charter |

### Illustrative RACI Matrix

| Activity | Sponsor | Committee | Risk owner | GRC | Control owner | Audit |
|---|---|---|---|---|---|---|
| Propose scope | I | C | C | A/R | C | I |
| Approve scope | A | R/C | C | R | I | I |
| Define risk criteria | A | R | C | R | C | I |
| Assess risks | I | C | A | R | R | I |
| Decide treatment | I/C | C | A/R | C | R | I |
| Monitor controls | I | C | A | C | R | I |
| Independent assessment | I | I | I | C | C | A/R |

R = Responsible, A = Accountable, C = Consulted, I = Informed. The actual matrix must be tailored to approved organizational structure and authority. Internal Audit does not assume responsibility for operating controls on behalf of management.

## 20. Linking Scope with Risk Appetite and Risk Criteria

Scope defines where the risk framework applies; appetite and criteria define how the organization evaluates and decides.

### Risk Appetite

Appetite describes the types and levels of risk the organization is willing to accept to achieve objectives. For example, an organization may have very low tolerance for unauthorized access to sensitive data, while accepting a defined short disruption for low-criticality activities.

### Thresholds and Criteria

Must define:

- Financial and operational impact.
- Customer and reputational impact.
- Legal and contractual impact level.
- Data and privacy impact.
- Disruption duration and recovery capability.
- Exposure and exploitability level.
- Escalation thresholds and acceptance authority.

### Linking to Scope

Every critical process and asset must know the applicable criteria. If a unit is in scope yet lacks a risk owner or does not know escalation thresholds, governance is incomplete.

### Do Not Apply Thresholds Mechanically

The same financial impact figure may carry different significance depending on the service, obligations, customers, and timing. Criteria must reflect context rather than applying a single scale to every type of risk.

## 21. Linking Scope to the Risk Governance Lifecycle

Scope is the foundation for risk governance steps to operate consistently.

**Scope and context → Identify assets, activities, and dependencies → Identify risks → Analyze and evaluate → Decide treatment → Monitor residual risk → Report and improve.**

### Identification

Identify events, threats, vulnerabilities, assets, and consequences within scope.

### Analysis

Evaluate likelihood, impact, existing controls, inherent risk level, and residual risk.

### Evaluation

Compare against appetite, criteria, and authority to determine priorities.

### Treatment

Select avoid, reduce, transfer, or accept risk; define owners, timelines, and evidence.

### Monitoring

Track changes, controls, indicators, exceptions, overdue actions, and residual risk.

### Reporting

Provide sufficient information for leadership decisions, including trends, threshold breaches, resources, and items requiring escalation.

## 22. Governance Scope Record

The record must be detailed enough for others to understand and verify scope without relying on verbal explanations.

### Recommended Structure

1. Program name and version.
2. Purpose, objectives, and sponsor.
3. Context and basis for scope determination.
4. Inclusion criteria.
5. Organizational and legal entity boundaries.
6. Service, process, and functional boundaries.
7. Assets, data, and technology.
8. Locations and environments.
9. Suppliers and dependencies.
10. Stakeholders and obligations.
11. Interfaces and accountability boundaries.
12. List of in-scope entities.
13. List of excluded entities.
14. Governance structure and RACI.
15. Appetite, criteria, and escalation thresholds.
16. Assumptions, limitations, and residual risk.
17. Monitoring, reporting, and evidence mechanisms.
18. Scope approval and change management process.
19. Appendices and information sources.

### Scope Table Template

| ID | Entity | Group | Owner | In-Scope Rationale | Risks / Interfaces | Governance Approach |
|---|---|---|---|---|---|---|
| S-01 | Payment service | Service | Service owner | Critical business objective | Fraud, disruption, data discrepancy | BIA, risk assessment, monitoring |
| P-01 | Transaction processing | Process | Operations lead | Delivers service outcome | Erroneous or disrupted transactions | SOP, segregation of duties, reconciliation |
| D-01 | Transaction data | Data | Data owner | Transaction evidence and state | Data loss, alteration, or exposure | Classification, IAM, logging, backup |
| T-01 | Cloud platform | Technology/Supplier | IT owner | Runs applications and data | Supplier dependency | Due diligence, SLA, assurance |
| G-01 | Risk committee | Governance | Executive sponsor | Decision-making and oversight | Slow decisions or lack of escalation | Terms of reference, minutes, reporting |

### Exclusion Table Template

| ID | Entity | Exclusion Rationale | Interface with Scope | Residual Risk | Approver |
|---|---|---|---|---|---|
| X-01 | Internal HR system not integrated with the service | Does not process service data; no identified connectivity or dependency | HR management and employee access provisioning processes | HR errors can still affect permissions; governed via IAM process | Sponsor |
| X-02 | Physical infrastructure operated by cloud provider | Outside direct operational control | Contracts, assurance, notifications, and SLAs | Supplier and infrastructure region risk | Risk committee |

The rows above are illustrative examples. The team must verify evidence and context before using them in an actual record.

## 23. Evidence and Traceability

Every scope conclusion requires supporting sources.

### Usable Evidence

- Organizational charts and role descriptions.
- Service and process catalogs.
- BIA and dependency maps.
- Asset inventories and data classifications.
- Architecture, data flow, and connectivity diagrams.
- Contracts, SLAs, and supplier registers.
- Obligations lists and verification opinions.
- Current policies, procedures, and decisions.
- Risk registers, incident reports, and audit findings.
- Interview, workshop, and approval minutes.

### Recording Evidence Quality

For each piece of evidence, record the source, date, provider, version, coverage scope, and limitations. If a document is outdated or misses a unit, record the gap.

### Decision Traceability

Establish a linked chain:

**Objective → Scoping criteria → Entity → Stakeholder/obligation → Risk → Decision → Owner → Evidence → Approval.**

This chain enables checking why an entity was included, who is accountable, and what decisions were made.

## 24. Approval, Communication, and Scope Change Management

Scope only becomes a governance baseline when approved by authorized individuals and properly understood by stakeholders.

### Approval

Approvers should review:

- Objectives and rationale for scope selection.
- Completeness of critical entities.
- Exclusions and residual risks.
- Resources and authority.
- Obligations and dependencies.
- Roadmap for addressing gaps.
- Review and change mechanisms.

### Communication

Communicate scope to relevant units, explaining roles, required data inputs, how to report risks, and how to request changes. Do not simply send a lengthy document and assume everyone understands.

### Events Triggering Scope Review

- Launch of a new service or feature.
- Change in legal entity or organizational structure.
- Mergers, acquisitions, or outsourcing.
- Change in platform, architecture, or cloud region.
- Change in data types or processing purposes.
- Change in critical suppliers.
- Major incident or emerging risk.
- Change in legal or contractual obligations.
- Change in risk appetite or strategy.
- Audit results indicating a scope gap.

### Change Control

Every change requires a request, rationale, impact assessment, approver, version, and effective date. Affected RACI, risk registers, obligations, controls, and monitoring plans must be reassessed.

## 25. Capstone Scenario: Defining Governance Scope for an Online Payment Service

### Assumed Context

Enterprise A operates an e-commerce platform and an online payment service. Customers create orders on a website or mobile application. The payment service integrates with a payment gateway provider, a cloud provider, an SMS service, and a customer care system.

The product team owns customer experience. The operations team manages transactions and refunds. The IT team operates applications and integrations. The information security team manages monitoring and supports response. Legal and compliance track obligations. Several supporting activities are performed by suppliers.

Leadership asks the GRC team to define governance scope to govern risks related to the confidentiality, integrity, availability, compliance, and resilience of the service.

### Step 1: Write Objectives

Proposed governance objective:

"Establish a governance mechanism to identify, assess, treat, and monitor information security risks affecting the online payment service, customer data, and transactions; ensure clear accountability and decision-making authority, tracked obligations, reported residual risks, and documented evidence for critical decisions."

### Step 2: Define Organizational Boundaries

Include in scope:

- Product unit owning the service.
- Operations unit handling transactions, refunds, and reconciliation.
- IT unit developing, integrating, and operating the platform.
- Information security unit overseeing monitoring and supporting response.
- GRC, legal, and compliance.
- Customer care when handling complaints or incidents.

Shared units such as IAM, network, procurement, and HR are recorded as internal dependencies. If they lie outside the program's direct operational scope, interfaces and accountability agreements must be defined.

### Step 3: Define End-to-End Processes

Cover order intake, payment initiation, authentication, payment gateway submission, response reception, status updates, reconciliation, refunds, dispute handling, customer support, and record retention.

### Step 4: Define Assets and Data

Asset groups to examine:

- Customer data and contact information.
- Order and transaction data.
- Authentication credentials and tokens.
- Web/mobile applications, APIs, and databases.
- Employee identities, service accounts, and keys.
- Transaction logs, security logs, and reconciliation records.
- Business procedures, operational documentation, and playbooks.

The team must verify which payment data types are actually stored or transmitted, the supplier's role, and applicable obligations. Do not assume the organization stores card data without evidence.

### Step 5: Define Technology and Suppliers

Bring into governance scope:

- Web/mobile applications and backend.
- API gateway and payment gateway connections.
- Transaction database.
- IAM, MFA, secrets, and certificates.
- Logging, monitoring, SIEM, and alerting.
- Backup, restore, and DR.
- Cloud provider.
- Payment gateway.
- SMS/notification service.
- Customer care tools if related data or permissions exist.

Physical infrastructure managed by the cloud provider may sit outside direct operational control, but its risks must be governed through contracts, assurance, SLAs, incident notifications, region selection, and exit plans.

### Step 6: Identify Stakeholders and Obligations

Stakeholders include customers, executive management, service owner, operations, IT, information security, legal, compliance, suppliers, and relevant regulators.

The team builds an obligations register from laws, contracts, SLAs, customer requirements, and internal policies. Each obligation needs a verifier, owner, and evidence.

### Step 7: Define Interfaces and Exclusions

For example, the internal HR system does not directly process transactions or customer data, so it may sit outside detailed operational scope. However, HR processes interface with access provisioning and revocation; therefore, the IAM interface must be governed.

The accounting system may sit outside payment operational scope, yet if it receives reconciliation data, data flows, access rights, integrity, and handoff accountability must be recorded.

### Step 8: Define Governance

The Sponsor is the executive overseeing the service. The Risk Committee reviews risks exceeding thresholds. The Service Owner is accountable for service objectives. Risk Owners are accountable for risks. Control Owners operate controls. GRC coordinates methodology and reporting. Internal Audit performs independent assessments.

### Step 9: Define Criteria and Reporting

Propose criteria for impacts on customers, transactions, data, obligations, finances, and resilience. Specify escalation thresholds, acceptance authority, and monitoring indicators. Periodic reports must cover critical risks, exceptions, overdue actions, incidents, control status, and decisions needed from leadership.

### Step 10: Validate and Approve

Conduct a workshop with the service owner, operations, IT, information security, legal, compliance, and relevant suppliers. Verify boundaries, interfaces, exclusions, obligations, and evidence. Submit the initial version to the sponsor for approval.

## 26. Illustrative Scope Output

### Scope Statement

"Governance scope encompasses the governance activities, business processes, data, applications, logical infrastructure, personnel, locations, and suppliers necessary to deliver, support, monitor, and recover Enterprise A's online payment service. Scope covers the transaction lifecycle from receiving a payment request to recording status, reconciliation, handling refunds or disputes, and retaining records. Scope includes product, operations, IT, information security, GRC, legal, compliance, and customer care functions in their respective roles. Cloud, payment gateway, SMS, and support tools are governed as external dependencies under contracts, assessments, monitoring, and continuity plans."

### Illustrative In-Scope Entities

| ID | Entity | Owner | Basis |
|---|---|---|---|
| S-01 | Online payment service | Service owner | Critical service |
| P-01 | Transaction initiation and processing | Operations lead | Processes data and transaction value |
| P-02 | Reconciliation, refunds, and disputes | Finance/Operations | Financial and customer impact |
| D-01 | Customer and order data | Data owner | Obligations and impact if exposed/corrupted/lost |
| D-02 | Transaction data and logs | Service/Data owner | Integrity, traceability, and investigation |
| T-01 | Applications and APIs | IT owner | Service processing components |
| T-02 | IAM and secrets | IAM owner | Access control and identity |
| T-03 | Logging and monitoring | Security/IT owner | Detection and response |
| V-01 | Cloud provider | Vendor owner | Infrastructure dependency |
| V-02 | Payment gateway | Vendor owner | Transaction processing dependency |
| G-01 | Risk committee | Executive sponsor | Oversight and decision-making |

### Illustrative Excluded Entities

| Entity | Rationale | Interface to Govern |
|---|---|---|
| Recruitment system disconnected from the service | Does not process service data or transactions | Access provisioning process when employees join |
| Office asset management system | Does not participate in service processing | Endpoints and device provisioning process if access exists |
| Cloud provider physical infrastructure | Provider holds direct operational responsibility | Assurance, contracts, notifications, SLAs, and data location |

Exclusions take effect only after owners verify that no data flows, connections, or dependencies have been missed.

## 27. Risks of Inadequate Scoping

### Omitting Supporting Processes

Including only the application in scope without considering IAM, backup, logging, or user support leaves critical dependencies ungoverned.

### Omitting Derived Data

Exports, reports, logs, and backups may contain sensitive data. Failing to consider these copies leaves data protection controls with coverage gaps.

### Omitting Subprocessors

Direct suppliers may depend on another platform. Without understanding the supply chain, the organization underestimates concentration and disruption risk.

### Unclear Decision-Making Authority

Unclear or unempowered risk owners cause risks to persist without appropriate treatment decisions.

### Unjustified Exclusions

An excluded system that still holds access rights or processes data creates a control gap.

### Failure to Manage Change

Scope quickly becomes outdated when services, data, technology, or suppliers change.

### Using Scope to Evade Accountability

One unit may claim a risk belongs to another unit. Interface owners and collaborative responsibilities must be clearly established.

## 28. Assessing Scope Record Quality

Before submitting for approval, the team should self-check against the following criteria.

| Criterion | Verification Question | Indicator of Readiness |
|---|---|---|
| Objectives | Which objectives does scope serve? | Clear business and governance objectives |
| Context | Have internal/external factors been examined? | Information sources and verification dates recorded |
| Coverage | Have end-to-end activities and dependencies been examined? | Lists and maps documented |
| Boundaries | Is in-scope/out-of-scope clear? | Criteria and rationale stated |
| Stakeholders | Who is affected or holds obligations? | Owners, expectations, and communication mechanisms |
| Obligations | Which requirements apply? | Sources, owners, and evidence recorded |
| Governance | Who decides, executes, and oversees? | RACI and authority defined |
| Risk | What risks do exclusions create? | Assessments and governance measures documented |
| Evidence | Are conclusions traceable? | Sources, versions, and verifiers recorded |
| Approval | Who approves the scope? | Decision and effective date recorded |
| Maintenance | When is review required? | Triggers, owner, and review schedule defined |

### Unsatisfactory Criteria

Do not submit for approval if critical entities still lack owners, obligations remain unverified, exclusions lack risk assessments, critical interfaces lack accountable individuals, or approval authority is undefined.

## 29. Capstone Execution Plan

A team can complete this exercise across the following phases.

| Phase | Tasks | Deliverable |
|---|---|---|
| 1. Initiation | Identify sponsor, objectives, proposed scope, and stakeholders | Charter and work plan |
| 2. Collection | Interview, review BIA, assets, contracts, processes, and architecture | Information source inventory |
| 3. Analysis | Define boundaries, dependencies, obligations, and risks | Scope map and register |
| 4. Design | Define governance, RACI, criteria, and reporting mechanisms | Governance model |
| 5. Verification | Workshop with owners, address gaps and exclusions | Confirmation minutes |
| 6. Approval | Submit record and document decision | Approved scope statement |
| 7. Maintenance | Establish triggers, review schedule, and change management | Scope maintenance plan |

### Workshop Questions

- Which services matter most to customers?
- If an activity stops, what impacts appear and after how long?
- What data is created, received, transmitted, stored, and shared?
- Which systems can access data or affect the service?
- Which suppliers can disrupt or access the environment?
- Who holds authority to accept risk and who must be consulted?
- Which obligations require notification or evidence?
- Which exclusions could create risks?
- When must scope be expanded or revisited?

## 30. Final Capstone Assignment

### Task

Select a service or activity from an assumed or real organization whose information the team is authorized to use. Build a governance scoping record to govern information security risks.

### Submission Requirements

1. Scope statement of approximately one to two pages.
2. Internal and external context table.
3. List of at least 10 in-scope entities, categorized by group.
4. List of at least 3 excluded entities with rationale and risks.
5. Process and dependency map.
6. Stakeholder register and obligations register.
7. RACI and description of decision-making authority.
8. High-level risk criteria and escalation thresholds.
9. List of assumptions, limitations, and gaps needing verification.
10. Plan for scope approval, communication, and review.

### Defense Questions

- Why choose this boundary over an alternative boundary?
- Which entity has the largest impact on objectives?
- Which dependencies lie outside direct control yet still require governance?
- Which exclusion could create significant risk?
- Who is accountable for risks at the interface between two units?
- What evidence supports scope conclusions?
- If the service migrates to a new provider, which parts of scope change?
- Which decisions must leadership approve?

### Evaluation Rubric

| Criterion | Weight | Description of Good Outcome |
|---|---:|---|
| Objectives and context | 15% | Clear link between business objectives, governance, and context |
| Coverage and boundaries | 25% | End-to-end coverage; clear in-scope/out-of-scope definitions |
| Stakeholders and obligations | 15% | Owners, obligation sources, and verification methods documented |
| Dependencies and interfaces | 15% | Internal/external dependencies and handoff accountability identified |
| Governance and RACI | 15% | Decision-making, execution, and oversight authority clear |
| Evidence and maintenance | 15% | Traceability, approval, and review triggers documented |

### Completion Criteria

The record passes when an independent reviewer can determine whether an entity is in scope, understand the rationale for inclusion or exclusion, trace owners and obligations, and identify who holds decision-making authority when risk exceeds thresholds.

## Self-Check

**Scenario:** A project team proposes a governance scope covering only the payment application and primary database because these are the two systems the organization directly operates. The payment gateway, cloud provider, shared IAM, SMS service, refund process, and customer care department are marked out of scope. The team argues these parts belong to other units or suppliers.

Evaluate:

- Does the proposed scope cover end-to-end business objectives?
- Which dependencies could disrupt the service or affect data?
- Which entities must be brought into direct governance scope?
- Which entities can remain outside operational control yet still be governed through interfaces?
- Which owners and evidence must be established before approval?
- Which questions must be raised with suppliers and shared units?

**Suggested Answer:** The scope is too narrow because it omits components that directly affect transactions, authentication, notifications, refunds, and customer support. The payment gateway, cloud, IAM, SMS, refund process, and customer care must be considered within governance scope or explicitly recorded as dependencies with governance mechanisms. The team must identify exchanged data, access rights, SLAs, obligations, incident notifications, replaceability, and continuity plans. Supplier physical infrastructure may remain outside direct operational control but still requires assurance, contracts, and monitoring. Before approval, owners for each interface, evidence of data flows, obligations, and exclusion approval decisions must be in place.

## Conclusion

Defining governance scope is the foundational step for an organization to govern information security risks accountably and verifiably. Scope must start from business objectives and context, then define organizational, process, asset, data, technology, location, supplier, stakeholder, and obligation boundaries. Every included or excluded entity requires rationale, an owner, interfaces, and a risk assessment. The governance structure must clarify decision-making authority, execution accountability, oversight, and reporting. The scope record must be backed by evidence, approved, communicated, and updated as the organization changes. A sound scope helps leadership see which risks are being governed, which gaps remain, and which decisions must be made.

## Reference Frameworks and Standards

- ISO 31000 — Risk management — Guidelines.
- ISO/IEC 27001 — Information security management systems — Requirements.
- ISO/IEC 27005 — Guidance on managing information security risks.
- NIST Cybersecurity Framework 2.0 — Govern Function.
- COSO Enterprise Risk Management — Integrating with Strategy and Performance.

When applying these, verify the effective version of the standard, applicability scope, legal requirements, and current internal regulations.
