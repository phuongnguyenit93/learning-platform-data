# Asset inventory

## Asset inventory in information security risk governance

An **asset inventory** is a structured collection of records enabling an organization to identify assets requiring management and protection, understand their usage purpose, value, owner, location, processed data, and dependencies. The inventory is one of the primary inputs for defining governance scope, assessing risks, assigning accountability, selecting controls, and producing evidence for decisions as well as audits.

In the `SECURITY_GOVERNANCE_RISK` module, risk governance starts with understanding what the organization is protecting. If an organization does not know where customer data resides, which applications support critical services, which accounts hold administrative privileges, or which vendors process information, risk assessments lack a sound basis. A useful asset inventory answers: what the asset is, which objective it serves, who is accountable, how critical it is, what components it connects to, and how it must be protected.

An asset inventory is not merely an equipment list. Assets can be information, data, services, applications, hardware, software, accounts, secret keys, processes, people, facilities, or services provided by third parties. The level of detail depends on governance goals and risk levels; what matters is not omitting components capable of significantly affecting the confidentiality, integrity, or availability of information and services.

## 1. Why is an asset inventory needed?

An organization may own hundreds of applications, multiple cloud environments, thousands of accounts, and many vendors. These components change continuously with new projects, integrations, platform migrations, personnel changes, or contract terminations. If information lives only in individual teams' memories, the organization struggles to scope risks and cannot ensure decisions rest on complete data.

An asset inventory supports the following objectives:

- **Scoping:** knowing which systems, data, units, and third parties fall under the governance program or a specific assessment.
- **Assigning accountability:** identifying appropriate asset owners, custodians, technical owners, and operators.
- **Risk assessment:** understanding value, sensitivity, and impact if an asset is exposed, altered, or inaccessible.
- **Control selection:** applying protection requirements by asset type, data, environment, and criticality.
- **Change management:** detecting new assets, configuration changes, transfers, data migrations, or decommissioning.
- **Incident response:** rapidly identifying affected assets, data, accountable contacts, and related systems during an incident.
- **Vendor management:** identifying external services, shared data, access rights, and critical dependencies.
- **Evidence and audit:** proving the organization has mechanisms to identify, manage, and review assets.

For example, when a compromised cloud account is detected, the response team needs to know which resources that account manages, what data could be accessed, which services depend on it, and who holds authority to decide isolation. A well-maintained inventory shortens investigation time and reduces the risk of overlooking related assets.

## 2. What is an asset and which groups need inventorying?

An asset in information security governance is anything of value to the organization or capable of affecting its operations, information, and objectives. A practical classification includes:

| Asset group | Common components | Examples |
|---|---|---|
| Information and data | Business data, personal data, records, documents, entries, logs, metadata, and copies | Customer records, transactions, contracts, access logs |
| Business services and processes | Value-creating services, processing workflows, and supporting activities | Payments, customer care, order management |
| Applications and software | Internal apps, SaaS, APIs, commercial software, source code, and dependencies | CRM, customer portal, ERP system, software libraries |
| Infrastructure and hardware | Servers, workstations, mobile devices, network equipment, storage devices, and specialized gear | Linux servers, laptops, routers, IoT devices |
| Platforms and environments | Cloud accounts, tenants, clusters, virtual machines, containers, dev and prod environments | Cloud subscriptions, Kubernetes clusters, production environment |
| Identities and access rights | User accounts, privileged accounts, service accounts, permission groups, tokens, and certificates | Admin accounts, service accounts, API tokens |
| Secrets and cryptographic assets | Encryption keys, private keys, certificates, seeds, credentials, and key management configs | TLS keys, data encryption keys, secrets in vaults |
| Personnel and knowledge | Roles, skills, specialized expertise, and capabilities reliant on individuals | Sole administrator knowing legacy system, operations specialist |
| Vendors and external services | Entities storing, processing, transmitting, supporting, or operating systems | Cloud providers, payment gateways, email services |
| Facilities | Offices, data centers, server rooms, power sources, cooling gear, and physical access controls | Data centers, server closets, tape storage vaults |

Not every organization needs to store every group in the same tool. However, assets affecting in-scope data or services must be clearly identified and linked. For instance, if a vendor manages a critical component, the asset record should document the vendor and related service, even if the organization does not directly own the hardware.

### Primary assets and supporting assets

**Primary assets** and **supporting assets** can be distinguished to understand the relationship between business value and technical components.

- Primary assets are typically the information, data, or business processes the organization needs to protect.
- Supporting assets are the systems, applications, infrastructure, people, sites, or services needed to store, process, transmit, or protect primary assets.

For example, transaction data is a primary asset; the payment application, database, cloud account, identity system, network links, and data center provider are supporting assets. This distinction helps assess impact downward from data and business activities to technical components, while identifying dependencies that could create cascading risk.

## 3. Distinguishing asset inventory from CMDB and data inventory

Asset management systems may share data yet serve different purposes. Do not assume a single tool already covers every asset type.

| Record or system | Focus | Example fields |
|---|---|---|
| **Asset inventory** | Identifying valuable assets, owners, classification, criticality, and protection requirements | Asset ID, asset type, owner, data classification, criticality, status |
| **CMDB (Configuration Management Database)** | Configurations and relationships among configuration items supporting IT service management | CI ID, version, configuration, environment, dependencies, change status |
| **Data inventory / data catalog** | Datasets, sources, processing purposes, flows, locations, data subjects, and retention periods | Dataset, data owner, classification, processing purpose, location, retention |
| **Software inventory / SBOM** | Software, versions, and dependencies | Package, version, vendor, license, dependency, vulnerability |
| **Identity inventory** | Identities, accounts, privileges, and access lifecycle | Account ID, identity owner, privilege, status, last review |
| **Vendor inventory** | Vendors, services, contracts, and criticality tiers | Vendor ID, service, data access, contract owner, risk tier |

The asset inventory can link to the CMDB, data catalog, IAM systems, cloud platforms, and vendor records via identifiers or reference relationships. This avoids duplicating the same data in multiple places and reduces conflicts. However, the organization must define the authoritative data source for each field. A CMDB may be a strong source for server configurations, whereas business owners are the right source to confirm service value and impact.

## 4. Identification and asset record structure

Every asset needs a stable identifier so it can link to risks, controls, incidents, changes, and evidence. Display names may change; identifiers must be governed by consistent rules and not arbitrarily reused.

An asset record may include the following fields:

| Field | Purpose |
|---|---|
| Asset ID | Unique code used to reference the asset |
| Asset name | Understandable and searchable name |
| Asset type | Data, application, infrastructure, identity, service, or other group |
| Description and purpose | What the asset does, which processes or services it supports |
| Asset owner | Person accountable for asset value, purpose, and risks |
| Technical owner / custodian | Person or team technically managing and maintaining the asset |
| Consuming unit | Business unit or team relying on the asset |
| Data classification | Sensitivity level and types of information processed |
| Criticality level | Impact on confidentiality, integrity, availability, and operations |
| Location and environment | Site, cloud region, tenant, production, test, or storage location |
| Dependencies | Related systems, data, services, vendors, and assets |
| Connections and interfaces | APIs, network paths, data flows, or access methods |
| Protection requirements | Needed controls, backup, recovery, monitoring, and access rights |
| Lifecycle status | Proposed, developing, operating, suspended, retired, or archived |
| Data source | System or individual providing the information |
| Verification date | Most recent timestamp information was confirmed |
| Updater | Person responsible for updating or confirming the record |

Not every asset requires every field. A device record may need serial number, hostname, network address, and location; a dataset needs source, processing purpose, owner, classification, location, and retention period; a vendor needs services, contracts, accessible data, and management contacts. Organizations should define a common minimum field set plus supplemental fields per asset type.

### Identifier naming rules

Asset codes should be unique, stable, and free of unnecessary sensitive information. UUIDs or internal codes following published rules may be used. Avoid encoding too many attributes into the ID because type, unit, or location can change over time.

If an asset is replaced or migrated, determine whether it is the same updated asset or a new asset with a successor relationship. This prevents history of risks, incidents, and changes from breaking. IDs from source systems should be stored as external IDs for reconciliation.

## 5. Asset owner and related roles

The **asset owner** is the person accountable for the purpose, value, requirements, and risks of the asset within an assigned scope. The asset owner typically understands which objectives the asset supports, who needs to use it, the impact if disrupted or exposed, and the protection level needed.

The asset owner does not necessarily legally own equipment or directly operate systems. Roles must be distinguished:

| Role | Primary responsibility | Example |
|---|---|---|
| **Asset owner** | Accountable for value, purpose, classification, criticality, and asset governance requirements | Business manager owning customer data |
| **Data owner** | Accountable for definition, quality, classification, usage rights, and data management requirements | Transaction data owner |
| **System/service owner** | Accountable for service or system, functional requirements, operations, and service levels | CRM application owner |
| **Technical owner** | Accountable for architecture, configuration, and technical decisions within scope | Platform architect or application manager |
| **Custodian** | Executes preservation, storage, backup, operations, and protection per owner requirements | Infrastructure team managing servers and backups |
| **Control owner** | Accountable for design and effectiveness of a specific control | IAM manager owning the access review control |
| **Risk owner** | Accountable for monitoring risk and deciding treatment/acceptance within authority | Unit leader accountable for service risk |
| **User** | Uses the asset per granted permissions and purpose | Customer care staff |

One person may hold multiple roles in a small organization, but responsibilities must be separated conceptually. The asset owner may define protection requirements and criticality, while the custodian implements backups or configurations. The control owner is accountable for specific controls, while the risk owner decides how to treat residual risk. Do not automatically treat a technical administrator as having authority to accept all risks for an asset.

### Responsibilities of the asset owner

The asset owner typically has responsibility to:

- Confirm asset existence, usage purpose, and dependent units.
- Ensure records contain required information and are reviewed.
- Determine or coordinate determining classification and criticality.
- Propose confidentiality, integrity, availability, and recovery requirements.
- Identify authorized users and legitimate usage purposes.
- Coordinate risk assessments, control selection, and exception handling.
- Notify of changes, transfers, or decommissioning of the asset.
- Provide information and evidence during incidents, audits, or reviews.

## 6. Classification and criticality assessment

The asset inventory must indicate how important an asset is so the organization allocates commensurate protection. Three foundational security attributes can be examined:

- **Confidentiality:** consequences if the asset or information is disclosed to unauthorized parties.
- **Integrity:** consequences if data or functionality is modified, destroyed, or processed incorrectly.
- **Availability:** consequences if the asset cannot be accessed when operations require it.

Organizations may use qualitative scales such as low, medium, high, very high, or quantitative scoring scales. Criteria must be defined for each tier, such as impact on customers, revenue, human safety, legal obligations, reputation, downtime, and recoverability. Levels must not be chosen solely by intuition without recording rationale.

Example:

| Asset | Confidentiality | Integrity | Availability | Illustrative rationale |
|---|---|---|---|---|
| Public informational site | Low | Medium | Medium | Public content, yet unauthorized alteration could mislead; disruption has limited impact |
| Customer records | High | High | High | Data disclosure or tampering can affect privacy and customer service operations |
| Payment system | High | Very high | Very high | Erroneous transactions or disruption carry significant financial and operational impact |
| Encryption key vault | Very high | Very high | High or very high depending on service | Key exposure or alteration can impact multiple systems; losing key access can disrupt services |

Overall criticality may be determined by the highest-impact attribute or an approved organizational evaluation method. There is no single formula fitting every asset. The aggregation rule and rationale must be documented so results can be explained and reviewed.

### Data classification

For data assets, sensitivity must be determined per organizational classification policy and legal/contractual obligations. An illustrative model includes public, internal, confidential, and highly sensitive. Each level needs matching handling, storage, sharing, transmission, backup, and deletion rules.

An application may process multiple types of data; do not apply a single blanket label and ignore more sensitive datasets. Primary data, copies, logs, exports, and related test data must be documented.

## 7. Dependencies and asset mapping

The value and risk of an asset depend on other components. The asset inventory must describe relationships so the organization understands cascading impacts and defines control scope.

Common relationships include:

- Applications using databases or authentication services.
- Business services depending on networks, DNS, API gateways, or cloud providers.
- Datasets backed up to storage vaults or transferred to analytics providers.
- Service accounts holding privileges across multiple systems.
- An operations team or individual holding unique knowledge to maintain legacy systems.
- A vendor supporting multiple critical services.

For instance, a customer portal may depend on an identity provider, hosting platform, email service, payment API, database, and monitoring system. Recording only the customer portal application risks underestimating risks from the identity service or email provider.

```mermaid
flowchart TD
    U[Customers] --> W[Customer Portal]
    W --> I[Identity Provider]
    W --> D[(Customer Database)]
    W --> P[Payment API]
    W --> M[Email Service]
    D --> B[(Backup Vault)]
    W --> L[Logging and Monitoring Platform]
    O[Operations Team] --> W
    O --> D
```

This diagram is a simplified example of dependencies, not a complete architecture map. In actual records, document dependency direction, types of data or commands exchanged, protocols, storage regions, owners, accountable parties, and contingency plans when a dependency is unavailable.

### Why are dependencies important?

Relationships help:

- Identify cascading impacts when an asset fails.
- Prioritize protection for shared or high-privilege components.
- Detect risk concentration points and critical vendors.
- Establish recovery sequencing and service continuity requirements.
- Assess blast radius when data is exposed or accounts are compromised.
- Avoid mistakenly excluding a system capable of impacting in-scope assets.

## 8. Asset discovery and data collection

Do not build an inventory merely by sending spreadsheets for units to self-fill. That approach misses obscure assets, creates duplicates, and quickly goes stale. Organizations should combine multiple data sources and owner confirmation.

Discovery sources may include:

| Source | Information collectable | Limitations to note |
|---|---|---|
| CMDB and IT asset management | Servers, devices, apps, configurations, and service relationships | May miss ephemeral cloud, SaaS, or team-managed assets |
| Cloud inventory and management APIs | Subscriptions, accounts, resources, storage, networks, and services | Must cover all tenants, regions, and accounts; API read permissions may be limited |
| Endpoint management/EDR | Endpoints, hostnames, versions, and protection status | Does not necessarily identify data or business value |
| IAM and directory | Identities, accounts, permission groups, privileged accounts | May miss local accounts, service accounts, or external identities |
| Network discovery and DNS | Devices, addresses, hostnames, connections, and listening services | Does not fully determine owner, purpose, or offline assets |
| Procurement and contracts | Software, hardware, outsourced services, and vendors | Contracts may not reflect current configurations or usage |
| Data catalog and business systems | Datasets, processing purposes, owners, and data flows | May miss copies, logs, exports, or shadow data |
| DevOps/CI/CD and source control | Repositories, pipelines, artifacts, images, and software components | Needs linkage to production services and actual environments |
| Unit confirmation | Purpose, criticality, owner, and dependencies | May be subjective or slow to update; requires cross-checking other sources |

Automated discovery outputs must be normalized and verified. Two sources might record the same server under different hostnames or a cloud resource under multiple identifiers. Reconciliation and deduplication rules are required to avoid creating multiple records for one asset.

### Shadow IT and unregistered assets

Shadow IT refers to applications, services, or devices used outside official management workflows. These assets can emerge when business teams self-register SaaS, developers create private cloud accounts, or staff use personal file-sharing tools.

Organizations can detect them via procurement data, billing charges, DNS/proxy logs, cloud discovery, login systems, unit surveys, and access audits. Upon discovery, evaluate purpose, data, access rights, vendor, and impact; then bring into formal management, replace, or retire per appropriate decision.

## 9. Authoritative data sources and inventory quality

An asset inventory is trustworthy only when data has provenance, an accountable owner, and update mechanisms. Do not assume every field in a record is managed by the same system.

Examples of authoritative sources:

- Hardware status and device configuration: device management system or CMDB.
- Account privileges and status: IAM, directory, or application source systems.
- Business purpose and service value: asset owner or service owner.
- Data classification and processing purpose: data owner, data catalog, or records of processing.
- Contract and vendor info: procurement/vendor management system.
- Deployment relationships and technical dependencies: CMDB, cloud inventory, architecture, and pipelines.

Data quality can be evaluated via:

| Attribute | Verification question |
|---|---|
| Completeness | Does it cover in-scope assets and mandatory fields? |
| Accuracy | Does information reflect actual state? |
| Consistency | Does the same asset have consistent ID, type, status, and owner across sources? |
| Timeliness | Are changes updated within an appropriate timeframe? |
| Uniqueness | Are there duplicate records or reused IDs? |
| Traceability | Are source, timestamp, and verifier of data known? |
| Verifiability | Is there evidence or an independent source to verify key fields? |

An ownerless record should not be automatically assigned to the technology team merely because they operate the system. A business owner or accountable management tier must be identified. While unresolved, the status must be clearly flagged with an interim coordinator and remediation deadline.

## 10. Asset lifecycle and inventory updates

Assets change continuously. The inventory must reflect the lifecycle from proposal, procurement, creation, deployment, operation, change, transfer, to retirement and disposal.

### Lifecycle stages

1. **Proposal or procurement:** define purpose, owner, data, protection requirements, and vendor before commitment.
2. **Creation or intake:** issue Asset ID, record configuration, location, environment, owner, and dependencies.
3. **Classification and approval:** determine criticality, data classification, control requirements, and governance scope.
4. **Deployment:** link the asset to baselines, access rights, monitoring, backups, and operational procedures.
5. **Operation:** update status, owner, configuration, dependencies, incidents, and review outcomes.
6. **Change or transfer:** update relationships, assignees, data, location, and protection requirements.
7. **Suspension:** restrict access, protect data, and document conditions for reactivation or permanent retirement.
8. **Decommissioning:** revoke access, erase or archive data, destroy secrets, reclaim licenses, and process hardware.
9. **Record retention:** retain necessary history, decisions, and evidence per retention schedules.

```mermaid
flowchart LR
    A[Proposal / procurement] --> B[Creation and identification]
    B --> C[Classification and approval]
    C --> D[Deployment and protection]
    D --> E[Operation and review]
    E --> F[Change / transfer]
    F --> E
    E --> G[Suspension]
    G --> H[Decommissioning and data handling]
    H --> I[Retain lifecycle records]
```

### Events requiring inventory updates

The inventory must be updated when:

- Creating or purchasing new devices, apps, cloud services, or SaaS.
- Changing owner, consuming unit, purpose, or criticality.
- Adding data types, changing classification, or changing processing purpose.
- Migrating systems, data, or storage regions.
- Adding APIs, integrations, service accounts, or new access rights.
- Changing vendors, contracts, subcontractors, or responsibility models.
- Changing configurations, versions, or architecture affecting risk.
- Suspending, retiring, deleting data, or destroying devices.
- Discovering unregistered assets or discrepancies during audits/incidents.

Change management, procurement, employee onboarding, and contract termination workflows should include steps reviewing impact on the asset inventory. Inventory updates must not rely exclusively on periodic manual inventory campaigns.

## 11. Managing cloud, SaaS, and ephemeral assets

Cloud and container environments produce short-lived assets. Virtual machines, containers, workloads, storage, and network addresses can be created or deleted in minutes. A manually updated spreadsheet struggles to reflect this state in time.

For cloud assets, consider:

- Organization, tenant, account, subscription, project, and region.
- Resource ID, service type, configuration, status, and tags.
- Technical owner, business owner, environment, and related application.
- Data stored or processed and classification level.
- IAM permissions, roles, service identities, and cross-account access.
- Network exposure, endpoints, public access, and connectivity relationships.
- Logging, backup, encryption, and key management.
- Vendor, shared responsibility, and contracts.

Tagging can support management, e.g., `owner`, `service`, `environment`, `data-classification`, `cost-center`, and `criticality`. Tagging rules must be standardized, validated, and integrated into resource provisioning workflows. Self-declared tags do not replace owner verification or management system data.

For containers and ephemeral workloads, runtime assets should be linked to images, pipelines, repositories, services, and owners. It is unnecessary to maintain each container as a standalone manual record if history can be queried from the orchestration platform; however, it must be possible to identify affected images, versions, workloads, and business assets.

For SaaS, the inventory must record the application, consuming units, shared data, login methods, admin privileges, integrations, vendor, processing locations, and how data is exported/deleted at end of service. SaaS purchased on personal cards or registered outside workflow can create data and contractual risks unknown to IT.

## 12. Data assets and the information lifecycle

Data assets must be managed across their lifecycle, not solely in the primary database. Data can appear in backups, logs, downloads, emails, reports, test environments, and vendor systems.

For each important dataset, record:

- Dataset name and identifier.
- Data owner and consuming units.
- Creation or collection source, processing purpose, and basis for use.
- Data types and classification level.
- Processing systems, storage locations, and geographic regions.
- Recipients, vendors, and sharing flows.
- Access rights and authorized roles.
- Retention periods, copies, and deletion requirements.
- Encryption, backup, recovery, and monitoring requirements.
- Legal, contractual, or customer obligations.

When data is copied or transformed, determine whether copies inherit classification and protection requirements. Masking or pseudonymizing data can reduce risk, yet do not assume all transformed datasets are no longer identifiable. Technical methods and usage context must be evaluated.

When retiring a system, the organization must determine which data must be kept for obligations, which data is deleted, who executes deletion, how backups are handled, and how the vendor confirms deletion. A shut-down system whose data still lingers in backup vaults or external services remains a governance issue to document.

## 13. Managing vendor assets and risk

Vendors may own or operate assets supporting organizational services. The inventory must document these relationships to assess third-party risk and shared responsibilities.

Useful information includes:

- Legal entity name, service, and points of contact.
- Contract owner and business service owner.
- Systems or data the vendor processes or can access.
- Remote access rights, accounts, APIs, and authentication mechanisms.
- Storage/processing locations, subcontractors, and data flows.
- Criticality, replaceability, and impact if service is disrupted.
- Security, incident notification, audit, recovery, and contract termination clauses.
- Assessment evidence, certificates, reports, and exceptions.

Do not treat outsourcing as transferring all risk to the vendor. The organization still must understand shared data, configurations under its responsibility, access rights, contractual obligations, and contingency plans when service is unavailable. The asset inventory connects vendors to dependent applications, data, and services.

## 14. Process for building and maintaining an asset inventory

A practical process may comprise these steps:

1. **Define objective and scope:** enterprise-wide program, a service, a system group, or a risk assessment.
2. **Define taxonomy:** agree on asset types, data fields, statuses, and identification rules.
3. **Select data sources:** identify discovery systems, CMDB, cloud inventory, IAM, data catalog, procurement, and owner confirmations.
4. **Discover and collect:** pull automated data, structured surveys, and document/contract reviews.
5. **Normalize and consolidate:** deduplicate, standardize names, IDs, types, and statuses.
6. **Assign owners:** designate asset owner, technical owner/custodian, and consuming units.
7. **Classify and assess:** define data, criticality, dependencies, and protection requirements.
8. **Verify:** reconcile against independent sources and obtain owner confirmation.
9. **Link to risk governance:** connect assets with the risk register, control inventory, baselines, vendors, and incident processes.
10. **Maintain:** integrate with procurement, provisioning, change management, IAM, cloud governance, and decommissioning.
11. **Review quality:** track missing, stale, duplicate, ownerless, or unverified records.

The inventory should have a process owner or data steward accountable for taxonomy and data quality. Asset owners are accountable for confirming information on their assets; platform and tooling teams supply technical data; information security and risk governance use the data for assessment and oversight.

## 15. Example asset inventory record

Suppose an enterprise operates a cloud customer portal service. An application asset record might be described as follows:

| Field | Illustrative value |
|---|---|
| Asset ID | APP-CRM-001 |
| Name | Customer Management Portal |
| Type | Business application/service |
| Purpose | Registration, profile updates, and support ticket submission |
| Asset owner | Customer Service Unit Manager |
| Technical owner | Application Platform Team |
| Custodian | Cloud Operations Team |
| Data | Identifying info, contacts, support tickets, and attachments |
| Classification | Confidential; certain fields may fall under higher sensitivity per policy |
| Criticality | High, based on impact on customers and support operations |
| Environments | Cloud production; related staging and development |
| Dependencies | IdP, database, object storage, email service, API gateway, logging |
| Vendors | Cloud provider and email service provider |
| Key controls | IAM/MFA, encryption, logging, backup, vulnerability management |
| Status | Operating |
| Sources | CMDB, cloud inventory, data catalog, and service owner confirmation |
| Verification date | Most recent date owner confirmed the record |

This example merely illustrates structure. In an actual system, fields such as classification, criticality, retention periods, and control requirements must derive from policy, impact assessments, and applicable organizational obligations.

### Linking assets to risks

For asset APP-CRM-001, the organization may document scenarios such as:

- Administrative account compromise leading to unauthorized customer data access.
- Email provider outage delaying support notifications.
- Misconfigured object storage exposing attachments publicly.
- Data copies in staging not protected at production levels.
- Access keys exposed via pipeline or source repository.

Each scenario must link to related assets, risk owner, existing controls, evidence, risk level, and treatment option. One asset can have multiple risks; one risk can also affect multiple assets. This many-to-many relationship should be represented via reference IDs rather than copying the same risk record into multiple asset entries.

## 16. Roles and responsibility matrix in inventory management

Managing the inventory requires coordination between business and technical units. A reference RACI matrix:

| Activity | Asset owner | Technical owner/custodian | Security/risk function | Data steward/CMDB owner | Procurement/vendor owner |
|---|---|---|---|---|---|
| Define purpose and value | A/R | C | C | I | I |
| Discover technical configuration | C | A/R | C | R | I |
| Classify data and criticality | A/R or coordinate with data owner | C | C | R/C | I |
| Assign IDs and normalize records | C | R | C | A/R | C |
| Confirm dependencies | A | R | C | R | C |
| Update on change | A/R for business info | R for technical info | C | A/R for data quality | R for contract info |
| Review inventory quality | R for unit's assets | R for technical data | C/monitor | A/R | C |
| Decommission and handle data | A | R | C | R | C |

RACI must be tailored to actual structure. For personal data or specially regulated data, data owners, privacy officers, or legal may need to participate. A matrix has value only when accompanied by update deadlines, data sources, and escalation mechanisms when owners are missing.

## 17. Evidence and quality control of asset inventory

The inventory must leave an audit trail of data sources, verification, and changes. Evidence may include:

- Taxonomy rules, identification rules, and mandatory data fields.
- Discovery outputs from CMDB, cloud, endpoint, IAM, and network tools.
- Confirmation records from asset owners or data owners.
- Procurement records, contracts, acceptance, and handover minutes.
- Change, deployment, migration, and decommissioning tickets.
- Record update history, editor, and timestamps.
- Reports on missing, duplicate, stale, or ownerless records.
- Cross-source reconciliation results and discrepancy resolution minutes.

Useful quality metrics include:

| Metric | Meaning |
|---|---|
| Percentage of assets with a valid owner | Measures clarity of accountability |
| Percentage of records with complete mandatory fields | Measures data completeness |
| Percentage of assets verified on schedule | Measures currency and confirmation |
| Number of duplicate records or conflicting IDs | Measures identification and consolidation quality |
| Number of assets discovered outside inventory | Measures discovery process coverage |
| Percentage of changes reflected within SLA | Measures linkage to change management |
| Percentage of retired assets with lingering permissions or data | Measures decommissioning effectiveness |

Each metric needs a definition, source, scope, frequency, owner, and action threshold. A high percentage of complete records does not automatically prove the inventory covers all assets; cross-check against independent discovery sources and inspect easily overlooked asset groups.

## 18. Common mistakes

| Mistake | Consequence | Improvement |
|---|---|---|
| Inventorying only hardware | Misses data, apps, identities, SaaS, and vendors | Use a taxonomy covering both primary and supporting assets |
| Treating CMDB as the entire asset inventory | Lacks business value, data classification, and accountability | Link CMDB with data inventory, IAM, vendors, and owner confirmations |
| Missing asset owner | No one accountable for purpose and protection requirements | Assign owners by business accountability and track ownerless records |
| Using names instead of stable identifiers | Difficult to reconcile when assets are renamed or moved | Issue unique IDs and store external IDs from sources |
| Updating only via periodic surveys | Inventory goes stale between cycles | Integrate updates into procurement, change, IAM, and provisioning |
| Not recording dependencies | Underestimates cascading impacts | Map applications, data, identities, and vendors |
| Not checking cloud/SaaS assets | Misses ephemeral resources and shadow IT | Automated discovery, tag standardization, and procurement/login reconciliation |
| Grouping all data into one classification | Applies inappropriate protection to sensitive datasets | Classify per dataset and processing purpose |
| Marking unclear-status assets as retired | Accounts or data persist unmanaged | Verify access revocation, data erasure, and decommissioning evidence |
| Measuring only record counts | Unknown whether data is accurate and coverage is sufficient | Measure quality, reconcile sources, and inspect out-of-inventory assets |

## 19. Asset inventory review process

Inventory reviews should combine owner confirmations with technical source checks. A workflow may include:

1. Lock scope and review period; identify asset groups and owners needing confirmation.
2. Extract the current inventory along with timestamps and data sources.
3. Reconcile against independent discovery sources such as cloud inventory, endpoints, IAM, DNS, CMDB, and procurement.
4. Identify new, missing, duplicate, ownerless, or stale records.
5. Send lists to asset owners to confirm purpose, criticality, classification, and dependencies.
6. Verify technical changes with technical owners/custodians.
7. Log discrepancies, root causes, assignees, and update deadlines.
8. Update records and retain change trails.
9. Assess impact on risk register, baselines, access rights, response plans, and vendors.
10. Report remaining gaps and escalate if critical assets lack owners or management.

```mermaid
flowchart TD
    A[Lock scope and review period] --> B[Extract asset inventory]
    B --> C[Reconcile independent discovery sources]
    C --> D[Detect missing, duplicate, and stale data]
    D --> E[Owner confirms purpose, classification, and dependencies]
    E --> F[Technical owner verifies configuration]
    F --> G[Update records and retain evidence]
    G --> H[Assess impact on risks and controls]
    H --> I[Report gaps and escalate]
```

## Self-check

When building or reviewing an asset inventory, ask yourself:

- Have the inventory scope and objectives been defined?
- Does the taxonomy cover data, apps, infrastructure, identities, vendors, and supporting assets?
- Does every asset have a stable ID and appropriate owner?
- Are purpose, classification, criticality, and location recorded?
- Are key dependencies and data flows described?
- Are authoritative data sources and update timestamps clear?
- Are cloud, SaaS, shadow IT, and ephemeral assets detected?
- Do changes and retirements update the inventory, revoke access, and handle data?
- Do missing, duplicate, or stale records have owners and remediation deadlines?
- Is the inventory linked to the risk register, control inventory, and incident processes?

If unable to answer, log the gap, verification assignee, and deadline. Undiscovered assets must not be assumed non-existent. A trustworthy inventory must combine automated data, owner confirmation, and periodic quality checks.

## Conclusion

The asset inventory provides the foundational information for an organization to know which assets it must protect, who is accountable, how important the assets are, and what they depend on. The inventory must cover data, services, applications, infrastructure, identities, secrets, people, and vendors, with stable identifiers, clear owners, appropriate classification, and traceable relationships.

To keep the inventory reflective of reality, organizations must combine automated discovery with owner confirmation, designate authoritative data sources, integrate updates into lifecycle and change management, and track missing or stale records. When the asset inventory is linked with risk assessments, controls, and evidence records, the organization has a stronger basis to prioritize resources, respond to incidents, and demonstrate governance accountability.
