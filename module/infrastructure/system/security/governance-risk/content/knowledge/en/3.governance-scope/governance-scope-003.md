# In-Scope Systems and Data

## What Is Governance Scope?

In the `SECURITY_GOVERNANCE_RISK` module, governance scope defines what an organization must bring into its information security risk governance mechanism: which units and activities, which systems, which data types, which people and vendors, and the associated connections and dependencies. Scope helps the organization know which assets must be identified, who is accountable, which risks must be assessed, which controls must be applied, and what evidence must be maintained.

A well-defined scope must reflect how a service actually operates. Boundaries are not merely a list of servers or network addresses. A service may run on a cloud platform, use an identity provider, connect via APIs to partners, process data through endpoints, and store copies in a backup system. Recording only the application servers leaves out most of the data path and potential risk origination points.

Scope can be defined at multiple levels. An organization may define scope for an enterprise-wide information security governance program, a business unit, a critical service, a system, or a specific risk assessment. Each scope must clearly state its purpose and boundaries. A system outside the scope of a given assessment does not mean that system is unimportant or needs no governance; it may belong to another scope or be addressed through dependencies and interfaces with the system under assessment.

## 1. Identifying In-Scope Objects

When defining scope, consider every component that contributes to delivering the service, processes information, or has the potential to affect service security. Common object categories include:

| Category | Components to Consider | Examples |
|---|---|---|
| Services and business processes | Value-creating activities, processing workflows, and decision points | Customer registration, order processing, payments, user support |
| Applications and software | Internal apps, commercial software, SaaS services, APIs, and integration components | CRM, customer portal, HR management system, email delivery service |
| Infrastructure and platforms | Servers, VMs, containers, cloud platforms, networks, storage devices, and endpoints | Kubernetes clusters, cloud accounts, support workstations, network devices |
| Data and information | Business data, personal data, records, configurations, logs, copies, and keys | Customer records, transactions, access logs, backups, encryption keys |
| Identities and access rights | User accounts, privileged accounts, service accounts, authentication mechanisms, and secret stores | IdP, admin accounts, service accounts, API tokens, secret store |
| People and organization | Owners, operators, users, contractors, and authorized parties | Customer care staff, administrators, outsourced support teams |
| Vendors and third parties | Entities providing, processing, storing, transmitting, or supporting systems and data | Cloud providers, data centers, payment gateways, data processors |
| Locations and environments | Physical facilities, offices, data centers, development and operating environments | Support offices, data centers, production, staging, and test environments |

Not every component needs to be managed at the same level of detail. The level of detail should be commensurate with service criticality, data sensitivity, access privileges, potential impact, and organizational obligations. Nevertheless, components capable of significantly affecting in-scope assets must be identified, even when operated by a third party.

## 2. Starting from the Service and Objectives to Protect

A practical way to define scope is to start from the service or business objective the organization wants to protect, and then trace the components required to deliver that service. This approach avoids inventorying only the equipment directly managed by one technical team.

For each service, answer:

- Who does the service serve, and what business objective does it support?
- Which processes create, receive, use, or alter information?
- Which applications, platforms, networks, devices, and identities does the service require to operate?
- What data is processed, and which systems or organizations does it pass through?
- Who owns the service, data, and technical components?
- Which vendors or third parties can access, store, process, or disrupt the service?
- If a component stops functioning or is compromised, how are the service and related objectives affected?

Business objectives help determine criticality. For instance, two applications both storing names and email addresses may carry different criticality if one serves low-urgency internal operations while the other is the primary customer transaction channel. Scope and assessment depth must reflect that context.

## 3. Mapping Data Flows

A data inventory only shows where data resides at a point in time. A data flow map shows how data is created, moved, transformed, used, shared, retained, and deleted. This is a crucial basis for identifying data aggregation points, transmission paths, data recipients, and copies that might otherwise be missed.

For each important data type, examine its lifecycle:

1. **Collection or creation:** is data entered by users, devices, partners, or another system?
2. **Transmission:** which networks, APIs, queues, file transfer channels, or vendor connections does the data traverse?
3. **Processing and usage:** which applications, personnel, automated services, or analytics models read or modify the data?
4. **Storage:** which databases, object stores, attachments, caches, or devices hold the data?
5. **Sharing:** which internal units, partners, competent authorities, or vendors receive the data?
6. **Backup and long-term archiving:** where are copies created, who has access, and what is the retention period?
7. **Offline storage or data export:** are there downloaded reports, extracts, temporary files, or copies on user devices?
8. **Deletion or destruction:** how is data purged from primary systems, copies, test environments, and vendors?

Do not track primary business data alone. Metadata, logs, monitoring records, diagnostic data, configurations, encryption keys, authentication credentials, and backup data can also expose sensitive information or enable system access. For example, logs may contain email addresses, identifiers, session details, or parts of request payloads; backups may retain data already deleted from primary systems.

At a minimum, a data flow map should record source, destination, data type, purpose, transmission method, storage point, processor, protection measures, and owner. For critical flows, also record frequency, relative volume, storage region, retention period, and error-handling or retry behavior. The map should be updated when integrations, vendors, data types, or architecture change.

## 4. Identifying Commonly Overlooked Environments and Copies

A scope describing only the production environment is rarely complete. Development, testing, staging, training, analytics, and operational support environments may hold copies of real data, credentials, or access paths to primary systems.

Locations to inspect include:

- Development and testing environments, including developer laptops, CI/CD servers, source code repositories, artifact registries, and issue tracking systems.
- Database copies, snapshots, backups, long-term archives, and exports used for reporting.
- Downloaded files, spreadsheets, emails, collaboration tools, caches, and shared folders.
- Application logs, access logs, telemetry data, session recordings, and monitoring systems.
- Service accounts, API keys, tokens, certificates, encryption keys, and secret management vaults.
- Endpoints, mobile devices, remote support devices, and VPN or privileged access connections.
- Accounts and resources across multiple regions, cloud accounts, tenants, or vendors.

For example, a development team might use a copy of customer data in a test environment to reproduce a bug. If this copy is not identified, the data may lack masking, carry broader access rights, or be retained longer than in production. When defining scope, record the usage purpose, data type, access rights, protection measures, and deletion timeline of copies.

## 5. Defining Boundaries and Interfaces with External Systems

Not every dependent system sits under the organization's direct governance authority. However, external systems can receive data, provide identities, authenticate transactions, deliver notifications, store copies, or allow remote personnel access. Thus, scope must explicitly state management boundaries and interfaces with stakeholders.

For each dependency or interface, define:

- Name of the service, system, or third party and the function it provides.
- Data or commands sent and received; sensitivity level and processing purpose.
- Connection, authentication, authorization, encryption, and activity logging methods.
- Vendor relationship owner and technical accountable person.
- Service commitments, incident notification requirements, recovery support, and relevant contractual obligations.
- Responsibilities of the organization versus responsibilities of the vendor.
- Contingency plan or operating procedure when the dependency is unavailable.

The shared responsibility model is particularly important for cloud services. The provider may be responsible for part of the physical infrastructure or platform layer, while the customer remains responsible for account configuration, identity, access rights, data, encryption, or network configuration depending on the service model. One should not infer that outsourcing a service means transferring all information security accountability to the vendor.

Boundaries should clearly show which components are owned by the organization, which are operated by the organization, which are operated by third parties, and which interfaces require control. A component outside direct control can still be a critical dependency and must be included in vendor risk assessments.

## 6. Classifying Data to Determine Protection Levels

Data classification helps decide which data needs what level of protection and which components must be in scope. The organization needs criteria aligned with legal obligations, contracts, business impact, and sensitivity. Label names may vary across organizations, but classification must be consistent and understood by users.

An illustrative model may include:

| Classification Level | Characteristics | Illustrative Examples | Protection Measures Typically Considered |
|---|---|---|---|
| Public | Authorized for broad release; disclosure causes no significant impact | Approved public website content | Ensure integrity, publication approval, and change control |
| Internal | Used within the organization; not intended for the public | Internal procedures, routine operational documents | Role-based access control, targeted sharing |
| Confidential | Disclosure or alteration could cause significant harm | Contracts, customer data, unpublished business reports | Restricted access, appropriate encryption, logging, and sharing controls |
| Highly Sensitive | Could cause severe impact if disclosed, altered, or lost | Credentials, secret keys, sensitive personal data, or protected payment data | Least privilege, strong protection, enhanced monitoring, lifecycle and privileged access management |

This is only an example of how an organization may design labels. Use the organization's approved classification policy and align with applicable regulations. Do not apply a single blanket label to an entire system if it processes different data types. One application may hold public data, internal data, customer data, and credentials with different protection requirements.

Classification must also apply to copies, exports, logs, test data, and vendor-processed data. When data is aggregated, anonymized, or transformed, establish a basis for determining the new sensitivity level; do not assume removing a single identifier field eliminates re-identification risk.

## 7. Building an Asset Inventory Usable for Governance

An asset inventory is a structured record of in-scope objects. It should help users answer what the asset is, what purpose it serves, who is accountable, what data it holds or processes, what it depends on, and how it must be protected.

Useful information fields include:

| Field | Meaning |
|---|---|
| Asset ID and name | Unique identification and asset lookup |
| Asset type | Service, application, data, infrastructure, identity, vendor, or process |
| Purpose and related processes | Which activity or objective the asset supports |
| Business owner | Person accountable for the asset's value and risk |
| Technical or operational owner | Person responsible for maintaining the technical component |
| Data and classification | Data types processed and sensitivity level |
| Location and environment | Where stored or operated, including cloud region and deployment environment |
| Dependencies and interfaces | Related systems, services, vendors, or connections |
| Criticality level | Impact if confidentiality, integrity, or availability is lost |
| Protection and recovery requirements | Controls, recovery time, and continuity requirements |
| Lifecycle status | Proposed, in development, operational, suspended, or decommissioned |
| Last verification date | When details were confirmed and by whom |

All fields do not need to reside in a single tool. The organization can link its CMDB, cloud inventory, identity management system, data catalog, and vendor records. What must be ensured are clear IDs or relationships to trace relevant information, avoiding fragmented and conflicting lists.

The inventory needs data sources and people responsible for updates. Automated discovery from technical platforms can be combined with confirmation from business owners. Automated data helps detect new resources or configuration changes, but it cannot independently determine business value, processing purpose, or disruption impact.

## 8. Assessing Criticality and Prioritizing Scope

Not every asset requires the same depth of assessment. To prioritize, the organization should evaluate the impact if an asset is exposed, modified, inaccessible, or misused. Assessment can follow three fundamental attributes:

- **Confidentiality:** consequences when information is disclosed to unauthorized people or systems.
- **Integrity:** consequences when data or functionality is altered, destroyed, or processed inaccurately.
- **Availability:** consequences when data or service is inaccessible when needed.

Assessment must be grounded in context. For example, internal work-schedule data may have low confidentiality sensitivity, yet the scheduling service may have high availability requirements during continuous operations. Conversely, a secret key vault may require very few users to access it yet demand extremely high confidentiality and integrity.

Beyond these three attributes, consider legal and contractual obligations, customer impact, human safety, reputation, finances, recoverability, dependency levels, and replaceability. Prioritization should be documented alongside assumptions and criteria so teams understand why an asset needs stronger controls or more frequent reviews.

Scope should be broad enough to cover components capable of significantly affecting objectives, while inventory and testing depth can be risk-based. A critical service may require a detailed dependency map and frequent verification; a lower-impact supporting system may use a leaner record, provided key connections remain documented.

## 9. Deciding Inclusions or Exclusions from Scope

A clear scope must state both what is included and significant exclusions. Exclusions require rationale, an approver, impact analysis, and how interfaces with current scope are managed. Do not exclude a system merely because it is vendor-operated, belongs to another unit, or is difficult to gather information on.

A component may be considered for exclusion from direct scope when evidence shows it does not process in-scope data, does not provide a critical function, has no connection or access path capable of affecting scope, and is not bound by applicable obligations. Even when justified, the organization should still record relationships or dependencies if they could change in the future.

Before excluding, check:

1. Does the component store, transmit, process, or access in-scope data?
2. Can the component manage, authenticate, route, back up, or restore in-scope systems?
3. Does the component have network connections, shared accounts, administrative privileges, or support access paths?
4. Can the component disrupt or alter the integrity of an in-scope service?
5. Do contracts, regulations, or customer commitments require bringing the component into scope?
6. Is there sufficiently reliable evidence to support the exclusion decision?

If a component is excluded from detailed assessment, it may still need to be recorded as an external dependency with risks assessed at the interface. For instance, a SaaS-operated identity system may lie outside the enterprise's infrastructure administration, yet SaaS admin accounts and identity federation mechanisms still dictate who can access customer data.

## 10. Example: Defining Scope for a Customer Management Service

Suppose an enterprise offers an online portal for customers to register, update details, and track support requests. The service runs on a cloud platform, uses an identity provider, sends emails through an external service, and syncs selected data to an analytics system.

An initial scope may include:

- The customer portal service and registration, profile update, and support request workflows.
- Web applications, APIs, databases, processing queues, file stores, and related cloud components.
- Cloud accounts, networks, security configurations, deployment systems, and monitoring tools with authority to manage or influence the service.
- Identity data, contact details, support request content, attachments, logs, and backups.
- Support staff, administrators, development teams, operations teams, and contractors with access.
- Identity, email, storage, and analytics providers and related API connections.
- Staging or test environments if they contain copies of real data, credentials, or connection paths that can impact production.

Independent finance or HR systems may sit outside the direct scope of this assessment if they do not process customer portal data and have no connections or permissions capable of affecting the service. However, if the finance system receives transaction data from the portal, that data transfer interface still needs to be described and assessed. If a cloud admin account is shared with another platform, that account and its admin privileges may become an in-scope dependency.

A simplified data flow can be illustrated as follows:

```mermaid
flowchart LR
    U[Customer] -->|Registration info| W[Customer Portal]
    W -->|Authentication| I[Identity Provider]
    W -->|Profiles and requests| D[(Database)]
    W -->|Notifications| M[Email Service]
    D -->|Selected data| A[Analytics Platform]
    D -->|Backups| B[(Backup Store)]
    S[Support Staff] -->|Role-based access| W
    O[Operations Team] -->|Admin and monitoring| W
```

This diagram does not depict every technical detail, yet it highlights data recipients and dependencies requiring verification. In actual implementation, add protocols, authentication mechanisms, storage regions, data classifications, access rights, owners, and protection measures for each flow.

## 11. Scope Description Template

A scope description should be concise enough for teams to share a common understanding of the boundary while linking to detailed inventories and maps. The following structure may be used:

| Description Element | Content to Record |
|---|---|
| Purpose | Why scope is being defined and which decisions will use the result |
| Service or objective | Protected service, process, or business objective |
| Units and locations | Participating units, operating locations, and relevant geographic regions |
| Systems and platforms | Applications, infrastructure, networks, environments, and management tools |
| Data | Data types, classification levels, lifecycle, and processing/storage locations |
| People and roles | Owners, operators, users, contractors, and authorized parties |
| Third parties | Vendors, outsourced services, data processors, and dependencies |
| Interfaces and flows | Connections, data exchanges, access rights, and accountability handoff points |
| Inclusions | Components directly governed or assessed |
| Exclusions and rationale | Components outside direct scope, basis, and associated risks |
| Responsibilities | Scope approver, asset owners, and record maintainer |
| Review triggers | Events or cycle requiring scope updates |

Example scope statement: "The assessment scope encompasses the customer portal service, applications and cloud components supporting the service, processed customer data, environments with access to or copies of real data, operational personnel, and vendors processing data or providing critical dependencies. Systems without connections, data, or permissions capable of affecting the service are excluded from direct scope; related interfaces remain documented and assessed."

This is a wording template, not a statement to copy verbatim for every organization. Final scope must be confirmed with business owners, system owners, information security, and accountable stakeholders.

## 12. Maintaining Scope as Systems Change

Scope is not a write-once document. Systems and data flows change as the organization deploys new features, migrates platforms, expands cloud regions, switches vendors, alters integrations, acquires businesses, or adjusts business workflows.

Events that should trigger a scope review include:

- Bringing new applications, services, cloud accounts, APIs, or environments into use.
- Changing collected data types, processing purposes, recipients, or retention periods.
- Integrating or decommissioning integrations with internal systems or vendors.
- Changing administrative privileges, identity models, remote access paths, or deployment mechanisms.
- Migrating data, expanding geographic regions, or changing storage locations or backup mechanisms.
- Changing vendors, sub-contractors, contractual clauses, or shared responsibility models.
- Incidents, audit findings, or assessment results revealing previously unidentified assets or data flows.
- Changes in legal obligations, customer requirements, or business objectives.

The change management process should require proposers to identify impacts on assets, data, dependencies, responsibilities, and risks. Once a change is approved, asset inventories, data maps, vendor records, and related risk assessments must be updated. Emergency changes also need to be recorded and reviewed post-deployment.

Periodically, the scope owner should confirm that the inventory still reflects running systems. Confirmation should rely on evidence such as resource discovery data, account lists, integration diagrams, change records, contracts, and discussions with service owners. Even if no changes occurred, the confirmation should record the date and confirming person.

## 13. Common Pitfalls When Defining Scope

| Pitfall | Consequence | How to Check or Remediate |
|---|---|---|
| Listing only servers and devices | Misses SaaS services, data, identities, processes, and third parties | Start from services and data flows; trace dependencies |
| Examining production environment only | Misses data copies, secrets, and access rights in other environments | Inventory dev, test, staging, CI/CD, backups, and endpoints |
| Recording data only in primary databases | Misses logs, exports, caches, backups, and partner-received data | Track the entire data lifecycle and all copies |
| Excluding vendors because infrastructure is not owned | Ignores risks at interfaces, access rights, and data processing | Document dependencies, shared responsibilities, and monitoring evidence |
| Using one classification label for an entire system | Misjudges protection levels of different datasets | Classify by data type and usage purpose |
| Failing to record exclusion rationale | Unable to explain boundaries or assess residual risk | Document basis, approver, interfaces, and review conditions |
| Inventory lacks owner or verification date | Information rapidly becomes outdated with no one accountable for updates | Assign owners and confirmation cycles |
| Failing to link scope with change management | New systems or new flows are not brought under governance | Embed scope checks into change and procurement workflows |

A warning sign is when different teams give conflicting answers when asked which systems process customer data, who holds admin rights, or which vendors receive data. This discrepancy indicates the organization lacks a unified scope description or that records do not reflect reality.

## 14. Practical Workflow for Defining Scope

This sequence can be applied for a service or risk assessment:

1. **Define objective:** state the service, governance decision, and reason scope definition is needed.
2. **Identify owners:** designate business, technical, and scope coordination owners.
3. **Trace processes:** record activities, users, inputs, outputs, and decision points.
4. **Inventory components:** identify applications, infrastructure, data, identities, devices, environments, and vendors.
5. **Map flows and dependencies:** record sources, destinations, interfaces, access rights, processing locations, and data copies.
6. **Classify and prioritize:** assess sensitivity, criticality, impact, and relevant obligations.
7. **Determine inclusions and exclusions:** record direct boundaries, external dependencies, bases, and approvals.
8. **Verify with stakeholders:** cross-check with business, operations, information security, legal, and vendors where needed.
9. **Approve and retain records:** publish the scope description, inventory, diagrams, assumptions, and uncertainties.
10. **Maintain:** link scope updates to change management and periodic reviews.

```mermaid
flowchart TD
    A[Define service and objectives] --> B[Identify processes and participating parties]
    B --> C[Inventory systems, data, and environments]
    C --> D[Map data flows and dependencies]
    D --> E[Classify and assess criticality]
    E --> F{Can component affect objectives?}
    F -->|Yes| G[Include in direct scope]
    F -->|No or indirect| H[Record exclusion and dependencies if any]
    G --> I[Verify boundaries and responsibilities]
    H --> I
    I --> J[Approve, retain evidence, and maintain]
    J --> K[System or data changed?]
    K -->|Yes| C
    K -->|Not yet| J
```

## Scope Self-Check

Before using scope to assess risk or define controls, check the following questions:

- Are the protected business objective and service clearly described?
- Does the inventory include applications, infrastructure, data, identities, people, processes, and vendors?
- Have development, testing, backup, logging, and endpoint environments been considered?
- Do data flows indicate sources, destinations, recipients, storage locations, and deletion methods?
- Do external dependencies and interfaces have clear owners and responsibilities?
- Is data classified by sensitivity and impact?
- Does every exclusion have rationale, evidence, an approver, and interface risk management?
- Does the inventory have owners, data sources, and verification dates?
- Does the change process require examining scope impact?

If a question lacks an answer, document the gap, responsible verifier, and deadline. Unknown information should not be treated as proof that a component does not exist or falls outside scope.

## Conclusion

Governance scope defines the boundary an organization uses to identify assets, assess risks, assign accountability, and verify protection measures. For scope to reflect reality, start from services and business objectives, trace systems and data flows across the entire lifecycle, examine supporting environments and third parties, classify data, document interfaces, and clearly explain exclusions.

An owned and updated asset inventory, combined with data flow maps and dependency records, forms the foundation for evidence-based governance decisions. When systems, data, or vendors change, scope must also be reviewed to ensure new risks are identified and assigned to the right owners.
