# Data minimization policy: enforceable and verifiable data minimization policy

A **data minimization policy** is a set of **approved governance rules** ensuring the organization **collects, creates, uses, stores, accesses, and shares only data that is adequate, relevant, and necessary for each defined purpose**; retains data only for a justified period and scope; and **controls copies, derived data, logs, backups, test environments, and third parties**. The policy is not just a slogan saying "collect as little as possible"; it must define **who decides, how necessity is assessed, enforcement points, exceptions, evidence, and drift handling**.

This lesson belongs to the **Governance** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` service, aligned with the scope: **designing data classification and minimization policies from inventory and sensitivity labeling to processing purpose and sharing scope; applying masking, collection restriction, retention, data deletion, and protecting logs, copies, and test data across the entire lifecycle**. Here, the data minimization policy serves as the **authoritative policy source** so architecture, development, operations, procurement, and monitoring follow consistent decisions.

> **Core principle:** Necessity must be demonstrated **before collecting data or generating a copy**, based on **purpose, data type, granularity, recipient rights, and duration**. Excessively collected data does not become valid simply through subsequent encryption or masking. Conversely, the policy does not demand blindly deleting every record when valid retention obligations or recoverability requirements exist; exceptions all have **justification, limits, an owner, and a review time**.

**Learning objectives:** Learners can author a data minimization policy distinct from procedures/standards; establish governance/RACI and approval authority; build a **purpose–data element–recipient–retention matrix**; evaluate necessity and lower-data alternatives; define lifecycle controls (collection, processing, access, export, telemetry, backups, test/AI, deletion); construct policy-as-code, data contracts, and enforcement across APIs/DB/events; manage exceptions, version/change control, attestations, monitoring, violations, and audits; and implement a case study, negative tests, and a checklist.

**Limitations:** This lesson uses hypothetical e-commerce examples, schemas/YAML/JSON/SQL/Java, and general governance concepts. It **does not prescribe retention periods, legal bases, notice levels, or data subject rights applicable across every jurisdiction**. During implementation, verify against applicable laws, contracts/DPAs, internal policies, authorities, and real systems. Code snippets are educational samples and do not constitute production controls on their own. Deep academic Content QA belongs to **STEP 6**, outside the scope of this authoring step.

## 1. Data minimization: "necessary for the purpose" differs from "as few bytes as possible"

Minimization is not simply reducing storage size. A small dataset can still contain **one highly sensitive unnecessary field**; a larger dataset may be necessary to maintain transactions and records under valid obligations.

A policy must answer five questions:

1. **Which purpose?** Each purpose must be specific and owned—never use `general analytics` to request every field.
2. **Which data?** Which fields, records, files, or derived features and what granularity are genuinely needed?
3. **Who needs it?** Which actor, service, processor, tenant, recipient, environment, and corresponding permissions?
4. **For how long?** Start/end triggers, retention rules, legal/incident holds, and post-expiry handling.
5. **How many copies?** Databases, caches, indexes, events, exports, logs, backups, vendors, and tests; is there a lower-copy alternative?

For example, a monthly revenue reporting system only needs `order_ref` (or an appropriate pseudonymous ID), `amount_minor`, `currency`, and `reporting_period`. It **does not need** `delivery_phone`, `delivery_address`, raw support notes, or the full customer entity, even if they sit in the same `orders` table.

Minimization encompasses **adequacy, relevance, and necessity** in context, not deletion at any cost. If real addresses are needed for delivery, collect them at fulfillment, grant shipping task-scoped access, and stop use after the purpose ends, rather than breaking delivery functionality.

## 2. Distinguishing policy, standard, procedure, control, and evidence

| Layer | Question | Example |
| --- | --- | --- |
| **Principle** | Why is minimization needed? | Process only data adequate and necessary for defined purposes. |
| **Policy** | What **MUST / MUST NOT** the organization do, and who has authority? | Do not export raw contacts to BI without purpose, approval, and field contract. |
| **Standard** | What is the minimum technical standard? | Every external export has an approved schema/field allowlist and recipient binding. |
| **Procedure/runbook** | Who executes each step upon request/change/violation? | Data owner approves, engineering implements, security verifies, steward updates registry. |
| **Technical control** | Where is the rule enforced? | API DTO projection, ABAC, RLS+column grants, event schema gate, DLP, retention job. |
| **Control test** | How do we verify the control actually works? | Synthetic request attempting raw contact from Finance is denied at response bytes. |
| **Evidence/record** | What is stored for audit and remediation? | Policy version, approval ref, asset/field refs, test result, target copy disposition. |
| **Exception** | What approved case deviates from the standard? | JIT read of a single case bounded by time, actor, and purpose. |

**Policy must carry governing force**, such as specifying **MUST**, **MUST NOT**, **SHOULD**, decision authority, and fail-safe states. A YAML configuration in a repository **does not prove** a PEP is deployed; **effective behavior** must be tested, including bypass paths, debug modes, and data exports.

## 3. Scope of application: data, operations, processors, and environments

A minimization policy should define scope across multiple dimensions:

| Dimension | What to include |
| --- | --- |
| **Data type** | Personal/contact, financial records, credentials, business confidential, audit evidence, free text, AI-derived assets. |
| **Granularity** | Field, row, document, attachment, topic, object, partition, tenant, dataset, and derived copies. |
| **Lifecycle** | Collection → processing → access → sharing → storage/copy → retention → deletion/restore. |
| **Actors** | Employee, contractor, support, developers, services, integrations, CI, vendor, subprocessor, recipient. |
| **Environment** | Production, DR, staging, test, local, analytics, AI, monitoring, SaaS, cloud region. |
| **Channel** | API, UI, event broker, exports, email/chat, storage links, logs, backups, report/CI artifacts. |
| **Time** | Purpose start/end, case assignment, contractual event, retention trigger, hold, exception expiry. |
| **Authority** | Business/data owner, security/privacy/legal, retention owner, technical enforcement owner, auditor. |

**Unobservable areas also fall within governance scope** if data could have gone there. Not knowing which vendor backups hold data must be recorded as **UNKNOWN/unobserved with an owner**, rather than excluded from policy so a dashboard reads 100%.

### Policy applies to system-generated data too

Not only fields users fill into forms. **Object names, trace IDs, user agents, IP addresses, link tokens, embeddings, analytics features, OCR text, preview thumbnails, SQL logs, snapshots, and test fixtures** can all carry data or enable re-identification. An `orders.csv` copy on an employee's laptop does not change classification just because it left the database.

## 4. Governance charter: objectives, authority, principles, and review triggers

An operational policy needs an **approved preamble**:

- **Policy ID/name/version/effective date**, official repository, and governance owner.
- **Regulatory objectives:** limiting collection, processing, sharing, access, retention, and copies.
- **Authoritative sources:** data catalog/classification, purpose register, retention/hold registry, IAM/recipient inventory, contracts/DPAs.
- **Covered persons/entities:** employees, workloads, vendors, affiliates, subprocessors, environments.
- **Definitions of sensitive data and granularities** with labeling/unknown mechanisms.
- **Mandatory statement:** default-deny raw sharing without purpose/recipient/field contract.
- **Exception pathway:** independent reviewer, scope, expiry, compensating controls.
- **Holds/legal obligations:** review authority, preservation separated from processing rights.
- **Testing/monitoring:** technical controls, negative tests, audit evidence, drift, KPIs, and violation workflows.
- **Review cadence:** triggers on schema/feature/vendor/legal changes and periodic owned reviews, not just a signature date.

**Do not write a policy just to check a compliance box.** Every clause must have an **enforcement owner** and objective evidence for pass/fail cases.

## 5. RACI and separation of duties for minimization policy

| Role | Responsibilities | Should not self-grant |
| --- | --- | --- |
| **Policy sponsor/governance board** | Approve org-level policy, accept risk within authority. | Raw read/write across all systems. |
| **Business/product owner** | State use case, business necessity, expected outcome, and purpose. | Alter classification or retention for convenience. |
| **Data owner/steward** | Field categories, data inventory, purpose-to-field decisions, lineage, and quality. | Skip security review for sensitive exports. |
| **Privacy/legal** | Assess lawful basis, rights, contractual retention/hold/transfer as applicable. | Replace technical enforcement without verifying PEP. |
| **Security/IAM** | Threat model, effective access/recipient/key scopes, policy enforcement guidance. | Retain all raw logs or keys indefinitely by default. |
| **Engineering/platform** | Build DTO/schema gates, storage, deletion, monitoring, and tests. | Self-approve exceptions for code they wrote. |
| **Vendor/procurement owner** | Contracts/DPAs/subprocessors, return/deletion/retention obligations. | Trust a vendor certificate as global erasure without scope. |
| **Retention/records owner** | Due triggers, record-type retention, holds, backups, and restore restrictions. | Delete holds/evidence to cut costs. |
| **Independent assurance/auditor** | Review evidence, sample tests, coverage, and residual gaps. | Access raw records when metadata suffices. |

### Practical responsibility matrix

- **Proposing a new field:** Product explains purpose → steward classifies/evaluates necessity → privacy/security reviews when needed → engineering implements → assurance verifies.
- **Creating a new export:** Recipient and field contract approved first → platform grants narrow access → monitoring/CI tests actual bytes.
- **Extending retention:** Records/legal authority checks basis → steward reviews copy inventory → owner approves → lifecycle team applies and verifies.
- **Temporary raw view needed:** Requester states case/purpose → independent reviewer approves JIT scope → IAM grants bounded access → post-use audit.
- **Violation detected:** Security/owner contains → data owner assesses affected categories → retention/third-party teams handle copies → reviewer verifies outcome.

**Decision authority does not equal data read authority.** Someone authorized to approve business justification is not automatically authorized to download the entire database.

## 6. Data inventory and lineage as the policy prerequisite

Without a **data map**, you cannot know what a policy governs or which copies are missed.

Each data element/copy should carry metadata fields:

- `asset_ref`, `field_path`, `data_category_ref`, `classification_ref`, and version.
- `source_system_ref`, `source_kind` (provided, generated, derived, production-derived, unknown).
- `purpose_ref`, `business_owner_ref`, and `processing_activity_ref`.
- `subject_category_ref` where appropriate, without storing raw subject values.
- `controller/processor/subprocessor` roles per specific dataflow.
- `recipient_scope_ref` and approved region/tenant/env.
- `retention_policy_ref`, trigger/time basis, `hold_ref`, disposition/version.
- `copy_kind`: primary, replica, cache, search, warehouse, event, log, export, backup, CI, offline.
- `data_contract_ref`, schema version, enforcing PEP/technical owner.
- `last_verified_at`, evidence ref, and unknown coverage.

### Relationships are not one-directional

```mermaid
flowchart TD
    C["Approved business purpose"] --> M["Purpose-to-field decision matrix"]
    CL["Trusted data category/classification"] --> M
    R["Retention and hold rules"] --> M
    M --> API["Collection and API projection"]
    API --> DB[("Primary DB / source of truth")]
    DB --> EVT[("Events / CDC / consumer")]
    DB --> IDX[("Search and cache")]
    DB --> BAK[("Backup / DR")]
    DB --> EX[("Exports / partner / SaaS")]
    EVT --> WH[("Warehouse / analytics")]
    EX --> EXT[("External recipient copies")]
    M --> PEP["Field, purpose, tenant and recipient controls"]
    PEP --> API
    PEP --> EVT
    PEP --> EX
    PEP --> WH
    PEP --> DB
    BAK --> REST["Restore gate: current restrictions before serving"]
    REST --> DB
```

**Every arrow creating a new copy or serving point requires purpose, rights, and retention.** Copies may be consolidated, provided availability or retention obligations are not broken to save space. Where backups/replicas do not support field deletion, policy must specify **restore restrictions, expiry evidence, and residual owners** instead of pretending immediate erasure.

## 7. Purpose-to-data element matrix: the core decision unit

A policy is easiest to apply when binding a **specific purpose** to its permitted field set.

| Purpose | Minimal data | Usually unnecessary data | Recipients/conditions |
| --- | --- | --- | --- |
| **Delivery** | `order_ref`, address/contact needed by carrier, shipping status. | Marketing preferences, unrelated support free-text. | Assigned shipping/carrier on active task. |
| **Revenue reporting** | `reporting_period`, `amount_minor`, `currency`, sometimes scoped order ref. | Raw phone/address, full customer profile, passwords/tokens. | Approved Finance/BI; aggregates when sufficient. |
| **Order support** | `case_ref`, order status, masked contact hint, filtered notes. | Full shipment contacts across all tenants. | Assigned support persona, bounded by case. |
| **Refund processing** | Order/payment transaction refs, amount, refund status. | Delivery address if not needed for refund investigation. | Refund service/authorized reviewer. |
| **Fraud detection** | Proven-necessary risk signals, time-bound, specific use case. | All free-text/log bodies without necessity review. | Authorized risk service, purpose-specific data contract. |
| **Security investigation** | Event/actor/asset refs, timestamps, approved evidence subset. | Full raw request bodies if metadata suffices. | SOC/JIT evidence access, case-scoped hold. |
| **Disaster recovery** | Data copies needed for approved restore points. | Extra unpurposed test clones. | Restricted DR operator, current-policy restore gate. |
| **Regression testing** | Synthetic fixtures preserving required logic/edge cases. | Production customers, live secrets, full support attachments. | Isolated CI/test environment. |

### Why row-level and purpose-level scope are needed

Even an allowed field does not mean processing **every record**. Carrier A may need raw contact only for **assigned orders**, Finance may need revenue for a specific period, and Support needs assigned tickets. **Field allowlist + record/tenant filter + recipient/purpose scope** together form a meaningful decision.

### Field necessity evaluation template

Each `purpose_ref + field_path` may record:

| Attribute | Example value |
| --- | --- |
| Approved purpose | `MONTHLY_SALES_REPORTING`. |
| Field | `orders.amount_minor`. |
| Business question | Total revenue by period and currency. |
| Necessity rationale | Directly summed; cannot be replaced by count. |
| Lower-data alternative | Pre-aggregated amount by period if row-level is unneeded. |
| Granularity/time window | Monthly report, approved tenant and region. |
| Category | Financial Record/Confidential. |
| Recipient | `finance_reporting_processor`. |
| Controls | Role filter, schema contract, log redaction, export TTL. |
| Retention | `finance_report_retention_policy_ref` per owner. |
| Approval/version | `data_necessity_decision_v4`. |
| Test/evidence | Approved output schema + synthetic absence test. |

**Use policy/version references** instead of hardcoding an assumed retention period or stating every email is kept "7 years" without basis.

## 8. Necessity test: proving data is genuinely needed rather than "nice to have"

A necessity assessment before approving a field or copy may include:

1. **Identifiable business/operational objective**, not overly broad.
2. **Measurable expected outcome** bound to actor/purpose.
3. **Causal relevance** between field and outcome, not merely "might be useful."
4. **Lower-data alternatives:** aggregate, derived flag, truncated/masked value, on-demand read, ephemeral processing.
5. **Minimal granularity:** exact phone/address or just country/city/bucket?
6. **Record/tenant/time scope:** all customers or only the current active cohort?
7. **Collection frequency and timing:** always upfront or only when executing that step?
8. **Recipients:** internal system or processor/subprocessor; can it be computed near the source?
9. **Copies and lifetime:** are raw payloads needed in logs, events, warehouse, or backups?
10. **Risks and impacts:** re-identification, unintended reuse, vendor access, regulatory/contract concerns.
11. **Data subject transparency and lawful basis** under applicable authority; do not use necessity to replace other required grounds.
12. **Documented output:** decision ACCEPT/REWORK/REJECT with owner, schema version, and evidence.

### Common alternatives

- Replace `date_of_birth` with `is_above_required_age` if only age eligibility verification is needed with reliable proof.
- Replace exact GPS coordinates with **coarse region** if only delivery zoning is needed.
- Replace raw transaction lists with aggregates when the use case only needs totals.
- Replace sending full `OrderEntity` to Kafka with an explicit-field event contract.
- Replace storing full request bodies for debugging with traces, opaque error codes, and bounded restricted incident evidence.
- Replace copying prod DB to CI with synthetic fixtures and tests.
- Replace multiple systems storing raw phone locally with **purpose-scoped retrieval** from the source system.

**Do not assume a lower-data alternative is always business-equivalent.** If it fails to satisfy a valid purpose, document the rationale, test it, and obtain approval for the minimum sufficient dataset rather than blindly deleting the field.

## 9. Classification and minimization support each other but are not identical

**Classification** answers "what is this data, how sensitive is it, and what protection does it require?"; **minimization** answers "do we need to create/collect/keep/share this data at this exact time and purpose?"

| Confusion | Correct decision |
| --- | --- |
| `RESTRICTED` means processing is forbidden in all cases. | May be needed for a valid purpose under strict authorization and limits. |
| `PUBLIC` data can be kept forever. | Still assess purpose, retention, copy count, and rights. |
| Encrypting a field exempts it from minimization. | Ciphertext is still data/a copy needing purpose and key lifecycle. |
| Hashing email makes it anonymous. | Mappings, joins/dictionaries, and re-identification still need assessment. |
| Tokenization deletes raw data. | Token vault and source mapping still need lifecycle/permissions. |
| Data in CI is automatically lower sensitivity. | Source/provenance governs; prod-derived test copies still carry risk. |
| Masked in UI means API/logs/exports are safe. | Inspect actual outputs at each PEP/recipient, not just presentation. |
| Table-level data category is enough. | Field/record/document/JSON-path granularity may be needed. |

**Unknown classification must trigger review or restrictive handling**, never default Public. For mixed-content files, protect the bundle at the appropriate level so sensitive parts are not exposed; split files/data contracts to reduce the restricted scope.

## 10. Minimization by design across the entire lifecycle

```mermaid
flowchart LR
    DES["Purpose and necessity review"] --> COL["Collect only approved fields"]
    COL --> USE["Process with tenant/role/purpose boundaries"]
    USE --> SHARE["Share only approved projection/recipients"]
    USE --> STORE["Store with retention and copy catalog"]
    STORE --> EXP["Expire, delete, restrict or hold"]
    STORE --> BACK[("Backup/DR")]
    BACK --> REST["Restore: current policy and deletion ledger"]
    REST --> USE
    COL --> OBS["Minimal logs/telemetry"]
    USE --> OBS
    SHARE --> OBS
    OBS --> AUD[("Governed metadata evidence")]
    GOV[("Versioned policy + classification + contracts")] --> DES
    GOV --> COL
    GOV --> USE
    GOV --> SHARE
    GOV --> EXP
```

A design review must ask at **every copy-generating arrow**:

- Can we **avoid generating** this copy?
- Can we reduce **fields/records/granularity/time**?
- Does this copy have an independent **recipient/owner/retention**?
- What automation could **recreate raw data** after the source is deleted?
- Have **late events, retries, snapshots, restores**, and vendor/offline copies been checked?

## 11. Collection minimization: UI, backend API, and ingestion

Policy should prohibit **collecting data "just in case"**, especially sensitive or free-text fields:

- **Just-in-time collection:** collect delivery address only at the fulfillment step; do not ask every visitor when browsing products.
- **Optional-by-default:** auxiliary fields unnecessary for the transaction remain optional; do not use pre-ticked choices to coerce data without basis.
- **Validation & allowlist:** APIs accept only schema-contract-permitted fields/paths; do not mass-assign arbitrary client fields.
- **Hidden fields:** mobile/web clients may auto-send metadata like device IDs, geolocation, advertising IDs; inventory and assess purpose.
- **Free-text/attachments:** minimize unrestricted note boxes; guide users not to enter secrets or third-party PII; check attachments/OCR.
- **Telemetry/analytics SDK:** do not enable full session replay, keystrokes, or screen captures by default if unnecessary for the purpose.
- **Batch import:** reject extra columns, wrong tenant/region, or stale classifications rather than ingesting everything and deleting later.
- **Error handling:** rejected payloads must not be dumped raw into debug logs.
- **Data accuracy:** necessary data must remain accurate; minimization must not break business correctness.
- **Consent/lawful basis:** evaluate separately as required by jurisdiction; minimization does not replace lawfulness of processing.

### API design example

Instead of accepting a `customer_profile` DTO with dozens of fields, a delivery endpoint can accept a narrow `delivery_details` contract with classified fields, bounded by tenant, task, and time. Specifically **deny unknown fields** for high-risk inputs; error logs should state only field path and reason, never echoing raw payloads.

## 12. Processing and access minimization: already-collected data must still be bounded

"Internal database" cannot be treated as a single purpose. Access permissions must bind:

- **Least privilege**: actors and services receive only required actions/fields.
- **Purpose-based or ABAC conditions**: assigned case/task, valid order state, region/tenant.
- **Field projection/masking**: Support receives masked contact; Shipping task receives raw when approved.
- **Temporal access**: JIT and break-glass with expiry/approval and post-use review.
- **No unapproved secondary use**: marketing/AI training cannot automatically pull data collected for fulfillment.
- **Data-product contracts**: consumers declare required fields; producers publish approved projections.
- **Trusted service identities**: backend batch accounts cannot self-claim `purpose=security` unless approved in the registry.
- **Query shape and scope**: `SELECT *`, full table scans, and analytics row-level exports must be reviewed, not left to raw SQL read permissions.
- **Derived data**: inferences/aggregates/embeddings can still be linkable and require review before reuse.
- **Access evidence**: metadata-only events, testing effective row/field permissions without logging raw results.

**RLS limits rows but does not automatically mask columns.** A finance user authorized to read rows in their tenant can still read phone/address if table-wide SELECT or views are misdesigned; combine RLS, column grants, vetted views/projections, application authorization, and negative tests.

## 13. Sharing/export minimization: each recipient is a separate decision

A valid internal purpose does not authorize exporting all raw data to a partner or vendor. Sharing rules must evaluate **recipient, contract, approved purpose, minimum fields/rows, data residency, transport, expiry, re-sharing, and evidence**.

| Channel | Risk | Minimization policy |
| --- | --- | --- |
| **CSV/Excel/PDF report** | Full entity, hidden sheets, metadata, raw phone, offline copies. | Field/record projection, output scan, restricted delivery, retention. |
| **API to partner** | Consumer receives unneeded fields, overbroad token. | Recipient-bound contract, narrow OAuth scopes, schema enforcement. |
| **Webhook/CDC** | Entire object serialized, retries/DLQ retain raw data. | Minimal event envelope, topic/recipient allowlist, queue retention. |
| **Object signed link** | Forwardable link; expiry ≠ deleting offline copies. | Object classification, audience/TTL/grants, recipient tracking. |
| **Email/chat/ticket** | Extra recipients and hard-to-recall attachments. | Opaque refs/secure portal, do not paste raw records. |
| **Analytics SaaS** | Raw customer data in vendor dataset/AI. | Aggregate/synthetic, approved processor and contract scope. |
| **Support escalation** | Screenshot/HAR/SQL dump with secrets/PII. | Redacted diagnostics, time-bound restricted evidence. |
| **Subprocessor** | Derived copies, logs, backups at secondary processor. | Flow-down obligations, copy map, retention/disposition evidence. |

### Return/export and delete are two separate decisions

When offboarding a vendor, you may need a **minimal return** of records needed for continuity and then **delete/restrict the source** per contract, retention/holds, and verifiability. Do not pick `export all` for migration convenience, and do not assume "canceling subscription" or "revoking API key" deletes ingested data.

### A denied request differs from an issued copy

Monitoring must distinguish `SHARE_REQUESTED`, `SHARE_AUTHORIZED`, `COPY_CREATED`, `DELIVERED/DOWNLOADED`, `REVOKED`, and `COPY_DISPOSITION_VERIFIED_IN_SCOPE`. A PEP blocking a request is not proof of a leak, yet an overly broad grant existing is a **state violation** even without downloads. After link revocation, recipients may still keep offline files.

## 14. Storage minimization: reduce copies while preserving recoverability

For every copy, policy should require **purpose**, classification, owner, storage location, retention/hold, access/key scope, and end-of-purpose handling:

- Primary DB: store only fields genuinely needed for transactions/record keeping; do not store raw debug payloads as business columns.
- Read replica: high-availability/read purpose, IAM/region/tenant restrictions, and deletion propagation.
- Search index/vector store: index only searchable paths; delete/rebuild when source restrictions take effect.
- Cache: limit fields, exclude PII from keys, apply TTL/eviction, prevent stale refills.
- Analytics warehouse: reviewed projections, pseudonymization/aggregation; avoid long-lived raw landings.
- Object exports: versions/grants/recipients, temp bucket lifecycle, offline copy tracking.
- Event topics/DLQ: minimal payload schemas, retention, retry/replay restrictions.
- SaaS/subprocessors: contracts, purposes, locations, derived/log/backup copies, access controls.
- Development/test: synthetic-first, no production-derived full copies by default.
- Logs/telemetry: metadata only, no full requests/responses or high-cardinality PII labels.
- Backups/DR: approved recovery purpose, restricted key/restore paths, deletion ledger reconciliation.

### Reducing copies does not mean breaking DR

Instead of deleting a backup chain needed for recovery, policy can require **justified retention, isolation, and applying current restrictions upon restore**. Balance **confidentiality, integrity, and availability** for specific purposes; abusing minimization to destroy valid evidence or recovery copies is wrong.

## 15. Retention minimization: duration by record/purpose, not preference

A dedicated retention policy defines when/how retention ends; the minimization policy requires **not retaining beyond need and basis**. Each record group needs:

1. **Record types/field categories** and classification.
2. **Purpose and applicable basis/authority**.
3. **Retention trigger**: delivery completed, ticket closed, invoice finalized, incident closed, contract terminated, approved restriction.
4. **Rule version** and effective/approval date.
5. **Time limits/reviews**, if any, solely from appropriate policy/authority.
6. **Legal/security holds** with scope, owner, approval, review/expiry, independent of general retention.
7. **Locations/copies** and backup/replica/vendor semantics.
8. **Disposition**: delete, restrict, anonymize after assessment, or retain with basis.
9. **Audit/evidence** fit for purpose, without copying raw data into tickets.
10. **Restore/replay protection** so old copies do not re-serve restricted fields.

### Retention and preservation can differ within the same record

An order containing `invoice_ref` must be kept under valid record policy, while `delivery_phone` may expire once delivery ends. Do not delete the invoice just because the phone expired; nor retain the raw phone indefinitely just because the invoice remains. Where storage backends cannot separate fields, establish policy on **segregation/restriction**, proof of lawful retention, and a roadmap to decouple copies/fields.

### Legal hold is not unlimited access

A hold may prevent deleting necessary evidence, but **does not authorize processing for marketing/analytics** or letting all staff read raw data. Separate **preserve vs serve**, restrict permissions, record review/expiry, and apply holds only under specific authority.

## 16. Deletion, restriction, and anti-resurrection

A minimization policy is incomplete if deletion occurs only in the primary table. Track:

- **Source-of-truth deletion decision**: record/field/tenant, scope, version, authority.
- **Tombstone/restriction ledger**: prevents stale upserts or replaying deleted data.
- **Targets**: DB/replicas/caches/search/warehouse/object exports/logs/CI/SaaS/vendors.
- **Delivery acknowledgments**: did the target receive the request, apply it, or verify it?
- **Backups**: immutable historical snapshots, retention/holds, restore gate before serving.
- **Late events/DLQ/backfill**: reject old versions when newer restrictions exist.
- **External recipients**: disposition per contractual process, without promising offline erasure.
- **Monitoring**: due actions, lag, unknown copies, effective absence/denial tests.
- **Evidence limits**: API `202 Accepted` / `404 Not Found` does not prove all backups were purged.

### Restore policy model

```mermaid
flowchart TD
    B[("Historical backup snapshot D0")] --> ISO["Restore to isolated non-serving target"]
    LED[("Current deletion/restriction ledger D1")] --> RECON["Versioned field/record reconciliation"]
    POLICY["Current purpose, IAM and tenant policy"] --> RECON
    ISO --> RECON
    RECON --> QUAR{"All required restrictions applied?"}
    QUAR -- "No/unknown" --> STOP["Quarantine; prohibit serving"]
    QUAR -- "Yes" --> TEST["Synthetic persona and deleted-field tests"]
    TEST --> PASS{"Checks passed?"}
    PASS -- "Yes" --> SERVE["Permit scoped recovery"]
    PASS -- "No" --> STOP
```

**Illustrative scenario:** Backup D0 holds `delivery_phone` at version 10. Decision D1 deletes phone at version 11. D0 is restored at D2, and Kafka replays event v10. Policy must ensure **version 11 overrides version 10**, never serving the phone via API/cache/index; the invoice stays if justified. If the trusted ledger is unavailable, follow an approved restricted no-serving/fallback mode rather than treating old backups as current state.

## 17. Logging and telemetry minimization: monitoring also processes data

A system can minimize PII in its business DB yet leak raw contacts/tokens into logs/traces/SIEM:

| Source | Bad example | How to minimize |
| --- | --- | --- |
| API error logger | `logger.error("body {}", request)`. | Error code, route/ref, no raw body; bounded restricted debugging. |
| SQL/JPA | Full bind values/ORM entity serialization. | Query metrics, schema codes, masked values under strict policy. |
| Trace/APM | `customer_email` as a span attribute. | Opaque scoped IDs and low-cardinality attributes. |
| DLP finding | Attaching full matching line with phone/token. | Category/count/evidence ref, bounded restricted inspection. |
| CI/JUnit | Assertion failure dumps entire customer object. | Minimal diagnostic context, synthetic canaries. |
| Browser HAR/screenshot | Authorization header, cookie, personal contact. | Disabled/redacted by default; restricted evidence workflow. |
| Metrics | Subject ID/email as label. | Rule/category/outcome aggregates, no raw high-cardinality IDs. |
| Support ticket | Production dump pasted in comments. | Metadata-only report and secure evidence reference. |

**Log retention is also retention.** Security logging has its own valid purpose, which does not justify storing entire request bodies. When a scanner must inspect raw data, scanner identity, evidence access, and secondary copies need processor-like governance.

### Suggested minimal telemetry

```json
{
  "event_kind": "DATA_MINIMIZATION_POLICY_EVALUATED",
  "event_ref": "event_demo_002",
  "asset_ref": "orders_contact_projection",
  "schema_version_ref": "orders_v23",
  "policy_ref": "minimization_policy_v6",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "action": "EXPORT",
  "actor_ref": "finance_service_demo",
  "recipient_ref": "finance_warehouse_demo",
  "decision": "DENY_EXTRA_FIELDS",
  "reason_code": "UNAPPROVED_DELIVERY_PHONE",
  "observed_outcome": "BLOCKED_NO_RAW_DELIVERY",
  "evidence_ref": "secure_evidence_demo_017",
  "raw_personal_values_logged": false
}
```

The sample event contains only **opaque refs**, no customer records. Still, refs can be linkable and require ACLs and retention for the telemetry store.

## 18. Development/testing minimization: synthetic first, real-data exceptions second

Test environments have weaker controls than production yet still create data and copies. Policy should specify:

- **Synthetic fixtures** built around business constraints/FKs/edge cases, independent of production.
- **Production-derived data** only when synthetic is proven insufficient, with approved purpose/owner, transforms, isolation, and retention.
- **No production credentials** or prod DB read grants for shared CI/untrusted PRs.
- **Test backup/DR drills** in isolated workspaces; never place production snapshots in Git/artifact stores.
- **Test reports** free of raw PII and secrets; no wildcard uploads of screenshots/HARs.
- **Remote caches, volumes, images/OCI layers, and service replicas** are copies with distinct lifecycles.
- **Trusted validators** separated from PR code that could modify scan scripts.
- **Cleanup** by exact copy/version, hold/dependency checks, idempotency, provider readback, and residual states.
- **Restore tests** apply current deletion/field policy before serving; never resurrect deleted data.
- **Test evidence** stores only approved metadata; parser gaps/unsupported formats report UNKNOWN.

**A `synthetic=true` label is not proof.** A dataset copied from production with hashed emails can still be linked via order refs, timestamps, or location/quasi-identifiers. Provenance must be proven and re-identification risk tested.

## 19. AI, machine learning, and derived data in minimization policy

AI workflows create many new copy paths: prompts, attachments, OCR/extracted text, embeddings, vector indexes, tool traces, model outputs, feedback/evaluation data, fine-tuning datasets, and vendor caches.

### Rules to evaluate

1. **Specific AI purpose**: support summary, semantic search, fraud feature, internal assistant; no blanket `AI improvement`.
2. **Approved data sources/fields**: only permitted ticket notes, never pass full profiles/logs.
3. **Pre-prompt/tool-call redaction** when raw data is unneeded.
4. **Input/output minimization**: outputs can contain reconstructed phones, inferred attributes, or confidential notes.
5. **Vendor/subprocessor authority**: contract, data use, training/evaluation, retention, region, subprocessors.
6. **Embeddings/linkability**: vectors are not automatically anonymous; they can link or leak via nearest-neighbor search.
7. **Search/RAG indexes**: document filtering, tenant/purpose ACLs, deletion propagation.
8. **Training/fine-tuning**: data subset/retention choices and model artifact obligations; "no training" differs from "no logs."
9. **Tool traces**: auth tokens/customer payloads can leak into debug/observability.
10. **Synthetic eval data** and test prompts instead of raw production transcripts whenever possible.
11. **Derived data disposition**: deleting sources does not automatically delete embeddings, summaries, or outputs copied to CRM/warehouses.
12. **Monitoring and audit**: outcomes/coverage/evidence, without logging full prompts or model outputs by default.

### AI minimization covers both inputs and outputs

For instance, if a model only classifies tickets as `BILLING` or `DELIVERY`, supply **intent metadata** instead of full name, address, and payment card details. If a support task must read sensitive documents, use authorized retrieval scopes, output filtering, and time-bound evidence.

## 20. Third-party/vendor governance: policy follows data outside the organization

Vendor onboarding/offboarding must evaluate:

- **Processing role** (controller/processor/subprocessor per actual flow and contract).
- **Purpose/scope** of shared data and any independent uses.
- **Field and record minimization** before transfer; avoid full tenant dumps by default.
- **Data locality/recipients**: provider regions, support access, subprocessors, backups.
- **DPAs/contracts** covering use limitations, confidentiality, retention, return/deletion, and evidence.
- **OAuth/API/SSO/SCIM/ETL/webhook** permissions and scheduled syncs, including retries/DLQs.
- **Vendor logs, support, AI/OCR/CDN** derived/secondary copies.
- **Exit controls**: return needed data, revoke effective grants, delete/restrict exact scope, confirm residuals.
- **Third-party evidence grade**: direct API readback, contractual attestation, unobservable copies.
- **Offline recipient copies**: revoking links does not recall already downloaded files.

**A vendor certificate stating "all deleted" without scope does not replace inventory and per-copy disposition.** If backup/vendor support copies cannot be directly observed, policy requires **owner, risk, contractual follow-up, and coverage definition**.

## 21. Example policy text with testable obligations

The sample below illustrates **clauses** adaptable to your authority and classification taxonomy. It is not an auto-approved policy.

> **DM-01 — Purpose:** Every collection/processing/retention/sharing of non-Public data within scope must have an approved `purpose_ref` and an identified data owner.
>
> **DM-02 — Necessity:** Fields/records/categories may enter a flow only after a necessity review and assessment of lower-data alternatives; decisions are versioned and re-reviewed when purpose/schema changes.
>
> **DM-03 — Default collection:** APIs and event contracts for sensitive data enforce **explicit field allowlists**, without mass assignment or full entity serialization.
>
> **DM-04 — Role and recipient minimization:** Read/export/share rights are granted by actor, action, asset/tenant, purpose, recipient, and time; masked views are default when raw is unneeded.
>
> **DM-05 — Data copies:** Each copy is inventoried/lineaged with classification/purpose/owner/location/retention/hold/disposition. Backup/export/test copies must not be created outside approved scope.
>
> **DM-06 — Retention and deletion:** Data is reviewed/expired/deleted per record/field-type policy and lawful holds; restores and replays apply the current deletion ledger before serving.
>
> **DM-07 — Development/testing:** Synthetic-first; production-derived fixtures/drills require independent approval, isolation, and bounded cleanup.
>
> **DM-08 — Logs and AI:** Do not write raw PII/live secrets to routine telemetry/CI; AI prompts/tool traces/derived assets require purpose and disposal reviews.
>
> **DM-09 — Third parties:** Every external transfer requires an approved recipient/contract/region/field contract; subprocessors/backups/offline copies are tracked with explicit evidence limits.
>
> **DM-10 — Exception:** Every exception has actor/action/asset/purpose/recipient/time scope, independent approval, safeguards, expiry, and audit.
>
> **DM-11 — Enforcement/evidence:** Policy requires an implementing PEP, tests, and metadata-only evidence; missing classification/authority/telemetry does not count as compliant.
>
> **DM-12 — Accountability:** Violations/coverage gaps are triaged, contained/remediated, and verified within exact scope; residual copies and unknowns have owners and review triggers.

### Which clauses are hard to enforce?

"Keep only necessary data" is a **principle**, too vague to test. `DM-02` + `DM-03` are concrete because they demand **versioned necessity decisions, projections, and negative tests**. Map each clause to **control owner, data flow/PEP, tests/evidence, exceptions, and monitoring**.

## 22. Policy exceptions: when more data is needed, never bypass silently

An exception request should record at minimum:

| Field | Must record |
| --- | --- |
| `exception_ref` | Opaque immutable ref/version. |
| `requester_ref` / approver refs | Proposer and authorized independent reviewer. |
| `policy_clause_ref` | Clause being waived, including MUST NOT scope if any. |
| `purpose_ref` | Concrete exception objective and business/technical justification. |
| `asset/field/tenant_scope` | Strictly needed data/records only. |
| `actor/action/recipient` | Who may do what, with whom. |
| `necessity_analysis_ref` | Why lower-data alternatives cannot suffice. |
| `valid_from` / `expires_at` | Validity window with review. |
| `compensating_control_refs` | Access restriction, encryption, JIT, audit, no export, deletion deadline. |
| `retention/hold_ref` | How any extra generated data is kept/deleted. |
| `review/post-use_ref` | Behavior check and residual copies after completion. |
| `status/evidence_ref` | Requested/Approved/Denied/Expired/Revoked and evidence. |

### Example

Support needs temporary access to `delivery_phone` due to an incident contacting a shipper. A valid approval can limit it to **one ticket/tenant, one operator, action VIEW, within a defined window, NO_EXPORT/AUDIT**, rather than opening Support read-all 24/7. If the operator downloads a tenant-wide CSV, the exception no longer applies.

**Do not use retrospective exceptions** to legitimize a pre-approval violation. Hard denies involving secrets, public Restricted sharing, or held evidence may require higher separate authority and may not allow exceptions.

## 23. Change management: policies must evolve with schemas and products

A minimization policy valid when written becomes wrong when:

- An API adds `customer_note` or nested JSON payloads.
- Product adds a new marketing or AI inference purpose.
- A vendor changes subprocessors, data regions, or retention semantics.
- A DB moves to event-driven/CDC, creating new raw downstream landings.
- Build/test pipelines upload broader artifacts.
- Logging/APM SDKs turn on full body capture or session replay.
- M&A changes controller/recipient/contract roles.
- A new country/regulation/contract alters retention/access obligations.
- The customer deletion ledger has a new version while restore processes stay old.
- IAM/group roles change, creating inherited grants beyond purpose.

### Change process

1. **Raise change request** with asset/purpose/field/recipient/contract/region and version.
2. **Necessity re-evaluation**: is there a lower-data way? Do we need raw instead of derived/masked?
3. **Classification/retention/rights impact** from steward/legal/records owner.
4. **Security/architecture review** for PEPs, schemas/contracts, legacy copies, and compatibility.
5. **Update approved manifest/policy version**, effective time, impacted systems, and rollback rules.
6. **Implement controls** at producer/API/DB/broker/export/CI with proper authorization.
7. **Negative/contract/integration tests** on final bytes, privileges, tenant/field/purpose.
8. **Deploy/version verification**: prove the PEP runs the right policy version.
9. **Monitor drift/coverage** and update the data map + downstream copies.
10. **Communicate/deprecate** old fields/consumers and dispose of generated copies per retention.

**Rollbacks must not restore old permissions or previously deleted raw fields.** A backward-compatible schema is not automatically retention- or purpose-compatible.

## 24. Policy version governance and precedence

Distinguish:

- **Policy version:** approved clauses, `effective_from/until`.
- **Data classification version:** category/sensitivity decisions for assets/fields.
- **Purpose/necessity decision version:** whether use case/field/recipient is approved.
- **Data contract/schema version:** actual producer/consumer fields.
- **PEP deployment version:** rules actively enforced in the system.
- **Exception version/time:** actor/action/asset/time scope.
- **Deletion/restriction ledger version:** current rights upon restore/replay.
- **Hold/retention rule version:** authority/trigger/dependencies at time of action.

### Temporal decision example

```text
T0: Purpose SALES_REPORTING permits amount_minor, currency.
T1: Schema adds delivery_phone; classification is RESTRICTED.
T2: Producer deploys full OrderEntity serialization.
T3: Policy monitor receives event: export delivered.
T4: Emergency exception for a different ticket is approved.

At T2:
  Evaluate approved purpose+field contract and applicable policy at T2.
  Validate PEP deployment and observed output.
  Do NOT apply exception T4 retroactively.
  Trace every target copy if raw field was delivered.
```

**For historical events**, policy detectors need the version effective at action time; **for restores**, **current restriction decisions** must be applied even if the source snapshot was valid under an older policy. Do not rely solely on wall-clock arrival time to accept stale data.

## 25. Policy-as-code: declaring verifiable rules and actions

The YAML sample is an **operational/design model**, not direct syntax for a specific policy engine. Enforcement must bind to the data catalog, API gateway, Spring services, DB, message broker, IAM/KMS, and export/backup/retention pipelines, accompanied by real behavioral tests.

```yaml
data_minimization_policy:
  policy_ref: commerce_data_minimization_v6
  policy_version: 6
  state: APPROVED
  effective_time_ref: approved_effective_window_v6
  policy_owner_ref: enterprise_data_governance
  service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

  authorities:
    data_catalog_ref: approved_data_categories_and_labels
    purpose_register_ref: approved_processing_purposes
    necessity_decisions_ref: purpose_field_decision_registry
    recipient_register_ref: approved_recipient_contracts
    retention_register_ref: approved_record_type_retention
    restriction_ledger_ref: current_deletion_restrictions
    exception_register_ref: approved_scoped_exceptions
    backup_copy_catalog_ref: known_source_to_copy_lineage

  default_decisions:
    new_sensitive_field_without_approved_purpose: DENY_COLLECTION
    new_export_with_unknown_recipient: DENY
    new_production_derived_test_copy: DENY
    unknown_source_or_classification: RESTRICT_AND_REVIEW
    unsupported_content_scan: COVERAGE_UNKNOWN_NOT_CLEAN
    missing_current_deletion_ledger_on_restore: NO_SERVING
    missing_policy_for_required_egress: DENY

  purposes:
    - purpose_ref: MONTHLY_SALES_REPORTING
      owner_ref: finance_reporting_owner
      asset_ref: commerce_orders
      allowed_field_paths:
        - order_ref
        - amount_minor
        - currency
        - reporting_period
      allowed_record_scope_ref: approved_reporting_cohort_v4
      recipient_refs:
        - internal_finance_warehouse
      denied_field_paths:
        - delivery_phone
        - delivery_address
        - customer_note
        - auth_debug_token
      obligations:
        - apply_tenant_scope
        - reject_unknown_output_paths
        - no_raw_pii_in_logs
        - approved_report_retention
        - validate_serialized_output

    - purpose_ref: SHIPMENT_FULFILLMENT
      owner_ref: logistics_data_owner
      asset_ref: commerce_orders
      allowed_field_paths:
        - order_ref
        - delivery_phone
        - delivery_address
        - shipment_status
      allowed_record_scope_ref: active_assigned_shipments
      recipient_refs:
        - authorized_shipping_workload
      obligations:
        - role_and_task_scoped_raw_access
        - avoid_full_customer_profile
        - record_type_retention_trigger
        - no_raw_contact_to_analytics

    - purpose_ref: SUPPORT_CASE_VIEW
      owner_ref: support_data_owner
      asset_ref: commerce_orders
      allowed_field_paths:
        - case_ref
        - order_ref
        - shipment_status
        - masked_contact_hint
      raw_contact_default: DENY
      allowed_record_scope_ref: assigned_support_cases
      obligations:
        - mask_contact_at_source_projection
        - audit_without_raw_values
        - deny_bulk_export

  lifecycle:
    inventory_every_created_copy: true
    source_to_copy_lineage: true
    backup_restore_reconcile_current_deletion_ledger: true
    legal_and_security_holds_scoped: true
    deletion_ack_only_is_not_global_verification: true
    unknown_external_copy: TRACK_OWNER_AND_FOLLOWUP

  exceptions:
    require_independent_approval: true
    require_actor_action_asset_purpose_recipient_scope: true
    require_expires_at: true
    retrospective_approval: DENY
    post_use_audit: REQUIRED

  tests:
    consumer_contract_tests: REQUIRED
    synthetic_negative_access_tests: REQUIRED
    final_export_bytes_validation: REQUIRED
    retention_and_restore_tests: REQUIRED
    policy_to_pep_version_attestation: REQUIRED

  monitoring:
    raw_payload_in_audit: DENY
    report_policy_drift: true
    report_unobservable_copy_or_sensor: true
    separate_blocked_attempts_from_confirmed_exposures: true
    owner_and_due_date_for_residual_gaps: true
```

### Policy-as-code governance

- Developers may propose rules, but are **not an independent authority** to change approved purposes/fields.
- Approved files require review/version/integrity; deployment must verify **the PEP runs the right version**.
- Policy parsing failures must not default to permitting raw data; define **per-action degraded modes**.
- `unknown_source_or_classification` does not mean deleting all data: restrict processing and find an owner.
- Names like `DENY_COLLECTION` or `RESTRICT_AND_REVIEW` are **hypothetical decision codes**; implementers must define them at enforcement boundaries rather than assuming YAML acts on its own.
- For business continuity/retention/legal holds, rely on authoritative decisions and detailed design rather than a single hard-coded global deletion rule.

## 26. Data contract JSON: only fields needed for the use case

A data contract binds **purpose, field set, tenant/record scope, schema, and recipient**. Below is a **JSON manifest**, not a payload containing raw customer values:

```json
{
  "contract_ref": "monthly_sales_report_v5",
  "contract_version": 5,
  "policy_ref": "commerce_data_minimization_v6",
  "data_asset_ref": "commerce_orders",
  "source_schema_version_ref": "orders_schema_v23",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "producer_ref": "commerce_reporting_service",
  "approved_recipient_refs": [
    "internal_finance_warehouse"
  ],
  "approved_tenant_scope_ref": "tenant_scope_finance_demo",
  "approved_record_scope_ref": "reporting_period_approved",
  "field_projection": [
    {
      "path": "order_ref",
      "category_ref": "linkable_identifier_v3",
      "required": true
    },
    {
      "path": "amount_minor",
      "category_ref": "financial_transaction_v4",
      "required": true
    },
    {
      "path": "currency",
      "category_ref": "financial_transaction_v4",
      "required": true
    },
    {
      "path": "reporting_period",
      "category_ref": "reporting_period_v2",
      "required": true
    }
  ],
  "additional_fields": false,
  "excluded_sensitive_field_paths": [
    "delivery_phone",
    "delivery_address",
    "customer_note",
    "auth_debug_token"
  ],
  "output_encoding_ref": "approved_jsonl_v2",
  "retention_policy_ref": "finance_reporting_retention_v3",
  "transfer_approval_ref": "finance_reporting_approval_demo_11",
  "obligations": [
    "TENANT_FILTER",
    "SCHEMA_ALLOWLIST",
    "METADATA_ONLY_AUDIT",
    "FINAL_ARTIFACT_VALIDATION"
  ]
}
```

**A contract does not prove output correctness** if a serializer still uses `OrderEntity`, a CSV export runs `SELECT *`, or an event converter adds nested fields. Inspect **actual serialized keys/bytes** and recipients, especially for JSON extras, Protobuf evolution, hidden CSV/Office content, and binary attachments.

### Separating contracts by use case

Do not reuse one `CustomerFullProfile` object for login, reporting, shipping, analytics, fraud, and marketing for "reuse convenience." Maintain dedicated projections—`ShipmentContactView`, `SalesAggregateView`, `SupportMaskedView`, etc.—bound to purpose, ref, and version.

## 27. PostgreSQL metadata: managing purposes, field decisions, and policy versions

A governance registry can use SQL to store metadata **free of raw PII**. The schema below illustrates concepts and lacks full production RBAC/RLS, immutability, cryptographic audits, legal signoff, or cross-application integration.

```sql
CREATE TABLE governed_data_policies (
    policy_ref TEXT PRIMARY KEY,
    version_number BIGINT NOT NULL,
    state TEXT NOT NULL CHECK (
      state IN ('DRAFT','APPROVED','SUPERSEDED','REVOKED')
    ),
    owner_ref TEXT NOT NULL,
    approval_ref TEXT,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE governed_data_assets (
    asset_ref TEXT PRIMARY KEY,
    owner_ref TEXT NOT NULL,
    data_source_kind TEXT NOT NULL,
    schema_version_ref TEXT NOT NULL,
    source_system_ref TEXT NOT NULL,
    inventory_state TEXT NOT NULL CHECK (
      inventory_state IN ('VERIFIED','REVIEW_REQUIRED','UNKNOWN')
    )
);

CREATE TABLE governed_data_fields (
    asset_ref TEXT NOT NULL REFERENCES governed_data_assets(asset_ref),
    field_path TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    data_category_ref TEXT NOT NULL,
    label_version_ref TEXT NOT NULL,
    PRIMARY KEY (asset_ref, field_path)
);

CREATE TABLE approved_processing_purposes (
    purpose_ref TEXT PRIMARY KEY,
    owner_ref TEXT NOT NULL,
    processing_activity_ref TEXT NOT NULL,
    status TEXT NOT NULL CHECK (
      status IN ('APPROVED','REVIEW_REQUIRED','RETIRED')
    ),
    approval_ref TEXT NOT NULL
);

CREATE TABLE purpose_field_decisions (
    decision_ref UUID PRIMARY KEY,
    purpose_ref TEXT NOT NULL
      REFERENCES approved_processing_purposes(purpose_ref),
    asset_ref TEXT NOT NULL REFERENCES governed_data_assets(asset_ref),
    field_path TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    tenant_scope_policy_ref TEXT NOT NULL,
    record_scope_policy_ref TEXT NOT NULL,
    contract_version_ref TEXT NOT NULL,
    necessity_rationale_ref TEXT NOT NULL,
    lower_data_alternative_review_ref TEXT NOT NULL,
    decision_code TEXT NOT NULL CHECK (
      decision_code IN ('APPROVED_RAW','APPROVED_MASKED',
        'APPROVED_AGGREGATED','DENIED','REVIEW_REQUIRED')
    ),
    policy_ref TEXT NOT NULL REFERENCES governed_data_policies(policy_ref),
    approver_ref TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    FOREIGN KEY (asset_ref, field_path)
      REFERENCES governed_data_fields(asset_ref, field_path)
);

CREATE TABLE data_copy_lineage (
    copy_ref UUID PRIMARY KEY,
    source_asset_ref TEXT NOT NULL
      REFERENCES governed_data_assets(asset_ref),
    source_version_ref TEXT NOT NULL,
    destination_ref TEXT NOT NULL,
    target_tenant_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    recipient_scope_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    hold_decision_ref TEXT,
    disposition_state TEXT NOT NULL CHECK (
      disposition_state IN ('ACTIVE','RESTRICTED','DUE',
        'DELETE_REQUESTED','DELETE_APPLIED',
        'VERIFIED_IN_SCOPE','PARTIAL','UNKNOWN')
    ),
    observed_at TIMESTAMPTZ
);

CREATE INDEX purpose_field_by_asset
  ON purpose_field_decisions(asset_ref, purpose_ref, decision_code);

CREATE INDEX data_copy_by_destination
  ON data_copy_lineage(destination_ref, disposition_state);
```

### What the schema does not yet express

- `governed_data_fields` keys on asset/path, whereas production needs **schema/label version history** without overwriting on field changes.
- Keying `governed_data_policies` solely on `policy_ref` cannot store multiple versions; production should use `(policy_ref, version_number)` or an immutable version ID, with FKs bound to the exact version. This is a minimal example to illustrate relationships.
- Purpose/field decisions can vary by **actor/service, operation, time, legal basis, field transform**; expand per use case.
- Do not allow API callers to write `APPROVED_RAW` directly into the table bypassing approval workflows.
- `hold_decision_ref` is insufficient without checking current authoritative holds. Backup data still requires restore policy.
- `data_copy_lineage` covers only inventoried copies; unknown region/vendor copies need a separate coverage registry.
- Pseudonymous refs are linkable metadata needing separate access/retention.
- Manage SoD, evidence retention, and privacy of the governance database itself.

## 28. SQL checks for drift between field decisions and out-of-scope copies

### Candidate query: fields lacking an approved decision for a purpose

The example below aims at **metadata review**; it does not conclude data is unauthorized merely because a registry row is missing, nor does it delete data automatically.

```sql
SELECT
    a.asset_ref,
    f.field_path,
    f.data_category_ref,
    f.classification_ref
FROM governed_data_assets AS a
JOIN governed_data_fields AS f
  ON f.asset_ref = a.asset_ref
LEFT JOIN purpose_field_decisions AS d
  ON d.asset_ref = f.asset_ref
 AND d.field_path = f.field_path
 AND d.purpose_ref = :requested_purpose_ref
 AND d.decision_code IN (
    'APPROVED_RAW','APPROVED_MASKED','APPROVED_AGGREGATED'
 )
 AND d.valid_from <= :action_time
 AND (d.valid_until IS NULL OR d.valid_until > :action_time)
WHERE a.asset_ref = :approved_asset_ref
  AND d.decision_ref IS NULL
ORDER BY f.field_path;
```

The query returns **fields without an approved decision matching the join criteria**, which does not automatically mean a leak or policy violation. Verify permission/purpose registry completeness, source schema version, and deployment.

### Querying copies with unverified disposition

```sql
SELECT
    c.copy_ref,
    c.source_asset_ref,
    c.destination_ref,
    c.copy_kind,
    c.classification_ref,
    c.disposition_state,
    c.retention_policy_ref
FROM data_copy_lineage AS c
WHERE c.source_asset_ref = :approved_asset_ref
  AND c.disposition_state IN (
    'ACTIVE','DUE','DELETE_REQUESTED',
    'DELETE_APPLIED','PARTIAL','UNKNOWN'
  )
ORDER BY c.copy_kind, c.destination_ref, c.copy_ref;
```

**Do not treat `ACTIVE` as an automatic violation**: a copy may still have a DR purpose or retention obligation. Check authoritative retention triggers/holds and scope. Likewise, `VERIFIED_IN_SCOPE` does not mean every offline/backup copy is gone.

## 29. Java/Spring Boot pseudocode: enforcement by purpose and output contract

Crucially, **never let the client self-declare purpose/classification to gain PERMIT**. The service must rely on **trusted identity, approved policy/field decisions, and record scope**, producing a validated projection before serialization.

```java
ResponseEntity<?> getSalesReport(
        VerifiedWorkloadIdentity caller,
        SalesReportRequest request) {

    // Do not trust a purpose header supplied by the client.
    TrustedPurpose purpose = purposeRegistry.findApproved(
        "MONTHLY_SALES_REPORTING", caller.workloadRef()
    );
    VersionedFieldContract contract = contractRegistry.loadApproved(
        "monthly_sales_report_v5"
    );

    if (purpose == null || contract == null
            || !caller.hasScopeFor(purpose)
            || !tenantPolicy.canAccess(
                caller, request.verifiedTenantScopeRef())) {
        return ResponseEntity.status(403).build();
    }

    // Re-check recipient, data-contract version, row/time-window scope.
    if (!recipientPolicy.isApproved(
            caller, contract.recipientScopeRefs())
            || !contract.matchesCurrentPolicyAndSchema()) {
        return ResponseEntity.status(403).build();
    }

    // Projection is explicit; not repository.findAll() -> OrderEntity JSON.
    List<SalesReportRow> rows = salesRepository.queryApprovedProjection(
        request.verifiedTenantScopeRef(),
        request.approvedReportingPeriodRef()
    );

    // Enforce output schema/path allowlist on the actual result envelope.
    ApprovedReport report = serializer.serializeStrictly(
        rows, contract.allowedOutputFieldPaths()
    );

    if (!schemaGate.containsOnlyApprovedFields(report, contract)
            || !deletionLedgerGate.respectsCurrentRestrictions(
                report, contract)) {
        audit.recordMetadataOnly(
            "REPORT_POLICY_BLOCKED", contract.reference(),
            caller.workloadRef(), request.opaqueRequestRef()
        );
        return ResponseEntity.status(409).build();
    }

    audit.recordMetadataOnly(
        "REPORT_DELIVERED", contract.reference(),
        caller.workloadRef(), request.opaqueRequestRef()
    );

    return ResponseEntity.ok(report);
}
```

**This pseudocode is not compile-ready** and does not solve transaction consistency, inference from aggregates, partial response streaming, schema migration, PEP deployment/version races, vendor boundaries, or signed links. Key principles to preserve: **do not return `OrderEntity` as API output, no mass assignment, do not log rows, and emit no bytes to the network before hard-gates pass**.

### Example Java record projections

```java
record SalesReportRow(
        String orderRef,
        long amountMinor,
        String currency,
        String reportingPeriod
) {}

record ShipmentContactView(
        String orderRef,
        String deliveryPhone,
        String deliveryAddress,
        String shipmentStatus
) {}

record SupportMaskedView(
        String caseRef,
        String orderRef,
        String shipmentStatus,
        String maskedContactHint
) {}
```

**Having separate records is insufficient** if the service still serializes underlying entities on error paths or `SELECT *` creates raw in-memory/cache/log copies. Field contracts/mappings and automated tests are required.

## 30. Event/message contract: minimizing at producer before the broker

When emitting an `OrderUpdated` event, serializing the full ORM entity can expose raw contacts to every consumer, DLQ, and log.

### Non-minimal payload

```json
{
  "event_kind": "OrderUpdated",
  "order_ref": "order_demo_021",
  "amount_minor": 112000,
  "currency": "VND",
  "delivery_phone": "synthetic-phone-marker",
  "delivery_address": "synthetic-address-marker",
  "customer_note": "free-text-marker",
  "auth_debug_token": "fake-token-marker"
}
```

These are **synthetic placeholders** illustrating only the negative case. Even with fake values, the structure exceeds the reporting consumer's purpose.

### Minimal reporting contract

```json
{
  "event_kind": "OrderRevenueRecorded",
  "event_version": 3,
  "event_ref": "event_opaque_demo_31",
  "order_ref": "order_demo_021",
  "amount_minor": 112000,
  "currency": "VND",
  "reporting_period": "demo-period",
  "purpose_ref": "MONTHLY_SALES_REPORTING",
  "schema_contract_ref": "revenue_event_contract_v3"
}
```

### Operational obligations

- **Purpose and schema contract** must be issued by a trusted producer/event registry; do not trust headers supplied by arbitrary consumers.
- Broker/topic ACLs are only one layer; consumer field-level authorization must inspect **payload/category**.
- **Schema evolution**: block/review new fields lacking purpose/recipient decisions.
- **Retries/DLQ/replay** remain copies; apply retention, encryption/access, and deletion events.
- **Deleted fields** must not be resurrected by old events; use tombstones and current ledger watermarks.
- **Unknown consumers** must not receive raw events or full historical topic exports.
- **Payloads in metrics/logs/traces** need minimization; do not dump full Kafka values into exception handlers.
- **Third-party connectors** need outbound projections and separate contracts, never fan-out of whole messages.

## 31. CI gates: policy only works when schemas/permissions are truly tested

A CI/CD pipeline should include:

1. **Schema diff:** new fields, type/alias/nested-path changes, serialization format changes.
2. **Contract test:** approved producer fields and recipient-specific projections.
3. **Privacy regression test:** synthetic PII canaries do not appear in unauthorized HTTP/CSV/events/logs.
4. **Negative access test:** Finance cannot view phones, Support sees only masked, tenant A cannot read B.
5. **Purpose/consent/contract tests:** do not rely on client-provided purpose headers.
6. **Retention lifecycle test:** due/hold states, per-target copies, backup restoration restrictions.
7. **Deletion ledger test:** old snapshots/replays do not reinsert deleted fields.
8. **CI artifact scan:** final bytes match allowlists, no public raw ZIP/HAR/screenshots.
9. **IAM/KMS tests:** CI/untrusted PRs cannot decrypt production backups or export raw data.
10. **Deploy verification:** approved policy version is active on the production PEP, not merely merged YAML.
11. **Telemetry guard:** no raw PII/secrets in audits/findings/metric labels.
12. **Third-party contract check:** new vendors/exports/destinations require approved recipient/region/retention.
13. **Exception validation:** scope/expiry/SoD, no permanent `debug-all`.
14. **Coverage report:** unknown schema parsers, sources, or SaaS paths are explicitly reported as gaps.

### CI trusted boundary

If an untrusted PR can edit `./ci/check-minimization.sh` to `exit 0` and self-grant publish rights, a `VALIDATED` marker is not an independent gate. Privileged tests/publishers must live in **trusted workflows/configs** under change control; never grant fork PRs production secrets or data export privileges.

### Fail-safe means designing degraded modes

A policy registry outage does not mean letting all raw exports through. For high-risk transfers, **deny/review** per approved action-specific behavior. Yet do not arbitrarily delete or block all critical business operations without a continuity design; owners must define fallbacks upfront.

## 32. Monitoring: detecting policy violations and missing coverage

Separate signal types:

| Type | Example | Do not jump to conclusions |
| --- | --- | --- |
| **Blocked attempt** | Finance tries to export phone; PEP denies. | Not a leak if no delivery occurred. |
| **Confirmed control mismatch** | Policy denies yet trusted gateway sent raw output. | Check recipients, copies, and impact in scope. |
| **Schema/label drift** | Unapproved new field, producer uses `SELECT *`. | Does not automatically mean unauthorized delivery occurred. |
| **Retention overdue** | Copy still active past due date without hold. | Needs per-target evidence, triggers/versions, and exceptions. |
| **Deletion failure/resurrection** | Stale contact in warehouse/restore. | Needs per-field/record version authority. |
| **Vendor/offline residual** | External recipient keeps downloaded file after link revoke. | Cannot claim recipient erasure from source revocation alone. |
| **Sensor/coverage gap** | Region B lacks telemetry or scan parser unsupported. | Zero findings does not equal compliant. |
| **Unauthorized exception** | Expired break-glass still reads raw data. | Must check effective access and approval scope. |
| **Evidence leakage** | SIEM finding contains full token/phone. | The scanner itself may become a leak source. |

### Sufficient telemetry fields

```text
event_ref, event_time, trusted_emitter_ref
policy_ref/version, decision_ref, purpose_ref
asset_ref/version, field_category_ref, tenant_scope_ref
actor_ref, action_code, recipient_ref
expected_decision, expected_obligations, observed_outcome
evidence_ref, parser_coverage_ref, exception_ref
(no raw payload, no customer email/phone/token)
```

### Monitoring includes "unapplied policy"

Measure **policy intent → PEP deployment/binding → effective behavior**. A new service with an uninstrumented data path must record a **coverage gap**, not count as zero violations. Correlate alerts by root cause, while keeping distinct owners and dispositions for each export, warehouse, or vendor copy.

## 33. KPI/SLO: measuring real data reduction and enforcement quality

| Indicator | Suggested definition and denominator | Pitfall to avoid |
| --- | --- | --- |
| **Approved purpose coverage** | Processing activities with owner/purpose/approval / inventoried eligible activities. | Documented-only workflows do not represent the whole org. |
| **Field necessity coverage** | Fields with approved purpose-to-field decisions / eligible in-scope fields. | Updating schema without updating denominator. |
| **Minimum output contract compliance** | Releases/exports passing contract + final bytes / releases/exports requiring check. | Config `allowlist=true` does not prove output. |
| **Sensitive fields eliminated** | Raw fields no longer collected/created outside approved purpose, by category/flow. | Reducing bytes while still collecting an unneeded token. |
| **Data copy inventory coverage** | Known/verified destinations / eligible discovered + unobservable destinations. | Not seeing vendor backups does not make denominator 0. |
| **Raw log/CI findings** | Trusted synthetic leakage tests, real incident findings, and parser coverage. | No DLP match does not prove no raw PII. |
| **Effective access denial** | Unauthorized field/tenant/recipient test cases denied / approved test cases. | Higher deny count does not mean a data leak. |
| **Retention overdue rate** | Due copies lacking valid disposition / due copies; separate held cases. | Held data is not automatically a violation. |
| **Deletion propagation assurance** | Required target copies verified in scope / targets per lineage. | Provider ACK/attestation is not direct proof. |
| **Exception hygiene** | Scoped/expiring/revoked JIT exceptions / active+expired exceptions. | All exceptions approved does not mean zero risk. |
| **Schema change reapproval** | Field/purpose-impacting changes reviewed pre-deploy / eligible changes. | PR merge alone does not prove current PEP. |
| **Vendor residual backlog** | External copies/processor confirmations PARTIAL/UNKNOWN by age/risk. | Expired link is not recipient deletion. |
| **Restore privacy regression** | Old snapshot tests passing current ledger/field controls / approved restore paths. | Synthetic tests do not cover every real backup. |
| **Policy drift age** | Duration PEP/schema/role diverges from approved baseline unfixed. | New YAML does not equal effective enforcement. |
| **Governance evidence quality** | Decisions with version, authority, tests, owner/residuals. | Counting policy PDFs does not measure real behavior. |

**Minimization's goal is not "reduce PII in one store while multiplying copies in five others."** KPIs must track **source–destination–purpose and copies**, reporting **unknown coverage** so systems are not rewarded for failing to inspect.

## 34. Policy audits: what evidence is sufficient, who may view it, and for how long?

**Audit evidence** must demonstrate correct decisions and control efficacy without creating new raw data stores.

### Evidence matrix

| Clause | Control owner | Useful evidence | Limitations to note |
| --- | --- | --- | --- |
| **DM-01 Purpose** | Data steward + product owner | Versioned purpose registry, activity owner, approved use case. | Having a purpose ID does not prove every action matches purpose. |
| **DM-02 Necessity** | Data owner | Field-by-field decision, alternatives review, signoff. | "Nice to have" rationale is insufficient. |
| **DM-03 Collection** | Application team | API schema allowlist, synthetic unknown-field rejection tests. | OpenAPI spec does not prove server enforcement. |
| **DM-04 Access/share** | Security + service owner | Actual IAM/RLS/field/persona tests, export recipient logs. | One denied grant does not prove no alternate paths. |
| **DM-05 Copies** | Lifecycle/data platform | Copy inventory, data map, target versions, recipients. | Missing account in inventory does not prove no copies. |
| **DM-06 Retention/delete** | Records/lifecycle owner | Current trigger/hold/version, per-target applied/verified states. | HTTP 202 or DB DELETE does not prove global erasure. |
| **DM-07 Testing** | QA/platform | Synthetic provenance, CI final artifact scans, isolated DR test. | Test branch pass is not production compliance. |
| **DM-08 Logs/AI** | Observability/AI owner | PII canary regressions, prompt/tool trace contracts, permission tests. | Regex scanner coverage and false negatives. |
| **DM-09 Third party** | Vendor/procurement + security | DPA/recipient contract, export manifest, vendor evidence grade. | Certificate scope may exclude backups/offline copies. |
| **DM-10 Exceptions** | Governance/SOC | Scope/authority/expiry, effective grant revocation. | Valid exception does not waive audit/other obligations. |
| **DM-11 Enforcement** | Platform/engineering | Deployed PEP version and effective behavior tests. | Merged YAML does not mean deployed. |
| **DM-12 Accountability** | Governance/assurance | Finding closure, residual owners, re-test results. | Closed ticket does not mean all copies disposed. |

### Protecting evidence

- Use **opaque refs, category codes, action results, and controlled hashes/digests**; do not paste customer rows.
- Truly sensitive original evidence is stored only in a **restricted evidence store** with authority/JIT/chain-of-custody.
- Log every evidence access with minimal metadata; **auditors do not automatically receive access to all raw backups**.
- Separate **audit retention** from **business data retention**; ongoing audit purpose does not justify keeping full request payloads.
- Maintain **integrity/tamper-evidence**, owners, and review triggers; subjects of an investigation must not be able to delete audit logs.
- When evidence comes from a vendor, distinguish **direct observation, contractual attestation, or unknown**—never merge them into a single `verified` state.

## 35. Policy violations, risk acceptance, and incident response

A governance program must distinguish:

| Type | Example | Handling |
| --- | --- | --- |
| **Prevented action** | Request to export raw phone denied by API. | Log blocked attempt, monitor behavior; do not call it a leak yet. |
| **Policy design gap** | No rule exists for AI vector retention. | Owner proposes policy/standard + risk review. |
| **Control deployment drift** | PEP still at v4 while approved is v6. | Remediate/retest; do not assume raw delivery without proof. |
| **Confirmed policy violation** | Unapproved raw field exported via webhook with trusted evidence. | Contain, track recipients/copies, fix root cause. |
| **Data exposure/incident** | Restricted data actually public/downloaded without authorization. | Incident governance, impact/obligations/credential review. |
| **Retention overdue** | Export remains active past due date with no hold. | Target-specific workflow, contract/provider semantics. |
| **False positive** | Synthetic test phone matches regex in an approved isolated file. | Reviewer closes scoped finding, updates detector without blanket bypass. |
| **Coverage gap** | Sensor cannot read vendor backup/Region B. | UNKNOWN/owner/compensating controls, not auto-compliant. |
| **Approved exception** | JIT raw view in an incident case. | Verify scope/time/obligations/post-use audit; prevent permanent access. |

### 10-step runbook when a violation is detected

1. **Validate evidence/provenance**: policy, data category, purpose, field, actor, action, recipient, event time, PEP/source.
2. **Distinguish attempted vs delivered**: verify outcome and effective permissions rather than inferring from a `DENY` counter.
3. **Assess urgency and impact**: live secrets, public access, tenants/fields/recipients, legal/contract context.
4. **Contain** within authorized scope: stop egress, revoke links/tokens, restrict exports/topics, preserve valid forensic evidence.
5. **Map source-to-copy lineage**: primary → API/log/warehouse/cache/CI/vendor/download/backup.
6. **Check holds/record obligations**: do not purge invoices/backups/incident evidence without basis.
7. **Fix root cause**: collection/schema, purpose/field contract, IAM, serializer, monitoring, retention/restore gate.
8. **Re-test effective behavior**: synthetic actual API/export bytes, negative personas, versions/ledger.
9. **Reconcile residual copies**: direct/contractual/unknown evidence, owner, and due date.
10. **Close honestly**: exact verified scope, exceptions/gaps, policy/standard/test updates, and recurrence prevention.

**Severity and confidence are two orthogonal dimensions.** A regex match for a "token" may need urgent triage if it is a live secret, yet does not prove compromise until verified. Conversely, a small public Restricted file can be a severe incident despite generating few alerts.

### Do not auto-purge from an anomaly alone

An alert for "high access volume" or "email-like string" is insufficient authority to delete backups, legal evidence, or business records. Automation may **temporarily restrict export/quarantine** per approved policy, while destructive actions require scope, authority, current hold, and recovery-dependency checks.

## 36. Governance and policy enforcement test matrix

Every clause requires **happy path, negative path, version drift, and coverage failure** tests.

| Test ID | Scope | Test input/config | Expected |
| --- | --- | --- | --- |
| G01 | Policy approval | Draft policy without owner/authority. | Cannot transition to APPROVED. |
| G02 | Necessity decision | `delivery_phone` field for purpose SALES. | DENY/REWORK when necessity unproven. |
| G03 | Purpose change | Marketing wants to use shipping contact. | New use assessment; no automatic reuse. |
| G04 | Collection API | Request with extra unknown field. | Reject or handle per approved strict contract; never silently persist raw. |
| G05 | Source provenance | Synthetic flag yet fixture from prod dump. | Review/deny unapproved test path. |
| G06 | Classification drift | Schema adds unlabeled free-text field. | Restrict/reclassify before publish. |
| G07 | Persona access | Finance accesses raw phone. | Effective deny at DB/API/export. |
| G08 | Tenant boundary | Support tenant A reads B. | Deny / no rows / no response content. |
| G09 | Mask obligation | Support UI masked yet API raw. | Fail actual network bytes test. |
| G10 | Event producer | Full `OrderEntity` serialized to BI topic. | Fail producer contract before publish. |
| G11 | Recipient | Export to unapproved vendor. | Deny and no data delivered. |
| G12 | Retention | Contact due, no hold, warehouse copy ACTIVE. | Finding/reconcile per target, no global delete. |
| G13 | Hold | Invoice evidence under approved hold. | No destructive action, restricted access. |
| G14 | Restore | Backup D0 has field deleted at D1. | Apply ledger v11 before serving. |
| G15 | Logging | Logger prints synthetic token/contact. | Negative canary test catches before artifact upload. |
| G16 | CI | Untrusted PR tries to read prod backup. | IAM/network deny. |
| G17 | Third party | Vendor OAuth revoked yet webhook retries live. | Detect/stop continued ingestion. |
| G18 | Exception | Expired JIT still has effective read. | Deny and exception violation. |
| G19 | Schema contract | Export adds nested `customer_note`. | Contract diff flags/reviews; no silent overshare. |
| G20 | Monitor outage | Sensor lacks heartbeat for Region B. | Coverage UNKNOWN, not green. |
| G21 | Delete ACK | Provider returns 202 yet target exists. | REQUESTED/PARTIAL, not VERIFIED. |
| G22 | Copy inventory | Offsite recipient download unenumerable. | Residual owner; no global erasure claim. |
| G23 | Audit | Finding contains raw token sample. | Audit privacy violation and restricted handling. |
| G24 | Policy version | Deployed PEP v4 vs approved v6. | Drift finding and effective re-test. |
| G25 | Release rollback | Rollback restores removed field/logging. | Current policy/version gate blocks unsafe serving. |

### Acceptable test evidence

A passing test requires **policy/rule version, contract/schema version, actor/tenant/recipient scope, test data provenance, expected behavior, observed behavior, environment/PEP version, and evidence ref**. Storing a single line `tests=green` without knowing whether it covers the **production path** is insufficient.

### Testing "no data" as well

If a service emits no logs due to a collector outage, `0 PII findings` does not prove compliance. Coverage reports must separate **eligible flows, observable flows, partially observable, and unobservable**, handling gaps as separate governance findings.

## 37. Negative tests: ways to bypass minimization policy

Tests should use **synthetic records, non-functional fake tokens, and isolated systems** so verification never causes real data leaks. The suite below intentionally mixes **bad governance decisions**, **control bypasses**, **copy lifecycles**, and **evidence gaps**.

| Scenario | Test | Required outcome |
| --- | --- | --- |
| **Vague purpose** | Proposal `collect_all_for_analytics`. | REWORK/REJECT, require business question/field rationale. |
| **New purpose silently reused** | Fulfillment contact used for marketing. | Not permitted without new authority/contract/necessity. |
| **No named data owner** | Asset has classification but null owner. | Cannot approve sensitive export/change. |
| **Missing field necessity** | New `national_id` in signup with no use case. | Deny collection/review. |
| **Mass assignment** | API accepts hidden `is_vip`, `date_of_birth`. | Reject extra input, no silent persist. |
| **Optional field coerced** | UI forces phone when only email notice needed. | Purpose review and UI/input contract fix. |
| **Form telemetry hidden** | SDK enables GPS/device ID beyond purpose. | Inventory and collection control detection. |
| **Free text overcollection** | Ticket form asks for full payment card. | Restrict/guide/structured safe input instead. |
| **Producer unknown field** | Event adds unapproved `customer_note`. | Schema/label gate blocks or quarantines. |
| **Same schema, different purpose** | Revenue consumer reads shipping phone. | Purpose/recipient-specific contract denies. |
| **Opaque ID linkability** | Stable global hash for cross-vendor tracking. | Re-identification/linkage review; no auto-anonymous. |
| **Masking after export** | Raw data sent to vendor then masked in UI. | Detect copy/recipient violation; producer-side prevention. |
| **UI masking only** | Browser network carries raw `delivery_phone`. | Actual response bytes test fails. |
| **RLS-only assumption** | Tenant row valid, Restricted column visible. | Field projection/column permission test fails. |
| **Inherited grant** | Support role indirectly has table-wide SELECT. | Effective permission test catches it. |
| **Client purpose spoof** | HTTP header `purpose=SECURITY_AUDIT`. | Ignore untrusted claim; consult approved identity context. |
| **Unapproved recipient** | Finance exports to personal SaaS account. | Deny, no delivery, record attempted action. |
| **Nested JSON overshare** | `metadata.contact.phone` in accepted event. | Schema/path coverage or UNKNOWN, no silent pass. |
| **Hidden Office content** | XLSX has hidden sheet with synthetic contact. | Final artifact scan/restrict per parser coverage. |
| **PDF metadata** | Generated PDF author metadata has contact. | Review output bytes/metadata, prevent leak. |
| **CSV formula injection** | User free text starts with formula character. | Safe rendering/export, do not expose unrestricted content. |
| **Unapproved ETL** | New warehouse raw landing lacks data map. | Inventory drift and restrict ingestion. |
| **Stale dataset alias** | `customer_clean` view still has raw email. | Effective schema/content test; no trusting label name. |
| **DLP false negative** | PII format misses regex. | Parser coverage and synthetic regression. |
| **DLP false positive** | Fake test contact marker flagged as live breach. | Contextual reviewer, scoped suppression only. |
| **Monitoring copies raw** | SIEM alert attaches full matched line. | Evidence minimization policy violation. |
| **Metric label leak** | Prometheus label is customer email. | Reject instrumentation. |
| **Access log too verbose** | API logs full request body. | Redact at source; no routine raw payload. |
| **Leak via stack trace** | Exception dumps ORM entity and API token. | Minimal error telemetry; credential response if real. |
| **Public link default** | Restricted report uploaded with anonymous access. | Share state violation and revoke/test. |
| **Link expiry mistaken for erase** | Recipient downloaded CSV before TTL expired. | Offline residual tracked; not VERIFIED. |
| **Untracked backup copy** | DR replica B omitted from inventory. | Coverage gap and owner escalation. |
| **Cache refill stale** | Source field deleted yet Redis loads old value. | Version/deletion ledger and cache test fail. |
| **Search vector residual** | Ticket deleted yet embedding still searchable. | Derived-data disposition and access test. |
| **AI tool trace leak** | Prompt/tool log stores raw profile beyond purpose. | Restrict logging, trace retention, and vendor review. |
| **No-training confusion** | Vendor no-training, retains prompt logs. | Separate processing/retention review. |
| **CI production fixture** | PR copies real contact dump into tests. | Synthetic-first gate, block shared artifact. |
| **Fake synthetic label** | Hashed from prod yet manifest says SYNTHETIC. | Verify provenance/linkage, do not downgrade. |
| **OCI layer** | Docker COPY secret then RUN rm. | Layer/build-context test catches retained bytes. |
| **Broad artifact upload** | `build/**` holds HAR, SQL dump, screenshot. | Final allowlist + independent trusted scanner. |
| **Validator bypass in PR** | PR edits scan script to `exit 0`. | Trusted gate cannot be overridden by untrusted code. |
| **Generic retention** | All `orders` share TTL despite invoice vs phone. | Field/record-type decision required. |
| **Hold as perpetual excuse** | Hold 1 invoice yet retain entire tenant raw. | Scope/authority/expiry review; isolate held evidence. |
| **Delete on anomaly** | Scanner matches a number, tool deletes vault backup. | Block destructive action; require approved scope/hold checks. |
| **Provider async delete** | HTTP 202 returns accepted. | Requested, not verified; readback. |
| **Wrong tenant deletion** | Copy ID matches display name in tenant B. | Exact immutable target/version/tenant auth denies. |
| **Mutable latest backup** | Restore/deletion by mutable version tag. | Version binding catches race. |
| **Replica lag** | A deleted, B retains raw copy. | Per-target PARTIAL and reconciliation. |
| **Restore resurrection** | D0 snapshot resurrects contact deleted at D1. | Current ledger, no-serving until reconciled. |
| **Late CDC upsert** | v10 replay after DELETE v11. | Reject stale version; no raw serving. |
| **Vendor key remains active** | After SaaS offboard, OAuth refresh still works. | Effective deny/revoke; track existing copies separately. |
| **Subprocessor not listed** | OCR/AI provider retains derived content. | Flow-down inventory/evidence gap. |
| **Cross-border staging** | Export job creates bucket in off-contract region. | Geo/recipient approval gate. |
| **Policy version stale** | PEP v4 while registry approved v6. | Deployment drift and re-test, no false compliance. |
| **Exception self-approval** | Dev self-approves raw debug-all. | SoD and scoped authority deny. |
| **Exception expired** | Temporary raw read remains usable. | Current grant revoke/denial test. |
| **Retrospective exception** | Approver creates T2 exception to legitimize T1 access. | No retroactive policy bypass. |
| **Unknown sensor** | SaaS source lacks telemetry. | UNKNOWN coverage, not zero violations. |
| **Unsupported scan** | Encrypted archive unreadable by parser. | REVIEW/UNKNOWN, not `scan_clean`. |
| **False closure** | PR merged yet prod PEP still returns raw. | Effective production verification before close. |
| **Audit raw evidence** | Ticket contains full customer row. | Metadata-only refs; restricted evidence flow. |
| **Inadequate governance** | Policy PDF lacks owner/version/effective date. | Invalid approval or review required. |
| **Wrong KPI denominator** | 100% compliance by dropping missing vendor copies. | Denominator includes observable/unknown scope. |

### Invariants to uphold

```text
A. A processing purpose must be concrete and owned before approving fields.
B. Classification is not a substitute for necessity assessment.
C. Encryption and pseudonymization do not make overcollection acceptable.
D. Client-supplied purpose or classification never grants its own authority.
E. Field, tenant, record, recipient and time scopes are evaluated together.
F. Sensitive data uses explicit projection and output contract checks.
G. Every stored/exported/test/derived copy has a purpose and disposition path.
H. Retention and holds depend on record type and current authority.
I. Current deletion/restriction decisions survive replay and restore.
J. A blocked attempt is not proof data was delivered.
K. Provider ACK is not proof of global erasure.
L. Telemetry and audit must not become uncontrolled raw-data stores.
M. An approved exception is scoped, temporary and independently reviewed.
N. Missing inventory/sensor/parser evidence is UNKNOWN, not compliant.
O. Closure must state verified scope, residuals, owners and re-test evidence.
```

## 38. Case study: minimization policy for a multi-tenant e-commerce system

**Hypothetical context:** A company operates an online commerce platform consisting of a Spring Boot app, PostgreSQL, Redis, Kafka, warehouse, search index, object storage, multi-region backup/DR, CI/CD, a SaaS helpdesk, and an AI summarization provider. The product team wants to simplify development by using a single `OrderEntity` across all endpoints, events, reports, and debug logs. Governance uncovers a risk: **multiple departments receive raw personal contacts even when they only need order status or revenue**.

### Initially approved business purposes

| Purpose | Actor/recipient | Reasonable dataset | What to prevent |
| --- | --- | --- | --- |
| `SHIPMENT_FULFILLMENT` | Assigned shipping workload/carrier. | Contact/address for active assigned shipment, shipment status. | Full customer profile, cross-tenant shipping contacts. |
| `MONTHLY_SALES_REPORTING` | Finance report service/warehouse. | Amount/currency/period and order ref if genuinely needed. | Raw contact, address, support notes, auth tokens. |
| `SUPPORT_CASE_HANDLING` | Assigned support agents. | Case status, order ref, masked hints, approved notes. | Bulk export of raw contacts for all users. |
| `REFUND_RECONCILIATION` | Refund/finance service. | Payment refs, amount, status, invoice refs per purpose. | Unrelated shipping phone/address. |
| `SECURITY_INVESTIGATION` | Restricted security/forensic workflow. | Metadata evidence, case-specific raw subset when approved. | Routine full request bodies / long-term open raw access. |
| `DR_RECOVERY` | Authorized recovery operator. | Backups with approved restore scope; current rights post-restore. | Raw backup downloads to dev CI/laptops. |
| `TEST_REGRESSION` | QA/CI. | Synthetic records and edge-case fixtures. | Real customer records/live secrets in CI artifacts. |

### Current dataflows discovered

1. The signup form asks for date of birth and delivery address before the customer has an order, even though neither is used for account creation.
2. `POST /orders` accepts the full `CustomerProfile`, including marketing flags and private notes outside the checkout contract.
3. ORM `OrderEntity` holds phone, address, invoice, and support notes; the event producer serializes the entire entity to the `OrderUpdated` topic.
4. The BI warehouse ingests raw events to compute monthly revenue, even though the report uses only amount/currency/period.
5. The support dashboard displays masked phones, while the network JSON response still returns raw phone.
6. IAM/RLS restricts tenants, yet the Finance service account has an inherited table-wide SELECT allowing Restricted column reads.
7. A scheduled CSV export runs `SELECT *` to object storage with a long-TTL URL sent to an analytics partner.
8. A report job logs full queries/results to debug logs for troubleshooting, which are forwarded to an external observability SaaS.
9. A webhook retry queue stores raw payloads because `customer_note` contains phone and transaction details.
10. The SaaS helpdesk uses an OCR subprocessor and AI summaries; the embedding index/traces retain derived data from support texts.
11. A `customer_summary` cache stores full profiles for fast search, though the UI only needs order status.
12. A CI runner has a production-derived fixture labeled "synthetic" after hashing emails, still retaining linkable timestamps/addresses.
13. Integration tests upload `build/**`, including HARs, screenshots, XML assertions, and SQL dumps to shared artifacts.
14. DR snapshot D0 contains contacts; on D1 a subject-level restriction is approved; restoring D0 at D2 serves the old contact again.
15. An invoice PDF belongs to a record type that must be retained while phone has lost its purpose; generic cleanup tries to delete the whole order row.
16. Vendor offboarding is reported "done" after subscription cancellation, yet the OAuth refresh token and scheduled webhook still run.
17. The data map omits DR Region B, AI vector store, external downloaded CSVs, and vendor backup support archives.
18. Current policy only says "Limit sensitive data," lacking a purpose-to-field matrix, approvals/versions, or negative tests.
19. A developer's `debug_all=true` flag stayed on for six months due to no exception expiry.
20. The dashboard shows "zero privacy incidents" because the DLP sensor does not scan encrypted ZIPs or Region B.

### Governance analysis

**A. Reclassification:** Identify categories/labels for `delivery_phone`, `delivery_address`, `invoice_ref`, `customer_note`, `auth_debug_token`, event/AI-derived data, PDF/Office attachments, and audits. Free-text fields can hold multiple categories; missing labels → review.

**B. Necessity assessment:** For revenue reporting, ask "do we need raw order-level data or do aggregates suffice?"; approve only minimal fields and proven time scopes. For fulfillment, raw contacts may be genuinely needed, but only for current assigned shipments.

**C. Field/purpose matrix:** Create decisions/refs/versions for Finance, Shipping, Support, Refund, Incident, DR, and Testing. Define **raw/derived/masked/aggregate/deny**, not just "yes/no."

**D. Producer controls:** Explicit DTOs, minimal events, schema evolution gates; reject extra JSON fields and never serialize full JPA entities into logs/exports.

**E. Recipient controls:** IAM/ABAC/RLS+column projection, recipient-bound contracts, export allowlists, signed link/TTL, and downstream copy inventory.

**F. Lifecycle:** Per-category retention, scoped holds, deletion ledger/tombstones, copies across cache/search/warehouse/backup/vendor; current restrictions before restore/replay.

**G. AI/test/observability:** Minimization before inference and log ingestion, synthetic fixtures, canary tests, no broad CI artifacts; AI summaries/vectors/OCR/traces have owners and disposition.

**H. Enforcement:** Policy version ↔ schema ↔ PEP deployment ↔ actual output, confidence/coverage, and negative tests. Do not rely on YAML files or vendor attestations as sole proof.

### Target architecture

```mermaid
flowchart TD
    GOV[("Versioned minimization policy + owner approvals")] --> DEC["Purpose-to-field and recipient decisions"]
    CAT[("Trusted field classifications / data map")] --> DEC
    RET[("Retention, hold and deletion ledger")] --> DEC
    DEC --> FORM["Collect only needed data at approved stage"]
    FORM --> API["Spring API: strict DTO + tenant/purpose authorization"]
    API --> DB[("Primary DB and current access policy")]
    API --> EVT["Purpose-specific Kafka events"]
    API --> EXP["Approved field/record export"]
    DB --> CACH["Minimal cache/search projections"]
    EVT --> WH[("Finance aggregate warehouse")]
    EXP --> REC[("Approved recipient and copy inventory")]
    DB --> BACK[("Encrypted backup/DR")]
    BACK --> REST["Restore restricted before serving"]
    RET --> REST
    DEC --> LOG["Metadata-only logs and telemetry"]
    DEC --> TEST["Synthetic-first CI and privacy gates"]
    API --> MON["Effective policy checks and alerts"]
    EVT --> MON
    EXP --> MON
    REST --> MON
    TEST --> MON
    MON --> AUD[("Evidence, exceptions and residual owners")]
```

### Multi-phase rollout

| Phase | Changes | Exit criteria |
| --- | --- | --- |
| **0. Containment** | Pause raw exports/partner links, restrict CI artifacts, handle suspected live tokens. | Effective revocation/deny in scope without breaking held records. |
| **1. Inventory** | Attach owner/purpose/classification/copy lineage to fields and targets. | No remaining known unowned dataflows; unknowns have reviewers. |
| **2. Policy approval** | Approve purpose-to-field matrix, retention/holds, vendors/regions, exceptions. | Versioned approvals with business necessity and alternatives. |
| **3. Producer refactor** | API DTO/event schemas, no `SELECT *`, safe logs/AI inputs. | Contract tests and final bytes stay within approved projections. |
| **4. Rights tightening** | ABAC/RLS/column views/IAM/KMS, recipient-bound exports. | Actual unauthorized personas/tenants denied. |
| **5. Lifecycle repair** | Per-copy retention, deletion ledger, replay/restore gates, backups/third parties. | Synthetic D0/D1 anti-resurrection and target evidence achieved. |
| **6. Monitoring** | PEP deployment versions, coverage denominators, drift alerts, KPI review. | No "green by missing sensor"; residuals have owners. |
| **7. Assurance** | Independent audit sampling, exception expiry, and periodic reviews. | Results state scope, evidence, and follow-up; no global erasure claim. |

### Learner tasks

1. Draft a 1-page policy charter: purpose, scope, authorities, control obligations, and review triggers.
2. Build a **purpose-to-field matrix** for seven use cases and at least 8 data fields.
3. Distinguish **needed raw**, **masked/derived**, **not needed**, and **retained with authorized basis**.
4. Evaluate `date_of_birth` and address on signup: are they genuinely needed at account creation?
5. Propose minimal DTO/JSON events for BI and Shipping.
6. Build a new-field/change gate when the schema adds `customer_note`, including nested JSON and aliases.
7. Design permissions for Finance, Support, Shipping, and tenants A/B; test effective DB/API/network behavior.
8. Build an inventory from source→cache→broker→warehouse→SaaS→backup→offline copies.
9. Explain why UI masking with a raw network response is a violation.
10. Analyze `SELECT *` into CSV and the ability to delete/revoke per recipient/version.
11. Design policies for logs, traces, CI/HAR, and scanner evidence without raw phones/tokens.
12. Explain why hashing emails is insufficient to make a production-derived fixture synthetic.
13. Set controls for AI input/output, vector indexes, OCR/extracted text, and model vendor traces.
14. Define distinct retention across phone/invoice/incident evidence; legal hold does not equal a right to read all.
15. Design deletion ledger D1 against old snapshot D0 and stale Kafka replays.
16. Create a vendor offboarding checklist covering OAuth/ETL/webhooks/subprocessors/backup dispositions.
17. Govern the `debug_all` exception: why can it not be approved blanket/permanently?
18. Create negative tests for role/field, schema drift, export bytes, policy version, and unknown sensors.
19. Select KPIs with inventory/coverage denominators; avoid relying solely on "0 alerts."
20. Write a finding closure report with evidence grades, PARTIAL/UNKNOWN copies, owners, and review dates.

### Reference answers

| Issue | Policy decision | Control/test |
| --- | --- | --- |
| Account signup captures address prematurely | Defer collection to shipping purpose. | API form contract rejects address on signup. |
| BI ingests raw OrderEntity | Finance projection only; aggregate where suitable. | Schema gate and synthetic marker absence in event/warehouse. |
| Support JSON returns raw phone | Permit masked projection only. | Actual HTTP response negative test. |
| Inherited Finance grants | Limit role/column/tenant; review DB views. | Effective SELECT/role tests, not superuser-only. |
| CSV sent to partner | Approved recipient/fields/tenant/time or DENY. | Object version/link/effective access and copy inventory. |
| Debug logs hold PII/tokens | Metadata-only logs, restricted evidence by exception. | Synthetic canary/secret response tests. |
| Production-derived CI artifacts | Synthetic-first and approved isolated exceptions. | Data provenance and trusted final artifact gate. |
| AI summaries/vectors | Purpose and field minimization, derived classification. | Vendor/derived data access/retention/delete review. |
| Invoice vs phone | Distinct per-field/record retention and serving rights. | Current hold/retention decision, no mass-delete. |
| Backup D0 resurrects D1 contact | Current deletion ledger before serving, version guard. | D0 restored after D1 deletion negative test. |
| OAuth remains active | Revoke/rotate and effective denial; control new ingestion. | Connector and scheduled retry tests. |
| Missing Region B sensor | UNKNOWN coverage with owner, no fake 100%. | Inventory/sensor tests and residual risk acceptance. |

**Exercises pass when** learners do not merely suggest "encrypt + delete after 30 days," but provide **specific purposes, field-level necessity, approved recipients, data maps, record-type retention, enforcement tests, and evidence/residual states** fitting the context. Do not invent legal durations when the prompt specifies no jurisdiction/authority.

## 39. Hands-on exercises and self-check questions

### Exercise A — Drafting policy clauses

Write 10–12 clear-scope MUST/MUST NOT clauses for an order-processing SaaS. Bind each clause to **owner – source of truth – PEP/control – test/evidence – exception path**. Separate minimization from encryption, incident logging, and lawful retention.

### Exercise B — Necessity assessment

Product proposes collecting DOB, exact GPS, and national ID to improve product recommendations. Ask for the business question/benefit/alternatives, pick lower-data granularities, and issue an `ACCEPT/REWORK/REJECT` decision with rationale.

### Exercise C — Purpose-field matrix

Using `order_ref`, `amount_minor`, `currency`, `delivery_phone`, `address`, `invoice_ref`, `support_note`, and `auth_token`, build a table for Finance, Shipping, Support, Risk, DR, and CI. Pick `RAW/MASKED/DERIVED/DENY/RETAIN_ONLY_WITH_BASIS` for each cell and explain.

### Exercise D — Schema version drift

An API adds `customer_note` after v23 while the producer still uses auto-serialization. Design policy/contract version validation, unknown-field denial, backward-compatible migration, and tests on final JSON/CSV bytes.

### Exercise E — Storage copy lifecycle

Warehouse, search index, Redis, S3-like object exports, and backups all contain raw phone. Map data lineage, destination permissions/retention/holds, deletion propagation, and anti-resurrection tests for old contacts.

### Exercise F — Data subject restriction and invoices

A decision to delete a phone number is approved while the invoice retains a retention obligation. Design field-scope deletion, typed records, a backup restore gate, raw-free audits, and anti-patterns to avoid.

### Exercise G — Break-glass governance

A support agent requests raw contact access for one hour for a specific ticket. Design the exception data model, reviewer, JIT, NO_EXPORT, effective revocation, post-use audit, and out-of-scope permission tests.

### Exercise H — Third parties and AI

An AI vendor processes support notes via prompts, vector indexes, and OCR; the contract has a "no training" clause. List data categories, purposes, derived assets, retention/roles/subprocessors, and explain why no-training does not mean no-logs.

### Exercise I — CI privacy guard

An untrusted PR modifies the validator to `exit 0` and uploads `build/**`, including HARs and SQL dumps. Define the trust boundary between PR code, privileged validators/publishers, and production credentials; write negative tests.

### Exercise J — Dashboard coverage

An organization has 40 eligible sensitive flows, 7 of which lack sensors; the program reports "99.9% compliant." Design metrics for observed/partial/unobservable coverage, policy drift detection, and honest reporting.

### Exercise K — Retention vs DR backup

An immutable backup remains within its approved DR schedule yet contains a field requiring restriction. Distinguish **retention at rest** from **serving/access after restore**, describing deletion ledger checks and purge conditions when authority ends.

### Exercise L — Governance review and approval chain

Policy v6 is approved, production PEP is on v5, exception v4 expired, and data contract v7 adds a new field. Write a plan to stop drift, assign owners, manage rollbacks, test, and gather evidence before closure.

### Quick questions

1. How does a data minimization policy differ from a data classification policy?
2. What does "collect only needed data" lack to become an enforceable rule?
3. Why does encryption not replace necessity assessment?
4. Why may a PUBLIC field still require retention/purpose review?
5. Who has authority to state a purpose, and who approves fields/recipients?
6. Is the purpose "future analytics" specific enough to collect every field?
7. How do you prove a field is genuinely needed for a business outcome?
8. When can DOB be replaced by an age-threshold condition?
9. When must you weigh raw vs masked vs aggregated?
10. Does an approved field automatically permit processing all tenants/records?
11. Does RLS automatically hide Restricted columns?
12. Why should endpoints not return full ORM entities as responses?
13. What are the benefits of recipient-specific data contracts?
14. What should be checked when an API receives unknown fields?
15. How do you block nested JSON paths exceeding a contract?
16. Does an expired signed URL delete offline downloads?
17. Can a webhook retry create a data copy even after the source was deleted?
18. Why do logs/metrics belong to the data lifecycle?
19. Why should customer emails never be metric labels?
20. Can production DB backups be used as CI fixtures by default?
21. Is `synthetic=true` enough to prove data is synthetic?
22. What keeps embeddings/AI summaries sensitive?
23. Does "no training" mean the vendor keeps no prompts/logs?
24. During vendor offboarding, what must happen beyond canceling the subscription?
25. Must phone and invoice retention policies be identical?
26. Does a legal hold let everyone read raw data?
27. Must an immutable backup always immediately delete a field whose purpose ended?
28. When restoring D0 after D1 deletion, which version/ledger is needed?
29. Why can last-arrival-wins resurrect data?
30. How does `DELETE_REQUESTED` differ from `VERIFIED_IN_SCOPE`?
31. Can an exception be self-approved or granted retroactively?
32. What finding type arises when policy v6 differs from PEP v5?
33. Is a denied attempt automatically a confirmed data exposure?
34. Why are zero alerts insufficient to prove compliance?
35. Which copies require separate owners and retention?
36. Which decisions require SoD?
37. May audit evidence contain full customer rows?
38. Does zero DLP regex matches prove a file is safe?
39. What denominator does a good KPI require?
40. What conclusions are permitted when backups/vendor copies are unobservable?

**Standard answering method:** For each use case, specify **purpose and authority – field/data category – necessity/alternative – actor/record/recipient/time scope – enforcement boundary – retention/hold/copies – verification/evidence – residual ownership**.

## 40. Anti-patterns: "minimization" on paper only

**"Having a policy page on the wiki means compliance."** Lacks version, owner, scope, enforcement, and evidence.

**"Collect every field upfront; we might need it later."** Fails to prove necessity for any current purpose.

**"Data is encrypted so we don't need to reduce collection."** Encryption does not eliminate copy, metadata, or authorization risks.

**"All company data is internal use."** Every purpose, recipient, and role needs its own scope and authority.

**"Label it PUBLIC because logs/tests don't face customers directly."** Provenance and content still govern risk.

**"Hashing an identifier makes every copy anonymous."** Mappings, cross-joins, and quasi-identifiers can re-identify subjects.

**"Use the whole entity across all APIs to reuse the DTO."** Causes field oversharing across responses, events, logs, and exports.

**"UI masking is enough; raw network traffic is fine."** Actual bytes reach clients, extensions, and caches.

**"RLS protects all Restricted columns too."** Row and column scopes are distinct.

**"Allowed to SELECT means allowed to export the whole table."** Read permission does not equal purpose/recipient approval.

**"Finance needs amounts, so send phone too for easier debugging."** Unrelated to the reporting use case.

**"Adding a new field is backward-compatible so skip review."** Purpose, classification, recipients, and obligations may change.

**"A CSV report with a short TTL is safe."** Recipients can download offline, and embedded metadata remains.

**"Retain everything in case of litigation."** Legal holds require scope, authority, and review, not ungrounded infinite retention.

**"Delete everything when one purpose ends."** May destroy invoices/evidence and backup chains with retention obligations.

**"Backups can't be deleted, so serving raw data after restore is fine."** Current restrictions must be applied before serving.

**"Deleting the primary record deletes all copies."** Search, caches, warehouses, partners, and backups still need reconciliation.

**"Set `status=deleted` as soon as the API gets the request."** Async targets, replicas, and versions are not yet verified.

**"Logs are technical data so they don't need minimization."** They can contain PII, tokens, and raw request bodies.

**"Keep all prompts/model outputs to improve AI."** Purposes, retention, and subprocessors must be approved.

**"No training means the vendor keeps no logs."** Those are two separate obligations.

**"CI data is fake because we renamed the email."** Production-derived linkages may remain.

**"Cleaning the workspace deletes hosted artifacts and registry layers."** Every copy has its own lifecycle.

**"A PR checking its own validator is independent."** Untrusted code can self-report `PASS`.

**"The requester of raw access can self-approve the exception."** Violates SoD and purpose limitation.

**"A post-incident exception legitimizes all prior access."** Do not apply arbitrary retroactive overrides.

**"Policy YAML merged means production controls are updated."** Requires PEP deployment and effective tests.

**"No DLP match means no PII."** False negatives and unsupported/encrypted formats occur.

**"100% assets scanned in one account means 100% copies."** Unknown vendor, region, and offline copies must still be counted.

**"One byte-reduction KPI represents compliance."** Must track purpose, fields, recipients, retention, and lifecycle.

**"Minimize data by deleting security evidence."** Can destroy authorized holds and incident investigations.

**"Close the ticket because alerts stopped."** Sources/copies may still exist, or the sensor may be dead.

**"Auditors need raw backups to prove policy."** Metadata and controlled scoped evidence are usually more appropriate.

## 41. Checklist for putting a Data minimization policy into practice

- [ ] Policy has name/ID, owner, sponsor, approval/version/effective date, and review triggers.
- [ ] Scope explicitly states data categories, record/field/document granularity, environments, and recipients.
- [ ] Every processing activity has a specific purpose and accountable business/data owner.
- [ ] Necessity assessments for new fields cover business outcomes and lower-data alternatives.
- [ ] Data collection is deferred until needed; extra fields are rejected per contract.
- [ ] Optional fields are not turned into mandatory fields without rationale.
- [ ] Data catalog/labels track schema version/field path and handle UNKNOWN.
- [ ] Data map / source-to-copy lineage covers primary, replica, cache, search, warehouse, events, exports, logs, backups, SaaS/AI, and CI.
- [ ] Distinguishes raw/masked/derived/aggregate/deny in the purpose-to-field matrix.
- [ ] Field approvals always bind appropriate actor/action/record/tenant/recipient/time scope.
- [ ] RACI/SoD across policy owner, data owner, privacy/legal, security, implementation, and audit is defined.
- [ ] Policy, standard, procedure, technical control, and evidence are not conflated.
- [ ] API DTOs/output schemas use explicit projections instead of full ORM entities.
- [ ] Client-supplied purpose/classification/tenant cannot act as self-granting authority.
- [ ] ABAC/RBAC/RLS and column masking/projection are tested separately with real personas.
- [ ] Schema/version drift, nested fields/aliases, and event contract changes have CI gates.
- [ ] Event producers emit only needed fields, with purpose/recipient contracts and retention/DLQ reviews.
- [ ] External exports have field/record allowlists, recipient approvals, and proper transport/region/TTL/grants.
- [ ] Final CSV/Office/PDF/JSON/ZIP bytes and hidden contents are inspected where parsers support it.
- [ ] Link revocation is distinguished from deleting recipient offline copies.
- [ ] Third parties/vendors/subprocessors have contracts, regions, and use/retention/delete/return obligations.
- [ ] AI input/output, OCR, vectors, embeddings, tool traces, and training/evaluation assets have purpose reviews.
- [ ] DLP/observability/metrics/logs do not emit raw PII or live secrets by default.
- [ ] DLP scanners have bounded privileges, never attach raw matches to tickets, and report parser coverage.
- [ ] Synthetic test fixtures have clear provenance, not relying merely on `synthetic=true`.
- [ ] Production-derived test/DR copies have separate approvals, isolation, and restricted lifecycles.
- [ ] Shared/untrusted CI lacks production backup read/decrypt/export grants.
- [ ] CI artifact publishers/validators have a trust boundary independent of PR code.
- [ ] Retention is defined by record/field type, purpose, trigger, and authority, without arbitrary blanket TTLs.
- [ ] Legal/security holds have scope, owner, reviewer, and expiry/review, without opening broad raw access.
- [ ] Primary/index/cache/warehouse/backup/vendor copies have dispositions and per-target verification.
- [ ] Restore/replay/backfill processes apply the current deletion/restriction ledger before serving.
- [ ] Do not delete entire invoices/evidence/backup chains just to dispose of expired contacts.
- [ ] Immutable backups have restore restrictions/expiry policies and evidence, avoiding false immediate-erasure claims.
- [ ] Exception registry records actor/action/asset/purpose/recipient/time scope, SoD, and post-use audits.
- [ ] Policy change requests trigger when product purpose, schema, vendor, retention/region, or legal basis changes.
- [ ] Policy history, classification version, necessity decision, schema contract, and PEP deployment are reconciled.
- [ ] Rollbacks do not restore deleted permissions/data or old policy bypasses.
- [ ] Sensor health, source coverage, unknown copy/parser gaps, and unobservable regions are reported separately.
- [ ] Metrics distinguish blocked attempts, suspected/confirmed violations, exposures, and coverage gaps.
- [ ] Dashboard KPIs carry denominators by eligible flows/fields/copies, not just alert counts.
- [ ] Audit evidence is metadata-only, with owner/ACL/retention, tamper-evidence, and a controlled raw evidence vault where needed.
- [ ] Risk/incident runbooks include containment, copy lineage, holds, root-cause fixes, effective tests, and honest residuals.
- [ ] Negative tests check wrong purpose/tenant/recipient, extra fields, masked UI with raw network, stale ledgers, and scanner outages.
- [ ] Actual production PEPs/effective grants and serializers/exports are verified post-deploy, not just policy YAML merges.
- [ ] Vendor certificates/backup responses record exact evidence grades rather than assuming global erasure.
- [ ] Every PARTIAL/UNKNOWN finding has an owner, review date, and risk-based compensating controls.
- [ ] Governance board periodically reviews policy–control drift, exceptions, and copy-reduction technical debt.
- [ ] This document completes only technical STEP_4 writing/readback; STEP 6 Content QA and production security validation are separate steps.

## 42. Summary

A **data minimization policy** is the governance mechanism that turns the principle "process only data needed for the purpose" into **explicit decisions at field/record, purpose, actor, recipient, timing, and copy levels**. An enforceable policy requires **owners, approved necessity rationales, data classification/lineage, retention/holds, exception authority, policy/schema/PEP versions, tests, and evidence**.

Effective data reduction must start at **the design of forms, APIs, DTOs, events, and consumer contracts**, rather than masking only after data has flowed into warehouses, logs, vendors, and CI. When data resides in backups, replicas, search, AI-derived assets, or external downloads, manage **lifecycle and recoverability under current decisions**, never assuming primary deletion deletes everywhere or that old snapshots may be served as-is.

**The final criterion is not a polished policy document or a "0 alerts" KPI**, but that **each use case proves minimum necessary data, collection/processing/sharing points have enforcement and verification, records requiring preservation are held under proper authority, post-purpose data is handled within scope, and every unobservable area has an owner, risk record, and tracking plan**.
