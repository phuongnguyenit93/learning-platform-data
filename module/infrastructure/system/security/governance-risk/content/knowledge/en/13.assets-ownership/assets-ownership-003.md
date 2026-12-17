# Asset owner

An asset owner is an individual or role assigned accountability by the organization for an asset within a defined scope. The asset owner ensures that the asset is identified, has a clear purpose and criticality level, is appropriately classified, has protection requirements, has an assigned custodian/manager, and has its risks treated throughout its lifecycle.

In the **SECURITY_GOVERNANCE_RISK** module, the Asset owner role helps connect the asset inventory with risk assessment, control selection, and governance decisions. An asset may be data, software, hardware, a service, a record, infrastructure, or knowledge of value to the organization. The asset owner needs to understand which objective the asset supports, the consequences if it is lost or misused, who is authorized to access it, and what evidence demonstrates that protection requirements are being enforced.

The asset owner does not necessarily directly operate or hold the asset. The core responsibility is to define requirements, make decisions within their authority, assign implementers, and monitor the protection of the asset.

## 1. What is an asset in information security?

An asset is anything of value to the organization or anything that needs to be protected to sustain operational objectives. In information security, assets are not limited to physical devices. An asset inventory may include:

- **Information and data:** customer records, HR data, financial information, research data, source code, cryptographic keys, and internal documents.
- **Software and applications:** business systems, mobile applications, databases, collaboration platforms, and licensed software.
- **Equipment and infrastructure:** servers, workstations, mobile devices, network equipment, storage media, data centers, and cloud infrastructure.
- **Services:** identity services, email, storage, payment processing, backup, monitoring, and vendor-operated services.
- **Physical assets:** server rooms, network cabinets, paper records, specialized equipment, and restricted areas.
- **Knowledge and intangible assets:** know-how, designs, processes, architecture documentation, brand, and critical specialized capabilities.

A single process or service may depend on multiple assets. For example, a payroll process depends on HR data, the payroll application, user accounts, storage infrastructure, banking connections, and support services. When one component is compromised or stops operating, related assets and objectives may also be affected.

The organization should define the scope of asset management based on objectives and risk. Not every office supply requires the same inventory rigor as customer data or critical systems; however, the criteria for including an asset in the inventory must be clear to avoid overlooking assets with significant impact.

## 2. What is the Asset owner responsible for?

The asset owner is accountable for how the asset is managed and protected. Depending on the organizational model, specific tasks may be delegated across multiple teams, but the owner must ensure the following responsibilities are fulfilled:

1. **Identification and registration:** ensure assets within scope are recorded in the inventory with an identifier, description, and required information.
2. **Defining purpose and value:** clarify which activities the asset supports, as well as its value and criticality to the organization.
3. **Classification:** determine sensitivity levels, protection requirements, and usage restrictions in accordance with policy.
4. **Assigning custodians:** assign an individual or team responsible for day-to-day operation, maintenance, storage, or management of the asset.
5. **Defining access rights:** approve or coordinate approval of access based on business need and the principle of least privilege.
6. **Risk assessment:** identify scenarios that could affect the asset, determine treatment measures, and monitor residual risk.
7. **Defining control requirements:** establish requirements for protection, backup, retention, monitoring, recovery, and incident handling.
8. **Monitoring changes:** ensure changes in purpose, location, access rights, vendor, or asset status are updated.
9. **End-of-lifecycle management:** decide or coordinate the transfer, archiving, revocation, deletion, or destruction of the asset.
10. **Maintaining evidence:** ensure key decisions and activities have traceable records.

The asset owner does not need to perform every task personally. For example, the IT team may configure devices, the data management team may operate data repositories, and a vendor may host the system. The owner still needs to define requirements, verify assignments, and receive sufficient information to make decisions.

## 3. Distinguishing the Asset owner from related roles

Roles may overlap in small organizations, but concepts and responsibilities must be distinguished. Using a single title for multiple responsibilities without clarifying scope makes it easy for the organization to leave gaps in approval or oversight.

| Role | Primary focus of responsibility | Relationship to Asset owner |
|---|---|---|
| Asset owner | Accountability for the asset and protection requirements | Defines value, classification, usage rights, controls, and decisions within authority |
| Data owner/information owner | Governance of data or information, including purpose, quality, classification, and usage rights | May be the Asset owner of an information asset; must coordinate when data is stored across multiple systems |
| System owner | Accountability for an information system | Manages the system supporting the processing or storage of assets; does not automatically own all data within the system |
| Business owner/process owner | Accountable for the objectives and outcomes of a business process | Defines business impact and asset usage needs |
| Custodian/caretaker | Performs day-to-day management, safekeeping, and operations per requirements | Implements protection measures specified by the Asset owner or policy |
| Risk owner | Responsible for monitoring and treating a specific risk | May be the Asset owner if assigned; a risk spanning multiple assets may have a different Risk owner |
| Control owner | Designs, operates, and provides evidence for a specific control | Reports the status of controls affecting the asset |
| System administrator | Executes technical administration tasks | Operates accounts, configurations, patches, and approved tasks |

For example, customer data is an information asset. The Business Director may be designated as the Data owner; the Technology Lead may be the System owner of the CRM platform; the database operations team is the custodian; and the person in charge of data risk is the Risk owner if separately assigned. One individual may hold both Asset owner and Data owner roles, but records must clearly state which responsibility is being exercised.

Avoid equating ownership with technical administration privileges. The person with the highest privileges on a server does not automatically have the authority to decide the purpose of data usage or accept business risk.

## 4. Designating an Asset owner and establishing authority

Every important asset must have an identified owner. Designation should be based on a role tied to usage objectives, accountability, and coordination authority, rather than merely choosing the person holding the device or administering the system.

An individual assigned as Asset owner needs to:

- Understand the value, purpose, and impact of the asset on operations.
- Be able to define protection requirements and prioritize risk treatment.
- Have the authority to request information and coordinate with operational units.
- Have the authority to approve, or escalate to an authorized level for approval of, usage rights, exceptions, and changes.
- Be able to monitor asset status and require remediation.
- Hand over responsibilities when changing roles or leaving the organization.

The designation record should state the owner's name or role, asset scope, decision authority, coordination responsibilities, backup/alternate person, and reporting mechanism. For large inventories, ownership may be assigned by asset group or business domain, provided every important asset has a clearly accountable point of contact.

If an asset is shared across multiple units, the organization must designate a primary owner and define the rights and responsibilities of consuming units. Avoid the situation where every unit assumes another unit is managing the asset.

## 5. Determining asset value and criticality

Asset value is not solely purchase price or replacement cost. A dataset may cost nothing to create yet cause major consequences if exposed or altered. When evaluating, the Asset owner must consider:

- Value to operations and business objectives.
- Impact if the asset is lost, damaged, or unavailable.
- Impact on customers, employees, partners, and stakeholders.
- Legal, contractual, and retention obligations.
- Cost of recovery, replacement, or reconstruction.
- Degree of dependency of other processes and systems.
- Impact on reputation, trust, and competitive advantage.

An asset may be assessed as critical across multiple dimensions. For example, an authentication server may not store customer data, yet if it goes down, many systems cannot log in and operate. Therefore, criticality must reflect indirect dependencies as well.

Classification levels such as critical, high, medium, and low may be used. The organization must define thresholds and criteria for each level and apply them consistently. Decisions should not rely solely on subjective judgment or financial value.

## 6. Asset classification and protection requirements

Asset classification helps determine how an asset is used, stored, transmitted, shared, and destroyed. For information assets, an organization may use levels such as public, internal, confidential, and restricted. Level names and specific conditions must follow the organization's information classification policy.

When classifying, consider:

- Sensitivity level and consequences if information is disclosed.
- Accuracy requirements and consequences if modified without authorization.
- Access needs and consequences if information or services are unavailable.
- Legal, contractual, privacy, and retention period requirements.
- Parties authorized to receive or process the asset.

Three security properties are commonly used as the baseline:

- **Confidentiality:** only authorized subjects can access the information.
- **Integrity:** information and processing are not altered or destroyed without authorization.
- **Availability:** assets and services can be used when needed by legitimate subjects.

Not every asset shares the same priority across all three properties. Academic transcript records require high integrity; a scheduling service may prioritize availability; health data requires very high confidentiality protection. The Asset owner must coordinate with business units and specialists to determine appropriate requirements.

Classification must lead to specific handling rules. For example, confidential data may require encryption at rest and in transit, access restrictions, logging, sharing rules, and copy controls. Simply applying a "Confidential" label without specifying handling rules rarely produces effective protection.

## 7. Maintaining the asset inventory

The asset inventory is the information source that enables the organization to know which assets exist, who is accountable, where they are located, what purpose they serve, and what state they are in. The Asset owner must ensure assets within scope are recorded and that information remains current enough to support decisions.

Reference fields:

| Field | Meaning |
|---|---|
| Asset ID | Unique identifier |
| Asset name | Recognizable name avoiding duplicates |
| Description/purpose | What the asset is and which activity it supports |
| Asset type | Data, application, device, service, infrastructure, or other type |
| Asset owner | Accountable person or role |
| Custodian | Day-to-day managing or operating unit |
| Business owner | Primary consuming process or unit |
| Classification | Sensitivity level or protection level |
| Criticality | Impact on operations and objectives |
| Location/scope | Physical site, environment, system, or storage location |
| Dependencies | Related assets, services, and vendors |
| Access rights | Authorized user groups or roles |
| Lifecycle status | Proposed, in use, suspended, transferred, or decommissioned |
| Review date | Date of most recent information verification |
| Related records | Risks, controls, changes, and evidence |

Update sources may come from procurement, configuration management, IAM, data management, vendor management, project deployment, and decommissioning workflows. An inventory updated manually only once a year can quickly become obsolete when personnel change or new systems are deployed.

The Asset owner should periodically confirm key fields such as owner, purpose, classification, status, and dependencies. When an asset without an owner or with unclear information is discovered, an assignee and a deadline for updating must be set.

## 8. Managing assets across the lifecycle

Assets must be managed from the emergence of a need until end of use. The lifecycle ensures protection requirements are applied at the right time.

~~~mermaid
flowchart TD
    A[Proposal or creation of asset] --> B[Register and assign Asset owner]
    B --> C[Assess value, classification, and risk]
    C --> D[Approve usage and protection requirements]
    D --> E[Operate, manage access, and monitor]
    E --> F{Significant change?}
    F -->|Yes| G[Update inventory and re-assess]
    G --> E
    F -->|No| H{End of use?}
    H -->|Not yet| E
    H -->|Yes| I[Transfer, archive, delete, or destroy]
    I --> J[Verify and close asset record]
~~~

Key stages:

1. **Proposal or creation:** identify need, purpose, origin, and consuming unit.
2. **Registration:** generate identifier, description, and assign Asset owner and custodian.
3. **Assessment:** determine value, classification, dependencies, risks, and protection requirements.
4. **Approval:** confirm usage rights, resources, and conditions before putting into operation.
5. **Operation:** manage access, configuration, maintenance, backup, monitoring, and incident handling.
6. **Change:** update information when the asset changes purpose, location, owner, data, or vendor.
7. **Termination:** revoke access, transfer, retain, delete, or destroy as appropriate.
8. **Record closure:** verify the asset is no longer used without authorization and retain termination evidence.

Do not overlook the termination stage. Decommissioned devices still containing data, unmanaged service accounts, or old data lingering in backups can all create risks.

## 9. Managing access rights to assets

The Asset owner must ensure access rights reflect business need and asset sensitivity. Access rights are typically provisioned by the IAM team or system administrators following an approval workflow.

Responsibilities to define:

- Who may request access and what information must be provided.
- Who validates the business need and who approves it.
- How standard privileges and privileged access differ.
- How service accounts, shared accounts, and vendor access are managed.
- Frequency of access reviews and how unneeded privileges are handled.
- Revocation conditions when personnel change roles or leave the organization.
- How sensitive access is logged and monitored.

The principle of least privilege requires that each person have only the permissions needed to perform their assigned duties. For high-criticality assets, enhanced authentication, separation of duties, dual approval, logging, and anomalous access alerting may be required.

The Asset owner must review access based on a complete list and up-to-date information. Simply emailing a manager to ask "are there any access changes?" without providing the actual list of accounts and permissions will rarely produce a reliable review.

## 10. Defining control requirements for assets

Protection requirements must derive from classification, risk, and operational objectives. The Asset owner coordinates with information security, technology, data, and business units to determine appropriate measures.

| Domain | Requirements to consider |
|---|---|
| Access | Authentication, authorization, least privilege, review, and revocation |
| Data protection | Encryption, classification, sharing controls, retention, and deletion |
| Configuration and change | Secure baseline, change approval, testing, and rollback |
| Vulnerabilities | Scanning, severity assessment, prioritization, and remediation |
| Logging and monitoring | Event recording, log protection, alerting, and tracking |
| Backup and recovery | Backup scope, frequency, copy protection, and recovery testing |
| Operations | Maintenance, monitoring, capacity management, and availability |
| Vendors | Due diligence, contractual terms, access rights, incident notification, and monitoring |
| Physical | Area controls, equipment protection, and storage media management |
| End of lifecycle | Access revocation, data deletion, destruction, and verification |

Not every asset requires every control. A public document does not need the same level of control as a customer database; conversely, a critical system may require multiple layers of protection and independent testing.

The Asset owner must understand why controls are chosen and how effectiveness is measured. For example, a backup requirement is only meaningful when it specifies which data must be backed up, who monitors jobs, how copies are protected, and whether recovery capability is tested.

## 11. Identifying and managing asset-related risks

Asset risk describes the possibility that an event affects the value or objectives supported by the asset. The Asset owner must coordinate with the Risk owner and specialists to identify scenarios, assess likelihood, impact, and existing controls.

A scenario may be structured as:

**Threat source or event → weakness/condition → affected asset → consequence → impacted objective.**

Example:

> An employee accidentally sends a spreadsheet containing customer data to an external address. The file is unencrypted and has no sharing controls. The data may be disclosed, affecting privacy, notification obligations, and organizational reputation.

The Asset owner must:

- Identify affected assets and objectives.
- Provide information on value, classification, and dependencies.
- Coordinate assessment of likelihood and impact.
- Confirm operating controls and gaps.
- Propose options to avoid, mitigate, share, or accept the risk.
- Monitor treatment plans and residual risk.

Do not assume the Asset owner is always the Risk owner. A single risk may involve multiple assets and multiple units; the organization must designate an individual accountable for treating that specific risk. The Asset owner still must provide information and fulfill responsibilities for protecting assets within scope.

## 12. Risk acceptance decisions and exception handling

The Asset owner may propose accepting risk within the asset's scope, but approval may only occur if clear authority exists. When limits are exceeded, the matter must be escalated to the Risk owner or authorized governance level.

A risk acceptance decision must state:

- Affected asset, scenario, and scope.
- Risk level and basis of assessment.
- Reason for not treating immediately or rationale for choosing the current option.
- Controls being maintained and remaining limitations.
- Accountable person and approving authority.
- Expiration date, review conditions, and re-assessment triggers.

For example, a legacy application storing internal data cannot be upgraded immediately due to vendor dependency. The Asset owner must coordinate to determine exposure, access restrictions, compensating monitoring, replacement plan, and timeframe. Temporary acceptance must be approved by the proper authority and tracked until the risk is resolved.

Lack of response or the fact that an asset remains in operation must not be treated as evidence that risk has been accepted. Decisions must be explicitly documented with an appropriate timeframe.

## 13. Managing shared assets and vendor-managed assets

An asset may be used by multiple units or operated by a vendor. This does not eliminate the need to designate an accountable person within the organization.

For shared assets, define:

- Primary owner and decision scope.
- Consuming units and usage purposes.
- Allocation of costs, priorities, and support responsibilities.
- Access rights, data segregation, and usage limits.
- Process for handling conflicts or change requests.
- Point of accountability when the asset experiences an incident.

For vendor-managed assets, the organization must distinguish legal ownership, contractual usage rights, and protection responsibilities. An enterprise may not own a cloud provider's physical infrastructure yet remains accountable for its own data, configurations, identities, and applications.

The Asset owner must understand the shared responsibility model, identifying controls performed by the vendor and controls the organization must execute itself. Contracts should clarify access rights, data processing, incident notification, assurance evidence, subcontractors, data transfer, and data deletion upon termination.

## 14. Managing changes and reviewing assets

Asset information can become stale when systems or the organization change. The Asset owner must define events that trigger inventory updates and risk re-assessments.

Common events:

- Change in usage purpose or business process.
- Collection of additional data types or expansion of user groups.
- Migration of storage location, environment, or platform.
- Addition of integrations, APIs, connections, or vendors.
- Change of owner, custodian, or consuming unit.
- System upgrade, replacement, or decommissioning.
- Occurrence of an incident, vulnerability, or new legal requirement.
- Change in process criticality or dependencies.

Periodic reviews should verify that the asset still exists, information remains accurate, the owner remains appropriate, classification remains valid, and protection requirements are still met. Review frequency must match criticality and rate of change. Critical or sensitive assets generally require more frequent tracking than low-impact assets.

When transferring ownership, a handover record covering information, risks, access rights, contracts, records, and open actions is required. Do not merely change the name in the inventory while ignoring active decisions or exceptions.

## 15. End of use, revocation, and asset disposal

End of lifecycle is a critical stage to prevent data or access rights from persisting outside control.

The Asset owner must coordinate to determine:

1. Whether the asset is still needed for operations or retention obligations.
2. Whether data must be transferred, archived, returned, or deleted.
3. Which accounts, keys, tokens, certificates, and connections must be revoked.
4. Which devices or storage media require secure erasure or destruction.
5. Whether vendors and subcontractors still retain data copies or access rights.
6. Whether records must be retained for audit, dispute, or investigation.
7. Whether termination evidence has been saved and the inventory updated.

Data deletion must match the media type, technology, and retention requirements. Simply deleting a link or removing an account from the inventory does not prove data was removed from copies, secondary systems, or archives. If immediate deletion is not possible, document remaining data, location, timeframe, access rights, and protection measures.

## 16. Evidence of asset management

The Asset owner must ensure key decisions and activities have evidence. Records may include:

| Record/evidence | What it demonstrates |
|---|---|
| Asset owner designation decision | Who is accountable and for which asset scope |
| Asset inventory | Asset existence, identifier, purpose, status, and owner |
| Classification record | Sensitivity level, criticality, and protection requirements |
| Dependency diagram | Which processes the asset supports or which systems/services it depends on |
| Access rights records | Requests, approvals, reviews, and access revocations |
| Risk records | Scenarios, assessments, treatment measures, and residual risk |
| Change records | Changes in purpose, location, configuration, vendor, and approvals |
| Control records | Logs, monitoring reports, backups, and test results |
| Vendor records | Contracts, due diligence, responsibilities, and control evidence |
| Termination records | Handover, access revocation, data deletion, and destruction |

Good evidence requires provenance, timestamp, scope, creator or approver, and traceability. An asset inventory exported at a single point in time can prove the state at export, but does not necessarily prove continuous maintenance. To verify ongoing upkeep, change history, reconciliation against procurement or configuration systems, and owner review results can be combined.

## 17. Metrics for tracking Asset owner accountability

Metrics help detect assets lacking an accountable person, stale information, or untreated risks. Useful metrics include:

| Metric | Meaning |
|---|---|
| Percentage of important assets with an assigned Asset owner | Measures accountability coverage |
| Percentage of assets with complete required fields | Assesses inventory quality |
| Percentage of assets reviewed on schedule | Tracks currency |
| Percentage of sensitive assets with classification and protection requirements | Assesses classification adoption |
| Number of assets with unknown owner | Identifies accountability gaps |
| Number of overdue access reviews | Tracks risk of excessive privileges |
| Number of overdue risk treatment actions | Assesses risk treatment capability |
| Percentage of terminated assets with deletion or handover evidence | Tracks end-of-lifecycle controls |

Each metric needs a definition, data source, owner, frequency, alert threshold, and action when thresholds are breached. For example, a high percentage of assets with owners does not mean the management program is healthy if owners do not confirm classifications or treat risks.

Do not set targets merely to make numbers look good. When an ownerless asset is found, what matters is assessing its impact, assigning accountability, and completing its information.

## 18. Practical example: Asset owner of customer data

An enterprise providing online services stores customer data in a cloud-based CRM system. Data includes contact details, transaction history, and support request content. The business team uses the data; the technology team manages integrations; the vendor operates the platform.

Suppose leadership designates the Head of Customer Care as Asset owner for the customer dataset within the business scope. This person coordinates with the Data owner per the data structure, the CRM System owner, the operations team, and information security.

**Step 1 — Register the asset:** record asset ID, data description, usage purpose, storage system, data sources, and consuming units.

**Step 2 — Determine value:** the data supports customer service and transaction processing. Disclosure or alteration could affect privacy, transaction accuracy, and enterprise reputation.

**Step 3 — Classify:** determine classification level per policy based on data types and applicable obligations. Document corresponding protection requirements.

**Step 4 — Define access rights:** customer care staff may view only necessary fields; administrators have technical privileges per role; the vendor receives support access only with approval and monitoring.

**Step 5 — Assess risks:** one scenario is compromise of a vendor support account leading to unauthorized data access. The Asset owner coordinates assessment of impact, existing controls, and additional measures.

**Step 6 — Monitor controls:** review access review outcomes, access logs, alerts, encryption, backups, and vendor assessments. Findings must have assignees and deadlines.

**Step 7 — Change and termination:** when migrating to a new CRM, the Asset owner identifies which data must move, verifies completeness, restricts access during transition, and confirms data in the legacy system is handled per requirements.

This example shows the Asset owner is responsible for requirements and decisions regarding the asset, while specialist teams execute technical and operational measures per assignment.

## 19. Practical example: Asset owner of endpoint devices

A department uses laptops to access internal systems and process work documents. The organization assigns the unit head as Asset owner for the group of devices issued to employees; the IT department is the custodian.

The Asset owner must ensure:

- Devices are recorded with asset ID, user, status, and managing unit.
- Data stored on devices is protected according to classification.
- Users have only necessary permissions and do not arbitrarily disable security controls.
- Devices are configuration-managed, updated, and monitored per standards.
- Device loss is reported through the incident process.
- When an employee transfers or leaves, the device is reclaimed and data is handled properly.
- When a device fails or is disposed of, storage media is erased or destroyed under control.

If a laptop is lost, IT may lock the account or remotely wipe data per approved procedure. The Asset owner coordinates identification of affected data and activities, supports device replacement decisions, and tracks corrective actions. The Asset owner's responsibility does not replace the technical response role of IT or the incident response team.

## 20. Common mistakes

- Treating assets only as physical devices and ignoring data, software, services, or intangible assets.
- Entering a person's name in the inventory without defining rights and responsibilities.
- Equating the Asset owner with the System administrator or custodian.
- Assuming the buyer or holder of an asset is automatically its owner.
- Classifying assets based solely on purchase price or intuition.
- Failing to link assets with processes, data, and dependencies.
- Failing to update the inventory when assets change or cease to be used.
- Failing to review access rights or omitting vendor accounts.
- Relying solely on vendor reports without defining the organization's responsibilities.
- Accepting risk beyond authority or without an expiration date.
- Failing to verify evidence of data deletion and access revocation at disposal.
- Measuring the count of registered assets without assessing information quality and control effectiveness.

## 21. Self-review checklist for Asset owners

| Question | Suggested evidence |
|---|---|
| Does the asset have a clear identifier and purpose? | Asset inventory |
| Are an Asset owner and custodian designated? | Designation decision and inventory record |
| Have value and criticality been assessed? | Classification and impact assessment record |
| Are data and assets classified per policy? | Classification labels and handling requirements |
| Have dependencies and third parties been identified? | Architecture diagrams, data flows, and vendor records |
| Are access rights aligned with need and reviewed? | Requests, approvals, permission lists, and review results |
| Do critical risks have an accountable owner and treatment plan? | Risk register and treatment plan |
| Do controls have operating evidence? | Logs, monitoring reports, backups, and test results |
| Are changes updated in the inventory? | Change records and asset history |
| Are terminated assets revoked, erased, or destroyed? | Handover minutes, erasure certificates, or destruction records |
| Do exceptions have expiration dates and approvers? | Exception records and acceptance decisions |

If the answer is "no," the Asset owner must determine the impact, assign an implementer, set a deadline, and define required evidence. Issues exceeding authority must be escalated to the Risk owner or appropriate governance level.

## 22. Learning outcomes self-check

After completing this lesson, learners should be able to:

1. Explain the asset concept and identify information, technology, service, and physical asset types.
2. Describe the accountability of an Asset owner throughout the lifecycle.
3. Distinguish Asset owner from Data owner, System owner, Business owner, Risk owner, custodian, and Control owner.
4. Determine asset value, criticality, and classification according to protection requirements.
5. Maintain an asset inventory with clear owners, status, and dependencies.
6. Manage access rights, changes, and controls aligned with risk.
7. Coordinate identification, treatment, and monitoring of asset-related risks.
8. Define responsibilities for shared assets and vendor-managed assets.
9. Retain evidence of designation, classification, access rights, changes, and asset termination.
10. Use metrics and self-review checklists to improve asset management accountability.

The Asset owner helps the organization know which assets have value, who is accountable, what the protection requirements are, and how residual risk is decided. When roles are clearly assigned, inventories are updated, and evidence is maintained throughout the lifecycle, the organization has a stronger basis to prioritize resources, protect information, and account for information security decisions.
