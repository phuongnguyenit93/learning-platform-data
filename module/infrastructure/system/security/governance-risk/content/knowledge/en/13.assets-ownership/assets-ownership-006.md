# Asset classification

An organization cannot govern information security risk without knowing what it is protecting and the importance of each asset. A customer database, a shared identity service, an employee laptop, source code, encryption keys, and a vendor contract can all generate risk, yet they require different safeguards. Asset classification helps the organization understand asset characteristics, determine appropriate protection levels, and prioritize resources based on impact on objectives.

**Asset classification** is the process of identifying and assigning categories or classification levels to assets based on governance-relevant attributes, such as asset type, owner, information sensitivity, confidentiality, integrity, and availability requirements, operational criticality, and applicable obligations. Classification outcomes are used to select controls, define responsibilities, establish handling requirements, and support risk assessment.

In **SECURITY_GOVERNANCE_RISK**, asset classification links asset identification with impact assessment, risk appetite, response selection, and residual risk tracking. A meaningful classification must have an owner, rationale, evidence, and a mechanism for re-evaluation when the asset or context changes.

## 1. What is an asset in information security?

An asset is an object of value to the organization that must be managed to support objectives or operations. Value is not solely purchase price or replacement cost. A component with low direct value can still be important because it stores sensitive data, grants access rights, supports an essential service, or serves as a dependency for many systems.

Common asset groups include:

| Asset group | Examples | Aspects to manage |
|---|---|---|
| Information and data | Customer records, HR data, financial data, trade secrets, logs | Sensitivity, access rights, accuracy, retention, and sharing |
| Software and applications | Web apps, APIs, source code, libraries, database management systems | Lifecycle, vulnerabilities, configuration, development and deployment privileges |
| Hardware and equipment | Servers, workstations, mobile devices, network equipment, storage devices | Location, users, configuration, maintenance, and disposal |
| Services and platforms | Identity services, cloud platforms, email, payments, backups | Criticality, SLA, dependencies, and recoverability |
| Accounts and credentials | Privileged accounts, API keys, digital certificates, encryption keys | Owner, permissions, expiration, and revocation mechanisms |
| People and knowledge | Personnel with specialized expertise, business processes, design documents | Responsibilities, availability, knowledge transfer, and access rights |
| Facilities and environments | Data centers, equipment rooms, offices, power and cooling systems | Physical controls, environment, and redundancy plans |
| Vendors and external relationships | Data processing partners, infrastructure providers, support services | Service scope, data processed, access rights, and contractual obligations |

A service may comprise multiple component assets. For example, an online sales service has applications, APIs, databases, an identity system, a cloud platform, operations staff, and a payment provider. Classifying only the application while ignoring data, identities, and dependencies may cause the organization to underestimate risk scope.

## 2. Distinguishing asset classification, information classification, and criticality

These concepts are related but answer different questions.

| Concept | Question | Example |
|---|---|---|
| Asset classification | Which category does the object belong to and how should it be managed? | Database, identity service, workstation, vendor |
| Information classification | How sensitive is the information and who is authorized to handle it? | Public, internal, confidential, restricted |
| Asset/service criticality | To what degree does an incident or loss of the asset affect objectives and operations? | Payment service may be critical due to transaction and customer impact |
| Risk assessment | What could happen, with what likelihood and impact? | Privileged account compromise could expose data |
| Control classification | Which protection requirements need to be applied? | Encryption, strong authentication, backup, monitoring, and access reviews |

For example, a server may be classified as an infrastructure asset, hold high criticality because many services depend on it, and store internal data alongside some confidential data. Each classification dimension leads to different requirements. Do not use a single label to replace all information about an asset.

### Asset classification is not risk scoring

Classification describes the characteristics and governance requirements of an asset. Risk assessment examines specific scenarios, causes, likelihood, impact, and control effectiveness. Critical assets usually require deeper evaluation, but a criticality label does not by itself express all risks of an asset.

A low-criticality asset can still serve as an entry point to attack a critical asset. Conversely, a well-controlled critical asset still requires monitoring and residual risk assessment.

## 3. Why classify assets?

Asset classification helps the organization align on value, protection levels, and responsibilities. Without classification, teams may apply inconsistent criteria, resulting in important assets being overlooked, sensitive data mishandled, or security resources misallocated.

Key objectives include:

- Identifying which assets require protection and who is accountable.
- Applying commensurate confidentiality, integrity, and availability requirements.
- Prioritizing risk assessments and weakness remediation based on impact.
- Defining how data is stored, transmitted, shared, backed up, and destroyed.
- Supporting management of access, changes, vendors, and asset lifecycles.
- Defining recovery requirements and acceptable service levels.
- Clarifying dependencies across assets, processes, and services.
- Providing rationale for investment, risk acceptance, and audit decisions.

Good classification also reduces costs. Public data does not need the same level of protection as restricted data, whereas sensitive data and critical services require enhanced controls. Clear differentiation avoids wasteful uniform protection or under-protection where it matters.

## 4. Key classification dimensions

No single classification scheme fits every organization. Typically, multiple dimensions must be combined to fully describe an asset and determine handling requirements.

### 4.1. Classification by asset type

Identify whether the asset is data, software, hardware, service, account, person, facility, or external relationship. Asset type determines the data fields to collect and the appropriate control groups.

For example, data requires recording owner, source, format, location, processing purpose, and retention period. Devices require asset ID, serial number, user, location, configuration state, and lifecycle. Vendors require services, data processed, access rights, location, and contractual terms.

### 4.2. Information classification by sensitivity

A reference model may consist of four levels:

| Level | Sample name | Characteristics | Examples |
|---|---|---|---|
| 1 | Public | Authorized for release; disclosure causes no significant adverse impact | Published product info, press releases |
| 2 | Internal | For use within the organization; improper disclosure may cause inconvenience or operational impact | Internal procedures, non-sensitive staff directories |
| 3 | Confidential | Shared only with groups having a business need; disclosure may cause loss or breach commitments | Business plans, customer data, unpublished financial reports |
| 4 | Highly Restricted | Requires very tight controls due to severe consequences if exposed or misused | Credentials, secret keys, sensitive personal data, strategic secrets |

Level names and criteria must be approved by the organization. Do not assume all personal data shares the same sensitivity level; consider data type, processing purpose, identifiability, obligations, and impact if exposed or misused.

### 4.3. Classification by confidentiality, integrity, and availability requirements

The three CIA attributes provide perspective on consequences when an asset is compromised:

- **Confidentiality:** information is accessed or disclosed only to authorized subjects.
- **Integrity:** information and systems are protected against unauthorized modification, destruction, or distortion.
- **Availability:** assets and services can be used when needed.

An asset may require different protection levels across each attribute. For example, a public informational site may not require high confidentiality for published content, yet integrity and availability are very important. Conversely, an encryption key vault requires very high confidentiality and integrity.

Organizations can use low, medium, high scales or more granular tiers. Corresponding impacts must be defined for each level so assessors apply them consistently.

### 4.4. Classification by operational criticality

Criticality reflects consequences if the asset or service cannot operate, is distorted, or is compromised. Criteria may include:

- Impact on essential services, customers, and revenue-generating processes.
- Tolerable downtime.
- Number of dependent users, units, or partners.
- Financial, reputational, and legal obligation impacts.
- Replaceability or manual workaround capability.
- Time and complexity required to recover.

Example of four criticality levels:

| Level | Characteristics | Examples |
|---|---|---|
| Critical | Incidents could disrupt essential operations or cause severe, widespread impact | Core payment systems, shared identity, transaction databases |
| High | Significant impact on several services or customer groups; limited workarounds | Primary CRM, case processing systems, key integration platforms |
| Medium | Bounded impact; suitable workarounds or recovery options exist | Single-unit support apps, operational reporting tools |
| Low | Minor impact, narrow scope, easy to replace or recreate | Test environments without real data, low-importance internal utilities |

Criticality must be confirmed by the business owner based on Business Impact Analysis (BIA) or suitable evidence. Do not infer criticality solely from hardware purchase cost or subjective technical estimates.

### 4.5. Classification by external obligations and requirements

Assets may be subject to laws, industry regulations, contracts, service commitments, or customer requirements. Applicable obligations, obligation owners, data scope, and relevant timeframes must be recorded.

A small system may still require strict controls if it processes data subject to specific obligations. Mandatory requirements must not be waived simply because an asset has low operational criticality.

### 4.6. Classification by exposure and dependency

Assess whether the asset connects to the Internet, allows remote access, is shared with third parties, uses privileged accounts, or depends on shared platforms. Exposure affects risk scenarios; dependency indicates which services an asset incident could propagate to.

An identity service may not store much business data yet be a dependency for many applications. Therefore, both direct and indirect dependencies must be recorded.

## 5. Principles for combining classification dimensions

Different classification dimensions may yield different outcomes. A system may have medium operational criticality yet store highly restricted data. A service may contain no sensitive data yet act as authentication for many critical services. Do not average levels to lower requirements.

Combining principles:

1. Keep asset type, information sensitivity, CIA levels, and criticality labels separate so the meaning of each dimension is preserved.
2. Apply data protection requirements according to the sensitivity of the processed data.
3. Apply continuity and recovery requirements according to service criticality.
4. Consider dependencies and exposure when assessing risk and designing controls.
5. Apply legal or contractual obligations regardless of composite scores.
6. When a criterion carries severe consequences, use it as an override condition to elevate requirements or escalate.

For example, if an application has medium criticality but processes highly restricted data, the organization must protect the data at the corresponding level while assessing availability per business needs. Do not downgrade encryption or access controls simply because the application is not a critical service.

## 6. Asset classification workflow

The workflow must be standardized so units classify consistently and results are auditable. A typical flow consists of eight steps.

### Step 1: Define scope and objective

Identify units, processes, systems, locations, and services in scope. Clarify the classification objective: building an asset inventory, protecting data, assessing impact, implementing controls, or meeting audit requirements.

The scope must consider both internal assets and third-party managed assets that support organizational services or process its data.

### Step 2: Identify and record assets

Gather information from business owners, technical teams, configuration management systems, data catalogs, procurement, and vendor management. Assign unique identifiers and record required attributes.

Do not rely solely on manual spreadsheets if the organization has many frequently changing systems. Combine automated discovery tools with owner confirmation to reduce missed assets.

### Step 3: Designate owners and custodians

Assign a business or data owner accountable for value, usage purpose, and risk decisions. Identify the technical manager or operating unit responsible for day-to-day maintenance, configuration, and controls.

If an owner has not yet been identified, log it as a governance gap and assign an authorized person to resolve it. Do not treat the operations team as the default risk owner simply because they administer the system.

### Step 4: Assess sensitivity and CIA

Determine data types, sensitivity level, confidentiality, integrity, and availability requirements. Consider the impact if information is exposed, altered, lost, or inaccessible.

For mixed data, apply handling suited to the most sensitive component or segregate data by zone and access rights if possible. Do not assign a low label to an entire repository simply because most data is public.

### Step 5: Assess criticality and dependencies

Identify dependent services, processes, and user groups; evaluate tolerable downtime, workarounds, and recovery requirements. Map supporting components such as network, identity, DNS, storage, encryption keys, and vendors.

### Step 6: Assign classification level and confirm

Apply approved criteria. Document rationale, data sources, assumptions, assessor, and verifier. If dimensions conflict or data is insufficient, escalate or request further verification; do not arbitrarily select a low tier to simplify management.

### Step 7: Define handling requirements

Link classification outcomes to control requirements: access rights, encryption, storage, data transmission, backup, monitoring, change management, vendor assessment, retention, and disposal. Each requirement must have an owner and verification method.

### Step 8: Record, review, and update

Store results in the asset inventory or asset management system. Set review schedules and re-assessment triggers. When an asset changes, classification and related controls must be updated.

## 7. Required information in an asset record

An asset record should provide sufficient information to understand the object, value, accountability, and how it is protected. Depending on asset type, the following fields may be used:

| Information field | Content |
|---|---|
| Asset ID | Unique, stable identifier |
| Name and description | Name of service, system, data, or component |
| Asset type | Information, software, hardware, service, account, facility, or third party |
| Usage purpose | Process or objective supported by the asset |
| Owner | Individual or role accountable for value and decisions |
| Manager/custodian | Operating or maintaining unit |
| Location and environment | Data center, cloud, device, production/test environment |
| Related data | Data types, sources, users, and processing purposes |
| Information classification | Public, internal, confidential, or restricted level per policy |
| CIA levels | Confidentiality, integrity, and availability requirements |
| Criticality level | Impact on services and operations |
| Obligations | Applicable legal, contractual, regulatory, or service commitments |
| Dependencies | Related systems, services, and vendors |
| Access and exposure | Connections, privileged rights, remote and external access |
| Key controls | Protective, monitoring, and recovery controls |
| Lifecycle | Proposed, active, suspended, disposed, or archived |
| Review date | Most recent classification date and next scheduled review |

Not every field suits every asset type. Define mandatory field sets per group and ensure the inventory does not contain sensitive data exceeding management needs.

## 8. Linking classification to protection requirements

Classification creates value only when outcomes drive action. The organization must build a protection requirements matrix stating minimum controls and enhanced requirements by data, CIA, criticality, and obligations.

### Example information handling matrix

| Requirement | Public | Internal | Confidential | Highly Restricted |
|---|---|---|---|---|
| Access | May be published upon content approval | Authorized employees or groups | Only individuals with business need | Tight provisioning, explicit approval, and frequent reviews |
| Storage | Managed public repository | Controlled internal repository | Repository with access controls and logging | Dedicated repository, encryption, and privileged controls |
| Data transfer | Appropriate public channel | Approved internal channel | Protected channel, recipient authentication | Strong encryption, recipient limits, and supplemental controls |
| External sharing | Per publication process | Requires purpose and approval | Valid basis, contract, and scope limits | Special approval, risk assessment, and tracking |
| Backup | Per publication needs | Per operational requirements | Protect copies and access rights | Encryption, key controls, and recovery testing |
| Disposal | Per retention process | Dispose on schedule | Secure disposal and logging | Controlled disposal, verification, and evidence |

This matrix is illustrative. Organizations must tailor it to technology, obligations, and internal policy. Requirements such as encryption, strong authentication, or logging may apply more broadly depending on risk.

### Requirements by criticality level

For critical services, the organization may require:

- Designated business owner with reporting lines.
- Risk assessment before major changes and periodically.
- Approved recovery targets, protected and tested backups.
- Priority monitoring and response procedures with clear points of contact.
- Privileged access management, strong authentication, and frequent access reviews.
- Vendor due diligence and dependency assessment.
- Traceable control evidence independently reviewed where appropriate.

For low-criticality assets, minimum requirements, policies, and applicable obligations still must be met. A low rating does not mean exemption from controls.

## 9. Roles and responsibilities

Asset classification requires coordination among business, data, technology, and risk management.

| Role | Responsibility |
|---|---|
| Leadership or governing board | Approves principles, risk appetite, and oversight mechanisms for critical assets |
| Asset owner | Accountable for asset value, purpose, classification, access rights, and risks |
| Data owner | Defines sensitivity, processing purpose, sharing, retention, and deletion requirements |
| Business/service owner | Confirms criticality, disruption impact, and recovery needs |
| Manager/custodian | Maintains technical records, configurations, locations, operations, and day-to-day controls |
| Information security | Defines methodology, advises on controls, reviews consistency, and supports risk assessments |
| Risk management | Connects classification with criteria, appetite, risk register, and reporting |
| Legal/compliance/privacy | Defines obligations and requirements regarding data, services, and contracts |
| Procurement/vendor management | Maintains external service info, terms, and due diligence evidence |
| Internal audit | Independently assesses adequacy, accuracy, and effectiveness of the classification process |

The asset owner is responsible for confirming classification within assigned scope; information security guides methodology and checks consistency. Technical managers do not automatically replace business owners or data owners.

## 10. Managing third-party assets and shared assets

Assets need not reside on the organization's premises. Data may be stored on cloud platforms, applications may be vendor-operated, and critical services may depend on a single vendor.

### Third-party assets

Vendor records must document:

- Supported services and processes.
- Data types the vendor processes or can access.
- Storage location and processing scope where relevant.
- Access rights, support accounts, and authentication mechanisms.
- Technical dependencies and sub-processors/subcontractors.
- Security, incident notification, retention, and data destruction obligations.
- Due diligence, audit, or assurance results.
- Service exit plan and replaceability.

A vendor managing infrastructure does not eliminate the organization's responsibility for its own data, services, and risks within its scope. The organization must classify based on impact to operations and the information the vendor processes.

### Shared assets

Platforms such as identity services, core networks, DNS, key management, or logging systems may serve multiple units. Criticality must consider the aggregate impact if the shared component fails. There must be an owner accountable overall, with consuming units confirming dependency requirements.

## 11. Labels, identification, and asset handling

Classification labels help users and systems recognize how to handle assets. Labels may appear on documents, emails, data records, repositories, or in system metadata.

### Labeling principles

- Use consistent classification level names and colors per policy.
- Place labels visibly without exposing unnecessary sensitive information.
- Ensure labels align with actual content or metadata.
- Define who has authority to change labels and how misclassifications are handled.
- For aggregated data, consider the sensitivity of each component and inference risks from combined data.
- Automatically inherit labels when copying or exporting data if supported by the system.

Labels do not replace technical controls. A file marked "Highly Restricted" that anyone can read is still unprotected. Labels must be paired with access rights, encryption, monitoring, and sharing workflows.

### Handling across the lifecycle

| Stage | Requirements to consider |
|---|---|
| Creation or collection | Define purpose, owner, data type, and initial classification level |
| Storage | Select location, access rights, encryption, and retention period |
| Usage | Restrict to business need, log sensitive operations |
| Sharing/transmission | Verify recipient, purpose, channel, and approval |
| Backup | Protect copies, access rights, keys, and recoverability |
| Change | Review classification when data, purpose, or usage scope changes |
| Long-term archiving | Maintain integrity, access rights, and traceability |
| Disposal/decommissioning | Erase or destroy securely, revoke access, and retain evidence when needed |

## 12. Reviewing and updating classifications

Asset classification is not a one-time decision. Importance or sensitivity may shift when services expand, new data is introduced, vendors change, or external requirements are updated.

Events that should trigger re-assessment include:

- A new asset is created, purchased, leased, or put into operation.
- New data is collected or processing purpose changes.
- A service becomes a dependency for another system or unit.
- Architecture, environment, location, or connections change.
- Access is opened to a vendor or new user group.
- An incident, vulnerability, or audit finding indicates classification is inaccurate.
- Legal, contractual, or business objectives change.
- An asset is retired, transferred, or disposed of.

Review frequency may vary by criticality and sensitivity. Critical assets or restricted data should be reviewed more frequently. Regardless of cycle, owner confirmation and recorded outcomes are required, even when deciding to keep the classification unchanged.

## 13. Evidence and auditing of asset classification

To demonstrate classification is executed under control, the organization must retain:

1. Approved classification policy and criteria.
2. Asset inventory with identifiers, owners, and status.
3. Assessment results for sensitivity, CIA, criticality, and obligations.
4. Rationale and data sources supporting each classification level.
5. Owner confirmations and approvals where required.
6. Dependency, vendor, and data flow maps.
7. Control requirements mapped to each level.
8. Change history, review results, and reasons for upgrading/downgrading levels.
9. Exception records and compensating measures.
10. Evidence of asset handling, retention, and disposal.

Records must include updater, timestamp, version, and appropriate access rights. Automated evidence from asset discovery tools should be reconciled with owner confirmation where needed. An inventory with many records that lacks owners or is outdated does not prove good asset control.

### Sample classification record

| Field | Illustrative content |
|---|---|
| Asset ID | APP-CUST-01 |
| Name | Customer Service Portal |
| Type | Application and service |
| Owner | Customer Service Director |
| Custodian | Digital Platform Team |
| Data | Customer records, transaction info |
| Sensitivity | Confidential |
| CIA | Confidentiality: high; integrity: high; availability: high |
| Criticality | Critical |
| Dependencies | IAM, API gateway, database, cloud platform |
| Vendors | Infrastructure provider and notification service provider |
| Key controls | MFA, least privilege, encryption, logging, backup, monitoring |
| Review date | Most recent assessment date per actual records |

Information in the table is purely illustrative, not an actual asset record.

## 14. Metrics for tracking classification quality

Several metrics can help assess completeness and effectiveness:

| Metric | Meaning |
|---|---|
| Percentage of assets with an owner | Measures clarity of accountability |
| Percentage of critical assets confirmed | Shows whether important scope has been reviewed |
| Percentage of data with classification labels | Evaluates information classification coverage |
| Percentage of assets with valid classifications | Measures inventory currency |
| Number of assets with unknown source or no owner | Detects inventory and governance gaps |
| Number of unrecorded critical dependencies | Detects omissions in service maps |
| Percentage of third-party assets assessed | Tracks vendor management scope |
| Number of overdue classification exceptions | Identifies unresolved temporary decisions |
| Percentage of assets reviewed after major changes | Measures ability to maintain classification across lifecycle |

Metrics need definitions, scope, data sources, accountable persons, and reporting cycles. Do not optimize completion rates merely by assigning a default level to every asset. Classification quality must be sampled and verified against actual evidence.

## 15. Practical example: classifying a customer service platform

An organization delivering digital services operates a customer portal allowing login, profile lookup, support ticket submission, and notifications. The platform depends on a shared identity service, customer database, API gateway, mail service, and cloud provider.

### Identifying assets

The inventory includes the web portal, APIs, database, identity service, notification system, cloud platform, administrative accounts, API keys, logs, and operations team. Each component has an identifier and owner.

### Assessing and classifying

| Asset | Type | Data sensitivity | Criticality | Rationale |
|---|---|---|---|---|
| Customer portal | Application/service | Confidential | Critical | Primary transaction channel, affects many customers |
| Customer database | Data/system | Confidential or restricted depending on data fields | Critical | Contains identifying info and transaction history |
| Identity service | Shared service | May process highly restricted credentials | Critical | Many apps depend on it, wide impact if disrupted |
| Notification service | External service | Internal or confidential depending on content | High | Affects message delivery, alternate channels may exist |
| Internal reporting tool | Software | Internal or confidential depending on data | Medium | Serves analytics, can be delayed briefly |
| Test environment without real data | Environment/software | Internal | Low | Narrow scope, easily recreated |

Specific levels must be confirmed by data classification, BIA, contractual requirements, and actual architecture. If a test environment uses a copy of real customer data, corresponding data protection requirements still apply even though the environment's operational criticality is low.

### Linking to controls

For the database and identity service, the organization applies least privilege, strong authentication, privileged account management, encryption, logging, and monitoring. The customer portal requires change control, security testing, API protection, and recovery plans. The cloud provider is evaluated by processed data, access rights, dependencies, and contractual obligations. Test environments still must prevent unauthorized access and control configurations.

### Reviewing

When the customer portal begins processing additional sensitive data, the identity service is adopted by multiple new applications, or the vendor changes storage regions, the owner must re-evaluate classification and control requirements. All changes are logged in the inventory with confirmation evidence.

## 16. Common mistakes

- **Inventorying only hardware:** missing data, software, accounts, services, and vendors.
- **Equating asset classification with data classification:** failing to identify criticality, dependencies, and recovery needs.
- **Relying only on replacement value:** ignoring impact on customers, operations, and obligations.
- **Using one label for all dimensions:** losing visibility into sensitivity, CIA, and criticality.
- **Averaging to downgrade levels:** masking sensitive data or severe consequences.
- **Failing to identify owners:** no one accountable for confirming and updating classifications.
- **Ignoring shared assets:** underestimating cascading impact of identity, network, or core platforms.
- **Failing to consider vendors:** missing data and access rights residing outside the organization.
- **Treating labels as controls:** labeling without corresponding access rights, encryption, or monitoring.
- **Failing to update across the lifecycle:** assets and data change while classification stays static.
- **Lacking evidence:** unable to explain why an asset received a specific level.
- **Assigning a low level when data is missing:** turning uncertainty into a false sense of low risk.

## 17. Asset classification checklist

Upon completing a classification, the owner or assessor can confirm:

- The asset has a clear identifier and description.
- Asset type and usage purpose are defined.
- Owner and custodian are designated.
- Data, sensitivity, and related obligations are identified.
- Confidentiality, integrity, and availability requirements are assessed.
- Criticality and disruption impact are substantiated.
- Dependencies, connections, and vendors are recorded.
- Classification level is assigned per consistent criteria.
- Corresponding control requirements are defined.
- Results and rationale are saved for traceability.
- Review schedule and update triggers are set.

## 18. Conclusion

Asset classification helps the organization understand which assets exist, their value and sensitivity, what operations depend on them, and which protection requirements must be applied. A sound methodology distinguishes asset type, information sensitivity, CIA requirements, criticality, obligations, and dependencies, then combines these dimensions to determine appropriate controls.

Classification must have an owner, rationale, evidence, and be updated throughout the asset lifecycle. When outcomes are linked to risk assessment, appetite, treatment plans, and monitoring, the organization can prioritize resources, account for decisions, and demonstrate asset protection in information security risk governance.
