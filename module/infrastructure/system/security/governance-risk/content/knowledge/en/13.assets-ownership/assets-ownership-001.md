# Asset governance

Asset governance is the system of principles, roles, decisions, and oversight mechanisms that enables an organization to know what assets it holds, what objectives those assets serve, who is accountable, what level of protection is required, and how they must be managed throughout their lifecycle. In information security, assets are not limited to servers or network equipment. Data, software, services, accounts, processes, cloud platforms, credentials, and third-party dependencies can all create value or risk for the organization.

Within the SECURITY_GOVERNANCE_RISK program, asset governance establishes the foundation for identifying risks, defining risk appetite, assessing impact, selecting response measures, and monitoring residual risk. If an organization does not know where its assets reside, who owns them, what data is processed, or which services depend on which vendors, risk assessment and demonstrating control effectiveness will lack a sound basis. Asset governance helps link assets with business objectives, owners, risks, controls, and evidence.

## 1. What is asset governance?

An asset is anything of value to an organization that must be managed or protected. Value may stem from the asset supporting operations, generating revenue, storing information, fulfilling obligations, sustaining services, or creating competitive advantage. Assets may be tangible, such as servers, computers, network devices, and storage media; or intangible, such as data, software, brands, know-how, services, and access rights.

Asset governance is more than creating a list. It encompasses identifying assets, recording information, classifying, assigning owners, defining protection requirements, managing changes, monitoring status, and handling assets when they are transferred or decommissioned.

### 1.1. Objectives of asset governance

- **Know which assets exist:** identify assets, locations, environments, statuses, and consuming units.
- **Establish accountability:** designate individuals accountable for purpose, value, risk, and protection requirements.
- **Proportional protection:** classify assets and select controls based on sensitivity, criticality, and impact if an incident occurs.
- **Support decision-making:** provide reliable information to prioritize investments, treat risks, replace, or maintain assets.
- **Manage dependencies:** understand which assets support which services, where data flows, and which vendors are involved.
- **Meet obligations:** support legal, contractual, privacy, records retention, and audit requirements.
- **Manage lifecycle:** ensure assets are procured, created, used, modified, transferred, and disposed of according to process.

A good asset inventory enables answering practical questions: where customer data resides, who approves access rights, which services are affected if a platform goes down, which servers are end-of-support, and who must decide when an asset no longer meets standards.

### 1.2. Asset governance and configuration management

These two activities are related but have different focuses:

| Activity | Focus | Example |
|---|---|---|
| Asset governance | Value, accountability, criticality, risk, lifecycle, and governance decisions | Designating the CRM service owner, classifying customer data, and approving the system replacement plan |
| Asset management | Tracking and managing assets in operations, including procurement, usage, maintenance, and disposal | Tracking computers, software licenses, contracts, and equipment status |
| Configuration management | Recording configurations and relationships among technical components to support operations and changes | Managing servers, OS versions, network configurations, and dependencies in a CMDB |

A configuration management system (CMDB) can provide vital data for asset governance, yet it does not automatically replace designating business owners, determining value, risk appetite, or decision authority. Organizations must link data sources rather than assuming a single tool holds all necessary information.

## 2. Scope and asset groups

The scope of asset governance should cover assets owned, leased, managed, controlled, or used by the organization to deliver services. It must account for assets hosted on-premises, in the cloud, at vendors, in branch offices, on mobile devices, and in development or testing environments.

### 2.1. Common asset groups

| Asset group | Examples | Governance scope |
|---|---|---|
| Data and information | Customer data, HR records, transactions, reports, trade secrets | Purpose, data owner, classification, storage location, sharing flows, and retention period |
| Hardware | Servers, computers, mobile devices, network gear, storage devices | Identifier, location, user, configuration, maintenance, physical protection, and disposal |
| Software | Applications, operating systems, databases, libraries, commercial software | Owner, version, license, support status, vulnerabilities, and release lifecycle |
| Technology services | Email, identity, storage, payment platforms, SaaS services | Service owner, service levels, dependencies, vendor, and resilience |
| Infrastructure and environments | Data centers, networks, cloud accounts, storage regions, cloud environments | Architecture, configuration, trust boundaries, data location, and administrative privileges |
| Accounts and access rights | Privileged accounts, API keys, certificates, service credentials | Owner, purpose, privileges, expiration, secret storage, and revocation |
| Processes and documentation | Payment workflows, recovery procedures, architecture diagrams, control records | Process owner, version, criticality, and access rights |
| Intellectual property | Source code, algorithms, designs, patents, know-how | Ownership or usage rights, confidentiality, access controls, and contractual obligations |
| Third-party services and relationships | Cloud providers, data processors, outsourcing partners | Shared data, responsibilities, contracts, risks, and exit plan |

People are generally regarded as resources or stakeholders in governance rather than mechanically treating each individual as an information asset. However, roles, capabilities, access rights, and dependencies on key personnel must be documented when they affect service continuity or security.

### 2.2. Defining asset boundaries

An asset may consist of multiple components. For instance, a digital banking service may include a mobile app, APIs, an identity system, a database, cloud infrastructure, a notification vendor, and customer support processes. Organizations must define an appropriate granularity: recording the service as a high-level asset while linking underlying technical components and data.

Recording only an overarching service without component details makes it hard for operations teams to determine which systems need patching or which accounts need revocation. Recording discrete components without linking them makes it hard for leadership to understand which components support which business objectives. A hierarchical and linked asset model balances both needs.

## 3. Principles of asset governance

An effective asset governance model typically rests on the following principles:

1. **Unique identification:** every asset or asset group must have a code or identifier clear enough to link records, controls, and changes.
2. **Assigned ownership:** every critical asset must have a role or individual ultimately accountable for governance requirements.
3. **Accurate reflection of reality:** information on location, status, configuration, data, and dependencies must be updated from trusted sources.
4. **Classification by value and impact:** protection levels are based on sensitivity, importance, and consequences if the asset is exposed, altered, lost, or disrupted.
5. **Lifecycle-wide management:** assets are controlled from proposal until disposal or service termination.
6. **Linked to risk:** assets must be tied to risk scenarios, controls, risk owners, and appropriate treatment plans.
7. **Minimization and consolidation:** avoid duplicate records, collecting unnecessary data fields, or maintaining assets without purpose.
8. **Traceability:** changes, approvals, handovers, and asset disposals require history and evidence.
9. **Proportional to criticality:** critical or sensitive assets require more frequent review and monitoring.
10. **Cross-unit coordination:** asset governance must connect business, technology, information security, procurement, legal, and risk management.

Not every asset requires the same level of detail or review frequency. Organizations may apply a risk-based approach, yet must not omit assets with unclear ownership or assets outside centralized management systems.

## 4. Asset identification, inventorying, and recording

Governance begins with identifying existing assets and information sources usable for verification. Do not rely solely on a manually updated spreadsheet if the organization has multiple systems, environments, and vendors.

### 4.1. Asset discovery sources

Organizations can combine multiple sources:

- Procurement records, contracts, invoices, license registrations, and device lists.
- Configuration management tools, device discovery systems, and endpoint management platforms.
- Application, service, project, and enterprise architecture catalogs.
- Data catalogs, records of processing activities, and data flow diagrams.
- Identity management, privileged account, and technical secret systems.
- Vendor records, outsourcing contracts, and cloud services.
- Interviews with process owners, business units, and operations teams.
- Risk assessment, audit, configuration check, and incident response outputs.

Automated sources help detect unregistered assets or status changes, while owner confirmation determines purpose, criticality, and accountability. Procedures must define how conflicting data across sources is resolved.

### 4.2. Inventory steps

1. Define the organizational scope, sites, environments, and asset types to inventory.
2. Collect records from existing sources and designate the authoritative source for each field.
3. Standardize names, identifiers, asset types, and statuses; deduplicate or link duplicate records.
4. Confirm assets with owning or operating units, including location and usage purpose.
5. Designate owners and custodians; document critical dependencies.
6. Classify and determine criticality per approved criteria.
7. Link assets to systems, services, data, vendors, risks, and controls.
8. Identify information gaps, exceptions, and update plans.
9. Approve the inventory per accountability and publish it to authorized stakeholders.
10. Establish review cycles and update triggers.

### 4.3. Fields in an asset register

An asset register must have a structure suited to asset types and governance goals. Reference fields:

| Field | Content |
|---|---|
| Asset ID | Unique identifier |
| Asset name | Recognizable and consistent name |
| Asset type | Data, software, hardware, service, account, process, or other group |
| Description and purpose | What the asset is used for and which activities it supports |
| Owning unit | Unit accountable for objectives or services |
| Asset owner | Ultimately accountable individual or role |
| Custodian / operator | Unit managing or operating the asset |
| Location / environment | Physical site, cloud region, system, or deployment environment |
| Classification | Approved sensitivity or protection level |
| Criticality | Importance to operations and objectives |
| Dependencies | Related services, data, systems, and vendors |
| Lifecycle status | Proposed, deploying, active, suspended, decommissioning, or disposed |
| Risks and controls | Key risks, controls, and related records |
| Vendor / contract | Provider, contract ID, duration, and service terms if applicable |
| Last confirmed date | Timestamp when the owner last confirmed the information |
| Next review date | Scheduled re-review milestone based on risk level |

Do not force every asset type into the exact same set of fields. Data assets need purpose, classification, retention period, and sharing flows; hardware needs serial numbers, locations, and users; services need SLAs, vendors, and dependencies. A shared identifier and structured links enable aggregation without losing domain-specific details.

## 5. Asset classification and valuation

Asset classification helps determine priorities and protection requirements. Asset value is not just purchase price or replacement cost. A dataset may have low direct financial value yet cause major impacts on individuals, reputation, and legal obligations if disclosed. A shared service may generate no direct revenue, yet its disruption impacts multiple units.

### 5.1. Evaluation factors

Organizations should evaluate a combination of:

- **Confidentiality:** consequences if unauthorized parties access or disclose the asset.
- **Integrity:** consequences if data or configurations are altered, distorted, or destroyed.
- **Availability:** consequences if the asset cannot be used when needed.
- **Business impact:** effects on revenue, customers, operations, supply chains, and strategic goals.
- **Legal and contractual impact:** notification obligations, penalties, disputes, or breaches of commitments.
- **Impact on individuals:** privacy, safety, finances, and rights of individuals whose data is processed.
- **Replaceability and recoverability:** time, cost, recoverable data, and reliance on specialists or vendors.
- **Propagation scope:** number of services, units, and partners impacted if the asset suffers an incident.

### 5.2. Example criticality classification scale

An organization may use four illustrative levels:

| Level | Characteristics | Example |
|---|---|---|
| Low | Quickly replaceable, limited impact, and processes no sensitive data | Projector used for standard meeting rooms |
| Medium | Supports operations of one unit; disruption can be handled via workarounds | Internal task management application |
| High | Processes important data or supports essential processes; disruption causes significant impact | CRM system or order management system |
| Very high / critical | Essential dependency, processes large-scale sensitive data, or disruption could cause severe consequences | Payment platform, core identity, or critical transaction processing system |

Specific level names and criteria must be approved in the organization's methodology. Avoid assigning criticality based solely on financial value or one individual's perception. For important services, Business Impact Analysis (BIA) should be used to determine tolerable downtime, dependencies, and recovery requirements.

### 5.3. Separating information classification from service criticality

Data classification describes information sensitivity and handling rules. Service criticality describes the impact if a service stops operating or fails to meet requirements. These two attributes are related but not identical.

For example, a public-facing service may process non-confidential data yet remain highly critical because continuous availability is required. Conversely, a confidential data archive may be accessed infrequently yet require very high confidentiality protection. The register must preserve both dimensions where meaningful.

## 6. Asset owner and related roles

Every asset requires clear accountability. The asset owner is not necessarily the legal owner or the person directly operating the asset. This is a governance role assigned by the organization to hold accountability for the asset's purpose, value, protection requirements, and risks.

### 6.1. Distinguishing roles

| Role | Primary responsibility | Example |
|---|---|---|
| Asset owner | Ultimate accountability for purpose, classification, protection requirements, risk, and lifecycle decisions of the asset | Business unit head owning the CRM service |
| Data owner | Defines processing purpose, classification, quality, access rights, and data retention periods | Customer data owner |
| System / service owner | Accountable for requirements, outcomes, and lifecycle of a system or service | Payment service director |
| Custodian | Manages or safeguards the asset per asset owner requirements | Infrastructure team managing servers and backups |
| Operator / administrator | Performs operational, configuration, maintenance, or support tasks | OS administrator |
| Risk owner | Ultimate accountability for a specific risk that may affect objectives or assets | Unit leader accountable for service disruption risk |
| Control owner | Ensures specific controls are designed and operated | IAM manager overseeing access reviews |
| User | Uses the asset per authorized purpose and granted permissions | Staff accessing CRM to support customers |

One individual may hold multiple roles if appropriate, but responsibilities must be clearly documented. In particular, do not default the technology team as asset owner merely because they manage servers. Business units typically understand service value and impact, while technology teams act as custodians or operators.

### 6.2. Responsibilities of the asset owner

The asset owner is typically responsible for:

- Confirming asset existence, purpose, scope, and consuming units.
- Designating or coordinating designation of data owners, custodians, and required roles.
- Determining value, classification, criticality, and protection requirements.
- Ensuring the asset is linked to key processes, services, and dependencies.
- Participating in risk identification and assessment; confirming business impact.
- Approving or submitting access rights for approval per delegation.
- Defining requirements for controls, retention, backup, recovery, and disposal.
- Monitoring changes, vulnerabilities, exceptions, and related treatment plans.
- Confirming asset information periodically and upon change events.
- Proposing upgrades, replacements, transfers, or decommissioning of the asset.

### 6.3. Reference RACI matrix

| Activity | Asset owner | Custodian / Operator | InfoSec / GRC | Risk owner | Authorized leadership |
|---|---|---|---|---|---|
| Define asset purpose and scope | A/R | C | C | I | I |
| Record and update technical information | A | R | C | I | I |
| Classify and determine criticality | A/R | C | C | C | I |
| Define protection requirements | A | R/C | R/C | C | I |
| Assess related risks | C | C | C | A/R | I |
| Operate technical controls | A | R | C | C | I |
| Approve risk acceptance beyond authority | R (submit) | C | C | R (propose) | A |
| Review lifecycle and propose disposal | A/R | R | C | C | I or A per delegation |

R is Responsible, A is Accountable, C is Consulted, and I is Informed. This is an illustrative matrix; organizations must tailor it to structure and delegation. Every activity requires one clear Accountable role.

## 7. Lifecycle asset management

Assets must be managed from the emergence of need until end of use. Each stage has distinct decisions, controls, and evidence.

```mermaid
flowchart TD
    A[Propose need or asset creation] --> B[Assess purpose, risks, and resources]
    B --> C[Approve procurement / development / intake]
    C --> D[Register, identify, and assign owner]
    D --> E[Classify, configure, and deploy controls]
    E --> F[Operate, monitor, and review]
    F --> G{Change or end of need?}
    G -->|Change| H[Assess impact and update records]
    H --> F
    G -->|End of need| I[Transfer or decommission]
    I --> J[Revoke access, erase data, and dispose securely]
    J --> K[Close record and retain evidence]
```

### 7.1. Proposal and intake

Before purchasing, leasing, or developing an asset, the unit must define the objective, intended owner, data to be processed, criticality, technical requirements, dependencies, and operational resources. Risk assessment must be considered from solution selection, especially when processing sensitive data or using external vendors.

Intake records may include contracts, licenses, vendor details, security requirements, acceptance criteria, initial configurations, and test results. Do not put an asset into operation without an accountable owner or defined minimum protection requirements.

### 7.2. Registration and onboarding into use

Before operation, the asset requires an identifier, owner, custodian, location, status, classification, and links to services or processes. For technology systems, baseline configurations, versions, environments, administrative accounts, and dependencies must be recorded. For data, purpose, source, storage location, sharing flows, and retention periods must be recorded.

Putting into operation should pass appropriate approval gates: security checks, access confirmation, backup, monitoring, resilience, and operational criteria. Unmet requirements must be remediated or managed via an approved exception process.

### 7.3. Operation and maintenance

During operation, custodians and operators perform maintenance, patching, monitoring, backup, configuration management, and incident handling. The asset owner monitors whether the asset continues meeting its purpose and protection requirements. Material changes must update records and re-evaluate risks as needed.

Organizations must track vendor support status, licenses, certificates, capacity, performance, vulnerabilities, and resilience. End-of-support or unpatchable assets can elevate risk and require replacement plans or compensating controls.

### 7.4. Change and transfer

When an asset changes owner, location, purpose, configuration, environment, or vendor, the change must be logged and impact assessed. Transfers must identify the incoming accountable person, related data and access rights, operational documentation, contracts, and open actions.

Do not merely change the owner field in a system without handing over risk context, exceptions, maintenance schedules, dependencies, and evidence. The receiving party must confirm understanding of responsibilities and sufficient authority to accept.

### 7.5. Decommissioning and disposal

When an asset is no longer needed, the asset owner coordinates with technology, information security, procurement, and relevant functions to:

- Confirm the asset no longer supports essential processes or dependencies.
- Plan service or data migration if needed.
- Revoke accounts, keys, certificates, tokens, and access rights.
- Erase data or destroy storage media using an appropriate method.
- Handle backups, exports, copies at vendors, and long-term archives.
- Reclaim licenses, terminate contracts, and process physical assets.
- Update architecture diagrams, the asset inventory, and the risk register.
- Retain evidence of destruction, handover, and asset closure approval.

If data must be retained to fulfill obligations or preserve evidence, retention schedules or legal holds must be applied per procedure. Deleting data from primary systems while leaving unmanaged copies can allow risk to persist.

## 8. Linking assets to risks and controls

Information security risk is always tied to an objective, asset, or activity that could be impacted. The asset inventory must enable linking to risk scenarios, controls, and treatment decisions.

Example with a customer database:

- **Asset:** database containing identifying info, contact details, and transaction history.
- **Value:** supports service delivery, customer care, and fulfilling obligations.
- **Threat:** unauthorized actors seeking access or employees misusing privileges.
- **Vulnerability:** overly broad permissions, shared accounts, or lack of data download monitoring.
- **Risk scenario:** account compromise leads to copying and disclosure of customer data.
- **Impact:** affects customers, reputation, operations, and legal or contractual obligations.
- **Controls:** least privilege, MFA, encryption, logging, data download alerts, and access reviews.
- **Evidence:** permission lists, configurations, logs, review results, and alert handling records.
- **Residual risk:** remaining risk level after considering operating controls.

The asset owner confirms value and protection requirements; the risk owner is accountable for the specific risk; the control owner ensures controls operate; the custodian executes technical management. These roles must be linked in records so decision-makers understand who is accountable for each part.

### 8.1. Dependency mapping and cascading impact

One asset may support multiple services, and one service may depend on multiple assets. Organizations must record relationships such as:

- Applications depending on databases, identity services, and networks.
- Business services depending on cloud platforms or payment providers.
- Data synchronized between internal systems and third parties.
- A service account holding permissions across multiple environments.
- Shared infrastructure serving multiple business units.

When a shared component fails, impact can cascade across multiple services. Dependency maps help organizations determine blast radius, prioritize recovery, and avoid underestimating concentration risk.

```mermaid
flowchart TD
    A[Online Sales Service] --> B[E-commerce Application]
    B --> C[Customer and Order Database]
    B --> D[Identity Service]
    B --> E[Third-Party Payment Gateway]
    B --> F[Cloud Platform]
    F --> C
    G[Business Unit] --> A
    H[Technology Team] --> B
    H --> D
    I[Vendor] --> E
    I --> F
```

This diagram is only a conceptual model. In practice, organizations must record component identifiers, owners, interfaces, and data flows in updatable tools or records.

## 9. Assets at vendors and in cloud environments

Assets do not necessarily reside inside the organization's physical facilities or under its direct technical administration. SaaS services, cloud platforms, data processing services, and leased equipment may hold or impact organizational assets.

### 9.1. Ownership, control, and responsibility

When using external services, distinguish:

- Legal ownership of data, software, or equipment.
- Contractual or licensed usage rights.
- Technical configuration and operational authority.
- Responsibility for protecting data and services.
- Rights to inspect, request evidence, and terminate services.

A vendor may operate infrastructure, yet the organization remains responsible for data usage purposes, vendor selection, configurations within its control, and its risk decisions. Contracts must clarify roles, responsibilities, processing locations, subcontractors, incident notification, retention, return, and deletion of data.

### 9.2. Shared responsibility in the cloud

The shared responsibility model divides duties between the cloud service provider and the customer. Exact scope depends on the service model:

| Layer | Typical provider responsibility | Typical customer responsibility |
|---|---|---|
| Physical infrastructure | Protecting data centers, hardware, and physical environment | Reviewing provider assurance, selecting regions, and configuring services |
| Platform and services | Operating platform components per service model | Securely configuring, managing accounts, permissions, and service usage within scope |
| Data | Providing storage mechanisms and contractual protections | Defining purpose, classification, access rights, encryption, and appropriate retention |
| Identity and configuration | Providing management tools and mechanisms | Managing identities, secrets, keys, permissions, and customer-controlled configurations |
| Applications | May provide platform or software | Managing code, application configuration, data, and usage permissions depending on model |

This table is generalized; actual responsibilities must be grounded in contracts, architecture, and specific IaaS, PaaS, or SaaS models. The asset register should record vendor, service, deployment region, related data, internal owner, and operational responsibilities.

### 9.3. Concentration risk and exit plan

If multiple critical services depend on one vendor, cloud region, or identity platform, an outage can cause simultaneous impact. Organizations must identify concentration risk, evaluate replaceability, data portability, and an exit plan. Plans must consider data formats, transition timelines, costs, access during transition, and data deletion evidence upon termination.

## 10. Access control and asset usage

Assets should only be used for approved purposes and by authorized individuals or systems. Asset governance must connect with identity and access management (IAM).

Baseline requirements include:

- Identifying owners who approve access rights.
- Granting permissions by role and business need, applying least privilege.
- Using individual named accounts; restricting shared accounts.
- Protecting privileged accounts, API keys, and service credentials.
- Reviewing permissions periodically and upon role, duty, or contract changes.
- Revoking permissions promptly when no longer needed or when assets are transferred.
- Logging and monitoring sensitive actions.
- Separating duties for sensitive activities such as approvals, data exports, and configuration changes.

Access rights must be tied to specific assets and authorized approvers. Belonging to a department does not automatically grant an employee access to every asset of that department.

## 11. Reviewing and maintaining asset inventory quality

An asset inventory rapidly loses value if not updated. Organizations must define data owners, update sources, review frequency, and trigger events.

### 11.1. Update trigger events

- Purchasing, leasing, developing, or deploying new assets.
- Changing owner, consuming unit, or location.
- Changing architecture, configuration, environment, or version.
- Adding new data flows, integrations, or vendors.
- Changing data purpose, classification, or retention period.
- Incidents, audit findings, or emerging risks.
- Suspending, transferring, replacing, or disposing of assets.
- Changes in legal, contractual, or business requirements.

### 11.2. Confirmation frequency

Review frequency should be based on criticality and rate of change. Critical assets, sensitive data, and multi-party services may require more frequent confirmation. Less important assets may be reviewed on longer cycles if reliable automated sources exist and no significant changes occur.

Owners must confirm key fields such as purpose, classification, owner, location, dependencies, and status. Unconfirmed records, ownerless records, or conflicting information must be placed on a remediation queue rather than assumed accurate.

### 11.3. Asset data quality management

Asset register quality can be assessed by:

- **Completeness:** percentage of in-scope assets recorded.
- **Accuracy:** degree of match between records and reality.
- **Uniqueness:** percentage of non-duplicate records.
- **Accountability:** percentage of critical assets with an owner and custodian.
- **Currency:** percentage of records confirmed within the cycle.
- **Linkage:** percentage of critical assets linked to services, data, risks, and controls.
- **Traceability:** ability to inspect change history and approval evidence.

## 12. Measuring asset governance effectiveness

Metrics inform leadership whether the asset inventory is reliable and governance mechanisms are working. Reference metrics include:

| Objective | Metric | Meaning |
|---|---|---|
| Asset coverage | Percentage of in-scope assets registered | Evaluates inventory completeness |
| Clear accountability | Percentage of critical assets with a confirmed asset owner | Detects assets lacking an accountable party |
| Timely updates | Percentage of records confirmed by owners within deadline | Evaluates information currency |
| Appropriate classification | Percentage of data assets classified per criteria | Supports selecting protection levels |
| Lifecycle management | Percentage of end-of-support assets with a treatment plan | Tracks obsolete technology risk |
| Access control | Percentage of critical assets with on-time access reviews | Evaluates access management |
| Secure disposal | Percentage of retired assets with evidence of access revocation and data handling | Reduces residual asset risk |
| Dependency management | Percentage of critical services with updated dependency maps | Supports impact analysis and recovery |

Each metric requires a definition, formula, scope, data source, accountable owner, frequency, and alert threshold. For instance, the percentage of critical assets with a confirmed owner must define which assets form the denominator and which fields "confirmed" means the owner checked. Do not optimize merely for record counts, as that can yield a large yet duplicate or inaccurate inventory.

## 13. Example: asset governance for a CRM service

An enterprise uses a SaaS-based CRM service to store customer records, transaction history, and support requests. The service integrates with the sales system, email delivery platform, and analytics data warehouse. The vendor operates the platform, while the enterprise manages accounts, data, and customer-scope configurations.

### 13.1. Identification and assignment

The enterprise records CRM as a critical service, linking component assets: customer data, user accounts, integration APIs, workflow configurations, SaaS contract, and data exports. The Customer Care Unit Lead is designated as service/asset owner; the data owner oversees data requirements; the technology team acts as custodian for configurations and integrations; procurement manages the contract; GRC supports methodology and risk tracking.

### 13.2. Classification and assessment

Customer data is classified per data policy. The service is assessed for criticality based on disruption impact, number of dependent processes, and availability of alternate channels. Identified risks include unauthorized access, bulk data export, sharing misconfigurations, and vendor outages.

### 13.3. Controls and evidence

- Access rights are granted by role and approved by the owner.
- Administrative accounts use strong authentication and are reviewed periodically.
- API keys are stored in an approved secret vault with rotation schedules.
- Sharing and integration configurations are verified prior to change.
- Access and data export logs are monitored.
- Contracts specify protection duties, incident notification, investigation support, and data deletion upon termination.
- Data export and migration plans are tested to reduce vendor lock-in.

Evidence includes the asset register, data catalog, access approvals, configurations, logs, review outcomes, vendor records, and exit plan. When the service changes or the vendor suffers an incident, the owner can identify affected assets and processes to assess risk and make decisions.

## 14. Common mistakes

- **Inventorying only hardware:** missing data, software, services, accounts, APIs, and third-party dependencies.
- **Treating the asset register as a static list:** failing to update upon deployment, change, or disposal.
- **Failing to designate owners:** no one accountable for confirming value, classification, and protection requirements.
- **Confusing owner with operator:** assigning business decision responsibility to technical operations without matching authority.
- **Valuing assets solely by purchase price:** ignoring data, customer, legal, and continuity impacts.
- **Failing to link assets to services:** difficulty determining cascading impact when a component fails.
- **Failing to manage cloud and SaaS assets:** not knowing where data resides, who configures it, and what the vendor covers.
- **Omitting temporary assets:** test environments, data copies, leased gear, and project accounts go unmanaged.
- **Failing to revoke access at disposal:** accounts, keys, or data copies remain active after asset retirement.
- **Lacking confirmation evidence:** inventory lists an owner who has never reviewed or confirmed the info.
- **Maintaining duplicate records:** multiple conflicting data sources distort reporting and decisions.

## 15. Self-check for asset governance maturity

When reviewing the asset governance program, ask yourself:

- Does the scope cover data, hardware, software, services, accounts, and third-party assets?
- Does each critical asset have a unique identifier and clear purpose?
- Are an asset owner and custodian designated with clearly separated duties?
- Are assets classified by sensitivity and criticality?
- Does the inventory link assets with services, data, risks, controls, and vendors?
- Are there data sources and workflows to update when assets change?
- Are access rights approved, reviewed, and revoked across the lifecycle?
- Do end-of-support or unneeded assets have replacement or disposal plans?
- Is there evidence for data deletion, access revocation, and service termination?
- Do metrics reflect inventory completeness, accuracy, currency, and traceability?

Asset governance establishes the foundation for an organization to understand which assets support its objectives, who is accountable, and what level of protection is needed. When assets are identified, classified, linked to risks, and managed across their lifecycle, the organization can prioritize resources effectively, close accountability gaps, and provide reliable evidence for governance decisions and audits.
