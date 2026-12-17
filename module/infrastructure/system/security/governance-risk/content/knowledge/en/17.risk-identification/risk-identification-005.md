# Asset Analysis

An organization cannot fully assess information security risks without first understanding what it is protecting and why those items matter. Customer data, payment systems, source code, administrative accounts, warehouse equipment, specialized personnel, and vendor services can all be assets. An asset can be disclosed, altered, lost, disrupted, or misused; the resulting impact depends on its role in operations and on other assets that rely on it. **Asset analysis** identifies an asset's value, scope, owner, protection requirements, and relationships in order to uncover meaningful risk scenarios.

In the **SECURITY_GOVERNANCE_RISK** module, learners approach information security risk governance from asset identification, risk appetite definition, impact assessment, and response selection to residual risk monitoring. Asset analysis is a foundational part of risk identification: it clarifies what creates value for the organization, which assets support business objectives, where information is stored and processed, who is accountable, and how an incident in one component can affect others. The results help the organization define scope accurately, formulate risk statements, assess impact, and prioritize resources.

## Learning Objectives

After this lesson, learners can:

- Explain the role of asset analysis in information security risk identification and governance.
- Distinguish primary assets, supporting assets, information assets, and components in a technology environment.
- Identify assets, intended purpose, owners, locations, scope, and dependent parties.
- Evaluate asset value and criticality based on impact to confidentiality, integrity, availability, and business objectives.
- Build or improve an asset inventory with attributes sufficient to support risk assessment.
- Analyze relationships among assets, threats, weaknesses, controls, and risk scenarios.
- Prioritize assets and identify information requiring verification and updates throughout the lifecycle.

## 1. What is an asset in risk governance?

An **asset** is anything of value to the organization or its stakeholders that needs appropriate management and protection. In information security, assets are not limited to hardware or software. Information, processes, services, people, knowledge, identities, physical facilities, and third-party services can also be assets.

An asset's value may come from revenue generation, operational support, maintaining trust, meeting obligations, protecting people, preserving trade secrets, or providing evidence. An asset does not need a high purchase price to be critical. An encryption key, an administrative account, or a customer list may have low replacement cost yet cause severe consequences if exposed or compromised.

### Primary assets and supporting assets

Two groups can be distinguished to understand the relationship between business value and supporting infrastructure:

- **Primary assets:** items with direct value to objectives and operations, such as customer information, transaction data, payment processes, customer support services, trade secrets, or services delivered to users.
- **Supporting assets:** components that help create, process, store, transmit, or protect primary assets, such as applications, servers, networks, endpoints, accounts, staff, locations, cryptographic keys, and vendors.

For example, order data is a primary information asset; the e-commerce platform, database, identity service, network, operations staff, and cloud platform are supporting assets. An incident affecting a supporting asset can compromise the availability or integrity of primary assets.

This distinction is not a mandatory taxonomy for every organization. An asset may support one activity while serving as a primary asset for another unit. Determine its role according to the objectives and scope under analysis.

### Common asset categories

| Category | Examples | Value or risks to consider |
|---|---|---|
| Information and data | Customer records, employee records, transactions, contracts, reports, logs | Disclosure, corruption, loss, improper retention, or inability to retrieve |
| Processes and services | Payments, order fulfillment, access provisioning, customer support, production operations | Disruption, inaccurate output, missed deadlines, or reliance on a single step |
| Applications and software | ERP, CRM, websites, APIs, mobile apps, document management systems | Vulnerabilities, logic flaws, misconfiguration, unauthorized access, or end of support |
| Infrastructure and networks | Servers, network devices, cloud platforms, storage, data centers | Hardware failure, connectivity loss, misconfiguration, single points of failure, or weak recovery |
| Identities and credentials | User accounts, service accounts, API keys, digital certificates, cryptographic keys | Account takeover, privilege abuse, secret leakage, or inability to revoke access |
| People and knowledge | Staff, specialists, administrators, technical documentation, operational know-how | Single-person dependency, mistakes, skill gaps, knowledge loss, or privilege abuse |
| Devices and physical facilities | Computers, mobile devices, warehouse gear, server rooms, offices | Theft, damage, unauthorized physical access, unsuitable environmental conditions |
| Vendors and partners | Cloud, payment, shipping, data processing, technical support services | Disruption, leakage, concentration dependence, service changes, or contract breaches |
| Records and evidence | Minutes, approvals, logs, audit trails, backups | Tampering, loss, incompleteness, or inability to substantiate decisions |

One asset may span multiple categories. For example, a source code repository is valuable information, stored inside a software system, and accessed through employee identities. When building an inventory, avoid duplicate entries that fail to distinguish the logical asset from the system storing it.

## 2. Why perform asset analysis?

### Identifying the right objects to protect

If an organization maintains only an equipment list, it may overlook data in email, spreadsheets, backups, SaaS apps, or vendor-processed stores. Asset analysis broadens visibility from infrastructure to information, operations, people, and dependencies.

### Understanding business impact

A system may be critical because it supports multiple services, processes sensitive data, or acts as the sole system of record. Asset analysis reveals the consequences when an asset loses trustworthiness or usability, enabling risk assessment grounded in impact rather than purely technical severity.

### Establishing accountability

Assets require an appropriate owner or accountable point of contact. When it is unclear who decides intended use, classification, access rights, or retention periods, risk treatment often stalls or bounces between departments.

### Uncovering dependencies and cascading risk

An application may depend on an identity service, network, DNS, database, cloud provider, and a specialized operations team. An outage in a shared component can impact multiple services. Relationship analysis surfaces concentration risk and single points of failure.

### Supporting classification, controls, and prioritization

An asset's value, sensitivity, and availability requirements inform classification, access control, encryption, backup, monitoring, retention, and recovery plans. Critical assets warrant priority assessment and control effectiveness checks.

## 3. Analysis scope and asset recording granularity

Before building an inventory, decide at what level the organization is analyzing assets. An asset can be described at the service, system, dataset, technical component, or specific record level. Without consistent granularity, the inventory becomes either too broad to manage or too detailed to maintain.

### Define the scope

Scope may cover:

- A business process or service.
- A business unit, legal entity, site, or user group.
- An application, platform, or technology environment.
- A dataset or record group.
- A supply chain or outsourced service.
- The entire enterprise during a risk assessment cycle.

Clearly document boundaries, accountable units, data collection timestamps, and out-of-scope components that can still exert influence. For instance, an e-commerce platform analysis might exclude banking systems while still logging the external payment gateway as a dependency.

### Select appropriate granularity

An entry labeled "IT systems" is too broad to define access rights or recovery plans. Conversely, logging every minor hardware part in an enterprise risk register creates unsustainable maintenance overhead. A hierarchy can be used:

```text
Business service
  └── Application / platform
       ├── Application components
       ├── Data and storage repositories
       ├── Identities and service accounts
       └── Dependent infrastructure / vendors
```

Granularity should suffice to attach owner, value, scope, controls, and risks. Technical catalogs like a CMDB, hardware inventory, or data catalog can hold fine-grained attributes; the risk register references the appropriate record instead of duplicating every field.

### Avoid confusing assets with storage locations

A dataset is an information asset; databases, export files, and backups are storage locations or instances of that asset. An application is a software asset; the servers or cloud platform hosting it are supporting assets. Capture the relationship between them so copies are neither treated as wholly independent assets nor overlooked in risk exposure.

## 4. Methods for identifying and collecting asset information

No single source holds a complete asset catalog. Combine inputs across business, technical, data, vendor, and operational functions.

### Review existing inventories

Sources may include asset catalogs, CMDBs, data catalogs, architecture diagrams, SaaS application lists, procurement records, contracts, vendor lists, network maps, documentation repositories, and configuration management records.

For each source, check the owner, last update date, coverage scope, collection method, and data quality. Stale inventories or lists updated only upon hardware purchase often miss cloud apps, service accounts, and current data flows.

### Interview owners and users

Speak with business owners, information owners, data owners, system owners, IT, information security, procurement, records management, and direct users. Suggested questions:

- Which assets or information are essential to meet the unit's objectives?
- What happens if the asset is unavailable for an hour, a day, or a week?
- Who decides intended purpose, classification, access rights, and retention periods?
- Where is the asset stored, what copies or exports exist, and who can access them?
- Which systems or vendors are required for the asset to operate?
- Are any assets used in practice that do not appear in the official catalog?
- Which retired assets still hold residual data, accounts, or active permissions?

Ask for concrete examples of a recent transaction, record, or restore test. Claims like "the unit uses only official systems" should be cross-checked against procurement data, access logs, and actual work habits.

### Technical and data discovery

Device management, network discovery, configuration management, identity governance, application scanning, and endpoint protection platforms can help surface technical assets. Data discovery tools can detect data stores, files containing sensitive info, or unregistered copies.

Tool outputs require validation and business context. An active server does not automatically explain which process it supports or what impact occurs if it goes down. Conversely, non-technical assets such as paper contracts, trade secrets, and specialist knowledge will not appear in discovery tools.

### Contract and vendor review

Contracts, procurement files, service invoices, vendor assessments, and architecture docs can uncover external services in use. Identify which data is shared, processing locations, support access rights, subcontractors, service levels, exit options, and incident responsibilities.

### Observation and physical verification

Observing workflows and work environments uncovers unrecorded devices, documents, spreadsheets, storage repositories, or communication channels. Newly discovered assets must be verified for purpose, owner, scope, and status before adding them to official catalogs.

### Reconcile and deduplicate records

Match records across sources using identifiers, names, locations, owners, network addresses, or application relationships. Do not merge records automatically merely because names match; they may represent production versus test environments or distinct services. Document matching rules, source records, and deduplication decisions.

## 5. Attributes to record in an asset inventory

An inventory should capture enough data to identify, value, assign, and link risks. Not every asset needs every field; mandatory and optional fields can vary by asset type.

| Attribute | Meaning | Example |
|---|---|---|
| Asset ID | Unique identifier in the inventory | APP-CRM-01 |
| Name and description | Recognizable name and function | Customer Relationship Management System |
| Asset type | Information, application, infrastructure, people, service, facility | Application / data |
| Purpose and supported processes | What the asset is used for | Managing customer profiles and interactions |
| Owner | Person or role accountable | Commercial Director |
| Custodian / operator | Unit managing or operating the asset | Enterprise Platform Team |
| Location and environment | Where it is stored, processed, or deployed | SaaS, cloud region, data center, office |
| Classification | Label per internal policy | Internal / Confidential / Restricted |
| Value and criticality | Impact if lost, exposed, altered, or disrupted | High for customer data |
| CIA and related properties | Requirements for confidentiality, integrity, availability, authenticity, traceability | High integrity, high availability |
| Dependencies | Related assets, services, or vendors | IAM, payment API, cloud platform |
| Lifecycle status | Proposed, active, suspended, retired | Active |
| Retention / disposal requirements | Retention period and end-of-life handling | Per customer record retention schedule |
| Verification date | When the owner or steward confirmed the record | Most recent review date |
| Source and evidence | Data source and verification records | CMDB, contract, owner sign-off |

### Distinguishing owner and custodian

The owner is accountable for value, intended purpose, protection requirements, and business decisions within assigned scope. The custodian or operator is responsible for technical administration, storage, backups, configuration, and operations per approved requirements. One person may wear multiple hats in a small organization, yet accountabilities must remain clear and avoid segregation-of-duties conflicts.

### Ensuring inventory maintainability

Avoid forcing units to manually enter unused or unverifiable fields. Every field needs a clear definition, data source, maintainer, and validation cadence. Critical fields like owner, status, classification, and dependencies should be reviewed more frequently than static attributes.

## 6. Evaluating asset value and criticality

Asset value must be viewed from the perspectives of the organization and stakeholders. Purchase price or replacement cost is only part of the picture; losing confidentiality, integrity, or availability can carry far greater consequences.

### Assessing by CIA

- **Confidentiality:** consequences if unauthorized parties view or receive the information.
- **Integrity:** consequences if information or systems are altered, deleted, forged, or processed erroneously.
- **Availability:** consequences if the asset cannot be accessed or used when needed.

Some organizations also evaluate authenticity, traceability, accountability, privacy, and resilience. Not every asset shares the same priorities. For instance, transaction data requires high integrity and traceability; order intake services require high availability; HR records may demand strict confidentiality.

### Assessing business impact

Dimensions to consider include:

- Revenue, costs, assets, and cash flow.
- Ability to deliver products or services.
- Customers, employees, partners, and human safety.
- Legal, contractual, licensing obligations, and regulatory sanctions.
- Reputation, trust, and competitive advantage.
- Investigation, traceability, and evidentiary capability.
- Recovery time and tolerable data loss.

Business Impact Analysis (BIA) can help pinpoint critical processes, services, and assets, tolerable downtime, and RTO/RPO where applicable. Thresholds must rest on business needs and realistic capability, not guesswork.

### Considering sensitivity and obligations

Personal data, financial data, health data, trade secrets, contractually confidential information, and records subject to retention rules require differentiated protection. Owners should collaborate with legal, privacy, and compliance to verify applicable obligations. Do not infer classification purely from field names or storage locations.

### Using a consistent rating scale

Organizations may adopt qualitative tiers such as Low, Medium, High, Critical or an approved numeric scale. Each tier must define concrete criteria. For instance, "High" impact can be anchored to downtime duration, affected customer counts, financial loss bands, or breached obligations. Do not let a composite score mask a severe impact along a single dimension.

## 7. Asset classification and protection requirements

Classification converts judgments on value and sensitivity into consistent handling rules. Labeling schemes must follow organizational policy; the table below illustrates a tiered model.

| Illustrative tier | Characteristics | Handling controls to consider |
|---|---|---|
| Public | Approved for broad public release | Accuracy checks and publication approval |
| Internal | For internal operations only, not public | Employee need-to-know access, sharing controls |
| Confidential | Disclosure may cause significant impact | Tight access control, protection at rest and in transit, access monitoring |
| Highly Sensitive / Restricted | Disclosure or alteration may cause severe consequences | Least privilege, additional approvals, encryption, monitoring, copy controls |

The organization must define criteria, examples, and handling rules for each tier. Classification does not rest on asset name alone; one system can hold data across multiple sensitivity tiers. In such cases, determine partitioning, access restrictions, and export controls.

### Linking classification to controls

Classification informs requirements for:

- Access rights, authentication, and segregation of duties.
- Encryption at rest, in transit, and in backups.
- Logging, monitoring, and alerting.
- Internal sharing, external sharing, and data transfers.
- Retention, archiving, deletion, and media destruction.
- Backup, recovery, and continuity.
- Physical protection and media transport.

Do not assume a label automatically enforces effective controls. Standards, procedures, configurations, owners, and operating evidence are required to implement the protections.

## 8. Analyzing relationships and dependencies among assets

Assets rarely operate in isolation. A service may rely on applications, databases, networks, identities, DNS, encryption keys, vendors, staff, and locations. Relationship analysis reveals cascading impacts and concentration points.

### Identifying relationships

Common relationship types:

- **Usage:** a process uses an application or dataset.
- **Storage:** data resides in a database, file store, or cloud platform.
- **Access:** users, service accounts, or vendors access an asset.
- **Data transfer:** information flows across APIs, networks, email, or file transfer channels.
- **Service dependency:** an application requires an identity provider, DNS, network, or external platform.
- **Management:** an owner, custodian, or vendor is accountable for a component.
- **Backup and recovery:** an asset relies on backup stores, keys, and recovery workflows.

### Mapping dependencies

Example of an online payment service:

```text
Payment service
  ├── Payment application
  │    ├── Transaction API
  │    └── Transaction database
  ├── Identity and authentication service
  ├── Network connectivity and DNS
  ├── Cryptographic keys and key management service
  ├── Payment gateway provider
  ├── Operations and incident response team
  └── Backup, monitoring, and recovery
```

If the identity service goes down, multiple applications may fail to authenticate users. If encryption keys are lost, backed-up data may become unrecoverable. If the payment gateway suffers an outage, transactions can halt even while internal systems stay healthy.

### Identifying single points of failure and concentration risk

A single point of failure is a component whose outage can halt all or most of a function without an effective fallback. Concentration risk arises when multiple services share a single vendor, cloud region, network link, identity platform, or specialist team.

Not every shared dependency is a single point of failure. Verify whether redundancies are truly independent, whether failover has been tested, whether data stays synchronized, and whether the vendor can sustain capacity during widespread outages.

### Examining non-technical dependencies

A process may rely on a single specialist, a sole approver, one physical site, one courier, or one contract. Losing key personnel or access to critical records can cause disruption even when IT infrastructure remains intact.

## 9. From assets to risk scenarios

An asset inventory states what the organization has; risk analysis must go further to clarify what could happen to those assets and which objectives are impacted. Discovering an asset or weakness alone is not a complete risk statement.

### Combining assets, threats, and weaknesses

A scenario typically examines:

1. **Assets and objectives:** what holds value and needs protection?
2. **Threats or harmful sources:** which actors, events, or conditions can cause impact?
3. **Weaknesses or exposure conditions:** what can be exploited or elevate event likelihood?
4. **Risk event:** what unwanted occurrence could take place?
5. **Consequences:** how are operations, customers, data, obligations, or reputation affected?
6. **Existing controls:** what measures prevent, detect, or correct the scenario?

For example, the asset is transaction data; the threat is an abused internal account; conditions are excessive write privileges and lack of independent reconciliation; the event is unauthorized transaction modification; consequences are settlement discrepancies, customer complaints, and investigation costs.

### Risk statement template

> Due to [condition or weakness related to the asset], [risk event] may occur to [asset or activity], resulting in [consequence] and impacting [objective].

Example:

> Because the design document repository is shared via broad links and vendor access is not reviewed at project completion, parties without ongoing business need may continue accessing or downloading product blueprints, resulting in trade secret disclosure and harming competitive advantage.

Statements must be validated with owners and stakeholders. Where causes or consequences lack evidence, note assumptions and verification tasks.

### One asset can have multiple scenarios

A single database may face risks of disclosure, alteration, deletion, outage, or unrecoverable failure. These scenarios can carry distinct likelihoods, impacts, controls, and owners. Separate them into individual risk statements whenever assessment or treatment differs.

### One scenario can affect multiple assets

An identity provider outage can impact multiple applications and services. Record directly affected assets, cascading dependencies, and impacted business objectives. Avoid recording only the asset where the issue was first spotted.

## 10. Step-by-step asset analysis workflow

The following workflow supports structured analysis and feeds results into risk governance.

### Step 1: Define objectives and scope

Select the process, service, business unit, or system to analyze. Record business objectives, boundaries, legal entities, sites, audiences, and out-of-scope dependencies.

### Step 2: Gather existing inventories and sources

Review CMDBs, data catalogs, applications, devices, contracts, architecture diagrams, procurement records, and operational docs. Note source, timestamp, and limitations for each input.

### Step 3: Verify assets with owners

Interview business owners, information owners, data owners, system owners, and operators. Confirm purpose, scope, status, owner, custodian, and users.

### Step 4: Classify and value assets

Assess confidentiality, integrity, availability, traceability, privacy, and business impact. Align with organizational obligations and classification rules.

### Step 5: Map locations, copies, and information flows

Record where data is created, accessed, processed, stored, backed up, shared, and destroyed. Account for copies, exports, test environments, and remote support access.

### Step 6: Map relationships and dependencies

Link assets to processes, applications, infrastructure, identities, staff, locations, and vendors. Identify single points of failure, shared dependencies, and backup options.

### Step 7: Identify threats, weaknesses, and controls

Examine threat sources, exposure conditions, existing controls, and operating evidence. Record gaps or items needing verification.

### Step 8: Build risk scenarios

Translate analysis into risk statements specifying conditions, events, and consequences. Link to objectives, assets, owners, and controls.

### Step 9: Validate, prioritize, and advance

Confirm the inventory with owners, prioritize assets by impact and dependency criticality, and enter scenarios into the risk register to evaluate likelihood and impact per organizational methodology.

### Step 10: Maintain and update

Establish review cycles and update triggers. Whenever new assets are created, migrated, change owners, switch vendors, or retire, update catalogs, relationships, and associated risk records.

## 11. Prioritizing assets and focusing resources

Not every asset warrants equal depth of analysis or control investment. Prioritization should reflect business impact, exposure, and propagation potential.

### Prioritization factors

- Impact on services and business objectives.
- Sensitivity and types of data processed.
- Impact on customers, employees, partners, and human safety.
- Legal, contractual, and licensing obligations.
- Degree to which multiple processes or services depend on it.
- Substitutability, recovery time, and fallback options.
- Exposure to networks, users, vendors, and external environments.
- Incident history, weaknesses, and control effectiveness.

### Sample priority tiers

| Tier | Illustrative characteristics | Treatment focus |
|---|---|---|
| Critical | Assets supporting critical services, processing highly sensitive data, or causing severe impact if compromised | Confirm owner, dependencies, and controls; prioritize risk assessment and recovery plans |
| High | Assets important to operations, customers, or obligations | Assess on an appropriate cycle, monitor changes and gaps |
| Medium | Operational support assets replaceable or recoverable within tolerable limits | Maintain inventory and baseline controls; review upon change |
| Low | Low-impact assets holding no sensitive data and easily replaced | Manage via standard lifecycle, review when status changes |

This is an example, not a mandatory scale. Organizations must define thresholds, criteria, and approval authorities. An asset may merit high priority due to mandatory compliance or shared dependency even when its standalone value appears modest.

### Avoid ranking solely by financial cost

A low-cost device can still be a single point of failure. A document cheap to produce may contain vital trade secrets or legal evidence. Evaluate non-financial impacts and cascading reach alongside monetary value.

## 12. Practice case: asset analysis of an online sales platform

A retail enterprise operates a sales platform across web and mobile apps. Workflows include order intake, payment, warehouse management, shipping, and customer support. The service relies on a cloud platform, an external payment gateway, shipping carriers, and a CRM system.

### Asset identification

| Asset | Category | Owner or contact | Purpose and value |
|---|---|---|---|
| Customer data | Information | Customer business lead / data owner | Supports transactions, care, and request handling |
| Order data | Information | Order process owner | Records items, quantities, pricing, and status |
| E-commerce platform | Application / service | Digital product owner | Receives and processes customer orders |
| Transaction database | Data / infrastructure | Data owner and system owner per scope | Stores transaction details and statuses |
| Identity service | Supporting service | IAM owner | Authenticates customers and staff |
| Payment gateway | Vendor / service | Payment owner and vendor owner | Processes payment transactions |
| Shipping service | Vendor / service | Logistics owner | Picks up and delivers orders |
| Administrative accounts | Identity | System / IAM owner | Configuration and operational administration |
| Logs and reconciliation records | Records / evidence | Finance and operations | Investigation, traceability, and transaction confirmation |

This list is a starting point. Official owners, contract scopes, data regions, subcontractors, backups, and test environments still require verification.

### Value and protection assessment

Customer data may demand high confidentiality; order and transaction data require high integrity and traceability; the sales platform and identity service require high availability to sustain operations. Logs and reconciliation records must be protected from tampering and retained for required periods.

### Dependency mapping

The website depends on DNS, CDN, cloud infrastructure, and the identity service. Payment processing depends on the payment gateway and API integrations. Warehouse fulfillment depends on order data and connectivity to the WMS. Customer support depends on CRM and customer data.

If the payment gateway goes down, customers cannot complete purchases even though the website remains reachable. If the identity service fails, staff cannot log into operational tools. If order data is corrupted, consequences propagate across warehouse, shipping, billing, and reporting.

### Building risk scenarios

Example:

> Because access to the order database is not adequately segregated between application accounts and administrative accounts, a compromised account could alter transaction records, leading to wrong deliveries, inaccurate reconciliation, customer disputes, and financial loss.

The scenario must be evaluated with evidence of access permissions, configurations, logs, change processes, and recovery capability. The business owner confirms consequences; the system owner and information security verify technical conditions; the risk owner tracks assessment and remediation actions.

## 13. Asset lifecycle management

An asset inventory is not a one-time static document. Assets evolve as they are proposed, procured, deployed, migrated, shared, upgraded, transferred, or retired.

| Lifecycle stage | Actions required | Evidence to retain |
|---|---|---|
| Proposal / procurement | Define purpose, owner, data, vendor, and protection requirements | Proposal, risk assessment, procurement records |
| Onboarding / registration | Assign ID, record attributes, location, status, and owner | Inventory record, handover minutes |
| Deployment / configuration | Confirm scope, classification, access, controls, and dependencies | Architecture docs, configurations, approvals |
| Operation / change | Update owner, version, data flows, locations, and controls | Change logs, impact assessments, inventory reviews |
| Transfer / outsourcing | Assess recipient, contract, access rights, and responsibilities | Contracts, vendor records, sharing approvals |
| Backup / recovery | Maintain copies, keys, recoverability, and recovery priority | Backup schedules, test results, recovery plans |
| Decommissioning | Revoke access, purge data, sanitize media, and update dependencies | Revocation records, deletion certificates, logs, updated inventory |

### Triggers for asset review

- Launching a new application, service, or dataset.
- Changing owner, operating unit, or intended purpose.
- Migrating systems, shifting storage regions, or changing vendors.
- Adding data flows, APIs, service accounts, or subcontractors.
- Incidents, audit findings, or test outputs revealing missing inventory entries.
- Changes in classification, retention obligations, or protection requirements.
- Decommissioning a system while residual data, copies, accounts, or links remain.

## 14. Evidence and asset data quality

An inventory is reliable only when entries have provenance, verification, and ongoing maintenance. Evidence may include:

- Asset catalog and change history.
- Owner or steward sign-offs.
- Architecture diagrams, network diagrams, and data flow diagrams.
- CMDB, device discovery outputs, and application registries.
- Contracts, procurement records, and vendor assessments.
- Classification records, impact assessments, and retention schedules.
- Access lists, configurations, and logs.
- Backup, restore test, and drill results.
- Decommissioning, access revocation, and data destruction records.

### Inventory quality criteria

| Criterion | Check questions |
|---|---|
| Completeness | Have critical assets, copies, and dependencies been captured? |
| Accuracy | Do names, types, owners, locations, and statuses match reality? |
| Uniqueness | Are there duplicate records or ambiguous identifiers? |
| Currency | Is information validated periodically or after changes? |
| Accountability | Does every critical asset have an owner and operational contact? |
| Traceability | Are sources and evidence available to verify attributes? |
| Linkage | Are assets linked to processes, risks, controls, and vendors? |

### Tracking metrics

Organizations can track the percentage of critical assets with assigned owners, percentage of records verified on time, count of assets with unknown status, count of unowned applications, percentage of classified assets, unassessed vendor dependencies, and retired assets retaining active access. Every metric requires a definition, denominator, data source, cadence, and accountable owner.

Do not optimize record counts at the expense of data quality. A catalog with thousands of rows lacking owners, classification, or dependencies offers little support for risk decisions.

## 15. Roles and responsibilities in asset analysis

Asset analysis requires coordination between those who understand business value and those who manage storage, processing, and protection.

| Role | Responsibilities |
|---|---|
| Business / Process owner | Defines objectives, operations, impact, and asset criticality to the business |
| Information owner / Data owner | Defines purpose, value, classification, usage rights, and information handling rules |
| System owner | Manages system scope, configuration, operations, and dependencies |
| Custodian / IT Operations | Maintains technical records, locations, configurations, backups, recovery, and operations |
| Asset manager / CMDB owner | Governs catalog rules, identifiers, data quality, and record lifecycle |
| Information security / Risk | Facilitates methodology, analyzes threats, weaknesses, controls, and risk scenarios |
| Procurement / Vendor manager | Supplies contract, vendor, service, and dependency information |
| Legal / Privacy / Compliance | Advises on obligations, privacy, retention, and sector requirements |
| Internal audit / Assurance | Independently evaluates completeness and reliability of catalogs, controls, and evidence |

One person may cover multiple roles, but final accountability must be explicit. IT should not unilaterally decide business value or risk acceptance on behalf of owners; owners equally need technical and legal input when defining protection requirements.

## 16. Common mistakes

**Treating only hardware and software as assets.** Data, processes, identities, people, records, knowledge, and vendors also generate value or risk. View assets through objectives and operations.

**Valuing assets solely by purchase or replacement price.** Cost is one factor, yet customer, operational, compliance, confidentiality, and reputational consequences can be vastly larger.

**Leaving owners unassigned.** Ownerless entries leave classification, access approval, and risk treatment without accountability. Assign clear roles and scopes.

**Conflating logical assets with storage locations.** One dataset may have multiple copies and locations. Distinguish information assets from systems, repositories, and copies while keeping them linked.

**Overlooking informal assets.** Personal spreadsheets, email, shared drives, and shadow SaaS apps often hold sensitive information. Combine interviews, discovery, and procurement checks.

**Omitting dependencies.** An application may rely on IAM, DNS, a vendor, or a single specialist. Analyzing assets in isolation misses cascading impact.

**Applying one protection level to all assets.** Controls should match value, sensitivity, purpose, obligations, and risk. Maintain consistent classification criteria.

**Trusting discovery tools blindly.** Tools miss non-technical assets, cloud services, or offline devices. Verify outputs with owners and complementary sources.

**Failing to update when assets change.** Assets get migrated, shared, reassigned, or retired. Tie inventory updates to procurement, change, and offboarding processes.

**Treating the inventory as the end of risk identification.** An inventory only describes assets. Continue analyzing threats, weaknesses, events, consequences, and controls to build risk scenarios.

## 17. Self-check questions

1. How do primary assets and supporting assets differ? Give examples in a payment service.
2. Why must data, processes, people, and vendors also be treated as assets?
3. Which attributes should an asset inventory include to support risk governance?
4. Distinguish between information owner, system owner, and custodian.
5. Why are purchase price and replacement cost insufficient to determine asset criticality?
6. Describe how to map dependencies for an online retail application.
7. Convert the situation "a vendor account retains access after contract termination" into an asset-linked risk scenario.
8. Which events should trigger updates to the asset inventory?
9. How do you verify an asset discovered by technical tools that is missing from the official catalog?

## Conclusion

Asset analysis enables an organization to understand what creates value, how heavily it needs protection, who is accountable, and which dependencies can propagate risk. A practical inventory captures information, processes, applications, infrastructure, identities, people, facilities, and vendors, recording purpose, owner, classification, location, status, and relationships. When value is assessed by business impact and protection requirements, the organization can translate asset details into evidence-based risk scenarios, prioritize controls, and keep records current across the entire lifecycle.
