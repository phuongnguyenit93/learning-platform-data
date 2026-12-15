# Data Inventory: Inventorying Data for Protection and Security Assurance

## Learning Objectives

After this lesson, learners will be able to:

1. Explain what **data inventory** is and why an organization cannot adequately protect or evaluate data it does not know exists.
2. Distinguish **data inventory**, data catalog, asset register, data classification, data discovery, data flow maps, lineage, and records of processing activities.
3. Identify **datasets, copies, sensitive fields, provenance, purposes, owners, storage/processing systems, recipients, access permissions, retention periods, and protection status**.
4. Build an inventory aligned with the **data lifecycle**: collection -> transmission -> usage -> sharing -> publication -> backup -> retention -> deletion/anonymization.
5. Design methods to **discover, reconcile, and verify completeness/accuracy** of inventories across databases, object storage, logs, queues, caches, workstations, CI/CD, cloud, and third-party services.
6. Link inventory records to **risk scenarios, security requirements, controls, test cases, audit evidence, and findings** within a security assurance program.
7. Establish ownership, keep inventories updated alongside architectural changes, and govern **unknown, unverified, misclassified, or out-of-scope** items.

In the **SECURITY_SECURITY_ASSURANCE** module, the objective is to evaluate **with evidence** that systems meet security requirements—from risk analysis and controls to testing, auditing, and remediation. Data inventory provides the basis to answer: **Where do data assets needing protection reside, which components do they traverse, who is accountable, what protection requirements apply, and does the evidence truly cover the entire scope?**

## 1. What Is a Data Inventory?

A **data inventory** is a structured, maintained, and verified register of **datasets and where data resides or is processed** within a defined scope. Each entry must contain sufficient information for the organization to make protection decisions, manage lifecycles, assess risks, and verify security control effectiveness.

A strong inventory does not merely state "we have a customer database" but specifies, for example:

- What information each table or record set contains, its sensitivity level, business purpose, and owner.
- Where data originates; **which copies** exist in caches, object storage, exports, backups, logs, test environments, and external services.
- Read/write flows, accounts permitted to access or decrypt, and how data is shared with partners.
- Rules governing how data must be **retained, minimized, anonymized, or deleted**, and to what extent results can be verified.
- Relevant **confidentiality, integrity, availability, accountability, and privacy** requirements.
- Who verified the accuracy of the record and the timestamp of that evidence.

### 1.1. From "Having Data" to "Being Able to Assure"

A payment system has an encrypted database and an API using HTTPS. The operations team concludes: "Payment data is secure."

However, a nightly job might export **CSVs to another bucket**, debug logs might record partial identifiers, and an analytics system might retain **copies longer** than the primary system. Without knowing those locations exist, an assurance reviewer cannot easily verify:

1. Which data falls under protection requirements.
2. Which controls **must apply to each copy and flow**.
3. Which test results belong to the **exact asset, environment, and period**.
4. Where evidence is missing and which findings must be opened.

**Principle:** A data inventory is an **input for selecting and verifying security controls**, not itself proof that all data is secure. A list can be thorough while storage buckets remain public; conversely, a well-encrypted database cannot rescue an **uninventoried copy**.

### 1.2. How Inventory Differs from Related Records

| Concept | Question Answered | Key Difference |
|---|---|---|
| **Data inventory** | Which datasets exist/are processed, where, managed by whom, and in what state? | Oriented toward **governance, protection, and traceability of data assets** |
| **Data catalog** | How are datasets described, searched, and understood? Schemas, glossary, usage? | May serve discovery/analytics; may lack lifecycle controls or security evidence |
| **Asset register** | Which organizational assets need management? | Broader than data: systems, keys, identities, servers, software |
| **Data classification** | What sensitivity/value level does data belong to? | An **attribute and assessment process** applied to the inventory |
| **Data discovery** | How are locations where data resides found? | An **activity**; does not itself guarantee accurate metadata or ownership |
| **Data flow map/DFD** | Which components, boundaries, and actors does data move through? | Supplements the catalog with **relationships and transmission paths** |
| **Data lineage** | What origins, transformations, and dependencies does data pass through? | Helps trace downstream impact and derived copies |
| **Record of processing** | Why does processing involving personal data occur, and who participates? | Has dedicated governance/privacy goals; can link to, but is not identical to, a technical inventory |
| **CMDB / service inventory** | Which systems, services, and configurations are running? | Helps discover infrastructure, yet does not fully identify all data contents |
| **Backup catalog** | Which backups are recoverable, where, and using which keys? | **One input** for lifecycle inventory; does not replace the full inventory |

These records may share IDs and metadata. Avoid creating **multiple conflicting sources of truth** where owners and classifications contradict each other without synchronization mechanisms.

## 2. Selecting the Right Inventory Unit

An inventory item does not have to be a single **database table** or **physical file**. A useful unit is typically a **dataset or data group sharing a common purpose and protection requirement**, paired with a list of storage/processing locations and relationships to technical assets.

### 2.1. Data Granularity Levels

| Level | Example | When Needed? |
|---|---|---|
| **Domain / business group** | Customer, Payment, Employee | Assigning accountability, scoping, impact assessment |
| **Logical dataset** | Customer profiles, refund instructions, audit trails | Defining classification, purpose, protection requirements |
| **Physical store** | DB schema/table, bucket/prefix, queue/topic, SaaS workspace | Implementing/checking actual permissions and configurations |
| **Field/attribute** | Full name, customer ID, bank account, address, token | Assigning precise sensitivity, masking, minimization |
| **Copy/representation** | CSV, snapshot, cache entry, log excerpt, warehouse extract | Detecting where data is scattered, transformed, or long-retained |
| **Data flow/processing job** | API -> DB; DB -> export worker -> partner | Identifying trust boundaries, recipients, security controls |
| **Key/access dependency** | KMS key, service identity, export link | Knowing who can read/decrypt or delete data |

One logical dataset may span multiple physical stores; one physical store may hold multiple logical datasets with **different sensitivity levels**. Therefore, never equate "one bucket = one data asset" or "one table = one data owner."

### 2.2. Distinguishing Source Data, Derived Data, and Metadata

- **Source data:** Customer/order records received via primary functions.
- **Derived data:** Spend summaries, statistical reports, analytical features, or embeddings.
- **Copies:** Backups, snapshots, caches, read replicas, data exports.
- **Metadata:** IDs, timestamps, locations, relationships, access info. Metadata can also be sensitive.
- **Secrets:** API tokens, session credentials, private keys, or decryption capabilities; do not store raw secret material inside the inventory.
- **Evidence:** Audit logs, approval records, or reconciliation evidence; may contain sensitive data and require dedicated lifecycle management.

**Transformed data does not always become "non-sensitive."** Summary tables over overly small groups, *pseudonymized* data, or embeddings may still carry re-identification or disclosure risks. Evaluate based on **nature, usage context, and linkability**, not field names alone.

## 3. Starting from Business Objectives and Protection Scope

Before running scanners, define the governance objective: **which systems, which data, which period, and which types of loss matter**.

### 3.1. Minimum Scoping Record

| Question | Illustrative Example |
|---|---|
| **Which system?** | Refund Service and supporting refund components |
| **Which business process?** | Creating, approving, executing, reconciling, and archiving refund records |
| **Which data?** | Customer ID, beneficiary, amount, approval status, payment evidence |
| **Which environments?** | Production, staging containing real data, backups, and related analytics zones |
| **Who participates?** | Customer portal, staff, operators, Payment Provider, BI |
| **Which dependencies?** | API gateway, database, KMS, object storage, queues, SaaS, CI/CD |
| **Which timeframe?** | Release version and current-state capture timestamp, review schedule, and trace history |
| **Initial limitations?** | One vendor system lacks inventory inspection access; tracked as a gap |

Avoid lumping all "enterprise data" into one file if the organization cannot verify it. Inventories can be rolled out **by system/domain/risk**, provided unexamined areas, owners, and expansion plans are clearly documented.

### 3.2. Categorizing by Impact and Requirements

| Data Group | Harm to Consider | Suggested Security Requirements |
|---|---|---|
| Identity, contact information | Disclosure, identity theft, personal data exposure | Access restriction, masking, purpose limitation, retention/deletion |
| Payment and beneficiary details | Wrong recipient, fraud, leakage | Integrity, maker-checker, transit/rest protection, reconciliation |
| Access tokens and secrets | Privilege theft | Secret management, least privilege, avoid logging, rotation/revocation |
| Approved transaction data | Post-approval alteration | Versioning, immutable approval context, audit and immutability tests |
| Summary/analytics reports | Leakage or inference from small groups | Re-identification risk assessment, user/purpose-scoped permissions |
| Audit and security logs | Missing evidence, log tampering/deletion, metadata exposure | Integrity, retention, read/write restrictions, and log-loss checks |
| Backups/snapshots | Copy exposure or inability to restore | Encryption/key management, retention limits, recovery drills |
| Public information | Content tampering or source spoofing | Integrity and origin protection, even without confidentiality needs |

Classification levels such as *Public, Internal, Confidential, Restricted* are **naming examples**. Organizations must define thresholds, decision criteria, approvers, and sensitivity inheritance rules from source data; never arbitrarily slap on a "Confidential" label and treat protection as complete.

### 3.3. Classification Is Not Only About Secrecy

**CIA** reveals how data matters across distinct dimensions:

- **Confidentiality:** Who must not view it? What is the impact of disclosure?
- **Integrity:** Which content or states must not be altered without authorization? Who verifies reconciliation?
- **Availability:** Which data must recover within approved RPO/RTO targets?

For an **audit trail**, integrity and retrievability may be paramount; for an **API secret**, leaking even a short string poses high risk. Hence, inventories should store **protection requirements** rather than relying solely on a single severity label.

## 4. Discovering Data Across the Lifecycle and Actual Flows

### 4.1. Example Map: Refund Platform

```mermaid
flowchart LR
    C["Customer / Staff"] -->|"Request details"| G["API Gateway"]
    G --> A["Refund API"]
    A --> D[("Primary Refund DB")]
    A --> Q["Queue / outbox"]
    Q --> W["Payment Worker"]
    W --> P["Payment Provider"]
    D --> R["Report/Export Job"]
    R --> O[("CSV Object Storage")]
    R --> B[("Analytics Warehouse")]
    D --> S[("Backup / Snapshot")]
    A --> L[("Audit Logs & Traces")]
    W --> L
    T["Support Team"] -->|"Download report"| O
    K["KMS / IAM"] -. "Permissions and keys" .-> D
    K -. "Permissions and keys" .-> O
```

**The inventory must inspect both edges and nodes**: where data moves from and to, how it is transformed, whether it carries the same sensitivity, which trust boundaries are crossed, and who can read or re-export it.

### 4.2. Stage-by-Stage Checklist

| Stage | Questions to Answer |
|---|---|
| **Collect/ingest** | What is the source, who provides it, is every field truly needed, is input validated/checked? |
| **Transmit** | Which network paths and service boundaries exist; where does TLS terminate, who is the recipient? |
| **Store** | DB/table, object store, file system, log, queue, cache; which region and environment? |
| **Use/transform** | Which jobs/apps read/write, which fields are generated, what sensitivity do outputs inherit? |
| **Share/export** | Which staff, partners, SaaS, and downstream consumers receive data; can they re-export/download/delegate? |
| **Replicate/backup** | Where do snapshots, disaster recovery, read replicas, staging, and offsite data reside? |
| **Retain/archive** | What is the retention period, on what basis, and who approves keeping data longer? |
| **Delete/anonymize** | Where is data deleted from; do logs/backups/derivatives require different handling? |
| **Recover** | Can both data and keys be recovered; after restore, does data meant to be deleted reappear? |

An inventory record should point to a **data flow ID** and **physical location ID**; writing only "source = production DB" fails to catch copies exported to files or vendors.

### 4.3. Commonly Overlooked Places

- Debug logs, stack traces, APM, distributed traces, and incident dumps.
- Queues, dead-letter queues (DLQs), event replay storage, retry tables, and caches.
- Manually exported CSV/Excel files, internally shared files, email attachments, and workstations.
- Staging/test/CI environments holding copies of production data.
- ETL/ELT, data lakes, feature stores, search indexes, analytics sandboxes, and data science notebooks.
- Backups, snapshots, VM images, and multi-region/multi-account copies.
- SaaS vendors, customer care systems, support services, or outsourcers.
- API responses, webhooks, downloadable reports, and still-valid pre-signed links.
- Test documents, incident tickets, screenshots, and audit evidence containing real values.
- Legacy storage, unused tables, and cloud accounts outside standard inventories.

**Never assume a copy does not exist merely because it is absent from source code or architecture diagrams.** Reconcile against actual cloud state, schemas, storage, permissions, and operational activity.

## 5. Data Inventory Record Template

A usable inventory must carry **stable identifiers, ownership details, scope, and verifiable metadata**.

### 5.1. Key Fields to Include

| Group | Key Fields | Assurance Meaning |
|---|---|---|
| **Identity** | `datasetId`, name, description, version | Prevents confusing two datasets or renaming across environments |
| **Business** | Business process/purpose, business owner, data owner | Identifies who assesses value, purpose, and retention |
| **Content** | Data types, sensitive fields, classification level, CIA | Justifies selection of requirements |
| **Source** | Source systems, provenance, lineage, trust level | Reconciles accuracy, tracks derived data |
| **Location** | Physical stores, environment, account/region, bucket/prefix/schema | Verifies the right controls on the right storage locations |
| **Processing** | Systems/processes/jobs, read/write flows, usage purpose | Identifies entry points, data flows, and boundaries |
| **Access** | User groups and machine identities, read/write/export/decrypt permissions | Evaluates least privilege, SoD, and sharing |
| **Transfers** | Recipients/other regions/accounts, transfer method, vendor responsibilities | Inspects data sharing and responsibility split |
| **Lifecycle** | Creation, retention rules, deletion/archive, backup, restore | Verifies data is neither over-retained nor lost unexpectedly |
| **Protection** | Encryption, key refs, DLP, masking, auditing, backups, business controls | Maps required controls |
| **Risk/assurance** | Risk IDs, requirement/control IDs, evidence IDs, findings | Traces to evidence-based assessments |
| **Data quality** | Last seen, last verified, source, confidence, completeness, review due | Distinguishes reliable records from guesswork |
| **Governance** | System owner, steward, control owner, reviewer, status, exceptions | Shows who must act and decision authority |

**Caution:** Do not enter bank account numbers, passwords, secret keys, or real personal data into the inventory to prove they exist. The inventory should use **metadata, field/schema names, tokenized identifiers, or aggregated scanner results** pointing to protected evidence.

### 5.2. Reference YAML Example

The following sample is an **illustrative technical record**, not a mandatory schema for a data catalog or GRC tool. Values do not describe a real system:

```yaml
dataInventory:
  id: DATA-REFUND-INSTRUCTION
  name: Approved refund instruction
  version: "1.0"
  status: verified-example

  business:
    purpose: Execute and reconcile authorized refunds
    processId: PROC-REFUND-PAYOUT
    businessOwnerRole: Payments Business Owner
    dataOwnerRole: Refund Data Owner
    systemOwnerRole: Refund Platform Owner

  content:
    classification: restricted
    categories:
      - customer-reference
      - beneficiary-payment-details
      - approval-and-execution-status
    sensitiveFields:
      - beneficiaryAccountReference
      - approvedAmount
      - approvalActorId
    protectionObjectives:
      confidentiality: high
      integrity: critical
      availability: business-defined

  provenance:
    authoritativeSource: REFUND-PRIMARY-DB
    createdBy: refund-api
    transformedBy:
      - payment-worker
      - refund-report-exporter
    relatedDataFlows:
      - FLOW-REFUND-APPROVAL
      - FLOW-REFUND-PAYOUT
      - FLOW-REFUND-CSV-EXPORT

  locations:
    - id: REFUND-PRIMARY-DB
      type: relational-database
      environment: production
      scopeRef: payments-prod-db/refunds
      dataRole: authoritative
    - id: REFUND-REPORT-BUCKET
      type: object-storage
      environment: production
      scopeRef: payments-report-bucket/refund-exports/
      dataRole: derived-copy
      reviewState: requires-validation
    - id: REFUND-BACKUP
      type: encrypted-backup
      environment: disaster-recovery
      scopeRef: backup-catalog/REFUND-DB
      dataRole: recoverable-copy

  access:
    readerRoles:
      - authorized-payments-operator
      - audited-report-service
    writerRoles:
      - refund-api
      - payment-worker
    privilegedAccessReviewId: IAM-REVIEW-REFUND
    secretMaterialIncluded: false

  lifecycle:
    retentionRuleRef: RETENTION-REFUND-RECORDS
    deletionWorkflowRef: DELETE-REFUND-DATA
    backupsIncluded: true
    downstreamDeletionDependencies:
      - REFUND-REPORT-BUCKET
      - REFUND-ANALYTICS

  security:
    requirementIds:
      - DATA-01
      - ENC-02
      - AUTHZ-05
      - AUDIT-03
    controlIds:
      - CTRL-REFUND-READ-AUTHZ
      - CTRL-REFUND-ENCRYPTION
      - CTRL-REFUND-EXPORT-AUDIT
    evidenceIds:
      - EV-DB-ENCRYPTION-CONFIG
      - EV-EXPORT-AUTHZ-TEST
      - EV-RETENTION-JOB-TEST
    openFindings:
      - FIND-EXPORT-COVERAGE-01

  verification:
    sources:
      - service-architecture-reviewed
      - database-schema-inspected
      - object-storage-scan
    lastObservedAt: "2026-11-25"
    lastVerifiedAt: "2026-11-26"
    reviewerRole: Data Protection Reviewer
    confidence: partial
    limitations:
      - Vendor analytics export not yet independently verified
```

Values such as `EV-EXPORT-AUTHZ-TEST` are **references** only. To conclude a control passes, you must be able to open test results containing **target, timestamp, expected/actual result, deployed version, and limitations**. A `classification: restricted` field in YAML does not prove data is encrypted or that unauthorized parties cannot download the file.

### 5.3. Do Not Equate "Unknown" with "Not Applicable"

Every critical field should carry an interpretable status:

| Status | Meaning | Appropriate Decision |
|---|---|---|
| **VERIFIED** | Sufficiently recent, properly scoped evidence exists to confirm | Usable for conclusions within those boundaries |
| **DISCOVERED** | Identified by a tool or surveyor, not yet fully verified | Assign owner to reconcile and classify |
| **DECLARED** | Self-declared by system owner; lacks independent verification | Useful as a starting point; do not infer completeness |
| **UNKNOWN** | Unknown or missing verification data | Record gap/risk, investigate further |
| **NOT_APPLICABLE** | Justified and approved reason for non-applicability | Monitor conditions for change |
| **STALE** | Evidence/config may no longer reflect current state | Re-scan/re-review before concluding |
| **RETIRED** | Asset no longer operates per lifecycle closure process | Confirm whether copies/backups/retention still exist |

Do not mark `NOT_APPLICABLE` merely because a scanner lacked permissions to inspect that data zone. **Inability to observe does not prove non-existence.**

## 6. Process for Building a Data Inventory

### Step 1 — Define Policy, Scope, and Accountable Parties

Determine:

1. System scope, environments, tenants, accounts, regions, and partners.
2. **High-impact** data or flows requiring priority.
3. Data owners, system owners, security/privacy reviewers, and vendor contacts.
4. **Authoritative** inventory sources at each layer.
5. Capture timestamps, completeness/gap criteria, review schedules, and triggers.

For large systems, inventories can be built **by domain and risk priority**, provided a list of uncovered areas is maintained rather than claiming "the entire organization is inventoried."

### Step 2 — Collect System Owner Declarations

Interview system owners, data owners, developers, SREs, DBAs, analytics teams, and vendor managers. Request:

- Primary/secondary storage locations, read/write paths, exports, and downstream consumers.
- Usage purposes, authorized groups, approval flows, and sharing.
- Migration, cache, backup, debug, support, and incident-handling flows.
- Retention and deletion policies as actually applied.
- Existing legacy or "temporary" paths.

These are **declarations requiring reconciliation**, not complete evidence. Operators may forget an old bucket or an export created by another job.

### Step 3 — Technical Discovery via Authorized Sources

| Inspection Source | Useful Findings | Precautions |
|---|---|---|
| **Database metadata** | Schema/table/column, owners, tags, access grants | Do not read actual data dumps if only metadata is needed |
| **Cloud inventory/config** | Buckets, volumes, snapshots, databases, regions/accounts, encryption config | Scan all accounts/regions; scanner permissions and tagging may have gaps |
| **Storage/object metadata** | Prefixes, object types, timestamps, lifecycle rules, public/link access | Filenames do not always describe contents; object versions may be hidden |
| **Code/config review** | Connection strings, data export jobs, API routes, queue topics | Runtime paths, feature flags, or out-of-repo jobs may differ |
| **IaC/pipeline manifests** | Services, storage, roles, and artifact creation paths | Drift/manual changes and legacy resources |
| **Event/queue inventory** | Topics, subscriptions, DLQs, replay stores, retention | Do not inspect full payload contents without authorization |
| **Logs/telemetry schemas** | Fields potentially containing IDs, secrets, or personal data | Log sampling may miss items; avoid duplicating sensitive data |
| **DLP/sensitive-data discovery** | Indicators of sensitive fields or content | False positives, false negatives, and scanner scope |
| **Data warehouse/BI catalogs** | Extracts, transforms, dashboards, shared datasets | Lineage and sharing permissions may reside in separate tools |
| **Vendor contracts/configs** | Processors, destinations, support access, retention | Vendor reports must match the exact service/scope and be current |
| **Backup/DR catalogs** | Snapshots, retention times, keys, cross-region copies | Encrypted backups do not prove restore capability |

**Securing discovery activities:** Use read-only accounts with appropriate least privilege, control access to scan results, **never store raw secrets/PII in reports**, throttle scans to avoid production impact, and obtain approval for sensitive actions.

### Step 4 — Normalize and Link Copies

A field like `customerId` may appear in DBs, event streams, CSVs, and logs; decide:

- Which **logical dataset** do these physical copies belong to?
- Which copy is authoritative, which is regenerated, and which exists only for investigation?
- Which workflows transform or **anonymize/aggregate data**?
- Does ownership of derived copies change accountability?
- Which protection rules must be **inherited**, and under what conditions is downgrading allowed?
- Have IDs been assigned to **data flows** to verify both sender and receiver?

Do not automatically merge assets with **different purposes, owners, or retention** merely because they share a schema. For example, an audit refund report has different retention obligations than an API cache.

### Step 5 — Verify with Owners and Independent Sources

Review with data/system owners: names and purposes, classification, storage locations, recipient lists, encryption/permission states, and retention. Reconcile declarations against **actual configurations, data flows, and access/deployment history**.

Document clearly:

- What **has been verified**, how, and when.
- What is solely **self-declared by one party**.
- Where **inspection access is missing**, requiring vendor assurance or tickets.
- Discrepancies found between documentation and live systems.

### Step 6 — Map Security Controls and Assess Gaps

For each dataset/location/flow, link:

- Risk scenario and security objective.
- Requirements for access, encryption, masking, auditing, minimization, backup, and deletion.
- Control owner, operating mechanism, and evidence.
- Finding ID if protection is missing, unverifiable, or out of scope.

**Example:** If report CSVs containing beneficiary accounts are generated in object storage with download links, the inventory must trigger checks on **download permissions, link expiry, encryption, and retention**; concluding "the DB is encrypted" does not cover this path.

### Step 7 — Maintain Through Operational Mechanisms

Establish:

- Review schedules aligned with risk levels and audit cycles.
- Triggers from **adding fields, storage, vendors, APIs, ETLs, backups, deployment regions, or policies**.
- Mechanisms reporting ownerless items, stale metadata, and discovery findings outside the inventory.
- Evidence storage with access/retention controls and retest duties upon fixes.
- Measurements of **coverage and quality**, not merely counting entered records.

## 7. Data Flow, Lineage, and Trust Boundaries

A data inventory is just a list without relationships. For security assurance, you must know **where data moves, how it transforms, and who can access it at each step**.

### 7.1. Illustrative Data Flow Table

| Flow ID | Source | Destination | Data Transferred | Boundary / Risk | Controls to Verify |
|---|---|---|---|---|---|
| `FLOW-01` | Customer browser | Refund API | Requests, identifiers | Internet -> application | TLS, authn/authz, input validation |
| `FLOW-02` | Refund API | Primary DB | Instructions and approval state | Service -> datastore | Least privilege, encrypt-at-rest, integrity |
| `FLOW-03` | DB/worker | Payment Provider | Execution details | Organization -> vendor | Endpoint auth, minimization, audit, contract |
| `FLOW-04` | DB | CSV object storage | Beneficiary and status reports | DB -> export/download | Export authz, link scope/expiry, retention |
| `FLOW-05` | DB | Backup/DR | Recovery copies | Different region/account | Encryption/key access, restore test, retention |
| `FLOW-06` | API/worker | Log platform | Audit events and metadata | App -> observability | Redaction, protected logs, event completeness |
| `FLOW-07` | DB | Analytics warehouse | Analytics dataset | Production -> analytics | Field minimization, classification, user access |

At each boundary, distinguish **protected transit** from **receiving endpoint permissions**. Proper TLS protects the channel in transit, yet does not stop a receiving service from **re-exporting or storing data with improper permissions**.

### 7.2. Connection to Data Lineage

A BI system turns payment tables into store-level statistics. Lineage helps determine:

1. Field provenance and trustworthiness.
2. Transformation, filtering, join, and aggregation rules.
3. Whether the new dataset **inherits sensitivity or retains inference risks**.
4. When source data is altered/deleted, which downstream datasets and backups require re-evaluation.
5. During an incident, **which datasets may be affected along dependency paths**.

Lineage may be declared via job manifests, ETL metadata, or catalog tools; dynamic flows must be reconciled against **actual runtime** and permissions. Never assume a route absent from a diagram does not exist.

### 7.3. Discovering "Shadow Data"

**Shadow data** refers to data existing outside expected managed locations or processes—for example, an export sitting in a personal folder or an unowned bucket. It is not necessarily malicious: it may stem from debugging, testing, or emerging business needs.

When found:

1. **Do not delete immediately before assessing** whether retention, investigation, or dependencies apply.
2. Identify classification, source, purpose, creator, and users.
3. Contain current risk via appropriate permissions/configurations.
4. Update the inventory and risk register; create a finding if out of policy.
5. Decide whether to **retain in a managed location, transform, minimize, or delete** per decision.
6. Review **export or logging processes** to prevent recurrence.

## 8. How Data Inventory Connects to Security Controls

The inventory provides the **scoping foundation** for security assurance. It helps assessors know which clauses apply and **whether all locations were actually inspected**.

### 8.1. Traceability Chain

```mermaid
flowchart TD
    A["Business & data protection<br/>objectives"] --> B["Data inventory:<br/>dataset, copy, flow, owner"]
    B --> R["Classification, risk scenarios<br/>and impact level"]
    R --> Q["Applicable requirements/<br/>standards per scope"]
    Q --> C["Security controls<br/>and control owners"]
    C --> T["Tests + audit evidence<br/>by dataset/location/version"]
    T --> D{"Sufficient scope,<br/>criteria met?"}
    D -- "No" --> F["Finding, risk decision,<br/>remediation/retest"]
    F --> C
    D -- "Yes" --> E["Scoped assurance<br/>conclusion"]
    E --> M["Monitor changes<br/>and data drift"]
    M --> B
```

### 8.2. Sample Data - Risk - Control - Evidence Matrix

| Asset / Scope | Risk Scenario | Controls to Review | Evidence to Collect |
|---|---|---|---|
| Primary customer DB | Unauthorized party reads/modifies records | Authz, DB grants, encryption, integrity | Negative access tests, IAM/DB config, audit logs |
| Refund approval records | Instruction beneficiary altered post-approval | Versioned approval, SoD, immutable business evidence | State-machine tests, approval events, worker tests |
| Export CSV | Overly broad share link or long-lived file | Download authorization, encryption, lifecycle policy | IAM/bucket configuration, link test, retention job result |
| API/worker logs | PII/tokens accidentally written to logs | Redaction, log access control, retention, detection | Log schema review, redaction test, access review |
| Queue/DLQ | Messages with sensitive data read without authorization | Message ACL, retention, encryption, replay control | Broker config, negative access test, DLQ inventory |
| Backup/snapshot | Copy exposed or unrecoverable | Storage encryption, key protection, restore procedure | Backup catalog, KMS policy, restore drill |
| Analytics warehouse | Derived copy shared with wrong group | Least privilege, classification, minimization | Warehouse grants, lineage, export/access tests |
| Vendor processor | Data sent to unauthorized party or out of scope | Transfer authorization, vendor review, appropriate contract/evidence | Data flow record, approved vendor configuration, assurance evidence |

**Do not** attach a single "encrypted DB" evidence ID to every row merely because data originated from that DB. Each copy/boundary has **its own configuration, owner, and risks**.

### 8.3. Mappings Must Have Verification Criteria

Example requirement:

> `DATA-EXPORT-01`: Every production export file containing sensitive customer data must have an owner, classification, authorized downloaders, lifecycle limit, and transit/rest protection evidence per applicable baseline.

To verify, an assurance reviewer needs:

- **Population:** All export jobs, buckets/prefixes, file shares, and download paths in scope.
- **Control:** Policies verifying permission on creation/download; storage, encryption, and lifecycle configs.
- **Test:** Unauthorized accounts cannot download; expired files are handled per rules; unnecessary fields are stripped.
- **Evidence:** Config snapshots tied to account/region; negative download tests; access logs; retention inspection records.
- **Limitations:** Vendor extracts or manual exports excluded from the denominator must be disclosed.

Without an inventory of export jobs, **completeness cannot be concluded** merely by testing two files the team happened to remember.

## 9. Inventory Serving Privacy, Retention, and Deletion

A data inventory is crucial for lifecycle and privacy management, yet **does not itself prove compliance with a specific statute**. Applicable legal/contractual requirements must be determined by authorized specialists based on system, data type, purpose, and relevant jurisdictions.

### 9.1. Purpose and Minimization

For each logical dataset, ask:

- Why is **each group of fields** collected?
- Can tokens, references, aggregates, or reduced-precision values replace raw originals?
- Which systems need plaintext and which only need derived data?
- Which user groups/vendors need read access; are lower privileges sufficient?
- Do test/analytics data require intact production records?

For example, a refund trend report might only need **transaction counts and total amounts across sufficiently large groups**, not individual customer names, account numbers, or addresses. However, inference risks must be assessed if groups are too small or linkable to external sources.

### 9.2. Retention Has Multiple Clocks

Do not assume primary database retention automatically applies to every copy. For example:

| Location | Storage Purpose | Issues to Verify |
|---|---|---|
| Primary transaction DB | Supports business, reconciliation, and retention obligations | Retention rules are versioned and match record types |
| Audit log | Investigation, accountability | No excess logging, tamper/deletion protection, suitable retention |
| Export CSV | Supports temporary reporting | TTL/lifecycle and file download permissions |
| Analytics | Statistics, forecasting | Minimization, re-identification risk, and separate retention |
| Backup | Disaster recovery | Restore capability and how deleted data reappears post-restore |
| Support ticket | Incident resolution | Attachments/screenshots containing PII, access, and retention limits |
| Vendor SaaS | Contracted service | Processing confirmation, retention, deletion, and recipient rights |

Retention periods have **no single universal default** valid for all data types. Mandatory retention obligations, legal holds, or business-owner-approved periods may apply. The inventory should link to **rules and decision-makers**, rather than filling in "90 days" from a generic template.

### 9.3. Verifying Data Deletion

Deleting from the primary DB may not equate to full deletion:

1. Identify **data lineage and copies** remaining in scope.
2. Distinguish logical deletion, physical deletion, anonymization, and crypto-erasure; each has distinct safety prerequisites.
3. Check impact on **backups, read replicas, caches, search indexes, exports, event replays, and vendors**.
4. Ensure deletion does not destroy records **legally required to be kept or needed for investigations** where rules apply.
5. Verify via **workflow/run IDs, expected vs. actual, row reconciliation, and exception lists**, not merely "DELETE returned success."
6. Define handling for **data reappearing after restore**: e.g., reapplying deletion tombstones/retention policies.

Using **crypto-erasure** (destroying keys to render data undecipherable) can only provide assurance under an evaluated **key and copy model**. If a single DEK covers multiple records that must be retained, key destruction is not a viable selective deletion method; if plaintext exists elsewhere, destroying one key does not erase that copy.

### 9.4. Data Residency and Third Parties

When data moves to another account, region, or organization, the inventory should record **verified storage/processing locations, recipients, operational roles, purpose, onward transfer flows, audit rights, and deletion/return terms**.

Do not assume "data stays in one region" solely from database configs, as logs, support tooling, backups, or SaaS services may operate elsewhere. Inspect **the exact service scope and vendor documentation/evidence**; record unverified locations.

## 10. Ownership Governance and Division of Responsibilities

An inventory record without an owner easily becomes an "unowned list" and goes stale.

### 10.1. Typical Responsibilities

| Role | Responsibility |
|---|---|
| **Business/data owner** | Defines purpose, value, classification, retention, and data usage/sharing decisions |
| **System owner** | Identifies all system components and flows; coordinates inventory and evidence |
| **Data steward/catalog owner** | Maintains metadata, quality, lineage, ID normalization rules, and review schedules |
| **DBA/cloud/storage owner** | Provides physical location configs, permissions, backups, storage lifecycles, and evidence |
| **Application/engineering owner** | Defines fields, schemas, APIs, queues, ETL/exports, and data processing logic |
| **Security control owner** | Builds and proves controls: IAM, encryption, DLP, auditing, monitoring |
| **Privacy/compliance advisor** | Assists in defining protection requirements, processing records, and applicable obligations |
| **Vendor/third-party manager** | Tracks recipients, contractual obligations, and properly scoped assurance evidence |
| **Risk owner** | Manages risk of missing/unprotected data; processes/escalates decisions |
| **Security assurance / QA** | Verifies inventory completeness/accuracy and related control effectiveness |
| **Internal audit** | Conducts independent evaluation within assigned scope |

Never assume a data steward has authority to **downgrade information classification**, or that a system owner may **accept all risks and waive obligations**. Decisions must follow actual delegated authority.

### 10.2. Illustrative RACI

RACI: **R** - Responsible; **A** - Accountable; **C** - Consulted; **I** - Informed.

| Activity | Data owner | System owner | Data steward | Control owner | Security assurance |
|---|---|---|---|---|---|
| Define data purpose/classification | **A/R** | C | R | C | C |
| List physical stores and data flows | C | **A** | R | R | C |
| Verify population and technical sources | C | **A** | R | R | C |
| Propose/verify controls per classification | **A** (data requirements) | R | C | **R** (controls) | C |
| Maintain inventory and track stale records | C | A | **R** | C | C |
| Periodic independent assurance evaluation | C | C | C | C | **A/R** |

This matrix is an example. For risks failing controls, the **risk owner** and risk-acceptance authority must be engaged via a separate process, not inferred from RACI cells in this table.

### 10.3. Shared Responsibility

When using managed databases, cloud storage, or SaaS, parties hold different responsibilities. For example:

- **Cloud provider:** May provide inventory, audit, and protection tools for certain infrastructure layers per the published responsibility model.
- **Customer organization:** Remains accountable for defining **which data is uploaded, who has read access, KMS permissions, export files, retention, tenant configuration, and integrated services** within its managed scope.
- **Data-processing vendor:** May supply reports/evidence on storage locations, protections, and deletion within committed scope, yet that evidence must be evaluated for **service, period, region, and exceptions**.

A report stating "provider supports encryption at rest" does not prove customer CSV files **lack public read access**, or that copies no longer reside at sub-recipients.

## 11. Testing and Auditing Inventory Completeness and Accuracy

**What documentation claims** and **where data actually resides** must be reconciled using appropriate methods. Assessors cannot simply ask system owners "is everything listed?" and mark PASS.

### 11.1. Three Assessment Layers

| Layer | Question | Evidence |
|---|---|---|
| **Design effectiveness** | Does the inventory process properly define scope, sources, owners, copies, classification requirements, and review timing? | Inventory standard, metadata schema, DFD, procedures, and review rules |
| **Implementation** | Do an actual catalog/inventory, discovery permissions, source connectors, and accountable owners exist? | Scanner configurations, metadata repository, owner assignments, pipelines |
| **Operating effectiveness** | During the period, were new datasets/copies detected, classified, inspected, and gaps resolved on time? | Discovery runs, reconciliations, change links, review decisions, findings, and retests |

An inventory that is complete today may **become inaccurate tomorrow** if CI/CD spins up a new bucket or ETL pushes data to a new vendor without updating metadata.

### 11.2. Coordinated Verification Checks

1. **Completeness:** Pull independent inventories from cloud/database/CI/CD/warehouses and reconcile against entries expected in the data inventory.
2. **Accuracy:** Sample records in the data inventory and verify owner, classification, physical location, IAM, retention, and data flows.
3. **Timeliness:** Check whether changes during the period triggered updates and reassessments per rules.
4. **Coverage:** Cover production, environments holding sensitive data, vendors, accounts, regions, legacy systems, queues, backups, and exports.
5. **Data lineage:** Trace from a sensitive field to downstream copies and back.
6. **Control mapping:** For verified sensitive records, inspect associated access/encryption/logging/deletion evidence.
7. **Failure handling:** Are lost scanner permissions, schema errors, or API timeouts flagged as **degraded/unknown** rather than counted as "no data"?
8. **Remediation:** Have ownerless datasets or mispermissioned storage triggered findings, fixes, and retests?

No fixed sample size guarantees adequacy for every inventory. Sample based on **risk level, volume, change frequency, defect history, and assessment objectives**; certain metadata sources allow full automated reconciliation, while classification/purpose accuracy requires dedicated verification methods.

### 11.3. Gherkin Tests

```gherkin
Feature: Data inventory coverage and assurance

  Scenario: A new sensitive export store is detected
    Given refund exports contain restricted payment details
    And a new export bucket is created in an in-scope cloud account
    When the approved discovery and reconciliation job runs
    Then the bucket must be linked to an inventory record or gap finding
    And a responsible system owner must be identified
    And protection requirements must be evaluated for the new copy

  Scenario: A missing scanner region must not be counted as empty
    Given the discovery job should scan regions R1 and R2
    And the scanner loses permission to inspect region R2
    When the inventory coverage report is generated
    Then R2 must be marked as unknown or degraded
    And inventory completeness must not be reported as fully verified

  Scenario: A changed dataset requires classification review
    Given an analytics dataset was reviewed without bank details
    When a deployment adds a beneficiary-account field to the export
    Then the dataset must be flagged for classification review
    And downstream access and retention controls must be re-evaluated

  Scenario: Deletion includes dependent copies
    Given customer record C100 has a validated deletion instruction
    And applicable retention rules allow deletion
    When the deletion workflow completes
    Then primary and eligible downstream copies must be reconciled
    And retained or delayed copies must have documented reasons
    And the action must produce verifiable evidence

  Scenario: Data inventory evidence must match production
    Given the last storage access review covered release V1
    And release V2 adds a new download endpoint
    When assurance evaluates the current production environment
    Then the V1 evidence alone must not establish V2 download coverage
    And the new flow must be verified or recorded as a gap
```

Gherkin describes **expected behavior**; authorized tests must be implemented, recording **actual results, timestamps, environments, datasets/scope, versions, executors, and limitations**. A test using mock data in staging cannot on its own prove all production paths are covered.

### 11.4. Example Reconciliation Tool Logic

The pseudocode below illustrates **reconciliation** between declared inventory and discovered storage lists without reading sensitive data:

```text
scope = load_approved_scope(accounts, regions, environments)
declared = load_inventory_records(scope)
discovered = collect_storage_metadata_with_read_only_access(scope)

if discovered.has_permission_errors or discovered.has_partial_results:
    record_coverage_gap(scope, discovered.failed_sources)
    mark_assurance_scope_as_degraded()
    # Do not treat unreadable sources as empty sets.

for resource in discovered.confirmed_resources:
    linked = find_inventory_location_by_stable_id(declared, resource.id)

    if linked is None:
        create_discovery_finding(resource.id, "UNREGISTERED_DATA_LOCATION")
        assign_owner_or_escalate(resource)
        continue

    if location_or_classification_may_have_changed(linked, resource):
        require_owner_review_and_control_reassessment(linked, resource)

for item in declared:
    if not observed_in_complete_authoritative_sources(item, discovered):
        mark_for_investigation(item)  # Do not automatically delete inventory entries.

publish_report_with_population_coverage_and_evidence_references()
```

**Note:** Metadata collection may miss datasets **inside closed managed services** or buckets holding multiple logical datasets. Hence this algorithm only aids **physical resource discovery**; schema/flow/catalog/vendor assessments and business reviews remain necessary.

## 12. Measuring Quality, Coverage, and Freshness

### 12.1. Each Metric Requires an Accurate Denominator

| Metric | Meaning | Common Misinterpretation |
|---|---|---|
| **Discovery coverage** | Sources, accounts, regions, environments with active scanners or inspection methods | Does not prove all data contents have been identified |
| **Inventory registration coverage** | Known data locations having records and owners | Undiscovered assets may sit outside the denominator |
| **Classification coverage** | Datasets with confirmed classification levels | Self-declared labels may not match actual contents |
| **Lineage coverage** | Flows/copies with recorded source-destination relationships | Dynamic runtime flows may still be missing |
| **Protection evidence coverage** | Sensitive datasets with tests/evidence for applicable controls | One DB test does not cover export copies |
| **Retention rule coverage** | Datasets with approved rules and deletion/retention paths | Having a rule does not prove deletion occurred |
| **Ownerless inventory rate** | Locations/datasets lacking an accountable owner | Named owners who no longer hold the actual role |
| **Stale record rate** | Metadata overdue for verification or changed post-verification | No updates does not mean no changes |
| **Unresolved discovery gaps** | Unscannable/unverified places or unresolved shadow data | Must triage by risk, not merely count |
| **Time to reconcile** | Time from detecting a new asset to verifying and attaching controls | Closing a ticket does not equate to evaluating effectiveness |

### 12.2. Example of Scoped Coverage Calculation

Suppose independent cloud inventory detects **150 in-scope storage locations**, of which **120 locations are linked to the data inventory** and **30 are unregistered**; among the 120 linked locations, **10 lack an owner**.

```text
Registration coverage = 120 / 150 = 80%
Unregistered known locations = 30
Locations without owner = 10
```

**80% does not mean the organization knows 80% of all data.** If the scanner lacked permissions to inspect another cloud account, the denominator of 150 only reflects **successfully inspected sources**. Reports must state account/region coverage and unobserved areas.

Certain metrics may use ratios **over datasets**, **over physical stores**, or **over data flows**; these three denominators must not be mixed. One dataset with five copies creates five storage protection obligations, yet represents one logical record.

### 12.3. Do Not Optimize for "More Records Is Better"

An inventory with thousands of records where:

- The same data appears repeatedly due to missing stable IDs.
- Default data owners are wrong or have departed.
- Most classification fields equal UNKNOWN.
- Exports/downloads and data flows are unknown.
- There are no links to security controls or test evidence.

...can be **less useful** than a smaller inventory that is **properly scoped, verified, and prioritizes crown jewels**. Track **quality, reliability, responsiveness to change, and gap risks**.

## 13. Continuous Assurance and Change Management

### 13.1. Events That Mandate Inventory Updates

- Adding a sensitive data field, changing schemas, or modifying ETL transformations.
- Deploying a new API/export, creating a new bucket/prefix, queue/DLQ, cache, or log.
- Changing vendors, cloud accounts, storage regions, analytics systems, or sharing methods.
- Moving production data to test/staging or reusing data for a new purpose.
- Modifying encryption/key policies, permissions, access models, DLP, or data masking.
- Changing retention/deletion, backup/DR, restore mechanisms, legal holds, or decommissioning services.
- Detecting data exposure, vulnerabilities, access anomalies, audit findings, or ownerless resources.
- Migrations, decommissioning, moving data to legacy archives, or retiring a microservice.

**Change workflows** should include the question: "Does this change create or move data, alter access, add recipients, or change classification or retention?" If yes, require an **inventory diff and security/privacy impact review**.

### 13.2. Inventory Checks in CI/CD and Cloud

Integrations may include:

1. Code reviews requiring declaration of new **logical datasets/data flows** with owners.
2. IaC policies detecting new storage resources missing mandatory classification/owner metadata.
3. Migration reviews flagging potentially sensitive new columns for evaluation.
4. Cloud event/config monitoring detecting bucket, replication, IAM, KMS, and lifecycle changes.
5. Warehouse/ETL metadata keeping lineage and analytics copies updated.
6. Periodic reconciliation detecting **drift** between documentation and live systems.
7. Security assurance gates requiring appropriate evidence before marking protection requirements met.

Not every change should automatically block releases; deciding whether to **block, warn, or require approval** must reflect policy, impact, and verifiability. However, **a skipped check must never be treated as PASS**.

### 13.3. From Inventory to Finding Remediation

Findings may originate from:

- **Unknown data owner** for a bucket holding sensitive information.
- **Incomplete data flow**: CSV transferred to an unassessed vendor.
- **Incorrect classification**: Document labeled "internal" containing restricted data.
- **Missing retention**: Export files lacking lifecycle rules.
- **Unverified control**: No evidence of download permissions or properly scoped encryption.
- **Unscannable source**: Scanner lost permissions in a new region.
- **Data lineage gap**: Unknown recipients after ETL changes.

Each finding should capture **risk scenario, scope, impact, owner, deadline, remediation actions, retest criteria, and evidence status**. Remediation may involve updating metadata, deleting authorized-to-delete copies, fixing IAM/configs, adding controls, or altering data generation processes. **Simply assigning an owner to a record** does not establish that data protection risks are resolved.

### 13.4. Monitoring Cycle

```mermaid
flowchart TD
    A["System/data inventory<br/>and source-of-truth scope"] --> B["Discovery + classification<br/>+ flow/lineage mapping"]
    B --> C["Owner verification<br/>and mapping requirements"]
    C --> D["Security controls<br/>+ audit evidence"]
    D --> E["Assurance tests /<br/>data reconciliation"]
    E --> F{"Coverage/accuracy<br/>and controls passed?"}
    F -- "No" --> G["Finding, risk treatment,<br/>remediation, and retest"]
    G --> B
    F -- "Within scope" --> H["Scoped conclusion<br/>and version record"]
    H --> I["App/cloud, vendor,<br/>retention, or incident changes"]
    I --> A
```

## 14. Case Study: Report Claims DB Encrypted Yet CSVs and Logs Still Leak

A refund platform's core system is **Refund API + Primary DB**. The DBA team supplies encryption config screenshots and confirms daily backups. The security team reports "all beneficiary data is protected at rest."

An independent inventory review discovers:

1. A nightly **batch export job** generates CSV files containing beneficiaries and amounts. Files land in a bucket managed by the BI team with no owner in the data inventory.
2. **Pre-signed download links** remain valid longer than business needs; download permissions are insufficiently bound to the user/tenant when links are issued.
3. **Support logs** contain partial beneficiary information due to a debug flag left enabled since an incident investigation.
4. The **data warehouse** ingests the CSV files, creating derived reporting datasets; no retention mapping exists.
5. **DR snapshots** in another account have encryption, yet lack **key access/restore test** evidence.
6. Architecture diagrams depict only the API and DB; the owner was unaware a **manual export path** had been operated by a vendor for months.

### 14.1. Why Did the Initial Inventory Fail?

| Gap | Where Was the Inventory Wrong? | Risk / Control to Inspect |
|---|---|---|
| Ownerless CSV bucket | Physical locations, data lineage, governance | Access permissions, encryption, lifecycle, audit |
| Overly broad/long-lived download links | Sharing/access, download flow | Authorization, link expiry, monitoring |
| Sensitive data in logs | Copies, classification, telemetry | Redaction, retention, log ACLs |
| Warehouse receives derived dataset | Downstream lineage, purpose, retention | Minimization, sharing, and data owner review |
| DR key/restore untested | Backup lifecycle, availability | KMS access, restore drills, data reconciliation |
| Unrecorded vendor export | Third-party boundary, owner, vendor assurance | Data sharing, scope evidence, deletion, and accountability |

A critical distinction: **an encrypted database** is partial evidence for the **primary DB**; it does not prove every storage location or every derived-data access path meets requirements.

### 14.2. Remediation Plan Along the Assurance Chain

**Step 1 — Controlled inventory expansion:** Assign dataset IDs; link CSVs, warehouse, logs, backups, and vendor exports to logical data; define scope and confidence.

**Step 2 — Assess current exposure:** Inspect download permissions, accessed/shared data, link logs, vendor accounts, and file lifespans. If exposure indicators appear, trigger incident response per policy.

**Step 3 — Interim risk reduction:** Restrict permissions, halt unnecessary exports, shorten TTLs where appropriate; preserve evidence or data subject to retention holds.

**Step 4 — Fix controls:** Enforce object-level authorization when issuing/downloading links, encryption/key policies, redaction, retention/lifecycle, vendor access, and deletion workflows.

**Step 5 — Supplement evidence:** Capture configs per location and account, test unauthorized accounts, verify logs do not leak sensitive fields, verify lifecycle deletion, and test restores with the right key versions.

**Step 6 — Reconcile:** Cross-check flow maps against runtime, inspect all active export jobs and copies; document unknowns and vendor limits.

**Step 7 — Retest & report:** Security assurance confirms criteria pass on the live deployment, recording closed/open findings and residual risks for unverified areas.

### 14.3. Claim-Argument-Evidence

A cautious pre-remediation conclusion:

> **Claim:** Data in the production Primary Refund DB has encryption-at-rest configured within the inspected scope.
>
> **Argument:** Database and key management configurations indicate data stored through this layer is protected per applied standards in the assessment model.
>
> **Evidence:** DB configuration export, KMS policy snapshot, environment/version, and inspection date.
>
> **Limitations:** Insufficient evidence to assert **the entire beneficiary data lifecycle** is protected; CSV paths, warehouse, debug logs, vendor, and DR restore/keys require separate evaluation.
>
> **Follow-up:** Log data-inventory gaps and control findings, assign owners, perform risk review, execute remediation plan, and retest.

After remediation, the claim may expand to **verified** locations/flows. Simply changing an inventory status to `VERIFIED` is insufficient without testing security controls at storage locations and download paths.

## 15. Common Mistakes

| Mistake | Why Is It Insufficient? | How to Improve |
|---|---|---|
| Listing only production databases | Misses logs, exports, queues, backups, vendors, test/staging | Inventory across the lifecycle and data flows |
| Treating one bucket as one dataset | May hold multiple logical datasets with differing sensitivities | Separate logical vs. physical, link via IDs |
| Counting record numbers to declare completeness | Does not reflect the denominator or accuracy | Verify population and confidence/evidence |
| Concluding no data exists when a scanner finds nothing | May lack permissions, mis-scope, fail parsing, or lack service support | Record UNKNOWN/DEGRADED and track gaps |
| Relying solely on one system owner's declaration | May not know about exports/legacy/vendors | Cross-check independent sources and runtime |
| Storing raw secrets/PII inside the inventory | Inventory itself becomes a new sensitive data store | Use metadata/IDs, least privilege, and protected evidence |
| Classifying by table or file name | Names may misrepresent content; new fields alter sensitivity | Inspect schemas/fields and assess context |
| Assuming aggregated data is always anonymous | Inference/re-identification risks remain | Assess small groups, linkability, and downstream use |
| Marking "encrypted" across all copies | DB encryption does not protect CSVs/links/warehouses | Verify per location and access path |
| Assuming a retention rule means deletion happened | Jobs may fail; backups and vendors keep copies | Deletion workflows, reconciliation, and testing |
| Using backups as proof of availability | Keys may be missing or restores may corrupt data | Restore drills, RPO/RTO reconciliation |
| Forgetting SaaS shared responsibility | Recipient data lies outside internal inspection reach | Vendor scope, contracts/assurance, and evidence |
| Merging UNKNOWN into NOT_APPLICABLE | Hides unexamined risks | Clear statuses and assigned owners |
| Closing findings upon updating a spreadsheet | Security controls may remain unfixed | Fix in reality, retest, and save results |
| Not updating inventory after changes | New data flows, fields, and accounts fall outside the list | Trigger from releases/infra/vendors/incidents |
| Claiming "100% data protection" from a dashboard | Denominators and coverage may be flawed | Scope claims by asset, timestamp, and evidence |

## 16. Practical Exercises

### Exercise 1 — Building an Inventory from an Architecture

An e-commerce application has: Web/App -> API -> Customer DB; Order API -> Kafka -> Fraud Worker; Report Job exporting CSVs to object storage; logs shipped to SaaS observability; DB backed up to a disaster-recovery region.

**Requirements:** Create a table of at least **six logical/physical data assets** with classification, owner, environment, source, destination, retention rule reference, and required controls/evidence. Draw a data flow diagram containing at least two trust boundaries.

**Hint:** Do not forget Kafka/DLQs, report CSVs, logs/traces, backups, and potential copies into test environments.

### Exercise 2 — Distinguishing Known and Unknown States

Cloud discovery detects 80 buckets across two accounts. The data inventory has 65 registered buckets; 10 lack records, and 5 lack owners. A third account could not be scanned because the scanner lost permissions.

**Requirements:** Calculate registration coverage **over the 80 observed buckets**, explain why you cannot state "81.25% of the entire company is inventoried"; propose a status for the third account, findings to create, and retest criteria once permissions are restored.

**Hint:**

```text
Observed registration coverage = 65 / 80 = 81.25%
Unknown population: third account not yet successfully scanned.
```

### Exercise 3 — Checking Classification and Data Minimization

A BI team publishes a "total refunds by store" report, yet each row also includes customer IDs and beneficiary bank account numbers for convenient debugging.

**Requirements:** Identify the logical dataset and physical copies; explain why the name "summary" does not automatically make the data public; propose minimization, authorization, retention, catalog updates, and tests proving unnecessary sensitive fields are absent.

### Exercise 4 — Writing Acceptance Criteria for Data Inventory

Security governance wants to enforce the rule: "All sensitive data of the Refund Service must have an owner, classification, storage location, and encryption/access controls."

**Requirements:** Write **six ID'd requirements** and test methods. Include cases for **new storage**, **new sensitive field**, **vendor**, **backup**, **retention**, and **scanner permission loss**.

**Hint:** Each test must verify the exact scope and include actual results; never use one encrypted-DB screenshot to prove all requirements.

### Exercise 5 — Handling Data Deletion Across Multiple Copies

A customer profile reaches its deletion deadline under an approved policy. It exists in the primary DB, cache, search index, export CSVs, audit logs, and encrypted backups. A legal hold applies to part of the related records.

**Requirements:** Design a process identifying **what may be deleted, what must be retained, data owner/risk/privacy reviewers, and evidence**, addressing cases where restores cause deleted data to reappear. Never assume all copies can be deleted immediately.

### Exercise 6 — Evidence-Based Assurance Conclusions

The platform team supplies: DB encryption configs, an API-DB diagram, and a report showing 100% of DBs have owners. However, a scanner just found object storage holding beneficiary CSVs, lacks permissions to view bucket IAM, and has no list of data recipients.

**Requirements:** Write **Claim-Argument-Evidence-Limitations**, state findings and owners, and propose at least five additional checks before expanding conclusions to the full data lifecycle.

### Exercise 7 — Continuous Inventory in CI/CD

A release adds the `beneficiaryAccount` field to an event stream; a new job pushes data to an analytics SaaS. Code review only focuses on API responses without updating the inventory.

**Requirements:** Design a change gate or post-check capable of detecting **new fields, new destinations, classification drift, and vendor boundaries**; specify required evidence, approvers, and conditions for raising a finding when verification is impossible.

## 17. Data Inventory Checklist for Security Assurance

- **Scope:** Are systems/data domains, production, staging with real data, cloud accounts, regions, vendors, and assessment timestamps defined?
- **Datasets:** Are logical data, physical locations, copies, and derived data distinguished?
- **Purpose:** Are business purposes and verified owners recorded for each critical dataset?
- **Classification:** Are sensitive fields, metadata, privacy impact, and CIA evaluated contextually?
- **Data flows:** Is there a map of origin, processing, transmission, export, receiving partners, and trust boundary crossings?
- **Copies:** Have logs, queues/DLQs, caches, CSVs, analytics, backups, support artifacts, and test data been examined?
- **Access:** Who holds read/write/export/decrypt/delete permissions; are service accounts, vendors, and inherited IAM covered?
- **Controls:** Are requirement/control IDs mapped to exact locations and data flows?
- **Evidence:** Does evidence match environment/version, test cases, expected/actual results, and limitations?
- **Retention:** Are approved rules, deletion workflows, copies requiring retention, and post-restore verification defined?
- **Discovery:** Do inspection methods cover adequate sources and flag permission loss or schema errors?
- **Completeness:** Are denominators, unscanned accounts/regions, shadow data, and UNKNOWN entries reported?
- **Accuracy:** Are owners, schemas, classifications, physical locations, and data sharing independently reconciled?
- **Third parties:** Are recipients, purposes, responsibilities, and vendor-scoped evidence documented?
- **Governance:** Are roles/authority clear across data owners, system owners, stewards, control owners, risk owners, and reviewers?
- **Findings:** Do protection or inventory gaps have action owners, risk decisions, and retests?
- **Continuous assurance:** Do changes in schemas, pipelines, data flows, vendors, retention, or cloud resources trigger updates and re-verification?

**Key Takeaway:** A data inventory is neither just a list of databases nor self-sufficient proof of data security. It is an **owner-assigned, verifiable map of data, copies, flows, purposes, sensitivities, and lifecycles**. In **security assurance**, an inventory proves its value when it enables the organization to demonstrate that **security controls are selected and tested on the right assets, right scope, and right versions**, while exposing unknowns, residual risks, and ongoing remediation work.
