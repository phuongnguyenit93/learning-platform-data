# Multi-Region Cloud Providers

In the **Cross-Border Data Transfers** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module, using a *multi-region cloud provider* raises a critical question: **in which countries or territories is personal data actually stored, processed, copied, accessed, and transferred onward?**

An engineering team may deploy a database in region A and believe all learner data is “in A.” Yet the system also includes **backups, disaster recovery, CDNs, logging systems, APM, email services, AI, key management, support tickets, global control planes, and subcontractors**. Some components may have storage locations, processing locations, or accessors outside region A. Selecting a region in the database creation screen **does not by itself prove all data processing activities occur solely in that region**, let alone conclude that all cross-border data transfer conditions are satisfied.

For example, a learning platform places account data in an Asian region while enabling backup replicas in another region, shipping error logs containing emails to a global observability service, sending chatbot transcripts to a model in another country, and allowing provider support staff to access systems during incidents. Privacy assessment requires distinguishing **which data, who can access it, for what purpose, which transfer paths, which legal roles, which conditions/safeguards, and actual configuration evidence**.

> **Core Principle:** A selected region is a deployment attribute; **data residency** is a commitment/scope regarding where data resides; **data transfer** depends on activities, recipients, and applicable regulations; **data sovereignty** also encompasses control rights, obligations, and legal risks. These concepts are related, yet **not synonymous**.

This lesson guides how to embed Privacy by Design, purpose limitation, data minimization, transparency, recipient management, retention/deletion, subject rights, and impact assessments into **multi-region cloud architectures**.

**Academic and Legal Note:** Laws on cross-border data transfers vary by jurisdiction, timeframe, and context. For instance, Vietnam has Personal Data Protection Law No. 91/2025/QH15 and Decree 356/2025/NĐ-CP effective from **01/01/2026**; whether an impact assessment dossier, agreement, notification, or exemption applies must be **checked against the full text of effective regulations and advice from competent personnel**. In systems subject to the GDPR, international transfer rules in **Chapter V** must be assessed separately; do not copy EU legal mechanisms into the Vietnamese context.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **cloud region, availability zone, geography, multi-region, global service, data residency, data localization, data sovereignty**, and transfer.
2. Distinguish **storage in one country** from **processing, replication, support access, and onward transfers** in other countries.
3. Inventory personal data flows in a multi-region application: **storage, processing, backups, logs, CDN, queues, AI, analytics, security, telemetry, KMS, and support systems**.
4. Understand why **a region selection or an “EU/Asia data residency” label does not automatically prove the whole system meets all legal requirements**.
5. Identify **controller/processor or corresponding legal roles, subprocessors, recipients, purposes, and transfer conditions** under the applicable framework.
6. Design **data-flow maps and transfer inventories** by data category, subject, country, service, recipient, transfer path, and retention period.
7. Assess **data minimization, encryption, pseudonymization, regional policies, IAM, logging, egress controls, replication, and key management** within their practical limits.
8. Design a **cross-border transfer assessment** with dossiers, supplementary measures, owners, and approval workflows per law/internal frameworks.
9. Test **failover, restore, retry, region drift, support sessions, vendor updates, and data rights/deletion**.
10. Make accountable decisions: **which regions to use, which services to use, which flows to block, which conditions to accept, and how to verify post-deployment**.

## 2. What Is a Multi-Region Cloud Provider?

A multi-region cloud provider operates infrastructure or points of service across multiple **regions, geographies, or operational zones**, allowing customers to select one or more locations to deploy and connect services. Each provider defines **region, zone, geography, multi-region**, and data commitments differently; read the documentation for the **specific product/SKU and contractual scope**, rather than applying one generic definition across the entire platform.

### 2.1. Region

A **region** is a deployment area named by the provider, typically tied to a geographic location, infrastructure, and specific set of services. A region **does not necessarily equate** to a country, exact physical site, data-receiving legal entity, or the entire operational scope of the control plane.

### 2.2. Availability Zone

An **availability zone** is typically an isolated infrastructure domain within a region to increase availability. Deploying across multiple zones can improve fault tolerance **without using two regions**, but conventions and locations must be verified per service.

### 2.3. Geography or Data Boundary

A provider may offer data commitments across a **group of countries/geographic areas** larger than one region. Some services allow selecting a specific region, some are global or non-regional, and operational data may fall under a different commitment scope than customer content. Check the **definition of committed data** in documentation.

### 2.4. Multi-Region

A multi-region service may actively **replicate, route, serve, or back up** data across multiple locations. Scope may span **regions within the same country, different countries, a geography, or globally** depending on configuration and product.

### 2.5. Global Service

Services such as **identity, DNS, edge/CDN, account management, billing, telemetry, control plane, or AI** may operate on a global architecture. Do not assume all their data resides in the application region simply because they are accessed from a regional workload.

## 3. Distinguishing Legal and Technical Concepts

| Concept | Core Question | Do Not Infer |
| --- | --- | --- |
| **Data residency** | Where is data within the committed scope stored? | That all processing/access/metadata stay only there. |
| **Data localization** | Is there an obligation to store/process a data type at a specific location? | That every form of cross-country transfer is always prohibited. |
| **Cross-border transfer** | Is there a provision/transfer/processing crossing borders as defined by applicable law? | That it occurs only when physical files cross the network. |
| **Remote access** | From where can a person/entity access data remotely? | That it is not a transfer solely because no file is downloaded. |
| **Data sovereignty** | Which legal mechanisms, control rights, and access capabilities affect the data? | That picking a region solves all issues. |
| **Controller/processor roles** | Which party determines purposes/means or processes under instructions? | That every vendor is always a processor for all data. |
| **Onward transfer** | Does the recipient transfer data onward to another party? | That a contract with the first recipient automatically covers all downstream parties. |
| **Adequacy/safeguards** | Is there an appropriate transfer safeguard mechanism under the respective law? | That a security certification replaces a legal mechanism. |

### 3.1. Storage Location Differs from Who Can View

A database in country A can still allow support engineers in country B remote access. Depending on statutory definitions, **allowing external access or processing** may require transfer assessment, even when the original record stays in A.

### 3.2. Encryption Does Not Change Location

An encrypted file placed in region B is still a **data copy stored in B**. Encryption reduces unauthorized access risk; it does not make transfer/storage nonexistent or automatically satisfy all obligations.

### 3.3. A “Regional” Label Does Not Replace Role Analysis

A regional service may still involve **support, security, billing, diagnostic data, service metadata, or subprocessors** elsewhere. Commitment scope must be verified by **data type and service documentation**.

## 4. What Types of Data Does a Learning Platform Have?

In **SECURITY_DATA_PROTECTION_PRIVACY**, assessment must follow **data and purpose** across the full lifecycle, not server names.

| Data Category | Examples | Risks When Multi-Region Is Involved |
| --- | --- | --- |
| Identity profiles | Name, email, learner ID, guardian | Linkage across regions and recipients. |
| Learning activity | Courses, lessons, timestamps, progress, certificates | Behavioral inference, retention beyond need. |
| Submissions/files | Assignments, photos, attached files | Metadata, third parties, private info in content. |
| Support | Tickets, chats, free-form notes | Unexpected sensitive data, support access, and AI logs. |
| Auth/security | IP, devices, logs, MFA metadata | Exposure of identifiers, accounts, or habits. |
| Choice records | Consent, notice version, DSAR, restriction state | State out of sync when processed in other regions. |
| Analytics/inference | Predictive scores, segments, embeddings | Creating new personal data sent to model services. |
| Payments/partners | Transaction IDs, invoices, fee status | Recipients and processing regions may differ from app. |
| Operational data | Traces, crash dumps, queues, audits, backups | Hidden transfer paths rarely seen by Product teams. |

### 4.1. “Technical-Only” Fields Still Require Review

IP addresses, device IDs, token/session metadata, correlation IDs, logs, and filenames may link to individuals. Do not assume “service telemetry is not personal data” without evaluating **identifiability in context and under applicable law**.

### 4.2. Sensitive Data Depends on the Legal Framework

Health information, children’s data, biometrics, or private content may carry special conditions under law/context. A responsible system classifies **not just from schemas**, but also from free text, files, metadata, and inferences.

## 5. Questions to Answer Before Selecting Cloud Regions

1. Which data is collected, from whom, and for which purposes?
2. Which **countries or territorial scopes** relate to data, users, exporters, and recipients?
3. Does this activity fall under the **cross-border transfer definition** of each applicable law?
4. What data residency/localization must be met for **specific data types and activities**?
5. Which services allow region selection, and which are global?
6. Are there **cross-region backups/DR, analytics, AI, support, logging, CDNs, and control planes**?
7. Who in another country can access data remotely, and why?
8. Who are the subprocessors, and what are the actual processing regions and access locations?
9. What transfer mechanisms/conditions, impact assessments, contracts, or dossiers are required?
10. Are there options for **computing at source, aggregation, encryption, data reduction, or disabling the flow**?
11. Have users been appropriately informed/given choices under applicable law?
12. When data must be rectified/deleted/restricted, can **all copies and regions** be handled?
13. Is there live implementation and test evidence, or only vendor promises?
14. Who approves **residual risks**, and who reviews when regions/providers change?

## 6. Data Residency Does Not Mean No Data Transfers Occur

An application may run in region A with its database and object storage configured to store content in A, yet still have:

- **Remote administrative connections:** operational/support staff in country B.
- **Telemetry:** error logs, request metadata sent to an observability platform in C.
- **Email/SMS:** recipient info sent to a delivery provider with a different processing region.
- **CDN:** images and content containing personal data cached at edge nodes outside A.
- **Backups/replicas:** snapshots or read replicas in B.
- **AI/analytics:** prompts and documents sent to a model service in C.
- **Service metadata:** global systems recording identifiers, IPs, or configurations.
- **Incidents:** data extracted for provider investigation via support channels.
- **Subject rights:** copies sent to a requester in another country via a separate channel.
- **Subprocessors:** a provider partner receiving or processing part of the data in D.

Thus, “where is the DB?” is only **one part of the processing map**.

### 6.1. “Stored Locally” Also Requires Specifying Data Types

A commitment may cover **customer content at rest**, without necessarily covering **service-generated data, support materials, billing, diagnostic telemetry, metadata, or customer-created copies**. Read definitions in contracts and docs.

### 6.2. Investigation Purposes Do Not Exempt Assessment

Support engineers may need information to troubleshoot incidents. However, providing a production dump to support in another country has its own **purpose, risks, and necessary data**; prefer supporting via metadata, mock data, or narrow scope when sufficient.

### 6.3. Looking Only at Physical Location May Miss Legal Risks

Suitability does not depend solely on server coordinates. Examine **receiving entities, access rights, laws governing parties, contracts, ability to protect rights, and transfer conditions**.

## 7. Distinguishing Primary Data Paths from Secondary Data Paths

A good approach is dividing architecture into **data plane, control plane, and support/telemetry planes** for review, even if providers use different names.

| Group | Data/Activities | Must Verify |
| --- | --- | --- |
| **Data plane** | Databases, files, objects, queues, compute, inference. | Storage/processing regions, replication, consumers, and access. |
| **Control plane** | Provisioning services, management APIs, identity/roles, configs. | Metadata, locations, administrators, and management logs. |
| **Support plane** | Tickets, debug files, remote sessions, vendor support. | Accessors/entities, regions, safeguards, and retention. |
| **Telemetry plane** | Traces, ID-tagged metrics, crashes, security events. | Data fields, receivers, storage regions, and subprocessors. |
| **Billing/account plane** | Accounts, invoices, cost attribution. | Staff/customer personal data and recipients. |

### 7.1. Service Is in Region A, Where Do Logs Go?

An API in A may send **request URLs, emails, correlation IDs, or error payloads** to a global logging service. Design **allowlist-based structured logs, avoid sending raw bodies/secrets, limit retention, and select suitable receivers**.

### 7.2. Where Secrets and Keys Reside

The location of **key management services, HSMs, secret managers, and key backups** may differ from data storage locations. Check permissions, encryption mechanisms, trust boundaries, legal support, and recovery capabilities; do not assume “key region A” guarantees data cannot be accessed outside A.

## 8. Cloud Regions, Zones, Geographies, and Countries

### 8.1. Do Not Use One Word “Region” for Every Meaning

An application running in a **commercial region** may span multiple availability zones within that region. A service storing data by **geography** may choose among multiple locations. A provider has **global endpoints** routing to infrastructure per its own policies.

### 8.2. Sample Vendor Questionnaire

- What are the exact **product/service name, deployment type, SKU, and data residency option**?
- Which **data classes** does the customer-selected region apply to?
- Is the commitment only for **at rest** or also processing/replication/backups?
- Are there any **non-regional/global** sub-services within the same workflow?
- Is there support access or subprocessors from other countries?
- How can we verify **current location, replication topology, and data flows**?
- If the service fails over, where will data go?
- When the customer terminates the contract, how are copies and keys handled?
- Do commitments vary by tier, preview, add-on, or version?
- Are there audit-support docs, service change logs, and change notifications?

### 8.3. Do Not Rely on Marketing Headlines

Statements like “Your data stays in your region,” “Sovereign-ready,” or “EU data boundary” must be read alongside **exclusions, customer data definitions, supported service lists, emergency support exceptions, derived data processing, and contract terms**.

## 9. Cross-Region Backups and Disaster Recovery

Backups/DR pose significant risk because they are easily dismissed as “purely technical,” despite containing **full copies of personal data**.

### 9.1. Common Architectures

- Backups within the same availability zone or region.
- Replication to another zone within one region.
- Replication to another region in the same country.
- Replication to a region in another country.
- Cold copies stored in a backup region.
- Manual snapshot exports to another account/subscription.
- Third-party DR with a separate processing region.

### 9.2. What Must Be Recorded in the Data-Flow Map

| Component | Questions |
| --- | --- |
| Source | Dataset and original purpose? |
| Replica/backup | Region/location, provider, and receiving account? |
| Trigger | Automatic, scheduled, incident-driven, or manual action? |
| Scope | Raw copy, encrypted, full snapshot, or minimized data? |
| Access | Who has permission to restore, read, copy, or share? |
| Retention | Retention policy, versions, archives, and exceptions? |
| Rights | How deletion/restriction is applied and non-resurrection after restore? |
| Assessment | Transfer conditions and residual risks? |

### 9.3. Availability Does Not Automatically Override All Conditions

Strong RPO/RTO targets may motivate using another region, but do not waive **data transfer conditions, contracts, and risk reduction**. Balance business continuity with assessed boundaries.

### 9.4. Failover Is a Processing Change

A system running normally in A that fails over data to B must have **prior assessment and plans**, rather than waiting until an outage to determine whether region B is lawful.

### 9.5. Restores Can Reappear Deleted Data

Old snapshots may hold records already deleted or whose consent was withdrawn. During recovery, **re-apply current states and reconcile**, consistent with valid retention exceptions if any.

## 10. CDN, Edge, Caching, and Delivery Networks

A learning website uses a CDN to accelerate materials. However, if URLs or responses contain **learner IDs, tokens, submission content, grades, and private metadata**, edge caching can expand storage/transmission scope.

### 10.1. Public Assets Differ from Private Assets

Public logos and JS files differ from **personal certificates or private submissions**. Do not serve personal content through public caches simply because a CDN is configured for the website.

### 10.2. Examine Request Metadata

Even when responses are safely cached, **IPs, URLs/query strings, user-agents, cookies, logs, and edge analytics** may relate to individuals and be processed across multiple network points.

### 10.3. TTL and Purge

A file deleted at origin may linger in edge caches or export copies. Check **cache policies, purge propagation, invalidation, log retention, and subject rights**.

### 10.4. CDNs May Traverse Multiple Countries

Network transit through other countries does not automatically equate to “data transfer” under every legal framework, yet **storage/access locations at the edge and actual recipients** must be inventoried. Do not infer solely from geographic network route maps.

## 11. Identity, Authentication, and Global Control Planes

A provider may manage identity, cloud accounts, billing, or control planes through **global/non-regional services**.

### 11.1. Data That May Appear

- Names/emails of administrative staff.
- IPs, devices, login events.
- Organization labels, accounts, and service configs.
- Customer-chosen resource names that may contain identifiers.
- Audit logs of administrative operations.
- Token metadata or session information.

### 11.2. Do Not Put Sensitive Data in Resource Names

Names like **health_support_user_name** or **student_email_course** may get persisted across admin systems, billing, logs, and APIs. Use neutral names and scoped codes.

### 11.3. Control Planes Do Not Necessarily See Full Payloads

Do not exaggerate that a global control plane means the entire database is replicated globally. Identify **exact data classes processed by the control plane** and product evidence.

### 11.4. Remote Permission Management

An admin in another region may grant resource read access or open support sessions. Enforce task-based IAM, MFA where appropriate, just-in-time access, approvals, auditing, and context-based access restrictions.

## 12. Logging, APM, Security Telemetry, and Crash Reports

Observability is where cross-region data leaks unexpectedly.

### 12.1. Paths

- Application logs shipped to an aggregator in region B.
- APM capturing URLs, headers, queries, stack traces, and request bodies.
- Crash dumps sent to a vendor in region C.
- SIEM receiving authentication events across countries.
- Alerts sending log snippets to broad-access email/chat channels.
- Tracing baggage carrying user IDs across microservices and regions.
- Debug mode recording raw payloads when errors occur.

### 12.2. Privacy by Design in Logs

- Log only **error codes, statuses, scoped correlation IDs, services, timestamps** when sufficient.
- Do not log passwords, OTPs, tokens, Authorization headers, or raw personal-data payloads.
- Use data contracts and allowlists for log attributes.
- Examine log storage/access locations, retention, export capabilities, and recipients.
- Restrict support permissions and attach deletion schedules.
- Test normal flows, 4xx/5xx errors, retries, crashes, and emergency debug.

### 12.3. Dashboard Redaction Does Not Fix Prior Transfers

A sensitive string may already have left the app for APM before the UI masks it. **Filter before transmission**, or at least before unauthorized receivers; do not treat UI masking as proof of non-transfer.

### 12.4. Do Not Treat DLP as Absolute Proof

Pattern scanners can miss semantically sensitive information. **Minimization and field allowlists** play the foundational role; DLP adds supplementary control and drift detection.

## 13. Cloud AI, Search, and Inferred Data Processing

AI services may receive **prompts, transcripts, files, embeddings, features, or model telemetry**. Processing locations/retention may differ from the primary database and vary by product/endpoint.

### 13.1. Minimal AI Map

1. What content does the client input?
2. To which gateway or regional model does the backend send it?
3. Does the prompt automatically attach conversation history or profiles?
4. Does the model provider have rights to use data for its own purposes, under which terms?
5. How do logs, safety reviews, abuse monitoring, evaluations, and caches retain data?
6. Where are embeddings/vector indexes stored and replicated?
7. Which systems and permissions do tools/plugins connect to?
8. Can outputs generate sensitive attributes or third-party data?
9. Upon deletion or withdrawal of applicable processing conditions, how are prompts, outputs, indexes, and copies handled?
10. Do different modes/endpoints change data residency and recipients?

### 13.2. Do Not Assume Embeddings Are Anonymous by Default

Vectors or labels can relate to individuals and permit matching, inference, or re-linking. Assess **sources, purposes, recipients, retention, and rights**.

### 13.3. Reduce Data Sent to AI

If a feature only needs lesson summarization, do not automatically attach full profiles, grades, health accommodations, and account history. Consider source-side processing/aggregation or endpoints with suitable region/retention guarantees.

### 13.4. Model/Vendor Updates Are Review Triggers

Switching models, changing endpoints, enabling new features, adding tools, or altering log storage settings can alter **locations, data types, and recipients**; do not take “AI still works normally” as proof the flow is unchanged.

## 14. Support Systems and Administrators Across Countries

### 14.1. Support Access Differs from Copying Data

A support engineer may access a record via a supervised session without downloading files. Depending on applicable law and roles, **access from another country** requires separate assessment; avoid absolute rules that remote viewing always is or never is a transfer in all cases.

### 14.2. Configurations Worth Checking

- Support scope by account/dataset.
- Who can initiate sessions and authentication/approval workflows.
- **Just-in-time** access and permission expiration.
- Regions/personnel permitted to access.
- Can support operate without raw data?
- Session logs, file downloads, screen capture, and audit viewing rights.
- Security, retention, incident, and subprocessor obligations.

### 14.3. Support Tickets Are a Separate Data Flow

A customer may attach profile screenshots, raw logs, or dumps to a ticket. Even if the database is in region A, the ticketing system may belong to another region or service. Provide guidance **not to send real data when mock data works**, mask/strip unnecessary fields, and define support file lifecycles.

### 14.4. Break-Glass Does Not Automatically Exempt Law

During severe incidents, emergency access may need opening, but requires **authority, scope, logging, duration, post-event review, and assessment of related obligations**. Do not use emergency excuses to discard all conditions.

## 15. Subprocessors and Supply Chains

A cloud service may combine **infrastructure providers, support, email, observability, payments, and subprocessors**. Each party’s legal role depends on relationships and laws.

### 15.1. Contractual Question Set

- Which organization is the contracting and processing entity?
- What is the cloud provider’s role in each activity?
- Which subprocessors can access which data categories?
- What is the country/region scope of each party?
- What are the conditions and notification mechanisms when adding/changing subprocessors?
- Which data is used for service operations, security, or provider’s own improvements under contract?
- What are responsibilities for DSAR support, deletion, incidents, audits, and onward transfers?
- What are contract termination, data return/deletion processes, and exceptions?

### 15.2. Do Not Use One Master Agreement to Conclude Everything About Every Service

A cloud provider may offer multiple products with **different data residency, retention, and subprocessor commitments**. General Data Processing Agreements must be cross-checked against **product terms and feature-specific terms**.

### 15.3. Changing Vendors Means Changing Data Flows

Switching from APM tool A to B, or integrating a new email vendor C, may introduce **new countries, recipients, and processing conditions**. Review and update the transfer inventory before deployment.

## 16. Assessing Necessity Before Transferring

Not all data that **can** move across regions **needs** to move.

### 16.1. Reduction Options

- **Compute at source** and only send suitable aggregated results.
- Keep identifying records in the source region; transmit only scoped reference IDs when sufficient.
- Use **synthetic data** for development/testing and vendor support.
- Avoid sending raw text, files, or metadata to analytics/AI when unnecessary.
- Reduce sync frequency, retention, precision, and field count.
- Restrict recipients, regions, and service accounts.
- Enable replication only for datasets with assessed DR needs.
- Disable SDKs, auto-logging, replay, or out-of-purpose sync features.

### 16.2. Aggregated Data Still Requires Inspection

A report containing only one learner in a rare group can reveal personal attributes. **Removing names does not guarantee anonymity**, especially when the recipient holds auxiliary sources.

### 16.3. Encryption Does Not Replace Minimization

Sending an entire encrypted database elsewhere still creates a **large-scale copy**, key governance, retention, and restore capabilities. If a task only needs statistics, minimize data first.

## 17. Regional Legal Screening Framework

A multi-region cloud system may engage **multiple data protection regimes simultaneously**. Legal applicability must be determined by competent teams based on subjects, operators, recipients, data types, and actual activities.

### 17.1. For Data Within the Scope of Vietnamese Law

As of lesson creation (30/11/2026), cross-check **Personal Data Protection Law 91/2025/QH15** (effective 01/01/2026) and **Decree 356/2025/NĐ-CP** (effective 01/01/2026), along with any applicable sectoral/data storage regulations. Transferring data collected/stored in Vietnam to foreign servers or cloud services is **a scenario requiring specific screening under cross-border transfer rules**; do not assume all cases carry identical obligations or are all prohibited.

Identify **who the exporter is, which data, methods, purposes, destination country/recipient, impact assessment dossiers, and applicable cases/exemptions**. Dossier filing, update, or exemption requirements must be checked against **effective texts**, not based on templates from old decrees.

Verification sources: [Decree 356/2025/NĐ-CP – Government Legal Portal](https://vanban.chinhphu.vn/?docid=216387&pageid=27160); [Law 91/2025/QH15 – English reference translation](https://english.luatvietnam.vn/dan-su/law-on-personal-data-protection-law-no-91-2025-qh15-405135-d1.html/).

### 17.2. For Transfers from the EU/EEA Under GDPR

The GDPR has **Chapter V** governing personal data transfers to third countries or international organisations. Depending on context, examine **adequacy decisions, appropriate safeguards such as SCCs/BCRs, and prescribed derogations**. **SCCs do not mean every transfer is automatically valid in all situations**, and may require assessing the legal environment, risks, and supplementary measures.

Verification sources: [GDPR Chapter V – EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/); [EDPB Guidelines 05/2021 on transfer concepts and Chapter V application](https://www.edpb.europa.eu/documents/guideline/guidelines-052021-on-the-interplay-between-the-application-of-article-3-and-the_en).

### 17.3. Do Not Copy-Paste Legal Mechanisms

An enterprise may need to assess **multiple legal frameworks concurrently**; EU SCC mechanisms do not automatically replace procedures, conditions, or obligations under Vietnamese law. Nor does a cloud certification or data residency clause replace statutory transfer bases.

### 17.4. Avoid Claiming Location Alone Suffices

A system keeping data in the right country still requires **purpose, security, minimization, notices, rights, and retention**. Conversely, an off-country storage activity is not evaluated identically in all circumstances; screen specific rules.

## 18. Building a Transfer Inventory for Multi-Region Cloud

A **transfer inventory** is a catalog of activities/flow groups showing **whose data goes from where to where, by whom, why, under what conditions, and with what evidence**.

### 18.1. Required Fields

| Category | Suggested Entries |
| --- | --- |
| Identification | Transfer ID, version, business owner, technical owner. |
| Purpose | Purpose ID, business outcome, necessity basis. |
| Data | Dataset, field types, subject groups, sensitivity level. |
| Source | System, service, country/region, environment, account. |
| Destination | Service, country/region/geography, legal recipient, role. |
| Path | API, database replica, backup, logs, CDN, AI, support, file. |
| Timing | One-time/periodic/real-time, failover, duration. |
| Conditions | Transfer mechanism/assessment and related dossiers under law. |
| Protections | Minimization, IAM, encryption, keys, network, audit. |
| Sub-parties | Subprocessors, onward transfers, vendor contract version. |
| Lifecycle | Retention, deletion, restore, DSAR, stopping transfer. |
| Approval | Decision, residual risk, owner, review deadline. |
| Evidence | Config snapshots, region policies, tests, data-flow diagrams. |

### 18.2. Organize by Purpose, Not Just by Machine

The same region may serve **storing learning records, analytics processing, and sending emails** with different recipients/conditions. Organize flows by **purpose and data**, then link technical components.

### 18.3. Do Not Only List Configured Regions

Distinguish **intended, approved, currently configured, and where real data has actually occurred**. These states can diverge during misdeployment or DR events.

### 18.4. Change Triggers

Any significant change in **region, service, replication, AI model, endpoint, subprocessor, account, support access, data class, or purpose** should trigger a review and inventory update.

## 19. Data-Flow Map Model for Multi-Region Cloud

Diagrams must depict **actual paths of each data category**, not just a single box labeled “Cloud Provider.”

### 19.1. Illustrative Architecture Example

~~~mermaid
flowchart LR
    U["Learners and instructors"] --> APP["Application/API - Region A"]
    APP --> DB[("Personal database - Region A")]
    APP --> OBJ[("Submissions/files - Region A")]
    APP --> ID["Identity/Control plane - scope to verify"]
    APP --> LOG["Log/APM - Region B per hypothetical config"]
    APP --> MAIL["Email vendor - hypothetical region C"]
    APP --> AI["AI service - hypothetical Region D"]
    DB -. "DR if enabled" .-> REPLICA[("Replica/backup - Region E")]
    OBJ --> CDN["CDN edge: cache/region policy to verify"]
    APP --> SUPPORT["Support access per permissions"]
    LOG --> OBS["Observability processor"]
    MAIL --> SUB["Subprocessor if any"]
    AI --> IDX[("Embedding/trace/cache - region to verify")]
~~~

**A–E are hypothetical labels, not real countries or any real provider’s architecture.** Dashed arrows denote conditional flows. Diagrams are useful only when accompanied by **data class, purpose, recipient, policy, security controls, and evidence** for each arrow.

### 19.2. Layers to Connect

- **Purpose:** why do learners need this feature?
- **Data:** exact fields, sensitivity, subjects, sources.
- **System:** service, environment, account/subscription/project, region.
- **Recipient:** legal entity, support staff, processor/subprocessor.
- **Conditions:** legal assessment and decision.
- **Protections:** data fields sent, encryption, IAM, and retention.
- **Evidence:** what configs, logs, or manifests prove.

### 19.3. Inventory Flows Invisible Through the Application

Network graphs and IaC may not reveal **an employee downloading files, support chats, screenshots, vendor tickets, email attachments, or services auto-sending telemetry**. Coordinate **Product, Data, SRE, Security, Legal, and Vendor Management**.

## 20. Decision-Making Roles and RACI

| Role | Responsibilities to Clarify |
| --- | --- |
| **Business/Product owner** | Purpose, required data, continuity needs, where users are served. |
| **Data owner** | Scope, sensitivity, lineage, recipients, retention, and rights. |
| **Cloud/Platform architect** | Regions, services, backup/DR, control plane, networking, product configs. |
| **Engineering/Data/AI** | Schemas, minimization, pipelines, logs, models, testing, and migrations. |
| **Security/IAM** | Keys/encryption, permissions, egress, support, detection, DR, and incidents. |
| **Privacy/Legal/DPO per org** | Legal scope, transfer conditions, dossiers, notices/rights, risk assessment. |
| **Procurement/Vendor management** | DPA, product terms, subprocessors, audits, and change notifications. |
| **Operations/SRE** | Live configs, replication, backups, restores, observability, and drift monitoring. |
| **Authorized Approver** | Deployment decisions, conditions, exceptions/residual risks. |
| **DSAR/Support** | Lookup/deletion/rectification capability and user responses within scope. |

### 20.1. Legal Decisions and Cloud Configs Do Not Replace Each Other

Legal may define a transfer condition, yet if backups actually sit in an unassessed region, the system still has a discrepancy. Conversely, IaC in the right region does not prove transparency, rights, or contractual obligations are fulfilled.

### 20.2. Simplified RACI

| Activity | Product/Data owner | Privacy/Legal | Platform/Security | Approver |
| --- | --- | --- | --- | --- |
| Purpose, data needs | **R** | C | C | I |
| Legal framework/transfer conditions | C | **R** | C | A per process |
| Map of regions and recipients | C | C | **R** | I |
| Select lower-risk option | **R** | C | **R** | I |
| Conditional decision | C | C | C | **A** |
| Configuration and testing | I | C | **R** | I |
| Post-deployment monitoring | C | C | **R** | I |
| Incidents/migration/drift | C | **R/C** | **R** | A by severity |

Actual roles may vary; identify the **final accountable party and review cadence** for each flow.

## 21. Contracts and Data Processing Agreements

A cloud contract/DPA is a vital part of vendor governance, but not the sole proof of actual processing.

### 21.1. Contents to Review

1. Roles of parties in each activity and dataset.
2. Purposes, categories of data subjects, and data types.
3. Processing instructions and restrictions on using data for other purposes.
4. Processing/storage regions and **definition of committed data categories**.
5. Remote access, support, diagnostic data, and emergency cases.
6. Replication, backups, DR, and service rights to relocate.
7. Subprocessor list, change mechanisms, and objection/condition rights.
8. Technical/organizational safeguards and incident notification.
9. Transfer conditions and safeguard mechanisms under applicable law.
10. Rights support, deletion, return, service termination, and retention exceptions.
11. Audit rights, assurance reports, and verification rights.
12. Advance notice procedures for product or region commitment changes.

### 21.2. Product Docs Matter as Much as Introductory Clauses

Do not read a master DPA and skip **service terms, data location commitments, exclusions, subprocessor lists, support policies, backups, API feature/preview restrictions, and SLA/DR design**.

### 21.3. A Security Certificate Does Not Grant Transfer Rights

ISO/SOC certifications or system audits help assess controls, but **do not replace distinct legal mechanisms/conditions** for cross-border transfers, nor prove every region and service is covered.

### 21.4. Contracts Must Match Technical Configuration

If a contract permits data category X only in geography A, yet a backup job ships raw table X to geography B, fix the **deployment discrepancy** instead of merely adding a descriptive row in the register.

## 22. Impact Assessments and Cross-Border Transfer Decisions

Depending on law, an organization may need to conduct a **transfer impact assessment, DPIA/PIA, recipient/mechanism assessment, or other dossier obligations**. Assessment tools should link to live data flows.

### 22.1. Sample Scenario Description

> “Learner profile and progress data collected in country A is processed by the app in region A, but the error-analysis service ships emails, URLs, and request metadata to the vendor’s observability system in country B. The recipient has support staff in country C; logs have separate retention and vendor export access. This activity may expand disclosure scope and make deletion requests harder to verify.”

### 22.2. Factors to Assess

- Legal scope and transfer definition.
- Source, destination, recipients, and roles.
- Data categories, subject count, children/sensitive data if any.
- Purpose, necessity, and alternatives.
- Recipient/subprocessor access capabilities and legal mechanisms.
- User rights, transparency notices, and choices where applicable.
- Technical, contractual protections, and onward transfer risks.
- Reconciliation/deletion/recovery capabilities and response to changes.
- Supplementary measures, residual risks, conditional approval.

### 22.3. Conclusions Are Not Always Absolute Allow or Ban

Reasonable options include:

- **Do not execute** because transfer is unnecessary.
- **Choose a better-suited service/region**.
- **Minimize data** or use aggregated outputs.
- **Decouple identifying data from analytics**.
- **Add legal protections and conditions**.
- **Conditional approval** after dossier completion.
- **Defer** because processing location/compliance capability is unclear.
- **Stop/switch service** if risks cannot be appropriately addressed.

### 22.4. Completing a Dossier Does Not Prove Deployment Is Complete

A DPIA with a row “logs must stay in region A” is not enough; retain **configuration evidence, error-path tests, and service version tracking**.

## 23. Legal Risks and Contextual Recipient Assessment

### 23.1. Cannot Conclude Solely from Country Lists

A territory may have an adequacy decision or appropriate transfer mechanism under one specific law, yet that rule **does not automatically apply to data from other countries or other purposes**.

### 23.2. Laws Governing Providers and Access Rights

When assessing transfers, you may need to examine **destination country laws, public authority access demands, provider obligations, technical measures, and individual remedies** depending on the legal regime. Do not assume every provider in one country handles requests identically.

### 23.3. Transfer Impact Assessment (TIA) in Applicable Contexts

In some models, such as when using GDPR transfer tools requiring supplementary assessment under relevant guidance, a **TIA** can evaluate transfer scope, recipient legal landscape, enforceability via contractual/technical/organizational protections, and residual risk decisions. A TIA is a **framework-specific tool**, not a universal form name across all countries.

### 23.4. Supplementary Safeguards Do Not Replace Core Checks

Encryption, authorization, split-key, or pseudonymization can help, yet you must verify **who holds keys, who can decrypt, which data remains identifiable, and whether the recipient requires plaintext**.

### 23.5. Conclusions Need Scope and Review Expiry

A transfer decision should specify **flow, service, countries, data classes, recipients, safeguard form, limitations, and review triggers**, avoiding blanket statements like “Cloud Provider X is approved for all cases.”

## 24. Encryption, KMS, HSM, and Key Custody

### 24.1. Encryption in Transit and at Rest

Encryption in transit and at rest reduces exposure during transmission and unauthorized storage access. It is an important measure, yet **does not determine who is permitted to process data and does not prevent cross-border transfers**.

### 24.2. Key Management

Determine:

- Where are keys generated, stored, backed up, and rotated?
- Does the provider have key admin permissions or plaintext access?
- Which region hosts KMS/HSM, and is there replication?
- Who can grant decryption permissions, edit key policies, or export keys?
- Is there separation of duties between service operators and key authorizers?
- Do key logs/metadata contain personal information?
- During failover, how does decryption work?
- Upon service termination, how are keys and data backups handled?

### 24.3. Customer-Managed Keys Do Not Mean Nobody Else Can Read

When an application or cloud service must process plaintext to deliver features, there may still be **moments where plaintext resides in memory or outputs**. CMK/BYOK does not prove the provider/support has no architectural path to access data.

### 24.4. Confidential Computing and Split Processing

Options such as trusted execution environments or advanced cryptography can reduce certain risks, yet require evaluating **threat models, actual implementation, attestation, data regions, and service requirements**. Do not treat a “confidential” label as a legal exemption.

### 24.5. Technical Measures Must Support Purpose

If a recipient must read full profiles to print certificates, encryption at the recipient does not remove their **ability to decrypt and access contents**. Limit fields and recipient responsibilities.

## 25. IAM, Support Access, and Permission Monitoring

### 25.1. Separate Permissions by Duty

- Learning data is accessed only by roles and services that genuinely need it.
- Infrastructure admins do not automatically gain read rights to sensitive content outside duties.
- Service accounts have dataset- and region-scoped permissions.
- Support does not receive the entire database by default.
- Departing staff, expired contractors, or team transfers must have access revoked.
- Break-glass access is time-bound and reviewed.

### 25.2. Region Is Not an Identity Control

An account with global permissions can read resources via API even if data is stored in a specific region. Apply IAM at both **control plane and data plane**, testing cross-account/cross-tenant isolation and scoped role bindings.

### 25.3. Remote Access Requires Evidence

During support sessions from another country, depending on risk, record **who, role, purpose, resource, time, permissions, scope, and key actions**, without copying raw PII into logs.

### 25.4. Avoid Excessive Monitoring

Logging access audits is necessary for security/governance, yet logs may contain employee personal data. Apply minimization, permissions, retention, and appropriate notices.

### 25.5. Test Permissions When Configuration Changes

A service upgrade or adding a new account/subscription may alter **role bindings, support grants, public ACLs, or service principals**. Use policy-as-code, IaC diffs, and regression tests.

## 26. Network, Egress, and Regional Connectivity

### 26.1. Egress Controls

Network policies, firewalls, private endpoints, proxies, service control policies, egress gateways, or equivalent controls can **restrict allowed destinations**, provided platform capabilities are understood.

### 26.2. Domain Does Not Equal Country

A domain name or endpoint IP does not pinpoint **where data is actually processed, stored, logged, or who the real recipient is**. Use network traces as supporting evidence, not replacements for contracts/product documentation and config audits.

### 26.3. Private Link Does Not Automatically Keep Data in One Country

Private connectivity reduces public internet exposure, but does not ensure that **the destination service or downstream systems** process data in the same country. Trace data flows across backend and vendor boundaries.

### 26.4. TLS Does Not Replace Transfer Conditions

TLS protects transmission over the network; it **does not prevent data from being transferred or prevent the recipient from reading plaintext after decryption**. Assess purpose and legal safeguards.

### 26.5. Live Testing

Network tests must cover **normal requests, errors, retries, failovers, mobile SDKs, analytics, support, and external APIs**, without using real personal data as canaries.

## 27. Policy-as-Code and Region Configuration

To prevent region drift, embed **allowed regions, forbidden replications, and service configurations** into CI/CD or governance platforms.

### 27.1. Illustrative Policy Example

~~~yaml
cloud_privacy_region_policy:
  policy_id: learning_personal_data_region_control_v1
  status: draft_pending_approval
  scope:
    environment: production
    data_class:
      - learner_identity
      - course_progress
      - learner_submissions
  approved_regions:
    - region_A_placeholder
  prohibited_without_review:
    - deploy_managed_database_outside_approved_regions
    - enable_cross_region_replication
    - export_snapshot_to_unapproved_account
    - enable_global_logging_with_raw_personal_data
    - send_support_dump_to_external_vendor
    - use_unreviewed_ai_endpoint
  approved_transfer_records:
    - transfer_inventory_reference_required
  controls:
    prevent_unapproved_region_deployments: true
    data_contract_required_for_external_events: true
    no_raw_pii_in_diagnostics: true
    export_requires_approved_purpose: true
    support_access_requires_expiring_grant: true
  exceptions:
    approval_required: true
    risk_review_required: true
    expiry_required: true
  evidence:
    infrastructure_change_review: required
    deployed_region_inventory: required
    replication_configuration_snapshot: required
    vendor_terms_version: required
    test_report_reference: required
  release_gate:
    active: false
    blocker: no_approved_legal_and_architecture_decision
~~~

**This is a template, not real regions or legal decisions.** In real use, each placeholder field must reference specific approved regions and services. Systems should **block deployment if no effective policy exists** per defined risk levels.

### 27.2. Policy Does Not Replace Classification

If an application tags a sensitive dataset as “public” or creates services outside the IaC pipeline, policies may fail to protect it. Require **data classification, discovery, and coverage**.

### 27.3. Service-Specific Policies

A regional database and a global identity service have different characteristics. Do not blindly apply “every resource must be region-pinned,” causing misconfigurations or ignoring real global services.

### 27.4. Exceptions Must Have a Lifecycle

Temporarily enabling replication to region B requires **purpose, authority, duration, safeguards, auditing, and a termination plan**, not permanent allowlist entries.

## 28. Pre-Deployment Release Gate Pseudocode

~~~text
function evaluateCloudPrivacyRelease(change, serviceCatalog, policy):
    if policy is missing or policy.status != "approved":
        return BLOCK_RELEASE("privacy_policy_not_approved")

    affectedData = classifyDataFlows(change, serviceCatalog)

    if affectedData is unknown:
        return HOLD_FOR_DISCOVERY("unclassified_data_flow")

    paths = enumerateDataFlowPaths(
        sourceSystems = change.sources,
        destinationServices = change.destinations,
        replicas = change.replicationTopology,
        telemetry = change.observabilityServices,
        support = change.supportAccess,
        vendorSubprocessors = serviceCatalog.subprocessors
    )

    for each path in paths:
        transferAssessment = findValidAssessment(
            purpose = path.purpose,
            dataClasses = path.dataClasses,
            origin = path.origin,
            destination = path.destination,
            recipient = path.recipient,
            serviceVersion = path.serviceVersion
        )

        if pathNeedsCrossBorderReview(path) and not transferAssessment:
            return BLOCK_RELEASE("missing_transfer_assessment")

        if not policyPermitsPath(policy, path):
            return BLOCK_RELEASE("unapproved_region_or_recipient")

        if not dataContractAllowsFields(path):
            return BLOCK_RELEASE("excessive_data_fields")

        if pathHasUnmanagedRetentionOrAccess(path):
            return HOLD_FOR_REVIEW("retention_or_access_gap")

    return ALLOW_WITH_AUDIT_METADATA(
        decisionReference = policy.approvalId,
        approvedPaths = paths.ids,
        expiryOrReviewDate = policy.reviewDate
    )
~~~

### 28.1. Pseudocode Describes Mechanism Only

No full execution library exists in this example. You need an **accurate service catalog, data-flow discovery, contract reconciliation, policy engine, change handling, ownership, and tests** tailored to the system.

### 28.2. Do Not Equate Flow Discovery with Lawfulness Assessment

A network detector can spot endpoints without knowing legal roles, purposes, or retention. **Legal decisions must be supplied by competent authorities**, not inferred from IPs/regions.

### 28.3. Unclassified Data Is a State Requiring Handling

Do not default to “non-personal” simply because the system lacks data classification. When risk is significant, **block or review instead of auto-approving**.

## 29. Proving Live Configuration with Evidence

An assessment is trustworthy only when it describes **the system actually running**, not just an aspirational diagram.

### 29.1. Types of Evidence

| Evidence | Supports Conclusions About | Limitations |
| --- | --- | --- |
| IaC template/plan | Deployment intent for regions and replication. | Does not guarantee live state matches the plan. |
| Live configuration snapshot | Service state at observation time. | Can change after snapshot. |
| Service documentation | Product commitments and architecture. | Contains exclusions, versions, or scopes. |
| DPA/product terms | Roles and obligations of parties. | Does not prove all configurations are right. |
| Vendor subprocessor list | Disclosed sub-recipients. | Must check version and product scope. |
| Audit/access logs | Observed operations by users/systems. | Missing logs do not prove absence of access. |
| Data-flow/network tests | Certain actual transit paths. | Does not necessarily reveal vendor backends. |
| Backup/restore tests | Restored data and topology in tests. | Does not prove all rare DR scenarios. |
| DSAR/deletion runbook tests | Handling state across copies. | Must check outcomes and exceptions. |
| Legal/Privacy decision | Conclusions under assessed law and scope. | May expire after major changes. |

### 29.2. Versions Matter

Record **date, service version, region, SKU/tier, provider terms version, IAM policy version, change request, and owner**. Do not use a year-old configuration screenshot to vouch for a service whose provider changed.

### 29.3. Evidence Must Minimize Data

Audits/traces can hold personal data. Keep **reference IDs, test outcomes, policy versions, and configs** instead of capturing full user records.

## 30. Post-Deployment Drift Monitoring

Cloud architectures continually shift due to IaC, console clicks, failovers, autoscaling, migrations, SDK updates, and provider term changes.

### 30.1. Drift Indicators

- New resources deployed in unlisted regions.
- Cross-region replication or backup copies enabled.
- Buckets or snapshots shared with out-of-scope accounts.
- Logs/APM changing endpoints or storage regions.
- AI models changing services/regions.
- CDNs starting to cache private content.
- Support staff receiving grants from unapproved groups/regions.
- New subprocessors processing different data.
- New global features auto-enabling.
- Retention in one region exceeding decisions.
- DR runbooks using regions different from assessments.
- Data subject deletions not propagating to replicas or restored snapshots.

### 30.2. From Alert to Action

A region drift alert needs **resource ID, data category, purpose, expected/actual regions, owner, timestamp, impact scope, and response decision**. Do not copy raw personal data into incident alerts.

### 30.3. Do Not Rely on a Single Dashboard

Services may span multiple **accounts, subscriptions, projects, vendor orgs, and environments**. Check inventory coverage rather than assuming one account’s management tool covers every SaaS employees use.

### 30.4. Periodic and Event-Driven

Periodic reviews help, but changes in **region, data class, API endpoints, vendors, or purposes** should trigger reviews earlier than the next scheduled cycle.

## 31. Multi-Region Testing with Synthetic Data

A valuable test verifies **actual data flows and failure conditions**, not just viewing a region config in the console.

### 31.1. Synthetic Test Dataset

You can prepare:

- Synthetic Tenants A and B.
- Synthetic learners with test identifiers.
- Submissions containing synthetic canary strings, with no real personal info.
- Synthetic support tickets with fake sensitive fields.
- An API returning test data and emitting events.
- A simulated backup/DR job or pipeline, with an owner.
- A simulated support session granted time-bound access.
- A synthetic record marked deleted/restricted to test restores.

No real emails, real IDs, real medical records, or production tokens are needed.

### 31.2. Normal-Condition Tests

| Test | Expected |
| --- | --- |
| Create database/storage | Only approved regions for the scoped data category. |
| Store files and metadata | Storage and derivatives match the data-flow map. |
| Send analytics | No fields outside data contract; region/destination approved. |
| App calls AI | Endpoint, data classes, and logging match decision. |
| Support access | Only approved accounts/roles/durations. |
| File exports | Do not leak to out-of-scope vendors/regions. |
| KMS/secrets | Permissions, locations, and backup mechanisms match architecture. |
| DSAR test | Identifies relevant copies using synthetic data. |

### 31.3. Negative-Path Tests

- Attempt deploying a replica to an unapproved region: policy gate must act per decision.
- Attempt enabling global APM logging with request bodies: no raw PII sent outside contract.
- Attempt uploading a support dump with a canary: detected or blocked per workflow.
- Attempt adding a service account with cross-account read rights: do not over-provision.
- Attempt changing AI/vendor endpoint: review trigger fires.
- Attempt changing DNS/routes/failover: resulting data paths remain within scope.
- Attempt restoring an old snapshot: deletion/restriction states are reapplied.
- Attempt sending files via email instead of approved channel: not treated as an approved flow.
- Attempt reducing user permissions while job runs: do not deliver out-of-scope results.
- Attempt adding a sensitive column to schema: transfer data contract does not auto-expand.
- Attempt disabling diagnostic logs in UI while APM still logs: test verifies actual transmission.
- Attempt throwing errors with signed URLs: audit does not retain still-valid secrets.

### 31.4. Failover/DR Testing in Safe Environments

Evaluate **failover control paths**, where data will appear, recovery keys, accounts, and authorized restore operators; do not trigger DR in production to “prove” compliance without authorization. Simulate or run game days within approved scopes.

### 31.5. Tests Cannot Prove All Vendor Backends

You cannot inspect an entire provider’s infrastructure with a packet capture alone. Combine **contractual evidence, official documentation, independent audits, live configurations, and first-party tests**, explicitly noting limitations.

## 32. Gherkin: Acceptance Criteria for Multi-Region Cloud

~~~gherkin
Feature: Restrict personal data processing by approved regions and flows

  Scenario: Deploy database in an approved region
    Given the policy allows learner data in illustrative Region A
    And the policy is approved for the corresponding purpose and data class
    When the pipeline proposes creating a database in Region A
    Then the system enforces the policy per service and data class
    And records the deployed configuration version
    And does not auto-enable replication to unapproved regions

  Scenario: Deploy in an unapproved region
    Given identity data is approved only for Region A
    When a new config proposes deploying that data in Region B
    Then the release is blocked or routed for review per approved policy
    And the event record contains no raw personal data
    And status does not automatically change to approved

  Scenario: Cross-region backup enabled post-release
    Given the app is storing data in Region A
    When a job configures an additional backup copy in Region C
    Then the inventory triggers a processing-location change event
    And assessment and approval verification are required for that scope
    And the system does not inherit Region A's approval by default

  Scenario: Application error contains synthetic personal data
    Given a test request contains a synthetic canary in a support field
    When the API generates a crash report or trace
    Then payloads sent to observability include only approved fields
    And the canary is not sent to out-of-scope vendors
    And configuration and receiving region evidence are recorded per observability capability

  Scenario: Switch AI service endpoint
    Given the learning recommendation feature was approved for AI endpoint A
    When configuration proposes switching to AI endpoint B
    Then a review of data, region, recipient, and retention opens
    And the old assessment is not reused automatically if scope changed

  Scenario: Remote support access expires
    Given a support session has a defined scope and duration
    When the grant expires
    Then subsequent access requests are denied per policy
    And the audit retains minimal metadata about expiration
    And no extra personal data dumps are created in tickets

  Scenario: Restore from an old backup
    Given synthetic data of learner X was deleted within scope
    And a pre-deletion backup exists per policy
    When restoring in an authorized test environment
    Then the system reapplies the appropriate deletion/restriction state
    And does not auto-sync X's data to unauthorized consumers

  Scenario: Vendor updates processing region
    Given a cloud service has a region configuration and product terms version
    When the vendor announces a data location or subprocessor change
    Then the accountable team reviews the impact on relevant flows
    And records the new decision, conditions, and version
~~~

Scenarios use **hypothetical Regions A/B/C**. They are technical test templates, not substitutes for verifying applicable laws, contracts, and flow necessity.

## 33. Data Subject Rights in Multi-Region Architectures

A valid rights request can affect **source databases, backups, replicas, caches, search indexes, AI features, support data, and data-receiving vendors**.

### 33.1. Access and Copies

When an individual requests information, identify **in which systems their data resides**, including backup regions and receiving vendors. Content and exceptions depend on law; do not send multi-user dumps from all regions to one individual.

### 33.2. Rectification

Fixing a name in the primary database does not fix certificate files at a vendor, search results, or analytics copies. Identify **lineage and places needing updates/restrictions per decision**.

### 33.3. Deletion/Restriction

A valid request may require handling:

- Source records and active replicas.
- Object storage, images, and metadata.
- Search indexes, caches, and events/outboxes.
- Exported files and warehouses.
- Prompt logs or inferred outputs if within scope.
- Recipients, processors, and subprocessors.
- Backups and mechanisms preventing resurrection after restore per valid schedules/exceptions.

Do not promise “instant deletion from all backups” if architecture or law dictates otherwise. Establish **evaluated scopes, timelines, exceptions, owners, and verification evidence**.

### 33.4. Consent and Purpose Choices

If an optional purpose genuinely relies on consent, choice changes must affect **producers, consumers, and cross-region jobs** per policy. Do not merely toggle a UI checkbox while batch exports keep running.

### 33.5. Representatives and Children

Cases involving representatives or children’s data require checking **authority, scope, rights, and special conditions**. A DSAR request traversing another region is also a transfer activity requiring review under applicable frameworks when relevant.

### 33.6. Tracking Recipients Within Reasonable Scope

A good transfer inventory identifies **where relevant data resides**, yet should not expand into an excessive individual behavioral tracking system beyond necessary purposes.

## 34. Responding When Data Is Discovered in an Unexpected Region

For example, Security detects snapshots containing learner profile data in region B even though the decision permitted only A.

### Step 1 — Confirm the Signal

Identify resource, account, region, timestamp, data categories, and observation source. Do not copy the entire snapshot into another environment to “peek at it.”

### Step 2 — Contain

Depending on authority and operational safety, **prevent new copies, restrict permissions, halt pipelines, disable exports, or isolate subsystems**. Do not arbitrarily delete evidence needed for investigation.

### Step 3 — Scope

Check:

- Datasets and how many data subjects may be affected.
- Source/destination regions, services, accounts, transfer channels.
- Recipients/staff with permissions.
- Was data stored/read/downloaded, or only provisioned?
- Backups, replicas, logs, caches, and onward transfers.
- Start, detection, and remediation timestamps.
- Commitments/contracts and current approval records.

### Step 4 — Assess Obligations and Impact

Privacy/Legal/Security together with owners decide **configuration drift severity, privacy risks, incident obligations, and notifications/reports if any** under applicable law. Do not conclude “no action needed because nobody looked” when logs are insufficient.

### Step 5 — Handle Data and Services

Per substantiated decisions, narrow scope, move/restrict/delete copies, update contracts/policies where appropriate, or discontinue the feature. **Do not edit documentation to retroactively legitimize out-of-condition transfers.**

### Step 6 — Fix Root Cause

Identify IaC, console drift, overbroad permissions, default backups, SDKs, vendor terms, failover runbooks, or missing change reviews. Add policies, tests, monitoring, and ownership.

### Step 7 — Verify and Close

Verify live post-fix state, copies and regions, vendor handling results, exceptions, and residual risks. Record minimal evidence; do not close simply because a PR merged or a flag was flipped.

## 35. Case Study A: Database in One Region, Logs in Another

**Hypothetical Context:** A learning platform deploys its user database in Region A to match approved design. The SRE team enables APM in Region B to analyze latency. The logger records search URLs, emails, and support notes in span attributes.

### 35.1. Where Is the Problem?

- Personal data may have been **sent to a service in B**.
- The APM vendor may retain logs and allow support staff access.
- “Performance monitoring” purpose does not require full text/emails.
- Data may enter alerts, search indexes, and exports.
- A policy inspecting only database A misses this.
- Transfer, transparency, recipient, and retention obligations may apply under law.

### 35.2. Evaluating Options

| Option | Benefit | Must Check |
| --- | --- | --- |
| Collect aggregated metrics only | Minimal personal data. | Sufficient for incident troubleshooting? |
| Allowlist-based logging | Limits raw payloads/IDs. | Do middleware, SDKs, and error paths comply? |
| Properly scoped regional APM | Reduces processing locations. | Are there exceptions for metadata, support, and global services? |
| Collect only in test environments | Reduces production data. | Resolves real production issues? |
| Review necessary log transfer | Substantiated decision. | Obligations, vendor, retention, and individual rights. |
| Disable/limit APM | Stops excess sending path. | What alternative monitoring ensures operations? |

### 35.3. Sample Remediation Plan

1. Stop writing raw inputs into logs/APM if within prohibited scope.
2. Reconcile metadata and timeframe of logs received in B.
3. Determine transfer conditions and vendor responsibilities.
4. Handle existing data per decision, not just fixing code.
5. Test requests with synthetic canaries across 2xx, 4xx, 5xx, crash, and retry.
6. Check log sinks, alerts, dashboards, and live retention.
7. Update data-flow map and create triggers when observability config changes.

### 35.4. Lesson

A diagram saying “database in A” is insufficient to claim **all personal data of the learning feature is in A**. Check logs and auxiliary systems.

## 36. Case Study B: Cross-Border DR for Service Continuity

**Context:** A training platform must maintain access during exams. Initial architecture has the database in Region A; the infrastructure team proposes synchronous replication to Region B in another country.

### 36.1. Business Objectives

- Reduce downtime.
- Reduce data loss when A is unavailable.
- Meet submission monitoring/recovery needs.

The objectives are valid at a business level, but **do not automatically permit copying all data categories to B**.

### 36.2. Data Expected to Follow the Replica

- Learner profiles and contact details.
- Submissions/grades and private content.
- Consent, rights requests, and restriction states.
- Update logs/metadata.
- Possibly legacy data or file attachments.

### 36.3. Options to Compare

- Multi-zone within the same region, if meeting RTO/RPO.
- Replica in another region within an allowed territory.
- Cross-region replication of essential datasets only, excluding unnecessary categories.
- Encrypted backups with evaluated keys and governance permissions.
- DR only for aggregated data when workloads allow.
- Service-level degradation design instead of copying full datasets.
- Cross-border replication with appropriate assessment and safeguard mechanisms if required.

### 36.4. Decisions Must Be Conditional

If choosing B, record **datasets, DR purpose, region/country, processing/storage, keys, authorized restore personnel, retention, statutory transfer mechanisms, and deletion/DSAR testing methods**.

### 36.5. Safe Game Day

Test with synthetic data or a scoped environment, recording:

- Which copies are created where?
- Can synthetic data be restored accurately?
- Which service accounts access B?
- During restore, how are current rights/restrictions preserved?
- Does failback create extra copies?
- Where do logs, queues, and alerts go during incidents?
- Is there post-test cleanup evidence?

### 36.6. Lesson

**RTO/RPO and data residency are both design requirements to balance**, never solved by ignoring data constraints. Clarify before disasters strike.

## 37. Case Study C: Learning-Support AI via a Global Service

**Context:** A platform wants to build a learning assistant. Submission data and conversation history are in Region A; the Product team selects an AI API with a global endpoint.

### 37.1. Potential Risks

- Prompts containing unexpected personal content.
- Transcripts going to an unverified processing region.
- Model logging, abuse monitoring, or support retaining data.
- Embeddings/vector indexes stored in another region.
- Attached files containing third-party data.
- Outputs inferring learner traits.
- Recipients having subprocessors and separate terms.
- Users exercising rights while caches/traces still retain data.

### 37.2. Design Questions

1. Can we send only **public lesson content and the current question** instead of full profiles?
2. Is multi-session chat history necessary?
3. Does the endpoint offer regional options and specific data processing commitments?
4. Is there logging/sampling beyond purpose?
5. Under which terms are there rights to use data for training/evaluation?
6. Might model outputs contain private third-party data?
7. Upon chat deletion, how are prompts, logs, embeddings, results, and copies handled?
8. Must notices, conditions, choices, and PIA/DPIA be updated?
9. Is there a way to disable the feature if the vendor changes regions or terms?
10. Who manages configuration, test, and contractual evidence?

### 37.3. More Viable Design

- Limit inputs by purpose.
- Do not automatically attach unnecessary learner data/identifiers.
- Enforce authorization on retrieved documents (RAG).
- Choose regions/services with assessed suitable characteristics.
- Disable or reduce unnecessary prompt logging where supported.
- Control tools/vendors/subprocessors, retention, and DSARs.
- Test with synthetic data and monitor outputs.
- Track model/endpoint changes.

### 37.4. Lesson

**An AI service called from an app in Region A does not automatically process in Region A.** Track inputs, model services, outputs, logs, embeddings, and recipients.

## 38. Multi-Region Vendor Due Diligence Questionnaire

Adapt this questionnaire **to service type and risk**; do not merely send a generic table and treat it as complete.

### 38.1. Data Location

- In which regions is customer content stored per product/SKU?
- Does the service have **global/non-regional** or multi-geography components?
- Which backups and copies may reside outside the selected region?
- Are there automatic failover paths elsewhere?
- Which data types fall outside data residency commitments?
- Can storage locations/regions change after pricing, version, or upgrade changes?

### 38.2. Data Access

- Where are support personnel located and under what scenarios do they access?
- Are there just-in-time access, logging, approvals, and time limits?
- Can out-of-region remote access be prohibited contractually/technically?
- Do global vendor systems process personal metadata?
- Which subprocessors can access data or metadata?

### 38.3. Security and Keys

- How is data encrypted in transit and at rest?
- Who can decrypt and administer keys?
- Where do keys reside, and are there DR copies?
- Are customer-managed keys/HSM supported, with what limits and costs?
- Are there controls limiting exports, support dumps, and out-of-scope sharing?
- Do audits and incident response provide necessary evidence?

### 38.4. Lifecycle

- What is the retention of files, logs, telemetry, support tickets, and AI prompts?
- How do data deletion/return operate upon service termination?
- Are backups/replicas deleted or restricted per policies and exceptions?
- Are deletion certificates/confirmations provided with scope/limitations?
- Which systems can DSAR/rectification reach?
- What is the process for updating subprocessors and regions post-signing?

### 38.5. Legal and Governance

- What are the parties’ roles per data processing type?
- What are the DPA/product terms and exclusions?
- How are cross-border mechanisms/conditions under applicable law supported?
- Which audit/assessment records and attestations can be provided?
- Which feature/region changes require prior review?
- If conditions are unmet, can features be disabled or data exported?

**Marketing explanations do not replace technical evidence and scoped contracts**; unclear answers should be recorded as open questions with owners and blockers if impacting deployment.

## 39. Practical Scenarios

### Scenario A — Domestic Region Selected, Global CDN Used

An app stores records in an approved location, but certificate URLs and learner photos are cached across CDN edge nodes in multiple countries.

**Question:** What points must be checked?

**Hint:** Classify public/private assets, cache locations and permissions, URLs/logs/cookies, TTL, purge, where edges store/access, provider, and statutory transfer conditions.

### Scenario B — Adding a Read Replica Region

The Data team enables a read replica in another country to reduce reporting latency.

**Hint:** Review purpose, actually needed data, data minimization, storage/read locations, service accounts, transfer mechanisms, retention, and deletion/restore.

### Scenario C — APM Stores Raw Requests

A DSAR-handling API logs profile contents and requester IDs to a logging vendor in another region.

**Hint:** Block raw payloads, identify transferred data, vendor region/role, incident/retention handling, test middleware and error paths.

### Scenario D — Cloud Support Requests Database Snapshot

A provider proposes sending a production dump to investigate a bug.

**Hint:** Check if synthetic data, schemas, metadata, or a limited subset works; control support access, regions, duration, keys, permissions, and approvals.

### Scenario E — Backup System Only Within the Same Geography

A vendor advertises backups within a broad geography spanning multiple countries.

**Hint:** Examine geography definition, list of possible storage locations, committed data types, replication mode, and specific requirements of applicable laws.

### Scenario F — KMS in Region A, Data Copies in B

The engineering team claims “keys are in A so data in B is not a transfer.”

**Hint:** Data is still stored in B; examine decryption permissions, plaintext access capability, purpose, and transfer mechanisms.

### Scenario G — Consent Withdrawn, Yet AI Job Continues

A user withdraws consent for an optional feature under defined conditions; a queue in another region keeps sending data to the model.

**Hint:** Trace purpose, decisions, and enforcement at producers/consumers, retries, cached states, handling transferred data, and related rights.

### Scenario H — Moving Tenants Between Two Organizations

A SaaS platform merges data from School A and School B in a multi-region data lake for analytics.

**Hint:** Do not just ask where it is stored; check **tenant isolation, purpose, recipients, each school’s data, inference risks, minimization, and rights**.

### Scenario I — CDN Has No Download Logs

After discovering a public misconfiguration, operations claims nobody accessed the files because no download events appeared.

**Hint:** Check logging coverage, caches, automated syncs, timeframe, and permission scope; missing logs do not prove non-access.

### Scenario J — Approved Region, New Subprocessor

A provider adds a support company in another country while the storage region stays unchanged.

**Hint:** Change review for recipient/support access, product terms, transfer conditions, and contracts; storage region does not cover all recipients.

### Scenario K — Backup Resurrects Deleted Data

When restoring to a DR region, learner records that had been deleted reappear in the warehouse.

**Hint:** Reapply deletion/restriction states, control replay, lineage, and test restores. Do not just verify deletion on the primary record.

### Scenario L — Enabling AI Preview Features

A new feature may use a different region than the GA service and carry different terms.

**Hint:** Screen product/SKU/preview conditions, logging, subprocessors, input data, risks, and decisions before enabling.

### Scenario M — “Anonymous” Data with Stable IDs

A warehouse in another region stores hashed learner IDs alongside detailed progress and study timestamps.

**Hint:** Assess re-identification capability from IDs, rare courses, timestamps, and auxiliary sources; do not assume anonymity merely because names were removed.

### Scenario N — Support Agent in Another Country Views Tickets

Tickets contain free-text health information of a learner, and vendor support has read permissions.

**Hint:** Review data type/role, whether remote access is a transfer under applicable law, minimization, support permissions, retention, and blocking excess info.

## 40. Control Quality Monitoring Metrics

| Metric | Reference Measurement | Limitation |
| --- | --- | --- |
| **Data-flow coverage** | Service flows mapped by data/purpose/region. | Do not omit SaaS, SDKs, logs, and support. |
| **Approval coverage** | Flows requiring review that have valid decisions. | Approval does not prove live config is right. |
| **Region policy compliance** | Resources in right region per policy. | Global services require separate controls. |
| **Replication drift** | New copies/backups outside inventory. | Must monitor accounts, vendors, and environments. |
| **Telemetry minimization** | Logs/traces sending no fields outside contracts. | Evaluate error paths and SDKs too. |
| **Remote access governance** | Support sessions have purpose, scope, expiration. | Logs do not prove users did not screenshot/copy. |
| **Subprocessor change review** | Vendor changes assessed on time. | Must know versions and service scopes. |
| **Deletion propagation** | Ratio of systems/copies handled per decision. | Backups and retention exceptions may differ. |
| **DR test coverage** | Failover/restore tested with right regions and permissions. | Tests do not cover every rare state. |
| **Incident detection time** | From drift to substantiated alert. | Do not incentivize excessive individual surveillance. |
| **Unclassified flows** | Flows lacking clear data class/recipient. | Low numbers may reflect poor discovery. |
| **Legal assessment freshness** | Flows reviewed after service/law changes. | Do not replace real review with auto-expiry dates. |

Each metric needs an **owner, clear denominator, source, and action on deviation**. A dashboard showing 0 is insufficient if tool coverage is incomplete.

## 41. Common Misconceptions

| Misconception | Why Is It Wrong or Incomplete? | Better Practice |
| --- | --- | --- |
| “Selecting a region means all data stays solely there.” | Backups, logs, AI, support, global services may differ. | Inventory the full data flow by service. |
| “Same cloud provider means no transfer.” | Recipients, countries, and activities may change. | Assess source–destination and laws. |
| “Encrypted means no data transfer anymore.” | Encrypted data is still stored/transmitted; keys/access matter. | Review protections and obligations separately. |
| “EU boundary applies to all data types and services.” | Commitments have scopes, exclusions, product-specific terms. | Read contracts and actual data classes. |
| “Multi-AZ always means multi-country.” | Zones usually isolate infra within a region. | Verify product geography. |
| “No file download means remote support isn’t worth reviewing.” | Remote access/processing capability can matter. | Review support access under law. |
| “Only storage needs controls.” | Processing, logs, caches, metadata, recipients also matter. | Complete data-flow maps. |
| “Local region automatically ensures privacy.” | Purpose, rights, minimization, and retention still apply. | Full-lifecycle Privacy by Design. |
| “One DPA covers every feature and vendor.” | Service terms, subprocessors, previews may differ. | Review by product/version. |
| “SCCs replace all obligations in all countries.” | It is one mechanism within a specific framework. | Identify each law and its conditions. |
| “Keys in A mean data in B is no issue.” | Copies in B still exist with permissions/retention. | Assess data, keys, and recipients. |
| “Deleting in primary DB deletes everywhere.” | Replicas, backups, indexes, logs, vendors may remain. | Lineage and deletion propagation. |
| “No logs means definitely no access.” | Logging has limits and coverage gaps. | Record confidence levels and investigate. |
| “Traffic passing through foreign networks is always a transfer.” | Legal definitions differ from network routing. | Assess activities/recipients under law. |
| “Security certification makes all transfers lawful.” | Security controls do not replace legal mechanisms. | Coordinate Privacy/Legal and Platform. |
| “DR is an emergency so target region needs no review.” | DR should be assessed prior to incidents. | Approve topology and run safe game days. |

## 42. Self-Check Questions

**Q1.** How does data residency differ from transfer?

*Hint:* Residency refers to storage location within a commitment scope; transfer depends on flows, recipients, and legal frameworks.

**Q2.** Can you claim all data is in country A solely because the database is placed in A?

*Hint:* No; check backups, logs, CDNs, support, AI, control planes, and vendors.

**Q3.** Why does remote support require assessment?

*Hint:* People or entities elsewhere may access/process; obligations depend on laws and roles.

**Q4.** Do multi-AZ and multi-region mean the same thing?

*Hint:* No; they are typically two infrastructure models with different location boundaries.

**Q5.** Does encryption make a copy in region B disappear?

*Hint:* No; it mitigates certain access risks, yet the data copy still exists in B.

**Q6.** Should full learner data be sent to cloud support for debugging?

*Hint:* Consider synthetic data/metadata/limited subsets, permissions, regions, purpose, and retention.

**Q7.** Why can “logs are technical data” be a misconception?

*Hint:* Logs may contain emails, IPs, IDs, URLs, inputs, and private information.

**Q8.** Which changes must trigger a data-flow review?

*Hint:* Region, replication, service, support, AI model, vendor, subprocessor, schema, purpose, or data classes.

**Q9.** What must be done when a restore causes deleted records to reappear?

*Hint:* Reapply states and check consumers/backups per obligations, rather than only deleting again in the UI.

**Q10.** Why cannot an SCC framework be assumed applicable to all Vietnamese cases?

*Hint:* Mechanisms and legal obligations depend on each law; the EU and Vietnam have separate rulebooks.

**Q11.** Provider docs state customer content stays in geography X; is that enough?

*Hint:* Not yet; read data definitions, exceptions, service versions, metadata, support, backups, and live config.

**Q12.** Which sources should data-location testing combine?

*Hint:* IaC/live configuration, product documentation, contracts, vendor info, network/flow tests, backups/DR, audits, and legal decisions.

## 43. Multi-Region Cloud Service Checklist

### 43.1. Purpose and Data

- [ ] Purpose of each flow defined; required data minimized.
- [ ] Profiles, submissions, progress, tickets, logs, metadata, and inferences classified.
- [ ] Sources, subject groups, countries/recipients identified.
- [ ] Source-side processing or aggregation evaluated instead of raw data transfer.
- [ ] Free-text fields, third-party data, and special-requirement groups identified.

### 43.2. Architecture and Location

- [ ] Diagrams exist for data plane, control plane, telemetry/support plane.
- [ ] **Region, geography, zone, global service** identified per product.
- [ ] Storage, processing, and replication locations known for each data class.
- [ ] Backups, DR, failover, snapshots, restores, and cross-region copies reviewed.
- [ ] CDN/edge, cache, search, queues, logs/APM, email, and AI reviewed.
- [ ] Key/secret management locations and decryption permissions reviewed.
- [ ] External SDKs, SaaS, recipients, and subprocessors listed.
- [ ] Intended locations distinguished from live configs and observed locations.

### 43.3. Legal Conditions and Contracts

- [ ] Applicable legal frameworks determined by competent teams.
- [ ] Definitions of transfer, residency/localization, and exemptions reviewed by activity.
- [ ] Transfer dossier/condition requirements and PIA/DPIA assessed where relevant.
- [ ] Legal mechanisms from one country not mechanically copied to another.
- [ ] Scoped DPA/product terms/service commitments in place.
- [ ] Recipient/subprocessor roles, support access, and onward transfers clarified.
- [ ] Transparency/choices/consent in place where actually applicable.
- [ ] Retention, deletion, return, DSAR, and incident obligations defined.
- [ ] Approval and risk owner assigned; unresolved blockers not marked approved.

### 43.4. Technical and Evidence

- [ ] IAM/ABAC/resource- and purpose-based permissions enforced at source.
- [ ] Allowed regions/services and replication configs controlled by policy.
- [ ] Network/egress restricted to approved services where possible.
- [ ] Raw PII/secrets not sent into logs, tracing, crashes, or support tickets unnecessarily.
- [ ] Key management and decryption permissions evaluated per architecture.
- [ ] Manifest/configuration evidence has policy version, owner, and timestamp.
- [ ] APIs, SDKs, errors, retries, support, exports, and endpoint changes tested.
- [ ] Replicas, failover/restore tested without resurrecting rights-processed data.
- [ ] Permissions and retention reviewed in receiving/copy systems.
- [ ] Drift monitoring spans multiple accounts, environments, and vendors.
- [ ] Runbooks exist to halt transfers, handle copies, and report incidents on wrong-region detection.

### 43.5. Ongoing Operations

- [ ] Review after changes to region, service, AI endpoint, SDK, or subprocessor.
- [ ] Schedule exists to re-read provider docs and product exclusions.
- [ ] Live configuration changes checked against approved decisions.
- [ ] Owner assigned for unverified data-location backlog.
- [ ] Technical release success distinguished from verified legal compliance.
- [ ] Test evidence uses synthetic data without spreading real data.
- [ ] Every decision has scope, limitations, timestamp, and accountable person.

## 44. Summary

**Multi-region cloud providers** deliver scalability, low latency, and resilience, yet selecting a region **does not automatically define or guarantee the entire personal data processing path**. An application with its database in region A may still process information through **backups/DR, CDNs, logs, control planes, support, email, AI, vendors, and subprocessors** in other regions.

Governance therefore requires **purpose-based data mapping**, identifying **recipients/roles and relevant countries**, checking **specific laws and product commitments**, minimizing data before transfer, enforcing IAM/encryption/egress controls, and building **configuration evidence, tests, and drift monitoring**. When subject rights or systems change, **copies, secondary regions, and recipients** must be handled within actual obligation scopes.

In **SECURITY_DATA_PROTECTION_PRIVACY**, this is the practical application of **Privacy by Design** across the lifecycle: defining purpose, minimizing collection, transparent notices, sharing governance, retention/deletion, protecting rights, and cross-border impact assessments.

**Conclusion:** A well-governed multi-region architecture does not stop at “we picked the right region”; it must prove **which data is where, who can process it, which flows are permitted, which conditions were assessed, and whether the live system continues respecting those boundaries during errors, failovers, or vendor changes**.

## References and Verification Sources

These sources help learners independently verify **regulations or commitments effective at the time of application**. Do not use this reference list to replace legal counsel or contractual product terms:

1. [Personal Data Protection Law No. 91/2025/QH15 – Reference text](https://english.luatvietnam.vn/dan-su/law-on-personal-data-protection-law-no-91-2025-qh15-405135-d1.html/) – note effective dates, conditions, subjects, and procedures to verify.
2. [Decree 356/2025/NĐ-CP – Government Legal Portal](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) – verify applicable cross-border transfer assessment regulations and dossiers.
3. [GDPR, especially Chapter V – EUR-Lex](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) – mechanisms for transferring personal data to third countries under GDPR.
4. [EDPB Guidelines 05/2021, final version on Article 3 and Chapter V](https://www.edpb.europa.eu/documents/guideline/guidelines-052021-on-the-interplay-between-the-application-of-article-3-and-the_en) – guidance on identifying transfers in the GDPR context.
5. [European Commission – Standard Contractual Clauses](https://commission.europa.eu/law/law-topic/data-protection/international-dimension-data-protection/standard-contractual-clauses-scc_en) – template contractual mechanism under the EU framework, not automatically substituting other laws.
6. [Microsoft Learn – Data location FAQ](https://learn.microsoft.com/en-us/microsoft-365/enterprise/m365-dr-data-location-faq) – example of geography definitions, data at rest, and product commitment scopes.
7. [Microsoft Learn – Sovereign Landing Zone, residency controls](https://learn.microsoft.com/en-us/azure/azure-sovereign-clouds/public/overview-controls-principles) – distinguishing regional and non-regional services.
8. [AWS Well-Architected – Data Residency and Hybrid Cloud Lens](https://docs.aws.amazon.com/wellarchitected/latest/data-residency-hybrid-cloud-services-lens/drhcops03-bp02.html) – example of assessing replication within residency and DR boundaries.

**Update Note:** Before deployment, verify **current versions of legal texts, sectoral regulations, products/SKUs/regions, contract annexes, and subprocessor lists**. Regions A/B/C/D/E in this article are purely hypothetical and do not represent commitments of any specific provider.
