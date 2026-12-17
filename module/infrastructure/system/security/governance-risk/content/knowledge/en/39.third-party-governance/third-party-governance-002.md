# Vendor identification

## Learning objectives

After this lesson, learners will be able to:

- Explain the purpose of vendor identification in third-party risk governance.
- Determine the types of organizations, individuals, and services that must be included in the scope of vendor management.
- Collect and verify identification, service, data, access, and dependency details of vendors.
- Distinguish direct vendors, subcontractors, and other parties in the supply chain.
- Build a vendor inventory with clear owners, scope, criticality, and status.
- Establish discovery sources, update processes, and evidence to maintain the inventory throughout the relationship lifecycle.

## 1. What is vendor identification?

Vendor identification is the process of identifying, recording, and verifying external organizations or individuals that provide products, services, technology, personnel, or operational capabilities that the organization uses or depends on. In information security risk governance, this activity helps the organization know which parties can access data, systems, facilities, or processes; which services support critical objectives; and what risks external dependencies may introduce.

A vendor is not only a company with a signed purchase contract. A party may participate in delivering a service through a master agreement, purchase order, service agreement, software license, cloud service, technical support, consulting, outsourcing, staff augmentation, or another arrangement. Therefore, identification must be based on actual activities and dependency levels, not solely on the list of contracts stored in procurement.

For example, an organization may use a customer management platform vendor, a cloud storage service, an email delivery provider, an operations support company, an equipment maintenance contractor, and a payment processor. Some parties have access to customer data; some can administer infrastructure; some only supply physical goods without accessing systems. All may need to be identified, though the depth of information and oversight must be proportional to their role and risk.

Identification is the first step of third-party governance. If an organization does not know which vendors it uses, which services are outsourced, and which parties data passes through, it cannot effectively assess risk, assign accountability, control contracts, or respond during an incident.

## 2. Why is vendor identification needed?

Modern business operations rely on numerous external services. A vendor may operate a critical system component, store data, support users, or provide a shared platform across multiple units. An incident at one party can affect multiple organizational services, even when the organization does not directly manage that infrastructure.

A complete, up-to-date vendor inventory helps the organization:

- **See dependencies:** identify services, systems, processes, and data that depend on external parties.
- **Prioritize assessments:** focus deep due diligence on vendors with sensitive access or major operational impact.
- **Assign accountability:** establish relationship owners, service owners, and technical points of contact.
- **Manage contracts:** link security obligations, SLAs, incident notifications, audits, and termination clauses to the right vendor.
- **Control the supply chain:** identify subcontractors, shared platforms, and indirect dependencies.
- **Respond to incidents:** know whom to contact, which services are affected, and which vendors must coordinate.
- **Support decision-making:** provide information for selection, renewal, replacement, or termination of services.
- **Meet governance requirements:** support audits, oversight, reporting, and demonstrate that third-party relationships are managed.

If the inventory is incomplete, the organization may miss a SaaS service registered independently by staff, a subcontractor processing data, or a vendor's remote support account. These gaps can create access paths or data flows outside the coverage of formal controls.

## 3. Scope of vendors to identify

Scope must be defined by activities, services, and dependency levels. Identification should not be limited to technology vendors or parties with large contract values.

### 3.1. Common vendor categories

| Category | Examples | Relation to information security risk |
|---|---|---|
| Infrastructure and cloud | IaaS, PaaS providers, data centers, storage | May store data, operate infrastructure, or affect availability |
| Software and SaaS | CRM, ERP, HR, collaboration, records management | May process business data and provide user access |
| Network and telecom | Internet, WAN, DNS, CDN, VPN, voice services | May affect connectivity, routing, authentication, or service delivery |
| Information security | SOC, MDR, penetration testing, vulnerability management, digital certificates | May access logs, configurations, privileged accounts, or sensitive info |
| Payment and finance | Payment gateways, reconciliation, banks, transaction processors | May process financial data and impact customer transactions |
| Operations and support | Maintenance, help desk, remote support, system administration | May access devices, accounts, data, or production environments |
| Data processing | Analytics, email delivery, recognition, OCR, record archiving | May receive, transform, store, or transfer personal and business data |
| Staffing and consulting | Outsourced staff, specialists, auditors, technical consultants | May access internal documents, systems, or processes |
| Equipment and industrial | Network gear, servers, IoT, OT, plant maintenance | May impact physical systems, production equipment, or operational environments |
| Facilities | Physical access control, guards, power, cooling, transport | May affect physical security, continuity, and asset protection |
| Marketing and customer care | Ad platforms, call centers, surveys, campaign management | May process customer data and contact details |
| Distribution and integration partners | Agents, integrators, implementation partners, distribution channels | May access information, systems, or transaction processes |

### 3.2. Direct and indirect vendors

A direct vendor is a party with a direct service or product supply relationship with the organization. An indirect vendor is a party participating in the supply chain through a direct vendor or another party. For example, the organization contracts with a SaaS vendor; the SaaS vendor uses a cloud platform; that platform in turn leases a data center operator.

Direct vendors are usually easy to identify from contracts and invoices. Indirect parties can be less visible, yet they can still affect security, integrity, availability, or privacy. The organization must determine the required level of visibility and oversight into dependency chains based on service criticality.

### 3.3. Parties not necessarily labeled as vendors that still require review

Some ecosystem participants may not be called vendors in procurement systems, such as data-sharing partners, affiliates, community platforms, data recipients, or collaborative service providers. Depending on the nature of the relationship, they may need to be managed in the third-party inventory or a linked partner register.

The key is identifying parties capable of creating dependencies or accessing assets, data, and processes. The commercial label of a relationship should not determine whether that party is brought into governance scope.

## 4. Distinguishing vendor, processor, subprocessor, and partner

Concepts may overlap but serve different perspectives.

| Concept | Understanding | Example |
|---|---|---|
| Supplier / Vendor | Party providing goods, services, or capabilities to the organization | Hosting service provider |
| Data processor | Party processing personal data on behalf of a controller under instructions | SaaS provider storing customer records under instructions |
| Subprocessor | Party engaged by a processor to process part of the data in the service chain | Storage platform used by a SaaS provider |
| Partner | Party collaborating to deliver products, services, or joint activities | Order integration partner |
| Contractor | Individual or organization hired to perform specific work | Infrastructure maintenance contractor |
| Data recipient | Party receiving data in a data-sharing activity | Entity receiving data to perform a separate service |

A vendor may simultaneously act as a processor for customer data and as a controller for its own contact, billing, or commercial relationship management data. A partner may act as a vendor in a specific activity. Therefore, roles must be recorded by service and processing activity, not solely by organization name.

Vendor identification is the step of identifying the party and relationship. Determining controller/processor status is analyzing roles in personal data processing. The two are related but do not replace each other.

## 5. Information to collect when identifying a vendor

The level of information to collect depends on the service type and risk level. A baseline record should suffice to identify the correct legal entity, service, owner, contract, and touchpoints with organizational assets.

### 5.1. Identification details

- Legal name and trade/DBA name.
- Appropriate registration number or legal entity identifier.
- Registered address and primary operating address.
- Country or region of incorporation, operations, and service delivery.
- Website, official contact details, and contract point of contact.
- Parent company, affiliates, or ownership entity where relevant.
- Operating status and legal entity verification details.

Trade names can differ from the legal name on contracts or invoices. The link between names must be verified to avoid creating duplicate records for one legal entity or confusing a subsidiary with a parent company.

### 5.2. Service and relationship details

- Name of the service, product, or capability provided.
- Functional description and intended purpose.
- Internal business units using the service.
- Business owner and technical owner.
- Start date, term, renewal date, and relationship status.
- Contract ID, purchase order, SLA, and related addenda.
- Support, incident handling, and relationship management contacts.
- Replacement service or exit options if any.

### 5.3. Data and access details

- Types of data accessed or processed by the vendor.
- Whether personal data, sensitive data, financial data, or trade secrets are involved.
- Processing purpose and role in the processing activity.
- Data storage, processing, and access locations.
- Authorized personnel groups or accounts.
- Remote access, privileged access, and service accounts.
- Methods for data transfer, storage, backup, return, and deletion.
- Relevant data recipients or subprocessors.

### 5.4. Dependency and criticality details

- Processes or systems supported by the service.
- Impact if the service stops or data becomes unavailable.
- Whether alternative vendors exist.
- Estimated transition or recovery time.
- Shared infrastructure components, platforms, or subcontractors.
- Scope of affected customers, business units, or locations.
- Whether direct network connectivity or system integration exists.

### 5.5. Governance and evidence details

- Relationship owner and individual responsible for updates.
- Risk assessment, due diligence, and approval decision.
- Certifications, assurance reports, or control documentation.
- Contractual obligations and review schedule.
- Related incidents, findings, and corrective actions.
- Last review date and next review date.
- Verification source and record change history.

## 6. Vendor discovery sources

Vendors can be discovered from many sources. Relying only on a list maintained by procurement can miss directly registered services, trial tools converted to production services, or subcontractors in the supply chain.

Sources to consider include:

| Source | Discoverable information | How to leverage |
|---|---|---|
| Procurement and finance | Purchase orders, invoices, paid vendors | Reconcile transactions periodically against the vendor inventory |
| Legal and contract management | Contracts, addenda, SLAs, DPAs, NDAs | Extract contracting parties, services, terms, and obligations |
| IT and architecture | System diagrams, integrations, cloud services, and software | Identify external operators or technical dependencies |
| Information security | Support accounts, remote connections, monitoring and data processing tools | Identify parties with access to assets or data |
| HR and operations | Outsourced staff, maintenance contractors, support entities | Identify parties on-site or participating in processes |
| Business units | SaaS tools, survey platforms, marketing services, and partners | Capture services used outside centralized procurement |
| Vendor management | Due diligence files, periodic evaluations, performance reports | Verify existing records and relationship changes |
| Data and privacy management | Data flow maps, processing records, DPAs, and recipient lists | Identify processors, recipients, and subprocessors |
| Asset and configuration management | Installed software, devices, domains, certificates, and connections | Detect active external components or services |
| Audit and compliance | Findings, exceptions, and inspection reports | Find undocumented or unassessed vendors |

Sources must be reconciled rather than mechanically merged. An invoice may list an intermediary payment entity instead of the service provider; a contract may be signed with a parent company while the service is operated by a subsidiary. The relationship and role of each legal entity must be verified.

## 7. Vendor identification process

### Step 1: Define identification scope

Specify which relationship types, services, and access levels must enter the inventory. This can include goods suppliers, IT services, data processing services, outsourced staff, maintenance contractors, integration partners, and supply chain parties.

Define inclusion criteria, minimum required fields, responsible units, and registration timing. Scope must suit organizational size and risk, without omitting parties with critical access or dependencies merely due to low contract value.

### Step 2: Collect from multiple sources

Gather information from procurement, finance, legal, IT, information security, privacy, and business units. For new services, require requesting units to provide information right at the purchase request or registration stage.

### Step 3: Verify identity and legal relationship

Check legal name, entity ID, address, and contracting party. Identify parent companies, subsidiaries, agents, or authorized entities where relevant. Cross-check details against official documents and verified contacts.

Do not rely solely on an application display name or payee name to identify a legal entity. If multiple legal entities participate, record each party and their inter-relationship.

### Step 4: Describe the service and usage scope

Document the specific service delivered, purpose, consuming units, related systems, operating locations, and relationship status. Avoid generic descriptions such as "IT services" if the reality is a platform storing customer data or administering critical infrastructure.

### Step 5: Identify touchpoints with data and systems

Clarify what data is shared, what permissions are granted, what connections are established, and which parties have access. Identify personal data processing activities and corresponding roles where applicable. Record direct access, remote access, service accounts, and emergency privileges.

### Step 6: Identify the supply chain and dependencies

Require vendors to disclose key subprocessors or subcontractors per contractual terms and risk level. Identify underlying services, shared infrastructure, processing locations, and dependencies that may affect service delivery.

### Step 7: Assign an internal owner

Every relationship needs an owner accountable for coordination, keeping information current, and tracking obligations. For critical services, designate a business owner, technical owner, and contract management contact.

### Step 8: Create or update the record

Assign an identifier, link contracts and documentation, classify service type, and record verification sources and status. Check for duplicates before creating a new record. If one vendor provides multiple services, define how to manage by legal entity and individual service so risk granularity is not lost.

### Step 9: Transition to classification and risk assessment

After identification, collect information needed for criticality classification and risk assessment. Listing a vendor in the inventory does not equate to completing due diligence. Parties with sensitive data access, critical system support, or major dependencies must be prioritized for assessment.

### Step 10: Maintain and review

Establish update schedules, trigger events, and accountable contacts. Review when contracts change, services expand, vendor legal entities change, new subprocessors emerge, incidents occur, or relationships end.

## 8. Vendor inventory

The vendor inventory is a structured record of the parties and services the organization uses or relies upon. It needs stable identifiers to link with contracts, assets, data, risks, incidents, and treatment plans.

### 8.1. Core fields

| Field | Purpose |
|---|---|
| Vendor ID | Unique identifier independent of display name |
| Legal name | Accurately identifies the party in the relationship |
| Trade name | Product or brand name in use |
| Entity ID | Helps distinguish companies within the same corporate group |
| Vendor type | Infrastructure, SaaS, data processing, consulting, support, or other group |
| Service | Specific description of the service in use |
| Consuming unit | Department or unit dependent on the service |
| Internal owner | Person accountable for the relationship and updates |
| Contract | Contract ID, effective date, and expiration date |
| Associated data | Data types and sensitivity level |
| Access rights | Scope and type of access granted to the vendor |
| Processing location | Relevant countries, regions, or sites |
| Subprocessor | List of sub-parties and assigned services |
| Criticality | Impact level of the service on the organization |
| Status | Proposed, under due diligence, active, suspended, or terminated |
| Review dates | Last update and next review date |
| Evidence source | Contract, entity verification, data diagram, or assessment file |

### 8.2. Abbreviated record example

| Field | Illustrative content |
|---|---|
| ID | VEN-014 |
| Legal name | ABC Platform Services Company |
| Service | Customer record management platform |
| Consuming unit | Sales and customer care |
| Owner | Customer Service Director |
| Contract | Active master service agreement and data processing addendum |
| Data | Contact details, transaction history, and support request content |
| Access rights | Support staff granted restricted access; operations accounts hold approved administrative rights |
| Processing location | Per verified service documentation and contract addendum |
| Subprocessor | Underlying infrastructure platform disclosed by the vendor |
| Criticality | High, as it supports customer care processes and stores personal data |
| Status | Active |
| Next review | Per risk-based vendor review schedule |

This is a structural example, not data for an actual vendor. In practice, verified information linked to source documents must be used.

### 8.3. Managing legal entities and services

One legal entity may deliver multiple services with different risk levels. For instance, the same company might provide a basic email utility and a customer data storage platform. Using only a single generic record can obscure differences in data, access, criticality, and contractual obligations.

Management can use two layers:

- **Legal entity record:** identification details, corporate group, address, contacts, and legal relationship.
- **Service record:** service scope, consuming units, data, access rights, contracts, criticality, and specific risks.

The two layers link via Vendor ID to prevent entity duplication while retaining service-level granularity.

## 9. Identifying the supply chain and subprocessors

A direct vendor may engage multiple other parties to fulfill a service. These parties form the supply chain and can impact security, privacy, availability, or continuity.

### 9.1. Dependencies to identify

- Subcontractors processing personal or business data.
- Infrastructure, storage, network, or data center providers.
- Authentication, identity, key management, or certificate services.
- Remote support or after-hours operations services.
- Analytics, monitoring, or notification platforms.
- Critical component software and library providers.
- Transport, maintenance, or physical capability providers.

### 9.2. Questions to ask

1. Does the vendor hire other parties to perform part of the service?
2. Which data types or systems do sub-parties access?
3. From which locations is data stored or accessed?
4. Who holds administrative or support privileges?
5. Does the direct vendor assess and contractually bind sub-parties?
6. Does the organization have rights to be notified of or approve changes?
7. If a sub-party suffers an incident, can the direct vendor replace it?
8. Is there concentrated dependency on a shared platform or infrastructure?

### 9.3. Mapping every deep tier is not always required

The level of detail must be commensurate with risk and information availability. For critical services or sensitive data processing, key subprocessors and risk-altering dependencies must be clearly understood. For general goods without access to assets or data, basic identification and relationship records may suffice.

If a vendor does not provide complete dependency chain details, record the limitation, assess impact, and decide whether that lack of transparency is acceptable. Do not mark the inventory complete when significant parties remain unknown.

## 10. Initial criticality classification

After identification, the organization must determine preliminary criticality to decide due diligence and monitoring depth. This is a screening step; detailed risk assessment can follow.

### 10.1. Classification factors

- Does the service support critical processes or systems?
- Does the vendor store, process, or transmit sensitive data?
- Does it have access to internal networks, production environments, or privileged accounts?
- Does the service affect multiple business units or many customers?
- Are alternative vendors and migration capabilities available?
- Could downtime cause severe consequences?
- Are there specific legal, contractual, or industry requirements?
- What is the degree of dependency on subcontractors or shared platforms?

### 10.2. Illustrative classification scale

| Level | Reference characteristics | Governance direction |
|---|---|---|
| Critical | Supports core services, processes large-scale sensitive data, holds privileged access, or is hard to replace | Deep due diligence, appropriate approval level, frequent monitoring, and exit plan |
| High | Significantly impacts key processes, important data, or internal connectivity | Security and contract assessment, periodic monitoring, and change management |
| Medium | Supports important operations within limited scope; controlled access or data | Standard due diligence, obligation checks, and periodic review |
| Low | Processes no sensitive data, has no system access, and is easy to replace | Basic information check and relationship change tracking |

The scale above is only an example. The organization must define criteria, thresholds, and authorities according to its risk appetite. A vendor with a low contract value can still be critical if it operates a single point of dependency for an important service.

### 10.3. Distinguishing criticality from risk level

Criticality reflects how important a service is or how dependent the organization is on it. Risk level reflects the likelihood and impact of specific scenarios, taking controls into account. A critical vendor does not automatically carry high risk if controls are effective; conversely, a low-criticality vendor can still create high risk in a specific situation.

Criticality classification should not replace risk assessment. Classification determines due diligence depth and monitoring frequency; risk assessment determines scenarios, severity, and treatment.

## 11. Managing services procured outside formal channels

A common challenge occurs when staff or business units independently register services outside centralized procurement. This can create shadow IT—technology services used without full governance visibility.

Discovery sources may include:

- Corporate card charges or recurring payments.
- New domains, applications, or connections detected on the network.
- OAuth integrations or third-party apps authorized by users.
- Trial accounts converted into paid plans.
- File-sharing or collaboration services used to exchange data.
- Support or administrative accounts created by vendors.

The organization should establish a simple, clear service registration process so business units do not bypass the process. Before a service is used with organizational data or systems, the owner, data scope, access rights, terms, and risk level must be identified.

When an unlisted service is discovered, do not immediately assume a policy breach or arbitrarily delete data before assessing impact. Verify purpose, users, data types, contracts, and alternatives; then decide whether to formalize, restrict, or terminate under proper authority.

## 12. Data governance and inventory quality

An inventory is only useful when data is accurate, deduplicated, and maintained. Rules must define who creates records, who confirms them, who can edit them, which fields are mandatory, and when reviews are required.

### 12.1. Quality rules

- Every legal entity has a stable identifier.
- Legal names are verified and distinguished from trade names.
- Every service has a description, consuming unit, and owner.
- Contracts or relationship bases are linked.
- Data, access rights, and processing locations are recorded where relevant.
- Key subprocessors are recorded as needed.
- Status and review dates are kept current.
- Duplicate records are merged cleanly while preserving history and links.
- Unverified information is clearly flagged rather than left blank without explanation.

### 12.2. Avoiding duplicates

Duplicates can arise when the same vendor is entered under a trade name, legal name, product name, or subsidiary name. Before creating a new record, search by entity ID, legal name, domain name, contract ID, and contact details.

If a corporate group has multiple subsidiaries signing separate contracts, do not collapse them all into a single legal entity record. Maintain the group hierarchy and identify each contracting party, as obligations, access, and liabilities may differ.

### 12.3. Retaining change history

Changes to name, owner, service, location, subprocessor, access rights, or contract status must have an audit trail. Record who made the update, timestamp, changed field, and rationale. This enables traceability during incident reviews or audits.

## 13. Vendor lifecycle management

Identification is not a one-time activity. The inventory must reflect the entire lifecycle from proposal to termination.

### 13.1. Before use

When a unit proposes a new service, it must register the vendor and describe the business need, data, systems, access rights, dependency level, and expected duration. This information drives due diligence, risk assessment, contract review, and approval before granting access or transferring data.

### 13.2. During active operations

Relationship owners must update records, track obligations, and report changes. Events such as data scope expansion, location changes, adding subprocessors, incidents, legal entity changes, or contract renewals must trigger reviews.

### 13.3. During suspension

If a service is suspended while the relationship has not ended, identify which accounts, connections, data, and obligations remain active. Suspending usage does not automatically mean data has been deleted or access revoked.

### 13.4. Upon termination

When a relationship ends, update status, record termination date, and archive rationale. Coordinate revocation of accounts, keys, and connections; return or deletion of data; handling of backups and surviving obligations; obtaining vendor confirmation; and updating asset inventories and risk files.

Do not delete vendor records after termination. Retain history per retention policy to support audits, investigations, disputes, and tracking surviving obligations.

## 14. Integrating identification into internal processes

To prevent omissions, vendor registration should be integrated with processes that establish relationships or grant access.

| Process | Integration point | Recommended control |
|---|---|---|
| Procurement | When creating purchase requests or selecting vendors | Check Vendor ID and require registration before placing orders |
| Legal | When receiving contracts or addenda | Verify contracting party, service, clauses, and owner |
| IT | When provisioning accounts, connections, or deploying integrations | Require Vendor ID, service record, and relevant approvals |
| Information security | When granting access or transferring data | Verify scope, data types, access rights, and assessment results |
| Privacy | When creating personal data flows or DPAs | Identify roles, purpose, data, and subprocessors |
| Finance | When processing payments or renewals | Reconcile against the inventory and relationship status |
| Change management | When services or dependency architectures change | Update inventory and assess impact |
| HR | When hiring external staff or contractors | Register access, scope of work, and duration |
| Incident management | When incidents involve external parties | Link incident to vendor, service, and contact point |
| Contract termination | When concluding services | Revoke access, handle data, and close obligations |

Well-integrated processes capture data at the source and reduce reliance on manual organization-wide sweeps. However, cross-checks remain necessary to detect services adopted out-of-band.

## 15. Roles and responsibilities

Vendor inventory governance requires cross-functional coordination. A reference model:

| Role | Responsibility |
|---|---|
| Business owner | Define business need, usage scope, and impact of service disruption |
| Vendor relationship owner | Maintain information, review schedule, contacts, and relationship status |
| Procurement | Manage selection process, vendor records, and commercial files |
| Legal / Contract management | Verify legal entity, contracts, addenda, and obligations |
| IT / Architecture | Identify integrations, infrastructure, accounts, connections, and technical dependencies |
| Information security | Identify access rights, data, security requirements, and risk assessment needs |
| Privacy / Data protection | Determine processing roles, data types, data flows, and related obligations |
| Finance | Reconcile payments, recurring spend, and legal entity details |
| Risk management | Maintain methodology, classification, aggregation, and third-party risk tracking |
| Internal audit | Independently assess completeness, accuracy, and effectiveness of vendor governance |

Each vendor or service must have a single point of contact responsible for updates. Specialist functions verify information within their domains. Internal audit provides independent assurance and does not replace relationship owners or operate the inventory.

## 16. Metrics for tracking identification quality

Metrics help the organization see whether the inventory is complete and actively maintained. Reference metrics:

| Metric | Meaning | Note |
|---|---|---|
| Active vendor ownership rate | Clarity of accountability | Owners must be active and have acknowledged accountability |
| Verified legal entity record rate | Identification quality | Do not rely solely on trade names |
| Services with description and consuming unit | Understanding of dependency scope | Requires specific service descriptions |
| Vendors with data and access details | Visibility into asset touchpoints | Distinguish "no access" from "unverified" |
| Critical vendors with subprocessor info | Supply chain transparency | Include platform dependencies as well |
| Number of unlisted services detected | Indicator of shadow IT or registration gaps | Analyze sources and root causes |
| On-time record review rate | Currency of records | Check quality of updates, not just timestamps |
| Duplicate or missing mandatory field count | Data quality | Track consolidation and completion |
| Terminated relationships with remaining access | Offboarding process effectiveness | Remediate lingering access immediately |

Every metric requires a definition, data source, measurement period, owner, and action threshold. High coverage percentages should not be taken as proof of completeness if discovery sources are narrow or out-of-band services have not been reviewed.

## 17. Practical example: identifying a remote support vendor

An organization hires an external provider to support after-hours ERP system operations. The vendor can connect remotely to production to resolve incidents on demand. The contract is managed by procurement, while operations is the consuming unit. The vendor may use an affiliate to supply support personnel during certain hours.

### 17.1. Discovery and registration

Information is discovered from the support contract, VPN account list, access provisioning logs, and service invoices. Vendor management creates the legal entity record; operations creates the service record; information security confirms the access scope.

### 17.2. Information to record

- Contracting legal entity and the actual entity providing personnel.
- After-hours ERP support service and effective dates.
- Accessible systems, environments, and data types.
- Accounts, authentication mechanisms, and privileged rights.
- Remote connection method and session approval conditions.
- Session logs, command recording, and supervisor.
- Participating affiliate or subcontractor.
- Service owner, incident contact, and access approver.
- Contract, security addendum, and notification obligations.

### 17.3. Initial classification

The vendor may be classified as high or critical depending on ERP impact, privilege scope, and substitutability. Even if the contract value is modest, administrative access to production increases the required level of due diligence and monitoring.

### 17.4. Questions to clarify

1. Do affiliate personnel receive access rights?
2. Are accounts individually named or shared?
3. Who approves each access session and privilege duration?
4. Are logs stored where the vendor cannot alter or delete them?
5. Can the vendor access customer or financial data?
6. What is the access revocation process when the contract ends?

### 17.5. Governance outcome

The inventory accurately records the legal entity and service, links the participating affiliate, and identifies the internal owner and system touchpoints. This information feeds into due diligence, risk assessment, contract management, and access control design. When the vendor changes staff or adds support entities, the organization has a basis to require updates and reassessment.

## 18. Common mistakes

- **Relying only on procurement lists:** missing SaaS, trial services, technical contractors, and unit-registered services.
- **Recording only trade names:** failing to identify the contracting legal entity or actual service-delivering entity.
- **Merging legal entities and services:** losing the ability to distinguish risk levels across services from the same vendor.
- **Omitting internal owners:** leaving no one accountable for updating and monitoring the relationship.
- **Ignoring data and access rights:** not knowing which assets the vendor can touch.
- **Not identifying subprocessors:** missing parties in the processing chain or shared infrastructure.
- **Assessing criticality by contract value:** ignoring the impact of access rights and service dependency.
- **Treating the inventory as static:** failing to update when contracts, services, locations, or personnel change.
- **Creating duplicate records:** using different names for the same legal entity without linking them.
- **Marking "no data" when actually unverified:** distorting completeness reporting.
- **Collecting info only at contract signing:** discovering too late that services are already in use or access was already granted.
- **Deleting records at termination:** losing history needed for audits and investigations.
- **Confusing identification with due diligence:** having a vendor record without assessing capability or risk.

## 19. Self-check exercise

**Scenario:** A business unit subscribes to an online survey tool using a corporate card to collect customer feedback. The tool is not in the official vendor inventory. Staff have uploaded a list of email addresses and customer IDs to the platform. The vendor states it uses a third party's cloud infrastructure and has support teams in multiple countries. Procurement only sees a monthly charge, while IT discovers the application connection through login logs.

Complete the following tasks:

1. Identify the sources that helped discover the vendor and which additional sources need checking.
2. Specify the identification, service, owner, and contract details that must be collected.
3. Determine the data, access rights, processing locations, and supply chain parties that require clarification.
4. Explain why a small payment amount is insufficient to conclude the vendor has low criticality.
5. Propose how to create legal entity and service records to avoid duplication.
6. List actions required before continuing to upload data to the platform.

An appropriate approach verifies the legal entity and terms of service, identifies the business owner, uploaded data types, processing purpose, support team access, and the infrastructure provider's role. It evaluates whether using the platform aligns with data protection policies and obligations, while applying suitable interim controls to restrict further data sharing during verification. The inventory must record the vendor and service, linking payment sources, access logs, and supply chain details. Only then should the organization decide to approve, restrict, migrate, or terminate the service under proper authority.

## Conclusion

Vendor identification enables an organization to know which external parties provide services, access data, or create operational dependencies. An effective process defines scope, gathers data from multiple sources, verifies legal entities, describes services, documents data and access rights, identifies supply chains, assigns owners, and maintains the inventory across the lifecycle. The vendor inventory serves as the foundation for criticality classification, risk assessment, contract management, monitoring, and incident response; it delivers value only when data is verified, updated, and linked to factual evidence.
