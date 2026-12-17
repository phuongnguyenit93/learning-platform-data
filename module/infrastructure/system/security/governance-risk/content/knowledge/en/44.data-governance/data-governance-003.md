# Data Classification

## Learning Objectives

After this lesson, learners can:

- Explain the purpose and principles of data classification in data governance and information security risk.
- Distinguish data classification from labeling, asset classification, personal data categorization, and access control.
- Identify classification criteria based on sensitivity, impact, legal/contractual obligations, and business needs.
- Design a classification scheme with clear levels, definitions, and handling rules.
- Classify structured data, unstructured data, derived data, copies, and data in testing environments.
- Translate classification levels into requirements for storage, access, transmission, sharing, backup, retention, and disposal.
- Assign responsibilities, manage exceptions, and maintain evidence of classification decisions.

## 1. What is data classification?

**Data classification** is the process of determining the value, sensitivity, and impact level if data were disclosed, modified, lost, made unavailable, or misused; thereby assigning the data into a category with appropriate protection rules. Classification helps organizations decide what level of protection data requires, who is allowed to access it, through which channels it may be shared, how long it must be retained, and how it should be handled when its purpose ends.

In information security risk management, data is a vital asset. An organization may store customer data, HR records, payment information, trade secrets, system configurations, source code, security logs, and public documents. These data types do not share the same value and do not suffer the same consequences when exposed or altered. Classification enables applying proportionate controls rather than protecting all data in a single uniform way.

For example, a public company holiday calendar can be shared widely. An employee email directory requires more control as it can be used for phishing. Payroll records, identity data, and bank account details require stricter protection as disclosure can cause significant harm to individuals and the organization. Administrative system configurations or secret keys may require very high protection because exposure could enable system compromise.

Classification is not a one-time action of placing a label and stopping. Labels are only useful when paired with handling rules, technical controls, accountability, and review procedures. If data is marked "Confidential" yet users can still send it over insecure channels, download it to unmanaged devices, or share it with unauthorized people, classification has not yet produced effective protection.

## 2. Purpose and benefits of data classification

Data classification provides a foundation for managing risks based on sensitivity and impact. This activity supports:

- **Applying proportionate controls:** sensitive data requires stricter access control, encryption, monitoring, and retention.
- **Prioritizing resources:** focusing investment on data carrying high value or severe consequences if compromised.
- **Supporting sharing decisions:** determining which data may be made public, shared internally, sent to partners, or requires special approval.
- **Lifecycle management:** governing how data is created, used, stored, backed up, retained, and destroyed.
- **Supporting compliance:** identifying data falling under laws, industry regulations, or contractual obligations.
- **Architecture design:** guiding the selection of storage regions, systems, cloud services, and data transmission methods.
- **Vendor management:** defining which data may be entrusted to processors and the corresponding protection requirements.
- **Incident response:** helping assess severity when data is accessed, modified, or lost.
- **Raising awareness:** helping staff understand which data requires caution and which channels must be used.

Lack of classification or inconsistent classification can lead to two situations. Sensitive data is under-protected, increasing leakage or compliance risk. Conversely, low-sensitivity data is over-classified, increasing costs, hindering legitimate sharing, and driving users to bypass controls.

## 3. Distinguishing data classification from related concepts

| Concept | Meaning | Example |
|---|---|---|
| Data classification | Determining data's sensitivity/impact level and protection tier | Payroll records are classified as Restricted |
| Data labeling | Applying a label showing classification level or handling instructions | Document header displays the label "Confidential" |
| Data inventory | Inventory of data, datasets, systems, and owners | Inventory of customer records and storage locations |
| Data catalog | Metadata helping find, understand, and use data | Descriptions of tables, fields, sources, and quality |
| Asset classification | Classifying assets broadly, including data, software, devices, services | Production server is rated critical |
| Access control | Specifying who can perform which actions on data | Only HR staff may view payroll records |
| Privacy categorization | Identifying personal data, data types, and privacy impact level | Identity, health, or financial data |
| Data minimization | Collecting and using only data necessary for the purpose | Sending only order ID instead of full customer profile |
| Data retention | Determining retention duration and conditions | Records are retained per approved schedule |

Classification and labeling are closely related but not identical. Classification is the governance decision regarding protection level; labeling is how that decision is communicated for users and systems to recognize. A dataset may be classified in the inventory while exported documents lack labels. Conversely, a label on a document may be outdated if content or intended use changes.

Data classification also does not replace access control. An "Internal" label does not automatically grant access to all employees. Access permissions must still rely on roles, purpose, business need, approval, and the principle of least privilege.

## 4. Data classification principles

### 4.1. Classify by impact and protection needs

Classification levels should reflect consequences if data is disclosed, altered, lost, or unavailable. They should not rely solely on data names or the creator's subjective perception.

### 4.2. Consistent application

Units must use the same definitions and criteria. If the same data type is classified as "Internal" by one department and "Restricted" by another without justification, the organization will struggle to apply controls and aggregate risk.

### 4.3. Owner accountability

The data owner or authorized delegate must decide the classification level based on purpose, value, and obligations. Staff creating data may propose an initial level, but important data must be confirmed by the owner.

### 4.4. Highest level commensurate with content and context

A document may contain multiple data types with different sensitivity levels. If sensitive parts cannot be separated, the document generally needs the highest protection level among its contents. If separable, the organization can create a minimized extract to share at a lower level.

### 4.5. Consider aggregated data and inference capability

Individual data fields may seem low-sensitivity, yet when combined can identify an individual, reveal secrets, or enable inferring important information. The full dataset, linkability, and usage context must be evaluated.

### 4.6. Protection throughout the lifecycle

Classification levels must apply to original data, copies, exports, backups, logs, derived data, and copies stored at vendors. One should not protect data only in the primary system while neglecting downloaded files or copies sent via email.

### 4.7. Review when context changes

Data can change sensitivity when purpose, content, regulations, contractual relationships, or linkability change. Classification requires a review date and update triggers.

## 5. Assessment dimensions when classifying

An effective classification scheme typically evaluates multiple attributes rather than using a single criterion.

### 5.1. Confidentiality

Evaluate consequences if unauthorized parties view or receive the data. Consider:

- Does the data contain trade secrets, personal information, or credentials?
- Would disclosure harm individuals, customers, or the organization?
- Could the data be used for fraud, account takeover, or unfair competition?
- Are there contractual sharing restrictions or confidentiality obligations?

### 5.2. Integrity

Evaluate consequences if data is modified, deleted, or corrupted. For example, altering payment data, control results, or contract records can lead to flawed decisions, financial loss, or disputes.

### 5.3. Availability

Evaluate consequences if data is inaccessible for a required period. Data operating critical services may require priority backup and recovery even if not every field is sensitive regarding confidentiality.

### 5.4. Privacy and impact on individuals

Consider whether data relates to an identified or identifiable individual; data types, number of individuals, potential for harm, processing purpose, recipients, and data subject rights. Specific data categories may carry special requirements under applicable law.

### 5.5. Legal, contractual, and industry obligations

Some data must be protected or retained under laws, industry regulations, contracts, confidentiality commitments, or valid orders. Owners must identify obligation sources and consult legal/compliance when application is unclear.

### 5.6. Business value and trade secrets

Data may carry high value because it supports strategy, business models, pricing, product designs, M&A plans, or R&D activities. Disclosure can cause loss of competitive advantage even if the data is not personal data.

### 5.7. Operational criticality

Evaluate whether data is essential for operating services, making decisions, or recovery. Classification levels may need to reflect confidentiality, integrity, and availability requirements combined.

## 6. Designing a classification scheme

An organization needs a scheme with just enough levels for users to understand and apply. Too few levels may fail to distinguish protection needs; too many levels increase confusion and operational overhead.

### 6.1. Four-level scheme example

The scheme below is illustrative only. Organizations must tailor names, definitions, criteria, and rules to their scale, obligations, and risk appetite.

| Level | Definition | Examples | Handling principles |
|---|---|---|---|
| Public | Authorized for wide release; disclosure causes no significant adverse impact | Approved press releases, public marketing materials, website content | May be shared publicly following content approval process |
| Internal | For internal organizational use; not intended for public release, though leakage typically causes limited impact | Routine internal guides, non-sensitive work schedules, general operational docs | Share only with those having a business need; use organization-approved channels |
| Confidential | Unauthorized disclosure or modification could cause significant impact to individuals, customers, or the organization | Customer records, unpublished financial reports, contracts, HR data | Limit recipients, use appropriate authentication, encrypt in transit/storage per policy, and log sharing |
| Restricted | Data carrying very severe impact if disclosed, altered, or lost; only a tightly restricted group may access | Authentication secrets, cryptographic keys, highly sensitive identity data, unpublished response plans | Approved privileged access, enhanced protection, monitoring, and storage in controlled environments |

### 6.2. Definitions must be sufficiently clear

Each level should describe:

- Impact if disclosed, modified, or lost.
- Groups permitted to access.
- Internal and external sharing rules.
- Storage, transmission, and backup requirements.
- Labeling or marking requirements.
- Handling rules for printing, downloading, or exporting.
- Disposal or declassification procedures.
- Roles authorized to approve exceptions.

Level names matter less than clear definitions and execution rules. An organization may use three, four, or five levels, provided users understand the differences and controls are consistently implemented.

### 6.3. Do not confuse internal schemes with legal labels

Labels like "Public", "Internal", "Confidential", and "Restricted" are internal governance examples. They do not automatically equate to classification labels of government agencies, industry standards, or a specific legal framework. If an organization handles data under a specialized classification regime, it must apply the exact terminology and rules of that regime.

## 7. Data classification process

### Step 1: Identify datasets

Identify data created, collected, received, stored, transmitted, or used in operations. Record dataset name, source, system, format, owner, and purpose.

### Step 2: Identify owner and steward

Designate the person accountable for deciding the classification level and the person managing data day-to-day. For cross-unit or shared data, identify an authoritative owner and coordination mechanism.

### Step 3: Understand content and context

Examine data field types, subject groups, linkability, usage purpose, recipients, and retention period. Do not classify based solely on file names or table names.

### Step 4: Identify applicable obligations

Check legal, contractual, policy, industry regulatory, and confidentiality requirements. If conflicts or ambiguities exist, consult legal/compliance before finalizing.

### Step 5: Assess impact

Evaluate consequences if data is disclosed, altered, lost, or unavailable. Consider record volume, number of individuals, sensitivity level, scope of impact, and recoverability.

### Step 6: Assign classification level

Compare results against definitions in the classification scheme. If data has multiple attributes, select the level meeting the highest protection need per policy. Record rationale for special cases.

### Step 7: Apply labels and metadata

Apply labels to documents, datasets, repositories, or catalogs as appropriate. Store classification level, owner, purpose, assessment date, and review status.

### Step 8: Apply handling rules

Configure access permissions, encryption, sharing channels, logging, retention, and disposal per the assigned level. Ensure rules are enforced across live systems and processes.

### Step 9: Verify and approve

Owner confirms classification level; specialist units review special requirements when needed. For high-risk data, retain rationale and approval decisions.

### Step 10: Review and update

Review on schedule or when purpose, content, laws, contracts, data flows, or impact levels change. Update labels and controls across all relevant copies.

~~~mermaid
flowchart TD
    A[Identify dataset] --> B[Identify owner and purpose]
    B --> C[Check content and obligations]
    C --> D[Assess impact]
    D --> E[Assign classification level]
    E --> F[Apply labels and metadata]
    F --> G[Apply handling rules]
    G --> H[Verify and approve]
    H --> I[Review upon changes]
    I --> E
~~~

## 8. Classification by dataset and by data field

Organizations can classify at multiple levels:

- **Dataset:** the entire set of records or data table receives one overarching level.
- **Document:** files or records carry classification labels.
- **Data field:** individual columns or attributes carry distinct sensitivity levels.
- **Record:** a specific data object may carry varying attributes.
- **Repository/system:** an environment containing multiple datasets applies baseline controls.

### 8.1. Dataset-level classification

Suitable when data within the set has relatively uniform sensitivity and shared purpose. For example, a public product catalog can be managed under one shared level.

### 8.2. Field-level classification

Suitable when a table contains diverse data types. For example, a customer table has customer ID, name, email, address, transaction history, and support notes. Each field may create different impact levels; when combined, the dataset may require higher protection.

### 8.3. Document-level classification

A document may contain public sections, internal sections, and confidential appendices. If content cannot be separated, apply the highest appropriate level. If a public version can be produced with sensitive content removed, the new version must be reviewed and approved before sharing.

### 8.4. System classification does not replace data classification

A system may hold multiple datasets at different levels. Rating a system at a high protection tier helps define baseline controls, but does not eliminate the need to classify individual datasets to manage permissions, exports, and sharing.

## 9. Structured, unstructured, and derived data

Data exists in many forms. Classification processes must cover both easily identifiable forms and harder-to-manage forms.

| Data form | Examples | Key considerations |
|---|---|---|
| Structured | Database tables, transaction records, columnar spreadsheets | Data fields can be classified individually |
| Unstructured | Emails, documents, PDFs, presentations, images, audio recordings | Content may contain multiple data types and inconsistent labels |
| Semi-structured | JSON, XML, logs, events, API payloads | Dynamic fields or embedded data may be overlooked |
| Derived data | Reports, scores, aggregated profiles, analytical models | May expose sensitive information from source data |
| Metadata | File names, timestamps, creators, locations, identifiers | Metadata itself can reveal activities or individuals |
| Backup data | Snapshots, backups, offline archives | Typically contains full copies of source data |
| Log data | Access, application, security, and audit logs | May contain identifiers, tokens, addresses, and sensitive content |
| Test data | Production data copies or synthetic data | Risks containing live data if not properly anonymized |

### 9.1. Derived data

Reports or aggregated data do not automatically carry a lower level than source data. For example, a report showing customer counts by group may be less sensitive than individual profiles. However, if groups are too small or can be combined with other sources to identify individuals, the report may still carry privacy risk.

### 9.2. Log and telemetry data

Technical logs may contain usernames, IP addresses, session IDs, tokens, URLs, request payloads, or business data. Avoid logging authentication secrets or unnecessary personal data. When classifying logs, consider monitoring purpose, retention period, access permissions, and ability to use logs to reconstruct activities.

### 9.3. Test data

Using copies of production data in test environments can widen user access and lower control rigor. Prioritize synthetic or properly anonymized data. If live data is still required, apply corresponding classification and controls while limiting duration, users, and export capabilities.

## 10. Labeling and communicating classification levels

Labeling helps users recognize classification levels and handling requirements. Labels can appear in documents, content management systems, metadata, object names, or automated handling policies.

### 10.1. Labeling formats

- Classification lines in document headers or footers.
- Attribute tags in document management systems.
- Metadata in data catalogs or data warehouses.
- Labels in email or collaboration platforms.
- Tags in object storage, databases, or cloud platforms.
- Warnings when downloading, sharing, or printing documents.
- Automated labels based on pattern matching, keywords, or rules.

### 10.2. Labels must be easy to understand

Labels should state the classification level, handling instructions, or both. Example:

~~~text
CLASSIFICATION: CONFIDENTIAL
OWNER: Human Resources Department
SHARING: Authorized personnel with business need only
~~~

This is an illustrative example. Unnecessary sensitive details or personal contact points should not be placed on public labels.

### 10.3. Handling unlabeled data

Unlabeled data should not be assumed public by default. Organizations need interim rules, such as restricting external sharing until the owner determines the classification level. This rule must be clearly communicated without locking all data indefinitely.

### 10.4. Checking for outdated labels

When content is updated, extracted, or combined, old labels may no longer fit. Systems need reminders to review, label inheritance mechanisms, or confirmation prompts when data changes significantly.

## 11. Handling rules by classification level

Classification only adds value when translated into action. Organizations need to build a handling matrix for each level.

### 11.1. Illustrative control matrix

| Control | Public | Internal | Confidential | Restricted |
|---|---|---|---|---|
| Access | Per publication process | Employees with business need | Role-based approved users | Very limited group, explicit approval |
| Authentication | Per service requirement | Organizational authentication | MFA where risk-appropriate | MFA and privileged access controls where applicable |
| External sharing | Allowed after publication approval | Requires owner permission | Approval and recipient/channel verification | Only via specially approved mechanisms |
| Transmission | Organization-approved channels | Appropriate internal channels | Protected channels, encrypted per policy | Enhanced protected channels and methods |
| Storage | Public or appropriate repository | Managed organizational repository | Access-controlled and encrypted repository as required | Dedicated repository, restricted permissions, and enhanced monitoring |
| Download/print | Per publication process | Per business need | Restricted and logged when needed | Only with approval and protection measures |
| Logging | Per operational need | Appropriate access logging | Access and sharing logging | Tight monitoring, log protection, and review |
| Retention | Per publication schedule | Per policy | Per obligations and retention schedule | Strict periods, periodic review |
| Disposal | Remove from public channels when expired | Delete per procedure | Secure deletion per storage media | Verified deletion, handling copies, and evidence |

The matrix should be tailored to architecture, data types, system capabilities, and applicable obligations. Not every level requires distinct technology; what matters is that controls achieve objectives and produce evidence.

### 11.2. Access control

Apply need-to-know and least privilege principles. Access rights must tie to roles, purposes, and timeframes; higher-tier data requires appropriate approval, periodic review, and revocation when no longer needed. Classification labels should not serve as automated access-granting mechanisms without identity and context checks.

### 11.3. Encryption and key management

Classification levels may dictate encryption requirements in transit, at rest, and key management practices. Define who can access keys, and how keys are rotated, revoked, and recovered. Encryption does not replace permission management and endpoint controls.

### 11.4. Data sharing and transmission

Before sharing, identify the recipient, purpose, data scope, basis, channel, duration, and security conditions. For Confidential or Restricted data, verify recipient authority and approvals. Minimize, mask, or create extracts to share only what is necessary.

### 11.5. Backup and recovery

Backups generally inherit the classification level of source data. Control access, encryption, management domain, retention periods, and deletion capability per policy. If source data is downgraded or deleted, address how backups are handled and when they reach end-of-life.

### 11.6. Printing, screenshots, and endpoints

Printing or taking screenshots can create unmanaged copies. For sensitive data, restrict printers, devices, local storage, personal cloud syncing, and sharing via unapproved apps.

## 12. Personal data and data with special requirements

Personal data must be separately identified to apply obligations regarding purpose, processing basis, transparency, subject rights, and data protection under applicable law. Not all personal data carries the same impact; nor is all sensitive data personal data.

### 12.1. Personal data

Information relating to an identified or identifiable individual may fall under personal data scope under applicable law. Examples include name, contact details, identifiers, account details, location data, or transaction data when linkable to an individual.

### 12.2. Sensitive personal data

Some legal frameworks define sensitive personal data categories or special protection requirements. Exact scope and conditions must be determined by legal/privacy per current regulations. One should not assume an internal list covers all legally defined sensitive categories.

### 12.3. Financial, health, and identity data

These data types often carry significant impact if disclosed or misused. Organizations should examine data types, scale, linkability, affected groups, and sector obligations to set protection levels.

### 12.4. Trade secrets and authentication credentials

Source code, strategies, pricing, secret keys, tokens, and credentials may not be personal data yet still require strict protection. An exposed administrative key can cause greater impact than exposing a routine business document.

### 12.5. Anonymized and pseudonymized data

Anonymization aims to render individuals unidentifiable by reasonable means in the applicable context. Pseudonymization replaces direct identifiers with codes or substitutes, yet can still be re-linked if supplementary information remains. The two concepts are not identical.

Data should not be automatically downgraded simply because names or direct IDs were removed. Evaluate re-identification risk, auxiliary data, group size, and linkage techniques.

## 13. Data classification in cloud environments and third-party services

When data is stored or processed externally, the organization must ensure classification levels are communicated to the vendor and translated into contractual requirements, configurations, and evidence.

Questions to consider:

- Does the vendor know the classification level and required handling?
- In which regions, accounts, or environments is data stored?
- Which vendor staff and subprocessors can access which data?
- Are tenant isolation and appropriate key management mechanisms in place?
- Is data used for other purposes such as analytics or training?
- Do backups, logs, and support data inherit the classification level?
- Can data be exported, returned, and deleted upon termination?
- Do assurance reports cover the right services and required control levels?

A contract stating "the vendor protects data per industry standards" is insufficient to prove appropriate protection. Specify concrete requirements, party responsibilities, reporting scope, and operational evidence.

## 14. Classification and sharing data with other parties

Data sharing must rely on valid purposes, appropriate recipients, and minimum necessary data. Classification helps determine sharing conditions but does not automatically create a legal basis or sharing authority.

### 14.1. Before sharing

- Identify owner and approver.
- Identify recipients and their roles.
- Clarify purpose, scope, duration, and sharing basis.
- Check classification level and legal/contractual obligations.
- Minimize unnecessary data fields.
- Select transmission channel and protection measures.
- Define evidence retention and permission revocation requirements.

### 14.2. Internal sharing

Not all employees need access to all internal data. Base access on roles, duties, and business need. When employees change roles or leave the organization, permissions must be reviewed and revoked.

### 14.3. External sharing

For Confidential or Restricted data, verify recipient, authority, confidentiality clauses, transmission method, and usage limits. If data contains personal information, consider controller/processor roles, purpose, basis, and related obligations.

### 14.4. Creating appropriate datasets for sharing

Extracts, aggregations, or masking of sensitive fields can be created rather than sharing entire datasets. The new dataset must be re-evaluated because combined data or metadata may still disclose information. Maintain linkage between source and shared versions when traceability is needed.

## 15. Retention, downgrading, and disposal of data

Classification level relates to retention and disposal methods, but does not independently dictate retention duration. Duration must be based on purpose, legal obligations, contracts, business requirements, and approved policies.

### 15.1. Retention

Record duration, basis, and owner. Data past its purpose should be reviewed for deletion, anonymization, or retention under remaining active obligations. Do not retain data indefinitely simply because storage is inexpensive.

### 15.2. Downgrading classification

Data can be downgraded when content, purpose, or impact changes, subject to owner evaluation and approval. For instance, an unpublished financial report may be downgraded after official publication if no other sensitive content remains.

Data should not be downgraded merely because it is old. Historical data can still be sensitive or hold investigative, legal, and business value.

### 15.3. Disposal

Disposal must suit storage media and sensitivity levels. Methods may include secure deletion, physical media destruction, cryptographic erasure, or handling copies per procedure. Account for backups, vendor-hosted copies, peripheral devices, and exported data.

### 15.4. Disposal evidence

For important data, retain evidence of scope, method, timestamp, executor, and confirmation. Do not store the disposed data's content inside the disposal record itself; retain only information sufficient to prove the process occurred.

## 16. Classification automation and its limitations

Organizations can use tools to detect data patterns, suggest labels, and enforce rules. Automation increases coverage but does not replace owner accountability.

### 16.1. Automation techniques

- Pattern recognition such as ID numbers, emails, accounts, or payment data.
- Detection of sensitive keywords, phrases, or document templates.
- Analysis of metadata, location, and data generation source.
- Applying labels by repository type or workflow.
- Alerting when users share externally or download.
- Blocking or requiring approval when data breaches policy.
- Detecting unlabeled data or inconsistent labels.

### 16.2. Errors and context

A numeric pattern might be an order ID rather than a national ID. A document containing the word "confidential" might be describing a public procedure. Tools may miss data inside images, compressed archives, different languages, or encrypted files.

Therefore, evaluate accuracy, false positive and false negative rates, training datasets, support scope, and handling mechanisms when tools are uncertain. For high-impact data, confirmation by an authorized person is required.

### 16.3. Controlling models and tools

Automated rules must be tested, version-controlled, and reviewed when the classification scheme changes. Logs must capture automatically assigned labels, who modified labels, and reasons. A tool should not autonomously alter classification levels of critical data without oversight.

## 17. Roles and responsibilities

| Role | Responsibilities |
|---|---|
| Data Owner | Decides and approves classification levels, purposes, access permissions, and exceptions |
| Data Steward / Data Manager | Maintains metadata, labels, quality, and scheduled reviews |
| Data Creator | Assigns initial level per guidelines and reports when content changes |
| Data User | Complies with access, sharing, storage, and disposal rules |
| Information Security | Develops protection criteria, technical controls, monitoring, and assessment support |
| Privacy / Legal / Compliance | Identifies legal obligations, personal data, and sector requirements |
| IT / Data Platform | Implements labels, permissions, encryption, storage, backups, and logs |
| Vendor Management | Translates classification requirements into clauses and monitors processors |
| Risk Management | Links classification levels to the risk register, appetite, and remediation priorities |
| Internal Audit | Independently assesses completeness and effectiveness of classification processes |

One person may cover multiple roles in small organizations, provided decision authority and execution are clear. Data users must not independently downgrade classifications for sharing convenience.

## 18. Records and evidence to retain

To demonstrate classification is justified and maintained, organizations should retain:

- Approved classification policy and scheme.
- Data inventory and dataset identifiers.
- Owners, purposes, and storage systems.
- Rationale for sensitivity and impact assessments.
- Relevant legal, contractual, or standard obligations.
- Assigned labels and metadata.
- Handling rule matrix per classification level.
- Approvals for sharing, exceptions, and downgrades.
- Review outcomes and change history.
- Evidence of access, encryption, sharing, and disposal controls.
- Quality check or automated classification results.
- User training and communication records.

Records must show source, update date, verifier, and version. Sensitive data should not be copied into governance records if reference IDs or metadata suffice.

## 19. Metrics for tracking classification effectiveness

Metrics help organizations evaluate coverage, quality, and enforceability of the classification scheme.

| Metric | Meaning | Notes |
|---|---|---|
| Percentage of critical datasets with an owner | Clarity of accountability | Owner must be active and hold authority |
| Percentage of datasets classified | Coverage | Distinguish unclassified from unverified |
| Percentage of data with accurate labels | System adoption | Check whether labels reflect current content |
| Number of mis-tiered sharing incidents | Handling rule effectiveness | Analyze root causes and sharing channels |
| Number of active exceptions | Scale of accepted risk | Track approver and expiration date |
| On-time review rate | Classification maintenance | Check review substance, not just update dates |
| Percentage of repositories with tier-appropriate controls | Technical implementation | Reconcile configurations with actual permissions |
| Copies of sensitive data outside managed repositories | Copy leakage extent | Combine endpoint, email, and cloud detection |
| Percentage of expired data disposed | Retention and disposal effectiveness | Check copies and subprocessors too |
| Rate of automated classification alerts confirmed accurate | Automation quality | Analyze false positives and false negatives |

Each metric needs a definition, data source, measurement period, owner, and action threshold. High classification coverage does not automatically prove data is well protected; verify whether labels translate into actual controls and behaviors.

## 20. Practical example: Classifying customer data

A retail enterprise stores customer information in a CRM system. The dataset includes customer ID, name, email, phone number, shipping address, order history, support notes, and payment tokens from a payment gateway.

### 20.1. Identification and owners

The business owner is Customer Care; the data management team maintains metadata; IT operates CRM; information security defines protection requirements; legal/privacy evaluates personal data obligations.

### 20.2. Content assessment

Name, email, phone number, and address can identify customers. Order history may reveal shopping habits. Support notes may contain unexpected user-provided sensitive information. Payment tokens may not be full card numbers yet still require checking linkability and contractual obligations.

### 20.3. Illustrative classification

| Component | Illustrative level | Rationale |
|---|---|---|
| Customer ID | Confidential | Can be linked to individual profiles in CRM |
| Name and contact details | Confidential | Can identify and contact individuals |
| Shipping address | Confidential | Reveals location and contact details |
| Order history | Confidential | May reveal shopping behaviors |
| Support notes | Confidential or Restricted depending on content | May unexpectedly contain highly sensitive information |
| Sufficiently large aggregate statistics | May be Internal or Public after review | Depends on re-identification risk and publication purpose |

Final levels must follow the organization's approved scheme and applicable law. The table illustrates reasoning only, not legal conclusions for all businesses.

### 20.4. Handling rules

- Only staff with a job need may access customer profiles.
- Bulk export rights must be restricted and monitored.
- Data transmitted to vendors must have purpose, contracts, and proper safeguards.
- Exported files must retain labels and be stored in managed repositories.
- Test data prioritizes synthetic or properly anonymized data.
- Support notes require guidelines against collecting credentials or unnecessary data.
- Data past its purpose is handled per retention schedules and applicable obligations.

### 20.5. Changes and review

If the business wants to use order history for new marketing analytics, it must re-evaluate purpose, data scope, access rights, processing basis, and recipients. If data is aggregated, re-identification potential must be assessed before downgrading or publishing.

## 21. Common mistakes

- **Labeling without rules:** users do not know how to store, share, or dispose of data.
- **Classifying by file name:** ignoring content, context, and embedded data.
- **Considering only confidentiality:** ignoring integrity, availability, privacy, and retention obligations.
- **Too many classification levels:** users struggle to distinguish and label inconsistently.
- **Too few classification levels:** fails to reflect differences in impact and controls.
- **Assuming Internal means everyone can view:** ignoring business need and least privilege.
- **Treating unlabeled data as public:** creating protection gaps.
- **Overlooking copies and derived data:** protecting only source repositories without controlling exports, logs, and backups.
- **Downgrading because data is old:** overlooking historical, legal, or investigative value.
- **Confusing pseudonymization with anonymization:** underestimating re-identification risk.
- **Letting tools decide entirely:** failing to manage errors and context.
- **Failing to link with vendors:** data is classified yet processor clauses and controls do not reflect protection levels.
- **Not reviewing when purpose changes:** continuing to use old labels for new activities.
- **No owner:** no one is accountable for resolving disputes or approving exceptions.

## 22. Self-check exercise

**Scenario:** An organization stores data in a shared analytics warehouse. The warehouse holds transaction data, customer contact info, access logs, unpublished revenue reports, and group-aggregated data. Multiple business units have read access; an analytics team can export data to files for offline work. A cloud vendor manages infrastructure and a subprocessor supports monitoring.

Complete the following tasks:

1. Identify datasets and fields needing separate classification.
2. Propose classification levels under a clearly defined scheme and explain impact if disclosed, altered, or lost.
3. Identify copies, logs, exported files, and derived data needing inheritance or re-evaluation.
4. Design an access matrix and sharing rules for business units, analytics teams, and vendors.
5. Identify evidence needed to prove classification levels and controls are applied.
6. Propose review triggers when analytics purposes or vendors change.

A strong solution identifies unpublished revenue reports and customer details as data requiring protection; recognizes logs may contain identifiers or sensitive technical info; and permits downgrading aggregated data only after evaluating re-identification risk. Offline export permissions must be restricted, logged, and protected per classification level. Vendors and subprocessors must be assessed based on accessible data, processing locations, administrative permissions, and contractual obligations. When purposes, data fields, or the supply chain change, the owner must review classifications and controls.

## Conclusion

Data classification helps organizations determine the protection level data requires based on sensitivity, impact, purpose, and applicable obligations. An effective program requires an understandable scheme, clear owners, consistent evaluation procedures, and handling rules tied to each level. Classification must cover source data, copies, derived data, logs, backups, and vendor-processed data; and be reviewed when content or context changes. When labels translate into verifiable access, sharing, storage, retention, and disposal controls, the organization establishes a stronger foundation for data governance and information security risk management.
