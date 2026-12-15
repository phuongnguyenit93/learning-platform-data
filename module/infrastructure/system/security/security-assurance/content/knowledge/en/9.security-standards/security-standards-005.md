# Data-Based Security Standards in Security Assurance

## 1. Why should security standards start with data?

A SaaS system can simultaneously hold public product marketing pages, customer profiles, invoices, integration secrets, and management reports. If all of them receive the exact same set of security rules, the organization faces two mistakes:

- **Insufficient protection:** sensitive data lands in test environments, logs, or analytics warehouses with broad access because every data source is treated identically.
- **Misaligned protection:** spending the same cost, complexity, and approval workflows on public content as on critical transaction data, even though actual risks differ.

**Data-based security standards** define **minimum protection requirements for data based on its type, sensitivity, intended purpose, consequences of compromise, lifecycle, and processing context**. The standard answers:

1. Which data is in scope and who is accountable for classification?
2. How are classification tiers or data attributes defined?
3. For each data group, **what is mandatory** during collection, storage, access, sharing, copying, backup, and deletion?
4. Which control must guarantee each requirement, where, and operated by whom?
5. Which tests and evidence allow concluding the requirement is satisfied?
6. When data, purpose, systems, or obligations change, how is the standard reapplied and reassessed?

In the **Security standard** chapter of the **SECURITY_SECURITY_ASSURANCE** module, the focus goes beyond writing rules. The module aims at **evidence-based assessment** that the system satisfies security objectives via risk analysis, requirements, controls, testing, auditing, and finding remediation. Therefore, data-based standards must create a traceability trail:

**Data asset → Classification/impact → Security requirement → Control → Verification → Evidence → Findings/risk decisions.**

> A "Confidential" label on a database table does not protect data by itself. The label holds value only when translated into **implementable, testable, and enforceable rules** across every relevant data path.

## 2. Distinguishing policy, standard, baseline, procedure, and regulation

The concepts below are frequently used interchangeably:

| Concept | Role | Example in data protection |
| --- | --- | --- |
| **Security policy** | Organization-level principles and obligations approved by proper authority. | "Sensitive data may only be processed for authorized purposes and must be protected commensurate with risk." |
| **Security standard – Internal standard** | Specific, consistent, typically mandatory requirements within a defined scope. | "Datasets labeled Restricted must enforce role/context access control, log sensitive actions, and undergo periodic reviews." |
| **Security baseline** | Baseline control set for uniform deployment across an asset class or sensitivity tier. | Baseline for object storage holding Restricted data: non-public by default, encrypted, logged, drift-checked. |
| **Procedure / runbook** | Who does what, in what order, when, and how. | Process for approving access, rotating keys, revoking access, and handling deletion requests. |
| **Guideline** | Recommendations or implementation options when multiple valid choices exist. | How to configure encryption on a specific cloud platform. |
| **Regulation / legal obligation** | Mandatory rules under effective legal scope, not chosen voluntarily by the organization. | Obligations on personal data or breach reporting where actually applicable. |
| **External standard / industry framework** | External standards or requirement sets applied via certification, contract, industry, or obligation. | ISO/IEC 27001, ISO/IEC 27701, PCI DSS within relevant scope. |

**Do not equate a standard with being certified or legally compliant.** For example, ISO/IEC 27001 specifies requirements for an information security management system; PCI DSS is a specialized set of requirements protecting payment data within scope. Merely mentioning a framework in policy does not prove the system satisfies it. Exact editions, obligations, and applicability scopes must be verified from effective texts and appropriate specialist counsel.

### Two meanings of "data-based standards"

In security governance, this phrase can encompass two complementary layers:

1. **Data-centric internal standards:** internal standards varying by classification, data type, and impact level of each data asset.
2. **Data-type-specific obligations:** specialized requirement sets imposed by law, contracts, industry rules, or partner commitments for **a specific category of data**.

Organizations must combine both layers. **Internal standards must not lower mandatory requirements**, yet should not assume all data falls under a single regulation.

## 3. Defining data assets and applicability scope

Before applying standards, you must know where data resides. A **data asset** may be a table, collection, object, dataset, event stream, or data product with a defined purpose and owner.

### Minimum data inventory attributes

| Attribute | Governance question | Example |
| --- | --- | --- |
| **Data asset ID / name** | What is the dataset's stable identifier? | CUSTOMER-CONTACT-001 |
| **Data owner / steward** | Who defines requirements and who maintains metadata? | Customer Operations / Customer Data Steward |
| **Purpose of use** | Why is the data collected, processed, or shared? | Supporting delivery and resolving customer requests |
| **Types, fields, subjects** | What is the data; does it include personal, payment, or trade-secret data? | Name, email, phone number, address |
| **Classification label** | What is the sensitivity and CIA impact? | Confidential; high confidentiality, medium availability |
| **Storage locations and copies** | Where does data sit and flow? | CRM production, search index, cache, analytics, backup |
| **Recipients and vendors** | Who processes data outside the origin system? | Notification service, shipping carriers |
| **Controls and evidence** | Which protection requirements apply and how are they verified? | AUTHZ-CUST-01, ENC-CUST-02, audit evidence |
| **Retention and lifecycle** | How long is it kept and by what mechanism deleted? | Retention schedule approved per purpose/obligation |
| **Version and triggers** | When does data or context change? | Added fields, partners, storage regions, new purposes |

Data assets should link to **data lineage**: origin → transformation → staging store → consuming app → export/sharing → backup copy. Labeling only the primary database leaves CSVs exported to email or object storage without equivalent controls.

### Data owner vs. system owner

The **Data owner** is accountable for how data is classified, used, and protected within delegated authority; the **system owner** is responsible for the service processing the data; the **control owner** is responsible for a security control. The three roles coordinate on the same data yet do not automatically replace one another. A data owner is not automatically authorized to run production queries or approve all legal exceptions.

## 4. Classification by sensitivity and CIA impact

A common scheme uses **Public – Internal – Confidential – Restricted**. This is an **internal classification example**, not a mandatory labeling scheme for every organization.

| Illustrative tier | Description | Example | Protection direction |
| --- | --- | --- | --- |
| **Public** | Approved for broad public release. | Published price list, public marketing docs. | Protect integrity, publication source, and appropriate availability; do not assume "no security needed." |
| **Internal** | Internal or authorized-party use only; disclosure impact usually limited. | Operational procedures, routine project docs. | Basic access controls, restrict external sharing, appropriate storage protection. |
| **Confidential** | Disclosure or modification may cause significant harm. | Customer records, non-public contracts, sensitive business reports. | Least privilege, sharing limits, appropriate encryption, auditing of sensitive actions, and reviews. |
| **Restricted** | Severe impact if leaked, altered, or lost; strict scope and usage rules. | Critical signing keys, highly sensitive data, or mission-critical business records per org criteria. | Strict need-to-know access, separation of duties, key protection, high-assurance monitoring/verification, authorized exception handling. |

**Sensitivity is not solely confidentiality.** A published price list may have low **Confidentiality** yet high **Integrity** if tampered prices cause heavy losses. Safety-controller telemetry may have very high **Availability/Integrity** even with zero personal data.

### CIA matrix can be separate from the overall label

Example assessment of data assets:

| Data asset | Confidentiality | Integrity | Availability | Explanation |
| --- | :---: | :---: | :---: | --- |
| Public intro page | Low | Medium | Medium | Public content, yet unauthorized edits mislead and harm reputation. |
| Customer contact record | High | High | Medium | Exposure or altered addresses carry consequences; some functions tolerate brief outages. |
| Order/payment state | Medium–high | Very high | High | Tampering or unavailability disrupts transactions and reconciliation. |
| Private signing key | Very high | Very high | Per consuming system | Key exposure enables forged signatures; alteration/loss also causes major harm. |

These levels are for learning only. Organizations must define **impact criteria, reference examples, aggregation rules, approval authorities, and review cycles**. Labels should never be picked solely by table name or an engineer's intuition.

### Classification must consider context and data aggregation

A seemingly low-sensitivity field can become sensitive when linked with other sources. Aggregate reports can expose a tiny group; data stripped of direct identifiers may still permit re-identification via linkage. When **datasets are combined, repurposed, or moved into an environment with different permissions**, the Data owner must re-evaluate sensitivity and control levels.

## 5. Building baselines from classification instead of generic slogans

Standards can establish a **minimum requirement matrix** by data tier. The table below is an illustrative guide, **not a mandatory standard or legal compliance bar**. Concrete conditions must be approved in organizational policy.

| Domain | Public | Internal | Confidential | Restricted |
| --- | --- | --- | --- | --- |
| **Access** | Public after publication approval; restricted write access. | Internal/authorized identities. | Least privilege, role/context authorization, reviews. | Strict need-to-know, restricted privileges, and formal approvals. |
| **Encryption/keys** | Appropriate channel and integrity protection. | Platform/transport-appropriate encryption. | Encryption in transit/at rest per approved standard; separated key management. | Tightly controlled encryption and key access; verify full key lifecycle. |
| **Logging** | Log publication changes and integrity-impacting actions. | Access/change logging per risk. | Audit sensitive actions and critical data retrievals. | Stricter auditing/monitoring, protected evidence, risk-aligned reviews. |
| **Sharing** | Publish only authorized versions. | Bounded sharing for valid purposes. | Approve recipients, fields, channels, and purposes. | Dedicated restricted sharing workflow; limit copying and downloads. |
| **Test/analytics** | Verify provenance and integrity. | Synthetic data unless real data required. | Minimize, mask/pseudonymize where appropriate; verify at target. | Prefer synthetic; real data only with special approval and safeguards. |
| **Backup/recovery** | Depends on availability/integrity needs. | Per service BIA. | Combine backup data security and recovery requirements. | Drills with high-risk scope, protected copies/keys, integrity checks. |
| **Retention/deletion** | Per purpose, contract, and obligations. | Approved retention schedule. | Limit retention; handle copies and deletion evidence. | Strict lifecycle governance, holds/exceptions, deletion permissions, and trails. |

**Do not use this table as a context-free yes/no checklist.** For example, Public data still needs backups if it supports a vital process; a Confidential record might require minutes-level recovery while a rarely accessed Restricted record has different availability needs. Baselines require **common mandatory elements** plus **adjustments per CIA impact, risk, and obligations**.

### Requirements must have verifiable criteria

**Vague requirement:** "Restricted data must be well protected."

**Verifiable requirement:** "In-scope Restricted datasets must not be configured for public access; all read and export permissions must be granted to approved identities/roles with expirations or reviews per applicable rules; all policy changes must emit audit events and trigger drift detection."

Supporting this claim requires **asset inventory, effective permission configs, unauthorized access tests, change logs, approval records, and drift-handling evidence**.

## 6. Standards by data type and specialized obligations

General classification does not replace industry-specific requirements or obligations tied to a particular data category.

| Data type/context | Questions to review | Impact on internal standard |
| --- | --- | --- |
| **Personal data** | Is there data relating to identified/identifiable individuals? Which purposes, rights, sharing, and retention apply? | Coordinate with privacy/legal on processing purpose, access limits, retention, recipients, and data-subject rights as applicable. |
| **Payment data** | Does the system store, process, or transmit payment account data within scope of stakeholder standards/programs? | Assess applicability of payment standards such as PCI DSS where relevant; constrain data flows and avoid unnecessary storage. |
| **Health/medical data** | Is there sensitive health info with jurisdiction/sector-specific obligations? | Strict classification, purpose/access limits, auditing, retention, and legal advice per scope. |
| **Trade secrets and IP** | What is the impact if designs, models, or research data are copied without authorization? | Restrict bulk downloads/exports, control third-party collaboration, track changes. |
| **Cryptographic keys/secrets/credentials** | Could key exposure allow impersonation, decryption, or access to other resources? | Do not treat like ordinary business data; require dedicated secret/key management, restricted usage, and key lifecycles. |
| **Critical operational data** | Would tampering or loss disrupt supply chains, payments, or safety? | Integrity, recovery, and reconciliation may outrank confidentiality labels. |

Names like **ISO/IEC 27001**, **ISO/IEC 27701**, **PCI DSS**, or personal data regulations only help **identify requirement sources to consider**; they do not share identical scopes and do not automatically apply to every system. Exact versions, obligations, clauses, and compliance evidence must be determined from the organization's current documents, contracts, and applicable jurisdictions.

### One dataset subject to multiple requirement sources

If an export file contains both transaction info and personal data, the organization must examine:

1. Internal baseline by classification tier.
2. System and customer contractual requirements.
3. Actually applicable legal/industry obligations.
4. Additional risk-assessment requirements if impact is high.

When requirements appear to conflict (e.g., retaining data for an obligation while minimizing retention), **do not pick the easiest requirement yourself**. Clarify purpose, applicability basis, data, and retention period with authorized parties, then record the decision and limits.

## 7. Data lifecycle: enforcing standards at every point

Data frequently traverses multiple systems and changes formats. A data-based standard must apply at **ingestion, storage/access, transfer/sharing, backup, and deletion**.

~~~mermaid
flowchart LR
    A["Collection / creation"] --> B["Classification + Catalog"]
    B --> C["Storage / processing"]
    C --> D["Copying / sharing"]
    D --> E["Retention / Archival"]
    E --> F["Deletion / Destruction / Anonymization"]
    C --> G["Review + Evidence"]
    D --> G
    E --> G
    G --> B
~~~

| Stage | Data-based rules to answer | Suitable evidence |
| --- | --- | --- |
| **Collection/creation** | Which fields are genuinely needed? Are source, purpose, and usage rights defined? | Schemas, data inventory, purpose assessments, API/form designs. |
| **Classification/catalog** | Are label and CIA impact approved? How is new/transformed data labeled? | Catalog, owner decisions, sample checks, or automated rules. |
| **Storage/processing** | Do permissions, encryption, keys, logging, and integrity meet the baseline? | Configs, IAM, encryption/KMS, authorization tests, audit logs. |
| **Copying/export/sharing** | Do copies inherit requirements? Are recipients, purposes, fields, and durations approved? | Data transfer register, export tests, contracts/decisions, target configs. |
| **Backup/recovery** | Are copies protected; are restores tested against targets? | Backup configs, restore drills, RTO/RPO measurements, data reconciliation. |
| **Retention/archival** | Do schedules, storage tiers, and holds/exceptions follow rules? | Retention schedules, job results, legal-hold records. |
| **Deletion/destruction/anonymization** | Are source data, copies, and recipients handled within exact scope? | Request logs, deletion results, target checks, backup limitations. |

### Labels may need inheritance or re-evaluation

When Confidential data has selected fields extracted into a report, the output does **not automatically** become Public. Remaining information, inference risks, and audience must be assessed. Conversely, a document approved for publication may change classification when a public edition is created under an authorized process.

Inheritance rules do not always mean "take the highest label" in all cases; to downgrade a label after transformation or aggregation, there must be **criteria proving the output no longer carries corresponding risks**, an authorized owner, and verification evidence.

## 8. Data-based access control standards

Access rights should never rely solely on "logged in" or "inside the internal network." Standards must define **subject, action, data, purpose, and context**.

### Distinguishing Authentication, Authorization, and purpose

- **Authentication:** Which identity originates the request according to a trusted source?
- **Authorization:** Which specific actions may that identity perform on which resources?
- **Purpose/need-to-know:** Does the operation align with an approved purpose?
- **Accountability:** Can we tell who requested, who granted, when, and with what outcome?

For example, support staff may view the delivery address of a ticket they are handling, yet lack permission to **export the entire customer database**. A valid token does not confer permission to read every object or cross tenant boundaries.

### RBAC, ABAC, and object-level authorization

**RBAC** assigns permissions by role; **ABAC** evaluates attributes such as data classification, tenant, environment, purpose, session state, or device; **object-level authorization** checks permissions per object instance. They can complement one another.

Conceptual rule example, **not an executable policy engine**:

~~~text
ALLOW READ(customer_contact) IF
    principal.authenticated
    AND principal.tenant_id == customer_contact.tenant_id
    AND principal.role IN approved_roles
    AND customer_contact.classification <= role.allowed_classification
    AND request.purpose IN approved_purposes
ELSE DENY
~~~

The classification comparison symbol is meaningful only if the organization defines **label ordering and additional conditions**. In practice, checking "lower classification level" **is not enough** to grant access: tenant, object, action, purpose, and other mandatory restrictions must still bind.

### Verifying authorization standards

Test both **valid cases** and **cases that must be denied**:

- Tenant A user reads authorized objects within scope A, denied objects in B.
- Read-only role cannot modify, delete, or export.
- Service account holds only job-required permissions, not unbounded operator rights.
- Expired or revoked permissions no longer permit access via sessions, caches, download links, or alternate APIs per applicable requirements.
- Paths via GraphQL, batch, file exports, brokers, and object storage do not bypass policy.

**Evidence:** approved permission matrix, IAM configs, object/tenant negative test results, periodic access reviews, provisioning/revocation audits, and deployment evidence.

## 9. Encryption, key management, and protecting data in use

Data-based standards must specify **which risk encryption mitigates** and who governs keys, rather than simply mandating "turn on encryption."

### 9.1. Data in transit

Sensitive data traversing untrusted networks must be protected with **organization-approved protocols and configurations**, peer verification where appropriate, and restrictions on disallowed paths. For internal traffic, assess trust boundaries rather than assuming safety merely from running in the same cluster.

**Evidence:** endpoint configurations, transport tests, certificates/keys, and change processes. Inspect event streams, backups, partner file transfers, and secondary paths too.

### 9.2. Data at rest

Database, volume, or object-storage encryption can reduce impact when storage media is lost or unauthorized lower-layer access occurs. However:

- An application authorized to decrypt can still **return data to an unauthorized user** if authorization fails.
- Volume encryption does not stop an authorized user from querying the database via a valid API.
- Copies, snapshots, caches, and export files may sit under different protection layers unless governed.

Encryption requirements must tie to **threat scenarios**, actual data, and real boundaries.

### 9.3. Key and secret lifecycle

For high-sensitivity data, examine: permissions to create/use/rotate/revoke keys, separation of duties, auditing of key operations, key backup/recovery where appropriate, handling lost access, and impact of key deletion. A setting saying `"encrypted: true"` does not prove **decryption privileges** are controlled.

### 9.4. Data in use

Data often must appear in processable form in memory or application logic. Encryption at rest and in transit does not protect data from endpoint bugs, poorly scoped queries, memory dumps, or log leaks. Access controls, hardening, data minimization, processing-privilege limits, business-logic testing, and risk-based extra measures are required.

## 10. Masking, pseudonymization, tokenization, and anonymization

These related techniques are not equivalent:

| Technique | Typical purpose | Limitations |
| --- | --- | --- |
| **Masking** | Hide or replace part of displayed/output info. | UI-only masking does not protect underlying originals in APIs, logs, or databases. |
| **Pseudonymization** | Replace direct identifiers with codes while retaining linkability via protected auxiliary info. | Can still be re-identified using mapping tables or linked datasets. |
| **Tokenization** | Replace sensitive values with tokens, controlling mapping or token usage. | The token vault and detokenization API become critical assets needing protection. |
| **Anonymization** | Process data so it can no longer be linked to individuals under relevant criteria/context. | Re-identification risk depends on auxiliary data, methods, and recipient capabilities; never claim absolute anonymity without assessment. |
| **Synthetic data** | Use generated data for testing/analytics instead of real copies where suitable. | If generated from real data, check memorization/leakage risks; synthetic data may not mirror real distributions fully. |

For example, staging needs to performance-test customer search. Rather than copying all production profiles, ask **whether synthetic data suffices**, whether only necessary fields are kept, and if real data is required, what approvals and verification conditions apply.

**Evidence:** transformation specs, output verification samples, tests ensuring sensitive fields are stripped, linkage/re-identification risk reviews, and target environment access configs.

## 11. Data sharing, partners, and shared responsibility

Data-based standards must **travel with data when crossing system or organizational boundaries**. When sharing with third-party APIs, analytics warehouses, email services, or SaaS, ask:

1. Who is the recipient, and are their role and processing purpose defined?
2. Which specific fields genuinely need transfer, and for how long?
3. Must the Data owner and privacy/legal approve within scope?
4. Who manages transport channels, receiving identities, access controls, and keys?
5. Can the recipient copy, onward-transfer, or store data elsewhere?
6. Which logs and evidence prove transfer, usage, and deletion activities?
7. Upon incident discovery or deletion requests, who is contacted and how are results verified?

### Cloud/SaaS does not erase customer responsibility

Providers may operate storage infrastructure, platform availability, and certain security controls; the consuming organization usually remains responsible for defining **uploaded data, access rights, purposes, retention, and customer-side service configurations**. Maintain a **per-control responsibility map** and an internal owner verifying vendor evidence.

Contracts, third-party audit reports, or certifications can serve as partial evidence, yet one must check **scope, assessment period, covered systems, and exceptions**; they cannot replace all customer-executed configuration tests.

## 12. Retention, deletion, and recovery aligned to data requirements

Two easily conflicting goals are **not keeping data too long** and **being able to recover data during incidents**. Standards must clarify each data type, obligation, and technical lifecycle.

### 12.1. Retention

Data owners coordinate with legal/privacy, records management, and operations to define **purpose, obligations, durations, archival rules, hold conditions, and end-of-retention mechanisms**. Retention periods should not be picked arbitrarily by developers or defaulted to "forever just in case."

### 12.2. Deletion across copies

When deleting data, identify storage points: databases, search indexes, caches, queues, warehouses, export files, partner copies, logs, snapshots, and backups. Never promise "immediate deletion from all backups" if architecture does not support it; copy expiration mechanisms, preventing unauthorized post-restore resurrection, and post-restore handling procedures aligned with obligations may be needed.

### 12.3. Backup and restore

Encrypted backups and successful backup jobs **do not prove data is recoverable**. You need:

- BIA and business requirements defining acceptable data loss / recovery delay.
- **RPO (Recovery Point Objective)** and **RTO (Recovery Time Objective)** targets for relevant scenarios.
- Restore drills measuring time and verifying completeness and integrity of recovered data.
- Checks on restore permissions, key availability, shared failure modes, and unauthorized copy deletion.

Confidentiality classification must pair with integrity/availability analysis; a "Restricted" label cannot substitute for a BIA.

## 13. From paper standards to automated enforcement

At scale across many assets, manually inspecting every bucket, account, table, and permission is insufficient. **Policy-as-code** can turn selected requirements into machine-readable checks in CI/CD or production config monitoring.

### Example standard clause in YAML

The template below **illustrates an internal model**, not a config directly loadable into any specific tool:

~~~yaml
standard_id: DATA-PROTECTION-01
title: "Data-centric protection baseline"
version: "1.0-example"
owner_role: "Security Governance"
scope: "Organizational data assets in managed systems"
classification_levels:
  - Public
  - Internal
  - Confidential
  - Restricted
rules:
  - requirement_id: DATA-ACCESS-01
    applies_when:
      classification: [Confidential, Restricted]
    must:
      - "Use approved authorization for data access"
      - "Deny unauthorized cross-tenant access"
      - "Record approved sensitive operations"
    evidence:
      - "Approved access matrix"
      - "Negative authorization test report"
      - "Production access configuration"
  - requirement_id: DATA-STORAGE-02
    applies_when:
      classification: [Restricted]
      storage_type: "object"
    must:
      - "Disable unauthorized public access"
      - "Use approved encryption and key controls"
    evidence:
      - "Object storage policy test"
      - "Key access review"
exceptions:
  approval: "According to authorized risk governance"
  expiry_required: true
reassessment_triggers:
  - "Data classification changes"
  - "New copy or receiving party"
  - "Change in applicable obligations"
~~~

**Schema accuracy and enforcement rules** must be verified. A config containing `"deny public access"` that is skipped by the pipeline or scanned only in staging does not prove production compliance. Reconcile inventories, policy sources, deployed versions, check results, and drift responses.

### Which tasks can be automated?

| Activity | Automation capability | Limitations |
| --- | --- | --- |
| Check non-public buckets. | Cloud config checks at deploy and production. | Does not prove bucket inventory is complete or temporary grants are valid. |
| Tag assets and detect sensitive data. | Scanners/classifiers, metadata tagging, DLP rules. | False positives/negatives, especially on unstructured or newly joined data. |
| Review service account rights. | Auto-export permission matrices, detect broad grants. | Lacks full business-need context; owner must confirm least privilege. |
| Check encryption. | IaC policy and config scanning. | Does not prove key usage permissions or in-use data safety. |
| Monitor audit events. | Event-schema tests, collector monitoring, SIEM rules. | Zero alerts does not prove zero incidents; log sources can drop. |
| Retention/deletion. | Jobs, lifecycle policies, checks on known stores. | Uninventoried copies, third parties, holds, and backups may need separate workflows. |

## 14. Assurance: proving data-based standards are genuinely met

A security standard carries operational meaning only with an **assessment plan for design and operating effectiveness**.

**Design effectiveness:** If the control is implemented properly, does the design address the stated requirements and risks?

**Operating effectiveness:** Does the control operate accurately, with full scope, and consistently during the **assessed period**?

Applying the **Claim – Argument – Evidence (CAE)** model:

- **Claim:** "Production objects containing Restricted data within scope are inaccessible publicly, and only approved subjects hold read permissions."
- **Argument:** "All objects are discovered via inventory and given default policy baselines; IAM rights and download paths are controlled, and policy changes are detected."
- **Evidence:** inventory reconciled with sensitive data, production policies, unauthorized access probes, change logs, drift detection reports, retest results, and approved exceptions.

### Requirements – controls – evidence matrix

| Requirement | Security control | Verification design | Evidence |
| --- | --- | --- | --- |
| **DATA-INV-01:** assets holding sensitive data identified. | Data catalog + discovery + owner reviews. | Reconcile real sources with catalog; sample copies and unstructured stores. | Inventory, discovery reports, gap lists. |
| **DATA-CLASS-02:** classification approved and updated. | Data classification workflow. | Sample data assets, inspect owner decisions and reclassification events. | Approval records, label history, review reports. |
| **DATA-AUTHZ-03:** read/export rights match object and purpose. | IAM + object-level authorization. | Role/tenant negative tests, inspect granted/revoked rights. | Release test reports, permission matrices, production configs. |
| **DATA-ENC-04:** data protected by appropriate encryption/keys. | Encryption + KMS/secret governance. | Inspect configs across stores/flows, key access, and exceptions. | Config snapshots, access tests, key reviews. |
| **DATA-LOG-05:** sensitive actions have audit trails. | Structured audit events + protected log pipeline. | Test success, denied, and error events; reconcile source-to-sink. | Redacted sample events, pipeline checks, log access reviews. |
| **DATA-SHARE-06:** shared data matches scope. | Approvals + transfer controls + data minimization. | Compare approved fields against actual files/APIs; inspect recipients. | Data transfer records, sample validations, contracts/decisions. |
| **DATA-RET-07:** retention/deletion per schedule. | Retention workflow + deletion verification. | Inspect copies, jobs, archives, and hold exceptions. | Job results, inventories, hold records, and target checks. |
| **DATA-REST-08:** critical data is recoverable. | Backups + independent restore exercises. | Scenario-based restores, measure RTO/RPO and consistency. | Restore drills, logs, data reconciliation, issue tracker. |

### Evidence must have provenance and limitations

A good artifact identifies **requirement/control ID, asset scope, timestamp, version, source, performer/tool, method, result, and limitations**. A self-signed "encryption enabled" attestation is just one input; it does not replace checking configs and key access. Staging tests do not automatically prove production. A scan report from a week prior to adding new accounts requires reassessment.

**No findings does not mean everything was verified**: distinguish PASS, FAIL, NOT TESTED, NOT APPLICABLE (justified), EXCEPTION (approved under authority), and EVIDENCE MISSING. Never convert EVIDENCE MISSING into PASS.

## 15. End-to-end scenario: customer data standard in SaaS

An order-management platform holds these datasets:

1. **Public product catalog:** product names and descriptions.
2. **Customer contact:** email, phone, delivery address.
3. **Order transaction:** item list, order status, totals.
4. **Payment integration secrets:** secrets for calling the payment service.
5. **Analytics export:** data copy for analytics.

### 15.1. Data identification and standard decisions

The Data owner collaborates with application and security teams to determine CIA impacts, purposes, copies, and data flows. Example:

| Data asset | Illustrative label | Primary concerns | Requirements to verify |
| --- | --- | --- | --- |
| Product catalog | Public | Integrity and availability. | Only authorized personnel edit/publish; track release provenance. |
| Customer contact | Confidential | Confidentiality and integrity. | Tenant/object authorization, export limits, audit trails, and retention. |
| Order transaction | Confidential | Integrity and availability; contains sensitive info. | State-change controls, transaction audits, recovery/reconciliation. |
| Payment secrets | Restricted | Confidentiality and service impersonation risk. | Secret manager, usage permissions, no logging, rotation controls. |
| Analytics export | Justified reclassification | Linkage/re-identification and sharing risks. | Field limits, identifier handling, target checks, and access control. |

Labels are **lesson assumptions**, not conclusions about any real product. Actual payment card data (if present) requires separate payment-standard scoping; integration secrets must not be conflated with cardholder data.

### 15.2. Mapping data flows and boundaries

~~~mermaid
flowchart LR
    U["Customer / User"] --> API["Order & Customer APIs"]
    API --> DB[("Production Database")]
    API --> MQ[("Event Bus")]
    MQ --> AN["Analytics Transform"]
    AN --> WH[("Analytics Warehouse")]
    API --> EXT["Shipping Partner"]
    DB --> BK[("Managed Backup")]
    SEC["Secret Manager"] --> API
    POL["Data Catalog / Classification"] -. "Rules & review" .-> DB
    POL -. "Rules & review" .-> WH
    POL -. "Rules & review" .-> EXT
~~~

The **API → shipping partner** path needs exact field scoping; **event bus → analytics** needs verifying what enters events and target transformations; **database → backup** needs inherited protection and recovery controls; **secret manager → API** needs service identity and key-usage controls.

### 15.3. Threat scenario: over-scoped data export

Marketing proposes loading all Customer Contact data into the analytics warehouse to compute repeat-purchase rates. Yet that purpose may only require pseudonymized IDs and minimal transaction info.

**Risk scenario:** ETL copies email, address, phone, and purchase history into a broadly accessible warehouse, exposing personal data beyond need.

**Security requirement:** "Only fields required for the analytics purpose are transferred, with approved transformations and access controls; unapproved fields must not appear in the target dataset."

**Controls:** schema allowlist, approved transformation/masking design, warehouse permission checks, job logs, retention policy, and approvals from the Data owner and specialist teams where applicable.

### 15.4. Testing and finding

The assurance team reconciles source schemas with target datasets, tests with representative synthetic records, tests unauthorized accounts, inspects job logs, and reviews export permissions. Finding: **the email column still appears because ETL pulled a wildcard after a source schema update**.

This finding shows the **data minimization requirement failed**. One cannot conclude "warehouse is encrypted, so compliant"; at-rest encryption does not prove data is collected/processed within scope.

### 15.5. Remediation and confirmation

Engineering replaces the wildcard query with a version-controlled allowlist, adds a schema contract test, handles previously transferred data per procedure, and records impact. The Data owner confirms required purpose/fields, platform adjusts warehouse permissions, and the assessor retests on the live version.

**Post-fix evidence:** schema diff, test report, target dataset reconciliation, warehouse permission configs and retention policies, handling records for prior copies, and untested limitations.

If unverified copies remain at partners or in backups, conclusions must **limit scope** and convert remaining items into findings or risks for authorized decisions.

## 16. Handling exceptions and residual risk

Sometimes legacy systems cannot fully support a standard, data must be shared temporarily, or business needs conflict with technical capability. A **transparent exception workflow** is needed rather than quiet bypasses.

An exception should record:

- Affected **Requirement ID and data asset ID**, environment, duration, and recipient if any.
- **Justification** and risks of non-compliance, including impact on confidentiality, integrity, availability, and obligations.
- **Compensating measures**: stricter access controls, narrowed scope, temporary monitoring, shorter data lifespan, or alternative architecture.
- **Remediation owner, plan, and deadline**, closure criteria, and retesting.
- **Data owner, control owner, risk owner**, and workflow-authorized approver.
- **Risk acceptance decision** with scope, rationale, expiration, review conditions, and evidence.

**Not every requirement can be waived.** If a legal or contractual obligation mandates compliance, an internal signature does not grant authority to skip it. Distinguish **current residual risk** (level under active controls) from **target residual risk** (goal after an unfinished plan). Unverified remediation plans do not reduce current risk.

## 17. Change management and continuous assurance

Data-based standards are not one-time approved spreadsheets. Data and systems evolve continuously, causing **claims and evidence to expire**.

Required triggers:

- Adding sensitive fields, opening endpoints, or creating new data products.
- Changing processing purposes, joining datasets, using data for AI/analytics, or copying to test environments.
- Creating new copies in caches, warehouses, backups, file exports, or third parties.
- Changing IAM, key management, policy-as-code, storage configs, or logging mechanisms.
- Changing vendors, storage regions, contract terms, or applicable obligations.
- Discovering mislabeling, DLP misses, data leakage, incidents, or failed audits.
- Owner role changes, expired exceptions, or retention rule updates.

~~~mermaid
flowchart TD
    A["Identify data + owner"] --> B["Classification, CIA impact, obligations"]
    B --> C["Security standard + requirements"]
    C --> D["Controls in design / deployment"]
    D --> E["Testing + audit + evidence"]
    E --> F{"Sufficient evidence and criteria met?"}
    F -- "No" --> G["Finding + remediation / risk decision"]
    G --> D
    F -- "Yes, in scope" --> H["Record conclusion + residual risk"]
    H --> I["Monitor changes and reassessment"]
    I --> A
~~~

### Using changes to trigger targeted verification

There is no need to re-evaluate every control for an unrelated UI tweak. Yet adding a personal field to an event requires checking **data classification, event payload, logging, warehouse, retention, and recipients**. Testing scope must match the **affected data path**, not merely the modified source file.

### Useful tracking metrics

| Metric | Governance value | Limitation |
| --- | --- | --- |
| % of critical data assets with current owner and classification. | Spots unowned assets or stale metadata. | Having a label does not prove the label is accurate. |
| % of copies/data flows covered in lineage and baselines. | Reveals ungoverned data paths. | Incomplete inventory skews the denominator. |
| % of controls with version/scope-aligned evidence. | Measures ability to substantiate requirements. | High evidence volume does not equal high quality. |
| Overdue findings, expired exceptions, and retest results. | Tracks remediation effectiveness. | Closing tickets may not fix already-shared copies. |
| Drift between approved standard and production config. | Detects operational divergence. | Scanners may miss business logic and cannot prove end-to-end auth. |
| Unassessed schema/partner changes. | Spots newly emerging risks. | Depends on visibility into change pipelines. |

## 18. Common misconceptions

| Misconception | Accurate understanding |
| --- | --- |
| "Using one standard for all data is simplest." | Requirements must reflect classification, CIA impact, purpose, and obligations to avoid under- or over-protection. |
| "Confidential label means encryption is properly set up." | Labels only state requirements; actual encryption, key access, and copies must be verified. |
| "Public data needs no security controls." | Integrity, publication provenance, and availability can still be critical. |
| "With encryption, object-level authorization is unnecessary." | Encryption does not stop an authorized-to-decrypt app from returning data to unauthorized callers. |
| "Pseudonymized equals anonymized." | Data can still be re-identified via mapping tables or joining other sources. |
| "Data owner approval waives every obligation." | Data owners decide only within authority; laws, contracts, and risk governance still bind. |
| "Running a scanner once suffices to check the baseline." | Must verify coverage, releases, production configs, and drift monitoring. |
| "Having backups satisfies availability requirements." | Must test recovery, RTO/RPO, and consistency in suitable scenarios. |
| "Deleted from DB means no copies remain." | Consider caches, exports, warehouses, logs, partners, backups, and retention/purge workflows. |
| "Vendor contracts replace all verification." | Must define shared responsibility, vendor evidence scope, and customer-managed configs. |
| "Policy-as-code deployed means data is secure." | Must verify rules are accurate, inventory complete, no bypasses, and business-level tests exist. |
| "No evidence can still be marked PASS since no incident occurred." | Missing evidence is an unresolved state, never a passing check. |

## 19. Checklist for building data-based standards

1. **Data scope:** Which datasets, environments, copies, flows, and partners are in scope?
2. **Ownership:** Does every data domain have clear Data owner, steward, system/control owners, and risk focal point?
3. **Classification:** Are labels defined by CIA impact, with rules for data aggregation and change-driven reviews?
4. **Requirements:** For each data type/tier, are access, sharing, encryption, logging, backup, retention, and deletion rules sufficiently concrete?
5. **Applicable obligations:** Are legal, contractual, industry, and organizational rules scoped accurately by version and specialist counsel?
6. **Data lineage:** Are paths through APIs, queues, ETL, logs, caches, warehouses, object storage, backups, and third parties accounted for?
7. **Controls:** Where and by whom are rules enforced; which items remain untested plans?
8. **Verification:** Do negative tests, config checks, restore drills, access reviews, and event tests align with requirements?
9. **Evidence:** Are releases, timestamps, sources, methods, results, limitations, and evidence-data protections recorded?
10. **Findings/decisions:** Do deviations, exceptions, fixes, retests, and residual risk have owners, authority, and deadlines?
11. **Continuous review:** Do changes in data, purpose, vendors, and architecture automatically trigger reassessment of affected areas?

## 20. Self-check exercises

### Scenario A — Public price list modified without authorization

A product team marks the price list Public and skips change auditing or edit-permission protections. A compromised account raises prices arbitrarily.

**Hint:** A Public label may reflect only confidentiality needs; **integrity** can still be high. Standards are needed for edit/publish permissions, change reviews, version history, provenance checks, and drift alerts. Assess business impact before picking baselines.

### Scenario B — Confidential data copied to staging

Developers copy full customer profiles from production to staging to test search; staging has many users and unclear retention.

**Hint:** Check whether synthetic data suffices; if real data is required, approve purpose and scope, minimize or appropriately de-identify, control staging access, enforce retention/purge, and verify copies. Never downgrade classification simply because an environment is non-production.

### Scenario C — Scanner reports all object storage is encrypted

The cloud team claims compliance with Restricted protection standards. However, one service account can read every bucket and export data externally.

**Hint:** At-rest encryption satisfies only part of the requirement. Test IAM/object-level authorization, export rights, key usage, logging, and data inventory accuracy. An "encrypted" report does not prove permission scoping.

### Scenario D — Pseudonymized data shared with a partner

Analytics replaces emails with new IDs while keeping dates of birth, precise locations, and the mapping table in an internal service, claiming the data is completely anonymous.

**Hint:** Distinguish pseudonymization from anonymization; assess linkage/re-identification feasibility and applicable obligations. Examine sharing purpose, recipient rights, retention, mapping-table controls, and transformation evidence.

### Scenario E — Standard changed without reassessment

An API adds a sensitive field to events sent to analytics. Classification docs still say Internal, and CI/CD policy-as-code reports PASS because it only checks non-public buckets.

**Hint:** Update data asset, event schema, lineage, target sensitivity, purpose, and controls. Bucket config tests do not prove data minimization or authorization. This is a **coverage gap** needing assessment and remediation.

### Scenario F — Retention and backups conflict

The app deletes records from the database after the approved window, yet snapshots live longer and restore intact. Can complete deletion be claimed?

**Hint:** Not yet. Analyze obligations, backup retention windows, restore permissions, post-restore data handling, and practical destruction capability by design. Assurance conclusions must state scope and limitations explicitly; never assume DB deletion removes all copies.

## Conclusion

**Data-based security standards** align security with the **actual value, purpose, sensitivity, and impact of each data category**, instead of forcing one generic technology checklist. To hold value, an organization needs complete data inventories and lineage, clear ownership, CIA-grounded classification, measurable control requirements, properly scoped obligations, controls enforced across the full lifecycle, and **evidence verifying both design and operating effectiveness**. In the **SECURITY_SECURITY_ASSURANCE** program, every data or sharing-flow change must remain traceable to requirements, controls, tests, evidence, findings, and residual risk. That continuous traceability, testing, and reassessment is what allows concluding within which scope a security standard is truly met.
