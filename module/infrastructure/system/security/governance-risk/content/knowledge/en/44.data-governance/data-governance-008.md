# Data Sharing Governance

Within the **Data governance** chapter, data sharing governance is the set of principles, roles, processes, agreements, and controls that help organizations decide which data is shared, with whom, for what purpose, within what scope, by which method, and for how long. This activity applies to both internal sharing across units and external sharing with customers, partners, vendors, competent authorities, or data processors.

In the **SECURITY_GOVERNANCE_RISK** module, data sharing must be managed concurrently across business value, privacy, information security, legal obligations, and third-party risk. A valid sharing request must have a clear purpose, appropriate basis, owner approval, minimum necessary data, verified recipient, secure transmission channel, and monitoring mechanism. Simply sending a file or opening an API proves data moved; it does not prove sharing was authorized or properly governed.

## 1. What is data sharing governance?

**Data sharing governance** is how an organization controls providing data to another party or another internal unit, from the emergence of need until access terminates and data is retained, returned, or deleted per requirements.

A data sharing governance program must answer:
- Which data is shared and who owns or is accountable for it?
- What business purpose requires the data?
- What legal, contractual, or policy basis permits sharing?
- Does the recipient have the right identity, role, and authority?
- What is the minimum data required to achieve the purpose?
- Does it contain personal data, trade secrets, sensitive data, or credentials?
- Through which channel is data transmitted, where is it stored, and who can access it?
- To what extent may the recipient use, combine, retain, or onward-share the data?
- Who monitors usage and handles discrepancies?
- When does sharing permission expire and how is data handled afterward?

Data sharing governance goes beyond access control. It covers purpose validity, data quality, usage limits, recipient accountability, duration, evidence, and revocability.

## 2. Why govern data sharing?

Data sharing can improve coordination, analytics, service delivery, reporting, and decision-making. However, once data leaves a system or unit boundary, the organization loses part of its direct control.

Good governance helps:
1. Ensure data is shared solely for approved purposes.
2. Reduce risks of over-scoped disclosure or sending to wrong recipients.
3. Protect personal data, trade secrets, and sensitive information.
4. Clarify duties of providers, recipients, and processors.
5. Curb unauthorized reuse, combination, or onward sharing.
6. Manage vendor, partner, and downstream processor risks.
7. Maintain traceability, investigation capability, and compliance proof.
8. Ensure shared data is current, accurate, and fit for purpose.
9. Control retention periods, return, deletion, and permission revocation.
10. Build a foundation for secure data exchange and long-term collaboration.

Without governance, data may be sent via personal email, unapproved repositories, shared accounts, or unrestricted APIs. Even without an incident, the organization may fail to prove who received data, how it was used, and when usage ended.

## 3. Scope of data sharing

Data sharing occurs in many scenarios, not just when sending files to an external company.

### 3.1. Internal sharing

Examples:
- Sales providing customer info to customer support.
- HR sharing employee data with payroll.
- Security providing logs to SOC or investigation teams.
- Analytics teams using de-identified transaction data.
- Subsidiaries receiving data from parent companies in shared workflows.

Internal sharing still requires controlling purpose, access permissions, segregation of duties, and usage limits. Two units belonging to the same legal entity does not mean every employee may access all data.

### 3.2. External sharing

Examples:
- Providing data to service-processing vendors.
- Sharing data with integration or distribution partners.
- Sending reports to customers or competent authorities.
- Providing data to auditors or consultants.
- Exchanging data with financial, insurance, or payment partners.

External sharing typically requires additional review of contracts, legal standing, processing locations, subcontractors, data transfers, and audit rights.

### 3.3. Sharing via systems and interfaces

Data can be shared via:
- APIs and system integrations.
- Managed SFTP or file exchange portals.
- Data warehouses, data lakes, or shared databases.
- Document sharing platforms.
- Remotely accessible dashboards or reports.
- Event streams, message brokers, or webhooks.
- Federated queries or shared analytics environments.

For automated flows, also govern machine accounts, API keys, service permissions, logs, rate limits, schemas, versions, and revocation procedures.

## 4. Data sharing governance principles

A data sharing policy should rest on these principles:

- **Defined purpose:** data is shared strictly for stated and approved purposes.
- **Minimum necessary:** supply only necessary fields, record counts, and access duration.
- **Classify before sharing:** identify sensitivity, obligations, and processing limits.
- **Owner accountability:** an authorized party approves content and scope.
- **Verified recipient:** verify legal entity, unit, contact person, account, and role.
- **Risk-based protection:** select technical and organizational safeguards matching sensitivity.
- **Usage restrictions:** regulate retention, copying, combining, publication, and forwarding.
- **Traceable:** log requests, approvals, deliveries, access, and modifications.
- **Continuous monitoring:** inspect sharing and respond when conditions change.
- **Controlled termination:** revoke access, return or delete data, and retain evidence.
- **Transparency and fairness:** do not conceal purposes or use data beyond communicated terms.
- **Fit quality:** shared data must have clear source, timestamp, definitions, and limitations.

These principles must translate into concrete processes and controls. Stating "share data securely" is insufficient without defining approvers, channels, durations, and verification methods.

## 5. Classifying data before sharing

Data classification determines protection levels and sharing conditions. Organizations must use approved taxonomies while checking obligations tied to each data category.

An illustrative model:

| Classification tier | Characteristics | Examples | Sharing guidance |
|---|---|---|---|
| Public | Authorized for wide release | Published product info, public reports | Shareable after accuracy and publication checks |
| Internal | For internal operations | Operational procedures, internal directories | Share only with personnel having a job need |
| Confidential | Disclosure may cause harm | Contracts, business data, sensitive internal reports | Requires approval, recipient verification, and transit/storage protection |
| Restricted | Severe impact or special obligations | Sensitive personal data, credentials, secret keys, payment data | Tightly restricted sharing, enhanced controls, and full logging |

Level names and counts must follow organizational policy. Data may simultaneously span multiple groups—for instance, customer data can be both personal data and contractually confidential information.

Distinguish public data from de-identified data. Data stripped of names or direct IDs may still identify an individual when combined with other sources. Therefore, anonymization, pseudonymization, or aggregation techniques must be assessed for re-identification risk and intended use.

## 6. Roles and responsibilities

Data sharing requires clear division among owners, requesters, approvers, operators, and recipients.

| Role | Responsibilities |
|---|---|
| Data owner | Decides purpose, scope, and sharing conditions within authority |
| Data steward | Maintains definitions, classifications, quality, and metadata |
| Data custodian / IT owner | Operates repositories, permissions, transmission, and storage |
| Requester | States business need, purpose, recipient, data, and duration |
| Business owner | Validates business need and value |
| Security | Assesses security controls, transmission channels, and technical risks |
| Privacy / Data protection | Evaluates personal data, processing roles, and subject rights |
| Legal / Compliance | Verifies basis, obligations, contracts, and usage limits |
| Data recipient | Uses data per purpose, protects, and handles per agreement |
| Third-party risk function | Performs due diligence on recipients and subcontractors |
| Internal audit | Independently assesses program design and effectiveness |

The data owner is not necessarily the system administrator. The data owner decides usage and sharing within authority; the custodian runs technical safeguards. Avoid letting requesters self-approve access to sensitive data where policy requires separation.

## 7. Defining sharing purpose and basis

Purposes must be specific, lawful, and proportionate to data types. Descriptions like "for business operations", "analytics", or "operational support" are usually too broad without detailing concrete activities.

A request should capture:
- Desired business outcome.
- Specific activity requiring data.
- Users or user groups.
- Data subjects and data types.
- Scope of records and fields.
- Usage frequency and duration.
- Legal, contractual, or policy basis.
- Whether consent, notice, or other mechanisms are needed per requirements.
- Whether data will be processed for new purposes or combined with other sources.
- Termination conditions and post-completion data handling.

Sharing basis must be verified by legal entity, role, data category, jurisdiction, and activity. Never assume a commercial contract automatically permits every data usage form. For personal data or specially regulated data, verify party roles, purposes, processing conditions, and applicable obligations under current rules.

## 8. Assessing necessity and data minimization

Before sharing, prove requested data is necessary to achieve the purpose. Where aggregated, pseudonymized, or less-sensitive field sets work, pursue those options.

Minimization process:
1. List requested data fields.
2. Map each field to a specific usage purpose.
3. Drop unnecessary fields.
4. Reduce granularity or aggregate where suitable.
5. Limit record counts and timeframes.
6. Assess re-identification risk when combining data.
7. Define handling for missing or bad data.
8. Log decisions and approvers.

For example, a partner analyzing purchasing trends may need only customer segment codes, product categories, transaction month, and aggregated values. They likely do not need names, phone numbers, addresses, or payment details. Sending full individual profiles elevates risk without adding necessary value.

## 9. Risk assessment prior to sharing

Assessment rigor should match sensitivity, scale, purpose, and recipient. Public data sharing may need only content review; sharing personal or confidential data with vendors requires deeper due diligence.

Risk domains:
- **Confidentiality:** unauthorized parties viewing or obtaining data.
- **Integrity:** data altered, replaced, or misinterpreted.
- **Availability:** legitimate users unable to access data when needed.
- **Privacy:** data processed beyond purpose or valid rights.
- **Legal and contractual:** sharing failing obligations or terms.
- **Third-party:** recipients or subcontractors lacking proper controls.
- **Transfer and location:** data stored or accessed in unapproved locations.
- **Re-identification:** de-identified data combined to identify individuals.
- **Misuse and onward sharing:** recipients reusing or forwarding beyond scope.
- **Retention:** data persisting longer than necessary.
- **Operational:** schema mismatches, bad data, or broken feeds disrupting systems.
- **Concentration:** multiple data flows relying on one platform or recipient.

Assessments should document scenarios, assets, impact, likelihood, existing controls, residual risk, owner, and decisions. High-risk sharing may require a privacy impact assessment or specialized review per organizational procedures and applicable rules.

## 10. Data sharing request approval workflow

A standard workflow may include:

~~~mermaid
flowchart TD
    A["Submit sharing request"] --> B["Define purpose and basis"]
    B --> C["Classify data and recipient"]
    C --> D["Minimize and assess risk"]
    D --> E["Security, Privacy, Legal review"]
    E --> F{"Eligible?"}
    F -->|Yes| G["Data owner approval"]
    F -->|No| H["Request revision or reject"]
    G --> I["Execute agreements and configure controls"]
    I --> J["Transmit data and verify receipt"]
    J --> K["Monitor, review, and terminate access"]
    H --> L["Close request, log reason"]
~~~

### Step 1: Intake request

Requests must specify requester, unit, purpose, data owner, recipient, data, method, duration, and proposed basis.

### Step 2: Verify recipient

Verify legal name, domain, contact individual, accounts, organization, and role. For external parties, check contractual relationships and authorized representatives.

### Step 3: Classify and minimize

Data steward or owner determines classification, fields, and minimum scope. Document removed or transformed fields.

### Step 4: Review basis and risks

Legal/Compliance, Privacy, and Security examine obligations, contracts, purpose, locations, methods, risks, and safeguards.

### Step 5: Approve

Data owner or authorized tier approves, rejects, or requests adjustments. Decisions must state conditions, scope, duration, and accountable parties.

### Step 6: Execute agreements

When required, sign a Data Sharing Agreement, Data Processing Agreement, or relevant addendum before transferring data.

### Step 7: Configure controls

Set permissions, encryption, transmission channels, watermarks, DLP, logging, download limits, and expiration dates.

### Step 8: Transmit and verify

Send data via approved channels; verify recipient, record count, integrity, and receipt confirmation.

### Step 9: Monitor and review

Track access, usage, incidents, recipient changes, subprocessors, and expiration dates.

### Step 10: Terminate

Revoke access, handle copies, demand return or deletion where suitable, confirm completion, and archive records.

## 11. Data Sharing Agreements and related agreements

A **Data Sharing Agreement (DSA)** sets conditions for parties sharing and using data. A DSA can stand alone or form part of a master contract.

Contents to consider:
- Identities and roles of parties.
- Purpose and scope of sharing.
- Data types, fields, and involved data subjects.
- Basis and processing conditions.
- Exchange methods, frequency, and formats.
- Security measures and access controls.
- Rights to use, combine, copy, and publish.
- Onward sharing and subcontractor restrictions.
- Processing and transfer locations.
- Quality, updates, and handling erroneous data.
- Retention periods, return, and deletion.
- Incident notification and investigation cooperation.
- Audit rights, evidence delivery, and remediation.
- Liability, limitations, and dispute resolution mechanisms.
- Effective date, renewal, amendment, and termination.

Distinguish:
- **DSA:** conditions for sharing and using data between parties.
- **Data Processing Agreement (DPA):** delineates roles and duties when one party processes data on another's behalf, per applicable requirements.
- **NDA:** confidentiality duty; typically lacks full detail on purpose, scope, processing rights, and data lifecycle.
- **SLA:** service levels and operational metrics; may supplement but not replace data governance clauses.

A standalone NDA rarely suffices to govern complex data flows. Agreements must reflect actual roles and activities of each party.

## 12. Technical controls for data sharing

Select measures by data classification, exchange method, risk, and recipient capabilities.

### 12.1. Authentication and authorization

- Authenticate receiving users and systems.
- Require MFA for accounts accessing sensitive data.
- Apply least privilege and role separation.
- Use dedicated service accounts for automated flows.
- Restrict IPs, networks, or workload identities where suitable.
- Set expiration dates on permissions and tokens.
- Review permissions periodically and upon staff changes.

### 12.2. Encryption and key protection

- Encrypt data in transit across networks.
- Encrypt data at rest if classification requires.
- Manage keys in approved systems.
- Separate key administration from data administration permissions.
- Rotate and revoke keys and secrets per policy.
- Never transmit decryption keys over the same channel as encrypted data.

### 12.3. DLP and content control

- Detect sensitive data fields.
- Alert or block transfers to unapproved domains.
- Restrict downloads, copying, or printing where appropriate.
- Apply watermarks and classification labels.
- Scan attachments and check for malware.
- Control clipboards or device syncing if needed.

### 12.4. APIs and integrations

- Authenticate clients and enforce scoped permissions.
- Use TLS and manage certificates.
- Validate schemas, data types, and inputs.
- Enforce rate limits, quotas, and payload size caps.
- Log necessary metadata without exposing sensitive data.
- Manage API versions and changes.
- Detect anomalous access and revoke credentials.

### 12.5. Files and shared repositories

- Use approved repositories or exchange portals.
- Restrict to named recipients rather than public links.
- Set expiration dates and download limits.
- Scan for malware and check file formats.
- Record checksums when integrity verification is needed.
- Remove sharing permissions upon completion.
- Avoid storing sensitive data on unmanaged personal devices.

## 13. Organizational and process controls

Technical controls require backing by processes and accountability.

Organizational measures:
- Approved and communicated data sharing policy.
- Maintained data inventory, data owners, and classifications.
- Standardized request forms and DSA/DPA templates.
- Risk-tiered legal, privacy, and security reviews.
- Staff training on approved sharing channels.
- Exception approval and change management workflows.
- Periodic reviews of recipients and permissions.
- Procedures for complaints, access requests, and incidents.
- Compliance checks on recipients and subprocessors.
- Archiving records of decisions, transfers, and termination.

Do not rely on staff memory or verbal instructions. Recurring sharing flows should be standardized, automated, and tied to an owner.

## 14. Sharing with vendors and data processors

When sharing with vendors, assess them as third parties capable of accessing or processing data. Due diligence depth depends on data, permissions, services, and criticality.

Examine:
- Legal standing and service delivery capability.
- Recipient's role in processing activities.
- Systems, locations, and staff able to access data.
- IAM, encryption, logging, and endpoint protection controls.
- Subcontractors and onward processors.
- Assurance reports, certifications, and exceptions.
- Incident notification timelines.
- Audit rights and evidence delivery.
- Retention, return, deletion, and deletion confirmation.
- Transition or service termination feasibility.

Distinguish roles by actual operations. One vendor may process data strictly on your instructions; another partner may independently determine usage purposes and means. Legal roles and duties must reflect applicable laws and contracts, not merely contract titles.

## 15. Sharing with subcontractors and onward sharing

If recipients are permitted to engage subprocessors or forward data, define strict conditions. Initial sharing must not automatically grant unrestricted downstream sharing rights.

Specify:
- Whether subcontracting is allowed.
- Whether prior approval or prior notice is required.
- Roster of downstream processors and roles.
- Data, purpose, and locations each party can access.
- Security and data protection obligations that must flow down.
- Monitoring and evidence delivery mechanisms.
- Rights to object or demand replacement.
- Liability when subcontractors breach obligations.
- Handling data and access upon changes.

Recipients must notify upon supply chain changes per agreement. Organizations must assess impacts before permitting material changes, especially involving sensitive data, personal data, or critical services.

## 16. Cross-border data transfers and processing locations

A sharing flow may involve sending, receiving, storage, backup, and remote access locations. Map all locations rather than recording only the contracting vendor's country.

Questions:
- In which countries or regions is data stored?
- From where can staff access data remotely?
- Do backups, logs, telemetry, and copies reside elsewhere?
- Do subcontractors process data in other locations?
- Are there data localization or transfer restrictions?
- Are specific mechanisms, assessments, or notices required under applicable law?
- Can regional restrictions, encryption, or minimization reduce risk?

Do not assume servers located in one country mean all data is processed exclusively there. Check operational flows and actual access paths. Cross-border transfer obligations vary by data category, role, legal entity, and regulations; Legal/Privacy must verify before deployment.

## 17. Quality and integrity of shared data

Inaccurate, stale, or context-lacking data can cause flawed decisions, disputes, or user harm. Sharing governance must establish data quality and fix responsibilities.

Quality dimensions:
- **Accuracy:** data reflects reality.
- **Completeness:** required fields and records are present.
- **Timeliness:** updated on time.
- **Consistency:** definitions and values align across sources.
- **Validity:** conforms to formats and rules.
- **Uniqueness:** limits duplicate records.
- **Lineage:** traces origin and transformations.

When sharing, accompany with:
- Data dictionary or schema.
- Field definitions and value codes.
- Extraction timestamp and data period.
- Filtering, cleansing, or aggregation rules.
- Limitations, assumptions, and quality caveats.
- Data version and error handling workflow.

Specify which party fixes source data, which notifies errors, and how datasets are re-issued. If data is transformed or aggregated, record methodology to explain outputs.

## 18. Monitoring data use after sharing

Initial approval does not replace ongoing monitoring. Organizations must verify usage stays aligned with agreed purposes and terms.

Monitoring activities:
- Track accounts, access, queries, and downloads.
- Check transferred data volume and frequency.
- Detect anomalous access or quota breaches.
- Review recipient users and subcontractors.
- Check usage against stated purposes.
- Track retention periods and permission expiration dates.
- Review assurance reports and security findings.
- Check onward transfers or data combinations.
- Confirm data deletion or return when due.
- Re-assess risk when purpose, data, or recipient changes.

For automated sharing, monitor record counts, throughput, errors, destinations, and schema changes. For manual sharing, verify requests, approvals, recipient lists, and delivery records.

## 19. Managing data sharing incidents and breaches

Incidents can include misdirected emails, exposed links, unauthorized downloads, out-of-purpose access, lost devices, unauthorized forwarding, or compromised recipients.

Upon detection:
1. Identify data, recipient, channel, and timestamp.
2. Halt sharing flow or revoke permissions if appropriate.
3. Preserve logs, emails, tickets, and related evidence.
4. Assess data types, record counts, and affected groups.
5. Identify controllers, processors, and involved parties.
6. Trigger incident response and notifications per applicable rules.
7. Require recipient to preserve evidence, cease use, and cooperate in investigations.
8. Determine whether data was downloaded, copied, forwarded, or published.
9. Execute containment, remediation, and safeguards for affected individuals.
10. Update Risk Register, Data Sharing Register, and finding records.
11. Analyze root causes and strengthen controls.

Do not assume revoking a link deletes data from recipient devices or copies. Verify scope across copies, caches, backups, and downstream parties. Notification deadlines must follow applicable obligations and procedures; avoid setting a single blanket deadline for all incident types.

## 20. Terminating sharing, revocation, and data handling

When purposes end, contracts expire, or sharing permissions are revoked, verify closure steps.

Activities:
- Stop automated transmission pipelines.
- Revoke accounts, tokens, API keys, certificates, and sharing permissions.
- Disable exchange links or portals.
- Identify live datasets, copies, caches, and backups.
- Demand return or deletion per agreements and retention duties.
- Obtain deletion confirmation or certificates where appropriate.
- Check copies held by subcontractors.
- Archive closure records and justified retention decisions.
- Update inventories, contracts, and risk registers.

Distinguish deleting data from stopping access. Revoking permissions does not automatically delete downloaded data. Conversely, certain data may require retention under valid obligations; in such cases, restrict purpose, access, and retention duration.

## 21. Exception and change management

Urgent sharing needs, recipient changes, field expansions, or new purposes may arise. All material changes must be assessed prior to rollout.

A change request must:
- Describe change contents and rationale.
- Identify affected data, recipients, purposes, and durations.
- Re-evaluate basis, contracts, and party rights.
- Assess risks and needed supplemental controls.
- Determine whether DSA/DPA updates or re-notices are needed.
- Obtain approval from the proper owner and authority.
- Update configurations, registers, and guidance.
- Archive history and notify stakeholders.

Emergency exceptions require minimum scope, approver, duration, compensating controls, and post-event review. Internal exceptions must never bypass mandatory obligations or data subject rights.

## 22. Data Sharing Register

A Data Sharing Register provides organizational visibility into sharing flows and control status.

Suggested fields:

| Group | Fields |
|---|---|
| Identification | Sharing ID, flow name, status |
| Ownership | Data owner, business owner, requester, steward |
| Recipient | Legal entity, unit, contact/group, role |
| Purpose | Purpose, activity, expected outcome |
| Basis | Legal, contractual, policy, or decision basis |
| Data | Data asset, classification, fields, volume, data subjects |
| Scope | Units, systems, locations, and periods |
| Method | API, SFTP, shared drive, dashboard, or other method |
| Protection | Encryption, IAM, DLP, logging, watermark, download limits |
| Downstream | Vendors, subprocessors, subcontractors, and onward sharing |
| Agreements | DSA, DPA, NDA, contracts, and versions |
| Assessments | Risk assessment, privacy assessment, decisions |
| Duration | Start date, expiration date, retention, and review date |
| Monitoring | KPI/KRI, access, incidents, and reviews |
| Termination | Access revocation, return/deletion, confirmation, and close date |
| History | Updater, timestamp, changes, and rationale |

The register should link to the Data Catalog, Asset Register, Contract Register, Risk Register, Vendor Register, and IAM systems. Stable IDs allow tracing from a sharing flow to data, recipients, contracts, and evidence.

## 23. Evidence for data sharing governance

Evidence must demonstrate both decision validity and operational control execution.

| Objective | Available evidence |
|---|---|
| Need and purpose | Request form, business justification, approvals |
| Sharing authority | Basis, DSA/DPA, contracts, and legal review |
| Classification | Data classification, data catalog, owner approval |
| Minimization | Data mapping, field list, masking/aggregation results |
| Recipient verification | Legal entity records, domains, account lists, and confirmations |
| Transit protection | TLS/SFTP configs, encryption, key management |
| Access control | IAM, MFA, scopes, permissions, and expiration dates |
| Monitoring | Access logs, API logs, DLP alerts, query reports |
| Quality | Schemas, data dictionary, validation reports, and lineage |
| Third parties | Due diligence, assurance reports, subcontractor register |
| Incidents | Incident tickets, timelines, notifications, and investigations |
| Termination | Access revocation, deletion certificate, handover record |
| Change control | Change requests, approvals, and configuration history |

Evidence requires source, timestamp, scope, provider, and retention period. Avoid storing copies of live data in audit files if metadata, checksums, or redacted proofs suffice.

## 24. Data sharing governance metrics

| Metric | Reference measurement | Meaning |
|---|---|---|
| Registered sharing flow rate | Flows with Sharing ID / total flows discovered across sources | Measures coverage |
| Flows with assigned owner | Flows with data owner and business owner / total active flows | Measures accountability |
| Verified-basis sharing rate | Flows with valid basis and approval / total in-scope flows | Measures intake governance |
| Agreement coverage rate | Flows needing DSA/DPA with active agreements / total needing agreements | Measures contractual control |
| Minimized sharing rate | Flows with field evaluation and minimization / total needing evaluation | Measures exposure reduction |
| On-time review rate | Flows reviewed on schedule / total flows due | Measures oversight |
| Expired access revocation rate | Permissions revoked on time / total permissions due | Measures access termination |
| Data sharing incidents | Incident count by severity and period | Tracks risk |
| Assessed recipient rate | Critical recipients with active due diligence / total critical recipients | Measures third-party control |
| Confirmed termination handling | Closed flows with return/deletion evidence or retention basis / total closed flows | Measures offboarding |
| Out-of-purpose sharing rate | Out-of-purpose flows or events / total monitored flows | Detects misuse |

Standardize denominators and data sources. Do not exclude unregistered flows from denominators to inflate coverage rates. Dashboards should separate internal vs. external flows, sensitive vs. routine data, manual vs. automated flows, and surface exceptions and unassessed gaps.

## 25. Example: Sharing customer data with an analytics partner

A retail business wants to share transaction data with an analytics partner to understand buying trends and optimize its product catalog.

### 25.1. Initial request

The partner requests:
- Customer ID.
- Name and contact info.
- Transaction date.
- Products, quantities, and values.
- Shipping address.
- Payment details.

Purpose is stated as "customer analytics." This description is too broad to approve.

### 25.2. Clarifying purpose and minimization

The business owner clarifies the objective is analyzing trends by customer segment, region, and month. The data owner and Privacy review and propose:
- Using pseudonymized IDs instead of names and contact info.
- Aggregating addresses into appropriate geographic regions.
- Stripping payment details.
- Sharing dates at monthly granularity if per-transaction timestamps are unneeded.
- Scoping the dataset to the timeframe serving the analysis.

The partner must demonstrate why less sensitive data cannot meet the goal before proposing scope expansion.

### 25.3. Assessment and agreement

Security, Privacy, Legal, and TPRM assess:
- Basis and roles of each party.
- Re-identification risk when combining datasets.
- Partner protection capabilities and processing locations.
- Subcontractors and access permissions.
- Retention periods, reuse, and onward sharing.
- Incident notification and investigation support mechanisms.

Agreements define purpose, data fields, usage limits, prohibition on re-identification where applicable, forwarding restrictions, security, duration, audit rights, and termination handling.

### 25.4. Transmission and monitoring

Data is produced from an approved pipeline with schema checks and de-identification. The dataset transmits over encrypted channels to a dedicated partner account. Systems log transfers, checksums, record counts, and receipt confirmations. TPRM tracks assurance reports; the data owner reviews purpose and scope periodically.

### 25.5. Termination

When the analytics project ends, the organization halts the pipeline, revokes credentials, and requires the partner to handle data per agreement. The recipient provides deletion confirmation or valid retention basis if any. The Data Sharing Register is updated to closed status alongside evidence.

This example shows sharing decisions begin with purpose and necessity before selecting data, recipients, methods, and safeguards.

## 26. Common mistakes

- **Sharing on verbal requests:** lacking traceable purpose, owner, and approvals.
- **Using overly broad purposes:** "for business operations" without scoping specific activities.
- **Sending more data than needed:** inflating risk without adding value.
- **Not classifying data:** using identical channels for public and restricted data.
- **Mistaking NDAs for full sharing agreements:** lacking scope, purpose, duration, and data handling terms.
- **Not verifying recipients:** sending to unconfirmed domains or accounts.
- **Overlooking subcontractors:** not knowing who receives forwarded data.
- **Not checking locations:** missing storage, backups, or remote access locations.
- **Encrypting only in transit:** neglecting permissions, copies, and retention duration.
- **Not monitoring post-sharing:** access and feeds persist after purposes conclude.
- **Treating link revocation as data deletion:** overlooking downloads and copies.
- **Ignoring data quality:** recipients consume wrong, stale, or context-free data.
- **Lacking incident mechanisms:** unclear who notifies and who investigates.
- **Not updating registers:** unable to see which flows remain active.
- **One-time risk assessments:** missing changes in purpose, recipients, and subcontractors.

## 27. Pre-approval checklist for data sharing

1. Is the sharing purpose specific, necessary, and confirmed?
2. Are legal, contractual, or policy bases verified?
3. Are data owner, requester, and recipient identified?
4. Is data classified and are relevant data subjects identified?
5. Have data fields been minimized?
6. Can aggregated, pseudonymized, or de-identified data be used?
7. Have security, privacy, and third-party risks been assessed?
8. Are party roles and processing duties clear?
9. Are required DSA/DPA or contract clauses in effect?
10. Are subcontractors, locations, and onward sharing controlled?
11. Are transmission channels, encryption, authentication, permissions, and logging checked?
12. Are quality, schemas, sources, and data periods described?
13. Are access duration, retention, and review dates defined?
14. Are mechanisms for incidents, changes, and termination requests established?
15. Is someone accountable for monitoring and retaining evidence?

## 28. Practical exercise

An internal unit wants to provide employee data to a benefits service vendor. The vendor requests full name, employee ID, email, phone number, date of birth, department, dependent information, and benefit enrollment history. They plan to store data in a SaaS platform and hire a technical support unit in another country.

Develop a sharing governance proposal:
1. Clarify purpose and basis for each data field.
2. Determine roles of the organization, SaaS vendor, and support unit.
3. Propose a minimum dataset.
4. Identify privacy, access, location, and subcontractor risks.
5. List clauses needed in the DSA/DPA and contract.
6. Select transmission method, authentication, encryption, and logging.
7. Identify owner, reviewer, approver, and monitoring schedule.
8. Define termination criteria, permission revocation, and data handling.

Approval cannot rest solely on vendor security promises. Verify basis, roles, locations, subcontractors, and actual safeguards prior to sharing.

Data sharing governance enables organizations to unlock data value while preserving control and accountability. When purposes and bases are verified, data is minimized, recipients and duties are defined, agreements and technical safeguards are deployed, activities are monitored, and termination is evidenced, sharing supports business operations while managing information security and privacy risks.
