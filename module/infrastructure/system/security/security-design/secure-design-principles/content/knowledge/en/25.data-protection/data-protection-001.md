# Data Sensitivity Classification

Data sensitivity classification (*data sensitivity classification*) is the process of identifying data, assessing the impact if the data is **exposed, modified without authorization, lost, or unavailable**, and assigning a corresponding protection level. This is a critical design decision in **Data protection**: accurate classification helps the system determine which data can be published, which data is for internal use only, which data must be restricted to specific individuals or services, and when stricter controls are required.

Within the **Secure Design Principles** module, data classification serves as an input for applying **least privilege, secure defaults, defense in depth, trust boundary identification, and attack surface reduction**. A database table with a uniform technical structure may still contain fields with differing risk levels: public product names, customer emails, payment information, or secrets used to sign tokens. Designing all fields with the same protection level often leads to overly broad permissions and leakage through logs, data copies, or APIs.

## Learning Objectives

After this lesson, you will be able to:

1. Explain the risk dimensions to consider when classifying data and distinguish between a **sensitivity label** and **specific access permissions**.
2. Build a classification scale with clear criteria, accountable owners, and rules for handling unclassified data.
3. Classify data at the system, dataset, record, or field level; handle cases involving data combination, derivation, copying, and sharing.
4. Map each classification level to controls for collection, access, storage, transit, logging, backup, export, and destruction.
5. Design data flows across trust boundaries, validate labels, and avoid downgrading protection merely because data has been encrypted, partially masked, or placed in an internal environment.

## 1. Sensitivity Is Impact Level, Not File Format

A CSV file might contain public data; a short paragraph in a support ticket might contain an account recovery code. Sensitivity depends on **content, context, source, intended purpose, combinability with other data, and the consequences if the data is mishandled**.

When assessing sensitivity, at a minimum consider the following dimensions:

| Impact Dimension | Assessment Question | Example |
|---|---|---|
| **Confidentiality** | Who could be affected if an unauthorized party reads the data? | Leak of national ID numbers, customer lists, API secrets |
| **Integrity** | What are the consequences if the data is altered, forged, or reordered? | Modifying credit limits, payment prices, approval states |
| **Availability** | What are the consequences if the data is deleted or inaccessible when needed? | Loss of transaction ledgers, critical system routing tables |
| **Privacy / Usage Rights** | Is the data linked to individuals, specific processing purposes, customer commitments, or legal/contractual obligations? | Personal information, health records, data restricted to a specific purpose |
| **Abuse Potential** | Could the data help hijack privileges, commit fraud, or attack the system? | Private keys, passwords, access tokens, recovery codes |

Sensitivity labels typically focus on **confidentiality requirements**, but integrity and availability impacts must not be overlooked. For instance, a public exchange-rate table may not require secrecy, yet unauthorized tampering could cause severe damage; therefore, a "Public" label does not mean "needs no protection."

**Core principle:** A classification label expresses the **protection level required**. The decision of "whether user A may read record B" is still governed by authorization policies, the data owner, and the request context.

## 2. Reference Classification Scale

An organization may use 3, 4, or more levels; the following names serve only as **an illustrative model**, not a mandatory legal standard. What matters is that each level has consistent **criteria, examples, approvers, and handling requirements**.

| Level | When to Use | Examples | Handling Principles |
|---|---|---|---|
| **Public** | Approved by the owner for broad release | Published product documentation, approved press releases | Control accuracy, authoritative publishing source, modification rights, and availability |
| **Internal** | Serves internal organizational operations only; external exposure has limited impact | Non-sensitive internal procedures, general team meeting schedules | Share only with authorized identities; restrict modification rights and storage environments |
| **Confidential** | Exposure or tampering could significantly affect individuals, customers, or operations | Customer profiles, contact numbers, unpublished quotes, unpublished financial reports | Control by role/purpose/tenant, encrypt, restrict exports, monitor access |
| **Restricted** | Exposure or abuse could cause severe consequences, especially for credentials or highly sensitive data | Private keys, token signing secrets, recovery codes, contextually highly sensitive personal data | Need-to-know individuals/workloads only; isolate, use dedicated key/secret management, strictly audit, restrict copying |

Level selection must be based on the organization's risk analysis. For example, even for email addresses, a publicly listed support email address may be Public, whereas a customer email list paired with purchase history may be Confidential. One cannot mechanically infer the level from a column named `email`.

### 2.1. Rules When Data Is Unlabeled

To avoid treating "unknown as public," design a distinct **Unclassified/Unknown** value along with handling mechanisms:

- **Not yet approved:** Must not be published externally, shared with third parties, or arbitrarily dumped into logs or test environments.
- **Requires continued internal processing:** Apply a conservative protection level per organizational policy—for example, at least equivalent to Confidential until evaluated by the owner.
- **Owner assigns the label:** Record the source, rationale, date, and approver; never allow any caller to self-assign or alter labels to bypass controls.

When a system must choose between "allow export" or "disallow export," unclassified data should default to **disallow export**. This is how *fail-safe defaults* are applied in situations with incomplete information.

## 3. At Which Data Granularity Should Classification Apply?

An application may apply labels at multiple levels to balance precision and cost:

| Unit | Example | Benefits | Risk If Classifying Only at This Level |
|---|---|---|---|
| System | Entire customer support application: Confidential | Sets a baseline protection level for shared resources | Fails to distinguish public data within the same system |
| Dataset/table/bucket | `customers` table: Confidential | Simplifies IAM, backup, and replication controls | A Restricted column may be under-protected |
| Record | VIP customer profile: Restricted | Matches object-level access permissions | Easily becomes complex when many business conditions exist |
| Field/column | `full_name`: Confidential; `password_hash`: Restricted | Reduces data exposure in APIs/queries | Labels must be preserved across joins, exports, and transforms |
| File/document/message | PDF report containing customer list: Confidential | Manages sharing and storage workflows | A new file combining multiple sources may receive a downgraded label |

It is not necessary to implement every level from day one. However, **the enforced protection of a storage location or output must meet the requirements of the most sensitive data it contains**, unless a transformation evaluated as sufficiently safe has changed the classification level.

### 3.1. Rules When Combining or Deriving Data

Suppose table A contains customer emails (Confidential) and table B contains public page-view counts (Public). A joined report A+B linking each email to its view history still contains Confidential data. An aggregated chart without identifiers may be considered for downgrading **only after evaluating re-identification risk**, group sizes, linkable auxiliary data, and the publication process.

Notable cases include:

- **Joins, exports, copies, caches, snapshots:** Typically inherit the highest classification level of the source data.
- **Tokenization / partial masking:** Reduces risk in certain flows, yet tokens may remain linkable or the system may still allow reversal; does not automatically lower the level.
- **Password hashing:** A password hash with salt remains sensitive because it can be targeted by offline guessing; protect strictly and use dedicated password-hashing functions. Do not treat hashes as public data.
- **Encryption:** Ciphertext still carries the sensitivity level of its source; encryption reduces exposure risk if keys are protected, but does not automatically change the label.
- **Anonymization / aggregation:** May be reclassified only with sufficiently strong evidence against re-identification risk and approval from an authorized authority.
- **Logs, tracebacks, training data, embeddings, and search analytics:** May retain source content or allow inference of source information; must be evaluated as actual copies or derived data.

When aggregating multiple moderately sensitive datasets, their combination may produce a **higher sensitivity level** than any individual source alone. For instance, work schedules, locations, employee IDs, and access timestamps combined could reveal personal behavior or sensitive operations.

## 4. A Repeatable Classification Process

An effective process assigns a **data owner** responsible for business context, the security team to define protection requirements, and the engineering team to implement controls:

1. **Inventory data assets:** Source systems, data types, tables/fields/files, owners, processing purposes, storage locations, retention periods, and data recipients.
2. **Identify affected subjects:** Customers, employees, partners, systems, or the organization. Distinguish approved public data from data that merely happens to be reachable via a URL.
3. **Assess impact:** Evaluate loss of confidentiality, integrity, and availability, identity/privilege abuse, and contractual/legal obligations applicable in the specific context.
4. **Select label and scope:** Use dataset-level as the default, overriding at the column/record level when needed. Document the rationale and accountable owner.
5. **Map controls:** Define who may read/modify/export, encryption/key management requirements, monitoring, retention, masking, backups, and deletion procedures.
6. **Verify actual flows:** Check whether APIs, batch jobs, queues, ETL, BI, logging, backups, crash dumps, and test data preserve the correct labels.
7. **Re-evaluate:** When adding new fields, changing processing purposes, scaling record volumes, joining datasets, onboarding vendors, changing storage regions, or when risks shift.

A small data inventory might start as follows:

| Asset | Data Owner | Label | Primary Flows | Key Review Points |
|---|---|---|---|---|
| Published product catalog | Product team | Public | Website, public API | Who may edit prices and descriptions |
| Support tickets | CS department | Confidential | CS portal → ticket service | Free-text fields may contain secrets submitted by customers |
| Customer emails / phone numbers | Customer support team | Confidential | CRM → CS portal | Per-tenant permissions, export, deletion |
| Access token signing key | Security / platform team | Restricted | Token issuance system | Secret manager/HSM, very narrow permissions, rotation |
| Copy of customer data in backups | Original data owner | Confidential or higher | Backup → restore | Encryption, restore permissions, retention |

Each row must include verifiable metadata such as storage location, provenance, lawful basis/purpose of use, retention, and owner. The table above is illustrative; real products may require more granular tiering.

## 5. Turning Labels into Technical Controls

Labeling only adds value when it drives concrete enforcement behavior. The following table suggests **graduated control levels** and does not replace the organization's formal security policy:

| Control | Public | Internal | Confidential | Restricted |
|---|---|---|---|---|
| Read access | Can be public after approval | Authorized internal identities | By duty, tenant, purpose | Strictly designated identities/workloads |
| Write access | Authenticated and moderated | Role-based | Role + business context, audited | Specially restricted; approval or dual control when required |
| In transit | TLS for appropriate APIs | TLS | TLS, risk-based peer/service authentication | TLS, workload controls, restricted channels/endpoints |
| At rest | Integrity and modification controls | IAM, appropriate backups | Encryption at rest, restricted IAM, monitoring | Encryption, strict key/secret management, isolation |
| Logging & export | Version and published content control | No arbitrary external release | Redact, minimal logging, restricted export | Never log secrets/payloads; strict export controls |
| Backup & destruction | Per business requirements | Per retention policy | Encrypt backups, restore permissions, timely deletion | Controlled backups; strict key/retention/restore controls |

Do not read this table as "Public does not need TLS" or "Internal does not need encryption": many baseline controls apply across **all levels**. The label scale represents **additional restriction levels**, never exemptions from foundational technical requirements for integrity, operational safety, or privacy.

### 5.1. Least Privilege by Subject, Resource, and Purpose

A CS agent permitted to view tickets within their own tenant is not implicitly authorized to export the entire customer list. A commission-calculation service may need order totals, not phone numbers or shipping addresses.

Design permissions around:

- **Subject:** Authenticated user or workload, roles, groups, account status.
- **Resource:** Data type, label, record, tenant, owner.
- **Action:** Read, write, export, print, share, delete, restore from backup.
- **Context:** Business purpose, processing environment, authentication strength, access conditions.

Data labels **do not replace authorization decisions**. Knowing a record is Confidential is insufficient to answer "who may view it": you must still check role, tenant, relationship to the record, and valid purpose at the point of access.

### 5.2. Secrets Require Dedicated Handling Mechanisms

Private keys, API keys, access tokens, refresh tokens, credentials, passwords, and recovery codes carry direct abuse risks. Appropriate practices include:

- Store secrets in a secret manager or dedicated key management mechanism, restricting access and auditing secret retrieval.
- Never hardcode secrets in source code, images, or configuration files pushed to repositories; avoid placing them in URLs, logs, traces, or monitoring events.
- Establish a lifecycle for provisioning, *rotation*, revocation, and incident recovery; limit credential lifetime and permissions.
- Avoid sharing the same secret across multiple environments whenever separable; allow only required workloads to retrieve secrets.

Disk encryption alone does not eliminate risk if any application can read secrets or if decryption keys are stored alongside the data without access controls.

## 6. Trust Boundaries in Data Flows

Consider a customer support application: users submit tickets over the Internet; a service processes the content and stores it in a database, while also generating logs, publishing reports, and syncing data to partners. Every edge in the diagram is **a checkpoint to evaluate permissions and the sensitivity level of transmitted data**.

```mermaid
flowchart LR
    C[Customer / Internet] --> G[API Gateway]
    G --> S[Ticket service]
    S --> DB[(Ticket database)]
    S --> LOG[(Logging / tracing)]
    S --> Q[Event queue]
    Q --> W[Report worker]
    W --> BI[(Analytics)]
    BI --> V[Partner / recipient]

    classDef sensitive fill:#e8f0ff,stroke:#315ca8,color:#18365f;
    class DB,Q,BI sensitive;
```

Questions to answer at each boundary:

1. **Internet → Gateway:** Which fields are accepted? Are size limits and input validation enforced? Could users paste secrets into free-text fields?
2. **Gateway → service:** How are user and service identities verified? Could client-supplied `tenant_id` or `classification` parameters be mistakenly trusted?
3. **Service → database:** Which tables/columns hold Confidential or Restricted data? Are there separate permissions for read, export, update, and operator access?
4. **Service → logging:** Do logs automatically capture request/response bodies, Authorization headers, cookies, or exceptions containing PII/secrets? Is redaction implemented and tested?
5. **Queue → worker → BI:** Does derived data preserve its label? Can the worker access beyond its tenant scope? Do exported files have TTLs, download permissions, and sharing restrictions?
6. **BI → partner:** Who approves the transfer, for what purpose, which fields are genuinely needed, and how are storage locations and deletion rights governed?

**Defense in depth** means not relying on a single layer. The gateway handles authentication, the service enforces object-level authorization, the database constrains queries by tenant, logs apply redaction, exports have controls, and backups have separate policies.

## 7. Metadata Model for Classification Labels

In large systems, labels should be managed as **metadata with clear provenance and modification permissions**. Example policy manifest for a dataset:

```json
{
  "dataset": "customer_support_tickets",
  "owner": "customer-support",
  "defaultClassification": "CONFIDENTIAL",
  "fields": {
    "ticket_id": "INTERNAL",
    "customer_email": "CONFIDENTIAL",
    "message_body": "CONFIDENTIAL",
    "credential_submitted_by_user": "RESTRICTED"
  },
  "allowedPurposes": ["support_case_resolution"],
  "exportRequiresApproval": true,
  "classificationReview": "on-schema-or-purpose-change"
}
```

This is only an *illustrative manifest*. Fields like `credential_submitted_by_user` may appear inside free-form text and cannot be reliably detected solely by column name. Technical requirements must therefore add measures to **avoid accepting unneeded secrets**, guide users, detect/redact secrets, handle incidents, and delete accidentally collected data.

A handling policy can be expressed in TypeScript pseudocode:

```typescript
type Level = "PUBLIC" | "INTERNAL" | "CONFIDENTIAL" | "RESTRICTED";
type Action = "read" | "export" | "share" | "log";

type DataAsset = {
  id: string;
  level: Level | "UNKNOWN";
  tenantId: string;
  ownerId: string;
};

type VerifiedPrincipal = {
  userId: string;
  tenantId: string;
  permissions: Set<string>;
};

// Pseudocode: principal is already authenticated; level comes from trusted metadata.
function canPerform(
  subject: VerifiedPrincipal,
  asset: DataAsset,
  action: Action
): boolean {
  if (asset.level === "UNKNOWN") return false; // unclassified: do not grant access
  if (asset.tenantId !== subject.tenantId) return false;

  // All data still requires resource permissions, even PUBLIC for write operations.
  if (!subject.permissions.has(action + ":" + asset.id)) return false;

  if (action === "share" || action === "export") {
    if (asset.level === "RESTRICTED") return false; // separate special workflow
  }

  if (action === "log" && asset.level !== "PUBLIC") {
    return false; // log minimal metadata only, do not log payload
  }
  return true;
}
```

This snippet illustrates **default deny** on export/share paths. It is **not** a production policy: real policies also depend on processing purpose, relationship to the record, recipient type, legal/contractual terms, MFA, approval steps, and error handling. Labels must come from a **trusted metadata source**; if a client can set `level: PUBLIC`, the entire mechanism can be bypassed.

For Restricted assets, the service must invoke a dedicated authorization workflow defined by the organization, which may include recipient restrictions, approvals, time bounds, and auditing. Do not infer from `false` in the example above that no operation on Restricted data is ever valid.

## 8. Lifecycle Data Protection

Classification must follow data from creation to deletion, not merely sit in an inventory spreadsheet.

| Stage | Common Risks | Classification-Linked Controls |
|---|---|---|
| **Collection** | Over-collecting data or accepting unnecessary secrets | Data minimization, collect only required fields, constrain forms, handle mistakenly entered sensitive data |
| **Processing** | Over-privileged services, repurposing data without approval | PEP/PDP or service-level authorization checks, separation of duties, field and tenant scoping |
| **Transit** | Eavesdropping, sending to wrong endpoint, URL leakage | TLS and recipient authentication; share only required fields; never put secrets in query strings |
| **Storage** | Unrestricted bucket/table access, uncataloged copies | Least-privilege IAM, appropriate encryption and key management, tenant partitioning, backup controls |
| **Observability** | Logs containing bodies/tokens/PII, traces leaking payloads | Never log secrets, schema-based redaction, minimal audit metadata, protect logs |
| **Analytics & Export** | Reports, caches, downloads labeled too low or broadly shared | Label inheritance, permission checks at export/download time, watermarks or TTLs where appropriate |
| **Testing** | Copying production data to dev, notebooks, contractor environments | Synthetic or evaluated transformed data; restrict real copies and enforce access controls |
| **Retention / Deletion** | Data in backups, caches, queues persisting after primary deletion | Per-data-type retention, policy-compliant deletion/anonymization, strategy for backups and copies |

**Backing up data does not make it non-sensitive.** A snapshot containing Restricted data requires protection commensurate with its contents, and restore permissions must be treated as sensitive data access.

### 8.1. Principles for Classifying Derived Data

When a system transfers data through ETL, data warehouses, search indexes, or AI services, answer: does the output contain source content, identifiers, linkability, or information inferable from the source data?

- If **identification or reconstruction remains possible**, retain the appropriate protection level of the source.
- If the output **has been transformed**, specifically assess re-identification risk, small sample sizes, repeated queries, or data linkage before changing the label.
- If output goes to **a third-party provider**, verify data policies, purpose limits, retention, and contractual intake flows; do not treat "sent over a secure API" as sufficient.

## 9. Practical Example: An Ordering System

A system consists of `catalog-api`, `checkout-api`, `payments-service`, `customer-service`, and an analytics system. The data owner wants to build an aggregated revenue dashboard.

### 9.1. Classifying Input Data

| Field / Asset | Suggested Level | Rationale |
|---|---|---|
| Approved product names and descriptions | Public | Approved by owner for publication |
| Unpublished internal SKU codes | Internal | May reflect operational structure |
| Customer email, shipping address, and individual order history | Confidential | Tied to individuals; exposure could impact customers |
| Sensitive payment details, full card numbers if any | Restricted per applicable policy | Fraud risk and specialized handling requirements |
| Payment provider API secret | Restricted | Can be used to invoke services with system-level privileges |
| Daily order counts at a large aggregate level | Needs assessment; potentially Internal/Public after approval | Depends on small-cell counts, customer inference risk, and publication purpose |
| Checkout logs containing emails and request bodies | Confidential or higher depending on content | Logs are a copy containing source information |

For card data, a safe approach is **not collecting or storing full card numbers in application systems whenever an appropriate payment processor and tokenization can be used**. If processing is unavoidable, actual applicable technical and compliance requirements must be met; this lesson does not replace that assessment.

### 9.2. Safe Dashboard Design

1. `checkout-api` sends only the fields needed for revenue calculation to the analytics pipeline. Do not emit payment details or shipping addresses when unnecessary.
2. The pipeline recognizes source labels and inherits protection levels for intermediate data. Only authorized service identities may consume the data.
3. The data warehouse restricts access by business unit, tenant, and environment; query outputs and temporary files are never written to public buckets.
4. The aggregated dashboard strips direct identifiers. Before publishing or downgrading labels, the owning team evaluates inference risk from small groups and auxiliary data.
5. Exports are granted only to users authorized for the specific result set; download URLs expire, files are stored per label, and cleanup is scheduled.
6. Logs record pipeline status, record counts, timestamps, trace IDs, and sanitized errors. Never log individual invoices or credentials.

### 9.3. Counter-Example and Remediation

**Flawed design:** The entire `OrderCreated` event is pushed to a shared queue containing shipping address, email, payment token, price, and discount code. Every analytics consumer can read the queue, and debug logs record payloads. Once the dashboard is finished, the analytics team marks the output Public because it is "only used internally for aggregation."

**Appropriate design:** Define event schemas on a need-to-know basis, strip secrets and unneeded fields at the source, separate topics/channels by sensitivity and consumer permissions, restrict logs, and evaluate aggregated outputs before publication. Changing a label from Confidential to Public must be based on output content and owner approval, never on the name of the analytics system.

## 10. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Assigning a low label to an entire database because most data is non-sensitive | Secret/PII columns are under-protected | Classify by the most sensitive field or flow; separate storage when needed |
| Allowing clients to send `classification=PUBLIC` to unlock sharing | Callers downgrade data sensitivity themselves | Labels are assigned by authorized services/owners; verify before publishing |
| Assuming encryption turns data into Public | Data/keys are handled inappropriately | Retain the label; manage keys and decryption permissions separately |
| Assuming "masked" data is guaranteed safe | Data remains linkable, re-identifiable, or reversible | Validate transformations, intended usage, and auxiliary datasets |
| Logging entire requests for easier debugging | Leaks tokens, PII, messages, and secrets | Allowlist logging, redact, protect logs, and write tests |
| Data science copying full production DB to laptops | Creates unmanaged copies outside controlled systems | Use synthetic/minimal datasets in managed analytics environments |
| Treating unlabeled data as Internal/Public | Accidentally publishes unreviewed data | Unknown → restrict processing/sharing and require classification |
| Forgetting queues, caches, exports, and backups | Unmanaged sensitive copies proliferate | Inventory all flows and the full data lifecycle |
| Controlling only read access, ignoring export and restore | A user can bulk-download or restore records | Authorize per action; monitor exports and restores |
| Failing to re-review when purposes change | Initially low-risk data combines into sensitive datasets | Trigger reviews when schema, recipients, purpose, or volume change |

## 11. Scenario Exercise and Test Suite

**Scenario:** An engineering team wants to add ticket search functionality. Tickets contain names, emails, issue descriptions, and occasionally passwords pasted by customers. The team proposes sending entire tickets to a third-party search engine and logging the results for easy debugging.

Identify:

1. Expected classification levels for each field and for free-text fields that may contain secrets.
2. New trust boundaries between the ticket service and the search provider.
3. Which data truly needs to be sent, which should be excluded or transformed; who may query and export results.
4. How to preserve labels in the search index, caches, search results, and logs.
5. How to handle unknown labels, detected pasted secrets, or data deletion requests.

One approach:

- Tickets default to Confidential; if a secret is detected, that secret must be controlled at Restricted, deleted/redacted via the appropriate workflow, and credential rotation considered.
- Index only fields needed for search; avoid sending secrets and extraneous data to third parties. Evaluate an internal system or provider that satisfies data constraints.
- Search results must enforce tenant and object-level permissions at **query time**; never treat knowledge of a keyword as proof of permission to view a ticket.
- Search indexes, snapshots, caches, and logs are treated as copies of the corresponding data, with retention policies, access controls, and deletion synchronized with the source.
- If safe transfer cannot be verified, do not enable that data-sharing feature.

### Minimum Test Suite

| Test Case | Input | Expected Outcome |
|---|---|---|
| Unclassified data | New file without owner/label | Not published or shared externally |
| Unauthorized downgrade | Client sends `classification: PUBLIC` for Confidential ticket | Server ignores client-asserted label |
| Derived data | Export containing email + purchase history | Retains appropriate protection, not auto-published |
| Secret in logs | Request with Authorization/token header | Logs and traces do not record secret |
| Cross-tenant | Tenant A user searches Tenant B tickets | No Tenant B data or summaries returned |
| Wrong purpose | Marketing workload requests raw payment data | Denied if outside approved purpose/permissions |
| Temporary files | Confidential export creates file in bucket | Bucket and URL are private; TTL and download checks enforced |
| Backup restore | Staff without data-read permission requests restore | Cannot escalate privileges via backup |
| Schema expansion | Adding government ID or biometric column | Triggers review and updates labels/controls |
| Modifying Public data | Caller without permission tries to change listed price | Denied even though field is publicly readable |

### Design Review Checklist

- [ ] A data asset inventory exists with owners, sources, purposes, and recipients.
- [ ] The classification scale is defined with impact criteria and examples; Unknown is not shared by default.
- [ ] Confidentiality, integrity, availability, personal data, and abuse risks have been assessed.
- [ ] Labels are applied at sufficient granularity (dataset, field, or record as needed).
- [ ] Derived, combined data, caches, logs, search indexes, exports, and backups inherit protection levels.
- [ ] Only authorized users/services can change labels; downgrading requires evidence and approval.
- [ ] Labels drive IAM, per-tenant authorization, encryption, key management, and sharing permissions.
- [ ] Unnecessary secrets are not collected, credentials/tokens are not logged, and mechanisms exist to detect accidentally submitted sensitive data.
- [ ] Retention, deletion, backup handling, and test data policies are appropriate.
- [ ] Tests cover unauthorized access, data export, missing labels, and processing-purpose changes.

## Key Takeaways

**Data classification is a decision about impact and protection level**, not merely sticking a label on a table or file. You must understand what data is being processed, who owns it, what it is used for, how it could be inferred or abused, and maintain consistent protection across every copy and trust boundary. Only then can a system enforce least privilege, protect sensitive data properly, and fail safely when information is incomplete prior to deployment.
