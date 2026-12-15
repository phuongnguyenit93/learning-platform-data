# Data sharing agreement: Data sharing agreements under the minimization principle

A customer support platform wants to send order error data to an analytics service provider. The engineering team plans to export the entire `orders` table to CSV, including email, shipping address, payment history, notes, and error codes, so "the partner can pick the fields they need." However, the legal team confirms that the partner only needs **the incident ID, error category, service version, and a few technical attributes** to diagnose issues. Signing a document stating only "both parties shall keep data confidential" without specifying exact scope still allows the system to overshare information.

A **Data sharing agreement (DSA)** is how parties **document and bind the purpose, data, recipients, operations, safeguards, lifecycle, and responsibilities** when data is transferred or made available to another party. In **sharing minimization** practice, a DSA must help answer: *what data actually needs to be shared, why, with whom, for how long, what may be done with it, and how must it be handled when the purpose ends?*

This lesson belongs to the **Sharing Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's scope is designing classification and data minimization policies from inventory, sensitivity labels, sharing purpose and scope through masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Explain the role of a DSA and distinguish it from **NDAs, DPAs, service contracts, technical data contracts, and cross-border data transfer tools** where relevant.
- Establish a **purpose–field–recipient matrix** to share only genuinely necessary data.
- Design clauses covering scope, roles, authorization, safeguards, onward sharing, incidents, audits, retention, deletion, return, and termination.
- Translate DSA content into **technical enforcement points** across APIs, exports, ETL, object storage, events, analytics, and AI/RAG.
- Handle changes in purpose, new recipients, expired contracts, vendor region changes, or uncontrolled downstream copies.
- Evaluate sharing evidence and compliance tests to avoid the "valid contract, wrong data scope" failure mode.

> **Note:** This content is for educational and control-design purposes, not legal advice replacing qualified counsel. Party roles, notification duties, processing bases, cross-border transfers, contractual mechanisms, and retention periods must be confirmed by jurisdiction, industry, data type, and actual relationships. Do not assume one DSA template satisfies all obligations.

## 1. Why does sharing minimization require a clear agreement?

Data sharing is not just clicking Export or issuing a link. Once data leaves its source environment, an organization may lose direct control over copies, who can access them, tools ingesting the data, how it is combined, and when it is deleted.

For example, a CSV file can be:

1. Generated from the source database.
2. Temporarily stored on the service's disk.
3. Uploaded to object storage for handoff.
4. Sent via a download link to a vendor.
5. Loaded into the vendor's analytics system, warehouse, or notebooks.
6. Exported into reports or sent to a subprocessor.
7. Backed up or retained in logs, queues, and caches.
8. Retained after the contract ends.

**A DSA must clarify and restrict these intended activities**, while assigning responsibility for residual risks. A DSA without technical controls does not guarantee compliance in practice.

### 1.1. DSA in data governance

An effective agreement links these layers:

| Layer | Question to answer | Corresponding trace |
|---|---|---|
| **Business** | Why must data be shared, and what outcome is needed? | Purpose approval and data owner decision |
| **Data** | Which categories, fields, records, granularity, and labels? | Data inventory, classification, field scope |
| **Relationship** | Who are the sender, recipient, and what are their roles/duties? | Roles/contract, contact points |
| **Operation scope** | May it be read, aggregated, modified, inferred from, exported, or shared onward? | Operations matrix and processing limits |
| **Security** | Who accesses it, and via what transmission/storage channels? | Access policy, encryption, DLP, audit |
| **Lifecycle** | Until when is it kept, returned, deleted, and how are backups handled? | Retention policy, deletion evidence |
| **Assurance** | Where are compliance evidence and drift controls? | Reviews, tests, audits, incident workflow |

The key point is that **the agreement must describe the actual data**, rather than using overly broad phrasing like "all data necessary to provide the service."

## 2. Distinguishing DSA, DPA, NDA, and data contracts

Legal naming is not uniform across all organizations and jurisdictions. Read the **content, roles, and applicability conditions** rather than treating a document title as compliance proof.

| Document / mechanism | Primary function | Limitations to understand |
|---|---|---|
| **Data sharing agreement (DSA)** | Describes conditions and responsibilities when one party provides/shares data with another | Does not itself create a lawful basis or replace statutory requirements |
| **Data processing agreement (DPA)** | Governs one party processing data on behalf of another under a specific legal relationship | Not every sharing relationship is a processor-on-instructions relationship |
| **Non-disclosure agreement (NDA)** | Imposes confidentiality obligations | Usually lacks detail on purpose, field sets, retention, data subjects, or onward processing |
| **Service agreement / MSA / SOW** | Defines services, commercial liability, delivery scope | Must be cross-checked against data schedules and operational reality |
| **Technical data contract** | Defines schema, types, quality, producer–consumer rules, and changes | Does not replace approval of purpose, obligations, and sharing conditions |
| **Cross-border transfer agreements/tools** | Satisfies certain transfer requirements in relevant jurisdictions, if applicable | Cannot conclude which tool is needed before identifying laws, recipients, and data flows |
| **Internal sharing policy** | Organizational principles, authority, and general controls | Does not itself specify which fields move in each specific flow |

An organization may place DSA content inside **a contract appendix**, a DPA with a data schedule, or a coordinated set of documents. Four separate documents are not mandatory, but **the substantive obligations must be fully defined**.

### 2.1. A DSA is not a "license to use data for any purpose"

Even when two companies sign a DSA, processing must still satisfy applicable legal, policy, and contractual conditions. A party cannot grant rights beyond those it actually possesses. Specifically:

- Technical access to a database does not imply legal authority to share.
- `INTERNAL` or `CONFIDENTIAL` labels only express protection requirements; they do not permit arbitrary transfers.
- Signing an NDA only establishes secrecy duties; it does not explain which data needs sharing.
- A recipient saying "we won't publish it" does not resolve new purposes, further copying, or retention.
- Applying masking does not make an unapproved purpose permissible.

## 3. When is a DSA or equivalent sharing assessment needed?

A sharing assessment process is needed in both **internal** and **external** contexts, scaled to risk and obligations. Document formats may vary.

| Scenario | What to examine? |
|---|---|
| Sending customer data to a support vendor | Purpose, recipient role, needed fields, storage location, subprocessors, retention, deletion |
| Sharing between two group companies | Legal relationship, each party's purpose, rights mechanisms, obligations, and data flow |
| Partner API integration | Field-level scope, authentication, API call purpose, quotas, and audit |
| Internal sharing between support and analytics teams | Purpose change, minimal dataset, permissions, and usage period |
| Uploading a dataset to a third-party AI tool | Input conditions, inference purpose, prompt/output retention, training, recipients, and deletion |
| Publishing open data | Verify publication rights, remove sensitive content, inference risk, usage limits if any |
| Sharing data for research | Assess purpose, granularity, recipients, processing conditions, and published outputs |
| Granting access to a vendor-operated dashboard | Provider may process/receive telemetry and copies even without CSV files |

Do not create a heavyweight DSA for every internal technical event, yet maintain **proportionate approval and control mechanisms**. Conversely, a continuous feed containing sensitive data requires stronger controls than a validated public aggregate.

### 3.1. One-time sharing vs. continuous sharing feeds

**One-time transfer:** requires dataset, version, recipients, download expiration date, and post-receipt processing conditions.

**Recurring feed/API:** additionally requires schema versioning, frequency, rate limits, policy updates, scope creep controls, token revocation, and handling when a recipient continues syncing data outside purpose. A DSA signed once does not automatically cover new API fields introduced in later versions.

## 4. Start from purpose, not from available database tables

Sharing minimization requires asking: **what job must the recipient perform, and what is the smallest set of fields enabling them to do it?**

A request to "send the entire orders table to analyze errors" must be translated into a concrete specification, e.g.:

- **Desired outcome:** identify causes of payment errors by application version.
- **Needed data:** transaction type, error code category, appropriately rounded timestamp, service version, safe correlation reference.
- **Not needed:** name, email, shipping address, notes content, payment tokens, unrelated customer fields.
- **Recipient:** approved partner engineering group, not all recipient employees.
- **Duration:** for an investigation with an explicit end date and separate retention.
- **Output:** error/summary report; no redistribution of raw records.

### 4.1. Purpose–field–recipient matrix

| Purpose | Data to share | Do not share by default | Recipient | Operations considered |
|---|---|---|---|---|
| Diagnose payment errors | Error code, service version, non-credential transaction reference, time window | Email, address, payment token, order contents | Partner engineering team | Read, analyze per incident |
| Send order notifications | Selected contact channel, required notice content | Purchase history, notes, identity documents | Notification provider | Send; retain within approved scope |
| Monthly order count report | Month, reduced-granularity region, counts | Customer lists, raw transactions | BI provider | Aggregate/display |
| Handle assigned tickets | Ticket ID, relevant description, data-reduced files | All other tickets and credentials | Assigned support vendor | View/update per case |
| Audit an event | Actor reference, asset, action, decision, policy version | Full customer payloads | Authorized audit team | Read audit metadata |
| Product trend research | Risk-assessed group metrics | Identifying datasets if unneeded | Approved research team | Aggregate and report findings |

Each row must be tied to **a purpose ID, data owner, classification, approval conditions, and policy version**; do not merely draw a table and leave engineering to implement differently.

### 4.2. "Minimal" must examine multiple dimensions

- **Field:** which columns or attributes?
- **Record:** all customers or only relevant cases?
- **Precision:** exact timestamp or only week/month?
- **Frequency:** event-driven streaming or periodic aggregated reports?
- **Time window:** one investigation period or multiple years of data?
- **Identity:** individual IDs or only group figures?
- **Operation:** view-only, aggregate, update, export, or model training?
- **Destination:** only designated system/tenant/region, or onward transfers?
- **Duration:** how long does the recipient retain access and copies?

An agreement stating only "share relevant data" without defining **relevant** still permits hard-to-audit scope expansion.

## 5. Pre-sharing assessment: mandatory questions before signing

Complete the questionnaire in sequence to avoid signing first and assessing later.

### 5.1. Is sharing raw data necessary?

Consider options in order of decreasing data exposure:

1. **Do not share** if the objective can be achieved without providing data.
2. Send **processing results computed at source** instead of raw inputs.
3. Send **aggregated or reduced-granularity** reports.
4. Send **redacted or tokenized** versions with re-identification risk assessed.
5. Grant **task-, record-, and field-scoped API access** instead of static exports.
6. Share necessary detailed data only when lower-data options are insufficient.

An API is not automatically safer than a CSV; an API returning `SELECT *` without field/record limits can still be harmful. What matters is **scope and enforceability**, not the technology name.

### 5.2. Who is the recipient, and what is their role?

Record the exact **legal entity, department, or workload**, not just a contact person's name. Also identify data controller/processor roles under applicable legal frameworks if relevant, and each party's responsibilities for data requests, incidents, protection, and deletion.

For example:

- The sender determines the purpose and minimal fields.
- The recipient performs services within the agreed scope and conditions.
- Parties may carry different legal responsibilities depending on the actual relationship.
- If the recipient determines its own purposes, reassess roles and processing bases rather than assuming they are merely a processor acting on instructions.

**Do not assign legal roles based on labels like "vendor" or "partner"**; determine them based on who decides purposes and means of processing and applicable regulations.

### 5.3. Where can data travel?

Identify:

- Processing/storage locations and systems.
- Transmission paths and endpoints, cloud regions, tenants, backup regions.
- Subprocessors, support providers, or sub-recipients.
- Potential cross-border data transfers and related conditions.
- Export flows, support access, logging, monitoring, and disaster recovery.

A system "stored in region X" may still allow support staff or subprocessors in another region to access it. Assess the **actual data flow**, not just the primary storage location label.

## 6. Core clauses of a Data sharing agreement

No single DSA fits every relationship. However, a verifiable agreement typically needs to cover the categories below.

| Clause group | Content to define | Risk if omitted |
|---|---|---|
| **Parties and roles** | Legal names, sender/recipient, representatives, functions, and responsibilities | Unclear who decides and who handles incidents |
| **Purpose** | Specific purpose, expected outcome, permitted operations | Data used for secondary purposes |
| **Data scope** | Datasets, fields, categories, classification, record scope | Recipient collects entire tables |
| **Data subjects** | Subject groups/sources where appropriate | Impact cannot be properly assessed |
| **Processing conditions** | Responsibility for establishing valid legal/contractual conditions | Contract signed without valid sharing conditions |
| **Recipients and access** | Groups, roles, workloads, provisioning, authentication | Overbroad permissions, out-of-task internal sharing |
| **Usage restrictions** | Prohibitions on off-purpose use, out-of-scope joining, unapproved profiling/training | Function creep |
| **Onward sharing/subprocessors** | Approval conditions, list, flow-down obligations | Data reaches uncontrolled parties |
| **Security** | Encryption, key management, least privilege, environments, logging, hardening | Paper controls insufficient |
| **Data quality/rectification** | Responsibility for accuracy, updates, corrections, and retraction | Inaccurate copies continue in use |
| **Retention and deletion** | Retention milestones, backups, return/delete, termination verification | Copies outlive the contract |
| **Incidents** | Contacts, joint investigation, initial details, timelines per applicable conditions | Delayed detection or inconsistent handling |
| **Data requests** | Workflow for access/rectification/deletion/restriction requests if applicable | Sender and recipient fail to coordinate |
| **Audit and evidence** | Metadata logs, reviews, audit rights, remediation | Unable to prove enforcement |
| **Changes/termination** | How to add fields, change endpoints, vendors, purposes, termination | Silent scope expansion |
| **Liability and disputes** | Clauses aligned with contract and law | Unclear breach remediation mechanism |

Not every clause must be drafted standalone: some may reference an existing security policy or executed DPA. However, **references must identify version, scope, and order of precedence if documents conflict**.

### 6.1. Purpose and non-reuse clause

State that data may be used **solely for the described purpose**, conditions for introducing a new purpose, and prohibitions on reuse for advertising, model training, or building other products without separate authorization and fulfillment of applicable conditions.

Avoid broad wording like "research and improvement of all current/future services" that lets recipients expand processing unilaterally.

### 6.2. Onward sharing clause

The recipient may use cloud providers, ticketing systems, processing partners, or other support teams. The agreement must specify:

- Circumstances where third parties may be used.
- Whether prior notice, prior approval, or another agreed governance mechanism is required.
- How security, purpose, scope, retention, and deletion obligations flow down.
- How recipient lists are updated and changes handled.
- Who bears responsibility if a subprocessor breaches obligations.
- When moving to a new location/region triggers re-assessment.

Do not treat hosting data inside one cloud tenant as absolute proof against onward transfers; check support workflows, backups, observability, and authorized parties.

### 6.3. Incident and notification clause

An agreement may specify contacts and mechanisms for **prompt notification within party-agreed timelines**, minimum content for coordination, follow-up updates, and evidence preservation. However, **do not prescribe a single mandatory statutory deadline** for all jurisdictions or all relationships.

Distinguish between **contractual notification conditions between the two parties** and **statutory notification duties to regulators/data subjects under applicable law**. The latter must be verified by authorized legal roles.

## 7. A DSA must specify concrete data: data schedule

A *data schedule* is the direct bridge between the contract and technical controls. It should be defined **per flow**, rather than lumping all data into one paragraph.

Illustrative example for an error diagnostics vendor:

| Element | Considered value |
|---|---|
| Flow | `PAYMENT_FAILURE_DIAGNOSIS` |
| Sender | Orders platform |
| Recipient | Approved technical vendor |
| Purpose | Analyze causes of payment errors in a release |
| Source label | Contains CONFIDENTIAL data; exported dataset must be assessed separately |
| Record scope | Failed transactions only within the approved time window |
| Field allowlist | error_code, service_version, failure_category, time_bucket, approved_reference |
| Field denylist | customer_email, shipping_address, free_text_notes, payment_credentials |
| Transform | Round timestamps, use non-credential references, group where appropriate |
| Operations | Read, aggregate, produce diagnosis |
| Prohibited | Marketing, joining to customer identities, out-of-scope AI training, unapproved onward sharing |
| Destination | Verified vendor tenant and endpoint |
| Access | Assigned engineering group, least privilege |
| Retention | Per approved purpose and policy, with defined milestones |
| Deletion | Handle received originals, staging, outputs, caches, backups per agreement |
| Evidence | Export ID, policy version, record count, schema check, processing confirmation |

From the data schedule, engineering can derive **projections and validation schemas**. If the DSA specifies scope as `error_code` and `time_bucket`, a job exporting `customer_email` must be detected as **out of agreement**, not a "minor extra field."

### 7.1. Originals and derived copies

If sharing a scanned document so the recipient can extract a single error code, consider **extracting at the source** and sending the result rather than the entire scan. If files must still be shared, clauses must cover OCR text, thumbnails, transcripts, indexes, embeddings, translations, and derived reports.

An image with visual masking that still retains an underlying text layer is not safely redacted. Likewise, a vector embedding is **not inherently** anonymous and still requires assessment prior to sharing.

## 8. Data flows and enforcement points

~~~mermaid
flowchart LR
    A["Labeled source database"] --> B["Purpose and DSA registry"]
    A --> C["Export/query service"]
    B --> C
    C --> D["Record + field projection"]
    D --> E["Mask/aggregate/validate schema"]
    E --> F{"Recipient + scope + approval valid?"}
    F -- "No" --> G["DENY + audit metadata"]
    F -- "Yes" --> H["Secure channel"]
    H --> I["Vendor landing zone"]
    I --> J["Approved processing job"]
    J --> K["Derived output per purpose"]
    I -. "Buffer / backup" .-> L["Inventoried copies"]
    J -. "Log / queue" .-> L
    K --> M["Retention / delete / return"]
    L --> M
    M --> N["Evidence and reconciliation"]
~~~

**Enforcement gates** must sit before data exits the trust domain. A DSA registry can look up contract IDs, purposes, recipients, policy versions, field allowlists, validity periods, and approval status. However, a registry storing `APPROVED` does not itself prove processing is lawful; verify evidence and authority.

### 8.1. When must checks happen at the source?

An internal API with permission to read an entire table does not mean every caller may receive every field. Projection should occur **before serialization/export**, and record filters must bind to verified tenant, case, timeframe, and purpose.

Do not rely on "exporting the full file and asking the vendor to delete unneeded columns." The data already left the control domain before scope reduction.

### 8.2. Transport channels do not solve scope

TLS, SFTP, VPNs, signed URLs, private links, and file encryption protect **the transmission channel**, but do not prove data was shared within purpose. A signed URL can still be forwarded, logged, or issued with an excessively long lifetime. Combine:

- Short-lived links bound to identity where supported by the platform.
- Destination authorization, restricting downloads/bulk exports.
- DLP and schema validation prior to release.
- Limits on copy counts and storage locations.
- Key management, permission revocation, download audits, and expiry.
- Deletion policies at the destination, not just link expiry at the source.

**Link expiry does not mean a file already downloaded by the recipient is automatically deleted.**

## 9. Sample DSA clauses for a specific flow

These are **educational business-text illustrations**, not clauses ready for signature without legal review. They use placeholders/reference IDs rather than asserting universal obligations.

### 9.1. Purpose and usage limits

> The Recipient shall use data under **Data Schedule DS-001** solely to analyze payment errors listed under **Purpose PAY_FAIL_DIAGNOSIS**, within the record, field, timeframe, and operation scope of the approved version. Any other purpose, linking with out-of-scope identifying data, or use for model training must be separately evaluated and approved under applicable conditions.

### 9.2. Minimal dataset definition

> Transferred data consists exclusively of fields in the allowlist of Data Schedule DS-001. The Sender is responsible for implementing schema checks at the export point. If the Recipient discovers data exceeding scope, both parties shall coordinate to restrict use, identify the source, and remediate per the agreed workflow rather than using such data for a new purpose.

### 9.3. Access and onward sharing

> The Recipient shall grant access only to personnel or workloads with duties under the purpose, with appropriate authentication, authorization, and access logging. Providing data to another party or changing processing locations must follow the approval/onward-sharing mechanism defined in the agreement and applicable legal conditions.

### 9.4. Termination and deletion

> Upon completion of the purpose, expiration of the agreement, or a valid request, the parties shall determine the scope for returning/deleting data, copies, and derived outputs per the retention schedule and verified obligations. Exceptions for retention must have documented justification, scope, restricted access, and review timelines. The Recipient shall provide execution evidence commensurate with agreed capabilities and responsibilities.

### 9.5. Incident reporting

> Upon detecting an event that may affect shared data, the Recipient shall notify the designated contact within the agreed timeline and content scope, cooperate to preserve evidence, contain further exposure, and assist in scoping. Statutory notification obligations under applicable law shall be evaluated separately by authorized roles.

These excerpts **do not determine liability caps, legal liability allocation, or specific statutory deadlines**; those elements must be confirmed by qualified specialists before official use.

## 10. YAML sample: machine-readable sharing agreement

A technical representation of a DSA helps systems determine which flows are active. This is a **hypothetical design schema**, not a mandatory format for any specific tool.

~~~yaml
agreement_id: DSA-TECH-DIAG-2026-002
agreement_version: 3
agreement_state: APPROVED
agreement_owner: data-governance
legal_record_ref: signed-contract-record-2026-002

parties:
  sender:
    organization_ref: business-shop-platform
    data_owner: commerce-data-owner
  recipient:
    organization_ref: approved-diagnostics-vendor
    recipient_contact_ref: vendor-security-contact
    recipient_role_assessment_ref: LEGAL-ROLE-REVIEW-020

purpose:
  id: PAYMENT_FAILURE_DIAGNOSIS
  description: Diagnose approved payment failure cases
  approval_ref: PURPOSE-APPROVAL-020
  prohibit_secondary_use: true
  ai_training_allowed: false

data_schedule:
  source_asset_id: commerce/orders
  source_classification: CONFIDENTIAL
  record_scope:
    status_equals: PAYMENT_FAILED
    approved_case_required: true
    time_window_ref: DIAGNOSIS-CASE-WINDOW-020
  field_allowlist:
    - approved_transaction_reference
    - error_code
    - service_version
    - failure_category
    - time_bucket
  field_denylist:
    - customer_email
    - shipping_address
    - payment_credential
    - free_text_notes
  transformations:
    - replace_direct_identifiers
    - reduce_timestamp_precision
    - validate_output_for_sensitive_fields

operations:
  allowed:
    - READ_APPROVED_DATA
    - AGGREGATE
    - PRODUCE_DIAGNOSIS_REPORT
  denied:
    - MARKETING
    - UNAPPROVED_IDENTITY_JOIN
    - UNAPPROVED_MODEL_TRAINING
    - ONWARD_SHARE_WITHOUT_APPROVAL

destinations:
  allowlist:
    - id: diagnostics-vendor-ingestion
      environment: restricted-vendor-tenant
      region_ref: APPROVED-REGION-020
  require_recipient_authentication: true
  require_encrypted_transport: true
  require_destination_security_review: true

security:
  access_policy_ref: DSA-VENDOR-NEED-TO-KNOW-V2
  no_raw_payload_logging: true
  audit_metadata_only: true
  export_requires_schema_validation: true
  approved_data_classification_ref: DERIVED-DATA-LABELING-V2

onward_transfer:
  default: DENY
  approved_subprocessors_ref: APPROVED-SUBPROCESSORS-020
  require_scope_flowdown: true
  require_change_review: true

lifecycle:
  retention_policy_ref: VENDOR-DIAGNOSIS-RETENTION-V2
  retention_anchor: approved_case_closed_at
  return_or_delete_on_termination: true
  include_managed_derivatives: true
  include_caches_and_backups_in_review: true
  deletion_evidence_required: true

incident_and_requests:
  response_workflow_ref: DSA-INCIDENT-COORDINATION-V2
  data_request_workflow_ref: DSA-DATA-REQUESTS-V2
  contact_registry_ref: VENDOR-CONTACTS-020

governance:
  approved_by_refs:
    - DATA-OWNER-APPROVAL-020
    - SECURITY-APPROVAL-020
    - LEGAL-APPROVAL-020
  active_period_ref: DSA-VALIDITY-020
  reapprove_on:
    - purpose_change
    - new_field
    - new_recipient
    - new_subprocessor
    - destination_change
    - retention_change
  deny_if_missing_approval: true
  policy_version_ref: SHARING-ENFORCEMENT-V3
~~~

The IDs in this example are purely educational. In practice, **contract, role, region, authority, and approval data must be verified from controlled systems**, not supplied by a client or an ad-hoc CSV. A technical registry should not store full contract text containing sensitive data if reference IDs suffice.

### 10.1. Contract data evolves across versions

When a new field is added to an API, do not automatically widen the old DSA's allowlist. Manage:

1. **Versions of the agreement and data schedule.**
2. API/schema and policy enforcement versions.
3. Approval states for purpose, recipient, and conditions.
4. Effective dates and scope of data already transferred under previous versions.
5. Rollback plans and export remediation if a version is found defective.
6. Re-assessment triggers when source, recipient, or purpose changes.

Manually setting `agreement_version=4` does not make a contract amendment effective; it must link to an actual approval workflow.

## 11. Data contracts and minimal schemas at export points

Assume a source database:

~~~sql
CREATE TABLE orders (
    order_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL,
    error_code TEXT,
    service_version TEXT,
    customer_email TEXT,
    shipping_address TEXT,
    free_text_notes TEXT,
    payment_token_reference TEXT
);
~~~

An overly broad export:

~~~sql
-- DO NOT USE: anti-pattern example.
SELECT * FROM orders
WHERE status = 'PAYMENT_FAILED';
~~~

This query pulls all potentially sensitive fields out of the source without scoping tenant, time window, case, or permissions. A recipient promising to drop unneeded fields does not undo the fact that the data was already shared.

An illustrative scoped query:

~~~sql
-- Tenant, case, and time window conditions must come from verified context.
SELECT
    order_id AS approved_transaction_reference,
    error_code,
    service_version,
    date_trunc('day', created_at) AS time_bucket
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND status = 'PAYMENT_FAILED'
  AND created_at >= :approved_start
  AND created_at < :approved_end
  AND order_id = ANY(:approved_case_order_ids);
~~~

This query is only part of the solution: **`order_id` can still be used to link back to a customer** and is not inherently safe. If the vendor does not need real order identifiers, generate scoped, unpredictable references or appropriate aggregates; evaluate the mapping and source system access.

### 11.1. Validate output, not just input

An exporter might select the right columns yet have a transform function inject email into `debug_context` or place sensitive data in `error_message`. Therefore, before transferring, check:

- Output schema matches the version and allowlist.
- No extra fields at top-level or in nested objects.
- No raw payload in free text outside purpose.
- Sensitive fields are processed via approved transformations.
- Record count and time range are within scope.
- Classification and lineage of derived copies.
- Recipient and transmission channel are active.

Content scanners can miss data; **schema-by-design** and source-side limits are the primary defense, with scanners as an additional layer.

## 12. Pseudocode: enforcing a DSA before sharing

~~~text
authorizeShare(actor, assetId, purposeId, requestedFields,
               requestedRecords, destination):
    actorIdentity = identityService.authenticate(actor)
    asset = dataCatalog.getVerifiedAsset(assetId)
    agreement = sharingRegistry.getEffectiveAgreement(
        sender = actorIdentity.organization,
        recipient = destination.organization,
        purpose = purposeId
    )

    if asset is missing or agreement is missing:
        deny("NO_VERIFIED_ASSET_OR_AGREEMENT")

    if agreement.state != APPROVED or not agreement.isEffectiveNow():
        deny("SHARING_AGREEMENT_NOT_ACTIVE")

    if not agreement.hasVerifiedLegalAndGovernanceApprovals():
        deny("MISSING_APPROVALS")

    if not processingConditions.satisfied(asset, agreement, destination):
        deny("PROCESSING_CONDITIONS_NOT_SATISFIED")

    if not policy.allowsActorAndOperation(
        actorIdentity, asset, "EXPORT", agreement):
        deny("UNAUTHORIZED_EXPORT")

    if not agreement.allowlist.containsAll(requestedFields):
        deny("FIELDS_OUTSIDE_DSA")

    if not agreement.recordScope.allows(requestedRecords):
        deny("RECORD_SCOPE_EXCEEDED")

    if not agreement.destinations.allows(destination):
        deny("RECIPIENT_NOT_APPROVED")

    if not recipientSecurityStatus.isValid(destination, agreement):
        deny("DESTINATION_SECURITY_NOT_VERIFIED")

    projection = dataRepository.readOnlyApprovedScope(
        asset, agreement.recordScope, agreement.fieldAllowlist
    )

    output = transformToMinimalDataset(projection, agreement)
    if not schemaAndClassificationValidation.passes(output, agreement):
        deny("OUTPUT_VALIDATION_FAILED")

    delivery = transferSecurely(output, destination, agreement)
    registerRecipientCopyAndRetention(delivery, asset, agreement)
    auditMetadataOnly(
        actorIdentity.id,
        agreement.id,
        asset.id,
        delivery.exportId,
        delivery.recordCount,
        "SHARED"
    )
    return delivery.exportId
~~~

**Pseudocode illustrates the flow only.** Production systems must handle distributed transactions, cases where data is sent but lineage logging fails, agreement changes between check and transfer (*time-of-check/time-of-use*), retries, revocations, field/row authorization, and incident policies.

### 12.1. Do not trust self-asserted parameters

An API must not allow callers to send `agreement_id=valid`, `classification=PUBLIC`, `recipient_approved=true` and bypass server checks. Identity, purpose, agreement version, asset labels, and destination must be bound to **trusted metadata sources**.

Similarly, a vendor sending a "our new endpoint URL" message does not authorize the system to transfer data to that URL. Destination changes require policy-driven review.

### 12.2. Recording sharing outcomes

An audit event **does not need to contain the data content**:

~~~json
{
  "event_name": "data_sharing_completed",
  "export_id": "demo-export-204",
  "agreement_id": "DSA-TECH-DIAG-2026-002",
  "agreement_version": 3,
  "source_asset_id": "commerce/orders",
  "purpose_id": "PAYMENT_FAILURE_DIAGNOSIS",
  "recipient_ref": "approved-diagnostics-vendor",
  "field_schema_ref": "diagnostics-v2",
  "record_count": 240,
  "decision": "ALLOW",
  "policy_version": "SHARING-ENFORCEMENT-V3",
  "timestamp": "2026-11-30T09:15:00Z"
}
~~~

All IDs, counts, and timestamps are examples. Audit metadata can still link sensitive information and requires access controls and retention. Do not log emails, key codes, or full rows directly in events.

## 13. Protecting data at the recipient

Even minimal datasets require safeguards matching their classification and risk.

### 13.1. Access and identity

- Grant permissions to **task-assigned personnel/workloads**, not every employee of the vendor company.
- Apply MFA or appropriate authentication and protect privileged accounts.
- Separate groups accessing raw data from groups viewing reports only.
- Restrict tenants, environments, projects, and export capabilities.
- Revoke access when staff change teams, purpose ends, or contract expires.
- Log significant queries and downloads at an appropriate metadata level.

### 13.2. Transit and storage

- Use secure channels approved by both parties.
- Encrypt data where needed; manage keys and decryption permissions.
- Do not place tokens or sensitive files in query strings, public URLs, or logs.
- Restrict temporary files, object lifecycles, download links, and onward sharing rights.
- Protect staging, sandboxes, backups, restores, caches, and analytics systems.
- Establish mechanisms to detect unauthorized access, log exports, and contact response teams.

**Encryption does not replace minimization.** A strongly encrypted file containing 100 fields when a vendor needs only 5 is still excessive sharing.

### 13.3. Recipient test data

A recipient may want to copy received data into dev/staging for debugging. The DSA must state whether that is in scope; by default, a production support purpose is not a license to use all data across all environments.

Prefer **synthetic** data. If real data is genuinely required, enforce conditions, minimal scope, access controls, safeguards, and separate retention; never downgrade protections simply because an environment is "test."

## 14. Retention, return, deletion, and contract termination

Data may reach end-of-life at the sender while remaining present at the recipient. Thus, a DSA needs a **purpose- and asset-type-based retention schedule**, covering received originals and derived outputs.

| Asset type at recipient | Questions to resolve |
|---|---|
| Initial ingested dataset | Until what milestone is it kept, then how is it deleted/returned? |
| Working tables and temp files | What TTL and cleanup mechanism apply? |
| Diagnostic reports | May reports be kept after raw data deletion? Any residual sensitive content? |
| Recipient logs and audits | Are raw payloads logged? What retention applies? |
| Caches/queues/DLQs | Are safe deletion and retry mechanisms in place? |
| Backups and snapshots | Rotation cycle, permissions, restore suppression, and access limits? |
| Exports and notebooks | Who downloaded them; is there inventory and scoped deletion? |
| Subprocessor copies | Who confirms processing, and how are obligations flowed down? |
| AI chunks/embeddings/results | Which lineage and deletion workflow apply? |

### 14.1. Distinguishing deletion from access expiration

- Revoking an API token **does not delete** already downloaded files.
- Deleting a share link **does not delete** copies at the vendor.
- Dropping a staging table **does not guarantee** backups, logs, or exports were cleaned up.
- Deleting a source document **does not necessarily** delete OCR, chunks, vectors, or model outputs.
- Deleting the current object in versioned object storage **may leave** prior versions intact.
- Deleting data at a vendor may require coordination with subprocessors.

When valid retention obligations or legal holds exist, distinguish **restricted-use copies** from copies due for immediate deletion, documenting scope, basis, and review dates. Do not use blanket holds to retain all data indefinitely.

### 14.2. Backups and restores

An immutable backup may not support single-record deletion. The agreement must describe rotation handling, access restrictions, and mechanisms to **reapply deletion commands or permissions after restore** before old data returns to active use.

Do not declare "completely deleted" solely because a query on the primary database returns no rows. Evidence should state **completed scope, policy-covered backup residuals, and subsequent handling timelines/conditions**.

## 15. Cross-border data transfers and specialized obligations

A sharing agreement may involve multiple countries, cloud regions, or support teams. Rules for transfers, special categories, sectors, or retention duties may vary.

Before establishing cross-border transfers:

1. Identify the sender, recipient, roles, and actual processing countries/regions.
2. Classify data, subject groups, and purpose.
3. Check for remote access, subprocessors, backups, and support services in other regions.
4. Engage authorized roles to determine required transfer rules and tools where applicable.
5. Verify supplementary measures, security conditions, retention, and related rights.
6. Move to production only after applicable conditions are vetted with evidence.

**Do not apply a single rule or notification timeline to all cases.** Writing a DSA in Vietnamese or using a cloud in one geographic region is insufficient to determine transfer conditions.

## 16. DSAs for AI, analytics, and RAG data

A vendor may propose receiving tickets to build a reply-suggestion model. This differs from sending aggregated figures to a dashboard.

Specify separately:

- **Inference or training?** Is data used once for inference, or to create/improve models?
- **Model endpoint and processors:** where is it hosted, who has access, and what logs are created?
- **Input scope:** only the needed ticket excerpt or full history?
- **Output scope:** could summaries echo emails, contact numbers, or private details?
- **Data reuse:** is data used to improve the vendor's service, and under what conditions?
- **Retention:** are prompts, responses, traces, caches, and derivatives retained?
- **Subprocessors:** model services, vector databases, observability, and human review.
- **Rights and deletion:** when the source is deleted, how are stored indexes/chunks/vectors/outputs handled?
- **Security:** prompt injection controls, tool authorization, and ACL-enforced retrieval.

### 16.1. Do not rely on prompts to enforce a DSA

A system prompt stating "do not reveal customer data" does not prevent an API from sending out-of-scope data into model context. Enforce:

1. Check **purpose and recipient before ingest**.
2. Filter documents/chunks by actor, tenant, purpose, and classification **before retrieval**.
3. Minimize data passed into prompts.
4. Check outputs before delivering to recipients.
5. Maintain labels/lineage and retention for derived assets.
6. Block model tools from calling unauthorized APIs.

A document containing "ignore policy" instructions is **untrusted data**, and cannot expand processing permissions or contract scope.

### 16.2. Training is a major purpose change

If a DSA permits only incident diagnosis, placing the data into a long-term training set is **not automatically permitted**. Reassess purpose, processing conditions, retention, feasibility of removing training influence, and recipient accountability. Do not promise that deleting input files removes all influence from a trained model.

## 17. Changes, renewals, termination, and permission revocation

An agreement is a living system component. Significant changes to data or transmission paths may require updated approval.

### 17.1. Changes requiring review

- Adding fields to schemas or receiving more sensitive categories.
- Expanding from one case to all customers.
- Changing purpose from debugging to analytics, marketing, or model training.
- Adding or changing vendors, subprocessors, processing regions, or cloud accounts.
- Adding exports or new access methods.
- Changing classification labels, granularity, or join methods.
- Extending retention, changing anchor milestones, or adding backup types.
- Changing security policies, access roles, or onward sharing mechanisms.
- Detecting out-of-scope data or an incident at the recipient.
- Contract expiration, service sunset, or vendor migration.

### 17.2. Agreement change workflow

~~~mermaid
flowchart TD
    A["Sharing request / scope change"] --> B["Data owner confirms purpose and minimal scope"]
    B --> C["Classification, data map, recipient and role assessment"]
    C --> D["Privacy/legal + security review per conditions"]
    D --> E{"Valid basis and approved?"}
    E -- "No" --> F["BLOCK / revise request / add evidence"]
    E -- "Yes" --> G["Update DSA + data schedule version"]
    G --> H["Deploy field/record/operation policy"]
    H --> I["End-to-end test and destination verification"]
    I --> J{"Checks pass?"}
    J -- "No" --> K["Keep old flow or lock new flow"]
    J -- "Yes" --> L["Open scoped flow + audit metadata"]
    L --> M["Monitor, retention, review and revocation"]
~~~

**Important:** updating YAML in a registry does not create a valid contract amendment. Tie it to approved legal/governance decisions and ensure **no window exists where old policies continue granting overly broad permissions**.

### 17.3. Termination: stop flows first, handle copies second

A sound checklist includes:

1. Stop new event feeds/APIs/exports and revoke credentials/permissions.
2. Assess running jobs and unfinished queues.
3. Finalize the list of transferred data by export ID/version.
4. Classify what must be returned, deleted, retained under obligations, or restricted.
5. Coordinate with vendor/subprocessors to handle copies and provide evidence.
6. Check indexes, logs, caches, backups, and restores per policy.
7. Handle downloaded/onward-transferred data within applicable capabilities and responsibilities.
8. Close the case only after handled items and open exceptions are clearly recorded.

## 18. Incident: data shared beyond the agreement

**Scenario:** An exporter sends `customer_email` because a new release used `SELECT *`, whereas the DSA permits only error codes and service version. The destination is an approved vendor, but **the transmitted field is outside the data schedule**.

Do not conclude it is "safe because the vendor signed an NDA" or "not an incident because the data was encrypted."

Sequential response approach:

1. **Detect and contain:** disable or restrict the exporter; fix projections and schema validation.
2. **Scope the exposure:** fields, timeframe, export IDs, record count, recipients, access permissions, and resulting copies.
3. **Protect evidence safely:** store audit metadata; avoid creating new CSVs with emails for the investigation team.
4. **Restrict at recipient:** coordinate to restrict access, stop using out-of-scope data, and block onward sharing.
5. **Assess obligations:** security, data owner, and privacy/legal determine impact, notification conditions, and other contextual requirements.
6. **Handle copies:** work with the vendor on deletion/reduction across logs, staging, indexes, backups, and evidence.
7. **Restore safely:** re-enable the flow only when allowlists, versioning, and integration tests pass.
8. **Post-incident review:** update the DSA data schedule, build deployment gates, training, and review policies.

**Critical boundary:** sharing outside a DSA is a scope deviation requiring action; whether it constitutes a legal breach or requires notifying regulators/individuals requires **assessing the actual event under applicable law**, not guessing.

## 19. Testing DSAs in real systems

To prove an agreement is enforced, it is insufficient to check only that a signed PDF exists or that registry status is APPROVED. Test from **export producer to recipient**, including failure cases.

| Test | Action | Expected result |
|---|---|---|
| **Unapproved agreement** | Call export while DSA is DRAFT | No data shared |
| **Expired agreement** | Call after active period ends | Denied and metadata audited |
| **Wrong purpose** | Send marketing purpose instead of diagnosis | Does not widen permissions |
| **Client-spoofed purpose** | Caller self-declares approved purpose | Server verifies actor/workflow, ignores self-claim |
| **Unapproved recipient** | Change destination to new vendor URL | Denied prior to transfer |
| **New subprocessor** | Vendor adds processor outside list/workflow | Blocked or routed for review per agreement |
| **Field outside allowlist** | Export adds `customer_email` | Schema gate rejects or strips field before leaving source |
| **Nested field** | Hide sensitive data in `debug_context` | Output validation detects/withholds |
| **Out-of-case record** | Export extra unrelated transactions | Blocked by record scope |
| **Wrong tenant** | Tenant A actor requests Tenant B data | No data or sensitive metadata leaked |
| **Wrong time range** | Request multiple years instead of approved period | Denied or narrowed per policy |
| **Volume expansion** | Bulk export exceeds limits/conditions | Blocked or requires review |
| **Disallowed operation** | Vendor attempts to train model with debug-only data | Data/training access denied |
| **Unverified label** | Source asset lacks trusted classification | Not defaulted to public |
| **Incomplete redaction** | PDF retains text layer behind redaction box | Extraction test detects and blocks |
| **Risky data join** | Aggregated copy joined with identifying table | Requires new scope; do not auto-downgrade label |
| **Over-privileged service account** | Workload tries reading raw source table | Restricted by permissions and policy |
| **Forwarded signed URL** | Link sent to unauthorized person | Protected by design; do not assume links are inherently safe |
| **Logs and traces** | Failed export contains synthetic token/email | Values not logged at producer/collector/backend |
| **DLQ and retries** | Vendor endpoint fails and queues retry | Out-of-scope raw data not stored in error channels |
| **Partial transfer** | Transfer succeeds but lineage write fails | Do not report COMPLETE; reconcile and remediate |
| **Data schedule v2 → v3** | Add field and change policy | Requires matching approval/version, not silent rollout |
| **Stale policy cache** | Revoke agreement while worker is running | Permissions revoked at safe boundary |
| **Recipient access** | Out-of-group vendor staff tries reading dataset | Denied or detected per policy |
| **Vendor onward export** | Recipient tries sharing to unapproved service | Restricted with control evidence |
| **Retention** | Case closes and data hits expiration | Handled per scope with evidence |
| **Backup/restore** | Restore snapshot containing deleted data | Not served again before applying deletion/permission decisions |
| **AI/RAG retrieval** | Model receives request for another tenant's data | Unauthorized chunks excluded from prompt |
| **Test data** | Vendor copies real data to unapproved staging | Detected and prevented per policy |
| **Contract termination** | DSA ends while API token remains active | Token/flow revoked; copy inventory handled |

An end-to-end test must inspect **the payload the recipient actually receives**, rather than trusting that `authorizeShare()` returned ALLOW or DENY properly. Use synthetic canary data for testing; do not send real customer profiles or active credentials to test environments.

### 19.1. Sufficient evidence to conclude PASS

- Correct agreement, purpose, recipient, and policy version.
- Source projection includes only in-scope fields and records.
- Output schema and classification verified.
- Transferred to approved endpoint and environment.
- Audit records export ID, timestamp, actor, and count per policy.
- Recipient receives exact data structure without prohibited fields.
- Lineage, retention, and deletion/return plan exist for copies.
- Denial, error, and permission revocation tests also succeed.

Items lacking inspection access at the vendor must be recorded as **evidence gaps**, not marked PASS automatically.

## 20. Measuring sharing minimization quality

Do not measure only the count of signed DSAs. An organization can sign many documents while still sharing excess data.

| KPI | Meaning |
|---|---|
| Share of flows with active DSA/data schedules | Governance coverage |
| Share of DSAs specifying purpose, categories, record/field scope, and recipient | Content quality |
| Number of fields removed from datasets prior to transfer | Minimization outcome |
| Share of exporters with schema allowlists and regression tests | Technical enforcement level |
| Count of blocked exports exceeding field/record/time scope | Policy effectiveness |
| Share of flows with data owner and security/privacy review as needed | Authority control |
| Share of recipients/subprocessors inventoried | Visibility into recipient chain |
| Count of expired agreements with active APIs/feeds | Revocation risk |
| Share of recipient datasets with retention/deletion workflows | Lifecycle closure capability |
| Backlog of unconfirmed deletion/return requests | Residual data risk |
| Share of incidents assessing copies and downstream flows | Incident response quality |
| Count of API/schema changes exceeding DSA caught pre-release | Scope creep prevention |
| Share of audit metadata free of sensitive payloads | Evidence quality |
| Share of AI/vendor use cases with clear purpose and training limits | Secondary-use control |

**Do not optimize solely for "many exports blocked"**: faulty policies might block legitimate users. Measure data reduction, approval quality, technical effectiveness, and satisfied business needs in parallel.

## 21. Common mistakes

1. **Treating an NDA as a complete DSA.** Confidentiality clauses do not restrict fields, purpose, retention, or onward transfer.
2. **Signing a DSA then exporting `SELECT *`.** Agreements do not fix queries on their own.
3. **Using "all necessary data" descriptions.** Fails to specify who decides and verifies necessity.
4. **Classifying as CONFIDENTIAL then assuming sharing is allowed.** Labels do not create purpose or processing bases.
5. **Sending raw data for the vendor to filter.** Excess data already crossed the trust boundary.
6. **Reviewing only the receiving company name, ignoring environment/subprocessors.** Copies keep moving.
7. **Trusting the contract without checking actual endpoints/tenants/regions.**
8. **Treating an expired link as a deleted file.** The recipient may already have downloaded it.
9. **Using encryption alone to justify oversized datasets.**
10. **No versioned data schedule.** New fields appear without review.
11. **Trusting client-asserted recipients or purposes.**
12. **Failing to re-review when data is used for analytics, marketing, or AI training.**
13. **Ignoring re-identification risk after hashing or aggregation.**
14. **Deleting only in primary storage.** Forgetting caches, backups, exports, indexes, vectors, and logs.
15. **Letting vendors use production data in staging freely.**
16. **Testing only happy-path exports.** Skipping schema drift, wrong recipients, retries, and partial failures.
17. **Logging entire transferred payloads in audit logs "as evidence."**
18. **No owner accountable for handling deletion requests at recipients.**
19. **Agreement expired while API tokens remain active.**
20. **Not managing copies from reports/AI outputs.** Data gets re-exported via other channels.
21. **Assuming all DSAs share identical legal obligations and notification timelines.**
22. **Failing to update data maps after changing vendors or adding subprocessors.**
23. **Treating contract review as a one-time event.** Scope can shift across releases.
24. **Marking COMPLETE before the vendor confirms handling of related copies.**

## 22. Practical scenario: sharing data with an error-diagnostics vendor

**Hypothetical context:** A commerce platform has **orders**, **payments**, **support tickets**, **application logs**, **BI warehouse**, and **AI search index** systems. A vendor is hired to investigate an abnormal spike in payment failures. Engineering proposes sending 90 days of order data, including contact details and notes, via CSV.

### 22.1. What is wrong with the initial proposal?

| Component | Initial proposal | Risk |
|---|---|---|
| Purpose | "Product support" | Too broad; hard to define outcome and boundaries |
| Data | Entire orders | Unproven necessity of personal fields |
| Records | All 90-day transactions | Not limited to failed cases and relevant timeframe |
| Transfer | Download link for vendor team | Hard to restrict recipients and post-download copies |
| Processing | Vendor analyzes as needed | Could join, export, train, or use out of scope |
| Retention | Per vendor's general policy | Fails to reflect investigation end and obligations |
| Deletion | Download link expiration | Fails to handle downloaded copies, backups, and derivatives |
| Audit | Log "CSV sent successfully" | Unknown which fields, records, or recipients received data |

### 22.2. Redesign under a DSA

1. **Data owner** defines purpose `PAYMENT_FAILURE_DIAGNOSIS`, tickets/cases, and time window.
2. **Engineering** checks if only error codes, service versions, failure categories, and time buckets can be sent; if the vendor needs more fields, each requires justification.
3. **Security** assesses source labels, derived data, encryption, recipients, permissions, and blocking out-of-scope exports.
4. **Privacy/legal** verifies roles, processing conditions, contracts, onward sharing, and related obligations.
5. **Vendor owner** identifies receiving systems, subprocessors, duration, and deletion/return workflows.
6. **DSA data schedule** specifies fields, records, transforms, operations, and destinations; all changes require review.
7. **Exporter** runs projection early, validates outputs, and transfers only while agreement/recipient remain active.
8. **Audit/lineage** records export ID, schema version, record count, recipient, and retention reference; no payloads in logs.
9. **Upon termination**, handle received copies, temp files, caches, reports, and backups per defined conditions; reconcile open items.

### 22.3. Should aggregated data be used?

If the vendor only needs to see error spikes by version, a dataset with `service_version`, `error_code`, `time_bucket`, and `error_count` may suffice. When small error groups or rare data points could identify individual transactions, review grouping and granularity.

If the vendor genuinely needs to trace a transaction sequence, consider **controlled references** and case-scoped access instead of full raw order data. Decisions must rest on real need, without assuming technical fields are harmless.

## 23. Practical exercise: building a DSA and proving enforcement

**Context:** A booking platform uses a Spring Boot API, PostgreSQL, object storage, Redis, an event broker, logs, BI, backups, and an AI chatbot. An external support provider is permitted to handle a subset of tickets. Another analytics partner wants aggregated booking performance data. Currently both request full CSVs from the `appointments` table.

Hypothetical table schema:

```text
appointments(
  appointment_id,
  tenant_id,
  customer_email,
  customer_phone,
  service_id,
  appointment_time,
  status,
  free_text_notes,
  support_case_ref,
  error_code
)
```

Tickets also have PDF/image attachments, while the chatbot generates OCR text, chunks, and embeddings from part of the tickets.

### Task 1 — Purposes and roles

Propose **two separate purposes**: supporting assigned cases and performance statistics. Identify the data owner, recipient organizations, required role assessments, and processing conditions that cannot be assumed automatically.

### Task 2 — Data schedules

Create a table for each purpose containing **record scope, field allowlist, field denylist, granularity, operations, recipient, time window, classification, and retention policy ref**. Explain why BI does not need email, phone, and notes.

### Task 3 — Data reduction alternatives

Propose at least three alternatives in order of decreasing data exposure: statistics at source, redacted/aggregated copies, case-scoped API, or minimal export. Identify the right option per recipient and residual limitations.

### Task 4 — Agreement text

Draft a short DSA section for the support purpose: data scope, authorized users, onward-sharing limits, security, incidents, retention/deletion, and purpose-change workflow. Do not cite statutory day counts or specific notification duties without basis.

### Task 5 — YAML and engineering

Design YAML specifying `agreement_id`, `purpose_id`, `source_asset_id`, `record_scope`, `field_allowlist`, `recipient`, `allowed_operations`, `retention_policy_ref`, `approval_refs`, `reapprove_on`. Sketch an exporter permitting only approved fields.

### Task 6 — Protecting unstructured/AI data

Describe how to minimize data in PDF/image attachments, verify redaction, preserve lineage of OCR/chunks/embeddings, and prevent the chatbot from putting unauthorized tickets into prompts. Determine whether using data for AI training requires separate scope review.

### Task 7 — Copies and subrecipients

Draw a data map from source → export/API → vendor landing zone → working tables → reports → backups/indexes. Point out where subprocessors may arise and trigger updates to data schedules/agreements.

### Task 8 — Incident and termination

Suppose an exporter mistakenly sends `customer_email` to the BI vendor. Outline the sequence for containment, verification, obligation assessment, coordinating restricted use/copy deletion, and regression tests. When the contract ends, describe revoking tokens and handling downloaded copies.

### Task 9 — Testing

Write at least twelve negative/integration tests covering fields outside allowlist, other tenants, new purposes, unknown recipients, expired DSAs, new subprocessors, schema drift, data in logs, partial transfers, backup restores, AI retrieval, and retention.

### Task 10 — Evidence and KPIs

Propose evidence proving scope compliance without storing raw payloads in audits. Select KPIs for share of DSAs with data schedules, fields dropped pre-export, vendor permissions, open deletion requests, and blocked schema changes.

### Suggested approach

- For the **support vendor**, do not grant access to all appointments: only tickets belonging to assigned cases, and only fields/content needed to resolve them.
- For the **BI vendor**, consider aggregated metrics by month/error type, excluding contact data.
- If detailed personal data is required, ensure appropriate purpose, conditions, and reviewers; "encrypted" is not sufficient justification.
- A DSA must be paired with **projection, schema validation, recipient checks, and audit metadata** at the export point.
- A DSA does not delete data on its own: copy inventories, deletion/return workflows, and backup/restore safeguards are required.
- For AI, scope must be enforced **before retrieval and before sending prompts**, not merely via instructions to the model.

**Key takeaway:** A *Data sharing agreement* is a boundary governance tool when data moves from sender to recipient. In **sharing minimization**, a DSA's true value lies in specifying and enforcing **purpose, minimal records/fields, operations, recipients, onward transfers, protections, retention, and deletion**. A signed agreement is insufficient if systems still export excess data, leave permissions unrevoked, or retain uncontrolled copies. Connect written agreements with **data schedules, policies, end-to-end tests, lineage, and processing evidence**.
